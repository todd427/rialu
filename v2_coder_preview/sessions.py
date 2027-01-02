"""
v2_coder_preview/sessions.py — Agent session lifecycle, immutable identity and
generation tracking, safe checkpoint semantics, queued follow-up, cancel ack,
unknown/uncertain terminal states, reconnect deduplication, and explicit handoff.

Wave 11 Operations Contract alignment:
- Fake executor event states:
    held -> auth_required | ready -> demo_running ->
    waiting_instruction | paused | failed | cancelled | completed | unknown_uncertain
- Run state and turn state are tracked separately; scientific_verdict is always
  independent and NEVER set to accepted on process exit.
- Exact immutable identity tuple:
    (session_uid, coder, native_session_ref, worker_uid, worktree_ref, generation)
- Native resume requires exact coder, native_session_ref, worker, worktree,
  generation, valid auth, and qualified resume capability (MCode unqualified
  headless resume is HELD with an explicit handoff/interactive recommendation).
- Raw SIGSTOP is explicitly rejected as a safe checkpoint mechanism.
- Cross-coder / cross-worker continuation creates a NEW session via handoff
  preserving the original session untouched with immutable evidence lineage.
- Idempotency & optimistic revision checks on every mutation; all receipts
  persisted to optional disposable temp-file snapshot and report
  authority_conferred=0.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

from v2_coder_preview.auth import WorkerAuthStateMachine
from v2_coder_preview.fake_executor import FakeBinaryExecutor, FakeExecutionResult
from v2_coder_preview.manifest import (
    CoderManifestRegistry,
    OPS_PREVIEW_CONTRACT_VERSION,
    REAL_QUALIFICATION_STATUS,
    SUPPORTED_CODERS,
    WorkerSnapshot,
    canonicalize_worker_uid,
)
from v2_coder_preview.parser import NormalizedEvent, TokenMetrics
from v2_coder_preview.planner import (
    CoderAdapterPlanner,
    CommandPlan,
    PlanRequest,
    UnsafePlanError,
    _validate_opaque_id,
    _validate_positive_generation,
)
from v2_coder_preview.redaction import Redactor

# Aligned with ops-preview/0.1 FAKE_EXECUTOR_STATES (CODER-REV-06)
SESSION_STATES: frozenset[str] = frozenset({
    "held",
    "auth_required",
    "ready",
    "demo_running",
    "waiting_instruction",
    "paused",
    "failed",
    "cancelled",
    "completed",
    "timeout",
    "unknown",
})

TERMINAL_SESSION_STATES: frozenset[str] = frozenset({
    "failed",
    "cancelled",
    "completed",
})

UNCERTAIN_SESSION_STATES: frozenset[str] = frozenset({
    "timeout",
    "unknown",
})

LAUNCHABLE_SESSION_STATES: frozenset[str] = frozenset({
    "ready",
    "waiting_instruction",
})

TURN_STATES: frozenset[str] = frozenset({
    "idle",
    "running",
    "completed",
    "permission_held",
    "checkpoint_paused",
    "interrupted",
    "unknown",
})


@dataclass(frozen=True)
class SessionIdentity:
    """Immutable identity & generation binding for a coding-agent session."""

    session_uid: str
    coder: str
    worker_uid: str
    worktree_ref: str
    generation: int
    account_ref: str
    native_session_ref: Optional[str] = None  # Bound once captured, never mutated to another ID

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_uid": self.session_uid,
            "coder": self.coder,
            "native_session_ref": self.native_session_ref,
            "worker_uid": self.worker_uid,
            "worktree_ref": self.worktree_ref,
            "generation": self.generation,
            "account_ref": self.account_ref,
        }


@dataclass
class AgentSessionRecord:
    """Mutable lifecycle state anchored to an immutable SessionIdentity."""

    identity: SessionIdentity
    brief_uid: str
    permission_profile: str
    state: str = "held"
    turn_state: str = "idle"
    turn_count: int = 0
    revision: int = 1
    model: Optional[str] = None
    scientific_verdict: str = "not_assessed"
    parent_session_uid: Optional[str] = None
    source_evidence_refs: tuple[str, ...] = ()
    checkpoint_ref: Optional[str] = None
    queued_followup_instruction: Optional[str] = None
    queued_followup_request_uid: Optional[str] = None
    cancel_requested: bool = False
    cancel_acknowledged: bool = False
    last_reason: str = "SESSION_CREATED_HELD"
    observed_at_utc: str = "2027-01-01T12:00:00Z"
    source: str = "synthetic_fake_adapter"
    latest_metrics: Optional[TokenMetrics] = None
    seen_event_ids: set[str] = field(default_factory=set)
    event_log: list[dict[str, Any]] = field(default_factory=list)
    receipts: list[dict[str, Any]] = field(default_factory=list)

    def to_public_dict(
        self,
        auth_state: str = "unverified",
        capabilities: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        cap_payload = (
            dict(capabilities)
            if capabilities is not None
            else {
                "supported_modes": [],
                "supported_operations": [],
                "headless_native_resume_qualified": False,
                "supports_exact_native_session_id": False,
                "auth_methods": [],
                "real_qualification": REAL_QUALIFICATION_STATUS,
            }
        )
        return {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "session_uid": self.identity.session_uid,
            "brief_uid": self.brief_uid,
            "worker_uid": self.identity.worker_uid,
            "coder": self.identity.coder,
            "model": self.model,
            "native_session_ref": self.identity.native_session_ref,
            "worktree_ref": self.identity.worktree_ref,
            "generation": self.identity.generation,
            "account_ref": self.identity.account_ref,
            "permission_profile": self.permission_profile,
            "state": self.state,
            "turn_state": self.turn_state,
            "turn_count": self.turn_count,
            "scientific_verdict": self.scientific_verdict,
            "revision": self.revision,
            "observed_at": self.observed_at_utc,
            "source": self.source,
            "capabilities": cap_payload,
            "auth_state": auth_state,
            "parent_session_uid": self.parent_session_uid,
            "source_evidence_refs": list(self.source_evidence_refs),
            "checkpoint_ref": self.checkpoint_ref,
            "has_queued_followup": self.queued_followup_instruction is not None,
            "cancel_requested": self.cancel_requested,
            "cancel_acknowledged": self.cancel_acknowledged,
            "last_reason": self.last_reason,
            "latest_metrics": self.latest_metrics.to_dict() if self.latest_metrics else None,
            "receipt_count": len(self.receipts),
            "is_simulated": True,
            "demo_only": True,
            "authority_conferred": 0,
        }


@dataclass(frozen=True)
class SessionIntentResponse:
    """Wave 11 POST /session-intents compliant response."""

    request_uid: str
    status: str  # held | recorded_demo | denied | conflict
    reason: str
    revision: int
    receipt_uid: Optional[str]
    session: Optional[dict[str, Any]]
    handoff_session: Optional[dict[str, Any]] = None
    linked_intent_uid: Optional[str] = None
    command_plan: Optional[dict[str, Any]] = None
    recommended_alternatives: tuple[str, ...] = ()
    authority_conferred: int = 0
    dispatch_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "request_uid": self.request_uid,
            "status": self.status,
            "reason": self.reason,
            "revision": self.revision,
            "receipt_uid": self.receipt_uid,
            "session": self.session,
            "handoff_session": self.handoff_session,
            "linked_intent_uid": self.linked_intent_uid,
            "command_plan": self.command_plan,
            "recommended_alternatives": list(self.recommended_alternatives),
            "authority_conferred": 0,
            "dispatch_performed": False,
        }


class SessionLifecycleManager:
    """
    Manages immutable-identity coder sessions, receipts, safe checkpoints,
    idempotent session intents, reconnect deduplication, and fake-harness runs.
    """

    def __init__(
        self,
        *,
        registry: Optional[CoderManifestRegistry] = None,
        planner: Optional[CoderAdapterPlanner] = None,
        auth: Optional[WorkerAuthStateMachine] = None,
        redactor: Optional[Redactor] = None,
        receipt_store_path: Optional[Path] = None,
        clock: Optional[Callable[[], str]] = None,
    ) -> None:
        self._registry = registry if registry is not None else CoderManifestRegistry()
        self._planner = planner if planner is not None else CoderAdapterPlanner(self._registry)
        self._auth = auth if auth is not None else WorkerAuthStateMachine(registry=self._registry)
        self._redactor = redactor if redactor is not None else Redactor()
        self._receipt_store_path = receipt_store_path
        self._now = clock if clock is not None else (lambda: "2027-01-01T12:00:00Z")
        self._sessions: dict[str, AgentSessionRecord] = {}
        self._idempotency: dict[str, tuple[str, SessionIntentResponse]] = {}
        self._seq = 0

    def _next_receipt_uid(self) -> str:
        self._seq += 1
        return f"sess-rcpt-{self._seq:06d}"

    def _persist_receipt(self, session: AgentSessionRecord, receipt: dict[str, Any]) -> None:
        session.receipts.append(receipt)
        if self._receipt_store_path is not None:
            self._receipt_store_path.parent.mkdir(parents=True, exist_ok=True)
            snapshot = {
                "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
                "sessions": {
                    sid: {
                        "identity": rec.identity.to_dict(),
                        "state": rec.state,
                        "turn_state": rec.turn_state,
                        "revision": rec.revision,
                        "receipts": rec.receipts,
                    }
                    for sid, rec in sorted(self._sessions.items())
                },
            }
            tmp_path = self._receipt_store_path.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
            tmp_path.replace(self._receipt_store_path)

    def _payload_digest(self, payload: Mapping[str, Any]) -> str:
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    def _check_idempotency(
        self,
        request_uid: str,
        payload_digest: str,
    ) -> Optional[SessionIntentResponse]:
        prev = self._idempotency.get(request_uid)
        if prev is None:
            return None
        prev_digest, prev_resp = prev
        if prev_digest == payload_digest:
            return prev_resp
        return SessionIntentResponse(
            request_uid=request_uid,
            status="conflict",
            reason="IDEMPOTENCY_PAYLOAD_CONFLICT",
            revision=prev_resp.revision,
            receipt_uid=None,
            session=None,
        )

    def _capabilities_for(self, coder: str) -> dict[str, Any]:
        m = self._registry.get(coder)
        if m is None:
            return {
                "supported_modes": [],
                "supported_operations": [],
                "headless_native_resume_qualified": False,
                "supports_exact_native_session_id": False,
                "auth_methods": [],
                "real_qualification": REAL_QUALIFICATION_STATUS,
            }
        return {
            "supported_modes": (
                ["headless"]
                if m.headless_resume_qualified_offline
                else ["headless_start_only", "qualified_interactive_fallback"]
            ),
            "supported_operations": [c.operation for c in m.capabilities if c.fake_verified],
            "headless_native_resume_qualified": m.headless_resume_qualified_offline,
            "supports_exact_native_session_id": m.supports_exact_native_session_id,
            "auth_methods": list(m.auth.auth_methods),
            "unsupported_auth_methods": list(m.auth.unsupported_auth_methods),
            "real_qualification": REAL_QUALIFICATION_STATUS,
        }

    def _public_session(self, rec: AgentSessionRecord, auth_state: Optional[str] = None) -> dict[str, Any]:
        a_state = (
            auth_state
            if auth_state is not None
            else self._auth.get_state(
                rec.identity.worker_uid, rec.identity.coder, rec.identity.account_ref
            ).state
        )
        return rec.to_public_dict(
            auth_state=a_state,
            capabilities=self._capabilities_for(rec.identity.coder),
        )

    def get_session(self, session_uid: str) -> Optional[AgentSessionRecord]:
        return self._sessions.get(session_uid)

    def list_sessions(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for sid in sorted(self._sessions.keys()):
            out.append(self._public_session(self._sessions[sid]))
        return out

    def list_sessions_a2(self) -> dict[str, list[dict[str, Any]]]:
        """Wave 11 A2 projection strictly separating real observed `sessions` from `simulated_sessions`."""
        return {
            "sessions": [],  # Real observed sessions are empty in synthetic offline preview!
            "simulated_sessions": self.list_sessions(),
        }

    def create_session(
        self,
        *,
        session_uid: str,
        brief_uid: str,
        coder: str,
        worker_uid: str,
        worktree_ref: str,
        account_ref: str,
        permission_profile: str = "standard_coding",
        generation: int = 1,
        native_session_ref: Optional[str] = None,
        parent_session_uid: Optional[str] = None,
        source_evidence_refs: Sequence[str] = (),
        checkpoint_ref: Optional[str] = None,
    ) -> AgentSessionRecord:
        if session_uid in self._sessions:
            raise ValueError(f"Duplicate session_uid: {session_uid!r}")
        _validate_opaque_id(session_uid, "session_uid")
        _validate_opaque_id(brief_uid, "brief_uid")
        c_worker = canonicalize_worker_uid(worker_uid)
        _validate_opaque_id(c_worker, "worker_uid")
        _validate_opaque_id(worktree_ref, "worktree_ref")
        _validate_opaque_id(account_ref, "account_ref", allow_taisce_ref=True, reject_secrets=True)
        _validate_positive_generation(generation, "generation")
        if native_session_ref is not None:
            _validate_opaque_id(native_session_ref, "native_session_ref", reject_latest=True)

        if coder not in SUPPORTED_CODERS:
            # Unsupported agent modeled as HELD rather than silently substituted!
            ident = SessionIdentity(
                session_uid=session_uid,
                coder=coder,
                worker_uid=c_worker,
                worktree_ref=worktree_ref,
                generation=generation,
                account_ref=account_ref,
                native_session_ref=native_session_ref,
            )
            rec = AgentSessionRecord(
                identity=ident,
                brief_uid=brief_uid,
                permission_profile=permission_profile,
                state="held",
                last_reason="UNSUPPORTED_CODER_HELD",
                observed_at_utc=self._now(),
                parent_session_uid=parent_session_uid,
                source_evidence_refs=tuple(source_evidence_refs),
                checkpoint_ref=checkpoint_ref,
            )
            self._sessions[session_uid] = rec
            self._persist_receipt(
                rec,
                {
                    "receipt_uid": self._next_receipt_uid(),
                    "timestamp_utc": self._now(),
                    "operation": "create_session",
                    "state": rec.state,
                    "reason": rec.last_reason,
                    "authority_conferred": 0,
                },
            )
            return rec

        auth_rec = self._auth.get_state(c_worker, coder, account_ref)
        initial_state = "ready" if auth_rec.state == "verified_demo" else "auth_required"
        ident = SessionIdentity(
            session_uid=session_uid,
            coder=coder,
            worker_uid=c_worker,
            worktree_ref=worktree_ref,
            generation=generation,
            account_ref=account_ref,
            native_session_ref=native_session_ref,
        )
        rec = AgentSessionRecord(
            identity=ident,
            brief_uid=brief_uid,
            permission_profile=permission_profile,
            state=initial_state,
            last_reason="READY_FOR_DEMO_LAUNCH" if initial_state == "ready" else f"AUTH_{auth_rec.state.upper()}",
            observed_at_utc=self._now(),
            parent_session_uid=parent_session_uid,
            source_evidence_refs=tuple(source_evidence_refs),
            checkpoint_ref=checkpoint_ref,
        )
        self._sessions[session_uid] = rec
        self._persist_receipt(
            rec,
            {
                "receipt_uid": self._next_receipt_uid(),
                "timestamp_utc": self._now(),
                "operation": "create_session",
                "state": rec.state,
                "reason": rec.last_reason,
                "authority_conferred": 0,
            },
        )
        return rec

    def ingest_event(self, session_uid: str, event: NormalizedEvent) -> tuple[bool, str]:
        """
        Apply a normalized stream event to a session with deduplication,
        late-event terminal protection, and immutable native ID binding.
        """
        rec = self._sessions.get(session_uid)
        if rec is None:
            return False, "UNKNOWN_SESSION"

        # Deduplicate duplicate/replayed event IDs
        if event.source_event_id in rec.seen_event_ids:
            return False, "DUPLICATE_EVENT_IGNORED"

        # Late events cannot reopen a terminal session!
        if rec.state in TERMINAL_SESSION_STATES:
            return False, "LATE_EVENT_TERMINAL_SESSION_IMMUTABLE"

        # Identity/generation provenance check
        if (
            event.coder != rec.identity.coder
            or canonicalize_worker_uid(event.worker_uid) != rec.identity.worker_uid
            or event.worktree_ref != rec.identity.worktree_ref
            or event.generation != rec.identity.generation
        ):
            return False, "EVENT_PROVENANCE_MISMATCH"

        # Bind native_session_ref once; reject conflicting native ID
        if event.native_session_ref:
            if rec.identity.native_session_ref is None:
                rec.identity = SessionIdentity(
                    session_uid=rec.identity.session_uid,
                    coder=rec.identity.coder,
                    worker_uid=rec.identity.worker_uid,
                    worktree_ref=rec.identity.worktree_ref,
                    generation=rec.identity.generation,
                    account_ref=rec.identity.account_ref,
                    native_session_ref=event.native_session_ref,
                )
            elif rec.identity.native_session_ref != event.native_session_ref:
                rec.state = "failed"
                rec.turn_state = "interrupted"
                rec.last_reason = "NATIVE_SESSION_CONFLICT"
                rec.revision += 1
                return False, "NATIVE_SESSION_CONFLICT"

        rec.seen_event_ids.add(event.source_event_id)
        rec.observed_at_utc = event.observed_at_utc
        if event.model:
            rec.model = event.model
        if event.token_metrics is not None:
            rec.latest_metrics = event.token_metrics

        rec.event_log.append(event.to_dict())

        # Transition run & turn states cleanly
        et = event.event_type
        if et == "turn_started":
            rec.state = "demo_running"
            rec.turn_state = "running"
            rec.turn_count += 1
        elif et == "permission_prompt":
            rec.state = "held"
            rec.turn_state = "permission_held"
            rec.last_reason = "PERMISSION_PROMPT_HELD"
        elif et == "auth_expired":
            self._auth.expire(rec.identity.worker_uid, rec.identity.coder, rec.identity.account_ref)
            rec.state = "auth_required"
            rec.turn_state = "interrupted"
            rec.last_reason = "AUTH_EXPIRED"
        elif et == "quota_exhausted":
            rec.state = "held"
            rec.turn_state = "interrupted"
            rec.last_reason = "QUOTA_EXHAUSTED"
        elif et == "checkpoint_reached":
            cp = event.metadata.get("checkpoint_ref")
            rec.checkpoint_ref = str(cp) if cp else f"cp-{rec.identity.session_uid}-t{rec.turn_count}"
            rec.turn_state = "checkpoint_paused"
            rec.last_reason = "SAFE_CHECKPOINT_RECORDED"
        elif et == "turn_completed":
            rec.state = "waiting_instruction"
            rec.turn_state = "completed"
            rec.checkpoint_ref = rec.checkpoint_ref or f"cp-{rec.identity.session_uid}-t{rec.turn_count}"
            rec.last_reason = "TURN_COMPLETED_VERDICT_NOT_ASSESSED"
        elif et in ("provider_error", "provenance_conflict"):
            rec.state = "failed"
            rec.turn_state = "interrupted"
            rec.last_reason = event.error_code or "PROVIDER_ERROR"

        rec.revision += 1
        return True, "APPLIED"

    def run_demo_turn_with_fake_executor(
        self,
        *,
        session_uid: str,
        executor: FakeBinaryExecutor,
        plan: CommandPlan,
        prompt_payload: str,
        attempt_uid: str,
        timeout_seconds: float = 10.0,
        cancel_event: Any = None,
    ) -> FakeExecutionResult:
        """Run a fake-sandbox turn with strict pre-launch auth/state/identity binding (CODER-REV-04)."""
        rec = self._sessions.get(session_uid)
        if rec is None:
            raise KeyError(f"Unknown session_uid: {session_uid!r}")

        # 1. Pre-launch session state gate (only ready or waiting_instruction may launch!)
        if rec.state == "auth_required":
            raise PermissionError(
                f"Cannot launch turn on session {session_uid!r}: session is auth_required"
            )
        if rec.state not in LAUNCHABLE_SESSION_STATES:
            raise RuntimeError(
                f"Cannot launch turn on session {session_uid!r} in state {rec.state!r}"
            )

        # 2. Pre-launch fresh authentication & worker-online verification
        if not self._auth.is_worker_online(rec.identity.worker_uid):
            raise PermissionError(
                f"Cannot launch turn on session {session_uid!r}: worker {rec.identity.worker_uid!r} is offline"
            )
        auth_rec = self._auth.get_state(
            rec.identity.worker_uid, rec.identity.coder, rec.identity.account_ref
        )
        if auth_rec.state != "verified_demo":
            rec.state = "auth_required"
            rec.last_reason = f"PRELAUNCH_AUTH_{auth_rec.state.upper()}"
            rec.revision += 1
            raise PermissionError(
                f"Cannot launch turn on session {session_uid!r}: fresh auth state is {auth_rec.state!r}"
            )

        # 3. Exact CommandPlan <-> SessionIdentity, permission profile, prompt & attempt binding
        _validate_opaque_id(attempt_uid, "attempt_uid")
        if plan.coder != rec.identity.coder:
            raise ValueError(
                f"CommandPlan coder {plan.coder!r} does not match session coder {rec.identity.coder!r}"
            )
        if canonicalize_worker_uid(plan.worker_uid) != rec.identity.worker_uid:
            raise ValueError(
                f"CommandPlan worker_uid {plan.worker_uid!r} does not match session worker_uid {rec.identity.worker_uid!r}"
            )
        if plan.worktree_ref != rec.identity.worktree_ref:
            raise ValueError(
                f"CommandPlan worktree_ref {plan.worktree_ref!r} does not match session worktree_ref {rec.identity.worktree_ref!r}"
            )
        if plan.session_uid != rec.identity.session_uid:
            raise ValueError(
                f"CommandPlan session_uid {plan.session_uid!r} does not match session_uid {rec.identity.session_uid!r}"
            )
        if plan.session_generation != rec.identity.generation:
            raise ValueError(
                f"CommandPlan generation {plan.session_generation!r} does not match session generation {rec.identity.generation!r}"
            )
        if plan.permission_profile != rec.permission_profile:
            raise ValueError(
                f"CommandPlan permission_profile {plan.permission_profile!r} does not match session profile {rec.permission_profile!r}"
            )
        if plan.account_ref is not None and plan.account_ref != rec.identity.account_ref:
            raise ValueError(
                f"CommandPlan account_ref {plan.account_ref!r} does not match session account_ref {rec.identity.account_ref!r}"
            )
        if plan.operation == "resume":
            if rec.identity.native_session_ref is None or plan.native_session_ref != rec.identity.native_session_ref:
                raise ValueError(
                    "CommandPlan resume native_session_ref does not match bound session native_session_ref"
                )
        prompt_sha256 = hashlib.sha256(prompt_payload.encode("utf-8")).hexdigest()
        if prompt_sha256 != plan.prompt_sha256:
            raise ValueError("Prompt payload does not match CommandPlan.prompt_sha256")

        rec.state = "demo_running"
        rec.turn_state = "running"
        rec.revision += 1

        res = executor.run_plan(
            plan=plan,
            prompt_payload=prompt_payload,
            attempt_uid=attempt_uid,
            timeout_seconds=timeout_seconds,
            redactor=self._redactor,
            cancel_event=cancel_event,
            observed_at_utc=self._now(),
            on_event=lambda ev: self.ingest_event(session_uid, ev),
        )

        # Ensure any replayed events from a durable cached attempt lease are also reconciled
        for ev in res.events:
            self.ingest_event(session_uid, ev)

        # Reconcile terminal/special executor outcomes (aligned with ops-preview/0.1 states)
        if res.outcome == "cancelled":
            rec.state = "cancelled"
            rec.turn_state = "interrupted"
            rec.cancel_requested = True
            rec.cancel_acknowledged = res.cancel_acknowledged
            rec.last_reason = "DEMO_CANCELLED_ACKNOWLEDGED"
            rec.revision += 1
        elif res.outcome == "unknown_uncertain":
            rec.state = "timeout" if res.timed_out else "unknown"
            rec.turn_state = "unknown"
            rec.last_reason = "TIMEOUT_OR_UNCERTAIN_TERMINAL_STATE"
            rec.revision += 1
        elif res.outcome == "failed" and rec.state != "failed":
            rec.state = "failed"
            rec.turn_state = "interrupted"
            rec.last_reason = f"FAKE_EXEC_EXIT_{res.exit_code}"
            rec.revision += 1

        self._persist_receipt(
            rec,
            {
                "receipt_uid": self._next_receipt_uid(),
                "timestamp_utc": self._now(),
                "operation": "fake_demo_turn",
                "attempt_uid": attempt_uid,
                "plan_digest": plan.plan_digest,
                "outcome": res.outcome,
                "exit_code": res.exit_code,
                "native_session_ref": rec.identity.native_session_ref,
                "state": rec.state,
                "turn_state": rec.turn_state,
                "scientific_verdict": "not_assessed",
                "total_redactions": res.total_redactions,
                "demo_only": True,
                "authority_conferred": 0,
            },
        )
        return res

    def submit_session_intent(
        self,
        *,
        request_uid: str,
        session_uid: str,
        expected_revision: int,
        operation: str,  # resume | queue_followup | pause_at_checkpoint | cancel | handoff
        workers: Sequence[WorkerSnapshot] = (),
        instruction: Optional[str] = None,
        target_coder: Optional[str] = None,
        target_worker: Optional[str] = None,
        target_worktree_ref: Optional[str] = None,
        target_account_ref: Optional[str] = None,
        expected_generation: Optional[int] = None,
        expected_worktree_ref: Optional[str] = None,
        expected_native_session_ref: Optional[str] = None,
        expected_account_ref: Optional[str] = None,
        use_sigstop: bool = False,
        cancel_acknowledged: bool = True,
        mcode_explicit_resume_qualified_version: Optional[str] = None,
    ) -> SessionIntentResponse:
        """Handle Wave 11 POST /session-intents with complete idempotency, revision, and exact binding."""
        canonical_target_worker = (
            canonicalize_worker_uid(target_worker) if target_worker is not None else None
        )
        payload_digest = self._payload_digest({
            "session_uid": session_uid,
            "expected_revision": expected_revision,
            "expected_revision_type": type(expected_revision).__name__,
            "operation": operation,
            "instruction_sha": hashlib.sha256((instruction or "").encode("utf-8")).hexdigest(),
            "target_coder": target_coder,
            "target_worker": canonical_target_worker,
            "target_worktree_ref": target_worktree_ref,
            "target_account_ref": target_account_ref,
            "expected_generation": expected_generation,
            "expected_generation_type": type(expected_generation).__name__,
            "expected_worktree_ref": expected_worktree_ref,
            "expected_native_session_ref": expected_native_session_ref,
            "expected_account_ref": expected_account_ref,
            "use_sigstop": use_sigstop,
            "cancel_acknowledged": cancel_acknowledged,
            "mcode_explicit_resume_qualified_version": mcode_explicit_resume_qualified_version,
        })
        dup = self._check_idempotency(request_uid, payload_digest)
        if dup is not None:
            return dup

        # Reject boolean coercion on integer revision / generation fields
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="INVALID_EXPECTED_REVISION",
                revision=0,
                receipt_uid=None,
                session=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        if expected_generation is not None and (
            isinstance(expected_generation, bool)
            or not isinstance(expected_generation, int)
            or expected_generation < 1
        ):
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="INVALID_EXPECTED_GENERATION",
                revision=0,
                receipt_uid=None,
                session=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        rec = self._sessions.get(session_uid)
        if rec is None:
            # Missing session modeled as HELD (never falls back to latest session!)
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="held",
                reason="MISSING_SESSION_HELD",
                revision=0,
                receipt_uid=self._next_receipt_uid(),
                session=None,
                recommended_alternatives=("Discover exact native session identity or start a new handoff session.",),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        auth_rec = self._auth.get_state(
            rec.identity.worker_uid, rec.identity.coder, rec.identity.account_ref
        )

        if rec.revision != expected_revision:
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="conflict",
                reason=f"STALE_REVISION_EXPECTED_{expected_revision}_ACTUAL_{rec.revision}",
                revision=rec.revision,
                receipt_uid=None,
                session=self._public_session(rec, auth_state=auth_rec.state),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # ── pause_at_checkpoint ──────────────────────────────────────────────
        if operation == "pause_at_checkpoint":
            if use_sigstop:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="denied",
                    reason="SIGSTOP_NOT_SAFE_CHECKPOINT",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=("Request adapter-level safe turn-boundary checkpoint pause instead.",),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            if rec.state in TERMINAL_SESSION_STATES:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="conflict",
                    reason=f"CANNOT_PAUSE_TERMINAL_STATE_{rec.state.upper()}",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            rec.state = "paused"
            rec.turn_state = "checkpoint_paused"
            rec.checkpoint_ref = rec.checkpoint_ref or f"cp-{rec.identity.session_uid}-rev{rec.revision + 1}"
            rec.last_reason = "PAUSED_AT_SAFE_CHECKPOINT"
            rec.revision += 1
            rcpt = self._next_receipt_uid()
            self._persist_receipt(
                rec,
                {
                    "receipt_uid": rcpt,
                    "timestamp_utc": self._now(),
                    "operation": "pause_at_checkpoint",
                    "checkpoint_ref": rec.checkpoint_ref,
                    "authority_conferred": 0,
                },
            )
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="recorded_demo",
                reason="PAUSED_AT_SAFE_CHECKPOINT",
                revision=rec.revision,
                receipt_uid=rcpt,
                session=self._public_session(rec, auth_state=auth_rec.state),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # ── queue_followup ───────────────────────────────────────────────────
        if operation == "queue_followup":
            if not instruction or not instruction.strip():
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="denied",
                    reason="FOLLOWUP_INSTRUCTION_REQUIRED",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            if rec.state in TERMINAL_SESSION_STATES or rec.state in UNCERTAIN_SESSION_STATES:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason=f"CANNOT_QUEUE_IN_STATE_{rec.state.upper()}",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=("Reconcile session or create an explicit handoff session.",),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            if rec.identity.coder == "mcode" and mcode_explicit_resume_qualified_version is None:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason="MCODE_HEADLESS_RESUME_UNQUALIFIED",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        "Wait for turn completion and submit an explicit handoff to a new native session.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            safe_instr = self._redactor.redact_text(instruction.strip()).text
            rec.queued_followup_instruction = safe_instr
            rec.queued_followup_request_uid = request_uid
            rec.last_reason = "FOLLOWUP_QUEUED_FOR_SAFE_BOUNDARY"
            rec.revision += 1
            rcpt = self._next_receipt_uid()
            self._persist_receipt(
                rec,
                {
                    "receipt_uid": rcpt,
                    "timestamp_utc": self._now(),
                    "operation": "queue_followup",
                    "instruction_sha256": hashlib.sha256(safe_instr.encode("utf-8")).hexdigest(),
                    "authority_conferred": 0,
                },
            )
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="recorded_demo",
                reason="FOLLOWUP_QUEUED_FOR_SAFE_BOUNDARY",
                revision=rec.revision,
                receipt_uid=rcpt,
                session=self._public_session(rec, auth_state=auth_rec.state),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # ── cancel ───────────────────────────────────────────────────────────
        if operation == "cancel":
            if rec.state in TERMINAL_SESSION_STATES:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="recorded_demo",
                    reason=f"ALREADY_TERMINAL_{rec.state.upper()}",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            rec.cancel_requested = True
            if cancel_acknowledged:
                rec.cancel_acknowledged = True
                rec.state = "cancelled"
                rec.turn_state = "interrupted"
                rec.last_reason = "CANCEL_ACKNOWLEDGED"
            else:
                rec.cancel_acknowledged = False
                rec.state = "unknown"
                rec.turn_state = "unknown"
                rec.last_reason = "CANCEL_UNACKNOWLEDGED_UNCERTAIN"
            rec.revision += 1
            rcpt = self._next_receipt_uid()
            self._persist_receipt(
                rec,
                {
                    "receipt_uid": rcpt,
                    "timestamp_utc": self._now(),
                    "operation": "cancel",
                    "cancel_acknowledged": rec.cancel_acknowledged,
                    "state": rec.state,
                    "authority_conferred": 0,
                },
            )
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="recorded_demo" if cancel_acknowledged else "held",
                reason=rec.last_reason,
                revision=rec.revision,
                receipt_uid=rcpt,
                session=self._public_session(rec, auth_state=auth_rec.state),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # ── handoff (new native session preserving original untouched) ───────
        if operation == "handoff":
            new_coder = target_coder or rec.identity.coder
            new_worker = canonical_target_worker or rec.identity.worker_uid
            new_wt = target_worktree_ref or rec.identity.worktree_ref
            new_acct = target_account_ref or rec.identity.account_ref

            try:
                _validate_opaque_id(new_worker, "target_worker")
                _validate_opaque_id(new_wt, "target_worktree_ref")
                _validate_opaque_id(new_acct, "target_account_ref", allow_taisce_ref=True, reject_secrets=True)
            except UnsafePlanError:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="denied",
                    reason="UNSAFE_HANDOFF_TARGET_REF",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            self._seq += 1
            new_sid = f"{rec.identity.session_uid}-ho{self._seq:03d}"
            linked_intent_uid = f"wi_ho_{new_sid}"
            ev_refs = list(rec.source_evidence_refs)
            ev_refs.append(f"session:{rec.identity.session_uid}:rev{rec.revision}")
            if rec.checkpoint_ref:
                ev_refs.append(f"checkpoint:{rec.checkpoint_ref}")

            child = self.create_session(
                session_uid=new_sid,
                brief_uid=rec.brief_uid,
                coder=new_coder,
                worker_uid=new_worker,
                worktree_ref=new_wt,
                account_ref=new_acct,
                permission_profile=rec.permission_profile,
                generation=1,
                native_session_ref=None,  # Fresh native session, NEVER copies old native ID!
                parent_session_uid=rec.identity.session_uid,
                source_evidence_refs=tuple(ev_refs),
                checkpoint_ref=rec.checkpoint_ref,
            )
            # Original session identity/state preserved; only record audit linkage receipt
            rcpt = self._next_receipt_uid()
            self._persist_receipt(
                rec,
                {
                    "receipt_uid": rcpt,
                    "timestamp_utc": self._now(),
                    "operation": "handoff_spawned",
                    "child_session_uid": new_sid,
                    "linked_intent_uid": linked_intent_uid,
                    "target_coder": new_coder,
                    "target_worker": new_worker,
                    "target_worktree_ref": new_wt,
                    "authority_conferred": 0,
                },
            )
            child_auth = self._auth.get_state(new_worker, new_coder, new_acct).state
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="held",  # New handoff session stays held pending authority/launch
                reason="HANDOFF_NEW_NATIVE_SESSION_CREATED_HELD",
                revision=rec.revision,
                receipt_uid=rcpt,
                session=self._public_session(rec, auth_state=auth_rec.state),
                handoff_session=self._public_session(child, auth_state=child_auth),
                linked_intent_uid=linked_intent_uid,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # ── resume (strict exact identity + worker + worktree + generation + auth + parity) ─
        if operation == "resume":
            if rec.state in TERMINAL_SESSION_STATES or rec.state in UNCERTAIN_SESSION_STATES:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason=f"CANNOT_RESUME_STATE_{rec.state.upper()}",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=("Reconcile or submit an explicit handoff to a new native session.",),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Cross-coder or cross-worker resume is FORBIDDEN; must use handoff!
            if (target_coder and target_coder != rec.identity.coder) or (
                canonical_target_worker and canonical_target_worker != rec.identity.worker_uid
            ):
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason="CROSS_SCOPE_NATIVE_RESUME_FORBIDDEN",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        "Use operation='handoff' to create a new native session on the target coder/worker.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Exact worktree binding on resume (CODER-REV-03)
            requested_wt = expected_worktree_ref or target_worktree_ref
            if requested_wt is not None and requested_wt != rec.identity.worktree_ref:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="conflict",
                    reason="WORKTREE_BINDING_MISMATCH",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        "Verify exact worktree_ref or use operation='handoff' for a new worktree.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Exact generation binding on resume (CODER-REV-03)
            if expected_generation is not None and expected_generation != rec.identity.generation:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="conflict",
                    reason="GENERATION_BINDING_MISMATCH",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        "Refresh session state and re-verify worktree generation before resuming.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Exact account binding on resume (CODER-REV-03)
            requested_acct = expected_account_ref or target_account_ref
            if requested_acct is not None and requested_acct != rec.identity.account_ref:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="conflict",
                    reason="ACCOUNT_BINDING_MISMATCH",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        "Use operation='handoff' to continue under a different account_ref.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Missing native session ref -> HELD (never blind latest-session resume!)
            if not rec.identity.native_session_ref:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason="MISSING_NATIVE_SESSION_ID_HELD",
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        "Use explicit handoff from saved evidence; blind latest-session resume is forbidden.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Exact native_session_ref binding on resume if supplied
            if expected_native_session_ref is not None and expected_native_session_ref != rec.identity.native_session_ref:
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="conflict",
                    reason="NATIVE_SESSION_BINDING_MISMATCH",
                    revision=rec.revision,
                    receipt_uid=None,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Auth gate for exact (worker_uid, coder, account_ref)
            if auth_rec.state != "verified_demo" or not self._auth.is_worker_online(rec.identity.worker_uid):
                rec.state = "auth_required"
                rec.last_reason = (
                    "WORKER_OFFLINE"
                    if not self._auth.is_worker_online(rec.identity.worker_uid)
                    else f"AUTH_{auth_rec.state.upper()}"
                )
                rec.revision += 1
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason=rec.last_reason,
                    revision=rec.revision,
                    receipt_uid=self._next_receipt_uid(),
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=(
                        f"Complete worker-local authentication for {rec.identity.coder} on {rec.identity.worker_uid}.",
                    ),
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Plan resume via CoderAdapterPlanner (enforces MCode unqualified resume hold!)
            plan_req = PlanRequest(
                request_uid=request_uid,
                instruction=instruction or rec.queued_followup_instruction or "Continue from checkpoint.",
                coder=rec.identity.coder,
                worker=rec.identity.worker_uid,
                operation="resume",
                permission_profile=rec.permission_profile,
                worktree_ref=rec.identity.worktree_ref,
                session_uid=rec.identity.session_uid,
                native_session_ref=rec.identity.native_session_ref,
                session_generation=rec.identity.generation,
                model=rec.model,
                account_ref=rec.identity.account_ref,
                mcode_explicit_resume_qualified_version=mcode_explicit_resume_qualified_version,
            )
            decision = self._planner.plan(plan_req, workers)
            if not decision.eligible or decision.command_plan is None:
                primary_code = decision.hold_reasons[0].code if decision.hold_reasons else "RESUME_HELD"
                rec.last_reason = primary_code
                rcpt = self._next_receipt_uid()
                self._persist_receipt(
                    rec,
                    {
                        "receipt_uid": rcpt,
                        "timestamp_utc": self._now(),
                        "operation": "resume_held",
                        "reason": primary_code,
                        "authority_conferred": 0,
                    },
                )
                resp = SessionIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason=primary_code,
                    revision=rec.revision,
                    receipt_uid=rcpt,
                    session=self._public_session(rec, auth_state=auth_rec.state),
                    recommended_alternatives=decision.recommended_alternatives,
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            # Qualified resume plan staged — still HELD awaiting independent authority grant!
            rec.last_reason = "RESUME_PLAN_STAGED_HELD_FOR_AUTHORITY"
            rec.revision += 1
            rcpt = self._next_receipt_uid()
            self._persist_receipt(
                rec,
                {
                    "receipt_uid": rcpt,
                    "timestamp_utc": self._now(),
                    "operation": "resume_staged",
                    "plan_uid": decision.command_plan.plan_uid,
                    "native_session_ref": rec.identity.native_session_ref,
                    "authority_conferred": 0,
                },
            )
            resp = SessionIntentResponse(
                request_uid=request_uid,
                status="held",
                reason="RESUME_PLAN_STAGED_HELD_FOR_AUTHORITY",
                revision=rec.revision,
                receipt_uid=rcpt,
                session=self._public_session(rec, auth_state=auth_rec.state),
                command_plan=decision.command_plan.to_public_dict(),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        resp = SessionIntentResponse(
            request_uid=request_uid,
            status="denied",
            reason=f"UNKNOWN_SESSION_OPERATION_{operation.upper()}",
            revision=rec.revision,
            receipt_uid=None,
            session=self._public_session(rec, auth_state=auth_rec.state),
        )
        self._idempotency[request_uid] = (payload_digest, resp)
        return resp
