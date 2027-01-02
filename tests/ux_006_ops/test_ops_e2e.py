"""Real Google Chrome E2E, accessibility, palette, responsive, two-mode & System parity tests
for the Wave 13 unified Rialú Command console & System application (`v2_w13_integration`
serving `ux/rialu-006-ops/` over the canonical W12 SQLite ledger + Iris `PortfolioReadService`).

Run via:
    CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python3 -m unittest discover -s tests/ux_006_ops -v
"""

from __future__ import annotations

import json
import re
import time
import unittest

try:
    from tests.ux_006_ops.cdp_client import HeadlessChromeOpsSession
except ImportError:  # pragma: no cover - standalone unittest discover from tests/ux_006_ops
    from cdp_client import HeadlessChromeOpsSession

CANARY = "CANARY-RESTRICTED-OPS-PREVIEW-991"


def _parse_rgb(css_color: str) -> tuple[int, int, int]:
    m = re.match(r"rgba?\((\d+),\s*(\d+),\s*(\d+)", css_color or "")
    if not m:
        raise ValueError(f"Unparseable CSS colour: {css_color!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def _contrast_ratio(fg_css: str, bg_css: str) -> float:
    def lum(rgb: tuple[int, int, int]) -> float:
        def ch(v: int) -> float:
            s = v / 255.0
            return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
        r, g, b = rgb
        return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)

    l1 = lum(_parse_rgb(fg_css))
    l2 = lum(_parse_rgb(bg_css))
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


