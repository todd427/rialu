"""
v2_ops_integration/read_model_seam.py — Explicit read-model adapter seam
consumed by Iris (`RIALU-PORTFOLIO-001` / `v2_portfolio_read/`).

BOUNDARY CONTRACT:
- Poppy owns transport, ledger composition, and adapter integration.
- Iris owns source-aware portfolio and System read models (`v2_portfolio_read/`),
  including Foxxe-MCP manifest reconciliation (14 entries vs legacy 6, distinct
  server/deployment/client aliases such as evidenced Ainm aliases).
- This module defines the exact injectable `PortfolioReadModelProvider` seam so
  Iris's `v2_portfolio_read/` adapters plug in cleanly without rewriting
  `OpsPreviewLedger`, `OpsIntegrationComposition`, or HTTP routing.
- No invented live health, no live network/DB probes, no placeholder parity claims.
"""

from __future__ import annotations

import copy
from typing import Any, Protocol, runtime_checkable

from v2_ops_integration.scope import IntegrationScope
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle

SYSTEM_PARITY_SEAM_CATEGORIES: tuple[dict[str, Any], ...] = (
    {
        "category": "worklog",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-006-UX-003 (Tulip)",
        "v1_reference_routes": ["/api/worklog", "/api/worklog/stats", "/api/worklog/export"],
        "integration_seam_status": "adapter_seam_declared_synthetic_only",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "portfolio",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-OPS-001 (Poppy)",
        "v1_reference_routes": ["/api/projects", "/api/projects/{id}"],
        "integration_seam_status": "synthetic_ops_fixture_active_172_projects",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "machines",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-CODER-001 (Iris)",
        "v1_reference_routes": ["/api/machines", "/api/agents"],
        "integration_seam_status": "synthetic_firstlight_7_workers_active",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "deployments",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-006-UX-003 (Tulip)",
        "v1_reference_routes": ["/api/deployments", "/api/sites"],
        "integration_seam_status": "adapter_seam_declared_synthetic_only",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "sentinel",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-006-UX-003 (Tulip)",
        "v1_reference_routes": ["/api/sentinel"],
        "integration_seam_status": "adapter_seam_declared_synthetic_only",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "budget_apis",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-006-UX-003 (Tulip)",
        "v1_reference_routes": ["/api/budget", "/api/apis"],
        "integration_seam_status": "adapter_seam_declared_synthetic_only",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "mnemos",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-006-UX-003 (Tulip)",
        "v1_reference_routes": ["/api/mnemos"],
        "integration_seam_status": "adapter_seam_declared_synthetic_only",
        "placeholder_counted_as_parity": False,
    },
    {
        "category": "mcp",
        "owner_track": "RIALU-PORTFOLIO-001 (Iris) / Foxxe-MCP manifest 3e69120",
        "v1_reference_routes": ["/api/mcp/status"],
        "integration_seam_status": "adapter_seam_declared_manifest_reconciliation_owned_by_iris",
        "notes": (
            "Existing v1 routers/mcp_status.py hard-codes 6 entries vs 14 in Foxxe-MCP "
            "fleet.toml@3e69120. Reconcile manifest inventory, deployment, and evidenced "
            "client aliases (e.g. ainm-ay/ainm3 only when evidenced) in v2_portfolio_read/."
        ),
        "placeholder_counted_as_parity": False,
    },
)


@runtime_checkable
class PortfolioReadModelProvider(Protocol):
    """Injectable read-model seam consumed by Iris (`v2_portfolio_read/`)."""

    provider_id: str
    synthetic_only: bool

    def build_fixture_bundle(self, *, coverage_mode: str = "default") -> dict[str, Any]:
        """Return an OPS-compatible portfolio/evidence/workers/sessions/W9 read-model bundle."""
        ...

    def get_source_provenance(self) -> dict[str, Any]:
        """Return explicit provenance, freshness, and live-gate status of the read-model source."""
        ...

    def get_system_read_model_contract(self, scope: IntegrationScope) -> dict[str, Any]:
        """Return scoped metadata describing available System read-model categories."""
        ...


class DefaultSyntheticOpsReadModelProvider:
    """Default offline synthetic read-model provider backed by `v2_ops_preview.fixtures`."""

    provider_id = "synthetic_ops_preview_fixture_provider/0.1"
    synthetic_only = True

    def __init__(self, *, coverage_mode: str = "default") -> None:
        self._coverage_mode = coverage_mode

    def build_fixture_bundle(self, *, coverage_mode: str = "default") -> dict[str, Any]:
        mode = coverage_mode or self._coverage_mode
        return build_synthetic_ops_fixture_bundle(coverage_mode=mode)

    def get_source_provenance(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "synthetic_only": True,
            "live_data_connected": False,
            "coverage_mode": self._coverage_mode,
            "iris_adapter_seam_version": "portfolio-read-seam/0.1",
            "expected_iris_package": "v2_portfolio_read",
            "foxxe_mcp_manifest_pin": "3e69120",
            "firstlight_flowers_pin": "a9a894f71edb7106581f4c74410fa154482c9919",
            "v1_mcp_status_hardcoded_count": 6,
            "foxxe_mcp_manifest_count": 14,
            "no_live_probes": True,
            "no_private_credentials": True,
        }

    def get_system_read_model_contract(self, scope: IntegrationScope) -> dict[str, Any]:
        return {
            "seam_version": "portfolio-read-seam/0.1",
            "provider_id": self.provider_id,
            "synthetic_only": True,
            "live_data_connected": False,
            "scope": scope.to_ops_dict(),
            "categories": copy.deepcopy(list(SYSTEM_PARITY_SEAM_CATEGORIES)),
            "injection_contract": {
                "protocol": "v2_ops_integration.read_model_seam.PortfolioReadModelProvider",
                "required_methods": [
                    "build_fixture_bundle(coverage_mode)",
                    "get_source_provenance()",
                    "get_system_read_model_contract(scope)",
                ],
                "invariants": [
                    "Strict server-side scope filtering (zero restricted canary leakage).",
                    "Unknown or stale telemetry MUST stay unknown/None, never fabricated zero.",
                    "Primary/deployed host separated from per-brief execution host.",
                    "Per-brief action count distinct from project register count.",
                    "MCP manifest inventory separated from deployment and evidenced client aliases.",
                ],
            },
        }
