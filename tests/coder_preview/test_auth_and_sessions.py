"""
tests/coder_preview/test_auth_and_sessions.py — G2 authentication state machine,
scope isolation, Taisce reference/outage, challenge TTL/replay/wrong-scope,
auth-is-not-authority invariant, session lifecycle/checkpoints/handoff/reconnect,
and Wave 11 backend/UI conformance vector qualification.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from v2_coder_preview.auth import (
    AUTH_STATES,
    SyntheticTaisceResolver,
    TaisceCredentialRefRecord,
    WorkerAuthStateMachine,
)
from v2_coder_preview.fake_executor import FakeBinaryExecutor
from v2_coder_preview.manifest import CoderManifestRegistry
from v2_coder_preview.parser import NormalizedEvent
from v2_coder_preview.planner import CoderAdapterPlanner, PlanRequest
from v2_coder_preview.redaction import REDACTED_SENTINEL, Redactor
from v2_coder_preview.sessions import SessionLifecycleManager
from v2_coder_preview.vectors import build_conformance_vector_bundle, build_synthetic_workers


class MutableClock:
    def __init__(self, initial: str = "2027-01-01T12:00:00Z") -> None:
        self.now = initial

    def __call__(self) -> str:
        return self.now


def test_auth_state_machine_full_lifecycle_challenge_expiry_replay_and_scope_isolation():
    clock = MutableClock("2027-01-01T12:00:00Z")
    sentinel_secret = "SYNTH_SECRET_VALUE_999"
    redactor = Redactor(extra_sentinels=(sentinel_secret,))
    auth = WorkerAuthStateMachine(redactor=redactor, clock=clock)

    # Initial state is unverified
    s0 = auth.get_state("worker-poppy-01", "agy", "acct-owner-1")
    assert s0.state == "unverified"
    assert s0.state in AUTH_STATES

    # Mark required
    s1 = auth.mark_required("worker-poppy-01", "agy", "acct-owner-1", reason=f"Need login {sentinel_secret}")
    assert s1.state == "required"
    assert sentinel_secret not in s1.last_reason
    assert REDACTED_SENTINEL in s1.last_reason

    # Initiate provider challenge -> challenge_pending, no real URL/code
    init_resp = auth.initiate_auth_intent(
        request_uid="auth-req-1",
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-owner-1",
        method="provider_account",
        challenge_ttl_seconds=300,
    )
    assert init_resp.status == "held"
    assert init_resp.authority_conferred == 0
    assert init_resp.dispatch_performed is False
    assert init_resp.challenge_metadata is not None
    assert init_resp.challenge_metadata["real_login_url_or_code_omitted"] is True
    chal_uid = init_resp.challenge_metadata["challenge_uid"]

    # Idempotency: same request_uid + same payload -> identical response
    init_dup = auth.initiate_auth_intent(
        request_uid="auth-req-1",
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-owner-1",
        method="provider_account",
        challenge_ttl_seconds=300,
    )
    assert init_dup == init_resp

    # Same request_uid + different payload -> conflict
    init_conflict = auth.initiate_auth_intent(
        request_uid="auth-req-1",
        worker_uid="worker-iris-01",
        coder="agy",
        account_ref="acct-owner-1",
        method="provider_account",
    )
    assert init_conflict.status == "conflict"

    # Wrong worker, wrong coder, wrong account MUST BE DENIED and NEVER mutate scopes
    for bad_req, w, c, a in (
        ("bad-worker", "worker-iris-01", "agy", "acct-owner-1"),
        ("bad-coder", "worker-poppy-01", "codex", "acct-owner-1"),
        ("bad-account", "worker-poppy-01", "agy", "acct-other-2"),
    ):
        bad_resp = auth.complete_challenge(
            request_uid=bad_req,
            challenge_uid=chal_uid,
            worker_uid=w,
            coder=c,
            account_ref=a,
        )
        assert bad_resp.status == "denied"
        assert bad_resp.reason == "CHALLENGE_SCOPE_MISMATCH"
        assert auth.get_state(w, c, a).state == "unverified"

    # Complete challenge cleanly within TTL
    clock.now = "2027-01-01T12:04:59Z"
    ok_resp = auth.complete_challenge(
        request_uid="auth-done-1",
        challenge_uid=chal_uid,
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-owner-1",
        auth_ttl_seconds=600,
    )
    assert ok_resp.status == "recorded_demo"
    assert ok_resp.authority_conferred == 0
    assert auth.get_state("worker-poppy-01", "agy", "acct-owner-1").state == "verified_demo"

    # Strict scope isolation: other workers/coders/accounts remain unverified!
    assert auth.get_state("worker-iris-01", "agy", "acct-owner-1").state == "unverified"
    assert auth.get_state("worker-poppy-01", "codex", "acct-owner-1").state == "unverified"
    assert auth.get_state("worker-poppy-01", "agy", "acct-other-2").state == "unverified"

    # Challenge replay DENIED
    replay_resp = auth.complete_challenge(
        request_uid="auth-replay-1",
        challenge_uid=chal_uid,
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-owner-1",
    )
    assert replay_resp.status == "denied"
    assert replay_resp.reason == "CHALLENGE_REPLAY_DENIED"

    # AUTH IS NOT AUTHORITY: even verified_demo CANNOT dispatch a held proposal!
    gate = auth.evaluate_dispatch_gate(
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-owner-1",
        has_independent_authority_grant=False,
    )
    assert gate["auth_satisfied"] is True
    assert gate["dispatch_allowed"] is False
    assert gate["status"] == "held"
    assert gate["authority_conferred"] == 0

    # Token expiry at half-open boundary (12:04:59 + 600s = 12:14:59)
    clock.now = "2027-01-01T12:14:59Z"
    assert auth.get_state("worker-poppy-01", "agy", "acct-owner-1").state == "expired"

    # Challenge expiry at boundary
    c2 = auth.initiate_auth_intent(
        request_uid="auth-req-2",
        worker_uid="worker-poppy-01",
        coder="codex",
        account_ref="acct-owner-1",
        method="provider_account",
        challenge_ttl_seconds=60,
    )
    assert c2.challenge_metadata is not None
    clock.now = "2027-01-01T12:15:59Z"  # exact expiry
    c2_late = auth.complete_challenge(
        request_uid="auth-done-2-late",
        challenge_uid=c2.challenge_metadata["challenge_uid"],
        worker_uid="worker-poppy-01",
        coder="codex",
        account_ref="acct-owner-1",
    )
    assert c2_late.status == "denied"
    assert c2_late.reason == "CHALLENGE_EXPIRED"
    assert auth.get_state("worker-poppy-01", "codex", "acct-owner-1").state == "expired"

    # Revoked and failed states
    auth.revoke("worker-poppy-01", "agy", "acct-owner-1")
    assert auth.get_state("worker-poppy-01", "agy", "acct-owner-1").state == "revoked"
    auth.fail("worker-poppy-01", "claude", "acct-owner-1")
    assert auth.get_state("worker-poppy-01", "claude", "acct-owner-1").state == "failed"

    # Sentinel never leaked in audit log
    assert sentinel_secret not in json.dumps(auth.audit_log)


def test_taisce_vault_reference_outage_raw_secret_rejection_and_offline_reconnect():
    clock = MutableClock("2027-01-01T12:00:00Z")
    taisce = SyntheticTaisceResolver(available=True)
    taisce.register(
        TaisceCredentialRefRecord(
            taisce_ref="taisce://ref/demo/iris/claude/scoped-01",
            bound_worker_uid="worker-iris-01",
            bound_coder="claude",
            bound_account_ref="acct-claude-1",
            expires_at_utc="2027-01-01T13:00:00Z",
        )
    )
    auth = WorkerAuthStateMachine(taisce=taisce, clock=clock)

    # Raw secret attempt DENIED and never stored
    raw_resp = auth.initiate_auth_intent(
        request_uid="vault-raw-1",
        worker_uid="worker-iris-01",
        coder="claude",
        account_ref="acct-claude-1",
        method="vault_reference",
        raw_secret_attempt="sk-ant-DO-NOT-STORE-RAW-SECRET-1234",
    )
    assert raw_resp.status == "denied"
    assert raw_resp.reason == "RAW_SECRET_PROHIBITED"
    assert "sk-ant-DO-NOT-STORE-RAW-SECRET-1234" not in json.dumps(auth.audit_log)

    # Raw secret masquerading as taisce_ref DENIED
    raw_ref_resp = auth.initiate_auth_intent(
        request_uid="vault-raw-2",
        worker_uid="worker-iris-01",
        coder="claude",
        account_ref="acct-claude-1",
        method="vault_reference",
        taisce_ref="sk-ant-FAKE-INLINE-KEY-99999",
    )
    assert raw_ref_resp.status == "denied"
    assert raw_ref_resp.reason == "RAW_SECRET_REJECTED"

    # Scope mismatch DENIED (bound to worker-iris-01, presented for worker-poppy-01)
    mismatch_resp = auth.initiate_auth_intent(
        request_uid="vault-scope-bad",
        worker_uid="worker-poppy-01",
        coder="claude",
        account_ref="acct-claude-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/iris/claude/scoped-01",
    )
    assert mismatch_resp.status == "denied"
    assert mismatch_resp.reason == "TAISCE_SCOPE_MISMATCH"

    # Taisce unavailable -> fail closed HELD (no fallback to another credential!)
    taisce.set_available(False)
    down_resp = auth.initiate_auth_intent(
        request_uid="vault-down",
        worker_uid="worker-iris-01",
        coder="claude",
        account_ref="acct-claude-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/iris/claude/scoped-01",
    )
    assert down_resp.status == "held"
    assert down_resp.reason == "TAISCE_UNAVAILABLE"

    # Taisce restored, worker offline -> HELD
    taisce.set_available(True)
    auth.set_worker_online("worker-iris-01", False)
    off_resp = auth.initiate_auth_intent(
        request_uid="vault-offline",
        worker_uid="worker-iris-01",
        coder="claude",
        account_ref="acct-claude-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/iris/claude/scoped-01",
    )
    assert off_resp.status == "held"
    assert off_resp.reason == "WORKER_OFFLINE"

    # Worker online -> verified_demo
    auth.set_worker_online("worker-iris-01", True)
    ok_resp = auth.initiate_auth_intent(
        request_uid="vault-ok",
        worker_uid="worker-iris-01",
        coder="claude",
        account_ref="acct-claude-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/iris/claude/scoped-01",
    )
    assert ok_resp.status == "recorded_demo"
    assert auth.get_state("worker-iris-01", "claude", "acct-claude-1").state == "verified_demo"

    # Revoke Taisce ref while offline, then reconnect -> transitions to revoked on reconnect!
    auth.set_worker_online("worker-iris-01", False)
    taisce.revoke("taisce://ref/demo/iris/claude/scoped-01")
    checked = auth.on_worker_reconnect("worker-iris-01")
    assert any(r.coder == "claude" and r.state == "revoked" for r in checked)


def test_session_lifecycle_receipts_checkpoints_handoff_dedupe_and_late_events(tmp_path: Path):
    receipt_file = tmp_path / "session_receipts.json"
    registry = CoderManifestRegistry()
    planner = CoderAdapterPlanner(registry)
    auth = WorkerAuthStateMachine(registry=registry)
    workers = build_synthetic_workers()

    # Authenticate poppy/agy and poppy/mcode
    for coder, acct in (("agy", "acct-demo-owner-agy"), ("mcode", "acct-demo-owner-mcode")):
        c = auth.initiate_auth_intent(
            request_uid=f"init-{coder}",
            worker_uid="worker-poppy-01",
            coder=coder,
            account_ref=acct,
        )
        assert c.challenge_metadata is not None
        auth.complete_challenge(
            request_uid=f"done-{coder}",
            challenge_uid=c.challenge_metadata["challenge_uid"],
            worker_uid="worker-poppy-01",
            coder=coder,
            account_ref=acct,
        )

    mgr = SessionLifecycleManager(
        registry=registry,
        planner=planner,
        auth=auth,
        receipt_store_path=receipt_file,
    )

    # Unsupported agent modeled as HELD
    s_unsup = mgr.create_session(
        session_uid="sess-unsup",
        brief_uid="BRIEF-X",
        coder="mystery_cli",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-x",
        account_ref="acct-x",
    )
    assert s_unsup.state == "held"
    assert s_unsup.last_reason == "UNSUPPORTED_CODER_HELD"

    # Missing session intent modeled as HELD
    r_missing = mgr.submit_session_intent(
        request_uid="req-missing-sess",
        session_uid="sess-does-not-exist",
        expected_revision=1,
        operation="resume",
        workers=workers,
    )
    assert r_missing.status == "held"
    assert r_missing.reason == "MISSING_SESSION_HELD"

    # Create AGY session and run fake turn to capture immutable native_session_ref + persisted receipt
    s_agy = mgr.create_session(
        session_uid="sess-agy-1",
        brief_uid="BRIEF-101",
        coder="agy",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-101",
        account_ref="acct-demo-owner-agy",
    )
    assert s_agy.state == "ready"

    executor = FakeBinaryExecutor(sandbox_root=tmp_path / "exec")
    fake_agy = (tmp_path / "exec" / "fake_agy.py")
    fake_agy.write_text(
        """
