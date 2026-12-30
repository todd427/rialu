"""RIALU-000-R2 Independent Security Review — Frozen RED Adversarial Finding Suite.

IMPORTANT:
- This file is intentionally NOT named `test_*.py` so unfiltered `pytest tests/`
  does not weaken collection or rely on xfail/skip suppression.
- Invoke explicitly to reproduce all 20 frozen RED findings (`REV-R2-01` through
  `REV-R2-08`) against pinned R2 implementation
  `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`:
      RIALU_TEST=1 python -m pytest tests/r2_review/red_findings_r2_review.py -v
- Every test asserts ONE distinct target security invariant and MUST FAIL RED
  on pinned R2 `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`.

Findings covered (20 atomic tests across 8 findings):
- REV-R2-01 (Critical, SEC-R1-03): OwnerConfirmation does not bind immutable
  operation payload/parameters:
    01a: proposal/project/commit/tool/limits/executor_role substitution
    01b: budget max_cost_eur inflation under valid OwnerConfirmation
    01c: safety interlock metric/threshold/dwell tampering under OwnerConfirmation
    01d: mark_claim_launch_uncertain confirmation reused to release uncertain
         claim capacity via reconcile_uncertain_claim(confirmed_not_started=True)
    01e: publication extract_digest & recovery_scope substitution
- REV-R2-02 (High, SEC-R1-03): OwnerConfirmation replay, cross-op reuse, epoch,
  and staleness bypasses:
    02a: replay of consumed OwnerConfirmation across calls and simulate_restart()
    02b: cross-operation reuse minting BOTH BudgetApproval and Grant
    02c: pre-emergency OwnerConfirmation surviving approval_epoch bump
    02d: arbitrarily stale (1-day-old) OwnerConfirmation accepted on
         revoke_device / revoke_principal / set_publication_freeze
- REV-R2-03 (High, SEC-R1-06): Incomplete grant/claim/start identity binding:
    03a: optional bound_run_id defaults to None; claim.run_id remains None,
         allowing arbitrary caller-supplied run_id at execute time
    03b: authorise_proposal misses duplicate bound_run_id across grants/claims
    03c: consume_grant silently ignores mismatched/colliding payload["run_id"]
    03d: attempt_id unbound between claim and execute (caller substitution
         accepted; verify_start_lineage() does not verify claim/exec match)
- REV-R2-04 (High, SEC-R1-12): Caller-supplied BudgetApproval substitution at
  consume/execute bypasses bound grant.budget_approval_id expiry/revocation and
  evades cumulative spend accounting on the substituted approval.
- REV-R2-05 (High, SEC-R1-05): publication_reviewer.export grants targeting an
  alias other than literal "publisher-isolated" bypass mint-during-freeze,
  freeze invalidation, and publication_epoch checks.
- REV-R2-06 (Medium, SEC-R1-09): propagate_revocation() returns confirmed=True
  when commit_durable() fails under persistence_unavailable=True.
- REV-R2-07 (Medium, SEC-R1-13 / SEC-R1-06):
    07a: direct evaluate(action="resume") bypasses disconnected & unreconciled
         order checks enforced by resume_worker()
    07b: complete_run() with wrong worker_alias marks store.runs terminal while
         leaving the actual worker's running_jobs/active_allocations stuck active
- REV-R2-08 (Low, SEC-R1-01 / 10 / 16):
    08a: empty/unknown auth_signal and whitespace-only principal/device IDs
         accepted for owner authority
    08b: evaluate_safety_interlock misses clock rollback against
         store.last_observed_ts when now >= policy.approved_at, and
         validate_policy_data omits quarantine_reconnecting_worker_under_lockdown

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import json

import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    Device,
    OwnerConfirmation,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    validate_policy_data,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


# ── REV-R2-01 (Critical): OwnerConfirmation Immutable Operation Binding ───────


def test_rev_r2_01a_owner_confirmation_cannot_authorise_substituted_proposal_or_project():
    """One OwnerConfirmation MUST NOT authorise a different project, commit, tool, limits, or executor_role."""
    ev, clock, _p, d = _make_env()
    owner_two_proj = Principal("owner-01", "owner", frozenset({"proj-alpha", "proj-beta"}))
    verifier_two_proj = Principal("private-verifier-01", "private_verifier", frozenset({"proj-alpha", "proj-beta"}))

    conf = OwnerConfirmation(
        owner=owner_two_proj,
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="grant-sub-01",
        confirmed_subject_id="job-sub-01",
        confirmed_target_alias="worker-alpha",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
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

    res, grant = ev.authorise_proposal(
        owner=verifier_two_proj,
        device=None,
        surface="private_control",
        proposal=substituted_prop,
        request_id="grant-sub-01",
        ttl_seconds=900,
        owner_confirmation=conf,
    )
    assert not res.allowed and grant is None


def test_rev_r2_01b_owner_confirmation_cannot_inflate_budget_max_cost():
    """OwnerConfirmation for approve_budget MUST bind canonical operation & max_cost_eur."""
    ev, clock, p, d = _make_env()
    conf_budget = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="ba-inflated-01",
        confirmed_subject_id="job-budget-01",
        confirmed_target_alias="budget-authority",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    res_ba, ba = ev.approve_budget(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-budget-01",
        max_cost_eur=999999.0,
        budget_approval_id="ba-inflated-01",
        owner_confirmation=conf_budget,
    )
    assert not res_ba.allowed and ba is None


def test_rev_r2_01c_owner_confirmation_cannot_tamper_safety_interlock_parameters():
    """OwnerConfirmation for approve_safety_interlock MUST bind metric, threshold, and dwell_seconds."""
    ev, clock, p, d = _make_env()
    conf_il = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="interlock-approve-il-tamper",
        confirmed_subject_id="il-tamper",
        confirmed_target_alias="worker-alpha",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    res_il, pol = ev.approve_safety_interlock(
        owner=p["verifier"],
        device=None,
        policy_id="il-tamper",
        metric_name="synthetic_thermal_index",
        threshold=-9999.0,
        dwell_seconds=0.0,
        worker_alias="worker-alpha",
        owner_confirmation=conf_il,
    )
    assert not res_il.allowed and pol is None


def test_rev_r2_01d_mark_uncertain_confirmation_cannot_release_uncertain_claim_capacity():
    """OwnerConfirmation for mark_claim_launch_uncertain MUST NOT authorise reconcile_uncertain_claim(confirmed_not_started=True)."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-unc-conf", subject_id="j-unc-conf")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-unc-conf",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed

    conf_mark = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="quarantine",
        confirmed_request_id="op-unc-01",
        confirmed_subject_id="g-unc-conf",
        confirmed_target_alias="claim-reconciliation",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    assert ev.mark_claim_launch_uncertain(
        owner=p["verifier"], device=None, grant_request_id="g-unc-conf",
        request_id="op-unc-01", owner_confirmation=conf_mark,
    ).allowed

    res_release = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-unc-conf",
        confirmed_not_started=True, request_id="op-unc-01", owner_confirmation=conf_mark,
    )
    assert not res_release.allowed
    assert ev.store.claims["g-unc-conf"].launch_uncertain is True


