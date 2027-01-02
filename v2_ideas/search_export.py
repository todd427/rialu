"""
v2_ideas/search_export.py — Scoped search and scoped JSON/Markdown export
with strict restricted-note exclusion (zero count, snippet, or canary leakage).
"""

from __future__ import annotations

import sqlite3
from typing import Any, Optional

from v2_ideas.access import AccessContext
from v2_ideas.decisions import list_decision_proposals
from v2_ideas.models import IdeasValidationError
from v2_ideas.service import (
    get_idea,
    get_investigation_notebook,
    list_contributions,
    list_ideas,
    list_investigations,
)
from v2_records.ids import utc_now
from v2_records.outbox import assert_secret_hygiene


def _make_snippet(text: str, query: str, max_len: int = 180) -> str:
    compact = " ".join((text or "").split())
    if not compact:
        return ""
    if not query:
        return compact[:max_len] + ("..." if len(compact) > max_len else "")
    low = compact.lower()
    q = query.strip().lower()
    idx = low.find(q)
    if idx < 0:
        return compact[:max_len] + ("..." if len(compact) > max_len else "")
    start = max(0, idx - 50)
    end = min(len(compact), idx + len(q) + 90)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(compact) else ""
    return prefix + compact[start:end] + suffix


def search_scoped_records(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    query: str = "",
    tag: Optional[str] = None,
    record_types: Optional[set[str]] = None,
    state: Optional[str] = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Search ideas, investigations, contributions, and decision proposals strictly within AccessContext.

    CRITICAL PRIVACY INVARIANT:
    Restricted records, restricted notes, and restricted citations are filtered OUT
    BEFORE matching, BEFORE snippet extraction, and BEFORE counting `total_count`,
    so unauthorised callers observe ZERO snippets, ZERO items, and ZERO count oracle.
    """
    if limit < 1 or limit > 200:
        raise IdeasValidationError("limit must be between 1 and 200.")

    allowed_types = record_types or {"idea", "investigation", "contribution", "decision_proposal"}
    q = (query or "").strip().lower()
    norm_tag = tag.strip().lower() if tag and tag.strip() else None

    matches: list[dict[str, Any]] = []

    # 1. Permitted ideas
    permitted_ideas = list_ideas(conn, ctx, state=state if state else None, tag=norm_tag)
    all_permitted_ideas = list_ideas(conn, ctx)
    if "idea" in allowed_types:
        for idea in permitted_ideas:
            haystack = " ".join([
                idea["title"],
                idea["idea_sentence"],
                " ".join(idea["tags"]),
                idea["closure_reason"] or "",
            ])
            if q and q not in haystack.lower():
                continue
            matches.append({
                "record_type": "idea",
                "record_id": idea["idea_uid"],
                "title": idea["title"],
                "state": idea["state"],
                "tags": idea["tags"],
                "access_classification": idea["access_classification"],
                "snippet": _make_snippet(idea["idea_sentence"], q),
                "updated_at_utc": idea["updated_at_utc"],
            })

    # 2. Permitted investigations
    permitted_invs = list_investigations(conn, ctx, state=state if state else None, tag=norm_tag)
    all_permitted_invs = list_investigations(conn, ctx)
    if "investigation" in allowed_types:
        for inv in permitted_invs:
            haystack = " ".join([
                inv["working_title"] or "",
                inv["question"],
                inv["owner_prose"] or "",
                " ".join(inv["tags"]),
                inv["closure_reason"] or "",
            ])
            if q and q not in haystack.lower():
                continue
            matches.append({
                "record_type": "investigation",
                "record_id": inv["investigation_uid"],
                "idea_uid": inv["idea_uid"],
                "title": inv["working_title"] or inv["question"],
                "state": inv["state"],
                "tags": inv["tags"],
                "access_classification": inv["access_classification"],
                "snippet": _make_snippet(inv["question"] + " " + (inv["owner_prose"] or ""), q),
                "updated_at_utc": inv["updated_at_utc"],
            })

    # 3. Permitted contributions (restricted notes, restricted parents, & restricted citations stripped)
    if "contribution" in allowed_types:
        inv_tags_by_uid = {i["investigation_uid"]: set(i["tags"]) for i in all_permitted_invs}
        idea_tags_by_uid = {i["idea_uid"]: set(i["tags"]) for i in all_permitted_ideas}
        for c in list_contributions(conn, ctx, include_superseded=True):
            if norm_tag is not None:
                parent_tags: set[str] = set()
                if c["investigation_uid"] and c["investigation_uid"] in inv_tags_by_uid:
                    parent_tags.update(inv_tags_by_uid[c["investigation_uid"]])
                if c["idea_uid"] and c["idea_uid"] in idea_tags_by_uid:
                    parent_tags.update(idea_tags_by_uid[c["idea_uid"]])
                if norm_tag not in parent_tags:
                    continue
            citation_text = " ".join(
                f"{cit['source_ref']} {cit.get('permitted_excerpt') or ''} {cit.get('missing_reason') or ''}"
                for cit in c["citations"]
            )
            text_body = " ".join(
                p for p in [
                    c["claim_summary"],
                    c["body"] or "",
                    c["owner_prose"] or "",
                    c["missing_source_detail"] or "",
                    citation_text,
                ] if p
            )
            if q and q not in text_body.lower():
                continue
            matches.append({
                "record_type": "contribution",
                "record_id": c["contribution_uid"],
                "investigation_uid": c["investigation_uid"],
                "idea_uid": c["idea_uid"],
                "domain": c["domain"],
                "epistemic_kind": c["epistemic_kind"],
                "author_id": c["author_id"],
                "access_classification": c["access_classification"],
                "snippet": _make_snippet(text_body, q),
                "updated_at_utc": c["recorded_at_utc"],
            })

    # 4. Permitted decision proposals (both investigation-level and idea-level, deduplicated by revision_uid)
    if "decision_proposal" in allowed_types:
        seen_prop_uids: set[str] = set()
        proposal_sources: list[tuple[list[dict[str, Any]], set[str]]] = []
        for inv in all_permitted_invs:
            proposal_sources.append((
                list_decision_proposals(conn, ctx, investigation_uid=inv["investigation_uid"]),
                set(inv["tags"]),
            ))
        for idea in all_permitted_ideas:
            proposal_sources.append((
                list_decision_proposals(conn, ctx, idea_uid=idea["idea_uid"]),
                set(idea["tags"]),
            ))
        for prop_list, parent_tags in proposal_sources:
            for prop in prop_list:
                if prop["revision_uid"] in seen_prop_uids:
                    continue
                seen_prop_uids.add(prop["revision_uid"])
                if norm_tag is not None and norm_tag not in (set(prop["defer_tags"]) | parent_tags):
                    continue
                haystack = " ".join([
                    prop["choice"] or "",
                    prop["rationale"] or "",
                    " ".join(prop["defer_tags"]),
                ])
                if q and q not in haystack.lower():
                    continue
                matches.append({
                    "record_type": "decision_proposal",
                    "record_id": prop["revision_uid"],
                    "investigation_uid": prop["investigation_uid"],
                    "idea_uid": prop["idea_uid"],
                    "choice": prop["choice"],
                    "state": prop["state"],
                    "proposal_only": True,
                    "access_classification": prop["access_classification"],
                    "snippet": _make_snippet(prop["rationale"] or "", q),
                    "updated_at_utc": prop["recorded_at_utc"],
                })

    matches.sort(key=lambda m: (m["updated_at_utc"], m["record_id"]), reverse=True)
    page = matches[:limit]

    return {
        "query": query,
        "tag_filter": norm_tag,
        "items": page,
        "total_count": len(matches),
        "returned_count": len(page),
        "has_more": len(matches) > limit,
        "restricted_excluded_without_count_leak": "restricted" not in ctx.allowed_classifications,
        "scope_applied": {
            "actor_id": ctx.actor_id,
            "actor_role": ctx.actor_role,
            "allowed_classifications": sorted(ctx.allowed_classifications),
            "synthetic_identity": True,
        },
    }


def export_investigation_json(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    investigation_uid: str,
    *,
    exported_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Export a scoped JSON bundle for an investigation (excluding restricted notes without count leak)."""
    notebook = get_investigation_notebook(conn, ctx, investigation_uid)
    proposals = list_decision_proposals(conn, ctx, investigation_uid=investigation_uid)

    bundle: dict[str, Any] = {
        "export_schema": "rialu.v2_ideas.investigation_export.v1",
        "exported_at_utc": exported_at_utc or utc_now(),
        "synthetic_identity_scope": {
            "actor_id": ctx.actor_id,
            "actor_role": ctx.actor_role,
            "allowed_classifications": sorted(ctx.allowed_classifications),
            "restricted_policy": (
                "included_for_owner_scope"
                if "restricted" in ctx.allowed_classifications
                else "excluded_without_count_leak"
            ),
        },
        "idea": notebook["linked_idea"],
        "investigation": notebook["investigation"],
        "domains": notebook["domains"],
        "commercial_assessment_present": notebook["commercial_assessment_present"],
        "contradictions": notebook["contradictions"],
        "revision_chains": notebook["revision_chains"],
        "missing_evidence": notebook["missing_evidence"],
        "decision_proposals": proposals,
        "counts": {
            **notebook["counts"],
            "visible_decision_proposals": len(proposals),
        },
    }
    assert_secret_hygiene(bundle)
    return bundle


def export_investigation_markdown(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    investigation_uid: str,
    *,
    exported_at_utc: Optional[str] = None,
) -> str:
    """Export a clean, human-readable scoped Markdown report (restricted notes completely absent)."""
    bundle = export_investigation_json(
        conn,
        ctx,
        investigation_uid,
        exported_at_utc=exported_at_utc,
    )
    inv = bundle["investigation"]
    idea = bundle["idea"]
    lines: list[str] = []

    title = inv.get("working_title") or inv["question"]
    lines.append(f"# Investigation Export: {title}")
    lines.append("")
    lines.append(f"- **Investigation UID:** `{inv['investigation_uid']}`")
    lines.append(f"- **State:** `{inv['state']}` (v{inv['version']})")
    lines.append(f"- **Access Classification:** `{inv['access_classification']}`")
    lines.append(f"- **Export Scope:** `{ctx.actor_id}` ({ctx.actor_role}; classifications: {', '.join(sorted(ctx.allowed_classifications))})")
    lines.append(f"- **Exported At (UTC):** `{bundle['exported_at_utc']}`")
    if inv["tags"]:
        lines.append(f"- **Tags:** {', '.join(inv['tags'])}")
    lines.append("")

    if idea is not None:
        lines.append("## Originating Idea")
        lines.append(f"- **Idea UID:** `{idea['idea_uid']}` (`{idea['state']}`)")
        lines.append(f"- **Owner Sentence:** {idea['idea_sentence']}")
        lines.append("")

    lines.append("## Investigation Question & Owner Prose")
    lines.append(f"**Question:** {inv['question']}")
    if inv.get("owner_prose"):
        lines.append("")
        lines.append(inv["owner_prose"])
    lines.append("")

    lines.append("## Structured Notebook Domains")
    for domain_name, entries in bundle["domains"].items():
        if domain_name == "commercial_assessment" and entries is None:
            lines.append("### Commercial Assessment (Optional)")
            lines.append("_Not provided._")
            lines.append("")
            continue
        lines.append(f"### {domain_name.replace('_', ' ').title()}")
        if not entries:
            lines.append("_No permitted entries recorded._")
            lines.append("")
            continue
        for entry in entries:
            sup_tag = " [SUPERSEDED ORIGINAL PRESERVED]" if entry.get("is_superseded") else ""
            lines.append(
                f"- **[{entry['epistemic_kind']}]** ({entry['author_id']} / `{entry['provider']}` / v{entry['revision_number']}){sup_tag}: {entry['claim_summary']}"
            )
            if entry.get("owner_prose"):
                lines.append(f"  - Owner prose: {entry['owner_prose']}")
            if entry.get("body"):
                lines.append(f"  - Detail: {entry['body']}")
            for cit in entry.get("citations") or []:
                if cit.get("availability") == "available":
                    lines.append(
                        f"  - Citation `{cit['source_ref']}` ({cit['author_or_provider']}, {cit['observed_at_utc']}, `{cit['access_classification']}`): \"{cit['permitted_excerpt']}\""
                    )
                else:
                    lines.append(
                        f"  - Missing Citation `{cit['source_ref']}` ({cit['author_or_provider']}, {cit['observed_at_utc']}): [{cit['availability']}] {cit.get('missing_reason')}"
                    )
        lines.append("")

    lines.append("## Contradictory Claims Preserved")
    if not bundle["contradictions"]:
        lines.append("_None recorded._")
    else:
        for pair in bundle["contradictions"]:
            lines.append(
                f"- **{pair['original_author']}** (`{pair['original_contribution_uid']}`): {pair['original_claim']}"
            )
            lines.append(
                f"  - **Disagreed by {pair['opposing_author']}** (`{pair['opposing_contribution_uid']}`): {pair['opposing_claim']}"
            )
    lines.append("")

    lines.append("## Missing Evidence & Unavailable Sources")
    if not bundle["missing_evidence"]:
        lines.append("_None recorded._")
    else:
        for item in bundle["missing_evidence"]:
            if item["kind"] == "missing_evidence_entry":
                lines.append(f"- **[{item['domain']}]** {item['claim_summary']} — {item['missing_source_detail']}")
            else:
                lines.append(f"- **[{item['domain']}]** Citation `{item['source_ref']}` ({item['availability']}): {item.get('missing_reason')}")
    lines.append("")

    lines.append("## Decision Proposals (Proposal Only — No Privileged Approval or Provisioning)")
    if not bundle["decision_proposals"]:
        lines.append("_No decision proposals recorded._")
    else:
        for prop in bundle["decision_proposals"]:
            lines.append(
                f"- **Rev {prop['revision_number']} (`{prop['choice']}`)** — Status: `{prop['state']}` / Owner disposition: `{prop['owner_disposition']}` (`{prop['recorded_at_utc']}`)"
            )
            lines.append(f"  - Rationale: {prop['rationale']}")
            if prop.get("revisit_at_utc") or prop.get("defer_tags"):
                lines.append(f"  - Deferral: revisit={prop.get('revisit_at_utc')}, tags={prop.get('defer_tags')}")
            if prop.get("project_preparation_ref"):
                pref = prop["project_preparation_ref"]
                lines.append(
                    f"  - Preparation Link (NO work started / NO provisioning): `{pref['preparation_ref_id']}` ({pref['mode']})"
                )
    lines.append("")
    return "\n".join(lines)
