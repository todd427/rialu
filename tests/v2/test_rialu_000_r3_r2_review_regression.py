"""RIALU-000-R3 Auto-Collected Regression Suite for All 27 R2-Review Cases.

Preserves and auto-collects every security invariant from the frozen independent
R2 review (`f86d93ef727f4779fda0b37eb362bd29c6d4491b`):
- All 20 frozen RED findings (`tests/r2_review/red_findings_r2_review.py`,
  `REV-R2-01a..e`, `02a..d`, `03a..d`, `04`, `05`, `06`, `07a..b`, `08a..b`)
  with explicit positive controls and negative controls under R3's canonical
  `2.3.0` contract (never weakened; original frozen files untouched).
- All 7 independent GREEN verification controls (`tests/r2_review/test_r2_independent_verification.py`),
  migrated where required to bind `bound_run_id` at approval per R3 G2
  (`REV-R2-03` forbids worker-chosen `run_id` substitution at `execute_on_worker`).

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    CapacityProfile,
    Device,
    OwnerConfirmation,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    canonical_approve_budget_operation,
    canonical_approve_safety_interlock_operation,
    canonical_authorise_grant_operation,
    canonical_mark_claim_uncertain_operation,
    canonical_reconcile_persistence_operation,
    canonical_revoke_device_operation,
    create_owner_confirmation,
    validate_policy_data,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


# ── PART A: Migrated 20 Frozen RED Findings (REV-R2-01..08) with Positive Controls ──


def test_r3_reg_rev_r2_01a_owner_confirmation_binds_proposal_and_project():
    """Maps to red_findings_r2_review.py::test_rev_r2_01a_* (positive + negative control)."""
    ev, clock, _p, d = _make_env()
    owner_two = Principal("owner-01", "owner", frozenset({"proj-alpha", "proj-beta"}))
    verifier_two = Principal("private-verifier-01", "private_verifier", frozenset({"proj-alpha", "proj-beta"}))

    approved_prop = _sample_proposal(proposal_id="prop-good-01", project_id="proj-alpha", subject_id="job-sub-01")
    op_good = canonical_authorise_grant_operation(
        proposal=approved_prop,
        request_id="grant-sub-01",
        surface="private_control",
        ttl_seconds=900,
        grant_action="execute",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_good = create_owner_confirmation(
        owner=owner_two, device=d["workstation"], operation=op_good, proof_id="pf-01a-good", confirmed_at=clock.now_ts
    )

    substituted_prop = _sample_proposal(
        proposal_id="prop-evil-sub",
        project_id="proj-beta",
        subject_id="job-sub-01",
        brief_revision="rev-evil-999",
        repository="org/other-repo",
        commit="deadbeef9999",
        target="worker-alpha",
        tool="other-tool@9.9",
        limits=ResourceLimits(runtime_seconds=259200, cost_eur=0.0, gpus=2, cpu_cores=16, memory_gb=64),
        allowed_resources=("restricted-dataset",),
        executor_role="coding_agent",
    )
    # Negative control: valid canonical proof for approved_prop CANNOT authorise substituted_prop
    res_bad, g_bad = ev.authorise_proposal(
        owner=verifier_two, device=None, surface="private_control",
        proposal=substituted_prop, request_id="grant-sub-01", ttl_seconds=900, owner_confirmation=conf_good,
    )
    assert not res_bad.allowed and res_bad.reason_code == "OWNER_CONFIRMATION_MISMATCH" and g_bad is None
    assert "pf-01a-good" not in ev.store.consumed_owner_confirmations

    # Positive control: exact confirmed proposal succeeds and consumes proof once
    res_ok, g_ok = ev.authorise_proposal(
        owner=verifier_two, device=None, surface="private_control",
        proposal=approved_prop, request_id="grant-sub-01", ttl_seconds=900, owner_confirmation=conf_good,
    )
    assert res_ok.allowed and g_ok is not None
    assert "pf-01a-good" in ev.store.consumed_owner_confirmations


def test_r3_reg_rev_r2_01b_owner_confirmation_binds_budget_max_cost():
    """Maps to red_findings_r2_review.py::test_rev_r2_01b_* (positive + negative control)."""
    ev, clock, p, d = _make_env()
    op_10 = canonical_approve_budget_operation(
        project_id="proj-alpha", subject_id="job-budget-01", max_cost_eur=10.0,
        budget_approval_id="ba-inflated-01", ttl_seconds=900, surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_10 = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_10, proof_id="pf-01b", confirmed_at=clock.now_ts
    )
    res_infl, ba_infl = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="job-budget-01", max_cost_eur=999999.0,
        budget_approval_id="ba-inflated-01", owner_confirmation=conf_10,
    )
    assert not res_infl.allowed and res_infl.reason_code == "OWNER_CONFIRMATION_MISMATCH" and ba_infl is None

    res_ok, ba_ok = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="job-budget-01", max_cost_eur=10.0,
        budget_approval_id="ba-inflated-01", owner_confirmation=conf_10,
    )
    assert res_ok.allowed and ba_ok is not None and ba_ok.max_cost_eur == 10.0


def test_r3_reg_rev_r2_01c_owner_confirmation_binds_interlock_parameters():
    """Maps to red_findings_r2_review.py::test_rev_r2_01c_* (positive + negative control)."""
    ev, clock, p, d = _make_env()
    op_il = canonical_approve_safety_interlock_operation(
        policy_id="il-tamper", metric_name="synthetic_thermal_index",
        threshold=85.0, dwell_seconds=10.0, project_id="proj-alpha", worker_alias="worker-alpha",
        surface="private_control", approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch, publication_epoch=ev.store.publication_epoch,
    )
    conf_il = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_il, proof_id="pf-01c", confirmed_at=clock.now_ts
    )
    res_bad, pol_bad = ev.approve_safety_interlock(
        owner=p["verifier"], device=None, policy_id="il-tamper",
        metric_name="synthetic_thermal_index", threshold=-9999.0, dwell_seconds=0.0,
        worker_alias="worker-alpha", owner_confirmation=conf_il,
    )
    assert not res_bad.allowed and res_bad.reason_code == "OWNER_CONFIRMATION_MISMATCH" and pol_bad is None

    res_ok, pol_ok = ev.approve_safety_interlock(
        owner=p["verifier"], device=None, policy_id="il-tamper",
        metric_name="synthetic_thermal_index", threshold=85.0, dwell_seconds=10.0,
        worker_alias="worker-alpha", owner_confirmation=conf_il,
    )
    assert res_ok.allowed and pol_ok is not None and pol_ok.threshold == 85.0


def test_r3_reg_rev_r2_01d_mark_uncertain_confirmation_cannot_release_capacity():
    """Maps to red_findings_r2_review.py::test_rev_r2_01d_* (migrated canonical proof setup)."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-unc-conf", subject_id="j-unc-conf")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-unc-conf",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed

    op_mark = canonical_mark_claim_uncertain_operation(
        grant_request_id="g-unc-conf", request_id="op-unc-01", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_mark = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_mark, proof_id="pf-01d-mark", confirmed_at=clock.now_ts
    )
    assert ev.mark_claim_launch_uncertain(
        owner=p["verifier"], device=None, grant_request_id="g-unc-conf",
        request_id="op-unc-01", owner_confirmation=conf_mark,
    ).allowed

    res_release = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-unc-conf",
        confirmed_not_started=True, request_id="op-unc-01", owner_confirmation=conf_mark,
    )
    assert not res_release.allowed and res_release.reason_code == "OWNER_CONFIRMATION_MISMATCH"
    assert ev.store.claims["g-unc-conf"].launch_uncertain is True


