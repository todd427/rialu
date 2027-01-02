"""
v2_coder_preview/planner.py — Explicit Auto vs user coder/worker selection,
exclusion-reason accounting, and safe argv-separated command planning.

Safety invariants:
- No auto billing or silent fallback to another credential, coder, or host.
- Never lowers approval mode, accepts bypass flags, or interpolates prompts
  into a shell string.
- Missing native session ID or unsupported/unqualified operation (including
  MCode unqualified headless resume) is modeled as HELD with explicit reasons
  and qualified alternatives.
- Every plan carries authority_conferred=0 and dispatch_performed=False.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any, Optional, Sequence

from v2_coder_preview.manifest import (
    CoderManifestRegistry,
    GLOBAL_FORBIDDEN_FLAGS,
    OPS_PREVIEW_CONTRACT_VERSION,
    PERMISSION_PROFILES,
    ProviderCapabilityManifest,
    SUPPORTED_CODERS,
    WorkerCoderState,
    WorkerSnapshot,
    canonicalize_worker_uid,
)
from v2_coder_preview.redaction import Redactor

# Valid opaque session/worktree/request identifier pattern (prevents flag injection & path traversal)
_SAFE_OPAQUE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SAFE_TAISCE_REF_RE = re.compile(r"^taisce://ref/[a-z0-9][a-z0-9._/-]{2,95}$")
_POSITIVE_INT_RE = re.compile(r"^[1-9][0-9]{0,6}$")
_SHELL_META_CHARS = frozenset(";|&$`><\n\r\t\x00\\\"'")
_FORBIDDEN_LATEST_ALIASES: frozenset[str] = frozenset({
    "latest",
    "last",
    "current",
    "head",
    "@latest",
    "prev",
    "previous",
})

# Reserved flags that control permissions, approvals, session binding, worktree, model, or stream format.
# These MUST NEVER be accepted via extra_flags (neither exact, =value, nor split-token forms).
_RESERVED_OVERRIDE_FLAGS: frozenset[str] = frozenset({
    "--permission-mode",
    "--sandbox",
    "-s",
    "--approval-mode",
    "--ask-for-approval",
    "-a",
    "--resume",
    "--conversation",
    "--session",
    "--session-id",
    "--thread",
    "--thread-id",
    "--cwd",
    "--cd",
    "-c",
    "--workdir",
    "--working-dir",
    "--add-dir",
    "--output-format",
    "--model",
    "-m",
    "--profile",
    "--config",
    "--allowed-tools",
    "--allowedtools",
    "--disallowed-tools",
    "--disallowedtools",
    "--region",
    "--with-api-key",
    "--prompt-mode",
    "--full-auto",
    "--auto-approve",
    "--print",
    "-p",
    "--last",
    "--continue",
    "--latest",
    "-y",
    "--yes",
    "--yolo",
})

_PLANNER_REDACTOR = Redactor()

EXCLUSION_CATEGORIES: frozenset[str] = frozenset({
    "auth",
    "quota",
    "version",
    "capability",
    "resource",
    "freshness",
    "policy",
})


class UnsafePlanError(ValueError):
    """Raised when a caller attempts to inject bypass flags, shell syntax, or unsafe arguments."""


@dataclass(frozen=True)
class ExclusionReason:
    """Structured reason explaining why a worker/coder pair was excluded or held."""

    category: str  # auth | quota | version | capability | resource | freshness | policy
    code: str
    worker_uid: Optional[str]
    coder: Optional[str]
    message: str
    recommended_action: Optional[str] = None

    def __post_init__(self) -> None:
        if self.category not in EXCLUSION_CATEGORIES:
            raise ValueError(f"Invalid exclusion category: {self.category!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "code": self.code,
            "worker_uid": self.worker_uid,
            "coder": self.coder,
            "message": self.message,
            "recommended_action": self.recommended_action,
        }


@dataclass(frozen=True)
class PlanRequest:
    """Vendor-neutral request to plan a coder invocation or evaluate placement."""

    request_uid: str
    instruction: str
    coder: str = "auto"  # auto | agy | codex | claude | mcode
    worker: str = "auto"  # auto | worker_uid
    operation: str = "start"  # start | resume | handoff
    permission_profile: str = "standard_coding"  # read_only_review | standard_coding
    worktree_ref: str = "wt-sandbox-001"
    session_uid: Optional[str] = None
    native_session_ref: Optional[str] = None
    session_generation: int = 1
    model: Optional[str] = None
    account_ref: Optional[str] = None
    requested_billing_mode: str = "provider_account"  # provider_account | vault_reference
    min_cpu_cores: int = 2
    min_ram_gb: float = 4.0
    extra_flags: tuple[str, ...] = ()
    allow_real_executable: bool = False  # Must remain False; True is rejected by policy
    require_installed_version_qualification: bool = False
    mcode_explicit_resume_qualified_version: Optional[str] = None


@dataclass(frozen=True)
class CommandPlan:
    """Safe, shell-free planned command with strictly separated argv and prompt data."""

    plan_uid: str
    request_uid: str
    coder: str
    worker_uid: str
    operation: str
    permission_profile: str
    executable_logical: str
    argv: tuple[str, ...]  # Strictly flags/options/validated IDs — NEVER raw prompt!
    prompt_delivery: str  # Always "stdin"
    prompt_sha256: str
    prompt_length: int
    model: Optional[str]
    session_uid: Optional[str]
    native_session_ref: Optional[str]
    session_generation: int
    worktree_ref: str
    account_ref: Optional[str]
    billing_mode: str
    shell_interpolation_allowed: bool
    real_execution_permitted: bool
    plan_digest: str

    def to_public_dict(self) -> dict[str, Any]:
        """Public/audit-safe representation (never exposes raw prompt text or secrets)."""
        return {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "plan_uid": self.plan_uid,
            "request_uid": self.request_uid,
            "coder": self.coder,
            "worker_uid": self.worker_uid,
            "operation": self.operation,
            "permission_profile": self.permission_profile,
            "executable_logical": self.executable_logical,
            "argv": list(self.argv),
            "prompt_delivery": self.prompt_delivery,
            "prompt_sha256": self.prompt_sha256,
            "prompt_length": self.prompt_length,
            "provenance": {
                "coder": self.coder,
                "model": self.model or "provider_default_unknown",
                "session_uid": self.session_uid,
                "native_session_ref": self.native_session_ref,
                "session_generation": self.session_generation,
                "worker_uid": self.worker_uid,
                "worktree_ref": self.worktree_ref,
                "account_ref": self.account_ref,
                "billing_mode": self.billing_mode,
            },
            "shell_interpolation_allowed": self.shell_interpolation_allowed,
            "real_execution_permitted": self.real_execution_permitted,
            "plan_digest": self.plan_digest,
        }


@dataclass(frozen=True)
class PlanDecision:
    """Outcome of coder/worker selection and command planning."""

    request_uid: str
    status: str  # "held" | "denied" (never directly dispatches!)
    selection_mode: str  # "explicit" | "auto_recommended"
    eligible: bool
    selected_coder: Optional[str]
    selected_worker_uid: Optional[str]
    command_plan: Optional[CommandPlan]
    exclusions: tuple[ExclusionReason, ...]
    hold_reasons: tuple[ExclusionReason, ...]
    recommended_alternatives: tuple[str, ...]
    authority_conferred: int = 0
    dispatch_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
            "request_uid": self.request_uid,
            "status": self.status,
            "selection_mode": self.selection_mode,
            "eligible": self.eligible,
            "selected_coder": self.selected_coder,
            "selected_worker_uid": self.selected_worker_uid,
            "command_plan": self.command_plan.to_public_dict() if self.command_plan else None,
            "exclusions": [e.to_dict() for e in self.exclusions],
            "hold_reasons": [h.to_dict() for h in self.hold_reasons],
            "recommended_alternatives": list(self.recommended_alternatives),
            "authority_conferred": self.authority_conferred,
            "dispatch_performed": self.dispatch_performed,
        }


def _validate_opaque_id(
    value: Any,
    field_name: str,
    *,
    allow_taisce_ref: bool = False,
    reject_latest: bool = False,
    reject_secrets: bool = False,
) -> None:
    if not isinstance(value, str) or not value:
        raise UnsafePlanError(f"Invalid {field_name}: must be a non-empty string")
    if value.startswith("-"):
        raise UnsafePlanError(f"Flag-like value rejected for {field_name}")
    if any(ch in _SHELL_META_CHARS for ch in value) or any(ch.isspace() for ch in value):
        raise UnsafePlanError(f"Unsafe character or whitespace rejected in {field_name}")
    if ".." in value:
        raise UnsafePlanError(f"Path traversal sequence ('..') rejected in {field_name}")
    if reject_secrets and _PLANNER_REDACTOR.contains_secret(value):
        raise UnsafePlanError(f"Secret-bearing value rejected for {field_name}")

    if allow_taisce_ref and value.startswith("taisce://ref/"):
        if not _SAFE_TAISCE_REF_RE.match(value):
            raise UnsafePlanError(f"Invalid Taisce reference format for {field_name}")
        return

    if "/" in value or "\\" in value:
        raise UnsafePlanError(f"Path separator rejected in opaque identifier {field_name}")
    if not _SAFE_OPAQUE_ID_RE.match(value):
        raise UnsafePlanError(f"Invalid {field_name}: must match strict opaque identifier pattern")
    if reject_latest and value.lower() in _FORBIDDEN_LATEST_ALIASES:
        raise UnsafePlanError(f"Blind latest-session alias {value!r} rejected for {field_name}")


def _validate_positive_generation(value: Any, field_name: str = "session_generation") -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise UnsafePlanError(f"Invalid {field_name}: must be a positive integer (boolean rejected)")


def _validate_extra_flags(
    extra_flags: Sequence[str],
    manifest: ProviderCapabilityManifest,
) -> Optional[ExclusionReason]:
    """Fail-closed typed exact allowlist validation for optional provider extra_flags (CODER-REV-01)."""
    forbidden_low = {tok.lower() for tok in (set(GLOBAL_FORBIDDEN_FLAGS) | set(manifest.forbidden_flags))}
    seen_flags: set[str] = set()
    idx = 0
    total = len(extra_flags)

    while idx < total:
        raw_tok = extra_flags[idx]
        if not isinstance(raw_tok, str):
            return ExclusionReason(
                category="policy",
                code="NON_STRING_FLAG_REJECTED",
                worker_uid=None,
                coder=manifest.coder,
                message="Non-string flag token rejected.",
            )
        f = raw_tok.strip()
        if not f or f != raw_tok:
            return ExclusionReason(
                category="policy",
                code="EMPTY_OR_PADDED_FLAG_REJECTED",
                worker_uid=None,
                coder=manifest.coder,
                message="Empty or whitespace-padded command flag rejected.",
            )
        if any(ch in _SHELL_META_CHARS for ch in f) or any(ch.isspace() for ch in f):
            return ExclusionReason(
                category="policy",
                code="SHELL_METACHARACTER_REJECTED",
                worker_uid=None,
                coder=manifest.coder,
                message="Shell metacharacters or whitespace are forbidden in planned argv.",
            )

        flag_name, has_eq, eq_val = f.partition("=")
        low = f.lower()
        low_name = flag_name.lower()

        if low in forbidden_low or low_name in forbidden_low:
            return ExclusionReason(
                category="policy",
                code="FORBIDDEN_BYPASS_OR_UNSAFE_FLAG",
                worker_uid=None,
                coder=manifest.coder,
                message=f"Flag {f!r} is forbidden (bypass/approval-lowering/blind-resume prohibited).",
            )
        if any(
            bad in low
            for bad in (
                "bypass",
                "danger",
                "yolo",
                "skip-permission",
                "no-approval",
                "dontask",
                "full-auto",
                "trust-all",
                "allow-all",
            )
        ):
            return ExclusionReason(
                category="policy",
                code="APPROVAL_LOWERING_FORBIDDEN",
                worker_uid=None,
                coder=manifest.coder,
                message=f"Flag {f!r} lowers approval/sandbox posture and is forbidden.",
            )
        if low_name in _RESERVED_OVERRIDE_FLAGS or flag_name in ("-C",):
            return ExclusionReason(
                category="policy",
                code="RESERVED_OVERRIDE_FLAG_FORBIDDEN",
                worker_uid=None,
                coder=manifest.coder,
                message=(
                    f"Direct override/session/worktree flag {flag_name!r} is forbidden in extra_flags; "
                    "use typed PlanRequest fields."
                ),
            )

        # Strict typed per-provider allowlist (fail closed on ANY unknown flag or positional arg!)
        spec = manifest.get_allowed_extra_flag(flag_name)
        if spec is None:
            return ExclusionReason(
                category="policy",
                code="UNALLOWLISTED_EXTRA_FLAG",
                worker_uid=None,
                coder=manifest.coder,
                message=f"Flag {f!r} is not in the typed exact allowlist for {manifest.coder!r}.",
            )
        if flag_name in seen_flags:
            return ExclusionReason(
                category="policy",
                code="DUPLICATE_EXTRA_FLAG",
                worker_uid=None,
                coder=manifest.coder,
                message=f"Duplicate allowlisted flag {flag_name!r} rejected.",
            )
        seen_flags.add(flag_name)

        if has_eq and not spec.allow_equals_form:
            return ExclusionReason(
                category="policy",
                code="EQUALS_FORM_NOT_ALLOWED",
                worker_uid=None,
                coder=manifest.coder,
                message=f"Equals form {f!r} is not permitted for allowlisted flag {flag_name!r}.",
            )

        if spec.arity == 0:
            if has_eq:
                return ExclusionReason(
                    category="policy",
                    code="UNEXPECTED_FLAG_VALUE",
                    worker_uid=None,
                    coder=manifest.coder,
                    message=f"Flag {flag_name!r} does not take a value.",
                )
            idx += 1
            continue

        if spec.arity == 1:
            if has_eq:
                val = eq_val
                step = 1
            else:
                if idx + 1 >= total:
                    return ExclusionReason(
                        category="policy",
                        code="MISSING_FLAG_ARGUMENT",
                        worker_uid=None,
                        coder=manifest.coder,
                        message=f"Allowlisted flag {flag_name!r} requires a typed value argument.",
                    )
                raw_val = extra_flags[idx + 1]
                if not isinstance(raw_val, str) or not raw_val or raw_val != raw_val.strip():
                    return ExclusionReason(
                        category="policy",
                        code="INVALID_FLAG_ARGUMENT",
                        worker_uid=None,
                        coder=manifest.coder,
                        message=f"Invalid argument for allowlisted flag {flag_name!r}.",
                    )
                val = raw_val
                step = 2

            if (
                not val
                or val.startswith("-")
                or ".." in val
                or any(ch in _SHELL_META_CHARS for ch in val)
                or any(ch.isspace() for ch in val)
            ):
                return ExclusionReason(
                    category="policy",
                    code="INVALID_FLAG_ARGUMENT",
                    worker_uid=None,
                    coder=manifest.coder,
                    message=f"Unsafe argument {val!r} rejected for allowlisted flag {flag_name!r}.",
                )

            if spec.value_kind == "enum":
                if val not in spec.allowed_values:
                    return ExclusionReason(
                        category="policy",
                        code="INVALID_FLAG_ENUM_VALUE",
                        worker_uid=None,
                        coder=manifest.coder,
                        message=(
                            f"Value {val!r} not in allowlist {spec.allowed_values} "
                            f"for flag {flag_name!r}."
                        ),
                    )
            elif spec.value_kind == "positive_int":
                if not _POSITIVE_INT_RE.match(val):
                    return ExclusionReason(
                        category="policy",
                        code="INVALID_FLAG_INT_VALUE",
                        worker_uid=None,
                        coder=manifest.coder,
                        message=f"Flag {flag_name!r} requires a positive integer value.",
                    )
                num = int(val)
                if (spec.min_int is not None and num < spec.min_int) or (
                    spec.max_int is not None and num > spec.max_int
                ):
                    return ExclusionReason(
                        category="policy",
                        code="FLAG_INT_OUT_OF_RANGE",
                        worker_uid=None,
                        coder=manifest.coder,
                        message=(
                            f"Flag {flag_name!r} value {num} outside permitted range "
                            f"[{spec.min_int}, {spec.max_int}]."
                        ),
                    )
            else:
                return ExclusionReason(
                    category="policy",
                    code="UNSUPPORTED_FLAG_VALUE_KIND",
                    worker_uid=None,
                    coder=manifest.coder,
                    message=f"Unsupported value kind for flag {flag_name!r}.",
                )

            idx += step
            continue

        return ExclusionReason(
            category="policy",
            code="UNSUPPORTED_FLAG_ARITY",
            worker_uid=None,
            coder=manifest.coder,
            message=f"Unsupported arity for flag {flag_name!r}.",
        )

    return None


class CoderAdapterPlanner:
    """Evaluates worker/coder eligibility and constructs safe, shell-free CommandPlans."""

    # Deterministic tie-break preference for Auto mode among strictly eligible candidates
    AUTO_CODER_ORDER: tuple[str, ...] = ("agy", "codex", "claude", "mcode")

    def __init__(self, registry: Optional[CoderManifestRegistry] = None) -> None:
        self._registry = registry if registry is not None else CoderManifestRegistry()

    @property
    def registry(self) -> CoderManifestRegistry:
        return self._registry

    def evaluate_candidate(
        self,
        req: PlanRequest,
        worker: WorkerSnapshot,
        coder: str,
    ) -> list[ExclusionReason]:
        """Return all exclusion reasons for (worker, coder). Empty list => eligible."""
        reasons: list[ExclusionReason] = []
        manifest = self._registry.get(coder)
        if manifest is None:
            reasons.append(
                ExclusionReason(
                    category="capability",
                    code="UNSUPPORTED_CODER",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Coder {coder!r} is not in the supported adapter registry.",
                )
            )
            return reasons

        # 1. Policy exclusion (e.g. Rose excluded by owner workload policy)
        if worker.policy_excluded:
            reasons.append(
                ExclusionReason(
                    category="policy",
                    code="WORKER_POLICY_EXCLUDED",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=worker.policy_exclusion_reason
                    or f"Worker {worker.name} is excluded by current workload policy.",
                )
            )

        # 2. Freshness / liveness (e.g. Lava stale heartbeat or offline)
        if not worker.online:
            reasons.append(
                ExclusionReason(
                    category="freshness",
                    code="WORKER_OFFLINE",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Worker {worker.name} is offline.",
                )
            )
        if worker.freshness != "fresh" or worker.heartbeat_age_seconds is None:
            reasons.append(
                ExclusionReason(
                    category="freshness",
                    code="WORKER_TELEMETRY_STALE_OR_UNKNOWN",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Worker {worker.name} freshness is {worker.freshness!r}; stale or unknown telemetry cannot qualify placement.",
                )
            )

        # 3. Resources (unknown != zero; missing required observation excludes candidate)
        if worker.cpu_available_cores is None or worker.ram_available_gb is None:
            reasons.append(
                ExclusionReason(
                    category="resource",
                    code="WORKER_RESOURCES_UNKNOWN",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Worker {worker.name} resource headroom is unknown (distinct from zero).",
                )
            )
        else:
            if worker.cpu_available_cores < req.min_cpu_cores:
                reasons.append(
                    ExclusionReason(
                        category="resource",
                        code="INSUFFICIENT_CPU",
                        worker_uid=worker.worker_uid,
                        coder=coder,
                        message=(
                            f"Worker {worker.name} has {worker.cpu_available_cores} CPU cores available, "
                            f"requires >= {req.min_cpu_cores}."
                        ),
                    )
                )
            if worker.ram_available_gb < req.min_ram_gb:
                reasons.append(
                    ExclusionReason(
                        category="resource",
                        code="INSUFFICIENT_RAM",
                        worker_uid=worker.worker_uid,
                        coder=coder,
                        message=(
                            f"Worker {worker.name} has {worker.ram_available_gb} GB RAM available, "
                            f"requires >= {req.min_ram_gb} GB."
                        ),
                    )
                )

        # 4. Worker-local coder state
        wc: Optional[WorkerCoderState] = worker.get_coder_state(coder)
        if wc is None:
            reasons.append(
                ExclusionReason(
                    category="capability",
                    code="CODER_NOT_REPORTED_ON_WORKER",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Worker {worker.name} has no capability report for {coder}.",
                )
            )
            return reasons

        # 5. Version qualification
        if req.require_installed_version_qualification:
            if not wc.installed_version or wc.installed_version == "unknown" or not wc.version_qualified_for_headless:
                reasons.append(
                    ExclusionReason(
                        category="version",
                        code="INSTALLED_VERSION_UNQUALIFIED",
                        worker_uid=worker.worker_uid,
                        coder=coder,
                        message=f"Installed {coder} version on {worker.name} is unknown/unqualified for headless execution.",
                    )
                )

        # 6. Operation & resume capability checks (no assumed provider parity!)
        if req.operation == "resume":
            if not req.native_session_ref:
                reasons.append(
                    ExclusionReason(
                        category="capability",
                        code="MISSING_NATIVE_SESSION_ID",
                        worker_uid=worker.worker_uid,
                        coder=coder,
                        message="Native resume requires an exact native_session_ref; blind latest-session resume is forbidden.",
                        recommended_action="Use explicit handoff to create a new native session carrying evidence lineage.",
                    )
                )
            if coder == "mcode":
                explicit_ok = (
                    req.mcode_explicit_resume_qualified_version is not None
                    and wc.installed_version == req.mcode_explicit_resume_qualified_version
                    and wc.version_qualified_for_resume
                )
                if not explicit_ok:
                    reasons.append(
                        ExclusionReason(
                            category="capability",
                            code="MCODE_HEADLESS_RESUME_UNQUALIFIED",
                            worker_uid=worker.worker_uid,
                            coder=coder,
                            message=(
                                "MCode headless exact-ID resume is unqualified for installed version "
                                f"({wc.installed_version or 'unknown'}); no assumed provider parity."
                            ),
                            recommended_action=(
                                "Create an explicit handoff to a new native session carrying preserved evidence, "
                                "or select an explicitly qualified interactive adapter / alternate coder."
                            ),
                        )
                    )
            elif not manifest.headless_resume_qualified_offline:
                reasons.append(
                    ExclusionReason(
                        category="capability",
                        code="HEADLESS_RESUME_UNSUPPORTED",
                        worker_uid=worker.worker_uid,
                        coder=coder,
                        message=f"{coder} headless resume is not qualified.",
                        recommended_action="Use explicit handoff to start a new native session.",
                    )
                )

        # 7. Permission profile support
        if manifest.get_permission_profile(req.permission_profile) is None:
            reasons.append(
                ExclusionReason(
                    category="capability",
                    code="PERMISSION_PROFILE_UNSUPPORTED",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Permission profile {req.permission_profile!r} is not supported by {coder}.",
                )
            )

        # 8. Auth & billing-mode isolation (NO auto billing or credential fallback!)
        if wc.auth_state != "verified_demo":
            reasons.append(
                ExclusionReason(
                    category="auth",
                    code=f"AUTH_{wc.auth_state.upper()}",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=f"Worker {worker.name} auth state for {coder} is {wc.auth_state!r}; verified worker-local auth required.",
                    recommended_action=f"Complete worker-local authentication for {coder} on {worker.name}.",
                )
            )
        if req.account_ref is not None and wc.account_ref != req.account_ref:
            reasons.append(
                ExclusionReason(
                    category="auth",
                    code="ACCOUNT_REF_MISMATCH",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=(
                        f"Requested account_ref {req.account_ref!r} does not match worker account_ref "
                        f"{wc.account_ref!r}; silent credential fallback is prohibited."
                    ),
                )
            )
        if wc.billing_mode != req.requested_billing_mode:
            reasons.append(
                ExclusionReason(
                    category="policy",
                    code="BILLING_MODE_MISMATCH_NO_AUTO_FALLBACK",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=(
                        f"Worker {worker.name} {coder} is configured for {wc.billing_mode!r}, "
                        f"requested {req.requested_billing_mode!r}; automatic billing/credential fallback is forbidden."
                    ),
                )
            )
        if req.requested_billing_mode == "vault_reference" and not manifest.auth.supports_taisce_api_key_ref:
            reasons.append(
                ExclusionReason(
                    category="capability",
                    code="VAULT_REFERENCE_UNSUPPORTED_FOR_CODER",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=(
                        f"Coder {coder!r} does not declare vault_reference support in ops-preview/0.1; "
                        "use provider_account or select a coder declaring vault_reference."
                    ),
                )
            )

        # 9. Quota check (never inferred from CPU load; exhausted blocks without paid fallback)
        if wc.quota_state == "exhausted":
            reasons.append(
                ExclusionReason(
                    category="quota",
                    code="PROVIDER_QUOTA_EXHAUSTED",
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=(
                        f"Provider quota exhausted for {coder} on {worker.name}; "
                        "no automatic paid API fallback or credential substitution permitted."
                    ),
                    recommended_action="Wait for quota reset, or submit an explicit new proposal with an approved budget/coder.",
                )
            )

        # 10. Extra flags safety validation
        flag_err = _validate_extra_flags(req.extra_flags, manifest)
        if flag_err is not None:
            reasons.append(
                ExclusionReason(
                    category=flag_err.category,
                    code=flag_err.code,
                    worker_uid=worker.worker_uid,
                    coder=coder,
                    message=flag_err.message,
                )
            )

        return reasons

    def build_command_plan(
        self,
        req: PlanRequest,
        worker_uid: str,
        coder: str,
        wc: WorkerCoderState,
    ) -> CommandPlan:
        """Build an immutable, shell-free CommandPlan with argv separated from prompt."""
        manifest = self._registry.require(coder)

        if req.allow_real_executable:
            raise UnsafePlanError("Real vendor executable invocation is prohibited in v2_coder_preview")
        if req.permission_profile not in PERMISSION_PROFILES:
            raise UnsafePlanError(f"Unsupported permission profile: {req.permission_profile!r}")
        if not req.instruction or not req.instruction.strip():
            raise UnsafePlanError("Instruction must be non-empty")

        _validate_opaque_id(req.request_uid, "request_uid")
        _validate_opaque_id(worker_uid, "worker_uid")
        _validate_opaque_id(req.worktree_ref, "worktree_ref")
        _validate_positive_generation(req.session_generation, "session_generation")
        if req.session_uid is not None:
            _validate_opaque_id(req.session_uid, "session_uid")
        if req.model is not None:
            _validate_opaque_id(req.model, "model")
        if req.native_session_ref is not None:
            _validate_opaque_id(req.native_session_ref, "native_session_ref", reject_latest=True)
        if req.account_ref is not None:
            _validate_opaque_id(req.account_ref, "account_ref", allow_taisce_ref=True, reject_secrets=True)
        if wc.account_ref is not None:
            _validate_opaque_id(wc.account_ref, "worker.account_ref", allow_taisce_ref=True, reject_secrets=True)

        flag_err = _validate_extra_flags(req.extra_flags, manifest)
        if flag_err is not None:
            raise UnsafePlanError(flag_err.message)

        profile_spec = manifest.get_permission_profile(req.permission_profile)
        if profile_spec is None:
            raise UnsafePlanError(f"Profile {req.permission_profile!r} unsupported by {coder!r}")

        if req.operation == "resume":
            if not req.native_session_ref:
                raise UnsafePlanError("Resume requires exact native_session_ref")
            if coder == "mcode":
                # Only allowed if caller explicitly passed matching qualified version
                if (
                    req.mcode_explicit_resume_qualified_version is None
                    or wc.installed_version != req.mcode_explicit_resume_qualified_version
                    or not wc.version_qualified_for_resume
                ):
                    raise UnsafePlanError("MCode headless resume is unqualified and held")
                base_argv: list[str] = [
                    "mcode",
                    "exec",
                    "--session",
                    req.native_session_ref,
                    "--output-format",
                    "stream-json",
                ]
            else:
                if manifest.headless_resume_template is None:
                    raise UnsafePlanError(f"{coder} does not expose a qualified headless resume template")
                base_argv = [
                    req.native_session_ref if tok == "<native_session_ref>" else tok
                    for tok in manifest.headless_resume_template
                ]
        else:
            # start or handoff (handoff ALWAYS creates a fresh native session)
            base_argv = list(manifest.headless_start_template)

        # Append neutral permission profile flags (never lowered or bypassed)
        base_argv.extend(profile_spec.argv_flags)

        # Optional explicit model flag (never raw shell)
        if req.model:
            base_argv.extend(["--model", req.model])

        # Worktree argument for MCode (documented --cwd); others run with cwd set by executor
        if coder == "mcode":
            base_argv.extend(["--cwd", req.worktree_ref])

        # Append validated safe extra flags
        base_argv.extend(req.extra_flags)

        # Final defensive sweep on built argv
        for tok in base_argv:
            if tok in GLOBAL_FORBIDDEN_FLAGS or tok in manifest.forbidden_flags:
                raise UnsafePlanError(f"Forbidden token {tok!r} detected in planned argv")
            if any(ch in _SHELL_META_CHARS for ch in tok):
                raise UnsafePlanError(f"Shell metacharacter detected in planned argv token {tok!r}")

        prompt_bytes = req.instruction.encode("utf-8")
        prompt_sha256 = hashlib.sha256(prompt_bytes).hexdigest()

        digest_material = {
            "request_uid": req.request_uid,
            "coder": coder,
            "worker_uid": worker_uid,
            "operation": req.operation,
            "permission_profile": req.permission_profile,
            "argv": base_argv,
            "prompt_sha256": prompt_sha256,
            "session_uid": req.session_uid,
            "native_session_ref": req.native_session_ref if req.operation == "resume" else None,
            "session_generation": req.session_generation,
            "worktree_ref": req.worktree_ref,
            "billing_mode": wc.billing_mode,
        }
        plan_digest = hashlib.sha256(
            json.dumps(digest_material, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

        return CommandPlan(
            plan_uid=f"plan-{plan_digest[:16]}",
            request_uid=req.request_uid,
            coder=coder,
            worker_uid=worker_uid,
            operation=req.operation,
            permission_profile=req.permission_profile,
            executable_logical=manifest.executable_name,
            argv=tuple(base_argv),
            prompt_delivery="stdin",
            prompt_sha256=prompt_sha256,
            prompt_length=len(prompt_bytes),
            model=req.model,
            session_uid=req.session_uid,
            native_session_ref=req.native_session_ref if req.operation == "resume" else None,
            session_generation=req.session_generation,
            worktree_ref=req.worktree_ref,
            account_ref=wc.account_ref,
            billing_mode=wc.billing_mode,
            shell_interpolation_allowed=False,
            real_execution_permitted=False,
            plan_digest=plan_digest,
        )

    def plan(
        self,
        req: PlanRequest,
        workers: Sequence[WorkerSnapshot],
    ) -> PlanDecision:
        """Select coder/worker (explicit or auto) and construct a held CommandPlan."""
        is_auto = req.coder == "auto" or req.worker == "auto"
        selection_mode = "auto_recommended" if is_auto else "explicit"

        # Top-level policy checks
        if req.allow_real_executable:
            reason = ExclusionReason(
                category="policy",
                code="REAL_EXECUTION_FORBIDDEN",
                worker_uid=None if req.worker == "auto" else req.worker,
                coder=None if req.coder == "auto" else req.coder,
                message="Real vendor binary execution is intentionally not exposed in offline preview.",
            )
            return PlanDecision(
                request_uid=req.request_uid,
                status="denied",
                selection_mode=selection_mode,
                eligible=False,
                selected_coder=None,
                selected_worker_uid=None,
                command_plan=None,
                exclusions=(reason,),
                hold_reasons=(reason,),
                recommended_alternatives=(),
            )

        if req.permission_profile not in PERMISSION_PROFILES:
            reason = ExclusionReason(
                category="policy",
                code="INVALID_PERMISSION_PROFILE",
                worker_uid=None if req.worker == "auto" else req.worker,
                coder=None if req.coder == "auto" else req.coder,
                message=f"Permission profile {req.permission_profile!r} is invalid; allowed: {PERMISSION_PROFILES}.",
            )
            return PlanDecision(
                request_uid=req.request_uid,
                status="denied",
                selection_mode=selection_mode,
                eligible=False,
                selected_coder=None,
                selected_worker_uid=None,
                command_plan=None,
                exclusions=(reason,),
                hold_reasons=(reason,),
                recommended_alternatives=(),
            )

        if req.coder != "auto" and req.coder not in SUPPORTED_CODERS:
            reason = ExclusionReason(
                category="capability",
                code="UNSUPPORTED_CODER",
                worker_uid=None if req.worker == "auto" else req.worker,
                coder=req.coder,
                message=f"Unsupported coder {req.coder!r}; supported: {SUPPORTED_CODERS}.",
            )
            return PlanDecision(
                request_uid=req.request_uid,
                status="held",
                selection_mode=selection_mode,
                eligible=False,
                selected_coder=None,
                selected_worker_uid=None,
                command_plan=None,
                exclusions=(reason,),
                hold_reasons=(reason,),
                recommended_alternatives=("Select one of: agy, codex, claude, mcode.",),
            )

        # Validate opaque identifier inputs and generation fail-closed before candidate matching
        try:
            _validate_opaque_id(req.request_uid, "request_uid")
            _validate_opaque_id(req.worktree_ref, "worktree_ref")
            _validate_positive_generation(req.session_generation, "session_generation")
            if req.session_uid is not None:
                _validate_opaque_id(req.session_uid, "session_uid")
            if req.model is not None:
                _validate_opaque_id(req.model, "model")
            if req.native_session_ref is not None:
                _validate_opaque_id(req.native_session_ref, "native_session_ref", reject_latest=True)
            if req.account_ref is not None:
                _validate_opaque_id(req.account_ref, "account_ref", allow_taisce_ref=True, reject_secrets=True)
        except UnsafePlanError as exc:
            reason = ExclusionReason(
                category="policy",
                code="UNSAFE_IDENTIFIER_REJECTED",
                worker_uid=None if req.worker == "auto" else req.worker,
                coder=None if req.coder == "auto" else req.coder,
                message=str(exc),
            )
            return PlanDecision(
                request_uid=req.request_uid,
                status="denied",
                selection_mode=selection_mode,
                eligible=False,
                selected_coder=None,
                selected_worker_uid=None,
                command_plan=None,
                exclusions=(reason,),
                hold_reasons=(reason,),
                recommended_alternatives=(),
            )

        # Resolve target workers (STRICT: explicit worker never falls back to another host!)
        if req.worker == "auto":
            candidate_workers = sorted(workers, key=lambda w: w.worker_uid)
        else:
            canonical_req_worker = canonicalize_worker_uid(req.worker)
            candidate_workers = [
                w
                for w in workers
                if w.worker_uid == req.worker
                or w.worker_uid == canonical_req_worker
                or req.worker in w.aliases
            ]
            if not candidate_workers:
                reason = ExclusionReason(
                    category="freshness",
                    code="UNKNOWN_WORKER",
                    worker_uid=req.worker,
                    coder=None if req.coder == "auto" else req.coder,
                    message=f"Requested worker {req.worker!r} not found; no fallback to another host permitted.",
                )
                return PlanDecision(
                    request_uid=req.request_uid,
                    status="held",
                    selection_mode=selection_mode,
                    eligible=False,
                    selected_coder=None,
                    selected_worker_uid=None,
                    command_plan=None,
                    exclusions=(reason,),
                    hold_reasons=(reason,),
                    recommended_alternatives=(),
                )

        # Resolve target coders (STRICT: explicit coder never falls back to another coder!)
        candidate_coders = (
            self.AUTO_CODER_ORDER if req.coder == "auto" else (req.coder,)
        )

        all_exclusions: list[ExclusionReason] = []
        eligible_pairs: list[tuple[WorkerSnapshot, str, WorkerCoderState]] = []

        for worker in candidate_workers:
            for coder in candidate_coders:
                reasons = self.evaluate_candidate(req, worker, coder)
                if reasons:
                    all_exclusions.extend(reasons)
                else:
                    wc = worker.get_coder_state(coder)
                    assert wc is not None
                    eligible_pairs.append((worker, coder, wc))

        if not eligible_pairs:
            alts: list[str] = []
            for ex in all_exclusions:
                if ex.recommended_action and ex.recommended_action not in alts:
                    alts.append(ex.recommended_action)
            return PlanDecision(
                request_uid=req.request_uid,
                status="held",
                selection_mode=selection_mode,
                eligible=False,
                selected_coder=None,
                selected_worker_uid=None,
                command_plan=None,
                exclusions=tuple(all_exclusions),
                hold_reasons=tuple(all_exclusions),
                recommended_alternatives=tuple(alts),
            )

        # Deterministic ranking among strictly eligible candidates:
        # 1. Preferred coder order
        # 2. Highest available RAM, then CPU
        # 3. Stable worker_uid
        coder_rank = {c: idx for idx, c in enumerate(self.AUTO_CODER_ORDER)}
        eligible_pairs.sort(
            key=lambda item: (
                coder_rank.get(item[1], 99),
                -(item[0].ram_available_gb or 0.0),
                -(item[0].cpu_available_cores or 0),
                item[0].worker_uid,
            )
        )
        chosen_worker, chosen_coder, chosen_wc = eligible_pairs[0]

        try:
            cmd_plan = self.build_command_plan(req, chosen_worker.worker_uid, chosen_coder, chosen_wc)
        except UnsafePlanError as exc:
            err = ExclusionReason(
                category="policy",
                code="UNSAFE_COMMAND_PLAN_REJECTED",
                worker_uid=chosen_worker.worker_uid,
                coder=chosen_coder,
                message=str(exc),
            )
            return PlanDecision(
                request_uid=req.request_uid,
                status="denied",
                selection_mode=selection_mode,
                eligible=False,
                selected_coder=None,
                selected_worker_uid=None,
                command_plan=None,
                exclusions=tuple(all_exclusions) + (err,),
                hold_reasons=(err,),
                recommended_alternatives=(),
            )

        # Even when eligible, status is ALWAYS "held" (non-authoritative preview;
        # authority_conferred=0, dispatch_performed=False).
        authority_hold = ExclusionReason(
            category="policy",
            code="AUTHORITY_GRANT_REQUIRED",
            worker_uid=chosen_worker.worker_uid,
            coder=chosen_coder,
            message=(
                "Command plan validated and staged; execution remains HELD pending independent "
                "owner authority grant (RIALU-000-R5 / RIALU-008) and Timire claim."
            ),
        )
        return PlanDecision(
            request_uid=req.request_uid,
            status="held",
            selection_mode=selection_mode,
            eligible=True,
            selected_coder=chosen_coder,
            selected_worker_uid=chosen_worker.worker_uid,
            command_plan=cmd_plan,
            exclusions=tuple(all_exclusions),
            hold_reasons=(authority_hold,),
            recommended_alternatives=(),
            authority_conferred=0,
            dispatch_performed=False,
        )
