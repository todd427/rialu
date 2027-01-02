"""G2 qualification tests: Durable P04a state reconstruction across fresh detector
instances, fresh DB connections, and fresh Python processes; atomic rollback under
DB/outbox fault injection; and restart-honesty audit for lineage & telemetry."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

import db as db_mod
import v2_observations.p04a as p04a_mod
from v2_observations import (
    ObservationLedger,
    P04aDetectorConfig,
    P04aDryRunDetector,
    ScopedReportPolicy,
    build_default_registry,
    evaluate_machine_telemetry,
)
from v2_records.repository import (
    IdempotencyConflictError,
    add_repository,
    add_worktree,
    create_attempt,
    create_brief_revision,
    create_project,
    create_resource_allocation,
    create_run,
    create_session,
    list_events,
    register_machine,
    transition_run_execution,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _connect_fresh(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _make_snapshots(
    *,
    ts: str,
    m_alpha_uid: str,
    m_beta_uid: str,
    prj_alpha_uid: str,
    prj_beta_uid: str,
    canary: str = "CANARY_SECRET_G2_RESTART_NEVER_PERSIST",
    boot_alpha: str = "boot-alpha-1",
    boot_beta: str = "boot-beta-1",
    browser_start: str = "2026-12-30T10:00:00.000Z",
    worker_start: str = "2026-12-30T10:00:00.000Z",
    worker_progress_state: str = "stalled",
    worker_last_progress: str = "2026-12-30T10:10:00.000Z",
) -> tuple[dict, dict]:
    snap_alpha = {
        "machine_uid": m_alpha_uid,
        "machine_alias": "synth-host-alpha",
        "host_boot_id": boot_alpha,
        "observed_at_utc": ts,
        "source_coverage": {
            "host_processes": {"status": "complete"},
            "docker_containers": {"status": "complete"},
            "podman_containers": {"status": "complete"},
        },
        "containers": [
            {
                "runtime": "docker",
                "full_container_id": "a" * 64,
                "container_start_time_utc": browser_start,
                "safe_label": f"oneshot-browser-capture {canary}",
                "raw_args": ["--token", canary],
                "env": {"API_SECRET": canary},
                "one_shot": True,
                "expected_duration_seconds": 600.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 85.0,
                "memory_mb": 1200.0,
                "root_pid": 4001,
                "project_uid": prj_alpha_uid,
                "attribution_evidence": ["container_label_run_uid"],
            },
        ],
        "host_processes": [
            {
                "pid": 4002,
                "parent_pid": 4001,
                "container_id": "a" * 64,
                "process_start_time_utc": browser_start,
                "safe_label": "chromium-child-renderer",
                "interval_seconds": 60.0,
                "interval_cpu_pct": 12.0,
                "memory_mb": 300.0,
            },
        ],
    }
    snap_beta = {
        "machine_uid": m_beta_uid,
        "machine_alias": "synth-host-beta",
        "host_boot_id": boot_beta,
        "observed_at_utc": ts,
        "source_coverage": {
            "host_processes": {"status": "complete"},
            "docker_containers": {"status": "complete"},
            "podman_containers": {"status": "complete"},
        },
        "containers": [],
        "host_processes": [
            {
                "pid": 5100,
                "process_start_time_utc": worker_start,
                "safe_label": "standalone-orphan-worker",
                "cmdline": f"/usr/bin/python worker.py --secret={canary}",
                "launcher_exit_confirmed": True,
                "progress_expected": True,
                "progress_state": worker_progress_state,
                "last_verified_progress_at_utc": worker_last_progress,
                "max_checkpoint_gap_seconds": 600.0,
                "interval_seconds": 60.0,
                "interval_cpu_pct": 45.0,
                "memory_mb": 1024.0,
                "project_uid": prj_beta_uid,
                "attribution_evidence": ["launcher_session_link"],
            },
        ],
    }
    return snap_alpha, snap_beta


def test_g2_p04a_restart_preserves_grace_timers_findings_acks_exceptions_coverage_and_dedupe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Full multi-restart lifecycle proving durable reconstruction of all 6 P04a state maps."""
    db_path = tmp_path / "g2_p04a_restart.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    canary = "CANARY_SECRET_G2_RESTART_NEVER_PERSIST"
    cfg = P04aDetectorConfig(grace_period_seconds=300.0, stale_after_seconds=400.0)

    # Seed entities & run first two pre-grace observations on Connection 1 / Detector 1
    conn1 = _connect_fresh(db_path)
    try:
        with conn1:
            prj_a = create_project(conn1, name="Synth G2 Alpha")
            prj_b = create_project(conn1, name="Synth G2 Beta")
            m_a = register_machine(conn1, machine_name="synth-host-alpha", host_boot_id="boot-alpha-1")
            m_b = register_machine(conn1, machine_name="synth-host-beta", host_boot_id="boot-beta-1")
            run_a = create_run(conn1, project_uid=prj_a["project_uid"], machine_uid=m_a["machine_uid"])
            run_a = transition_run_execution(
                conn1,
                run_uid=run_a["run_uid"],
                target_state="running",
                expected_version=run_a["version"],
                source_event_id="g2-run-start",
                producer="test",
            )
            alloc_a = create_resource_allocation(
                conn1,
                machine_uid=m_a["machine_uid"],
                project_uid=prj_a["project_uid"],
                run_uid=run_a["run_uid"],
                cpu_cores=4.0,
                memory_gb=16.0,
                gpu_indices=[0],
                reserved_from_utc="2026-12-30T10:00:00.000Z",
                evidence_source="timire-fixture",
            )

            det1 = P04aDryRunDetector(cfg)
            for idx, ts in enumerate(("2026-12-30T11:00:00.000Z", "2026-12-30T11:04:00.000Z")):
                sa, sb = _make_snapshots(
                    ts=ts,
                    m_alpha_uid=m_a["machine_uid"],
                    m_beta_uid=m_b["machine_uid"],
                    prj_alpha_uid=prj_a["project_uid"],
                    prj_beta_uid=prj_b["project_uid"],
                    canary=canary,
                )
                det1.evaluate_machine_snapshot(sa, source_event_id=f"r-a-{idx}", conn=conn1)
                det1.evaluate_machine_snapshot(sb, source_event_id=f"r-b-{idx}", conn=conn1)
    finally:
        conn1.close()

    full_policy = ScopedReportPolicy(
        actor_id="owner-sim",
        allowed_project_uids=frozenset({prj_a["project_uid"], prj_b["project_uid"]}),
        allowed_machine_uids=frozenset({m_a["machine_uid"], m_b["machine_uid"]}),
        can_view_unattributed=True,
    )
    alpha_policy = ScopedReportPolicy(
        actor_id="collab-alpha",
        allowed_project_uids=frozenset({prj_a["project_uid"]}),
        allowed_machine_uids=frozenset({m_a["machine_uid"]}),
        can_view_unattributed=False,
    )

    # RESTART #1: Fresh connection & fresh detector reconstructs grace timers BEFORE grace expiry
    conn2 = _connect_fresh(db_path)
    try:
        det2 = P04aDryRunDetector.from_db(conn2, config=cfg)
        assert len(det2._trackers) >= 2
        assert len(det2._coverage) == 6
        assert det2._latest_machine_ts[m_a["machine_uid"]] == "2026-12-30T11:04:00.000Z"

        # T=11:05:30Z (330s since T0=11:00:00Z >= 300s) MUST open BOTH findings immediately!
        with conn2:
            sa2, sb2 = _make_snapshots(
                ts="2026-12-30T11:05:30.000Z",
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
                canary=canary,
            )
            res_a2 = det2.evaluate_machine_snapshot(sa2, source_event_id="r-a-2", conn=conn2)
            res_b2 = det2.evaluate_machine_snapshot(sb2, source_event_id="r-b-2", conn=conn2)
            assert len(res_a2["opened_findings"]) == 1
            assert len(res_b2["opened_findings"]) == 1
            f_alpha_uid = res_a2["opened_findings"][0]
            f_beta_uid = res_b2["opened_findings"][0]

            # Record ack on beta & time-limited exception (expires 11:10:00Z) on alpha
            det2.acknowledge_finding(
                finding_uid=f_beta_uid,
                actor_id="owner-sim",
                reason="Reviewing orphan worker offline",
                expires_at_utc="2026-12-30T12:00:00.000Z",
                at_utc="2026-12-30T11:05:40.000Z",
                conn=conn2,
            )
            det2.record_exception(
                finding_uid=f_alpha_uid,
                actor_id="owner-sim",
                reason="Expected extended browser capture window",
                expires_at_utc="2026-12-30T11:10:00.000Z",
                at_utc="2026-12-30T11:05:45.000Z",
                conn=conn2,
            )
    finally:
        conn2.close()

    # RESTART #2: Fresh connection & fresh detector preserves acks, exceptions, replay dedupe, OOO guard, no dup alerts
    conn3 = _connect_fresh(db_path)
    try:
        det3 = P04aDryRunDetector.from_db(conn3, config=cfg)
        rep3_full = det3.query_scoped_report(full_policy, now_utc="2026-12-30T11:06:00.000Z")
        assert rep3_full["counts"]["total"] == 2
        assert rep3_full["counts"]["open"] == 1
        assert rep3_full["counts"]["excepted"] == 1
        by_uid = {f["finding_uid"]: f for f in rep3_full["findings"]}
        assert by_uid[f_beta_uid]["acknowledgement"]["actor_id"] == "owner-sim"
        assert by_uid[f_beta_uid]["acknowledgement"]["reason"] == "Reviewing orphan worker offline"
        assert by_uid[f_alpha_uid]["exception"]["expires_at_utc"] == "2026-12-30T11:10:00.000Z"
        assert by_uid[f_alpha_uid]["status"] == "excepted"
        assert by_uid[f_alpha_uid]["notification_count"] == 1

        # Scoped counts still filter restricted project/machine accurately after restart
        rep3_alpha = det3.query_scoped_report(alpha_policy, now_utc="2026-12-30T11:06:00.000Z")
        assert rep3_alpha["counts"]["total"] == 1
        assert rep3_alpha["counts"]["excepted"] == 1
        assert rep3_alpha["counts"]["open"] == 0

        with conn3:
            # Replay idempotency & conflicting replay rejection across restart
            dup = det3.evaluate_machine_snapshot(sa2, source_event_id="r-a-2", conn=conn3)
            assert dup["deduplicated"] is True
            with pytest.raises(IdempotencyConflictError):
                det3.evaluate_machine_snapshot(dict(sa2, host_boot_id="boot-tampered"), source_event_id="r-a-2", conn=conn3)

            # Out-of-order snapshot (11:03:00Z < 11:05:30Z) must NOT regress state
            sa_ooo, _ = _make_snapshots(
                ts="2026-12-30T11:03:00.000Z",
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
                canary=canary,
            )
            res_ooo = det3.evaluate_machine_snapshot(sa_ooo, source_event_id="r-a-ooo", conn=conn3)
            assert res_ooo["out_of_order"] is True

            # Follow-up observation T=11:06:30Z updates in-place with ZERO duplicate notifications!
            sa3, sb3 = _make_snapshots(
                ts="2026-12-30T11:06:30.000Z",
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
                canary=canary,
            )
            res_a3 = det3.evaluate_machine_snapshot(sa3, source_event_id="r-a-3", conn=conn3)
            res_b3 = det3.evaluate_machine_snapshot(sb3, source_event_id="r-b-3", conn=conn3)
            assert res_a3["opened_findings"] == [] and res_a3["updated_findings"] == [f_alpha_uid]
            assert res_b3["opened_findings"] == [] and res_b3["updated_findings"] == [f_beta_uid]

            # Outage at T=11:08:00Z (alpha docker denied, beta offline) -> both become unconfirmed
            det3.evaluate_machine_snapshot(
                {
                    "machine_uid": m_a["machine_uid"],
                    "machine_alias": "synth-host-alpha",
                    "host_boot_id": "boot-alpha-1",
                    "observed_at_utc": "2026-12-30T11:08:00.000Z",
                    "source_coverage": {
                        "host_processes": {"status": "complete"},
                        "docker_containers": {"status": "denied", "detail": "socket_denied"},
                        "podman_containers": {"status": "complete"},
                    },
                    "containers": [],
                    "host_processes": [],
                },
                source_event_id="r-a-4-denied",
                conn=conn3,
            )
            det3.evaluate_machine_snapshot(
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
                source_event_id="r-b-4-offline",
                conn=conn3,
            )
    finally:
        conn3.close()

    # RESTART #3: Outage unconfirmed state survives restart; reconnect past expiry re-evaluates & resolves
    conn4 = _connect_fresh(db_path)
    try:
        # Auto-hydration on fresh instance when calling evaluate_machine_snapshot with conn
        det4_peek = P04aDryRunDetector.from_db(conn4, config=cfg)
        rep4_outage = det4_peek.query_scoped_report(full_policy, now_utc="2026-12-30T11:08:10.000Z")
        assert rep4_outage["counts"]["unconfirmed"] == 2
        assert rep4_outage["counts"]["resolved"] == 0

        # Fresh un-preloaded detector auto-hydrates before evaluating reconnect at 11:11:00Z!
        det4 = P04aDryRunDetector(cfg)
        with conn4:
            sa5, sb5 = _make_snapshots(
                ts="2026-12-30T11:11:00.000Z",
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
                canary=canary,
                worker_progress_state="progressing",
                worker_last_progress="2026-12-30T11:10:50.000Z",
            )
            res_a5 = det4.evaluate_machine_snapshot(sa5, source_event_id="r-a-5-rec", conn=conn4)
            res_b5 = det4.evaluate_machine_snapshot(sb5, source_event_id="r-b-5-rec", conn=conn4)
            assert f_alpha_uid in res_a5["expired_exceptions"]
            assert f_beta_uid in res_b5["resolved_findings"]

        rep4_after = det4.query_scoped_report(full_policy, now_utc="2026-12-30T11:11:05.000Z")
        by_uid4 = {f["finding_uid"]: f for f in rep4_after["findings"]}
        assert by_uid4[f_alpha_uid]["status"] == "open"
        assert by_uid4[f_alpha_uid]["exception"]["expired"] is True
        assert by_uid4[f_alpha_uid]["notification_count"] == 1
        assert by_uid4[f_beta_uid]["status"] == "resolved"
        assert by_uid4[f_beta_uid]["acknowledgement"]["actor_id"] == "owner-sim"
        assert by_uid4[f_beta_uid]["resolution_reason"] == "verified_recovery:continuing_progress"

        # Strictly 2 'p04a.finding.opened' outbox events total across all 3 restarts (ZERO duplicate notifications!)
        opened_outbox = conn4.execute(
            "SELECT COUNT(*) FROM v2_outbox_events WHERE topic = 'p04a.finding.opened'"
        ).fetchone()[0]
        assert opened_outbox == 2

        # RESTART #4 + PID reuse / container restart / new boot resolves old finding cleanly & creates distinct identity
        det5 = P04aDryRunDetector.from_db(conn4, config=cfg)
        with conn4:
            sa6, _ = _make_snapshots(
                ts="2026-12-30T11:12:00.000Z",
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
                canary=canary,
                boot_alpha="boot-alpha-2",
                browser_start="2026-12-30T11:11:30.000Z",
            )
            res_a6 = det5.evaluate_machine_snapshot(sa6, source_event_id="r-a-6-reboot", conn=conn4)
            assert f_alpha_uid in res_a6["resolved_findings"]

        rep5 = det5.query_scoped_report(full_policy, now_utc="2026-12-30T11:12:05.000Z")
        assert rep5["counts"]["open"] == 0
        assert rep5["counts"]["resolved"] == 2

        # Verify ZERO mutation of runs or reservations and ZERO canary secret in DB
        assert conn4.execute("SELECT execution_state FROM v2_runs WHERE run_uid = ?", (run_a["run_uid"],)).fetchone()[0] == "running"
        assert conn4.execute("SELECT state FROM v2_resource_allocations WHERE allocation_uid = ?", (alloc_a["allocation_uid"],)).fetchone()[0] == "reserved"
        all_evts = list_events(conn4, limit=500)["items"]
        assert canary not in str(all_evts)
        outbox_rows = conn4.execute("SELECT payload_json FROM v2_outbox_events").fetchall()
        assert canary not in str([r["payload_json"] for r in outbox_rows])
    finally:
        conn4.close()


