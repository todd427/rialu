"""
v2_ops_preview — Disposable non-authoritative operations-preview seam and
evidence reconciliation package for Wave 11 (RIALU-OPS-001).

BOUNDARY CONTRACT:
- Implements shared fixed contract `ops-preview/0.1` (`docs/v2/wave11-operations-contract.md`).
- Strictly loopback-only (`127.0.0.1` / `localhost` / `::1`), NOT mounted in v1
  (`main.py`, `routers/*`, `mcp_server.py`, `ws_hub.py`, `static/*`).
- Separate disposable SQLite ledger; ZERO v1/v2 schema migration, ZERO edits to
  23 v1 tables, 51 opt-in v2 tables, or 6 migration checksums.
- 100% synthetic serializable fixtures, proposal-only DEC-001 mapping
  (`authority_conferred=0`, `dispatch_performed=False`), fake executor manifests
  only, zero live Git/Rialu/provider/network/process spawning calls.
"""

from __future__ import annotations

from typing import Any

_CONTRACTS_EXPORTS = frozenset({
    "ALLOWED_LOOPBACK_HOSTS",
    "CONTRACT_VERSION",
    "FIRSTLIGHT_FLOWERS",
    "FORBIDDEN_ENV_OVERRIDES",
    "OpsPreviewAccessDeniedError",
    "OpsPreviewConflictError",
    "OpsPreviewError",
    "OpsPreviewExternalExecutionForbiddenError",
    "OpsPreviewNotFoundError",
    "OpsPreviewPortInUseError",
    "OpsPreviewSecretHygieneError",
    "OpsPreviewValidationError",
    "assert_no_secrets",
})
_ADAPTER_EXPORTS = frozenset({
    "CODER_MANIFESTS",
    "FakeExecutorAdapter",
    "WorkspaceReadModelBridge",
    "build_coder_manifests",
    "stage_safe_argv",
})
_FIXTURES_EXPORTS = frozenset({
    "DEFAULT_AS_OF_UTC",
    "RESTRICTED_CANARY_BRIEF_UID",
    "RESTRICTED_CANARY_PROJECT_UID",
    "build_synthetic_ops_fixture_bundle",
})
_RECON_EXPORTS = frozenset({
    "reconcile_portfolio",
})
_LEDGER_EXPORTS = frozenset({
    "OpsPreviewLedger",
    "init_disposable_ops_preview_db",
})
_BACKEND_EXPORTS = frozenset({
    "OpsPreviewBackend",
})
_APP_EXPORTS = frozenset({
    "create_ops_preview_server",
})
_VECTORS_EXPORTS = frozenset({
    "build_conformance_vectors",
})

__all__ = sorted(
    _CONTRACTS_EXPORTS
    | _ADAPTER_EXPORTS
    | _FIXTURES_EXPORTS
    | _RECON_EXPORTS
    | _LEDGER_EXPORTS
    | _BACKEND_EXPORTS
    | _APP_EXPORTS
    | _VECTORS_EXPORTS
)


def __getattr__(name: str) -> Any:
    """Lazy PEP 562 exports to prevent premature `v2_ops_preview.app` import under `python -m v2_ops_preview.app`."""
    if name in _CONTRACTS_EXPORTS:
        from v2_ops_preview import contracts as _m
        return getattr(_m, name)
    if name in _ADAPTER_EXPORTS:
        from v2_ops_preview import adapter_seam as _m
        return getattr(_m, name)
    if name in _FIXTURES_EXPORTS:
        from v2_ops_preview import fixtures as _m
        return getattr(_m, name)
    if name in _RECON_EXPORTS:
        from v2_ops_preview import reconciliation as _m
        return getattr(_m, name)
    if name in _LEDGER_EXPORTS:
        from v2_ops_preview import ledger as _m
        return getattr(_m, name)
    if name in _BACKEND_EXPORTS:
        from v2_ops_preview import backend as _m
        return getattr(_m, name)
    if name in _APP_EXPORTS:
        from v2_ops_preview import app as _m
        return getattr(_m, name)
    if name in _VECTORS_EXPORTS:
        from v2_ops_preview import vectors as _m
        return getattr(_m, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
