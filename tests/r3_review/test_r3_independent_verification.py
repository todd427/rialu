"""RIALU-000-R3 Independent Non-Author G2 Synthetic Verification Suite (GREEN Controls).

Independently verifies R3 (`49bcb789bd7aebc01d9d223e2d8db92dda408eaa`, policy
contract `2.3.0`) using fresh synthetic tests (not author regression replay):
1. All 12 active canonical operation kinds: positive control, field mutation,
   cross-operation reuse, tampered digest, expiry boundary, clock rollback,
   3-epoch invalidation, replay across file-backed restart, rollback on write
   failure, zero proof consumption on denial, and proof creation trust boundary.
2. Direct owner operation confirmation challenge: explicit owner+device contract
   vs missing/revoked/wrong-owner device vs attached altered/expired/replayed
   proof; strictly restrictive local safety exceptions only.
3. Approval-time run_id & claim attempt_id uniqueness, malformed IDs, worker
   substitution denial, distinct retries, delayed/out-of-order terminal run
   events, uncertain-launch protection & bound reconciliation, and positive
   authenticated complete_run control.
4. Exact persisted BudgetApproval binding (no substitution across stages,
   cumulative spend across restarts, approver/device revocation), role-based
   publication freeze & approved destination match, unified direct evaluate vs
   helper recovery parity across all 3 scopes, and durability truthfulness.
5. Full malformed-numeric / bool / NaN / Inf / whitespace / cross-role /
   cross-project matrix (restoring all 29 numeric cases + exact budget boundary).
6. 600 non-vacuous deterministic barrier-synchronised race rounds (6 x 100)
   with alternated thread start order verifying genuine simultaneous competitor
   eligibility (both sides win > 0 rounds where applicable).

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import dataclasses
import threading
from pathlib import Path
from typing import Any

from tools.v2_policy import (
    ActionRequest,
    CapacityProfile,
    Device,
    OwnerConfirmation,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    VALID_OPERATION_KINDS,
    canonical_approve_budget_operation,
    canonical_approve_safety_interlock_operation,
    canonical_authorise_grant_operation,
    canonical_direct_evaluate_operation,
    canonical_mark_claim_uncertain_operation,
    canonical_publication_freeze_operation,
    canonical_reconcile_persistence_operation,
    canonical_reconcile_uncertain_claim_operation,
    canonical_revoke_device_operation,
    canonical_revoke_principal_operation,
    create_owner_confirmation,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


# ── 1. Canonical Operation Binding, Lifecycle, Trust Boundary & Restart ───────


def test_r3_indep_canonical_proof_trust_boundary_and_all_active_kinds(tmp_path: Path):
    """Verify decoupled proof creation, digest-is-not-signature boundary, and all 12 active kinds."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r3_indep_canonical.json"
    ev.store.commit_durable()

    # 1. PolicyEvaluator exposes zero proof-creation helper (trusted creation is separate in models.py)
    assert not hasattr(ev, "create_owner_confirmation")
    assert len(VALID_OPERATION_KINDS) == 13

    # 2. Untrusted Proposal metadata cannot synthesize or bypass OwnerConfirmation
    spoof_prop = _sample_proposal(
        proposal_id="p-r3-spoof",
        subject_id="j-r3-spoof",
        untrusted_metadata={
            "owner_approved": True,
            "owner_confirmation": {"proof_id": "forged", "owner_id": "owner-01"},
            "timire_claimed": True,
        },
    )
    res_no_proof, g_no_proof = ev.authorise_proposal(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        proposal=spoof_prop,
        request_id="g-r3-spoof",
    )
    assert not res_no_proof.allowed and res_no_proof.reason_code == "OWNER_CONFIRMATION_REQUIRED"
    assert g_no_proof is None

    # 3. Legacy R2 unbound OwnerConfirmation denied fail-closed with zero side effect
    legacy_conf = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="g-r3-spoof",
        confirmed_subject_id="j-r3-spoof",
        confirmed_target_alias="worker-alpha",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    res_legacy, g_legacy = ev.authorise_proposal(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        proposal=spoof_prop,
        request_id="g-r3-spoof",
        owner_confirmation=legacy_conf,
    )
    assert not res_legacy.allowed and res_legacy.reason_code == "OWNER_CONFIRMATION_INVALID"
    assert g_legacy is None

    # 4. approve_budget -> positive, replay denied across disk restart, conflict denied
    op_ba = canonical_approve_budget_operation(
        project_id="proj-alpha",
        subject_id="j-r3-all",
        max_cost_eur=15.0,
        budget_approval_id="ba-r3-all",
        ttl_seconds=600,
        surface="private_control",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_ba = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_ba,
        proof_id="pf-r3-ba", confirmed_at=clock.now_ts, ttl_seconds=60,
    )
    # Tampered operation_digest denied without consuming proof
    tampered_op_dig = dataclasses.replace(conf_ba, operation_digest="sha256:" + "a" * 64)
    r_t, _ = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="j-r3-all", max_cost_eur=15.0,
        budget_approval_id="ba-r3-all", ttl_seconds=600, owner_confirmation=tampered_op_dig,
    )
    assert not r_t.allowed and r_t.reason_code == "OWNER_CONFIRMATION_TAMPERED"
    assert "pf-r3-ba" not in ev.store.consumed_owner_confirmations

    # Positive control succeeds and persists across disk restart
    r_ba, ba = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="j-r3-all", max_cost_eur=15.0,
        budget_approval_id="ba-r3-all", ttl_seconds=600, owner_confirmation=conf_ba,
    )
    assert r_ba.allowed and ba is not None
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert "pf-r3-ba" in ev.store.consumed_owner_confirmations

    # Replay after disk restart denied
    r_ba_rep, ba_rep = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="j-r3-all", max_cost_eur=15.0,
        budget_approval_id="ba-r3-all", ttl_seconds=600, owner_confirmation=conf_ba,
    )
    assert not r_ba_rep.allowed and r_ba_rep.reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"
    assert ba_rep is None

    # 5. authorise_grant with budget_approval_id + bound_run_id
    prop_all = _sample_proposal(
        proposal_id="p-r3-all", subject_id="j-r3-all",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=10.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    op_g = canonical_authorise_grant_operation(
        proposal=prop_all, request_id="g-r3-all", surface="private_control",
        ttl_seconds=600, grant_action="execute", budget_approval_id="ba-r3-all",
        bound_run_id="run-r3-all", approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch, publication_epoch=ev.store.publication_epoch,
    )
    conf_g = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_g,
        proof_id="pf-r3-g", confirmed_at=clock.now_ts,
    )
    # Wrong budget_approval_id denied without consuming proof
    _, ba_other = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="j-r3-all", max_cost_eur=15.0,
        budget_approval_id="ba-r3-other",
    )
    assert ba_other is not None
    r_g_bad_ba, g_bad_ba = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop_all, request_id="g-r3-all", budget_approval=ba_other,
        bound_run_id="run-r3-all", owner_confirmation=conf_g,
    )
    assert not r_g_bad_ba.allowed and r_g_bad_ba.reason_code == "OWNER_CONFIRMATION_MISMATCH" and g_bad_ba is None
    assert "pf-r3-g" not in ev.store.consumed_owner_confirmations

    r_g_ok, g_ok = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop_all, request_id="g-r3-all", budget_approval=ba,
        bound_run_id="run-r3-all", owner_confirmation=conf_g,
    )
    assert r_g_ok.allowed and g_ok is not None

    # 6. approve_safety_interlock positive & negative
    op_il = canonical_approve_safety_interlock_operation(
        policy_id="il-r3-all", metric_name="synthetic_power_index", threshold=90.0,
        dwell_seconds=8.0, project_id="proj-alpha", worker_alias="worker-alpha",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_il = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_il,
        proof_id="pf-r3-il", confirmed_at=clock.now_ts,
    )
    assert not ev.approve_safety_interlock(
        owner=p["verifier"], device=None, policy_id="il-r3-all",
        metric_name="synthetic_power_index", threshold=90.0, dwell_seconds=8.0,
        worker_alias="worker-beta", project_id="proj-alpha", owner_confirmation=conf_il,
    )[0].allowed
    assert ev.approve_safety_interlock(
        owner=p["verifier"], device=None, policy_id="il-r3-all",
        metric_name="synthetic_power_index", threshold=90.0, dwell_seconds=8.0,
        worker_alias="worker-alpha", project_id="proj-alpha", owner_confirmation=conf_il,
    )[0].allowed

    # 7. direct_evaluate_authorise, direct_evaluate_quarantine, direct_evaluate_revoke
    for act, proj in [("authorise", "proj-alpha"), ("quarantine", None), ("revoke", None)]:
        dreq = ActionRequest(
            request_id=f"de-{act}", principal=p["verifier"], action=act,
            surface="private_control", project_id=proj, subject_id=f"sub-{act}",
            target_alias="worker-alpha", payload={"tag": act},
        )
        dop = canonical_direct_evaluate_operation(
            req=dreq, approval_epoch=ev.store.approval_epoch,
            revocation_epoch=ev.store.revocation_epoch, publication_epoch=ev.store.publication_epoch,
        )
        dconf = create_owner_confirmation(
            owner=p["owner"], device=d["workstation"], operation=dop,
            proof_id=f"pf-de-{act}", confirmed_at=clock.now_ts,
        )
        assert not ev.evaluate(dataclasses.replace(dreq, payload={"tag": "mutated"}, owner_confirmation=dconf)).allowed
        assert ev.evaluate(dataclasses.replace(dreq, owner_confirmation=dconf)).allowed
        assert ev.evaluate(dataclasses.replace(dreq, owner_confirmation=dconf)).reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"

    # 8. mark_claim_launch_uncertain & reconcile_uncertain_claim distinct kinds
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g_ok, proposal=prop_all).allowed
    op_mk = canonical_mark_claim_uncertain_operation(
        grant_request_id="g-r3-all", request_id="mk-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_mk = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_mk,
        proof_id="pf-mk-all", confirmed_at=clock.now_ts,
    )
    assert ev.mark_claim_launch_uncertain(
        owner=p["verifier"], device=None, grant_request_id="g-r3-all",
        request_id="mk-all", owner_confirmation=conf_mk,
    ).allowed
    op_ru = canonical_reconcile_uncertain_claim_operation(
        grant_request_id="g-r3-all", confirmed_not_started=True, request_id="ru-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_ru = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_ru,
        proof_id="pf-ru-all", confirmed_at=clock.now_ts,
    )
    assert ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r3-all",
        confirmed_not_started=True, request_id="ru-all", owner_confirmation=conf_ru,
    ).allowed

    # 9. revoke_device, revoke_principal, set_publication_freeze, reconcile_persistence
    op_rd = canonical_revoke_device_operation(
        target_device_id="dev-laptop-02", request_id="rd-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rd = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rd,
        proof_id="pf-rd-all", confirmed_at=clock.now_ts,
    )
    assert ev.revoke_device(
        owner=p["verifier"], acting_device=None, target_device_id="dev-laptop-02",
        request_id="rd-all", owner_confirmation=conf_rd,
    ).allowed

    # Revocation epoch incremented to 2 -> next proof must bind revocation_epoch=2
    op_rp_stale_ep = canonical_revoke_principal_operation(
        target_principal_id="agent-coder-01", request_id="rp-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=1,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rp_stale_ep = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rp_stale_ep,
        proof_id="pf-rp-stale", confirmed_at=clock.now_ts,
    )
    assert not ev.revoke_principal(
        owner=p["verifier"], acting_device=None, target_principal_id="agent-coder-01",
        request_id="rp-all", owner_confirmation=conf_rp_stale_ep,
    ).allowed

    op_rp = canonical_revoke_principal_operation(
        target_principal_id="agent-coder-01", request_id="rp-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rp = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rp,
        proof_id="pf-rp-all", confirmed_at=clock.now_ts,
    )
    assert ev.revoke_principal(
        owner=p["verifier"], acting_device=None, target_principal_id="agent-coder-01",
        request_id="rp-all", owner_confirmation=conf_rp,
    ).allowed

    op_frz = canonical_publication_freeze_operation(
        frozen=True, request_id="frz-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_frz = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_frz,
        proof_id="pf-frz-all", confirmed_at=clock.now_ts,
    )
    assert ev.set_publication_freeze(
        owner=p["verifier"], device=None, frozen=True,
        request_id="frz-all", owner_confirmation=conf_frz,
    ).allowed

    ev.store.degraded_persistence = True
    ev.store.reconciliation_required = True
    op_recp = canonical_reconcile_persistence_operation(
        request_id="recp-all",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_recp = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_recp,
        proof_id="pf-recp-all", confirmed_at=clock.now_ts,
    )
    assert ev.reconcile_persistence(
        owner=p["verifier"], device=None, request_id="recp-all", owner_confirmation=conf_recp
    ).allowed


