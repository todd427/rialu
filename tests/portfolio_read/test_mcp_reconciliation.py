"""
tests/portfolio_read/test_mcp_reconciliation.py — G2 & G3 tests for Foxxe-MCP
14-entry manifest vs 6-entry legacy static list reconciliation, Ainm alias vs
deployment separation, local Timire vs cloud Fly, and zero-inference health.
"""

from __future__ import annotations

import copy

import pytest

from v2_portfolio_read.contracts import (
    MCP_RECONCILE_CONTRACT_VERSION,
    PortfolioValidationError,
    resolve_read_scope,
)
from v2_portfolio_read.fixtures import DEFAULT_AS_OF_UTC, build_synthetic_fixture_bundle
from v2_portfolio_read.mcp_reconciler import McpFleetReconciler
from v2_portfolio_read.service import PortfolioReadService


def test_reconciles_14_manifest_entries_against_6_legacy_static_entries():
    svc = PortfolioReadService()
    res = svc.get_mcp_reconciliation("owner")

    assert res["contract_version"] == MCP_RECONCILE_CONTRACT_VERSION
    assert res["sources"]["live_probes_executed"] == 0
    assert res["sources"]["health_inferred_from_registration"] is False
    assert res["sources"]["foxxe_mcp_modified"] is False
    assert res["sources"]["v1_routers_modified"] is False

    summary = res["reconciliation_summary"]
    assert summary["manifest_server_count"] == 14
    assert summary["legacy_static_count"] == 6
    assert summary["matched_in_both_count"] == 6
    assert summary["missing_from_legacy_count"] == 8
    assert set(summary["missing_from_legacy_servers"]) == {
        "ainm",
        "tomhas",
        "taithi",
        "fiosru",
        "taisce",
        "timire",
        "testy",
        "testy-auth",
    }
    assert summary["manifest_cloud_fly_count"] == 13
    assert summary["manifest_local_mesh_count"] == 1
    assert summary["extra_evidenced_trial_deployments_count"] == 1  # ainm-trial Sprite
    assert summary["total_distinct_deployments"] == 15

    # Proposed changes are strictly non-applied proposals
    assert len(res["proposed_changes"]) >= 10  # 8 missing + rialu vault desc + eric host drift
    assert all(ch["applied"] is False for ch in res["proposed_changes"])
    assert len(res["missing_live_read_permissions"]) == 4


def test_ainm_aliases_separated_from_deployments_and_ainm3_not_guessed_as_deployment():
    # Default: only evidenced aliases (ainm, ainm-ay)
    res_base = PortfolioReadService().get_mcp_reconciliation("owner")
    servers_base = {s["server_id"]: s for s in res_base["servers"]}
    ainm_base = servers_base["ainm"]
    assert ainm_base["in_foxxe_manifest"] is True
    assert ainm_base["in_legacy_static_list"] is False
    assert ainm_base["deployment_count"] == 2
    assert {d["deployment_id"] for d in ainm_base["deployments"]} == {
        "dep_fly_ainm-foxxelabs",
        "dep_sprite_ainm-trial",
    }
    assert ainm_base["evidenced_client_alias_count"] == 2
    assert ainm_base["unevidenced_client_alias_count"] == 0
    assert all(a["counted_as_deployment"] is False for a in ainm_base["client_aliases"])

    # With unevidenced ainm3 candidate: MUST NOT become a 3rd deployment!
    res_ainm3 = PortfolioReadService(include_unevidenced_ainm3=True).get_mcp_reconciliation("owner")
    ainm_3 = {s["server_id"]: s for s in res_ainm3["servers"]}["ainm"]
    assert ainm_3["deployment_count"] == 2  # Still 2 deployments, NOT 3!
    assert ainm_3["evidenced_client_alias_count"] == 2
    assert ainm_3["unevidenced_client_alias_count"] == 1

    by_alias = {a["alias_name"]: a for a in ainm_3["client_aliases"]}
    assert by_alias["ainm"]["deployment_id"] == "dep_fly_ainm-foxxelabs"
    assert by_alias["ainm-ay"]["deployment_id"] == "dep_sprite_ainm-trial"
    assert by_alias["ainm3"]["evidence_status"] == "unevidenced"
    assert by_alias["ainm3"]["deployment_id"] is None
    assert "unevidenced_client_alias" in by_alias["ainm3"]["conflict_flags"]


