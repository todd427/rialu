"""
tests/w12_coder_review/red_findings_coder_review.py — Frozen independent RED
adversarial defect probes for RIALU-CODER-002 against pinned RIALU-CODER-001
(tested commit 67a5174df38af0813c9ac08ddd1f715235b27cde / report tip 6246caf9).

NON-AUTO-COLLECTED by pytest (filename does not start with `test_`).
Run explicitly:
    env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
      pytest tests/w12_coder_review/red_findings_coder_review.py -v

Each probe asserts the REQUIRED hardened security/operational invariant and
currently FAILS (RED) against `v2_coder_preview/` as shipped in CODER-001.
All probes must turn GREEN in the corrective follow-on without weakening assertions.
"""

from __future__ import annotations

import json
from pathlib import Path
import threading
import time

import pytest

from v2_coder_preview.auth import (
    SyntheticTaisceResolver,
    TaisceCredentialRefRecord,
    WorkerAuthStateMachine,
)
from v2_coder_preview.fake_executor import FakeBinaryExecutor
from v2_coder_preview.manifest import CoderManifestRegistry
from v2_coder_preview.parser import StreamEventParser
from v2_coder_preview.planner import CoderAdapterPlanner, PlanRequest
from v2_coder_preview.redaction import BoundedBuffer, REDACTED_SENTINEL, Redactor
from v2_coder_preview.sessions import SessionLifecycleManager
from v2_coder_preview.vectors import build_conformance_vector_bundle, build_synthetic_workers


# ── CODER-REV-01 (High): Permission/Approval Escalation & Flag Hijack via extra_flags ─

@pytest.mark.parametrize(
    ("coder", "worker_uid", "billing", "malicious_flags"),
    [
        ("codex", "worker-poppy-01", "provider_account", ("--sandbox=workspace-write",)),
        ("codex", "worker-poppy-01", "provider_account", ("--ask-for-approval", "never")),
        ("claude", "worker-iris-01", "vault_reference", ("--permission-mode=acceptEdits",)),
        ("agy", "worker-poppy-01", "provider_account", ("--approval-mode=workspace-write",)),
        ("claude", "worker-iris-01", "vault_reference", ("--resume", "victim-sess-999")),
        ("mcode", "worker-poppy-01", "provider_account", ("--cwd", "/etc")),
    ],
)
def test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv(
    coder: str,
    worker_uid: str,
    billing: str,
    malicious_flags: tuple[str, ...],
):
    """[CODER-REV-01 / High] read_only_review MUST reject =value overrides, split-token
    approval lowering, and unallowlisted session/worktree hijack flags in extra_flags."""
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    dec = planner.plan(
        PlanRequest(
            request_uid=f"red-rev01-{coder}",
            instruction="Read-only security audit",
            coder=coder,
            worker=worker_uid,
            permission_profile="read_only_review",
            requested_billing_mode=billing,
            extra_flags=malicious_flags,
        ),
        workers,
    )
    assert dec.eligible is False, (
        f"CODER-REV-01: planner allowed malicious extra_flags={malicious_flags!r} "
        f"on read_only_review -> argv={dec.command_plan.argv if dec.command_plan else None}"
    )
    assert dec.command_plan is None


# ── CODER-REV-02 (High): Control-Plane Event Loss When BoundedBuffer Fills ───

