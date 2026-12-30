"""
tests/v2/test_rialu_001_r1_opt_in_migrations.py — RIALU-001-R1 G0/G1/G2 qualification tests.

Verifies that:
- Ordinary startup (`init_db()` default and FastAPI `main.lifespan`) on both an
  empty store and a representative populated 23-table v1 fixture stays strictly
  v1-only: zero v2 tables, zero migration ledger tables, zero slug history table,
  zero v2 triggers, zero backfill, and zero mutation to v1 data/queries.
- Repeat ordinary startup is idempotent.
- No environment variable or implicit import/connection path triggers v2 activation.
- Explicit opt-in (`init_db(include_v2=True)` or offline `apply_v2_migrations`)
  applies all versioned v2 migrations + backfill with exact pinned RIALU-001
  checksums, FK/integrity checks, two-pass idempotency, preserved legacy IDs/slugs/
  unknowns/queries, zero production funding seed, and inert fail-closed authority.
- Once v2 exists, subsequent ordinary startup does NOT drop or mutate v2 records
  and does NOT auto-advance newer pending migration generations.
- Concurrent migration calls, failed/interrupted migrations, and rollback on a
  copied fixture all leave v1 tables and rows completely intact.
"""

from __future__ import annotations

import ast
import inspect
import os
import shutil
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import db as db_module
import main
import mcp_server
from db import MIGRATIONS, _db_path, db, get_connection, init_db, init_v1_db
from v2_records import (
    DEFAULT_INERT_AUTHORITY,
    SimulatedAuthorityDeniedError,
    append_decision_revision,
    create_decision_register,
    create_programme,
    create_project,
    create_run,
    enqueue_outbox_event,
)
from v2_records.migrations import (
    MigrationChecksumError,
    MigrationError,
    apply_v2_migrations,
    get_applied_migrations,
    get_migration_log,
    rollback_v2_migrations,
    verify_schema_integrity,
)
from v2_records.schema import (
    V1_ACTIVE_TABLES,
    V1_BASELINE_VERSION,
    V2_MIGRATIONS,
    VersionedMigration,
    v1_baseline_checksum,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

PINNED_RIALU_001_CHECKSUMS: dict[str, str] = {
    "v1_baseline_029": "sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810",
    "v2_001_slug_history_and_aliases": "sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425",
    "v2_002_unified_portfolio_and_execution": "sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3",
    "v2_003_events_corrections_outbox": "sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9",
    "v2_004_dec001_decision_seam": "sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636",
    "v2_005_legacy_v1_backfill": "sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6",
}

V2_AND_LEDGER_TABLES = frozenset({
    "schema_migrations",
    "schema_migration_log",
    "project_slug_history",
    "v2_entity_aliases",
    "v2_programmes",
    "v2_ideas",
    "v2_investigations",
    "v2_contributions",
    "v2_projects",
    "v2_repositories",
    "v2_machines",
    "v2_worktrees",
    "v2_workstreams",
    "v2_brief_revisions",
    "v2_job_proposals",
    "v2_runs",
    "v2_run_attempts",
    "v2_sessions",
    "v2_resource_allocations",
    "v2_results",
    "v2_publication_records",
    "v2_deploy_links",
    "v2_events",
    "v2_corrections",
    "v2_outbox_events",
    "v2_decisions",
    "v2_decision_revisions",
    "v2_decision_impacts",
})


@contextmanager
def _isolated_app_client():
    """Run main.app lifespan cleanly in disposable RIALU_TEST=1 mode with no poller/network."""
    orig_mgr = mcp_server.mcp._session_manager
    mcp_server.mcp._session_manager = None
    mcp_server.mcp.streamable_http_app()
    try:
        with TestClient(main.app) as client:
            yield client
    finally:
        mcp_server.mcp._session_manager = orig_mgr


def _list_user_tables(conn: sqlite3.Connection) -> set[str]:
    return {
        r["name"]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }


def _list_triggers(conn: sqlite3.Connection) -> set[str]:
    return {
        r["name"]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'"
        ).fetchall()
    }