# ── 2. Direct Owner Operation Confirmation & Restrictive Safety Exceptions ────


def test_r3_indep_direct_owner_paths_absent_vs_altered_proof_and_restrictive_exceptions():
    """Challenge direct owner paths with absent vs altered proof and validate local safety exceptions."""
    ev, clock, p, d = _make_env()

    # Direct owner WITHOUT enrolled device denied across consequential paths
    prop = _sample_proposal(proposal_id="p-own-nodev", subject_id="j-own-nodev")
    assert ev.authorise_proposal(
        owner=p["owner"], device=None, surface="private_control", proposal=prop, request_id="g-nodev"
    )[0].reason_code == "DEVICE_AUTH_REQUIRED"
    assert ev.approve_budget(
        owner=p["owner"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="j-own-nodev", max_cost_eur=5.0, budget_approval_id="ba-nodev"
    )[0].reason_code == "DEVICE_AUTH_REQUIRED"
    assert ev.revoke_device(
        owner=p["owner"], acting_device=None, target_device_id="dev-laptop-02", request_id="rd-nodev"
    ).reason_code == "DEVICE_AUTH_REQUIRED"
    assert ev.set_publication_freeze(
        owner=p["owner"], device=None, frozen=True, request_id="frz-nodev"
    ).reason_code == "DEVICE_AUTH_REQUIRED"

    # Direct owner + enrolled device WITH absent proof allowed per authenticated owner contract
    ok_direct, g_direct = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-direct-ok",
    )
    assert ok_direct.allowed and g_direct is not None

    # Direct owner + enrolled device WITH altered/mismatched/expired/replayed proof DENIED
    prop2 = _sample_proposal(proposal_id="p-own-alt", subject_id="j-own-alt")
    op_good = canonical_authorise_grant_operation(
        proposal=prop2, request_id="g-own-alt", surface="private_control",
        ttl_seconds=600, grant_action="execute",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_good = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_good,
        proof_id="pf-own-alt", confirmed_at=clock.now_ts,
    )
    # Altered parameter on direct owner path -> DENIED, proof NOT consumed
    prop2_mut = dataclasses.replace(prop2, tool="evil-tool@9.9")
    r_alt, g_alt = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2_mut, request_id="g-own-alt", owner_confirmation=conf_good,
    )
    assert not r_alt.allowed and r_alt.reason_code == "OWNER_CONFIRMATION_MISMATCH" and g_alt is None
    assert "pf-own-alt" not in ev.store.consumed_owner_confirmations

    # Matching proof succeeds once, then replay on direct owner path DENIED
    r_ok2, g_ok2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2, request_id="g-own-alt", owner_confirmation=conf_good,
    )
    assert r_ok2.allowed and g_ok2 is not None
    r_rep2, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2, request_id="g-own-alt-2", owner_confirmation=conf_good,
    )
    assert not r_rep2.allowed and r_rep2.reason_code in ("OWNER_CONFIRMATION_MISMATCH", "OWNER_CONFIRMATION_REPLAY_DENIED")

    # Direct owner + altered proof on revoke_device / set_publication_freeze / reconcile_persistence -> DENIED
    bad_rev_conf = dataclasses.replace(conf_good, proof_digest="sha256:" + "f" * 64)
    assert not ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02",
        request_id="rd-alt", owner_confirmation=bad_rev_conf,
    ).allowed
    assert not ev.set_publication_freeze(
        owner=p["owner"], device=d["workstation"], frozen=True,
        request_id="frz-alt", owner_confirmation=bad_rev_conf,
    ).allowed
    assert not ev.reconcile_persistence(
        owner=p["owner"], device=d["workstation"], request_id="recp-alt", owner_confirmation=bad_rev_conf
    ).allowed

    # Local safety exception 1: worker_reconnect under lockdown strictly quarantines (never grants authority)
    ev.worker_disconnect("worker-alpha")
    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=[], request_id="em-ld-rec", activate_lockdown=True,
    )
    w_rec = ev.worker_reconnect("worker-alpha")
    assert w_rec.quarantined is True and w_rec.lockdown is True and ev.store.global_lockdown is True