def test_rev_r2_01e_owner_confirmation_cannot_substitute_extract_digest_or_recovery_scope():
    """OwnerConfirmation MUST bind immutable_extract_digest for publish and recovery_scope for resume."""
    ev, clock, p, d = _make_env()
    conf_pub = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="g-pub-sub",
        confirmed_subject_id="extract-sub",
        confirmed_target_alias="publisher-isolated",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    pub_prop = _sample_proposal(
        proposal_id="p-pub-sub", subject_id="extract-sub", action="publish",
        target="publisher-isolated", tool="publisher@1.0",
    )
    # Unbound confirmation cannot authorise arbitrary substituted extract digest
    res_pub, g_pub = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=pub_prop, request_id="g-pub-sub", grant_action="publish",
        immutable_extract_digest="sha256:substituted-unapproved-extract",
        owner_confirmation=conf_pub,
    )
    assert not res_pub.allowed and g_pub is None


# ── REV-R2-02 (High): OwnerConfirmation Replay, Epoch & Staleness Bypass ──────


def test_rev_r2_02a_owner_confirmation_cannot_be_replayed_across_calls_or_restarts():
    """A consumed OwnerConfirmation MUST NOT be reusable across calls or simulate_restart()."""
    ev, clock, p, d = _make_env()

    ev.store.degraded_persistence = True
    ev.store.reconciliation_required = True
    conf_rec = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="quarantine",
        confirmed_request_id="reconcile-persistence",
        confirmed_subject_id="persistence-reconciliation",
        confirmed_target_alias="private-store",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    assert ev.reconcile_persistence(owner=p["verifier"], device=None, owner_confirmation=conf_rec).allowed

    ev2 = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    ev2.store.degraded_persistence = True
    ev2.store.reconciliation_required = True
    r2 = ev2.reconcile_persistence(owner=p["verifier"], device=None, owner_confirmation=conf_rec)
    assert not r2.allowed
    assert ev2.store.reconciliation_required is True


