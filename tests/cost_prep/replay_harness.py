"""
tests/cost_prep/replay_harness.py — Safe, strictly network-free offline replay
harness and frozen fixture oracle for RIALU-COST-001-PREP (G0/G0a).

Guarantees:
  - Zero real network sockets: all httpx.AsyncClient calls inside poller.py are
    intercepted by an httpx.MockTransport with an explicit deny-by-default guard.
  - Zero live credentials: synthetic placeholder tokens are injected only inside
    monkeypatch scope.
  - Zero production code or schema mutations.
"""

from __future__ import annotations

import csv
import io
import json
import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

_REAL_ASYNC_CLIENT = httpx.AsyncClient


def load_json_fixture(name: str) -> dict[str, Any]:
    path = FIXTURES_DIR / name
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_text_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def build_dynamic_anthropic_csv(usage_date: str | None = None) -> str:
    """Return the frozen Anthropic CSV fixture stamped with a UTC date in the current window."""
    target_date = usage_date or datetime.now(timezone.utc).date().isoformat()
    raw = load_text_fixture("anthropic_usage_fixture.csv")
    reader = csv.DictReader(io.StringIO(raw))
    fieldnames = reader.fieldnames or []
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fieldnames)
    writer.writeheader()
    for row in reader:
        row["usage_date_utc"] = target_date
        writer.writerow(row)
    return out.getvalue()


@dataclass
class ReplayTrace:
    """Captured HTTP requests made during a strictly offline poller replay."""

    requests: list[dict[str, Any]] = field(default_factory=list)

    def urls(self) -> list[str]:
        return [r["url"] for r in self.requests]

    def called_volumes_for(self, app_name: str) -> bool:
        suffix = f"/apps/{app_name}/volumes"
        return any(r["url"].endswith(suffix) for r in self.requests)

    def called_machines_for(self, app_name: str) -> bool:
        suffix = f"/apps/{app_name}/machines"
        return any(r["url"].endswith(suffix) for r in self.requests)


@contextmanager
def offline_poller_replay(
    monkeypatch,
    *,
    fly_apps: list[dict[str, Any]] | None = None,
    machines_by_app: dict[str, list[dict[str, Any]]] | None = None,
    volumes_by_app: dict[str, list[dict[str, Any]]] | None = None,
    machines_status_by_app: dict[str, int] | None = None,
    volumes_status_by_app: dict[str, int] | None = None,
    railway_projects: list[dict[str, Any]] | None = None,
    fly_token: str = "synth-offline-fly-token-not-real",
    railway_token: str = "synth-offline-railway-token-not-real",
):
    """
    Patch poller.httpx.AsyncClient to serve strictly local synthetic payloads
    via httpx.MockTransport. Any unrecognised URL raises RuntimeError so live
    network access is structurally impossible.
    """
    import poller

    fly_apps = fly_apps or []
    machines_by_app = machines_by_app or {}
    volumes_by_app = volumes_by_app or {}
    machines_status_by_app = machines_status_by_app or {}
    volumes_status_by_app = volumes_status_by_app or {}
    railway_projects = railway_projects or []

    trace = ReplayTrace()

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)

        if url == poller.FLY_GQL and request.method == "POST":
            trace.requests.append({"method": "POST", "url": url, "status": 200})
            return httpx.Response(200, json={"data": {"apps": {"nodes": fly_apps}}})

        if url == poller.RAILWAY_GQL and request.method == "POST":
            trace.requests.append({"method": "POST", "url": url, "status": 200})
            return httpx.Response(
                200, json={"data": {"projects": {"edges": railway_projects}}}
            )

        m_mach = re.fullmatch(
            re.escape(poller.FLY_MACHINES_API) + r"/apps/([^/]+)/machines", url
        )
        if m_mach and request.method == "GET":
            app_name = m_mach.group(1)
            status = machines_status_by_app.get(app_name, 200)
            trace.requests.append({"method": "GET", "url": url, "status": status})
            if status != 200:
                return httpx.Response(status, json={"error": f"synthetic http {status}"})
            return httpx.Response(200, json=machines_by_app.get(app_name, []))

        m_vol = re.fullmatch(
            re.escape(poller.FLY_MACHINES_API) + r"/apps/([^/]+)/volumes", url
        )
        if m_vol and request.method == "GET":
            app_name = m_vol.group(1)
            status = volumes_status_by_app.get(app_name, 200)
            trace.requests.append({"method": "GET", "url": url, "status": status})
            if status != 200:
                return httpx.Response(status, json={"error": f"synthetic http {status}"})
            return httpx.Response(200, json=volumes_by_app.get(app_name, []))

        raise RuntimeError(
            f"OFFLINE REPLAY GUARD: blocked unexpected network request {request.method} {url}"
        )

    transport = httpx.MockTransport(_handler)

    def _mock_async_client(*args, **kwargs):
        kwargs.pop("transport", None)
        return _REAL_ASYNC_CLIENT(*args, transport=transport, **kwargs)

    monkeypatch.setattr(poller.httpx, "AsyncClient", _mock_async_client)
    monkeypatch.setattr(poller, "FLY_TOKEN", fly_token)
    monkeypatch.setattr(poller, "RAILWAY_TOKEN", railway_token)
    yield trace


