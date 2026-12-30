"""
v2_records/repository.py — Versioned read/write persistence layer for Rialú v2.

Implements:
- Stable opaque identities across programme, idea, investigation, contribution,
  project, repository, worktree, workstream, brief revision, job proposal, run,
  attempt, session, machine, resource allocation, result, and publication record.
- Separation of observations/provenance from owner-authored prose.
- Independent orthogonal state axes & terminal immutability.
- Append-only event provenance (`v2_events`) with exact-replay deduplication
  vs conflicting-replay rejection, plus append-only corrections (`v2_corrections`).
- Optimistic concurrency (`expected_version` CAS -> `OptimisticLockError`).
- Deterministic keyset cursor pagination.
- Atomic outbox emission inside the same SQLite transaction.
- Explicit enforcement that held job proposals NEVER confer authority and that
  accepting a negative/failed scientific result never closes its project.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from v2_records.ids import (
    canonical_json,
    decode_cursor,
    encode_cursor,
    new_uid,
    normalize_utc,
    payload_sha256,
    register_alias,
    utc_now,
)
from v2_records.outbox import enqueue_outbox_event
from v2_records.transitions import (
    OBSERVED_LIVENESS_STATES,
    evaluate_execution_transition,
    normalize_brief_status,
    normalize_legacy_project_status,
    validate_job_proposal_transition,
    validate_owner_disposition,
    validate_project_lifecycle_transition,
    validate_publication_transition,
    validate_scheduler_claim_transition,
    validate_scientific_verdict,
)


class RepositoryError(ValueError):
    """Base persistence error for v2_records."""


class OptimisticLockError(RepositoryError):
    """Raised when an optimistic concurrency expected_version CAS check fails."""


class IdempotencyConflictError(RepositoryError):
    """Raised when a (producer, source_event_id) is replayed with conflicting payload."""


class HeldJobAuthorityError(PermissionError):
    """Raised if any operation attempts to treat a held job proposal as authority."""


def _row_dict(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    return dict(row) if row is not None else None


# ── Event Provenance & Append-Only Corrections ───────────────────────────────


def record_event(
    conn: sqlite3.Connection,
    *,
    source_event_id: str,
    producer: str,
    entity_type: str,
    entity_uid: str,
    event_type: str,
    actor_id: str,
    actor_role: str,
    payload: dict[str, Any],
    occurred_at_utc: Optional[str] = None,
    ingested_at_utc: Optional[str] = None,
    entity_revision: Optional[int] = None,
    correlation_id: Optional[str] = None,
    causation_id: Optional[str] = None,
    schema_version: str = "1.0",
    outbox_topic: Optional[str] = None,
) -> dict[str, Any]:
    """Append an immutable provenance event with replay deduplication & conflict detection.

    - Identical replay of (producer, source_event_id) with identical entity_type,
      entity_uid, event_type, and payload returns the stored event with
      `deduplicated=True` (no duplicate row or outbox item).
    - Conflicting replay of (producer, source_event_id) with a different payload
      or target raises `IdempotencyConflictError`.
    - When `outbox_topic` is specified, writes a durable outbox record in the
      same SQLite transaction.
    """
    if not source_event_id or not producer:
        raise RepositoryError("source_event_id and producer are required.")
    if not isinstance(payload, dict):
        raise RepositoryError("Event payload must be a dict.")

    canonical_body = {
        "entity_type": entity_type,
        "entity_uid": entity_uid,
        "event_type": event_type,
        "payload": payload,
    }
    digest = payload_sha256(canonical_body)

    existing = conn.execute(
        "SELECT * FROM v2_events WHERE producer = ? AND source_event_id = ?",
        (producer, source_event_id),
    ).fetchone()
    if existing is not None:
        if existing["payload_sha256"] != digest:
            raise IdempotencyConflictError(
                f"Conflicting event replay for ({producer!r}, {source_event_id!r}): "
                f"existing={existing['payload_sha256']} incoming={digest}"
            )
        d = dict(existing)
        d["payload"] = json.loads(d["payload_json"])
        d["deduplicated"] = True
        return d

    event_uid = new_uid("event")
    ing_utc = normalize_utc(ingested_at_utc) or utc_now()
    occ_utc = normalize_utc(occurred_at_utc) or ing_utc
    conn.execute(
        """
        INSERT INTO v2_events (
            event_uid, source_event_id, producer, entity_type, entity_uid,
            entity_revision, event_type, occurred_at_utc, ingested_at_utc,
            actor_id, actor_role, correlation_id, causation_id,
            schema_version, payload_json, payload_sha256
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_uid,
            source_event_id,
            producer,
            entity_type,
            entity_uid,
            entity_revision,
            event_type,
            occ_utc,
            ing_utc,
            actor_id,
            actor_role,
            correlation_id,
            causation_id,
            schema_version,
            canonical_json(payload),
            digest,
        ),
    )

    if outbox_topic is not None:
        enqueue_outbox_event(
            conn,
            idempotency_key=f"evt:{producer}:{source_event_id}",
            topic=outbox_topic,
            entity_type=entity_type,
            entity_uid=entity_uid,
            event_uid=event_uid,
            payload={
                "event_uid": event_uid,
                "event_type": event_type,
                "entity_type": entity_type,
                "entity_uid": entity_uid,
                "occurred_at_utc": occ_utc,
                "ingested_at_utc": ing_utc,
                "data": payload,
            },
            created_at_utc=ing_utc,
        )

    row = conn.execute(
        "SELECT * FROM v2_events WHERE event_uid = ?",
        (event_uid,),
    ).fetchone()
    d = dict(row)
    d["payload"] = payload
    d["deduplicated"] = False
    return d


