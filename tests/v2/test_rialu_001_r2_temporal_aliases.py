"""
tests/v2/test_rialu_001_r2_temporal_aliases.py — RIALU-001-R2 G0–G2 temporal alias integrity tests.

Frozen in G0 against unchanged RIALU-001-R1 (ee6bb451 / a8746161) to prove real
invariant violations before implementing G1 fixes, then qualified in G2.

Covers:
- Multiple simultaneous active aliases (different entities and duplicate same-entity rows)
- Overlapping as-of historical intervals (different entities and same-entity duplicates)
- Expired/closed-only aliases (must return None on current lookup, never fall back)
  alongside positive historical query control
- Exact rename boundary with mixed ISO precision (whole seconds, milliseconds, microseconds)
- Timezone-equivalent representations (+02:00, -05:00, +00:00, Z, z, SQLite space format)
- Preexisting mixed-format stored rows without destructive migration
- Alias reuse (immediate boundary handoff, gapped reuse, re-acquisition) and legacy numeric IDs
- Future-dated validity vs current open mapping vs historical lookup vs absence
- Malformed timestamps, inverted/zero-width intervals, corrupted history (no guessed time)
- Idempotent semantic retry vs conflicting registration/rename
- Concurrent registration and rename attempts (SQLite serialization)
- Transactional rollback / failed write preserving history
- Preservation of 001-R1 default v1-only startup, explicit opt-in, and all 6 pinned checksums
"""

from __future__ import annotations

import inspect
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

import slugs as slugs_mod
import v2_records.ids as ids_mod
from db import MIGRATIONS, _db_path, db, init_db, init_v1_db
from slugs import (
    SlugAmbiguityError,
    SlugCollisionError,
    SlugError,
    project_for_slug,
    record_project_slug_rename,
)
from v2_records.ids import normalize_utc, register_alias, resolve_alias
from v2_records.migrations import get_applied_migrations, verify_schema_integrity
from v2_records.schema import V1_BASELINE_VERSION, V2_MIGRATIONS, v1_baseline_checksum

PINNED_RIALU_001_CHECKSUMS: dict[str, str] = {
    "v1_baseline_029": "sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810",
    "v2_001_slug_history_and_aliases": "sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425",
    "v2_002_unified_portfolio_and_execution": "sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3",
    "v2_003_events_corrections_outbox": "sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9",
    "v2_004_dec001_decision_seam": "sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636",
    "v2_005_legacy_v1_backfill": "sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6",
}


def _seed_two_projects() -> tuple[str, str]:
    """Create a disposable v1+v2 store with two projects (49 and 130) and return their v2 UIDs."""
    init_v1_db()
    with db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, phase, status, notes, created_at, updated_at, narrative_written_at)
            VALUES
                (49, 'Geall (watchdog)', 'geall', 'phase-1', 'development', 'watchdog',
                 '2026-06-01 10:00:00', '2026-06-01 10:00:00', '2026-06-01 10:00:00'),
                (130, 'Geall (norms)', 'geall-norms', 'research', 'research', 'norms',
                 '2026-10-01 10:00:00', '2026-10-01 10:00:00', '2026-10-01 10:00:00'),
                (201, 'Dréacht', 'dréacht', 'draft', 'experimental-legacy', 'diacritic',
                 '2026-07-01 09:00:00', '2026-07-01 09:00:00', '2026-07-01 09:00:00')
            """
        )
    init_db(include_v2=True)
    with db() as conn:
        uid_49 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=49)
        uid_130 = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=130)
        assert uid_49 is not None and uid_130 is not None
        return uid_49, uid_130


def _assert_raises_typed(module, exc_name: str, fn, *args, **kwargs):
    """Assert fn(*args, **kwargs) raises module.<exc_name>; on pre-fix code report actual failure."""
    exc_cls = getattr(module, exc_name, None)
    if exc_cls is None:
        try:
            got = fn(*args, **kwargs)
        except Exception as err:
            pytest.fail(
                f"Expected {module.__name__}.{exc_name}, but class is missing and call raised "
                f"{type(err).__name__}: {err}"
            )
        pytest.fail(
            f"Invariant violation: expected {module.__name__}.{exc_name}, but call silently returned {got!r}"
        )
    with pytest.raises(exc_cls):
        fn(*args, **kwargs)


# ── 1. Positive Historical Query Control ─────────────────────────────────────


def test_r2_control_positive_historical_query_and_legacy_numeric_ids():
    """Positive control: valid non-overlapping historical lookup and legacy numeric ID resolution."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=49) == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=130) == uid_130
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall",
                at_utc="2026-08-15T00:00:00Z",
            )
            == uid_49
        )
        assert project_for_slug(conn, "geall", at="2026-08-15T00:00:00Z") == 49
        assert project_for_slug(conn, "dréacht") == 201


