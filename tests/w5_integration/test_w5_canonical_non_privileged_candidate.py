"""Canonical non-privileged baseline qualification checks for RIALU-W5-INTEGRATION-001.

Counted separately from the 598-test reconciled merged regression baseline.
Every test runs offline on disposable SQLite databases with synthetic identities,
RIALU_TEST=1, TZ=UTC, zero live services/credentials, and zero claim of R2/R3
authority acceptance or privileged release.
"""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import dataclasses
import json
import shutil
import sqlite3
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

import db as db_mod
import main as main_mod
from slugs import (
    SlugCollisionError,
    SlugHistoryCorruptionError,
    backfill_project_slug_history,
    normalize_utc,
    parse_utc,
    project_for_slug,
    record_project_slug_rename,
)
from tools.v2_policy import Grant
from v2_records import (
    ALL_CAPABILITIES,
    DEFAULT_INERT_AUTHORITY,
    HeldJobAuthorityError,
    SimulatedAuthorityDeniedError,
    SimulatedAuthorityReceipt,
    V1_ACTIVE_TABLES,
    append_decision_revision,
    assert_proposal_cannot_authorise_execution,
    create_decision_register,
    create_job_proposal,
    create_project,
    get_applied_migrations,
    register_alias,
    resolve_alias,
    rollback_v2_migrations,
    sync_legacy_backfill,
    verify_schema_integrity,
)
from v2_records.ids import (
    AliasAmbiguityError,
    AliasConflictError,
    AliasHistoryCorruptionError,
    resolve_alias_detail,
)
from v2_records.migrations import apply_v2_migrations

REPO_ROOT = Path(__file__).resolve().parents[2]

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


def test_w5_int_01_default_v1_startup_explicit_opt_in_six_checksums_non_ascii_and_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Default startup stays 23-table v1; opt-in copy yields 51 tables, 6 pinned checksums, and clean rollback."""
    startup_db = tmp_path / "w5_default_v1.db"
    monkeypatch.setenv("RIALU_DB", str(startup_db))

    class _NoopSessionManager:
        @asynccontextmanager
        async def run(self):
            yield

    monkeypatch.setattr(main_mod._mcp.mcp, "_session_manager", _NoopSessionManager())
    with TestClient(main_mod.app) as client:
        assert _list_user_tables(startup_db) == set(V1_ACTIVE_TABLES)
        assert len(V1_ACTIVE_TABLES) == 23

    # Seed legacy numeric ID + non-ASCII legacy project name/slug prior to opt-in
    with db_mod.db() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, slug, status, created_at, updated_at)
            VALUES (42, 'Dréacht Café α', 'dréacht-café', 'development', '2026-01-10 08:00:00', '2026-01-10 08:00:00')
            """
        )

    assert _list_user_tables(startup_db) == set(V1_ACTIVE_TABLES)

    # Explicit opt-in on a disposable copy -> 51 tables + exact 6 pinned checksums
    optin_db = tmp_path / "w5_opt_in_copy.db"
    shutil.copy2(startup_db, optin_db)
    monkeypatch.setenv("RIALU_DB", str(optin_db))
    db_mod.init_db(include_v2=True)
    assert len(_list_user_tables(optin_db)) == 51

    with db_mod.db() as conn:
        applied = {row["version"]: row["checksum"] for row in get_applied_migrations(conn)}
        assert applied == PINNED_MIGRATION_CHECKSUMS
        integrity = verify_schema_integrity(conn)
        assert integrity["ok"] is True

        # Legacy numeric ID and non-ASCII name/slug preserved verbatim and resolvable
        v1_row = conn.execute("SELECT id, name, slug FROM projects WHERE id = 42").fetchone()
        assert v1_row["id"] == 42
        assert v1_row["name"] == "Dréacht Café α"
        assert v1_row["slug"] == "dréacht-café"
        uid_by_id = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value="42")
        uid_by_slug = resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="dréacht-café")
        assert uid_by_id is not None and uid_by_id == uid_by_slug
        assert project_for_slug(conn, "dréacht-café") == 42

    # Atomic rollback strips all v2_* and project_slug_history tables while preserving v1 + non-ASCII data
    rb = rollback_v2_migrations(str(optin_db), reason="w5_qualification_rollback")
    assert rb["rolled_back"]
    assert rb["foreign_key_violations"] == []
    post_rb = _list_user_tables(optin_db)
    assert set(V1_ACTIVE_TABLES).issubset(post_rb)
    assert not any(t.startswith("v2_") for t in post_rb)
    assert "project_slug_history" not in post_rb

    # Subsequent ordinary startup must NOT re-activate v2 tables
    db_mod.init_db()
    assert not any(t.startswith("v2_") for t in _list_user_tables(optin_db))
    with db_mod.db() as conn:
        v1_after = conn.execute("SELECT id, name, slug FROM projects WHERE id = 42").fetchone()
        assert dict(v1_after) == {"id": 42, "name": "Dréacht Café α", "slug": "dréacht-café"}

    # Original default startup DB untouched at 23 tables
    assert _list_user_tables(startup_db) == set(V1_ACTIVE_TABLES)


