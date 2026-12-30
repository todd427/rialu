"""RIALU-000-R1 Gate G5 tests — Apply revised offline defaults.

Verifies:
- Explicit policy compatibility checking & rejection of incompatible/v2.0/malformed policy data
- Fake-clock boundary tests immediately below, at, and above every R1 time boundary:
  * Maximum authority age: 60s (59 allow, 60 allow, 61 deny; rollback deny)
  * Revocation propagation target: 30s (distinct from 60s hard limit; delayed delivery & isolated worker)
  * Approval-to-launch grant lifetime: 900s (TTL 900 allow, 901 deny; runtime 899 allow, 900 deny, 901 deny)
  * Interactive authorisation lifetime: 900s (TTL 900 allow, 901 deny; runtime 899 allow, 900 deny, 901 deny)
  * Maximum authorised job runtime: 259200s / 72h (259199 allow, 259200 allow, 259201 deny)
- Clock rollback handled conservatively (fail closed)
- External spend: EUR 0 default, explicit scoped BudgetApproval required for any positive amount
- Trusted synthetic capacity profiles: reserved resources, concurrent allocations, zero double-counting
  between Timire claim and worker launch, rejection of absent/untrusted/inconsistent/stale profiles &
  invalid numeric values
- Simulated 47-hour experiment (169200s) under a 900s launch grant: short launch window MUST NOT
  terminate an already authorised running job; zero wall-clock waits.
"""

from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path

import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    BudgetApproval,
    CapacityProfile,
    PolicyCompatibilityError,
    PolicyEvaluator,
    ResourceLimits,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


def test_g5_policy_compatibility_rejects_incompatible_and_v2_0_data(tmp_path: Path):
    valid_policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))

    # 1. Old v2.0.0, v2.1.0, and v2.2.0 schema_version rejected explicitly
    for old_ver in ("2.0.0", "2.1.0", "2.2.0"):
        old_pol = dict(valid_policy)
        old_pol["schema_version"] = old_ver
        p_old = tmp_path / f"old-policy-{old_ver}.json"
        p_old.write_text(json.dumps(old_pol), encoding="utf-8")
        with pytest.raises(PolicyCompatibilityError, match="schema_version"):
            PolicyEvaluator(policy_path=p_old)

    # 2. Missing required R1 section rejected
    incomplete = dict(valid_policy)
    incomplete.pop("dispatch_contract")
    p_inc = tmp_path / "incomplete-policy.json"
    p_inc.write_text(json.dumps(incomplete), encoding="utf-8")
    with pytest.raises(PolicyCompatibilityError, match="missing required sections"):
        PolicyEvaluator(policy_path=p_inc)

    # 3. Forbidden arbitrary shell enabled rejected
    bad_shell = json.loads(json.dumps(valid_policy))
    bad_shell["resource_ceilings"]["allow_arbitrary_shell"] = True
    p_shell = tmp_path / "bad-shell.json"
    p_shell.write_text(json.dumps(bad_shell), encoding="utf-8")
    with pytest.raises(PolicyCompatibilityError, match="arbitrary shell"):
        PolicyEvaluator(policy_path=p_shell)

    # 4. Positive default spend rejected
    bad_spend = json.loads(json.dumps(valid_policy))
    bad_spend["resource_ceilings"]["default_cost_eur"] = 25.0
    p_spend = tmp_path / "bad-spend.json"
    p_spend.write_text(json.dumps(bad_spend), encoding="utf-8")
    with pytest.raises(PolicyCompatibilityError, match="default_cost_eur"):
        PolicyEvaluator(policy_path=p_spend)


