"""
v2_records/ids.py — Opaque stable identifiers, canonical UTC formatting,
canonical payload hashing, and legacy numeric/string alias resolution.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Optional

ENTITY_PREFIXES: dict[str, str] = {
    "programme": "prg",
    "idea": "ide",
    "investigation": "inv",
    "contribution": "cnt",
    "project": "prj",
    "repository": "rep",
    "worktree": "wtr",
    "workstream": "wst",
    "brief_revision": "brv",
    "job_proposal": "job",
    "run": "run",
    "attempt": "att",
    "session": "ses",
    "machine": "mch",
    "resource_allocation": "alc",
    "result": "res",
    "decision": "dec",
    "decision_revision": "drv",
    "decision_impact": "dim",
    "publication": "pub",
    "deploy_link": "dpl",
    "event": "evt",
    "correction": "cor",
    "outbox": "obx",
}


def utc_now() -> str:
    """Return canonical ISO-8601 UTC timestamp with millisecond precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def normalize_utc(value: Optional[str | datetime]) -> Optional[str]:
    """Normalise a UTC timestamp to canonical ISO-8601 UTC ('...Z'), preserving None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    if not isinstance(value, str):
        raise ValueError(f"Expected UTC string or datetime, got {type(value).__name__}")
    text = value.strip()
    if not text:
        return None
    iso = text[:-1] + "+00:00" if text.endswith("Z") else text
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def new_uid(entity_type: str) -> str:
    """Generate a time-sortable opaque stable identifier (UUIDv7-style prefixed hex).

    Uses 48-bit millisecond UTC timestamp + 80 bits of cryptographic randomness
    via stdlib secrets, yielding globally unique, immutable, non-guessable IDs
    independent of slugs, paths, PIDs, or legacy numeric primary keys.
    """
    prefix = ENTITY_PREFIXES.get(entity_type)
    if prefix is None:
        raise ValueError(f"Unknown v2 entity_type: {entity_type!r}")
    ms = int(time.time() * 1000) & 0xFFFFFFFFFFFF
    rand_hex = secrets.token_hex(10)
    return f"{prefix}_{ms:012x}{rand_hex}"


def deterministic_legacy_uid(entity_type: str, legacy_table: str, legacy_id: Any) -> str:
    """Derive a deterministic opaque v2 UID for an existing legacy v1 row.

    Ensures idempotent backfill across repeated upgrades while preserving the
    opaque prefixed UID contract and never mutating the legacy identifier.
    """
    prefix = ENTITY_PREFIXES.get(entity_type)
    if prefix is None:
        raise ValueError(f"Unknown v2 entity_type: {entity_type!r}")
    digest = hashlib.sha256(
        f"rialu-v2-legacy:{entity_type}:{legacy_table}:{legacy_id}".encode("utf-8")
    ).hexdigest()[:24]
    return f"{prefix}_leg_{digest}"


def canonical_json(obj: Any) -> str:
    """Deterministic UTF-8 JSON serialisation for checksums and replay checks."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_sha256(obj: Any) -> str:
    """Return 'sha256:<hex>' over canonical JSON representation of obj."""
    raw = canonical_json(obj).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def encode_cursor(sort_ts: str, uid: str) -> str:
    """Encode an opaque deterministic pagination cursor."""
    raw = canonical_json({"t": sort_ts, "u": uid}).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str) -> tuple[str, str]:
    """Decode an opaque pagination cursor into (sort_ts, uid)."""
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("t"), str) or not isinstance(parsed.get("u"), str):
            raise ValueError("malformed cursor payload")
        return parsed["t"], parsed["u"]
    except Exception as exc:
        raise ValueError(f"Invalid pagination cursor: {cursor!r}") from exc


def register_alias(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    entity_id: str,
    alias_kind: str,
    alias_value: str,
    valid_from_utc: Optional[str] = None,
    valid_to_utc: Optional[str] = None,
) -> None:
    """Idempotently link a legacy identifier or alias to a stable v2 UID."""
    vf = normalize_utc(valid_from_utc) or "1970-01-01T00:00:00.000Z"
    vt = normalize_utc(valid_to_utc)
    conn.execute(
        """
        INSERT OR IGNORE INTO v2_entity_aliases
            (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (entity_type, entity_id, alias_kind, str(alias_value), vf, vt),
    )


def resolve_alias(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    alias_kind: str,
    alias_value: Any,
    at_utc: Optional[str] = None,
) -> Optional[str]:
    """Resolve an opaque v2 entity UID from a legacy ID or alias."""
    val = str(alias_value)
    if at_utc is None:
        row = conn.execute(
            """
            SELECT entity_id FROM v2_entity_aliases
            WHERE entity_type = ? AND alias_kind = ? AND alias_value = ?
              AND valid_to_utc IS NULL
            ORDER BY valid_from_utc DESC LIMIT 1
            """,
            (entity_type, alias_kind, val),
        ).fetchone()
        if row is not None:
            return str(row["entity_id"])
        row = conn.execute(
            """
            SELECT entity_id FROM v2_entity_aliases
            WHERE entity_type = ? AND alias_kind = ? AND alias_value = ?
            ORDER BY valid_from_utc DESC LIMIT 1
            """,
            (entity_type, alias_kind, val),
        ).fetchone()
        return str(row["entity_id"]) if row is not None else None

    target = normalize_utc(at_utc)
    assert target is not None
    row = conn.execute(
        """
        SELECT entity_id FROM v2_entity_aliases
        WHERE entity_type = ? AND alias_kind = ? AND alias_value = ?
          AND valid_from_utc <= ?
          AND (valid_to_utc IS NULL OR ? < valid_to_utc)
        ORDER BY valid_from_utc DESC LIMIT 1
        """,
        (entity_type, alias_kind, val, target, target),
    ).fetchone()
    return str(row["entity_id"]) if row is not None else None
