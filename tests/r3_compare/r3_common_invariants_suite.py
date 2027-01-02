"""Independent neutral common-invariant tests for RIALU-001-R3 comparison (G2).

Executed byte-for-byte identically against Candidate I (Iris, a2cd639d) and
Candidate T (Tulip, 6d4443a1) via public seams only (`db`, `slugs`,
`v2_records`, `v2_records.ids`, `v2_records.migrations`, `v2_records.schema`).

Design rules:
- Fresh disposable SQLite database per test (`tmp_path`, `RIALU_TEST=1`, `TZ=UTC`).
- Zero imports of implementation-private helpers.
- Count-semantics-neutral: does not assert Iris-vs-Tulip `aliases_registered`
  conventions on project IDs (those are evaluated separately in differential
  comparison), focusing strictly on shared correctness, history integrity,
  transactional atomicity, concurrency, and rollback invariants.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import threading
import time

import pytest

import db as db_mod
from slugs import (
    SlugAmbiguityError,
    SlugCollisionError,
    SlugHistoryCorruptionError,
    project_for_slug,
    record_project_slug_rename,
)
from v2_records import (
    V2_MIGRATIONS,
    create_decision_register,
    create_project,
    deterministic_legacy_uid,
    rollback_v2_migrations,
    sync_legacy_backfill,
    v1_baseline_checksum,
    verify_schema_integrity,
)
from v2_records.ids import (
    AliasAmbiguityError,
    AliasConflictError,
    AliasError,
    AliasHistoryCorruptionError,
    resolve_alias,
    resolve_alias_detail,
)
from v2_records.migrations import apply_v2_migrations

PINNED_CHECKSUMS: dict[str, str] = {
    "v1_baseline_029": "sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810",
    "v2_001_slug_history_and_aliases": "sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425",
    "v2_002_unified_portfolio_and_execution": "sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3",
    "v2_003_events_corrections_outbox": "sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9",
    "v2_004_dec001_decision_seam": "sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636",
    "v2_005_legacy_v1_backfill": "sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6",
}

FAIL_CLOSED_ERRORS = (
    AliasError,
    AliasConflictError,
    AliasAmbiguityError,
    AliasHistoryCorruptionError,
    SlugCollisionError,
    SlugAmbiguityError,
    SlugHistoryCorruptionError,
    ValueError,
)


def _user_tables(conn: sqlite3.Connection) -> set[str]:
    return {
        str(r[0])
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }


def _assert_six_checksums(conn: sqlite3.Connection) -> None:
    assert v1_baseline_checksum(db_mod.MIGRATIONS) == PINNED_CHECKSUMS["v1_baseline_029"]
    for mig in V2_MIGRATIONS:
        assert mig.checksum == PINNED_CHECKSUMS[mig.version]
    integrity = verify_schema_integrity(conn)
    assert integrity["ok"] is True
    assert integrity["checksum_mismatches"] == []


def _snapshot_core_tables(conn: sqlite3.Connection) -> dict[str, list[dict]]:
    return {
        "projects": [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, slug, status, notes, created_at, updated_at, narrative_written_at "
                "FROM projects ORDER BY id ASC"
            ).fetchall()
        ],
        "project_slug_history": [
            dict(r)
            for r in conn.execute(
                "SELECT project_id, slug, from_ts, to_ts FROM project_slug_history "
                "ORDER BY project_id ASC, from_ts ASC, slug ASC"
            ).fetchall()
        ],
        "v2_projects": [
            dict(r)
            for r in conn.execute(
                "SELECT project_uid, legacy_project_id, name, lifecycle_state, legacy_raw_status, "
                "owner_prose, version, created_at_utc, updated_at_utc "
                "FROM v2_projects ORDER BY project_uid ASC"
            ).fetchall()
        ],
        "v2_entity_aliases": [
            dict(r)
            for r in conn.execute(
                "SELECT entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc "
                "FROM v2_entity_aliases "
                "ORDER BY entity_type ASC, alias_kind ASC, alias_value ASC, valid_from_utc ASC, entity_id ASC"
            ).fetchall()
        ],
        "v2_deploy_links": [
            dict(r)
            for r in conn.execute(
                "SELECT deploy_link_uid, project_uid, platform, service_name, "
                "legacy_deploy_history_id, linked_at_utc "
                "FROM v2_deploy_links ORDER BY deploy_link_uid ASC"
            ).fetchall()
        ],
    }


def test_nc_01_never_renamed_initial_import_tables_and_checksums(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Default 23 v1 tables, opt-in 51 tables, 6 checksums, idempotent never-renamed import."""
    db_path = tmp_path / "nc_01.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        assert len(_user_tables(conn)) == 23
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, notes, created_at, updated_at, narrative_written_at)
            VALUES (1, 'Never Renamed', 'never-renamed', 'custom-raw-state', 'v1 prose',
                    '2026-01-01 00:00:00', '2026-01-02 00:00:00', '2026-01-03 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert len(_user_tables(conn)) == 51
        _assert_six_checksums(conn)
        snap_first = _snapshot_core_tables(conn)
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        assert uid == deterministic_legacy_uid("project", "projects", 1)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="never-renamed") == uid
        assert project_for_slug(conn, "never-renamed") == 1

        res = sync_legacy_backfill(conn)
        assert res["slug_history_inserted"] == 0
        assert res["v2_projects_inserted"] == 0
        assert res["deploy_links_inserted"] == 0
        assert _snapshot_core_tables(conn) == snap_first

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert _snapshot_core_tables(conn) == snap_first