def list_events(
    conn: sqlite3.Connection,
    *,
    entity_type: Optional[str] = None,
    entity_uid: Optional[str] = None,
    limit: int = 50,
    cursor: Optional[str] = None,
) -> dict[str, Any]:
    """Deterministic keyset cursor pagination over v2_events (ordered by ingested_at_utc, event_uid)."""
    if limit < 1 or limit > 500:
        raise ValueError("limit must be between 1 and 500")
    clauses: list[str] = []
    params: list[Any] = []
    if entity_type is not None:
        clauses.append("entity_type = ?")
        params.append(entity_type)
    if entity_uid is not None:
        clauses.append("entity_uid = ?")
        params.append(entity_uid)
    if cursor is not None:
        after_ts, after_uid = decode_cursor(cursor)
        clauses.append("(ingested_at_utc > ? OR (ingested_at_utc = ? AND event_uid > ?))")
        params.extend([after_ts, after_ts, after_uid])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"""
        SELECT * FROM v2_events
        {where}
        ORDER BY ingested_at_utc ASC, event_uid ASC
        LIMIT ?
        """,
        params + [limit + 1],
    ).fetchall()

    has_more = len(rows) > limit
    page = rows[:limit]
    items = []
    for r in page:
        d = dict(r)
        d["payload"] = json.loads(d["payload_json"])
        items.append(d)
    next_cursor = (
        encode_cursor(page[-1]["ingested_at_utc"], page[-1]["event_uid"])
        if has_more and page
        else None
    )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


def record_correction(
    conn: sqlite3.Connection,
    *,
    target_entity_type: str,
    target_entity_uid: str,
    reason: str,
    corrected_fields: dict[str, Any],
    actor_id: str,
    actor_role: str,
    supersedes_event_uid: Optional[str] = None,
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Append a correction record without overwriting original event evidence."""
    if not reason:
        raise RepositoryError("Correction reason is required.")
    if supersedes_event_uid is not None:
        exists = conn.execute(
            "SELECT 1 FROM v2_events WHERE event_uid = ?",
            (supersedes_event_uid,),
        ).fetchone()
        if exists is None:
            raise LookupError(f"Event {supersedes_event_uid!r} not found.")

    correction_uid = new_uid("correction")
    now = normalize_utc(recorded_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_corrections (
            correction_uid, target_entity_type, target_entity_uid,
            supersedes_event_uid, reason, corrected_fields_json,
            actor_id, actor_role, recorded_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            correction_uid,
            target_entity_type,
            target_entity_uid,
            supersedes_event_uid,
            reason,
            canonical_json(corrected_fields),
            actor_id,
            actor_role,
            now,
        ),
    )
    row = conn.execute(
        "SELECT * FROM v2_corrections WHERE correction_uid = ?",
        (correction_uid,),
    ).fetchone()
    d = dict(row)
    d["corrected_fields"] = corrected_fields
    return d


# ── Portfolio & Research Lineage ─────────────────────────────────────────────


def create_programme(
    conn: sqlite3.Connection,
    *,
    name: str,
    summary: Optional[str] = None,
    status: str = "active",
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    uid = new_uid("programme")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_programmes (programme_uid, name, summary, status, version, created_at_utc, updated_at_utc)
        VALUES (?, ?, ?, ?, 1, ?, ?)
        """,
        (uid, name, summary, status, now, now),
    )
    return dict(conn.execute("SELECT * FROM v2_programmes WHERE programme_uid = ?", (uid,)).fetchone())


def create_idea(
    conn: sqlite3.Connection,
    *,
    title: str,
    owner_prose: Optional[str] = None,
    programme_uid: Optional[str] = None,
    state: str = "captured",
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create an idea without requiring any repository, project, or hardware."""
    uid = new_uid("idea")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_ideas (idea_uid, programme_uid, title, owner_prose, state, closure_reason, version, created_at_utc, updated_at_utc)
        VALUES (?, ?, ?, ?, ?, NULL, 1, ?, ?)
        """,
        (uid, programme_uid, title, owner_prose, state, now, now),
    )
    return dict(conn.execute("SELECT * FROM v2_ideas WHERE idea_uid = ?", (uid,)).fetchone())


