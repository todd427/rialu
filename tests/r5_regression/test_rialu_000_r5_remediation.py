"""RIALU-000-R5 Surgical Offline Authority Remediation Verification Suite (G1/G2).

Comprehensive positive and negative boundary coverage for REV-R4-01 through
REV-R4-05 within offline authority contract 2.4.0 (revision RIALU-000-R5):
- REV-R4-01: Exact authenticated executing principal binding (`executed_by`) on
  multi-agent workers, immutable execution lineage across restart, starting
  principal revocation with zero peer bypass, resource release isolation,
  restrictive emergency/interlock cancellation, and persistence write rollback.
- REV-R4-02: Separation of raw clock observations from authoritative monotonic
  effective terminal/event timestamps; legitimate restrictive stop/reconnect
  and revocation propagation under host clock rollback preserve ordered lineage
  and NEVER grant or refresh authority freshness via a rolled-back clock.
- REV-R4-03: Strict terminal lineage verification requiring presence, valid
  numeric type, and exact binding of `terminal_ts` and genuine persisted
  terminal receipts across all four terminal sources; explicit rejection of
  substituted START receipts, DENY receipts, uncommitted pending receipts,
  wrong-run receipts, and mismatched terminal states.
- REV-R4-04: Exact stdlib runtime parity with Draft 2020-12 schema for all six
  normative `const` security ceilings (`60, 30, 900, 900, 259200, 2`) plus
  strict rejection of widened, narrowed, boolean, float, string, None, NaN,
  and infinite values.
- REV-R4-05: Pre-validation fail-closed denial with audit receipts and zero
  side effects on malformed `principal`, `assigned_projects`,
  `budget_approval`, and `target_workers` inputs across public methods.

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import jsonschema
import pytest

from tools.v2_policy import (
    CONTRACT_SCHEMA_VERSION,
    DEFAULT_POLICY_PATH,
    IMPLEMENTATION_REVISION,
    ActionRequest,
    Device,
    PersistenceWriteError,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    canonical_direct_emergency_operation,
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
    actor: Principal | None = None,
    gpus: int = 1,
    project_id: str = "proj-alpha",
):
    prop = _sample_proposal(
        proposal_id=f"p-r5-{tag}",
        project_id=project_id,
        subject_id=f"j-r5-{tag}",
        target=worker_alias,
        executor_role=executor_role,
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=gpus, cpu_cores=4, memory_gb=16),
    )
    res_a, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=f"g-r5-{tag}",
        bound_run_id=f"run-r5-{tag}",
    )
    assert res_a.allowed and grant is not None
    assert ev.consume_grant(
        scheduler=p["scheduler_a"],
        grant=grant,
        proposal=prop,
        attempt_id=f"att-r5-{tag}",
    ).allowed
    if actor is None:
        if executor_role == "coding_agent":
            actor = p["coder"]
        elif worker_alias == "worker-beta":
            actor = p["worker_beta"]
        else:
            actor = p["worker_alpha"]
    exec_res = ev.execute_on_worker(
        worker_principal=actor,
        worker_alias=worker_alias,
        grant=grant,
        proposal=prop,
        run_id=f"run-r5-{tag}",
        attempt_id=f"att-r5-{tag}",
    )
    assert exec_res.allowed
    return prop, grant, actor, exec_res


# ── REV-R4-01: Multi-Agent Exact Executing Principal Binding & Lineage ───────


def test_r5_rev_r4_01_multi_agent_binding_isolation_and_restart_continuity(tmp_path: Path):
    """Two coding_agents sharing one worker can complete ONLY their own runs; executed_by persists across restart."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_rev01_multi.json"
    ev.store.commit_durable()

    coder1 = p["coder"]  # agent-coder-01
    coder2 = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset({"agent-coder-01", "agent-coder-02"})

    # Both coding_agents start independent 1-GPU runs on worker-alpha (capacity=2 GPUs)
    _launch_run(ev, p, d, tag="m1", executor_role="coding_agent", actor=coder1, gpus=1)
    _launch_run(ev, p, d, tag="m2", executor_role="coding_agent", actor=coder2, gpus=1)

    assert ev.store.executed_grants["g-r5-m1"]["executed_by"] == "agent-coder-01"
    assert ev.store.executed_grants["g-r5-m2"]["executed_by"] == "agent-coder-02"
    assert ev.store.runs["run-r5-m1"]["executed_by"] == "agent-coder-01"
    assert ev.store.runs["run-r5-m2"]["executed_by"] == "agent-coder-02"
    assert ev.store.verify_start_lineage() == (True, [])

    # Restart from disk: executed_by lineage must survive durably
    ev_r = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev_r.store.executed_grants["g-r5-m1"]["executed_by"] == "agent-coder-01"
    assert ev_r.store.executed_grants["g-r5-m2"]["executed_by"] == "agent-coder-02"
    assert ev_r.store.runs["run-r5-m1"]["executed_by"] == "agent-coder-01"
    assert ev_r.store.runs["run-r5-m2"]["executed_by"] == "agent-coder-02"
    assert ev_r.store.verify_start_lineage() == (True, [])

    clock.advance(5)
    _refresh_all(ev_r, clock)

    # Peer agent-coder-02 CANNOT cancel/complete agent-coder-01's run
    before = len(ev_r.store.receipts)
    with pytest.raises(ValueError, match="EXECUTOR_PRINCIPAL_MISMATCH"):
        ev_r.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-m1",
            final_state="cancelled",
            worker_principal=coder2,
            attempt_id="att-r5-m1",
        )
    assert len(ev_r.store.receipts) == before + 1
    assert ev_r.store.chronological_receipts()[-1].decision == "deny"
    assert ev_r.store.chronological_receipts()[-1].reason_code == "EXECUTOR_PRINCIPAL_MISMATCH"
    assert ev_r.store.runs["run-r5-m1"]["state"] == "started"
    assert set(ev_r.store.workers["worker-alpha"].active_allocations.keys()) == {"run-r5-m1", "run-r5-m2"}

    # Peer agent-coder-01 CANNOT complete agent-coder-02's run
    with pytest.raises(ValueError, match="EXECUTOR_PRINCIPAL_MISMATCH"):
        ev_r.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-m2",
            final_state="finished",
            worker_principal=coder1,
            attempt_id="att-r5-m2",
        )
    assert ev_r.store.runs["run-r5-m2"]["state"] == "started"

    # Worker principal (wrong role) CANNOT complete either coding_agent's run
    with pytest.raises(ValueError, match="EXECUTOR_ROLE_MISMATCH"):
        ev_r.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-m1",
            final_state="finished",
            worker_principal=p["worker_alpha"],
            attempt_id="att-r5-m1",
        )

    # Legitimate agent-coder-01 completes ONLY run-r5-m1 -> releases ONLY m1's GPU
    rec1 = ev_r.complete_run(
        worker_alias="worker-alpha",
        run_id="run-r5-m1",
        final_state="finished",
        worker_principal=coder1,
        attempt_id="att-r5-m1",
    )
    assert rec1["state"] == "finished"
    assert rec1["completed_by"] == "agent-coder-01"
    assert "run-r5-m1" not in ev_r.store.workers["worker-alpha"].active_allocations
    assert "run-r5-m2" in ev_r.store.workers["worker-alpha"].active_allocations
    assert ev_r.store.verify_start_lineage() == (True, [])

    # Legitimate agent-coder-02 completes run-r5-m2 -> releases m2's GPU
    rec2 = ev_r.complete_run(
        worker_alias="worker-alpha",
        run_id="run-r5-m2",
        final_state="cancelled",
        worker_principal=coder2,
        attempt_id="att-r5-m2",
    )
    assert rec2["state"] == "cancelled"
    assert rec2["completed_by"] == "agent-coder-02"
    assert ev_r.store.workers["worker-alpha"].active_allocations == {}

    # Survives second restart with clean lineage
    ev_r2 = PolicyEvaluator(store=ev_r.store.simulate_restart(), clock=clock)
    assert ev_r2.store.verify_start_lineage() == (True, [])


