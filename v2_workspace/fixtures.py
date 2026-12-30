"""
v2_workspace/fixtures.py — Unified synthetic seed composing RIALU-002 (v2_ideas)
and RIALU-005 (v2_observations) onto ONE disposable v2-initialized SQLite DB.

All telemetry samples, P04a snapshots/acknowledgements, observation heartbeats,
handover checkpoints, ideas, investigations, contributions, and proposal-only
DEC-001 decisions are durably persisted inside SQLite so fresh connections and
restarts reconstruct identical state cleanly.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from v2_ideas.demo_fixtures import seed_end_to_end_fixture
from v2_observations.fixtures import build_synthetic_demo_bundle
from v2_observations.telemetry import record_telemetry_sample


def _build_persisted_teas_samples(
    *,
    m_alpha_uid: str,
    m_beta_uid: str,
    m_laptop_uid: str,
) -> list[tuple[str, dict[str, Any]]]:
    """Deterministic Teas-compatible fixture samples persisted into `v2_events`."""
    return [
        (
            "ws-teas-alpha-1",
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_alpha_uid,
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-alpha-02",
                "source": "teas-fixture-v1",
                "observed_at_utc": "2026-12-30T12:13:40.000Z",
                "coverage_status": "complete",
                "cpu_classes": [
                    {"core_class": "performance", "total_cores": 16, "usable_cores": 16, "free_cores": 6.0, "observed_used_cores": 10.0},
                    {"core_class": "efficiency", "total_cores": 8, "usable_cores": 8, "free_cores": 8.0, "observed_used_cores": 0.0},
                ],
                "ram_total_gb": 128.0,
                "ram_usable_gb": 124.0,
                "ram_free_gb": 68.0,
                "ram_observed_used_gb": 56.0,
                "scratch_total_gb": 2000.0,
                "scratch_free_gb": 1420.0,
                "cpu_package_temp_c": 64.0,
                "cpu_temp_limit_c": 95.0,
                "cpu_throttle_events_total": 10,
                "gpus": [
                    {
                        "device_index": 0,
                        "device_uid": "synth-alpha-gpu0",
                        "model_label": "Synth-GPU-24G",
                        "compute_capability": "8.9",
                        "vram_total_mb": 24576,
                        "vram_free_mb": 6144,
                        "vram_observed_used_mb": 18432,
                        "gpu_util_pct": 91.0,
                        "temperature_c": 73.0,
                        "temp_limit_c": 85.0,
                        "power_w": 310.0,
                        "power_limit_w": 350.0,
                        "throttle_events_total": 2,
                    },
                    {
                        "device_index": 1,
                        "device_uid": "synth-alpha-gpu1",
                        "model_label": "Synth-GPU-24G",
                        "compute_capability": "8.9",
                        "vram_total_mb": 24576,
                        "vram_free_mb": 24544,
                        "vram_observed_used_mb": 32,
                        "gpu_util_pct": 0.0,
                        "temperature_c": 34.0,
                        "temp_limit_c": 85.0,
                        "power_w": 18.0,
                        "power_limit_w": 350.0,
                        "throttle_events_total": 0,
                    },
                ],
            },
        ),
        (
            "ws-teas-alpha-2",
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_alpha_uid,
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-alpha-02",
                "source": "teas-fixture-v1",
                "observed_at_utc": "2026-12-30T12:14:40.000Z",
                "coverage_status": "complete",
                "cpu_classes": [
                    {"core_class": "performance", "total_cores": 16, "usable_cores": 16, "free_cores": 5.0, "observed_used_cores": 11.0},
                    {"core_class": "efficiency", "total_cores": 8, "usable_cores": 8, "free_cores": 8.0, "observed_used_cores": 0.0},
                ],
                "ram_total_gb": 128.0,
                "ram_usable_gb": 124.0,
                "ram_free_gb": 66.0,
                "ram_observed_used_gb": 58.0,
                "scratch_total_gb": 2000.0,
                "scratch_free_gb": 1418.0,
                "cpu_package_temp_c": 67.0,
                "cpu_temp_limit_c": 95.0,
                "cpu_throttle_events_total": 11,
                "gpus": [
                    {
                        "device_index": 0,
                        "device_uid": "synth-alpha-gpu0",
                        "model_label": "Synth-GPU-24G",
                        "compute_capability": "8.9",
                        "vram_total_mb": 24576,
                        "vram_free_mb": 5800,
                        "vram_observed_used_mb": 18776,
                        "gpu_util_pct": 94.0,
                        "temperature_c": 75.0,
                        "temp_limit_c": 85.0,
                        "power_w": 318.0,
                        "power_limit_w": 350.0,
                        "throttle_events_total": 3,
                    },
                    {
                        "device_index": 1,
                        "device_uid": "synth-alpha-gpu1",
                        "model_label": "Synth-GPU-24G",
                        "compute_capability": "8.9",
                        "vram_total_mb": 24576,
                        "vram_free_mb": 24544,
                        "vram_observed_used_mb": 32,
                        "gpu_util_pct": 0.0,
                        "temperature_c": 35.0,
                        "temp_limit_c": 85.0,
                        "power_w": 19.0,
                        "power_limit_w": 350.0,
                        "throttle_events_total": 0,
                    },
                ],
                "manual_workloads": [
                    {
                        "safe_label": "manual-notebook-kernel",
                        "cpu_cores_used": 2.0,
                        "ram_gb_used": 6.0,
                        "gpu_indices": [],
                        "evidence_source": "worker_cgroup_summary",
                    }
                ],
            },
        ),
        (
            "ws-teas-beta-1",
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_beta_uid,
                "machine_alias": "synth-host-beta",
                "host_boot_id": "boot-beta-01",
                "source": "teas-fixture-v1",
                "observed_at_utc": "2026-12-30T12:13:50.000Z",
                "coverage_status": "partial",
                "cpu_classes": [
                    {"core_class": "standard", "total_cores": 12, "usable_cores": 12, "free_cores": 8.0, "observed_used_cores": 4.0},
                ],
                "ram_total_gb": 64.0,
                "ram_usable_gb": 62.0,
                "ram_free_gb": 44.0,
                "ram_observed_used_gb": 18.0,
                "scratch_total_gb": 1000.0,
                "scratch_free_gb": 780.0,
                "cpu_package_temp_c": None,
                "cpu_temp_limit_c": 90.0,
                "cpu_throttle_events_total": 50,
                "cpu_sensor_status": "missing",
                "gpus": [
                    {
                        "device_index": 0,
                        "device_uid": "synth-beta-gpu0",
                        "model_label": "Synth-GPU-16G",
                        "compute_capability": "8.6",
                        "vram_total_mb": 16384,
                        "vram_free_mb": None,
                        "vram_observed_used_mb": None,
                        "gpu_util_pct": None,
                        "temperature_c": None,
                        "temp_limit_c": 83.0,
                        "power_w": None,
                        "power_limit_w": 250.0,
                        "throttle_events_total": 12,
                        "sensor_status": "missing",
                    }
                ],
            },
        ),
        (
            "ws-teas-beta-2",
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_beta_uid,
                "machine_alias": "synth-host-beta",
                "host_boot_id": "boot-beta-01",
                "source": "teas-fixture-v1",
                "observed_at_utc": "2026-12-30T12:14:50.000Z",
                "coverage_status": "partial",
                "cpu_classes": [
                    {"core_class": "standard", "total_cores": 12, "usable_cores": 12, "free_cores": 8.0, "observed_used_cores": 4.0},
                ],
                "ram_total_gb": 64.0,
                "ram_usable_gb": 62.0,
                "ram_free_gb": 44.0,
                "ram_observed_used_gb": 18.0,
                "scratch_total_gb": 1000.0,
                "scratch_free_gb": 780.0,
                "cpu_package_temp_c": None,
                "cpu_temp_limit_c": 90.0,
                "cpu_throttle_events_total": 4,
                "cpu_sensor_status": "missing",
                "gpus": [
                    {
                        "device_index": 0,
                        "device_uid": "synth-beta-gpu0",
                        "model_label": "Synth-GPU-16G",
                        "compute_capability": "8.6",
                        "vram_total_mb": 16384,
                        "vram_free_mb": None,
                        "vram_observed_used_mb": None,
                        "gpu_util_pct": None,
                        "temperature_c": None,
                        "temp_limit_c": 83.0,
                        "power_w": None,
                        "power_limit_w": 250.0,
                        "throttle_events_total": 0,
                        "sensor_status": "missing",
                    }
                ],
            },
        ),
        (
            "ws-teas-laptop-1",
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_laptop_uid,
                "machine_alias": "synth-laptop-gamma",
                "host_boot_id": "boot-gamma-09",
                "source": "teas-fixture-v1",
                "observed_at_utc": "2026-12-30T12:08:00.000Z",
                "coverage_status": "complete",
                "stale_after_seconds": 120.0,
                "cpu_classes": [
                    {"core_class": "performance", "total_cores": 6, "usable_cores": 6, "free_cores": 6.0, "observed_used_cores": 0.0},
                    {"core_class": "efficiency", "total_cores": 8, "usable_cores": 8, "free_cores": 8.0, "observed_used_cores": 0.0},
                ],
                "ram_total_gb": 32.0,
                "ram_usable_gb": 30.0,
                "ram_free_gb": 22.0,
                "ram_observed_used_gb": 8.0,
                "scratch_total_gb": 500.0,
                "scratch_free_gb": 310.0,
                "cpu_package_temp_c": 46.0,
                "cpu_temp_limit_c": 95.0,
                "cpu_throttle_events_total": 0,
                "gpus": [
                    {
                        "device_index": 0,
                        "device_uid": "synth-gamma-gpu0",
                        "model_label": "Synth-Mobile-8G",
                        "compute_capability": "8.9",
                        "vram_total_mb": 8192,
                        "vram_free_mb": 7900,
                        "vram_observed_used_mb": 292,
                        "gpu_util_pct": 0.0,
                        "temperature_c": 41.0,
                        "temp_limit_c": 85.0,
                        "power_w": 10.0,
                        "power_limit_w": 115.0,
                        "throttle_events_total": 0,
                    }
                ],
            },
        ),
    ]


def seed_unified_workspace_fixture(conn: sqlite3.Connection) -> dict[str, Any]:
    """Seed both RIALU-002 and RIALU-005 synthetic fixtures into one disposable v2 SQLite DB."""
    ideas_seed = seed_end_to_end_fixture(conn)
    obs_seed = build_synthetic_demo_bundle(conn)

    # Extract machine UIDs & project UIDs created by RIALU-005 fixture
    machines_by_alias = {
        m["machine_alias"]: m["machine_uid"]
        for m in obs_seed["observations"]["machines"]
    }
    m_alpha_uid = machines_by_alias["synth-host-alpha"]
    m_beta_uid = machines_by_alias["synth-host-beta"]
    m_laptop_uid = machines_by_alias["synth-laptop-gamma"]

    for evt_id, sample in _build_persisted_teas_samples(
        m_alpha_uid=m_alpha_uid,
        m_beta_uid=m_beta_uid,
        m_laptop_uid=m_laptop_uid,
    ):
        record_telemetry_sample(conn, sample, source_event_id=evt_id)

    prj_rows = conn.execute(
        "SELECT project_uid, name FROM v2_projects ORDER BY created_at_utc ASC"
    ).fetchall()
    projects_by_name = {str(r["name"]): str(r["project_uid"]) for r in prj_rows}

    return {
        "as_of_utc": obs_seed["generated_at_utc"],
        "ideas_seed": ideas_seed,
        "obs_seed": obs_seed,
        "machines_by_alias": machines_by_alias,
        "projects_by_name": projects_by_name,
    }
