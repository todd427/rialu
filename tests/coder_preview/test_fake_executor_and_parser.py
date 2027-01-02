"""
tests/coder_preview/test_fake_executor_and_parser.py — Deterministic fake binary
sandbox execution, NDJSON stream parsing, redaction, bounded buffers, timeout,
owned child-process-tree cleanup, single-launch retry guard, and negative
allowlist/network/credential isolation tests.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from v2_coder_preview.fake_executor import (
    FakeBinaryExecutor,
    UnsafeExecutableError,
)
from v2_coder_preview.parser import StreamEventParser
from v2_coder_preview.planner import CoderAdapterPlanner, PlanRequest
from v2_coder_preview.redaction import BoundedBuffer, REDACTED_SENTINEL, Redactor
from v2_coder_preview.vectors import build_synthetic_workers


def _write_fake_script(sandbox_root: Path, filename: str, body: str) -> Path:
    path = sandbox_root / filename
    path.write_text(body, encoding="utf-8")
    path.chmod(0o700)
    return path


def test_fake_executor_runs_all_four_providers_with_synthetic_env_and_stdin_prompt(tmp_path: Path):
    executor = FakeBinaryExecutor(sandbox_root=tmp_path)
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    # Deterministic fake coder script verifying synthetic env & separated stdin prompt
    fake_script_body = """
import json, os, sys
prompt = sys.stdin.read()
args = sys.argv[1:]
# Verify synthetic env isolation (no host secret vars leaked)
forbidden_env = [k for k in os.environ if any(w in k.upper() for w in ("OPENAI", "ANTHROPIC", "TAISCE", "RIALU_DB"))]
if forbidden_env:
    print(json.dumps({"type": "error", "code": "ENV_LEAK", "message": str(forbidden_env)}), flush=True)
    sys.exit(2)
assert os.environ.get("CUDA_VISIBLE_DEVICES") == ""
assert os.environ.get("TZ") == "UTC"
assert os.environ.get("RIALU_TEST") == "1"
assert os.environ.get("NO_PROXY") == "*"

coder_tag = os.environ.get("FAKE_CODER_TAG", "agy")
if coder_tag == "agy":
    print(json.dumps({"event_id": "e1", "type": "session.init", "conversation_id": "fake-agy-001", "model": "demo-agy-1"}), flush=True)
elif coder_tag == "codex":
    print(json.dumps({"event_id": "e1", "type": "thread.started", "thread_id": "fake-codex-001", "model": "demo-codex-1"}), flush=True)
elif coder_tag == "claude":
    print(json.dumps({"event_id": "e1", "type": "system", "subtype": "init", "session_id": "fake-claude-001", "model": "demo-claude-1"}), flush=True)
else:
    print(json.dumps({"event_id": "e1", "type": "session_init", "session_id": "fake-mcode-001", "model": "demo-mcode-1"}), flush=True)