def test_g5_time_boundaries_below_at_above_and_clock_rollback():
    # 1. Authority freshness boundary: closed interval [0, 60] seconds
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="prop-tb-auth")

    clock.advance(59)
    res_59, g_59 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop, request_id="g-auth-59"
    )
    assert res_59.allowed and g_59 is not None

    clock.advance(1)  # exact boundary: age == 60s -> ALLOW
    res_60, g_60 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop, request_id="g-auth-60"
    )
    assert res_60.allowed and g_60 is not None

    clock.advance(1)  # above boundary: age == 61s -> DENY
    res_61, g_61 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop, request_id="g-auth-61"
    )
    assert not res_61.allowed and res_61.reason_code == "STALE_AUTHORISATION_STATE"
    assert g_61 is None

    # Conservative clock rollback handling -> DENY
    _refresh_all(ev, clock)
    clock.simulate_rollback(5)
    rb_res, rb_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop, request_id="g-auth-rollback"
    )
    assert not rb_res.allowed and rb_res.reason_code == "CLOCK_ROLLBACK_DETECTED"
    assert rb_grant is None

    # 2. Approval-to-launch grant lifetime: TTL <= 900s, half-open validity [issued_at, expires_at)
    ev2, clock2, p2, d2 = _make_env()
    prop2 = _sample_proposal(proposal_id="prop-tb-grant")

    # TTL 901 denied; TTL 900 allowed
    bad_ttl, _ = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control", proposal=prop2, request_id="g-ttl-901", ttl_seconds=901
    )
    assert not bad_ttl.allowed and bad_ttl.reason_code == "GRANT_TTL_EXCEEDS_POLICY"

    ok_900, g_900 = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control", proposal=prop2, request_id="g-ttl-900", ttl_seconds=900
    )
    assert ok_900.allowed and g_900 is not None

    # Below expiry (899s): ALLOW
    clock2.advance(899)
    _refresh_all(ev2, clock2)
    claim_899 = ev2.consume_grant(scheduler=p2["scheduler_a"], grant=g_900, proposal=prop2)
    assert claim_899.allowed is True

    # At exact expiry (900s): DENY at grant expiry!
    clock2.advance(1)
    _refresh_all(ev2, clock2)
    exec_900 = ev2.execute_on_worker(
        worker_principal=p2["worker_alpha"], worker_alias="worker-alpha", grant=g_900, proposal=prop2
    )
    assert not exec_900.allowed and exec_900.reason_code == "GRANT_EXPIRED"

    # Above expiry (901s): DENY
    clock2.advance(1)
    _refresh_all(ev2, clock2)
    exec_901 = ev2.execute_on_worker(
        worker_principal=p2["worker_alpha"], worker_alias="worker-alpha", grant=g_900, proposal=prop2
    )
    assert not exec_901.allowed and exec_901.reason_code == "GRANT_EXPIRED"

    # 3. Interactive authorisation lifetime: TTL <= 900s, deny at 900s
    ev3, clock3, p3, d3 = _make_env()
    t_prop = _sample_proposal(proposal_id="prop-tb-int", subject_id="term-tb", action="interact", tool="private-pty@2.0")
    assert not ev3.authorise_proposal(
        owner=p3["owner"], device=d3["workstation"], surface="private_control", proposal=t_prop, request_id="g-int-901", ttl_seconds=901, grant_action="interact"
    )[0].allowed

    _, gi_ok = ev3.authorise_proposal(
        owner=p3["owner"], device=d3["workstation"], surface="private_control", proposal=t_prop, request_id="g-int-899", ttl_seconds=900, grant_action="interact"
    )
    _, gi_exp = ev3.authorise_proposal(
        owner=p3["owner"], device=d3["workstation"], surface="private_control", proposal=t_prop, request_id="g-int-900", ttl_seconds=900, grant_action="interact"
    )
    assert gi_ok is not None and gi_exp is not None

    clock3.advance(899)
    _refresh_all(ev3, clock3)
    assert ev3.evaluate(
        ActionRequest("req-i-899", p3["owner"], "interact", "private_control", "proj-alpha", "term-tb", "worker-alpha", device=d3["workstation"], grant=gi_ok)
    ).allowed is True

    clock3.advance(1)  # exact 900s boundary -> DENY
    _refresh_all(ev3, clock3)
    res_i_900 = ev3.evaluate(
        ActionRequest("req-i-900", p3["owner"], "interact", "private_control", "proj-alpha", "term-tb", "worker-alpha", device=d3["workstation"], grant=gi_exp)
    )
    assert not res_i_900.allowed and res_i_900.reason_code == "GRANT_EXPIRED"

    # 4. Job runtime ceiling: 259200s (72 hours) — 259199 allow, 259200 allow, 259201 deny
    ev4, _clock4, p4, d4 = _make_env()
    for rt, expect_ok in ((259199, True), (259200, True), (259201, False)):
        p_rt = _sample_proposal(
            proposal_id=f"prop-rt-{rt}",
            limits=ResourceLimits(runtime_seconds=rt, cost_eur=0.0, gpus=1, cpu_cores=8, memory_gb=32),
        )
        r_rt, _ = ev4.authorise_proposal(
            owner=p4["owner"], device=d4["workstation"], surface="private_control", proposal=p_rt, request_id=f"g-rt-{rt}"
        )
        assert r_rt.allowed is expect_ok
        if not expect_ok:
            assert r_rt.reason_code == "RESOURCE_RUNTIME_EXCEEDED"


