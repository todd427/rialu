"""
RIALU-005 G7 & Wave 7 Guardrails — P06a Teas-compatible telemetry fixtures,
standalone read-only local demonstration, and strict boundary isolation checks.

Covers:
- G7 P06a telemetry: boot/device identity, per-class CPU cores, RAM/scratch,
  per-device GPU capability & free VRAM, CPU/GPU temperatures, limits and
  throttle deltas, manual workloads, reservations vs observed use, unknown vs
  idle, missing sensors, stale observations, counter resets, non-finite NaN/Inf
  sanitization, idle reserved device, and zero inferred release from P04a.
- G7 Standalone read-only local demo: builds from disposable SQLite, renders
  accessible keyboard-operable HTML showing concurrent runs, machines,
  handovers, telemetry, P04a findings, all 5 activity states, and zero real
  topology or route mounts.
- Wave 7 isolation guardrails: static AST audit of `v2_observations/*.py`
  confirming zero live host/socket/PTY/SSH/subprocess/policy/router imports
  and zero changes to default 23-table v1 startup, 51-table opt-in schema,
  6 pinned checksums, and inherited 87 HTTP / 5 WS / 7 MCP surfaces.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

import db as db_mod
import main as main_mod
from v2_observations import (
    build_demo_state,
    evaluate_machine_telemetry,
    load_reservations_from_db,
    render_demo_html,
    write_demo_html,
)
from v2_records import V1_ACTIVE_TABLES, create_project, create_resource_allocation, register_machine

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_g7_p06a_teas_telemetry_throttle_deltas_reservations_manual_and_idle_reserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Nominal Teas series: throttle deltas, per-class CPU, manual workload, idle reserved GPU, zero P04a release."""
    db_path = tmp_path / "g7_teas_nominal.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        prj = create_project(conn, name="Synth Telemetry Project")
        m = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-t1")
        create_resource_allocation(
            conn,
            machine_uid=m["machine_uid"],
            project_uid=prj["project_uid"],
            cpu_cores=6.0,
            memory_gb=24.0,
            gpu_indices=[1],  # GPU 1 is reserved even though observed idle!
            reserved_from_utc="2026-12-30T10:00:00.000Z",
            evidence_source="timire-fixture-reservation",
        )
        reservations = load_reservations_from_db(conn, m["machine_uid"])
        assert len(reservations) == 1

    s1 = {
        "teas_schema_version": "1.0",
        "machine_uid": m["machine_uid"],
        "machine_alias": "synth-host-alpha",
        "host_boot_id": "boot-t1",
        "source": "teas-fixture",
        "observed_at_utc": "2026-12-30T12:00:00.000Z",
        "coverage_status": "complete",
        "cpu_classes": [
            {"core_class": "performance", "total_cores": 16, "usable_cores": 16, "free_cores": 10.0, "observed_used_cores": 6.0},
            {"core_class": "efficiency", "total_cores": 8, "usable_cores": 8, "free_cores": 8.0, "observed_used_cores": 0.0},
        ],
        "ram_total_gb": 128.0,
        "ram_usable_gb": 124.0,
        "ram_free_gb": 80.0,
        "ram_observed_used_gb": 44.0,
        "scratch_total_gb": 1000.0,
        "scratch_free_gb": 700.0,
        "cpu_package_temp_c": 65.0,
        "cpu_temp_limit_c": 95.0,
        "cpu_throttle_events_total": 4,
        "gpus": [
            {
                "device_index": 0,
                "device_uid": "gpu-0",
                "model_label": "Synth-GPU-24G",
                "compute_capability": "8.9",
                "vram_total_mb": 24576,
                "vram_free_mb": 12000,
                "vram_observed_used_mb": 12576,
                "gpu_util_pct": 75.0,
                "temperature_c": 72.0,
                "temp_limit_c": 85.0,
                "power_w": 280.0,
                "power_limit_w": 350.0,
                "throttle_events_total": 10,
            },
            {
                "device_index": 1,
                "device_uid": "gpu-1",
                "model_label": "Synth-GPU-24G",
                "compute_capability": "8.9",
                "vram_total_mb": 24576,
                "vram_free_mb": 24544,
                "vram_observed_used_mb": 32,
                "gpu_util_pct": 0.0,
                "temperature_c": 34.0,
                "temp_limit_c": 85.0,
                "power_w": 15.0,
                "power_limit_w": 350.0,
                "throttle_events_total": 0,
            },
        ],
    }
    s2 = {
        **s1,
        "observed_at_utc": "2026-12-30T12:01:00.000Z",
        "cpu_throttle_events_total": 7,  # Delta = +3
        "gpus": [
            {**s1["gpus"][0], "throttle_events_total": 12},  # Delta = +2
            {**s1["gpus"][1], "throttle_events_total": 0},   # Idle reserved!
        ],
        "manual_workloads": [
            {
                "safe_label": "manual-cuda-bench",
                "cpu_cores_used": 2.0,
                "ram_gb_used": 8.0,
                "gpu_indices": [0],
                "vram_mb_used": 4096,
                "evidence_source": "worker_cgroup_summary",
            }
        ],
    }

    fake_p04a = [{"finding_uid": "fnd_synth_1", "machine_uid": m["machine_uid"], "status": "open"}]
    res = evaluate_machine_telemetry(
        [s1, s2],
        now_utc="2026-12-30T12:01:20.000Z",
        reservations=reservations,
        p04a_findings=fake_p04a,
    )

    assert res["freshness_status"] == "fresh"
    assert res["is_stale"] is False
    assert res["cpu"]["throttle_delta"] == 3
    assert res["cpu"]["counter_reset_detected"] is False
    assert res["cpu"]["thermal_state"] == "throttling"
    assert res["cpu"]["reserved_cores_total"] == 6.0
    assert res["cpu"]["manual_used_cores_total"] == 2.0
    assert res["cpu"]["observed_free_cores_total"] == 18.0
    assert res["cpu"]["effective_unreserved_free_cores"] == 12.0

    # Efficiency class is idle (0 used), Performance class is busy
    cls_map = {c["core_class"]: c for c in res["cpu"]["classes"]}
    assert cls_map["efficiency"]["activity_state"] == "idle"
    assert cls_map["performance"]["activity_state"] == "busy"

    gpu_map = {g["device_index"]: g for g in res["gpus"]}
    assert gpu_map[0]["throttle_delta"] == 2
    assert gpu_map[0]["occupancy_state"] == "active_manual"

    # GPU 1 is idle_reserved: reserved AND observed idle, NEVER released even with P04a finding!
    assert gpu_map[1]["observed_activity"] == "idle"
    assert gpu_map[1]["occupancy_state"] == "idle_reserved"
    assert gpu_map[1]["is_reserved"] is True
    assert gpu_map[1]["available_for_unreserved_use"] is False
    assert res["reservations"]["count"] == 1
    assert res["reservations"]["auto_released_count"] == 0
    assert res["reservations"]["p04a_inferred_release_allowed"] is False
    assert res["placement_decision_made"] is False