print(json.dumps({"event_id": "e2", "type": "turn.started"}), flush=True)
print(json.dumps({"event_id": "e3", "type": "message_delta", "text": f"argc={len(args)} prompt_len={len(prompt)}"}), flush=True)
print(json.dumps({
    "event_id": "e4",
    "type": "result",
    "message": "Fake turn done",
    "usage": {"input_tokens": 100, "output_tokens": 40, "context_window_used": 140, "context_window_limit": 100000}
}), flush=True)
"""
    cases = [
        ("agy", "worker-poppy-01", "provider_account", "fake-agy-001"),
        ("codex", "worker-poppy-01", "provider_account", "fake-codex-001"),
        ("claude", "worker-iris-01", "vault_reference", "fake-claude-001"),
        ("mcode", "worker-poppy-01", "provider_account", "fake-mcode-001"),
    ]

    for coder, worker_uid, billing_mode, expected_native in cases:
        script = _write_fake_script(tmp_path, f"fake_runner_{coder}.py", fake_script_body)
        executor.register_fake_binary(coder, script)
        prompt_text = f"Synthetic prompt for {coder}; $(echo should_not_exec)"
        dec = planner.plan(
            PlanRequest(
                request_uid=f"req-run-{coder}",
                instruction=prompt_text,
                coder=coder,
                worker=worker_uid,
                permission_profile="read_only_review",
                requested_billing_mode=billing_mode,
                session_uid=f"sess-run-{coder}",
            ),
            workers,
        )
        assert dec.eligible and dec.command_plan is not None
        res = executor.run_plan(
            plan=dec.command_plan,
            prompt_payload=prompt_text,
            attempt_uid=f"att-{coder}-1",
            extra_safe_env={"FAKE_CODER_TAG": coder},
        )
        assert res.outcome == "turn_completed"
        assert res.exit_code == 0
        assert res.native_session_ref == expected_native
        assert res.child_cleanup_verified is True
        assert res.scientific_verdict == "not_assessed"  # Exit 0 != scientific acceptance
        assert res.demo_only is True
        assert res.authority_conferred == 0
        assert res.latest_metrics is not None
        assert res.latest_metrics.input_tokens == 100
        assert res.latest_metrics.output_tokens == 40
        assert res.latest_metrics.total_tokens == 140
        assert any(f"prompt_len={len(prompt_text)}" in e.summary for e in res.events)


def test_negative_no_subprocess_outside_fake_allowlist_or_tampered(tmp_path: Path):
    executor = FakeBinaryExecutor(sandbox_root=tmp_path)
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    dec = planner.plan(
        PlanRequest(request_uid="neg-1", instruction="Hello", coder="agy", worker="worker-poppy-01"),
        workers,
    )
    assert dec.command_plan is not None

    # 1. Unregistered coder cannot launch
    with pytest.raises(UnsafeExecutableError):
        executor.run_plan(plan=dec.command_plan, prompt_payload="Hello", attempt_uid="att-1")

    # 2. Cannot register real vendor binary name inside sandbox
    bad_name = _write_fake_script(tmp_path, "agy", "print('nope')")
    with pytest.raises(UnsafeExecutableError):
        executor.register_fake_binary("agy", bad_name)

    # 3. Cannot register script outside sandbox_root
    with pytest.raises(UnsafeExecutableError):
        executor.register_fake_binary("agy", Path("/bin/echo"))

    # 4. Register valid fake script, then reject override to real binary / shell
    good = _write_fake_script(tmp_path, "fake_agy_allowlisted.py", "print('{}')")
    executor.register_fake_binary("agy", good)
    for forbidden_target in (Path("/bin/sh"), Path("/usr/bin/env"), Path("agy"), Path("codex"), Path("claude"), Path("mcode")):
        with pytest.raises(UnsafeExecutableError):
            executor.run_plan(
                plan=dec.command_plan,
                prompt_payload="Hello",
                attempt_uid=f"att-bad-{forbidden_target.name}",
                override_executable=forbidden_target,
            )

    # 5. Tampering with allowlisted fake script after registration is detected and denied!
    good.write_text("print('tampered')", encoding="utf-8")
    with pytest.raises(UnsafeExecutableError, match="modified after allowlist registration"):
        executor.run_plan(plan=dec.command_plan, prompt_payload="Hello", attempt_uid="att-tampered")

    # 6. Injecting forbidden secret env var into synthetic env is rejected!
    good2 = _write_fake_script(tmp_path, "fake_agy_allowlisted2.py", "print('{}')")
    executor.register_fake_binary("agy", good2)
    with pytest.raises(UnsafeExecutableError, match="Forbidden secret/host env var"):
        executor.run_plan(
            plan=dec.command_plan,
            prompt_payload="Hello",
            attempt_uid="att-env-bad",
            extra_safe_env={"OPENAI_API_KEY": "sk-test-12345678901234"},
        )


def test_untrusted_output_sentinel_redaction_and_bounded_buffers(tmp_path: Path):
    executor = FakeBinaryExecutor(
        sandbox_root=tmp_path,
        max_stdout_bytes=4096,
        max_stdout_lines=20,
        max_stderr_bytes=2048,
        max_stderr_lines=10,
    )
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    sentinel_tok = "SENTINEL_TOK_XYZ_987654"
    sentinel_code = "WXYZ-4321"
    sentinel_url = "https://auth.example.invalid/oauth/callback?code=SYNTH_OAUTH_CODE_777&state=abc"

    script = _write_fake_script(
        tmp_path,
        "fake_adversarial_output.py",
        f"""
