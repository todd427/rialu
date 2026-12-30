"""
tests/v2/test_rialu_001_g4_verdicts_and_dec001.py — G4 acceptance & DEC-001 seam tests.

Verifies:
- Accepting a failed/negative experiment leaves scientific_verdict='negative'
  (never becomes a pass) AND leaves the project open
- Missing report NEVER becomes a positive scientific verdict
- Closing a project requires its own explicit recorded closure decision
- DEC-001 W0 / storage half of W1 seam:
  - Stable scoped typed decision key, value, value_type, unit
  - Immutable revisions (DB triggers reject in-place UPDATE/DELETE)
  - Supersession edges, effective vs recorded UTC, and unknown effective date
    preserved as SQL NULL (never invented)
  - CAS expected_parent_revision_uid & expected_version checks
  - Idempotent exact replay vs conflicting replay rejection
  - Impact ledger seam tracking affected documents and reconciliation state
  - Fail-closed inert simulated authority denies approved/revoked writes by default
  - Non-authority signals (hosted_session, held_job_proposal, etc.) denied even
    in test-only simulated adapter
  - Zero production funding seed rows created by migrations
- Schema ER/state diagrams and disposable rollback runbook present in docs/v2/data-model.md
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
import pytest

from db import db, init_db
from v2_records import (
    ClosureDecisionRequiredError,
    DEFAULT_INERT_AUTHORITY,
    DecisionCASConflictError,
    DecisionIdempotencyConflictError,
    MissingReportVerdictError,
    SimulatedAuthorityDeniedError,
    SimulatedAuthorityReceipt,
    SimulatedPrivateAuthority,
    append_decision_revision,
    create_decision_register,
    create_project,
    create_run,
    get_decision,
    list_decision_impacts,
    list_decision_revisions,
    record_decision_impact,
    record_owner_disposition,
    record_result,
    transition_project_lifecycle,
    transition_run_execution,
    update_impact_state,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_g4_accept_failed_experiment_while_project_remains_open_and_explicit_closure():
    init_db(include_v2=True)
    with db() as conn:
        prj = create_project(conn, name="Synthetic Experiment Project", lifecycle_state="development")
        run = create_run(conn, project_uid=prj["project_uid"])

        # Run completes (or fails) with a negative scientific outcome
        run = transition_run_execution(
            conn,
            run_uid=run["run_uid"],
            target_state="running",
            expected_version=run["version"],
            source_event_id="g4-start",
            producer="worker-sim",
        )
        run = transition_run_execution(
            conn,
            run_uid=run["run_uid"],
            target_state="failed",
            expected_version=run["version"],
            source_event_id="g4-fail",
            producer="worker-sim",
        )

        # Missing report NEVER becomes positive
        with pytest.raises(MissingReportVerdictError):
            record_result(
                conn,
                project_uid=prj["project_uid"],
                run_uid=run["run_uid"],
                scientific_verdict="positive",
                report_present=False,
            )

        # Record negative scientific result with report evidence
        res = record_result(
            conn,
            project_uid=prj["project_uid"],
            run_uid=run["run_uid"],
            scientific_verdict="negative",
            report_present=True,
            report_sha256="sha256:neg-report-001",
            metrics={"accuracy": 0.41},
            evidence_refs=["artifact:eval-neg-001"],
        )
        assert res["scientific_verdict"] == "negative"

        # Owner accepts the negative experiment: verdict MUST stay 'negative' and project MUST stay open
        accepted = record_owner_disposition(
            conn,
            result_uid=res["result_uid"],
            owner_disposition="accepted",
            expected_version=res["version"],
            actor_id="owner-sim",
            reason="Hypothesis falsified; keep project open for follow-on architecture.",
            owner_notes="Negative result accepted as valid finding.",
        )
        assert accepted["owner_disposition"] == "accepted"
        assert accepted["scientific_verdict"] == "negative"

        prj_row = conn.execute(
            "SELECT lifecycle_state, closure_decision_uid, version FROM v2_projects WHERE project_uid = ?",
            (prj["project_uid"],),
        ).fetchone()
        assert prj_row["lifecycle_state"] == "development"
        assert prj_row["closure_decision_uid"] is None

        # Attempting to close project without an explicit recorded closure decision fails
        with pytest.raises(ClosureDecisionRequiredError):
            transition_project_lifecycle(
                conn,
                project_uid=prj["project_uid"],
                target_state="closed",
                expected_version=prj_row["version"],
                actor_id="owner-sim",
            )

        # Record an explicit project closure decision and then close project
        closure_dec = create_decision_register(
            conn,
            decision_key="sim.project.closure.exp1",
            scope="project",
            subject="closure",
            project_uid=prj["project_uid"],
        )
        closed_prj = transition_project_lifecycle(
            conn,
            project_uid=prj["project_uid"],
            target_state="closed",
            expected_version=prj_row["version"],
            actor_id="owner-sim",
            closure_decision_uid=closure_dec["decision_uid"],
        )
        assert closed_prj["lifecycle_state"] == "closed"
        assert closed_prj["closure_decision_uid"] == closure_dec["decision_uid"]


def test_g4_dec001_storage_seam_immutability_cas_idempotency_and_inert_authority():
    init_db(include_v2=True)
    with db() as conn:
        # Zero production funding rows seeded on init
        assert conn.execute("SELECT COUNT(*) FROM v2_decisions").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM v2_decision_revisions").fetchone()[0] == 0

        # Register a synthetic scoped decision key
        dec = create_decision_register(
            conn,
            decision_key="sim.programme.budget.cap",
            scope="programme",
            subject="synthetic_cap",
            tenant_scope="sim-tenant-a",
        )
        assert dec["active_revision_uid"] is None
        assert dec["version"] == 1

        # Tenant isolation on lookup
        assert get_decision(conn, "sim.programme.budget.cap", tenant_scope="sim-tenant-a") is not None
        assert get_decision(conn, "sim.programme.budget.cap", tenant_scope="sim-tenant-b") is None

        # Non-privileged caller may submit a proposal with unknown effective_from_utc=None
        prop = append_decision_revision(
            conn,
            decision_key="sim.programme.budget.cap",
            value=100,
            value_type="currency",
            unit="EUR",
            state="proposal",
            idempotency_key="dec-prop-1",
            effective_from_utc=None,  # Unknown original effective date MUST stay NULL
            recorded_at_utc="2026-12-30T14:00:00Z",
            source_refs=["doc:synthetic-brief-1"],
            reason="Initial synthetic proposal",
        )
        assert prop["state"] == "proposal"
        assert prop["effective_from_utc"] is None
        assert prop["recorded_at_utc"] == "2026-12-30T14:00:00.000Z"
        assert prop["unit"] == "EUR"
        assert prop["value"] == 100

        # Default inert authority adapter is strictly fail-closed for approved/revoked writes
        assert DEFAULT_INERT_AUTHORITY.privileged_authority_active is False
        with pytest.raises(SimulatedAuthorityDeniedError, match="fail-closed"):
            append_decision_revision(
                conn,
                decision_key="sim.programme.budget.cap",
                value=100,
                value_type="currency",
                unit="EUR",
                state="approved",
                idempotency_key="dec-app-denied-1",
            )

        # Even with test-only simulated adapter, non-authority signals are denied
        sim_auth = SimulatedPrivateAuthority(allowed_approvers=frozenset({"owner-sim"}))
        hosted_receipt = SimulatedAuthorityReceipt(
            receipt_id="rcpt-bad-1",
            approver_id="owner-sim",
            authority_scope="programme",
            action="decision.approved",
            subject_ref="sim.programme.budget.cap",
            source_signal="hosted_session",
        )
        with pytest.raises(SimulatedAuthorityDeniedError, match="Non-authority signal"):
            append_decision_revision(
                conn,
                decision_key="sim.programme.budget.cap",
                value=100,
                value_type="currency",
                unit="EUR",
                state="approved",
                idempotency_key="dec-app-denied-2",
                authority=sim_auth,
                authority_receipt=hosted_receipt,
            )

        # Explicit test-only simulated receipt stores approved revision #1 (still keeping unknown effective_from_utc=None)
        good_receipt_1 = SimulatedAuthorityReceipt(
            receipt_id="rcpt-sim-1",
            approver_id="owner-sim",
            authority_scope="programme",
            action="decision.approved",
            subject_ref="sim.programme.budget.cap",
        )
        rev1 = append_decision_revision(
            conn,
            decision_key="sim.programme.budget.cap",
            value=100,
            value_type="currency",
            unit="EUR",
            state="approved",
            idempotency_key="dec-app-1",
            effective_from_utc=None,
            recorded_at_utc="2026-12-30T14:05:00Z",
            expected_version=2,
            reason="Simulated storage test approval",
            authority=sim_auth,
            authority_receipt=good_receipt_1,
        )
        assert rev1["state"] == "approved"
        assert rev1["effective_from_utc"] is None
        assert rev1["approver_id"] == "owner-sim"
        assert rev1["authority_mode"] == "simulated_test_only"

        # Exact replay of idempotency_key deduplicates cleanly
        rev1_replay = append_decision_revision(
            conn,
            decision_key="sim.programme.budget.cap",
            value=100,
            value_type="currency",
            unit="EUR",
            state="approved",
            idempotency_key="dec-app-1",
            effective_from_utc=None,
            expected_version=2,
            reason="Simulated storage test approval",
            authority=sim_auth,
            authority_receipt=good_receipt_1,
        )
        assert rev1_replay["deduplicated"] is True
        assert rev1_replay["revision_uid"] == rev1["revision_uid"]

        # Conflicting replay under same idempotency_key raises DecisionIdempotencyConflictError
        with pytest.raises(DecisionIdempotencyConflictError):
            append_decision_revision(
                conn,
                decision_key="sim.programme.budget.cap",
                value=999,
                value_type="currency",
                unit="EUR",
                state="approved",
                idempotency_key="dec-app-1",
                authority=sim_auth,
                authority_receipt=good_receipt_1,
            )

        # Immutable revision: SQLite triggers reject in-place UPDATE and DELETE
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute(
                "UPDATE v2_decision_revisions SET value_json = '999' WHERE revision_uid = ?",
                (rev1["revision_uid"],),
            )
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute(
                "DELETE FROM v2_decision_revisions WHERE revision_uid = ?",
                (rev1["revision_uid"],),
            )

        # CAS mismatch on expected_parent_revision_uid fails cleanly
        with pytest.raises(DecisionCASConflictError):
            append_decision_revision(
                conn,
                decision_key="sim.programme.budget.cap",
                value=200,
                value_type="currency",
                unit="EUR",
                state="approved",
                idempotency_key="dec-app-cas-fail",
                expected_parent_revision_uid="drv_wrong_parent",
                authority=sim_auth,
                authority_receipt=good_receipt_1,
            )

        # Supersede rev1 with rev2 carrying explicit effective_from_utc and supersedes edge
        rev2 = append_decision_revision(
            conn,
            decision_key="sim.programme.budget.cap",
            value=200,
            value_type="currency",
            unit="EUR",
            state="approved",
            idempotency_key="dec-app-2",
            effective_from_utc="2027-01-01T00:00:00Z",
            recorded_at_utc="2026-12-30T14:10:00Z",
            supersedes_revision_uid=rev1["revision_uid"],
            expected_parent_revision_uid=rev1["revision_uid"],
            reason="Superseding cap for next phase",
            authority=sim_auth,
            authority_receipt=good_receipt_1,
        )
        assert rev2["supersedes_revision_uid"] == rev1["revision_uid"]
        assert rev2["effective_from_utc"] == "2027-01-01T00:00:00.000Z"
        assert get_decision(conn, "sim.programme.budget.cap")["active_revision_uid"] == rev2["revision_uid"]
        assert len(list_decision_revisions(conn, "sim.programme.budget.cap")) == 3

        # Impact ledger seam: record affected document, update with CAS, reject stale CAS
        imp = record_decision_impact(
            conn,
            decision_key="sim.programme.budget.cap",
            revision_uid=rev2["revision_uid"],
            document_ref="docs/synthetic-plan.md",
            expected_revision="rev-2",
            proposed_amendment="Update synthetic cap from 100 EUR to 200 EUR.",
        )
        assert imp["reconciled_state"] == "pending_review"
        imp_ack = update_impact_state(
            conn,
            impact_uid=imp["impact_uid"],
            reconciled_state="reconciled",
            expected_version=imp["version"],
            reviewer_id="owner-sim",
        )
        assert imp_ack["reconciled_state"] == "reconciled"
        with pytest.raises(DecisionCASConflictError):
            update_impact_state(
                conn,
                impact_uid=imp["impact_uid"],
                reconciled_state="disputed",
                expected_version=1,
                reviewer_id="owner-sim",
            )
        assert len(list_decision_impacts(conn, "sim.programme.budget.cap")) == 1


def test_g4_simulated_authority_fail_closed_edge_cases():
    sim_auth = SimulatedPrivateAuthority(allowed_approvers=frozenset({"owner-sim"}))
    # Missing receipt
    with pytest.raises(SimulatedAuthorityDeniedError):
        sim_auth.verify(action="decision.approved", subject_ref="k", receipt=None)
    # Non-simulated receipt rejected
    with pytest.raises(SimulatedAuthorityDeniedError):
        sim_auth.verify(
            action="decision.approved",
            subject_ref="k",
            receipt=SimulatedAuthorityReceipt("r1", "owner-sim", "s", "decision.approved", "k", simulated=False),
        )
    # Unauthorised approver rejected
    with pytest.raises(SimulatedAuthorityDeniedError):
        sim_auth.verify(
            action="decision.approved",
            subject_ref="k",
            receipt=SimulatedAuthorityReceipt("r2", "intruder", "s", "decision.approved", "k"),
        )
    # Action mismatch rejected
    with pytest.raises(SimulatedAuthorityDeniedError):
        sim_auth.verify(
            action="decision.approved",
            subject_ref="k",
            receipt=SimulatedAuthorityReceipt("r3", "owner-sim", "s", "decision.revoked", "k"),
        )
    # Subject mismatch rejected
    with pytest.raises(SimulatedAuthorityDeniedError):
        sim_auth.verify(
            action="decision.approved",
            subject_ref="k",
            receipt=SimulatedAuthorityReceipt("r4", "owner-sim", "s", "decision.approved", "other"),
        )


def test_g4_data_model_docs_contain_diagrams_and_disposable_runbook():
    doc_path = REPO_ROOT / "docs" / "v2" / "data-model.md"
    assert doc_path.exists()
    content = doc_path.read_text(encoding="utf-8")
    assert "```mermaid" in content
    assert "erDiagram" in content
    assert "stateDiagram-v2" in content
    assert "deploy_history" in content
    assert "rollback_v2_migrations" in content
    assert "No live or production migration is authorised" in content
