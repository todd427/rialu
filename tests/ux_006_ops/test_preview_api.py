"""API contract, isolation, idempotency, concurrency, scope, and restart tests for ux/rialu-006-ops/.

Run via:
    CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python3 -m unittest discover -s tests/ux_006_ops -v
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OPS_DIR = REPO_ROOT / "ux" / "rialu-006-ops"
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))

from fixtures_data import API_VERSION, RESTRICTED_CANARY_TOKEN  # noqa: E402
from serve import create_server  # noqa: E402


def _http_json(base_url: str, path: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base_url.rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _http_text(base_url: str, path: str) -> tuple[int, str]:
    req = urllib.request.Request(base_url.rstrip("/") + path, method="GET")
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        return resp.status, resp.read().decode("utf-8")


class TestIsolationAndLauncher(unittest.TestCase):
    """Verify strict isolation, zero production imports, loopback-only bind, and port fallback."""

    def test_no_production_imports_or_secret_fields(self) -> None:
        expected = [
            "fixtures_data.py",
            "preview_api.py",
            "serve.py",
            "index.html",
            "styles.css",
            "app.js",
        ]
        for fname in expected:
            fpath = OPS_DIR / fname
            self.assertTrue(fpath.exists(), f"Missing {fname}")
            text = fpath.read_text(encoding="utf-8")
            for forbidden in ("v2_workspace", "v2_records", "tools.v2_policy", "import db", "import main", "faire_hub"):
                self.assertNotIn(forbidden, text, f"Forbidden import/reference {forbidden} in {fname}")
            if fname in ("index.html", "app.js"):
                self.assertNotIn('type="password"', text, f"Password field forbidden in {fname}")

    def test_launcher_rejects_non_loopback(self) -> None:
        with self.assertRaises(ValueError):
            create_server(host="0.0.0.0", port=0)

    def test_launcher_port_fallback_avoids_collision(self) -> None:
        s1, _, d1, e1 = create_server(host="127.0.0.1", port=0)
        busy_port = s1.server_address[1]
        try:
            s2, _, d2, e2 = create_server(host="127.0.0.1", port=busy_port, port_fallback=True)
            try:
                self.assertNotEqual(s2.server_address[1], busy_port)
            finally:
                s2.server_close()
                if e2:
                    shutil.rmtree(d2, ignore_errors=True)
        finally:
            s1.server_close()
            if e1:
                shutil.rmtree(d1, ignore_errors=True)


class TestOpsPreviewContract(unittest.TestCase):
    """Full Wave 11 ops-preview/0.1 contract verification."""

    def setUp(self) -> None:
        self.state_dir = Path(tempfile.mkdtemp(prefix="rialu-ops-api-test-"))
        self.server, self.store, _, _ = create_server(host="127.0.0.1", port=0, state_dir=self.state_dir)
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.state_dir, ignore_errors=True)

    def test_portfolio_scale_counts_and_aire_family(self) -> None:
        st, data = _http_json(self.base_url, "/portfolio")
        self.assertEqual(st, 200)
        self.assertEqual(data["version"], API_VERSION)
        self.assertGreaterEqual(data["project_count"], 165)
        self.assertEqual(data["project_count"], 168)
        # Attention count counts brief actions (9 in owner_preview), NOT project count
        self.assertEqual(data["attention_count"], 9)
        self.assertNotEqual(data["attention_count"], data["project_count"])
        self.assertEqual(data["coverage"]["completeness"], "partial_window_incomplete")

        # Programme Aire includes all 5 named Aire-family projects
        st2, aire = _http_json(self.base_url, "/portfolio?programme=aire")
        self.assertEqual(st2, 200)
        names = {p["name"] for p in aire["projects"]}
        for required in ("Aire", "ASM Core", "Aire-Python", "Aire Studio", "Mini-Aire"):
            self.assertIn(required, names)

    def test_review_intents_accept_offline_refusal_defer_reopen_idempotency_conflict(self) -> None:
        # 1. Offline authority bounded accept: records demo disposition, never clears downstream gates
        st, r1 = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-auth-1",
                "brief_uid": "brf-demo-authority",
                "expected_revision": 1,
                "evidence_ref": "ev-auth-01",
                "disposition": "accept_bounded",
                "note": "Offline contract verified only.",
            },
        )
        self.assertEqual(st, 200)
        self.assertEqual(r1["status"], "recorded_demo")
        self.assertEqual(r1["authority_conferred"], 0)
        self.assertFalse(r1["dispatch_performed"])
        self.assertFalse(r1["decision_event"]["downstream_gates_cleared"])
        self.assertIn("PASS_ENGINEERING", r1["decision_event"]["original_verdict_unchanged"])

        # 2. Idempotent retry: same request_uid + same payload -> exact same receipt
        st_dup, r_dup = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-auth-1",
                "brief_uid": "brf-demo-authority",
                "expected_revision": 1,
                "evidence_ref": "ev-auth-01",
                "disposition": "accept_bounded",
                "note": "Offline contract verified only.",
            },
        )
        self.assertEqual(st_dup, 200)
        self.assertEqual(r_dup["receipt_uid"], r1["receipt_uid"])

        # 3. Same request_uid + different payload -> 409 conflict
        st_conf, r_conf = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-auth-1",
                "brief_uid": "brf-demo-authority",
                "expected_revision": 1,
                "evidence_ref": "ev-auth-01",
                "disposition": "decline",
                "note": "Changed payload!",
            },
        )
        self.assertEqual(st_conf, 409)
        self.assertEqual(r_conf["status"], "conflict")

        # 4. Stale revision conflict (brief is now at revision 2)
        st_stale, r_stale = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-auth-stale",
                "brief_uid": "brf-demo-authority",
                "expected_revision": 1,
                "disposition": "reopen",
            },
        )
        self.assertEqual(st_stale, 409)
        self.assertEqual(r_stale["status"], "conflict")

        # 5. Reopen appends a NEW immutable event, preserving prior disposition and verdict
        st_re, r_re = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-auth-reopen",
                "brief_uid": "brf-demo-authority",
                "expected_revision": 2,
                "disposition": "reopen",
                "note": "Reopening to inspect follow-on checklist.",
            },
        )
        self.assertEqual(st_re, 200)
        self.assertEqual(r_re["decision_event"]["event_type"], "reopened")
        self.assertEqual(r_re["brief_review_state"], "needs_action")
        _, decs = _http_json(self.base_url, "/decisions")
        self.assertEqual(decs["total_events"], 2)

        # 6. Refusal on failed/blocked/unverified briefs (cannot accept or relabel!)
        for blocked_uid in ("brf-demo-scale", "brf-demo-comparator", "brf-mini-stale"):
            st_b, r_b = _http_json(
                self.base_url,
                "/review-intents",
                "POST",
                {
                    "request_uid": f"req-bad-accept-{blocked_uid}",
                    "brief_uid": blocked_uid,
                    "expected_revision": 1,
                    "disposition": "accept_bounded",
                },
            )
            self.assertEqual(st_b, 422, f"{blocked_uid} must refuse accept_bounded")
            self.assertEqual(r_b["status"], "denied")

        # 7. Defer requires explicit revisit trigger
        st_def_bad, _ = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-def-no-date",
                "brief_uid": "brf-demo-core",
                "expected_revision": 1,
                "disposition": "defer",
            },
        )
        self.assertEqual(st_def_bad, 400)

        st_def_ok, r_def = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-def-ok",
                "brief_uid": "brf-demo-core",
                "expected_revision": 1,
                "disposition": "defer",
                "revisit_at": "2027-01-10",
                "note": "Wait for worker attestation.",
            },
        )
        self.assertEqual(st_def_ok, 200)
        self.assertEqual(r_def["decision_event"]["revisit_at"], "2027-01-10")

    def test_work_intents_policy_rose_follow_on_and_restart_persistence(self) -> None:
        # Rose is excluded by owner policy
        st_rose, r_rose = _http_json(
            self.base_url,
            "/work-intents",
            "POST",
            {
                "request_uid": "req-rose-1",
                "instruction": "Should be rejected on Rose",
                "coder": "agy",
                "worker": "wrk-rose",
                "permission_profile": "read_only_review",
            },
        )
        self.assertEqual(st_rose, 422)
        self.assertEqual(r_rose["status"], "denied")

        # Follow-on on blocked brief resolves attention ONLY once durable receipt created
        st_fo, r_fo = _http_json(
            self.base_url,
            "/work-intents",
            "POST",
            {
                "request_uid": "req-fo-scale",
                "project_uid": "prj-aire",
                "brief_uid": "brf-demo-scale",
                "brief_title": "DEMO-SCALE · fix",
                "instruction": "Fix save-transfer checkpoint drift without altering sealed gate.",
                "coder": "auto",
                "worker": "auto",
                "permission_profile": "standard_coding",
                "source_evidence_refs": ["ev-scale-01"],
                "expected_revision": 1,
                "resolve_brief_follow_on": True,
            },
        )
        self.assertEqual(st_fo, 200)
        self.assertEqual(r_fo["status"], "held")
        self.assertEqual(r_fo["authority_conferred"], 0)
        self.assertFalse(r_fo["dispatch_performed"])
        self.assertIsNotNone(r_fo["linked_decision"])

        # Verify restart persistence on the same isolated state_dir
        self.server.shutdown()
        self.server.server_close()
        self.server, self.store, _, _ = create_server(host="127.0.0.1", port=0, state_dir=self.state_dir)
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        _, sess = _http_json(self.base_url, "/sessions")
        self.assertTrue(any(wi["receipt_uid"] == r_fo["receipt_uid"] for wi in sess["held_work_intents"]))
        _, decs = _http_json(self.base_url, "/decisions")
        self.assertTrue(any(d["linked_work_receipt_uid"] == r_fo["receipt_uid"] for d in decs["decisions"]))

    def test_session_intents_exact_missing_mcode_handoff_and_auth_expiry(self) -> None:
        # 1. Exact resume on DEMO-001 (Poppy/AGY verified)
        st, r = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-res-1",
                "session_uid": "sess-demo-001",
                "expected_revision": 1,
                "operation": "resume",
                "instruction": "Verify checkpoint invariants",
            },
        )
        self.assertEqual(st, 200)
        self.assertEqual(r["status"], "recorded_demo")
        self.assertEqual(r["session"]["state"], "demo_running")

        # Queue follow-up & pause at safe checkpoint
        st_q, r_q = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-q-1",
                "session_uid": "sess-demo-001",
                "expected_revision": 2,
                "operation": "queue_followup",
                "instruction": "Summarise diff after turn ends",
            },
        )
        self.assertEqual(st_q, 200)
        self.assertEqual(r_q["session"]["queued_instruction"], "Summarise diff after turn ends")

        st_p, r_p = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-pause-1",
                "session_uid": "sess-demo-001",
                "expected_revision": 3,
                "operation": "pause_at_checkpoint",
            },
        )
        self.assertEqual(st_p, 200)
        self.assertEqual(r_p["session"]["state"], "paused")

        # 2. MCode headless resume held (unsupported)
        st_mc, r_mc = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-mcode-1",
                "session_uid": "sess-demo-002",
                "expected_revision": 1,
                "operation": "resume",
                "instruction": "Attempt headless MCode resume",
            },
        )
        self.assertEqual(st_mc, 200)
        self.assertEqual(r_mc["status"], "held")
        self.assertIn("not qualified", r_mc["reason"].lower())

        # 3. Discovered unknown native identity held (never falls back to latest)
        st_unk, r_unk = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-unk-1",
                "session_uid": "disc-agent-01",
                "expected_revision": 0,
                "operation": "resume",
                "instruction": "Try resume unknown",
            },
        )
        self.assertEqual(st_unk, 200)
        self.assertEqual(r_unk["status"], "held")
        self.assertIn("unknown", r_unk["reason"].lower())

        # 4. Cross-coder / cross-worker handoff creates NEW session & preserves original
        st_ho, r_ho = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-ho-1",
                "session_uid": "sess-demo-002",
                "expected_revision": 2,
                "operation": "handoff",
                "target_coder": "claude",
                "target_worker": "wrk-poppy",
                "instruction": "Continue from MCode checkpoint on Poppy using Claude Code.",
            },
        )
        self.assertEqual(st_ho, 200)
        self.assertEqual(r_ho["status"], "held")
        self.assertEqual(r_ho["handoff_session"]["parent_session_uid"], "sess-demo-002")
        self.assertEqual(r_ho["handoff_session"]["coder"], "claude")
        self.assertEqual(r_ho["handoff_session"]["worker_uid"], "wrk-poppy")
        self.assertIsNone(r_ho["handoff_session"]["native_session_ref"])

        # 5. Auth expiry blocks resume on Iris/Codex; reject raw password/token fields
        st_sec, r_sec = _http_json(
            self.base_url,
            "/auth-intents",
            "POST",
            {
                "request_uid": "auth-bad-secret",
                "worker_uid": "wrk-iris",
                "coder": "codex",
                "method": "vault_reference",
                "api_key": "never-allowed",
            },
        )
        self.assertEqual(st_sec, 400)
        self.assertEqual(r_sec["status"], "denied")

        # User-action hold returns metadata with live_challenge_issued=False
        st_hold, r_hold = _http_json(
            self.base_url,
            "/auth-intents",
            "POST",
            {
                "request_uid": "auth-hold-1",
                "worker_uid": "wrk-iris",
                "coder": "codex",
                "method": "vault_reference",
                "account_ref": "taisce-ref:iris-codex",
                "action": "request_challenge",
            },
        )
        self.assertEqual(st_hold, 200)
        self.assertEqual(r_hold["status"], "held")
        self.assertFalse(r_hold["auth_record"]["challenge_metadata"]["live_challenge_issued"])

        # Simulated verify unblocks sess-demo-003 on Iris/Codex
        st_ver, r_ver = _http_json(
            self.base_url,
            "/auth-intents",
            "POST",
            {
                "request_uid": "auth-ver-1",
                "worker_uid": "wrk-iris",
                "coder": "codex",
                "method": "vault_reference",
                "account_ref": "taisce-ref:iris-codex",
                "action": "simulate_verify",
            },
        )
        self.assertEqual(st_ver, 200)
        self.assertEqual(r_ver["status"], "recorded_demo")

    def test_server_enforced_scope_restriction_zero_canary_leak(self) -> None:
        # Owner preview sees canary
        _, p_owner = _http_json(self.base_url, "/portfolio")
        self.assertIn(RESTRICTED_CANARY_TOKEN, json.dumps(p_owner))

        # Switch server scope to restricted_contributor
        st, _ = _http_json(self.base_url, "/preview/scope", "POST", {"scope": "restricted_contributor"})
        self.assertEqual(st, 200)

        # Verify zero canary leak across ALL GET endpoints and exports
        for endpoint in ("/portfolio", "/sessions", "/decisions", "/ideas", "/research", "/incoming", "/export?format=json", "/export?format=md"):
            code, raw = _http_text(self.base_url, endpoint)
            self.assertEqual(code, 200, f"GET {endpoint} failed")
            self.assertNotIn(RESTRICTED_CANARY_TOKEN, raw, f"Canary leaked in {endpoint}")

        # Counts reflect restricted scope (167 projects, 8 brief actions)
        _, p_res = _http_json(self.base_url, "/portfolio")
        self.assertEqual(p_res["project_count"], 167)
        self.assertEqual(p_res["attention_count"], 8)

        # Direct deep-link GET and POST on restricted UIDs are denied with 403
        st_b, _ = _http_json(self.base_url, "/briefs/brf-restricted-canary")
        self.assertEqual(st_b, 403)
        st_p, _ = _http_json(self.base_url, "/projects/prj-vespera-restricted")
        self.assertEqual(st_p, 403)
        st_post, r_post = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-tamper-scope",
                "brief_uid": "brf-restricted-canary",
                "expected_revision": 1,
                "disposition": "accept_bounded",
            },
        )
        self.assertEqual(st_post, 403)
        self.assertEqual(r_post["status"], "denied")


if __name__ == "__main__":
    unittest.main()
