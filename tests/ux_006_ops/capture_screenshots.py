#!/usr/bin/env python3
"""Capture real Google Chrome screenshots for RIALU-006-UX-002 across viewports, palettes, and workflows."""

from __future__ import annotations

import time
from pathlib import Path

from cdp_client import HeadlessChromeOpsSession, REPO_ROOT

OUT_DIR = REPO_ROOT / "reports" / "v2" / "RIALU-006-UX-002" / "screenshots"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sess = HeadlessChromeOpsSession()
    try:
        sess.set_viewport(1440, 900)
        sess.emulate_media(color_scheme="light")
        sess.navigate("#/projects")
        sess.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")

        # 1. All 5 palettes + System dark at 1440x900
        for name, pal, os_scheme in [
            ("desktop-1440-projects-light.png", "light", "light"),
            ("desktop-1440-projects-dark.png", "dark", "light"),
            ("desktop-1440-projects-paper.png", "paper", "light"),
            ("desktop-1440-projects-contrast.png", "contrast", "light"),
            ("desktop-1440-projects-system-dark.png", "system", "dark"),
        ]:
            sess.emulate_media(color_scheme=os_scheme)
            sess.exec_js(
                f"const s = document.getElementById('palette-select'); s.value = '{pal}'; s.dispatchEvent(new Event('change'));"
            )
            time.sleep(0.15)
            sess.capture_screenshot(OUT_DIR / name)

        # Back to Light for layout/workflow screenshots
        sess.emulate_media(color_scheme="light")
        sess.exec_js("const s = document.getElementById('palette-select'); s.value = 'light'; s.dispatchEvent(new Event('change'));")
        time.sleep(0.15)

        # 2. Laptop 1280x800 and user split-pane 1000x800
        sess.set_viewport(1280, 800)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "laptop-1280-projects-needs-action.png")

        sess.set_viewport(1000, 800)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "splitpane-1000-projects-needs-action.png")

        # 3. Decision drawer (bounded offline authority + blocked refusal) & Start Work drawer at 1440x900
        sess.set_viewport(1440, 900)
        time.sleep(0.12)
        sess.exec_js("document.querySelector('[data-open-decision=\"brf-demo-authority\"]').click();")
        sess.wait_for("Boolean(document.getElementById('btn-accept'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-decision-drawer.png")
        sess.press_key("Escape")
        time.sleep(0.12)

        sess.exec_js("document.querySelector('[data-open-decision=\"brf-demo-scale\"]').click();")
        sess.wait_for("Boolean(document.getElementById('accept-blocked-notice'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-decision-blocked.png")
        sess.press_key("Escape")
        time.sleep(0.12)

        sess.exec_js("document.getElementById('start-work-btn').click();")
        sess.wait_for("Boolean(document.getElementById('start-work-form'))")
        time.sleep(0.2)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-start-work-drawer.png")
        sess.press_key("Escape")
        time.sleep(0.12)

        # 4. Ideas & Research tab
        sess.exec_js("document.querySelector('[data-projects-tab=\"research\"]').click();")
        sess.wait_for("Boolean(document.getElementById('idea-capture-form'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-ideas-research.png")

        # 5. Sessions & P04a alerts
        sess.exec_js("document.getElementById('nav-sessions').click();")
        sess.wait_for("Boolean(document.querySelector('[data-open-session=\"sess-demo-001\"]'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-sessions.png")

        sess.exec_js("document.querySelector('[data-sess-tab=\"p04a\"]').click();")
        sess.wait_for("Boolean(document.querySelector('[data-p04a-ack]'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-p04a-alerts.png")

        # 6. Machines (7 floral hosts + P06a recommendation)
        sess.exec_js("document.getElementById('nav-machines').click();")
        sess.wait_for("document.querySelectorAll('.machine-card').length === 7")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "desktop-1440-machines.png")

        # 7. Tablet (768x1024), Mobile (390x844), Narrow 320px reflow on Projects Needs action
        sess.exec_js("document.getElementById('nav-projects').click();")
        sess.wait_for("Boolean(document.querySelector('[data-projects-tab=\"attention\"]'))")
        sess.exec_js("document.querySelector('[data-projects-tab=\"attention\"]').click();")
        sess.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")

        sess.set_viewport(768, 1024, mobile=True)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "tablet-768-projects.png")

        sess.set_viewport(390, 844, mobile=True)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "mobile-390-projects-stacked.png", full_page=True)

        sess.set_viewport(320, 640, mobile=True)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "mobile-320-reflow.png")

        print(f"Captured {len(list(OUT_DIR.glob('*.png')))} screenshots in {OUT_DIR}")
    finally:
        sess.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
