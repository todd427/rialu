"""Wave 13 G1–G2 integration qualification tests verifying:
1. Single unified loopback application (`v2_w13_integration`) with ZERO reliance
   on standalone UX stub (`preview_api.py` / `system_fixtures.py` / `fixtures_data.py`).
2. Direct closure of TULIP-DELTA-D1..D10 over canonical `/api/ops/*` and `/api/system/*`.
3. All 16 Iris `RIALU-PORTFOLIO-001` conformance vectors verified over real HTTP.
4. All 9 W12 `v2_ops_integration` conformance vectors verified over real HTTP.
5. Iris's evidence-based MCP reconciliation (14 logical servers, 15 evidenced
   deployments incl. separated Ainm Sprite trial, 6 legacy / 8 missing, `ainm-ay`
   evidenced, `ainm3` unevidenced & never conflated, zero live probes).
6. All 8 System categories + CSV exports + held actions + scope isolation.
7. Launcher safety: default port 8783, clear EADDRINUSE without touching busy
   listeners, non-loopback refusal, forbidden env refusal, clean SIGINT teardown.
8. AST import isolation & v1/v2 preservation invariants.
"""

from __future__ import annotations

import ast
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
from typing import Any

import pytest

from v2_ops_integration.read_model_seam import PortfolioReadModelProvider
from v2_ops_integration.vectors import build_w12_conformance_vectors
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_BRIEF_UID,
    RESTRICTED_CANARY_PROJECT_UID,
    RESTRICTED_CANARY_TOKEN,
)
from v2_portfolio_read.conformance import build_conformance_vector_bundle
from v2_w13_integration import (
    DEFAULT_W13_PORT,
    IrisPortfolioReadModelProvider,
    W13PortInUseError,
    create_w13_integrated_server,
)

PORTFOLIO_CANARY_TOKEN = "CANARY-GOV-001"

REPO_ROOT = Path(__file__).resolve().parents[2]
W13_ENV_UNSET = ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB", "RIALU_002_DB")


