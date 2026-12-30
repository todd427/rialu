"""G3 qualification tests: Unified standalone Rialú workspace (`v2_workspace/`),
end-to-end loopback walkthrough, scoped 002+005 symmetry, durable restart
reconstruction, strictly disposable DB safety, 5-palette WCAG contrast &
structural accessibility audit, and existing standalone demo preservation."""

from __future__ import annotations

import ast
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

import main as main_mod
from v2_ideas import (
    RESTRICTED_CANARY_TOKEN,
    RESTRICTED_RECALL_CANARY,
    create_demo_server as create_002_demo_server,
)
from v2_observations import build_demo_state as build_005_demo_state, render_demo_html as render_005_html
from v2_workspace import (
    PALETTE_TOKENS,
    WORKSPACE_PALETTES,
    WorkspaceBackend,
    create_workspace_server,
    init_disposable_workspace_db,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _srgb_channel(c8: int) -> float:
    c = c8 / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return 0.2126 * _srgb_channel(r) + 0.7152 * _srgb_channel(g) + 0.0722 * _srgb_channel(b)


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def test_g3_unified_workspace_loopback_end_to_end_walkthrough_and_durable_restart(tmp_path: Path):
    """Full 5-view loopback walkthrough, scoped 002+005 enforcement, durable ack persistence, and clean shutdown."""
    # 1. Default mode: private 0o700 tempdir + 0o600 DB + auto-cleanup on server_close
    server_def, backend_def = create_workspace_server(None, host="127.0.0.1", port=0, seed=True)
    def_db = backend_def.db_path
    def_dir = def_db.parent
    try:
        assert stat.S_IMODE(def_dir.stat().st_mode) == 0o700
        assert stat.S_IMODE(def_db.stat().st_mode) == 0o600
    finally:
        server_def.server_close()
    assert not def_db.exists()
    assert not def_dir.exists()

    # 2. Explicit safe disposable DB inside tmp_path for full interactive walkthrough + restart check
    ws_db = tmp_path / "unified_workspace.db"
    server, backend = create_workspace_server(ws_db, host="127.0.0.1", port=0, seed=True)
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # GET / serves standalone HTML with zero external http/https URLs
        with urlopen(f"{base_url}/", timeout=5) as resp:
            assert resp.status == 200
            html_body = resp.read().decode("utf-8")
            assert "Rialú" in html_body
            assert "https://" not in html_body and "http://" not in html_body

        # Overview: owner sees full 002 + 005 synthetic fleet; assistant sees scoped subset with ZERO restricted canary
        with urlopen(f"{base_url}/api/workspace/overview?scope=owner", timeout=5) as resp:
            ov_owner = json.loads(resp.read().decode("utf-8"))
        with urlopen(f"{base_url}/api/workspace/overview?scope=assistant", timeout=5) as resp:
            ov_asst = json.loads(resp.read().decode("utf-8"))

        assert ov_owner["synthetic_only"] is True
        assert ov_owner["proposal_only"] is True
        assert ov_owner["router_mounted"] is False
        assert ov_owner["not_rialu_006"] is True
        assert ov_owner["summary_counts"]["observed_machines"] == 3
        assert ov_owner["summary_counts"]["p04a_open_findings"] == 2
        assert ov_owner["summary_counts"]["pending_decision_proposals"] >= 3
        assert RESTRICTED_CANARY_TOKEN not in json.dumps(ov_asst)
        # Assistant is scoped to synth-host-alpha only (zero synth-host-beta P04a or machine leak!)
        assert ov_asst["summary_counts"]["observed_machines"] == 1
        assert ov_asst["summary_counts"]["p04a_open_findings"] == 1
        assert "synth-host-beta" not in json.dumps(ov_asst)

        # Ideas & Scoped Search
        with urlopen(f"{base_url}/api/workspace/ideas?scope=assistant&q={RESTRICTED_CANARY_TOKEN}", timeout=5) as resp:
            ideas_asst = json.loads(resp.read().decode("utf-8"))
            assert ideas_asst["search_result"]["total_count"] == 0
            assert ideas_asst["search_result"]["items"] == []
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(ideas_asst["ideas"])
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(ideas_asst["deferred_items"])

        # Research, Recall, and Scoped Export
        with urlopen(f"{base_url}/api/workspace/research?scope=owner", timeout=5) as resp:
            res_owner = json.loads(resp.read().decode("utf-8"))
        inv_uid = res_owner["selected_investigation_uid"]
        assert inv_uid
        with urlopen(f"{base_url}/api/workspace/research?scope=assistant&investigation_uid={inv_uid}", timeout=5) as resp:
            res_asst = json.loads(resp.read().decode("utf-8"))
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(res_asst)
            assert RESTRICTED_RECALL_CANARY not in json.dumps(res_asst)

        with urlopen(f"{base_url}/api/workspace/export/{inv_uid}?scope=assistant&format=markdown", timeout=5) as resp:
            exp_md = json.loads(resp.read().decode("utf-8"))
            assert RESTRICTED_CANARY_TOKEN not in exp_md["markdown"]
        with urlopen(f"{base_url}/api/workspace/export/{inv_uid}?scope=assistant&format=json", timeout=5) as resp:
            exp_json = json.loads(resp.read().decode("utf-8"))
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(exp_json)

        # Operations (durably reconstructed from SQLite)
        with urlopen(f"{base_url}/api/workspace/operations?scope=owner", timeout=5) as resp:
            ops_owner = json.loads(resp.read().decode("utf-8"))
            assert ops_owner["reconstructed_from_db"] is True
            assert set(ops_owner["adapters"].keys()) == {"agy", "claude_code", "codex", "mcode", "synth_lab_agent"}
            assert ops_owner["p04a"]["reconstructed_from_db"] is True
            assert ops_owner["p04a"]["counts"]["open"] == 2
            alpha_finding = next(f for f in ops_owner["p04a"]["findings"] if f["machine_alias"] == "synth-host-alpha")

        # Machines (P06a Teas telemetry reconstructed durably from SQLite)
        with urlopen(f"{base_url}/api/workspace/machines?scope=owner", timeout=5) as resp:
            mach_owner = json.loads(resp.read().decode("utf-8"))
            assert mach_owner["placement_decision_made"] is False
            assert len(mach_owner["machines"]) == 3
            alpha_m = next(m for m in mach_owner["machines"] if m["machine_alias"] == "synth-host-alpha")
            assert alpha_m["reservations"]["auto_released_count"] == 0
            gpu1 = next(g for g in alpha_m["gpus"] if g["device_index"] == 1)
            assert gpu1["occupancy_state"] == "idle_reserved"

        # Interactive POSTs: capture idea, propose decision (proposal only), durable P04a ack
        req_idea = Request(
            f"{base_url}/api/workspace/ideas?scope=owner",
            data=json.dumps({"idea_sentence": "Unified workspace captured synthetic idea."}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req_idea, timeout=5) as resp:
            assert resp.status == 201

        ev_uid = res_owner["notebook"]["all_contributions"][0]["contribution_uid"]
        req_dec = Request(
            f"{base_url}/api/workspace/decisions?scope=owner",
            data=json.dumps({
                "investigation_uid": inv_uid,
                "choice": "investigate_further",
                "rationale": "Walkthrough proposal check.",
                "reviewed_evidence_uids": [ev_uid],
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req_dec, timeout=5) as resp:
            assert resp.status == 201
            assert json.loads(resp.read().decode("utf-8"))["proposal"]["state"] == "proposal"

        # Durable P04a acknowledgement via workspace API
        req_ack = Request(
            f"{base_url}/api/workspace/p04a/acknowledge?scope=owner",
            data=json.dumps({
                "finding_uid": alpha_finding["finding_uid"],
                "reason": "Walkthrough durable owner acknowledgement",
                "expires_at_utc": "2026-12-31T00:00:00.000Z",
                "at_utc": "2026-12-30T12:16:00.000Z",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req_ack, timeout=5) as resp:
            assert resp.status == 200
            acked = json.loads(resp.read().decode("utf-8"))["finding"]
            assert acked["acknowledgement"]["reason"] == "Walkthrough durable owner acknowledgement"

        # Guardrails: viewer write 403, privileged DEC-001 approved 403, direct control 403
        for path, payload, scope in (
            ("/api/workspace/ideas", {"idea_sentence": "Denied viewer"}, "viewer"),
            ("/api/workspace/p04a/acknowledge", {"finding_uid": alpha_finding["finding_uid"], "reason": "No"}, "assistant"),
            (
                "/api/workspace/decisions",
                {
                    "investigation_uid": inv_uid,
                    "choice": "create",
                    "rationale": "Forbidden approval",
                    "reviewed_evidence_uids": [ev_uid],
                    "requested_state": "approved",
                },
                "owner",
            ),
            ("/api/workspace/control/stop", {"target": "synth-host-alpha"}, "owner"),
        ):
            bad_req = Request(
                f"{base_url}{path}?scope={scope}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with pytest.raises(HTTPError) as exc_info:
                urlopen(bad_req, timeout=5)
            assert exc_info.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    # Restart verification: brand-new WorkspaceBackend against the same disposable DB reconstructs the ack durably!
    restarted = WorkspaceBackend(ws_db)
    ops_after = restarted.handle_get_operations("owner")
    reloaded_alpha = next(
        f for f in ops_after["p04a"]["findings"] if f["finding_uid"] == alpha_finding["finding_uid"]
    )
    assert reloaded_alpha["acknowledgement"]["reason"] == "Walkthrough durable owner acknowledgement"


def test_g3_workspace_disposable_db_safety_and_loopback_enforcement(tmp_path: Path):
    """Unified workspace enforces the same strict disposable DB & loopback rules as hardened 002 demo."""
    canary = tmp_path / "existing_ws_canary.db"
    canary.write_bytes(b"WORKSPACE-CANARY-UNTOUCHED")
    before_hash = _sha256_bytes(canary)

    with pytest.raises((ValueError, PermissionError, FileExistsError)):
        init_disposable_workspace_db(canary, seed=True)
    assert _sha256_bytes(canary) == before_hash

    with pytest.raises(ValueError):
        create_workspace_server(tmp_path / "non_loopback.db", host="0.0.0.0", port=0)

    # CLI refuses RIALU_DB and RIALU_WORKSPACE_DB env overrides without touching canary
    for env_var in ("RIALU_DB", "RIALU_WORKSPACE_DB"):
        env = dict(os.environ, RIALU_TEST="1", TZ="UTC")
        env.pop("RIALU_DB", None)
        env.pop("RIALU_WORKSPACE_DB", None)
        env[env_var] = str(canary)
        proc = subprocess.run(
            [sys.executable, "-m", "v2_workspace.app", "--port", "0"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert proc.returncode != 0
        assert _sha256_bytes(canary) == before_hash


class _WorkspaceA11yParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.landmarks: set[str] = set()
        self.tabs: list[str] = []
        self.panels: list[str] = []
        self.label_fors: set[str] = set()
        self.control_ids: set[str] = set()
        self.radios: set[str] = set()
        self.live_roles: set[str] = set()
        self.has_skip_link = False
        self.has_h1 = False
        self.palette_options: set[str] = set()
        self._in_palette = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        am = {k: (v or "") for k, v in attrs}
        if tag in {"header", "nav", "main", "footer"}:
            self.landmarks.add(tag)
        if tag == "h1":
            self.has_h1 = True
        if tag == "a" and am.get("href") == "#main-content":
            self.has_skip_link = True
        if am.get("role") == "tab":
            self.tabs.append(am.get("id", ""))
        if am.get("role") == "tabpanel":
            self.panels.append(am.get("id", ""))
        if tag == "label" and am.get("for"):
            self.label_fors.add(am["for"])
        if tag in {"input", "select", "textarea"} and am.get("id"):
            self.control_ids.add(am["id"])
        if tag == "input" and am.get("type") == "radio":
            self.radios.add(am.get("value", ""))
        if am.get("role") in {"status", "alert"}:
            self.live_roles.add(am["role"])
        if tag == "select" and am.get("id") == "palette-select":
            self._in_palette = True
        if tag == "option" and self._in_palette:
            self.palette_options.add(am.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "select" and self._in_palette:
            self._in_palette = False


def test_g3_structural_accessibility_and_five_palette_wcag_contrast_audit():
    """Verify semantic landmarks, 5 tabs, explicit labels, 5 palettes, WCAG contrast ratios, and honest limits."""
    html_text = (REPO_ROOT / "v2_workspace" / "workspace_ui.html").read_text(encoding="utf-8")
    parser = _WorkspaceA11yParser()
    parser.feed(html_text)

    assert {"header", "nav", "main", "footer"}.issubset(parser.landmarks)
    assert parser.has_skip_link is True
    assert parser.has_h1 is True
    assert parser.tabs == ["tab-overview", "tab-ideas", "tab-research", "tab-operations", "tab-machines"]
    assert parser.panels == ["panel-overview", "panel-ideas", "panel-research", "panel-operations", "panel-machines"]
    assert parser.control_ids - parser.label_fors == set()
    assert parser.radios == {"create", "extend_existing", "investigate_further", "defer", "abandon"}
    assert {"status", "alert"}.issubset(parser.live_roles)
    assert parser.palette_options == set(WORKSPACE_PALETTES) == {"system", "light", "dark", "paper", "contrast"}
    assert ":focus-visible" in html_text
    assert "overflow-wrap: anywhere" in html_text
    assert "No WCAG 2.2 AAA compliance claim is made by automated checks alone" in html_text

    # Automated WCAG 2.1 contrast ratio verification for all concrete palettes
    for pname, tok in PALETTE_TOKENS.items():
        # Primary text on bg & bg_surface >= 7.0:1; muted text >= 4.5:1; badges >= 4.5:1
        assert _contrast_ratio(tok["text"], tok["bg"]) >= 7.0, f"{pname}: text/bg contrast too low"
        assert _contrast_ratio(tok["text"], tok["bg_surface"]) >= 7.0, f"{pname}: text/bg_surface contrast too low"
        assert _contrast_ratio(tok["text_muted"], tok["bg"]) >= 4.5, f"{pname}: text_muted/bg contrast too low"
        assert _contrast_ratio(tok["text_muted"], tok["bg_surface"]) >= 4.5, f"{pname}: text_muted/surface too low"
        assert _contrast_ratio(tok["accent_fg"], tok["accent_bg"]) >= 4.5, f"{pname}: accent badge contrast too low"
        assert _contrast_ratio(tok["ok_fg"], tok["ok_bg"]) >= 4.5, f"{pname}: ok badge contrast too low"
        assert _contrast_ratio(tok["warn_fg"], tok["warn_bg"]) >= 4.5, f"{pname}: warn badge contrast too low"
        assert _contrast_ratio(tok["err_fg"], tok["err_bg"]) >= 4.5, f"{pname}: err badge contrast too low"
        assert _contrast_ratio(tok["restricted_fg"], tok["restricted_bg"]) >= 4.5, f"{pname}: restricted badge contrast too low"
        if pname == "contrast":
            assert _contrast_ratio(tok["text"], tok["bg"]) >= 15.0
            assert _contrast_ratio(tok["accent_fg"], tok["accent_bg"]) >= 10.0


def test_g3_isolation_ast_and_existing_standalone_demos_preserved(tmp_path: Path):
    """Verify v2_workspace is strictly isolated/unmounted and both standalone 002 & 005 demos remain runnable."""
    assert len(main_mod.app.openapi()["paths"]) == 87
    ws_routes = [r for r in main_mod.app.routes if r.__class__.__name__ == "APIWebSocketRoute"]
    assert len(ws_routes) == 5
    assert len(main_mod._mcp.mcp._tool_manager._tools) == 7

    forbidden_prefixes = ("tools.v2_policy", "routers", "fastapi", "mcp_server", "ws_hub", "requests", "httpx", "subprocess", "socket")
    for py_file in sorted((REPO_ROOT / "v2_workspace").glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in forbidden_prefixes:
                        assert not alias.name.startswith(bad), f"{py_file.name} imports forbidden {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for bad in forbidden_prefixes:
                    assert not mod.startswith(bad), f"{py_file.name} imports from forbidden {mod}"

    # Existing standalone 002 demo still starts cleanly on private disposable DB
    s002, b002 = create_002_demo_server(None, host="127.0.0.1", port=0, seed=True)
    try:
        assert len(b002.handle_get_state("owner")["ideas"]) >= 1
    finally:
        s002.server_close()

    # Existing standalone 005 demo still builds and renders cleanly
    st005 = build_005_demo_state()
    assert st005["p04a"]["counts"]["open"] == 2
    assert "RIALU-005" in render_005_html(st005)