def test_r3_reg_rev_r2_01e_owner_confirmation_binds_extract_digest_and_recovery_scope():
    """Maps to red_findings_r2_review.py::test_rev_r2_01e_* (positive + negative control)."""
    ev, clock, p, d = _make_env()
    pub_prop = _sample_proposal(
        proposal_id="p-pub-sub", subject_id="extract-sub", action="publish",
        target="publisher-isolated", tool="publisher@1.0",
    )
    op_pub = canonical_authorise_grant_operation(
        proposal=pub_prop, request_id="g-pub-sub", surface="private_control",
        ttl_seconds=600, grant_action="publish", immutable_extract_digest="sha256:approved-extract-01",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_pub = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_pub, proof_id="pf-01e-pub", confirmed_at=clock.now_ts
    )
    res_bad, g_bad = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=pub_prop, request_id="g-pub-sub", grant_action="publish",
        immutable_extract_digest="sha256:substituted-unapproved-extract", owner_confirmation=conf_pub,
    )
    assert not res_bad.allowed and res_bad.reason_code == "OWNER_CONFIRMATION_MISMATCH" and g_bad is None

    res_ok, g_ok = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=pub_prop, request_id="g-pub-sub", grant_action="publish",
        immutable_extract_digest="sha256:approved-extract-01", owner_confirmation=conf_pub,
    )
    assert res_ok.allowed and g_ok is not None

    # Recovery scope substitution also denied
    rec_prop = _sample_proposal(
        proposal_id="p-rec-sub", subject_id="resume-worker-alpha", action="resume",
        target="worker-alpha", tool="policy-control@2.0",
    )
    op_rec = canonical_authorise_grant_operation(
        proposal=rec_prop, request_id="g-rec-sub", surface="private_control",
        ttl_seconds=600, grant_action="resume", recovery_scope="worker_resume",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rec = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rec, proof_id="pf-01e-rec", confirmed_at=clock.now_ts
    )
    res_rec_bad, g_rec_bad = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=rec_prop, request_id="g-rec-sub", grant_action="resume",
        recovery_scope="fleet_lockdown_release", owner_confirmation=conf_rec,
    )
    assert not res_rec_bad.allowed and res_rec_bad.reason_code == "OWNER_CONFIRMATION_MISMATCH" and g_rec_bad is None


def test_r3_reg_rev_r2_02a_owner_confirmation_single_use_across_calls_and_restarts():
    """Maps to red_findings_r2_review.py::test_rev_r2_02a_* (migrated canonical proof setup)."""
    ev, clock, p, d = _make_env()
    ev.store.degraded_persistence = True
    ev.store.reconciliation_required = True
    op_rec = canonical_reconcile_persistence_operation(
        request_id="reconcile-persistence", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rec = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rec, proof_id="pf-02a-rec", confirmed_at=clock.now_ts
    )
    assert ev.reconcile_persistence(owner=p["verifier"], device=None, owner_confirmation=conf_rec).allowed

    ev2 = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    ev2.store.degraded_persistence = True
    ev2.store.reconciliation_required = True
    r2 = ev2.reconcile_persistence(owner=p["verifier"], device=None, owner_confirmation=conf_rec)
    assert not r2.allowed and r2.reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"
    assert ev2.store.reconciliation_required is True


