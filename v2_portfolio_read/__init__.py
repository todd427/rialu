"""
v2_portfolio_read — Source-aware, scoped portfolio and System read-model adapters
for Rialú Wave 12 (RIALU-PORTFOLIO-001).

BOUNDARY CONTRACT:
- Strictly read-only, disposable fixture-backed adapters; zero writes, zero schema
  migrations, zero live DB connections, zero live HTTP probes, zero credentials.
- Preserves existing v1 operational information while separating:
  1. Actual observations (with provenance, timestamp, and freshness)
  2. Stale records (explicitly flagged stale; live state = unknown, never 0)
  3. Unknown / unobserved information (explicit None / "unknown", never 0 or healthy)
  4. Immutable scientific/engineering verdicts vs separate owner dispositions
- Reconciles Foxxe-MCP 14-entry fleet manifest against Rialú v1's 6-entry static
  MCP list, separating server_id, deployment_id, and client_alias (Ainm variants
  only when evidenced).
"""

from v2_portfolio_read.contracts import (
    FIRSTLIGHT_WORKERS,
    OPS_CONTRACT_VERSION,
    SYSTEM_CONTRACT_VERSION,
    PortfolioAccessDeniedError,
    PortfolioNotFoundError,
    PortfolioReadError,
    PortfolioSecretHygieneError,
    PortfolioValidationError,
    PortfolioWriteForbiddenError,
    ReadScope,
    assert_no_secrets_or_paths,
    resolve_read_scope,
)
from v2_portfolio_read.mcp_reconciler import McpFleetReconciler
from v2_portfolio_read.service import PortfolioReadService

__all__ = [
    "FIRSTLIGHT_WORKERS",
    "OPS_CONTRACT_VERSION",
    "SYSTEM_CONTRACT_VERSION",
    "McpFleetReconciler",
    "PortfolioAccessDeniedError",
    "PortfolioNotFoundError",
    "PortfolioReadError",
    "PortfolioReadService",
    "PortfolioSecretHygieneError",
    "PortfolioValidationError",
    "PortfolioWriteForbiddenError",
    "ReadScope",
    "assert_no_secrets_or_paths",
    "resolve_read_scope",
]