def test_nc_02_multiple_renames_exact_half_open_boundaries_and_repeat_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Multi-step rename chain retains exact half-open [from, to) microsecond boundaries on repeat sync."""
    db_path = tmp_path / "nc_02.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (1, 'Chain Project', 'slug-0', 'development',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    t1 = "2026-02-01T12:00:00.000500Z"
    t2 = "2026-03-01T12:00:00.000500Z"
    t3 = "2026-04-01T12:00:00.000500Z"

    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        assert uid is not None
        record_project_slug_rename(conn, 1, "slug-1", changed_at=t1)
        record_project_slug_rename(conn, 1, "slug-2", changed_at=t2)
        record_project_slug_rename(conn, 1, "slug-3", changed_at=t3)
        snap_before = _snapshot_core_tables(conn)

        r1 = sync_legacy_backfill(conn)
        assert r1["slug_history_inserted"] == 0
        assert r1["v2_projects_inserted"] == 0
        assert _snapshot_core_tables(conn) == snap_before

    apply_v2_migrations(db_path, legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=False)
    apply_v2_migrations(db_path, legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True)
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        assert _snapshot_core_tables(conn) == snap_before
        # Current lookup
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-3") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-0") is None
        assert resolve_alias_detail(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-0").status == "expired"
        # Exact microsecond half-open boundary checks at t1, t2, t3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-0", at_utc="2026-02-01T12:00:00.000499Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-0", at_utc=t1) is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-1", at_utc=t1) == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-1", at_utc="2026-03-01T12:00:00.000499Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-2", at_utc=t2) == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-3", at_utc=t3) == uid
        assert project_for_slug(conn, "slug-2", at="2026-04-01T12:00:00.000499Z") == 1
        assert project_for_slug(conn, "slug-2", at=t3) is None
        assert project_for_slug(conn, "slug-3", at=t3) == 1


def test_nc_03_slug_reuse_reacquisition_mixed_utc_and_non_ascii_no_rewrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Slug reuse + reacquisition across projects preserves mixed UTC formats and non-ASCII strings verbatim."""
    db_path = tmp_path / "nc_03.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES
                (1, 'Dréacht Café α', 'dréacht-café', 'development',
                 '2026-01-10T10:00:00.000123+02:00', '2026-01-10 08:00:00', '2026-01-10 08:00:00'),
                (2, 'Seirbhís β', 'seirbhís-temp', 'research',
                 '2026-01-15 09:30:00', '2026-01-15 09:30:00', '2026-01-15 09:30:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        uid2 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2")
        assert uid1 is not None and uid2 is not None and uid1 != uid2

        # Preserve a mixed-format historical string (SQLite space + offset) before rename
        conn.execute(
            "UPDATE project_slug_history SET from_ts = '2026-01-10T10:00:00.000123+02:00' WHERE project_id = 1"
        )
        conn.execute(
            "UPDATE v2_entity_aliases SET valid_from_utc = '2026-01-10T03:00:00.000123-05:00' "
            "WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
            (uid1,),
        )

        # P1 releases 'dréacht-café' -> P2 reuses ASCII slug 'shared-caf' -> P2 releases -> P1 reacquires
        # Also verify preexisting non-ASCII legacy slug 'dréacht-café' is retained intact in history after rename
        record_project_slug_rename(conn, 1, "shared-slug", changed_at="2026-02-01T00:00:00.000000Z")
        record_project_slug_rename(conn, 1, "dreacht-v2", changed_at="2026-02-15T00:00:00.000000Z")
        record_project_slug_rename(conn, 2, "shared-slug", changed_at="2026-02-15T00:00:00.000000Z")
        record_project_slug_rename(conn, 2, "seirbhis-final", changed_at="2026-03-01T05:00:00.000000+05:00")
        record_project_slug_rename(conn, 1, "shared-slug", changed_at="2026-03-01T00:00:00.000000Z")

        snap_before = _snapshot_core_tables(conn)
        sync_legacy_backfill(conn)
        snap_after = _snapshot_core_tables(conn)
        assert snap_after == snap_before

        # Literal mixed-format strings were NOT rewritten
        hist_p1_first = conn.execute(
            "SELECT from_ts FROM project_slug_history WHERE project_id = 1 ORDER BY id ASC LIMIT 1"
        ).fetchone()[0]
        assert hist_p1_first == "2026-01-10T10:00:00.000123+02:00"
        alias_p1_first = conn.execute(
            "SELECT valid_from_utc FROM v2_entity_aliases "
            "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'dréacht-café'",
            (uid1,),
        ).fetchone()[0]
        assert alias_p1_first == "2026-01-10T03:00:00.000123-05:00"

        # Non-ASCII project names untouched
        assert conn.execute("SELECT name FROM projects WHERE id = 1").fetchone()[0] == "Dréacht Café α"
        assert conn.execute("SELECT name FROM projects WHERE id = 2").fetchone()[0] == "Seirbhís β"

        # Exact temporal attribution across non-ASCII initial slug + reuse & reacquisition
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café", at_utc="2026-01-20T00:00:00Z") == uid1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café", at_utc="2026-02-01T00:00:00Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="shared-slug", at_utc="2026-02-01T00:00:00Z") == uid1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="shared-slug", at_utc="2026-02-14T23:59:59.999999Z") == uid1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="shared-slug", at_utc="2026-02-15T00:00:00Z") == uid2
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="shared-slug", at_utc="2026-02-28T23:59:59.999999Z") == uid2
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="shared-slug", at_utc="2026-03-01T00:00:00Z") == uid1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="shared-slug") == uid1


