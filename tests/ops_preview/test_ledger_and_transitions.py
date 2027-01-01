"""
tests/ops_preview/test_ledger_and_transitions.py — Tests for transactional
disposable SQLite ledger, every review/work/session/auth intent transition,
scientific acceptance blocking, defer revisit/reopen, atomic follow-on crash
rollback, draft cancel, idempotency, optimistic CAS, concurrent double-submit,
restart/replay, and append-only corrections.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest

from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewSecretHygieneError,
    OpsPreviewValidationError,
)
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle
from v2_ops_preview.ledger import init_disposable_ops_preview_db


def _make_backend(tmp_path: Path) -> tuple[OpsPreviewBackend, Path, dict]:
    bundle = build_synthetic_ops_fixture_bundle(coverage_mode="default")
    db_file = tmp_path / "ops_ledger.db"
    init_disposable_ops_preview_db(db_file, bundle, _already_created=True)
    return OpsPreviewBackend(db_file, fixture_bundle=bundle), db_file, bundle


def test_accept_bounded_simulated_only_and_blocked_for_failed_withheld_missing(tmp_path: Path):
    backend, _, _ = _make_backend(tmp_path)
    before_att = backend.handle_get_portfolio("owner")["attention_count"]

    # Admissible passing report -> recorded_demo, authority_conferred=0, never real approval
    code, resp = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_accept_w9",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": "accept_bounded",
            "note": "Preview acceptance of bounded offline integration.",
        },
    )
    assert code == 201
    assert resp["status"] == "recorded_demo"
    assert resp["authority_conferred"] == 0
    assert resp["dispatch_performed"] is False
    assert resp["real_approval_granted"] is False
    assert resp["dec001_mapping"]["state"] == "proposal"
    assert resp["revision"] == 2
    assert resp["receipt_uid"].startswith("rcpt_")

    # Attention drops by 1 because audited valid receipt exists, while original verdict stays immutable
    after_port = backend.handle_get_portfolio("owner")
    assert after_port["attention_count"] == before_att - 1
    detail = backend.handle_get_brief_detail("owner", "brf_rialu_w9_001")
    assert detail["brief"]["verdict"] == "PASS_ENGINEERING"
    assert detail["brief"]["review_state"] == "accepted_demo"

    # BLOCKED / WITHHELD / FAILED / MISSING EVIDENCE briefs MUST refuse accept_bounded!
    for b_uid, ev_ref in (
        ("brf_aire_scale_001", "evd_aire_scale_report"),      # WITHHELD + failed gate
        ("brf_aire_comp_001", "evd_aire_comp_report"),        # BLOCKED + failed gate
        ("brf_aire_conflict_001", "evd_aire_conflict_a"),     # Conflicting reports + FAILED
        ("brf_rialu_missing_001", "evd_rialu_missing_reg"),   # Registration only, missing report
    ):
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_post_review_intent(
                "owner",
                {
                    "request_uid": f"req_try_accept_{b_uid}",
                    "brief_uid": b_uid,
                    "expected_revision": 1,
                    "evidence_ref": ev_ref,
                    "disposition": "accept_bounded",
                },
            )
        # Verify failed gates & original verdict untouched
        b_det = backend.handle_get_brief_detail("owner", b_uid)["brief"]
        assert b_det["revision"] == 1
        assert b_det["needs_attention"] is True

    # Blocked brief CAN use retain_block or request_revision while preserving failed gates!
    code2, resp2 = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_retain_block_scale",
            "brief_uid": "brf_aire_scale_001",
            "expected_revision": 1,
            "evidence_ref": "evd_aire_scale_report",
            "disposition": "retain_block",
            "note": "Keep save-transfer gate blocked.",
        },
    )
    assert code2 == 201
    assert resp2["status"] == "recorded_demo"
    scale_det = backend.handle_get_brief_detail("owner", "brf_aire_scale_001")["brief"]
    assert scale_det["verdict"] == "WITHHELD"
    assert "G2_SAVE_TRANSFER_PARITY" in scale_det["failed_gates"]
    assert scale_det["review_state"] == "block_retained"


def test_defer_revisit_trigger_reopen_and_decline_transitions(tmp_path: Path):
    backend, _, _ = _make_backend(tmp_path)

    # Defer without revisit_at MUST fail validation
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_post_review_intent(
            "owner",
            {
                "request_uid": "req_defer_missing_ts",
                "brief_uid": "brf_asm_core_001",
                "expected_revision": 1,
                "evidence_ref": "evd_asm_core_report",
                "disposition": "defer",
            },
        )

    # Valid defer with explicit revisit_at suppresses attention before trigger
    code, resp = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_defer_valid",
            "brief_uid": "brf_asm_core_001",
            "expected_revision": 1,
            "evidence_ref": "evd_asm_core_report",
            "disposition": "defer",
            "note": "Revisit next week.",
            "revisit_at": "2027-01-08T12:00:00.000Z",
        },
    )
    assert code == 201
    assert resp["revision"] == 2
    det_before = backend.handle_get_brief_detail("owner", "brf_asm_core_001")["brief"]
    assert det_before["review_state"] == "deferred"
    assert det_before["needs_attention"] is False

    # Once as_of_utc passes revisit_at, brief automatically re-enters attention!
    future_port = backend.handle_get_portfolio("owner", as_of_utc="2027-01-09T00:00:00.000Z")
    asm_future = next(
        b for p in future_port["projects"] if p["project_uid"] == "prj_asm_core_001" for b in p["briefs"]
    )
    assert asm_future["review_state"] == "reopened_revisit_due"
    assert asm_future["needs_attention"] is True

    # Explicit reopen event restores attention immediately and stays in append-only history
    code_r, resp_r = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_reopen_asm",
            "brief_uid": "brf_asm_core_001",
            "expected_revision": 2,
            "evidence_ref": "evd_asm_core_report",
            "disposition": "reopen",
            "note": "Reopening early for review.",
        },
    )
    assert code_r == 201
    assert resp_r["revision"] == 3
    det_reopened = backend.handle_get_brief_detail("owner", "brf_asm_core_001")
    assert det_reopened["brief"]["review_state"] == "reopened"
    assert det_reopened["brief"]["needs_attention"] is True
    assert [e["disposition"] for e in det_reopened["decision_history"]] == ["defer", "reopen"]

    # Decline transition
    code_d, resp_d = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_decline_asm",
            "brief_uid": "brf_asm_core_001",
            "expected_revision": 3,
            "evidence_ref": "evd_asm_core_report",
            "disposition": "decline",
            "note": "Declining internal pass.",
        },
    )
    assert code_d == 201
    assert resp_d["revision"] == 4
    assert backend.handle_get_brief_detail("owner", "brf_asm_core_001")["brief"]["review_state"] == "declined_demo"


def test_atomic_follow_on_linkage_crash_rollback_and_draft_cancel(tmp_path: Path):
    backend, _, _ = _make_backend(tmp_path)
    before_att = backend.handle_get_portfolio("owner")["attention_count"]

    # 1. Save and cancel a draft -> brief MUST NOT disappear from attention!
    _, draft = backend.handle_post_draft(
        "owner",
        {
            "brief_uid": "brf_aire_comp_001",
            "payload": {"instruction": "Draft follow-on text"},
        },
    )
    _, cancelled = backend.handle_cancel_draft("owner", draft["draft_uid"])
    assert cancelled["cancelled"] is True
    assert cancelled["attention_unchanged"] is True
    assert backend.handle_get_portfolio("owner")["attention_count"] == before_att
    assert backend.handle_get_brief_detail("owner", "brf_aire_comp_001")["brief"]["needs_attention"] is True

    # 2. Simulated crash at follow-on linkage MUST roll back BOTH decision event AND revision!
    def _crash_at_linkage(stage: str) -> None:
        if stage == "after_follow_on_linkage":
            raise RuntimeError("Simulated crash right after follow-on intent insert!")

    with pytest.raises(RuntimeError, match="Simulated crash"):
        backend.handle_post_review_intent(
            "owner",
            {
                "request_uid": "req_fo_crash",
                "brief_uid": "brf_aire_comp_001",
                "expected_revision": 1,
                "evidence_ref": "evd_aire_comp_report",
                "disposition": "follow_on",
                "note": "Crash test follow-on.",
            },
            fault_injector=_crash_at_linkage,
        )

    # Zero partial state persisted!
    assert backend.handle_get_portfolio("owner")["attention_count"] == before_att
    det_after_crash = backend.handle_get_brief_detail("owner", "brf_aire_comp_001")
    assert det_after_crash["brief"]["revision"] == 1
    assert det_after_crash["brief"]["needs_attention"] is True
    assert det_after_crash["decision_history"] == []
    assert det_after_crash["linked_work_intents"] == []

    # 3. Clean follow-on succeeds atomically with linked held work intent receipt
    code, resp = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_fo_clean",
            "brief_uid": "brf_aire_comp_001",
            "expected_revision": 1,
            "evidence_ref": "evd_aire_comp_report",
            "disposition": "follow_on",
            "note": "Isolate comparator cleanly.",
        },
    )
    assert code == 201
    assert resp["linked_intent_uid"].startswith("wrkint_")
    assert resp["linked_intent_receipt_uid"].startswith("rcpt_")
    assert resp["authority_conferred"] == 0
    assert resp["dispatch_performed"] is False
    assert backend.handle_get_portfolio("owner")["attention_count"] == before_att - 1

    det_clean = backend.handle_get_brief_detail("owner", "brf_aire_comp_001")
    assert det_clean["brief"]["review_state"] == "follow_on_requested"
    assert det_clean["brief"]["linked_intent_uid"] == resp["linked_intent_uid"]
    assert len(det_clean["linked_work_intents"]) == 1
    assert det_clean["linked_work_intents"][0]["status"] == "held"


def test_idempotency_conflict_stale_revision_and_concurrent_double_submit(tmp_path: Path):
    backend, _, _ = _make_backend(tmp_path)

    req = {
        "request_uid": "req_idem_001",
        "brief_uid": "brf_rialu_r5_001",
        "expected_revision": 1,
        "evidence_ref": "evd_rialu_r5_report",
        "disposition": "accept_bounded",
        "note": "Deterministic idempotency test.",
    }
    c1, r1 = backend.handle_post_review_intent("owner", req)
    c2, r2 = backend.handle_post_review_intent("owner", req)
    assert c1 == 201 and c2 == 201
    assert r1["receipt_uid"] == r2["receipt_uid"]
    assert r1["revision"] == r2["revision"] == 2
    assert r2["deduplicated"] is True

    # Same request_uid with altered payload -> conflict!
    altered = dict(req, note="Tampered payload!")
    with pytest.raises(OpsPreviewConflictError):
        backend.handle_post_review_intent("owner", altered)

    # Stale revision with new request_uid -> conflict!
    stale = dict(req, request_uid="req_stale_002", expected_revision=1)
    with pytest.raises(OpsPreviewConflictError) as exc_info:
        backend.handle_post_review_intent("owner", stale)
    assert exc_info.value.current_revision == 2

    # Concurrent double-submit of IDENTICAL request_uid across 8 threads -> exact same receipt, 1 event row!
    same_req = {
        "request_uid": "req_concurrent_same",
        "brief_uid": "brf_aire_edu_001",
        "expected_revision": 1,
        "evidence_ref": "evd_aire_edu_report",
        "disposition": "request_revision",
        "note": "Concurrent duplicate payload.",
    }
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: backend.handle_post_review_intent("owner", same_req), range(8)))
    receipts = {r["receipt_uid"] for _, r in results}
    assert len(receipts) == 1
    assert len(backend.handle_get_brief_detail("owner", "brf_aire_edu_001")["decision_history"]) == 1

    # Concurrent competing distinct request_uids on SAME expected_revision=2 -> strictly 1 winner + 5 conflicts!
    def _compete(idx: int) -> str:
        try:
            backend.handle_post_review_intent(
                "owner",
                {
                    "request_uid": f"req_race_{idx}",
                    "brief_uid": "brf_aire_edu_001",
                    "expected_revision": 2,
                    "evidence_ref": "evd_aire_edu_report",
                    "disposition": "accept_bounded",
                    "note": f"Race competitor {idx}",
                },
            )
            return "winner"
        except OpsPreviewConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(_compete, range(6)))
    assert outcomes.count("winner") == 1
    assert outcomes.count("conflict") == 5


def test_work_session_and_auth_intents_and_secret_hygiene(tmp_path: Path):
    backend, _, _ = _make_backend(tmp_path)

    # 1. Chat handoff work intent (idempotent + project/repo proposal only, always held)
    work_req = {
        "request_uid": "req_chat_handoff_001",
        "source_conversation_ref": "chat_brainstorm_42",
        "proposed_project_name": "Aire-New-Proposal",
        "proposed_repo_name": "synth-org/aire-new-proposal",
        "instruction": "Draft benchmark harness; do not launch.",
        "coder": "auto",
        "worker": "auto",
        "permission_profile": "read_only_review",
        "source_evidence_refs": ["evd_aire_edu_report"],
    }
    wc1, wr1 = backend.handle_post_work_intent("owner", work_req)
    wc2, wr2 = backend.handle_post_work_intent("owner", work_req)
    assert wc1 == 201 and wc2 == 201
    assert wr1["status"] == "held"
    assert wr1["receipt_uid"] == wr2["receipt_uid"]
    assert wr1["authority_conferred"] == 0
    assert wr1["dispatch_performed"] is False
    assert wr1["project_resolution_proposal"]["project_created"] is False
    assert wr1["repo_resolution_proposal"]["repo_created"] is False
    assert wr1["recommended_worker"] != "wrk_rose"
    assert wr1["recommended_worker"] != "wrk_lava"

    # Policy-excluded Rose refused explicitly
    with pytest.raises(OpsPreviewAccessDeniedError):
        backend.handle_post_work_intent(
            "owner",
            dict(work_req, request_uid="req_rose_denied", worker="wrk_rose"),
        )

    # 2. Session intents: missing native ID held, mcode held, exact bind held, handoff preserves original, pause never SIGSTOP
    _, s_miss = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_ses_miss",
            "session_uid": "ses_obs_aire_py_001",
            "expected_revision": 1,
            "operation": "resume",
        },
    )
    assert s_miss["status"] == "held"
    assert s_miss["binding"]["binding_verified"] is False
    assert s_miss["binding"]["fallback_to_latest_allowed"] is False

    _, s_mcode = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_ses_mcode",
            "session_uid": "ses_demo_mcode_001",
            "expected_revision": 1,
            "operation": "resume",
            "instruction": "Try resuming mcode",
        },
    )
    assert s_mcode["status"] == "held"
    assert s_mcode["binding"]["binding_verified"] is False

    # Stale generation binding mismatch -> held with binding_verified=False
    _, s_gen = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_ses_stale_gen",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 1,
            "operation": "resume",
            "expected_generation": 99,
        },
    )
    assert s_gen["binding"]["binding_verified"] is False

    # Cross-coder/worker handoff creates linked intent while preserving original session
    _, s_ho = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_ses_handoff",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 2,
            "operation": "handoff",
            "target_coder": "codex",
            "target_worker": "wrk_iris",
            "instruction": "Continue on Iris with Codex.",
        },
    )
    assert s_ho["status"] == "held"
    assert s_ho["original_session_preserved"] is True
    assert s_ho["linked_intent_uid"].startswith("wrkint_")

    # Pause at checkpoint never claims SIGSTOP
    _, s_pause = backend.handle_post_session_intent(
        "owner",
        {
            "request_uid": "req_ses_pause",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 3,
            "operation": "pause_at_checkpoint",
        },
    )
    assert s_pause["safe_checkpoint_only"] is True
    assert s_pause["generic_sigstop_used"] is False

    # 3. Auth intents (provider_account & vault_reference) + secret rejection
    _, a_prov = backend.handle_post_auth_intent(
        "owner",
        {
            "request_uid": "req_auth_codex",
            "worker_uid": "wrk_poppy",
            "coder": "codex",
            "account_ref": "acct_synth_poppy_codex",
            "method": "provider_account",
        },
    )
    assert a_prov["status"] == "held"
    assert a_prov["challenge_metadata"]["real_challenge_url"] is None
    assert a_prov["challenge_metadata"]["real_device_code"] is None
    assert a_prov["challenge_metadata"]["credentials_logged"] is False
    assert a_prov["challenge_metadata"]["automatic_background_billing"] is False
    assert a_prov["challenge_metadata"]["public_provider_docs_url"].startswith("https://")

    _, a_vault = backend.handle_post_auth_intent(
        "owner",
        {
            "request_uid": "req_auth_claude_vault",
            "worker_uid": "wrk_lily",
            "coder": "claude",
            "account_ref": "taisce_ref_synth_01",
            "method": "vault_reference",
        },
    )
    assert a_vault["status"] == "held"
    assert a_vault["challenge_metadata"]["method"] == "vault_reference"

    # Secret-like key or token value MUST be rejected
    with pytest.raises(OpsPreviewSecretHygieneError):
        backend.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "req_auth_secret_leak",
                "worker_uid": "wrk_poppy",
                "coder": "codex",
                "method": "provider_account",
                "api_key": "sk-test-1234567890",
            },
        )


def test_restart_replay_and_append_only_corrections(tmp_path: Path):
    backend1, db_file, bundle = _make_backend(tmp_path)
    _, r1 = backend1.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_restart_001",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": "accept_bounded",
            "note": "Persisted prior to restart.",
        },
    )
    cor = backend1.ledger.record_correction(
        target_table="ops_preview_decision_events",
        target_uid=r1["receipt_uid"],
        reason="Clarify scope note without overwriting original event.",
        corrected_fields={"note_addendum": "Offline synthetic only."},
        actor_id="owner-sim",
        actor_role="owner",
    )
    assert cor["original_record_preserved"] is True

    # Construct brand-new backend instance against the exact same disposable SQLite file
    backend2 = OpsPreviewBackend(db_file, fixture_bundle=bundle)
    det = backend2.handle_get_brief_detail("owner", "brf_rialu_w9_001")
    assert det["brief"]["revision"] == 2
    assert det["brief"]["review_state"] == "accepted_demo"
    assert det["brief"]["verdict"] == "PASS_ENGINEERING"
    assert len(det["decision_history"]) == 1
    assert det["decision_history"][0]["note"] == "Persisted prior to restart."

    # Idempotent replay across restart returns exact same receipt!
    _, r_replay = backend2.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_restart_001",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": "accept_bounded",
            "note": "Persisted prior to restart.",
        },
    )
    assert r_replay["receipt_uid"] == r1["receipt_uid"]
    assert r_replay["deduplicated"] is True

    decs = backend2.handle_get_decisions("owner")
    assert len(decs["corrections"]) == 1
    assert len(backend2.ledger.list_audit_log()) >= 2
