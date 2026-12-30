"""
v2_observations/p04a.py — P04a potentially abandoned workloads dry-run detector
and scoped read-only report service for RIALU-005 (G5–G6).

Strict Wave 7 guardrails:
- Pure deterministic evaluation over synthetic / local snapshot fixtures ONLY.
- Zero live process enumeration, Docker/Podman/socket/PTY/SSH/Teas calls.
- Zero automatic intervention, stop/restart/delete/throttle, or run-status mutation.
- Boundary redaction BEFORE storage or export; canary secrets never persisted.
- Scoped read-only report service filters BOTH details AND counts by project
  and machine permissions (ready for later MCP integration; NOT mounted).
- Persists immutable finding, acknowledgement, exception, and resolution
  history via existing `v2_records.record_event` / `v2_outbox_events` seams
  when a disposable SQLite connection is passed — zero new shared tables.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import copy
import json
import sqlite3
from typing import Any, Optional

from slugs import atomic_write_savepoint, normalize_utc, parse_utc
from v2_observations.contracts import (
    AttributionRecord,
    COVERAGE_STATUSES,
    OBSERVATION_SCHEMA_VERSION,
    ObservationError,
    evaluate_attribution,
    opaque_ref,
    redact_boundary_payload,
    sanitize_safe_label,
)
from v2_records.ids import payload_sha256
from v2_records.outbox import assert_secret_hygiene
from v2_records.repository import IdempotencyConflictError, record_event

P04A_CHECKPOINT_SCHEMA = "p04a.checkpoint.v1"
P04A_CHECKPOINT_SCHEMA_VERSION = "1.1"
P04A_MAX_HISTORY_PER_CHECKPOINT = 64
P04A_MAX_IN_MEMORY_SEEN_SNAPSHOTS = 4096

P04A_SOURCES: tuple[str, ...] = (
    "host_processes",
    "docker_containers",
    "podman_containers",
)

SOURCE_FOR_WORKLOAD_TYPE: dict[str, str] = {
    "host_process": "host_processes",
    "docker_container": "docker_containers",
    "podman_container": "podman_containers",
}


@dataclass(frozen=True)
class P04aDetectorConfig:
    """Configurable thresholds for P04a dry-run abandoned-workload detection."""

    grace_period_seconds: float = 300.0
    min_consecutive_fresh_observations: int = 2
    min_independent_signals: int = 2
    stale_after_seconds: float = 120.0
    cpu_sustained_pct_threshold: float = 25.0
    gpu_sustained_pct_threshold: float = 25.0
    min_interval_seconds: float = 1.0
    default_max_checkpoint_gap_seconds: float = 600.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SourceCoverageRecord:
    """Per-machine, per-source observation coverage state."""

    machine_uid: str
    machine_alias: str
    source_name: str
    status: str = "unknown"  # complete | stale | denied | unavailable | incomplete | unknown
    last_observed_at_utc: Optional[str] = None
    last_successful_observation_utc: Optional[str] = None
    detail: Optional[str] = None

    def to_dict(self, *, now_utc: Optional[str] = None, stale_after_seconds: float = 120.0) -> dict[str, Any]:
        effective_status = self.status
        age_seconds: Optional[float] = None
        if self.last_successful_observation_utc and now_utc:
            now_dt = parse_utc(now_utc)
            ok_dt = parse_utc(self.last_successful_observation_utc)
            assert now_dt is not None and ok_dt is not None
            age_seconds = round(max(0.0, (now_dt - ok_dt).total_seconds()), 3)
            if effective_status == "complete" and age_seconds > stale_after_seconds:
                effective_status = "stale"
        # Any stale, denied, unavailable, or incomplete coverage reports as unknown reliability
        coverage_known = effective_status == "complete"
        return {
            "machine_uid": self.machine_uid,
            "machine_alias": self.machine_alias,
            "source_name": self.source_name,
            "status": effective_status,
            "coverage_known": coverage_known,
            "effective_state": "complete" if coverage_known else "unknown",
            "last_observed_at_utc": self.last_observed_at_utc,
            "last_successful_observation_utc": self.last_successful_observation_utc,
            "age_seconds": age_seconds,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class FindingActorAction:
    """Immutable actor/reason/expiry record for acknowledgements and time-limited exceptions."""

    action_kind: str  # "acknowledgement" | "exception"
    actor_id: str
    reason: str
    recorded_at_utc: str
    expires_at_utc: str
    expired: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _WorkloadTracker:
    """Internal observation history for one grouped workload instance."""

    instance_ref: str
    machine_uid: str
    machine_alias: str
    workload_type: str  # host_process | docker_container | podman_container
    source_name: str
    safe_label: str
    first_observed_at_utc: str
    last_observed_at_utc: str
    started_at_utc: str
    first_qualifying_at_utc: Optional[str] = None
    consecutive_fresh_qualifying: int = 0
    last_matched_signals: list[dict[str, Any]] = field(default_factory=list)
    last_attribution: Optional[AttributionRecord] = None
    last_verified_progress_at_utc: Optional[str] = None
    last_progress_status: str = "unknown"
    recent_cpu_pct: Optional[float] = None
    recent_memory_mb: Optional[float] = None
    recent_gpu_pct: Optional[float] = None
    grouped_member_count: int = 1
    redacted_fields: list[str] = field(default_factory=list)


@dataclass
class P04aFinding:
    """Explainable P04a finding — strictly one open finding per workload instance."""

    finding_uid: str
    instance_ref: str
    machine_uid: str
    machine_alias: str
    workload_type: str
    source_name: str
    safe_label: str
    status: str  # open | excepted | unconfirmed | resolved
    attribution: AttributionRecord
    started_at_utc: str
    first_observed_at_utc: str
    last_observed_at_utc: str
    opened_at_utc: str
    age_seconds: float
    last_verified_progress_at_utc: Optional[str]
    progress_status: str
    recent_cpu_pct: Optional[float]
    recent_memory_mb: Optional[float]
    recent_gpu_pct: Optional[float]
    grouped_member_count: int
    matched_signals: list[dict[str, Any]]
    thresholds_applied: dict[str, Any]
    unknown_fields: list[str]
    coverage_state: str
    notification_count: int = 1
    acknowledgement: Optional[FindingActorAction] = None
    exception: Optional[FindingActorAction] = None
    unconfirmed_reason: Optional[str] = None
    resolved_at_utc: Optional[str] = None
    resolution_reason: Optional[str] = None
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": OBSERVATION_SCHEMA_VERSION,
            "finding_uid": self.finding_uid,
            "instance_ref": self.instance_ref,
            "machine_uid": self.machine_uid,
            "machine_alias": self.machine_alias,
            "workload_type": self.workload_type,
            "source_name": self.source_name,
            "safe_label": self.safe_label,
            "status": self.status,
            "attribution": self.attribution.to_dict(),
            "started_at_utc": self.started_at_utc,
            "first_observed_at_utc": self.first_observed_at_utc,
            "last_observed_at_utc": self.last_observed_at_utc,
            "opened_at_utc": self.opened_at_utc,
            "age_seconds": round(self.age_seconds, 3),
            "last_verified_progress_at_utc": self.last_verified_progress_at_utc,
            "progress_status": self.progress_status,
            "recent_cpu_pct": self.recent_cpu_pct,
            "recent_memory_mb": self.recent_memory_mb,
            "recent_gpu_pct": self.recent_gpu_pct,
            "grouped_member_count": self.grouped_member_count,
            "matched_signals": [dict(s) for s in self.matched_signals],
            "thresholds_applied": dict(self.thresholds_applied),
            "unknown_fields": list(self.unknown_fields),
            "coverage_state": self.coverage_state,
            "notification_count": self.notification_count,
            "acknowledgement": self.acknowledgement.to_dict() if self.acknowledgement else None,
            "exception": self.exception.to_dict() if self.exception else None,
            "unconfirmed_reason": self.unconfirmed_reason,
            "resolved_at_utc": self.resolved_at_utc,
            "resolution_reason": self.resolution_reason,
            "intervention_performed": False,
            "run_status_mutated": False,
            "history": [dict(h) for h in self.history],
        }


@dataclass(frozen=True)
class ScopedReportPolicy:
    """Project and machine permission filter for scoped read-only P04a queries."""

    actor_id: str
    allowed_project_uids: frozenset[str]
    allowed_machine_uids: frozenset[str]
    can_view_unattributed: bool = False


def compute_process_instance_ref(
    *,
    machine_uid: str,
    host_boot_id: str,
    pid: int,
    process_start_time_utc: str,
) -> str:
    """Stable opaque identity for a host process: (machine, boot, PID, start time)."""
    norm_start = normalize_utc(process_start_time_utc)
    if norm_start is None:
        raise ObservationError("process_start_time_utc must be valid UTC.")
    return opaque_ref("wkl_proc", machine_uid, host_boot_id, int(pid), norm_start)


def compute_container_instance_ref(
    *,
    machine_uid: str,
    runtime: str,
    full_container_id: str,
    container_start_time_utc: str,
) -> str:
    """Stable opaque identity for a container: (machine, runtime, full ID, start time)."""
    rt = runtime.strip().lower()
    if rt not in {"docker", "podman"}:
        raise ObservationError(f"Unsupported container runtime: {runtime!r}")
    if not full_container_id:
        raise ObservationError("full_container_id is required.")
    norm_start = normalize_utc(container_start_time_utc)
    if norm_start is None:
        raise ObservationError("container_start_time_utc must be valid UTC.")
    return opaque_ref("wkl_ctr", machine_uid, rt, full_container_id, norm_start)


def _sum_optional(values: list[Optional[float]]) -> Optional[float]:
    present = [float(v) for v in values if v is not None]
    if not present:
        return None
    return round(sum(present), 3)


def _group_snapshot_workloads(
    *,
    machine_uid: str,
    machine_alias: str,
    host_boot_id: str,
    containers: list[dict[str, Any]],
    processes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Group process trees into container findings and distinct host-workload roots."""
    grouped: list[dict[str, Any]] = []

    # 1. Index containers by full_container_id and root_pid
    containers_by_id: dict[str, dict[str, Any]] = {}
    root_pid_to_container_id: dict[int, str] = {}
    container_children: dict[str, list[dict[str, Any]]] = {}

    for ctr in containers:
        cid = str(ctr.get("full_container_id") or "")
        runtime = str(ctr.get("runtime") or "").strip().lower()
        if not cid or runtime not in {"docker", "podman"}:
            raise ObservationError("Container record requires full_container_id and runtime ('docker'|'podman').")
        containers_by_id[cid] = ctr
        container_children[cid] = []
        if ctr.get("root_pid") is not None:
            root_pid_to_container_id[int(ctr["root_pid"])] = cid

    # 2. Index host processes by pid for parent-chain resolution
    proc_by_pid: dict[int, dict[str, Any]] = {}
    for proc in processes:
        pid = int(proc.get("pid", 0))
        if pid <= 0:
            raise ObservationError("Host process record requires positive integer pid.")
        proc_by_pid[pid] = proc

    def _find_container_owner(proc: dict[str, Any]) -> Optional[str]:
        direct = proc.get("container_id") or proc.get("cgroup_container_id")
        if direct and str(direct) in containers_by_id:
            return str(direct)
        visited: set[int] = set()
        curr: Optional[dict[str, Any]] = proc
        while curr is not None:
            pid = int(curr["pid"])
            if pid in visited:
                break
            visited.add(pid)
            if pid in root_pid_to_container_id:
                return root_pid_to_container_id[pid]
            ppid = curr.get("parent_pid")
            if ppid is None or int(ppid) not in proc_by_pid:
                break
            curr = proc_by_pid[int(ppid)]
            c_direct = curr.get("container_id") or curr.get("cgroup_container_id")
            if c_direct and str(c_direct) in containers_by_id:
                return str(c_direct)
        return None

    standalone_procs: list[dict[str, Any]] = []
    for proc in processes:
        owner_cid = _find_container_owner(proc)
        if owner_cid is not None:
            container_children[owner_cid].append(proc)
        else:
            standalone_procs.append(proc)

    # 3. Emit one grouped workload per container (merging any nested container child processes)
    for cid, ctr in containers_by_id.items():
        runtime = str(ctr["runtime"]).strip().lower()
        start_utc = normalize_utc(ctr.get("container_start_time_utc"))
        if start_utc is None:
            raise ObservationError(f"Container {cid!r} requires container_start_time_utc.")
        instance_ref = compute_container_instance_ref(
            machine_uid=machine_uid,
            runtime=runtime,
            full_container_id=cid,
            container_start_time_utc=start_utc,
        )
        children = container_children[cid]
        label_src = ctr.get("safe_label") or ctr.get("workload_role") or ctr.get("image_label") or f"{runtime}-container"
        safe_label, _ = sanitize_safe_label(str(label_src), fallback=f"{runtime}-container")

        # Aggregate metrics across container + nested children if container-level metric absent
        cpu_vals = [ctr.get("interval_cpu_pct")] + [
            c.get("interval_cpu_pct") for c in children if ctr.get("interval_cpu_pct") is None
        ]
        mem_vals = [ctr.get("memory_mb")] + [
            c.get("memory_mb") for c in children if ctr.get("memory_mb") is None
        ]
        gpu_vals = [ctr.get("interval_gpu_pct")] + [
            c.get("interval_gpu_pct") for c in children if ctr.get("interval_gpu_pct") is None
        ]

        grouped.append({
            "instance_ref": instance_ref,
            "workload_type": f"{runtime}_container",
            "source_name": f"{runtime}_containers",
            "safe_label": safe_label,
            "started_at_utc": start_utc,
            "member_count": 1 + len(children),
            "interval_seconds": ctr.get("interval_seconds"),
            "interval_cpu_pct": _sum_optional(cpu_vals),
            "memory_mb": _sum_optional(mem_vals),
            "interval_gpu_pct": _sum_optional(gpu_vals),
            "expected_duration_seconds": ctr.get("expected_duration_seconds"),
            "one_shot": bool(ctr.get("one_shot", False)),
            "launcher_exit_confirmed": bool(ctr.get("launcher_exit_confirmed", False)),
            "progress_expected": bool(ctr.get("progress_expected", False)),
            "progress_state": str(ctr.get("progress_state") or "unknown"),
            "last_verified_progress_at_utc": normalize_utc(ctr.get("last_verified_progress_at_utc"))
            if ctr.get("last_verified_progress_at_utc")
            else None,
            "max_checkpoint_gap_seconds": ctr.get("max_checkpoint_gap_seconds"),
            "declared_service": bool(ctr.get("declared_service", False)),
            "intentional_detachment": bool(ctr.get("intentional_detachment", False)),
            "expected_wait": bool(ctr.get("expected_wait", False)),
            "waiting_for_input": bool(ctr.get("waiting_for_input", False)),
            "detached": bool(ctr.get("detached", False)),
            "attribution": evaluate_attribution(
                project_uid=ctr.get("project_uid"),
                run_uid=ctr.get("run_uid"),
                attempt_uid=ctr.get("attempt_uid"),
                session_uid=ctr.get("session_uid"),
                launcher_ref=ctr.get("launcher_ref"),
                evidence_basis=ctr.get("attribution_evidence") or (),
                ambiguous_candidates=ctr.get("ambiguous_candidates") or (),
            ),
        })

    # 4. Group standalone host processes by their observed root ancestor in standalone_procs
    standalone_by_pid = {int(p["pid"]): p for p in standalone_procs}

    def _find_standalone_root(proc: dict[str, Any]) -> dict[str, Any]:
        visited: set[int] = set()
        curr = proc
        while True:
            pid = int(curr["pid"])
            visited.add(pid)
            ppid = curr.get("parent_pid")
            if ppid is None or int(ppid) not in standalone_by_pid or int(ppid) in visited:
                return curr
            curr = standalone_by_pid[int(ppid)]

    host_groups: dict[int, list[dict[str, Any]]] = {}
    for proc in standalone_procs:
        root = _find_standalone_root(proc)
        host_groups.setdefault(int(root["pid"]), []).append(proc)

    for root_pid, members in host_groups.items():
        root = standalone_by_pid[root_pid]
        start_utc = normalize_utc(root.get("process_start_time_utc"))
        if start_utc is None:
            raise ObservationError(f"Host process {root_pid} requires process_start_time_utc.")
        instance_ref = compute_process_instance_ref(
            machine_uid=machine_uid,
            host_boot_id=str(root.get("host_boot_id") or host_boot_id),
            pid=root_pid,
            process_start_time_utc=start_utc,
        )
        label_src = root.get("safe_label") or root.get("workload_role") or "host-worker"
        safe_label, _ = sanitize_safe_label(str(label_src), fallback="host-worker")

        grouped.append({
            "instance_ref": instance_ref,
            "workload_type": "host_process",
            "source_name": "host_processes",
            "safe_label": safe_label,
            "started_at_utc": start_utc,
            "member_count": len(members),
            "interval_seconds": root.get("interval_seconds"),
            "interval_cpu_pct": _sum_optional([m.get("interval_cpu_pct") for m in members]),
            "memory_mb": _sum_optional([m.get("memory_mb") for m in members]),
            "interval_gpu_pct": _sum_optional([m.get("interval_gpu_pct") for m in members]),
            "expected_duration_seconds": root.get("expected_duration_seconds"),
            "one_shot": bool(root.get("one_shot", False)),
            "launcher_exit_confirmed": bool(root.get("launcher_exit_confirmed", False)),
            "progress_expected": bool(root.get("progress_expected", False)),
            "progress_state": str(root.get("progress_state") or "unknown"),
            "last_verified_progress_at_utc": normalize_utc(root.get("last_verified_progress_at_utc"))
            if root.get("last_verified_progress_at_utc")
            else None,
            "max_checkpoint_gap_seconds": root.get("max_checkpoint_gap_seconds"),
            "declared_service": bool(root.get("declared_service", False)),
            "intentional_detachment": bool(root.get("intentional_detachment", False)),
            "expected_wait": bool(root.get("expected_wait", False)),
            "waiting_for_input": bool(root.get("waiting_for_input", False)),
            "detached": bool(root.get("detached", False)),
            "attribution": evaluate_attribution(
                project_uid=root.get("project_uid"),
                run_uid=root.get("run_uid"),
                attempt_uid=root.get("attempt_uid"),
                session_uid=root.get("session_uid"),
                launcher_ref=root.get("launcher_ref"),
                evidence_basis=root.get("attribution_evidence") or (),
                ambiguous_candidates=root.get("ambiguous_candidates") or (),
            ),
        })

    return grouped