import json
print(json.dumps({"event_id": "ag-1", "type": "session.init", "conversation_id": "native-agy-777", "model": "demo-agy-v1"}), flush=True)
print(json.dumps({"event_id": "ag-2", "type": "turn.started"}), flush=True)
print(json.dumps({"event_id": "ag-3", "type": "checkpoint", "checkpoint_ref": "cp-777-1"}), flush=True)
print(json.dumps({"event_id": "ag-4", "type": "result", "message": "Done turn 1"}), flush=True)
""",
        encoding="utf-8",
    )
    executor.register_fake_binary("agy", fake_agy)
    plan_dec = planner.plan(
        PlanRequest(
            request_uid="req-plan-agy-1",
            instruction="Run turn 1",
            coder="agy",
            worker="worker-poppy-01",
            session_uid="sess-agy-1",
            worktree_ref="wt-101",
        ),
        workers,
    )
    assert plan_dec.command_plan is not None
    exec_res = mgr.run_demo_turn_with_fake_executor(
        session_uid="sess-agy-1",
        executor=executor,
        plan=plan_dec.command_plan,
        prompt_payload="Run turn 1",
        attempt_uid="att-1",
    )
    assert exec_res.outcome == "turn_completed"
    assert s_agy.identity.native_session_ref == "native-agy-777"
    assert s_agy.state == "waiting_instruction"
    assert s_agy.turn_state == "completed"
    assert s_agy.scientific_verdict == "not_assessed"
    assert receipt_file.exists()

    # Duplicate event replay ignored cleanly
    dup_ok, dup_reason = mgr.ingest_event(
        "sess-agy-1",
        NormalizedEvent(
            event_uid="dup-1",
            source_event_id="ag-4",
            sequence=99,
            event_type="turn_completed",
            observed_at_utc="2027-01-01T12:05:00Z",
            coder="agy",
            model="demo-agy-v1",
            session_uid="sess-agy-1",
            native_session_ref="native-agy-777",
            generation=1,
            worker_uid="worker-poppy-01",
            worktree_ref="wt-101",
            summary="duplicate",
        ),
    )
    assert dup_ok is False and dup_reason == "DUPLICATE_EVENT_IGNORED"

    # SIGSTOP checkpoint explicitly DENIED
    r_sigstop = mgr.submit_session_intent(
        request_uid="req-sigstop",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision,
        operation="pause_at_checkpoint",
        use_sigstop=True,
    )
    assert r_sigstop.status == "denied"
    assert r_sigstop.reason == "SIGSTOP_NOT_SAFE_CHECKPOINT"

    # Safe checkpoint pause succeeds
    r_pause = mgr.submit_session_intent(
        request_uid="req-pause",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision,
        operation="pause_at_checkpoint",
    )
    assert r_pause.status == "recorded_demo"
    assert s_agy.state == "paused"

    # Stale expected_revision -> conflict
    r_stale = mgr.submit_session_intent(
        request_uid="req-stale",
        session_uid="sess-agy-1",
        expected_revision=1,
        operation="queue_followup",
        instruction="Stale attempt",
    )
    assert r_stale.status == "conflict"

    # Queue follow-up at safe boundary + idempotency
    r_q = mgr.submit_session_intent(
        request_uid="req-q1",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision,
        operation="queue_followup",
        instruction="Next safe turn",
    )
    assert r_q.status == "recorded_demo"
    r_q_dup = mgr.submit_session_intent(
        request_uid="req-q1",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision - 1,
        operation="queue_followup",
        instruction="Next safe turn",
    )
    assert r_q_dup == r_q
    r_q_conflict = mgr.submit_session_intent(
        request_uid="req-q1",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision - 1,
        operation="queue_followup",
        instruction="ALTERED PAYLOAD",
    )
    assert r_q_conflict.status == "conflict"

    # Cross-coder native resume FORBIDDEN -> HELD recommending handoff
    r_cross = mgr.submit_session_intent(
        request_uid="req-cross-resume",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision,
        operation="resume",
        workers=workers,
        target_coder="codex",
    )
    assert r_cross.status == "held"
    assert r_cross.reason == "CROSS_SCOPE_NATIVE_RESUME_FORBIDDEN"

    # Unacknowledged cancel -> unknown_uncertain
    s_unc = mgr.create_session(
        session_uid="sess-uncertain",
        brief_uid="BRIEF-102",
        coder="agy",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-102",
        account_ref="acct-demo-owner-agy",
        native_session_ref="native-agy-888",
    )
    r_unc = mgr.submit_session_intent(
        request_uid="req-unc-cancel",
        session_uid="sess-uncertain",
        expected_revision=s_unc.revision,
        operation="cancel",
        cancel_acknowledged=False,
    )
    assert r_unc.status == "held"
    assert s_unc.state == "unknown_uncertain"

    # Acknowledged cancel -> terminal cancelled; late events CANNOT reopen it!
    r_can = mgr.submit_session_intent(
        request_uid="req-can-agy",
        session_uid="sess-agy-1",
        expected_revision=s_agy.revision,
        operation="cancel",
        cancel_acknowledged=True,
    )
    assert r_can.status == "recorded_demo"
    assert s_agy.state == "cancelled"

    late_ok, late_reason = mgr.ingest_event(
        "sess-agy-1",
        NormalizedEvent(
            event_uid="late-1",
            source_event_id="ag-late-999",
            sequence=100,
            event_type="turn_started",
            observed_at_utc="2027-01-01T12:10:00Z",
            coder="agy",
            model="demo-agy-v1",
            session_uid="sess-agy-1",
            native_session_ref="native-agy-777",
            generation=1,
            worker_uid="worker-poppy-01",
            worktree_ref="wt-101",
            summary="late start",
        ),
    )
    assert late_ok is False and late_reason == "LATE_EVENT_TERMINAL_SESSION_IMMUTABLE"
    assert s_agy.state == "cancelled"

    # MCode session: headless resume HELD, explicit handoff creates new native session preserving original!
    s_mc = mgr.create_session(
        session_uid="sess-mcode-1",
        brief_uid="BRIEF-103",
        coder="mcode",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-103",
        account_ref="acct-demo-owner-mcode",
        native_session_ref="native-mcode-555",
        checkpoint_ref="cp-mcode-1",
    )
    r_mc_res = mgr.submit_session_intent(
        request_uid="req-mc-res",
        session_uid="sess-mcode-1",
        expected_revision=s_mc.revision,
        operation="resume",
        workers=workers,
    )
    assert r_mc_res.status == "held"
    assert r_mc_res.reason == "MCODE_HEADLESS_RESUME_UNQUALIFIED"

    r_ho = mgr.submit_session_intent(
        request_uid="req-mc-handoff",
        session_uid="sess-mcode-1",
        expected_revision=s_mc.revision,
        operation="handoff",
        target_coder="agy",
        target_worker="worker-poppy-01",
        target_account_ref="acct-demo-owner-agy",
    )
    assert r_ho.status == "held"
    assert r_ho.handoff_session is not None
    assert r_ho.handoff_session["session_uid"] != "sess-mcode-1"
    assert r_ho.handoff_session["native_session_ref"] is None  # Fresh native session!
    assert r_ho.handoff_session["parent_session_uid"] == "sess-mcode-1"
    assert r_ho.handoff_session["coder"] == "agy"
    # Original MCode session preserved untouched
    assert s_mc.identity.native_session_ref == "native-mcode-555"


def test_wave11_conformance_vector_bundle_json_and_zero_secret_leaks():
    bundle = build_conformance_vector_bundle()
    serialized = json.dumps(bundle, sort_keys=True)
    roundtrip = json.loads(serialized)

    assert roundtrip["contract_version"] == "ops-preview/0.1"
    assert roundtrip["authority_conferred"] == 0
    assert roundtrip["dispatch_performed"] is False
    assert roundtrip["manifest"]["real_qualification"] == "NOT_RUN"
    assert roundtrip["manifest"]["real_execution_exposed"] is False
    assert len(roundtrip["workers_projection"]) == 4

    # Verify sentinel values were redacted out of normalized stream fixtures
    norm_adv = json.dumps(roundtrip["fake_stream_fixtures_normalized"]["adversarial_untrusted_and_sentinels"])
    assert "SYNTH_TOKEN_SENTINEL_9999" not in norm_adv
    assert "SYNTH_CODE_8888" not in norm_adv
    assert "sk-proj-SYNTHETIC000000000000" not in norm_adv
    assert REDACTED_SENTINEL in norm_adv

    # Verify key session vectors
    sv = roundtrip["session_intent_vectors"]
    assert sv["mcode_unqualified_headless_resume_held"]["status"] == "held"
    assert sv["mcode_unqualified_headless_resume_held"]["reason"] == "MCODE_HEADLESS_RESUME_UNQUALIFIED"
    assert sv["missing_native_id_resume_held"]["status"] == "held"
    assert sv["sigstop_checkpoint_denied"]["status"] == "denied"
    assert sv["mcode_to_agy_explicit_handoff"]["handoff_session"]["native_session_ref"] is None

    # Verify auth-is-not-authority vector
    av = roundtrip["auth_intent_vectors"]
    assert av["auth_is_not_authority_gate"]["auth_satisfied"] is True
    assert av["auth_is_not_authority_gate"]["dispatch_allowed"] is False
    assert av["auth_is_not_authority_gate"]["authority_conferred"] == 0