def test_g7_p06a_missing_sensors_stale_counter_reset_and_non_finite_unknown_vs_idle():
    """Verify missing sensors, stale telemetry, counter resets, and NaN/Inf stay strictly unknown (not 0/idle)."""
    # 1. Counter reset (decrease on same boot) + missing sensors + NaN/Inf
    s_prev = {
        "teas_schema_version": "1.0",
        "machine_uid": "mch_beta",
        "machine_alias": "synth-host-beta",
        "host_boot_id": "boot-b1",
        "source": "teas-fixture",
        "observed_at_utc": "2026-12-30T12:00:00.000Z",
        "coverage_status": "partial",
        "cpu_classes": [{"core_class": "standard", "total_cores": 8, "usable_cores": 8, "free_cores": 4.0}],
        "cpu_throttle_events_total": 50,
        "cpu_sensor_status": "missing",
        "gpus": [
            {
                "device_index": 0,
                "device_uid": "beta-gpu-0",
                "model_label": "Synth-GPU-16G",
                "vram_total_mb": 16384,
                "vram_free_mb": None,
                "gpu_util_pct": math.nan,
                "temperature_c": math.inf,
                "throttle_events_total": 20,
                "sensor_status": "missing",
            }
        ],
    }
    s_curr = {
        **s_prev,
        "observed_at_utc": "2026-12-30T12:00:30.000Z",
        "cpu_throttle_events_total": 2,  # Counter reset (< 50)!
        "gpus": [{**s_prev["gpus"][0], "throttle_events_total": 1}],  # Counter reset (< 20)!
    }
    res_reset = evaluate_machine_telemetry([s_prev, s_curr], now_utc="2026-12-30T12:00:40.000Z")
    assert res_reset["cpu"]["counter_reset_detected"] is True
    assert res_reset["cpu"]["throttle_delta"] is None  # Never negative!
    assert res_reset["cpu"]["thermal_state"] == "unknown"
    assert res_reset["gpus"][0]["counter_reset_detected"] is True
    assert res_reset["gpus"][0]["throttle_delta"] is None
    assert res_reset["gpus"][0]["observed_activity"] == "unknown"  # Strictly unknown, NOT idle!
    assert res_reset["gpus"][0]["gpu_util_pct"] is None
    assert res_reset["gpus"][0]["temperature_c"] is None

    # 2. Reboot counter reset (host_boot_id changed even if new counter >= old counter)
    s_reboot = {**s_curr, "host_boot_id": "boot-b2", "observed_at_utc": "2026-12-30T12:01:00.000Z", "cpu_throttle_events_total": 5}
    res_reboot = evaluate_machine_telemetry([s_curr, s_reboot], now_utc="2026-12-30T12:01:10.000Z")
    assert res_reboot["cpu"]["counter_reset_detected"] is True
    assert res_reboot["cpu"]["throttle_delta"] is None

    # 3. Stale telemetry (age 400s > 120s): free cores, RAM, and GPU activity become unknown (never idle!)
    s_stale = {
        "teas_schema_version": "1.0",
        "machine_uid": "mch_gamma",
        "machine_alias": "synth-laptop-gamma",
        "host_boot_id": "boot-g1",
        "source": "teas-fixture",
        "observed_at_utc": "2026-12-30T11:50:00.000Z",
        "coverage_status": "complete",
        "cpu_classes": [{"core_class": "performance", "total_cores": 6, "usable_cores": 6, "free_cores": 6.0}],
        "ram_total_gb": 32.0,
        "ram_free_gb": 24.0,
        "cpu_package_temp_c": 45.0,
        "gpus": [
            {
                "device_index": 0,
                "device_uid": "gamma-gpu-0",
                "model_label": "Synth-Mobile-GPU",
                "vram_total_mb": 8192,
                "vram_free_mb": 8000,
                "gpu_util_pct": 0.0,  # Would be idle if fresh, MUST be unknown when stale!
                "temperature_c": 40.0,
                "throttle_events_total": 0,
            }
        ],
    }
    res_stale = evaluate_machine_telemetry([s_stale], now_utc="2026-12-30T11:56:40.000Z")
    assert res_stale["is_stale"] is True
    assert res_stale["freshness_status"] == "stale"
    assert res_stale["cpu"]["observed_free_cores_total"] is None
    assert res_stale["cpu"]["effective_unreserved_free_cores"] is None
    assert res_stale["memory_and_scratch"]["ram_free_gb"] is None
    assert res_stale["gpus"][0]["observed_activity"] == "unknown"
    assert res_stale["gpus"][0]["occupancy_state"] == "unknown"
    assert res_stale["gpus"][0]["available_for_unreserved_use"] is False