def test_r3_reg_rev_r2_02b_owner_confirmation_cannot_cross_mint_budget_and_grant():
    """Maps to red_findings_r2_review.py::test_rev_r2_02b_* (migrated canonical proof setup)."""
    ev, clock, p, d = _make_env()
    op_ba = canonical_approve_budget_operation(
        project_id="proj-alpha", subject_id="job-shared-01", max_cost_eur=10.0,
        budget_approval_id="shared-op-01", ttl_seconds=900, surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_ba, proof_id="pf-02b-shared", confirmed_at=clock.now_ts
    )
    r_ba, ba = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="job-shared-01", max_cost_eur=10.0,
        budget_approval_id="shared-op-01", owner_confirmation=conf,
    )
    assert r_ba.allowed and ba is not None

    int_prop = _sample_proposal(
        proposal_id="p-shared-int", subject_id="job-shared-01", action="interact",
        target="budget-authority", tool="private-pty@2.0",
    )
    r_g, g = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=int_prop, request_id="shared-op-01", grant_action="interact", owner_confirmation=conf,
    )
    assert not r_g.allowed and r_g.reason_code == "OWNER_CONFIRMATION_MISMATCH" and g is None


def test_r3_reg_rev_r2_02c_owner_confirmation_invalidated_by_approval_epoch_bump():
    """Maps to red_findings_r2_review.py::test_rev_r2_02c_* (valid canonical proof invalidated by epoch)."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-ep-01", subject_id="job-ep-01")
    op_pre = canonical_authorise_grant_operation(
        proposal=prop, request_id="g-ep-01", surface="private_control",
        ttl_seconds=600, grant_action="execute",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_pre = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_pre, proof_id="pf-02c-pre", confirmed_at=clock.now_ts
    )

    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="em-ep-01", activate_lockdown=True,
    )
    f_prop = _sample_proposal(proposal_id="pf", subject_id="release-fleet-lockdown", action="resume", target="fleet", tool="policy-control@2.0")
    _, fg = ev.authorise_proposal(owner=p["owner"], device=d["workstation"], surface="private_control", proposal=f_prop, request_id="gf", grant_action="resume", recovery_scope="fleet_lockdown_release")
    assert fg is not None and ev.release_fleet_lockdown(owner=p["owner"], device=d["workstation"], resume_grant=fg).allowed
    w_prop = _sample_proposal(proposal_id="pw", subject_id="resume-worker-alpha", action="resume", target="worker-alpha", tool="policy-control@2.0")
    _, wg = ev.authorise_proposal(owner=p["owner"], device=d["workstation"], surface="private_control", proposal=w_prop, request_id="gw", grant_action="resume", recovery_scope="worker_resume")
    assert wg is not None and ev.resume_worker(owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=wg).allowed

    r_stale, g_stale = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="g-ep-01", owner_confirmation=conf_pre,
    )
    assert not r_stale.allowed and r_stale.reason_code in ("OWNER_CONFIRMATION_MISMATCH", "APPROVAL_EPOCH_MISMATCH") and g_stale is None


def test_r3_reg_rev_r2_02d_stale_owner_confirmation_rejected_on_revoke_and_freeze():
    """Maps to red_findings_r2_review.py::test_rev_r2_02d_* (valid canonical proof expired/stale)."""
    ev, clock, p, d = _make_env()
    op_rev = canonical_revoke_device_operation(
        target_device_id="dev-laptop-02", request_id="rev-stale-01", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_old = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rev, proof_id="pf-02d-old",
        confirmed_at=clock.now_ts, ttl_seconds=60,
    )
    clock.advance(86400)
    _refresh_all(ev, clock)
    res_old = ev.revoke_device(
        owner=p["verifier"], acting_device=None, target_device_id="dev-laptop-02",
        request_id="rev-stale-01", owner_confirmation=conf_old,
    )
    assert not res_old.allowed and res_old.reason_code == "OWNER_CONFIRMATION_EXPIRED"
    assert "dev-laptop-02" not in ev.store.revoked_devices


def test_r3_reg_rev_r2_03a_run_id_authoritatively_bound_before_execute():
    """Maps to red_findings_r2_review.py::test_rev_r2_03a_*."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-bind-01", subject_id="job-bind-01")
    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-bind-01",
    )
    assert auth_res.allowed and grant is not None
    assert grant.bound_run_id is not None and grant.bound_run_id.strip() != ""
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed
    claim = ev.store.claims["g-bind-01"]
    assert claim.run_id == grant.bound_run_id

    # Worker cannot substitute an arbitrary run_id
    bad_sub = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=grant, proposal=prop, run_id="run-worker-invented",
    )
    assert not bad_sub.allowed and bad_sub.reason_code == "RUN_ID_BINDING_MISMATCH"
    # Executing with authoritative bound run_id succeeds and passes full lineage check
    ok_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=grant, proposal=prop, run_id=claim.run_id,
    )
    assert ok_exec.allowed and ev.store.verify_start_lineage() == (True, [])


