"""Wave 12 G2 integration test suite: canonical `/api/ops/*` contract,
single SQLite ledger, real `v2_coder_preview` fake executor, explicit scope
mapping, atomic rollback, Iris read-model seam, launcher safety, and v1/v2
preservation invariants.
"""

from __future__ import annotations

import ast
import hashlib
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

import pytest

from v2_ops_integration import (
    DefaultSyntheticOpsReadModelProvider,
    OpsIntegrationComposition,
    PortfolioReadModelProvider,
    UX002_CONTRACT_DELTAS,
    UX002_STATIC_DIR,
    build_w12_conformance_vectors,
    create_ops_integration_server,
)
from v2_ops_integration.app import OpsIntegrationPortInUseError
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewSecretHygieneError,
    OpsPreviewValidationError,
)
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_BRIEF_UID,
    RESTRICTED_CANARY_PROJECT_UID,
    RESTRICTED_CANARY_TOKEN,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
W12_ENV_UNSET = ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB", "RIALU_002_DB")


def _http_json(
    port: int,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        req_headers = {"Accept": "application/json", **(headers or {})}
        raw_body = None
        if body is not None:
            raw_body = json.dumps(body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"
        conn.request(method, path, body=raw_body, headers=req_headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8")
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs, json.loads(raw)
    finally:
        conn.close()


def _http_raw(port: int, path: str) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        raw = resp.read()
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, hdrs, raw
    finally:
        conn.close()


@pytest.fixture()
def live_server(monkeypatch: pytest.MonkeyPatch):
    for k in W12_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    srv, comp = create_ops_integration_server(host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield port, comp
    finally:
        srv.shutdown()
        srv.server_close()


def test_exact_ux002_static_assets_and_no_json_store(live_server) -> None:
    port, comp = live_server
    # Zero UX-002 preview_api JSON store imported
    assert "preview_api" not in sys.modules
    # No transient JSON state files next to SQLite DB
    db_dir = comp.db_path.parent
    assert list(db_dir.glob("*.json")) == []
    assert comp.db_path.exists()

    # Exact byte-for-byte SHA-256 verification of pinned UX-002 static files
    for route, fname in (("/", "index.html"), ("/styles.css", "styles.css"), ("/app.js", "app.js")):
        status, hdrs, raw = _http_raw(port, route)
        assert status == 200
        expected_bytes = (UX002_STATIC_DIR / fname).read_bytes()
        assert raw == expected_bytes
        assert hdrs["x-ux002-static-sha256"] == hashlib.sha256(expected_bytes).hexdigest()


def test_explicit_scope_reconciliation_and_anti_escalation(live_server) -> None:
    port, comp = live_server
    # Owner sees 172 projects, 11 attention; restricted_contributor sees 171, 10, zero canary
    st_o, _, p_o = _http_json(port, "GET", "/api/ops/portfolio?scope=owner&view=all")
    st_rc, _, p_rc = _http_json(port, "GET", "/api/ops/portfolio?scope=restricted_contributor&view=all")
    st_a, _, p_a = _http_json(port, "GET", "/api/ops/portfolio?scope=assistant&view=all")
    assert st_o == st_rc == st_a == 200
    assert p_o["total_scoped_projects"] == 172
    assert p_rc["total_scoped_projects"] == 171
    assert p_a["total_scoped_projects"] == 171
    assert p_o["attention_count"] == 11
    assert p_rc["attention_count"] == 10
    assert RESTRICTED_CANARY_TOKEN not in json.dumps(p_rc)
    assert p_rc["scope"]["implicit_role_grant"] is False
    assert p_rc["scope"]["actor_role"] == "restricted_contributor"
    assert p_rc["scope"]["can_record_demo_decision"] is False
    assert p_a["scope"]["implicit_role_grant"] is False

    # Restricted contributor CANNOT accept_bounded (403 — no implicit role grant!)
    st_den, _, body_den = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=restricted_contributor",
        {
            "request_uid": "rc-accept-denied",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": "accept_bounded",
        },
    )
    assert st_den == 403
    assert body_den["status"] == "denied"
    assert body_den["authority_conferred"] == 0

    # Restricted contributor IDOR on canary brief/project returns 403
    st_b, _, _ = _http_json(
        port, "GET", f"/api/ops/portfolio/briefs/{RESTRICTED_CANARY_BRIEF_UID}?scope=restricted_contributor"
    )
    st_p, _, _ = _http_json(
        port, "GET", f"/api/ops/portfolio/projects/{RESTRICTED_CANARY_PROJECT_UID}?scope=restricted_contributor"
    )
    assert st_b == 403
    assert st_p == 403

    # Client-supplied role/authority escalation in body rejected with 403 and zero state mutation
    st_esc, _, body_esc = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=restricted_contributor",
        {
            "request_uid": "esc-attempt-1",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": "defer",
            "revisit_at": "2027-01-08T00:00:00Z",
            "actor_role": "owner",
            "grant_authority": True,
        },
    )
    assert st_esc == 403
    assert body_esc["authority_conferred"] == 0
    # Verify zero decision rows written
    assert comp.get_decisions("owner")["decisions"] == []


def test_a1_a2_a3_and_atomic_rollback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for k in W12_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    comp = OpsIntegrationComposition(tmp_path / "a123.db")
    try:
        # A2: observed sessions separated from simulated_sessions, unknown native ID stays None
        sess = comp.get_sessions("owner")
        assert sess["simulated_mixed_into_real"] is False
        assert len(sess["sessions"]) == 3
        assert len(sess["simulated_sessions"]) == 2
        obs_by_uid = {s["session_uid"]: s for s in sess["sessions"]}
        assert obs_by_uid["ses_obs_aire_py_001"]["native_session_ref"] is None
        assert all(not s["is_simulated"] for s in sess["sessions"])
        assert all(s["is_simulated"] for s in sess["simulated_sessions"])

        # A1: accept_bounded then reopen appends a new immutable event and restores attention
        c1, r1 = comp.post_review_intent(
            "owner",
            {
                "request_uid": "a1-accept",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": 1,
                "evidence_ref": "evd_rialu_w9_report",
                "disposition": "accept_bounded",
            },
        )
        assert c1 == 201 and r1["revision"] == 2 and r1["authority_conferred"] == 0
        assert comp.get_portfolio("owner")["attention_count"] == 10

        c2, r2 = comp.post_review_intent(
            "owner",
            {
                "request_uid": "a1-reopen",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": 2,
                "evidence_ref": "evd_rialu_w9_report",
                "disposition": "reopen",
            },
        )
        assert c2 == 201 and r2["revision"] == 3
        assert comp.get_portfolio("owner")["attention_count"] == 11
        hist = comp.get_decisions("owner", brief_uid="brf_rialu_w9_001")["decisions"]
        assert [h["disposition"] for h in hist] == ["accept_bounded", "reopen"]

        # A3: injected crash during follow_on rolls back BOTH decision event AND work_intent atomically!
        with pytest.raises(RuntimeError, match="injected_crash"):
            comp.post_review_intent(
                "owner",
                {
                    "request_uid": "a3-crash",
                    "brief_uid": "brf_aire_scale_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_aire_scale_report",
                    "disposition": "follow_on",
                    "follow_on_intent": {"instruction": "Must roll back", "coder": "agy", "worker": "wrk_poppy"},
                },
                fault_injector=lambda stage: (_ for _ in ()).throw(RuntimeError("injected_crash"))
                if stage == "after_follow_on_linkage"
                else None,
            )
        assert comp.get_decisions("owner", brief_uid="brf_aire_scale_001")["decisions"] == []
        assert comp.get_decisions("owner", brief_uid="brf_aire_scale_001")["work_intents"] == []
        assert comp.get_brief_detail("owner", "brf_aire_scale_001")["brief"]["revision"] == 1
        assert comp.get_portfolio("owner")["attention_count"] == 11

        # Clean A3 commit succeeds atomically
        c3, r3 = comp.post_review_intent(
            "owner",
            {
                "request_uid": "a3-ok",
                "brief_uid": "brf_aire_scale_001",
                "expected_revision": 1,
                "evidence_ref": "evd_aire_scale_report",
                "disposition": "follow_on",
                "follow_on_intent": {"instruction": "Fix scale gate", "coder": "codex", "worker": "wrk_poppy"},
            },
        )
        assert c3 == 201
        assert r3["linked_intent_uid"] is not None
        assert r3["linked_intent_receipt_uid"] is not None
        assert comp.get_portfolio("owner")["attention_count"] == 10
    finally:
        comp.close()


def test_real_fake_executor_events_redaction_and_auth_isolation(live_server) -> None:
    port, comp = live_server

    # 1. FakeBinaryExecutor on simulated session with secret redaction probe
    st, _, res = _http_json(
        port,
        "POST",
        "/api/ops/sessions/ses_demo_cothu_001/simulate-event?scope=owner",
        {
            "instruction": "Inspect logs and save checkpoint",
            "scenario": "secret_redaction_probe",
            "attempt_uid": "att-redact-01",
        },
    )
    assert st == 200
    assert res["executed"] is True
    fr = res["fake_result"]
    assert fr["outcome"] == "turn_completed"
    assert fr["child_cleanup_verified"] is True
    assert fr["scientific_verdict"] == "not_assessed"
    assert fr["authority_conferred"] == 0
    assert fr["total_redactions"] >= 2
    serialized = json.dumps(res)
    assert "sk-FAKESECRET99999999" not in serialized
    assert "fake_tok_SHOULD_REDACT_999" not in serialized

    # Verify persisted SQLite fake events also contain zero leaked secret sentinels
    events = comp.get_session_events("ses_demo_cothu_001")
    assert len(events) >= 5
    assert "sk-FAKESECRET99999999" not in json.dumps(events)

    # 2. FakeBinaryExecutor refused on observed (non-simulated) session (403)
    st_obs, _, _ = _http_json(
        port,
        "POST",
        "/api/ops/sessions/ses_obs_mini_aire_001/simulate-event?scope=owner",
        {"instruction": "Must fail on observed session"},
    )
    assert st_obs == 403

    # 3. Auth expiry on (wrk_poppy, agy) is worker-local — does NOT affect (wrk_lily, agy)!
    st_exp, _, r_exp = _http_json(
        port,
        "POST",
        "/api/ops/auth-intents?scope=owner",
        {
            "request_uid": "auth-exp-poppy-agy",
            "worker_uid": "wrk_poppy",
            "coder": "agy",
            "method": "provider_account",
            "action": "simulate_expire",
        },
    )
    assert st_exp == 201
    assert r_exp["auth_state_machine"]["state"] == "expired"
    assert r_exp["authority_conferred"] == 0

    _, _, workers = _http_json(port, "GET", "/api/ops/workers?scope=owner")
    w_by_uid = {w["worker_uid"]: w for w in workers["workers"]}
    assert w_by_uid["wrk_poppy"]["coder_matrix"]["agy"]["auth_status"] == "expired"
    assert w_by_uid["wrk_lily"]["coder_matrix"]["agy"]["auth_status"] == "verified_demo"

    # 4. Taisce vault_reference accepted cleanly on claude (opaque URI only); raw secret rejected (400)
    st_v, _, r_v = _http_json(
        port,
        "POST",
        "/api/ops/auth-intents?scope=owner",
        {
            "request_uid": "auth-vault-poppy-claude",
            "worker_uid": "wrk_poppy",
            "coder": "claude",
            "method": "vault_reference",
            "account_ref": "taisce://ref/poppy-claude-01",
            "action": "simulate_verify",
        },
    )
    assert st_v == 201
    assert r_v["auth_state_machine"]["state"] == "verified_demo"
    assert r_v["authority_conferred"] == 0

    st_sec, _, _ = _http_json(
        port,
        "POST",
        "/api/ops/auth-intents?scope=owner",
        {
            "request_uid": "auth-bad-secret",
            "worker_uid": "wrk_poppy",
            "coder": "claude",
            "method": "vault_reference",
            "api_key": "sk-NEVER-ACCEPT-RAW-SECRET",
        },
    )
    assert st_sec == 400


def test_iris_read_model_seam_and_vectors(live_server) -> None:
    port, comp = live_server
    assert isinstance(comp.read_model_provider, PortfolioReadModelProvider)
    st, _, seam = _http_json(port, "GET", "/api/ops/read-model-seam?scope=owner")
    assert st == 200
    assert seam["seam_version"] == "portfolio-read-seam/0.1"
    cats = [c["category"] for c in seam["categories"]]
    assert cats == ["worklog", "portfolio", "machines", "deployments", "sentinel", "budget_apis", "mnemos", "mcp"]
    assert all(c["placeholder_counted_as_parity"] is False for c in seam["categories"])

    st_d, _, deltas = _http_json(port, "GET", "/api/ops/ui-deltas")
    assert st_d == 200
    assert deltas["delta_count"] == len(UX002_CONTRACT_DELTAS) == 10

    # Full adapted Wave 12 conformance vector bundle
    vecs = build_w12_conformance_vectors()
    assert vecs["vector_count"] == 9
    assert vecs["authority_conferred"] == 0
    assert vecs["dispatch_performed"] is False


def test_port_safe_launcher_eaddrinuse_env_guards_and_sigint(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for k in W12_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)

    # Non-loopback host refused
    with pytest.raises(ValueError, match="non-loopback"):
        create_ops_integration_server(host="0.0.0.0", port=0)

    # Forbidden env var refused
    monkeypatch.setenv("RIALU_WORKSPACE_DB", "/tmp/forbidden.db")
    with pytest.raises(ValueError, match="RIALU_WORKSPACE_DB"):
        create_ops_integration_server(host="127.0.0.1", port=0)
    monkeypatch.delenv("RIALU_WORKSPACE_DB", raising=False)

    # EADDRINUSE clean error without modifying existing socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen(1)
        busy_port = occupied.getsockname()[1]
        with pytest.raises(OpsIntegrationPortInUseError):
            create_ops_integration_server(host="127.0.0.1", port=busy_port)

    # Real CLI subprocess launch + SIGINT teardown cleans up temp DB cleanly
    clean_env = {k: v for k, v in os.environ.items() if k not in W12_ENV_UNSET}
    clean_env.update({"CUDA_VISIBLE_DEVICES": "", "TZ": "UTC", "RIALU_TEST": "1"})
    proc = subprocess.Popen(
        [sys.executable, "-W", "error::RuntimeWarning", "-m", "v2_ops_integration.app", "--host", "127.0.0.1", "--port", "0"],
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
        assert "http://127.0.0.1:" in line1
        assert "/api/ops/health" in line2
        db_file = Path(line3.split(": ", 1)[1].strip())
        assert db_file.exists()
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=10)
        assert proc.returncode == 0
        assert err == ""
        assert not db_file.exists()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_preservation_invariants_and_ast_isolation(tmp_path: Path) -> None:
    # 1. Exact v1 active schema (23 tables) & opt-in v2 migrations (51 tables + 6 pinned checksums)
    import db as v1_db
    from db import init_db as init_v1_db
    from v2_records.migrations import apply_v2_migrations, record_v1_baseline_marker
    from v2_records.schema import V1_ACTIVE_TABLES

    db_file = tmp_path / "preserve_check.db"
    old_env = os.environ.get("RIALU_DB")
    os.environ["RIALU_DB"] = str(db_file)
    try:
        init_v1_db()
        conn = sqlite3.connect(str(db_file))
        v1_tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert v1_tables == set(V1_ACTIVE_TABLES)
        assert len(v1_tables) == 23
        record_v1_baseline_marker(conn, v1_db.MIGRATIONS)
        conn.commit()
        conn.close()

        apply_v2_migrations(db_file)
        conn = sqlite3.connect(str(db_file))
        v2_tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert len(v2_tables) == 51
        checksums = dict(
            conn.execute("SELECT version, checksum FROM schema_migrations ORDER BY version").fetchall()
        )
        conn.close()
        assert len(checksums) == 6
        assert checksums["v1_baseline_029"].startswith("sha256:dad17b37")
        assert checksums["v2_001_slug_history_and_aliases"].startswith("sha256:4346aa9f")
        assert checksums["v2_002_unified_portfolio_and_execution"].startswith("sha256:7c295683")
        assert checksums["v2_003_events_corrections_outbox"].startswith("sha256:d8c88c56")
        assert checksums["v2_004_dec001_decision_seam"].startswith("sha256:cefcbb67")
        assert checksums["v2_005_legacy_v1_backfill"].startswith("sha256:61c7049e")
    finally:
        if old_env is not None:
            os.environ["RIALU_DB"] = old_env
        else:
            os.environ.pop("RIALU_DB", None)

    # 2. v1 FastAPI OpenAPI / WS / MCP surface untouched
    import main as v1_main

    http_paths = set(v1_main.app.openapi()["paths"].keys())
    ws_routes = [r.path for r in v1_main.app.routes if r.__class__.__name__ == "APIWebSocketRoute"]
    assert len(http_paths) == 87
    assert len(ws_routes) == 5
    assert not any("v2_ops_integration" in p or "ops-preview" in p for p in http_paths)

    # 3. AST isolation of v2_ops_integration/*.py
    forbidden_roots = {
        "main",
        "db",
        "poller",
        "mcp_server",
        "ws_hub",
        "routers",
        "tools",
        "preview_api",
        "subprocess",
        "pty",
    }
    pkg_dir = REPO_ROOT / "v2_ops_integration"
    for py_file in sorted(pkg_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden_roots, f"Forbidden import {alias.name} in {py_file.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden_roots, f"Forbidden import {node.module} in {py_file.name}"
