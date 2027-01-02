"""
tests/v2/test_rialu_001_r3_backfill_idempotency.py — RIALU-001-R3 G0–G2 post-rename
backfill idempotency, history integrity, atomicity, and concurrency tests.

Frozen in G0 against unchanged W5 baseline (8a93f5e0 / 8b9fc59c) before
implementing G1 fixes in v2_records/schema.py, then qualified in G2.

Covers:
- Explicit opt-in boundary (default 23 v1 tables vs opt-in 51 tables) and all 6 pinned checksums
- Never-renamed initial import and repeated init_db / apply_v2_migrations (sync=True vs False)
- Repeated backfill after single and multiple renames with exact half-open [from, to) boundaries
- Current and historical alias/slug resolution after repeated syncs
- Slug reuse across projects and re-acquisition by original holder
- Mixed UTC precision (seconds, ms, us), timezone offsets (+02:00, -05:00, +05:30, Z, space),
  and non-ASCII project names & legacy slugs without rewriting historical stored rows
- New legacy project inserted before repeat sync alongside renamed projects, stable project IDs,
  and immutable prior v2_decisions / v2_decision_revisions / v2_deploy_links
- Fail-closed rejection of corrupt, missing, divergent, closed-only, gapped, or ambiguous history
  (no blind skip, no backdating, no silent interval inference/repair)
- All-or-nothing atomic rollback on mid-sync corruption or injected SQLite mid-write trigger ABORT
- Concurrent repeat backfill execution (apply_v2_migrations and direct sync_legacy_backfill)
- Disposable rollback preserving v1 originals and table counts
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import shutil
import sqlite3
import threading
from pathlib import Path

import pytest

import db as db_mod
from slugs import (
    SlugAmbiguityError,
    SlugHistoryCorruptionError,
    backfill_project_slug_history,
    project_for_slug,
    record_project_slug_rename,
)
from v2_records import (
    V1_ACTIVE_TABLES,
    V1_BASELINE_VERSION,
    V2_MIGRATIONS,
    append_decision_revision,
    create_decision_register,
    get_applied_migrations,
    resolve_alias,
    rollback_v2_migrations,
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
from v2_records.schema import v1_baseline_checksum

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
            dict(r)
            for r in conn.execute(
                "SELECT * FROM v2_projects ORDER BY legacy_project_id ASC, project_uid ASC"
            ).fetchall()
        ],
        "project_slug_history": [
            dict(r)
            for r in conn.execute(
                "SELECT project_id, slug, from_ts, to_ts FROM project_slug_history ORDER BY id ASC"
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


def _init_project_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    projects: list[tuple[int, str, str, str]],
) -> Path:
    """Create a disposable v1 DB seeded with (id, name, slug, created_at) rows and opt in to v2."""
    db_path = tmp_path / filename
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)
    with db_mod.db() as conn:
        for pid, name, slug, created_at in projects:
            conn.execute(
                """
                INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
                VALUES (?, ?, ?, 'development', ?, ?, ?)
                """,
                (pid, name, slug, created_at, created_at, created_at),
            )
    db_mod.init_db(include_v2=True)
    return db_path


# ── 1. Control: Explicit Opt-In, Never-Renamed Initial Import & 6 Checksums ──


def test_r3_control_never_renamed_initial_import_opt_in_table_counts_and_six_checksums(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Positive control: default 23 v1 tables, explicit opt-in 51 tables, 6 checksums, never-renamed repeat sync."""
    assert v1_baseline_checksum(db_mod.MIGRATIONS) == PINNED_MIGRATION_CHECKSUMS[V1_BASELINE_VERSION]
    for mig in V2_MIGRATIONS:
        assert mig.checksum == PINNED_MIGRATION_CHECKSUMS[mig.version]

    db_path = tmp_path / "r3_control.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db()
    assert _list_user_tables(db_path) == set(V1_ACTIVE_TABLES)
    assert len(V1_ACTIVE_TABLES) == 23

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (10, 'Synth Never Renamed', 'synth-steady', 'development',
                    '2026-01-05 09:00:00', '2026-01-05 09:00:00', '2026-01-05 09:00:00')
            """
        )

    db_mod.init_db(include_v2=True)
    assert len(_list_user_tables(db_path)) == 51

    with db_mod.db() as conn:
        snap1 = _snapshot_alias_and_slug_tables(conn)
        applied = {r["version"]: r["checksum"] for r in get_applied_migrations(conn)}
        assert applied == PINNED_MIGRATION_CHECKSUMS
        assert verify_schema_integrity(conn)["ok"] is True

    # Repeat sync with sync=False and sync=True and init_db(include_v2=True)
    res_false = apply_v2_migrations(
        str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=False
    )
    assert res_false["applied"] == []
    assert len(res_false["already_applied"]) == 5
    assert res_false["backfill"] == {}

    res_true = apply_v2_migrations(
        str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True
    )
    assert res_true["applied"] == []
    assert res_true["backfill"]["v2_projects_inserted"] == 0
    assert res_true["backfill"]["slug_history_inserted"] == 0

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == snap1
        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="10")
        assert uid is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="synth-steady") == uid
        assert project_for_slug(conn, "synth-steady") == 10


# ── 2. Single & Multiple Renames + Exact Half-Open Boundaries ────────────────


def test_r3_repeat_backfill_after_single_and_multiple_renames_with_exact_half_open_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Repeated opt-in/backfill after 1 and multiple renames is idempotent with exact [from, to) boundaries."""
    db_path = _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_multi_rename.db",
        [(11, "Synth Multi Rename", "slug-v1", "2026-01-01 00:00:00")],
    )

    with db_mod.db() as conn:
        uid_initial = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="11")
        assert uid_initial is not None
        orig_narr = conn.execute("SELECT narrative_written_at FROM projects WHERE id = 11").fetchone()[0]

        # Rename #1: slug-v1 -> slug-v2
        record_project_slug_rename(conn, 11, "slug-v2", changed_at="2026-03-01T00:00:00.000Z")
        snap_after_r1 = _snapshot_alias_and_slug_tables(conn)

    # Repeat backfill via all entry points after 1 rename
    with db_mod.db() as conn:
        sync_r1 = sync_legacy_backfill(conn)
        assert sync_r1["slug_history_inserted"] == 0
        assert sync_r1["v2_projects_inserted"] == 0
        assert sync_r1["aliases_registered"] == 0  # owner-adopted net-new project alias semantics (RIALU-001-R4)
        assert _snapshot_alias_and_slug_tables(conn) == snap_after_r1

    db_mod.init_db(include_v2=True)
    res_false = apply_v2_migrations(
        str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=False
    )
    assert res_false["applied"] == []
    res_true = apply_v2_migrations(
        str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True
    )
    assert res_true["applied"] == []
    assert res_true["backfill"]["v2_projects_inserted"] == 0

    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == snap_after_r1

        # Rename #2 and #3: slug-v2 -> slug-v3 -> slug-v4
        record_project_slug_rename(conn, 11, "slug-v3", changed_at="2026-05-01T12:00:00.000500Z")
        record_project_slug_rename(conn, 11, "slug-v4", changed_at="2026-07-01T18:30:00.001Z")
        snap_after_r3 = _snapshot_alias_and_slug_tables(conn)

    # Repeat opt-in and direct backfill twice after 3 renames
    db_mod.init_db(include_v2=True)
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        sync_r3 = sync_legacy_backfill(conn)
        assert sync_r3["slug_history_inserted"] == 0
        assert sync_r3["v2_projects_inserted"] == 0
        assert sync_r3["aliases_registered"] == 0  # owner-adopted net-new project alias semantics (RIALU-001-R4)
        assert _snapshot_alias_and_slug_tables(conn) == snap_after_r3

        # Stable project identity & v1 metadata preserved
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="11") == uid_initial
        assert conn.execute("SELECT narrative_written_at FROM projects WHERE id = 11").fetchone()[0] == orig_narr
        assert conn.execute("SELECT COUNT(*) FROM v2_projects WHERE legacy_project_id = 11").fetchone()[0] == 1
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
                (uid_initial,),
            ).fetchone()[0]
            == 4
        )

        # Exact half-open [from, to) boundary verification across all 4 slugs
        # [2026-01-01T00:00:00Z, 2026-03-01T00:00:00Z) -> slug-v1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1", at_utc="2026-01-01T00:00:00.000000Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1", at_utc="2026-02-28T23:59:59.999999Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1", at_utc="2026-03-01T00:00:00.000000Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1") is None
        assert resolve_alias_detail(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v1").status == "expired"

        # [2026-03-01T00:00:00Z, 2026-05-01T12:00:00.000500Z) -> slug-v2
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v2", at_utc="2026-03-01T00:00:00.000000Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v2", at_utc="2026-05-01T12:00:00.000499Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v2", at_utc="2026-05-01T12:00:00.000500Z") is None
        assert project_for_slug(conn, "slug-v2", at="2026-05-01T12:00:00.000499Z") == 11
        assert project_for_slug(conn, "slug-v2", at="2026-05-01T12:00:00.000500Z") is None

        # [2026-05-01T12:00:00.000500Z, 2026-07-01T18:30:00.001Z) -> slug-v3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v3", at_utc="2026-05-01T12:00:00.000500Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v3", at_utc="2026-07-01T18:30:00.000999Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v3", at_utc="2026-07-01T18:30:00.001000Z") is None

        # [2026-07-01T18:30:00.001Z, None) -> slug-v4 (active)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v4", at_utc="2026-07-01T18:30:00.000999Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v4", at_utc="2026-07-01T18:30:00.001000Z") == uid_initial
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="slug-v4") == uid_initial
        assert project_for_slug(conn, "slug-v4") == 11