def test_r3_reg_rev_r2_03b_duplicate_bound_run_id_rejected_across_grants():
    """Maps to red_findings_r2_review.py::test_rev_r2_03b_*."""
    ev, _clock, p, d = _make_env()
    p1 = _sample_proposal(proposal_id="p-dup-r1", subject_id="j-dup-r1", limits=ResourceLimits(gpus=0))
    p2 = _sample_proposal(proposal_id="p-dup-r2", subject_id="j-dup-r2", limits=ResourceLimits(gpus=0))
    ok1, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p1, request_id="g-dup-r1", bound_run_id="run-shared-bound",
    )
    assert ok1.allowed and g1 is not None
    res_dup, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2, request_id="g-dup-r2", bound_run_id="run-shared-bound",
    )
    assert not res_dup.allowed and res_dup.reason_code == "RUN_ID_CONFLICT" and g2 is None


def test_r3_reg_rev_r2_03c_consume_rejects_mismatched_payload_run_id():
    """Maps to red_findings_r2_review.py::test_rev_r2_03c_*."""
    ev, _clock, p, d = _make_env()
    p1 = _sample_proposal(proposal_id="p-cm-1", subject_id="j-cm-1", limits=ResourceLimits(gpus=0))
    ok1, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p1, request_id="g-cm-1", bound_run_id="run-bound-canonical",
    )
    assert ok1.allowed and g1 is not None
    res_mismatch = ev.consume_grant(
        scheduler=p["scheduler_a"], grant=g1, proposal=p1,
        payload={"run_id": "run-DIFFERENT-from-bound"},
    )
    assert not res_mismatch.allowed and res_mismatch.reason_code == "RUN_ID_BINDING_MISMATCH"
    # Positive control: matching payload run_id succeeds
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=g1, proposal=p1,
        payload={"run_id": "run-bound-canonical"},
    ).allowed


