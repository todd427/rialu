"""Frozen G0/G2 qualification tests for RIALU-001-R3 post-rename backfill idempotency.

Frozen BEFORE modifying v2_records/schema.py::sync_legacy_backfill to prove genuine
before/after defect closure of DEF-W5-BACKFILL-01 while enforcing strict history
validation, fail-closed corruption rejection, transactional atomicity, and
concurrency safety across disposable SQLite stores (RIALU_TEST=1, TZ=UTC).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import threading

import pytest

import db as db_mod
from slugs import (
    SlugAmbiguityError,
    SlugHistoryCorruptionError,
    project_for_slug,
    record_project_slug_rename,
)
from v2_records import (
    V1_ACTIVE_TABLES,
    create_decision_register,
    create_project,
    get_applied_migrations,
    resolve_alias,
    sync_legacy_backfill,
    verify_schema_integrity,
)
from v2_records.ids import (
    AliasAmbiguityError,
    AliasConflictError,
    AliasError,
    AliasHistoryCorruptionError,
    resolve_alias_detail,
)
from v2_records.migrations import apply_v2_migrations

PINNED_MIGRATION_CHECKSUMS: dict[str, str] = {
    "v1_baseline_029": "sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810",
    "v2_001_slug_history_and_aliases": "sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425",
    "v2_002_unified_portfolio_and_execution": "sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3",
    "v2_003_events_corrections_outbox": "sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9",
    "v2_004_dec001_decision_seam": "sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636",
    "v2_005_legacy_v1_backfill": "sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6",
}


def _list_user_tables(db_path: Path) -> set[str]:
    conn = sqlite3.connect(str(db_path))
    try:
        return {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    finally:
        conn.close()


def _snapshot_alias_and_slug_tables(conn: sqlite3.Connection) -> dict[str, list[dict]]:
    return {
        "projects": [
            dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id ASC").fetchall()
        ],
        "v2_projects": [
            dict(r) for r in conn.execute("SELECT * FROM v2_projects ORDER BY project_uid ASC").fetchall()
        ],
        "project_slug_history": [
            dict(r)
            for r in conn.execute(
                "SELECT id, project_id, slug, from_ts, to_ts FROM project_slug_history ORDER BY id ASC"
            ).fetchall()
        ],
        "v2_entity_aliases": [
            dict(r)
            for r in conn.execute(
                """
                SELECT entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc
                FROM v2_entity_aliases
                ORDER BY entity_type, alias_kind, alias_value, valid_from_utc, entity_id
                """
            ).fetchall()
        ],
    }


def _assert_six_checksums_and_integrity(conn: sqlite3.Connection) -> None:
    applied = {row["version"]: row["checksum"] for row in get_applied_migrations(conn)}
    assert applied == PINNED_MIGRATION_CHECKSUMS
    integrity = verify_schema_integrity(conn)
    assert integrity["ok"] is True


def test_r3_never_renamed_initial_import_and_opt_in_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Control: default init_db stays 23-table v1; opt-in creates 51 tables, 6 checksums, and stays idempotent."""
    db_path = tmp_path / "r3_control_never_renamed.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))

    # Default startup is strictly 23 v1 tables
    db_mod.init_db()
    assert _list_user_tables(db_path) == set(V1_ACTIVE_TABLES)
    assert len(V1_ACTIVE_TABLES) == 23

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (42, 'Dréacht Café α', 'dréacht-café', 'experimental-legacy', '2026-01-10 08:00:00', '2026-01-10 08:00:00', '2026-01-10 08:00:00')
            """
        )
        v1_before = dict(conn.execute("SELECT * FROM projects WHERE id = 42").fetchone())

    # Explicit opt-in creates 51 tables and exact 6 pinned checksums
    db_mod.init_db(include_v2=True)
    assert len(_list_user_tables(db_path)) == 51
    with db_mod.db() as conn:
        _assert_six_checksums_and_integrity(conn)
        snap1 = _snapshot_alias_and_slug_tables(conn)
        uid1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="42")
        assert uid1 is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café") == uid1

    # Repeated opt-in, apply_v2_migrations (sync=True and sync=False), and direct sync_legacy_backfill
    db_mod.init_db(include_v2=True)
    res_false = apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=False)
    assert res_false["applied"] == []
    assert len(res_false["already_applied"]) == 5
    res_true = apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True)
    assert res_true["applied"] == []
    assert len(res_true["already_applied"]) == 5

    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        _assert_six_checksums_and_integrity(conn)
        assert _snapshot_alias_and_slug_tables(conn) == snap1
        assert dict(conn.execute("SELECT * FROM projects WHERE id = 42").fetchone()) == v1_before
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="42") == uid1


def test_r3_repeat_backfill_after_single_and_multiple_renames_preserves_history_and_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Repeated opt-in/backfill after 1 and multiple renames retains exact half-open history, IDs, decisions, deploy links."""
    db_path = tmp_path / "r3_multi_rename.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (11, 'Synth Multi Rename', 'slug-v1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO deploy_history (id, service_name, platform, result, commit_hash, deployed_at)
            VALUES (501, 'slug-v1', 'fly.io', 'success', 'aaa1111', '2026-01-15 12:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="11")
        assert uid is not None
        dec = create_decision_register(
            conn,
            decision_key="synth.r3.project11.scope",
            scope="project",
            subject="Immutable project link test",
            project_uid=uid,
        )
        dec_uid = dec["decision_uid"]
        orig_link = dict(
            conn.execute("SELECT * FROM v2_deploy_links WHERE legacy_deploy_history_id = 501").fetchone()
        )
        assert orig_link["project_uid"] == uid

        # Rename 1: slug-v1 -> slug-v2 at exact millisecond instant
        record_project_slug_rename(conn, 11, "slug-v2", changed_at="2026-03-01T12:00:00.500Z")
        snap_after_r1 = _snapshot_alias_and_slug_tables(conn)

    # Repeat init_db(include_v2=True), apply_v2_migrations(sync=True/False), and sync_legacy_backfill after 1 rename
    db_mod.init_db(include_v2=True)
    apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=False)
    apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True)
    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == snap_after_r1

        # Rename 2 & 3 with microsecond and timezone-offset boundaries
        record_project_slug_rename(conn, 11, "slug-v3", changed_at="2026-06-01T14:00:00.000001+02:00")
        record_project_slug_rename(conn, 11, "slug-v4", changed_at="2026-09-01T07:00:00.001-05:00")
        snap_after_r3 = _snapshot_alias_and_slug_tables(conn)

    # Repeat backfill after 3 renames
    db_mod.init_db(include_v2=True)
    apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True)
    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        _assert_six_checksums_and_integrity(conn)
        assert _snapshot_alias_and_slug_tables(conn) == snap_after_r3

        # Exact half-open boundary checks [from, to)
        # v1: [2026-01-01T00:00:00.000Z, 2026-03-01T12:00:00.500Z)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1", at_utc="2026-01-01T00:00:00.000000Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1", at_utc="2026-03-01T12:00:00.499999Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1", at_utc="2026-03-01T12:00:00.500000Z") is None
        # v2: [2026-03-01T12:00:00.500Z, 2026-06-01T12:00:00.000001Z)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v2", at_utc="2026-03-01T12:00:00.500000Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v2", at_utc="2026-06-01T12:00:00.000000Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v2", at_utc="2026-06-01T12:00:00.000001Z") is None
        # v3: [2026-06-01T12:00:00.000001Z, 2026-09-01T12:00:00.001Z)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v3", at_utc="2026-06-01T12:00:00.000001Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v3", at_utc="2026-09-01T12:00:00.000999Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v3", at_utc="2026-09-01T12:00:00.001000Z") is None
        # v4: [2026-09-01T12:00:00.001Z, None)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v4", at_utc="2026-09-01T12:00:00.000999Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v4", at_utc="2026-09-01T12:00:00.001000Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v4") == uid

        # Old slugs expired on current lookup
        for old_s in ("slug-v1", "slug-v2", "slug-v3"):
            assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value=old_s) is None
            assert resolve_alias_detail(conn, entity_type="project", alias_kind="legacy_slug", alias_value=old_s).status == "expired"
            assert project_for_slug(conn, old_s) is None
        assert project_for_slug(conn, "slug-v4") == 11

        # Stable project UID, decision link, deploy link, and narrative_written_at unchanged
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="11") == uid
        dec_row = conn.execute("SELECT project_uid FROM v2_decisions WHERE decision_uid = ?", (dec_uid,)).fetchone()
        assert dec_row["project_uid"] == uid
        link_after = dict(
            conn.execute("SELECT * FROM v2_deploy_links WHERE legacy_deploy_history_id = 501").fetchone()
        )
        assert link_after == orig_link
        assert conn.execute("SELECT narrative_written_at FROM projects WHERE id = 11").fetchone()[0] == "2026-01-01 00:00:00"


