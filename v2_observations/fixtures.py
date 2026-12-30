"""
v2_observations/fixtures.py — Deterministic synthetic fixture scenarios for
RIALU-005 testing and the standalone read-only local demonstration.

100% synthetic host aliases (`synth-host-alpha`, `synth-host-beta`,
`synth-laptop-gamma`), synthetic projects, synthetic repo names, and synthetic
UTC timestamps. Zero real host topology, zero live secrets, zero live calls.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from v2_observations.adapters import build_default_registry
from v2_observations.lineage import ObservationLedger
from v2_observations.p04a import (
    P04aDetectorConfig,
    P04aDryRunDetector,
    ScopedReportPolicy,
)
from v2_observations.telemetry import evaluate_machine_telemetry
from v2_records.repository import (
    add_repository,
    add_worktree,
    create_attempt,
    create_brief_revision,
    create_project,
    create_resource_allocation,
    create_run,
    create_session,
    register_machine,
)


def build_synthetic_demo_bundle(conn: sqlite3.Connection) -> dict[str, Any]:
    """Populate a disposable v2 SQLite DB with a comprehensive synthetic RIALU-005 scenario.

    Exercises:
    - 4+1 adapters (AGY, Codex, Claude Code, MCode + ExampleFifthAdapter), including
      supported, degraded unknown-version, and unsupported declarations.
    - 3 concurrent runs on `synth-host-alpha` for `synth-proj-alpha`, 1 run on
      `synth-host-beta`, a detached worker, an external view-only session, a
      laptop reconnect on `synth-laptop-gamma`, and all 5 distinct activity states
      (`progressing`, `waiting`, `idle`, `stale`, `unknown`).
    - AGY interruption -> Codex handover checkpoint retaining one brief & one run,
      plus an explicit retry attempt (distinct attempt_uid + inert held proposal).
    - P04a dry-run findings across Docker and Podman + host processes, with an
      acknowledged/excepted finding, clear progressing experiment, clear registered
      service, and source coverage states.
    - P06a Teas-compatible telemetry showing nominal GPU, idle reserved GPU,
      counter reset, missing sensor, stale laptop telemetry, and manual workload.
    """
    now_utc = "2026-12-30T12:15:00.000Z"

    # 1. Projects, repos, briefs, machines
    prj_alpha = create_project(
        conn,
        name="Synth Project Alpha",
        lifecycle_state="running",
        created_at_utc="2026-12-20T09:00:00.000Z",
    )
    prj_beta = create_project(
        conn,
        name="Synth Project Beta",
        lifecycle_state="development",
        created_at_utc="2026-12-21T09:00:00.000Z",
    )
    repo_alpha = add_repository(
        conn,
        project_uid=prj_alpha["project_uid"],
        full_name="synth-org/synth-alpha-sim",
        default_branch="main",
        is_primary=True,
        created_at_utc="2026-12-20T09:05:00.000Z",
    )
    brief_alpha = create_brief_revision(
        conn,
        project_uid=prj_alpha["project_uid"],
        repository_uid=repo_alpha["repository_uid"],
        repo_full_name="synth-org/synth-alpha-sim",
        brief_path="briefs/SYNTH-ALPHA-01.md",
        title="Synthetic Multi-Agent Sweep",
        scan_status="in-progress",
        commit_sha="aaaa1111bbbb2222cccc3333dddd4444eeee5555",
        content_sha256="sha256:synth-brief-alpha-01",
        recorded_at_utc="2026-12-29T10:00:00.000Z",
    )

    m_alpha = register_machine(
        conn,
        machine_name="synth-host-alpha",
        host_boot_id="boot-alpha-02",
        observed_liveness="alive",
        last_contact_utc="2026-12-30T12:14:40.000Z",
        created_at_utc="2026-12-01T00:00:00.000Z",
    )
    m_beta = register_machine(
        conn,
        machine_name="synth-host-beta",
        host_boot_id="boot-beta-01",
        observed_liveness="alive",
        last_contact_utc="2026-12-30T12:14:50.000Z",
        created_at_utc="2026-12-01T00:00:00.000Z",
    )
    m_laptop = register_machine(
        conn,
        machine_name="synth-laptop-gamma",
        host_boot_id="boot-gamma-09",
        observed_liveness="stale",
        last_contact_utc="2026-12-30T12:08:00.000Z",
        created_at_utc="2026-12-01T00:00:00.000Z",
    )

    wt_1 = add_worktree(
        conn,
        repository_uid=repo_alpha["repository_uid"],
        machine_uid=m_alpha["machine_uid"],
        host_name="synth-host-alpha",
        worktree_path="/synth/wt/alpha-run-1",
        branch_name="exp/synth-sweep-1",
        head_commit="aaaa1111bbbb2222cccc3333dddd4444eeee5555",
        created_at_utc="2026-12-30T09:00:00.000Z",
    )
    wt_2 = add_worktree(
        conn,
        repository_uid=repo_alpha["repository_uid"],
        machine_uid=m_alpha["machine_uid"],
        host_name="synth-host-alpha",
        worktree_path="/synth/wt/alpha-run-2",
        branch_name="exp/synth-sweep-2",
        head_commit="bbbb2222cccc3333dddd4444eeee5555ffff6666",
        created_at_utc="2026-12-30T09:10:00.000Z",
    )

    # Runs & attempts
    run_1 = create_run(
        conn,
        project_uid=prj_alpha["project_uid"],
        brief_revision_uid=brief_alpha["brief_revision_uid"],
        repository_uid=repo_alpha["repository_uid"],
        worktree_uid=wt_1["worktree_uid"],
        machine_uid=m_alpha["machine_uid"],
        created_at_utc="2026-12-30T10:00:00.000Z",
    )
    att_1 = create_attempt(
        conn,
        run_uid=run_1["run_uid"],
        brief_revision_uid=brief_alpha["brief_revision_uid"],
        worktree_uid=wt_1["worktree_uid"],
        machine_uid=m_alpha["machine_uid"],
        created_at_utc="2026-12-30T10:00:05.000Z",
    )
    sess_agy = create_session(
        conn,
        project_uid=prj_alpha["project_uid"],
        run_uid=run_1["run_uid"],
        attempt_uid=att_1["attempt_uid"],
        machine_uid=m_alpha["machine_uid"],
        worktree_uid=wt_1["worktree_uid"],
        agent_kind="agy",
        agent_id="agy-2.0-fixture",
        host_boot_id="boot-alpha-02",
        process_generation="pgen_agy_initial",
        observed_liveness="alive",
        started_at_utc="2026-12-30T10:01:00.000Z",
    )

    run_2 = create_run(
        conn,
        project_uid=prj_alpha["project_uid"],
        brief_revision_uid=brief_alpha["brief_revision_uid"],
        repository_uid=repo_alpha["repository_uid"],
        worktree_uid=wt_2["worktree_uid"],
        machine_uid=m_alpha["machine_uid"],
        created_at_utc="2026-12-30T10:15:00.000Z",
    )
    att_2 = create_attempt(conn, run_uid=run_2["run_uid"], created_at_utc="2026-12-30T10:15:05.000Z")

    run_3 = create_run(
        conn,
        project_uid=prj_alpha["project_uid"],
        brief_revision_uid=brief_alpha["brief_revision_uid"],
        repository_uid=repo_alpha["repository_uid"],
        machine_uid=m_alpha["machine_uid"],
        created_at_utc="2026-12-30T10:30:00.000Z",
    )
    att_3 = create_attempt(conn, run_uid=run_3["run_uid"], created_at_utc="2026-12-30T10:30:05.000Z")

    run_beta = create_run(
        conn,
        project_uid=prj_beta["project_uid"],
        machine_uid=m_beta["machine_uid"],
        created_at_utc="2026-12-30T11:00:00.000Z",
    )
    att_beta = create_attempt(conn, run_uid=run_beta["run_uid"], created_at_utc="2026-12-30T11:00:05.000Z")

    # Resource reservations (including an idle reserved GPU on synth-host-alpha)
    res_gpu0 = create_resource_allocation(
        conn,
        machine_uid=m_alpha["machine_uid"],
        project_uid=prj_alpha["project_uid"],
        run_uid=run_1["run_uid"],
        cpu_cores=8.0,
        memory_gb=32.0,
        gpu_indices=[0],
        reserved_from_utc="2026-12-30T10:00:00.000Z",
        evidence_source="timire-fixture-reservation",
    )
    res_gpu1_idle = create_resource_allocation(
        conn,
        machine_uid=m_alpha["machine_uid"],
        project_uid=prj_alpha["project_uid"],
        run_uid=run_2["run_uid"],
        cpu_cores=4.0,
        memory_gb=16.0,
        gpu_indices=[1],
        reserved_from_utc="2026-12-30T10:15:00.000Z",
        evidence_source="timire-fixture-reservation",
    )

    # 2. Registry (4+1 adapters) + ObservationLedger
    registry = build_default_registry(include_example_fifth=True)
    ledger = ObservationLedger(registry, stale_after_seconds=120.0)

    # AGY -> Codex handover on run_1 (retaining 1 brief, 1 run, 1 attempt, distinct sessions)
    handover_cp = ledger.create_handover_checkpoint(
        brief_revision_uid=brief_alpha["brief_revision_uid"],
        project_uid=prj_alpha["project_uid"],
        run_uid=run_1["run_uid"],
        attempt_uid=att_1["attempt_uid"],
        from_session_uid=sess_agy["session_uid"],
        from_adapter_id="agy",
        target_adapter_id="codex",
        checkpoint_summary="AGY reached gate G3; handing off verification to Codex",
        outstanding_gates=["G4-handover-verify", "G5-p04a-dryrun"],
        permitted_changes=["v2_observations/*", "tests/v2/test_rialu_005_*.py"],
        preserved_evidence_refs=[{"kind": "checkpoint_digest", "sha256": "sha256:synth-cp-001"}],
        uncertainty_notes=["AGY interrupted after model turn; scientific verdict remains pending."],
        model_turn_ended=True,
        execution_state="running",
        scientific_verdict="pending",
        created_at_utc="2026-12-30T11:30:00.000Z",
        actor_id="owner-sim",
        conn=conn,
    )
    continuation = ledger.continue_from_handover(
        conn=conn,
        handover_uid=handover_cp.handover_uid,
        target_machine_uid=m_alpha["machine_uid"],
        target_host_boot_id="boot-alpha-02",
        target_pid=4201,
        target_process_start_time_utc="2026-12-30T11:31:00.000Z",
        target_worktree_uid=wt_1["worktree_uid"],
        continued_at_utc="2026-12-30T11:31:05.000Z",
    )

    # Explicit retry attempt on run_2 (distinct attempt_uid + inert held proposal)
    retry_info = ledger.create_explicit_retry(
        conn=conn,
        project_uid=prj_alpha["project_uid"],
        run_uid=run_2["run_uid"],
        parent_attempt_uid=att_2["attempt_uid"],
        brief_revision_uid=brief_alpha["brief_revision_uid"],
        reason="Retry sweep with updated seed after baseline variance check",
        machine_uid=m_alpha["machine_uid"],
        worktree_uid=wt_2["worktree_uid"],
        created_at_utc="2026-12-30T11:45:00.000Z",
    )

    # Ingest synthetic heartbeats demonstrating all 5 activity states:
    # progressing (Codex), waiting (Claude Code), idle (MCode), unknown (degraded AGY), stale (5th adapter on laptop)
    ledger.ingest_heartbeat(
        adapter_id="codex",
        version="1.0",
        source_event_id="demo-hb-codex-01",
        conn=conn,
        snapshot={
            "machine_uid": m_alpha["machine_uid"],
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-alpha-02",
            "observed_at_utc": "2026-12-30T12:14:40.000Z",
            "coverage_status": "complete",
            "sessions": [
                {
                    "pid": 4201,
                    "process_start_time_utc": "2026-12-30T11:31:00.000Z",
                    "session_uid": continuation["new_session"]["session_uid"],
                    "project_uid": prj_alpha["project_uid"],
                    "run_uid": run_1["run_uid"],
                    "attempt_uid": att_1["attempt_uid"],
                    "attribution_evidence": ["v2_session_record", "verified_repo_and_worktree"],
                    "terminal_name": "alpha-codex-r1",
                    "codex_turn": {
                        "turn_status": "running_tests",
                        "rollout_id": "rollout-synth-01",
                        "progress": {
                            "status": "progressing",
                            "numerator": 42,
                            "denominator": 60,
                            "unit": "checks",
                            "is_estimate": False,
                        },
                    },
                    "repo_provenance": {
                        "repository_full_name": "synth-org/synth-alpha-sim",
                        "revision_sha": "aaaa1111bbbb2222cccc3333dddd4444eeee5555",
                        "branch_name": "exp/synth-sweep-1",
                        "worktree_uid": wt_1["worktree_uid"],
                        "worktree_label": "alpha-run-1",
                        "verified": True,
                    },
                    "safe_summary": "Running synthetic verification checks",
                },
            ],
        },
    )

    ledger.ingest_heartbeat(
        adapter_id="claude_code",
        version="2.1",
        source_event_id="demo-hb-claude-01",
        conn=conn,
        snapshot={
            "machine_uid": m_alpha["machine_uid"],
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-alpha-02",
            "observed_at_utc": "2026-12-30T12:14:42.000Z",
            "coverage_status": "complete",
            "sessions": [
                {
                    "pid": 4305,
                    "process_start_time_utc": "2026-12-30T10:16:00.000Z",
                    "project_uid": prj_alpha["project_uid"],
                    "run_uid": run_2["run_uid"],
                    "attempt_uid": att_2["attempt_uid"],
                    "attribution_evidence": ["worker_attested_session"],
                    "terminal_name": "alpha-claude-r2",
                    "claude_hook": {
                        "hook_event_name": "Notification",
                        "notification_type": "permission_prompt",
                        "waiting_for_permission": True,
                    },
                    "safe_summary": "Waiting for owner review gate",
                },
            ],
        },
    )

    ledger.ingest_heartbeat(
        adapter_id="mcode",
        version="1.0",
        source_event_id="demo-hb-mcode-01",
        conn=conn,
        snapshot={
            "machine_uid": m_alpha["machine_uid"],
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-alpha-02",
            "observed_at_utc": "2026-12-30T12:14:45.000Z",
            "coverage_status": "complete",
            "sessions": [
                {
                    "pid": 4410,
                    "process_start_time_utc": "2026-12-30T10:31:00.000Z",
                    "project_uid": prj_alpha["project_uid"],
                    "run_uid": run_3["run_uid"],
                    "attempt_uid": att_3["attempt_uid"],
                    "attribution_evidence": ["signed_run_envelope"],
                    "terminal_name": "alpha-mcode-r3",
                    "detached": True,
                    "mcode_frame": {
                        "frame_id": "mf-900",
                        "frame_state": "frame_finished",
                        "steps_completed": 12,
                        "steps_planned": 12,
                        "steps_planned_is_estimate": True,
                        "estimate_source": "mcode_planner_step_estimate",
                    },
                    "safe_summary": "Frame completed; idle awaiting report review",
                },
            ],
        },
    )

    # Unknown version degraded observation on synth-host-beta + external view-only session
    ledger.ingest_heartbeat(
        adapter_id="agy",
        version="9.9-unknown",
        source_event_id="demo-hb-agy-unknown-01",
        conn=conn,
        snapshot={
            "machine_uid": m_beta["machine_uid"],
            "machine_alias": "synth-host-beta",
            "host_boot_id": "boot-beta-01",
            "observed_at_utc": "2026-12-30T12:14:50.000Z",
            "coverage_status": "complete",
            "sessions": [
                {
                    "pid": 7102,
                    "process_start_time_utc": "2026-12-30T11:02:00.000Z",
                    "session_mode": "external_view_only",
                    "project_uid": prj_beta["project_uid"],
                    "run_uid": run_beta["run_uid"],
                    "attempt_uid": att_beta["attempt_uid"],
                    "attribution_evidence": ["slug_only"],  # Deliberately weak -> attribution unknown!
                    "terminal_name": "beta-manual-ext",
                    "safe_summary": "Manually launched view-only agent (unknown version)",
                },
            ],
        },
    )

    # Stale laptop session using ExampleFifthAdapter (last observed 7 minutes ago > 120s stale limit)
    ledger.ingest_heartbeat(
        adapter_id="synth_lab_agent",
        version="1.0",
        source_event_id="demo-hb-laptop-01",
        conn=conn,
        snapshot={
            "machine_uid": m_laptop["machine_uid"],
            "machine_alias": "synth-laptop-gamma",
            "host_boot_id": "boot-gamma-09",
            "observed_at_utc": "2026-12-30T12:08:00.000Z",
            "coverage_status": "complete",
            "sessions": [
                {
                    "pid": 1820,
                    "process_start_time_utc": "2026-12-30T11:50:00.000Z",
                    "session_mode": "external_view_only",
                    "attribution_evidence": ["worker_attested_session"],
                    "project_uid": prj_beta["project_uid"],
                    "terminal_name": "gamma-lab-view",
                    "lab_heartbeat": {
                        "status": "progressing",
                        "progress": {
                            "status": "progressing",
                            "numerator": 3,
                            "denominator": 10,
                            "unit": "batches",
                            "is_estimate": False,
                        },
                    },
                    "safe_summary": "Travelling laptop observation (now stale)",
                },
            ],
        },
    )

    # 3. P04a dry-run detector (2 hosts, 2 findings after grace + clear service & progressing experiment)
    # Emit repeated fresh observations (<120s apart) spanning >300s grace period
    p04a = P04aDryRunDetector(P04aDetectorConfig(grace_period_seconds=300.0))
    for step_idx, ts in enumerate((
        "2026-12-30T12:08:30.000Z",
        "2026-12-30T12:10:00.000Z",
        "2026-12-30T12:11:30.000Z",
        "2026-12-30T12:13:00.000Z",
        "2026-12-30T12:14:30.000Z",
    )):
        p04a.evaluate_machine_snapshot(
            {
                "machine_uid": m_alpha["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-alpha-02",
                "observed_at_utc": ts,
                "source_coverage": {
                    "host_processes": {"status": "complete"},
                    "docker_containers": {"status": "complete"},
                    "podman_containers": {"status": "complete"},
                },
                "containers": [
                    {
                        "runtime": "docker",
                        "full_container_id": "d" * 64,
                        "container_start_time_utc": "2026-12-30T11:00:00.000Z",
                        "safe_label": "oneshot-browser-capture",
                        "one_shot": True,
                        "expected_duration_seconds": 600.0,
                        "interval_seconds": 60.0,
                        "interval_cpu_pct": 84.5,
                        "memory_mb": 1420.0,
                        "project_uid": prj_alpha["project_uid"],
                        "attribution_evidence": ["container_label_run_uid"],
                        "root_pid": 9001,
                    },
                    {
                        "runtime": "podman",
                        "full_container_id": "p" * 64,
                        "container_start_time_utc": "2026-12-28T00:00:00.000Z",
                        "safe_label": "registered-metrics-collector",
                        "declared_service": True,
                        "interval_seconds": 60.0,
                        "interval_cpu_pct": 35.0,
                        "memory_mb": 512.0,
                        "project_uid": prj_alpha["project_uid"],
                        "attribution_evidence": ["container_label_run_uid"],
                    },
                ],
                "host_processes": [
                    {
                        "pid": 9002,
                        "parent_pid": 9001,
                        "container_id": "d" * 64,
                        "process_start_time_utc": "2026-12-30T11:00:02.000Z",
                        "safe_label": "browser-renderer-child",
                        "interval_seconds": 60.0,
                        "interval_cpu_pct": 12.0,
                        "memory_mb": 310.0,
                    },
                    {
                        "pid": 9500,
                        "process_start_time_utc": "2026-12-28T10:00:00.000Z",
                        "safe_label": "multiday-training-sweep",
                        "progress_expected": True,
                        "progress_state": "progressing",
                        "last_verified_progress_at_utc": "2026-12-30T12:12:00.000Z",
                        "interval_seconds": 60.0,
                        "interval_cpu_pct": 92.0,
                        "interval_gpu_pct": 96.0,
                        "memory_mb": 16384.0,
                        "project_uid": prj_alpha["project_uid"],
                        "run_uid": run_1["run_uid"],
                        "attribution_evidence": ["signed_run_envelope"],
                    },
                ],
            },
            source_event_id=f"demo-p04a-alpha-{step_idx}",
            conn=conn,
        )
        p04a.evaluate_machine_snapshot(
            {
                "machine_uid": m_beta["machine_uid"],
                "machine_alias": "synth-host-beta",
                "host_boot_id": "boot-beta-01",
                "observed_at_utc": ts,
                "source_coverage": {
                    "host_processes": {"status": "complete"},
                    "docker_containers": {"status": "denied", "detail": "no_socket_access"},
                    "podman_containers": {"status": "complete"},
                },
                "containers": [],
                "host_processes": [
                    {
                        "pid": 8100,
                        "process_start_time_utc": "2026-12-30T10:00:00.000Z",
                        "safe_label": "orphan-eval-worker",
                        "launcher_exit_confirmed": True,
                        "progress_expected": True,
                        "progress_state": "stalled",
                        "last_verified_progress_at_utc": "2026-12-30T11:20:00.000Z",
                        "max_checkpoint_gap_seconds": 600.0,
                        "interval_seconds": 60.0,
                        "interval_cpu_pct": 48.0,
                        "memory_mb": 2048.0,
                        "project_uid": prj_beta["project_uid"],
                        "attribution_evidence": ["launcher_session_link"],
                    }
                ],
            },
            source_event_id=f"demo-p04a-beta-{step_idx}",
            conn=conn,
        )

    # Acknowledge the beta finding with actor, reason, and future expiry
    full_policy = ScopedReportPolicy(
        actor_id="owner-sim",
        allowed_project_uids=frozenset({prj_alpha["project_uid"], prj_beta["project_uid"]}),
        allowed_machine_uids=frozenset({m_alpha["machine_uid"], m_beta["machine_uid"], m_laptop["machine_uid"]}),
        can_view_unattributed=True,
    )
    initial_report = p04a.query_scoped_report(full_policy, now_utc=now_utc)
    for f in initial_report["findings"]:
        if f["machine_alias"] == "synth-host-beta":
            p04a.acknowledge_finding(
                finding_uid=f["finding_uid"],
                actor_id="owner-sim",
                reason="Reviewing orphan worker logs offline before manual cleanup",
                expires_at_utc="2026-12-30T18:00:00.000Z",
                at_utc="2026-12-30T12:14:55.000Z",
                conn=conn,
            )
    p04a_report = p04a.query_scoped_report(full_policy, now_utc=now_utc)

    # 4. P06a Teas-compatible telemetry fixtures
    teas_alpha = evaluate_machine_telemetry(
        [
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_alpha["machine_uid"],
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
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_alpha["machine_uid"],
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
        ],
        now_utc=now_utc,
        reservations=[res_gpu0, res_gpu1_idle],
        p04a_findings=p04a_report["findings"],
    )

    teas_beta = evaluate_machine_telemetry(
        [
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_beta["machine_uid"],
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
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_beta["machine_uid"],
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
                "cpu_throttle_events_total": 4,  # Counter reset!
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
                        "throttle_events_total": 0,  # Counter reset + missing sensor!
                        "sensor_status": "missing",
                    }
                ],
            },
        ],
        now_utc=now_utc,
        reservations=[],
        p04a_findings=p04a_report["findings"],
    )

    teas_laptop = evaluate_machine_telemetry(
        [
            {
                "teas_schema_version": "1.0",
                "machine_uid": m_laptop["machine_uid"],
                "machine_alias": "synth-laptop-gamma",
                "host_boot_id": "boot-gamma-09",
                "source": "teas-fixture-v1",
                "observed_at_utc": "2026-12-30T12:08:00.000Z",  # Stale (>120s old at 12:15:00Z)
                "coverage_status": "complete",
                "cpu_classes": [
                    {"core_class": "performance", "total_cores": 6, "usable_cores": 6, "free_cores": 5.0, "observed_used_cores": 1.0},
                ],
                "ram_total_gb": 32.0,
                "ram_usable_gb": 30.0,
                "ram_free_gb": 22.0,
                "ram_observed_used_gb": 8.0,
                "scratch_total_gb": 500.0,
                "scratch_free_gb": 310.0,
                "cpu_package_temp_c": 52.0,
                "cpu_temp_limit_c": 95.0,
                "cpu_throttle_events_total": 0,
                "gpus": [],
            }
        ],
        now_utc=now_utc,
        reservations=[],
        p04a_findings=p04a_report["findings"],
    )

    adapter_profiles = {
        aid: prof.to_dict()
        for aid, prof in registry.inspect_all(
            {
                "agy": "2.0",
                "codex": "1.0",
                "claude_code": "2.1",
                "mcode": "1.0",
                "synth_lab_agent": "1.0",
            }
        ).items()
    }
    degraded_profile = registry.get("agy").inspect_version("9.9-unknown").to_dict()
    unsupported_profile = registry.get("mcode").inspect_version("0.3").to_dict()

    return {
        "generated_at_utc": now_utc,
        "synthetic_only": True,
        "read_only": True,
        "router_mounted": False,
        "adapters": adapter_profiles,
        "adapter_degradation_examples": {
            "unknown_version_degraded": degraded_profile,
            "unsupported_version": unsupported_profile,
        },
        "observations": ledger.snapshot_view(now_utc=now_utc),
        "handovers": ledger.list_handovers(),
        "retry_example": {
            "run_uid": run_2["run_uid"],
            "original_attempt_uid": att_2["attempt_uid"],
            "retry_attempt_uid": retry_info["attempt"]["attempt_uid"],
            "retry_attempt_number": retry_info["attempt"]["attempt_number"],
            "held_proposal_uid": retry_info["held_proposal"]["proposal_uid"],
            "held_proposal_state": retry_info["held_proposal"]["state"],
            "authority_conferred": retry_info["held_proposal"]["authority_conferred"],
        },
        "p04a": p04a_report,
        "telemetry": [teas_alpha, teas_beta, teas_laptop],
    }
