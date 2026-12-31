"""RIALU-W9-INTEGRATION-001 G1: Launch reliability, EADDRINUSE handling, runpy
warning elimination, loopback 5-view HTTP walkthrough, SIGINT/SIGTERM cleanup,
and unsafe path/env/host rejection tests."""

from __future__ import annotations

import errno
import glob
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

import v2_workspace
import v2_workspace.app as ws_app
import v2_workspace.fixtures as ws_fixtures
from v2_ideas import RESTRICTED_CANARY_TOKEN

REPO_ROOT = Path(__file__).resolve().parents[2]


def _clean_subproc_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    for k in ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_002_DB", "RIALU_WORKSPACE_DB"):
        env.pop(k, None)
    env["CUDA_VISIBLE_DEVICES"] = ""
    env["TZ"] = "UTC"
    env["RIALU_TEST"] = "1"
    if extra:
        env.update(extra)
    return env


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _bind_disposable_loopback_socket() -> tuple[socket.socket, int]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    return sock, int(sock.getsockname()[1])


def _reserve_and_release_free_loopback_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = int(sock.getsockname()[1])
    sock.close()
    return port


def _wait_for_startup_banner(proc: subprocess.Popen[str], timeout: float = 15.0) -> tuple[str, Path]:
    """Read subprocess stdout until both bound URL and disposable DB path are printed."""
    deadline = time.monotonic() + timeout
    lines: list[str] = []
    bound_url: str | None = None
    db_path: Path | None = None

    assert proc.stdout is not None
    while time.monotonic() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                stderr_out = proc.stderr.read() if proc.stderr else ""
                raise AssertionError(
                    f"Workspace subprocess exited early (rc={proc.returncode}). "
                    f"stdout={''.join(lines)!r} stderr={stderr_out!r}"
                )
            time.sleep(0.05)
            continue
        lines.append(line)
        m_url = re.search(r"http://(127\.0\.0\.1|localhost):(\d+)/", line)
        if m_url:
            bound_url = m_url.group(0).rstrip("/")
        if line.startswith("Disposable SQLite DB:"):
            db_path = Path(line.split(":", 1)[1].strip())
        if bound_url and db_path:
            return bound_url, db_path

    raise AssertionError(f"Timed out waiting for workspace banner. Lines read: {lines!r}")


def test_lazy_package_import_eliminates_runpy_warning_and_preserves_public_api() -> None:
    """`python -m v2_workspace.app` emits zero runpy RuntimeWarning while preserving all public exports."""
    # 1. Subprocess with -W error::RuntimeWarning guarantees zero premature runpy warning
    proc = subprocess.run(
        [sys.executable, "-W", "error::RuntimeWarning", "-m", "v2_workspace.app", "--help"],
        cwd=str(REPO_ROOT),
        env=_clean_subproc_env(),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr!r}"
    assert "RuntimeWarning" not in proc.stderr
    assert "runpy" not in proc.stderr
    assert "--port" in proc.stdout

    # 2. Fresh interpreter importing `v2_workspace` does NOT eagerly load `v2_workspace.app`
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, v2_workspace; "
            "assert 'v2_workspace.app' not in sys.modules; "
            "assert 'WorkspaceBackend' in dir(v2_workspace); "
            "from v2_workspace import WorkspaceBackend, create_workspace_server, WorkspacePortInUseError; "
            "assert 'v2_workspace.app' in sys.modules",
        ],
        cwd=str(REPO_ROOT),
        env=_clean_subproc_env(),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert probe.returncode == 0, f"stderr={probe.stderr!r}"

    # 3. All public exports resolve identically to their defining modules
    expected_app_exports = (
        "ALLOWED_LOOPBACK_HOSTS",
        "PALETTE_TOKENS",
        "WORKSPACE_PALETTES",
        "WorkspaceBackend",
        "WorkspacePortInUseError",
        "create_workspace_server",
        "init_disposable_workspace_db",
    )
    for name in expected_app_exports:
        assert getattr(v2_workspace, name) is getattr(ws_app, name)
    assert v2_workspace.seed_unified_workspace_fixture is ws_fixtures.seed_unified_workspace_fixture

    with pytest.raises(AttributeError):
        _ = v2_workspace.nonexistent_export_symbol  # type: ignore[attr-defined]


