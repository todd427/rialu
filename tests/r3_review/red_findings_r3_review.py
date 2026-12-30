"""RIALU-000-R3 Independent Security Review — Frozen RED Adversarial Defect Probes.

IMPORTANT:
- Intentionally NOT named `test_*.py` so unfiltered `pytest tests/` is neither
  polluted nor suppressed with xfail/skip.
- Invoke explicitly to reproduce all newly discovered R3 security/contract
  defects against pinned R3 implementation `49bcb789bd7aebc01d9d223e2d8db92dda408eaa`:
      TZ=UTC RIALU_TEST=1 python -m pytest tests/r3_review/red_findings_r3_review.py -v
- Every test asserts ONE distinct target security invariant and MUST FAIL RED
  on pinned R3 `49bcb789bd7aebc01d9d223e2d8db92dda408eaa`.

Findings covered (9 atomic RED probes across 4 source findings):
- REV-R3-01 (High): Public `complete_run()` API bypasses worker authentication,
  attempt binding, executor-role isolation, clock rollback monotonicity, and
  audit receipts (and `verify_start_lineage()` misses inverted terminal timestamps):
    01a: unauthenticated `complete_run()` with `worker_principal=None` succeeds
         even after worker's bound principal is explicitly revoked
    01b: `complete_run()` with `attempt_id=None` skips attempt binding check
    01c: `complete_run()` allows `coding_agent` to terminate a `worker`-owned run
         (and release its GPUs) even when `worker_principal` and `attempt_id` are supplied
    01d: `complete_run()` accepts host clock rollback recording `finished` BEFORE
         `started`, and `verify_start_lineage()` fails to detect inverted terminal ts
    01e: `complete_run()` emits zero audit receipt on state/allocation transition
- REV-R3-03 (Medium): `reconcile_uncertain_claim(confirmed_not_started=True)`
  releases uncertain claim capacity while `store.reconciliation_required == True`
- REV-R3-04 (Low): `approve_safety_interlock()` crashes with unhandled
  `AttributeError` on malformed `OwnerConfirmation(owner=None)` instead of
  returning fail-closed `DecisionResult` + audit receipt
- REV-R3-05 (Low):
    05a: direct `owner` + `device` attaching an `OwnerConfirmation` from a
         different device/owner succeeds with split `approved_device_id` vs
         `confirmed_by_device_id` attribution
    05b: `validate_policy_data()` accepts unexpected extra keys inside nested
         policy sections despite Draft 2020-12 `additionalProperties: false`

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import json

import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    OwnerConfirmation,
    PolicyCompatibilityError,
    canonical_authorise_grant_operation,
    create_owner_confirmation,
    validate_policy_data,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


# ── REV-R3-01 (High): Public complete_run() Auth, Role, Attempt, Clock & Audit ──


def test_rev_r3_01a_complete_run_must_reject_unauthenticated_and_post_revocation_call():
    """Public complete_run() MUST NOT complete a run / release GPUs when worker_principal is omitted (especially post-revocation)."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r3-01a", subject_id="j-r3-01a", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-01a", bound_run_id="run-r3-01a",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r3-01a").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
    ).allowed

    # Revoke worker-alpha's bound principal
    assert ev.revoke_principal(
        owner=p["owner"], acting_device=d["workstation"],
        target_principal_id="worker-alpha-id", request_id="rev-wa-01a",
    ).allowed

    # Unauthenticated public call (worker_principal=None) MUST be rejected!
    with pytest.raises((ValueError, TypeError)):
        ev.complete_run(worker_alias="worker-alpha", run_id="run-r3-01a", final_state="finished")


def test_rev_r3_01b_complete_run_must_require_matching_attempt_id():
    """Public complete_run() MUST NOT skip attempt_id binding when attempt_id is omitted."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r3-01b", subject_id="j-r3-01b", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-01b", bound_run_id="run-r3-01b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r3-01b").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
    ).allowed

    with pytest.raises((ValueError, TypeError)):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-r3-01b", final_state="finished",
            worker_principal=p["worker_alpha"], attempt_id=None,
        )


def test_rev_r3_01c_complete_run_must_reject_cross_executor_role_completion():
    """coding_agent MUST NOT terminate a worker-owned run (or release its GPUs) even with worker_principal & attempt_id."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(
        proposal_id="p-r3-01c", subject_id="j-r3-01c", target="worker-alpha", executor_role="worker"
    )
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-01c", bound_run_id="run-r3-01c",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r3-01c").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
    ).allowed

    with pytest.raises(ValueError):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-r3-01c", final_state="cancelled",
            worker_principal=p["coder"], attempt_id="att-r3-01c",
        )


