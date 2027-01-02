"""
tests/ops_preview/test_ops_002_remediation_and_interop.py — Comprehensive G1/G2/G3
positive, negative, concurrency/race, restart, fault, and interoperability controls
for RIALU-OPS-002 (OPS-REV-01..04 and OPS side of CODER-REV-06).

Zero edits to v2_coder_preview, ux/, or frozen tests/w12_coder_review/.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import threading
from typing import Any

import pytest

from v2_coder_preview.manifest import CoderManifestRegistry
from v2_coder_preview.sessions import SESSION_STATES
from v2_ops_integration.app import create_ops_integration_server
from v2_ops_integration.composition import OpsIntegrationComposition
from v2_ops_integration.ux002_adapter import UX002CompatAdapter
from v2_ops_preview.adapter_seam import (
    CODER_MANIFESTS,
    FAKE_EXECUTOR_STATES,
    FORBIDDEN_BYPASS_FLAGS,
    FakeExecutorAdapter,
    stage_safe_argv,
)
from v2_ops_preview.app import create_ops_preview_server
from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    CANONICAL_WORKER_UIDS,
    FIRSTLIGHT_BY_UID,
    REVIEW_DISPOSITIONS,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewSecretHygieneError,
    OpsPreviewValidationError,
    validate_canonical_worker_uid,
)
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle
from v2_ops_preview.ledger import init_disposable_ops_preview_db

W13_ENV_UNSET = (
    "RIALU_DB",
    "RIALU_DEMO_DB",
    "RIALU_WORKSPACE_DB",
    "RIALU_OPS_PREVIEW_DB",
    "RIALU_002_DB",
)


def _make_mixed_programme_bundle() -> dict[str, Any]:
    """Build synthetic bundle with a public_safe project/brief/session under prg_robotics
    (outside viewer's allowed_programme_uids = {prg_aire, prg_infra})."""
    bundle = build_synthetic_ops_fixture_bundle()
    bundle["projects"].append({
        "project_uid": "prj_robo_pub_ops002",
        "name": "Robotics Public Mixed Fixture",
        "programme_uid": "prg_robotics",
        "primary_worker_uid": "wrk_lily",
        "deployment": None,
        "phase": "prototype",
        "aliases": [],
        "access_classification": "public_safe",
        "repo_hint": "synth-org/robo-pub-ops002",
    })
    bundle["brief_registrations"].append({
        "brief_uid": "brf_robo_pub_ops002",
        "project_uid": "prj_robo_pub_ops002",
        "title": "Public Robotics Brief Outside Viewer Programme",
        "registration_state": "done",
        "registration_commit": "4444444444444444444444444444444444444444",
        "registration_ref": "main",
        "registered_at": "2027-01-01T00:00:00.000Z",
        "access_classification": "public_safe",
        "is_archived": False,
    })
    bundle["evidence_records"].append({
        "evidence_ref": "ev_robo_pub_ops002",
        "brief_uid": "brf_robo_pub_ops002",
        "source": "git_report_fixture",
        "ref": "main",
        "commit": "4444444444444444444444444444444444444444",
        "report_path": "reports/robo-ops002.md",
        "observed_at": "2027-01-01T11:00:00.000Z",
        "last_checked": "2027-01-01T11:55:00.000Z",
        "classification": "report",
        "verdict": "PASS_ENGINEERING",
        "failed_gates": [],
        "summary": "Public-safe robotics report",
    })
    bundle["sessions"].append({
        "session_uid": "ses_robo_pub_ops002",
        "is_simulated": True,
        "brief_uid": "brf_robo_pub_ops002",
        "project_uid": "prj_robo_pub_ops002",
        "programme_uid": "prg_robotics",
        "worker_uid": "wrk_lily",
        "coder": "agy",
        "model": "demo-agy-model-1",
        "native_session_ref": "demo-agy-robo-002",
        "worktree_ref": "wt_demo_robo_002",
        "worktree_generation": 1,
        "state": "waiting_instruction",
        "revision": 1,
        "observed_at": "2027-01-01T11:50:00.000Z",
        "source": "ops_preview_demo_fixture",
        "capabilities": ["resume", "pause_at_checkpoint", "cancel", "handoff"],
        "auth_state": "verified_demo",
        "access_classification": "public_safe",
    })
    return bundle


def _make_backend(tmp_path: Path, bundle: dict[str, Any] | None = None, name: str = "ops002.db") -> OpsPreviewBackend:
    b = bundle if bundle is not None else build_synthetic_ops_fixture_bundle()
    db_file = tmp_path / name
    init_disposable_ops_preview_db(db_file, b, _already_created=True)
    return OpsPreviewBackend(db_file, fixture_bundle=b)


def _http_json(
    port: int,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        hdrs = {"Accept": "application/json", **(headers or {})}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
            hdrs["Content-Length"] = str(len(raw))
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read().decode("utf-8"))
    finally:
        conn.close()


# ── OPS-REV-01: Proposal-Only Assistant Across All Dispositions & Endpoints ──

@pytest.mark.parametrize("role", ["assistant", "viewer"])
@pytest.mark.parametrize("disposition", sorted(REVIEW_DISPOSITIONS))
def test_ops_rev_01_all_review_dispositions_owner_only_zero_mutation(
    tmp_path: Path,
    role: str,
    disposition: str,
) -> None:
    """Every review-intent disposition is owner-only; assistant & viewer get 403
    with zero ledger mutation, zero revision bump, and zero attention_count change."""
    be = _make_backend(tmp_path)
    att_before = be.handle_get_portfolio("owner")["attention_count"]
    brf_before = be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]
    audit_before = len(be.ledger.list_audit_log())

    body: dict[str, Any] = {
        "request_uid": f"rev01-{role}-{disposition}",
        "brief_uid": "brf_rialu_w9_001",
        "expected_revision": brf_before["revision"],
        "evidence_ref": "evd_rialu_w9_report",
        "disposition": disposition,
        "note": "non-owner attempt",
    }
    if disposition == "defer":
        body["revisit_at"] = "2027-01-08T12:00:00Z"
    if disposition == "follow_on":
        body["follow_on_intent"] = {"instruction": "fix", "coder": "agy", "worker": "wrk_poppy"}

    with pytest.raises(OpsPreviewAccessDeniedError):
        be.handle_post_review_intent(role, body)

    assert be.handle_get_portfolio("owner")["attention_count"] == att_before
    assert be.handle_get_brief_detail("owner", "brf_rialu_w9_001")["brief"]["revision"] == brf_before["revision"]
    assert be.handle_get_decisions("owner")["decisions"] == []
    assert be.handle_get_decisions("owner")["work_intents"] == []
    assert len(be.ledger.list_audit_log()) == audit_before


