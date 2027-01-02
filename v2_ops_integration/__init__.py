"""
v2_ops_integration — Canonical Wave 12 offline composition of W9 workspace,
OPS-001 disposable SQLite ledger, CODER-001 fake headless adapters, and exact
unmodified UX-002 static assets (`ops-preview/0.1`).

BOUNDARY CONTRACT:
- Pure offline integration candidate; NOT owner acceptance, NOT live pilot,
  NOT production wiring, NOT `main` merge.
- Single disposable SQLite ledger (`OpsPreviewLedger` + additive `ops_integ_*`
  tables in the SAME disposable temp DB). ZERO duplicate transient JSON store.
- Real `v2_coder_preview` planner, auth state machine, redactor, parser, and
  sandbox-only allowlisted `FakeBinaryExecutor` (zero real vendor binaries).
- Exact unmodified `ux/rialu-006-ops/{index.html,styles.css,app.js}` served
  without editing `ux/` or `v2_coder_preview/`.
- Zero v1 runtime mounts, zero v1/v2 schema migration changes, `authority_conferred=0`,
  `dispatch_performed=False`.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "INTEGRATION_CONTRACT_VERSION": ("v2_ops_integration.scope", "INTEGRATION_CONTRACT_VERSION"),
    "IntegrationScope": ("v2_ops_integration.scope", "IntegrationScope"),
    "resolve_integration_scope": ("v2_ops_integration.scope", "resolve_integration_scope"),
    "reject_client_authority_escalation": ("v2_ops_integration.scope", "reject_client_authority_escalation"),
    "PortfolioReadModelProvider": ("v2_ops_integration.read_model_seam", "PortfolioReadModelProvider"),
    "DefaultSyntheticOpsReadModelProvider": (
        "v2_ops_integration.read_model_seam",
        "DefaultSyntheticOpsReadModelProvider",
    ),
    "SYSTEM_PARITY_SEAM_CATEGORIES": ("v2_ops_integration.read_model_seam", "SYSTEM_PARITY_SEAM_CATEGORIES"),
    "CoderAdapterBridge": ("v2_ops_integration.coder_bridge", "CoderAdapterBridge"),
    "OpsIntegrationComposition": ("v2_ops_integration.composition", "OpsIntegrationComposition"),
    "UX002CompatAdapter": ("v2_ops_integration.ux002_adapter", "UX002CompatAdapter"),
    "UX002_CONTRACT_DELTAS": ("v2_ops_integration.ux002_adapter", "UX002_CONTRACT_DELTAS"),
    "UX002_STATIC_DIR": ("v2_ops_integration.ux002_adapter", "UX002_STATIC_DIR"),
    "create_ops_integration_server": ("v2_ops_integration.app", "create_ops_integration_server"),
    "build_w12_conformance_vectors": ("v2_ops_integration.vectors", "build_w12_conformance_vectors"),
}

__all__ = list(_EXPORTS.keys())


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        mod_name, attr_name = _EXPORTS[name]
        return getattr(import_module(mod_name), attr_name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
