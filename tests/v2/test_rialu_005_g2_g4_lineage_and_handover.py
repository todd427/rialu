"""
RIALU-005 G2, G3, G4 — Concurrent runs, identities, heartbeat resilience,
freshness, and AGY -> Codex handover checkpoints & explicit retries.

Covers:
- G2: 3 concurrent runs on 1 host for 1 project, 1 run on another host,
  detached process, external view-only session, PID reuse, reboot, and laptop
  reconnect produce exact distinct identities and counts; weak slug/cwd-only
  and ambiguous attribution stay unknown/ambiguous.
- G3: Dropped, repeated, and out-of-order heartbeats plus explicit empty
  session list cannot leave phantom running or falsely completed work;
  preserves last known state with freshness; degraded coverage preserves state
  as unknown instead of silently marking exited.
- G4: AGY interruption -> handover checkpoint -> Codex continuation keeps one
  brief, one continuing run, one attempt, and distinct sessions; explicit retry
  creates a new attempt + inert held proposal; model turn ending never implies
  scientific success.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import db as db_mod
from v2_observations import (
    ObservationError,
    ObservationLedger,
    build_default_registry,
    evaluate_attribution,
)
from v2_records.repository import (
    HeldJobAuthorityError,
    IdempotencyConflictError,
    add_repository,
    add_worktree,
    assert_proposal_cannot_authorise_execution,
    create_attempt,
    create_brief_revision,
    create_project,
    create_run,
    create_session,
    list_events,
    register_machine,
)


def test_g2_concurrent_runs_multi_host_detached_external_pid_reuse_and_laptop_reconnect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G2 exact scenario: 3 runs/1 host/1 project + 2nd host + detached + external + PID reuse + reconnect."""
    db_path = tmp_path / "g2_concurrent.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    registry = build_default_registry(include_example_fifth=True)
    ledger = ObservationLedger(registry, stale_after_seconds=120.0)

    with db_mod.db() as conn:
        prj_a = create_project(conn, name="Synth Project Alpha")
        prj_b = create_project(conn, name="Synth Project Beta")
        m_alpha = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-a1")
        m_beta = register_machine(conn, machine_name="synth-host-beta", host_boot_id="boot-b1")
        m_laptop = register_machine(conn, machine_name="synth-laptop-gamma", host_boot_id="boot-g1")

        r1 = create_run(conn, project_uid=prj_a["project_uid"], machine_uid=m_alpha["machine_uid"])
        r2 = create_run(conn, project_uid=prj_a["project_uid"], machine_uid=m_alpha["machine_uid"])
        r3 = create_run(conn, project_uid=prj_a["project_uid"], machine_uid=m_alpha["machine_uid"])
        r4 = create_run(conn, project_uid=prj_b["project_uid"], machine_uid=m_beta["machine_uid"])

        # Host alpha: 3 concurrent runs for prj_a (1 detached) + 1 external view-only session
        ledger.ingest_heartbeat(
            adapter_id="agy",
            version="2.0",
            source_event_id="g2-alpha-1",
            conn=conn,
            snapshot={
                "machine_uid": m_alpha["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-a1",
                "observed_at_utc": "2026-12-30T10:00:00.000Z",
                "coverage_status": "complete",
                "sessions": [
                    {
                        "pid": 1001,
                        "process_start_time_utc": "2026-12-30T09:50:00.000Z",
                        "project_uid": prj_a["project_uid"],
                        "run_uid": r1["run_uid"],
                        "attribution_evidence": ["v2_session_record"],
                        "terminal_name": "shared-name",
                        "agy_envelope": {"phase": "executing"},
                    },
                    {
                        "pid": 1002,
                        "process_start_time_utc": "2026-12-30T09:51:00.000Z",
                        "project_uid": prj_a["project_uid"],
                        "run_uid": r2["run_uid"],
                        "attribution_evidence": ["v2_session_record"],
                        "terminal_name": "shared-name",
                        "detached": True,
                        "agy_envelope": {"phase": "executing"},
                    },
                    {
                        "pid": 1003,
                        "process_start_time_utc": "2026-12-30T09:52:00.000Z",
                        "project_uid": prj_a["project_uid"],
                        "run_uid": r3["run_uid"],
                        "attribution_evidence": ["v2_session_record"],
                        "terminal_name": "shared-name",
                        "agy_envelope": {"phase": "idle"},
                    },
                    {
                        "pid": 1004,
                        "process_start_time_utc": "2026-12-30T09:55:00.000Z",
                        "session_mode": "external_view_only",
                        "attribution_evidence": ["cwd_only"],  # Weak -> unknown attribution!
                        "terminal_name": "manual-term",
                        "agy_envelope": {"phase": "executing"},
                    },
                ],
            },
        )

        # Host beta: 1 run for prj_b
        ledger.ingest_heartbeat(
            adapter_id="codex",
            version="1.0",
            source_event_id="g2-beta-1",
            conn=conn,
            snapshot={
                "machine_uid": m_beta["machine_uid"],
                "machine_alias": "synth-host-beta",
                "host_boot_id": "boot-b1",
                "observed_at_utc": "2026-12-30T10:00:05.000Z",
                "coverage_status": "complete",
                "sessions": [
                    {
                        "pid": 2001,
                        "process_start_time_utc": "2026-12-30T09:58:00.000Z",
                        "project_uid": prj_b["project_uid"],
                        "run_uid": r4["run_uid"],
                        "attribution_evidence": ["signed_run_envelope"],
                        "codex_turn": {"turn_status": "running_tests"},
                    }
                ],
            },
        )

        # PID reuse on host alpha: PID 1003 exits and OS reuses PID 1003 with a NEW start time!
        ledger.ingest_heartbeat(
            adapter_id="agy",
            version="2.0",
            source_event_id="g2-alpha-2-pid-reuse",
            conn=conn,
            snapshot={
                "machine_uid": m_alpha["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-a1",
                "observed_at_utc": "2026-12-30T10:01:00.000Z",
                "coverage_status": "complete",
                "sessions": [
                    {
                        "pid": 1001,
                        "process_start_time_utc": "2026-12-30T09:50:00.000Z",
                        "project_uid": prj_a["project_uid"],
                        "run_uid": r1["run_uid"],
                        "attribution_evidence": ["v2_session_record"],
                        "terminal_name": "shared-name",
                        "agy_envelope": {"phase": "executing"},
                    },
                    {
                        "pid": 1002,
                        "process_start_time_utc": "2026-12-30T09:51:00.000Z",
                        "project_uid": prj_a["project_uid"],
                        "run_uid": r2["run_uid"],
                        "attribution_evidence": ["v2_session_record"],
                        "terminal_name": "shared-name",
                        "detached": True,
                        "agy_envelope": {"phase": "executing"},
                    },
                    {
                        "pid": 1003,
                        "process_start_time_utc": "2026-12-30T10:00:50.000Z",  # Reused PID, NEW start time!
                        "session_mode": "external_view_only",
                        "attribution_evidence": ["slug_only"],
                        "terminal_name": "reused-pid-term",
                        "agy_envelope": {"phase": "executing"},
                    },
                    {
                        "pid": 1004,
                        "process_start_time_utc": "2026-12-30T09:55:00.000Z",
                        "session_mode": "external_view_only",
                        "attribution_evidence": ["cwd_only"],
                        "terminal_name": "manual-term",
                        "agy_envelope": {"phase": "executing"},
                    },
                ],
            },
        )

        # Laptop initial observation -> goes stale -> reconnects with new boot_id
        ledger.ingest_heartbeat(
            adapter_id="claude_code",
            version="2.1",
            source_event_id="g2-laptop-1",
            conn=conn,
            snapshot={
                "machine_uid": m_laptop["machine_uid"],
                "machine_alias": "synth-laptop-gamma",
                "host_boot_id": "boot-g1",
                "observed_at_utc": "2026-12-30T09:50:00.000Z",
                "coverage_status": "complete",
                "sessions": [
                    {
                        "pid": 500,
                        "process_start_time_utc": "2026-12-30T09:49:00.000Z",
                        "session_mode": "external_view_only",
                        "attribution_evidence": ["worker_attested_session"],
                        "project_uid": prj_b["project_uid"],
                        "claude_hook": {"hook_event_name": "PreToolUse"},
                    }
                ],
            },
        )
        # Before reconnect at 10:00:00Z (600s later > 120s), laptop is stale
        mid_view = ledger.snapshot_view(now_utc="2026-12-30T10:00:00.000Z")
        laptop_mid = [m for m in mid_view["machines"] if m["machine_alias"] == "synth-laptop-gamma"][0]
        assert laptop_mid["freshness_status"] == "stale"
        assert laptop_mid["observed_liveness"] == "stale"

        # Laptop reconnects at 10:01:20Z with new host_boot_id (boot-g2) and new PID
        ledger.ingest_heartbeat(
            adapter_id="claude_code",
            version="2.1",
            source_event_id="g2-laptop-2-reconnect",
            conn=conn,
            snapshot={
                "machine_uid": m_laptop["machine_uid"],
                "machine_alias": "synth-laptop-gamma",
                "host_boot_id": "boot-g2",
                "observed_at_utc": "2026-12-30T10:01:20.000Z",
                "coverage_status": "complete",
                "sessions": [
                    {
                        "pid": 500,  # Same PID on new boot -> distinct generation!
                        "process_start_time_utc": "2026-12-30T10:01:10.000Z",
                        "session_mode": "external_view_only",
                        "attribution_evidence": ["worker_attested_session"],
                        "project_uid": prj_b["project_uid"],
                        "claude_hook": {"hook_event_name": "PreToolUse"},
                    }
                ],
            },
        )

        view = ledger.snapshot_view(now_utc="2026-12-30T10:01:30.000Z")
        counts = view["counts"]

        # Exactly 3 enrolled machines (reconnect did not duplicate laptop)
        assert counts["machines_total"] == 3
        laptop_final = [m for m in view["machines"] if m["machine_alias"] == "synth-laptop-gamma"][0]
        assert laptop_final["freshness_status"] == "fresh"
        assert laptop_final["reconnect_count"] == 1
        assert laptop_final["boot_history"] == ["boot-g1", "boot-g2"]

        # Total distinct process generations:
        # alpha: 1001, 1002, old-1003 (exited), new-1003 (reused PID), 1004 = 5
        # beta: 2001 = 1
        # laptop: boot-g1/500 (exited on reboot), boot-g2/500 = 2
        # Total = 8 distinct process generations, 6 active, 2 exited
        assert counts["sessions_total"] == 8
        assert counts["distinct_process_generations"] == 8
        assert counts["distinct_terminal_names"] == 8  # Unique terminal names enforced even when raw name collided!
        assert counts["sessions_active"] == 6
        assert counts["sessions_exited"] == 2
        assert counts["sessions_detached"] == 1

        # Project Alpha retains 3 distinct runs (r1, r2, r3; r3 exited when PID 1003 exited)
        pa_counts = counts["by_project"][prj_a["project_uid"]]
        assert pa_counts["distinct_run_count"] == 3
        assert set(pa_counts["distinct_run_uids"]) == {r1["run_uid"], r2["run_uid"], r3["run_uid"]}

        # Weak slug/cwd-only sessions remain unattributed (never inferred!)
        assert counts["by_project"]["unattributed"]["session_count"] == 2
        for s in view["sessions"]:
            if s["attribution"]["project_uid"] is None:
                assert s["attribution"]["confidence"] == "unknown"

        # Ambiguous multi-candidate attribution stays 'ambiguous' with no inferred project
        amb = evaluate_attribution(
            project_uid=prj_a["project_uid"],
            evidence_basis=["verified_repo_and_worktree"],
            ambiguous_candidates=[prj_a["project_uid"], prj_b["project_uid"]],
        )
        assert amb.confidence == "ambiguous"
        assert amb.project_uid is None


def test_g3_dropped_repeated_out_of_order_and_explicit_empty_heartbeats(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G3: dedupe replays, ignore out-of-order, preserve stale state, clear phantoms on explicit empty list."""
    db_path = tmp_path / "g3_heartbeats.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    registry = build_default_registry()
    ledger = ObservationLedger(registry, stale_after_seconds=60.0)

    with db_mod.db() as conn:
        m = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-01")
        snap_t1 = {
            "machine_uid": m["machine_uid"],
            "machine_alias": "synth-host-alpha",
            "host_boot_id": "boot-01",
            "observed_at_utc": "2026-12-30T10:00:00.000Z",
            "coverage_status": "complete",
            "sessions": [
                {
                    "pid": 3001,
                    "process_start_time_utc": "2026-12-30T09:59:00.000Z",
                    "project_uid": "prj_synth_1",
                    "run_uid": "run_synth_1",
                    "attribution_evidence": ["v2_session_record"],
                    "agy_envelope": {"phase": "executing"},
                }
            ],
        }

        # 1. Initial ingest + exact duplicate replay -> deduplicated
        res1 = ledger.ingest_heartbeat(adapter_id="agy", version="2.0", source_event_id="hb-1", snapshot=snap_t1, conn=conn)
        assert res1["applied"] is True and res1["deduplicated"] is False
        res1_dup = ledger.ingest_heartbeat(adapter_id="agy", version="2.0", source_event_id="hb-1", snapshot=snap_t1, conn=conn)
        assert res1_dup["deduplicated"] is True and res1_dup["applied"] is False

        # Conflicting replay under same source_event_id must raise IdempotencyConflictError
        bad_replay = dict(snap_t1, host_boot_id="boot-tampered")
        with pytest.raises(IdempotencyConflictError):
            ledger.ingest_heartbeat(adapter_id="agy", version="2.0", source_event_id="hb-1", snapshot=bad_replay, conn=conn)

        # 2. Dropped heartbeats (check view 180s later > 60s stale_after_seconds):
        #    Must become 'stale', preserving last_known_activity_state='progressing' & last_observed_at_utc
        stale_view = ledger.snapshot_view(now_utc="2026-12-30T10:03:00.000Z")
        s_stale = stale_view["sessions"][0]
        assert s_stale["freshness_status"] == "stale"
        assert s_stale["activity_state"] == "stale"
        assert s_stale["observed_liveness"] == "stale"
        assert s_stale["last_known_activity_state"] == "progressing"
        assert s_stale["last_observed_at_utc"] == "2026-12-30T10:00:00.000Z"

        # 3. Degraded coverage ('denied') with empty list MUST NOT silently mark session exited
        res_denied = ledger.ingest_heartbeat(
            adapter_id="agy",
            version="2.0",
            source_event_id="hb-2-denied",
            conn=conn,
            snapshot={
                "machine_uid": m["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-01",
                "observed_at_utc": "2026-12-30T10:03:30.000Z",
                "coverage_status": "denied",
                "sessions": [],
            },
        )
        assert res_denied["sessions_marked_exited"] == []
        denied_view = ledger.snapshot_view(now_utc="2026-12-30T10:03:35.000Z")
        assert denied_view["sessions"][0]["activity_state"] == "unknown"
        assert denied_view["sessions"][0]["observed_liveness"] == "unknown"

        # 4. Explicit empty session list with COMPLETE coverage at T=10:04:00Z -> clears phantom running!
        res_empty = ledger.ingest_heartbeat(
            adapter_id="agy",
            version="2.0",
            source_event_id="hb-3-empty",
            conn=conn,
            snapshot={
                "machine_uid": m["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-01",
                "observed_at_utc": "2026-12-30T10:04:00.000Z",
                "coverage_status": "complete",
                "sessions": [],
            },
        )
        assert res_empty["batch"]["explicit_empty"] is True
        assert len(res_empty["sessions_marked_exited"]) == 1

        after_empty = ledger.snapshot_view(now_utc="2026-12-30T10:04:05.000Z")
        s_exited = after_empty["sessions"][0]
        assert after_empty["counts"]["sessions_active"] == 0
        assert s_exited["observed_liveness"] == "exited"
        assert s_exited["activity_state"] == "exited"
        # Crucially: absence NEVER fabricates execution 'finished' or scientific 'positive'!
        assert s_exited["execution_state"] != "finished"
        assert s_exited["scientific_verdict"] == "pending"

        # 5. Out-of-order delayed heartbeat (timestamp 10:02:00Z < 10:04:00Z) cannot reopen exited work!
        res_ooo = ledger.ingest_heartbeat(
            adapter_id="agy",
            version="2.0",
            source_event_id="hb-4-late-ooo",
            conn=conn,
            snapshot={
                "machine_uid": m["machine_uid"],
                "machine_alias": "synth-host-alpha",
                "host_boot_id": "boot-01",
                "observed_at_utc": "2026-12-30T10:02:00.000Z",
                "coverage_status": "complete",
                "sessions": snap_t1["sessions"],
            },
        )
        assert res_ooo["out_of_order"] is True
        assert res_ooo["applied"] is False
        after_ooo = ledger.snapshot_view(now_utc="2026-12-30T10:04:10.000Z")
        assert after_ooo["counts"]["sessions_active"] == 0
        assert after_ooo["sessions"][0]["observed_liveness"] == "exited"
        assert after_ooo["sessions"][0]["out_of_order_events_ignored"] >= 1


def test_g4_agy_interruption_codex_continuation_explicit_retry_and_turn_end_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G4: AGY interruption -> Codex continuation retains 1 brief/1 run + distinct sessions; retry -> new attempt."""
    db_path = tmp_path / "g4_handover.db"
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)

    registry = build_default_registry()
    ledger = ObservationLedger(registry)

    with db_mod.db() as conn:
        prj = create_project(conn, name="Synth Handover Project")
        repo = add_repository(conn, project_uid=prj["project_uid"], full_name="synth-org/synth-handover")
        brief = create_brief_revision(
            conn,
            project_uid=prj["project_uid"],
            repository_uid=repo["repository_uid"],
            repo_full_name="synth-org/synth-handover",
            brief_path="briefs/SYNTH-H1.md",
            scan_status="in-progress",
            commit_sha="abcd" * 10,
            content_sha256="sha256:synth-h1",
        )
        m = register_machine(conn, machine_name="synth-host-alpha", host_boot_id="boot-h1")
        wt = add_worktree(
            conn,
            repository_uid=repo["repository_uid"],
            machine_uid=m["machine_uid"],
            host_name="synth-host-alpha",
            worktree_path="/synth/wt/h1",
            branch_name="dev/synth-h1",
            head_commit="abcd" * 10,
        )
        run = create_run(
            conn,
            project_uid=prj["project_uid"],
            brief_revision_uid=brief["brief_revision_uid"],
            repository_uid=repo["repository_uid"],
            worktree_uid=wt["worktree_uid"],
            machine_uid=m["machine_uid"],
        )
        att1 = create_attempt(conn, run_uid=run["run_uid"])
        sess_agy = create_session(
            conn,
            project_uid=prj["project_uid"],
            run_uid=run["run_uid"],
            attempt_uid=att1["attempt_uid"],
            machine_uid=m["machine_uid"],
            worktree_uid=wt["worktree_uid"],
            agent_kind="agy",
            host_boot_id="boot-h1",
            process_generation="pgen_agy_1",
            observed_liveness="alive",
        )

        # A model turn ending cannot claim scientific_verdict='positive' on handover!
        with pytest.raises(ObservationError):
            ledger.create_handover_checkpoint(
                brief_revision_uid=brief["brief_revision_uid"],
                project_uid=prj["project_uid"],
                run_uid=run["run_uid"],
                attempt_uid=att1["attempt_uid"],
                from_session_uid=sess_agy["session_uid"],
                from_adapter_id="agy",
                target_adapter_id="codex",
                checkpoint_summary="Invalid positive claim on turn end",
                outstanding_gates=["G5"],
                permitted_changes=["v2_observations/*"],
                preserved_evidence_refs=[],
                model_turn_ended=True,
                scientific_verdict="positive",
                created_at_utc="2026-12-30T11:00:00.000Z",
                conn=conn,
            )

        # Valid handover checkpoint (with canary secret scrubbed at boundary!)
        canary = "CANARY_SECRET_HANDOVER_999"
        cp = ledger.create_handover_checkpoint(
            brief_revision_uid=brief["brief_revision_uid"],
            project_uid=prj["project_uid"],
            run_uid=run["run_uid"],
            attempt_uid=att1["attempt_uid"],
            from_session_uid=sess_agy["session_uid"],
            from_adapter_id="agy",
            target_adapter_id="codex",
            checkpoint_summary=f"AGY interrupted cleanly; carry forward without {canary}",
            outstanding_gates=["G4-verify", "G5-p04a"],
            permitted_changes=["v2_observations/*", "tests/v2/test_rialu_005_*.py"],
            preserved_evidence_refs=[{"kind": "test_digest", "sha256": "sha256:ev-001"}],
            model_turn_ended=True,
            execution_state="running",
            scientific_verdict="pending",
            created_at_utc="2026-12-30T11:00:00.000Z",
            conn=conn,
        )
        assert canary not in str(cp.to_dict())
        assert cp.scientific_verdict == "pending"
        assert cp.model_turn_ended is True

        # Codex continues from the AGY handover checkpoint
        cont = ledger.continue_from_handover(
            conn=conn,
            handover_uid=cp.handover_uid,
            target_machine_uid=m["machine_uid"],
            target_host_boot_id="boot-h1",
            target_pid=6100,
            target_process_start_time_utc="2026-12-30T11:01:00.000Z",
            target_worktree_uid=wt["worktree_uid"],
            continued_at_utc="2026-12-30T11:01:05.000Z",
        )
        sess_codex = cont["new_session"]
        assert sess_codex["session_uid"] != sess_agy["session_uid"]
        assert sess_codex["run_uid"] == run["run_uid"]
        assert sess_codex["attempt_uid"] == att1["attempt_uid"]
        assert sess_codex["agent_kind"] == "codex"

        # DB still has strictly 1 brief, 1 run, 1 attempt, and 2 distinct sessions
        assert conn.execute("SELECT COUNT(*) FROM v2_brief_revisions").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM v2_runs").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM v2_run_attempts").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM v2_sessions WHERE run_uid = ?", (run["run_uid"],)).fetchone()[0] == 2

        # Explicit retry creates a NEW distinct attempt + inert held job proposal (zero auto-launch)
        retry = ledger.create_explicit_retry(
            conn=conn,
            project_uid=prj["project_uid"],
            run_uid=run["run_uid"],
            parent_attempt_uid=att1["attempt_uid"],
            brief_revision_uid=brief["brief_revision_uid"],
            reason="Explicit retry after parameter revision",
            machine_uid=m["machine_uid"],
            worktree_uid=wt["worktree_uid"],
            created_at_utc="2026-12-30T11:15:00.000Z",
        )
        att2 = retry["attempt"]
        prop = retry["held_proposal"]
        assert att2["attempt_uid"] != att1["attempt_uid"]
        assert att2["attempt_number"] == 2
        assert att2["parent_attempt_uid"] == att1["attempt_uid"]
        assert prop["state"] == "held"
        assert prop["authority_conferred"] == 0
        with pytest.raises(HeldJobAuthorityError):
            assert_proposal_cannot_authorise_execution(conn, prop["proposal_uid"])

        # Events persisted cleanly in v2_events with zero canary secrets
        evts = list_events(conn, entity_type="run", entity_uid=run["run_uid"])["items"]
        evt_types = [e["event_type"] for e in evts]
        assert "handover.checkpoint_created" in evt_types
        assert "handover.session_continued" in evt_types
        assert "run.retry_attempt_created" in evt_types
        assert canary not in str(evts)
