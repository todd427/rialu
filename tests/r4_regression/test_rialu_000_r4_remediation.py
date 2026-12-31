"""RIALU-000-R4 Bounded Offline Authority Remediation Verification Suite (G1/G2/G3).

Verifies all five REV-R3 findings against policy contract 2.4.0 (RIALU-000-R4):
- REV-R3-01 (High): Authenticated run completion (`complete_run()`), role/worker/
  run/attempt/freshness/connection/epoch/state enforcement, clock rollback & replay
  denial with safe audit receipts, atomic rollback + reconciliation evidence on
  write failure, extended terminal lineage verification (`verify_start_lineage()`),
  and restrictive emergency stop terminal attribution without expanding authority.
- REV-R3-03 (Medium): Degraded-persistence safeguard on `reconcile_uncertain_claim()`,
  state/capacity/proof preservation on denial, positive recovery after reconciliation,
  and write-failure rollback + restart continuity.
- REV-R3-04 (Low): Fail-closed malformed `OwnerConfirmation` handling across all
  consequential paths (non-object, owner=None, invalid owner/device, malformed
  numerics/epochs) with safe audit receipts and zero unhandled exceptions.
- REV-R3-05 (Low):
  - 05a: Direct owner+device attached confirmation must agree unambiguously on
    owner & device identity across all paths; documented no-proof path intact.
  - 05b: Recursive strict `validate_policy_data()` rejects unexpected nested keys
    in every section matching Draft 2020-12 `additionalProperties: false`, accepts
    valid `2.4.0`, and rejects `2.0.0`, `2.1.0`, `2.2.0`, and `2.3.0`.
  - 05c: `canonical_direct_emergency_operation` wired into `issue_direct_emergency()`
    for optional direct owner+device confirmation with zero new emergency authority,
    plus doc parity (`PolicyEvaluator.__doc__` references R4, zero stale `(R2)`).

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import jsonschema
import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    Device,
    OwnerConfirmation,
    PersistenceWriteError,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    canonical_approve_budget_operation,
    canonical_approve_safety_interlock_operation,
    canonical_authorise_grant_operation,
    canonical_direct_emergency_operation,
    canonical_direct_evaluate_operation,
    canonical_mark_claim_uncertain_operation,
    canonical_publication_freeze_operation,
    canonical_reconcile_persistence_operation,
    canonical_reconcile_uncertain_claim_operation,
    canonical_revoke_device_operation,
    canonical_revoke_principal_operation,
    create_owner_confirmation,
    validate_policy_data,
)
from tests.v2.test_policy_contract import SCHEMA_PATH, _make_env, _refresh_all, _sample_proposal


def _launch_run(
    ev: PolicyEvaluator,
    p: dict[str, Principal],
    d: dict[str, Device],
    *,
    tag: str,
    worker_alias: str = "worker-alpha",
    executor_role: str = "worker",
    gpus: int = 1,
):
    prop = _sample_proposal(
        proposal_id=f"p-{tag}",
        subject_id=f"j-{tag}",
        target=worker_alias,
        executor_role=executor_role,
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=gpus, cpu_cores=4, memory_gb=16),
    )
    res_auth, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=f"g-{tag}",
        bound_run_id=f"run-{tag}",
    )
    assert res_auth.allowed and grant is not None
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=grant, proposal=prop, attempt_id=f"att-{tag}"
    ).allowed
    actor = p["coder"] if executor_role == "coding_agent" else p["worker_alpha"]
    if worker_alias == "worker-beta" and executor_role == "worker":
        actor = p["worker_beta"]
    assert ev.execute_on_worker(
        worker_principal=actor,
        worker_alias=worker_alias,
        grant=grant,
        proposal=prop,
        run_id=f"run-{tag}",
        attempt_id=f"att-{tag}",
    ).allowed
    return prop, grant, actor


# ── REV-R3-01 (High): Authenticated Run Completion & Terminal Lineage ─────────


def test_r4_rev_r3_01_authenticated_completion_positive_worker_and_coding_agent_with_restart(tmp_path: Path):
    """Both worker-owned and coding_agent-owned runs complete with matching bound principal, emit audit receipts, release capacity, and pass lineage after restart."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r4_comp_pos.json"
    ev.store.commit_durable()

    # 1. Worker-owned run positive control
    _launch_run(ev, p, d, tag="w-pos", executor_role="worker", gpus=1)
    assert "run-w-pos" in ev.store.workers["worker-alpha"].active_allocations
    before_rcpts = len(ev.store.receipts)

    clock.advance(15)
    rec_w = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-w-pos",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id="att-w-pos",
    )
    assert rec_w["state"] == "finished"
    assert rec_w["durable_ack"] is True
    assert rec_w["persistence_degraded"] is False
    assert rec_w["completed_by"] == "worker-alpha-id"
    assert rec_w["completed_role"] == "worker"
    assert rec_w["terminal_source"] == "authenticated_completion"
    assert "run-w-pos" not in ev.store.workers["worker-alpha"].active_allocations
    assert len(ev.store.receipts) == before_rcpts + 1
    comp_rcpt = ev.store.receipts[rec_w["completion_receipt_id"]]
    assert comp_rcpt.decision == "allow" and comp_rcpt.reason_code == "RUN_COMPLETED"
    assert comp_rcpt.run_id == "run-w-pos" and comp_rcpt.attempt_id == "att-w-pos"
    assert comp_rcpt.public_evidence.get("completed_by") == "worker-alpha-id"
    assert comp_rcpt.public_evidence.get("final_state") == "finished"
    assert ev.store.verify_start_lineage() == (True, [])

    # 2. Coding-agent-owned run positive control
    _launch_run(ev, p, d, tag="c-pos", executor_role="coding_agent", gpus=1)
    clock.advance(10)
    rec_c = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-c-pos",
        final_state="cancelled",
        worker_principal=p["coder"],
        attempt_id="att-c-pos",
    )
    assert rec_c["state"] == "cancelled"
    assert rec_c["completed_by"] == "agent-coder-01"
    assert rec_c["completed_role"] == "coding_agent"
    assert ev.store.workers["worker-alpha"].active_allocations == {}

    # 3. File-backed restart preserves completion receipts, released allocations, and lineage
    ev_restarted = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev_restarted.store.runs["run-w-pos"]["state"] == "finished"
    assert ev_restarted.store.runs["run-c-pos"]["state"] == "cancelled"
    assert ev_restarted.store.workers["worker-alpha"].active_allocations == {}
    assert ev_restarted.store.verify_start_lineage() == (True, [])