def test_rev_r3_01d_complete_run_must_reject_clock_rollback_and_lineage_detect_inverted_terminal():
    """complete_run() MUST fail closed on host clock rollback rather than recording finished BEFORE started."""
    ev, clock, p, d = _make_env()
    clock.advance(100)
    _refresh_all(ev, clock)
    prop = _sample_proposal(proposal_id="p-r3-01d", subject_id="j-r3-01d", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-01d", bound_run_id="run-r3-01d",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r3-01d").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
    ).allowed

    clock.simulate_rollback(50)
    with pytest.raises(ValueError):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-r3-01d", final_state="finished",
            worker_principal=p["worker_alpha"], attempt_id="att-r3-01d",
        )


def test_rev_r3_01e_complete_run_must_emit_audit_receipt():
    """Authoritative run completion & capacity release MUST record an audit receipt in store.receipts."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r3-01e", subject_id="j-r3-01e", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-01e", bound_run_id="run-r3-01e",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r3-01e").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
    ).allowed

    before = len(ev.store.receipts)
    ev.complete_run(
        worker_alias="worker-alpha", run_id="run-r3-01e", final_state="finished",
        worker_principal=p["worker_alpha"], attempt_id="att-r3-01e",
    )
    assert len(ev.store.receipts) > before


# ── REV-R3-03 (Medium): Uncertain Claim Capacity Release During Degraded Persistence ──


def test_rev_r3_03_reconcile_uncertain_claim_must_not_release_capacity_while_reconciliation_required():
    """reconcile_uncertain_claim(confirmed_not_started=True) MUST deny while store.reconciliation_required is True."""
    ev, _clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r3-03", subject_id="j-r3-03", target="worker-alpha")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-03", bound_run_id="run-r3-03",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.mark_claim_launch_uncertain(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-r3-03"
    ).allowed

    # Trigger transient persistence failure -> sets reconciliation_required=True
    ev.store.fail_next_writes = 1
    fail_res, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=_sample_proposal(proposal_id="p-r3-03-fail", subject_id="j-r3-03-fail"),
        request_id="g-r3-03-fail",
    )
    assert fail_res.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert ev.store.reconciliation_required is True

    # Releasing uncertain capacity BEFORE reconcile_persistence() MUST fail closed!
    rel_res = ev.reconcile_uncertain_claim(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-r3-03",
        confirmed_not_started=True,
    )
    assert not rel_res.allowed and rel_res.reason_code == "RECONCILIATION_REQUIRED"
    assert ev.store.claims["g-r3-03"].launch_uncertain is True


# ── REV-R3-04 (Low): Malformed OwnerConfirmation(owner=None) Crash ────────────


def test_rev_r3_04_approve_safety_interlock_must_fail_closed_on_owner_none_confirmation():
    """approve_safety_interlock() MUST return fail-closed DecisionResult rather than crashing with AttributeError."""
    ev, _clock, p, d = _make_env()
    bad_conf = OwnerConfirmation(
        owner=None,  # type: ignore[arg-type]
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="interlock-approve-il-bad",
        confirmed_subject_id="il-bad",
        confirmed_target_alias="worker-alpha",
    )
    res, pol = ev.approve_safety_interlock(
        owner=p["verifier"], device=None, policy_id="il-bad",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-alpha", owner_confirmation=bad_conf,
    )
    assert not res.allowed and res.reason_code == "OWNER_CONFIRMATION_INVALID" and pol is None


# ── REV-R3-05 (Low): Direct Owner/Proof Device Split & Nested Extra Keys ──────


def test_rev_r3_05a_direct_owner_attached_confirmation_must_match_acting_device():
    """Direct owner+device attaching OwnerConfirmation from a different device MUST be denied to avoid split attribution."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r3-05a", subject_id="j-r3-05a", target="worker-alpha")
    op = canonical_authorise_grant_operation(
        proposal=prop, request_id="g-r3-05a", surface="private_control",
        ttl_seconds=600, grant_action="execute",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_laptop = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op,
        proof_id="pf-r3-05a", confirmed_at=clock.now_ts,
    )
    res, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r3-05a", owner_confirmation=conf_laptop,
    )
    assert not res.allowed and grant is None


def test_rev_r3_05b_validate_policy_data_must_reject_unexpected_nested_section_keys():
    """validate_policy_data() MUST mirror Draft 2020-12 additionalProperties=false on nested policy sections."""
    pol = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    pol["owner_confirmation_contract"]["unexpected_extra_flag"] = True
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(pol)
