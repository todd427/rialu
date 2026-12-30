"""G1 qualification tests: RIALU-002 strictly disposable demo DB isolation and
synthetic access read/write symmetry across tenant, classification, assigned
idea/investigation scope, and parent-child linkage."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import threading
from urllib.request import urlopen

import pytest

import db as db_mod
from v2_ideas import (
    AccessContext,
    IdeasValidationError,
    RESTRICTED_CANARY_TOKEN,
    ScopeAccessDeniedError,
    SyntheticFixtureRecallConnector,
    SyntheticRecallCandidate,
    add_notebook_contribution,
    assistant_context,
    capture_idea,
    create_demo_server,
    export_investigation_json,
    export_investigation_markdown,
    get_idea,
    get_investigation,
    get_investigation_notebook,
    init_disposable_demo_db,
    list_contributions,
    list_decision_proposals,
    list_ideas,
    list_investigations,
    open_investigation,
    owner_context,
    propose_decision,
    reopen_after_decision,
    search_scoped_records,
    suggest_related_records,
    viewer_context,
)
from v2_records.repository import create_idea as raw_create_idea

REPO_ROOT = Path(__file__).resolve().parents[2]


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _init_disposable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    db_path = tmp_path / name
    monkeypatch.setenv("RIALU_DB", str(db_path))
    db_mod.init_db(include_v2=True)
    return db_path


# ── G1-A: Strictly Disposable Demo DB Safeguards ─────────────────────────────


def test_g1_demo_rejects_existing_arbitrary_db_and_leaves_canary_untouched(tmp_path: Path):
    """Existing file/DB must fail closed without ever being opened, inspected, or modified."""
    canary = tmp_path / "caller_existing.db"
    sentinel_bytes = b"CALLER-CANARY-BYTES-DO-NOT-TOUCH-001"
    canary.write_bytes(sentinel_bytes)
    before_hash = _sha256_bytes(canary)
    before_stat = canary.stat()

    with pytest.raises((ValueError, PermissionError, FileExistsError)):
        init_disposable_demo_db(canary, seed=True)

    assert canary.exists()
    assert _sha256_bytes(canary) == before_hash
    assert canary.stat().st_size == before_stat.st_size
    assert not (tmp_path / "caller_existing.db-wal").exists()

    with pytest.raises((ValueError, PermissionError, FileExistsError)):
        create_demo_server(canary, host="127.0.0.1", port=0, seed=True)

    assert _sha256_bytes(canary) == before_hash


def test_g1_demo_rejects_symlinks_and_parent_dir_symlinks_without_touching_target(tmp_path: Path):
    """Symlink target or symlinked parent directory must fail closed without touching target."""
    real_target = tmp_path / "real_target.db"
    real_target.write_bytes(b"SYMLINK-TARGET-CANARY-DATA")
    before_hash = _sha256_bytes(real_target)

    # Direct symlink to existing target
    direct_link = tmp_path / "link_to_target.db"
    direct_link.symlink_to(real_target)
    with pytest.raises((ValueError, PermissionError, FileExistsError)):
        init_disposable_demo_db(direct_link, seed=True)
    assert _sha256_bytes(real_target) == before_hash

    # Dangling symlink (target does not exist yet) must ALSO be rejected
    dangling_target = tmp_path / "dangling_target.db"
    dangling_link = tmp_path / "dangling_link.db"
    dangling_link.symlink_to(dangling_target)
    with pytest.raises((ValueError, PermissionError, FileExistsError)):
        init_disposable_demo_db(dangling_link, seed=True)
    assert not dangling_target.exists()

    # Symlinked parent directory
    real_dir = tmp_path / "real_sub"
    real_dir.mkdir()
    link_dir = tmp_path / "link_sub"
    link_dir.symlink_to(real_dir)
    nested_target = link_dir / "demo.db"
    with pytest.raises((ValueError, PermissionError)):
        init_disposable_demo_db(nested_target, seed=True)
    assert not (real_dir / "demo.db").exists()


def test_g1_demo_rejects_traversal_real_default_paths_and_sidecars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Reject '..' path traversal, real/default paths, outside-temp paths, active RIALU_DB, and pre-existing WAL sidecars."""
    # Path traversal even if resolving into tmp_path
    sub = tmp_path / "a"
    sub.mkdir()
    traversal_path = Path(f"{sub}/../escaped_demo.db")
    with pytest.raises((ValueError, PermissionError)):
        init_disposable_demo_db(traversal_path, seed=False)
    assert not (tmp_path / "escaped_demo.db").exists()

    # Real/default paths
    for bad_path in (
        Path("rialu.db"),
        Path("./rialu.db"),
        Path("/data/rialu.db"),
        REPO_ROOT / "rialu.db",
        REPO_ROOT / "disposable_in_repo.db",
    ):
        with pytest.raises((ValueError, PermissionError)):
            init_disposable_demo_db(bad_path, seed=False)

    # Matching active RIALU_DB env path must be rejected
    active_env_db = tmp_path / "active_env.db"
    monkeypatch.setenv("RIALU_DB", str(active_env_db))
    with pytest.raises((ValueError, PermissionError)):
        init_disposable_demo_db(active_env_db, seed=False)
    assert not active_env_db.exists()

    # Pre-existing -wal sidecar alongside absent main DB fails closed and leaves sidecar untouched
    wal_canary = tmp_path / "orphan_sidecar.db-wal"
    wal_canary.write_bytes(b"WAL-CANARY-BYTES")
    wal_hash = _sha256_bytes(wal_canary)
    with pytest.raises((ValueError, PermissionError, FileExistsError)):
        init_disposable_demo_db(tmp_path / "orphan_sidecar.db", seed=False)
    assert _sha256_bytes(wal_canary) == wal_hash
    assert not (tmp_path / "orphan_sidecar.db").exists()


