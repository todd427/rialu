"""
v2_records/schema.py — Additive v2 DDL, deterministic migration checksums,
explicit rollback plans, and idempotent v1->v2 backfill.

All new entity tables use the v2_* prefix (plus schema_migrations,
schema_migration_log, and project_slug_history) so zero v1 table names,
columns, rows, or legacy numeric IDs are mutated or collided with.
"""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional

from slugs import (
    SlugAmbiguityError,
    SlugHistoryCorruptionError,
    atomic_write_savepoint,
    backfill_project_slug_history,
    format_canonical_utc,
    format_sqlite_utc,
    intervals_overlap,
    parse_utc,
)
from v2_records.ids import (
    AliasAmbiguityError,
    AliasConflictError,
    AliasHistoryCorruptionError,
    deterministic_legacy_uid,
    normalize_utc,
    register_alias,
    utc_now,
)
from v2_records.transitions import normalize_legacy_project_status

_DATETIME_MAX_UTC = datetime.max.replace(tzinfo=timezone.utc)

V1_ACTIVE_TABLES: tuple[str, ...] = (
    "projects",
    "milestones",
    "sessions",
    "worklog",
    "budget",
    "api_registry",
    "api_project_map",
    "api_usage",
    "deployments_cache",
    "deploy_history",
    "machine_heartbeats",
    "agent_actions",
    "terminal_sessions",
    "milestone_review_log",
    "anthropic_usage",
    "agents",
    "decisions",
    "agent_events",
    "github_repos",
    "divergence_log",
    "project_spend",
    "briefs",
    "lifecycle_runs",
)

V1_BASELINE_VERSION = "v1_baseline_029"

LEDGER_DDL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version         TEXT PRIMARY KEY,
        description     TEXT NOT NULL,
        checksum        TEXT NOT NULL,
        applied_at_utc  TEXT NOT NULL,
        reversible_plan TEXT NOT NULL,
        status          TEXT NOT NULL DEFAULT 'applied'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS schema_migration_log (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        version         TEXT NOT NULL,
        action          TEXT NOT NULL,
        checksum        TEXT NOT NULL,
        occurred_at_utc TEXT NOT NULL,
        actor           TEXT NOT NULL DEFAULT 'system',
        detail          TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_schema_migration_log_ver ON schema_migration_log(version, id)",
)


@dataclass(frozen=True)
class VersionedMigration:
    """Immutable definition of one additive v2 migration with rollback SQL."""

    version: str
    description: str
    up_sql: tuple[str, ...]
    down_sql: tuple[str, ...]
    reversible_plan: str
    post_up_hook: Optional[Callable[[sqlite3.Connection], dict]] = None
    post_up_hook_tag: str = ""

    @property
    def checksum(self) -> str:
        """Deterministic SHA-256 checksum over version, DDL, rollback SQL, and hook tag."""
        h = hashlib.sha256()
        h.update(self.version.encode("utf-8"))
        h.update(b"\x00UP\x00")
        for stmt in self.up_sql:
            h.update(" ".join(stmt.split()).encode("utf-8"))
            h.update(b"\n")
        h.update(b"\x00DOWN\x00")
        for stmt in self.down_sql:
            h.update(" ".join(stmt.split()).encode("utf-8"))
            h.update(b"\n")
        h.update(b"\x00HOOK\x00")
        h.update(self.post_up_hook_tag.encode("utf-8"))
        return "sha256:" + h.hexdigest()


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


@dataclass(frozen=True)
class _ValidatedSlugInterval:
    slug: str
    raw_from: str
    raw_to: Optional[str]
    from_dt: datetime
    to_dt: Optional[datetime]
    owner_key: str


def _parse_and_validate_global_slug_history(
    conn: sqlite3.Connection,
    slug: str,
) -> list[_ValidatedSlugInterval]:
    """Strictly parse and verify pairwise disjointness of all project_slug_history rows for a slug."""
    raw_rows = conn.execute(
        """
        SELECT id, project_id, slug, from_ts, to_ts
        FROM project_slug_history
        WHERE slug = ?
        ORDER BY id ASC
        """,
        (slug,),
    ).fetchall()

    parsed: list[tuple[int, _ValidatedSlugInterval]] = []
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
            if to_dt is None or to_dt <= from_dt:
                raise SlugHistoryCorruptionError(
                    slug,
                    f"row {row['id']} has non-positive interval [{row['from_ts']!r}, {row['to_ts']!r})",
                )

        parsed.append(
            (
                int(row["id"]),
                _ValidatedSlugInterval(
                    slug=str(row["slug"]),
                    raw_from=str(row["from_ts"]),
                    raw_to=str(row["to_ts"]) if row["to_ts"] is not None else None,
                    from_dt=from_dt,
                    to_dt=to_dt,
                    owner_key=str(int(row["project_id"])),
                ),
            )
        )

    parsed.sort(key=lambda item: (item[1].from_dt, item[1].to_dt or _DATETIME_MAX_UTC, item[0]))
    intervals = [item[1] for item in parsed]
    for i in range(1, len(intervals)):
        prev = intervals[i - 1]
        curr = intervals[i]
        if intervals_overlap(prev.from_dt, prev.to_dt, curr.from_dt, curr.to_dt):
            raise SlugAmbiguityError(slug, [int(prev.owner_key), int(curr.owner_key)])
    return intervals


def _parse_and_validate_global_legacy_slug_aliases(
    conn: sqlite3.Connection,
    slug: str,
) -> list[_ValidatedSlugInterval]:
    """Strictly parse and verify pairwise disjointness of all project legacy_slug alias rows for a slug."""
    raw_rows = conn.execute(
        """
        SELECT entity_id, alias_value, valid_from_utc, valid_to_utc
        FROM v2_entity_aliases
        WHERE entity_type = 'project' AND alias_kind = 'legacy_slug' AND alias_value = ?
        """,
        (slug,),
    ).fetchall()

    intervals: list[_ValidatedSlugInterval] = []
    for row in raw_rows:
        try:
            from_dt = parse_utc(row["valid_from_utc"])
        except ValueError as exc:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=slug,
                detail=f"malformed valid_from_utc {row['valid_from_utc']!r} for entity {row['entity_id']!r}",
            ) from exc
        if from_dt is None:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=slug,
                detail=f"NULL valid_from_utc for entity {row['entity_id']!r}",
            )

        if row["valid_to_utc"] is None:
            to_dt = None
        else:
            try:
                to_dt = parse_utc(row["valid_to_utc"])
            except ValueError as exc:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=slug,
                    detail=f"malformed valid_to_utc {row['valid_to_utc']!r} for entity {row['entity_id']!r}",
                ) from exc
            if to_dt is None or to_dt <= from_dt:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=slug,
                    detail=(
                        f"non-positive interval [{row['valid_from_utc']!r}, {row['valid_to_utc']!r}) "
                        f"for entity {row['entity_id']!r}"
                    ),
                )

        intervals.append(
            _ValidatedSlugInterval(
                slug=str(row["alias_value"]),
                raw_from=str(row["valid_from_utc"]),
                raw_to=str(row["valid_to_utc"]) if row["valid_to_utc"] is not None else None,
                from_dt=from_dt,
                to_dt=to_dt,
                owner_key=str(row["entity_id"]),
            )
        )

    intervals.sort(key=lambda r: (r.from_dt, r.to_dt or _DATETIME_MAX_UTC, r.owner_key, r.raw_from))
    for i in range(1, len(intervals)):
        prev = intervals[i - 1]
        curr = intervals[i]
        if intervals_overlap(prev.from_dt, prev.to_dt, curr.from_dt, curr.to_dt):
            raise AliasAmbiguityError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=slug,
                candidate_entity_ids=[prev.owner_key, curr.owner_key],
            )
    return intervals


