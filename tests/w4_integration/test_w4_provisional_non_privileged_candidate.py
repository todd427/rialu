"""Synthetic qualification checks for RIALU-W4-INTEGRATION-001.

Counted separately from the 577-test merged regression baseline.
Every test uses disposable SQLite fixtures, synthetic identities, and offline
checks only. Zero live credentials, zero network calls, zero production
migrations, and zero claim of R2/R3 authority acceptance or privileged release.
"""

from __future__ import annotations

import ast
from contextlib import asynccontextmanager
import dataclasses
import json
import shutil
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import db as db_mod
import main as main_mod
from v2_records import (
    ALL_CAPABILITIES,
    DEFAULT_INERT_AUTHORITY,
    HeldJobAuthorityError,
    RepositoryError,
    SimulatedAuthorityDeniedError,
    SimulatedAuthorityReceipt,
    V1_ACTIVE_TABLES,
    add_contribution,
    append_decision_revision,
    assert_proposal_cannot_authorise_execution,
    create_decision_register,
    create_idea,
    create_investigation,
    create_job_proposal,
    create_project,
    create_resource_allocation,
    create_session,
    get_applied_migrations,
    record_event,
    register_alias,
    register_machine,
    resolve_alias,
    rollback_v2_migrations,
    verify_schema_integrity,
)
from v2_records.ids import (
    AliasAmbiguityError,
    resolve_alias_detail,
)
from tools.v2_policy import Grant

REPO_ROOT = Path(__file__).resolve().parents[2]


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