def test_never_infers_health_from_registration_and_separates_liveness_from_auth_probe():
    res = PortfolioReadService().get_mcp_reconciliation("owner")
    by_sid = {s["server_id"]: s for s in res["servers"]}

    # Unprobed manifest servers MUST report unknown/unprobed, never ok!
    for unprobed_sid in ("tomhas", "taithi", "fiosru", "taisce", "testy", "testy-auth", "eric"):
        obs = by_sid[unprobed_sid]["primary_observation"]
        assert obs["health"] == "unknown", f"{unprobed_sid} must not infer health from registration"
        assert obs["authenticated_tool_call"] == "unknown"
        assert obs["freshness"] == "unprobed"
        assert obs["observed_at"] is None
        assert obs["age_seconds"] is None

    # Local Timire systemd server on Daisy: unprobeable_from_cloud, local_mesh_systemd
    timire = by_sid["timire"]
    assert timire["manifest"]["app"] == ""
    assert timire["manifest"]["transport_locality"] == "local_mesh_systemd"
    assert timire["primary_observation"]["freshness"] == "unprobeable_from_cloud"
    assert timire["primary_observation"]["health"] == "unknown"

    # Stale persisted observation (sentinel) reconciles overall health to "unknown"
    sentinel_obs = by_sid["sentinel"]["primary_observation"]
    assert sentinel_obs["freshness"] == "stale"
    assert sentinel_obs["health"] == "unknown"
    assert sentinel_obs["age_seconds"] > 86400

    # Liveness green + authenticated tool call unverified (flyer) is NOT verified_ok
    flyer_obs = by_sid["flyer"]["primary_observation"]
    assert flyer_obs["liveness_health"] == "ok"
    assert flyer_obs["authenticated_tool_call"] == "unverified"
    assert flyer_obs["health"] == "liveness_only_unverified"

    # Conflict scenario: liveness ok + auth tool call failed 421 + version drift
    res_conflict = PortfolioReadService(include_mcp_conflict=True).get_mcp_reconciliation("owner")
    ainm_dep = next(
        d for d in res_conflict["deployments"] if d["deployment_id"] == "dep_fly_ainm-foxxelabs"
    )
    assert ainm_dep["observation"]["liveness_health"] == "ok"
    assert ainm_dep["observation"]["authenticated_tool_call"] == "failed_http_421"
    assert ainm_dep["observation"]["health"] == "degraded_auth_failed"
    conflict_kinds = {c["kind"] for c in ainm_dep["conflicts"]}
    assert "liveness_vs_authenticated_mcp_divergence" in conflict_kinds
    assert "manifest_vs_observed_version_drift" in conflict_kinds


def test_partial_conflicting_inventory_and_malformed_manifest_rejected():
    bundle = build_synthetic_fixture_bundle()
    mcp_src = copy.deepcopy(bundle["mcp_sources"])
    # Add an orphan static entry not in manifest and duplicate alias conflicting target
    mcp_src["legacy_static_servers"].append({
        "name": "ghost-mcp",
        "url": "https://ghost.synth.invalid",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "Orphan static entry",
    })
    mcp_src["client_aliases"].append({
        "alias_id": "alias_claude_ainm_conflict",
        "alias_name": "ainm",
        "client_surface": "claude.ai",
        "server_id": "ainm",
        "deployment_id": "dep_sprite_ainm-trial",
        "evidence_source": "synthetic_conflict_doc",
        "evidence_status": "evidenced",
    })
    rec = McpFleetReconciler(
        manifest_toml=mcp_src["manifest_toml"],
        manifest_commit=mcp_src["manifest_commit"],
        legacy_static_servers=mcp_src["legacy_static_servers"],
        legacy_static_commit=mcp_src["legacy_static_commit"],
        extra_deployments=mcp_src["extra_deployments"],
        client_aliases=mcp_src["client_aliases"],
        persisted_observations=mcp_src["persisted_observations"],
        as_of_utc=DEFAULT_AS_OF_UTC,
    )
    out = rec.reconcile(resolve_read_scope("owner"))
    assert out["reconciliation_summary"]["legacy_only_orphan_count"] == 1
    assert out["reconciliation_summary"]["legacy_only_orphans"] == ["ghost-mcp"]
    kinds = {c["kind"] for c in out["conflicts"]}
    assert "legacy_entry_not_in_manifest" in kinds
    assert "duplicate_alias_conflicting_deployment" in kinds

    # Malformed TOML fails cleanly
    with pytest.raises(PortfolioValidationError):
        McpFleetReconciler(
            manifest_toml="[[server]\nname = broken",
            manifest_commit="3e69120",
            legacy_static_servers=[],
            legacy_static_commit="8ca353f",
            extra_deployments=[],
            client_aliases=[],
            persisted_observations=[],
            as_of_utc=DEFAULT_AS_OF_UTC,
        )
