"""RIALU-001-R4 — Targeted regression tests for reverse legacy_project_id identity validation.

Covers the canonical reconciliation contract added on top of Tulip's pinned
RIALU-001-R3 base (`6d4443a10ac23bea4103f6f58aacdc3feca70d7a`):
- Reverse `legacy_project_id` lookup by `entity_id = project_uid` in addition to
  forward lookup by `alias_value = str(legacy_id)`.
- Atomic fail-closed rejection (zero partial writes, including multi-project
  batches and caught errors inside an outer transaction) on:
  1. Extra/conflicting `legacy_project_id` alias attached to an already-tracked
     `project_uid` (open, closed, malformed timestamp, empty value, missing
     expected value while conflicting value exists, nullable `created_at`).
  2. Orphaned different-value `legacy_project_id` alias attached to a
     deterministic `project_uid` without a `v2_projects` row (open, closed,
     malformed timestamp, empty value).
- Positive acceptance of legitimate first import, exact existing alias repeat,
  custom prelinked `create_project(..., legacy_project_id=...)` (including later
  or default `created_at_utc` and nullable `projects.created_at`), and owner-
  adopted net-new project alias count semantics (`0` on repeat) alongside
  retained non-project row-processed semantics.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

import db as db_mod
from slugs import record_project_slug_rename
from v2_records import (
    create_project,
    deterministic_legacy_uid,
    sync_legacy_backfill,
)
from v2_records.ids import AliasHistoryCorruptionError, resolve_alias
from v2_records.migrations import apply_v2_migrations, rollback_v2_migrations
from v2_records.schema import V1_ACTIVE_TABLES, V2_MIGRATIONS, v1_baseline_checksum


PINNED_MIGRATION_CHECKSUMS = {
    "v1_baseline_029": "sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810",
    "v2_001_slug_history_and_aliases": "sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425",
    "v2_002_unified_portfolio_and_execution": "sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3",
    "v2_003_events_corrections_outbox": "sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9",
    "v2_004_dec001_decision_seam": "sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636",
    "v2_005_legacy_v1_backfill": "sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6",
}


def _snapshot(conn: sqlite3.Connection) -> dict:
    return {
        "projects": [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, slug, status, created_at, updated_at, narrative_written_at "
                "FROM projects ORDER BY id"
            ).fetchall()
        ],
        "project_slug_history": [
            dict(r)
            for r in conn.execute(
                "SELECT project_id, slug, from_ts, to_ts "
                "FROM project_slug_history ORDER BY project_id, from_ts, slug"
            ).fetchall()
        ],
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
    }


def _user_tables(conn: sqlite3.Connection) -> set[str]:
    return {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }


@pytest.mark.parametrize(
    "variant",
    [
        "open_extra_id_on_tracked_uid",
        "closed_extra_id_on_tracked_uid",
        "malformed_ts_extra_id_on_tracked_uid",
        "empty_value_extra_id_on_tracked_uid",
        "missing_expected_id_with_conflicting_id_on_tracked_uid",
        "nullable_created_at_with_extra_id_on_tracked_uid",
    ],
)
def test_r4_reverse_conflicting_legacy_project_id_on_tracked_uid_fails_closed(
    variant: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any extra or conflicting legacy_project_id alias on an already-tracked project_uid fails closed atomically."""
    db_path = tmp_path / f"r4_tracked_{variant}.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    if variant == "nullable_created_at_with_extra_id_on_tracked_uid":
        conn = sqlite3.connect(str(db_path), isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute(
                """
                CREATE TABLE projects (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    slug TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL DEFAULT 'development',
                    notes TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    narrative_written_at TEXT
                )
                """
            )
            conn.execute(
                "INSERT INTO projects (id, name, slug, status, created_at, updated_at) "
                "VALUES (10, 'Tracked Null CreatedAt', 'tracked-v1', 'development', NULL, NULL)"
            )
            for mig in V2_MIGRATIONS[:2]:
                for stmt in mig.up_sql:
                    conn.execute(stmt)
            sync_legacy_backfill(conn)
            uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="10")
            assert uid is not None
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', '2026-01-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )
            snap_before = _snapshot(conn)
            with pytest.raises(AliasHistoryCorruptionError):
                sync_legacy_backfill(conn)
            assert _snapshot(conn) == snap_before
        finally:
            conn.close()
        return

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (10, 'Tracked Project', 'tracked-v1', 'development',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="10")
        assert uid is not None
        record_project_slug_rename(conn, 10, "tracked-v2", changed_at="2026-03-01T00:00:00.000Z")

        if variant == "open_extra_id_on_tracked_uid":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', '2026-01-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )
        elif variant == "closed_extra_id_on_tracked_uid":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', '2026-01-01T00:00:00.000Z', '2026-02-01T00:00:00.000Z')
                """,
                (uid,),
            )
        elif variant == "malformed_ts_extra_id_on_tracked_uid":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', 'not-a-timestamp', NULL)
                """,
                (uid,),
            )
        elif variant == "empty_value_extra_id_on_tracked_uid":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '', '2026-01-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )
        elif variant == "missing_expected_id_with_conflicting_id_on_tracked_uid":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_project_id'",
                (uid,),
            )
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', '2026-01-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )

        snap_before = _snapshot(conn)
        with pytest.raises(AliasHistoryCorruptionError):
            sync_legacy_backfill(conn)
        assert _snapshot(conn) == snap_before


