"""
v2_ops_preview/adapter_seam.py — Fake-executor coder adapter handshake, safe argv
staging, sentinel external-execution guard, and W9 read-model bridge seam.

BOUNDARY CONTRACT:
- Zero subprocess, os.system, PTY, SSH, Git, or network execution.
- All external execution methods raise `OpsPreviewExternalExecutionForbiddenError`.
- Stages argv as a pure list of strings (no shell string concatenation, no
  blanket permission bypass flags).
- Preserves existing W9 (`v2_workspace`) P04a, ideas, research, and export read
  models cleanly via a read-only projection seam without live data.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any, Optional, Sequence

from v2_ops_preview.contracts import (
    CONCRETE_CODERS,
    CONTRACT_VERSION,
    PERMISSION_PROFILES,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewValidationError,
    PreviewScope,
    assert_no_secrets,
    canonical_json,
    make_envelope,
    validate_opaque_ref,
)

FAKE_EXECUTOR_STATES: tuple[str, ...] = (
    "held",
    "auth_required",
    "ready",
    "demo_running",
    "waiting_instruction",
    "paused",
    "failed",
    "cancelled",
    "completed",
    "timeout",
    "unknown",
    "unknown_uncertain",
)

FORBIDDEN_BYPASS_FLAGS: frozenset[str] = frozenset({
    "--dangerously-skip-permissions",
    "--bypass-permissions",
    "bypassPermissions",
    "dontAsk",
    "danger-full-access",
    "--dangerously-bypass-approvals-and-sandbox",
    "--yolo",
    "-y",
    "--yes",
    "--no-sandbox",
    "--no-approval",
    "--allow-all-tools",
    "--skip-approvals",
    "--auto-approve",
    "--auto-approve-all",
    "--full-auto",
    "--trust-all",
    "--last",
    "--continue",
    "-c",
    "--latest",
    "--ask-for-approval=never",
    "--sandbox=danger-full-access",
    "--permission-mode=bypassPermissions",
    "--permission-mode=dontAsk",
})

# Strict per-provider typed permission profile argv flags (retained on BOTH start and resume)
PROVIDER_PERMISSION_FLAGS: dict[str, dict[str, tuple[str, ...]]] = {
    "agy": {
        "read_only_review": ("--approval-mode", "read-only"),
        "standard_coding": ("--approval-mode", "workspace-write"),
    },
    "codex": {
        "read_only_review": ("--sandbox", "read-only"),
        "standard_coding": ("--sandbox", "workspace-write"),
    },
    "claude": {
        "read_only_review": ("--permission-mode", "plan"),
        "standard_coding": ("--permission-mode", "acceptEdits"),
    },
    "mcode": {
        "read_only_review": ("--prompt-mode", "coding", "--sandbox", "read-only"),
        "standard_coding": ("--prompt-mode", "coding"),
    },
}

# Strict per-provider allowlist of permitted extra flags (empty by default: deny all unapproved flags)
PROVIDER_ALLOWED_EXTRA_FLAGS: dict[str, frozenset[str]] = {
    "agy": frozenset(),
    "codex": frozenset(),
    "claude": frozenset(),
    "mcode": frozenset(),
}

# Reserved/override flag prefixes that may NEVER be injected via extra_flags
_FORBIDDEN_EXTRA_FLAG_PREFIXES: tuple[str, ...] = (
    "--permission-mode",
    "--sandbox",
    "--approval-mode",
    "--ask-for-approval",
    "--resume",
    "--conversation",
    "--session",
    "--cwd",
    "--last",
    "--latest",
    "--continue",
    "--full-auto",
    "--yolo",
    "--dangerously",
    "--bypass",
    "--auto-approve",
    "--no-sandbox",
    "--skip-approvals",
    "--allow-all",
    "--trust-all",
    "-c",
    "-y",
)

CODER_MANIFESTS: dict[str, dict[str, Any]] = {
    "agy": {
        "coder": "agy",
        "label": "AGY",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "real_qualification": "NOT_RUN",
        "real_execution_exposed": False,
        "prompt_delivery_mode": "stdin",
        "documented_invocation": {
            "login": ["agy", "login", "--no-browser"],
            "status_check": ["agy", "login", "--status"],
            "start": ["agy", "-p", "--output-format", "stream-json", "--approval-mode", "<PROFILE_MODE>"],
            "resume": [
                "agy",
                "--conversation",
                "<SESSION_ID>",
                "-p",
                "--output-format",
                "stream-json",
                "--approval-mode",
                "<PROFILE_MODE>",
            ],
        },
        "permission_profiles": {
            "read_only_review": list(PROVIDER_PERMISSION_FLAGS["agy"]["read_only_review"]),
            "standard_coding": list(PROVIDER_PERMISSION_FLAGS["agy"]["standard_coding"]),
        },
        "supported_modes": ["headless"],
        "supported_operations": [
            "start_intent",
            "resume",
            "queue_followup",
            "pause_at_checkpoint",
            "cancel",
            "handoff",
        ],
        "capabilities": {
            "start": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "resume": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "queue_followup": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "pause_at_checkpoint": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "cancel": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "handoff": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
        },
        "headless_native_resume_qualified": True,
        "structured_events": list(FAKE_EXECUTOR_STATES),
        "auth_methods": ["provider_account", "vault_reference"],
        "credential_reference_policy": {
            "taisce_ref_supported": True,
            "distinct_billing_mode": True,
            "auto_billing_fallback_allowed": False,
            "hold_until_qualified": True,
            "local_qualification": "unqualified_fixture_only",
        },
        "public_docs_url": "https://antigravity.google/docs/install/",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Documented headless JSON stream & conversation resume with stdin prompt delivery; local binary not invoked in preview.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
    "codex": {
        "coder": "codex",
        "label": "Codex",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "real_qualification": "NOT_RUN",
        "real_execution_exposed": False,
        "prompt_delivery_mode": "stdin",
        "documented_invocation": {
            "login": ["codex", "login", "--device-auth"],
            "status_check": ["codex", "login", "status"],
            "start": ["codex", "exec", "--json", "--sandbox", "<PROFILE_SANDBOX>"],
            "resume": ["codex", "exec", "resume", "<SESSION_ID>", "--json", "--sandbox", "<PROFILE_SANDBOX>"],
        },
        "permission_profiles": {
            "read_only_review": list(PROVIDER_PERMISSION_FLAGS["codex"]["read_only_review"]),
            "standard_coding": list(PROVIDER_PERMISSION_FLAGS["codex"]["standard_coding"]),
        },
        "supported_modes": ["headless"],
        "supported_operations": [
            "start_intent",
            "resume",
            "queue_followup",
            "pause_at_checkpoint",
            "cancel",
            "handoff",
        ],
        "capabilities": {
            "start": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "resume": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "queue_followup": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "pause_at_checkpoint": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "cancel": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "handoff": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
        },
        "headless_native_resume_qualified": True,
        "structured_events": list(FAKE_EXECUTOR_STATES),
        "auth_methods": ["provider_account", "vault_reference"],
        "credential_reference_policy": {
            "taisce_ref_supported": True,
            "distinct_billing_mode": True,
            "auto_billing_fallback_allowed": False,
            "hold_until_qualified": True,
            "local_qualification": "unqualified_fixture_only",
        },
        "public_docs_url": "https://learn.chatgpt.com/docs/auth",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Documented headless exec/resume retaining sandbox profile with stdin prompt delivery; local binary not invoked in preview.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
    "claude": {
        "coder": "claude",
        "label": "Claude Code",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "real_qualification": "NOT_RUN",
        "real_execution_exposed": False,
        "prompt_delivery_mode": "stdin",
        "documented_invocation": {
            "login": ["claude", "auth", "login"],
            "status_check": ["claude", "auth", "status"],
            "start": [
                "claude",
                "-p",
                "--output-format",
                "stream-json",
                "--verbose",
                "--permission-mode",
                "<PROFILE_MODE>",
            ],
            "resume": [
                "claude",
                "-p",
                "--resume",
                "<SESSION_ID>",
                "--output-format",
                "stream-json",
                "--verbose",
                "--permission-mode",
                "<PROFILE_MODE>",
            ],
        },
        "permission_profiles": {
            "read_only_review": list(PROVIDER_PERMISSION_FLAGS["claude"]["read_only_review"]),
            "standard_coding": list(PROVIDER_PERMISSION_FLAGS["claude"]["standard_coding"]),
        },
        "supported_modes": ["headless", "qualified_interactive_fallback"],
        "supported_operations": [
            "start_intent",
            "resume",
            "queue_followup",
            "pause_at_checkpoint",
            "cancel",
            "handoff",
        ],
        "capabilities": {
            "start": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "resume": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "queue_followup": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "pause_at_checkpoint": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "cancel": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "handoff": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
        },
        "headless_native_resume_qualified": True,
        "structured_events": list(FAKE_EXECUTOR_STATES),
        "auth_methods": ["provider_account", "vault_reference"],
        "credential_reference_policy": {
            "taisce_ref_supported": True,
            "distinct_billing_mode": True,
            "auto_billing_fallback_allowed": False,
            "hold_until_qualified": True,
            "local_qualification": "unqualified_fixture_only",
        },
        "public_docs_url": "https://code.claude.com/docs/en/cli-reference",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Documented headless stream-json & resume retaining permission-mode and verbose flags with stdin prompt delivery; not invoked in preview.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
    "mcode": {
        "coder": "mcode",
        "label": "MCode",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "real_qualification": "NOT_RUN",
        "real_execution_exposed": False,
        "prompt_delivery_mode": "stdin",
        "documented_invocation": {
            "login": ["mcode", "login", "--region", "global"],
            "status_check": ["mcode", "status"],
            "start": ["mcode", "exec", "--output-format", "stream-json", "--prompt-mode", "coding"],
            "resume": None,
        },
        "permission_profiles": {
            "read_only_review": list(PROVIDER_PERMISSION_FLAGS["mcode"]["read_only_review"]),
            "standard_coding": list(PROVIDER_PERMISSION_FLAGS["mcode"]["standard_coding"]),
        },
        "supported_modes": ["headless_start_only", "qualified_interactive_fallback"],
        "supported_operations": [
            "start_intent",
            "pause_at_checkpoint",
            "cancel",
            "handoff",
        ],
        "capabilities": {
            "start": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "resume": {"documented_support": "conditional", "fake_verified": False, "real_qualification": "NOT_RUN"},
            "queue_followup": {"documented_support": "unknown", "fake_verified": False, "real_qualification": "NOT_RUN"},
            "pause_at_checkpoint": {"documented_support": "conditional", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "cancel": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
            "handoff": {"documented_support": "supported", "fake_verified": True, "real_qualification": "NOT_RUN"},
        },
        "headless_native_resume_qualified": False,
        "structured_events": [s for s in FAKE_EXECUTOR_STATES if s != "waiting_instruction"],
        "auth_methods": ["provider_account", "vault_reference"],
        "credential_reference_policy": {
            "taisce_ref_supported": True,
            "distinct_billing_mode": True,
            "auto_billing_fallback_allowed": False,
            "hold_until_qualified": True,
            "local_qualification": "unqualified_fixture_only",
        },
        "public_docs_url": "https://code.minimax.io/docs/cli/quick-start",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Headless native resume is NOT qualified; resume requests remain held and require handoff or qualified interactive adapter. Scoped Taisce vault_reference is distinct billing mode, held pending qualification.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
}


def build_coder_manifests() -> dict[str, dict[str, Any]]:
    """Return a deep-enough copy of the normalized coder manifests."""
    import copy
    return copy.deepcopy(CODER_MANIFESTS)


@dataclass(frozen=True)
class StagedCommandPlan:
    """Typed, allowlisted, non-executed command plan separating prompt via stdin."""

    coder: str
    operation: str
    permission_profile: str
    argv: tuple[str, ...]
    prompt_delivery: str
    prompt_sha256: str
    prompt_length: int
    native_session_ref: Optional[str] = None
    worktree_ref: Optional[str] = None
    plan_digest: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": CONTRACT_VERSION,
            "coder": self.coder,
            "operation": self.operation,
            "permission_profile": self.permission_profile,
            "argv": list(self.argv),
            "prompt_delivery": self.prompt_delivery,
            "prompt_sha256": self.prompt_sha256,
            "prompt_length": self.prompt_length,
            "native_session_ref": self.native_session_ref,
            "worktree_ref": self.worktree_ref,
            "implicit_latest_allowed": False,
            "allowlist_enforced": True,
            "shell_concatenation": False,
            "unsafe_bypass_flags_present": False,
            "executed": False,
            "dispatch_performed": False,
            "authority_conferred": 0,
            "plan_digest": self.plan_digest,
        }


def _validate_extra_flags_allowlist(coder: str, extra_flags: Sequence[str]) -> tuple[str, ...]:
    """Fail-closed per-provider allowlist check for optional extra_flags."""
    if not extra_flags:
        return ()
    if isinstance(extra_flags, (str, bytes)):
        raise OpsPreviewValidationError("extra_flags must be a sequence of flag strings, not a raw string.")
    allowed = PROVIDER_ALLOWED_EXTRA_FLAGS.get(coder, frozenset())
    validated: list[str] = []
    for raw_tok in extra_flags:
        if not isinstance(raw_tok, str) or not raw_tok.strip():
            raise OpsPreviewValidationError("extra_flags entries must be non-empty strings.")
        tok = raw_tok.strip()
        base = tok.split("=", 1)[0].lower()
        if tok in FORBIDDEN_BYPASS_FLAGS or base in FORBIDDEN_BYPASS_FLAGS:
            raise OpsPreviewValidationError(f"Forbidden unsafe approval/bypass flag in extra_flags: {tok!r}")
        for pref in _FORBIDDEN_EXTRA_FLAG_PREFIXES:
            if base == pref or base.startswith(pref + "="):
                raise OpsPreviewValidationError(f"Forbidden reserved/override flag in extra_flags: {tok!r}")
        if tok not in allowed:
            raise OpsPreviewValidationError(
                f"Unallowlisted flag {tok!r} rejected for coder {coder!r} (allowlist={sorted(allowed)})."
            )
        validated.append(tok)
    return tuple(validated)


def stage_safe_argv(
    *,
    coder: str,
    operation: str,
    instruction: str,
    permission_profile: str = "standard_coding",
    native_session_ref: Optional[str] = None,
    worktree_ref: Optional[str] = None,
    extra_flags: Sequence[str] = (),
) -> dict[str, Any]:
    """Stage a typed, allowlisted, non-executed argv list with stdin-only prompt delivery.

    SECURITY INVARIANTS (OPS-REV-03):
    - Raw instruction text is NEVER placed inside argv; prompt is delivered via stdin only.
    - Permission profile flags are strictly allowlisted and retained on BOTH start and resume.
    - native_session_ref and worktree_ref are strictly validated opaque non-flag IDs
      (blocking --last, -c, --continue, path traversal, and flag injection).
    - extra_flags uses a strict per-provider allowlist (rejecting all unapproved flags,
      =value variants, and split-token approval overrides).
    """
    if coder not in CONCRETE_CODERS:
        raise OpsPreviewValidationError(f"Unsupported concrete coder for argv staging: {coder!r}")
    if permission_profile not in PERMISSION_PROFILES:
        raise OpsPreviewValidationError(
            f"Unsupported permission_profile {permission_profile!r}; expected one of {sorted(PERMISSION_PROFILES)}."
        )
    if operation not in {"start", "resume"}:
        raise OpsPreviewValidationError(f"Unsupported argv staging operation: {operation!r}")
    if not isinstance(instruction, str) or not instruction.strip():
        raise OpsPreviewValidationError("Instruction must be a non-empty string when staging argv.")
    assert_no_secrets({
        "instruction": instruction,
        "native_session_ref": native_session_ref or "",
        "worktree_ref": worktree_ref or "",
    })

    wt_clean: Optional[str] = None
    if worktree_ref is not None:
        wt_clean = validate_opaque_ref(worktree_ref, field_name="worktree_ref")

    validated_extra = _validate_extra_flags_allowlist(coder, extra_flags)
    perm_flags = PROVIDER_PERMISSION_FLAGS[coder][permission_profile]
    prompt_val = instruction.strip()
    prompt_digest = hashlib.sha256(prompt_val.encode("utf-8")).hexdigest()

    sid: Optional[str] = None
    if operation == "resume":
        if coder == "mcode":
            raise OpsPreviewValidationError(
                "mcode headless native resume is unqualified; stage a handoff intent instead."
            )
        sid = validate_opaque_ref(
            native_session_ref,
            field_name="native_session_ref",
            forbid_implicit_latest=True,
        )
        if coder == "agy":
            argv_tuple = ("agy", "--conversation", sid, "-p", "--output-format", "stream-json", *perm_flags, *validated_extra)
        elif coder == "codex":
            argv_tuple = ("codex", "exec", "resume", sid, "--json", *perm_flags, *validated_extra)
        else:  # claude
            argv_tuple = (
                "claude",
                "-p",
                "--resume",
                sid,
                "--output-format",
                "stream-json",
                "--verbose",
                *perm_flags,
                *validated_extra,
            )
    else:
        if native_session_ref is not None:
            # Validate even if unused on start so flag-like payloads fail closed
            validate_opaque_ref(
                native_session_ref,
                field_name="native_session_ref",
                forbid_implicit_latest=True,
            )
        if coder == "agy":
            argv_tuple = ("agy", "-p", "--output-format", "stream-json", *perm_flags, *validated_extra)
        elif coder == "codex":
            argv_tuple = ("codex", "exec", "--json", *perm_flags, *validated_extra)
        elif coder == "claude":
            argv_tuple = ("claude", "-p", "--output-format", "stream-json", "--verbose", *perm_flags, *validated_extra)
        else:  # mcode
            argv_tuple = ("mcode", "exec", "--output-format", "stream-json", *perm_flags, *validated_extra)

    # Defense-in-depth invariant checks on generated argv
    for token in argv_tuple:
        base = token.split("=", 1)[0]
        if token in FORBIDDEN_BYPASS_FLAGS or base in FORBIDDEN_BYPASS_FLAGS:
            raise OpsPreviewValidationError(f"Forbidden unsafe approval bypass flag in argv: {token!r}")
    if prompt_val in argv_tuple:
        raise OpsPreviewValidationError("Prompt content must NEVER be embedded in argv; stdin delivery required.")

    digest_input = {
        "coder": coder,
        "operation": operation,
        "permission_profile": permission_profile,
        "argv": list(argv_tuple),
        "prompt_delivery": "stdin",
        "prompt_sha256": prompt_digest,
        "native_session_ref": sid,
        "worktree_ref": wt_clean,
    }
    plan_digest = hashlib.sha256(canonical_json(digest_input).encode("utf-8")).hexdigest()
    plan = StagedCommandPlan(
        coder=coder,
        operation=operation,
        permission_profile=permission_profile,
        argv=argv_tuple,
        prompt_delivery="stdin",
        prompt_sha256=prompt_digest,
        prompt_length=len(prompt_val),
        native_session_ref=sid,
        worktree_ref=wt_clean,
        plan_digest=plan_digest,
    )
    return plan.to_dict()


@dataclass(frozen=True)
class FakeExecutorAdapter:
    """Fake executor & external-connector sentinel.

    Every method that would touch a real worker, shell, Git remote, Rialú live DB,
    or provider API unconditionally raises `OpsPreviewExternalExecutionForbiddenError`.
    """

    @staticmethod
    def build_sanitized_event_stream(
        *,
        session_uid: str,
        coder: str,
        worker_uid: str,
        auth_ready: bool,
        outcome: str = "waiting_instruction",
    ) -> list[dict[str, Any]]:
        if coder not in CONCRETE_CODERS:
            raise OpsPreviewValidationError(f"Unsupported coder: {coder!r}")
        if outcome not in {
            "waiting_instruction",
            "paused",
            "failed",
            "cancelled",
            "completed",
            "timeout",
            "unknown",
            "unknown_uncertain",
        }:
            raise OpsPreviewValidationError(f"Unsupported fake executor outcome: {outcome!r}")

        events: list[dict[str, Any]] = [
            {
                "seq": 1,
                "session_uid": session_uid,
                "state": "held",
                "simulated": True,
                "authority_conferred": 0,
                "dispatch_performed": False,
                "detail": "Intent held pending independent authority; no worker launch performed.",
            }
        ]
        if not auth_ready:
            events.append({
                "seq": 2,
                "session_uid": session_uid,
                "state": "auth_required",
                "simulated": True,
                "authority_conferred": 0,
                "dispatch_performed": False,
                "detail": f"Simulated worker auth check unverified for {coder} on {worker_uid}.",
            })
            return events

        events.extend([
            {
                "seq": 2,
                "session_uid": session_uid,
                "state": "ready",
                "simulated": True,
                "authority_conferred": 0,
                "dispatch_performed": False,
                "detail": "Simulated preflight ready; no real process spawned.",
            },
            {
                "seq": 3,
                "session_uid": session_uid,
                "state": "demo_running",
                "simulated": True,
                "authority_conferred": 0,
                "dispatch_performed": False,
                "detail": "Simulated turn progression only.",
            },
            {
                "seq": 4,
                "session_uid": session_uid,
                "state": outcome,
                "simulated": True,
                "authority_conferred": 0,
                "dispatch_performed": False,
                "process_exit_implies_scientific_acceptance": False,
                "blind_retry_allowed": False,
                "detail": f"Simulated terminal/checkpoint state {outcome!r}; scientific verdict unchanged.",
            },
        ])
        return events

    # ── Explicit External-Side-Effect Sentinels (ALL FORBIDDEN) ──────────────

    def spawn_worker_process(self, *args: Any, **kwargs: Any) -> None:
        raise OpsPreviewExternalExecutionForbiddenError(
            "Real worker process spawning is strictly forbidden in v2_ops_preview."
        )

    def dispatch_job_to_timire(self, *args: Any, **kwargs: Any) -> None:
        raise OpsPreviewExternalExecutionForbiddenError(
            "Live Timire dispatch is strictly forbidden in v2_ops_preview."
        )

    def fetch_live_git_remote(self, *args: Any, **kwargs: Any) -> None:
        raise OpsPreviewExternalExecutionForbiddenError(
            "Live Git connector network fetch is a future gate and forbidden in v2_ops_preview."
        )

    def connect_live_rialu_db(self, *args: Any, **kwargs: Any) -> None:
        raise OpsPreviewExternalExecutionForbiddenError(
            "Live Rialú production database access is strictly forbidden in v2_ops_preview."
        )

    def invoke_provider_auth_network(self, *args: Any, **kwargs: Any) -> None:
        raise OpsPreviewExternalExecutionForbiddenError(
            "Live provider authentication/billing network calls are strictly forbidden in v2_ops_preview."
        )

    def grant_execution_authority(self, *args: Any, **kwargs: Any) -> None:
        raise OpsPreviewExternalExecutionForbiddenError(
            "Authority grants cannot be issued by the non-authoritative preview seam."
        )


class WorkspaceReadModelBridge:
    """Read-only adapter seam exposing preserved W9 read models (P04a, ideas,
    research, export) strictly from synthetic fixture data with zero live calls."""

    def __init__(self, w9_projection_fixture: dict[str, Any], as_of_utc: str) -> None:
        self._fixture = w9_projection_fixture
        self._as_of_utc = as_of_utc

    def _filter_by_scope(self, items: list[dict[str, Any]], scope: PreviewScope) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for item in items:
            cls = str(item.get("access_classification") or "internal")
            prg = item.get("programme_uid")
            if not scope.allows_classification(cls):
                continue
            if prg is not None and not scope.allows_programme(prg):
                continue
            out.append(dict(item))
        return out

    def get_p04a_view(self, scope: PreviewScope) -> dict[str, Any]:
        findings = self._filter_by_scope(self._fixture.get("p04a_findings", []), scope)
        counts = {
            "open": sum(1 for f in findings if f.get("status") == "open"),
            "excepted": sum(1 for f in findings if f.get("status") == "excepted"),
            "unconfirmed": sum(1 for f in findings if f.get("status") == "unconfirmed"),
            "total": len(findings),
        }
        return make_envelope(
            scope,
            self._as_of_utc,
            {
                "bridge_source": "w9_read_model_projection_synthetic",
                "read_only": True,
                "auto_intervention_allowed": False,
                "counts": counts,
                "findings": findings,
                "coverage": dict(self._fixture.get("p04a_coverage", {})),
            },
        )

    def get_ideas_view(self, scope: PreviewScope, *, query: str = "", tag: Optional[str] = None) -> dict[str, Any]:
        ideas = self._filter_by_scope(self._fixture.get("ideas", []), scope)
        deferred = self._filter_by_scope(self._fixture.get("deferred_items", []), scope)
        if tag:
            ideas = [i for i in ideas if tag in i.get("tags", [])]
            deferred = [d for d in deferred if tag in d.get("tags", [])]
        if query:
            ql = query.lower()
            ideas = [
                i for i in ideas
                if ql in (i.get("title", "") + " " + i.get("idea_sentence", "")).lower()
            ]
            deferred = [
                d for d in deferred
                if ql in (d.get("title", "") + " " + d.get("reason", "")).lower()
            ]
        return make_envelope(
            scope,
            self._as_of_utc,
            {
                "bridge_source": "w9_read_model_projection_synthetic",
                "read_only": True,
                "ideas": ideas,
                "deferred_items": deferred,
            },
        )

    def get_research_view(
        self,
        scope: PreviewScope,
        *,
        investigation_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        invs = self._filter_by_scope(self._fixture.get("investigations", []), scope)
        selected = None
        if investigation_uid is not None:
            for inv in invs:
                if inv["investigation_uid"] == investigation_uid:
                    selected = inv
                    break
            if selected is None:
                from v2_ops_preview.contracts import OpsPreviewAccessDeniedError, OpsPreviewNotFoundError
                # Distinguish restricted existence without leaking details: always fail-closed
                raw_uids = {i["investigation_uid"] for i in self._fixture.get("investigations", [])}
                if investigation_uid in raw_uids:
                    raise OpsPreviewAccessDeniedError(
                        f"Access denied to investigation {investigation_uid!r} under scope {scope.selected!r}."
                    )
                raise OpsPreviewNotFoundError(f"Investigation {investigation_uid!r} not found.")
        elif invs:
            selected = invs[0]

        return make_envelope(
            scope,
            self._as_of_utc,
            {
                "bridge_source": "w9_read_model_projection_synthetic",
                "read_only": True,
                "proposal_only": True,
                "investigations": invs,
                "selected_investigation": selected,
            },
        )

    def export_investigation(
        self,
        scope: PreviewScope,
        investigation_uid: str,
        *,
        fmt: str = "markdown",
    ) -> dict[str, Any]:
        res = self.get_research_view(scope, investigation_uid=investigation_uid)
        inv = res["selected_investigation"]
        assert inv is not None
        if fmt not in {"markdown", "json"}:
            raise OpsPreviewValidationError(f"Unsupported export format: {fmt!r}")
        if fmt == "json":
            return make_envelope(
                scope,
                self._as_of_utc,
                {
                    "bridge_source": "w9_read_model_projection_synthetic",
                    "format": "json",
                    "original_scientific_results_preserved": True,
                    "bundle": {
                        "contract_version": CONTRACT_VERSION,
                        "investigation": inv,
                    },
                },
            )
        lines = [
            f"# {inv['working_title']}",
            f"- Investigation UID: `{inv['investigation_uid']}`",
            f"- Question: {inv['question']}",
            f"- Scientific Status: {inv['scientific_status']}",
            f"- Proposal State: {inv['proposal_state']} (non-authoritative)",
            "",
            "## Contributions",
        ]
        for contrib in inv.get("contributions", []):
            lines.append(f"- [{contrib['author_kind']}] {contrib['claim_summary']}")
        return make_envelope(
            scope,
            self._as_of_utc,
            {
                "bridge_source": "w9_read_model_projection_synthetic",
                "format": "markdown",
                "original_scientific_results_preserved": True,
                "markdown": "\n".join(lines),
            },
        )
