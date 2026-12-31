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
    _load_and_validate_slug_rows,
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
    AliasError,
    AliasHistoryCorruptionError,
    _load_and_validate_alias_rows,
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


def _load_and_validate_project_slug_timeline(
    conn: sqlite3.Connection,
    *,
    legacy_id: int,
    current_slug: str,
) -> list[tuple[str, datetime, Optional[datetime]]]:
    """Validate one project's project_slug_history timeline and global slug disjointness."""
    raw_rows = conn.execute(
        """
        SELECT id, slug, from_ts, to_ts
        FROM project_slug_history
        WHERE project_id = ?
        ORDER BY id ASC
        """,
        (legacy_id,),
    ).fetchall()
    if not raw_rows:
        raise SlugHistoryCorruptionError(
            current_slug,
            f"project {legacy_id} has no project_slug_history rows",
        )

    parsed: list[tuple[int, str, datetime, Optional[datetime]]] = []
    for row in raw_rows:
        slug_val = row["slug"]
        if not isinstance(slug_val, str) or not slug_val:
            raise SlugHistoryCorruptionError(
                current_slug,
                f"project {legacy_id} history row {row['id']} has empty slug",
            )
        try:
            from_dt = parse_utc(row["from_ts"])
        except ValueError as exc:
            raise SlugHistoryCorruptionError(
                slug_val,
                f"project {legacy_id} row {row['id']} has malformed from_ts {row['from_ts']!r}",
            ) from exc
        if from_dt is None:
            raise SlugHistoryCorruptionError(
                slug_val,
                f"project {legacy_id} row {row['id']} has NULL from_ts",
            )

        if row["to_ts"] is None:
            to_dt = None
        else:
            try:
                to_dt = parse_utc(row["to_ts"])
            except ValueError as exc:
                raise SlugHistoryCorruptionError(
                    slug_val,
                    f"project {legacy_id} row {row['id']} has malformed to_ts {row['to_ts']!r}",
                ) from exc
            if to_dt is None:
                raise SlugHistoryCorruptionError(
                    slug_val,
                    f"project {legacy_id} row {row['id']} has invalid to_ts",
                )
            if to_dt <= from_dt:
                raise SlugHistoryCorruptionError(
                    slug_val,
                    f"project {legacy_id} row {row['id']} has non-positive interval "
                    f"[{row['from_ts']!r}, {row['to_ts']!r})",
                )
        parsed.append((int(row["id"]), slug_val, from_dt, to_dt))

    parsed.sort(key=lambda r: (r[2], r[3] or _DATETIME_MAX_UTC, r[0]))

    for idx in range(1, len(parsed)):
        prev_id, prev_slug, prev_from, prev_to = parsed[idx - 1]
        curr_id, curr_slug, curr_from, curr_to = parsed[idx]
        if intervals_overlap(prev_from, prev_to, curr_from, curr_to):
            raise SlugAmbiguityError(curr_slug, [legacy_id, legacy_id])
        if prev_to is None or prev_to < curr_from:
            raise SlugHistoryCorruptionError(
                curr_slug,
                f"project {legacy_id} has unexplained gap between row {prev_id} ({prev_slug!r}) "
                f"ending {format_canonical_utc(prev_to) if prev_to else None} and row {curr_id} "
                f"({curr_slug!r}) starting {format_canonical_utc(curr_from)}",
            )

    open_rows = [r for r in parsed if r[3] is None]
    if len(open_rows) > 1:
        raise SlugAmbiguityError(current_slug, [legacy_id] * len(open_rows))
    if not open_rows:
        raise SlugHistoryCorruptionError(
            current_slug,
            f"project {legacy_id} has no active open row in project_slug_history",
        )
    if open_rows[0][1] != current_slug:
        raise SlugHistoryCorruptionError(
            current_slug,
            f"project {legacy_id} projects.slug={current_slug!r} disagrees with active "
            f"project_slug_history slug={open_rows[0][1]!r}",
        )

    referenced_slugs = {r[1] for r in parsed} | {current_slug}
    for slug_val in sorted(referenced_slugs):
        _load_and_validate_slug_rows(conn, slug_val)

    return [(r[1], r[2], r[3]) for r in parsed]