def test_w4_int_01_isolated_startup_explicit_opt_in_rollback_and_post_rollback_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Ordinary startup stays v1-only (23 tables); opt-in copy upgrades to 51 and rolls back cleanly."""
    startup_db = tmp_path / "w4_ordinary_startup.db"
    monkeypatch.setenv("RIALU_DB", str(startup_db))

    class _NoopSessionManager:
        @asynccontextmanager
        async def run(self):
            yield

    monkeypatch.setattr(main_mod._mcp.mcp, "_session_manager", _NoopSessionManager())
    with TestClient(main_mod.app) as client:
        assert _list_user_tables(startup_db) == set(V1_ACTIVE_TABLES)
        created = client.post("/api/projects", json={"name": "Synth W4 Rollback Check"})
        assert created.status_code in (200, 201)
        proj = created.json()
        assert client.get("/api/projects").status_code == 200
        assert client.get("/api/budget/summary").status_code == 200
        assert client.get("/api/deployments").status_code == 200

    # Ordinary startup + legacy API traffic leaves strictly 23 tables
    assert _list_user_tables(startup_db) == set(V1_ACTIVE_TABLES)

    # Explicit opt-in on disposable copy applies all 6 pinned migrations -> 51 tables
    copy_db = tmp_path / "w4_opt_in_rollback_copy.db"
    shutil.copy2(startup_db, copy_db)
    monkeypatch.setenv("RIALU_DB", str(copy_db))
    db_mod.init_db(include_v2=True)
    assert len(_list_user_tables(copy_db)) == 51
    with db_mod.db() as conn:
        applied = get_applied_migrations(conn)
        assert len(applied) == 6
        integrity = verify_schema_integrity(conn)
        assert integrity["ok"] is True

    # Full rollback on the disposable copy returns cleanly to 23 legacy tables
    # (dropping ledger tables only if drop_ledger requested; verify zero v2_* domain tables remain
    # and all 23 v1 tables + legacy project row + FK integrity are preserved)
    rb = rollback_v2_migrations(str(copy_db), reason="w4_integration_rollback_check")
    assert rb["rolled_back"]
    post_rb_tables = _list_user_tables(copy_db)
    assert set(V1_ACTIVE_TABLES).issubset(post_rb_tables)
    assert not any(t.startswith("v2_") for t in post_rb_tables)
    assert "project_slug_history" not in post_rb_tables

    # Subsequent ordinary startup on the rolled-back copy must NOT re-activate v2 tables
    db_mod.init_db()
    post_restart_tables = _list_user_tables(copy_db)
    assert not any(t.startswith("v2_") for t in post_restart_tables)
    with db_mod.db() as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        row = conn.execute(
            "SELECT id, slug FROM projects WHERE id = ?", (proj["id"],)
        ).fetchone()
        assert row is not None and row["slug"] == "synth-w4-rollback-check"

    # Original default-startup DB was never touched by the copy's opt-in/rollback
    assert _list_user_tables(startup_db) == set(V1_ACTIVE_TABLES)


def test_w4_int_02_no_loaded_route_or_mcp_tool_confers_v2_approval_or_dispatch():
    """Prove no newly loaded HTTP/WS/MCP route confers v2 approval/dispatch or adds hosted execution."""
    openapi_paths = set(main_mod.app.openapi()["paths"].keys())
    assert len(openapi_paths) == 87

    # Zero loaded HTTP routes may expose v2 authority, approval, dispatch, claim, or publish endpoints
    forbidden_route_tokens = ("/v2/", "v2_", "timire", "grant", "authorise", "authorize", "dispatch", "claim", "publish")
    for path in sorted(openapi_paths):
        lower = path.lower()
        for tok in forbidden_route_tokens:
            assert tok not in lower, f"Unexpected loaded HTTP route containing {tok!r}: {path}"

    # MCP tools remain strictly the 7 inherited v1 tools (zero v2 authority or dispatch tools)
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

    # Static AST audit: runtime entrypoints and routers do NOT import tools.v2_policy or v2_records
    runtime_files = [
        REPO_ROOT / "main.py",
        REPO_ROOT / "mcp_server.py",
        REPO_ROOT / "ws_hub.py",
        REPO_ROOT / "faire_hub.py",
        REPO_ROOT / "poller.py",
    ] + sorted((REPO_ROOT / "routers").glob("*.py"))
    for py_file in runtime_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("tools.v2_policy"), f"{py_file} imports {alias.name}"
                    assert not alias.name.startswith("v2_records"), f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("tools.v2_policy"), f"{py_file} imports from {mod}"
                assert not mod.startswith("v2_records"), f"{py_file} imports from {mod}"

    # Inherited v1 control surfaces remain explicitly marked isolate (outside candidate release)
    isolated = {(c.category, c.name) for c in ALL_CAPABILITIES if c.disposition == "isolate"}
    assert ("v1_table", "agent_actions") in isolated
    assert ("v1_table", "terminal_sessions") in isolated
    assert any(cat == "router" and name.startswith("machines ") for cat, name in isolated)
    assert any(cat == "router" and name.startswith("sentinel ") for cat, name in isolated)
    assert any(cat == "router" and name.startswith("main.py ") for cat, name in isolated)


def test_w4_int_03_non_privileged_002_workspace_persistence_and_inert_authority_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Exercise non-privileged RIALU-002 persistence seam with zero project/compute or privileged authority."""
    db_path = tmp_path / "w4_002_ready.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        # 1. Capture idea & open investigation without any project, repo, or machine
        idea = create_idea(
            conn,
            title="Synth hypothesis on offline recall indexing",
            owner_prose="One-sentence synthetic thought for RIALU-002 readiness check.",
        )
        inv = create_investigation(
            conn,
            question="Can synthetic local recall surface prior negative results without live calls?",
            idea_uid=idea["idea_uid"],
            owner_prose="Scope strictly offline and non-privileged.",
        )
        # 2. Non-owner contributors cannot overwrite owner_prose; they store observations/provenance
        with pytest.raises(RepositoryError):
            add_contribution(
                conn,
                author_kind="assistant",
                author_id="synth-assistant-a",
                provenance_source="synthetic_recall",
                idea_uid=idea["idea_uid"],
                investigation_uid=inv["investigation_uid"],
                owner_prose="Forbidden non-owner prose write.",
            )

        # Preserve two disagreeing contributions with citations (no silent overwrite)
        c1 = add_contribution(
            conn,
            author_kind="assistant",
            author_id="synth-assistant-a",
            provenance_source="synthetic_recall",
            idea_uid=idea["idea_uid"],
            investigation_uid=inv["investigation_uid"],
            observation={"stance": "pro", "summary": "Supports lexical + tag recall.", "citation": "synth-ref-001"},
            source_ref="synth-ref-001",
            confidence=0.7,
        )
        c2 = add_contribution(
            conn,
            author_kind="assistant",
            author_id="synth-assistant-b",
            provenance_source="synthetic_recall",
            idea_uid=idea["idea_uid"],
            investigation_uid=inv["investigation_uid"],
            observation={"stance": "contra", "summary": "Cites false-positive merges.", "citation": "synth-ref-002"},
            source_ref="synth-ref-002",
            confidence=0.6,
        )
        assert c1["contribution_uid"] != c2["contribution_uid"]
        assert conn.execute(
            "SELECT COUNT(*) FROM v2_contributions WHERE investigation_uid = ?",
            (inv["investigation_uid"],),
        ).fetchone()[0] == 2

        # 3. Non-privileged decision proposal is allowed; privileged approved/revoked fail closed
        create_decision_register(
            conn,
            decision_key="synth.w4.002.investigation_outcome",
            scope="investigation",
            subject="Synthetic 002 readiness check",
        )
        prop = append_decision_revision(
            conn,
            decision_key="synth.w4.002.investigation_outcome",
            value={"outcome": "investigate_further", "investigation_uid": inv["investigation_uid"]},
            value_type="object",
            state="proposal",
            idempotency_key="w4-002-prop-1",
        )
        assert prop["state"] == "proposal"
        with pytest.raises(SimulatedAuthorityDeniedError):
            append_decision_revision(
                conn,
                decision_key="synth.w4.002.investigation_outcome",
                value={"outcome": "approved"},
                value_type="object",
                state="approved",
                idempotency_key="w4-002-approved-denied",
                authority=DEFAULT_INERT_AUTHORITY,
            )

        # 4. Zero projects, job proposals, runs, or machines were implicitly created
        assert conn.execute("SELECT COUNT(*) FROM v2_projects").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM v2_job_proposals").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM v2_runs").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM v2_machines").fetchone()[0] == 0