def test_red_coder_rev_02_control_events_not_dropped_when_stdout_buffer_fills():
    """[CODER-REV-02 / High] Filling stdout BoundedBuffer MUST NOT drop subsequent
    security-critical control events (provenance_conflict, auth_expired, permission_prompt)."""
    parser = StreamEventParser(
        coder="agy",
        session_uid="sess-rev02",
        generation=1,
        worker_uid="worker-poppy-01",
        worktree_ref="wt-rev02",
        expected_native_session_ref="conv-expected-001",
        stdout_buffer=BoundedBuffer(max_lines=5, max_bytes=4096),
    )
    for i in range(6):
        parser.feed_stdout_line(
            json.dumps({"event_id": f"flood-{i}", "type": "message_delta", "text": f"line {i}"})
        )

    ev_conflict = parser.feed_stdout_line(
        json.dumps({"event_id": "hijack-1", "type": "session.init", "conversation_id": "conv-HIJACKED"})
    )
    ev_auth = parser.feed_stdout_line(
        json.dumps({"event_id": "auth-1", "type": "auth_expired", "message": "401 Unauthorized"})
    )
    ev_perm = parser.feed_stdout_line(
        json.dumps({"event_id": "perm-1", "type": "permission_request", "message": "Do you want to proceed?"})
    )

    assert ev_conflict is not None and ev_conflict.event_type == "provenance_conflict", (
        "CODER-REV-02: provenance_conflict was silently dropped after stdout buffer filled"
    )
    assert ev_auth is not None and ev_auth.event_type == "auth_expired", (
        "CODER-REV-02: auth_expired was silently dropped after stdout buffer filled"
    )
    assert ev_perm is not None and ev_perm.event_type == "permission_prompt", (
        "CODER-REV-02: permission_prompt was silently dropped after stdout buffer filled"
    )


# ── CODER-REV-03 (Medium): Path Traversal in worktree_ref & Incomplete Idempotency / Generation Binding ─

def test_red_coder_rev_03a_path_traversal_in_worktree_ref_rejected():
    """[CODER-REV-03 / Medium] Path traversal sequences ('..') in worktree_ref must be denied."""
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    dec = planner.plan(
        PlanRequest(
            request_uid="red-rev03-trav",
            instruction="Inspect repo",
            coder="mcode",
            worker="worker-poppy-01",
            worktree_ref="wt/../../../etc",
        ),
        workers,
    )
    assert dec.eligible is False and dec.command_plan is None, (
        f"CODER-REV-03: path traversal worktree_ref accepted into argv={dec.command_plan.argv if dec.command_plan else None}"
    )


def test_red_coder_rev_03b_session_intent_idempotency_includes_worktree_and_account():
    """[CODER-REV-03 / Medium] Reusing request_uid with altered target_worktree_ref or
    target_account_ref MUST return status='conflict' (IDEMPOTENCY_PAYLOAD_CONFLICT)."""
    auth = WorkerAuthStateMachine()
    mgr = SessionLifecycleManager(auth=auth)
    s = mgr.create_session(
        session_uid="sess-rev03-idem",
        brief_uid="B-REV03",
        coder="agy",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-1",
        account_ref="acct-1",
        native_session_ref="conv-1",
    )
    r1 = mgr.submit_session_intent(
        request_uid="req-ho-rev03",
        session_uid="sess-rev03-idem",
        expected_revision=s.revision,
        operation="handoff",
        target_worktree_ref="wt-A",
        target_account_ref="acct-A",
    )
    r2 = mgr.submit_session_intent(
        request_uid="req-ho-rev03",
        session_uid="sess-rev03-idem",
        expected_revision=s.revision,
        operation="handoff",
        target_worktree_ref="wt-B",
        target_account_ref="acct-B",
    )
    assert r2.status == "conflict" and r2.reason == "IDEMPOTENCY_PAYLOAD_CONFLICT", (
        f"CODER-REV-03: altered target_worktree_ref/target_account_ref returned {r2.status}/{r2.reason} instead of conflict"
    )


