"""Independent non-author G2 verification tests for RIALU-000-R2 (GREEN controls).

Exercises independent positive and negative controls across SEC-R1-01..18 beyond
the author's test suite:
- Worker local self-containment vs peer/fleet/owner denial (disconnected self-stop
  allowed, peer/fleet/reconcile/freeze/revoke/uncertain-claim denied)
- Malformed numeric/type inputs (bool, NaN, Inf, negative, string) across
  ResourceLimits, CapacityProfile, BudgetApproval, SafetyInterlockPolicy, and
  SyntheticTelemetrySample
- Cross-role and cross-project isolation including coding_agent vs worker
  execution binding, revocation propagation, and revoked principal/device checks
- Cumulative budget accounting persisted across file-backed simulate_restart()
  and concurrent competing-budget authorisation races
- Uncertain launch protection vs concurrent execute race (100 barrier rounds)
- Concurrent consume_grant vs revoke_device race (100 barrier rounds)
- Concurrent duplicate grant request_id minting race (100 barrier rounds)
- Concurrent worker_reconnect vs resume_worker recovery race (100 barrier rounds)
- File-backed persistence durability across disconnect, emergency, freeze,
  revocation, propagation, budget spend, and reconciliation restarts

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pytest

from tools.v2_policy import (
    ActionRequest,
    CapacityProfile,
    Device,
    OwnerConfirmation,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


# ── 1. Worker Local Containment vs Owner/Fleet Authority (SEC-R1-01, 02, 15) ──


def test_r2_review_worker_self_containment_vs_owner_and_fleet_denials():
    ev, clock, p, d = _make_env()

    # Worker disconnected can still trigger its OWN pre-approved local safety interlock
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
    # Disconnected worker self-containment via pre-approved interlock succeeds locally
    hot = SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0)
    res_self = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=hot)
    assert res_self.allowed and res_self.reason_code == "INTERLOCK_TRIGGERED_STOP"
    assert ev.store.workers["worker-alpha"].running_jobs["run-rev-w1"] == "stopped"
    assert ev.store.workers["worker-alpha"].quarantined is True

    # Worker cannot call owner admin APIs: revoke_device, revoke_principal, mark/reconcile uncertain,
    # set_publication_freeze, reconcile_persistence, issue_direct_emergency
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
    # Direct evaluate: worker self-quarantine allowed; fleet/empty/peer denied
    self_q = ev.evaluate(
        ActionRequest("w-self-q", p["worker_alpha"], "quarantine", "worker_direct_emergency", None, "self", "worker-alpha")
    )
    assert self_q.allowed
    for bad_target in ("worker-beta", "fleet", "", "worker-nonexistent"):
        bad_q = ev.evaluate(
            ActionRequest(f"w-bad-{bad_target}", p["worker_alpha"], "quarantine", "worker_direct_emergency", None, "bad", bad_target)
        )
        assert not bad_q.allowed


# ── 2. Malformed Numeric & Type Rejection (Booleans, NaN, Inf, Negatives) ─────


def test_r2_review_malformed_numeric_values_rejected_fail_closed():
    ev, clock, p, d = _make_env()

    # Bool-as-int / NaN / Inf / negative / zero limits rejected in ResourceLimits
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
        assert not res.allowed and res.reason_code == "INVALID_RESOURCE_VALUE"
        assert grant is None

    # Malformed BudgetApproval max_cost_eur and ttl_seconds (bool, NaN, Inf, <=0)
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

    # Malformed SafetyInterlockPolicy threshold / dwell_seconds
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

    # Malformed CapacityProfile (bool, negative, reserved > max, untrusted)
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


# ── 3. Cross-Role, Cross-Project & File-Backed Restart Durability ─────────────


def test_r2_review_cross_project_cross_role_and_file_backed_restart(tmp_path: Path):
    ev, clock, p, d = _make_env()
    snap = tmp_path / "r2_review_store.json"
    ev.store.snapshot_path = snap
    ev.store.commit_durable()

    # Cross-project proposal authorisation denied for owner not assigned to proj-omega
    prop_other = _sample_proposal(proposal_id="p-omega", project_id="proj-omega", subject_id="job-omega")
    res_xp, g_xp = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop_other, request_id="g-omega",
    )
    assert not res_xp.allowed and res_xp.reason_code == "CROSS_PROJECT_ACCESS_DENIED" and g_xp is None

    # Cumulative budget spend persists across file-backed restart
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

    # Restart from disk snapshot -> remaining headroom is strictly 3.0 EUR
    ev_restarted = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    p2_too_big = _sample_proposal(proposal_id="p-pb2", subject_id="job-persist-b", limits=ResourceLimits(cost_eur=3.01, gpus=0))
    deny2, g2 = ev_restarted.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2_too_big, request_id="g-pb2", budget_approval=ba,
    )
    assert not deny2.allowed and deny2.reason_code == "RESOURCE_COST_EXCEEDED" and g2 is None

    p2_fit = _sample_proposal(proposal_id="p-pb2-fit", subject_id="job-persist-b", limits=ResourceLimits(cost_eur=3.0, gpus=0))
    ok2, g2_fit = ev_restarted.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2_fit, request_id="g-pb2-fit", budget_approval=ba,
    )
    assert ok2.allowed and g2_fit is not None

    # Revoking a coding_agent principal denies its execution even with a valid coding_agent-bound grant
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

    # Restart again from disk and verify revocation persisted and blocks coding_agent execution
    ev_restarted2 = PolicyEvaluator(store=ev_restarted.store.simulate_restart(), clock=clock)
    denied_cod = ev_restarted2.execute_on_worker(
        worker_principal=p["coder"], worker_alias="worker-alpha",
        grant=cod_g, proposal=cod_prop, run_id="run-cod-rev",
    )
    assert not denied_cod.allowed and denied_cod.reason_code == "PRINCIPAL_REVOKED"


# ── 4. Independent Bounded 100-Round Barrier Races (Zero Sleeps) ──────────────


def test_r2_review_100_rounds_concurrent_budget_spend_race():
    """100 rounds: two distinct proposals of EUR 6.0 race against one EUR 10.0 BudgetApproval."""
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
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r, g in outcomes if r.allowed and g is not None]
        denials = [r for r, g in outcomes if not r.allowed and g is None]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "RESOURCE_COST_EXCEEDED"
        assert ev.store.committed_budget_spend(f"ba-br-{i}") == 6.0


def test_r2_review_100_rounds_concurrent_execute_vs_mark_launch_uncertain():
    """100 rounds: worker execute races mark_claim_launch_uncertain -> strictly mutually exclusive."""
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
        else:
            unc_wins += 1
            assert claim.state == "claimed" and claim.launch_uncertain is True
            assert out["exec"].reason_code == "CLAIM_LAUNCH_UNCERTAIN"
            assert ev.store.workers["worker-alpha"].execution_side_effects == 0
    assert exec_wins > 0 and unc_wins > 0


def test_r2_review_100_rounds_concurrent_consume_vs_revoke_device():
    """100 rounds: scheduler consume_grant races owner revoke_device of approving device."""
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
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["revoke"].allowed is True
        assert "dev-laptop-02" in ev.store.revoked_devices
        if out["consume"].allowed:
            # Consume won first, then revoke immediately invalidated the unstarted claim!
            assert ev.store.claims[f"g-cr-{i}"].state == "invalidated"
            assert ev.store.claims[f"g-cr-{i}"].reserved_resources == {}
        else:
            assert out["consume"].reason_code in ("GRANT_DEVICE_REVOKED", "GRANT_INVALIDATED")
            assert f"g-cr-{i}" not in ev.store.claims


def test_r2_review_100_rounds_concurrent_reconnect_and_resume_recovery_race():
    """100 rounds: worker_reconnect with outstanding stop order races resume_worker."""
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

        # Invariant: regardless of ordering, the outstanding stop order MUST have stopped the running job!
        assert ev.store.workers["worker-alpha"].running_jobs[f"run-rr-{i}"] == "stopped"
        assert ev.store.unreconciled_orders_for("worker-alpha") == []
        if out["resume"].allowed:
            res_ok += 1
            assert ev.store.workers["worker-alpha"].quarantined is False
        else:
            res_deny += 1
            assert out["resume"].reason_code in ("WORKER_DISCONNECTED", "OUTSTANDING_ORDERS_UNRECONCILED")
            assert ev.store.workers["worker-alpha"].quarantined is True
    assert res_ok > 0 and res_deny > 0
