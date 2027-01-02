"""Wave 12 G2 real browser end-to-end qualification against disposable
`v2_ops_integration` server serving exact unmodified UX-002 static assets
over the real `OpsPreviewLedger` SQLite database and real `v2_coder_preview`
`FakeBinaryExecutor`.

Flows verified in real headless Chromium (Playwright):
1. Decide (`accept_bounded`) + verify UI status matches exact SQLite receipt + A1 Reopen
2. Blocked/failed brief accept refusal (403) + zero state mutation
3. Defer with revisit trigger + SQLite receipt match
4. Follow-on queue protection on cancel + atomic A3 follow-on linkage on submit
5. Stage standalone work + choose machine/coder (Rose policy-excluded)
6. Simulated auth challenge hold -> simulated expiry -> simulated verify (real WorkerAuthStateMachine)
7. Exact native identity resume, MCode resume refusal (HELD), real FakeBinaryExecutor NDJSON event,
   and cross-coder handoff preserving original session
8. Server-enforced scope switch (`restricted_contributor`): zero canary leakage across DOM/exports/deep-links
9. Stale CAS conflict (`409`) from browser session
10. Real OS subprocess restart + durable UI/SQLite history + idempotent retry across process restart
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time

import pytest
from playwright.sync_api import Page, sync_playwright

from v2_ops_integration import create_ops_integration_server
from v2_ops_preview.fixtures import RESTRICTED_CANARY_TOKEN

REPO_ROOT = Path(__file__).resolve().parents[2]
W12_ENV_UNSET = ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB", "RIALU_002_DB")


def _open_project_group(page: Page, project_uid: str) -> None:
    det = page.locator(f"details.project-group[data-project-uid='{project_uid}']")
    det.wait_for(state="visible", timeout=5000)
    if det.get_attribute("open") is None:
        det.locator("summary").click()
        page.wait_for_timeout(120)


def _sqlite_decision_rows(db_path: Path, brief_uid: str | None = None) -> list[dict]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        if brief_uid:
            rows = conn.execute(
                "SELECT * FROM ops_preview_decision_events WHERE brief_uid = ? ORDER BY recorded_at_utc ASC",
                (brief_uid,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM ops_preview_decision_events ORDER BY recorded_at_utc ASC"
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def _sqlite_work_intents(db_path: Path) -> list[dict]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM ops_preview_work_intents ORDER BY created_at_utc ASC").fetchall()]
    finally:
        conn.close()


def _sqlite_fake_events(db_path: Path, session_uid: str) -> list[dict]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        return [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM ops_integ_fake_events WHERE session_uid = ? ORDER BY event_seq ASC",
                (session_uid,),
            ).fetchall()
        ]
    finally:
        conn.close()


@pytest.fixture()
def browser_env(monkeypatch: pytest.MonkeyPatch):
    for k in W12_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    srv, comp = create_ops_integration_server(host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    page_errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_selector("#view-root h1", timeout=5000)
            yield page, port, comp, page_errors
            browser.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_browser_decide_reopen_defer_blocked_and_stale_cas(browser_env) -> None:
    page, port, comp, page_errors = browser_env

    # Initial authoritative count from OPS SQLite ledger: 11 unresolved brief actions, 172 scoped projects
    assert "11 unresolved brief actions" in page.locator(".page-subtitle").text_content()
    assert "172 scoped projects" in page.locator(".page-subtitle").text_content()

    # 1. Decide (`accept_bounded`) on brf_rialu_w9_001
    _open_project_group(page, "prj_rialu_001")
    page.locator("[data-open-decision='brf_rialu_w9_001']").click()
    page.wait_for_selector("#btn-accept", timeout=5000)
    page.fill("#decision-note", "Browser E2E offline engineering pass review.")
    page.click("#btn-accept")
    page.wait_for_selector("#reopen-decision-btn", timeout=5000)

    # Verify UI receipt matches exact SQLite receipt row!
    db_rows = _sqlite_decision_rows(comp.db_path, "brf_rialu_w9_001")
    assert len(db_rows) == 1
    acc_receipt = db_rows[0]["receipt_uid"]
    assert db_rows[0]["disposition"] == "accept_bounded"
    assert db_rows[0]["authority_conferred"] == 0
    assert db_rows[0]["dec001_state"] == "proposal"
    assert acc_receipt in page.locator("#drawer").text_content()
    assert "10 unresolved brief actions" in page.locator(".page-subtitle").text_content()

    # 2. Stale CAS conflict (409) from live browser fetch using old revision 1
    cas_res = page.evaluate(
        """async () => {
            const r = await fetch('/review-intents', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    request_uid: 'browser-stale-cas-1',
                    brief_uid: 'brf_rialu_w9_001',
                    expected_revision: 1,
                    evidence_ref: 'evd_rialu_w9_report',
                    disposition: 'reopen'
                })
            });
            return {status: r.status, body: await r.json()};
        }"""
    )
    assert cas_res["status"] == 409
    assert cas_res["body"]["status"] == "conflict"
    assert len(_sqlite_decision_rows(comp.db_path, "brf_rialu_w9_001")) == 1

    # 3. A1 Reopen appends new immutable event and restores attention count to 11
    page.click("#reopen-decision-btn")
    page.wait_for_selector("#btn-accept", timeout=5000)
    db_rows_after = _sqlite_decision_rows(comp.db_path, "brf_rialu_w9_001")
    assert [r["disposition"] for r in db_rows_after] == ["accept_bounded", "reopen"]
    assert db_rows_after[1]["receipt_uid"] in page.locator("#drawer").text_content()
    assert "11 unresolved brief actions" in page.locator(".page-subtitle").text_content()
    page.click("#drawer-close")

    # 4. Defer with revisit trigger on brf_rialu_r5_001
    _open_project_group(page, "prj_rialu_001")
    page.locator("[data-open-decision='brf_rialu_r5_001']").click()
    page.wait_for_selector("#btn-defer", timeout=5000)
    page.fill("#decision-revisit", "2027-01-08")
    page.fill("#decision-note", "Defer until next offline check.")
    page.click("#btn-defer")
    page.wait_for_selector("#reopen-decision-btn", timeout=5000)
    defer_rows = _sqlite_decision_rows(comp.db_path, "brf_rialu_r5_001")
    assert len(defer_rows) == 1
    assert defer_rows[0]["disposition"] == "defer"
    assert defer_rows[0]["revisit_at"].startswith("2027-01-08T00:00:00")
    assert defer_rows[0]["receipt_uid"] in page.locator("#drawer").text_content()
    assert "10 unresolved brief actions" in page.locator(".page-subtitle").text_content()
    page.click("#drawer-close")

    # 5. Blocked/failed brief accept refusal (UI hides accept button AND direct POST returns 403)
    _open_project_group(page, "prj_aire_001")
    page.locator("[data-open-decision='brf_aire_scale_001']").click()
    page.wait_for_selector("#accept-blocked-notice", timeout=5000)
    assert page.locator("#btn-accept").count() == 0
    denied_res = page.evaluate(
        """async () => {
            const r = await fetch('/review-intents', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    request_uid: 'browser-blocked-accept-1',
                    brief_uid: 'brf_aire_scale_001',
                    expected_revision: 1,
                    evidence_ref: 'evd_aire_scale_report',
                    disposition: 'accept_bounded'
                })
            });
            return {status: r.status, body: await r.json()};
        }"""
    )
    assert denied_res["status"] == 403
    assert denied_res["body"]["status"] == "denied"
    assert _sqlite_decision_rows(comp.db_path, "brf_aire_scale_001") == []
    assert page_errors == []


def test_browser_follow_on_stage_work_auth_resume_mcode_handoff_and_fake_event(browser_env) -> None:
    page, port, comp, page_errors = browser_env

    # 1. Follow-on queue protection on cancel, then atomic A3 commit on submit
    _open_project_group(page, "prj_aire_001")
    page.locator("[data-open-decision='brf_aire_scale_001']").click()
    page.wait_for_selector("#btn-follow-on", timeout=5000)
    page.click("#btn-follow-on")
    page.wait_for_selector("#lw-cancel", timeout=5000)
    # Verify Rose is policy-excluded (disabled) in machine selector
    assert page.locator("#lw-worker option[value='wrk_rose']").is_disabled()
    # Cancel -> brief MUST remain in Needs action!
    page.click("#lw-cancel")
    assert "11 unresolved brief actions" in page.locator(".page-subtitle").text_content()
    assert _sqlite_work_intents(comp.db_path) == []

    # Open again and submit atomic follow-on with coder=codex, worker=wrk_poppy
    _open_project_group(page, "prj_aire_001")
    page.locator("[data-open-decision='brf_aire_scale_001']").click()
    page.wait_for_selector("#btn-follow-on", timeout=5000)
    page.click("#btn-follow-on")
    page.wait_for_selector("#lw-submit", timeout=5000)
    page.select_option("#lw-coder", "codex")
    page.select_option("#lw-worker", "wrk_poppy")
    page.fill("#lw-instruction", "Repair scale gate deterministically and preserve prior report.")
    page.click("#lw-submit")
    # Transitions to Sessions drawer showing the staged held session
    page.wait_for_selector("#drawer:has-text('Work intent held')", timeout=5000)
    wis = _sqlite_work_intents(comp.db_path)
    assert len(wis) == 1
    assert wis[0]["status"] == "held"
    assert wis[0]["authority_conferred"] == 0
    assert wis[0]["dispatch_performed"] == 0
    assert wis[0]["receipt_uid"] in page.locator("#drawer").text_content()
    page.click("#drawer-close")

    # 2. Stage standalone work via global "+ Start work"
    page.click("#start-work-btn")
    page.wait_for_selector("#lw-submit", timeout=5000)
    page.select_option("#lw-project", "prj_rialu_001")
    page.fill("#lw-title", "W12-BROWSER-STAGED-001")
    page.fill("#lw-instruction", "Standalone read-only check on Poppy with AGY.")
    page.select_option("#lw-coder", "agy")
    page.select_option("#lw-worker", "wrk_poppy")
    page.select_option("#lw-profile", "read_only_review")
    page.click("#lw-submit")
    page.wait_for_selector("#drawer:has-text('Work intent held')", timeout=5000)
    assert len(_sqlite_work_intents(comp.db_path)) == 2
    page.click("#drawer-close")

    # 3. Simulated auth required -> expiry -> verified via Machines -> Poppy -> AGY
    page.click("#nav-machines")
    page.wait_for_selector("[data-machine-auth='wrk_poppy']", timeout=5000)
    page.click("[data-machine-auth='wrk_poppy']")
    page.wait_for_selector("[data-open-auth='agy']", timeout=5000)
    page.click("[data-open-auth='agy']")
    page.wait_for_selector("#auth-hold-btn", timeout=5000)

    # Request private challenge hold
    page.click("#auth-hold-btn")
    page.wait_for_selector("#auth-feedback:has-text('held')", timeout=5000)

    # Simulate verified sign-in, then simulate expiry -> verify session auth becomes expired
    page.click("#auth-verify-demo-btn")
    page.wait_for_selector("#auth-expire-demo-btn", timeout=5000)
    page.click("#auth-expire-demo-btn")
    page.wait_for_selector("#drawer:has-text('Expired')", timeout=5000)
    assert "expired" in page.locator("#drawer").text_content().lower()

    # Re-verify demo auth so AGY on Poppy can execute exact native resume & fake turn!
    page.click("#auth-verify-demo-btn")
    page.wait_for_selector("#auth-expire-demo-btn", timeout=5000)
    assert "Demo verified" in page.locator("#drawer").text_content()
    page.click("#drawer-close")

    # 4. Sessions: MCode native resume HELD, AGY exact native resume + real FakeBinaryExecutor event + handoff
    page.click("#nav-sessions")
    page.wait_for_selector("[data-open-session='ses_demo_mcode_001']", timeout=5000)

    # MCode resume must be HELD (unqualified headless native resume)
    page.locator("[data-open-session='ses_demo_mcode_001']").first.click()
    page.wait_for_selector("#sess-resume-prompt", timeout=5000)
    page.fill("#sess-resume-prompt", "Try MCode native resume")
    page.click("#sess-resume-form button[type='submit']")
    page.wait_for_selector("#session-feedback", timeout=5000)
    fb_text = page.locator("#session-feedback").text_content().lower()
    assert "held" in fb_text and "unqualified" in fb_text
    page.click("#drawer-close")

    # AGY exact native resume + real FakeBinaryExecutor NDJSON turn complete!
    page.locator("[data-open-session='ses_demo_cothu_001']").first.click()
    page.wait_for_selector("#sess-start-btn", timeout=5000)
    page.click("#sess-start-btn")
    page.wait_for_selector("#sess-turn-done-btn", timeout=5000)
    page.click("#sess-turn-done-btn")
    page.wait_for_selector("#sess-resume-form", timeout=5000)

    # Verify real FakeBinaryExecutor NDJSON events persisted in SQLite and rendered in UI!
    fake_evs = _sqlite_fake_events(comp.db_path, "ses_demo_cothu_001")
    kinds = {e["kind"] for e in fake_evs}
    assert "turn_completed" in kinds
    assert "checkpoint_reached" in kinds
    assert "session_init" in kinds
    assert comp.coder_bridge.executor.spawn_count >= 1
    assert "turn_completed" in page.locator("#drawer").text_content()

    # Cross-coder handoff from AGY/Poppy -> Codex/Iris creates NEW held session preserving original
    page.locator("details summary:has-text('Cross-coder')").click()
    page.select_option("#ho-coder", "codex")
    page.select_option("#ho-worker", "wrk_iris")
    page.click("#sess-handoff-form button[type='submit']")
    page.wait_for_selector("#drawer:has-text('Handoff lineage')", timeout=5000)
    drawer_text = page.locator("#drawer").text_content()
    assert "Handoff lineage" in drawer_text
    assert "ses_demo_cothu_001" in drawer_text
    page.click("#drawer-close")
    assert page_errors == []


def test_browser_no_cross_scope_canary_leak(browser_env) -> None:
    page, port, comp, page_errors = browser_env

    # Owner scope sees canary project
    assert RESTRICTED_CANARY_TOKEN in page.locator("#view-root").text_content()

    # Switch to restricted_contributor via Settings drawer
    page.click("#settings-btn")
    page.wait_for_selector("#set-scope", timeout=5000)
    page.select_option("#set-scope", "restricted_contributor")
    page.wait_for_function(
        "() => document.querySelector('#footer-scope')?.textContent.includes('Scoped contributor')",
        timeout=5000,
    )

    # Canary MUST be completely absent across Projects, Sessions, Incoming, and Export!
    assert "171 scoped projects" in page.locator(".page-subtitle").text_content()
    assert "10 unresolved brief actions" in page.locator(".page-subtitle").text_content()
    assert RESTRICTED_CANARY_TOKEN not in page.content()

    page.click("#nav-sessions")
    page.wait_for_selector("h1:has-text('Sessions')", timeout=5000)
    assert RESTRICTED_CANARY_TOKEN not in page.content()

    # Direct deep-link API probe returns 403
    idor = page.evaluate(
        """async () => {
            const r1 = await fetch('/briefs/brf_canary_restricted_001');
            const r2 = await fetch('/export?format=json');
            return {brief_status: r1.status, export_text: await r2.text()};
        }"""
    )
    assert idor["brief_status"] == 403
    assert RESTRICTED_CANARY_TOKEN not in idor["export_text"]
    assert page_errors == []


def test_browser_durable_history_and_idempotent_retry_across_real_process_restart(tmp_path: Path) -> None:
    """Launch real subprocess -> mutate via Chromium -> SIGINT -> relaunch on same disposable DB
    -> verify browser sees durable receipt + idempotent retry returns exact same receipt!"""
    db_file = tmp_path / "restart_e2e.db"
    clean_env = {k: v for k, v in os.environ.items() if k not in W12_ENV_UNSET}
    clean_env.update({"CUDA_VISIBLE_DEVICES": "", "TZ": "UTC", "RIALU_TEST": "1"})

    def _start_proc(reuse: bool) -> tuple[subprocess.Popen[str], int]:
        cmd = [
            sys.executable,
            "-W",
            "error::RuntimeWarning",
            "-m",
            "v2_ops_integration.app",
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--db-path",
            str(db_file),
        ]
        if reuse:
            cmd.append("--reuse-existing-db")
        proc = subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            env=clean_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert proc.stdout is not None
        line1 = proc.stdout.readline().strip()
        m = re.search(r"http://127\.0\.0\.1:(\d+)/", line1)
        assert m is not None, f"Unexpected launcher output: {line1!r}"
        return proc, int(m.group(1))

    def _stop_proc(proc: subprocess.Popen[str]) -> None:
        proc.send_signal(signal.SIGINT)
        _, err = proc.communicate(timeout=10)
        assert proc.returncode == 0, f"Non-zero exit: {proc.returncode}, stderr={err!r}"
        assert err == "", f"Unexpected stderr: {err!r}"

    # Process 1: execute browser decision + idempotent POST with fixed request_uid
    p1, port1 = _start_proc(reuse=False)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True)
            page = b.new_page(viewport={"width": 1440, "height": 900})
            page.goto(f"http://127.0.0.1:{port1}/", wait_until="domcontentloaded")
            page.wait_for_selector("#view-root h1", timeout=5000)
            first_post = page.evaluate(
                """async () => {
                    const r = await fetch('/api/ops/review-intents?scope=owner', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            request_uid: 'restart-idem-req-001',
                            brief_uid: 'brf_rialu_w9_001',
                            expected_revision: 1,
                            evidence_ref: 'evd_rialu_w9_report',
                            disposition: 'accept_bounded',
                            note: 'Recorded before process restart.'
                        })
                    });
                    return {status: r.status, body: await r.json()};
                }"""
            )
            assert first_post["status"] == 201
            receipt_1 = first_post["body"]["receipt_uid"]
            b.close()
    finally:
        _stop_proc(p1)

    assert db_file.exists()

    # Process 2: relaunch against the exact same disposable SQLite DB
    p2, port2 = _start_proc(reuse=True)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True)
            page = b.new_page(viewport={"width": 1440, "height": 900})
            page.goto(f"http://127.0.0.1:{port2}/", wait_until="domcontentloaded")
            page.wait_for_selector("#view-root h1", timeout=5000)

            # UI immediately reflects durable state across restart (10 unresolved, Decisions tab has receipt_1)
            assert "10 unresolved brief actions" in page.locator(".page-subtitle").text_content()
            page.click("[data-projects-tab='decisions']")
            page.wait_for_selector(".data-row", timeout=5000)
            assert receipt_1 in page.locator("#view-root").text_content()

            # Retry exact same request_uid + payload across process restart -> deduplicated exact receipt!
            retry_post = page.evaluate(
                """async () => {
                    const r = await fetch('/api/ops/review-intents?scope=owner', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            request_uid: 'restart-idem-req-001',
                            brief_uid: 'brf_rialu_w9_001',
                            expected_revision: 1,
                            evidence_ref: 'evd_rialu_w9_report',
                            disposition: 'accept_bounded',
                            note: 'Recorded before process restart.'
                        })
                    });
                    return {status: r.status, body: await r.json()};
                }"""
            )
            assert retry_post["status"] == 201
            assert retry_post["body"]["receipt_uid"] == receipt_1
            assert retry_post["body"]["deduplicated"] is True
            assert len(_sqlite_decision_rows(db_file, "brf_rialu_w9_001")) == 1
            b.close()
    finally:
        _stop_proc(p2)
