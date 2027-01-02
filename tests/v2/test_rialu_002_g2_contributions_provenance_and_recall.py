"""RIALU-002 G2 tests: Contradictory cited contributions, revision preservation,
visible missing sources, non-owner prose protection, synthetic recall, anti-name-only
merge guard, and strict access scoping."""

from __future__ import annotations

from pathlib import Path

import pytest

import db as db_mod
from v2_ideas import (
    IdeasValidationError,
    LocalSqliteRecallConnector,
    NameOnlyMergeError,
    RESTRICTED_CANARY_TOKEN,
    RESTRICTED_RECALL_CANARY,
    ScopeAccessDeniedError,
    SyntheticFixtureRecallConnector,
    SyntheticRecallCandidate,
    add_notebook_contribution,
    assistant_context,
    build_synthetic_recall_connectors,
    capture_idea,
    get_investigation_notebook,
    open_investigation,
    owner_context,
    seed_end_to_end_fixture,
    suggest_related_records,
    verify_not_name_only_merge,
    viewer_context,
)


def _init_disposable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    db_path = tmp_path / name
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    return db_path


def test_g2_01_two_contributors_disagree_revision_preserves_both_originals_and_missing_source_visible(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G2: Two contributors disagree with citations; revision preserves both originals & missing source remains visible."""
    _init_disposable(tmp_path, monkeypatch, "g2_disagree.db")
    owner = owner_context()

    with db_mod.db() as conn:
        inv = open_investigation(
            conn,
            owner,
            question="Does warm WAL cache eliminate tail latency under concurrent reads?",
            tags=["sqlite", "latency"],
        )
        asst_a = assistant_context(
            actor_id="synth-assistant-a",
            assigned_investigation_uids={inv["investigation_uid"]},
        )
        asst_b = assistant_context(
            actor_id="synth-assistant-b",
            assigned_investigation_uids={inv["investigation_uid"]},
        )

        # Contributor A claim with citation
        c_a = add_notebook_contribution(
            conn,
            asst_a,
            investigation_uid=inv["investigation_uid"],
            domain="feasibility",
            epistemic_kind="observation",
            claim_summary="WAL warm cache cut p99 read latency from 18ms to 3ms.",
            provenance_source="assistant_mcp_synth",
            provider="synth-codex",
            citations=[
                {
                    "source_ref": "local:bench/wal-warm-01",
                    "author_or_provider": "synth-codex",
                    "observed_at_utc": "2026-12-30T10:00:00Z",
                    "permitted_excerpt": "p99 dropped 18.2ms -> 2.9ms on 4-reader synthetic run.",
                    "access_classification": "internal",
                    "availability": "available",
                }
            ],
            confidence=0.8,
        )

        # Contributor B contradicts with citation + explicit missing source
        c_b = add_notebook_contribution(
            conn,
            asst_b,
            investigation_uid=inv["investigation_uid"],
            domain="feasibility",
            epistemic_kind="judgement",
            stance="contradicts",
            contradicts_uid=c_a["contribution_uid"],
            claim_summary="Checkpoint stalls still cause 45ms p99 spikes during write bursts.",
            provenance_source="assistant_mcp_synth",
            provider="synth-claude",
            citations=[
                {
                    "source_ref": "doi:10.0000/synth-wal-checkpoint-stall",
                    "author_or_provider": "synth-claude",
                    "observed_at_utc": "2026-12-30T10:05:00Z",
                    "permitted_excerpt": "Concurrent checkpoint sync spiked p99 to 44.7ms.",
                    "access_classification": "public_safe",
                    "availability": "available",
                },
                {
                    "source_ref": "mnemos:synth:missing-2025-trace",
                    "author_or_provider": "synth-claude",
                    "observed_at_utc": "2026-12-30T10:05:00Z",
                    "permitted_excerpt": None,
                    "access_classification": "internal",
                    "availability": "missing",
                    "missing_reason": "Raw kernel trace archive missing from local fixture.",
                },
            ],
        )

        # Explicit missing_evidence entry
        c_miss = add_notebook_contribution(
            conn,
            asst_b,
            investigation_uid=inv["investigation_uid"],
            domain="risks",
            epistemic_kind="missing_evidence",
            claim_summary="No cold-disk page-cache flush measurements exist yet.",
            provenance_source="assistant_mcp_synth",
        )

        # Revision of Contributor A's claim -> MUST preserve BOTH original c_a and c_b untouched
        c_a_v2 = add_notebook_contribution(
            conn,
            asst_a,
            investigation_uid=inv["investigation_uid"],
            domain="feasibility",
            epistemic_kind="observation",
            stance="supersedes",
            supersedes_uid=c_a["contribution_uid"],
            revision_reason="Qualified 3ms p99 claim to read-heavy intervals between checkpoints.",
            claim_summary="WAL warm cache achieves 3ms p99 during read-heavy intervals; checkpoint bursts separate.",
            provenance_source="assistant_mcp_synth",
            provider="synth-codex",
            citations=[
                {
                    "source_ref": "local:bench/wal-warm-01",
                    "author_or_provider": "synth-codex",
                    "observed_at_utc": "2026-12-30T10:12:00Z",
                    "permitted_excerpt": "Read-only phase p99=2.9ms; checkpoint burst tracked separately.",
                    "access_classification": "internal",
                    "availability": "available",
                }
            ],
        )
        assert c_a_v2["revision_number"] == 2

        nb = get_investigation_notebook(conn, owner, inv["investigation_uid"])
        all_uids = {c["contribution_uid"] for c in nb["all_contributions"]}
        assert {c_a["contribution_uid"], c_b["contribution_uid"], c_a_v2["contribution_uid"], c_miss["contribution_uid"]}.issubset(all_uids)

        # Both originals preserved verbatim inside contradictions and revision_chains
        assert len(nb["contradictions"]) == 1
        pair = nb["contradictions"][0]
        assert pair["original_contribution_uid"] == c_a["contribution_uid"]
        assert pair["opposing_contribution_uid"] == c_b["contribution_uid"]
        assert pair["original_preserved"] is True
        assert pair["opposing_preserved"] is True
        assert len(pair["original_revisions"]) == 1
        assert pair["original_revisions"][0]["contribution_uid"] == c_a_v2["contribution_uid"]

        assert len(nb["revision_chains"]) == 1
        chain = nb["revision_chains"][0]
        assert chain["root_contribution_uid"] == c_a["contribution_uid"]
        assert chain["latest_contribution_uid"] == c_a_v2["contribution_uid"]
        assert chain["original_preserved"] is True

        # Missing sources remain visible after revision
        missing_refs = {m.get("source_ref") or m.get("contribution_uid") for m in nb["missing_evidence"]}
        assert "mnemos:synth:missing-2025-trace" in missing_refs
        assert c_miss["contribution_uid"] in missing_refs


def test_g2_02_non_owner_cannot_write_owner_prose_or_fabricate_citations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Non-owners cannot author/supersede owner_prose, and fabricated/malformed citations are rejected."""
    _init_disposable(tmp_path, monkeypatch, "g2_guards.db")
    owner = owner_context()

    with db_mod.db() as conn:
        inv = open_investigation(
            conn,
            owner,
            question="Guardrail enforcement check",
            initial_domains={"context": "Owner context prose."},
        )
        asst = assistant_context(
            actor_id="synth-assistant-guard",
            assigned_investigation_uids={inv["investigation_uid"]},
        )

        # Non-owner attempting epistemic_kind='owner_prose' or supplying owner_prose fails closed
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                asst,
                investigation_uid=inv["investigation_uid"],
                domain="context",
                epistemic_kind="owner_prose",
                claim_summary="Attempted hijack",
                owner_prose="Forged owner prose",
            )
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                asst,
                investigation_uid=inv["investigation_uid"],
                domain="context",
                epistemic_kind="observation",
                claim_summary="Attempted hidden owner_prose field",
                owner_prose="Forged owner prose",
            )

        # Non-owner cannot write restricted contribution or restricted citation
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                asst,
                investigation_uid=inv["investigation_uid"],
                domain="risks",
                epistemic_kind="observation",
                claim_summary="Attempted restricted note",
                access_classification="restricted",
            )

        # Fabricated, placeholder, missing-timestamp, or missing-excerpt citations fail closed
        for bad_cit in (
            {
                "source_ref": "doi:10.0000/real",
                "author_or_provider": "synth",
                "observed_at_utc": "2026-12-30T10:00:00Z",
                "permitted_excerpt": "x",
                "fabricated": True,
            },
            {
                "source_ref": "placeholder-citation",
                "author_or_provider": "synth",
                "observed_at_utc": "2026-12-30T10:00:00Z",
                "permitted_excerpt": "x",
            },
            {
                "source_ref": "doi:10.0000/no-ts",
                "author_or_provider": "synth",
                "observed_at_utc": "2026-12-30",  # date-only rejected
                "permitted_excerpt": "x",
            },
            {
                "source_ref": "doi:10.0000/no-excerpt",
                "author_or_provider": "synth",
                "observed_at_utc": "2026-12-30T10:00:00Z",
                "permitted_excerpt": "   ",
                "availability": "available",
            },
        ):
            with pytest.raises(IdeasValidationError):
                add_notebook_contribution(
                    conn,
                    asst,
                    investigation_uid=inv["investigation_uid"],
                    domain="literature_and_citations",
                    epistemic_kind="observation",
                    claim_summary="Bad citation check",
                    citations=[bad_cit],
                )


