"""
v2_ops_integration/vectors.py — Adapted Wave 12 cross-track conformance vectors
covering canonical `/api/ops/*` (`ops-preview/0.1`, A1–A3, explicit scope
reconciliation, real `FakeBinaryExecutor` NDJSON events, MCode resume hold,
and atomic rollback) plus frozen UX-002 contract delta probes (D1–D10).
"""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

from v2_ops_integration.composition import OpsIntegrationComposition
from v2_ops_integration.scope import INTEGRATION_CONTRACT_VERSION
from v2_ops_integration.ux002_adapter import UX002_CONTRACT_DELTAS
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewValidationError,
)
from v2_ops_preview.fixtures import RESTRICTED_CANARY_BRIEF_UID, RESTRICTED_CANARY_TOKEN


def build_w12_conformance_vectors() -> dict[str, Any]:
    """Execute deterministic offline cross-track vectors against a fresh disposable SQLite ledger."""
    vectors: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="rialu-w12-vectors-") as tmp:
        db_path = Path(tmp) / "w12_vectors.db"
        comp = OpsIntegrationComposition(db_path, coverage_mode="default")
        try:
            # V1: Portfolio owner vs restricted_contributor (explicit authorization semantics)
            p_owner = comp.get_portfolio("owner", view="all")
            p_rc = comp.get_portfolio("restricted_contributor", view="all")
            vectors.append({
                "vector_id": "W12-VEC-01-PORTFOLIO-SCOPE-EXPLICIT",
                "endpoint": "GET /api/ops/portfolio",
                "owner_project_count": p_owner["total_scoped_projects"],
                "owner_attention_count": p_owner["attention_count"],
                "restricted_contributor_project_count": p_rc["total_scoped_projects"],
                "restricted_contributor_attention_count": p_rc["attention_count"],
                "restricted_contributor_scope": p_rc["scope"],
                "canary_absent_in_restricted": RESTRICTED_CANARY_TOKEN not in str(p_rc),
            })

            # V2: Denied acceptance on blocked/failed brief returns 403, no state change
            try:
                comp.post_review_intent(
                    "owner",
                    {
                        "request_uid": "w12-vec-blocked-accept",
                        "brief_uid": "brf_aire_scale_001",
                        "expected_revision": 1,
                        "evidence_ref": "evd_aire_scale_report",
                        "disposition": "accept_bounded",
                    },
                )
                blocked_status = 201
            except OpsPreviewAccessDeniedError as exc:
                blocked_status = 403
                blocked_reason = str(exc)
            vectors.append({
                "vector_id": "W12-VEC-02-BLOCKED-ACCEPT-403",
                "endpoint": "POST /api/ops/review-intents",
                "http_status": blocked_status,
                "reason": blocked_reason,
                "authority_conferred": 0,
            })

            # V3: Restricted contributor cannot accept_bounded (403 — no implicit role grant)
            try:
                comp.post_review_intent(
                    "restricted_contributor",
                    {
                        "request_uid": "w12-vec-rc-accept",
                        "brief_uid": "brf_rialu_w9_001",
                        "expected_revision": 1,
                        "evidence_ref": "evd_rialu_w9_report",
                        "disposition": "accept_bounded",
                    },
                )
                rc_accept_status = 201
            except OpsPreviewAccessDeniedError as exc:
                rc_accept_status = 403
                rc_accept_reason = str(exc)
            vectors.append({
                "vector_id": "W12-VEC-03-RESTRICTED-CONTRIBUTOR-NO-IMPLICIT-GRANT",
                "endpoint": "POST /api/ops/review-intents",
                "http_status": rc_accept_status,
                "reason": rc_accept_reason,
            })

            # V4: A1 decide + reopen append-only event
            c_acc, r_acc = comp.post_review_intent(
                "owner",
                {
                    "request_uid": "w12-vec-accept-1",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_rialu_w9_report",
                    "disposition": "accept_bounded",
                    "note": "Offline bounded engineering pass reviewed.",
                },
            )
            c_reopen, r_reopen = comp.post_review_intent(
                "owner",
                {
                    "request_uid": "w12-vec-reopen-1",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": r_acc["revision"],
                    "evidence_ref": "evd_rialu_w9_report",
                    "disposition": "reopen",
                    "note": "Reopening for additional check.",
                },
            )
            vectors.append({
                "vector_id": "W12-VEC-04-A1-ACCEPT-AND-REOPEN",
                "endpoint": "POST /api/ops/review-intents",
                "accept_http": c_acc,
                "accept_receipt_uid": r_acc["receipt_uid"],
                "reopen_http": c_reopen,
                "reopen_receipt_uid": r_reopen["receipt_uid"],
                "final_revision": r_reopen["revision"],
                "authority_conferred": r_reopen["authority_conferred"],
            })

            # V5: A2 distinct sessions vs simulated_sessions
            sess = comp.get_sessions("owner")
            vectors.append({
                "vector_id": "W12-VEC-05-A2-SESSIONS-SEPARATION",
                "endpoint": "GET /api/ops/sessions",
                "observed_count": len(sess["sessions"]),
                "simulated_count": len(sess["simulated_sessions"]),
                "simulated_mixed_into_real": sess["simulated_mixed_into_real"],
            })

            # V6: A3 atomic follow-on linked intent + rollback on fault
            try:
                comp.post_review_intent(
                    "owner",
                    {
                        "request_uid": "w12-vec-fo-rollback",
                        "brief_uid": "brf_aire_scale_001",
                        "expected_revision": 1,
                        "evidence_ref": "evd_aire_scale_report",
                        "disposition": "follow_on",
                        "follow_on_intent": {"instruction": "Injected fault test", "coder": "agy", "worker": "wrk_poppy"},
                    },
                    fault_injector=lambda stage: (_ for _ in ()).throw(RuntimeError("injected_crash"))
                    if stage == "after_follow_on_linkage"
                    else None,
                )
            except RuntimeError:
                pass
            c_fo, r_fo = comp.post_review_intent(
                "owner",
                {
                    "request_uid": "w12-vec-fo-ok",
                    "brief_uid": "brf_aire_scale_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_aire_scale_report",
                    "disposition": "follow_on",
                    "follow_on_intent": {"instruction": "Fix failed scale gate", "coder": "agy", "worker": "wrk_poppy"},
                },
            )
            vectors.append({
                "vector_id": "W12-VEC-06-A3-ATOMIC-FOLLOW-ON-AND-ROLLBACK",
                "endpoint": "POST /api/ops/review-intents",
                "http_status": c_fo,
                "receipt_uid": r_fo["receipt_uid"],
                "linked_intent_uid": r_fo["linked_intent_uid"],
                "linked_intent_receipt_uid": r_fo["linked_intent_receipt_uid"],
                "revision_after_rollback_then_commit": r_fo["revision"],
            })

            # V7: MCode native resume held + FakeBinaryExecutor real NDJSON event with secret redaction
            c_mcode, r_mcode = comp.post_session_intent(
                "owner",
                {
                    "request_uid": "w12-vec-mcode-resume",
                    "session_uid": "ses_demo_mcode_001",
                    "expected_revision": 1,
                    "operation": "resume",
                    "instruction": "Attempt unqualified MCode resume",
                },
            )
            fake_ev = comp.run_fake_executor_event(
                "owner",
                "ses_demo_cothu_001",
                instruction="Run fake executor redaction probe",
                scenario="secret_redaction_probe",
                attempt_uid="w12-vec-att-1",
            )
            vectors.append({
                "vector_id": "W12-VEC-07-MCODE-HELD-AND-FAKE-EXECUTOR-REDACTION",
                "mcode_resume_http": c_mcode,
                "mcode_binding_verified": r_mcode["binding"]["binding_verified"],
                "mcode_status": r_mcode["status"],
                "fake_executed": fake_ev["executed"],
                "fake_outcome": fake_ev["fake_result"]["outcome"],
                "fake_event_count": fake_ev["fake_result"]["event_count"],
                "fake_total_redactions": fake_ev["fake_result"]["total_redactions"],
                "fake_child_cleanup_verified": fake_ev["fake_result"]["child_cleanup_verified"],
                "fake_scientific_verdict": fake_ev["fake_result"]["scientific_verdict"],
                "authority_conferred": fake_ev["authority_conferred"],
            })

            # V8: Stale CAS conflict -> 409 & malformed defer -> 400
            try:
                comp.post_review_intent(
                    "owner",
                    {
                        "request_uid": "w12-vec-stale-cas",
                        "brief_uid": "brf_rialu_w9_001",
                        "expected_revision": 1,
                        "evidence_ref": "evd_rialu_w9_report",
                        "disposition": "accept_bounded",
                    },
                )
                cas_status = 201
            except OpsPreviewConflictError:
                cas_status = 409
            try:
                comp.post_review_intent(
                    "owner",
                    {
                        "request_uid": "w12-vec-bad-defer",
                        "brief_uid": "brf_rialu_r5_001",
                        "expected_revision": 1,
                        "evidence_ref": "evd_rialu_r5_report",
                        "disposition": "defer",
                    },
                )
                defer_status = 201
            except OpsPreviewValidationError:
                defer_status = 400
            vectors.append({
                "vector_id": "W12-VEC-08-CAS-409-AND-MALFORMED-400",
                "stale_cas_http": cas_status,
                "missing_revisit_http": defer_status,
            })

            # V9: Restricted canary IDOR -> 403
            try:
                comp.get_brief_detail("restricted_contributor", RESTRICTED_CANARY_BRIEF_UID)
                idor_status = 200
            except OpsPreviewAccessDeniedError:
                idor_status = 403
            vectors.append({
                "vector_id": "W12-VEC-09-CANARY-IDOR-403",
                "endpoint": f"GET /api/ops/portfolio/briefs/{RESTRICTED_CANARY_BRIEF_UID}",
                "http_status": idor_status,
            })
        finally:
            comp.close()

    return {
        "contract_version": INTEGRATION_CONTRACT_VERSION,
        "suite": "RIALU-W12-INTEGRATION-001",
        "synthetic_only": True,
        "authority_conferred": 0,
        "dispatch_performed": False,
        "vector_count": len(vectors),
        "vectors": vectors,
        "ux002_contract_deltas": list(UX002_CONTRACT_DELTAS),
    }