def test_r3_slug_reuse_and_reacquisition_across_projects_on_repeat_backfill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Slug reuse (immediate handoff + gap) and re-acquisition across projects survive repeat backfill."""
    db_path = tmp_path / "r3_reuse_reacquire.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES
                (49, 'Geall Watchdog', 'geall', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                (130, 'Geall Norms', 'geall-49', 'research', '2026-02-01 00:00:00', '2026-02-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO deploy_history (id, service_name, platform, result, deployed_at)
            VALUES (701, 'geall', 'fly.io', 'success', '2026-03-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid_49 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="49")
        uid_130 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="130")
        assert uid_49 and uid_130 and uid_49 != uid_130

        # Immediate handoff at T1: 49 releases 'geall', 130 takes 'geall' at exact same instant
        t1 = "2026-04-01T10:00:00.000Z"
        record_project_slug_rename(conn, 49, "geall-watchdog", changed_at=t1)
        record_project_slug_rename(conn, 130, "geall", changed_at=t1)

        # Later gap [T2, T3): 130 releases 'geall' at T2, 49 re-acquires 'geall' at T3
        t2 = "2026-05-01T10:00:00.000Z"
        t3 = "2026-06-01T10:00:00.000Z"
        record_project_slug_rename(conn, 130, "geall-norms", changed_at=t2)
        record_project_slug_rename(conn, 49, "geall", changed_at=t3)
        snap = _snapshot_alias_and_slug_tables(conn)

    # Repeat backfill via both init_db and direct sync_legacy_backfill
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == snap

        # Historical & current resolution for 'geall' across all 4 intervals
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-04-01T09:59:59.999999Z") == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t1) == uid_130
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-05-01T09:59:59.999999Z") == uid_130
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t2) is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-05-15T00:00:00.000Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t3) == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall") == uid_49

        assert project_for_slug(conn, "geall", at="2026-04-01T09:59:59.999999Z") == 49
        assert project_for_slug(conn, "geall", at=t1) == 130
        assert project_for_slug(conn, "geall", at=t2) is None
        assert project_for_slug(conn, "geall", at=t3) == 49
        assert project_for_slug(conn, "geall") == 49

        # Prior deploy link stayed immutably linked to uid_49
        link = conn.execute("SELECT project_uid FROM v2_deploy_links WHERE legacy_deploy_history_id = 701").fetchone()
        assert link["project_uid"] == uid_49


def test_r3_mixed_precision_timezones_and_non_ascii_retained_without_rewrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Mixed UTC spellings/precisions and non-ASCII names/slugs validate cleanly without rewriting stored rows."""
    db_path = tmp_path / "r3_mixed_utc_non_ascii.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (77, 'Dréacht Café α', 'dréacht-café', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="77")
        assert uid is not None
        record_project_slug_rename(conn, 77, "dreacht-cafe-v2", changed_at="2026-06-01T00:00:00.000001Z")

        # Simulate preexisting mixed-format timestamp spellings representing identical UTC instants
        conn.execute(
            "UPDATE project_slug_history SET from_ts = '2026-01-01 00:00:00', to_ts = '2026-06-01T02:00:00.000001+02:00' "
            "WHERE project_id = 77 AND slug = 'dréacht-café'"
        )
        conn.execute(
            "UPDATE project_slug_history SET from_ts = '2026-05-31T19:00:00.000001-05:00' "
            "WHERE project_id = 77 AND slug = 'dreacht-cafe-v2'"
        )
        conn.execute(
            "UPDATE v2_entity_aliases SET valid_from_utc = '2026-01-01T02:00:00+02:00', valid_to_utc = '2026-06-01T00:00:00.000001Z' "
            "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'dréacht-café'",
            (uid,),
        )
        conn.execute(
            "UPDATE v2_entity_aliases SET valid_from_utc = '2026-06-01T00:00:00.000001Z' "
            "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'dreacht-cafe-v2'",
            (uid,),
        )
        pre_snap = _snapshot_alias_and_slug_tables(conn)

    # Repeated backfill validates via parsed UTC semantics and does NOT rewrite raw strings
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        post_snap = _snapshot_alias_and_slug_tables(conn)
        assert post_snap == pre_snap
        assert conn.execute("SELECT name, slug FROM projects WHERE id = 77").fetchone()["name"] == "Dréacht Café α"
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café", at_utc="2026-06-01T00:00:00.000000Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café", at_utc="2026-06-01T00:00:00.000001Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dreacht-cafe-v2", at_utc="2026-06-01T00:00:00.000001Z") == uid