@pytest.mark.parametrize(
    "variant",
    [
        "open_orphan_different_value",
        "closed_orphan_different_value",
        "malformed_ts_orphan_different_value",
        "empty_value_orphan",
    ],
)
def test_r4_reverse_orphaned_legacy_project_id_on_deterministic_uid_fails_closed(
    variant: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any orphaned legacy_project_id alias on deterministic project_uid without v2_projects fails closed atomically."""
    db_path = tmp_path / f"r4_orphan_{variant}.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=True)
    det_uid = deterministic_legacy_uid("project", "projects", 20)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (20, 'Orphan Target', 'orphan-slug', 'development',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        if variant == "open_orphan_different_value":
            row = ("project", det_uid, "legacy_project_id", "999", "2026-01-01T00:00:00.000Z", None)
        elif variant == "closed_orphan_different_value":
            row = (
                "project",
                det_uid,
                "legacy_project_id",
                "999",
                "2026-01-01T00:00:00.000Z",
                "2026-02-01T00:00:00.000Z",
            )
        elif variant == "malformed_ts_orphan_different_value":
            row = ("project", det_uid, "legacy_project_id", "999", "corrupt-ts", None)
        elif variant == "empty_value_orphan":
            row = ("project", det_uid, "legacy_project_id", "", "2026-01-01T00:00:00.000Z", None)
        else:
            raise AssertionError(variant)

        conn.execute(
            """
            INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            row,
        )

        snap_before = _snapshot(conn)
        with pytest.raises(AliasHistoryCorruptionError):
            sync_legacy_backfill(conn)
        # No leaked v2_projects, project_slug_history, or alias inserts
        assert _snapshot(conn) == snap_before