def test_g2_p04a_cross_process_fresh_python_reconstruction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Reopen the disposable SQLite DB from a brand-new Python subprocess and prove identical state."""
    db_path = tmp_path / "g2_subproc.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    cfg = P04aDetectorConfig(grace_period_seconds=300.0, stale_after_seconds=400.0)

    conn = _connect_fresh(db_path)
    try:
        with conn:
            prj_a = create_project(conn, name="Synth Subproc Alpha")
            prj_b = create_project(conn, name="Synth Subproc Beta")
            m_a = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-alpha-1")
            m_b = register_machine(conn, machine_name="synth-host-beta", host_boot_id="boot-beta-1")
            det = P04aDryRunDetector(cfg)
            for idx, ts in enumerate(("2026-12-30T11:00:00.000Z", "2026-12-30T11:06:00.000Z")):
                sa, sb = _make_snapshots(
                    ts=ts,
                    m_alpha_uid=m_a["machine_uid"],
                    m_beta_uid=m_b["machine_uid"],
                    prj_alpha_uid=prj_a["project_uid"],
                    prj_beta_uid=prj_b["project_uid"],
                )
                det.evaluate_machine_snapshot(sa, source_event_id=f"sp-a-{idx}", conn=conn)
                det.evaluate_machine_snapshot(sb, source_event_id=f"sp-b-{idx}", conn=conn)
            rep = det.query_scoped_report(
                ScopedReportPolicy(
                    actor_id="owner-sim",
                    allowed_project_uids=frozenset({prj_a["project_uid"], prj_b["project_uid"]}),
                    allowed_machine_uids=frozenset({m_a["machine_uid"], m_b["machine_uid"]}),
                    can_view_unattributed=True,
                ),
                now_utc="2026-12-30T11:06:10.000Z",
            )
            f_uid = rep["findings"][0]["finding_uid"]
            det.acknowledge_finding(
                finding_uid=f_uid,
                actor_id="owner-sim",
                reason="Subprocess ack check",
                expires_at_utc="2026-12-30T15:00:00.000Z",
                at_utc="2026-12-30T11:06:15.000Z",
                conn=conn,
            )
    finally:
        conn.close()

    probe_code = f"""
