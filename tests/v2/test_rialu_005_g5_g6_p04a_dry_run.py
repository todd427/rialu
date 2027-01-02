"""
RIALU-005 G5 & G6 — P04a potentially abandoned workloads dry-run detector and
scoped read-only report service.

Covers:
- G5: Synthetic time across two hosts with:
  * one-shot Docker browser container (+ nested child) busy beyond deadline
  * standalone host worker (+ nested child) with departed launcher & stalled checkpoints
  * zero findings before grace period, EXACTLY two findings after grace period
  * both Docker and Podman runtimes, nested children grouped into one finding,
    distinct host workloads preserved, replay dedupe, PID reuse, container restart,
    single-signal / unavailable-progress non-qualification.
- G6: Progressing multi-day experiment, registered service, intentional
  detachment, and expected wait all stay CLEAR; denied access & offline outages
  preserve open findings as unconfirmed (no silent resolution on data loss);
  reconnect re-confirms without duplicate notifications; verified recovery &
  verified exit resolve cleanly retaining history; time-limited exception
  expires & reassesses; canary secrets redacted at boundary; scoped query
  filters BOTH details AND counts; zero mutations to v2_runs or interventions.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import db as db_mod
from v2_observations import (
    P04aDetectorConfig,
    P04aDryRunDetector,
    ScopedReportPolicy,
    compute_container_instance_ref,
    compute_process_instance_ref,
)
from v2_records.repository import (
    IdempotencyConflictError,
    create_project,
    create_run,
    list_events,
    register_machine,
    transition_run_execution,
)


def _two_host_snapshots(
    *,
    ts: str,
    m_alpha_uid: str,
    m_beta_uid: str,
    prj_alpha_uid: str,
    prj_beta_uid: str,
    run_alpha_uid: str,
    canary: str = "CANARY_SECRET_P04A_DO_NOT_LEAK",
    browser_cid: str = "a" * 64,
    browser_start: str = "2026-12-30T10:00:00.000Z",
    worker_pid: int = 5100,
    worker_start: str = "2026-12-30T10:00:00.000Z",
    worker_progress_state: str = "stalled",
    worker_last_progress: str = "2026-12-30T10:10:00.000Z",
) -> tuple[dict, dict]:
    snap_alpha = {
        "machine_uid": m_alpha_uid,
        "machine_alias": "synth-host-alpha",
        "host_boot_id": "boot-alpha-1",
        "observed_at_utc": ts,
        "source_coverage": {
            "host_processes": {"status": "complete"},
            "docker_containers": {"status": "complete"},
            "podman_containers": {"status": "complete"},
        },
        "containers": [
            # Target finding #1: Docker one-shot browser container past deadline + sustained CPU
            {
                "runtime": "docker",
                "full_container_id": browser_cid,
                "container_start_time_utc": browser_start,
                "safe_label": f"oneshot-browser-capture {canary}",
                "raw_args": ["--token", canary],
                "env": {"SECRET_KEY": canary},
                "raw_logs": f"browser log {canary}",
                "one_shot": True,
                "expected_duration_seconds": 600.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 88.0,
                "memory_mb": 1200.0,
                "root_pid": 4001,
                "project_uid": prj_alpha_uid,
                "attribution_evidence": ["container_label_run_uid"],
            },
            # Exempt: Registered Podman service (must stay CLEAR)
            {
                "runtime": "podman",
                "full_container_id": "b" * 64,
                "container_start_time_utc": "2026-12-20T00:00:00.000Z",
                "safe_label": "registered-podman-service",
                "declared_service": True,
                "expected_duration_seconds": 60.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 55.0,
                "memory_mb": 512.0,
                "project_uid": prj_alpha_uid,
                "attribution_evidence": ["container_label_run_uid"],
            },
            # Non-qualifying: Podman container with age + unavailable progress ONLY (1 signal max -> CLEAR)
            {
                "runtime": "podman",
                "full_container_id": "c" * 64,
                "container_start_time_utc": "2026-12-29T00:00:00.000Z",
                "safe_label": "podman-idle-no-progress-data",
                "expected_duration_seconds": 600.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 2.0,
                "progress_expected": True,
                "progress_state": "unavailable",  # Unavailable != verified stalled!
                "project_uid": prj_alpha_uid,
                "attribution_evidence": ["container_label_run_uid"],
            },
        ],
        "host_processes": [
            # Nested child of Docker browser container -> MUST group into browser container finding!
            {
                "pid": 4002,
                "parent_pid": 4001,
                "container_id": browser_cid,
                "process_start_time_utc": browser_start,
                "safe_label": "chromium-child-renderer",
                "interval_seconds": 60.0,
                "interval_cpu_pct": 14.0,
                "memory_mb": 350.0,
            },
            # Exempt: Progressing multi-day experiment (must stay CLEAR)
            {
                "pid": 4500,
                "process_start_time_utc": "2026-12-27T00:00:00.000Z",
                "safe_label": "multiday-experiment-worker",
                "expected_duration_seconds": 3600.0,
                "progress_expected": True,
                "progress_state": "progressing",
                "last_verified_progress_at_utc": ts,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 95.0,
                "interval_gpu_pct": 98.0,
                "memory_mb": 24000.0,
                "project_uid": prj_alpha_uid,
                "run_uid": run_alpha_uid,
                "attribution_evidence": ["signed_run_envelope"],
            },
            # Exempt: Intentional detachment (must stay CLEAR)
            {
                "pid": 4600,
                "process_start_time_utc": "2026-12-30T08:00:00.000Z",
                "safe_label": "intentional-detached-sync",
                "intentional_detachment": True,
                "launcher_exit_confirmed": True,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 60.0,
                "project_uid": prj_alpha_uid,
                "attribution_evidence": ["worker_attested_session"],
            },
            # Exempt: Expected wait (must stay CLEAR)
            {
                "pid": 4700,
                "process_start_time_utc": "2026-12-30T08:00:00.000Z",
                "safe_label": "expected-input-wait-agent",
                "expected_wait": True,
                "expected_duration_seconds": 300.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 40.0,
                "project_uid": prj_alpha_uid,
                "attribution_evidence": ["worker_attested_session"],
            },
        ],
    }

    snap_beta = {
        "machine_uid": m_beta_uid,
        "machine_alias": "synth-host-beta",
        "host_boot_id": "boot-beta-1",
        "observed_at_utc": ts,
        "source_coverage": {
            "host_processes": {"status": "complete"},
            "docker_containers": {"status": "complete"},
            "podman_containers": {"status": "complete"},
        },
        "containers": [],
        "host_processes": [
            # Target finding #2: Standalone worker with confirmed departed launcher + verified missed checkpoints
            {
                "pid": worker_pid,
                "process_start_time_utc": worker_start,
                "safe_label": "standalone-orphan-worker",
                "cmdline": f"/usr/bin/python worker.py --secret={canary}",
                "launcher_exit_confirmed": True,
                "progress_expected": True,
                "progress_state": worker_progress_state,
                "last_verified_progress_at_utc": worker_last_progress,
                "max_checkpoint_gap_seconds": 600.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 10.0,
                "memory_mb": 1024.0,
                "project_uid": prj_beta_uid,
                "attribution_evidence": ["launcher_session_link"],
            },
            # Nested child of standalone worker -> MUST group into the ONE host-process finding!
            {
                "pid": worker_pid + 1,
                "parent_pid": worker_pid,
                "process_start_time_utc": worker_start,
                "safe_label": "standalone-orphan-child",
                "interval_seconds": 60.0,
                "interval_cpu_pct": 5.0,
                "memory_mb": 256.0,
            },
            # Distinct host workload with CPU use ONLY (1 signal -> must NOT qualify!)
            {
                "pid": 6200,
                "process_start_time_utc": "2026-12-30T10:30:00.000Z",
                "safe_label": "distinct-cpu-only-job",
                "interval_seconds": 60.0,
                "interval_cpu_pct": 85.0,
                "memory_mb": 512.0,
                "detached": True,  # Detachment + CPU alone without deadline/launcher/stall does NOT qualify!
            },
        ],
    }
    return snap_alpha, snap_beta


def test_g5_grace_period_exact_two_findings_grouping_replay_pid_reuse_and_container_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G5: 0 findings before grace, exactly 2 after grace; nested grouping, replay, PID reuse, container restart."""
    db_path = tmp_path / "g5_p04a.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    detector = P04aDryRunDetector(P04aDetectorConfig(grace_period_seconds=300.0, stale_after_seconds=400.0))

    with db_mod.db() as conn:
        prj_a = create_project(conn, name="Synth P04a Alpha")
        prj_b = create_project(conn, name="Synth P04a Beta")
        m_a = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-alpha-1")
        m_b = register_machine(conn, machine_name="synth-host-beta", host_boot_id="boot-beta-1")
        run_a = create_run(conn, project_uid=prj_a["project_uid"], machine_uid=m_a["machine_uid"])
        run_a = transition_run_execution(
            conn,
            run_uid=run_a["run_uid"],
            target_state="running",
            expected_version=run_a["version"],
            source_event_id="g5-run-start",
            producer="test",
        )

        full_policy = ScopedReportPolicy(
            actor_id="owner-sim",
            allowed_project_uids=frozenset({prj_a["project_uid"], prj_b["project_uid"]}),
            allowed_machine_uids=frozenset({m_a["machine_uid"], m_b["machine_uid"]}),
            can_view_unattributed=True,
        )

        # T=11:00:00Z (observation 1) -> ZERO findings before grace period!
        sa0, sb0 = _two_host_snapshots(
            ts="2026-12-30T11:00:00.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
            run_alpha_uid=run_a["run_uid"],
        )
        detector.evaluate_machine_snapshot(sa0, source_event_id="g5-a-0", conn=conn)
        detector.evaluate_machine_snapshot(sb0, source_event_id="g5-b-0", conn=conn)
        assert detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:00:05.000Z")["counts"]["open"] == 0

        # T=11:04:00Z (240s < 300s grace) -> STILL ZERO findings!
        sa1, sb1 = _two_host_snapshots(
            ts="2026-12-30T11:04:00.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
            run_alpha_uid=run_a["run_uid"],
        )
        detector.evaluate_machine_snapshot(sa1, source_event_id="g5-a-1", conn=conn)
        detector.evaluate_machine_snapshot(sb1, source_event_id="g5-b-1", conn=conn)
        assert detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:04:05.000Z")["counts"]["open"] == 0

        # T=11:05:30Z (330s >= 300s grace) -> EXACTLY TWO findings!
        sa2, sb2 = _two_host_snapshots(
            ts="2026-12-30T11:05:30.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
            run_alpha_uid=run_a["run_uid"],
        )
        detector.evaluate_machine_snapshot(sa2, source_event_id="g5-a-2", conn=conn)
        detector.evaluate_machine_snapshot(sb2, source_event_id="g5-b-2", conn=conn)

        rep = detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:05:35.000Z")
        assert rep["counts"]["open"] == 2
        assert rep["counts"]["total"] == 2

        by_type = {f["workload_type"]: f for f in rep["findings"]}
        assert set(by_type.keys()) == {"docker_container", "host_process"}
        # Nested children were grouped into ONE finding each
        assert by_type["docker_container"]["grouped_member_count"] == 2
        assert by_type["host_process"]["grouped_member_count"] == 2
        # Explainable evidence >= 2 independent signals
        assert len(by_type["docker_container"]["matched_signals"]) >= 2
        assert len(by_type["host_process"]["matched_signals"]) >= 2
        # Zero intervention and zero run-status mutation!
        run_after = conn.execute("SELECT execution_state FROM v2_runs WHERE run_uid = ?", (run_a["run_uid"],)).fetchone()
        assert run_after["execution_state"] == "running"

        # Exact replay dedupe & conflicting replay rejection
        dup = detector.evaluate_machine_snapshot(sa2, source_event_id="g5-a-2", conn=conn)
        assert dup["deduplicated"] is True
        with pytest.raises(IdempotencyConflictError):
            detector.evaluate_machine_snapshot(dict(sa2, host_boot_id="boot-corrupt"), source_event_id="g5-a-2", conn=conn)

        # Follow-up snapshot at 11:06:30Z updates evidence in-place WITHOUT duplicate alert notifications!
        sa3, sb3 = _two_host_snapshots(
            ts="2026-12-30T11:06:30.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
            run_alpha_uid=run_a["run_uid"],
        )
        detector.evaluate_machine_snapshot(sa3, source_event_id="g5-a-3", conn=conn)
        detector.evaluate_machine_snapshot(sb3, source_event_id="g5-b-3", conn=conn)
        rep3 = detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:06:35.000Z")
        assert rep3["counts"]["open"] == 2
        assert all(f["notification_count"] == 1 for f in rep3["findings"])

        # Container restart (new container start time) + PID reuse (same PID 5100, new start time):
        # Old findings resolve cleanly on verified_exit, and new instances have NEW opaque instance_refs!
        old_ctr_ref = by_type["docker_container"]["instance_ref"]
        old_proc_ref = by_type["host_process"]["instance_ref"]
        new_ctr_ref = compute_container_instance_ref(
            machine_uid=m_a["machine_uid"],
            runtime="docker",
            full_container_id="a" * 64,
            container_start_time_utc="2026-12-30T11:07:00.000Z",
        )
        new_proc_ref = compute_process_instance_ref(
            machine_uid=m_b["machine_uid"],
            host_boot_id="boot-beta-1",
            pid=5100,
            process_start_time_utc="2026-12-30T11:07:00.000Z",
        )
        assert new_ctr_ref != old_ctr_ref
        assert new_proc_ref != old_proc_ref

        sa4, sb4 = _two_host_snapshots(
            ts="2026-12-30T11:07:30.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
            run_alpha_uid=run_a["run_uid"],
            browser_start="2026-12-30T11:07:00.000Z",
            worker_start="2026-12-30T11:07:00.000Z",
        )
        res_a4 = detector.evaluate_machine_snapshot(sa4, source_event_id="g5-a-4", conn=conn)
        res_b4 = detector.evaluate_machine_snapshot(sb4, source_event_id="g5-b-4", conn=conn)
        assert len(res_a4["resolved_findings"]) == 1
        assert len(res_b4["resolved_findings"]) == 1
        rep4 = detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:07:35.000Z")
        assert rep4["counts"]["open"] == 0
        assert rep4["counts"]["resolved"] == 2
        assert all(f["resolution_reason"] == "verified_exit" for f in rep4["findings"])