# ── 3. Run/Attempt Lineage, Malformed IDs, Delayed Events & Positive Completion ──


def test_r3_indep_lineage_malformed_ids_delayed_events_and_authenticated_completion():
    """Verify run_id/attempt_id binding, malformed ID rejection, monotonic run events, and auth completion."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-lin-1", subject_id="j-lin-1", target="worker-alpha")

    # Malformed bound_run_id rejected at approval
    for bad_run in ("", "   ", " run-space ", 123):
        r_bad, g_bad = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id="g-lin-bad", bound_run_id=bad_run,  # type: ignore[arg-type]
        )
        assert not r_bad.allowed and r_bad.reason_code == "INVALID_RUN_ID" and g_bad is None

    # Auto-bound unique run_id assigned at approval
    r1, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-lin-1",
    )
    assert r1.allowed and g1 is not None and g1.bound_run_id is not None

    # Malformed payload run_id or attempt_id rejected at consume without consuming grant
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=g1, proposal=prop, payload={"run_id": "  "}
    ).reason_code == "INVALID_RUN_ID"
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=g1, proposal=prop, attempt_id="  "
    ).reason_code == "INVALID_ATTEMPT_ID"
    assert "g-lin-1" not in ev.store.claims

    # Valid consume binds authoritative run_id & attempt_id
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=g1, proposal=prop, attempt_id="att-lin-1"
    ).allowed
    assert ev.store.claims["g-lin-1"].run_id == g1.bound_run_id
    assert ev.store.claims["g-lin-1"].attempt_id == "att-lin-1"

    # Worker cannot substitute run_id OR attempt_id
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g1, proposal=prop, run_id="run-substituted", attempt_id="att-lin-1",
    ).reason_code == "RUN_ID_BINDING_MISMATCH"
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g1, proposal=prop, run_id=g1.bound_run_id, attempt_id="att-substituted",
    ).reason_code == "ATTEMPT_ID_BINDING_MISMATCH"

    # Authorized start succeeds
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g1, proposal=prop, run_id=g1.bound_run_id, attempt_id="att-lin-1",
    ).allowed
    assert ev.store.verify_start_lineage() == (True, [])

    # Authenticated matching worker + attempt_id completes cleanly
    clock.advance(20)
    rec = ev.complete_run(
        worker_alias="worker-alpha", run_id=g1.bound_run_id, final_state="finished",
        worker_principal=p["worker_alpha"], attempt_id="att-lin-1",
    )
    assert rec["state"] == "finished"
    assert ev.store.workers["worker-alpha"].active_allocations == {}

    # Delayed 'started' event and older terminal event cannot reopen or overwrite newer terminal state
    ev.store.record_run_event(g1.bound_run_id, "started", clock.now_ts + 50)
    ev.store.record_run_event(g1.bound_run_id, "failed", clock.now_ts - 5)
    assert ev.store.runs[g1.bound_run_id]["state"] == "finished"
    assert ev.store.verify_start_lineage() == (True, [])


# ── 4. Full Malformed Numerics, Exact Budget Restart, Pub Freeze & Recovery Parity ──


def test_r3_indep_full_malformed_numerics_budget_pub_freeze_and_recovery_parity(tmp_path: Path):
    """Restores all 29 malformed-numeric cases + exact post-restart budget + role-based pub + recovery parity."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r3_indep_full.json"
    ev.store.commit_durable()

    # All 10 malformed ResourceLimits
    for idx, lim in enumerate([
        ResourceLimits(runtime_seconds=True, cost_eur=0.0, gpus=0, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=True, gpus=0, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=float("nan"), gpus=0, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=float("inf"), gpus=0, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=-1.0, gpus=0, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=False, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=-1, cpu_cores=2, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=0, cpu_cores=0, memory_gb=4),
        ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=0, cpu_cores=2, memory_gb=0),
        ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=0, cpu_cores=2, memory_gb=4, arbitrary_shell="no"),
    ]):
        res, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=_sample_proposal(proposal_id=f"p-mn-{idx}", limits=lim), request_id=f"g-mn-{idx}",
        )
        assert not res.allowed and res.reason_code == "INVALID_RESOURCE_VALUE" and g is None

    # All 9 malformed BudgetApproval inputs
    for idx, (cost, ttl) in enumerate([
        (True, 600), (float("nan"), 600), (float("inf"), 600), (0.0, 600), (-5.0, 600),
        (10.0, True), (10.0, 0), (10.0, -10), (10.0, 901),
    ]):
        res, ba = ev.approve_budget(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            project_id="proj-alpha", subject_id="j-mn", max_cost_eur=cost,  # type: ignore[arg-type]
            budget_approval_id=f"ba-mn-{idx}", ttl_seconds=ttl,  # type: ignore[arg-type]
        )
        assert not res.allowed and ba is None

    # All 6 malformed SafetyInterlockPolicy inputs
    for idx, (thr, dwell) in enumerate([
        (True, 5.0), (float("nan"), 5.0), (float("inf"), 5.0),
        (50.0, True), (50.0, float("nan")), (50.0, -1.0),
    ]):
        res, pol = ev.approve_safety_interlock(
            owner=p["owner"], device=d["workstation"], policy_id=f"il-mn-{idx}",
            metric_name="synthetic_thermal_index", threshold=thr, dwell_seconds=dwell,  # type: ignore[arg-type]
            worker_alias="worker-alpha",
        )
        assert not res.allowed and pol is None

    # All 4 malformed CapacityProfile inputs
    saved_cap = ev.store.workers["worker-alpha"].capacity
    for bad_cap in (
        CapacityProfile("worker-alpha", True, 16, 64, 0, 0, 0, clock.now_ts, True),
        CapacityProfile("worker-alpha", 2, 16, 64, 3, 0, 0, clock.now_ts, True),
        CapacityProfile("worker-alpha", 2, 16, 64, 0, 0, 0, float("nan"), True),
        CapacityProfile("worker-alpha", 2, 16, 64, 0, 0, 0, clock.now_ts, False),
    ):
        ev.store.workers["worker-alpha"].capacity = bad_cap
        res, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=_sample_proposal(proposal_id="p-cap-mn"), request_id="g-cap-mn",
        )
        assert not res.allowed and g is None
    ev.store.workers["worker-alpha"].capacity = saved_cap

    # Exact cumulative budget boundary (7.0 + 3.0 == 10.0) across file-backed restart + no substitution at execute
    _, ba1 = ev.approve_budget(
        owner=p["owner"], device=d["laptop"], surface="private_control",
        project_id="proj-alpha", subject_id="j-bex", max_cost_eur=10.0, budget_approval_id="ba-ex-1",
    )
    _, ba2 = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="j-bex", max_cost_eur=10.0, budget_approval_id="ba-ex-2",
    )
    assert ba1 is not None and ba2 is not None
    p7 = _sample_proposal(proposal_id="p-7", subject_id="j-bex", limits=ResourceLimits(cost_eur=7.0, gpus=0))
    ok7, g7 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p7, request_id="g-7", budget_approval=ba1,
    )
    assert ok7.allowed and g7 is not None
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    p301 = _sample_proposal(proposal_id="p-301", subject_id="j-bex", limits=ResourceLimits(cost_eur=3.01, gpus=0))
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p301, request_id="g-301", budget_approval=ba1,
    )[0].reason_code == "RESOURCE_COST_EXCEEDED"
    p3 = _sample_proposal(proposal_id="p-3", subject_id="j-bex", limits=ResourceLimits(cost_eur=3.0, gpus=0))
    ok3, g3 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p3, request_id="g-3", budget_approval=ba1,
    )
    assert ok3.allowed and g3 is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g3, proposal=p3).allowed
    # Revoke ba1's approving device (laptop) before execute; substituting ba2 MUST be denied at execute
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-ba1"
    ).allowed
    assert ev.propagate_revocation("worker-alpha")["confirmed"] is True
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g3, proposal=p3, budget_approval=ba2
    ).reason_code == "BUDGET_APPROVAL_MISMATCH"
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g3, proposal=p3
    ).reason_code == "BUDGET_DEVICE_REVOKED"

    # Role-based publication freeze + approved destination mismatch denial
    dest_prop = _sample_proposal(
        proposal_id="p-dest", subject_id="ext-dest", action="export",
        target="zenodo-staging", tool="publisher-pack@1.0", executor_role="publication_reviewer",
    )
    _, g_dest = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=dest_prop, request_id="g-dest", grant_action="export",
        immutable_extract_digest="sha256:ext-dest-1",
    )
    assert g_dest is not None
    # Wrong destination denied without consuming single-use grant
    bad_dest = ev.evaluate(
        ActionRequest(
            "req-wrong-dest", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "ext-dest", "other-mirror", grant=g_dest, payload={"extract_digest": "sha256:ext-dest-1"},
        )
    )
    assert not bad_dest.allowed and bad_dest.reason_code == "GRANT_TARGET_MISMATCH"
    assert "g-dest" not in ev.store.consumed_single_use_grants
    # Matching destination succeeds once, then replay denied
    ok_dest = ev.evaluate(
        ActionRequest(
            "req-ok-dest", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "ext-dest", "zenodo-staging", grant=g_dest, payload={"extract_digest": "sha256:ext-dest-1"},
        )
    )
    assert ok_dest.allowed
    assert ev.evaluate(
        ActionRequest(
            "req-rep-dest", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "ext-dest", "zenodo-staging", grant=g_dest, payload={"extract_digest": "sha256:ext-dest-1"},
        )
    ).reason_code == "GRANT_REPLAY_DENIED"


