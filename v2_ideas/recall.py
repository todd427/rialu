"""
v2_ideas/recall.py — Synthetic related-record recall with explicit ranking
rationale, strict scope enforcement, and anti-name-only-merge protection.

BOUNDARY CONTRACT (RIALU-002 Wave 7):
- Uses ONLY local disposable SQLite records and in-memory synthetic fixture
  connectors (`mnemos_synth`, `git_synth`, `portfolio_synth`).
- ZERO live Mnemos, Git subprocess, network, or external API calls.
- NEVER merges records by title/name alone.
- Filters by caller's AccessContext BEFORE ranking and BEFORE counting so
  restricted records yield zero snippets, zero scores, and zero count leakage.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Protocol

from v2_ideas.access import AccessContext
from v2_ideas.models import (
    IdeasValidationError,
    NameOnlyMergeError,
    validate_classification,
)
from v2_ideas.service import (
    get_idea,
    get_investigation,
    list_contributions,
    list_ideas,
    list_investigations,
)
from v2_records.ids import normalize_utc

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]{2,}")
STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "about",
    "have", "has", "had", "are", "was", "were", "will", "would", "could",
    "should", "can", "not", "but", "our", "out", "use", "using", "used",
    "what", "when", "where", "which", "while", "how", "why", "before",
    "after", "over", "under", "between", "without", "within", "than",
})


@dataclass(frozen=True)
class SyntheticRecallCandidate:
    """One synthetic or local candidate record exposed by a recall connector."""

    record_id: str
    record_type: str
    title: str
    excerpt: str
    source_connector: str
    source_ref: str
    author_or_provider: str
    observed_at_utc: str
    access_classification: str = "internal"
    tenant_scope: str = "owner-internal"
    tags: tuple[str, ...] = ()
    citation_refs: tuple[str, ...] = ()
    programme_uid: Optional[str] = None
    idea_uid: Optional[str] = None
    investigation_uid: Optional[str] = None

    def __post_init__(self) -> None:
        if not self.record_id or not self.source_ref or not self.author_or_provider:
            raise IdeasValidationError("SyntheticRecallCandidate requires record_id, source_ref, and author_or_provider.")
        validate_classification(self.access_classification)
        norm = normalize_utc(self.observed_at_utc)
        if norm is None:
            raise IdeasValidationError("SyntheticRecallCandidate.observed_at_utc must be a valid UTC timestamp.")


class RecallConnector(Protocol):
    """Protocol for purely local / synthetic recall connectors (no live network)."""

    name: str
    is_synthetic: bool

    def fetch_permitted_candidates(
        self,
        ctx: AccessContext,
        *,
        exclude_record_ids: frozenset[str] = frozenset(),
    ) -> list[SyntheticRecallCandidate]:
        ...


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in TOKEN_RE.findall((text or "").lower())
        if tok not in STOPWORDS
    }


def _bounded_excerpt(text: str, max_len: int = 240) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


class LocalSqliteRecallConnector:
    """Authorised local disposable SQLite recall connector (ideas, investigations, projects)."""

    name: str = "local_sqlite"
    is_synthetic: bool = True

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def fetch_permitted_candidates(
        self,
        ctx: AccessContext,
        *,
        exclude_record_ids: frozenset[str] = frozenset(),
    ) -> list[SyntheticRecallCandidate]:
        candidates: list[SyntheticRecallCandidate] = []

        # 1. Permitted ideas
        for idea in list_ideas(self._conn, ctx):
            if idea["idea_uid"] in exclude_record_ids:
                continue
            candidates.append(
                SyntheticRecallCandidate(
                    record_id=idea["idea_uid"],
                    record_type="idea",
                    title=idea["title"],
                    excerpt=_bounded_excerpt(idea["idea_sentence"]),
                    source_connector=self.name,
                    source_ref=f"local:v2_ideas:{idea['idea_uid']}",
                    author_or_provider=idea["owner_id"],
                    observed_at_utc=idea["updated_at_utc"],
                    access_classification=idea["access_classification"],
                    tenant_scope=idea["tenant_scope"],
                    tags=tuple(idea["tags"]),
                    programme_uid=idea["programme_uid"],
                    idea_uid=idea["idea_uid"],
                )
            )

        # 2. Permitted investigations + their visible citations
        for inv in list_investigations(self._conn, ctx):
            if inv["investigation_uid"] in exclude_record_ids:
                continue
            contribs = list_contributions(
                self._conn,
                ctx,
                investigation_uid=inv["investigation_uid"],
                include_superseded=False,
            )
            cit_refs = tuple(
                sorted({
                    cit["source_ref"]
                    for c in contribs
                    for cit in c["citations"]
                    if cit.get("source_ref")
                })
            )
            summary_parts = [inv["question"]]
            for c in contribs[:3]:
                if c["claim_summary"]:
                    summary_parts.append(c["claim_summary"])
            candidates.append(
                SyntheticRecallCandidate(
                    record_id=inv["investigation_uid"],
                    record_type="investigation",
                    title=inv["working_title"] or inv["question"],
                    excerpt=_bounded_excerpt(" | ".join(summary_parts)),
                    source_connector=self.name,
                    source_ref=f"local:v2_investigations:{inv['investigation_uid']}",
                    author_or_provider=inv["owner_id"],
                    observed_at_utc=inv["updated_at_utc"],
                    access_classification=inv["access_classification"],
                    tenant_scope=inv["tenant_scope"],
                    tags=tuple(inv["tags"]),
                    citation_refs=cit_refs,
                    programme_uid=inv["programme_uid"],
                    idea_uid=inv["idea_uid"],
                    investigation_uid=inv["investigation_uid"],
                )
            )

        # 3. Existing local v2_projects (read-only; strictly subject to AccessContext without bypass)
        if ctx.can_access_record(
            tenant_scope="owner-internal",
            access_classification="internal",
            idea_uid=None,
            investigation_uid=None,
        ):
            rows = self._conn.execute(
                """
                SELECT project_uid, name, lifecycle_state, owner_prose, programme_uid, updated_at_utc
                FROM v2_projects
                ORDER BY updated_at_utc DESC, project_uid ASC
                """
            ).fetchall()
            for r in rows:
                puid = str(r["project_uid"])
                if puid in exclude_record_ids:
                    continue
                candidates.append(
                    SyntheticRecallCandidate(
                        record_id=puid,
                        record_type="project",
                        title=str(r["name"]),
                        excerpt=_bounded_excerpt(
                            r["owner_prose"] or f"Existing project ({r['lifecycle_state']})"
                        ),
                        source_connector="portfolio_local_sqlite",
                        source_ref=f"local:v2_projects:{puid}",
                        author_or_provider="portfolio_register",
                        observed_at_utc=str(r["updated_at_utc"]),
                        access_classification="internal",
                        tenant_scope="owner-internal",
                        programme_uid=r["programme_uid"],
                    )
                )

        return candidates


class SyntheticFixtureRecallConnector:
    """In-memory synthetic fixture connector (simulates mnemos_synth / git_synth offline)."""

    is_synthetic: bool = True

    def __init__(
        self,
        name: str,
        records: Iterable[SyntheticRecallCandidate],
    ) -> None:
        if not name or not name.strip():
            raise IdeasValidationError("Connector name is required.")
        self.name = name.strip()
        self._records = list(records)

    def fetch_permitted_candidates(
        self,
        ctx: AccessContext,
        *,
        exclude_record_ids: frozenset[str] = frozenset(),
    ) -> list[SyntheticRecallCandidate]:
        permitted: list[SyntheticRecallCandidate] = []
        for rec in self._records:
            if rec.record_id in exclude_record_ids:
                continue
            if not ctx.can_access_record(
                tenant_scope=rec.tenant_scope,
                access_classification=rec.access_classification,
                idea_uid=rec.idea_uid,
                investigation_uid=rec.investigation_uid,
            ):
                continue
            permitted.append(rec)
        return permitted


def verify_not_name_only_merge(
    record_a: dict[str, Any],
    record_b: dict[str, Any],
) -> None:
    """Explicit guardrail: reject any attempt to merge or equate two records by title/name alone.

    Requires an explicit shared stable opaque identifier (idea_uid, investigation_uid,
    project_uid, or canonical_entity_uid) — identical titles/names NEVER establish identity.
    """
    uid_keys = ("idea_uid", "investigation_uid", "project_uid", "canonical_entity_uid")
    shared_uids = [
        k for k in uid_keys
        if record_a.get(k) and record_b.get(k) and str(record_a[k]) == str(record_b[k])
    ]
    if shared_uids:
        return

    name_a = str(record_a.get("title") or record_a.get("name") or "").strip().lower()
    name_b = str(record_b.get("title") or record_b.get("name") or "").strip().lower()
    if name_a and name_a == name_b:
        raise NameOnlyMergeError(
            f"Refused to merge records sharing only title/name {name_a!r}; "
            "records MUST be linked by stable opaque identifiers, never merged by name alone."
        )
    raise NameOnlyMergeError(
        "Refused to merge records without a shared stable opaque identifier."
    )


def suggest_related_records(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    idea_uid: Optional[str] = None,
    investigation_uid: Optional[str] = None,
    query_text: Optional[str] = None,
    query_tags: Optional[list[str]] = None,
    connectors: Optional[list[RecallConnector]] = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Suggest related records from authorised local & synthetic connectors with explicit match rationale.

    - Never contacts live Mnemos, Git, or external networks.
    - Never merges records by name alone (`can_auto_merge` is always `False`).
    - Filters restricted records BEFORE scoring and counting (zero leakage).
    """
    if limit < 1 or limit > 100:
        raise IdeasValidationError("limit must be between 1 and 100.")

    seed_title = ""
    seed_body_parts: list[str] = []
    seed_tags: set[str] = set(t.strip().lower() for t in (query_tags or []) if t.strip())
    seed_citations: set[str] = set()
    seed_programme: Optional[str] = None
    exclude_ids: set[str] = set()

    if investigation_uid is not None:
        inv = get_investigation(conn, ctx, investigation_uid)
        exclude_ids.add(inv["investigation_uid"])
        if inv["idea_uid"]:
            exclude_ids.add(inv["idea_uid"])
        seed_title = inv["working_title"] or inv["question"]
        seed_body_parts.append(inv["question"])
        if inv["owner_prose"]:
            seed_body_parts.append(inv["owner_prose"])
        seed_tags.update(inv["tags"])
        seed_programme = inv["programme_uid"]
        for c in list_contributions(conn, ctx, investigation_uid=investigation_uid, include_superseded=False):
            seed_body_parts.append(c["claim_summary"])
            if c["body"]:
                seed_body_parts.append(c["body"])
            for cit in c["citations"]:
                seed_citations.add(cit["source_ref"])
    elif idea_uid is not None:
        idea = get_idea(conn, ctx, idea_uid)
        exclude_ids.add(idea["idea_uid"])
        seed_title = idea["title"]
        seed_body_parts.append(idea["idea_sentence"])
        seed_tags.update(idea["tags"])
        seed_programme = idea["programme_uid"]

    if query_text:
        seed_body_parts.append(query_text)

    seed_title_tokens = _tokenize(seed_title)
    seed_body_tokens = _tokenize(" ".join(seed_body_parts))
    all_seed_tokens = seed_title_tokens | seed_body_tokens

    active_connectors: list[RecallConnector] = (
        list(connectors)
        if connectors is not None
        else [LocalSqliteRecallConnector(conn)]
    )

    scored: list[dict[str, Any]] = []
    connector_names: list[str] = []
    seen_record_keys: set[tuple[str, str]] = set()

    for connector in active_connectors:
        connector_names.append(connector.name)
        for cand in connector.fetch_permitted_candidates(
            ctx,
            exclude_record_ids=frozenset(exclude_ids),
        ):
            dedup_key = (cand.source_connector, cand.record_id)
            if dedup_key in seen_record_keys:
                continue
            seen_record_keys.add(dedup_key)

            cand_tags = {t.strip().lower() for t in cand.tags if t.strip()}
            cand_cits = set(cand.citation_refs)
            cand_title_tokens = _tokenize(cand.title)
            cand_excerpt_tokens = _tokenize(cand.excerpt)

            shared_tags = sorted(seed_tags & cand_tags)
            shared_cits = sorted(seed_citations & cand_cits)
            shared_body_terms = sorted(all_seed_tokens & cand_excerpt_tokens)
            shared_title_terms = sorted(all_seed_tokens & cand_title_tokens)
            same_programme = bool(seed_programme and cand.programme_uid and seed_programme == cand.programme_uid)

            exact_title_collision = bool(
                seed_title.strip()
                and cand.title.strip()
                and seed_title.strip().lower() == cand.title.strip().lower()
            )
            substantive_signals = bool(shared_tags or shared_cits or shared_body_terms or same_programme)
            name_only_match = (exact_title_collision or bool(shared_title_terms)) and not substantive_signals

            score = 0.0
            match_reasons: list[str] = []

            if shared_cits:
                score += 4.0 * len(shared_cits)
                match_reasons.append(f"Shared citation reference(s): {', '.join(shared_cits[:3])}")
            if shared_tags:
                score += 2.5 * len(shared_tags)
                match_reasons.append(f"Shared tag(s): {', '.join(shared_tags[:5])}")
            if same_programme:
                score += 1.5
                match_reasons.append(f"Same programme_uid: {seed_programme}")
            if shared_body_terms:
                score += min(3.0, 0.75 * len(shared_body_terms))
                match_reasons.append(f"Shared substantive term(s): {', '.join(shared_body_terms[:6])}")
            if shared_title_terms:
                # Title overlap gets a small capped score and NEVER justifies merging
                score += min(1.0, 0.4 * len(shared_title_terms))
                match_reasons.append(
                    f"Title keyword overlap ({', '.join(shared_title_terms[:4])}) — advisory only, never identity"
                )

            if score <= 0.0:
                continue

            identity_warning = (
                "Name/title overlap only — NEVER merge by name alone; requires explicit opaque-ID verification."
                if name_only_match
                else "Suggested related record only — manual review required; never auto-merged."
            )

            scored.append({
                "record_id": cand.record_id,
                "record_type": cand.record_type,
                "title": cand.title,
                "source_connector": cand.source_connector,
                "source_ref": cand.source_ref,
                "author_or_provider": cand.author_or_provider,
                "observed_at_utc": normalize_utc(cand.observed_at_utc),
                "permitted_excerpt": cand.excerpt,
                "access_classification": cand.access_classification,
                "score": round(score, 4),
                "score_breakdown": {
                    "citation_overlap": len(shared_cits),
                    "tag_overlap": len(shared_tags),
                    "body_term_overlap": len(shared_body_terms),
                    "title_term_overlap": len(shared_title_terms),
                    "same_programme": same_programme,
                },
                "match_reasons": match_reasons,
                "name_only_match": name_only_match,
                "can_auto_merge": False,
                "identity_warning": identity_warning,
            })

    scored.sort(key=lambda item: (-item["score"], item["record_id"]))
    trimmed = scored[:limit]

    return {
        "suggestions": trimmed,
        "total_permitted_matches": len(scored),
        "returned_count": len(trimmed),
        "connectors_used": connector_names,
        "synthetic_only": True,
        "auto_merge_enabled": False,
        "scope_applied": {
            "actor_id": ctx.actor_id,
            "actor_role": ctx.actor_role,
            "allowed_classifications": sorted(ctx.allowed_classifications),
            "synthetic_identity": True,
        },
    }