def test_r5_rev_r4_01_revoked_starter_no_peer_bypass_fault_rollback_and_restrictive_stop(tmp_path: Path):
    """Revoked starting coding_agent cannot be bypassed by peer; write failure rolls back atomically; restrictive emergency stop still works."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_rev01_rev.json"
    ev.store.commit_durable()

    coder1 = p["coder"]
    coder2 = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset({"agent-coder-01", "agent-coder-02"})

    _launch_run(ev, p, d, tag="rev1", executor_role="coding_agent", actor=coder1, gpus=2)

    # Persistence fault during legitimate complete_run rolls back atomically without releasing GPUs
    ev.store.fail_next_writes = 1
    with pytest.raises(PersistenceWriteError):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-rev1",
            final_state="finished",
            worker_principal=coder1,
            attempt_id="att-r5-rev1",
        )
    assert ev.store.reconciliation_required is True
    assert ev.store.runs["run-r5-rev1"]["state"] == "started"
    assert ev.store.workers["worker-alpha"].active_allocations["run-r5-rev1"]["gpus"] == 2
    assert ev.store.verify_start_lineage() == (True, [])
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed

    # Revoke starting coding_agent and propagate revocation to worker-alpha
    assert ev.revoke_principal(
        owner=p["owner"],
        acting_device=d["workstation"],
        target_principal_id="agent-coder-01",
        request_id="rev-r5-c1",
    ).allowed
    assert ev.propagate_revocation("worker-alpha")["confirmed"] is True

    # Starting coding_agent is denied PRINCIPAL_REVOKED
    with pytest.raises(ValueError, match="PRINCIPAL_REVOKED"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-rev1",
            final_state="finished",
            worker_principal=coder1,
            attempt_id="att-r5-rev1",
        )
    # Peer coding_agent is denied EXECUTOR_PRINCIPAL_MISMATCH (no revocation bypass!)
    with pytest.raises(ValueError, match="EXECUTOR_PRINCIPAL_MISMATCH"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-rev1",
            final_state="finished",
            worker_principal=coder2,
            attempt_id="att-r5-rev1",
        )
    assert ev.store.runs["run-r5-rev1"]["state"] == "started"
    assert "run-r5-rev1" in ev.store.workers["worker-alpha"].active_allocations

    # Corrupted executed_by (missing or tampered) fails closed in complete_run AND verify_start_lineage
    tamp_missing = ev.store.from_json(ev.store.to_json())
    del tamp_missing.executed_grants["g-r5-rev1"]["executed_by"]
    ok_m, errs_m = tamp_missing.verify_start_lineage()
    assert not ok_m and any("executed_by" in e for e in errs_m)

    tamp_mismatch = ev.store.from_json(ev.store.to_json())
    tamp_mismatch.executed_grants["g-r5-rev1"]["executed_by"] = "agent-coder-02"
    ok_mm, errs_mm = tamp_mismatch.verify_start_lineage()
    assert not ok_mm and any("executed_by" in e for e in errs_mm)
    ev_tamp = PolicyEvaluator(store=tamp_mismatch, clock=clock)
    with pytest.raises(ValueError, match="EXECUTOR_PRINCIPAL_MISMATCH"):
        ev_tamp.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-rev1",
            final_state="finished",
            worker_principal=coder2,
            attempt_id="att-r5-rev1",
        )

    # Legitimate restrictive owner direct emergency stop halts the revoked agent's run & frees GPUs cleanly
    st = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="stop",
        target_workers=["worker-alpha"],
        request_id="em-r5-rev1",
        activate_lockdown=False,
    )
    assert st[0].confirmed is True
    assert ev.store.runs["run-r5-rev1"]["state"] == "stopped"
    assert ev.store.runs["run-r5-rev1"]["terminal_source"] == "direct_emergency"
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    assert ev.store.verify_start_lineage() == (True, [])
    assert PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock).store.verify_start_lineage() == (True, [])


# ── REV-R4-02: Clock Rollback Separation & Monotonic Effective Timestamps ────


def test_r5_rev_r4_02_clock_rollback_restrictive_stops_and_no_authority_refresh(tmp_path: Path):
    """Under host clock rollback: restrictive emergency stop, reconnect reconciliation, and revocation succeed monotonically; authority grant/refresh is strictly blocked."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_rev02_rb.json"
    ev.store.commit_durable()

    clock.advance(120)
    _refresh_all(ev, clock)
    # Also register an approved interlock on worker-alpha before rollback
    assert ev.approve_safety_interlock(
        owner=p["owner"],
        device=d["workstation"],
        policy_id="il-r5-rb",
        metric_name="synthetic_thermal_index",
        threshold=80.0,
        dwell_seconds=5.0,
        worker_alias="worker-alpha",
    )[0].allowed

    _launch_run(ev, p, d, tag="rb-a", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    _launch_run(ev, p, d, tag="rb-b", worker_alias="worker-beta", executor_role="worker", gpus=1)
    exec_ts_a = ev.store.executed_grants["g-r5-rb-a"]["executed_at"]
    exec_ts_b = ev.store.executed_grants["g-r5-rb-b"]["executed_at"]

    # Disconnect worker-beta and queue a direct emergency stop before rollback
    ev.worker_disconnect("worker-beta")
    st_disc = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="stop",
        target_workers=["worker-beta"],
        request_id="em-r5-rb-b",
        activate_lockdown=False,
    )
    assert st_disc[0].delivery_state == "unreachable" and not st_disc[0].confirmed

    # Capture pre-rollback auth timestamps
    auth_ref_before = ev.store.auth_state_refreshed_at
    beta_sync_before = ev.store.workers["worker-beta"].last_auth_sync_ts
    alpha_sync_before = ev.store.workers["worker-alpha"].last_auth_sync_ts
    watermark_before = ev.store.last_observed_ts

    # Simulate 60-second host clock rollback
    clock.simulate_rollback(60)
    assert clock.now_ts < exec_ts_a

    # 1. Authority refresh MUST be blocked under clock rollback
    with pytest.raises(ValueError, match="CLOCK_ROLLBACK_DETECTED"):
        ev.refresh_auth_state()
    assert ev.store.auth_state_refreshed_at == auth_ref_before
    assert ev.store.workers["worker-alpha"].last_auth_sync_ts == alpha_sync_before

    # 2. Authority-increasing operations MUST be denied CLOCK_ROLLBACK_DETECTED
    assert ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=_sample_proposal(proposal_id="p-rb-deny", subject_id="j-rb-deny"),
        request_id="g-rb-deny",
    )[0].reason_code == "CLOCK_ROLLBACK_DETECTED"
    assert ev.approve_budget(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        project_id="proj-alpha",
        subject_id="j-rb-bud",
        max_cost_eur=10.0,
        budget_approval_id="ba-rb-deny",
    )[0].reason_code == "CLOCK_ROLLBACK_DETECTED"
    with pytest.raises(ValueError, match="CLOCK_ROLLBACK_DETECTED"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r5-rb-a",
            final_state="finished",
            worker_principal=p["worker_alpha"],
            attempt_id="att-r5-rb-a",
        )
    # Optional OwnerConfirmation on direct emergency MUST still reject rollback
    op_em_rb = canonical_direct_emergency_operation(
        action="stop",
        target_workers=["worker-alpha"],
        request_id="em-r5-rb-conf",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_em_rb = create_owner_confirmation(
        owner=p["owner"],
        device=d["workstation"],
        operation=op_em_rb,
        proof_id="pf-em-rb",
        confirmed_at=clock.now_ts,
    )
    st_conf_rb = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="stop",
        target_workers=["worker-alpha"],
        request_id="em-r5-rb-conf",
        owner_confirmation=conf_em_rb,
    )
    assert st_conf_rb[0].delivery_state == "denied" and st_conf_rb[0].reason_code == "CLOCK_ROLLBACK_DETECTED"

    # 3. Legitimate direct owner emergency stop (no confirmation) MUST succeed monotonically under rollback
    st_a = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="stop",
        target_workers=["worker-alpha"],
        request_id="em-r5-rb-a",
        activate_lockdown=False,
    )
    assert st_a[0].confirmed is True
    assert st_a[0].receipt.public_evidence.get("clock_rollback_detected") is True
    assert ev.store.runs["run-r5-rb-a"]["state"] == "stopped"
    assert ev.store.runs["run-r5-rb-a"]["terminal_ts"] >= exec_ts_a
    assert ev.store.runs["run-r5-rb-a"]["completion_receipt_id"] == st_a[0].receipt.receipt_id
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    assert ev.store.last_observed_ts >= watermark_before
    assert ev.store.verify_start_lineage() == (True, [])

    # 4. worker_reconnect() order reconciliation MUST succeed monotonically AND MUST NOT refresh last_auth_sync_ts
    w_beta = ev.worker_reconnect("worker-beta")
    assert w_beta.connected is True and w_beta.quarantined is True
    assert w_beta.last_auth_sync_ts == beta_sync_before
    assert ev.store.runs["run-r5-rb-b"]["state"] == "stopped"
    assert ev.store.runs["run-r5-rb-b"]["terminal_ts"] >= exec_ts_b
    assert ev.store.runs["run-r5-rb-b"]["terminal_source"] == "emergency_order_reconciliation"
    assert ev.store.workers["worker-beta"].active_allocations == {}
    assert ev.store.verify_start_lineage() == (True, [])

    # 5. Revocation + propagation under rollback stays restrictive and does NOT refresh last_auth_sync_ts
    assert ev.revoke_principal(
        owner=p["owner"],
        acting_device=d["workstation"],
        target_principal_id="assistant-01",
        request_id="rev-rb-asst",
    ).allowed
    prop_res = ev.propagate_revocation("worker-alpha")
    assert prop_res["confirmed"] is True
    assert ev.store.workers["worker-alpha"].last_revocation_epoch == ev.store.revocation_epoch
    assert ev.store.workers["worker-alpha"].last_auth_sync_ts == alpha_sync_before

    # 6. Persists cleanly across disk restart
    ev_disk = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev_disk.store.verify_start_lineage() == (True, [])

    # 7. Degraded emergency stop under rollback + persistence write failure preserves honest durability & lineage
    clock.advance(80)  # Recover past watermark
    _refresh_all(ev_disk, clock)
    # Use a fresh env for combined rollback + write-failure test
    ev_f, clk_f, pf, df = _make_env()
    ev_f.store.snapshot_path = tmp_path / "r5_rev02_rb_fail.json"
    ev_f.store.commit_durable()
    clk_f.advance(100)
    _refresh_all(ev_f, clk_f)
    _launch_run(ev_f, pf, df, tag="rbf", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    clk_f.simulate_rollback(40)
    ev_f.store.fail_next_writes = 1
    st_f = ev_f.issue_direct_emergency(
        owner=pf["owner"],
        device=df["workstation"],
        action="stop",
        target_workers=["worker-alpha"],
        request_id="em-r5-rbf",
        activate_lockdown=False,
    )
    assert st_f[0].confirmed is False and st_f[0].durable_ack is False and st_f[0].persistence_degraded is True
    assert st_f[0].local_effect_applied is True
    assert ev_f.store.runs["run-r5-rbf"]["state"] == "stopped"
    assert ev_f.store.verify_start_lineage() == (True, [])
    # Reconcile persistence cannot happen while rolled back; once clock recovers, reconciliation succeeds
    assert ev_f.reconcile_persistence(owner=pf["owner"], device=df["workstation"]).reason_code == "CLOCK_ROLLBACK_DETECTED"
    clk_f.advance(60)
    _refresh_all(ev_f, clk_f)
    assert ev_f.reconcile_persistence(owner=pf["owner"], device=df["workstation"]).allowed
    assert PolicyEvaluator(store=ev_f.store.simulate_restart(), clock=clk_f).store.verify_start_lineage() == (True, [])


# ── REV-R4-03: Terminal Lineage Receipt, Timestamp & Durability Hardening ────


def test_r5_rev_r4_03_terminal_lineage_all_sources_and_tamper_rejection(tmp_path: Path):
    """verify_start_lineage validates genuine receipts & terminal_ts on all 4 terminal sources and rejects every substitution/deletion/type forgery."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_rev03_lin.json"
    ev.store.commit_durable()

    # 1. Authenticated completion positive + tamper suite
    _, _, _, exec_res1 = _launch_run(ev, p, d, tag="c1", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    _, _, _, _ = _launch_run(ev, p, d, tag="c2", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    clock.advance(5)
    _refresh_all(ev, clock)
    rec1 = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-r5-c1",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id="att-r5-c1",
    )
    rec2 = ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-r5-c2",
        final_state="failed",
        worker_principal=p["worker_alpha"],
        attempt_id="att-r5-c2",
    )
    assert ev.store.verify_start_lineage() == (True, [])
    base_json = ev.store.to_json()

    # (a) Substitute START receipt (POLICY_ALLOW) -> REJECTED
    s = ev.store.from_json(base_json)
    s.runs["run-r5-c1"]["completion_receipt_id"] = exec_res1.receipt.receipt_id
    ok, errs = s.verify_start_lineage()
    assert not ok and any("completion receipt lineage mismatch" in e for e in errs)

    # (b) Substitute another run's genuine RUN_COMPLETED receipt -> REJECTED
    s = ev.store.from_json(base_json)
    s.runs["run-r5-c1"]["completion_receipt_id"] = rec2["completion_receipt_id"]
    ok, errs = s.verify_start_lineage()
    assert not ok and any("completion receipt lineage mismatch" in e for e in errs)

    # (c) Tamper final state vs completion receipt disposition -> REJECTED
    s = ev.store.from_json(base_json)
    s.runs["run-r5-c1"]["state"] = "cancelled"
    ok, errs = s.verify_start_lineage()
    assert not ok and any("completion receipt lineage mismatch" in e for e in errs)

    # (d) Substitute persisted DENY receipt in store.receipts -> REJECTED
    s = ev.store.from_json(base_json)
    deny_rcpt = dataclasses.replace(
        s.receipts[rec1["completion_receipt_id"]],
        receipt_id="rcpt-forged-deny",
        decision="deny",
        reason_code="ATTEMPT_ID_BINDING_MISMATCH",
    )
    s.receipts[deny_rcpt.receipt_id] = deny_rcpt
    s.runs["run-r5-c1"]["completion_receipt_id"] = deny_rcpt.receipt_id
    ok, errs = s.verify_start_lineage()
    assert not ok and any("completion receipt lineage mismatch" in e for e in errs)

    # (e) Uncommitted pending receipt in pending_audit_reconciliation (even if forged allow!) -> REJECTED
    s = ev.store.from_json(base_json)
    pending_dict = s.receipts[rec1["completion_receipt_id"]].to_dict()
    pending_dict["receipt_id"] = "rcpt-uncommitted-pending"
    s.pending_audit_reconciliation.append(pending_dict)
    s.runs["run-r5-c1"]["completion_receipt_id"] = "rcpt-uncommitted-pending"
    ok, errs = s.verify_start_lineage()
    assert not ok and any("uncommitted in pending_audit_reconciliation" in e for e in errs)

    # (f) Missing / None / bool / str / NaN / inf / mismatched terminal_ts -> ALL REJECTED
    s_del = ev.store.from_json(base_json)
    del s_del.runs["run-r5-c1"]["terminal_ts"]
    ok, errs = s_del.verify_start_lineage()
    assert not ok and any("missing valid terminal_ts" in e for e in errs)

    for bad_ts in (None, True, False, "1797926405.0", float("nan"), float("inf"), float("-inf")):
        s_bad = ev.store.from_json(base_json)
        s_bad.runs["run-r5-c1"]["terminal_ts"] = bad_ts
        ok, errs = s_bad.verify_start_lineage()
        assert not ok and any("missing valid terminal_ts" in e for e in errs), f"Expected failure for terminal_ts={bad_ts!r}"

    s_mis = ev.store.from_json(base_json)
    s_mis.runs["run-r5-c1"]["terminal_ts"] = float(s_mis.runs["run-r5-c1"]["terminal_ts"]) + 10.0
    ok, errs = s_mis.verify_start_lineage()
    assert not ok and any("terminal_ts mismatch" in e for e in errs)

    # 2. Restrictive terminal paths (direct_emergency, emergency_order_reconciliation, safety_interlock)
    #    must each carry genuine receipts and fail closed if tampered
    # (a) direct_emergency
    _, _, _, exec_em = _launch_run(ev, p, d, tag="em", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    assert ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-r5-03", activate_lockdown=False,
    )[0].confirmed is True
    assert ev.store.verify_start_lineage() == (True, [])
    s_em = ev.store.from_json(ev.store.to_json())
    s_em.runs["run-r5-em"]["completion_receipt_id"] = exec_em.receipt.receipt_id
    assert not s_em.verify_start_lineage()[0]
    s_em2 = ev.store.from_json(ev.store.to_json())
    del s_em2.runs["run-r5-em"]["completion_receipt_id"]
    assert not s_em2.verify_start_lineage()[0]

    # (b) safety_interlock on worker-beta
    _, _, _, exec_il = _launch_run(ev, p, d, tag="il", worker_alias="worker-beta", executor_role="worker", gpus=1)
    assert ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-r5-03",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-beta",
    )[0].allowed
    assert ev.evaluate_safety_interlock(
        worker_principal=p["worker_beta"],
        sample=SyntheticTelemetrySample("worker-beta", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0),
    ).allowed
    assert ev.store.verify_start_lineage() == (True, [])
    s_il = ev.store.from_json(ev.store.to_json())
    s_il.runs["run-r5-il"]["completion_receipt_id"] = exec_il.receipt.receipt_id
    assert not s_il.verify_start_lineage()[0]

    # (c) emergency_order_reconciliation
    ev_rec, clk_rec, pr, dr = _make_env()
    _, _, _, exec_rec = _launch_run(ev_rec, pr, dr, tag="rec", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    ev_rec.worker_disconnect("worker-alpha")
    ev_rec.issue_direct_emergency(
        owner=pr["owner"], device=dr["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-r5-rec", activate_lockdown=False,
    )
    clk_rec.advance(5)
    ev_rec.worker_reconnect("worker-alpha")
    assert ev_rec.store.verify_start_lineage() == (True, [])
    s_rec = ev_rec.store.from_json(ev_rec.store.to_json())
    s_rec.runs["run-r5-rec"]["completion_receipt_id"] = exec_rec.receipt.receipt_id
    assert not s_rec.verify_start_lineage()[0]


# ── REV-R4-04: Six Normative Const Ceilings Runtime + Draft 2020-12 Parity ───


def test_r5_rev_r4_04_exact_six_const_ceilings_and_type_boundaries():
    """validate_policy_data enforces exact 6 normative const values with zero widening or coercion loopholes, matching Draft 2020-12."""
    assert CONTRACT_SCHEMA_VERSION == "2.4.0"
    assert IMPLEMENTATION_REVISION == "RIALU-000-R5"

    policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)

    # Exact valid baseline passes both Draft 2020-12 and stdlib runtime
    validator.validate(policy)
    validate_policy_data(policy)

    six_consts = [
        ("freshness_and_revocation", "max_auth_staleness_seconds", 60),
        ("freshness_and_revocation", "revocation_propagation_target_seconds", 30),
        ("freshness_and_revocation", "max_grant_ttl_seconds", 900),
        ("freshness_and_revocation", "max_interact_ttl_seconds", 900),
        ("resource_ceilings", "max_runtime_seconds", 259200),
        ("resource_ceilings", "max_gpus", 2),
    ]
    for section, key, expected in six_consts:
        assert policy[section][key] == expected
        # Widened, narrowed, zero, negative, bool, string, None must fail BOTH Draft 2020-12 and stdlib runtime
        for bad_val in (expected + 1, expected - 1, expected * 2, 0, -1, True, False, str(expected), None):
            mut = copy.deepcopy(policy)
            mut[section][key] = bad_val
            with pytest.raises(jsonschema.ValidationError):
                validator.validate(mut)
            with pytest.raises(PolicyCompatibilityError):
                validate_policy_data(mut)
        # Float coercion (e.g. 60.0 / 2.0) and non-finite floats must also be rejected by stdlib runtime
        for bad_float in (float(expected), expected + 0.5, float("nan"), float("inf")):
            mut = copy.deepcopy(policy)
            mut[section][key] = bad_float
            with pytest.raises(PolicyCompatibilityError):
                validate_policy_data(mut)

    # No bool == 1 coercion loophole on dispatch_contract max_claims_per_grant / max_starts_per_grant
    for key in ("max_claims_per_grant", "max_starts_per_grant"):
        for bad_val in (True, False, 0, 2, 1.0, "1"):
            mut = copy.deepcopy(policy)
            mut["dispatch_contract"][key] = bad_val
            with pytest.raises(PolicyCompatibilityError):
                validate_policy_data(mut)


# ── REV-R4-05: Malformed Inputs Pre-Validation Fail-Closed With Audit ────────


def test_r5_rev_r4_05_malformed_inputs_audited_denial_and_zero_side_effects():
    """Malformed principal, assigned_projects, budget_approval, and target_workers fail closed with audit receipts and zero side effects."""
    ev, clock, p, d = _make_env()

    # 1. evaluate() with malformed non-Principal objects
    for i, bad_principal in enumerate(("not-a-principal", 123, {"role": "owner"}, None, object())):
        before = len(ev.store.receipts)
        res = ev.evaluate(
            ActionRequest(
                f"r5-mf-prin-{i}", bad_principal, "read", "private_control",  # type: ignore[arg-type]
                "proj-alpha", "s1", "worker-alpha",
            )
        )
        assert not res.allowed and res.reason_code == "UNKNOWN_PRINCIPAL"
        assert len(ev.store.receipts) == before + 1
        assert ev.store.chronological_receipts()[-1].decision == "deny"

    # 2. evaluate() with malformed assigned_projects (including str substring trap "proj-alpha")
    for i, bad_proj in enumerate((None, "proj-alpha", b"proj-alpha", 42, {"proj-alpha": True}, [123])):
        before = len(ev.store.receipts)
        res = ev.evaluate(
            ActionRequest(
                f"r5-mf-proj-{i}",
                Principal("owner-01", "owner", bad_proj),  # type: ignore[arg-type]
                "read", "private_control", "proj-alpha", "s2", "worker-alpha",
            )
        )
        assert not res.allowed and res.reason_code == "CROSS_PROJECT_ACCESS_DENIED"
        assert len(ev.store.receipts) == before + 1

    # 3. evaluate() and authorise_proposal() with malformed budget_approval (both zero-cost and positive-cost)
    for i, bad_ba in enumerate(("not-a-budget", 999, {"budget_approval_id": "ba-1"}, object())):
        before_r = len(ev.store.receipts)
        before_g = len(ev.store.issued_grants)
        res_ev = ev.evaluate(
            ActionRequest(
                f"r5-mf-ba-ev-{i}", p["owner"], "read", "private_control",
                "proj-alpha", "s3", "worker-alpha",
                budget_approval=bad_ba,  # type: ignore[arg-type]
            )
        )
        assert not res_ev.allowed and res_ev.reason_code == "BUDGET_APPROVAL_INVALID"
        assert len(ev.store.receipts) == before_r + 1

        for cost in (0.0, 5.0):
            before_r2 = len(ev.store.receipts)
            res_ap, grant_ap = ev.authorise_proposal(
                owner=p["owner"], device=d["workstation"], surface="private_control",
                proposal=_sample_proposal(
                    proposal_id=f"p-mf-ba-{i}-{cost}",
                    limits=ResourceLimits(cost_eur=cost, gpus=0),
                ),
                request_id=f"g-mf-ba-{i}-{cost}",
                budget_approval=bad_ba,  # type: ignore[arg-type]
            )
            assert not res_ap.allowed and grant_ap is None
            assert res_ap.reason_code == "BUDGET_APPROVAL_INVALID"
            assert len(ev.store.receipts) == before_r2 + 1
            assert len(ev.store.issued_grants) == before_g

    # 4. issue_direct_emergency() with malformed target_workers (must emit audit, zero lockdown/epoch/proof side effects)
    epoch_before = ev.store.approval_epoch
    for i, bad_targets in enumerate(([123], [None], [""], ["   "], ["worker-alpha", 456], "worker-alpha", None, 999)):
        before_r = len(ev.store.receipts)
        res_em = ev.issue_direct_emergency(
            owner=p["owner"], device=d["workstation"], action="stop",
            target_workers=bad_targets,  # type: ignore[arg-type]
            request_id=f"em-mf-tw-{i}",
            activate_lockdown=True,
        )
        assert len(res_em) == 1
        assert res_em[0].delivery_state == "denied"
        assert res_em[0].confirmed is False
        assert res_em[0].local_effect_applied is False
        assert res_em[0].reason_code == "INVALID_TARGET_WORKERS"
        assert len(ev.store.receipts) == before_r + 1
        assert ev.store.global_lockdown is False
        assert ev.store.approval_epoch == epoch_before

        with pytest.raises(ValueError):
            canonical_direct_emergency_operation(
                action="stop", target_workers=bad_targets, request_id=f"em-op-{i}"  # type: ignore[arg-type]
            )

    # 5. complete_run() with malformed worker_principal or assigned_projects -> audited ValueError, allocation intact
    _launch_run(ev, p, d, tag="mf-comp", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    for bad_wp, expected_code in (
        ("not-a-principal", "UNKNOWN_PRINCIPAL"),
        (123, "UNKNOWN_PRINCIPAL"),
        (Principal("worker-alpha-id", "worker", None), "CROSS_PROJECT_ACCESS_DENIED"),  # type: ignore[arg-type]
        (Principal("worker-alpha-id", "worker", "proj-alpha"), "CROSS_PROJECT_ACCESS_DENIED"),  # type: ignore[arg-type]
        (Principal("worker-alpha-id", "worker", [123]), "CROSS_PROJECT_ACCESS_DENIED"),  # type: ignore[arg-type]
    ):
        before_r = len(ev.store.receipts)
        with pytest.raises(ValueError, match=expected_code):
            ev.complete_run(
                worker_alias="worker-alpha",
                run_id="run-r5-mf-comp",
                final_state="finished",
                worker_principal=bad_wp,  # type: ignore[arg-type]
                attempt_id="att-r5-mf-comp",
            )
        assert len(ev.store.receipts) == before_r + 1
        assert ev.store.chronological_receipts()[-1].reason_code == expected_code
        assert "run-r5-mf-comp" in ev.store.workers["worker-alpha"].active_allocations

    # 6. evaluate_safety_interlock() with malformed worker_principal -> audited denial, running job untouched
    before_r = len(ev.store.receipts)
    res_il = ev.evaluate_safety_interlock(
        worker_principal="not-a-principal",  # type: ignore[arg-type]
        sample=SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0),
    )
    assert not res_il.allowed and res_il.reason_code == "UNKNOWN_PRINCIPAL"
    assert len(ev.store.receipts) == before_r + 1
    assert ev.store.runs["run-r5-mf-comp"]["state"] == "started"
