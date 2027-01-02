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
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Mapping, Optional

from v2_coder_preview.parser import NormalizedEvent, StreamEventParser, TokenMetrics
from v2_coder_preview.planner import CommandPlan, _validate_opaque_id
from v2_coder_preview.redaction import BoundedBuffer, Redactor

REAL_VENDOR_BINARIES: frozenset[str] = frozenset({
    "agy",
    "codex",
    "claude",
    "mcode",
})

_LIVE_STOP_EVENT_TYPES: frozenset[str] = frozenset({
    "permission_prompt",
    "auth_expired",
    "quota_exhausted",
    "provenance_conflict",
})


class UnsafeExecutableError(PermissionError):
    """Raised when attempting to run any binary outside the fake sandbox allowlist."""


class DuplicateLaunchError(RuntimeError):
    """Raised when retrying an attempt_uid that already launched a fake process."""


class AttemptConflictError(DuplicateLaunchError):
    """Raised when reusing an attempt_uid with an altered CommandPlan or prompt payload."""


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

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FakeExecutionResult":
        events: list[NormalizedEvent] = []
        for ev in data.get("events", []):
            prov = ev.get("provenance") or {}
            tm_raw = ev.get("token_metrics")
            tm = TokenMetrics(**tm_raw) if isinstance(tm_raw, Mapping) else None
            events.append(
                NormalizedEvent(
                    event_uid=str(ev["event_uid"]),
                    source_event_id=str(ev["source_event_id"]),
                    sequence=int(ev["sequence"]),
                    event_type=str(ev["event_type"]),
                    observed_at_utc=str(ev["observed_at_utc"]),
                    coder=str(prov["coder"]),
                    model=prov.get("model"),
                    session_uid=str(prov["session_uid"]),
                    native_session_ref=prov.get("native_session_ref"),
                    generation=int(prov["generation"]),
                    worker_uid=str(prov["worker_uid"]),
                    worktree_ref=str(prov["worktree_ref"]),
                    summary=str(ev["summary"]),
                    token_metrics=tm,
                    requires_user_action=bool(ev.get("requires_user_action", False)),
                    error_code=ev.get("error_code"),
                    redaction_count=int(ev.get("redaction_count", 0)),
                    redacted_categories=tuple(ev.get("redacted_categories") or ()),
                    metadata=dict(ev.get("metadata") or {}),
                )
            )
        lm_raw = data.get("latest_metrics")
        lm = TokenMetrics(**lm_raw) if isinstance(lm_raw, Mapping) else None
        return cls(
            session_uid=str(data["session_uid"]),
            attempt_uid=str(data["attempt_uid"]),
            coder=str(data["coder"]),
            worker_uid=str(data["worker_uid"]),
            worktree_ref=str(data["worktree_ref"]),
            native_session_ref=data.get("native_session_ref"),
            model=data.get("model"),
            outcome=str(data["outcome"]),
            exit_code=data.get("exit_code"),
            timed_out=bool(data.get("timed_out", False)),
            cancelled=bool(data.get("cancelled", False)),
            cancel_acknowledged=bool(data.get("cancel_acknowledged", False)),
            owned_pid=data.get("owned_pid"),
            owned_pgid=data.get("owned_pgid"),
            child_cleanup_verified=bool(data.get("child_cleanup_verified", False)),
            events=tuple(events),
            latest_metrics=lm,
            stdout_buffer_summary=dict(data.get("stdout_buffer") or {}),
            stderr_buffer_summary=dict(data.get("stderr_buffer") or {}),
            total_redactions=int(data.get("total_redactions", 0)),
            scientific_verdict=str(data.get("scientific_verdict", "not_assessed")),
            demo_only=bool(data.get("demo_only", True)),
            authority_conferred=0,
        )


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
        self._launched_attempts: dict[tuple[str, str], tuple[str, FakeExecutionResult]] = {}
        self._active_attempts: set[tuple[str, str]] = set()
        self._spawn_count: int = 0
        self._lease_db_path = self._sandbox_root / ".attempt_leases.sqlite3"
        self._init_lease_db()

    def _connect_lease_db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._lease_db_path), timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_lease_db(self) -> None:
        conn = self._connect_lease_db()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS attempt_leases (
                    session_uid TEXT NOT NULL,
                    attempt_uid TEXT NOT NULL,
                    plan_digest TEXT NOT NULL,
                    prompt_sha256 TEXT NOT NULL,
                    coder TEXT NOT NULL,
                    worker_uid TEXT NOT NULL,
                    worktree_ref TEXT NOT NULL,
                    session_generation INTEGER NOT NULL,
                    lease_state TEXT NOT NULL,
                    result_json TEXT,
                    updated_at_utc TEXT NOT NULL,
                    PRIMARY KEY (session_uid, attempt_uid)
                )
                """
            )
        finally:
            conn.close()

    def get_attempt_lease(self, session_uid: str, attempt_uid: str) -> Optional[dict[str, Any]]:
        """Inspect persisted disposable attempt lease metadata."""
        conn = self._connect_lease_db()
        try:
            row = conn.execute(
                "SELECT * FROM attempt_leases WHERE session_uid = ? AND attempt_uid = ?",
                (session_uid, attempt_uid),
            ).fetchone()
            return dict(row) if row is not None else None
        finally:
            conn.close()

    def _acquire_or_replay_lease(
        self,
        *,
        session_uid: str,
        attempt_uid: str,
        plan: CommandPlan,
        prompt_sha256: str,
        observed_at_utc: str,
    ) -> Optional[FakeExecutionResult]:
        """Atomically verify or acquire a durable attempt lease across restarts (CODER-REV-04)."""
        attempt_key = (session_uid, attempt_uid)
        with self._lock:
            if attempt_key in self._active_attempts:
                raise DuplicateLaunchError(
                    f"Attempt {attempt_uid!r} for session {session_uid!r} is already running"
                )

            conn = self._connect_lease_db()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT * FROM attempt_leases WHERE session_uid = ? AND attempt_uid = ?",
                    (session_uid, attempt_uid),
                ).fetchone()

                if row is not None:
                    # Reject ANY replay with altered plan digest, prompt, or identity binding!
                    if (
                        row["plan_digest"] != plan.plan_digest
                        or row["prompt_sha256"] != prompt_sha256
                        or row["coder"] != plan.coder
                        or row["worker_uid"] != plan.worker_uid
                        or row["worktree_ref"] != plan.worktree_ref
                        or int(row["session_generation"]) != int(plan.session_generation)
                    ):
                        conn.execute("ROLLBACK")
                        raise AttemptConflictError(
                            f"Attempt {attempt_uid!r} for session {session_uid!r} already leased "
                            f"with different CommandPlan digest {row['plan_digest']!r} != {plan.plan_digest!r}"
                        )

                    lease_state = str(row["lease_state"])
                    if lease_state in ("completed", "uncertain_held") and row["result_json"]:
                        conn.execute("COMMIT")
                        cached = FakeExecutionResult.from_dict(json.loads(str(row["result_json"])))
                        self._launched_attempts[attempt_key] = (plan.plan_digest, cached)
                        return cached

                    # Crashed prior process left lease 'in_progress' -> transition to uncertain_held,
                    # NEVER spawn a duplicate child!
                    held_result = FakeExecutionResult(
                        session_uid=session_uid,
                        attempt_uid=attempt_uid,
                        coder=plan.coder,
                        worker_uid=plan.worker_uid,
                        worktree_ref=plan.worktree_ref,
                        native_session_ref=plan.native_session_ref,
                        model=plan.model,
                        outcome="unknown_uncertain",
                        exit_code=None,
                        timed_out=False,
                        cancelled=False,
                        cancel_acknowledged=False,
                        owned_pid=None,
                        owned_pgid=None,
                        child_cleanup_verified=False,
                        events=(),
                        latest_metrics=None,
                        stdout_buffer_summary={"recovered_after_crash": True},
                        stderr_buffer_summary={"recovered_after_crash": True},
                        total_redactions=0,
                        scientific_verdict="not_assessed",
                        demo_only=True,
                        authority_conferred=0,
                    )
                    conn.execute(
                        """
                        UPDATE attempt_leases
                           SET lease_state = 'uncertain_held',
                               result_json = ?,
                               updated_at_utc = ?
                         WHERE session_uid = ? AND attempt_uid = ?
                        """,
                        (json.dumps(held_result.to_dict(), sort_keys=True), observed_at_utc, session_uid, attempt_uid),
                    )
                    conn.execute("COMMIT")
                    self._launched_attempts[attempt_key] = (plan.plan_digest, held_result)
                    return held_result

                # Fresh lease acquisition
                conn.execute(
                    """
                    INSERT INTO attempt_leases (
                        session_uid, attempt_uid, plan_digest, prompt_sha256,
                        coder, worker_uid, worktree_ref, session_generation,
                        lease_state, result_json, updated_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'in_progress', NULL, ?)
                    """,
                    (
                        session_uid,
                        attempt_uid,
                        plan.plan_digest,
                        prompt_sha256,
                        plan.coder,
                        plan.worker_uid,
                        plan.worktree_ref,
                        int(plan.session_generation),
                        observed_at_utc,
                    ),
                )
                conn.execute("COMMIT")
                self._active_attempts.add(attempt_key)
                return None
            except Exception:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
            finally:
                conn.close()

    def _finalize_lease(
        self,
        *,
        session_uid: str,
        attempt_uid: str,
        plan_digest: str,
        result: FakeExecutionResult,
        observed_at_utc: str,
    ) -> None:
        lease_state = "uncertain_held" if result.outcome == "unknown_uncertain" else "completed"
        conn = self._connect_lease_db()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                UPDATE attempt_leases
                   SET lease_state = ?,
                       result_json = ?,
                       updated_at_utc = ?
                 WHERE session_uid = ? AND attempt_uid = ? AND plan_digest = ?
                """,
                (
                    lease_state,
                    json.dumps(result.to_dict(), sort_keys=True),
                    observed_at_utc,
                    session_uid,
                    attempt_uid,
                    plan_digest,
                ),
            )
            conn.execute("COMMIT")
        finally:
            conn.close()
        with self._lock:
            self._launched_attempts[(session_uid, attempt_uid)] = (plan_digest, result)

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
        on_event: Optional[Callable[[NormalizedEvent], None]] = None,
    ) -> FakeExecutionResult:
        """Execute a CommandPlan against the allowlisted fake script only.

        - Enforces durable attempt leases across restart (CODER-REV-04).
        - Stream-parses and redacts stdout/stderr incrementally during execution
          with timely control-event detection and bounded memory (CODER-REV-07).
        """
        if plan.real_execution_permitted:
            raise UnsafeExecutableError("CommandPlan attempted to permit real execution")
        if plan.shell_interpolation_allowed:
            raise UnsafeExecutableError("CommandPlan attempted shell interpolation")

        _validate_opaque_id(attempt_uid, "attempt_uid")
        prompt_sha256 = hashlib.sha256(prompt_payload.encode("utf-8")).hexdigest()
        if prompt_sha256 != plan.prompt_sha256:
            raise ValueError(
                "Prompt payload SHA-256 does not match planned CommandPlan.prompt_sha256"
            )

        reg = self.verify_allowlisted(plan.coder, override_executable=override_executable)

        session_uid = plan.session_uid or f"sess-{plan.plan_uid}"
        attempt_key = (session_uid, attempt_uid)

        # Durable single-launch deduplication & plan-conflict guard (survives restarts!)
        replayed = self._acquire_or_replay_lease(
            session_uid=session_uid,
            attempt_uid=attempt_uid,
            plan=plan,
            prompt_sha256=prompt_sha256,
            observed_at_utc=observed_at_utc,
        )
        if replayed is not None:
            return replayed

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
        early_stop_event = threading.Event()
        parser_lock = threading.Lock()
        live_control_events: list[str] = []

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

            def _drain_stream(stream: Any, is_stderr: bool) -> None:
                if stream is None:
                    return
                try:
                    for line in stream:
                        with parser_lock:
                            ev = (
                                parser.feed_stderr_line(line, observed_at_utc=observed_at_utc)
                                if is_stderr
                                else parser.feed_stdout_line(line, observed_at_utc=observed_at_utc)
                            )
                            if ev is not None and ev.event_type in _LIVE_STOP_EVENT_TYPES:
                                live_control_events.append(ev.event_type)
                                early_stop_event.set()
                        if ev is not None and on_event is not None:
                            try:
                                on_event(ev)
                            except Exception:
                                pass
                except ValueError:
                    pass

            t_out = threading.Thread(target=_drain_stream, args=(proc.stdout, False), daemon=True)
            t_err = threading.Thread(target=_drain_stream, args=(proc.stderr, True), daemon=True)
            t_out.start()
            t_err.start()

            deadline = time.monotonic() + timeout_seconds
            while proc.poll() is None:
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)
                    cancel_acknowledged = cleanup_ok
                    break
                if early_stop_event.is_set():
                    # Live permission_prompt / auth_expired / quota_exhausted / provenance_conflict detected!
                    # Terminate owned process group cleanly rather than hanging until timeout.
                    cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)
                    break
                if time.monotonic() >= deadline:
                    timed_out = True
                    cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)
                    break
                early_stop_event.wait(timeout=0.01)

            t_out.join(timeout=2.0)
            t_err.join(timeout=2.0)

            # Ensure any lingering background sub-children in owned_pgid are cleaned up
            if owned_pgid is not None and _pgid_alive(owned_pgid):
                cleanup_ok = self._cleanup_owned_process_group(owned_pgid, proc)

            exit_code = proc.returncode
            with parser_lock:
                event_types = [e.event_type for e in parser.events]
                events_snapshot = tuple(parser.events)
                native_ref = parser.native_session_ref
                model_seen = parser.model
                latest_metrics = parser.latest_metrics
                stdout_summary = parser.stdout_buffer.summary()
                stderr_summary = parser.stderr_buffer.summary()
                total_redactions = parser.total_redactions

            if cancelled:
                outcome = "cancelled" if cancel_acknowledged else "unknown_uncertain"
            elif "provenance_conflict" in event_types:
                outcome = "failed"
            elif "auth_expired" in event_types:
                outcome = "auth_expired"
            elif "quota_exhausted" in event_types:
                outcome = "quota_exhausted"
            elif "permission_prompt" in event_types:
                outcome = "permission_prompt"
            elif timed_out:
                outcome = "unknown_uncertain"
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
                native_session_ref=native_ref,
                model=model_seen,
                outcome=outcome,
                exit_code=exit_code,
                timed_out=timed_out and outcome == "unknown_uncertain",
                cancelled=cancelled,
                cancel_acknowledged=cancel_acknowledged,
                owned_pid=owned_pid,
                owned_pgid=owned_pgid,
                child_cleanup_verified=cleanup_ok and (owned_pgid is None or not _pgid_alive(owned_pgid)),
                events=events_snapshot,
                latest_metrics=latest_metrics,
                stdout_buffer_summary=stdout_summary,
                stderr_buffer_summary=stderr_summary,
                total_redactions=total_redactions,
                scientific_verdict="not_assessed",
                demo_only=True,
                authority_conferred=0,
            )

            self._finalize_lease(
                session_uid=session_uid,
                attempt_uid=attempt_uid,
                plan_digest=plan.plan_digest,
                result=result,
                observed_at_utc=observed_at_utc,
            )
            return result
        finally:
            with self._lock:
                self._active_attempts.discard(attempt_key)
