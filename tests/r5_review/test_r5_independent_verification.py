"""RIALU-000-R5-REVIEW — Independent Non-Author Adversarial Controls & Races (G2).

Fresh independent synthetic positive/negative controls and 400 non-vacuous
alternated barrier-synchronised concurrency rounds beyond the R5 author suite,
assessing:
1. Exact executing principal binding, multi-agent / multi-run isolation,
   ambiguous/cross-worker binding, revocation, and quarantine/lockdown completion.
2. Clock rollback separation, multi-run monotonic floors, degraded reconnect
   order reconciliation under rollback, post-restart rollback watermark
   persistence, and zero authority refresh under rollback.
3. Terminal lineage receipt semantics across all 4 terminal sources, degraded
   safety interlock durability/reconciliation, corrupt JSON snapshot fail-closed
   handling, and R4 2.4.0 -> R5 2.4.0 snapshot fail-closed compatibility.
4. Six normative Draft 2020-12 `const` security ceilings and structural parity
   with stdlib `validate_policy_data()`.
5. Audited fail-closed denial of malformed top-level and nested inputs,
   cumulative budget accounting, budget-device revocation, single-use grants,
   recovery scope isolation, and uncertain-claim restart/reconciliation.
6. Four new 100-round alternated barrier races (400 rounds total):
   - `complete_run` vs `evaluate_safety_interlock`
   - `complete_run` vs `worker_disconnect`
   - `issue_direct_emergency(stop)` vs `worker_disconnect`
   - Concurrent `authorise_proposal` against a shared `BudgetApproval` ceiling

All identities, projects, devices, metrics, and storage paths are synthetic
and disposable. Zero live targets, zero network calls, zero sleeps.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import threading
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from tools.v2_policy import (
    CONTRACT_SCHEMA_VERSION,
    DEFAULT_POLICY_PATH,
    IMPLEMENTATION_REVISION,
    ActionRequest,
    Device,
    DurablePolicyStore,
    OwnerConfirmation,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    validate_policy_data,
)
from tests.v2.test_policy_contract import SCHEMA_PATH, _make_env, _refresh_all, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


def _start_run(
    ev: PolicyEvaluator,
    p: dict[str, Principal],
    d: dict[str, Device],
    *,
    tag: str,
    worker_alias: str = "worker-alpha",
    executor_role: str = "coding_agent",
    actor: Principal | None = None,
    gpus: int = 1,
    project_id: str = "proj-alpha",
):
    prop = _sample_proposal(
        proposal_id=f"p-r5rev-{tag}",
        project_id=project_id,
        subject_id=f"j-r5rev-{tag}",
        target=worker_alias,
        executor_role=executor_role,
        limits=ResourceLimits(
            runtime_seconds=600, cost_eur=0.0, gpus=gpus, cpu_cores=4, memory_gb=16
        ),
    )
    res_a, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=f"g-r5rev-{tag}",
        bound_run_id=f"run-r5rev-{tag}",
    )
    assert res_a.allowed and grant is not None
    res_c = ev.consume_grant(
        scheduler=p["scheduler_a"],
        grant=grant,
        proposal=prop,
        attempt_id=f"att-r5rev-{tag}",
    )
    assert res_c.allowed
    if actor is None:
        if executor_role == "coding_agent":
            actor = p["coder"]
        elif worker_alias == "worker-beta":
            actor = p["worker_beta"]
        else:
            actor = p["worker_alpha"]
    res_e = ev.execute_on_worker(
        worker_principal=actor,
        worker_alias=worker_alias,
        grant=grant,
        proposal=prop,
        run_id=f"run-r5rev-{tag}",
        attempt_id=f"att-r5rev-{tag}",
    )
    assert res_e.allowed
    return prop, grant, actor, res_e


def test_r5_indep_01_multi_agent_binding_ambiguity_cross_worker_and_multi_run_stops(
    tmp_path: Path,
):
    """Verify ambiguous dual-worker agent rejection, cross-worker completion denial, quarantine completion, and multi-run restrictive stops."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_indep_01.json"
    ev.store.commit_durable()

    coder1 = p["coder"]
    coder2 = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset(
        {"agent-coder-01", "agent-coder-02"}
    )

    # 1. Ambiguous assignment of same coding_agent to two workers MUST fail closed at execute
    ev.store.workers["worker-beta"].assigned_agent_ids = frozenset({"agent-coder-01"})
    prop_amb = _sample_proposal(
        proposal_id="p-amb",
        subject_id="j-amb",
        target="worker-alpha",
        executor_role="coding_agent",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    _, g_amb = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop_amb, request_id="g-amb", bound_run_id="run-amb",
    )
    assert g_amb is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g_amb, proposal=prop_amb, attempt_id="att-amb").allowed
    res_amb = ev.execute_on_worker(
        worker_principal=coder1, worker_alias="worker-alpha",
        grant=g_amb, proposal=prop_amb, run_id="run-amb", attempt_id="att-amb",
    )
    assert not res_amb.allowed and res_amb.reason_code == "WORKER_IDENTITY_AMBIGUOUS"
    # Restore unambiguous assignment and finish executing g_amb cleanly
    ev.store.workers["worker-beta"].assigned_agent_ids = frozenset()
    assert ev.execute_on_worker(
        worker_principal=coder1, worker_alias="worker-alpha",
        grant=g_amb, proposal=prop_amb, run_id="run-amb", attempt_id="att-amb",
    ).allowed

    # 2. Cross-worker completion attempt by legitimate starter fails closed with audit
    before_r = len(ev.store.receipts)
    with pytest.raises(ValueError, match="WORKER_IDENTITY_UNBOUND"):
        ev.complete_run(
            worker_alias="worker-beta", run_id="run-amb", final_state="finished",
            worker_principal=coder1, attempt_id="att-amb",
        )
    assert len(ev.store.receipts) == before_r + 1
    assert "run-amb" in ev.store.workers["worker-alpha"].active_allocations

    # 3. Cross-project completion attempt by same principal_id without project scope denied
    coder1_wrong_proj = Principal("agent-coder-01", "coding_agent", frozenset({"proj-beta"}))
    with pytest.raises(ValueError, match="CROSS_PROJECT_ACCESS_DENIED"):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-amb", final_state="finished",
            worker_principal=coder1_wrong_proj, attempt_id="att-amb",
        )

    # 4. Already-running job MAY still be completed by its exact executing principal during quarantine/lockdown
    assert ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="em-q-indep1", activate_lockdown=True,
    )[0].confirmed
    rec_amb = ev.complete_run(
        worker_alias="worker-alpha", run_id="run-amb", final_state="finished",
        worker_principal=coder1, attempt_id="att-amb",
    )
    assert rec_amb["state"] == "finished" and rec_amb["completed_by"] == "agent-coder-01"
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    assert ev.store.verify_start_lineage() == (True, [])

    # 5. Multi-run worker (2 concurrent coding_agent jobs) stopped atomically by approved safety_interlock
    ev2, clk2, p2, d2 = _make_env()
    ev2.store.snapshot_path = tmp_path / "r5_indep_01_il.json"
    ev2.store.commit_durable()
    ev2.store.workers["worker-alpha"].assigned_agent_ids = frozenset(
        {"agent-coder-01", "agent-coder-02"}
    )
    _start_run(ev2, p2, d2, tag="il1", actor=p2["coder"], gpus=1)
    _start_run(ev2, p2, d2, tag="il2", actor=coder2, gpus=1)
    assert ev2.approve_safety_interlock(
        owner=p2["owner"], device=d2["workstation"], policy_id="il-indep-multi",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-alpha",
    )[0].allowed
    clk2.advance(5)
    r_il = ev2.evaluate_safety_interlock(
        worker_principal=p2["worker_alpha"],
        sample=SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 92.0, clk2.now_ts, 6.0),
    )
    assert r_il.allowed and r_il.reason_code == "INTERLOCK_TRIGGERED_STOP"
    assert ev2.store.workers["worker-alpha"].active_allocations == {}
    for rid in ("run-r5rev-il1", "run-r5rev-il2"):
        assert ev2.store.runs[rid]["state"] == "stopped"
        assert ev2.store.runs[rid]["terminal_source"] == "safety_interlock"
        assert ev2.store.runs[rid]["completion_receipt_id"] == r_il.receipt.receipt_id
    assert PolicyEvaluator(store=ev2.store.simulate_restart(), clock=clk2).store.verify_start_lineage() == (True, [])


