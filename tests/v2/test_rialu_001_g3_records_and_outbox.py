"""
tests/v2/test_rialu_001_g3_records_and_outbox.py — G3 acceptance tests.

Verifies:
- Explicit identities across programme, idea, investigation, contribution,
  project, multiple repositories per project, independent worktrees, workstream,
  brief revision, job proposal, run, attempt, session, machine, resource
  allocation, result, and publication record
- Observations & provenance stored separately from owner-authored prose
- Three simultaneous runs of the same project across distinct worktrees/hosts
  and two attempts at one brief revision remain distinct with retry ancestry
- Agent switch creates a distinct session on the same run/attempt
- Duplicate vs conflicting event replay (idempotency vs IdempotencyConflictError)
- Late / out-of-order execution events recorded without reopening terminal runs
- Terminal immutability across finished/stopped/failed/cancelled/superseded
- Append-only immutability on v2_events and v2_corrections (DB triggers + correction link)
- Stale expected_version CAS raises OptimisticLockError (no last-writer-wins)
- Interrupted/rolled-back SQLite transaction leaves totals and outbox consistent
- Atomic outbox emission, delivery/retry/dead-letter transitions, and secret-hygiene rejection
- Deterministic keyset cursor pagination across runs, events, and outbox
- Held job proposal never confers execution authority (both DB CHECK and guard)
"""

from __future__ import annotations

import sqlite3
import pytest

from db import db, init_db
from v2_records import (
    HeldJobAuthorityError,
    IdempotencyConflictError,
    InvalidTransitionError,
    OptimisticLockError,
    OutboxConflictError,
    RepositoryError,
    SecretHygieneError,
    add_contribution,
    add_repository,
    add_worktree,
    assert_proposal_cannot_authorise_execution,
    create_attempt,
    create_brief_revision,
    create_idea,
    create_investigation,
    create_job_proposal,
    create_programme,
    create_project,
    create_publication_record,
    create_resource_allocation,
    create_run,
    create_session,
    create_workstream,
    enqueue_outbox_event,
    list_events,
    list_outbox_events,
    list_runs_for_project,
    mark_outbox_delivered,
    mark_outbox_failed,
    record_correction,
    record_event,
    record_result,
    register_machine,
    transition_publication,
    transition_run_claim,
    transition_run_execution,
)


def _build_research_graph(conn: sqlite3.Connection) -> dict:
    prg = create_programme(conn, name="Synthetic Research Programme")
    idea = create_idea(conn, title="Idea without repo or hardware", programme_uid=prg["programme_uid"], owner_prose="Owner hypothesis")
    inv = create_investigation(conn, question="Does hypothesis hold?", idea_uid=idea["idea_uid"], programme_uid=prg["programme_uid"])
    prj = create_project(conn, name="Unified Project", programme_uid=prg["programme_uid"], investigation_uid=inv["investigation_uid"])

    # Multiple repositories per project
    repo_a = add_repository(conn, project_uid=prj["project_uid"], full_name="org/core-sim", is_primary=True)
    repo_b = add_repository(conn, project_uid=prj["project_uid"], full_name="org/eval-harness", is_primary=False)

    # Distinct machines & independent worktrees
    m1 = register_machine(conn, machine_name="sim-host-1", host_boot_id="boot-1", observed_liveness="alive")
    m2 = register_machine(conn, machine_name="sim-host-2", host_boot_id="boot-2", observed_liveness="alive")
    wt1 = add_worktree(conn, repository_uid=repo_a["repository_uid"], machine_uid=m1["machine_uid"], host_name="sim-host-1", worktree_path="/work/wt-1", branch_name="exp/a")
    wt2 = add_worktree(conn, repository_uid=repo_a["repository_uid"], machine_uid=m1["machine_uid"], host_name="sim-host-1", worktree_path="/work/wt-2", branch_name="exp/b")
    wt3 = add_worktree(conn, repository_uid=repo_b["repository_uid"], machine_uid=m2["machine_uid"], host_name="sim-host-2", worktree_path="/work/wt-3", branch_name="exp/c")

    ws = create_workstream(conn, project_uid=prj["project_uid"], title="Evaluation Workstream")
    brv = create_brief_revision(
        conn,
        project_uid=prj["project_uid"],
        workstream_uid=ws["workstream_uid"],
        repository_uid=repo_a["repository_uid"],
        repo_full_name="org/core-sim",
        brief_path="briefs/EXP-001.md",
        content_sha256="sha256:brief-rev-1",
        scan_status="ready",
        commit_sha="deadbeef01",
    )
    return {
        "programme": prg,
        "idea": idea,
        "investigation": inv,
        "project": prj,
        "repo_a": repo_a,
        "repo_b": repo_b,
        "m1": m1,
        "m2": m2,
        "wt1": wt1,
        "wt2": wt2,
        "wt3": wt3,
        "workstream": ws,
        "brief_rev": brv,
    }


