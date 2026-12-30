"""RIALU-002 G1 tests: Idea capture, lifecycle, investigation notebooks, persistence,
validation, idempotency, rollback, and concurrency over disposable SQLite."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import threading

import pytest

import db as db_mod
from v2_ideas import (
    AccessContext,
    IdeasStateTransitionError,
    IdeasValidationError,
    NOTEBOOK_CORE_DOMAINS,
    ScopeAccessDeniedError,
    add_notebook_contribution,
    capture_idea,
    get_idea,
    get_investigation,
    get_investigation_notebook,
    list_ideas,
    open_investigation,
    owner_context,
    revise_idea_owner_prose,
    snapshot_prohibited_infrastructure_counts,
    transition_idea_state,
    update_idea_metadata,
)
from v2_records.repository import IdempotencyConflictError, OptimisticLockError


def _init_disposable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    db_path = tmp_path / name
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    return db_path


def test_g1_01_capture_and_retrieve_idea_without_project_repo_machine_or_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G1: Capture and retrieve one-sentence idea without title, project, repo, machine, deadline, or model account."""
    db_path = _init_disposable(tmp_path, monkeypatch, "g1_capture.db")
    owner = owner_context()

    with db_mod.db() as conn:
        infra_before = snapshot_prohibited_infrastructure_counts(conn)
        idea = capture_idea(
            conn,
            owner,
            idea_sentence="Can local SQLite FTS replace external vector search for short research notes?",
            title=None,
            provenance={"source": "morning_walk_note", "source_ref": "local:pad/01"},
            links=["local:bench/fts-vs-vec", {"ref": "doi:10.0000/synth-fts", "label": "FTS study"}],
            tags=["Offline-First", "SQLite", "sqlite"],
            priority="high",
            access_classification="internal",
            created_at_utc="2026-12-30T09:00:00Z",
        )
        infra_after = snapshot_prohibited_infrastructure_counts(conn)

    assert infra_before == infra_after
    assert idea["idea_uid"].startswith("ide_")
    assert idea["explicit_title"] is False
    assert idea["working_title"] is None
    assert idea["idea_sentence"] == "Can local SQLite FTS replace external vector search for short research notes?"
    assert idea["tags"] == ["offline-first", "sqlite"]
    assert idea["priority"] == "high"
    assert idea["state"] == "captured"
    assert idea["version"] == 1
    assert len(idea["links"]) == 2
    assert idea["provenance"]["source"] == "morning_walk_note"

    # Persist and reload across brand-new SQLite connection reopen
    conn2 = sqlite3.connect(str(db_path))
    conn2.row_factory = sqlite3.Row
    try:
        reloaded = get_idea(conn2, owner, idea["idea_uid"])
        assert reloaded["idea_sentence"] == idea["idea_sentence"]
        assert reloaded["explicit_title"] is False
        assert reloaded["tags"] == ["offline-first", "sqlite"]
        assert reloaded["links"] == idea["links"]
    finally:
        conn2.close()