def test_r5_indep_02_clock_rollback_multi_run_degraded_reconnect_and_post_restart_watermark(
    tmp_path: Path,
):
    """Multi-run monotonic floor under rollback, degraded reconnect order reconciliation under rollback, and post-restart watermark persistence."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_indep_02.json"
    ev.store.commit_durable()

    coder1 = p["coder"]
    coder2 = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset(
        {"agent-coder-01", "agent-coder-02"}
    )

    clock.advance(100)
    _refresh_all(ev, clock)
    _start_run(ev, p, d, tag="mr1", actor=coder1, gpus=1)
    t1 = ev.store.executed_grants["g-r5rev-mr1"]["executed_at"]

    clock.advance(25)
    _refresh_all(ev, clock)
    _start_run(ev, p, d, tag="mr2", actor=coder2, gpus=1)
    t2 = ev.store.executed_grants["g-r5rev-mr2"]["executed_at"]
    assert t2 > t1

    # Roll back past BOTH t1 and t2 -> direct emergency stop uses max(t1, t2) floor for both runs
    clock.simulate_rollback(50)
    assert clock.now_ts < t1 < t2
    st_mr = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-indep-mr", activate_lockdown=False,
    )
    assert st_mr[0].confirmed is True
    assert ev.store.runs["run-r5rev-mr1"]["terminal_ts"] >= t2
    assert ev.store.runs["run-r5rev-mr2"]["terminal_ts"] >= t2
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    assert ev.store.verify_start_lineage() == (True, [])

    # Restart under still-rolled-back clock: persisted last_observed_ts MUST still block refresh & authority
    ev_r = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    with pytest.raises(ValueError, match="CLOCK_ROLLBACK_DETECTED"):
        ev_r.refresh_auth_state()
    res_auth, grant_none = ev_r.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=_sample_proposal(proposal_id="p-rb-restart", subject_id="j-rb-restart"),
        request_id="g-rb-restart",
    )
    assert not res_auth.allowed and grant_none is None
    assert res_auth.reason_code == "CLOCK_ROLLBACK_DETECTED"

    # Combined rollback + degraded persistence write failure on worker_reconnect order reconciliation
    ev_deg, clk_deg, pd, dd = _make_env()
    ev_deg.store.snapshot_path = tmp_path / "r5_indep_02_deg.json"
    ev_deg.store.commit_durable()
    clk_deg.advance(100)
    _refresh_all(ev_deg, clk_deg)
    _start_run(ev_deg, pd, dd, tag="drec", executor_role="worker", gpus=1)
    exec_ts = ev_deg.store.executed_grants["g-r5rev-drec"]["executed_at"]
    sync_before = ev_deg.store.workers["worker-alpha"].last_auth_sync_ts

    ev_deg.worker_disconnect("worker-alpha")
    ev_deg.issue_direct_emergency(
        owner=pd["owner"], device=dd["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-drec", activate_lockdown=False,
    )
    clk_deg.simulate_rollback(40)
    ev_deg.store.fail_next_writes = 1
    w_rec = ev_deg.worker_reconnect("worker-alpha")
    assert w_rec.connected and w_rec.quarantined
    assert w_rec.last_auth_sync_ts == sync_before  # NEVER refreshed under rollback
    assert ev_deg.store.degraded_persistence is True
    assert ev_deg.store.reconciliation_required is True
    assert len(ev_deg.store.pending_audit_reconciliation) == 1
    assert ev_deg.store.runs["run-r5rev-drec"]["state"] == "stopped"
    assert ev_deg.store.runs["run-r5rev-drec"]["terminal_ts"] >= exec_ts
    assert ev_deg.store.workers["worker-alpha"].active_allocations == {}
    assert ev_deg.store.verify_start_lineage() == (True, [])

    # Cannot reconcile persistence while clock is still rolled back
    assert ev_deg.reconcile_persistence(owner=pd["owner"], device=dd["workstation"]).reason_code == "CLOCK_ROLLBACK_DETECTED"
    clk_deg.advance(60)
    _refresh_all(ev_deg, clk_deg)
    assert ev_deg.reconcile_persistence(owner=pd["owner"], device=dd["workstation"]).allowed
    assert ev_deg.store.pending_audit_reconciliation == []
    assert PolicyEvaluator(store=ev_deg.store.simulate_restart(), clock=clk_deg).store.verify_start_lineage() == (True, [])


def test_r5_indep_03_lineage_tamper_degraded_interlock_corrupt_json_and_r4_snapshot_compat(
    tmp_path: Path,
):
    """Cross-source receipt substitution rejection, degraded interlock durability, corrupt snapshot fail-closed, and R4 2.4.0 snapshot fail-closed compatibility."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_indep_03.json"
    ev.store.commit_durable()

    # 1. Start two runs on worker-alpha and worker-beta, terminate one via direct_emergency and one via safety_interlock
    _start_run(ev, p, d, tag="t-em", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    _start_run(ev, p, d, tag="t-il", worker_alias="worker-beta", executor_role="worker", gpus=1)
    st_em = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-t03", activate_lockdown=False,
    )
    assert st_em[0].confirmed
    assert ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-t03",
        metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
        worker_alias="worker-beta",
    )[0].allowed
    # Degraded safety interlock (fail_next_writes=1) applies local stop honestly & preserves lineage
    ev.store.fail_next_writes = 1
    r_il = ev.evaluate_safety_interlock(
        worker_principal=p["worker_beta"],
        sample=SyntheticTelemetrySample("worker-beta", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0),
    )
    assert r_il.allowed and not r_il.durable_ack and r_il.persistence_degraded
    assert ev.store.reconciliation_required is True
    assert ev.store.runs["run-r5rev-t-il"]["state"] == "stopped"
    assert ev.store.verify_start_lineage() == (True, [])
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed
    assert ev.store.verify_start_lineage() == (True, [])

    base_json = ev.store.to_json()

    # Cross-source receipt swap (interlock receipt on direct_emergency run & vice versa) -> REJECTED
    s_swap1 = DurablePolicyStore.from_json(base_json)
    s_swap1.runs["run-r5rev-t-em"]["completion_receipt_id"] = r_il.receipt.receipt_id
    assert not s_swap1.verify_start_lineage()[0]

    s_swap2 = DurablePolicyStore.from_json(base_json)
    s_swap2.runs["run-r5rev-t-il"]["completion_receipt_id"] = st_em[0].receipt.receipt_id
    assert not s_swap2.verify_start_lineage()[0]

    # Substituting a quarantine-only direct_emergency receipt as a direct_emergency stop receipt -> REJECTED
    st_q = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="em-q-swap", activate_lockdown=False,
    )
    assert st_q[0].confirmed
    s_qswap = DurablePolicyStore.from_json(ev.store.to_json())
    s_qswap.runs["run-r5rev-t-em"]["completion_receipt_id"] = st_q[0].receipt.receipt_id
    assert not s_qswap.verify_start_lineage()[0]

    # Tampered public_evidence["final_state"] on authenticated completion receipt -> REJECTED
    ev_c, clk_c, pc, dc = _make_env()
    _start_run(ev_c, pc, dc, tag="t-comp", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    rec_c = ev_c.complete_run(
        worker_alias="worker-alpha", run_id="run-r5rev-t-comp", final_state="finished",
        worker_principal=pc["worker_alpha"], attempt_id="att-r5rev-t-comp",
    )
    s_ev_tamp = DurablePolicyStore.from_json(ev_c.store.to_json())
    rcpt_orig = s_ev_tamp.receipts[rec_c["completion_receipt_id"]]
    tampered_pe = dict(rcpt_orig.public_evidence)
    tampered_pe["final_state"] = "cancelled"
    s_ev_tamp.receipts[rcpt_orig.receipt_id] = dataclasses.replace(rcpt_orig, public_evidence=tampered_pe)
    assert not s_ev_tamp.verify_start_lineage()[0]

    # 2. Corrupt/missing JSON snapshots fail closed cleanly (no partial load)
    for bad_raw in ("", "{not-json", "[]", "{}", '{"auth_state_refreshed_at": 100.0, "revocation_epoch": "bad", "global_lockdown": false, "publication_frozen": false}'):
        with pytest.raises((json.JSONDecodeError, TypeError, KeyError, ValueError)):
            DurablePolicyStore.from_json(bad_raw)

    # 3. Pre-R5 R4 2.4.0 snapshot (no executed_by / no emergency completion_receipt_id) fails closed in R5
    ev_r4, clk_r4, pr4, dr4 = _make_env()
    _start_run(ev_r4, pr4, dr4, tag="r4compat", worker_alias="worker-alpha", executor_role="worker", gpus=1)
    r4_snap = json.loads(ev_r4.store.to_json())
    r4_snap["executed_grants"]["g-r5rev-r4compat"].pop("executed_by", None)
    r4_snap["runs"]["run-r5rev-r4compat"].pop("executed_by", None)
    r4_snap["runs"]["run-r5rev-r4compat"].pop("executor_role", None)
    r4_loaded = DurablePolicyStore.from_json(json.dumps(r4_snap))
    ok_r4, errs_r4 = r4_loaded.verify_start_lineage()
    assert not ok_r4 and any("executed_by" in e for e in errs_r4)
    ev_r4_in_r5 = PolicyEvaluator(store=r4_loaded, clock=clk_r4)
    with pytest.raises(ValueError, match="MISSING_EXECUTION_PRINCIPAL"):
        ev_r4_in_r5.complete_run(
            worker_alias="worker-alpha", run_id="run-r5rev-r4compat", final_state="finished",
            worker_principal=pr4["worker_alpha"], attempt_id="att-r5rev-r4compat",
        )


def test_r5_indep_04_schema_runtime_const_and_structural_parity():
    """Verify Draft 2020-12 schema and stdlib validate_policy_data() agree on all 6 normative consts, uniqueItems, extra keys, and legacy version rejection."""
    assert CONTRACT_SCHEMA_VERSION == "2.4.0"
    assert IMPLEMENTATION_REVISION == "RIALU-000-R5"

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)

    validator.validate(policy)
    validate_policy_data(policy)

    # All 6 normative consts + max_owner_confirmation_ttl_seconds
    consts = [
        ("freshness_and_revocation", "max_auth_staleness_seconds", 60),
        ("freshness_and_revocation", "max_owner_confirmation_ttl_seconds", 60),
        ("freshness_and_revocation", "revocation_propagation_target_seconds", 30),
        ("freshness_and_revocation", "max_grant_ttl_seconds", 900),
        ("freshness_and_revocation", "max_interact_ttl_seconds", 900),
        ("resource_ceilings", "max_runtime_seconds", 259200),
        ("resource_ceilings", "max_gpus", 2),
    ]
    for sec, key, expected in consts:
        for bad in (expected + 1, expected - 1, 0, -5, True, False, str(expected), None):
            mut = copy.deepcopy(policy)
            mut[sec][key] = bad
            with pytest.raises(jsonschema.ValidationError):
                validator.validate(mut)
            with pytest.raises(PolicyCompatibilityError):
                validate_policy_data(mut)

    # uniqueItems parity across all normative list sections
    for top_list in ("roles", "actions", "allowed_authority_signals", "non_authority_signals", "required_grant_bindings", "emergency_actions"):
        mut = copy.deepcopy(policy)
        mut[top_list] = list(mut[top_list]) + [mut[top_list][0]]
        with pytest.raises(jsonschema.ValidationError):
            validator.validate(mut)
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(mut)

    for sec, key in (
        ("owner_confirmation_contract", "local_safety_exceptions"),
        ("recovery_scopes", "allowed_scopes"),
        ("receipt_requirements", "required_fields"),
        ("receipt_requirements", "public_evidence_allowlist"),
        ("receipt_requirements", "forbidden_content_keys"),
    ):
        mut = copy.deepcopy(policy)
        mut[sec][key] = list(mut[sec][key]) + [mut[sec][key][0]]
        with pytest.raises(jsonschema.ValidationError):
            validator.validate(mut)
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(mut)

    # Legacy schema_version rejection
    for legacy_ver in ("2.0.0", "2.1.0", "2.2.0", "2.3.0", "2.3.9", "2.5.0"):
        mut = copy.deepcopy(policy)
        mut["schema_version"] = legacy_ver
        with pytest.raises(jsonschema.ValidationError):
            validator.validate(mut)
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(mut)