import json, sqlite3
from v2_observations import P04aDetectorConfig, P04aDryRunDetector, ScopedReportPolicy
conn = sqlite3.connect({str(db_path)!r})
conn.row_factory = sqlite3.Row
det = P04aDryRunDetector.from_db(conn, config=P04aDetectorConfig(grace_period_seconds=300.0, stale_after_seconds=400.0))
policy = ScopedReportPolicy(
    actor_id="owner-sim",
    allowed_project_uids=frozenset({{{prj_a['project_uid']!r}, {prj_b['project_uid']!r}}}),
    allowed_machine_uids=frozenset({{{m_a['machine_uid']!r}, {m_b['machine_uid']!r}}}),
    can_view_unattributed=True,
)
rep = det.query_scoped_report(policy, now_utc="2026-12-30T11:06:20.000Z")
print(json.dumps({{
    "counts": rep["counts"],
    "acks": [f["acknowledgement"]["reason"] if f["acknowledgement"] else None for f in rep["findings"]],
    "seen_count": len(det._seen_snapshots),
}}))
conn.close()
"""
    env = dict(os.environ, RIALU_TEST="1", TZ="UTC")
    proc = subprocess.run(
        [sys.executable, "-c", probe_code],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout.strip())
    assert out["counts"]["open"] == 2
    assert "Subprocess ack check" in out["acks"]
    assert out["seen_count"] == 4


def test_g2_p04a_atomic_rollback_on_db_outbox_fault_injection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Fault injection during DB/outbox write rolls back BOTH SQLite AND memory; retry succeeds cleanly."""
    db_path = tmp_path / "g2_fault.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    cfg = P04aDetectorConfig(grace_period_seconds=300.0, stale_after_seconds=400.0)

    conn = _connect_fresh(db_path)
    try:
        with conn:
            prj_a = create_project(conn, name="Synth Fault Alpha")
            prj_b = create_project(conn, name="Synth Fault Beta")
            m_a = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-alpha-1")
            m_b = register_machine(conn, machine_name="synth-host-beta", host_boot_id="boot-beta-1")

            det = P04aDryRunDetector(cfg)
            sa0, _ = _make_snapshots(
                ts="2026-12-30T11:00:00.000Z",
                m_alpha_uid=m_a["machine_uid"],
                m_beta_uid=m_b["machine_uid"],
                prj_alpha_uid=prj_a["project_uid"],
                prj_beta_uid=prj_b["project_uid"],
            )
            det.evaluate_machine_snapshot(sa0, source_event_id="flt-a-0", conn=conn)

        events_before = conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0]
        outbox_before = conn.execute("SELECT COUNT(*) FROM v2_outbox_events").fetchone()[0]
        latest_ts_before = dict(det._latest_machine_ts)
        seen_before = dict(det._seen_snapshots)

        # Inject fault on the 2nd record_event call (after p04a.finding.opened writes, when checkpoint writes!)
        real_record_event = p04a_mod.record_event
        call_counter = {"n": 0}

        def _flaky_record_event(*args, **kwargs):
            call_counter["n"] += 1
            if call_counter["n"] == 2:
                raise sqlite3.OperationalError("simulated outbox/checkpoint failure")
            return real_record_event(*args, **kwargs)

        sa1, _ = _make_snapshots(
            ts="2026-12-30T11:06:00.000Z",
            m_alpha_uid=m_a["machine_uid"],
            m_beta_uid=m_b["machine_uid"],
            prj_alpha_uid=prj_a["project_uid"],
            prj_beta_uid=prj_b["project_uid"],
        )

        monkeypatch.setattr(p04a_mod, "record_event", _flaky_record_event)
        with pytest.raises(sqlite3.OperationalError, match="simulated outbox/checkpoint failure"):
            det.evaluate_machine_snapshot(sa1, source_event_id="flt-a-1", conn=conn)
        monkeypatch.setattr(p04a_mod, "record_event", real_record_event)

        # BOTH DB tables AND in-memory state must match pre-fault state 100%!
        assert conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0] == events_before
        assert conn.execute("SELECT COUNT(*) FROM v2_outbox_events").fetchone()[0] == outbox_before
        assert det._findings == {}
        assert det._active_by_instance == {}
        assert det._latest_machine_ts == latest_ts_before
        assert det._seen_snapshots == seen_before

        # Retry the exact same snapshot after transient fault clears -> succeeds cleanly!
        with conn:
            res_retry = det.evaluate_machine_snapshot(sa1, source_event_id="flt-a-1", conn=conn)
        assert len(res_retry["opened_findings"]) == 1
        f_uid = res_retry["opened_findings"][0]

        # Also inject fault on acknowledge_finding -> ack rolls back in memory & DB!
        def _fail_ack(*args, **kwargs):
            raise sqlite3.OperationalError("simulated ack outbox failure")

        ev_before_ack = conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0]
        monkeypatch.setattr(p04a_mod, "record_event", _fail_ack)
        with pytest.raises(sqlite3.OperationalError):
            det.acknowledge_finding(
                finding_uid=f_uid,
                actor_id="owner-sim",
                reason="Should roll back",
                expires_at_utc="2026-12-30T14:00:00.000Z",
                at_utc="2026-12-30T11:06:30.000Z",
                conn=conn,
            )
        monkeypatch.setattr(p04a_mod, "record_event", real_record_event)

        assert det._findings[f_uid].acknowledgement is None
        assert conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0] == ev_before_ack

        # Fresh detector reconstruction matches exact committed state
        det_reloaded = P04aDryRunDetector.from_db(conn, config=cfg)
        assert f_uid in det_reloaded._findings
        assert det_reloaded._findings[f_uid].acknowledgement is None
        assert conn.execute("SELECT COUNT(*) FROM v2_outbox_events WHERE topic = 'p04a.finding.opened'").fetchone()[0] == 1
    finally:
        conn.close()