def test_w5_int_02_canonical_alias_boundaries_mixed_formats_reuse_corruption_and_concurrency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Verify ms/us/tz boundaries, mixed-format adapter, reuse, corruption fail-closed, concurrency, and rollback."""
    db_path = tmp_path / "w5_alias_matrix.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        # 1. Preexisting mixed-format stored rows (+02:00, SQLite space, Z, microsecond .000001Z)
        #    Must compare strictly as parsed UTC datetimes without lexical corruption or implicit rewrite.
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES
                ('project', 'prj_synth_mixed_1', 'legacy_slug', 'mixed-handoff', '2026-03-01 10:00:00', '2026-03-01T12:00:00+02:00'),
                ('project', 'prj_synth_mixed_2', 'legacy_slug', 'mixed-handoff', '2026-03-01T10:00:00.000001Z', '2026-03-01T10:00:00.001Z'),
                ('project', 'prj_synth_mixed_3', 'legacy_slug', 'mixed-handoff', '2026-03-01T10:00:00.001Z', NULL)
            """
        )
        # Wait: +02:00 at 12:00:00 == 10:00:00.000Z, so first interval is zero-width -> must raise corruption!
        with pytest.raises(AliasHistoryCorruptionError):
            resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="mixed-handoff")

        conn.execute("DELETE FROM v2_entity_aliases WHERE alias_value = 'mixed-handoff'")
        # Valid mixed-format handoff at exact microsecond and timezone boundaries:
        #   [10:00:00.000Z, 10:00:00.000001Z) -> prj_synth_mixed_1 (stored with space + +02:00)
        #   [10:00:00.000001Z, 10:00:00.001Z) -> prj_synth_mixed_2 (microsecond precision)
        #   [10:00:00.001Z, None)             -> prj_synth_mixed_3 (millisecond handoff)
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES
                ('project', 'prj_synth_mixed_1', 'legacy_slug', 'mixed-handoff', '2026-03-01 10:00:00', '2026-03-01T12:00:00.000001+02:00'),
                ('project', 'prj_synth_mixed_2', 'legacy_slug', 'mixed-handoff', '2026-03-01T10:00:00.000001Z', '2026-03-01T05:00:00.001-05:00'),
                ('project', 'prj_synth_mixed_3', 'legacy_slug', 'mixed-handoff', '2026-03-01T10:00:00.001Z', NULL)
            """
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="mixed-handoff",
                at_utc="2026-03-01T10:00:00.000000Z",
            )
            == "prj_synth_mixed_1"
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="mixed-handoff",
                at_utc="2026-03-01T10:00:00.000001Z",
            )
            == "prj_synth_mixed_2"
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="mixed-handoff",
                at_utc="2026-03-01T10:00:00.001000Z",
            )
            == "prj_synth_mixed_3"
        )
        # Verify mixed-format stored strings were NOT implicitly rewritten by the read adapter
        raw_froms = {
            r["valid_from_utc"]
            for r in conn.execute(
                "SELECT valid_from_utc FROM v2_entity_aliases WHERE alias_value='mixed-handoff'"
            ).fetchall()
        }
        assert "2026-03-01 10:00:00" in raw_froms

        # 2. Strict parser rejection (empty, date-only, malformed, non-ASCII digits)
        for bad in ("", "2026-03-01", "not-a-timestamp", "٢٠٢٦-03-01T00:00:00Z"):
            with pytest.raises(ValueError):
                parse_utc(bad)
            with pytest.raises(ValueError):
                normalize_utc(bad)

        # 3. Corrupted project_slug_history fails closed with SlugHistoryCorruptionError
        conn.execute(
            "INSERT INTO projects (id, name, slug, created_at, updated_at) VALUES (101, 'Corrupt P', 'corrupt-slug', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts) VALUES (101, 'corrupt-slug', 'bad-ts', NULL)"
        )
        with pytest.raises(SlugHistoryCorruptionError):
            project_for_slug(conn, "corrupt-slug")

        # 4. Alias reuse + atomic rename rollback on conflict
        conn.execute(
            "INSERT INTO projects (id, name, slug, created_at, updated_at) VALUES (201, 'Reuse One', 'shared-slug', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO projects (id, name, slug, created_at, updated_at) VALUES (202, 'Reuse Two', 'other-slug', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
        backfill_project_slug_history(conn)
        record_project_slug_rename(conn, 201, "retired-one", changed_at="2026-02-01T00:00:00.000Z")
        # Backdated takeover overlapping [2026-01-01, 2026-02-01) must fail atomically leaving 202 on 'other-slug'
        with pytest.raises(SlugCollisionError):
            record_project_slug_rename(conn, 202, "shared-slug", changed_at="2026-01-15T00:00:00.000Z")
        assert conn.execute("SELECT slug FROM projects WHERE id = 202").fetchone()["slug"] == "other-slug"
        # Exact handoff at 2026-02-01T00:00:00.000Z succeeds cleanly
        record_project_slug_rename(conn, 202, "shared-slug", changed_at="2026-02-01T00:00:00.000Z")
        assert project_for_slug(conn, "shared-slug", at="2026-01-31T23:59:59.999999Z") == 201
        assert project_for_slug(conn, "shared-slug", at="2026-02-01T00:00:00.000000Z") == 202

    # 5. Concurrent 4-thread barrier alias registration: exactly 1 winner, 3 AliasConflictError
    barrier = threading.Barrier(4)
    outcomes: list[str] = []
    lock = threading.Lock()

    def _worker(idx: int) -> None:
        conn_w = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
        conn_w.row_factory = sqlite3.Row
        conn_w.execute("PRAGMA busy_timeout=15000")
        try:
            barrier.wait(timeout=5.0)
            register_alias(
                conn_w,
                entity_type="project",
                entity_id=f"prj_synth_race_{idx}",
                alias_kind="legacy_slug",
                alias_value="synth-w5-race-slug",
                valid_from_utc="2026-04-01T00:00:00.000Z",
            )
            with lock:
                outcomes.append("winner")
        except AliasConflictError:
            with lock:
                outcomes.append("conflict")
        finally:
            conn_w.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_worker, i) for i in range(4)]
        for f in futs:
            f.result()

    assert outcomes.count("winner") == 1
    assert outcomes.count("conflict") == 3
    with db_mod.db() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM v2_entity_aliases WHERE alias_value = 'synth-w5-race-slug'"
        ).fetchone()[0]
        assert count == 1


def test_w5_int_03_dry_run_repeated_backfill_after_rename_no_stale_duplicates_and_records_fail_closed_defect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Dry-run repeated backfill after rename succeeds idempotently with zero stale/duplicate aliases.

    Reconciled in RIALU-001-R3 after closing DEF-W5-BACKFILL-01 (original W5 pre-reconciliation
    diagnostic preserved at pinned W5 SHA 8a93f5e0 / 8b9fc59c):
    - backfill_project_slug_history skips already-tracked projects (0 duplicates).
    - apply_v2_migrations(..., run_backfill_sync=False) is cleanly idempotent after rename.
    - sync_legacy_backfill / init_db(include_v2=True) now validates and retains authoritative
      post-rename history idempotently with zero stale aliases, zero duplicate aliases, and
      zero implicit rewrite.
    """
    db_path = tmp_path / "w5_post_rename_backfill.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=False)

    with db_mod.db() as conn:
        cur = conn.execute(
            """
            INSERT INTO projects (name, slug, status, created_at, updated_at)
            VALUES ('Synth Backfill Rename', 'synth-bf-old', 'development', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            """
        )
        pid = int(cur.lastrowid)

    # Pass 1: explicit opt-in upgrade + initial backfill
    db_mod.init_db(include_v2=True)

    # Rename project slug cleanly
    with db_mod.db() as conn:
        rename_res = record_project_slug_rename(
            conn, pid, "synth-bf-new", changed_at="2026-06-01T00:00:00.000Z"
        )
        assert rename_res["changed"] is True
        expected_aliases = [
            dict(r)
            for r in conn.execute(
                """
                SELECT entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc
                FROM v2_entity_aliases
                WHERE alias_kind = 'legacy_slug'
                ORDER BY alias_value, valid_from_utc
                """
            ).fetchall()
        ]
        expected_slug_hist = [
            dict(r)
            for r in conn.execute(
                "SELECT project_id, slug, from_ts, to_ts FROM project_slug_history ORDER BY id"
            ).fetchall()
        ]
    assert len(expected_aliases) == 2
    assert len(expected_slug_hist) == 2

    # 1. backfill_project_slug_history skips already-tracked project -> 0 inserts, 0 duplicates
    with db_mod.db() as conn:
        assert backfill_project_slug_history(conn) == 0

    # 2. apply_v2_migrations(..., run_backfill_sync=False) is cleanly idempotent
    mig_res = apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS, run_backfill_sync=False)
    assert mig_res["applied"] == []
    assert len(mig_res["already_applied"]) == 5

    # 3. Repeated sync_legacy_backfill / init_db(include_v2=True) succeeds idempotently (DEF-W5-BACKFILL-01 closed
    #    in RIALU-001-R3), retaining validated post-rename history without writing stale or duplicate aliases
    with db_mod.db() as conn:
        sync_res = sync_legacy_backfill(conn)
        assert sync_res == {
            "slug_history_inserted": 0,
            "v2_projects_inserted": 0,
            "aliases_registered": 0,
            "deploy_links_inserted": 0,
        }

    db_mod.init_db(include_v2=True)

    # 4. Verify zero stale/duplicate aliases, zero implicit rewrite, and exact post-backfill resolution
    with db_mod.db() as conn:
        actual_aliases = [
            dict(r)
            for r in conn.execute(
                """
                SELECT entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc
                FROM v2_entity_aliases
                WHERE alias_kind = 'legacy_slug'
                ORDER BY alias_value, valid_from_utc
                """
            ).fetchall()
        ]
        actual_slug_hist = [
            dict(r)
            for r in conn.execute(
                "SELECT project_id, slug, from_ts, to_ts FROM project_slug_history ORDER BY id"
            ).fetchall()
        ]
        assert actual_aliases == expected_aliases
        assert actual_slug_hist == expected_slug_hist

        uid = resolve_alias(conn, entity_type="project", alias_kind="legacy_project_id", alias_value=str(pid))
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="synth-bf-old") is None
        assert resolve_alias_detail(conn, entity_type="project", alias_kind="legacy_slug", alias_value="synth-bf-old").status == "expired"
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="synth-bf-old", at_utc="2026-03-01T00:00:00.000Z") == uid
        assert resolve_alias(conn, entity_type="project", alias_kind="legacy_slug", alias_value="synth-bf-new") == uid
        assert project_for_slug(conn, "synth-bf-old") is None
        assert project_for_slug(conn, "synth-bf-old", at="2026-03-01T00:00:00.000Z") == pid
        assert project_for_slug(conn, "synth-bf-new") == pid


