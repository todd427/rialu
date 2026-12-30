"""Independent safe cross-track provisional integration checks (RIALU-W3-INTEGRATION-001).

Counted separately from the 554-test Wave 3 merged union. Every test here uses
disposable SQLite fixtures, synthetic identities, and offline replay transports.
No live credentials, no network calls, no production migrations, and no claim of
final R2 security acceptance or parity release.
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
from jsonschema import Draft202012Validator

import db as db_mod
import main as main_mod
from slugs import project_for_slug
from tests.cost_prep.replay_harness import (
    build_dynamic_anthropic_csv,
    load_json_fixture,
    offline_poller_replay,
)
from tests.v2.test_policy_contract import _make_env
from tools.v2_policy import (
    ActionRequest,
    Grant,
    Proposal,
    ResourceLimits,
)
from v2_records import (
    ALL_CAPABILITIES,
    DEFAULT_INERT_AUTHORITY,
    HeldJobAuthorityError,
    NON_AUTHORITY_SIGNALS,
    SecretHygieneError,
    SimulatedAuthorityDeniedError,
    SimulatedAuthorityReceipt,
    V1_ACTIVE_TABLES,
    append_decision_revision,
    assert_proposal_cannot_authorise_execution,
    create_decision_register,
    create_job_proposal,
    create_project,
    record_event,
    resolve_alias,
    sync_legacy_backfill,
    verify_schema_integrity,
)
from v2_records.transitions import SCHEDULER_CLAIM_STATES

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


def test_w3_int_01_disposable_startup_v1_queries_and_migration_activation_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Combined disposable startup preserves v1 queries/integrity and exposes exact 001 activation state."""
    # 1. Explicit v1-only init stays strictly at 23 legacy tables
    v1_only_db = tmp_path / "v1_only.db"
    monkeypatch.setenv("RIALU_DB", str(v1_only_db))
    db_mod.init_db(include_v2=False)
    v1_tables = _list_user_tables(v1_only_db)
    assert v1_tables == set(V1_ACTIVE_TABLES)
    assert len(v1_tables) == 23

    # 2. Combined disposable FastAPI lifespan startup (RIALU_TEST=1, no scheduler)
    combined_db = tmp_path / "combined_startup.db"
    monkeypatch.setenv("RIALU_DB", str(combined_db))

    class _NoopSessionManager:
        @asynccontextmanager
        async def run(self):
            yield

    monkeypatch.setattr(main_mod._mcp.mcp, "_session_manager", _NoopSessionManager())
    with TestClient(main_mod.app) as client:
        # Accepted RIALU-001-R1 correction: ordinary default lifespan startup MUST remain
        # strictly v1-only (23 legacy tables, zero v2/ledger/slug tables or backfill).
        tables_after_default_startup = _list_user_tables(combined_db)
        assert tables_after_default_startup == set(V1_ACTIVE_TABLES)
        assert len(tables_after_default_startup) == 23
        assert "schema_migrations" not in tables_after_default_startup
        assert "v2_projects" not in tables_after_default_startup
        assert "project_slug_aliases" not in tables_after_default_startup
        assert not any(t.startswith("v2_") for t in tables_after_default_startup)

        # Existing v1 HTTP routes operate cleanly on the disposable DB after ordinary startup
        created = client.post("/api/projects", json={"name": "Synth Integration Alpha"})
        assert created.status_code in (200, 201)
        proj = created.json()
        assert proj["slug"] == "synth-integration-alpha"

        assert client.get("/api/projects").status_code == 200
        assert client.get("/api/budget").status_code == 200
        assert client.get("/api/budget/summary").status_code == 200
        assert client.get("/api/deployments").status_code == 200
        assert client.get("/api/decisions").status_code == 200
        assert client.get("/api/spend/recent").status_code == 200

    # Ordinary startup + legacy HTTP queries must still leave strictly 23 tables (no implicit backfill)
    assert _list_user_tables(combined_db) == set(V1_ACTIVE_TABLES)

    # 3. Explicit opt-in on a disposable copy activates additive v2 tables and preserves integrity
    opt_in_db = tmp_path / "combined_opt_in_copy.db"
    shutil.copy2(combined_db, opt_in_db)
    monkeypatch.setenv("RIALU_DB", str(opt_in_db))
    db_mod.init_db(include_v2=True)

    opt_in_tables = _list_user_tables(opt_in_db)
    assert set(V1_ACTIVE_TABLES).issubset(opt_in_tables)
    assert "schema_migrations" in opt_in_tables
    assert "v2_projects" in opt_in_tables
    assert len(opt_in_tables) == 51
    # Original default-startup DB remains untouched at 23 tables
    assert len(_list_user_tables(combined_db)) == 23

    with db_mod.db() as conn:
        integrity = verify_schema_integrity(conn)
        assert conn.execute(
            "SELECT COUNT(*) FROM projects WHERE slug = ?",
            ("synth-integration-alpha",),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM v2_projects WHERE legacy_project_id = ?",
            (proj["id"],),
        ).fetchone()[0] == 1
    assert integrity["ok"] is True
    assert integrity["foreign_key_violations"] == []
    assert integrity["checksum_mismatches"] == []


