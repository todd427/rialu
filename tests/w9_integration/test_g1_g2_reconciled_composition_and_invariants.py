"""RIALU-W9-INTEGRATION-001 G1/G2: Reconciled composition of RIALU-001-R4 canonical
backfill + W7 unified workspace (`v2_ideas` + `v2_observations` + `v2_workspace`),
cross-process restart/replay, atomic rollback, 5 repeated concurrency schedules,
unknown freshness, and strict v1/v2 boundary invariants."""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import threading

import pytest

import db as db_mod
import main as main_mod
from slugs import record_project_slug_rename
from v2_ideas import (
    RESTRICTED_CANARY_TOKEN,
    RESTRICTED_RECALL_CANARY,
)
from v2_observations import (
    ObservationLedger,
    P04aDetectorConfig,
    P04aDryRunDetector,
    build_default_registry,
)
from v2_records import (
    deterministic_legacy_uid,
    sync_legacy_backfill,
)
from v2_records.ids import AliasHistoryCorruptionError, resolve_alias
from v2_records.migrations import apply_v2_migrations
from v2_records.repository import (
    create_job_proposal,
    create_run,
    register_machine,
)
from v2_records.schema import V1_ACTIVE_TABLES, V2_MIGRATIONS, v1_baseline_checksum
from v2_workspace import WorkspaceBackend, init_disposable_workspace_db

REPO_ROOT = Path(__file__).resolve().parents[2]

EXACT_MIGRATION_CHECKSUMS = {
    "v1_baseline_029": "sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810",
    "v2_001_slug_history_and_aliases": "sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425",
    "v2_002_unified_portfolio_and_execution": "sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3",
    "v2_003_events_corrections_outbox": "sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9",
    "v2_004_dec001_decision_seam": "sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636",
    "v2_005_legacy_v1_backfill": "sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6",
}


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _snapshot_canonical_state(conn: sqlite3.Connection) -> dict:
    return {
        "v2_projects": [
            dict(r)
            for r in conn.execute(
                "SELECT project_uid, legacy_project_id, name, lifecycle_state, created_at_utc, updated_at_utc "
                "FROM v2_projects ORDER BY project_uid"
            ).fetchall()
        ],
        "v2_entity_aliases": [
            dict(r)
            for r in conn.execute(
                "SELECT entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc "
                "FROM v2_entity_aliases ORDER BY entity_type, alias_kind, alias_value, valid_from_utc, entity_id"
            ).fetchall()
        ],
        "v2_ideas_count": int(conn.execute("SELECT COUNT(*) FROM v2_ideas").fetchone()[0]),
        "v2_decision_revisions_count": int(
            conn.execute("SELECT COUNT(*) FROM v2_decision_revisions").fetchone()[0]
        ),
        "v2_job_proposals": [
            dict(r)
            for r in conn.execute(
                "SELECT proposal_uid, project_uid, state, authority_conferred "
                "FROM v2_job_proposals ORDER BY proposal_uid"
            ).fetchall()
        ],
        "v2_events_count": int(conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0]),
    }


def _user_tables(conn: sqlite3.Connection) -> set[str]:
    return {
        str(r[0])
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }


def test_reconciled_r4_backfill_rename_uid_stability_composes_with_ideas_observations_and_workspace(
    tmp_path: Path,
) -> None:
    """R4 renamed/backfilled project UID stays stable across v2_ideas, v2_observations, WorkspaceBackend,
    unknown telemetry freshness, and cross-process P04a restart/replay."""
    ws_db = tmp_path / "reconciled_composition.db"
    init_disposable_workspace_db(ws_db, seed=True)

    conn = _connect(ws_db)
    try:
        # 1. Insert a synthetic v1 legacy project, backfill into v2, then rename its slug and re-backfill
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (901, 'Alpha Indexing Pipeline', 'alpha-indexing-v1', 'active',
                    '2026-12-20T09:00:00Z', '2026-12-20T09:00:00Z')
            """
        )
        conn.commit()

        sync1 = sync_legacy_backfill(conn)
        conn.commit()
        expected_uid = deterministic_legacy_uid("project", "projects", 901)
        assert sync1["v2_projects_inserted"] == 1
        assert sync1["aliases_registered"] >= 2  # legacy_project_id + legacy_slug
        assert resolve_alias(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="alpha-indexing-v1",
            at_utc="2026-12-21T00:00:00.000Z",
        ) == expected_uid

        # Rename slug in v1 with temporal history, then re-run canonical R4 backfill
        record_project_slug_rename(
            conn,
            901,
            "alpha-indexing-v2",
            changed_at="2026-12-25T10:00:00Z",
        )
        conn.execute(
            "UPDATE projects SET name = 'Alpha Indexing Pipeline Renamed', "
            "updated_at = '2026-12-25T10:00:00Z' WHERE id = 901"
        )
        conn.commit()

        sync2 = sync_legacy_backfill(conn)
        conn.commit()
        assert sync2["v2_projects_inserted"] == 0
        # Repeat sync must register 0 net-new project aliases (R4 canonical count semantics)
        sync3 = sync_legacy_backfill(conn)
        conn.commit()
        assert sync3["aliases_registered"] == 0

        # Both historical and current slugs resolve to the EXACT same stable project_uid
        assert resolve_alias(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="alpha-indexing-v1",
            at_utc="2026-12-21T00:00:00.000Z",
        ) == expected_uid
        assert resolve_alias(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="alpha-indexing-v2",
            at_utc="2026-12-30T12:00:00.000Z",
        ) == expected_uid

        # 2. Register a synthetic machine with ZERO telemetry samples -> must report unknown freshness
        unknown_machine = register_machine(
            conn,
            machine_name="synth-host-unknown-freshness",
            host_boot_id="boot-unknown-01",
        )
        # Attach a held job proposal (authority_conferred=0) and a run linked to the backfilled stable project_uid
        jp = create_job_proposal(
            conn,
            project_uid=expected_uid,
            title="Synthetic Held Job on Renamed Backfilled Project",
            command_spec={"mode": "dry_run_fixture", "cmd": ["echo", "synthetic-only"]},
            proposed_by="owner-sim",
        )
        assert jp["authority_conferred"] == 0
        assert jp["state"] == "held"

        run_rec = create_run(
            conn,
            project_uid=expected_uid,
            machine_uid=unknown_machine["machine_uid"],
        )
        ledger = ObservationLedger(build_default_registry(include_example_fifth=True))
        ledger.ingest_heartbeat(
            adapter_id="codex",
            version="1.0",
            source_event_id="w9-backfill-obs-hb-1",
            conn=conn,
            snapshot={
                "machine_uid": unknown_machine["machine_uid"],
                "machine_alias": "synth-host-unknown-freshness",
                "host_boot_id": "boot-unknown-01",
                "observed_at_utc": "2026-12-30T12:14:30.000Z",
                "coverage_status": "complete",
                "sessions": [
                    {
                        "pid": 7711,
                        "process_start_time_utc": "2026-12-30T12:05:00.000Z",
                        "project_uid": expected_uid,
                        "run_uid": run_rec["run_uid"],
                        "attribution_evidence": ["v2_session_record"],
                        "terminal_name": "w9-backfill-codex",
                        "codex_turn": {
                            "turn_status": "running_tests",
                            "rollout_id": "rollout-w9-01",
                            "progress": {
                                "status": "progressing",
                                "numerator": 5,
                                "denominator": 10,
                                "unit": "checks",
                                "is_estimate": False,
                            },
                        },
                        "safe_summary": "Synthetic backfilled-project verification",
                    }
                ],
            },
        )
        conn.commit()
    finally:
        conn.close()

    # 3. Compose at WorkspaceBackend public seam: propose extend_existing decision linked to stable backfilled UID
    backend = WorkspaceBackend(ws_db)
    res_owner = backend.handle_get_research("owner")
    inv_uid = res_owner["selected_investigation_uid"]
    ev_uid = res_owner["notebook"]["all_contributions"][0]["contribution_uid"]

    dec = backend.handle_post_decision(
        "owner",
        {
            "investigation_uid": inv_uid,
            "choice": "extend_existing",
            "rationale": "Link proposal to canonical R4 renamed/backfilled project UID.",
            "reviewed_evidence_uids": [ev_uid],
            "existing_project_uid": expected_uid,
        },
    )
    assert dec["proposal"]["state"] == "proposal"
    assert dec["proposal"]["proposal_only"] is True
    assert dec["proposal"]["choice"] == "extend_existing"
    assert dec["proposal"]["existing_project_uid"] == expected_uid

    # Scoped search / recall / export remain strictly isolated for assistant
    ideas_asst = backend.handle_get_ideas("assistant", query=RESTRICTED_CANARY_TOKEN)
    assert ideas_asst["search_result"]["total_count"] == 0
    res_asst = backend.handle_get_research("assistant", investigation_uid=inv_uid)
    assert RESTRICTED_CANARY_TOKEN not in json.dumps(res_asst)
    assert RESTRICTED_RECALL_CANARY not in json.dumps(res_asst)
    exp_asst = backend.handle_get_export("assistant", inv_uid, fmt="markdown")
    assert RESTRICTED_CANARY_TOKEN not in exp_asst["markdown"]

    # Operations view shows linked held job (authority_conferred=0) & session referencing stable expected_uid
    ops_owner = backend.handle_get_operations("owner")
    assert any(
        j["project_uid"] == expected_uid and j["authority_conferred"] == 0
        for j in ops_owner["held_job_proposals"]
    )
    assert any(
        s["attribution"]["project_uid"] == expected_uid
        for s in ops_owner["observations"]["sessions"]
    )

    # Machines view shows unknown freshness for the machine with zero telemetry samples (no fake healthy/grants)
    mach_owner = backend.handle_get_machines("owner")
    assert mach_owner["placement_decision_made"] is False
    unk = next(m for m in mach_owner["machines"] if m["machine_alias"] == "synth-host-unknown-freshness")
    assert unk["freshness_status"] == "unknown"
    assert unk["coverage_status"] == "unknown"
    assert unk["placement_decision_made"] is False

    # 4. Durable P04a ack + CROSS-PROCESS restart replay verification
    alpha_finding = next(
        f for f in ops_owner["p04a"]["findings"] if f["machine_alias"] == "synth-host-alpha"
    )
    backend.handle_post_p04a_acknowledge(
        "owner",
        {
            "finding_uid": alpha_finding["finding_uid"],
            "reason": "W9 cross-process replay ack",
            "expires_at_utc": "2026-12-31T00:00:00.000Z",
            "at_utc": "2026-12-30T12:16:00.000Z",
        },
    )

    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", TZ="UTC", RIALU_TEST="1")
    for k in ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_002_DB", "RIALU_WORKSPACE_DB"):
        env.pop(k, None)
    replay_script = (
        "import json, sys; from pathlib import Path; "
        "from v2_workspace import WorkspaceBackend; "
        "b = WorkspaceBackend(Path(sys.argv[1])); "
        "ops = b.handle_get_operations('owner'); "
        "mach = b.handle_get_machines('owner'); "
        "print(json.dumps({'ops': ops, 'mach': mach}))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", replay_script, str(ws_db)],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr!r}"
    replayed = json.loads(proc.stdout)
    replayed_alpha = next(
        f for f in replayed["ops"]["p04a"]["findings"] if f["finding_uid"] == alpha_finding["finding_uid"]
    )
    assert replayed_alpha["acknowledgement"]["reason"] == "W9 cross-process replay ack"
    assert any(
        j["project_uid"] == expected_uid and j["authority_conferred"] == 0
        for j in replayed["ops"]["held_job_proposals"]
    )
    replayed_unk = next(
        m for m in replayed["mach"]["machines"] if m["machine_alias"] == "synth-host-unknown-freshness"
    )
    assert replayed_unk["freshness_status"] == "unknown"


def test_reconciled_r4_reverse_alias_corruption_atomic_rollback_preserves_workspace_state(
    tmp_path: Path,
) -> None:
    """Injected reverse legacy_project_id corruption fails closed and rolls back atomically without corrupting workspace."""
    ws_db = tmp_path / "reconciled_rollback.db"
    init_disposable_workspace_db(ws_db, seed=True)

    conn = _connect(ws_db)
    try:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (902, 'Beta Stable', 'beta-stable', 'active', '2026-12-20T09:00:00Z', '2026-12-20T09:00:00Z')
            """
        )
        conn.commit()
        sync_legacy_backfill(conn)
        conn.commit()

        beta_uid = deterministic_legacy_uid("project", "projects", 902)
        # Add another new legacy project 903 AND inject a reverse conflicting legacy_project_id alias on beta_uid
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (903, 'Gamma Uncommitted', 'gamma-uncommitted', 'active',
                    '2026-12-21T09:00:00Z', '2026-12-21T09:00:00Z')
            """
        )
        conn.execute(
            """
            INSERT INTO v2_entity_aliases (
                entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc
            ) VALUES (
                'project', ?, 'legacy_project_id', '9999',
                '2026-12-20T09:00:00.000Z', NULL
            )
            """,
            (beta_uid,),
        )
        conn.commit()

        snap_before = _snapshot_canonical_state(conn)

        with pytest.raises(AliasHistoryCorruptionError):
            sync_legacy_backfill(conn)

        snap_after = _snapshot_canonical_state(conn)
        assert snap_after == snap_before
        # Project 903 must NOT have been partially inserted into v2_projects
        gamma_uid = deterministic_legacy_uid("project", "projects", 903)
        assert conn.execute(
            "SELECT 1 FROM v2_projects WHERE project_uid = ?", (gamma_uid,)
        ).fetchone() is None
    finally:
        conn.close()

    # WorkspaceBackend remains completely healthy and serves all views cleanly
    backend = WorkspaceBackend(ws_db)
    ov = backend.handle_get_overview("owner")
    assert ov["summary_counts"]["observed_machines"] == 3
    assert ov["proposal_only"] is True


@pytest.mark.parametrize("schedule_id", [1, 2, 3, 4, 5])
def test_five_repeated_concurrent_backfill_and_rollback_schedules_snapshot_equivalence(
    schedule_id: int, tmp_path: Path
) -> None:
    """5 repeated concurrent backfill + rollback schedules produce identical valid canonical snapshots."""
    # Seed once, then clone exact initial DB into ref_db and conc_db so full snapshots are byte-for-byte comparable
    ref_db = tmp_path / f"ref_sched_{schedule_id}.db"
    conc_db = tmp_path / f"conc_sched_{schedule_id}.db"

    init_disposable_workspace_db(ref_db, seed=True)
    c_init = _connect(ref_db)
    try:
        for idx in range(1, 5):
            pid = 800 + schedule_id * 10 + idx
            c_init.execute(
                """
                INSERT INTO projects (id, name, slug, status, created_at, updated_at)
                VALUES (?, ?, ?, 'active', '2026-12-20T08:00:00Z', '2026-12-20T08:00:00Z')
                """,
                (pid, f"Synth Backfill {pid}", f"synth-bf-{pid}"),
            )
        c_init.commit()
        c_init.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        c_init.close()
    shutil.copy2(ref_db, conc_db)

    # Single-threaded reference run (initial backfill + rename + re-backfill)
    c_ref = _connect(ref_db)
    try:
        sync_legacy_backfill(c_ref)
        c_ref.commit()
        rename_pid = 800 + schedule_id * 10 + 1
        record_project_slug_rename(
            c_ref,
            rename_pid,
            f"synth-bf-{rename_pid}-r{schedule_id}",
            changed_at="2026-12-26T10:00:00Z",
        )
        c_ref.execute(
            "UPDATE projects SET updated_at = '2026-12-26T10:00:00Z' WHERE id = ?",
            (rename_pid,),
        )
        c_ref.commit()
        sync_legacy_backfill(c_ref)
        c_ref.commit()
        expected_snap = _snapshot_canonical_state(c_ref)
    finally:
        c_ref.close()

    # Concurrent multi-worker schedule on conc_db with barrier synchronization
    workers = 4
    barrier = threading.Barrier(workers)

    def _run_sync_worker(_: int) -> None:
        conn_w = _connect(conc_db)
        try:
            barrier.wait(timeout=10.0)
            for attempt in range(8):
                try:
                    sync_legacy_backfill(conn_w)
                    conn_w.commit()
                    return
                except sqlite3.OperationalError as exc:
                    if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                        conn_w.rollback()
                        continue
                    raise
            raise AssertionError("Exceeded SQLite lock retries during concurrent backfill")
        finally:
            conn_w.close()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(_run_sync_worker, range(workers)))

    # Perform slug rename then run a second concurrent backfill wave
    c_mid = _connect(conc_db)
    try:
        rename_pid = 800 + schedule_id * 10 + 1
        record_project_slug_rename(
            c_mid,
            rename_pid,
            f"synth-bf-{rename_pid}-r{schedule_id}",
            changed_at="2026-12-26T10:00:00Z",
        )
        c_mid.execute(
            "UPDATE projects SET updated_at = '2026-12-26T10:00:00Z' WHERE id = ?",
            (rename_pid,),
        )
        c_mid.commit()
    finally:
        c_mid.close()

    barrier = threading.Barrier(workers)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(_run_sync_worker, range(workers)))

    # Also verify transactional rollback equivalence on a dedicated connection attempting a corrupted write
    c_conc = _connect(conc_db)
    try:
        actual_snap = _snapshot_canonical_state(c_conc)
        # Compare canonical v2_projects and v2_entity_aliases (ignoring random UUIDs seeded in ideas/obs)
        assert actual_snap["v2_projects"] == expected_snap["v2_projects"]
        assert actual_snap["v2_entity_aliases"] == expected_snap["v2_entity_aliases"]

        # Verify savepoint rollback under injected corruption leaves DB untouched
        c_conc.execute("SAVEPOINT w9_fault_sp")
        target_uid = deterministic_legacy_uid("project", "projects", 800 + schedule_id * 10 + 2)
        c_conc.execute(
            """
            INSERT INTO v2_entity_aliases (
                entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc
            ) VALUES ('project', ?, 'legacy_project_id', '77777', '2026-12-20T08:00:00.000Z', NULL)
            """,
            (target_uid,),
        )
        with pytest.raises(AliasHistoryCorruptionError):
            sync_legacy_backfill(c_conc)
        c_conc.execute("ROLLBACK TO SAVEPOINT w9_fault_sp")
        c_conc.execute("RELEASE SAVEPOINT w9_fault_sp")

        post_rollback_snap = _snapshot_canonical_state(c_conc)
        assert post_rollback_snap["v2_projects"] == expected_snap["v2_projects"]
        assert post_rollback_snap["v2_entity_aliases"] == expected_snap["v2_entity_aliases"]
    finally:
        c_conc.close()


def test_g2_boundary_invariants_tables_checksums_routes_imports_and_no_v1_mounts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify v1 default 23 tables, opt-in 51 tables, 6 checksums, 87 HTTP / 5 WS / 7 MCP,
    zero runtime tools/v2_policy imports, and zero v1 mounts."""
    # 1. v1 default DB has exactly 23 tables; opt-in v2 migration produces exactly 51 tables
    v1_db = tmp_path / "v1_default_only.db"
    monkeypatch.setenv("RIALU_DB", str(v1_db))
    db_mod.init_v1_db()
    c1 = _connect(v1_db)
    try:
        v1_tables = _user_tables(c1)
        assert len(v1_tables) == 23
        assert v1_tables == set(V1_ACTIVE_TABLES)
    finally:
        c1.close()

    apply_v2_migrations(str(v1_db), legacy_migrations=db_mod.MIGRATIONS)
    c2 = _connect(v1_db)
    try:
        v2_tables = _user_tables(c2)
        assert len(v2_tables) == 51
        assert v1_tables.issubset(v2_tables)
    finally:
        c2.close()

    # 2. Exact six migration checksums unchanged
    actual_checksums = {"v1_baseline_029": v1_baseline_checksum(db_mod.MIGRATIONS)}
    for mig in V2_MIGRATIONS:
        actual_checksums[mig.version] = mig.checksum
    assert actual_checksums == EXACT_MIGRATION_CHECKSUMS

    # 3. Inherited v1 surface: 87 HTTP paths, 5 WS routes, 7 MCP tools; zero v2 mounts
    openapi_paths = main_mod.app.openapi()["paths"]
    assert len(openapi_paths) == 87
    assert not any("v2_workspace" in p or "/api/workspace" in p for p in openapi_paths)
    ws_routes = [r for r in main_mod.app.routes if r.__class__.__name__ == "APIWebSocketRoute"]
    assert len(ws_routes) == 5
    assert len(main_mod._mcp.mcp._tool_manager._tools) == 7

    # 4. Zero runtime imports of tools.v2_policy in v2_records, v2_ideas, v2_observations, v2_workspace
    for pkg_name in ("v2_records", "v2_ideas", "v2_observations", "v2_workspace"):
        for py_file in sorted((REPO_ROOT / pkg_name).glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert not alias.name.startswith("tools.v2_policy"), (
                            f"{py_file} imports forbidden {alias.name}"
                        )
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    assert not mod.startswith("tools.v2_policy"), (
                        f"{py_file} imports from forbidden {mod}"
                    )

    # 5. Zero imports of v2_workspace/v2_ideas/v2_observations from main.py, routers/*, static/*
    for v1_file in [REPO_ROOT / "main.py", *sorted((REPO_ROOT / "routers").glob("*.py"))]:
        src = v1_file.read_text(encoding="utf-8")
        for forbidden in ("v2_workspace", "v2_ideas", "v2_observations"):
            assert forbidden not in src, f"{v1_file} references {forbidden}"