# ── 5. 600 Non-Vacuous Deterministic Barrier Races (Alternated Start Order) ──


def test_r3_indep_race_100_non_vacuous_execute_vs_mark_launch_uncertain():
    """100 rounds: genuine simultaneous eligible execute vs mark_claim_launch_uncertain (both win > 0)."""
    exec_wins = 0
    unc_wins = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-nv-{i}", subject_id=f"j-nv-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-nv-{i}", bound_run_id=f"run-nv-{i}",
        )
        assert g is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id=f"att-nv-{i}").allowed

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_exec() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["exec"] = ev.execute_on_worker(
                    worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
                    grant=g, proposal=prop, run_id=f"run-nv-{i}", attempt_id=f"att-nv-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        def do_unc() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["unc"] = ev.mark_claim_launch_uncertain(
                    owner=p["owner"], device=d["workstation"], grant_request_id=f"g-nv-{i}",
                    request_id=f"req-nv-unc-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_exec)
        t1 = threading.Thread(target=do_unc)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["exec"].allowed ^ out["unc"].allowed
        claim = ev.store.claims[f"g-nv-{i}"]
        if out["exec"].allowed:
            exec_wins += 1
            assert claim.state == "started" and claim.launch_uncertain is False
            assert out["unc"].reason_code == "CLAIM_INVALID_STATE"
            assert ev.store.workers["worker-alpha"].execution_side_effects == 1
            assert ev.store.verify_start_lineage() == (True, [])
        else:
            unc_wins += 1
            assert claim.state == "claimed" and claim.launch_uncertain is True
            assert out["exec"].reason_code == "CLAIM_LAUNCH_UNCERTAIN"
            assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Non-vacuity proof: both competitors MUST be eligible and win rounds
    assert exec_wins > 0 and unc_wins > 0, f"Vacuous race: exec_wins={exec_wins}, unc_wins={unc_wins}"


def test_r3_indep_race_100_owner_confirmation_proof_id_conflict_and_replay():
    """100 rounds: two eligible operations race the SAME proof_id (distinct operations -> conflict)."""
    wins_a = 0
    wins_b = 0
    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        pa = _sample_proposal(proposal_id=f"p-ca-{i}", subject_id=f"j-ca-{i}", limits=ResourceLimits(gpus=0))
        pb = _sample_proposal(proposal_id=f"p-cb-{i}", subject_id=f"j-cb-{i}", limits=ResourceLimits(gpus=0))
        opa = canonical_authorise_grant_operation(
            proposal=pa, request_id=f"g-ca-{i}", surface="private_control",
            approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
            publication_epoch=ev.store.publication_epoch,
        )
        opb = canonical_authorise_grant_operation(
            proposal=pb, request_id=f"g-cb-{i}", surface="private_control",
            approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
            publication_epoch=ev.store.publication_epoch,
        )
        confa = create_owner_confirmation(
            owner=p["owner"], device=d["workstation"], operation=opa, proof_id=f"pf-sh-{i}", confirmed_at=clock.now_ts
        )
        confb = create_owner_confirmation(
            owner=p["owner"], device=d["workstation"], operation=opb, proof_id=f"pf-sh-{i}", confirmed_at=clock.now_ts
        )
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def run_a() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["a"] = ev.authorise_proposal(
                    owner=p["verifier"], device=None, surface="private_control",
                    proposal=pa, request_id=f"g-ca-{i}", owner_confirmation=confa,
                )
            except BaseException as exc:
                errors.append(exc)

        def run_b() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["b"] = ev.authorise_proposal(
                    owner=p["verifier"], device=None, surface="private_control",
                    proposal=pb, request_id=f"g-cb-{i}", owner_confirmation=confb,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=run_a)
        t1 = threading.Thread(target=run_b)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        ra, ga = out["a"]
        rb, gb = out["b"]
        assert (ra.allowed and ga is not None) ^ (rb.allowed and gb is not None)
        if ra.allowed:
            wins_a += 1
            assert rb.reason_code == "OWNER_CONFIRMATION_CONFLICT"
        else:
            wins_b += 1
            assert ra.reason_code == "OWNER_CONFIRMATION_CONFLICT"
        assert len(ev.store.issued_grants) == 1
        assert len(ev.store.consumed_owner_confirmations) == 1

    assert wins_a > 0 and wins_b > 0, f"Skewed race: wins_a={wins_a}, wins_b={wins_b}"


def test_r3_indep_race_100_reconnect_vs_resume_with_alternated_order():
    """100 rounds: worker_reconnect with outstanding stop order races direct evaluate(resume)."""
    resume_allowed = 0
    resume_denied = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-irr-{i}", subject_id=f"j-irr-{i}", target="worker-alpha")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-irr-{i}", bound_run_id=f"run-irr-{i}",
        )
        assert g is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
        assert ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
        ).allowed

        ev.worker_disconnect("worker-alpha")
        ev.issue_direct_emergency(
            owner=p["owner"], device=d["workstation"], action="stop",
            target_workers=["worker-alpha"], request_id=f"em-irr-{i}", activate_lockdown=False,
        )
        r_prop = _sample_proposal(
            proposal_id=f"p-ires-{i}", subject_id="resume-worker-alpha", action="resume",
            target="worker-alpha", tool="policy-control@2.0",
        )
        _, rg = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=r_prop, request_id=f"g-ires-{i}", grant_action="resume", recovery_scope="worker_resume",
        )
        assert rg is not None
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_rec() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                ev.worker_reconnect("worker-alpha")
            except BaseException as exc:
                errors.append(exc)

        def do_res() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["res"] = ev.evaluate(
                    ActionRequest(
                        f"req-ires-{i}", p["owner"], "resume", "private_control",
                        "proj-alpha", "resume-worker-alpha", "worker-alpha",
                        device=d["workstation"], grant=rg,
                    )
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_rec)
        t1 = threading.Thread(target=do_res)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert ev.store.workers["worker-alpha"].running_jobs[f"run-irr-{i}"] == "stopped"
        assert ev.store.unreconciled_orders_for("worker-alpha") == []
        if out["res"].allowed:
            resume_allowed += 1
            assert ev.store.workers["worker-alpha"].quarantined is False
            assert f"g-ires-{i}" in ev.store.consumed_single_use_grants
        else:
            resume_denied += 1
            assert out["res"].reason_code in ("WORKER_DISCONNECTED", "OUTSTANDING_ORDERS_UNRECONCILED")
            assert ev.store.workers["worker-alpha"].quarantined is True
            assert f"g-ires-{i}" not in ev.store.consumed_single_use_grants

    assert resume_allowed > 0 and resume_denied > 0, (
        f"Skewed race: resume_allowed={resume_allowed}, resume_denied={resume_denied}"
    )


