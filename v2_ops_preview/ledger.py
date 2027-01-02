"""
v2_ops_preview/ledger.py — Separate disposable SQLite transactional intent and
decision ledger for Wave 11 operations-preview (`ops-preview/0.1`).

BOUNDARY CONTRACT:
- Uses its OWN disposable SQLite database (zero v1/v2 schema migration, zero
  mutation of 23 v1 tables, 51 opt-in v2 tables, or 6 migration checksums).
- Immutable evidence snapshots and append-only decision/audit/correction logs.
- Proposal-only DEC-001 mapping (`dec001_state='proposal'`,
  `authority_mode='simulated_inert'`, `authority_conferred=0`,
  `dispatch_performed=0`).
- Strict `BEGIN IMMEDIATE` transactional serialization for deterministic
  concurrent double-submit, optimistic revision CAS, and atomic follow-on
  intent linkage with full rollback on crash/failure.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from typing import Any, Callable, Iterator, Optional

from v2_ops_preview.contracts import (
    FORBIDDEN_ENV_OVERRIDES,
    SQLITE_SIDECAR_SUFFIXES,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewNotFoundError,
    OpsPreviewValidationError,
    assert_no_secrets,
    canonical_json,
    new_preview_uid,
    payload_sha256,
    utc_now,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

OPS_PREVIEW_DDL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS ops_preview_evidence_snapshots (
        evidence_ref        TEXT PRIMARY KEY,
        brief_uid           TEXT NOT NULL,
        source              TEXT NOT NULL,
        git_ref             TEXT,
        git_commit          TEXT,
        report_path         TEXT,
        observed_at         TEXT,
        last_checked        TEXT,
        classification      TEXT NOT NULL,
        scientific_verdict  TEXT,
        failed_gates_json   TEXT NOT NULL,
        payload_json        TEXT NOT NULL,
        payload_sha256      TEXT NOT NULL,
        seeded_at_utc       TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_brief_state (
        brief_uid               TEXT PRIMARY KEY,
        project_uid             TEXT NOT NULL,
        programme_uid           TEXT NOT NULL DEFAULT '',
        access_classification   TEXT NOT NULL,
        revision                INTEGER NOT NULL DEFAULT 1,
        last_disposition        TEXT,
        last_receipt_uid        TEXT,
        linked_intent_uid       TEXT,
        revisit_at              TEXT,
        receipt_audited         INTEGER NOT NULL DEFAULT 0,
        updated_at_utc          TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_decision_events (
        event_uid               TEXT PRIMARY KEY,
        receipt_uid             TEXT NOT NULL UNIQUE,
        request_uid             TEXT NOT NULL,
        brief_uid               TEXT NOT NULL,
        project_uid             TEXT NOT NULL,
        programme_uid           TEXT NOT NULL DEFAULT '',
        evidence_ref            TEXT NOT NULL,
        disposition             TEXT NOT NULL,
        note                    TEXT,
        revisit_at              TEXT,
        linked_intent_uid       TEXT,
        prior_revision          INTEGER NOT NULL,
        new_revision            INTEGER NOT NULL,
        dec001_state            TEXT NOT NULL DEFAULT 'proposal' CHECK (dec001_state = 'proposal'),
        authority_mode          TEXT NOT NULL DEFAULT 'simulated_inert',
        authority_conferred     INTEGER NOT NULL DEFAULT 0 CHECK (authority_conferred = 0),
        dispatch_performed      INTEGER NOT NULL DEFAULT 0 CHECK (dispatch_performed = 0),
        actor_id                TEXT NOT NULL,
        actor_role              TEXT NOT NULL,
        access_classification   TEXT NOT NULL,
        recorded_at_utc         TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_work_intents (
        intent_uid                          TEXT PRIMARY KEY,
        receipt_uid                         TEXT NOT NULL UNIQUE,
        request_uid                         TEXT NOT NULL,
        project_uid                         TEXT,
        brief_uid                           TEXT,
        programme_uid                       TEXT,
        source_conversation_ref             TEXT,
        instruction                         TEXT NOT NULL,
        coder                               TEXT NOT NULL,
        worker                              TEXT NOT NULL,
        permission_profile                  TEXT NOT NULL,
        source_evidence_refs_json           TEXT NOT NULL,
        project_resolution_proposal_json    TEXT NOT NULL,
        repo_resolution_proposal_json       TEXT NOT NULL,
        staged_argv_json                    TEXT,
        status                              TEXT NOT NULL DEFAULT 'held' CHECK (status = 'held'),
        hold_reason                         TEXT NOT NULL,
        authority_conferred                 INTEGER NOT NULL DEFAULT 0 CHECK (authority_conferred = 0),
        dispatch_performed                  INTEGER NOT NULL DEFAULT 0 CHECK (dispatch_performed = 0),
        revision                            INTEGER NOT NULL DEFAULT 1,
        actor_id                            TEXT NOT NULL,
        actor_role                          TEXT NOT NULL,
        access_classification               TEXT NOT NULL,
        created_at_utc                      TEXT NOT NULL,
        updated_at_utc                      TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_drafts (
        draft_uid               TEXT PRIMARY KEY,
        brief_uid               TEXT,
        project_uid             TEXT,
        programme_uid           TEXT,
        payload_json            TEXT NOT NULL,
        actor_id                TEXT NOT NULL,
        access_classification   TEXT NOT NULL,
        created_at_utc          TEXT NOT NULL,
        updated_at_utc          TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_sessions (
        session_uid             TEXT PRIMARY KEY,
        is_simulated            INTEGER NOT NULL,
        brief_uid               TEXT NOT NULL,
        project_uid             TEXT NOT NULL,
        programme_uid           TEXT NOT NULL,
        worker_uid              TEXT NOT NULL,
        coder                   TEXT NOT NULL,
        model                   TEXT,
        native_session_ref      TEXT,
        worktree_ref            TEXT,
        worktree_generation     INTEGER NOT NULL DEFAULT 1,
        state                   TEXT NOT NULL,
        revision                INTEGER NOT NULL DEFAULT 1,
        observed_at             TEXT,
        source                  TEXT NOT NULL,
        capabilities_json       TEXT NOT NULL,
        auth_state              TEXT NOT NULL,
        access_classification   TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_session_intents (
        session_intent_uid      TEXT PRIMARY KEY,
        receipt_uid             TEXT NOT NULL UNIQUE,
        request_uid             TEXT NOT NULL,
        session_uid             TEXT NOT NULL,
        programme_uid           TEXT NOT NULL DEFAULT '',
        operation               TEXT NOT NULL,
        instruction             TEXT,
        target_coder            TEXT,
        target_worker           TEXT,
        linked_intent_uid       TEXT,
        binding_verified        INTEGER NOT NULL,
        safe_checkpoint_only    INTEGER NOT NULL DEFAULT 1,
        generic_sigstop_used    INTEGER NOT NULL DEFAULT 0 CHECK (generic_sigstop_used = 0),
        status                  TEXT NOT NULL,
        hold_reason             TEXT NOT NULL,
        prior_revision          INTEGER NOT NULL,
        new_revision            INTEGER NOT NULL,
        authority_conferred     INTEGER NOT NULL DEFAULT 0 CHECK (authority_conferred = 0),
        dispatch_performed      INTEGER NOT NULL DEFAULT 0 CHECK (dispatch_performed = 0),
        actor_id                TEXT NOT NULL,
        actor_role              TEXT NOT NULL,
        access_classification   TEXT NOT NULL,
        recorded_at_utc         TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_auth_intents (
        auth_intent_uid         TEXT PRIMARY KEY,
        receipt_uid             TEXT NOT NULL UNIQUE,
        request_uid             TEXT NOT NULL,
        worker_uid              TEXT NOT NULL,
        coder                   TEXT NOT NULL,
        account_ref             TEXT,
        method                  TEXT NOT NULL,
        challenge_meta_json     TEXT NOT NULL,
        status                  TEXT NOT NULL,
        reason                  TEXT NOT NULL,
        authority_conferred     INTEGER NOT NULL DEFAULT 0 CHECK (authority_conferred = 0),
        dispatch_performed      INTEGER NOT NULL DEFAULT 0 CHECK (dispatch_performed = 0),
        actor_id                TEXT NOT NULL,
        actor_role              TEXT NOT NULL,
        recorded_at_utc         TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_idempotency (
        endpoint                TEXT NOT NULL,
        scope_actor_key         TEXT NOT NULL,
        request_uid             TEXT NOT NULL,
        payload_sha256          TEXT NOT NULL,
        receipt_uid             TEXT,
        http_status             INTEGER NOT NULL,
        response_json           TEXT NOT NULL,
        created_at_utc          TEXT NOT NULL,
        PRIMARY KEY (endpoint, scope_actor_key, request_uid)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_corrections (
        correction_uid          TEXT PRIMARY KEY,
        target_table            TEXT NOT NULL,
        target_uid              TEXT NOT NULL,
        supersedes_event_uid    TEXT,
        reason                  TEXT NOT NULL,
        corrected_fields_json   TEXT NOT NULL,
        actor_id                TEXT NOT NULL,
        actor_role              TEXT NOT NULL,
        recorded_at_utc         TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_preview_audit_log (
        audit_id                INTEGER PRIMARY KEY AUTOINCREMENT,
        audit_uid               TEXT NOT NULL UNIQUE,
        endpoint                TEXT NOT NULL,
        request_uid             TEXT,
        receipt_uid             TEXT,
        outcome_status          TEXT NOT NULL,
        actor_id                TEXT NOT NULL,
        actor_role              TEXT NOT NULL,
        detail_json             TEXT NOT NULL,
        recorded_at_utc         TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_ops_dec_brief ON ops_preview_decision_events(brief_uid, recorded_at_utc)",
    "CREATE INDEX IF NOT EXISTS idx_ops_work_brief ON ops_preview_work_intents(brief_uid, created_at_utc)",
    "CREATE INDEX IF NOT EXISTS idx_ops_sess_intents ON ops_preview_session_intents(session_uid, recorded_at_utc)",
    "CREATE INDEX IF NOT EXISTS idx_ops_audit_rec ON ops_preview_audit_log(recorded_at_utc, audit_id)",
)


def _temp_root() -> Path:
    return Path(tempfile.gettempdir()).resolve()


def _reject_symlinks_under_root(target: Path, temp_root: Path) -> None:
    if os.path.islink(target):
        raise ValueError(f"Refusing symlink target for disposable ops preview DB: {target}")
    try:
        rel = target.relative_to(temp_root)
        cur = temp_root
    except ValueError:
        raw_tmp = Path(tempfile.gettempdir())
        try:
            rel = target.relative_to(raw_tmp)
        except ValueError as exc:
            raise ValueError(
                f"Disposable ops preview DB path must reside strictly inside temporary area {temp_root}: {target}"
            ) from exc
        cur = raw_tmp
    for part in rel.parts:
        cur = cur / part
        if os.path.islink(cur):
            raise ValueError(f"Refusing symlink component in disposable ops preview DB path: {cur}")


def cleanup_disposable_db_files(db_path: Path) -> None:
    for suffix in ("", *SQLITE_SIDECAR_SUFFIXES):
        candidate = Path(str(db_path) + suffix)
        try:
            if candidate.exists() and not candidate.is_symlink():
                candidate.unlink()
        except OSError:
            pass


def validate_and_create_disposable_ops_db_path(
    db_path: Optional[Path] = None,
    *,
    prefix: str = "rialu-ops-preview-",
    default_filename: str = "rialu_ops_preview.db",
) -> tuple[Path, Optional[tempfile.TemporaryDirectory[str]]]:
    """Fail-closed validation & exclusive 0o600 creation of a strictly disposable SQLite file."""
    for env_key in FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            raise ValueError(
                f"Refusing environment override {env_key!r}; ops preview uses strictly disposable storage."
            )

    if db_path is None:
        tmp_dir = tempfile.TemporaryDirectory(prefix=prefix)
        os.chmod(tmp_dir.name, 0o700)
        target = Path(tmp_dir.name) / default_filename
        fd = os.open(
            str(target),
            os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        os.close(fd)
        return target, tmp_dir

    raw = Path(db_path)
    if not str(raw).strip():
        raise ValueError("Disposable ops preview DB path must be non-empty.")
    if ".." in raw.parts:
        raise ValueError(f"Refusing path traversal ('..') in disposable ops preview DB path: {raw}")
    if not raw.is_absolute():
        raise ValueError(
            f"Refusing relative path for disposable ops preview DB (must be inside temp area): {raw}"
        )

    temp_root = _temp_root()
    _reject_symlinks_under_root(raw, temp_root)

    parent_resolved = raw.parent.resolve()
    try:
        parent_resolved.relative_to(temp_root)
    except ValueError as exc:
        raise ValueError(
            f"Refusing path outside disposable temp area {temp_root}: {raw}"
        ) from exc

    candidate = parent_resolved / raw.name
    for forbidden_root in (REPO_ROOT.resolve(), Path("/data")):
        try:
            candidate.relative_to(forbidden_root)
        except ValueError:
            pass
        else:
            raise ValueError(f"Refusing protected path inside {forbidden_root}: {raw}")

    if candidate.name.lower() == "rialu.db":
        raise ValueError(f"Refusing production DB filename 'rialu.db': {raw}")

    active_rialu_db = os.environ.get("RIALU_DB")
    if active_rialu_db and candidate == Path(active_rialu_db).resolve():
        raise ValueError(f"Refusing to overlap active RIALU_DB path: {raw}")

    if candidate.exists() or os.path.islink(candidate):
        raise FileExistsError(f"Refusing to open or overwrite pre-existing file: {candidate}")

    for suffix in SQLITE_SIDECAR_SUFFIXES:
        sidecar = Path(str(candidate) + suffix)
        if sidecar.exists() or os.path.islink(sidecar):
            raise FileExistsError(f"Refusing pre-existing SQLite sidecar: {sidecar}")

    candidate.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(
        str(candidate),
        os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    os.close(fd)
    return candidate, None


def init_disposable_ops_preview_db(
    db_path: Path,
    fixture_bundle: dict[str, Any],
    *,
    _already_created: bool = False,
) -> Path:
    """Create schema and seed immutable evidence snapshots, brief state, and sessions."""
    if not _already_created:
        validated_path, _ = validate_and_create_disposable_ops_db_path(db_path)
    else:
        validated_path = Path(db_path)

    conn = sqlite3.connect(str(validated_path), timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("BEGIN IMMEDIATE")
        for stmt in OPS_PREVIEW_DDL:
            conn.execute(stmt)

        now = str(fixture_bundle.get("as_of_utc") or utc_now())

        for ev in fixture_bundle.get("evidence_records", []):
            ev_copy = dict(ev)
            conn.execute(
                """
                INSERT OR IGNORE INTO ops_preview_evidence_snapshots (
                    evidence_ref, brief_uid, source, git_ref, git_commit, report_path,
                    observed_at, last_checked, classification, scientific_verdict,
                    failed_gates_json, payload_json, payload_sha256, seeded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ev["evidence_ref"]),
                    str(ev["brief_uid"]),
                    str(ev.get("source") or "unknown"),
                    ev.get("ref"),
                    ev.get("commit"),
                    ev.get("report_path"),
                    ev.get("observed_at"),
                    ev.get("last_checked"),
                    str(ev.get("classification") or "unverified"),
                    ev.get("verdict"),
                    canonical_json(list(ev.get("failed_gates") or [])),
                    canonical_json(ev_copy),
                    payload_sha256(ev_copy),
                    now,
                ),
            )

        project_programmes = {
            str(p["project_uid"]): str(p.get("programme_uid") or "")
            for p in fixture_bundle.get("projects", [])
        }
        for brf in fixture_bundle.get("brief_registrations", []):
            p_uid = str(brf["project_uid"])
            conn.execute(
                """
                INSERT OR IGNORE INTO ops_preview_brief_state (
                    brief_uid, project_uid, programme_uid, access_classification, revision,
                    last_disposition, last_receipt_uid, linked_intent_uid,
                    revisit_at, receipt_audited, updated_at_utc
                ) VALUES (?, ?, ?, ?, 1, NULL, NULL, NULL, NULL, 0, ?)
                """,
                (
                    str(brf["brief_uid"]),
                    p_uid,
                    project_programmes.get(p_uid, ""),
                    str(brf.get("access_classification") or "internal"),
                    now,
                ),
            )

        for ses in fixture_bundle.get("sessions", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO ops_preview_sessions (
                    session_uid, is_simulated, brief_uid, project_uid, programme_uid,
                    worker_uid, coder, model, native_session_ref, worktree_ref,
                    worktree_generation, state, revision, observed_at, source,
                    capabilities_json, auth_state, access_classification
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ses["session_uid"]),
                    1 if ses.get("is_simulated") else 0,
                    str(ses["brief_uid"]),
                    str(ses["project_uid"]),
                    str(ses["programme_uid"]),
                    str(ses["worker_uid"]),
                    str(ses["coder"]),
                    ses.get("model"),
                    ses.get("native_session_ref"),
                    ses.get("worktree_ref"),
                    int(ses.get("worktree_generation") or 1),
                    str(ses["state"]),
                    int(ses.get("revision") or 1),
                    ses.get("observed_at"),
                    str(ses["source"]),
                    canonical_json(list(ses.get("capabilities") or [])),
                    str(ses.get("auth_state") or "unknown"),
                    str(ses.get("access_classification") or "internal"),
                ),
            )

        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        conn.close()
        if not _already_created:
            cleanup_disposable_db_files(validated_path)
        raise
    else:
        conn.close()
    return validated_path


