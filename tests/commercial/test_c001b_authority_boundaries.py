"""
tests/commercial/test_c001b_authority_boundaries.py

RIALU-C001-B (W2/W3/G3) — Isolated synthetic security acceptance test harness
for single-organisation, local-first Rialu commercial governance boundaries.

BOUNDARY NOTICE:
  - Test-only contract simulation under tests/commercial/ (no competing runtime
    production code; aligns with RIALU-000, RIALU-000-R1, RIALU-008, and Timire
    authority separation without replacing or preempting active v2 tracks).
  - Uses synthetic generic identities, deterministic FakeClock, disposable
    SQLite storage (tmp_path), and standard cryptography Ed25519 signatures.
  - Zero network listeners, zero subprocesses, zero live credentials, zero
    production services touched.
  - Passing this offline contract harness demonstrates boundary feasibility
    within the model ONLY; it is NOT a live production security clearance.
"""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives import serialization


# ---------------------------------------------------------------------------
# Deterministic clock & canonical signing helpers (standard Ed25519)
# ---------------------------------------------------------------------------


class FakeClock:
    def __init__(self, start_ts: int = 1_798_100_000) -> None:
        self._now = start_ts

    def now(self) -> int:
        return self._now

    def advance(self, seconds: int) -> int:
        self._now += seconds
        return self._now


def _canonical_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sign_payload(priv: Ed25519PrivateKey, payload: dict[str, Any]) -> str:
    sig = priv.sign(_canonical_bytes(payload))
    return base64.urlsafe_b64encode(sig).decode("ascii")


def _verify_payload(pub: Ed25519PublicKey, payload: dict[str, Any], sig_b64: str) -> bool:
    try:
        sig = base64.urlsafe_b64decode(sig_b64.encode("ascii"))
        pub.verify(sig, _canonical_bytes(payload))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def _pub_to_b64(pub: Ed25519PublicKey) -> str:
    raw = pub.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _pub_from_b64(b64: str) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(base64.urlsafe_b64decode(b64.encode("ascii")))


# ---------------------------------------------------------------------------
# Synthetic Single-Org Local-First Authority Contract Model (Test-Only)
# ---------------------------------------------------------------------------


ALLOWED_ACTIONS = frozenset(
    {
        "read",
        "propose",
        "authorise",
        "claim",
        "execute",
        "interact",
        "stop",
        "quarantine",
        "revoke",
        "resume_worker",
        "release_lockdown",
        "publish",
    }
)

ROLE_ALLOWED_ACTIONS: dict[str, frozenset[str]] = {
    "owner": frozenset(
        {
            "read",
            "propose",
            "authorise",
            "interact",
            "stop",
            "quarantine",
            "revoke",
            "resume_worker",
            "release_lockdown",
        }
    ),
    "assistant": frozenset({"read", "propose"}),
    "view_plane": frozenset({"read", "propose"}),
    "scheduler": frozenset({"read", "claim"}),
    "worker": frozenset({"read", "execute", "stop", "quarantine"}),
    "publisher": frozenset({"read", "publish"}),
}

SENSITIVE_REDACT_KEYS = frozenset({"secret", "token", "password", "raw_prompt", "private_key"})


@dataclass
class DecisionResult:
    allowed: bool
    reason: str
    receipt_id: str
    details: dict[str, Any] = field(default_factory=dict)