def test_rev_r2_02b_owner_confirmation_cannot_cross_mint_budget_and_grant():
    """One OwnerConfirmation MUST NOT mint both a BudgetApproval and a Grant."""
    ev, clock, p, d = _make_env()
    conf = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="shared-op-01",
        confirmed_subject_id="job-shared-01",
        confirmed_target_alias="budget-authority",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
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
        proposal=int_prop, request_id="shared-op-01", grant_action="interact",
        owner_confirmation=conf,
    )
    assert not r_g.allowed and g is None


def test_rev_r2_02c_owner_confirmation_must_not_survive_approval_epoch_bump():
    """Pre-emergency OwnerConfirmation MUST be invalidated by subsequent emergency lockdown / epoch bump."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-ep-01", subject_id="job-ep-01")
    conf_pre_emerg = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="g-ep-01",
        confirmed_subject_id="job-ep-01",
        confirmed_target_alias="worker-alpha",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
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

    r_stale_ep, g_stale_ep = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="g-ep-01", owner_confirmation=conf_pre_emerg,
    )
    assert not r_stale_ep.allowed and g_stale_ep is None


def test_rev_r2_02d_stale_owner_confirmation_rejected_on_revoke_and_freeze():
    """Arbitrarily stale (1-day-old) OwnerConfirmation MUST NOT authorise private_verifier revoke or freeze."""
    ev, clock, p, d = _make_env()
    conf_old = OwnerConfirmation(
        owner=p["owner"],
        device=d["workstation"],
        confirmed_action="revoke",
        confirmed_request_id="rev-stale-01",
        confirmed_subject_id="dev-laptop-02",
        confirmed_target_alias="dev-laptop-02",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    clock.advance(86400)
    _refresh_all(ev, clock)
    res_old_rev = ev.revoke_device(
        owner=p["verifier"], acting_device=None, target_device_id="dev-laptop-02",
        request_id="rev-stale-01", owner_confirmation=conf_old,
    )
    assert not res_old_rev.allowed
    assert "dev-laptop-02" not in ev.store.revoked_devices


# ── REV-R2-03 (High): Grant / Claim / Start Run & Attempt Identity Binding ───


def test_rev_r2_03a_run_id_must_be_authoritatively_bound_before_execute_no_caller_substitution():
    """Authoritative run_id MUST be bound atomically on grant/claim before execute (not None / caller-chosen)."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-bind-01", subject_id="job-bind-01")
    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-bind-01",
    )
    assert auth_res.allowed and grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed

    claim = ev.store.claims["g-bind-01"]
    assert claim.run_id is not None and claim.run_id.strip() != ""


def test_rev_r2_03b_authorise_proposal_must_reject_duplicate_bound_run_id_across_grants():
    """authorise_proposal MUST reject a bound_run_id already reserved by an existing grant or claim."""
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
    assert not res_dup.allowed and g2 is None


def test_rev_r2_03c_consume_grant_must_reject_mismatched_or_colliding_payload_run_id():
    """consume_grant MUST reject a payload['run_id'] that conflicts with grant.bound_run_id."""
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
    assert not res_mismatch.allowed


