"""
tests/portfolio_read/test_system_read_models.py — G1 & G3 tests for all 8
System parity read-model domains (worklog/commits, census, deployments,
machines/repos, Sentinel, budget/usage/spend, Mnemos, unified overview).
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from v2_portfolio_read.contracts import (
    SYSTEM_CONTRACT_VERSION,
    PortfolioAccessDeniedError,
    PortfolioValidationError,
)
from v2_portfolio_read.service import PortfolioReadService


def test_worklog_and_commits_series_reconciliation_and_scope_isolation(tmp_path: Path):
    svc = PortfolioReadService.from_disposable_sqlite(tmp_path / "sys_v1.db")

    wl_owner = svc.get_worklog("owner")
    wl_asst = svc.get_worklog("assistant")
    assert wl_owner["contract_version"] == SYSTEM_CONTRACT_VERSION
    # Canary worklog entry (30 min on 2027-01-02) included for owner, excluded for assistant
    assert wl_owner["stats"]["minutes_this_week"] == wl_asst["stats"]["minutes_this_week"] + 30
    assert wl_owner["stats"]["total_scoped_entries"] == 7
    assert wl_asst["stats"]["total_scoped_entries"] == 6
    assert all(e["project_uid"] != "prj_canary_governance" for e in wl_asst["entries"])

    # Global commits series excludes canary commits for assistant
    c_owner = svc.get_commits("owner", days=90, fmt="json")
    c_asst = svc.get_commits("assistant", days=90, fmt="json")
    # Owner: 2 (aire) + 3 (fleet 01-02) + 1 (fleet 12-31) + 1 (canary) + 1 (notebook 12-28) = 8
    # (retired-compiler commit is on 2026-04-20, outside 90d window)
    assert c_owner["total_commits"] == 8
    assert c_asst["total_commits"] == 7

    # Per-project commit CSV export works for in-scope project and denies canary (403)
    c_csv = svc.get_commits("assistant", days=90, project_uid="prj_fleet_control", fmt="csv")
    assert c_csv["total_commits"] == 4
    rows = list(csv.DictReader(io.StringIO(c_csv["csv_content"])))
    assert len(rows) == 2

    with pytest.raises(PortfolioAccessDeniedError) as exc:
        svc.get_commits("assistant", days=90, project_uid="prj_canary_governance")
    assert exc.value.http_status == 403

    wl_csv = svc.export_worklog_csv("viewer", days=365)
    assert "canary" not in wl_csv["csv_content"].lower()
    assert "internal-notebook" not in wl_csv["csv_content"].lower()


def test_projects_census_preserves_started_at_provenance_and_unknowns():
    svc = PortfolioReadService()
    census = svc.get_projects_census("owner")
    assert census["total_scoped_projects"] == 8
    # prj_suspended_relay has started_at=None -> explicitly counted as unknown!
    assert census["unknown_started_at_count"] == 1
    assert census["matched_with_started_at"] == 7
    assert census["by_started_at_source"]["rian"] == 5
    assert census["by_started_at_source"]["manual"] == 1
    assert census["by_started_at_source"]["github"] == 1
    assert census["by_started_at_source"]["unknown"] == 1

    census_2025 = svc.get_projects_census("owner", year=2025)
    assert {p["project_uid"] for p in census_2025["projects"]} == {
        "prj_aire_core",
        "prj_retired_compiler",
    }


def test_deployments_distinguish_fresh_stale_and_empty_history():
    svc = PortfolioReadService()
    deps_owner = svc.get_deployments("owner")
    deps_asst = svc.get_deployments("assistant")

    assert deps_owner["summary"]["total_deployments"] == 4
    assert deps_asst["summary"]["total_deployments"] == 3  # canary deployment excluded
    assert deps_owner["summary"]["history_rows_count"] == 0
    assert "deploy_history" in deps_owner["known_v1_diagnostic"]

    by_svc = {d["service_name"]: d for d in deps_asst["deployments"]}
    assert by_svc["fleet-control-synth"]["freshness"] == "fresh"
    assert by_svc["fleet-control-synth"]["observed_status"] == "started"
    # Stale deployment cache reconciles observed_status to "unknown" while keeping last_cached_status
    assert by_svc["suspended-relay-synth"]["freshness"] == "stale"
    assert by_svc["suspended-relay-synth"]["observed_status"] == "unknown"
    assert by_svc["suspended-relay-synth"]["last_cached_status"] == "sleeping"
    assert by_svc["suspended-relay-synth"]["stale_note"] is not None


def test_machines_and_repos_preserve_firstlight_7_flowers_lily_max_and_lava_unknown():
    svc = PortfolioReadService()
    res = svc.get_machines_and_repos("assistant")

    assert res["fleet_summary"]["canonical_host_count"] == 7
    assert res["fleet_summary"]["policy_excluded_hosts"] == 1
    assert res["fleet_summary"]["quota_inferred_from_cpu_load"] is False

    by_host = {m["hostname"]: m for m in res["machines"]}
    assert set(by_host) == {"daisy", "iris", "rose", "lava", "lily", "poppy", "tulip"}

    # Lily: 2 dissimilar GPUs (88% and 0%) -> gpu_pct MUST be max (88.0), NEVER mean (44.0)
    lily = by_host["lily"]
    assert lily["freshness"] == "fresh"
    assert len(lily["telemetry"]["gpus"]) == 2
    assert lily["telemetry"]["gpu_pct"] == 88.0
    assert lily["telemetry"]["gpu_aggregation"] == "max_across_cards"

    # Lava: stale by design -> NOT an incident; live telemetry MUST be None (unknown), NOT 0!
    lava = by_host["lava"]
    assert lava["freshness"] == "stale"
    assert lava["intermittent_by_design"] is True
    assert lava["incident_flagged"] is False
    assert lava["telemetry"]["cpu_pct"] is None
    assert lava["telemetry"]["ram_pct"] is None
    assert lava["telemetry"]["load_1m"] is None
    assert lava["telemetry"]["cpu"]["temp_c"] is None
    assert lava["telemetry"]["last_known_snapshot"]["cpu_pct"] == 14.0

    # Rose: policy excluded, WSL2 null thermal sensor
    rose = by_host["rose"]
    assert rose["policy_excluded"] is True
    assert rose["telemetry"]["cpu"]["temp_c"] is None
    assert rose["telemetry"]["load_1m"] is None

    # Tulip: absent heartbeat -> telemetry None (unknown), never 0
    tulip = by_host["tulip"]
    assert tulip["freshness"] == "absent"
    assert tulip["observed_at"] is None
    assert tulip["telemetry"]["cpu_pct"] is None

    # Private canary repo hidden from assistant; untracked sandbox visible
    repo_names = {r["name"] for r in res["github_repos"]["repos"]}
    assert "canary-governance" not in repo_names
    assert "untracked-sandbox" in repo_names
    assert res["github_repos"]["untracked_active_count"] == 1


def test_sentinel_and_mnemos_distinguish_unavailable_from_zero_and_enforce_scope():
    svc = PortfolioReadService()

    # Available Sentinel: owner sees raw synthetic TEST-NET IP + canary event; assistant gets redacted IPs & no canary
    s_owner = svc.get_sentinel("owner", export_csv=True)
    s_asst = svc.get_sentinel("assistant", export_csv=True)
    assert s_owner["availability"] == "available"
    assert s_owner["ip_redacted"] is False
    assert len(s_owner["events"]) == 2
    assert s_asst["ip_redacted"] is True
    assert len(s_asst["events"]) == 1
    assert s_asst["events"][0]["ip"].endswith(".xxx")
    assert "canary" not in s_asst["csv_content"].lower()

    # Available Mnemos: scoped search hides canary doc from assistant & viewer
    m_owner = svc.get_mnemos("owner", query="canary")
    m_asst = svc.get_mnemos("assistant", query="canary")
    assert m_owner["search"]["count"] == 1
    assert m_asst["search"]["count"] == 0

    # Unavailable Sentinel & Mnemos: MUST report None (unknown), NEVER 0!
    svc_unavail = PortfolioReadService(sentinel_mode="unavailable", mnemos_mode="unavailable")
    su = svc_unavail.get_sentinel("owner")
    mu = svc_unavail.get_mnemos("owner", query="portfolio")
    assert su["availability"] == "unavailable"
    assert su["stats"] is None
    assert su["blocklist_count"] is None
    assert mu["availability"] == "unavailable"
    assert mu["stats"] is None
    assert mu["total_documents"] is None
    assert mu["search"]["count"] is None


def test_budget_usage_and_suim_spend_reconciliation_and_scope_redaction():
    svc = PortfolioReadService()
    b_owner = svc.get_budget_and_usage("owner", export_kind="budget_csv")
    b_asst = svc.get_budget_and_usage("assistant", export_kind="usage_csv")

    # Monthly platform EUR: 12.50 (monthly) + 60.00/12 (annual) = 17.50 EUR (inactive 10.00 excluded)
    assert b_owner["budget_summary"]["monthly_platform_eur"] == 17.50
    # Owner API usage: 6.40 (aire) + 3.10 (canary) + 0.90 (unattributed) = 10.40 EUR
    assert b_owner["budget_summary"]["api_window_eur"] == 10.40
    # Assistant API usage excludes canary (3.10) -> 7.30 EUR
    assert b_asst["budget_summary"]["api_window_eur"] == 7.30
    assert b_owner["api_registry"][0]["auth_key_ref"] == "taisce://synth/anthropic-main"
    assert b_asst["api_registry"][0]["auth_key_ref"] == "redacted_ref"
    assert "redacted_key_name" in b_asst["csv_content"]

    # Suim spend: aire-core-synth 3.20 USD/hr > 2.50 limit -> over_budget=True; canary hidden from assistant
    spend_owner = {p["project_slug"]: p for p in b_owner["suim_spend"]["projects"]}
    spend_asst = {p["project_slug"]: p for p in b_asst["suim_spend"]["projects"]}
    assert spend_owner["aire-core-synth"]["over_budget"] is True
    assert spend_owner["fleet-control-synth"]["over_budget"] is False
    assert "canary-governance-synth" in spend_owner
    assert "canary-governance-synth" not in spend_asst
    assert None in spend_asst  # Unattributed bucket stays visible


def test_system_overview_integrates_all_eight_tabs():
    svc = PortfolioReadService()
    ov = svc.get_system_overview("owner")
    tabs = ov["system_tabs"]
    assert set(tabs) == {
        "projects_portfolio",
        "worklog",
        "machines_and_repos",
        "deployments",
        "sentinel",
        "budget_and_usage",
        "mnemos",
        "mcp",
    }
    assert tabs["projects_portfolio"]["register_projects_total"] == 8
    assert tabs["mcp"]["manifest_server_count"] == 14
    assert tabs["mcp"]["legacy_static_count"] == 6
    assert tabs["mcp"]["missing_from_legacy_count"] == 8

    with pytest.raises(PortfolioValidationError):
        svc.get_budget_and_usage("owner", export_kind="raw_secrets")
