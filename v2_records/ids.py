"""
v2_records/ids.py — Opaque stable identifiers, canonical UTC formatting,
canonical payload hashing, and unambiguous temporal legacy/alias resolution.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from slugs import (
    atomic_write_savepoint,
    format_canonical_utc,
    instant_in_interval,
    intervals_overlap,
    normalize_utc,
    parse_utc,
    utc_now,
)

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

_DATETIME_MAX_UTC = datetime.max.replace(tzinfo=timezone.utc)
_EPOCH_LOWER_BOUND_UTC = "1970-01-01T00:00:00.000Z"


class AliasError(ValueError):
    """Base error for alias validation, conflict, ambiguity, or history corruption."""


class AliasConflictError(AliasError):
    """Raised when writing/closing an alias would overlap an existing interval or conflict."""

    def __init__(
        self,
        *,
        entity_type: str,
        alias_kind: str,
        alias_value: str,
        detail: str,
        conflicting_entity_ids: Optional[list[str]] = None,
    ):
        self.entity_type = entity_type
        self.alias_kind = alias_kind
        self.alias_value = alias_value
        self.detail = detail
        self.conflicting_entity_ids = conflicting_entity_ids or []
        super().__init__(
            f"alias conflict for ({entity_type!r}, {alias_kind!r}, {alias_value!r}): {detail}"
        )


class AliasAmbiguityError(AliasError):
    """Raised when multiple alias rows overlap or simultaneously match an instant/current state."""

    def __init__(
        self,
        *,
        entity_type: str,
        alias_kind: str,
        alias_value: str,
        candidate_entity_ids: list[str],
        at_utc: Optional[str] = None,
    ):
        self.entity_type = entity_type
        self.alias_kind = alias_kind
        self.alias_value = alias_value
        self.candidate_entity_ids = candidate_entity_ids
        self.at_utc = at_utc
        at_msg = f" at {at_utc}" if at_utc is not None else " (current/history)"
        super().__init__(
            f"ambiguous alias ({entity_type!r}, {alias_kind!r}, {alias_value!r}){at_msg}: "
            f"overlapping/matched entities {candidate_entity_ids}"
        )


class AliasHistoryCorruptionError(AliasError):
    """Raised when v2_entity_aliases contains malformed timestamps or inverted intervals."""

    def __init__(
        self,
        *,
        entity_type: str,
        alias_kind: str,
        alias_value: str,
        detail: str,
    ):
        self.entity_type = entity_type
        self.alias_kind = alias_kind
        self.alias_value = alias_value
        self.detail = detail
        super().__init__(
            f"corrupted alias history for ({entity_type!r}, {alias_kind!r}, {alias_value!r}): {detail}"
        )


@dataclass(frozen=True)
class AliasResolution:
    """Structured temporal alias resolution result distinguishing all four lifecycle states.

    status values:
    - "active": matched a unique currently-active mapping (at_utc=None)
    - "historical": matched a unique mapping at explicit as-of instant (at_utc!=None)
    - "future": no mapping active at query instant, but at least one starts later
    - "expired": all mappings closed at or before query instant (never falls back)
    - "absent": no mapping exists for the alias (or query instant falls in a gap)
    """

    status: str
    entity_id: Optional[str]
    entity_type: str
    alias_kind: str
    alias_value: str
    valid_from_utc: Optional[str] = None
    valid_to_utc: Optional[str] = None
    at_utc: Optional[str] = None
    next_valid_from_utc: Optional[str] = None
    last_valid_to_utc: Optional[str] = None


@dataclass(frozen=True)
class _ParsedAliasRow:
    entity_id: str
    raw_from: str
    raw_to: Optional[str]
    from_dt: datetime
    to_dt: Optional[datetime]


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


def _load_and_validate_alias_rows(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    alias_kind: str,
    alias_value: str,
    at_utc: Optional[str] = None,
) -> list[_ParsedAliasRow]:
    """Load, strictly parse, and verify pairwise disjointness of all rows for an alias.

    Safe comparison adapter for preexisting mixed-format rows: every row is
    parsed into exact UTC datetimes without lexical string comparison and
    without mutating or silently collapsing historical records.

    Duplicate-row policy: overlapping rows even for the SAME entity_id raise
    AliasAmbiguityError rather than silently collapsing, because mixed-format
    duplicate keys or overlapping intervals contradict the unique validity
    boundary invariant and mask split-brain rename/closure hazards.
    """
    raw_rows = conn.execute(
        """
        SELECT entity_id, valid_from_utc, valid_to_utc
        FROM v2_entity_aliases
        WHERE entity_type = ? AND alias_kind = ? AND alias_value = ?
        """,
        (entity_type, alias_kind, alias_value),
    ).fetchall()

    parsed: list[_ParsedAliasRow] = []
    for row in raw_rows:
        try:
            from_dt = parse_utc(row["valid_from_utc"])
        except ValueError as exc:
            raise AliasHistoryCorruptionError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=alias_value,
                detail=f"malformed valid_from_utc {row['valid_from_utc']!r} for entity {row['entity_id']!r}",
            ) from exc
        if from_dt is None:
            raise AliasHistoryCorruptionError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=alias_value,
                detail=f"NULL valid_from_utc for entity {row['entity_id']!r}",
            )

        if row["valid_to_utc"] is None:
            to_dt = None
        else:
            try:
                to_dt = parse_utc(row["valid_to_utc"])
            except ValueError as exc:
                raise AliasHistoryCorruptionError(
                    entity_type=entity_type,
                    alias_kind=alias_kind,
                    alias_value=alias_value,
                    detail=f"malformed valid_to_utc {row['valid_to_utc']!r} for entity {row['entity_id']!r}",
                ) from exc
            if to_dt is None:
                raise AliasHistoryCorruptionError(
                    entity_type=entity_type,
                    alias_kind=alias_kind,
                    alias_value=alias_value,
                    detail=f"invalid valid_to_utc for entity {row['entity_id']!r}",
                )
            if to_dt <= from_dt:
                raise AliasHistoryCorruptionError(
                    entity_type=entity_type,
                    alias_kind=alias_kind,
                    alias_value=alias_value,
                    detail=(
                        f"non-positive interval [{row['valid_from_utc']!r}, {row['valid_to_utc']!r}) "
                        f"for entity {row['entity_id']!r}"
                    ),
                )

        parsed.append(
            _ParsedAliasRow(
                entity_id=str(row["entity_id"]),
                raw_from=str(row["valid_from_utc"]),
                raw_to=str(row["valid_to_utc"]) if row["valid_to_utc"] is not None else None,
                from_dt=from_dt,
                to_dt=to_dt,
            )
        )

    parsed.sort(key=lambda r: (r.from_dt, r.to_dt or _DATETIME_MAX_UTC, r.entity_id, r.raw_from))

    for i in range(1, len(parsed)):
        prev = parsed[i - 1]
        curr = parsed[i]
        if intervals_overlap(prev.from_dt, prev.to_dt, curr.from_dt, curr.to_dt):
            raise AliasAmbiguityError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=alias_value,
                candidate_entity_ids=[prev.entity_id, curr.entity_id],
                at_utc=at_utc,
            )

    return parsed


def register_alias(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    entity_id: str,
    alias_kind: str,
    alias_value: Any,
    valid_from_utc: Optional[str | datetime] = None,
    valid_to_utc: Optional[str | datetime] = None,
) -> None:
    """Transactionally validate and link a legacy identifier or alias to a stable v2 UID.

    - Normalises both endpoints via the shared canonical UTC representation.
    - Rejects malformed timestamps (ValueError) and non-positive intervals
      valid_to_utc <= valid_from_utc (AliasError).
    - Exact semantic retries (identical entity_id, parsed valid_from_utc, and
      parsed valid_to_utc, even across timezone/precision spellings) are
      idempotent no-ops writing zero duplicate rows.
    - Any overlapping interval (for a different entity or a different window on
      the same entity) raises AliasConflictError inside an immediate savepoint.
    """
    if not entity_type or not isinstance(entity_type, str):
        raise AliasError("entity_type must be a non-empty string")
    if not entity_id or not isinstance(entity_id, str):
        raise AliasError("entity_id must be a non-empty string")
    if not alias_kind or not isinstance(alias_kind, str):
        raise AliasError("alias_kind must be a non-empty string")
    if alias_value is None or str(alias_value) == "":
        raise AliasError("alias_value must be non-empty")
    val = str(alias_value)

    if valid_from_utc is None:
        vf_str = _EPOCH_LOWER_BOUND_UTC
        vf_dt = parse_utc(vf_str)
    else:
        vf_dt = parse_utc(valid_from_utc)
        assert vf_dt is not None
        vf_str = format_canonical_utc(vf_dt)
    assert vf_dt is not None

    if valid_to_utc is None:
        vt_dt = None
        vt_str = None
    else:
        vt_dt = parse_utc(valid_to_utc)
        assert vt_dt is not None
        vt_str = format_canonical_utc(vt_dt)
        if vt_dt <= vf_dt:
            raise AliasError(
                f"valid_to_utc ({vt_str}) must be strictly after valid_from_utc ({vf_str})"
            )

    with atomic_write_savepoint(conn, "sp_reg_alias"):
        rows = _load_and_validate_alias_rows(
            conn,
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
        )
        for existing in rows:
            if (
                existing.entity_id == entity_id
                and existing.from_dt == vf_dt
                and existing.to_dt == vt_dt
            ):
                return

        conflicts = [
            r for r in rows if intervals_overlap(vf_dt, vt_dt, r.from_dt, r.to_dt)
        ]
        if conflicts:
            raise AliasConflictError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                conflicting_entity_ids=[c.entity_id for c in conflicts],
                detail=(
                    f"interval [{vf_str}, {vt_str}) overlaps existing "
                    f"[{conflicts[0].raw_from}, {conflicts[0].raw_to}) "
                    f"held by {conflicts[0].entity_id!r}"
                ),
            )

        conn.execute(
            """
            INSERT INTO v2_entity_aliases
                (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (entity_type, entity_id, alias_kind, val, vf_str, vt_str),
        )