# ── 2. Multiple Simultaneous Active Aliases & Overlapping As-Of Intervals ────


def test_r2_multiple_simultaneous_active_aliases_raise_ambiguity():
    """Multiple open aliases (different entities OR same-entity duplicates) must never silently resolve."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        # Inject second open alias for different entity
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES ('project', ?, 'legacy_slug', 'geall', '2026-10-01T10:00:00.000Z', NULL)
            """,
            (uid_130,),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasAmbiguityError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="geall",
        )
        _assert_raises_typed(
            ids_mod,
            "AliasAmbiguityError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="geall",
            at_utc="2026-11-01T00:00:00Z",
        )

        # Duplicate open rows for the SAME entity (e.g. mixed-format PK bypass) must also raise ambiguity
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES ('project', ?, 'legacy_slug', 'geall-norms', '2026-10-01T10:00:00Z', NULL)
            """,
            (uid_130,),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasAmbiguityError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="geall-norms",
        )

        # Same-entity duplicate open row in project_slug_history must also raise SlugAmbiguityError
        conn.execute(
            """
            INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
            VALUES (130, 'geall-norms', '2026-10-01T10:00:00Z', NULL)
            """
        )
        with pytest.raises(SlugAmbiguityError):
            project_for_slug(conn, "geall-norms")
        with pytest.raises(SlugAmbiguityError):
            project_for_slug(conn, "geall-norms", at="2026-11-01T00:00:00Z")


def test_r2_overlapping_historical_as_of_intervals_raise_ambiguity():
    """Overlapping closed historical intervals must raise explicit ambiguity, never pick latest."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES
                ('project', ?, 'custom_key', 'overlap-key', '2026-01-01T00:00:00.000Z', '2026-03-01T00:00:00.000Z'),
                ('project', ?, 'custom_key', 'overlap-key', '2026-02-01T00:00:00.000Z', '2026-04-01T00:00:00.000Z')
            """,
            (uid_49, uid_130),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasAmbiguityError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="custom_key",
            alias_value="overlap-key",
            at_utc="2026-02-15T12:00:00Z",
        )

        # Same-entity overlapping historical intervals must also be flagged, never collapsed
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES
                ('project', ?, 'custom_key', 'dup-hist', '2026-01-01T00:00:00.000Z', '2026-03-01T00:00:00.000Z'),
                ('project', ?, 'custom_key', 'dup-hist', '2026-01-15T00:00:00.000Z', '2026-02-15T00:00:00.000Z')
            """,
            (uid_49, uid_49),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasAmbiguityError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="custom_key",
            alias_value="dup-hist",
            at_utc="2026-02-01T00:00:00Z",
        )


# ── 3. Closed-Only / Expired Alias Must Not Silently Resolve ─────────────────


def test_r2_closed_only_alias_returns_none_for_current_but_resolves_historically():
    """No current alias + historical closed alias -> current lookup MUST return None, historical succeeds."""
    uid_49, _ = _seed_two_projects()
    with db() as conn:
        record_project_slug_rename(conn, 49, "geall-watchdog", changed_at="2026-11-10T12:00:00Z")

        # Current lookup on retired slug 'geall' MUST return None (never fall back to uid_49!)
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall",
            )
            is None
        )
        assert project_for_slug(conn, "geall") is None

        # Current lookup on new slug MUST return uid_49 / 49
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall-watchdog",
            )
            == uid_49
        )
        assert project_for_slug(conn, "geall-watchdog") == 49

        # Positive historical control: before rename instant, 'geall' STILL resolves to uid_49 / 49
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall",
                at_utc="2026-11-10T11:59:59.999Z",
            )
            == uid_49
        )
        assert project_for_slug(conn, "geall", at="2026-11-10T11:59:59.999Z") == 49


# ── 4. Exact Rename Boundary, Mixed ISO Precision & Timezone Equivalents ─────