def test_g2_lineage_and_telemetry_restart_honesty_unknown_not_fabricated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Lineage reconstruction preserves handovers & marks unproved sessions unknown; telemetry single-sample keeps delta unknown."""
    db_path = tmp_path / "g2_lineage_telem.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    registry = build_default_registry()

    conn1 = _connect_fresh(db_path)
    try:
        with conn1:
            prj = create_project(conn1, name="Synth Lineage Restart")
            repo = add_repository(conn1, project_uid=prj["project_uid"], full_name="synth-org/lineage")
            brief = create_brief_revision(
                conn1,
                project_uid=prj["project_uid"],
                repository_uid=repo["repository_uid"],
                repo_full_name="synth-org/lineage",
                brief_path="briefs/L1.md",
                scan_status="in-progress",
                commit_sha="1234" * 10,
                content_sha256="sha256:l1",
            )
            m = register_machine(conn1, machine_name="synth-host-alpha", host_boot_id="boot-l1")
            wt = add_worktree(
                conn1,
                repository_uid=repo["repository_uid"],
                machine_uid=m["machine_uid"],
                host_name="synth-host-alpha",
                worktree_path="/synth/wt/l1",
                branch_name="dev/l1",
                head_commit="1234" * 10,
            )
            run = create_run(conn1, project_uid=prj["project_uid"], brief_revision_uid=brief["brief_revision_uid"], machine_uid=m["machine_uid"])
            att = create_attempt(conn1, run_uid=run["run_uid"])
            # Session persisted in v2_sessions WITHOUT any heartbeat observation event
            unproved_sess = create_session(
                conn1,
                project_uid=prj["project_uid"],
                run_uid=run["run_uid"],
                attempt_uid=att["attempt_uid"],
                machine_uid=m["machine_uid"],
                worktree_uid=wt["worktree_uid"],
                agent_kind="agy",
                host_boot_id="boot-l1",
                process_generation="pgen_unproved_001",
                observed_liveness="alive",
            )

            ledger1 = ObservationLedger(registry, stale_after_seconds=120.0)
            cp = ledger1.create_handover_checkpoint(
                brief_revision_uid=brief["brief_revision_uid"],
                project_uid=prj["project_uid"],
                run_uid=run["run_uid"],
                attempt_uid=att["attempt_uid"],
                from_session_uid=unproved_sess["session_uid"],
                from_adapter_id="agy",
                target_adapter_id="codex",
                checkpoint_summary="Restart-safe handover checkpoint",
                outstanding_gates=["G2"],
                permitted_changes=["v2_observations/*"],
                preserved_evidence_refs=[],
                created_at_utc="2026-12-30T11:00:00.000Z",
                conn=conn1,
            )
            ledger1.ingest_heartbeat(
                adapter_id="codex",
                version="1.0",
                source_event_id="lin-hb-1",
                conn=conn1,
                snapshot={
                    "machine_uid": m["machine_uid"],
                    "machine_alias": "synth-host-alpha",
                    "host_boot_id": "boot-l1",
                    "observed_at_utc": "2026-12-30T11:01:00.000Z",
                    "coverage_status": "complete",
                    "sessions": [
                        {
                            "pid": 8001,
                            "process_start_time_utc": "2026-12-30T11:00:30.000Z",
                            "project_uid": prj["project_uid"],
                            "run_uid": run["run_uid"],
                            "attempt_uid": att["attempt_uid"],
                            "attribution_evidence": ["v2_session_record"],
                            "codex_turn": {"turn_status": "running_tests"},
                        }
                    ],
                },
            )
    finally:
        conn1.close()

    # Reconstruct fresh ObservationLedger on fresh connection
    conn2 = _connect_fresh(db_path)
    try:
        ledger2 = ObservationLedger.from_db(conn2, registry, stale_after_seconds=120.0)
        view2 = ledger2.snapshot_view(now_utc="2026-12-30T11:01:30.000Z")

        # Handover survives restart and continue_from_handover works on fresh instance!
        with conn2:
            cont = ledger2.continue_from_handover(
                conn=conn2,
                handover_uid=cp.handover_uid,
                target_machine_uid=m["machine_uid"],
                target_host_boot_id="boot-l1",
                target_pid=8002,
                target_process_start_time_utc="2026-12-30T11:02:00.000Z",
                target_worktree_uid=wt["worktree_uid"],
                continued_at_utc="2026-12-30T11:02:05.000Z",
            )
        assert cont["new_session"]["run_uid"] == run["run_uid"]

        # Unproved persisted session row MUST appear as unknown (NEVER fabricated 'alive'/'progressing')!
        unproved_views = [
            s for s in view2["sessions"]
            if s["process_identity"]["process_generation"] == "pgen_unproved_001"
        ]
        assert len(unproved_views) == 1
        assert unproved_views[0]["observed_liveness"] == "unknown"
        assert unproved_views[0]["activity_state"] == "unknown"
        assert unproved_views[0]["coverage_status"] == "unknown"

        # Persisted heartbeat session survives restart accurately
        codex_views = [s for s in view2["sessions"] if s["adapter_id"] == "codex"]
        assert len(codex_views) == 1
        assert codex_views[0]["activity_state"] == "progressing"

        # Telemetry restart honesty: single post-restart sample MUST keep throttle_delta=None (unknown, never 0)
        # AND explicit uncertainty note explaining missing prior baseline!
        single_sample = {
            "teas_schema_version": "1.0",
            "machine_uid": m["machine_uid"],
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-l1",
            "source": "teas-fixture",
            "observed_at_utc": "2026-12-30T11:02:00.000Z",
            "coverage_status": "complete",
            "cpu_classes": [{"core_class": "performance", "total_cores": 8, "usable_cores": 8, "free_cores": 4.0}],
            "ram_total_gb": 64.0,
            "ram_free_gb": 32.0,
            "cpu_package_temp_c": 60.0,
            "cpu_temp_limit_c": 95.0,
            "cpu_throttle_events_total": 12,
            "gpus": [],
        }
        telem_single = evaluate_machine_telemetry([single_sample], now_utc="2026-12-30T11:02:10.000Z")
        assert telem_single["cpu"]["throttle_delta"] is None
        assert any("prior" in note.lower() or "baseline" in note.lower() for note in telem_single["uncertainty_notes"])
    finally:
        conn2.close()