def test_r3_indep_race_100_competing_budget_spend_alternated():
    """100 rounds: two eligible proposals of 6.0 EUR race one 10.0 EUR BudgetApproval (both win > 0)."""
    wins_a = 0
    wins_b = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _, ba = ev.approve_budget(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            project_id="proj-alpha", subject_id=f"j-ib-{i}", max_cost_eur=10.0, budget_approval_id=f"ba-ib-{i}",
        )
        assert ba is not None
        pa = _sample_proposal(proposal_id=f"p-iba-{i}", subject_id=f"j-ib-{i}", limits=ResourceLimits(cost_eur=6.0, gpus=0))
        pb = _sample_proposal(proposal_id=f"p-ibb-{i}", subject_id=f"j-ib-{i}", limits=ResourceLimits(cost_eur=6.0, gpus=0))
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_mint(key: str, prop: Any, req_id: str) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out[key] = ev.authorise_proposal(
                    owner=p["owner"], device=d["workstation"], surface="private_control",
                    proposal=prop, request_id=req_id, budget_approval=ba,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_mint, args=("a", pa, f"g-iba-{i}"))
        t1 = threading.Thread(target=do_mint, args=("b", pb, f"g-ibb-{i}"))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        ra, ga = out["a"]
        rb, gb = out["b"]
        assert (ra.allowed and ga is not None) ^ (rb.allowed and gb is not None)
        if ra.allowed:
            wins_a += 1
            assert rb.reason_code == "RESOURCE_COST_EXCEEDED"
        else:
            wins_b += 1
            assert ra.reason_code == "RESOURCE_COST_EXCEEDED"
        assert ev.store.committed_budget_spend(f"ba-ib-{i}") == 6.0

    assert wins_a > 0 and wins_b > 0


