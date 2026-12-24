"""Disposable SQLite WAL migration, rollback, backup, proved restore & replay rehearsal.

Operates exclusively inside caller-supplied temporary directories. Never touches
any repository or live database file.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any


V1_SEED_DDL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    slug        TEXT NOT NULL UNIQUE,
    status      TEXT NOT NULL DEFAULT 'development',
    created_at  TEXT NOT NULL DEFAULT '2026-12-24T00:00:00Z'
);

CREATE TABLE IF NOT EXISTS decisions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    summary     TEXT NOT NULL,
    disposition TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT '2026-12-24T00:00:00Z'
);
"""

V2_ADDITIVE_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     TEXT PRIMARY KEY,
    applied_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_artifacts (
    artifact_id TEXT PRIMARY KEY,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    kind        TEXT NOT NULL,
    summary     TEXT NOT NULL,
    purged      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS consumed_grants (
    grant_id       TEXT PRIMARY KEY,
    binding_digest TEXT NOT NULL,
    consumed_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_receipts (
    seq         INTEGER PRIMARY KEY,
    receipt_id  TEXT NOT NULL UNIQUE,
    ts_utc      TEXT NOT NULL,
    actor_id    TEXT NOT NULL,
    action      TEXT NOT NULL,
    decision    TEXT NOT NULL,
    reason      TEXT NOT NULL,
    prev_hash   TEXT NOT NULL,
    entry_hash  TEXT NOT NULL
);
"""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _receipt_hash(
    seq: int,
    receipt_id: str,
    ts_utc: str,
    actor_id: str,
    action: str,
    decision: str,
    reason: str,
    prev_hash: str,
) -> str:
    canonical = json.dumps(
        {
            "seq": seq,
            "receipt_id": receipt_id,
            "ts_utc": ts_utc,
            "actor_id": actor_id,
            "action": action,
            "decision": decision,
            "reason": reason,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def seed_disposable_v1_db(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(V1_SEED_DDL)
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?, ?, ?)",
            ("Synthetic Alpha", "syn-alpha-opt", "active"),
        )
        conn.execute(
            "INSERT INTO projects (name, slug, status) VALUES (?, ?, ?)",
            ("Synthetic Beta", "syn-beta-eval", "archived"),
        )
        conn.execute(
            "INSERT INTO decisions (project_id, summary, disposition) VALUES (?, ?, ?)",
            (1, "Accept negative ablation result without pass", "ACCEPTED"),
        )
        conn.commit()
        return _table_counts(conn, ["projects", "decisions"])
    finally:
        conn.close()


def _table_counts(conn: sqlite3.Connection, tables: list[str]) -> dict[str, int]:
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


def apply_v2_migration_idempotent(db_path: Path) -> dict[str, Any]:
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(V2_ADDITIVE_DDL)
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (?, ?)",
            ("v2.0.0-c005-r1-rehearsal", "2026-12-24T12:00:00Z"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO project_artifacts (artifact_id, project_id, kind, summary) VALUES (?, ?, ?, ?)",
            ("art-syn-001", 1, "report", "Synthetic negative result summary"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO consumed_grants (grant_id, binding_digest, consumed_at) VALUES (?, ?, ?)",
            ("grant-syn-00001", "a" * 64, "2026-12-24T12:01:00Z"),
        )

        # Insert 2 hash-chained audit receipts idempotently
        existing = conn.execute("SELECT COUNT(*) FROM audit_receipts").fetchone()[0]
        if existing == 0:
            prev = "0" * 64
            rows = [
                (1, "rcpt-db-000001", "2026-12-24T12:00:01Z", "user-syn-owner-01", "authorise", "ALLOW", "BOUND_GRANT_ISSUED"),
                (2, "rcpt-db-000002", "2026-12-24T12:01:00Z", "svc-syn-timire-01", "consume", "ALLOW", "ATOMIC_CLAIM_RECORDED"),
            ]
            for seq, rid, ts, actor, action, decision, reason in rows:
                ehash = _receipt_hash(seq, rid, ts, actor, action, decision, reason, prev)
                conn.execute(
                    """
                    INSERT INTO audit_receipts
                        (seq, receipt_id, ts_utc, actor_id, action, decision, reason, prev_hash, entry_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (seq, rid, ts, actor, action, decision, reason, prev, ehash),
                )
                prev = ehash
        conn.commit()
        return {
            "counts": _table_counts(
                conn,
                ["projects", "decisions", "schema_migrations", "project_artifacts", "consumed_grants", "audit_receipts"],
            ),
            "journal_mode": conn.execute("PRAGMA journal_mode").fetchone()[0],
        }
    finally:
        conn.close()


def online_wal_backup(src_db: Path, backup_db: Path) -> dict[str, Any]:
    """Perform an online SQLite WAL backup using sqlite3.Connection.backup and record SHA-256."""
    src = sqlite3.connect(str(src_db))
    dst = sqlite3.connect(str(backup_db))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()
    return {
        "backup_path": str(backup_db),
        "sha256": _sha256_file(backup_db),
        "size_bytes": backup_db.stat().st_size,
    }


def verify_and_restore_backup(
    backup_db: Path,
    expected_sha256: str,
    restored_db: Path,
) -> dict[str, Any]:
    actual_sha256 = _sha256_file(backup_db)
    if actual_sha256 != expected_sha256:
        return {
            "restored": False,
            "reason": "BACKUP_CHECKSUM_MISMATCH",
            "expected_sha256": expected_sha256,
            "actual_sha256": actual_sha256,
        }

    src = sqlite3.connect(str(backup_db))
    dst = sqlite3.connect(str(restored_db))
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()

    conn = sqlite3.connect(str(restored_db))
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            return {"restored": False, "reason": f"INTEGRITY_CHECK_FAILED:{integrity}"}
        chain_ok, bad_receipt = verify_db_audit_chain(conn)
        if not chain_ok:
            return {
                "restored": False,
                "reason": "AUDIT_HASH_CHAIN_BROKEN",
                "divergent_receipt_id": bad_receipt,
            }
        counts = _table_counts(
            conn,
            ["projects", "decisions", "schema_migrations", "project_artifacts", "consumed_grants", "audit_receipts"],
        )
        return {
            "restored": True,
            "reason": "PROVED_RESTORE_OK",
            "integrity": integrity,
            "counts": counts,
        }
    finally:
        conn.close()


def verify_db_audit_chain(conn: sqlite3.Connection) -> tuple[bool, str | None]:
    rows = conn.execute(
        "SELECT seq, receipt_id, ts_utc, actor_id, action, decision, reason, prev_hash, entry_hash "
        "FROM audit_receipts ORDER BY seq ASC"
    ).fetchall()
    prev = "0" * 64
    for seq, rid, ts, actor, action, decision, reason, prev_hash, entry_hash in rows:
        if prev_hash != prev:
            return False, rid
        expected = _receipt_hash(seq, rid, ts, actor, action, decision, reason, prev_hash)
        if entry_hash != expected:
            return False, rid
        prev = entry_hash
    return True, None


def attempt_post_restore_grant_replay(restored_db: Path, grant_id: str) -> tuple[bool, str]:
    conn = sqlite3.connect(str(restored_db))
    try:
        row = conn.execute("SELECT grant_id FROM consumed_grants WHERE grant_id = ?", (grant_id,)).fetchone()
        if row is not None:
            return False, "REPLAY_DENIED_GRANT_ALREADY_CONSUMED"
        return True, "NOT_PREVIOUSLY_CONSUMED"
    finally:
        conn.close()


def hard_purge_project_artifacts_preserve_audit(db_path: Path, project_id: int) -> dict[str, Any]:
    """Hard purge project artifacts while preserving minimal redacted audit receipt chain."""
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("DELETE FROM project_artifacts WHERE project_id = ?", (project_id,))
        last = conn.execute(
            "SELECT seq, entry_hash FROM audit_receipts ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        next_seq = (last[0] + 1) if last else 1
        prev_hash = last[1] if last else "0" * 64
        rid = f"rcpt-db-{next_seq:06d}"
        ts = "2026-12-24T12:05:00Z"
        ehash = _receipt_hash(
            next_seq, rid, ts, "user-syn-owner-01", "purge", "ALLOW", "PROJECT_ARTIFACTS_PURGED", prev_hash
        )
        conn.execute(
            """
            INSERT INTO audit_receipts
                (seq, receipt_id, ts_utc, actor_id, action, decision, reason, prev_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (next_seq, rid, ts, "user-syn-owner-01", "purge", "ALLOW", "PROJECT_ARTIFACTS_PURGED", prev_hash, ehash),
        )
        conn.commit()
        chain_ok, bad = verify_db_audit_chain(conn)
        remaining = conn.execute(
            "SELECT COUNT(*) FROM project_artifacts WHERE project_id = ?", (project_id,)
        ).fetchone()[0]
        return {"remaining_artifacts": remaining, "audit_chain_ok": chain_ok, "divergent_receipt_id": bad}
    finally:
        conn.close()