def _load_and_validate_project_alias_timeline(
    conn: sqlite3.Connection,
    *,
    project_uid: str,
    current_slug: str,
) -> list[tuple[str, datetime, Optional[datetime]]]:
    """Validate one project_uid's legacy_slug alias timeline and global alias disjointness."""
    raw_rows = conn.execute(
        """
        SELECT alias_value, valid_from_utc, valid_to_utc
        FROM v2_entity_aliases
        WHERE entity_type = 'project' AND alias_kind = 'legacy_slug' AND entity_id = ?
        """,
        (project_uid,),
    ).fetchall()

    parsed: list[tuple[str, datetime, Optional[datetime], str]] = []
    for row in raw_rows:
        alias_val = row["alias_value"]
        if not isinstance(alias_val, str) or not alias_val:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=str(alias_val),
                detail=f"entity {project_uid!r} has empty legacy_slug alias_value",
            )
        try:
            from_dt = parse_utc(row["valid_from_utc"])
        except ValueError as exc:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=alias_val,
                detail=f"malformed valid_from_utc {row['valid_from_utc']!r} for entity {project_uid!r}",
            ) from exc
        if from_dt is None:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=alias_val,
                detail=f"NULL valid_from_utc for entity {project_uid!r}",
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
                    alias_value=alias_val,
                    detail=f"malformed valid_to_utc {row['valid_to_utc']!r} for entity {project_uid!r}",
                ) from exc
            if to_dt is None:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=alias_val,
                    detail=f"invalid valid_to_utc for entity {project_uid!r}",
                )
            if to_dt <= from_dt:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=alias_val,
                    detail=(
                        f"non-positive interval [{row['valid_from_utc']!r}, {row['valid_to_utc']!r}) "
                        f"for entity {project_uid!r}"
                    ),
                )
        parsed.append((alias_val, from_dt, to_dt, str(row["valid_from_utc"])))

    parsed.sort(key=lambda r: (r[1], r[2] or _DATETIME_MAX_UTC, r[0], r[3]))

    for idx in range(1, len(parsed)):
        prev_slug, prev_from, prev_to, _ = parsed[idx - 1]
        curr_slug, curr_from, curr_to, _ = parsed[idx]
        if intervals_overlap(prev_from, prev_to, curr_from, curr_to):
            raise AliasAmbiguityError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=curr_slug,
                candidate_entity_ids=[project_uid, project_uid],
            )
        if prev_to is None or prev_to < curr_from:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_slug",
                alias_value=curr_slug,
                detail=(
                    f"entity {project_uid!r} has unexplained gap between {prev_slug!r} ending "
                    f"{format_canonical_utc(prev_to) if prev_to else None} and {curr_slug!r} "
                    f"starting {format_canonical_utc(curr_from)}"
                ),
            )

    referenced_slugs = {r[0] for r in parsed} | {current_slug}
    for slug_val in sorted(referenced_slugs):
        _load_and_validate_alias_rows(
            conn,
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=slug_val,
        )

    return [(r[0], r[1], r[2]) for r in parsed]