def test_red_coder_rev_03c_resume_enforces_worktree_and_generation_binding():
    """[CODER-REV-03 / Medium] Resume MUST reject mismatched worktree or stale generation."""
    reg = CoderManifestRegistry()
    planner = CoderAdapterPlanner(reg)
    auth = WorkerAuthStateMachine(registry=reg)
    workers = build_synthetic_workers()
    c = auth.initiate_auth_intent(
        request_uid="init-rev03c", worker_uid="worker-poppy-01", coder="agy", account_ref="acct-demo-owner-agy"
    )
    auth.complete_challenge(
        request_uid="done-rev03c",
        challenge_uid=c.challenge_metadata["challenge_uid"],
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-demo-owner-agy",
    )
    mgr = SessionLifecycleManager(registry=reg, planner=planner, auth=auth)
    s = mgr.create_session(
        session_uid="sess-rev03-wt",
        brief_uid="B-REV03C",
        coder="agy",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-original",
        account_ref="acct-demo-owner-agy",
        generation=3,
        native_session_ref="conv-rev03c",
    )
    resp = mgr.submit_session_intent(
        request_uid="req-res-wrong-wt",
        session_uid="sess-rev03-wt",
        expected_revision=s.revision,
        operation="resume",
        workers=workers,
        target_worktree_ref="wt-DIFFERENT-STALE",
    )
    assert resp.command_plan is None, (
        "CODER-REV-03: resume staged a command_plan despite mismatched target_worktree_ref"
    )


# ── CODER-REV-04 (Medium): Unchecked Pre-Launch Auth/Plan Binding & Restart Lease ─

def test_red_coder_rev_04a_run_demo_turn_must_refuse_unauthenticated_and_mismatched_plan(tmp_path: Path):
    """[CODER-REV-04 / Medium] run_demo_turn_with_fake_executor MUST refuse to launch when
    session is auth_required/held or when CommandPlan identity does not match session."""
    reg = CoderManifestRegistry()
    planner = CoderAdapterPlanner(reg)
    auth = WorkerAuthStateMachine(registry=reg)  # unverified!
    workers = build_synthetic_workers()
    mgr = SessionLifecycleManager(registry=reg, planner=planner, auth=auth)
    s = mgr.create_session(
        session_uid="sess-rev04-unauth",
        brief_uid="B-REV04",
        coder="agy",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-rev04",
        account_ref="acct-demo-owner-agy",
    )
    assert s.state == "auth_required"

    executor = FakeBinaryExecutor(sandbox_root=tmp_path / "exec")
    script = tmp_path / "exec" / "fake_agy.py"
    script.write_text('print(\'{"event_id":"1","type":"result","message":"ran"}\')\n', encoding="utf-8")
    executor.register_fake_binary("agy", script)

    plan_dec = planner.plan(
        PlanRequest(
            request_uid="plan-rev04",
            instruction="Run",
            coder="agy",
            worker="worker-poppy-01",
            session_uid="sess-OTHER-VICTIM",  # mismatched session_uid!
            worktree_ref="wt-OTHER",  # mismatched worktree!
        ),
        workers,
    )
    assert plan_dec.command_plan is not None

    with pytest.raises((RuntimeError, PermissionError, ValueError)):
        mgr.run_demo_turn_with_fake_executor(
            session_uid="sess-rev04-unauth",
            executor=executor,
            plan=plan_dec.command_plan,
            prompt_payload="Run",
            attempt_uid="att-rev04-1",
        )
    assert executor.spawn_count == 0