import json, sys
print("MALFORMED LINE WITH {sentinel_tok} and Bearer sk-ant-SYNTHETICSECRET12345", flush=True)
print(json.dumps({{
    "event_id": "a1",
    "type": "message_delta",
    "text": "Enter one-time code: {sentinel_code} at {sentinel_url}",
    "api_key": "sk-proj-SYNTHETICKEY999999",
    "device_code": "{sentinel_code}",
    "token": "{sentinel_tok}"
}}), flush=True)
for i in range(40):
    print(json.dumps({{"event_id": f"flood-{{i}}", "type": "message_delta", "text": "X" * 300}}), flush=True)
print("stderr leak: Authorization: Bearer {sentinel_tok} url={sentinel_url}", file=sys.stderr, flush=True)
print(json.dumps({{"event_id": "end", "type": "result", "message": "done"}}), flush=True)
""",
    )
    executor.register_fake_binary("agy", script)
    dec = planner.plan(
        PlanRequest(request_uid="req-adv-out", instruction="test", coder="agy", worker="worker-poppy-01"),
        workers,
    )
    assert dec.command_plan is not None
    redactor = Redactor(extra_sentinels=(sentinel_tok, sentinel_code, sentinel_url))
    res = executor.run_plan(
        plan=dec.command_plan,
        prompt_payload="test",
        attempt_uid="att-adv-1",
        redactor=redactor,
    )
    serialized = json.dumps(res.to_dict())
    assert sentinel_tok not in serialized
    assert sentinel_code not in serialized
    assert "SYNTH_OAUTH_CODE_777" not in serialized
    assert "sk-ant-SYNTHETICSECRET12345" not in serialized
    assert "sk-proj-SYNTHETICKEY999999" not in serialized
    assert REDACTED_SENTINEL in serialized
    assert res.total_redactions >= 5
    # Bounded buffer enforced truncation without crashing
    assert res.stdout_buffer_summary["truncated"] is True
    assert res.stdout_buffer_summary["stored_lines"] <= 20
    assert res.stdout_buffer_summary["dropped_lines"] > 0


def test_timeout_and_owned_child_process_tree_cleanup_only_owned(tmp_path: Path):
    executor = FakeBinaryExecutor(sandbox_root=tmp_path)
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    grandchild_pid_file = tmp_path / "grandchild.pid"
    script = _write_fake_script(
        tmp_path,
        "fake_spawns_child.py",
        f"""