def _validate_and_sync_project_legacy_slugs(
    conn: sqlite3.Connection,
    *,
    legacy_id: int,
    project_uid: str,
    current_slug: str,
    created_dt: datetime,
    created_utc: str,
    has_created_at: bool,
    has_slug_history: bool,
) -> bool:
    """Validate project slug/alias timelines and register initial legacy_slug only when genuinely absent.

    Returns True iff an initial legacy_slug alias was registered via register_alias();
    returns False when existing valid authoritative history was validated and retained.
    Fails closed without rewriting historic rows or inferring missing intervals on any
    corruption, ambiguity, conflict, gap, or divergence from projects / project_slug_history.
    """
    if not isinstance(current_slug, str) or not current_slug:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=str(current_slug),
            detail=f"legacy project {legacy_id} has empty slug",
        )

    proj_hist: list[_ValidatedSlugInterval] = []
    if has_slug_history:
        raw_hist = conn.execute(
            """
            SELECT id, project_id, slug, from_ts, to_ts
            FROM project_slug_history
            WHERE project_id = ?
            ORDER BY id ASC
            """,
            (legacy_id,),
        ).fetchall()
        if not raw_hist:
            raise SlugHistoryCorruptionError(
                current_slug, f"project {legacy_id} has no rows in project_slug_history"
            )

        parsed_hist: list[tuple[int, _ValidatedSlugInterval]] = []
        for hrow in raw_hist:
            hslug = str(hrow["slug"]) if hrow["slug"] is not None else ""
            if not hslug:
                raise SlugHistoryCorruptionError(
                    current_slug, f"row {hrow['id']} for project {legacy_id} has empty slug"
                )
            try:
                from_dt = parse_utc(hrow["from_ts"])
            except ValueError as exc:
                raise SlugHistoryCorruptionError(
                    hslug, f"row {hrow['id']} has malformed from_ts {hrow['from_ts']!r}"
                ) from exc
            if from_dt is None:
                raise SlugHistoryCorruptionError(hslug, f"row {hrow['id']} has NULL from_ts")

            if hrow["to_ts"] is None:
                to_dt = None
            else:
                try:
                    to_dt = parse_utc(hrow["to_ts"])
                except ValueError as exc:
                    raise SlugHistoryCorruptionError(
                        hslug, f"row {hrow['id']} has malformed to_ts {hrow['to_ts']!r}"
                    ) from exc
                if to_dt is None or to_dt <= from_dt:
                    raise SlugHistoryCorruptionError(
                        hslug,
                        f"row {hrow['id']} has non-positive interval [{hrow['from_ts']!r}, {hrow['to_ts']!r})",
                    )

            parsed_hist.append(
                (
                    int(hrow["id"]),
                    _ValidatedSlugInterval(
                        slug=hslug,
                        raw_from=str(hrow["from_ts"]),
                        raw_to=str(hrow["to_ts"]) if hrow["to_ts"] is not None else None,
                        from_dt=from_dt,
                        to_dt=to_dt,
                        owner_key=str(legacy_id),
                    ),
                )
            )

        parsed_hist.sort(key=lambda item: (item[1].from_dt, item[1].to_dt or _DATETIME_MAX_UTC, item[0]))
        proj_hist = [item[1] for item in parsed_hist]

        for i in range(1, len(proj_hist)):
            prev = proj_hist[i - 1]
            curr = proj_hist[i]
            if intervals_overlap(prev.from_dt, prev.to_dt, curr.from_dt, curr.to_dt):
                raise SlugAmbiguityError(curr.slug, [legacy_id, legacy_id])
            if prev.to_dt != curr.from_dt:
                raise SlugHistoryCorruptionError(
                    curr.slug,
                    f"non-contiguous slug history gap for project {legacy_id} "
                    f"between {prev.raw_to!r} and {curr.raw_from!r}",
                )

        if proj_hist[-1].to_dt is not None:
            raise SlugHistoryCorruptionError(
                current_slug, f"project {legacy_id} has no active open row in project_slug_history"
            )
        if proj_hist[-1].slug != current_slug:
            raise SlugHistoryCorruptionError(
                current_slug,
                f"projects.slug {current_slug!r} disagrees with active project_slug_history "
                f"slug {proj_hist[-1].slug!r} for project {legacy_id}",
            )
        if has_created_at and proj_hist[0].from_dt != created_dt:
            raise SlugHistoryCorruptionError(
                proj_hist[0].slug,
                f"earliest project_slug_history start {proj_hist[0].raw_from!r} disagrees with "
                f"projects.created_at {created_utc!r} for project {legacy_id}",
            )

        for slug_val in sorted({r.slug for r in proj_hist} | {current_slug}):
            _parse_and_validate_global_slug_history(conn, slug_val)

    raw_aliases = conn.execute(
        """
        SELECT entity_id, alias_value, valid_from_utc, valid_to_utc
        FROM v2_entity_aliases
        WHERE entity_type = 'project' AND alias_kind = 'legacy_slug' AND entity_id = ?
        """,
        (project_uid,),
    ).fetchall()

    # Case 1: legacy_slug alias history is genuinely absent for this project_uid
    if not raw_aliases:
        if has_slug_history and len(proj_hist) != 1:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=current_slug,
                detail=(
                    f"project_slug_history for project {legacy_id} has {len(proj_hist)} intervals "
                    f"but v2_entity_aliases has no legacy_slug history for {project_uid!r}; "
                    f"refusing to backdate current slug or infer missing intervals"
                ),
            )
        register_alias(
            conn,
            entity_type="project",
            entity_id=project_uid,
            alias_kind="legacy_slug",
            alias_value=current_slug,
            valid_from_utc=created_utc,
        )
        return True

    # Case 2: existing legacy_slug alias history present — validate strictly before retaining
    proj_aliases: list[_ValidatedSlugInterval] = []
    for arow in raw_aliases:
        aslug = str(arow["alias_value"]) if arow["alias_value"] is not None else ""
        if not aslug:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=current_slug,
                detail=f"empty alias_value for entity {project_uid!r}",
            )
        try:
            from_dt = parse_utc(arow["valid_from_utc"])
        except ValueError as exc:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=aslug,
                detail=f"malformed valid_from_utc {arow['valid_from_utc']!r} for entity {project_uid!r}",
            ) from exc
        if from_dt is None:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=aslug,
                detail=f"NULL valid_from_utc for entity {project_uid!r}",
            )

        if arow["valid_to_utc"] is None:
            to_dt = None
        else:
            try:
                to_dt = parse_utc(arow["valid_to_utc"])
            except ValueError as exc:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=aslug,
                    detail=f"malformed valid_to_utc {arow['valid_to_utc']!r} for entity {project_uid!r}",
                ) from exc
            if to_dt is None or to_dt <= from_dt:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=aslug,
                    detail=(
                        f"non-positive interval [{arow['valid_from_utc']!r}, {arow['valid_to_utc']!r}) "
                        f"for entity {project_uid!r}"
                    ),
                )

        proj_aliases.append(
            _ValidatedSlugInterval(
                slug=aslug,
                raw_from=str(arow["valid_from_utc"]),
                raw_to=str(arow["valid_to_utc"]) if arow["valid_to_utc"] is not None else None,
                from_dt=from_dt,
                to_dt=to_dt,
                owner_key=project_uid,
            )
        )

    proj_aliases.sort(key=lambda r: (r.from_dt, r.to_dt or _DATETIME_MAX_UTC, r.slug, r.raw_from))

    for i in range(1, len(proj_aliases)):
        prev = proj_aliases[i - 1]
        curr = proj_aliases[i]
        if intervals_overlap(prev.from_dt, prev.to_dt, curr.from_dt, curr.to_dt):
            raise AliasAmbiguityError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=curr.slug,
                candidate_entity_ids=[project_uid, project_uid],
            )
        if prev.to_dt != curr.from_dt:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=curr.slug,
                detail=(
                    f"non-contiguous legacy_slug alias history gap for {project_uid!r} "
                    f"between {prev.raw_to!r} and {curr.raw_from!r}"
                ),
            )

    if proj_aliases[-1].to_dt is not None:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=f"project {project_uid!r} has only closed legacy_slug aliases and no active open alias",
        )
    if proj_aliases[-1].slug != current_slug:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=(
                f"active legacy_slug alias {proj_aliases[-1].slug!r} for {project_uid!r} "
                f"disagrees with projects.slug {current_slug!r}"
            ),
        )
    if has_created_at and proj_aliases[0].from_dt != created_dt:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=proj_aliases[0].slug,
            detail=(
                f"earliest legacy_slug alias start {proj_aliases[0].raw_from!r} disagrees with "
                f"projects.created_at {created_utc!r} for {project_uid!r}"
            ),
        )

    if has_slug_history:
        hist_timeline = [(r.slug, r.from_dt, r.to_dt) for r in proj_hist]
        alias_timeline = [(r.slug, r.from_dt, r.to_dt) for r in proj_aliases]
        if hist_timeline != alias_timeline:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=current_slug,
                detail=(
                    f"legacy_slug alias timeline for {project_uid!r} (project {legacy_id}) "
                    f"diverges from project_slug_history"
                ),
            )

    for slug_val in sorted({r.slug for r in proj_aliases} | {current_slug}):
        _parse_and_validate_global_legacy_slug_aliases(conn, slug_val)

    return False


