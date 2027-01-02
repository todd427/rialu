"""
tests/ops_preview/test_http_transport_and_vectors.py — Real loopback-only HTTP
transport tests executing all `ops-preview/0.1` conformance vectors (including
zero coverage and restricted canaries), malformed bodies, scope headers,
restart persistence, port collision (`EADDRINUSE`) without leaks, non-loopback
and unsafe path rejections, and subprocess SIGINT/SIGTERM cleanup.
"""

from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

from v2_ops_preview.app import create_ops_preview_server
from v2_ops_preview.contracts import (
    CONTRACT_VERSION,
    OpsPreviewPortInUseError,
)
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_PROJECT_UID,
    RESTRICTED_CANARY_TOKEN,
)
from v2_ops_preview.vectors import build_conformance_vectors

REPO_ROOT = Path(__file__).resolve().parents[2]


def _http_request(
    port: int,
    method: str,
    path: str,
    *,
    body: object | None = None,
    raw_bytes: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        hdrs = dict(headers or {})
        payload_bytes: bytes | None = None
        if raw_bytes is not None:
            payload_bytes = raw_bytes
            hdrs.setdefault("Content-Type", "application/json")
            hdrs["Content-Length"] = str(len(payload_bytes))
        elif body is not None:
            payload_bytes = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
            hdrs["Content-Length"] = str(len(payload_bytes))
        conn.request(method, path, body=payload_bytes, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8")
        return resp.status, json.loads(raw)
    finally:
        conn.close()


def _clean_env() -> dict[str, str]:
    env = {
        k: v for k, v in os.environ.items()
        if k not in {"RIALU_DB", "RIALU_DEMO_DB", "RIALU_002_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB"}
    }
    env["TZ"] = "UTC"
    env["RIALU_TEST"] = "1"
    env["CUDA_VISIBLE_DEVICES"] = ""
    return env


def test_all_conformance_vectors_over_real_loopback_http():
    vec_doc = build_conformance_vectors()
    assert vec_doc["contract_version"] == CONTRACT_VERSION
    assert len(vec_doc["vectors"]) >= 18

    for mode in ("default", "partial_scan", "zero_coverage"):
        mode_vectors = [v for v in vec_doc["vectors"] if v["coverage_mode"] == mode]
        server, _ = create_ops_preview_server(host="127.0.0.1", port=0, coverage_mode=mode)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            for vec in mode_vectors:
                status, data = _http_request(
                    port,
                    vec["method"],
                    vec["path"],
                    body=vec.get("request_body"),
                )
                assert status == vec["expected_http_status"], f"{vec['id']}: got {status} {data}"
                assert data["contract_version"] == CONTRACT_VERSION
                assert data["non_authoritative"] is True
                raw_text = json.dumps(data)

                checks = vec["expected_assertions"]
                if "min_project_count" in checks:
                    assert data["project_count"] >= checks["min_project_count"], vec["id"]
                if "coverage_completeness" in checks:
                    assert data["coverage"]["completeness"] == checks["coverage_completeness"], vec["id"]
                if "coverage_count" in checks:
                    assert data["coverage"]["count"] == checks["coverage_count"], vec["id"]
                if "coverage_total_known" in checks:
                    assert data["coverage"]["total_known"] == checks["coverage_total_known"], vec["id"]
                if "attention_count" in checks:
                    assert data["attention_count"] == checks["attention_count"], vec["id"]
                if "contains_project_uid" in checks:
                    assert any(p["project_uid"] == checks["contains_project_uid"] for p in data["projects"]), vec["id"]
                if "forbids_project_uid" in checks:
                    assert all(p["project_uid"] != checks["forbids_project_uid"] for p in data["projects"]), vec["id"]
                if "forbids_substring" in checks:
                    assert checks["forbids_substring"] not in raw_text, vec["id"]
                if "forbids_session_uid" in checks:
                    all_s = data.get("sessions", []) + data.get("simulated_sessions", [])
                    assert all(s["session_uid"] != checks["forbids_session_uid"] for s in all_s), vec["id"]
                if "simulated_mixed_into_real" in checks:
                    assert data["simulated_mixed_into_real"] is checks["simulated_mixed_into_real"], vec["id"]
                if checks.get("contains_observed_unknown_native_id"):
                    assert any(s["native_session_ref"] is None for s in data["sessions"]), vec["id"]
                if "worker_count" in checks:
                    assert len(data["workers"]) == checks["worker_count"], vec["id"]
                if checks.get("rose_policy_excluded"):
                    rose = next(w for w in data["workers"] if w["worker_uid"] == "wrk_rose")
                    assert rose["policy_excluded"] is True and rose["recommendation"]["eligible"] is False
                if checks.get("lava_stale_unknown_resources"):
                    lava = next(w for w in data["workers"] if w["worker_uid"] == "wrk_lava")
                    assert lava["freshness"] == "stale" and lava["resources"]["cpu_free_cores"] is None
                if "status" in checks:
                    assert data["status"] == checks["status"], vec["id"]
                if "authority_conferred" in checks:
                    assert data["authority_conferred"] == checks["authority_conferred"], vec["id"]
                if "dispatch_performed" in checks:
                    assert data["dispatch_performed"] is checks["dispatch_performed"], vec["id"]
                if "revision" in checks:
                    assert data["revision"] == checks["revision"], vec["id"]
                if checks.get("has_linked_intent_uid"):
                    assert data.get("linked_intent_uid", "").startswith("wrkint_"), vec["id"]
                if "binding_verified" in checks:
                    assert data["binding"]["binding_verified"] is checks["binding_verified"], vec["id"]
                if "fallback_to_latest_allowed" in checks:
                    assert data["binding"]["fallback_to_latest_allowed"] is checks["fallback_to_latest_allowed"]
                if "original_session_preserved" in checks:
                    assert data["original_session_preserved"] is checks["original_session_preserved"]
                if "real_challenge_url" in checks:
                    assert data["challenge_metadata"]["real_challenge_url"] is checks["real_challenge_url"]
                if "real_device_code" in checks:
                    assert data["challenge_metadata"]["real_device_code"] is checks["real_device_code"]
                if "credentials_logged" in checks:
                    assert data["challenge_metadata"]["credentials_logged"] is checks["credentials_logged"]
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=5)


def test_http_invalid_body_scope_headers_unknown_paths_and_restart(tmp_path: Path):
    db_file = tmp_path / "restart_http.db"
    server, backend = create_ops_preview_server(db_path=db_file, host="127.0.0.1", port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        # Health check
        st, h = _http_request(port, "GET", "/health")
        assert st == 200 and h["contract_version"] == CONTRACT_VERSION

        # Malformed JSON -> 400 contract POST envelope
        st, err = _http_request(port, "POST", "/review-intents", raw_bytes=b"{not-json")
        assert st == 400
        assert err["status"] == "denied"
        assert err["authority_conferred"] == 0
        assert err["dispatch_performed"] is False

        # Non-object JSON -> 400
        st, err2 = _http_request(port, "POST", "/work-intents", raw_bytes=b"[1, 2, 3]")
        assert st == 400 and err2["status"] == "denied"

        # Unknown GET & POST paths -> 404
        st, _ = _http_request(port, "GET", "/does-not-exist")
        assert st == 404
        st, err_p = _http_request(port, "POST", "/does-not-exist", body={"request_uid": "r_404"})
        assert st == 404 and err_p["status"] == "denied"

        # Scope via X-Preview-Scope header enforces restricted canary block
        st, err_hdr = _http_request(
            port,
            "GET",
            f"/portfolio/projects/{RESTRICTED_CANARY_PROJECT_UID}",
            headers={"X-Preview-Scope": "assistant"},
        )
        assert st == 403
        assert RESTRICTED_CANARY_TOKEN not in json.dumps(err_hdr)

        # Record a decision via HTTP, then stop server and restart on SAME disposable DB
        st, rec = _http_request(
            port,
            "POST",
            "/review-intents?scope=owner",
            body={
                "request_uid": "http_restart_req_1",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": 1,
                "evidence_ref": "evd_rialu_w9_report",
                "disposition": "accept_bounded",
                "note": "Saved over HTTP before restart.",
            },
        )
        assert st == 201
        saved_receipt = rec["receipt_uid"]
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=5)

    # Restart new HTTP server instance on the same disposable DB file
    server2, _ = create_ops_preview_server(
        db_path=db_file,
        host="127.0.0.1",
        port=0,
        reuse_existing_db=True,
    )
    port2 = server2.server_address[1]
    t2 = threading.Thread(target=server2.serve_forever, daemon=True)
    t2.start()
    try:
        st, decs = _http_request(port2, "GET", "/decisions?scope=owner&brief_uid=brf_rialu_w9_001")
        assert st == 200
        assert len(decs["decisions"]) == 1
        assert decs["decisions"][0]["receipt_uid"] == saved_receipt

        # Idempotent replay after HTTP restart returns exact same receipt!
        st, replay = _http_request(
            port2,
            "POST",
            "/review-intents?scope=owner",
            body={
                "request_uid": "http_restart_req_1",
                "brief_uid": "brf_rialu_w9_001",
                "expected_revision": 1,
                "evidence_ref": "evd_rialu_w9_report",
                "disposition": "accept_bounded",
                "note": "Saved over HTTP before restart.",
            },
        )
        assert st == 201
        assert replay["receipt_uid"] == saved_receipt
        assert replay["deduplicated"] is True
    finally:
        server2.shutdown()
        server2.server_close()
        t2.join(timeout=5)


def test_port_collision_eaddrinuse_cleanup_and_unsafe_launch_rejections(tmp_path: Path):
    # Occupy an ephemeral loopback TCP port
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    occupied_port = holder.getsockname()[1]
    db_candidate = tmp_path / "should_be_cleaned.db"
    try:
        # Programmatic call raises OpsPreviewPortInUseError and cleans up DB file!
        with pytest.raises(OpsPreviewPortInUseError) as exc_info:
            create_ops_preview_server(db_path=db_candidate, host="127.0.0.1", port=occupied_port)
        assert str(occupied_port) in exc_info.value.user_message
        assert not db_candidate.exists()

        # Subprocess CLI exits cleanly with code 1, actionable stderr, zero traceback!
        proc = subprocess.run(
            [
                sys.executable,
                "-W",
                "error::RuntimeWarning",
                "-m",
                "v2_ops_preview.app",
                "--host",
                "127.0.0.1",
                "--port",
                str(occupied_port),
                "--db-path",
                str(db_candidate),
            ],
            cwd=str(REPO_ROOT),
            env=_clean_env(),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 1
        assert "EADDRINUSE" in proc.stderr
        assert "Traceback" not in proc.stderr
        assert not db_candidate.exists()
    finally:
        holder.close()

    # Non-loopback host, invalid ports, unsafe paths, and forbidden env vars rejected
    with pytest.raises(ValueError):
        create_ops_preview_server(host="0.0.0.0", port=0)
    with pytest.raises(ValueError):
        create_ops_preview_server(host="127.0.0.1", port=-1)
    with pytest.raises(ValueError):
        create_ops_preview_server(host="127.0.0.1", port=70000)
    with pytest.raises(ValueError):
        create_ops_preview_server(db_path=REPO_ROOT / "bad.db", host="127.0.0.1", port=0)
    with pytest.raises(ValueError):
        create_ops_preview_server(db_path=tmp_path / "rialu.db", host="127.0.0.1", port=0)

    existing = tmp_path / "already_exists.db"
    existing.write_bytes(b"CANARY_DO_NOT_TOUCH")
    with pytest.raises(FileExistsError):
        create_ops_preview_server(db_path=existing, host="127.0.0.1", port=0)
    assert existing.read_bytes() == b"CANARY_DO_NOT_TOUCH"

    # CLI refuses forbidden env overrides leaving canary untouched
    for env_key in ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB"):
        bad_env = _clean_env()
        bad_env[env_key] = str(existing)
        proc = subprocess.run(
            [sys.executable, "-m", "v2_ops_preview.app", "--host", "127.0.0.1", "--port", "0"],
            cwd=str(REPO_ROOT),
            env=bad_env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 2
        assert env_key in proc.stderr
        assert existing.read_bytes() == b"CANARY_DO_NOT_TOUCH"


@pytest.mark.parametrize("stop_sig", [signal.SIGINT, signal.SIGTERM])
def test_subprocess_loopback_launch_walkthrough_and_clean_teardown(stop_sig: signal.Signals):
    proc = subprocess.Popen(
        [
            sys.executable,
            "-W",
            "error::RuntimeWarning",
            "-m",
            "v2_ops_preview.app",
            "--host",
            "127.0.0.1",
            "--port",
            "0",
        ],
        cwd=str(REPO_ROOT),
        env=_clean_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    bound_port: int | None = None
    db_path: Path | None = None
    try:
        assert proc.stdout is not None
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            line = proc.stdout.readline()
            if not line:
                break
            if "http://127.0.0.1:" in line:
                bound_port = int(line.split("http://127.0.0.1:")[1].split("/")[0])
            if "Disposable preview SQLite ledger:" in line:
                db_path = Path(line.split("Disposable preview SQLite ledger:")[1].strip())
            if bound_port is not None and db_path is not None:
                break

        assert bound_port is not None and db_path is not None
        assert db_path.exists()

        # Live loopback GET /portfolio & GET /workers & W9 bridge check
        st, port_data = _http_request(bound_port, "GET", "/portfolio?scope=owner")
        assert st == 200 and port_data["project_count"] == 172
        st, wrk_data = _http_request(bound_port, "GET", "/workers?scope=owner")
        assert st == 200 and len(wrk_data["workers"]) == 7
        st, p04a = _http_request(bound_port, "GET", "/workspace-bridge/p04a?scope=owner")
        assert st == 200 and p04a["auto_intervention_allowed"] is False

        # Send SIGINT or SIGTERM and verify clean exit + full disposable temp dir cleanup!
        proc.send_signal(stop_sig)
        _, stderr = proc.communicate(timeout=10)
        assert proc.returncode == 0, f"stderr={stderr}"
        assert "RuntimeWarning" not in stderr
        assert not db_path.exists()
        assert not db_path.parent.exists()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
