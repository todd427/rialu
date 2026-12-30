"""RIALU-002 G3 tests: All five decision proposal choices, DEC-001 state='proposal' only,
cited evidence IDs/versions, deferred date/tag retrieval, reopen/extend without rewriting
prior history, zero infrastructure provisioning, and denied-scope mutation blocking."""

from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

import db as db_mod
from v2_ideas import (
    DecisionProposalPolicyError,
    IdeasValidationError,
    ScopeAccessDeniedError,
    add_notebook_contribution,
    assistant_context,
    capture_idea,
    decision_key_for_subject,
    get_investigation,
    list_decision_proposals,
    list_deferred_items,
    open_investigation,
    owner_context,
    propose_decision,
    reopen_after_decision,
    snapshot_prohibited_infrastructure_counts,
    viewer_context,
)
from v2_records import (
    DEFAULT_INERT_AUTHORITY,
    SimulatedAuthorityDeniedError,
    append_decision_revision,
    create_project,
    list_decision_revisions,
)


def _init_disposable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    db_path = tmp_path / name
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    return db_path


def test_g3_01_exercise_all_five_decision_choices_with_zero_provisioning_and_immutable_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G3: Exercise all 5 choices (investigate_further, defer, reopen, abandon, reopen, extend_existing, create) with zero provisioning."""
    db_path = _init_disposable(tmp_path, monkeypatch, "g3_all_five.db")
    owner = owner_context()

    with db_mod.db() as conn:
        existing_prj = create_project(
            conn,
            name="Synth Existing Project For Extension",
            lifecycle_state="development",
        )
        infra_before = snapshot_prohibited_infrastructure_counts(conn)

        idea = capture_idea(conn, owner, idea_sentence="Can deterministic digests simplify benchmark triage?")
        inv = open_investigation(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            question="Does a canonical benchmark digest reduce manual triage time by 50%?",
            tags=["triage", "benchmarks"],
        )
        ev1 = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="feasibility",
            epistemic_kind="observation",
            claim_summary="Prototype digest reduced diff lines by 62% on synthetic runs.",
            provenance_source="owner_bench",
        )
        ev2 = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="risks",
            epistemic_kind="judgement",
            claim_summary="Need stable hash ordering for floating-point metrics.",
            provenance_source="owner_review",
        )

        # Choice 1: investigate_further
        p1 = propose_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            choice="investigate_further",
            rationale="Gather floating-point rounding invariance evidence before deciding.",
            reviewed_evidence_uids=[ev1["contribution_uid"], ev2["contribution_uid"]],
            next_investigation_focus="Verify IEEE-754 rounding tolerance across synthetic hosts.",
            idempotency_key="all5-p1",
            recorded_at_utc="2026-12-30T11:00:00Z",
        )
        assert p1["state"] == "proposal"
        assert p1["owner_disposition"] == "pending_private_owner_approval"
        assert p1["approver_id"] is None
        assert p1["revision_number"] == 1

        # Choice 2: defer (with date + tags)
        p2 = propose_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            choice="defer",
            rationale="Defer until Q2 telemetry schema settles.",
            reviewed_evidence_uids=[ev1["contribution_uid"]],
            revisit_at_utc="2027-04-01T08:00:00Z",
            defer_tags=["q2-revisit", "triage"],
            idempotency_key="all5-p2",
            recorded_at_utc="2026-12-30T11:05:00Z",
        )
        assert p2["revision_number"] == 2
        assert p2["supersedes_revision_uid"] == p1["revision_uid"]
        assert get_investigation(conn, owner, inv["investigation_uid"])["state"] == "deferred"

        # Deferred item is retrievable by date and by tag
        by_date = list_deferred_items(conn, owner, due_by_utc="2027-05-01T00:00:00Z")
        assert len(by_date) == 1 and by_date[0]["subject_uid"] == inv["investigation_uid"]
        by_tag = list_deferred_items(conn, owner, tag="q2-revisit")
        assert len(by_tag) == 1 and by_tag[0]["subject_uid"] == inv["investigation_uid"]
        assert list_deferred_items(conn, owner, due_by_utc="2027-03-01T00:00:00Z") == []

        # Reopen after defer without rewriting prior history
        reopen1 = reopen_after_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            reason="Telemetry schema landed early; resuming.",
        )
        assert reopen1["subject"]["state"] == "reopened"
        assert reopen1["prior_proposal_count_preserved"] == 2
        assert list_deferred_items(conn, owner) == []

        # Choice 3: abandon (preserves intellectual history)
        p3 = propose_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            choice="abandon",
            rationale="Abandon separate digest tool; revisit only if manual triage worsens.",
            reviewed_evidence_uids=[ev2["contribution_uid"]],
            idempotency_key="all5-p3",
            recorded_at_utc="2026-12-30T11:10:00Z",
        )
        assert p3["revision_number"] == 3
        assert get_investigation(conn, owner, inv["investigation_uid"])["state"] == "closed"

        # Reopen after abandon
        reopen2 = reopen_after_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            reason="Manual triage backlog doubled; reopening abandoned investigation.",
        )
        assert reopen2["subject"]["state"] == "reopened"
        assert reopen2["prior_proposal_count_preserved"] == 3

        # Choice 4: extend_existing (references existing v2_projects without mutating or provisioning)
        p4 = propose_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            choice="extend_existing",
            rationale="Extend existing synthetic project with digest module (proposal only).",
            reviewed_evidence_uids=[ev1["contribution_uid"], ev2["contribution_uid"]],
            existing_project_uid=existing_prj["project_uid"],
            idempotency_key="all5-p4",
            recorded_at_utc="2026-12-30T11:15:00Z",
        )
        assert p4["revision_number"] == 4
        assert p4["existing_project_uid"] == existing_prj["project_uid"]
        assert p4["project_preparation_ref"]["mode"] == "extend_existing_project"
        assert p4["project_preparation_ref"]["work_started"] is False
        assert p4["project_preparation_ref"]["project_provisioned"] is False

        # Choice 5: create (records future project preparation link only — creates ZERO projects/repos/jobs!)
        p5 = propose_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            choice="create",
            rationale="Alternative proposal: standalone digest library preparation link (proposal only).",
            reviewed_evidence_uids=[ev1["contribution_uid"]],
            intended_project_title="Synth Standalone Digest Library",
            idempotency_key="all5-p5",
            recorded_at_utc="2026-12-30T11:20:00Z",
        )
        assert p5["revision_number"] == 5
        assert p5["project_preparation_ref"]["mode"] == "create_new_project"
        assert p5["project_preparation_ref"]["work_started"] is False
        assert p5["project_preparation_ref"]["project_provisioned"] is False
        assert p5["project_preparation_ref"]["repo_created"] is False
        assert p5["project_preparation_ref"]["job_dispatched"] is False

        # Verify ALL 5 revisions preserved immutably in DEC-001 with state='proposal' ONLY
        history = list_decision_proposals(conn, owner, investigation_uid=inv["investigation_uid"])
        assert [h["choice"] for h in history] == [
            "investigate_further",
            "defer",
            "abandon",
            "extend_existing",
            "create",
        ]
        assert all(h["state"] == "proposal" for h in history)
        assert all(h["approver_id"] is None for h in history)
        assert all(h["owner_disposition"] == "pending_private_owner_approval" for h in history)

        # Verify ZERO infrastructure tables changed
        infra_after = snapshot_prohibited_infrastructure_counts(conn)
        assert infra_before == infra_after

        # Verify DEC-001 decision header still has active_revision_uid=None (never approved!)
        dkey = decision_key_for_subject("investigation", inv["investigation_uid"])
        dec_row = conn.execute("SELECT active_revision_uid FROM v2_decisions WHERE decision_key = ?", (dkey,)).fetchone()
        assert dec_row["active_revision_uid"] is None

        # Verify SQLite trigger blocks rewriting any prior revision
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE v2_decision_revisions SET reason = 'tampered' WHERE revision_uid = ?",
                (p1["revision_uid"],),
            )


def test_g3_02_privileged_approved_and_revoked_states_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Attempting approved/revoked fails closed in both v2_ideas and underlying inert DEC-001 seam."""
    _init_disposable(tmp_path, monkeypatch, "g3_inert.db")
    owner = owner_context()

    with db_mod.db() as conn:
        inv = open_investigation(conn, owner, question="Inert authority verification")
        ev = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="context",
            epistemic_kind="owner_prose",
            claim_summary="Baseline evidence",
            owner_prose="Evidence text",
        )
        # First create valid proposal so decision register exists
        prop = propose_decision(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            choice="investigate_further",
            rationale="Valid proposal",
            reviewed_evidence_uids=[ev["contribution_uid"]],
            idempotency_key="inert-valid",
        )
        assert prop["state"] == "proposal"

        # v2_ideas strictly refuses approved and revoked
        for bad_state in ("approved", "revoked"):
            with pytest.raises(DecisionProposalPolicyError):
                propose_decision(
                    conn,
                    owner,
                    investigation_uid=inv["investigation_uid"],
                    choice="create",
                    rationale="Attempted privileged write",
                    reviewed_evidence_uids=[ev["contribution_uid"]],
                    requested_state=bad_state,
                    idempotency_key=f"deny-{bad_state}",
                )

        # Underlying DEC-001 seam with DEFAULT_INERT_AUTHORITY also fails closed
        dkey = decision_key_for_subject("investigation", inv["investigation_uid"])
        for bad_state in ("approved", "revoked"):
            with pytest.raises(SimulatedAuthorityDeniedError):
                append_decision_revision(
                    conn,
                    decision_key=dkey,
                    value={"choice": "create"},
                    value_type="object",
                    state=bad_state,
                    idempotency_key=f"raw-deny-{bad_state}",
                    authority=DEFAULT_INERT_AUTHORITY,
                )

        revs = list_decision_revisions(conn, dkey)
        assert len(revs) == 1
        assert revs[0]["state"] == "proposal"