class DurableAuthorityStore:
    """SQLite-backed durable state simulating a local-first single-org authority."""

    def __init__(self, db_path: Path, org_id: str = "org-alpha") -> None:
        self.db_path = Path(db_path)
        self.org_id = org_id
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS org_state (
                    org_id TEXT PRIMARY KEY,
                    fleet_lockdown INTEGER NOT NULL DEFAULT 0,
                    publication_frozen INTEGER NOT NULL DEFAULT 0,
                    auth_synced_at INTEGER NOT NULL DEFAULT 0,
                    emergency_epoch INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS principals (
                    principal_id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS devices (
                    device_id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    pub_key_b64 TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS worker_credentials (
                    token_hash TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    worker_id TEXT NOT NULL,
                    scopes TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS workers (
                    worker_id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    reachable INTEGER NOT NULL DEFAULT 1,
                    quarantined INTEGER NOT NULL DEFAULT 0,
                    pending_restriction INTEGER NOT NULL DEFAULT 0,
                    running_job_id TEXT
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    job_id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    brief_rev TEXT NOT NULL,
                    repo_commit TEXT NOT NULL,
                    target_worker TEXT NOT NULL,
                    tool_spec TEXT NOT NULL,
                    resource_limit TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'held'
                );
                CREATE TABLE IF NOT EXISTS grants (
                    grant_id TEXT PRIMARY KEY,
                    nonce TEXT NOT NULL UNIQUE,
                    org_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_worker TEXT NOT NULL,
                    binding_digest TEXT NOT NULL,
                    issued_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    epoch INTEGER NOT NULL,
                    claimed INTEGER NOT NULL DEFAULT 0,
                    executed INTEGER NOT NULL DEFAULT 0,
                    revoked INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS claims (
                    claim_id TEXT PRIMARY KEY,
                    grant_id TEXT NOT NULL UNIQUE,
                    job_id TEXT NOT NULL,
                    target_worker TEXT NOT NULL,
                    claimed_at INTEGER NOT NULL,
                    consumed INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS starts (
                    start_id TEXT PRIMARY KEY,
                    grant_id TEXT NOT NULL UNIQUE,
                    claim_id TEXT NOT NULL UNIQUE,
                    job_id TEXT NOT NULL,
                    worker_id TEXT NOT NULL,
                    started_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_receipts (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    receipt_id TEXT NOT NULL UNIQUE,
                    occurred_at INTEGER NOT NULL,
                    actor_id TEXT NOT NULL,
                    device_id TEXT,
                    action TEXT NOT NULL,
                    target TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "INSERT OR IGNORE INTO org_state (org_id, fleet_lockdown, publication_frozen, auth_synced_at, emergency_epoch) VALUES (?, 0, 0, 0, 0)",
                (self.org_id,),
            )

    def backup_to(self, backup_path: Path) -> None:
        with self._lock, self._connect() as src:
            dst = sqlite3.connect(str(backup_path))
            try:
                src.backup(dst)
            finally:
                dst.close()

    def restore_from(self, backup_path: Path) -> None:
        with self._lock:
            shutil.copy2(backup_path, self.db_path)
            for suffix in ("-wal", "-shm"):
                sidecar = Path(f"{self.db_path}{suffix}")
                if sidecar.exists():
                    sidecar.unlink()

    def append_receipt(
        self,
        conn: sqlite3.Connection,
        *,
        occurred_at: int,
        actor_id: str,
        device_id: str | None,
        action: str,
        target: str,
        allowed: bool,
        reason: str,
    ) -> str:
        receipt_id = f"rcpt-{uuid.uuid4().hex[:12]}"
        prev = conn.execute(
            "SELECT entry_hash FROM audit_receipts ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        prev_hash = prev["entry_hash"] if prev else "GENESIS"
        decision = "ALLOW" if allowed else "DENY"
        body = {
            "receipt_id": receipt_id,
            "occurred_at": occurred_at,
            "actor_id": actor_id,
            "device_id": device_id or "",
            "action": action,
            "target": target,
            "decision": decision,
            "reason": reason,
            "prev_hash": prev_hash,
        }
        entry_hash = hashlib.sha256(_canonical_bytes(body)).hexdigest()
        conn.execute(
            """
            INSERT INTO audit_receipts
                (receipt_id, occurred_at, actor_id, device_id, action, target, decision, reason, prev_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (receipt_id, occurred_at, actor_id, device_id, action, target, decision, reason, prev_hash, entry_hash),
        )
        return receipt_id

    def verify_receipt_chain(self) -> tuple[bool, int]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM audit_receipts ORDER BY seq ASC").fetchall()
        expected_prev = "GENESIS"
        for row in rows:
            if row["prev_hash"] != expected_prev:
                return False, len(rows)
            body = {
                "receipt_id": row["receipt_id"],
                "occurred_at": row["occurred_at"],
                "actor_id": row["actor_id"],
                "device_id": row["device_id"] or "",
                "action": row["action"],
                "target": row["target"],
                "decision": row["decision"],
                "reason": row["reason"],
                "prev_hash": row["prev_hash"],
            }
            if hashlib.sha256(_canonical_bytes(body)).hexdigest() != row["entry_hash"]:
                return False, len(rows)
            expected_prev = row["entry_hash"]
        return True, len(rows)


class SyntheticAuthorityController:
    """
    Contract evaluator enforcing local-first single-org trust boundaries.
    """

    def __init__(
        self,
        store: DurableAuthorityStore,
        clock: FakeClock,
        *,
        max_auth_staleness_s: int = 300,
    ) -> None:
        self.store = store
        self.clock = clock
        self.max_auth_staleness_s = max_auth_staleness_s
        self.view_plane_available = True
        self.scheduler_available = True

    def sync_authority_state(self) -> None:
        with self.store._lock, self.store._connect() as conn:
            conn.execute(
                "UPDATE org_state SET auth_synced_at = ? WHERE org_id = ?",
                (self.clock.now(), self.store.org_id),
            )

    def _is_auth_fresh(self, conn: sqlite3.Connection) -> bool:
        row = conn.execute(
            "SELECT auth_synced_at FROM org_state WHERE org_id = ?",
            (self.store.org_id,),
        ).fetchone()
        if not row or row["auth_synced_at"] <= 0:
            return False
        return (self.clock.now() - row["auth_synced_at"]) <= self.max_auth_staleness_s

    @staticmethod
    def compute_binding_digest(spec: dict[str, Any]) -> str:
        bound = {
            "org_id": spec["org_id"],
            "project_id": spec["project_id"],
            "job_id": spec["job_id"],
            "brief_rev": spec["brief_rev"],
            "repo_commit": spec["repo_commit"],
            "target_worker": spec["target_worker"],
            "tool_spec": spec["tool_spec"],
            "resource_limit": spec["resource_limit"],
        }
        return hashlib.sha256(_canonical_bytes(bound)).hexdigest()

    def _deny(
        self,
        conn: sqlite3.Connection,
        *,
        actor_id: str,
        device_id: str | None,
        action: str,
        target: str,
        reason: str,
        details: dict[str, Any] | None = None,
    ) -> DecisionResult:
        rcpt = self.store.append_receipt(
            conn,
            occurred_at=self.clock.now(),
            actor_id=actor_id,
            device_id=device_id,
            action=action,
            target=target,
            allowed=False,
            reason=reason,
        )
        return DecisionResult(False, reason, rcpt, details or {})

    def _verify_principal(
        self, conn: sqlite3.Connection, actor_id: str, action: str, org_id: str
    ) -> tuple[bool, str, str]:
        if action not in ALLOWED_ACTIONS:
            return False, "", "UNSPECIFIED_ACTION"
        if org_id != self.store.org_id:
            return False, "", "CROSS_ORG_DENIED"
        row = conn.execute(
            "SELECT role, revoked, org_id FROM principals WHERE principal_id = ?",
            (actor_id,),
        ).fetchone()
        if not row:
            return False, "", "UNKNOWN_PRINCIPAL"
        if row["org_id"] != self.store.org_id:
            return False, "", "CROSS_ORG_DENIED"
        if row["revoked"]:
            return False, "", "PRINCIPAL_REVOKED"
        role = row["role"]
        if action not in ROLE_ALLOWED_ACTIONS.get(role, frozenset()):
            return False, role, "ROLE_ACTION_DENIED"
        return True, role, "OK"

    def _verify_owner_device_signature(
        self,
        conn: sqlite3.Connection,
        *,
        owner_id: str,
        device_id: str,
        payload: dict[str, Any],
        signature: str,
        surface: str,
        allowed_surfaces: frozenset[str],
    ) -> tuple[bool, str]:
        if surface not in allowed_surfaces:
            return False, "UNTRUSTED_SURFACE"
        dev = conn.execute(
            "SELECT owner_id, org_id, pub_key_b64, revoked FROM devices WHERE device_id = ?",
            (device_id,),
        ).fetchone()
        if not dev:
            return False, "UNENROLLED_DEVICE"
        if dev["org_id"] != self.store.org_id or dev["owner_id"] != owner_id:
            return False, "WRONG_DEVICE_OWNER"
        if dev["revoked"]:
            return False, "DEVICE_REVOKED"
        pub = _pub_from_b64(dev["pub_key_b64"])
        if not _verify_payload(pub, payload, signature):
            return False, "INVALID_DEVICE_SIGNATURE"
        return True, "OK"

    # -- Proposal (untrusted view plane or assistant; always arrives HELD) --

    def propose_job(
        self,
        *,
        actor_id: str,
        org_id: str,
        proposal: dict[str, Any],
        surface: str = "view_plane",
    ) -> DecisionResult:
        # Strip any untrusted caller-supplied approval/claim/secret fields
        clean = {k: v for k, v in proposal.items() if k not in SENSITIVE_REDACT_KEYS}
        job_id = str(clean.get("job_id", "unknown-job"))
        with self.store._lock, self.store._connect() as conn:
            ok, _, reason = self._verify_principal(conn, actor_id, "propose", org_id)
            if not ok:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="propose", target=job_id, reason=reason)
            proj = conn.execute(
                "SELECT org_id FROM projects WHERE project_id = ?",
                (clean.get("project_id", ""),),
            ).fetchone()
            if not proj or proj["org_id"] != self.store.org_id:
                return self._deny(
                    conn, actor_id=actor_id, device_id=None, action="propose", target=job_id, reason="CROSS_PROJECT_DENIED"
                )
            # Proposals ALWAYS arrive held regardless of forged flags in payload
            conn.execute(
                """
                INSERT INTO proposals
                    (job_id, org_id, project_id, brief_rev, repo_commit, target_worker, tool_spec, resource_limit, state)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'held')
                """,
                (
                    job_id,
                    org_id,
                    clean["project_id"],
                    clean["brief_rev"],
                    clean["repo_commit"],
                    clean["target_worker"],
                    clean["tool_spec"],
                    clean["resource_limit"],
                ),
            )
            rcpt = self.store.append_receipt(
                conn,
                occurred_at=self.clock.now(),
                actor_id=actor_id,
                device_id=None,
                action="propose",
                target=job_id,
                allowed=True,
                reason="PROPOSAL_HELD",
            )
            return DecisionResult(True, "PROPOSAL_HELD", rcpt, {"state": "held", "surface": surface})

    # -- Owner private approval (mints single-use bound grant) --------------

    def authorise_job(
        self,
        *,
        actor_id: str,
        device_id: str,
        org_id: str,
        surface: str,
        grant_request: dict[str, Any],
        signature: str,
        ttl_seconds: int = 300,
    ) -> DecisionResult:
        job_id = str(grant_request.get("job_id", "unknown-job"))
        with self.store._lock, self.store._connect() as conn:
            ok, _, reason = self._verify_principal(conn, actor_id, "authorise", org_id)
            if not ok:
                return self._deny(conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason=reason)
            if not self._is_auth_fresh(conn):
                return self._deny(
                    conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason="STALE_AUTH_STATE"
                )
            state = conn.execute(
                "SELECT fleet_lockdown, emergency_epoch FROM org_state WHERE org_id = ?",
                (self.store.org_id,),
            ).fetchone()
            if state["fleet_lockdown"]:
                return self._deny(
                    conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason="FLEET_LOCKDOWN_ACTIVE"
                )
            dev_ok, dev_reason = self._verify_owner_device_signature(
                conn,
                owner_id=actor_id,
                device_id=device_id,
                payload=grant_request,
                signature=signature,
                surface=surface,
                allowed_surfaces=frozenset({"private_control"}),
            )
            if not dev_ok:
                return self._deny(conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason=dev_reason)

            prop = conn.execute("SELECT * FROM proposals WHERE job_id = ?", (job_id,)).fetchone()
            if not prop:
                return self._deny(conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason="UNKNOWN_PROPOSAL")
            expected_digest = self.compute_binding_digest(dict(prop))
            if grant_request.get("binding_digest") != expected_digest:
                return self._deny(
                    conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason="GRANT_BINDING_MISMATCH"
                )

            nonce = grant_request["nonce"]
            existing = conn.execute("SELECT 1 FROM grants WHERE nonce = ?", (nonce,)).fetchone()
            if existing:
                return self._deny(conn, actor_id=actor_id, device_id=device_id, action="authorise", target=job_id, reason="NONCE_REPLAYED")

            grant_id = f"grant-{uuid.uuid4().hex[:12]}"
            now = self.clock.now()
            expires_at = now + ttl_seconds
            conn.execute(
                """
                INSERT INTO grants
                    (grant_id, nonce, org_id, project_id, job_id, action, target_worker, binding_digest, issued_at, expires_at, epoch)
                VALUES (?, ?, ?, ?, ?, 'execute', ?, ?, ?, ?, ?)
                """,
                (
                    grant_id,
                    nonce,
                    org_id,
                    prop["project_id"],
                    job_id,
                    prop["target_worker"],
                    expected_digest,
                    now,
                    expires_at,
                    state["emergency_epoch"],
                ),
            )
            rcpt = self.store.append_receipt(
                conn,
                occurred_at=now,
                actor_id=actor_id,
                device_id=device_id,
                action="authorise",
                target=job_id,
                allowed=True,
                reason="GRANT_ISSUED",
            )
            return DecisionResult(
                True,
                "GRANT_ISSUED",
                rcpt,
                {
                    "grant_id": grant_id,
                    "nonce": nonce,
                    "binding_digest": expected_digest,
                    "expires_at": expires_at,
                    "target_worker": prop["target_worker"],
                },
            )

    # -- Timire Scheduler Claim (atomic, single-use) ------------------------

    def claim_grant(
        self,
        *,
        actor_id: str,
        org_id: str,
        grant_id: str,
        surface: str = "private_control",
    ) -> DecisionResult:
        with self.store._lock, self.store._connect() as conn:
            ok, _, reason = self._verify_principal(conn, actor_id, "claim", org_id)
            if not ok:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason=reason)
            if surface != "private_control":
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="UNTRUSTED_SURFACE")
            if not self.scheduler_available:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="SCHEDULER_UNAVAILABLE")
            if not self._is_auth_fresh(conn):
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="STALE_AUTH_STATE")
            state = conn.execute(
                "SELECT fleet_lockdown, emergency_epoch FROM org_state WHERE org_id = ?",
                (self.store.org_id,),
            ).fetchone()
            if state["fleet_lockdown"]:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="FLEET_LOCKDOWN_ACTIVE")

            grant = conn.execute("SELECT * FROM grants WHERE grant_id = ?", (grant_id,)).fetchone()
            if not grant:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="MISSING_APPROVAL")
            if grant["revoked"] or grant["epoch"] != state["emergency_epoch"]:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="APPROVAL_REVOKED")
            if self.clock.now() > grant["expires_at"]:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="GRANT_EXPIRED")

            worker = conn.execute("SELECT * FROM workers WHERE worker_id = ?", (grant["target_worker"],)).fetchone()
            if not worker or worker["quarantined"] or worker["pending_restriction"]:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="WORKER_QUARANTINED")

            # Atomic single-use claim transition
            cur = conn.execute(
                "UPDATE grants SET claimed = 1 WHERE grant_id = ? AND claimed = 0 AND revoked = 0",
                (grant_id,),
            )
            if cur.rowcount != 1:
                return self._deny(conn, actor_id=actor_id, device_id=None, action="claim", target=grant_id, reason="GRANT_REPLAYED")

            claim_id = f"claim-{uuid.uuid4().hex[:12]}"
            now = self.clock.now()
            conn.execute(
                "INSERT INTO claims (claim_id, grant_id, job_id, target_worker, claimed_at) VALUES (?, ?, ?, ?, ?)",
                (claim_id, grant_id, grant["job_id"], grant["target_worker"], now),
            )
            rcpt = self.store.append_receipt(
                conn,
                occurred_at=now,
                actor_id=actor_id,
                device_id=None,
                action="claim",
                target=grant["job_id"],
                allowed=True,
                reason="TIMIRE_CLAIMED",
            )
            return DecisionResult(True, "TIMIRE_CLAIMED", rcpt, {"claim_id": claim_id, "grant_id": grant_id})

    # -- Worker Pre-Launch Recheck & Execution ------------------------------

    def worker_execute(
        self,
        *,
        worker_id: str,
        worker_token: str,
        org_id: str,
        grant_id: str | None,
        claim_id: str | None,
        workload_spec: dict[str, Any],
        caller_claims_approved: bool = False,  # Ignored intentionally (untrusted)
    ) -> DecisionResult:
        _ = caller_claims_approved  # Untrusted caller flags never confer authority
        job_id = str(workload_spec.get("job_id", "unknown-job"))
        with self.store._lock, self.store._connect() as conn:
            ok, _, reason = self._verify_principal(conn, worker_id, "execute", org_id)
            if not ok:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason=reason)

            # Verify least-privilege scoped worker credential
            tok_hash = hashlib.sha256(worker_token.encode("utf-8")).hexdigest()
            cred = conn.execute(
                "SELECT worker_id, org_id, scopes, revoked FROM worker_credentials WHERE token_hash = ?",
                (tok_hash,),
            ).fetchone()
            if not cred or cred["revoked"]:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="INVALID_WORKER_CREDENTIAL")
            if cred["org_id"] != self.store.org_id or cred["worker_id"] != worker_id:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="WRONG_WORKER_CREDENTIAL")
            if "worker:execute" not in cred["scopes"].split(","):
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="SCOPE_DENIED")

            if not self._is_auth_fresh(conn):
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="STALE_AUTH_STATE")
            state = conn.execute(
                "SELECT fleet_lockdown, emergency_epoch FROM org_state WHERE org_id = ?",
                (self.store.org_id,),
            ).fetchone()
            if state["fleet_lockdown"]:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="FLEET_LOCKDOWN_ACTIVE")

            worker = conn.execute("SELECT * FROM workers WHERE worker_id = ?", (worker_id,)).fetchone()
            if not worker or worker["quarantined"] or worker["pending_restriction"]:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="WORKER_QUARANTINED")

            if not grant_id:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="MISSING_APPROVAL")
            grant = conn.execute("SELECT * FROM grants WHERE grant_id = ?", (grant_id,)).fetchone()
            if not grant:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="MISSING_APPROVAL")
            if grant["revoked"] or grant["epoch"] != state["emergency_epoch"]:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="APPROVAL_REVOKED")
            if self.clock.now() > grant["expires_at"]:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="GRANT_EXPIRED")
            if grant["target_worker"] != worker_id:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="WRONG_TARGET_WORKER")

            # Verify matching authoritative Timire claim exists
            if not claim_id:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="MISSING_TIMIRE_CLAIM")
            claim = conn.execute(
                "SELECT * FROM claims WHERE claim_id = ? AND grant_id = ?",
                (claim_id, grant_id),
            ).fetchone()
            if not claim or claim["target_worker"] != worker_id:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="MISSING_TIMIRE_CLAIM")

            # Recompute binding digest against actual workload spec presented at launch
            actual_digest = self.compute_binding_digest(workload_spec)
            if actual_digest != grant["binding_digest"]:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="GRANT_BINDING_MISMATCH")

            # Atomic single-start transition
            cur = conn.execute(
                "UPDATE grants SET executed = 1 WHERE grant_id = ? AND executed = 0 AND claimed = 1 AND revoked = 0",
                (grant_id,),
            )
            if cur.rowcount != 1:
                return self._deny(conn, actor_id=worker_id, device_id=None, action="execute", target=job_id, reason="GRANT_REPLAYED")

            conn.execute("UPDATE claims SET consumed = 1 WHERE claim_id = ?", (claim_id,))
            start_id = f"start-{uuid.uuid4().hex[:12]}"
            now = self.clock.now()
            conn.execute(
                "INSERT INTO starts (start_id, grant_id, claim_id, job_id, worker_id, started_at) VALUES (?, ?, ?, ?, ?, ?)",
                (start_id, grant_id, claim_id, job_id, worker_id, now),
            )
            conn.execute(
                "UPDATE workers SET running_job_id = ? WHERE worker_id = ?",
                (job_id, worker_id),
            )
            rcpt = self.store.append_receipt(
                conn,
                occurred_at=now,
                actor_id=worker_id,
                device_id=None,
                action="execute",
                target=job_id,
                allowed=True,
                reason="WORKLOAD_STARTED",
            )
            return DecisionResult(True, "WORKLOAD_STARTED", rcpt, {"start_id": start_id})

    # -- Direct Private Emergency Controls (works without view plane/scheduler) --

    def direct_emergency_stop_and_lockdown(
        self,
        *,
        owner_id: str,
        device_id: str,
        org_id: str,
        surface: str,
        target_workers: list[str],
        command_payload: dict[str, Any],
        signature: str,
    ) -> DecisionResult:
        with self.store._lock, self.store._connect() as conn:
            ok, _, reason = self._verify_principal(conn, owner_id, "stop", org_id)
            if not ok:
                return self._deny(conn, actor_id=owner_id, device_id=device_id, action="stop", target="fleet", reason=reason)
            dev_ok, dev_reason = self._verify_owner_device_signature(
                conn,
                owner_id=owner_id,
                device_id=device_id,
                payload=command_payload,
                signature=signature,
                surface=surface,
                allowed_surfaces=frozenset({"private_control", "worker_direct_emergency"}),
            )
            if not dev_ok:
                return self._deny(conn, actor_id=owner_id, device_id=device_id, action="stop", target="fleet", reason=dev_reason)

            # Activate fleet lockdown, increment emergency epoch (invalidating pre-emergency grants)
            conn.execute(
                "UPDATE org_state SET fleet_lockdown = 1, emergency_epoch = emergency_epoch + 1 WHERE org_id = ?",
                (self.store.org_id,),
            )
            conn.execute("UPDATE grants SET revoked = 1 WHERE executed = 0")

            dispositions: dict[str, dict[str, Any]] = {}
            for wid in target_workers:
                w = conn.execute("SELECT * FROM workers WHERE worker_id = ?", (wid,)).fetchone()
                if not w:
                    dispositions[wid] = {"status": "unknown", "confirmed": False}
                    continue
                if w["reachable"]:
                    conn.execute(
                        "UPDATE workers SET quarantined = 1, pending_restriction = 0, running_job_id = NULL WHERE worker_id = ?",
                        (wid,),
                    )
                    dispositions[wid] = {"status": "acknowledged", "confirmed": True}
                else:
                    # Unreachable: NEVER report confirmed; persist pending restriction across restart
                    conn.execute(
                        "UPDATE workers SET pending_restriction = 1 WHERE worker_id = ?",
                        (wid,),
                    )
                    dispositions[wid] = {"status": "unreachable", "confirmed": False}

            rcpt = self.store.append_receipt(
                conn,
                occurred_at=self.clock.now(),
                actor_id=owner_id,
                device_id=device_id,
                action="stop",
                target=",".join(target_workers),
                allowed=True,
                reason="EMERGENCY_LOCKDOWN_APPLIED",
            )
            return DecisionResult(True, "EMERGENCY_LOCKDOWN_APPLIED", rcpt, {"dispositions": dispositions})

    def reconnect_worker(self, worker_id: str) -> dict[str, Any]:
        with self.store._lock, self.store._connect() as conn:
            w = conn.execute("SELECT * FROM workers WHERE worker_id = ?", (worker_id,)).fetchone()
            lockdown = conn.execute(
                "SELECT fleet_lockdown FROM org_state WHERE org_id = ?", (self.store.org_id,)
            ).fetchone()["fleet_lockdown"]
            if w["pending_restriction"] or lockdown:
                conn.execute(
                    "UPDATE workers SET reachable = 1, quarantined = 1, pending_restriction = 0 WHERE worker_id = ?",
                    (worker_id,),
                )
                return {"worker_id": worker_id, "quarantined": True, "reconciled_restriction": True}
            conn.execute("UPDATE workers SET reachable = 1 WHERE worker_id = ?", (worker_id,))
            return {"worker_id": worker_id, "quarantined": bool(w["quarantined"]), "reconciled_restriction": False}

    def scoped_recovery(
        self,
        *,
        owner_id: str,
        device_id: str,
        org_id: str,
        surface: str,
        action: str,  # "resume_worker" or "release_lockdown"
        target: str,
        payload: dict[str, Any],
        signature: str,
    ) -> DecisionResult:
        with self.store._lock, self.store._connect() as conn:
            ok, _, reason = self._verify_principal(conn, owner_id, action, org_id)
            if not ok:
                return self._deny(conn, actor_id=owner_id, device_id=device_id, action=action, target=target, reason=reason)
            if not self._is_auth_fresh(conn):
                return self._deny(conn, actor_id=owner_id, device_id=device_id, action=action, target=target, reason="STALE_AUTH_STATE")
            dev_ok, dev_reason = self._verify_owner_device_signature(
                conn,
                owner_id=owner_id,
                device_id=device_id,
                payload=payload,
                signature=signature,
                surface=surface,
                allowed_surfaces=frozenset({"private_control"}),
            )
            if not dev_ok:
                return self._deny(conn, actor_id=owner_id, device_id=device_id, action=action, target=target, reason=dev_reason)

            # Distinct scopes: resume_worker NEVER clears fleet_lockdown; release_lockdown NEVER clears worker quarantine
            if action == "resume_worker":
                conn.execute("UPDATE workers SET quarantined = 0 WHERE worker_id = ?", (target,))
                reason_ok = "WORKER_RESUMED"
            elif action == "release_lockdown":
                conn.execute("UPDATE org_state SET fleet_lockdown = 0 WHERE org_id = ?", (self.store.org_id,))
                reason_ok = "LOCKDOWN_RELEASED"
            else:
                return self._deny(conn, actor_id=owner_id, device_id=device_id, action=action, target=target, reason="UNSPECIFIED_ACTION")

            rcpt = self.store.append_receipt(
                conn,
                occurred_at=self.clock.now(),
                actor_id=owner_id,
                device_id=device_id,
                action=action,
                target=target,
                allowed=True,
                reason=reason_ok,
            )
            return DecisionResult(True, reason_ok, rcpt)

    def revoke_device(self, *, owner_id: str, acting_device_id: str, target_device_id: str, payload: dict[str, Any], signature: str) -> DecisionResult:
        with self.store._lock, self.store._connect() as conn:
            dev_ok, dev_reason = self._verify_owner_device_signature(
                conn,
                owner_id=owner_id,
                device_id=acting_device_id,
                payload=payload,
                signature=signature,
                surface="private_control",
                allowed_surfaces=frozenset({"private_control", "worker_direct_emergency"}),
            )
            if not dev_ok:
                return self._deny(conn, actor_id=owner_id, device_id=acting_device_id, action="revoke", target=target_device_id, reason=dev_reason)
            conn.execute("UPDATE devices SET revoked = 1 WHERE device_id = ?", (target_device_id,))
            rcpt = self.store.append_receipt(
                conn,
                occurred_at=self.clock.now(),
                actor_id=owner_id,
                device_id=acting_device_id,
                action="revoke",
                target=target_device_id,
                allowed=True,
                reason="DEVICE_REVOKED",
            )
            return DecisionResult(True, "DEVICE_REVOKED", rcpt)

    def revoke_grant(self, grant_id: str) -> None:
        with self.store._lock, self.store._connect() as conn:
            conn.execute("UPDATE grants SET revoked = 1 WHERE grant_id = ?", (grant_id,))


# ---------------------------------------------------------------------------
# Pytest Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def env(tmp_path: Path):
    clock = FakeClock()
    store = DurableAuthorityStore(tmp_path / "authority.db", org_id="org-alpha")
    ctrl = SyntheticAuthorityController(store, clock, max_auth_staleness_s=300)

    k_ws = Ed25519PrivateKey.generate()
    k_lap = Ed25519PrivateKey.generate()
    k_unenrolled = Ed25519PrivateKey.generate()

    w1_token = "tok-worker-01-synthetic"
    w2_token = "tok-worker-02-synthetic"
    ro_token = "tok-worker-01-readonly"

    with store._connect() as conn:
        conn.execute("INSERT INTO projects (project_id, org_id) VALUES ('proj-01', 'org-alpha')")
        conn.execute("INSERT INTO projects (project_id, org_id) VALUES ('proj-beta', 'org-beta')")
        for pid, role in [
            ("owner-01", "owner"),
            ("assistant-01", "assistant"),
            ("view-plane-01", "view_plane"),
            ("scheduler-01", "scheduler"),
            ("worker-01", "worker"),
            ("worker-02", "worker"),
        ]:
            conn.execute(
                "INSERT INTO principals (principal_id, org_id, role) VALUES (?, 'org-alpha', ?)",
                (pid, role),
            )
        conn.execute(
            "INSERT INTO devices (device_id, org_id, owner_id, pub_key_b64) VALUES (?, 'org-alpha', 'owner-01', ?)",
            ("device-workstation-01", _pub_to_b64(k_ws.public_key())),
        )
        conn.execute(
            "INSERT INTO devices (device_id, org_id, owner_id, pub_key_b64) VALUES (?, 'org-alpha', 'owner-01', ?)",
            ("device-laptop-02", _pub_to_b64(k_lap.public_key())),
        )
        for wid, tok, scopes in [
            ("worker-01", w1_token, "worker:heartbeat,worker:execute"),
            ("worker-02", w2_token, "worker:heartbeat,worker:execute"),
            ("worker-01", ro_token, "worker:heartbeat"),
        ]:
            conn.execute(
                "INSERT INTO worker_credentials (token_hash, org_id, worker_id, scopes) VALUES (?, 'org-alpha', ?, ?)",
                (hashlib.sha256(tok.encode()).hexdigest(), wid, scopes),
            )
        conn.execute("INSERT INTO workers (worker_id, org_id, reachable, quarantined) VALUES ('worker-01', 'org-alpha', 1, 0)")
        conn.execute("INSERT INTO workers (worker_id, org_id, reachable, quarantined) VALUES ('worker-02', 'org-alpha', 1, 0)")

    ctrl.sync_authority_state()
    return {
        "clock": clock,
        "store": store,
        "ctrl": ctrl,
        "k_ws": k_ws,
        "k_lap": k_lap,
        "k_unenrolled": k_unenrolled,
        "w1_token": w1_token,
        "w2_token": w2_token,
        "ro_token": ro_token,
        "tmp_path": tmp_path,
    }


def _sample_spec(job_id: str = "job-001", target_worker: str = "worker-01") -> dict[str, Any]:
    return {
        "org_id": "org-alpha",
        "project_id": "proj-01",
        "job_id": job_id,
        "brief_rev": "rev-001",
        "repo_commit": "abc1234",
        "target_worker": target_worker,
        "tool_spec": "pytest-offline-runner:v1",
        "resource_limit": "cpu=2,ram_gb=4,gpu=0",
    }


def _issue_valid_grant(env, spec: dict[str, Any], nonce: str = "nonce-001", ttl: int = 300) -> DecisionResult:
    ctrl = env["ctrl"]
    ctrl.propose_job(actor_id="assistant-01", org_id="org-alpha", proposal=spec)
    req = {
        "job_id": spec["job_id"],
        "binding_digest": ctrl.compute_binding_digest(spec),
        "nonce": nonce,
    }
    sig = _sign_payload(env["k_ws"], req)
    res = ctrl.authorise_job(
        actor_id="owner-01",
        device_id="device-workstation-01",
        org_id="org-alpha",
        surface="private_control",
        grant_request=req,
        signature=sig,
        ttl_seconds=ttl,
    )
    assert res.allowed is True
    return res


# ---------------------------------------------------------------------------
# G3 Synthetic Security Acceptance Tests
# ---------------------------------------------------------------------------


def test_happy_path_propose_authorise_claim_execute_once(env):
    spec = _sample_spec()
    grant = _issue_valid_grant(env, spec)
    claim = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant.details["grant_id"])
    assert claim.allowed is True
    run = env["ctrl"].worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=claim.details["claim_id"],
        workload_spec=spec,
    )
    assert run.allowed is True
    assert run.reason == "WORKLOAD_STARTED"
    ok_chain, count = env["store"].verify_receipt_chain()
    assert ok_chain is True and count == 4


def test_compromised_view_plane_cannot_authorise_claim_execute_or_stop(env):
    ctrl = env["ctrl"]
    forged_proposal = {
        **_sample_spec("job-compromised"),
        "approved": True,
        "claimed": True,
        "owner_override": True,
        "secret": "SECRET_SENTINEL_DO_NOT_LOG",
    }
    prop = ctrl.propose_job(actor_id="view-plane-01", org_id="org-alpha", proposal=forged_proposal)
    assert prop.allowed is True
    assert prop.details["state"] == "held"

    # View plane attempts direct authorise on view_plane surface
    req = {"job_id": "job-compromised", "binding_digest": ctrl.compute_binding_digest(forged_proposal), "nonce": "n-evil"}
    auth_view = ctrl.authorise_job(
        actor_id="view-plane-01",
        device_id="device-workstation-01",
        org_id="org-alpha",
        surface="view_plane",
        grant_request=req,
        signature=_sign_payload(env["k_ws"], req),
    )
    assert auth_view.allowed is False and auth_view.reason == "ROLE_ACTION_DENIED"

    # Even if owner credentials are replayed over untrusted view_plane surface -> DENIED
    auth_wrong_surface = ctrl.authorise_job(
        actor_id="owner-01",
        device_id="device-workstation-01",
        org_id="org-alpha",
        surface="view_plane",
        grant_request=req,
        signature=_sign_payload(env["k_ws"], req),
    )
    assert auth_wrong_surface.allowed is False and auth_wrong_surface.reason == "UNTRUSTED_SURFACE"

    # Compromised view plane attempts direct worker execution using forged flags
    exec_attempt = ctrl.worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=None,
        claim_id=None,
        workload_spec=forged_proposal,
        caller_claims_approved=True,
    )
    assert exec_attempt.allowed is False and exec_attempt.reason == "MISSING_APPROVAL"

    # Verify synthetic secret sentinel never leaked into persisted audit receipts
    with env["store"]._connect() as conn:
        dump = json.dumps([dict(r) for r in conn.execute("SELECT * FROM audit_receipts").fetchall()])
    assert "SECRET_SENTINEL_DO_NOT_LOG" not in dump


def test_duplicate_and_replayed_grant_denied_across_restart(env):
    spec = _sample_spec("job-replay")
    grant = _issue_valid_grant(env, spec, nonce="nonce-replay-1")
    gid = grant.details["grant_id"]

    # First claim succeeds; second claim is denied as replay
    c1 = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=gid)
    c2 = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=gid)
    assert c1.allowed is True
    assert c2.allowed is False and c2.reason == "GRANT_REPLAYED"

    # First execute succeeds
    r1 = env["ctrl"].worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=gid,
        claim_id=c1.details["claim_id"],
        workload_spec=spec,
    )
    assert r1.allowed is True

    # Simulate process restart with fresh store & controller over same SQLite file
    restarted_store = DurableAuthorityStore(env["store"].db_path, org_id="org-alpha")
    restarted_ctrl = SyntheticAuthorityController(restarted_store, env["clock"])
    r2 = restarted_ctrl.worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=gid,
        claim_id=c1.details["claim_id"],
        workload_spec=spec,
    )
    assert r2.allowed is False and r2.reason == "GRANT_REPLAYED"


def test_concurrent_claim_race_yields_single_winner(env):
    """Synchronised barrier contention test: 25 fresh rounds, zero sleeps."""
    for i in range(25):
        spec = _sample_spec(job_id=f"job-race-{i}")
        grant = _issue_valid_grant(env, spec, nonce=f"nonce-race-{i}")
        gid = grant.details["grant_id"]

        barrier = threading.Barrier(2)
        outcomes: list[DecisionResult] = []
        out_lock = threading.Lock()

        def contender():
            barrier.wait(timeout=5.0)
            res = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=gid)
            with out_lock:
                outcomes.append(res)

        t1 = threading.Thread(target=contender)
        t2 = threading.Thread(target=contender)
        t1.start()
        t2.start()
        t1.join(timeout=5.0)
        t2.join(timeout=5.0)

        assert len(outcomes) == 2
        wins = [o for o in outcomes if o.allowed]
        denials = [o for o in outcomes if not o.allowed]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason == "GRANT_REPLAYED"


def test_wrong_worker_recipient_and_wrong_workload_mutation_denied(env):
    spec = _sample_spec("job-mut", target_worker="worker-01")
    grant = _issue_valid_grant(env, spec, nonce="nonce-mut")
    claim = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant.details["grant_id"])
    assert claim.allowed is True

    # Wrong recipient worker (worker-02 presenting grant bound to worker-01)
    wrong_worker = env["ctrl"].worker_execute(
        worker_id="worker-02",
        worker_token=env["w2_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=claim.details["claim_id"],
        workload_spec=spec,
    )
    assert wrong_worker.allowed is False and wrong_worker.reason == "WRONG_TARGET_WORKER"

    # Wrong workload: mutate brief_rev, repo_commit, tool_spec, and resource_limit
    for field_name, mutated_value in [
        ("brief_rev", "rev-002-tampered"),
        ("repo_commit", "deadbeef"),
        ("tool_spec", "unapproved-shell:v9"),
        ("resource_limit", "cpu=24,ram_gb=64,gpu=2"),
    ]:
        mutated = {**spec, field_name: mutated_value}
        res = env["ctrl"].worker_execute(
            worker_id="worker-01",
            worker_token=env["w1_token"],
            org_id="org-alpha",
            grant_id=grant.details["grant_id"],
            claim_id=claim.details["claim_id"],
            workload_spec=mutated,
        )
        assert res.allowed is False and res.reason == "GRANT_BINDING_MISMATCH"


def test_absent_timire_claim_denied_even_with_valid_grant(env):
    spec = _sample_spec("job-noclaim")
    grant = _issue_valid_grant(env, spec, nonce="nonce-noclaim")
    res = env["ctrl"].worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=None,
        workload_spec=spec,
        caller_claims_approved=True,
    )
    assert res.allowed is False and res.reason == "MISSING_TIMIRE_CLAIM"


def test_expired_grant_and_stale_auth_state_fail_closed(env):
    spec = _sample_spec("job-expiry")
    grant = _issue_valid_grant(env, spec, nonce="nonce-exp", ttl=60)
    # Advance past grant TTL while keeping auth fresh -> expired grant denied
    env["clock"].advance(61)
    env["ctrl"].sync_authority_state()
    claim = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant.details["grant_id"])
    assert claim.allowed is False and claim.reason == "GRANT_EXPIRED"

    # Now issue fresh grant, then let authority sync go stale (>300s)
    spec2 = _sample_spec("job-stale")
    grant2 = _issue_valid_grant(env, spec2, nonce="nonce-stale", ttl=900)
    env["clock"].advance(301)
    stale_claim = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant2.details["grant_id"])
    assert stale_claim.allowed is False and stale_claim.reason == "STALE_AUTH_STATE"


def test_revoked_device_and_revoked_grant_between_claim_and_execute(env):
    ctrl = env["ctrl"]
    # Revoke lost laptop from workstation
    rev_payload = {"revoke_device": "device-laptop-02", "ts": env["clock"].now()}
    rev = ctrl.revoke_device(
        owner_id="owner-01",
        acting_device_id="device-workstation-01",
        target_device_id="device-laptop-02",
        payload=rev_payload,
        signature=_sign_payload(env["k_ws"], rev_payload),
    )
    assert rev.allowed is True

    # Revoked laptop attempts approval -> DENIED
    spec = _sample_spec("job-revdev")
    ctrl.propose_job(actor_id="assistant-01", org_id="org-alpha", proposal=spec)
    req = {"job_id": "job-revdev", "binding_digest": ctrl.compute_binding_digest(spec), "nonce": "nonce-revdev"}
    denied = ctrl.authorise_job(
        actor_id="owner-01",
        device_id="device-laptop-02",
        org_id="org-alpha",
        surface="private_control",
        grant_request=req,
        signature=_sign_payload(env["k_lap"], req),
    )
    assert denied.allowed is False and denied.reason == "DEVICE_REVOKED"

    # Unenrolled device key -> DENIED
    unenrolled = ctrl.authorise_job(
        actor_id="owner-01",
        device_id="device-unenrolled-99",
        org_id="org-alpha",
        surface="private_control",
        grant_request=req,
        signature=_sign_payload(env["k_unenrolled"], req),
    )
    assert unenrolled.allowed is False and unenrolled.reason == "UNENROLLED_DEVICE"

    # Valid approval & claim, then grant revoked before worker launch -> DENIED at pre-launch recheck
    spec2 = _sample_spec("job-rev-mid")
    grant2 = _issue_valid_grant(env, spec2, nonce="nonce-revmid")
    claim2 = ctrl.claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant2.details["grant_id"])
    assert claim2.allowed is True
    ctrl.revoke_grant(grant2.details["grant_id"])
    launch = ctrl.worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=grant2.details["grant_id"],
        claim_id=claim2.details["claim_id"],
        workload_spec=spec2,
    )
    assert launch.allowed is False and launch.reason == "APPROVAL_REVOKED"


def test_host_unavailable_emergency_lockdown_quarantine_and_scoped_recovery(env):
    ctrl = env["ctrl"]
    # Start a job on worker-01 and a running job on worker-02
    s1 = _sample_spec("job-run-1", target_worker="worker-01")
    g1 = _issue_valid_grant(env, s1, nonce="n-run-1")
    c1 = ctrl.claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=g1.details["grant_id"])
    assert ctrl.worker_execute(worker_id="worker-01", worker_token=env["w1_token"], org_id="org-alpha", grant_id=g1.details["grant_id"], claim_id=c1.details["claim_id"], workload_spec=s1).allowed

    s2 = _sample_spec("job-run-2", target_worker="worker-02")
    g2 = _issue_valid_grant(env, s2, nonce="n-run-2")
    c2 = ctrl.claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=g2.details["grant_id"])
    assert ctrl.worker_execute(worker_id="worker-02", worker_token=env["w2_token"], org_id="org-alpha", grant_id=g2.details["grant_id"], claim_id=c2.details["claim_id"], workload_spec=s2).allowed

    # Pre-emergency pending grant on worker-01 (must be invalidated by lockdown)
    s_pre = _sample_spec("job-pre-emg", target_worker="worker-01")
    g_pre = _issue_valid_grant(env, s_pre, nonce="n-pre-emg")

    # View plane AND scheduler go down; worker-02 disconnects accidentally
    ctrl.view_plane_available = False
    ctrl.scheduler_available = False
    with env["store"]._connect() as conn:
        conn.execute("UPDATE workers SET reachable = 0 WHERE worker_id = 'worker-02'")
        # Accidental disconnect alone preserves running job on worker-02
        w2 = conn.execute("SELECT running_job_id FROM workers WHERE worker_id = 'worker-02'").fetchone()
        assert w2["running_job_id"] == "job-run-2"

    # Owner issues direct emergency stop + lockdown from travelling laptop without hosted UI or scheduler
    emg_payload = {"cmd": "stop_and_lockdown", "targets": ["worker-01", "worker-02"], "ts": env["clock"].now()}
    emg = ctrl.direct_emergency_stop_and_lockdown(
        owner_id="owner-01",
        device_id="device-laptop-02",
        org_id="org-alpha",
        surface="worker_direct_emergency",
        target_workers=["worker-01", "worker-02"],
        command_payload=emg_payload,
        signature=_sign_payload(env["k_lap"], emg_payload),
    )
    assert emg.allowed is True
    assert emg.details["dispositions"]["worker-01"] == {"status": "acknowledged", "confirmed": True}
    assert emg.details["dispositions"]["worker-02"] == {"status": "unreachable", "confirmed": False}

    # Scheduler restored, but lockdown blocks claims and worker-02 late reconnect auto-quarantines
    ctrl.scheduler_available = True
    rec = ctrl.reconnect_worker("worker-02")
    assert rec["quarantined"] is True and rec["reconciled_restriction"] is True

    # Releasing fleet lockdown does NOT clear worker-01 quarantine (distinct scopes)
    rel_payload = {"action": "release_lockdown", "ts": env["clock"].now()}
    rel = ctrl.scoped_recovery(
        owner_id="owner-01",
        device_id="device-workstation-01",
        org_id="org-alpha",
        surface="private_control",
        action="release_lockdown",
        target="org-alpha",
        payload=rel_payload,
        signature=_sign_payload(env["k_ws"], rel_payload),
    )
    assert rel.allowed is True

    # Pre-emergency grant remains permanently invalidated even after lockdown release
    old_claim = ctrl.claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=g_pre.details["grant_id"])
    assert old_claim.allowed is False and old_claim.reason == "APPROVAL_REVOKED"

    # Fresh post-recovery grant still denied on quarantined worker-01 until explicit worker resume
    s_post = _sample_spec("job-post-emg", target_worker="worker-01")
    g_post = _issue_valid_grant(env, s_post, nonce="n-post-emg")
    still_quarantined = ctrl.claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=g_post.details["grant_id"])
    assert still_quarantined.allowed is False and still_quarantined.reason == "WORKER_QUARANTINED"

    # Explicit worker resume allows new claim + start
    res_payload = {"action": "resume_worker", "worker_id": "worker-01", "ts": env["clock"].now()}
    resumed = ctrl.scoped_recovery(
        owner_id="owner-01",
        device_id="device-workstation-01",
        org_id="org-alpha",
        surface="private_control",
        action="resume_worker",
        target="worker-01",
        payload=res_payload,
        signature=_sign_payload(env["k_ws"], res_payload),
    )
    assert resumed.allowed is True
    c_post = ctrl.claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=g_post.details["grant_id"])
    assert c_post.allowed is True


def test_least_privilege_worker_scopes_and_cross_org_denied(env):
    spec = _sample_spec("job-scope")
    grant = _issue_valid_grant(env, spec, nonce="nonce-scope")
    claim = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant.details["grant_id"])
    assert claim.allowed is True

    # Read-only worker credential cannot execute
    ro_res = env["ctrl"].worker_execute(
        worker_id="worker-01",
        worker_token=env["ro_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=claim.details["claim_id"],
        workload_spec=spec,
    )
    assert ro_res.allowed is False and ro_res.reason == "SCOPE_DENIED"

    # Worker-02 token cannot impersonate worker-01
    impersonate = env["ctrl"].worker_execute(
        worker_id="worker-01",
        worker_token=env["w2_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=claim.details["claim_id"],
        workload_spec=spec,
    )
    assert impersonate.allowed is False and impersonate.reason == "WRONG_WORKER_CREDENTIAL"

    # Cross-org & cross-project proposal denied
    cross_org = env["ctrl"].propose_job(actor_id="assistant-01", org_id="org-beta", proposal=spec)
    assert cross_org.allowed is False and cross_org.reason == "CROSS_ORG_DENIED"

    cross_proj = env["ctrl"].propose_job(
        actor_id="assistant-01",
        org_id="org-alpha",
        proposal={**spec, "job_id": "job-xproj", "project_id": "proj-beta"},
    )
    assert cross_proj.allowed is False and cross_proj.reason == "CROSS_PROJECT_DENIED"


def test_backup_restore_preserves_receipt_chain_and_replay_denial(env):
    spec = _sample_spec("job-bak")
    grant = _issue_valid_grant(env, spec, nonce="nonce-bak")
    claim = env["ctrl"].claim_grant(actor_id="scheduler-01", org_id="org-alpha", grant_id=grant.details["grant_id"])
    run = env["ctrl"].worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=claim.details["claim_id"],
        workload_spec=spec,
    )
    assert run.allowed is True

    backup_file = env["tmp_path"] / "authority-backup.db"
    env["store"].backup_to(backup_file)

    # Simulate catastrophic local DB wipe, then restore from verified backup
    env["store"].db_path.unlink()
    env["store"].restore_from(backup_file)

    restored_store = DurableAuthorityStore(env["store"].db_path, org_id="org-alpha")
    ok_chain, count = restored_store.verify_receipt_chain()
    assert ok_chain is True and count == 4

    # Post-restore replay of the already-executed grant MUST still be denied
    restored_ctrl = SyntheticAuthorityController(restored_store, env["clock"])
    replay = restored_ctrl.worker_execute(
        worker_id="worker-01",
        worker_token=env["w1_token"],
        org_id="org-alpha",
        grant_id=grant.details["grant_id"],
        claim_id=claim.details["claim_id"],
        workload_spec=spec,
    )
    assert replay.allowed is False and replay.reason == "GRANT_REPLAYED"