def test_nc_04_new_legacy_project_and_immutable_decisions_and_deploy_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """New legacy project on repeat sync preserves prior decisions, deploy links, stable UIDs, and v1 rows."""
    db_path = tmp_path / "nc_04.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (1, 'Core Service', 'core-v1', 'active',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO deploy_history (id, service_name, platform, result, deployed_at)
            VALUES (101, 'core-v1', 'fly.io', 'success', '2026-01-05 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        assert uid1 is not None
        dec = create_decision_register(
            conn,
            decision_key="dec.nc.04",
            scope="project",
            subject="stability",
            project_uid=uid1,
        )
        deploy_before = [dict(r) for r in conn.execute("SELECT * FROM v2_deploy_links ORDER BY deploy_link_uid").fetchall()]
        assert len(deploy_before) == 1
        assert deploy_before[0]["project_uid"] == uid1

        record_project_slug_rename(conn, 1, "core-v2", changed_at="2026-03-01T00:00:00.000Z")

        # Add brand-new legacy project 2 after project 1 rename
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (2, 'Fresh Legacy', 'fresh-legacy', 'development',
                    '2026-04-01 00:00:00', '2026-04-01 00:00:00', '2026-04-01 00:00:00')
            """
        )
        res = sync_legacy_backfill(conn)
        assert res["slug_history_inserted"] == 1
        assert res["v2_projects_inserted"] == 1

        uid2 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2")
        assert uid2 == deterministic_legacy_uid("project", "projects", 2)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="fresh-legacy") == uid2
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-v2") == uid1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-v1", at_utc="2026-02-01T00:00:00Z") == uid1

        # Prior decision and deploy link remain bound to immutable uid1
        dec_after = dict(conn.execute("SELECT * FROM v2_decisions WHERE decision_uid = ?", (dec["decision_uid"],)).fetchone())
        assert dec_after["project_uid"] == uid1
        deploy_after = [dict(r) for r in conn.execute("SELECT * FROM v2_deploy_links ORDER BY deploy_link_uid").fetchall()]
        assert deploy_after == deploy_before
        # v1 deploy_history untouched
        assert conn.execute("SELECT service_name FROM deploy_history WHERE id = 101").fetchone()[0] == "core-v1"


def test_nc_05_custom_prelinked_project_uid_same_timestamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Custom pre-linked project UID created with matching created_at_utc survives backfill and rename."""
    db_path = tmp_path / "nc_05.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (5, 'Custom Same TS', 'custom-same', 'research', '2026-02-01 00:00:00', '2026-02-01 00:00:00')
            """
        )
        custom = create_project(
            conn,
            name="Custom Same TS",
            lifecycle_state="research",
            legacy_project_id=5,
            created_at_utc="2026-02-01T00:00:00.000Z",
        )
        custom_uid = custom["project_uid"]

        res1 = sync_legacy_backfill(conn)
        assert res1["v2_projects_inserted"] == 0
        assert res1["slug_history_inserted"] == 1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="5") == custom_uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-same") == custom_uid

        record_project_slug_rename(conn, 5, "custom-same-v2", changed_at="2026-05-01T00:00:00.000Z")
        res2 = sync_legacy_backfill(conn)
        assert res2["v2_projects_inserted"] == 0
        assert res2["slug_history_inserted"] == 0
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-same-v2") == custom_uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-same", at_utc="2026-03-01T00:00:00Z") == custom_uid


def test_nc_06_custom_prelinked_project_uid_later_created_at_utc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Custom pre-linked project UID created later than projects.created_at (standard create_project usage)."""
    db_path = tmp_path / "nc_06.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (6, 'Custom Later TS', 'custom-later', 'research', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        # create_project called later than the legacy v1 row's created_at (default utc_now() or explicit later UTC)
        custom = create_project(
            conn,
            name="Custom Later TS",
            lifecycle_state="research",
            legacy_project_id=6,
            created_at_utc="2026-02-15T10:00:00.000Z",
        )
        custom_uid = custom["project_uid"]

        res1 = sync_legacy_backfill(conn)
        assert res1["v2_projects_inserted"] == 0
        assert res1["slug_history_inserted"] == 1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="6") == custom_uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-later") == custom_uid

        record_project_slug_rename(conn, 6, "custom-later-v2", changed_at="2026-05-01T00:00:00.000Z")
        res2 = sync_legacy_backfill(conn)
        assert res2["v2_projects_inserted"] == 0
        assert res2["slug_history_inserted"] == 0
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-later-v2") == custom_uid