def _evaluate_workload_signals(
    workload: dict[str, Any],
    *,
    observed_at_utc: str,
    config: P04aDetectorConfig,
) -> tuple[bool, Optional[str], list[dict[str, Any]], float, list[str]]:
    """Evaluate exemptions and independent qualifying signals for one grouped workload.

    Returns (exempt, exemption_reason, matched_signals, age_seconds, unknown_fields).
    """
    obs_dt = parse_utc(observed_at_utc)
    start_dt = parse_utc(workload["started_at_utc"])
    assert obs_dt is not None and start_dt is not None
    age_seconds = max(0.0, (obs_dt - start_dt).total_seconds())

    unknown_fields: list[str] = []
    if workload["interval_cpu_pct"] is None:
        unknown_fields.append("recent_cpu_pct")
    if workload["memory_mb"] is None:
        unknown_fields.append("recent_memory_mb")
    if workload["interval_gpu_pct"] is None:
        unknown_fields.append("recent_gpu_pct")
    if workload["last_verified_progress_at_utc"] is None:
        unknown_fields.append("last_verified_progress_at_utc")
    if workload["attribution"].confidence in {"unknown", "ambiguous"}:
        unknown_fields.append("attribution")

    # 1. Explicit exemptions (always clear!)
    if workload["declared_service"]:
        return True, "declared_service", [], age_seconds, unknown_fields
    if workload["intentional_detachment"]:
        return True, "intentional_detachment", [], age_seconds, unknown_fields
    if workload["expected_wait"] or workload["waiting_for_input"]:
        return True, "expected_wait", [], age_seconds, unknown_fields
    if workload["progress_state"] == "progressing":
        return True, "continuing_progress", [], age_seconds, unknown_fields

    # 2. Independent qualifying signals (distinct families)
    signals: list[dict[str, Any]] = []

    # Signal A: One-shot / bounded task exceeded expected duration
    exp_dur = workload.get("expected_duration_seconds")
    if exp_dur is not None and float(exp_dur) > 0 and age_seconds > float(exp_dur):
        signals.append({
            "signal": "exceeded_expected_duration",
            "family": "duration_deadline",
            "observed_value": round(age_seconds, 3),
            "threshold": float(exp_dur),
            "unit": "seconds",
            "detail": f"Age {round(age_seconds, 1)}s exceeds expected duration {float(exp_dur)}s.",
        })

    # Signal B: Sustained interval resource consumption (requires interval measurement!)
    interval_s = workload.get("interval_seconds")
    has_valid_interval = interval_s is not None and float(interval_s) >= config.min_interval_seconds
    cpu_pct = workload.get("interval_cpu_pct")
    gpu_pct = workload.get("interval_gpu_pct")
    if has_valid_interval and cpu_pct is not None and float(cpu_pct) >= config.cpu_sustained_pct_threshold:
        signals.append({
            "signal": "sustained_cpu_use",
            "family": "sustained_resource_use",
            "observed_value": float(cpu_pct),
            "threshold": config.cpu_sustained_pct_threshold,
            "interval_seconds": float(interval_s),
            "unit": "percent",
            "detail": f"Interval CPU {cpu_pct}% >= {config.cpu_sustained_pct_threshold}% over {interval_s}s.",
        })
    elif has_valid_interval and gpu_pct is not None and float(gpu_pct) >= config.gpu_sustained_pct_threshold:
        signals.append({
            "signal": "sustained_gpu_use",
            "family": "sustained_resource_use",
            "observed_value": float(gpu_pct),
            "threshold": config.gpu_sustained_pct_threshold,
            "interval_seconds": float(interval_s),
            "unit": "percent",
            "detail": f"Interval GPU {gpu_pct}% >= {config.gpu_sustained_pct_threshold}% over {interval_s}s.",
        })

    # Signal C: Child surviving confirmed launcher exit
    if workload["launcher_exit_confirmed"]:
        signals.append({
            "signal": "launcher_confirmed_exited",
            "family": "launcher_exit",
            "observed_value": True,
            "threshold": True,
            "unit": "boolean",
            "detail": "Confirmed launcher exit while child workload remains active.",
        })

    # Signal D: Verified stalled progress (STRICTLY distinguished from unavailable/unknown progress!)
    if workload["progress_expected"] and workload["progress_state"] not in {"unavailable", "unknown"}:
        gap_threshold = float(
            workload.get("max_checkpoint_gap_seconds") or config.default_max_checkpoint_gap_seconds
        )
        last_prog_utc = workload.get("last_verified_progress_at_utc")
        if workload["progress_state"] == "stalled":
            gap_s = None
            if last_prog_utc is not None:
                lp_dt = parse_utc(last_prog_utc)
                assert lp_dt is not None
                gap_s = round(max(0.0, (obs_dt - lp_dt).total_seconds()), 3)
            if gap_s is None or gap_s >= gap_threshold:
                signals.append({
                    "signal": "verified_stalled_progress",
                    "family": "stalled_progress",
                    "observed_value": gap_s if gap_s is not None else "stalled",
                    "threshold": gap_threshold,
                    "unit": "seconds",
                    "detail": (
                        f"Expected progress checkpoints stopped ({gap_s}s since last checkpoint; threshold {gap_threshold}s)."
                        if gap_s is not None
                        else "Expected progress checkpoints verified stalled."
                    ),
                })

    # Enforce distinct families so two measurements of the same family never double-count
    seen_families: set[str] = set()
    distinct_signals: list[dict[str, Any]] = []
    for sig in signals:
        fam = sig["family"]
        if fam not in seen_families:
            seen_families.add(fam)
            distinct_signals.append(sig)

    return False, None, distinct_signals, age_seconds, unknown_fields


