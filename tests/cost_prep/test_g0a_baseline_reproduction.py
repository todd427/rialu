"""
tests/cost_prep/test_g0a_baseline_reproduction.py — Green G0a baseline defect
reproduction suite.

Every test in this module reproduces and pins the EXACT CURRENT BEFORE-STATE
of DEF-COST-01..08 (plus DEF-COST-08b) and DEF-DB-01 against the unmodified
canonical baseline using strictly network-free synthetic replay fixtures.

These tests PASS today because they assert the reproduced baseline defect
behaviour. Target post-fix invariants live separately in
tests/cost_prep/desired_invariants_red.py (which FAIL RED on this baseline).
"""

from __future__ import annotations

import asyncio
import csv
import io
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import poller
import routers.usage as usage_router
from db import db, init_db
from main import app
from tests.cost_prep.replay_harness import (
    REPO_ROOT,
    build_dynamic_anthropic_csv,
    inspect_load_budget_js,
    load_json_fixture,
    offline_poller_replay,
    simulate_budget_cards_from_index_html,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _init_isolated_db():
    init_db()


def _get_budget_row(platform: str, service_name: str) -> dict | None:
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM budget WHERE platform = ? AND service_name = ?",
            (platform, service_name),
        ).fetchone()
    return dict(row) if row else None


def test_offline_replay_guard_blocks_unexpected_live_urls(monkeypatch):
    """Prove the replay harness fails closed on any unmocked external host."""
    with offline_poller_replay(monkeypatch):
        async def _attempt():
            async with poller.httpx.AsyncClient(timeout=5) as http_client:
                await http_client.get("https://example.invalid/live-billing")

        with pytest.raises(RuntimeError, match="OFFLINE REPLAY GUARD"):
            asyncio.run(_attempt())


def test_repro_def_cost_01_suspended_and_dead_apps_zeroed_before_volume_poll(monkeypatch):
    """
    DEF-COST-01 (poller.py:262-266): suspended and dead apps are written as
    cost_gbp=0 and skipped with `continue` BEFORE /volumes is ever queried,
    silently hiding persistent volume ($7.50, $3.00) and IPv4 ($2.00) charges.
    """
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-01-SUSPENDED-VOLUME"]
    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ) as trace:
        asyncio.run(poller.poll_fly_billing())

    assert trace.called_volumes_for("synth-archive") is False
    assert trace.called_volumes_for("synth-legacy") is False

    arch = _get_budget_row("fly.io", "synth-archive")
    leg = _get_budget_row("fly.io", "synth-legacy")
    assert arch is not None and arch["cost_gbp"] == 0.0
    assert arch["notes"] == "suspended — volume costs only"
    assert leg is not None and leg["cost_gbp"] == 0.0


def test_repro_def_cost_02_stopped_and_partial_machines_billed_full_month(monkeypatch):
    """
    DEF-COST-02 (poller.py:280-290): poll_fly_billing ignores machine `state`
    ('stopped') and observed uptime fraction, charging 100% full-month compute
    for every machine ($94.80/mo for a stopped performance-2x/4096MB machine).
    """
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-02-RUNTIME-STATES"]
    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    row = _get_budget_row("fly.io", "synth-worker")
    assert row is not None
    # Started shared ($2.58) + stopped perf ($94.80) + partial shared ($5.16) = $102.54 * 0.92 = 94.34
    assert row["cost_gbp"] == scen["expected_baseline_buggy"]["cost_gbp_written"] == 94.34
    assert "$102.54/mo" in (row["notes"] or "")


def test_repro_def_cost_03_fixed_pricing_and_undated_fx_no_regional_provenance(monkeypatch):
    """
    DEF-COST-03 (poller.py:233-241,305): hardcoded March 2026 rates and undated
    USD_TO_EUR=0.92 produce identical costs for `iad` vs `gru` with zero
    regional pricing, FX date/source, or staleness metadata.
    """
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-03-REGIONAL-DATED-FX"]
    assert poller.USD_TO_EUR == 0.92
    assert usage_router.USD_TO_EUR == 0.92

    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    iad = _get_budget_row("fly.io", "synth-iad")
    gru = _get_budget_row("fly.io", "synth-gru")
    assert iad is not None and gru is not None
    assert iad["cost_gbp"] == gru["cost_gbp"] == 43.61
    # Budget table schema has no native currency, region, fx_rate, fx_date, or stale flag
    for absent_col in ("currency", "native_amount", "fx_rate", "fx_date", "region", "price_date"):
        assert absent_col not in iad