# ── Static UI loadBudget() inspection & faithful card evaluator ──────────────

def inspect_load_budget_js(index_html_path: Path | None = None) -> dict[str, Any]:
    """
    Extract the actual loadBudget() JS function from static/index.html and
    inspect its structural card-population logic without requiring Node.js.
    """
    path = index_html_path or (REPO_ROOT / "static" / "index.html")
    html = path.read_text(encoding="utf-8")
    m = re.search(
        r"async function loadBudget\(\)\s*\{(?P<body>.*?)\n\}\n",
        html,
        flags=re.DOTALL,
    )
    if not m:
        raise AssertionError("Could not locate loadBudget() in static/index.html")
    body = m.group("body")

    b_api_sets = re.findall(
        r"document\.getElementById\('b-api'\)\.textContent\s*=\s*([^;]+);", body
    )
    b_total_sets = re.findall(
        r"document\.getElementById\('b-total'\)\.textContent\s*=\s*([^;]+);", body
    )
    platform_reducers = re.findall(
        r"const\s+(fly|rail|cf)\s*=\s*budget\.filter\(([^)]+)\)\.reduce\(([^;]+);",
        body,
    )
    uses_annual_division_in_cards = any(
        "/ 12" in expr or "/12" in expr for _, _, expr in platform_reducers
    )
    overwrites_b_api_without_updating_b_total = (
        len(b_api_sets) >= 2
        and any("summary.api_30d_eur" in s for s in b_api_sets)
        and any("uSummary.month_cost_eur" in s for s in b_api_sets)
        and len(b_total_sets) == 1
        and "summary.total_eur" in b_total_sets[0]
    )
    return {
        "function_body": body,
        "b_api_assignments": b_api_sets,
        "b_total_assignments": b_total_sets,
        "platform_reducers": platform_reducers,
        "uses_annual_division_in_cards": uses_annual_division_in_cards,
        "overwrites_b_api_without_updating_b_total": overwrites_b_api_without_updating_b_total,
    }


