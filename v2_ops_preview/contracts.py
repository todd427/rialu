"""
v2_ops_preview/contracts.py — Shared constants, Firstlight floral identities,
canonical hashing/UTC helpers, secret hygiene, and fail-closed error hierarchy
for Wave 11 operations-preview (`ops-preview/0.1`).

Zero v1/production side-effect imports. Pure stdlib.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import errno
import hashlib
import json
import re
import secrets
import time
from typing import Any, Optional

CONTRACT_VERSION = "ops-preview/0.1"
ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
FORBIDDEN_ENV_OVERRIDES = (
    "RIALU_DEMO_DB",
    "RIALU_002_DB",
    "RIALU_WORKSPACE_DB",
    "RIALU_OPS_PREVIEW_DB",
)
CLI_FORBIDDEN_ENV_OVERRIDES = ("RIALU_DB", *FORBIDDEN_ENV_OVERRIDES)
SQLITE_SIDECAR_SUFFIXES = ("-wal", "-shm", "-journal")

# Firstlight canonical floral machine identities (commit a9a894f71edb7106581f4c74410fa154482c9919)
FIRSTLIGHT_FLOWERS: tuple[dict[str, Any], ...] = (
    {"worker_uid": "wrk_daisy", "slug": "daisy", "name": "Daisy", "flower": "🌼", "policy_excluded": False},
    {"worker_uid": "wrk_iris", "slug": "iris", "name": "Iris", "flower": "🪻", "policy_excluded": False},
    {"worker_uid": "wrk_rose", "slug": "rose", "name": "Rose", "flower": "🌹", "policy_excluded": True},
    {"worker_uid": "wrk_lava", "slug": "lava", "name": "Lava", "flower": "🌋", "policy_excluded": False},
    {"worker_uid": "wrk_lily", "slug": "lily", "name": "Lily", "flower": "🪷", "policy_excluded": False},
    {"worker_uid": "wrk_poppy", "slug": "poppy", "name": "Poppy", "flower": "🌺", "policy_excluded": False},
    {"worker_uid": "wrk_tulip", "slug": "tulip", "name": "Tulip", "flower": "🌷", "policy_excluded": False},
)

FIRSTLIGHT_BY_UID: dict[str, dict[str, Any]] = {
    entry["worker_uid"]: entry for entry in FIRSTLIGHT_FLOWERS
}

FIRSTLIGHT_BY_SLUG: dict[str, dict[str, Any]] = {
    entry["slug"]: entry for entry in FIRSTLIGHT_FLOWERS
}

CANONICAL_WORKER_UIDS: frozenset[str] = frozenset(FIRSTLIGHT_BY_UID.keys())

# Legacy non-canonical worker UID format emitted by CODER-001 (rejected at OPS boundary)
_LEGACY_WORKER_UID_RE = re.compile(r"^worker-[a-z0-9_-]+$", re.IGNORECASE)

# Contract enums (docs/v2/wave11-operations-contract.md)
REVIEW_DISPOSITIONS = frozenset({
    "accept_bounded",
    "request_revision",
    "follow_on",
    "defer",
    "decline",
    "retain_block",
    "reopen",
})

CONTRACT_REVIEW_DISPOSITIONS = frozenset({
    "accept_bounded",
    "request_revision",
    "follow_on",
    "defer",
    "decline",
    "retain_block",
})

# All review-intent decision events (including reopen, decline, retain_block, follow_on,
# request_revision, defer, accept_bounded) are owner-only; hosted assistants propose via
# held work intents or drafts only and never record decision events or suppress attention.
OWNER_ONLY_REVIEW_DISPOSITIONS = REVIEW_DISPOSITIONS

WORK_INTENT_CODERS = frozenset({"auto", "agy", "codex", "claude", "mcode"})
CONCRETE_CODERS = frozenset({"agy", "codex", "claude", "mcode"})
PERMISSION_PROFILES = frozenset({"read_only_review", "standard_coding"})

SESSION_OPERATIONS = frozenset({
    "resume",
    "queue_followup",
    "pause_at_checkpoint",
    "cancel",
    "handoff",
})

AUTH_METHODS = frozenset({"provider_account", "vault_reference"})

EVIDENCE_CLASSIFICATIONS = frozenset({
    "report",
    "registration",
    "registry",
    "worker",
    "unverified",
})

POST_RESPONSE_STATUSES = frozenset({"held", "recorded_demo", "denied", "conflict"})

SCOPE_ROLES = frozenset({"owner", "assistant", "viewer"})

CLASSIFICATION_LEVELS = frozenset({"public_safe", "internal", "restricted"})

# Verdicts that CANNOT be scientifically accepted via `accept_bounded`
UNACCEPTABLE_VERDICTS = frozenset({
    "BLOCKED",
    "FAILED",
    "WITHHELD",
    "UNVERIFIED",
    "UNKNOWN",
    "NONE",
    "",
})

# Secret hygiene denylist
FORBIDDEN_SECRET_KEY_SUBSTRINGS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "private_key",
    "credential_value",
    "raw_credential",
    "login_code",
    "device_code_value",
    "bearer",
    "jwt",
    "totp",
)

_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:(?:sk|pk)[-_]|gh[pous]_|xox[bp]-|AKIA)[A-Za-z0-9_\-]{6,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]{6,}", re.IGNORECASE),
    re.compile(r"\bBasic\s+[A-Za-z0-9+/=]{8,}", re.IGNORECASE),
    re.compile(r"\b(?:Set-)?Cookie\s*:\s*[^;\r\n]{4,}", re.IGNORECASE),
    re.compile(r"https?://[^/\s:@]+:[^/\s@]+@[^\s/]+", re.IGNORECASE),
    re.compile(
        r"\b(?:password|passwd|secret|token|api_key|apikey|login_code)\s*[:=]\s*\S+",
        re.IGNORECASE,
    ),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
)

_UID_SAFE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,127}$")
_OPAQUE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,127}$")
_TAISCE_REF_RE = re.compile(r"^taisce://ref/[A-Za-z0-9][A-Za-z0-9._/-]{2,127}$")
_IMPLICIT_LATEST_ALIASES = frozenset({
    "last",
    "latest",
    "continue",
    "--last",
    "--latest",
    "--continue",
    "-c",
})


class OpsPreviewError(ValueError):
    """Base error for v2_ops_preview."""


class OpsPreviewValidationError(OpsPreviewError):
    """Malformed input, missing required fields, or invalid enum/timestamp."""


class OpsPreviewAccessDeniedError(PermissionError):
    """Scope, role, IDOR, or policy-denied operation."""


class OpsPreviewNotFoundError(LookupError):
    """Requested scoped entity does not exist (or is hidden from scope)."""


class OpsPreviewConflictError(OpsPreviewError):
    """Optimistic revision mismatch, idempotency payload conflict, or state conflict."""

    def __init__(self, message: str, *, current_revision: Optional[int] = None) -> None:
        super().__init__(message)
        self.current_revision = current_revision


class OpsPreviewSecretHygieneError(OpsPreviewValidationError):
    """Secret-like key or value rejected at the preview boundary."""


class OpsPreviewExternalExecutionForbiddenError(PermissionError):
    """Sentinel error raised if any external execution/dispatch/network method is invoked."""


class OpsPreviewPortInUseError(OSError):
    """Raised when the requested loopback host:port is already occupied (EADDRINUSE)."""

    def __init__(self, host: str, port: int, cause: Optional[OSError] = None) -> None:
        self.host = host
        self.port = port
        alt_port = 8781 if port == 8780 else (port + 1 if 1 <= port < 65535 else 8781)
        self.user_message = (
            f"Requested loopback port {port} on {host} is already in use (EADDRINUSE). "
            f"No existing process was modified and the port was not silently changed. "
            f"Stop the existing listener or retry with an available loopback port, e.g.: "
            f"python3 -m v2_ops_preview.app --host {host} --port {alt_port} "
            f"(or --port 0 for an OS-assigned loopback port)."
        )
        err_no = cause.errno if (cause is not None and cause.errno is not None) else errno.EADDRINUSE
        super().__init__(err_no, self.user_message)


@dataclass(frozen=True)
class PreviewScope:
    """Resolved non-authoritative preview scope (server-side enforced, never browser-trusted)."""

    selected: str
    actor_id: str
    actor_role: str
    allowed_classifications: frozenset[str]
    allowed_programme_uids: Optional[frozenset[str]]
    can_record_demo_decision: bool
    can_submit_intents: bool

    def allows_classification(self, classification: str) -> bool:
        return classification in self.allowed_classifications

    def allows_programme(self, programme_uid: Optional[str]) -> bool:
        if self.allowed_programme_uids is None:
            return True
        return programme_uid in self.allowed_programme_uids

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected": self.selected,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "allowed_classifications": sorted(self.allowed_classifications),
            "synthetic_identity": True,
            "browser_security_boundary": False,
        }


def resolve_preview_scope(scope_name: Optional[str]) -> PreviewScope:
    """Fail-closed resolution of synthetic preview scopes (owner, assistant, viewer)."""
    cleaned = (scope_name if scope_name is not None else "owner").strip().lower()
    if cleaned == "owner":
        return PreviewScope(
            selected="owner",
            actor_id="owner-sim",
            actor_role="owner",
            allowed_classifications=frozenset({"public_safe", "internal", "restricted"}),
            allowed_programme_uids=None,
            can_record_demo_decision=True,
            can_submit_intents=True,
        )
    if cleaned == "assistant":
        return PreviewScope(
            selected="assistant",
            actor_id="synth-assistant-alpha",
            actor_role="assistant",
            allowed_classifications=frozenset({"public_safe", "internal"}),
            allowed_programme_uids=frozenset({"prg_aire", "prg_infra", "prg_robotics", "prg_research"}),
            can_record_demo_decision=False,  # Hosted assistant may propose only, never accept!
            can_submit_intents=True,
        )
    if cleaned == "viewer":
        return PreviewScope(
            selected="viewer",
            actor_id="synth-viewer",
            actor_role="viewer",
            allowed_classifications=frozenset({"public_safe"}),
            allowed_programme_uids=frozenset({"prg_aire", "prg_infra"}),
            can_record_demo_decision=False,
            can_submit_intents=False,
        )
    raise OpsPreviewValidationError(
        f"Unknown preview scope {scope_name!r}; expected 'owner', 'assistant', or 'viewer'."
    )


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_sha256(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def new_preview_uid(prefix: str) -> str:
    ms = int(time.time() * 1000) & 0xFFFFFFFFFFFF
    return f"{prefix}_{ms:012x}{secrets.token_hex(8)}"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_strict_utc(value: Any, *, field_name: str = "timestamp") -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise OpsPreviewValidationError(f"{field_name} must be a non-empty ISO-8601 UTC string.")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise OpsPreviewValidationError(f"Malformed {field_name}: {value!r}") from exc
    if dt.tzinfo is None:
        raise OpsPreviewValidationError(f"{field_name} must include explicit UTC timezone: {value!r}")
    return dt.astimezone(timezone.utc)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def validate_uid(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str) or not _UID_SAFE_RE.match(value.strip()):
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: expected safe opaque identifier string."
        )
    return value.strip()


def validate_positive_int_strict(value: Any, *, field_name: str) -> int:
    """Strictly validate a positive integer, explicitly rejecting booleans and non-ints."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise OpsPreviewValidationError(
            f"{field_name} must be a positive integer (boolean/non-integer values rejected)."
        )
    return value


