"""RIALU-002 G4 tests: Scoped search & export excluding restricted notes/canaries/counts,
end-to-end fixture from one sentence to reasoned decision proposal, standalone unmounted
keyboard-operable accessible local demo, and boundary/protected-path isolation checks."""

from __future__ import annotations

import ast
from html.parser import HTMLParser
import json
from pathlib import Path
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

import db as db_mod
import main as main_mod
from v2_ideas import (
    RESTRICTED_CANARY_TOKEN,
    RESTRICTED_RECALL_CANARY,
    assistant_context,
    create_demo_server,
    export_investigation_json,
    export_investigation_markdown,
    owner_context,
    search_scoped_records,
    seed_end_to_end_fixture,
    viewer_context,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _init_disposable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    db_path = tmp_path / name
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    return db_path


def test_g4_01_scoped_search_and_export_exclude_restricted_notes_canaries_and_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """G4: Scoped search and JSON/Markdown exports withhold restricted notes, canaries, snippets, and counts."""
    _init_disposable(tmp_path, monkeypatch, "g4_search_export.db")
    owner = owner_context()

    with db_mod.db() as conn:
        seeded = seed_end_to_end_fixture(conn)
        inv_uid = seeded["investigation_primary"]["investigation_uid"]
        idea_uid = seeded["idea_primary"]["idea_uid"]
        asst = assistant_context(
            actor_id="synth-assistant-alpha",
            assigned_idea_uids={idea_uid},
            assigned_investigation_uids={inv_uid},
        )

        # 1. Owner search finds the restricted canary; assistant search returns 0 matches & 0 snippets
        owner_canary = search_scoped_records(conn, owner, query=RESTRICTED_CANARY_TOKEN)
        assert owner_canary["total_count"] >= 2  # restricted idea + restricted owner note

        asst_canary = search_scoped_records(conn, asst, query=RESTRICTED_CANARY_TOKEN)
        assert asst_canary["total_count"] == 0
        assert asst_canary["items"] == []
        assert asst_canary["restricted_excluded_without_count_leak"] is True
        assert RESTRICTED_CANARY_TOKEN not in json.dumps(asst_canary["items"])

        # Broad search also excludes restricted notes and restricted counts
        owner_all = search_scoped_records(conn, owner, query="")
        asst_all = search_scoped_records(conn, asst, query="")
        assert RESTRICTED_CANARY_TOKEN in json.dumps(owner_all)
        assert RESTRICTED_CANARY_TOKEN not in json.dumps(asst_all)
        assert asst_all["total_count"] < owner_all["total_count"]

        # 2. Scoped JSON & Markdown export exclude restricted owner note & canary completely
        owner_json = export_investigation_json(conn, owner, inv_uid)
        asst_json = export_investigation_json(conn, asst, inv_uid)
        assert RESTRICTED_CANARY_TOKEN in json.dumps(owner_json)
        assert RESTRICTED_CANARY_TOKEN not in json.dumps(asst_json)
        assert asst_json["synthetic_identity_scope"]["restricted_policy"] == "excluded_without_count_leak"
        assert asst_json["counts"]["total_visible_contributions"] == owner_json["counts"]["total_visible_contributions"] - 1

        owner_md = export_investigation_markdown(conn, owner, inv_uid)
        asst_md = export_investigation_markdown(conn, asst, inv_uid)
        assert RESTRICTED_CANARY_TOKEN in owner_md
        assert RESTRICTED_CANARY_TOKEN not in asst_md
        assert "Contradictory Claims Preserved" in asst_md
        assert "Missing Evidence & Unavailable Sources" in asst_md
        assert "Proposal Only" in asst_md


def test_g4_02_end_to_end_fixture_from_one_sentence_to_reasoned_decision_proposal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """End-to-end fixture validates one-sentence idea -> notebook -> contradictions -> reopen -> proposal."""
    _init_disposable(tmp_path, monkeypatch, "g4_e2e.db")

    with db_mod.db() as conn:
        seeded = seed_end_to_end_fixture(conn)
        assert seeded["infra_counts_unchanged"] is True
        assert seeded["idea_primary"]["explicit_title"] is False
        assert seeded["proposals"]["primary_rev1_defer"]["choice"] == "defer"
        assert seeded["proposals"]["primary_rev1_defer"]["state"] == "proposal"
        assert seeded["proposals"]["primary_rev2_extend"]["choice"] == "extend_existing"
        assert seeded["proposals"]["primary_rev2_extend"]["state"] == "proposal"
        assert seeded["proposals"]["primary_rev2_extend"]["supersedes_revision_uid"] == (
            seeded["proposals"]["primary_rev1_defer"]["revision_uid"]
        )
        assert seeded["reopened_info"]["subject"]["state"] == "reopened"
        assert seeded["reopened_info"]["prior_proposal_count_preserved"] == 1


def test_g4_03_standalone_demo_loopback_http_workflow_and_scope_denial(tmp_path: Path):
    """Standalone unmounted demo serves HTML and API on 127.0.0.1 over disposable SQLite with full workflow."""
    demo_db = tmp_path / "standalone_demo.db"
    server, backend = create_demo_server(demo_db, host="127.0.0.1", port=0, seed=True)
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # 1. GET / returns standalone semantic HTML (zero external CDN URLs)
        with urlopen(f"{base_url}/", timeout=5) as resp:
            assert resp.status == 200
            html_body = resp.read().decode("utf-8")
            assert "Rialú v2 — Ideas &amp; Research Investigations" in html_body
            assert "https://" not in html_body and "http://" not in html_body

        # 2. GET /api/demo/state as owner vs assistant
        with urlopen(f"{base_url}/api/demo/state?scope=owner", timeout=5) as resp:
            owner_state = json.loads(resp.read().decode("utf-8"))
        with urlopen(f"{base_url}/api/demo/state?scope=assistant", timeout=5) as resp:
            asst_state = json.loads(resp.read().decode("utf-8"))

        assert owner_state["proposal_only"] is True
        assert RESTRICTED_CANARY_TOKEN in json.dumps(owner_state)
        assert RESTRICTED_CANARY_TOKEN not in json.dumps(asst_state)
        assert len(asst_state["ideas"]) < len(owner_state["ideas"])

        inv_uid = owner_state["investigations"][0]["investigation_uid"]

        # 3. Scoped recall & search & export exclude restricted canaries for assistant
        with urlopen(f"{base_url}/api/demo/recall?scope=assistant&investigation_uid={inv_uid}", timeout=5) as resp:
            recall_data = json.loads(resp.read().decode("utf-8"))
            assert recall_data["synthetic_only"] is True
            assert RESTRICTED_RECALL_CANARY not in json.dumps(recall_data)

        with urlopen(f"{base_url}/api/demo/search?scope=assistant&q={RESTRICTED_CANARY_TOKEN}", timeout=5) as resp:
            search_data = json.loads(resp.read().decode("utf-8"))
            assert search_data["total_count"] == 0

        with urlopen(f"{base_url}/api/demo/export/{inv_uid}?scope=assistant&format=markdown", timeout=5) as resp:
            exp_data = json.loads(resp.read().decode("utf-8"))
            assert RESTRICTED_CANARY_TOKEN not in exp_data["markdown"]

        # 4. Interactive POST /api/demo/ideas, /contributions, /decisions, /deferred, /reopen, JSON export
        req = Request(
            f"{base_url}/api/demo/ideas?scope=owner",
            data=json.dumps({"idea_sentence": "Loopback demo captured idea.", "tags": ["demo-test"]}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=5) as resp:
            assert resp.status == 201
            created = json.loads(resp.read().decode("utf-8"))
            assert created["idea"]["idea_sentence"] == "Loopback demo captured idea."

        # Append contribution as assistant via loopback POST
        c_req = Request(
            f"{base_url}/api/demo/contributions?scope=assistant",
            data=json.dumps({
                "investigation_uid": inv_uid,
                "domain": "alternatives",
                "epistemic_kind": "hypothesis",
                "claim_summary": "Loopback assistant hypothesis",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(c_req, timeout=5) as resp:
            assert resp.status == 201
            c_created = json.loads(resp.read().decode("utf-8"))
            new_ev_uid = c_created["contribution"]["contribution_uid"]

        # Submit proposal via loopback POST (always state='proposal')
        d_req = Request(
            f"{base_url}/api/demo/decisions?scope=owner",
            data=json.dumps({
                "investigation_uid": inv_uid,
                "choice": "investigate_further",
                "rationale": "Loopback demo proposal check.",
                "reviewed_evidence_uids": [new_ev_uid],
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(d_req, timeout=5) as resp:
            assert resp.status == 201
            d_created = json.loads(resp.read().decode("utf-8"))
            assert d_created["proposal"]["state"] == "proposal"

        # Check deferred list & reopen via loopback POST
        with urlopen(f"{base_url}/api/demo/deferred?scope=owner&tag=q1-review", timeout=5) as resp:
            def_data = json.loads(resp.read().decode("utf-8"))
            assert def_data["count"] == 1
            def_item = def_data["items"][0]

        r_req = Request(
            f"{base_url}/api/demo/reopen?scope=owner",
            data=json.dumps({
                "subject_type": def_item["subject_type"],
                "subject_uid": def_item["subject_uid"],
                "reason": "Loopback demo reopen test.",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(r_req, timeout=5) as resp:
            assert resp.status == 200
            r_data = json.loads(resp.read().decode("utf-8"))
            assert r_data["subject"]["state"] == "reopened"

        # JSON export via loopback excludes restricted canary for assistant
        with urlopen(f"{base_url}/api/demo/export/{inv_uid}?scope=assistant&format=json", timeout=5) as resp:
            json_exp = json.loads(resp.read().decode("utf-8"))
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(json_exp)

        # 5. Viewer scope POST fails closed with HTTP 403
        bad_req = Request(
            f"{base_url}/api/demo/ideas?scope=viewer",
            data=json.dumps({"idea_sentence": "Should fail 403"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(HTTPError) as exc_info:
            urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 403

        # 6. Attempting requested_state='approved' on /api/demo/decisions fails closed with HTTP 403
        priv_req = Request(
            f"{base_url}/api/demo/decisions?scope=owner",
            data=json.dumps({
                "investigation_uid": inv_uid,
                "choice": "create",
                "rationale": "Attempted approval",
                "reviewed_evidence_uids": [backend.seed_info["contributions"]["alpha_orig"]["contribution_uid"]],
                "requested_state": "approved",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(HTTPError) as exc_info2:
            urlopen(priv_req, timeout=5)
        assert exc_info2.value.code == 403

        # 7. Refusing non-loopback host fails closed
        with pytest.raises(ValueError):
            create_demo_server(tmp_path / "bad_host.db", host="0.0.0.0", port=0)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


class _A11yAuditParser(HTMLParser):
    """Structural HTML accessibility auditor (explicitly NOT a substitute for manual AT/AAA testing)."""

    def __init__(self) -> None:
        super().__init__()
        self.landmarks: set[str] = set()
        self.label_fors: set[str] = set()
        self.control_ids: dict[str, str] = {}
        self.radios: list[dict[str, str]] = []
        self.fieldsets: int = 0
        self.legends: int = 0
        self.live_regions: list[dict[str, str]] = []
        self.has_skip_link: bool = False
        self.has_h1: bool = False
        self.palette_options: set[str] = set()
        self._in_palette_select: bool = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        if tag in {"header", "nav", "main", "footer"}:
            self.landmarks.add(tag)
        if tag == "h1":
            self.has_h1 = True
        if tag == "a" and attr_map.get("href") == "#main-content":
            self.has_skip_link = True
        if tag == "label" and attr_map.get("for"):
            self.label_fors.add(attr_map["for"])
        if tag in {"input", "select", "textarea"} and attr_map.get("id"):
            self.control_ids[attr_map["id"]] = tag
        if tag == "input" and attr_map.get("type") == "radio":
            self.radios.append(attr_map)
        if tag == "fieldset":
            self.fieldsets += 1
        if tag == "legend":
            self.legends += 1
        if attr_map.get("role") in {"status", "alert"} or attr_map.get("aria-live"):
            self.live_regions.append(attr_map)
        if tag == "select" and attr_map.get("id") == "palette-select":
            self._in_palette_select = True
        if tag == "option" and self._in_palette_select:
            self.palette_options.add(attr_map.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "select" and self._in_palette_select:
            self._in_palette_select = False


def test_g4_04_semantic_html_keyboard_labels_palettes_focus_and_honest_a11y_limits():
    """Verify semantic landmarks, explicit labels for every input/choice, 5 palettes, focus CSS, and manual AT disclosure."""
    html_text = (REPO_ROOT / "v2_ideas" / "demo_ui.html").read_text(encoding="utf-8")
    parser = _A11yAuditParser()
    parser.feed(html_text)

    # Landmarks, skip link, heading hierarchy
    assert {"header", "nav", "main", "footer"}.issubset(parser.landmarks)
    assert parser.has_skip_link is True
    assert parser.has_h1 is True

    # Every static form control has a matching <label for="...">
    unlabelled = set(parser.control_ids.keys()) - parser.label_fors
    assert unlabelled == set(), f"Unlabelled form controls: {unlabelled}"

    # All 5 decision choices exist as labelled radio inputs inside fieldset/legend
    radio_values = {r.get("value") for r in parser.radios}
    assert radio_values == {"create", "extend_existing", "investigate_further", "defer", "abandon"}
    assert parser.fieldsets >= 2 and parser.legends >= 2

    # Live status & error alert regions exist
    roles = {r.get("role") for r in parser.live_regions}
    assert "status" in roles and "alert" in roles

    # All 5 product palette options (Dark, Light, Paper, Contrast, System)
    assert parser.palette_options == {"system", "dark", "light", "paper", "contrast"}
    assert ":focus-visible" in html_text
    assert "overflow-wrap: anywhere" in html_text
    assert "No WCAG 2.2 AAA compliance claim is made by automated checks alone" in html_text


def test_g4_05_zero_router_mount_zero_policy_import_and_stdlib_clean_import():
    """Verify v2_ideas is unmounted from main.py/routers/mcp_server and imports zero tools.v2_policy or network libs."""
    # Inherited route/tool counts remain strictly unchanged
    assert len(main_mod.app.openapi()["paths"]) == 87
    assert len(main_mod._mcp.mcp._tool_manager._tools) == 7

    # Static AST check across v2_ideas/*.py: zero imports of tools.v2_policy, routers, requests, httpx, subprocess
    forbidden_prefixes = ("tools.v2_policy", "routers", "requests", "httpx", "subprocess", "socket")
    for py_file in sorted((REPO_ROOT / "v2_ideas").glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in forbidden_prefixes:
                        assert not alias.name.startswith(bad), f"{py_file} imports forbidden {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for bad in forbidden_prefixes:
                    assert not mod.startswith(bad), f"{py_file} imports from forbidden {mod}"