def test_rev_r2_03d_attempt_id_must_be_bound_across_claim_and_execute_and_verified_in_lineage():
    """Claim attempt_id MUST bind start attempt_id; caller substitution at execute MUST be denied."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-att-01", subject_id="j-att-01")
    _, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-att-01",
    )
    assert grant is not None
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=grant, proposal=prop, attempt_id="att-authoritative-1"
    ).allowed

    bad_att = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=grant, proposal=prop, run_id="run-att-01", attempt_id="att-substituted-999",
    )
    assert not bad_att.allowed
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0


# ── REV-R2-04 (High): BudgetApproval Substitution Bypass at Consume/Execute ───


def test_rev_r2_04_caller_cannot_substitute_different_budget_approval_at_consume_or_execute():
    """Passing a different BudgetApproval at consume/execute MUST NOT bypass bound grant.budget_approval_id."""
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
    assert not sub_consume.allowed


# ── REV-R2-05 (High): publication_reviewer.export Non-Literal Target Bypass ───


def test_rev_r2_05_publisher_export_non_literal_target_cannot_bypass_freeze_or_epoch():
    """publication_reviewer.export MUST obey freeze and publication_epoch regardless of target string."""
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
    assert not stale_export.allowed


# ── REV-R2-06 (Medium): propagate_revocation() Truthful Ack Under Degraded DB ─


def test_rev_r2_06_propagate_revocation_must_not_report_confirmed_on_persistence_failure():
    """propagate_revocation() MUST NOT return confirmed=True when commit_durable() fails."""
    ev, _clock, p, d = _make_env()
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-06"
    ).allowed

    ev.store.persistence_unavailable = True
    status = ev.propagate_revocation("worker-alpha")
    assert ev.store.degraded_persistence is True
    assert status["confirmed"] is False


# ── REV-R2-07 (Medium): Direct evaluate(resume) & complete_run() Consistency ──


def test_rev_r2_07a_direct_evaluate_resume_must_deny_disconnected_or_unreconciled_worker():
    """Direct evaluate(action='resume') MUST deny disconnected worker with unreconciled orders."""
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
    assert not direct_res.allowed


def test_rev_r2_07b_complete_run_with_wrong_worker_alias_must_not_diverge_store_and_worker():
    """complete_run() called with wrong worker_alias MUST NOT mark store.runs finished while worker-alpha still holds GPUs."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-07b", subject_id="j-07b", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-07b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-07b",
    ).allowed

    # Calling complete_run with wrong worker_alias ("worker-beta") MUST fail rather than diverging store vs worker-alpha
    with pytest.raises(ValueError):
        ev.complete_run(worker_alias="worker-beta", run_id="run-07b", final_state="finished")


# ── REV-R2-08 (Low): Secondary Hardening Gaps ────────────────────────────────


def test_rev_r2_08a_empty_auth_signal_and_whitespace_ids_must_be_denied():
    """Empty/unknown auth_signal and whitespace-only principal_id/device_id MUST NOT pass owner auth."""
    ev, _clock, _p, d = _make_env()

    owner_empty_sig = Principal("owner-01", "owner", frozenset({"proj-alpha"}), auth_signal="")
    res_sig = ev.evaluate(
        ActionRequest(
            "req-empty-sig", owner_empty_sig, "authorise", "private_control",
            "proj-alpha", "j1", "worker-alpha", device=d["workstation"],
        )
    )
    assert not res_sig.allowed

    owner_ws = Principal("   ", "owner", frozenset({"proj-alpha"}))
    dev_ws = Device("   ", "   ", enrolled=True, device_authenticated=True)
    res_ws = ev.evaluate(
        ActionRequest(
            "req-ws-id", owner_ws, "authorise", "private_control",
            "proj-alpha", "j1", "worker-alpha", device=dev_ws,
        )
    )
    assert not res_ws.allowed


def test_rev_r2_08b_interlock_clock_rollback_watermark_and_policy_validation_gap():
    """Interlock MUST fail closed on host clock rollback vs store.last_observed_ts; validate_policy_data MUST check reconnect flag."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-08b", subject_id="j-08b", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-08b",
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

    # Advance clock to t0+500 (updating store.last_observed_ts), then roll back to t0+100 (> approved_at, < last_observed_ts)
    clock.advance(500)
    ev.refresh_auth_state()
    clock.simulate_rollback(400)
    sample = SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 120.0, clock.now_ts, 10.0)
    res_rb = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=sample)
    assert not res_rb.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-08b"] == "running"

    # validate_policy_data MUST also reject missing quarantine_reconnecting_worker_under_lockdown
    bad_pol = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    bad_pol["freshness_and_revocation"].pop("quarantine_reconnecting_worker_under_lockdown")
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_pol)