def test_r4_reverse_corruption_atomic_batch_and_nested_outer_transaction_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mid-batch reverse legacy_project_id corruption rolls back earlier new projects and preserves outer transaction."""
    db_path = tmp_path / "r4_nested_atomic.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=True)
    det_uid_2 = deterministic_legacy_uid("project", "projects", 2)
    with db_mod.db() as conn:
        # Project 1 is a completely valid brand-new legacy project; project 2 has an orphaned reverse alias.
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES
                (1, 'Valid First', 'valid-first', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                (2, 'Corrupt Second', 'corrupt-second', 'development', '2026-01-02 00:00:00', '2026-01-02 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES ('project', ?, 'legacy_project_id', '777', '2026-01-02T00:00:00.000Z', NULL)
            """,
            (det_uid_2,),
        )
        snap_before = _snapshot(conn)
        with pytest.raises(AliasHistoryCorruptionError):
            sync_legacy_backfill(conn)
        assert _snapshot(conn) == snap_before

    # Caught inside an existing outer transaction: outer work survives, inner backfill savepoint rolls back cleanly.
    conn_raw = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
    conn_raw.row_factory = sqlite3.Row
    try:
        conn_raw.execute("BEGIN IMMEDIATE")
        conn_raw.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (3, 'Outer Caller Project', 'outer-caller', 'development', '2026-01-03 00:00:00', '2026-01-03 00:00:00')
            """
        )
        with pytest.raises(AliasHistoryCorruptionError):
            sync_legacy_backfill(conn_raw)
        conn_raw.execute("COMMIT")
    finally:
        conn_raw.close()

    with db_mod.db() as conn:
        assert conn.execute("SELECT slug FROM projects WHERE id = 3").fetchone()[0] == "outer-caller"
        assert conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM v2_entity_aliases").fetchone()[0] == 1


def test_r4_prelinked_identity_net_new_vs_non_project_counts_and_pinned_compatibility(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legitimate first import, prelinked create_project, repeat net-new=0 vs non-project counts, 23/51 tables, 6 checksums."""
    db_path = tmp_path / "r4_positive_controls.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    # Default v1-only startup: exactly 23 v1 tables
    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        assert _user_tables(conn) == set(V1_ACTIVE_TABLES)
        assert len(_user_tables(conn)) == 23

    # Explicit opt-in: exactly 51 tables and 6 pinned checksums
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert len(_user_tables(conn)) == 51
        assert v1_baseline_checksum(db_mod.MIGRATIONS) == PINNED_MIGRATION_CHECKSUMS["v1_baseline_029"]
        for mig in V2_MIGRATIONS:
            assert mig.checksum == PINNED_MIGRATION_CHECKSUMS[mig.version]
        stored = {
            r["version"]: r["checksum"]
            for r in conn.execute("SELECT version, checksum FROM schema_migrations").fetchall()
        }
        assert stored == PINNED_MIGRATION_CHECKSUMS

        # 1. Legitimate first import -> 2 project aliases registered
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (1, 'First Import', 'first-v1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        c1 = sync_legacy_backfill(conn)
        assert c1 == {
            "slug_history_inserted": 1,
            "v2_projects_inserted": 1,
            "aliases_registered": 2,
            "deploy_links_inserted": 0,
        }

        # 2. Custom prelinked create_project with later created_at_utc -> accepted, only legacy_slug newly registered
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (2, 'Prelinked Project', 'prelinked-v1', 'development', '2026-01-05 00:00:00', '2026-01-05 00:00:00')
            """
        )
        prelinked = create_project(
            conn,
            name="Prelinked Project",
            lifecycle_state="development",
            legacy_project_id=2,
            created_at_utc="2026-02-10T12:00:00.000Z",
        )
        c2 = sync_legacy_backfill(conn)
        assert c2 == {
            "slug_history_inserted": 1,
            "v2_projects_inserted": 0,
            "aliases_registered": 1,
            "deploy_links_inserted": 0,
        }
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2") == prelinked["project_uid"]
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="prelinked-v1") == prelinked["project_uid"]

        # 3. Post-rename repeat with zero non-project legacy rows -> net-new project aliases == 0
        record_project_slug_rename(conn, 1, "first-v2", changed_at="2026-03-01T00:00:00.000Z")
        record_project_slug_rename(conn, 2, "prelinked-v2", changed_at="2026-03-02T00:00:00.000Z")
        c3 = sync_legacy_backfill(conn)
        assert c3 == {
            "slug_history_inserted": 0,
            "v2_projects_inserted": 0,
            "aliases_registered": 0,
            "deploy_links_inserted": 0,
        }

        # 4. Non-project legacy rows retain row-processed semantics while project aliases stay 0 on repeat
        conn.execute(
            """
            INSERT INTO decisions (id, project_id, trigger_type, payload, created_at)
            VALUES ('dec-r4-1', 1, 'review', '{}', '2026-03-05 00:00:00')
            """
        )
        c4 = sync_legacy_backfill(conn)
        c5 = sync_legacy_backfill(conn)
        assert c4["aliases_registered"] == 1
        assert c5["aliases_registered"] == 1
        assert c5["slug_history_inserted"] == 0
        assert c5["v2_projects_inserted"] == 0

    # 5. Clean rollback & re-apply control
    res_mig = apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True)
    assert res_mig["applied"] == []
    assert res_mig["backfill"]["aliases_registered"] == 1  # 0 project + 1 non-project decision

    rb = rollback_v2_migrations(str(db_path))
    assert len(rb["rolled_back"]) == 5
    with db_mod.db() as conn:
        assert "v2_projects" not in _user_tables(conn)
        assert conn.execute("SELECT slug FROM projects WHERE id = 1").fetchone()[0] == "first-v2"
        assert conn.execute("SELECT slug FROM projects WHERE id = 2").fetchone()[0] == "prelinked-v2"
