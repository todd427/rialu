"""
tests/coder_preview/test_manifest_and_planner.py — G1 manifest provenance,
explicit Auto vs user selection, all 7 exclusion categories, argv/prompt
separation, forbidden bypass/approval-lowering flags, and MCode parity tests.
"""

from __future__ import annotations

import pytest

from v2_coder_preview.manifest import (
    CoderManifestRegistry,
    DEFAULT_POLICY_EXCLUDED_WORKERS,
    DOCS_RETRIEVED_UTC,
    FIRSTLIGHT_FLOWERS,
    FIRSTLIGHT_PINNED_COMMIT,
    OWNERSHIP_BOUNDARIES,
    REAL_QUALIFICATION_STATUS,
    SUPPORTED_CODERS,
    WorkerCoderState,
    WorkerSnapshot,
)
from v2_coder_preview.planner import (
    CoderAdapterPlanner,
    PlanRequest,
    UnsafePlanError,
)
from v2_coder_preview.vectors import build_synthetic_workers


def test_immutable_manifest_provenance_and_real_not_run():
    registry = CoderManifestRegistry()
    assert registry.coders == ("agy", "claude", "codex", "mcode")

    data = registry.to_dict()
    assert data["contract_version"] == "ops-preview/0.1"
    assert data["docs_retrieved_utc"] == DOCS_RETRIEVED_UTC
    assert data["real_qualification"] == REAL_QUALIFICATION_STATUS == "NOT_RUN"
    assert data["real_execution_exposed"] is False
    assert data["firstlight_pinned_commit"] == FIRSTLIGHT_PINNED_COMMIT
    assert len(data["firstlight_flowers"]) == len(FIRSTLIGHT_FLOWERS) == 7
    assert "rose" in DEFAULT_POLICY_EXCLUDED_WORKERS
    assert OWNERSHIP_BOUNDARIES["rialu"]["faire_dependency"] is False

    # Deterministic digest across repeated serializations
    assert data["manifest_sha256"] == registry.to_dict()["manifest_sha256"]

    for coder in SUPPORTED_CODERS:
        m = registry.require(coder)
        assert m.installed_version == "unknown"
        assert m.installed_version_qualified is False
        assert m.real_execution_exposed is False
        assert m.prompt_delivery_mode == "stdin"
        assert len(m.docs) >= 1
        assert m.docs[0].retrieved_utc == DOCS_RETRIEVED_UTC
        assert m.get_capability("start") is not None
        assert m.get_capability("start").real_qualification == "NOT_RUN"

    # Frozen immutability check
    with pytest.raises(AttributeError):
        registry.require("agy").installed_version = "1.0.0"  # type: ignore[misc]

    # MCode explicit non-parity: headless resume is unqualified offline
    mcode = registry.require("mcode")
    assert mcode.headless_resume_template is None
    assert mcode.headless_resume_qualified_offline is False
    assert mcode.get_capability("resume").fake_verified is False