def test_g3_three_simultaneous_runs_and_two_attempts_remain_distinct():
    init_db(include_v2=True)
    with db() as conn:
        g = _build_research_graph(conn)
        prj_uid = g["project"]["project_uid"]
        brv_uid = g["brief_rev"]["brief_revision_uid"]

        # Proposals arrive held and never confer authority
        prop = create_job_proposal(
            conn,
            project_uid=prj_uid,
            brief_revision_uid=brv_uid,
            repository_uid=g["repo_a"]["repository_uid"],
            worktree_uid=g["wt1"]["worktree_uid"],
            title="Synthetic benchmark job",
            command_spec={"cmd": "pytest", "args": ["-q"]},
            proposed_by="assistant-a",
        )
        assert prop["state"] == "held"
        assert prop["authority_conferred"] == 0
        with pytest.raises(HeldJobAuthorityError):
            assert_proposal_cannot_authorise_execution(conn, prop["proposal_uid"])

        # DB CHECK constraint also prevents setting authority_conferred != 0
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE v2_job_proposals SET authority_conferred = 1 WHERE proposal_uid = ?",
                (prop["proposal_uid"],),
            )

        # 3 simultaneous runs of the same project across distinct worktrees & hosts
        r1 = create_run(conn, project_uid=prj_uid, proposal_uid=prop["proposal_uid"], brief_revision_uid=brv_uid, worktree_uid=g["wt1"]["worktree_uid"], machine_uid=g["m1"]["machine_uid"], created_at_utc="2026-12-30T10:00:01Z")
        r2 = create_run(conn, project_uid=prj_uid, proposal_uid=prop["proposal_uid"], brief_revision_uid=brv_uid, worktree_uid=g["wt2"]["worktree_uid"], machine_uid=g["m1"]["machine_uid"], created_at_utc="2026-12-30T10:00:02Z")
        r3 = create_run(conn, project_uid=prj_uid, proposal_uid=prop["proposal_uid"], brief_revision_uid=brv_uid, worktree_uid=g["wt3"]["worktree_uid"], machine_uid=g["m2"]["machine_uid"], created_at_utc="2026-12-30T10:00:03Z")

        assert len({r1["run_uid"], r2["run_uid"], r3["run_uid"]}) == 3

        # Separate scheduler claim axis from execution axis
        r1 = transition_run_claim(conn, run_uid=r1["run_uid"], target_claim_state="claimed", expected_version=r1["version"])
        assert r1["scheduler_claim_state"] == "claimed"
        assert r1["execution_state"] == "pending"

        # Two attempts at one brief revision with intact retry ancestry
        att1 = create_attempt(conn, run_uid=r1["run_uid"], brief_revision_uid=brv_uid, claim_ref="clm-1", grant_ref="grt-1")
        att2 = create_attempt(conn, run_uid=r1["run_uid"], brief_revision_uid=brv_uid, parent_attempt_uid=att1["attempt_uid"], claim_ref="clm-2", grant_ref="grt-2")
        assert att1["attempt_uid"] != att2["attempt_uid"]
        assert att1["attempt_number"] == 1
        assert att2["attempt_number"] == 2
        assert att2["parent_attempt_uid"] == att1["attempt_uid"]

        # Agent switch creates a new session_uid linked to the same run/attempt
        s1 = create_session(conn, project_uid=prj_uid, run_uid=r1["run_uid"], attempt_uid=att2["attempt_uid"], machine_uid=g["m1"]["machine_uid"], worktree_uid=g["wt1"]["worktree_uid"], agent_kind="claude_code", agent_id="ag-1", host_boot_id="boot-1", process_generation="gen-1")
        s2 = create_session(conn, project_uid=prj_uid, run_uid=r1["run_uid"], attempt_uid=att2["attempt_uid"], machine_uid=g["m1"]["machine_uid"], worktree_uid=g["wt1"]["worktree_uid"], agent_kind="codex", agent_id="ag-2", host_boot_id="boot-1", process_generation="gen-2")
        assert s1["session_uid"] != s2["session_uid"]
        assert s1["run_uid"] == s2["run_uid"] == r1["run_uid"]

        # Resource allocation & publication record (starts not_requested, never auto-published)
        alloc = create_resource_allocation(conn, machine_uid=g["m1"]["machine_uid"], project_uid=prj_uid, run_uid=r1["run_uid"], evidence_source="timire-sim", cpu_cores=4, memory_gb=16, gpu_indices=[0])
        assert alloc["allocation_uid"].startswith("alc_")

        res = record_result(conn, project_uid=prj_uid, run_uid=r1["run_uid"], attempt_uid=att2["attempt_uid"], scientific_verdict="inconclusive", report_present=True, report_sha256="sha256:rep1")
        pub = create_publication_record(conn, project_uid=prj_uid, result_uid=res["result_uid"], extract_sha256="sha256:ext1")
        assert pub["publication_approval"] == "not_requested"
        pub = transition_publication(conn, publication_uid=pub["publication_uid"], target_state="draft", expected_version=pub["version"])
        pub = transition_publication(conn, publication_uid=pub["publication_uid"], target_state="pending_review", expected_version=pub["version"])
        with pytest.raises(InvalidTransitionError, match="approval_ref"):
            transition_publication(conn, publication_uid=pub["publication_uid"], target_state="approved", expected_version=pub["version"])

        # Deterministic pagination over runs
        page1 = list_runs_for_project(conn, prj_uid, limit=2)
        assert len(page1["items"]) == 2
        assert page1["has_more"] is True
        page2 = list_runs_for_project(conn, prj_uid, limit=2, cursor=page1["next_cursor"])
        assert len(page2["items"]) == 1
        assert page2["has_more"] is False
        assert [x["run_uid"] for x in page1["items"] + page2["items"]] == [r1["run_uid"], r2["run_uid"], r3["run_uid"]]