def _deserialize_attribution(raw: Optional[dict[str, Any]]) -> AttributionRecord:
    if not isinstance(raw, dict):
        return AttributionRecord()
    return AttributionRecord(
        project_uid=raw.get("project_uid"),
        run_uid=raw.get("run_uid"),
        attempt_uid=raw.get("attempt_uid"),
        session_uid=raw.get("session_uid"),
        launcher_ref=raw.get("launcher_ref"),
        confidence=str(raw.get("confidence") or "unknown"),
        evidence_basis=tuple(str(x) for x in (raw.get("evidence_basis") or ())),
        uncertainty_notes=tuple(str(x) for x in (raw.get("uncertainty_notes") or ())),
    )


def _deserialize_actor_action(raw: Optional[dict[str, Any]]) -> Optional[FindingActorAction]:
    if not isinstance(raw, dict):
        return None
    if not raw.get("actor_id") or not raw.get("recorded_at_utc") or not raw.get("expires_at_utc"):
        return None
    return FindingActorAction(
        action_kind=str(raw.get("action_kind") or "acknowledgement"),
        actor_id=str(raw["actor_id"]),
        reason=str(raw.get("reason") or ""),
        recorded_at_utc=str(raw["recorded_at_utc"]),
        expires_at_utc=str(raw["expires_at_utc"]),
        expired=bool(raw.get("expired", False)),
    )


def _serialize_tracker(t: _WorkloadTracker) -> dict[str, Any]:
    return {
        "instance_ref": t.instance_ref,
        "machine_uid": t.machine_uid,
        "machine_alias": t.machine_alias,
        "workload_type": t.workload_type,
        "source_name": t.source_name,
        "safe_label": t.safe_label,
        "first_observed_at_utc": t.first_observed_at_utc,
        "last_observed_at_utc": t.last_observed_at_utc,
        "started_at_utc": t.started_at_utc,
        "first_qualifying_at_utc": t.first_qualifying_at_utc,
        "consecutive_fresh_qualifying": t.consecutive_fresh_qualifying,
        "last_matched_signals": [dict(s) for s in t.last_matched_signals],
        "last_attribution": t.last_attribution.to_dict() if t.last_attribution else None,
        "last_verified_progress_at_utc": t.last_verified_progress_at_utc,
        "last_progress_status": t.last_progress_status,
        "recent_cpu_pct": t.recent_cpu_pct,
        "recent_memory_mb": t.recent_memory_mb,
        "recent_gpu_pct": t.recent_gpu_pct,
        "grouped_member_count": t.grouped_member_count,
    }