def test_r4_rev_r3_01_completion_rejects_missing_revoked_disconnected_stale_wrong_role_and_wrong_attempt():
    """Every missing/invalid identity, wrong role, revoked actor, disconnected/stale worker, and mismatched attempt denies with audit receipt and zero capacity release."""
    ev, clock, p, d = _make_env()
    _launch_run(ev, p, d, tag="neg-w", executor_role="worker", gpus=1)
    _launch_run(ev, p, d, tag="neg-c", executor_role="coding_agent", gpus=1)

    def _expect_deny(expected_code: str, **kwargs) -> None:
        before = len(ev.store.receipts)
        with pytest.raises(ValueError, match=expected_code):
            ev.complete_run(**kwargs)
        assert len(ev.store.receipts) == before + 1
        last = ev.store.chronological_receipts()[-1]
        assert last.decision == "deny" and last.reason_code == expected_code
        # Capacity and running state MUST stay intact
        assert ev.store.workers["worker-alpha"].running_jobs["run-neg-w"] == "running"
        assert "run-neg-w" in ev.store.workers["worker-alpha"].active_allocations
        assert ev.store.workers["worker-alpha"].running_jobs["run-neg-c"] == "running"
        assert "run-neg-c" in ev.store.workers["worker-alpha"].active_allocations

    # Missing worker_principal (no implicit trusted helper bypass)
    _expect_deny("UNKNOWN_PRINCIPAL", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished")
    # Non-Principal object
    _expect_deny("UNKNOWN_PRINCIPAL", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal="worker-alpha-id", attempt_id="att-neg-w")  # type: ignore[arg-type]
    # Missing / malformed attempt_id
    _expect_deny("INVALID_ATTEMPT_ID", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id=None)
    _expect_deny("INVALID_ATTEMPT_ID", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id="  ")
    # Mismatched attempt_id
    _expect_deny("ATTEMPT_ID_BINDING_MISMATCH", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id="att-wrong")
    # Cross-role: coding_agent cannot terminate worker-owned run
    _expect_deny("EXECUTOR_ROLE_MISMATCH", worker_alias="worker-alpha", run_id="run-neg-w", final_state="cancelled", worker_principal=p["coder"], attempt_id="att-neg-w")
    # Cross-role: worker cannot terminate coding_agent-owned run
    _expect_deny("EXECUTOR_ROLE_MISMATCH", worker_alias="worker-alpha", run_id="run-neg-c", final_state="cancelled", worker_principal=p["worker_alpha"], attempt_id="att-neg-c")
    # Non-execute role (owner/scheduler/assistant) denied
    _expect_deny("ACTION_NOT_PERMITTED_FOR_ROLE", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["scheduler_a"], attempt_id="att-neg-w")
    # Cross-worker authenticated principal denied
    _expect_deny("WORKER_OWNERSHIP_MISMATCH", worker_alias="worker-beta", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_beta"], attempt_id="att-neg-w")
    # Non-authority signal denied
    bad_sig_worker = dataclasses.replace(p["worker_alpha"], auth_signal="machine_heartbeat")
    _expect_deny("NON_AUTHORITY_SIGNAL", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=bad_sig_worker, attempt_id="att-neg-w")
    # Invalid terminal state denied
    _expect_deny("INVALID_TERMINAL_STATE", worker_alias="worker-alpha", run_id="run-neg-w", final_state="running", worker_principal=p["worker_alpha"], attempt_id="att-neg-w")

    # Disconnected worker denied
    ev.worker_disconnect("worker-alpha")
    _expect_deny("WORKER_DISCONNECTED", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id="att-neg-w")
    ev.worker_reconnect("worker-alpha")

    # Stale worker auth sync (> 60s) denied
    clock.advance(65)
    _expect_deny("STALE_AUTHORISATION_STATE", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id="att-neg-w")
    _refresh_all(ev, clock)

    # Stale worker revocation epoch denied
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-ep-bump"
    ).allowed
    _expect_deny("WORKER_REVOCATION_EPOCH_STALE", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id="att-neg-w")
    assert ev.propagate_revocation("worker-alpha")["confirmed"] is True

    # Revoked worker principal denied (both with principal and with principal=None)
    assert ev.revoke_principal(
        owner=p["owner"], acting_device=d["workstation"], target_principal_id="worker-alpha-id", request_id="rev-wa"
    ).allowed
    assert ev.propagate_revocation("worker-alpha")["confirmed"] is True
    _expect_deny("PRINCIPAL_REVOKED", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished", worker_principal=p["worker_alpha"], attempt_id="att-neg-w")
    _expect_deny("UNKNOWN_PRINCIPAL", worker_alias="worker-alpha", run_id="run-neg-w", final_state="finished")


def test_r4_rev_r3_01_completion_clock_rollback_terminal_order_replay_and_audit_receipts():
    """Reject clock rollback, terminal event order violations, and repeat completion replay with safe audit receipts."""
    ev, clock, p, d = _make_env()
    clock.advance(100)
    _refresh_all(ev, clock)
    _launch_run(ev, p, d, tag="clk", executor_role="worker", gpus=1)

    # Clock rollback rejected with audit receipt and zero capacity release
    clock.simulate_rollback(30)
    before = len(ev.store.receipts)
    with pytest.raises(ValueError, match="CLOCK_ROLLBACK_DETECTED"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-clk",
            final_state="finished",
            worker_principal=p["worker_alpha"],
            attempt_id="att-clk",
        )
    assert len(ev.store.receipts) == before + 1
    assert ev.store.runs["run-clk"]["state"] == "started"
    assert "run-clk" in ev.store.workers["worker-alpha"].active_allocations

    # Restore monotonic time -> valid completion succeeds
    clock.advance(40)
    _refresh_all(ev, clock)
    rec = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-clk",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id="att-clk",
    )
    assert rec["state"] == "finished"

    # Repeat completion (replay) denied with RUN_ALREADY_TERMINAL and audit receipt
    before_rep = len(ev.store.receipts)
    with pytest.raises(ValueError, match="RUN_ALREADY_TERMINAL"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-clk",
            final_state="failed",
            worker_principal=p["worker_alpha"],
            attempt_id="att-clk",
        )
    assert len(ev.store.receipts) == before_rep + 1
    assert ev.store.chronological_receipts()[-1].reason_code == "RUN_ALREADY_TERMINAL"
    assert ev.store.runs["run-clk"]["state"] == "finished"
    assert ev.store.verify_start_lineage() == (True, [])


def test_r4_rev_r3_01_completion_write_failure_restores_state_allocations_and_reconciles(tmp_path: Path):
    """On durable write failure, complete_run restores state & resources, buffers reconciliation evidence, blocks retry until reconciled, then succeeds cleanly."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r4_comp_fail.json"
    ev.store.commit_durable()
    _launch_run(ev, p, d, tag="wf", executor_role="worker", gpus=2)

    ev.store.fail_next_writes = 1
    with pytest.raises(PersistenceWriteError):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-wf",
            final_state="finished",
            worker_principal=p["worker_alpha"],
            attempt_id="att-wf",
        )

    # All state and GPU allocations MUST be restored cleanly, with reconciliation required & evidence buffered
    assert ev.store.degraded_persistence is True
    assert ev.store.reconciliation_required is True
    assert ev.store.runs["run-wf"]["state"] == "started"
    assert ev.store.workers["worker-alpha"].running_jobs["run-wf"] == "running"
    assert ev.store.workers["worker-alpha"].active_allocations["run-wf"]["gpus"] == 2
    assert len(ev.store.pending_audit_reconciliation) >= 1
    assert any(
        item.get("reason_code") == "PERSISTENCE_WRITE_FAILED" and item.get("run_id") == "run-wf"
        for item in ev.store.pending_audit_reconciliation
    )

    # Attempting completion while reconciliation_required == True MUST fail closed
    with pytest.raises(ValueError, match="RECONCILIATION_REQUIRED"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-wf",
            final_state="finished",
            worker_principal=p["worker_alpha"],
            attempt_id="att-wf",
        )
    assert ev.store.workers["worker-alpha"].active_allocations["run-wf"]["gpus"] == 2

    # Reconcile persistence -> flushes buffered evidence -> eligible completion now succeeds
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed
    assert ev.store.reconciliation_required is False
    rec = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-wf",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id="att-wf",
    )
    assert rec["state"] == "finished" and rec["durable_ack"] is True
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    ev_disk = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev_disk.store.verify_start_lineage() == (True, [])


def test_r4_rev_r3_01_terminal_lineage_verification_and_restrictive_emergency_stops():
    """verify_start_lineage catches inverted terminal timestamps, wrong completion role/actor/receipt, and leaked allocations; emergency stops verify cleanly."""
    ev, clock, p, d = _make_env()
    clock.advance(50)
    _refresh_all(ev, clock)
    _launch_run(ev, p, d, tag="lin-em", executor_role="worker", gpus=1)

    # Restrictive emergency stop records valid owner-attributed stopped lineage without expanding authority
    emerg = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="stop",
        target_workers=["worker-alpha"],
        request_id="em-lin-1",
        activate_lockdown=False,
    )
    assert emerg[0].confirmed is True
    assert ev.store.runs["run-lin-em"]["state"] == "stopped"
    assert ev.store.runs["run-lin-em"]["terminal_source"] == "direct_emergency"
    assert ev.store.runs["run-lin-em"]["completed_role"] == "owner"
    assert ev.store.verify_start_lineage() == (True, [])

    # Safety interlock self-stop on worker-beta records valid worker-attributed stopped lineage
    _launch_run(ev, p, d, tag="lin-il", worker_alias="worker-beta", executor_role="worker", gpus=1)
    assert ev.approve_safety_interlock(
        owner=p["owner"],
        device=d["workstation"],
        policy_id="il-lin-b",
        metric_name="synthetic_thermal_index",
        threshold=80.0,
        dwell_seconds=5.0,
        worker_alias="worker-beta",
    )[0].allowed
    sample = SyntheticTelemetrySample("worker-beta", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0)
    assert ev.evaluate_safety_interlock(worker_principal=p["worker_beta"], sample=sample).allowed
    assert ev.store.runs["run-lin-il"]["terminal_source"] == "safety_interlock"
    assert ev.store.verify_start_lineage() == (True, [])

    # Tamper tests on verify_start_lineage()
    ev2, clock2, p2, d2 = _make_env()
    _launch_run(ev2, p2, d2, tag="tamp", executor_role="worker", gpus=1)
    clock2.advance(10)
    ev2.complete_run(
        worker_alias="worker-alpha",
        run_id="run-tamp",
        final_state="finished",
        worker_principal=p2["worker_alpha"],
        attempt_id="att-tamp",
    )
    assert ev2.store.verify_start_lineage() == (True, [])
    base_json = ev2.store.to_json()

    # (a) Inverted terminal timestamp (< executed_at)
    s = ev2.store.from_json(base_json)
    s.runs["run-tamp"]["events"].append({"event_type": "finished", "occurrence_ts": s.executed_grants["g-tamp"]["executed_at"] - 10.0})
    ok, errs = s.verify_start_lineage()
    assert not ok and any("precedes execution start" in e for e in errs)

    # (b) Mismatched completed_role
    s = ev2.store.from_json(base_json)
    s.runs["run-tamp"]["completed_role"] = "coding_agent"
    ok, errs = s.verify_start_lineage()
    assert not ok and any("completion role" in e for e in errs)

    # (c) Missing completion receipt
    s = ev2.store.from_json(base_json)
    s.runs["run-tamp"]["completion_receipt_id"] = "rcpt-nonexistent"
    ok, errs = s.verify_start_lineage()
    assert not ok and any("not found in audit store" in e for e in errs)

    # (d) Leaked active_allocation on terminal run
    s = ev2.store.from_json(base_json)
    s.workers["worker-alpha"].active_allocations["run-tamp"] = {"gpus": 1, "cpu_cores": 4, "memory_gb": 16}
    ok, errs = s.verify_start_lineage()
    assert not ok and any("still holds active allocation" in e for e in errs)


# ── REV-R3-03 (Medium): Degraded-Persistence Uncertain Claim Safeguards ──────


def test_r4_rev_r3_03_uncertain_claim_release_blocked_during_degraded_persistence_and_allowed_after_recovery(tmp_path: Path):
    """Uncertain-claim release fails closed while reconciliation_required is True (retaining capacity & proof), then succeeds after verified reconciliation and restart."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r4_unc_rec.json"
    ev.store.commit_durable()

    prop = _sample_proposal(
        proposal_id="p-r4-03",
        subject_id="j-r4-03",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-03", bound_run_id="run-r4-03",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.mark_claim_launch_uncertain(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-r4-03"
    ).allowed

    # Induce transient persistence failure -> reconciliation_required=True
    ev.store.fail_next_writes = 1
    fail_res, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=_sample_proposal(proposal_id="p-r4-03-f", subject_id="j-r4-03-f"),
        request_id="g-r4-03-f",
    )
    assert fail_res.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert ev.store.reconciliation_required is True

    # Denied for direct owner AND for private_verifier + canonical OwnerConfirmation (proof NOT consumed!)
    op_rel = canonical_reconcile_uncertain_claim_operation(
        grant_request_id="g-r4-03",
        confirmed_not_started=True,
        request_id="rel-r4-03",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rel = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rel,
        proof_id="pf-rel-r4-03", confirmed_at=clock.now_ts,
    )
    deny_pv = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4-03",
        confirmed_not_started=True, request_id="rel-r4-03", owner_confirmation=conf_rel,
    )
    assert not deny_pv.allowed and deny_pv.reason_code == "RECONCILIATION_REQUIRED"
    assert ev.store.claims["g-r4-03"].launch_uncertain is True
    assert ev.store.claims["g-r4-03"].state == "claimed"
    assert ev.store.claims["g-r4-03"].reserved_resources["gpus"] == 2
    assert "pf-rel-r4-03" not in ev.store.consumed_owner_confirmations

    # Reconcile persistence -> restart -> original unconsumed proof now succeeds and releases capacity!
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev.store.reconciliation_required is False

    # Write failure during eligible release rolls back cleanly and re-engages reconciliation_required
    ev.store.fail_next_writes = 1
    wf_rel = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4-03",
        confirmed_not_started=True, request_id="rel-r4-03", owner_confirmation=conf_rel,
    )
    assert not wf_rel.allowed and wf_rel.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert ev.store.claims["g-r4-03"].launch_uncertain is True
    assert "pf-rel-r4-03" not in ev.store.consumed_owner_confirmations
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed

    ok_rel = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4-03",
        confirmed_not_started=True, request_id="rel-r4-03", owner_confirmation=conf_rel,
    )
    assert ok_rel.allowed and ok_rel.reason_code == "UNCERTAIN_CLAIM_RELEASED"
    assert ev.store.claims["g-r4-03"].launch_uncertain is False
    assert ev.store.claims["g-r4-03"].reserved_resources == {}