def test_w4_int_04_non_privileged_005_observation_persistence_and_inert_control_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Exercise non-privileged RIALU-005 observation seam while verifying held-proposal/inert-control guards."""
    db_path = tmp_path / "w4_005_ready.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        # 1. Synthetic enrolled machine + project + view-only session + telemetry allocation
        mach = register_machine(
            conn,
            machine_name="synth-worker-w4",
            enrolled=True,
            host_boot_id="boot-synth-001",
            observed_liveness="unknown",
            capabilities={"gpus": 0, "cpu_cores": 8, "source": "synthetic_teas_fixture"},
        )
        prj = create_project(conn, name="Synth W4 Observation Project")
        sess = create_session(
            conn,
            project_uid=prj["project_uid"],
            agent_kind="agy",
            machine_uid=mach["machine_uid"],
            agent_id="synth-observer-01",
            host_boot_id="boot-synth-001",
            process_generation="pid:4242:start:1798000000",
            observed_liveness="alive",
        )
        alloc = create_resource_allocation(
            conn,
            machine_uid=mach["machine_uid"],
            project_uid=prj["project_uid"],
            evidence_source="synthetic_teas_fixture",
            allocation_kind="observed_usage",
            cpu_cores=2.0,
            memory_gb=4.0,
            gpu_indices=[],
        )
        ev = record_event(
            conn,
            source_event_id="w4-005-obs-1",
            producer="w4_005_dry_run",
            entity_type="session",
            entity_uid=sess["session_uid"],
            event_type="observation.recorded",
            actor_id="synth-observer-01",
            actor_role="observer",
            payload={
                "machine_uid": mach["machine_uid"],
                "allocation_uid": alloc["allocation_uid"],
                "abandoned_candidate": False,
                "action_taken": "none_dry_run",
            },
            outbox_topic="observation.recorded",
        )
        assert ev["event_uid"]

        # 2. Any control request remains an inert held proposal (cannot execute/stop/dispatch)
        proposal = create_job_proposal(
            conn,
            project_uid=prj["project_uid"],
            title="Synth inert handover proposal",
            command_spec={"mode": "dry_run_only", "action": "observe"},
            proposed_by="synth-observer-01",
            proposed_role="research_assistant",
        )
        assert proposal["state"] == "held"
        assert proposal["authority_conferred"] == 0
        with pytest.raises(HeldJobAuthorityError):
            assert_proposal_cannot_authorise_execution(conn, proposal["proposal_uid"])


def test_w4_int_05_remaining_holds_characterized_truthfully_without_silent_repair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Verify reconciled RIALU-001-R2 alias semantics and preserved R2 unaccepted parity holds."""
    # 1. Reconciled in RIALU-W5-INTEGRATION-001 (after merging accepted RIALU-001-R2 0112d887):
    #    Prior W4 diagnostic (preserved at 2d679605 / 1227ae0c) asserted the old closed-alias
    #    fallback defect. Now verify corrected expired/future non-resolution, half-open
    #    [from, to) historical bounds, and fail-closed ambiguity detection.
    db_path = tmp_path / "w4_alias_hold.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    with db_mod.db() as conn:
        register_alias(
            conn,
            entity_type="project",
            entity_id="prj_synth_closed_only",
            alias_kind="legacy_slug",
            alias_value="synth-closed-slug",
            valid_from_utc="2026-01-01T00:00:00.000Z",
            valid_to_utc="2026-06-01T00:00:00.000Z",
        )
        # Expired alias no longer falls back on current lookup (at_utc=None)
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-closed-slug",
                at_utc=None,
            )
            is None
        )
        expired_detail = resolve_alias_detail(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="synth-closed-slug",
            at_utc=None,
        )
        assert expired_detail.status == "expired"
        assert expired_detail.entity_id is None

        # Half-open [valid_from, valid_to) historical queries: inclusive start, exclusive end
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-closed-slug",
                at_utc="2026-01-01T00:00:00.000Z",
            )
            == "prj_synth_closed_only"
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-closed-slug",
                at_utc="2026-05-31T23:59:59.999Z",
            )
            == "prj_synth_closed_only"
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-closed-slug",
                at_utc="2026-06-01T00:00:00.000Z",
            )
            is None
        )

        # Future-dated alias must NOT resolve as currently active
        register_alias(
            conn,
            entity_type="project",
            entity_id="prj_synth_future_only",
            alias_kind="legacy_slug",
            alias_value="synth-future-slug",
            valid_from_utc="2099-01-01T00:00:00.000Z",
            valid_to_utc=None,
        )
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-future-slug",
                at_utc=None,
            )
            is None
        )
        future_detail = resolve_alias_detail(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="synth-future-slug",
            at_utc=None,
        )
        assert future_detail.status == "future"
        assert (
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-future-slug",
                at_utc="2099-01-01T00:00:00.000Z",
            )
            == "prj_synth_future_only"
        )

        # Overlapping rows injected into history must raise AliasAmbiguityError (no silent LIMIT 1)
        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES
                ('project', 'prj_synth_ambig_a', 'legacy_slug', 'synth-ambig-slug', '2026-01-01T00:00:00.000Z', NULL),
                ('project', 'prj_synth_ambig_b', 'legacy_slug', 'synth-ambig-slug', '2026-02-01T00:00:00.000Z', NULL)
            """
        )
        with pytest.raises(AliasAmbiguityError):
            resolve_alias(
                conn,
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value="synth-ambig-slug",
                at_utc=None,
            )

    # 2. Unaccepted R2 authority contract remains at 2.2.0 (R3 2.3.0 is NOT merged here)
    contract = json.loads((REPO_ROOT / "docs/v2/contracts/policy-v2.json").read_text(encoding="utf-8"))
    assert contract["schema_version"] == "2.2.0"

    # 3. Semantic parity gap between 001 SimulatedAuthorityReceipt and R2 Grant remains intact
    seam_fields = {f.name for f in dataclasses.fields(SimulatedAuthorityReceipt)}
    grant_fields = {f.name for f in dataclasses.fields(Grant)}
    assert {"approved_device_id", "binding_digest", "approval_epoch", "bound_run_id"}.issubset(grant_fields)
    assert seam_fields.isdisjoint({"approved_device_id", "binding_digest", "approval_epoch", "bound_run_id"})

    # 4. Separate expected-RED probe suites remain present and excluded from test_* auto-collection
    for probe_rel in (
        "tests/w3_integration/known_defect_probes_red.py",
        "tests/r2_review/red_findings_r2_review.py",
        "tests/cost_prep/desired_invariants_red.py",
    ):
        probe_path = REPO_ROOT / probe_rel
        assert probe_path.is_file()
        assert not probe_path.name.startswith("test_")
