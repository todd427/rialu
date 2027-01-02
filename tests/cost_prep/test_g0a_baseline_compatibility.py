"""
tests/cost_prep/test_g0a_baseline_compatibility.py — Green G0a legacy schema
and consumer compatibility verification suite.

Proves that legacy schema tables/columns remain untouched in prep and that all
existing budget, deployment, refresh, usage, spend, and export consumers operate
cleanly against the offline replay harness.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from db import db, init_db
from main import app
from tests.cost_prep.replay_harness import (
    build_dynamic_anthropic_csv,
    load_json_fixture,
    offline_poller_replay,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _init_isolated_db():
    init_db()


def _table_columns(table_name: str) -> list[str]:
    with db() as conn:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return [r["name"] for r in rows]


def test_legacy_billing_and_deployment_schema_preserved():
    """Confirm exact legacy column contracts for all cost/deployment tables."""
    with db() as conn:
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert len(tables) == 23

    assert _table_columns("budget") == [
        "id", "platform", "service_name", "cost_gbp", "period", "active", "notes", "created_at"
    ]
    assert _table_columns("api_registry") == [
        "id", "name", "provider", "auth_key_ref", "billing_model", "cost_unit",
        "cost_per_unit_gbp", "billing_url", "usage_api_endpoint", "notes", "active", "created_at",
    ]
    assert _table_columns("api_usage") == [
        "id", "api_id", "project_id", "period_start", "period_end", "tokens_in",
        "tokens_out", "call_count", "cost_gbp", "source", "raw_response", "recorded_at",
    ]
    assert _table_columns("deployments_cache") == [
        "id", "platform", "service_name", "status", "last_deploy_at", "url",
        "last_commit_hash", "last_commit_message", "deploy_duration_s", "checked_at",
    ]
    assert _table_columns("deploy_history") == [
        "id", "service_name", "platform", "result", "commit_hash",
        "commit_message", "duration_s", "deployed_at",
    ]
    assert _table_columns("anthropic_usage") == [
        "id", "usage_date", "model", "api_key_name", "input_tokens", "cache_write_5m",
        "cache_write_1h", "cache_read", "output_tokens", "web_searches", "cost_usd", "imported_at",
    ]
    assert _table_columns("project_spend") == [
        "rollup_key", "project_id", "window_start", "window_end",
        "cost_usd", "input_tokens", "output_tokens", "received_at",
    ]


def test_deployments_and_budget_refresh_consumers_compatible_offline(monkeypatch):
    """
    POST /api/deployments/refresh and POST /api/budget/refresh execute cleanly
    through the offline replay harness and populate existing read consumers.
    """
    scen_dep = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-DB-01-DEPLOY-HISTORY"]
    scen_bill = load_json_fixture("fly_replay_scenarios.json")["scenarios"]["SCEN-06-INCOMPLETE-POLLS"]["initial_complete_poll"]

    # Combine apps metadata so both poll_flyio and poll_fly_billing run in run_all_now()
    fly_apps = [
        {
            "name": "synth-stale-api",
            "status": "deployed",
            "hostname": "synth-stale-api.example.invalid",
            "currentRelease": {
                "createdAt": "2026-12-30T10:00:00Z",
                "status": "complete",
                "version": 1,
                "description": "initial deploy",
            },
        },
        {
            "name": "synth-vol-drop",
            "status": "deployed",
            "hostname": "synth-vol-drop.example.invalid",
            "currentRelease": {
                "createdAt": "2026-12-30T10:05:00Z",
                "status": "complete",
                "version": 1,
                "description": "initial db deploy",
            },
        },
    ]

    with offline_poller_replay(
        monkeypatch,
        fly_apps=fly_apps,
        machines_by_app=scen_bill["machines_by_app"],
        volumes_by_app=scen_bill["volumes_by_app"],
        railway_projects=scen_dep["railway_poll_1"],
    ):
        r_dep = client.post("/api/deployments/refresh")
        assert r_dep.status_code == 200
        assert r_dep.json()["status"] == "ok"

        r_bud = client.post("/api/budget/refresh")
        assert r_bud.status_code == 200
        assert r_bud.json()["status"] == "ok"

    deps = client.get("/api/deployments").json()
    dep_names = {d["service_name"] for d in deps}
    assert {"synth-stale-api", "synth-vol-drop", "synth-rail-web"}.issubset(dep_names)

    budget_rows = client.get("/api/budget").json()
    assert {b["service_name"] for b in budget_rows} == {"synth-stale-api", "synth-vol-drop"}

    summary = client.get("/api/budget/summary").json()
    assert set(summary.keys()) == {"monthly_platform_eur", "api_30d_eur", "total_eur"}
    assert summary["monthly_platform_eur"] == round(4.75 + 16.17, 2)


def test_suim_spend_and_usage_and_export_consumers_remain_compatible():
    """Verify Suim spend receiver, Anthropic CSV import, and CSV exports coexist cleanly."""
    proj = client.post("/api/projects", json={"name": "Synth Alpha"}).json()
    assert proj["slug"] == "synth-alpha"

    rollup = {
        "rollup_key": "synth-alpha|2026-12-30T00:00:00+00:00|2026-12-30T01:00:00+00:00",
        "project_id": "synth-alpha",
        "window_start": "2026-12-30T00:00:00+00:00",
        "window_end": "2026-12-30T01:00:00+00:00",
        "cost_usd": 1.25,
        "input_tokens": 250_000,
        "output_tokens": 25_000,
    }
    assert client.post("/api/spend", json=rollup).status_code == 200
    # Idempotent lost-ack resend
    assert client.post("/api/spend", json=rollup).status_code == 200
    assert len(client.get("/api/spend/recent").json()) == 1

    csv_text = build_dynamic_anthropic_csv()
    r_imp = client.post(
        "/api/usage/import",
        files={"file": ("usage.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert r_imp.status_code == 200 and r_imp.json()["rows_imported"] == 2
    assert client.get("/api/export/budget.csv").status_code == 200
    assert client.get("/api/export/usage.csv").status_code == 200