def test_g3_observations_separated_from_owner_prose():
    init_db(include_v2=True)
    with db() as conn:
        g = _build_research_graph(conn)
        inv_uid = g["investigation"]["investigation_uid"]

        # Owner may write owner_prose
        c_owner = add_contribution(
            conn,
            author_kind="owner",
            author_id="owner-sim",
            provenance_source="owner_console",
            investigation_uid=inv_uid,
            owner_prose="Owner synthesis note",
        )
        assert c_owner["owner_prose"] == "Owner synthesis note"

        # Assistant may record observations/provenance, NEVER owner_prose
        with pytest.raises(RepositoryError, match="owner_prose"):
            add_contribution(
                conn,
                author_kind="assistant",
                author_id="assistant-a",
                provenance_source="mcp_handover",
                investigation_uid=inv_uid,
                owner_prose="Should be rejected",
            )

        c_obs = add_contribution(
            conn,
            author_kind="assistant",
            author_id="assistant-a",
            provenance_source="mcp_handover",
            investigation_uid=inv_uid,
            observation={"claim": "disagreement with prior summary", "citations": ["git:abc"]},
            confidence=0.75,
            supersedes_uid=c_owner["contribution_uid"],
        )
        assert c_obs["owner_prose"] is None
        assert c_obs["observation"]["claim"] == "disagreement with prior summary"