def sync_legacy_backfill(conn: sqlite3.Connection) -> dict[str, int]:
    """Idempotently backfill project_slug_history, v2_projects, and legacy aliases.

    Executes atomically inside an immediate write savepoint so concurrent calls
    serialize cleanly and any validation failure or mid-write error rolls back
    all changes all-or-nothing.

    For projects: registers the initial legacy_slug alias only when genuinely
    absent; when legacy_slug history already exists, strictly validates its
    temporal integrity and correspondence to projects, v2_projects, and
    project_slug_history (using accepted UTC semantics) and retains valid
    authoritative history untouched rather than backdating current slug to
    creation. Never mutates any v1 table row, legacy numeric ID, legacy slug,
    or unknown legacy status value.

    Count semantics:
    - slug_history_inserted: net new rows inserted into project_slug_history.
    - v2_projects_inserted: net new rows inserted into v2_projects.
    - aliases_registered: register_alias() invocations performed (+1 per project
      for legacy_project_id, +1 per project for legacy_slug ONLY when genuinely
      absent and registered, plus +1 per non-slug legacy row — unchanged).
    - deploy_links_inserted: net new rows inserted into v2_deploy_links.
    """
    counts = {
        "slug_history_inserted": 0,
        "v2_projects_inserted": 0,
        "aliases_registered": 0,
        "deploy_links_inserted": 0,
    }

    with atomic_write_savepoint(conn, "sp_sync_legacy_backfill"):
        counts["slug_history_inserted"] = backfill_project_slug_history(conn)

        if not _table_exists(conn, "v2_projects") or not _table_exists(conn, "v2_entity_aliases"):
            return counts

        now = utc_now()
        now_dt = parse_utc(now)
        assert now_dt is not None
        has_slug_history = _table_exists(conn, "project_slug_history")

        # 1. Projects -> v2_projects + legacy_project_id & validated legacy_slug aliases
        if _table_exists(conn, "projects"):
            for row in conn.execute(
                "SELECT id, name, slug, status, notes, created_at, updated_at FROM projects ORDER BY id ASC"
            ).fetchall():
                legacy_id = int(row["id"])
                legacy_id_str = str(legacy_id)
                current_slug = str(row["slug"])
                has_created_at = row["created_at"] is not None
                if has_created_at:
                    created_dt = parse_utc(row["created_at"])
                    assert created_dt is not None
                    created_utc = format_canonical_utc(created_dt)
                else:
                    created_dt = now_dt
                    created_utc = now
                updated_utc = normalize_utc(row["updated_at"]) or created_utc

                existing = conn.execute(
                    "SELECT project_uid FROM v2_projects WHERE legacy_project_id = ?",
                    (legacy_id,),
                ).fetchone()
                if existing is None:
                    project_uid = deterministic_legacy_uid("project", "projects", legacy_id)
                    orphaned = conn.execute(
                        """
                        SELECT alias_kind, alias_value
                        FROM v2_entity_aliases
                        WHERE entity_type = 'project'
                          AND entity_id = ?
                          AND alias_kind IN ('legacy_project_id', 'legacy_slug')
                        LIMIT 1
                        """,
                        (project_uid,),
                    ).fetchone()
                    if orphaned is not None:
                        raise AliasHistoryCorruptionError(
                            entity_type="project",
                            alias_kind=str(orphaned["alias_kind"]),
                            alias_value=str(orphaned["alias_value"]),
                            detail=(
                                f"orphaned alias history exists for {project_uid!r} without a "
                                f"corresponding v2_projects row for legacy_project_id={legacy_id}"
                            ),
                        )
                    lifecycle_state, raw_status = normalize_legacy_project_status(row["status"])
                    cur = conn.execute(
                        """
                        INSERT OR IGNORE INTO v2_projects (
                            project_uid, legacy_project_id, name, lifecycle_state,
                            legacy_raw_status, owner_prose, version, created_at_utc, updated_at_utc
                        ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                        """,
                        (
                            project_uid,
                            legacy_id,
                            row["name"],
                            lifecycle_state,
                            raw_status,
                            row["notes"],
                            created_utc,
                            updated_utc,
                        ),
                    )
                    if cur.rowcount != 1:
                        raise AliasHistoryCorruptionError(
                            entity_type="project",
                            alias_kind="legacy_project_id",
                            alias_value=legacy_id_str,
                            detail=f"v2_projects UID collision for {project_uid!r} (legacy_project_id={legacy_id})",
                        )
                    counts["v2_projects_inserted"] += 1
                else:
                    project_uid = str(existing["project_uid"])

                # Validate legacy_project_id correspondence before idempotent registration
                for lid_row in conn.execute(
                    """
                    SELECT alias_value FROM v2_entity_aliases
                    WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND entity_id = ?
                    """,
                    (project_uid,),
                ).fetchall():
                    if str(lid_row["alias_value"]) != legacy_id_str:
                        raise AliasHistoryCorruptionError(
                            entity_type="project",
                            alias_kind="legacy_project_id",
                            alias_value=str(lid_row["alias_value"]),
                            detail=(
                                f"project {project_uid!r} is mapped to conflicting legacy_project_id "
                                f"{lid_row['alias_value']!r} (expected {legacy_id_str!r})"
                            ),
                        )
                for val_row in conn.execute(
                    """
                    SELECT entity_id, valid_to_utc FROM v2_entity_aliases
                    WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND alias_value = ?
                    """,
                    (legacy_id_str,),
                ).fetchall():
                    if str(val_row["entity_id"]) != project_uid:
                        raise AliasConflictError(
                            entity_type="project",
                            alias_kind="legacy_project_id",
                            alias_value=legacy_id_str,
                            conflicting_entity_ids=[str(val_row["entity_id"])],
                            detail=(
                                f"legacy_project_id {legacy_id_str!r} is already mapped to "
                                f"{val_row['entity_id']!r}, not {project_uid!r}"
                            ),
                        )
                    if val_row["valid_to_utc"] is not None:
                        raise AliasHistoryCorruptionError(
                            entity_type="project",
                            alias_kind="legacy_project_id",
                            alias_value=legacy_id_str,
                            detail=f"legacy_project_id {legacy_id_str!r} for {project_uid!r} is unexpectedly closed",
                        )

                register_alias(
                    conn,
                    entity_type="project",
                    entity_id=project_uid,
                    alias_kind="legacy_project_id",
                    alias_value=legacy_id_str,
                    valid_from_utc=created_utc,
                )
                counts["aliases_registered"] += 1

                if _validate_and_sync_project_legacy_slugs(
                    conn,
                    legacy_id=legacy_id,
                    project_uid=project_uid,
                    current_slug=current_slug,
                    created_dt=created_dt,
                    created_utc=created_utc,
                    has_created_at=has_created_at,
                    has_slug_history=has_slug_history,
                ):
                    counts["aliases_registered"] += 1

        # 2. Link legacy decisions, sessions, milestones, worklog, agents, heartbeats via aliases
        legacy_alias_specs = (
            ("decisions", "id", "decision", "legacy_decision_id", "created_at"),
            ("sessions", "id", "session", "legacy_session_id", "started_at"),
            ("milestones", "id", "workstream", "legacy_milestone_id", "created_at"),
            ("worklog", "id", "contribution", "legacy_worklog_id", "created_at"),
            ("agents", "id", "session", "legacy_agent_id", "created_at"),
            ("machine_heartbeats", "machine_name", "machine", "legacy_machine_name", "received_at"),
        )
        for table, id_col, entity_type, alias_kind, ts_col in legacy_alias_specs:
            if not _table_exists(conn, table):
                continue
            for row in conn.execute(f"SELECT {id_col}, {ts_col} FROM {table} ORDER BY {id_col} ASC").fetchall():
                raw_id = row[id_col]
                if raw_id is None:
                    continue
                uid = deterministic_legacy_uid(entity_type, table, raw_id)
                register_alias(
                    conn,
                    entity_type=entity_type,
                    entity_id=uid,
                    alias_kind=alias_kind,
                    alias_value=str(raw_id),
                    valid_from_utc=normalize_utc(row[ts_col]) or now,
                )
                counts["aliases_registered"] += 1

        # 3. Stable read-only linking for existing deploy_history rows (zero mutation to deploy_history)
        if _table_exists(conn, "deploy_history") and _table_exists(conn, "v2_deploy_links") and _table_exists(conn, "projects"):
            for dh in conn.execute(
                "SELECT id, service_name, platform, deployed_at FROM deploy_history ORDER BY id ASC"
            ).fetchall():
                matched = conn.execute(
                    """
                    SELECT vp.project_uid
                    FROM projects p
                    JOIN v2_projects vp ON vp.legacy_project_id = p.id
                    WHERE LOWER(p.slug) = LOWER(?) OR LOWER(p.name) = LOWER(?)
                    ORDER BY p.id ASC LIMIT 1
                    """,
                    (dh["service_name"], dh["service_name"]),
                ).fetchone()
                if matched is not None:
                    link_uid = deterministic_legacy_uid("deploy_link", "deploy_history", dh["id"])
                    cur = conn.execute(
                        """
                        INSERT OR IGNORE INTO v2_deploy_links (
                            deploy_link_uid, project_uid, platform, service_name,
                            legacy_deploy_history_id, legacy_deployment_cache_id, linked_at_utc
                        ) VALUES (?, ?, ?, ?, ?, NULL, ?)
                        """,
                        (
                            link_uid,
                            matched["project_uid"],
                            dh["platform"],
                            dh["service_name"],
                            dh["id"],
                            normalize_utc(dh["deployed_at"]) or now,
                        ),
                    )
                    counts["deploy_links_inserted"] += cur.rowcount

    return counts


