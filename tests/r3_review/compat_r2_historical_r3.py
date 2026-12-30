"""R3 Version-Specific Compatibility Re-Execution of Obsolete R2 Fixtures.

PROVENANCE:
- Preserves `tests/r2_review/red_findings_r2_review.py` and
  `tests/r2_review/test_r2_independent_verification.py` strictly byte-for-byte
  unmodified.
- Intentionally NOT named `test_*.py` so raw unfiltered collection remains
  transparent; invoke explicitly:
      TZ=UTC RIALU_TEST=1 python -m pytest tests/r3_review/compat_r2_historical_r3.py -v
- Adapts ONLY the positive setup calls in the 5 frozen R2 reds (`01d`, `02a`,
  `02b`, `07b`, `08b`) and 2 failed R2 independent controls (+ the vacuous
  `execute_vs_mark_launch_uncertain` race) to R3's breaking `2.3.0` setup
  contract (`create_owner_confirmation` / `bound_run_id`), retaining 100% of
  original assertions with zero weakening.
"""

from __future__ import annotations

import json
import threading
from typing import Any

import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    PolicyCompatibilityError,
    PolicyEvaluator,
    SyntheticTelemetrySample,
    canonical_approve_budget_operation,
    canonical_mark_claim_uncertain_operation,
    canonical_reconcile_persistence_operation,
    create_owner_confirmation,
    validate_policy_data,
)
from tests.v2.test_policy_contract import _make_env, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


def test_compat_rev_r2_01d_mark_uncertain_confirmation_cannot_release_uncertain_claim_capacity():
    """Provenance: tests/r2_review/red_findings_r2_review.py::test_rev_r2_01d_* (canonical proof setup)."""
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
        owner=p["owner"], device=d["workstation"], operation=op_mark,
        proof_id="compat-pf-01d", confirmed_at=clock.now_ts,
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


def test_compat_rev_r2_02a_owner_confirmation_cannot_be_replayed_across_calls_or_restarts():
    """Provenance: tests/r2_review/red_findings_r2_review.py::test_rev_r2_02a_* (canonical proof setup)."""
    ev, clock, p, d = _make_env()
    ev.store.degraded_persistence = True
    ev.store.reconciliation_required = True
    op_rec = canonical_reconcile_persistence_operation(
        request_id="reconcile-persistence", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rec = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rec,
        proof_id="compat-pf-02a", confirmed_at=clock.now_ts,
    )
    assert ev.reconcile_persistence(owner=p["verifier"], device=None, owner_confirmation=conf_rec).allowed

    ev2 = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    ev2.store.degraded_persistence = True
    ev2.store.reconciliation_required = True
    r2 = ev2.reconcile_persistence(owner=p["verifier"], device=None, owner_confirmation=conf_rec)
    assert not r2.allowed
    assert ev2.store.reconciliation_required is True


def test_compat_rev_r2_02b_owner_confirmation_cannot_cross_mint_budget_and_grant():
    """Provenance: tests/r2_review/red_findings_r2_review.py::test_rev_r2_02b_* (canonical proof setup)."""
    ev, clock, p, d = _make_env()
    op_ba = canonical_approve_budget_operation(
        project_id="proj-alpha", subject_id="job-shared-01", max_cost_eur=10.0,
        budget_approval_id="shared-op-01", ttl_seconds=900, surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_ba,
        proof_id="compat-pf-02b", confirmed_at=clock.now_ts,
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


def test_compat_rev_r2_07b_complete_run_with_wrong_worker_alias_must_not_diverge():
    """Provenance: tests/r2_review/red_findings_r2_review.py::test_rev_r2_07b_* (bound_run_id setup)."""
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

    with pytest.raises(ValueError):
        ev.complete_run(worker_alias="worker-beta", run_id="run-07b", final_state="finished")


def test_compat_rev_r2_08b_interlock_clock_rollback_watermark_and_policy_validation():
    """Provenance: tests/r2_review/red_findings_r2_review.py::test_rev_r2_08b_* (bound_run_id setup)."""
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
    assert not res_rb.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-08b"] == "running"

    bad_pol = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    bad_pol["freshness_and_revocation"].pop("quarantine_reconnecting_worker_under_lockdown")
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_pol)


def test_compat_indep_01_worker_self_containment_vs_owner_and_fleet_denials():
    """Provenance: tests/r2_review/test_r2_independent_verification.py (bound_run_id setup)."""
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
    assert ev.evaluate(
        ActionRequest("w-self-q", p["worker_alpha"], "quarantine", "worker_direct_emergency", None, "self", "worker-alpha")
    ).allowed
    for bad_target in ("worker-beta", "fleet", "", "worker-nonexistent"):
        assert not ev.evaluate(
            ActionRequest(f"w-bad-{bad_target}", p["worker_alpha"], "quarantine", "worker_direct_emergency", None, "bad", bad_target)
        ).allowed


def test_compat_indep_05_non_vacuous_execute_vs_mark_launch_uncertain():
    """Provenance: tests/r2_review/test_r2_independent_verification.py (de-vacuated with bound_run_id + alternated start)."""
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

        def do_unc() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["unc"] = ev.mark_claim_launch_uncertain(
                    owner=p["owner"], device=d["workstation"], grant_request_id=f"g-ur-{i}",
                    request_id=f"req-unc-{i}",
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


def test_compat_indep_07_reconnect_and_resume_recovery_race():
    """Provenance: tests/r2_review/test_r2_independent_verification.py (bound_run_id setup + alternated start)."""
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
    assert res_ok > 0 and res_deny > 0