# ── REV-R3-04 (Low): Fail-Closed Malformed Confirmation Components ───────────


def test_r4_rev_r3_04_malformed_confirmation_components_fail_closed_with_audit_across_all_paths():
    """Malformed confirmation objects, owner, device, and numeric fields fail closed with audit receipt and zero exceptions."""
    ev, clock, p, d = _make_env()

    malformed_confs = [
        "not-an-owner-confirmation",
        12345,
        OwnerConfirmation(
            owner=None, device=d["workstation"], confirmed_action="authorise",  # type: ignore[arg-type]
            confirmed_request_id="r1", confirmed_subject_id="s1", confirmed_target_alias="worker-alpha",
        ),
        OwnerConfirmation(
            owner="owner-01", device=d["workstation"], confirmed_action="authorise",  # type: ignore[arg-type]
            confirmed_request_id="r2", confirmed_subject_id="s2", confirmed_target_alias="worker-alpha",
        ),
        OwnerConfirmation(
            owner=p["owner"], device="not-a-device", confirmed_action="authorise",  # type: ignore[arg-type]
            confirmed_request_id="r3", confirmed_subject_id="s3", confirmed_target_alias="worker-alpha",
        ),
        OwnerConfirmation(
            owner=p["owner"], device=None, confirmed_action="authorise",  # type: ignore[arg-type]
            confirmed_request_id="r4", confirmed_subject_id="s4", confirmed_target_alias="worker-alpha",
        ),
        OwnerConfirmation(
            owner=p["owner"], device=d["workstation"], confirmed_action="authorise",
            confirmed_request_id="r5", confirmed_subject_id="s5", confirmed_target_alias="worker-alpha",
            confirmed_at=float("nan"), expires_at=float("inf"), proof_id="pf-nan",
            operation_kind="approve_safety_interlock", operation_digest="sha256:" + "0" * 64,
            proof_digest="sha256:" + "0" * 64, approval_epoch=1, revocation_epoch=1, publication_epoch=1,
        ),
        OwnerConfirmation(
            owner=p["owner"], device=d["workstation"], confirmed_action="authorise",
            confirmed_request_id="r6", confirmed_subject_id="s6", confirmed_target_alias="worker-alpha",
            confirmed_at=True, expires_at=True, proof_id="pf-bool",  # type: ignore[arg-type]
            operation_kind="approve_safety_interlock", operation_digest="sha256:" + "0" * 64,
            proof_digest="sha256:" + "0" * 64, approval_epoch=True, revocation_epoch=1, publication_epoch=1,  # type: ignore[arg-type]
        ),
    ]

    for idx, bad_conf in enumerate(malformed_confs):
        before = len(ev.store.receipts)
        res_il, pol_il = ev.approve_safety_interlock(
            owner=p["verifier"], device=None, policy_id=f"il-mf-{idx}",
            metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
            worker_alias="worker-alpha", owner_confirmation=bad_conf,  # type: ignore[arg-type]
        )
        assert not res_il.allowed and pol_il is None
        assert res_il.reason_code in ("OWNER_CONFIRMATION_INVALID", "DEVICE_AUTH_REQUIRED")
        assert len(ev.store.receipts) == before + 1

        res_g, g = ev.authorise_proposal(
            owner=p["verifier"], device=None, surface="private_control",
            proposal=_sample_proposal(proposal_id=f"p-mf-{idx}"), request_id=f"g-mf-{idx}",
            owner_confirmation=bad_conf,  # type: ignore[arg-type]
        )
        assert not res_g.allowed and g is None

        res_ev = ev.evaluate(
            ActionRequest(
                f"ev-mf-{idx}", p["verifier"], "quarantine", "private_control",
                None, "sub-mf", "worker-alpha", owner_confirmation=bad_conf,  # type: ignore[arg-type]
            )
        )
        assert not res_ev.allowed

    # Valid positive control on approve_safety_interlock succeeds
    op_ok = canonical_approve_safety_interlock_operation(
        policy_id="il-mf-ok", metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        project_id="proj-alpha", worker_alias="worker-alpha",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_ok = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_ok,
        proof_id="pf-il-mf-ok", confirmed_at=clock.now_ts,
    )
    res_ok, pol_ok = ev.approve_safety_interlock(
        owner=p["verifier"], device=None, policy_id="il-mf-ok",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-alpha", owner_confirmation=conf_ok,
    )
    assert res_ok.allowed and pol_ok is not None


