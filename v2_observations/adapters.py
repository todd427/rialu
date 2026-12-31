"""
v2_observations/adapters.py — Versioned coding-agent adapter registry and
fixture-only observation adapters for RIALU-005 (G1).

Covers:
1. Google Antigravity (AGY) — structured workspace envelope & checkpoint events
2. OpenAI Codex — structured JSONL turn/item summaries (turn end != scientific success)
3. Anthropic Claude Code — supported hook metadata (PreToolUse/Notification/Stop)
4. MiniMax MCode — structured task-frame telemetry with explicit step/token estimates
5. Example Fifth Adapter (`example_fifth_agent`) — registered through the exact
   same public `AdapterRegistry.register()` interface with zero core changes.

Strict Wave 7 guardrails:
- Fixture / local snapshot inputs ONLY (zero installed-client probes, zero live hooks).
- Fixture validation explicitly labelled separately from installed-client qualification.
- Unknown versions degrade to labelled observation-only or unsupported.
- Control capabilities (attach, input, launch, resume, stop) remain held_proposal_only
  or unsupported; direct control execution raises ControlExecutionHeldError.
- Raw terminal output, prompts, transcripts, env vars, and canary secrets are
  stripped/redacted at the fixture ingestion boundary.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from slugs import normalize_utc
from v2_observations.contracts import (
    ACTIVITY_STATES,
    AdapterCapabilityDeclaration,
    AdapterVersionProfile,
    AttributionRecord,
    CAPABILITY_NAMES,
    ControlExecutionHeldError,
    HELD_CONTROL_CAPABILITIES,
    OBSERVATION_SCHEMA_VERSION,
    ObservationError,
    ProcessGenerationIdentity,
    ProgressMetric,
    QUALIFICATION_FIXTURE_VALIDATED,
    RepoProvenance,
    evaluate_attribution,
    opaque_ref,
    redact_boundary_payload,
    sanitize_safe_label,
)
from v2_records.transitions import (
    EXECUTION_STATES,
    OBSERVED_LIVENESS_STATES,
    SCIENTIFIC_VERDICTS,
)


@dataclass(frozen=True)
class NormalizedSessionObservation:
    """Normalized, redacted observation emitted by any versioned adapter."""

    adapter_id: str
    adapter_version: Optional[str]
    version_status: str
    qualification_scope: str
    telemetry_mechanism: str
    session_key: str
    terminal_name: str
    session_mode: str  # "managed" | "external_view_only"
    process_identity: ProcessGenerationIdentity
    observed_liveness: str
    activity_state: str
    waiting_for_input: Optional[bool]
    wait_reason: Optional[str]
    terminal_activity_at_utc: Optional[str]
    progress: ProgressMetric
    execution_state: str
    scientific_verdict: str
    model_turn_ended: bool
    attribution: AttributionRecord
    repo_provenance: Optional[RepoProvenance]
    observed_at_utc: str
    source: str
    coverage_status: str
    safe_summary: str
    redacted_fields: tuple[str, ...] = ()
    uncertainty_notes: tuple[str, ...] = ()
    vendor_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.session_mode not in {"managed", "external_view_only"}:
            raise ObservationError(f"Invalid session_mode: {self.session_mode!r}")
        if self.observed_liveness not in OBSERVED_LIVENESS_STATES:
            raise ObservationError(f"Invalid observed_liveness: {self.observed_liveness!r}")
        if self.activity_state not in ACTIVITY_STATES:
            raise ObservationError(f"Invalid activity_state: {self.activity_state!r}")
        if self.execution_state not in EXECUTION_STATES:
            raise ObservationError(f"Invalid execution_state: {self.execution_state!r}")
        if self.scientific_verdict not in SCIENTIFIC_VERDICTS:
            raise ObservationError(f"Invalid scientific_verdict: {self.scientific_verdict!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": OBSERVATION_SCHEMA_VERSION,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "version_status": self.version_status,
            "qualification_scope": self.qualification_scope,
            "telemetry_mechanism": self.telemetry_mechanism,
            "session_key": self.session_key,
            "terminal_name": self.terminal_name,
            "session_mode": self.session_mode,
            "process_identity": self.process_identity.to_dict(),
            "observed_liveness": self.observed_liveness,
            "activity_state": self.activity_state,
            "waiting_for_input": self.waiting_for_input,
            "wait_reason": self.wait_reason,
            "terminal_activity_at_utc": self.terminal_activity_at_utc,
            "progress": self.progress.to_dict(),
            "execution_state": self.execution_state,
            "scientific_verdict": self.scientific_verdict,
            "model_turn_ended": self.model_turn_ended,
            "attribution": self.attribution.to_dict(),
            "repo_provenance": self.repo_provenance.to_dict() if self.repo_provenance else None,
            "observed_at_utc": self.observed_at_utc,
            "source": self.source,
            "coverage_status": self.coverage_status,
            "safe_summary": self.safe_summary,
            "redacted_fields": list(self.redacted_fields),
            "uncertainty_notes": list(self.uncertainty_notes),
            "vendor_metadata": dict(self.vendor_metadata),
        }


@dataclass(frozen=True)
class AdapterObservationBatch:
    """Batch of normalized session observations parsed from a fixture snapshot."""

    profile: AdapterVersionProfile
    machine_uid: str
    machine_alias: str
    host_boot_id: str
    observed_at_utc: str
    source: str
    coverage_status: str
    explicit_empty: bool
    observations: tuple[NormalizedSessionObservation, ...]
    redacted_fields: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": OBSERVATION_SCHEMA_VERSION,
            "profile": self.profile.to_dict(),
            "machine_uid": self.machine_uid,
            "machine_alias": self.machine_alias,
            "host_boot_id": self.host_boot_id,
            "observed_at_utc": self.observed_at_utc,
            "source": self.source,
            "coverage_status": self.coverage_status,
            "explicit_empty": self.explicit_empty,
            "observations": [o.to_dict() for o in self.observations],
            "redacted_fields": list(self.redacted_fields),
            "warnings": list(self.warnings),
        }


def _degraded_observation_capabilities(
    reason: str,
    *,
    unsupported: bool = False,
) -> dict[str, AdapterCapabilityDeclaration]:
    """Build safe capability map for unknown (degraded observation) or unsupported versions."""
    caps: dict[str, AdapterCapabilityDeclaration] = {}
    for cap in CAPABILITY_NAMES:
        if unsupported:
            caps[cap] = AdapterCapabilityDeclaration(
                capability=cap,
                status="unsupported",
                execution_mode="unsupported",
                notes=reason,
            )
        elif cap in {"discovery", "observation"}:
            caps[cap] = AdapterCapabilityDeclaration(
                capability=cap,
                status="degraded_observation",
                execution_mode="observation_only",
                notes=f"Labelled degraded observation: {reason}",
            )
        elif cap in HELD_CONTROL_CAPABILITIES:
            caps[cap] = AdapterCapabilityDeclaration(
                capability=cap,
                status="unsupported",
                execution_mode="unsupported",
                notes=f"Disabled for unknown version ({reason}); control remains held.",
            )
        else:
            caps[cap] = AdapterCapabilityDeclaration(
                capability=cap,
                status="unknown",
                execution_mode="unknown",
                notes=f"Unverified for unknown version ({reason}).",
            )
    return caps


def _build_repo_provenance(raw: Optional[dict[str, Any]]) -> Optional[RepoProvenance]:
    if not isinstance(raw, dict):
        return None
    repo_name = raw.get("repository_full_name")
    rev = raw.get("revision_sha")
    branch = raw.get("branch_name")
    wt_uid = raw.get("worktree_uid")
    wt_label, _ = sanitize_safe_label(raw.get("worktree_label"), fallback="unlabelled-worktree") if raw.get("worktree_label") else (None, False)
    verified = bool(raw.get("verified", False) and repo_name and rev)
    source = str(raw.get("provenance_source") or ("git_head_attested" if verified else "unverified"))
    uncertainty = None if verified else (raw.get("uncertainty_reason") or "Repository revision not independently verified.")
    return RepoProvenance(
        repository_full_name=str(repo_name) if repo_name else None,
        revision_sha=str(rev) if rev else None,
        branch_name=str(branch) if branch else None,
        worktree_uid=str(wt_uid) if wt_uid else None,
        worktree_label=wt_label,
        verified=verified,
        provenance_source=source,
        uncertainty_reason=uncertainty,
    )


def _unique_terminal_name(
    adapter_id: str,
    machine_alias: str,
    raw_terminal: Optional[str],
    pgen: str,
) -> str:
    """Guarantee unique, sanitized terminal names across concurrent runs/sessions."""
    if raw_terminal and isinstance(raw_terminal, str):
        base, _ = sanitize_safe_label(raw_terminal, fallback="term")
        if pgen[-6:] in base:
            return base
        return f"{base}-{pgen[-6:]}"
    return f"{adapter_id}-{machine_alias}-{pgen[-8:]}"


class ObservationAdapter(ABC):
    """Public contract for all coding-agent observation adapters (built-in or extensible)."""

    adapter_id: str
    display_name: str
    vendor: str
    supported_versions: tuple[str, ...]
    unsupported_versions: tuple[str, ...] = ()
    telemetry_mechanism: str

    @abstractmethod
    def _supported_capabilities(self, version: str) -> dict[str, AdapterCapabilityDeclaration]:
        """Return vendor-specific capability declarations for a supported version."""

    @abstractmethod
    def _parse_vendor_record(
        self,
        record: dict[str, Any],
        *,
        profile: AdapterVersionProfile,
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        snapshot_observed_at_utc: str,
        source: str,
        coverage_status: str,
        redacted_fields: tuple[str, ...],
    ) -> NormalizedSessionObservation:
        """Translate one already-redacted vendor fixture record into a NormalizedSessionObservation."""

    def inspect_version(self, version: Optional[str]) -> AdapterVersionProfile:
        """Inspect adapter version -> supported, unknown_degraded, or unsupported."""
        if version is None or not str(version).strip():
            reason = "No adapter version reported; degraded to labelled observation-only."
            return AdapterVersionProfile(
                adapter_id=self.adapter_id,
                display_name=self.display_name,
                vendor=self.vendor,
                declared_version=None,
                supported_versions=self.supported_versions,
                version_status="unknown_degraded",
                qualification_scope=QUALIFICATION_FIXTURE_VALIDATED,
                installed_client_qualified=False,
                telemetry_mechanism=f"{self.telemetry_mechanism}:degraded",
                capabilities=_degraded_observation_capabilities(reason, unsupported=False),
                degradation_reason=reason,
                notes=("Fixture-validated contract only; installed client not qualified.",),
            )

        ver = str(version).strip()
        if ver in self.unsupported_versions:
            reason = f"Adapter version {ver!r} is explicitly unsupported for {self.adapter_id}."
            return AdapterVersionProfile(
                adapter_id=self.adapter_id,
                display_name=self.display_name,
                vendor=self.vendor,
                declared_version=ver,
                supported_versions=self.supported_versions,
                version_status="unsupported",
                qualification_scope=QUALIFICATION_FIXTURE_VALIDATED,
                installed_client_qualified=False,
                telemetry_mechanism="unsupported",
                capabilities=_degraded_observation_capabilities(reason, unsupported=True),
                degradation_reason=reason,
                notes=("Unsupported version refuses observation parsing to avoid silent misattribution.",),
            )

        if ver in self.supported_versions:
            return AdapterVersionProfile(
                adapter_id=self.adapter_id,
                display_name=self.display_name,
                vendor=self.vendor,
                declared_version=ver,
                supported_versions=self.supported_versions,
                version_status="supported",
                qualification_scope=QUALIFICATION_FIXTURE_VALIDATED,
                installed_client_qualified=False,
                telemetry_mechanism=self.telemetry_mechanism,
                capabilities=self._supported_capabilities(ver),
                degradation_reason=None,
                notes=(
                    "Fixture-validated contract only; installed-client qualification deferred.",
                    "All control capabilities remain inert held proposals in Wave 7.",
                ),
            )

        reason = (
            f"Unrecognised {self.adapter_id} version {ver!r} (supported: {', '.join(self.supported_versions)}); "
            "degraded to labelled observation-only."
        )
        return AdapterVersionProfile(
            adapter_id=self.adapter_id,
            display_name=self.display_name,
            vendor=self.vendor,
            declared_version=ver,
            supported_versions=self.supported_versions,
            version_status="unknown_degraded",
            qualification_scope=QUALIFICATION_FIXTURE_VALIDATED,
            installed_client_qualified=False,
            telemetry_mechanism=f"{self.telemetry_mechanism}:degraded",
            capabilities=_degraded_observation_capabilities(reason, unsupported=False),
            degradation_reason=reason,
            notes=("Degraded observation preserves safe liveness without claiming full event parity.",),
        )

    def parse_fixture_snapshot(
        self,
        snapshot: dict[str, Any],
        *,
        version: Optional[str] = None,
    ) -> AdapterObservationBatch:
        """Parse a synthetic/local fixture snapshot with mandatory boundary redaction."""
        if not isinstance(snapshot, dict):
            raise ObservationError("Fixture snapshot must be a dict.")

        sanitized, redacted_paths = redact_boundary_payload(snapshot)
        declared_version = version if version is not None else sanitized.get("adapter_version")
        profile = self.inspect_version(declared_version)

        machine_uid = str(sanitized.get("machine_uid") or "")
        machine_alias = str(sanitized.get("machine_alias") or "synth-unknown-host")
        host_boot_id = str(sanitized.get("host_boot_id") or "boot-unknown")
        if not machine_uid:
            raise ObservationError("Fixture snapshot requires machine_uid.")

        observed_at_utc = normalize_utc(sanitized.get("observed_at_utc"))
        if observed_at_utc is None:
            raise ObservationError("Fixture snapshot requires valid observed_at_utc.")

        source = str(sanitized.get("source") or f"fixture:{self.adapter_id}")
        coverage_status = str(sanitized.get("coverage_status") or "complete")

        warnings: list[str] = []
        if profile.version_status == "unsupported":
            warnings.append(profile.degradation_reason or "Unsupported adapter version.")
            return AdapterObservationBatch(
                profile=profile,
                machine_uid=machine_uid,
                machine_alias=machine_alias,
                host_boot_id=host_boot_id,
                observed_at_utc=observed_at_utc,
                source=source,
                coverage_status="unavailable",
                explicit_empty=False,
                observations=(),
                redacted_fields=tuple(redacted_paths),
                warnings=tuple(warnings),
            )

        if profile.version_status == "unknown_degraded":
            warnings.append(profile.degradation_reason or "Unknown adapter version degraded.")

        raw_records = sanitized.get("sessions")
        if raw_records is None:
            raw_records = []
        if not isinstance(raw_records, list):
            raise ObservationError("Fixture snapshot 'sessions' must be a list.")

        explicit_empty = ("sessions" in sanitized) and (len(raw_records) == 0)
        observations: list[NormalizedSessionObservation] = []
        for rec in raw_records:
            if not isinstance(rec, dict):
                raise ObservationError("Each session record in fixture snapshot must be a dict.")
            obs = self._parse_vendor_record(
                rec,
                profile=profile,
                machine_uid=machine_uid,
                machine_alias=machine_alias,
                host_boot_id=host_boot_id,
                snapshot_observed_at_utc=observed_at_utc,
                source=source,
                coverage_status=coverage_status,
                redacted_fields=tuple(redacted_paths),
            )
            observations.append(obs)

        return AdapterObservationBatch(
            profile=profile,
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            observed_at_utc=observed_at_utc,
            source=source,
            coverage_status=coverage_status,
            explicit_empty=explicit_empty,
            observations=tuple(observations),
            redacted_fields=tuple(redacted_paths),
            warnings=tuple(warnings),
        )

    def build_held_control_proposal_spec(
        self,
        *,
        action: str,
        version: Optional[str],
        target_session_uid: Optional[str] = None,
        target_run_uid: Optional[str] = None,
        reason: str = "operator_proposed",
    ) -> dict[str, Any]:
        """Build an inert held control proposal specification (NEVER executes)."""
        if action not in HELD_CONTROL_CAPABILITIES:
            raise ObservationError(
                f"Action {action!r} is not a held control capability ({sorted(HELD_CONTROL_CAPABILITIES)})."
            )
        profile = self.inspect_version(version)
        cap_decl = profile.capabilities[action]
        return {
            "schema_version": OBSERVATION_SCHEMA_VERSION,
            "adapter_id": self.adapter_id,
            "adapter_version": profile.declared_version,
            "version_status": profile.version_status,
            "requested_action": action,
            "capability_status": cap_decl.status,
            "execution_mode": "held_proposal_only",
            "authority_conferred": 0,
            "target_session_uid": target_session_uid,
            "target_run_uid": target_run_uid,
            "reason": sanitize_safe_label(reason, fallback="operator_proposed")[0],
            "note": "Inert proposal only; private authority integration is held in Wave 7.",
        }

    def execute_control(self, action: str, **_kwargs: Any) -> None:
        """Fail-closed guard: direct control execution is strictly prohibited."""
        raise ControlExecutionHeldError(
            f"Direct control execution ({self.adapter_id}.{action}) is prohibited in Wave 7; "
            "create an inert held job proposal instead."
        )


def _common_process_and_attribution(
    record: dict[str, Any],
    *,
    adapter_id: str,
    machine_uid: str,
    machine_alias: str,
    host_boot_id: str,
    snapshot_observed_at_utc: str,
) -> tuple[ProcessGenerationIdentity, AttributionRecord, Optional[RepoProvenance], str, str]:
    pid = int(record.get("pid", 0))
    if pid <= 0:
        raise ObservationError(f"{adapter_id} session record requires positive integer pid.")
    proc_start = normalize_utc(record.get("process_start_time_utc"))
    if proc_start is None:
        raise ObservationError(f"{adapter_id} session record requires process_start_time_utc.")

    proc_id = ProcessGenerationIdentity(
        machine_uid=machine_uid,
        machine_alias=machine_alias,
        host_boot_id=str(record.get("host_boot_id") or host_boot_id),
        pid=pid,
        process_start_time_utc=proc_start,
    )
    attr = evaluate_attribution(
        project_uid=record.get("project_uid"),
        run_uid=record.get("run_uid"),
        attempt_uid=record.get("attempt_uid"),
        session_uid=record.get("session_uid"),
        launcher_ref=record.get("launcher_ref"),
        evidence_basis=record.get("attribution_evidence") or (),
        ambiguous_candidates=record.get("ambiguous_candidates") or (),
    )
    repo_prov = _build_repo_provenance(record.get("repo_provenance"))
    term_name = _unique_terminal_name(
        adapter_id,
        machine_alias,
        record.get("terminal_name"),
        proc_id.process_generation,
    )
    rec_obs_utc = normalize_utc(record.get("observed_at_utc")) or snapshot_observed_at_utc
    return proc_id, attr, repo_prov, term_name, rec_obs_utc


def _build_progress(raw: Any, default_ts: str) -> ProgressMetric:
    if not isinstance(raw, dict):
        return ProgressMetric(status="unknown", observed_at_utc=default_ts)
    return ProgressMetric(
        status=str(raw.get("status") or "unknown"),
        numerator=float(raw["numerator"]) if raw.get("numerator") is not None else None,
        denominator=float(raw["denominator"]) if raw.get("denominator") is not None else None,
        unit=str(raw["unit"]) if raw.get("unit") else None,
        is_estimate=bool(raw.get("is_estimate", False)),
        estimate_source=str(raw["estimate_source"]) if raw.get("estimate_source") else None,
        observed_at_utc=normalize_utc(raw.get("observed_at_utc")) or default_ts,
        checkpoint_id=str(raw["checkpoint_id"]) if raw.get("checkpoint_id") else None,
    )


# ── 1. Google Antigravity (AGY) Adapter ──────────────────────────────────────


class AntigravityAdapter(ObservationAdapter):
    """Google Antigravity (AGY) versioned fixture adapter.

    Vendor model: structured workspace event envelopes with explicit checkpoint
    steps, gate tracking, and optional handover manifests.
    """

    adapter_id = "agy"
    display_name = "Google Antigravity (AGY)"
    vendor = "Google"
    supported_versions = ("1.0", "1.1", "2.0")
    unsupported_versions = ("0.1", "0.2")
    telemetry_mechanism = "agy_structured_workspace_envelope_v1"

    def _supported_capabilities(self, version: str) -> dict[str, AdapterCapabilityDeclaration]:
        return {
            "discovery": AdapterCapabilityDeclaration("discovery", "supported", "observation_only", "Fixture workspace manifest discovery."),
            "observation": AdapterCapabilityDeclaration("observation", "supported", "observation_only", f"Structured AGY v{version} state/checkpoint events."),
            "attach": AdapterCapabilityDeclaration("attach", "held_proposal_only", "held_proposal_only", "Inert held proposal; private control required."),
            "input": AdapterCapabilityDeclaration("input", "held_proposal_only", "held_proposal_only", "Inert held proposal; never injects live keystrokes."),
            "launch": AdapterCapabilityDeclaration("launch", "held_proposal_only", "held_proposal_only", "Inert held proposal via Timire queue."),
            "resume": AdapterCapabilityDeclaration("resume", "held_proposal_only", "held_proposal_only", "Inert held proposal from AGY checkpoint."),
            "stop": AdapterCapabilityDeclaration("stop", "held_proposal_only", "held_proposal_only", "Inert held proposal; no live stop."),
            "result": AdapterCapabilityDeclaration("result", "supported", "observation_only", "Reads structured artifact/verdict summary refs."),
            "handover": AdapterCapabilityDeclaration("handover", "supported", "observation_only", "Emits scoped AGY checkpoint & outstanding gates."),
        }

    def _parse_vendor_record(
        self,
        record: dict[str, Any],
        *,
        profile: AdapterVersionProfile,
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        snapshot_observed_at_utc: str,
        source: str,
        coverage_status: str,
        redacted_fields: tuple[str, ...],
    ) -> NormalizedSessionObservation:
        proc_id, attr, repo_prov, term_name, obs_utc = _common_process_and_attribution(
            record,
            adapter_id=self.adapter_id,
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            snapshot_observed_at_utc=snapshot_observed_at_utc,
        )
        envelope = record.get("agy_envelope") if isinstance(record.get("agy_envelope"), dict) else {}
        phase = str(envelope.get("phase") or record.get("phase") or "unknown")
        waiting = envelope.get("awaiting_owner_input")
        if waiting is None:
            waiting = record.get("waiting_for_input")
        wait_reason = envelope.get("wait_reason") or record.get("wait_reason")
        model_turn_ended = bool(envelope.get("turn_finished", record.get("model_turn_ended", False)))

        liveness = str(record.get("observed_liveness") or ("exited" if phase == "exited" else "alive"))
        if profile.version_status == "unknown_degraded":
            activity = "unknown" if record.get("activity_state") is None else str(record["activity_state"])
            progress = ProgressMetric(status="unknown", observed_at_utc=obs_utc)
        else:
            if record.get("activity_state"):
                activity = str(record["activity_state"])
            elif liveness == "exited":
                activity = "exited"
            elif liveness == "stale":
                activity = "stale"
            elif waiting is True:
                activity = "waiting"
            elif phase in {"executing", "verifying", "progressing"}:
                activity = "progressing"
            elif phase in {"idle", "paused"}:
                activity = "idle"
            else:
                activity = "unknown"
            progress = _build_progress(envelope.get("progress") or record.get("progress"), obs_utc)

        # Scientific verdict NEVER inferred solely from model_turn_ended
        exec_state = str(record.get("execution_state") or ("running" if liveness == "alive" else "unknown"))
        sci_verdict = str(record.get("scientific_verdict") or "pending")
        summary, _ = sanitize_safe_label(
            record.get("safe_summary") or f"agy:{phase}",
            fallback="agy-session",
        )
        uncertainty = list(attr.uncertainty_notes)
        if profile.version_status == "unknown_degraded":
            uncertainty.append("Unknown AGY version degraded to labelled observation-only.")
        if model_turn_ended and sci_verdict == "pending":
            uncertainty.append("Model turn ended; scientific verdict remains pending report verification.")

        return NormalizedSessionObservation(
            adapter_id=self.adapter_id,
            adapter_version=profile.declared_version,
            version_status=profile.version_status,
            qualification_scope=profile.qualification_scope,
            telemetry_mechanism=profile.telemetry_mechanism,
            session_key=str(record.get("session_key") or opaque_ref("agy", proc_id.process_generation)),
            terminal_name=term_name,
            session_mode=str(record.get("session_mode") or "managed"),
            process_identity=proc_id,
            observed_liveness=liveness,
            activity_state=activity,
            waiting_for_input=bool(waiting) if waiting is not None else None,
            wait_reason=str(wait_reason) if wait_reason else None,
            terminal_activity_at_utc=normalize_utc(record.get("terminal_activity_at_utc")),
            progress=progress,
            execution_state=exec_state,
            scientific_verdict=sci_verdict,
            model_turn_ended=model_turn_ended,
            attribution=attr,
            repo_provenance=repo_prov,
            observed_at_utc=obs_utc,
            source=source,
            coverage_status=coverage_status,
            safe_summary=summary,
            redacted_fields=redacted_fields,
            uncertainty_notes=tuple(uncertainty),
            vendor_metadata={
                "agy_phase": phase,
                "agy_checkpoint_ref": envelope.get("checkpoint_ref"),
                "agy_workspace_mode": envelope.get("workspace_mode", "isolated_worktree"),
            },
        )


# ── 2. OpenAI Codex Adapter ──────────────────────────────────────────────────


class CodexAdapter(ObservationAdapter):
    """OpenAI Codex versioned fixture adapter.

    Vendor model: structured JSONL turn/item summaries. Codex does NOT support
    interactive attach in this contract; turn completion never implies scientific pass.
    """

    adapter_id = "codex"
    display_name = "OpenAI Codex"
    vendor = "OpenAI"
    supported_versions = ("0.40", "0.41", "1.0")
    unsupported_versions = ("0.10",)
    telemetry_mechanism = "codex_jsonl_turn_summary_v1"

    def _supported_capabilities(self, version: str) -> dict[str, AdapterCapabilityDeclaration]:
        return {
            "discovery": AdapterCapabilityDeclaration("discovery", "supported", "observation_only", "Fixture Codex rollout summary discovery."),
            "observation": AdapterCapabilityDeclaration("observation", "supported", "observation_only", f"Structured Codex v{version} JSONL turn/tool metadata."),
            "attach": AdapterCapabilityDeclaration("attach", "unsupported", "unsupported", "Codex headless turn model does not expose live PTY attach."),
            "input": AdapterCapabilityDeclaration("input", "held_proposal_only", "held_proposal_only", "Follow-up turn input held as inert proposal."),
            "launch": AdapterCapabilityDeclaration("launch", "held_proposal_only", "held_proposal_only", "Inert held proposal via Timire queue."),
            "resume": AdapterCapabilityDeclaration("resume", "held_proposal_only", "held_proposal_only", "Inert held proposal referencing rollout_id."),
            "stop": AdapterCapabilityDeclaration("stop", "held_proposal_only", "held_proposal_only", "Inert held proposal; no live termination."),
            "result": AdapterCapabilityDeclaration("result", "supported", "observation_only", "Structured final item summary; turn end != scientific pass."),
            "handover": AdapterCapabilityDeclaration("handover", "supported", "observation_only", "Accepts/emits scoped handover checkpoints."),
        }

    def _parse_vendor_record(
        self,
        record: dict[str, Any],
        *,
        profile: AdapterVersionProfile,
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        snapshot_observed_at_utc: str,
        source: str,
        coverage_status: str,
        redacted_fields: tuple[str, ...],
    ) -> NormalizedSessionObservation:
        proc_id, attr, repo_prov, term_name, obs_utc = _common_process_and_attribution(
            record,
            adapter_id=self.adapter_id,
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            snapshot_observed_at_utc=snapshot_observed_at_utc,
        )
        turn = record.get("codex_turn") if isinstance(record.get("codex_turn"), dict) else {}
        turn_status = str(turn.get("turn_status") or record.get("turn_status") or "unknown")
        waiting = turn.get("awaiting_approval")
        if waiting is None:
            waiting = record.get("waiting_for_input")
        model_turn_ended = bool(turn_status == "turn_completed" or record.get("model_turn_ended", False))
        liveness = str(record.get("observed_liveness") or ("exited" if turn_status == "process_exited" else "alive"))

        if profile.version_status == "unknown_degraded":
            activity = "unknown"
            progress = ProgressMetric(status="unknown", observed_at_utc=obs_utc)
        else:
            if record.get("activity_state"):
                activity = str(record["activity_state"])
            elif liveness == "exited":
                activity = "exited"
            elif liveness == "stale":
                activity = "stale"
            elif waiting is True:
                activity = "waiting"
            elif turn_status in {"streaming_tool_calls", "running_tests", "in_turn"}:
                activity = "progressing"
            elif turn_status in {"turn_completed", "idle"}:
                activity = "idle"
            else:
                activity = "unknown"
            progress = _build_progress(turn.get("progress") or record.get("progress"), obs_utc)

        # Explicitly: turn_completed does NOT auto-promote execution_state or scientific_verdict!
        exec_state = str(record.get("execution_state") or ("running" if liveness == "alive" else "unknown"))
        sci_verdict = str(record.get("scientific_verdict") or "pending")
        summary, _ = sanitize_safe_label(
            record.get("safe_summary") or f"codex:{turn_status}",
            fallback="codex-session",
        )
        uncertainty = list(attr.uncertainty_notes)
        if profile.version_status == "unknown_degraded":
            uncertainty.append("Unknown Codex version degraded to labelled observation-only.")
        if model_turn_ended and sci_verdict == "pending":
            uncertainty.append("Codex model turn completed; scientific verdict stays pending verified report.")

        return NormalizedSessionObservation(
            adapter_id=self.adapter_id,
            adapter_version=profile.declared_version,
            version_status=profile.version_status,
            qualification_scope=profile.qualification_scope,
            telemetry_mechanism=profile.telemetry_mechanism,
            session_key=str(record.get("session_key") or opaque_ref("cdx", proc_id.process_generation)),
            terminal_name=term_name,
            session_mode=str(record.get("session_mode") or "managed"),
            process_identity=proc_id,
            observed_liveness=liveness,
            activity_state=activity,
            waiting_for_input=bool(waiting) if waiting is not None else None,
            wait_reason=str(turn.get("wait_reason") or record.get("wait_reason")) if (turn.get("wait_reason") or record.get("wait_reason")) else None,
            terminal_activity_at_utc=normalize_utc(record.get("terminal_activity_at_utc")),
            progress=progress,
            execution_state=exec_state,
            scientific_verdict=sci_verdict,
            model_turn_ended=model_turn_ended,
            attribution=attr,
            repo_provenance=repo_prov,
            observed_at_utc=obs_utc,
            source=source,
            coverage_status=coverage_status,
            safe_summary=summary,
            redacted_fields=redacted_fields,
            uncertainty_notes=tuple(uncertainty),
            vendor_metadata={
                "codex_rollout_id": turn.get("rollout_id"),
                "codex_turn_status": turn_status,
                "codex_sandbox_mode": turn.get("sandbox_mode", "workspace-write"),
            },
        )


# ── 3. Anthropic Claude Code Adapter ─────────────────────────────────────────


class ClaudeCodeAdapter(ObservationAdapter):
    """Anthropic Claude Code versioned fixture adapter.

    Vendor model: supported hook event metadata (`PreToolUse`, `PostToolUse`,
    `Notification`, `Stop`, `SubagentStop`) without raw transcript ingestion.
    """

    adapter_id = "claude_code"
    display_name = "Anthropic Claude Code"
    vendor = "Anthropic"
    supported_versions = ("1.0", "2.0", "2.1")
    unsupported_versions = ("0.5",)
    telemetry_mechanism = "claude_code_hook_metadata_v1"

    def _supported_capabilities(self, version: str) -> dict[str, AdapterCapabilityDeclaration]:
        return {
            "discovery": AdapterCapabilityDeclaration("discovery", "supported", "observation_only", "Fixture Claude Code hook/session discovery."),
            "observation": AdapterCapabilityDeclaration("observation", "supported", "observation_only", f"Claude Code v{version} structured hook metadata (no raw transcript)."),
            "attach": AdapterCapabilityDeclaration("attach", "held_proposal_only", "held_proposal_only", "View-only in Wave 7; attach remains held proposal."),
            "input": AdapterCapabilityDeclaration("input", "held_proposal_only", "held_proposal_only", "Held proposal; no keystroke injection."),
            "launch": AdapterCapabilityDeclaration("launch", "held_proposal_only", "held_proposal_only", "Held proposal via Timire queue."),
            "resume": AdapterCapabilityDeclaration("resume", "held_proposal_only", "held_proposal_only", "Held proposal referencing Claude session_id."),
            "stop": AdapterCapabilityDeclaration("stop", "held_proposal_only", "held_proposal_only", "Held proposal; no live termination."),
            "result": AdapterCapabilityDeclaration("result", "supported", "observation_only", "Reads Stop hook summary metadata without raw transcript."),
            "handover": AdapterCapabilityDeclaration("handover", "supported", "observation_only", "Exports/imports scoped handover checkpoint."),
        }

    def _parse_vendor_record(
        self,
        record: dict[str, Any],
        *,
        profile: AdapterVersionProfile,
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        snapshot_observed_at_utc: str,
        source: str,
        coverage_status: str,
        redacted_fields: tuple[str, ...],
    ) -> NormalizedSessionObservation:
        proc_id, attr, repo_prov, term_name, obs_utc = _common_process_and_attribution(
            record,
            adapter_id=self.adapter_id,
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            snapshot_observed_at_utc=snapshot_observed_at_utc,
        )
        hook = record.get("claude_hook") if isinstance(record.get("claude_hook"), dict) else {}
        hook_event = str(hook.get("hook_event_name") or record.get("hook_event_name") or "unknown")
        waiting = hook.get("waiting_for_permission")
        if waiting is None:
            waiting = True if hook_event == "Notification" and hook.get("notification_type") == "permission_prompt" else record.get("waiting_for_input")
        model_turn_ended = bool(hook_event == "Stop" or record.get("model_turn_ended", False))
        liveness = str(record.get("observed_liveness") or ("exited" if hook_event == "SessionEnd" else "alive"))

        if profile.version_status == "unknown_degraded":
            activity = "unknown"
            progress = ProgressMetric(status="unknown", observed_at_utc=obs_utc)
        else:
            if record.get("activity_state"):
                activity = str(record["activity_state"])
            elif liveness == "exited":
                activity = "exited"
            elif liveness == "stale":
                activity = "stale"
            elif waiting is True:
                activity = "waiting"
            elif hook_event in {"PreToolUse", "PostToolUse"}:
                activity = "progressing"
            elif hook_event in {"Stop", "Idle"}:
                activity = "idle"
            else:
                activity = "unknown"
            progress = _build_progress(hook.get("progress") or record.get("progress"), obs_utc)

        exec_state = str(record.get("execution_state") or ("running" if liveness == "alive" else "unknown"))
        sci_verdict = str(record.get("scientific_verdict") or "pending")
        summary, _ = sanitize_safe_label(
            record.get("safe_summary") or f"claude_code:{hook_event}",
            fallback="claude-code-session",
        )
        uncertainty = list(attr.uncertainty_notes)
        if profile.version_status == "unknown_degraded":
            uncertainty.append("Unknown Claude Code version degraded to labelled observation-only.")
        if model_turn_ended and sci_verdict == "pending":
            uncertainty.append("Claude Stop hook observed; scientific verdict remains pending.")

        return NormalizedSessionObservation(
            adapter_id=self.adapter_id,
            adapter_version=profile.declared_version,
            version_status=profile.version_status,
            qualification_scope=profile.qualification_scope,
            telemetry_mechanism=profile.telemetry_mechanism,
            session_key=str(record.get("session_key") or opaque_ref("clc", proc_id.process_generation)),
            terminal_name=term_name,
            session_mode=str(record.get("session_mode") or "managed"),
            process_identity=proc_id,
            observed_liveness=liveness,
            activity_state=activity,
            waiting_for_input=bool(waiting) if waiting is not None else None,
            wait_reason=str(hook.get("notification_type") or record.get("wait_reason")) if (hook.get("notification_type") or record.get("wait_reason")) else None,
            terminal_activity_at_utc=normalize_utc(record.get("terminal_activity_at_utc")),
            progress=progress,
            execution_state=exec_state,
            scientific_verdict=sci_verdict,
            model_turn_ended=model_turn_ended,
            attribution=attr,
            repo_provenance=repo_prov,
            observed_at_utc=obs_utc,
            source=source,
            coverage_status=coverage_status,
            safe_summary=summary,
            redacted_fields=redacted_fields,
            uncertainty_notes=tuple(uncertainty),
            vendor_metadata={
                "claude_hook_event": hook_event,
                "claude_tool_name": hook.get("tool_name"),
                "claude_permission_mode": hook.get("permission_mode", "default"),
            },
        )


# ── 4. MiniMax MCode Adapter ─────────────────────────────────────────────────


class MCodeAdapter(ObservationAdapter):
    """MiniMax MCode versioned fixture adapter.

    Vendor model: structured task-frame telemetry with step counters and
    explicitly labelled estimate sources. Attach and interactive input are
    unsupported by this vendor profile.
    """

    adapter_id = "mcode"
    display_name = "MiniMax MCode"
    vendor = "MiniMax"
    supported_versions = ("0.8", "1.0")
    unsupported_versions = ("0.3",)
    telemetry_mechanism = "mcode_task_frame_v1"

    def _supported_capabilities(self, version: str) -> dict[str, AdapterCapabilityDeclaration]:
        return {
            "discovery": AdapterCapabilityDeclaration("discovery", "supported", "observation_only", "Fixture MCode task-frame discovery."),
            "observation": AdapterCapabilityDeclaration("observation", "supported", "observation_only", f"MCode v{version} task-frame step & status metadata."),
            "attach": AdapterCapabilityDeclaration("attach", "unsupported", "unsupported", "MCode batch frame model does not provide interactive attach."),
            "input": AdapterCapabilityDeclaration("input", "unsupported", "unsupported", "MCode non-interactive task-frame profile does not accept mid-step input."),
            "launch": AdapterCapabilityDeclaration("launch", "held_proposal_only", "held_proposal_only", "Held proposal via Timire queue."),
            "resume": AdapterCapabilityDeclaration("resume", "held_proposal_only", "held_proposal_only", "Held proposal referencing task_frame_id."),
            "stop": AdapterCapabilityDeclaration("stop", "held_proposal_only", "held_proposal_only", "Held proposal; no live stop."),
            "result": AdapterCapabilityDeclaration("result", "supported", "observation_only", "Reads structured MCode task-frame exit metadata."),
            "handover": AdapterCapabilityDeclaration("handover", "supported", "observation_only", "Exports MCode frame summary to handover checkpoint."),
        }

    def _parse_vendor_record(
        self,
        record: dict[str, Any],
        *,
        profile: AdapterVersionProfile,
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        snapshot_observed_at_utc: str,
        source: str,
        coverage_status: str,
        redacted_fields: tuple[str, ...],
    ) -> NormalizedSessionObservation:
        proc_id, attr, repo_prov, term_name, obs_utc = _common_process_and_attribution(
            record,
            adapter_id=self.adapter_id,
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            snapshot_observed_at_utc=snapshot_observed_at_utc,
        )
        frame = record.get("mcode_frame") if isinstance(record.get("mcode_frame"), dict) else {}
        frame_state = str(frame.get("frame_state") or record.get("frame_state") or "unknown")
        waiting = frame.get("waiting_for_external_gate", record.get("waiting_for_input"))
        model_turn_ended = bool(frame_state == "frame_finished" or record.get("model_turn_ended", False))
        liveness = str(record.get("observed_liveness") or ("exited" if frame_state == "exited" else "alive"))

        if profile.version_status == "unknown_degraded":
            activity = "unknown"
            progress = ProgressMetric(status="unknown", observed_at_utc=obs_utc)
        else:
            if record.get("activity_state"):
                activity = str(record["activity_state"])
            elif liveness == "exited":
                activity = "exited"
            elif liveness == "stale":
                activity = "stale"
            elif waiting is True:
                activity = "waiting"
            elif frame_state in {"active_step", "verifying_patch"}:
                activity = "progressing"
            elif frame_state in {"idle", "frame_finished"}:
                activity = "idle"
            else:
                activity = "unknown"
            if isinstance(frame.get("progress"), dict):
                progress = _build_progress(frame["progress"], obs_utc)
            elif frame.get("steps_completed") is not None and frame.get("steps_planned") is not None:
                progress = ProgressMetric(
                    status="progressing" if activity == "progressing" else "complete",
                    numerator=float(frame["steps_completed"]),
                    denominator=float(frame["steps_planned"]),
                    unit="steps",
                    is_estimate=bool(frame.get("steps_planned_is_estimate", True)),
                    estimate_source=str(frame.get("estimate_source") or "mcode_planner_step_estimate")
                    if bool(frame.get("steps_planned_is_estimate", True))
                    else None,
                    observed_at_utc=obs_utc,
                    checkpoint_id=str(frame.get("frame_id")) if frame.get("frame_id") else None,
                )
            else:
                progress = _build_progress(record.get("progress"), obs_utc)

        exec_state = str(record.get("execution_state") or ("running" if liveness == "alive" else "unknown"))
        sci_verdict = str(record.get("scientific_verdict") or "pending")
        summary, _ = sanitize_safe_label(
            record.get("safe_summary") or f"mcode:{frame_state}",
            fallback="mcode-session",
        )
        uncertainty = list(attr.uncertainty_notes)
        if profile.version_status == "unknown_degraded":
            uncertainty.append("Unknown MCode version degraded to labelled observation-only.")

        return NormalizedSessionObservation(
            adapter_id=self.adapter_id,
            adapter_version=profile.declared_version,
            version_status=profile.version_status,
            qualification_scope=profile.qualification_scope,
            telemetry_mechanism=profile.telemetry_mechanism,
            session_key=str(record.get("session_key") or opaque_ref("mcd", proc_id.process_generation)),
            terminal_name=term_name,
            session_mode=str(record.get("session_mode") or "managed"),
            process_identity=proc_id,
            observed_liveness=liveness,
            activity_state=activity,
            waiting_for_input=bool(waiting) if waiting is not None else None,
            wait_reason=str(frame.get("wait_reason") or record.get("wait_reason")) if (frame.get("wait_reason") or record.get("wait_reason")) else None,
            terminal_activity_at_utc=normalize_utc(record.get("terminal_activity_at_utc")),
            progress=progress,
            execution_state=exec_state,
            scientific_verdict=sci_verdict,
            model_turn_ended=model_turn_ended,
            attribution=attr,
            repo_provenance=repo_prov,
            observed_at_utc=obs_utc,
            source=source,
            coverage_status=coverage_status,
            safe_summary=summary,
            redacted_fields=redacted_fields,
            uncertainty_notes=tuple(uncertainty),
            vendor_metadata={
                "mcode_frame_id": frame.get("frame_id"),
                "mcode_frame_state": frame_state,
            },
        )


# ── 5. Example Fifth Extensible Adapter (Zero Core Changes) ──────────────────


class ExampleFifthAdapter(ObservationAdapter):
    """Example fifth adapter demonstrating extensibility via the same public interface.

    Registered externally via `AdapterRegistry.register(...)` with zero changes
    to core registry, lineage, or P04a/P06a modules. Models a read-only
    external-observer-only coding assistant (e.g. a research lab custom runner)
    where resume and attach are unsupported.
    """

    adapter_id = "synth_lab_agent"
    display_name = "Synth Lab Runner (Example 5th Adapter)"
    vendor = "Synthetic Extensible Vendor"
    supported_versions = ("1.0",)
    unsupported_versions = ("0.1",)
    telemetry_mechanism = "synth_lab_heartbeat_v1"

    def _supported_capabilities(self, version: str) -> dict[str, AdapterCapabilityDeclaration]:
        return {
            "discovery": AdapterCapabilityDeclaration("discovery", "supported", "observation_only", "Fixture discovery via custom lab manifest."),
            "observation": AdapterCapabilityDeclaration("observation", "supported", "observation_only", f"Lab Runner v{version} structured heartbeat observation."),
            "attach": AdapterCapabilityDeclaration("attach", "unsupported", "unsupported", "No interactive attach protocol."),
            "input": AdapterCapabilityDeclaration("input", "unsupported", "unsupported", "No interactive input protocol."),
            "launch": AdapterCapabilityDeclaration("launch", "held_proposal_only", "held_proposal_only", "Inert held proposal only."),
            "resume": AdapterCapabilityDeclaration("resume", "unsupported", "unsupported", "Stateless runner does not support resume."),
            "stop": AdapterCapabilityDeclaration("stop", "held_proposal_only", "held_proposal_only", "Inert held proposal only."),
            "result": AdapterCapabilityDeclaration("result", "supported", "observation_only", "Structured result digest only."),
            "handover": AdapterCapabilityDeclaration("handover", "supported", "observation_only", "Emits checkpoint manifest for downstream agent."),
        }

    def _parse_vendor_record(
        self,
        record: dict[str, Any],
        *,
        profile: AdapterVersionProfile,
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        snapshot_observed_at_utc: str,
        source: str,
        coverage_status: str,
        redacted_fields: tuple[str, ...],
    ) -> NormalizedSessionObservation:
        proc_id, attr, repo_prov, term_name, obs_utc = _common_process_and_attribution(
            record,
            adapter_id=self.adapter_id,
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            snapshot_observed_at_utc=snapshot_observed_at_utc,
        )
        hb = record.get("lab_heartbeat") if isinstance(record.get("lab_heartbeat"), dict) else {}
        status = str(hb.get("status") or record.get("activity_state") or "unknown")
        liveness = str(record.get("observed_liveness") or ("exited" if status == "exited" else "alive"))
        activity = status if status in ACTIVITY_STATES else "unknown"
        if profile.version_status == "unknown_degraded":
            activity = "unknown"
            progress = ProgressMetric(status="unknown", observed_at_utc=obs_utc)
        else:
            progress = _build_progress(hb.get("progress") or record.get("progress"), obs_utc)

        summary, _ = sanitize_safe_label(
            record.get("safe_summary") or f"synth_lab:{status}",
            fallback="synth-lab-session",
        )
        return NormalizedSessionObservation(
            adapter_id=self.adapter_id,
            adapter_version=profile.declared_version,
            version_status=profile.version_status,
            qualification_scope=profile.qualification_scope,
            telemetry_mechanism=profile.telemetry_mechanism,
            session_key=str(record.get("session_key") or opaque_ref("slb", proc_id.process_generation)),
            terminal_name=term_name,
            session_mode=str(record.get("session_mode") or "external_view_only"),
            process_identity=proc_id,
            observed_liveness=liveness,
            activity_state=activity,
            waiting_for_input=bool(hb["waiting_for_input"]) if "waiting_for_input" in hb else None,
            wait_reason=str(hb["wait_reason"]) if hb.get("wait_reason") else None,
            terminal_activity_at_utc=normalize_utc(record.get("terminal_activity_at_utc")),
            progress=progress,
            execution_state=str(record.get("execution_state") or ("running" if liveness == "alive" else "unknown")),
            scientific_verdict=str(record.get("scientific_verdict") or "pending"),
            model_turn_ended=bool(hb.get("cycle_done", False)),
            attribution=attr,
            repo_provenance=repo_prov,
            observed_at_utc=obs_utc,
            source=source,
            coverage_status=coverage_status,
            safe_summary=summary,
            redacted_fields=redacted_fields,
            uncertainty_notes=attr.uncertainty_notes,
            vendor_metadata={"lab_runner_channel": hb.get("channel", "fixture")},
        )


# ── Adapter Registry ─────────────────────────────────────────────────────────


class AdapterRegistry:
    """Extensible registry for versioned coding-agent observation adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, ObservationAdapter] = {}

    def register(self, adapter: ObservationAdapter, *, replace: bool = False) -> None:
        if not isinstance(adapter, ObservationAdapter):
            raise ObservationError("Adapter must subclass ObservationAdapter.")
        if not adapter.adapter_id:
            raise ObservationError("Adapter must declare a non-empty adapter_id.")
        if adapter.adapter_id in self._adapters and not replace:
            raise ObservationError(f"Adapter {adapter.adapter_id!r} is already registered.")
        self._adapters[adapter.adapter_id] = adapter

    def get(self, adapter_id: str) -> ObservationAdapter:
        adapter = self._adapters.get(adapter_id)
        if adapter is None:
            raise KeyError(f"Adapter {adapter_id!r} is not registered.")
        return adapter

    def list_adapter_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters.keys()))

    def inspect_all(self, versions: Optional[dict[str, Optional[str]]] = None) -> dict[str, AdapterVersionProfile]:
        version_map = versions or {}
        result: dict[str, AdapterVersionProfile] = {}
        for aid in self.list_adapter_ids():
            adapter = self._adapters[aid]
            ver = version_map.get(aid, adapter.supported_versions[-1] if adapter.supported_versions else None)
            result[aid] = adapter.inspect_version(ver)
        return result

    def ingest_fixture(
        self,
        adapter_id: str,
        snapshot: dict[str, Any],
        *,
        version: Optional[str] = None,
    ) -> AdapterObservationBatch:
        return self.get(adapter_id).parse_fixture_snapshot(snapshot, version=version)

    def build_held_control_proposal_spec(
        self,
        adapter_id: str,
        *,
        action: str,
        version: Optional[str] = None,
        target_session_uid: Optional[str] = None,
        target_run_uid: Optional[str] = None,
        reason: str = "operator_proposed",
    ) -> dict[str, Any]:
        return self.get(adapter_id).build_held_control_proposal_spec(
            action=action,
            version=version,
            target_session_uid=target_session_uid,
            target_run_uid=target_run_uid,
            reason=reason,
        )


def build_default_registry(*, include_example_fifth: bool = False) -> AdapterRegistry:
    """Create a registry with the four core adapters (AGY, Codex, Claude Code, MCode).

    Pass `include_example_fifth=True` or call `registry.register(ExampleFifthAdapter())`
    to add the fifth adapter via the exact same public interface.
    """
    registry = AdapterRegistry()
    registry.register(AntigravityAdapter())
    registry.register(CodexAdapter())
    registry.register(ClaudeCodeAdapter())
    registry.register(MCodeAdapter())
    if include_example_fifth:
        registry.register(ExampleFifthAdapter())
    return registry