def test_repro_def_cost_04_mixed_gbp_and_eur_summed_raw_as_eur(monkeypatch):
    """
    DEF-COST-04 (db.py:98, poller.py:305, routers/budget.py:76-95, routers/export.py:73):
    genuine GBP domain rows (5.09 GBP/yr) and EUR-converted Fly estimates (2.37 EUR/mo)
    share budget.cost_gbp and are summed raw without currency conversion into
    monthly_platform_eur and exported as cost_eur.
    """
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-04-LEGACY-GBP-EUR"]
    dom = scen["seeded_gbp_domain"]
    resp = client.post("/api/budget", json={
        "platform": dom["platform"],
        "service_name": dom["service_name"],
        "cost_gbp": dom["cost_gbp"],
        "period": dom["period"],
        "notes": dom["notes"],
    })
    assert resp.status_code == 201

    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    fly_row = _get_budget_row("fly.io", "synth-fly-eur")
    assert fly_row is not None and fly_row["cost_gbp"] == 2.37

    # 2.37 (EUR stored in cost_gbp) + 5.09/12 (GBP stored in cost_gbp) = 2.794166... -> 2.79
    summary = client.get("/api/budget/summary").json()
    assert summary["monthly_platform_eur"] == scen["expected_baseline_buggy"]["mixed_raw_monthly_platform_eur"] == 2.79
    assert summary["monthly_platform_eur"] != scen["expected_baseline_buggy"]["true_eur_at_1_18_gbp_eur"]

    # Export aliases cost_gbp directly as cost_eur with no currency column
    csv_resp = client.get("/api/export/budget.csv")
    rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert "currency" not in rows[0]
    dom_csv = next(r for r in rows if r["platform"] == "domains")
    assert dom_csv["cost_eur"] == "5.09"  # Raw GBP silently relabelled as EUR


