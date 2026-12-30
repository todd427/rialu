"""
slugs.py — Single canonical ASCII slug helper, shared canonical UTC temporal
normalisation, and dated project slug history resolver.

Implements the RIALU-001 (A-01c) unified slug helper and RIALU-001-R2 canonical
temporal alias integrity rules without altering existing legacy project slugs
or wiring external HTTP/MCP rename endpoints (deferred to RIALU-003/004).
"""

from __future__ import annotations

import re
import secrets
import sqlite3
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterator, Optional

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SLUG_MAX = 64

_ISO_TS_RE = re.compile(
    r"^(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})"
    r"[T ]"
    r"(?P<hour>\d{2}):(?P<minute>\d{2}):(?P<second>\d{2})"
    r"(?:\.(?P<frac>\d{1,9}))?"
    r"(?P<tz>[Zz]|[+-]\d{2}:\d{2}(?::\d{2})?|[+-]\d{4})?$",
    re.ASCII,
)

_DATETIME_MAX_UTC = datetime.max.replace(tzinfo=timezone.utc)

_NO_DECOMPOSITION = {
    "ł": "l",
    "ø": "o",
    "đ": "d",
    "ð": "d",
    "þ": "th",
    "ß": "ss",
    "æ": "ae",
    "œ": "oe",
}


class SlugError(ValueError):
    """Base error for slug validation, collision, or temporal ambiguity."""


class SlugCollisionError(SlugError):
    """Raised when an explicit slug is already held by another project or overlaps its interval."""

    def __init__(self, slug: str, holder_id: int, holder_name: str, detail: Optional[str] = None):
        self.slug = slug
        self.holder_id = holder_id
        self.holder_name = holder_name
        msg = f"slug '{slug}' is held by project {holder_id} ({holder_name})"
        if detail:
            msg = f"{msg}: {detail}"
        super().__init__(msg)


class SlugAmbiguityError(SlugError):
    """Raised when slug history has overlapping active, historical, or duplicate intervals."""

    def __init__(self, slug: str, candidate_project_ids: list[int], at: Optional[str] = None):
        self.slug = slug
        self.candidate_project_ids = candidate_project_ids
        self.at = at
        at_msg = f" at {at}" if at is not None else " (current/history)"
        super().__init__(
            f"ambiguous slug '{slug}'{at_msg}: matched/overlapping projects {candidate_project_ids}"
        )


class SlugHistoryCorruptionError(SlugError):
    """Raised when project_slug_history contains malformed timestamps or inverted intervals."""

    def __init__(self, slug: str, detail: str):
        self.slug = slug
        self.detail = detail
        super().__init__(f"corrupted slug history for '{slug}': {detail}")


# ── Shared Canonical UTC Parsing, Normalisation & Interval Semantics ─────────


