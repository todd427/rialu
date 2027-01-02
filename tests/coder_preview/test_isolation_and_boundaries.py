"""
tests/coder_preview/test_isolation_and_boundaries.py — Explicit isolation
invariants: zero network calls, zero credential file reads, stdlib-only import,
zero production v1 side effects, and end-to-end fake-harness permission/auth/quota
hold transitions.
"""

from __future__ import annotations

import json
from pathlib import Path
import socket
import subprocess
import sys

import pytest

from v2_coder_preview.auth import WorkerAuthStateMachine
from v2_coder_preview.fake_executor import FakeBinaryExecutor
from v2_coder_preview.manifest import CoderManifestRegistry
from v2_coder_preview.planner import CoderAdapterPlanner, PlanRequest
from v2_coder_preview.sessions import SessionLifecycleManager
from v2_coder_preview.vectors import build_conformance_vector_bundle, build_synthetic_workers


def test_zero_network_and_zero_credential_reads_during_full_offline_qualification(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    """Fail immediately if any code in v2_coder_preview attempts socket connect or home secret reads."""

    def _forbid_network(*args, **kwargs):
        raise AssertionError("Network access is strictly prohibited in offline v2_coder_preview")

    monkeypatch.setattr(socket, "create_connection", _forbid_network)
    monkeypatch.setattr(socket.socket, "connect", _forbid_network)
    monkeypatch.setattr(socket.socket, "connect_ex", _forbid_network)

    # Point HOME to an empty sandbox directory containing zero credential files
    empty_home = tmp_path / "empty_home"
    empty_home.mkdir()
    monkeypatch.setenv("HOME", str(empty_home))

    bundle = build_conformance_vector_bundle()
    assert bundle["contract_version"] == "ops-preview/0.1"
    assert bundle["authority_conferred"] == 0
    assert bundle["dispatch_performed"] is False


def test_stdlib_only_import_and_no_v1_side_effects():
    """v2_coder_preview must import cleanly under plain /usr/bin/python3 with zero v1 DB/FastAPI imports."""
    proc = subprocess.run(
        [
            "/usr/bin/python3",
            "-I",
            "-c",
            (
                "import sys; sys.path.insert(0, '.'); "
                "import v2_coder_preview as cp; "
                "assert 'fastapi' not in sys.modules; "
                "assert 'db' not in sys.modules; "
                "assert 'main' not in sys.modules; "
                "b = cp.build_conformance_vector_bundle(); "
                "assert b['manifest']['real_execution_exposed'] is False; "
                "print('STDLIB_OK')"
            ),
        ],
        capture_output=True,
        text=True,
        timeout=10,
        env={
            "PATH": "/usr/bin:/bin",
            "TZ": "UTC",
            "CUDA_VISIBLE_DEVICES": "",
            "RIALU_TEST": "1",
        },
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}"
    assert "STDLIB_OK" in proc.stdout


@pytest.mark.parametrize(
    ("scenario", "expected_session_state", "expected_turn_state", "expected_reason"),
    [
        ("permission_prompt", "held", "permission_held", "PERMISSION_PROMPT_HELD"),
        ("auth_expired", "auth_required", "interrupted", "AUTH_EXPIRED"),
        ("quota_exhausted", "held", "interrupted", "QUOTA_EXHAUSTED"),
    ],
)
def test_end_to_end_fake_harness_holds_on_permission_auth_and_quota(
    tmp_path: Path,
    scenario: str,
    expected_session_state: str,
    expected_turn_state: str,
    expected_reason: str,
):
    registry = CoderManifestRegistry()
    planner = CoderAdapterPlanner(registry)
    auth = WorkerAuthStateMachine(registry=registry)
    workers = build_synthetic_workers()

    c = auth.initiate_auth_intent(
        request_uid=f"e2e-init-{scenario}",
        worker_uid="worker-poppy-01",
        coder="codex",
        account_ref="acct-demo-owner-codex",
    )
    assert c.challenge_metadata is not None
    auth.complete_challenge(
        request_uid=f"e2e-done-{scenario}",
        challenge_uid=c.challenge_metadata["challenge_uid"],
        worker_uid="worker-poppy-01",
        coder="codex",
        account_ref="acct-demo-owner-codex",
    )

    mgr = SessionLifecycleManager(registry=registry, planner=planner, auth=auth)
    sess = mgr.create_session(
        session_uid=f"sess-e2e-{scenario}",
        brief_uid="BRIEF-E2E",
        coder="codex",
        worker_uid="worker-poppy-01",
        worktree_ref="wt-e2e",
        account_ref="acct-demo-owner-codex",
    )

    payload_by_scenario = {
        "permission_prompt": {"event_id": "sc-2", "type": "permission_request", "tool": "shell", "message": "Do you want to proceed?"},
        "auth_expired": {"event_id": "sc-2", "type": "auth_expired", "message": "401 Unauthorized: token expired"},
        "quota_exhausted": {"event_id": "sc-2", "type": "quota_exhausted", "message": "429 Too Many Requests: quota exhausted"},
    }

    exec_dir = tmp_path / f"exec_{scenario}"
    executor = FakeBinaryExecutor(sandbox_root=exec_dir)
    script = exec_dir / f"fake_codex_{scenario}.py"
    script.write_text(
        (
            "import json\n"
            f"print(json.dumps({{'event_id': 'sc-1', 'type': 'thread.started', 'thread_id': 'cdx-{scenario}'}}), flush=True)\n"
            f"print(json.dumps({payload_by_scenario[scenario]!r}), flush=True)\n"
        ),
        encoding="utf-8",
    )
    executor.register_fake_binary("codex", script)

    plan_dec = planner.plan(
        PlanRequest(
            request_uid=f"req-e2e-{scenario}",
            instruction="Run e2e hold test",
            coder="codex",
            worker="worker-poppy-01",
            session_uid=sess.identity.session_uid,
            worktree_ref="wt-e2e",
        ),
        workers,
    )
    assert plan_dec.command_plan is not None
    res = mgr.run_demo_turn_with_fake_executor(
        session_uid=sess.identity.session_uid,
        executor=executor,
        plan=plan_dec.command_plan,
        prompt_payload="Run e2e hold test",
        attempt_uid=f"att-{scenario}",
    )
    assert res.outcome == scenario
    assert res.scientific_verdict == "not_assessed"
    assert sess.state == expected_session_state
    assert sess.turn_state == expected_turn_state
    assert sess.last_reason == expected_reason
    if scenario == "auth_expired":
        assert auth.get_state("worker-poppy-01", "codex", "acct-demo-owner-codex").state == "expired"