def test_occupied_port_programmatic_raises_clear_error_without_leaking_db_or_tempdir(
    tmp_path: Path,
) -> None:
    """Occupied port raises WorkspacePortInUseError (OSError subclass) and cleans up both default and explicit DBs."""
    holder, busy_port = _bind_disposable_loopback_socket()
    try:
        # Default private temp dir mode: no leaked rialu-workspace-* directory
        before_dirs = set(glob.glob(os.path.join(tempfile.gettempdir(), "rialu-workspace-*")))
        with pytest.raises(ws_app.WorkspacePortInUseError) as exc_default:
            ws_app.create_workspace_server(None, host="127.0.0.1", port=busy_port, seed=True)
        after_dirs = set(glob.glob(os.path.join(tempfile.gettempdir(), "rialu-workspace-*")))
        assert after_dirs - before_dirs == set()
        assert exc_default.value.errno == errno.EADDRINUSE
        assert str(busy_port) in exc_default.value.user_message
        assert "127.0.0.1" in exc_default.value.user_message

        # Explicit disposable DB path mode: no leaked DB or WAL/SHM sidecar files
        explicit_db = tmp_path / "explicit_occupied_test.db"
        with pytest.raises(ws_app.WorkspacePortInUseError) as exc_explicit:
            ws_app.create_workspace_server(explicit_db, host="127.0.0.1", port=busy_port, seed=True)
        assert exc_explicit.value.errno == errno.EADDRINUSE
        assert str(busy_port) in str(exc_explicit.value)
        for suffix in ("", "-wal", "-shm", "-journal"):
            assert not Path(f"{explicit_db}{suffix}").exists()

        # Holder socket remains completely undisturbed and still listening on busy_port
        assert holder.getsockname() == ("127.0.0.1", busy_port)
    finally:
        holder.close()