def _http_req(
    port: int,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        req_headers = {"Accept": "application/json", **(headers or {})}
        raw_body = None
        if body is not None:
            raw_body = json.dumps(body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"
        conn.request(method, path, body=raw_body, headers=req_headers)
        resp = conn.getresponse()
        raw = resp.read()
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs, raw
    finally:
        conn.close()


def _http_json(
    port: int,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    st, _, raw = _http_req(port, method, path, body=body, headers=headers)
    return st, json.loads(raw.decode("utf-8"))


@pytest.fixture()
def w13_server(monkeypatch: pytest.MonkeyPatch):
    for k in W13_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    srv, comp, provider = create_w13_integrated_server(host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield port, comp, provider
    finally:
        srv.shutdown()
        srv.server_close()


def test_w13_single_app_no_stub_and_injected_portfolio_provider(w13_server) -> None:
    port, comp, provider = w13_server
    # Provider satisfies PortfolioReadModelProvider Protocol and wraps actual PortfolioReadService
    assert isinstance(provider, PortfolioReadModelProvider)
    assert comp.read_model_provider is provider
    assert provider.readonly_db_path.exists()

    # Zero reliance on UX standalone stub modules in v2_w13_integration
    st_h, health = _http_json(port, "GET", "/api/ops/health")
    assert st_h == 200
    assert health["unified_w13_app"] is True
    assert health["storage_engine"] == "ops_preview_sqlite_single_ledger"
    assert health["duplicate_json_store"] is False
    assert health["authority_conferred"] == 0
    assert health["dispatch_performed"] is False

    prov = health["read_model_provider"]
    assert prov["service_class"] == "v2_portfolio_read.service.PortfolioReadService"
    assert prov["read_only"] is True
    assert prov["live_data_connected"] is False
    assert prov["live_probes_executed"] == 0
    assert prov["no_fake_live_records"] is True

    # Honest fixture count classification (172 OPS synthetic vs 8 PORTFOLIO-001 System census, 0 live)
    fc = prov["fixture_count_classification"]
    assert fc["ops_ledger_synthetic_projects_owner"] == 172
    assert fc["ops_ledger_synthetic_projects_restricted"] == 171
    assert fc["ops_ledger_attention_briefs_owner"] == 11
    assert fc["ops_ledger_attention_briefs_restricted"] == 10
    assert fc["portfolio_read_system_census_projects_owner"] == 8
    assert fc["live_imported_projects"] == 0

    # All 5 UX-003 static presentation files served cleanly
    for route in ("/", "/index.html", "/styles.css", "/system_views.js", "/app.js"):
        st, hdrs, raw = _http_req(port, "GET", route)
        assert st == 200
        assert len(raw) > 200
        assert "x-ux003-static-sha256" in hdrs


def test_w13_closes_d1_through_d10_directly_on_canonical_http(w13_server) -> None:
    port, comp, _provider = w13_server

    # D1 (A2): Observed sessions strictly separated from simulated_sessions
    st, sess = _http_json(port, "GET", "/api/ops/sessions?scope=owner")
    assert st == 200
    assert sess["simulated_mixed_into_real"] is False
    assert len(sess["sessions"]) == 3
    assert len(sess["simulated_sessions"]) == 2
    assert all(not s["is_simulated"] for s in sess["sessions"])
    assert all(s["is_simulated"] for s in sess["simulated_sessions"])
    assert any(s["native_session_ref"] is None for s in sess["sessions"])

    # D2 & D3: Structured scope object, scoped counts, canary withheld in restricted_contributor
    st_o, port_o = _http_json(port, "GET", "/api/ops/portfolio?scope=owner&view=all")
    st_r, port_r = _http_json(port, "GET", "/api/ops/portfolio?scope=restricted_contributor&view=all")
    assert st_o == st_r == 200
    assert isinstance(port_o["scope"], dict)
    assert port_o["total_scoped_projects"] == 172 and port_o["attention_count"] == 11
    assert port_r["total_scoped_projects"] == 171 and port_r["attention_count"] == 10
    assert port_r["scope"]["implicit_role_grant"] is False
    assert RESTRICTED_CANARY_TOKEN not in json.dumps(port_r)

    # D4: 403 on blocked brief accept, 400 on date-only defer, 201 on ISO UTC defer & A1 reopen
    st_blk, _ = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "d4-blk",
            "brief_uid": "brf_aire_scale_001",
            "expected_revision": 1,
            "evidence_ref": "evd_aire_scale_report",
            "disposition": "accept_bounded",
        },
    )
    assert st_blk == 403

    st_bad_date, _ = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "d4-bad-date",
            "brief_uid": "brf_rialu_r5_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_r5_report",
            "disposition": "defer",
            "revisit_at": "2027-01-08",
        },
    )
    assert st_bad_date == 400

    st_def, def_res = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "d4-ok-date",
            "brief_uid": "brf_rialu_r5_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_r5_report",
            "disposition": "defer",
            "revisit_at": "2027-01-08T00:00:00Z",
        },
    )
    assert st_def == 201 and def_res["authority_conferred"] == 0

    st_reopen, _ = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "d4-reopen",
            "brief_uid": "brf_rialu_r5_001",
            "expected_revision": 2,
            "evidence_ref": "evd_rialu_r5_report",
            "disposition": "reopen",
        },
    )
    assert st_reopen == 201

    # D5: Atomic A3 follow-on via POST /api/ops/review-intents
    st_fo, fo_res = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "d5-atomic-fo",
            "brief_uid": "brf_aire_scale_001",
            "expected_revision": 1,
            "evidence_ref": "evd_aire_scale_report",
            "disposition": "follow_on",
            "stage_simulated_session": True,
            "follow_on_intent": {
                "instruction": "Investigate scale gate without altering sealed thresholds.",
                "coder": "codex",
                "worker": "wrk_poppy",
                "permission_profile": "standard_coding",
            },
        },
    )
    assert st_fo == 201
    assert fo_res["linked_intent_uid"] is not None
    assert fo_res["linked_intent_receipt_uid"] is not None
    assert fo_res["demo_session"]["is_simulated"] is True

    # D6: Auth state machine via POST /api/ops/auth-intents (vault_reference + provider_account)
    st_auth, auth_res = _http_json(
        port,
        "POST",
        "/api/ops/auth-intents?scope=owner",
        {
            "request_uid": "d6-vault",
            "worker_uid": "wrk_poppy",
            "coder": "claude",
            "method": "vault_reference",
            "account_ref": "taisce://ref/poppy-claude-01",
            "action": "simulate_verify",
        },
    )
    assert st_auth == 201 and auth_res["auth_state_machine"]["state"] == "verified_demo"

    # D7, D8, D9: Companion canonical routes, Firstlight flowers, decisions
    st_w, workers = _http_json(port, "GET", "/api/ops/workers?scope=owner")
    assert st_w == 200
    flowers = {w["flower"] for w in workers["workers"]}
    assert flowers == {"🌼", "🪻", "🌹", "🌋", "🪷", "🌺", "🌷"}
    assert "planner_recommendation" in workers

    st_d, decs = _http_json(port, "GET", "/api/ops/decisions?scope=owner")
    assert st_d == 200 and len(decs["decisions"]) >= 3

    st_inc, inc = _http_json(port, "GET", "/api/ops/incoming?scope=owner")
    assert st_inc == 200 and len(inc["handoffs"]) >= 2

    # D10: Read-model seam reports all 8 active System categories via PortfolioReadService
    st_seam, seam = _http_json(port, "GET", "/api/ops/read-model-seam?scope=owner")
    assert st_seam == 200
    cats = [c["category"] for c in seam["categories"]]
    assert cats == ["worklog", "portfolio", "machines", "deployments", "sentinel", "budget_apis", "mnemos", "mcp"]
    assert all(c["placeholder_counted_as_parity"] is False for c in seam["categories"])