def test_w3_int_02_inert_authority_seam_isolated_from_r2_policy_and_no_second_authority(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """RIALU-001 retains an inert fail-closed seam with zero runtime imports of tools.v2_policy."""
    # Static AST audit: v2_records/ and slugs.py must NOT import tools.v2_policy
    scanned_files = list((REPO_ROOT / "v2_records").glob("*.py")) + [REPO_ROOT / "slugs.py"]
    assert scanned_files
    for py_file in scanned_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("tools.v2_policy"), f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("tools.v2_policy"), f"{py_file} imports from {mod}"

    # Runtime check: DEFAULT_INERT_AUTHORITY denies privileged DEC-001 mutations even with R2 loaded
    ev, _clock, _principals, _devices = _make_env()
    assert ev.policy["schema_version"] == "2.2.0"

    db_path = tmp_path / "seam_isolation.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        create_decision_register(
            conn,
            decision_key="synth.w3.integration.seam",
            scope="programme",
            subject="Inert authority seam verification",
        )
        # Proposals (non-privileged) are allowed
        prop_rev = append_decision_revision(
            conn,
            decision_key="synth.w3.integration.seam",
            value={"budget_cap_eur": 0},
            value_type="object",
            state="proposal",
            idempotency_key="w3-int-seam-prop-1",
        )
        assert prop_rev["state"] == "proposal"

        # Privileged approved & revoked states MUST fail closed under DEFAULT_INERT_AUTHORITY
        assert DEFAULT_INERT_AUTHORITY.privileged_authority_active is False
        for priv_state in ("approved", "revoked"):
            with pytest.raises(SimulatedAuthorityDeniedError):
                append_decision_revision(
                    conn,
                    decision_key="synth.w3.integration.seam",
                    value={"budget_cap_eur": 0},
                    value_type="object",
                    state=priv_state,
                    idempotency_key=f"w3-int-seam-{priv_state}-1",
                    authority=DEFAULT_INERT_AUTHORITY,
                )

    # Non-authority signals overlap cleanly across both R2 policy contract and 001 seam
    r2_non_auth = set(ev.policy["non_authority_signals"])
    shared_non_auth = {
        "hosted_credential",
        "provider_account",
        "network_membership",
        "repository_write",
        "queue_entry",
        "machine_heartbeat",
    }
    assert shared_non_auth.issubset(r2_non_auth)
    assert shared_non_auth.issubset(NON_AUTHORITY_SIGNALS)
    assert "held_job_proposal" in NON_AUTHORITY_SIGNALS


def test_w3_int_03_held_job_proposal_cannot_confer_approval_in_storage_or_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """A held job proposal in RIALU-001 storage cannot authorise execution in either 001 or R2."""
    db_path = tmp_path / "held_proposal.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    with db_mod.db() as conn:
        prj = create_project(conn, name="Synth Held Proposal Project")
        stored = create_job_proposal(
            conn,
            project_uid=prj["project_uid"],
            title="Synth held proposal",
            command_spec={"tool": "python", "args": ["-c", "print('noop')"]},
            proposed_by="assistant-sim",
            proposed_role="research_assistant",
        )
        assert stored["state"] == "held"
        assert stored["authority_conferred"] == 0

        # DB CHECK constraint rejects attempting to flip authority_conferred to 1
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE v2_job_proposals SET authority_conferred = 1 WHERE proposal_uid = ?",
                (stored["proposal_uid"],),
            )

        # Repository guard refuses execution authority on held proposal
        with pytest.raises(HeldJobAuthorityError):
            assert_proposal_cannot_authorise_execution(conn, stored["proposal_uid"])

    # Mirroring the stored held proposal into R2 PolicyEvaluator with spoofed metadata still fails closed
    ev, _clock, p, _d = _make_env()
    r2_prop = Proposal(
        proposal_id=stored["proposal_uid"],
        project_id="proj-alpha",
        subject_id="job-held-w3",
        action="execute",
        brief_revision="rev-1",
        repository="repo-synth",
        commit="a" * 40,
        target="worker-alpha",
        tool="python",
        limits=ResourceLimits(runtime_seconds=60, cost_eur=0.0, gpus=0, cpu_cores=2, memory_gb=4),
        allowed_resources=("cpu",),
        state="held",
        untrusted_metadata={
            "owner_approved": True,
            "timire_claimed": True,
            "v2_proposal_uid": stored["proposal_uid"],
        },
    )
    deny_res = ev.evaluate(
        ActionRequest(
            request_id="req-held-w3-int",
            principal=p["worker_alpha"],
            action="execute",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="job-held-w3",
            target_alias="worker-alpha",
            proposal=r2_prop,
            grant=None,
        )
    )
    assert deny_res.allowed is False
    assert deny_res.reason_code == "MISSING_GRANT"