def test_g5_revocation_propagation_target_30s_vs_hard_60s_limit_and_isolation():
    """Distinguish 30s propagation target from 60s hard limit; report delayed & isolated workers honestly."""
    ev, clock, p, d = _make_env()
    ev.worker_disconnect("worker-gamma")

    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-prop-test"
    ).allowed

    # worker-alpha receives propagation at 30s -> confirmed within 30s target (no live SLA claim)
    clock.advance(30)
    st_alpha = ev.propagate_revocation("worker-alpha")
    assert st_alpha["confirmed"] is True
    assert st_alpha["lag_seconds"] == 30.0
    assert st_alpha["within_propagation_target"] is True
    assert st_alpha["delivery_state"] == "confirmed_within_target"
    assert st_alpha["live_sla_claimed"] is False

    # worker-beta receives propagation at 31s -> delayed past 30s target, reported honestly, still <= 60s hard limit
    clock.advance(1)
    st_beta = ev.propagate_revocation("worker-beta")
    assert st_beta["confirmed"] is True
    assert st_beta["lag_seconds"] == 31.0
    assert st_beta["within_propagation_target"] is False
    assert st_beta["delivery_state"] == "confirmed_delayed"
    assert st_beta["live_sla_claimed"] is False

    # worker-gamma remains isolated -> unconfirmed revocation reported honestly
    st_gamma = ev.propagate_revocation("worker-gamma")
    assert st_gamma["confirmed"] is False
    assert st_gamma["delivery_state"] == "unconfirmed_isolated"

    # Advance past hard 60s authority-age limit (t=61s): isolated worker-gamma cannot accept work even if
    # connected flag flips without syncing fresh authority state
    clock.advance(30)  # total 61s since initial auth sync
    ev.store.workers["worker-gamma"].connected = True  # simulate reconnect without fresh auth sync
    ev.store.auth_state_refreshed_at = clock.now_ts  # control plane fresh, worker-gamma local sync still stale (61s old)
    ev.store.workers["worker-gamma"].capacity = dataclasses.replace(
        ev.store.workers["worker-gamma"].capacity, updated_at=clock.now_ts
    )
    prop_g = _sample_proposal(proposal_id="prop-iso-g", subject_id="job-iso-g", target="worker-gamma")
    _, grant_g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_g, request_id="g-iso-g"
    )
    assert grant_g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant_g, proposal=prop_g).allowed

    stale_worker_exec = ev.execute_on_worker(
        worker_principal=p["worker_gamma"], worker_alias="worker-gamma", grant=grant_g, proposal=prop_g
    )
    assert not stale_worker_exec.allowed and stale_worker_exec.reason_code == "STALE_AUTHORISATION_STATE"
    assert ev.store.workers["worker-gamma"].execution_side_effects == 0


