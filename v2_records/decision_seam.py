"""
v2_records/decision_seam.py — RIALU-DEC-001 W0 / storage half of W1 seam.

Provides strictly additive, offline SQLite storage primitives for:
- Stable scoped typed decision keys (`v2_decisions`)
- Immutable decision revisions with supersession edges, effective vs recorded
  UTC timestamps (allowing `effective_from_utc=None` so unknown original
  effective dates are NEVER invented), CAS expected-parent-revision checks,
  and replay idempotency (`v2_decision_revisions`)
- Impact ledger tracking affected documents, expected revision, proposed
  amendment, and reconciliation state (`v2_decision_impacts`)
- Append-only audit events (`v2_events`) written inside the same transaction

Explicit boundaries (RIALU-001 2026-12-30 amendment):
- No competing authority, no hosted approval workflow, no production funding seed.
- Default authority adapter is `DEFAULT_INERT_AUTHORITY` (fail-closed): any
  `approved` or `revoked` revision write is DENIED unless an explicit test-only
  simulated adapter + receipt is supplied.
- Full deterministic as-of resolver and approval workflow remain RIALU-007;
  scoped read MCP/API remains RIALU-004; UI remains RIALU-006/007.
"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Optional

from v2_records.authority import (
    DEFAULT_INERT_AUTHORITY,
    InertPrivateAuthority,
    SimulatedAuthorityReceipt,
    SimulatedPrivateAuthority,
)
from v2_records.ids import (
    canonical_json,
    new_uid,
    normalize_utc,
    payload_sha256,
    utc_now,
)
from v2_records.outbox import enqueue_outbox_event
from v2_records.transitions import DECISION_IMPACT_STATES, DECISION_REVISION_STATES

DECISION_KEY_RE = re.compile(r"^[a-z0-9]+([._-][a-z0-9]+)*$")
DECISION_VALUE_TYPES = frozenset({
    "string",
    "integer",
    "number",
    "boolean",
    "currency",
    "object",
    "array",
    "unknown",
})
PRIVILEGED_DECISION_STATES = frozenset({"approved", "revoked"})


class DecisionSeamError(ValueError):
    """Base error for DEC-001 storage seam operations."""


class DecisionCASConflictError(DecisionSeamError):
    """Raised when expected_version or expected_parent_revision_uid does not match."""


class DecisionIdempotencyConflictError(DecisionSeamError):
    """Raised when an idempotency_key is replayed with conflicting revision payload."""


def _validate_decision_key(decision_key: str) -> str:
    if not isinstance(decision_key, str) or not DECISION_KEY_RE.match(decision_key):
        raise DecisionSeamError(
            f"Invalid decision_key {decision_key!r}; must match lowercase dotted/slug segments."
        )
    return decision_key


def _hydrate_revision(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["value"] = json.loads(d["value_json"])
    d["source_refs"] = json.loads(d["source_refs_json"])
    return d


def create_decision_register(
    conn: sqlite3.Connection,
    *,
    decision_key: str,
    scope: str,
    subject: str,
    tenant_scope: str = "owner-internal",
    project_uid: Optional[str] = None,
    actor_id: str = "owner-sim",
    actor_role: str = "owner",
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Create a stable decision register entry (zero revisions until appended)."""
    _validate_decision_key(decision_key)
    if not scope or not subject or not tenant_scope:
        raise DecisionSeamError("scope, subject, and tenant_scope are required.")

    existing = conn.execute(
        "SELECT decision_uid FROM v2_decisions WHERE decision_key = ?",
        (decision_key,),
    ).fetchone()
    if existing is not None:
        raise DecisionSeamError(f"Decision key {decision_key!r} already exists.")

    decision_uid = new_uid("decision")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_decisions (
            decision_uid, decision_key, scope, subject, tenant_scope,
            project_uid, active_revision_uid, version, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, NULL, 1, ?, ?)
        """,
        (decision_uid, decision_key, scope, subject, tenant_scope, project_uid, now, now),
    )

    event_payload = {
        "decision_uid": decision_uid,
        "decision_key": decision_key,
        "scope": scope,
        "subject": subject,
        "tenant_scope": tenant_scope,
    }
    conn.execute(
        """
        INSERT INTO v2_events (
            event_uid, source_event_id, producer, entity_type, entity_uid,
            entity_revision, event_type, occurred_at_utc, ingested_at_utc,
            actor_id, actor_role, correlation_id, causation_id,
            schema_version, payload_json, payload_sha256
        ) VALUES (?, ?, 'v2_decision_seam', 'decision', ?, 1, 'decision.registered',
                  ?, ?, ?, ?, NULL, NULL, '1.0', ?, ?)
        """,
        (
            new_uid("event"),
            f"register:{decision_uid}",
            decision_uid,
            now,
            now,
            actor_id,
            actor_role,
            canonical_json(event_payload),
            payload_sha256(event_payload),
        ),
    )

    row = conn.execute(
        "SELECT * FROM v2_decisions WHERE decision_uid = ?",
        (decision_uid,),
    ).fetchone()
    return dict(row)


def append_decision_revision(
    conn: sqlite3.Connection,
    *,
    decision_key: str,
    value: Any,
    value_type: str,
    state: str,
    idempotency_key: str,
    unit: Optional[str] = None,
    source_refs: Optional[list[str]] = None,
    effective_from_utc: Optional[str] = None,
    effective_to_utc: Optional[str] = None,
    recorded_at_utc: Optional[str] = None,
    supersedes_revision_uid: Optional[str] = None,
    expected_parent_revision_uid: Optional[str] = None,
    expected_version: Optional[int] = None,
    reason: Optional[str] = None,
    actor_id: str = "assistant-sim",
    actor_role: str = "research_assistant",
    authority: InertPrivateAuthority | SimulatedPrivateAuthority = DEFAULT_INERT_AUTHORITY,
    authority_receipt: Optional[SimulatedAuthorityReceipt] = None,
    enqueue_outbox: bool = True,
) -> dict[str, Any]:
    """Append an immutable decision revision with CAS, idempotency, and authority seam.

    - Proposals (`state='proposal'`) and conflict markers (`state='disputed'`)
      do not require privileged approval.
    - Privileged states (`approved`, `revoked`) are checked against `authority`,
      which defaults to `DEFAULT_INERT_AUTHORITY` (fail-closed).
    - `effective_from_utc` may be `None` (unknown original effective date stays
      SQL NULL; never invented).
    - `idempotency_key` deduplicates identical replays and rejects conflicting
      payloads with `DecisionIdempotencyConflictError`.
    - `expected_parent_revision_uid` and/or `expected_version` enforce CAS
      compare-and-swap (no last-writer-wins).
    """
    if state not in DECISION_REVISION_STATES:
        raise DecisionSeamError(f"Invalid decision revision state: {state!r}")
    if value_type not in DECISION_VALUE_TYPES:
        raise DecisionSeamError(f"Invalid value_type: {value_type!r}")
    if not idempotency_key:
        raise DecisionSeamError("idempotency_key is required.")

    decision = conn.execute(
        "SELECT * FROM v2_decisions WHERE decision_key = ?",
        (decision_key,),
    ).fetchone()
    if decision is None:
        raise LookupError(f"Decision key {decision_key!r} not registered.")

    eff_from = normalize_utc(effective_from_utc)  # Preserves None!
    eff_to = normalize_utc(effective_to_utc)
    if eff_from is not None and eff_to is not None and eff_to <= eff_from:
        raise DecisionSeamError("effective_to_utc must be strictly after effective_from_utc.")

    refs = list(source_refs or [])
    canonical_payload = {
        "decision_key": decision_key,
        "value": value,
        "value_type": value_type,
        "unit": unit,
        "state": state,
        "source_refs": refs,
        "effective_from_utc": eff_from,
        "effective_to_utc": eff_to,
        "supersedes_revision_uid": supersedes_revision_uid,
        "expected_parent_revision_uid": expected_parent_revision_uid,
        "reason": reason,
    }
    digest = payload_sha256(canonical_payload)

    # 1. Idempotency check BEFORE authority/CAS mutation so exact replay is safe
    existing_rev = conn.execute(
        "SELECT * FROM v2_decision_revisions WHERE idempotency_key = ?",
        (idempotency_key,),
    ).fetchone()
    if existing_rev is not None:
        if existing_rev["payload_sha256"] != digest:
            raise DecisionIdempotencyConflictError(
                f"Conflicting replay for decision idempotency_key={idempotency_key!r}"
            )
        hydrated = _hydrate_revision(existing_rev)
        hydrated["deduplicated"] = True
        return hydrated

    # 2. Fail-closed simulated authority check for privileged states
    approver_id: Optional[str] = None
    authority_scope: Optional[str] = None
    authority_mode = getattr(authority, "mode", "simulated_inert")
    if state in PRIVILEGED_DECISION_STATES:
        verified = authority.verify(
            action=f"decision.{state}",
            subject_ref=decision_key,
            receipt=authority_receipt,
        )
        assert verified is not None
        approver_id = verified.approver_id
        authority_scope = verified.authority_scope
    else:
        # Proposals / disputed entries cannot claim approver authority
        if authority_receipt is not None and state == "proposal":
            authority_mode = "proposal_only"

    # 3. Validate supersession target belongs to the same decision
    if supersedes_revision_uid is not None:
        prior = conn.execute(
            "SELECT decision_uid FROM v2_decision_revisions WHERE revision_uid = ?",
            (supersedes_revision_uid,),
        ).fetchone()
        if prior is None or prior["decision_uid"] != decision["decision_uid"]:
            raise DecisionSeamError(
                f"supersedes_revision_uid {supersedes_revision_uid!r} does not belong to {decision_key!r}"
            )

    # 4. CAS checks on expected_parent_revision_uid and expected_version
    current_active = decision["active_revision_uid"]
    current_version = int(decision["version"])
    if expected_parent_revision_uid is not None and current_active != expected_parent_revision_uid:
        raise DecisionCASConflictError(
            f"CAS conflict on {decision_key!r}: expected_parent_revision_uid={expected_parent_revision_uid!r}, "
            f"actual active_revision_uid={current_active!r}"
        )
    if expected_version is not None and current_version != expected_version:
        raise DecisionCASConflictError(
            f"CAS conflict on {decision_key!r}: expected_version={expected_version}, "
            f"actual version={current_version}"
        )

    max_rev_row = conn.execute(
        "SELECT COALESCE(MAX(revision_number), 0) AS max_rev FROM v2_decision_revisions WHERE decision_uid = ?",
        (decision["decision_uid"],),
    ).fetchone()
    next_rev_num = int(max_rev_row["max_rev"]) + 1
    revision_uid = new_uid("decision_revision")
    rec_utc = normalize_utc(recorded_at_utc) or utc_now()

    conn.execute(
        """
        INSERT INTO v2_decision_revisions (
            revision_uid, decision_uid, decision_key, revision_number,
            value_json, value_type, unit, state, approver_id, authority_scope,
            authority_mode, source_refs_json, effective_from_utc, effective_to_utc,
            recorded_at_utc, supersedes_revision_uid, expected_parent_revision_uid,
            idempotency_key, payload_sha256, reason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            revision_uid,
            decision["decision_uid"],
            decision_key,
            next_rev_num,
            canonical_json(value),
            value_type,
            unit,
            state,
            approver_id,
            authority_scope,
            authority_mode,
            canonical_json(refs),
            eff_from,
            eff_to,
            rec_utc,
            supersedes_revision_uid,
            expected_parent_revision_uid,
            idempotency_key,
            digest,
            reason,
        ),
    )

    # Update decision header with CAS on version
    new_active = current_active
    if state == "approved":
        new_active = revision_uid
    elif state == "revoked":
        new_active = None

    cur = conn.execute(
        """
        UPDATE v2_decisions
        SET active_revision_uid = ?,
            version = version + 1,
            updated_at_utc = ?
        WHERE decision_uid = ? AND version = ?
        """,
        (new_active, rec_utc, decision["decision_uid"], current_version),
    )
    if cur.rowcount == 0:
        raise DecisionCASConflictError(
            f"Concurrent modification detected on decision {decision_key!r}"
        )

    event_uid = new_uid("event")
    event_payload = {
        "decision_uid": decision["decision_uid"],
        "decision_key": decision_key,
        "revision_uid": revision_uid,
        "revision_number": next_rev_num,
        "state": state,
        "supersedes_revision_uid": supersedes_revision_uid,
        "effective_from_utc": eff_from,
        "recorded_at_utc": rec_utc,
        "authority_mode": authority_mode,
    }
    conn.execute(
        """
        INSERT INTO v2_events (
            event_uid, source_event_id, producer, entity_type, entity_uid,
            entity_revision, event_type, occurred_at_utc, ingested_at_utc,
            actor_id, actor_role, correlation_id, causation_id,
            schema_version, payload_json, payload_sha256
        ) VALUES (?, ?, 'v2_decision_seam', 'decision', ?, ?, ?, ?, ?, ?, ?, NULL, NULL, '1.0', ?, ?)
        """,
        (
            event_uid,
            f"decision-rev:{idempotency_key}",
            decision["decision_uid"],
            current_version + 1,
            f"decision.revision.{state}",
            rec_utc,
            rec_utc,
            approver_id or actor_id,
            "private_verifier" if state in PRIVILEGED_DECISION_STATES else actor_role,
            canonical_json(event_payload),
            payload_sha256(event_payload),
        ),
    )

    if enqueue_outbox:
        enqueue_outbox_event(
            conn,
            idempotency_key=f"outbox:dec:{idempotency_key}",
            topic=f"decision.revision.{state}",
            entity_type="decision",
            entity_uid=decision["decision_uid"],
            event_uid=event_uid,
            payload=event_payload,
            created_at_utc=rec_utc,
        )

    row = conn.execute(
        "SELECT * FROM v2_decision_revisions WHERE revision_uid = ?",
        (revision_uid,),
    ).fetchone()
    hydrated = _hydrate_revision(row)
    hydrated["deduplicated"] = False
    return hydrated