def test_w3_int_04_outbox_atomicity_rollback_and_secret_hygiene_combined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Outbox writes commit atomically with events, roll back on failure, and reject secret keys."""
    db_path = tmp_path / "outbox_atomic.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    # 1. Clean commit writes both event and outbox atomically
    with db_mod.db() as conn:
        prj = create_project(conn, name="Synth Outbox Project")
        ev_rec = record_event(
            conn,
            source_event_id="w3-int-outbox-1",
            producer="w3_integration",
            entity_type="project",
            entity_uid=prj["project_uid"],
            event_type="project.verified",
            actor_id="integrator-sim",
            actor_role="system",
            payload={"project_uid": prj["project_uid"], "status": "ok"},
            outbox_topic="project.verified",
        )
        assert ev_rec["event_uid"]

    # 2. Failed transaction after record_event rolls back BOTH v2_events and v2_outbox_events
    with pytest.raises(RuntimeError, match="simulated crash"):
        with db_mod.db() as conn:
            record_event(
                conn,
                source_event_id="w3-int-outbox-rollback",
                producer="w3_integration",
                entity_type="project",
                entity_uid=prj["project_uid"],
                event_type="project.aborted",
                actor_id="integrator-sim",
                actor_role="system",
                payload={"project_uid": prj["project_uid"]},
                outbox_topic="project.aborted",
            )
            raise RuntimeError("simulated crash before commit")

    # 3. Secret-bearing payload fails with SecretHygieneError and rolls back the event too
    with pytest.raises(SecretHygieneError):
        with db_mod.db() as conn:
            record_event(
                conn,
                source_event_id="w3-int-outbox-secret",
                producer="w3_integration",
                entity_type="project",
                entity_uid=prj["project_uid"],
                event_type="project.secret_leak_attempt",
                actor_id="integrator-sim",
                actor_role="system",
                payload={"nested": {"api_key": "synthetic-never-persist"}},
                outbox_topic="project.secret_leak_attempt",
            )

    with db_mod.db() as conn:
        ev_ids = {
            r["source_event_id"]
            for r in conn.execute("SELECT source_event_id FROM v2_events WHERE producer='w3_integration'").fetchall()
        }
        ob_topics = {
            r["topic"]
            for r in conn.execute("SELECT topic FROM v2_outbox_events").fetchall()
        }
    assert ev_ids == {"w3-int-outbox-1"}
    assert "project.verified" in ob_topics
    assert "project.aborted" not in ob_topics
    assert "project.secret_leak_attempt" not in ob_topics


def test_w3_int_05_stable_project_id_and_billing_attribution_compatibility_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Stable RIALU-001 project IDs and v2_deploy_links coexist cleanly with COST-001-PREP replay."""
    db_path = tmp_path / "billing_compat.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    scen_dep = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-DB-01-DEPLOY-HISTORY"]
    scen_bill = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-06-INCOMPLETE-POLLS"]["initial_complete_poll"]
    fly_apps = [
        {
            "name": "synth-stale-api",
            "status": "deployed",
            "hostname": "synth-stale-api.example.invalid",
            "currentRelease": {
                "createdAt": "2026-12-30T10:00:00Z",
                "status": "complete",
                "version": 1,
                "description": "initial deploy",
            },
        }
    ]

    client = TestClient(main_mod.app)
    # Create legacy project matching synthetic service slug
    proj = client.post("/api/projects", json={"name": "synth-stale-api"}).json()
    assert proj["slug"] == "synth-stale-api"

    # Offline billing + deployment poll replay (zero live network)
    with offline_poller_replay(
        monkeypatch,
        fly_apps=fly_apps,
        machines_by_app={"synth-stale-api": scen_bill["machines_by_app"]["synth-stale-api"]},
        volumes_by_app={"synth-stale-api": scen_bill["volumes_by_app"]["synth-stale-api"]},
        railway_projects=scen_dep["railway_poll_1"],
    ):
        assert client.post("/api/deployments/refresh").status_code == 200
        assert client.post("/api/budget/refresh").status_code == 200

    # Ingest Suim per-project spend rollup + Anthropic CSV
    rollup = {
        "rollup_key": "synth-stale-api|2026-12-30T00:00:00+00:00|2026-12-30T01:00:00+00:00",
        "project_id": "synth-stale-api",
        "window_start": "2026-12-30T00:00:00+00:00",
        "window_end": "2026-12-30T01:00:00+00:00",
        "cost_usd": 2.50,
        "input_tokens": 100_000,
        "output_tokens": 10_000,
    }
    assert client.post("/api/spend", json=rollup).status_code == 200
    csv_text = build_dynamic_anthropic_csv()
    assert client.post(
        "/api/usage/import",
        files={"file": ("usage.csv", csv_text.encode("utf-8"), "text/csv")},
    ).status_code == 200

    # Sync RIALU-001 backfill and verify stable ID resolution + deploy_history linking without mutating legacy rows
    with db_mod.db() as conn:
        # Confirm DEF-DB-01: poller still wrote 0 rows to deploy_history
        assert conn.execute("SELECT COUNT(*) FROM deploy_history").fetchone()[0] == 0
        # Insert synthetic deploy_history row to verify RIALU-001 stable linking seam
        conn.execute(
            """
            INSERT INTO deploy_history (service_name, platform, result, commit_hash, deployed_at)
            VALUES ('synth-stale-api', 'flyio', 'complete', 'deadbeef', '2026-12-30 10:00:00')
            """
        )
        sync_res = sync_legacy_backfill(conn)
        assert sync_res["v2_projects_inserted"] >= 1
        assert sync_res["deploy_links_inserted"] == 1

        resolved_by_id = resolve_alias(
            conn,
            entity_type="project",
            alias_kind="legacy_project_id",
            alias_value=str(proj["id"]),
        )
        resolved_by_slug = resolve_alias(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value="synth-stale-api",
        )
        assert resolved_by_id == resolved_by_slug and resolved_by_id is not None
        assert project_for_slug(conn, "synth-stale-api") == proj["id"]

        link = conn.execute(
            "SELECT project_uid, service_name, platform FROM v2_deploy_links WHERE service_name='synth-stale-api'"
        ).fetchone()
        assert link is not None
        assert link["project_uid"] == resolved_by_id
        assert link["platform"] == "flyio"

        # Legacy billing & spend tables preserved intact
        assert conn.execute("SELECT COUNT(*) FROM budget WHERE service_name='synth-stale-api'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM project_spend WHERE project_id='synth-stale-api'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM anthropic_usage").fetchone()[0] == 2


