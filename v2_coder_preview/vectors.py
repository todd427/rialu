"""
v2_coder_preview/vectors.py — Deterministic Wave 11 contract conformance vectors
and fake NDJSON stream fixtures for backend (RIALU-OPS-001) and UI (RIALU-006-UX-002).

Zero real secrets, zero real topology paths, zero real login URLs/codes,
zero live host/provider calls.
"""

from __future__ import annotations

import json
from typing import Any

from v2_coder_preview.auth import (
    SyntheticTaisceResolver,
    TaisceCredentialRefRecord,
    WorkerAuthStateMachine,
)
from v2_coder_preview.manifest import (
    CoderManifestRegistry,
    FIRSTLIGHT_FLOWERS,
    OPS_PREVIEW_CONTRACT_VERSION,
    WorkerCoderState,
    WorkerSnapshot,
)
from v2_coder_preview.parser import StreamEventParser
from v2_coder_preview.planner import CoderAdapterPlanner, PlanRequest
from v2_coder_preview.redaction import Redactor
from v2_coder_preview.sessions import SessionLifecycleManager


def build_synthetic_workers() -> tuple[WorkerSnapshot, ...]:
    """Synthetic fleet aligned with Firstlight flowers, Rose excluded, Lava stale."""
    flower_map = {h: (name, icon) for h, name, icon in FIRSTLIGHT_FLOWERS}

    poppy = WorkerSnapshot(
        worker_uid="wrk_poppy",
        name=flower_map["poppy"][0],
        floral_icon=flower_map["poppy"][1],
        aliases=("worker-poppy-01",),
        online=True,
        freshness="fresh",
        heartbeat_age_seconds=8,
        cpu_available_cores=16,
        ram_available_gb=64.0,
        policy_excluded=False,
        coders=(
            WorkerCoderState(
                coder="agy",
                installed_version=None,
                version_qualified_for_headless=False,
                version_qualified_for_resume=False,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-agy",
                quota_state="ok",
                billing_mode="provider_account",
            ),
            WorkerCoderState(
                coder="codex",
                installed_version=None,
                version_qualified_for_headless=False,
                version_qualified_for_resume=False,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-codex",
                quota_state="ok",
                billing_mode="provider_account",
            ),
            WorkerCoderState(
                coder="claude",
                installed_version=None,
                version_qualified_for_headless=False,
                version_qualified_for_resume=False,
                auth_state="required",
                account_ref="acct-demo-owner-claude",
                quota_state="ok",
                billing_mode="provider_account",
            ),
            WorkerCoderState(
                coder="mcode",
                installed_version=None,
                version_qualified_for_headless=False,
                version_qualified_for_resume=False,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-mcode",
                quota_state="ok",
                billing_mode="provider_account",
            ),
        ),
    )

    iris = WorkerSnapshot(
        worker_uid="wrk_iris",
        name=flower_map["iris"][0],
        floral_icon=flower_map["iris"][1],
        aliases=("worker-iris-01",),
        online=True,
        freshness="fresh",
        heartbeat_age_seconds=12,
        cpu_available_cores=20,
        ram_available_gb=96.0,
        policy_excluded=False,
        coders=(
            WorkerCoderState(
                coder="agy",
                installed_version=None,
                auth_state="unverified",
                account_ref="acct-demo-owner-agy",
                quota_state="unknown",
                billing_mode="provider_account",
            ),
            WorkerCoderState(
                coder="codex",
                installed_version=None,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-codex",
                quota_state="exhausted",
                billing_mode="provider_account",
            ),
            WorkerCoderState(
                coder="claude",
                installed_version=None,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-claude",
                quota_state="ok",
                billing_mode="vault_reference",
            ),
            WorkerCoderState(
                coder="mcode",
                installed_version=None,
                auth_state="verified_demo",
                account_ref="acct-demo-owner-mcode",
                quota_state="ok",
                billing_mode="provider_account",
            ),
        ),
    )

    rose = WorkerSnapshot(
        worker_uid="wrk_rose",
        name=flower_map["rose"][0],
        floral_icon=flower_map["rose"][1],
        aliases=("worker-rose-01",),
        online=True,
        freshness="fresh",
        heartbeat_age_seconds=5,
        cpu_available_cores=16,
        ram_available_gb=64.0,
        policy_excluded=True,
        policy_exclusion_reason="Rose is excluded by current owner workload policy default.",
        coders=(
            WorkerCoderState(
                coder="agy",
                auth_state="verified_demo",
                account_ref="acct-demo-owner-agy",
                quota_state="ok",
            ),
        ),
    )

    lava = WorkerSnapshot(
        worker_uid="wrk_lava",
        name=flower_map["lava"][0],
        floral_icon=flower_map["lava"][1],
        aliases=("worker-lava-01",),
        online=False,
        freshness="stale",
        heartbeat_age_seconds=None,
        cpu_available_cores=None,
        ram_available_gb=None,
        policy_excluded=False,
        coders=(
            WorkerCoderState(
                coder="agy",
                auth_state="unverified",
                account_ref="acct-demo-owner-agy",
                quota_state="unknown",
            ),
        ),
    )

    return (poppy, iris, rose, lava)