def create_investigation(
    conn: sqlite3.Connection,
    *,
    question: str,
    idea_uid: Optional[str] = None,
    programme_uid: Optional[str] = None,
    owner_prose: Optional[str] = None,
    state: str = "open",
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    uid = new_uid("investigation")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_investigations (
            investigation_uid, idea_uid, programme_uid, question, owner_prose,
            state, closure_reason, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, NULL, 1, ?, ?)
        """,
        (uid, idea_uid, programme_uid, question, owner_prose, state, now, now),
    )
    return dict(conn.execute("SELECT * FROM v2_investigations WHERE investigation_uid = ?", (uid,)).fetchone())


def add_contribution(
    conn: sqlite3.Connection,
    *,
    author_kind: str,
    author_id: str,
    provenance_source: str,
    idea_uid: Optional[str] = None,
    investigation_uid: Optional[str] = None,
    project_uid: Optional[str] = None,
    owner_prose: Optional[str] = None,
    observation: Optional[dict[str, Any]] = None,
    source_ref: Optional[str] = None,
    confidence: Optional[float] = None,
    supersedes_uid: Optional[str] = None,
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Store observations & provenance separately from owner-authored prose."""
    if not any((idea_uid, investigation_uid, project_uid)):
        raise RepositoryError("Contribution must reference an idea, investigation, or project.")
    if author_kind != "owner" and owner_prose is not None:
        raise RepositoryError(
            "Non-owner contributors must write observations/provenance, never owner_prose."
        )
    uid = new_uid("contribution")
    now = normalize_utc(recorded_at_utc) or utc_now()
    obs_json = canonical_json(observation) if observation is not None else None
    conn.execute(
        """
        INSERT INTO v2_contributions (
            contribution_uid, idea_uid, investigation_uid, project_uid,
            author_kind, author_id, owner_prose, observation_json,
            provenance_source, source_ref, confidence, supersedes_uid, recorded_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            idea_uid,
            investigation_uid,
            project_uid,
            author_kind,
            author_id,
            owner_prose,
            obs_json,
            provenance_source,
            source_ref,
            confidence,
            supersedes_uid,
            now,
        ),
    )
    row = dict(conn.execute("SELECT * FROM v2_contributions WHERE contribution_uid = ?", (uid,)).fetchone())
    row["observation"] = observation
    return row


def create_project(
    conn: sqlite3.Connection,
    *,
    name: str,
    lifecycle_state: str = "development",
    legacy_project_id: Optional[int] = None,
    programme_uid: Optional[str] = None,
    investigation_uid: Optional[str] = None,
    owner_prose: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a v2_projects record preserving unknown legacy states verbatim."""
    norm_state, raw_state = normalize_legacy_project_status(lifecycle_state)
    uid = new_uid("project")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_projects (
            project_uid, legacy_project_id, programme_uid, investigation_uid,
            name, lifecycle_state, legacy_raw_status, closure_decision_uid,
            owner_prose, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, 1, ?, ?)
        """,
        (
            uid,
            legacy_project_id,
            programme_uid,
            investigation_uid,
            name,
            norm_state,
            raw_state,
            owner_prose,
            now,
            now,
        ),
    )
    if legacy_project_id is not None:
        register_alias(
            conn,
            entity_type="project",
            entity_id=uid,
            alias_kind="legacy_project_id",
            alias_value=str(legacy_project_id),
            valid_from_utc=now,
        )
    return dict(conn.execute("SELECT * FROM v2_projects WHERE project_uid = ?", (uid,)).fetchone())


def transition_project_lifecycle(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    target_state: str,
    expected_version: int,
    actor_id: str,
    actor_role: str = "owner",
    closure_decision_uid: Optional[str] = None,
    source_event_id: Optional[str] = None,
    occurred_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Transition project lifecycle with optimistic CAS; closure requires a recorded decision."""
    row = conn.execute(
        "SELECT * FROM v2_projects WHERE project_uid = ?",
        (project_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Project {project_uid!r} not found.")
    if int(row["version"]) != expected_version:
        raise OptimisticLockError(
            f"Stale version for project {project_uid!r}: expected={expected_version}, actual={row['version']}"
        )

    outcome = validate_project_lifecycle_transition(
        row["lifecycle_state"],
        target_state,
        closure_decision_uid=closure_decision_uid,
    )
    if target_state == "closed":
        dec_exists = conn.execute(
            "SELECT decision_uid FROM v2_decisions WHERE decision_uid = ?",
            (closure_decision_uid,),
        ).fetchone()
        if dec_exists is None:
            raise LookupError(
                f"Closure decision {closure_decision_uid!r} must be recorded in v2_decisions."
            )

    now = normalize_utc(occurred_at_utc) or utc_now()
    if outcome.applied:
        cur = conn.execute(
            """
            UPDATE v2_projects
            SET lifecycle_state = ?,
                closure_decision_uid = COALESCE(?, closure_decision_uid),
                version = version + 1,
                updated_at_utc = ?
            WHERE project_uid = ? AND version = ?
            """,
            (
                target_state,
                closure_decision_uid if target_state == "closed" else None,
                now,
                project_uid,
                expected_version,
            ),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent update on project {project_uid!r}")
        record_event(
            conn,
            source_event_id=source_event_id or f"prj-lc:{project_uid}:{expected_version}->{target_state}",
            producer="v2_repository",
            entity_type="project",
            entity_uid=project_uid,
            entity_revision=expected_version + 1,
            event_type="project.lifecycle_changed",
            actor_id=actor_id,
            actor_role=actor_role,
            payload={
                "from_state": outcome.previous_state,
                "to_state": target_state,
                "closure_decision_uid": closure_decision_uid,
            },
            occurred_at_utc=now,
            outbox_topic="project.lifecycle_changed",
        )
    return dict(conn.execute("SELECT * FROM v2_projects WHERE project_uid = ?", (project_uid,)).fetchone())


def add_repository(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    full_name: str,
    remote_url: Optional[str] = None,
    provider: str = "github",
    default_branch: str = "main",
    is_primary: bool = False,
    legacy_github_repo_id: Optional[int] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    uid = new_uid("repository")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_repositories (
            repository_uid, project_uid, provider, full_name, remote_url,
            default_branch, is_primary, legacy_github_repo_id, version,
            created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (
            uid,
            project_uid,
            provider,
            full_name,
            remote_url,
            default_branch,
            1 if is_primary else 0,
            legacy_github_repo_id,
            now,
            now,
        ),
    )
    return dict(conn.execute("SELECT * FROM v2_repositories WHERE repository_uid = ?", (uid,)).fetchone())


def register_machine(
    conn: sqlite3.Connection,
    *,
    machine_name: str,
    enrolled: bool = True,
    host_boot_id: Optional[str] = None,
    observed_liveness: str = "unknown",
    capabilities: Optional[dict[str, Any]] = None,
    last_contact_utc: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    if observed_liveness not in OBSERVED_LIVENESS_STATES:
        raise RepositoryError(f"Unknown observed_liveness: {observed_liveness!r}")
    uid = new_uid("machine")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_machines (
            machine_uid, machine_name, enrolled, host_boot_id, observed_liveness,
            last_contact_utc, capabilities_json, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (
            uid,
            machine_name,
            1 if enrolled else 0,
            host_boot_id,
            observed_liveness,
            normalize_utc(last_contact_utc),
            canonical_json(capabilities) if capabilities is not None else None,
            now,
            now,
        ),
    )
    return dict(conn.execute("SELECT * FROM v2_machines WHERE machine_uid = ?", (uid,)).fetchone())


def add_worktree(
    conn: sqlite3.Connection,
    *,
    repository_uid: str,
    host_name: str,
    worktree_path: str,
    machine_uid: Optional[str] = None,
    branch_name: Optional[str] = None,
    head_commit: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    uid = new_uid("worktree")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_worktrees (
            worktree_uid, repository_uid, machine_uid, host_name, worktree_path,
            branch_name, head_commit, state, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', 1, ?, ?)
        """,
        (uid, repository_uid, machine_uid, host_name, worktree_path, branch_name, head_commit, now, now),
    )
    return dict(conn.execute("SELECT * FROM v2_worktrees WHERE worktree_uid = ?", (uid,)).fetchone())


def create_workstream(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    title: str,
    status: str = "active",
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    uid = new_uid("workstream")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_workstreams (workstream_uid, project_uid, title, status, version, created_at_utc, updated_at_utc)
        VALUES (?, ?, ?, ?, 1, ?, ?)
        """,
        (uid, project_uid, title, status, now, now),
    )
    return dict(conn.execute("SELECT * FROM v2_workstreams WHERE workstream_uid = ?", (uid,)).fetchone())


def create_brief_revision(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    repo_full_name: str,
    brief_path: str,
    content_sha256: str,
    scan_status: Optional[str] = None,
    title: Optional[str] = None,
    workstream_uid: Optional[str] = None,
    repository_uid: Optional[str] = None,
    commit_sha: Optional[str] = None,
    authored_raw: Optional[str] = None,
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    norm_status, raw_status = normalize_brief_status(scan_status)
    uid = new_uid("brief_revision")
    now = normalize_utc(recorded_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_brief_revisions (
            brief_revision_uid, project_uid, workstream_uid, repository_uid,
            repo_full_name, brief_path, title, scan_status, legacy_raw_status,
            commit_sha, content_sha256, authored_raw, recorded_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            project_uid,
            workstream_uid,
            repository_uid,
            repo_full_name,
            brief_path,
            title,
            norm_status,
            raw_status,
            commit_sha,
            content_sha256,
            authored_raw,
            now,
        ),
    )
    return dict(conn.execute("SELECT * FROM v2_brief_revisions WHERE brief_revision_uid = ?", (uid,)).fetchone())


# ── Job Proposals, Runs, Attempts, Sessions & Allocations ────────────────────


def create_job_proposal(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    title: str,
    command_spec: dict[str, Any],
    proposed_by: str,
    proposed_role: str = "research_assistant",
    brief_revision_uid: Optional[str] = None,
    repository_uid: Optional[str] = None,
    worktree_uid: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a job proposal. Always arrives 'held' and NEVER confers authority."""
    uid = new_uid("job_proposal")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_job_proposals (
            proposal_uid, project_uid, brief_revision_uid, repository_uid,
            worktree_uid, title, command_spec_json, state, authority_conferred,
            proposed_by, proposed_role, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'held', 0, ?, ?, 1, ?, ?)
        """,
        (
            uid,
            project_uid,
            brief_revision_uid,
            repository_uid,
            worktree_uid,
            title,
            canonical_json(command_spec),
            proposed_by,
            proposed_role,
            now,
            now,
        ),
    )
    row = dict(conn.execute("SELECT * FROM v2_job_proposals WHERE proposal_uid = ?", (uid,)).fetchone())
    row["command_spec"] = command_spec
    return row


def assert_proposal_cannot_authorise_execution(
    conn: sqlite3.Connection,
    proposal_uid: str,
) -> None:
    """Explicit invariant guard: a held job proposal never confers execution authority."""
    row = conn.execute(
        "SELECT state, authority_conferred FROM v2_job_proposals WHERE proposal_uid = ?",
        (proposal_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Job proposal {proposal_uid!r} not found.")
    if row["state"] == "held" or int(row["authority_conferred"]) == 0:
        raise HeldJobAuthorityError(
            f"Job proposal {proposal_uid!r} (state={row['state']!r}) never confers execution authority."
        )


def transition_job_proposal(
    conn: sqlite3.Connection,
    *,
    proposal_uid: str,
    target_state: str,
    expected_version: int,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM v2_job_proposals WHERE proposal_uid = ?",
        (proposal_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Job proposal {proposal_uid!r} not found.")
    if int(row["version"]) != expected_version:
        raise OptimisticLockError(
            f"Stale version for job proposal {proposal_uid!r}: expected={expected_version}, actual={row['version']}"
        )
    outcome = validate_job_proposal_transition(row["state"], target_state)
    now = normalize_utc(updated_at_utc) or utc_now()
    if outcome.applied:
        cur = conn.execute(
            """
            UPDATE v2_job_proposals
            SET state = ?, version = version + 1, updated_at_utc = ?
            WHERE proposal_uid = ? AND version = ?
            """,
            (target_state, now, proposal_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent update on job proposal {proposal_uid!r}")
    updated = dict(conn.execute("SELECT * FROM v2_job_proposals WHERE proposal_uid = ?", (proposal_uid,)).fetchone())
    updated["command_spec"] = json.loads(updated["command_spec_json"])
    return updated


def create_run(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    proposal_uid: Optional[str] = None,
    brief_revision_uid: Optional[str] = None,
    repository_uid: Optional[str] = None,
    worktree_uid: Optional[str] = None,
    machine_uid: Optional[str] = None,
    parent_run_uid: Optional[str] = None,
    actor_id: str = "scheduler-sim",
    actor_role: str = "scheduler",
    source_event_id: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a distinct run record (multiple concurrent runs per project stay distinct)."""
    uid = new_uid("run")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_runs (
            run_uid, project_uid, proposal_uid, brief_revision_uid, repository_uid,
            worktree_uid, machine_uid, parent_run_uid, scheduler_claim_state,
            execution_state, observed_liveness, scientific_verdict, owner_disposition,
            legacy_raw_state, started_at_utc, finished_at_utc, version,
            created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'unclaimed', 'pending', 'unknown',
                  'pending', 'pending_review', NULL, NULL, NULL, 1, ?, ?)
        """,
        (
            uid,
            project_uid,
            proposal_uid,
            brief_revision_uid,
            repository_uid,
            worktree_uid,
            machine_uid,
            parent_run_uid,
            now,
            now,
        ),
    )
    record_event(
        conn,
        source_event_id=source_event_id or f"run-created:{uid}",
        producer="v2_repository",
        entity_type="run",
        entity_uid=uid,
        entity_revision=1,
        event_type="run.created",
        actor_id=actor_id,
        actor_role=actor_role,
        payload={
            "project_uid": project_uid,
            "brief_revision_uid": brief_revision_uid,
            "worktree_uid": worktree_uid,
            "machine_uid": machine_uid,
            "parent_run_uid": parent_run_uid,
        },
        occurred_at_utc=now,
        outbox_topic="run.created",
    )
    return dict(conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (uid,)).fetchone())


def create_attempt(
    conn: sqlite3.Connection,
    *,
    run_uid: str,
    brief_revision_uid: Optional[str] = None,
    proposal_uid: Optional[str] = None,
    parent_attempt_uid: Optional[str] = None,
    worktree_uid: Optional[str] = None,
    machine_uid: Optional[str] = None,
    claim_ref: Optional[str] = None,
    grant_ref: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a distinct run attempt preserving retry ancestry via parent_attempt_uid."""
    run_row = conn.execute(
        "SELECT brief_revision_uid, proposal_uid, worktree_uid, machine_uid FROM v2_runs WHERE run_uid = ?",
        (run_uid,),
    ).fetchone()
    if run_row is None:
        raise LookupError(f"Run {run_uid!r} not found.")
    if parent_attempt_uid is not None:
        parent = conn.execute(
            "SELECT run_uid FROM v2_run_attempts WHERE attempt_uid = ?",
            (parent_attempt_uid,),
        ).fetchone()
        if parent is None:
            raise LookupError(f"Parent attempt {parent_attempt_uid!r} not found.")

    max_num = conn.execute(
        "SELECT COALESCE(MAX(attempt_number), 0) AS n FROM v2_run_attempts WHERE run_uid = ?",
        (run_uid,),
    ).fetchone()["n"]
    uid = new_uid("attempt")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_run_attempts (
            attempt_uid, run_uid, brief_revision_uid, proposal_uid,
            parent_attempt_uid, attempt_number, worktree_uid, machine_uid,
            scheduler_claim_state, execution_state, claim_ref, grant_ref,
            started_at_utc, finished_at_utc, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, NULL, NULL, 1, ?, ?)
        """,
        (
            uid,
            run_uid,
            brief_revision_uid or run_row["brief_revision_uid"],
            proposal_uid or run_row["proposal_uid"],
            parent_attempt_uid,
            int(max_num) + 1,
            worktree_uid or run_row["worktree_uid"],
            machine_uid or run_row["machine_uid"],
            "claimed" if claim_ref else "unclaimed",
            claim_ref,
            grant_ref,
            now,
            now,
        ),
    )
    return dict(conn.execute("SELECT * FROM v2_run_attempts WHERE attempt_uid = ?", (uid,)).fetchone())


def create_session(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    agent_kind: str,
    run_uid: Optional[str] = None,
    attempt_uid: Optional[str] = None,
    machine_uid: Optional[str] = None,
    worktree_uid: Optional[str] = None,
    agent_id: Optional[str] = None,
    host_boot_id: Optional[str] = None,
    process_generation: Optional[str] = None,
    observed_liveness: str = "starting",
    legacy_session_id: Optional[int] = None,
    started_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a session (switching agents creates a new session_uid on the same run/attempt)."""
    if observed_liveness not in OBSERVED_LIVENESS_STATES:
        raise RepositoryError(f"Unknown observed_liveness: {observed_liveness!r}")
    uid = new_uid("session")
    now = normalize_utc(started_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_sessions (
            session_uid, project_uid, run_uid, attempt_uid, machine_uid,
            worktree_uid, agent_kind, agent_id, host_boot_id, process_generation,
            observed_liveness, legacy_session_id, started_at_utc, ended_at_utc,
            version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 1, ?, ?)
        """,
        (
            uid,
            project_uid,
            run_uid,
            attempt_uid,
            machine_uid,
            worktree_uid,
            agent_kind,
            agent_id,
            host_boot_id,
            process_generation,
            observed_liveness,
            legacy_session_id,
            now,
            now,
            now,
        ),
    )
    return dict(conn.execute("SELECT * FROM v2_sessions WHERE session_uid = ?", (uid,)).fetchone())


def create_resource_allocation(
    conn: sqlite3.Connection,
    *,
    machine_uid: str,
    project_uid: str,
    evidence_source: str,
    run_uid: Optional[str] = None,
    allocation_kind: str = "reservation",
    cpu_cores: Optional[float] = None,
    memory_gb: Optional[float] = None,
    gpu_indices: Optional[list[int]] = None,
    reserved_from_utc: Optional[str] = None,
    reserved_until_utc: Optional[str] = None,
) -> dict[str, Any]:
    uid = new_uid("resource_allocation")
    now = normalize_utc(reserved_from_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_resource_allocations (
            allocation_uid, machine_uid, project_uid, run_uid, allocation_kind,
            cpu_cores, memory_gb, gpu_indices_json, state, reserved_from_utc,
            reserved_until_utc, evidence_source, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'reserved', ?, ?, ?, 1, ?, ?)
        """,
        (
            uid,
            machine_uid,
            project_uid,
            run_uid,
            allocation_kind,
            cpu_cores,
            memory_gb,
            canonical_json(gpu_indices) if gpu_indices is not None else None,
            now,
            normalize_utc(reserved_until_utc),
            evidence_source,
            now,
            now,
        ),
    )
    row = dict(conn.execute("SELECT * FROM v2_resource_allocations WHERE allocation_uid = ?", (uid,)).fetchone())
    row["gpu_indices"] = gpu_indices
    return row


def transition_run_execution(
    conn: sqlite3.Connection,
    *,
    run_uid: str,
    target_state: str,
    expected_version: int,
    source_event_id: str,
    producer: str,
    actor_id: str = "worker-sim",
    actor_role: str = "worker",
    occurred_at_utc: Optional[str] = None,
    ingested_at_utc: Optional[str] = None,
    allow_late_ignore: bool = True,
) -> dict[str, Any]:
    """Apply an execution_state transition with CAS, idempotency, and terminal monotonicity.

    - Duplicate (producer, source_event_id) replays return the existing state
      idempotently without bumping version or emitting duplicate outbox rows.
    - Late non-terminal events (e.g. 'starting'/'running') arriving after a
      terminal state ('finished', 'stopped', 'failed', 'cancelled', 'superseded')
      are logged in v2_events as out-of-order observations WITHOUT reopening the run.
    - Stale expected_version raises OptimisticLockError.
    """
    row = conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (run_uid,)).fetchone()
    if row is None:
        raise LookupError(f"Run {run_uid!r} not found.")

    # Check replay idempotency before version check so retried delivery of an
    # already-applied event succeeds idempotently (and conflicting payload raises).
    event_payload = {
        "run_uid": run_uid,
        "requested_execution_state": target_state,
    }
    evt = record_event(
        conn,
        source_event_id=source_event_id,
        producer=producer,
        entity_type="run",
        entity_uid=run_uid,
        entity_revision=int(row["version"]),
        event_type=f"run.execution.{target_state}",
        actor_id=actor_id,
        actor_role=actor_role,
        payload=event_payload,
        occurred_at_utc=occurred_at_utc,
        ingested_at_utc=ingested_at_utc,
        outbox_topic=None,  # Emitted below only when transition applies
    )
    if evt["deduplicated"]:
        result = dict(row)
        result["event"] = evt
        result["out_of_order"] = False
        result["applied"] = False
        return result

    if int(row["version"]) != expected_version:
        raise OptimisticLockError(
            f"Stale version for run {run_uid!r}: expected={expected_version}, actual={row['version']}"
        )

    outcome = evaluate_execution_transition(
        row["execution_state"],
        target_state,
        allow_late_ignore=allow_late_ignore,
    )

    now = normalize_utc(occurred_at_utc) or evt["occurred_at_utc"]
    if outcome.applied:
        started_at = now if target_state in {"starting", "running"} and row["started_at_utc"] is None else row["started_at_utc"]
        finished_at = now if target_state in {"finished", "stopped", "failed", "cancelled", "superseded"} else row["finished_at_utc"]
        cur = conn.execute(
            """
            UPDATE v2_runs
            SET execution_state = ?,
                started_at_utc = ?,
                finished_at_utc = ?,
                version = version + 1,
                updated_at_utc = ?
            WHERE run_uid = ? AND version = ?
            """,
            (target_state, started_at, finished_at, now, run_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent update on run {run_uid!r}")
        enqueue_outbox_event(
            conn,
            idempotency_key=f"outbox:run:{producer}:{source_event_id}",
            topic=f"run.execution.{target_state}",
            entity_type="run",
            entity_uid=run_uid,
            event_uid=evt["event_uid"],
            payload={
                "run_uid": run_uid,
                "from_state": outcome.previous_state,
                "to_state": target_state,
                "occurred_at_utc": now,
            },
            created_at_utc=evt["ingested_at_utc"],
        )

    updated = dict(conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (run_uid,)).fetchone())
    updated["event"] = evt
    updated["out_of_order"] = outcome.out_of_order
    updated["applied"] = outcome.applied
    return updated


def transition_run_claim(
    conn: sqlite3.Connection,
    *,
    run_uid: str,
    target_claim_state: str,
    expected_version: int,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Transition scheduler_claim_state independently of execution_state and scientific_verdict."""
    row = conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (run_uid,)).fetchone()
    if row is None:
        raise LookupError(f"Run {run_uid!r} not found.")
    if int(row["version"]) != expected_version:
        raise OptimisticLockError(
            f"Stale version for run {run_uid!r}: expected={expected_version}, actual={row['version']}"
        )
    outcome = validate_scheduler_claim_transition(row["scheduler_claim_state"], target_claim_state)
    now = normalize_utc(updated_at_utc) or utc_now()
    if outcome.applied:
        cur = conn.execute(
            """
            UPDATE v2_runs
            SET scheduler_claim_state = ?, version = version + 1, updated_at_utc = ?
            WHERE run_uid = ? AND version = ?
            """,
            (target_claim_state, now, run_uid, expected_version),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent update on run {run_uid!r}")
    return dict(conn.execute("SELECT * FROM v2_runs WHERE run_uid = ?", (run_uid,)).fetchone())


def list_runs_for_project(
    conn: sqlite3.Connection,
    project_uid: str,
    *,
    limit: int = 50,
    cursor: Optional[str] = None,
) -> dict[str, Any]:
    """Deterministic keyset pagination over runs for a project."""
    if limit < 1 or limit > 500:
        raise ValueError("limit must be between 1 and 500")
    clauses = ["project_uid = ?"]
    params: list[Any] = [project_uid]
    if cursor is not None:
        after_ts, after_uid = decode_cursor(cursor)
        clauses.append("(created_at_utc > ? OR (created_at_utc = ? AND run_uid > ?))")
        params.extend([after_ts, after_ts, after_uid])
    rows = conn.execute(
        f"""
        SELECT * FROM v2_runs
        WHERE {' AND '.join(clauses)}
        ORDER BY created_at_utc ASC, run_uid ASC
        LIMIT ?
        """,
        params + [limit + 1],
    ).fetchall()
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = (
        encode_cursor(page[-1]["created_at_utc"], page[-1]["run_uid"])
        if has_more and page
        else None
    )
    return {"items": [dict(r) for r in page], "next_cursor": next_cursor, "has_more": has_more}


# ── Results, Independent Verdicts & Publication Records ──────────────────────


def record_result(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    run_uid: str,
    scientific_verdict: str,
    report_present: bool,
    attempt_uid: Optional[str] = None,
    report_sha256: Optional[str] = None,
    metrics: Optional[dict[str, Any]] = None,
    evidence_refs: Optional[list[str]] = None,
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Record a scientific result. A missing report NEVER becomes 'positive'."""
    validate_scientific_verdict(scientific_verdict, report_present=report_present)
    uid = new_uid("result")
    now = normalize_utc(recorded_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_results (
            result_uid, project_uid, run_uid, attempt_uid, scientific_verdict,
            owner_disposition, report_present, report_sha256, metrics_json,
            evidence_refs_json, owner_notes, disposition_actor_id,
            disposition_at_utc, disposition_reason, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, 'pending_review', ?, ?, ?, ?, NULL, NULL, NULL, NULL, 1, ?, ?)
        """,
        (
            uid,
            project_uid,
            run_uid,
            attempt_uid,
            scientific_verdict,
            1 if report_present else 0,
            report_sha256,
            canonical_json(metrics) if metrics is not None else None,
            canonical_json(evidence_refs or []),
            now,
            now,
        ),
    )
    # Reflect scientific_verdict on run without altering execution_state or project lifecycle
    conn.execute(
        """
        UPDATE v2_runs
        SET scientific_verdict = ?, version = version + 1, updated_at_utc = ?
        WHERE run_uid = ?
        """,
        (scientific_verdict, now, run_uid),
    )
    row = dict(conn.execute("SELECT * FROM v2_results WHERE result_uid = ?", (uid,)).fetchone())
    row["metrics"] = metrics
    row["evidence_refs"] = evidence_refs or []
    return row


def record_owner_disposition(
    conn: sqlite3.Connection,
    *,
    result_uid: str,
    owner_disposition: str,
    expected_version: int,
    actor_id: str,
    reason: str,
    owner_notes: Optional[str] = None,
    source_event_id: Optional[str] = None,
    occurred_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Record owner disposition on a result (e.g. accepting a negative/failed experiment).

    Invariants enforced:
    - Never changes `scientific_verdict` (a negative result stays negative!).
    - Never closes or mutates `v2_projects.lifecycle_state` (project closure
      requires its own explicit decision via `transition_project_lifecycle`).
    """
    validate_owner_disposition(owner_disposition)
    row = conn.execute("SELECT * FROM v2_results WHERE result_uid = ?", (result_uid,)).fetchone()
    if row is None:
        raise LookupError(f"Result {result_uid!r} not found.")
    if int(row["version"]) != expected_version:
        raise OptimisticLockError(
            f"Stale version for result {result_uid!r}: expected={expected_version}, actual={row['version']}"
        )

    now = normalize_utc(occurred_at_utc) or utc_now()
    cur = conn.execute(
        """
        UPDATE v2_results
        SET owner_disposition = ?,
            owner_notes = COALESCE(?, owner_notes),
            disposition_actor_id = ?,
            disposition_at_utc = ?,
            disposition_reason = ?,
            version = version + 1,
            updated_at_utc = ?
        WHERE result_uid = ? AND version = ?
        """,
        (
            owner_disposition,
            owner_notes,
            actor_id,
            now,
            reason,
            now,
            result_uid,
            expected_version,
        ),
    )
    if cur.rowcount == 0:
        raise OptimisticLockError(f"Concurrent update on result {result_uid!r}")

    conn.execute(
        "UPDATE v2_runs SET owner_disposition = ?, updated_at_utc = ? WHERE run_uid = ?",
        (owner_disposition, now, row["run_uid"]),
    )

    record_event(
        conn,
        source_event_id=source_event_id or f"res-disp:{result_uid}:{expected_version}:{owner_disposition}",
        producer="v2_repository",
        entity_type="result",
        entity_uid=result_uid,
        entity_revision=expected_version + 1,
        event_type="result.disposition_recorded",
        actor_id=actor_id,
        actor_role="owner",
        payload={
            "result_uid": result_uid,
            "run_uid": row["run_uid"],
            "project_uid": row["project_uid"],
            "scientific_verdict": row["scientific_verdict"],
            "owner_disposition": owner_disposition,
            "reason": reason,
        },
        occurred_at_utc=now,
        outbox_topic="result.disposition_recorded",
    )

    updated = dict(conn.execute("SELECT * FROM v2_results WHERE result_uid = ?", (result_uid,)).fetchone())
    updated["metrics"] = json.loads(updated["metrics_json"]) if updated["metrics_json"] else None
    updated["evidence_refs"] = json.loads(updated["evidence_refs_json"])
    return updated


def create_publication_record(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    extract_sha256: str,
    result_uid: Optional[str] = None,
    target_channel: Optional[str] = None,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a publication record (always starts 'not_requested', never auto-published)."""
    if not extract_sha256:
        raise RepositoryError("extract_sha256 is required for publication records.")
    uid = new_uid("publication")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_publication_records (
            publication_uid, project_uid, result_uid, extract_sha256,
            publication_approval, approval_ref, approver_id, published_at_utc,
            target_channel, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, 'not_requested', NULL, NULL, NULL, ?, 1, ?, ?)
        """,
        (uid, project_uid, result_uid, extract_sha256, target_channel, now, now),
    )
    return dict(conn.execute("SELECT * FROM v2_publication_records WHERE publication_uid = ?", (uid,)).fetchone())


def transition_publication(
    conn: sqlite3.Connection,
    *,
    publication_uid: str,
    target_state: str,
    expected_version: int,
    approval_ref: Optional[str] = None,
    approver_id: Optional[str] = None,
    updated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM v2_publication_records WHERE publication_uid = ?",
        (publication_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Publication {publication_uid!r} not found.")
    if int(row["version"]) != expected_version:
        raise OptimisticLockError(
            f"Stale version for publication {publication_uid!r}: expected={expected_version}, actual={row['version']}"
        )
    outcome = validate_publication_transition(
        row["publication_approval"],
        target_state,
        approval_ref=approval_ref or row["approval_ref"],
    )
    now = normalize_utc(updated_at_utc) or utc_now()
    if outcome.applied:
        cur = conn.execute(
            """
            UPDATE v2_publication_records
            SET publication_approval = ?,
                approval_ref = COALESCE(?, approval_ref),
                approver_id = COALESCE(?, approver_id),
                published_at_utc = CASE WHEN ? = 'published' THEN ? ELSE published_at_utc END,
                version = version + 1,
                updated_at_utc = ?
            WHERE publication_uid = ? AND version = ?
            """,
            (
                target_state,
                approval_ref,
                approver_id,
                target_state,
                now,
                now,
                publication_uid,
                expected_version,
            ),
        )
        if cur.rowcount == 0:
            raise OptimisticLockError(f"Concurrent update on publication {publication_uid!r}")
    return dict(conn.execute("SELECT * FROM v2_publication_records WHERE publication_uid = ?", (publication_uid,)).fetchone())