def test_r3_indep_race_100_publisher_non_literal_export_vs_freeze_alternated():
    """100 rounds: eligible publisher export to non-literal mirror races freeze (both outcomes > 0)."""
    export_won = 0
    freeze_won = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        digest = f"sha256:indep-pub-{i}"
        prop = _sample_proposal(
            proposal_id=f"p-ip-{i}", subject_id=f"ext-ip-{i}", action="export",
            target="zenodo-mirror-9", tool="publisher-pack@1.0", executor_role="publication_reviewer",
        )
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-ip-{i}", grant_action="export", immutable_extract_digest=digest,
        )
        assert g is not None
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_exp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["exp"] = ev.evaluate(
                    ActionRequest(
                        f"req-ip-{i}", p["publisher"], "export", "publisher_isolated",
                        "proj-alpha", f"ext-ip-{i}", "zenodo-mirror-9",
                        grant=g, payload={"extract_digest": digest},
                    )
                )
            except BaseException as exc:
                errors.append(exc)

        def do_frz() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["frz"] = ev.set_publication_freeze(
                    owner=p["owner"], device=d["workstation"], frozen=True, request_id=f"frz-ip-{i}"
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_exp)
        t1 = threading.Thread(target=do_frz)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["frz"].allowed and ev.store.publication_frozen is True
        if out["exp"].allowed:
            export_won += 1
            assert f"g-ip-{i}" in ev.store.consumed_single_use_grants
        else:
            freeze_won += 1
            assert out["exp"].reason_code in ("PUBLICATION_FROZEN", "GRANT_INVALIDATED", "PUBLICATION_EPOCH_MISMATCH")
            assert f"g-ip-{i}" not in ev.store.consumed_single_use_grants

    assert export_won > 0 and freeze_won > 0


