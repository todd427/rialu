"""
v2_coder_preview/parser.py — Vendor-neutral normalized stream event parser
for AGY, Codex, Claude Code, and MiniMax MCode fake JSON/NDJSON outputs.

Guarantees:
- Handles provider-specific stream shapes while preserving provenance
  (coder, model, session_uid, native_session_ref, generation, worker_uid, worktree_ref).
- Extracts token/context metrics cleanly (missing metrics remain None, never fabricated 0).
- Detects permission/consent prompts, auth expiry, quota exhaustion, and turn completion
  (never conflating turn completion or exit code 0 with scientific acceptance).
- Redacts sentinel secrets, tokens, codes, and sensitive URLs from all output and stderr.
- Handles malformed/untrusted NDJSON safely within bounded line/byte limits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Optional

from v2_coder_preview.manifest import OPS_PREVIEW_CONTRACT_VERSION, SUPPORTED_CODERS
from v2_coder_preview.redaction import BoundedBuffer, Redactor

NORMALIZED_EVENT_TYPES: frozenset[str] = frozenset({
    "session_init",
    "turn_started",
    "message_delta",
    "tool_call",
    "tool_result",
    "permission_prompt",
    "checkpoint_reached",
    "turn_completed",
    "metrics_update",
    "auth_expired",
    "quota_exhausted",
    "provider_error",
    "parse_error",
    "stderr_line",
    "provenance_conflict",
})

# Security-critical control and terminal events MUST ALWAYS be parsed and emitted
# even after the raw display BoundedBuffer has filled/truncated (CODER-REV-02).
CRITICAL_CONTROL_EVENT_TYPES: frozenset[str] = frozenset({
    "session_init",
    "provenance_conflict",
    "auth_expired",
    "quota_exhausted",
    "permission_prompt",
    "provider_error",
    "checkpoint_reached",
    "turn_completed",
})

_MAX_PARSE_LINE_BYTES = 65536

_PERMISSION_PROMPT_CUES: tuple[str, ...] = (
    "do you want to proceed",
    "approve or deny",
    "permission required",
    "press enter to confirm",
    "allow tool",
    "consent required",
)
_AUTH_EXPIRED_CUES: tuple[str, ...] = (
    "401 unauthorized",
    "token expired",
    "authentication expired",
    "login required",
    "session expired",
    "invalid_grant",
    "reauthenticate",
)
_QUOTA_EXHAUSTED_CUES: tuple[str, ...] = (
    "quota exhausted",
    "rate limit exceeded",
    "insufficient_quota",
    "429 too many requests",
    "usage limit reached",
)


@dataclass(frozen=True)
class TokenMetrics:
    """Normalized context/token metrics; None means unknown/unreported (never fabricated 0)."""

    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cached_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    context_window_used: Optional[int] = None
    context_window_limit: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cached_tokens": self.cached_tokens,
            "total_tokens": self.total_tokens,
            "context_window_used": self.context_window_used,
            "context_window_limit": self.context_window_limit,
        }


@dataclass(frozen=True)
class NormalizedEvent:
    """Vendor-neutral redacted event emitted by StreamEventParser."""

    event_uid: str
    source_event_id: str
    sequence: int
    event_type: str
    observed_at_utc: str
    coder: str
    model: Optional[str]
    session_uid: str
    native_session_ref: Optional[str]
    generation: int
    worker_uid: str
    worktree_ref: str
    summary: str
    token_metrics: Optional[TokenMetrics] = None
    requires_user_action: bool = False
    error_code: Optional[str] = None
    redaction_count: int = 0
    redacted_categories: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.event_type not in NORMALIZED_EVENT_TYPES:
            raise ValueError(f"Invalid normalized event_type: {self.event_type!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "event_uid": self.event_uid,
            "source_event_id": self.source_event_id,
            "sequence": self.sequence,
            "event_type": self.event_type,
            "observed_at_utc": self.observed_at_utc,
            "provenance": {
                "coder": self.coder,
                "model": self.model,
                "session_uid": self.session_uid,
                "native_session_ref": self.native_session_ref,
                "generation": self.generation,
                "worker_uid": self.worker_uid,
                "worktree_ref": self.worktree_ref,
            },
            "summary": self.summary,
            "token_metrics": self.token_metrics.to_dict() if self.token_metrics else None,
            "requires_user_action": self.requires_user_action,
            "error_code": self.error_code,
            "redaction_count": self.redaction_count,
            "redacted_categories": list(self.redacted_categories),
            "metadata": dict(self.metadata),
        }


def _opt_int(val: Any) -> Optional[int]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int) and val >= 0:
        return val
    return None


def _extract_metrics(payload: dict[str, Any]) -> Optional[TokenMetrics]:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        usage = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else None
    if not isinstance(usage, dict):
        return None

    inp = _opt_int(usage.get("input_tokens", usage.get("prompt_tokens")))
    out = _opt_int(usage.get("output_tokens", usage.get("completion_tokens")))
    cached = _opt_int(usage.get("cached_tokens", usage.get("cache_read_input_tokens")))
    tot = _opt_int(usage.get("total_tokens"))
    if tot is None and inp is not None and out is not None:
        tot = inp + out
    ctx_used = _opt_int(usage.get("context_window_used", usage.get("context_tokens")))
    ctx_lim = _opt_int(usage.get("context_window_limit", usage.get("context_window")))

    if all(v is None for v in (inp, out, cached, tot, ctx_used, ctx_lim)):
        return None
    return TokenMetrics(
        input_tokens=inp,
        output_tokens=out,
        cached_tokens=cached,
        total_tokens=tot,
        context_window_used=ctx_used,
        context_window_limit=ctx_lim,
    )


def _extract_native_id(coder: str, payload: dict[str, Any]) -> Optional[str]:
    candidates = {
        "agy": ("conversation_id", "session_id"),
        "codex": ("thread_id", "session_id"),
        "claude": ("session_id", "conversation_id"),
        "mcode": ("session_id", "task_id"),
    }.get(coder, ("session_id",))
    for key in candidates:
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


class StreamEventParser:
    """Stateful per-run parser normalizing provider NDJSON stdout & stderr."""

    def __init__(
        self,
        *,
        coder: str,
        session_uid: str,
        generation: int,
        worker_uid: str,
        worktree_ref: str,
        expected_native_session_ref: Optional[str] = None,
        initial_model: Optional[str] = None,
        redactor: Optional[Redactor] = None,
        stdout_buffer: Optional[BoundedBuffer] = None,
        stderr_buffer: Optional[BoundedBuffer] = None,
    ) -> None:
        if coder not in SUPPORTED_CODERS:
            raise ValueError(f"Unsupported coder: {coder!r}")
        self.coder = coder
        self.session_uid = session_uid
        self.generation = generation
        self.worker_uid = worker_uid
        self.worktree_ref = worktree_ref
        self.native_session_ref: Optional[str] = expected_native_session_ref
        self.model: Optional[str] = initial_model
        self.redactor = redactor if redactor is not None else Redactor()
        self.stdout_buffer = stdout_buffer if stdout_buffer is not None else BoundedBuffer()
        self.stderr_buffer = stderr_buffer if stderr_buffer is not None else BoundedBuffer()
        self._seq = 0
        self.events: list[NormalizedEvent] = []
        self.latest_metrics: Optional[TokenMetrics] = None
        self.total_redactions: int = 0
        self.parse_error_count: int = 0
        self.suppressed_non_critical_events: int = 0
        self._max_parse_line_bytes: int = max(_MAX_PARSE_LINE_BYTES, self.stdout_buffer.max_line_bytes * 4)

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _emit(
        self,
        *,
        event_type: str,
        source_event_id: str,
        observed_at_utc: str,
        summary: str,
        token_metrics: Optional[TokenMetrics] = None,
        requires_user_action: bool = False,
        error_code: Optional[str] = None,
        redaction_count: int = 0,
        redacted_categories: tuple[str, ...] = (),
        metadata: Optional[dict[str, Any]] = None,
    ) -> NormalizedEvent:
        seq = self._next_seq()
        if token_metrics is not None:
            self.latest_metrics = token_metrics
        self.total_redactions += redaction_count
        ev = NormalizedEvent(
            event_uid=f"ev-{self.session_uid}-g{self.generation}-{seq:04d}",
            source_event_id=source_event_id,
            sequence=seq,
            event_type=event_type,
            observed_at_utc=observed_at_utc,
            coder=self.coder,
            model=self.model,
            session_uid=self.session_uid,
            native_session_ref=self.native_session_ref,
            generation=self.generation,
            worker_uid=self.worker_uid,
            worktree_ref=self.worktree_ref,
            summary=summary,
            token_metrics=token_metrics,
            requires_user_action=requires_user_action,
            error_code=error_code,
            redaction_count=redaction_count,
            redacted_categories=redacted_categories,
            metadata=metadata or {},
        )
        self.events.append(ev)
        return ev

    def feed_stdout_line(self, raw_line: str, observed_at_utc: str = "2027-01-01T00:00:00Z") -> Optional[NormalizedEvent]:
        """Parse one NDJSON line from fake provider stdout.

        Decouples display buffer retention (BoundedBuffer) from control-plane parsing
        so critical control/terminal events (provenance_conflict, auth_expired,
        quota_exhausted, permission_prompt, provider_error, checkpoint_reached,
        turn_completed, session_init) are NEVER silently dropped when display buffers fill.
        """
        stripped = raw_line.strip()
        if not stripped:
            return None

        # Bound line size examined for parsing/redaction to protect memory from giant lines.
        raw_bytes = stripped.encode("utf-8", errors="replace")
        oversized = len(raw_bytes) > self._max_parse_line_bytes
        parse_input = (
            raw_bytes[: self._max_parse_line_bytes].decode("utf-8", errors="ignore")
            if oversized
            else stripped
        )

        redacted_raw = self.redactor.redact_text(parse_input)
        retained = self.stdout_buffer.append_line(redacted_raw.text)

        # Parse JSON from bounded line, then immediately sanitize the parsed object!
        # (We never retain unredacted strings anywhere.)
        try:
            parsed = json.loads(parse_input)
        except json.JSONDecodeError:
            self.parse_error_count += 1
            low_raw = redacted_raw.text.lower()
            # Even malformed/truncated lines may contain critical auth/quota/permission cues
            if any(cue in low_raw for cue in _AUTH_EXPIRED_CUES):
                return self._emit(
                    event_type="auth_expired",
                    source_event_id=f"malformed-auth-{self._seq + 1}",
                    observed_at_utc=observed_at_utc,
                    summary=f"Authentication expired or rejected (non-JSON): {redacted_raw.text[:160]}",
                    requires_user_action=True,
                    error_code="AUTH_EXPIRED",
                    redaction_count=redacted_raw.redaction_count,
                    redacted_categories=redacted_raw.categories,
                    metadata={"buffer_truncated": self.stdout_buffer.truncated, "display_buffer_retained": retained},
                )
            if any(cue in low_raw for cue in _QUOTA_EXHAUSTED_CUES):
                return self._emit(
                    event_type="quota_exhausted",
                    source_event_id=f"malformed-quota-{self._seq + 1}",
                    observed_at_utc=observed_at_utc,
                    summary=f"Provider quota/rate limit reached (non-JSON): {redacted_raw.text[:160]}",
                    requires_user_action=True,
                    error_code="QUOTA_EXHAUSTED",
                    redaction_count=redacted_raw.redaction_count,
                    redacted_categories=redacted_raw.categories,
                    metadata={"buffer_truncated": self.stdout_buffer.truncated, "display_buffer_retained": retained},
                )
            if any(cue in low_raw for cue in _PERMISSION_PROMPT_CUES):
                return self._emit(
                    event_type="permission_prompt",
                    source_event_id=f"malformed-perm-{self._seq + 1}",
                    observed_at_utc=observed_at_utc,
                    summary=f"Permission/consent prompt surfaced (non-JSON): {redacted_raw.text[:160]}",
                    requires_user_action=True,
                    error_code="PERMISSION_PROMPT_HELD",
                    redaction_count=redacted_raw.redaction_count,
                    redacted_categories=redacted_raw.categories,
                    metadata={"buffer_truncated": self.stdout_buffer.truncated, "display_buffer_retained": retained},
                )
            if not retained:
                self.total_redactions += redacted_raw.redaction_count
                self.suppressed_non_critical_events += 1
                return None
            return self._emit(
                event_type="parse_error",
                source_event_id=f"malformed-{self._seq + 1}",
                observed_at_utc=observed_at_utc,
                summary=f"Malformed non-JSON stdout line ({len(stripped)} chars): {redacted_raw.text[:160]}",
                error_code="MALFORMED_NDJSON",
                redaction_count=redacted_raw.redaction_count,
                redacted_categories=redacted_raw.categories,
                metadata={"buffer_truncated": self.stdout_buffer.truncated},
            )

        if not isinstance(parsed, dict):
            self.parse_error_count += 1
            if not retained:
                self.total_redactions += redacted_raw.redaction_count
                self.suppressed_non_critical_events += 1
                return None
            return self._emit(
                event_type="parse_error",
                source_event_id=f"non-object-{self._seq + 1}",
                observed_at_utc=observed_at_utc,
                summary="Unexpected JSON root type (expected JSON object).",
                error_code="NON_OBJECT_JSON",
                redaction_count=redacted_raw.redaction_count,
                redacted_categories=redacted_raw.categories,
            )

        clean_payload, red_count, red_cats = self.redactor.sanitize_mapping(parsed)
        source_ev_id = str(clean_payload.get("event_id") or clean_payload.get("id") or f"line-{self._seq + 1}")
        ev_ts = str(clean_payload.get("timestamp") or observed_at_utc)
        extra_meta: dict[str, Any] = {} if retained else {"display_buffer_truncated": True}

        # Model provenance
        model_val = clean_payload.get("model")
        if isinstance(model_val, str) and model_val.strip():
            self.model = model_val.strip()

        # Native session ID capture & immutability enforcement (ALWAYS active, even when buffer full!)
        seen_native = _extract_native_id(self.coder, clean_payload)
        if seen_native:
            if self.native_session_ref is None:
                self.native_session_ref = seen_native
            elif self.native_session_ref != seen_native:
                return self._emit(
                    event_type="provenance_conflict",
                    source_event_id=source_ev_id,
                    observed_at_utc=ev_ts,
                    summary=(
                        f"Native session identity conflict: expected {self.native_session_ref!r}, "
                        f"stream reported {seen_native!r}."
                    ),
                    requires_user_action=True,
                    error_code="NATIVE_SESSION_MISMATCH",
                    redaction_count=red_count,
                    redacted_categories=red_cats,
                    metadata=extra_meta,
                )

        metrics = _extract_metrics(clean_payload)
        if metrics is not None:
            self.latest_metrics = metrics
        raw_type = str(clean_payload.get("type") or clean_payload.get("event") or "").strip().lower()
        subtype = str(clean_payload.get("subtype") or "").strip().lower()
        message_text = str(
            clean_payload.get("message")
            or clean_payload.get("text")
            or clean_payload.get("delta")
            or clean_payload.get("error")
            or ""
        )
        low_msg = message_text.lower()

        # Classify event type across AGY / Codex / Claude / MCode schemas
        if raw_type in ("system", "session.init", "thread.started", "init", "session_init"):
            return self._emit(
                event_type="session_init",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"{self.coder} native session initialized ({self.native_session_ref or 'unknown'}).",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata={**extra_meta, "subtype": subtype or raw_type},
            )

        if raw_type in ("permission_request", "permission_prompt", "permission.prompt", "approval_required") or any(
            cue in low_msg for cue in _PERMISSION_PROMPT_CUES
        ):
            return self._emit(
                event_type="permission_prompt",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Permission/consent prompt surfaced: {message_text[:160]}",
                requires_user_action=True,
                error_code="PERMISSION_PROMPT_HELD",
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata={**extra_meta, "tool": clean_payload.get("tool")},
            )

        if raw_type in ("auth_expired", "auth.expired", "auth_error") or any(cue in low_msg for cue in _AUTH_EXPIRED_CUES):
            return self._emit(
                event_type="auth_expired",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Authentication expired or rejected: {message_text[:160]}",
                requires_user_action=True,
                error_code="AUTH_EXPIRED",
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata=extra_meta,
            )

        if raw_type in ("quota_exhausted", "quota.exhausted", "rate_limit") or any(cue in low_msg for cue in _QUOTA_EXHAUSTED_CUES):
            return self._emit(
                event_type="quota_exhausted",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Provider quota/rate limit reached: {message_text[:160]}",
                requires_user_action=True,
                error_code="QUOTA_EXHAUSTED",
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata=extra_meta,
            )

        if raw_type in ("checkpoint", "checkpoint_reached"):
            return self._emit(
                event_type="checkpoint_reached",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Safe checkpoint recorded: {message_text[:160]}",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata={**extra_meta, "checkpoint_ref": clean_payload.get("checkpoint_ref")},
            )

        if raw_type in ("result", "turn.completed", "turn_completed", "done"):
            return self._emit(
                event_type="turn_completed",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Model turn completed (scientific acceptance NOT implied): {message_text[:140]}",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata={**extra_meta, "scientific_verdict": "not_assessed"},
            )

        if raw_type in ("error", "provider_error", "turn.failed"):
            code = str(clean_payload.get("code") or "PROVIDER_ERROR")
            return self._emit(
                event_type="provider_error",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Provider error ({code}): {message_text[:160]}",
                requires_user_action=True,
                error_code=code,
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata=extra_meta,
            )

        # Non-critical events are bounded by display buffer retention to keep memory bounded
        if not retained:
            self.total_redactions += red_count
            self.suppressed_non_critical_events += 1
            return None

        if raw_type in ("turn.started", "turn_started"):
            return self._emit(
                event_type="turn_started",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary="Agent turn started.",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
            )

        if raw_type in ("tool_use", "tool_call", "item.started"):
            tool_name = str(clean_payload.get("tool") or clean_payload.get("name") or "unknown_tool")
            return self._emit(
                event_type="tool_call",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Tool invoked: {tool_name}",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata={"tool": tool_name},
            )

        if raw_type in ("tool_result", "item.completed"):
            tool_name = str(clean_payload.get("tool") or clean_payload.get("name") or "tool")
            return self._emit(
                event_type="tool_result",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary=f"Tool completed: {tool_name}",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
                metadata={"tool": tool_name},
            )

        if raw_type in ("usage", "metrics", "metrics_update"):
            return self._emit(
                event_type="metrics_update",
                source_event_id=source_ev_id,
                observed_at_utc=ev_ts,
                summary="Updated context/token metrics.",
                token_metrics=metrics,
                redaction_count=red_count,
                redacted_categories=red_cats,
            )

        # Default assistant/text delta
        return self._emit(
            event_type="message_delta",
            source_event_id=source_ev_id,
            observed_at_utc=ev_ts,
            summary=message_text[:200] if message_text else f"Event {raw_type or 'message'}",
            token_metrics=metrics,
            redaction_count=red_count,
            redacted_categories=red_cats,
        )

    def feed_stderr_line(self, raw_line: str, observed_at_utc: str = "2027-01-01T00:00:00Z") -> Optional[NormalizedEvent]:
        """Redact and parse a stderr diagnostic line, always emitting critical auth/quota/permission cues."""
        stripped = raw_line.strip()
        if not stripped:
            return None

        raw_bytes = stripped.encode("utf-8", errors="replace")
        parse_input = (
            raw_bytes[: self._max_parse_line_bytes].decode("utf-8", errors="ignore")
            if len(raw_bytes) > self._max_parse_line_bytes
            else stripped
        )

        red = self.redactor.redact_text(parse_input)
        retained = self.stderr_buffer.append_line(red.text)
        extra_meta: dict[str, Any] = {} if retained else {"display_buffer_truncated": True}

        low = red.text.lower()
        if any(cue in low for cue in _AUTH_EXPIRED_CUES):
            return self._emit(
                event_type="auth_expired",
                source_event_id=f"stderr-{self._seq + 1}",
                observed_at_utc=observed_at_utc,
                summary=f"stderr auth failure: {red.text[:160]}",
                requires_user_action=True,
                error_code="AUTH_EXPIRED",
                redaction_count=red.redaction_count,
                redacted_categories=red.categories,
                metadata=extra_meta,
            )
        if any(cue in low for cue in _QUOTA_EXHAUSTED_CUES):
            return self._emit(
                event_type="quota_exhausted",
                source_event_id=f"stderr-{self._seq + 1}",
                observed_at_utc=observed_at_utc,
                summary=f"stderr quota exhaustion: {red.text[:160]}",
                requires_user_action=True,
                error_code="QUOTA_EXHAUSTED",
                redaction_count=red.redaction_count,
                redacted_categories=red.categories,
                metadata=extra_meta,
            )
        if any(cue in low for cue in _PERMISSION_PROMPT_CUES):
            return self._emit(
                event_type="permission_prompt",
                source_event_id=f"stderr-{self._seq + 1}",
                observed_at_utc=observed_at_utc,
                summary=f"stderr permission prompt: {red.text[:160]}",
                requires_user_action=True,
                error_code="PERMISSION_PROMPT_HELD",
                redaction_count=red.redaction_count,
                redacted_categories=red.categories,
                metadata=extra_meta,
            )

        if not retained:
            self.total_redactions += red.redaction_count
            self.suppressed_non_critical_events += 1
            return None

        return self._emit(
            event_type="stderr_line",
            source_event_id=f"stderr-{self._seq + 1}",
            observed_at_utc=observed_at_utc,
            summary=red.text[:200],
            redaction_count=red.redaction_count,
            redacted_categories=red.categories,
        )