def validate_opaque_ref(
    value: Any,
    *,
    field_name: str,
    forbid_implicit_latest: bool = False,
) -> str:
    """Validate an opaque non-flag, non-path-traversal identifier (e.g. session/worktree ref)."""
    if not isinstance(value, str) or not value.strip():
        raise OpsPreviewValidationError(f"Invalid {field_name}: expected non-empty opaque identifier string.")
    cleaned = value.strip()
    if cleaned.startswith("-"):
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: flag-like identifier {cleaned!r} is strictly forbidden."
        )
    if ".." in cleaned or "/" in cleaned or "\\" in cleaned or "\x00" in cleaned:
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: path separators or traversal sequences are forbidden."
        )
    if any(ch.isspace() for ch in cleaned):
        raise OpsPreviewValidationError(f"Invalid {field_name}: whitespace is forbidden.")
    if forbid_implicit_latest and cleaned.lower() in _IMPLICIT_LATEST_ALIASES:
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: implicit latest/continue reference {cleaned!r} is strictly forbidden."
        )
    if not _OPAQUE_REF_RE.match(cleaned):
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: expected safe opaque identifier string."
        )
    return cleaned


def validate_taisce_ref(value: Any, *, field_name: str = "taisce_ref") -> str:
    """Validate an opaque Taisce credential reference URI (`taisce://ref/...`)."""
    if not isinstance(value, str) or not value.strip():
        raise OpsPreviewValidationError(f"Invalid {field_name}: expected opaque 'taisce://ref/...' URI.")
    cleaned = value.strip()
    assert_no_secrets({field_name: cleaned})
    if ".." in cleaned or "\\" in cleaned or "//" in cleaned.removeprefix("taisce://"):
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: path traversal or malformed segments are forbidden."
        )
    if not _TAISCE_REF_RE.match(cleaned):
        raise OpsPreviewValidationError(
            f"Invalid {field_name}: expected opaque 'taisce://ref/...' reference."
        )
    return cleaned