def test_g2_03_synthetic_recall_rationale_anti_name_merge_and_scope_filtering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Synthetic recall provides explicit match rationale, blocks name-only merging, and filters restricted items."""
    _init_disposable(tmp_path, monkeypatch, "g2_recall.db")
    owner = owner_context()

    with db_mod.db() as conn:
        seeded = seed_end_to_end_fixture(conn)
        inv_uid = seeded["investigation_primary"]["investigation_uid"]
        idea_uid = seeded["idea_primary"]["idea_uid"]
        connectors = build_synthetic_recall_connectors(conn)

        # Owner scope sees restricted synthetic recall match too
        owner_recall = suggest_related_records(
            conn,
            owner,
            investigation_uid=inv_uid,
            connectors=connectors,
        )
        assert owner_recall["synthetic_only"] is True
        assert owner_recall["auto_merge_enabled"] is False
        owner_ids = {s["record_id"] for s in owner_recall["suggestions"]}
        assert "mnm_synth_001" in owner_ids
        assert "git_synth_001" in owner_ids
        assert "mnm_synth_003_restricted" in owner_ids

        # Verify explicit ranking rationale & name-only collision flag
        name_only_item = next(
            (s for s in owner_recall["suggestions"] if s["record_id"] == "mnm_synth_002_name_only"),
            None,
        )
        assert name_only_item is not None
        assert name_only_item["name_only_match"] is True
        assert name_only_item["can_auto_merge"] is False
        assert "NEVER merge by name alone" in name_only_item["identity_warning"]

        top_item = owner_recall["suggestions"][0]
        assert top_item["match_reasons"]
        assert top_item["source_ref"]
        assert top_item["author_or_provider"]
        assert top_item["observed_at_utc"]

        # Scoped assistant MUST NOT see restricted recall record or restricted canary or count oracle
        asst = assistant_context(
            actor_id="synth-assistant-alpha",
            assigned_idea_uids={idea_uid},
            assigned_investigation_uids={inv_uid},
        )
        asst_recall = suggest_related_records(
            conn,
            asst,
            investigation_uid=inv_uid,
            connectors=connectors,
        )
        asst_ids = {s["record_id"] for s in asst_recall["suggestions"]}
        assert "mnm_synth_003_restricted" not in asst_ids
        assert seeded["idea_restricted"]["idea_uid"] not in asst_ids
        assert RESTRICTED_RECALL_CANARY not in str(asst_recall)
        assert RESTRICTED_CANARY_TOKEN not in str(asst_recall)
        assert asst_recall["total_permitted_matches"] < owner_recall["total_permitted_matches"]

        # Direct anti-name-only merge helper rejects identical titles without shared opaque UID
        with pytest.raises(NameOnlyMergeError):
            verify_not_name_only_merge(
                {"title": "Offline Notebook Indexing Memory", "idea_uid": "ide_aaa"},
                {"title": "Offline Notebook Indexing Memory", "idea_uid": "ide_bbb"},
            )
        # Same opaque UID succeeds cleanly
        verify_not_name_only_merge(
            {"title": "Old Working Title", "idea_uid": "ide_same"},
            {"title": "Renamed Working Title", "idea_uid": "ide_same"},
        )


def test_g2_04_least_privilege_unassigned_and_readonly_scope_enforcement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Unassigned assistants, cross-tenant callers, and read-only viewers fail closed with zero leakage."""
    _init_disposable(tmp_path, monkeypatch, "g2_scope.db")
    owner = owner_context()

    with db_mod.db() as conn:
        seeded = seed_end_to_end_fixture(conn)
        inv_uid = seeded["investigation_primary"]["investigation_uid"]
        restricted_idea_uid = seeded["idea_restricted"]["idea_uid"]

        # Read-only viewer cannot mutate anything
        viewer = viewer_context()
        with pytest.raises(ScopeAccessDeniedError):
            capture_idea(conn, viewer, idea_sentence="Unauthorized viewer write")
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                viewer,
                investigation_uid=inv_uid,
                domain="context",
                epistemic_kind="observation",
                claim_summary="Unauthorized viewer note",
            )

        # Unassigned assistant cannot read or write the investigation
        unassigned = assistant_context(
            actor_id="synth-unassigned",
            assigned_investigation_uids={"inv_other_only"},
        )
        with pytest.raises(ScopeAccessDeniedError):
            get_investigation_notebook(conn, unassigned, inv_uid)
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                unassigned,
                investigation_uid=inv_uid,
                domain="context",
                epistemic_kind="observation",
                claim_summary="Should fail closed",
            )

        # Assigned assistant sees investigation WITHOUT restricted owner note and WITHOUT restricted count
        assigned = assistant_context(
            actor_id="synth-assistant-alpha",
            assigned_idea_uids={seeded["idea_primary"]["idea_uid"]},
            assigned_investigation_uids={inv_uid},
        )
        nb_owner = get_investigation_notebook(conn, owner, inv_uid)
        nb_asst = get_investigation_notebook(conn, assigned, inv_uid)
        assert RESTRICTED_CANARY_TOKEN in str(nb_owner)
        assert RESTRICTED_CANARY_TOKEN not in str(nb_asst)
        assert nb_asst["counts"]["total_visible_contributions"] == nb_owner["counts"]["total_visible_contributions"] - 1

        # Cross-tenant owner cannot read owner-internal records
        other_tenant = owner_context(actor_id="other-tenant-sim", tenant_scope="other-tenant")
        with pytest.raises(ScopeAccessDeniedError):
            get_investigation_notebook(conn, other_tenant, inv_uid)
        # Restricted idea cannot be read by assistant
        with pytest.raises(ScopeAccessDeniedError):
            from v2_ideas import get_idea
            get_idea(conn, assigned, restricted_idea_uid)


