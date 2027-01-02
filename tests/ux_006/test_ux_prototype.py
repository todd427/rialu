"""Automated functional, scope, palette, responsive, and accessibility tests for ux/rialu-006/.

Run dependency-free via:
    CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python3 -m unittest discover -s tests/ux_006 -v
"""

from __future__ import annotations

import json
import re
import time
import unittest
from pathlib import Path

try:
    from tests.ux_006.cdp_client import HeadlessChromeSession, PROTOTYPE_DIR, create_server
except ImportError:  # pragma: no cover - standalone unittest discover from tests/ux_006
    from cdp_client import HeadlessChromeSession, PROTOTYPE_DIR, create_server

CANARY = "CANARY-RESTRICTED-OWNER-NOTE-UX006"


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


class TestStaticIsolationAndLauncher(unittest.TestCase):
    """Verify prototype isolation, zero remote dependencies, and loopback-only launcher."""

    def test_no_remote_dependencies_or_production_imports(self) -> None:
        files = [
            PROTOTYPE_DIR / "index.html",
            PROTOTYPE_DIR / "styles.css",
            PROTOTYPE_DIR / "fixtures.js",
            PROTOTYPE_DIR / "state.js",
            PROTOTYPE_DIR / "app.js",
            PROTOTYPE_DIR / "serve.py",
        ]
        for f in files:
            self.assertTrue(f.exists(), f"Missing expected prototype file: {f}")
            text = f.read_text(encoding="utf-8")
            if f.name == "serve.py":
                self.assertNotRegex(text, r"https?://(?!127\.0\.0\.1|localhost|\{actual_host\})", f"Remote URL found in {f.name}")
            elif f.name == "index.html":
                # Allow only inline SVG xmlns URI in data: favicon; no external URLs
                cleaned = text.replace("http://www.w3.org/2000/svg", "")
                self.assertNotRegex(cleaned, r"https?://(?!127\.0\.0\.1|localhost)", f"Remote URL found in {f.name}")
            else:
                self.assertNotRegex(text, r"https?://(?!127\.0\.0\.1|localhost)", f"Remote URL found in {f.name}")
            for forbidden in ("v2_workspace", "v2_records", "tools.v2_policy", "import db", "import main"):
                self.assertNotIn(forbidden, text, f"Forbidden production import {forbidden} in {f.name}")

    def test_launcher_rejects_non_loopback_bind(self) -> None:
        with self.assertRaises(ValueError):
            create_server(host="0.0.0.0", port=0)


