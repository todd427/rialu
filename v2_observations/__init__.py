"""
v2_observations — Bounded Wave 7 read-only observation adapters, concurrent
run/attempt/session lineage, handover checkpoints, P04a dry-run abandoned
workload detection, P06a Teas-compatible telemetry fixtures, and standalone
read-only local demo (RIALU-005).

Zero import-time side effects, zero runtime policy imports, zero live host/
socket/SSH/PTY/Teas calls, and zero router mounting.
"""

from v2_observations.adapters import (
    AdapterObservationBatch,
    AdapterRegistry,
    AntigravityAdapter,
    ClaudeCodeAdapter,
    CodexAdapter,
    ExampleFifthAdapter,
    MCodeAdapter,
    NormalizedSessionObservation,
    ObservationAdapter,
    build_default_registry,
)
from v2_observations.contracts import (
    ACTIVITY_STATES,
    ATTRIBUTION_CONFIDENCE_LEVELS,
    AdapterCapabilityDeclaration,
    AdapterVersionProfile,
    AttributionRecord,
    CAPABILITY_NAMES,
    COVERAGE_STATUSES,
    ControlExecutionHeldError,
    FORBIDDEN_RAW_KEYS,
    HELD_CONTROL_CAPABILITIES,
    OBSERVATION_SCHEMA_VERSION,
    ObservationError,
    PROGRESS_STATUSES,
    ProcessGenerationIdentity,
    ProgressMetric,
    QUALIFICATION_FIXTURE_VALIDATED,
    QUALIFICATION_INSTALLED_UNQUALIFIED,
    READ_ONLY_CAPABILITIES,
    RawCaptureProhibitedError,
    RepoProvenance,
    VERSION_STATUSES,
    evaluate_attribution,
    opaque_ref,
    redact_boundary_payload,
    sanitize_safe_label,
    scrub_secret_text,
)
from v2_observations.lineage import (
    HandoverCheckpoint,
    ObservationLedger,
    TrackedMachineState,
    TrackedSessionState,
)
from v2_observations.p04a import (
    FindingActorAction,
    P04A_SOURCES,
    P04aDetectorConfig,
    P04aDryRunDetector,
    P04aFinding,
    ScopedReportPolicy,
    SourceCoverageRecord,
    compute_container_instance_ref,
    compute_process_instance_ref,
)
from v2_observations.telemetry import (
    CpuClassSample,
    GpuDeviceSample,
    TEAS_SCHEMA_VERSION,
    TeasFixtureSample,
    evaluate_machine_telemetry,
    load_reservations_from_db,
    load_telemetry_samples_from_db,
    parse_teas_fixture_sample,
    record_telemetry_sample,
)

__all__ = [
    "ACTIVITY_STATES",
    "ATTRIBUTION_CONFIDENCE_LEVELS",
    "AdapterCapabilityDeclaration",
    "AdapterObservationBatch",
    "AdapterRegistry",
    "AdapterVersionProfile",
    "AntigravityAdapter",
    "AttributionRecord",
    "CAPABILITY_NAMES",
    "COVERAGE_STATUSES",
    "ClaudeCodeAdapter",
    "CodexAdapter",
    "ControlExecutionHeldError",
    "CpuClassSample",
    "ExampleFifthAdapter",
    "FORBIDDEN_RAW_KEYS",
    "FindingActorAction",
    "GpuDeviceSample",
    "HELD_CONTROL_CAPABILITIES",
    "HandoverCheckpoint",
    "MCodeAdapter",
    "NormalizedSessionObservation",
    "OBSERVATION_SCHEMA_VERSION",
    "ObservationAdapter",
    "ObservationError",
    "ObservationLedger",
    "P04A_SOURCES",
    "P04aDetectorConfig",
    "P04aDryRunDetector",
    "P04aFinding",
    "PROGRESS_STATUSES",
    "ProcessGenerationIdentity",
    "ProgressMetric",
    "QUALIFICATION_FIXTURE_VALIDATED",
    "QUALIFICATION_INSTALLED_UNQUALIFIED",
    "READ_ONLY_CAPABILITIES",
    "RawCaptureProhibitedError",
    "RepoProvenance",
    "ScopedReportPolicy",
    "SourceCoverageRecord",
    "TEAS_SCHEMA_VERSION",
    "TeasFixtureSample",
    "TrackedMachineState",
    "TrackedSessionState",
    "VERSION_STATUSES",
    "build_default_registry",
    "build_demo_state",
    "compute_container_instance_ref",
    "compute_process_instance_ref",
    "evaluate_attribution",
    "evaluate_machine_telemetry",
    "load_reservations_from_db",
    "load_telemetry_samples_from_db",
    "opaque_ref",
    "parse_teas_fixture_sample",
    "record_telemetry_sample",
    "redact_boundary_payload",
    "render_demo_html",
    "sanitize_safe_label",
    "scrub_secret_text",
    "write_demo_html",
]


def __getattr__(name: str):
    """Lazily expose demo helpers without triggering runpy warnings on `python -m v2_observations.demo`."""
    if name in {"build_demo_state", "render_demo_html", "write_demo_html"}:
        from v2_observations import demo as _demo

        return getattr(_demo, name)
    raise AttributeError(f"module 'v2_observations' has no attribute {name!r}")