def get_decision(
    conn: sqlite3.Connection,
    decision_key: str,
    *,
    tenant_scope: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Fetch a decision register record (enforcing tenant_scope when provided)."""
    if tenant_scope is not None:
        row = conn.execute(
            "SELECT * FROM v2_decisions WHERE decision_key = ? AND tenant_scope = ?",
            (decision_key, tenant_scope),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM v2_decisions WHERE decision_key = ?",
            (decision_key,),
        ).fetchone()
    return dict(row) if row is not None else None


def list_decision_revisions(
    conn: sqlite3.Connection,
    decision_key: str,
) -> list[dict[str, Any]]:
    """Return all immutable revisions for decision_key ordered by revision_number."""
    rows = conn.execute(
        """
        SELECT * FROM v2_decision_revisions
        WHERE decision_key = ?
        ORDER BY revision_number ASC, revision_uid ASC
        """,
        (decision_key,),
    ).fetchall()
    return [_hydrate_revision(r) for r in rows]


def record_decision_impact(
    conn: sqlite3.Connection,
    *,
    decision_key: str,
    revision_uid: str,
    document_ref: str,
    expected_revision: Optional[str] = None,
    proposed_amendment: Optional[str] = None,
    recorded_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Record a document impact entry in the DEC-001 impact ledger seam."""
    rev = conn.execute(
        "SELECT decision_uid, decision_key FROM v2_decision_revisions WHERE revision_uid = ?",
        (revision_uid,),
    ).fetchone()
    if rev is None or rev["decision_key"] != decision_key:
        raise LookupError(
            f"Revision {revision_uid!r} not found for decision_key {decision_key!r}."
        )
    if not document_ref:
        raise DecisionSeamError("document_ref is required.")

    impact_uid = new_uid("decision_impact")
    now = normalize_utc(recorded_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_decision_impacts (
            impact_uid, decision_uid, decision_key, revision_uid, document_ref,
            expected_revision, proposed_amendment, reconciled_state,
            recorded_at_utc, reviewed_at_utc, reviewer_id, version
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending_review', ?, NULL, NULL, 1)
        """,
        (
            impact_uid,
            rev["decision_uid"],
            decision_key,
            revision_uid,
            document_ref,
            expected_revision,
            proposed_amendment,
            now,
        ),
    )
    row = conn.execute(
        "SELECT * FROM v2_decision_impacts WHERE impact_uid = ?",
        (impact_uid,),
    ).fetchone()
    return dict(row)


def update_impact_state(
    conn: sqlite3.Connection,
    *,
    impact_uid: str,
    reconciled_state: str,
    expected_version: int,
    reviewer_id: str,
    reviewed_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Update an impact ledger row's reconciliation state using optimistic CAS."""
    if reconciled_state not in DECISION_IMPACT_STATES:
        raise DecisionSeamError(f"Invalid reconciled_state: {reconciled_state!r}")
    now = normalize_utc(reviewed_at_utc) or utc_now()
    cur = conn.execute(
        """
        UPDATE v2_decision_impacts
        SET reconciled_state = ?,
            reviewer_id = ?,
            reviewed_at_utc = ?,
            version = version + 1
        WHERE impact_uid = ? AND version = ?
        """,
        (reconciled_state, reviewer_id, now, impact_uid, expected_version),
    )
    if cur.rowcount == 0:
        exists = conn.execute(
            "SELECT version FROM v2_decision_impacts WHERE impact_uid = ?",
            (impact_uid,),
        ).fetchone()
        if exists is None:
            raise LookupError(f"Impact {impact_uid!r} not found.")
        raise DecisionCASConflictError(
            f"CAS conflict on impact {impact_uid!r}: expected_version={expected_version}, "
            f"actual={exists['version']}"
        )
    row = conn.execute(
        "SELECT * FROM v2_decision_impacts WHERE impact_uid = ?",
        (impact_uid,),
    ).fetchone()
    return dict(row)


def list_decision_impacts(
    conn: sqlite3.Connection,
    decision_key: str,
) -> list[dict[str, Any]]:
    """List impact ledger entries for decision_key deterministically."""
    rows = conn.execute(
        """
        SELECT * FROM v2_decision_impacts
        WHERE decision_key = ?
        ORDER BY recorded_at_utc ASC, impact_uid ASC
        """,
        (decision_key,),
    ).fetchall()
    return [dict(r) for r in rows]