class OpsPreviewLedger:
    """Transactional SQLite ledger for the disposable operations-preview seam."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")
        return conn

    @contextmanager
    def write_transaction(self) -> Iterator[sqlite3.Connection]:
        """Serialize concurrent writes deterministically with BEGIN IMMEDIATE."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            conn.close()

    @contextmanager
    def read_connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    # ── Idempotency Helpers (called inside write_transaction) ────────────────

    def lookup_idempotency(
        self,
        conn: sqlite3.Connection,
        *,
        endpoint: str,
        scope_actor_key: str,
        request_uid: str,
        payload_digest: str,
    ) -> Optional[tuple[int, dict[str, Any]]]:
        row = conn.execute(
            """
            SELECT payload_sha256, http_status, response_json
            FROM ops_preview_idempotency
            WHERE endpoint = ? AND scope_actor_key = ? AND request_uid = ?
            """,
            (endpoint, scope_actor_key, request_uid),
        ).fetchone()
        if row is None:
            return None
        if row["payload_sha256"] != payload_digest:
            raise OpsPreviewConflictError(
                f"Idempotency conflict: request_uid {request_uid!r} was already submitted "
                "with a different canonical payload."
            )
        resp = json.loads(row["response_json"])
        resp["deduplicated"] = True
        return int(row["http_status"]), resp

    def store_idempotency(
        self,
        conn: sqlite3.Connection,
        *,
        endpoint: str,
        scope_actor_key: str,
        request_uid: str,
        payload_digest: str,
        receipt_uid: Optional[str],
        http_status: int,
        response_payload: dict[str, Any],
        now_utc: str,
    ) -> None:
        conn.execute(
            """
            INSERT INTO ops_preview_idempotency (
                endpoint, scope_actor_key, request_uid, payload_sha256,
                receipt_uid, http_status, response_json, created_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                endpoint,
                scope_actor_key,
                request_uid,
                payload_digest,
                receipt_uid,
                int(http_status),
                canonical_json(response_payload),
                now_utc,
            ),
        )

    def append_audit(
        self,
        conn: sqlite3.Connection,
        *,
        endpoint: str,
        request_uid: Optional[str],
        receipt_uid: Optional[str],
        outcome_status: str,
        actor_id: str,
        actor_role: str,
        detail: dict[str, Any],
        now_utc: str,
    ) -> str:
        assert_no_secrets(detail)
        audit_uid = new_preview_uid("aud")
        conn.execute(
            """
            INSERT INTO ops_preview_audit_log (
                audit_uid, endpoint, request_uid, receipt_uid, outcome_status,
                actor_id, actor_role, detail_json, recorded_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_uid,
                endpoint,
                request_uid,
                receipt_uid,
                outcome_status,
                actor_id,
                actor_role,
                canonical_json(detail),
                now_utc,
            ),
        )
        return audit_uid

    # ── Read Projections ─────────────────────────────────────────────────────

    def get_all_brief_states(self) -> dict[str, dict[str, Any]]:
        with self.read_connection() as conn:
            rows = conn.execute("SELECT * FROM ops_preview_brief_state").fetchall()
            return {
                str(r["brief_uid"]): {
                    "brief_uid": str(r["brief_uid"]),
                    "project_uid": str(r["project_uid"]),
                    "access_classification": str(r["access_classification"]),
                    "revision": int(r["revision"]),
                    "last_disposition": r["last_disposition"],
                    "last_receipt_uid": r["last_receipt_uid"],
                    "linked_intent_uid": r["linked_intent_uid"],
                    "revisit_at": r["revisit_at"],
                    "receipt_audited": bool(r["receipt_audited"]),
                    "updated_at_utc": str(r["updated_at_utc"]),
                }
                for r in rows
            }

    def get_evidence_snapshots(self) -> dict[str, dict[str, Any]]:
        with self.read_connection() as conn:
            rows = conn.execute("SELECT * FROM ops_preview_evidence_snapshots").fetchall()
            out: dict[str, dict[str, Any]] = {}
            for r in rows:
                d = dict(r)
                d["failed_gates"] = json.loads(d["failed_gates_json"])
                d["payload"] = json.loads(d["payload_json"])
                out[str(r["evidence_ref"])] = d
            return out

    def list_decision_events(
        self,
        *,
        allowed_classifications: frozenset[str],
        allowed_programmes: Optional[frozenset[str]] = None,
        brief_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        disposition: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            clauses: list[str] = []
            params: list[Any] = []
            if brief_uid:
                clauses.append("brief_uid = ?")
                params.append(brief_uid)
            if project_uid:
                clauses.append("project_uid = ?")
                params.append(project_uid)
            if disposition:
                clauses.append("disposition = ?")
                params.append(disposition)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(
                f"""
                SELECT * FROM ops_preview_decision_events
                {where}
                ORDER BY recorded_at_utc ASC, event_uid ASC
                """,
                params,
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                if str(r["access_classification"]) not in allowed_classifications:
                    continue
                if allowed_programmes is not None and str(r["programme_uid"]) not in allowed_programmes:
                    continue
                d = dict(r)
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                d["simulated_preview_record"] = True
                out.append(d)
            return out

    def list_work_intents(
        self,
        *,
        allowed_classifications: frozenset[str],
        allowed_programmes: Optional[frozenset[str]] = None,
        caller_actor_id: Optional[str] = None,
        brief_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            clauses: list[str] = []
            params: list[Any] = []
            if brief_uid:
                clauses.append("brief_uid = ?")
                params.append(brief_uid)
            if project_uid:
                clauses.append("project_uid = ?")
                params.append(project_uid)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(
                f"""
                SELECT * FROM ops_preview_work_intents
                {where}
                ORDER BY created_at_utc ASC, intent_uid ASC
                """,
                params,
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                if str(r["access_classification"]) not in allowed_classifications:
                    continue
                if allowed_programmes is not None:
                    prg = r["programme_uid"]
                    if prg is not None and str(prg) != "":
                        if str(prg) not in allowed_programmes:
                            continue
                    else:
                        # Unassigned project-free work intents are visible only to owner or their creator
                        if caller_actor_id is None or str(r["actor_id"]) != caller_actor_id:
                            continue
                d = dict(r)
                d["source_evidence_refs"] = json.loads(d.pop("source_evidence_refs_json"))
                d["project_resolution_proposal"] = json.loads(d.pop("project_resolution_proposal_json"))
                d["repo_resolution_proposal"] = json.loads(d.pop("repo_resolution_proposal_json"))
                d["staged_argv"] = json.loads(d.pop("staged_argv_json")) if d["staged_argv_json"] else None
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                out.append(d)
            return out

    def list_sessions(
        self,
        *,
        allowed_classifications: frozenset[str],
        allowed_programmes: Optional[frozenset[str]] = None,
    ) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ops_preview_sessions ORDER BY is_simulated ASC, session_uid ASC"
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                if str(r["access_classification"]) not in allowed_classifications:
                    continue
                if allowed_programmes is not None and str(r["programme_uid"]) not in allowed_programmes:
                    continue
                d = dict(r)
                d["is_simulated"] = bool(d["is_simulated"])
                d["capabilities"] = json.loads(d.pop("capabilities_json"))
                out.append(d)
            return out

    def get_session(self, session_uid: str) -> Optional[dict[str, Any]]:
        with self.read_connection() as conn:
            row = conn.execute(
                "SELECT * FROM ops_preview_sessions WHERE session_uid = ?",
                (session_uid,),
            ).fetchone()
            if row is None:
                return None
            d = dict(row)
            d["is_simulated"] = bool(d["is_simulated"])
            d["capabilities"] = json.loads(d.pop("capabilities_json"))
            return d

    def list_session_intents(
        self,
        *,
        allowed_classifications: frozenset[str],
        allowed_programmes: Optional[frozenset[str]] = None,
        session_uid: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            if session_uid:
                rows = conn.execute(
                    """
                    SELECT si.*, COALESCE(NULLIF(si.programme_uid, ''), s.programme_uid, '') AS resolved_programme_uid
                    FROM ops_preview_session_intents si
                    LEFT JOIN ops_preview_sessions s ON s.session_uid = si.session_uid
                    WHERE si.session_uid = ?
                    ORDER BY si.recorded_at_utc ASC, si.session_intent_uid ASC
                    """,
                    (session_uid,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT si.*, COALESCE(NULLIF(si.programme_uid, ''), s.programme_uid, '') AS resolved_programme_uid
                    FROM ops_preview_session_intents si
                    LEFT JOIN ops_preview_sessions s ON s.session_uid = si.session_uid
                    ORDER BY si.recorded_at_utc ASC, si.session_intent_uid ASC
                    """
                ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                if str(r["access_classification"]) not in allowed_classifications:
                    continue
                if allowed_programmes is not None and str(r["resolved_programme_uid"]) not in allowed_programmes:
                    continue
                d = dict(r)
                d["programme_uid"] = str(d.pop("resolved_programme_uid"))
                d["binding_verified"] = bool(d["binding_verified"])
                d["safe_checkpoint_only"] = bool(d["safe_checkpoint_only"])
                d["generic_sigstop_used"] = bool(d["generic_sigstop_used"])
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                out.append(d)
            return out

    def find_receipt_raw(self, receipt_uid: str) -> Optional[tuple[str, dict[str, Any]]]:
        """Locate a raw receipt record across decision, work, session, and auth intent tables."""
        with self.read_connection() as conn:
            row = conn.execute(
                "SELECT * FROM ops_preview_decision_events WHERE receipt_uid = ?",
                (receipt_uid,),
            ).fetchone()
            if row is not None:
                d = dict(row)
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                d["simulated_preview_record"] = True
                return "decision_event", d

            row = conn.execute(
                "SELECT * FROM ops_preview_work_intents WHERE receipt_uid = ?",
                (receipt_uid,),
            ).fetchone()
            if row is not None:
                d = dict(row)
                d["source_evidence_refs"] = json.loads(d.pop("source_evidence_refs_json"))
                d["project_resolution_proposal"] = json.loads(d.pop("project_resolution_proposal_json"))
                d["repo_resolution_proposal"] = json.loads(d.pop("repo_resolution_proposal_json"))
                d["staged_argv"] = json.loads(d.pop("staged_argv_json")) if d["staged_argv_json"] else None
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                return "work_intent", d

            row = conn.execute(
                """
                SELECT si.*, COALESCE(NULLIF(si.programme_uid, ''), s.programme_uid, '') AS resolved_programme_uid
                FROM ops_preview_session_intents si
                LEFT JOIN ops_preview_sessions s ON s.session_uid = si.session_uid
                WHERE si.receipt_uid = ?
                """,
                (receipt_uid,),
            ).fetchone()
            if row is not None:
                d = dict(row)
                d["programme_uid"] = str(d.pop("resolved_programme_uid"))
                d["binding_verified"] = bool(d["binding_verified"])
                d["safe_checkpoint_only"] = bool(d["safe_checkpoint_only"])
                d["generic_sigstop_used"] = bool(d["generic_sigstop_used"])
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                return "session_intent", d

            row = conn.execute(
                "SELECT * FROM ops_preview_auth_intents WHERE receipt_uid = ?",
                (receipt_uid,),
            ).fetchone()
            if row is not None:
                d = dict(row)
                d["challenge_metadata"] = json.loads(d.pop("challenge_meta_json"))
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                return "auth_intent", d

            return None

    def list_auth_intents(self) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ops_preview_auth_intents ORDER BY recorded_at_utc ASC, auth_intent_uid ASC"
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["challenge_metadata"] = json.loads(d.pop("challenge_meta_json"))
                d["authority_conferred"] = 0
                d["dispatch_performed"] = False
                out.append(d)
            return out

    def list_audit_log(self) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ops_preview_audit_log ORDER BY audit_id ASC"
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["detail"] = json.loads(d.pop("detail_json"))
                out.append(d)
            return out

    def list_corrections(self) -> list[dict[str, Any]]:
        with self.read_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ops_preview_corrections ORDER BY recorded_at_utc ASC, correction_uid ASC"
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["corrected_fields"] = json.loads(d.pop("corrected_fields_json"))
                out.append(d)
            return out

    # ── Transactional Writes ─────────────────────────────────────────────────

    def insert_work_intent_in_tx(
        self,
        conn: sqlite3.Connection,
        *,
        request_uid: str,
        project_uid: Optional[str],
        brief_uid: Optional[str],
        programme_uid: Optional[str] = None,
        source_conversation_ref: Optional[str],
        instruction: str,
        coder: str,
        worker: str,
        permission_profile: str,
        source_evidence_refs: list[str],
        project_resolution_proposal: dict[str, Any],
        repo_resolution_proposal: dict[str, Any],
        staged_argv: Optional[dict[str, Any]],
        hold_reason: str,
        actor_id: str,
        actor_role: str,
        access_classification: str,
        now_utc: str,
    ) -> tuple[str, str]:
        intent_uid = new_preview_uid("wrkint")
        receipt_uid = new_preview_uid("rcpt")
        conn.execute(
            """
            INSERT INTO ops_preview_work_intents (
                intent_uid, receipt_uid, request_uid, project_uid, brief_uid, programme_uid,
                source_conversation_ref, instruction, coder, worker, permission_profile,
                source_evidence_refs_json, project_resolution_proposal_json,
                repo_resolution_proposal_json, staged_argv_json, status, hold_reason,
                authority_conferred, dispatch_performed, revision, actor_id, actor_role,
                access_classification, created_at_utc, updated_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'held', ?, 0, 0, 1, ?, ?, ?, ?, ?)
            """,
            (
                intent_uid,
                receipt_uid,
                request_uid,
                project_uid,
                brief_uid,
                programme_uid,
                source_conversation_ref,
                instruction,
                coder,
                worker,
                permission_profile,
                canonical_json(source_evidence_refs),
                canonical_json(project_resolution_proposal),
                canonical_json(repo_resolution_proposal),
                canonical_json(staged_argv) if staged_argv is not None else None,
                hold_reason,
                actor_id,
                actor_role,
                access_classification,
                now_utc,
                now_utc,
            ),
        )
        return intent_uid, receipt_uid

    def record_review_decision_in_tx(
        self,
        conn: sqlite3.Connection,
        *,
        request_uid: str,
        brief_uid: str,
        project_uid: str,
        programme_uid: str = "",
        expected_revision: int,
        evidence_ref: str,
        disposition: str,
        note: Optional[str],
        revisit_at: Optional[str],
        actor_id: str,
        actor_role: str,
        access_classification: str,
        now_utc: str,
        follow_on_builder: Optional[Callable[[sqlite3.Connection], tuple[str, str]]] = None,
        fault_injector: Optional[Callable[[str], None]] = None,
    ) -> dict[str, Any]:
        """Atomically verify CAS revision, write decision event, optional linked work intent,
        audit entry, and update brief state. Rolls back completely on any error."""
        row = conn.execute(
            "SELECT * FROM ops_preview_brief_state WHERE brief_uid = ?",
            (brief_uid,),
        ).fetchone()
        if row is None:
            raise OpsPreviewNotFoundError(f"Brief {brief_uid!r} not found in ledger.")

        current_rev = int(row["revision"])
        if current_rev != expected_revision:
            raise OpsPreviewConflictError(
                f"Stale revision on {brief_uid!r}: expected {expected_revision}, current {current_rev}.",
                current_revision=current_rev,
            )

        new_rev = current_rev + 1
        event_uid = new_preview_uid("decevt")
        receipt_uid = new_preview_uid("rcpt")
        resolved_programme = programme_uid or str(row["programme_uid"] or "")

        # Insert decision event first (before linked follow-on intent so fault injection tests full rollback!)
        conn.execute(
            """
            INSERT INTO ops_preview_decision_events (
                event_uid, receipt_uid, request_uid, brief_uid, project_uid, programme_uid,
                evidence_ref, disposition, note, revisit_at, linked_intent_uid,
                prior_revision, new_revision, dec001_state, authority_mode,
                authority_conferred, dispatch_performed, actor_id, actor_role,
                access_classification, recorded_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, 'proposal', 'simulated_inert', 0, 0, ?, ?, ?, ?)
            """,
            (
                event_uid,
                receipt_uid,
                request_uid,
                brief_uid,
                project_uid,
                resolved_programme,
                evidence_ref,
                disposition,
                note,
                revisit_at,
                current_rev,
                new_rev,
                actor_id,
                actor_role,
                access_classification,
                now_utc,
            ),
        )

        linked_intent_uid: Optional[str] = None
        linked_intent_receipt_uid: Optional[str] = None
        if follow_on_builder is not None:
            if fault_injector is not None:
                fault_injector("before_follow_on_linkage")
            linked_intent_uid, linked_intent_receipt_uid = follow_on_builder(conn)
            if fault_injector is not None:
                fault_injector("after_follow_on_linkage")
            conn.execute(
                "UPDATE ops_preview_decision_events SET linked_intent_uid = ? WHERE event_uid = ?",
                (linked_intent_uid, event_uid),
            )

        # CAS update on brief state
        cur = conn.execute(
            """
            UPDATE ops_preview_brief_state
            SET revision = ?,
                last_disposition = ?,
                last_receipt_uid = ?,
                linked_intent_uid = ?,
                revisit_at = ?,
                receipt_audited = 1,
                updated_at_utc = ?
            WHERE brief_uid = ? AND revision = ?
            """,
            (
                new_rev,
                disposition,
                receipt_uid,
                linked_intent_uid,
                revisit_at,
                now_utc,
                brief_uid,
                current_rev,
            ),
        )
        if cur.rowcount != 1:
            raise OpsPreviewConflictError(
                f"Concurrent modification detected on brief {brief_uid!r}.",
                current_revision=current_rev,
            )

        self.append_audit(
            conn,
            endpoint="/review-intents",
            request_uid=request_uid,
            receipt_uid=receipt_uid,
            outcome_status="recorded_demo",
            actor_id=actor_id,
            actor_role=actor_role,
            detail={
                "brief_uid": brief_uid,
                "disposition": disposition,
                "evidence_ref": evidence_ref,
                "linked_intent_uid": linked_intent_uid,
                "dec001_state": "proposal",
                "authority_conferred": 0,
            },
            now_utc=now_utc,
        )

        return {
            "event_uid": event_uid,
            "receipt_uid": receipt_uid,
            "new_revision": new_rev,
            "linked_intent_uid": linked_intent_uid,
            "linked_intent_receipt_uid": linked_intent_receipt_uid,
        }

    # ── Drafts (never mutate brief attention or history on cancel) ───────────

    def save_draft(
        self,
        *,
        brief_uid: Optional[str],
        project_uid: Optional[str],
        programme_uid: Optional[str] = None,
        payload: dict[str, Any],
        actor_id: str,
        access_classification: str,
        draft_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        assert_no_secrets(payload)
        now = utc_now()
        with self.write_transaction() as conn:
            uid = draft_uid or new_preview_uid("drf")
            existing = conn.execute(
                "SELECT draft_uid, actor_id FROM ops_preview_drafts WHERE draft_uid = ?",
                (uid,),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO ops_preview_drafts (
                        draft_uid, brief_uid, project_uid, programme_uid, payload_json,
                        actor_id, access_classification, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uid,
                        brief_uid,
                        project_uid,
                        programme_uid,
                        canonical_json(payload),
                        actor_id,
                        access_classification,
                        now,
                        now,
                    ),
                )
            else:
                if str(existing["actor_id"]) != actor_id:
                    raise OpsPreviewAccessDeniedError(
                        f"Cross-actor draft modification denied for draft {uid!r}; "
                        "draft is owned by a different actor and was left unmodified."
                    )
                cur = conn.execute(
                    """
                    UPDATE ops_preview_drafts
                    SET payload_json = ?, updated_at_utc = ?
                    WHERE draft_uid = ? AND actor_id = ?
                    """,
                    (canonical_json(payload), now, uid, actor_id),
                )
                if cur.rowcount != 1:
                    raise OpsPreviewAccessDeniedError(
                        f"Unable to update draft {uid!r} for actor {actor_id!r}."
                    )
            return {
                "draft_uid": uid,
                "brief_uid": brief_uid,
                "project_uid": project_uid,
                "programme_uid": programme_uid,
                "payload": payload,
                "status": "draft_saved",
                "updated_at_utc": now,
            }

    def cancel_draft(self, *, draft_uid: str, actor_id: str, actor_role: str) -> dict[str, Any]:
        now = utc_now()
        with self.write_transaction() as conn:
            row = conn.execute(
                "SELECT * FROM ops_preview_drafts WHERE draft_uid = ?",
                (draft_uid,),
            ).fetchone()
            if row is None:
                raise OpsPreviewNotFoundError(f"Draft {draft_uid!r} not found for actor.")
            if str(row["actor_id"]) != actor_id:
                raise OpsPreviewAccessDeniedError(
                    f"Cross-actor draft cancellation denied for draft {draft_uid!r}; "
                    "draft is owned by a different actor."
                )
            conn.execute("DELETE FROM ops_preview_drafts WHERE draft_uid = ? AND actor_id = ?", (draft_uid, actor_id))
            self.append_audit(
                conn,
                endpoint="/drafts/cancel",
                request_uid=None,
                receipt_uid=None,
                outcome_status="draft_cancelled",
                actor_id=actor_id,
                actor_role=actor_role,
                detail={"draft_uid": draft_uid, "brief_uid": row["brief_uid"], "attention_preserved": True},
                now_utc=now,
            )
            return {
                "draft_uid": draft_uid,
                "cancelled": True,
                "brief_uid": row["brief_uid"],
                "attention_unchanged": True,
            }

    # ── Append-Only Corrections ──────────────────────────────────────────────

    def record_correction(
        self,
        *,
        target_table: str,
        target_uid: str,
        reason: str,
        corrected_fields: dict[str, Any],
        actor_id: str,
        actor_role: str,
        supersedes_event_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        if not reason or not reason.strip():
            raise OpsPreviewValidationError("Correction reason is required.")
        assert_no_secrets(corrected_fields)
        now = utc_now()
        uid = new_preview_uid("cor")
        with self.write_transaction() as conn:
            conn.execute(
                """
                INSERT INTO ops_preview_corrections (
                    correction_uid, target_table, target_uid, supersedes_event_uid,
                    reason, corrected_fields_json, actor_id, actor_role, recorded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    target_table,
                    target_uid,
                    supersedes_event_uid,
                    reason.strip(),
                    canonical_json(corrected_fields),
                    actor_id,
                    actor_role,
                    now,
                ),
            )
            self.append_audit(
                conn,
                endpoint="/corrections",
                request_uid=None,
                receipt_uid=uid,
                outcome_status="recorded_demo",
                actor_id=actor_id,
                actor_role=actor_role,
                detail={"correction_uid": uid, "target_table": target_table, "target_uid": target_uid},
                now_utc=now,
            )
        return {
            "correction_uid": uid,
            "target_table": target_table,
            "target_uid": target_uid,
            "supersedes_event_uid": supersedes_event_uid,
            "reason": reason.strip(),
            "corrected_fields": corrected_fields,
            "original_record_preserved": True,
            "recorded_at_utc": now,
        }