def validate_canonical_worker_uid(value: Any, *, field_name: str = "worker_uid") -> str:
    """Validate canonical Firstlight `wrk_<flower>` worker UID (rejecting legacy aliases)."""
    cleaned = validate_uid(value, field_name=field_name)
    if cleaned not in FIRSTLIGHT_BY_UID:
        if _LEGACY_WORKER_UID_RE.match(cleaned):
            raise OpsPreviewValidationError(
                f"Non-canonical worker UID {cleaned!r}; ops-preview/0.1 requires canonical "
                f"Firstlight wrk_<flower> IDs ({sorted(CANONICAL_WORKER_UIDS)})."
            )
        raise OpsPreviewValidationError(f"Unknown {field_name} {cleaned!r}.")
    return cleaned


def assert_no_secrets(payload: Any, *, path: str = "$") -> None:
    """Recursively reject secret-bearing keys or credential-shaped string values."""
    if isinstance(payload, dict):
        for k, v in payload.items():
            kl = str(k).lower()
            for forbidden in FORBIDDEN_SECRET_KEY_SUBSTRINGS:
                if forbidden in kl:
                    raise OpsPreviewSecretHygieneError(
                        f"Forbidden secret-like field {k!r} at {path}.{k}; "
                        "credentials, tokens, and login codes must never enter the preview seam."
                    )
            assert_no_secrets(v, path=f"{path}.{k}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_no_secrets(item, path=f"{path}[{idx}]")
    elif isinstance(payload, str):
        for pat in _SECRET_VALUE_PATTERNS:
            if pat.search(payload):
                raise OpsPreviewSecretHygieneError(
                    f"Secret-like token or credential pattern rejected at {path}."
                )


def make_envelope(
    scope: PreviewScope,
    generated_at: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    """Attach the shared immutable `ops-preview/0.1` envelope."""
    out = {
        "contract_version": CONTRACT_VERSION,
        "non_authoritative": True,
        "synthetic_only": True,
        "scope": scope.to_dict(),
        "generated_at": generated_at,
    }
    out.update(body)
    return out


def make_post_response(
    *,
    scope: PreviewScope,
    generated_at: str,
    request_uid: str,
    status: str,
    reason: str,
    revision: int,
    receipt_uid: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build a strictly contract-compliant POST response envelope."""
    if status not in POST_RESPONSE_STATUSES:
        raise OpsPreviewValidationError(f"Invalid POST response status: {status!r}")
    payload: dict[str, Any] = {
        "request_uid": request_uid,
        "status": status,
        "reason": reason,
        "revision": int(revision),
        "receipt_uid": receipt_uid,
        "authority_conferred": 0,
        "dispatch_performed": False,
    }
    if extra:
        payload.update(extra)
    return make_envelope(scope, generated_at, payload)