def _deserialize_tracker(raw: dict[str, Any]) -> _WorkloadTracker:
    return _WorkloadTracker(
        instance_ref=str(raw["instance_ref"]),
        machine_uid=str(raw["machine_uid"]),
        machine_alias=str(raw["machine_alias"]),
        workload_type=str(raw["workload_type"]),
        source_name=str(raw["source_name"]),
        safe_label=str(raw["safe_label"]),
        first_observed_at_utc=str(raw["first_observed_at_utc"]),
        last_observed_at_utc=str(raw["last_observed_at_utc"]),
        started_at_utc=str(raw["started_at_utc"]),
        first_qualifying_at_utc=raw.get("first_qualifying_at_utc"),
        consecutive_fresh_qualifying=int(raw.get("consecutive_fresh_qualifying", 0)),
        last_matched_signals=[dict(s) for s in (raw.get("last_matched_signals") or []) if isinstance(s, dict)],
        last_attribution=_deserialize_attribution(raw.get("last_attribution"))
        if raw.get("last_attribution") is not None
        else None,
        last_verified_progress_at_utc=raw.get("last_verified_progress_at_utc"),
        last_progress_status=str(raw.get("last_progress_status") or "unknown"),
        recent_cpu_pct=raw.get("recent_cpu_pct"),
        recent_memory_mb=raw.get("recent_memory_mb"),
        recent_gpu_pct=raw.get("recent_gpu_pct"),
        grouped_member_count=int(raw.get("grouped_member_count", 1)),
    )


def _serialize_finding_checkpoint(f: P04aFinding) -> dict[str, Any]:
    hist = f.history[-P04A_MAX_HISTORY_PER_CHECKPOINT:]
    data = f.to_dict()
    data["history"] = [dict(h) for h in hist]
    data["history_truncated"] = len(f.history) > P04A_MAX_HISTORY_PER_CHECKPOINT
    data["total_history_events"] = len(f.history)
    return data


def _deserialize_finding_checkpoint(raw: dict[str, Any]) -> P04aFinding:
    return P04aFinding(
        finding_uid=str(raw["finding_uid"]),
        instance_ref=str(raw["instance_ref"]),
        machine_uid=str(raw["machine_uid"]),
        machine_alias=str(raw["machine_alias"]),
        workload_type=str(raw["workload_type"]),
        source_name=str(raw["source_name"]),
        safe_label=str(raw["safe_label"]),
        status=str(raw["status"]),
        attribution=_deserialize_attribution(raw.get("attribution")),
        started_at_utc=str(raw["started_at_utc"]),
        first_observed_at_utc=str(raw["first_observed_at_utc"]),
        last_observed_at_utc=str(raw["last_observed_at_utc"]),
        opened_at_utc=str(raw["opened_at_utc"]),
        age_seconds=float(raw.get("age_seconds", 0.0)),
        last_verified_progress_at_utc=raw.get("last_verified_progress_at_utc"),
        progress_status=str(raw.get("progress_status") or "unknown"),
        recent_cpu_pct=raw.get("recent_cpu_pct"),
        recent_memory_mb=raw.get("recent_memory_mb"),
        recent_gpu_pct=raw.get("recent_gpu_pct"),
        grouped_member_count=int(raw.get("grouped_member_count", 1)),
        matched_signals=[dict(s) for s in (raw.get("matched_signals") or []) if isinstance(s, dict)],
        thresholds_applied=dict(raw.get("thresholds_applied") or {}),
        unknown_fields=[str(u) for u in (raw.get("unknown_fields") or [])],
        coverage_state=str(raw.get("coverage_state") or "unknown"),
        notification_count=int(raw.get("notification_count", 1)),
        acknowledgement=_deserialize_actor_action(raw.get("acknowledgement")),
        exception=_deserialize_actor_action(raw.get("exception")),
        unconfirmed_reason=raw.get("unconfirmed_reason"),
        resolved_at_utc=raw.get("resolved_at_utc"),
        resolution_reason=raw.get("resolution_reason"),
        history=[dict(h) for h in (raw.get("history") or []) if isinstance(h, dict)],
    )


def _serialize_coverage(rec: SourceCoverageRecord) -> dict[str, Any]:
    return {
        "machine_uid": rec.machine_uid,
        "machine_alias": rec.machine_alias,
        "source_name": rec.source_name,
        "status": rec.status,
        "last_observed_at_utc": rec.last_observed_at_utc,
        "last_successful_observation_utc": rec.last_successful_observation_utc,
        "detail": rec.detail,
    }


def _deserialize_coverage(raw: dict[str, Any]) -> SourceCoverageRecord:
    return SourceCoverageRecord(
        machine_uid=str(raw["machine_uid"]),
        machine_alias=str(raw["machine_alias"]),
        source_name=str(raw["source_name"]),
        status=str(raw.get("status") or "unknown"),
        last_observed_at_utc=raw.get("last_observed_at_utc"),
        last_successful_observation_utc=raw.get("last_successful_observation_utc"),
        detail=raw.get("detail"),
    )


