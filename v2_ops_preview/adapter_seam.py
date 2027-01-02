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
from typing import Any, Optional

from v2_ops_preview.contracts import (
    CONCRETE_CODERS,
    CONTRACT_VERSION,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewValidationError,
    PreviewScope,
    assert_no_secrets,
    make_envelope,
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
)

FORBIDDEN_BYPASS_FLAGS: frozenset[str] = frozenset({
    "--dangerously-skip-permissions",
    "--yolo",
    "--no-sandbox",
    "--allow-all-tools",
    "--skip-approvals",
    "--trust-all",
})

CODER_MANIFESTS: dict[str, dict[str, Any]] = {
    "agy": {
        "coder": "agy",
        "label": "AGY",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "documented_invocation": {
            "login": ["agy", "login", "--no-browser"],
            "status_check": ["agy", "login", "--status"],
            "start": ["agy", "-p", "<PROMPT>", "--output-format", "stream-json"],
            "resume": ["agy", "--conversation", "<SESSION_ID>", "-p", "<PROMPT>"],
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
        "headless_native_resume_qualified": True,
        "structured_events": [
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
        ],
        "auth_methods": ["provider_account"],
        "public_docs_url": "https://antigravity.google/docs/install/",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Documented headless JSON stream & conversation resume; local binary not invoked in preview.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
    "codex": {
        "coder": "codex",
        "label": "Codex",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "documented_invocation": {
            "login": ["codex", "login", "--device-auth"],
            "status_check": ["codex", "login", "status"],
            "start": ["codex", "exec", "--json", "--sandbox", "workspace-write", "<PROMPT>"],
            "resume": ["codex", "exec", "resume", "<SESSION_ID>", "<PROMPT>"],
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
        "headless_native_resume_qualified": True,
        "structured_events": [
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
        ],
        "auth_methods": ["provider_account", "vault_reference"],
        "public_docs_url": "https://learn.chatgpt.com/docs/auth",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Documented headless exec/resume with workspace-write sandbox; local binary not invoked in preview.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
    "claude": {
        "coder": "claude",
        "label": "Claude Code",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "documented_invocation": {
            "login": ["claude", "auth", "login"],
            "status_check": ["claude", "auth", "status"],
            "start": ["claude", "-p", "<PROMPT>", "--output-format", "stream-json", "--verbose"],
            "resume": ["claude", "-p", "--resume", "<SESSION_ID>", "<PROMPT>"],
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
        "headless_native_resume_qualified": True,
        "structured_events": [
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
        ],
        "auth_methods": ["provider_account", "vault_reference"],
        "public_docs_url": "https://code.claude.com/docs/en/cli-reference",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Documented headless stream-json & resume; Taisce vault reference or official sign-in; not invoked in preview.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
    "mcode": {
        "coder": "mcode",
        "label": "MCode",
        "installed_version": "unknown",
        "local_qualification": "unqualified_fixture_only",
        "documented_invocation": {
            "login": ["mcode", "login", "--region", "global"],
            "status_check": ["mcode", "--version"],
            "start": ["mcode", "exec", "<PROMPT>"],
            "resume": ["mcode", "--session", "<SESSION_ID>"],
        },
        "supported_modes": ["headless_start_only", "qualified_interactive_fallback"],
        "supported_operations": [
            "start_intent",
            "pause_at_checkpoint",
            "cancel",
            "handoff",
        ],
        "headless_native_resume_qualified": False,
        "structured_events": [
            "held",
            "auth_required",
            "ready",
            "demo_running",
            "paused",
            "failed",
            "cancelled",
            "completed",
            "timeout",
            "unknown",
        ],
        "auth_methods": ["provider_account"],
        "public_docs_url": "https://code.minimax.io/docs/cli/quick-start",
        "unsafe_bypass_allowed": False,
        "shell_concatenation_allowed": False,
        "reason": "Headless native resume is NOT qualified; resume requests remain held and require handoff or qualified interactive adapter.",
        "evidence": "docs/v2/wave11-operations-contract.md#adapter-handshake",
    },
}


def build_coder_manifests() -> dict[str, dict[str, Any]]:
    """Return a deep-enough copy of the normalized coder manifests."""
    import copy
    return copy.deepcopy(CODER_MANIFESTS)


def stage_safe_argv(
    *,
    coder: str,
    operation: str,
    instruction: str,
    permission_profile: str = "standard_coding",
    native_session_ref: Optional[str] = None,
) -> dict[str, Any]:
    """Stage a safe, non-executed argv list without shell concatenation or bypass flags."""
    if coder not in CONCRETE_CODERS:
        raise OpsPreviewValidationError(f"Unsupported concrete coder for argv staging: {coder!r}")
    assert_no_secrets({"instruction": instruction, "native_session_ref": native_session_ref or ""})
    if not instruction or not instruction.strip():
        raise OpsPreviewValidationError("Instruction must be non-empty when staging argv.")
    if operation not in {"start", "resume"}:
        raise OpsPreviewValidationError(f"Unsupported argv staging operation: {operation!r}")

    prompt_val = instruction.strip()
    if operation == "resume":
        if not native_session_ref or not native_session_ref.strip():
            raise OpsPreviewValidationError("native_session_ref is required for resume argv staging.")
        sid = native_session_ref.strip()
        if coder == "agy":
            argv = ["agy", "--conversation", sid, "-p", prompt_val]
        elif coder == "codex":
            argv = ["codex", "exec", "resume", sid, prompt_val]
        elif coder == "claude":
            argv = ["claude", "-p", "--resume", sid, prompt_val]
        else:
            raise OpsPreviewValidationError(
                "mcode headless native resume is unqualified; stage a handoff intent instead."
            )
    else:
        if coder == "agy":
            argv = ["agy", "-p", prompt_val, "--output-format", "stream-json"]
        elif coder == "codex":
            sandbox = "read-only" if permission_profile == "read_only_review" else "workspace-write"
            argv = ["codex", "exec", "--json", "--sandbox", sandbox, prompt_val]
        elif coder == "claude":
            argv = ["claude", "-p", prompt_val, "--output-format", "stream-json", "--verbose"]
        else:
            argv = ["mcode", "exec", prompt_val]

    # Safety invariant: no forbidden bypass flag may ever appear in argv
    for token in argv:
        if token in FORBIDDEN_BYPASS_FLAGS:
            raise OpsPreviewValidationError(f"Forbidden unsafe approval bypass flag in argv: {token!r}")

    return {
        "coder": coder,
        "operation": operation,
        "argv": argv,
        "shell_concatenation": False,
        "unsafe_bypass_flags_present": False,
        "executed": False,
        "dispatch_performed": False,
        "authority_conferred": 0,
    }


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
