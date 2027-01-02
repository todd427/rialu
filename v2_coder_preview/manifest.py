"""
v2_coder_preview/manifest.py — Immutable capability manifest, provider docs
provenance, permission profiles, Firstlight canonical fleet table, and
explicit ownership boundaries for RIALU-CODER-001.

Strict offline boundaries:
- Installed CLI versions default to UNKNOWN / unqualified (no real vendor
  binaries are ever invoked or probed).
- Documented invocation vs fake-harness verification vs real qualification
  ("NOT_RUN") are always reported as distinct fields.
- No assumed provider parity (e.g., MCode headless resume is explicitly
  unqualified and held by default).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Mapping, Optional

OPS_PREVIEW_CONTRACT_VERSION = "ops-preview/0.1"
CODER_MANIFEST_SCHEMA_VERSION = "coder-manifest/0.1"
DOCS_RETRIEVED_UTC = "2027-01-01"
FIRSTLIGHT_PINNED_COMMIT = "a9a894f71edb7106581f4c74410fa154482c9919"

SUPPORTED_CODERS: tuple[str, ...] = ("agy", "codex", "claude", "mcode")
PERMISSION_PROFILES: tuple[str, ...] = ("read_only_review", "standard_coding")
REAL_QUALIFICATION_STATUS = "NOT_RUN"

# Canonical floral fleet table from Firstlight commit a9a894f71edb7106581f4c74410fa154482c9919
# hosts/common/.config/garden/flowers
FIRSTLIGHT_FLOWERS: tuple[tuple[str, str, str], ...] = (
    ("daisy", "Daisy", "🌼"),
    ("iris", "Iris", "🪻"),
    ("rose", "Rose", "🌹"),
    ("lava", "Lava", "🌋"),
    ("lily", "Lily", "🪷"),
    ("poppy", "Poppy", "🌺"),
    ("tulip", "Tulip", "🌷"),
)

CANONICAL_WORKER_UID_BY_FLOWER: dict[str, str] = {
    host: f"wrk_{host}" for host, _, _ in FIRSTLIGHT_FLOWERS
}

# Explicit legacy alias mapping from CODER-001 synthetic IDs to canonical ops-preview/0.1 UIDs.
# Aliases are NEVER used for implicit authorization; only exact known flower pairs map deterministically.
LEGACY_WORKER_ALIAS_MAP: dict[str, str] = {
    f"worker-{host}-01": f"wrk_{host}" for host, _, _ in FIRSTLIGHT_FLOWERS
}


def canonicalize_worker_uid(worker_uid: str) -> str:
    """Resolve known CODER-001 legacy synthetic aliases to canonical Firstlight `wrk_<flower>` UIDs."""
    cleaned = worker_uid.strip() if isinstance(worker_uid, str) else ""
    return LEGACY_WORKER_ALIAS_MAP.get(cleaned, cleaned)

# Policy default exclusions (explicitly configurable per policy snapshot, default matches Wave 11 contract)
DEFAULT_POLICY_EXCLUDED_WORKERS: frozenset[str] = frozenset({"rose"})

# Component ownership contract (G0)
OWNERSHIP_BOUNDARIES: dict[str, dict[str, Any]] = {
    "rialu": {
        "owns": ("intent_capture", "portfolio_evidence_reconciliation", "owner_decisions_and_proposals"),
        "does_not_own": ("queue_claims", "direct_worker_exec", "credential_custody", "browser_authority_grant"),
        "faire_dependency": False,
    },
    "timire": {
        "owns": ("job_scheduling", "workload_placement_ranking", "atomic_claim_and_dispatch"),
        "pinned_repo_commit": "641790cb47ca0252de1ffdc5ffb53760a01a2454",
        "does_not_own": ("owner_decision_authority", "credential_custody"),
    },
    "worker_local_adapter": {
        "owns": (
            "local_capability_reporting",
            "command_argv_planning",
            "process_isolation_and_cleanup",
            "stream_event_parsing",
            "worker_local_auth_verification",
        ),
        "does_not_own": ("authority_grant_minting", "cross_worker_fallback", "auto_billing"),
    },
    "taisce": {
        "owns": ("credential_custody", "scoped_reference_issuance", "secret_audit"),
        "pinned_repo_commit": "d819a38194ac4229706ce76a585796b4dce80365",
        "does_not_own": ("job_execution_authority", "ui_secret_display"),
    },
    "teas_and_tomhas": {
        "owns": ("thermal_and_load_telemetry", "chat_context_observation"),
        "teas_pinned_repo_commit": "2af1679a0512a7802807f9f4ec704b4d754d9f00",
        "firstlight_pinned_repo_commit": FIRSTLIGHT_PINNED_COMMIT,
        "does_not_own": ("quota_inference", "authority_grant_minting"),
    },
}

# Global forbidden bypass / unsafe approval / blind resume flags across all providers
GLOBAL_FORBIDDEN_FLAGS: frozenset[str] = frozenset({
    "--dangerously-skip-permissions",
    "--bypass-permissions",
    "bypassPermissions",
    "dontAsk",
    "danger-full-access",
    "--dangerously-bypass-approvals-and-sandbox",
    "--yolo",
    "-y",
    "--yes",
    "--no-approval",
    "--skip-approvals",
    "--auto-approve-all",
    "--last",
    "--continue",
    "-c",
    "--latest",
})


@dataclass(frozen=True)
class ProviderDocReference:
    """Official documentation citation with retrieval date and documented version note."""

    provider: str
    url: str
    retrieved_utc: str
    documented_version: str
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "url": self.url,
            "retrieved_utc": self.retrieved_utc,
            "documented_version": self.documented_version,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class CapabilityQualification:
    """Explicit separation of documented vs fake-verified vs real qualification."""

    operation: str
    documented_support: str  # supported | conditional | interactive_only | undocumented | unknown
    fake_verified: bool
    real_qualification: str = REAL_QUALIFICATION_STATUS  # always NOT_RUN offline
    qualification_reason: str = ""
    fallback_recommendation: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation": self.operation,
            "documented_support": self.documented_support,
            "fake_verified": self.fake_verified,
            "real_qualification": self.real_qualification,
            "qualification_reason": self.qualification_reason,
            "fallback_recommendation": self.fallback_recommendation,
        }


@dataclass(frozen=True)
class PermissionProfileSpec:
    """Mapping of a neutral Rialú permission profile to provider flags."""

    profile: str  # read_only_review | standard_coding
    argv_flags: tuple[str, ...]
    allows_workspace_writes: bool
    approval_mode_summary: str
    never_lowers_approval: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "argv_flags": list(self.argv_flags),
            "allows_workspace_writes": self.allows_workspace_writes,
            "approval_mode_summary": self.approval_mode_summary,
            "never_lowers_approval": self.never_lowers_approval,
        }


@dataclass(frozen=True)
class TypedFlagSpec:
    """Strict allowlisted optional provider CLI flag schema (CODER-REV-01)."""

    flag: str
    arity: int = 0  # 0 (boolean flag) or 1 (flag + single typed value token)
    value_kind: str = "none"  # none | enum | positive_int
    allowed_values: tuple[str, ...] = ()
    min_int: Optional[int] = None
    max_int: Optional[int] = None
    allow_equals_form: bool = False  # Reject --flag=value unless explicitly permitted

    def to_dict(self) -> dict[str, Any]:
        return {
            "flag": self.flag,
            "arity": self.arity,
            "value_kind": self.value_kind,
            "allowed_values": list(self.allowed_values),
            "min_int": self.min_int,
            "max_int": self.max_int,
            "allow_equals_form": self.allow_equals_form,
        }


@dataclass(frozen=True)
class AuthSpec:
    """Documented authentication flow and constraints for a provider CLI."""

    provider_account_login_template: tuple[str, ...]
    provider_status_template: tuple[str, ...]
    supports_no_browser_or_device_flow: str  # documented | conditional | unknown_remote_callback
    supports_taisce_api_key_ref: bool
    provider_policy_notes: str
    unknown_remote_behavior_notes: str
    public_docs_url: str

    @property
    def auth_methods(self) -> tuple[str, ...]:
        if self.supports_taisce_api_key_ref:
            return ("provider_account", "vault_reference")
        return ("provider_account",)

    @property
    def unsupported_auth_methods(self) -> tuple[str, ...]:
        if self.supports_taisce_api_key_ref:
            return ()
        return ("vault_reference",)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_account_login_template": list(self.provider_account_login_template),
            "provider_status_template": list(self.provider_status_template),
            "supports_no_browser_or_device_flow": self.supports_no_browser_or_device_flow,
            "supports_taisce_api_key_ref": self.supports_taisce_api_key_ref,
            "auth_methods": list(self.auth_methods),
            "unsupported_auth_methods": list(self.unsupported_auth_methods),
            "provider_policy_notes": self.provider_policy_notes,
            "unknown_remote_behavior_notes": self.unknown_remote_behavior_notes,
            "public_docs_url": self.public_docs_url,
        }


@dataclass(frozen=True)
class ProviderCapabilityManifest:
    """Immutable capability manifest for a single coding-agent provider."""

    coder: str
    display_name: str
    vendor: str
    executable_name: str
    installed_version: str  # "unknown" by default (no real binary invoked)
    installed_version_qualified: bool
    real_execution_exposed: bool  # Always False in Wave 11 offline preview
    headless_start_template: tuple[str, ...]
    headless_resume_template: Optional[tuple[str, ...]]
    stream_format: str
    prompt_delivery_mode: str  # "stdin" (strictly separated from argv)
    supports_exact_native_session_id: bool
    headless_resume_qualified_offline: bool
    permission_profiles: tuple[PermissionProfileSpec, ...]
    capabilities: tuple[CapabilityQualification, ...]
    auth: AuthSpec
    forbidden_flags: tuple[str, ...]
    docs: tuple[ProviderDocReference, ...]
    parity_notes: str
    allowed_extra_flags: tuple[TypedFlagSpec, ...] = ()

    def __post_init__(self) -> None:
        if self.coder not in SUPPORTED_CODERS:
            raise ValueError(f"Unsupported coder id: {self.coder!r}")
        if self.real_execution_exposed:
            raise ValueError("Vendor real process execution must NOT be exposed in v2_coder_preview")
        if self.prompt_delivery_mode != "stdin":
            raise ValueError("Prompt must be separated from argv via stdin delivery")

    def get_allowed_extra_flag(self, flag: str) -> Optional[TypedFlagSpec]:
        for spec in self.allowed_extra_flags:
            if spec.flag == flag:
                return spec
        return None

    def get_permission_profile(self, profile: str) -> Optional[PermissionProfileSpec]:
        for spec in self.permission_profiles:
            if spec.profile == profile:
                return spec
        return None

    def get_capability(self, operation: str) -> Optional[CapabilityQualification]:
        for cap in self.capabilities:
            if cap.operation == operation:
                return cap
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "coder": self.coder,
            "display_name": self.display_name,
            "vendor": self.vendor,
            "executable_name": self.executable_name,
            "installed_version": self.installed_version,
            "installed_version_qualified": self.installed_version_qualified,
            "real_execution_exposed": self.real_execution_exposed,
            "real_qualification": REAL_QUALIFICATION_STATUS,
            "headless_start_template": list(self.headless_start_template),
            "headless_resume_template": (
                list(self.headless_resume_template)
                if self.headless_resume_template is not None
                else None
            ),
            "stream_format": self.stream_format,
            "prompt_delivery_mode": self.prompt_delivery_mode,
            "supports_exact_native_session_id": self.supports_exact_native_session_id,
            "headless_resume_qualified_offline": self.headless_resume_qualified_offline,
            "permission_profiles": {
                p.profile: p.to_dict() for p in self.permission_profiles
            },
            "capabilities": {
                c.operation: c.to_dict() for c in self.capabilities
            },
            "auth": self.auth.to_dict(),
            "auth_methods": list(self.auth.auth_methods),
            "unsupported_auth_methods": list(self.auth.unsupported_auth_methods),
            "supported_modes": (
                ["headless"]
                if self.headless_resume_qualified_offline
                else ["headless_start_only", "qualified_interactive_fallback"]
            ),
            "supported_operations": [
                c.operation for c in self.capabilities if c.fake_verified
            ],
            "headless_native_resume_qualified": self.headless_resume_qualified_offline,
            "allowed_extra_flags": [f.to_dict() for f in self.allowed_extra_flags],
            "forbidden_flags": list(self.forbidden_flags),
            "docs": [d.to_dict() for d in self.docs],
            "parity_notes": self.parity_notes,
        }


def build_default_provider_manifests() -> dict[str, ProviderCapabilityManifest]:
    """Construct the immutable default manifests for AGY, Codex, Claude Code, and MCode."""
    agy = ProviderCapabilityManifest(
        coder="agy",
        display_name="AGY",
        vendor="Google Antigravity",
        executable_name="agy",
        installed_version="unknown",
        installed_version_qualified=False,
        real_execution_exposed=False,
        headless_start_template=("agy", "-p", "--output-format", "stream-json"),
        headless_resume_template=(
            "agy",
            "--conversation",
            "<native_session_ref>",
            "-p",
            "--output-format",
            "stream-json",
        ),
        stream_format="ndjson/stream-json",
        prompt_delivery_mode="stdin",
        supports_exact_native_session_id=True,
        headless_resume_qualified_offline=True,
        permission_profiles=(
            PermissionProfileSpec(
                profile="read_only_review",
                argv_flags=("--approval-mode", "read-only"),
                allows_workspace_writes=False,
                approval_mode_summary="Read-only review; workspace writes and bypass disallowed",
            ),
            PermissionProfileSpec(
                profile="standard_coding",
                argv_flags=("--approval-mode", "workspace-write"),
                allows_workspace_writes=True,
                approval_mode_summary="Workspace-bounded coding; destructive/bypass flags disallowed",
            ),
        ),
        capabilities=(
            CapabilityQualification(
                operation="start",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented `agy -p --output-format stream-json`; verified in synthetic fake harness only; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="resume",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented exact conversation ID (`--conversation <id>`); blind latest resume disallowed; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="queue_followup",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Queued turn delivered by adapter only at safe turn-complete boundary.",
            ),
            CapabilityQualification(
                operation="pause_at_checkpoint",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Adapter-level safe checkpoint boundary; raw SIGSTOP prohibited.",
            ),
            CapabilityQualification(
                operation="cancel",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Owned fake process-group SIGTERM/acknowledgment verified; real daemon cancel NOT_RUN.",
            ),
            CapabilityQualification(
                operation="handoff",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Creates new native session carrying immutable evidence lineage.",
            ),
        ),
        auth=AuthSpec(
            provider_account_login_template=("agy", "login", "--no-browser"),
            provider_status_template=("agy", "login", "--status"),
            supports_no_browser_or_device_flow="documented",
            supports_taisce_api_key_ref=False,
            provider_policy_notes="Google account OAuth via `--no-browser` prints one-time authorization URL and accepts verification code in private worker channel; vault_reference API-key mode is NOT declared supported in ops-preview/0.1.",
            unknown_remote_behavior_notes="Exact token refresh TTL, `--status` JSON schema across installed AGY versions, and remote SSH callback edge cases remain unqualified until live worker qualification.",
            public_docs_url="https://antigravity.google/docs/install/",
        ),
        forbidden_flags=tuple(sorted(GLOBAL_FORBIDDEN_FLAGS | {"--auto-approve", "--full-auto"})),
        allowed_extra_flags=(),
        docs=(
            ProviderDocReference(
                provider="agy",
                url="https://antigravity.google/docs/install/",
                retrieved_utc=DOCS_RETRIEVED_UTC,
                documented_version="public-docs-2027-01 (unpinned; local installed version unknown)",
                notes="Headless `-p`, `--output-format stream-json`, `--conversation <id>`, `agy login --no-browser`, `agy login --status`.",
            ),
        ),
        parity_notes="Installed AGY CLI version and exact approval flag spelling on Iris/fleet hosts are NOT verified locally (real binary never invoked).",
    )

    codex = ProviderCapabilityManifest(
        coder="codex",
        display_name="Codex",
        vendor="OpenAI",
        executable_name="codex",
        installed_version="unknown",
        installed_version_qualified=False,
        real_execution_exposed=False,
        headless_start_template=("codex", "exec", "--json"),
        headless_resume_template=(
            "codex",
            "exec",
            "resume",
            "<native_session_ref>",
            "--json",
        ),
        stream_format="ndjson/codex-exec-json",
        prompt_delivery_mode="stdin",
        supports_exact_native_session_id=True,
        headless_resume_qualified_offline=True,
        permission_profiles=(
            PermissionProfileSpec(
                profile="read_only_review",
                argv_flags=("--sandbox", "read-only"),
                allows_workspace_writes=False,
                approval_mode_summary="Default non-interactive read-only sandbox; no workspace edits",
            ),
            PermissionProfileSpec(
                profile="standard_coding",
                argv_flags=("--sandbox", "workspace-write"),
                allows_workspace_writes=True,
                approval_mode_summary="Workspace-write sandbox; `danger-full-access` and approval bypass strictly forbidden",
            ),
        ),
        capabilities=(
            CapabilityQualification(
                operation="start",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented `codex exec --json --sandbox read-only|workspace-write`; verified in synthetic fake harness only; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="resume",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented `codex exec resume <exact_id>`; `--last` strictly forbidden; sandbox preservation on resume must be verified per installed version.",
            ),
            CapabilityQualification(
                operation="queue_followup",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Queued turn dispatched as exact-ID resume only after safe turn boundary.",
            ),
            CapabilityQualification(
                operation="pause_at_checkpoint",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Adapter-level safe checkpoint boundary; raw SIGSTOP prohibited.",
            ),
            CapabilityQualification(
                operation="cancel",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Owned fake process-group termination and receipt verified; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="handoff",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Creates new native session carrying immutable evidence lineage.",
            ),
        ),
        auth=AuthSpec(
            provider_account_login_template=("codex", "login", "--device-auth"),
            provider_status_template=("codex", "login", "status"),
            supports_no_browser_or_device_flow="conditional",
            supports_taisce_api_key_ref=True,
            provider_policy_notes="Device-code auth (`codex login --device-auth`) requires account/workspace policy enablement; API key billing alternative (`--with-api-key` via Taisce ref) must never be auto-selected or substituted silently.",
            unknown_remote_behavior_notes="Exact device-code polling timeout, exit code nuances of `codex login status`, and org-level device-auth policy enforcement remain unqualified locally.",
            public_docs_url="https://learn.chatgpt.com/docs/auth",
        ),
        forbidden_flags=tuple(
            sorted(
                GLOBAL_FORBIDDEN_FLAGS
                | {"--full-auto", "--ask-for-approval=never", "--sandbox=danger-full-access"}
            )
        ),
        allowed_extra_flags=(
            TypedFlagSpec(
                flag="--color",
                arity=1,
                value_kind="enum",
                allowed_values=("never",),
                allow_equals_form=False,
            ),
        ),
        docs=(
            ProviderDocReference(
                provider="codex",
                url="https://learn.chatgpt.com/docs/auth",
                retrieved_utc=DOCS_RETRIEVED_UTC,
                documented_version="public-docs-2027-01 (unpinned; local installed version unknown)",
                notes="Headless `codex exec --json --sandbox read-only|workspace-write`, `codex exec resume <id>`, `codex login --device-auth`, `codex login status`.",
            ),
        ),
        parity_notes="Historic Codex versions had a bug dropping sandbox profile on resume; installed version and resume sandbox retention must be qualified during live pilot.",
    )

    claude = ProviderCapabilityManifest(
        coder="claude",
        display_name="Claude Code",
        vendor="Anthropic",
        executable_name="claude",
        installed_version="unknown",
        installed_version_qualified=False,
        real_execution_exposed=False,
        headless_start_template=(
            "claude",
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
        ),
        headless_resume_template=(
            "claude",
            "-p",
            "--resume",
            "<native_session_ref>",
            "--output-format",
            "stream-json",
            "--verbose",
        ),
        stream_format="ndjson/claude-stream-json",
        prompt_delivery_mode="stdin",
        supports_exact_native_session_id=True,
        headless_resume_qualified_offline=True,
        permission_profiles=(
            PermissionProfileSpec(
                profile="read_only_review",
                argv_flags=("--permission-mode", "plan"),
                allows_workspace_writes=False,
                approval_mode_summary="Plan/read-only analysis mode; edits and permission bypass forbidden",
            ),
            PermissionProfileSpec(
                profile="standard_coding",
                argv_flags=("--permission-mode", "acceptEdits"),
                allows_workspace_writes=True,
                approval_mode_summary="Scoped file edits with explicit prompts for shell/high-risk tools; `bypassPermissions` and `dontAsk` strictly forbidden",
            ),
        ),
        capabilities=(
            CapabilityQualification(
                operation="start",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented `claude -p --output-format stream-json --verbose`; `--verbose` mandatory with `stream-json`; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="resume",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented `--resume <exact_id>`; blind `--continue` strictly forbidden; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="queue_followup",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Queued follow-up delivered via exact `--resume` only at safe turn boundary.",
            ),
            CapabilityQualification(
                operation="pause_at_checkpoint",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Adapter-level safe checkpoint boundary; raw SIGSTOP prohibited.",
            ),
            CapabilityQualification(
                operation="cancel",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Owned fake process-group termination verified; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="handoff",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Creates new native session carrying immutable evidence lineage.",
            ),
        ),
        auth=AuthSpec(
            provider_account_login_template=("claude", "auth", "login"),
            provider_status_template=("claude", "auth", "status"),
            supports_no_browser_or_device_flow="unknown_remote_callback",
            supports_taisce_api_key_ref=True,
            provider_policy_notes="Official `claude auth login` (browser/OAuth or `--console`) and `claude auth status` (JSON status, exit 0/1); remote headless login may require a qualified private terminal callback/SSH tunnel or approved scoped Taisce API credential reference (distinct billing mode, never auto-switched).",
            unknown_remote_behavior_notes="Exact remote headless OAuth callback behavior without local browser on Iris/fleet Linux hosts is unqualified locally; firstlight daisy.npm.txt lists `@anthropic-ai/claude-code` without pinned version and iris has no npm manifest.",
            public_docs_url="https://code.claude.com/docs/en/cli-reference",
        ),
        forbidden_flags=tuple(
            sorted(
                GLOBAL_FORBIDDEN_FLAGS
                | {"--permission-mode=bypassPermissions", "--permission-mode=dontAsk"}
            )
        ),
        allowed_extra_flags=(
            TypedFlagSpec(
                flag="--max-turns",
                arity=1,
                value_kind="positive_int",
                min_int=1,
                max_int=50,
                allow_equals_form=False,
            ),
        ),
        docs=(
            ProviderDocReference(
                provider="claude",
                url="https://code.claude.com/docs/en/cli-reference",
                retrieved_utc=DOCS_RETRIEVED_UTC,
                documented_version="public-docs-2027-01 (unpinned; firstlight daisy.npm.txt unpinned; iris unknown)",
                notes="Headless `claude -p --output-format stream-json --verbose`, `--resume <id>`, `--permission-mode plan|default|acceptEdits`, `claude auth login`, `claude auth status`.",
            ),
        ),
        parity_notes="`--verbose` is documented as required alongside `--output-format stream-json`; remote non-browser auth callback requires live qualification or approved Taisce ref.",
    )

    mcode = ProviderCapabilityManifest(
        coder="mcode",
        display_name="MCode",
        vendor="MiniMax",
        executable_name="mcode",
        installed_version="unknown",
        installed_version_qualified=False,
        real_execution_exposed=False,
        headless_start_template=("mcode", "exec", "--output-format", "stream-json"),
        headless_resume_template=None,  # Explicitly unqualified headless resume by default!
        stream_format="ndjson/mcode-stream-json",
        prompt_delivery_mode="stdin",
        supports_exact_native_session_id=False,  # Unqualified for installed headless version
        headless_resume_qualified_offline=False,
        permission_profiles=(
            PermissionProfileSpec(
                profile="read_only_review",
                argv_flags=("--prompt-mode", "coding", "--sandbox", "read-only"),
                allows_workspace_writes=False,
                approval_mode_summary="Read-only review mode (exact installed flag support must be qualified on host)",
            ),
            PermissionProfileSpec(
                profile="standard_coding",
                argv_flags=("--prompt-mode", "coding"),
                allows_workspace_writes=True,
                approval_mode_summary="Standard coding mode; no bypass or auto-approve flags permitted",
            ),
        ),
        capabilities=(
            CapabilityQualification(
                operation="start",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Documented `mcode exec` with `--output-format stream-json` / `--cwd` (prompt-mode documented from v0.4.7); local installed version unknown; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="resume",
                documented_support="conditional",
                fake_verified=False,
                qualification_reason=(
                    "HELD_UNQUALIFIED: Public MiniMax docs mention `--session <id>` alongside interactive TUI "
                    "and SDK flows, but headless `mcode exec` exact-ID resume compatibility and prompt-mode "
                    "persistence on the installed host version are NOT qualified. No assumed provider parity."
                ),
                fallback_recommendation=(
                    "Use explicit `handoff` to start a new native session carrying immutable evidence/checkpoint "
                    "lineage, or route to an explicitly qualified interactive adapter / qualified alternate coder."
                ),
            ),
            CapabilityQualification(
                operation="queue_followup",
                documented_support="unknown",
                fake_verified=False,
                qualification_reason="HELD_UNQUALIFIED: Depends on qualified headless multi-turn resume route.",
                fallback_recommendation="Complete current turn and create an explicit handoff session.",
            ),
            CapabilityQualification(
                operation="pause_at_checkpoint",
                documented_support="conditional",
                fake_verified=True,
                qualification_reason="Adapter-level safe checkpoint boundary retains evidence; raw SIGSTOP prohibited.",
            ),
            CapabilityQualification(
                operation="cancel",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Owned fake process-group termination verified; real binary NOT_RUN.",
            ),
            CapabilityQualification(
                operation="handoff",
                documented_support="supported",
                fake_verified=True,
                qualification_reason="Explicit qualified alternate for MCode continuation: spawns new native session referencing preserved evidence.",
            ),
        ),
        auth=AuthSpec(
            provider_account_login_template=("mcode", "login", "--region", "global"),
            provider_status_template=("mcode", "status"),
            supports_no_browser_or_device_flow="unknown_remote_callback",
            supports_taisce_api_key_ref=False,
            provider_policy_notes="Global accounts require `mcode login --region global` (distinct from mainland China `mcode login`); vault_reference API-key mode is NOT declared supported in ops-preview/0.1. Official docs show `/status` inside interactive TUI, so headless non-interactive status probe requires local version qualification. Never copy tokens between machines.",
            unknown_remote_behavior_notes="Exact non-browser SSH callback behavior for `mcode login --region global` and machine-readable CLI auth status exit codes are unqualified locally.",
            public_docs_url="https://code.minimax.io/docs/cli/quick-start",
        ),
        forbidden_flags=tuple(sorted(GLOBAL_FORBIDDEN_FLAGS | {"--region=cn-auto-fallback"})),
        allowed_extra_flags=(),
        docs=(
            ProviderDocReference(
                provider="mcode",
                url="https://code.minimax.io/docs/cli/quick-start",
                retrieved_utc=DOCS_RETRIEVED_UTC,
                documented_version="public-docs-2027-01 (references >=0.4.7 for --prompt-mode; local installed version unknown)",
                notes="Headless `mcode exec` (`--output-format text|json|stream-json`, `--cwd`), `mcode login --region global`; exact headless resume route intentionally held unqualified.",
            ),
        ),
        parity_notes=(
            "Do NOT assume provider parity with AGY/Codex/Claude: MCode headless resume is held unqualified "
            "unless explicit installed-version qualification evidence is supplied; offer explicit handoff "
            "or qualified interactive alternate."
        ),
    )

    return {
        "agy": agy,
        "codex": codex,
        "claude": claude,
        "mcode": mcode,
    }


@dataclass(frozen=True)
class WorkerCoderState:
    """Observed per-worker capability and qualification state for a single coder."""

    coder: str
    installed_version: Optional[str] = None  # None -> unknown
    version_qualified_for_headless: bool = False
    version_qualified_for_resume: bool = False
    auth_state: str = "unverified"
    account_ref: Optional[str] = None
    quota_state: str = "unknown"  # ok | low | exhausted | unknown
    billing_mode: str = "provider_account"  # provider_account | vault_reference
    qualification_notes: str = "Installed version not verified; synthetic fixture state only."

    def to_dict(self) -> dict[str, Any]:
        return {
            "coder": self.coder,
            "installed_version": self.installed_version or "unknown",
            "version_qualified_for_headless": self.version_qualified_for_headless,
            "version_qualified_for_resume": self.version_qualified_for_resume,
            "auth_state": self.auth_state,
            "account_ref": self.account_ref,
            "quota_state": self.quota_state,
            "billing_mode": self.billing_mode,
            "real_qualification": REAL_QUALIFICATION_STATUS,
            "qualification_notes": self.qualification_notes,
        }


@dataclass(frozen=True)
class WorkerSnapshot:
    """Synthetic worker snapshot matching Wave 11 GET /workers semantics."""

    worker_uid: str
    name: str
    floral_icon: str
    online: bool
    freshness: str  # fresh | stale | unknown
    heartbeat_age_seconds: Optional[int]  # None -> unknown (never 0!)
    cpu_available_cores: Optional[int]  # None -> unknown (never 0!)
    ram_available_gb: Optional[float]  # None -> unknown (never 0!)
    policy_excluded: bool = False
    policy_exclusion_reason: Optional[str] = None
    coders: tuple[WorkerCoderState, ...] = ()
    aliases: tuple[str, ...] = ()

    def get_coder_state(self, coder: str) -> Optional[WorkerCoderState]:
        for c in self.coders:
            if c.coder == coder:
                return c
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "worker_uid": self.worker_uid,
            "name": self.name,
            "floral_icon": self.floral_icon,
            "aliases": list(self.aliases),
            "online": self.online,
            "freshness": self.freshness,
            "heartbeat_age_seconds": self.heartbeat_age_seconds,
            "resources": {
                "cpu_available_cores": self.cpu_available_cores,
                "ram_available_gb": self.ram_available_gb,
                "unknown_is_not_zero": True,
            },
            "policy_excluded": self.policy_excluded,
            "policy_exclusion_reason": self.policy_exclusion_reason,
            "coders": {c.coder: c.to_dict() for c in self.coders},
        }


class CoderManifestRegistry:
    """Immutable registry exposing provider manifests and canonical digest."""

    def __init__(
        self,
        manifests: Optional[Mapping[str, ProviderCapabilityManifest]] = None,
    ) -> None:
        source = manifests if manifests is not None else build_default_provider_manifests()
        self._manifests: dict[str, ProviderCapabilityManifest] = {
            k: source[k] for k in sorted(source.keys())
        }

    @property
    def coders(self) -> tuple[str, ...]:
        return tuple(self._manifests.keys())

    def get(self, coder: str) -> Optional[ProviderCapabilityManifest]:
        return self._manifests.get(coder)

    def require(self, coder: str) -> ProviderCapabilityManifest:
        m = self._manifests.get(coder)
        if m is None:
            raise KeyError(f"Unknown coder adapter: {coder!r}")
        return m

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "schema_version": CODER_MANIFEST_SCHEMA_VERSION,
            "docs_retrieved_utc": DOCS_RETRIEVED_UTC,
            "real_qualification": REAL_QUALIFICATION_STATUS,
            "real_execution_exposed": False,
            "firstlight_pinned_commit": FIRSTLIGHT_PINNED_COMMIT,
            "firstlight_flowers": [
                {"worker_uid": f"wrk_{h}", "host": h, "display_name": n, "icon": i}
                for h, n, i in FIRSTLIGHT_FLOWERS
            ],
            "default_policy_excluded_workers": sorted(DEFAULT_POLICY_EXCLUDED_WORKERS),
            "ownership_boundaries": OWNERSHIP_BOUNDARIES,
            "providers": {k: v.to_dict() for k, v in self._manifests.items()},
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        payload["manifest_sha256"] = hashlib.sha256(canonical).hexdigest()
        return payload
