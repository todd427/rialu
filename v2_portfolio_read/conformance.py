"""
v2_portfolio_read/conformance.py — Deterministic interface fixtures and
conformance vectors for Tulip (RIALU-006-UX-003 UI track) and Poppy
(RIALU-W12-INTEGRATION-001 backend integration track).
"""

from __future__ import annotations

from typing import Any

from v2_portfolio_read.contracts import (
    MCP_RECONCILE_CONTRACT_VERSION,
    OPS_CONTRACT_VERSION,
    PINNED_EVIDENCE_REFS,
    SYSTEM_CONTRACT_VERSION,
    PortfolioAccessDeniedError,
    PortfolioValidationError,
    payload_sha256,
)
from v2_portfolio_read.service import PortfolioReadService


def build_conformance_vector_bundle() -> dict[str, Any]:
    """Generate deterministic conformance vectors exercising every read contract."""
    svc = PortfolioReadService()
    svc_partial = PortfolioReadService(coverage_mode="partial")
    svc_zero = PortfolioReadService(coverage_mode="zero")
    svc_unavail = PortfolioReadService(
        sentinel_mode="unavailable", mnemos_mode="unavailable"
    )
    svc_ainm3_conflict = PortfolioReadService(
        include_unevidenced_ainm3=True, include_mcp_conflict=True
    )

    # Capture explicit fail-closed error responses
    idor_project_error = _capture_error(
        lambda: svc.get_project_detail("assistant", "prj_canary_governance")
    )
    idor_brief_error = _capture_error(
        lambda: svc.get_brief_detail("viewer", "brf_canary_gov_001")
    )
    invalid_scope_error = _capture_error(lambda: svc.get_portfolio("superadmin"))
    invalid_view_error = _capture_error(lambda: svc.get_portfolio("owner", view="drop_table"))

    vectors = [
        {
            "vector_id": "VEC-READ-PORTFOLIO-OWNER-ALL",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_portfolio", "scope": "owner", "view": "all"},
            "expected_http_status": 200,
            "response": svc.get_portfolio("owner", view="all"),
        },
        {
            "vector_id": "VEC-READ-PORTFOLIO-ASSISTANT-NO-CANARY",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_portfolio", "scope": "assistant", "view": "needs_action"},
            "expected_http_status": 200,
            "response": svc.get_portfolio("assistant", view="needs_action"),
        },
        {
            "vector_id": "VEC-READ-PORTFOLIO-RESTRICTED-CONTRIBUTOR-MAP",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {
                "operation": "get_portfolio",
                "scope": "restricted_contributor",
                "view": "all",
            },
            "expected_http_status": 200,
            "response": svc.get_portfolio("restricted_contributor", view="all"),
        },
        {
            "vector_id": "VEC-READ-PORTFOLIO-PARTIAL-COVERAGE",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_portfolio", "scope": "owner", "view": "all", "coverage_mode": "partial"},
            "expected_http_status": 200,
            "response": svc_partial.get_portfolio("owner", view="all"),
        },
        {
            "vector_id": "VEC-READ-PORTFOLIO-ZERO-COVERAGE",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_portfolio", "scope": "owner", "view": "all", "coverage_mode": "zero"},
            "expected_http_status": 200,
            "response": svc_zero.get_portfolio("owner", view="all"),
        },
        {
            "vector_id": "VEC-READ-PORTFOLIO-HISTORICAL-ARCHIVED",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_portfolio", "scope": "owner", "view": "historical"},
            "expected_http_status": 200,
            "response": svc.get_portfolio("owner", view="historical"),
        },
        {
            "vector_id": "VEC-READ-IDOR-CANARY-PROJECT-403",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {
                "operation": "get_project_detail",
                "scope": "assistant",
                "project_uid": "prj_canary_governance",
            },
            "expected_http_status": 403,
            "response": idor_project_error,
        },
        {
            "vector_id": "VEC-READ-IDOR-CANARY-BRIEF-403",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {
                "operation": "get_brief_detail",
                "scope": "viewer",
                "brief_uid": "brf_canary_gov_001",
            },
            "expected_http_status": 403,
            "response": idor_brief_error,
        },
        {
            "vector_id": "VEC-READ-INVALID-SCOPE-400",
            "consumer_tracks": ["Poppy/W12-INTEGRATION"],
            "request": {"operation": "get_portfolio", "scope": "superadmin"},
            "expected_http_status": 400,
            "response": invalid_scope_error,
        },
        {
            "vector_id": "VEC-READ-INVALID-VIEW-400",
            "consumer_tracks": ["Poppy/W12-INTEGRATION"],
            "request": {"operation": "get_portfolio", "scope": "owner", "view": "drop_table"},
            "expected_http_status": 400,
            "response": invalid_view_error,
        },
        {
            "vector_id": "VEC-READ-SYSTEM-OVERVIEW-OWNER",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_system_overview", "scope": "owner"},
            "expected_http_status": 200,
            "response": svc.get_system_overview("owner"),
        },
        {
            "vector_id": "VEC-READ-SYSTEM-WORKLOG-AND-COMMITS",
            "consumer_tracks": ["Tulip/UX-003"],
            "request": {"operation": "get_commits", "scope": "assistant", "days": 90, "fmt": "json"},
            "expected_http_status": 200,
            "response": svc.get_commits("assistant", days=90, fmt="json"),
        },
        {
            "vector_id": "VEC-READ-SYSTEM-MACHINES-7-FLOWERS",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_machines_and_repos", "scope": "owner"},
            "expected_http_status": 200,
            "response": svc.get_machines_and_repos("owner"),
        },
        {
            "vector_id": "VEC-READ-SYSTEM-UNAVAILABLE-SENTINEL-MNEMOS",
            "consumer_tracks": ["Tulip/UX-003"],
            "request": {"operation": "get_sentinel_and_mnemos", "scope": "owner", "mode": "unavailable"},
            "expected_http_status": 200,
            "response": {
                "sentinel": svc_unavail.get_sentinel("owner"),
                "mnemos": svc_unavail.get_mnemos("owner"),
            },
        },
        {
            "vector_id": "VEC-READ-MCP-RECONCILE-14-VS-6-OWNER",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {"operation": "get_mcp_reconciliation", "scope": "owner"},
            "expected_http_status": 200,
            "response": svc.get_mcp_reconciliation("owner"),
        },
        {
            "vector_id": "VEC-READ-MCP-RECONCILE-AINM3-AND-421-CONFLICT",
            "consumer_tracks": ["Poppy/W12-INTEGRATION", "Tulip/UX-003"],
            "request": {
                "operation": "get_mcp_reconciliation",
                "scope": "owner",
                "include_unevidenced_ainm3": True,
                "include_mcp_conflict": True,
            },
            "expected_http_status": 200,
            "response": svc_ainm3_conflict.get_mcp_reconciliation("owner"),
        },
    ]

    bundle = {
        "schema_version": "rialu-portfolio-read-conformance/1.0",
        "contract_versions": {
            "portfolio": OPS_CONTRACT_VERSION,
            "system": SYSTEM_CONTRACT_VERSION,
            "mcp": MCP_RECONCILE_CONTRACT_VERSION,
        },
        "pinned_evidence_refs": dict(PINNED_EVIDENCE_REFS),
        "synthetic_only": True,
        "live_data_connected": False,
        "vector_count": len(vectors),
        "vectors": vectors,
    }
    bundle["bundle_sha256"] = payload_sha256(bundle)
    return bundle


def _capture_error(fn: Any) -> dict[str, Any]:
    try:
        fn()
    except (PortfolioAccessDeniedError, PortfolioValidationError) as exc:
        return {
            "error_type": type(exc).__name__,
            "http_status": exc.http_status,
            "detail": str(exc),
        }
    raise AssertionError("Expected error was not raised.")