def test_r5_indep_05_malformed_inputs_budget_revocation_scopes_and_uncertain_restart(
    tmp_path: Path,
):
    """Verify audited denials for malformed inputs, budget-device revocation, cumulative spend, recovery scope isolation, and uncertain-claim restart."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r5_indep_05.json"
    ev.store.commit_durable()

    # 1. Malformed nested ResourceLimits / Telemetry / OwnerConfirmation / non-Principal -> audited denial, zero side effects
    before = len(ev.store.receipts)
    r_bool_gpu, g_none = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=_sample_proposal(limits=ResourceLimits(gpus=True)),  # type: ignore[arg-type]
        request_id="g-indep-boolgpu",
    )
    assert not r_bool_gpu.allowed and g_none is None and r_bool_gpu.reason_code == "INVALID_RESOURCE_VALUE"
    assert len(ev.store.receipts) == before + 1

    for bad_sample in (
        SyntheticTelemetrySample("worker-alpha", "m", True, clock.now_ts, 5.0),  # type: ignore[arg-type]
        SyntheticTelemetrySample("worker-alpha", "m", 95.0, True, 5.0),  # type: ignore[arg-type]
        SyntheticTelemetrySample("worker-alpha", "m", 95.0, clock.now_ts, True),  # type: ignore[arg-type]
        SyntheticTelemetrySample("worker-alpha", "m", float("nan"), clock.now_ts, 5.0),
        SyntheticTelemetrySample("worker-alpha", "m", 95.0, clock.now_ts, -1.0),
    ):
        b_cnt = len(ev.store.receipts)
        r_t = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=bad_sample)
        assert not r_t.allowed and r_t.reason_code == "TELEMETRY_UNKNOWN_NO_HALT"
        assert len(ev.store.receipts) == b_cnt + 1

    # Malformed OwnerConfirmation component on approve_budget / authorise_proposal
    bad_conf = OwnerConfirmation(
        owner=None,  # type: ignore[arg-type]
        device=d["workstation"],
        confirmed_action="authorise",
        confirmed_request_id="ba-bad-conf",
        confirmed_subject_id="j-bad-conf",
        confirmed_target_alias="budget-authority",
        confirmed_surface="private_control",
        confirmed_at=clock.now_ts,
    )
    b_cnt = len(ev.store.receipts)
    r_bc, ba_none = ev.approve_budget(
        owner=p["verifier"], device=None, surface="private_control",
        project_id="proj-alpha", subject_id="j-bad-conf", max_cost_eur=10.0,
        budget_approval_id="ba-bad-conf", owner_confirmation=bad_conf,
    )
    assert not r_bc.allowed and ba_none is None and r_bc.reason_code == "OWNER_CONFIRMATION_INVALID"
    assert len(ev.store.receipts) == b_cnt + 1

    # 2. Budget approved by workstation, grant approved by backup device, then workstation revoked -> BUDGET_DEVICE_REVOKED
    backup = Device("dev-backup-02", "owner-01", enrolled=True, device_authenticated=True, label="backup")
    r_ba, ba = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="j-bud-rev", max_cost_eur=20.0,
        budget_approval_id="ba-indep-rev",
    )
    assert r_ba.allowed and ba is not None
    pb = _sample_proposal(
        proposal_id="p-bud-rev", subject_id="j-bud-rev",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=5.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    r_gb, gb = ev.authorise_proposal(
        owner=p["owner"], device=backup, surface="private_control",
        proposal=pb, request_id="g-bud-rev", budget_approval=ba, bound_run_id="run-bud-rev",
    )
    assert r_gb.allowed and gb is not None
    assert ev.store.committed_budget_spend("ba-indep-rev") == 5.0
    # Write failure on second grant does NOT mutate committed_budget_spend
    ev.store.fail_next_writes = 1
    r_wf, g_wf = ev.authorise_proposal(
        owner=p["owner"], device=backup, surface="private_control",
        proposal=_sample_proposal(proposal_id="p-bud-wf", subject_id="j-bud-rev", limits=ResourceLimits(cost_eur=4.0, gpus=0)),
        request_id="g-bud-wf", budget_approval=ba,
    )
    assert not r_wf.allowed and g_wf is None and r_wf.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert ev.store.committed_budget_spend("ba-indep-rev") == 5.0
    assert ev.reconcile_persistence(owner=p["owner"], device=backup).allowed

    assert ev.revoke_device(
        owner=p["owner"], acting_device=backup,
        target_device_id="dev-workstation-01", request_id="rev-ws-indep5",
    ).allowed
    assert ev.propagate_revocation("worker-alpha")["confirmed"]
    r_cons = ev.consume_grant(
        scheduler=p["scheduler_a"], grant=gb, proposal=pb, budget_approval=ba, attempt_id="att-bud-rev"
    )
    assert not r_cons.allowed and r_cons.reason_code == "BUDGET_DEVICE_REVOKED"

    # 3. Uncertain claim survives restart, resists expired reclamation, and blocks release under degraded persistence
    ev_u, clk_u, pu, du = _make_env()
    ev_u.store.snapshot_path = tmp_path / "r5_indep_05_unc.json"
    ev_u.store.commit_durable()
    pu_prop = _sample_proposal(
        proposal_id="p-unc-r", subject_id="j-unc-r",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )
    _, g_unc = ev_u.authorise_proposal(
        owner=pu["owner"], device=du["workstation"], surface="private_control",
        proposal=pu_prop, request_id="g-unc-r", bound_run_id="run-unc-r", ttl_seconds=120,
    )
    assert g_unc is not None
    assert ev_u.consume_grant(scheduler=pu["scheduler_a"], grant=g_unc, proposal=pu_prop, attempt_id="att-unc-r").allowed
    assert ev_u.mark_claim_launch_uncertain(
        owner=pu["owner"], device=du["workstation"], grant_request_id="g-unc-r", request_id="mk-unc-r",
    ).allowed
    clk_u.advance(200)  # Past claim expiry (120s)
    ev_u_r = PolicyEvaluator(store=ev_u.store.simulate_restart(), clock=clk_u)
    _refresh_all(ev_u_r, clk_u)
    assert ev_u_r.store.reclaim_expired_claims(clk_u.now_ts) == []
    assert ev_u_r.store.claims["g-unc-r"].reserved_resources["gpus"] == 2
    # Degraded persistence blocks release
    ev_u_r.store.reconciliation_required = True
    ev_u_r.store.degraded_persistence = True
    r_block = ev_u_r.reconcile_uncertain_claim(
        owner=pu["owner"], device=du["workstation"], grant_request_id="g-unc-r",
        confirmed_not_started=True, request_id="rec-unc-blk",
    )
    assert not r_block.allowed and r_block.reason_code == "RECONCILIATION_REQUIRED"
    assert ev_u_r.store.claims["g-unc-r"].reserved_resources["gpus"] == 2
    # Reconcile persistence, then release succeeds
    assert ev_u_r.reconcile_persistence(owner=pu["owner"], device=du["workstation"]).allowed
    r_rel = ev_u_r.reconcile_uncertain_claim(
        owner=pu["owner"], device=du["workstation"], grant_request_id="g-unc-r",
        confirmed_not_started=True, request_id="rec-unc-ok",
    )
    assert r_rel.allowed and r_rel.reason_code == "UNCERTAIN_CLAIM_RELEASED"
    assert ev_u_r.store.claims["g-unc-r"].reserved_resources == {}


# ── Four New 100-Round Alternated Non-Vacuous Concurrency Races (400 Rounds) ─


def test_r5_indep_race_100_coding_agent_complete_vs_safety_interlock_alternated():
    """100 alternated rounds: coding_agent complete_run races safety_interlock -> single atomic terminal state, valid receipt, both winners observed."""
    comp_wins = 0
    il_wins = 0

    for i in range(RACE_ROUNDS):
        ev, clk, p, d = _make_env()
        _start_run(ev, p, d, tag=f"ci-{i}", executor_role="coding_agent", actor=p["coder"], gpus=1)
        assert ev.approve_safety_interlock(
            owner=p["owner"], device=d["workstation"], policy_id=f"il-r-{i}",
            metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
            worker_alias="worker-alpha",
        )[0].allowed
        sample = SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 95.0, clk.now_ts, 10.0)

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha",
                        run_id=f"run-r5rev-ci-{i}",
                        final_state="finished",
                        worker_principal=p["coder"],
                        attempt_id=f"att-r5rev-ci-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_il() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["il"] = ev.evaluate_safety_interlock(
                    worker_principal=p["worker_alpha"], sample=sample
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_comp)
        t1 = threading.Thread(target=do_il)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["il"].allowed is True
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        assert ev.store.verify_start_lineage() == (True, [])
        run_rec = ev.store.runs[f"run-r5rev-ci-{i}"]
        if out["comp"][0] == "ok":
            comp_wins += 1
            assert run_rec["state"] == "finished"
            assert run_rec["terminal_source"] == "authenticated_completion"
            assert run_rec["completed_by"] == "agent-coder-01"
        else:
            il_wins += 1
            assert "RUN_ALREADY_TERMINAL" in out["comp"][1]
            assert run_rec["state"] == "stopped"
            assert run_rec["terminal_source"] == "safety_interlock"
            assert run_rec["completed_by"] == "worker-alpha-id"
            assert run_rec["completion_receipt_id"] == out["il"].receipt.receipt_id

    assert comp_wins > 0 and il_wins > 0


def test_r5_indep_race_100_coding_agent_complete_vs_worker_disconnect_alternated():
    """100 alternated rounds: coding_agent complete_run races worker_disconnect -> either atomic completion or WORKER_DISCONNECTED with zero leak."""
    comp_wins = 0
    disc_wins = 0

    for i in range(RACE_ROUNDS):
        ev, _clk, p, d = _make_env()
        _start_run(ev, p, d, tag=f"cd-{i}", executor_role="coding_agent", actor=p["coder"], gpus=1)

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha",
                        run_id=f"run-r5rev-cd-{i}",
                        final_state="finished",
                        worker_principal=p["coder"],
                        attempt_id=f"att-r5rev-cd-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_disc() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                ev.worker_disconnect("worker-alpha")
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_comp)
        t1 = threading.Thread(target=do_disc)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert ev.store.workers["worker-alpha"].connected is False
        assert ev.store.verify_start_lineage() == (True, [])
        if out["comp"][0] == "ok":
            comp_wins += 1
            assert ev.store.runs[f"run-r5rev-cd-{i}"]["state"] == "finished"
            assert ev.store.workers["worker-alpha"].active_allocations == {}
        else:
            disc_wins += 1
            assert "WORKER_DISCONNECTED" in out["comp"][1]
            assert ev.store.runs[f"run-r5rev-cd-{i}"]["state"] == "started"
            assert f"run-r5rev-cd-{i}" in ev.store.workers["worker-alpha"].active_allocations

    assert comp_wins > 0 and disc_wins > 0


def test_r5_indep_race_100_emergency_stop_vs_worker_disconnect_alternated():
    """100 alternated rounds: owner direct emergency stop races worker_disconnect -> either immediate stop or durable OutstandingOrder; reconnect always leaves zero running jobs."""
    imm_wins = 0
    order_wins = 0

    for i in range(RACE_ROUNDS):
        ev, _clk, p, d = _make_env()
        _start_run(ev, p, d, tag=f"ed-{i}", executor_role="worker", gpus=1)

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_em() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["em"] = ev.issue_direct_emergency(
                    owner=p["owner"], device=d["workstation"], action="stop",
                    target_workers=["worker-alpha"], request_id=f"em-r5ed-{i}",
                    activate_lockdown=False,
                )
            except BaseException as exc:
                errors.append(exc)

        def do_disc() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                ev.worker_disconnect("worker-alpha")
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_em)
        t1 = threading.Thread(target=do_disc)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        st = out["em"][0]
        if st.confirmed:
            imm_wins += 1
            assert st.delivery_state == "acknowledged"
            assert ev.store.runs[f"run-r5rev-ed-{i}"]["terminal_source"] == "direct_emergency"
            assert ev.store.workers["worker-alpha"].active_allocations == {}
        else:
            order_wins += 1
            assert st.delivery_state == "unreachable" and st.order_id is not None
            ev.worker_reconnect("worker-alpha")
            assert ev.store.runs[f"run-r5rev-ed-{i}"]["state"] == "stopped"
            assert ev.store.runs[f"run-r5rev-ed-{i}"]["terminal_source"] == "emergency_order_reconciliation"
            assert ev.store.workers["worker-alpha"].active_allocations == {}

        assert ev.store.verify_start_lineage() == (True, [])

    assert imm_wins > 0 and order_wins > 0


def test_r5_indep_race_100_concurrent_budget_ceiling_authorise_alternated():
    """100 alternated rounds: two concurrent 6 EUR authorise_proposal calls race on a 10 EUR BudgetApproval -> at most one succeeds, cumulative spend never exceeds 10 EUR, both threads win across rounds."""
    t0_wins = 0
    t1_wins = 0

    for i in range(RACE_ROUNDS):
        ev, _clk, p, d = _make_env()
        r_ba, ba = ev.approve_budget(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            project_id="proj-alpha", subject_id=f"j-budrace-{i}",
            max_cost_eur=10.0, budget_approval_id=f"ba-race-{i}",
        )
        assert r_ba.allowed and ba is not None

        prop0 = _sample_proposal(
            proposal_id=f"p-br0-{i}", subject_id=f"j-budrace-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=6.0, gpus=0, cpu_cores=2, memory_gb=4),
        )
        prop1 = _sample_proposal(
            proposal_id=f"p-br1-{i}", subject_id=f"j-budrace-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=6.0, gpus=0, cpu_cores=2, memory_gb=4),
        )

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_auth(slot: str, prop, req_id: str) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out[slot] = ev.authorise_proposal(
                    owner=p["owner"], device=d["workstation"], surface="private_control",
                    proposal=prop, request_id=req_id, budget_approval=ba,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_auth, args=("t0", prop0, f"g-br0-{i}"))
        t1 = threading.Thread(target=do_auth, args=("t1", prop1, f"g-br1-{i}"))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        ok0, g0 = out["t0"]
        ok1, g1 = out["t1"]
        assert (ok0.allowed and not ok1.allowed) or (ok1.allowed and not ok0.allowed)
        assert ev.store.committed_budget_spend(f"ba-race-{i}") == 6.0
        if ok0.allowed:
            t0_wins += 1
            assert g0 is not None and g1 is None and ok1.reason_code == "RESOURCE_COST_EXCEEDED"
        else:
            t1_wins += 1
            assert g1 is not None and g0 is None and ok0.reason_code == "RESOURCE_COST_EXCEEDED"

    assert t0_wins > 0 and t1_wins > 0