def test_r2_exact_rename_boundary_mixed_precision_and_timezones():
    """Half-open [from, to) must hold identically across Z, .000Z, .500Z, .123456Z, SQLite, and offsets."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        # Whole-second rename boundary
        record_project_slug_rename(conn, 49, "geall-watchdog", changed_at="2026-11-10T12:00:00Z")

        # At exact rename instant (in multiple timezone/precision spellings):
        # old slug 'geall' is EXCLUDED ([from, to)), new slug 'geall-watchdog' is INCLUDED
        equivalents = [
            "2026-11-10T12:00:00Z",
            "2026-11-10T12:00:00z",
            "2026-11-10T12:00:00.000Z",
            "2026-11-10T12:00:00.000000Z",
            "2026-11-10 12:00:00",
            "2026-11-10T14:00:00+02:00",
            "2026-11-10T07:00:00-05:00",
            "2026-11-10T12:00:00+0000",
            datetime(2026, 11, 10, 14, 0, 0, tzinfo=timezone(timedelta(hours=2))),
        ]
        for instant in equivalents:
            assert (
                resolve_alias(
                    conn,
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value="geall",
                    at_utc=instant,
                )
                is None
            ), f"old alias leaked at exact close boundary for {instant!r}"
            assert (
                resolve_alias(
                    conn,
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value="geall-watchdog",
                    at_utc=instant,
                )
                == uid_49
            ), f"new alias missed at exact open boundary for {instant!r}"
            assert project_for_slug(conn, "geall", at=instant) is None
            assert project_for_slug(conn, "geall-watchdog", at=instant) == 49

        # Sub-second (millisecond & microsecond) rename boundary precision must be preserved
        record_project_slug_rename(conn, 130, "geall", changed_at="2026-11-10T12:00:00.123456Z")

        # 1 microsecond before reuse -> still in gap (None)
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall",
                at_utc="2026-11-10T12:00:00.123455Z",
            )
            is None
        )
        assert project_for_slug(conn, "geall", at="2026-11-10T12:00:00.123455Z") is None

        # Exact microsecond instant (and +02:00 equivalent) -> resolves to project 130
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall",
                at_utc="2026-11-10T12:00:00.123456Z",
            )
            == uid_130
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="geall",
                at_utc="2026-11-10T14:00:00.123456+02:00",
            )
            == uid_130
        )
        assert project_for_slug(conn, "geall", at="2026-11-10T14:00:00.123456+02:00") == 130


# ── 5. Preexisting Mixed-Format Stored Fixture (No Destructive Migration) ───


def test_r2_preexisting_mixed_format_stored_rows_compare_without_lexical_bugs():
    """Preexisting rows stored in mixed SQLite/ISO/offset/precision formats resolve accurately."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        # Simulate preexisting mixed-format rows written by earlier code or legacy tools
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES
                ('project', ?, 'mixed_alias', 'alpha', '2026-06-01 10:00:00', '2026-11-10T14:00:00+02:00'),
                ('project', ?, 'mixed_alias', 'alpha', '2026-11-10T12:00:00Z', '2026-11-15T12:00:00.5Z'),
                ('project', ?, 'mixed_alias', 'alpha', '2026-11-15T12:00:00.500Z', NULL)
            """,
            (uid_49, uid_130, uid_49),
        )
        # Before first boundary
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="mixed_alias",
                alias_value="alpha",
                at_utc="2026-11-10T11:59:59.999Z",
            )
            == uid_49
        )
        # Exact boundary where +02:00 (14:00+02:00 == 12:00Z) meets 12:00:00Z
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="mixed_alias",
                alias_value="alpha",
                at_utc="2026-11-10T12:00:00.000Z",
            )
            == uid_130
        )
        # Exact boundary where .5Z meets .500Z
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="mixed_alias",
                alias_value="alpha",
                at_utc="2026-11-15T12:00:00.499Z",
            )
            == uid_130
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="mixed_alias",
                alias_value="alpha",
                at_utc="2026-11-15T12:00:00.500Z",
            )
            == uid_49
        )
        # Current open mapping resolves cleanly to uid_49
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="mixed_alias",
                alias_value="alpha",
            )
            == uid_49
        )


# ── 6. Alias Reuse, Immediate Handoff, Re-Acquisition & Stable Legacy IDs ───


def test_r2_alias_reuse_immediate_handoff_reacquisition_and_stable_legacy_ids():
    """Immediate handoff at exact instant T, re-acquisition, and overlap refusal preserve legacy IDs."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        # Project 49 releases 'geall' at T1, Project 130 claims 'geall' at exact same T1
        t1 = "2026-11-10T12:00:00.000Z"
        t2 = "2026-11-12T08:30:00.500Z"
        t3 = "2026-11-15T09:00:00.000Z"

        record_project_slug_rename(conn, 49, "geall-watchdog", changed_at=t1)

        # Attempting to claim 'geall' BEFORE t1 must be refused (would overlap project 49's closed interval)
        with pytest.raises(SlugCollisionError):
            record_project_slug_rename(conn, 130, "geall", changed_at="2026-11-10T11:59:59.999Z")

        # Claiming at exact t1 succeeds cleanly (half-open disjointness)
        record_project_slug_rename(conn, 130, "geall", changed_at=t1)

        # Project 130 later renames away at t2, and Project 49 re-acquires 'geall' at t3
        record_project_slug_rename(conn, 130, "geall-v2", changed_at=t2)
        record_project_slug_rename(conn, 49, "geall", changed_at=t3)

        # Verify full timeline across both project_slug_history and v2_entity_aliases
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-11-10T11:59:59.999Z") == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t1) == uid_130
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t2) is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc=t3) == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall") == uid_49

        assert project_for_slug(conn, "geall", at="2026-11-10T11:59:59.999Z") == 49
        assert project_for_slug(conn, "geall", at=t1) == 130
        assert project_for_slug(conn, "geall", at=t2) is None
        assert project_for_slug(conn, "geall", at=t3) == 49
        assert project_for_slug(conn, "geall") == 49

        # Legacy numeric IDs and non-ASCII project 201 remain untouched
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=49) == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=130) == uid_130
        assert conn.execute("SELECT slug FROM projects WHERE id = 201").fetchone()["slug"] == "dréacht"