class P04aDryRunDetector:
    """Deterministic P04a abandoned-workload dry-run evaluator & scoped query service.

    Durable restart reconstruction:
    - Persists versioned, bounded, redacted snapshot checkpoints & finding lifecycle
      events atomically via `v2_events` / `v2_outbox_events` inside SQLite savepoints
      (zero new shared tables).
    - Reconstructs `_coverage`, `_trackers`, `_findings`, `_active_by_instance`,
      `_seen_snapshots`, and `_latest_machine_ts` deterministically across fresh
      detector instances, DB connections, and Python processes via `from_db` /
      `load_from_db` (and auto-hydrates empty fresh instances when `conn` is supplied).
    - Rolls back BOTH SQLite and in-memory state on any DB/outbox fault so retries
      are clean and duplicate alert notifications never fire.
    """

    def __init__(self, config: Optional[P04aDetectorConfig] = None) -> None:
        self.config = config or P04aDetectorConfig()
        self._coverage: dict[tuple[str, str], SourceCoverageRecord] = {}
        self._trackers: dict[str, _WorkloadTracker] = {}
        self._findings: dict[str, P04aFinding] = {}  # keyed by finding_uid
        self._active_by_instance: dict[str, str] = {}  # instance_ref -> finding_uid (open/excepted/unconfirmed)
        self._seen_snapshots: dict[tuple[str, str], str] = {}
        self._latest_machine_ts: dict[str, str] = {}
        self._hydrated_from_db: bool = False

    def _is_empty(self) -> bool:
        return not (
            self._coverage
            or self._trackers
            or self._findings
            or self._active_by_instance
            or self._seen_snapshots
            or self._latest_machine_ts
        )

    def _snapshot_memory_state(self) -> tuple[Any, ...]:
        return copy.deepcopy((
            self._coverage,
            self._trackers,
            self._findings,
            self._active_by_instance,
            self._seen_snapshots,
            self._latest_machine_ts,
        ))

    def _restore_memory_state(self, backup: tuple[Any, ...]) -> None:
        (
            self._coverage,
            self._trackers,
            self._findings,
            self._active_by_instance,
            self._seen_snapshots,
            self._latest_machine_ts,
        ) = backup

    def _remember_snapshot_digest(self, snap_key: tuple[str, str], digest: str) -> None:
        self._seen_snapshots[snap_key] = digest
        if len(self._seen_snapshots) > P04A_MAX_IN_MEMORY_SEEN_SNAPSHOTS:
            # Evict oldest in-memory entry; durable v2_events index still guarantees exact dedupe/conflict detection
            oldest_key = next(iter(self._seen_snapshots))
            self._seen_snapshots.pop(oldest_key, None)

    def _lookup_durable_snapshot_digest(
        self,
        conn: sqlite3.Connection,
        *,
        producer: str,
        source_event_id: str,
    ) -> Optional[str]:
        row = conn.execute(
            """
            SELECT payload_json FROM v2_events
            WHERE producer = 'v2_observations.p04a' AND source_event_id = ?
            """,
            (f"p04a-snap:{producer}:{source_event_id}",),
        ).fetchone()
        if row is None:
            return None
        payload = json.loads(row["payload_json"])
        val = payload.get("snapshot_digest")
        return str(val) if val is not None else None

    def _maybe_auto_hydrate(self, conn: Optional[sqlite3.Connection]) -> None:
        if conn is not None and not self._hydrated_from_db and self._is_empty():
            self.load_from_db(conn)

    @classmethod
    def from_db(
        cls,
        conn: sqlite3.Connection,
        *,
        config: Optional[P04aDetectorConfig] = None,
    ) -> P04aDryRunDetector:
        """Create a fresh detector instance reconstructed deterministically from `v2_events`."""
        detector = cls(config=config)
        detector.load_from_db(conn)
        return detector

    def load_from_db(self, conn: sqlite3.Connection) -> dict[str, Any]:
        """Deterministically reconstruct all P04a state maps from durable `v2_events`."""
        rows = conn.execute(
            """
            SELECT event_uid, source_event_id, event_type, occurred_at_utc, actor_id, payload_json
            FROM v2_events
            WHERE producer = 'v2_observations.p04a'
            ORDER BY rowid ASC
            """
        ).fetchall()

        self._coverage = {}
        self._trackers = {}
        self._findings = {}
        self._active_by_instance = {}
        self._seen_snapshots = {}
        self._latest_machine_ts = {}

        replayed = 0
        for row in rows:
            evt_type = str(row["event_type"])
            payload = json.loads(row["payload_json"])
            replayed += 1

            if evt_type == "p04a.snapshot.evaluated":
                snap_prod = str(payload.get("snapshot_producer") or "")
                snap_sid = str(payload.get("snapshot_source_event_id") or "")
                snap_dig = str(payload.get("snapshot_digest") or "")
                if snap_prod and snap_sid and snap_dig:
                    self._remember_snapshot_digest((snap_prod, snap_sid), snap_dig)

                machine_uid = str(payload.get("machine_uid") or "")
                latest_ts = payload.get("latest_machine_ts") or payload.get("observed_at_utc")
                if machine_uid and latest_ts:
                    self._latest_machine_ts[machine_uid] = str(latest_ts)

                for cov_raw in payload.get("coverage") or []:
                    if isinstance(cov_raw, dict):
                        cov = _deserialize_coverage(cov_raw)
                        self._coverage[(cov.machine_uid, cov.source_name)] = cov

                # Replace machine's trackers with bounded checkpoint state
                if machine_uid:
                    for k in [k for k, t in self._trackers.items() if t.machine_uid == machine_uid]:
                        self._trackers.pop(k, None)
                for tr_raw in payload.get("trackers") or []:
                    if isinstance(tr_raw, dict):
                        tr = _deserialize_tracker(tr_raw)
                        self._trackers[tr.instance_ref] = tr

                for f_raw in payload.get("findings_delta") or []:
                    if isinstance(f_raw, dict):
                        f_obj = _deserialize_finding_checkpoint(f_raw)
                        self._findings[f_obj.finding_uid] = f_obj

                # Sync active_by_instance for this machine
                if machine_uid:
                    for inst_ref, fuid in list(self._active_by_instance.items()):
                        existing_f = self._findings.get(fuid)
                        if existing_f is None or existing_f.machine_uid == machine_uid:
                            self._active_by_instance.pop(inst_ref, None)
                active_map = payload.get("active_by_instance") or {}
                if isinstance(active_map, dict):
                    for inst_ref, fuid in active_map.items():
                        self._active_by_instance[str(inst_ref)] = str(fuid)

            elif evt_type == "p04a.snapshot.out_of_order":
                snap_prod = str(payload.get("snapshot_producer") or "")
                snap_sid = str(payload.get("snapshot_source_event_id") or "")
                snap_dig = str(payload.get("snapshot_digest") or "")
                if snap_prod and snap_sid and snap_dig:
                    self._remember_snapshot_digest((snap_prod, snap_sid), snap_dig)

            elif evt_type == "p04a.finding.acknowledged":
                fuid = str(payload.get("finding_uid") or "")
                finding = self._findings.get(fuid)
                if finding is not None:
                    ack = _deserialize_actor_action(payload)
                    if ack is not None:
                        finding.acknowledgement = ack
                    hist_entry = {
                        "event_type": evt_type,
                        "occurred_at_utc": str(row["occurred_at_utc"]),
                        "actor_id": str(row["actor_id"]),
                        "detail": payload,
                    }
                    if not any(
                        h.get("event_type") == evt_type and h.get("occurred_at_utc") == hist_entry["occurred_at_utc"]
                        for h in finding.history
                    ):
                        finding.history.append(hist_entry)

            elif evt_type == "p04a.finding.exception_recorded":
                fuid = str(payload.get("finding_uid") or "")
                finding = self._findings.get(fuid)
                if finding is not None:
                    exc = _deserialize_actor_action(payload)
                    if exc is not None:
                        finding.exception = exc
                    if finding.status == "open":
                        finding.status = "excepted"
                    hist_entry = {
                        "event_type": evt_type,
                        "occurred_at_utc": str(row["occurred_at_utc"]),
                        "actor_id": str(row["actor_id"]),
                        "detail": payload,
                    }
                    if not any(
                        h.get("event_type") == evt_type and h.get("occurred_at_utc") == hist_entry["occurred_at_utc"]
                        for h in finding.history
                    ):
                        finding.history.append(hist_entry)

            elif evt_type == "p04a.finding.exception_expired":
                fuid = str(payload.get("finding_uid") or "")
                finding = self._findings.get(fuid)
                if finding is not None and finding.exception is not None:
                    finding.exception = FindingActorAction(
                        action_kind=finding.exception.action_kind,
                        actor_id=finding.exception.actor_id,
                        reason=finding.exception.reason,
                        recorded_at_utc=finding.exception.recorded_at_utc,
                        expires_at_utc=finding.exception.expires_at_utc,
                        expired=True,
                    )
                    if finding.status == "excepted":
                        finding.status = "open"

        self._hydrated_from_db = True
        return {
            "provenance": "v2_events",
            "reconstructed_events": replayed,
            "findings_count": len(self._findings),
            "active_findings_count": len(self._active_by_instance),
            "trackers_count": len(self._trackers),
            "coverage_count": len(self._coverage),
            "seen_snapshots_count": len(self._seen_snapshots),
            "machines_tracked": sorted(self._latest_machine_ts.keys()),
        }

    def _emit_snapshot_checkpoint(
        self,
        conn: sqlite3.Connection,
        *,
        event_type: str,
        producer: str,
        source_event_id: str,
        snapshot_digest: str,
        machine_uid: str,
        machine_alias: str,
        observed_at_utc: str,
        touched_finding_uids: Optional[set[str]] = None,
    ) -> dict[str, Any]:
        """Persist a versioned, bounded, redacted checkpoint event inside the active savepoint."""
        if event_type == "p04a.snapshot.out_of_order":
            raw_payload: dict[str, Any] = {
                "checkpoint_schema": P04A_CHECKPOINT_SCHEMA,
                "snapshot_producer": producer,
                "snapshot_source_event_id": source_event_id,
                "snapshot_digest": snapshot_digest,
                "machine_uid": machine_uid,
                "machine_alias": machine_alias,
                "observed_at_utc": observed_at_utc,
                "out_of_order": True,
            }
        else:
            machine_coverage = [
                _serialize_coverage(rec)
                for (m_uid, _src), rec in sorted(self._coverage.items())
                if m_uid == machine_uid
            ]
            machine_trackers = [
                _serialize_tracker(tr)
                for tr in sorted(self._trackers.values(), key=lambda x: x.instance_ref)
                if tr.machine_uid == machine_uid
            ]
            active_for_machine = {
                inst_ref: fuid
                for inst_ref, fuid in sorted(self._active_by_instance.items())
                if self._findings.get(fuid) is not None and self._findings[fuid].machine_uid == machine_uid
            }
            include_fuids = set(active_for_machine.values()) | set(touched_finding_uids or set())
            findings_delta = [
                _serialize_finding_checkpoint(self._findings[fuid])
                for fuid in sorted(include_fuids)
                if fuid in self._findings
            ]
            raw_payload = {
                "checkpoint_schema": P04A_CHECKPOINT_SCHEMA,
                "snapshot_producer": producer,
                "snapshot_source_event_id": source_event_id,
                "snapshot_digest": snapshot_digest,
                "machine_uid": machine_uid,
                "machine_alias": machine_alias,
                "observed_at_utc": observed_at_utc,
                "latest_machine_ts": self._latest_machine_ts.get(machine_uid, observed_at_utc),
                "coverage": machine_coverage,
                "trackers": machine_trackers,
                "active_by_instance": active_for_machine,
                "findings_delta": findings_delta,
            }

        sanitized, _ = redact_boundary_payload(raw_payload)
        assert_secret_hygiene(sanitized)
        return record_event(
            conn,
            source_event_id=f"p04a-snap:{producer}:{source_event_id}",
            producer="v2_observations.p04a",
            entity_type="machine",
            entity_uid=machine_uid,
            event_type=event_type,
            actor_id=producer,
            actor_role="worker",
            payload=sanitized,
            occurred_at_utc=observed_at_utc,
            ingested_at_utc=observed_at_utc,
            schema_version=P04A_CHECKPOINT_SCHEMA_VERSION,
            outbox_topic=None,
        )

    def _emit_finding_event(
        self,
        conn: Optional[sqlite3.Connection],
        *,
        finding: P04aFinding,
        event_type: str,
        source_event_id: str,
        actor_id: str,
        actor_role: str,
        occurred_at_utc: str,
        extra_payload: Optional[dict[str, Any]] = None,
        outbox_topic: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        payload: dict[str, Any] = {
            "finding_uid": finding.finding_uid,
            "instance_ref": finding.instance_ref,
            "machine_uid": finding.machine_uid,
            "machine_alias": finding.machine_alias,
            "workload_type": finding.workload_type,
            "safe_label": finding.safe_label,
            "status": finding.status,
            "notification_count": finding.notification_count,
            "intervention_performed": False,
        }
        if extra_payload:
            payload.update(extra_payload)
        sanitized, _ = redact_boundary_payload(payload)
        finding.history.append({
            "event_type": event_type,
            "occurred_at_utc": occurred_at_utc,
            "actor_id": actor_id,
            "detail": sanitized,
        })
        if conn is None:
            return None
        return record_event(
            conn,
            source_event_id=source_event_id,
            producer="v2_observations.p04a",
            entity_type="machine",
            entity_uid=finding.machine_uid,
            event_type=event_type,
            actor_id=actor_id,
            actor_role=actor_role,
            payload=sanitized,
            occurred_at_utc=occurred_at_utc,
            ingested_at_utc=occurred_at_utc,
            outbox_topic=outbox_topic,
        )

    def evaluate_machine_snapshot(
        self,
        snapshot: dict[str, Any],
        *,
        source_event_id: str,
        producer: str = "worker-p04a-fixture",
        conn: Optional[sqlite3.Connection] = None,
    ) -> dict[str, Any]:
        """Evaluate one machine's read-only fixture snapshot (pure, redacted, atomic & restart-safe)."""
        if not isinstance(snapshot, dict):
            raise ObservationError("Machine snapshot must be a dict.")

        # Auto-hydrate empty fresh detector from durable v2_events when conn is supplied
        self._maybe_auto_hydrate(conn)

        # 1. Mandatory boundary redaction BEFORE any storage or evaluation
        sanitized, redacted_paths = redact_boundary_payload(snapshot)
        machine_uid = str(sanitized.get("machine_uid") or "")
        machine_alias = str(sanitized.get("machine_alias") or "synth-unknown-host")
        host_boot_id = str(sanitized.get("host_boot_id") or "boot-unknown")
        obs_utc = normalize_utc(sanitized.get("observed_at_utc"))
        if not machine_uid or obs_utc is None:
            raise ObservationError("Machine snapshot requires machine_uid and valid observed_at_utc.")

        # Replay deduplication (checks both in-memory cache and durable v2_events fallback)
        digest = payload_sha256(sanitized)
        snap_key = (producer, source_event_id)
        existing_digest = self._seen_snapshots.get(snap_key)
        if existing_digest is None and conn is not None:
            existing_digest = self._lookup_durable_snapshot_digest(
                conn, producer=producer, source_event_id=source_event_id
            )
            if existing_digest is not None:
                self._remember_snapshot_digest(snap_key, existing_digest)

        if existing_digest is not None:
            if existing_digest != digest:
                raise IdempotencyConflictError(
                    f"Conflicting P04a snapshot replay for ({producer!r}, {source_event_id!r})."
                )
            return {
                "deduplicated": True,
                "out_of_order": False,
                "machine_uid": machine_uid,
                "observed_at_utc": obs_utc,
                "opened_findings": [],
                "updated_findings": [],
                "unconfirmed_findings": [],
                "resolved_findings": [],
                "expired_exceptions": [],
                "redacted_fields": redacted_paths,
            }

        mem_backup = self._snapshot_memory_state()
        try:
            if conn is not None:
                with atomic_write_savepoint(conn, "sp_p04a_eval"):
                    return self._evaluate_machine_snapshot_inner(
                        sanitized=sanitized,
                        redacted_paths=redacted_paths,
                        machine_uid=machine_uid,
                        machine_alias=machine_alias,
                        host_boot_id=host_boot_id,
                        obs_utc=obs_utc,
                        digest=digest,
                        snap_key=snap_key,
                        source_event_id=source_event_id,
                        producer=producer,
                        conn=conn,
                    )
            return self._evaluate_machine_snapshot_inner(
                sanitized=sanitized,
                redacted_paths=redacted_paths,
                machine_uid=machine_uid,
                machine_alias=machine_alias,
                host_boot_id=host_boot_id,
                obs_utc=obs_utc,
                digest=digest,
                snap_key=snap_key,
                source_event_id=source_event_id,
                producer=producer,
                conn=None,
            )
        except Exception:
            self._restore_memory_state(mem_backup)
            raise

    def _evaluate_machine_snapshot_inner(
        self,
        *,
        sanitized: dict[str, Any],
        redacted_paths: list[str],
        machine_uid: str,
        machine_alias: str,
        host_boot_id: str,
        obs_utc: str,
        digest: str,
        snap_key: tuple[str, str],
        source_event_id: str,
        producer: str,
        conn: Optional[sqlite3.Connection],
    ) -> dict[str, Any]:
        self._remember_snapshot_digest(snap_key, digest)

        obs_dt = parse_utc(obs_utc)
        assert obs_dt is not None
        prev_machine_ts = self._latest_machine_ts.get(machine_uid)
        if prev_machine_ts is not None:
            prev_dt = parse_utc(prev_machine_ts)
            assert prev_dt is not None
            if obs_dt < prev_dt:
                if conn is not None:
                    self._emit_snapshot_checkpoint(
                        conn,
                        event_type="p04a.snapshot.out_of_order",
                        producer=producer,
                        source_event_id=source_event_id,
                        snapshot_digest=digest,
                        machine_uid=machine_uid,
                        machine_alias=machine_alias,
                        observed_at_utc=obs_utc,
                    )
                return {
                    "deduplicated": False,
                    "out_of_order": True,
                    "machine_uid": machine_uid,
                    "observed_at_utc": obs_utc,
                    "opened_findings": [],
                    "updated_findings": [],
                    "unconfirmed_findings": [],
                    "resolved_findings": [],
                    "expired_exceptions": [],
                    "redacted_fields": redacted_paths,
                }
        self._latest_machine_ts[machine_uid] = obs_utc

        # 2. Update per-source coverage state separately
        raw_coverage = sanitized.get("source_coverage") if isinstance(sanitized.get("source_coverage"), dict) else {}
        machine_offline = bool(sanitized.get("offline", False))

        source_statuses: dict[str, str] = {}
        for src in P04A_SOURCES:
            src_info = raw_coverage.get(src)
            if machine_offline:
                st = "unavailable"
                detail = "machine_offline"
            elif isinstance(src_info, dict):
                st = str(src_info.get("status") or "unknown")
                detail = str(src_info.get("detail")) if src_info.get("detail") else None
            elif isinstance(src_info, str):
                st = src_info
                detail = None
            else:
                st = "unknown"
                detail = "source_omitted"
            if st not in COVERAGE_STATUSES:
                st = "unknown"

            rec = self._coverage.get((machine_uid, src))
            if rec is None:
                rec = SourceCoverageRecord(
                    machine_uid=machine_uid,
                    machine_alias=machine_alias,
                    source_name=src,
                )
                self._coverage[(machine_uid, src)] = rec
            rec.machine_alias = machine_alias
            rec.status = st
            rec.last_observed_at_utc = obs_utc
            rec.detail = detail
            if st == "complete":
                rec.last_successful_observation_utc = obs_utc
            source_statuses[src] = st

        # 3. Group workloads from complete sources
        containers = sanitized.get("containers") if isinstance(sanitized.get("containers"), list) else []
        processes = sanitized.get("host_processes") if isinstance(sanitized.get("host_processes"), list) else []

        # Only evaluate workloads from sources that actually reported (not offline/denied/unavailable)
        valid_containers = [
            c for c in containers
            if isinstance(c, dict)
            and source_statuses.get(f"{str(c.get('runtime', '')).lower()}_containers") == "complete"
        ]
        valid_processes = (
            [p for p in processes if isinstance(p, dict)]
            if source_statuses.get("host_processes") == "complete"
            else []
        )

        grouped_workloads = _group_snapshot_workloads(
            machine_uid=machine_uid,
            machine_alias=machine_alias,
            host_boot_id=host_boot_id,
            containers=valid_containers,
            processes=valid_processes,
        )

        seen_instance_refs: set[str] = set()
        opened_uids: list[str] = []
        updated_uids: list[str] = []
        unconfirmed_uids: list[str] = []
        resolved_uids: list[str] = []
        expired_exc_uids: list[str] = []

        # 4. Check existing findings on this machine for exception expiry & outage/unconfirmed preservation
        for inst_ref, fuid in list(self._active_by_instance.items()):
            finding = self._findings[fuid]
            if finding.machine_uid != machine_uid:
                continue

            # Check exception expiry first
            if finding.exception is not None and not finding.exception.expired:
                exp_dt = parse_utc(finding.exception.expires_at_utc)
                assert exp_dt is not None
                if obs_dt >= exp_dt:
                    finding.exception = FindingActorAction(
                        action_kind=finding.exception.action_kind,
                        actor_id=finding.exception.actor_id,
                        reason=finding.exception.reason,
                        recorded_at_utc=finding.exception.recorded_at_utc,
                        expires_at_utc=finding.exception.expires_at_utc,
                        expired=True,
                    )
                    if finding.status == "excepted":
                        finding.status = "open"
                    expired_exc_uids.append(fuid)
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.exception_expired",
                        source_event_id=f"p04a-exc-exp:{fuid}:{obs_utc}",
                        actor_id="p04a-evaluator",
                        actor_role="system",
                        occurred_at_utc=obs_utc,
                        extra_payload={"expired_at_utc": finding.exception.expires_at_utc},
                    )

            # Check if the finding's source is offline/denied/unavailable/stale -> mark unconfirmed, NEVER resolve!
            src_status = source_statuses.get(finding.source_name, "unknown")
            if src_status != "complete":
                finding.coverage_state = "unknown"
                if finding.status in {"open", "excepted"}:
                    finding.status = "unconfirmed"
                    finding.unconfirmed_reason = f"Source {finding.source_name} coverage is {src_status}."
                    unconfirmed_uids.append(fuid)
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.unconfirmed",
                        source_event_id=f"p04a-unconf:{fuid}:{source_event_id}",
                        actor_id=producer,
                        actor_role="worker",
                        occurred_at_utc=obs_utc,
                        extra_payload={"source_status": src_status},
                    )

        # 5. Evaluate each observed grouped workload
        for w in grouped_workloads:
            inst_ref = w["instance_ref"]
            seen_instance_refs.add(inst_ref)
            tracker = self._trackers.get(inst_ref)
            if tracker is None:
                tracker = _WorkloadTracker(
                    instance_ref=inst_ref,
                    machine_uid=machine_uid,
                    machine_alias=machine_alias,
                    workload_type=w["workload_type"],
                    source_name=w["source_name"],
                    safe_label=w["safe_label"],
                    first_observed_at_utc=obs_utc,
                    last_observed_at_utc=obs_utc,
                    started_at_utc=w["started_at_utc"],
                    redacted_fields=list(redacted_paths),
                )
                self._trackers[inst_ref] = tracker
            else:
                prev_obs_dt = parse_utc(tracker.last_observed_at_utc)
                assert prev_obs_dt is not None
                gap_since_prev = (obs_dt - prev_obs_dt).total_seconds()
                # If previous observation went stale (outage gap), reset consecutive fresh streak for unopened workloads
                if gap_since_prev > self.config.stale_after_seconds and inst_ref not in self._active_by_instance:
                    tracker.first_qualifying_at_utc = None
                    tracker.consecutive_fresh_qualifying = 0
                tracker.last_observed_at_utc = obs_utc
                tracker.safe_label = w["safe_label"]

            tracker.last_attribution = w["attribution"]
            tracker.last_verified_progress_at_utc = w["last_verified_progress_at_utc"]
            tracker.last_progress_status = w["progress_state"]
            tracker.recent_cpu_pct = w["interval_cpu_pct"]
            tracker.recent_memory_mb = w["memory_mb"]
            tracker.recent_gpu_pct = w["interval_gpu_pct"]
            tracker.grouped_member_count = w["member_count"]

            exempt, exemption_reason, matched_signals, age_seconds, unknown_fields = _evaluate_workload_signals(
                w, observed_at_utc=obs_utc, config=self.config
            )
            tracker.last_matched_signals = matched_signals

            qualifies_this_sample = (not exempt) and (
                len(matched_signals) >= self.config.min_independent_signals
            )

            if qualifies_this_sample:
                if tracker.first_qualifying_at_utc is None:
                    tracker.first_qualifying_at_utc = obs_utc
                    tracker.consecutive_fresh_qualifying = 1
                else:
                    tracker.consecutive_fresh_qualifying += 1

                first_q_dt = parse_utc(tracker.first_qualifying_at_utc)
                assert first_q_dt is not None
                qualifying_span = (obs_dt - first_q_dt).total_seconds()
                grace_met = (
                    tracker.consecutive_fresh_qualifying >= self.config.min_consecutive_fresh_observations
                    and qualifying_span >= self.config.grace_period_seconds
                )

                if inst_ref in self._active_by_instance:
                    # Update existing finding in-place (NO duplicate alert notifications!)
                    fuid = self._active_by_instance[inst_ref]
                    finding = self._findings[fuid]
                    finding.last_observed_at_utc = obs_utc
                    finding.age_seconds = age_seconds
                    finding.attribution = w["attribution"]
                    finding.last_verified_progress_at_utc = w["last_verified_progress_at_utc"]
                    finding.progress_status = w["progress_state"]
                    finding.recent_cpu_pct = w["interval_cpu_pct"]
                    finding.recent_memory_mb = w["memory_mb"]
                    finding.recent_gpu_pct = w["interval_gpu_pct"]
                    finding.grouped_member_count = w["member_count"]
                    finding.matched_signals = matched_signals
                    finding.unknown_fields = unknown_fields
                    finding.coverage_state = "complete"
                    if finding.status == "unconfirmed":
                        # Re-confirmed after outage without bumping notification_count
                        if finding.exception is not None and not finding.exception.expired:
                            finding.status = "excepted"
                        else:
                            finding.status = "open"
                        finding.unconfirmed_reason = None
                    updated_uids.append(fuid)
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.evidence_updated",
                        source_event_id=f"p04a-upd:{fuid}:{source_event_id}",
                        actor_id=producer,
                        actor_role="worker",
                        occurred_at_utc=obs_utc,
                        extra_payload={
                            "matched_signals": [s["signal"] for s in matched_signals],
                            "age_seconds": round(age_seconds, 3),
                        },
                        outbox_topic=None,  # No duplicate alert notification!
                    )
                elif grace_met:
                    # Open strictly ONE new finding for this workload instance
                    fuid = opaque_ref("fnd", inst_ref, obs_utc)
                    finding = P04aFinding(
                        finding_uid=fuid,
                        instance_ref=inst_ref,
                        machine_uid=machine_uid,
                        machine_alias=machine_alias,
                        workload_type=w["workload_type"],
                        source_name=w["source_name"],
                        safe_label=w["safe_label"],
                        status="open",
                        attribution=w["attribution"],
                        started_at_utc=w["started_at_utc"],
                        first_observed_at_utc=tracker.first_observed_at_utc,
                        last_observed_at_utc=obs_utc,
                        opened_at_utc=obs_utc,
                        age_seconds=age_seconds,
                        last_verified_progress_at_utc=w["last_verified_progress_at_utc"],
                        progress_status=w["progress_state"],
                        recent_cpu_pct=w["interval_cpu_pct"],
                        recent_memory_mb=w["memory_mb"],
                        recent_gpu_pct=w["interval_gpu_pct"],
                        grouped_member_count=w["member_count"],
                        matched_signals=matched_signals,
                        thresholds_applied={
                            "grace_period_seconds": self.config.grace_period_seconds,
                            "min_consecutive_fresh_observations": self.config.min_consecutive_fresh_observations,
                            "min_independent_signals": self.config.min_independent_signals,
                            "cpu_sustained_pct_threshold": self.config.cpu_sustained_pct_threshold,
                            "gpu_sustained_pct_threshold": self.config.gpu_sustained_pct_threshold,
                            "expected_duration_seconds": w.get("expected_duration_seconds"),
                            "max_checkpoint_gap_seconds": w.get("max_checkpoint_gap_seconds")
                            or self.config.default_max_checkpoint_gap_seconds,
                        },
                        unknown_fields=unknown_fields,
                        coverage_state="complete",
                        notification_count=1,
                    )
                    self._findings[fuid] = finding
                    self._active_by_instance[inst_ref] = fuid
                    opened_uids.append(fuid)
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.opened",
                        source_event_id=f"p04a-open:{fuid}",
                        actor_id=producer,
                        actor_role="worker",
                        occurred_at_utc=obs_utc,
                        extra_payload={
                            "matched_signals": matched_signals,
                            "thresholds_applied": finding.thresholds_applied,
                        },
                        outbox_topic="p04a.finding.opened",
                    )
            else:
                # Workload no longer qualifies (recovered / progressing / exempted)
                tracker.first_qualifying_at_utc = None
                tracker.consecutive_fresh_qualifying = 0
                if inst_ref in self._active_by_instance:
                    fuid = self._active_by_instance.pop(inst_ref)
                    finding = self._findings[fuid]
                    finding.status = "resolved"
                    finding.resolved_at_utc = obs_utc
                    finding.last_observed_at_utc = obs_utc
                    finding.age_seconds = age_seconds
                    finding.coverage_state = "complete"
                    finding.unconfirmed_reason = None
                    finding.resolution_reason = (
                        f"verified_recovery:{exemption_reason}" if exemption_reason else "verified_recovery"
                    )
                    resolved_uids.append(fuid)
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.resolved",
                        source_event_id=f"p04a-res-rec:{fuid}:{source_event_id}",
                        actor_id=producer,
                        actor_role="worker",
                        occurred_at_utc=obs_utc,
                        extra_payload={"resolution_reason": finding.resolution_reason},
                        outbox_topic="p04a.finding.resolved",
                    )

        # 6. Resolve findings for workloads verified ABSENT on a source with COMPLETE coverage
        for inst_ref, fuid in list(self._active_by_instance.items()):
            finding = self._findings[fuid]
            if finding.machine_uid != machine_uid:
                continue
            if inst_ref in seen_instance_refs:
                continue
            if source_statuses.get(finding.source_name) == "complete":
                self._active_by_instance.pop(inst_ref)
                finding.status = "resolved"
                finding.resolved_at_utc = obs_utc
                finding.coverage_state = "complete"
                finding.unconfirmed_reason = None
                finding.resolution_reason = "verified_exit"
                resolved_uids.append(fuid)
                self._emit_finding_event(
                    conn,
                    finding=finding,
                    event_type="p04a.finding.resolved",
                    source_event_id=f"p04a-res-exit:{fuid}:{source_event_id}",
                    actor_id=producer,
                    actor_role="worker",
                    occurred_at_utc=obs_utc,
                    extra_payload={"resolution_reason": "verified_exit"},
                    outbox_topic="p04a.finding.resolved",
                )

        # Prune departed trackers on sources with COMPLETE coverage when no active finding remains (bounded state)
        for inst_ref, tr in list(self._trackers.items()):
            if (
                tr.machine_uid == machine_uid
                and inst_ref not in seen_instance_refs
                and inst_ref not in self._active_by_instance
                and source_statuses.get(tr.source_name) == "complete"
            ):
                self._trackers.pop(inst_ref, None)

        if conn is not None:
            touched = set(opened_uids) | set(updated_uids) | set(unconfirmed_uids) | set(resolved_uids) | set(expired_exc_uids)
            self._emit_snapshot_checkpoint(
                conn,
                event_type="p04a.snapshot.evaluated",
                producer=producer,
                source_event_id=source_event_id,
                snapshot_digest=digest,
                machine_uid=machine_uid,
                machine_alias=machine_alias,
                observed_at_utc=obs_utc,
                touched_finding_uids=touched,
            )

        return {
            "deduplicated": False,
            "out_of_order": False,
            "machine_uid": machine_uid,
            "observed_at_utc": obs_utc,
            "opened_findings": opened_uids,
            "updated_findings": updated_uids,
            "unconfirmed_findings": unconfirmed_uids,
            "resolved_findings": resolved_uids,
            "expired_exceptions": expired_exc_uids,
            "redacted_fields": redacted_paths,
        }

    def acknowledge_finding(
        self,
        *,
        finding_uid: str,
        actor_id: str,
        reason: str,
        expires_at_utc: str,
        at_utc: str,
        conn: Optional[sqlite3.Connection] = None,
    ) -> dict[str, Any]:
        """Record an operator acknowledgement with actor, reason, and expiry (atomic & restart-safe)."""
        self._maybe_auto_hydrate(conn)
        finding = self._findings.get(finding_uid)
        if finding is None:
            raise LookupError(f"Finding {finding_uid!r} not found.")
        at_norm = normalize_utc(at_utc)
        exp_norm = normalize_utc(expires_at_utc)
        if at_norm is None or exp_norm is None:
            raise ObservationError("at_utc and expires_at_utc must be valid UTC timestamps.")
        at_dt, exp_dt = parse_utc(at_norm), parse_utc(exp_norm)
        assert at_dt is not None and exp_dt is not None
        if exp_dt <= at_dt:
            raise ObservationError("Acknowledgement expires_at_utc must be strictly after at_utc.")
        if not actor_id or not reason:
            raise ObservationError("actor_id and reason are required.")

        clean_reason, _ = sanitize_safe_label(reason, fallback="acknowledged")
        ack = FindingActorAction(
            action_kind="acknowledgement",
            actor_id=actor_id,
            reason=clean_reason,
            recorded_at_utc=at_norm,
            expires_at_utc=exp_norm,
            expired=False,
        )
        mem_backup = self._snapshot_memory_state()
        try:
            if conn is not None:
                with atomic_write_savepoint(conn, "sp_p04a_ack"):
                    finding.acknowledgement = ack
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.acknowledged",
                        source_event_id=f"p04a-ack:{finding_uid}:{at_norm}",
                        actor_id=actor_id,
                        actor_role="owner",
                        occurred_at_utc=at_norm,
                        extra_payload=ack.to_dict(),
                        outbox_topic="p04a.finding.acknowledged",
                    )
            else:
                finding.acknowledgement = ack
                self._emit_finding_event(
                    None,
                    finding=finding,
                    event_type="p04a.finding.acknowledged",
                    source_event_id=f"p04a-ack:{finding_uid}:{at_norm}",
                    actor_id=actor_id,
                    actor_role="owner",
                    occurred_at_utc=at_norm,
                    extra_payload=ack.to_dict(),
                    outbox_topic="p04a.finding.acknowledged",
                )
        except Exception:
            self._restore_memory_state(mem_backup)
            raise
        return finding.to_dict()

    def record_exception(
        self,
        *,
        finding_uid: str,
        actor_id: str,
        reason: str,
        expires_at_utc: str,
        at_utc: str,
        conn: Optional[sqlite3.Connection] = None,
    ) -> dict[str, Any]:
        """Record a time-limited exception for expected work with actor, reason, and expiry (atomic & restart-safe)."""
        self._maybe_auto_hydrate(conn)
        finding = self._findings.get(finding_uid)
        if finding is None:
            raise LookupError(f"Finding {finding_uid!r} not found.")
        at_norm = normalize_utc(at_utc)
        exp_norm = normalize_utc(expires_at_utc)
        if at_norm is None or exp_norm is None:
            raise ObservationError("at_utc and expires_at_utc must be valid UTC timestamps.")
        at_dt, exp_dt = parse_utc(at_norm), parse_utc(exp_norm)
        assert at_dt is not None and exp_dt is not None
        if exp_dt <= at_dt:
            raise ObservationError("Exception expires_at_utc must be strictly after at_utc.")
        if not actor_id or not reason:
            raise ObservationError("actor_id and reason are required.")

        clean_reason, _ = sanitize_safe_label(reason, fallback="expected-work-exception")
        exc = FindingActorAction(
            action_kind="exception",
            actor_id=actor_id,
            reason=clean_reason,
            recorded_at_utc=at_norm,
            expires_at_utc=exp_norm,
            expired=False,
        )
        mem_backup = self._snapshot_memory_state()
        try:
            if conn is not None:
                with atomic_write_savepoint(conn, "sp_p04a_exc"):
                    finding.exception = exc
                    if finding.status == "open":
                        finding.status = "excepted"
                    self._emit_finding_event(
                        conn,
                        finding=finding,
                        event_type="p04a.finding.exception_recorded",
                        source_event_id=f"p04a-exc:{finding_uid}:{at_norm}",
                        actor_id=actor_id,
                        actor_role="owner",
                        occurred_at_utc=at_norm,
                        extra_payload=exc.to_dict(),
                        outbox_topic="p04a.finding.exception_recorded",
                    )
            else:
                finding.exception = exc
                if finding.status == "open":
                    finding.status = "excepted"
                self._emit_finding_event(
                    None,
                    finding=finding,
                    event_type="p04a.finding.exception_recorded",
                    source_event_id=f"p04a-exc:{finding_uid}:{at_norm}",
                    actor_id=actor_id,
                    actor_role="owner",
                    occurred_at_utc=at_norm,
                    extra_payload=exc.to_dict(),
                    outbox_topic="p04a.finding.exception_recorded",
                )
        except Exception:
            self._restore_memory_state(mem_backup)
            raise
        return finding.to_dict()

    def query_scoped_report(
        self,
        policy: ScopedReportPolicy,
        *,
        now_utc: str,
        include_resolved: bool = True,
    ) -> dict[str, Any]:
        """Read-only scoped P04a report service (MCP-ready contract, NOT mounted).

        CRITICAL SECURITY INVARIANT:
        Applies project AND machine permissions BEFORE returning details OR
        computing ANY summary counts — restricted workloads leak neither details
        nor counts!
        """
        now_norm = normalize_utc(now_utc)
        if now_norm is None:
            raise ObservationError("now_utc must be a valid UTC timestamp.")

        visible_findings: list[dict[str, Any]] = []
        for f in sorted(self._findings.values(), key=lambda x: (x.opened_at_utc, x.finding_uid)):
            if not include_resolved and f.status == "resolved":
                continue
            if f.machine_uid not in policy.allowed_machine_uids:
                continue
            puid = f.attribution.project_uid
            if puid is None:
                if not policy.can_view_unattributed:
                    continue
            elif puid not in policy.allowed_project_uids:
                continue
            visible_findings.append(f.to_dict())

        visible_coverage = [
            rec.to_dict(now_utc=now_norm, stale_after_seconds=self.config.stale_after_seconds)
            for (m_uid, _src), rec in sorted(self._coverage.items())
            if m_uid in policy.allowed_machine_uids
        ]

        # Compute counts STRICTLY over visible_findings (never over raw self._findings!)
        by_status = {"open": 0, "excepted": 0, "unconfirmed": 0, "resolved": 0}
        by_machine: dict[str, int] = {}
        by_project: dict[str, int] = {}
        for vf in visible_findings:
            st = vf["status"]
            by_status[st] = by_status.get(st, 0) + 1
            if st != "resolved":
                ma = vf["machine_alias"]
                by_machine[ma] = by_machine.get(ma, 0) + 1
                puid = vf["attribution"]["project_uid"] or "unattributed"
                by_project[puid] = by_project.get(puid, 0) + 1

        return {
            "schema_version": OBSERVATION_SCHEMA_VERSION,
            "query_mode": "read_only_scoped",
            "actor_id": policy.actor_id,
            "evaluated_at_utc": now_norm,
            "findings": visible_findings,
            "counts": {
                "total": len(visible_findings),
                "open": by_status["open"],
                "excepted": by_status["excepted"],
                "unconfirmed": by_status["unconfirmed"],
                "resolved": by_status["resolved"],
                "active_by_machine": by_machine,
                "active_by_project": by_project,
            },
            "coverage": visible_coverage,
            "interventions_allowed": False,
        }