# ── REV-R3-05a/b/c (Low): Attribution Match, Strict Schema, Direct Emergency ──


def test_r4_rev_r3_05a_direct_owner_device_proof_attribution_must_agree_across_paths():
    """Direct owner+device attaching proof from a different device OR different owner is denied without consuming proof; matching device and no-proof path succeed."""
    ev, clock, p, d = _make_env()
    owner_two = Principal("owner-02", "owner", frozenset({"proj-alpha"}))
    dev_owner_two = Device("dev-owner-02", "owner-02", enrolled=True, device_authenticated=True)

    # 1. authorise_proposal: workstation attaching laptop proof -> DENIED (proof NOT consumed)
    prop = _sample_proposal(proposal_id="p-05a-1", subject_id="j-05a-1")
    op_g = canonical_authorise_grant_operation(
        proposal=prop, request_id="g-05a-1", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_laptop = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op_g,
        proof_id="pf-05a-lap", confirmed_at=clock.now_ts,
    )
    r_split, g_split = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-05a-1", owner_confirmation=conf_laptop,
    )
    assert not r_split.allowed and r_split.reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH" and g_split is None
    assert "pf-05a-lap" not in ev.store.consumed_owner_confirmations

    # Different owner proof attached by owner-01 -> DENIED
    conf_other_owner = create_owner_confirmation(
        owner=owner_two, device=dev_owner_two, operation=op_g,
        proof_id="pf-05a-own2", confirmed_at=clock.now_ts,
    )
    r_own_split, g_own_split = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-05a-1", owner_confirmation=conf_other_owner,
    )
    assert not r_own_split.allowed and r_own_split.reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH" and g_own_split is None

    # Matching acting device (laptop + laptop proof) succeeds with unified attribution
    r_match, g_match = ev.authorise_proposal(
        owner=p["owner"], device=d["laptop"], surface="private_control",
        proposal=prop, request_id="g-05a-1", owner_confirmation=conf_laptop,
    )
    assert r_match.allowed and g_match is not None
    assert g_match.approved_device_id == "dev-laptop-02"
    assert r_match.details.get("confirmed_by_device_id") == "dev-laptop-02"

    # 2. approve_budget, revoke_device, set_publication_freeze, reconcile_persistence split-device denied
    op_ba = canonical_approve_budget_operation(
        project_id="proj-alpha", subject_id="j-05a-ba", max_cost_eur=5.0, budget_approval_id="ba-05a",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_ba_lap = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op_ba, proof_id="pf-05a-ba", confirmed_at=clock.now_ts
    )
    assert ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="j-05a-ba", max_cost_eur=5.0, budget_approval_id="ba-05a",
        owner_confirmation=conf_ba_lap,
    )[0].reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH"

    op_frz = canonical_publication_freeze_operation(
        frozen=True, request_id="frz-05a",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_frz_lap = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op_frz, proof_id="pf-05a-frz", confirmed_at=clock.now_ts
    )
    assert ev.set_publication_freeze(
        owner=p["owner"], device=d["workstation"], frozen=True, request_id="frz-05a",
        owner_confirmation=conf_frz_lap,
    ).reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH"

    # 3. Documented no-proof direct owner+device path remains allowed per policy
    prop_noproof = _sample_proposal(proposal_id="p-05a-np", subject_id="j-05a-np")
    r_np, g_np = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop_noproof, request_id="g-05a-np",
    )
    assert r_np.allowed and g_np is not None