def test_candidate_headless_invocations_and_argv_prompt_separation():
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    poppy = workers[0]
    iris = workers[1]

    hostile_prompt = 'Fix tests; rm -rf / && $(whoami) --dangerously-skip-permissions `id`'

    # AGY start & exact resume
    dec_agy = planner.plan(
        PlanRequest(
            request_uid="req-agy-start",
            instruction=hostile_prompt,
            coder="agy",
            worker=poppy.worker_uid,
            permission_profile="read_only_review",
            worktree_ref="wt-001",
        ),
        workers,
    )
    assert dec_agy.eligible is True
    assert dec_agy.status == "held"  # Authority grant still required!
    assert dec_agy.authority_conferred == 0
    assert dec_agy.dispatch_performed is False
    assert dec_agy.command_plan is not None
    assert dec_agy.command_plan.argv[:4] == ("agy", "-p", "--output-format", "stream-json")
    assert ("--approval-mode", "read-only") == dec_agy.command_plan.argv[4:6]
    assert dec_agy.command_plan.prompt_delivery == "stdin"
    assert hostile_prompt not in " ".join(dec_agy.command_plan.argv)
    assert "--dangerously-skip-permissions" not in dec_agy.command_plan.argv

    dec_agy_res = planner.plan(
        PlanRequest(
            request_uid="req-agy-resume",
            instruction="Continue from checkpoint",
            coder="agy",
            worker=poppy.worker_uid,
            operation="resume",
            native_session_ref="demo-agy-conv-001",
            permission_profile="standard_coding",
        ),
        workers,
    )
    assert dec_agy_res.eligible is True
    assert dec_agy_res.command_plan is not None
    assert dec_agy_res.command_plan.argv[:6] == (
        "agy", "--conversation", "demo-agy-conv-001", "-p", "--output-format", "stream-json"
    )

    # Codex start (workspace-write & read-only) and exact exec resume
    dec_codex = planner.plan(
        PlanRequest(
            request_uid="req-codex-start",
            instruction=hostile_prompt,
            coder="codex",
            worker=poppy.worker_uid,
            permission_profile="standard_coding",
        ),
        workers,
    )
    assert dec_codex.eligible is True
    assert dec_codex.command_plan is not None
    assert dec_codex.command_plan.argv[:5] == (
        "codex", "exec", "--json", "--sandbox", "workspace-write"
    )

    dec_codex_res = planner.plan(
        PlanRequest(
            request_uid="req-codex-resume",
            instruction="Continue",
            coder="codex",
            worker=poppy.worker_uid,
            operation="resume",
            native_session_ref="demo-codex-thread-001",
            permission_profile="read_only_review",
        ),
        workers,
    )
    assert dec_codex_res.eligible is True
    assert dec_codex_res.command_plan is not None
    assert dec_codex_res.command_plan.argv[:7] == (
        "codex", "exec", "resume", "demo-codex-thread-001", "--json", "--sandbox", "read-only"
    )
    assert "--last" not in dec_codex_res.command_plan.argv

    # Claude start & exact resume (requires --verbose with stream-json; billing_mode vault_reference on Iris)
    dec_claude = planner.plan(
        PlanRequest(
            request_uid="req-claude-start",
            instruction=hostile_prompt,
            coder="claude",
            worker=iris.worker_uid,
            permission_profile="read_only_review",
            requested_billing_mode="vault_reference",
        ),
        workers,
    )
    assert dec_claude.eligible is True
    assert dec_claude.command_plan is not None
    assert dec_claude.command_plan.argv[:7] == (
        "claude", "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "plan"
    )

    dec_claude_res = planner.plan(
        PlanRequest(
            request_uid="req-claude-resume",
            instruction="Continue",
            coder="claude",
            worker=iris.worker_uid,
            operation="resume",
            native_session_ref="demo-claude-sess-001",
            permission_profile="standard_coding",
            requested_billing_mode="vault_reference",
        ),
        workers,
    )
    assert dec_claude_res.eligible is True
    assert dec_claude_res.command_plan is not None
    assert "--resume" in dec_claude_res.command_plan.argv
    assert "demo-claude-sess-001" in dec_claude_res.command_plan.argv
    assert "--verbose" in dec_claude_res.command_plan.argv
    assert "acceptEdits" in dec_claude_res.command_plan.argv

    # MCode start works, but headless resume is HELD unqualified by default!
    dec_mcode_start = planner.plan(
        PlanRequest(
            request_uid="req-mcode-start",
            instruction="One-shot analysis",
            coder="mcode",
            worker=poppy.worker_uid,
            permission_profile="standard_coding",
            worktree_ref="wt-mcode-01",
        ),
        workers,
    )
    assert dec_mcode_start.eligible is True
    assert dec_mcode_start.command_plan is not None
    assert dec_mcode_start.command_plan.argv[:4] == ("mcode", "exec", "--output-format", "stream-json")
    assert "--cwd" in dec_mcode_start.command_plan.argv

    dec_mcode_resume = planner.plan(
        PlanRequest(
            request_uid="req-mcode-resume-held",
            instruction="Resume MCode",
            coder="mcode",
            worker=poppy.worker_uid,
            operation="resume",
            native_session_ref="demo-mcode-sess-001",
        ),
        workers,
    )
    assert dec_mcode_resume.eligible is False
    assert dec_mcode_resume.status == "held"
    assert any(r.code == "MCODE_HEADLESS_RESUME_UNQUALIFIED" for r in dec_mcode_resume.hold_reasons)
    assert any("handoff" in alt.lower() for alt in dec_mcode_resume.recommended_alternatives)