def test_g5_zero_and_positive_budget_approval_binding():
    ev, _clock, p, d = _make_env()

    # EUR 0 default requires no budget approval
    zero_prop = _sample_proposal(
        proposal_id="prop-eur-0",
        subject_id="job-eur-0",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=8, memory_gb=32),
    )
    ok_zero, g_zero = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=zero_prop, request_id="g-eur-0"
    )
    assert ok_zero.allowed and g_zero is not None

    # Positive spend (EUR 12.50) without budget approval is DENIED (no implicit spending authority)
    pos_prop = _sample_proposal(
        proposal_id="prop-eur-pos",
        subject_id="job-eur-pos",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=12.5, gpus=1, cpu_cores=8, memory_gb=32),
    )
    no_ba_res, no_ba_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pos_prop, request_id="g-eur-noba"
    )
    assert not no_ba_res.allowed and no_ba_res.reason_code == "BUDGET_APPROVAL_REQUIRED"
    assert no_ba_grant is None

    # Independent scoped budget approval for wrong subject or insufficient amount is DENIED
    _, wrong_sub_ba = ev.approve_budget(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        project_id="proj-alpha",
        subject_id="other-subject",
        max_cost_eur=20.0,
        budget_approval_id="ba-wrong-sub",
    )
    assert wrong_sub_ba is not None
    r_wsub, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pos_prop, request_id="g-eur-wsub", budget_approval=wrong_sub_ba
    )
    assert not r_wsub.allowed and r_wsub.reason_code == "BUDGET_SCOPE_MISMATCH"

    _, too_small_ba = ev.approve_budget(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-eur-pos",
        max_cost_eur=10.0,
        budget_approval_id="ba-too-small",
    )
    assert too_small_ba is not None
    r_small, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pos_prop, request_id="g-eur-small", budget_approval=too_small_ba
    )
    assert not r_small.allowed and r_small.reason_code == "RESOURCE_COST_EXCEEDED"

    # Matching independently approved scoped budget succeeds end-to-end (approval -> claim -> execute)
    ba_res, good_ba = ev.approve_budget(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-eur-pos",
        max_cost_eur=15.0,
        budget_approval_id="ba-good-15",
    )
    assert ba_res.allowed and good_ba is not None

    ok_pos, g_pos = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pos_prop, request_id="g-eur-ok", budget_approval=good_ba, bound_run_id="run-eur-ok"
    )
    assert ok_pos.allowed and g_pos is not None
    assert g_pos.budget_approval_id == "ba-good-15"
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g_pos, proposal=pos_prop).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g_pos, proposal=pos_prop, run_id="run-eur-ok"
    ).allowed