def test_g3_late_events_duplicate_vs_conflicting_replay_cas_and_immutability():
    init_db(include_v2=True)
    with db() as conn:
        g = _build_research_graph(conn)
        run = create_run(conn, project_uid=g["project"]["project_uid"])

        # Start -> running -> finished
        run = transition_run_execution(
            conn,
            run_uid=run["run_uid"],
            target_state="running",
            expected_version=run["version"],
            source_event_id="ev-start-1",
            producer="worker-1",
            occurred_at_utc="2026-12-30T11:00:00Z",
        )
        assert run["execution_state"] == "running"
        assert run["applied"] is True

        # Exact duplicate delivery deduplicates cleanly without bumping version or outbox
        outbox_before = conn.execute("SELECT COUNT(*) FROM v2_outbox_events").fetchone()[0]
        dup = transition_run_execution(
            conn,
            run_uid=run["run_uid"],
            target_state="running",
            expected_version=run["version"],
            source_event_id="ev-start-1",
            producer="worker-1",
            occurred_at_utc="2026-12-30T11:00:00Z",
        )
        assert dup["event"]["deduplicated"] is True
        assert dup["version"] == run["version"]
        assert conn.execute("SELECT COUNT(*) FROM v2_outbox_events").fetchone()[0] == outbox_before

        # Conflicting replay under same (producer, source_event_id) raises IdempotencyConflictError
        with pytest.raises(IdempotencyConflictError):
            transition_run_execution(
                conn,
                run_uid=run["run_uid"],
                target_state="failed",
                expected_version=run["version"],
                source_event_id="ev-start-1",
                producer="worker-1",
            )

        # Stale expected_version raises OptimisticLockError (no last-writer-wins)
        with pytest.raises(OptimisticLockError):
            transition_run_execution(
                conn,
                run_uid=run["run_uid"],
                target_state="finished",
                expected_version=run["version"] - 1,
                source_event_id="ev-stale-1",
                producer="worker-1",
            )

        # Finish cleanly
        run = transition_run_execution(
            conn,
            run_uid=run["run_uid"],
            target_state="finished",
            expected_version=run["version"],
            source_event_id="ev-finish-1",
            producer="worker-1",
            occurred_at_utc="2026-12-30T11:05:00Z",
        )
        assert run["execution_state"] == "finished"

        # Late/out-of-order 'starting' event is recorded in v2_events WITHOUT reopening terminal run
        late = transition_run_execution(
            conn,
            run_uid=run["run_uid"],
            target_state="starting",
            expected_version=run["version"],
            source_event_id="ev-late-start-1",
            producer="worker-1",
            occurred_at_utc="2026-12-30T10:59:55Z",
            ingested_at_utc="2026-12-30T11:06:00Z",
        )
        assert late["execution_state"] == "finished"
        assert late["out_of_order"] is True
        assert late["applied"] is False
        assert late["version"] == run["version"]
        assert late["event"]["occurred_at_utc"] < late["event"]["ingested_at_utc"]

        # Overwriting terminal 'finished' with 'failed' is forbidden
        with pytest.raises(InvalidTransitionError, match="immutable"):
            transition_run_execution(
                conn,
                run_uid=run["run_uid"],
                target_state="failed",
                expected_version=run["version"],
                source_event_id="ev-illegal-terminal",
                producer="worker-1",
            )

        # Append-only immutability on v2_events (DB triggers reject UPDATE/DELETE)
        evt_uid = late["event"]["event_uid"]
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE v2_events SET event_type = 'tampered' WHERE event_uid = ?", (evt_uid,))
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM v2_events WHERE event_uid = ?", (evt_uid,))

        # Corrections are append-only and preserve original event
        corr = record_correction(
            conn,
            target_entity_type="run",
            target_entity_uid=run["run_uid"],
            supersedes_event_uid=evt_uid,
            reason="Annotate delayed telemetry timestamp",
            corrected_fields={"note": "delayed worker delivery"},
            actor_id="owner-sim",
            actor_role="owner",
        )
        assert corr["supersedes_event_uid"] == evt_uid
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE v2_corrections SET reason = 'mutated' WHERE correction_uid = ?", (corr["correction_uid"],))

        # Deterministic pagination over events
        ep1 = list_events(conn, entity_type="run", entity_uid=run["run_uid"], limit=2)
        assert len(ep1["items"]) == 2
        assert ep1["has_more"] is True
        ep2 = list_events(conn, entity_type="run", entity_uid=run["run_uid"], limit=10, cursor=ep1["next_cursor"])
        all_evts = ep1["items"] + ep2["items"]
        assert len({e["event_uid"] for e in all_evts}) == len(all_evts)