# ── 3. Slug Reuse & Re-Acquisition Across Projects ───────────────────────────


def test_r3_slug_reuse_and_reacquisition_across_projects_on_repeat_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Slug handoff between projects and later re-acquisition by original holder survive repeat syncs."""
    _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_reuse_reacquire.db",
        [
            (49, "Geall Alpha", "geall", "2026-01-01 00:00:00"),
            (130, "Geall Beta", "geall-beta", "2026-01-01 00:00:00"),
        ],
    )

    with db_mod.db() as conn:
        uid_49 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="49")
        uid_130 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="130")
        assert uid_49 is not None and uid_130 is not None and uid_49 != uid_130

        # Exact boundary handoff: 49 releases 'geall' at t1, 130 acquires 'geall' at exact t1
        t1 = "2026-03-01T12:00:00.000Z"
        record_project_slug_rename(conn, 49, "geall-watchdog", changed_at=t1)
        record_project_slug_rename(conn, 130, "geall", changed_at=t1)

    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        # 130 releases 'geall' at t2; gap [t2, t3); 49 re-acquires 'geall' at t3
        t2 = "2026-05-01T12:00:00.000Z"
        t3 = "2026-06-01T12:00:00.000Z"
        record_project_slug_rename(conn, 130, "geall-norms", changed_at=t2)
        record_project_slug_rename(conn, 49, "geall", changed_at=t3)
        snap = _snapshot_alias_and_slug_tables(conn)

    # Repeat opt-in and direct sync must preserve exact multi-holder + re-acquisition timeline
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == snap

        # Verify every temporal window for 'geall'
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-02-15T00:00:00Z") == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-03-01T11:59:59.999999Z") == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t1) == uid_130
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-05-01T11:59:59.999999Z") == uid_130
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t2) is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-05-15T00:00:00Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t3) == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall") == uid_49

        assert project_for_slug(conn, "geall", at="2026-02-15T00:00:00Z") == 49
        assert project_for_slug(conn, "geall", at=t1) == 130
        assert project_for_slug(conn, "geall", at="2026-05-15T00:00:00Z") is None
        assert project_for_slug(conn, "geall", at=t3) == 49
        assert project_for_slug(conn, "geall") == 49
        assert project_for_slug(conn, "geall-norms") == 130
        assert project_for_slug(conn, "geall-watchdog") is None
        assert project_for_slug(conn, "geall-watchdog", at="2026-04-01T00:00:00Z") == 49


# ── 4. Mixed UTC Precision, Timezone Offsets & Non-ASCII Names/Slugs ─────────


def test_r3_mixed_precision_timezones_and_non_ascii_names_and_slugs_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Mixed UTC precision/offsets and non-ASCII names/slugs survive repeat sync without historic rewrite."""
    _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_mixed_non_ascii.db",
        [
            (201, "Dréacht Café α", "dréacht-café", "2026-01-10T10:00:00.000123+02:00"),
            (202, "Naïve Łódź β", "naïve-łódź", "2026-02-01 08:00:00"),
        ],
    )

    with db_mod.db() as conn:
        uid_201 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="201")
        uid_202 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="202")
        assert uid_201 is not None and uid_202 is not None

        # Rename 201 from non-ASCII legacy slug to ASCII slug using non-UTC offset with microseconds
        record_project_slug_rename(conn, 201, "dreacht-cafe", changed_at="2026-04-15T14:30:00.000789+05:30")

        # Simulate preexisting mixed-format equivalent spellings stored in history tables
        # (2026-01-10T08:00:00.000123Z == 2026-01-10T03:00:00.000123-05:00;
        #  2026-04-15T09:00:00.000789Z == 2026-04-15T11:00:00.000789+02:00)
        conn.execute(
            """
            UPDATE project_slug_history
            SET from_ts = '2026-01-10T03:00:00.000123-05:00',
                to_ts   = '2026-04-15T11:00:00.000789+02:00'
            WHERE project_id = 201 AND slug = 'dréacht-café'
            """
        )
        conn.execute(
            """
            UPDATE project_slug_history
            SET from_ts = '2026-04-15T04:00:00.000789-05:00'
            WHERE project_id = 201 AND slug = 'dreacht-cafe'
            """
        )
        # Keep 202 un-renamed with SQLite space format in project_slug_history
        conn.execute(
            "UPDATE project_slug_history SET from_ts = '2026-02-01 08:00:00' WHERE project_id = 202"
        )
        snap = _snapshot_alias_and_slug_tables(conn)

    # Repeat opt-in & sync must accept semantically equivalent mixed formats WITHOUT rewriting stored rows
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == snap

        # Verify raw mixed strings were NOT rewritten
        raw_201 = conn.execute(
            "SELECT from_ts, to_ts FROM project_slug_history WHERE project_id = 201 AND slug = 'dréacht-café'"
        ).fetchone()
        assert raw_201["from_ts"] == "2026-01-10T03:00:00.000123-05:00"
        assert raw_201["to_ts"] == "2026-04-15T11:00:00.000789+02:00"

        # Non-ASCII names and un-renamed non-ASCII slug untouched
        p201 = conn.execute("SELECT name, slug FROM projects WHERE id = 201").fetchone()
        p202 = conn.execute("SELECT name, slug FROM projects WHERE id = 202").fetchone()
        assert dict(p201) == {"name": "Dréacht Café α", "slug": "dreacht-cafe"}
        assert dict(p202) == {"name": "Naïve Łódź β", "slug": "naïve-łódź"}

        # Microsecond boundary check (09:00:00.000789Z)
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café", at_utc="2026-04-15T09:00:00.000788Z") == uid_201
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café", at_utc="2026-04-15T09:00:00.000789Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dreacht-cafe", at_utc="2026-04-15T09:00:00.000789Z") == uid_201
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="naïve-łódź") == uid_202