def _sync_project_legacy_aliases(
    conn: sqlite3.Connection,
    *,
    legacy_id: int,
    project_uid: str,
    current_slug: str,
    created_dt: Optional[datetime],
    created_utc: str,
    had_prior_v2_project: bool,
    has_slug_history_table: bool,
    had_prior_slug_history: bool,
) -> int:
    """Validate and idempotently register legacy_project_id and legacy_slug aliases for one project.

    - Registers initial legacy_project_id and legacy_slug aliases only when genuinely absent.
    - Retains existing valid authoritative alias history without backdating or rewriting rows.
    - Fails closed on corrupt, ambiguous, conflicting, missing, or unexplained inconsistent
      history across projects, v2_projects, project_slug_history, and v2_entity_aliases.
    - Returns the number of newly registered project aliases (0, 1, or 2).
    """
    registered = 0

    # 1. Validate or register legacy_project_id alias (forward by alias_value and reverse by project_uid)
    legacy_id_str = str(legacy_id)
    pid_rows = _load_and_validate_alias_rows(
        conn,
        entity_type="project",
        alias_kind="legacy_project_id",
        alias_value=legacy_id_str,
    )
    uid_pid_rows = conn.execute(
        """
        SELECT alias_value, valid_from_utc, valid_to_utc
        FROM v2_entity_aliases
        WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND entity_id = ?
        ORDER BY alias_value ASC, valid_from_utc ASC
        """,
        (project_uid,),
    ).fetchall()
    if not had_prior_v2_project and (pid_rows or uid_pid_rows):
        orphan_values = sorted(
            {legacy_id_str for _ in pid_rows} | {str(r["alias_value"]) for r in uid_pid_rows}
        )
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_project_id",
            alias_value=legacy_id_str,
            detail=(
                f"legacy_project_id alias(es) {orphan_values!r} already exist for project "
                f"{legacy_id} ({project_uid!r}) even though v2_projects row was absent"
            ),
        )
    conflicting_uid_values = sorted(
        {str(r["alias_value"]) for r in uid_pid_rows if r["alias_value"] != legacy_id_str}
    )
    if conflicting_uid_values:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_project_id",
            alias_value=legacy_id_str,
            detail=(
                f"project {legacy_id} ({project_uid!r}) has conflicting legacy_project_id "
                f"alias value(s) {conflicting_uid_values!r}"
            ),
        )
    if not pid_rows:
        register_alias(
            conn,
            entity_type="project",
            entity_id=project_uid,
            alias_kind="legacy_project_id",
            alias_value=legacy_id_str,
            valid_from_utc=created_utc,
        )
        registered += 1
    else:
        wrong_owners = [r.entity_id for r in pid_rows if r.entity_id != project_uid]
        if wrong_owners:
            raise AliasConflictError(
                entity_type="project",
                alias_kind="legacy_project_id",
                alias_value=legacy_id_str,
                conflicting_entity_ids=wrong_owners,
                detail=(
                    f"legacy_project_id {legacy_id} points to {wrong_owners!r}, "
                    f"expected {project_uid!r}"
                ),
            )
        if len(pid_rows) != 1 or pid_rows[0].to_dt is not None:
            raise AliasHistoryCorruptionError(
                entity_type="project",
                alias_kind="legacy_project_id",
                alias_value=legacy_id_str,
                detail=(
                    f"legacy_project_id {legacy_id} for {project_uid!r} must have exactly one "
                    f"active open alias row, found {len(pid_rows)}"
                ),
            )

    # 2. Validate or register legacy_slug alias history
    alias_timeline = _load_and_validate_project_alias_timeline(
        conn,
        project_uid=project_uid,
        current_slug=current_slug,
    )
    if not had_prior_v2_project and alias_timeline:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=(
                f"legacy_slug alias history already exists for {project_uid!r} "
                f"even though v2_projects row for project {legacy_id} was absent"
            ),
        )

    slug_timeline: Optional[list[tuple[str, datetime, Optional[datetime]]]] = None
    if has_slug_history_table:
        slug_timeline = _load_and_validate_project_slug_timeline(
            conn,
            legacy_id=legacy_id,
            current_slug=current_slug,
        )
        if created_dt is not None and slug_timeline[0][1] != created_dt:
            raise SlugHistoryCorruptionError(
                current_slug,
                f"project {legacy_id} earliest project_slug_history start "
                f"{format_canonical_utc(slug_timeline[0][1])} disagrees with "
                f"projects.created_at {created_utc}",
            )

    if not alias_timeline:
        if slug_timeline is not None:
            if had_prior_v2_project and had_prior_slug_history:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=current_slug,
                    detail=(
                        f"project {legacy_id} ({project_uid!r}) already has v2_projects and "
                        f"project_slug_history rows but is missing legacy_slug aliases"
                    ),
                )
            if (
                len(slug_timeline) != 1
                or slug_timeline[0][2] is not None
                or slug_timeline[0][0] != current_slug
            ):
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=current_slug,
                    detail=(
                        f"project {legacy_id} ({project_uid!r}) has multi-step or non-initial "
                        f"project_slug_history without legacy_slug aliases; refusing to backdate "
                        f"or infer missing intervals"
                    ),
                )
            initial_from_utc = format_canonical_utc(slug_timeline[0][1])
        else:
            initial_from_utc = created_utc

        register_alias(
            conn,
            entity_type="project",
            entity_id=project_uid,
            alias_kind="legacy_slug",
            alias_value=current_slug,
            valid_from_utc=initial_from_utc,
        )
        registered += 1
        return registered

    # Existing legacy_slug alias history present: validate strictly rather than blindly skipping
    open_aliases = [item for item in alias_timeline if item[2] is None]
    if len(open_aliases) > 1:
        raise AliasAmbiguityError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            candidate_entity_ids=[project_uid] * len(open_aliases),
        )
    if not open_aliases:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=f"project {legacy_id} ({project_uid!r}) has no active open legacy_slug alias",
        )
    if open_aliases[0][0] != current_slug:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=(
                f"project {legacy_id} ({project_uid!r}) projects.slug={current_slug!r} disagrees "
                f"with active legacy_slug alias={open_aliases[0][0]!r}"
            ),
        )
    if created_dt is not None and alias_timeline[0][1] != created_dt:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=(
                f"project {legacy_id} ({project_uid!r}) earliest legacy_slug start "
                f"{format_canonical_utc(alias_timeline[0][1])} disagrees with "
                f"projects.created_at {created_utc}"
            ),
        )
    if slug_timeline is not None and alias_timeline != slug_timeline:
        raise AliasHistoryCorruptionError(
            entity_type="project",
            alias_kind="legacy_slug",
            alias_value=current_slug,
            detail=(
                f"project {legacy_id} ({project_uid!r}) legacy_slug alias timeline disagrees "
                f"with project_slug_history"
            ),
        )

    return registered


