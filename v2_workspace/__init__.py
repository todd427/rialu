"""
v2_workspace — Unified standalone local-only synthetic Rialú workspace candidate
(RIALU-W7-INTEGRATION-001 G3).

Composes existing RIALU-002 (`v2_ideas`) and RIALU-005 (`v2_observations`)
service interfaces over a strictly disposable v2-initialized SQLite database.

BOUNDARY CONTRACT:
- Loopback-only (`127.0.0.1` / `localhost` / `::1`), unmounted from `main.py`,
  `routers/*`, `static/*`, `mcp_server.py`, and `ws_hub.py`.
- 100% synthetic data, proposal-only DEC-001 (`state='proposal'`), zero live
  host probes/SSH/PTY/Mnemos/Git calls, zero provisioning, zero privileged
  approvals or direct controls.
- NOT completion of RIALU-006, RIALU-003, or RIALU-004.
"""

from v2_workspace.app import (
    ALLOWED_LOOPBACK_HOSTS,
    PALETTE_TOKENS,
    WORKSPACE_PALETTES,
    WorkspaceBackend,
    create_workspace_server,
    init_disposable_workspace_db,
)
from v2_workspace.fixtures import seed_unified_workspace_fixture

__all__ = [
    "ALLOWED_LOOPBACK_HOSTS",
    "PALETTE_TOKENS",
    "WORKSPACE_PALETTES",
    "WorkspaceBackend",
    "create_workspace_server",
    "init_disposable_workspace_db",
    "seed_unified_workspace_fixture",
]
