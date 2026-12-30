"""
slugs.py — Single canonical ASCII slug helper and dated project slug history resolver.

Implements the RIALU-001 (A-01c) unified slug helper based on
docs/cc-brief-project-slug-edit.md without altering existing legacy project
slugs or wiring external HTTP/MCP rename endpoints (deferred to RIALU-003/004).
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from typing import Optional

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SLUG_MAX = 64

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
    """Raised when an explicit slug is already held by another project."""

    def __init__(self, slug: str, holder_id: int, holder_name: str):
        self.slug = slug
        self.holder_id = holder_id
        self.holder_name = holder_name
        super().__init__(
            f"slug '{slug}' is held by project {holder_id} ({holder_name})"
        )


class SlugAmbiguityError(SlugError):
    """Raised when slug history has overlapping active or dated holders."""

    def __init__(self, slug: str, candidate_project_ids: list[int], at: Optional[str] = None):
        self.slug = slug
        self.candidate_project_ids = candidate_project_ids
        self.at = at
        at_msg = f" at {at}" if at is not None else " (current)"
        super().__init__(
            f"ambiguous slug '{slug}'{at_msg}: matched projects {candidate_project_ids}"
        )


def parse_utc(value: Optional[str | datetime]) -> Optional[datetime]:
    """Parse SQLite datetime('now') or ISO-8601 UTC text into a UTC-aware datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_sqlite_utc(dt: Optional[datetime] = None) -> str:
    """Format a UTC datetime in SQLite datetime('now') compatible form."""
    now = parse_utc(dt) if dt is not None else datetime.now(timezone.utc)
    assert now is not None
    return now.strftime("%Y-%m-%d %H:%M:%S")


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
        from_ts = row["created_at"] or format_sqlite_utc()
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
) -> Optional[int]:
    """Resolve a project_id for a slug currently (at=None) or at a UTC instant.

    Temporal semantics use half-open intervals [from_ts, to_ts) compared as
    parsed UTC datetimes (handling both SQLite 'YYYY-MM-DD HH:MM:SS' and
    ISO-8601 'YYYY-MM-DDTHH:MM:SSZ' formats).

    Raises SlugAmbiguityError if multiple projects match the same instant or
    simultaneously hold an open history interval for the same slug.
    """
    if not slug:
        return None

    has_history = _table_exists(conn, "project_slug_history")

    if at is None:
        if has_history:
            rows = conn.execute(
                """
                SELECT project_id FROM project_slug_history
                WHERE slug = ? AND to_ts IS NULL
                ORDER BY id ASC
                """,
                (slug,),
            ).fetchall()
            distinct_ids = list(dict.fromkeys(int(r["project_id"]) for r in rows))
            if len(distinct_ids) > 1:
                raise SlugAmbiguityError(slug, distinct_ids, at=None)
            if len(distinct_ids) == 1:
                return distinct_ids[0]
        # Fallback to live projects table if no history row exists yet for a v1-written row
        row = conn.execute(
            "SELECT id FROM projects WHERE slug = ?",
            (slug,),
        ).fetchone()
        return int(row["id"]) if row else None

    target_dt = parse_utc(at)
    if target_dt is None:
        raise ValueError(f"Invalid UTC timestamp for slug resolution: {at!r}")

    if not has_history:
        return None

    rows = conn.execute(
        """
        SELECT id, project_id, from_ts, to_ts
        FROM project_slug_history
        WHERE slug = ?
        ORDER BY id ASC
        """,
        (slug,),
    ).fetchall()

    matched_ids: list[int] = []
    for row in rows:
        from_dt = parse_utc(row["from_ts"])
        to_dt = parse_utc(row["to_ts"]) if row["to_ts"] is not None else None
        if from_dt is None:
            continue
        if from_dt <= target_dt and (to_dt is None or target_dt < to_dt):
            pid = int(row["project_id"])
            if pid not in matched_ids:
                matched_ids.append(pid)

    if len(matched_ids) > 1:
        raise SlugAmbiguityError(slug, matched_ids, at=str(at))
    if len(matched_ids) == 1:
        return matched_ids[0]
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
    """Validate and record a project slug rename within the caller's transaction.

    - Refuses invalid slugs without passing them through slugify().
    - Refuses collisions with SlugCollisionError naming the current holder.
    - No-op if the project already holds new_slug (writes zero history rows).
    - Closes the active history row (to_ts = ts) and opens a new row (from_ts = ts).
    - Updates projects.slug and projects.updated_at without touching narrative_written_at.
    """
    err = validate_slug(new_slug)
    if err is not None:
        raise SlugError(err)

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

    ts = (
        format_sqlite_utc(parse_utc(changed_at))
        if changed_at is not None
        else format_sqlite_utc()
    )

    if _table_exists(conn, "project_slug_history"):
        # Ensure opening row exists before closing it
        open_row = conn.execute(
            """
            SELECT id FROM project_slug_history
            WHERE project_id = ? AND to_ts IS NULL
            ORDER BY id DESC LIMIT 1
            """,
            (project_id,),
        ).fetchone()
        if open_row is None:
            conn.execute(
                """
                INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
                VALUES (?, ?, ?, ?)
                """,
                (project_id, old_slug, project["created_at"] or ts, ts),
            )
        else:
            conn.execute(
                "UPDATE project_slug_history SET to_ts = ? WHERE project_id = ? AND to_ts IS NULL",
                (ts, project_id),
            )
        conn.execute(
            """
            INSERT INTO project_slug_history (project_id, slug, from_ts, to_ts)
            VALUES (?, ?, ?, NULL)
            """,
            (project_id, new_slug, ts),
        )

    conn.execute(
        "UPDATE projects SET slug = ?, updated_at = ? WHERE id = ?",
        (new_slug, ts, project_id),
    )

    # Keep v2_entity_aliases in sync if v2 tables are present
    if _table_exists(conn, "v2_entity_aliases") and _table_exists(conn, "v2_projects"):
        v2p = conn.execute(
            "SELECT project_uid FROM v2_projects WHERE legacy_project_id = ?",
            (project_id,),
        ).fetchone()
        if v2p is not None:
            ts_iso = parse_utc(ts).strftime("%Y-%m-%dT%H:%M:%SZ")  # type: ignore[union-attr]
            conn.execute(
                """
                UPDATE v2_entity_aliases
                SET valid_to_utc = ?
                WHERE entity_type = 'project'
                  AND entity_id = ?
                  AND alias_kind = 'legacy_slug'
                  AND alias_value = ?
                  AND valid_to_utc IS NULL
                """,
                (ts_iso, v2p["project_uid"], old_slug),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO v2_entity_aliases
                    (entity_type, entity_id, alias_kind, alias_value, valid_from_utc, valid_to_utc)
                VALUES ('project', ?, 'legacy_slug', ?, ?, NULL)
                """,
                (v2p["project_uid"], new_slug, ts_iso),
            )

    return {
        "project_id": project_id,
        "old_slug": old_slug,
        "slug": new_slug,
        "changed_at": ts,
        "changed": True,
    }
