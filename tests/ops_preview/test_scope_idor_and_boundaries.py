"""
tests/ops_preview/test_scope_idor_and_boundaries.py — Adversarial tests for
actor/scope injection & IDOR across list/count/details/history/export/mutations,
external-execution sentinels, AST import isolation, v1/v2 schema & 6 checksum
preservation, and zero premature runpy import warnings.
"""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from v2_ops_preview.adapter_seam import (
    FORBIDDEN_BYPASS_FLAGS,
    FakeExecutorAdapter,
    stage_safe_argv,
)
from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewValidationError,
)
from v2_ops_preview.fixtures import (
    RESTRICTED_CANARY_BRIEF_UID,
    RESTRICTED_CANARY_INVESTIGATION_UID,
    RESTRICTED_CANARY_PROGRAMME_UID,
    RESTRICTED_CANARY_PROJECT_UID,
    RESTRICTED_CANARY_SESSION_UID,
    RESTRICTED_CANARY_TOKEN,
    build_synthetic_ops_fixture_bundle,
)
from v2_ops_preview.ledger import init_disposable_ops_preview_db

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_backend(tmp_path: Path) -> OpsPreviewBackend:
    bundle = build_synthetic_ops_fixture_bundle(coverage_mode="default")
    db_file = tmp_path / "ops_scope.db"
    init_disposable_ops_preview_db(db_file, bundle, _already_created=True)
    return OpsPreviewBackend(db_file, fixture_bundle=bundle)


def test_idor_and_restricted_canary_isolation_across_all_surfaces(tmp_path: Path):
    backend = _make_backend(tmp_path)

    # Owner records a decision & work intent on the restricted canary first
    _, owner_dec = backend.handle_post_review_intent(
        "owner",
        {
            "request_uid": "req_owner_canary_dec",
            "brief_uid": RESTRICTED_CANARY_BRIEF_UID,
            "expected_revision": 1,
            "evidence_ref": "evd_canary_restricted_report",
            "disposition": "follow_on",
            "note": f"Owner note {RESTRICTED_CANARY_TOKEN}",
        },
    )
    assert owner_dec["status"] == "recorded_demo"

    owner_port = backend.handle_get_portfolio("owner")
    assert owner_port["project_count"] == 172

    for non_owner in ("assistant", "viewer"):
        # 1. Portfolio list + counts + coverage MUST exclude canary completely
        port = backend.handle_get_portfolio(non_owner)
        port_json = json.dumps(port)
        assert RESTRICTED_CANARY_TOKEN not in port_json
        assert RESTRICTED_CANARY_PROJECT_UID not in port_json
        assert RESTRICTED_CANARY_BRIEF_UID not in port_json
        assert port["project_count"] < owner_port["project_count"]
        assert port["coverage"]["total_known"] < owner_port["coverage"]["total_known"]

        # 2. Direct project / brief / programme detail & filter IDOR -> 403 denied
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_project_detail(non_owner, RESTRICTED_CANARY_PROJECT_UID)
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_brief_detail(non_owner, RESTRICTED_CANARY_BRIEF_UID)
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_portfolio(non_owner, project_uid=RESTRICTED_CANARY_PROJECT_UID)
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_portfolio(non_owner, programme_uid=RESTRICTED_CANARY_PROGRAMME_UID)

        # 3. Sessions list excludes restricted canary session
        ses_json = json.dumps(backend.handle_get_sessions(non_owner))
        assert RESTRICTED_CANARY_SESSION_UID not in ses_json
        assert RESTRICTED_CANARY_TOKEN not in ses_json

        # 4. Decisions history & export exclude canary decisions & evidence
        dec_json = json.dumps(backend.handle_get_decisions(non_owner))
        exp_json = json.dumps(backend.handle_get_decisions_export(non_owner))
        assert RESTRICTED_CANARY_TOKEN not in dec_json
        assert RESTRICTED_CANARY_BRIEF_UID not in dec_json
        assert RESTRICTED_CANARY_TOKEN not in exp_json
        assert RESTRICTED_CANARY_BRIEF_UID not in exp_json

        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_decisions(non_owner, brief_uid=RESTRICTED_CANARY_BRIEF_UID)
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_decisions_export(non_owner, brief_uid=RESTRICTED_CANARY_BRIEF_UID)

        # 5. W9 bridge endpoints (P04a, ideas, research, export) exclude restricted canary
        for w9_payload in (
            backend.handle_get_w9_p04a(non_owner),
            backend.handle_get_w9_ideas(non_owner),
            backend.handle_get_w9_research(non_owner),
        ):
            assert RESTRICTED_CANARY_TOKEN not in json.dumps(w9_payload)
            assert RESTRICTED_CANARY_INVESTIGATION_UID not in json.dumps(w9_payload)

        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_w9_research(non_owner, investigation_uid=RESTRICTED_CANARY_INVESTIGATION_UID)
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_get_w9_export(non_owner, RESTRICTED_CANARY_INVESTIGATION_UID, fmt="markdown")

        # 6. Mutations targeting restricted canary denied
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_post_review_intent(
                non_owner,
                {
                    "request_uid": f"req_{non_owner}_canary_rev",
                    "brief_uid": RESTRICTED_CANARY_BRIEF_UID,
                    "expected_revision": 2,
                    "evidence_ref": "evd_canary_restricted_report",
                    "disposition": "request_revision",
                },
            )
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_post_work_intent(
                non_owner,
                {
                    "request_uid": f"req_{non_owner}_canary_work",
                    "project_uid": RESTRICTED_CANARY_PROJECT_UID,
                    "instruction": "Attempt canary access",
                    "coder": "auto",
                    "worker": "auto",
                    "permission_profile": "read_only_review",
                },
            )
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_post_session_intent(
                non_owner,
                {
                    "request_uid": f"req_{non_owner}_canary_ses",
                    "session_uid": RESTRICTED_CANARY_SESSION_UID,
                    "expected_revision": 1,
                    "operation": "handoff",
                },
            )


