"""
v2_records/outbox.py — Durable transactional outbox with idempotency,
secret-hygiene allowlist/denylist validation, retry tracking, and deterministic
cursor pagination. Written inside the caller's SQLite transaction; zero live
external calls.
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
    utc_now,
)

FORBIDDEN_SECRET_SUBSTRINGS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "private_key",
    "credential",
    "bearer",
    "jwt",
    "totp",
)

OUTBOX_STATUSES = frozenset({"pending", "delivered", "failed", "dead_letter"})


class OutboxError(ValueError):
    """Base error for outbox persistence."""


class SecretHygieneError(OutboxError):
    """Raised when an outbox payload contains forbidden secret-like keys."""


class OutboxConflictError(OutboxError):
    """Raised when an idempotency_key is reused with a different topic/entity/payload."""


def assert_secret_hygiene(payload: Any, *, path: str = "$") -> None:
    """Reject secret-bearing keys recursively before persisting to durable outbox."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            key_lower = str(key).lower()
            for forbidden in FORBIDDEN_SECRET_SUBSTRINGS:
                if forbidden in key_lower:
                    raise SecretHygieneError(
                        f"Forbidden secret-like key {key!r} at {path}.{key}; "
                        "secrets must never be written to v2_outbox_events."
                    )
            assert_secret_hygiene(value, path=f"{path}.{key}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_secret_hygiene(item, path=f"{path}[{idx}]")


def enqueue_outbox_event(
    conn: sqlite3.Connection,
    *,
    idempotency_key: str,
    topic: str,
    entity_type: str,
    entity_uid: str,
    payload: dict[str, Any],
    event_uid: Optional[str] = None,
    max_attempts: int = 5,
    created_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Insert a durable outbox record inside the caller's SQLite transaction.

    - Validates payload against secret-hygiene rules.
    - Deduplicates identical replays on idempotency_key (returns deduplicated=True).
    - Raises OutboxConflictError if idempotency_key is reused with different
      topic, entity_type, entity_uid, or payload content.
    """
    if not idempotency_key or not topic:
        raise OutboxError("idempotency_key and topic are required")
    if not isinstance(payload, dict):
        raise OutboxError("Outbox payload must be a JSON object (dict)")
    assert_secret_hygiene(payload)

    encoded = canonical_json(payload)
    digest = payload_sha256(
        {
            "topic": topic,
            "entity_type": entity_type,
            "entity_uid": entity_uid,
            "payload": payload,
        }
    )

    existing = conn.execute(
        "SELECT * FROM v2_outbox_events WHERE idempotency_key = ?",
        (idempotency_key,),
    ).fetchone()
    if existing is not None:
        if existing["payload_sha256"] != digest:
            raise OutboxConflictError(
                f"Conflicting outbox replay for idempotency_key={idempotency_key!r}: "
                f"existing={existing['payload_sha256']} incoming={digest}"
            )
        row_dict = dict(existing)
        row_dict["payload"] = json.loads(row_dict["payload_json"])
        row_dict["deduplicated"] = True
        return row_dict

    outbox_uid = new_uid("outbox")
    now = normalize_utc(created_at_utc) or utc_now()
    conn.execute(
        """
        INSERT INTO v2_outbox_events (
            outbox_uid, idempotency_key, topic, entity_type, entity_uid,
            event_uid, payload_json, payload_sha256, status, attempts,
            max_attempts, last_error, created_at_utc, next_attempt_at_utc, delivered_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', 0, ?, NULL, ?, ?, NULL)
        """,
        (
            outbox_uid,
            idempotency_key,
            topic,
            entity_type,
            entity_uid,
            event_uid,
            encoded,
            digest,
            int(max_attempts),
            now,
            now,
        ),
    )
    row = conn.execute(
        "SELECT * FROM v2_outbox_events WHERE outbox_uid = ?",
        (outbox_uid,),
    ).fetchone()
    row_dict = dict(row)
    row_dict["payload"] = payload
    row_dict["deduplicated"] = False
    return row_dict


def mark_outbox_delivered(
    conn: sqlite3.Connection,
    outbox_uid: str,
    *,
    delivered_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Mark an outbox event as delivered (idempotent if already delivered)."""
    row = conn.execute(
        "SELECT * FROM v2_outbox_events WHERE outbox_uid = ?",
        (outbox_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Outbox event {outbox_uid!r} not found")
    if row["status"] == "delivered":
        res = dict(row)
        res["payload"] = json.loads(res["payload_json"])
        return res
    now = normalize_utc(delivered_at_utc) or utc_now()
    conn.execute(
        """
        UPDATE v2_outbox_events
        SET status = 'delivered',
            attempts = attempts + 1,
            delivered_at_utc = ?,
            last_error = NULL
        WHERE outbox_uid = ?
        """,
        (now, outbox_uid),
    )
    updated = conn.execute(
        "SELECT * FROM v2_outbox_events WHERE outbox_uid = ?",
        (outbox_uid,),
    ).fetchone()
    res = dict(updated)
    res["payload"] = json.loads(res["payload_json"])
    return res


def mark_outbox_failed(
    conn: sqlite3.Connection,
    outbox_uid: str,
    *,
    error_message: str,
    next_attempt_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Record a failed delivery attempt; moves to dead_letter at max_attempts."""
    row = conn.execute(
        "SELECT * FROM v2_outbox_events WHERE outbox_uid = ?",
        (outbox_uid,),
    ).fetchone()
    if row is None:
        raise LookupError(f"Outbox event {outbox_uid!r} not found")
    if row["status"] == "delivered":
        raise OutboxError(f"Outbox event {outbox_uid!r} is already delivered")
    new_attempts = int(row["attempts"]) + 1
    new_status = "dead_letter" if new_attempts >= int(row["max_attempts"]) else "failed"
    next_at = None if new_status == "dead_letter" else (normalize_utc(next_attempt_at_utc) or utc_now())
    conn.execute(
        """
        UPDATE v2_outbox_events
        SET status = ?,
            attempts = ?,
            last_error = ?,
            next_attempt_at_utc = ?
        WHERE outbox_uid = ?
        """,
        (new_status, new_attempts, error_message, next_at, outbox_uid),
    )
    updated = conn.execute(
        "SELECT * FROM v2_outbox_events WHERE outbox_uid = ?",
        (outbox_uid,),
    ).fetchone()
    res = dict(updated)
    res["payload"] = json.loads(res["payload_json"])
    return res


def list_outbox_events(
    conn: sqlite3.Connection,
    *,
    status: Optional[str] = None,
    topic: Optional[str] = None,
    limit: int = 50,
    cursor: Optional[str] = None,
) -> dict[str, Any]:
    """Deterministic keyset-paginated listing of outbox records."""
    if limit < 1 or limit > 500:
        raise ValueError("limit must be between 1 and 500")
    clauses: list[str] = []
    params: list[Any] = []
    if status is not None:
        if status not in OUTBOX_STATUSES:
            raise ValueError(f"Invalid outbox status: {status!r}")
        clauses.append("status = ?")
        params.append(status)
    if topic is not None:
        clauses.append("topic = ?")
        params.append(topic)
    if cursor is not None:
        after_ts, after_uid = decode_cursor(cursor)
        clauses.append("(created_at_utc > ? OR (created_at_utc = ? AND outbox_uid > ?))")
        params.extend([after_ts, after_ts, after_uid])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"""
        SELECT * FROM v2_outbox_events
        {where}
        ORDER BY created_at_utc ASC, outbox_uid ASC
        LIMIT ?
        """,
        params + [limit + 1],
    ).fetchall()

    has_more = len(rows) > limit
    page_rows = rows[:limit]
    items = []
    for r in page_rows:
        d = dict(r)
        d["payload"] = json.loads(d["payload_json"])
        items.append(d)

    next_cursor = (
        encode_cursor(page_rows[-1]["created_at_utc"], page_rows[-1]["outbox_uid"])
        if has_more and page_rows
        else None
    )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}
