"""
v2_ideas/decisions.py — Non-privileged decision proposals, deferral retrieval,
reopen/extend history, and non-provisioning preparation links (RIALU-002 G3).

STRICT BOUNDARY CONTRACT:
- Uses existing DEC-001 storage seam (`v2_decisions`, immutable `v2_decision_revisions`)
  with `state="proposal"` ONLY and `authority=DEFAULT_INERT_AUTHORITY`.
- NEVER writes `approved` or `revoked` revisions (even when recording an owner's
  draft choice). Owner disposition stays explicitly `pending_private_owner_approval`.
- NEVER creates projects (`projects`/`v2_projects`), repositories, worktrees,
  job proposals, runs, sessions, or infrastructure allocations.
- Preserves all prior decision revisions immutably across defer, reopen, and extend.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from slugs import atomic_write_savepoint, parse_utc
from v2_ideas.access import AccessContext
from v2_ideas.models import (
    DECISION_CHOICE_SET,
    MAX_BODY_LEN,
    DecisionProposalPolicyError,
    IdeasValidationError,
    ScopeAccessDeniedError,
    most_restrictive_classification,
    normalize_tags,
    require_non_empty_text,
    validate_classification,
)
from v2_ideas.service import (
    PRODUCER_NAME,
    get_idea,
    get_investigation,
    list_contributions,
    transition_idea_state,
    transition_investigation_state,
)
from v2_records.authority import DEFAULT_INERT_AUTHORITY
from v2_records.decision_seam import (
    append_decision_revision,
    create_decision_register,
    get_decision,
    list_decision_revisions,
)
from v2_records.ids import new_uid, normalize_utc, utc_now
from v2_records.repository import record_event

INFRASTRUCTURE_PROHIBITED_TABLES: tuple[str, ...] = (
    "projects",
    "v2_projects",
    "v2_repositories",
    "v2_worktrees",
    "v2_job_proposals",
    "v2_runs",
    "v2_run_attempts",
    "v2_sessions",
    "v2_machines",
    "v2_resource_allocations",
    "v2_publication_records",
    "agent_actions",
    "terminal_sessions",
)


def decision_key_for_subject(subject_type: str, subject_uid: str) -> str:
    """Build deterministic DEC-001 decision_key matching DECISION_KEY_RE."""
    if subject_type not in {"idea", "investigation"}:
        raise IdeasValidationError(f"Unsupported subject_type: {subject_type!r}")
    cleaned = subject_uid.strip().lower()
    if not cleaned:
        raise IdeasValidationError("subject_uid must be non-empty.")
    return f"research.proposal.{subject_type}.{cleaned}"


def snapshot_prohibited_infrastructure_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Capture row counts of every table that RIALU-002 decision proposals MUST NOT create rows in."""
    counts: dict[str, int] = {}
    for tbl in INFRASTRUCTURE_PROHIBITED_TABLES:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (tbl,),
        ).fetchone()
        if exists is None:
            counts[tbl] = 0
        else:
            counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
    return counts


def _parse_optional_utc(ts: Optional[str], *, field_name: str) -> Optional[str]:
    if ts is None:
        return None
    try:
        return normalize_utc(ts)
    except ValueError as exc:
        raise IdeasValidationError(f"Malformed {field_name}: {exc}") from exc


def _resolve_subject(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    investigation_uid: Optional[str],
    idea_uid: Optional[str],
) -> tuple[str, str, dict[str, Any]]:
    if investigation_uid is not None:
        inv = get_investigation(conn, ctx, investigation_uid)
        if idea_uid is not None and inv["idea_uid"] != idea_uid:
            raise IdeasValidationError(
                "Provided idea_uid does not match investigation's linked idea_uid."
            )
        return "investigation", inv["investigation_uid"], inv
    if idea_uid is not None:
        idea = get_idea(conn, ctx, idea_uid)
        return "idea", idea["idea_uid"], idea
    raise IdeasValidationError("Either investigation_uid or idea_uid must be provided.")