# ── 7. Future Validity vs Current Open Mapping vs Historical vs Absence ──────


def test_r2_distinguish_current_open_future_validity_historical_and_absence():
    """Future-dated alias must NOT resolve as current; must distinguish active/future/expired/absent."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_130,
            alias_kind="scheduled_slug",
            alias_value="future-star",
            valid_from_utc="2099-01-01T00:00:00Z",
        )
        conn.execute(
            """
            INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
            VALUES (130, 'future-star', '2099-01-01T00:00:00.000Z', NULL)
            """
        )

        # Current lookup MUST return None (not active yet!)
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="scheduled_slug",
                alias_value="future-star",
            )
            is None
        )
        assert project_for_slug(conn, "future-star") is None

        # As-of lookup before start -> None; at/after start -> resolves to uid_130 / 130
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="scheduled_slug",
                alias_value="future-star",
                at_utc="2098-12-31T23:59:59.999Z",
            )
            is None
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="scheduled_slug",
                alias_value="future-star",
                at_utc="2099-01-01T00:00:00Z",
            )
            == uid_130
        )
        assert project_for_slug(conn, "future-star", at="2099-01-01T00:00:00Z") == 130

        # Structured resolution distinguishes active, future, expired, historical, absent
        assert hasattr(ids_mod, "resolve_alias_detail"), "resolve_alias_detail helper missing"
        active_res = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall"
        )
        assert active_res.status == "active" and active_res.entity_id == uid_49

        future_res = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="scheduled_slug", alias_value="future-star"
        )
        assert future_res.status == "future" and future_res.entity_id is None
        assert future_res.next_valid_from_utc == "2099-01-01T00:00:00.000Z"

        absent_res = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="legacy_slug", alias_value="never-existed"
        )
        assert absent_res.status == "absent" and absent_res.entity_id is None

        record_project_slug_rename(conn, 49, "geall-retired-test", changed_at="2026-11-10T12:00:00Z")
        expired_res = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall"
        )
        assert expired_res.status == "expired" and expired_res.entity_id is None
        assert expired_res.last_valid_to_utc == "2026-11-10T12:00:00.000Z"

        hist_res = ids_mod.resolve_alias_detail(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="geall",
            at_utc="2026-10-01T00:00:00Z",
        )
        assert hist_res.status == "historical" and hist_res.entity_id == uid_49


# ── 8. Malformed Timestamps, Inverted Intervals & Corrupted History ──────────


def test_r2_malformed_timestamps_and_corrupted_history_fail_closed_with_no_guessed_time():
    """Malformed inputs raise ValueError; corrupted stored history raises typed error; None stays None."""
    uid_49, _ = _seed_two_projects()

    # Unknown date None stays None (never guessed)
    assert normalize_utc(None) is None

    # Malformed query/input timestamps MUST raise ValueError (not AssertionError, not None, not now())
    for bad in ("", "   ", "not-a-date", "2026-11-10", "2026-02-30T12:00:00Z", "2026-11-10T25:00:00Z", 12345):
        with pytest.raises(ValueError):
            normalize_utc(bad)  # type: ignore[arg-type]

    with db() as conn:
        for bad in ("", "   ", "not-a-date", "2026-11-10"):
            with pytest.raises(ValueError):
                resolve_alias(
                    conn,
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value="geall",
                    at_utc=bad,
                )
            with pytest.raises(ValueError):
                project_for_slug(conn, "geall", at=bad)
            with pytest.raises(ValueError):
                record_project_slug_rename(conn, 49, "geall-bad-ts", changed_at=bad)
            with pytest.raises(ValueError):
                register_alias(
                    conn,
                    entity_type="project",
                    entity_id=uid_49,
                    alias_kind="custom",
                    alias_value="bad-from",
                    valid_from_utc=bad,
                )

        # Ensure failed rename with malformed changed_at did NOT mutate project 49
        assert conn.execute("SELECT slug FROM projects WHERE id = 49").fetchone()["slug"] == "geall"

        # Inverted / zero-width interval on write MUST fail
        with pytest.raises(ValueError):
            register_alias(
                conn,
                entity_type="project",
                entity_id=uid_49,
                alias_kind="custom",
                alias_value="zero-width",
                valid_from_utc="2026-11-10T12:00:00Z",
                valid_to_utc="2026-11-10T12:00:00Z",
            )
        with pytest.raises(ValueError):
            register_alias(
                conn,
                entity_type="project",
                entity_id=uid_49,
                alias_kind="custom",
                alias_value="inverted",
                valid_from_utc="2026-11-10T12:00:00Z",
                valid_to_utc="2026-11-10T11:00:00Z",
            )
        # Rename at or before project's current slug start instant MUST fail
        with pytest.raises(SlugError):
            record_project_slug_rename(conn, 49, "geall-backwards", changed_at="2026-06-01T10:00:00Z")

        # Corrupted stored rows in v2_entity_aliases (malformed ts or inverted interval) MUST raise typed error
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES ('project', ?, 'corrupt', 'bad-ts-row', 'not-a-timestamp', NULL)
            """,
            (uid_49,),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasHistoryCorruptionError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="corrupt",
            alias_value="bad-ts-row",
        )

        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES ('project', ?, 'corrupt', 'bad-end-row', '2026-06-01T00:00:00.000Z', 'garbage-end')
            """,
            (uid_49,),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasHistoryCorruptionError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="corrupt",
            alias_value="bad-end-row",
            at_utc="2026-07-01T00:00:00Z",
        )

        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES ('project', ?, 'corrupt', 'inverted-row', '2026-08-01T00:00:00.000Z', '2026-07-01T00:00:00.000Z')
            """,
            (uid_49,),
        )
        _assert_raises_typed(
            ids_mod,
            "AliasHistoryCorruptionError",
            resolve_alias,
            conn,
            entity_type="project",
            alias_kind="corrupt",
            alias_value="inverted-row",
            at_utc="2026-07-15T00:00:00Z",
        )

        # Corrupted stored rows in project_slug_history MUST raise SlugHistoryCorruptionError (not skip or treat as open!)
        conn.execute(
            """
            INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
            VALUES (49, 'corrupt-slug-from', 'not-a-ts', NULL)
            """
        )
        _assert_raises_typed(
            slugs_mod,
            "SlugHistoryCorruptionError",
            project_for_slug,
            conn,
            "corrupt-slug-from",
            at="2026-07-01T00:00:00Z",
        )

        conn.execute(
            """
            INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
            VALUES (49, 'corrupt-slug-to', '2026-06-01 10:00:00', 'not-a-ts')
            """
        )
        _assert_raises_typed(
            slugs_mod,
            "SlugHistoryCorruptionError",
            project_for_slug,
            conn,
            "corrupt-slug-to",
            at="2026-07-01T00:00:00Z",
        )


