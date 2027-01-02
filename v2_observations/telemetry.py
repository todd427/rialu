"""
v2_observations/telemetry.py — P06a Teas-compatible telemetry ingestion and
read-only machine capacity/thermal analysis for RIALU-005 (G7).

Strict Wave 7 guardrails:
- Pure deterministic evaluation of versioned Teas-compatible fixture samples.
- Zero live Teas/host/NVML/SSH/sysfs calls.
- Zero workload placement decisions and zero reservation releases.
- P04a findings NEVER trigger or infer reservation release.
- Unknown stays None/"unknown", strictly distinct from 0/"idle".
- Non-finite values (NaN/Inf) are sanitized to None/"unknown" with uncertainty notes.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
import sqlite3
from typing import Any, Optional

from slugs import normalize_utc, parse_utc
from v2_observations.contracts import (
    COVERAGE_STATUSES,
    ObservationError,
    redact_boundary_payload,
    sanitize_safe_label,
)
from v2_records.repository import record_event

TEAS_SCHEMA_VERSION = "1.0"


def _finite_float(val: Any) -> Optional[float]:
    """Return finite float or None (converting NaN/Inf/None to unknown)."""
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return f


def _finite_int(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return int(f)


@dataclass(frozen=True)
class CpuClassSample:
    core_class: str  # e.g. "performance", "efficiency", "standard"
    total_cores: Optional[int]
    usable_cores: Optional[int]
    free_cores: Optional[float]
    observed_used_cores: Optional[float] = None
    sensor_status: str = "ok"  # ok | missing | stale | unknown

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GpuDeviceSample:
    device_index: int
    device_uid: str
    model_label: str
    compute_capability: Optional[str]
    vram_total_mb: Optional[int]
    vram_free_mb: Optional[int]
    vram_observed_used_mb: Optional[int]
    gpu_util_pct: Optional[float]
    temperature_c: Optional[float]
    temp_limit_c: Optional[float]
    power_w: Optional[float]
    power_limit_w: Optional[float]
    throttle_events_total: Optional[int]
    sensor_status: str = "ok"  # ok | missing | stale | unknown

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TeasFixtureSample:
    """Versioned Teas-compatible worker observation sample."""

    teas_schema_version: str
    machine_uid: str
    machine_alias: str
    host_boot_id: str
    source: str
    observed_at_utc: str
    coverage_status: str
    stale_after_seconds: float
    cpu_classes: tuple[CpuClassSample, ...]
    ram_total_gb: Optional[float]
    ram_usable_gb: Optional[float]
    ram_free_gb: Optional[float]
    ram_observed_used_gb: Optional[float]
    scratch_total_gb: Optional[float]
    scratch_free_gb: Optional[float]
    cpu_package_temp_c: Optional[float]
    cpu_temp_limit_c: Optional[float]
    cpu_throttle_events_total: Optional[int]
    cpu_sensor_status: str
    gpus: tuple[GpuDeviceSample, ...]
    manual_workloads: tuple[dict[str, Any], ...] = ()
    uncertainty_notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "teas_schema_version": self.teas_schema_version,
            "machine_uid": self.machine_uid,
            "machine_alias": self.machine_alias,
            "host_boot_id": self.host_boot_id,
            "source": self.source,
            "observed_at_utc": self.observed_at_utc,
            "coverage_status": self.coverage_status,
            "stale_after_seconds": self.stale_after_seconds,
            "cpu_classes": [c.to_dict() for c in self.cpu_classes],
            "ram_total_gb": self.ram_total_gb,
            "ram_usable_gb": self.ram_usable_gb,
            "ram_free_gb": self.ram_free_gb,
            "ram_observed_used_gb": self.ram_observed_used_gb,
            "scratch_total_gb": self.scratch_total_gb,
            "scratch_free_gb": self.scratch_free_gb,
            "cpu_package_temp_c": self.cpu_package_temp_c,
            "cpu_temp_limit_c": self.cpu_temp_limit_c,
            "cpu_throttle_events_total": self.cpu_throttle_events_total,
            "cpu_sensor_status": self.cpu_sensor_status,
            "gpus": [g.to_dict() for g in self.gpus],
            "manual_workloads": [dict(m) for m in self.manual_workloads],
            "uncertainty_notes": list(self.uncertainty_notes),
        }


def parse_teas_fixture_sample(raw: dict[str, Any]) -> TeasFixtureSample:
    """Validate, redact, and normalize a versioned Teas-compatible fixture dict."""
    if not isinstance(raw, dict):
        raise ObservationError("Teas fixture sample must be a dict.")
    sanitized, _ = redact_boundary_payload(raw)

    schema_ver = str(sanitized.get("teas_schema_version") or TEAS_SCHEMA_VERSION)
    machine_uid = str(sanitized.get("machine_uid") or "")
    machine_alias = str(sanitized.get("machine_alias") or "synth-unknown-host")
    host_boot_id = str(sanitized.get("host_boot_id") or "")
    source = str(sanitized.get("source") or "teas-fixture")
    obs_utc = normalize_utc(sanitized.get("observed_at_utc"))
    if not machine_uid or not host_boot_id or obs_utc is None:
        raise ObservationError(
            "Teas fixture sample requires machine_uid, host_boot_id, and valid observed_at_utc."
        )

    cov = str(sanitized.get("coverage_status") or "complete")
    if cov not in COVERAGE_STATUSES:
        cov = "unknown"
    stale_after = float(sanitized.get("stale_after_seconds") or 120.0)

    notes: list[str] = []

    # CPU classes
    cpu_classes: list[CpuClassSample] = []
    for raw_cls in sanitized.get("cpu_classes") or []:
        if not isinstance(raw_cls, dict):
            continue
        cls_name = str(raw_cls.get("core_class") or "standard")
        c_status = str(raw_cls.get("sensor_status") or "ok")
        free_c = _finite_float(raw_cls.get("free_cores"))
        if raw_cls.get("free_cores") is not None and free_c is None:
            notes.append(f"Non-finite free_cores sanitized to unknown for CPU class {cls_name!r}.")
        cpu_classes.append(
            CpuClassSample(
                core_class=cls_name,
                total_cores=_finite_int(raw_cls.get("total_cores")),
                usable_cores=_finite_int(raw_cls.get("usable_cores")),
                free_cores=free_c,
                observed_used_cores=_finite_float(raw_cls.get("observed_used_cores")),
                sensor_status=c_status,
            )
        )

    # GPUs
    gpus: list[GpuDeviceSample] = []
    for raw_gpu in sanitized.get("gpus") or []:
        if not isinstance(raw_gpu, dict):
            continue
        idx = int(raw_gpu.get("device_index", len(gpus)))
        dev_uid = str(raw_gpu.get("device_uid") or f"{machine_uid}-gpu-{idx}")
        model_label, _ = sanitize_safe_label(raw_gpu.get("model_label") or f"synth-gpu-{idx}", fallback=f"synth-gpu-{idx}")
        temp_c = _finite_float(raw_gpu.get("temperature_c"))
        if raw_gpu.get("temperature_c") is not None and temp_c is None:
            notes.append(f"Non-finite temperature sanitized to unknown for GPU {dev_uid!r}.")
        util_pct = _finite_float(raw_gpu.get("gpu_util_pct"))
        if raw_gpu.get("gpu_util_pct") is not None and util_pct is None:
            notes.append(f"Non-finite gpu_util_pct sanitized to unknown for GPU {dev_uid!r}.")
        gpus.append(
            GpuDeviceSample(
                device_index=idx,
                device_uid=dev_uid,
                model_label=model_label,
                compute_capability=str(raw_gpu["compute_capability"]) if raw_gpu.get("compute_capability") else None,
                vram_total_mb=_finite_int(raw_gpu.get("vram_total_mb")),
                vram_free_mb=_finite_int(raw_gpu.get("vram_free_mb")),
                vram_observed_used_mb=_finite_int(raw_gpu.get("vram_observed_used_mb")),
                gpu_util_pct=util_pct,
                temperature_c=temp_c,
                temp_limit_c=_finite_float(raw_gpu.get("temp_limit_c")),
                power_w=_finite_float(raw_gpu.get("power_w")),
                power_limit_w=_finite_float(raw_gpu.get("power_limit_w")),
                throttle_events_total=_finite_int(raw_gpu.get("throttle_events_total")),
                sensor_status=str(raw_gpu.get("sensor_status") or "ok"),
            )
        )

    # Manual workloads (evidence-backed only!)
    manual_clean: list[dict[str, Any]] = []
    for raw_mw in sanitized.get("manual_workloads") or []:
        if not isinstance(raw_mw, dict):
            continue
        label, _ = sanitize_safe_label(raw_mw.get("safe_label") or "manual-workload", fallback="manual-workload")
        manual_clean.append({
            "safe_label": label,
            "cpu_cores_used": _finite_float(raw_mw.get("cpu_cores_used")),
            "ram_gb_used": _finite_float(raw_mw.get("ram_gb_used")),
            "gpu_indices": [int(i) for i in (raw_mw.get("gpu_indices") or [])],
            "vram_mb_used": _finite_int(raw_mw.get("vram_mb_used")),
            "evidence_source": str(raw_mw.get("evidence_source") or "unverified"),
            "attribution_verified": bool(raw_mw.get("evidence_source")),
        })

    cpu_temp = _finite_float(sanitized.get("cpu_package_temp_c"))
    if sanitized.get("cpu_package_temp_c") is not None and cpu_temp is None:
        notes.append("Non-finite cpu_package_temp_c sanitized to unknown.")

    return TeasFixtureSample(
        teas_schema_version=schema_ver,
        machine_uid=machine_uid,
        machine_alias=machine_alias,
        host_boot_id=host_boot_id,
        source=source,
        observed_at_utc=obs_utc,
        coverage_status=cov,
        stale_after_seconds=stale_after,
        cpu_classes=tuple(cpu_classes),
        ram_total_gb=_finite_float(sanitized.get("ram_total_gb")),
        ram_usable_gb=_finite_float(sanitized.get("ram_usable_gb")),
        ram_free_gb=_finite_float(sanitized.get("ram_free_gb")),
        ram_observed_used_gb=_finite_float(sanitized.get("ram_observed_used_gb")),
        scratch_total_gb=_finite_float(sanitized.get("scratch_total_gb")),
        scratch_free_gb=_finite_float(sanitized.get("scratch_free_gb")),
        cpu_package_temp_c=cpu_temp,
        cpu_temp_limit_c=_finite_float(sanitized.get("cpu_temp_limit_c")),
        cpu_throttle_events_total=_finite_int(sanitized.get("cpu_throttle_events_total")),
        cpu_sensor_status=str(sanitized.get("cpu_sensor_status") or "ok"),
        gpus=tuple(gpus),
        manual_workloads=tuple(manual_clean),
        uncertainty_notes=tuple(notes),
    )


def load_reservations_from_db(conn: sqlite3.Connection, machine_uid: str) -> list[dict[str, Any]]:
    """Read outstanding reservations from existing `v2_resource_allocations` table (read-only)."""
    import json

    rows = conn.execute(
        """
        SELECT allocation_uid, machine_uid, project_uid, run_uid, allocation_kind,
               cpu_cores, memory_gb, gpu_indices_json, state,
               reserved_from_utc, reserved_until_utc, evidence_source
        FROM v2_resource_allocations
        WHERE machine_uid = ? AND state = 'reserved'
        ORDER BY reserved_from_utc ASC, allocation_uid ASC
        """,
        (machine_uid,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["gpu_indices"] = json.loads(d["gpu_indices_json"]) if d["gpu_indices_json"] else []
        out.append(d)
    return out


def record_telemetry_sample(
    conn: sqlite3.Connection,
    sample: TeasFixtureSample | dict[str, Any],
    *,
    source_event_id: str,
    producer: str = "v2_observations.telemetry",
) -> dict[str, Any]:
    """Persist a redacted Teas-compatible fixture sample in `v2_events` (zero new shared tables)."""
    parsed = sample if isinstance(sample, TeasFixtureSample) else parse_teas_fixture_sample(sample)
    payload, _ = redact_boundary_payload(parsed.to_dict())
    return record_event(
        conn,
        source_event_id=source_event_id,
        producer=producer,
        entity_type="machine",
        entity_uid=parsed.machine_uid,
        event_type="telemetry.teas_sample",
        actor_id=producer,
        actor_role="worker",
        payload=payload,
        occurred_at_utc=parsed.observed_at_utc,
        ingested_at_utc=parsed.observed_at_utc,
        outbox_topic=None,
    )


def load_telemetry_samples_from_db(
    conn: sqlite3.Connection,
    machine_uid: str,
    *,
    limit: int = 10,
) -> list[TeasFixtureSample]:
    """Load bounded recent persisted Teas samples for a machine across restarts."""
    rows = conn.execute(
        """
        SELECT payload_json FROM v2_events
        WHERE entity_type = 'machine' AND entity_uid = ? AND event_type = 'telemetry.teas_sample'
        ORDER BY occurred_at_utc DESC, rowid DESC
        LIMIT ?
        """,
        (machine_uid, int(limit)),
    ).fetchall()
    samples = [parse_teas_fixture_sample(json.loads(r["payload_json"])) for r in reversed(rows)]
    return samples


def _compute_counter_delta(
    prev_val: Optional[int],
    curr_val: Optional[int],
    *,
    same_boot: bool,
) -> tuple[Optional[int], bool, Optional[str]]:
    """Compute monotonic throttle counter delta, explicitly flagging counter resets or missing prior baseline."""
    if curr_val is None:
        return None, False, "Counter sample missing."
    if prev_val is None:
        return None, False, "No prior baseline sample in store/memory; throttle delta is unknown."
    if not same_boot:
        return None, True, "Host boot_id changed; counter reset detected, delta unavailable."
    if curr_val < prev_val:
        return None, True, f"Counter decreased ({prev_val} -> {curr_val}); counter reset detected."
    return curr_val - prev_val, False, None


def _thermal_state(
    temp_c: Optional[float],
    limit_c: Optional[float],
    throttle_delta: Optional[int],
    *,
    sensor_status: str,
    is_stale: bool,
) -> str:
    if is_stale or sensor_status in {"missing", "stale", "unknown"} or temp_c is None:
        return "unknown"
    if throttle_delta is not None and throttle_delta > 0:
        return "throttling"
    if limit_c is not None and temp_c >= limit_c:
        return "throttling"
    if limit_c is not None and temp_c >= (limit_c - 10.0):
        return "warm"
    return "nominal"


def evaluate_machine_telemetry(
    samples: list[TeasFixtureSample | dict[str, Any]],
    *,
    now_utc: str,
    reservations: Optional[list[dict[str, Any]]] = None,
    p04a_findings: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Evaluate one machine's Teas-compatible telemetry series against reservations.

    Guarantees:
    - Distinguishes `unknown` vs `idle` strictly (never coerces missing/stale to 0/idle).
    - Computes throttle deltas across consecutive samples and flags counter resets.
    - Separates observed use, manual workloads, and outstanding reservations.
    - Marks idle reserved devices (`occupancy_state='idle_reserved'`) without releasing them.
    - P04a findings NEVER infer or trigger reservation release or workload placement!
    """
    if not samples:
        raise ObservationError("At least one Teas fixture sample is required.")
    now_norm = normalize_utc(now_utc)
    if now_norm is None:
        raise ObservationError("now_utc must be a valid UTC timestamp.")
    now_dt = parse_utc(now_norm)
    assert now_dt is not None

    parsed = [
        s if isinstance(s, TeasFixtureSample) else parse_teas_fixture_sample(s)
        for s in samples
    ]
    parsed.sort(key=lambda s: parse_utc(s.observed_at_utc))  # type: ignore[arg-type,return-value]

    machine_uid = parsed[-1].machine_uid
    if any(s.machine_uid != machine_uid for s in parsed):
        raise ObservationError("All samples in evaluate_machine_telemetry must belong to one machine_uid.")

    latest = parsed[-1]
    prev = parsed[-2] if len(parsed) >= 2 else None
    same_boot = (prev is not None) and (prev.host_boot_id == latest.host_boot_id)

    obs_dt = parse_utc(latest.observed_at_utc)
    assert obs_dt is not None
    age_seconds = round(max(0.0, (now_dt - obs_dt).total_seconds()), 3)
    is_stale = age_seconds > latest.stale_after_seconds
    if latest.coverage_status in {"unavailable", "denied", "unknown"}:
        freshness_status = "unknown"
    elif is_stale:
        freshness_status = "stale"
    else:
        freshness_status = "fresh"

    uncertainty: list[str] = list(latest.uncertainty_notes)
    if is_stale:
        uncertainty.append(
            f"Telemetry is stale (age {age_seconds}s > {latest.stale_after_seconds}s); availability treated as unknown."
        )
    if latest.coverage_status != "complete":
        uncertainty.append(f"Telemetry coverage is {latest.coverage_status!r}.")

    # Reservations for this machine (strictly read-only; NEVER auto-released)
    active_reservations = [
        dict(r) for r in (reservations or [])
        if r.get("machine_uid", machine_uid) == machine_uid and r.get("state", "reserved") == "reserved"
    ]
    reserved_cpu_total = round(sum(float(r.get("cpu_cores") or 0.0) for r in active_reservations), 3)
    reserved_ram_total = round(sum(float(r.get("memory_gb") or 0.0) for r in active_reservations), 3)
    reserved_gpu_map: dict[int, list[dict[str, Any]]] = {}
    for r in active_reservations:
        for gi in (r.get("gpu_indices") or []):
            reserved_gpu_map.setdefault(int(gi), []).append(r)

    # Manual workloads
    manual_cpu_total = round(sum(float(m.get("cpu_cores_used") or 0.0) for m in latest.manual_workloads), 3)
    manual_ram_total = round(sum(float(m.get("ram_gb_used") or 0.0) for m in latest.manual_workloads), 3)
    manual_gpu_map: dict[int, list[dict[str, Any]]] = {}
    for m in latest.manual_workloads:
        for gi in (m.get("gpu_indices") or []):
            manual_gpu_map.setdefault(int(gi), []).append(m)

    # CPU throttle delta & thermal state
    cpu_delta, cpu_reset, cpu_reset_note = _compute_counter_delta(
        prev.cpu_throttle_events_total if prev else None,
        latest.cpu_throttle_events_total,
        same_boot=same_boot,
    )
    if cpu_reset_note:
        uncertainty.append(f"CPU throttle counter: {cpu_reset_note}")
    cpu_thermal = _thermal_state(
        latest.cpu_package_temp_c,
        latest.cpu_temp_limit_c,
        cpu_delta,
        sensor_status=latest.cpu_sensor_status,
        is_stale=is_stale,
    )
    if latest.cpu_sensor_status == "missing" or latest.cpu_package_temp_c is None:
        uncertainty.append("CPU package temperature sensor missing/unavailable; thermal state is unknown.")

    # CPU classes summary
    cpu_classes_out: list[dict[str, Any]] = []
    usable_cores_sum: Optional[int] = 0
    free_cores_sum: Optional[float] = 0.0
    for cls in latest.cpu_classes:
        cls_unknown = is_stale or cls.sensor_status != "ok" or cls.free_cores is None or cls.usable_cores is None
        if cls_unknown:
            usable_cores_sum = None if cls.usable_cores is None else usable_cores_sum
            free_cores_sum = None
            cls_activity = "unknown"
        else:
            if usable_cores_sum is not None:
                usable_cores_sum += cls.usable_cores  # type: ignore[operator]
            if free_cores_sum is not None:
                free_cores_sum += cls.free_cores  # type: ignore[operator]
            if cls.observed_used_cores is not None and cls.observed_used_cores == 0.0:
                cls_activity = "idle"
            elif cls.observed_used_cores is None and cls.free_cores == float(cls.usable_cores):
                cls_activity = "idle"
            else:
                cls_activity = "busy"
        cpu_classes_out.append({
            **cls.to_dict(),
            "activity_state": cls_activity,
            "effective_free_cores": None if cls_unknown else cls.free_cores,
        })

    # Per-GPU evaluation
    prev_gpu_by_uid = {g.device_uid: g for g in (prev.gpus if prev else ())}
    gpus_out: list[dict[str, Any]] = []
    for gpu in latest.gpus:
        prev_g = prev_gpu_by_uid.get(gpu.device_uid)
        g_delta, g_reset, g_reset_note = _compute_counter_delta(
            prev_g.throttle_events_total if prev_g else None,
            gpu.throttle_events_total,
            same_boot=same_boot,
        )
        if g_reset_note:
            uncertainty.append(f"GPU {gpu.device_uid} throttle counter: {g_reset_note}")

        sensor_missing = gpu.sensor_status in {"missing", "unavailable", "unknown"}
        if sensor_missing:
            uncertainty.append(f"GPU {gpu.device_uid} sensor status is {gpu.sensor_status!r}; metrics marked unknown.")

        g_thermal = _thermal_state(
            gpu.temperature_c,
            gpu.temp_limit_c,
            g_delta,
            sensor_status=gpu.sensor_status,
            is_stale=is_stale,
        )
        g_reservations = reserved_gpu_map.get(gpu.device_index, [])
        g_manual = manual_gpu_map.get(gpu.device_index, [])
        is_reserved = len(g_reservations) > 0

        # Distinguish unknown vs idle vs idle_reserved vs active_reserved vs active_manual vs active_unreserved
        if is_stale or sensor_missing or gpu.gpu_util_pct is None:
            observed_activity = "unknown"
            occupancy_state = "reserved_telemetry_unknown" if is_reserved else "unknown"
        elif gpu.gpu_util_pct == 0.0 and (gpu.vram_observed_used_mb is None or gpu.vram_observed_used_mb <= 64):
            observed_activity = "idle"
            occupancy_state = "idle_reserved" if is_reserved else "idle"
        else:
            observed_activity = "active"
            if is_reserved:
                occupancy_state = "active_reserved"
            elif g_manual:
                occupancy_state = "active_manual"
            else:
                occupancy_state = "active_unattributed"

        if occupancy_state == "idle_reserved":
            uncertainty.append(
                f"GPU {gpu.device_uid} is observed idle but holds {len(g_reservations)} active reservation(s); "
                "not treated as free and never auto-released."
            )

        gpus_out.append({
            **gpu.to_dict(),
            "throttle_delta": g_delta,
            "counter_reset_detected": g_reset,
            "thermal_state": g_thermal,
            "observed_activity": observed_activity,
            "occupancy_state": occupancy_state,
            "is_reserved": is_reserved,
            "reservation_count": len(g_reservations),
            "reservation_uids": [r.get("allocation_uid") for r in g_reservations],
            "manual_workloads": g_manual,
            "available_for_unreserved_use": False if (is_reserved or observed_activity != "idle") else True,
        })

    # Contextual P04a linkage (strictly informational — NEVER releases reservations!)
    machine_p04a = [
        f for f in (p04a_findings or [])
        if f.get("machine_uid") == machine_uid and f.get("status") != "resolved"
    ]
    if machine_p04a and active_reservations:
        uncertainty.append(
            f"{len(machine_p04a)} active P04a finding(s) present on {latest.machine_alias}; "
            "reservations remain strictly intact (zero inferred release from P04a)."
        )

    # Effective unreserved CPU/RAM (unknown if stale or underlying free unknown)
    if is_stale or free_cores_sum is None:
        unreserved_free_cpu = None
    else:
        unreserved_free_cpu = round(max(0.0, free_cores_sum - reserved_cpu_total), 3)

    if is_stale or latest.ram_free_gb is None:
        unreserved_free_ram = None
    else:
        unreserved_free_ram = round(max(0.0, latest.ram_free_gb - reserved_ram_total), 3)

    return {
        "teas_schema_version": latest.teas_schema_version,
        "machine_uid": machine_uid,
        "machine_alias": latest.machine_alias,
        "host_boot_id": latest.host_boot_id,
        "source": latest.source,
        "observed_at_utc": latest.observed_at_utc,
        "evaluated_at_utc": now_norm,
        "age_seconds": age_seconds,
        "freshness_status": freshness_status,
        "is_stale": is_stale,
        "coverage_status": latest.coverage_status,
        "cpu": {
            "classes": cpu_classes_out,
            "usable_cores_total": usable_cores_sum,
            "observed_free_cores_total": None if is_stale else free_cores_sum,
            "reserved_cores_total": reserved_cpu_total,
            "manual_used_cores_total": manual_cpu_total,
            "effective_unreserved_free_cores": unreserved_free_cpu,
            "package_temp_c": None if is_stale else latest.cpu_package_temp_c,
            "temp_limit_c": latest.cpu_temp_limit_c,
            "throttle_events_total": latest.cpu_throttle_events_total,
            "throttle_delta": cpu_delta,
            "counter_reset_detected": cpu_reset,
            "thermal_state": cpu_thermal,
            "sensor_status": latest.cpu_sensor_status,
        },
        "memory_and_scratch": {
            "ram_total_gb": latest.ram_total_gb,
            "ram_usable_gb": latest.ram_usable_gb,
            "ram_free_gb": None if is_stale else latest.ram_free_gb,
            "ram_observed_used_gb": None if is_stale else latest.ram_observed_used_gb,
            "ram_reserved_gb": reserved_ram_total,
            "ram_manual_used_gb": manual_ram_total,
            "ram_effective_unreserved_free_gb": unreserved_free_ram,
            "scratch_total_gb": latest.scratch_total_gb,
            "scratch_free_gb": None if is_stale else latest.scratch_free_gb,
        },
        "gpus": gpus_out,
        "reservations": {
            "count": len(active_reservations),
            "items": active_reservations,
            "auto_released_count": 0,
            "p04a_inferred_release_allowed": False,
        },
        "manual_workloads": list(latest.manual_workloads),
        "contextual_p04a_finding_uids": [f.get("finding_uid") for f in machine_p04a],
        "placement_decision_made": False,
        "uncertainty_notes": uncertainty,
    }
