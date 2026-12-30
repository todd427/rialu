"""
tests/cost_prep/desired_invariants_red.py — Frozen RED desired-invariant suite
for RIALU-COST-001 (DEF-COST-01..08 and DEF-DB-01).

IMPORTANT:
  - This file is intentionally NOT named `test_*.py` so `pytest tests/` keeps
    the green regression suite clean without xfail/skip suppression or weakened
    assertions.
  - Run explicitly to observe the frozen RED target expectations against the
    unmodified baseline:
        RIALU_TEST=1 python -m pytest tests/cost_prep/desired_invariants_red.py -v
  - Every test below MUST FAIL RED on the unmodified Wave 3 baseline and will
    turn GREEN only when parent RIALU-COST-001 G1-G6 implements the fixes.
"""

from __future__ import annotations

import asyncio
import csv
import io

import pytest
from fastapi.testclient import TestClient

import poller
import routers.usage as usage_router
from db import db, init_db
from main import app
from tests.cost_prep.replay_harness import (
    build_dynamic_anthropic_csv,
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


def test_desired_def_cost_01_suspended_app_preserves_persistent_volume_charges(monkeypatch):
    """DEF-COST-01 target: suspended apps MUST inspect volumes and record non-zero persistent charges."""
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-01-SUSPENDED-VOLUME"]
    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ) as trace:
        asyncio.run(poller.poll_fly_billing())

    assert trace.called_volumes_for("synth-archive") is True, (
        "Suspended app must still query /volumes before writing estimate"
    )
    row = _get_budget_row("fly.io", "synth-archive")
    assert row is not None and row["cost_gbp"] > 0.0, (
        "Suspended app with 50GB persistent volume ($7.50/mo) must not be zeroed"
    )


def test_desired_def_cost_01_dead_app_orphan_volume_not_zeroed(monkeypatch):
    """DEF-COST-01 target: dead apps with orphaned persistent volumes must not be silently zeroed."""
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-01-SUSPENDED-VOLUME"]
    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ) as trace:
        asyncio.run(poller.poll_fly_billing())

    assert trace.called_volumes_for("synth-legacy") is True
    row = _get_budget_row("fly.io", "synth-legacy")
    assert row is not None and row["cost_gbp"] > 0.0


def test_desired_def_cost_02_stopped_machine_not_billed_full_month_compute(monkeypatch):
    """DEF-COST-02 target: stopped machines must NOT be billed full-month compute ($94.80/mo)."""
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
    # Started shared ($2.58) + partial shared ($5.16 max) = $7.74 USD (~7.12 EUR);
    # stopped performance machine ($94.80 USD) must be excluded from running compute.
    assert row["cost_gbp"] < 10.0, (
        f"Stopped machine was billed full-month compute: got {row['cost_gbp']}"
    )


def test_desired_def_cost_03_dated_regional_pricing_and_fx_provenance(monkeypatch):
    """DEF-COST-03 target: estimates must capture regional pricing difference and dated FX provenance."""
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-03-REGIONAL-DATED-FX"]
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
    assert gru["cost_gbp"] > iad["cost_gbp"], (
        "Regional pricing difference (gru vs iad) must not be flattened to identical flat rates"
    )
    assert "fx_date" in iad and "currency" in iad, (
        "Estimate record must carry explicit native currency and dated FX provenance"
    )


def test_desired_def_cost_04_mixed_gbp_and_eur_not_summed_raw_as_eur(monkeypatch):
    """DEF-COST-04 target: GBP rows and EUR rows must not be summed raw without dated FX conversion."""
    scen = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-04-LEGACY-GBP-EUR"]
    dom = scen["seeded_gbp_domain"]
    client.post("/api/budget", json={
        "platform": dom["platform"],
        "service_name": dom["service_name"],
        "cost_gbp": dom["cost_gbp"],
        "period": dom["period"],
        "notes": dom["notes"],
    })

    with offline_poller_replay(
        monkeypatch,
        fly_apps=scen["graphql_apps"],
        machines_by_app=scen["machines_by_app"],
        volumes_by_app=scen["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    csv_rows = list(csv.DictReader(io.StringIO(client.get("/api/export/budget.csv").text)))
    assert "currency" in csv_rows[0], (
        "Budget export must declare explicit native currency instead of relabelling cost_gbp as cost_eur"
    )
    summary = client.get("/api/budget/summary").json()
    assert summary["monthly_platform_eur"] != scen["expected_baseline_buggy"]["mixed_raw_monthly_platform_eur"], (
        "Summary must not sum raw GBP (5.09/12) + EUR (2.37) without FX conversion"
    )


def test_desired_def_cost_05_billing_poll_preserves_estimate_history_and_inactive_flag(monkeypatch):
    """DEF-COST-05 target: subsequent polls must preserve prior estimate snapshots and not reactivate inactive rows."""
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

    deact = _get_budget_row("fly.io", "synth-deactivated")
    client.put(f"/api/budget/{deact['id']}", json={"active": False})

    with offline_poller_replay(
        monkeypatch,
        fly_apps=p2["graphql_apps"],
        machines_by_app=p2["machines_by_app"],
        volumes_by_app=p2["volumes_by_app"],
    ):
        asyncio.run(poller.poll_fly_billing())

    with db() as conn:
        history_tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%estimate%'"
            ).fetchall()
        }
        scaling_count = conn.execute(
            "SELECT COUNT(*) AS c FROM budget WHERE platform = 'fly.io' AND service_name = 'synth-scaling'"
        ).fetchone()["c"]
    assert scaling_count >= 2 or len(history_tables) >= 1, (
        "Poll 1 estimate (2.37) was overwritten with no historical estimate ledger"
    )
    assert _get_budget_row("fly.io", "synth-deactivated")["active"] == 0, (
        "Manually deactivated budget row must not be silently forced back to active=1"
    )


