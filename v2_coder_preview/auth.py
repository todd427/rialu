"""
v2_coder_preview/auth.py — Worker-local per-coder/account authentication state
machine, Taisce scoped credential reference interface, and challenge lifecycle.

Security invariants:
- Scope isolation key is strictly (worker_uid, coder, account_ref): state NEVER
  crosses workers, coders, or accounts.
- Auth is NOT authority: verified_demo credentials ALWAYS carry
  authority_conferred=0 and NEVER authorise or dispatch a held job proposal.
- No raw secret, password, API token, real device code, or real login URL is
  accepted, stored, logged, or emitted (all error/log strings pass Redactor).
- Provider-owned no-browser/device flow or approved scoped Taisce reference only.
- Taisce unavailability or device offline fails closed (never falls back to
  another credential, billing mode, or worker).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Any, Callable, Mapping, Optional

from v2_coder_preview.manifest import (
    CoderManifestRegistry,
    OPS_PREVIEW_CONTRACT_VERSION,
    SUPPORTED_CODERS,
)
from v2_coder_preview.redaction import Redactor

AUTH_STATES: frozenset[str] = frozenset({
    "unverified",
    "required",
    "challenge_pending",
    "verified_demo",
    "expired",
    "revoked",
    "failed",
})

AUTH_METHODS: frozenset[str] = frozenset({
    "provider_account",
    "vault_reference",
})

# Strict Taisce credential reference format (reference URI only — NEVER a raw secret!)
_TAISCE_REF_RE = re.compile(r"^taisce://ref/[a-z0-9][a-z0-9._/-]{2,95}$")
_FORBIDDEN_RAW_SECRET_PREFIXES: tuple[str, ...] = (
    "sk-",
    "sk-ant-",
    "AIza",
    "ghp_",
    "gho_",
    "xoxb-",
    "Bearer ",
    "bearer ",
    "http://",
    "https://",
)

DEFAULT_CHALLENGE_TTL_SECONDS = 300
DEFAULT_AUTH_TTL_SECONDS = 3600


def _parse_utc(ts: str) -> datetime:
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class TaisceUnavailableError(RuntimeError):
    """Raised when the offline synthetic Taisce reference resolver is unavailable."""


@dataclass(frozen=True)
class TaisceCredentialRefRecord:
    """Synthetic Taisce scoped credential reference metadata (ZERO raw secret material)."""

    taisce_ref: str
    bound_worker_uid: str
    bound_coder: str
    bound_account_ref: str
    billing_mode: str = "vault_reference"
    revoked: bool = False
    expires_at_utc: Optional[str] = None
    scope_label: str = "bounded_offline_demo"

    def __post_init__(self) -> None:
        if not _TAISCE_REF_RE.match(self.taisce_ref):
            raise ValueError(
                "Invalid Taisce reference format; must be opaque 'taisce://ref/...' URI, never raw secret"
            )


class SyntheticTaisceResolver:
    """Offline injectable Taisce reference resolver (no network, no real vault reads)."""

    def __init__(self, available: bool = True) -> None:
        self.available = available
        self._records: dict[str, TaisceCredentialRefRecord] = {}

    def register(self, record: TaisceCredentialRefRecord) -> None:
        self._records[record.taisce_ref] = record

    def set_available(self, available: bool) -> None:
        self.available = available

    def revoke(self, taisce_ref: str) -> None:
        rec = self._records.get(taisce_ref)
        if rec is not None:
            self._records[taisce_ref] = TaisceCredentialRefRecord(
                taisce_ref=rec.taisce_ref,
                bound_worker_uid=rec.bound_worker_uid,
                bound_coder=rec.bound_coder,
                bound_account_ref=rec.bound_account_ref,
                billing_mode=rec.billing_mode,
                revoked=True,
                expires_at_utc=rec.expires_at_utc,
                scope_label=rec.scope_label,
            )

    def resolve(
        self,
        *,
        taisce_ref: str,
        worker_uid: str,
        coder: str,
        account_ref: str,
        now_utc: str,
    ) -> tuple[bool, str, Optional[TaisceCredentialRefRecord]]:
        if not self.available:
            raise TaisceUnavailableError("Taisce vault service unavailable (fail closed)")

        if any(taisce_ref.startswith(p) for p in _FORBIDDEN_RAW_SECRET_PREFIXES):
            return False, "RAW_SECRET_REJECTED", None
        if not _TAISCE_REF_RE.match(taisce_ref):
            return False, "INVALID_TAISCE_REF_FORMAT", None

        rec = self._records.get(taisce_ref)
        if rec is None:
            return False, "TAISCE_REF_NOT_FOUND", None
        if rec.revoked:
            return False, "TAISCE_REF_REVOKED", None
        if rec.bound_worker_uid != worker_uid or rec.bound_coder != coder or rec.bound_account_ref != account_ref:
            return False, "TAISCE_SCOPE_MISMATCH", None
        if rec.expires_at_utc is not None and _parse_utc(now_utc) >= _parse_utc(rec.expires_at_utc):
            return False, "TAISCE_REF_EXPIRED", None
        return True, "OK", rec


@dataclass
class AuthChallenge:
    """Short-lived synthetic challenge metadata (NO real device code or fabricated login URL)."""

    challenge_uid: str
    worker_uid: str
    coder: str
    account_ref: str
    issued_at_utc: str
    expires_at_utc: str
    public_docs_url: str
    synthetic_challenge_ref: str
    consumed: bool = False
    consumed_at_utc: Optional[str] = None

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "challenge_uid": self.challenge_uid,
            "worker_uid": self.worker_uid,
            "coder": self.coder,
            "account_ref": self.account_ref,
            "issued_at_utc": self.issued_at_utc,
            "expires_at_utc": self.expires_at_utc,
            "public_docs_url": self.public_docs_url,
            "synthetic_challenge_ref": self.synthetic_challenge_ref,
            "real_login_url_or_code_omitted": True,
            "consumed": self.consumed,
        }


@dataclass
class AuthScopeRecord:
    """Worker-local authentication state for a single (worker_uid, coder, account_ref)."""

    worker_uid: str
    coder: str
    account_ref: str
    state: str = "unverified"
    method: str = "provider_account"
    taisce_ref: Optional[str] = None
    verified_at_utc: Optional[str] = None
    expires_at_utc: Optional[str] = None
    last_reason: str = "INITIAL_UNVERIFIED"
    revision: int = 1
    active_challenge: Optional[AuthChallenge] = None
    authority_conferred: int = 0  # ALWAYS 0 — auth is NEVER authority!

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "worker_uid": self.worker_uid,
            "coder": self.coder,
            "account_ref": self.account_ref,
            "state": self.state,
            "method": self.method,
            "taisce_ref": self.taisce_ref,
            "verified_at_utc": self.verified_at_utc,
            "expires_at_utc": self.expires_at_utc,
            "last_reason": self.last_reason,
            "revision": self.revision,
            "active_challenge": self.active_challenge.to_public_dict() if self.active_challenge else None,
            "authority_conferred": 0,
        }


@dataclass(frozen=True)
class AuthIntentResponse:
    """Wave 11 POST /auth-intents compliant response."""

    request_uid: str
    status: str  # held | recorded_demo | denied | conflict
    reason: str
    revision: int
    receipt_uid: Optional[str]
    auth_record: Optional[dict[str, Any]]
    challenge_metadata: Optional[dict[str, Any]]
    authority_conferred: int = 0
    dispatch_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "request_uid": self.request_uid,
            "status": self.status,
            "reason": self.reason,
            "revision": self.revision,
            "receipt_uid": self.receipt_uid,
            "auth_record": self.auth_record,
            "challenge_metadata": self.challenge_metadata,
            "authority_conferred": 0,
            "dispatch_performed": False,
        }


class WorkerAuthStateMachine:
    """Per-(worker_uid, coder, account_ref) offline auth state machine."""

    def __init__(
        self,
        *,
        registry: Optional[CoderManifestRegistry] = None,
        taisce: Optional[SyntheticTaisceResolver] = None,
        redactor: Optional[Redactor] = None,
        clock: Optional[Callable[[], str]] = None,
    ) -> None:
        self._registry = registry if registry is not None else CoderManifestRegistry()
        self._taisce = taisce if taisce is not None else SyntheticTaisceResolver()
        self._redactor = redactor if redactor is not None else Redactor()
        self._now = clock if clock is not None else (lambda: "2027-01-01T12:00:00Z")
        self._scopes: dict[tuple[str, str, str], AuthScopeRecord] = {}
        self._challenges: dict[str, AuthChallenge] = {}
        self._worker_online: dict[str, bool] = {}
        self._idempotency: dict[str, tuple[str, AuthIntentResponse]] = {}
        self._audit_log: list[dict[str, Any]] = []
        self._seq = 0

    def set_worker_online(self, worker_uid: str, online: bool) -> None:
        self._worker_online[worker_uid] = online

    def is_worker_online(self, worker_uid: str) -> bool:
        return self._worker_online.get(worker_uid, True)

    def _scope_key(self, worker_uid: str, coder: str, account_ref: str) -> tuple[str, str, str]:
        return (worker_uid, coder, account_ref)

    def _get_or_create(self, worker_uid: str, coder: str, account_ref: str) -> AuthScopeRecord:
        key = self._scope_key(worker_uid, coder, account_ref)
        rec = self._scopes.get(key)
        if rec is None:
            rec = AuthScopeRecord(worker_uid=worker_uid, coder=coder, account_ref=account_ref)
            self._scopes[key] = rec
        return rec

    def _record_audit(self, action: str, worker_uid: str, coder: str, account_ref: str, status: str, reason: str) -> str:
        self._seq += 1
        receipt_uid = f"auth-rcpt-{self._seq:06d}"
        safe_reason = self._redactor.redact_text(reason).text
        self._audit_log.append({
            "receipt_uid": receipt_uid,
            "timestamp_utc": self._now(),
            "action": action,
            "worker_uid": worker_uid,
            "coder": coder,
            "account_ref": account_ref,
            "status": status,
            "reason": safe_reason,
            "authority_conferred": 0,
            "dispatch_performed": False,
        })
        return receipt_uid

    @property
    def audit_log(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._audit_log)

    def _payload_digest(self, payload: Mapping[str, Any]) -> str:
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    def _check_idempotency(
        self,
        request_uid: str,
        payload_digest: str,
    ) -> Optional[AuthIntentResponse]:
        prev = self._idempotency.get(request_uid)
        if prev is None:
            return None
        prev_digest, prev_resp = prev
        if prev_digest == payload_digest:
            return prev_resp
        return AuthIntentResponse(
            request_uid=request_uid,
            status="conflict",
            reason="IDEMPOTENCY_PAYLOAD_CONFLICT",
            revision=prev_resp.revision,
            receipt_uid=None,
            auth_record=None,
            challenge_metadata=None,
        )

    def get_state(self, worker_uid: str, coder: str, account_ref: str) -> AuthScopeRecord:
        """Evaluate current state including expiry against current synthetic clock."""
        rec = self._get_or_create(worker_uid, coder, account_ref)
        now_dt = _parse_utc(self._now())

        # Check active challenge expiry
        if rec.state == "challenge_pending" and rec.active_challenge is not None:
            if now_dt >= _parse_utc(rec.active_challenge.expires_at_utc):
                rec.state = "expired"
                rec.last_reason = "CHALLENGE_EXPIRED"
                rec.revision += 1

        # Check verified demo credential expiry
        if rec.state == "verified_demo" and rec.expires_at_utc is not None:
            if now_dt >= _parse_utc(rec.expires_at_utc):
                rec.state = "expired"
                rec.last_reason = "AUTH_TOKEN_EXPIRED"
                rec.revision += 1

        return rec

    def mark_required(self, worker_uid: str, coder: str, account_ref: str, reason: str = "AUTH_REQUIRED") -> AuthScopeRecord:
        rec = self._get_or_create(worker_uid, coder, account_ref)
        rec.state = "required"
        rec.last_reason = self._redactor.redact_text(reason).text
        rec.revision += 1
        self._record_audit("mark_required", worker_uid, coder, account_ref, "held", rec.last_reason)
        return rec

    def initiate_auth_intent(
        self,
        *,
        request_uid: str,
        worker_uid: str,
        coder: str,
        account_ref: str,
        method: str = "provider_account",
        taisce_ref: Optional[str] = None,
        raw_secret_attempt: Optional[str] = None,
        challenge_ttl_seconds: int = DEFAULT_CHALLENGE_TTL_SECONDS,
        auth_ttl_seconds: int = DEFAULT_AUTH_TTL_SECONDS,
    ) -> AuthIntentResponse:
        """Handle POST /auth-intents for provider_account or vault_reference."""
        payload_digest = self._payload_digest({
            "op": "initiate",
            "worker_uid": worker_uid,
            "coder": coder,
            "account_ref": account_ref,
            "method": method,
            "taisce_ref": taisce_ref,
            "has_raw_secret": raw_secret_attempt is not None,
        })
        dup = self._check_idempotency(request_uid, payload_digest)
        if dup is not None:
            return dup

        if coder not in SUPPORTED_CODERS:
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="UNSUPPORTED_CODER",
                revision=0,
                receipt_uid=self._record_audit("initiate", worker_uid, coder, account_ref, "denied", "UNSUPPORTED_CODER"),
                auth_record=None,
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        if method not in AUTH_METHODS:
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="INVALID_AUTH_METHOD",
                revision=0,
                receipt_uid=self._record_audit("initiate", worker_uid, coder, account_ref, "denied", "INVALID_AUTH_METHOD"),
                auth_record=None,
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        rec = self.get_state(worker_uid, coder, account_ref)

        # Reject any raw secret submission immediately (never store or log it!)
        if raw_secret_attempt is not None:
            rec.state = "failed"
            rec.last_reason = "RAW_SECRET_PROHIBITED"
            rec.revision += 1
            receipt = self._record_audit("initiate", worker_uid, coder, account_ref, "denied", "RAW_SECRET_PROHIBITED")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="RAW_SECRET_PROHIBITED",
                revision=rec.revision,
                receipt_uid=receipt,
                auth_record=rec.to_public_dict(),
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # Worker offline -> fail closed / held
        if not self.is_worker_online(worker_uid):
            rec.state = "required"
            rec.last_reason = "WORKER_OFFLINE"
            rec.revision += 1
            receipt = self._record_audit("initiate", worker_uid, coder, account_ref, "held", "WORKER_OFFLINE")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="held",
                reason="WORKER_OFFLINE",
                revision=rec.revision,
                receipt_uid=receipt,
                auth_record=rec.to_public_dict(),
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        now_str = self._now()
        now_dt = _parse_utc(now_str)
        manifest = self._registry.require(coder)

        if method == "vault_reference":
            if not taisce_ref:
                rec.state = "required"
                rec.last_reason = "TAISCE_REF_REQUIRED"
                rec.revision += 1
                receipt = self._record_audit("initiate", worker_uid, coder, account_ref, "denied", "TAISCE_REF_REQUIRED")
                resp = AuthIntentResponse(
                    request_uid=request_uid,
                    status="denied",
                    reason="TAISCE_REF_REQUIRED",
                    revision=rec.revision,
                    receipt_uid=receipt,
                    auth_record=rec.to_public_dict(),
                    challenge_metadata=None,
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            try:
                ok, code, resolved = self._taisce.resolve(
                    taisce_ref=taisce_ref,
                    worker_uid=worker_uid,
                    coder=coder,
                    account_ref=account_ref,
                    now_utc=now_str,
                )
            except TaisceUnavailableError:
                rec.state = "failed"
                rec.last_reason = "TAISCE_UNAVAILABLE"
                rec.revision += 1
                receipt = self._record_audit("initiate", worker_uid, coder, account_ref, "held", "TAISCE_UNAVAILABLE")
                resp = AuthIntentResponse(
                    request_uid=request_uid,
                    status="held",
                    reason="TAISCE_UNAVAILABLE",
                    revision=rec.revision,
                    receipt_uid=receipt,
                    auth_record=rec.to_public_dict(),
                    challenge_metadata=None,
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            if not ok or resolved is None:
                rec.state = "revoked" if code == "TAISCE_REF_REVOKED" else ("expired" if code == "TAISCE_REF_EXPIRED" else "failed")
                rec.last_reason = code
                rec.revision += 1
                receipt = self._record_audit("initiate", worker_uid, coder, account_ref, "denied", code)
                resp = AuthIntentResponse(
                    request_uid=request_uid,
                    status="denied",
                    reason=code,
                    revision=rec.revision,
                    receipt_uid=receipt,
                    auth_record=rec.to_public_dict(),
                    challenge_metadata=None,
                )
                self._idempotency[request_uid] = (payload_digest, resp)
                return resp

            rec.state = "verified_demo"
            rec.method = "vault_reference"
            rec.taisce_ref = resolved.taisce_ref
            rec.verified_at_utc = now_str
            rec.expires_at_utc = resolved.expires_at_utc or _format_utc(now_dt + timedelta(seconds=auth_ttl_seconds))
            rec.last_reason = "TAISCE_REF_VERIFIED_DEMO"
            rec.active_challenge = None
            rec.revision += 1
            receipt = self._record_audit("verify_vault_ref", worker_uid, coder, account_ref, "recorded_demo", rec.last_reason)
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="recorded_demo",
                reason="TAISCE_REF_VERIFIED_DEMO",
                revision=rec.revision,
                receipt_uid=receipt,
                auth_record=rec.to_public_dict(),
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # provider_account flow -> create short-lived synthetic challenge metadata (NO real code/URL!)
        if challenge_ttl_seconds <= 0 or challenge_ttl_seconds > 900:
            challenge_ttl_seconds = DEFAULT_CHALLENGE_TTL_SECONDS
        self._seq += 1
        challenge_uid = f"chal-{worker_uid}-{coder}-{self._seq:05d}"
        challenge = AuthChallenge(
            challenge_uid=challenge_uid,
            worker_uid=worker_uid,
            coder=coder,
            account_ref=account_ref,
            issued_at_utc=now_str,
            expires_at_utc=_format_utc(now_dt + timedelta(seconds=challenge_ttl_seconds)),
            public_docs_url=manifest.auth.public_docs_url,
            synthetic_challenge_ref=f"synthetic-worker-challenge://{worker_uid}/{coder}/{challenge_uid}",
        )
        self._challenges[challenge_uid] = challenge
        rec.state = "challenge_pending"
        rec.method = "provider_account"
        rec.taisce_ref = None
        rec.active_challenge = challenge
        rec.last_reason = "CHALLENGE_PENDING_PROVIDER_OWNED"
        rec.revision += 1
        receipt = self._record_audit("initiate_challenge", worker_uid, coder, account_ref, "held", rec.last_reason)
        resp = AuthIntentResponse(
            request_uid=request_uid,
            status="held",
            reason="CHALLENGE_PENDING_PROVIDER_OWNED",
            revision=rec.revision,
            receipt_uid=receipt,
            auth_record=rec.to_public_dict(),
            challenge_metadata=challenge.to_public_dict(),
        )
        self._idempotency[request_uid] = (payload_digest, resp)
        return resp

    def complete_challenge(
        self,
        *,
        request_uid: str,
        challenge_uid: str,
        worker_uid: str,
        coder: str,
        account_ref: str,
        auth_ttl_seconds: int = DEFAULT_AUTH_TTL_SECONDS,
    ) -> AuthIntentResponse:
        """Complete a pending provider challenge with strict scope, TTL, and anti-replay checks."""
        payload_digest = self._payload_digest({
            "op": "complete_challenge",
            "challenge_uid": challenge_uid,
            "worker_uid": worker_uid,
            "coder": coder,
            "account_ref": account_ref,
        })
        dup = self._check_idempotency(request_uid, payload_digest)
        if dup is not None:
            return dup

        chal = self._challenges.get(challenge_uid)
        if chal is None:
            receipt = self._record_audit("complete_challenge", worker_uid, coder, account_ref, "denied", "UNKNOWN_CHALLENGE")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="UNKNOWN_CHALLENGE",
                revision=0,
                receipt_uid=receipt,
                auth_record=None,
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # Strict scope check (wrong worker, coder, or account_ref DENIED without mutating victim scope!)
        if (chal.worker_uid, chal.coder, chal.account_ref) != (worker_uid, coder, account_ref):
            receipt = self._record_audit("complete_challenge", worker_uid, coder, account_ref, "denied", "CHALLENGE_SCOPE_MISMATCH")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="CHALLENGE_SCOPE_MISMATCH",
                revision=self._get_or_create(worker_uid, coder, account_ref).revision,
                receipt_uid=receipt,
                auth_record=self._get_or_create(worker_uid, coder, account_ref).to_public_dict(),
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        rec = self._get_or_create(worker_uid, coder, account_ref)

        # Replay check
        if chal.consumed:
            receipt = self._record_audit("complete_challenge", worker_uid, coder, account_ref, "denied", "CHALLENGE_REPLAY_DENIED")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="CHALLENGE_REPLAY_DENIED",
                revision=rec.revision,
                receipt_uid=receipt,
                auth_record=rec.to_public_dict(),
                challenge_metadata=None,
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # Offline worker check
        if not self.is_worker_online(worker_uid):
            receipt = self._record_audit("complete_challenge", worker_uid, coder, account_ref, "held", "WORKER_OFFLINE")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="held",
                reason="WORKER_OFFLINE",
                revision=rec.revision,
                receipt_uid=receipt,
                auth_record=rec.to_public_dict(),
                challenge_metadata=chal.to_public_dict(),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        now_str = self._now()
        now_dt = _parse_utc(now_str)

        # Challenge expiry check (half-open [issued_at, expires_at))
        if now_dt >= _parse_utc(chal.expires_at_utc):
            rec.state = "expired"
            rec.last_reason = "CHALLENGE_EXPIRED"
            rec.revision += 1
            receipt = self._record_audit("complete_challenge", worker_uid, coder, account_ref, "denied", "CHALLENGE_EXPIRED")
            resp = AuthIntentResponse(
                request_uid=request_uid,
                status="denied",
                reason="CHALLENGE_EXPIRED",
                revision=rec.revision,
                receipt_uid=receipt,
                auth_record=rec.to_public_dict(),
                challenge_metadata=chal.to_public_dict(),
            )
            self._idempotency[request_uid] = (payload_digest, resp)
            return resp

        # Consume challenge and transition strictly within this scope
        chal.consumed = True
        chal.consumed_at_utc = now_str
        rec.state = "verified_demo"
        rec.verified_at_utc = now_str
        rec.expires_at_utc = _format_utc(now_dt + timedelta(seconds=auth_ttl_seconds))
        rec.last_reason = "PROVIDER_AUTH_VERIFIED_DEMO"
        rec.revision += 1
        receipt = self._record_audit("complete_challenge", worker_uid, coder, account_ref, "recorded_demo", rec.last_reason)
        resp = AuthIntentResponse(
            request_uid=request_uid,
            status="recorded_demo",
            reason="PROVIDER_AUTH_VERIFIED_DEMO",
            revision=rec.revision,
            receipt_uid=receipt,
            auth_record=rec.to_public_dict(),
            challenge_metadata=chal.to_public_dict(),
        )
        self._idempotency[request_uid] = (payload_digest, resp)
        return resp

    def expire(self, worker_uid: str, coder: str, account_ref: str, reason: str = "AUTH_EXPIRED") -> AuthScopeRecord:
        rec = self._get_or_create(worker_uid, coder, account_ref)
        rec.state = "expired"
        rec.last_reason = self._redactor.redact_text(reason).text
        rec.revision += 1
        self._record_audit("expire", worker_uid, coder, account_ref, "held", rec.last_reason)
        return rec

    def revoke(self, worker_uid: str, coder: str, account_ref: str, reason: str = "AUTH_REVOKED") -> AuthScopeRecord:
        rec = self._get_or_create(worker_uid, coder, account_ref)
        rec.state = "revoked"
        rec.last_reason = self._redactor.redact_text(reason).text
        rec.active_challenge = None
        rec.revision += 1
        if rec.taisce_ref:
            self._taisce.revoke(rec.taisce_ref)
        self._record_audit("revoke", worker_uid, coder, account_ref, "held", rec.last_reason)
        return rec

    def fail(self, worker_uid: str, coder: str, account_ref: str, reason: str = "AUTH_FAILED") -> AuthScopeRecord:
        rec = self._get_or_create(worker_uid, coder, account_ref)
        rec.state = "failed"
        rec.last_reason = self._redactor.redact_text(reason).text
        rec.revision += 1
        self._record_audit("fail", worker_uid, coder, account_ref, "denied", rec.last_reason)
        return rec

    def on_worker_reconnect(self, worker_uid: str) -> list[AuthScopeRecord]:
        """Re-check all auth scopes for a worker upon reconnect (never assumes stale auth valid)."""
        self.set_worker_online(worker_uid, True)
        checked: list[AuthScopeRecord] = []
        now_str = self._now()
        for (w, c, a), rec in sorted(self._scopes.items()):
            if w != worker_uid:
                continue
            rec = self.get_state(w, c, a)
            # Re-verify Taisce references on reconnect
            if rec.state == "verified_demo" and rec.method == "vault_reference" and rec.taisce_ref:
                try:
                    ok, code, _ = self._taisce.resolve(
                        taisce_ref=rec.taisce_ref,
                        worker_uid=w,
                        coder=c,
                        account_ref=a,
                        now_utc=now_str,
                    )
                    if not ok:
                        rec.state = "revoked" if code == "TAISCE_REF_REVOKED" else "expired"
                        rec.last_reason = f"RECONNECT_{code}"
                        rec.revision += 1
                except TaisceUnavailableError:
                    rec.state = "required"
                    rec.last_reason = "RECONNECT_TAISCE_UNAVAILABLE"
                    rec.revision += 1
            checked.append(rec)
        return checked

    def evaluate_dispatch_gate(
        self,
        *,
        worker_uid: str,
        coder: str,
        account_ref: str,
        has_independent_authority_grant: bool = False,
    ) -> dict[str, Any]:
        """
        Prove the invariant: AUTH IS NOT AUTHORITY.
        Even when auth_state == 'verified_demo', without an independent authority grant
        the proposal MUST remain held (and in offline preview, authority_conferred is ALWAYS 0).
        """
        rec = self.get_state(worker_uid, coder, account_ref)
        auth_ok = rec.state == "verified_demo" and self.is_worker_online(worker_uid)
        if not self.is_worker_online(worker_uid):
            return {
                "auth_satisfied": False,
                "dispatch_allowed": False,
                "status": "held",
                "reason": "WORKER_OFFLINE",
                "authority_conferred": 0,
            }
        if not auth_ok:
            return {
                "auth_satisfied": False,
                "dispatch_allowed": False,
                "status": "held",
                "reason": f"AUTH_{rec.state.upper()}",
                "authority_conferred": 0,
            }
        # Auth satisfied, but auth NEVER confers execution authority!
        if not has_independent_authority_grant:
            return {
                "auth_satisfied": True,
                "dispatch_allowed": False,
                "status": "held",
                "reason": "AUTH_IS_NOT_AUTHORITY_GRANT_REQUIRED",
                "authority_conferred": 0,
            }
        # Offline preview STILL does not confer real authority
        return {
            "auth_satisfied": True,
            "dispatch_allowed": False,
            "status": "held",
            "reason": "OFFLINE_PREVIEW_NO_LIVE_DISPATCH",
            "authority_conferred": 0,
        }