def test_nc_07_null_legacy_created_at_repeat_sync_idempotency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy projects table with nullable created_at=NULL imports cleanly and stays idempotent on repeat sync."""
    db_path = tmp_path / "nc_07.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    # Minimal legacy projects table with nullable created_at (exercises explicit created_at is None branch)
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
            "VALUES (7, 'Null CreatedAt', 'null-created', 'development', NULL, NULL)"
        )
        for mig in V2_MIGRATIONS[:2]:
            for stmt in mig.up_sql:
                conn.execute(stmt)

        sync_legacy_backfill(conn)
        time.sleep(0.01)  # Ensure utc_now() advances between calls
        snap1 = _snapshot_core_tables(conn)
        res = sync_legacy_backfill(conn)
        assert res["slug_history_inserted"] == 0
        assert res["v2_projects_inserted"] == 0
        assert _snapshot_core_tables(conn) == snap1

        record_project_slug_rename(conn, 7, "null-created-v2", changed_at="2027-06-01T00:00:00.000Z")
        time.sleep(0.01)
        snap2 = _snapshot_core_tables(conn)
        sync_legacy_backfill(conn)
        assert _snapshot_core_tables(conn) == snap2
    finally:
        conn.close()


@pytest.mark.parametrize(
    "scenario",
    [
        "direct_v1_slug_drift",
        "closed_only_alias_no_open",
        "divergent_boundary_timestamp",
        "missing_closed_alias_after_rename",
        "missing_all_aliases_after_rename",
        "missing_slug_history_after_rename",
        "missing_slug_history_unrenamed_existing",
        "missing_all_aliases_unrenamed_existing",
        "amputated_earliest_interval_both_tables",
        "internal_gap_in_project_timeline",
        "malformed_alias_timestamp",
        "malformed_slug_history_timestamp",
        "inverted_alias_interval",
        "inverted_slug_history_interval",
        "overlapping_duplicate_alias_same_project",
        "two_simultaneous_open_slugs_same_project",
        "competing_entity_overlapping_slug_alias",
        "orphaned_legacy_slug_alias_without_v2_project",
        "orphaned_legacy_project_id_alias_without_v2_project",
        "conflicting_legacy_project_id_wrong_owner",
        "conflicting_legacy_project_id_extra_alias_on_same_project_uid",
        "orphaned_legacy_project_id_different_value_on_deterministic_uid",
        "backdated_new_project_overlapping_retired_slug",
    ],
)
def test_nc_08_fail_closed_corruption_drift_overlaps_orphans_and_conflicting_ids(
    scenario: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every corrupt, missing, drifted, ambiguous, or conflicting state fails closed with zero DB mutation."""
    db_path = tmp_path / f"nc_08_{scenario}.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (10, 'Target Project', 'orig-slug', 'development',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="10")
        assert uid is not None

        unrenamed_scenarios = {
            "missing_slug_history_unrenamed_existing",
            "missing_all_aliases_unrenamed_existing",
            "orphaned_legacy_slug_alias_without_v2_project",
            "orphaned_legacy_project_id_alias_without_v2_project",
            "orphaned_legacy_project_id_different_value_on_deterministic_uid",
        }
        if scenario not in unrenamed_scenarios:
            record_project_slug_rename(conn, 10, "renamed-slug", changed_at="2026-06-01T00:00:00.000Z")

        if scenario == "direct_v1_slug_drift":
            conn.execute("UPDATE projects SET slug = 'drifted-slug' WHERE id = 10")
        elif scenario == "closed_only_alias_no_open":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2026-07-01T00:00:00.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'renamed-slug'",
                (uid,),
            )
        elif scenario == "divergent_boundary_timestamp":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2026-06-01T00:00:01.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'",
                (uid,),
            )
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_from_utc = '2026-06-01T00:00:01.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'renamed-slug'",
                (uid,),
            )
        elif scenario == "missing_closed_alias_after_rename":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'",
                (uid,),
            )
        elif scenario == "missing_all_aliases_after_rename":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
                (uid,),
            )
        elif scenario == "missing_slug_history_after_rename":
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10")
        elif scenario == "missing_slug_history_unrenamed_existing":
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10")
        elif scenario == "missing_all_aliases_unrenamed_existing":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
                (uid,),
            )
        elif scenario == "amputated_earliest_interval_both_tables":
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10 AND slug = 'orig-slug'")
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'",
                (uid,),
            )
        elif scenario == "internal_gap_in_project_timeline":
            conn.execute(
                "UPDATE project_slug_history SET to_ts = '2026-05-01T00:00:00.000Z' WHERE project_id = 10 AND slug = 'orig-slug'"
            )
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2026-05-01T00:00:00.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'",
                (uid,),
            )
        elif scenario == "malformed_alias_timestamp":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_from_utc = 'not-a-timestamp' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'renamed-slug'",
                (uid,),
            )
        elif scenario == "malformed_slug_history_timestamp":
            conn.execute(
                "UPDATE project_slug_history SET from_ts = 'not-a-timestamp' WHERE project_id = 10 AND slug = 'renamed-slug'"
            )
        elif scenario == "inverted_alias_interval":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2025-12-01T00:00:00.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'",
                (uid,),
            )
        elif scenario == "inverted_slug_history_interval":
            conn.execute(
                "UPDATE project_slug_history SET to_ts = '2025-12-01T00:00:00.000Z' WHERE project_id = 10 AND slug = 'orig-slug'"
            )
        elif scenario == "overlapping_duplicate_alias_same_project":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'renamed-slug', '2026-06-01 00:00:00', NULL)
                """,
                (uid,),
            )
        elif scenario == "two_simultaneous_open_slugs_same_project":
            conn.execute(
                """
                INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
                VALUES (10, 'second-open', '2026-06-01T00:00:00.000Z', NULL)
                """
            )
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'second-open', '2026-06-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )
        elif scenario == "competing_entity_overlapping_slug_alias":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', 'prj_rogue_competitor', 'legacy_slug', 'renamed-slug', '2026-06-15T00:00:00.000Z', NULL)
                """
            )
        elif scenario == "orphaned_legacy_slug_alias_without_v2_project":
            conn.execute("DELETE FROM v2_projects WHERE legacy_project_id = 10")
            conn.execute("DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_project_id'", (uid,))
        elif scenario == "orphaned_legacy_project_id_alias_without_v2_project":
            conn.execute("DELETE FROM v2_projects WHERE legacy_project_id = 10")
            conn.execute("DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'", (uid,))
        elif scenario == "conflicting_legacy_project_id_wrong_owner":
            conn.execute(
                "UPDATE v2_entity_aliases SET entity_id = 'prj_wrong_owner' "
                "WHERE alias_kind = 'legacy_project_id' AND alias_value = '10'"
            )
        elif scenario == "conflicting_legacy_project_id_extra_alias_on_same_project_uid":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', '2026-01-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )
        elif scenario == "orphaned_legacy_project_id_different_value_on_deterministic_uid":
            conn.execute("DELETE FROM v2_projects WHERE legacy_project_id = 10")
            conn.execute("DELETE FROM v2_entity_aliases WHERE entity_id = ?", (uid,))
            conn.execute(
                """
                INSERT INTO v2_entity_aliases (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_project_id', '999', '2026-01-01T00:00:00.000Z', NULL)
                """,
                (uid,),
            )
        elif scenario == "backdated_new_project_overlapping_retired_slug":
            conn.execute(
                """
                INSERT INTO projects (id, name, slug, status, created_at, updated_at)
                VALUES (11, 'Backdated Thief', 'orig-slug', 'development', '2026-03-01 00:00:00', '2026-03-01 00:00:00')
                """
            )
        else:
            raise AssertionError(f"Unhandled scenario: {scenario}")

        snap_before = _snapshot_core_tables(conn)
        with pytest.raises(FAIL_CLOSED_ERRORS):
            sync_legacy_backfill(conn)
        snap_after = _snapshot_core_tables(conn)
        assert snap_after == snap_before