def test_g2_05_mixed_classification_citations_and_non_owner_mutation_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Restricted citations on an internal contribution are stripped cleanly; non-owners cannot revise owner prose or state."""
    _init_disposable(tmp_path, monkeypatch, "g2_mixed_cit.db")
    owner = owner_context()

    with db_mod.db() as conn:
        idea = capture_idea(conn, owner, idea_sentence="Owner idea protected from assistant edits.")
        inv = open_investigation(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            question="Mixed citation clearance test",
            idempotency_key="inv-idemp-mixed",
        )
        # Idempotent retry of open_investigation deduplicates cleanly
        inv_retry = open_investigation(
            conn,
            owner,
            idea_uid=idea["idea_uid"],
            question="Mixed citation clearance test",
            idempotency_key="inv-idemp-mixed",
        )
        assert inv_retry["deduplicated"] is True
        assert inv_retry["investigation_uid"] == inv["investigation_uid"]

        owner_prose_entry = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="context",
            epistemic_kind="owner_prose",
            claim_summary="Owner context framing",
            owner_prose="Owner framing prose that assistants may read but never supersede.",
            access_classification="internal",
        )
        mixed_entry = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="literature_and_citations",
            epistemic_kind="observation",
            claim_summary="Benchmark summary with one internal and one restricted citation",
            citations=[
                {
                    "source_ref": "local:internal-cit-01",
                    "author_or_provider": "owner-sim",
                    "observed_at_utc": "2026-12-30T10:00:00Z",
                    "permitted_excerpt": "Internal safe benchmark excerpt.",
                    "access_classification": "internal",
                    "availability": "available",
                },
                {
                    "source_ref": "local:restricted-cit-02",
                    "author_or_provider": "owner-sim",
                    "observed_at_utc": "2026-12-30T10:01:00Z",
                    "permitted_excerpt": "RESTRICTED-CITATION-CANARY-991",
                    "access_classification": "restricted",
                    "availability": "available",
                },
            ],
            access_classification="internal",
            idempotency_key="contrib-idemp-mixed",
        )
        # Idempotent retry of add_notebook_contribution deduplicates cleanly
        mixed_retry = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv["investigation_uid"],
            domain="literature_and_citations",
            epistemic_kind="observation",
            claim_summary="Benchmark summary with one internal and one restricted citation",
            citations=[
                {
                    "source_ref": "local:internal-cit-01",
                    "author_or_provider": "owner-sim",
                    "observed_at_utc": "2026-12-30T10:00:00Z",
                    "permitted_excerpt": "Internal safe benchmark excerpt.",
                    "access_classification": "internal",
                    "availability": "available",
                },
                {
                    "source_ref": "local:restricted-cit-02",
                    "author_or_provider": "owner-sim",
                    "observed_at_utc": "2026-12-30T10:01:00Z",
                    "permitted_excerpt": "RESTRICTED-CITATION-CANARY-991",
                    "access_classification": "restricted",
                    "availability": "available",
                },
            ],
            access_classification="internal",
            idempotency_key="contrib-idemp-mixed",
        )
        assert mixed_retry["deduplicated"] is True
        assert mixed_retry["contribution_uid"] == mixed_entry["contribution_uid"]

        asst = assistant_context(
            actor_id="synth-asst-mixed",
            assigned_idea_uids={idea["idea_uid"]},
            assigned_investigation_uids={inv["investigation_uid"]},
        )
        nb_asst = get_investigation_notebook(conn, asst, inv["investigation_uid"])
        assert "RESTRICTED-CITATION-CANARY-991" not in str(nb_asst)
        lit_entries = nb_asst["domains"]["literature_and_citations"]
        assert len(lit_entries) == 1
        assert [c["source_ref"] for c in lit_entries[0]["citations"]] == ["local:internal-cit-01"]

        # Assistant cannot supersede owner_prose or mutate idea metadata/prose/state
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                asst,
                investigation_uid=inv["investigation_uid"],
                domain="context",
                epistemic_kind="observation",
                claim_summary="Trying to supersede owner prose",
                supersedes_uid=owner_prose_entry["contribution_uid"],
                revision_reason="Unauthorized overwrite",
            )
        from v2_ideas import revise_idea_owner_prose, transition_idea_state, update_idea_metadata
        with pytest.raises(ScopeAccessDeniedError):
            revise_idea_owner_prose(
                conn, asst, idea_uid=idea["idea_uid"], expected_version=idea["version"],
                new_owner_prose="Hijack", revision_reason="No",
            )
        with pytest.raises(ScopeAccessDeniedError):
            update_idea_metadata(conn, asst, idea_uid=idea["idea_uid"], expected_version=idea["version"], priority="low")
        with pytest.raises(ScopeAccessDeniedError):
            transition_idea_state(
                conn, asst, idea_uid=idea["idea_uid"], target_state="closed",
                expected_version=idea["version"], reason="Unauthorized close",
            )

