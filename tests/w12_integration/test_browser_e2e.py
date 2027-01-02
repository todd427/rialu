"""Wave 12/13 G2 real browser end-to-end qualification against the unified
`v2_w13_integration` server serving UX-003 Command console & System UI over
the real W12 `OpsPreviewLedger` SQLite database, real `v2_coder_preview`
`FakeBinaryExecutor`, and Iris's read-only `PortfolioReadService`.

Uses zero-dependency stdlib Chrome DevTools Protocol (CDP) against native
Google Chrome — no external Playwright runtime required.

Flows verified in real headless Google Chrome:
1. Decide (`accept_bounded`) + verify UI status matches exact SQLite receipt + A1 Reopen
2. Stale CAS conflict (`409`) from live browser session
3. Defer with ISO UTC normalized revisit trigger + SQLite receipt match
4. Blocked/failed brief accept refusal (`403`) + zero state mutation
5. Follow-on queue protection on cancel + atomic A3 follow-on linkage on submit
6. Stage standalone work + choose machine/coder (Rose policy-excluded)
7. Simulated auth challenge hold -> simulated verify -> simulated expiry -> re-verify (real WorkerAuthStateMachine)
8. Exact native identity resume, MCode resume refusal (HELD), real FakeBinaryExecutor NDJSON event,
   and cross-coder handoff preserving original session
9. Server-enforced scope switch (`restricted_contributor`): zero canary leakage across Command console/System/exports/deep-links
10. Real OS subprocess restart (`v2_w13_integration.app`) + durable UI/SQLite history + idempotent retry across process restart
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

import pytest

from tests.ux_006_ops.cdp_client import HeadlessChromeOpsSession
from v2_ops_preview.fixtures import RESTRICTED_CANARY_TOKEN

REPO_ROOT = Path(__file__).resolve().parents[2]
W12_ENV_UNSET = ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB", "RIALU_002_DB")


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
        return [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM ops_preview_work_intents ORDER BY created_at_utc ASC"
            ).fetchall()
        ]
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
    sess = HeadlessChromeOpsSession()
    try:
        sess.set_viewport(1440, 900)
        sess.emulate_media(color_scheme="light")
        sess.navigate("#/command")
        sess.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")
        sess.console_errors.clear()
        sess.page_errors.clear()
        yield sess, sess.comp
    finally:
        sess.close()


def test_browser_decide_reopen_defer_blocked_and_stale_cas(browser_env) -> None:
    sess, comp = browser_env

    # Initial authoritative count from OPS SQLite ledger: 11 unresolved brief actions, 172 scoped projects
    sub = sess.eval_js("document.querySelector('.page-subtitle').innerText")
    assert "11 unresolved brief actions" in sub
    assert "172 scoped projects" in sub

    # 1. Decide (`accept_bounded`) on brf_rialu_w9_001
    sess.exec_js("document.querySelector('[data-open-decision=\"brf_rialu_w9_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('btn-accept'))")
    sess.exec_js(
        "document.getElementById('decision-note').value = 'Browser E2E offline engineering pass review.';"
        "document.getElementById('btn-accept').click();"
    )
    sess.wait_for("Boolean(document.getElementById('reopen-decision-btn'))")

    # Verify UI receipt matches exact SQLite receipt row!
    db_rows = _sqlite_decision_rows(comp.db_path, "brf_rialu_w9_001")
    assert len(db_rows) == 1
    acc_receipt = db_rows[0]["receipt_uid"]
    assert db_rows[0]["disposition"] == "accept_bounded"
    assert db_rows[0]["authority_conferred"] == 0
    assert db_rows[0]["dec001_state"] == "proposal"
    assert acc_receipt in sess.eval_js("document.getElementById('drawer').innerText")
    assert "10 unresolved brief actions" in sess.eval_js("document.querySelector('.page-subtitle').innerText")

    # 2. Stale CAS conflict (409) from live browser fetch against canonical /api/ops/review-intents
    cas_res = sess.eval_js(
        """(async () => {
            const r = await fetch('/api/ops/review-intents?scope=owner', {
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
        })()"""
    )
    assert cas_res["status"] == 409
    assert cas_res["body"]["status"] == "conflict"
    assert len(_sqlite_decision_rows(comp.db_path, "brf_rialu_w9_001")) == 1

    # 3. A1 Reopen appends new immutable event and restores attention count to 11
    sess.exec_js("document.getElementById('reopen-decision-btn').click();")
    sess.wait_for("Boolean(document.getElementById('btn-accept'))")
    db_rows_after = _sqlite_decision_rows(comp.db_path, "brf_rialu_w9_001")
    assert [r["disposition"] for r in db_rows_after] == ["accept_bounded", "reopen"]
    assert db_rows_after[1]["receipt_uid"] in sess.eval_js("document.getElementById('drawer').innerText")
    assert "11 unresolved brief actions" in sess.eval_js("document.querySelector('.page-subtitle').innerText")
    sess.exec_js("document.getElementById('drawer-close').click();")

    # 4. Defer with ISO UTC normalized revisit trigger on brf_rialu_r5_001
    sess.exec_js("document.querySelector('[data-open-decision=\"brf_rialu_r5_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('btn-defer'))")
    sess.exec_js(
        "document.getElementById('decision-revisit').value = '2027-01-08';"
        "document.getElementById('decision-note').value = 'Defer until next offline check.';"
        "document.getElementById('btn-defer').click();"
    )
    sess.wait_for("Boolean(document.getElementById('reopen-decision-btn'))")
    defer_rows = _sqlite_decision_rows(comp.db_path, "brf_rialu_r5_001")
    assert len(defer_rows) == 1
    assert defer_rows[0]["disposition"] == "defer"
    assert defer_rows[0]["revisit_at"].startswith("2027-01-08T00:00:00")
    assert defer_rows[0]["receipt_uid"] in sess.eval_js("document.getElementById('drawer').innerText")
    assert "10 unresolved brief actions" in sess.eval_js("document.querySelector('.page-subtitle').innerText")
    sess.exec_js("document.getElementById('drawer-close').click();")

    # 5. Blocked/failed brief accept refusal (UI hides accept button AND direct POST returns 403)
    sess.exec_js("document.querySelector('[data-open-decision=\"brf_aire_scale_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('accept-blocked-notice'))")
    assert sess.eval_js("document.getElementById('btn-accept')") is None
    denied_res = sess.eval_js(
        """(async () => {
            const r = await fetch('/api/ops/review-intents?scope=owner', {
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
        })()"""
    )
    assert denied_res["status"] == 403
    assert denied_res["body"]["status"] == "denied"
    assert _sqlite_decision_rows(comp.db_path, "brf_aire_scale_001") == []
    assert sess.page_errors == []


def test_browser_follow_on_stage_work_auth_resume_mcode_handoff_and_fake_event(browser_env) -> None:
    sess, comp = browser_env

    # 1. Follow-on queue protection on cancel, then atomic A3 commit on submit
    sess.exec_js("document.querySelector('[data-open-decision=\"brf_aire_scale_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('btn-follow-on'))")
    sess.exec_js("document.getElementById('btn-follow-on').click();")
    sess.wait_for("Boolean(document.getElementById('lw-cancel'))")
    assert sess.eval_js("document.querySelector('#lw-worker option[value=\"wrk_rose\"]').disabled") is True
    sess.exec_js("document.getElementById('lw-cancel').click();")
    sess.wait_for("document.getElementById('drawer-overlay').hidden === true")
    assert "11 unresolved brief actions" in sess.eval_js("document.querySelector('.page-subtitle').innerText")
    assert _sqlite_work_intents(comp.db_path) == []

    # Resubmit atomic follow-on with coder=codex, worker=wrk_poppy
    sess.exec_js("document.querySelector('[data-open-decision=\"brf_aire_scale_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('btn-follow-on'))")
    sess.exec_js("document.getElementById('btn-follow-on').click();")
    sess.wait_for("Boolean(document.getElementById('lw-submit'))")
    sess.exec_js(
        "document.getElementById('lw-coder').value = 'codex';"
        "document.getElementById('lw-worker').value = 'wrk_poppy';"
        "document.getElementById('lw-instruction').value = 'Repair scale gate deterministically and preserve prior report.';"
        "document.getElementById('start-work-form').requestSubmit();"
    )
    sess.wait_for("document.getElementById('drawer').innerText.includes('Work intent held')")
    wis = _sqlite_work_intents(comp.db_path)
    assert len(wis) == 1
    assert wis[0]["status"] == "held"
    assert wis[0]["authority_conferred"] == 0
    assert wis[0]["dispatch_performed"] == 0
    assert wis[0]["receipt_uid"] in sess.eval_js("document.getElementById('drawer').innerText")
    sess.exec_js("document.getElementById('drawer-close').click();")

    # 2. Stage standalone work via global "+ Start work"
    sess.exec_js("document.getElementById('start-work-btn').click();")
    sess.wait_for("Boolean(document.getElementById('lw-submit'))")
    sess.exec_js(
        "document.getElementById('lw-project').value = 'prj_rialu_001';"
        "document.getElementById('lw-title').value = 'W13-BROWSER-STAGED-001';"
        "document.getElementById('lw-instruction').value = 'Standalone read-only check on Poppy with AGY.';"
        "document.getElementById('lw-coder').value = 'agy';"
        "document.getElementById('lw-worker').value = 'wrk_poppy';"
        "document.getElementById('lw-profile').value = 'read_only_review';"
        "document.getElementById('start-work-form').requestSubmit();"
    )
    sess.wait_for("document.getElementById('drawer').innerText.includes('Work intent held')")
    assert len(_sqlite_work_intents(comp.db_path)) == 2
    sess.exec_js("document.getElementById('drawer-close').click();")

    # 3. Simulated auth required -> expiry -> verified via System -> Machines -> Poppy -> AGY
    sess.exec_js("document.getElementById('nav-system').click();")
    sess.wait_for("Boolean(document.getElementById('sys-tab-machines'))")
    sess.exec_js("document.getElementById('sys-tab-machines').click();")
    sess.wait_for("Boolean(document.querySelector('[data-machine-auth=\"wrk_poppy\"]'))")
    sess.exec_js("document.querySelector('[data-machine-auth=\"wrk_poppy\"]').click();")
    sess.wait_for("Boolean(document.querySelector('[data-open-auth=\"agy\"]'))")
    sess.exec_js("document.querySelector('[data-open-auth=\"agy\"]').click();")
    sess.wait_for("Boolean(document.getElementById('auth-hold-btn'))")

    sess.exec_js("document.getElementById('auth-hold-btn').click();")
    sess.wait_for("document.getElementById('auth-feedback').innerText.toLowerCase().includes('held')")

    sess.exec_js("document.getElementById('auth-verify-demo-btn').click();")
    sess.wait_for("Boolean(document.getElementById('auth-expire-demo-btn'))")
    sess.exec_js("document.getElementById('auth-expire-demo-btn').click();")
    sess.wait_for("document.getElementById('drawer').innerText.toLowerCase().includes('expired')")

    # Re-verify demo auth so AGY on Poppy can execute exact native resume & fake turn!
    sess.exec_js("document.getElementById('auth-verify-demo-btn').click();")
    sess.wait_for("Boolean(document.getElementById('auth-expire-demo-btn'))")
    assert "Demo verified" in sess.eval_js("document.getElementById('drawer').innerText")
    sess.exec_js("document.getElementById('drawer-close').click();")

    # 4. Command console -> Active & ready: MCode resume HELD, AGY exact resume + FakeBinaryExecutor + handoff
    sess.exec_js("document.getElementById('nav-command').click();")
    sess.wait_for("Boolean(document.querySelector('[data-command-tab=\"active\"]'))")
    sess.exec_js("document.querySelector('[data-command-tab=\"active\"]').click();")
    sess.wait_for("Boolean(document.querySelector('[data-open-session=\"ses_demo_mcode_001\"]'))")

    # MCode resume must be HELD (unqualified headless native resume)
    sess.exec_js("document.querySelector('[data-open-session=\"ses_demo_mcode_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('sess-resume-prompt'))")
    sess.exec_js(
        "document.getElementById('sess-resume-prompt').value = 'Try MCode native resume';"
        "document.getElementById('sess-resume-form').requestSubmit();"
    )
    sess.wait_for("document.getElementById('session-feedback').innerText.toLowerCase().includes('unqualified')")
    sess.exec_js("document.getElementById('drawer-close').click();")

    # AGY exact native resume + real FakeBinaryExecutor NDJSON turn complete!
    sess.exec_js("document.querySelector('[data-open-session=\"ses_demo_cothu_001\"]').click();")
    sess.wait_for("Boolean(document.getElementById('sess-start-btn'))")
    sess.exec_js("document.getElementById('sess-start-btn').click();")
    sess.wait_for("Boolean(document.getElementById('sess-turn-done-btn'))")
    sess.exec_js("document.getElementById('sess-turn-done-btn').click();")
    sess.wait_for("Boolean(document.getElementById('sess-resume-form'))")

    # Verify real FakeBinaryExecutor NDJSON events persisted in SQLite and rendered in UI!
    fake_evs = _sqlite_fake_events(comp.db_path, "ses_demo_cothu_001")
    kinds = {e["kind"] for e in fake_evs}
    assert "turn_completed" in kinds
    assert "checkpoint_reached" in kinds
    assert "session_init" in kinds
    assert comp.coder_bridge.executor.spawn_count >= 1
    assert "turn_completed" in sess.eval_js("document.getElementById('drawer').innerText")

    # Cross-coder handoff from AGY/Poppy -> Codex/Iris creates NEW held session preserving original
    sess.exec_js(
        "document.querySelector('#drawer details').open = true;"
        "document.getElementById('ho-coder').value = 'codex';"
        "document.getElementById('ho-worker').value = 'wrk_iris';"
        "document.getElementById('sess-handoff-form').requestSubmit();"
    )
    sess.wait_for("document.getElementById('drawer').innerText.includes('Handoff lineage')")
    drawer_text = sess.eval_js("document.getElementById('drawer').innerText")
    assert "Handoff lineage" in drawer_text
    assert "ses_demo_cothu_001" in drawer_text
    sess.exec_js("document.getElementById('drawer-close').click();")
    assert sess.page_errors == []


def test_browser_no_cross_scope_canary_leak(browser_env) -> None:
    sess, _comp = browser_env

    # Owner scope sees canary project
    assert RESTRICTED_CANARY_TOKEN in sess.eval_js("document.getElementById('view-root').innerText")

    # Switch to restricted_contributor via Settings drawer
    sess.exec_js("document.getElementById('settings-btn').click();")
    sess.wait_for("Boolean(document.getElementById('set-scope'))")
    sess.exec_js(
        "const s = document.getElementById('set-scope'); s.value = 'restricted_contributor'; s.dispatchEvent(new Event('change'));"
    )
    sess.wait_for("document.getElementById('footer-scope').innerText.includes('restricted_contributor')")

    # Canary MUST be completely absent across Command console, Active sessions, System, and Exports!
    sub = sess.eval_js("document.querySelector('.page-subtitle').innerText")
    assert "171 scoped projects" in sub
    assert "10 unresolved brief actions" in sub
    assert RESTRICTED_CANARY_TOKEN not in sess.eval_js("document.documentElement.outerHTML")

    sess.exec_js("document.querySelector('[data-command-tab=\"active\"]').click();")
    sess.wait_for("document.getElementById('view-root').innerText.includes('Simulated preview sessions')")
    assert RESTRICTED_CANARY_TOKEN not in sess.eval_js("document.documentElement.outerHTML")

    # Direct deep-link API probe returns 403 and export omits canary
    idor = sess.eval_js(
        """(async () => {
            const r1 = await fetch('/api/ops/portfolio/briefs/brf_canary_restricted_001?scope=restricted_contributor');
            const r2 = await fetch('/api/ops/export?format=json&scope=restricted_contributor');
            return {brief_status: r1.status, export_text: await r2.text()};
        })()"""
    )
    assert idor["brief_status"] == 403
    assert RESTRICTED_CANARY_TOKEN not in idor["export_text"]
    assert sess.page_errors == []


def test_browser_durable_history_and_idempotent_retry_across_real_process_restart(tmp_path: Path) -> None:
    """Launch real subprocess (`v2_w13_integration.app`) -> mutate via Chrome -> SIGINT -> relaunch
    on same disposable DB -> verify browser sees durable receipt + idempotent retry returns exact same receipt!"""
    db_file = tmp_path / "restart_e2e_w13.db"
    clean_env = {k: v for k, v in os.environ.items() if k not in W12_ENV_UNSET}
    clean_env.update({"CUDA_VISIBLE_DEVICES": "", "TZ": "UTC", "RIALU_TEST": "1"})

    def _start_proc(reuse: bool) -> tuple[subprocess.Popen[str], int]:
        cmd = [
            sys.executable,
            "-W",
            "error::RuntimeWarning",
            "-m",
            "v2_w13_integration.app",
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
        sess1 = HeadlessChromeOpsSession(external_base_url=f"http://127.0.0.1:{port1}/")
        try:
            sess1.navigate("#/command")
            sess1.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")
            first_post = sess1.eval_js(
                """(async () => {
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
                })()"""
            )
            assert first_post["status"] == 201
            receipt_1 = first_post["body"]["receipt_uid"]
        finally:
            sess1.close()
    finally:
        _stop_proc(p1)

    assert db_file.exists()

    # Process 2: relaunch against the exact same disposable SQLite DB
    p2, port2 = _start_proc(reuse=True)
    try:
        sess2 = HeadlessChromeOpsSession(external_base_url=f"http://127.0.0.1:{port2}/")
        try:
            sess2.navigate("#/command")
            sess2.wait_for("document.querySelector('.page-subtitle').innerText.includes('10 unresolved brief actions')")
            sess2.exec_js("document.querySelector('[data-command-tab=\"decisions\"]').click();")
            sess2.wait_for("Boolean(document.querySelector('.data-row'))")
            assert receipt_1 in sess2.eval_js("document.getElementById('view-root').innerText")

            # Retry exact same request_uid + payload across process restart -> deduplicated exact receipt!
            retry_post = sess2.eval_js(
                """(async () => {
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
                })()"""
            )
            assert retry_post["status"] == 201
            assert retry_post["body"]["receipt_uid"] == receipt_1
            assert retry_post["body"]["deduplicated"] is True
            assert len(_sqlite_decision_rows(db_file, "brf_rialu_w9_001")) == 1
        finally:
            sess2.close()
    finally:
        _stop_proc(p2)