def test_w5_int_04_route_authority_isolation_held_proposal_db_check_and_inert_dec001(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Verify v1-only loaded routes, zero runtime policy imports, DB held-proposal CHECK, and inert DEC-001."""
    # 1. Exact inherited HTTP (87), WS (5), and MCP (7) surface — zero new v2 routes/tools
    openapi_paths = set(main_mod.app.openapi()["paths"].keys())
    assert len(openapi_paths) == 87
    ws_paths = {getattr(r, "path", "") for r in main_mod.app.routes if r.__class__.__name__ == "APIWebSocketRoute"}
    assert ws_paths == {
        "/ws/agent",
        "/ws/pane/{machine}/{pane_id:path}",
        "/ws/terminal/{machine}",
        "/ws/viewer",
        "/ws/{token}",
    }
    mcp_tools = set(main_mod._mcp.mcp._tool_manager._tools.keys())
    assert mcp_tools == {
        "briefs",
        "create_project",
        "get_project",
        "list_projects",
        "machine_loads",
        "project_census",
        "update_project",
    }

    # 2. Static AST check: zero runtime imports of tools.v2_policy across runtime, v2_records, and slugs
    runtime_files = (
        [
            REPO_ROOT / "main.py",
            REPO_ROOT / "mcp_server.py",
            REPO_ROOT / "ws_hub.py",
            REPO_ROOT / "faire_hub.py",
            REPO_ROOT / "poller.py",
            REPO_ROOT / "slugs.py",
        ]
        + sorted((REPO_ROOT / "routers").glob("*.py"))
        + sorted((REPO_ROOT / "v2_records").glob("*.py"))
    )
    for py_file in runtime_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("tools.v2_policy"), f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("tools.v2_policy"), f"{py_file} imports from {mod}"

    # 3. Inert DEC-001 denial for BOTH approved and revoked + SQLite CHECK(authority_conferred = 0)
    db_path = tmp_path / "w5_authority_seam.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        create_decision_register(
            conn,
            decision_key="synth.w5.dec001.boundary",
            scope="programme",
            subject="W5 inert authority verification",
        )
        for denied_state in ("approved", "revoked"):
            with pytest.raises(SimulatedAuthorityDeniedError):
                append_decision_revision(
                    conn,
                    decision_key="synth.w5.dec001.boundary",
                    value={"attempted": denied_state},
                    value_type="object",
                    state=denied_state,
                    idempotency_key=f"w5-deny-{denied_state}",
                    authority=DEFAULT_INERT_AUTHORITY,
                )

        prj = create_project(conn, name="Synth W5 Held Proposal DB Check")
        prop = create_job_proposal(
            conn,
            project_uid=prj["project_uid"],
            title="Held proposal DB constraint check",
            command_spec={"mode": "dry_run_only"},
            proposed_by="synth-w5",
            proposed_role="research_assistant",
        )
        with pytest.raises(HeldJobAuthorityError):
            assert_proposal_cannot_authorise_execution(conn, prop["proposal_uid"])
        # Direct DB attempt to set authority_conferred = 1 must be rejected by SQLite CHECK constraint
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE v2_job_proposals SET authority_conferred = 1 WHERE proposal_uid = ?",
                (prop["proposal_uid"],),
            )

    # 4. Unaccepted R2 contract stays at 2.2.0 (valid Draft 2020-12; R3 2.3.0 NOT merged); parity gap preserved
    schema = json.loads((REPO_ROOT / "docs/v2/contracts/policy-schema-v2.json").read_text(encoding="utf-8"))
    contract = json.loads((REPO_ROOT / "docs/v2/contracts/policy-v2.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(contract)
    assert contract["schema_version"] == "2.2.0"

    seam_fields = {f.name for f in dataclasses.fields(SimulatedAuthorityReceipt)}
    grant_fields = {f.name for f in dataclasses.fields(Grant)}
    assert {"approved_device_id", "binding_digest", "approval_epoch", "bound_run_id"}.issubset(grant_fields)
    assert seam_fields.isdisjoint({"approved_device_id", "binding_digest", "approval_epoch", "bound_run_id"})

    # 5. Legacy control surfaces remain isolated (not retired)
    isolated = {(c.category, c.name) for c in ALL_CAPABILITIES if c.disposition == "isolate"}
    retired = [c for c in ALL_CAPABILITIES if c.disposition == "retire"]
    assert ("v1_table", "agent_actions") in isolated
    assert ("v1_table", "terminal_sessions") in isolated
    assert retired == []