def test_g3_03_evidence_validation_and_denied_scope_cannot_mutate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Decision proposals require real cited evidence UIDs, and denied scopes cannot mutate any rows."""
    _init_disposable(tmp_path, monkeypatch, "g3_denied.db")
    owner = owner_context()

    with db_mod.db() as conn:
        inv = open_investigation(conn, owner, question="Scope & evidence validation check")
        ev = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="feasibility",
            epistemic_kind="observation",
            claim_summary="Observed metric",
            provenance_source="owner_direct",
        )

        # Missing or fabricated evidence UIDs fail closed
        with pytest.raises(IdeasValidationError):
            propose_decision(
                conn,
                owner,
                investigation_uid=inv["investigation_uid"],
                choice="abandon",
                rationale="No evidence cited",
                reviewed_evidence_uids=[],
                idempotency_key="bad-ev-empty",
            )
        with pytest.raises(IdeasValidationError):
            propose_decision(
                conn,
                owner,
                investigation_uid=inv["investigation_uid"],
                choice="abandon",
                rationale="Fabricated UID",
                reviewed_evidence_uids=["cnt_fabricated_does_not_exist"],
                idempotency_key="bad-ev-fake",
            )
        # Defer without date or tags fails closed
        with pytest.raises(IdeasValidationError):
            propose_decision(
                conn,
                owner,
                investigation_uid=inv["investigation_uid"],
                choice="defer",
                rationale="Missing date and tags",
                reviewed_evidence_uids=[ev["contribution_uid"]],
                idempotency_key="bad-defer",
            )
        # Extend existing with non-existent project fails closed without creating project
        with pytest.raises(LookupError):
            propose_decision(
                conn,
                owner,
                investigation_uid=inv["investigation_uid"],
                choice="extend_existing",
                rationale="Non-existent project",
                reviewed_evidence_uids=[ev["contribution_uid"]],
                existing_project_uid="prj_does_not_exist",
                idempotency_key="bad-ext",
            )

        # Non-owner assistant and read-only viewer CANNOT propose decisions or reopen
        asst = assistant_context(
            actor_id="synth-assistant-denied",
            assigned_investigation_uids={inv["investigation_uid"]},
        )
        viewer = viewer_context()
        for denied_ctx in (asst, viewer):
            with pytest.raises(ScopeAccessDeniedError):
                propose_decision(
                    conn,
                    denied_ctx,
                    investigation_uid=inv["investigation_uid"],
                    choice="abandon",
                    rationale="Unauthorized attempt",
                    reviewed_evidence_uids=[ev["contribution_uid"]],
                    idempotency_key=f"denied-{denied_ctx.actor_id}",
                )

        # Verify ZERO decision rows created by any failed or denied call
        assert conn.execute("SELECT COUNT(*) FROM v2_decisions").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM v2_decision_revisions").fetchone()[0] == 0


def test_g3_04_idempotent_decision_proposal_retry_and_restricted_defer_filtering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Idempotent decision proposal retry deduplicates cleanly; restricted deferred items stay hidden from assistants."""
    _init_disposable(tmp_path, monkeypatch, "g3_defer_scope.db")
    owner = owner_context()

    with db_mod.db() as conn:
        restricted_idea = capture_idea(
            conn,
            owner,
            idea_sentence="Restricted deferred strategy item.",
            access_classification="restricted",
            tags=["secret-q1"],
        )
        ev = add_notebook_contribution(
            conn,
            owner,
            idea_uid=restricted_idea["idea_uid"],
            domain="context",
            epistemic_kind="owner_prose",
            claim_summary="Restricted note",
            owner_prose="Owner restricted rationale evidence.",
            access_classification="restricted",
        )

        p1 = propose_decision(
            conn,
            owner,
            idea_uid=restricted_idea["idea_uid"],
            choice="defer",
            rationale="Defer restricted strategy item to Q2.",
            reviewed_evidence_uids=[ev["contribution_uid"]],
            revisit_at_utc="2027-04-15T10:00:00Z",
            defer_tags=["secret-q1"],
            idempotency_key="defer-idemp-1",
        )
        p2 = propose_decision(
            conn,
            owner,
            idea_uid=restricted_idea["idea_uid"],
            choice="defer",
            rationale="Defer restricted strategy item to Q2.",
            reviewed_evidence_uids=[ev["contribution_uid"]],
            revisit_at_utc="2027-04-15T10:00:00Z",
            defer_tags=["secret-q1"],
            idempotency_key="defer-idemp-1",
        )
        assert p1["deduplicated"] is False
        assert p2["deduplicated"] is True
        assert p1["revision_uid"] == p2["revision_uid"]

        # Conflicting replay with same idempotency_key must still raise DecisionIdempotencyConflictError
        from v2_records import DecisionIdempotencyConflictError
        with pytest.raises(DecisionIdempotencyConflictError):
            propose_decision(
                conn,
                owner,
                idea_uid=restricted_idea["idea_uid"],
                choice="defer",
                rationale="Conflicting rationale under same key.",
                reviewed_evidence_uids=[ev["contribution_uid"]],
                revisit_at_utc="2027-04-15T10:00:00Z",
                defer_tags=["secret-q1"],
                idempotency_key="defer-idemp-1",
            )

        # Owner sees deferred item; assistant sees ZERO items (zero leakage)
        assert len(list_deferred_items(conn, owner, tag="secret-q1")) == 1
        asst = assistant_context(actor_id="synth-asst-no-restricted")
        assert list_deferred_items(conn, asst, tag="secret-q1") == []
        assert list_deferred_items(conn, asst, due_by_utc="2028-01-01T00:00:00Z") == []