def test_g1_demo_cli_rejects_env_override_and_leaves_canary_untouched(tmp_path: Path):
    """CLI demo_app must fail closed when RIALU_DB or RIALU_DEMO_DB env override is supplied."""
    canary = tmp_path / "env_override_canary.db"
    canary.write_bytes(b"ENV-OVERRIDE-CANARY")
    before_hash = _sha256_bytes(canary)

    env = dict(os.environ)
    env["RIALU_TEST"] = "1"
    env["TZ"] = "UTC"
    env["RIALU_DB"] = str(canary)
    proc = subprocess.run(
        [sys.executable, "-m", "v2_ideas.demo_app", "--port", "0"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert proc.returncode != 0
    assert _sha256_bytes(canary) == before_hash

    env2 = dict(os.environ)
    env2.pop("RIALU_DB", None)
    env2["RIALU_TEST"] = "1"
    env2["TZ"] = "UTC"
    env2["RIALU_DEMO_DB"] = str(canary)
    proc2 = subprocess.run(
        [sys.executable, "-m", "v2_ideas.demo_app", "--port", "0"],
        cwd=str(REPO_ROOT),
        env=env2,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert proc2.returncode != 0
    assert _sha256_bytes(canary) == before_hash


def test_g1_demo_default_private_tempdir_and_explicit_disposable_lifecycle(tmp_path: Path):
    """Default mode creates private 0o700 temp dir & 0o600 DB and cleans up; explicit mode preserves caller dir."""
    # 1. Default (db_path=None): creates private temp dir, serves loopback, cleans up on close
    server, backend = create_demo_server(None, host="127.0.0.1", port=0, seed=True)
    db_file = backend.db_path
    db_dir = db_file.parent
    try:
        assert db_file.exists()
        assert stat.S_IMODE(db_dir.stat().st_mode) == 0o700
        assert stat.S_IMODE(db_file.stat().st_mode) == 0o600

        host, port = server.server_address[:2]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with urlopen(f"http://{host}:{port}/api/demo/state?scope=owner", timeout=5) as resp:
                assert resp.status == 200
                data = json.loads(resp.read().decode("utf-8"))
                assert data["proposal_only"] is True
                assert len(data["ideas"]) >= 1
        finally:
            server.shutdown()
            t.join(timeout=5)
    finally:
        server.server_close()

    assert not db_file.exists()
    assert not db_dir.exists()

    # 2. Explicit safe disposable path inside tmp_path: creates 0o600 file, never removes caller dir
    caller_dir = tmp_path / "caller_disposable_dir"
    caller_dir.mkdir()
    marker = caller_dir / "caller_sibling.txt"
    marker.write_text("preserve me", encoding="utf-8")
    explicit_db = caller_dir / "fresh_demo.db"

    server2, backend2 = create_demo_server(explicit_db, host="127.0.0.1", port=0, seed=True)
    try:
        assert explicit_db.exists()
        assert stat.S_IMODE(explicit_db.stat().st_mode) == 0o600
    finally:
        server2.server_close()

    assert caller_dir.exists()
    assert marker.read_text(encoding="utf-8") == "preserve me"


# ── G1-B: Synthetic Access Read/Write Symmetry & Fail-Closed Identities ──────


def test_g1_scope_absent_identity_never_broadens_restricted_read_or_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Absent idea_uid or investigation_uid must NEVER broaden a pinned scope on read, write, or recall."""
    _init_disposable(tmp_path, monkeypatch, "g1_absent_id.db")
    owner = owner_context()

    with db_mod.db() as conn:
        idea_a = capture_idea(conn, owner, idea_sentence="Idea A for pinned assistant.")
        idea_b = capture_idea(conn, owner, idea_sentence="Idea B outside pinned scope.")
        inv_linked_a = open_investigation(conn, owner, idea_uid=idea_a["idea_uid"], question="Linked to A")
        inv_standalone = open_investigation(conn, owner, idea_uid=None, question="Standalone without idea_uid")

        # Assistant pinned ONLY to assigned_idea_uids={idea_a}
        asst_idea_only = assistant_context(
            actor_id="asst-pinned-idea",
            assigned_idea_uids={idea_a["idea_uid"]},
            assigned_investigation_uids=None,
        )

        # Positive: can read idea_a and inv_linked_a, can write contribution to inv_linked_a
        assert get_idea(conn, asst_idea_only, idea_a["idea_uid"])["idea_uid"] == idea_a["idea_uid"]
        assert get_investigation(conn, asst_idea_only, inv_linked_a["investigation_uid"])["investigation_uid"] == inv_linked_a["investigation_uid"]
        add_notebook_contribution(
            conn,
            asst_idea_only,
            investigation_uid=inv_linked_a["investigation_uid"],
            domain="context",
            epistemic_kind="observation",
            claim_summary="Allowed write on assigned idea's investigation",
        )

        # Negative: MUST NOT read OR write standalone investigation (idea_uid=None!)
        assert not asst_idea_only.can_access_record(
            tenant_scope="owner-internal",
            access_classification="internal",
            idea_uid=None,
            investigation_uid=inv_standalone["investigation_uid"],
        )
        with pytest.raises(ScopeAccessDeniedError):
            get_investigation(conn, asst_idea_only, inv_standalone["investigation_uid"])
        assert all(
            i["investigation_uid"] != inv_standalone["investigation_uid"]
            for i in list_investigations(conn, asst_idea_only)
        )
        with pytest.raises(ScopeAccessDeniedError):
            add_notebook_contribution(
                conn,
                asst_idea_only,
                investigation_uid=inv_standalone["investigation_uid"],
                domain="context",
                epistemic_kind="observation",
                claim_summary="Must be denied on standalone investigation",
            )

        # Negative: absent identity (idea_uid=None, investigation_uid=None) MUST fail both read & write!
        assert not asst_idea_only.can_access_record(
            tenant_scope="owner-internal",
            access_classification="internal",
            idea_uid=None,
            investigation_uid=None,
        )
        with pytest.raises(ScopeAccessDeniedError):
            asst_idea_only.require_write(
                tenant_scope="owner-internal",
                access_classification="internal",
                idea_uid=None,
                investigation_uid=None,
            )

        # Read/write symmetry for investigation-only pinned assistant: idea-only record denied on BOTH read & write
        asst_inv_only = assistant_context(
            actor_id="asst-pinned-inv",
            assigned_idea_uids=None,
            assigned_investigation_uids={inv_linked_a["investigation_uid"]},
        )
        assert not asst_inv_only.can_access_record(
            tenant_scope="owner-internal",
            access_classification="internal",
            idea_uid=idea_a["idea_uid"],
            investigation_uid=None,
        )
        with pytest.raises(ScopeAccessDeniedError):
            asst_inv_only.require_write(
                tenant_scope="owner-internal",
                access_classification="internal",
                idea_uid=idea_a["idea_uid"],
                investigation_uid=None,
            )

        # Empty assigned set must deny EVERYTHING fail-closed
        asst_empty = assistant_context(actor_id="asst-empty", assigned_idea_uids=frozenset())
        assert list_ideas(conn, asst_empty) == []
        assert list_investigations(conn, asst_empty) == []
        assert not asst_empty.can_access_record(
            tenant_scope="owner-internal",
            access_classification="public_safe",
            idea_uid=idea_a["idea_uid"],
        )

        # Recall MUST respect assigned scope (no unassigned fixture or project leak)
        fixture_conn = SyntheticFixtureRecallConnector(
            "scoped_synth",
            [
                SyntheticRecallCandidate(
                    record_id="ext_unassigned_01",
                    record_type="mnemos_summary_synth",
                    title="Idea A pinned assistant study",
                    excerpt="Matches Idea A keywords but has no assigned idea_uid.",
                    source_connector="scoped_synth",
                    source_ref="mnemos:synth:unassigned-01",
                    author_or_provider="synth-mnemos",
                    observed_at_utc="2026-12-30T10:00:00Z",
                    access_classification="internal",
                    tenant_scope="owner-internal",
                ),
                SyntheticRecallCandidate(
                    record_id="ext_other_idea_02",
                    record_type="mnemos_summary_synth",
                    title="Idea A pinned assistant study other",
                    excerpt="Tagged with idea_b outside caller scope.",
                    source_connector="scoped_synth",
                    source_ref="mnemos:synth:other-02",
                    author_or_provider="synth-mnemos",
                    observed_at_utc="2026-12-30T10:00:00Z",
                    access_classification="internal",
                    tenant_scope="owner-internal",
                    idea_uid=idea_b["idea_uid"],
                ),
                SyntheticRecallCandidate(
                    record_id="ext_assigned_idea_03",
                    record_type="mnemos_summary_synth",
                    title="Idea A assigned related record",
                    excerpt="Matches Idea A and explicitly linked to idea_a.",
                    source_connector="scoped_synth",
                    source_ref="mnemos:synth:assigned-03",
                    author_or_provider="synth-mnemos",
                    observed_at_utc="2026-12-30T10:00:00Z",
                    access_classification="internal",
                    tenant_scope="owner-internal",
                    idea_uid=idea_a["idea_uid"],
                ),
            ],
        )
        recall_res = suggest_related_records(
            conn,
            asst_idea_only,
            idea_uid=idea_a["idea_uid"],
            connectors=[fixture_conn],
        )
        returned_ids = {s["record_id"] for s in recall_res["suggestions"]}
        assert "ext_unassigned_01" not in returned_ids
        assert "ext_other_idea_02" not in returned_ids
        assert "ext_assigned_idea_03" in returned_ids
        assert recall_res["total_permitted_matches"] == 1


def test_g1_role_classification_matrix_and_explicit_creation_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Enforce role+classification ceilings, explicit creation policy, and missing/ambiguous identity checks."""
    _init_disposable(tmp_path, monkeypatch, "g1_role_class.db")
    owner = owner_context()

    # Non-owner roles MUST NOT hold 'restricted' classification clearance
    for role in ("research_assistant", "external_reviewer", "read_only_viewer"):
        with pytest.raises((IdeasValidationError, ScopeAccessDeniedError)):
            AccessContext(
                actor_id=f"bad-{role}",
                actor_role=role,
                allowed_classifications=frozenset({"public_safe", "restricted"}),
                can_write=(role != "read_only_viewer"),
            )

    with db_mod.db() as conn:
        idea_a = capture_idea(conn, owner, idea_sentence="Root idea A.")
        idea_b = capture_idea(conn, owner, idea_sentence="Root idea B.")

        # Scoped owner pinned to idea_a: explicit creation policy blocks new root ideas & unassigned investigations
        scoped_owner = AccessContext(
            actor_id="owner-scoped",
            actor_role="owner",
            allowed_classifications=frozenset({"public_safe", "internal", "restricted"}),
            assigned_idea_uids=frozenset({idea_a["idea_uid"]}),
            can_write=True,
        )
        with pytest.raises(ScopeAccessDeniedError):
            capture_idea(conn, scoped_owner, idea_sentence="Should not mint unassigned root idea")
        with pytest.raises(ScopeAccessDeniedError):
            open_investigation(conn, scoped_owner, idea_uid=None, question="Standalone unassigned inv")
        with pytest.raises(ScopeAccessDeniedError):
            open_investigation(conn, scoped_owner, idea_uid=idea_b["idea_uid"], question="Unassigned idea B")
        # Opening investigation linked to assigned idea_a succeeds when assigned_investigation_uids is None
        inv_ok = open_investigation(conn, scoped_owner, idea_uid=idea_a["idea_uid"], question="Assigned idea A inv")
        assert inv_ok["idea_uid"] == idea_a["idea_uid"]

        # Raw v2_ideas row missing metadata must fail closed for non-owner (never silently default to internal)
        raw_row = raw_create_idea(conn, title="Raw No Meta Idea", owner_prose="Sensitive raw row")
        asst = assistant_context(actor_id="asst-broad")
        viewer = viewer_context()
        with pytest.raises(ScopeAccessDeniedError):
            get_idea(conn, asst, str(raw_row["idea_uid"]))
        with pytest.raises(ScopeAccessDeniedError):
            get_idea(conn, viewer, str(raw_row["idea_uid"]))
        assert all(i["idea_uid"] != str(raw_row["idea_uid"]) for i in list_ideas(conn, asst))


def test_g1_parent_child_linkage_id_mismatch_and_parent_classification_containment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Prevent cross-scope ID mismatches, classification downgrades, and parent-child leakage in search/contributions."""
    _init_disposable(tmp_path, monkeypatch, "g1_linkage.db")
    owner = owner_context()

    with db_mod.db() as conn:
        idea_1 = capture_idea(conn, owner, idea_sentence="Public safe idea one.", access_classification="public_safe")
        idea_2 = capture_idea(conn, owner, idea_sentence="Internal idea two.", access_classification="internal")
        idea_restricted = capture_idea(
            conn,
            owner,
            idea_sentence=f"Restricted parent idea {RESTRICTED_CANARY_TOKEN}",
            access_classification="restricted",
        )

        # Cannot downgrade child investigation classification below restricted parent idea
        with pytest.raises((ScopeAccessDeniedError, IdeasValidationError)):
            open_investigation(
                conn,
                owner,
                idea_uid=idea_restricted["idea_uid"],
                question="Attempted public downgrade of restricted idea",
                access_classification="public_safe",
            )

        # Standalone investigation + mismatched idea_uid on add_notebook_contribution MUST fail closed
        inv_standalone = open_investigation(conn, owner, idea_uid=None, question="Standalone inv")
        with pytest.raises(IdeasValidationError):
            add_notebook_contribution(
                conn,
                owner,
                investigation_uid=inv_standalone["investigation_uid"],
                idea_uid=idea_2["idea_uid"],
                domain="context",
                epistemic_kind="observation",
                claim_summary="Mismatched idea_uid on standalone investigation",
            )

        # Cross-idea contradicts_uid and supersedes_uid on idea-only contributions MUST fail closed
        c_idea1 = add_notebook_contribution(
            conn,
            owner,
            idea_uid=idea_1["idea_uid"],
            domain="context",
            epistemic_kind="observation",
            claim_summary="Idea 1 note",
            access_classification="public_safe",
        )
        c_idea2 = add_notebook_contribution(
            conn,
            owner,
            idea_uid=idea_2["idea_uid"],
            domain="context",
            epistemic_kind="observation",
            claim_summary="Idea 2 note",
            access_classification="internal",
        )
        with pytest.raises(IdeasValidationError):
            add_notebook_contribution(
                conn,
                owner,
                idea_uid=idea_1["idea_uid"],
                domain="context",
                epistemic_kind="judgement",
                claim_summary="Cross-idea contradiction should fail",
                contradicts_uid=c_idea2["contribution_uid"],
            )
        with pytest.raises(IdeasValidationError):
            add_notebook_contribution(
                conn,
                owner,
                idea_uid=idea_1["idea_uid"],
                domain="context",
                epistemic_kind="observation",
                claim_summary="Cross-idea supersession should fail",
                supersedes_uid=c_idea2["contribution_uid"],
                revision_reason="Cross-idea hijack",
            )

        # Mismatched investigation_uid + idea_uid in decisions & list_contributions MUST fail closed
        inv_1 = open_investigation(conn, owner, idea_uid=idea_1["idea_uid"], question="Inv for idea 1", access_classification="public_safe")
        ev_inv1 = add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv_1["investigation_uid"],
            domain="feasibility",
            epistemic_kind="observation",
            claim_summary="Inv 1 evidence",
            access_classification="public_safe",
        )
        with pytest.raises(IdeasValidationError):
            propose_decision(
                conn,
                owner,
                investigation_uid=inv_1["investigation_uid"],
                idea_uid=idea_2["idea_uid"],
                choice="investigate_further",
                rationale="Mismatched IDs",
                reviewed_evidence_uids=[ev_inv1["contribution_uid"]],
                idempotency_key="mismatch-dec-1",
            )
        with pytest.raises(IdeasValidationError):
            list_decision_proposals(conn, owner, investigation_uid=inv_1["investigation_uid"], idea_uid=idea_2["idea_uid"])
        with pytest.raises(IdeasValidationError):
            list_contributions(conn, owner, investigation_uid=inv_1["investigation_uid"], idea_uid=idea_2["idea_uid"])
        with pytest.raises(IdeasValidationError):
            reopen_after_decision(conn, owner, investigation_uid=inv_1["investigation_uid"], idea_uid=idea_2["idea_uid"], reason="Mismatch")

        # Parent-child classification containment: public_safe contribution inside a restricted investigation
        # MUST NOT leak in unscoped list_contributions or search_scoped_records!
        inv_restricted = open_investigation(
            conn,
            owner,
            idea_uid=idea_restricted["idea_uid"],
            question="Restricted investigation container",
            access_classification="restricted",
        )
        add_notebook_contribution(
            conn,
            owner,
            investigation_uid=inv_restricted["investigation_uid"],
            domain="context",
            epistemic_kind="observation",
            claim_summary="PUBLIC-SAFE-CHILD-INSIDE-RESTRICTED-PARENT-CANARY",
            access_classification="public_safe",
        )

        asst = assistant_context(actor_id="asst-broad")
        viewer = viewer_context()
        for ctx in (asst, viewer):
            unscoped_c = list_contributions(conn, ctx)
            assert "PUBLIC-SAFE-CHILD-INSIDE-RESTRICTED-PARENT-CANARY" not in json.dumps(unscoped_c)
            sr = search_scoped_records(conn, ctx, query="PUBLIC-SAFE-CHILD-INSIDE-RESTRICTED-PARENT-CANARY")
            assert sr["total_count"] == 0
            assert sr["items"] == []

        # Idea-level decision proposal appears in scoped search for authorized viewer/owner, hidden from unassigned
        propose_decision(
            conn,
            owner,
            idea_uid=idea_1["idea_uid"],
            choice="defer",
            rationale="IDEA-LEVEL-PROPOSAL-SEARCH-MARKER defer until sprint two",
            reviewed_evidence_uids=[c_idea1["contribution_uid"]],
            defer_tags=["sprint-two"],
            access_classification="public_safe",
            idempotency_key="idea1-defer-search",
        )
        owner_prop_search = search_scoped_records(conn, owner, query="IDEA-LEVEL-PROPOSAL-SEARCH-MARKER")
        assert owner_prop_search["total_count"] == 1
        viewer_prop_search = search_scoped_records(conn, viewer, query="IDEA-LEVEL-PROPOSAL-SEARCH-MARKER")
        assert viewer_prop_search["total_count"] == 1
        unassigned_asst = assistant_context(actor_id="asst-other", assigned_idea_uids={idea_2["idea_uid"]})
        assert search_scoped_records(conn, unassigned_asst, query="IDEA-LEVEL-PROPOSAL-SEARCH-MARKER")["total_count"] == 0
        # Scoped export count & provenance consistency
        asst_inv1 = assistant_context(
            actor_id="asst-inv1",
            assigned_idea_uids={idea_1["idea_uid"]},
            assigned_investigation_uids={inv_1["investigation_uid"]},
        )
        exp_json = export_investigation_json(conn, asst_inv1, inv_1["investigation_uid"])
        exp_md = export_investigation_markdown(conn, asst_inv1, inv_1["investigation_uid"])
        assert exp_json["counts"]["total_visible_contributions"] == 1
        assert "Inv 1 evidence" in exp_md
        assert RESTRICTED_CANARY_TOKEN not in exp_md