# ── 5. New Legacy Project on Repeat Sync + Immutable Decisions & Deploy Links ─


def test_r3_new_legacy_project_on_repeat_sync_preserves_stable_ids_decisions_and_deploy_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Adding new legacy projects (including post-release slug reuse) preserves prior IDs, decisions, and deploy links."""
    db_path = tmp_path / "r3_new_legacy_repeat.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (1, 'Synth Core Service', 'core-svc', 'development',
                    '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO deploy_history (id, service_name, platform, result, commit_hash, deployed_at)
            VALUES (501, 'core-svc', 'fly.io', 'success', 'aaa1111', '2026-01-15 10:00:00')
            """
        )

    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        uid_1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        assert uid_1 is not None
        # Attach DEC-001 decision + proposal revision scoped to stable project_uid
        dec = create_decision_register(
            conn,
            decision_key="synth.r3.core.budget",
            scope="project",
            subject="Core service budget",
            project_uid=uid_1,
        )
        rev = append_decision_revision(
            conn,
            decision_key="synth.r3.core.budget",
            value={"limit_gbp": 25},
            value_type="object",
            state="proposal",
            idempotency_key="r3-dec-prop-1",
            effective_from_utc="2026-01-20T00:00:00.000Z",
        )
        rev_row_before = dict(
            conn.execute(
                "SELECT * FROM v2_decision_revisions WHERE revision_uid = ?",
                (rev["revision_uid"],),
            ).fetchone()
        )
        deploy_link_before = dict(
            conn.execute("SELECT * FROM v2_deploy_links WHERE legacy_deploy_history_id = 501").fetchone()
        )
        assert deploy_link_before["project_uid"] == uid_1

        # Rename Project 1: core-svc -> core-svc-v2
        record_project_slug_rename(conn, 1, "core-svc-v2", changed_at="2026-03-01T00:00:00.000Z")

        # Insert two brand-new legacy projects:
        # - Project 2 with fresh slug
        # - Project 3 reusing retired slug 'core-svc' created AFTER Project 1 released it
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES
                (2, 'Synth Fresh Project', 'fresh-proj', 'research',
                 '2026-04-01 00:00:00', '2026-04-01 00:00:00', '2026-04-01 00:00:00'),
                (3, 'Synth Reused Core', 'core-svc', 'development',
                 '2026-04-15 00:00:00', '2026-04-15 00:00:00', '2026-04-15 00:00:00')
            """
        )

    # Repeat opt-in backfill must import Projects 2 & 3 while preserving Project 1 history, decisions, deploy links
    db_mod.init_db(include_v2=True)
    # And a second repeat must be a pure idempotent no-op
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        uid_1_after = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        uid_2 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="2")
        uid_3 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="3")
        assert uid_1_after == uid_1
        assert uid_2 is not None and uid_3 is not None
        assert len({uid_1, uid_2, uid_3}) == 3

        # Prior decision, revision, and deployment link remain immutable and bound to uid_1
        dec_after = dict(conn.execute("SELECT * FROM v2_decisions WHERE decision_uid = ?", (dec["decision_uid"],)).fetchone())
        rev_after = dict(conn.execute("SELECT * FROM v2_decision_revisions WHERE revision_uid = ?", (rev["revision_uid"],)).fetchone())
        deploy_link_after = dict(
            conn.execute("SELECT * FROM v2_deploy_links WHERE legacy_deploy_history_id = 501").fetchone()
        )
        assert dec_after["project_uid"] == uid_1
        assert rev_after == rev_row_before
        assert deploy_link_after == deploy_link_before
        assert conn.execute("SELECT COUNT(*) FROM v2_deploy_links").fetchone()[0] == 1

        # Temporal resolution across original + reused + new slugs
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-svc", at_utc="2026-02-01T00:00:00Z") == uid_1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-svc", at_utc="2026-03-15T00:00:00Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-svc", at_utc="2026-04-15T00:00:00Z") == uid_3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-svc") == uid_3
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="core-svc-v2") == uid_1
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="fresh-proj") == uid_2


# ── 6. Fail-Closed Corruption / Missing / Ambiguous / Divergent Timeline ─────


@pytest.mark.parametrize(
    "scenario",
    [
        "direct_v1_slug_drift",
        "closed_only_alias_no_open",
        "divergent_boundary_timestamp",
        "missing_alias_row_after_rename",
        "absent_aliases_with_renamed_slug_history",
        "missing_initial_interval_both_tables",
        "internal_gap_in_project_timeline",
        "malformed_alias_timestamp",
        "inverted_slug_history_interval",
        "overlapping_duplicate_alias_same_project",
        "two_simultaneous_open_slugs_same_project",
        "conflicting_legacy_project_id_mapping",
        "orphaned_aliases_without_v2_project",
        "backdated_new_project_overlapping_retired_slug",
    ],
)
def test_r3_fail_closed_on_corrupt_missing_divergent_or_ambiguous_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, scenario: str
):
    """sync_legacy_backfill never blindly skips or silently repairs inconsistent/corrupt history."""
    _init_project_db(
        tmp_path,
        monkeypatch,
        f"r3_corrupt_{scenario}.db",
        [(1, "Synth Integrity Target", "orig-slug", "2026-01-01 00:00:00")],
    )

    with db_mod.db() as conn:
        uid_1 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="1")
        assert uid_1 is not None
        record_project_slug_rename(conn, 1, "renamed-slug", changed_at="2026-06-01T00:00:00.000Z")

        if scenario == "direct_v1_slug_drift":
            # Out-of-band v1 mutation bypassing record_project_slug_rename
            conn.execute("UPDATE projects SET slug = 'drifted-slug' WHERE id = 1")
            expected_exc = (SlugHistoryCorruptionError, AliasHistoryCorruptionError)

        elif scenario == "closed_only_alias_no_open":
            # Close the open legacy_slug alias leaving zero active aliases
            conn.execute(
                """
                UPDATE v2_entity_aliases SET valid_to_utc = '2026-07-01T00:00:00.000Z'
                WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'renamed-slug'
                """,
                (uid_1,),
            )
            expected_exc = (AliasHistoryCorruptionError,)

        elif scenario == "divergent_boundary_timestamp":
            # project_slug_history says 06-01, v2_entity_aliases says 06-02
            conn.execute(
                """
                UPDATE v2_entity_aliases SET valid_to_utc = '2026-06-02T00:00:00.000Z'
                WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'
                """,
                (uid_1,),
            )
            conn.execute(
                """
                UPDATE v2_entity_aliases SET valid_from_utc = '2026-06-02T00:00:00.000Z'
                WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'renamed-slug'
                """,
                (uid_1,),
            )
            expected_exc = (AliasHistoryCorruptionError,)

        elif scenario == "missing_alias_row_after_rename":
            # Delete historical alias row so v2_entity_aliases is missing [01-01, 06-01)
            conn.execute(
                """
                DELETE FROM v2_entity_aliases
                WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'
                """,
                (uid_1,),
            )
            expected_exc = (AliasHistoryCorruptionError,)

        elif scenario == "absent_aliases_with_renamed_slug_history":
            # Delete ALL legacy_slug aliases while project_slug_history retains rename timeline
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug'",
                (uid_1,),
            )
            expected_exc = (AliasHistoryCorruptionError,)

        elif scenario == "missing_initial_interval_both_tables":
            # Delete initial [01-01, 06-01) row from BOTH tables while projects.created_at is 01-01
            conn.execute("DELETE FROM project_slug_history WHERE project_id = 1 AND slug = 'orig-slug'")
            conn.execute(
                "DELETE FROM v2_entity_aliases WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'",
                (uid_1,),
            )
            expected_exc = (SlugHistoryCorruptionError, AliasHistoryCorruptionError)

        elif scenario == "internal_gap_in_project_timeline":
            # Unexplained gap [2026-05-01, 2026-06-01) in both tables
            conn.execute(
                "UPDATE project_slug_history SET to_ts = '2026-05-01T00:00:00.000Z' WHERE project_id = 1 AND slug = 'orig-slug'"
            )
            conn.execute(
                """
                UPDATE v2_entity_aliases SET valid_to_utc = '2026-05-01T00:00:00.000Z'
                WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'orig-slug'
                """,
                (uid_1,),
            )
            expected_exc = (SlugHistoryCorruptionError, AliasHistoryCorruptionError)

        elif scenario == "malformed_alias_timestamp":
            conn.execute(
                """
                UPDATE v2_entity_aliases SET valid_from_utc = 'not-a-utc-ts'
                WHERE entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'renamed-slug'
                """,
                (uid_1,),
            )
            expected_exc = (AliasHistoryCorruptionError,)

        elif scenario == "inverted_slug_history_interval":
            conn.execute(
                "UPDATE project_slug_history SET to_ts = '2025-12-01T00:00:00.000Z' WHERE project_id = 1 AND slug = 'orig-slug'"
            )
            expected_exc = (SlugHistoryCorruptionError,)

        elif scenario == "overlapping_duplicate_alias_same_project":
            # Mixed-format PK bypass duplicate open alias
            conn.execute(
                """
                INSERT INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'renamed-slug', '2026-06-01T00:00:00Z', NULL)
                """,
                (uid_1,),
            )
            expected_exc = (AliasAmbiguityError,)

        elif scenario == "two_simultaneous_open_slugs_same_project":
            conn.execute(
                """
                INSERT INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', 'second-open-slug', '2026-06-01T00:00:00.000Z', NULL)
                """,
                (uid_1,),
            )
            expected_exc = (AliasAmbiguityError,)

        elif scenario == "conflicting_legacy_project_id_mapping":
            # Point legacy_project_id '1' at a foreign entity
            conn.execute(
                """
                UPDATE v2_entity_aliases SET entity_id = 'prj_foreign_conflict'
                WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND alias_value = '1'
                """
            )
            expected_exc = (AliasConflictError, AliasHistoryCorruptionError)

        elif scenario == "orphaned_aliases_without_v2_project":
            # Delete v2_projects row while leaving legacy_slug aliases behind
            conn.execute("DELETE FROM v2_projects WHERE legacy_project_id = 1")
            expected_exc = (AliasHistoryCorruptionError,)

        elif scenario == "backdated_new_project_overlapping_retired_slug":
            # New legacy project 2 claims retired 'orig-slug' starting inside Project 1's [01-01, 06-01) window
            conn.execute(
                """
                INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
                VALUES (2, 'Backdated Thief', 'orig-slug', 'development',
                        '2026-03-01 00:00:00', '2026-03-01 00:00:00', '2026-03-01 00:00:00')
                """
            )
            expected_exc = (SlugAmbiguityError, AliasConflictError, AliasAmbiguityError)

        else:  # pragma: no cover
            raise AssertionError(f"Unhandled scenario: {scenario}")

        before_snap = _snapshot_alias_and_slug_tables(conn)

    # Both direct sync_legacy_backfill and init_db(include_v2=True) must fail closed with zero mutation
    with db_mod.db() as conn:
        with pytest.raises(expected_exc):
            sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == before_snap

    with pytest.raises(expected_exc):
        db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == before_snap


# ── 7. Atomic Rollback on Mid-Sync Corruption & Injected Mid-Write Failure ───


def test_r3_atomic_rollback_on_mid_write_injected_failure_and_mid_sync_corruption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Mid-sync corruption or injected SQLite ABORT rolls back ALL earlier project writes atomically."""
    # Part A: Project 1 valid renamed, Project 2 brand-new v1 row, Project 3 corrupted -> Project 2 rolled back
    _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_atomic_corrupt.db",
        [
            (1, "Synth P1 Valid", "p1-old", "2026-01-01 00:00:00"),
            (3, "Synth P3 Corrupt", "p3-orig", "2026-01-01 00:00:00"),
        ],
    )
    with db_mod.db() as conn:
        record_project_slug_rename(conn, 1, "p1-new", changed_at="2026-03-01T00:00:00.000Z")
        # Insert brand-new legacy Project 2 (ordered BEFORE Project 3 in SELECT ... ORDER BY id ASC)
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (2, 'Synth P2 Uncommitted', 'p2-fresh', 'development',
                    '2026-04-01 00:00:00', '2026-04-01 00:00:00', '2026-04-01 00:00:00')
            """
        )
        # Corrupt Project 3 after initial backfill
        conn.execute("UPDATE projects SET slug = 'p3-untracked-drift' WHERE id = 3")
        pre_corrupt_snap = _snapshot_alias_and_slug_tables(conn)

    # Even if caller catches the error inside an open connection, savepoint must roll back Project 2 completely
    with db_mod.db() as conn:
        with pytest.raises((SlugHistoryCorruptionError, AliasHistoryCorruptionError)):
            sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == pre_corrupt_snap
        assert conn.execute("SELECT 1 FROM v2_projects WHERE legacy_project_id = 2").fetchone() is None
        assert conn.execute("SELECT 1 FROM project_slug_history WHERE project_id = 2").fetchone() is None

    # Part B: Injected mid-write SQLite trigger ABORT on Project 3 rolls back Project 2 atomically
    _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_atomic_trigger.db",
        [(1, "Synth P1 Trigger", "t1-old", "2026-01-01 00:00:00")],
    )
    with db_mod.db() as conn:
        record_project_slug_rename(conn, 1, "t1-new", changed_at="2026-03-01T00:00:00.000Z")
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES
                (2, 'Synth P2 MidWrite', 't2-fresh', 'development',
                 '2026-04-01 00:00:00', '2026-04-01 00:00:00', '2026-04-01 00:00:00'),
                (3, 'Synth P3 Boom', 't3-boom', 'development',
                 '2026-04-02 00:00:00', '2026-04-02 00:00:00', '2026-04-02 00:00:00')
            """
        )
        conn.execute(
            """
            CREATE TRIGGER trg_inject_mid_write_fail
            BEFORE INSERT ON v2_entity_aliases
            WHEN NEW.alias_value = 't3-boom'
            BEGIN
                SELECT RAISE(ABORT, 'injected mid-write backfill failure');
            END
            """
        )
        pre_trigger_snap = _snapshot_alias_and_slug_tables(conn)

    with db_mod.db() as conn:
        with pytest.raises(sqlite3.IntegrityError, match="injected mid-write backfill failure"):
            sync_legacy_backfill(conn)
        assert _snapshot_alias_and_slug_tables(conn) == pre_trigger_snap

    with pytest.raises(sqlite3.IntegrityError, match="injected mid-write backfill failure"):
        db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        assert _snapshot_alias_and_slug_tables(conn) == pre_trigger_snap
        # Once trigger is removed, retry succeeds cleanly for both Project 2 and Project 3
        conn.execute("DROP TRIGGER trg_inject_mid_write_fail")

    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="t1-new") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="t2-fresh") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="t3-boom") is not None