def close_alias(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    entity_id: str,
    alias_kind: str,
    alias_value: Any,
    valid_to_utc: str | datetime,
) -> bool:
    """Transactionally close an entity's active open alias interval at valid_to_utc.

    Returns True if an open row was closed, False if no open row existed for
    entity_id (including when already closed at the exact same instant).
    Raises AliasConflictError if valid_to_utc <= valid_from_utc or if another
    entity holds an open row, and raises AliasAmbiguityError /
    AliasHistoryCorruptionError on corrupt history.
    """
    if valid_to_utc is None:
        raise ValueError("valid_to_utc is required when closing an alias")
    vt_dt = parse_utc(valid_to_utc)
    assert vt_dt is not None
    vt_str = format_canonical_utc(vt_dt)
    val = str(alias_value)

    with atomic_write_savepoint(conn, "sp_close_alias"):
        rows = _load_and_validate_alias_rows(
            conn,
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
            at_utc=vt_str,
        )
        open_rows = [r for r in rows if r.to_dt is None]
        if len(open_rows) > 1:
            raise AliasAmbiguityError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                candidate_entity_ids=[r.entity_id for r in open_rows],
                at_utc=vt_str,
            )
        if not open_rows:
            return False

        active = open_rows[0]
        if active.entity_id != entity_id:
            raise AliasConflictError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                conflicting_entity_ids=[active.entity_id],
                detail=f"active alias is held by {active.entity_id!r}, not {entity_id!r}",
            )
        if vt_dt <= active.from_dt:
            raise AliasConflictError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                conflicting_entity_ids=[entity_id],
                detail=(
                    f"close timestamp {vt_str} must be strictly after valid_from_utc "
                    f"{format_canonical_utc(active.from_dt)}"
                ),
            )

        conn.execute(
            """
            UPDATE v2_entity_aliases
            SET valid_to_utc = ?
            WHERE entity_type = ?
              AND entity_id = ?
              AND alias_kind = ?
              AND alias_value = ?
              AND valid_from_utc = ?
              AND valid_to_utc IS NULL
            """,
            (vt_str, entity_type, entity_id, alias_kind, val, active.raw_from),
        )
        return True