def test_g1_02_idea_lifecycle_incubate_close_reopen_and_owner_prose_preservation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Support direct incubation, reasoned closure, reopening, and owner prose revision without losing originals."""
    _init_disposable(tmp_path, monkeypatch, "g1_lifecycle.db")
    owner = owner_context()

    with db_mod.db() as conn:
        idea = capture_idea(
            conn,
            owner,
            idea_sentence="Initial thought on deterministic checkpoint diffs.",
            title="Checkpoint Diffs",
            tags=["diffs"],
        )
        # Closing without a reason must fail
        with pytest.raises(IdeasValidationError):
            transition_idea_state(
                conn,
                owner,
                idea_uid=idea["idea_uid"],
                target_state="closed",
                expected_version=idea["version"],
                reason="   ",
            )

        inc = transition_idea_state(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            target_state="incubating",
            expected_version=idea["version"],
            reason="Letting idea simmer before experiment.",
        )
        assert inc["state"] == "incubating" and inc["version"] == 2

        # Metadata update preserves owner_prose verbatim
        meta_upd = update_idea_metadata(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            expected_version=inc["version"],
            tags=["diffs", "storage"],
            priority="urgent",
        )
        assert meta_upd["owner_prose"] == "Initial thought on deterministic checkpoint diffs."
        assert meta_upd["tags"] == ["diffs", "storage"]
        assert meta_upd["priority"] == "urgent"

        # Reasoned closure
        closed = transition_idea_state(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            target_state="closed",
            expected_version=meta_upd["version"],
            reason="Superseded by existing chunked archive format.",
        )
        assert closed["state"] == "closed"
        assert closed["closure_reason"] == "Superseded by existing chunked archive format."

        # Disallowed jump directly from closed -> investigating without explicit reopen
        with pytest.raises(IdeasStateTransitionError):
            transition_idea_state(
                conn,
                owner,
                idea_uid=idea["idea_uid"],
                target_state="investigating",
                expected_version=closed["version"],
            )

        # Explicit reopen preserves prior closure_reason record
        reopened = transition_idea_state(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            target_state="reopened",
            expected_version=closed["version"],
            reason="Archive format failed latency target; reopening inquiry.",
        )
        assert reopened["state"] == "reopened"
        assert reopened["closure_reason"] == "Superseded by existing chunked archive format."

        # Revising owner prose keeps prior prose immutably in v2_contributions
        revised = revise_idea_owner_prose(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            expected_version=reopened["version"],
            new_owner_prose="Refined thought: deterministic chunked diffs under 10ms.",
            revision_reason="Added latency constraint after reopening.",
        )
        assert revised["owner_prose"] == "Refined thought: deterministic chunked diffs under 10ms."
        preserved = conn.execute(
            "SELECT owner_prose FROM v2_contributions WHERE idea_uid = ? AND owner_prose IS NOT NULL",
            (idea["idea_uid"],),
        ).fetchall()
        assert any(r["owner_prose"] == "Initial thought on deterministic checkpoint diffs." for r in preserved)


def test_g1_03_investigation_notebook_domains_and_optional_commercial_assessment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Investigation notebook covers all 11 core domains + optional commercial_assessment (None when omitted)."""
    db_path = _init_disposable(tmp_path, monkeypatch, "g1_notebook.db")
    owner = owner_context()

    with db_mod.db() as conn:
        # Standalone investigation directly opened WITHOUT an idea, project, or repository
        inv = open_investigation(
            conn,
            owner,
            question="Can CPU-only quantised reranking match baseline recall at <200ms p95?",
            working_title="CPU Quantised Reranking",
            owner_prose="Standalone inquiry with zero code or hardware reservation.",
            tags=["reranking", "cpu-only"],
            initial_domains={
                "context": "Need offline reranking without GPU allocation.",
                "prior_attempts": "Unquantised cross-encoder exceeded 1.2s p95.",
                "literature_and_citations": "Synthetic int8 distillation benchmarks.",
                "competition": "BM25+SPLADE hybrid baseline.",
                "feasibility": "Feasible with 4-thread CPU inference.",
                "costs": "Zero cloud spend; ~15W local CPU headroom.",
                "risks": "Precision drop on technical abbreviations.",
                "alternatives": "Two-stage lexical + lightweight bi-encoder.",
                "falsification_criteria": "Reject if NDCG@10 drops >3% or p95 >200ms.",
                "smallest_informative_experiment": "Run 200 synthetic queries on CPU with fixed seed.",
            },
        )
        nb = get_investigation_notebook(conn, owner, inv["investigation_uid"])
        assert nb["linked_idea"] is None
        assert nb["commercial_assessment_present"] is False
        assert nb["domains"]["commercial_assessment"] is None
        for d in NOTEBOOK_CORE_DOMAINS:
            assert d in nb["domains"]
        assert nb["unpopulated_core_domains"] == ["question"]

        # Add optional commercial assessment explicitly -> now present
        add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="commercial_assessment",
            epistemic_kind="judgement",
            claim_summary="Internal operational tool only; no standalone commercial licensing required.",
            provenance_source="owner_assessment",
        )

    # Reopen connection and verify persisted commercial assessment and full notebook
    conn2 = sqlite3.connect(str(db_path))
    conn2.row_factory = sqlite3.Row
    try:
        nb2 = get_investigation_notebook(conn2, owner, inv["investigation_uid"])
        assert nb2["commercial_assessment_present"] is True
        assert len(nb2["domains"]["commercial_assessment"]) == 1
        assert len(nb2["by_epistemic_kind"]["owner_prose"]) == 10
        assert len(nb2["by_epistemic_kind"]["judgement"]) == 1
    finally:
        conn2.close()