import subprocess, sys, time
from pathlib import Path
# Spawn a grandchild process inside our own process group
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
Path({str(grandchild_pid_file)!r}).write_text(str(child.pid), encoding="utf-8")
print('{{"event_id": "s1", "type": "turn.started"}}', flush=True)
time.sleep(30)
""",
    )
    executor.register_fake_binary("agy", script)

    # Start an unrelated bystander process in its OWN session to prove we NEVER kill unrelated PIDs!
    bystander = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(15)"],
        start_new_session=True,
    )
    try:
        dec = planner.plan(
            PlanRequest(request_uid="req-cancel-tree", instruction="hang", coder="agy", worker="worker-poppy-01"),
            workers,
        )
        assert dec.command_plan is not None

        cancel_ev = threading.Event()

        def _trigger_cancel() -> None:
            deadline = time.monotonic() + 3.0
            while not grandchild_pid_file.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            cancel_ev.set()

        t = threading.Thread(target=_trigger_cancel, daemon=True)
        t.start()

        res = executor.run_plan(
            plan=dec.command_plan,
            prompt_payload="hang",
            attempt_uid="att-cancel-1",
            timeout_seconds=10.0,
            cancel_event=cancel_ev,
        )
        t.join(timeout=2.0)

        assert res.cancelled is True
        assert res.cancel_acknowledged is True
        assert res.outcome == "cancelled"
        assert res.child_cleanup_verified is True

        # Verify grandchild is dead!
        gc_pid = int(grandchild_pid_file.read_text(encoding="utf-8").strip())
        with pytest.raises(ProcessLookupError):
            os.kill(gc_pid, 0)

        # Verify unrelated bystander process is STILL ALIVE!
        assert bystander.poll() is None

        # Also test timeout -> unknown_uncertain + owned cleanup
        dec_to = planner.plan(
            PlanRequest(request_uid="req-cancel-timeout", instruction="hang-timeout", coder="agy", worker="wrk_poppy"),
            workers,
        )
        assert dec_to.command_plan is not None
        res_to = executor.run_plan(
            plan=dec_to.command_plan,
            prompt_payload="hang-timeout",
            attempt_uid="att-timeout-1",
            timeout_seconds=0.35,
        )
        assert res_to.timed_out is True
        assert res_to.outcome == "unknown_uncertain"
        assert res_to.child_cleanup_verified is True
        assert bystander.poll() is None
    finally:
        bystander.terminate()
        try:
            bystander.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            bystander.kill()


def test_retry_restart_does_not_launch_duplicate_fake_process(tmp_path: Path):
    executor = FakeBinaryExecutor(sandbox_root=tmp_path)
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    counter_file = tmp_path / "launch_counter.txt"
    script = _write_fake_script(
        tmp_path,
        "fake_counter.py",
        f"""
import json
from pathlib import Path
p = Path({str(counter_file)!r})
n = int(p.read_text()) + 1 if p.exists() else 1
p.write_text(str(n))
print(json.dumps({{"event_id": "c1", "type": "session.init", "conversation_id": "conv-once"}}), flush=True)
print(json.dumps({{"event_id": "c2", "type": "result", "message": f"run={{n}}"}}), flush=True)
""",
    )
    executor.register_fake_binary("agy", script)
    dec = planner.plan(
        PlanRequest(
            request_uid="req-once",
            instruction="run once",
            coder="agy",
            worker="worker-poppy-01",
            session_uid="sess-once",
        ),
        workers,
    )
    assert dec.command_plan is not None

    r1 = executor.run_plan(plan=dec.command_plan, prompt_payload="run once", attempt_uid="att-fixed-01")
    r2 = executor.run_plan(plan=dec.command_plan, prompt_payload="run once", attempt_uid="att-fixed-01")
    assert r1 == r2
    assert executor.spawn_count == 1
    assert counter_file.read_text().strip() == "1"


def test_parser_provenance_conflict_and_permission_auth_quota_cues():
    parser = StreamEventParser(
        coder="claude",
        session_uid="sess-p1",
        generation=1,
        worker_uid="worker-iris-01",
        worktree_ref="wt-01",
        expected_native_session_ref="claude-sess-A",
    )
    ev1 = parser.feed_stdout_line(json.dumps({"type": "system", "session_id": "claude-sess-B"}))
    assert ev1 is not None and ev1.event_type == "provenance_conflict"

    p2 = StreamEventParser(
        coder="codex",
        session_uid="sess-p2",
        generation=1,
        worker_uid="worker-poppy-01",
        worktree_ref="wt-02",
    )
    ev_perm = p2.feed_stdout_line(json.dumps({"type": "message_delta", "text": "Do you want to proceed?"}))
    assert ev_perm is not None and ev_perm.event_type == "permission_prompt" and ev_perm.requires_user_action
    ev_auth = p2.feed_stderr_line("Error: 401 Unauthorized - authentication expired")
    assert ev_auth is not None and ev_auth.event_type == "auth_expired"
    ev_quota = p2.feed_stderr_line("Error: 429 Too Many Requests: quota exhausted")
    assert ev_quota is not None and ev_quota.event_type == "quota_exhausted"

    # BoundedBuffer rejects non-positive limits
    with pytest.raises(ValueError):
        BoundedBuffer(max_bytes=0)
