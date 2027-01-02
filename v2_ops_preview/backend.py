"""
v2_ops_preview/backend.py — Scoped operations-preview controller implementing
all `ops-preview/0.1` GET/POST contracts, reconciliation, transactional intent
ledger, W9 read-model adapter seam, and fail-closed actor/scope/IDOR checks.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Callable, Optional

from v2_ops_preview.adapter_seam import (
    CODER_MANIFESTS,
    FakeExecutorAdapter,
    WorkspaceReadModelBridge,
    build_coder_manifests,
    stage_safe_argv,
)
from v2_ops_preview.contracts import (
    AUTH_METHODS,
    CONCRETE_CODERS,
    FIRSTLIGHT_BY_UID,
    PERMISSION_PROFILES,
    REVIEW_DISPOSITIONS,
    SESSION_OPERATIONS,
    WORK_INTENT_CODERS,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewNotFoundError,
    OpsPreviewValidationError,
    PreviewScope,
    assert_no_secrets,
    canonical_json,
    format_utc,
    make_envelope,
    make_post_response,
    new_preview_uid,
    parse_strict_utc,
    payload_sha256,
    resolve_preview_scope,
    utc_now,
    validate_uid,
)
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle
from v2_ops_preview.ledger import OpsPreviewLedger
from v2_ops_preview.reconciliation import reconcile_portfolio


class OpsPreviewBackend:
    """Testable controller for the Wave 11 disposable operations-preview seam."""

    def __init__(
        self,
        db_path: Path,
        *,
        fixture_bundle: Optional[dict[str, Any]] = None,
        coverage_mode: str = "default",
        as_of_utc: Optional[str] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.fixture_bundle = (
            copy.deepcopy(fixture_bundle)
            if fixture_bundle is not None
            else build_synthetic_ops_fixture_bundle(coverage_mode=coverage_mode)
        )
        self.as_of_utc = as_of_utc or str(self.fixture_bundle["as_of_utc"])
        self.ledger = OpsPreviewLedger(self.db_path)
        self.executor = FakeExecutorAdapter()
        self.w9_bridge = WorkspaceReadModelBridge(
            self.fixture_bundle.get("w9_read_models", {}),
            as_of_utc=self.as_of_utc,
        )

    # ── Internal Lookup & Scope Enforcement ──────────────────────────────────

    def _find_project_raw(self, project_uid: str) -> Optional[dict[str, Any]]:
        for p in self.fixture_bundle.get("projects", []):
            if p["project_uid"] == project_uid:
                return p
        return None

    def _find_brief_raw(self, brief_uid: str) -> Optional[dict[str, Any]]:
        for b in self.fixture_bundle.get("brief_registrations", []):
            if b["brief_uid"] == brief_uid:
                return b
        return None

    def _assert_project_in_scope(self, project_uid: str, scope: PreviewScope) -> dict[str, Any]:
        proj = self._find_project_raw(project_uid)
        if proj is None:
            raise OpsPreviewNotFoundError(f"Project {project_uid!r} not found.")
        cls = str(proj.get("access_classification") or "internal")
        prg = str(proj.get("programme_uid") or "")
        if not scope.allows_classification(cls) or not scope.allows_programme(prg):
            raise OpsPreviewAccessDeniedError(
                f"Access denied to project {project_uid!r} under scope {scope.selected!r}."
            )
        return proj

    def _assert_brief_in_scope(self, brief_uid: str, scope: PreviewScope) -> tuple[dict[str, Any], dict[str, Any]]:
        brf = self._find_brief_raw(brief_uid)
        if brf is None:
            raise OpsPreviewNotFoundError(f"Brief {brief_uid!r} not found.")
        proj = self._find_project_raw(str(brf["project_uid"]))
        if proj is None:
            raise OpsPreviewNotFoundError(f"Parent project for brief {brief_uid!r} not found.")
        b_cls = str(brf.get("access_classification") or "internal")
        p_cls = str(proj.get("access_classification") or "internal")
        p_prg = str(proj.get("programme_uid") or "")
        if (
            not scope.allows_classification(b_cls)
            or not scope.allows_classification(p_cls)
            or not scope.allows_programme(p_prg)
        ):
            raise OpsPreviewAccessDeniedError(
                f"Access denied to brief {brief_uid!r} under scope {scope.selected!r}."
            )
        return brf, proj

    def _get_reconciled_brief(
        self,
        brief_uid: str,
        scope: PreviewScope,
        *,
        as_of_utc: Optional[str] = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        brf_raw, proj_raw = self._assert_brief_in_scope(brief_uid, scope)
        states = self.ledger.get_all_brief_states()
        rec = reconcile_portfolio(
            self.fixture_bundle,
            scope=scope,
            ledger_brief_states=states,
            as_of_utc=as_of_utc or self.as_of_utc,
            project_uid=str(proj_raw["project_uid"]),
            view="index" if brf_raw.get("is_archived") else "all",
        )
        for p in rec["projects"]:
            for b in p["briefs"]:
                if b["brief_uid"] == brief_uid:
                    return b, p
        raise OpsPreviewNotFoundError(f"Brief {brief_uid!r} not available in reconciled portfolio.")

    # ── GET Endpoints (`ops-preview/0.1`) ────────────────────────────────────

    def handle_get_portfolio(
        self,
        scope_name: Optional[str] = "owner",
        *,
        programme_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        query: str = "",
        view: str = "all",
        as_of_utc: Optional[str] = None,
    ) -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        if view not in {"attention", "all", "running", "index"}:
            raise OpsPreviewValidationError(
                f"Invalid portfolio view {view!r}; expected attention, all, running, or index."
            )
        # Fail-closed IDOR check if caller requests a specific restricted project_uid
        if project_uid and project_uid != "all":
            self._assert_project_in_scope(project_uid, scope)
        if programme_uid and programme_uid != "all":
            if not scope.allows_programme(programme_uid):
                raise OpsPreviewAccessDeniedError(
                    f"Access denied to programme {programme_uid!r} under scope {scope.selected!r}."
                )

        states = self.ledger.get_all_brief_states()
        effective_as_of = as_of_utc or self.as_of_utc
        rec = reconcile_portfolio(
            self.fixture_bundle,
            scope=scope,
            ledger_brief_states=states,
            as_of_utc=effective_as_of,
            programme_uid=programme_uid,
            project_uid=project_uid,
            query=query,
            view=view,
        )
        return make_envelope(scope, effective_as_of, rec)

    def handle_get_project_detail(self, scope_name: Optional[str], project_uid: str) -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        self._assert_project_in_scope(project_uid, scope)
        states = self.ledger.get_all_brief_states()
        rec = reconcile_portfolio(
            self.fixture_bundle,
            scope=scope,
            ledger_brief_states=states,
            as_of_utc=self.as_of_utc,
            project_uid=project_uid,
            view="all",
        )
        if not rec["projects"]:
            raise OpsPreviewNotFoundError(f"Project {project_uid!r} not found.")
        return make_envelope(scope, self.as_of_utc, {"project": rec["projects"][0]})

    def handle_get_brief_detail(self, scope_name: Optional[str], brief_uid: str) -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        brief_obj, proj_obj = self._get_reconciled_brief(brief_uid, scope)
        history = self.ledger.list_decision_events(
            allowed_classifications=scope.allowed_classifications,
            brief_uid=brief_uid,
        )
        linked_intents = self.ledger.list_work_intents(
            allowed_classifications=scope.allowed_classifications,
            brief_uid=brief_uid,
        )
        return make_envelope(
            scope,
            self.as_of_utc,
            {
                "brief": brief_obj,
                "project": {
                    "project_uid": proj_obj["project_uid"],
                    "name": proj_obj["name"],
                    "programme_uid": proj_obj["programme_uid"],
                    "primary_worker_uid": proj_obj["primary_worker_uid"],
                    "deployment": proj_obj["deployment"],
                },
                "decision_history": history,
                "linked_work_intents": linked_intents,
            },
        )

    def handle_get_sessions(self, scope_name: Optional[str] = "owner") -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        all_sessions = self.ledger.list_sessions(
            allowed_classifications=scope.allowed_classifications,
            allowed_programmes=scope.allowed_programme_uids,
        )
        # Strict separation: simulated native IDs NEVER mixed into observed (real-equivalent) list!
        observed = [s for s in all_sessions if not s["is_simulated"]]
        simulated = [s for s in all_sessions if s["is_simulated"]]
        return make_envelope(
            scope,
            self.as_of_utc,
            {
                "sessions": observed,
                "simulated_sessions": simulated,
                "simulated_mixed_into_real": False,
                "session_intents": self.ledger.list_session_intents(
                    allowed_classifications=scope.allowed_classifications,
                ),
            },
        )

    def handle_get_workers(self, scope_name: Optional[str] = "owner") -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        workers = copy.deepcopy(self.fixture_bundle.get("workers", []))
        return make_envelope(
            scope,
            self.as_of_utc,
            {
                "workers": workers,
                "coder_manifests": build_coder_manifests(),
                "recommendation_only": True,
                "reservation_implied": False,
                "quota_inferred_from_cpu_load": False,
            },
        )

    def handle_get_decisions(
        self,
        scope_name: Optional[str] = "owner",
        *,
        brief_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        disposition: Optional[str] = None,
    ) -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        if brief_uid:
            self._assert_brief_in_scope(brief_uid, scope)
        if project_uid:
            self._assert_project_in_scope(project_uid, scope)
        events = self.ledger.list_decision_events(
            allowed_classifications=scope.allowed_classifications,
            brief_uid=brief_uid,
            project_uid=project_uid,
            disposition=disposition,
        )
        work_intents = self.ledger.list_work_intents(
            allowed_classifications=scope.allowed_classifications,
            brief_uid=brief_uid,
            project_uid=project_uid,
        )
        return make_envelope(
            scope,
            self.as_of_utc,
            {
                "decisions": events,
                "work_intents": work_intents,
                "corrections": self.ledger.list_corrections() if scope.actor_role == "owner" else [],
                "dec001_proposal_only": True,
                "original_scientific_results_preserved": True,
            },
        )

    def handle_get_decisions_export(
        self,
        scope_name: Optional[str] = "owner",
        *,
        brief_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        scope = resolve_preview_scope(scope_name)
        if brief_uid:
            self._assert_brief_in_scope(brief_uid, scope)
        decisions = self.handle_get_decisions(scope_name, brief_uid=brief_uid)
        snapshots = self.ledger.get_evidence_snapshots()
        # Only export evidence snapshots belonging to briefs in caller's scope!
        scoped_evidence: list[dict[str, Any]] = []
        for ev_ref, snap in sorted(snapshots.items()):
            b_uid = str(snap["brief_uid"])
            brf = self._find_brief_raw(b_uid)
            if brf is None:
                continue
            if brief_uid and b_uid != brief_uid:
                continue
            proj = self._find_project_raw(str(brf["project_uid"]))
            if proj is None:
                continue
            if not scope.allows_classification(str(brf.get("access_classification") or "internal")):
                continue
            if not scope.allows_programme(str(proj.get("programme_uid") or "")):
                continue
            scoped_evidence.append({
                "evidence_ref": ev_ref,
                "brief_uid": b_uid,
                "classification": snap["classification"],
                "scientific_verdict": snap["scientific_verdict"],
                "failed_gates": snap["failed_gates"],
                "git_commit": snap["git_commit"],
                "report_path": snap["report_path"],
            })
        return make_envelope(
            scope,
            self.as_of_utc,
            {
                "export_kind": "ops_preview_decisions_and_evidence",
                "original_scientific_results_preserved": True,
                "evidence_snapshots": scoped_evidence,
                "decisions": decisions["decisions"],
                "work_intents": decisions["work_intents"],
            },
        )

    # ── POST /review-intents ─────────────────────────────────────────────────

    def handle_post_review_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
        *,
        fault_injector: Optional[Callable[[str], None]] = None,
    ) -> tuple[int, dict[str, Any]]:
        scope = resolve_preview_scope(scope_name)
        assert_no_secrets(body)
        if not isinstance(body, dict):
            raise OpsPreviewValidationError("Request body must be a JSON object.")

        request_uid = validate_uid(body.get("request_uid"), field_name="request_uid")
        brief_uid = validate_uid(body.get("brief_uid"), field_name="brief_uid")
        evidence_ref = validate_uid(body.get("evidence_ref"), field_name="evidence_ref")
        disposition = str(body.get("disposition") or "").strip()
        if disposition not in REVIEW_DISPOSITIONS:
            raise OpsPreviewValidationError(
                f"Invalid disposition {disposition!r}; expected one of {sorted(REVIEW_DISPOSITIONS)}."
            )

        expected_rev = body.get("expected_revision")
        if isinstance(expected_rev, bool) or not isinstance(expected_rev, int) or expected_rev < 1:
            raise OpsPreviewValidationError("expected_revision must be a positive integer.")

        note_raw = body.get("note")
        if note_raw is not None and not isinstance(note_raw, str):
            raise OpsPreviewValidationError("note must be a string when supplied.")
        note = note_raw.strip() if isinstance(note_raw, str) and note_raw.strip() else None

        revisit_at: Optional[str] = None
        if disposition == "defer":
            if not body.get("revisit_at"):
                raise OpsPreviewValidationError("disposition='defer' requires explicit revisit_at UTC timestamp.")
            revisit_dt = parse_strict_utc(body.get("revisit_at"), field_name="revisit_at")
            revisit_at = format_utc(revisit_dt)
        elif body.get("revisit_at") is not None:
            revisit_dt = parse_strict_utc(body.get("revisit_at"), field_name="revisit_at")
            revisit_at = format_utc(revisit_dt)

        follow_on_cfg = body.get("follow_on_intent")
        if follow_on_cfg is not None and not isinstance(follow_on_cfg, dict):
            raise OpsPreviewValidationError("follow_on_intent must be an object when provided.")

        # Canonical payload digest for idempotency check
        canonical_req = {
            "brief_uid": brief_uid,
            "expected_revision": expected_rev,
            "evidence_ref": evidence_ref,
            "disposition": disposition,
            "note": note,
            "revisit_at": revisit_at,
            "follow_on_intent": follow_on_cfg,
        }
        digest = payload_sha256(canonical_req)
        actor_key = f"{scope.selected}:{scope.actor_id}"
        now = utc_now()

        # Scope & role checks BEFORE ledger mutation (fail-closed IDOR!)
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(
                f"Scope {scope.selected!r} ({scope.actor_role}) is read-only and cannot submit review intents."
            )
        brf_obj, proj_obj = self._get_reconciled_brief(brief_uid, scope)

        # Hosted assistant may propose (request_revision, defer, follow_on) ONLY, NEVER accept_bounded!
        if disposition == "accept_bounded" and not scope.can_record_demo_decision:
            raise OpsPreviewAccessDeniedError(
                f"Role {scope.actor_role!r} cannot record accept_bounded; hosted assistants may propose only."
            )

        # Verify evidence_ref belongs to this brief
        valid_ev_refs = {e["evidence_ref"] for e in brf_obj["evidence_refs"]}
        if evidence_ref not in valid_ev_refs:
            raise OpsPreviewValidationError(
                f"evidence_ref {evidence_ref!r} does not match any reconciled evidence for brief {brief_uid!r}."
            )

        # CRITICAL SCIENTIFIC INVARIANT: Block accept_bounded for blocked/failed/withheld/unverified/conflicting!
        if disposition == "accept_bounded":
            if not brf_obj["next_action"]["admissible_for_accept"]:
                reasons = "; ".join(brf_obj["next_action"].get("blocking_reasons") or ["Evidence not admissible."])
                raise OpsPreviewAccessDeniedError(
                    f"Scientific acceptance blocked for {brief_uid!r}: {reasons} "
                    "Use retain_block, request_revision, follow_on, or decline while keeping failed gates intact."
                )

        # Validate follow_on parameters before entering transaction
        follow_on_builder: Optional[Callable[[Any], tuple[str, str]]] = None
        if disposition == "follow_on":
            fo_instruction = (
                str((follow_on_cfg or {}).get("instruction") or "").strip()
                or note
                or f"Follow-on corrective work for {brief_uid} referencing {evidence_ref}."
            )
            fo_coder = str((follow_on_cfg or {}).get("coder") or "auto").strip()
            fo_worker = str((follow_on_cfg or {}).get("worker") or "auto").strip()
            fo_profile = str((follow_on_cfg or {}).get("permission_profile") or "standard_coding").strip()
            if fo_coder not in WORK_INTENT_CODERS:
                raise OpsPreviewValidationError(f"Invalid follow-on coder: {fo_coder!r}")
            if fo_profile not in PERMISSION_PROFILES:
                raise OpsPreviewValidationError(f"Invalid follow-on permission_profile: {fo_profile!r}")
            if fo_worker != "auto":
                if fo_worker not in FIRSTLIGHT_BY_UID:
                    raise OpsPreviewValidationError(f"Unknown follow-on worker: {fo_worker!r}")
                if FIRSTLIGHT_BY_UID[fo_worker]["policy_excluded"]:
                    raise OpsPreviewAccessDeniedError(
                        f"Worker {fo_worker!r} is excluded by default owner workload policy."
                    )

            resolved_coder = "agy" if fo_coder == "auto" else fo_coder
            staged = stage_safe_argv(
                coder=resolved_coder,
                operation="start",
                instruction=fo_instruction,
                permission_profile=fo_profile,
            )

            def _build_linked(conn: Any) -> tuple[str, str]:
                return self.ledger.insert_work_intent_in_tx(
                    conn,
                    request_uid=f"{request_uid}:follow_on",
                    project_uid=str(proj_obj["project_uid"]),
                    brief_uid=brief_uid,
                    source_conversation_ref=None,
                    instruction=fo_instruction,
                    coder=fo_coder,
                    worker=fo_worker,
                    permission_profile=fo_profile,
                    source_evidence_refs=[evidence_ref],
                    project_resolution_proposal={
                        "mode": "reuse_existing_project",
                        "project_uid": proj_obj["project_uid"],
                        "project_name": proj_obj["name"],
                        "mutated_live_registry": False,
                    },
                    repo_resolution_proposal={
                        "mode": "reuse_declared_repo_proposal_only",
                        "repo_hint": proj_obj.get("repo_hint"),
                        "repo_created": False,
                        "worktree_mutated": False,
                    },
                    staged_argv=staged,
                    hold_reason="Linked follow-on work intent held pending independent private authority.",
                    actor_id=scope.actor_id,
                    actor_role=scope.actor_role,
                    access_classification=str(brf_obj["access_classification"]),
                    now_utc=now,
                )

            follow_on_builder = _build_linked

        with self.ledger.write_transaction() as conn:
            dup = self.ledger.lookup_idempotency(
                conn,
                endpoint="/review-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
            )
            if dup is not None:
                return dup

            rec = self.ledger.record_review_decision_in_tx(
                conn,
                request_uid=request_uid,
                brief_uid=brief_uid,
                project_uid=str(proj_obj["project_uid"]),
                expected_revision=expected_rev,
                evidence_ref=evidence_ref,
                disposition=disposition,
                note=note,
                revisit_at=revisit_at,
                actor_id=scope.actor_id,
                actor_role=scope.actor_role,
                access_classification=str(brf_obj["access_classification"]),
                now_utc=now,
                follow_on_builder=follow_on_builder,
                fault_injector=fault_injector,
            )

            resp = make_post_response(
                scope=scope,
                generated_at=now,
                request_uid=request_uid,
                status="recorded_demo",
                reason=(
                    f"Simulated preview disposition {disposition!r} recorded as DEC-001 proposal only; "
                    "not a real owner approval and scientific verdict remains immutable."
                ),
                revision=rec["new_revision"],
                receipt_uid=rec["receipt_uid"],
                extra={
                    "simulated_demo_only": True,
                    "real_approval_granted": False,
                    "dec001_mapping": {
                        "state": "proposal",
                        "authority_mode": "simulated_inert",
                    },
                    "brief_uid": brief_uid,
                    "disposition": disposition,
                    "evidence_ref": evidence_ref,
                    "revisit_at": revisit_at,
                    "linked_intent_uid": rec["linked_intent_uid"],
                    "linked_intent_receipt_uid": rec["linked_intent_receipt_uid"],
                    "scientific_verdict_unchanged": brf_obj["verdict"],
                    "deduplicated": False,
                },
            )
            self.ledger.store_idempotency(
                conn,
                endpoint="/review-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
                receipt_uid=rec["receipt_uid"],
                http_status=201,
                response_payload=resp,
                now_utc=now,
            )
            return 201, resp

    # ── POST /work-intents ───────────────────────────────────────────────────

    def handle_post_work_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
    ) -> tuple[int, dict[str, Any]]:
        scope = resolve_preview_scope(scope_name)
        assert_no_secrets(body)
        if not isinstance(body, dict):
            raise OpsPreviewValidationError("Request body must be a JSON object.")
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(
                f"Scope {scope.selected!r} ({scope.actor_role}) cannot submit work intents."
            )

        request_uid = validate_uid(body.get("request_uid"), field_name="request_uid")
        instruction = str(body.get("instruction") or "").strip()
        if not instruction:
            raise OpsPreviewValidationError("instruction must be non-empty.")

        coder = str(body.get("coder") or "auto").strip()
        if coder not in WORK_INTENT_CODERS:
            raise OpsPreviewValidationError(
                f"Invalid coder {coder!r}; expected one of {sorted(WORK_INTENT_CODERS)}."
            )

        worker = str(body.get("worker") or "auto").strip()
        if worker != "auto":
            if worker not in FIRSTLIGHT_BY_UID:
                raise OpsPreviewValidationError(f"Unknown worker_uid {worker!r}.")
            if FIRSTLIGHT_BY_UID[worker]["policy_excluded"]:
                raise OpsPreviewAccessDeniedError(
                    f"Worker {worker!r} (Rose) is excluded by default owner workload policy."
                )

        permission_profile = str(body.get("permission_profile") or "standard_coding").strip()
        if permission_profile not in PERMISSION_PROFILES:
            raise OpsPreviewValidationError(
                f"Invalid permission_profile {permission_profile!r}; expected read_only_review or standard_coding."
            )

        project_uid = body.get("project_uid")
        brief_uid = body.get("brief_uid")
        source_conversation_ref = body.get("source_conversation_ref")
        source_evidence_refs = body.get("source_evidence_refs") or []
        if not isinstance(source_evidence_refs, list) or not all(isinstance(x, str) for x in source_evidence_refs):
            raise OpsPreviewValidationError("source_evidence_refs must be a list of strings.")

        expected_revision = body.get("expected_revision")
        if expected_revision is not None and (
            isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1
        ):
            raise OpsPreviewValidationError("expected_revision must be a positive integer when provided.")

        access_cls = "internal"
        proj_meta: Optional[dict[str, Any]] = None
        if project_uid is not None:
            project_uid = validate_uid(project_uid, field_name="project_uid")
            proj_meta = self._assert_project_in_scope(project_uid, scope)
            access_cls = str(proj_meta.get("access_classification") or "internal")

        if brief_uid is not None:
            brief_uid = validate_uid(brief_uid, field_name="brief_uid")
            brf_raw, brf_proj = self._assert_brief_in_scope(brief_uid, scope)
            if project_uid is not None and str(brf_proj["project_uid"]) != project_uid:
                raise OpsPreviewValidationError(
                    f"brief_uid {brief_uid!r} does not belong to project_uid {project_uid!r}."
                )
            project_uid = str(brf_proj["project_uid"])
            proj_meta = brf_proj
            access_cls = str(brf_raw.get("access_classification") or access_cls)

        proposed_project_name = str(body.get("proposed_project_name") or "").strip() or None
        proposed_repo_name = str(body.get("proposed_repo_name") or "").strip() or None

        project_proposal = (
            {
                "mode": "reuse_existing_project",
                "project_uid": proj_meta["project_uid"],
                "project_name": proj_meta["name"],
                "mutated_live_registry": False,
            }
            if proj_meta is not None
            else {
                "mode": "propose_new_project_registration",
                "proposed_project_name": proposed_project_name or "Untitled Synthetic Project Proposal",
                "project_created": False,
                "mutated_live_registry": False,
            }
        )
        repo_proposal = {
            "mode": "reuse_existing_repo_proposal" if proj_meta and proj_meta.get("repo_hint") else "propose_new_repo",
            "repo_hint": (proj_meta.get("repo_hint") if proj_meta else None) or proposed_repo_name or "synth-org/proposed-repo",
            "repo_created": False,
            "worktree_mutated": False,
        }

        recommended_coder = "agy" if coder == "auto" else coder
        recommended_worker = "wrk_poppy" if worker == "auto" else worker
        staged = stage_safe_argv(
            coder=recommended_coder,
            operation="start",
            instruction=instruction,
            permission_profile=permission_profile,
        )

        hold_reasons = [
            "Independent private authority grant is required before dispatch (authority_conferred=0).",
            "No repository creation, worktree mutation, budget approval, or provider invocation is performed in preview.",
        ]
        if recommended_worker == "wrk_lava":
            hold_reasons.append("Target worker wrk_lava telemetry is stale; eligibility is unknown.")

        canonical_req = {
            "project_uid": project_uid,
            "brief_uid": brief_uid,
            "source_conversation_ref": source_conversation_ref,
            "instruction": instruction,
            "coder": coder,
            "worker": worker,
            "permission_profile": permission_profile,
            "source_evidence_refs": list(source_evidence_refs),
            "expected_revision": expected_revision,
            "proposed_project_name": proposed_project_name,
            "proposed_repo_name": proposed_repo_name,
        }
        digest = payload_sha256(canonical_req)
        actor_key = f"{scope.selected}:{scope.actor_id}"
        now = utc_now()

        with self.ledger.write_transaction() as conn:
            dup = self.ledger.lookup_idempotency(
                conn,
                endpoint="/work-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
            )
            if dup is not None:
                return dup

            if brief_uid is not None and expected_revision is not None:
                row = conn.execute(
                    "SELECT revision FROM ops_preview_brief_state WHERE brief_uid = ?",
                    (brief_uid,),
                ).fetchone()
                if row is not None and int(row["revision"]) != expected_revision:
                    raise OpsPreviewConflictError(
                        f"Stale revision on {brief_uid!r}: expected {expected_revision}, current {int(row['revision'])}.",
                        current_revision=int(row["revision"]),
                    )

            intent_uid, receipt_uid = self.ledger.insert_work_intent_in_tx(
                conn,
                request_uid=request_uid,
                project_uid=project_uid,
                brief_uid=brief_uid,
                source_conversation_ref=str(source_conversation_ref) if source_conversation_ref else None,
                instruction=instruction,
                coder=coder,
                worker=worker,
                permission_profile=permission_profile,
                source_evidence_refs=list(source_evidence_refs),
                project_resolution_proposal=project_proposal,
                repo_resolution_proposal=repo_proposal,
                staged_argv=staged,
                hold_reason=" ".join(hold_reasons),
                actor_id=scope.actor_id,
                actor_role=scope.actor_role,
                access_classification=access_cls,
                now_utc=now,
            )

            self.ledger.append_audit(
                conn,
                endpoint="/work-intents",
                request_uid=request_uid,
                receipt_uid=receipt_uid,
                outcome_status="held",
                actor_id=scope.actor_id,
                actor_role=scope.actor_role,
                detail={
                    "intent_uid": intent_uid,
                    "project_uid": project_uid,
                    "brief_uid": brief_uid,
                    "coder": coder,
                    "worker": worker,
                    "source_conversation_ref": source_conversation_ref,
                },
                now_utc=now,
            )

            resp = make_post_response(
                scope=scope,
                generated_at=now,
                request_uid=request_uid,
                status="held",
                reason=" ".join(hold_reasons),
                revision=1,
                receipt_uid=receipt_uid,
                extra={
                    "intent_uid": intent_uid,
                    "held_reasons": hold_reasons,
                    "recommended_coder": recommended_coder,
                    "recommended_worker": recommended_worker,
                    "project_resolution_proposal": project_proposal,
                    "repo_resolution_proposal": repo_proposal,
                    "staged_argv": staged,
                    "source_conversation_ref": source_conversation_ref,
                    "deduplicated": False,
                },
            )
            self.ledger.store_idempotency(
                conn,
                endpoint="/work-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
                receipt_uid=receipt_uid,
                http_status=201,
                response_payload=resp,
                now_utc=now,
            )
            return 201, resp

    # ── POST /session-intents ────────────────────────────────────────────────

    def handle_post_session_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
    ) -> tuple[int, dict[str, Any]]:
        scope = resolve_preview_scope(scope_name)
        assert_no_secrets(body)
        if not isinstance(body, dict):
            raise OpsPreviewValidationError("Request body must be a JSON object.")
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(
                f"Scope {scope.selected!r} ({scope.actor_role}) cannot submit session intents."
            )

        request_uid = validate_uid(body.get("request_uid"), field_name="request_uid")
        session_uid = validate_uid(body.get("session_uid"), field_name="session_uid")
        operation = str(body.get("operation") or "").strip()
        if operation not in SESSION_OPERATIONS:
            raise OpsPreviewValidationError(
                f"Invalid session operation {operation!r}; expected one of {sorted(SESSION_OPERATIONS)}."
            )

        expected_rev = body.get("expected_revision")
        if isinstance(expected_rev, bool) or not isinstance(expected_rev, int) or expected_rev < 1:
            raise OpsPreviewValidationError("expected_revision must be a positive integer.")

        instruction = str(body.get("instruction") or "").strip() or None
        target_coder = str(body.get("target_coder") or "").strip() or None
        target_worker = str(body.get("target_worker") or "").strip() or None

        if target_coder is not None and target_coder not in WORK_INTENT_CODERS:
            raise OpsPreviewValidationError(f"Invalid target_coder: {target_coder!r}")
        if target_worker is not None and target_worker != "auto":
            if target_worker not in FIRSTLIGHT_BY_UID:
                raise OpsPreviewValidationError(f"Unknown target_worker: {target_worker!r}")
            if FIRSTLIGHT_BY_UID[target_worker]["policy_excluded"]:
                raise OpsPreviewAccessDeniedError(
                    f"Target worker {target_worker!r} (Rose) is excluded by default owner workload policy."
                )

        # Scope & IDOR check on session
        ses = self.ledger.get_session(session_uid)
        if ses is None:
            raise OpsPreviewNotFoundError(f"Session {session_uid!r} not found.")
        if (
            not scope.allows_classification(str(ses["access_classification"]))
            or not scope.allows_programme(str(ses["programme_uid"]))
        ):
            raise OpsPreviewAccessDeniedError(
                f"Access denied to session {session_uid!r} under scope {scope.selected!r}."
            )

        canonical_req = {
            "session_uid": session_uid,
            "expected_revision": expected_rev,
            "operation": operation,
            "instruction": instruction,
            "target_coder": target_coder,
            "target_worker": target_worker,
            "expected_coder": body.get("expected_coder"),
            "expected_native_session_ref": body.get("expected_native_session_ref"),
            "expected_worker_uid": body.get("expected_worker_uid"),
            "expected_worktree_ref": body.get("expected_worktree_ref"),
            "expected_generation": body.get("expected_generation"),
        }
        digest = payload_sha256(canonical_req)
        actor_key = f"{scope.selected}:{scope.actor_id}"
        now = utc_now()

        with self.ledger.write_transaction() as conn:
            dup = self.ledger.lookup_idempotency(
                conn,
                endpoint="/session-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
            )
            if dup is not None:
                return dup

            row = conn.execute(
                "SELECT * FROM ops_preview_sessions WHERE session_uid = ?",
                (session_uid,),
            ).fetchone()
            if row is None:
                raise OpsPreviewNotFoundError(f"Session {session_uid!r} not found.")

            current_rev = int(row["revision"])
            if current_rev != expected_rev:
                raise OpsPreviewConflictError(
                    f"Stale session revision on {session_uid!r}: expected {expected_rev}, current {current_rev}.",
                    current_revision=current_rev,
                )

            coder = str(row["coder"])
            worker_uid = str(row["worker_uid"])
            native_ref = row["native_session_ref"]
            worktree_ref = row["worktree_ref"]
            generation = int(row["worktree_generation"])
            auth_state = str(row["auth_state"])

            binding_verified = True
            linked_intent_uid: Optional[str] = None
            staged_argv: Optional[dict[str, Any]] = None
            status = "held"
            hold_reasons: list[str] = []

            if operation == "resume":
                manifest = CODER_MANIFESTS.get(coder, {})
                # Exact binding requirements: coder, native ID, worker, worktree, generation!
                if not native_ref:
                    binding_verified = False
                    hold_reasons.append(
                        "Native session identity is missing/unknown; resume is held rather than falling back to latest."
                    )
                if not manifest.get("headless_native_resume_qualified", False):
                    binding_verified = False
                    hold_reasons.append(
                        f"Coder {coder!r} headless native resume is unqualified; use cross-session handoff instead."
                    )
                if auth_state != "verified_demo":
                    binding_verified = False
                    hold_reasons.append(
                        f"Worker {worker_uid} coder auth state is {auth_state!r}; re-authentication required before resume."
                    )
                # Explicit caller binding checks if supplied
                if body.get("expected_coder") and body["expected_coder"] != coder:
                    binding_verified = False
                    hold_reasons.append("Coder binding mismatch; cross-coder continuation requires handoff.")
                if body.get("expected_native_session_ref") and body["expected_native_session_ref"] != native_ref:
                    binding_verified = False
                    hold_reasons.append("Native session reference mismatch; resume held.")
                if body.get("expected_worker_uid") and body["expected_worker_uid"] != worker_uid:
                    binding_verified = False
                    hold_reasons.append("Worker binding mismatch; cross-worker continuation requires handoff.")
                if body.get("expected_worktree_ref") and body["expected_worktree_ref"] != worktree_ref:
                    binding_verified = False
                    hold_reasons.append("Worktree binding mismatch; resume held.")
                if body.get("expected_generation") is not None and int(body["expected_generation"]) != generation:
                    binding_verified = False
                    hold_reasons.append("Worktree generation mismatch (stale identity); resume held.")

                if binding_verified:
                    staged_argv = stage_safe_argv(
                        coder=coder,
                        operation="resume",
                        instruction=instruction or "Continue from last safe checkpoint.",
                        native_session_ref=str(native_ref),
                    )
                    hold_reasons.append(
                        "Exact native resume binding verified in preview; held pending independent private authority."
                    )

            elif operation == "handoff":
                # Cross-worker or cross-coder handoff creates a NEW held intent preserving original session!
                h_coder = target_coder or coder
                h_worker = target_worker or worker_uid
                h_instr = instruction or f"Continue from checkpoint of session {session_uid} preserving prior evidence."
                resolved_c = "agy" if h_coder == "auto" else h_coder
                staged_argv = stage_safe_argv(
                    coder=resolved_c,
                    operation="start",
                    instruction=h_instr,
                )
                linked_intent_uid, _ = self.ledger.insert_work_intent_in_tx(
                    conn,
                    request_uid=f"{request_uid}:handoff",
                    project_uid=str(row["project_uid"]),
                    brief_uid=str(row["brief_uid"]),
                    source_conversation_ref=f"session_handoff:{session_uid}",
                    instruction=h_instr,
                    coder=h_coder,
                    worker=h_worker,
                    permission_profile="standard_coding",
                    source_evidence_refs=[f"session:{session_uid}:gen:{generation}"],
                    project_resolution_proposal={
                        "mode": "reuse_existing_project",
                        "project_uid": str(row["project_uid"]),
                        "mutated_live_registry": False,
                    },
                    repo_resolution_proposal={
                        "mode": "new_isolated_worktree_proposal",
                        "source_worktree_ref": worktree_ref,
                        "worktree_mutated": False,
                    },
                    staged_argv=staged_argv,
                    hold_reason="Cross-worker/coder handoff creates a new held intent; original session preserved.",
                    actor_id=scope.actor_id,
                    actor_role=scope.actor_role,
                    access_classification=str(row["access_classification"]),
                    now_utc=now,
                )
                hold_reasons.append(
                    "Created new held handoff work intent referencing prior session checkpoint; original session preserved."
                )

            elif operation == "pause_at_checkpoint":
                hold_reasons.append(
                    "Safe turn-boundary checkpoint pause intent held; generic process SIGSTOP is NEVER used as a safe checkpoint."
                )
            elif operation == "queue_followup":
                if not instruction:
                    raise OpsPreviewValidationError("queue_followup requires a non-empty instruction.")
                hold_reasons.append(
                    "Follow-up turn queued at safe boundary as a held preview intent; no live input injected."
                )
            else:  # cancel
                hold_reasons.append(
                    "Cancellation intent held in preview; original evidence and session history retained."
                )

            new_rev = current_rev + 1
            si_uid = new_preview_uid("sesint")
            receipt_uid = new_preview_uid("rcpt")

            conn.execute(
                """
                INSERT INTO ops_preview_session_intents (
                    session_intent_uid, receipt_uid, request_uid, session_uid,
                    operation, instruction, target_coder, target_worker, linked_intent_uid,
                    binding_verified, safe_checkpoint_only, generic_sigstop_used,
                    status, hold_reason, prior_revision, new_revision,
                    authority_conferred, dispatch_performed, actor_id, actor_role,
                    access_classification, recorded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?)
                """,
                (
                    si_uid,
                    receipt_uid,
                    request_uid,
                    session_uid,
                    operation,
                    instruction,
                    target_coder,
                    target_worker,
                    linked_intent_uid,
                    1 if binding_verified else 0,
                    status,
                    " ".join(hold_reasons),
                    current_rev,
                    new_rev,
                    scope.actor_id,
                    scope.actor_role,
                    str(row["access_classification"]),
                    now,
                ),
            )
            conn.execute(
                "UPDATE ops_preview_sessions SET revision = ? WHERE session_uid = ? AND revision = ?",
                (new_rev, session_uid, current_rev),
            )

            self.ledger.append_audit(
                conn,
                endpoint="/session-intents",
                request_uid=request_uid,
                receipt_uid=receipt_uid,
                outcome_status=status,
                actor_id=scope.actor_id,
                actor_role=scope.actor_role,
                detail={
                    "session_uid": session_uid,
                    "operation": operation,
                    "binding_verified": binding_verified,
                    "linked_intent_uid": linked_intent_uid,
                    "generic_sigstop_used": False,
                },
                now_utc=now,
            )

            resp = make_post_response(
                scope=scope,
                generated_at=now,
                request_uid=request_uid,
                status=status,
                reason=" ".join(hold_reasons),
                revision=new_rev,
                receipt_uid=receipt_uid,
                extra={
                    "session_intent_uid": si_uid,
                    "session_uid": session_uid,
                    "operation": operation,
                    "binding": {
                        "coder": coder,
                        "native_session_ref": native_ref,
                        "worker_uid": worker_uid,
                        "worktree_ref": worktree_ref,
                        "worktree_generation": generation,
                        "binding_verified": binding_verified,
                        "fallback_to_latest_allowed": False,
                    },
                    "original_session_preserved": True,
                    "safe_checkpoint_only": True,
                    "generic_sigstop_used": False,
                    "linked_intent_uid": linked_intent_uid,
                    "staged_argv": staged_argv,
                    "deduplicated": False,
                },
            )
            self.ledger.store_idempotency(
                conn,
                endpoint="/session-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
                receipt_uid=receipt_uid,
                http_status=201,
                response_payload=resp,
                now_utc=now,
            )
            return 201, resp

    # ── POST /auth-intents ───────────────────────────────────────────────────

    def handle_post_auth_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
    ) -> tuple[int, dict[str, Any]]:
        scope = resolve_preview_scope(scope_name)
        assert_no_secrets(body)
        if not isinstance(body, dict):
            raise OpsPreviewValidationError("Request body must be a JSON object.")
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(
                f"Scope {scope.selected!r} ({scope.actor_role}) cannot submit auth intents."
            )

        request_uid = validate_uid(body.get("request_uid"), field_name="request_uid")
        worker_uid = validate_uid(body.get("worker_uid"), field_name="worker_uid")
        if worker_uid not in FIRSTLIGHT_BY_UID:
            raise OpsPreviewValidationError(f"Unknown worker_uid {worker_uid!r}.")
        if FIRSTLIGHT_BY_UID[worker_uid]["policy_excluded"]:
            raise OpsPreviewAccessDeniedError(
                f"Worker {worker_uid!r} (Rose) is excluded by default owner workload policy."
            )

        coder = str(body.get("coder") or "").strip()
        if coder not in CONCRETE_CODERS:
            raise OpsPreviewValidationError(
                f"Invalid coder {coder!r}; expected one of {sorted(CONCRETE_CODERS)}."
            )

        method = str(body.get("method") or "").strip()
        if method not in AUTH_METHODS:
            raise OpsPreviewValidationError(
                f"Invalid auth method {method!r}; expected provider_account or vault_reference."
            )

        account_ref_raw = body.get("account_ref")
        account_ref: Optional[str] = None
        if account_ref_raw is not None:
            if (
                method == "vault_reference"
                and isinstance(account_ref_raw, str)
                and account_ref_raw.strip().startswith("taisce://ref/")
            ):
                import re as _re
                cleaned_ref = account_ref_raw.strip()
                if not _re.match(r"^taisce://ref/[a-z0-9][a-z0-9._/-]{2,95}$", cleaned_ref):
                    raise OpsPreviewValidationError(
                        "Invalid Taisce vault_reference URI; expected opaque 'taisce://ref/...' reference."
                    )
                account_ref = cleaned_ref
            else:
                account_ref = validate_uid(account_ref_raw, field_name="account_ref")

        manifest = CODER_MANIFESTS[coder]
        if method not in manifest["auth_methods"]:
            raise OpsPreviewValidationError(
                f"Auth method {method!r} is not supported by coder manifest {coder!r} "
                f"(supported: {manifest['auth_methods']})."
            )

        canonical_req = {
            "worker_uid": worker_uid,
            "coder": coder,
            "account_ref": account_ref,
            "method": method,
        }
        digest = payload_sha256(canonical_req)
        actor_key = f"{scope.selected}:{scope.actor_id}"
        now = utc_now()

        challenge_metadata = {
            "challenge_kind": "simulated_capability_challenge_metadata_only",
            "binding": {
                "worker_uid": worker_uid,
                "coder": coder,
                "account_ref": account_ref,
            },
            "method": method,
            "public_provider_docs_url": manifest["public_docs_url"],
            "documented_login_argv": manifest["documented_invocation"]["login"],
            "documented_status_argv": manifest["documented_invocation"]["status_check"],
            "real_challenge_url": None,
            "real_device_code": None,
            "credentials_displayed": False,
            "credentials_logged": False,
            "short_lived_private_worker_channel_required": True,
            "automatic_background_billing": False,
            "recheck_required_on": ["auth_expiry", "scope_change", "cli_version_change"],
        }

        with self.ledger.write_transaction() as conn:
            dup = self.ledger.lookup_idempotency(
                conn,
                endpoint="/auth-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
            )
            if dup is not None:
                return dup

            auth_intent_uid = new_preview_uid("authint")
            receipt_uid = new_preview_uid("rcpt")
            reason = (
                f"Auth intent for {coder} on {worker_uid} ({method}) is held; "
                "simulated capability challenge metadata returned with no real login URL, device code, or secret."
            )

            conn.execute(
                """
                INSERT INTO ops_preview_auth_intents (
                    auth_intent_uid, receipt_uid, request_uid, worker_uid, coder,
                    account_ref, method, challenge_meta_json, status, reason,
                    authority_conferred, dispatch_performed, actor_id, actor_role, recorded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'held', ?, 0, 0, ?, ?, ?)
                """,
                (
                    auth_intent_uid,
                    receipt_uid,
                    request_uid,
                    worker_uid,
                    coder,
                    account_ref,
                    method,
                    canonical_json(challenge_metadata),
                    reason,
                    scope.actor_id,
                    scope.actor_role,
                    now,
                ),
            )

            self.ledger.append_audit(
                conn,
                endpoint="/auth-intents",
                request_uid=request_uid,
                receipt_uid=receipt_uid,
                outcome_status="held",
                actor_id=scope.actor_id,
                actor_role=scope.actor_role,
                detail={
                    "auth_intent_uid": auth_intent_uid,
                    "worker_uid": worker_uid,
                    "coder": coder,
                    "method": method,
                    "credentials_logged": False,
                },
                now_utc=now,
            )

            resp = make_post_response(
                scope=scope,
                generated_at=now,
                request_uid=request_uid,
                status="held",
                reason=reason,
                revision=1,
                receipt_uid=receipt_uid,
                extra={
                    "auth_intent_uid": auth_intent_uid,
                    "challenge_metadata": challenge_metadata,
                    "deduplicated": False,
                },
            )
            self.ledger.store_idempotency(
                conn,
                endpoint="/auth-intents",
                scope_actor_key=actor_key,
                request_uid=request_uid,
                payload_digest=digest,
                receipt_uid=receipt_uid,
                http_status=201,
                response_payload=resp,
                now_utc=now,
            )
            return 201, resp

    # ── Drafts (save & cancel without losing attention) ──────────────────────

    def handle_post_draft(self, scope_name: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        scope = resolve_preview_scope(scope_name)
        assert_no_secrets(body)
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(f"Scope {scope.selected!r} cannot save drafts.")
        brief_uid = body.get("brief_uid")
        project_uid = body.get("project_uid")
        cls = "internal"
        if brief_uid:
            brf, proj = self._assert_brief_in_scope(str(brief_uid), scope)
            project_uid = str(proj["project_uid"])
            cls = str(brf.get("access_classification") or "internal")
        elif project_uid:
            proj = self._assert_project_in_scope(str(project_uid), scope)
            cls = str(proj.get("access_classification") or "internal")
        saved = self.ledger.save_draft(
            brief_uid=str(brief_uid) if brief_uid else None,
            project_uid=str(project_uid) if project_uid else None,
            payload=dict(body.get("payload") or {}),
            actor_id=scope.actor_id,
            access_classification=cls,
            draft_uid=str(body["draft_uid"]) if body.get("draft_uid") else None,
        )
        return 201, make_envelope(scope, utc_now(), saved)

    def handle_cancel_draft(self, scope_name: Optional[str], draft_uid: str) -> tuple[int, dict[str, Any]]:
        scope = resolve_preview_scope(scope_name)
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(f"Scope {scope.selected!r} cannot cancel drafts.")
        res = self.ledger.cancel_draft(
            draft_uid=draft_uid,
            actor_id=scope.actor_id,
            actor_role=scope.actor_role,
        )
        return 200, make_envelope(scope, utc_now(), res)

    # ── W9 Read-Model Bridge Endpoints ───────────────────────────────────────

    def handle_get_w9_p04a(self, scope_name: Optional[str] = "owner") -> dict[str, Any]:
        return self.w9_bridge.get_p04a_view(resolve_preview_scope(scope_name))

    def handle_get_w9_ideas(
        self,
        scope_name: Optional[str] = "owner",
        *,
        query: str = "",
        tag: Optional[str] = None,
    ) -> dict[str, Any]:
        return self.w9_bridge.get_ideas_view(resolve_preview_scope(scope_name), query=query, tag=tag)

    def handle_get_w9_research(
        self,
        scope_name: Optional[str] = "owner",
        *,
        investigation_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        return self.w9_bridge.get_research_view(
            resolve_preview_scope(scope_name),
            investigation_uid=investigation_uid,
        )

    def handle_get_w9_export(
        self,
        scope_name: Optional[str],
        investigation_uid: str,
        *,
        fmt: str = "markdown",
    ) -> dict[str, Any]:
        return self.w9_bridge.export_investigation(
            resolve_preview_scope(scope_name),
            investigation_uid,
            fmt=fmt,
        )