def test_desired_def_cost_06_failed_and_partial_polls_surface_coverage_and_preserve_volumes(monkeypatch):
    """DEF-COST-06 target: partial/failed polls must surface coverage status and never drop volumes silently."""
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

    with offline_poller_replay(
        monkeypatch,
        fly_apps=deg_p["graphql_apps"],
        machines_by_app=deg_p["machines_by_app"],
        volumes_by_app=deg_p["volumes_by_app"],
        machines_status_by_app=deg_p["machines_status_by_app"],
        volumes_status_by_app=deg_p["volumes_status_by_app"],
    ):
        resp = client.post("/api/budget/refresh")

    body = resp.json()
    assert body.get("coverage") in ("partial", "incomplete", "degraded") or body.get("errors"), (
        f"Refresh endpoint returned misleading clean ok on HTTP 500/503 failures: {body}"
    )
    vol_drop = _get_budget_row("fly.io", "synth-vol-drop")
    assert vol_drop["cost_gbp"] >= 16.0 or "partial" in (vol_drop["notes"] or "").lower(), (
        "Volume 503 silently replaced compute+volume estimate with compute-only value"
    )


def test_desired_def_cost_07_usage_cost_usd_stores_true_usd_not_eur():
    """DEF-COST-07 target: anthropic_usage.cost_usd must store true USD (6.50), not EUR (5.98)."""
    direct_est = usage_router._estimate_cost({
        "model": "claude-sonnet-4-6",
        "input_tokens": 1_000_000,
        "output_tokens": 200_000,
        "web_searches": 50,
    })
    assert direct_est == 6.50, (
        f"_estimate_cost returned EUR-converted {direct_est} instead of true USD 6.50"
    )

    csv_text = build_dynamic_anthropic_csv()
    client.post(
        "/api/usage/import",
        files={"file": ("usage.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    by_model = {r["model"]: r for r in client.get("/api/usage/by-model?days=30").json()}
    assert round(by_model["claude-sonnet-4-6"]["cost_usd"], 4) == 6.50


def test_desired_def_cost_08_budget_ui_cards_reconcile_to_total_all_in():
    """DEF-COST-08 target: visible budget summary cards must reconcile to Total all-in."""
    client.post("/api/budget", json={
        "platform": "fly.io", "service_name": "synth-api", "cost_gbp": 10.0, "period": "monthly"
    })
    client.post("/api/budget", json={
        "platform": "railway", "service_name": "synth-web", "cost_gbp": 5.0, "period": "monthly"
    })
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
    assert cards["visible_component_sum"] == cards["b_total"], (
        f"Visible cards sum to {cards['visible_component_sum']} EUR "
        f"but Total all-in displays {cards['b_total']} EUR (mismatch {cards['mismatch_eur']} EUR)"
    )


def test_desired_def_cost_08b_budget_ui_annual_period_and_other_platforms_reconcile():
    """DEF-COST-08b target: annual rows must be monthly-normalised on platform cards and all active platforms accounted for."""
    client.post("/api/budget", json={
        "platform": "fly.io", "service_name": "synth-annual-plan", "cost_gbp": 120.0, "period": "annual"
    })
    client.post("/api/budget", json={
        "platform": "domains", "service_name": "synth.example", "cost_gbp": 12.0, "period": "annual"
    })
    summary = client.get("/api/budget/summary").json()
    budget_rows = client.get("/api/budget").json()
    cards = simulate_budget_cards_from_index_html(
        summary=summary, budget_rows=budget_rows, usage_summary=None
    )
    # Monthly-normalised Fly card should be €10.00 (120/12), not €120.00, and total €11.00 must reconcile
    assert cards["b_fly"] == 10.0, (
        f"Annual Fly budget row displayed raw {cards['b_fly']} EUR on /month card instead of 10.0 EUR"
    )
    assert cards["visible_component_sum"] == cards["b_total"]


def test_desired_def_db_01_poller_writes_deploy_history_on_release_change(monkeypatch):
    """DEF-DB-01 target: poll_flyio and poll_railway must record release transitions in deploy_history."""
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

    history = client.get("/api/deployments/history").json()
    assert len(history) >= 2, (
        f"Expected deploy_history entries for Fly/Railway release changes, got {len(history)}"
    )
