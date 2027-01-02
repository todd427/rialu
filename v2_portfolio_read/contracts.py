"""
v2_portfolio_read/contracts.py — Shared read-model contract constants, scope
resolution, secret/path hygiene enforcement, validation helpers, and canonical
Firstlight floral worker definitions.

Conforms to:
- docs/v2/wave11-operations-contract.md (`ops-preview/0.1`)
- docs/v2/wave12-execution.md (`RIALU-PORTFOLIO-001` read-model source adapters)
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

OPS_CONTRACT_VERSION = "ops-preview/0.1"
SYSTEM_CONTRACT_VERSION = "system-read/0.1"
MCP_RECONCILE_CONTRACT_VERSION = "mcp-reconcile/0.1"

# Pinned reference commits verified during G0 (evidence metadata only)
PINNED_EVIDENCE_REFS: dict[str, str] = {
    "wave12_registration": "a16c8267f136d8531f6ec63bb149ac4e01a37402",
    "rialu_main": "8ca353fc3fbabf50e3c4757283767caea7bfabb8",
    "w9_report_tip": "434be95f833526407f2ec0fe7a8ddd10cf254e94",
    "ops_001_report_tip": "db732d0c9b36adbe8906fa9f56bde5ce9cf28b64",
    "ux_002_report_tip": "127d8d2f3a437e6dd365f307198517a5dd1ea76a",
    "foxxe_mcp_manifest": "3e6912074d9519ff23e57801714e8de8b5129e34",
    "firstlight_flowers": "a9a894f71edb7106581f4c74410fa154482c9919",
}

# Brief source status vocabulary (aligned with routers/briefs.py)
BRIEF_SOURCE_STATUSES: frozenset[str] = frozenset({
    "not-started",
    "ready",
    "in-progress",
    "parked",
    "done",
    "unknown",
})

# Distinct scientific / engineering verdicts (immutable; never relabelled by disposition)
SCIENTIFIC_VERDICTS: frozenset[str] = frozenset({
    "PASS_ENGINEERING",
    "PASS_ENGINEERING_BOUNDED",
    "FAIL",
    "BLOCKED",
    "WITHHELD",
    "UNKNOWN",
    "NONE",
})

UNACCEPTABLE_VERDICTS: frozenset[str] = frozenset({
    "FAIL",
    "BLOCKED",
    "WITHHELD",
    "UNKNOWN",
    "NONE",
})

# Separate governance / owner disposition vocabulary
OWNER_DISPOSITIONS: frozenset[str] = frozenset({
    "pending",
    "accept_bounded",
    "request_revision",
    "follow_on",
    "defer",
    "decline",
    "retain_block",
    "reopened",
})

# Evidence classification vocabulary (docs/v2/wave11-operations-contract.md)
EVIDENCE_CLASSIFICATIONS: frozenset[str] = frozenset({
    "report",
    "registration",
    "registry",
    "worker",
    "unverified",
})

# Freshness states — never coerced to 0 or healthy
FRESHNESS_STATES: frozenset[str] = frozenset({
    "fresh",
    "stale",
    "absent",
    "unprobed",
    "unprobeable_from_cloud",
    "unavailable",
    "unconfigured",
    "unknown",
})

# Canonical Firstlight floral fleet identities (from firstlight a9a894f7 hosts/common/.config/garden/flowers)
FIRSTLIGHT_WORKERS: tuple[dict[str, Any], ...] = (
    {
        "worker_uid": "wrk_daisy",
        "hostname": "daisy",
        "display_name": "Daisy",
        "glyph": "🌼",
        "role": "dispatcher_and_ops",
        "policy_excluded": False,
        "intermittent_by_design": False,
        "wsl2_no_thermal_sensor": False,
    },
    {
        "worker_uid": "wrk_iris",
        "hostname": "iris",
        "display_name": "Iris",
        "glyph": "🪻",
        "role": "workstation",
        "policy_excluded": False,
        "intermittent_by_design": False,
        "wsl2_no_thermal_sensor": False,
    },
    {
        "worker_uid": "wrk_rose",
        "hostname": "rose",
        "display_name": "Rose",
        "glyph": "🌹",
        "role": "policy_excluded_host",
        "policy_excluded": True,
        "intermittent_by_design": False,
        "wsl2_no_thermal_sensor": True,
    },
    {
        "worker_uid": "wrk_lava",
        "hostname": "lava",
        "display_name": "Lava",
        "glyph": "🌋",
        "role": "mobile_laptop",
        "policy_excluded": False,
        "intermittent_by_design": True,
        "wsl2_no_thermal_sensor": True,
    },
    {
        "worker_uid": "wrk_lily",
        "hostname": "lily",
        "display_name": "Lily",
        "glyph": "🪷",
        "role": "dual_gpu_workstation",
        "policy_excluded": False,
        "intermittent_by_design": False,
        "wsl2_no_thermal_sensor": False,
    },
    {
        "worker_uid": "wrk_poppy",
        "hostname": "poppy",
        "display_name": "Poppy",
        "glyph": "🌺",
        "role": "integration_workstation",
        "policy_excluded": False,
        "intermittent_by_design": False,
        "wsl2_no_thermal_sensor": False,
    },
    {
        "worker_uid": "wrk_tulip",
        "hostname": "tulip",
        "display_name": "Tulip",
        "glyph": "🌷",
        "role": "ui_workstation",
        "policy_excluded": False,
        "intermittent_by_design": False,
        "wsl2_no_thermal_sensor": False,
    },
)

FIRSTLIGHT_BY_UID: dict[str, dict[str, Any]] = {
    w["worker_uid"]: w for w in FIRSTLIGHT_WORKERS
}
FIRSTLIGHT_BY_HOST: dict[str, dict[str, Any]] = {
    w["hostname"]: w for w in FIRSTLIGHT_WORKERS
}


# ── Typed Exceptions ─────────────────────────────────────────────────────────

class PortfolioReadError(Exception):
    """Base error for v2_portfolio_read."""

    http_status: int = 500


class PortfolioValidationError(PortfolioReadError):
    """Malformed input, unsupported filter/format, or invalid timestamp/UID."""

    http_status: int = 400


class PortfolioAccessDeniedError(PortfolioReadError):
    """Scope / IDOR violation; fails closed with HTTP 403."""

    http_status: int = 403


class PortfolioNotFoundError(PortfolioReadError):
    """Entity UID not found."""

    http_status: int = 404


class PortfolioSecretHygieneError(PortfolioReadError):
    """Detected forbidden secret value, credential key, or private secret path."""

    http_status: int = 400


class PortfolioWriteForbiddenError(PortfolioReadError):
    """Attempted write or external side effect inside read-only adapter layer."""

    http_status: int = 403


# ── Scope Resolution ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ReadScope:
    """Explicit, server-side read authorization scope.

    Never inferred from display aliases, slugs, or hostnames.
    `assistant` and `restricted_contributor` never confer implicit owner privileges.
    """

    selected: str
    canonical_role: str
    actor_id: str
    allowed_classifications: frozenset[str]
    allowed_programme_uids: frozenset[str]
    can_view_sensitive_system_details: bool
    can_export_full_records: bool
    mapped_from: Optional[str] = None
    mapping_note: Optional[str] = None

    def allows_classification(self, classification: Optional[str]) -> bool:
        cls = (classification or "internal").strip().lower()
        return cls in self.allowed_classifications

    def allows_programme(self, programme_uid: Optional[str]) -> bool:
        if not programme_uid:
            return True
        return programme_uid in self.allowed_programme_uids

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "selected": self.selected,
            "canonical_role": self.canonical_role,
            "actor_id": self.actor_id,
            "allowed_classifications": sorted(self.allowed_classifications),
            "allowed_programme_uids": sorted(self.allowed_programme_uids),
            "can_view_sensitive_system_details": self.can_view_sensitive_system_details,
            "can_export_full_records": self.can_export_full_records,
            "read_only": True,
            "authority_conferred": 0,
        }
        if self.mapped_from is not None:
            out["mapped_from"] = self.mapped_from
            out["mapping_note"] = self.mapping_note
        return out


def resolve_read_scope(scope_name: Any) -> ReadScope:
    """Resolve an explicit read scope fail-closed.

    Wave 12 shared contract rule:
    - `owner`: full scoped fixture visibility (still read-only, non-authoritative).
    - `assistant`: internal + public_safe across non-restricted programmes; no
      restricted canary access; preview assistant is NOT an implicit role grant.
    - `viewer`: public_safe only across limited programmes; redacted system details.
    - `restricted_contributor`: explicitly mapped from UX-002 vocabulary to
      non-elevating restricted viewer-class permissions (never owner/assistant).
    """
    if not isinstance(scope_name, str) or not scope_name.strip():
        raise PortfolioValidationError("Scope must be a non-empty string.")
    cleaned = scope_name.strip().lower()

    if cleaned == "owner":
        return ReadScope(
            selected="owner",
            canonical_role="owner",
            actor_id="synth-owner",
            allowed_classifications=frozenset({"public_safe", "internal", "restricted"}),
            allowed_programme_uids=frozenset({
                "prg_aire",
                "prg_infra",
                "prg_robotics",
                "prg_research",
                "prg_restricted_canary",
            }),
            can_view_sensitive_system_details=True,
            can_export_full_records=True,
        )
    if cleaned == "assistant":
        return ReadScope(
            selected="assistant",
            canonical_role="assistant",
            actor_id="synth-assistant-alpha",
            allowed_classifications=frozenset({"public_safe", "internal"}),
            allowed_programme_uids=frozenset({
                "prg_aire",
                "prg_infra",
                "prg_robotics",
                "prg_research",
            }),
            can_view_sensitive_system_details=False,
            can_export_full_records=False,
        )
    if cleaned == "viewer":
        return ReadScope(
            selected="viewer",
            canonical_role="viewer",
            actor_id="synth-viewer",
            allowed_classifications=frozenset({"public_safe"}),
            allowed_programme_uids=frozenset({"prg_aire", "prg_infra"}),
            can_view_sensitive_system_details=False,
            can_export_full_records=False,
        )
    if cleaned == "restricted_contributor":
        return ReadScope(
            selected="viewer",
            canonical_role="viewer",
            actor_id="synth-restricted-contributor",
            allowed_classifications=frozenset({"public_safe"}),
            allowed_programme_uids=frozenset({"prg_aire", "prg_infra"}),
            can_view_sensitive_system_details=False,
            can_export_full_records=False,
            mapped_from="restricted_contributor",
            mapping_note=(
                "Explicitly mapped to non-elevating viewer read scope per Wave 12 "
                "shared contract; grants zero restricted or write authority."
            ),
        )
    raise PortfolioValidationError(
        f"Unknown read scope {scope_name!r}; expected 'owner', 'assistant', "
        "'viewer', or 'restricted_contributor'."
    )


# ── Validation, Hashing & Secret / Path Hygiene ──────────────────────────────

_UID_SAFE_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{1,95}$")

FORBIDDEN_SECRET_KEY_SUBSTRINGS: tuple[str, ...] = (
    "api_key",
    "secret",
    "password",
    "passwd",
    "bearer_token",
    "access_token",
    "refresh_token",
    "private_key",
    "oauth_token",
    "client_secret",
    "totp_secret",
    "device_code",
    "login_code",
    "cookie",
    "authorization_header",
    "jwt",
)

# Allow safe metadata reference keys that explicitly hold non-secret identifiers/booleans
SAFE_KEY_ALLOWLIST: frozenset[str] = frozenset({
    "auth_key_ref",
    "api_key_name",
    "secret_hygiene_verified",
    "credentials_present",
    "credentials_logged",
    "requires_secret_scope",
})

_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-[a-zA-Z0-9_-]{16,}\b"),
    re.compile(r"\bgh[pousr]_[a-zA-Z0-9]{16,}\b"),
    re.compile(r"\bBearer\s+[a-zA-Z0-9._-]{16,}\b", re.IGNORECASE),
    re.compile(r"\beyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bfo1_[a-zA-Z0-9_-]{16,}\b"),
)

_FORBIDDEN_SECRET_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(^|[\\/\s])\.ssh([\\/]|$)"),
    re.compile(r"(^|[\\/\s])\.aws([\\/]|$)"),
    re.compile(r"(^|[\\/\s])\.gnupg([\\/]|$)"),
    re.compile(r"(^|[\\/\s])oauth_state\.json($|\s)"),
    re.compile(r"(^|[\\/\s])oauth\.db($|\s)"),
    re.compile(r"(^|[\\/\s])/data/rialu\.db($|\s)"),
    re.compile(r"(^|[\\/\s])/data/taisce\.db($|\s)"),
    re.compile(r"(^|[\\/\s])\.env($|\.(local|prod|production)$)"),
    re.compile(r"(^|[\\/\s])id_rsa($|\s)"),
    re.compile(r"(^|[\\/\s])id_ed25519($|\s)"),
    re.compile(r"(^|[\\/\s])/home/Projects/Keys([\\/]|$)"),
)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_sha256(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def parse_strict_utc(value: Any, *, field_name: str = "timestamp") -> datetime:
    """Parse an ISO-8601 UTC timestamp string strictly."""
    if not isinstance(value, str) or not value.strip():
        raise PortfolioValidationError(f"{field_name} must be a non-empty ISO-8601 UTC string.")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise PortfolioValidationError(f"Malformed {field_name}: {value!r}") from exc
    if dt.tzinfo is None:
        raise PortfolioValidationError(
            f"{field_name} must include explicit UTC timezone: {value!r}"
        )
    return dt.astimezone(timezone.utc)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def validate_uid(value: Any, *, field_name: str) -> str:
    """Validate an opaque stable identifier, rejecting path traversal or control chars."""
    if not isinstance(value, str):
        raise PortfolioValidationError(f"Invalid {field_name}: must be a string.")
    cleaned = value.strip()
    if ".." in cleaned or "/" in cleaned or "\\" in cleaned:
        raise PortfolioValidationError(f"Invalid {field_name}: path traversal rejected.")
    if not _UID_SAFE_RE.match(cleaned):
        raise PortfolioValidationError(
            f"Invalid {field_name}: expected safe opaque identifier string."
        )
    return cleaned


def validate_positive_int(
    value: Any,
    *,
    field_name: str,
    minimum: int = 1,
    maximum: int = 1000,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PortfolioValidationError(f"{field_name} must be an integer.")
    if value < minimum or value > maximum:
        raise PortfolioValidationError(
            f"{field_name} must be between {minimum} and {maximum}; got {value}."
        )
    return value


def sanitize_csv_cell(value: Any) -> Any:
    """Prevent CSV formula injection in exported spreadsheets."""
    if not isinstance(value, str):
        return value
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def assert_no_secrets_or_paths(payload: Any, *, path: str = "$") -> None:
    """Recursively reject raw credentials, secret keys, and secret filesystem paths."""
    if isinstance(payload, dict):
        for k, v in payload.items():
            kl = str(k).lower()
            if kl not in SAFE_KEY_ALLOWLIST:
                for forbidden in FORBIDDEN_SECRET_KEY_SUBSTRINGS:
                    if forbidden in kl:
                        raise PortfolioSecretHygieneError(
                            f"Forbidden secret-like field {k!r} at {path}.{k}; "
                            "raw credentials and tokens must never appear in read models."
                        )
            assert_no_secrets_or_paths(v, path=f"{path}.{k}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_no_secrets_or_paths(item, path=f"{path}[{idx}]")
    elif isinstance(payload, str):
        for pat in _SECRET_VALUE_PATTERNS:
            if pat.search(payload):
                raise PortfolioSecretHygieneError(
                    f"Secret-like credential token pattern rejected at {path}."
                )
        for pat in _FORBIDDEN_SECRET_PATH_PATTERNS:
            if pat.search(payload):
                raise PortfolioSecretHygieneError(
                    f"Forbidden private/credential filesystem path rejected at {path}."
                )


def compute_freshness(
    observed_at: Optional[str],
    as_of_dt: datetime,
    *,
    stale_after_seconds: float,
    unobserved_state: str = "absent",
) -> tuple[str, Optional[float]]:
    """Compute (freshness, age_seconds) without ever coercing missing timestamps to 0."""
    if not observed_at:
        return unobserved_state, None
    obs_dt = parse_strict_utc(observed_at, field_name="observed_at")
    age_s = round((as_of_dt - obs_dt).total_seconds(), 1)
    if age_s < 0:
        return "stale", age_s
    if age_s > stale_after_seconds:
        return "stale", age_s
    return "fresh", age_s


def make_read_envelope(
    *,
    contract_version: str,
    scope: ReadScope,
    generated_at: str,
    source_mode: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    """Attach standard read-only, non-authoritative provenance envelope."""
    envelope: dict[str, Any] = {
        "contract_version": contract_version,
        "non_authoritative": True,
        "read_only": True,
        "synthetic_only": True,
        "live_data_connected": False,
        "source_mode": source_mode,
        "scope": scope.to_dict(),
        "generated_at": generated_at,
    }
    envelope.update(body)
    assert_no_secrets_or_paths(envelope)
    return envelope