# ── 8. Concurrent Repeat Backfill Calls ──────────────────────────────────────


def test_r3_concurrent_repeat_backfill_after_renames_and_new_legacy_projects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Concurrent apply_v2_migrations and direct sync_legacy_backfill calls serialize cleanly after renames."""
    db_path = _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_concurrent_backfill.db",
        [
            (1, "Synth Race One", "race-one-a", "2026-01-01 00:00:00"),
            (2, "Synth Race Two", "race-two-a", "2026-01-01 00:00:00"),
        ],
    )

    with db_mod.db() as conn:
        record_project_slug_rename(conn, 1, "race-one-b", changed_at="2026-02-01T00:00:00.000Z")
        record_project_slug_rename(conn, 1, "race-one-c", changed_at="2026-03-01T00:00:00.000Z")
        record_project_slug_rename(conn, 2, "race-one-a", changed_at="2026-02-15T00:00:00.000Z")
        # Add brand-new legacy project right before concurrent wave #1
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (3, 'Synth Race Three', 'race-three', 'development',
                    '2026-04-01 00:00:00', '2026-04-01 00:00:00', '2026-04-01 00:00:00')
            """
        )

    # Wave 1: 4 concurrent apply_v2_migrations(..., run_backfill_sync=True) calls
    barrier1 = threading.Barrier(4)

    def _run_apply(_idx: int) -> dict:
        barrier1.wait(timeout=5.0)
        return apply_v2_migrations(
            str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=True
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results1 = [f.result() for f in [pool.submit(_run_apply, i) for i in range(4)]]

    assert sum(r["backfill"]["v2_projects_inserted"] for r in results1) == 1
    assert sum(r["backfill"]["slug_history_inserted"] for r in results1) == 1

    # Add another legacy project right before concurrent wave #2 (direct sync_legacy_backfill)
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at, narrative_written_at)
            VALUES (4, 'Synth Race Four', 'race-four', 'development',
                    '2026-04-02 00:00:00', '2026-04-02 00:00:00', '2026-04-02 00:00:00')
            """
        )

    barrier2 = threading.Barrier(4)

    def _run_direct(_idx: int) -> dict[str, int]:
        conn_w = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
        conn_w.row_factory = sqlite3.Row
        conn_w.execute("PRAGMA busy_timeout=15000")
        conn_w.execute("PRAGMA foreign_keys=ON")
        try:
            barrier2.wait(timeout=5.0)
            return sync_legacy_backfill(conn_w)
        finally:
            conn_w.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results2 = [f.result() for f in [pool.submit(_run_direct, i) for i in range(4)]]

    assert sum(r["v2_projects_inserted"] for r in results2) == 1
    assert sum(r["slug_history_inserted"] for r in results2) == 1

    with db_mod.db() as conn:
        assert verify_schema_integrity(conn)["ok"] is True
        assert conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0] == 4
        # Project 1: 3 slugs, Project 2: 2 slugs, Project 3: 1 slug, Project 4: 1 slug -> 7 total
        assert conn.execute("SELECT COUNT(*) FROM project_slug_history").fetchone()[0] == 7
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM v2_entity_aliases WHERE alias_kind = 'legacy_slug'"
            ).fetchone()[0]
            == 7
        )
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-one-c") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-one-a") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-three") is not None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="race-four") is not None


# ── 9. Checksums, Table Counts & Clean Rollback After Post-Rename Sync ───────


def test_r3_preserves_checksums_and_clean_rollback_after_post_rename_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Post-rename repeat sync preserves all 6 checksums, 51 tables, and clean disposable rollback."""
    db_path = _init_project_db(
        tmp_path,
        monkeypatch,
        "r3_rollback_post_rename.db",
        [(7, "Synth Rollback Post Rename", "rb-old", "2026-01-01 00:00:00")],
    )
    with db_mod.db() as conn:
        record_project_slug_rename(conn, 7, "rb-new", changed_at="2026-04-01T00:00:00.000Z")

    db_mod.init_db(include_v2=True)
    assert len(_list_user_tables(db_path)) == 51
    with db_mod.db() as conn:
        applied = {r["version"]: r["checksum"] for r in get_applied_migrations(conn)}
        assert applied == PINNED_MIGRATION_CHECKSUMS
        assert verify_schema_integrity(conn)["ok"] is True

    rb_copy = tmp_path / "r3_rb_copy.db"
    shutil.copy2(db_path, rb_copy)
    rb = rollback_v2_migrations(str(rb_copy), reason="r3_post_rename_rollback")
    assert rb["rolled_back"] == [m.version for m in reversed(V2_MIGRATIONS)]
    assert rb["foreign_key_violations"] == []

    post_tables = _list_user_tables(rb_copy)
    assert set(V1_ACTIVE_TABLES).issubset(post_tables)
    assert not any(t.startswith("v2_") for t in post_tables)
    assert "project_slug_history" not in post_tables

    monkeypatch.setenv("RIALU_DB", str(rb_copy))
    db_mod.init_db()  # ordinary startup stays v1-only
    assert not any(t.startswith("v2_") for t in _list_user_tables(rb_copy))
    with db_mod.db() as conn:
        row = dict(conn.execute("SELECT id, name, slug FROM projects WHERE id = 7").fetchone())
        assert row == {"id": 7, "name": "Synth Rollback Post Rename", "slug": "rb-new"}
