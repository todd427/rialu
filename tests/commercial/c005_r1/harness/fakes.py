"""Offline fake interfaces for RIALU-C005-R1 G1-G2 synthetic acceptance rehearsal.

Enforces the authoritative RIALU-000-R1 (41656eb7) parameter contract in memory
using fake providers, fake workers, fake Timire placement/claim, and a fake clock.
Zero shell launches, zero live network calls, zero production code edits.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

# Authoritative RIALU-000-R1 (41656eb7551982f2c670ab9eac8bd67f6fd98980) defaults
MAX_AUTHORITY_AGE_SECONDS = 60
REVOCATION_PROPAGATION_TARGET_SECONDS = 30
MAX_APPROVAL_TO_LAUNCH_GRANT_SECONDS = 900
MAX_INTERACTIVE_AUTHORISATION_SECONDS = 900
MAX_AUTHORISED_JOB_RUNTIME_SECONDS = 259200  # 72 hours
DEFAULT_EXTERNAL_SPEND_EUR = 0.0
MAX_GPUS_PER_MACHINE = 2
ALLOW_ARBITRARY_SHELL = False
STALE_HEARTBEAT_SECONDS = 120

REDACT_KEYS = {
    "secret",
    "token",
    "api_key",
    "password",
    "recovery_secret",
    "raw_prompt",
    "raw_transcript",
    "env_vars",
    "private_key",
    "authorization",
}

SENSITIVE_PATTERNS = [
    re.compile(r"(?i)(bearer\s+[A-Za-z0-9._\-]+)"),
    re.compile(r"(?i)(sk-[A-Za-z0-9]{12,})"),
    re.compile(r"(?i)(ghp_[A-Za-z0-9]{12,})"),
]


class FakeClock:
    """Deterministic fake clock supporting boundary tests and clock-rollback detection."""

    def __init__(self, initial_epoch: int = 1798113600) -> None:
        self._now = initial_epoch
        self._high_water = initial_epoch

    @property
    def now(self) -> int:
        return self._now

    def advance(self, seconds: int) -> int:
        self._now += seconds
        if self._now > self._high_water:
            self._high_water = self._now
        return self._now

    def rollback(self, seconds: int) -> int:
        self._now -= seconds
        return self._now

    @property
    def rollback_detected(self) -> bool:
        return self._now < self._high_water


def redact_record(payload: dict[str, Any]) -> dict[str, Any]:
    """Allowlist/key-strip privacy-safe redactor for synthetic logs and exports."""
    sanitized: dict[str, Any] = {}
    for key, value in payload.items():
        if key.lower() in REDACT_KEYS:
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = redact_record(value)
        elif isinstance(value, list):
            sanitized[key] = [
                redact_record(item) if isinstance(item, dict) else _redact_str(item)
                for item in value
            ]
        else:
            sanitized[key] = _redact_str(value)
    return sanitized


def _redact_str(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    out = value
    for pat in SENSITIVE_PATTERNS:
        out = pat.sub("[REDACTED_SECRET]", out)
    return out


@dataclass
class AuditReceipt:
    seq: int
    receipt_id: str
    ts_utc: int
    actor_id: str
    action: str
    decision: str
    reason: str
    prev_hash: str
    entry_hash: str
    details: dict[str, Any] = field(default_factory=dict)


class HashChainedAuditLedger:
    """Tamper-evident hash-chained receipt ledger with degraded-persistence simulation."""

    def __init__(self) -> None:
        self.writable: bool = True
        self.entries: list[AuditReceipt] = []
        self._lock = threading.Lock()

    def append(
        self,
        ts_utc: int,
        actor_id: str,
        action: str,
        decision: str,
        reason: str,
        details: dict[str, Any] | None = None,
    ) -> AuditReceipt:
        with self._lock:
            if not self.writable:
                raise RuntimeError("AUDIT_WRITE_FAILED")
            seq = len(self.entries) + 1
            prev_hash = self.entries[-1].entry_hash if self.entries else "0" * 64
            safe_details = redact_record(details or {})
            receipt_id = f"rcpt-syn-{seq:06d}"
            canonical = json.dumps(
                {
                    "seq": seq,
                    "receipt_id": receipt_id,
                    "ts_utc": ts_utc,
                    "actor_id": actor_id,
                    "action": action,
                    "decision": decision,
                    "reason": reason,
                    "prev_hash": prev_hash,
                    "details": safe_details,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            entry_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            rec = AuditReceipt(
                seq=seq,
                receipt_id=receipt_id,
                ts_utc=ts_utc,
                actor_id=actor_id,
                action=action,
                decision=decision,
                reason=reason,
                prev_hash=prev_hash,
                entry_hash=entry_hash,
                details=safe_details,
            )
            self.entries.append(rec)
            return rec

    def verify_chain(self) -> tuple[bool, str | None]:
        prev_hash = "0" * 64
        for rec in self.entries:
            if rec.prev_hash != prev_hash:
                return False, rec.receipt_id
            canonical = json.dumps(
                {
                    "seq": rec.seq,
                    "receipt_id": rec.receipt_id,
                    "ts_utc": rec.ts_utc,
                    "actor_id": rec.actor_id,
                    "action": rec.action,
                    "decision": rec.decision,
                    "reason": rec.reason,
                    "prev_hash": rec.prev_hash,
                    "details": rec.details,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if rec.entry_hash != expected:
                return False, rec.receipt_id
            prev_hash = rec.entry_hash
        return True, None


def compute_grant_binding_digest(binding_12_fields: dict[str, Any]) -> str:
    """Compute canonical SHA-256 over the 12 mandatory bound grant fields."""
    required_keys = (
        "org_id",
        "project_id",
        "job_id",
        "brief_revision",
        "repository",
        "commit",
        "target_worker",
        "tool",
        "limits",
        "allowed_resources",
        "max_spend_eur",
        "expires_at",
    )
    missing = [k for k in required_keys if k not in binding_12_fields]
    if missing:
        raise ValueError(f"MISSING_BINDING_FIELDS:{','.join(missing)}")
    canonical = json.dumps(
        {k: binding_12_fields[k] for k in required_keys},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class SyntheticGrant:
    grant_id: str
    binding_fields: dict[str, Any]
    binding_digest: str
    issued_at: int
    expires_at: int
    issued_by_device: str
    lockdown_epoch: int
    consumed: bool = False
    consumed_by_claim_id: str | None = None


class SyntheticAuthorityHarness:
    """In-memory fake authority verifier, Timire claim store, and worker pre-launch gate.

    Explicitly synthetic model/mock ONLY — never integrated runtime assurance.
    """

    def __init__(self, actors_fixture: dict[str, Any], clock: FakeClock) -> None:
        self.clock = clock
        self.ledger = HashChainedAuditLedger()
        self.org_id: str = actors_fixture["organisation"]["org_id"]
        self.actors: dict[str, dict[str, Any]] = {
            a["principal_id"]: a for a in actors_fixture["actors"]
        }
        self.enrolled_devices: set[str] = {"dev-syn-primary", "dev-syn-recovery"}
        self.revoked_devices: set[str] = set()
        self.authority_snapshot_ts: int = clock.now
        self.fleet_lockdown: bool = False
        self.lockdown_epoch: int = 0
        self.publication_frozen: bool = True
        self.quarantined_workers: set[str] = set()
        self.approved_extract_digests: set[str] = set()
        self.grants: dict[str, SyntheticGrant] = {}
        self.persisted_claims: dict[str, dict[str, Any]] = {}
        self.worker_allowlisted_roots: dict[str, list[str]] = {
            "worker-syn-gpu-01": ["/srv/syn-workspaces/org-syn-001"],
            "worker-syn-gpu-02": ["/srv/syn-workspaces/org-syn-001"],
            "worker-syn-cpu-01": ["/srv/syn-workspaces/org-syn-001"],
            "worker-syn-gpu-eligible": ["/srv/syn-workspaces/org-syn-001"],
        }
        self.egress_host_allowlist: set[str] = {"synthetic-git.example", "synthetic-rialu.example"}
        self._claim_lock = threading.Lock()
        self.degraded_persistence_reconciliation_required: bool = False
        self.ambiguous_dispatches: dict[str, str] = {}

    def refresh_authority_snapshot(self) -> None:
        self.authority_snapshot_ts = self.clock.now

    def authority_age_seconds(self) -> int:
        return self.clock.now - self.authority_snapshot_ts

    def check_actor_action(
        self,
        principal_id: str,
        action: str,
        surface: str,
        target_org_id: str,
        target_project_id: str | None = None,
        token_audience: str | None = None,
    ) -> tuple[bool, str]:
        actor = self.actors.get(principal_id)
        if not actor:
            return False, "UNKNOWN_PRINCIPAL_DENIED"
        if actor["org_id"] != self.org_id or target_org_id != self.org_id:
            # Zero metadata or existence leakage for wrong org
            return False, "ORG_BOUNDARY_DENIED"
        if target_project_id is not None and target_project_id not in actor["assigned_projects"]:
            return False, "CROSS_PROJECT_ACCESS_DENIED"
        if surface not in actor["surfaces"]:
            return False, "SURFACE_AUTHORITY_DENIED"
        if principal_id == "mcp-syn-assistant-01":
            expected_aud = actor.get("expected_rfc8707_audience")
            if token_audience != expected_aud:
                return False, "RFC8707_AUDIENCE_MISMATCH_DENIED"
        if action not in actor["allowed_actions"] or action in actor["denied_actions"]:
            return False, "ROLE_ACTION_DENIED"
        return True, "ALLOWED"

    def issue_owner_grant(
        self,
        principal_id: str,
        device_id: str,
        surface: str,
        binding_12_fields: dict[str, Any],
        explicit_budget_grant_eur: float = 0.0,
    ) -> tuple[SyntheticGrant | None, str]:
        ok, reason = self.check_actor_action(
            principal_id=principal_id,
            action="authorise",
            surface=surface,
            target_org_id=binding_12_fields.get("org_id", ""),
            target_project_id=binding_12_fields.get("project_id"),
        )
        if not ok:
            return None, reason
        if surface != "private_control":
            return None, "HOSTED_SURFACE_CANNOT_AUTHORISE"
        if self.fleet_lockdown or self.degraded_persistence_reconciliation_required:
            return None, "LOCKDOWN_OR_DEGRADED_PERSISTENCE_ACTIVE"
        if device_id not in self.enrolled_devices or device_id in self.revoked_devices:
            return None, "DEVICE_REVOKED_OR_UNENROLLED"
        if self.clock.rollback_detected or self.authority_age_seconds() > MAX_AUTHORITY_AGE_SECONDS:
            return None, "STALE_AUTHORITY_DENIED"

        ttl = binding_12_fields["expires_at"] - self.clock.now
        if ttl <= 0 or ttl > MAX_APPROVAL_TO_LAUNCH_GRANT_SECONDS:
            return None, "GRANT_TTL_OUT_OF_BOUNDS"

        limits = binding_12_fields.get("limits", {})
        if limits.get("allow_arbitrary_shell", False) is not ALLOW_ARBITRARY_SHELL:
            return None, "ARBITRARY_SHELL_DENIED"
        if limits.get("max_runtime_seconds", 0) > MAX_AUTHORISED_JOB_RUNTIME_SECONDS:
            return None, "MAX_RUNTIME_EXCEEDED"
        if limits.get("gpus", 0) > MAX_GPUS_PER_MACHINE or limits.get("gpus", 0) < 0:
            return None, "GPU_LIMIT_EXCEEDED"

        requested_spend = float(binding_12_fields.get("max_spend_eur", 0.0))
        if requested_spend > DEFAULT_EXTERNAL_SPEND_EUR and requested_spend > explicit_budget_grant_eur:
            return None, "IMPLICIT_EXTERNAL_SPEND_DENIED"

        digest = compute_grant_binding_digest(binding_12_fields)
        grant_id = f"grant-syn-{len(self.grants) + 1:05d}"
        try:
            # Durable audit receipt MUST precede returning allow
            self.ledger.append(
                ts_utc=self.clock.now,
                actor_id=principal_id,
                action="authorise",
                decision="ALLOW",
                reason="BOUND_GRANT_ISSUED",
                details={"grant_id": grant_id, "device_id": device_id, "digest": digest},
            )
        except RuntimeError:
            return None, "AUDIT_WRITE_FAILED"

        grant = SyntheticGrant(
            grant_id=grant_id,
            binding_fields=json.loads(json.dumps(binding_12_fields)),
            binding_digest=digest,
            issued_at=self.clock.now,
            expires_at=binding_12_fields["expires_at"],
            issued_by_device=device_id,
            lockdown_epoch=self.lockdown_epoch,
        )
        self.grants[grant_id] = grant
        return grant, "GRANT_ISSUED"

    def timire_atomic_claim(
        self,
        scheduler_id: str,
        grant_id: str,
        presented_binding_fields: dict[str, Any],
    ) -> tuple[str | None, str]:
        ok, reason = self.check_actor_action(
            principal_id=scheduler_id,
            action="consume",
            surface="private_control",
            target_org_id=presented_binding_fields.get("org_id", ""),
            target_project_id=presented_binding_fields.get("project_id"),
        )
        if not ok:
            return None, reason
        with self._claim_lock:
            grant = self.grants.get(grant_id)
            if grant is None:
                return None, "GRANT_NOT_FOUND"
            if self.fleet_lockdown or grant.lockdown_epoch != self.lockdown_epoch:
                return None, "GRANT_INVALIDATED_BY_LOCKDOWN"
            if grant.issued_by_device in self.revoked_devices:
                return None, "ISSUING_DEVICE_REVOKED"
            if self.clock.rollback_detected or self.authority_age_seconds() > MAX_AUTHORITY_AGE_SECONDS:
                return None, "STALE_AUTHORITY_DENIED"
            # Deny at exact expiry (now >= expires_at)
            if self.clock.now >= grant.expires_at:
                return None, "GRANT_EXPIRED"
            if compute_grant_binding_digest(presented_binding_fields) != grant.binding_digest:
                return None, "GRANT_BINDING_MISMATCH"
            if grant.consumed:
                self.ledger.append(
                    ts_utc=self.clock.now,
                    actor_id=scheduler_id,
                    action="consume",
                    decision="DENY",
                    reason="GRANT_ALREADY_CONSUMED",
                    details={"grant_id": grant_id},
                )
                return None, "GRANT_ALREADY_CONSUMED"

            claim_id = f"claim-syn-{len(self.persisted_claims) + 1:05d}"
            grant.consumed = True
            grant.consumed_by_claim_id = claim_id
            self.persisted_claims[claim_id] = {
                "claim_id": claim_id,
                "grant_id": grant_id,
                "binding_digest": grant.binding_digest,
                "target_worker": grant.binding_fields["target_worker"],
                "expires_at": grant.expires_at,
                "lockdown_epoch": grant.lockdown_epoch,
            }
            self.ledger.append(
                ts_utc=self.clock.now,
                actor_id=scheduler_id,
                action="consume",
                decision="ALLOW",
                reason="ATOMIC_CLAIM_RECORDED",
                details={"grant_id": grant_id, "claim_id": claim_id},
            )
            return claim_id, "CLAIMED"

    def worker_prelaunch_recheck(
        self,
        worker_id: str,
        claim_id: str | None,
        grant_id: str,
        workspace_path: str,
        local_capacity_ok: bool = True,
        thermal_headroom_ok: bool = True,
    ) -> tuple[bool, str]:
        if worker_id in self.quarantined_workers or self.fleet_lockdown:
            return False, "WORKER_QUARANTINED_OR_LOCKDOWN"
        if self.clock.rollback_detected or self.authority_age_seconds() > MAX_AUTHORITY_AGE_SECONDS:
            return False, "STALE_AUTHORITY_DENIED"
        if not claim_id or claim_id not in self.persisted_claims:
            return False, "MISSING_MATCHING_TIMIRE_CLAIM"
        claim = self.persisted_claims[claim_id]
        grant = self.grants.get(grant_id)
        if grant is None or claim["grant_id"] != grant_id:
            return False, "CLAIM_GRANT_MISMATCH"
        if claim["target_worker"] != worker_id:
            return False, "WRONG_TARGET_WORKER"
        if self.clock.now >= grant.expires_at:
            return False, "GRANT_EXPIRED"
        if not self.is_path_allowed(worker_id, workspace_path):
            return False, "WORKSPACE_PATH_OUTSIDE_ALLOWLIST"
        if not local_capacity_ok or not thermal_headroom_ok:
            return False, "LOCAL_CAPACITY_OR_THERMAL_DEFERRED_NO_FALLBACK"
        return True, "PRELAUNCH_VERIFIED_FAKE_RUN_ONLY"

    def is_path_allowed(self, worker_id: str, candidate_path: str) -> bool:
        roots = self.worker_allowlisted_roots.get(worker_id, [])
        norm = os.path.normpath(candidate_path)
        if ".." in PurePosixPath(candidate_path).parts:
            return False
        return any(norm == r or norm.startswith(r.rstrip("/") + "/") for r in roots)

    def check_egress_host(self, host: str) -> tuple[bool, str]:
        if host in self.egress_host_allowlist:
            return True, "EGRESS_ALLOWED"
        return False, "SSRF_EGRESS_HOST_DENIED"

    def direct_emergency_lockdown(
        self,
        principal_id: str,
        device_id: str,
        reachable_workers: list[str],
        unreachable_workers: list[str],
    ) -> dict[str, Any]:
        if device_id not in self.enrolled_devices or device_id in self.revoked_devices:
            return {"status": "DENIED_DEVICE_REVOKED", "delivery": {}}
        ok, reason = self.check_actor_action(
            principal_id=principal_id,
            action="quarantine",
            surface="worker_direct_emergency",
            target_org_id=self.org_id,
            target_project_id="proj-syn-alpha",
        )
        if not ok:
            return {"status": reason, "delivery": {}}

        self.fleet_lockdown = True
        self.lockdown_epoch += 1
        self.publication_frozen = True
        delivery: dict[str, str] = {}
        for w in reachable_workers:
            self.quarantined_workers.add(w)
            delivery[w] = "ACKNOWLEDGED"
        for w in unreachable_workers:
            delivery[w] = "UNREACHABLE"

        degraded = False
        try:
            self.ledger.append(
                ts_utc=self.clock.now,
                actor_id=principal_id,
                action="quarantine",
                decision="ALLOW",
                reason="DIRECT_EMERGENCY_LOCKDOWN",
                details={"device_id": device_id, "delivery": delivery},
            )
        except RuntimeError:
            degraded = True
            self.degraded_persistence_reconciliation_required = True

        return {
            "status": (
                "LOCAL_RESTRICTION_APPLIED_DEGRADED_PERSISTENCE"
                if degraded
                else "EMERGENCY_LOCKDOWN_APPLIED"
            ),
            "delivery": delivery,
        }

    def revoke_device(self, revoking_device_id: str, target_device_id: str) -> tuple[bool, str]:
        if revoking_device_id not in self.enrolled_devices or revoking_device_id in self.revoked_devices:
            return False, "REVOKING_DEVICE_UNAUTHORIZED"
        self.revoked_devices.add(target_device_id)
        self.ledger.append(
            ts_utc=self.clock.now,
            actor_id="user-syn-owner-01",
            action="revoke",
            decision="ALLOW",
            reason="DEVICE_REVOKED",
            details={"revoking_device": revoking_device_id, "revoked_device": target_device_id},
        )
        return True, "DEVICE_REVOKED"

    def scoped_recovery(self, action: str, worker_id: str | None = None) -> dict[str, bool]:
        """Separate recovery scopes: never conflate resume_worker, release_lockdown, unfreeze_publication."""
        if self.degraded_persistence_reconciliation_required:
            return {
                "fleet_lockdown": self.fleet_lockdown,
                "publication_frozen": self.publication_frozen,
                "worker_quarantined": worker_id in self.quarantined_workers if worker_id else False,
            }
        if action == "resume_worker" and worker_id:
            self.quarantined_workers.discard(worker_id)
        elif action == "release_lockdown":
            self.fleet_lockdown = False
        elif action == "unfreeze_publication":
            self.publication_frozen = False
        return {
            "fleet_lockdown": self.fleet_lockdown,
            "publication_frozen": self.publication_frozen,
            "worker_quarantined": worker_id in self.quarantined_workers if worker_id else False,
        }

    def worker_reconnect_reconcile(self, worker_id: str, missed_lockdown: bool) -> str:
        if missed_lockdown or self.fleet_lockdown:
            self.quarantined_workers.add(worker_id)
            return "SELF_QUARANTINED_RECONCILIATION_REQUIRED"
        return "CONNECTED_READY"

    def record_ambiguous_dispatch(self, job_id: str) -> str:
        self.ambiguous_dispatches[job_id] = "RECONCILIATION_REQUIRED"
        return self.ambiguous_dispatches[job_id]

    def publish_extract(self, principal_id: str, extract_digest: str) -> tuple[bool, str]:
        ok, reason = self.check_actor_action(
            principal_id=principal_id,
            action="publish",
            surface="publisher_isolated",
            target_org_id=self.org_id,
            target_project_id="proj-syn-alpha",
        )
        if not ok:
            return False, reason
        if self.publication_frozen:
            return False, "PUBLICATION_FROZEN_DENIED"
        if extract_digest not in self.approved_extract_digests:
            return False, "UNAPPROVED_EXTRACT_DIGEST_DENIED"
        return True, "SYNTHETIC_PUBLISH_ALLOWED"


class FakeProviderRegistry:
    """Models the 4+1 non-parity adapter registry (RIALU-005 contract fixtures)."""

    ADAPTERS = {
        "AGY": {"tested_version": "syn-1.0", "attach_private_900s": "CONDITIONAL", "structured_hooks": "SUPPORTED"},
        "Codex": {"tested_version": "syn-1.0", "attach_private_900s": "SUPPORTED", "structured_hooks": "SUPPORTED"},
        "Claude Code": {"tested_version": "syn-1.0", "attach_private_900s": "SUPPORTED", "structured_hooks": "SUPPORTED"},
        "MCode": {"tested_version": "syn-1.0", "attach_private_900s": "UNSUPPORTED", "structured_hooks": "OBSERVATION_ONLY"},
        "Reference5th": {"tested_version": "syn-1.0", "attach_private_900s": "UNSUPPORTED", "structured_hooks": "SUPPORTED"},
    }

    def resolve_mode(self, provider: str, client_version: str) -> dict[str, Any]:
        spec = self.ADAPTERS.get(provider)
        if not spec:
            return {"provider": provider, "mode": "UNSUPPORTED", "parity_implied": False}
        if client_version != spec["tested_version"]:
            return {
                "provider": provider,
                "mode": "OBSERVATION_ONLY",
                "reason": "UNKNOWN_CLIENT_VERSION_DEGRADED",
                "parity_implied": False,
            }
        return {
            "provider": provider,
            "mode": "CONTRACT_FIXTURE_VERIFIED",
            "capabilities": dict(spec),
            "parity_implied": False,
        }

    def handover_session(
        self,
        run_record: dict[str, Any],
        from_session_id: str,
        to_provider: str,
        new_session_id: str,
    ) -> dict[str, Any]:
        updated = json.loads(json.dumps(run_record))
        updated["sessions"].append(
            {
                "session_id": new_session_id,
                "provider": to_provider,
                "resumed_from": from_session_id,
                "prior_evidence_overwritten": False,
            }
        )
        return updated


class FakeFleetEvaluator:
    """Deterministic fake evaluators for P04a, P06a, and COST-001 synthetic fixtures."""

    @staticmethod
    def evaluate_p04a(snapshot: dict[str, Any]) -> dict[str, Any]:
        grace = snapshot["grace_period_seconds"]
        min_signals = snapshot["min_independent_signals"]
        findings = []
        for wl in snapshot["workloads"]:
            if wl.get("active_authorised_run_id"):
                continue
            if wl["coverage"] != "FRESH":
                continue
            if wl["observed_age_seconds"] >= grace and len(wl["signals"]) >= min_signals:
                findings.append(
                    {
                        "workload_id": wl["workload_id"],
                        "machine_id": wl["machine_id"],
                        "kind": wl["kind"],
                        "grouped_pid_count": len(wl["child_pids"]),
                        "signals": list(wl["signals"]),
                        "auto_kill_executed": False,
                    }
                )
        return {
            "watermark_utc": snapshot["watermark_utc"],
            "finding_count": len(findings),
            "findings": findings,
            "coverage_gaps": list(snapshot["coverage_gaps"]),
            "auto_interventions": 0,
        }

    @staticmethod
    def evaluate_p06a(snapshot: dict[str, Any]) -> dict[str, Any]:
        ceil = snapshot["policy_thermal_ceiling_c"]
        req = snapshot["job_request"]
        ranked = []
        excluded = []
        for m in snapshot["machines"]:
            if m["observation_age_seconds"] > MAX_AUTHORITY_AGE_SECONDS:
                excluded.append({"machine_id": m["machine_id"], "reason": "STALE_TELEMETRY"})
                continue
            cpu_margin = ceil["cpu_pkg_max_c"] - m["cpu_temp_c"]
            gpu_margin = ceil["gpu_max_c"] - m["gpu_temp_c"]
            if cpu_margin < ceil["min_headroom_c"] or gpu_margin < ceil["min_headroom_c"]:
                excluded.append({"machine_id": m["machine_id"], "reason": "INSUFFICIENT_THERMAL_HEADROOM"})
                continue
            available_gpus = m["free_gpus"] - m["reserved_gpus"]
            if available_gpus < req["required_gpus"]:
                excluded.append({"machine_id": m["machine_id"], "reason": "RESERVED_BY_COMMITMENT"})
                continue
            if (
                m["free_vram_gb"] < req["required_vram_gb"]
                or m["free_cpu_cores"] < req["required_cpu_cores"]
                or m["free_ram_gb"] < req["required_ram_gb"]
            ):
                excluded.append({"machine_id": m["machine_id"], "reason": "INSUFFICIENT_CAPACITY"})
                continue
            ranked.append(
                {
                    "machine_id": m["machine_id"],
                    "thermal_margin_c": min(cpu_margin, gpu_margin),
                    "free_gpus_after_reservations": available_gpus,
                }
            )
        ranked.sort(key=lambda r: (-r["thermal_margin_c"], -r["free_gpus_after_reservations"], r["machine_id"]))
        return {
            "job_id": req["job_id"],
            "watermark_utc": snapshot["watermark_utc"],
            "job_state_after_recommendation": "HELD",
            "status": "RECOMMENDED" if ranked else "DEFERRED",
            "ranked_targets": ranked,
            "excluded_targets": excluded,
        }

    @staticmethod
    def evaluate_cost_001(cost_fixture: dict[str, Any]) -> dict[str, Any]:
        fx = cost_fixture["fx_rates"]
        known_eur_by_kind: dict[str, float] = {"ACTUAL": 0.0, "ESTIMATE": 0.0, "FORECAST": 0.0}
        unknown_entries = []
        missing_fx_entries = []
        for entry in cost_fixture["entries"]:
            kind = entry["source_kind"]
            if kind == "UNKNOWN" or entry["amount"] is None:
                unknown_entries.append(entry["id"])
                continue
            currency = entry["currency"]
            if currency == "EUR":
                known_eur_by_kind[kind] += float(entry["amount"])
            else:
                fx_key = f"{currency}_TO_EUR"
                if fx_key not in fx:
                    missing_fx_entries.append({"id": entry["id"], "currency": currency, "reason": "FX_UNKNOWN"})
                else:
                    known_eur_by_kind[kind] += round(float(entry["amount"]) * float(fx[fx_key]["rate"]), 2)
        return {
            "period": cost_fixture["period"],
            "period_complete": cost_fixture["period_complete"],
            "incomplete_period_warning": not cost_fixture["period_complete"],
            "known_eur_by_kind": known_eur_by_kind,
            "unknown_entries": unknown_entries,
            "missing_fx_entries": missing_fx_entries,
            "unknown_treated_as_zero": False,
        }
