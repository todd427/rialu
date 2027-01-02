"""API contract, isolation, idempotency, concurrency, scope, System parity, and restart tests for ux/rialu-006-ops/.

Run via:
    CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python3 -m unittest discover -s tests/ux_006_ops -v
"""

from __future__ import annotations

import importlib.util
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


def _load_ops_stub_modules():
    """Load legacy UX-003 stub modules cleanly without colliding with tests/ux_006/serve."""
    inserted = False
    if str(OPS_DIR) not in sys.path:
        sys.path.insert(0, str(OPS_DIR))
        inserted = True
    try:
        fix_spec = importlib.util.spec_from_file_location("ux_rialu_006_ops_fixtures_data", OPS_DIR / "fixtures_data.py")
        assert fix_spec is not None and fix_spec.loader is not None
        fix_mod = importlib.util.module_from_spec(fix_spec)
        sys.modules["ux_rialu_006_ops_fixtures_data"] = fix_mod
        fix_spec.loader.exec_module(fix_mod)

        srv_spec = importlib.util.spec_from_file_location("ux_rialu_006_ops_serve", OPS_DIR / "serve.py")
        assert srv_spec is not None and srv_spec.loader is not None
        srv_mod = importlib.util.module_from_spec(srv_spec)
        sys.modules["ux_rialu_006_ops_serve"] = srv_mod
        srv_spec.loader.exec_module(srv_mod)
        return fix_mod.API_VERSION, fix_mod.RESTRICTED_CANARY_TOKEN, srv_mod.create_server
    finally:
        # Never leak standalone UX stub top-level names into sys.modules for other test suites
        for leaked in ("preview_api", "fixtures_data", "system_fixtures", "serve"):
            sys.modules.pop(leaked, None)
        if inserted and str(OPS_DIR) in sys.path:
            sys.path.remove(str(OPS_DIR))