def test_red_coder_rev_04b_executor_retry_across_restart_and_plan_conflict(tmp_path: Path):
    """[CODER-REV-04 / Medium] Reusing attempt_uid with a DIFFERENT CommandPlan MUST fail,
    and a restarted FakeBinaryExecutor on the same sandbox_root MUST NOT double-launch."""
    sandbox = tmp_path / "sandbox_restart"
    counter = sandbox / "count.txt"
    ex1 = FakeBinaryExecutor(sandbox_root=sandbox)
    script = sandbox / "fake_cnt.py"
    script.write_text(
        f"from pathlib import Path\np = Path({str(counter)!r})\n"
        "n = int(p.read_text()) + 1 if p.exists() else 1\np.write_text(str(n))\n"
        "print('{\"event_id\":\"e1\",\"type\":\"result\",\"message\":\"ok\"}')\n",
        encoding="utf-8",
    )
    ex1.register_fake_binary("agy", script)
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    p1 = planner.plan(
        PlanRequest(request_uid="r1", instruction="Plan A", coder="agy", worker="worker-poppy-01", session_uid="s-rst"),
        workers,
    ).command_plan
    p2 = planner.plan(
        PlanRequest(request_uid="r2", instruction="Plan B DIFFERENT", coder="agy", worker="worker-poppy-01", session_uid="s-rst"),
        workers,
    ).command_plan
    assert p1 is not None and p2 is not None and p1.plan_digest != p2.plan_digest

    ex1.run_plan(plan=p1, prompt_payload="Plan A", attempt_uid="att-shared-01")
    # 1. Same attempt_uid with altered CommandPlan MUST raise conflict error
    with pytest.raises(Exception):
        ex1.run_plan(plan=p2, prompt_payload="Plan B DIFFERENT", attempt_uid="att-shared-01")

    # 2. Simulated restart (new executor instance on same sandbox) MUST NOT spawn a 2nd child
    ex2 = FakeBinaryExecutor(sandbox_root=sandbox)
    ex2.register_fake_binary("agy", script)
    ex2.run_plan(plan=p1, prompt_payload="Plan A", attempt_uid="att-shared-01")
    assert counter.read_text(encoding="utf-8").strip() == "1", (
        "CODER-REV-04: restarted FakeBinaryExecutor launched duplicate child process for same attempt_uid"
    )


# ── CODER-REV-05 (Medium): State Mutation on Denied, Secret in account_ref, Redaction Gaps ─

def test_red_coder_rev_05a_denied_auth_request_must_not_clobber_verified_state():
    """[CODER-REV-05 / Medium] A denied malformed/unknown vault_reference request MUST NOT
    mutate an already verified_demo auth scope (Wave 12 invariant: no state change on denied)."""
    taisce = SyntheticTaisceResolver(available=True)
    taisce.register(
        TaisceCredentialRefRecord(
            taisce_ref="taisce://ref/demo/poppy/agy/good",
            bound_worker_uid="worker-poppy-01",
            bound_coder="agy",
            bound_account_ref="acct-1",
        )
    )
    auth = WorkerAuthStateMachine(taisce=taisce)
    ok = auth.initiate_auth_intent(
        request_uid="ok-1",
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/poppy/agy/good",
    )
    assert ok.status == "recorded_demo"
    rev_before = auth.get_state("worker-poppy-01", "agy", "acct-1").revision

    denied = auth.initiate_auth_intent(
        request_uid="bad-1",
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-1",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/poppy/agy/does-not-exist",
    )
    assert denied.status == "denied"
    after = auth.get_state("worker-poppy-01", "agy", "acct-1")
    assert after.state == "verified_demo" and after.revision == rev_before, (
        f"CODER-REV-05: denied request mutated verified_demo scope to {after.state} (rev {rev_before}->{after.revision})"
    )


def test_red_coder_rev_05b_secret_in_account_ref_and_basic_cookie_url_userinfo_redacted():
    """[CODER-REV-05 / Medium] Secrets in account_ref must never leak into audit logs, and
    Redactor must scrub Authorization: Basic, Cookie/Set-Cookie headers, and URL userinfo."""
    auth = WorkerAuthStateMachine()
    secret_acct = "sk-ant-RAW_SECRET_IN_ACCT_REF_7777"
    resp = auth.initiate_auth_intent(
        request_uid="leak-acct-1",
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref=secret_acct,
        method="provider_account",
    )
    assert resp.status == "denied"
    assert secret_acct not in json.dumps(auth.audit_log), (
        "CODER-REV-05: raw secret in account_ref leaked unredacted into auth.audit_log"
    )

    red = Redactor()
    for secret_str, snippet in (
        ("dXNlcjpzZWNyZXRwYXNz", "Authorization: Basic dXNlcjpzZWNyZXRwYXNz"),
        ("sess_super_secret_cookie_123", "Cookie: session_id=sess_super_secret_cookie_123; Path=/"),
        ("SuperSecretPass99", "https://todd:SuperSecretPass99@git.example.invalid/org/repo.git"),
    ):
        res = red.redact_text(snippet)
        assert secret_str not in res.text and REDACTED_SENTINEL in res.text, (
            f"CODER-REV-05: Redactor failed to scrub {snippet!r} -> {res.text!r}"
        )


