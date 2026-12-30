"""
v2_ideas/service.py — Scoped persistence service for ideas, investigation
notebooks, evidence provenance, revisions, and competing claims (RIALU-002 G1–G2).

Built strictly over existing v2_records tables (`v2_ideas`, `v2_investigations`,
`v2_contributions`, `v2_events`) with zero schema changes, zero live network
calls, and zero infrastructure provisioning.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from slugs import atomic_write_savepoint
from v2_ideas.access import AccessContext, filter_citations_for_context
from v2_ideas.models import (
    CLASSIFICATION_RANK,
    CONTRIBUTION_STANCES,
    EPISTEMIC_KINDS,
    IDEA_STATE_TRANSITIONS,
    IDEA_STATES,
    INVESTIGATION_STATE_TRANSITIONS,
    INVESTIGATION_STATES,
    MAX_BODY_LEN,
    MAX_SENTENCE_LEN,
    NOTEBOOK_CORE_DOMAINS,
    NOTEBOOK_DOMAIN_SET,
    IdeasStateTransitionError,
    IdeasValidationError,
    ScopeAccessDeniedError,
    derive_display_title,
    most_restrictive_classification,
    normalize_links,
    normalize_tags,
    require_non_empty_text,
    validate_citations,
    validate_classification,
    validate_confidence,
    validate_optional_title,
    validate_priority,
)
from v2_records.ids import normalize_utc, payload_sha256, utc_now
from v2_records.repository import (
    IdempotencyConflictError,
    OptimisticLockError,
    add_contribution,
    create_idea,
    create_investigation,
    record_event,
)

PRODUCER_NAME = "v2_ideas"
METADATA_RECORD_KINDS = frozenset({"idea_metadata", "investigation_metadata"})


# ── Internal Helpers ─────────────────────────────────────────────────────────


def _parse_obs(raw: Optional[str]) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _latest_metadata_for_idea(conn: sqlite3.Connection, idea_uid: str) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT observation_json, recorded_at_utc, contribution_uid
        FROM v2_contributions
        WHERE idea_uid = ? AND investigation_uid IS NULL
        ORDER BY recorded_at_utc DESC, rowid DESC
        """,
        (idea_uid,),
    ).fetchall()
    for row in rows:
        obs = _parse_obs(row["observation_json"])
        if obs.get("record_kind") == "idea_metadata":
            return obs
    return {
        "record_kind": "idea_metadata",
        "explicit_title": True,
        "working_title": None,
        "provenance": {"source": "direct", "source_ref": None, "captured_by": "unknown"},
        "links": [],
        "tags": [],
        "priority": "normal",
        "access_classification": "restricted",
        "tenant_scope": "",
        "owner_id": "unknown",
        "metadata_missing": True,
    }