def test_role_and_scope_injection_enforcement(tmp_path: Path):
    backend = _make_backend(tmp_path)

    # Unknown scope fails closed
    with pytest.raises(OpsPreviewValidationError):
        backend.handle_get_portfolio("superadmin")

    # Viewer cannot mutate anything
    with pytest.raises(OpsPreviewAccessDeniedError):
        backend.handle_post_work_intent(
            "viewer",
            {
                "request_uid": "req_viewer_work",
                "instruction": "Viewer attempt",
                "coder": "auto",
                "worker": "auto",
                "permission_profile": "read_only_review",
            },
        )
    with pytest.raises(OpsPreviewAccessDeniedError):
        backend.handle_post_auth_intent(
            "viewer",
            {
                "request_uid": "req_viewer_auth",
                "worker_uid": "wrk_poppy",
                "coder": "agy",
                "method": "provider_account",
            },
        )

    # OPS-REV-01: Decision events are owner-only across ALL dispositions (assistant gets 403, zero mutation);
    # hosted assistants propose only via held work intents or drafts!
    for disp in ("accept_bounded", "decline", "retain_block", "reopen", "follow_on", "request_revision", "defer"):
        req_body = {
            "request_uid": f"req_asst_forbidden_{disp}",
            "brief_uid": "brf_rialu_w9_001",
            "expected_revision": 1,
            "evidence_ref": "evd_rialu_w9_report",
            "disposition": disp,
            **({"revisit_at": "2027-01-08T12:00:00Z"} if disp == "defer" else {}),
        }
        with pytest.raises(OpsPreviewAccessDeniedError):
            backend.handle_post_review_intent("assistant", req_body)

    # Assistant CAN still propose via held work intents without mutating owner decision state
    code, prop = backend.handle_post_work_intent(
        "assistant",
        {
            "request_uid": "req_asst_propose_work_ok",
            "project_uid": "prj_rialu_001",
            "brief_uid": "brf_rialu_w9_001",
            "instruction": "Assistant held work proposal only.",
            "coder": "auto",
            "worker": "auto",
            "permission_profile": "read_only_review",
        },
    )
    assert code == 201
    assert prop["status"] == "held"
    assert prop["authority_conferred"] == 0
    assert prop["dispatch_performed"] is False


