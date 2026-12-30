"""
tests/v2/test_rialu_001_g2_migrations_and_slugs.py — G2 acceptance tests.

Verifies:
- Empty store initialisation + integrity & FK checks
- Representative v1 fixture spanning all 23 active v1 tables, non-ASCII slugs,
  unknown legacy status values, pending decisions, Suim spend rollups, and
  deploy_history rows
- Two-pass upgrade idempotency (equal counts across pass 1 and pass 2)
- Zero mutation to legacy v1 schema, numeric IDs, rows, slugs, or queries
- Rollback on a copied fixture restoring pre-upgrade v1 counts with explicit
  rollback provenance in schema_migration_log
- Failed/interrupted migration atomic rollback (zero partial tables)
- Checksum tamper detection (MigrationChecksumError)
- Unified slugs.py helper: slugify, validate_slug, dated project_for_slug,
  collision refusal, two-step slug reuse (Geall pattern), temporal ambiguity
  detection, and no silent reassignment
"""

from __future__ import annotations

import shutil
import sqlite3
import pytest

from db import _db_path, db, init_db, init_v1_db
from slugs import (
    SLUG_MAX,
    SlugAmbiguityError,
    SlugCollisionError,
    SlugError,
    derive_collision_safe_slug,
    project_for_slug,
    record_project_slug_rename,
    slugify,
    validate_slug,
)
from v2_records.ids import resolve_alias
from v2_records.migrations import (
    MigrationChecksumError,
    MigrationError,
    apply_v2_migrations,
    get_applied_migrations,
    get_migration_log,
    rollback_v2_migrations,
    verify_schema_integrity,
)
from v2_records.schema import V1_ACTIVE_TABLES, V2_MIGRATIONS, VersionedMigration


def _seed_representative_v1_fixture() -> dict[str, int]:
    """Populate a representative pre-upgrade v1 SQLite fixture across all 23 tables."""
    init_v1_db()
    with db() as conn:
        # 1. projects (including non-ASCII slug, unknown legacy status, and Geall pair)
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
        # 2. milestones & 14. milestone_review_log
        conn.execute(
            "INSERT INTO milestones (id, project_id, title, done) VALUES (10, 49, 'Ship schema', 0)"
        )
        conn.execute(
            "INSERT INTO milestone_review_log (milestone_id, project_name, milestone_title, action, evidence) "
            "VALUES (10, 'Geall (watchdog)', 'Ship schema', 'checked', 'synthetic commit')"
        )
        # 3. sessions & 4. worklog
        conn.execute(
            "INSERT INTO sessions (id, project_id, session_type, notes, duration_minutes) "
            "VALUES (20, 49, 'code', 'session note', 45)"
        )
        conn.execute(
            "INSERT INTO worklog (id, project_id, date, minutes, session_type, notes, lines_added, lines_removed) "
            "VALUES (30, 49, '2026-12-01', 60, 'code', '[auto-git] synthetic', 120, 15)"
        )
        # 5-8. budget, api_registry, api_project_map, api_usage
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
        # 9-10. deployments_cache & deploy_history
        conn.execute(
            "INSERT INTO deployments_cache (platform, service_name, status) VALUES ('fly.io', 'geall', 'running')"
        )
        conn.execute(
            "INSERT INTO deploy_history (id, service_name, platform, result, commit_hash, deployed_at) "
            "VALUES (77, 'geall', 'fly.io', 'success', 'abc1234', '2026-11-15 12:00:00')"
        )
        # 11-13. machine_heartbeats, agent_actions, terminal_sessions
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
        # 15. anthropic_usage
        conn.execute(
            "INSERT INTO anthropic_usage (usage_date, model, api_key_name, input_tokens, output_tokens, cost_usd) "
            "VALUES ('2026-12-20', 'claude-sonnet', 'key-a', 5000, 1200, 0.42)"
        )
        # 16-18. agents, decisions, agent_events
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
        # 19-23. github_repos, divergence_log, project_spend, briefs, lifecycle_runs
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


def test_g2_empty_store_init_and_integrity():
    init_db(include_v2=True)
    with db() as conn:
        integrity = verify_schema_integrity(conn)
        assert integrity["ok"] is True
        assert integrity["foreign_key_violations"] == []
        assert integrity["missing_v1_tables"] == []
        assert integrity["checksum_mismatches"] == []
        applied = get_applied_migrations(conn)
        assert len(applied) == 1 + len(V2_MIGRATIONS)