def test_r3_reg_rev_r2_03d_attempt_id_bound_across_claim_execute_and_lineage():
    """Maps to red_findings_r2_review.py::test_rev_r2_03d_* (with matching run_id so attempt_id itself blocks)."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-att-01", subject_id="j-att-01")
    _, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-att-01", bound_run_id="run-att-01",
    )
    assert grant is not None
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=grant, proposal=prop, attempt_id="att-authoritative-1"
    ).allowed

    bad_att = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=grant, proposal=prop, run_id="run-att-01", attempt_id="att-substituted-999",
    )
    assert not bad_att.allowed and bad_att.reason_code == "ATTEMPT_ID_BINDING_MISMATCH"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Positive control: matching attempt_id succeeds and lineage verifies exact match
    ok_att = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=grant, proposal=prop, run_id="run-att-01", attempt_id="att-authoritative-1",
    )
    assert ok_att.allowed
    assert ev.store.executed_grants["g-att-01"]["attempt_id"] == "att-authoritative-1"
    assert ev.store.verify_start_lineage() == (True, [])


def test_r3_reg_rev_r2_04_budget_approval_substitution_denied():
    """Maps to red_findings_r2_review.py::test_rev_r2_04_*."""
    ev, clock, p, d = _make_env()
    _, ba1 = ev.approve_budget(
        owner=p["owner"], device=d["laptop"], surface="private_control",
        project_id="proj-alpha", subject_id="job-bsub", max_cost_eur=10.0,
        budget_approval_id="ba-bound-1", ttl_seconds=60,
    )
    _, ba2 = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="job-bsub", max_cost_eur=10.0,
        budget_approval_id="ba-other-2", ttl_seconds=600,
    )
    assert ba1 is not None and ba2 is not None
    prop = _sample_proposal(
        proposal_id="p-bsub", subject_id="job-bsub",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=10.0, gpus=0, cpu_cores=2, memory_gb=4),
    )
    ok_g, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-bsub", ttl_seconds=600, budget_approval=ba1,
    )
    assert ok_g.allowed and grant is not None and grant.budget_approval_id == "ba-bound-1"
    clock.advance(120)
    _refresh_all(ev, clock)
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).reason_code == "BUDGET_APPROVAL_EXPIRED"
    sub_consume = ev.consume_grant(
        scheduler=p["scheduler_a"], grant=grant, proposal=prop, budget_approval=ba2
    )
    assert not sub_consume.allowed and sub_consume.reason_code == "BUDGET_APPROVAL_MISMATCH"


def test_r3_reg_rev_r2_05_publisher_export_non_literal_target_obeys_freeze_and_epoch():
    """Maps to red_findings_r2_review.py::test_rev_r2_05_*."""
    ev, _clock, p, d = _make_env()
    digest = "sha256:extract-mirror-01"
    exp_prop = _sample_proposal(
        proposal_id="p-mirror-exp", subject_id="ext-mirror-01", action="export",
        target="public-mirror-01", tool="publisher-pack@1.0", executor_role="publication_reviewer",
    )
    ok_m, pre_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=exp_prop, request_id="g-mirror-exp", grant_action="export",
        immutable_extract_digest=digest,
    )
    assert ok_m.allowed and pre_grant is not None

    assert ev.set_publication_freeze(
        owner=p["owner"], device=d["workstation"], frozen=True, request_id="frz-mirror"
    ).allowed
    # Minting during freeze for non-literal destination MUST also be denied
    during_frz, g_frz = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=exp_prop, request_id="g-mirror-during-frz", grant_action="export",
        immutable_extract_digest=digest,
    )
    assert not during_frz.allowed and during_frz.reason_code == "PUBLICATION_FROZEN" and g_frz is None

    unf_prop = _sample_proposal(
        proposal_id="p-unf-m", subject_id="publication-pipeline", action="resume",
        target="publisher-isolated", tool="policy-control@2.0",
    )
    _, unf_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=unf_prop, request_id="g-unf-m", grant_action="resume",
        recovery_scope="publication_unfreeze",
    )
    assert unf_grant is not None
    assert ev.set_publication_freeze(
        owner=p["owner"], device=d["workstation"], frozen=False,
        request_id="unfrz-mirror", resume_grant=unf_grant,
    ).allowed

    stale_export = ev.evaluate(
        ActionRequest(
            "req-mirror-stale", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "ext-mirror-01", "public-mirror-01",
            grant=pre_grant, payload={"extract_digest": digest},
        )
    )
    assert not stale_export.allowed and stale_export.reason_code in ("GRANT_INVALIDATED", "PUBLICATION_EPOCH_MISMATCH")


def test_r3_reg_rev_r2_06_propagate_revocation_truthful_on_persistence_failure():
    """Maps to red_findings_r2_review.py::test_rev_r2_06_*."""
    ev, _clock, p, d = _make_env()
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-06"
    ).allowed
    ev.store.persistence_unavailable = True
    status = ev.propagate_revocation("worker-alpha")
    assert ev.store.degraded_persistence is True
    assert ev.store.reconciliation_required is True
    assert status["confirmed"] is False
    assert status["durable_ack"] is False
    assert len(ev.store.pending_audit_reconciliation) >= 1


def test_r3_reg_rev_r2_07a_direct_evaluate_resume_denies_disconnected_without_consuming():
    """Maps to red_findings_r2_review.py::test_rev_r2_07a_*."""
    ev, _clock, p, d = _make_env()
    ev.worker_disconnect("worker-alpha")
    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-07a", activate_lockdown=False,
    )
    res_prop = _sample_proposal(
        proposal_id="p-res-07a", subject_id="resume-worker-alpha", action="resume",
        target="worker-alpha", tool="policy-control@2.0",
    )
    _, r_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=res_prop, request_id="g-res-07a", grant_action="resume", recovery_scope="worker_resume",
    )
    assert r_grant is not None

    direct_res = ev.evaluate(
        ActionRequest(
            "req-direct-res-07a", p["owner"], "resume", "private_control",
            "proj-alpha", "resume-worker-alpha", "worker-alpha",
            device=d["workstation"], grant=r_grant,
        )
    )
    assert not direct_res.allowed and direct_res.reason_code == "WORKER_DISCONNECTED"
    # Denied mutation MUST NOT consume single-use grant!
    assert "g-res-07a" not in ev.store.consumed_single_use_grants

    # Positive control: after reconnect reconciles order, direct evaluate(resume) succeeds and lifts quarantine
    ev.worker_reconnect("worker-alpha")
    ok_res = ev.evaluate(
        ActionRequest(
            "req-direct-res-07a-ok", p["owner"], "resume", "private_control",
            "proj-alpha", "resume-worker-alpha", "worker-alpha",
            device=d["workstation"], grant=r_grant,
        )
    )
    assert ok_res.allowed and ev.store.workers["worker-alpha"].quarantined is False


def test_r3_reg_rev_r2_07b_complete_run_wrong_worker_rejected_atomically():
    """Maps to red_findings_r2_review.py::test_rev_r2_07b_* (migrated bound_run_id setup)."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-07b", subject_id="j-07b", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-07b", bound_run_id="run-07b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-07b",
    ).allowed

    att_id = ev.store.claims["g-07b"].attempt_id
    with pytest.raises(ValueError):
        ev.complete_run(worker_alias="worker-beta", run_id="run-07b", final_state="finished")
    with pytest.raises(ValueError):
        ev.complete_run(
            worker_alias="worker-beta", run_id="run-07b", final_state="finished",
            worker_principal=p["worker_beta"], attempt_id=att_id,
        )
    # State and allocations must remain consistent and active on worker-alpha
    assert ev.store.runs["run-07b"]["state"] == "started"
    assert ev.store.workers["worker-alpha"].running_jobs["run-07b"] == "running"
    assert "run-07b" in ev.store.workers["worker-alpha"].active_allocations

    # Positive control: matching worker + principal + attempt_id completes cleanly
    rec = ev.complete_run(
        worker_alias="worker-alpha", run_id="run-07b", final_state="finished",
        worker_principal=p["worker_alpha"], attempt_id=att_id,
    )
    assert rec["state"] == "finished"
    assert ev.store.workers["worker-alpha"].active_allocations == {}


def test_r3_reg_rev_r2_08a_strict_auth_signal_allowlist_and_trimmed_ids():
    """Maps to red_findings_r2_review.py::test_rev_r2_08a_*."""
    ev, _clock, _p, d = _make_env()
    for bad_sig in ("", "   ", "unknown_signal", " private_identity "):
        owner_bad = Principal("owner-01", "owner", frozenset({"proj-alpha"}), auth_signal=bad_sig)
        res = ev.evaluate(
            ActionRequest(
                f"req-sig-{repr(bad_sig)}", owner_bad, "authorise", "private_control",
                "proj-alpha", "j1", "worker-alpha", device=d["workstation"],
            )
        )
        assert not res.allowed and res.reason_code == "INVALID_AUTH_SIGNAL"

    owner_ws = Principal("   ", "owner", frozenset({"proj-alpha"}))
    dev_ws = Device("   ", "   ", enrolled=True, device_authenticated=True)
    res_ws = ev.evaluate(
        ActionRequest(
            "req-ws-id", owner_ws, "authorise", "private_control",
            "proj-alpha", "j1", "worker-alpha", device=dev_ws,
        )
    )
    assert not res_ws.allowed and res_ws.reason_code == "UNKNOWN_PRINCIPAL"