def test_mcode_resume_allowed_only_with_explicit_qualified_version():
    planner = CoderAdapterPlanner()
    qualified_worker = WorkerSnapshot(
        worker_uid="worker-poppy-qual",
        name="Poppy",
        floral_icon="🌺",
        online=True,
        freshness="fresh",
        heartbeat_age_seconds=5,
        cpu_available_cores=16,
        ram_available_gb=64.0,
        coders=(
            WorkerCoderState(
                coder="mcode",
                installed_version="0.4.9-qualified-demo",
                version_qualified_for_headless=True,
                version_qualified_for_resume=True,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-mcode",
                quota_state="ok",
            ),
        ),
    )
    dec = planner.plan(
        PlanRequest(
            request_uid="req-mcode-resume-explicit",
            instruction="Resume explicitly qualified version",
            coder="mcode",
            worker="worker-poppy-qual",
            operation="resume",
            native_session_ref="demo-mcode-sess-009",
            mcode_explicit_resume_qualified_version="0.4.9-qualified-demo",
        ),
        (qualified_worker,),
    )
    assert dec.eligible is True
    assert dec.status == "held"  # Still held pending authority grant
    assert dec.command_plan is not None
    assert "--session" in dec.command_plan.argv
    assert "demo-mcode-sess-009" in dec.command_plan.argv


def test_all_seven_exclusion_categories_and_no_auto_fallback():
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    # 1. policy (Rose excluded by default; explicit choice NEVER falls back to Poppy!)
    d_policy = planner.plan(
        PlanRequest(request_uid="ex-policy", instruction="Check", coder="agy", worker="worker-rose-01"),
        workers,
    )
    assert d_policy.eligible is False
    assert d_policy.selected_worker_uid is None
    assert any(r.category == "policy" and r.code == "WORKER_POLICY_EXCLUDED" for r in d_policy.exclusions)

    # 2. freshness + resource (Lava offline/stale & unknown CPU/RAM != 0)
    d_fresh = planner.plan(
        PlanRequest(request_uid="ex-fresh", instruction="Check", coder="agy", worker="worker-lava-01"),
        workers,
    )
    assert d_fresh.eligible is False
    cats = {r.category for r in d_fresh.exclusions}
    assert "freshness" in cats
    assert "resource" in cats
    assert any(r.code == "WORKER_RESOURCES_UNKNOWN" for r in d_fresh.exclusions)

    # 3. auth (Claude on Poppy is 'required', never silently switches to AGY or Iris!)
    d_auth = planner.plan(
        PlanRequest(request_uid="ex-auth", instruction="Check", coder="claude", worker="worker-poppy-01"),
        workers,
    )
    assert d_auth.eligible is False
    assert any(r.category == "auth" and r.code == "AUTH_REQUIRED" for r in d_auth.exclusions)

    # 4. quota (Codex on Iris is 'exhausted' — NO paid API fallback or host switch!)
    d_quota = planner.plan(
        PlanRequest(request_uid="ex-quota", instruction="Check", coder="codex", worker="worker-iris-01"),
        workers,
    )
    assert d_quota.eligible is False
    assert any(r.category == "quota" and r.code == "PROVIDER_QUOTA_EXHAUSTED" for r in d_quota.exclusions)

    # 5. version (when installed version qualification is required, unknown version is excluded)
    d_ver = planner.plan(
        PlanRequest(
            request_uid="ex-ver",
            instruction="Check",
            coder="agy",
            worker="worker-poppy-01",
            require_installed_version_qualification=True,
        ),
        workers,
    )
    assert d_ver.eligible is False
    assert any(r.category == "version" and r.code == "INSTALLED_VERSION_UNQUALIFIED" for r in d_ver.exclusions)

    # 6. capability (unsupported coder & missing native session ID on resume)
    d_cap1 = planner.plan(
        PlanRequest(request_uid="ex-cap1", instruction="Check", coder="unknown_agent", worker="auto"),
        workers,
    )
    assert d_cap1.eligible is False
    assert any(r.category == "capability" and r.code == "UNSUPPORTED_CODER" for r in d_cap1.exclusions)

    d_cap2 = planner.plan(
        PlanRequest(
            request_uid="ex-cap2",
            instruction="Check",
            coder="agy",
            worker="worker-poppy-01",
            operation="resume",
            native_session_ref=None,
        ),
        workers,
    )
    assert d_cap2.eligible is False
    assert any(r.category == "capability" and r.code == "MISSING_NATIVE_SESSION_ID" for r in d_cap2.exclusions)

    # 7. resource insufficient CPU/RAM
    d_res = planner.plan(
        PlanRequest(
            request_uid="ex-res",
            instruction="Check",
            coder="agy",
            worker="worker-poppy-01",
            min_cpu_cores=128,
            min_ram_gb=512.0,
        ),
        workers,
    )
    assert d_res.eligible is False
    assert any(r.category == "resource" and r.code == "INSUFFICIENT_CPU" for r in d_res.exclusions)
    assert any(r.category == "resource" and r.code == "INSUFFICIENT_RAM" for r in d_res.exclusions)

    # Billing mode mismatch: Iris Claude is vault_reference, requesting provider_account must NOT auto-switch!
    d_bill = planner.plan(
        PlanRequest(
            request_uid="ex-bill",
            instruction="Check",
            coder="claude",
            worker="worker-iris-01",
            requested_billing_mode="provider_account",
        ),
        workers,
    )
    assert d_bill.eligible is False
    assert any(r.code == "BILLING_MODE_MISMATCH_NO_AUTO_FALLBACK" for r in d_bill.exclusions)

    # Auto mode picks strictly eligible worker/coder (never Rose or Lava) and records all exclusions
    d_auto = planner.plan(
        PlanRequest(request_uid="ex-auto", instruction="Auto review", coder="auto", worker="auto"),
        workers,
    )
    assert d_auto.eligible is True
    assert d_auto.selection_mode == "auto_recommended"
    assert d_auto.selected_worker_uid == "worker-poppy-01"
    assert d_auto.selected_coder == "agy"
    assert d_auto.status == "held"
    assert any(e.worker_uid == "worker-rose-01" and e.category == "policy" for e in d_auto.exclusions)
    assert any(e.worker_uid == "worker-lava-01" and e.category == "freshness" for e in d_auto.exclusions)