def sync_legacy_backfill(conn: sqlite3.Connection) -> dict[str, int]:
    """Idempotently backfill project_slug_history, v2_projects, and legacy aliases.

    Executes atomically inside an immediate write savepoint so concurrent calls
    serialize cleanly and any validation, corruption, conflict, or mid-write
    database error rolls back all-or-nothing.

    Never mutates any v1 table row, legacy numeric ID, legacy slug, or unknown
    legacy status value. Preserves existing valid post-rename alias history
    without backdating or rewriting historical rows, and rejects corrupt,
    ambiguous, conflicting, or inconsistent histories fail closed.

    Count semantics:
    - slug_history_inserted: newly inserted project_slug_history rows (0 on repeat).
    - v2_projects_inserted: newly inserted v2_projects rows (0 on repeat).
    - aliases_registered: newly registered project aliases (legacy_project_id and
      legacy_slug; 0 when existing valid project aliases are retained) PLUS
      non-slug legacy alias registrations processed (unchanged legacy semantics).
    - deploy_links_inserted: newly inserted v2_deploy_links rows (0 on repeat).
    """
    counts = {
        "slug_history_inserted": 0,
        "v2_projects_inserted": 0,
        "aliases_registered": 0,
        "deploy_links_inserted": 0,
    }

    with atomic_write_savepoint(conn, "sp_sync_legacy_backfill"):
        has_projects = _table_exists(conn, "projects")
        has_slug_history = _table_exists(conn, "project_slug_history")
        has_v2_projects = _table_exists(conn, "v2_projects")
        has_v2_aliases = _table_exists(conn, "v2_entity_aliases")

        prior_slug_history_project_ids: set[int] = set()
        if has_slug_history:
            prior_slug_history_project_ids = {
                int(r[0])
                for r in conn.execute(
                    "SELECT DISTINCT project_id FROM project_slug_history"
                ).fetchall()
            }

        # Fail closed BEFORE seeding project_slug_history if an already-tracked project
        # has legacy_slug aliases in v2_entity_aliases while missing project_slug_history.
        if has_projects and has_slug_history and has_v2_projects and has_v2_aliases:
            missing_hist = conn.execute(
                """
                SELECT p.id, p.slug, vp.project_uid
                FROM projects p
                JOIN v2_projects vp ON vp.legacy_project_id = p.id
                WHERE EXISTS (
                    SELECT 1 FROM v2_entity_aliases a
                    WHERE a.entity_type = 'project'
                      AND a.alias_kind = 'legacy_slug'
                      AND a.entity_id = vp.project_uid
                )
                AND NOT EXISTS (
                    SELECT 1 FROM project_slug_history h
                    WHERE h.project_id = p.id
                )
                ORDER BY p.id ASC
                LIMIT 1
                """
            ).fetchone()
            if missing_hist is not None:
                raise AliasHistoryCorruptionError(
                    entity_type="project",
                    alias_kind="legacy_slug",
                    alias_value=str(missing_hist["slug"]),
                    detail=(
                        f"project {missing_hist['id']} ({missing_hist['project_uid']}) has "
                        f"legacy_slug aliases in v2_entity_aliases but is missing "
                        f"project_slug_history rows"
                    ),
                )

        counts["slug_history_inserted"] = backfill_project_slug_history(conn)

        if not has_v2_projects or not has_v2_aliases:
            return counts

        now = utc_now()

        # 1. Projects -> v2_projects + validated legacy_project_id & legacy_slug aliases
        if has_projects:
            for row in conn.execute(
                "SELECT id, name, slug, status, notes, created_at, updated_at FROM projects ORDER BY id ASC"
            ).fetchall():
                legacy_id = int(row["id"])
                raw_slug = row["slug"]
                if not isinstance(raw_slug, str) or not raw_slug:
                    raise AliasError(f"legacy project {legacy_id} has empty slug")
                current_slug = raw_slug

                created_dt = parse_utc(row["created_at"]) if row["created_at"] is not None else None
                created_utc = format_canonical_utc(created_dt) if created_dt is not None else now
                updated_utc = normalize_utc(row["updated_at"]) or created_utc

                existing = conn.execute(
                    "SELECT project_uid FROM v2_projects WHERE legacy_project_id = ?",
                    (legacy_id,),
                ).fetchone()
                had_prior_v2_project = existing is not None
                if existing is None:
                    project_uid = deterministic_legacy_uid("project", "projects", legacy_id)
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
                    if cur.rowcount == 0:
                        raise AliasConflictError(
                            entity_type="project",
                            alias_kind="legacy_project_id",
                            alias_value=str(legacy_id),
                            detail=(
                                f"deterministic project_uid {project_uid!r} already exists "
                                f"without matching legacy_project_id={legacy_id}"
                            ),
                        )
                    counts["v2_projects_inserted"] += 1
                else:
                    project_uid = str(existing["project_uid"])

                counts["aliases_registered"] += _sync_project_legacy_aliases(
                    conn,
                    legacy_id=legacy_id,
                    project_uid=project_uid,
                    current_slug=current_slug,
                    created_dt=created_dt,
                    created_utc=created_utc,
                    had_prior_v2_project=had_prior_v2_project,
                    has_slug_history_table=has_slug_history,
                    had_prior_slug_history=(legacy_id in prior_slug_history_project_ids),
                )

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
        if _table_exists(conn, "deploy_history") and _table_exists(conn, "v2_deploy_links") and has_projects:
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
