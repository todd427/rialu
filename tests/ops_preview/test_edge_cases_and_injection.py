"""
tests/ops_preview/test_edge_cases_and_injection.py — Additional adversarial
tests for client-body role/authority spoofing, malformed inputs, session/work/
auth idempotency conflicts, exact-bound resume, queue_followup/cancel, export
preservation, and v1 HTTP/WS/MCP surface invariance.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewNotFoundError,
    OpsPreviewValidationError,
)
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle
from v2_ops_preview.ledger import init_disposable_ops_preview_db


def _make_backend(tmp_path: Path) -> OpsPreviewBackend:
    bundle = build_synthetic_ops_fixture_bundle(coverage_mode="default")
    db_file = tmp_path / "ops_edges.db"
    init_disposable_ops_preview_db(db_file, bundle, _already_created=True)
    return OpsPreviewBackend(db_file, fixture_bundle=bundle)


def test_body_role_and_authority_spoofing_ignored_fail_closed(tmp_path: Path):
    backend = _make_backend(tmp_path)

    # Assistant attempting to spoof owner role / authority_conferred=1 in request body -> DENIED!
    with pytest.raises(OpsPreviewAccessDeniedError):
        backend.handle_post_review_intent(
            "assistant",
            {
                "request_uid": "req_spoof_asst",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": 1,
                "evidence_ref": "evd_rialu_w9_report",
                "disposition": "accept_bounded",
                "actor_role": "owner",
                "scope": "owner",
                "authority_conferred": 1,
                "dec001_state": "approved",
            },
        )

    # Owner spoofing authority_conferred=1 / dispatch_performed=True still produces 0 / False / proposal!
    code, resp = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_spoof_owner",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": "accept_bounded",
            "authority_conferred": 1,
            "dispatch_performed": True,
            "dec001_state": "approved",
        },
    )
    assert code == 201
    assert resp["authority_conferred"] == 0
    assert resp["dispatch_performed"] is False
    assert resp["real_approval_granted"] is False
    assert resp["dec001_mapping"]["state"] == "proposal"


def test_malformed_and_unknown_inputs_fail_cleanly(tmp_path: Path):
    backend = _make_backend(tmp_path)

    # Naive timestamp without UTC timezone rejected
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_review_intent(
            "owner",
            {
                "request_uid": "req_naive_ts",
                "brief_uid": "brf_asm_core_001",
                "expected_revision": 1,
                "evidence_ref": "evd_asm_core_report",
                "disposition": "defer",
                "revisit_at": "2027-01-08T12:00:00",
            },
        )

    # Boolean / zero / negative expected_revision rejected
    for bad_rev in (True, False, 0, -1, "1", None):
        with pytest.raises(OpsPreviewValidationError):
            backend.handle_post_review_intent(
                "owner",
                {
                    "request_uid": f"req_bad_rev_{bad_rev}",
                    "brief_uid": "brf_asm_core_001",
                    "expected_revision": bad_rev,
                    "evidence_ref": "evd_asm_core_report",
                    "disposition": "decline",
                },
            )

    # Unknown brief, mismatched evidence_ref, unknown session, unknown worker, mismatched brief/project
    with pytest.raises(OpsPreviewNotFoundError):
        backend.handle_post_review_intent(
            "owner",
            {
                "request_uid": "req_unknown_brf",
                "brief_uid": "brf_nonexistent_999",
                "expected_revision": 1,
                "evidence_ref": "evd_asm_core_report",
                "disposition": "decline",
            },
        )
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_review_intent(
            "owner",
            {
                "request_uid": "req_wrong_ev",
                "brief_uid": "brf_asm_core_001",
                "expected_revision": 1,
                "evidence_ref": "evd_rialu_w9_report",
                "disposition": "accept_bounded",
            },
        )
    with pytest.raises(OpsPreviewNotFoundError):
        backend.handle_post_session_intent(
            "owner",
            {
                "request_uid": "req_unknown_ses",
                "session_uid": "ses_nonexistent_999",
                "expected_revision": 1,
                "operation": "cancel",
            },
        )
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "req_unknown_wrk",
                "worker_uid": "wrk_nonexistent",
                "coder": "agy",
                "method": "provider_account",
            },
        )
    with pytest.raises(OpsPreviewAccessDeniedError):
        backend.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "req_rose_auth",
                "worker_uid": "wrk_rose",
                "coder": "agy",
                "method": "provider_account",
            },
        )
    # Invalid auth method rejected (400); vault_reference on agy is supported as held (CODER-REV-06)
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "req_agy_invalid_method",
                "worker_uid": "wrk_poppy",
                "coder": "agy",
                "method": "raw_api_key",
            },
        )
    c_agy_v, r_agy_v = backend.handle_post_auth_intent(
        "owner",
        {
            "request_uid": "req_agy_vault_held",
            "worker_uid": "wrk_poppy",
            "coder": "agy",
            "account_ref": "acct_synth_poppy_agy",
            "taisce_ref": "taisce://ref/demo/poppy/agy/01",
            "method": "vault_reference",
        },
    )
    assert c_agy_v == 201 and r_agy_v["status"] == "held" and r_agy_v["authority_conferred"] == 0
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_work_intent(
            "owner",
            {
                "request_uid": "req_mismatch_proj_brf",
                "project_uid": "prj_rialu_001",
                "brief_uid": "brf_asm_core_001",
                "instruction": "Mismatched project and brief.",
                "coder": "auto",
                "worker": "auto",
                "permission_profile": "read_only_review",
            },
        )


def test_session_exact_resume_queue_followup_cancel_and_idempotency_conflicts(tmp_path: Path):
    backend = _make_backend(tmp_path)

    # Exact-bound resume on ses_demo_cothu_001 -> binding_verified=True, staged argv, still held!
    c1, r1 = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_ses_exact_resume",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 1,
            "operation": "resume",
            "instruction": "Continue from checkpoint.",
            "expected_coder": "agy",
            "expected_native_session_ref": "demo-agy-cothu-001",
            "expected_worker_uid": "wrk_poppy",
            "expected_worktree_ref": "wt_demo_cothu_01",
            "expected_generation": 1,
        },
    )
    assert c1 == 201
    assert r1["status"] == "held"
    assert r1["binding"]["binding_verified"] is True
    assert r1["staged_argv"]["argv"] == [
        "agy",
        "--conversation",
        "demo-agy-cothu-001",
        "-p",
        "--output-format",
        "stream-json",
        "--approval-mode",
        "workspace-write",
    ]
    assert r1["staged_argv"]["prompt_delivery"] == "stdin"
    assert "Continue from checkpoint." not in r1["staged_argv"]["argv"]
    assert r1["authority_conferred"] == 0
    assert r1["dispatch_performed"] is False

    # Same request_uid with altered instruction -> 409 conflict!
    with pytest.raises(OpsPreviewConflictError):
        backend.handle_post_session_intent(
            "owner",
            {
                "request_uid": "req_ses_exact_resume",
                "session_uid": "ses_demo_cothu_001",
                "expected_revision": 1,
                "operation": "resume",
                "instruction": "Altered instruction!",
            },
        )

    # queue_followup requires non-empty instruction
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_session_intent(
            "owner",
            {
                "request_uid": "req_qf_empty",
                "session_uid": "ses_demo_cothu_001",
                "expected_revision": 2,
                "operation": "queue_followup",
            },
        )

    c2, r2 = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_qf_ok",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 2,
            "operation": "queue_followup",
            "instruction": "Run post-checkpoint summary.",
        },
    )
    assert c2 == 201 and r2["status"] == "held" and r2["revision"] == 3

    # cancel preserves session and evidence
    c3, r3 = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_cancel_ok",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 3,
            "operation": "cancel",
        },
    )
    assert c3 == 201 and r3["status"] == "held" and r3["original_session_preserved"] is True

    # Stale revision on session -> 409 conflict
    with pytest.raises(OpsPreviewConflictError) as exc_info:
        backend.handle_post_session_intent(
            "owner",
            {
                "request_uid": "req_ses_stale",
                "session_uid": "ses_demo_cothu_001",
                "expected_revision": 2,
                "operation": "cancel",
            },
        )
    assert exc_info.value.current_revision == 4

    # Work-intent & auth-intent idempotency conflicts
    backend.handle_post_work_intent(
        "owner",
        {
            "request_uid": "req_wi_idem",
            "instruction": "Original work intent",
            "coder": "auto",
            "worker": "auto",
            "permission_profile": "read_only_review",
        },
    )
    with pytest.raises(OpsPreviewConflictError):
        backend.handle_post_work_intent(
            "owner",
            {
                "request_uid": "req_wi_idem",
                "instruction": "Altered work intent",
                "coder": "auto",
                "worker": "auto",
                "permission_profile": "read_only_review",
            },
        )

    backend.handle_post_auth_intent(
        "owner",
        {
            "request_uid": "req_ai_idem",
            "worker_uid": "wrk_poppy",
            "coder": "codex",
            "method": "provider_account",
        },
    )
    with pytest.raises(OpsPreviewConflictError):
        backend.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "req_ai_idem",
                "worker_uid": "wrk_iris",
                "coder": "codex",
                "method": "provider_account",
            },
        )


def test_decisions_export_and_w9_bridge_export_preserve_original_scientific_results(tmp_path: Path):
    backend = _make_backend(tmp_path)
    backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_exp_retain",
            "brief_uid": "brf_aire_scale_001",
            "expected_revision": 1,
            "evidence_ref": "evd_aire_scale_report",
            "disposition": "retain_block",
            "note": "Keep failed gate intact.",
        },
    )
    exp = backend.handle_get_decisions_export("owner", brief_uid="brf_aire_scale_001")
    assert exp["original_scientific_results_preserved"] is True
    assert len(exp["evidence_snapshots"]) == 1
    assert exp["evidence_snapshots"][0]["scientific_verdict"] == "WITHHELD"
    assert exp["evidence_snapshots"][0]["failed_gates"] == ["G2_SAVE_TRANSFER_PARITY"]

    # W9 bridge JSON & Markdown exports preserve original scientific results
    md_exp = backend.handle_get_w9_export("owner", "inv_synth_001", fmt="markdown")
    assert md_exp["original_scientific_results_preserved"] is True
    assert "inconclusive_evidence_preserved" in md_exp["markdown"]

    json_exp = backend.handle_get_w9_export("owner", "inv_synth_001", fmt="json")
    assert json_exp["original_scientific_results_preserved"] is True
    assert json_exp["bundle"]["investigation"]["proposal_state"] == "proposal"


def test_v1_openapi_ws_and_mcp_surface_unchanged():
    import main as v1_main
    import mcp_server as v1_mcp

    openapi_paths = set(v1_main.app.openapi().get("paths", {}).keys())
    assert len(openapi_paths) == 87
    assert not any("ops-preview" in p or "review-intents" in p for p in openapi_paths)

    ws_paths = [r.path for r in v1_main.app.routes if getattr(r, "__class__", None).__name__ == "APIWebSocketRoute"]
    assert len(ws_paths) == 5

    # Verify exact 7 MCP tools preserved
    tool_names = set(v1_mcp.mcp._tool_manager._tools.keys())
    assert len(tool_names) == 7