def parse_utc(value: Optional[str | datetime]) -> Optional[datetime]:
    """Strictly parse SQLite UTC or ISO-8601 timestamp into a UTC-aware datetime.

    - Preserves None (unknown/open endpoint; never guesses current time).
    - Rejects empty/whitespace strings, date-only strings, invalid calendar
      dates, non-zero sub-microsecond truncation, and non-(str, datetime) types
      with ValueError.
    - Converts timezone-aware datetimes and offset strings (+02:00, -05:00,
      +0000, Z, z) losslessly to UTC.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if not isinstance(value, str):
        raise ValueError(f"Expected UTC string or datetime, got {type(value).__name__}")
    text = value.strip()
    if not text:
        raise ValueError("Empty UTC timestamp string; pass None for an unknown or open timestamp")
    match = _ISO_TS_RE.match(text)
    if match is None:
        raise ValueError(f"Malformed UTC timestamp: {value!r}")

    frac = match.group("frac")
    if frac is not None and len(frac) > 6:
        if frac[6:] != "0" * (len(frac) - 6):
            raise ValueError(
                f"Timestamp exceeds microsecond precision and cannot be represented losslessly: {value!r}"
            )
        frac = frac[:6]

    tz = match.group("tz") or "+00:00"
    if tz in ("Z", "z"):
        tz = "+00:00"

    iso_core = (
        f"{match.group('year')}-{match.group('month')}-{match.group('day')}"
        f"T{match.group('hour')}:{match.group('minute')}:{match.group('second')}"
    )
    if frac is not None:
        iso_core = f"{iso_core}.{frac.ljust(6, '0')}"

    try:
        dt = datetime.fromisoformat(f"{iso_core}{tz}")
    except ValueError as exc:
        raise ValueError(f"Malformed UTC timestamp: {value!r}") from exc

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_canonical_utc(dt: datetime) -> str:
    """Format a UTC datetime in canonical ISO-8601 UTC ('...Z') without precision loss.

    Whole-second and millisecond instants format as 'YYYY-MM-DDTHH:MM:SS.mmmZ'
    (preserving RIALU-001 canonical representation); instants with non-zero
    microseconds format as 'YYYY-MM-DDTHH:MM:SS.ffffffZ' so distinct
    microsecond boundaries never collide.
    """
    utc_dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    if utc_dt.microsecond % 1000 == 0:
        return utc_dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc_dt.microsecond // 1000:03d}Z"
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def normalize_utc(value: Optional[str | datetime]) -> Optional[str]:
    """Normalise a UTC timestamp to canonical ISO-8601 UTC ('...Z'), preserving None."""
    dt = parse_utc(value)
    if dt is None:
        return None
    return format_canonical_utc(dt)


def utc_now() -> str:
    """Return canonical ISO-8601 UTC timestamp with millisecond precision."""
    now = datetime.now(timezone.utc)
    floored = now.replace(microsecond=(now.microsecond // 1000) * 1000)
    return format_canonical_utc(floored)


def format_sqlite_utc(dt: Optional[str | datetime] = None) -> str:
    """Format a UTC datetime in SQLite datetime('now') compatible form."""
    now = parse_utc(dt) if dt is not None else datetime.now(timezone.utc)
    assert now is not None
    return now.strftime("%Y-%m-%d %H:%M:%S")


def intervals_overlap(
    a_from: datetime,
    a_to: Optional[datetime],
    b_from: datetime,
    b_to: Optional[datetime],
) -> bool:
    """Return True iff half-open intervals [a_from, a_to) and [b_from, b_to) intersect."""
    return (a_to is None or b_from < a_to) and (b_to is None or a_from < b_to)


def instant_in_interval(
    instant: datetime,
    valid_from: datetime,
    valid_to: Optional[datetime],
) -> bool:
    """Return True iff instant falls within half-open interval [valid_from, valid_to)."""
    return valid_from <= instant and (valid_to is None or instant < valid_to)


@contextmanager
def atomic_write_savepoint(conn: sqlite3.Connection, prefix: str) -> Iterator[None]:
    """Acquire an immediate write lock when starting a transaction and guard writes with a savepoint.

    - Serializes concurrent writers via BEGIN IMMEDIATE before conflict checks
      when the connection is not yet in a transaction.
    - Rolls back partial writes to the savepoint on any exception while
      preserving caller-managed outer transaction commit/rollback semantics.
    """
    started_autocommit_txn = False
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
        if conn.isolation_level is None:
            started_autocommit_txn = True

    sp = f"{prefix}_{secrets.token_hex(4)}"
    conn.execute(f"SAVEPOINT {sp}")
    try:
        yield
        conn.execute(f"RELEASE SAVEPOINT {sp}")
    except Exception:
        try:
            conn.execute(f"ROLLBACK TO SAVEPOINT {sp}")
            conn.execute(f"RELEASE SAVEPOINT {sp}")
        finally:
            if started_autocommit_txn and conn.in_transaction:
                conn.execute("ROLLBACK")
        raise
    else:
        if started_autocommit_txn and conn.in_transaction:
            conn.execute("COMMIT")


# ── Slug Validation & Derivation ─────────────────────────────────────────────


def slugify(name: str) -> str:
    """Convert an arbitrary project name to a canonical lowercase ASCII slug.

    Folds diacritics via NFKD decomposition (dropping combining marks), maps
    Latin letters that NFKD does not decompose (e.g. Polish ł -> l), drops
    remaining non-ASCII characters, normalises separators to single hyphens,
    and enforces SLUG_MAX while guaranteeing the output either satisfies
    validate_slug() or is the empty string.
    """
    if not isinstance(name, str):
        return ""
    lowered = name.lower().strip()
    mapped = "".join(_NO_DECOMPOSITION.get(ch, ch) for ch in lowered)
    decomposed = unicodedata.normalize("NFKD", mapped)
    without_marks = "".join(
        ch for ch in decomposed if not unicodedata.combining(ch)
    )
    ascii_only = without_marks.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-z0-9\s_-]", "", ascii_only)
    collapsed = re.sub(r"[\s_-]+", "-", cleaned).strip("-")
    if len(collapsed) > SLUG_MAX:
        collapsed = collapsed[:SLUG_MAX].rstrip("-")
    return collapsed


def validate_slug(slug: str) -> Optional[str]:
    """Return None if slug is acceptable, else a plain sentence explaining why."""
    if not isinstance(slug, str) or not slug:
        return "Slug must be a non-empty lower-case ASCII string."
    if len(slug) > SLUG_MAX:
        return f"Slug must be at most {SLUG_MAX} characters long."
    if not slug.isascii():
        return "Slug must contain only lower-case ASCII letters, digits, and single hyphens."
    if slug != slug.lower():
        return "Slug must be lower-case ASCII letters, digits, and single hyphens."
    if "_" in slug:
        return "Slug must use hyphens instead of underscores."
    if slug.startswith("-") or slug.endswith("-") or "--" in slug:
        return "Slug must not start or end with a hyphen or contain consecutive hyphens."
    if not SLUG_RE.match(slug):
        return "Slug must contain only lower-case ASCII letters, digits, and single hyphens."
    return None


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


@dataclass(frozen=True)
class _ParsedSlugRow:
    row_id: int
    project_id: int
    slug: str
    raw_from: str
    raw_to: Optional[str]
    from_dt: datetime
    to_dt: Optional[datetime]


def _load_and_validate_slug_rows(
    conn: sqlite3.Connection,
    slug: str,
    *,
    at_label: Optional[str] = None,
) -> list[_ParsedSlugRow]:
    """Load, strictly parse, and verify pairwise disjointness of all history rows for a slug.

    Duplicate-row policy: multiple overlapping rows even for the SAME project_id
    are rejected with SlugAmbiguityError rather than silently collapsed, because
    conflicting or duplicate intervals mask split-brain history boundaries.
    """
    raw_rows = conn.execute(
        """
        SELECT id, project_id, slug, from_ts, to_ts
        FROM project_slug_history
        WHERE slug = ?
        ORDER BY id ASC
        """,
        (slug,),
    ).fetchall()

    parsed: list[_ParsedSlugRow] = []
    for row in raw_rows:
        try:
            from_dt = parse_utc(row["from_ts"])
        except ValueError as exc:
            raise SlugHistoryCorruptionError(
                slug, f"row {row['id']} has malformed from_ts {row['from_ts']!r}"
            ) from exc
        if from_dt is None:
            raise SlugHistoryCorruptionError(slug, f"row {row['id']} has NULL from_ts")

        if row["to_ts"] is None:
            to_dt = None
        else:
            try:
                to_dt = parse_utc(row["to_ts"])
            except ValueError as exc:
                raise SlugHistoryCorruptionError(
                    slug, f"row {row['id']} has malformed to_ts {row['to_ts']!r}"
                ) from exc
            if to_dt is None:
                raise SlugHistoryCorruptionError(slug, f"row {row['id']} has invalid to_ts")
            if to_dt <= from_dt:
                raise SlugHistoryCorruptionError(
                    slug,
                    f"row {row['id']} has non-positive interval [{row['from_ts']!r}, {row['to_ts']!r})",
                )

        parsed.append(
            _ParsedSlugRow(
                row_id=int(row["id"]),
                project_id=int(row["project_id"]),
                slug=str(row["slug"]),
                raw_from=str(row["from_ts"]),
                raw_to=str(row["to_ts"]) if row["to_ts"] is not None else None,
                from_dt=from_dt,
                to_dt=to_dt,
            )
        )

    parsed.sort(key=lambda r: (r.from_dt, r.to_dt or _DATETIME_MAX_UTC, r.row_id))

    for i in range(1, len(parsed)):
        prev = parsed[i - 1]
        curr = parsed[i]
        if intervals_overlap(prev.from_dt, prev.to_dt, curr.from_dt, curr.to_dt):
            raise SlugAmbiguityError(
                slug,
                [prev.project_id, curr.project_id],
                at=at_label,
            )

    return parsed


def backfill_project_slug_history(conn: sqlite3.Connection) -> int:
    """Idempotently seed project_slug_history for any v1 project lacking history.

    Never alters existing rows in projects (legacy slugs are preserved verbatim).
    Returns the number of history rows inserted.
    """
    if not _table_exists(conn, "project_slug_history") or not _table_exists(conn, "projects"):
        return 0
    rows = conn.execute(
        """
        SELECT p.id, p.slug, p.created_at
        FROM projects p
        WHERE NOT EXISTS (
            SELECT 1 FROM project_slug_history h WHERE h.project_id = p.id
        )
        ORDER BY p.id ASC
        """
    ).fetchall()
    inserted = 0
    for row in rows:
        from_ts = normalize_utc(row["created_at"]) if row["created_at"] else utc_now()
        conn.execute(
            """
            INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
            VALUES (?, ?, ?, NULL)
            """,
            (row["id"], row["slug"], from_ts),
        )
        inserted += 1
    return inserted


def project_for_slug(
    conn: sqlite3.Connection,
    slug: Optional[str],
    at: Optional[str | datetime] = None,
    *,
    now: Optional[str | datetime] = None,
) -> Optional[int]:
    """Resolve a project_id for a slug currently (at=None) or at a UTC instant.

    Temporal semantics use half-open intervals [from_ts, to_ts) compared strictly
    as parsed UTC datetimes (never lexical comparison on mixed time strings).

    - Current lookup (at=None) resolves only an interval active at `now`
      (defaulting to current UTC). Closed/expired and future-dated intervals
      yield None (never falling back to an expired holder).
    - Raises SlugAmbiguityError if overlapping intervals exist (including
      duplicate overlapping rows for the same project).
    - Raises SlugHistoryCorruptionError if stored rows have malformed timestamps
      or inverted/zero-width intervals.
    """
    if not slug:
        return None

    has_history = _table_exists(conn, "project_slug_history")

    if at is None:
        now_dt = parse_utc(now) if now is not None else datetime.now(timezone.utc)
        assert now_dt is not None
        if has_history:
            rows = _load_and_validate_slug_rows(conn, slug, at_label=None)
            if rows:
                matches = [r for r in rows if instant_in_interval(now_dt, r.from_dt, r.to_dt)]
                if len(matches) > 1:
                    raise SlugAmbiguityError(slug, [m.project_id for m in matches], at=None)
                if len(matches) == 1:
                    return matches[0].project_id
                # History exists for this slug, and none is currently active (closed or future):
                # never fall back to outdated/unmatched rows.
                return None

        # Fallback to live projects table ONLY for v1-written projects with zero history rows
        row = conn.execute(
            "SELECT id FROM projects WHERE slug = ?",
            (slug,),
        ).fetchone()
        if row is None:
            return None
        pid = int(row["id"])
        if has_history:
            has_proj_hist = conn.execute(
                "SELECT 1 FROM project_slug_history WHERE project_id = ? LIMIT 1",
                (pid,),
            ).fetchone()
            if has_proj_hist is not None:
                return None
        return pid

    target_dt = parse_utc(at)
    assert target_dt is not None

    if not has_history:
        return None

    rows = _load_and_validate_slug_rows(conn, slug, at_label=str(at))
    matches = [r for r in rows if instant_in_interval(target_dt, r.from_dt, r.to_dt)]
    if len(matches) > 1:
        raise SlugAmbiguityError(slug, [m.project_id for m in matches], at=str(at))
    if len(matches) == 1:
        return matches[0].project_id
    return None


def derive_collision_safe_slug(
    conn: sqlite3.Connection,
    name: str,
    own_project_id: int,
    *,
    explicit_slug: Optional[str] = None,
) -> tuple[str, Optional[int]]:
    """Resolve a slug for a project without silently reassigning any existing holder.

    - When explicit_slug is provided, it is validated (never silently slugified)
      and any collision raises SlugCollisionError naming the current holder.
    - When explicit_slug is omitted, slugify(name) is derived; if empty it falls
      back to f'project-{own_project_id}'; if held by another project it returns
      (f'{base}-{own_project_id}', holder_id) while leaving the holder untouched.
    """
    if explicit_slug is not None:
        err = validate_slug(explicit_slug)
        if err is not None:
            raise SlugError(err)
        holder = conn.execute(
            "SELECT id, name FROM projects WHERE slug = ? AND id != ?",
            (explicit_slug, own_project_id),
        ).fetchone()
        if holder is not None:
            raise SlugCollisionError(explicit_slug, int(holder["id"]), str(holder["name"]))
        return explicit_slug, None

    base = slugify(name)
    if not base:
        candidate = f"project-{own_project_id}"
        return candidate, None

    holder = conn.execute(
        "SELECT id, name FROM projects WHERE slug = ? AND id != ?",
        (base, own_project_id),
    ).fetchone()
    if holder is None:
        return base, None

    suffix = f"-{own_project_id}"
    trimmed = base[: SLUG_MAX - len(suffix)].rstrip("-") or "project"
    return f"{trimmed}{suffix}", int(holder["id"])


def record_project_slug_rename(
    conn: sqlite3.Connection,
    project_id: int,
    new_slug: str,
    *,
    changed_at: Optional[str | datetime] = None,
) -> dict:
    """Validate and atomically record a project slug rename.

    - Refuses invalid slugs without passing them through slugify().
    - Strictly parses changed_at (never falls back to current time on invalid input).
    - Refuses current or temporal-interval collisions with SlugCollisionError.
    - No-op if the project already holds new_slug (writes zero history rows).
    - Uses one shared canonical UTC timestamp across project_slug_history,
      projects.updated_at, and v2_entity_aliases inside an atomic savepoint so
      any conflict or write failure rolls back completely preserving history.
    - Never touches projects.narrative_written_at or legacy numeric project IDs.
    """
    err = validate_slug(new_slug)
    if err is not None:
        raise SlugError(err)

    if changed_at is not None:
        ts_dt = parse_utc(changed_at)
        assert ts_dt is not None
        ts_str = format_canonical_utc(ts_dt)
    else:
        ts_str = utc_now()
        ts_dt = parse_utc(ts_str)
        assert ts_dt is not None

    with atomic_write_savepoint(conn, "sp_slug_rename"):
        project = conn.execute(
            "SELECT id, name, slug, created_at FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()
        if project is None:
            raise LookupError(f"Project {project_id} not found")

        old_slug = str(project["slug"])
        if old_slug == new_slug:
            return {"project_id": project_id, "slug": old_slug, "changed": False}

        holder = conn.execute(
            "SELECT id, name FROM projects WHERE slug = ? AND id != ?",
            (new_slug, project_id),
        ).fetchone()
        if holder is not None:
            raise SlugCollisionError(new_slug, int(holder["id"]), str(holder["name"]))

        if _table_exists(conn, "project_slug_history"):
            # Validate existing history integrity for both old and target slugs
            _load_and_validate_slug_rows(conn, old_slug, at_label=ts_str)
            target_rows = _load_and_validate_slug_rows(conn, new_slug, at_label=ts_str)

            # Check half-open interval overlap [ts_dt, +inf) against target slug history
            for existing in target_rows:
                if intervals_overlap(ts_dt, None, existing.from_dt, existing.to_dt):
                    h_row = conn.execute(
                        "SELECT name FROM projects WHERE id = ?",
                        (existing.project_id,),
                    ).fetchone()
                    h_name = str(h_row["name"]) if h_row is not None else "unknown"
                    raise SlugCollisionError(
                        new_slug,
                        existing.project_id,
                        h_name,
                        detail=(
                            f"requested start {ts_str} overlaps existing interval "
                            f"[{existing.raw_from}, {existing.raw_to})"
                        ),
                    )

            # Verify and close the project's single active history row
            open_rows = conn.execute(
                """
                SELECT id, slug, from_ts FROM project_slug_history
                WHERE project_id = ? AND to_ts IS NULL
                ORDER BY id ASC
                """,
                (project_id,),
            ).fetchall()
            if len(open_rows) > 1:
                raise SlugAmbiguityError(old_slug, [project_id] * len(open_rows), at=ts_str)

            if len(open_rows) == 0:
                if project["created_at"] is not None:
                    created_dt = parse_utc(project["created_at"])
                    assert created_dt is not None
                    if ts_dt <= created_dt:
                        raise SlugError(
                            f"Rename timestamp {ts_str} must be strictly after project created_at "
                            f"{format_canonical_utc(created_dt)}"
                        )
                    conn.execute(
                        """
                        INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
                        VALUES (?, ?, ?, ?)
                        """,
                        (project_id, old_slug, format_canonical_utc(created_dt), ts_str),
                    )
            else:
                open_row = open_rows[0]
                try:
                    open_from_dt = parse_utc(open_row["from_ts"])
                except ValueError as exc:
                    raise SlugHistoryCorruptionError(
                        old_slug, f"row {open_row['id']} has malformed from_ts {open_row['from_ts']!r}"
                    ) from exc
                assert open_from_dt is not None
                if ts_dt <= open_from_dt:
                    raise SlugError(
                        f"Rename timestamp {ts_str} must be strictly after active slug start "
                        f"{format_canonical_utc(open_from_dt)}"
                    )
                conn.execute(
                    "UPDATE project_slug_history SET to_ts = ? WHERE id = ?",
                    (ts_str, open_row["id"]),
                )

            conn.execute(
                """
                INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
                VALUES (?, ?, ?, NULL)
                """,
                (project_id, new_slug, ts_str),
            )

        conn.execute(
            "UPDATE projects SET slug = ?, updated_at = ? WHERE id = ?",
            (new_slug, ts_str, project_id),
        )

        # Keep v2_entity_aliases in sync atomically inside the same savepoint
        if _table_exists(conn, "v2_entity_aliases") and _table_exists(conn, "v2_projects"):
            v2p = conn.execute(
                "SELECT project_uid FROM v2_projects WHERE legacy_project_id = ?",
                (project_id,),
            ).fetchone()
            if v2p is not None:
                from v2_records.ids import close_alias, register_alias

                project_uid = str(v2p["project_uid"])
                close_alias(
                    conn,
                    entity_type="project",
                    entity_id=project_uid,
                    alias_kind="legacy_slug",
                    alias_value=old_slug,
                    valid_to_utc=ts_str,
                )
                register_alias(
                    conn,
                    entity_type="project",
                    entity_id=project_uid,
                    alias_kind="legacy_slug",
                    alias_value=new_slug,
                    valid_from_utc=ts_str,
                    valid_to_utc=None,
                )

    return {
        "project_id": project_id,
        "old_slug": old_slug,
        "slug": new_slug,
        "changed_at": ts_str,
        "changed": True,
    }