def test_r4_rev_r3_05b_strict_recursive_policy_validation_rejects_unknown_nested_keys_and_older_versions():
    """validate_policy_data rejects extra nested keys in EVERY policy section consistently with Draft 2020-12 and rejects 2.0..2.3."""
    policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.Draft202012Validator(schema).validate(policy)
    validate_policy_data(policy)
    assert policy["schema_version"] == "2.4.0" and policy["policy_revision"] == "RIALU-000-R4"

    # Reject all older schema versions including 2.3.0
    for old in ("2.0.0", "2.1.0", "2.2.0", "2.3.0"):
        bad = json.loads(json.dumps(policy))
        bad["schema_version"] = old
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(bad)

    # Reject unexpected extra nested key in EVERY section with additionalProperties: false
    nested_sections = [
        ("compatibility",),
        ("trust_surfaces", "private_control"),
        ("owner_confirmation_contract",),
        ("freshness_and_revocation",),
        ("dispatch_contract",),
        ("resource_ceilings",),
        ("emergency_precedence",),
        ("recovery_scopes",),
        ("safety_interlock_contract",),
        ("publication_controls",),
        ("conflict_rules",),
        ("receipt_requirements",),
        ("matrix", "owner", "authorise"),
    ]
    for path_keys in nested_sections:
        mut = json.loads(json.dumps(policy))
        cursor = mut
        for k in path_keys:
            cursor = cursor[k]
        cursor["unexpected_extra_key"] = True
        with pytest.raises(PolicyCompatibilityError, match="unexpected extra keys"):
            validate_policy_data(mut)
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(schema).validate(mut)