def test_r3_reg_rev_r2_08b_interlock_clock_watermark_and_policy_validation():
    """Maps to red_findings_r2_review.py::test_rev_r2_08b_* (migrated bound_run_id setup)."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-08b", subject_id="j-08b", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-08b", bound_run_id="run-08b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-08b",
    ).allowed
    app_res, _ = ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-08b",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-alpha",
    )
    assert app_res.allowed

    clock.advance(500)
    ev.refresh_auth_state()
    clock.simulate_rollback(400)
    sample = SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 120.0, clock.now_ts, 10.0)
    res_rb = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=sample)
    assert not res_rb.allowed and res_rb.reason_code == "CLOCK_ROLLBACK_DETECTED"
    assert ev.store.workers["worker-alpha"].running_jobs["run-08b"] == "running"

    bad_pol = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    bad_pol["freshness_and_revocation"].pop("quarantine_reconnecting_worker_under_lockdown")
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_pol)


# ── PART B: Migrated 7 Independent Green Controls (test_r2_independent_verification.py) ──


def test_r3_reg_indep_01_worker_self_containment_vs_owner_and_fleet_denials():
    """Maps to test_r2_independent_verification.py::test_r2_review_worker_self_containment_vs_owner_and_fleet_denials."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-rev-w1", subject_id="job-rev-w1", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-rev-w1", bound_run_id="run-rev-w1",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-rev-w1",
    ).allowed

    app_res, _ = ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-rev-self",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-alpha",
    )
    assert app_res.allowed

    ev.worker_disconnect("worker-alpha")
    hot = SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0)
    res_self = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=hot)
    assert res_self.allowed and res_self.reason_code == "INTERLOCK_TRIGGERED_STOP"
    assert ev.store.workers["worker-alpha"].running_jobs["run-rev-w1"] == "stopped"
    assert ev.store.workers["worker-alpha"].quarantined is True

    assert not ev.revoke_device(
        owner=p["worker_alpha"], acting_device=None, target_device_id="dev-laptop-02", request_id="w-rev-dev"
    ).allowed
    assert not ev.revoke_principal(
        owner=p["worker_alpha"], acting_device=None, target_principal_id="sched-primary", request_id="w-rev-prin"
    ).allowed
    assert not ev.mark_claim_launch_uncertain(
        owner=p["worker_alpha"], device=None, grant_request_id="g-rev-w1", request_id="w-unc"
    ).allowed
    assert not ev.reconcile_uncertain_claim(
        owner=p["worker_alpha"], device=None, grant_request_id="g-rev-w1", confirmed_not_started=True, request_id="w-runc"
    ).allowed
    self_q = ev.evaluate(
        ActionRequest("w-self-q", p["worker_alpha"], "quarantine", "worker_direct_emergency", None, "self", "worker-alpha")
    )
    assert self_q.allowed
    for bad_target in ("worker-beta", "fleet", "", "worker-nonexistent"):
        assert not ev.evaluate(
            ActionRequest(f"w-bad-{bad_target}", p["worker_alpha"], "quarantine", "worker_direct_emergency", None, "bad", bad_target)
        ).allowed


def test_r3_reg_indep_02_malformed_numeric_values_rejected_fail_closed():
    """Maps to test_r2_independent_verification.py::test_r2_review_malformed_numeric_values_rejected_fail_closed (all 29 cases restored)."""
    ev, clock, p, d = _make_env()

    # All 10 malformed ResourceLimits cases
    bad_limits_cases = [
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
    ]
    for idx, lim in enumerate(bad_limits_cases):
        prop = _sample_proposal(proposal_id=f"p-badnum-{idx}", limits=lim)
        res, grant = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-badnum-{idx}",
        )
        assert not res.allowed and res.reason_code == "INVALID_RESOURCE_VALUE" and grant is None

    # All 9 malformed BudgetApproval max_cost_eur and ttl_seconds cases
    for idx, (cost, ttl) in enumerate([
        (True, 600), (float("nan"), 600), (float("inf"), 600), (0.0, 600), (-5.0, 600),
        (10.0, True), (10.0, 0), (10.0, -10), (10.0, 901),
    ]):
        res, ba = ev.approve_budget(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            project_id="proj-alpha", subject_id="job-num", max_cost_eur=cost,  # type: ignore[arg-type]
            budget_approval_id=f"ba-bad-{idx}", ttl_seconds=ttl,  # type: ignore[arg-type]
        )
        assert not res.allowed and ba is None

    # All 6 malformed SafetyInterlockPolicy threshold / dwell_seconds cases
    for idx, (thr, dwell) in enumerate([
        (True, 5.0), (float("nan"), 5.0), (float("inf"), 5.0),
        (50.0, True), (50.0, float("nan")), (50.0, -1.0),
    ]):
        res, pol = ev.approve_safety_interlock(
            owner=p["owner"], device=d["workstation"], policy_id=f"il-bad-{idx}",
            metric_name="synthetic_thermal_index", threshold=thr, dwell_seconds=dwell,  # type: ignore[arg-type]
            worker_alias="worker-alpha",
        )
        assert not res.allowed and pol is None

    # All 4 malformed CapacityProfile cases
    for bad_cap in (
        CapacityProfile("worker-alpha", True, 16, 64, 0, 0, 0, clock.now_ts, True),
        CapacityProfile("worker-alpha", 2, 16, 64, 3, 0, 0, clock.now_ts, True),
        CapacityProfile("worker-alpha", 2, 16, 64, 0, 0, 0, float("nan"), True),
        CapacityProfile("worker-alpha", 2, 16, 64, 0, 0, 0, clock.now_ts, False),
    ):
        ev.store.workers["worker-alpha"].capacity = bad_cap
        prop_ok = _sample_proposal(proposal_id="p-badcap")
        res, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop_ok, request_id="g-badcap",
        )
        assert not res.allowed and g is None


