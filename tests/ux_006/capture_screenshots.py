#!/usr/bin/env python3
"""Capture real headless Google Chrome screenshots for visual inspection & owner walkthrough."""

from __future__ import annotations

import time
from pathlib import Path

try:
    from tests.ux_006.cdp_client import HeadlessChromeSession, REPO_ROOT
except ImportError:  # pragma: no cover
    from cdp_client import HeadlessChromeSession, REPO_ROOT

OUT_DIR = REPO_ROOT / "reports" / "v2" / "RIALU-006-UX-001" / "screenshots"


def main() -> None:
    session = HeadlessChromeSession()
    try:
        # Desktop Light (1440x900) — all core views
        session.set_viewport(1440, 900, mobile=False)
        session.emulate_media(color_scheme="light")
        session.navigate("#/home")

        desktop_views = [
            ("#/home", "desktop-home-light.png"),
            ("#/projects", "desktop-projects-light.png"),
            ("#/projects/prj-104", "desktop-project-detail-light.png"),
            ("#/ideas", "desktop-ideas-light.png"),
            ("#/research/nb-201", "desktop-research-light.png"),
            ("#/operations", "desktop-operations-light.png"),
            ("#/machines", "desktop-machines-light.png"),
            ("#/decisions", "desktop-decisions-light.png"),
        ]
        for route, fname in desktop_views:
            session.navigate(route)
            time.sleep(0.15)
            session.capture_screenshot(OUT_DIR / fname, full_page=False)
            print("Saved", fname)

        # Palette showcase on Desktop Home (Dark, Paper, Contrast)
        session.navigate("#/home")
        for pal in ("dark", "paper", "contrast"):
            session.exec_js(
                f"const s = document.getElementById('topbar-palette-select'); s.value = '{pal}'; s.dispatchEvent(new Event('change'));"
            )
            time.sleep(0.15)
            fname = f"desktop-home-{pal}.png"
            session.capture_screenshot(OUT_DIR / fname, full_page=False)
            print("Saved", fname)

        # Reset to Light for mobile captures (375x812)
        session.exec_js(
            "const s = document.getElementById('topbar-palette-select'); s.value = 'light'; s.dispatchEvent(new Event('change'));"
            "const st = document.getElementById('live-status'); if (st) { st.hidden = true; st.textContent = ''; }"
        )
        session.set_viewport(375, 812, mobile=True)
        mobile_views = [
            ("#/home", "mobile-home-light.png"),
            ("#/projects", "mobile-projects-light.png"),
            ("#/machines", "mobile-machines-light.png"),
            ("#/operations", "mobile-operations-light.png"),
            ("#/research/nb-201", "mobile-research-light.png"),
            ("#/decisions", "mobile-decisions-light.png"),
        ]
        for route, fname in mobile_views:
            session.navigate(route)
            time.sleep(0.15)
            session.capture_screenshot(OUT_DIR / fname, full_page=False)
            print("Saved", fname)

        # Mobile navigation drawer open
        session.navigate("#/home")
        session.exec_js("document.getElementById('mobile-menu-btn').click();")
        time.sleep(0.15)
        session.capture_screenshot(OUT_DIR / "mobile-drawer-open.png", full_page=False)
        print("Saved mobile-drawer-open.png")
    finally:
        session.close()


if __name__ == "__main__":
    main()