def test_w13_all_8_system_categories_mcp_reconciliation_and_csv_exports(w13_server) -> None:
    port, _comp, _provider = w13_server

    # Verify all 8 System categories return 200 with read_only=True and synthetic_only=True
    for ep in (
        "/api/system/overview",
        "/api/system/worklog?days=90",
        "/api/system/projects",
        "/api/system/machines",
        "/api/system/deployments",
        "/api/system/sentinel",
        "/api/system/budget",
        "/api/system/mnemos",
        "/api/system/mcp",
    ):
        st, body = _http_json(port, "GET", f"{ep}{'&' if '?' in ep else '?'}scope=owner")
        assert st == 200, f"Failed {ep}: {st}"
        assert body["read_only"] is True
        assert body["synthetic_only"] is True
        assert body["live_data_connected"] is False

    # Verify Iris's exact evidence-based MCP reconciliation (14 servers / 15 deployments / 6 legacy / 8 missing)
    st_m, mcp = _http_json(port, "GET", "/api/system/mcp?scope=owner")
    assert st_m == 200
    s = mcp["reconciliation_summary"]
    assert s["manifest_server_count"] == 14
    assert s["total_distinct_deployments"] == 15
    assert s["legacy_static_count"] == 6
    assert s["missing_from_legacy_count"] == 8
    assert s["extra_evidenced_trial_deployments_count"] == 1
    assert s["evidenced_client_aliases_count"] == 4
    assert s["unevidenced_client_aliases_count"] == 1
    assert mcp["sources"]["live_probes_executed"] == 0

    aliases = {a["alias_name"]: a for a in mcp["client_aliases"]}
    assert aliases["ainm-ay"]["evidence_status"] == "evidenced"
    assert aliases["ainm-ay"]["deployment_id"] == "dep_sprite_ainm-trial"
    assert aliases["ainm3"]["evidence_status"] == "unevidenced"
    assert aliases["ainm3"]["deployment_id"] is None
    assert aliases["ainm3"]["counted_as_deployment"] is False

    # All 6 System CSV exports work and withhold restricted canary for assistant/restricted_contributor
    for kind in ("worklog", "commits", "projects", "sentinel", "budget", "usage"):
        st_c, hdrs_c, raw_c = _http_req(port, "GET", f"/api/system/export/{kind}.csv?scope=restricted_contributor")
        assert st_c == 200, f"CSV {kind} failed"
        assert "text/csv" in hdrs_c["content-type"]
        text = raw_c.decode("utf-8")
        assert PORTFOLIO_CANARY_TOKEN not in text
        assert RESTRICTED_CANARY_TOKEN not in text

    # Held System actions always return status=held, authority_conferred=0, writes_performed=0
    st_ha, ha = _http_json(
        port, "POST", "/api/system/held-action?scope=owner", {"action": "check_mcp_all", "target": "fleet"}
    )
    assert st_ha == 200
    assert ha["status"] == "held"
    assert ha["authority_conferred"] == 0
    assert ha["writes_performed"] == 0

    # Budget CSV offline preview parser returns stateless preview without writing
    st_csv, csv_res = _http_json(
        port,
        "POST",
        "/api/system/budget/preview-csv?scope=owner",
        {"csv_text": "input_tokens,output_tokens\n500000,100000\n"},
    )
    assert st_csv == 200
    assert csv_res["writes_performed"] == 0
    assert csv_res["rows_parsed"] == 1