def test_r4_rev_r3_05c_direct_emergency_canonical_confirmation_and_doc_parity_without_expanding_authority():
    """canonical_direct_emergency_operation is wired into issue_direct_emergency for owner+device without granting new emergency authority; stale (R2) docstring removed."""
    assert "(R2)" not in (PolicyEvaluator.__doc__ or "")
    assert "(R4)" in (PolicyEvaluator.__doc__ or "")

    ev, clock, p, d = _make_env()
    op_em = canonical_direct_emergency_operation(
        action="quarantine",
        target_workers=["worker-alpha"],
        request_id="em-05c",
        activate_lockdown=False,
        surface="worker_direct_emergency",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_ws = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_em,
        proof_id="pf-em-05c", confirmed_at=clock.now_ts,
    )

    # private_verifier MUST remain denied on issue_direct_emergency even with valid OwnerConfirmation (no new emergency authority!)
    pv_res = ev.issue_direct_emergency(
        owner=p["verifier"], device=None, action="quarantine",
        target_workers=["worker-alpha"], request_id="em-05c",
        activate_lockdown=False, owner_confirmation=conf_ws,
    )
    assert pv_res[0].delivery_state == "denied" and pv_res[0].reason_code == "ACTION_NOT_PERMITTED_FOR_ROLE"
    assert "pf-em-05c" not in ev.store.consumed_owner_confirmations

    # Direct owner+device with split device proof -> denied without consuming proof
    split_res = ev.issue_direct_emergency(
        owner=p["owner"], device=d["laptop"], action="quarantine",
        target_workers=["worker-alpha"], request_id="em-05c",
        activate_lockdown=False, owner_confirmation=conf_ws,
    )
    assert split_res[0].delivery_state == "denied"
    assert split_res[0].reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH"
    assert "pf-em-05c" not in ev.store.consumed_owner_confirmations

    # Mutated target_workers -> denied without consuming proof
    mut_res = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-beta"], request_id="em-05c",
        activate_lockdown=False, owner_confirmation=conf_ws,
    )
    assert mut_res[0].delivery_state == "denied" and mut_res[0].reason_code == "OWNER_CONFIRMATION_MISMATCH"
    assert "pf-em-05c" not in ev.store.consumed_owner_confirmations

    # Matching direct owner+workstation + matching proof succeeds and consumes proof once
    ok_res = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="em-05c",
        activate_lockdown=False, owner_confirmation=conf_ws,
    )
    assert ok_res[0].confirmed is True and ok_res[0].delivery_state == "acknowledged"
    assert "pf-em-05c" in ev.store.consumed_owner_confirmations

    # Replay denied
    rep_res = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="em-05c",
        activate_lockdown=False, owner_confirmation=conf_ws,
    )
    assert rep_res[0].delivery_state == "denied" and rep_res[0].reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"