def _latest_metadata_for_investigation(conn: sqlite3.Connection, investigation_uid: str) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT observation_json, recorded_at_utc, contribution_uid
        FROM v2_contributions
        WHERE investigation_uid = ?
        ORDER BY recorded_at_utc DESC, rowid DESC
        """,
        (investigation_uid,),
    ).fetchall()
    for row in rows:
        obs = _parse_obs(row["observation_json"])
        if obs.get("record_kind") == "investigation_metadata":
            return obs
    return {
        "record_kind": "investigation_metadata",
        "working_title": None,
        "provenance": {"source": "direct", "source_ref": None, "opened_by": "unknown"},
        "links": [],
        "tags": [],
        "priority": "normal",
        "access_classification": "restricted",
        "tenant_scope": "",
        "owner_id": "unknown",
        "metadata_missing": True,
    }


def _hydrate_idea(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    meta = _latest_metadata_for_idea(conn, str(row["idea_uid"]))
    explicit_title = bool(meta.get("explicit_title", True))
    working_title = meta.get("working_title") if explicit_title else None
    return {
        "idea_uid": str(row["idea_uid"]),
        "programme_uid": row["programme_uid"],
        "title": str(row["title"]),
        "working_title": working_title,
        "explicit_title": explicit_title,
        "idea_sentence": row["owner_prose"] or "",
        "owner_prose": row["owner_prose"],
        "state": str(row["state"]),
        "closure_reason": row["closure_reason"],
        "version": int(row["version"]),
        "created_at_utc": str(row["created_at_utc"]),
        "updated_at_utc": str(row["updated_at_utc"]),
        "provenance": dict(meta.get("provenance") or {}),
        "links": list(meta.get("links") or []),
        "tags": list(meta.get("tags") or []),
        "priority": str(meta.get("priority") or "normal"),
        "access_classification": str(meta.get("access_classification") or "restricted"),
        "tenant_scope": str(meta.get("tenant_scope") or ""),
        "owner_id": str(meta.get("owner_id") or "unknown"),
    }


def _hydrate_investigation(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    meta = _latest_metadata_for_investigation(conn, str(row["investigation_uid"]))
    inv_class = str(meta.get("access_classification") or "restricted")
    inv_tenant = str(meta.get("tenant_scope") or "")
    idea_uid = row["idea_uid"]
    if idea_uid is not None:
        parent_row = conn.execute(
            "SELECT * FROM v2_ideas WHERE idea_uid = ?",
            (idea_uid,),
        ).fetchone()
        if parent_row is None:
            inv_tenant = ""
            inv_class = "restricted"
        else:
            parent_idea = _hydrate_idea(conn, parent_row)
            if not parent_idea["tenant_scope"] or parent_idea["tenant_scope"] != inv_tenant:
                inv_tenant = ""
            inv_class = most_restrictive_classification(inv_class, parent_idea["access_classification"])
    return {
        "investigation_uid": str(row["investigation_uid"]),
        "idea_uid": idea_uid,
        "programme_uid": row["programme_uid"],
        "question": str(row["question"]),
        "working_title": meta.get("working_title"),
        "owner_prose": row["owner_prose"],
        "state": str(row["state"]),
        "closure_reason": row["closure_reason"],
        "version": int(row["version"]),
        "created_at_utc": str(row["created_at_utc"]),
        "updated_at_utc": str(row["updated_at_utc"]),
        "provenance": dict(meta.get("provenance") or {}),
        "links": list(meta.get("links") or []),
        "tags": list(meta.get("tags") or []),
        "priority": str(meta.get("priority") or "normal"),
        "access_classification": inv_class,
        "tenant_scope": inv_tenant,
        "owner_id": str(meta.get("owner_id") or "unknown"),
    }


def _hydrate_contribution(row: sqlite3.Row, ctx: AccessContext) -> Optional[dict[str, Any]]:
    obs = _parse_obs(row["observation_json"])
    if obs.get("record_kind") in METADATA_RECORD_KINDS:
        return None
    classification = str(obs.get("access_classification") or "internal")
    tenant_scope = str(obs.get("tenant_scope") or "owner-internal")
    if not ctx.can_access_record(
        tenant_scope=tenant_scope,
        access_classification=classification,
        idea_uid=row["idea_uid"],
        investigation_uid=row["investigation_uid"],
    ):
        return None

    raw_citations = obs.get("citations") or []
    visible_citations = filter_citations_for_context(raw_citations, ctx)
    epistemic_kind = str(obs.get("epistemic_kind") or ("owner_prose" if row["owner_prose"] is not None else "observation"))

    return {
        "contribution_uid": str(row["contribution_uid"]),
        "idea_uid": row["idea_uid"],
        "investigation_uid": row["investigation_uid"],
        "project_uid": row["project_uid"],
        "author_kind": str(row["author_kind"]),
        "author_id": str(row["author_id"]),
        "provider": str(obs.get("provider") or row["provenance_source"]),
        "domain": str(obs.get("domain") or "context"),
        "epistemic_kind": epistemic_kind,
        "stance": str(obs.get("stance") or "neutral"),
        "claim_summary": str(obs.get("claim_summary") or ""),
        "body": obs.get("body"),
        "owner_prose": row["owner_prose"],
        "provenance_source": str(row["provenance_source"]),
        "source_ref": row["source_ref"],
        "confidence": row["confidence"],
        "citations": visible_citations,
        "contradicts_uid": obs.get("contradicts_uid"),
        "supersedes_uid": row["supersedes_uid"],
        "revision_number": int(obs.get("revision_number") or 1),
        "revision_reason": obs.get("revision_reason"),
        "missing_source_detail": obs.get("missing_source_detail"),
        "access_classification": classification,
        "tenant_scope": tenant_scope,
        "recorded_at_utc": str(row["recorded_at_utc"]),
    }


def _check_idempotency(
    conn: sqlite3.Connection,
    *,
    source_event_id: str,
    request_digest: str,
) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM v2_events WHERE producer = ? AND source_event_id = ?",
        (PRODUCER_NAME, source_event_id),
    ).fetchone()
    if row is None:
        return None
    payload = json.loads(row["payload_json"])
    if payload.get("request_digest") != request_digest:
        raise IdempotencyConflictError(
            f"Conflicting retry for idempotency event {source_event_id!r}."
        )
    return payload


def _parse_optional_utc(ts: Optional[str], *, field_name: str) -> Optional[str]:
    if ts is None:
        return None
    try:
        return normalize_utc(ts)
    except ValueError as exc:
        raise IdeasValidationError(f"Malformed {field_name}: {exc}") from exc


# ── Idea Capture & Lifecycle ─────────────────────────────────────────────────


def capture_idea(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    idea_sentence: str,
    title: Optional[str] = None,
    provenance: Optional[dict[str, Any]] = None,
    links: Optional[list[dict[str, Any] | str]] = None,
    tags: Optional[list[str]] = None,
    priority: str = "normal",
    access_classification: str = "internal",
    programme_uid: Optional[str] = None,
    initial_state: str = "captured",
    idempotency_key: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Capture a one-sentence idea without requiring a project, repo, machine, deadline, or model account."""
    cleaned_sentence = require_non_empty_text(
        idea_sentence,
        field_name="idea_sentence",
        max_len=MAX_SENTENCE_LEN,
    )
    working_title = validate_optional_title(title)
    norm_priority = validate_priority(priority)
    norm_class = validate_classification(access_classification)
    norm_tags = normalize_tags(tags)
    norm_links = normalize_links(links)
    if initial_state not in {"captured", "incubating"}:
        raise IdeasValidationError(
            f"Invalid initial_state {initial_state!r}; expected 'captured' or 'incubating'."
        )
    ts_utc = _parse_optional_utc(created_at_utc, field_name="created_at_utc") or utc_now()

    ctx.require_create(
        entity_type="idea",
        tenant_scope=ctx.tenant_scope,
        access_classification=norm_class,
        owner_only=True,
        action_label="capture idea with owner prose",
    )

    prov = dict(provenance or {})
    prov_source = require_non_empty_text(
        prov.get("source") or "owner_capture",
        field_name="provenance.source",
        max_len=120,
    )
    prov_ref = str(prov["source_ref"]).strip() if prov.get("source_ref") is not None else None
    prov_record = {
        "source": prov_source,
        "source_ref": prov_ref or None,
        "captured_by": ctx.actor_id,
        "captured_at_utc": ts_utc,
        "note": str(prov.get("note") or "").strip() or None,
    }

    display_title = working_title if working_title is not None else derive_display_title(cleaned_sentence)
    request_digest = payload_sha256({
        "idea_sentence": cleaned_sentence,
        "working_title": working_title,
        "provenance": {k: v for k, v in prov_record.items() if k != "captured_at_utc"},
        "links": norm_links,
        "tags": norm_tags,
        "priority": norm_priority,
        "access_classification": norm_class,
        "programme_uid": programme_uid,
        "initial_state": initial_state,
        "tenant_scope": ctx.tenant_scope,
    })

    if idempotency_key is not None:
        idemp = require_non_empty_text(idempotency_key, field_name="idempotency_key", max_len=160)
        prior = _check_idempotency(
            conn,
            source_event_id=f"idea.capture:{idemp}",
            request_digest=request_digest,
        )
        if prior is not None:
            existing = get_idea(conn, ctx, str(prior["idea_uid"]))
            existing["deduplicated"] = True
            return existing
    else:
        idemp = None

    with atomic_write_savepoint(conn, "sp_capture_idea"):
        row = create_idea(
            conn,
            title=display_title,
            owner_prose=cleaned_sentence,
            programme_uid=programme_uid,
            state=initial_state,
            created_at_utc=ts_utc,
        )
        idea_uid = str(row["idea_uid"])

        meta_obs = {
            "record_kind": "idea_metadata",
            "explicit_title": working_title is not None,
            "working_title": working_title,
            "provenance": prov_record,
            "links": norm_links,
            "tags": norm_tags,
            "priority": norm_priority,
            "access_classification": norm_class,
            "tenant_scope": ctx.tenant_scope,
            "owner_id": ctx.actor_id,
            "idea_version": 1,
        }
        add_contribution(
            conn,
            author_kind="system",
            author_id=ctx.actor_id,
            provenance_source="v2_ideas.metadata",
            idea_uid=idea_uid,
            owner_prose=None,
            observation=meta_obs,
            source_ref=prov_ref or f"idea:{idea_uid}",
            recorded_at_utc=ts_utc,
        )

        record_event(
            conn,
            source_event_id=f"idea.capture:{idemp}" if idemp else f"idea.capture:{idea_uid}:v1",
            producer=PRODUCER_NAME,
            entity_type="idea",
            entity_uid=idea_uid,
            entity_revision=1,
            event_type="idea.captured",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "idea_uid": idea_uid,
                "request_digest": request_digest,
                "state": initial_state,
                "priority": norm_priority,
                "tags": norm_tags,
                "access_classification": norm_class,
                "tenant_scope": ctx.tenant_scope,
                "owner_prose_sha256": payload_sha256(cleaned_sentence),
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    hydrated = get_idea(conn, ctx, idea_uid)
    hydrated["deduplicated"] = False
    return hydrated


def get_idea(conn: sqlite3.Connection, ctx: AccessContext, idea_uid: str) -> dict[str, Any]:
    """Retrieve a single idea, enforcing synthetic scope & classification fail-closed."""
    row = conn.execute("SELECT * FROM v2_ideas WHERE idea_uid = ?", (idea_uid,)).fetchone()
    if row is None:
        raise LookupError(f"Idea {idea_uid!r} not found.")
    hydrated = _hydrate_idea(conn, row)
    ctx.require_read(
        tenant_scope=hydrated["tenant_scope"],
        access_classification=hydrated["access_classification"],
        idea_uid=hydrated["idea_uid"],
        resource_label=f"idea {idea_uid}",
    )
    return hydrated


def list_ideas(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    state: Optional[str] = None,
    tag: Optional[str] = None,
    priority: Optional[str] = None,
) -> list[dict[str, Any]]:
    """List ideas strictly permitted by AccessContext (zero restricted leakage)."""
    if state is not None and state not in IDEA_STATES:
        raise IdeasValidationError(f"Unknown idea state filter: {state!r}")
    norm_prio = validate_priority(priority) if priority is not None else None
    norm_tag = tag.strip().lower() if tag is not None else None

    rows = conn.execute(
        "SELECT * FROM v2_ideas ORDER BY created_at_utc ASC, idea_uid ASC"
    ).fetchall()
    results: list[dict[str, Any]] = []
    for row in rows:
        item = _hydrate_idea(conn, row)
        if not ctx.can_access_record(
            tenant_scope=item["tenant_scope"],
            access_classification=item["access_classification"],
            idea_uid=item["idea_uid"],
        ):
            continue
        if state is not None and item["state"] != state:
            continue
        if norm_prio is not None and item["priority"] != norm_prio:
            continue
        if norm_tag is not None and norm_tag not in item["tags"]:
            continue
        results.append(item)
    return results


def update_idea_metadata(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    idea_uid: str,
    expected_version: int,
    title: Optional[str] = ...,  # type: ignore[assignment]
    tags: Optional[list[str]] = None,
    priority: Optional[str] = None,
    links: Optional[list[dict[str, Any] | str]] = None,
    access_classification: Optional[str] = None,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Update idea metadata with optimistic CAS while preserving owner_prose untouched."""
    existing = get_idea(conn, ctx, idea_uid)
    new_class = (
        validate_classification(access_classification)
        if access_classification is not None
        else existing["access_classification"]
    )
    ctx.require_write(
        tenant_scope=existing["tenant_scope"],
        access_classification=new_class,
        owner_only=True,
        idea_uid=idea_uid,
        action_label="update idea metadata",
    )
    if existing["version"] != expected_version:
        raise OptimisticLockError(
            f"Stale version for idea {idea_uid!r}: expected={expected_version}, actual={existing['version']}"
        )

    ts_utc = _parse_optional_utc(updated_at_utc, field_name="updated_at_utc") or utc_now()
    if title is ...:
        working_title = existing["working_title"]
        explicit_title = existing["explicit_title"]
        display_title = existing["title"]
    else:
        working_title = validate_optional_title(title)
        explicit_title = working_title is not None
        display_title = working_title if working_title is not None else derive_display_title(existing["idea_sentence"])

    new_tags = normalize_tags(tags) if tags is not None else existing["tags"]
    new_priority = validate_priority(priority) if priority is not None else existing["priority"]
    new_links = normalize_links(links) if links is not None else existing["links"]
    new_version = expected_version + 1

    with atomic_write_savepoint(conn, "sp_update_idea_meta"):
        cur = conn.execute(
            """
            UPDATE v2_ideas
            SET title = ?, version = version + 1, updated_at_utc = ?
            WHERE idea_uid = ? AND version = ?
            """,
            (display_title, ts_utc, idea_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent modification on idea {idea_uid!r}")

        meta_obs = {
            "record_kind": "idea_metadata",
            "explicit_title": explicit_title,
            "working_title": working_title,
            "provenance": existing["provenance"],
            "links": new_links,
            "tags": new_tags,
            "priority": new_priority,
            "access_classification": new_class,
            "tenant_scope": existing["tenant_scope"],
            "owner_id": existing["owner_id"],
            "idea_version": new_version,
        }
        add_contribution(
            conn,
            author_kind="system",
            author_id=ctx.actor_id,
            provenance_source="v2_ideas.metadata",
            idea_uid=idea_uid,
            owner_prose=None,
            observation=meta_obs,
            source_ref=f"idea:{idea_uid}:v{new_version}",
            recorded_at_utc=ts_utc,
        )
        record_event(
            conn,
            source_event_id=f"idea.meta:{idea_uid}:v{new_version}",
            producer=PRODUCER_NAME,
            entity_type="idea",
            entity_uid=idea_uid,
            entity_revision=new_version,
            event_type="idea.metadata_updated",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "idea_uid": idea_uid,
                "version": new_version,
                "tags": new_tags,
                "priority": new_priority,
                "access_classification": new_class,
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    return get_idea(conn, ctx, idea_uid)


def revise_idea_owner_prose(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    idea_uid: str,
    expected_version: int,
    new_owner_prose: str,
    revision_reason: str,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Allow ONLY the owner to revise idea owner_prose while preserving the prior prose immutably."""
    existing = get_idea(conn, ctx, idea_uid)
    ctx.require_write(
        tenant_scope=existing["tenant_scope"],
        access_classification=existing["access_classification"],
        owner_only=True,
        idea_uid=idea_uid,
        action_label="revise idea owner_prose",
    )
    if existing["version"] != expected_version:
        raise OptimisticLockError(
            f"Stale version for idea {idea_uid!r}: expected={expected_version}, actual={existing['version']}"
        )
    cleaned_prose = require_non_empty_text(new_owner_prose, field_name="new_owner_prose", max_len=MAX_SENTENCE_LEN)
    cleaned_reason = require_non_empty_text(revision_reason, field_name="revision_reason", max_len=500)
    ts_utc = _parse_optional_utc(updated_at_utc, field_name="updated_at_utc") or utc_now()
    new_version = expected_version + 1
    prior_prose = existing["owner_prose"]

    with atomic_write_savepoint(conn, "sp_revise_idea_prose"):
        display_title = (
            existing["working_title"]
            if existing["explicit_title"] and existing["working_title"]
            else derive_display_title(cleaned_prose)
        )
        cur = conn.execute(
            """
            UPDATE v2_ideas
            SET title = ?, owner_prose = ?, version = version + 1, updated_at_utc = ?
            WHERE idea_uid = ? AND version = ?
            """,
            (display_title, cleaned_prose, ts_utc, idea_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent modification on idea {idea_uid!r}")

        # Preserve prior owner prose immutably in v2_contributions + v2_events
        add_contribution(
            conn,
            author_kind="owner",
            author_id=ctx.actor_id,
            provenance_source="owner_prose_revision",
            idea_uid=idea_uid,
            owner_prose=prior_prose,
            observation={
                "record_kind": "contribution",
                "domain": "question",
                "epistemic_kind": "owner_prose",
                "stance": "supersedes",
                "claim_summary": f"Preserved prior owner prose before v{new_version}",
                "body": None,
                "citations": [],
                "revision_number": expected_version,
                "revision_reason": cleaned_reason,
                "access_classification": existing["access_classification"],
                "tenant_scope": existing["tenant_scope"],
                "provider": "owner-manual",
            },
            source_ref=f"idea:{idea_uid}:owner-prose:v{expected_version}",
            recorded_at_utc=ts_utc,
        )
        record_event(
            conn,
            source_event_id=f"idea.prose_revised:{idea_uid}:v{new_version}",
            producer=PRODUCER_NAME,
            entity_type="idea",
            entity_uid=idea_uid,
            entity_revision=new_version,
            event_type="idea.owner_prose_revised",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "idea_uid": idea_uid,
                "version": new_version,
                "prior_owner_prose_sha256": payload_sha256(prior_prose or ""),
                "new_owner_prose_sha256": payload_sha256(cleaned_prose),
                "revision_reason": cleaned_reason,
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    return get_idea(conn, ctx, idea_uid)


def transition_idea_state(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    idea_uid: str,
    target_state: str,
    expected_version: int,
    reason: Optional[str] = None,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Transition idea lifecycle state (incubate, investigate, defer, reasoned close, reopen)."""
    if target_state not in IDEA_STATES:
        raise IdeasValidationError(f"Unknown target idea state: {target_state!r}")
    existing = get_idea(conn, ctx, idea_uid)
    ctx.require_write(
        tenant_scope=existing["tenant_scope"],
        access_classification=existing["access_classification"],
        owner_only=True,
        idea_uid=idea_uid,
        action_label=f"transition idea to {target_state}",
    )
    if existing["version"] != expected_version:
        raise OptimisticLockError(
            f"Stale version for idea {idea_uid!r}: expected={expected_version}, actual={existing['version']}"
        )

    current_state = existing["state"]
    if target_state == current_state:
        return existing

    allowed = IDEA_STATE_TRANSITIONS.get(current_state, frozenset())
    if target_state not in allowed:
        raise IdeasStateTransitionError(
            f"Disallowed idea state transition: {current_state!r} -> {target_state!r}"
        )

    cleaned_reason: Optional[str] = None
    if target_state in {"closed", "reopened"}:
        cleaned_reason = require_non_empty_text(
            reason,
            field_name="reason",
            max_len=1000,
        )
    elif reason is not None and str(reason).strip():
        cleaned_reason = require_non_empty_text(reason, field_name="reason", max_len=1000)

    ts_utc = _parse_optional_utc(updated_at_utc, field_name="updated_at_utc") or utc_now()
    new_version = expected_version + 1
    closure_reason_col = cleaned_reason if target_state == "closed" else existing["closure_reason"]

    with atomic_write_savepoint(conn, "sp_idea_state"):
        cur = conn.execute(
            """
            UPDATE v2_ideas
            SET state = ?, closure_reason = ?, version = version + 1, updated_at_utc = ?
            WHERE idea_uid = ? AND version = ?
            """,
            (target_state, closure_reason_col, ts_utc, idea_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent modification on idea {idea_uid!r}")

        record_event(
            conn,
            source_event_id=f"idea.state:{idea_uid}:v{new_version}:{target_state}",
            producer=PRODUCER_NAME,
            entity_type="idea",
            entity_uid=idea_uid,
            entity_revision=new_version,
            event_type=f"idea.state.{target_state}",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "idea_uid": idea_uid,
                "from_state": current_state,
                "to_state": target_state,
                "reason": cleaned_reason,
                "prior_closure_reason": existing["closure_reason"],
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    return get_idea(conn, ctx, idea_uid)


# ── Investigation Notebooks ──────────────────────────────────────────────────


def open_investigation(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    question: str,
    idea_uid: Optional[str] = None,
    working_title: Optional[str] = None,
    owner_prose: Optional[str] = None,
    programme_uid: Optional[str] = None,
    provenance: Optional[dict[str, Any]] = None,
    links: Optional[list[dict[str, Any] | str]] = None,
    tags: Optional[list[str]] = None,
    priority: str = "normal",
    access_classification: str = "internal",
    initial_domains: Optional[dict[str, str]] = None,
    idempotency_key: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Open an investigation notebook directly or linked to an idea — no project/repo/machine required."""
    cleaned_question = require_non_empty_text(question, field_name="question", max_len=MAX_SENTENCE_LEN)
    norm_title = validate_optional_title(working_title)
    norm_priority = validate_priority(priority)
    norm_class = validate_classification(access_classification)
    norm_tags = normalize_tags(tags)
    norm_links = normalize_links(links)
    ts_utc = _parse_optional_utc(created_at_utc, field_name="created_at_utc") or utc_now()

    cleaned_owner_prose: Optional[str] = None
    if owner_prose is not None and str(owner_prose).strip():
        cleaned_owner_prose = require_non_empty_text(owner_prose, field_name="owner_prose", max_len=MAX_BODY_LEN)

    ctx.require_create(
        entity_type="investigation",
        tenant_scope=ctx.tenant_scope,
        access_classification=norm_class,
        owner_only=True,
        idea_uid=idea_uid,
        action_label="open investigation",
    )

    linked_idea: Optional[dict[str, Any]] = None
    if idea_uid is not None:
        linked_idea = get_idea(conn, ctx, idea_uid)
        if CLASSIFICATION_RANK[norm_class] < CLASSIFICATION_RANK[linked_idea["access_classification"]]:
            raise ScopeAccessDeniedError(
                f"Cannot open investigation with lower classification {norm_class!r} than parent idea "
                f"classification {linked_idea['access_classification']!r}."
            )
        # Inherit tags if caller provided none
        if not norm_tags and linked_idea["tags"]:
            norm_tags = list(linked_idea["tags"])
        if programme_uid is None:
            programme_uid = linked_idea["programme_uid"]

    if initial_domains is not None:
        if not isinstance(initial_domains, dict):
            raise IdeasValidationError("initial_domains must be a dict mapping domain name -> owner note.")
        for d_key, d_val in initial_domains.items():
            if d_key not in NOTEBOOK_DOMAIN_SET:
                raise IdeasValidationError(
                    f"Unknown notebook domain {d_key!r}; expected one of {list(NOTEBOOK_DOMAIN_SET)}."
                )
            require_non_empty_text(d_val, field_name=f"initial_domains[{d_key!r}]", max_len=MAX_BODY_LEN)

    prov = dict(provenance or {})
    prov_record = {
        "source": require_non_empty_text(prov.get("source") or "owner_investigation", field_name="provenance.source", max_len=120),
        "source_ref": str(prov["source_ref"]).strip() if prov.get("source_ref") is not None else None,
        "opened_by": ctx.actor_id,
        "opened_at_utc": ts_utc,
    }

    request_digest = payload_sha256({
        "question": cleaned_question,
        "idea_uid": idea_uid,
        "working_title": norm_title,
        "owner_prose": cleaned_owner_prose,
        "programme_uid": programme_uid,
        "links": norm_links,
        "tags": norm_tags,
        "priority": norm_priority,
        "access_classification": norm_class,
        "initial_domains": initial_domains or {},
        "tenant_scope": ctx.tenant_scope,
    })

    if idempotency_key is not None:
        idemp = require_non_empty_text(idempotency_key, field_name="idempotency_key", max_len=160)
        prior = _check_idempotency(
            conn,
            source_event_id=f"inv.open:{idemp}",
            request_digest=request_digest,
        )
        if prior is not None:
            existing = get_investigation(conn, ctx, str(prior["investigation_uid"]))
            existing["deduplicated"] = True
            return existing
    else:
        idemp = None

    with atomic_write_savepoint(conn, "sp_open_investigation"):
        row = create_investigation(
            conn,
            question=cleaned_question,
            idea_uid=idea_uid,
            programme_uid=programme_uid,
            owner_prose=cleaned_owner_prose,
            state="open",
            created_at_utc=ts_utc,
        )
        inv_uid = str(row["investigation_uid"])

        meta_obs = {
            "record_kind": "investigation_metadata",
            "working_title": norm_title,
            "provenance": prov_record,
            "links": norm_links,
            "tags": norm_tags,
            "priority": norm_priority,
            "access_classification": norm_class,
            "tenant_scope": ctx.tenant_scope,
            "owner_id": ctx.actor_id,
            "investigation_version": 1,
        }
        add_contribution(
            conn,
            author_kind="system",
            author_id=ctx.actor_id,
            provenance_source="v2_ideas.metadata",
            idea_uid=idea_uid,
            investigation_uid=inv_uid,
            owner_prose=None,
            observation=meta_obs,
            source_ref=f"investigation:{inv_uid}",
            recorded_at_utc=ts_utc,
        )

        # Record initial question domain entry and any owner-authored initial notebook domains
        if initial_domains:
            for domain_name, prose_val in initial_domains.items():
                add_contribution(
                    conn,
                    author_kind="owner",
                    author_id=ctx.actor_id,
                    provenance_source="owner_notebook_init",
                    idea_uid=idea_uid,
                    investigation_uid=inv_uid,
                    owner_prose=prose_val.strip(),
                    observation={
                        "record_kind": "notebook_entry",
                        "domain": domain_name,
                        "epistemic_kind": "owner_prose",
                        "stance": "neutral",
                        "claim_summary": f"Owner initial {domain_name.replace('_', ' ')} note",
                        "body": None,
                        "citations": [],
                        "revision_number": 1,
                        "access_classification": norm_class,
                        "tenant_scope": ctx.tenant_scope,
                        "provider": "owner-manual",
                    },
                    source_ref=f"investigation:{inv_uid}:{domain_name}",
                    recorded_at_utc=ts_utc,
                )

        # Advance linked idea to investigating if currently captured/incubating/deferred/reopened
        if linked_idea is not None and linked_idea["state"] in {"captured", "incubating", "deferred", "reopened"}:
            transition_idea_state(
                conn,
                ctx,
                idea_uid=linked_idea["idea_uid"],
                target_state="investigating",
                expected_version=linked_idea["version"],
                reason=f"Opened investigation {inv_uid}",
                updated_at_utc=ts_utc,
            )

        record_event(
            conn,
            source_event_id=f"inv.open:{idemp}" if idemp else f"inv.open:{inv_uid}:v1",
            producer=PRODUCER_NAME,
            entity_type="investigation",
            entity_uid=inv_uid,
            entity_revision=1,
            event_type="investigation.opened",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "investigation_uid": inv_uid,
                "idea_uid": idea_uid,
                "request_digest": request_digest,
                "tags": norm_tags,
                "priority": norm_priority,
                "access_classification": norm_class,
                "tenant_scope": ctx.tenant_scope,
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    hydrated = get_investigation(conn, ctx, inv_uid)
    hydrated["deduplicated"] = False
    return hydrated


def get_investigation(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    investigation_uid: str,
) -> dict[str, Any]:
    """Retrieve an investigation header, enforcing AccessContext fail-closed."""
    row = conn.execute(
        "SELECT * FROM v2_investigations WHERE investigation_uid = ?",
        (investigation_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Investigation {investigation_uid!r} not found.")
    hydrated = _hydrate_investigation(conn, row)
    ctx.require_read(
        tenant_scope=hydrated["tenant_scope"],
        access_classification=hydrated["access_classification"],
        idea_uid=hydrated["idea_uid"],
        investigation_uid=hydrated["investigation_uid"],
        resource_label=f"investigation {investigation_uid}",
    )
    return hydrated


def list_investigations(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    idea_uid: Optional[str] = None,
    state: Optional[str] = None,
    tag: Optional[str] = None,
) -> list[dict[str, Any]]:
    """List investigations permitted by AccessContext."""
    if state is not None and state not in INVESTIGATION_STATES:
        raise IdeasValidationError(f"Unknown investigation state filter: {state!r}")
    norm_tag = tag.strip().lower() if tag is not None else None

    rows = conn.execute(
        "SELECT * FROM v2_investigations ORDER BY created_at_utc ASC, investigation_uid ASC"
    ).fetchall()
    results: list[dict[str, Any]] = []
    for row in rows:
        item = _hydrate_investigation(conn, row)
        if not ctx.can_access_record(
            tenant_scope=item["tenant_scope"],
            access_classification=item["access_classification"],
            idea_uid=item["idea_uid"],
            investigation_uid=item["investigation_uid"],
        ):
            continue
        if idea_uid is not None and item["idea_uid"] != idea_uid:
            continue
        if state is not None and item["state"] != state:
            continue
        if norm_tag is not None and norm_tag not in item["tags"]:
            continue
        results.append(item)
    return results


def transition_investigation_state(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    investigation_uid: str,
    target_state: str,
    expected_version: int,
    reason: Optional[str] = None,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Transition investigation state (active, deferred, closed, reopened) with CAS & history."""
    if target_state not in INVESTIGATION_STATES:
        raise IdeasValidationError(f"Unknown target investigation state: {target_state!r}")
    existing = get_investigation(conn, ctx, investigation_uid)
    ctx.require_write(
        tenant_scope=existing["tenant_scope"],
        access_classification=existing["access_classification"],
        owner_only=True,
        idea_uid=existing["idea_uid"],
        investigation_uid=investigation_uid,
        action_label=f"transition investigation to {target_state}",
    )
    if existing["version"] != expected_version:
        raise OptimisticLockError(
            f"Stale version for investigation {investigation_uid!r}: "
            f"expected={expected_version}, actual={existing['version']}"
        )

    current_state = existing["state"]
    if target_state == current_state:
        return existing

    allowed = INVESTIGATION_STATE_TRANSITIONS.get(current_state, frozenset())
    if target_state not in allowed:
        raise IdeasStateTransitionError(
            f"Disallowed investigation state transition: {current_state!r} -> {target_state!r}"
        )

    cleaned_reason: Optional[str] = None
    if target_state in {"closed", "reopened"}:
        cleaned_reason = require_non_empty_text(reason, field_name="reason", max_len=1000)
    elif reason is not None and str(reason).strip():
        cleaned_reason = require_non_empty_text(reason, field_name="reason", max_len=1000)

    ts_utc = _parse_optional_utc(updated_at_utc, field_name="updated_at_utc") or utc_now()
    new_version = expected_version + 1
    closure_reason_col = cleaned_reason if target_state == "closed" else existing["closure_reason"]

    with atomic_write_savepoint(conn, "sp_inv_state"):
        cur = conn.execute(
            """
            UPDATE v2_investigations
            SET state = ?, closure_reason = ?, version = version + 1, updated_at_utc = ?
            WHERE investigation_uid = ? AND version = ?
            """,
            (target_state, closure_reason_col, ts_utc, investigation_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent modification on investigation {investigation_uid!r}")

        record_event(
            conn,
            source_event_id=f"inv.state:{investigation_uid}:v{new_version}:{target_state}",
            producer=PRODUCER_NAME,
            entity_type="investigation",
            entity_uid=investigation_uid,
            entity_revision=new_version,
            event_type=f"investigation.state.{target_state}",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "investigation_uid": investigation_uid,
                "from_state": current_state,
                "to_state": target_state,
                "reason": cleaned_reason,
                "prior_closure_reason": existing["closure_reason"],
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    return get_investigation(conn, ctx, investigation_uid)


# ── Contributions, Evidence Provenance & Contradictions ──────────────────────


def add_notebook_contribution(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    investigation_uid: Optional[str] = None,
    idea_uid: Optional[str] = None,
    domain: str,
    epistemic_kind: str,
    claim_summary: str,
    body: Optional[str] = None,
    owner_prose: Optional[str] = None,
    provenance_source: str = "research_contribution",
    provider: Optional[str] = None,
    citations: Optional[list[dict[str, Any]]] = None,
    stance: str = "neutral",
    contradicts_uid: Optional[str] = None,
    supersedes_uid: Optional[str] = None,
    revision_reason: Optional[str] = None,
    missing_source_detail: Optional[str] = None,
    confidence: Optional[float] = None,
    access_classification: str = "internal",
    idempotency_key: Optional[str] = None,
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Append an immutable notebook entry or research contribution with citations & provenance.

    - Strictly separates owner_prose from observations, hypotheses, judgements, and missing_evidence.
    - Non-owner actors can NEVER write owner_prose or restricted notes.
    - Revisions (supersedes_uid) NEVER overwrite or delete the prior contribution.
    - Disagreements (contradicts_uid) preserve both competing claims with citations.
    """
    if not investigation_uid and not idea_uid:
        raise IdeasValidationError("Either investigation_uid or idea_uid must be provided.")
    if domain not in NOTEBOOK_DOMAIN_SET:
        raise IdeasValidationError(
            f"Invalid notebook domain {domain!r}; expected one of {list(NOTEBOOK_DOMAIN_SET)}."
        )
    if epistemic_kind not in EPISTEMIC_KINDS:
        raise IdeasValidationError(
            f"Invalid epistemic_kind {epistemic_kind!r}; expected one of {sorted(EPISTEMIC_KINDS)}."
        )
    if stance not in CONTRIBUTION_STANCES:
        raise IdeasValidationError(
            f"Invalid stance {stance!r}; expected one of {sorted(CONTRIBUTION_STANCES)}."
        )

    cleaned_summary = require_non_empty_text(claim_summary, field_name="claim_summary", max_len=600)
    cleaned_body = (
        require_non_empty_text(body, field_name="body", max_len=MAX_BODY_LEN)
        if body is not None and str(body).strip()
        else None
    )
    cleaned_owner_prose = (
        require_non_empty_text(owner_prose, field_name="owner_prose", max_len=MAX_BODY_LEN)
        if owner_prose is not None and str(owner_prose).strip()
        else None
    )
    cleaned_source = require_non_empty_text(provenance_source, field_name="provenance_source", max_len=160)
    cleaned_provider = require_non_empty_text(
        provider or (f"owner:{ctx.actor_id}" if ctx.is_owner else f"assistant:{ctx.actor_id}"),
        field_name="provider",
        max_len=160,
    )
    norm_class = validate_classification(access_classification)
    norm_conf = validate_confidence(confidence)
    validated_citations = validate_citations(citations)
    ts_utc = _parse_optional_utc(recorded_at_utc, field_name="recorded_at_utc") or utc_now()

    # Enforce strict owner_prose separation BEFORE any DB write
    if epistemic_kind == "owner_prose" or cleaned_owner_prose is not None:
        if not ctx.is_owner:
            raise ScopeAccessDeniedError(
                f"Non-owner actor {ctx.actor_id!r} ({ctx.actor_role}) cannot author owner_prose."
            )
        if epistemic_kind == "owner_prose" and cleaned_owner_prose is None:
            cleaned_owner_prose = cleaned_body or cleaned_summary
            cleaned_body = None

    # Enforce citation clearance fail-closed (caller cannot write citations above their own clearance)
    for cit in validated_citations:
        if not ctx.can_view_classification(cit["access_classification"]):
            raise ScopeAccessDeniedError(
                f"Citation classification {cit['access_classification']!r} exceeds caller scope."
            )

    # Resolve target subject and enforce read + write scope (reject ANY parent-child ID mismatch)
    target_tenant = ctx.tenant_scope
    resolved_idea_uid = idea_uid
    if investigation_uid is not None:
        inv = get_investigation(conn, ctx, investigation_uid)
        target_tenant = inv["tenant_scope"]
        if resolved_idea_uid is None:
            resolved_idea_uid = inv["idea_uid"]
        elif inv["idea_uid"] != resolved_idea_uid:
            raise IdeasValidationError(
                "Provided idea_uid does not match investigation's linked idea_uid."
            )
        ctx.require_write(
            tenant_scope=target_tenant,
            access_classification=norm_class,
            owner_only=(epistemic_kind == "owner_prose"),
            idea_uid=resolved_idea_uid,
            investigation_uid=investigation_uid,
            action_label="add investigation contribution",
        )
    else:
        assert resolved_idea_uid is not None
        idea = get_idea(conn, ctx, resolved_idea_uid)
        target_tenant = idea["tenant_scope"]
        ctx.require_write(
            tenant_scope=target_tenant,
            access_classification=norm_class,
            owner_only=(epistemic_kind == "owner_prose"),
            idea_uid=resolved_idea_uid,
            action_label="add idea contribution",
        )

    # Validate contradicts_uid and supersedes_uid belong to same target & are visible to caller
    revision_number = 1
    if contradicts_uid is not None:
        c_row = conn.execute(
            "SELECT * FROM v2_contributions WHERE contribution_uid = ?",
            (contradicts_uid,),
        ).fetchone()
        if c_row is None:
            raise LookupError(f"Contradicted contribution {contradicts_uid!r} not found.")
        c_hydrated = _hydrate_contribution(c_row, ctx)
        if c_hydrated is None:
            raise ScopeAccessDeniedError(f"Cannot reference inaccessible contribution {contradicts_uid!r}.")
        if investigation_uid is not None:
            if c_hydrated["investigation_uid"] != investigation_uid or c_hydrated["idea_uid"] != resolved_idea_uid:
                raise IdeasValidationError("contradicts_uid must belong to the same investigation.")
        else:
            if c_hydrated["investigation_uid"] is not None or c_hydrated["idea_uid"] != resolved_idea_uid:
                raise IdeasValidationError("contradicts_uid must belong to the same idea.")
        if stance == "neutral":
            stance = "contradicts"

    if supersedes_uid is not None:
        s_row = conn.execute(
            "SELECT * FROM v2_contributions WHERE contribution_uid = ?",
            (supersedes_uid,),
        ).fetchone()
        if s_row is None:
            raise LookupError(f"Superseded contribution {supersedes_uid!r} not found.")
        s_hydrated = _hydrate_contribution(s_row, ctx)
        if s_hydrated is None:
            raise ScopeAccessDeniedError(f"Cannot revise inaccessible contribution {supersedes_uid!r}.")
        if investigation_uid is not None:
            if s_hydrated["investigation_uid"] != investigation_uid or s_hydrated["idea_uid"] != resolved_idea_uid:
                raise IdeasValidationError("supersedes_uid must belong to the same investigation.")
        else:
            if s_hydrated["investigation_uid"] is not None or s_hydrated["idea_uid"] != resolved_idea_uid:
                raise IdeasValidationError("supersedes_uid must belong to the same idea.")
        if s_hydrated["epistemic_kind"] == "owner_prose" and not ctx.is_owner:
            raise ScopeAccessDeniedError("Non-owner actors cannot supersede owner_prose contributions.")
        revision_number = int(s_hydrated["revision_number"]) + 1
        if revision_reason is None or not str(revision_reason).strip():
            raise IdeasValidationError("revision_reason is required when superseding an earlier contribution.")

    cleaned_rev_reason = (
        require_non_empty_text(revision_reason, field_name="revision_reason", max_len=500)
        if revision_reason is not None and str(revision_reason).strip()
        else None
    )
    cleaned_missing = (
        require_non_empty_text(missing_source_detail, field_name="missing_source_detail", max_len=1000)
        if missing_source_detail is not None and str(missing_source_detail).strip()
        else None
    )
    if epistemic_kind == "missing_evidence" and cleaned_missing is None:
        cleaned_missing = cleaned_body or cleaned_summary

    primary_source_ref: Optional[str] = None
    if validated_citations:
        primary_source_ref = validated_citations[0]["source_ref"]
    elif epistemic_kind == "missing_evidence":
        primary_source_ref = f"missing_source:{domain}"

    request_digest = payload_sha256({
        "investigation_uid": investigation_uid,
        "idea_uid": resolved_idea_uid,
        "domain": domain,
        "epistemic_kind": epistemic_kind,
        "claim_summary": cleaned_summary,
        "body": cleaned_body,
        "owner_prose": cleaned_owner_prose,
        "provenance_source": cleaned_source,
        "provider": cleaned_provider,
        "citations": validated_citations,
        "stance": stance,
        "contradicts_uid": contradicts_uid,
        "supersedes_uid": supersedes_uid,
        "revision_reason": cleaned_rev_reason,
        "missing_source_detail": cleaned_missing,
        "confidence": norm_conf,
        "access_classification": norm_class,
        "actor_id": ctx.actor_id,
    })

    if idempotency_key is not None:
        idemp = require_non_empty_text(idempotency_key, field_name="idempotency_key", max_len=160)
        prior = _check_idempotency(
            conn,
            source_event_id=f"contrib.add:{idemp}",
            request_digest=request_digest,
        )
        if prior is not None:
            existing_row = conn.execute(
                "SELECT * FROM v2_contributions WHERE contribution_uid = ?",
                (str(prior["contribution_uid"]),),
            ).fetchone()
            assert existing_row is not None
            hydrated = _hydrate_contribution(existing_row, ctx)
            assert hydrated is not None
            hydrated["deduplicated"] = True
            return hydrated
    else:
        idemp = None

    obs_payload = {
        "record_kind": "notebook_entry",
        "domain": domain,
        "epistemic_kind": epistemic_kind,
        "stance": stance,
        "claim_summary": cleaned_summary,
        "body": cleaned_body,
        "citations": validated_citations,
        "contradicts_uid": contradicts_uid,
        "revision_number": revision_number,
        "revision_reason": cleaned_rev_reason,
        "missing_source_detail": cleaned_missing,
        "access_classification": norm_class,
        "tenant_scope": target_tenant,
        "provider": cleaned_provider,
    }

    with atomic_write_savepoint(conn, "sp_add_contribution"):
        created = add_contribution(
            conn,
            author_kind=ctx.author_kind,
            author_id=ctx.actor_id,
            provenance_source=cleaned_source,
            idea_uid=resolved_idea_uid,
            investigation_uid=investigation_uid,
            owner_prose=cleaned_owner_prose if ctx.is_owner else None,
            observation=obs_payload,
            source_ref=primary_source_ref,
            confidence=norm_conf,
            supersedes_uid=supersedes_uid,
            recorded_at_utc=ts_utc,
        )
        contrib_uid = str(created["contribution_uid"])

        record_event(
            conn,
            source_event_id=f"contrib.add:{idemp}" if idemp else f"contrib.add:{contrib_uid}",
            producer=PRODUCER_NAME,
            entity_type="contribution",
            entity_uid=contrib_uid,
            entity_revision=revision_number,
            event_type="contribution.recorded",
            actor_id=ctx.actor_id,
            actor_role=ctx.actor_role,
            payload={
                "contribution_uid": contrib_uid,
                "investigation_uid": investigation_uid,
                "idea_uid": resolved_idea_uid,
                "domain": domain,
                "epistemic_kind": epistemic_kind,
                "stance": stance,
                "contradicts_uid": contradicts_uid,
                "supersedes_uid": supersedes_uid,
                "revision_number": revision_number,
                "access_classification": norm_class,
                "citation_count": len(validated_citations),
                "request_digest": request_digest,
            },
            occurred_at_utc=ts_utc,
            ingested_at_utc=ts_utc,
        )

    row = conn.execute(
        "SELECT * FROM v2_contributions WHERE contribution_uid = ?",
        (contrib_uid,),
    ).fetchone()
    hydrated = _hydrate_contribution(row, ctx)
    assert hydrated is not None
    hydrated["deduplicated"] = False
    return hydrated


def list_contributions(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    *,
    investigation_uid: Optional[str] = None,
    idea_uid: Optional[str] = None,
    domain: Optional[str] = None,
    epistemic_kind: Optional[str] = None,
    include_superseded: bool = True,
) -> list[dict[str, Any]]:
    """List contributions visible to ctx, enforcing parent-child containment and preserving superseded originals."""
    permitted_inv_uids: Optional[set[str]] = None
    permitted_idea_uids: Optional[set[str]] = None

    if investigation_uid is not None:
        inv = get_investigation(conn, ctx, investigation_uid)
        if idea_uid is not None and inv["idea_uid"] != idea_uid:
            raise IdeasValidationError(
                "Provided idea_uid does not match investigation's linked idea_uid."
            )
        rows = conn.execute(
            """
            SELECT * FROM v2_contributions
            WHERE investigation_uid = ?
            ORDER BY recorded_at_utc ASC, rowid ASC
            """,
            (investigation_uid,),
        ).fetchall()
    elif idea_uid is not None:
        get_idea(conn, ctx, idea_uid)
        permitted_inv_uids = {
            i["investigation_uid"] for i in list_investigations(conn, ctx, idea_uid=idea_uid)
        }
        rows = conn.execute(
            """
            SELECT * FROM v2_contributions
            WHERE idea_uid = ?
            ORDER BY recorded_at_utc ASC, rowid ASC
            """,
            (idea_uid,),
        ).fetchall()
    else:
        permitted_inv_uids = {i["investigation_uid"] for i in list_investigations(conn, ctx)}
        permitted_idea_uids = {i["idea_uid"] for i in list_ideas(conn, ctx)}
        rows = conn.execute(
            "SELECT * FROM v2_contributions ORDER BY recorded_at_utc ASC, rowid ASC"
        ).fetchall()

    visible: list[dict[str, Any]] = []
    for row in rows:
        item = _hydrate_contribution(row, ctx)
        if item is None:
            continue
        # Enforce parent-child classification & scope containment fail-closed
        if item["investigation_uid"] is not None:
            if permitted_inv_uids is not None and item["investigation_uid"] not in permitted_inv_uids:
                continue
        elif item["idea_uid"] is not None:
            if permitted_idea_uids is not None and item["idea_uid"] not in permitted_idea_uids:
                continue
        else:
            # Orphaned / ambiguous contribution without parent identity fails closed
            continue
        visible.append(item)

    superseded_uids = {
        c["supersedes_uid"] for c in visible if c.get("supersedes_uid") is not None
    }
    filtered: list[dict[str, Any]] = []
    for c in visible:
        c["is_superseded"] = c["contribution_uid"] in superseded_uids
        if not include_superseded and c["is_superseded"]:
            continue
        if domain is not None and c["domain"] != domain:
            continue
        if epistemic_kind is not None and c["epistemic_kind"] != epistemic_kind:
            continue
        filtered.append(c)
    return filtered


def get_investigation_notebook(
    conn: sqlite3.Connection,
    ctx: AccessContext,
    investigation_uid: str,
) -> dict[str, Any]:
    """Build the full structured investigation notebook view strictly scoped to ctx.

    - Organises all 11 core domains + optional commercial_assessment (None when absent).
    - Separates owner_prose, observation, judgement, hypothesis, and missing_evidence.
    - Preserves all originals and revisions, surfaces contradictions side-by-side,
      and guarantees missing sources remain visible even after revisions.
    - Computes all counts exclusively over ctx-permitted items (zero restricted oracle).
    """
    inv = get_investigation(conn, ctx, investigation_uid)
    linked_idea: Optional[dict[str, Any]] = None
    if inv["idea_uid"] is not None:
        idea_row = conn.execute(
            "SELECT * FROM v2_ideas WHERE idea_uid = ?",
            (inv["idea_uid"],),
        ).fetchone()
        if idea_row is not None:
            cand_idea = _hydrate_idea(conn, idea_row)
            if ctx.can_access_record(
                tenant_scope=cand_idea["tenant_scope"],
                access_classification=cand_idea["access_classification"],
                idea_uid=cand_idea["idea_uid"],
            ):
                linked_idea = cand_idea

    all_contribs = list_contributions(
        conn,
        ctx,
        investigation_uid=investigation_uid,
        include_superseded=True,
    )
    by_uid = {c["contribution_uid"]: c for c in all_contribs}
    current_contribs = [c for c in all_contribs if not c["is_superseded"]]

    # Domain sections: 11 core domains + optional commercial_assessment (None when absent)
    domains: dict[str, Any] = {d: [] for d in NOTEBOOK_CORE_DOMAINS}
    commercial_entries: list[dict[str, Any]] = []
    for c in all_contribs:
        if c["domain"] == "commercial_assessment":
            commercial_entries.append(c)
        elif c["domain"] in domains:
            domains[c["domain"]].append(c)
    domains["commercial_assessment"] = commercial_entries if commercial_entries else None

    # Epistemic buckets
    by_epistemic: dict[str, list[dict[str, Any]]] = {k: [] for k in sorted(EPISTEMIC_KINDS)}
    for c in all_contribs:
        by_epistemic.setdefault(c["epistemic_kind"], []).append(c)

    # Revision chains (preserving every original + successors)
    children_map: dict[str, list[str]] = {}
    for c in all_contribs:
        parent = c.get("supersedes_uid")
        if parent and parent in by_uid:
            children_map.setdefault(parent, []).append(c["contribution_uid"])

    revision_chains: list[dict[str, Any]] = []
    for c in all_contribs:
        if c.get("supersedes_uid") is None and c["contribution_uid"] in children_map:
            chain: list[dict[str, Any]] = [c]
            queue = list(children_map.get(c["contribution_uid"], []))
            while queue:
                nxt_uid = queue.pop(0)
                chain.append(by_uid[nxt_uid])
                queue.extend(children_map.get(nxt_uid, []))
            revision_chains.append({
                "root_contribution_uid": c["contribution_uid"],
                "latest_contribution_uid": chain[-1]["contribution_uid"],
                "revision_count": len(chain),
                "original_preserved": True,
                "revisions": chain,
            })

    # Contradictions (explicitly pairing disagreeing contributions + their revisions)
    contradictions: list[dict[str, Any]] = []
    for c in all_contribs:
        target_uid = c.get("contradicts_uid")
        if target_uid and target_uid in by_uid:
            target = by_uid[target_uid]
            contradictions.append({
                "original_contribution_uid": target["contribution_uid"],
                "opposing_contribution_uid": c["contribution_uid"],
                "domain": c["domain"],
                "original_author": target["author_id"],
                "opposing_author": c["author_id"],
                "original_claim": target["claim_summary"],
                "opposing_claim": c["claim_summary"],
                "original_citations": target["citations"],
                "opposing_citations": c["citations"],
                "original_preserved": True,
                "opposing_preserved": True,
                "original_revisions": [
                    by_uid[u] for u in children_map.get(target["contribution_uid"], [])
                ],
                "opposing_revisions": [
                    by_uid[u] for u in children_map.get(c["contribution_uid"], [])
                ],
            })

    # Missing evidence & missing citations ALWAYS remain visible
    missing_evidence: list[dict[str, Any]] = []
    for c in all_contribs:
        if c["epistemic_kind"] == "missing_evidence" or c["stance"] == "missing_source":
            missing_evidence.append({
                "kind": "missing_evidence_entry",
                "contribution_uid": c["contribution_uid"],
                "domain": c["domain"],
                "author_id": c["author_id"],
                "claim_summary": c["claim_summary"],
                "missing_source_detail": c["missing_source_detail"],
                "recorded_at_utc": c["recorded_at_utc"],
                "is_superseded": c["is_superseded"],
            })
        for cit in c["citations"]:
            if cit.get("availability") != "available":
                missing_evidence.append({
                    "kind": "missing_citation",
                    "contribution_uid": c["contribution_uid"],
                    "domain": c["domain"],
                    "source_ref": cit["source_ref"],
                    "author_or_provider": cit["author_or_provider"],
                    "availability": cit["availability"],
                    "missing_reason": cit.get("missing_reason"),
                    "observed_at_utc": cit["observed_at_utc"],
                })

    unpopulated_core_domains = [d for d in NOTEBOOK_CORE_DOMAINS if not domains[d]]

    return {
        "investigation": inv,
        "linked_idea": linked_idea,
        "domains": domains,
        "unpopulated_core_domains": unpopulated_core_domains,
        "commercial_assessment_present": domains["commercial_assessment"] is not None,
        "by_epistemic_kind": by_epistemic,
        "current_contributions": current_contribs,
        "all_contributions": all_contribs,
        "revision_chains": revision_chains,
        "contradictions": contradictions,
        "missing_evidence": missing_evidence,
        "counts": {
            "total_visible_contributions": len(all_contribs),
            "current_visible_contributions": len(current_contribs),
            "contradiction_pairs": len(contradictions),
            "revision_chains": len(revision_chains),
            "missing_evidence_items": len(missing_evidence),
        },
        "scope_applied": {
            "actor_id": ctx.actor_id,
            "actor_role": ctx.actor_role,
            "allowed_classifications": sorted(ctx.allowed_classifications),
            "synthetic_identity": True,
        },
    }
