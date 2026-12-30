"""
tests/v2/test_rialu_001_g1_inventory.py — G1 verification tests.

Programmatically reconciles v2_records.capability_inventory against:
- Live registered routers in main.py (all 19 routers + main.py)
- Live MCP tools in mcp_server.py (all 7 tools)
- Active v1 SQLite tables in db.py (all 23 tables)
- Pinned RIALU-AUDIT-001 inventory (reports/v2/RIALU-AUDIT-001/file-capability-inventory.json)
- Explicit deploy_history zero-writer status and unverified entries
"""

from __future__ import annotations

import json
from pathlib import Path

import main
import mcp_server
from db import init_v1_db, db
from v2_records.capability_inventory import (
    ALL_CAPABILITIES,
    FAIRE_DISPOSITIONS,
    MCP_TOOL_DISPOSITIONS,
    PINNED_AUDIT_COMMIT,
    POLLER_DISPOSITIONS,
    ROUTER_DISPOSITIONS,
    TIMIRE_DISPOSITIONS,
    UNVERIFIED_ENTRIES,
    V1_TABLE_DISPOSITIONS,
    inventory_summary,
)
from v2_records.schema import V1_ACTIVE_TABLES

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIT_INVENTORY_PATH = REPO_ROOT / "reports" / "v2" / "RIALU-AUDIT-001" / "file-capability-inventory.json"


def _load_audit_inventory() -> dict:
    assert AUDIT_INVENTORY_PATH.exists(), f"Missing pinned AUDIT-001 inventory at {AUDIT_INVENTORY_PATH}"
    return json.loads(AUDIT_INVENTORY_PATH.read_text(encoding="utf-8"))


def test_g1_every_registered_router_and_audit_route_surface_mapped():
    audit = _load_audit_inventory()
    audit_route_files = {r["file"] for r in audit["rialu_capabilities"]["routes"]}
    mapped_router_surfaces = {e.surface for e in ROUTER_DISPOSITIONS}

    assert audit_route_files == mapped_router_surfaces, (
        f"Unmapped route surfaces: missing={audit_route_files - mapped_router_surfaces}, "
        f"extra={mapped_router_surfaces - audit_route_files}"
    )

    # Also verify live FastAPI app has all expected router prefixes mounted
    def _collect_paths(routes) -> set[str]:
        out: set[str] = set()
        for r in routes:
            if hasattr(r, "path"):
                out.add(r.path)
            if hasattr(r, "routes"):
                out.update(_collect_paths(r.routes))
        return out

    live_paths = _collect_paths(main.app.routes) | set(main.app.openapi()["paths"].keys())
    expected_prefixes = (
        "/api/health",
        "/version",
        "/api/projects",
        "/api/worklog",
        "/api/deployments",
        "/api/budget",
        "/api/machines",
        "/api/mcp",
        "/api/usage",
        "/api/sentinel",
        "/api/milestones",
        "/api/mnemos",
        "/api/github",
        "/api/export",
        "/api/decisions",
        "/api/agents",
        "/api/commits",
        "/api/divergence",
        "/api/spend",
        "/api/briefs",
        "/api/lifecycle",
    )
    for prefix in expected_prefixes:
        assert any(p.startswith(prefix) for p in live_paths), (
            f"Expected live router prefix {prefix!r} missing from main.app"
        )


def test_g1_every_mcp_tool_mapped_and_preserved():
    audit = _load_audit_inventory()
    audit_mcp_tools = {t["tool"] for t in audit["rialu_capabilities"]["mcp_tools"]}
    mapped_mcp_tools = {e.name for e in MCP_TOOL_DISPOSITIONS}

    assert audit_mcp_tools == mapped_mcp_tools
    assert len(mapped_mcp_tools) == 7

    # Verify every mapped MCP tool function still exists on mcp_server module unchanged
    for tool_name in mapped_mcp_tools:
        assert hasattr(mcp_server, tool_name), f"MCP tool {tool_name!r} missing from mcp_server.py"


def test_g1_all_23_v1_tables_mapped_and_present_in_v1_schema():
    audit = _load_audit_inventory()
    audit_tables = {t["table"] for t in audit["rialu_capabilities"]["database"]["active_tables"]}
    mapped_tables = {e.name for e in V1_TABLE_DISPOSITIONS}

    assert len(audit_tables) == 23
    assert audit_tables == mapped_tables
    assert set(V1_ACTIVE_TABLES) == audit_tables

    # Verify init_v1_db creates all 23 tables
    init_v1_db()
    with db() as conn:
        actual = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert actual == audit_tables


def test_g1_deploy_history_zero_writer_status_and_ownership_documented():
    dh_entry = next(e for e in V1_TABLE_DISPOSITIONS if e.name == "deploy_history")
    assert "zero-writer" in dh_entry.rationale.lower()
    assert "COST-001" in dh_entry.owner_brief
    assert "v2_deploy_links" in dh_entry.rationale
    assert "zero_writer_status=verified" in dh_entry.notes


def test_g1_pollers_faire_timire_and_unverified_entries_explicit():
    audit = _load_audit_inventory()
    audit_pollers = {p["function"] for p in audit["rialu_capabilities"]["pollers"]}
    mapped_pollers = {e.name for e in POLLER_DISPOSITIONS}
    assert audit_pollers == mapped_pollers

    # Every capability entry has valid disposition, owner, rationale, and test_ref
    valid_dispositions = {"retain", "adapt", "isolate", "defer", "retire_candidate", "unverified"}
    seen_ids = set()
    for entry in ALL_CAPABILITIES:
        assert entry.capability_id not in seen_ids
        seen_ids.add(entry.capability_id)
        assert entry.disposition in valid_dispositions
        assert entry.owner_brief.strip()
        assert entry.rationale.strip()
        assert entry.test_ref.strip()

    assert len(FAIRE_DISPOSITIONS) >= 8
    assert len(TIMIRE_DISPOSITIONS) >= 3
    assert len(UNVERIFIED_ENTRIES) >= 4
    assert all(e.disposition == "unverified" and not e.verified_in_source for e in UNVERIFIED_ENTRIES)

    summary = inventory_summary()
    assert summary["total"] == len(ALL_CAPABILITIES)
    assert summary["unverified_entries"] == len(UNVERIFIED_ENTRIES)
    assert PINNED_AUDIT_COMMIT.startswith("ba00f941")
