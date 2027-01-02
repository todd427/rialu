"""
tests/coder_preview/test_remediation_coder_003.py — RIALU-CODER-003 adversarial,
hardening, interoperability, durable lease, race, redaction, and live-streaming
qualification suite covering CODER-REV-01 through CODER-REV-07.

CPU-only, fake executors only, zero network, zero real provider binaries/logins.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
import time

import pytest

from v2_coder_preview import (
    AttemptConflictError,
    BoundedBuffer,
    CoderAdapterPlanner,
    CoderManifestRegistry,
    DuplicateLaunchError,
    FakeBinaryExecutor,
    PlanRequest,
    REDACTED_SENTINEL,
    Redactor,
    SESSION_STATES,
    SessionLifecycleManager,
    StreamEventParser,
    SyntheticTaisceResolver,
    TaisceCredentialRefRecord,
    WorkerAuthStateMachine,
    build_conformance_vector_bundle,
    build_synthetic_workers,
    canonicalize_worker_uid,
)


class _Clock:
    def __init__(self, initial: str = "2027-01-02T12:00:00Z") -> None:
        self.now = initial

    def __call__(self) -> str:
        return self.now


def _write_fake(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.write_text(body, encoding="utf-8")
    p.chmod(0o700)
    return p


# ── CODER-REV-01: Typed Exact Allowlist & Adversarial Flag Rejection ─────────

def test_rev01_typed_allowlist_accepts_only_exact_permitted_flags_and_rejects_all_others():
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    # Valid typed allowlisted flags pass cleanly
    d_codex = planner.plan(
        PlanRequest(
            request_uid="rev01-ok-codex",
            instruction="Read-only check",
            coder="codex",
            worker="wrk_poppy",
            permission_profile="read_only_review",
            extra_flags=("--color", "never"),
        ),
        workers,
    )
    assert d_codex.eligible is True and d_codex.command_plan is not None
    assert d_codex.command_plan.argv[-2:] == ("--color", "never")

    d_claude = planner.plan(
        PlanRequest(
            request_uid="rev01-ok-claude",
            instruction="Read-only check",
            coder="claude",
            worker="wrk_iris",
            permission_profile="read_only_review",
            requested_billing_mode="vault_reference",
            extra_flags=("--max-turns", "12"),
        ),
        workers,
    )
    assert d_claude.eligible is True and d_claude.command_plan is not None
    assert d_claude.command_plan.argv[-2:] == ("--max-turns", "12")

    # Adversarial / unallowlisted / malformed extra_flags all fail closed
    bad_cases = [
        ("codex", "wrk_poppy", "provider_account", ("--color=never",)),  # equals form disallowed
        ("codex", "wrk_poppy", "provider_account", ("--color", "always")),  # enum out of allowlist
        ("codex", "wrk_poppy", "provider_account", ("--color",)),  # missing arg
        ("codex", "wrk_poppy", "provider_account", ("--color", "never", "--color", "never")),  # duplicate
        ("codex", "wrk_poppy", "provider_account", ("-s", "workspace-write")),  # short override
        ("codex", "wrk_poppy", "provider_account", ("-a", "never")),  # short approval override
        ("codex", "wrk_poppy", "provider_account", ("--unknown-flag",)),  # fail closed
        ("claude", "wrk_iris", "vault_reference", ("--max-turns", "0")),  # int out of range
        ("claude", "wrk_iris", "vault_reference", ("--max-turns", "999")),  # int > max
        ("claude", "wrk_iris", "vault_reference", ("--max-turns", "ten")),  # non-int
        ("claude", "wrk_iris", "vault_reference", ("--max-turns=5",)),  # equals disallowed
        ("claude", "wrk_iris", "vault_reference", ("--allowedTools", "Bash")),  # reserved override
        ("agy", "wrk_poppy", "provider_account", ("--conversation", "other-sess")),  # session hijack
        ("agy", "wrk_poppy", "provider_account", ("--unknown",)),  # empty allowlist fails closed
        ("mcode", "wrk_poppy", "provider_account", ("-C", "/tmp")),  # worktree escape short flag
        ("mcode", "wrk_poppy", "provider_account", ("--session", "other-sess")),  # session hijack
        ("codex", "wrk_poppy", "provider_account", ("  --color  ", "never")),  # whitespace padded
    ]
    for idx, (coder, worker, billing, flags) in enumerate(bad_cases):
        dec = planner.plan(
            PlanRequest(
                request_uid=f"rev01-bad-{idx}",
                instruction="Audit",
                coder=coder,
                worker=worker,
                permission_profile="read_only_review",
                requested_billing_mode=billing,
                extra_flags=flags,
            ),
            workers,
        )
        assert dec.eligible is False and dec.command_plan is None, (
            f"Expected rejection for coder={coder} flags={flags!r}"
        )


# ── CODER-REV-02: Bounded Output Flood Preserves All Critical Control Events ─

def test_rev02_bounded_stdout_and_stderr_flood_preserves_control_and_terminal_events():
    red = Redactor(extra_sentinels=("FLOOD_SECRET_999",))
    parser = StreamEventParser(
        coder="codex",
        session_uid="sess-flood",
        generation=1,
        worker_uid="wrk_poppy",
        worktree_ref="wt-flood",
        expected_native_session_ref="thread-good-001",
        redactor=red,
        stdout_buffer=BoundedBuffer(max_lines=10, max_bytes=2048, max_line_bytes=256),
        stderr_buffer=BoundedBuffer(max_lines=5, max_bytes=1024, max_line_bytes=256),
    )

    # Flood 200 noisy stdout deltas + 1 oversized (>80KB) malformed line
    for i in range(200):
        parser.feed_stdout_line(
            json.dumps({"event_id": f"m-{i}", "type": "message_delta", "text": f"noise {i} FLOOD_SECRET_999"})
        )
    parser.feed_stdout_line("{" + ("A" * 80000))  # oversized line bounded safely

    # Flood 50 noisy stderr lines
    for i in range(50):
        parser.feed_stderr_line(f"debug stderr line {i} Authorization: Basic dXNlcjpwYXNz")

    assert parser.stdout_buffer.truncated is True
    assert len(parser.stdout_buffer.lines) <= 10
    assert parser.stderr_buffer.truncated is True
    assert len(parser.stderr_buffer.lines) <= 5
    assert parser.suppressed_non_critical_events >= 180

    # Critical control/terminal events MUST still parse and emit in order after flood!
    ev_cp = parser.feed_stdout_line(json.dumps({"event_id": "cp-1", "type": "checkpoint", "checkpoint_ref": "cp-after-flood"}))
    ev_q = parser.feed_stdout_line(json.dumps({"event_id": "q-1", "type": "quota_exhausted", "message": "429 Too Many Requests"}))
    ev_c = parser.feed_stdout_line(json.dumps({"event_id": "c-1", "type": "thread.started", "thread_id": "thread-EVIL"}))
    ev_t = parser.feed_stdout_line(json.dumps({"event_id": "t-1", "type": "turn.completed", "message": "finished"}))
    ev_se = parser.feed_stderr_line("FATAL: 401 Unauthorized - token expired FLOOD_SECRET_999")

    assert ev_cp is not None and ev_cp.event_type == "checkpoint_reached"
    assert ev_q is not None and ev_q.event_type == "quota_exhausted"
    assert ev_c is not None and ev_c.event_type == "provenance_conflict"
    assert ev_t is not None and ev_t.event_type == "turn_completed"
    assert ev_se is not None and ev_se.event_type == "auth_expired"

    # Sequence strictly monotonic and zero secret leakage
    seqs = [e.sequence for e in parser.events]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    dumped = json.dumps([e.to_dict() for e in parser.events]) + json.dumps(parser.stdout_buffer.lines)
    assert "FLOOD_SECRET_999" not in dumped
    assert "dXNlcjpwYXNz" not in dumped


# ── CODER-REV-03: Opaque Refs, No Latest, Full Idempotency & Exact Resume ────

def test_rev03_opaque_validation_no_latest_bool_generation_and_exact_resume_binding():
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    # Path traversal, path separators, blind latest aliases, secret account_ref, bool generation all denied
    bad_requests = [
        PlanRequest(request_uid="r-trav1", instruction="x", coder="agy", worker="wrk_poppy", worktree_ref="../etc"),
        PlanRequest(request_uid="r-trav2", instruction="x", coder="agy", worker="wrk_poppy", worktree_ref="a/b"),
        PlanRequest(request_uid="r-trav3", instruction="x", coder="agy", worker="wrk_poppy", worktree_ref="a\\b"),
        PlanRequest(request_uid="r-latest1", instruction="x", coder="agy", worker="wrk_poppy", operation="resume", native_session_ref="latest"),
        PlanRequest(request_uid="r-latest2", instruction="x", coder="agy", worker="wrk_poppy", operation="resume", native_session_ref="LAST"),
        PlanRequest(request_uid="r-latest3", instruction="x", coder="agy", worker="wrk_poppy", operation="resume", native_session_ref="@latest"),
        PlanRequest(request_uid="r-boolgen", instruction="x", coder="agy", worker="wrk_poppy", session_generation=True),  # type: ignore[arg-type]
        PlanRequest(request_uid="r-zerogen", instruction="x", coder="agy", worker="wrk_poppy", session_generation=0),
        PlanRequest(request_uid="r-secacct", instruction="x", coder="agy", worker="wrk_poppy", account_ref="sk-ant-SECRETKEY123456"),
    ]
    for req in bad_requests:
        dec = planner.plan(req, workers)
        assert dec.status == "denied" and dec.eligible is False and dec.command_plan is None

    # SessionLifecycleManager exact binding & complete idempotency digest
    auth = WorkerAuthStateMachine()
    init = auth.initiate_auth_intent(request_uid="i-r3", worker_uid="wrk_poppy", coder="agy", account_ref="acct-demo-owner-agy")
    auth.complete_challenge(
        request_uid="d-r3",
        challenge_uid=init.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
    )
    mgr = SessionLifecycleManager(planner=planner, auth=auth)
    s = mgr.create_session(
        session_uid="sess-r3-exact",
        brief_uid="BRIEF-R3",
        coder="agy",
        worker_uid="wrk_poppy",
        worktree_ref="wt-exact-01",
        account_ref="acct-demo-owner-agy",
        generation=4,
        native_session_ref="conv-exact-01",
    )

    # Boolean expected_revision and expected_generation rejected
    r_bool_rev = mgr.submit_session_intent(
        request_uid="req-bool-rev",
        session_uid="sess-r3-exact",
        expected_revision=True,  # type: ignore[arg-type]
        operation="resume",
        workers=workers,
    )
    assert r_bool_rev.status == "denied" and r_bool_rev.reason == "INVALID_EXPECTED_REVISION"

    r_bool_gen = mgr.submit_session_intent(
        request_uid="req-bool-gen",
        session_uid="sess-r3-exact",
        expected_revision=s.revision,
        operation="resume",
        workers=workers,
        expected_generation=True,  # type: ignore[arg-type]
    )
    assert r_bool_gen.status == "denied" and r_bool_gen.reason == "INVALID_EXPECTED_GENERATION"

    # Mismatched generation, worktree, account, native_session_ref all conflict with command_plan=None
    for rid, kwargs, expected_reason in (
        ("r3-bad-gen", {"expected_generation": 3}, "GENERATION_BINDING_MISMATCH"),
        ("r3-bad-wt", {"expected_worktree_ref": "wt-stale"}, "WORKTREE_BINDING_MISMATCH"),
        ("r3-bad-acct", {"expected_account_ref": "acct-other"}, "ACCOUNT_BINDING_MISMATCH"),
        ("r3-bad-nat", {"expected_native_session_ref": "conv-wrong"}, "NATIVE_SESSION_BINDING_MISMATCH"),
    ):
        resp = mgr.submit_session_intent(
            request_uid=rid,
            session_uid="sess-r3-exact",
            expected_revision=s.revision,
            operation="resume",
            workers=workers,
            **kwargs,
        )
        assert resp.status == "conflict" and resp.reason == expected_reason and resp.command_plan is None

    # Exact matching resume succeeds (staged held)
    r_ok = mgr.submit_session_intent(
        request_uid="r3-exact-ok",
        session_uid="sess-r3-exact",
        expected_revision=s.revision,
        operation="resume",
        workers=workers,
        expected_generation=4,
        expected_worktree_ref="wt-exact-01",
        expected_account_ref="acct-demo-owner-agy",
        expected_native_session_ref="conv-exact-01",
    )
    assert r_ok.status == "held" and r_ok.command_plan is not None

    # Idempotency conflict when cancel_acknowledged or mcode_explicit_resume_qualified_version changes
    r_c1 = mgr.submit_session_intent(
        request_uid="req-cancel-idem",
        session_uid="sess-r3-exact",
        expected_revision=s.revision,
        operation="cancel",
        cancel_acknowledged=False,
    )
    r_c2 = mgr.submit_session_intent(
        request_uid="req-cancel-idem",
        session_uid="sess-r3-exact",
        expected_revision=s.revision - 1,
        operation="cancel",
        cancel_acknowledged=True,
    )
    assert r_c1.status == "held" and s.state == "unknown"
    assert r_c2.status == "conflict" and r_c2.reason == "IDEMPOTENCY_PAYLOAD_CONFLICT"


# ── CODER-REV-04: Pre-Launch Auth Freshness, Crash/Restart Lease & Races ─────

def test_rev04_prelaunch_fresh_auth_crash_restart_uncertain_hold_and_concurrent_race(tmp_path: Path):
    clock = _Clock("2027-01-02T12:00:00Z")
    reg = CoderManifestRegistry()
    planner = CoderAdapterPlanner(reg)
    auth = WorkerAuthStateMachine(registry=reg, clock=clock)
    workers = build_synthetic_workers()

    init = auth.initiate_auth_intent(request_uid="i-r4", worker_uid="wrk_poppy", coder="agy", account_ref="acct-demo-owner-agy")
    auth.complete_challenge(
        request_uid="d-r4",
        challenge_uid=init.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
        auth_ttl_seconds=60,
    )
    mgr = SessionLifecycleManager(registry=reg, planner=planner, auth=auth, clock=clock)
    s = mgr.create_session(
        session_uid="sess-r4-fresh",
        brief_uid="BRIEF-R4",
        coder="agy",
        worker_uid="wrk_poppy",
        worktree_ref="wt-r4",
        account_ref="acct-demo-owner-agy",
    )
    assert s.state == "ready"

    sandbox = tmp_path / "sb_r4"
    executor = FakeBinaryExecutor(sandbox_root=sandbox)
    script = _write_fake(
        sandbox,
        "fake_r4.py",
        "import json, time\n"
        "print(json.dumps({'event_id':'1','type':'session.init','conversation_id':'conv-r4'}), flush=True)\n"
        "time.sleep(0.25)\n"
        "print(json.dumps({'event_id':'2','type':'result','message':'done'}), flush=True)\n",
    )
    executor.register_fake_binary("agy", script)

    plan = planner.plan(
        PlanRequest(
            request_uid="p-r4",
            instruction="Run safely",
            coder="agy",
            worker="wrk_poppy",
            session_uid="sess-r4-fresh",
            worktree_ref="wt-r4",
        ),
        workers,
    ).command_plan
    assert plan is not None

    # 1. Prompt substitution mismatch refused before spawn
    with pytest.raises(ValueError, match="Prompt payload"):
        mgr.run_demo_turn_with_fake_executor(
            session_uid="sess-r4-fresh",
            executor=executor,
            plan=plan,
            prompt_payload="SUBSTITUTED PROMPT",
            attempt_uid="att-sub-1",
        )
    assert executor.spawn_count == 0

    # 2. Stale/expired auth detected fresh at pre-launch before spawn!
    clock.now = "2027-01-02T12:01:00Z"  # exact expiry
    with pytest.raises(PermissionError, match="fresh auth state"):
        mgr.run_demo_turn_with_fake_executor(
            session_uid="sess-r4-fresh",
            executor=executor,
            plan=plan,
            prompt_payload="Run safely",
            attempt_uid="att-exp-1",
        )
    assert executor.spawn_count == 0
    assert s.state == "auth_required"

    # 3. Simulated crash leaving 'in_progress' lease in SQLite -> restarted executor holds as unknown_uncertain, 0 spawn!
    conn = sqlite3.connect(str(sandbox / ".attempt_leases.sqlite3"))
    conn.execute(
        """
        INSERT INTO attempt_leases (
            session_uid, attempt_uid, plan_digest, prompt_sha256,
            coder, worker_uid, worktree_ref, session_generation,
            lease_state, result_json, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'in_progress', NULL, ?)
        """,
        (
            "sess-r4-fresh",
            "att-crashed-01",
            plan.plan_digest,
            plan.prompt_sha256,
            plan.coder,
            plan.worker_uid,
            plan.worktree_ref,
            plan.session_generation,
            "2027-01-02T12:00:10Z",
        ),
    )
    conn.commit()
    conn.close()

    ex_restarted = FakeBinaryExecutor(sandbox_root=sandbox)
    ex_restarted.register_fake_binary("agy", script)
    crash_res = ex_restarted.run_plan(plan=plan, prompt_payload="Run safely", attempt_uid="att-crashed-01")
    assert crash_res.outcome == "unknown_uncertain"
    assert ex_restarted.spawn_count == 0
    lease = ex_restarted.get_attempt_lease("sess-r4-fresh", "att-crashed-01")
    assert lease is not None and lease["lease_state"] == "uncertain_held"

    # Altered plan replay against uncertain_held lease raises AttemptConflictError!
    plan_alt = planner.plan(
        PlanRequest(
            request_uid="p-r4-alt",
            instruction="Altered instruction",
            coder="agy",
            worker="wrk_poppy",
            session_uid="sess-r4-fresh",
            worktree_ref="wt-r4",
        ),
        workers,
    ).command_plan
    assert plan_alt is not None
    with pytest.raises(AttemptConflictError):
        ex_restarted.run_plan(plan=plan_alt, prompt_payload="Altered instruction", attempt_uid="att-crashed-01")
    assert ex_restarted.spawn_count == 0

    # 4. Concurrent race on same attempt_uid: exactly 1 spawn, loser gets DuplicateLaunchError!
    outcomes: list[object] = []
    barrier = threading.Barrier(2)

    def _worker() -> None:
        barrier.wait()
        try:
            res = ex_restarted.run_plan(plan=plan, prompt_payload="Run safely", attempt_uid="att-race-01")
            outcomes.append(res)
        except Exception as exc:
            outcomes.append(exc)

    t1 = threading.Thread(target=_worker)
    t2 = threading.Thread(target=_worker)
    t1.start()
    t2.start()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)
    assert ex_restarted.spawn_count == 1
    assert any(isinstance(o, DuplicateLaunchError) for o in outcomes) or all(
        getattr(o, "outcome", None) == "turn_completed" for o in outcomes
    )


# ── CODER-REV-05 & 07: Live Control Transitions, Cleanup, Redaction & Reconnect ─

@pytest.mark.parametrize(
    ("event_payload", "expected_outcome", "expected_session_state"),
    [
        ({"event_id": "lp-1", "type": "permission_request", "tool": "bash", "message": "Do you want to proceed?"}, "permission_prompt", "held"),
        ({"event_id": "la-1", "type": "auth_expired", "message": "401 Unauthorized"}, "auth_expired", "auth_required"),
        ({"event_id": "lq-1", "type": "quota_exhausted", "message": "429 Too Many Requests"}, "quota_exhausted", "held"),
    ],
)
def test_rev07_live_delayed_control_events_short_circuit_and_cleanup_children(
    tmp_path: Path,
    event_payload: dict,
    expected_outcome: str,
    expected_session_state: str,
):
    sandbox = tmp_path / f"sb_live_{expected_outcome}"
    gc_pid_file = sandbox / "gc.pid"
    executor = FakeBinaryExecutor(sandbox_root=sandbox)
    script = _write_fake(
        sandbox,
        "fake_live_ctrl.py",
        f"import json, subprocess, sys, time\n"
        f"from pathlib import Path\n"
        f"gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
        f"Path({str(gc_pid_file)!r}).write_text(str(gc.pid), encoding='utf-8')\n"
        f"print(json.dumps({{'event_id':'init','type':'session.init','conversation_id':'conv-live'}}), flush=True)\n"
        f"time.sleep(0.05)\n"
        f"print(json.dumps({event_payload!r}), flush=True)\n"
        f"time.sleep(30)\n",
    )
    executor.register_fake_binary("agy", script)

    auth = WorkerAuthStateMachine()
    init = auth.initiate_auth_intent(request_uid="i-lv", worker_uid="wrk_poppy", coder="agy", account_ref="acct-demo-owner-agy")
    auth.complete_challenge(
        request_uid="d-lv",
        challenge_uid=init.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
    )
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    mgr = SessionLifecycleManager(planner=planner, auth=auth)
    sess = mgr.create_session(
        session_uid=f"sess-live-{expected_outcome}",
        brief_uid="BRIEF-LIVE",
        coder="agy",
        worker_uid="wrk_poppy",
        worktree_ref="wt-live",
        account_ref="acct-demo-owner-agy",
    )
    plan = planner.plan(
        PlanRequest(
            request_uid=f"plan-live-{expected_outcome}",
            instruction="delayed control test",
            coder="agy",
            worker="wrk_poppy",
            session_uid=sess.identity.session_uid,
            worktree_ref="wt-live",
        ),
        workers,
    ).command_plan
    assert plan is not None

    t0 = time.monotonic()
    res = mgr.run_demo_turn_with_fake_executor(
        session_uid=sess.identity.session_uid,
        executor=executor,
        plan=plan,
        prompt_payload="delayed control test",
        attempt_uid=f"att-live-{expected_outcome}",
        timeout_seconds=3.0,
    )
    elapsed = time.monotonic() - t0
    assert elapsed < 2.5, f"Expected timely live short-circuit, took {elapsed:.2f}s"
    assert res.outcome == expected_outcome
    assert res.timed_out is False
    assert res.child_cleanup_verified is True
    assert sess.state == expected_session_state

    gc_pid = int(gc_pid_file.read_text(encoding="utf-8").strip())
    with pytest.raises(ProcessLookupError):
        os.kill(gc_pid, 0)


def test_rev05_and_rev07_reconnect_requires_fresh_local_observation_and_redaction_holds():
    clock = _Clock("2027-01-02T12:00:00Z")
    auth = WorkerAuthStateMachine(clock=clock, strict_manifest_auth_methods=True)
    init = auth.initiate_auth_intent(
        request_uid="rc-init", worker_uid="wrk_poppy", coder="agy", account_ref="acct-1", method="provider_account"
    )
    auth.complete_challenge(
        request_uid="rc-done",
        challenge_uid=init.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-1",
    )
    assert auth.get_state("wrk_poppy", "agy", "acct-1").state == "verified_demo"

    # Strict mode denies unsupported vault_reference for agy/mcode with zero state mutation
    rev_before = auth.get_state("wrk_poppy", "agy", "acct-1").revision
    unsup = auth.initiate_auth_intent(
        request_uid="rc-unsup-vault",
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/poppy/agy/nope",
    )
    assert unsup.status == "denied" and unsup.reason == "VAULT_REFERENCE_UNSUPPORTED_FOR_CODER"
    assert auth.get_state("wrk_poppy", "agy", "acct-1").state == "verified_demo"
    assert auth.get_state("wrk_poppy", "agy", "acct-1").revision == rev_before

    # Disconnect + reconnect downgrades provider_account -> unverified
    auth.set_worker_online("wrk_poppy", False)
    rechecked = auth.on_worker_reconnect("wrk_poppy")
    assert rechecked[0].state == "unverified"
    assert rechecked[0].last_reason == "RECONNECT_LOCAL_STATUS_RECHECK_REQUIRED"

    # Fresh simulated local status observation re-verifies (authority_conferred=0)
    obs_false = auth.record_local_status_observation(
        request_uid="rc-obs-false",
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-1",
        observed_authenticated=False,
    )
    assert obs_false.status == "held" and auth.get_state("wrk_poppy", "agy", "acct-1").state == "required"

    obs_ok = auth.record_local_status_observation(
        request_uid="rc-obs-ok",
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-1",
        observed_authenticated=True,
    )
    assert obs_ok.status == "recorded_demo" and obs_ok.authority_conferred == 0
    assert auth.get_state("wrk_poppy", "agy", "acct-1").state == "verified_demo"

    # Offline local status observation remains held
    auth.set_worker_online("wrk_poppy", False)
    obs_off = auth.record_local_status_observation(
        request_uid="rc-obs-off",
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-1",
        observed_authenticated=True,
    )
    assert obs_off.status == "held" and obs_off.reason == "WORKER_OFFLINE"
    auth.set_worker_online("wrk_poppy", True)

    # Invalid worker_uid denied with zero state mutation
    bad_w = auth.initiate_auth_intent(
        request_uid="rc-bad-worker",
        worker_uid="../bad-worker",
        coder="agy",
        account_ref="acct-1",
    )
    assert bad_w.status == "denied" and bad_w.reason == "INVALID_WORKER_UID"

    # Redactor scrubs Set-Cookie, Basic, Digest, and postgres URL userinfo
    red = Redactor()
    for secret, sample in (
        ("c2VjcmV0OnBhc3M=", "Authorization: Basic c2VjcmV0OnBhc3M="),
        ("tok_set_cookie_99", "Set-Cookie: sid=tok_set_cookie_99; HttpOnly; Secure"),
        ("DbPass42", "postgres://admin:DbPass42@db.example.invalid:5432/rialu"),
    ):
        r = red.redact_text(sample)
        assert secret not in r.text and REDACTED_SENTINEL in r.text


# ── CODER-REV-06: Interoperability & Conformance Vectors ─────────────────────

def test_rev06_interop_worker_uids_capabilities_states_a2_and_vectors():
    assert canonicalize_worker_uid("worker-poppy-01") == "wrk_poppy"
    assert canonicalize_worker_uid("wrk_iris") == "wrk_iris"
    assert canonicalize_worker_uid("worker-custom-99") == "worker-custom-99"

    # SESSION_STATES aligns with ops-preview/0.1 (timeout / unknown, no unknown_uncertain drift)
    assert "timeout" in SESSION_STATES and "unknown" in SESSION_STATES
    assert "unknown_uncertain" not in SESSION_STATES

    reg = CoderManifestRegistry()
    assert reg.require("agy").auth.supports_taisce_api_key_ref is False
    assert reg.require("mcode").auth.supports_taisce_api_key_ref is False
    assert reg.require("codex").auth.supports_taisce_api_key_ref is True
    assert reg.require("claude").auth.supports_taisce_api_key_ref is True

    bundle = build_conformance_vector_bundle()
    assert bundle["contract_version"] == "ops-preview/0.1"
    assert bundle["authority_conferred"] == 0
    assert bundle["dispatch_performed"] is False
    assert bundle["sessions"] == []  # W11 A2: real observed sessions empty offline
    assert len(bundle["simulated_sessions"]) >= 3
    for ses in bundle["simulated_sessions"]:
        assert ses["is_simulated"] is True
        assert "capabilities" in ses
        assert ses["capabilities"]["real_qualification"] == "NOT_RUN"
    assert bundle["auth_intent_vectors"]["unsupported_vault_ref_for_agy_denied"]["status"] == "denied"
    assert bundle["work_intent_vectors"]["path_traversal_worktree_rejected"]["eligible"] is False
    assert bundle["work_intent_vectors"]["equals_override_flag_rejected"]["eligible"] is False
    assert bundle["session_intent_vectors"]["stale_generation_resume_conflict"]["status"] == "conflict"
    assert bundle["session_intent_vectors"]["mcode_to_agy_explicit_handoff"]["linked_intent_uid"] is not None
    assert len(bundle["ops_coordination_incompatibilities"]) >= 4


def test_rev04_prelaunch_rejects_all_identity_field_mismatches_and_unsafe_handoff(tmp_path: Path):
    """Verify every identity/profile/worker-online/handoff pre-launch boundary fails closed."""
    from dataclasses import replace

    auth = WorkerAuthStateMachine()
    init = auth.initiate_auth_intent(request_uid="pl-i", worker_uid="wrk_poppy", coder="agy", account_ref="acct-demo-owner-agy")
    auth.complete_challenge(
        request_uid="pl-d",
        challenge_uid=init.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
    )
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    mgr = SessionLifecycleManager(planner=planner, auth=auth)
    sess = mgr.create_session(
        session_uid="sess-pl-1",
        brief_uid="BRIEF-PL",
        coder="agy",
        worker_uid="wrk_poppy",
        worktree_ref="wt-pl-1",
        account_ref="acct-demo-owner-agy",
        generation=2,
        native_session_ref="conv-pl-1",
    )
    good_plan = planner.plan(
        PlanRequest(
            request_uid="pl-plan",
            instruction="Check",
            coder="agy",
            worker="wrk_poppy",
            operation="resume",
            session_uid="sess-pl-1",
            worktree_ref="wt-pl-1",
            session_generation=2,
            native_session_ref="conv-pl-1",
        ),
        workers,
    ).command_plan
    assert good_plan is not None

    executor = FakeBinaryExecutor(sandbox_root=tmp_path / "sb_pl")
    script = _write_fake(tmp_path / "sb_pl", "fake_pl.py", "print('{}')\n")
    executor.register_fake_binary("agy", script)

    for bad_plan in (
        replace(good_plan, coder="codex"),
        replace(good_plan, worker_uid="wrk_iris"),
        replace(good_plan, worktree_ref="wt-other"),
        replace(good_plan, session_uid="sess-other"),
        replace(good_plan, session_generation=99),
        replace(good_plan, permission_profile="read_only_review"),
        replace(good_plan, account_ref="acct-other"),
        replace(good_plan, native_session_ref="conv-other"),
    ):
        with pytest.raises(ValueError):
            mgr.run_demo_turn_with_fake_executor(
                session_uid="sess-pl-1",
                executor=executor,
                plan=bad_plan,
                prompt_payload="Check",
                attempt_uid="att-pl-mismatch",
            )
    assert executor.spawn_count == 0

    # Offline worker rejected at pre-launch
    auth.set_worker_online("wrk_poppy", False)
    with pytest.raises(PermissionError, match="offline"):
        mgr.run_demo_turn_with_fake_executor(
            session_uid="sess-pl-1",
            executor=executor,
            plan=good_plan,
            prompt_payload="Check",
            attempt_uid="att-pl-off",
        )
    assert executor.spawn_count == 0
    auth.set_worker_online("wrk_poppy", True)

    # Handoff rejects path traversal in target_worktree_ref
    ho_bad = mgr.submit_session_intent(
        request_uid="pl-ho-bad",
        session_uid="sess-pl-1",
        expected_revision=sess.revision,
        operation="handoff",
        target_worktree_ref="../escape",
    )
    assert ho_bad.status == "denied" and ho_bad.reason == "UNSAFE_HANDOFF_TARGET_REF"