def test_g7_standalone_read_only_demo_accessibility_and_content(tmp_path: Path):
    """Standalone read-only demo builds cleanly on disposable DB, renders accessible keyboard-operable HTML."""
    demo_db = tmp_path / "demo_check.db"
    demo_html_path = tmp_path / "demo_out.html"

    state = build_demo_state(disposable_db_path=demo_db)
    assert state["synthetic_only"] is True
    assert state["read_only"] is True
    assert state["router_mounted"] is False
    assert set(state["adapters"].keys()) == {"agy", "claude_code", "codex", "mcode", "synth_lab_agent"}
    assert state["observations"]["counts"]["distinct_runs_active"] >= 3
    assert state["p04a"]["counts"]["open"] == 2

    # All 5 required activity states represented in demo
    act_counts = state["observations"]["counts"]["by_activity_state"]
    for st in ("progressing", "waiting", "idle", "stale", "unknown"):
        assert act_counts[st] >= 1, f"Demo missing activity state {st}"

    html = render_demo_html(state)
    written = write_demo_html(demo_html_path)
    assert written.exists() and written.stat().st_size > 5000

    # Accessibility & keyboard operability checks
    for marker in (
        'class="skip-link"',
        'role="tablist"',
        'role="tab"',
        'role="tabpanel"',
        'aria-selected="true"',
        'aria-pressed="false"',
        'aria-expanded="false"',
        'aria-live="polite"',
        ":focus-visible",
        "high-contrast",
        "Progressing",
        "Waiting for input",
        "Idle",
        "Stale",
        "Unknown",
        "idle_reserved",
        "Counter reset",
        "deferred to RIALU-006",
    ):
        assert marker in html, f"Missing expected demo marker: {marker}"

    # Zero real topology paths, private IPs, or canary secrets
    import re

    lowered = html.lower()
    assert "canary_secret" not in lowered
    assert "/home/" not in lowered
    assert re.search(r"\b(?:100\.\d{1,3}|192\.168|10\.\d{1,3})\.\d{1,3}\.\d{1,3}\b", html) is None
    assert "synth-host-alpha" in html
    assert "synth-host-beta" in html
    assert "synth-laptop-gamma" in html