def test_w3_int_06_no_live_control_no_commercial_surface_and_contract_schema_valid():
    """Combined candidate keeps privileged controls isolated, zero commercial files, and valid 2.2.0 schema."""
    schema = json.loads((REPO_ROOT / "docs/v2/contracts/policy-schema-v2.json").read_text(encoding="utf-8"))
    contract = json.loads((REPO_ROOT / "docs/v2/contracts/policy-v2.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(contract)
    assert contract["schema_version"] == "2.2.0"

    # Control surfaces remain explicitly isolated in RIALU-001 capability inventory
    isolated = {(c.category, c.name) for c in ALL_CAPABILITIES if c.disposition == "isolate"}
    assert ("v1_table", "agent_actions") in isolated
    assert ("v1_table", "terminal_sessions") in isolated
    assert any(cat == "router" and name.startswith("machines ") for cat, name in isolated)
    assert any(cat == "router" and name.startswith("sentinel ") for cat, name in isolated)
    assert any(cat == "router" and name.startswith("main.py ") for cat, name in isolated)

    # Zero competing commercial code/harness files in repository tree
    commercial_paths = [
        p for p in REPO_ROOT.rglob("*")
        if ".git" not in p.parts and "commercial" in p.name.lower()
    ]
    assert commercial_paths == []


def test_w3_int_07_documented_semantic_parity_gaps_between_001_seam_and_r2_model():
    """Explicitly characterizes known semantic parity gaps deferred until accepted R2 + 001-R1."""
    seam_fields = {f.name for f in dataclasses.fields(SimulatedAuthorityReceipt)}
    grant_fields = {f.name for f in dataclasses.fields(Grant)}

    # Fields required by R2 Grant that are intentionally absent from RIALU-001's interim simulated receipt
    expected_parity_gap_fields = {
        "approved_device_id",
        "surface",
        "binding_digest",
        "approval_epoch",
        "publication_epoch",
        "expires_at",
        "executor_role",
        "budget_approval_id",
        "immutable_extract_digest",
        "recovery_scope",
        "bound_run_id",
    }
    assert expected_parity_gap_fields.issubset(grant_fields)
    assert seam_fields.isdisjoint(expected_parity_gap_fields)

    # RIALU-001 scheduler claim states do not yet model R2's launch_uncertain state
    assert "launch_uncertain" not in SCHEDULER_CLAIM_STATES