def test_g2_upgrade_v1_fixture_twice_and_rollback_on_copy(tmp_path):
    pre_counts = _seed_representative_v1_fixture()
    assert all(c >= 1 for c in pre_counts.values()), "Fixture must populate all 23 v1 tables"

    # Snapshot pre-upgrade legacy projects rows
    with db() as conn:
        pre_projects = [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ]
        pre_table_schemas = {
            t: conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()["sql"]
            for t in V1_ACTIVE_TABLES
        }

    # Upgrade pass #1
    init_db(include_v2=True)
    with db() as conn:
        all_tables = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        counts_pass1 = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in all_tables
        }
        integrity_1 = verify_schema_integrity(conn)
        assert integrity_1["ok"] is True

    # Upgrade pass #2
    init_db(include_v2=True)
    with db() as conn:
        counts_pass2 = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in all_tables
        }
        integrity_2 = verify_schema_integrity(conn)
        assert integrity_2["ok"] is True

        # Verify equal counts across pass 1 and pass 2
        assert counts_pass1 == counts_pass2

        # Verify every v1 table schema and row count is 100% unchanged
        for t in V1_ACTIVE_TABLES:
            assert counts_pass2[t] == pre_counts[t]
            post_sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)
            ).fetchone()["sql"]
            assert post_sql == pre_table_schemas[t]

        # Verify legacy numeric IDs, non-ASCII slugs, and unknown legacy status untouched
        post_projects = [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ]
        assert post_projects == pre_projects

        # Verify stable v2 aliases and unknown preservation on project 201
        uid_49 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=49)
        uid_201 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=201)
        assert uid_49 and uid_49.startswith("prj_")
        assert uid_201 and uid_201.startswith("prj_")
        v2_201 = conn.execute("SELECT * FROM v2_projects WHERE project_uid = ?", (uid_201,)).fetchone()
        assert v2_201["lifecycle_state"] == "unknown"
        assert v2_201["legacy_raw_status"] == "experimental-weird-legacy"

        # Verify deploy_history row 77 stably linked via v2_deploy_links without mutating deploy_history
        link = conn.execute(
            "SELECT * FROM v2_deploy_links WHERE legacy_deploy_history_id = 77"
        ).fetchone()
        assert link is not None
        assert link["project_uid"] == uid_49

        # Verify legacy decision alias linked without seeding DEC-001 production rows
        dec_uid = resolve_alias(conn, entity_type="decision", alias_kind="legacy_decision_id", alias_value="leg-dec-1")
        assert dec_uid and dec_uid.startswith("dec_")
        assert conn.execute("SELECT COUNT(*) FROM v2_decisions").fetchone()[0] == 0

    # Demonstrate rollback on a copy of the upgraded fixture
    rollback_copy = str(tmp_path / "fixture_rollback_copy.db")
    shutil.copy2(_db_path(), rollback_copy)
    rb = rollback_v2_migrations(rollback_copy, actor="tester", reason="g2_rollback_verification")
    assert rb["rolled_back"] == [m.version for m in reversed(V2_MIGRATIONS)]
    assert rb["foreign_key_violations"] == []

    rc = sqlite3.connect(rollback_copy)
    rc.row_factory = sqlite3.Row
    try:
        for t in V1_ACTIVE_TABLES:
            assert rc.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == pre_counts[t]
        tables_after = {
            r["name"]
            for r in rc.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert "v2_projects" not in tables_after
        assert "v2_decisions" not in tables_after
        assert "project_slug_history" not in tables_after
        assert rc.execute("PRAGMA foreign_key_check").fetchall() == []
        rb_log = [e for e in get_migration_log(rc) if e["action"] == "rollback"]
        assert len(rb_log) == len(V2_MIGRATIONS)
        assert all(e["checksum"].startswith("sha256:") for e in rb_log)
    finally:
        rc.close()


def test_g2_failed_interrupted_migration_rolls_back_atomically():
    init_db(include_v2=True)
    bad_mig = VersionedMigration(
        version="v2_999_simulated_failure",
        description="Simulates a mid-migration interruption after creating a table",
        up_sql=(
            "CREATE TABLE v2_partial_should_not_exist (id INTEGER PRIMARY KEY)",
            "INSERT INTO v2_partial_should_not_exist VALUES (1)",
            "INVALID SQL STATEMENT TO TRIGGER ATOMIC ROLLBACK",
        ),
        down_sql=("DROP TABLE IF EXISTS v2_partial_should_not_exist",),
        reversible_plan="Drop v2_partial_should_not_exist",
    )
    with pytest.raises(MigrationError, match="rolled back"):
        apply_v2_migrations(_db_path(), migrations=(bad_mig,), run_backfill_sync=False)

    with db() as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='v2_partial_should_not_exist'"
        ).fetchone()
        assert exists is None
        recorded = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = 'v2_999_simulated_failure'"
        ).fetchone()
        assert recorded is None
        assert verify_schema_integrity(conn)["ok"] is True


def test_g2_checksum_mismatch_detected():
    init_db(include_v2=True)
    with db() as conn:
        conn.execute(
            "UPDATE schema_migrations SET checksum = 'sha256:tampered' WHERE version = ?",
            (V2_MIGRATIONS[0].version,),
        )
    with pytest.raises(MigrationChecksumError):
        apply_v2_migrations(_db_path(), run_backfill_sync=False)

    with db() as conn:
        failures = [e for e in get_migration_log(conn) if e["action"] == "verify_failed"]
        assert len(failures) >= 1