# ── CODER-REV-06 (Medium): Wave 11 A2 & ops-preview/0.1 Session Schema Compliance ─

def test_red_coder_rev_06_sessions_projection_conforms_to_wave11_a2_and_capabilities():
    """[CODER-REV-06 / Medium] Conformance bundle sessions projection must separate
    observed `sessions` vs `simulated_sessions` (W11 A2) and include `capabilities`."""
    bundle = build_conformance_vector_bundle()
    assert "simulated_sessions" in bundle and "sessions" in bundle, (
        "CODER-REV-06: CODER-001 conformance bundle lacks W11 A2 sessions/simulated_sessions separation"
    )
    for ses in bundle.get("sessions_projection", []):
        assert "capabilities" in ses, "CODER-REV-06: session record missing contract-required `capabilities` field"


# ── CODER-REV-07 (Medium): Post-Exit-Only Stream Parsing & Reconnect Provider Auth ─

def test_red_coder_rev_07a_live_permission_prompt_detected_without_waiting_for_eof(tmp_path: Path):
    """[CODER-REV-07 / Medium] A live process blocked waiting on a permission_prompt MUST
    be classified as permission_prompt rather than timed_out/unknown_uncertain."""
    exec_dir = tmp_path / "exec_live_perm"
    executor = FakeBinaryExecutor(sandbox_root=exec_dir)
    script = exec_dir / "fake_perm_hang.py"
    script.write_text(
        "import json, time\n"
        "print(json.dumps({'event_id':'p1','type':'session.init','conversation_id':'conv-p1'}), flush=True)\n"
        "print(json.dumps({'event_id':'p2','type':'permission_request','tool':'bash','message':'Do you want to proceed?'}), flush=True)\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )
    executor.register_fake_binary("agy", script)
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    dec = planner.plan(
        PlanRequest(request_uid="rev07-perm", instruction="go", coder="agy", worker="worker-poppy-01"),
        workers,
    )
    assert dec.command_plan is not None
    res = executor.run_plan(
        plan=dec.command_plan,
        prompt_payload="go",
        attempt_uid="att-rev07-perm",
        timeout_seconds=0.5,
    )
    assert res.outcome == "permission_prompt", (
        f"CODER-REV-07: live hanging permission_prompt was misclassified as {res.outcome!r} due to post-exit-only parsing"
    )


def test_red_coder_rev_07b_provider_account_auth_rechecked_after_disconnect_reconnect():
    """[CODER-REV-07 / Medium] After worker disconnect+reconnect, provider_account auth must
    require explicit local status re-verification rather than silently staying verified_demo."""
    auth = WorkerAuthStateMachine()
    init = auth.initiate_auth_intent(
        request_uid="r07-init",
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-1",
        method="provider_account",
    )
    auth.complete_challenge(
        request_uid="r07-done",
        challenge_uid=init.challenge_metadata["challenge_uid"],
        worker_uid="worker-poppy-01",
        coder="agy",
        account_ref="acct-1",
    )
    assert auth.get_state("worker-poppy-01", "agy", "acct-1").state == "verified_demo"
    auth.set_worker_online("worker-poppy-01", False)
    rechecked = auth.on_worker_reconnect("worker-poppy-01")
    rec = [r for r in rechecked if r.coder == "agy"][0]
    assert rec.state in {"unverified", "required"}, (
        f"CODER-REV-07: provider_account remained {rec.state!r} across disconnect/reconnect without local status re-probe"
    )