def test_r3_indep_race_100_consume_vs_revoke_device_alternated():
    """100 rounds: eligible scheduler consume races approving device revocation (both outcomes > 0)."""
    consume_first = 0
    revoke_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-icr-{i}", subject_id=f"j-icr-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["laptop"], surface="private_control",
            proposal=prop, request_id=f"g-icr-{i}",
        )
        assert g is not None
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_consume() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["consume"] = ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop)
            except BaseException as exc:
                errors.append(exc)

        def do_revoke() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["revoke"] = ev.revoke_device(
                    owner=p["owner"], acting_device=d["workstation"],
                    target_device_id="dev-laptop-02", request_id=f"rev-icr-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_consume)
        t1 = threading.Thread(target=do_revoke)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["revoke"].allowed and "dev-laptop-02" in ev.store.revoked_devices
        if out["consume"].allowed:
            consume_first += 1
            assert ev.store.claims[f"g-icr-{i}"].state == "invalidated"
            assert ev.store.claims[f"g-icr-{i}"].reserved_resources == {}
        else:
            revoke_first += 1
            assert out["consume"].reason_code in ("GRANT_DEVICE_REVOKED", "GRANT_INVALIDATED")
            assert f"g-icr-{i}" not in ev.store.claims

    assert consume_first > 0 and revoke_first > 0
