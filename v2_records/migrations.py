"""
v2_records/migrations.py — Transactional versioned migration runner,
checksum verifier, and explicit rollback engine for disposable SQLite stores.

Uses SQLite explicit transactions (isolation_level=None + BEGIN IMMEDIATE)
so DDL and DML within each migration commit or roll back atomically.
"""

from __future__ import annotations

import sqlite3
from typing import Iterable, Optional

from v2_records.ids import utc_now
from v2_records.schema import (
    V1_ACTIVE_TABLES,
    V1_BASELINE_VERSION,
    V2_MIGRATIONS,
    VersionedMigration,
    ensure_ledger_tables,
    record_v1_baseline_marker,
    sync_legacy_backfill,
)


class MigrationError(RuntimeError):
    """Base error raised on migration failure or checksum mismatch."""


class MigrationChecksumError(MigrationError):
    """Raised when an applied migration's stored checksum disagrees with code."""


def _open_transactional_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=15000")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def apply_v2_migrations(
    db_path: str,
    *,
    legacy_migrations: Optional[list[str]] = None,
    migrations: Iterable[VersionedMigration] = V2_MIGRATIONS,
    actor: str = "system",
    run_backfill_sync: bool = True,
) -> dict:
    """Apply all pending versioned additive v2 migrations transactionally.

    Explicit offline/opt-in migration entry point for disposable SQLite stores;
    never invoked implicitly by ordinary v1 startup and does NOT authorise live
    or production migration (requires RIALU-009 qualification and separate owner
    authorisation).

    Each migration checks and applies inside its own BEGIN IMMEDIATE ... COMMIT
    transaction so concurrent invocations serialize cleanly and any failing SQL
    statement or hook rolls back atomically leaving zero partial tables,
    triggers, or ledger rows.
    """
    conn = _open_transactional_connection(db_path)
    applied_now: list[str] = []
    skipped_already_applied: list[str] = []
    backfill_summary: dict[str, int] = {}

    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            ensure_ledger_tables(conn)
            if legacy_migrations is not None:
                record_v1_baseline_marker(conn, legacy_migrations)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

        for mig in migrations:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT version, checksum, status FROM schema_migrations WHERE version = ?",
                    (mig.version,),
                ).fetchone()
                if existing is not None:
                    if existing["checksum"] != mig.checksum:
                        conn.execute(
                            """
                            INSERT INTO schema_migration_log
                                (version, action, checksum, occurred_at_utc, actor, detail)
                            VALUES (?, 'verify_failed', ?, ?, ?, ?)
                            """,
                            (
                                mig.version,
                                mig.checksum,
                                utc_now(),
                                actor,
                                f"Checksum mismatch: recorded={existing['checksum']} expected={mig.checksum}",
                            ),
                        )
                        conn.execute("COMMIT")
                        raise MigrationChecksumError(
                            f"Migration {mig.version!r} checksum mismatch: "
                            f"recorded={existing['checksum']}, expected={mig.checksum}"
                        )
                    conn.execute("COMMIT")
                    skipped_already_applied.append(mig.version)
                    continue

                for stmt in mig.up_sql:
                    conn.execute(stmt)
                if mig.post_up_hook is not None:
                    hook_result = mig.post_up_hook(conn)
                    if isinstance(hook_result, dict):
                        backfill_summary.update(hook_result)
                now = utc_now()
                conn.execute(
                    """
                    INSERT INTO schema_migrations
                        (version, description, checksum, applied_at_utc, reversible_plan, status)
                    VALUES (?, ?, ?, ?, ?, 'applied')
                    """,
                    (
                        mig.version,
                        mig.description,
                        mig.checksum,
                        now,
                        mig.reversible_plan,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO schema_migration_log
                        (version, action, checksum, occurred_at_utc, actor, detail)
                    VALUES (?, 'apply', ?, ?, ?, ?)
                    """,
                    (
                        mig.version,
                        mig.checksum,
                        now,
                        actor,
                        f"Applied {mig.version} ({len(mig.up_sql)} DDL statements)",
                    ),
                )
                conn.execute("COMMIT")
                applied_now.append(mig.version)
            except MigrationChecksumError:
                raise
            except Exception as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise MigrationError(f"Migration {mig.version!r} failed and was rolled back: {exc}") from exc

        if run_backfill_sync:
            conn.execute("BEGIN IMMEDIATE")
            try:
                sync_result = sync_legacy_backfill(conn)
                for k, v in sync_result.items():
                    backfill_summary[k] = backfill_summary.get(k, 0) + v
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

        return {
            "applied": applied_now,
            "already_applied": skipped_already_applied,
            "backfill": backfill_summary,
        }
    finally:
        conn.close()


def rollback_v2_migrations(
    db_path: str,
    *,
    target_version: Optional[str] = None,
    migrations: Iterable[VersionedMigration] = V2_MIGRATIONS,
    actor: str = "system",
    reason: str = "disposable_fixture_rollback",
) -> dict:
    """Roll back applied v2 migrations in reverse order down to target_version.

    If target_version is None (default), rolls back all applied v2 migrations
    while preserving all 23 v1 tables, v1_baseline_029, and recording explicit
    rollback provenance in schema_migration_log.
    """
    mig_list = list(migrations)
    if target_version is not None and target_version != V1_BASELINE_VERSION:
        known = {m.version for m in mig_list}
        if target_version not in known:
            raise MigrationError(f"Unknown rollback target_version: {target_version!r}")

    conn = _open_transactional_connection(db_path)
    rolled_back: list[str] = []
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            ensure_ledger_tables(conn)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

        for mig in reversed(mig_list):
            if target_version is not None and mig.version == target_version:
                break
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute(
                    "SELECT version, checksum FROM schema_migrations WHERE version = ?",
                    (mig.version,),
                ).fetchone()
                if existing is None:
                    conn.execute("COMMIT")
                    continue

                for stmt in mig.down_sql:
                    conn.execute(stmt)
                conn.execute(
                    "DELETE FROM schema_migrations WHERE version = ?",
                    (mig.version,),
                )
                now = utc_now()
                conn.execute(
                    """
                    INSERT INTO schema_migration_log
                        (version, action, checksum, occurred_at_utc, actor, detail)
                    VALUES (?, 'rollback', ?, ?, ?, ?)
                    """,
                    (
                        mig.version,
                        existing["checksum"],
                        now,
                        actor,
                        f"Rolled back {mig.version}: {reason}",
                    ),
                )
                conn.execute("COMMIT")
                rolled_back.append(mig.version)
            except Exception as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise MigrationError(
                    f"Rollback of {mig.version!r} failed and was aborted: {exc}"
                ) from exc

        fk_violations = [dict(r) for r in conn.execute("PRAGMA foreign_key_check").fetchall()]
        return {
            "rolled_back": rolled_back,
            "target_version": target_version or V1_BASELINE_VERSION,
            "foreign_key_violations": fk_violations,
        }
    finally:
        conn.close()


def get_applied_migrations(conn: sqlite3.Connection) -> list[dict]:
    """Return applied rows from schema_migrations ordered by version."""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone()
    if exists is None:
        return []
    rows = conn.execute(
        """
        SELECT version, description, checksum, applied_at_utc, reversible_plan, status
        FROM schema_migrations
        ORDER BY version ASC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def get_migration_log(conn: sqlite3.Connection) -> list[dict]:
    """Return append-only apply/rollback provenance entries from schema_migration_log."""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migration_log'"
    ).fetchone()
    if exists is None:
        return []
    rows = conn.execute(
        """
        SELECT id, version, action, checksum, occurred_at_utc, actor, detail
        FROM schema_migration_log
        ORDER BY id ASC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def verify_schema_integrity(conn: sqlite3.Connection) -> dict:
    """Verify foreign keys, integrity_check, v1 table presence, and v2 checksums."""
    fk_violations = [dict(r) for r in conn.execute("PRAGMA foreign_key_check").fetchall()]
    integrity_rows = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
    tables = {
        r[0]
        for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    missing_v1 = [t for t in V1_ACTIVE_TABLES if t not in tables]

    applied = {row["version"]: row["checksum"] for row in get_applied_migrations(conn)}
    checksum_mismatches: list[dict] = []
    for mig in V2_MIGRATIONS:
        if mig.version in applied and applied[mig.version] != mig.checksum:
            checksum_mismatches.append(
                {
                    "version": mig.version,
                    "recorded": applied[mig.version],
                    "expected": mig.checksum,
                }
            )

    ok = (
        not fk_violations
        and integrity_rows == ["ok"]
        and not missing_v1
        and not checksum_mismatches
    )
    return {
        "ok": ok,
        "foreign_key_violations": fk_violations,
        "integrity_check": integrity_rows,
        "missing_v1_tables": missing_v1,
        "checksum_mismatches": checksum_mismatches,
        "applied_versions": sorted(applied.keys()),
    }
