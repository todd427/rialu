"""
tests/test_db.py — Unit tests for db.py: init, migrations, context manager.
"""

import sqlite3
import pytest

from db import init_db, db, row_to_dict


def test_init_db_creates_tables():
    init_db()
    with db() as conn:
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    expected = {
        "projects", "milestones", "sessions", "worklog",
        "budget", "api_registry", "api_project_map", "api_usage",
        "deployments_cache", "deploy_history",
        "machine_heartbeats", "agent_actions",
    }
    assert expected.issubset(tables)


def test_init_db_idempotent():
    init_db()
    init_db()


def test_context_manager_commits():
    init_db()
    with db() as conn:
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?,?,?)",
            ("Test Project", "test-project", "research"),
        )
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE slug = 'test-project'"
        ).fetchone()
    assert row is not None
    assert row["name"] == "Test Project"


def test_context_manager_rollback_on_error():
    init_db()
    with db() as conn:
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?,?,?)",
            ("First", "unique-slug", "research"),
        )
    with pytest.raises(sqlite3.IntegrityError):
        with db() as conn:
            conn.execute(
                "INSERT INTO projects (name, slug, status) VALUES (?,?,?)",
                ("Dup", "unique-slug-2", "research"),
            )
            conn.execute(
                "INSERT INTO projects (name, slug, status) VALUES (?,?,?)",
                ("Dup2", "unique-slug-2", "research"),  # duplicate — should fail
            )
    # The second INSERT should have been rolled back — unique-slug-2 should not exist
    with db() as conn:
        count = conn.execute(
            "SELECT COUNT(*) as c FROM projects WHERE slug = 'unique-slug-2'"
        ).fetchone()["c"]
    assert count == 0


def test_row_to_dict():
    init_db()
    with db() as conn:
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?,?,?)",
            ("Dict Test", "dict-test", "research"),
        )
        row = conn.execute(
            "SELECT * FROM projects WHERE slug = 'dict-test'"
        ).fetchone()
    d = row_to_dict(row)
    assert isinstance(d, dict)
    assert "name" in d
    assert row_to_dict(None) == {}


def test_wal_mode():
    init_db()
    with db() as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode == "wal"


def test_foreign_keys_enabled():
    init_db()
    with db() as conn:
        fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    assert fk == 1


def test_versioned_schema_migrations_recorded():
    from v2_records.migrations import get_applied_migrations, verify_schema_integrity
    from v2_records.schema import V1_BASELINE_VERSION, V2_MIGRATIONS

    init_db(include_v2=True)
    with db() as conn:
        applied = get_applied_migrations(conn)
        versions = [r["version"] for r in applied]
        assert V1_BASELINE_VERSION in versions
        for mig in V2_MIGRATIONS:
            assert mig.version in versions
        integrity = verify_schema_integrity(conn)
        assert integrity["ok"] is True
        assert integrity["foreign_key_violations"] == []
        assert integrity["missing_v1_tables"] == []


def test_init_db_double_pass_preserves_legacy_and_v2_counts():
    from db import init_v1_db

    init_v1_db()
    with db() as conn:
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?, ?, ?)",
            ("Dréacht", "dréacht", "legacy-custom-state"),
        )

    init_db(include_v2=True)
    with db() as conn:
        tables = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        counts_pass1 = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables
        }

    init_db(include_v2=True)
    with db() as conn:
        counts_pass2 = {
            t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables
        }
        legacy_row = conn.execute(
            "SELECT slug, status FROM projects WHERE name = 'Dréacht'"
        ).fetchone()

    assert counts_pass1 == counts_pass2
    assert legacy_row["slug"] == "dréacht"
    assert legacy_row["status"] == "legacy-custom-state"


def test_v2_rollback_on_disposable_copy(tmp_path):
    import shutil
    from db import _db_path, init_v1_db
    from v2_records.migrations import get_migration_log, rollback_v2_migrations

    init_v1_db()
    with db() as conn:
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?, ?, ?)",
            ("Alpha", "alpha", "development"),
        )
    init_db(include_v2=True)

    copy_path = str(tmp_path / "rollback_copy.db")
    shutil.copy2(_db_path(), copy_path)

    res = rollback_v2_migrations(copy_path, actor="test-sim", reason="unit_test_rollback")
    assert len(res["rolled_back"]) == 5
    assert res["foreign_key_violations"] == []

    conn = sqlite3.connect(copy_path)
    conn.row_factory = sqlite3.Row
    try:
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "projects" in tables
        assert "v2_projects" not in tables
        assert "project_slug_history" not in tables
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 1
        rollback_logs = [
            e for e in get_migration_log(conn) if e["action"] == "rollback"
        ]
        assert len(rollback_logs) == 5
    finally:
        conn.close()