def simulate_budget_cards_from_index_html(
    *,
    summary: dict[str, Any],
    budget_rows: list[dict[str, Any]],
    usage_summary: dict[str, Any] | None,
) -> dict[str, float]:
    """
    Mirror the exact visible card arithmetic implemented in static/index.html:loadBudget()
    (verified against live source via inspect_load_budget_js).
    """
    info = inspect_load_budget_js()
    if info["uses_annual_division_in_cards"]:
        def _norm(row: dict[str, Any]) -> float:
            val = float(row["cost_gbp"])
            return val / 12.0 if row.get("period") == "annual" else val
    else:
        def _norm(row: dict[str, Any]) -> float:
            return float(row["cost_gbp"])

    b_fly = round(
        sum(_norm(b) for b in budget_rows if b["platform"] == "fly.io" and b["active"]), 2
    )
    b_rail = round(
        sum(_norm(b) for b in budget_rows if b["platform"] == "railway" and b["active"]), 2
    )
    b_cf = round(
        sum(_norm(b) for b in budget_rows if b["platform"] == "cloudflare" and b["active"]), 2
    )
    b_api = round(float(summary["api_30d_eur"]), 2)
    b_total = round(float(summary["total_eur"]), 2)

    if usage_summary is not None and info["overwrites_b_api_without_updating_b_total"]:
        b_api = round(float(usage_summary["month_cost_eur"]), 2)

    visible_component_sum = round(b_fly + b_rail + b_cf + b_api, 2)
    return {
        "b_fly": b_fly,
        "b_rail": b_rail,
        "b_cf": b_cf,
        "b_api": b_api,
        "b_total": b_total,
        "visible_component_sum": visible_component_sum,
        "mismatch_eur": round(visible_component_sum - b_total, 2),
    }


# ── Exact Decimal / minor-unit synthetic invoice oracle ──────────────────────

def convert_minor_to_eur_minor(amount_minor: int, fx_rate_str: str) -> int:
    """Convert an integer minor-unit amount to EUR minor units with ROUND_HALF_EVEN."""
    converted = (Decimal(amount_minor) * Decimal(fx_rate_str)).quantize(
        Decimal("1"), rounding=ROUND_HALF_EVEN
    )
    return int(converted)


def reconcile_invoice(invoice: dict[str, Any]) -> dict[str, Any]:
    """Verify exact integer minor-unit reconciliation for a synthetic invoice."""
    gross = sum(item["amount_minor"] for item in invoice["line_items"])
    adjustments = sum(adj["amount_minor"] for adj in invoice["adjustments"])
    net_pre_tax = gross + adjustments
    if invoice["coverage"] == "incomplete":
        return {
            "gross_subtotal_minor": gross,
            "adjustments_minor": adjustments,
            "net_pre_tax_minor": net_pre_tax,
            "tax_minor": None,
            "invoice_total_minor": None,
        }
    tax = sum(t["amount_minor"] for t in invoice["taxes"])
    return {
        "gross_subtotal_minor": gross,
        "adjustments_minor": adjustments,
        "net_pre_tax_minor": net_pre_tax,
        "tax_minor": tax,
        "invoice_total_minor": net_pre_tax + tax,
    }


def allocate_invoice_gross_minor(
    invoice: dict[str, Any], allocation_rules_by_id: dict[str, dict[str, Any]]
) -> dict[str, int]:
    """
    Allocate an invoice's gross line items to stable project IDs plus an explicit
    'unallocated' remainder without double-counting shared services.
    """
    totals: dict[str, int] = {}
    unallocated = 0
    for item in invoice["line_items"]:
        amt = int(item["amount_minor"])
        pid = item.get("stable_project_id")
        rule_id = item.get("allocation_rule_id")
        if pid is not None:
            totals[pid] = totals.get(pid, 0) + amt
        elif rule_id is not None:
            rule = allocation_rules_by_id[rule_id]
            pct_sum = sum(s["percentage"] for s in rule["splits"])
            assert pct_sum == 100, f"Allocation rule {rule_id} percentages sum to {pct_sum}"
            allocated_parts = 0
            for idx, split in enumerate(rule["splits"]):
                if idx == len(rule["splits"]) - 1:
                    share = amt - allocated_parts
                else:
                    share = int(
                        (Decimal(amt) * Decimal(split["percentage"]) / Decimal(100)).quantize(
                            Decimal("1"), rounding=ROUND_HALF_EVEN
                        )
                    )
                    allocated_parts += share
                spid = split["stable_project_id"]
                totals[spid] = totals.get(spid, 0) + share
        else:
            unallocated += amt
    totals["unallocated"] = unallocated
    return totals


def fx_age_days(rate_date_iso: str, as_of_iso: str) -> int:
    return (date.fromisoformat(as_of_iso) - date.fromisoformat(rate_date_iso)).days