# ── 9. Idempotent Retry vs Registration Conflict ─────────────────────────────


def test_r2_register_alias_idempotent_retry_and_conflict_rejection():
    """Exact semantic retry is idempotent (even across tz spellings); overlapping/conflicting writes raise."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_49,
            alias_kind="ext_key",
            alias_value="key-1",
            valid_from_utc="2026-09-01T12:00:00Z",
        )
        # Exact semantic retry with timezone-equivalent timestamp is an idempotent no-op
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_49,
            alias_kind="ext_key",
            alias_value="key-1",
            valid_from_utc="2026-09-01T14:00:00+02:00",
        )
        cnt = conn.execute(
            "SELECT COUNT(*) FROM v2_entity_aliases WHERE entity_type='project' AND alias_kind='ext_key' AND alias_value='key-1'"
        ).fetchone()[0]
        assert cnt == 1

        # Different entity at exact same valid_from_utc MUST raise AliasConflictError (never silent INSERT OR IGNORE!)
        _assert_raises_typed(
            ids_mod,
            "AliasConflictError",
            register_alias,
            conn,
            entity_type="project",
            entity_id=uid_130,
            alias_kind="ext_key",
            alias_value="key-1",
            valid_from_utc="2026-09-01T12:00:00.000Z",
        )

        # Different entity overlapping open interval MUST raise AliasConflictError
        _assert_raises_typed(
            ids_mod,
            "AliasConflictError",
            register_alias,
            conn,
            entity_type="project",
            entity_id=uid_130,
            alias_kind="ext_key",
            alias_value="key-1",
            valid_from_utc="2026-10-01T00:00:00Z",
        )

        # Same entity with different valid_to_utc at same start MUST raise AliasConflictError
        _assert_raises_typed(
            ids_mod,
            "AliasConflictError",
            register_alias,
            conn,
            entity_type="project",
            entity_id=uid_49,
            alias_kind="ext_key",
            alias_value="key-1",
            valid_from_utc="2026-09-01T12:00:00Z",
            valid_to_utc="2026-10-01T00:00:00Z",
        )


# ── 10. Concurrent Attempts & Transactional Rollback ─────────────────────────


def test_r2_concurrent_alias_registration_and_rename_serialize_without_overlap():
    """Concurrent attempts to claim the same alias/slug allow at most one winner and leave zero overlaps."""
    uid_49, uid_130 = _seed_two_projects()
    db_file = _db_path()

    # Release 'geall' so projects 130 and 201 can race to claim it
    with db() as conn:
        record_project_slug_rename(conn, 49, "geall-watchdog", changed_at="2026-11-10T12:00:00Z")

    # Part A: Concurrent register_alias race for two entities on a fresh alias
    barrier_a = threading.Barrier(2)

    def _race_register(entity_uid: str):
        conn = sqlite3.connect(db_file, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            barrier_a.wait()
            register_alias(
                conn,
                entity_type="project",
                entity_id=entity_uid,
                alias_kind="race_key",
                alias_value="shared-target",
                valid_from_utc="2026-11-10T12:05:00Z",
            )
            conn.commit()
            return "ok"
        except Exception as exc:
            conn.rollback()
            return f"err:{type(exc).__name__}"
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results_a = list(pool.map(_race_register, [uid_49, uid_130]))

    assert results_a.count("ok") == 1, f"Expected exactly 1 winner, got {results_a}"
    assert any(r.startswith("err:AliasConflictError") for r in results_a), f"Expected AliasConflictError loser, got {results_a}"

    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM v2_entity_aliases WHERE entity_type='project' AND alias_kind='race_key' AND alias_value='shared-target'"
        ).fetchall()
        assert len(rows) == 1
        winner = resolve_alias(conn, entity_type="project", alias_kind="race_key", alias_value="shared-target")
        assert winner in (uid_49, uid_130)

    # Part B: Concurrent record_project_slug_rename race for projects 130 and 201 claiming 'geall'
    barrier_b = threading.Barrier(2)

    def _race_rename(pid: int):
        conn = sqlite3.connect(db_file, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            barrier_b.wait()
            record_project_slug_rename(conn, pid, "geall", changed_at="2026-11-10T12:05:00Z")
            conn.commit()
            return f"ok:{pid}"
        except Exception as exc:
            conn.rollback()
            return f"err:{type(exc).__name__}"
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results_b = list(pool.map(_race_rename, [130, 201]))

    assert sum(1 for r in results_b if r.startswith("ok:")) == 1, f"Expected 1 rename winner, got {results_b}"
    assert any(r.startswith("err:SlugCollisionError") for r in results_b), f"Expected SlugCollisionError loser, got {results_b}"

    with db() as conn:
        current_pid = project_for_slug(conn, "geall")
        assert current_pid in (130, 201)
        current_uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall")
        expected_uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=current_pid)
        assert current_uid == expected_uid


def test_r2_failed_rename_rolls_back_atomically_preserving_history():
    """A failure partway through record_project_slug_rename leaves projects, history, and aliases untouched."""
    uid_49, uid_130 = _seed_two_projects()
    with db() as conn:
        # Inject an alias conflict on target slug 'blocked-slug' in v2_entity_aliases ONLY
        # (projects & project_slug_history don't know about it, so failure happens late during alias sync!)
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_130,
            alias_kind="legacy_slug",
            alias_value="blocked-slug",
            valid_from_utc="2026-11-01T00:00:00Z",
        )
        pre_projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id").fetchall()]
        pre_history = [dict(r) for r in conn.execute("SELECT * FROM project_slug_history ORDER BY id").fetchall()]
        pre_aliases = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM v2_entity_aliases ORDER BY entity_type, alias_kind, alias_value, valid_from_utc"
            ).fetchall()
        ]

        _assert_raises_typed(
            ids_mod,
            "AliasConflictError",
            record_project_slug_rename,
            conn,
            49,
            "blocked-slug",
            changed_at="2026-11-10T12:00:00Z",
        )

        # Verify ZERO partial mutation across all three tables!
        assert [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id").fetchall()] == pre_projects
        assert [dict(r) for r in conn.execute("SELECT * FROM project_slug_history ORDER BY id").fetchall()] == pre_history
        assert [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM v2_entity_aliases ORDER BY entity_type, alias_kind, alias_value, valid_from_utc"
            ).fetchall()
        ] == pre_aliases


# ── 11. Compatibility: 001-R1 Opt-In Default & All 6 Pinned Checksums ───────


def test_r2_preserves_001_r1_opt_in_default_and_all_six_pinned_checksums():
    """RIALU-001-R2 must preserve default v1-only startup and all 6 pinned migration checksums verbatim."""
    sig = inspect.signature(init_db)
    assert sig.parameters["include_v2"].default is False

    # Ordinary init_db() creates zero v2 tables
    init_db()
    with db() as conn:
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert "v2_entity_aliases" not in tables
        assert "project_slug_history" not in tables
        assert "schema_migrations" not in tables

    # Explicit opt-in preserves all 6 pinned checksums
    init_db(include_v2=True)
    with db() as conn:
        applied = {row["version"]: row["checksum"] for row in get_applied_migrations(conn)}
        assert applied == PINNED_RIALU_001_CHECKSUMS
        assert v1_baseline_checksum(MIGRATIONS) == PINNED_RIALU_001_CHECKSUMS[V1_BASELINE_VERSION]
        for mig in V2_MIGRATIONS:
            assert mig.checksum == PINNED_RIALU_001_CHECKSUMS[mig.version]
        assert verify_schema_integrity(conn)["ok"] is True


# ── 12. Extended G2 Edge Cases: Bounded Windows, Stress, DB Failure Rollback ─


def test_r2_bounded_window_gap_fill_microsecond_overlap_and_strict_parsers():
    """Verify bounded active/expired/future transitions, exact gap fill, 1us overlap, and strict parsing."""
    from datetime import date

    uid_49, uid_130 = _seed_two_projects()

    # Reject non-ASCII digits, date objects, booleans, and non-zero sub-microsecond truncation
    for bad in (
        date(2026, 11, 10),
        True,
        "٢٠٢٦-١١-١٠T12:00:00Z",
        "2026-11-10T12:00:00.123456789Z",
        "2026-11-10T12:00:00+25:00",
    ):
        with pytest.raises(ValueError):
            normalize_utc(bad)  # type: ignore[arg-type]

    # Trailing zeros past microsecond precision convert losslessly
    assert normalize_utc("2026-11-10T12:00:00.123456000Z") == "2026-11-10T12:00:00.123456Z"
    assert normalize_utc("2026-11-10T14:00:00.500000000+02:00") == "2026-11-10T12:00:00.500Z"

    with db() as conn:
        # Register two disjoint closed intervals with an exact gap [Feb 1, May 1)
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_49,
            alias_kind="windowed",
            alias_value="win-key",
            valid_from_utc="2026-01-01T00:00:00Z",
            valid_to_utc="2026-02-01T00:00:00Z",
        )
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_49,
            alias_kind="windowed",
            alias_value="win-key",
            valid_from_utc="2026-05-01T00:00:00Z",
            valid_to_utc="2026-06-01T00:00:00Z",
        )

        # 1 microsecond past May 1 overlaps [May 1, Jun 1) -> AliasConflictError
        with pytest.raises(ids_mod.AliasConflictError):
            register_alias(
                conn,
                entity_type="project",
                entity_id=uid_130,
                alias_kind="windowed",
                alias_value="win-key",
                valid_from_utc="2026-02-01T00:00:00Z",
                valid_to_utc="2026-05-01T00:00:00.000001Z",
            )

        # Exact gap fill [Feb 1, May 1) succeeds cleanly
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid_130,
            alias_kind="windowed",
            alias_value="win-key",
            valid_from_utc="2026-02-01T00:00:00Z",
            valid_to_utc="2026-05-01T00:00:00Z",
        )

        # Deterministic now_utc checks across future -> active -> expired
        before = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="windowed", alias_value="win-key", now_utc="2025-12-31T23:59:59Z"
        )
        assert before.status == "future" and before.entity_id is None

        during = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="windowed", alias_value="win-key", now_utc="2026-03-15T00:00:00Z"
        )
        assert during.status == "active" and during.entity_id == uid_130

        at_end = ids_mod.resolve_alias_detail(
            conn, entity_type="project", alias_kind="windowed", alias_value="win-key", now_utc="2026-06-01T00:00:00Z"
        )
        assert at_end.status == "expired" and at_end.entity_id is None


def test_r2_preexisting_mixed_format_rename_and_mid_write_db_abort_rollback():
    """Renaming a preexisting mixed-format alias works cleanly; mid-write SQLite abort rolls back fully."""
    uid_49, _ = _seed_two_projects()
    with db() as conn:
        # Rewrite project 49's stored alias and slug history to legacy mixed formats (no migration)
        conn.execute(
            """
            UPDATE v2_entity_aliases
            SET valid_from_utc = '2026-06-01T12:00:00+02:00'
            WHERE entity_type = 'project' AND entity_id = ? AND alias_kind = 'legacy_slug' AND alias_value = 'geall'
            """,
            (uid_49,),
        )
        conn.execute(
            "UPDATE project_slug_history SET from_ts = '2026-06-01 10:00:00' WHERE project_id = 49 AND slug = 'geall'"
        )

        # Install a synthetic trigger to force an unexpected SQLite abort during v2_entity_aliases INSERT
        conn.execute(
            """
            CREATE TRIGGER trg_fail_alias_insert_test
            BEFORE INSERT ON v2_entity_aliases
            WHEN NEW.alias_value = 'trigger-boom'
            BEGIN
                SELECT RAISE(ABORT, 'simulated mid-rename write failure');
            END
            """
        )
        pre_projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id").fetchall()]
        pre_history = [dict(r) for r in conn.execute("SELECT * FROM project_slug_history ORDER BY id").fetchall()]
        pre_aliases = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM v2_entity_aliases ORDER BY entity_type, alias_kind, alias_value, valid_from_utc"
            ).fetchall()
        ]

        with pytest.raises(sqlite3.IntegrityError, match="simulated mid-rename write failure"):
            record_project_slug_rename(conn, 49, "trigger-boom", changed_at="2026-11-10T12:00:00Z")

        # Savepoint rolled back projects.slug, project_slug_history, and old alias closure completely
        assert [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id").fetchall()] == pre_projects
        assert [dict(r) for r in conn.execute("SELECT * FROM project_slug_history ORDER BY id").fetchall()] == pre_history
        assert [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM v2_entity_aliases ORDER BY entity_type, alias_kind, alias_value, valid_from_utc"
            ).fetchall()
        ] == pre_aliases

        # Drop synthetic trigger and verify clean rename from mixed-format preexisting row
        conn.execute("DROP TRIGGER trg_fail_alias_insert_test")
        res = record_project_slug_rename(conn, 49, "geall-clean", changed_at="2026-11-10T14:00:00+02:00")
        assert res["changed"] is True
        assert res["changed_at"] == "2026-11-10T12:00:00.000Z"
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-11-10T11:59:59Z") == uid_49
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall", at_utc="2026-11-10T12:00:00Z") is None
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="geall-clean", at_utc="2026-11-10T12:00:00Z") == uid_49


def test_r2_concurrent_barrier_stress_four_threads():
    """Four concurrent threads racing across 10 trials always yield exactly 1 winner and 3 typed conflicts."""
    uid_49, uid_130 = _seed_two_projects()
    db_file = _db_path()
    candidates = [uid_49, uid_130, "prj_synth_c", "prj_synth_d"]

    for trial in range(10):
        alias_val = f"stress-alias-{trial}"
        barrier = threading.Barrier(len(candidates))

        def _worker(ent_uid: str):
            conn = sqlite3.connect(db_file, timeout=15.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout=15000")
            conn.execute("PRAGMA foreign_keys=ON")
            try:
                barrier.wait()
                register_alias(
                    conn,
                    entity_type="project",
                    entity_id=ent_uid,
                    alias_kind="stress_key",
                    alias_value=alias_val,
                    valid_from_utc="2026-11-10T12:00:00Z",
                )
                conn.commit()
                return "ok"
            except ids_mod.AliasConflictError:
                conn.rollback()
                return "conflict"
            finally:
                conn.close()

        with ThreadPoolExecutor(max_workers=len(candidates)) as pool:
            outcomes = list(pool.map(_worker, candidates))

        assert outcomes.count("ok") == 1, f"Trial {trial}: expected 1 winner, got {outcomes}"
        assert outcomes.count("conflict") == len(candidates) - 1, f"Trial {trial}: got {outcomes}"