def test_g5_capacity_profiles_invalid_numerics_exhaustion_and_no_double_counting():
    ev, clock, p, d = _make_env()

    # 1. Invalid numeric resource values rejected
    for bad_lim in (
        ResourceLimits(runtime_seconds=-5, cost_eur=0.0),
        ResourceLimits(runtime_seconds=0, cost_eur=0.0),
        ResourceLimits(runtime_seconds=True, cost_eur=0.0),
        ResourceLimits(cost_eur=-1.0),
        ResourceLimits(cost_eur=float("nan")),
        ResourceLimits(cost_eur=float("inf")),
        ResourceLimits(gpus=-1, cost_eur=0.0),
        ResourceLimits(gpus=1.5, cost_eur=0.0),
        ResourceLimits(cpu_cores=0, cost_eur=0.0),
        ResourceLimits(memory_gb=-8, cost_eur=0.0),
    ):
        bad_p = _sample_proposal(proposal_id="prop-inv-num", limits=bad_lim)
        r_bad, _ = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control", proposal=bad_p, request_id="g-inv-num"
        )
        assert not r_bad.allowed and r_bad.reason_code == "INVALID_RESOURCE_VALUE"

    # 2. Absent, untrusted, inconsistent, and stale capacity profiles rejected
    base_prop = _sample_proposal(proposal_id="prop-cap-check")

    # Absent
    ev.store.workers["worker-alpha"].capacity = None
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=base_prop, request_id="g-cap-miss"
    )[0].reason_code == "CAPACITY_PROFILE_MISSING"

    # Untrusted
    ev.store.workers["worker-alpha"].capacity = CapacityProfile(
        worker_alias="worker-alpha", max_gpus=2, max_cpu_cores=32, max_memory_gb=128, updated_at=clock.now_ts, trusted_source=False
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=base_prop, request_id="g-cap-untrust"
    )[0].reason_code == "CAPACITY_PROFILE_UNTRUSTED"

    # Inconsistent (reserved > max)
    ev.store.workers["worker-alpha"].capacity = CapacityProfile(
        worker_alias="worker-alpha", max_gpus=2, max_cpu_cores=16, max_memory_gb=64, reserved_cpu_cores=20, updated_at=clock.now_ts
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=base_prop, request_id="g-cap-incons"
    )[0].reason_code == "CAPACITY_PROFILE_INVALID"

    # Stale capacity profile (> 60s old)
    ev.store.workers["worker-alpha"].capacity = CapacityProfile(
        worker_alias="worker-alpha", max_gpus=2, max_cpu_cores=32, max_memory_gb=128, updated_at=clock.now_ts - 61.0
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=base_prop, request_id="g-cap-stale"
    )[0].reason_code == "CAPACITY_PROFILE_STALE"

    # 3. Tight capacity profile: max_gpus=2, reserved_gpus=1 -> exactly 1 GPU available!
    #    Claiming 1 GPU and launching it MUST NOT double-count (would fail if counted twice as 2 > 1!)
    ev.store.workers["worker-alpha"].capacity = CapacityProfile(
        worker_alias="worker-alpha",
        max_gpus=2,
        max_cpu_cores=16,
        max_memory_gb=64,
        reserved_gpus=1,
        reserved_cpu_cores=8,
        reserved_memory_gb=32,
        updated_at=clock.now_ts,
        trusted_source=True,
    )
    # Fits exact remaining available capacity (1 GPU, 8 CPU, 32 GB)
    exact_prop = _sample_proposal(
        proposal_id="prop-exact-cap",
        subject_id="job-exact-1",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=8, memory_gb=32),
    )
    second_prop = _sample_proposal(
        proposal_id="prop-second-cap",
        subject_id="job-exact-2",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    _, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=exact_prop, request_id="g-cap-1", bound_run_id="run-cap-1"
    )
    _, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=second_prop, request_id="g-cap-2", bound_run_id="run-cap-2"
    )
    assert g1 is not None and g2 is not None

    # Scheduler claims job 1 -> consumes the last 1 available GPU
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g1, proposal=exact_prop).allowed is True

    # Concurrent second job denied at claim due to capacity exhaustion
    exhaust = ev.consume_grant(scheduler=p["scheduler_b"], grant=g2, proposal=second_prop)
    assert not exhaust.allowed and exhaust.reason_code == "CAPACITY_GPU_EXHAUSTED"

    # Worker launches job 1 -> MUST SUCCEED (proves launch does NOT double-count job 1's claim reservation!)
    launch1 = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g1, proposal=exact_prop, run_id="run-cap-1"
    )
    assert launch1.allowed is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1

    # While job 1 is running, job 2 STILL sees capacity exhausted
    exhaust2 = ev.consume_grant(scheduler=p["scheduler_b"], grant=g2, proposal=second_prop)
    assert not exhaust2.allowed and exhaust2.reason_code == "CAPACITY_GPU_EXHAUSTED"

    # When job 1 completes, capacity is released -> job 2 can now claim and start!
    ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-cap-1",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id=ev.store.claims["g-cap-1"].attempt_id,
    )
    assert ev.consume_grant(scheduler=p["scheduler_b"], grant=g2, proposal=second_prop).allowed is True
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g2, proposal=second_prop, run_id="run-cap-2"
    ).allowed is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 2

    # 4. CPU and memory exhaustion + 4-GPU machine still bounded to <=2 GPUs by policy
    ev.store.workers["worker-beta"].capacity = CapacityProfile(
        worker_alias="worker-beta",
        max_gpus=4,
        max_cpu_cores=16,
        max_memory_gb=64,
        reserved_gpus=0,
        reserved_cpu_cores=12,
        reserved_memory_gb=48,
        updated_at=clock.now_ts,
        trusted_source=True,
    )
    # 3 GPUs denied by policy max_gpus=2 even though machine reports 4
    p_3gpu = _sample_proposal(
        proposal_id="prop-3gpu", target="worker-beta",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=3, cpu_cores=2, memory_gb=8),
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p_3gpu, request_id="g-3gpu"
    )[0].reason_code == "RESOURCE_GPU_EXCEEDED"

    # CPU exhaustion (needs 8, only 4 available after reserve)
    p_cpu = _sample_proposal(
        proposal_id="prop-cpu-exh", target="worker-beta",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=8, memory_gb=8),
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p_cpu, request_id="g-cpu-exh"
    )[0].reason_code == "CAPACITY_CPU_EXHAUSTED"

    # Memory exhaustion (needs 32, only 16 available after reserve)
    p_mem = _sample_proposal(
        proposal_id="prop-mem-exh", target="worker-beta",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=2, memory_gb=32),
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p_mem, request_id="g-mem-exh"
    )[0].reason_code == "CAPACITY_MEMORY_EXHAUSTED"


