"""
v2_observations/contracts.py — Shared observation data contracts, orthogonal
state vocabularies, progress metrics, attribution records, and boundary
redaction/sanitization for RIALU-005 (read-only / dry-run bounded scope).

Zero live network, host, socket, PTY, SSH, or runtime policy imports.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import re
from typing import Any, Optional

OBSERVATION_SCHEMA_VERSION = "1.0"

QUALIFICATION_FIXTURE_VALIDATED = "fixture_validated"
QUALIFICATION_INSTALLED_UNQUALIFIED = "installed_client_unqualified"

CAPABILITY_NAMES: tuple[str, ...] = (
    "discovery",
    "observation",
    "attach",
    "input",
    "launch",
    "resume",
    "stop",
    "result",
    "handover",
)

READ_ONLY_CAPABILITIES: frozenset[str] = frozenset({
    "discovery",
    "observation",
    "result",
    "handover",
})

HELD_CONTROL_CAPABILITIES: frozenset[str] = frozenset({
    "attach",
    "input",
    "launch",
    "resume",
    "stop",
})

CAPABILITY_STATUSES: frozenset[str] = frozenset({
    "supported",
    "degraded_observation",
    "held_proposal_only",
    "unsupported",
    "unknown",
})

VERSION_STATUSES: frozenset[str] = frozenset({
    "supported",
    "unknown_degraded",
    "unsupported",
})

# Distinct first-class operational activity states (never conflated!)
ACTIVITY_STATES: frozenset[str] = frozenset({
    "unknown",
    "stale",
    "idle",
    "waiting",
    "progressing",
    "exited",
})

COVERAGE_STATUSES: frozenset[str] = frozenset({
    "complete",
    "partial",
    "stale",
    "denied",
    "unavailable",
    "incomplete",
    "unknown",
})

ATTRIBUTION_CONFIDENCE_LEVELS: frozenset[str] = frozenset({
    "verified",
    "probable",
    "ambiguous",
    "unknown",
})

PROGRESS_STATUSES: frozenset[str] = frozenset({
    "progressing",
    "stalled",
    "complete",
    "unavailable",
    "unknown",
})

# Keys that must NEVER pass the fixture ingestion boundary or be stored/exported
FORBIDDEN_RAW_KEYS: frozenset[str] = frozenset({
    "raw_terminal_output",
    "terminal_output",
    "terminal_text",
    "pane_text",
    "screen_buffer",
    "stdout",
    "stderr",
    "raw_prompt",
    "prompt",
    "prompt_text",
    "prompts",
    "transcript",
    "raw_transcript",
    "raw_args",
    "argv",
    "cmdline",
    "command_line",
    "env",
    "environment",
    "env_vars",
    "raw_path",
    "raw_paths",
    "host_path",
    "cwd_raw",
    "mount_paths",
    "raw_logs",
    "log_lines",
    "logs",
})

FORBIDDEN_SECRET_KEY_SUBSTRINGS: tuple[str, ...] = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "private_key",
    "credential",
    "bearer",
    "jwt",
    "totp",
    "canary",
)

# Value-level patterns scrubbed if accidentally embedded inside safe string fields
_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"CANARY[_-]?SECRET[A-Za-z0-9_\-:=]*", re.IGNORECASE),
    re.compile(r"\b(?:sk|pk|ghp|gho|ghu|ghs|xoxb|xoxp|AKIA)[A-Za-z0-9_\-]{6,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]{6,}", re.IGNORECASE),
    re.compile(
        r"\b(?:password|passwd|secret|token|api_key|apikey)\s*[:=]\s*\S+",
        re.IGNORECASE,
    ),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
)


class ObservationError(ValueError):
    """Base error for v2_observations contracts and evaluators."""


class ControlExecutionHeldError(PermissionError):
    """Raised whenever a caller attempts direct control execution instead of an inert held proposal."""


class RawCaptureProhibitedError(PermissionError):
    """Raised if an interface explicitly requests raw terminal output or prompt ingestion."""


def opaque_ref(prefix: str, *parts: Any) -> str:
    """Create a deterministic opaque reference from stable identity components."""
    joined = "\x1f".join("" if p is None else str(p) for p in parts)
    digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def scrub_secret_text(text: str) -> tuple[str, bool]:
    """Scrub canary/secret substrings from a safe string label. Returns (cleaned, was_redacted)."""
    cleaned = text
    redacted = False
    for pattern in _SECRET_VALUE_PATTERNS:
        new_text, count = pattern.subn("[REDACTED]", cleaned)
        if count > 0:
            cleaned = new_text
            redacted = True
    return cleaned, redacted


def sanitize_safe_label(raw_label: Optional[str], *, fallback: str = "unlabelled-workload") -> tuple[str, bool]:
    """Produce a safe, bounded, redacted label without paths, arguments, or secrets."""
    if not raw_label or not isinstance(raw_label, str):
        return fallback, False
    cleaned, redacted = scrub_secret_text(raw_label.strip())
    # Strip any leading filesystem path components so raw host paths never leak
    if "/" in cleaned or "\\" in cleaned:
        parts = [p for p in re.split(r"[/\\]+", cleaned) if p]
        cleaned = parts[-1] if parts else fallback
        redacted = True
    # Strip CLI flags/arguments after whitespace if present
    tokens = cleaned.split()
    if len(tokens) > 1 and any(tok.startswith("-") or "=" in tok for tok in tokens[1:]):
        cleaned = tokens[0]
        redacted = True
    cleaned = cleaned[:80].strip()
    if not cleaned:
        return fallback, redacted
    return cleaned, redacted


def redact_boundary_payload(
    data: Any,
    *,
    strict_reject_raw_capture: bool = False,
) -> tuple[Any, list[str]]:
    """Recursively strip forbidden raw/secret fields and scrub secret values at ingestion boundary.

    Returns (sanitized_data, redacted_field_paths).
    Never mutates the caller's input structure.
    """
    redacted_fields: list[str] = []

    def _walk(obj: Any, path: str) -> Any:
        if isinstance(obj, dict):
            out: dict[str, Any] = {}
            for key, value in obj.items():
                key_str = str(key)
                key_lower = key_str.lower()
                child_path = f"{path}.{key_str}"
                if key_lower in FORBIDDEN_RAW_KEYS:
                    if strict_reject_raw_capture:
                        raise RawCaptureProhibitedError(
                            f"Forbidden raw capture field {key_str!r} rejected at {child_path}."
                        )
                    redacted_fields.append(child_path)
                    continue
                if any(sub in key_lower for sub in FORBIDDEN_SECRET_KEY_SUBSTRINGS):
                    redacted_fields.append(child_path)
                    continue
                out[key_str] = _walk(value, child_path)
            return out
        if isinstance(obj, list):
            return [_walk(item, f"{path}[{idx}]") for idx, item in enumerate(obj)]
        if isinstance(obj, tuple):
            return tuple(_walk(item, f"{path}[{idx}]") for idx, item in enumerate(obj))
        if isinstance(obj, str):
            cleaned, changed = scrub_secret_text(obj)
            if changed:
                redacted_fields.append(path)
            return cleaned
        return obj

    sanitized = _walk(data, "$")
    return sanitized, redacted_fields


@dataclass(frozen=True)
class ProgressMetric:
    """Explicit measurable progress representation; never invents percentages.

    Distinguishes:
    - measurable progress (`numerator`, `denominator`, `unit`)
    - explicit estimates (`is_estimate=True`, `estimate_source` required)
    - `stalled` (verified expected checkpoints stopped)
    - `unavailable` / `unknown` (missing progress telemetry — never treated as stalled!)
    """

    status: str = "unknown"
    numerator: Optional[float] = None
    denominator: Optional[float] = None
    unit: Optional[str] = None
    is_estimate: bool = False
    estimate_source: Optional[str] = None
    observed_at_utc: Optional[str] = None
    checkpoint_id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.status not in PROGRESS_STATUSES:
            raise ObservationError(f"Invalid progress status: {self.status!r}")
        if self.is_estimate and not self.estimate_source:
            raise ObservationError("Estimated progress must specify estimate_source.")
        if self.denominator is not None and self.denominator < 0:
            raise ObservationError("Progress denominator cannot be negative.")
        if self.numerator is not None and self.numerator < 0:
            raise ObservationError("Progress numerator cannot be negative.")

    def format_display(self) -> str:
        """Render measurable progress with numerator/denominator/unit and explicit estimate label."""
        if self.status in {"unavailable", "unknown"} or (
            self.numerator is None and self.denominator is None
        ):
            return f"progress {self.status}"
        num_str = _fmt_number(self.numerator) if self.numerator is not None else "?"
        den_str = _fmt_number(self.denominator) if self.denominator is not None else "?"
        unit_part = f" {self.unit}" if self.unit else ""
        prefix = "~" if self.is_estimate else ""
        est_suffix = f" (estimate: {self.estimate_source})" if self.is_estimate else ""
        return f"{prefix}{num_str}/{den_str}{unit_part}{est_suffix}"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["display"] = self.format_display()
        return d


def _fmt_number(val: float) -> str:
    if float(val).is_integer():
        return str(int(val))
    return f"{val:.2f}".rstrip("0").rstrip(".")


@dataclass(frozen=True)
class RepoProvenance:
    """Verified repository, revision, branch, and worktree provenance.

    Only populated when supported by evidence; never carries unverified raw host paths.
    """

    repository_full_name: Optional[str] = None
    revision_sha: Optional[str] = None
    branch_name: Optional[str] = None
    worktree_uid: Optional[str] = None
    worktree_label: Optional[str] = None
    verified: bool = False
    provenance_source: str = "unverified"
    uncertainty_reason: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AttributionRecord:
    """Evidence-backed workload/session attribution with explicit confidence and uncertainty.

    Invariant: NEVER infer ownership from a slug or working directory alone.
    """

    project_uid: Optional[str] = None
    run_uid: Optional[str] = None
    attempt_uid: Optional[str] = None
    session_uid: Optional[str] = None
    launcher_ref: Optional[str] = None
    confidence: str = "unknown"
    evidence_basis: tuple[str, ...] = ()
    uncertainty_notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.confidence not in ATTRIBUTION_CONFIDENCE_LEVELS:
            raise ObservationError(f"Invalid attribution confidence: {self.confidence!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_uid": self.project_uid,
            "run_uid": self.run_uid,
            "attempt_uid": self.attempt_uid,
            "session_uid": self.session_uid,
            "launcher_ref": self.launcher_ref,
            "confidence": self.confidence,
            "evidence_basis": list(self.evidence_basis),
            "uncertainty_notes": list(self.uncertainty_notes),
        }


WEAK_ATTRIBUTION_SIGNALS: frozenset[str] = frozenset({
    "slug_only",
    "cwd_only",
    "working_directory_only",
    "terminal_name_only",
    "pid_only",
})


def evaluate_attribution(
    *,
    project_uid: Optional[str] = None,
    run_uid: Optional[str] = None,
    attempt_uid: Optional[str] = None,
    session_uid: Optional[str] = None,
    launcher_ref: Optional[str] = None,
    evidence_basis: tuple[str, ...] | list[str] = (),
    ambiguous_candidates: tuple[str, ...] | list[str] = (),
) -> AttributionRecord:
    """Build an AttributionRecord enforcing that slug/cwd/PID alone NEVER confers verified ownership."""
    basis = tuple(str(e) for e in evidence_basis if e)
    candidates = tuple(str(c) for c in ambiguous_candidates if c)

    if candidates and len(candidates) > 1:
        return AttributionRecord(
            project_uid=None,
            run_uid=None,
            attempt_uid=None,
            session_uid=None,
            launcher_ref=launcher_ref,
            confidence="ambiguous",
            evidence_basis=basis,
            uncertainty_notes=(
                f"Ambiguous attribution across {len(candidates)} candidate identities; ownership not inferred.",
            ),
        )

    strong_signals = [b for b in basis if b not in WEAK_ATTRIBUTION_SIGNALS]
    if not strong_signals:
        notes: list[str] = []
        if basis:
            notes.append(
                f"Weak signal(s) only ({', '.join(basis)}); ownership cannot be inferred from slug, working directory, or PID alone."
            )
        else:
            notes.append("No supporting attribution evidence recorded.")
        return AttributionRecord(
            project_uid=None,
            run_uid=None,
            attempt_uid=None,
            session_uid=None,
            launcher_ref=launcher_ref,
            confidence="unknown",
            evidence_basis=basis,
            uncertainty_notes=tuple(notes),
        )

    verified_markers = {
        "signed_run_envelope",
        "v2_session_record",
        "verified_repo_and_worktree",
        "worker_attested_session",
        "container_label_run_uid",
        "launcher_session_link",
    }
    confidence = "verified" if any(s in verified_markers for s in strong_signals) else "probable"
    notes_out = () if confidence == "verified" else ("Attribution supported by partial evidence; not fully attested.",)
    return AttributionRecord(
        project_uid=project_uid,
        run_uid=run_uid,
        attempt_uid=attempt_uid,
        session_uid=session_uid,
        launcher_ref=launcher_ref,
        confidence=confidence,
        evidence_basis=basis,
        uncertainty_notes=notes_out,
    )


@dataclass(frozen=True)
class ProcessGenerationIdentity:
    """Stable host process generation identity resilient to PID reuse and reboots."""

    machine_uid: str
    machine_alias: str
    host_boot_id: str
    pid: int
    process_start_time_utc: str

    @property
    def process_generation(self) -> str:
        return opaque_ref(
            "pgen",
            self.machine_uid,
            self.host_boot_id,
            self.pid,
            self.process_start_time_utc,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "machine_uid": self.machine_uid,
            "machine_alias": self.machine_alias,
            "host_boot_id": self.host_boot_id,
            "pid": self.pid,
            "process_start_time_utc": self.process_start_time_utc,
            "process_generation": self.process_generation,
        }


@dataclass(frozen=True)
class AdapterCapabilityDeclaration:
    """Per-capability contract entry separating read-only observation from held proposals."""

    capability: str
    status: str
    execution_mode: str
    notes: str = ""

    def __post_init__(self) -> None:
        if self.capability not in CAPABILITY_NAMES:
            raise ObservationError(f"Unknown capability name: {self.capability!r}")
        if self.status not in CAPABILITY_STATUSES:
            raise ObservationError(f"Unknown capability status: {self.status!r}")
        # Hard Wave 7 guardrail: control capabilities can NEVER be live-executable
        if self.capability in HELD_CONTROL_CAPABILITIES and self.execution_mode not in {
            "held_proposal_only",
            "unsupported",
            "unknown",
        }:
            raise ControlExecutionHeldError(
                f"Capability {self.capability!r} must remain held_proposal_only/unsupported in Wave 7."
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AdapterVersionProfile:
    """Versioned contract declaration returned by every adapter."""

    adapter_id: str
    display_name: str
    vendor: str
    declared_version: Optional[str]
    supported_versions: tuple[str, ...]
    version_status: str
    qualification_scope: str
    installed_client_qualified: bool
    telemetry_mechanism: str
    capabilities: dict[str, AdapterCapabilityDeclaration]
    degradation_reason: Optional[str] = None
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.version_status not in VERSION_STATUSES:
            raise ObservationError(f"Invalid version_status: {self.version_status!r}")
        if self.installed_client_qualified:
            raise ObservationError(
                "Offline fixture adapters cannot claim installed_client_qualified=True."
            )
        missing = set(CAPABILITY_NAMES) - set(self.capabilities.keys())
        if missing:
            raise ObservationError(f"Adapter profile missing capabilities: {sorted(missing)}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "adapter_id": self.adapter_id,
            "display_name": self.display_name,
            "vendor": self.vendor,
            "declared_version": self.declared_version,
            "supported_versions": list(self.supported_versions),
            "version_status": self.version_status,
            "qualification_scope": self.qualification_scope,
            "installed_client_qualified": self.installed_client_qualified,
            "telemetry_mechanism": self.telemetry_mechanism,
            "capabilities": {k: v.to_dict() for k, v in self.capabilities.items()},
            "degradation_reason": self.degradation_reason,
            "notes": list(self.notes),
        }