def test_g3_05_tag_only_deferral_date_window_and_reopen_persistence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Tag-only deferral, due_after/due_by window, and decision history survive SQLite connection reopen."""
    db_path = _init_disposable(tmp_path, monkeypatch, "g3_reopen_persist.db")
    owner = owner_context()

    with db_mod.db() as conn:
        idea = capture_idea(conn, owner, idea_sentence="Tag-only deferred idea without fixed date.", tags=["hardware-wait"])
        ev = add_notebook_contribution(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            domain="context",
            epistemic_kind="owner_prose",
            claim_summary="Waiting on synthetic hardware profile",
            owner_prose="Revisit once new synthetic thermal profiles arrive.",
        )
        propose_decision(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            choice="defer",
            rationale="Tag-only deferral until hardware-wait milestone.",
            reviewed_evidence_uids=[ev["contribution_uid"]],
            revisit_at_utc=None,
            defer_tags=["hardware-wait"],
            idempotency_key="tag-only-defer-1",
        )

    # Reopen a completely new SQLite connection to verify persistence
    conn2 = sqlite3.connect(str(db_path))
    conn2.row_factory = sqlite3.Row
    try:
        by_tag = list_deferred_items(conn2, owner, tag="hardware-wait")
        assert len(by_tag) == 1
        assert by_tag[0]["revisit_at_utc"] is None
        assert "hardware-wait" in by_tag[0]["defer_tags"]
        # Date-bounded query excludes dateless tag-only items cleanly
        assert list_deferred_items(conn2, owner, due_after_utc="2027-01-01T00:00:00Z") == []
        # History persisted cleanly across reconnect
        hist = list_decision_proposals(conn2, owner, idea_uid=idea["idea_uid"])
        assert len(hist) == 1 and hist[0]["state"] == "proposal"
    finally:
        conn2.close()