def test_ops_rev_01_integration_endpoints_deny_assistant_and_restricted_contributor(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """OPS-REV-01 across v2_ops_integration: review-intents, compat resolve_brief_follow_on,
    and P04a alert reviews deny assistant/restricted_contributor with 403 and zero mutation."""
    for k in W13_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    comp = OpsIntegrationComposition(tmp_path / "integ_rev01.db")
    ux = UX002CompatAdapter(comp)
    try:
        att_before = comp.get_portfolio("owner")["attention_count"]

        for non_owner in ("assistant", "restricted_contributor"):
            # 1. Canonical POST /api/ops/review-intents denied for decline, retain_block, reopen, follow_on
            for disp in ("accept_bounded", "decline", "retain_block", "reopen", "follow_on", "request_revision", "defer"):
                req: dict[str, Any] = {
                    "request_uid": f"integ-{non_owner}-{disp}",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_rialu_w9_report",
                    "disposition": disp,
                    **({"revisit_at": "2027-01-08T00:00:00Z"} if disp == "defer" else {}),
                }
                with pytest.raises(OpsPreviewAccessDeniedError):
                    comp.post_review_intent(non_owner, req)

            # 2. UX-002 compat follow-on shortcut (resolve_brief_follow_on=True) ALSO denied (403)!
            with pytest.raises(OpsPreviewAccessDeniedError):
                ux.post_work_intent(
                    non_owner,
                    {
                        "request_uid": f"ux-fo-{non_owner}",
                        "brief_uid": "brf_rialu_w9_001",
                        "project_uid": "prj_rialu_001",
                        "instruction": "Try follow-on via compat route",
                        "coder": "agy",
                        "worker": "wrk_poppy",
                        "resolve_brief_follow_on": True,
                    },
                )

            # 3. P04a alert review mutation is owner-only (403)!
            with pytest.raises(OpsPreviewAccessDeniedError):
                comp.post_p04a_review(non_owner, "p04a_synth_001", {"disposition": "acknowledge"})

            # 4. Positive check: assistant/restricted_contributor CAN still propose held work intents
            c_ok, r_ok = comp.post_work_intent(
                non_owner,
                {
                    "request_uid": f"integ-prop-{non_owner}",
                    "project_uid": "prj_aire_001",
                    "brief_uid": "brf_aire_edu_001",
                    "instruction": "Held work proposal from assistant",
                    "coder": "codex",
                    "worker": "wrk_poppy",
                    "permission_profile": "read_only_review",
                },
            )
            assert c_ok == 201
            assert r_ok["status"] == "held"
            assert r_ok["authority_conferred"] == 0

        # Zero owner attention change, zero decision events, zero P04a alert mutation!
        assert comp.get_portfolio("owner")["attention_count"] == att_before
        assert comp.get_decisions("owner")["decisions"] == []
        p04a = comp.get_p04a_alerts("owner")
        assert all(a["review_state"] == "unresolved" for a in p04a["alerts"])
    finally:
        comp.close()


# ── OPS-REV-02: Programme Scope Across Decisions, Work, Sessions, Exports & Receipts ─

def test_ops_rev_02_programme_scope_enforced_across_all_reads_exports_and_receipts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Mixed-programme public_safe records under prg_robotics must be hidden from viewer
    across /decisions, /decisions/export, /sessions (sessions + session_intents + work_intents),
    detail reads, and /receipts/<receipt_uid> (403 IDOR) in both preview and integration."""
    for k in W13_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    bundle = _make_mixed_programme_bundle()
    comp = OpsIntegrationComposition(tmp_path / "ops_rev02.db", fixture_bundle=bundle)
    be = comp.backend
    try:
        # Owner creates decision event, work intent, session intent, and auth intent on prg_robotics
        _, r_dec = be.handle_post_review_intent(
            "owner",
            {
                "request_uid": "rev02-own-dec",
                "brief_uid": "brf_robo_pub_ops002",
                "expected_revision": 1,
                "evidence_ref": "ev_robo_pub_ops002",
                "disposition": "accept_bounded",
            },
        )
        _, r_wi = be.handle_post_work_intent(
            "owner",
            {
                "request_uid": "rev02-own-wi",
                "brief_uid": "brf_robo_pub_ops002",
                "instruction": "Robotics work intent",
                "coder": "agy",
                "worker": "wrk_lily",
            },
        )
        _, r_si = be.handle_post_session_intent(
            "owner",
            {
                "request_uid": "rev02-own-si",
                "session_uid": "ses_robo_pub_ops002",
                "expected_revision": 1,
                "operation": "pause_at_checkpoint",
            },
        )
        _, r_ai = be.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "rev02-own-ai",
                "worker_uid": "wrk_lily",
                "coder": "agy",
                "method": "provider_account",
            },
        )
        # Also create an in-scope prg_aire decision so viewer gets non-empty legitimate data
        _, r_aire = be.handle_post_review_intent(
            "owner",
            {
                "request_uid": "rev02-own-aire",
                "brief_uid": "brf_aire_edu_001",
                "expected_revision": 1,
                "evidence_ref": "evd_aire_edu_report",
                "disposition": "accept_bounded",
            },
        )

        # Viewer MUST see prg_aire decision & receipt
        v_decs = be.handle_get_decisions("viewer")
        assert any(d["brief_uid"] == "brf_aire_edu_001" for d in v_decs["decisions"])
        assert be.handle_get_receipt("viewer", r_aire["receipt_uid"])["receipt_kind"] == "decision_event"

        # Viewer MUST NOT see prg_robotics across ANY surface
        for payload in (
            be.handle_get_portfolio("viewer"),
            be.handle_get_decisions("viewer"),
            be.handle_get_decisions_export("viewer"),
            be.handle_get_sessions("viewer"),
            comp.get_sessions("viewer"),
            comp.get_decisions("viewer"),
            comp.get_decisions_export("viewer"),
        ):
            dumped = json.dumps(payload)
            assert "brf_robo_pub_ops002" not in dumped
            assert "prj_robo_pub_ops002" not in dumped
            assert "ses_robo_pub_ops002" not in dumped
            assert r_dec["receipt_uid"] not in dumped
            assert r_wi["receipt_uid"] not in dumped
            assert r_si["receipt_uid"] not in dumped

        # Direct detail & receipt IDOR reads return 403 OpsPreviewAccessDeniedError!
        with pytest.raises(OpsPreviewAccessDeniedError):
            be.handle_get_project_detail("viewer", "prj_robo_pub_ops002")
        with pytest.raises(OpsPreviewAccessDeniedError):
            be.handle_get_brief_detail("viewer", "brf_robo_pub_ops002")
        for rcpt in (r_dec["receipt_uid"], r_wi["receipt_uid"], r_si["receipt_uid"], r_ai["receipt_uid"]):
            with pytest.raises(OpsPreviewAccessDeniedError):
                be.handle_get_receipt("viewer", rcpt)
            with pytest.raises(OpsPreviewAccessDeniedError):
                comp.get_receipt("viewer", rcpt)
    finally:
        comp.close()


# ── OPS-REV-03: Typed Allowlisted Argv Plan, Stdin Prompt, No Bypass/Latest ──

@pytest.mark.parametrize(
    ("coder", "profile", "expected_flags"),
    [
        ("agy", "read_only_review", ("--approval-mode", "read-only")),
        ("agy", "standard_coding", ("--approval-mode", "workspace-write")),
        ("codex", "read_only_review", ("--sandbox", "read-only")),
        ("codex", "standard_coding", ("--sandbox", "workspace-write")),
        ("claude", "read_only_review", ("--permission-mode", "plan")),
        ("claude", "standard_coding", ("--permission-mode", "acceptEdits")),
        ("mcode", "read_only_review", ("--prompt-mode", "coding", "--sandbox", "read-only")),
        ("mcode", "standard_coding", ("--prompt-mode", "coding")),
    ],
)
def test_ops_rev_03_typed_allowlist_plan_stdin_prompt_and_resume_profile_retention(
    coder: str,
    profile: str,
    expected_flags: tuple[str, ...],
) -> None:
    """Verify stdin-only prompt delivery, explicit permission retention on start AND resume,
    and zero forbidden bypass flags."""
    secret_like_prompt = "Audit $(id) && --dangerously-skip-permissions --last"
    staged_start = stage_safe_argv(
        coder=coder,
        operation="start",
        instruction=secret_like_prompt,
        permission_profile=profile,
        worktree_ref="wt_clean_001",
    )
    assert staged_start["prompt_delivery"] == "stdin"
    assert staged_start["allowlist_enforced"] is True
    assert staged_start["implicit_latest_allowed"] is False
    assert secret_like_prompt not in staged_start["argv"]
    assert secret_like_prompt not in json.dumps(staged_start)
    for flag in expected_flags:
        assert flag in staged_start["argv"]
    assert not (set(staged_start["argv"]) & FORBIDDEN_BYPASS_FLAGS)

    if coder == "mcode":
        with pytest.raises(OpsPreviewValidationError):
            stage_safe_argv(
                coder="mcode",
                operation="resume",
                instruction="Continue",
                permission_profile=profile,
                native_session_ref="sess-mc-001",
            )
    else:
        staged_resume = stage_safe_argv(
            coder=coder,
            operation="resume",
            instruction=secret_like_prompt,
            permission_profile=profile,
            native_session_ref="sess-exact-001",
            worktree_ref="wt_clean_001",
        )
        assert staged_resume["prompt_delivery"] == "stdin"
        assert secret_like_prompt not in staged_resume["argv"]
        assert "sess-exact-001" in staged_resume["argv"]
        for flag in expected_flags:
            assert flag in staged_resume["argv"]
        if coder == "codex":
            assert "--json" in staged_resume["argv"] and "--sandbox" in staged_resume["argv"]
        if coder == "claude":
            assert "--output-format" in staged_resume["argv"]
            assert "stream-json" in staged_resume["argv"]
            assert "--verbose" in staged_resume["argv"]
            assert "--permission-mode" in staged_resume["argv"]


@pytest.mark.parametrize(
    "bad_ref",
    ["--last", "-c", "--continue", "--latest", "last", "latest", "continue", "--resume", "wt/../../../etc", "bad ref"],
)
def test_ops_rev_03_rejects_implicit_latest_flag_injection_and_traversal_in_session_ref(bad_ref: str) -> None:
    with pytest.raises(OpsPreviewValidationError):
        stage_safe_argv(
            coder="codex",
            operation="resume",
            instruction="Continue",
            native_session_ref=bad_ref,
        )


@pytest.mark.parametrize(
    "bad_wt",
    ["--cwd=/etc", "-c", "--last", "wt/../../../etc", "../escape", "wt\\bad", "bad ref"],
)
def test_ops_rev_03_rejects_flag_injection_and_traversal_in_worktree_ref(bad_wt: str) -> None:
    with pytest.raises(OpsPreviewValidationError):
        stage_safe_argv(
            coder="mcode",
            operation="start",
            instruction="Run",
            worktree_ref=bad_wt,
        )


@pytest.mark.parametrize(
    "bad_flags",
    [
        ("--full-auto",),
        ("--sandbox=danger-full-access",),
        ("--ask-for-approval=never",),
        ("--ask-for-approval", "never"),
        ("--permission-mode=acceptEdits",),
        ("--approval-mode=workspace-write",),
        ("--resume", "victim-999"),
        ("--cwd", "/etc"),
        ("--last",),
        ("-c",),
        ("--unknown-flag",),
    ],
)
def test_ops_rev_03_rejects_unallowlisted_and_bypass_extra_flags(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    bad_flags: tuple[str, ...],
) -> None:
    with pytest.raises(OpsPreviewValidationError):
        stage_safe_argv(
            coder="codex",
            operation="start",
            instruction="Audit",
            permission_profile="read_only_review",
            extra_flags=bad_flags,
        )
    # Also verified on v2_ops_integration CoderAdapterBridge.plan_work defense-in-depth!
    for k in W13_ENV_UNSET:
        monkeypatch.delenv(k, raising=False)
    comp = OpsIntegrationComposition(tmp_path / "ops_rev03_bridge.db")
    try:
        workers = comp.get_workers("owner")["workers"]
        auth_map = comp._load_persisted_auth_map()
        with pytest.raises(OpsPreviewValidationError):
            comp.coder_bridge.plan_work(
                request_uid="req-bridge-bad-flag",
                instruction="Audit",
                coder="codex",
                worker="wrk_poppy",
                operation="start",
                permission_profile="read_only_review",
                worktree_ref="wt_ok_01",
                ops_workers=workers,
                persisted_auth=auth_map,
                extra_flags=bad_flags,
            )
    finally:
        comp.close()


# ── OPS-REV-04: Strict Bool/Type Validation & Honest Cross-Actor Draft Conflicts ─

@pytest.mark.parametrize("bad_gen", [True, False, "1", 1.5, 0, -1, ["1"], {"g": 1}])
def test_ops_rev_04_expected_generation_strict_type_rejection_zero_mutation(
    tmp_path: Path,
    bad_gen: Any,
) -> None:
    be = _make_backend(tmp_path)
    ses = be.handle_get_sessions("owner")["simulated_sessions"][0]
    rev_before = ses["revision"]
    with pytest.raises(OpsPreviewValidationError):
        be.handle_post_session_intent(
            "owner",
            {
                "request_uid": f"rev04-bad-gen-{type(bad_gen).__name__}-{bad_gen}",
                "session_uid": ses["session_uid"],
                "expected_revision": rev_before,
                "operation": "resume",
                "expected_generation": bad_gen,
            },
        )
    assert be.ledger.get_session(ses["session_uid"])["revision"] == rev_before
    assert be.ledger.list_session_intents(allowed_classifications=frozenset({"public_safe", "internal", "restricted"})) == []


def test_ops_rev_04_cross_actor_draft_conflict_returns_403_not_false_201(tmp_path: Path) -> None:
    """Different actor attempting to overwrite or cancel another actor's draft_uid
    MUST get 403 OpsPreviewAccessDeniedError (never false 201), preserving owner draft."""
    db_file = tmp_path / "draft_http.db"
    srv, be = create_ops_preview_server(db_path=db_file, host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        st_own, own_draft = _http_json(
            port,
            "POST",
            "/drafts?scope=owner",
            {
                "brief_uid": "brf_rialu_w9_001",
                "payload": {"note": "Owner private draft v1"},
            },
        )
        assert st_own == 201
        draft_uid = own_draft["draft_uid"]

        # Assistant attempting to overwrite owner's draft_uid -> 403 denied, NOT 201!
        st_asst, asst_resp = _http_json(
            port,
            "POST",
            "/drafts?scope=assistant",
            {
                "draft_uid": draft_uid,
                "brief_uid": "brf_rialu_w9_001",
                "payload": {"note": "HIJACKED BY ASSISTANT"},
            },
        )
        assert st_asst == 403
        assert asst_resp["status"] == "denied"

        # Assistant attempting to cancel owner's draft_uid -> 403 denied!
        st_del, _ = _http_json(port, "DELETE", f"/drafts/{draft_uid}?scope=assistant")
        assert st_del == 403

        # Verify owner draft payload is 100% preserved intact!
        with be.ledger.read_connection() as conn:
            row = conn.execute("SELECT payload_json, actor_id FROM ops_preview_drafts WHERE draft_uid = ?", (draft_uid,)).fetchone()
            assert row is not None
            assert row["actor_id"] == "owner-sim"
            assert json.loads(row["payload_json"]) == {"note": "Owner private draft v1"}

        # Owner updating own draft still succeeds (201)
        st_own2, _ = _http_json(
            port,
            "POST",
            "/drafts?scope=owner",
            {
                "draft_uid": draft_uid,
                "brief_uid": "brf_rialu_w9_001",
                "payload": {"note": "Owner updated draft v2"},
            },
        )
        assert st_own2 == 201
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=5)


# ── CODER-REV-06 (OPS Side): Interop Parity & Strict Contract Enforcement ───

def test_coder_rev_06_ops_side_parity_worker_uids_vault_ref_states_and_handoff(tmp_path: Path) -> None:
    """Verify OPS side of CODER-REV-06:
    1. Canonical wrk_<flower> enforced; legacy worker-poppy-01 rejected (400).
    2. vault_reference parity with CoderManifestRegistry across all 4 coders + taisce_ref hold.
    3. unknown_uncertain present in FAKE_EXECUTOR_STATES and SESSION_STATES subset verified.
    4. POST /session-intents handoff emits linked_intent_uid + handoff_session and idempotency covers target_worktree/account.
    """
    # 1. Canonical worker UID enforcement
    assert CANONICAL_WORKER_UIDS == set(FIRSTLIGHT_BY_UID.keys())
    for legacy in ("worker-poppy-01", "worker-iris-01", "worker-lava-01", "worker-rose-01"):
        with pytest.raises(OpsPreviewValidationError, match="Non-canonical worker UID"):
            validate_canonical_worker_uid(legacy)

    # 2. vault_reference parity across all 4 coders
    coder_reg = CoderManifestRegistry()
    for coder in ("agy", "codex", "claude", "mcode"):
        assert coder_reg.require(coder).auth.supports_taisce_api_key_ref is True
        assert "vault_reference" in CODER_MANIFESTS[coder]["auth_methods"]
        assert CODER_MANIFESTS[coder]["prompt_delivery_mode"] == "stdin"
        assert CODER_MANIFESTS[coder]["real_qualification"] == "NOT_RUN"
        assert CODER_MANIFESTS[coder]["real_execution_exposed"] is False
        assert CODER_MANIFESTS[coder]["credential_reference_policy"]["auto_billing_fallback_allowed"] is False
        assert "capabilities" in CODER_MANIFESTS[coder]

    # 3. Uncertain state parity
    assert "unknown_uncertain" in FAKE_EXECUTOR_STATES
    assert SESSION_STATES.issubset(set(FAKE_EXECUTOR_STATES))
    ev_stream = FakeExecutorAdapter.build_sanitized_event_stream(
        session_uid="ses_demo_cothu_001",
        coder="agy",
        worker_uid="wrk_poppy",
        auth_ready=True,
        outcome="unknown_uncertain",
    )
    assert ev_stream[-1]["state"] == "unknown_uncertain"
    assert ev_stream[-1]["process_exit_implies_scientific_acceptance"] is False

    # 4. Auth intent with explicit taisce_ref across all 4 coders + session handoff shape + idempotency
    be = _make_backend(tmp_path)
    for coder in ("agy", "codex", "claude", "mcode"):
        c, r = be.handle_post_auth_intent(
            "owner",
            {
                "request_uid": f"c06-vault-{coder}",
                "worker_uid": "wrk_poppy",
                "coder": coder,
                "account_ref": f"acct_synth_poppy_{coder}",
                "taisce_ref": f"taisce://ref/demo/poppy/{coder}/scoped-01",
                "method": "vault_reference",
            },
        )
        assert c == 201
        assert r["status"] == "held"
        assert r["authority_conferred"] == 0
        cm = r["challenge_metadata"]
        assert cm["real_login_url_or_code_omitted"] is True
        assert cm["credential_reference_hold"] is True
        assert cm["automatic_background_billing"] is False
        assert cm["binding"]["taisce_ref"] == f"taisce://ref/demo/poppy/{coder}/scoped-01"

    # taisce_ref with provider_account rejected (400)
    with pytest.raises(OpsPreviewValidationError):
        be.handle_post_auth_intent(
            "owner",
            {
                "request_uid": "c06-taisce-wrong-method",
                "worker_uid": "wrk_poppy",
                "coder": "agy",
                "method": "provider_account",
                "taisce_ref": "taisce://ref/demo/poppy/agy/scoped-01",
            },
        )

    # Handoff shape includes BOTH linked_intent_uid AND handoff_session; idempotency covers target_worktree/account
    c_ho, r_ho = be.handle_post_session_intent(
        "owner",
        {
            "request_uid": "c06-ho-1",
            "session_uid": "ses_demo_cothu_001",
            "expected_revision": 1,
            "operation": "handoff",
            "target_coder": "codex",
            "target_worker": "wrk_iris",
            "target_worktree_ref": "wt_handoff_a",
            "target_account_ref": "acct_iris_a",
        },
    )
    assert c_ho == 201
    assert r_ho["linked_intent_uid"].startswith("wrkint_")
    assert r_ho["handoff_session"]["parent_session_uid"] == "ses_demo_cothu_001"
    assert r_ho["handoff_session"]["native_session_ref"] is None
    assert r_ho["handoff_session"]["original_session_preserved"] is True

    with pytest.raises(OpsPreviewConflictError):
        be.handle_post_session_intent(
            "owner",
            {
                "request_uid": "c06-ho-1",
                "session_uid": "ses_demo_cothu_001",
                "expected_revision": 1,
                "operation": "handoff",
                "target_coder": "codex",
                "target_worker": "wrk_iris",
                "target_worktree_ref": "wt_handoff_DIFFERENT",
                "target_account_ref": "acct_iris_DIFFERENT",
            },
        )


# ── Race, Restart, Fault & Secret-Leakage Controls ──────────────────────────

def test_race_owner_vs_assistant_and_cross_actor_draft_concurrency(tmp_path: Path) -> None:
    """Concurrent race: 4 owner threads + 4 assistant threads on same brief ->
    strictly 1 owner win, 3 owner conflicts, 4 assistant 403 denials, 0 assistant events."""
    be = _make_backend(tmp_path)
    barrier = threading.Barrier(8)

    def _racer(idx: int) -> str:
        barrier.wait()
        if idx < 4:
            try:
                be.handle_post_review_intent(
                    "owner",
                    {
                        "request_uid": f"own-race-{idx}",
                        "brief_uid": "brf_rialu_w9_001",
                        "expected_revision": 1,
                        "evidence_ref": "evd_rialu_w9_report",
                        "disposition": "accept_bounded",
                    },
                )
                return "OWNER_WIN"
            except OpsPreviewConflictError:
                return "OWNER_CONFLICT"
        try:
            be.handle_post_review_intent(
                "assistant",
                {
                    "request_uid": f"asst-race-{idx}",
                    "brief_uid": "brf_rialu_w9_001",
                    "expected_revision": 1,
                    "evidence_ref": "evd_rialu_w9_report",
                    "disposition": "decline",
                },
            )
            return "ASSISTANT_BUG"
        except OpsPreviewAccessDeniedError:
            return "ASSISTANT_DENIED"

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(_racer, range(8)))

    assert outcomes.count("OWNER_WIN") == 1
    assert outcomes.count("OWNER_CONFLICT") == 3
    assert outcomes.count("ASSISTANT_DENIED") == 4
    assert outcomes.count("ASSISTANT_BUG") == 0
    decs = be.handle_get_decisions("owner", brief_uid="brf_rialu_w9_001")["decisions"]
    assert len(decs) == 1 and decs[0]["actor_role"] == "owner"


def test_secret_hygiene_rejects_basic_cookie_and_url_userinfo_zero_mutation(tmp_path: Path) -> None:
    """Reject Authorization Basic, Cookie headers, and URL userinfo with zero ledger mutation."""
    be = _make_backend(tmp_path)
    for idx, leaky_note in enumerate((
        "Authorization: Basic dXNlcjpzZWNyZXRwYXNz",
        "Cookie: session_id=sess_super_secret_cookie_123; Path=/",
        "https://todd:SuperSecretPass99@git.example.invalid/org/repo.git",
    )):
        with pytest.raises(OpsPreviewSecretHygieneError):
            be.handle_post_work_intent(
                "owner",
                {
                    "request_uid": f"sec-leak-{idx}",
                    "instruction": f"Do not log {leaky_note}",
                    "coder": "agy",
                    "worker": "wrk_poppy",
                },
            )
    assert be.handle_get_decisions("owner")["work_intents"] == []


def test_http_restart_preserves_programme_scope_receipt_idor_and_idempotency(tmp_path: Path) -> None:
    """Verify OPS-REV-02 programme scoping and idempotency survive a full HTTP server restart."""
    bundle = _make_mixed_programme_bundle()
    db_file = tmp_path / "ops002_restart.db"

    srv1, _ = create_ops_preview_server(db_path=db_file, host="127.0.0.1", port=0, fixture_bundle=bundle)
    port1 = srv1.server_address[1]
    t1 = threading.Thread(target=srv1.serve_forever, daemon=True)
    t1.start()
    try:
        st, rec = _http_json(
            port1,
            "POST",
            "/review-intents?scope=owner",
            {
                "request_uid": "rst-robo-dec-1",
                "brief_uid": "brf_robo_pub_ops002",
                "expected_revision": 1,
                "evidence_ref": "ev_robo_pub_ops002",
                "disposition": "accept_bounded",
            },
        )
        assert st == 201
        rcpt_uid = rec["receipt_uid"]
    finally:
        srv1.shutdown()
        srv1.server_close()
        t1.join(timeout=5)

    # Restart server on exact same disposable DB
    srv2, _ = create_ops_preview_server(
        db_path=db_file,
        host="127.0.0.1",
        port=0,
        fixture_bundle=bundle,
        reuse_existing_db=True,
    )
    port2 = srv2.server_address[1]
    t2 = threading.Thread(target=srv2.serve_forever, daemon=True)
    t2.start()
    try:
        # Owner sees receipt; viewer gets 403 on receipt & empty on /decisions for prg_robotics
        st_o, o_rcpt = _http_json(port2, "GET", f"/receipts/{rcpt_uid}?scope=owner")
        assert st_o == 200 and o_rcpt["receipt_uid"] == rcpt_uid
        st_v, _ = _http_json(port2, "GET", f"/receipts/{rcpt_uid}?scope=viewer")
        assert st_v == 403
        st_vd, v_decs = _http_json(port2, "GET", "/decisions?scope=viewer")
        assert st_vd == 200
        assert all(d["brief_uid"] != "brf_robo_pub_ops002" for d in v_decs["decisions"])

        # Idempotent replay after restart returns identical receipt
        st_rep, rep = _http_json(
            port2,
            "POST",
            "/review-intents?scope=owner",
            {
                "request_uid": "rst-robo-dec-1",
                "brief_uid": "brf_robo_pub_ops002",
                "expected_revision": 1,
                "evidence_ref": "ev_robo_pub_ops002",
                "disposition": "accept_bounded",
            },
        )
        assert st_rep == 201
        assert rep["receipt_uid"] == rcpt_uid
        assert rep["deduplicated"] is True
    finally:
        srv2.shutdown()
        srv2.server_close()
        t2.join(timeout=5)
