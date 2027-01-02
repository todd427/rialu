"""
v2_ideas/demo_fixtures.py — Reproducible synthetic end-to-end fixture for RIALU-002.

Exercises the complete non-privileged lifecycle on a disposable SQLite store:
1. One-sentence idea capture (optional title, no project/repo/machine/deadline/model account).
2. Investigation notebook across structured domains (commercial_assessment optional/omitted).
3. Two disagreeing research contributions with citations + missing source marker.
4. Revision preserving both original contributions and keeping missing source visible.
5. Restricted owner-only note with explicit synthetic canary token for scope-exclusion checks.
6. Synthetic local + fixture recall connectors (zero live Mnemos/Git/network) with anti-name-merge case.
7. Decision proposal history: defer (date + tags) -> reopen -> extend_existing (proposal only, zero provisioning).
8. Additional active deferred idea for revisit-by-date / revisit-by-tag demonstration.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from v2_ideas.access import assistant_context, owner_context
from v2_ideas.decisions import (
    propose_decision,
    reopen_after_decision,
    snapshot_prohibited_infrastructure_counts,
)
from v2_ideas.recall import (
    LocalSqliteRecallConnector,
    SyntheticFixtureRecallConnector,
    SyntheticRecallCandidate,
)
from v2_ideas.service import (
    add_notebook_contribution,
    capture_idea,
    open_investigation,
)
from v2_records.repository import create_project

RESTRICTED_CANARY_TOKEN = "CANARY-RESTRICTED-OWNER-NOTE-RIALU002"
RESTRICTED_RECALL_CANARY = "CANARY-RESTRICTED-MNEMOS-SYNTH-002"


def build_synthetic_recall_connectors(
    conn: sqlite3.Connection,
) -> list[Any]:
    """Return local SQLite + synthetic fixture connectors (zero live Mnemos/Git/network)."""
    mnemos_synth = SyntheticFixtureRecallConnector(
        "mnemos_synth",
        [
            SyntheticRecallCandidate(
                record_id="mnm_synth_001",
                record_type="mnemos_summary_synth",
                title="Offline Checkpoint Compaction Study (2025)",
                excerpt=(
                    "Prior synthetic evaluation of chunked checkpoint compression on offline notebook "
                    "indexing showed 38% peak RAM reduction when dictionary size stayed under 128 KiB."
                ),
                source_connector="mnemos_synth",
                source_ref="mnemos:synth:summary/2025-checkpoint-compaction",
                author_or_provider="synth-mnemos-local",
                observed_at_utc="2025-11-12T10:30:00.000Z",
                access_classification="internal",
                tenant_scope="owner-internal",
                tags=("memory-efficiency", "indexing", "offline-first"),
                citation_refs=("local:bench-2026-04-a",),
            ),
            SyntheticRecallCandidate(
                record_id="mnm_synth_002_name_only",
                record_type="mnemos_summary_synth",
                title="Offline Notebook Indexing Memory",
                excerpt="Unrelated historical UI layout sketch for bibliography font spacing.",
                source_connector="mnemos_synth",
                source_ref="mnemos:synth:summary/name-collision-example",
                author_or_provider="synth-mnemos-local",
                observed_at_utc="2025-08-04T14:00:00.000Z",
                access_classification="public_safe",
                tenant_scope="owner-internal",
                tags=("typography",),
                citation_refs=(),
            ),
            SyntheticRecallCandidate(
                record_id="mnm_synth_003_restricted",
                record_type="mnemos_summary_synth",
                title="Restricted Owner Strategy Memo",
                excerpt=f"Owner-only strategy note containing {RESTRICTED_RECALL_CANARY} for memory-efficiency indexing.",
                source_connector="mnemos_synth",
                source_ref="mnemos:synth:restricted/owner-memo-002",
                author_or_provider="owner-sim",
                observed_at_utc="2026-02-01T09:00:00.000Z",
                access_classification="restricted",
                tenant_scope="owner-internal",
                tags=("memory-efficiency", "indexing"),
                citation_refs=("local:bench-2026-04-a",),
            ),
        ],
    )
    git_synth = SyntheticFixtureRecallConnector(
        "git_synth",
        [
            SyntheticRecallCandidate(
                record_id="git_synth_001",
                record_type="git_brief_synth",
                title="ADR-SYNTH-04: Citation Offset Preservation in Local Indexes",
                excerpt=(
                    "Local indexing pipelines must preserve byte-exact citation provenance offsets "
                    "and distinguish missing sources from empty observations."
                ),
                source_connector="git_synth",
                source_ref="git:synth-org/synth-notebook@0000000:docs/adr-synth-04.md",
                author_or_provider="synth-git-fixture",
                observed_at_utc="2026-01-19T16:15:00.000Z",
                access_classification="public_safe",
                tenant_scope="owner-internal",
                tags=("provenance", "indexing"),
                citation_refs=("doi:10.0000/synth-chunk-overhead-2026",),
            ),
        ],
    )
    return [LocalSqliteRecallConnector(conn), mnemos_synth, git_synth]


def seed_end_to_end_fixture(conn: sqlite3.Connection) -> dict[str, Any]:
    """Populate a disposable v2-initialised SQLite database with the full RIALU-002 synthetic scenario."""
    owner = owner_context(actor_id="owner-sim")

    # Existing project record seeded BEFORE any decision proposals (used to test extend_existing without provisioning)
    existing_prj = create_project(
        conn,
        name="Synth Local Indexing Core",
        lifecycle_state="development",
        owner_prose="Existing synthetic research repository for offline indexing experiments.",
        created_at_utc="2026-01-05T09:00:00.000Z",
    )

    infra_before = snapshot_prohibited_infrastructure_counts(conn)

    # 1. Capture primary one-sentence idea WITHOUT optional working title, project, repo, machine, or deadline
    idea_primary = capture_idea(
        conn,
        owner,
        idea_sentence=(
            "Can deterministic chunked checkpoint compression cut offline notebook indexing "
            "peak RAM by 40% without losing citation provenance offsets?"
        ),
        title=None,
        provenance={"source": "owner_morning_note", "source_ref": "local:note/2026-12-30-a"},
        links=[{"ref": "local:bench-2026-04-a", "label": "Synthetic memory profile"}],
        tags=["memory-efficiency", "indexing", "offline-first"],
        priority="high",
        access_classification="internal",
        idempotency_key="demo-idea-primary",
        created_at_utc="2026-12-30T08:00:00.000Z",
    )

    # 2. Capture a second idea that stays deferred for the revisit queue demonstration
    idea_deferred = capture_idea(
        conn,
        owner,
        idea_sentence="Should we archive stale research notebooks with an explicit provenance digest after 90 days?",
        title="Notebook Archival Provenance Digest",
        provenance={"source": "owner_capture"},
        tags=["archival", "q1-review", "provenance"],
        priority="normal",
        access_classification="internal",
        idempotency_key="demo-idea-deferred",
        created_at_utc="2026-12-30T08:05:00.000Z",
    )
    deferred_contrib = add_notebook_contribution(
        conn,
        owner,
        idea_uid=idea_deferred["idea_uid"],
        domain="context",
        epistemic_kind="owner_prose",
        claim_summary="Initial archival retention thought",
        owner_prose="Wait for Q1 review before designing archival digests.",
        provenance_source="owner_direct",
        access_classification="internal",
        idempotency_key="demo-deferred-note",
        recorded_at_utc="2026-12-30T08:06:00.000Z",
    )
    deferred_proposal = propose_decision(
        conn,
        owner,
        idea_uid=idea_deferred["idea_uid"],
        choice="defer",
        rationale="Defer archival digest design until core indexing investigation concludes in Q1.",
        reviewed_evidence_uids=[deferred_contrib["contribution_uid"]],
        revisit_at_utc="2027-01-20T12:00:00.000Z",
        defer_tags=["q1-review", "archival"],
        idempotency_key="demo-idea-deferred-prop-1",
        recorded_at_utc="2026-12-30T08:10:00.000Z",
    )

    # 3. Capture a restricted owner-only idea (must remain hidden from non-owner scoped search)
    idea_restricted = capture_idea(
        conn,
        owner,
        idea_sentence=f"Private owner-only funding hypothesis: {RESTRICTED_CANARY_TOKEN} sensitivity test.",
        title="Restricted Funding Sensitivity Idea",
        tags=["restricted-eval"],
        priority="low",
        access_classification="restricted",
        idempotency_key="demo-idea-restricted",
        created_at_utc="2026-12-30T08:12:00.000Z",
    )

    # 4. Open investigation notebook for the primary idea (leaving commercial_assessment omitted/optional)
    inv_primary = open_investigation(
        conn,
        owner,
        idea_uid=idea_primary["idea_uid"],
        working_title="Offline Notebook Indexing Memory",
        question=(
            "Does deterministic chunked checkpoint compression reduce offline notebook indexing "
            "peak RAM by >=40% while preserving byte-exact citation provenance offsets?"
        ),
        owner_prose="Focus strictly on CPU-only offline determinism; no cloud indexers.",
        tags=["memory-efficiency", "indexing", "provenance"],
        priority="high",
        access_classification="internal",
        initial_domains={
            "context": "Offline notebooks grow past 10k entries and spike peak memory during local rebuilds.",
            "prior_attempts": "Naive whole-file gzip reduced disk size but doubled peak decompression RAM.",
            "falsification_criteria": "Reject if peak RAM drops by <25% or any citation byte offset drifts.",
            "smallest_informative_experiment": "Benchmark 1k, 10k, and 50k synthetic entries CPU-only with fixed seed.",
        },
        idempotency_key="demo-inv-primary",
        created_at_utc="2026-12-30T08:15:00.000Z",
    )

    # Scoped research assistants assigned to this investigation (cannot see restricted or write owner_prose)
    assistant_a = assistant_context(
        actor_id="synth-assistant-alpha",
        assigned_idea_uids={idea_primary["idea_uid"]},
        assigned_investigation_uids={inv_primary["investigation_uid"]},
    )
    assistant_b = assistant_context(
        actor_id="synth-assistant-beta",
        assigned_idea_uids={idea_primary["idea_uid"]},
        assigned_investigation_uids={inv_primary["investigation_uid"]},
    )

    # 5. Contributor A observation with citation
    contrib_a_orig = add_notebook_contribution(
        conn,
        assistant_a,
        investigation_uid=inv_primary["investigation_uid"],
        domain="feasibility",
        epistemic_kind="observation",
        claim_summary="Chunked dictionary compression cut synthetic peak RAM by 46% with exact citation offsets.",
        body="Measured 142 MiB -> 76 MiB across a 50k-entry synthetic fixture using 64 KiB independent chunks.",
        provenance_source="assistant_mcp_synth",
        provider="synth-codex",
        citations=[
            {
                "source_ref": "local:bench-2026-04-a",
                "author_or_provider": "synth-codex",
                "observed_at_utc": "2026-12-30T08:20:00.000Z",
                "permitted_excerpt": "64 KiB chunked pass: peak RSS 76.2 MiB vs 141.8 MiB baseline; 0 offset mismatches.",
                "access_classification": "internal",
                "availability": "available",
            }
        ],
        confidence=0.78,
        access_classification="internal",
        idempotency_key="demo-contrib-a-v1",
        recorded_at_utc="2026-12-30T08:25:00.000Z",
    )

    # 6. Contributor B disagrees with citation AND marks a missing historical source
    contrib_b_contra = add_notebook_contribution(
        conn,
        assistant_b,
        investigation_uid=inv_primary["investigation_uid"],
        domain="feasibility",
        epistemic_kind="judgement",
        stance="contradicts",
        contradicts_uid=contrib_a_orig["contribution_uid"],
        claim_summary="Dictionary training adds 35 MiB cold-start spike on small (<10 MiB) corpora.",
        body=(
            "Disagrees with blanket 46% gain: small notebooks incur dictionary build overhead that "
            "negates RAM savings unless chunk compression is gated by corpus size."
        ),
        provenance_source="assistant_mcp_synth",
        provider="synth-claude",
        citations=[
            {
                "source_ref": "doi:10.0000/synth-chunk-overhead-2026",
                "author_or_provider": "synth-claude",
                "observed_at_utc": "2026-12-30T08:28:00.000Z",
                "permitted_excerpt": "Small corpus (<10 MiB) dictionary build spiked transient heap by +34.8 MiB.",
                "access_classification": "public_safe",
                "availability": "available",
            },
            {
                "source_ref": "mnemos:synth:archived-2024-baseline",
                "author_or_provider": "synth-claude",
                "observed_at_utc": "2026-12-30T08:28:00.000Z",
                "permitted_excerpt": None,
                "access_classification": "internal",
                "availability": "missing",
                "missing_reason": "2024 raw memory trace archive is unavailable in local offline store.",
            },
        ],
        confidence=0.72,
        access_classification="internal",
        idempotency_key="demo-contrib-b-contra",
        recorded_at_utc="2026-12-30T08:30:00.000Z",
    )

    # 7. Explicit missing_evidence entry + hypothesis + risks/alternatives
    contrib_missing = add_notebook_contribution(
        conn,
        assistant_b,
        investigation_uid=inv_primary["investigation_uid"],
        domain="costs",
        epistemic_kind="missing_evidence",
        stance="missing_source",
        claim_summary="Missing SSD write-amplification telemetry for repeated incremental re-indexing.",
        missing_source_detail="No local NVMe SMART write-amplification baseline exists for chunked vs flat SQLite indexes.",
        provenance_source="assistant_mcp_synth",
        provider="synth-claude",
        access_classification="internal",
        idempotency_key="demo-contrib-missing-costs",
        recorded_at_utc="2026-12-30T08:35:00.000Z",
    )

    contrib_hypothesis = add_notebook_contribution(
        conn,
        assistant_a,
        investigation_uid=inv_primary["investigation_uid"],
        domain="alternatives",
        epistemic_kind="hypothesis",
        claim_summary="Adaptive chunk threshold (>16 MiB) avoids cold-start spike while retaining large-corpus savings.",
        body="Hypothesis: bypass dictionary training below 16 MiB and use plain chunk framing instead.",
        provenance_source="assistant_mcp_synth",
        provider="synth-codex",
        access_classification="public_safe",
        idempotency_key="demo-contrib-hypothesis",
        recorded_at_utc="2026-12-30T08:38:00.000Z",
    )

    # 8. Revision by Contributor A preserving BOTH original contributions and keeping missing source visible
    contrib_a_rev2 = add_notebook_contribution(
        conn,
        assistant_a,
        investigation_uid=inv_primary["investigation_uid"],
        domain="feasibility",
        epistemic_kind="observation",
        stance="supersedes",
        supersedes_uid=contrib_a_orig["contribution_uid"],
        revision_reason="Scoped 46% RAM reduction claim to corpora >= 16 MiB after reviewing synth-assistant-beta objection.",
        claim_summary="Chunked compression cuts peak RAM by 46% on corpora >= 16 MiB; bypass dictionary below 16 MiB.",
        body="Retains original 50k measurement while incorporating small-corpus threshold guard.",
        provenance_source="assistant_mcp_synth",
        provider="synth-codex",
        citations=[
            {
                "source_ref": "local:bench-2026-04-a",
                "author_or_provider": "synth-codex",
                "observed_at_utc": "2026-12-30T08:40:00.000Z",
                "permitted_excerpt": "Threshold-gated 64 KiB chunks: 76.2 MiB peak on 50k corpus, +0 MiB overhead on <16 MiB.",
                "access_classification": "internal",
                "availability": "available",
            }
        ],
        confidence=0.84,
        access_classification="internal",
        idempotency_key="demo-contrib-a-v2",
        recorded_at_utc="2026-12-30T08:42:00.000Z",
    )

    # 9. Restricted owner-only note with canary (must be completely withheld from assistant/viewer scopes)
    contrib_restricted = add_notebook_contribution(
        conn,
        owner,
        investigation_uid=inv_primary["investigation_uid"],
        domain="risks",
        epistemic_kind="owner_prose",
        claim_summary="Restricted owner strategic note",
        owner_prose=(
            f"Owner private note ({RESTRICTED_CANARY_TOKEN}): do not expose partner pricing "
            "or private hardware roadmap in scoped assistant exports."
        ),
        provenance_source="owner_private_note",
        provider="owner-manual",
        access_classification="restricted",
        idempotency_key="demo-contrib-restricted-canary",
        recorded_at_utc="2026-12-30T08:45:00.000Z",
    )

    # 10. Decision proposal history: Rev 1 defer -> reopen -> Rev 2 extend_existing (proposal ONLY!)
    proposal_rev1_defer = propose_decision(
        conn,
        owner,
        investigation_uid=inv_primary["investigation_uid"],
        choice="defer",
        rationale="Defer implementation proposal until small-corpus threshold objection is reconciled.",
        reviewed_evidence_uids=[
            contrib_a_orig["contribution_uid"],
            contrib_b_contra["contribution_uid"],
            contrib_missing["contribution_uid"],
        ],
        revisit_at_utc="2027-02-15T09:00:00.000Z",
        defer_tags=["q1-review", "memory-efficiency"],
        idempotency_key="demo-inv-prop-rev1-defer",
        recorded_at_utc="2026-12-30T08:50:00.000Z",
    )

    reopened_info = reopen_after_decision(
        conn,
        owner,
        investigation_uid=inv_primary["investigation_uid"],
        reason="Contributor A revised claim with 16 MiB adaptive threshold; ready to evaluate extension proposal.",
        reopened_at_utc="2026-12-30T08:55:00.000Z",
    )

    proposal_rev2_extend = propose_decision(
        conn,
        owner,
        investigation_uid=inv_primary["investigation_uid"],
        choice="extend_existing",
        rationale=(
            "Propose extending Synth Local Indexing Core with threshold-gated chunk compression "
            "(proposal only; requires separate private owner approval before any work starts)."
        ),
        reviewed_evidence_uids=[
            contrib_a_rev2["contribution_uid"],
            contrib_b_contra["contribution_uid"],
            contrib_missing["contribution_uid"],
            contrib_hypothesis["contribution_uid"],
        ],
        existing_project_uid=existing_prj["project_uid"],
        idempotency_key="demo-inv-prop-rev2-extend",
        recorded_at_utc="2026-12-30T09:00:00.000Z",
    )

    infra_after = snapshot_prohibited_infrastructure_counts(conn)
    assert infra_before == infra_after, f"Prohibited infrastructure mutation detected: {infra_before} != {infra_after}"

    return {
        "existing_project": existing_prj,
        "idea_primary": idea_primary,
        "idea_deferred": idea_deferred,
        "idea_restricted": idea_restricted,
        "investigation_primary": inv_primary,
        "contributions": {
            "alpha_orig": contrib_a_orig,
            "beta_contradicts": contrib_b_contra,
            "missing_costs": contrib_missing,
            "hypothesis": contrib_hypothesis,
            "alpha_rev2": contrib_a_rev2,
            "restricted_owner_note": contrib_restricted,
        },
        "proposals": {
            "deferred_idea_rev1": deferred_proposal,
            "primary_rev1_defer": proposal_rev1_defer,
            "primary_rev2_extend": proposal_rev2_extend,
        },
        "reopened_info": reopened_info,
        "infra_counts_unchanged": infra_before == infra_after,
    }
