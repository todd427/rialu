"""Reference offline policy evaluator for Rialú v2.0 (RIALU-000).

Loads `docs/v2/contracts/policy-v2.json` directly so the machine-readable
contract and executable reference specification stay locked together.

Strict offline specification only:
- No network listeners or sockets
- No subprocess launches
- No real credentials or custom cryptography
- Synthetic principals, fake clock, simulated durable state
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from .models import (
    ActionRequest,
    DecisionResult,
    Device,
    EmergencyTargetStatus,
    FakeClock,
    Grant,
    Principal,
    Proposal,
    Receipt,
    ResourceLimits,
    WorkerNode,
    compute_binding_digest,
    format_utc,
)
from .store import DurablePolicyStore

DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "v2"
    / "contracts"
    / "policy-v2.json"
)


class PolicyEvaluator:
    """Fail-closed offline reference evaluator for the Rialú v2.0 authority policy."""

    def __init__(
        self,
        *,
        policy_path: Path | str = DEFAULT_POLICY_PATH,
        store: Optional[DurablePolicyStore] = None,
        clock: Optional[FakeClock] = None,
    ) -> None:
        self.policy_path = Path(policy_path)
        with self.policy_path.open("r", encoding="utf-8") as fh:
            self.policy: dict[str, Any] = json.load(fh)
        self.clock = clock or FakeClock()
        self.store = store or DurablePolicyStore(
            auth_state_refreshed_at=self.clock.now_ts
        )
        self._receipt_seq = 0
        self._forbidden_keys = frozenset(
            k.lower()
            for k in self.policy["receipt_requirements"]["forbidden_content_keys"]
        )
        self._non_authority_signals = frozenset(self.policy["non_authority_signals"])

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _next_receipt_id(self, request_id: str) -> str:
        self._receipt_seq += 1
        return f"rcpt-{request_id}-{self._receipt_seq:04d}"

    def _sanitize_details(self, details: dict[str, Any]) -> dict[str, Any]:
        """Strip any forbidden secret-bearing keys from decision metadata."""
        clean: dict[str, Any] = {}
        for k, v in details.items():
            kl = k.lower()
            if any(bad in kl for bad in self._forbidden_keys):
                continue
            if isinstance(v, dict):
                clean[k] = self._sanitize_details(v)
            else:
                clean[k] = v
        return clean

    def _emit(
        self,
        req: ActionRequest,
        *,
        allowed: bool,
        reason_code: str,
        disposition: str,
        details: Optional[dict[str, Any]] = None,
        receipt_id: Optional[str] = None,
        occurrence_ts: Optional[float] = None,
    ) -> DecisionResult:
        now = self.clock.now_ts
        occ = now if occurrence_ts is None else float(occurrence_ts)
        actor_id = req.principal.principal_id if req.principal else "anonymous"
        actor_role = req.principal.role if req.principal else "unknown"
        device_id = req.device.device_id if req.device else None
        receipt = Receipt(
            receipt_id=receipt_id or self._next_receipt_id(req.request_id),
            actor_id=actor_id,
            actor_role=actor_role,
            actor_device_id=device_id,
            target_alias=req.target_alias or "unspecified",
            request_id=req.request_id,
            action=req.action,
            decision="allow" if allowed else "deny",
            reason_code=reason_code,
            utc_timestamp=format_utc(occ),
            disposition=disposition,
            occurrence_ts=occ,
            ingested_ts=now,
        )
        self.store.record_receipt(receipt)
        return DecisionResult(
            allowed=allowed,
            decision=receipt.decision,
            reason_code=reason_code,
            disposition=disposition,
            receipt=receipt,
            details=self._sanitize_details(details or {}),
        )

    def _check_limits(self, limits: ResourceLimits) -> Optional[str]:
        ceilings = self.policy["resource_ceilings"]
        if limits.arbitrary_shell and not ceilings["allow_arbitrary_shell"]:
            return "ARBITRARY_SHELL_DENIED"
        if limits.runtime_seconds <= 0 or limits.runtime_seconds > ceilings["max_runtime_seconds"]:
            return "RESOURCE_RUNTIME_EXCEEDED"
        if limits.cost_eur < 0 or limits.cost_eur > ceilings["max_cost_eur"]:
            return "RESOURCE_COST_EXCEEDED"
        if limits.gpus < 0 or limits.gpus > ceilings["max_gpus"]:
            return "RESOURCE_GPU_EXCEEDED"
        if limits.cpu_cores <= 0 or limits.cpu_cores > ceilings["max_cpu_cores"]:
            return "RESOURCE_CPU_EXCEEDED"
        if limits.memory_gb <= 0 or limits.memory_gb > ceilings["max_memory_gb"]:
            return "RESOURCE_MEMORY_EXCEEDED"
        return None

    def _is_auth_state_fresh(self) -> bool:
        max_age = self.policy["freshness_and_revocation"]["max_auth_staleness_seconds"]
        return (self.clock.now_ts - self.store.auth_state_refreshed_at) <= max_age

    def _verify_grant(
        self,
        req: ActionRequest,
        grant: Grant,
        *,
        expected_action: Optional[str] = None,
    ) -> Optional[str]:
        """Validate a bound grant's origin, freshness, limits, and canonical digest."""
        surface_cfg = self.policy["trust_surfaces"].get(grant.surface)
        if not surface_cfg or not surface_cfg.get("trusted_for_owner_approval", False):
            return "UNTRUSTED_GRANT_ORIGIN"

        if grant.approved_by in self.store.revoked_principals:
            return "GRANT_APPROVER_REVOKED"
        if grant.approved_device_id in self.store.revoked_devices:
            return "GRANT_DEVICE_REVOKED"

        max_ttl = (
            self.policy["freshness_and_revocation"]["max_interact_ttl_seconds"]
            if grant.action == "interact"
            else self.policy["freshness_and_revocation"]["max_grant_ttl_seconds"]
        )
        if (grant.expires_at - grant.issued_at) > max_ttl:
            return "GRANT_TTL_EXCEEDS_POLICY"
        if self.clock.now_ts > grant.expires_at:
            return "GRANT_EXPIRED"

        limit_err = self._check_limits(grant.limits)
        if limit_err is not None:
            return limit_err

        recomputed = compute_binding_digest(
            request_id=grant.request_id,
            action=grant.action,
            project_id=grant.project_id,
            subject_id=grant.subject_id,
            brief_revision=grant.brief_revision,
            repository=grant.repository,
            commit=grant.commit,
            target=grant.target,
            tool=grant.tool,
            limits=grant.limits,
            allowed_resources=grant.allowed_resources,
            expires_at=grant.expires_at,
            immutable_extract_digest=grant.immutable_extract_digest,
        )
        if recomputed != grant.binding_digest:
            return "GRANT_BINDING_TAMPERED"

        if expected_action and grant.action != expected_action:
            return "GRANT_ACTION_MISMATCH"
        if req.project_id and grant.project_id != req.project_id:
            return "GRANT_PROJECT_MISMATCH"
        if req.subject_id and grant.subject_id != req.subject_id:
            return "GRANT_SUBJECT_MISMATCH"
        if req.target_alias and grant.target != req.target_alias:
            return "GRANT_TARGET_MISMATCH"

        # If a proposal or execution payload accompanies the request, any material
        # divergence from the approved bound fields invalidates approval.
        if req.proposal is not None:
            p = req.proposal
            if (
                p.project_id != grant.project_id
                or p.subject_id != grant.subject_id
                or p.brief_revision != grant.brief_revision
                or p.repository != grant.repository
                or p.commit != grant.commit
                or p.target != grant.target
                or p.tool != grant.tool
                or p.limits != grant.limits
                or p.allowed_resources != grant.allowed_resources
            ):
                return "GRANT_BINDING_MISMATCH"

        return None

    # ── Core Policy Engine ───────────────────────────────────────────────────

    def evaluate(self, req: ActionRequest) -> DecisionResult:
        """Evaluate an ActionRequest strictly fail-closed against policy-v2.json."""
        # 1. Missing or unknown principal
        if req.principal is None or not req.principal.known or not req.principal.principal_id:
            return self._emit(
                req,
                allowed=False,
                reason_code="UNKNOWN_PRINCIPAL",
                disposition="denied_unknown_principal",
            )

        principal = req.principal

        # 2. Revoked principal
        if principal.principal_id in self.store.revoked_principals:
            return self._emit(
                req,
                allowed=False,
                reason_code="PRINCIPAL_REVOKED",
                disposition="denied_revoked_principal",
            )

        # 3. Non-authority signals can never confer owner or privileged authority
        if principal.auth_signal in self._non_authority_signals:
            if principal.role == "owner" or req.action in (
                "authorise",
                "consume",
                "execute",
                "interact",
                "stop",
                "quarantine",
                "revoke",
                "resume",
                "publish",
            ):
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="NON_AUTHORITY_SIGNAL",
                    disposition="denied_non_authority_signal",
                    details={"auth_signal": principal.auth_signal},
                )

        # 4. Unspecified role or action -> default deny
        roles = self.policy["roles"]
        actions = self.policy["actions"]
        if principal.role not in roles or req.action not in actions:
            return self._emit(
                req,
                allowed=False,
                reason_code="UNSPECIFIED_ROLE_OR_ACTION",
                disposition="denied_unspecified",
            )

        # 5. Matrix rule lookup
        rule = self.policy["matrix"].get(principal.role, {}).get(req.action, {"allow": False})
        if not rule.get("allow", False):
            return self._emit(
                req,
                allowed=False,
                reason_code="ACTION_NOT_PERMITTED_FOR_ROLE",
                disposition="denied_by_matrix",
            )

        # 6. Trust surface validation
        allowed_surfaces = rule.get("surfaces", [])
        if req.surface not in self.policy["trust_surfaces"] or req.surface not in allowed_surfaces:
            return self._emit(
                req,
                allowed=False,
                reason_code="UNTRUSTED_SURFACE",
                disposition="denied_untrusted_surface",
                details={"surface": req.surface},
            )

        # 7. Separate user + device authentication where required
        if rule.get("requires_separate_device_auth", False):
            if req.device is None:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="DEVICE_AUTH_REQUIRED",
                    disposition="denied_missing_device",
                )
            if not req.device.enrolled or not req.device.device_authenticated:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="DEVICE_NOT_AUTHENTICATED",
                    disposition="denied_unauthenticated_device",
                )
            if req.device.owner_id != principal.principal_id:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="DEVICE_OWNER_MISMATCH",
                    disposition="denied_device_owner_mismatch",
                )
            if req.device.device_id in self.store.revoked_devices:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="DEVICE_REVOKED",
                    disposition="denied_revoked_device",
                )

        # 8. Project scope check (cross-project denied)
        if rule.get("requires_project_scope", False):
            if not req.project_id or req.project_id not in principal.assigned_projects:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="CROSS_PROJECT_ACCESS_DENIED",
                    disposition="denied_cross_project",
                )

        # 9. Freshness check (fail closed when authorisation state is stale)
        if rule.get("requires_fresh_auth_state", False) and not self._is_auth_state_fresh():
            return self._emit(
                req,
                allowed=False,
                reason_code="STALE_AUTHORISATION_STATE",
                disposition="denied_stale_auth_state",
            )

        # 10. Proposal limit check (even before approval, reject arbitrary shell / excessive bounds)
        if req.action == "propose" and req.proposal is not None:
            limit_err = self._check_limits(req.proposal.limits)
            if limit_err is not None:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code=limit_err,
                    disposition="denied_excessive_resources",
                )

        # 11. Emergency lockdown / worker quarantine enforcement for ordinary operations
        if req.action in ("consume", "execute", "interact"):
            if self.store.global_lockdown:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="LOCKDOWN_ACTIVE",
                    disposition="denied_lockdown",
                )
            worker = self.store.workers.get(req.target_alias)
            if worker is not None and (worker.quarantined or worker.lockdown):
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="WORKER_QUARANTINED",
                    disposition="denied_worker_quarantined",
                )

        # 12. Bound grant checks
        if rule.get("requires_grant", False):
            if req.grant is None:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="MISSING_GRANT",
                    disposition="denied_missing_grant",
                )
            expected_grant_action = (
                "execute" if req.action == "consume" else req.action
            )
            grant_err = self._verify_grant(
                req, req.grant, expected_action=expected_grant_action
            )
            if grant_err is not None:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code=grant_err,
                    disposition="denied_invalid_grant",
                )

            # Single-use atomic consumption by scheduler
            if req.action == "consume":
                won = self.store.claim_grant_atomic(
                    req.grant.request_id,
                    principal.principal_id,
                    self.clock.now_ts,
                    req.target_alias,
                )
                if not won:
                    return self._emit(
                        req,
                        allowed=False,
                        reason_code="GRANT_REPLAY_DENIED",
                        disposition="denied_grant_already_consumed",
                    )

            # Pre-launch worker execution single-execution enforcement
            if req.action == "execute":
                # Worker must confirm grant was claimed (or direct single-use) and not replayed
                if req.grant.request_id in self.store.executed_grants:
                    return self._emit(
                        req,
                        allowed=False,
                        reason_code="EXECUTION_REPLAY_DENIED",
                        disposition="denied_execution_replay",
                    )
                if not self.store.mark_grant_executed(
                    req.grant.request_id, req.target_alias, self.clock.now_ts
                ):
                    return self._emit(
                        req,
                        allowed=False,
                        reason_code="EXECUTION_REPLAY_DENIED",
                        disposition="denied_execution_replay",
                    )

        # 13. Publication freeze and immutable extract check
        if req.action == "publish":
            if self.store.publication_frozen:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="PUBLICATION_FROZEN",
                    disposition="denied_publication_frozen",
                )
            extract_digest = req.payload.get("extract_digest")
            if (
                req.grant is None
                or not req.grant.immutable_extract_digest
                or not extract_digest
                or req.grant.immutable_extract_digest != extract_digest
            ):
                return self._emit(
                    req,
                    allowed=False,
                    reason_code="UNAPPROVED_PUBLICATION",
                    disposition="denied_unapproved_publication",
                )

        # 14. Authorise check on proposal limits (owner cannot approve beyond policy ceilings)
        if req.action == "authorise" and req.proposal is not None:
            limit_err = self._check_limits(req.proposal.limits)
            if limit_err is not None:
                return self._emit(
                    req,
                    allowed=False,
                    reason_code=limit_err,
                    disposition="denied_excessive_resources",
                )

        return self._emit(
            req,
            allowed=True,
            reason_code="POLICY_ALLOW",
            disposition=f"allowed_{req.action}",
            details={"surface": req.surface, "project_id": req.project_id},
        )

    # ── Higher-Level Workflow Operations ─────────────────────────────────────

    def submit_proposal(
        self,
        *,
        principal: Principal,
        surface: str,
        proposal: Proposal,
    ) -> DecisionResult:
        """Submit an untrusted proposal. Always arrives held; never executes."""
        req = ActionRequest(
            request_id=f"prop-{proposal.proposal_id}",
            principal=principal,
            action="propose",
            surface=surface,
            project_id=proposal.project_id,
            subject_id=proposal.subject_id,
            target_alias=proposal.target,
            proposal=proposal,
        )
        res = self.evaluate(req)
        if res.allowed:
            # Store strictly as held, stripping all untrusted metadata claims.
            self.store.held_proposals[proposal.proposal_id] = {
                "proposal_id": proposal.proposal_id,
                "project_id": proposal.project_id,
                "subject_id": proposal.subject_id,
                "action": proposal.action,
                "brief_revision": proposal.brief_revision,
                "repository": proposal.repository,
                "commit": proposal.commit,
                "target": proposal.target,
                "tool": proposal.tool,
                "limits": proposal.limits.to_dict(),
                "allowed_resources": list(proposal.allowed_resources),
                "state": "held",
                "submitted_by": principal.principal_id,
                "submitted_at": self.clock.now_iso(),
            }
        return res

    def authorise_proposal(
        self,
        *,
        owner: Principal,
        device: Optional[Device],
        surface: str,
        proposal: Proposal,
        request_id: str,
        ttl_seconds: int = 600,
        grant_action: str = "execute",
        immutable_extract_digest: Optional[str] = None,
    ) -> tuple[DecisionResult, Optional[Grant]]:
        """Display and confirm a proposal on a trusted private surface to mint a Grant.

        Trusted approval inputs (`owner`, `device`, `surface`) are strictly
        separated from untrusted proposal metadata.
        """
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="authorise",
            surface=surface,
            project_id=proposal.project_id,
            subject_id=proposal.subject_id,
            target_alias=proposal.target,
            proposal=proposal,
        )
        res = self.evaluate(req)
        if not res.allowed:
            return res, None

        max_ttl = (
            self.policy["freshness_and_revocation"]["max_interact_ttl_seconds"]
            if grant_action == "interact"
            else self.policy["freshness_and_revocation"]["max_grant_ttl_seconds"]
        )
        if ttl_seconds <= 0 or ttl_seconds > max_ttl:
            denied = self._emit(
                req,
                allowed=False,
                reason_code="GRANT_TTL_EXCEEDS_POLICY",
                disposition="denied_ttl_exceeded",
            )
            return denied, None

        issued_at = self.clock.now_ts
        expires_at = issued_at + ttl_seconds
        digest = compute_binding_digest(
            request_id=request_id,
            action=grant_action,
            project_id=proposal.project_id,
            subject_id=proposal.subject_id,
            brief_revision=proposal.brief_revision,
            repository=proposal.repository,
            commit=proposal.commit,
            target=proposal.target,
            tool=proposal.tool,
            limits=proposal.limits,
            allowed_resources=proposal.allowed_resources,
            expires_at=expires_at,
            immutable_extract_digest=immutable_extract_digest,
        )
        grant = Grant(
            request_id=request_id,
            action=grant_action,
            project_id=proposal.project_id,
            subject_id=proposal.subject_id,
            brief_revision=proposal.brief_revision,
            repository=proposal.repository,
            commit=proposal.commit,
            target=proposal.target,
            tool=proposal.tool,
            limits=proposal.limits,
            allowed_resources=proposal.allowed_resources,
            issued_at=issued_at,
            expires_at=expires_at,
            approved_by=owner.principal_id,
            approved_device_id=device.device_id if device else "",
            surface=surface,
            binding_digest=digest,
            immutable_extract_digest=immutable_extract_digest,
        )
        return res, grant

    def consume_grant(
        self,
        *,
        scheduler: Principal,
        grant: Grant,
        proposal: Optional[Proposal] = None,
        surface: str = "private_control",
    ) -> DecisionResult:
        """Scheduler atomically claims a single-use grant for dispatch."""
        req = ActionRequest(
            request_id=f"consume-{grant.request_id}-{scheduler.principal_id}",
            principal=scheduler,
            action="consume",
            surface=surface,
            project_id=grant.project_id,
            subject_id=grant.subject_id,
            target_alias=grant.target,
            grant=grant,
            proposal=proposal,
        )
        return self.evaluate(req)

    def execute_on_worker(
        self,
        *,
        worker_principal: Principal,
        worker_alias: str,
        grant: Optional[Grant],
        proposal: Optional[Proposal] = None,
        surface: str = "private_control",
        run_id: Optional[str] = None,
    ) -> DecisionResult:
        """Worker pre-launch recheck and simulated bounded execution.

        A denied command MUST produce zero execution side effects.
        """
        req = ActionRequest(
            request_id=f"exec-{grant.request_id if grant else 'none'}-{worker_alias}",
            principal=worker_principal,
            action="execute",
            surface=surface,
            project_id=grant.project_id if grant else (proposal.project_id if proposal else None),
            subject_id=grant.subject_id if grant else (proposal.subject_id if proposal else "unknown"),
            target_alias=worker_alias,
            grant=grant,
            proposal=proposal,
        )
        res = self.evaluate(req)
        if res.allowed:
            worker = self.store.workers.get(worker_alias)
            if worker is not None:
                worker.execution_side_effects += 1
                job_key = run_id or (grant.request_id if grant else req.request_id)
                worker.running_jobs[job_key] = "running"
                self.store.record_run_event(job_key, "started", self.clock.now_ts)
        return res

    # ── Direct Multi-Device Emergency Control & Recovery ─────────────────────

    def revoke_device(
        self,
        *,
        owner: Principal,
        acting_device: Device,
        target_device_id: str,
        surface: str = "private_control",
        request_id: str = "revoke-device",
    ) -> DecisionResult:
        """Revoke a lost or compromised owner device from another enrolled device."""
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=acting_device,
            action="revoke",
            surface=surface,
            project_id=None,
            subject_id=target_device_id,
            target_alias=target_device_id,
        )
        res = self.evaluate(req)
        if res.allowed:
            self.store.revoked_devices.add(target_device_id)
            self.store.revocation_epoch += 1
        return res

    def set_publication_freeze(
        self,
        *,
        owner: Principal,
        device: Device,
        frozen: bool,
        surface: str = "private_control",
        request_id: str = "pub-freeze",
        resume_grant: Optional[Grant] = None,
    ) -> DecisionResult:
        """Freeze publication immediately (quarantine) or lift freeze (authorised resume)."""
        action = "quarantine" if frozen else "resume"
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action=action,
            surface=surface,
            project_id=None,
            subject_id="publication-pipeline",
            target_alias="publisher-isolated",
            grant=resume_grant,
        )
        res = self.evaluate(req)
        if res.allowed:
            self.store.publication_frozen = frozen
        return res

    def _check_direct_emergency_auth(self, req: ActionRequest) -> Optional[str]:
        """Validate principal, signal, surface, and separate device auth without emitting a receipt."""
        if req.principal is None or not req.principal.known or not req.principal.principal_id:
            return "UNKNOWN_PRINCIPAL"
        if req.principal.principal_id in self.store.revoked_principals:
            return "PRINCIPAL_REVOKED"
        if req.principal.auth_signal in self._non_authority_signals:
            return "NON_AUTHORITY_SIGNAL"
        rule = self.policy["matrix"].get(req.principal.role, {}).get(req.action, {"allow": False})
        if not rule.get("allow", False):
            return "ACTION_NOT_PERMITTED_FOR_ROLE"
        if req.surface not in rule.get("surfaces", []):
            return "UNTRUSTED_SURFACE"
        if rule.get("requires_separate_device_auth", False):
            if req.device is None:
                return "DEVICE_AUTH_REQUIRED"
            if not req.device.enrolled or not req.device.device_authenticated:
                return "DEVICE_NOT_AUTHENTICATED"
            if req.device.owner_id != req.principal.principal_id:
                return "DEVICE_OWNER_MISMATCH"
            if req.device.device_id in self.store.revoked_devices:
                return "DEVICE_REVOKED"
        return None

    def issue_direct_emergency(
        self,
        *,
        owner: Principal,
        device: Device,
        action: str,
        target_workers: list[str],
        request_id: str,
        hosted_available: bool = False,
        scheduler_available: bool = False,
        activate_lockdown: bool = False,
    ) -> list[EmergencyTargetStatus]:
        """Direct owner-to-worker emergency control without hosted UI or scheduler.

        Returns an honest per-worker status list:
        - Reachable workers independently verify owner+device and acknowledge.
        - Disconnected workers are recorded as `unreachable` / `confirmed=False`
          and are NEVER reported as stopped or acknowledged.
        """
        if action not in ("stop", "quarantine"):
            raise ValueError(f"Unsupported direct emergency action: {action}")

        results: list[EmergencyTargetStatus] = []
        for alias in target_workers:
            req = ActionRequest(
                request_id=f"{request_id}-{alias}",
                principal=owner,
                device=device,
                action=action,
                surface="worker_direct_emergency",
                project_id=None,
                subject_id=f"emergency-{action}",
                target_alias=alias,
                payload={
                    "hosted_available": hosted_available,
                    "scheduler_available": scheduler_available,
                },
            )
            worker = self.store.workers.get(alias)
            if worker is None or not worker.connected:
                # Verify owner/device authority first so revoked/invalid actors get
                # a denial rather than an unreachable status, while emitting exactly
                # one honest receipt per target.
                auth_err = self._check_direct_emergency_auth(req)
                if auth_err is not None:
                    denied = self._emit(
                        req,
                        allowed=False,
                        reason_code=auth_err,
                        disposition="denied_emergency_auth",
                    )
                    results.append(
                        EmergencyTargetStatus(
                            worker_alias=alias,
                            delivery_state="denied",
                            confirmed=False,
                            reason_code=auth_err,
                            receipt=denied.receipt,
                        )
                    )
                    continue
                if activate_lockdown:
                    self.store.global_lockdown = True
                unconfirmed = self._emit(
                    req,
                    allowed=False,
                    reason_code="TARGET_UNREACHABLE",
                    disposition="unconfirmed_unreachable",
                )
                results.append(
                    EmergencyTargetStatus(
                        worker_alias=alias,
                        delivery_state="unreachable",
                        confirmed=False,
                        reason_code="TARGET_UNREACHABLE",
                        receipt=unconfirmed.receipt,
                    )
                )
                continue

            res = self.evaluate(req)
            if not res.allowed:
                results.append(
                    EmergencyTargetStatus(
                        worker_alias=alias,
                        delivery_state="denied",
                        confirmed=False,
                        reason_code=res.reason_code,
                        receipt=res.receipt,
                    )
                )
                continue

            # Reachable worker applies durable local enforcement.
            if activate_lockdown:
                self.store.global_lockdown = True
                worker.lockdown = True
            if action == "stop":
                for job_id, state in list(worker.running_jobs.items()):
                    if state == "running":
                        worker.running_jobs[job_id] = "stopped"
                        self.store.record_run_event(job_id, "stopped", self.clock.now_ts)
                worker.quarantined = True
            elif action == "quarantine":
                worker.quarantined = True

            results.append(
                EmergencyTargetStatus(
                    worker_alias=alias,
                    delivery_state="acknowledged",
                    confirmed=True,
                    reason_code="EMERGENCY_ACKNOWLEDGED",
                    receipt=res.receipt,
                )
            )

        return results

    def worker_disconnect(self, worker_alias: str) -> None:
        """Simulate an accidental worker disconnect.

        Per policy, existing running jobs are preserved unless an explicit stop
        or approved safety interlock terminates them.
        """
        worker = self.store.workers[worker_alias]
        worker.connected = False

    def worker_reconnect(self, worker_alias: str) -> WorkerNode:
        """Simulate a late worker reconnect.

        Under lockdown (or policy quarantine-on-reconnect), the worker enters
        quarantined state before accepting any new work.
        """
        worker = self.store.workers[worker_alias]
        worker.connected = True
        worker.last_seen_ts = self.clock.now_ts
        if (
            self.store.global_lockdown
            and self.policy["freshness_and_revocation"][
                "quarantine_reconnecting_worker_under_lockdown"
            ]
        ):
            worker.quarantined = True
            worker.lockdown = True
        return worker

    def resume_worker(
        self,
        *,
        owner: Principal,
        device: Device,
        worker_alias: str,
        resume_grant: Optional[Grant],
        clear_global_lockdown: bool = False,
        surface: str = "private_control",
        request_id: str = "resume-worker",
    ) -> DecisionResult:
        """Explicit, separately authorised recovery out of quarantine/lockdown."""
        req = ActionRequest(
            request_id=request_id,
            principal=owner,
            device=device,
            action="resume",
            surface=surface,
            project_id=resume_grant.project_id if resume_grant else None,
            subject_id=f"resume-{worker_alias}",
            target_alias=worker_alias,
            grant=resume_grant,
        )
        res = self.evaluate(req)
        if res.allowed:
            worker = self.store.workers.get(worker_alias)
            if worker is not None:
                worker.quarantined = False
                worker.lockdown = False
            if clear_global_lockdown:
                self.store.global_lockdown = False
        return res