def resolve_alias_detail(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    alias_kind: str,
    alias_value: Any,
    at_utc: Optional[str | datetime] = None,
    now_utc: Optional[str | datetime] = None,
) -> AliasResolution:
    """Resolve an alias with full temporal state classification (active/historical/future/expired/absent).

    - Uses exact parsed UTC datetime comparisons over half-open intervals [from, to).
    - Never falls back to an expired/closed mapping when at_utc is None.
    - Never resolves a future-dated mapping as currently active when at_utc is None.
    - Raises AliasAmbiguityError on any overlapping intervals (including same-entity duplicates).
    - Raises AliasHistoryCorruptionError on malformed timestamps or inverted intervals.
    """
    if alias_value is None:
        raise ValueError("alias_value must not be None")
    val = str(alias_value)

    if at_utc is not None:
        target_dt = parse_utc(at_utc)
        assert target_dt is not None
        target_str = format_canonical_utc(target_dt)
        rows = _load_and_validate_alias_rows(
            conn,
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
            at_utc=target_str,
        )
        matches = [r for r in rows if instant_in_interval(target_dt, r.from_dt, r.to_dt)]
        if len(matches) > 1:
            raise AliasAmbiguityError(
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                candidate_entity_ids=[m.entity_id for m in matches],
                at_utc=target_str,
            )
        if len(matches) == 1:
            m = matches[0]
            return AliasResolution(
                status="historical",
                entity_id=m.entity_id,
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                valid_from_utc=format_canonical_utc(m.from_dt),
                valid_to_utc=format_canonical_utc(m.to_dt) if m.to_dt is not None else None,
                at_utc=target_str,
            )

        if not rows:
            return AliasResolution(
                status="absent",
                entity_id=None,
                entity_type=entity_type,
                alias_kind=alias_kind,
                alias_value=val,
                at_utc=target_str,
            )

        future_rows = [r for r in rows if r.from_dt > target_dt]
        past_rows = [r for r in rows if r.to_dt is not None and r.to_dt <= target_dt]
        next_from = format_canonical_utc(future_rows[0].from_dt) if future_rows else None
        last_to = (
            format_canonical_utc(max(r.to_dt for r in past_rows if r.to_dt is not None))
            if past_rows
            else None
        )
        if future_rows and not past_rows:
            status = "future"
        elif past_rows and not future_rows:
            status = "expired"
        else:
            status = "absent"
        return AliasResolution(
            status=status,
            entity_id=None,
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
            at_utc=target_str,
            next_valid_from_utc=next_from,
            last_valid_to_utc=last_to,
        )

    # Current lookup (at_utc is None)
    now_dt = parse_utc(now_utc) if now_utc is not None else datetime.now(timezone.utc)
    assert now_dt is not None
    rows = _load_and_validate_alias_rows(
        conn,
        entity_type=entity_type,
        alias_kind=alias_kind,
        alias_value=val,
        at_utc=None,
    )
    matches = [r for r in rows if instant_in_interval(now_dt, r.from_dt, r.to_dt)]
    if len(matches) > 1:
        raise AliasAmbiguityError(
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
            candidate_entity_ids=[m.entity_id for m in matches],
            at_utc=None,
        )
    if len(matches) == 1:
        m = matches[0]
        return AliasResolution(
            status="active",
            entity_id=m.entity_id,
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
            valid_from_utc=format_canonical_utc(m.from_dt),
            valid_to_utc=format_canonical_utc(m.to_dt) if m.to_dt is not None else None,
            at_utc=None,
        )

    if not rows:
        return AliasResolution(
            status="absent",
            entity_id=None,
            entity_type=entity_type,
            alias_kind=alias_kind,
            alias_value=val,
            at_utc=None,
        )

    future_rows = [r for r in rows if r.from_dt > now_dt]
    past_rows = [r for r in rows if r.to_dt is not None and r.to_dt <= now_dt]
    next_from = format_canonical_utc(future_rows[0].from_dt) if future_rows else None
    last_to = (
        format_canonical_utc(max(r.to_dt for r in past_rows if r.to_dt is not None))
        if past_rows
        else None
    )
    if future_rows and not past_rows:
        status = "future"
    elif past_rows and not future_rows:
        status = "expired"
    else:
        status = "future" if future_rows else "absent"

    return AliasResolution(
        status=status,
        entity_id=None,
        entity_type=entity_type,
        alias_kind=alias_kind,
        alias_value=val,
        at_utc=None,
        next_valid_from_utc=next_from,
        last_valid_to_utc=last_to,
    )


def resolve_alias(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    alias_kind: str,
    alias_value: Any,
    at_utc: Optional[str | datetime] = None,
    now_utc: Optional[str | datetime] = None,
) -> Optional[str]:
    """Resolve an opaque v2 entity UID from a legacy ID or alias.

    Returns the unique matching entity_id if valid at the requested instant
    (or currently valid when at_utc is None), else None. Never silently falls
    back to expired aliases or resolves ambiguous/corrupted history.
    """
    return resolve_alias_detail(
        conn,
        entity_type=entity_type,
        alias_kind=alias_kind,
        alias_value=alias_value,
        at_utc=at_utc,
        now_utc=now_utc,
    ).entity_id