def test_occupied_port_cli_subprocess_clear_message_no_traceback_no_leak_holder_untouched(
    tmp_path: Path,
) -> None:
    """CLI exits nonzero cleanly without traceback, warning, leaked DB/tempdir, or disturbing the holder."""
    holder, busy_port = _bind_disposable_loopback_socket()
    try:
        before_dirs = set(glob.glob(os.path.join(tempfile.gettempdir(), "rialu-workspace-*")))
        proc = subprocess.run(
            [
                sys.executable,
                "-W",
                "error::RuntimeWarning",
                "-m",
                "v2_workspace.app",
                "--host",
                "127.0.0.1",
                "--port",
                str(busy_port),
            ],
            cwd=str(REPO_ROOT),
            env=_clean_subproc_env(),
            capture_output=True,
            text=True,
            timeout=15,
        )
        after_dirs = set(glob.glob(os.path.join(tempfile.gettempdir(), "rialu-workspace-*")))

        assert proc.returncode == 1
        assert proc.stdout == ""
        assert "Traceback" not in proc.stderr
        assert "RuntimeWarning" not in proc.stderr
        assert "ERROR:" in proc.stderr
        assert str(busy_port) in proc.stderr
        assert "EADDRINUSE" in proc.stderr
        assert "--port" in proc.stderr
        assert after_dirs - before_dirs == set()

        # Explicit --db-path on occupied port also leaks nothing
        explicit_db = tmp_path / "cli_occupied_explicit.db"
        proc2 = subprocess.run(
            [
                sys.executable,
                "-W",
                "error::RuntimeWarning",
                "-m",
                "v2_workspace.app",
                "--host",
                "127.0.0.1",
                "--port",
                str(busy_port),
                "--db-path",
                str(explicit_db),
            ],
            cwd=str(REPO_ROOT),
            env=_clean_subproc_env(),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc2.returncode == 1
        assert "Traceback" not in proc2.stderr
        assert str(busy_port) in proc2.stderr
        for suffix in ("", "-wal", "-shm", "-journal"):
            assert not Path(f"{explicit_db}{suffix}").exists()

        # Holder socket is still alive and accepting connections
        probe_client = socket.create_connection(("127.0.0.1", busy_port), timeout=2.0)
        accepted, _ = holder.accept()
        accepted.close()
        probe_client.close()
    finally:
        holder.close()


@pytest.mark.parametrize("port_mode", ["explicit_alt", "ephemeral_zero"])
def test_fresh_alternate_port_and_ephemeral_port_zero_loopback_five_views_and_sigint_cleanup(
    port_mode: str,
) -> None:
    """Real subprocess startup on fresh alternate port or --port 0 serves all 5 views and cleans up on SIGINT."""
    requested_port = 0 if port_mode == "ephemeral_zero" else _reserve_and_release_free_loopback_port()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-W",
            "error::RuntimeWarning",
            "-m",
            "v2_workspace.app",
            "--host",
            "127.0.0.1",
            "--port",
            str(requested_port),
        ],
        cwd=str(REPO_ROOT),
        env=_clean_subproc_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    db_path: Path | None = None
    try:
        base_url, db_path = _wait_for_startup_banner(proc)
        actual_port = int(base_url.rsplit(":", 1)[1])
        if port_mode == "explicit_alt":
            assert actual_port == requested_port
        else:
            assert actual_port > 0
        assert db_path.exists()
        assert db_path.parent.name.startswith("rialu-workspace-")

        # Exercise HTML shell + all 5 workspace API views over real loopback HTTP
        with urlopen(f"{base_url}/", timeout=5) as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "palette-select" in html
            assert "tab-overview" in html
            assert "tab-ideas" in html
            assert "tab-research" in html
            assert "tab-operations" in html
            assert "tab-machines" in html

        with urlopen(f"{base_url}/api/workspace/overview?scope=owner", timeout=5) as resp:
            ov = json.loads(resp.read().decode("utf-8"))
            assert ov["synthetic_only"] is True
            assert ov["proposal_only"] is True
            assert ov["summary_counts"]["observed_machines"] == 3

        with urlopen(f"{base_url}/api/workspace/ideas?scope=assistant&q={RESTRICTED_CANARY_TOKEN}", timeout=5) as resp:
            ideas_asst = json.loads(resp.read().decode("utf-8"))
            assert ideas_asst["search_result"]["total_count"] == 0
            assert ideas_asst["search_result"]["items"] == []
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(ideas_asst["ideas"])
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(ideas_asst["deferred_items"])

        with urlopen(f"{base_url}/api/workspace/research?scope=owner", timeout=5) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            assert res["selected_investigation_uid"]
            assert res["proposal_only"] is True

        with urlopen(f"{base_url}/api/workspace/operations?scope=owner", timeout=5) as resp:
            ops = json.loads(resp.read().decode("utf-8"))
            assert ops["reconstructed_from_db"] is True
            assert ops["p04a"]["counts"]["open"] == 2
            assert all(j["authority_conferred"] == 0 for j in ops["held_job_proposals"])

        with urlopen(f"{base_url}/api/workspace/machines?scope=owner", timeout=5) as resp:
            mach = json.loads(resp.read().decode("utf-8"))
            assert mach["placement_decision_made"] is False
            assert len(mach["machines"]) == 3

        # Direct control remains strictly forbidden (403)
        req_ctrl = Request(
            f"{base_url}/api/workspace/control/stop?scope=owner",
            data=json.dumps({"target": "synth-host-alpha"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(HTTPError) as exc_ctrl:
            urlopen(req_ctrl, timeout=5)
        assert exc_ctrl.value.code == 403

        # Ctrl+C (SIGINT) triggers clean exit and complete disposable temp dir cleanup
        proc.send_signal(signal.SIGINT)
        _, stderr_out = proc.communicate(timeout=10)
        assert proc.returncode == 0, f"stderr={stderr_out!r}"
        assert "Traceback" not in stderr_out
        assert "RuntimeWarning" not in stderr_out
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    assert db_path is not None
    assert not db_path.exists()
    assert not db_path.parent.exists()


def test_sigterm_clean_shutdown_removes_disposable_tempdir_and_db() -> None:
    """Normal SIGTERM shutdown exits cleanly (rc=0) with zero traceback and removes disposable DB/tempdir."""
    proc = subprocess.Popen(
        [
            sys.executable,
            "-W",
            "error::RuntimeWarning",
            "-m",
            "v2_workspace.app",
            "--host",
            "127.0.0.1",
            "--port",
            "0",
        ],
        cwd=str(REPO_ROOT),
        env=_clean_subproc_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    db_path: Path | None = None
    try:
        base_url, db_path = _wait_for_startup_banner(proc)
        with urlopen(f"{base_url}/api/workspace/overview?scope=owner", timeout=5) as resp:
            assert resp.status == 200
        proc.send_signal(signal.SIGTERM)
        _, stderr_out = proc.communicate(timeout=10)
        assert proc.returncode == 0, f"stderr={stderr_out!r}"
        assert "Traceback" not in stderr_out
        assert "RuntimeWarning" not in stderr_out
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    assert db_path is not None
    assert not db_path.exists()
    assert not db_path.parent.exists()


def test_cli_rejects_non_loopback_invalid_ports_unsafe_paths_and_env_overrides_without_touching_canary(
    tmp_path: Path,
) -> None:
    """All unsafe launch options exit nonzero without tracebacks, leaks, or touching any canary DB."""
    canary = tmp_path / "real_canary_untouched.db"
    canary.write_bytes(b"RIALU-W9-CANARY-BYTES-DO-NOT-TOUCH")
    canary_hash = _sha256(canary)

    symlink_target = tmp_path / "symlink_to_canary.db"
    symlink_target.symlink_to(canary)

    before_dirs = set(glob.glob(os.path.join(tempfile.gettempdir(), "rialu-workspace-*")))

    bad_invocations: list[tuple[list[str], dict[str, str] | None]] = [
        (["--host", "0.0.0.0", "--port", "0"], None),
        (["--host", "127.0.0.1", "--port", "-1"], None),
        (["--host", "127.0.0.1", "--port", "70000"], None),
        (["--host", "127.0.0.1", "--port", "0", "--db-path", str(canary)], None),
        (["--host", "127.0.0.1", "--port", "0", "--db-path", str(symlink_target)], None),
        (["--host", "127.0.0.1", "--port", "0", "--db-path", str(tmp_path / ".." / "escape.db")], None),
        (["--host", "127.0.0.1", "--port", "0", "--db-path", str(tmp_path / "rialu.db")], None),
        (["--host", "127.0.0.1", "--port", "0", "--db-path", str(REPO_ROOT / "forbidden_in_repo.db")], None),
        (["--host", "127.0.0.1", "--port", "0"], {"RIALU_DB": str(canary)}),
        (["--host", "127.0.0.1", "--port", "0"], {"RIALU_DEMO_DB": str(canary)}),
        (["--host", "127.0.0.1", "--port", "0"], {"RIALU_002_DB": str(canary)}),
        (["--host", "127.0.0.1", "--port", "0"], {"RIALU_WORKSPACE_DB": str(canary)}),
    ]

    for extra_args, env_override in bad_invocations:
        proc = subprocess.run(
            [sys.executable, "-W", "error::RuntimeWarning", "-m", "v2_workspace.app", *extra_args],
            cwd=str(REPO_ROOT),
            env=_clean_subproc_env(env_override),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode != 0, f"Expected nonzero for args={extra_args} env={env_override}"
        assert "Traceback" not in proc.stderr, f"Unexpected traceback: {proc.stderr!r}"
        assert "RuntimeWarning" not in proc.stderr, f"Unexpected warning: {proc.stderr!r}"
        assert "ERROR:" in proc.stderr
        assert _sha256(canary) == canary_hash

    after_dirs = set(glob.glob(os.path.join(tempfile.gettempdir(), "rialu-workspace-*")))
    assert after_dirs - before_dirs == set()
    assert not (REPO_ROOT / "forbidden_in_repo.db").exists()