def test_r3_new_legacy_project_on_repeat_sync_and_overlapping_reuse_rejection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Repeat sync imports newly added legacy projects (including valid slug reuse) and rejects overlapping reuse atomically."""
    db_path = tmp_path / "r3_new_legacy_project.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (1, 'Original One', 'old-slug', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid_1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        record_project_slug_rename(conn, 1, "new-slug", changed_at="2026-06-01T00:00:00.000Z")

        # Insert 2 new v1 projects: one fresh slug, one valid post-release reuse of 'old-slug'
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES
                (2, 'Fresh Two', 'fresh-slug', 'research', '2026-07-01 00:00:00', '2026-07-01 00:00:00'),
                (3, 'Valid Reuse Three', 'old-slug', 'development', '2026-06-01 00:00:00', '2026-06-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid_2 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2")
        uid_3 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="3")
        assert uid_2 is not None and uid_3 is not None
        assert len({uid_1, uid_2, uid_3}) == 3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="fresh-slug") == uid_2
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="old-slug", at_utc="2026-05-31T23:59:59.999999Z") == uid_1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="old-slug", at_utc="2026-06-01T00:00:00.000000Z") == uid_3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="old-slug") == uid_3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="new-slug") == uid_1

        # Now rename project 3 away from 'old-slug' at 2026-08-01, then insert project 4 with backdated created_at
        # overlapping [2026-01-01, 2026-06-01) -> MUST fail closed and roll back project 4's v2/history inserts atomically!
        record_project_slug_rename(conn, 3, "three-renamed", changed_at="2026-08-01T00:00:00.000Z")
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (4, 'Backdated Conflict', 'old-slug', 'development', '2026-03-01 00:00:00', '2026-03-01 00:00:00', '2026-03-01 00:00:00')
            """
        )
        pre_fail_snap = _snapshot_alias_and_slug_tables(conn)

    with pytest.raises((AliasConflictError, AliasAmbiguityError, SlugAmbiguityError)):
        db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == pre_fail_snap
        assert conn.execute("SELECT 1 FROM v2_projects WHERE legacy_project_id = 4").fetchone() is None
        assert conn.execute("SELECT 1 FROM project_slug_history WHERE project_id = 4").fetchone() is None


