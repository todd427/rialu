"""
tests/test_usage.py — Tests for /api/usage (Anthropic token usage) endpoints.
"""

import io
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from main import app
from db import init_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup():
    init_db()


def _window_dates() -> tuple[str, str]:
    """Return two distinct UTC ISO dates inside both current month and last 30 days."""
    today = datetime.now(timezone.utc).date()
    if today.day >= 2:
        d1, d2 = today, today - timedelta(days=1)
    else:
        # On day 1 of a month, yesterday falls in the prior month; both today
        # and tomorrow satisfy >= start_of_month and >= -30 days.
        d1, d2 = today + timedelta(days=1), today
    return d1.isoformat(), d2.isoformat()


def _csv_data() -> tuple[str, str, str]:
    d1, d2 = _window_dates()
    csv_text = f"""usage_date_utc,model_version,api_key,workspace,usage_type,context_window,usage_input_tokens_no_cache,usage_input_tokens_cache_write_5m,usage_input_tokens_cache_write_1h,usage_input_tokens_cache_read,usage_output_tokens,web_search_count,inference_geo,speed
{d1},claude-sonnet-4-20250514,test-key,Default,standard,≤ 200k,100000,0,0,0,5000,10,not_available,
{d1},claude-haiku-4-5-20251001,test-key,Default,standard,≤ 200k,50000,0,0,0,2000,0,not_available,
{d2},claude-sonnet-4-20250514,other-key,Default,standard,≤ 200k,200000,0,0,0,10000,5,not_available,
"""
    return csv_text, d1, d2


def test_import_csv():
    csv_data, _, _ = _csv_data()
    resp = client.post(
        "/api/usage/import",
        files={"file": ("usage.csv", csv_data.encode(), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["rows_imported"] == 3


def test_import_csv_upserts():
    """Importing the same CSV twice shouldn't create duplicates."""
    csv_data, _, _ = _csv_data()
    client.post("/api/usage/import", files={"file": ("u.csv", csv_data.encode(), "text/csv")})
    client.post("/api/usage/import", files={"file": ("u.csv", csv_data.encode(), "text/csv")})
    resp = client.get("/api/usage/daily?days=30")
    # Should have 2 dates, not 4
    assert len(resp.json()) == 2


def test_usage_summary():
    csv_data, _, _ = _csv_data()
    client.post("/api/usage/import", files={"file": ("u.csv", csv_data.encode(), "text/csv")})
    resp = client.get("/api/usage/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["month_input_tokens"] == 350000
    assert data["month_output_tokens"] == 17000
    assert data["month_cost_eur"] > 0
    assert data["month_web_searches"] == 15


def test_usage_by_model():
    csv_data, _, _ = _csv_data()
    client.post("/api/usage/import", files={"file": ("u.csv", csv_data.encode(), "text/csv")})
    resp = client.get("/api/usage/by-model")
    assert resp.status_code == 200
    models = {m["model"] for m in resp.json()}
    assert "claude-sonnet-4-20250514" in models
    assert "claude-haiku-4-5-20251001" in models


def test_usage_by_key():
    csv_data, _, _ = _csv_data()
    client.post("/api/usage/import", files={"file": ("u.csv", csv_data.encode(), "text/csv")})
    resp = client.get("/api/usage/by-key")
    assert resp.status_code == 200
    keys = {k["api_key_name"] for k in resp.json()}
    assert "test-key" in keys
    assert "other-key" in keys


def test_usage_daily():
    csv_data, d1, d2 = _csv_data()
    client.post("/api/usage/import", files={"file": ("u.csv", csv_data.encode(), "text/csv")})
    resp = client.get("/api/usage/daily?days=30")
    assert resp.status_code == 200
    dates = [d["usage_date"] for d in resp.json()]
    assert d1 in dates
    assert d2 in dates


def test_usage_excludes_stale_rows_outside_window():
    """Rows older than the query window remain excluded (regression guard)."""
    stale_csv = """usage_date_utc,model_version,api_key,workspace,usage_type,context_window,usage_input_tokens_no_cache,usage_input_tokens_cache_write_5m,usage_input_tokens_cache_write_1h,usage_input_tokens_cache_read,usage_output_tokens,web_search_count,inference_geo,speed
2020-01-15,claude-sonnet-4-20250514,old-key,Default,standard,≤ 200k,99999,0,0,0,1000,2,not_available,
"""
    resp = client.post("/api/usage/import", files={"file": ("stale.csv", stale_csv.encode(), "text/csv")})
    assert resp.status_code == 200
    assert resp.json()["rows_imported"] == 1
    assert client.get("/api/usage/daily?days=30").json() == []
    assert client.get("/api/usage/summary").json()["month_input_tokens"] == 0