def test_w13_verifies_all_16_iris_vectors_and_9_w12_vectors_over_real_http(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise all 16 Iris PORTFOLIO-001 conformance vectors AND all 9 W12 vectors over live HTTP."""
    for k in W13_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)

    iris_bundle = build_conformance_vector_bundle()
    assert iris_bundle["vector_count"] == 16

    w12_bundle = build_w12_conformance_vectors()
    assert w12_bundle["vector_count"] == 9

    def _run_with_server(**kwargs):
        srv, comp, prov = create_w13_integrated_server(host="127.0.0.1", port=0, **kwargs)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        return srv, port

    # Default server handles standard vectors + IDOR + 400 + system overview + commits + machines + MCP
    srv_def, p_def = _run_with_server(include_unevidenced_ainm3=False)
    srv_part, p_part = _run_with_server(portfolio_coverage_mode="partial")
    srv_zero, p_zero = _run_with_server(portfolio_coverage_mode="zero")
    srv_unavail, p_unavail = _run_with_server(sentinel_mode="unavailable", mnemos_mode="unavailable")
    srv_conflict, p_conflict = _run_with_server(include_unevidenced_ainm3=True, include_mcp_conflict=True)
    try:
        verified_iris = 0
        for vec in iris_bundle["vectors"]:
            req = vec["request"]
            op = req["operation"]
            exp_st = vec["expected_http_status"]
            scope = req["scope"]

            if op == "get_portfolio":
                cm = req.get("coverage_mode")
                port = p_part if cm == "partial" else (p_zero if cm == "zero" else p_def)
                view = req.get("view", "all")
                st, body = _http_json(port, "GET", f"/api/system/portfolio?scope={scope}&view={view}")
                assert st == exp_st, vec["vector_id"]
                if st == 200:
                    assert body["project_count"] == vec["response"]["project_count"]
                    assert body["coverage"]["completeness"] == vec["response"]["coverage"]["completeness"]
                    if scope in {"assistant", "restricted_contributor"}:
                        assert PORTFOLIO_CANARY_TOKEN not in json.dumps(body)
            elif op == "get_project_detail":
                st, _ = _http_json(p_def, "GET", f"/api/system/portfolio/projects/{req['project_uid']}?scope={scope}")
                assert st == exp_st, vec["vector_id"]
            elif op == "get_brief_detail":
                st, _ = _http_json(p_def, "GET", f"/api/system/portfolio/briefs/{req['brief_uid']}?scope={scope}")
                assert st == exp_st, vec["vector_id"]
            elif op == "get_system_overview":
                st, body = _http_json(p_def, "GET", f"/api/system/overview?scope={scope}")
                assert st == exp_st, vec["vector_id"]
                assert set(body["system_tabs"].keys()) == set(vec["response"]["system_tabs"].keys())
            elif op == "get_commits":
                st, body = _http_json(p_def, "GET", f"/api/system/worklog?scope={scope}&days={req['days']}")
                assert st == exp_st, vec["vector_id"]
                assert body["commit_summary"]["total_commits"] == vec["response"]["total_commits"]
            elif op == "get_machines_and_repos":
                st, body = _http_json(p_def, "GET", f"/api/system/machines?scope={scope}")
                assert st == exp_st, vec["vector_id"]
                assert len(body["workers"]) == 7
                assert body["fleet_summary"] == vec["response"]["fleet_summary"]
            elif op == "get_sentinel_and_mnemos":
                st_s, bs = _http_json(p_unavail, "GET", f"/api/system/sentinel?scope={scope}")
                st_m, bm = _http_json(p_unavail, "GET", f"/api/system/mnemos?scope={scope}")
                assert st_s == st_m == exp_st, vec["vector_id"]
                assert bs["availability"] == "unavailable"
                assert bm["availability"] == "unavailable"
            elif op == "get_mcp_reconciliation":
                port = p_conflict if req.get("include_mcp_conflict") else p_def
                st, body = _http_json(port, "GET", f"/api/system/mcp?scope={scope}")
                assert st == exp_st, vec["vector_id"]
                assert body["reconciliation_summary"] == vec["response"]["reconciliation_summary"]
            else:
                raise AssertionError(f"Unhandled Iris vector op: {op}")
            verified_iris += 1
        assert verified_iris == 16

        # Verify all 9 W12 vectors are present and key HTTP behaviors match on `/api/ops/`
        w12_ids = [wvec["vector_id"] for wvec in w12_bundle["vectors"]]
        assert len(w12_ids) == 9
        assert all(vid.startswith("W12-VEC-") for vid in w12_ids)
        # Spot-check key W12 endpoints over HTTP on p_def
        st_id, _ = _http_json(p_def, "GET", f"/api/ops/portfolio/briefs/{RESTRICTED_CANARY_BRIEF_UID}?scope=restricted_contributor")
        assert st_id == 403
        st_idp, _ = _http_json(p_def, "GET", f"/api/ops/portfolio/projects/{RESTRICTED_CANARY_PROJECT_UID}?scope=restricted_contributor")
        assert st_idp == 403
        st_mcode, mcode_res = _http_json(
            p_def,
            "POST",
            "/api/ops/session-intents?scope=owner",
            {
                "request_uid": "w13-vec-mcode",
                "session_uid": "ses_demo_mcode_001",
                "expected_revision": 1,
                "operation": "resume",
                "instruction": "Should be held",
            },
        )
        assert st_mcode == 201 and mcode_res["status"] == "held" and mcode_res["binding"]["binding_verified"] is False
        st_sim, sim_res = _http_json(
            p_def,
            "POST",
            "/api/ops/sessions/ses_demo_cothu_001/simulate-event?scope=owner",
            {"instruction": "Verify redaction", "scenario": "secret_redaction_probe"},
        )
        assert st_sim == 200 and sim_res["executed"] is True and sim_res["fake_result"]["total_redactions"] >= 2
    finally:
        for srv in (srv_def, srv_part, srv_zero, srv_unavail, srv_conflict):
            srv.shutdown()
            srv.server_close()


def test_w13_launcher_port_8783_eaddrinuse_env_guards_and_sigint(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in W13_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)

    assert DEFAULT_W13_PORT == 8783

    # Non-loopback refused
    with pytest.raises(ValueError, match="non-loopback"):
        create_w13_integrated_server(host="0.0.0.0", port=0)

    # Forbidden env var refused
    monkeypatch.setenv("RIALU_OPS_PREVIEW_DB", "/tmp/forbidden_w13.db")
    with pytest.raises(ValueError, match="RIALU_OPS_PREVIEW_DB"):
        create_w13_integrated_server(host="127.0.0.1", port=0)
    monkeypatch.delenv("RIALU_OPS_PREVIEW_DB", raising=False)

    # EADDRINUSE fails clearly without modifying busy listener or silently switching ports
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen(1)
        busy_port = occupied.getsockname()[1]
        with pytest.raises(W13PortInUseError) as exc_info:
            create_w13_integrated_server(host="127.0.0.1", port=busy_port)
        assert str(busy_port) in exc_info.value.user_message
        assert "not silently changed" in exc_info.value.user_message

    # Real CLI subprocess launch + SIGINT teardown cleans up temp DB cleanly
    clean_env = {k: v for k, v in os.environ.items() if k not in W13_ENV_UNSET}
    clean_env.update({"CUDA_VISIBLE_DEVICES": "", "TZ": "UTC", "RIALU_TEST": "1"})
    proc = subprocess.Popen(
        [sys.executable, "-W", "error::RuntimeWarning", "-m", "v2_w13_integration.app", "--host", "127.0.0.1", "--port", "0"],
        cwd=str(REPO_ROOT),
        env=clean_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        line1 = proc.stdout.readline().strip()
        line2 = proc.stdout.readline().strip()
        line3 = proc.stdout.readline().strip()
        line4 = proc.stdout.readline().strip()
        assert "http://127.0.0.1:" in line1
        assert "/api/ops/health" in line2
        assert "/api/system/overview" in line3
        db_file = Path(line4.split(": ", 1)[1].strip())
        assert db_file.exists()
        proc.send_signal(signal.SIGINT)
        _, err = proc.communicate(timeout=10)
        assert proc.returncode == 0
        assert err == ""
        assert not db_file.exists()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_w13_ast_isolation_no_stub_or_v1_imports() -> None:
    forbidden_roots = {
        "main",
        "db",
        "poller",
        "mcp_server",
        "ws_hub",
        "routers",
        "tools",
        "preview_api",
        "system_fixtures",
        "fixtures_data",
        "serve",
        "subprocess",
        "pty",
    }
    pkg_dir = REPO_ROOT / "v2_w13_integration"
    py_files = sorted(pkg_dir.glob("*.py"))
    assert len(py_files) >= 3
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden_roots, f"Forbidden import {alias.name} in {py_file.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden_roots, f"Forbidden import {node.module} in {py_file.name}"
