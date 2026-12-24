"""WCAG 2.2 AAA contrast verification and read-only v1 static UI baseline audit."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def _srgb_channel_to_linear(hex_byte: int) -> float:
    c = hex_byte / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    r = _srgb_channel_to_linear(int(h[0:2], 16))
    g = _srgb_channel_to_linear(int(h[2:4], 16))
    b = _srgb_channel_to_linear(int(h[4:6], 16))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def verify_five_palette_tokens(palette_fixture: dict[str, Any]) -> dict[str, Any]:
    """Verify every required foreground/background/border/focus/trust pair across all 6 modes."""
    policy = palette_fixture["wcag_policy"]
    non_text_floor = float(policy["non_text_ui_and_focus_min_contrast"])
    failures: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []

    text_pairs = [
        ("text_primary", "bg_primary", "normal_text"),
        ("text_primary", "bg_surface", "normal_text"),
        ("text_primary", "bg_elevated", "normal_text"),
        ("text_secondary", "bg_primary", "normal_text"),
        ("text_secondary", "bg_surface", "normal_text"),
        ("link_text", "bg_primary", "normal_text"),
        ("link_text", "bg_surface", "normal_text"),
        ("status_ok_text", "bg_surface", "normal_text"),
        ("status_warn_text", "bg_surface", "normal_text"),
        ("status_err_text", "bg_surface", "normal_text"),
        ("trust_viewing_fg", "trust_viewing_bg", "normal_text"),
        ("trust_controlling_fg", "trust_controlling_bg", "normal_text"),
        ("trust_emergency_fg", "trust_emergency_bg", "normal_text"),
    ]
    non_text_pairs = [
        ("border_ui", "bg_primary", "non_text"),
        ("border_ui", "bg_surface", "non_text"),
        ("focus_ring", "bg_primary", "non_text"),
        ("focus_ring", "bg_surface", "non_text"),
        ("focus_ring", "bg_elevated", "non_text"),
    ]

    for mode in palette_fixture["rendered_palette_modes"]:
        tokens = mode["tokens"]
        normal_floor = float(mode["normal_text_floor"])
        for fg_key, bg_key, kind in text_pairs + non_text_pairs:
            ratio = contrast_ratio(tokens[fg_key], tokens[bg_key])
            required = normal_floor if kind == "normal_text" else non_text_floor
            passed = ratio >= required
            entry = {
                "mode_id": mode["mode_id"],
                "pair": f"{fg_key}/{bg_key}",
                "kind": kind,
                "ratio": round(ratio, 2),
                "required": required,
                "passed": passed,
            }
            results.append(entry)
            if not passed:
                failures.append(entry)

    return {
        "modes_checked": [m["mode_id"] for m in palette_fixture["rendered_palette_modes"]],
        "total_pairs_checked": len(results),
        "failure_count": len(failures),
        "failures": failures,
        "all_passed": len(failures) == 0,
    }


def audit_v1_static_ui_baseline(repo_root: Path) -> dict[str, Any]:
    """Read-only baseline gap check of static/index.html and static/term.html."""
    index_html = (repo_root / "static" / "index.html").read_text(encoding="utf-8")
    term_html = (repo_root / "static" / "term.html").read_text(encoding="utf-8")
    combined = index_html + "\n" + term_html

    aria_attrs = re.findall(r"\baria-[a-z-]+\s*=", combined)
    role_attrs = re.findall(r"\brole\s*=", combined)
    themes = sorted(set(re.findall(r'\[data-theme="([^"]+)"\]', index_html)))
    cdn_urls = re.findall(r"https://cdn\.jsdelivr\.net/[^\s\"'<>]+", combined)
    prefers_reduced = "prefers-reduced-motion" in combined
    forced_colors = "forced-colors" in combined
    prefers_scheme = "prefers-color-scheme" in combined

    return {
        "aria_attr_count": len(aria_attrs),
        "role_attr_count": len(role_attrs),
        "legacy_themes_found": themes,
        "missing_required_palettes": sorted({"dark", "light", "paper", "contrast", "system"} - set(themes)),
        "external_cdn_count": len(cdn_urls),
        "has_prefers_reduced_motion": prefers_reduced,
        "has_forced_colors": forced_colors,
        "has_prefers_color_scheme": prefers_scheme,
        "meets_v2_wcag_aaa_today": False,
    }