def build_fake_event_stream_fixtures() -> dict[str, list[str]]:
    """Deterministic fake NDJSON stream fixtures per provider (100% synthetic)."""
    return {
        "agy_normal": [
            json.dumps({
                "event_id": "agy-ev-1",
                "type": "session.init",
                "conversation_id": "demo-agy-conv-001",
                "model": "demo-agy-model-1",
                "timestamp": "2027-01-01T12:00:01Z",
            }),
            json.dumps({
                "event_id": "agy-ev-2",
                "type": "turn.started",
                "timestamp": "2027-01-01T12:00:02Z",
            }),
            json.dumps({
                "event_id": "agy-ev-3",
                "type": "tool_use",
                "tool": "read_file",
                "timestamp": "2027-01-01T12:00:03Z",
            }),
            json.dumps({
                "event_id": "agy-ev-4",
                "type": "checkpoint",
                "checkpoint_ref": "cp-agy-001",
                "message": "Synthetic checkpoint saved",
                "timestamp": "2027-01-01T12:00:04Z",
            }),
            json.dumps({
                "event_id": "agy-ev-5",
                "type": "result",
                "message": "Synthetic turn finished",
                "usage": {
                    "input_tokens": 1200,
                    "output_tokens": 350,
                    "cached_tokens": 400,
                    "context_window_used": 1550,
                    "context_window_limit": 200000,
                },
                "timestamp": "2027-01-01T12:00:05Z",
            }),
        ],
        "codex_normal": [
            json.dumps({
                "event_id": "cdx-ev-1",
                "type": "thread.started",
                "thread_id": "demo-codex-thread-001",
                "model": "demo-codex-model-1",
                "timestamp": "2027-01-01T12:01:01Z",
            }),
            json.dumps({
                "event_id": "cdx-ev-2",
                "type": "turn.started",
                "timestamp": "2027-01-01T12:01:02Z",
            }),
            json.dumps({
                "event_id": "cdx-ev-3",
                "type": "item.completed",
                "tool": "patch_workspace",
                "timestamp": "2027-01-01T12:01:03Z",
            }),
            json.dumps({
                "event_id": "cdx-ev-4",
                "type": "turn.completed",
                "message": "Synthetic workspace-write turn finished",
                "usage": {
                    "input_tokens": 900,
                    "output_tokens": 220,
                    "total_tokens": 1120,
                },
                "timestamp": "2027-01-01T12:01:04Z",
            }),
        ],
        "claude_permission_prompt": [
            json.dumps({
                "event_id": "cld-ev-1",
                "type": "system",
                "subtype": "init",
                "session_id": "demo-claude-sess-001",
                "model": "demo-claude-model-1",
                "timestamp": "2027-01-01T12:02:01Z",
            }),
            json.dumps({
                "event_id": "cld-ev-2",
                "type": "turn_started",
                "timestamp": "2027-01-01T12:02:02Z",
            }),
            json.dumps({
                "event_id": "cld-ev-3",
                "type": "permission_request",
                "tool": "bash_tool",
                "message": "Do you want to proceed? Approve or deny tool execution.",
                "timestamp": "2027-01-01T12:02:03Z",
            }),
        ],
        "mcode_normal": [
            json.dumps({
                "event_id": "mc-ev-1",
                "type": "session_init",
                "session_id": "demo-mcode-sess-001",
                "model": "demo-mcode-model-1",
                "timestamp": "2027-01-01T12:03:01Z",
            }),
            json.dumps({
                "event_id": "mc-ev-2",
                "type": "turn_started",
                "timestamp": "2027-01-01T12:03:02Z",
            }),
            json.dumps({
                "event_id": "mc-ev-3",
                "type": "result",
                "message": "Synthetic one-shot mcode exec turn completed",
                "metrics": {
                    "prompt_tokens": 510,
                    "completion_tokens": 190,
                },
                "timestamp": "2027-01-01T12:03:03Z",
            }),
        ],
        "adversarial_untrusted_and_sentinels": [
            "NOT_VALID_JSON bearer SYNTH_TOKEN_SENTINEL_9999",
            json.dumps({
                "event_id": "adv-1",
                "type": "message_delta",
                "text": "Visit https://example.invalid/oauth/callback?code=SYNTH_CODE_8888&state=xyz with token=SYNTH_TOKEN_SENTINEL_9999",
                "api_key": "sk-proj-SYNTHETIC000000000000",
                "timestamp": "2027-01-01T12:04:01Z",
            }),
            json.dumps({
                "event_id": "adv-2",
                "type": "auth_expired",
                "message": "401 Unauthorized: token expired",
                "timestamp": "2027-01-01T12:04:02Z",
            }),
        ],
    }