def _seed_representative_v1_fixture() -> dict[str, int]:
    """Populate a representative disposable v1 fixture spanning all 23 v1 tables."""
    init_v1_db()
    with db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, phase, status, notes, repo_url, machine, platform,
                                  created_at, updated_at, narrative_written_at, cost_limit_hr)
            VALUES
                (49, 'Geall (watchdog)', 'geall', 'phase-1', 'development', 'watchdog notes',
                 'https://github.com/todd427/foxxelabs-config', 'host-a', 'fly.io',
                 '2026-06-01 10:00:00', '2026-06-01 10:00:00', '2026-06-01 10:00:00', 2.0),
                (130, 'Geall (norms)', 'geall-49', 'research', 'research', 'norms notes',
                 'https://github.com/todd427/geall', 'host-b', 'local',
                 '2026-10-01 10:00:00', '2026-10-01 10:00:00', '2026-10-01 10:00:00', 3.0),
                (201, 'Dréacht', 'dréacht', 'draft', 'experimental-weird-legacy', 'diacritic slug',
                 'https://github.com/todd427/dreacht', 'host-a', 'fly.io',
                 '2026-07-01 09:00:00', '2026-07-01 09:00:00', '2026-07-01 09:00:00', 1.5)
            """
        )
        conn.execute(
            "INSERT INTO milestones (id, project_id, title, done) VALUES (10, 49, 'Ship schema', 0)"
        )
        conn.execute(
            "INSERT INTO milestone_review_log (milestone_id, project_name, milestone_title, action, evidence) "
            "VALUES (10, 'Geall (watchdog)', 'Ship schema', 'checked', 'synthetic commit')"
        )
        conn.execute(
            "INSERT INTO sessions (id, project_id, session_type, notes, duration_minutes) "
            "VALUES (20, 49, 'code', 'session note', 45)"
        )
        conn.execute(
            "INSERT INTO worklog (id, project_id, date, minutes, session_type, notes, lines_added, lines_removed) "
            "VALUES (30, 49, '2026-12-01', 60, 'code', '[auto-git] synthetic', 120, 15)"
        )
        conn.execute(
            "INSERT INTO budget (platform, service_name, cost_gbp, period) VALUES ('fly.io', 'geall', 12.5, 'monthly')"
        )
        conn.execute(
            "INSERT INTO api_registry (id, name, provider) VALUES (5, 'Anthropic', 'anthropic')"
        )
        conn.execute(
            "INSERT INTO api_project_map (api_id, project_id, is_primary) VALUES (5, 49, 1)"
        )
        conn.execute(
            "INSERT INTO api_usage (api_id, project_id, tokens_in, tokens_out, cost_gbp) VALUES (5, 49, 1000, 500, 0.25)"
        )
        conn.execute(
            "INSERT INTO deployments_cache (platform, service_name, status) VALUES ('fly.io', 'geall', 'running')"
        )
        conn.execute(
            "INSERT INTO deploy_history (id, service_name, platform, result, commit_hash, deployed_at) "
            "VALUES (77, 'geall', 'fly.io', 'success', 'abc1234', '2026-11-15 12:00:00')"
        )
        conn.execute(
            "INSERT INTO machine_heartbeats (machine_name, cpu_pct, ram_pct, gpu_pct, cpu_temp_c, load_1m) "
            "VALUES ('host-a', 22.5, 40.0, NULL, NULL, 0.8)"
        )
        conn.execute(
            "INSERT INTO agent_actions (machine_name, action_type, status) VALUES ('host-a', 'git_pull', 'done')"
        )
        conn.execute(
            "INSERT INTO terminal_sessions (machine_name, channel_id) VALUES ('host-a', 'ch-001')"
        )
        conn.execute(
            "INSERT INTO anthropic_usage (usage_date, model, api_key_name, input_tokens, output_tokens, cost_usd) "
            "VALUES ('2026-12-20', 'claude-sonnet', 'key-a', 5000, 1200, 0.42)"
        )
        conn.execute(
            "INSERT INTO agents (id, machine, name, status) VALUES ('agent-1', 'host-a', 'worker-a', 'online')"
        )
        conn.execute(
            "INSERT INTO decisions (id, project_id, trigger_type, status, payload, agent_id) "
            "VALUES ('leg-dec-1', 49, 'deploy_gate', 'pending', '{\"summary\":\"synthetic\"}', 'agent-1')"
        )
        conn.execute(
            "INSERT INTO agent_events (id, agent_id, project_id, event_type, payload) "
            "VALUES ('leg-evt-1', 'agent-1', 49, 'heartbeat', '{}')"
        )
        conn.execute(
            "INSERT INTO github_repos (id, full_name, name, html_url) "
            "VALUES (9001, 'todd427/geall', 'geall', 'https://github.com/todd427/geall')"
        )
        conn.execute(
            "INSERT INTO divergence_log (project_id, project_name, flag) VALUES (49, 'Geall (watchdog)', 'healthy')"
        )
        conn.execute(
            "INSERT INTO project_spend (rollup_key, project_id, window_start, window_end, cost_usd, input_tokens, output_tokens) "
            "VALUES ('geall|2026-10-10T00:00:00Z|2026-10-10T01:00:00Z', 'geall', "
            "'2026-10-10T00:00:00Z', '2026-10-10T01:00:00Z', 1.25, 10000, 2000)"
        )
        conn.execute(
            "INSERT INTO briefs (repo, path, title, status, age_days, scanned_at) "
            "VALUES ('todd427/geall', 'briefs/B-1.md', 'Synthetic Brief', 'ready', 3, '2026-12-20T00:00:00Z')"
        )
        conn.execute(
            "INSERT INTO lifecycle_runs (source, run_at, matched, unmatched, payload) "
            "VALUES ('rian', '2026-12-20T00:00:00Z', 3, 0, '[]')"
        )
        return {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in V1_ACTIVE_TABLES
        }


def _snapshot_v1_state(conn: sqlite3.Connection) -> dict:
    return {
        "tables": _list_user_tables(conn),
        "triggers": _list_triggers(conn),
        "schemas": {
            t: conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()["sql"]
            for t in V1_ACTIVE_TABLES
        },
        "counts": {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in V1_ACTIVE_TABLES
        },
        "projects": [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ],
        "deploy_history": [
            dict(r) for r in conn.execute("SELECT * FROM deploy_history ORDER BY id ASC").fetchall()
        ],
        "decisions": [
            dict(r) for r in conn.execute("SELECT * FROM decisions ORDER BY id ASC").fetchall()
        ],
        "project_spend": [
            dict(r) for r in conn.execute("SELECT * FROM project_spend ORDER BY rollup_key ASC").fetchall()
        ],
    }


# ---------------------------------------------------------------------------
# G0 / G1 / G2 — Default ordinary startup must remain strictly v1-only
# ---------------------------------------------------------------------------

def test_r1_default_init_db_on_empty_store_is_v1_only_and_idempotent():
    """Ordinary default init_db() on an empty store creates only the 23 v1 tables."""
    init_db()
    with db() as conn:
        tables_pass1 = _list_user_tables(conn)
        triggers_pass1 = _list_triggers(conn)
        assert tables_pass1 == set(V1_ACTIVE_TABLES)
        assert tables_pass1.isdisjoint(V2_AND_LEDGER_TABLES)
        assert triggers_pass1 == set()
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchall()[0][0] == "ok"

    # Repeat startup is idempotent and still v1-only
    init_db()
    with db() as conn:
        assert _list_user_tables(conn) == set(V1_ACTIVE_TABLES)
        assert _list_triggers(conn) == set()


def test_r1_default_init_db_on_v1_fixture_adds_no_v2_schema_ledger_or_mutations():
    """Frozen G0 red test: default startup on populated v1 fixture stays v1-only."""
    pre_counts = _seed_representative_v1_fixture()
    assert all(c >= 1 for c in pre_counts.values())

    with db() as conn:
        before = _snapshot_v1_state(conn)

    # Simulate ordinary startup twice (default init_db() with no opt-in)
    init_db()
    init_db()

    with db() as conn:
        after = _snapshot_v1_state(conn)
        assert after["tables"] == set(V1_ACTIVE_TABLES)
        assert after["tables"].isdisjoint(V2_AND_LEDGER_TABLES)
        assert after["triggers"] == set()
        assert after == before
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchall()[0][0] == "ok"


def test_r1_fastapi_lifespan_startup_stays_v1_only_on_empty_and_populated_fixture():
    """Actual FastAPI startup lifespan (main.app) in isolated test env remains v1-only."""
    # 1. Empty store via real FastAPI lifespan startup
    with _isolated_app_client() as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    with db() as conn:
        assert _list_user_tables(conn) == set(V1_ACTIVE_TABLES)
        assert _list_triggers(conn) == set()

    # 2. Populated 23-table v1 fixture via real FastAPI lifespan startup (twice)
    _seed_representative_v1_fixture()
    with db() as conn:
        before = _snapshot_v1_state(conn)

    for _ in range(2):
        with _isolated_app_client() as client:
            resp = client.get("/api/projects")
            assert resp.status_code == 200
            slugs = {p["slug"] for p in resp.json()}
            assert {"geall", "geall-49", "dréacht"}.issubset(slugs)

    with db() as conn:
        after = _snapshot_v1_state(conn)
        assert after["tables"] == set(V1_ACTIVE_TABLES)
        assert after["tables"].isdisjoint(V2_AND_LEDGER_TABLES)
        assert after == before


def test_r1_no_env_flag_or_implicit_connection_activates_v2(monkeypatch):
    """No environment variable, non-bool arg, or connection open path implicitly activates v2."""
    for env_key in (
        "RIALU_INCLUDE_V2",
        "RIALU_V2_MIGRATE",
        "RIALU_AUTO_MIGRATE_V2",
        "RIALU_ENABLE_V2",
        "ENABLE_V2_MIGRATIONS",
    ):
        monkeypatch.setenv(env_key, "1")

    sig = inspect.signature(init_db)
    param = sig.parameters["include_v2"]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    assert param.default is False

    # Reject non-boolean truthy strings such as include_v2="false"
    with pytest.raises(TypeError, match="include_v2 must be a bool"):
        init_db(include_v2="false")  # type: ignore[arg-type]

    init_db()
    init_db(include_v2=False)
    conn = get_connection()
    try:
        assert _list_user_tables(conn) == set(V1_ACTIVE_TABLES)
    finally:
        conn.close()

    # Static boundary verification: main.py and seed_config.py only call bare init_db()
    for rel_path in ("main.py", "seed_config.py"):
        tree = ast.parse((REPO_ROOT / rel_path).read_text(encoding="utf-8"))
        init_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "init_db"
        ]
        assert len(init_calls) == 1, f"Expected 1 init_db call in {rel_path}"
        assert init_calls[0].args == []
        assert init_calls[0].keywords == []


# ---------------------------------------------------------------------------
# G1 / G2 — Explicit opt-in activation, checksum preservation & coexistence
# ---------------------------------------------------------------------------

def test_r1_explicit_opt_in_preserves_pinned_checksums_and_two_pass_idempotency():
    """Explicit init_db(include_v2=True) applies pinned v2 migrations idempotently."""
    assert v1_baseline_checksum(MIGRATIONS) == PINNED_RIALU_001_CHECKSUMS[V1_BASELINE_VERSION]
    for mig in V2_MIGRATIONS:
        assert mig.checksum == PINNED_RIALU_001_CHECKSUMS[mig.version]

    pre_counts = _seed_representative_v1_fixture()
    with db() as conn:
        pre_projects = [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ]

    # Explicit opt-in pass 1
    init_db(include_v2=True)
    with db() as conn:
        tables = sorted(_list_user_tables(conn))
        counts_1 = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        applied = get_applied_migrations(conn)
        assert {r["version"]: r["checksum"] for r in applied} == PINNED_RIALU_001_CHECKSUMS
        assert verify_schema_integrity(conn)["ok"] is True
        # No production funding seed and no live/private authority
        assert conn.execute("SELECT COUNT(*) FROM v2_decisions").fetchone()[0] == 0
        assert DEFAULT_INERT_AUTHORITY.privileged_authority_active is False

    # Explicit opt-in pass 2
    init_db(include_v2=True)
    with db() as conn:
        counts_2 = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        assert counts_1 == counts_2
        for t in V1_ACTIVE_TABLES:
            assert counts_2[t] == pre_counts[t]
        post_projects = [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ]
        assert post_projects == pre_projects


def test_r1_existing_v2_not_dropped_mutated_or_auto_advanced_by_ordinary_startup(monkeypatch):
    """Once v2 exists, normal startup leaves v2 data intact and never auto-advances new migrations."""
    _seed_representative_v1_fixture()
    init_db(include_v2=True)

    # Populate synthetic v2 records, outbox, and a DEC-001 proposal
    with db() as conn:
        prg = create_programme(conn, name="Opt-In Qualification Programme")
        prj = create_project(conn, name="Synthetic V2 Project", programme_uid=prg["programme_uid"])
        run = create_run(conn, project_uid=prj["project_uid"])
        enqueue_outbox_event(
            conn,
            idempotency_key="r1-coexist-obx-1",
            topic="r1.qualification",
            entity_type="run",
            entity_uid=run["run_uid"],
            payload={"status": "recorded"},
        )
        create_decision_register(
            conn,
            decision_key="sim.r1.coexist.check",
            scope="programme",
            subject="coexistence",
        )
        append_decision_revision(
            conn,
            decision_key="sim.r1.coexist.check",
            value=42,
            value_type="integer",
            state="proposal",
            idempotency_key="r1-coexist-prop-1",
            effective_from_utc=None,
        )
        # Inert authority still fail-closed
        with pytest.raises(SimulatedAuthorityDeniedError):
            append_decision_revision(
                conn,
                decision_key="sim.r1.coexist.check",
                value=42,
                value_type="integer",
                state="approved",
                idempotency_key="r1-coexist-app-denied",
            )

    with db() as conn:
        tables_before = sorted(_list_user_tables(conn))
        counts_before = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables_before
        }
        applied_before = get_applied_migrations(conn)
        log_before = get_migration_log(conn)
        run_before = dict(
            conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (run["run_uid"],)).fetchone()
        )

    # Simulate a newer pending v2 migration generation registered in code
    future_mig = VersionedMigration(
        version="v2_006_simulated_future_generation",
        description="Simulated future v2 generation that ordinary startup must NOT auto-advance",
        up_sql=("CREATE TABLE v2_future_generation (id INTEGER PRIMARY KEY)",),
        down_sql=("DROP TABLE IF EXISTS v2_future_generation",),
        reversible_plan="Drop v2_future_generation",
    )
    extended_migrations = (*V2_MIGRATIONS, future_mig)
    import v2_records.migrations as mig_mod
    monkeypatch.setattr(mig_mod, "V2_MIGRATIONS", extended_migrations)

    # Run ordinary startup via both direct init_db() and FastAPI TestClient lifespan
    init_db()
    with _isolated_app_client() as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/projects").status_code == 200

    with db() as conn:
        tables_after = sorted(_list_user_tables(conn))
        counts_after = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables_after
        }
        assert tables_after == tables_before
        assert "v2_future_generation" not in tables_after
        assert counts_after == counts_before
        assert get_applied_migrations(conn) == applied_before
        assert get_migration_log(conn) == log_before
        run_after = dict(
            conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (run["run_uid"],)).fetchone()
        )
        assert run_after == run_before

    # Only an explicit opt-in call advances the new generation
    res = apply_v2_migrations(
        _db_path(),
        legacy_migrations=MIGRATIONS,
        migrations=extended_migrations,
        actor="explicit-opt-in-sim",
    )
    assert res["applied"] == ["v2_006_simulated_future_generation"]
    with db() as conn:
        assert "v2_future_generation" in _list_user_tables(conn)


# ---------------------------------------------------------------------------
# G2 — Concurrency, failure handling, checksum mismatch & rollback safety
# ---------------------------------------------------------------------------

def test_r1_concurrent_explicit_migrations_serialize_cleanly_and_preserve_v1(tmp_path):
    """Concurrent explicit apply_v2_migrations & rollback calls serialize cleanly and preserve v1."""
    from v2_records.schema import ensure_ledger_tables

    pre_counts = _seed_representative_v1_fixture()
    db_file = _db_path()

    # Pre-create ledger to maximize contention right at the per-migration check/apply boundary
    with db() as conn:
        ensure_ledger_tables(conn)

    barrier = threading.Barrier(4)

    def _run_opt_in(worker_idx: int) -> dict:
        barrier.wait()
        return apply_v2_migrations(
            db_file,
            legacy_migrations=MIGRATIONS,
            actor=f"concurrent-worker-{worker_idx}",
            run_backfill_sync=True,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_run_opt_in, range(4)))

    # Exactly one worker applies each migration; others cleanly observe already_applied
    all_applied_versions = [v for r in results for v in r["applied"]]
    assert sorted(all_applied_versions) == sorted(m.version for m in V2_MIGRATIONS)

    with db() as conn:
        integrity = verify_schema_integrity(conn)
        assert integrity["ok"] is True
        for t in V1_ACTIVE_TABLES:
            assert conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == pre_counts[t]
        assert conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0] == 3

    # Also verify concurrent rollback on a disposable copy serializes cleanly
    copy_path = str(tmp_path / "concurrent_rb_copy.db")
    shutil.copy2(db_file, copy_path)
    rb_barrier = threading.Barrier(4)

    def _run_rollback(worker_idx: int) -> dict:
        rb_barrier.wait()
        return rollback_v2_migrations(
            copy_path,
            actor=f"concurrent-rb-{worker_idx}",
            reason="concurrent_rollback_test",
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        rb_results = list(pool.map(_run_rollback, range(4)))

    all_rolled_back = [v for r in rb_results for v in r["rolled_back"]]
    assert sorted(all_rolled_back) == sorted(m.version for m in V2_MIGRATIONS)
    assert all(r["foreign_key_violations"] == [] for r in rb_results)

    rc = sqlite3.connect(copy_path)
    rc.row_factory = sqlite3.Row
    try:
        for t in V1_ACTIVE_TABLES:
            assert rc.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == pre_counts[t]
        assert not any(t.startswith("v2_") for t in _list_user_tables(rc))
        assert rc.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        rc.close()


def test_r1_failed_migration_and_rollback_leave_v1_fixture_intact(tmp_path):
    """Mid-migration failure rolls back atomically; full rollback on copy restores v1."""
    pre_counts = _seed_representative_v1_fixture()
    with db() as conn:
        pre_projects = [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ]

    # 1. Failing migration during explicit opt-in leaves v1 completely intact and zero partial v2 tables
    failing_suite = (
        V2_MIGRATIONS[0],
        VersionedMigration(
            version="v2_002_simulated_crash",
            description="Crash mid-DDL after partial create",
            up_sql=(
                "CREATE TABLE v2_partial_crash (id INTEGER PRIMARY KEY)",
                "INSERT INTO v2_partial_crash VALUES (1)",
                "THIS IS INVALID SQL TO FORCE ROLLBACK",
            ),
            down_sql=("DROP TABLE IF EXISTS v2_partial_crash",),
            reversible_plan="Drop v2_partial_crash",
        ),
    )
    with pytest.raises(MigrationError, match="rolled back"):
        apply_v2_migrations(
            _db_path(),
            legacy_migrations=MIGRATIONS,
            migrations=failing_suite,
            run_backfill_sync=False,
        )

    with db() as conn:
        tables = _list_user_tables(conn)
        assert "v2_partial_crash" not in tables
        for t in V1_ACTIVE_TABLES:
            assert conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == pre_counts[t]
        assert [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ] == pre_projects
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    # 2. Complete explicit opt-in, then demonstrate full rollback on a disposable copy
    init_db(include_v2=True)
    copy_path = str(tmp_path / "r1_rollback_copy.db")
    shutil.copy2(_db_path(), copy_path)

    rb = rollback_v2_migrations(copy_path, actor="r1-verifier", reason="g2_disposable_rollback")
    assert rb["rolled_back"] == [m.version for m in reversed(V2_MIGRATIONS)]
    assert rb["foreign_key_violations"] == []

    rc = sqlite3.connect(copy_path)
    rc.row_factory = sqlite3.Row
    try:
        tables_after = _list_user_tables(rc)
        assert set(V1_ACTIVE_TABLES).issubset(tables_after)
        assert not any(t.startswith("v2_") for t in tables_after)
        assert "project_slug_history" not in tables_after
        assert _list_triggers(rc) == set()
        for t in V1_ACTIVE_TABLES:
            assert rc.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == pre_counts[t]
        post_projects = [
            dict(r) for r in rc.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ]
        assert post_projects == pre_projects
        assert rc.execute("PRAGMA foreign_key_check").fetchall() == []
        assert rc.execute("PRAGMA integrity_check").fetchall()[0][0] == "ok"
        # After rollback, ordinary startup on the rolled-back copy does NOT re-activate v2!
    finally:
        rc.close()

    # Point RIALU_DB at the rolled-back copy and run ordinary startup -> must NOT re-add v2!
    orig_db = _db_path()
    os.environ["RIALU_DB"] = copy_path
    try:
        init_db()
        with db() as conn:
            tables_post_restart = _list_user_tables(conn)
            assert not any(t.startswith("v2_") for t in tables_post_restart)
            assert "project_slug_history" not in tables_post_restart
    finally:
        os.environ["RIALU_DB"] = orig_db


def test_r1_checksum_mismatch_blocks_opt_in_and_does_not_affect_ordinary_startup():
    """Tampered checksum blocks explicit opt-in with MigrationChecksumError, while ordinary startup stays v1-only."""
    _seed_representative_v1_fixture()
    init_db(include_v2=True)

    with db() as conn:
        conn.execute(
            "UPDATE schema_migrations SET checksum = 'sha256:tampered-r1' WHERE version = ?",
            (V2_MIGRATIONS[0].version,),
        )

    # Ordinary startup does not invoke v2 runner at all
    init_db()

    # Explicit opt-in detects checksum tamper and fails closed
    with pytest.raises(MigrationChecksumError):
        init_db(include_v2=True)