class TestPrototypeEndToEnd(unittest.TestCase):
    """Real Google Chrome end-to-end verification across G1 and G2."""

    session: HeadlessChromeSession

    @classmethod
    def setUpClass(cls) -> None:
        cls.session = HeadlessChromeSession()
        cls.session.set_viewport(1440, 900)
        cls.session.emulate_media(color_scheme="light")
        cls.session.navigate("#/home")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.session.close()

    def setUp(self) -> None:
        self.session.set_viewport(1440, 900)
        self.session.emulate_media(color_scheme="light", reduced_motion="no-preference")
        self.session.exec_js("window.localStorage.clear();")
        self.session.navigate("#/home")
        self.session.reload()
        self.session.console_errors.clear()
        self.session.page_errors.clear()

    def assertNoBrowserErrors(self) -> None:
        self.assertEqual(self.session.page_errors, [], f"Uncaught page errors: {self.session.page_errors}")
        self.assertEqual(self.session.console_errors, [], f"Console errors: {self.session.console_errors}")

    def test_01_all_routes_and_clean_copy(self) -> None:
        routes = [
            ("#/home", "Morning overview"),
            ("#/projects", "Projects"),
            ("#/projects/prj-104", "Sparse Retrieval Memory Pruning"),
            ("#/ideas", "Ideas"),
            ("#/research", "Research notebooks"),
            ("#/research/nb-201", "Research notebooks"),
            ("#/operations", "Operations"),
            ("#/operations/run/run-401", "60% posting-list pruning sweep"),
            ("#/operations/alert/alt-601", "Idle container holding 4.2 GB RAM after run ended"),
            ("#/machines", "Machines"),
            ("#/machines/clover", "Clover"),
            ("#/decisions", "Decisions"),
            ("#/decisions/dec-301", "Accept negative result on 60% pruning and test 35%–45% range"),
        ]
        for h, expected_h1 in routes:
            self.session.navigate(h)
            h1 = self.session.eval_js("document.querySelector('#view-root h1').textContent.trim()")
            self.assertEqual(h1, expected_h1, f"Unexpected H1 on {h}")
            body_text = self.session.eval_js("document.body.innerText")
            self.assertIn("Demo data • no live controls", body_text)
            for jargon in ("DEC-001", "P04a Dry-Run", "Orthogonal Truth Axes", "installed_client_qualified"):
                self.assertNotIn(jargon, body_text, f"Engineering jargon {jargon!r} leaked onto {h}")
        self.assertNoBrowserErrors()

    def test_02_five_palettes_system_outcomes_contrast_and_persistence(self) -> None:
        # Verify System respects both OS light and OS dark outcomes
        self.session.emulate_media(color_scheme="light")
        bg_sys_light = self.session.eval_js("getComputedStyle(document.body).backgroundColor")
        self.session.emulate_media(color_scheme="dark")
        bg_sys_dark = self.session.eval_js("getComputedStyle(document.body).backgroundColor")
        self.assertNotEqual(bg_sys_light, bg_sys_dark, "System palette must change when OS color scheme toggles")

        # Verify all five palettes & AAA contrast on rendered elements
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
                f"const s = document.getElementById('topbar-palette-select'); s.value = '{palette}'; s.dispatchEvent(new Event('change'));"
            )
            time.sleep(0.08)
            styles = self.session.eval_js(
                """({
                    attr: document.documentElement.getAttribute('data-palette'),
                    bodyBg: getComputedStyle(document.body).backgroundColor,
                    bodyFg: getComputedStyle(document.body).color,
                    cardBg: getComputedStyle(document.querySelector('.panel-section')).backgroundColor,
                    mutedFg: getComputedStyle(document.querySelector('.page-subtitle')).color,
                    btnBg: getComputedStyle(document.getElementById('new-idea-btn')).backgroundColor,
                    btnFg: getComputedStyle(document.getElementById('new-idea-btn')).color
                })"""
            )
            self.assertEqual(styles["attr"], palette)
            self.assertGreaterEqual(_contrast_ratio(styles["bodyFg"], styles["bodyBg"]), 7.0, f"{palette}/{os_scheme} body contrast")
            self.assertGreaterEqual(_contrast_ratio(styles["bodyFg"], styles["cardBg"]), 7.0, f"{palette}/{os_scheme} card contrast")
            self.assertGreaterEqual(_contrast_ratio(styles["mutedFg"], styles["bodyBg"]), 7.0, f"{palette}/{os_scheme} muted contrast")
            self.assertGreaterEqual(_contrast_ratio(styles["btnFg"], styles["btnBg"]), 7.0, f"{palette}/{os_scheme} primary btn contrast")

        # Verify persistence across reload (palette + text scale + density)
        self.session.exec_js(
            """
            const p = document.getElementById('settings-palette'); p.value = 'paper'; p.dispatchEvent(new Event('change'));
            const ts = document.getElementById('settings-text-scale'); ts.value = '125'; ts.dispatchEvent(new Event('change'));
            const d = document.getElementById('settings-density'); d.value = 'compact'; d.dispatchEvent(new Event('change'));
            """
        )
        self.session.reload()
        persisted = self.session.eval_js(
            """({
                palette: document.documentElement.getAttribute('data-palette'),
                textScale: document.documentElement.getAttribute('data-text-scale'),
                density: document.documentElement.getAttribute('data-density')
            })"""
        )
        self.assertEqual(persisted, {"palette": "paper", "textScale": "125", "density": "compact"})
        self.assertNoBrowserErrors()

    def test_03_ideas_capture_draft_retention_and_reopen(self) -> None:
        # Start typing a draft on Ideas, navigate away, come back -> draft preserved
        self.session.navigate("#/ideas")
        draft_text = "Check whether 192 KB chunks cut laptop SSD writes without raising RAM."
        self.session.exec_js(
            f"const ta = document.getElementById('inline-idea-sentence'); ta.value = {json.dumps(draft_text)}; ta.dispatchEvent(new Event('input'));"
        )
        self.session.navigate("#/projects")
        self.session.navigate("#/ideas")
        restored = self.session.eval_js("document.getElementById('inline-idea-sentence').value")
        self.assertEqual(restored, draft_text)

        # Submit one-sentence idea without title/project/machine
        self.session.exec_js("document.getElementById('inline-idea-form').requestSubmit();")
        time.sleep(0.1)
        body = self.session.eval_js("document.body.innerText")
        self.assertIn("Check whether 192 KB chunks", body)

        # Reopen deferred idea
        reopened_title = self.session.eval_js(
            "document.querySelector('[data-reopen-idea]').closest('.list-row').querySelector('.list-row-title').textContent"
        )
        self.session.exec_js("document.querySelector('[data-reopen-idea]').click();")
        time.sleep(0.1)
        active_text = self.session.eval_js("document.querySelector('[aria-labelledby=\"active-ideas-heading\"]').innerText")
        self.assertIn(reopened_title, active_text)
        self.assertNoBrowserErrors()

    def test_04_projects_filters_deep_link_and_back_navigation(self) -> None:
        self.session.navigate("#/projects")
        self.session.exec_js(
            """
            const m = document.getElementById('prj-filter-machine');
            m.value = 'heather';
            m.dispatchEvent(new Event('change'));
            """
        )
        time.sleep(0.08)
        rows = self.session.eval_js("document.querySelectorAll('tbody tr').length")
        self.assertEqual(rows, 2)  # PRJ-104 and PRJ-108 include Heather

        # Open detail and navigate back via browser history
        self.session.exec_js("document.querySelector('tbody a[href=\"#/projects/prj-104\"]').click();")
        time.sleep(0.15)
        self.assertIn("Negative result", self.session.eval_js("document.body.innerText"))
        self.session.exec_js("window.history.back();")
        time.sleep(0.15)
        self.assertEqual(self.session.eval_js("document.getElementById('prj-filter-machine').value"), "heather")
        self.assertNoBrowserErrors()

    def test_05_research_notebook_contradictions_proposal_and_scoped_exports(self) -> None:
        self.session.navigate("#/research/nb-201")
        text = self.session.eval_js("document.body.innerText")
        self.assertIn("Assistant Alpha", text)
        self.assertIn("Assistant Beta", text)
        self.assertIn("Same name, different topic", text)
        self.assertIn("Archived 2024 baseline benchmark", text)
        self.assertIn(CANARY, text)  # Visible in Owner scope via related record

        # Submit proposal-only entry
        self.session.exec_js(
            """
            document.getElementById('nb-proposal-rationale').value = 'Test 192 KB buffered flushes before merging.';
            document.getElementById('nb-proposal-rationale').dispatchEvent(new Event('input'));
            document.getElementById('research-proposal-form').requestSubmit();
            """
        )
        time.sleep(0.1)
        self.assertIn("Test 192 KB buffered flushes", self.session.eval_js("document.body.innerText"))

        # Switch to Research Assistant scope and verify zero canary leakage in notebook + Markdown/JSON exports
        self.session.exec_js(
            "const sc = document.getElementById('settings-scope'); sc.value = 'assistant'; sc.dispatchEvent(new Event('change'));"
        )
        time.sleep(0.1)
        self.assertNotIn(CANARY, self.session.eval_js("document.body.innerText"))

        for btn_id in ("export-md-btn", "export-json-btn"):
            self.session.exec_js(f"document.getElementById('{btn_id}').click();")
            time.sleep(0.08)
            exported = self.session.eval_js("document.getElementById('export-dialog-pre').textContent")
            self.assertNotIn(CANARY, exported, f"Canary leaked into {btn_id} under assistant scope")
            self.assertIn("Offline Notebook Indexing Memory", exported)
            self.session.exec_js("document.querySelector('[data-close-dialog=\"export-dialog\"]').click();")
        self.assertNoBrowserErrors()

    def test_06_operations_alerts_ack_and_viewer_readonly_enforcement(self) -> None:
        self.session.navigate("#/operations/alert/alt-601")
        self.session.exec_js(
            """
            document.getElementById('alert-review-note').value = 'Verified idle demo container.';
            document.getElementById('alert-review-form').requestSubmit();
            """
        )
        time.sleep(0.1)
        self.assertIn("Acknowledged", self.session.eval_js("document.body.innerText"))

        # Switch to Read-Only Viewer and verify write is rejected with accessible alert
        self.session.exec_js(
            "const sc = document.getElementById('settings-scope'); sc.value = 'viewer'; sc.dispatchEvent(new Event('change'));"
        )
        time.sleep(0.1)
        self.session.exec_js("document.getElementById('alert-expected-btn').click();")
        time.sleep(0.08)
        alert_msg = self.session.eval_js("document.getElementById('live-alert').textContent")
        self.assertIn("Read-Only Viewer cannot modify", alert_msg)
        self.assertNoBrowserErrors()

    def test_07_machines_unknown_vs_zero_and_placement_recommendation(self) -> None:
        self.session.navigate("#/machines")
        text = self.session.eval_js("document.body.innerText")
        for host in ("Heather", "Clover", "Bramble", "Thistle"):
            self.assertIn(host, text)
        self.assertIn("Recommended fit", text)
        self.assertIn("Recommendation only — does not reserve, approve, or dispatch.", text)
        self.assertIn("Unknown (stale)", text)
        self.assertIn("Idle (reserved)", text)
        self.assertIn("Excluded — thermal margin", text)

        # Verify top ranked host for 24 GB GPU run is Heather
        top_host = self.session.eval_js("document.querySelector('.placement-row.placement-best .list-row-title').textContent.trim()")
        self.assertEqual(top_host, "Heather")

        # Verify Bramble missing CPU temp & counter reset shown as Unknown, never 0
        self.session.navigate("#/machines/bramble")
        bramble_text = self.session.eval_js("document.body.innerText")
        self.assertIn("Unknown (sensor unavailable)", bramble_text)
        self.assertIn("Unknown (counter reset)", bramble_text)
        self.assertNoBrowserErrors()

    def test_08_scope_isolation_search_canary_and_direct_deep_link(self) -> None:
        # Owner search finds canary
        self.session.exec_js(
            f"const inp = document.getElementById('global-search-input'); inp.value = {json.dumps(CANARY)}; inp.dispatchEvent(new Event('input'));"
        )
        time.sleep(0.08)
        owner_hits = self.session.eval_js("document.querySelectorAll('#global-search-results .search-hit').length")
        self.assertGreater(owner_hits, 0)

        # Assistant search finds 0 matches and hides Bramble & PRJ-119
        self.session.exec_js(
            "const sc = document.getElementById('settings-scope'); sc.value = 'assistant'; sc.dispatchEvent(new Event('change'));"
        )
        time.sleep(0.08)
        asst_hits = self.session.eval_js("document.querySelectorAll('#global-search-results .search-hit').length")
        self.assertEqual(asst_hits, 0)

        # Direct deep link to restricted project & owner-only machine reveals nothing
        self.session.navigate("#/projects/prj-119")
        p119_text = self.session.eval_js("document.getElementById('view-root').innerText")
        self.assertIn("Project not available", p119_text)
        self.assertNotIn(CANARY, p119_text)

        self.session.navigate("#/machines/bramble")
        self.assertIn("Machine not available", self.session.eval_js("document.body.innerText"))
        self.assertNoBrowserErrors()

    def test_09_edge_states_and_reset_demo_data(self) -> None:
        # Empty state
        self.session.exec_js("const s = document.getElementById('settings-sim-mode'); s.value = 'empty'; s.dispatchEvent(new Event('change'));")
        time.sleep(0.08)
        self.assertIn("Your workspace is empty", self.session.eval_js("document.body.innerText"))

        # Stale telemetry state
        self.session.exec_js("const s = document.getElementById('settings-sim-mode'); s.value = 'stale'; s.dispatchEvent(new Event('change'));")
        self.session.navigate("#/machines")
        self.assertIn("Unavailable — stale data", self.session.eval_js("document.body.innerText"))

        # Offline state
        self.session.exec_js("const s = document.getElementById('settings-sim-mode'); s.value = 'offline'; s.dispatchEvent(new Event('change'));")
        time.sleep(0.08)
        self.assertIn("Simulated offline mode", self.session.eval_js("document.getElementById('context-bar').textContent"))

        # Reset demo data preserves palette when checked
        self.session.exec_js(
            """
            const p = document.getElementById('topbar-palette-select'); p.value = 'dark'; p.dispatchEvent(new Event('change'));
            document.getElementById('confirm-reset-btn').click();
            """
        )
        time.sleep(0.1)
        self.assertEqual(self.session.eval_js("document.documentElement.getAttribute('data-palette')"), "dark")
        self.assertEqual(self.session.eval_js("document.getElementById('settings-sim-mode').value"), "normal")
        self.assertNoBrowserErrors()

    def test_10_accessibility_landmarks_labels_focus_touch_targets_and_reflow(self) -> None:
        # Landmarks & skip link
        landmarks = self.session.eval_js(
            """({
                skip: Boolean(document.querySelector('a.skip-link[href="#main-content"]')),
                banner: Boolean(document.querySelector('header[role="banner"]')),
                nav: Boolean(document.querySelector('nav[aria-label="Primary sections"]')),
                main: Boolean(document.querySelector('main#main-content')),
                contentinfo: Boolean(document.querySelector('footer[role="contentinfo"]'))
            })"""
        )
        self.assertTrue(all(landmarks.values()), f"Missing landmarks: {landmarks}")

        # Dialog focus restoration on Escape
        self.session.exec_js("document.getElementById('new-idea-btn').focus(); document.getElementById('new-idea-btn').click();")
        time.sleep(0.08)
        self.assertTrue(self.session.eval_js("document.getElementById('idea-dialog').open"))
        self.session.press_key("Escape")
        time.sleep(0.08)
        self.assertFalse(self.session.eval_js("document.getElementById('idea-dialog').open"))
        self.assertEqual(self.session.eval_js("document.activeElement.id"), "new-idea-btn")

        # Touch targets (>= 44px height) on primary controls
        small_targets = self.session.eval_js(
            """Array.from(document.querySelectorAll('.topbar button, .topbar select, .topbar input, .sidebar .nav-item'))
                .filter(el => el.offsetParent !== null)
                .map(el => ({ id: el.id || el.textContent.trim().slice(0,20), h: Math.round(el.getBoundingClientRect().height) }))
                .filter(x => x.h < 44)"""
        )
        self.assertEqual(small_targets, [], f"Controls below 44px height: {small_targets}")

        # Unlabelled form controls across main views
        for h in ("#/projects", "#/ideas", "#/research", "#/operations", "#/machines", "#/decisions"):
            self.session.navigate(h)
            unlabelled = self.session.eval_js(
                """Array.from(document.querySelectorAll('#view-root input, #view-root select, #view-root textarea'))
                    .filter(el => el.type !== 'radio' && el.type !== 'checkbox')
                    .filter(el => {
                        const hasFor = el.id && document.querySelector(`label[for="${el.id}"]`);
                        const hasAria = el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
                        return !hasFor && !hasAria;
                    }).length"""
            )
            self.assertEqual(unlabelled, 0, f"Unlabelled form controls on {h}")

        # Responsive reflow & zero page horizontal overflow at Desktop, Tablet, Mobile, 320px, and 200% text scale
        checks = [
            (1440, 900, False, "100"),
            (1280, 800, False, "100"),
            (768, 1024, True, "100"),
            (375, 812, True, "100"),
            (320, 568, True, "100"),
            (1280, 800, False, "200"),
        ]
        for w, h, mob, scale in checks:
            self.session.set_viewport(w, h, mobile=mob)
            self.session.exec_js(
                f"const ts = document.getElementById('settings-text-scale'); ts.value = '{scale}'; ts.dispatchEvent(new Event('change'));"
            )
            for route in ("#/home", "#/projects", "#/machines", "#/operations", "#/research"):
                self.session.navigate(route)
                overflow = self.session.eval_js("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                self.assertLessEqual(
                    overflow,
                    1,
                    f"Horizontal overflow ({overflow}px) on {route} at {w}x{h} scale={scale}%",
                )

        # Mobile drawer opens and closes via Escape with focus restoration
        self.session.set_viewport(375, 812, mobile=True)
        self.session.navigate("#/home")
        self.session.exec_js("document.getElementById('mobile-menu-btn').focus(); document.getElementById('mobile-menu-btn').click();")
        time.sleep(0.08)
        self.assertFalse(self.session.eval_js("document.getElementById('mobile-drawer').hidden"))
        self.session.press_key("Escape")
        time.sleep(0.08)
        self.assertTrue(self.session.eval_js("document.getElementById('mobile-drawer').hidden"))
        self.assertEqual(self.session.eval_js("document.activeElement.id"), "mobile-menu-btn")
        self.assertNoBrowserErrors()

    def test_11_scripted_task_interaction_counts(self) -> None:
        """Verify scripted interaction-count targets (NOT human timings)."""
        # 1. Completed experiments visible on Home: 0 navigation clicks
        self.session.navigate("#/home")
        completed_visible = self.session.eval_js(
            "document.querySelector('[aria-labelledby=\"home-completed-heading\"]').innerText.includes('Negative result') && document.querySelector('[aria-labelledby=\"home-completed-heading\"]').innerText.includes('Passed')"
        )
        self.assertTrue(completed_visible)

        # 2. Latest project result from Home: 1 click (<= 2)
        self.session.exec_js("document.querySelector('[aria-labelledby=\"home-completed-heading\"] a[href=\"#/projects/prj-104\"]').click();")
        time.sleep(0.1)
        self.assertIn("Latest result", self.session.eval_js("document.body.innerText"))

        # 3. Outstanding decision from Home: 1 click (<= 2)
        self.session.navigate("#/home")
        self.session.exec_js("document.querySelector('[aria-labelledby=\"home-attention-heading\"] a[href=\"#/decisions/dec-301\"]').click();")
        time.sleep(0.1)
        self.assertIn("DEC-301", self.session.eval_js("document.body.innerText"))

        # 4. Palette switch from any page: 1 control change (<= 2 interactions)
        self.session.exec_js("const s = document.getElementById('topbar-palette-select'); s.value = 'contrast'; s.dispatchEvent(new Event('change'));")
        self.assertEqual(self.session.eval_js("document.documentElement.getAttribute('data-palette')"), "contrast")

        # 5. Best eligible machine: visible immediately on Home (0 clicks), full comparison in 1 click
        self.session.navigate("#/home")
        self.assertIn("Heather", self.session.eval_js("document.querySelector('[aria-labelledby=\"home-fleet-heading\"]').innerText"))
        self.session.exec_js("document.querySelector('#sidebar-nav a[href=\"#/machines\"]').click();")
        time.sleep(0.1)
        self.assertEqual(
            self.session.eval_js("document.querySelector('.placement-row.placement-best .list-row-title').textContent.trim()"),
            "Heather",
        )
        self.assertNoBrowserErrors()


if __name__ == "__main__":
    unittest.main(verbosity=2)
