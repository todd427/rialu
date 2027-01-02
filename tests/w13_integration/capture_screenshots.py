"""Capture real Google Chrome screenshots of the Wave 13 unified Rialú Command
console & System application (`v2_w13_integration` over canonical W12 SQLite
ledger + Iris `PortfolioReadService`) into
`reports/v2/RIALU-W13-INTEGRATION-001/screenshots/`.
"""

from __future__ import annotations

from pathlib import Path
import time

from tests.ux_006_ops.cdp_client import HeadlessChromeOpsSession, REPO_ROOT

OUT_DIR = REPO_ROOT / "reports" / "v2" / "RIALU-W13-INTEGRATION-001" / "screenshots"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sess = HeadlessChromeOpsSession()
    try:
        sess.set_viewport(1440, 900)
        sess.emulate_media(color_scheme="light")
        sess.navigate("#/command")
        sess.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")

        # 1. Command console across all 5 palettes (+ System OS dark)
        for name, pal, os_scheme in [
            ("command-1440-light.png", "light", "light"),
            ("command-1440-dark.png", "dark", "light"),
            ("command-1440-paper.png", "paper", "light"),
            ("command-1440-contrast.png", "contrast", "light"),
            ("command-1440-system-dark.png", "system", "dark"),
        ]:
            sess.emulate_media(color_scheme=os_scheme)
            sess.exec_js(
                f"const s = document.getElementById('palette-select'); s.value = '{pal}'; s.dispatchEvent(new Event('change'));"
            )
            time.sleep(0.2)
            sess.capture_screenshot(OUT_DIR / name)

        # Reset to Light palette for workflow & System captures
        sess.emulate_media(color_scheme="light")
        sess.exec_js("const s = document.getElementById('palette-select'); s.value = 'light'; s.dispatchEvent(new Event('change'));")
        time.sleep(0.15)

        # 2. Command console responsive widths
        for name, w, h, mob in [
            ("command-1280-laptop.png", 1280, 800, False),
            ("command-1000-splitpane.png", 1000, 800, False),
            ("command-320-reflow.png", 320, 640, True),
        ]:
            sess.set_viewport(w, h, mobile=mob)
            time.sleep(0.15)
            sess.capture_screenshot(OUT_DIR / name)

        # 3. Command console key workflows at 1440x900
        sess.set_viewport(1440, 900)
        sess.exec_js("document.querySelector('[data-open-decision=\"brf_rialu_w9_001\"]').click();")
        sess.wait_for("Boolean(document.getElementById('btn-accept'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "command-1440-decision-drawer.png")
        sess.press_key("Escape")
        sess.wait_for("document.getElementById('drawer-overlay').hidden === true")

        sess.exec_js("document.querySelector('[data-command-tab=\"active\"]').click();")
        sess.wait_for("document.getElementById('view-root').innerText.includes('Simulated preview sessions')")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "command-1440-active-sessions.png")

        # 4. System mode — all 8 categories backed by Iris PortfolioReadService
        sess.exec_js("document.getElementById('nav-system').click();")
        sess.wait_for("document.querySelectorAll('.sys-tab-btn').length === 8")
        for cat, wait_expr in [
            ("worklog", "Boolean(document.querySelector('#wl-build-chart svg'))"),
            ("projects", "Boolean(document.getElementById('sp-view-timeline'))"),
            ("machines", "document.querySelectorAll('[data-sys-machine]').length === 7"),
            ("deployments", "Boolean(document.getElementById('fonamh-boundary-notice'))"),
            ("sentinel", "document.getElementById('sys-body').innerText.includes('192.0.2.10')"),
            ("budget", "Boolean(document.getElementById('bud-total-val'))"),
            ("mnemos", "Boolean(document.getElementById('mn-search-form'))"),
            ("mcp", "Boolean(document.getElementById('mcp-manifest-count'))"),
        ]:
            sess.exec_js(f"document.getElementById('sys-tab-{cat}').click();")
            sess.wait_for(wait_expr)
            time.sleep(0.15)
            sess.capture_screenshot(OUT_DIR / f"system-1440-{cat}.png")

        # 5. System responsive captures (1000px MCP split-pane + 320px Work log reflow)
        sess.set_viewport(1000, 800)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "system-1000-mcp-splitpane.png")

        sess.exec_js("document.getElementById('sys-tab-worklog').click();")
        sess.wait_for("Boolean(document.querySelector('#wl-build-chart svg'))")
        sess.set_viewport(320, 640, mobile=True)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "system-320-worklog-reflow.png")

        assert sess.page_errors == [], f"Page errors during screenshot capture: {sess.page_errors}"
        assert sess.console_errors == [], f"Console errors during screenshot capture: {sess.console_errors}"
        captured = sorted(p.name for p in OUT_DIR.glob("*.png"))
        print(f"Captured {len(captured)} W13 unified screenshots into {OUT_DIR}:")
        for fn in captured:
            print(f"  {fn}")
    finally:
        sess.close()


if __name__ == "__main__":
    main()