def test_g1_04_malformed_inputs_idempotent_retry_and_conflict_rejection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Validate malformed inputs, idempotent retry deduplication, and conflicting replay rejection."""
    _init_disposable(tmp_path, monkeypatch, "g1_idemp.db")
    owner = owner_context()

    with db_mod.db() as conn:
        # Malformed inputs fail closed
        with pytest.raises(IdeasValidationError):
            capture_idea(conn, owner, idea_sentence="   ")
        with pytest.raises(IdeasValidationError):
            capture_idea(conn, owner, idea_sentence="Valid sentence", priority="super-urgent")
        with pytest.raises(IdeasValidationError):
            capture_idea(conn, owner, idea_sentence="Valid sentence", links=["javascript:alert(1)"])
        with pytest.raises(IdeasValidationError):
            capture_idea(conn, owner, idea_sentence="Valid sentence", tags=["bad tag with spaces!"])
        with pytest.raises(IdeasValidationError):
            capture_idea(conn, owner, idea_sentence="Valid sentence", access_classification="top_secret")
        with pytest.raises(IdeasValidationError):
            AccessContext(actor_id="x", actor_role="owner", synthetic_identity=False)

        # Idempotent retry returns identical UID with deduplicated=True and zero duplicate rows
        first = capture_idea(
            conn,
            owner,
            idea_sentence="Idempotent capture test sentence.",
            tags=["retry-safe"],
            idempotency_key="idem-idea-01",
        )
        second = capture_idea(
            conn,
            owner,
            idea_sentence="Idempotent capture test sentence.",
            tags=["retry-safe"],
            idempotency_key="idem-idea-01",
        )
        assert first["deduplicated"] is False
        assert second["deduplicated"] is True
        assert second["idea_uid"] == first["idea_uid"]
        assert len(list_ideas(conn, owner)) == 1

        # Conflicting replay with same idempotency_key raises IdempotencyConflictError
        with pytest.raises(IdempotencyConflictError):
            capture_idea(
                conn,
                owner,
                idea_sentence="Different sentence under same key.",
                tags=["retry-safe"],
                idempotency_key="idem-idea-01",
            )


def test_g1_05_optimistic_concurrency_cas_and_atomic_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Concurrent updates serialize via CAS (1 winner, 3 OptimisticLockError) and failed writes roll back cleanly."""
    db_path = _init_disposable(tmp_path, monkeypatch, "g1_concurrency.db")
    owner = owner_context()

    with db_mod.db() as conn:
        idea = capture_idea(conn, owner, idea_sentence="Concurrency CAS test idea.", tags=["cas"])
        idea_uid = idea["idea_uid"]

        # Stale version fails closed without mutating row
        with pytest.raises(OptimisticLockError):
            update_idea_metadata(conn, owner, idea_uid=idea_uid, expected_version=99, priority="high")

    # 4-thread barrier race on expected_version=1 -> exactly 1 winner, 3 OptimisticLockError
    barrier = threading.Barrier(4)
    results: list[str] = []
    lock = threading.Lock()

    def _worker(idx: int) -> None:
        conn_w = sqlite3.connect(str(db_path), timeout=15.0, isolation_level=None)
        conn_w.row_factory = sqlite3.Row
        conn_w.execute("PRAGMA busy_timeout=15000")
        conn_w.execute("PRAGMA foreign_keys=ON")
        try:
            barrier.wait(timeout=5.0)
            update_idea_metadata(
                conn_w,
                owner,
                idea_uid=idea_uid,
                expected_version=1,
                tags=[f"winner-{idx}"],
            )
            with lock:
                results.append("winner")
        except OptimisticLockError:
            with lock:
                results.append("conflict")
        finally:
            conn_w.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_worker, i) for i in range(4)]
        for f in futs:
            f.result()

    assert results.count("winner") == 1
    assert results.count("conflict") == 3
    with db_mod.db() as conn:
        final = get_idea(conn, owner, idea_uid)
        assert final["version"] == 2

        # Atomic rollback check: invalid domain in initial_domains leaves zero investigation rows
        before_invs = conn.execute("SELECT COUNT(*) FROM v2_investigations").fetchone()[0]
        with pytest.raises(IdeasValidationError):
            open_investigation(
                conn,
                owner,
                idea_uid=idea_uid,
                question="Should roll back cleanly",
                initial_domains={"nonexistent_domain": "boom"},
            )
        after_invs = conn.execute("SELECT COUNT(*) FROM v2_investigations").fetchone()[0]
        assert after_invs == before_invs