def _validate_reviewed_evidence(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    subject_type: str,
    subject_uid: str,
    reviewed_evidence_uids: list[str],
) -> list[dict[str, Any]]:
    """Verify every cited evidence contribution exists, belongs to subject, and is accessible."""
    if not isinstance(reviewed_evidence_uids, (list, tuple)) or not reviewed_evidence_uids:
        raise IdeasValidationError(
            "reviewed_evidence_uids must be a non-empty list of existing contribution UIDs."
        )

    if subject_type == "investigation":
        permitted = list_contributions(conn, ctx, investigation_uid=subject_uid, include_superseded=True)
    else:
        permitted = list_contributions(conn, ctx, idea_uid=subject_uid, include_superseded=True)

    by_uid = {c["contribution_uid"]: c for c in permitted}
    reviewed: list[dict[str, Any]] = []
    seen: set[str] = set()

    for raw_uid in reviewed_evidence_uids:
        uid = require_non_empty_text(raw_uid, field_name="reviewed_evidence_uid", max_len=128)
        if uid in seen:
            continue
        seen.add(uid)
        entry = by_uid.get(uid)
        if entry is None:
            raise IdeasValidationError(
                f"Reviewed evidence contribution {uid!r} was not found or is not accessible on {subject_type} {subject_uid!r}."
            )
        reviewed.append({
            "contribution_uid": entry["contribution_uid"],
            "revision_number": entry["revision_number"],
            "domain": entry["domain"],
            "epistemic_kind": entry["epistemic_kind"],
            "source_ref": entry["source_ref"],
            "author_id": entry["author_id"],
            "recorded_at_utc": entry["recorded_at_utc"],
            "access_classification": entry["access_classification"],
        })

    return reviewed


def _format_proposal_revision(
    rev: dict[str, Any],
    ctx: AccessContext,
) -> Optional[dict[str, Any]]:
    val = rev.get("value") if isinstance(rev.get("value"), dict) else {}
    classification = str(val.get("access_classification") or "internal")
    tenant_scope = str(val.get("tenant_scope") or "owner-internal")
    idea_uid = val.get("idea_uid")
    investigation_uid = val.get("investigation_uid")
    if not ctx.can_access_record(
        tenant_scope=tenant_scope,
        access_classification=classification,
        idea_uid=idea_uid,
        investigation_uid=investigation_uid,
    ):
        return None

    # Filter reviewed evidence list against caller clearance (no restricted metadata leak)
    visible_evidence = [
        ev for ev in (val.get("reviewed_evidence") or [])
        if ctx.can_view_classification(ev.get("access_classification", "internal"))
    ]

    return {
        "revision_uid": rev["revision_uid"],
        "decision_uid": rev["decision_uid"],
        "decision_key": rev["decision_key"],
        "revision_number": int(rev["revision_number"]),
        "state": rev["state"],
        "proposal_only": True,
        "owner_disposition": val.get("owner_disposition", "pending_private_owner_approval"),
        "authority_mode": rev["authority_mode"],
        "approver_id": rev["approver_id"],
        "choice": val.get("choice"),
        "rationale": rev["reason"] or val.get("rationale"),
        "reviewed_evidence": visible_evidence,
        "source_refs": list(rev.get("source_refs") or []),
        "subject_type": val.get("subject_type"),
        "subject_uid": val.get("subject_uid"),
        "idea_uid": idea_uid,
        "investigation_uid": investigation_uid,
        "existing_project_uid": val.get("existing_project_uid"),
        "project_preparation_ref": val.get("project_preparation_ref"),
        "next_investigation_focus": val.get("next_investigation_focus"),
        "revisit_at_utc": val.get("revisit_at_utc"),
        "defer_tags": list(val.get("defer_tags") or []),
        "supersedes_revision_uid": rev.get("supersedes_revision_uid"),
        "recorded_at_utc": rev["recorded_at_utc"],
        "access_classification": classification,
        "tenant_scope": tenant_scope,
        "proposed_by": val.get("proposed_by"),
        "deduplicated": bool(rev.get("deduplicated", False)),
    }