@pytest.mark.parametrize(
    "case_name",
    [
        "direct_v1_slug_mutation_without_history",
        "all_aliases_closed_for_active_project",
        "missing_closed_alias_row",
        "missing_all_legacy_slug_aliases_after_rename",
        "missing_all_legacy_slug_aliases_unrenamed_existing_project",
        "missing_slug_history_while_aliases_exist",
        "boundary_mismatch_between_slug_history_and_aliases",
        "malformed_alias_timestamp",
        "inverted_alias_interval",
        "malformed_slug_history_timestamp",
        "overlapping_duplicate_alias_row",
        "competing_entity_overlapping_alias_row",
        "wrong_entity_on_legacy_project_id_alias",
        "gap_in_single_project_timeline",
        "amputated_earliest_interval_vs_created_at",
        "extra_unexplained_alias_row",
        "unrenamed_missing_slug_history_while_aliases_exist",
        "unrenamed_malformed_slug_history_timestamp",
        "unrenamed_extra_unexplained_alias_row",
    ],
)
def test_r3_corrupt_missing_ambiguous_and_inconsistent_histories_fail_closed(
    case_name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Every corrupt, missing, ambiguous, or inconsistent history state fails closed with zero DB mutation."""
    db_path = tmp_path / f"r3_corrupt_{case_name}.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (10, 'Target Project', 'slug-a', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="10")
        assert uid is not None

        if case_name not in (
            "missing_all_legacy_slug_aliases_unrenamed_existing_project",
            "unrenamed_missing_slug_history_while_aliases_exist",
            "unrenamed_malformed_slug_history_timestamp",
            "unrenamed_extra_unexplained_alias_row",
        ):
            record_project_slug_rename(conn, 10, "slug-b", changed_at="2026-06-01T00:00:00.000Z")

        if case_name == "direct_v1_slug_mutation_without_history":
            conn.execute("UPDATE projects SET slug = 'slug-bypassed' WHERE id = 10")
        elif case_name == "all_aliases_closed_for_active_project":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2026-07-01T00:00:00.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-b'",
                (uid,),
            )
        elif case_name == "missing_closed_alias_row":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-a'",
                (uid,),
            )
        elif case_name == "missing_all_legacy_slug_aliases_after_rename":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
                (uid,),
            )
        elif case_name == "missing_all_legacy_slug_aliases_unrenamed_existing_project":
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
                (uid,),
            )
        elif case_name == "missing_slug_history_while_aliases_exist":
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10")
        elif case_name == "boundary_mismatch_between_slug_history_and_aliases":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2026-06-01T00:00:01.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-a'",
                (uid,),
            )
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_from_utc = '2026-06-01T00:00:01.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-b'",
                (uid,),
            )
        elif case_name == "malformed_alias_timestamp":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = 'not-a-utc-ts' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-a'",
                (uid,),
            )
        elif case_name == "inverted_alias_interval":
            conn.execute(
                "UPDATE v2_entity_aliases SET valid_to_utc = '2025-12-31T00:00:00.000Z' "
                "WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-a'",
                (uid,),
            )
        elif case_name == "malformed_slug_history_timestamp":
            conn.execute(
                "UPDATE project_slug_history SET to_ts = 'bad-ts' WHERE project_id = 10 AND slug = 'slug-a'"
            )
        elif case_name == "overlapping_duplicate_alias_row":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'slug-b', '2026-06-01T00:00:00Z', NULL)
                """,
                (uid,),
            )
        elif case_name == "competing_entity_overlapping_alias_row":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', 'prj_synth_intruder', 'legacy_slug', 'slug-b', '2026-07-01T00:00:00.000Z', NULL)
                """
            )
        elif case_name == "wrong_entity_on_legacy_project_id_alias":
            conn.execute(
                "UPDATE v2_entity_aliases SET entity_id = 'prj_synth_wrong_owner' "
                "WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND alias_value = '10'"
            )
        elif case_name == "gap_in_single_project_timeline":
            record_project_slug_rename(conn, 10, "slug-c", changed_at="2026-09-01T00:00:00.000Z")
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10 AND slug = 'slug-b'")
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-b'",
                (uid,),
            )
        elif case_name == "amputated_earliest_interval_vs_created_at":
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10 AND slug = 'slug-a'")
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'slug-a'",
                (uid,),
            )
        elif case_name == "extra_unexplained_alias_row":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'ghost-slug', '2025-01-01T00:00:00.000Z', '2025-02-01T00:00:00.000Z')
                """,
                (uid,),
            )
        elif case_name == "unrenamed_missing_slug_history_while_aliases_exist":
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 10")
        elif case_name == "unrenamed_malformed_slug_history_timestamp":
            conn.execute("UPDATE project_slug_history SET from_ts = 'bad-ts' WHERE project_id = 10")
        elif case_name == "unrenamed_extra_unexplained_alias_row":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'ghost-unrenamed', '2025-01-01T00:00:00.000Z', '2025-02-01T00:00:00.000Z')
                """,
                (uid,),
            )

        pre_snap = _snapshot_alias_and_slug_tables(conn)

    # Both direct sync_legacy_backfill and init_db(include_v2=True) MUST fail closed
    expected_exc = (
        AliasError,
        AliasConflictError,
        AliasAmbiguityError,
        AliasHistoryCorruptionError,
        SlugAmbiguityError,
        SlugHistoryCorruptionError,
        ValueError,
    )
    with pytest.raises(expected_exc):
        with db_mod.db() as conn:
            sync_legacy_backfill(conn)

    with pytest.raises(expected_exc):
        db_mod.init_db(include_v2=True)

    # Zero mutations, zero silent rewrites, zero inferred rows
    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == pre_snap


def test_r3_atomic_rollback_on_mid_write_failure_and_injected_abort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Mid-write SQLite trigger ABORT rolls back ALL backfill writes atomically (both direct and via init_db)."""
    db_path = tmp_path / "r3_mid_write_abort.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (1, 'Existing Renamed', 'orig-1', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        record_project_slug_rename(conn, 1, "renamed-1", changed_at="2026-05-01T00:00:00.000Z")
        # Add two brand-new legacy projects; abort mid-write on the second one's legacy_slug insert
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES
                (2, 'New OK First', 'new-ok-first', 'development', '2026-06-01 00:00:00', '2026-06-01 00:00:00', '2026-06-01 00:00:00'),
                (3, 'New Abort Second', 'new-abort-second', 'development', '2026-06-02 00:00:00', '2026-06-02 00:00:00', '2026-06-02 00:00:00')
            """
        )
        conn.execute(
            """
            CREATE TRIGGER trg_r3_inject_abort
            BEFORE INSERT ON v2_entity_aliases
            WHEN NEW.alias_kind = 'legacy_slug' AND NEW.alias_value = 'new-abort-second'
            BEGIN
                SELECT RAISE(ABORT, 'injected_mid_write_failure');
            END
            """
        )
        pre_snap = _snapshot_alias_and_slug_tables(conn)

    # 1. Direct sync_legacy_backfill inside an explicit connection that catches the exception
    conn_direct = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
    conn_direct.row_factory = sqlite3.Row
    try:
        with pytest.raises(sqlite3.IntegrityError, match="injected_mid_write_failure"):
            sync_legacy_backfill(conn_direct)
        assert _snapshot_alias_and_slug_tables(conn_direct) == pre_snap
    finally:
        conn_direct.close()

    # 2. Via init_db(include_v2=True)
    with pytest.raises(sqlite3.IntegrityError, match="injected_mid_write_failure"):
        db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == pre_snap
        assert conn.execute("SELECT 1 FROM v2_projects WHERE legacy_project_id IN (2, 3)").fetchone() is None
        assert conn.execute("SELECT 1 FROM project_slug_history WHERE project_id IN (2, 3)").fetchone() is None

        # Remove injected trigger -> retry succeeds cleanly for both new projects
        conn.execute("DROP TRIGGER trg_r3_inject_abort")

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="renamed-1") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="new-ok-first") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="new-abort-second") is not None


def test_r3_concurrent_repeat_backfill_and_concurrent_rename_serialize_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Concurrent repeat apply_v2_migrations and concurrent rename + sync_legacy_backfill serialize without error or duplicates."""
    db_path = tmp_path / "r3_concurrent.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES
                (1, 'Race Renamed', 'race-old', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                (2, 'Race Live Rename', 'race-two-old', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        record_project_slug_rename(conn, 1, "race-new", changed_at="2026-05-01T00:00:00.000Z")
        # Add a brand-new legacy project so all 4 threads race to backfill it simultaneously
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (3, 'Race New Legacy', 'race-fresh', 'development', '2026-06-01 00:00:00', '2026-06-01 00:00:00')
            """
        )

    # Phase A: 4-thread barrier racing apply_v2_migrations(..., run_backfill_sync=True)
    barrier_a = threading.Barrier(4)

    def _run_migration_worker(_: int) -> dict:
        barrier_a.wait(timeout=5.0)
        return apply_v2_migrations(
            str(db_path),
            legacy_migrations=db_mod.MIGRATIONS,
            run_backfill_sync=True,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = [f.result() for f in [pool.submit(_run_migration_worker, i) for i in range(4)]]

    assert len(results) == 4
    assert sum(r["backfill"]["v2_projects_inserted"] for r in results) == 1
    assert sum(r["backfill"]["slug_history_inserted"] for r in results) == 1

    # Phase B: 3 threads running direct sync_legacy_backfill racing 1 thread running record_project_slug_rename
    barrier_b = threading.Barrier(4)

    def _sync_worker(_: int) -> str:
        conn_w = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
        conn_w.row_factory = sqlite3.Row
        conn_w.execute("PRAGMA busy_timeout=15000")
        try:
            barrier_b.wait(timeout=5.0)
            sync_legacy_backfill(conn_w)
            return "synced"
        finally:
            conn_w.close()

    def _rename_worker() -> str:
        conn_w = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
        conn_w.row_factory = sqlite3.Row
        conn_w.execute("PRAGMA busy_timeout=15000")
        try:
            barrier_b.wait(timeout=5.0)
            res = record_project_slug_rename(conn_w, 2, "race-two-new", changed_at="2026-07-01T00:00:00.000Z")
            assert res["changed"] is True
            return "renamed"
        finally:
            conn_w.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_sync_worker, i) for i in range(3)] + [pool.submit(_rename_worker)]
        outcomes = [f.result() for f in futs]

    assert outcomes.count("synced") == 3
    assert outcomes.count("renamed") == 1

    with db_mod.db() as conn:
        _assert_six_checksums_and_integrity(conn)
        uid_1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        uid_2 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2")
        uid_3 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="3")
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-new") == uid_1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-old") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-two-new") == uid_2
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-two-old") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-fresh") == uid_3
        # Exact counts: 2 rows for proj 1, 2 rows for proj 2, 1 row for proj 3 = 5 legacy_slug aliases
        assert conn.execute("SELECT COUNT(*) FROM v2_entity_aliases WHERE alias_kind = 'legacy_slug'").fetchone()[0] == 5
        assert conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0] == 5


def test_r3_count_semantics_and_create_project_stable_uid_compatibility(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Verify exact sync_legacy_backfill count semantics and compatibility with create_project(..., legacy_project_id=...)."""
    db_path = tmp_path / "r3_counts_and_custom_uid.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        # 1. Insert legacy project 1 + deploy_history row
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (1, 'Count One', 'count-one', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO deploy_history (id, service_name, platform, result, deployed_at)
            VALUES (901, 'count-one', 'fly.io', 'success', '2026-01-10 00:00:00')
            """
        )
        c1 = sync_legacy_backfill(conn)
        assert c1 == {
            "slug_history_inserted": 1,
            "v2_projects_inserted": 1,
            "aliases_registered": 2,
            "deploy_links_inserted": 1,
        }

        # 2. Rename project 1 and re-run sync_legacy_backfill -> 0 newly inserted rows/aliases
        record_project_slug_rename(conn, 1, "count-one-renamed", changed_at="2026-04-01T00:00:00.000Z")
        c2 = sync_legacy_backfill(conn)
        assert c2 == {
            "slug_history_inserted": 0,
            "v2_projects_inserted": 0,
            "aliases_registered": 0,
            "deploy_links_inserted": 0,
        }

        # 3. Pre-linked v2 project created via create_project(..., legacy_project_id=2)
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (2, 'Custom UID Project', 'custom-uid-slug', 'research', '2026-02-01 00:00:00', '2026-02-01 00:00:00')
            """
        )
        custom = create_project(
            conn,
            name="Custom UID Project",
            lifecycle_state="research",
            legacy_project_id=2,
            created_at_utc="2026-02-05T00:00:00.000Z",
        )
        custom_uid = custom["project_uid"]
        c3 = sync_legacy_backfill(conn)
        assert c3 == {
            "slug_history_inserted": 1,
            "v2_projects_inserted": 0,
            "aliases_registered": 1,  # legacy_slug registered; legacy_project_id retained
            "deploy_links_inserted": 0,
        }
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2") == custom_uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-uid-slug") == custom_uid

        # Rename custom UID project and verify repeat sync retains custom_uid and full history
        record_project_slug_rename(conn, 2, "custom-uid-renamed", changed_at="2026-06-01T00:00:00.000Z")
        c4 = sync_legacy_backfill(conn)
        assert c4 == {
            "slug_history_inserted": 0,
            "v2_projects_inserted": 0,
            "aliases_registered": 0,
            "deploy_links_inserted": 0,
        }
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2") == custom_uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-uid-renamed") == custom_uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="custom-uid-slug", at_utc="2026-05-01T00:00:00.000Z") == custom_uid