def test_g5_simulated_47_hour_experiment_not_terminated_by_short_launch_grant():
    """Simulated 47-hour experiment (169200s) launched within 900s window runs cleanly to completion with zero wall-clock wait."""
    ev, clock, p, d = _make_env()

    exp_47h_seconds = 47 * 3600  # 169200 seconds (<= 259200s 72h cap)
    prop_47h = _sample_proposal(
        proposal_id="prop-exp-47h",
        subject_id="exp-long-47h",
        limits=ResourceLimits(
            runtime_seconds=exp_47h_seconds,
            cost_eur=0.0,
            gpus=2,
            cpu_cores=16,
            memory_gb=64,
        ),
    )

    # Approve with 900s (15-min) launch grant
    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop_47h,
        request_id="grant-exp-47h",
        ttl_seconds=900,
        bound_run_id="run-exp-47h",
    )
    assert auth_res.allowed and grant is not None

    # Claim at +30s, launch at +60s (well within 900s launch window)
    clock.advance(30)
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop_47h).allowed
    clock.advance(30)
    start_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=prop_47h,
        run_id="run-exp-47h",
    )
    assert start_res.allowed is True
    assert ev.store.workers["worker-alpha"].running_jobs["run-exp-47h"] == "running"

    # Advance fake clock past 900s grant expiry -> already authorised running job MUST NOT terminate!
    clock.advance(1000)
    assert clock.now_ts > grant.expires_at
    assert ev.store.workers["worker-alpha"].running_jobs["run-exp-47h"] == "running"
    assert ev.store.runs["run-exp-47h"]["state"] == "started"

    # Advance fake clock to full 47 hours (zero wall-clock sleep) -> still running until completion
    clock.advance(exp_47h_seconds - 1000)
    assert ev.store.workers["worker-alpha"].running_jobs["run-exp-47h"] == "running"

    # Refresh auth sync after 47h run and complete cleanly with authenticated bound worker & attempt_id
    _refresh_all(ev, clock)
    run_rec = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-exp-47h",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id=ev.store.claims["grant-exp-47h"].attempt_id,
    )
    assert run_rec["state"] == "finished"
    assert ev.store.workers["worker-alpha"].running_jobs["run-exp-47h"] == "finished"
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    assert ev.store.verify_start_lineage() == (True, [])