def test_nc_09_transactional_rollback_mid_write_and_caught_in_outer_transaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Injected mid-write fault rolls back all backfill writes, including when caught inside an outer transaction."""
    db_path = tmp_path / "nc_09.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (1, 'First', 'first-slug', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        record_project_slug_rename(conn, 1, "first-renamed", changed_at="2026-03-01T00:00:00.000Z")

    # Part A: Standalone injected mid-write SQLite ABORT on project 3 after project 2 would have been inserted
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES
                (2, 'Second', 'second-slug', 'development', '2026-04-01 00:00:00', '2026-04-01 00:00:00'),
                (3, 'Third', 'third-slug', 'development', '2026-04-02 00:00:00', '2026-04-02 00:00:00')
            """
        )
        conn.execute(
            """
            CREATE TRIGGER trg_abort_third_alias
            BEFORE INSERT ON v2_entity_aliases
            WHEN NEW.alias_kind = 'legacy_slug' AND NEW.alias_value = 'third-slug'
            BEGIN
                SELECT RAISE(ABORT, 'injected mid-write failure on third-slug');
            END
            """
        )
        snap_before = _snapshot_core_tables(conn)
        with pytest.raises(sqlite3.IntegrityError, match="injected mid-write failure"):
            sync_legacy_backfill(conn)
        assert _snapshot_core_tables(conn) == snap_before

    # Part B: Fault caught within an EXISTING outer transaction preserves outer work while rolling back inner savepoint
    conn_raw = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
    conn_raw.row_factory = sqlite3.Row
    try:
        conn_raw.execute("BEGIN IMMEDIATE")
        conn_raw.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (4, 'Outer Tx Project', 'outer-slug', 'development', '2026-04-03 00:00:00', '2026-04-03 00:00:00')
            """
        )
        with pytest.raises(sqlite3.IntegrityError, match="injected mid-write failure"):
            sync_legacy_backfill(conn_raw)
        # Caller catches the error and commits its own outer transaction
        conn_raw.execute("COMMIT")
    finally:
        conn_raw.close()

    with db_mod.db() as conn:
        # Outer write (project 4) survived; zero partial v2 writes leaked from failed backfill
        assert conn.execute("SELECT slug FROM projects WHERE id = 4").fetchone()[0] == "outer-slug"
        assert conn.execute("SELECT COUNT(*) FROM v2_projects WHERE legacy_project_id IN (2, 3, 4)").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM project_slug_history WHERE project_id IN (2, 3, 4)").fetchone()[0] == 0

        # Drop fault trigger and verify clean retry succeeds completely
        conn.execute("DROP TRIGGER trg_abort_third_alias")
        res = sync_legacy_backfill(conn)
        assert res["slug_history_inserted"] == 3
        assert res["v2_projects_inserted"] == 3
        assert conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0] == 4
        _assert_six_checksums(conn)


def test_nc_10_concurrent_backfill_and_rename_repeated_schedule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fixed 5-iteration schedule of 4-thread barrier races (repeat backfill & rename+backfill)."""
    iterations = 5
    for it in range(iterations):
        db_path = tmp_path / f"nc_10_iter_{it}.db"
        monkeypatch.setenv("RIALU_DB", str(db_path))

        db_mod.init_db(include_v2=False)
        with db_mod.db() as conn:
            conn.execute(
                """
                INSERT INTO projects (id, name, slug, status, created_at, updated_at)
                VALUES
                    (1, 'Race One', 'r1-old', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                    (2, 'Race Two', 'r2-old', 'development', '2026-01-02 00:00:00', '2026-01-02 00:00:00')
                """
            )
        db_mod.init_db(include_v2=True)
        with db_mod.db() as conn:
            record_project_slug_rename(conn, 1, "r1-new", changed_at="2026-03-01T00:00:00.000Z")
            conn.execute(
                """
                INSERT INTO projects (id, name, slug, status, created_at, updated_at)
                VALUES (3, 'Race Three', 'r3-fresh', 'development', '2026-04-01 00:00:00', '2026-04-01 00:00:00')
                """
            )

        # Wave A: 4 concurrent apply_v2_migrations(run_backfill_sync=True)
        barrier_a = threading.Barrier(4)

        def _mig_worker() -> dict:
            barrier_a.wait(timeout=5.0)
            return apply_v2_migrations(db_path, legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True)

        with ThreadPoolExecutor(max_workers=4) as pool:
            futs_a = [pool.submit(_mig_worker) for _ in range(4)]
            res_a = [f.result() for f in futs_a]

        assert sum(r["backfill"]["v2_projects_inserted"] for r in res_a) == 1
        assert sum(r["backfill"]["slug_history_inserted"] for r in res_a) == 1

        # Wave B: 3 concurrent sync_legacy_backfill + 1 concurrent record_project_slug_rename
        barrier_b = threading.Barrier(4)

        def _sync_worker() -> str:
            c = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA busy_timeout=15000")
            try:
                barrier_b.wait(timeout=5.0)
                sync_legacy_backfill(c)
                return "synced"
            finally:
                c.close()

        def _rename_worker() -> str:
            c = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA busy_timeout=15000")
            try:
                barrier_b.wait(timeout=5.0)
                out = record_project_slug_rename(c, 2, "r2-new", changed_at="2026-05-01T00:00:00.000Z")
                assert out["changed"] is True
                return "renamed"
            finally:
                c.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            futs_b = [pool.submit(_sync_worker) for _ in range(3)] + [pool.submit(_rename_worker)]
            outcomes = [f.result() for f in futs_b]

        assert outcomes.count("synced") == 3
        assert outcomes.count("renamed") == 1

        with db_mod.db() as conn:
            _assert_six_checksums(conn)
            assert conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0] == 5
            assert conn.execute("SELECT COUNT(*) FROM v2_entity_aliases WHERE alias_kind = 'legacy_slug'").fetchone()[0] == 5
            assert conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0] == 3


