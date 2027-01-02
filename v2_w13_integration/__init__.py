"""
v2_w13_integration — Wave 13 unified loopback application wiring:
- Pinned W12 canonical backend (`v2_ops_integration.OpsIntegrationComposition`,
  ONE disposable SQLite ledger + real `v2_coder_preview` planner/auth/FakeBinaryExecutor)
- Pinned Iris read adapters (`v2_portfolio_read.PortfolioReadService`, strictly
  read-only over disposable SQLite fixture + evidence-based 14/15 MCP reconciliation)
- UX-003 Command console (default) & 8-category System UI (`ux/rialu-006-ops/`)

Lazy re-exports prevent `runpy` RuntimeWarning when invoked as
`python3 -W error::RuntimeWarning -m v2_w13_integration.app`.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "DEFAULT_W13_PORT",
    "W13_INTEGRATION_VERSION",
    "W13PortInUseError",
    "IrisPortfolioReadModelProvider",
    "create_w13_integrated_server",
]


def __getattr__(name: str) -> Any:
    if name in {
        "DEFAULT_W13_PORT",
        "W13_INTEGRATION_VERSION",
        "W13PortInUseError",
        "create_w13_integrated_server",
    }:
        from v2_w13_integration import app as _app

        return getattr(_app, name)
    if name == "IrisPortfolioReadModelProvider":
        from v2_w13_integration.read_provider_shim import IrisPortfolioReadModelProvider

        return IrisPortfolioReadModelProvider
    raise AttributeError(f"module 'v2_w13_integration' has no attribute {name!r}")