def test_sentinel_all_external_execution_methods_forbidden_and_safe_argv():
    adapter = FakeExecutorAdapter()
    for method_name in (
        "spawn_worker_process",
        "dispatch_job_to_timire",
        "fetch_live_git_remote",
        "connect_live_rialu_db",
        "invoke_provider_auth_network",
        "grant_execution_authority",
    ):
        with pytest.raises(OpsPreviewExternalExecutionForbiddenError):
            getattr(adapter, method_name)()

    # Safe argv staging never uses shell concatenation or forbidden bypass flags
    for coder in ("agy", "codex", "claude", "mcode"):
        staged = stage_safe_argv(
            coder=coder,
            operation="start",
            instruction="Check $(whoami) && rm -rf / ; echo safe-data",
            permission_profile="read_only_review",
        )
        assert isinstance(staged["argv"], list)
        assert staged["shell_concatenation"] is False
        assert staged["unsafe_bypass_flags_present"] is False
        assert staged["executed"] is False
        assert not (set(staged["argv"]) & FORBIDDEN_BYPASS_FLAGS)

    # Fake event stream enforces process_exit != scientific acceptance & no blind retry
    events = adapter.build_sanitized_event_stream(
        session_uid="ses_demo_cothu_001",
        coder="agy",
        worker_uid="wrk_poppy",
        auth_ready=True,
        outcome="completed",
    )
    assert [e["state"] for e in events] == ["held", "ready", "demo_running", "completed"]
    assert events[-1]["process_exit_implies_scientific_acceptance"] is False
    assert events[-1]["blind_retry_allowed"] is False


def test_ast_import_isolation_and_zero_v1_mounts():
    forbidden_modules = {
        "subprocess",
        "pty",
        "requests",
        "httpx",
        "urllib.request",
        "http.client",
        "socket",
        "tools.v2_policy",
        "main",
        "db",
        "poller",
        "mcp_server",
        "ws_hub",
        "routers",
    }
    pkg_dir = REPO_ROOT / "v2_ops_preview"
    for py_file in sorted(pkg_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for forb in forbidden_modules:
                        assert alias.name != forb and not alias.name.startswith(forb + "."), (
                            f"Forbidden import {alias.name!r} in {py_file.name}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.module:
                for forb in forbidden_modules:
                    assert node.module != forb and not node.module.startswith(forb + "."), (
                        f"Forbidden from-import {node.module!r} in {py_file.name}"
                    )

    # Zero mounts or references to v2_ops_preview in v1 production files
    v1_files = [
        REPO_ROOT / "main.py",
        REPO_ROOT / "mcp_server.py",
        REPO_ROOT / "ws_hub.py",
        REPO_ROOT / "db.py",
        *sorted((REPO_ROOT / "routers").glob("*.py")),
    ]
    for vf in v1_files:
        text = vf.read_text(encoding="utf-8")
        assert "v2_ops_preview" not in text, f"Unexpected v2_ops_preview reference in {vf}"


def test_v1_23_tables_v2_51_tables_and_six_checksums_unchanged(tmp_path: Path):
    import db as db_mod
    from v2_records.migrations import apply_v2_migrations, get_applied_migrations
    from v2_records.schema import V1_ACTIVE_TABLES, V2_MIGRATIONS, v1_baseline_checksum

    # Verify v1 init produces exact 23 active tables
    test_db = tmp_path / "schema_check.db"
    prev = os.environ.get("RIALU_DB")
    os.environ["RIALU_DB"] = str(test_db)
    try:
        db_mod.init_v1_db()
        conn = sqlite3.connect(str(test_db))
        v1_tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        conn.close()
        assert len(v1_tables) == 23
        assert v1_tables == set(V1_ACTIVE_TABLES)

        # Apply opt-in v2 migrations -> exact 51 tables and exact 6 pinned checksums
        apply_v2_migrations(str(test_db), legacy_migrations=db_mod.MIGRATIONS)
        conn = sqlite3.connect(str(test_db))
        conn.row_factory = sqlite3.Row
        v2_tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert len(v2_tables) == 51
        applied = get_applied_migrations(conn)
        conn.close()
        assert len(applied) == 6
        expected_checksums = {
            "v1_baseline_029": v1_baseline_checksum(db_mod.MIGRATIONS),
            **{m.version: m.checksum for m in V2_MIGRATIONS},
        }
        assert {m["version"]: m["checksum"] for m in applied} == expected_checksums
    finally:
        if prev is None:
            os.environ.pop("RIALU_DB", None)
        else:
            os.environ["RIALU_DB"] = prev


def test_zero_runpy_runtime_warning_on_module_invocation():
    env = {
        k: v for k, v in os.environ.items()
        if k not in {"RIALU_DB", "RIALU_DEMO_DB", "RIALU_002_DB", "RIALU_WORKSPACE_DB", "RIALU_OPS_PREVIEW_DB"}
    }
    env["TZ"] = "UTC"
    env["RIALU_TEST"] = "1"
    proc = subprocess.run(
        [sys.executable, "-W", "error::RuntimeWarning", "-m", "v2_ops_preview.app", "--help"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}"
    assert "RuntimeWarning" not in proc.stderr