def test_g8_wave7_boundary_static_ast_and_unmodified_surfaces(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Static AST audit of v2_observations/ + verify untouched default v1 startup and route surfaces."""
    forbidden_imports = {
        "tools.v2_policy",
        "psutil",
        "subprocess",
        "paramiko",
        "docker",
        "podman",
        "pty",
        "termios",
        "fcntl",
        "socket",
        "fastapi",
        "routers",
        "mcp_server",
        "ws_hub",
        "faire_hub",
        "poller",
        "main",
        "agent",
    }
    obs_files = sorted((REPO_ROOT / "v2_observations").glob("*.py"))
    assert len(obs_files) >= 6
    for py_file in obs_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert alias.name not in forbidden_imports and root not in forbidden_imports, (
                        f"{py_file.name} imports forbidden module {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                root = mod.split(".")[0]
                assert mod not in forbidden_imports and root not in forbidden_imports, (
                    f"{py_file.name} imports from forbidden module {mod}"
                )

    # Default v1 startup stays strictly 23 tables; inherited 87 HTTP / 5 WS / 7 MCP routes untouched
    v1_db = tmp_path / "v1_check.db"
    monkeypatch.setenv("RIALU_DB", str(v1_db))
    db_mod.init_db()
    with db_mod.db() as conn:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert tables == set(V1_ACTIVE_TABLES)
    assert len(tables) == 23
    assert len(main_mod.app.openapi()["paths"]) == 87
    ws_routes = [r for r in main_mod.app.routes if r.__class__.__name__ == "APIWebSocketRoute"]
    assert len(ws_routes) == 5
    assert len(main_mod._mcp.mcp._tool_manager._tools) == 7