def test_repro_def_cost_05_upsert_overwrites_history_and_reactivates_inactive(monkeypatch):
    """
    DEF-COST-05 (poller.py:315-330): _upsert_budget updates the single row in place,
    destroying the previous estimate and forcing active=1 on manually deactivated rows.
    """
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-05-HISTORY-OVERWRITE"]
    p1 = scen["poll_t1"]
    p2 = scen["poll_t2"]

    with offline_poller_replay(
        monkeypatch,
        fly_apps=p1["graphql_apps"],
        machines_by_app=p1["machines_by_app"],
        volumes_by_app=p1["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    row_t1 = _get_budget_row("fly.io", "synth-scaling")
    assert row_t1 is not None and row_t1["cost_gbp"] == 2.37

    # Operator manually deactivates synth-deactivated
    deact = _get_budget_row("fly.io", "synth-deactivated")
    assert deact is not None
    upd = client.put(f"/api/budget/{deact['id']}", json={"active": False})
    assert upd.status_code == 200 and upd.json()["active"] == 0

    with offline_poller_replay(
        monkeypatch,
        fly_apps=p2["graphql_apps"],
        machines_by_app=p2["machines_by_app"],
        volumes_by_app=p2["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    with db() as conn:
        scaling_rows = conn.execute(
            "SELECT * FROM budget WHERE platform = 'fly.io' AND service_name = 'synth-scaling'"
        ).fetchall()
    # Prior estimate (2.37) is gone forever; only one overwritten row exists
    assert len(scaling_rows) == 1
    assert scaling_rows[0]["cost_gbp"] == 174.43
    assert scaling_rows[0]["id"] == row_t1["id"]

    # Manually deactivated row silently flipped back to active=1
    deact_after = _get_budget_row("fly.io", "synth-deactivated")
    assert deact_after is not None and deact_after["active"] == 1


def test_repro_def_cost_06_failed_machine_and_volume_polls_silent_degradation(monkeypatch):
    """
    DEF-COST-06 (poller.py:269-303; routers/budget.py:98-101):
      - HTTP 500 on /machines silently leaves stale estimate unchanged and omits new app.
      - HTTP 503 on /volumes silently overwrites compute+volume (16.17) with compute-only (2.37).
      - POST /api/budget/refresh still returns 200 {"status": "ok"} with zero coverage metadata.
    """
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-06-INCOMPLETE-POLLS"]
    init_p = scen["initial_complete_poll"]
    deg_p = scen["degraded_poll"]

    with offline_poller_replay(
        monkeypatch,
        fly_apps=init_p["graphql_apps"],
        machines_by_app=init_p["machines_by_app"],
        volumes_by_app=init_p["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    assert _get_budget_row("fly.io", "synth-stale-api")["cost_gbp"] == 4.75
    assert _get_budget_row("fly.io", "synth-vol-drop")["cost_gbp"] == 16.17

    with offline_poller_replay(
        monkeypatch,
        fly_apps=deg_p["graphql_apps"],
        machines_by_app=deg_p["machines_by_app"],
        volumes_by_app=deg_p["volumes_by_app"],
        machines_status_by_app=deg_p["machines_status_by_app"],
        volumes_status_by_app=deg_p["volumes_status_by_app"],
    ):
        resp = client.post("/api/budget/refresh")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "message": "Billing refreshed"}
    assert "coverage" not in resp.json()
    assert "errors" not in resp.json()

    # Stale app untouched with no staleness marker
    stale_after = _get_budget_row("fly.io", "synth-stale-api")
    assert stale_after["cost_gbp"] == 4.75
    assert "stale" not in (stale_after["notes"] or "").lower()

    # Volume-poll failure silently dropped $15.00 volume, overwriting 16.17 -> 2.37
    vol_drop_after = _get_budget_row("fly.io", "synth-vol-drop")
    assert vol_drop_after["cost_gbp"] == 2.37
    assert "partial" not in (vol_drop_after["notes"] or "").lower()

    # Failed new app silently absent
    assert _get_budget_row("fly.io", "synth-new-500") is None


def test_repro_def_cost_07_anthropic_usage_writes_eur_into_cost_usd():
    """
    DEF-COST-07 (routers/usage.py:25-40,81,126,144,161; routers/export.py:86):
    _estimate_cost() multiplies USD by 0.92 and writes EUR into anthropic_usage.cost_usd,
    exposing EUR under JSON/CSV key `cost_usd` while project_spend.cost_usd stores USD.
    """
    # 1M sonnet input ($3.00) + 200k sonnet output ($3.00) + 50 searches ($0.50) = $6.50 USD
    direct_est = usage_router._estimate_cost({
        "model": "claude-sonnet-4-6",
        "input_tokens": 1_000_000,
        "output_tokens": 200_000,
        "web_searches": 50,
    })
    assert direct_est == round(6.50 * 0.92, 4) == 5.98  # EUR stored where USD is documented

    csv_text = build_dynamic_anthropic_csv()
    resp = client.post(
        "/api/usage/import",
        files={"file": ("usage.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200 and resp.json()["rows_imported"] == 2

    # Sonnet ($6.50 USD -> 5.98 EUR) + Haiku ($0.80 USD -> 0.736 EUR) = $7.30 USD -> 6.716 EUR
    by_model = {r["model"]: r for r in client.get("/api/usage/by-model?days=30").json()}
    assert round(by_model["claude-sonnet-4-6"]["cost_usd"], 4) == 5.98
    assert round(by_model["claude-haiku-4-5-20251001"]["cost_usd"], 4) == 0.736

    summary = client.get("/api/usage/summary").json()
    assert summary["month_cost_eur"] == 6.72  # Reads SUM(cost_usd) directly as EUR

    export_rows = list(csv.DictReader(io.StringIO(client.get("/api/export/usage.csv").text)))
    sonnet_csv = next(r for r in export_rows if r["model"] == "claude-sonnet-4-6")
    assert float(sonnet_csv["cost_usd"]) == 5.98

    # Contrast: Suim project_spend.cost_usd stores true USD verbatim
    suim_resp = client.post("/api/spend", json={
        "rollup_key": "synth-alpha|2026-12-30T00:00:00+00:00|2026-12-30T01:00:00+00:00",
        "project_id": "synth-alpha",
        "window_start": "2026-12-30T00:00:00+00:00",
        "window_end": "2026-12-30T01:00:00+00:00",
        "cost_usd": 6.50,
        "input_tokens": 1_000_000,
        "output_tokens": 200_000,
    })
    assert suim_resp.status_code == 200
    recent = client.get("/api/spend/recent").json()
    assert recent[0]["cost_usd"] == 6.50


def test_repro_def_cost_08_budget_ui_cards_do_not_sum_to_total_all_in():
    """
    DEF-COST-08 (static/index.html:1794-1812):
      - b-api is overwritten with uSummary.month_cost_eur while b-total stays summary.total_eur
        (computed from api_usage), so visible summary cards do not sum to Total all-in.
      - DEF-COST-08b: b-fly/b-rail/b-cf do not divide annual rows by 12 and omit non-listed
        active platforms (e.g. domains) that ARE included in summary.total_eur.
    """
    js_info = inspect_load_budget_js()
    assert js_info["overwrites_b_api_without_updating_b_total"] is True
    assert js_info["uses_annual_division_in_cards"] is False

    # Seed platform costs: Fly €10.00/mo, Railway €5.00/mo, Domains €12.00/yr (€1.00/mo)
    client.post("/api/budget", json={
        "platform": "fly.io", "service_name": "synth-api", "cost_gbp": 10.0, "period": "monthly"
    })
    client.post("/api/budget", json={
        "platform": "railway", "service_name": "synth-web", "cost_gbp": 5.0, "period": "monthly"
    })
    client.post("/api/budget", json={
        "platform": "domains", "service_name": "synth.example", "cost_gbp": 12.0, "period": "annual"
    })

    # Import Anthropic CSV (€6.72 current month); api_usage table remains empty (€0.00)
    csv_text = build_dynamic_anthropic_csv()
    client.post(
        "/api/usage/import",
        files={"file": ("usage.csv", csv_text.encode("utf-8"), "text/csv")},
    )

    summary = client.get("/api/budget/summary").json()
    budget_rows = client.get("/api/budget").json()
    usage_summary = client.get("/api/usage/summary").json()

    cards = simulate_budget_cards_from_index_html(
        summary=summary, budget_rows=budget_rows, usage_summary=usage_summary
    )
    # Visible cards: Fly €10 + Railway €5 + CF €0 + Anthropic €6.72 = €21.72
    # Total all-in: €10 + €5 + €1 (annual domain/12) + €0 (api_usage) = €16.00
    assert cards["b_fly"] == 10.0
    assert cards["b_rail"] == 5.0
    assert cards["b_api"] == 6.72
    assert cards["b_total"] == 16.0
    assert cards["visible_component_sum"] == 21.72
    assert cards["mismatch_eur"] == 5.72


def test_repro_def_db_01_deploy_history_has_zero_writers_during_polls(monkeypatch):
    """
    DEF-DB-01 (db.py:162, routers/deployments.py:22, poller.py:34-226):
    deploy_history has zero INSERT writers anywhere in source; replaying two
    distinct Fly releases and two Railway deployments populates deployments_cache
    while deploy_history remains completely empty.
    """
    # Static source verification across all tracked runtime Python files
    insert_matches = []
    for py_path in sorted(REPO_ROOT.rglob("*.py")):
        if "tests" in py_path.parts or ".git" in py_path.parts:
            continue
        text = py_path.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+deploy_history", text, re.IGNORECASE):
            insert_matches.append(str(py_path.relative_to(REPO_ROOT)))
    assert insert_matches == []

    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-DB-01-DEPLOY-HISTORY"]

    with offline_poller_replay(
        monkeypatch, fly_apps=scen["fly_poll_1"], railway_projects=scen["railway_poll_1"]
    ):
        asyncio.run(poller.poll_flyio())
        asyncio.run(poller.poll_railway())

    with offline_poller_replay(
        monkeypatch, fly_apps=scen["fly_poll_2"], railway_projects=scen["railway_poll_2"]
    ):
        asyncio.run(poller.poll_flyio())
        asyncio.run(poller.poll_railway())

    deployments = client.get("/api/deployments").json()
    names = {d["service_name"]: d for d in deployments}
    assert "synth-api" in names and names["synth-api"]["last_commit_message"] == "Deploy release v13"
    assert "synth-rail-web" in names and names["synth-rail-web"]["last_commit_hash"] == "def2222"

    # deploy_history remains empty despite 4 polled deployments across 2 platforms
    history = client.get("/api/deployments/history").json()
    assert history == []