def propose_decision(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    choice: str,
    rationale: str,
    reviewed_evidence_uids: list[str],
    idempotency_key: str,
    investigation_uid: Optional[str] = None,
    idea_uid: Optional[str] = None,
    existing_project_uid: Optional[str] = None,
    allow_fixture_project_ref: bool = False,
    intended_project_title: Optional[str] = None,
    next_investigation_focus: Optional[str] = None,
    revisit_at_utc: Optional[str] = None,
    defer_tags: Optional[list[str]] = None,
    access_classification: Optional[str] = None,
    requested_state: str = "proposal",
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Record a non-privileged decision proposal on the DEC-001 storage seam (`state='proposal'` ONLY).

    Supports all five named choices:
    - `create`: links to a non-provisioning future project preparation reference.
    - `extend_existing`: references an existing `v2_projects` record (or explicit fixture ref)
      without mutating `v2_projects` or provisioning infrastructure.
    - `investigate_further`: records follow-up focus and keeps investigation active.
    - `defer`: requires `revisit_at_utc` and/or `defer_tags` so deferred items are retrievable
      by date or tag.
    - `abandon`: records reasoned abandonment proposal while keeping all intellectual history.

    NEVER approves, revokes, provisions projects/repos, or dispatches jobs.
    """
    if requested_state != "proposal":
        raise DecisionProposalPolicyError(
            f"RIALU-002 permits DEC-001 state='proposal' ONLY; privileged state {requested_state!r} is strictly prohibited."
        )
    if choice not in DECISION_CHOICE_SET:
        raise IdeasValidationError(
            f"Invalid decision choice {choice!r}; expected one of {sorted(DECISION_CHOICE_SET)}."
        )

    cleaned_rationale = require_non_empty_text(rationale, field_name="rationale", max_len=MAX_BODY_LEN)
    cleaned_idemp = require_non_empty_text(idempotency_key, field_name="idempotency_key", max_len=160)
    ts_utc = _parse_optional_utc(recorded_at_utc, field_name="recorded_at_utc") or utc_now()

    subject_type, subject_uid, subject = _resolve_subject(
        conn,
        ctx,
        investigation_uid=investigation_uid,
        idea_uid=idea_uid,
    )
    resolved_idea_uid = subject["idea_uid"] if subject_type == "investigation" else subject_uid
    resolved_inv_uid = subject_uid if subject_type == "investigation" else None

    effective_class = validate_classification(
        access_classification if access_classification is not None else subject["access_classification"]
    )
    ctx.require_write(
        tenant_scope=subject["tenant_scope"],
        access_classification=effective_class,
        owner_only=True,
        idea_uid=resolved_idea_uid,
        investigation_uid=resolved_inv_uid,
        action_label=f"record {choice} decision proposal",
    )

    reviewed_evidence = _validate_reviewed_evidence(
        conn,
        ctx,
        subject_type=subject_type,
        subject_uid=subject_uid,
        reviewed_evidence_uids=reviewed_evidence_uids,
    )
    # Proposal classification must be at least as strict as any cited evidence it summarises
    effective_class = most_restrictive_classification(
        effective_class,
        *(ev["access_classification"] for ev in reviewed_evidence),
    )

    # Choice-specific validations (ZERO infrastructure side effects)
    norm_revisit_utc: Optional[str] = None
    norm_defer_tags: list[str] = []
    prep_ref: Optional[dict[str, Any]] = None
    verified_existing_project_uid: Optional[str] = None
    linked_project_uid_col: Optional[str] = None
    cleaned_focus: Optional[str] = None

    if choice == "defer":
        norm_revisit_utc = _parse_optional_utc(revisit_at_utc, field_name="revisit_at_utc")
        norm_defer_tags = normalize_tags(defer_tags)
        if norm_revisit_utc is None and not norm_defer_tags:
            raise IdeasValidationError(
                "Choice 'defer' requires revisit_at_utc and/or at least one tag in defer_tags."
            )
    elif choice == "extend_existing":
        if not existing_project_uid or not str(existing_project_uid).strip():
            raise IdeasValidationError(
                "Choice 'extend_existing' requires an existing_project_uid reference."
            )
        cand_prj = str(existing_project_uid).strip()
        prj_row = conn.execute(
            "SELECT project_uid, name, lifecycle_state FROM v2_projects WHERE project_uid = ?",
            (cand_prj,),
        ).fetchone()
        if prj_row is not None:
            verified_existing_project_uid = str(prj_row["project_uid"])
            linked_project_uid_col = verified_existing_project_uid
            target_name = str(prj_row["name"])
        elif allow_fixture_project_ref and cand_prj.startswith("prj_fixture_"):
            verified_existing_project_uid = cand_prj
            target_name = intended_project_title or cand_prj
        else:
            raise LookupError(
                f"Existing project {cand_prj!r} not found in v2_projects (no project was created)."
            )
        prep_ref = {
            "preparation_ref_id": f"prep_ext_{subject_uid}_{cleaned_idemp[:16]}",
            "mode": "extend_existing_project",
            "target_project_uid": verified_existing_project_uid,
            "target_project_name": target_name,
            "source_investigation_uid": resolved_inv_uid,
            "source_idea_uid": resolved_idea_uid,
            "status": "proposal_preparation_link_only",
            "work_started": False,
            "project_provisioned": False,
            "repo_created": False,
            "job_dispatched": False,
        }
    elif choice == "create":
        title_hint = (
            require_non_empty_text(intended_project_title, field_name="intended_project_title", max_len=200)
            if intended_project_title is not None and str(intended_project_title).strip()
            else (subject.get("working_title") or subject.get("title") or subject.get("question", "")[:120])
        )
        prep_ref = {
            "preparation_ref_id": f"prep_new_{subject_uid}_{cleaned_idemp[:16]}",
            "mode": "create_new_project",
            "intended_project_title": title_hint,
            "target_project_uid": None,
            "source_investigation_uid": resolved_inv_uid,
            "source_idea_uid": resolved_idea_uid,
            "status": "proposal_preparation_link_only",
            "work_started": False,
            "project_provisioned": False,
            "repo_created": False,
            "job_dispatched": False,
        }
    elif choice == "investigate_further":
        if next_investigation_focus is not None and str(next_investigation_focus).strip():
            cleaned_focus = require_non_empty_text(
                next_investigation_focus,
                field_name="next_investigation_focus",
                max_len=1000,
            )

    dkey = decision_key_for_subject(subject_type, subject_uid)
    source_refs = [
        f"contribution:{ev['contribution_uid']}:v{ev['revision_number']}"
        + (f":{ev['source_ref']}" if ev.get("source_ref") else "")
        for ev in reviewed_evidence
    ]

    proposal_value: dict[str, Any] = {
        "choice": choice,
        "proposal_status": "proposal",
        "owner_disposition": "pending_private_owner_approval",
        "rationale": cleaned_rationale,
        "reviewed_evidence": reviewed_evidence,
        "subject_type": subject_type,
        "subject_uid": subject_uid,
        "idea_uid": resolved_idea_uid,
        "investigation_uid": resolved_inv_uid,
        "existing_project_uid": verified_existing_project_uid,
        "project_preparation_ref": prep_ref,
        "next_investigation_focus": cleaned_focus,
        "revisit_at_utc": norm_revisit_utc,
        "defer_tags": norm_defer_tags,
        "access_classification": effective_class,
        "tenant_scope": subject["tenant_scope"],
        "proposed_by": ctx.actor_id,
    }

    with atomic_write_savepoint(conn, "sp_propose_decision"):
        dec = get_decision(conn, dkey)
        if dec is None:
            dec = create_decision_register(
                conn,
                decision_key=dkey,
                scope=subject_type,
                subject=subject.get("question") or subject.get("title") or subject_uid,
                tenant_scope=subject["tenant_scope"],
                project_uid=linked_project_uid_col,
                actor_id=ctx.actor_id,
                actor_role=ctx.actor_role,
                created_at_utc=ts_utc,
            )

        full_idemp_key = f"rialu002:{dkey}:{cleaned_idemp}"
        existing_idemp_row = conn.execute(
            "SELECT supersedes_revision_uid FROM v2_decision_revisions WHERE idempotency_key = ?",
            (full_idemp_key,),
        ).fetchone()
        if existing_idemp_row is not None:
            prior_rev_uid = existing_idemp_row["supersedes_revision_uid"]
        else:
            prior_revs = list_decision_revisions(conn, dkey)
            prior_rev_uid = prior_revs[-1]["revision_uid"] if prior_revs else None

        rev = append_decision_revision(
            conn,
            decision_key=dkey,
            value=proposal_value,
            value_type="object",
            state="proposal",
            idempotency_key=full_idemp_key,
            source_refs=source_refs,
            effective_from_utc=None,  # Proposal is NOT approved; effective date stays NULL!
            recorded_at_utc=ts_utc,
            supersedes_revision_uid=prior_rev_uid,
            reason=cleaned_rationale,
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            authority=DEFAULT_INERT_AUTHORITY,
            enqueue_outbox=False,
        )

        # Synchronise non-privileged subject workflow state cleanly on fresh (non-deduplicated) proposals
        if not rev.get("deduplicated"):
            if subject_type == "investigation":
                cur_inv = get_investigation(conn, ctx, subject_uid)
                if choice == "defer" and cur_inv["state"] != "deferred":
                    transition_investigation_state(
                        conn,
                        ctx,
                        investigation_uid=subject_uid,
                        target_state="deferred",
                        expected_version=cur_inv["version"],
                        reason=f"Deferred via proposal {rev['revision_uid']}: {cleaned_rationale[:200]}",
                        updated_at_utc=ts_utc,
                    )
                elif choice == "abandon" and cur_inv["state"] != "closed":
                    transition_investigation_state(
                        conn,
                        ctx,
                        investigation_uid=subject_uid,
                        target_state="closed",
                        expected_version=cur_inv["version"],
                        reason=f"Abandonment proposal {rev['revision_uid']}: {cleaned_rationale[:200]}",
                        updated_at_utc=ts_utc,
                    )
                elif choice == "investigate_further" and cur_inv["state"] in {"open", "deferred", "reopened"}:
                    transition_investigation_state(
                        conn,
                        ctx,
                        investigation_uid=subject_uid,
                        target_state="active",
                        expected_version=cur_inv["version"],
                        reason=f"Continuing investigation via proposal {rev['revision_uid']}",
                        updated_at_utc=ts_utc,
                    )
            else:
                cur_idea = get_idea(conn, ctx, subject_uid)
                if choice == "defer" and cur_idea["state"] != "deferred":
                    transition_idea_state(
                        conn,
                        ctx,
                        idea_uid=subject_uid,
                        target_state="deferred",
                        expected_version=cur_idea["version"],
                        reason=f"Deferred via proposal {rev['revision_uid']}: {cleaned_rationale[:200]}",
                        updated_at_utc=ts_utc,
                    )
                elif choice == "abandon" and cur_idea["state"] != "closed":
                    transition_idea_state(
                        conn,
                        ctx,
                        idea_uid=subject_uid,
                        target_state="closed",
                        expected_version=cur_idea["version"],
                        reason=f"Abandonment proposal {rev['revision_uid']}: {cleaned_rationale[:200]}",
                        updated_at_utc=ts_utc,
                    )

    formatted = _format_proposal_revision(rev, ctx)
    assert formatted is not None
    return formatted


def list_decision_proposals(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    investigation_uid: Optional[str] = None,
    idea_uid: Optional[str] = None,
) -> list[dict[str, Any]]:
    """List immutable decision proposal history for a subject (strictly scoped to ctx)."""
    subject_type, subject_uid, _ = _resolve_subject(
        conn,
        ctx,
        investigation_uid=investigation_uid,
        idea_uid=idea_uid,
    )
    dkey = decision_key_for_subject(subject_type, subject_uid)
    revs = list_decision_revisions(conn, dkey)
    out: list[dict[str, Any]] = []
    for rev in revs:
        formatted = _format_proposal_revision(rev, ctx)
        if formatted is not None:
            out.append(formatted)
    return out


def reopen_after_decision(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    reason: str,
    investigation_uid: Optional[str] = None,
    idea_uid: Optional[str] = None,
    reopened_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Reopen a deferred or abandoned investigation/idea without rewriting prior decision history."""
    cleaned_reason = require_non_empty_text(reason, field_name="reason", max_len=1000)
    ts_utc = _parse_optional_utc(reopened_at_utc, field_name="reopened_at_utc") or utc_now()
    subject_type, subject_uid, subject = _resolve_subject(
        conn,
        ctx,
        investigation_uid=investigation_uid,
        idea_uid=idea_uid,
    )
    if subject_type == "investigation":
        updated = transition_investigation_state(
            conn,
            ctx,
            investigation_uid=subject_uid,
            target_state="reopened",
            expected_version=subject["version"],
            reason=cleaned_reason,
            updated_at_utc=ts_utc,
        )
    else:
        updated = transition_idea_state(
            conn,
            ctx,
            idea_uid=subject_uid,
            target_state="reopened",
            expected_version=subject["version"],
            reason=cleaned_reason,
            updated_at_utc=ts_utc,
        )

    prior_proposals = list_decision_proposals(
        conn,
        ctx,
        investigation_uid=investigation_uid,
        idea_uid=idea_uid,
    )
    return {
        "subject_type": subject_type,
        "subject": updated,
        "prior_proposal_count_preserved": len(prior_proposals),
        "prior_proposals": prior_proposals,
    }


def list_deferred_items(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    due_by_utc: Optional[str] = None,
    due_after_utc: Optional[str] = None,
    tag: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Retrieve currently deferred ideas/investigations filtered by revisit date and/or tag.

    Strictly scoped to AccessContext: restricted deferred items are completely excluded.
    """
    due_by_dt = parse_utc(due_by_utc) if due_by_utc is not None else None
    due_after_dt = parse_utc(due_after_utc) if due_after_utc is not None else None
    norm_tag = tag.strip().lower() if tag is not None and tag.strip() else None

    dec_rows = conn.execute(
        """
        SELECT decision_key, scope, subject, tenant_scope
        FROM v2_decisions
        WHERE decision_key LIKE 'research.proposal.%'
        ORDER BY decision_key ASC
        """
    ).fetchall()

    results: list[dict[str, Any]] = []
    for drow in dec_rows:
        if drow["tenant_scope"] != ctx.tenant_scope:
            continue
        revs = list_decision_revisions(conn, str(drow["decision_key"]))
        if not revs:
            continue
        latest = _format_proposal_revision(revs[-1], ctx)
        if latest is None:
            continue
        if latest["choice"] != "defer":
            continue

        # Verify subject is still in deferred state (not already reopened/active/closed)
        subj_type = latest["subject_type"]
        subj_uid = latest["subject_uid"]
        try:
            if subj_type == "investigation":
                subj = get_investigation(conn, ctx, subj_uid)
            else:
                subj = get_idea(conn, ctx, subj_uid)
        except (LookupError, ScopeAccessDeniedError):
            continue
        if subj["state"] != "deferred":
            continue

        all_tags = sorted(set(latest["defer_tags"]) | set(subj.get("tags") or []))
        if norm_tag is not None and norm_tag not in all_tags:
            continue

        rev_at_str = latest.get("revisit_at_utc")
        if due_by_dt is not None or due_after_dt is not None:
            if rev_at_str is None:
                continue
            rev_dt = parse_utc(rev_at_str)
            assert rev_dt is not None
            if due_by_dt is not None and rev_dt > due_by_dt:
                continue
            if due_after_dt is not None and rev_dt < due_after_dt:
                continue

        results.append({
            "subject_type": subj_type,
            "subject_uid": subj_uid,
            "title": subj.get("working_title") or subj.get("title") or subj.get("question"),
            "state": subj["state"],
            "revisit_at_utc": rev_at_str,
            "defer_tags": all_tags,
            "rationale": latest["rationale"],
            "latest_proposal_revision_uid": latest["revision_uid"],
            "revision_number": latest["revision_number"],
            "recorded_at_utc": latest["recorded_at_utc"],
            "access_classification": latest["access_classification"],
            "proposal_only": True,
        })

    results.sort(key=lambda r: (r["revisit_at_utc"] or "9999-12-31T23:59:59.999Z", r["subject_uid"]))
    return results
