#!/usr/bin/env python3
"""Capture real Google Chrome screenshots for RIALU-006-UX-003 across modes, all 8 System categories, palettes & viewports."""

from __future__ import annotations

import time
from pathlib import Path

try:
    from tests.ux_006_ops.cdp_client import HeadlessChromeOpsSession, REPO_ROOT
except ImportError:  # pragma: no cover
    from cdp_client import HeadlessChromeOpsSession, REPO_ROOT

OUT_DIR = REPO_ROOT / "reports" / "v2" / "RIALU-006-UX-003" / "screenshots"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sess = HeadlessChromeOpsSession()
    try:
        sess.set_viewport(1440, 900)
        sess.emulate_media(color_scheme="light")
        sess.navigate("#/command")
        sess.wait_for("document.querySelectorAll('.btn-action-row').length >= 5")

        # 1. All 5 palettes + System dark on Command console (1440x900)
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
            time.sleep(0.15)
            sess.capture_screenshot(OUT_DIR / name)

        # Reset to Light for layout/workflow screenshots
        sess.emulate_media(color_scheme="light")
        sess.exec_js("const s = document.getElementById('palette-select'); s.value = 'light'; s.dispatchEvent(new Event('change'));")
        time.sleep(0.15)

        # 2. Command console at 1280x800, 1000x800 split-pane, and 320x640 narrow reflow
        sess.set_viewport(1280, 800)
        time.sleep(0.12)
        sess.capture_screenshot(OUT_DIR / "command-1280-laptop.png")

        sess.set_viewport(1000, 800)
        time.sleep(0.12)
        sess.capture_screenshot(OUT_DIR / "command-1000-splitpane.png")

        sess.set_viewport(320, 640, mobile=True)
        time.sleep(0.12)
        sess.capture_screenshot(OUT_DIR / "command-320-reflow.png")

        # 3. Command console key action drawers & Active & ready (1440x900)
        sess.set_viewport(1440, 900)
        time.sleep(0.12)
        sess.exec_js("document.querySelector('[data-open-decision=\"brf-demo-authority\"]').click();")
        sess.wait_for("Boolean(document.getElementById('btn-accept'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "command-1440-decision-drawer.png")
        sess.press_key("Escape")
        time.sleep(0.12)

        sess.exec_js("document.querySelector('[data-command-tab=\"active\"]').click();")
        sess.wait_for("Boolean(document.querySelector('[data-open-session=\"sess-demo-001\"]'))")
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "command-1440-active-sessions.png")

        # 4. All 8 System categories at 1440x900
        sess.exec_js("document.getElementById('nav-system').click();")
        sess.wait_for("document.querySelectorAll('.sys-tab-btn').length === 8")
        for cat in ("worklog", "projects", "machines", "deployments", "sentinel", "budget", "mnemos", "mcp"):
            sess.exec_js(f"document.getElementById('sys-tab-{cat}').click();")
            sess.wait_for(f"document.getElementById('sys-tab-{cat}').classList.contains('active')")
            time.sleep(0.18)
            sess.capture_screenshot(OUT_DIR / f"system-1440-{cat}.png")

        # 5. System responsive check at 1000px split-pane and 320px narrow reflow (MCP & Work log)
        sess.set_viewport(1000, 800)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "system-1000-mcp-splitpane.png")

        sess.exec_js("document.getElementById('sys-tab-worklog').click();")
        sess.wait_for("document.getElementById('sys-tab-worklog').classList.contains('active')")
        sess.set_viewport(320, 640, mobile=True)
        time.sleep(0.15)
        sess.capture_screenshot(OUT_DIR / "system-320-worklog-reflow.png")

        print(f"Captured {len(list(OUT_DIR.glob('*.png')))} screenshots in {OUT_DIR}")
    finally:
        sess.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