API_VERSION, RESTRICTED_CANARY_TOKEN, create_server = _load_ops_stub_modules()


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
    """Verify strict isolation, zero production imports, zero CDN assets, loopback-only bind, and port fallback."""

    def test_no_production_imports_cdn_or_secret_fields(self) -> None:
        expected = [
            "fixtures_data.py",
            "system_fixtures.py",
            "preview_api.py",
            "serve.py",
            "index.html",
            "styles.css",
            "system_views.js",
            "app.js",
        ]
        for fname in expected:
            fpath = OPS_DIR / fname
            self.assertTrue(fpath.exists(), f"Missing {fname}")
            text = fpath.read_text(encoding="utf-8")
            for forbidden in ("v2_workspace", "v2_records", "tools.v2_policy", "import db", "import main", "faire_hub"):
                self.assertNotIn(forbidden, text, f"Forbidden import/reference {forbidden} in {fname}")
            if fname in ("index.html", "app.js", "system_views.js"):
                self.assertNotIn('type="password"', text, f"Password field forbidden in {fname}")
                self.assertNotIn("cdn.jsdelivr.net", text, f"External CDN forbidden in {fname}")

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
    """Wave 12 reconciled OPS ops-preview/0.1 contract & Iris System read-model consumer tests."""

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

    def test_health_portfolio_scale_counts_and_aire_family(self) -> None:
        st_h, health = _http_json(self.base_url, "/health")
        self.assertEqual(st_h, 200)
        self.assertEqual(health["contract_version"], API_VERSION)
        self.assertEqual(health["authority_conferred"], 0)
        self.assertFalse(health["dispatch_performed"])

        st, data = _http_json(self.base_url, "/portfolio")
        self.assertEqual(st, 200)
        self.assertEqual(data["contract_version"], API_VERSION)
        self.assertTrue(data["non_authoritative"])
        self.assertGreaterEqual(data["project_count"], 165)
        self.assertEqual(data["project_count"], 168)
        self.assertEqual(data["attention_count"], 9)
        self.assertNotEqual(data["attention_count"], data["project_count"])
        self.assertEqual(data["coverage"]["completeness"], "partial_window_incomplete")

        # Programme Aire includes all 5 named Aire-family projects
        st2, aire = _http_json(self.base_url, "/portfolio?programme_uid=aire")
        self.assertEqual(st2, 200)
        names = {p["name"] for p in aire["projects"]}
        for required in ("Aire", "ASM Core", "Aire-Python", "Aire Studio", "Mini-Aire"):
            self.assertIn(required, names)

    def test_review_intents_403_denied_reopen_a1_atomic_follow_on_a3_and_conflicts(self) -> None:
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
        self.assertFalse(r1["real_approval_granted"])
        self.assertFalse(r1["decision_event"]["downstream_gates_cleared"])
        self.assertIn("PASS_ENGINEERING", r1["decision_event"]["original_verdict_unchanged"])

        # 2. Idempotent retry -> exact same receipt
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

        # 5. Amendment A1: Reopen appends NEW immutable event, preserving prior disposition and verdict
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

        # 6. Wave 12 OPS contract: failed/blocked/unverified accept returns 403 denied with ZERO state change!
        for blocked_uid in ("brf-demo-scale", "brf-demo-comparator", "brf-mini-stale"):
            _, before = _http_json(self.base_url, f"/portfolio/briefs/{blocked_uid}")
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
            self.assertEqual(st_b, 403, f"{blocked_uid} must return 403 denied on accept_bounded")
            self.assertEqual(r_b["status"], "denied")
            _, after = _http_json(self.base_url, f"/portfolio/briefs/{blocked_uid}")
            self.assertEqual(before["brief"]["revision"], after["brief"]["revision"])
            self.assertEqual(before["brief"]["review_state"], after["brief"]["review_state"])

        # 7. Amendment A3: Atomic follow_on_intent rollback on Rose (403, zero state change), then success
        st_fo_bad, r_fo_bad = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-fo-atomic-rose",
                "brief_uid": "brf-demo-scale",
                "expected_revision": 1,
                "disposition": "follow_on",
                "follow_on_intent": {
                    "instruction": "Should roll back on policy-excluded Rose",
                    "coder": "agy",
                    "worker": "wrk-rose",
                    "permission_profile": "standard_coding",
                },
            },
        )
        self.assertEqual(st_fo_bad, 403)
        self.assertEqual(r_fo_bad["status"], "denied")
        _, scale_after_bad = _http_json(self.base_url, "/portfolio/briefs/brf-demo-scale")
        self.assertEqual(scale_after_bad["brief"]["revision"], 1)
        self.assertEqual(scale_after_bad["brief"]["review_state"], "needs_action")

        st_fo_ok, r_fo_ok = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-fo-atomic-ok",
                "brief_uid": "brf-demo-scale",
                "expected_revision": 1,
                "disposition": "follow_on",
                "note": "Atomic follow-on corrective plan.",
                "follow_on_intent": {
                    "instruction": "Fix save-transfer checkpoint drift without altering sealed gate.",
                    "coder": "auto",
                    "worker": "auto",
                    "permission_profile": "standard_coding",
                },
            },
        )
        self.assertEqual(st_fo_ok, 200)
        self.assertEqual(r_fo_ok["status"], "recorded_demo")
        self.assertTrue(r_fo_ok["linked_intent_receipt_uid"].startswith("rcpt-wrk-"))
        self.assertEqual(r_fo_ok["work_intent"]["status"], "held")
        self.assertEqual(r_fo_ok["brief_review_state"], "resolved_demo")

        # 8. Defer requires explicit revisit trigger (400 malformed)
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

    def test_work_intents_policy_rose_403_and_restart_persistence(self) -> None:
        # Rose is excluded by owner policy -> 403 denied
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
        self.assertEqual(st_rose, 403)
        self.assertEqual(r_rose["status"], "denied")

        # Submit held work intent & verify restart persistence on the same isolated state_dir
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

    def test_sessions_a2_separation_mcode_handoff_and_auth(self) -> None:
        # Amendment A2: `sessions` (observed real-equivalent with native_session_ref=None) separated from `simulated_sessions`
        st_s, sdata = _http_json(self.base_url, "/sessions")
        self.assertEqual(st_s, 200)
        self.assertFalse(sdata["simulated_mixed_into_real"])
        self.assertTrue(len(sdata["sessions"]) >= 1)
        self.assertTrue(all(s["native_session_ref"] is None and s["simulated"] is False for s in sdata["sessions"]))
        self.assertTrue(len(sdata["simulated_sessions"]) >= 3)
        self.assertTrue(all(s["simulated"] is True for s in sdata["simulated_sessions"]))

        # Exact resume on DEMO-001 (Poppy/AGY verified)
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

        # MCode headless resume held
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

        # Cross-coder handoff preserves original session & rejects Rose with 403
        st_ho_rose, _ = _http_json(
            self.base_url,
            "/session-intents",
            "POST",
            {
                "request_uid": "ses-ho-rose",
                "session_uid": "sess-demo-002",
                "expected_revision": 2,
                "operation": "handoff",
                "target_coder": "claude",
                "target_worker": "wrk-rose",
            },
        )
        self.assertEqual(st_ho_rose, 403)

        # Auth rejects raw secret fields (400) & supports user-action hold + verify
        st_sec, _ = _http_json(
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

    def test_scope_mapping_explicit_authorization_and_zero_canary_leak(self) -> None:
        # Owner preview sees canary
        _, p_owner = _http_json(self.base_url, "/portfolio")
        self.assertIn(RESTRICTED_CANARY_TOKEN, json.dumps(p_owner))

        # Switch to restricted_contributor (mapped to assistant vocabulary with explicit authorization semantics)
        st, _ = _http_json(self.base_url, "/preview/scope", "POST", {"scope": "restricted_contributor"})
        self.assertEqual(st, 200)

        # Preview assistant is NOT an implicit role grant -> accept_bounded denied 403!
        st_acc, r_acc = _http_json(
            self.base_url,
            "/review-intents",
            "POST",
            {
                "request_uid": "req-asst-accept",
                "brief_uid": "brf-demo-authority",
                "expected_revision": 1,
                "disposition": "accept_bounded",
            },
        )
        self.assertEqual(st_acc, 403)
        self.assertEqual(r_acc["status"], "denied")

        # Verify zero canary leak across ALL Command console & System endpoints and CSV exports
        for endpoint in (
            "/portfolio",
            "/sessions",
            "/decisions",
            "/workspace-bridge/ideas",
            "/workspace-bridge/research",
            "/incoming",
            "/export?format=json",
            "/export?format=md",
            "/decisions/export?format=json",
            "/system/worklog",
            "/system/projects",
            "/system/mnemos",
            "/system/export/projects.csv",
            "/system/export/worklog.csv",
        ):
            code, raw = _http_text(self.base_url, endpoint)
            self.assertEqual(code, 200, f"GET {endpoint} failed")
            self.assertNotIn(RESTRICTED_CANARY_TOKEN, raw, f"Canary leaked in {endpoint}")

        # Mnemos search in restricted scope must not leak canary doc
        st_mn, mn_res = _http_json(self.base_url, "/system/mnemos/search", "POST", {"query": "Vespera", "filter": "all"})
        self.assertEqual(st_mn, 200)
        self.assertNotIn(RESTRICTED_CANARY_TOKEN, json.dumps(mn_res))

        # Direct deep-link GET on canonical OPS paths returns 403
        st_b, _ = _http_json(self.base_url, "/portfolio/briefs/brf-restricted-canary")
        self.assertEqual(st_b, 403)
        st_p, _ = _http_json(self.base_url, "/portfolio/projects/prj-vespera-restricted")
        self.assertEqual(st_p, 403)

    def test_all_eight_system_categories_parity_and_mcp_manifest_reconciliation(self) -> None:
        # 1. Work log: stats, 30d/90d/1y series, manual add + delete, CSV exports
        st, wl = _http_json(self.base_url, "/system/worklog?days=30")
        self.assertEqual(st, 200)
        self.assertEqual(len(wl["commit_series"]), 30)
        st_add, added = _http_json(
            self.base_url,
            "/system/worklog",
            "POST",
            {"project_uid": "prj-rialu", "session_type": "code", "minutes": 45, "notes": "UX-003 API test"},
        )
        self.assertEqual(st_add, 200)
        eid = added["entry"]["entry_id"]
        st_del, _ = _http_json(self.base_url, f"/system/worklog/{eid}", "DELETE")
        self.assertEqual(st_del, 200)

        # 2. Projects: divergence, census, CRUD, milestone toggle, per-project commits
        st, sp = _http_json(self.base_url, "/system/projects")
        self.assertEqual(st, 200)
        self.assertGreaterEqual(sp["total_projects"], 165)
        self.assertIn("narrative_stale", sp["divergence"])
        st_pc, pc_json = _http_json(self.base_url, "/system/projects/prj-rialu/commits?days=30")
        self.assertEqual(st_pc, 200)
        self.assertEqual(len(pc_json["series"]), 30)

        # 3. Machines: Lily dual-GPU max (88, not mean 45), Daisy unknown temp (None), Lava intermittent
        st, sm = _http_json(self.base_url, "/system/machines")
        self.assertEqual(st, 200)
        by_slug = {w["slug"]: w for w in sm["workers"]}
        self.assertEqual(len(by_slug["lily"]["telemetry"]["gpus"]), 2)
        self.assertEqual(by_slug["lily"]["telemetry"]["gpu_pct"], 88)
        self.assertIsNone(by_slug["daisy"]["telemetry"]["cpu"]["temp_c"])
        self.assertTrue(by_slug["lava"]["telemetry"]["intermittent_by_design"])
        self.assertFalse(by_slug["rose"]["policy_eligible"])

        # 4. Deployments: infrastructure only + explicit Fónamh boundary
        st, sd = _http_json(self.base_url, "/system/deployments")
        self.assertEqual(st, 200)
        self.assertIn("Fónamh", sd["boundary_notice"])
        self.assertGreaterEqual(len(sd["services"]), 4)

        # 5. Sentinel: RFC 5737 IPs + strict IP syntax validation on lookup
        st, ss = _http_json(self.base_url, "/system/sentinel")
        self.assertEqual(st, 200)
        self.assertTrue(all(ip.startswith(("192.0.2.", "198.51.100.", "203.0.113.")) for ip in ss["blocklist"]))
        st_bad_ip, _ = _http_json(
            self.base_url, "/system/held-action", "POST", {"action": "sentinel_ip_lookup", "target": "../admin/secret"}
        )
        self.assertEqual(st_bad_ip, 400)

        # 6. Budget & APIs: reconciled EUR sum + CSV parser updates total_all_in_eur
        st, sb = _http_json(self.base_url, "/system/budget")
        self.assertEqual(st, 200)
        pc = sb["platform_costs"]
        self.assertAlmostEqual(
            pc["fly_eur"] + pc["railway_eur"] + pc["cloudflare_eur"] + pc["anthropic_30d_eur"],
            pc["total_all_in_eur"],
            places=2,
        )
        st_imp, imp = _http_json(
            self.base_url,
            "/system/budget/import-csv",
            "POST",
            {"csv_text": "input_tokens,output_tokens\n1000000,200000\n"},
        )
        self.assertEqual(st_imp, 200)
        self.assertEqual(imp["rows_parsed"], 1)
        _, sb2 = _http_json(self.base_url, "/system/budget")
        pc2 = sb2["platform_costs"]
        self.assertAlmostEqual(
            pc2["fly_eur"] + pc2["railway_eur"] + pc2["cloudflare_eur"] + pc2["anthropic_30d_eur"],
            pc2["total_all_in_eur"],
            places=2,
        )

        # 7. Mnemos: stats + search
        st, smn = _http_json(self.base_url, "/system/mnemos")
        self.assertEqual(st, 200)
        self.assertGreater(smn["stats"]["total"], 0)
        st_ms, ms_res = _http_json(self.base_url, "/system/mnemos/search", "POST", {"query": "Lily", "filter": "project"})
        self.assertEqual(st_ms, 200)
        self.assertGreaterEqual(len(ms_res["hits"]), 1)

        # 8. MCP: 14 manifest entries vs legacy 6, evidenced Ainm aliases -> 1 deployment, zero blind probes
        st, smcp = _http_json(self.base_url, "/system/mcp")
        self.assertEqual(st, 200)
        self.assertEqual(smcp["manifest_entry_count"], 14)
        self.assertEqual(len(smcp["entries"]), 14)
        self.assertEqual(smcp["legacy_v1_router_count"], 6)
        self.assertFalse(smcp["blind_probes_performed"])
        ainm = next(e for e in smcp["entries"] if e["server_id"] == "ainm")
        self.assertEqual({a["alias"] for a in ainm["client_aliases"]}, {"ainm-ay", "ainm3"})
        self.assertEqual(ainm["deployment_id"], "fly:ainm")
        timire = next(e for e in smcp["entries"] if e["server_id"] == "timire")
        self.assertEqual(timire["topology"], "local_mesh")
        self.assertTrue(all(e["health_status"] == "unknown" for e in smcp["entries"]))

        # Held consequential action returns held receipt & zero authority
        st_hold, hres = _http_json(self.base_url, "/system/held-action", "POST", {"action": "check_mcp_all"})
        self.assertEqual(st_hold, 200)
        self.assertEqual(hres["status"], "held")
        self.assertEqual(hres["authority_conferred"], 0)
        self.assertFalse(hres["dispatch_performed"])


if __name__ == "__main__":
    unittest.main()