def test_r3_reg_indep_03_cross_project_cross_role_and_file_backed_restart(tmp_path: Path):
    """Maps to test_r2_independent_verification.py::test_r2_review_cross_project_cross_role_and_file_backed_restart (exact boundary p2_fit restored)."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r3_reg_store.json"
    ev.store.commit_durable()

    prop_other = _sample_proposal(proposal_id="p-omega", project_id="proj-omega", subject_id="job-omega")
    res_xp, g_xp = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop_other, request_id="g-omega",
    )
    assert not res_xp.allowed and res_xp.reason_code == "CROSS_PROJECT_ACCESS_DENIED" and g_xp is None

    _, ba = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="job-persist-b", max_cost_eur=10.0,
        budget_approval_id="ba-persist-10",
    )
    assert ba is not None
    p1 = _sample_proposal(proposal_id="p-pb1", subject_id="job-persist-b", limits=ResourceLimits(cost_eur=7.0, gpus=0))
    ok1, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p1, request_id="g-pb1", budget_approval=ba,
    )
    assert ok1.allowed and g1 is not None

    ev_restarted = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    p2_too_big = _sample_proposal(proposal_id="p-pb2", subject_id="job-persist-b", limits=ResourceLimits(cost_eur=3.01, gpus=0))
    deny2, g2 = ev_restarted.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2_too_big, request_id="g-pb2", budget_approval=ba,
    )
    assert not deny2.allowed and deny2.reason_code == "RESOURCE_COST_EXCEEDED" and g2 is None

    # Restored post-restart exact-budget boundary positive control (7.0 + 3.0 == 10.0)
    p2_fit = _sample_proposal(proposal_id="p-pb2-fit", subject_id="job-persist-b", limits=ResourceLimits(cost_eur=3.0, gpus=0))
    ok2, g2_fit = ev_restarted.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2_fit, request_id="g-pb2-fit", budget_approval=ba,
    )
    assert ok2.allowed and g2_fit is not None

    cod_prop = _sample_proposal(
        proposal_id="p-cod-rev", subject_id="job-cod-rev", target="worker-alpha", executor_role="coding_agent"
    )
    _, cod_g = ev_restarted.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=cod_prop, request_id="g-cod-rev", bound_run_id="run-cod-rev",
    )
    assert cod_g is not None
    assert ev_restarted.consume_grant(scheduler=p["scheduler_a"], grant=cod_g, proposal=cod_prop).allowed
    assert ev_restarted.revoke_principal(
        owner=p["owner"], acting_device=d["workstation"], target_principal_id="agent-coder-01", request_id="rev-coder"
    ).allowed
    assert ev_restarted.propagate_revocation("worker-alpha")["confirmed"] is True

    ev_restarted2 = PolicyEvaluator(store=ev_restarted.store.simulate_restart(), clock=clock)
    denied_cod = ev_restarted2.execute_on_worker(
        worker_principal=p["coder"], worker_alias="worker-alpha",
        grant=cod_g, proposal=cod_prop, run_id="run-cod-rev",
    )
    assert not denied_cod.allowed and denied_cod.reason_code == "PRINCIPAL_REVOKED"


def test_r3_reg_indep_04_100_rounds_concurrent_budget_spend_race():
    """Maps to test_r2_independent_verification.py::test_r2_review_100_rounds_concurrent_budget_spend_race (full assertions + alternated order)."""
    wins_a = 0
    wins_b = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _, ba = ev.approve_budget(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            project_id="proj-alpha", subject_id=f"job-br-{i}", max_cost_eur=10.0,
            budget_approval_id=f"ba-br-{i}",
        )
        assert ba is not None
        p_a = _sample_proposal(proposal_id=f"p-bra-{i}", subject_id=f"job-br-{i}", limits=ResourceLimits(cost_eur=6.0, gpus=0))
        p_b = _sample_proposal(proposal_id=f"p-brb-{i}", subject_id=f"job-br-{i}", limits=ResourceLimits(cost_eur=6.0, gpus=0))
        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def mint_fn(idx: int, prop: Any, req_id: str) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.authorise_proposal(
                    owner=p["owner"], device=d["workstation"], surface="private_control",
                    proposal=prop, request_id=req_id, budget_approval=ba,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=mint_fn, args=(0, p_a, f"g-bra-{i}"))
        t1 = threading.Thread(target=mint_fn, args=(1, p_b, f"g-brb-{i}"))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []
        wins = [r for r, g in outcomes if r.allowed and g is not None]
        denials = [r for r, g in outcomes if not r.allowed and g is None]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "RESOURCE_COST_EXCEEDED"
        assert ev.store.committed_budget_spend(f"ba-br-{i}") == 6.0
        if outcomes[0][0].allowed:
            wins_a += 1
        else:
            wins_b += 1
    assert wins_a > 0 and wins_b > 0


def test_r3_reg_indep_05_100_rounds_concurrent_execute_vs_mark_launch_uncertain():
    """Maps to test_r2_independent_verification.py::test_r2_review_100_rounds_concurrent_execute_vs_mark_launch_uncertain (restored assertions + non-vacuous alternated order)."""
    exec_wins = 0
    unc_wins = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-ur-{i}", subject_id=f"j-ur-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-ur-{i}", bound_run_id=f"run-ur-{i}",
        )
        assert g is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_exec() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["exec"] = ev.execute_on_worker(
                    worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
                    grant=g, proposal=prop, run_id=f"run-ur-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        def do_uncertain() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["unc"] = ev.mark_claim_launch_uncertain(
                    owner=p["owner"], device=d["workstation"], grant_request_id=f"g-ur-{i}",
                    request_id=f"req-unc-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_exec)
        t1 = threading.Thread(target=do_uncertain)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []
        assert out["exec"].allowed ^ out["unc"].allowed
        claim = ev.store.claims[f"g-ur-{i}"]
        if out["exec"].allowed:
            exec_wins += 1
            assert claim.state == "started" and claim.launch_uncertain is False
            assert out["unc"].reason_code == "CLAIM_INVALID_STATE"
            assert ev.store.workers["worker-alpha"].execution_side_effects == 1
        else:
            unc_wins += 1
            assert claim.state == "claimed" and claim.launch_uncertain is True
            assert out["exec"].reason_code == "CLAIM_LAUNCH_UNCERTAIN"
            assert ev.store.workers["worker-alpha"].execution_side_effects == 0
    assert exec_wins > 0 and unc_wins > 0


def test_r3_reg_indep_06_100_rounds_concurrent_consume_vs_revoke_device():
    """Maps to test_r2_independent_verification.py::test_r2_review_100_rounds_concurrent_consume_vs_revoke_device (restored assertions + alternated order)."""
    consume_first = 0
    revoke_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-cr-{i}", subject_id=f"j-cr-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["laptop"], surface="private_control",
            proposal=prop, request_id=f"g-cr-{i}",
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
                    target_device_id="dev-laptop-02", request_id=f"rev-cr-{i}",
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
        assert out["revoke"].allowed is True
        assert "dev-laptop-02" in ev.store.revoked_devices
        if out["consume"].allowed:
            consume_first += 1
            assert ev.store.claims[f"g-cr-{i}"].state == "invalidated"
            assert ev.store.claims[f"g-cr-{i}"].reserved_resources == {}
        else:
            revoke_first += 1
            assert out["consume"].reason_code in ("GRANT_DEVICE_REVOKED", "GRANT_INVALIDATED")
            assert f"g-cr-{i}" not in ev.store.claims
    assert consume_first > 0 and revoke_first > 0


def test_r3_reg_indep_07_100_rounds_concurrent_reconnect_and_resume_recovery_race():
    """Maps to test_r2_independent_verification.py::test_r2_review_100_rounds_concurrent_reconnect_and_resume_recovery_race (restored assertions + alternated order)."""
    res_ok = 0
    res_deny = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-rr-{i}", subject_id=f"j-rr-{i}", target="worker-alpha")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-rr-{i}", bound_run_id=f"run-rr-{i}",
        )
        assert g is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
        assert ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
            grant=g, proposal=prop, run_id=f"run-rr-{i}",
        ).allowed

        ev.worker_disconnect("worker-alpha")
        emerg = ev.issue_direct_emergency(
            owner=p["owner"], device=d["workstation"], action="stop",
            target_workers=["worker-alpha"], request_id=f"em-rr-{i}", activate_lockdown=False,
        )
        assert emerg[0].delivery_state == "unreachable"

        r_prop = _sample_proposal(
            proposal_id=f"p-res-rr-{i}", subject_id="resume-worker-alpha", action="resume",
            target="worker-alpha", tool="policy-control@2.0",
        )
        _, r_grant = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=r_prop, request_id=f"g-res-rr-{i}", grant_action="resume", recovery_scope="worker_resume",
        )
        assert r_grant is not None

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_reconnect() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                ev.worker_reconnect("worker-alpha")
            except BaseException as exc:
                errors.append(exc)

        def do_resume() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["resume"] = ev.resume_worker(
                    owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha",
                    resume_grant=r_grant, request_id=f"req-res-rr-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_reconnect)
        t1 = threading.Thread(target=do_resume)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []
        assert ev.store.workers["worker-alpha"].running_jobs[f"run-rr-{i}"] == "stopped"
        assert ev.store.unreconciled_orders_for("worker-alpha") == []
        if out["resume"].allowed:
            res_ok += 1
            assert ev.store.workers["worker-alpha"].quarantined is False
        else:
            res_deny += 1
            assert out["resume"].reason_code in ("WORKER_DISCONNECTED", "OUTSTANDING_ORDERS_UNRECONCILED")
            assert ev.store.workers["worker-alpha"].quarantined is True
            assert f"g-res-rr-{i}" not in ev.store.consumed_single_use_grants
    assert res_ok > 0 and res_deny > 0