def test_g6_outages_denied_access_scoped_counts_canary_redaction_exception_expiry_and_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G6: outages/denied preserve unconfirmed, scoped permissions hide details & counts, canary never leaks."""
    db_path = tmp_path / "g6_p04a.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    canary = "CANARY_SECRET_G6_TOPSECRET_42"
    detector = P04aDryRunDetector(P04aDetectorConfig(grace_period_seconds=300.0, stale_after_seconds=400.0))

    with db_mod.db() as conn:
        prj_a = create_project(conn, name="Synth Project Alpha")
        prj_b = create_project(conn, name="Synth Project Beta")
        m_a = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-alpha-1")
        m_b = register_machine(conn, machine_name="synth-host-beta", host_boot_id="boot-beta-1")
        run_a = create_run(conn, project_uid=prj_a["project_uid"], machine_uid=m_a["machine_uid"])

        # Open both findings past grace period
        for idx, ts in enumerate(("2026-12-30T11:00:00.000Z", "2026-12-30T11:06:00.000Z")):
            sa, sb = _two_host_snapshots(
                ts=ts,
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
                run_alpha_uid=run_a["run_uid"],
                canary=canary,
            )
            detector.evaluate_machine_snapshot(sa, source_event_id=f"g6-a-{idx}", conn=conn)
            detector.evaluate_machine_snapshot(sb, source_event_id=f"g6-b-{idx}", conn=conn)

        full_policy = ScopedReportPolicy(
            actor_id="owner-sim",
            allowed_project_uids=frozenset({prj_a["project_uid"], prj_b["project_uid"]}),
            allowed_machine_uids=frozenset({m_a["machine_uid"], m_b["machine_uid"]}),
            can_view_unattributed=True,
        )
        rep_full = detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:06:10.000Z")
        assert rep_full["counts"]["open"] == 2
        f_alpha = [f for f in rep_full["findings"] if f["machine_alias"] == "synth-host-alpha"][0]
        f_beta = [f for f in rep_full["findings"] if f["machine_alias"] == "synth-host-beta"][0]

        # 1. Canary secret NEVER appears in reports, v2_events, or v2_outbox_events!
        assert canary not in str(rep_full)
        all_evts = list_events(conn, limit=500)["items"]
        assert canary not in str(all_evts)
        outbox_rows = conn.execute("SELECT payload_json FROM v2_outbox_events").fetchall()
        assert canary not in str([r["payload_json"] for r in outbox_rows])

        # 2. Scoped query denies restricted project & machine DETAILS AND COUNTS!
        alpha_only_policy = ScopedReportPolicy(
            actor_id="collab-alpha",
            allowed_project_uids=frozenset({prj_a["project_uid"]}),
            allowed_machine_uids=frozenset({m_a["machine_uid"]}),
            can_view_unattributed=False,
        )
        rep_alpha = detector.query_scoped_report(alpha_only_policy, now_utc="2026-12-30T11:06:10.000Z")
        assert rep_alpha["counts"]["total"] == 1
        assert rep_alpha["counts"]["open"] == 1
        assert rep_alpha["counts"]["active_by_machine"] == {"synth-host-alpha": 1}
        assert rep_alpha["counts"]["active_by_project"] == {prj_a["project_uid"]: 1}
        assert len(rep_alpha["findings"]) == 1
        assert rep_alpha["findings"][0]["machine_alias"] == "synth-host-alpha"

        no_access_policy = ScopedReportPolicy(
            actor_id="unscoped-viewer",
            allowed_project_uids=frozenset(),
            allowed_machine_uids=frozenset(),
            can_view_unattributed=False,
        )
        rep_none = detector.query_scoped_report(no_access_policy, now_utc="2026-12-30T11:06:10.000Z")
        assert rep_none["findings"] == []
        assert rep_none["counts"]["total"] == 0
        assert rep_none["counts"]["open"] == 0

        # 3. Record acknowledgement + time-limited exception on alpha finding (expires 11:10:00Z)
        detector.acknowledge_finding(
            finding_uid=f_alpha["finding_uid"],
            actor_id="owner-sim",
            reason="Investigating browser capture workload",
            expires_at_utc="2026-12-30T12:00:00.000Z",
            at_utc="2026-12-30T11:06:30.000Z",
            conn=conn,
        )
        exc_res = detector.record_exception(
            finding_uid=f_alpha["finding_uid"],
            actor_id="owner-sim",
            reason="Allow extra capture window for 4 minutes",
            expires_at_utc="2026-12-30T11:10:00.000Z",
            at_utc="2026-12-30T11:06:35.000Z",
            conn=conn,
        )
        assert exc_res["status"] == "excepted"
        assert exc_res["exception"]["actor_id"] == "owner-sim"

        # 4. Denied docker access on alpha + full offline outage on beta at 11:08:00Z:
        #    MUST preserve findings as 'unconfirmed' (NEVER silent resolution on data loss!)
        detector.evaluate_machine_snapshot(
            {
                "machine_uid": m_a["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-alpha-1",
                "observed_at_utc": "2026-12-30T11:08:00.000Z",
                "source_coverage": {
                    "host_processes": {"status": "complete"},
                    "docker_containers": {"status": "denied", "detail": "permission_denied"},
                    "podman_containers": {"status": "complete"},
                },
                "containers": [],
                "host_processes": [],
            },
            source_event_id="g6-a-denied",
            conn=conn,
        )
        detector.evaluate_machine_snapshot(
            {
                "machine_uid": m_b["machine_uid"],
                "machine_alias": "synth-host-beta",
                "host_boot_id": "boot-beta-1",
                "observed_at_utc": "2026-12-30T11:08:00.000Z",
                "offline": True,
                "source_coverage": {},
                "containers": [],
                "host_processes": [],
            },
            source_event_id="g6-b-offline",
            conn=conn,
        )
        rep_outage = detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:08:10.000Z")
        assert rep_outage["counts"]["resolved"] == 0
        assert rep_outage["counts"]["unconfirmed"] == 2
        cov_map = {(c["machine_alias"], c["source_name"]): c for c in rep_outage["coverage"]}
        assert cov_map[("synth-host-alpha", "docker_containers")]["effective_state"] == "unknown"
        assert cov_map[("synth-host-alpha", "host_processes")]["effective_state"] == "complete"
        assert cov_map[("synth-host-beta", "host_processes")]["effective_state"] == "unknown"

        # 5. Reconnect at 11:11:00Z (AFTER exception expiry 11:10:00Z):
        #    - Alpha exception expires -> finding re-opens without duplicate notification!
        #    - Beta worker resumes progressing -> verified_recovery resolves cleanly retaining history!
        sa_rec, sb_rec = _two_host_snapshots(
            ts="2026-12-30T11:11:00.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
            run_alpha_uid=run_a["run_uid"],
            canary=canary,
            worker_progress_state="progressing",
            worker_last_progress="2026-12-30T11:10:50.000Z",
        )
        res_a_rec = detector.evaluate_machine_snapshot(sa_rec, source_event_id="g6-a-reconnect", conn=conn)
        res_b_rec = detector.evaluate_machine_snapshot(sb_rec, source_event_id="g6-b-reconnect", conn=conn)

        assert f_alpha["finding_uid"] in res_a_rec["expired_exceptions"]
        assert f_beta["finding_uid"] in res_b_rec["resolved_findings"]

        rep_final = detector.query_scoped_report(full_policy, now_utc="2026-12-30T11:11:05.000Z")
        final_by_uid = {f["finding_uid"]: f for f in rep_final["findings"]}
        assert final_by_uid[f_alpha["finding_uid"]]["status"] == "open"
        assert final_by_uid[f_alpha["finding_uid"]]["exception"]["expired"] is True
        assert final_by_uid[f_alpha["finding_uid"]]["notification_count"] == 1  # No duplicate notification!

        assert final_by_uid[f_beta["finding_uid"]]["status"] == "resolved"
        assert final_by_uid[f_beta["finding_uid"]]["resolution_reason"] == "verified_recovery:continuing_progress"
        assert len(final_by_uid[f_beta["finding_uid"]]["history"]) >= 3  # History retained!