def test_g2_partial_rollback_and_invalid_target_rejected(tmp_path):
    init_db(include_v2=True)
    with pytest.raises(MigrationError, match="Unknown rollback target_version"):
        rollback_v2_migrations(_db_path(), target_version="v2_nonexistent")

    copy_path = str(tmp_path / "partial_rb.db")
    shutil.copy2(_db_path(), copy_path)
    res = rollback_v2_migrations(
        copy_path,
        target_version="v2_002_unified_portfolio_and_execution",
        actor="tester",
        reason="partial_drill",
    )
    assert res["rolled_back"] == [
        "v2_005_legacy_v1_backfill",
        "v2_004_dec001_decision_seam",
        "v2_003_events_corrections_outbox",
    ]
    assert res["foreign_key_violations"] == []

    # Re-applying migrations cleanly restores rolled-back versions
    reapplied = apply_v2_migrations(copy_path, run_backfill_sync=True)
    assert reapplied["applied"] == [
        "v2_003_events_corrections_outbox",
        "v2_004_dec001_decision_seam",
        "v2_005_legacy_v1_backfill",
    ]


def test_g2_slugify_and_validate_slug():
    assert slugify("Dréacht") == "dreacht"
    assert slugify("Cło") == "clo"
    assert slugify("Geall (watchdog)") == "geall-watchdog"
    assert slugify("explore_ireland") == "explore-ireland"
    assert slugify("日本語") == ""
    assert slugify("a" * 80) == "a" * SLUG_MAX

    assert validate_slug("a") is None
    assert validate_slug("geall-49") is None
    assert validate_slug("a" * 64) is None

    for bad in ("", "Geall", "dréacht", "-leading", "trailing-", "double--hyphen", "under_score", "a" * 65):
        assert validate_slug(bad) is not None


def test_g2_slug_collision_reuse_ambiguity_and_no_silent_reassignment():
    _seed_representative_v1_fixture()
    init_db(include_v2=True)

    with db() as conn:
        # 1. Explicit collision is refused naming the current holder (no silent reassignment)
        with pytest.raises(SlugCollisionError, match="project 49"):
            derive_collision_safe_slug(conn, "Anything", own_project_id=999, explicit_slug="geall")

        # 2. Derived collision uses OWN id, never holder's id, and leaves project 49 untouched
        derived, holder = derive_collision_safe_slug(conn, "Geall", own_project_id=305)
        assert derived == "geall-305"
        assert holder == 49
        assert conn.execute("SELECT slug FROM projects WHERE id = 49").fetchone()["slug"] == "geall"

        # 3. Attempting B->geall BEFORE A releases it fails cleanly
        with pytest.raises(SlugCollisionError, match="project 49"):
            record_project_slug_rename(conn, 130, "geall", changed_at="2026-11-10T12:00:00Z")

        # 4. Invalid slug is refused, never silently slugified
        with pytest.raises(SlugError):
            record_project_slug_rename(conn, 49, "Geall Watchdog")

        # 5. Same-value rename is a no-op writing zero history rows
        before_hist = conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0]
        noop = record_project_slug_rename(conn, 49, "geall")
        assert noop["changed"] is False
        assert conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0] == before_hist

        # 6. Two-step Geall rename preserves narrative_written_at and resolves historically
        pre_narr = conn.execute("SELECT narrative_written_at FROM projects WHERE id = 49").fetchone()[0]
        r1 = record_project_slug_rename(conn, 49, "geall-watchdog", changed_at="2026-11-10 12:00:00")
        assert r1["changed"] is True
        assert conn.execute("SELECT narrative_written_at FROM projects WHERE id = 49").fetchone()[0] == pre_narr

        r2 = record_project_slug_rename(conn, 130, "geall", changed_at="2026-11-10 12:05:00")
        assert r2["changed"] is True

        # Temporal resolution: before rename -> 49, gap -> None, after second rename -> 130, current -> 130
        assert project_for_slug(conn, "geall", at="2026-10-10T00:00:00Z") == 49
        assert project_for_slug(conn, "geall", at="2026-11-10T12:02:00Z") is None
        assert project_for_slug(conn, "geall", at="2026-11-10T12:05:00Z") == 130
        assert project_for_slug(conn, "geall") == 130
        assert project_for_slug(conn, "geall-watchdog") == 49

        # 7. Overlapping history intervals raise SlugAmbiguityError (never silently picks one)
        conn.execute(
            "INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts) VALUES (201, 'geall', '2026-11-10 12:04:00', NULL)"
        )
        with pytest.raises(SlugAmbiguityError):
            project_for_slug(conn, "geall")
        with pytest.raises(SlugAmbiguityError):
            project_for_slug(conn, "geall", at="2026-11-10T12:06:00Z")
