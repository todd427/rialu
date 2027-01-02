"""
v2_ops_integration/coder_bridge.py — Real composition of `v2_coder_preview`
headless adapters, planner, worker-local auth state machine, Taisce stub,
stream parser, redactor, and allowlisted sandbox `FakeBinaryExecutor`.

SAFETY INVARIANTS:
- Zero real vendor CLI binaries (`agy`, `codex`, `claude`, `mcode`) are ever
  resolved or executed.
- All fake scripts live strictly inside a private 0o700 temporary sandbox root
  and are SHA-256 allowlisted in `FakeBinaryExecutor`.
- `shell=False` hardcoded; prompt delivered via stdin only; synthetic minimal
  environment with zero host secrets.
- Owned process-group cleanup verified on every run; exit code 0 NEVER implies
  scientific acceptance (`scientific_verdict="not_assessed"`).
- `authority_conferred=0`, `dispatch_performed=False`, `automatic_billing=False`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Any, Mapping, Optional, Sequence

from v2_coder_preview import (
    CoderAdapterPlanner,
    CoderManifestRegistry,
    FakeBinaryExecutor,
    FakeExecutionResult,
    PlanDecision,
    PlanRequest,
    Redactor,
    SUPPORTED_CODERS,
    SyntheticTaisceResolver,
    TaisceCredentialRefRecord,
    WorkerAuthStateMachine,
    WorkerCoderState,
    WorkerSnapshot,
)
from v2_ops_preview.adapter_seam import _validate_extra_flags_allowlist
from v2_ops_preview.contracts import validate_canonical_worker_uid, validate_opaque_ref

# Deterministic allowlisted fake coder script template (pure Python stdlib).
# Emits provider-shaped NDJSON events to stdout for StreamEventParser qualification.
_FAKE_CODER_SCRIPT_SOURCE = '''#!/usr/bin/env python3
"""Allowlisted synthetic fake coder CLI for Wave 12 offline qualification."""
import json
import os
import sys
import time

CODER = os.environ.get("RIALU_FAKE_CODER", "agy")
SCENARIO = os.environ.get("RIALU_FAKE_SCENARIO", "turn_completed")
NATIVE_REF = os.environ.get("RIALU_FAKE_NATIVE_REF", f"demo-{CODER}-conv-001")
EVENT_SEQ = os.environ.get("RIALU_FAKE_EVENT_SEQ", "1")
TS = os.environ.get("RIALU_FAKE_TS", "2027-01-01T12:05:00Z")

prompt = sys.stdin.read().strip()
prompt_preview = (prompt[:80] + "...") if len(prompt) > 80 else (prompt or "synthetic turn")

def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\\n")
    sys.stdout.flush()

# 1. Emit provider-specific session init event
if CODER == "agy":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-1",
        "type": "session.init",
        "conversation_id": NATIVE_REF,
        "model": "demo-agy-model-1",
        "timestamp": TS,
    })
elif CODER == "codex":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-1",
        "type": "thread.started",
        "thread_id": NATIVE_REF,
        "model": "demo-codex-model-1",
        "timestamp": TS,
    })
elif CODER == "claude":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-1",
        "type": "system",
        "subtype": "init",
        "session_id": NATIVE_REF,
        "model": "demo-claude-model-1",
        "timestamp": TS,
    })
else:  # mcode
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-1",
        "type": "session.init",
        "session_id": NATIVE_REF,
        "model": "demo-mcode-model-1",
        "timestamp": TS,
    })

emit({
    "event_id": f"{CODER}-{EVENT_SEQ}-2",
    "type": "turn.started",
    "message": f"Fake sandbox turn started ({CODER}): {prompt_preview}",
    "timestamp": TS,
})

if SCENARIO == "auth_expired":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-3",
        "type": "auth.expired",
        "message": "Simulated provider session expired mid-turn; re-authentication required.",
        "timestamp": TS,
    })
    sys.exit(2)

if SCENARIO == "quota_exhausted":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-3",
        "type": "quota.exhausted",
        "message": "Simulated provider quota exhausted; held without automatic paid API fallback.",
        "timestamp": TS,
    })
    sys.exit(3)

if SCENARIO == "permission_prompt":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-3",
        "type": "permission.prompt",
        "message": "Simulated permission boundary reached; awaiting explicit operator profile decision.",
        "timestamp": TS,
    })
    sys.exit(0)

if SCENARIO == "secret_redaction_probe":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-3",
        "type": "assistant.delta",
        "message": "Untrusted output probe carrying Bearer fake_tok_SHOULD_REDACT_999 and sk-FAKESECRET99999999",
        "timestamp": TS,
    })

if SCENARIO == "sleep_cancel":
    time.sleep(5.0)

emit({
    "event_id": f"{CODER}-{EVENT_SEQ}-4",
    "type": "checkpoint",
    "checkpoint_ref": f"cp-{CODER}-{EVENT_SEQ}",
    "message": f"Synthetic safe checkpoint recorded for {NATIVE_REF}",
    "timestamp": TS,
})

if CODER == "codex":
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-5",
        "type": "turn.completed",
        "message": f"Synthetic fake-executor turn completed for {prompt_preview}",
        "usage": {"input_tokens": 640, "output_tokens": 180, "total_tokens": 820},
        "timestamp": TS,
    })
else:
    emit({
        "event_id": f"{CODER}-{EVENT_SEQ}-5",
        "type": "result",
        "message": f"Synthetic fake-executor turn completed for {prompt_preview}",
        "usage": {"input_tokens": 640, "output_tokens": 180, "cached_tokens": 120},
        "timestamp": TS,
    })
sys.exit(0)
'''


class CoderAdapterBridge:
    """Composes real `v2_coder_preview` registry, planner, auth SM, and fake executor."""

    def __init__(
        self,
        *,
        sandbox_root: Optional[Path] = None,
        clock_fn: Optional[Any] = None,
    ) -> None:
        self._owned_tmp_dir: Optional[tempfile.TemporaryDirectory[str]] = None
        if sandbox_root is not None:
            self._sandbox_root = Path(sandbox_root).resolve()
            self._sandbox_root.mkdir(parents=True, exist_ok=True)
        else:
            self._owned_tmp_dir = tempfile.TemporaryDirectory(prefix="rialu-w12-coder-sandbox-")
            os.chmod(self._owned_tmp_dir.name, 0o700)
            self._sandbox_root = Path(self._owned_tmp_dir.name).resolve()

        self._lock = threading.RLock()
        self.registry = CoderManifestRegistry()
        self.redactor = Redactor()
        self.taisce = SyntheticTaisceResolver(available=True)
        self.auth = WorkerAuthStateMachine(
            registry=self.registry,
            taisce=self.taisce,
            redactor=self.redactor,
            clock=clock_fn,
        )
        self.planner = CoderAdapterPlanner(self.registry)
        self.executor = FakeBinaryExecutor(sandbox_root=self._sandbox_root)
        self._event_seq = 0

        self._register_allowlisted_fake_scripts()
        self._seed_default_taisce_refs()

    def close(self) -> None:
        if self._owned_tmp_dir is not None:
            self._owned_tmp_dir.cleanup()
            self._owned_tmp_dir = None

    @property
    def sandbox_root(self) -> Path:
        return self._sandbox_root

    def _register_allowlisted_fake_scripts(self) -> None:
        scripts_dir = self._sandbox_root / "fake_scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        for coder in SUPPORTED_CODERS:
            script_path = scripts_dir / f"fake_{coder}_cli.py"
            script_path.write_text(_FAKE_CODER_SCRIPT_SOURCE, encoding="utf-8")
            os.chmod(script_path, 0o700)
            self.executor.register_fake_binary(coder, script_path)

    def _seed_default_taisce_refs(self) -> None:
        defaults = [
            ("taisce://ref/poppy-agy-01", "wrk_poppy", "agy", "acct_synth_poppy_agy"),
            ("taisce://ref/poppy-codex-01", "wrk_poppy", "codex", "acct_synth_poppy_codex"),
            ("taisce://ref/poppy-claude-01", "wrk_poppy", "claude", "acct_synth_poppy_claude"),
            ("taisce://ref/poppy-mcode-01", "wrk_poppy", "mcode", "acct_synth_poppy_mcode"),
            ("taisce://ref/daisy-claude-01", "wrk_daisy", "claude", "acct_synth_daisy_claude"),
            ("taisce://ref/daisy-agy-01", "wrk_daisy", "agy", "acct_synth_daisy_agy"),
            ("taisce://ref/iris-codex-01", "wrk_iris", "codex", "acct_synth_iris_codex"),
            ("taisce://ref/lily-agy-01", "wrk_lily", "agy", "acct_synth_lily_agy"),
            ("taisce://ref/tulip-agy-01", "wrk_tulip", "agy", "acct_synth_tulip_agy"),
        ]
        for ref, w_uid, coder, acct in defaults:
            self.taisce.register(
                TaisceCredentialRefRecord(
                    taisce_ref=ref,
                    bound_worker_uid=w_uid,
                    bound_coder=coder,
                    bound_account_ref=acct,
                )
            )

    def ensure_synthetic_taisce_ref(
        self,
        *,
        taisce_ref: str,
        worker_uid: str,
        coder: str,
        account_ref: str,
    ) -> None:
        """Register an opaque synthetic taisce://ref/... URI if not already known."""
        with self._lock:
            existing = self.taisce._records.get(taisce_ref)
            if existing is None:
                self.taisce.register(
                    TaisceCredentialRefRecord(
                        taisce_ref=taisce_ref,
                        bound_worker_uid=worker_uid,
                        bound_coder=coder,
                        bound_account_ref=account_ref,
                    )
                )

    def sync_auth_from_rows(self, auth_rows: Sequence[Mapping[str, Any]]) -> None:
        """Hydrate WorkerAuthStateMachine records from persisted SQLite rows."""
        with self._lock:
            for row in auth_rows:
                w_uid = str(row["worker_uid"])
                coder = str(row["coder"])
                acct = str(row.get("account_ref") or f"acct_synth_{w_uid}_{coder}")
                state = str(row.get("auth_status") or "unverified")
                # Normalize OPS 'not_verified' -> CODER 'unverified'
                if state == "not_verified":
                    state = "unverified"
                elif state == "held_user_action":
                    state = "challenge_pending"
                elif state not in {
                    "unverified",
                    "required",
                    "challenge_pending",
                    "verified_demo",
                    "expired",
                    "revoked",
                    "failed",
                }:
                    state = "unverified"
                rec = self.auth._get_or_create(w_uid, coder, acct)
                rec.state = state
                rec.method = row.get("auth_method")
                rec.expires_at_utc = row.get("auth_expires_at")
                rec.last_reason = str(row.get("last_reason") or "HYDRATED_FROM_SQLITE")

    def build_worker_snapshots(
        self,
        ops_workers: Sequence[Mapping[str, Any]],
        persisted_auth: Mapping[tuple[str, str], Mapping[str, Any]],
    ) -> tuple[WorkerSnapshot, ...]:
        """Project OPS workers + persisted SQLite auth states into CODER WorkerSnapshots."""
        snapshots: list[WorkerSnapshot] = []
        for w in ops_workers:
            w_uid = str(w["worker_uid"])
            freshness = str(w.get("freshness") or "unknown")
            online = freshness == "fresh"
            res = w.get("resources") or {}
            cpu = res.get("cpu_free_cores")
            ram = res.get("ram_free_gb")
            coder_states: list[WorkerCoderState] = []
            cmatrix = w.get("coder_matrix") or {}
            for coder in SUPPORTED_CODERS:
                base_c = cmatrix.get(coder) or {}
                p_auth = persisted_auth.get((w_uid, coder))
                raw_status = str(
                    (p_auth["auth_status"] if p_auth else base_c.get("auth_status")) or "unverified"
                )
                norm_status = {
                    "not_verified": "unverified",
                    "held_user_action": "challenge_pending",
                    "unknown": "unverified",
                }.get(raw_status, raw_status)
                acct = (
                    (p_auth.get("account_ref") if p_auth else None)
                    or base_c.get("account_ref")
                    or f"acct_synth_{w_uid}_{coder}"
                )
                billing = (
                    (p_auth.get("auth_method") if p_auth else None)
                    or "provider_account"
                )
                coder_states.append(
                    WorkerCoderState(
                        coder=coder,
                        installed_version=None,  # Unknown until locally qualified!
                        version_qualified_for_headless=False,
                        version_qualified_for_resume=False,
                        auth_state=norm_status,
                        account_ref=str(acct),
                        quota_state="unknown" if freshness != "fresh" else "ok",
                        billing_mode=str(billing),
                    )
                )
            snapshots.append(
                WorkerSnapshot(
                    worker_uid=w_uid,
                    name=str(w["name"]),
                    floral_icon=str(w.get("flower") or ""),
                    online=online,
                    freshness="fresh" if freshness == "fresh" else "stale",
                    heartbeat_age_seconds=15 if online else None,
                    cpu_available_cores=int(cpu) if isinstance(cpu, (int, float)) else None,
                    ram_available_gb=float(ram) if isinstance(ram, (int, float)) else None,
                    policy_excluded=bool(w.get("policy_excluded", False)),
                    policy_exclusion_reason=(
                        "Rose is excluded by default owner workload policy."
                        if w.get("policy_excluded")
                        else None
                    ),
                    coders=tuple(coder_states),
                )
            )
        return tuple(snapshots)

    def plan_work(
        self,
        *,
        request_uid: str,
        instruction: str,
        coder: str,
        worker: str,
        operation: str,
        permission_profile: str,
        worktree_ref: str,
        ops_workers: Sequence[Mapping[str, Any]],
        persisted_auth: Mapping[tuple[str, str], Mapping[str, Any]],
        session_uid: Optional[str] = None,
        native_session_ref: Optional[str] = None,
        session_generation: int = 1,
        account_ref: Optional[str] = None,
        extra_flags: tuple[str, ...] = (),
    ) -> PlanDecision:
        """Run the real `CoderAdapterPlanner.plan()` over live worker snapshots
        with fail-closed OPS-side transport hardening (allowlisted extra_flags,
        opaque worktree/session refs, canonical wrk_<flower> worker UID)."""
        clean_worktree = validate_opaque_ref(worktree_ref, field_name="worktree_ref")
        clean_native = (
            validate_opaque_ref(
                native_session_ref,
                field_name="native_session_ref",
                forbid_implicit_latest=True,
            )
            if native_session_ref is not None
            else None
        )
        clean_worker = (
            validate_canonical_worker_uid(worker, field_name="worker")
            if worker != "auto"
            else "auto"
        )
        if coder != "auto":
            _validate_extra_flags_allowlist(coder, extra_flags)
        elif extra_flags:
            for c_id in SUPPORTED_CODERS:
                _validate_extra_flags_allowlist(c_id, extra_flags)

        snapshots = self.build_worker_snapshots(ops_workers, persisted_auth)
        req = PlanRequest(
            request_uid=request_uid,
            instruction=instruction,
            coder=coder,
            worker=clean_worker,
            operation=operation,
            permission_profile=permission_profile,
            worktree_ref=clean_worktree,
            session_uid=session_uid,
            native_session_ref=clean_native,
            session_generation=session_generation,
            account_ref=account_ref,
            extra_flags=extra_flags,
            allow_real_executable=False,
        )
        return self.planner.plan(req, snapshots)

    def run_fake_turn(
        self,
        *,
        session_uid: str,
        attempt_uid: str,
        coder: str,
        worker_uid: str,
        worktree_ref: str,
        native_session_ref: str,
        instruction: str,
        permission_profile: str = "standard_coding",
        operation: str = "resume",
        session_generation: int = 1,
        scenario: str = "turn_completed",
        ops_workers: Sequence[Mapping[str, Any]],
        persisted_auth: Mapping[tuple[str, str], Mapping[str, Any]],
        observed_at_utc: str = "2027-01-01T12:05:00Z",
        cancel_event: Optional[threading.Event] = None,
    ) -> tuple[PlanDecision, Optional[FakeExecutionResult]]:
        """Plan via CoderAdapterPlanner and execute via allowlisted FakeBinaryExecutor."""
        # For MCode start works, resume is held by planner — never bypass planner!
        effective_op = operation
        decision = self.plan_work(
            request_uid=f"plan-{attempt_uid}",
            instruction=instruction,
            coder=coder,
            worker=worker_uid,
            operation=effective_op,
            permission_profile=permission_profile,
            worktree_ref=worktree_ref,
            ops_workers=ops_workers,
            persisted_auth=persisted_auth,
            session_uid=session_uid,
            native_session_ref=native_session_ref if effective_op == "resume" else None,
            session_generation=session_generation,
        )
        if decision.command_plan is None:
            return decision, None

        with self._lock:
            self._event_seq += 1
            seq = self._event_seq

        result = self.executor.run_plan(
            plan=decision.command_plan,
            prompt_payload=instruction,
            attempt_uid=attempt_uid,
            timeout_seconds=10.0,
            redactor=self.redactor,
            cancel_event=cancel_event,
            extra_safe_env={
                "RIALU_FAKE_CODER": coder,
                "RIALU_FAKE_SCENARIO": scenario,
                "RIALU_FAKE_NATIVE_REF": native_session_ref,
                "RIALU_FAKE_EVENT_SEQ": str(seq),
                "RIALU_FAKE_TS": observed_at_utc,
            },
            observed_at_utc=observed_at_utc,
        )
        return decision, result

    def manifests_dict(self) -> dict[str, dict[str, Any]]:
        """Export normalized manifests from CoderManifestRegistry."""
        return {
            coder: self.registry.get(coder).to_dict()
            for coder in SUPPORTED_CODERS
        }