def test_g3_interrupted_transaction_rollback_and_outbox_secret_hygiene():
    init_db(include_v2=True)
    with db() as conn:
        g = _build_research_graph(conn)
        prj_uid = g["project"]["project_uid"]

    # Snapshot totals before an interrupted multi-step write
    with db() as conn:
        runs_before = conn.execute("SELECT COUNT(*) FROM v2_runs").fetchone()[0]
        events_before = conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0]
        outbox_before = conn.execute("SELECT COUNT(*) FROM v2_outbox_events").fetchone()[0]

    # Simulate an interrupted write halfway through a transaction
    with pytest.raises(RuntimeError, match="simulated crash"):
        with db() as conn:
            create_run(conn, project_uid=prj_uid, source_event_id="crash-run-1")
            raise RuntimeError("simulated crash after run + event + outbox insert")

    # Totals and outbox remain 100% consistent (atomic rollback)
    with db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM v2_runs").fetchone()[0] == runs_before
        assert conn.execute("SELECT COUNT(*) FROM v2_events").fetchone()[0] == events_before
        assert conn.execute("SELECT COUNT(*) FROM v2_outbox_events").fetchone()[0] == outbox_before

        # Secret hygiene rejects secret-bearing keys before writing to outbox
        with pytest.raises(SecretHygieneError):
            enqueue_outbox_event(
                conn,
                idempotency_key="obx-secret-1",
                topic="test.topic",
                entity_type="project",
                entity_uid=prj_uid,
                payload={"nested": {"api_key": "synthetic-not-allowed"}},
            )

        # Outbox idempotency, conflict, retry -> dead_letter, delivery, and pagination
        o1 = enqueue_outbox_event(
            conn,
            idempotency_key="obx-key-1",
            topic="sync.test",
            entity_type="project",
            entity_uid=prj_uid,
            payload={"summary": "clean payload"},
            max_attempts=2,
            created_at_utc="2026-12-30T12:00:01Z",
        )
        o1_dup = enqueue_outbox_event(
            conn,
            idempotency_key="obx-key-1",
            topic="sync.test",
            entity_type="project",
            entity_uid=prj_uid,
            payload={"summary": "clean payload"},
            max_attempts=2,
        )
        assert o1_dup["deduplicated"] is True
        assert o1_dup["outbox_uid"] == o1["outbox_uid"]

        with pytest.raises(OutboxConflictError):
            enqueue_outbox_event(
                conn,
                idempotency_key="obx-key-1",
                topic="sync.test",
                entity_type="project",
                entity_uid=prj_uid,
                payload={"summary": "different payload"},
            )

        f1 = mark_outbox_failed(conn, o1["outbox_uid"], error_message="offline")
        assert f1["status"] == "failed" and f1["attempts"] == 1
        f2 = mark_outbox_failed(conn, o1["outbox_uid"], error_message="offline again")
        assert f2["status"] == "dead_letter" and f2["attempts"] == 2

        o2 = enqueue_outbox_event(
            conn,
            idempotency_key="obx-key-2",
            topic="sync.test",
            entity_type="project",
            entity_uid=prj_uid,
            payload={"summary": "second"},
            created_at_utc="2026-12-30T12:00:02Z",
        )
        d2 = mark_outbox_delivered(conn, o2["outbox_uid"])
        assert d2["status"] == "delivered" and d2["delivered_at_utc"] is not None

        page = list_outbox_events(conn, topic="sync.test", limit=1)
        assert len(page["items"]) == 1
        assert page["has_more"] is True
        page2 = list_outbox_events(conn, topic="sync.test", limit=1, cursor=page["next_cursor"])
        assert len(page2["items"]) == 1
        assert page2["has_more"] is False


def test_g3_job_proposal_transitions_and_cas():
    from v2_records import transition_job_proposal

    init_db(include_v2=True)
    with db() as conn:
        g = _build_research_graph(conn)
        prop = create_job_proposal(
            conn,
            project_uid=g["project"]["project_uid"],
            title="CAS proposal test",
            command_spec={"cmd": "echo"},
            proposed_by="assistant-a",
        )
        prop = transition_job_proposal(
            conn,
            proposal_uid=prop["proposal_uid"],
            target_state="cancelled",
            expected_version=prop["version"],
        )
        assert prop["state"] == "cancelled"
        assert prop["version"] == 2

        with pytest.raises(OptimisticLockError):
            transition_job_proposal(
                conn,
                proposal_uid=prop["proposal_uid"],
                target_state="superseded",
                expected_version=1,
            )

        with pytest.raises(InvalidTransitionError):
            transition_job_proposal(
                conn,
                proposal_uid=prop["proposal_uid"],
                target_state="queued",
                expected_version=2,
            )