# ── Versioned Additive Migrations ────────────────────────────────────────────

MIGRATION_V2_001 = VersionedMigration(
    version="v2_001_slug_history_and_aliases",
    description="Add project_slug_history and v2_entity_aliases tables",
    reversible_plan="DROP TABLE IF EXISTS v2_entity_aliases; DROP TABLE IF EXISTS project_slug_history;",
    up_sql=(
        """
        CREATE TABLE IF NOT EXISTS project_slug_history (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            slug        TEXT NOT NULL,
            from_ts     TEXT NOT NULL,
            to_ts       TEXT
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_slug_history_slug ON project_slug_history(slug, from_ts)",
        "CREATE INDEX IF NOT EXISTS idx_slug_history_project ON project_slug_history(project_id, from_ts)",
        """
        CREATE TABLE IF NOT EXISTS v2_entity_aliases (
            entity_type    TEXT NOT NULL,
            entity_id      TEXT NOT NULL,
            alias_kind     TEXT NOT NULL,
            alias_value    TEXT NOT NULL,
            valid_from_utc TEXT NOT NULL,
            valid_to_utc   TEXT,
            PRIMARY KEY (entity_type, alias_kind, alias_value, valid_from_utc)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_aliases_entity ON v2_entity_aliases(entity_type, entity_id)",
        "CREATE INDEX IF NOT EXISTS idx_v2_aliases_lookup ON v2_entity_aliases(entity_type, alias_kind, alias_value)",
    ),
    down_sql=(
        "DROP TABLE IF EXISTS v2_entity_aliases",
        "DROP TABLE IF EXISTS project_slug_history",
    ),
)

MIGRATION_V2_002 = VersionedMigration(
    version="v2_002_unified_portfolio_and_execution",
    description="Add unified v2 portfolio, research lineage, execution, machine, result, and publication tables",
    reversible_plan="Drop all 18 v2 portfolio/execution/result/publication tables in reverse FK dependency order.",
    up_sql=(
        """
        CREATE TABLE IF NOT EXISTS v2_programmes (
            programme_uid   TEXT PRIMARY KEY,
            name            TEXT NOT NULL,
            summary         TEXT,
            status          TEXT NOT NULL DEFAULT 'active',
            version         INTEGER NOT NULL DEFAULT 1,
            created_at_utc  TEXT NOT NULL,
            updated_at_utc  TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_ideas (
            idea_uid        TEXT PRIMARY KEY,
            programme_uid   TEXT REFERENCES v2_programmes(programme_uid) ON DELETE SET NULL,
            title           TEXT NOT NULL,
            owner_prose     TEXT,
            state           TEXT NOT NULL DEFAULT 'captured',
            closure_reason  TEXT,
            version         INTEGER NOT NULL DEFAULT 1,
            created_at_utc  TEXT NOT NULL,
            updated_at_utc  TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_investigations (
            investigation_uid TEXT PRIMARY KEY,
            idea_uid          TEXT REFERENCES v2_ideas(idea_uid) ON DELETE SET NULL,
            programme_uid     TEXT REFERENCES v2_programmes(programme_uid) ON DELETE SET NULL,
            question          TEXT NOT NULL,
            owner_prose       TEXT,
            state             TEXT NOT NULL DEFAULT 'open',
            closure_reason    TEXT,
            version           INTEGER NOT NULL DEFAULT 1,
            created_at_utc    TEXT NOT NULL,
            updated_at_utc    TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_projects (
            project_uid          TEXT PRIMARY KEY,
            legacy_project_id    INTEGER UNIQUE REFERENCES projects(id) ON DELETE SET NULL,
            programme_uid        TEXT REFERENCES v2_programmes(programme_uid) ON DELETE SET NULL,
            investigation_uid    TEXT REFERENCES v2_investigations(investigation_uid) ON DELETE SET NULL,
            name                 TEXT NOT NULL,
            lifecycle_state      TEXT NOT NULL DEFAULT 'development',
            legacy_raw_status    TEXT,
            closure_decision_uid TEXT,
            owner_prose          TEXT,
            version              INTEGER NOT NULL DEFAULT 1,
            created_at_utc       TEXT NOT NULL,
            updated_at_utc       TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_projects_legacy ON v2_projects(legacy_project_id)",
        "CREATE INDEX IF NOT EXISTS idx_v2_projects_lifecycle ON v2_projects(lifecycle_state, updated_at_utc)",
        """
        CREATE TABLE IF NOT EXISTS v2_contributions (
            contribution_uid  TEXT PRIMARY KEY,
            idea_uid          TEXT REFERENCES v2_ideas(idea_uid) ON DELETE SET NULL,
            investigation_uid TEXT REFERENCES v2_investigations(investigation_uid) ON DELETE SET NULL,
            project_uid       TEXT REFERENCES v2_projects(project_uid) ON DELETE SET NULL,
            author_kind       TEXT NOT NULL,
            author_id         TEXT NOT NULL,
            owner_prose       TEXT,
            observation_json  TEXT,
            provenance_source TEXT NOT NULL,
            source_ref        TEXT,
            confidence        REAL,
            supersedes_uid    TEXT REFERENCES v2_contributions(contribution_uid) ON DELETE SET NULL,
            recorded_at_utc   TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_contributions_inv ON v2_contributions(investigation_uid, recorded_at_utc)",
        "CREATE INDEX IF NOT EXISTS idx_v2_contributions_prj ON v2_contributions(project_uid, recorded_at_utc)",
        """
        CREATE TABLE IF NOT EXISTS v2_machines (
            machine_uid       TEXT PRIMARY KEY,
            machine_name      TEXT NOT NULL UNIQUE,
            enrolled          INTEGER NOT NULL DEFAULT 1,
            host_boot_id      TEXT,
            observed_liveness TEXT NOT NULL DEFAULT 'unknown',
            last_contact_utc  TEXT,
            capabilities_json TEXT,
            version           INTEGER NOT NULL DEFAULT 1,
            created_at_utc    TEXT NOT NULL,
            updated_at_utc    TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_repositories (
            repository_uid        TEXT PRIMARY KEY,
            project_uid           TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            provider              TEXT NOT NULL DEFAULT 'github',
            full_name             TEXT NOT NULL,
            remote_url            TEXT,
            default_branch        TEXT,
            is_primary            INTEGER NOT NULL DEFAULT 0,
            legacy_github_repo_id INTEGER,
            version               INTEGER NOT NULL DEFAULT 1,
            created_at_utc        TEXT NOT NULL,
            updated_at_utc        TEXT NOT NULL,
            UNIQUE(project_uid, full_name)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_repositories_project ON v2_repositories(project_uid)",
        """
        CREATE TABLE IF NOT EXISTS v2_worktrees (
            worktree_uid    TEXT PRIMARY KEY,
            repository_uid  TEXT NOT NULL REFERENCES v2_repositories(repository_uid) ON DELETE CASCADE,
            machine_uid     TEXT REFERENCES v2_machines(machine_uid) ON DELETE SET NULL,
            host_name       TEXT NOT NULL,
            worktree_path   TEXT NOT NULL,
            branch_name     TEXT,
            head_commit     TEXT,
            state           TEXT NOT NULL DEFAULT 'active',
            version         INTEGER NOT NULL DEFAULT 1,
            created_at_utc  TEXT NOT NULL,
            updated_at_utc  TEXT NOT NULL,
            UNIQUE(repository_uid, host_name, worktree_path)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_worktrees_repo ON v2_worktrees(repository_uid)",
        """
        CREATE TABLE IF NOT EXISTS v2_workstreams (
            workstream_uid  TEXT PRIMARY KEY,
            project_uid     TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            title           TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'active',
            version         INTEGER NOT NULL DEFAULT 1,
            created_at_utc  TEXT NOT NULL,
            updated_at_utc  TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_brief_revisions (
            brief_revision_uid TEXT PRIMARY KEY,
            project_uid        TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            workstream_uid     TEXT REFERENCES v2_workstreams(workstream_uid) ON DELETE SET NULL,
            repository_uid     TEXT REFERENCES v2_repositories(repository_uid) ON DELETE SET NULL,
            repo_full_name     TEXT NOT NULL,
            brief_path         TEXT NOT NULL,
            title              TEXT,
            scan_status        TEXT NOT NULL DEFAULT 'unknown',
            legacy_raw_status  TEXT,
            commit_sha         TEXT,
            content_sha256     TEXT NOT NULL,
            authored_raw       TEXT,
            recorded_at_utc    TEXT NOT NULL,
            UNIQUE(repo_full_name, brief_path, content_sha256)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_brief_rev_project ON v2_brief_revisions(project_uid, recorded_at_utc)",
        """
        CREATE TABLE IF NOT EXISTS v2_job_proposals (
            proposal_uid        TEXT PRIMARY KEY,
            project_uid         TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            brief_revision_uid  TEXT REFERENCES v2_brief_revisions(brief_revision_uid) ON DELETE SET NULL,
            repository_uid      TEXT REFERENCES v2_repositories(repository_uid) ON DELETE SET NULL,
            worktree_uid        TEXT REFERENCES v2_worktrees(worktree_uid) ON DELETE SET NULL,
            title               TEXT NOT NULL,
            command_spec_json   TEXT NOT NULL,
            state               TEXT NOT NULL DEFAULT 'held',
            authority_conferred INTEGER NOT NULL DEFAULT 0 CHECK (authority_conferred = 0),
            proposed_by         TEXT NOT NULL,
            proposed_role       TEXT NOT NULL,
            version             INTEGER NOT NULL DEFAULT 1,
            created_at_utc      TEXT NOT NULL,
            updated_at_utc      TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_job_proposals_project ON v2_job_proposals(project_uid, state)",
        """
        CREATE TABLE IF NOT EXISTS v2_runs (
            run_uid               TEXT PRIMARY KEY,
            project_uid           TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            proposal_uid          TEXT REFERENCES v2_job_proposals(proposal_uid) ON DELETE SET NULL,
            brief_revision_uid    TEXT REFERENCES v2_brief_revisions(brief_revision_uid) ON DELETE SET NULL,
            repository_uid        TEXT REFERENCES v2_repositories(repository_uid) ON DELETE SET NULL,
            worktree_uid          TEXT REFERENCES v2_worktrees(worktree_uid) ON DELETE SET NULL,
            machine_uid           TEXT REFERENCES v2_machines(machine_uid) ON DELETE SET NULL,
            parent_run_uid        TEXT REFERENCES v2_runs(run_uid) ON DELETE SET NULL,
            scheduler_claim_state TEXT NOT NULL DEFAULT 'unclaimed',
            execution_state       TEXT NOT NULL DEFAULT 'pending',
            observed_liveness     TEXT NOT NULL DEFAULT 'unknown',
            scientific_verdict    TEXT NOT NULL DEFAULT 'pending',
            owner_disposition     TEXT NOT NULL DEFAULT 'pending_review',
            legacy_raw_state      TEXT,
            started_at_utc        TEXT,
            finished_at_utc       TEXT,
            version               INTEGER NOT NULL DEFAULT 1,
            created_at_utc        TEXT NOT NULL,
            updated_at_utc        TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_runs_project ON v2_runs(project_uid, created_at_utc, run_uid)",
        "CREATE INDEX IF NOT EXISTS idx_v2_runs_brief ON v2_runs(brief_revision_uid, created_at_utc)",
        """
        CREATE TABLE IF NOT EXISTS v2_run_attempts (
            attempt_uid           TEXT PRIMARY KEY,
            run_uid               TEXT NOT NULL REFERENCES v2_runs(run_uid) ON DELETE CASCADE,
            brief_revision_uid    TEXT REFERENCES v2_brief_revisions(brief_revision_uid) ON DELETE SET NULL,
            proposal_uid          TEXT REFERENCES v2_job_proposals(proposal_uid) ON DELETE SET NULL,
            parent_attempt_uid    TEXT REFERENCES v2_run_attempts(attempt_uid) ON DELETE SET NULL,
            attempt_number        INTEGER NOT NULL,
            worktree_uid          TEXT REFERENCES v2_worktrees(worktree_uid) ON DELETE SET NULL,
            machine_uid           TEXT REFERENCES v2_machines(machine_uid) ON DELETE SET NULL,
            scheduler_claim_state TEXT NOT NULL DEFAULT 'unclaimed',
            execution_state       TEXT NOT NULL DEFAULT 'pending',
            claim_ref             TEXT,
            grant_ref             TEXT,
            started_at_utc        TEXT,
            finished_at_utc       TEXT,
            version               INTEGER NOT NULL DEFAULT 1,
            created_at_utc        TEXT NOT NULL,
            updated_at_utc        TEXT NOT NULL,
            UNIQUE(run_uid, attempt_number)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_attempts_brief ON v2_run_attempts(brief_revision_uid, attempt_number)",
        """
        CREATE TABLE IF NOT EXISTS v2_sessions (
            session_uid        TEXT PRIMARY KEY,
            project_uid        TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            run_uid            TEXT REFERENCES v2_runs(run_uid) ON DELETE SET NULL,
            attempt_uid        TEXT REFERENCES v2_run_attempts(attempt_uid) ON DELETE SET NULL,
            machine_uid        TEXT REFERENCES v2_machines(machine_uid) ON DELETE SET NULL,
            worktree_uid       TEXT REFERENCES v2_worktrees(worktree_uid) ON DELETE SET NULL,
            agent_kind         TEXT NOT NULL,
            agent_id           TEXT,
            host_boot_id       TEXT,
            process_generation TEXT,
            observed_liveness  TEXT NOT NULL DEFAULT 'unknown',
            legacy_session_id  INTEGER,
            started_at_utc     TEXT NOT NULL,
            ended_at_utc       TEXT,
            version            INTEGER NOT NULL DEFAULT 1,
            created_at_utc     TEXT NOT NULL,
            updated_at_utc     TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_sessions_run ON v2_sessions(run_uid, started_at_utc)",
        """
        CREATE TABLE IF NOT EXISTS v2_resource_allocations (
            allocation_uid     TEXT PRIMARY KEY,
            machine_uid        TEXT NOT NULL REFERENCES v2_machines(machine_uid) ON DELETE CASCADE,
            project_uid        TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            run_uid            TEXT REFERENCES v2_runs(run_uid) ON DELETE SET NULL,
            allocation_kind    TEXT NOT NULL DEFAULT 'reservation',
            cpu_cores          REAL,
            memory_gb          REAL,
            gpu_indices_json   TEXT,
            state              TEXT NOT NULL DEFAULT 'reserved',
            reserved_from_utc  TEXT NOT NULL,
            reserved_until_utc TEXT,
            evidence_source    TEXT NOT NULL,
            version            INTEGER NOT NULL DEFAULT 1,
            created_at_utc     TEXT NOT NULL,
            updated_at_utc     TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_alloc_machine ON v2_resource_allocations(machine_uid, state)",
        """
        CREATE TABLE IF NOT EXISTS v2_results (
            result_uid           TEXT PRIMARY KEY,
            project_uid          TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            run_uid              TEXT NOT NULL REFERENCES v2_runs(run_uid) ON DELETE CASCADE,
            attempt_uid          TEXT REFERENCES v2_run_attempts(attempt_uid) ON DELETE SET NULL,
            scientific_verdict   TEXT NOT NULL DEFAULT 'pending',
            owner_disposition    TEXT NOT NULL DEFAULT 'pending_review',
            report_present       INTEGER NOT NULL DEFAULT 0,
            report_sha256        TEXT,
            metrics_json         TEXT,
            evidence_refs_json   TEXT NOT NULL DEFAULT '[]',
            owner_notes          TEXT,
            disposition_actor_id TEXT,
            disposition_at_utc   TEXT,
            disposition_reason   TEXT,
            version              INTEGER NOT NULL DEFAULT 1,
            created_at_utc       TEXT NOT NULL,
            updated_at_utc       TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_results_project ON v2_results(project_uid, created_at_utc)",
        """
        CREATE TABLE IF NOT EXISTS v2_publication_records (
            publication_uid      TEXT PRIMARY KEY,
            project_uid          TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            result_uid           TEXT REFERENCES v2_results(result_uid) ON DELETE SET NULL,
            extract_sha256       TEXT NOT NULL,
            publication_approval TEXT NOT NULL DEFAULT 'not_requested',
            approval_ref         TEXT,
            approver_id          TEXT,
            published_at_utc     TEXT,
            target_channel       TEXT,
            version              INTEGER NOT NULL DEFAULT 1,
            created_at_utc       TEXT NOT NULL,
            updated_at_utc       TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_deploy_links (
            deploy_link_uid            TEXT PRIMARY KEY,
            project_uid                TEXT NOT NULL REFERENCES v2_projects(project_uid) ON DELETE CASCADE,
            platform                   TEXT NOT NULL,
            service_name               TEXT NOT NULL,
            legacy_deploy_history_id   INTEGER REFERENCES deploy_history(id) ON DELETE SET NULL,
            legacy_deployment_cache_id INTEGER REFERENCES deployments_cache(id) ON DELETE SET NULL,
            linked_at_utc              TEXT NOT NULL,
            UNIQUE(project_uid, platform, service_name, legacy_deploy_history_id)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_deploy_links_project ON v2_deploy_links(project_uid)",
    ),
    down_sql=(
        "DROP TABLE IF EXISTS v2_deploy_links",
        "DROP TABLE IF EXISTS v2_publication_records",
        "DROP TABLE IF EXISTS v2_results",
        "DROP TABLE IF EXISTS v2_resource_allocations",
        "DROP TABLE IF EXISTS v2_sessions",
        "DROP TABLE IF EXISTS v2_run_attempts",
        "DROP TABLE IF EXISTS v2_runs",
        "DROP TABLE IF EXISTS v2_job_proposals",
        "DROP TABLE IF EXISTS v2_brief_revisions",
        "DROP TABLE IF EXISTS v2_workstreams",
        "DROP TABLE IF EXISTS v2_worktrees",
        "DROP TABLE IF EXISTS v2_repositories",
        "DROP TABLE IF EXISTS v2_machines",
        "DROP TABLE IF EXISTS v2_contributions",
        "DROP TABLE IF EXISTS v2_projects",
        "DROP TABLE IF EXISTS v2_investigations",
        "DROP TABLE IF EXISTS v2_ideas",
        "DROP TABLE IF EXISTS v2_programmes",
    ),
)

MIGRATION_V2_003 = VersionedMigration(
    version="v2_003_events_corrections_outbox",
    description="Add immutable v2_events, v2_corrections, and durable v2_outbox_events tables",
    reversible_plan="Drop immutability triggers and drop v2_outbox_events, v2_corrections, and v2_events.",
    up_sql=(
        """
        CREATE TABLE IF NOT EXISTS v2_events (
            event_uid        TEXT PRIMARY KEY,
            source_event_id  TEXT NOT NULL,
            producer         TEXT NOT NULL,
            entity_type      TEXT NOT NULL,
            entity_uid       TEXT NOT NULL,
            entity_revision  INTEGER,
            event_type       TEXT NOT NULL,
            occurred_at_utc  TEXT NOT NULL,
            ingested_at_utc  TEXT NOT NULL,
            actor_id         TEXT NOT NULL,
            actor_role       TEXT NOT NULL,
            correlation_id   TEXT,
            causation_id     TEXT,
            schema_version   TEXT NOT NULL DEFAULT '1.0',
            payload_json     TEXT NOT NULL,
            payload_sha256   TEXT NOT NULL,
            UNIQUE(producer, source_event_id)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_events_cursor ON v2_events(ingested_at_utc, event_uid)",
        "CREATE INDEX IF NOT EXISTS idx_v2_events_entity ON v2_events(entity_type, entity_uid, occurred_at_utc, event_uid)",
        """
        CREATE TRIGGER IF NOT EXISTS trg_v2_events_no_update
        BEFORE UPDATE ON v2_events
        BEGIN
            SELECT RAISE(ABORT, 'v2_events is append-only; record a v2_corrections entry instead');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_v2_events_no_delete
        BEFORE DELETE ON v2_events
        BEGIN
            SELECT RAISE(ABORT, 'v2_events is append-only; rows cannot be deleted');
        END
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_corrections (
            correction_uid       TEXT PRIMARY KEY,
            target_entity_type   TEXT NOT NULL,
            target_entity_uid    TEXT NOT NULL,
            supersedes_event_uid TEXT REFERENCES v2_events(event_uid) ON DELETE RESTRICT,
            reason               TEXT NOT NULL,
            corrected_fields_json TEXT NOT NULL,
            actor_id             TEXT NOT NULL,
            actor_role           TEXT NOT NULL,
            recorded_at_utc      TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_corrections_target ON v2_corrections(target_entity_type, target_entity_uid, recorded_at_utc)",
        """
        CREATE TRIGGER IF NOT EXISTS trg_v2_corrections_no_update
        BEFORE UPDATE ON v2_corrections
        BEGIN
            SELECT RAISE(ABORT, 'v2_corrections is append-only');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_v2_corrections_no_delete
        BEFORE DELETE ON v2_corrections
        BEGIN
            SELECT RAISE(ABORT, 'v2_corrections is append-only');
        END
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_outbox_events (
            outbox_uid          TEXT PRIMARY KEY,
            idempotency_key     TEXT NOT NULL UNIQUE,
            topic               TEXT NOT NULL,
            entity_type         TEXT NOT NULL,
            entity_uid          TEXT NOT NULL,
            event_uid           TEXT REFERENCES v2_events(event_uid) ON DELETE SET NULL,
            payload_json        TEXT NOT NULL,
            payload_sha256      TEXT NOT NULL,
            status              TEXT NOT NULL DEFAULT 'pending'
                                CHECK (status IN ('pending', 'delivered', 'failed', 'dead_letter')),
            attempts            INTEGER NOT NULL DEFAULT 0,
            max_attempts        INTEGER NOT NULL DEFAULT 5,
            last_error          TEXT,
            created_at_utc      TEXT NOT NULL,
            next_attempt_at_utc TEXT,
            delivered_at_utc    TEXT
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_outbox_status ON v2_outbox_events(status, created_at_utc, outbox_uid)",
    ),
    down_sql=(
        "DROP TRIGGER IF EXISTS trg_v2_corrections_no_delete",
        "DROP TRIGGER IF EXISTS trg_v2_corrections_no_update",
        "DROP TRIGGER IF EXISTS trg_v2_events_no_delete",
        "DROP TRIGGER IF EXISTS trg_v2_events_no_update",
        "DROP TABLE IF EXISTS v2_outbox_events",
        "DROP TABLE IF EXISTS v2_corrections",
        "DROP TABLE IF EXISTS v2_events",
    ),
)

MIGRATION_V2_004 = VersionedMigration(
    version="v2_004_dec001_decision_seam",
    description="Add DEC-001 storage seam tables (v2_decisions, immutable v2_decision_revisions, v2_decision_impacts)",
    reversible_plan="Drop immutability triggers and drop v2_decision_impacts, v2_decision_revisions, and v2_decisions.",
    up_sql=(
        """
        CREATE TABLE IF NOT EXISTS v2_decisions (
            decision_uid        TEXT PRIMARY KEY,
            decision_key        TEXT NOT NULL UNIQUE,
            scope               TEXT NOT NULL,
            subject             TEXT NOT NULL,
            tenant_scope        TEXT NOT NULL DEFAULT 'owner-internal',
            project_uid         TEXT REFERENCES v2_projects(project_uid) ON DELETE SET NULL,
            active_revision_uid TEXT,
            version             INTEGER NOT NULL DEFAULT 1,
            created_at_utc      TEXT NOT NULL,
            updated_at_utc      TEXT NOT NULL
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_decisions_scope ON v2_decisions(tenant_scope, scope, subject)",
        """
        CREATE TABLE IF NOT EXISTS v2_decision_revisions (
            revision_uid                 TEXT PRIMARY KEY,
            decision_uid                 TEXT NOT NULL REFERENCES v2_decisions(decision_uid) ON DELETE CASCADE,
            decision_key                 TEXT NOT NULL,
            revision_number              INTEGER NOT NULL,
            value_json                   TEXT NOT NULL,
            value_type                   TEXT NOT NULL,
            unit                         TEXT,
            state                        TEXT NOT NULL
                                         CHECK (state IN ('proposal', 'approved', 'superseded', 'revoked', 'disputed')),
            approver_id                  TEXT,
            authority_scope              TEXT,
            authority_mode               TEXT NOT NULL DEFAULT 'simulated_inert',
            source_refs_json             TEXT NOT NULL DEFAULT '[]',
            effective_from_utc           TEXT,
            effective_to_utc             TEXT,
            recorded_at_utc              TEXT NOT NULL,
            supersedes_revision_uid      TEXT REFERENCES v2_decision_revisions(revision_uid) ON DELETE RESTRICT,
            expected_parent_revision_uid TEXT,
            idempotency_key              TEXT NOT NULL UNIQUE,
            payload_sha256               TEXT NOT NULL,
            reason                       TEXT,
            UNIQUE(decision_uid, revision_number)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_dec_rev_key ON v2_decision_revisions(decision_key, recorded_at_utc, revision_uid)",
        "CREATE INDEX IF NOT EXISTS idx_v2_dec_rev_state ON v2_decision_revisions(decision_uid, state)",
        """
        CREATE TRIGGER IF NOT EXISTS trg_v2_decision_revisions_no_update
        BEFORE UPDATE ON v2_decision_revisions
        BEGIN
            SELECT RAISE(ABORT, 'v2_decision_revisions rows are immutable; append a superseding revision');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_v2_decision_revisions_no_delete
        BEFORE DELETE ON v2_decision_revisions
        BEGIN
            SELECT RAISE(ABORT, 'v2_decision_revisions rows are immutable and cannot be deleted');
        END
        """,
        """
        CREATE TABLE IF NOT EXISTS v2_decision_impacts (
            impact_uid        TEXT PRIMARY KEY,
            decision_uid      TEXT NOT NULL REFERENCES v2_decisions(decision_uid) ON DELETE CASCADE,
            decision_key      TEXT NOT NULL,
            revision_uid      TEXT NOT NULL REFERENCES v2_decision_revisions(revision_uid) ON DELETE RESTRICT,
            document_ref      TEXT NOT NULL,
            expected_revision TEXT,
            proposed_amendment TEXT,
            reconciled_state  TEXT NOT NULL DEFAULT 'pending_review'
                              CHECK (reconciled_state IN ('pending_review', 'acknowledged', 'reconciled', 'disputed', 'deferred')),
            recorded_at_utc   TEXT NOT NULL,
            reviewed_at_utc   TEXT,
            reviewer_id       TEXT,
            version           INTEGER NOT NULL DEFAULT 1,
            UNIQUE(decision_uid, revision_uid, document_ref)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_v2_dec_impacts_key ON v2_decision_impacts(decision_key, reconciled_state)",
    ),
    down_sql=(
        "DROP TRIGGER IF EXISTS trg_v2_decision_revisions_no_delete",
        "DROP TRIGGER IF EXISTS trg_v2_decision_revisions_no_update",
        "DROP TABLE IF EXISTS v2_decision_impacts",
        "DROP TABLE IF EXISTS v2_decision_revisions",
        "DROP TABLE IF EXISTS v2_decisions",
    ),
)

MIGRATION_V2_005 = VersionedMigration(
    version="v2_005_legacy_v1_backfill",
    description="Idempotent backfill of project_slug_history, v2_projects, legacy aliases, and deploy_history links",
    reversible_plan="Delete backfilled legacy-linked rows from v2_deploy_links, v2_entity_aliases, v2_projects, and project_slug_history without modifying any v1 tables.",
    up_sql=(),
    down_sql=(
        "DELETE FROM v2_deploy_links WHERE deploy_link_uid LIKE 'dpl_leg_%'",
        "DELETE FROM v2_entity_aliases WHERE entity_id LIKE '%_leg_%' OR alias_kind IN ('legacy_project_id', 'legacy_slug')",
        "DELETE FROM v2_projects WHERE project_uid LIKE 'prj_leg_%'",
        "DELETE FROM project_slug_history",
    ),
    post_up_hook=sync_legacy_backfill,
    post_up_hook_tag="sync_legacy_backfill_v1",
)

V2_MIGRATIONS: tuple[VersionedMigration, ...] = (
    MIGRATION_V2_001,
    MIGRATION_V2_002,
    MIGRATION_V2_003,
    MIGRATION_V2_004,
    MIGRATION_V2_005,
)


def v1_baseline_checksum(legacy_migrations: list[str]) -> str:
    """Compute a deterministic SHA-256 checksum over the 29 legacy v1 MIGRATIONS."""
    h = hashlib.sha256()
    for stmt in legacy_migrations:
        h.update(" ".join(stmt.split()).encode("utf-8"))
        h.update(b"\n")
    return "sha256:" + h.hexdigest()


def ensure_ledger_tables(conn: sqlite3.Connection) -> None:
    """Create schema_migrations and schema_migration_log if absent."""
    for stmt in LEDGER_DDL:
        conn.execute(stmt)


def record_v1_baseline_marker(
    conn: sqlite3.Connection,
    legacy_migrations: list[str],
) -> None:
    """Idempotently register the v1_baseline_029 marker in schema_migrations."""
    ensure_ledger_tables(conn)
    existing = conn.execute(
        "SELECT version FROM schema_migrations WHERE version = ?",
        (V1_BASELINE_VERSION,),
    ).fetchone()
    if existing is None:
        checksum = v1_baseline_checksum(legacy_migrations)
        now = utc_now()
        conn.execute(
            """
            INSERT INTO schema_migrations
                (version, description, checksum, applied_at_utc, reversible_plan, status)
            VALUES (?, ?, ?, ?, ?, 'applied')
            """,
            (
                V1_BASELINE_VERSION,
                "Legacy v1 schema baseline (23 active tables, 29 idempotent migrations)",
                checksum,
                now,
                "Baseline v1 schema is preserved intact; never dropped by v2 rollback.",
            ),
        )
        conn.execute(
            """
            INSERT INTO schema_migration_log
                (version, action, checksum, occurred_at_utc, actor, detail)
            VALUES (?, 'apply', ?, ?, 'system', ?)
            """,
            (
                V1_BASELINE_VERSION,
                checksum,
                now,
                f"Recorded v1 baseline marker at {format_sqlite_utc()}",
            ),
        )
