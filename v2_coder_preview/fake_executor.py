"""
v2_coder_preview/fake_executor.py — Deterministic, sandbox-only, allowlisted
fake binary executor for offline coder adapter qualification.

CRITICAL SAFETY INVARIANTS:
- Vendor real process invocation is intentionally NOT exposed anywhere.
- Only executes fake scripts explicitly registered in `allowed_fake_binaries`
  located inside the executor's temporary `sandbox_root` with verified SHA-256.
- `shell=False` is hardcoded; `argv` is strictly separated from `prompt_payload`
  (delivered over stdin only).
- Synthetic minimal environment ONLY (zero inherited secrets/credentials/tokens,
  CUDA_VISIBLE_DEVICES="", TZ="UTC", RIALU_TEST="1", proxy disabled).
- Launches fake child in its own process group (`start_new_session=True`) and on
  cancel/timeout kills ONLY the owned fake process group (`os.killpg`), never
  parent or unrelated host processes.
- Single-launch lease guard prevents duplicate spawns on retry/restart with the
  same `(session_uid, attempt_uid)`.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Mapping, Optional

from v2_coder_preview.parser import NormalizedEvent, StreamEventParser, TokenMetrics
from v2_coder_preview.planner import CommandPlan
from v2_coder_preview.redaction import BoundedBuffer, Redactor

REAL_VENDOR_BINARIES: frozenset[str] = frozenset({
    "agy",
    "codex",
    "claude",
    "mcode",
})


class UnsafeExecutableError(PermissionError):
    """Raised when attempting to run any binary outside the fake sandbox allowlist."""


class DuplicateLaunchError(RuntimeError):
    """Raised when retrying an attempt_uid that already launched a fake process."""


@dataclass(frozen=True)
class FakeBinaryRegistration:
    """Allowlisted fake binary inside the temporary test sandbox."""

    coder: str
    script_path: Path
    sha256: str


@dataclass(frozen=True)
class FakeExecutionResult:
    """Deterministic result of running an allowlisted fake coder process."""

    session_uid: str
    attempt_uid: str
    coder: str
    worker_uid: str
    worktree_ref: str
    native_session_ref: Optional[str]
    model: Optional[str]
    outcome: str  # turn_completed | permission_prompt | auth_expired | quota_exhausted | cancelled | timed_out | failed | unknown_uncertain
    exit_code: Optional[int]
    timed_out: bool
    cancelled: bool
    cancel_acknowledged: bool
    owned_pid: Optional[int]
    owned_pgid: Optional[int]
    child_cleanup_verified: bool
    events: tuple[NormalizedEvent, ...]
    latest_metrics: Optional[TokenMetrics]
    stdout_buffer_summary: dict[str, Any]
    stderr_buffer_summary: dict[str, Any]
    total_redactions: int
    scientific_verdict: str = "not_assessed"  # Exit 0 NEVER implies scientific acceptance!
    demo_only: bool = True
    authority_conferred: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_uid": self.session_uid,
            "attempt_uid": self.attempt_uid,
            "coder": self.coder,
            "worker_uid": self.worker_uid,
            "worktree_ref": self.worktree_ref,
            "native_session_ref": self.native_session_ref,
            "model": self.model,
            "outcome": self.outcome,
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "cancelled": self.cancelled,
            "cancel_acknowledged": self.cancel_acknowledged,
            "owned_pid": self.owned_pid,
            "owned_pgid": self.owned_pgid,
            "child_cleanup_verified": self.child_cleanup_verified,
            "event_count": len(self.events),
            "events": [e.to_dict() for e in self.events],
            "latest_metrics": self.latest_metrics.to_dict() if self.latest_metrics else None,
            "stdout_buffer": self.stdout_buffer_summary,
            "stderr_buffer": self.stderr_buffer_summary,
            "total_redactions": self.total_redactions,
            "scientific_verdict": self.scientific_verdict,
            "demo_only": self.demo_only,
            "authority_conferred": 0,
        }


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_within_directory(child: Path, parent: Path) -> bool:
    try:
        child.resolve(strict=True).relative_to(parent.resolve(strict=True))
        return True
    except (ValueError, FileNotFoundError):
        return False


def _pgid_alive(pgid: int) -> bool:
    """Return True if any process in owned process group `pgid` is still alive."""
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class FakeBinaryExecutor:
    """
    Allowlisted fake binary runner confined strictly to a disposable test sandbox.
    Real vendor binaries CANNOT be invoked by this class.
    """

    def __init__(
        self,
        *,
        sandbox_root: Path,
        python_executable: Optional[str] = None,
        max_stdout_bytes: int = 65536,
        max_stdout_lines: int = 500,
        max_stderr_bytes: int = 32768,
        max_stderr_lines: int = 250,
    ) -> None:
        self._sandbox_root = Path(sandbox_root).resolve()
        self._sandbox_root.mkdir(parents=True, exist_ok=True)
        self._home_dir = self._sandbox_root / "fake_home"
        self._home_dir.mkdir(parents=True, exist_ok=True)
        self._work_dir = self._sandbox_root / "fake_worktree"
        self._work_dir.mkdir(parents=True, exist_ok=True)
        self._python_exe = python_executable or sys.executable
        self._max_stdout_bytes = max_stdout_bytes
        self._max_stdout_lines = max_stdout_lines
        self._max_stderr_bytes = max_stderr_bytes
        self._max_stderr_lines = max_stderr_lines

        self._allowlist: dict[str, FakeBinaryRegistration] = {}
        self._lock = threading.Lock()
        self._launched_attempts: dict[tuple[str, str], FakeExecutionResult] = {}
        self._active_attempts: set[tuple[str, str]] = set()
        self._spawn_count: int = 0

    @property
    def sandbox_root(self) -> Path:
        return self._sandbox_root

    @property
    def spawn_count(self) -> int:
        with self._lock:
            return self._spawn_count

    def register_fake_binary(self, coder: str, script_path: Path) -> FakeBinaryRegistration:
        """Register a fake script located strictly inside sandbox_root."""
        resolved = Path(script_path).resolve()
        if not _is_within_directory(resolved, self._sandbox_root):
            raise UnsafeExecutableError(
                f"Fake binary {resolved} must reside inside sandbox_root {self._sandbox_root}"
            )
        if resolved.name in REAL_VENDOR_BINARIES:
            raise UnsafeExecutableError(
                f"Fake binary filename {resolved.name!r} must not masquerade as real vendor binary"
            )
        if not resolved.is_file():
            raise UnsafeExecutableError(f"Fake binary not found: {resolved}")

        reg = FakeBinaryRegistration(
            coder=coder,
            script_path=resolved,
            sha256=_file_sha256(resolved),
        )
        with self._lock:
            self._allowlist[coder] = reg
        return reg

    def verify_allowlisted(self, coder: str, override_executable: Optional[Path] = None) -> FakeBinaryRegistration:
        """Verify executable is registered inside sandbox and unmodified since registration."""
        if override_executable is not None:
            cand = Path(override_executable)
            if cand.name in REAL_VENDOR_BINARIES or not _is_within_directory(cand, self._sandbox_root):
                raise UnsafeExecutableError(
                    f"Subprocess outside fake allowlist/sandbox denied: {cand}"
                )
        with self._lock:
            reg = self._allowlist.get(coder)
        if reg is None:
            raise UnsafeExecutableError(f"No allowlisted fake binary registered for coder {coder!r}")
        if override_executable is not None and Path(override_executable).resolve() != reg.script_path:
            raise UnsafeExecutableError(
                f"Executable {override_executable} does not match registered allowlist target"
            )
        if not _is_within_directory(reg.script_path, self._sandbox_root):
            raise UnsafeExecutableError("Registered fake binary escaped sandbox_root")
        current_sha = _file_sha256(reg.script_path)
        if current_sha != reg.sha256:
            raise UnsafeExecutableError("Registered fake binary modified after allowlist registration")
        return reg

    def _build_synthetic_env(self, extra_safe_env: Optional[Mapping[str, str]] = None) -> dict[str, str]:
        """Build isolated synthetic environment — NEVER inherits host secrets or proxy/DB vars."""
        env: dict[str, str] = {
            "HOME": str(self._home_dir),
            "TMPDIR": str(self._sandbox_root),
            "PATH": str(self._sandbox_root),  # No /usr/bin vendor CLI discovery
            "TZ": "UTC",
            "LC_ALL": "C.UTF-8",
            "CUDA_VISIBLE_DEVICES": "",
            "RIALU_TEST": "1",
            "RIALU_FAKE_SANDBOX": "1",
            "NO_PROXY": "*",
            "HTTP_PROXY": "",
            "HTTPS_PROXY": "",
            "ALL_PROXY": "",
        }
        if extra_safe_env:
            for k, v in extra_safe_env.items():
                up = k.upper()
                if any(
                    bad in up
                    for bad in (
                        "KEY",
                        "SECRET",
                        "TOKEN",
                        "PASSWORD",
                        "COOKIE",
                        "TAISCE",
                        "RIALU_DB",
                        "RIALU_DEMO_DB",
                        "RIALU_WORKSPACE_DB",
                        "OPENAI",
                        "ANTHROPIC",
                        "MINIMAX",
                        "GOOGLE",
                    )
                ):
                    raise UnsafeExecutableError(f"Forbidden secret/host env var in synthetic sandbox: {k!r}")
                env[k] = str(v)
        return env

    def _cleanup_owned_process_group(self, pgid: int, proc: subprocess.Popen[str]) -> bool:
        """Terminate ONLY the owned fake process group (never parent or unrelated PIDs)."""
        my_pgid = os.getpgrp()
        if pgid == my_pgid or pgid <= 1:
            raise UnsafeExecutableError("Refusing to signal own or system process group")

        try:
            os.killpg(pgid, signal.SIGTERM)
        except ProcessLookupError:
            pass

        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            if proc.poll() is not None and not _pgid_alive(pgid):
                return True
            time.sleep(0.02)

        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass

        try:
            proc.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            pass

        deadline2 = time.monotonic() + 1.0
        while time.monotonic() < deadline2:
            if not _pgid_alive(pgid):
                return True
            time.sleep(0.02)

        return not _pgid_alive(pgid)

    def run_plan(
        self,
        *,
        plan: CommandPlan,
        prompt_payload: str,
        attempt_uid: str,
        timeout_seconds: float = 10.0,
        redactor: Optional[Redactor] = None,
        cancel_event: Optional[threading.Event] = None,
        override_executable: Optional[Path] = None,
        extra_safe_env: Optional[Mapping[str, str]] = None,
        observed_at_utc: str = "2027-01-01T12:00:00Z",
    ) -> FakeExecutionResult:
        """Execute a CommandPlan against the allowlisted fake script only."""
        if plan.real_execution_permitted:
            raise UnsafeExecutableError("CommandPlan attempted to permit real execution")
        if plan.shell_interpolation_allowed:
            raise UnsafeExecutableError("CommandPlan attempted shell interpolation")

        reg = self.verify_allowlisted(plan.coder, override_executable=override_executable)

        session_uid = plan.session_uid or f"sess-{plan.plan_uid}"
        attempt_key = (session_uid, attempt_uid)

        # Single-launch deduplication guard (retry/restart never launches duplicate child!)
        with self._lock:
            if attempt_key in self._launched_attempts:
                return self._launched_attempts[attempt_key]
            if attempt_key in self._active_attempts:
                raise DuplicateLaunchError(
                    f"Attempt {attempt_uid!r} for session {session_uid!r} is already running"
                )
            self._active_attempts.add(attempt_key)

        env = self._build_synthetic_env(extra_safe_env)
        # Logical plan argv[1:] passed as pure data args to our allowlisted fake Python script
        fake_argv = [self._python_exe, "-I", str(reg.script_path), *plan.argv[1:]]

        parser = StreamEventParser(
            coder=plan.coder,
            session_uid=session_uid,
            generation=plan.session_generation,
            worker_uid=plan.worker_uid,
            worktree_ref=plan.worktree_ref,
            expected_native_session_ref=plan.native_session_ref,
            initial_model=plan.model,
            redactor=redactor if redactor is not None else Redactor(),
            stdout_buffer=BoundedBuffer(
                max_bytes=self._max_stdout_bytes,
                max_lines=self._max_stdout_lines,
            ),
            stderr_buffer=BoundedBuffer(
                max_bytes=self._max_stderr_bytes,
                max_lines=self._max_stderr_lines,
            ),
        )

        proc: Optional[subprocess.Popen[str]] = None
        owned_pid: Optional[int] = None
        owned_pgid: Optional[int] = None
        timed_out = False
        cancelled = False
        cancel_acknowledged = False
        cleanup_ok = True

        try:
            with self._lock:
                self._spawn_count += 1

            proc = subprocess.Popen(
                fake_argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(self._work_dir),
                env=env,
                shell=False,  # HARDCODED: never shell interpolation!
                text=True,
                encoding="utf-8",
                errors="replace",
                start_new_session=True,  # Dedicated owned process group
            )
            owned_pid = proc.pid
            owned_pgid = os.getpgid(proc.pid)

            # Deliver prompt strictly via stdin (separated from argv) then close stdin
            assert proc.stdin is not None
            try:
                proc.stdin.write(prompt_payload)
                proc.stdin.flush()
            except BrokenPipeError:
                pass
            finally:
                try:
                    proc.stdin.close()
                except OSError:
                    pass

            stdout_lines: list[str] = []
            stderr_lines: list[str] = []

            def _drain(stream: Any, target: list[str]) -> None:
                if stream is None:
                    return
                try:
                    for line in stream:
                        target.append(line)
                except ValueError:
                    pass

            t_out = threading.Thread(target=_drain, args=(proc.stdout, stdout_lines), daemon=True)
            t_err = threading.Thread(target=_drain, args=(proc.stderr, stderr_lines), daemon=True)
            t_out.start()
            t_err.start()

            deadline = time.monotonic() + timeout_seconds
            while proc.poll() is None:
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)
                    cancel_acknowledged = cleanup_ok
                    break
                if time.monotonic() >= deadline:
                    timed_out = True
                    cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)
                    break
                time.sleep(0.01)

            t_out.join(timeout=2.0)
            t_err.join(timeout=2.0)

            # Ensure any lingering background sub-children in owned_pgid are cleaned up
            if owned_pgid is not None and _pgid_alive(owned_pgid):
                cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)

            for ln in stdout_lines:
                parser.feed_stdout_line(ln, observed_at_utc=observed_at_utc)
            for ln in stderr_lines:
                parser.feed_stderr_line(ln, observed_at_utc=observed_at_utc)

            exit_code = proc.returncode
            event_types = [e.event_type for e in parser.events]

            if cancelled:
                outcome = "cancelled" if cancel_acknowledged else "unknown_uncertain"
            elif timed_out:
                outcome = "unknown_uncertain"
            elif "provenance_conflict" in event_types:
                outcome = "failed"
            elif "auth_expired" in event_types:
                outcome = "auth_expired"
            elif "quota_exhausted" in event_types:
                outcome = "quota_exhausted"
            elif "permission_prompt" in event_types:
                outcome = "permission_prompt"
            elif "provider_error" in event_types:
                outcome = "failed"
            elif exit_code == 0 and "turn_completed" in event_types:
                outcome = "turn_completed"
            elif exit_code == 0:
                outcome = "unknown_uncertain"
            else:
                outcome = "failed"

            result = FakeExecutionResult(
                session_uid=session_uid,
                attempt_uid=attempt_uid,
                coder=plan.coder,
                worker_uid=plan.worker_uid,
                worktree_ref=plan.worktree_ref,
                native_session_ref=parser.native_session_ref,
                model=parser.model,
                outcome=outcome,
                exit_code=exit_code,
                timed_out=timed_out,
                cancelled=cancelled,
                cancel_acknowledged=cancel_acknowledged,
                owned_pid=owned_pid,
                owned_pgid=owned_pgid,
                child_cleanup_verified=cleanup_ok and (owned_pgid is None or not _pgid_alive(owned_pgid)),
                events=tuple(parser.events),
                latest_metrics=parser.latest_metrics,
                stdout_buffer_summary=parser.stdout_buffer.summary(),
                stderr_buffer_summary=parser.stderr_buffer.summary(),
                total_redactions=parser.total_redactions,
                scientific_verdict="not_assessed",
                demo_only=True,
                authority_conferred=0,
            )

            with self._lock:
                self._launched_attempts[attempt_key] = result
            return result
        finally:
            with self._lock:
                self._active_attempts.discard(attempt_key)