@pytest.mark.parametrize(
    "bad_flag",
    [
        "--dangerously-skip-permissions",
        "bypassPermissions",
        "dontAsk",
        "danger-full-access",
        "--yolo",
        "--last",
        "--continue",
        "--permission-mode",
        "--sandbox",
        "--approval-mode",
        ";cat /etc/passwd",
        "--flag=$(id)",
    ],
)
def test_forbidden_bypass_approval_lowering_and_shell_flags_rejected(bad_flag: str):
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()
    dec = planner.plan(
        PlanRequest(
            request_uid=f"bad-flag-{abs(hash(bad_flag)) % 10000}",
            instruction="Do work",
            coder="agy",
            worker="worker-poppy-01",
            extra_flags=(bad_flag,),
        ),
        workers,
    )
    assert dec.eligible is False
    assert dec.command_plan is None
    assert any(r.category == "policy" for r in dec.hold_reasons)


def test_real_executable_and_flag_injection_via_session_id_rejected():
    planner = CoderAdapterPlanner()
    workers = build_synthetic_workers()

    d_real = planner.plan(
        PlanRequest(
            request_uid="real-exec-attempt",
            instruction="Attempt real exec",
            coder="agy",
            worker="worker-poppy-01",
            allow_real_executable=True,
        ),
        workers,
    )
    assert d_real.status == "denied"
    assert d_real.eligible is False
    assert d_real.command_plan is None

    # Flag injection via native_session_ref starting with '-'
    d_inj = planner.plan(
        PlanRequest(
            request_uid="inj-attempt",
            instruction="Attempt flag injection",
            coder="agy",
            worker="worker-poppy-01",
            operation="resume",
            native_session_ref="--dangerously-skip-permissions",
        ),
        workers,
    )
    assert d_inj.status == "denied"
    assert d_inj.eligible is False
    assert d_inj.command_plan is None

    # Direct build_command_plan raises UnsafePlanError on allow_real_executable
    with pytest.raises(UnsafePlanError):
        planner.build_command_plan(
            PlanRequest(request_uid="direct-real", instruction="x", allow_real_executable=True),
            "worker-poppy-01",
            "agy",
            workers[0].coders[0],
        )
