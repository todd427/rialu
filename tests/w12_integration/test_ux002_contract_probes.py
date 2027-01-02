"""Wave 12 G2 frozen interface incompatibility probes documenting the exact
10 Tulip-owned contract deltas (`TULIP-DELTA-D1`..`D10`) between unmodified
UX-002 (`ux/rialu-006-ops/app.js`) and the canonical OPS `ops-preview/0.1`
API (`/api/ops/*`).

These probes prove we did NOT silently paper over UX-002 vs OPS-001 contract
differences or silently invent a second UI. Each probe sends raw UX-002 client
assumptions directly against canonical `/api/ops/*` and verifies the exact
contract gap owned by Tulip (`RIALU-006-UX-003`).
"""

from __future__ import annotations

import http.client
import json
import threading
from typing import Any

import pytest

from v2_ops_integration import UX002_CONTRACT_DELTAS, create_ops_integration_server

W12_ENV_UNSET = ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB", "RIALU_002_DB")


def _http_json(
    port: int,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        headers = {"Accept": "application/json"}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read().decode("utf-8"))
    finally:
        conn.close()


@pytest.fixture()
def canon_server(monkeypatch: pytest.MonkeyPatch):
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


def test_probe_d1_a2_sessions_key_inversion(canon_server) -> None:
    """TULIP-DELTA-D1: Canonical `/api/ops/sessions` puts observed sessions in `sessions`
    and simulated in `simulated_sessions`; UX-002 reads simulated from `sessions`."""
    port, _ = canon_server
    st, data = _http_json(port, "GET", "/api/ops/sessions?scope=owner")
    assert st == 200
    assert "simulated_sessions" in data
    assert "discovered_unknown_work" not in data  # UX-002 expects this key
    assert all(not s["is_simulated"] for s in data["sessions"])
    assert all(s["is_simulated"] for s in data["simulated_sessions"])


def test_probe_d2_d3_canonical_portfolio_envelope_and_scope_object(canon_server) -> None:
    """TULIP-DELTA-D2 & D3: Canonical `/api/ops/portfolio` returns structured `scope`
    object and `contract_version`, not string `scope` + `scope_meta` + `all_project_options`."""
    port, _ = canon_server
    st, data = _http_json(port, "GET", "/api/ops/portfolio?scope=owner")
    assert st == 200
    assert isinstance(data["scope"], dict)  # UX-002 expects string scope + scope_meta
    assert "scope_meta" not in data
    assert "all_project_options" not in data
    assert "contract_version" in data
    assert "version" not in data


def test_probe_d4_date_only_revisit_rejected_on_canonical_api(canon_server) -> None:
    """TULIP-DELTA-D4: UX-002 sends date-only `revisit_at: '2027-01-08'`; canonical
    `/api/ops/review-intents` strictly requires ISO-8601 UTC timestamp (400)."""
    port, _ = canon_server
    st, body = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "probe-d4-date-only",
            "brief_uid": "brf_rialu_r5_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_r5_report",
            "disposition": "defer",
            "revisit_at": "2027-01-08",
        },
    )
    assert st == 400
    assert body["status"] == "denied"


def test_probe_d4_denied_acceptance_is_403_not_422(canon_server) -> None:
    """TULIP-DELTA-D4: Wave 12 shared contract requires 403 for denied acceptance
    (UX-002 standalone preview_api returned 422)."""
    port, _ = canon_server
    st, body = _http_json(
        port,
        "POST",
        "/api/ops/review-intents?scope=owner",
        {
            "request_uid": "probe-d4-403",
            "brief_uid": "brf_aire_scale_001",
            "expected_revision": 1,
            "evidence_ref": "evd_aire_scale_report",
            "disposition": "accept_bounded",
        },
    )
    assert st == 403
    assert body["status"] == "denied"
    assert body["authority_conferred"] == 0


def test_probe_d5_canonical_work_intent_does_not_auto_resolve_brief(canon_server) -> None:
    """TULIP-DELTA-D5: Canonical `/api/ops/work-intents` stages a held work intent only;
    atomic brief follow-on resolution requires A3 `POST /api/ops/review-intents` (`follow_on`)."""
    port, _ = canon_server
    st, body = _http_json(
        port,
        "POST",
        "/api/ops/work-intents?scope=owner",
        {
            "request_uid": "probe-d5-wi",
            "project_uid": "prj_aire_001",
            "brief_uid": "brf_aire_scale_001",
            "instruction": "Investigate failed scale gate",
            "coder": "agy",
            "worker": "wrk_poppy",
            "permission_profile": "standard_coding",
            "resolve_brief_follow_on": True,
        },
    )
    assert st == 201
    assert "demo_session" not in body  # UX-002 expects demo_session on /work-intents
    # Brief brf_aire_scale_001 still needs attention because A3 follow_on was NOT called!
    _, port_after = _http_json(port, "GET", "/api/ops/portfolio?scope=owner")
    assert port_after["attention_count"] == 11


def test_probe_d7_d8_d9_d10_canonical_delta_catalog_complete(canon_server) -> None:
    """Verify canonical `/api/ops/ui-deltas` exposes all 10 explicit Tulip deltas D1..D10."""
    port, _ = canon_server
    st, data = _http_json(port, "GET", "/api/ops/ui-deltas")
    assert st == 200
    ids = [d["delta_id"] for d in data["deltas"]]
    assert ids == [f"TULIP-DELTA-D{i}" for i in range(1, 11)]
    assert len(UX002_CONTRACT_DELTAS) == 10