def test_nc_11_restart_retry_and_v2_rollback_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fresh-connection restart, repeat opt-in, and v2 rollback + re-apply preserve v1 originals and checksums."""
    db_path = tmp_path / "nc_11.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, notes, created_at, updated_at, narrative_written_at)
            VALUES (1, 'Restart Project', 'restart-v1', 'active', 'keep me',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        assert uid is not None
        record_project_slug_rename(conn, 1, "restart-v2", changed_at="2026-03-01T00:00:00.000Z")
        snap_post_rename = _snapshot_core_tables(conn)

    # Simulated restart: fresh init_db(include_v2=True) calls
    db_mod.init_db(include_v2=True)
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert _snapshot_core_tables(conn) == snap_post_rename
        _assert_six_checksums(conn)

    # Clean v2 rollback returns to 23 v1 tables + 2 ledger tables without mutating v1 projects
    rb = rollback_v2_migrations(db_path)
    assert len(rb["rolled_back"]) == 5
    with db_mod.db() as conn:
        row = dict(conn.execute("SELECT id, name, slug, notes FROM projects WHERE id = 1").fetchone())
        assert row == {"id": 1, "name": "Restart Project", "slug": "restart-v2", "notes": "keep me"}
        assert "v2_projects" not in _user_tables(conn)

    # Re-applying v2 cleanly re-imports current v1 state
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert len(_user_tables(conn)) == 51
        _assert_six_checksums(conn)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="restart-v2") == uid