class TestOpsWorkspaceE2E(unittest.TestCase):
    """Real Google Chrome end-to-end verification across unified W13 Command console, all 8 System tabs, palettes & reflow."""

    session: HeadlessChromeOpsSession

    @classmethod
    def setUpClass(cls) -> None:
        cls.session = HeadlessChromeOpsSession()
        cls.session.set_viewport(1440, 900)
        cls.session.emulate_media(color_scheme="light")
        cls.session.navigate("#/command")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.session.close()

    def setUp(self) -> None:
        assert self.session.comp is not None
        self.session.comp.reset_disposable_ledger()
        self.session.comp.set_active_preview_scope_name("owner")
        self.session.set_viewport(1440, 900)
        self.session.emulate_media(color_scheme="light", reduced_motion="no-preference")
        self.session.exec_js("window.localStorage.clear();")
        self.session.navigate("#/command")
        self.session.reload()
        self.session.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")
        self.session.console_errors.clear()
        self.session.page_errors.clear()

    def assertNoBrowserErrors(self) -> None:
        self.assertEqual(self.session.page_errors, [], f"Uncaught page errors: {self.session.page_errors}")
        self.assertEqual(self.session.console_errors, [], f"Console errors: {self.session.console_errors}")

    def test_01_two_primary_modes_command_console_default_and_widths(self) -> None:
        # Strictly TWO primary modes only: Command console (default) and System
        nav_labels = self.session.eval_js("[...document.querySelectorAll('.primary-nav .nav-btn')].map(b => b.textContent.trim())")
        self.assertEqual(nav_labels, ["Command console", "System"])
        self.assertEqual(self.session.eval_js("document.querySelector('h1').textContent.trim()"), "Command console")

        subtitle = self.session.eval_js("document.querySelector('.page-subtitle').innerText")
        self.assertIn("11 unresolved brief actions", subtitle)
        self.assertIn("172 scoped projects", subtitle)

        # Programme Aire dropdown contains Aire, ASM Core, Aire-Python, Aire Studio, Mini-Aire
        self.session.exec_js(
            "const s = document.getElementById('programme-filter'); s.value = 'aire'; s.dispatchEvent(new Event('change'));"
        )
        self.session.wait_for("document.querySelectorAll('#project-filter option').length < 60")
        proj_opts = self.session.eval_js(
            "[...document.querySelectorAll('#project-filter option')].map(o => o.textContent.trim())"
        )
        for name in ("Aire", "ASM Core", "Aire-Python", "Aire Studio", "Mini-Aire"):
            self.assertIn(name, proj_opts)

        # Reset to All programmes and check 44px visible action buttons without horizontal scroll at 1440/1280/1000
        self.session.exec_js(
            "const s = document.getElementById('programme-filter'); s.value = 'all'; s.dispatchEvent(new Event('change'));"
        )
        self.session.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")
        for width, height in [(1440, 900), (1280, 800), (1000, 800)]:
            self.session.set_viewport(width, height)
            metrics = self.session.eval_js(
                """(() => {
                    const btns = [...document.querySelectorAll('.btn-action-row')];
                    const first = btns[0].getBoundingClientRect();
                    return {
                        scrollW: document.documentElement.scrollWidth,
                        clientW: document.documentElement.clientWidth,
                        firstRight: first.right,
                        minHeight: Math.min(...btns.map(b => b.getBoundingClientRect().height))
                    };
                })()"""
            )
            self.assertLessEqual(metrics["scrollW"], metrics["clientW"] + 2, f"Horizontal overflow at {width}px")
            self.assertGreaterEqual(metrics["minHeight"], 44.0, f"Action button <44px at {width}px")
            self.assertLessEqual(metrics["firstRight"], width, f"Action button clipped at {width}px")
        self.assertNoBrowserErrors()

    def test_02_decision_drawer_accept_blocked_refusal_reopen_and_atomic_follow_on(self) -> None:
        # 1 click opens Decision Drawer on canonical brf_rialu_w9_001
        self.session.exec_js("document.querySelector('[data-open-decision=\"brf_rialu_w9_001\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('btn-accept'))")
        self.assertIn("NEVER clears downstream gates", self.session.eval_js("document.getElementById('drawer').innerText"))

        # Record bounded offline accept -> A1 reopen appends new immutable SQLite event
        self.session.exec_js("document.getElementById('decision-note').value = 'Offline scope verified'; document.getElementById('btn-accept').click();")
        self.session.wait_for("Boolean(document.getElementById('reopen-decision-btn'))")
        self.session.exec_js("document.getElementById('reopen-decision-btn').click();")
        self.session.wait_for("Boolean(document.getElementById('btn-accept'))")
        self.assertIn("Immutable decision history (2)", self.session.eval_js("document.getElementById('drawer').innerText"))

        self.session.press_key("Escape")
        self.session.wait_for("document.getElementById('drawer-overlay').hidden === true")

        # Blocked brief brf_aire_scale_001 cannot be accepted; cancelling follow-on leaves attention count intact
        before_count = self.session.eval_js("document.querySelector('.page-subtitle').innerText")
        self.session.exec_js("document.querySelector('[data-open-decision=\"brf_aire_scale_001\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('accept-blocked-notice'))")
        self.assertIsNone(self.session.eval_js("document.getElementById('btn-accept')"))

        self.session.exec_js("document.getElementById('btn-follow-on').click();")
        self.session.wait_for("Boolean(document.getElementById('lw-cancel'))")
        self.session.exec_js("document.getElementById('lw-cancel').click();")
        self.session.wait_for("document.getElementById('drawer-overlay').hidden === true")
        self.assertEqual(before_count, self.session.eval_js("document.querySelector('.page-subtitle').innerText"))

        # Submit atomic A3 follow-on -> resolves brief attention (11 -> 10) & opens linked session
        self.session.exec_js("document.querySelector('[data-open-decision=\"brf_aire_scale_001\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('btn-follow-on'))")
        self.session.exec_js("document.getElementById('btn-follow-on').click();")
        self.session.wait_for("Boolean(document.getElementById('start-work-form'))")
        self.session.exec_js("document.getElementById('start-work-form').requestSubmit();")
        self.session.wait_for("document.getElementById('drawer').innerText.includes('Work intent held')")
        self.session.press_key("Escape")
        self.session.exec_js("document.querySelector('[data-command-tab=\"attention\"]').click();")
        self.session.wait_for("document.querySelector('.page-subtitle').innerText.includes('10 unresolved brief actions')")
        self.assertNoBrowserErrors()

    def test_03_incoming_handoff_active_sessions_mcode_discovery_and_p04a(self) -> None:
        # Incoming chat handoff -> Start Work (Rose disabled by policy)
        self.session.exec_js("document.getElementById('incoming-btn').click();")
        self.session.wait_for("document.querySelectorAll('[data-use-handoff]').length >= 2")
        self.session.exec_js("document.querySelector('[data-use-handoff=\"ho_synth_aire_002\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('lw-worker'))")
        self.assertTrue(self.session.eval_js("document.querySelector('#lw-worker option[value=\"wrk_rose\"]').disabled"))
        self.session.exec_js("document.getElementById('start-work-form').requestSubmit();")
        self.session.wait_for("document.getElementById('drawer').innerText.includes('Work intent held')")
        self.session.press_key("Escape")

        # Active & ready tab inside Command console: MCode resume held, observed unknown session (A2), P04a alerts
        self.session.wait_for("Boolean(document.querySelector('[data-open-session=\"ses_demo_mcode_001\"]'))")
        self.session.exec_js("document.querySelector('[data-open-session=\"ses_demo_mcode_001\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('sess-resume-form'))")
        self.session.exec_js("document.getElementById('sess-resume-prompt').value = 'Try MCode resume'; document.getElementById('sess-resume-form').requestSubmit();")
        self.session.wait_for("document.getElementById('session-feedback').innerText.toLowerCase().includes('unqualified')")
        self.session.press_key("Escape")

        self.session.exec_js("document.querySelector('[data-discover=\"ses_obs_aire_py_001\"]').click();")
        self.session.wait_for("document.getElementById('drawer').innerText.includes('Native session ID unknown')")
        self.session.press_key("Escape")

        self.session.exec_js("document.querySelector('[data-p04a-exp]').click();")
        self.session.wait_for("document.body.innerText.includes('expected work demo')")
        self.assertNoBrowserErrors()

    def test_04_all_eight_system_categories_real_browser_walkthrough(self) -> None:
        # Switch to System primary mode backed by Iris's real PortfolioReadService
        self.session.exec_js("document.getElementById('nav-system').click();")
        self.session.wait_for("document.querySelectorAll('.sys-tab-btn').length === 8")
        sys_tabs = self.session.eval_js("[...document.querySelectorAll('.sys-tab-btn')].map(b => b.textContent.trim())")
        self.assertEqual(
            sys_tabs,
            ["Work log", "Projects", "Machines", "Deployments", "Sentinel", "Budget & APIs", "Mnemos", "MCP"],
        )

        # 1. Work log: SVG Build Activity chart + range toggle + held manual log control
        self.session.wait_for("Boolean(document.querySelector('#wl-build-chart svg'))")
        self.session.exec_js("document.querySelector('[data-wl-range=\"30\"]').click();")
        self.session.wait_for("document.getElementById('wl-build-chart').innerText.includes('Window: 30 days')")
        self.session.exec_js("document.querySelector('[data-held-action=\"log_manual_worklog\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('system-feedback')?.innerText.includes('authority_conferred = 0'))")

        # 2. Projects: divergence filter + 4 views (Cards/List/Kanban/Timeline using started_at) + expandable commit chart
        self.session.exec_js("document.getElementById('sys-tab-projects').click();")
        self.session.wait_for("Boolean(document.getElementById('sp-view-timeline'))")
        for view_id in ("sp-view-list", "sp-view-kanban", "sp-view-timeline", "sp-view-cards"):
            self.session.exec_js(f"document.getElementById('{view_id}').click();")
            time.sleep(0.06)
        self.session.exec_js("document.querySelector('[data-sp-expand]').click();")
        self.session.wait_for("Boolean(document.getElementById('sp-detail-card'))")

        # 3. Machines: 7 Firstlight floral hosts, Lily dual-GPU max 88%, unknown sensor != 0, Lava intermittent, Auth drawer
        self.session.exec_js("document.getElementById('sys-tab-machines').click();")
        self.session.wait_for("document.querySelectorAll('[data-sys-machine]').length === 7")
        m_txt = self.session.eval_js("document.getElementById('sys-body').innerText")
        for flower in ("🌼 Daisy", "🪻 Iris", "🌹 Rose", "🌋 Lava", "🪷 Lily", "🌺 Poppy", "🌷 Tulip"):
            self.assertIn(flower, m_txt)
        self.assertIn("scalar max = 88%", m_txt)
        self.assertIn("Unknown (≠ 0)", m_txt)
        self.assertIn("intermittent", m_txt.lower())
        self.session.exec_js("document.querySelector('[data-machine-auth=\"wrk_iris\"]').click();")
        self.session.wait_for("Boolean(document.querySelector('[data-open-auth=\"codex\"]'))")
        self.session.exec_js("document.querySelector('[data-open-auth=\"codex\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('auth-hold-btn'))")
        self.assertEqual(self.session.eval_js("document.querySelectorAll('input[type=\"password\"]').length"), 0)
        self.session.press_key("Escape")

        # 4. Deployments: Fly/Railway infra + Fónamh boundary notice
        self.session.exec_js("document.getElementById('sys-tab-deployments').click();")
        self.session.wait_for("Boolean(document.getElementById('fonamh-boundary-notice'))")
        self.assertIn("Fónamh", self.session.eval_js("document.getElementById('fonamh-boundary-notice').innerText"))

        # 5. Sentinel: score filter + RFC 5737 blocklist
        self.session.exec_js("document.getElementById('sys-tab-sentinel').click();")
        self.session.wait_for("document.getElementById('sys-body').innerText.includes('192.0.2.10')")
        self.session.exec_js("document.querySelector('[data-sent-score=\"80\"]').click();")
        self.session.wait_for("document.getElementById('sys-body').innerText.includes('Recent threat events')")

        # 6. Budget & APIs: reconciled EUR sum + offline read-only CSV preview parser + Suim USD/hr
        self.session.exec_js("document.getElementById('sys-tab-budget').click();")
        self.session.wait_for("Boolean(document.getElementById('bud-total-val'))")
        self.assertIn("€", self.session.eval_js("document.getElementById('bud-total-val').innerText"))
        self.assertIn("over_budget", self.session.eval_js("document.getElementById('sys-body').innerText"))

        # 7. Mnemos: stats + scoped read-only search
        self.session.exec_js("document.getElementById('sys-tab-mnemos').click();")
        self.session.wait_for("Boolean(document.getElementById('mn-search-form'))")
        self.session.exec_js("document.getElementById('mn-q').value = 'Aire'; document.getElementById('mn-search-form').requestSubmit();")
        self.session.wait_for("document.getElementById('mn-results-box').innerText.includes('ID:')")

        # 8. MCP: Iris evidence-based 14 logical servers / 15 evidenced deployments / 6 legacy / 8 missing / ainm-ay vs ainm3 unevidenced
        self.session.exec_js("document.getElementById('sys-tab-mcp').click();")
        self.session.wait_for("Boolean(document.getElementById('mcp-manifest-count'))")
        self.assertEqual(self.session.eval_js("document.getElementById('mcp-manifest-count').textContent.trim()"), "14")
        self.assertEqual(self.session.eval_js("document.getElementById('mcp-deployment-count').textContent.trim()"), "15")
        self.assertEqual(self.session.eval_js("document.getElementById('mcp-legacy-gap').textContent.trim()"), "6 / 8")
        mcp_txt = self.session.eval_js("document.getElementById('sys-body').innerText")
        self.assertIn("ainm-ay", mcp_txt)
        self.assertIn("dep_sprite_ainm-trial", mcp_txt)
        self.assertIn("ainm3", mcp_txt)
        self.assertIn("unevidenced", mcp_txt.lower())
        self.assertIn("local_mesh_systemd", mcp_txt)
        self.session.exec_js("document.querySelector('[data-held-action=\"check_mcp_all\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('system-feedback')?.innerText.includes('authority_conferred = 0'))")

        # Global '/' keyboard shortcut focuses search from System mode (DEF-UI-02 fixed!)
        self.session.press_key("/")
        self.assertEqual(self.session.eval_js("document.activeElement.id"), "global-search")
        # Keyboard skip-link & Tab focus check
        self.session.exec_js("document.querySelector('.skip-link').focus();")
        self.assertEqual(self.session.eval_js("document.activeElement.className"), "skip-link")
        self.session.press_key("Tab")
        self.assertEqual(self.session.eval_js("document.activeElement.id"), "brand-link")
        self.assertNoBrowserErrors()

    def test_05_ideas_research_and_server_scope_switching(self) -> None:
        self.session.exec_js("document.querySelector('[data-command-tab=\"research\"]').click();")
        self.session.wait_for("Boolean(document.getElementById('idea-sentence-input'))")
        draft = "Test whether 8-bit kv cache avoids comparator cache contamination."
        self.session.exec_js(
            f"const ta = document.getElementById('idea-sentence-input'); ta.value = {json.dumps(draft)}; ta.dispatchEvent(new Event('input'));"
        )
        self.session.exec_js("document.getElementById('nav-system').click();")
        self.session.wait_for("document.querySelectorAll('.sys-tab-btn').length === 8")
        self.session.exec_js("document.getElementById('nav-command').click();")
        self.session.wait_for("Boolean(document.getElementById('idea-sentence-input'))")
        self.assertEqual(self.session.eval_js("document.getElementById('idea-sentence-input').value"), draft)

        # Switch to restricted_contributor scope via Settings -> canary disappears across Command console & System!
        self.session.exec_js("document.getElementById('settings-btn').click();")
        self.session.wait_for("Boolean(document.getElementById('set-scope'))")
        self.session.exec_js("const s = document.getElementById('set-scope'); s.value = 'restricted_contributor'; s.dispatchEvent(new Event('change'));")
        self.session.wait_for("document.getElementById('footer-scope').innerText.includes('restricted_contributor')")
        self.assertNotIn(CANARY, self.session.eval_js("document.body.innerText"))

        self.session.navigate("#/brief/brf_canary_restricted_001")
        self.session.wait_for("document.getElementById('drawer').innerText.includes('unavailable')")
        self.assertNotIn(CANARY, self.session.eval_js("document.body.innerText"))
        self.assertNoBrowserErrors()

    def test_06_five_palettes_aaa_contrast_persistence_200_zoom_and_320_reflow_both_modes(self) -> None:
        # System responds to OS color-scheme changes
        self.session.emulate_media(color_scheme="light")
        bg_light = self.session.eval_js("getComputedStyle(document.body).backgroundColor")
        self.session.emulate_media(color_scheme="dark")
        bg_dark = self.session.eval_js("getComputedStyle(document.body).backgroundColor")
        self.assertNotEqual(bg_light, bg_dark)

        # Check >= 7:1 AAA contrast across all 5 palettes (including both System outcomes)
        for palette, os_scheme in [
            ("system", "light"),
            ("system", "dark"),
            ("light", "light"),
            ("dark", "light"),
            ("paper", "light"),
            ("contrast", "light"),
        ]:
            self.session.emulate_media(color_scheme=os_scheme)
            self.session.exec_js(
                f"const s = document.getElementById('palette-select'); s.value = '{palette}'; s.dispatchEvent(new Event('change'));"
            )
            time.sleep(0.08)
            styles = self.session.eval_js(
                """({
                    attr: document.documentElement.getAttribute('data-palette'),
                    bodyBg: getComputedStyle(document.body).backgroundColor,
                    bodyFg: getComputedStyle(document.body).color,
                    panelBg: getComputedStyle(document.querySelector('.panel')).backgroundColor,
                    mutedFg: getComputedStyle(document.querySelector('.page-subtitle')).color,
                    actionBg: getComputedStyle(document.querySelector('.btn-action-row')).backgroundColor,
                    actionFg: getComputedStyle(document.querySelector('.btn-action-row')).color
                })"""
            )
            self.assertEqual(styles["attr"], palette)
            self.assertGreaterEqual(_contrast_ratio(styles["bodyFg"], styles["bodyBg"]), 7.0, f"{palette}/{os_scheme} body")
            self.assertGreaterEqual(_contrast_ratio(styles["bodyFg"], styles["panelBg"]), 7.0, f"{palette}/{os_scheme} panel")
            self.assertGreaterEqual(_contrast_ratio(styles["mutedFg"], styles["bodyBg"]), 7.0, f"{palette}/{os_scheme} muted")
            self.assertGreaterEqual(_contrast_ratio(styles["actionFg"], styles["actionBg"]), 7.0, f"{palette}/{os_scheme} action btn")

        # Persist palette + 200% text scale + compact density across reload
        self.session.exec_js("document.getElementById('settings-btn').click();")
        self.session.wait_for("Boolean(document.getElementById('set-text-scale'))")
        self.session.exec_js(
            """
            const p = document.getElementById('set-palette'); p.value = 'paper'; p.dispatchEvent(new Event('change'));
            const ts = document.getElementById('set-text-scale'); ts.value = '200'; ts.dispatchEvent(new Event('change'));
            const d = document.getElementById('set-density'); d.value = 'compact'; d.dispatchEvent(new Event('change'));
            """
        )
        self.session.reload()
        self.session.wait_for("document.documentElement.getAttribute('data-palette') === 'paper'")
        self.assertEqual(self.session.eval_js("document.documentElement.getAttribute('data-text-scale')"), "200")
        self.assertEqual(self.session.eval_js("document.documentElement.getAttribute('data-density')"), "compact")

        # 200% zoom at 1280px has zero horizontal overflow
        self.session.set_viewport(1280, 800)
        ov_200 = self.session.eval_js("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
        self.assertLessEqual(ov_200["sw"], ov_200["cw"] + 2, f"200% text scale overflow: {ov_200}")

        # 320px narrow reflow on BOTH Command console AND System (all 8 categories)
        self.session.exec_js("document.documentElement.setAttribute('data-text-scale', '100');")
        self.session.set_viewport(320, 640, mobile=True)
        time.sleep(0.1)
        reflow_cmd = self.session.eval_js(
            """({
                sw: document.documentElement.scrollWidth,
                cw: document.documentElement.clientWidth,
                hdrHidden: getComputedStyle(document.querySelector('.grid-hdr')).display === 'none',
                btnHeight: document.querySelector('.btn-action-row').getBoundingClientRect().height
            })"""
        )
        self.assertLessEqual(reflow_cmd["sw"], reflow_cmd["cw"] + 2, f"320px Command console overflow: {reflow_cmd}")
        self.assertTrue(reflow_cmd["hdrHidden"])
        self.assertGreaterEqual(reflow_cmd["btnHeight"], 44.0)

        self.session.exec_js("document.getElementById('nav-system').click();")
        self.session.wait_for("document.querySelectorAll('.sys-tab-btn').length === 8")
        for cat in ("worklog", "projects", "machines", "deployments", "sentinel", "budget", "mnemos", "mcp"):
            self.session.exec_js(f"document.getElementById('sys-tab-{cat}').click();")
            self.session.wait_for(f"document.getElementById('sys-tab-{cat}').classList.contains('active')")
            time.sleep(0.08)
            ov_sys = self.session.eval_js(
                "({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, tabH: document.querySelector('.sys-tab-btn').getBoundingClientRect().height})"
            )
            self.assertLessEqual(ov_sys["sw"], ov_sys["cw"] + 2, f"320px System/{cat} overflow: {ov_sys}")
            self.assertGreaterEqual(ov_sys["tabH"], 44.0, f"System/{cat} tab <44px")

        self.assertNoBrowserErrors()


if __name__ == "__main__":
    unittest.main()