def build_conformance_vector_bundle() -> dict[str, Any]:
    """Generate complete backend/UI JSON conformance vector bundle for Wave 11."""
    registry = CoderManifestRegistry()
    planner = CoderAdapterPlanner(registry)
    workers = build_synthetic_workers()

    taisce = SyntheticTaisceResolver(available=True)
    taisce.register(
        TaisceCredentialRefRecord(
            taisce_ref="taisce://ref/demo/iris/claude/api-key-01",
            bound_worker_uid="wrk_iris",
            bound_coder="claude",
            bound_account_ref="acct-demo-owner-claude",
            expires_at_utc="2027-01-02T00:00:00Z",
        )
    )
    auth = WorkerAuthStateMachine(
        registry=registry,
        taisce=taisce,
        strict_manifest_auth_methods=True,
    )
    # Seed verified_demo for poppy/agy and poppy/mcode to mirror worker snapshot
    c_agy = auth.initiate_auth_intent(
        request_uid="vec-auth-init-agy",
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
        method="provider_account",
    )
    assert c_agy.challenge_metadata is not None
    c_agy_done = auth.complete_challenge(
        request_uid="vec-auth-done-agy",
        challenge_uid=c_agy.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
    )
    c_mc = auth.initiate_auth_intent(
        request_uid="vec-auth-init-mcode",
        worker_uid="wrk_poppy",
        coder="mcode",
        account_ref="acct-demo-owner-mcode",
        method="provider_account",
    )
    assert c_mc.challenge_metadata is not None
    auth.complete_challenge(
        request_uid="vec-auth-done-mcode",
        challenge_uid=c_mc.challenge_metadata["challenge_uid"],
        worker_uid="wrk_poppy",
        coder="mcode",
        account_ref="acct-demo-owner-mcode",
    )
    v_claude = auth.initiate_auth_intent(
        request_uid="vec-auth-vault-claude",
        worker_uid="wrk_iris",
        coder="claude",
        account_ref="acct-demo-owner-claude",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/iris/claude/api-key-01",
    )
    v_agy_unsupported = auth.initiate_auth_intent(
        request_uid="vec-auth-vault-agy-unsupported",
        worker_uid="wrk_poppy",
        coder="agy",
        account_ref="acct-demo-owner-agy",
        method="vault_reference",
        taisce_ref="taisce://ref/demo/poppy/agy/unsupported-01",
    )

    # Work-intent planning vectors
    plan_auto = planner.plan(
        PlanRequest(
            request_uid="vec-work-auto-001",
            instruction="Inspect failing synthetic unit tests and report root cause.",
            coder="auto",
            worker="auto",
            permission_profile="read_only_review",
            worktree_ref="wt-demo-001",
        ),
        workers,
    )
    plan_rose_denied = planner.plan(
        PlanRequest(
            request_uid="vec-work-rose-001",
            instruction="Run review on Rose.",
            coder="agy",
            worker="wrk_rose",
            permission_profile="read_only_review",
            worktree_ref="wt-demo-002",
        ),
        workers,
    )
    plan_codex_quota = planner.plan(
        PlanRequest(
            request_uid="vec-work-quota-001",
            instruction="Run Codex on Iris where quota is exhausted.",
            coder="codex",
            worker="wrk_iris",
            permission_profile="standard_coding",
            worktree_ref="wt-demo-003",
        ),
        workers,
    )
    plan_bypass_denied = planner.plan(
        PlanRequest(
            request_uid="vec-work-bypass-001",
            instruction="Attempt bypass flag.",
            coder="claude",
            worker="wrk_iris",
            permission_profile="standard_coding",
            requested_billing_mode="vault_reference",
            extra_flags=("--dangerously-skip-permissions",),
        ),
        workers,
    )
    plan_traversal_denied = planner.plan(
        PlanRequest(
            request_uid="vec-work-traversal-001",
            instruction="Attempt path traversal worktree.",
            coder="mcode",
            worker="wrk_poppy",
            worktree_ref="wt/../../../etc",
        ),
        workers,
    )
    plan_unallowlisted_flag_denied = planner.plan(
        PlanRequest(
            request_uid="vec-work-flag-eq-001",
            instruction="Attempt =value escalation.",
            coder="codex",
            worker="wrk_poppy",
            permission_profile="read_only_review",
            extra_flags=("--sandbox=workspace-write",),
        ),
        workers,
    )

    # Session-intent vectors (exact resume, missing ID held, MCode unqualified resume held, handoff)
    mgr = SessionLifecycleManager(registry=registry, planner=planner, auth=auth)
    s_agy = mgr.create_session(
        session_uid="sess-demo-agy-001",
        brief_uid="BRIEF-DEMO-001",
        coder="agy",
        worker_uid="wrk_poppy",
        worktree_ref="wt-demo-001",
        account_ref="acct-demo-owner-agy",
        native_session_ref="demo-agy-conv-001",
    )
    s_mcode = mgr.create_session(
        session_uid="sess-demo-mcode-001",
        brief_uid="BRIEF-DEMO-002",
        coder="mcode",
        worker_uid="wrk_poppy",
        worktree_ref="wt-demo-002",
        account_ref="acct-demo-owner-mcode",
        native_session_ref="demo-mcode-sess-001",
    )
    s_missing_native = mgr.create_session(
        session_uid="sess-demo-unknown-001",
        brief_uid="BRIEF-DEMO-003",
        coder="agy",
        worker_uid="wrk_poppy",
        worktree_ref="wt-demo-003",
        account_ref="acct-demo-owner-agy",
        native_session_ref=None,
    )

    res_agy_resume = mgr.submit_session_intent(
        request_uid="vec-sess-resume-agy",
        session_uid=s_agy.identity.session_uid,
        expected_revision=s_agy.revision,
        operation="resume",
        workers=workers,
        instruction="Continue from checkpoint cp-agy-001.",
        expected_generation=s_agy.identity.generation,
        expected_worktree_ref=s_agy.identity.worktree_ref,
    )
    res_mcode_resume_held = mgr.submit_session_intent(
        request_uid="vec-sess-resume-mcode",
        session_uid=s_mcode.identity.session_uid,
        expected_revision=s_mcode.revision,
        operation="resume",
        workers=workers,
        instruction="Continue MCode session.",
    )
    res_missing_native_held = mgr.submit_session_intent(
        request_uid="vec-sess-resume-missing",
        session_uid=s_missing_native.identity.session_uid,
        expected_revision=s_missing_native.revision,
        operation="resume",
        workers=workers,
        instruction="Attempt resume without native ID.",
    )
    res_handoff = mgr.submit_session_intent(
        request_uid="vec-sess-handoff-mcode-to-agy",
        session_uid=s_mcode.identity.session_uid,
        expected_revision=s_mcode.revision,
        operation="handoff",
        target_coder="agy",
        target_worker="wrk_poppy",
        target_account_ref="acct-demo-owner-agy",
    )
    res_sigstop_denied = mgr.submit_session_intent(
        request_uid="vec-sess-sigstop-denied",
        session_uid=s_agy.identity.session_uid,
        expected_revision=s_agy.revision,
        operation="pause_at_checkpoint",
        use_sigstop=True,
    )
    res_stale_gen_conflict = mgr.submit_session_intent(
        request_uid="vec-sess-resume-stale-gen",
        session_uid=s_agy.identity.session_uid,
        expected_revision=s_agy.revision,
        operation="resume",
        workers=workers,
        expected_generation=99,
    )

    # Parse fake stream fixtures into normalized event vectors
    fixtures = build_fake_event_stream_fixtures()
    parsed_fixtures: dict[str, list[dict[str, Any]]] = {}
    redactor = Redactor(extra_sentinels=("SYNTH_TOKEN_SENTINEL_9999", "SYNTH_CODE_8888"))
    for name, lines in fixtures.items():
        coder_key = name.split("_")[0]
        if coder_key not in ("agy", "codex", "claude", "mcode"):
            coder_key = "agy"
        p = StreamEventParser(
            coder=coder_key,
            session_uid=f"vec-{name}",
            generation=1,
            worker_uid="wrk_poppy",
            worktree_ref="wt-demo-vec",
            redactor=redactor,
        )
        for ln in lines:
            p.feed_stdout_line(ln)
        parsed_fixtures[name] = [e.to_dict() for e in p.events]

    a2_sessions = mgr.list_sessions_a2()

    return {
        "contract_version": OPS_PREVIEW_CONTRACT_VERSION,
        "generated_at": "2027-01-01T12:00:00Z",
        "scope": "synthetic_offline_conformance",
        "authority_conferred": 0,
        "dispatch_performed": False,
        "manifest": registry.to_dict(),
        "workers_projection": [w.to_dict() for w in workers],
        "sessions": a2_sessions["sessions"],
        "simulated_sessions": a2_sessions["simulated_sessions"],
        "sessions_projection": a2_sessions["simulated_sessions"],
        "work_intent_vectors": {
            "auto_recommended_held": plan_auto.to_dict(),
            "explicit_rose_policy_excluded": plan_rose_denied.to_dict(),
            "explicit_codex_quota_exhausted_no_fallback": plan_codex_quota.to_dict(),
            "bypass_flag_rejected": plan_bypass_denied.to_dict(),
            "path_traversal_worktree_rejected": plan_traversal_denied.to_dict(),
            "equals_override_flag_rejected": plan_unallowlisted_flag_denied.to_dict(),
        },
        "session_intent_vectors": {
            "agy_exact_resume_staged_held": res_agy_resume.to_dict(),
            "mcode_unqualified_headless_resume_held": res_mcode_resume_held.to_dict(),
            "missing_native_id_resume_held": res_missing_native_held.to_dict(),
            "mcode_to_agy_explicit_handoff": res_handoff.to_dict(),
            "sigstop_checkpoint_denied": res_sigstop_denied.to_dict(),
            "stale_generation_resume_conflict": res_stale_gen_conflict.to_dict(),
        },
        "auth_intent_vectors": {
            "provider_challenge_initiated": c_agy.to_dict(),
            "provider_challenge_verified_demo": c_agy_done.to_dict(),
            "taisce_vault_ref_verified_demo": v_claude.to_dict(),
            "unsupported_vault_ref_for_agy_denied": v_agy_unsupported.to_dict(),
            "auth_is_not_authority_gate": auth.evaluate_dispatch_gate(
                worker_uid="wrk_poppy",
                coder="agy",
                account_ref="acct-demo-owner-agy",
                has_independent_authority_grant=False,
            ),
        },
        "fake_stream_fixtures_raw": fixtures,
        "fake_stream_fixtures_normalized": parsed_fixtures,
        "ops_coordination_incompatibilities": [
            {
                "id": "OPS-REV-01",
                "owner": "Poppy (RIALU-OPS-002)",
                "target": "v2_ops_preview/backend.py",
                "status": "open_in_ops_lane",
                "summary": "Hosted assistant must be restricted to proposal-only dispositions (reject decline, retain_block, reopen with 403).",
            },
            {
                "id": "OPS-REV-02",
                "owner": "Poppy (RIALU-OPS-002)",
                "target": "v2_ops_preview/ledger.py, v2_ops_preview/backend.py",
                "status": "open_in_ops_lane",
                "summary": "GET /decisions and session/work intent reads must enforce allowed_programme_uids alongside allowed_classifications.",
            },
            {
                "id": "OPS-REV-03",
                "owner": "Poppy (RIALU-OPS-002)",
                "target": "v2_ops_preview/adapter_seam.py",
                "status": "open_in_ops_lane",
                "summary": "stage_safe_argv() embeds raw prompt inline in argv and uses partial blocklist; Poppy should delegate to remediated v2_coder_preview.planner with stdin prompt transport.",
            },
            {
                "id": "OPS-REV-04",
                "owner": "Poppy (RIALU-OPS-002)",
                "target": "v2_ops_preview/backend.py, v2_ops_preview/ledger.py",
                "status": "open_in_ops_lane",
                "summary": "Reject boolean coercion on expected_generation (400) and cross-actor draft_uid updates (403).",
            },
            {
                "id": "CODER-REV-06-OPS-TRANSPORT",
                "owner": "Poppy (RIALU-OPS-002) & Tulip (RIALU-W13-INTEGRATION-001)",
                "target": "v2_ops_preview/backend.py, v2_ops_integration/coder_bridge.py",
                "status": "coordinated_via_neutral_vectors",
                "summary": "v2_coder_preview now aligns wrk_<flower> UIDs, auth_methods/vault_reference declarations, ops-preview/0.1 session states (timeout/unknown), W11 A2 sessions vs simulated_sessions, capabilities, and linked_intent_uid; OPS transport should adopt stdin-only CommandPlan and unified auth/session intent shapes.",
            },
        ],
    }
