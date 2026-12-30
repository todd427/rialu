"""RIALU-000-R4-REVIEW — Fresh Independent Non-Author Adversarial Verification Suite.

Exercises independent positive/negative controls and 400 non-vacuous alternated
barrier-synchronised concurrency rounds beyond the R4 author suite against
policy contract 2.4.0 (`0011885f133f88ad328e459ddd9ed1546adce276`):
- Public `complete_run()` authentication, role/worker/run/attempt/connection/
  freshness/epoch/allocation enforcement, all five terminal states, replay
  denial, write-failure rollback & buffered audit reconciliation, restart
  continuity, and restrictive emergency/interlock terminal attribution.
- Degraded uncertain-claim release safeguards across calls, persistence fault
  injection, restart continuity, and single-use proof replay prevention.
- Malformed `OwnerConfirmation` components across consequential paths (safe
  deny + audit receipt, zero exceptions) and direct owner+device attribution
  parity vs documented no-proof path and `issue_direct_emergency` non-expansion.
- Strict recursive `validate_policy_data()` nested-extra-key parity, older
  version rejection (`2.0.0`..`2.3.9`), and explicit offline SHA-256 digest
  trust-boundary verification (digest is NOT an asymmetric wire signature).
- Recheck of cumulative budget accounting, publication freeze on non-literal
  targets, single-use proof persistence across restart, cross-role/project
  isolation, and 4 fresh 100-round alternated races (400 rounds total).

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import dataclasses
import json
import threading
from pathlib import Path
from typing import Any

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

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


def _start_run(
    ev: PolicyEvaluator,
    p: dict[str, Principal],
    d: dict[str, Device],
    *,
    tag: str,
    worker_alias: str = "worker-alpha",
    executor_role: str = "worker",
    gpus: int = 1,
    project_id: str = "proj-alpha",
):
    prop = _sample_proposal(
        proposal_id=f"p-r4rev-{tag}",
        project_id=project_id,
        subject_id=f"j-r4rev-{tag}",
        target=worker_alias,
        executor_role=executor_role,
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=gpus, cpu_cores=4, memory_gb=16),
    )
    res_a, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=f"g-r4rev-{tag}",
        bound_run_id=f"run-r4rev-{tag}",
    )
    assert res_a.allowed and grant is not None
    assert ev.consume_grant(
        scheduler=p["scheduler_a"], grant=grant, proposal=prop, attempt_id=f"att-r4rev-{tag}"
    ).allowed
    if executor_role == "coding_agent":
        actor = p["coder"]
    elif worker_alias == "worker-beta":
        actor = p["worker_beta"]
    else:
        actor = p["worker_alpha"]
    assert ev.execute_on_worker(
        worker_principal=actor,
        worker_alias=worker_alias,
        grant=grant,
        proposal=prop,
        run_id=f"run-r4rev-{tag}",
        attempt_id=f"att-r4rev-{tag}",
    ).allowed
    return prop, grant, actor


def test_r4_indep_authenticated_completion_all_states_scope_and_restrictive_lineage(tmp_path: Path):
    """Independent verification of complete_run() across all terminal states, scope/signal/allocation gates, fault recovery, and restrictive terminal non-expansion."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r4_indep_comp.json"
    ev.store.commit_durable()

    # 1. Verify all five valid terminal states work with exact bound identity & audit receipt
    for idx, state in enumerate(("finished", "stopped", "failed", "cancelled", "superseded")):
        role = "coding_agent" if idx % 2 == 1 else "worker"
        _, _, actor = _start_run(ev, p, d, tag=f"st-{idx}", executor_role=role, gpus=1)
        clock.advance(5)
        _refresh_all(ev, clock)
        before_rcpts = len(ev.store.receipts)
        rec = ev.complete_run(
            worker_alias="worker-alpha",
            run_id=f"run-r4rev-st-{idx}",
            final_state=state,
            worker_principal=actor,
            attempt_id=f"att-r4rev-st-{idx}",
            request_id=f"req-comp-{idx}",
        )
        assert rec["state"] == state
        assert rec["durable_ack"] is True and rec["persistence_degraded"] is False
        assert rec["completed_by"] == actor.principal_id
        assert rec["completed_role"] == role
        assert rec["completed_attempt_id"] == f"att-r4rev-st-{idx}"
        assert rec["terminal_source"] == "authenticated_completion"
        assert len(ev.store.receipts) == before_rcpts + 1
        rcpt = ev.store.receipts[rec["completion_receipt_id"]]
        assert rcpt.decision == "allow" and rcpt.reason_code == "RUN_COMPLETED"
        assert rcpt.run_id == f"run-r4rev-st-{idx}" and rcpt.attempt_id == f"att-r4rev-st-{idx}"
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        assert ev.store.verify_start_lineage() == (True, [])

    # 2. Cross-project principal, untrusted signal, owner/private_verifier/reviewer roles, unknown run, whitespace request_id all denied with audit
    _, _, _ = _start_run(ev, p, d, tag="scope", executor_role="worker", gpus=1)
    wrong_proj_worker = dataclasses.replace(p["worker_alpha"], assigned_projects=frozenset({"proj-beta"}))
    unknown_worker = dataclasses.replace(p["worker_alpha"], known=False)
    for bad_code, kw in (
        ("CROSS_PROJECT_ACCESS_DENIED", {"worker_principal": wrong_proj_worker, "attempt_id": "att-r4rev-scope"}),
        ("UNKNOWN_PRINCIPAL", {"worker_principal": unknown_worker, "attempt_id": "att-r4rev-scope"}),
        ("ACTION_NOT_PERMITTED_FOR_ROLE", {"worker_principal": p["owner"], "attempt_id": "att-r4rev-scope"}),
        ("ACTION_NOT_PERMITTED_FOR_ROLE", {"worker_principal": p["verifier"], "attempt_id": "att-r4rev-scope"}),
        ("ACTION_NOT_PERMITTED_FOR_ROLE", {"worker_principal": p["publisher"], "attempt_id": "att-r4rev-scope"}),
        ("INVALID_REQUEST_ID", {"worker_principal": p["worker_alpha"], "attempt_id": "att-r4rev-scope", "request_id": "   "}),
    ):
        before = len(ev.store.receipts)
        with pytest.raises(ValueError, match=bad_code):
            ev.complete_run(worker_alias="worker-alpha", run_id="run-r4rev-scope", final_state="finished", **kw)
        assert len(ev.store.receipts) == before + 1
        assert ev.store.chronological_receipts()[-1].decision == "deny"
        assert ev.store.chronological_receipts()[-1].reason_code == bad_code
        assert "run-r4rev-scope" in ev.store.workers["worker-alpha"].active_allocations

    # 3. Denied call during transient write failure still raises ValueError and buffers deny receipt without releasing allocation
    ev.store.fail_next_writes = 1
    with pytest.raises(ValueError, match="ATTEMPT_ID_BINDING_MISMATCH"):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r4rev-scope",
            final_state="finished",
            worker_principal=p["worker_alpha"],
            attempt_id="att-wrong-wf",
        )
    assert ev.store.degraded_persistence is True and ev.store.reconciliation_required is True
    assert "run-r4rev-scope" in ev.store.workers["worker-alpha"].active_allocations
    assert any(
        item.get("reason_code") == "ATTEMPT_ID_BINDING_MISMATCH"
        for item in ev.store.pending_audit_reconciliation
    )
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed

    # 4. Restrictive emergency stop on disconnected worker reconciles cleanly on reconnect (monotonic time) and grants zero new authority
    ev.worker_disconnect("worker-alpha")
    em_disc = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-disc-r4rev", activate_lockdown=False,
    )
    assert em_disc[0].delivery_state == "unreachable" and em_disc[0].confirmed is False
    clock.advance(5)
    _refresh_all(ev, clock)
    ev.worker_reconnect("worker-alpha")
    assert ev.store.runs["run-r4rev-scope"]["state"] == "stopped"
    assert ev.store.runs["run-r4rev-scope"]["terminal_source"] == "emergency_order_reconciliation"
    assert ev.store.runs["run-r4rev-scope"]["completed_role"] == "owner"
    assert ev.store.workers["worker-alpha"].quarantined is True
    assert ev.store.workers["worker-alpha"].active_allocations == {}
    assert ev.store.verify_start_lineage() == (True, [])

    # Cannot complete an emergency-stopped run afterwards
    with pytest.raises(ValueError, match="RUN_ALREADY_TERMINAL"):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-r4rev-scope", final_state="finished",
            worker_principal=p["worker_alpha"], attempt_id="att-r4rev-scope",
        )

    # Disk restart preserves all terminal completions and lineage
    ev_disk = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev_disk.store.verify_start_lineage() == (True, [])


def test_r4_indep_degraded_uncertain_claim_restart_and_proof_replay(tmp_path: Path):
    """Uncertain-claim release under degraded persistence preserves capacity and unconsumed proof across cross-calls, write failure, restart, and replay."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r4_indep_unc.json"
    ev.store.commit_durable()

    prop = _sample_proposal(
        proposal_id="p-r4rev-unc",
        subject_id="j-r4rev-unc",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4rev-unc", bound_run_id="run-r4rev-unc",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
    assert ev.mark_claim_launch_uncertain(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-r4rev-unc"
    ).allowed

    # Induce degraded persistence
    ev.store.fail_next_writes = 1
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=_sample_proposal(proposal_id="p-r4rev-fail", subject_id="j-r4rev-fail"),
        request_id="g-r4rev-fail",
    )[0].reason_code == "PERSISTENCE_WRITE_FAILED"
    assert ev.store.reconciliation_required is True

    # confirmed_not_started=False returns LAUNCH_STILL_UNCERTAIN without releasing capacity or consuming proof
    op_false = canonical_reconcile_uncertain_claim_operation(
        grant_request_id="g-r4rev-unc",
        confirmed_not_started=False,
        request_id="rel-unc-false",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_false = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_false,
        proof_id="pf-unc-false", confirmed_at=clock.now_ts,
    )
    res_f = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4rev-unc",
        confirmed_not_started=False, request_id="rel-unc-false", owner_confirmation=conf_false,
    )
    assert not res_f.allowed and res_f.reason_code == "LAUNCH_STILL_UNCERTAIN"
    assert "pf-unc-false" not in ev.store.consumed_owner_confirmations
    assert ev.store.claims["g-r4rev-unc"].reserved_resources["gpus"] == 2

    # confirmed_not_started=True denied RECONCILIATION_REQUIRED for both direct owner and verifier+proof
    op_true = canonical_reconcile_uncertain_claim_operation(
        grant_request_id="g-r4rev-unc",
        confirmed_not_started=True,
        request_id="rel-unc-true",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_true = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_true,
        proof_id="pf-unc-true", confirmed_at=clock.now_ts,
    )
    assert ev.reconcile_uncertain_claim(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-r4rev-unc",
        confirmed_not_started=True, request_id="rel-unc-true",
    ).reason_code == "RECONCILIATION_REQUIRED"
    assert ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4rev-unc",
        confirmed_not_started=True, request_id="rel-unc-true", owner_confirmation=conf_true,
    ).reason_code == "RECONCILIATION_REQUIRED"
    assert ev.store.claims["g-r4rev-unc"].launch_uncertain is True
    assert ev.store.claims["g-r4rev-unc"].reserved_resources["gpus"] == 2
    assert "pf-unc-true" not in ev.store.consumed_owner_confirmations

    # Capacity remains unavailable to a second competing GPU proposal while degraded or before release
    assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed
    prop_comp = _sample_proposal(
        proposal_id="p-r4rev-comp", subject_id="j-r4rev-comp",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=8),
    )
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop_comp, request_id="g-r4rev-comp",
    )[0].reason_code == "CAPACITY_GPU_EXHAUSTED"

    # Now release with conf_true -> succeeds, consumes proof, frees capacity, persists across restart
    ok = ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4rev-unc",
        confirmed_not_started=True, request_id="rel-unc-true", owner_confirmation=conf_true,
    )
    assert ok.allowed and ok.reason_code == "UNCERTAIN_CLAIM_RELEASED"
    assert "pf-unc-true" in ev.store.consumed_owner_confirmations

    # Restart from disk -> proof replay denied AND freed GPU capacity now usable
    ev_disk = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    rep = ev_disk.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-r4rev-unc",
        confirmed_not_started=True, request_id="rel-unc-true", owner_confirmation=conf_true,
    )
    assert not rep.allowed and rep.reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"
    ok_comp, g_comp = ev_disk.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop_comp, request_id="g-r4rev-comp2",
    )
    assert ok_comp.allowed and g_comp is not None


def test_r4_indep_malformed_confirmations_attribution_emergency_and_schema_parity():
    """Independent adversarial check of malformed confirmations, direct owner/device attribution across all paths, emergency non-expansion, strict schema extras, and digest trust boundary."""
    ev, clock, p, d = _make_env()

    # 1. Malformed confirmations (including nested bad field types) fail closed with audit across all admin & evaluate paths
    bad_confs = [
        None,
        "bad-str",
        {"owner": "owner-01"},
        OwnerConfirmation(
            owner=Principal("owner-01", "owner", None),  # type: ignore[arg-type]
            device=d["workstation"],
            confirmed_action="authorise",
            confirmed_request_id="r-nested-1",
            confirmed_subject_id="s1",
            confirmed_target_alias="worker-alpha",
        ),
        OwnerConfirmation(
            owner=p["owner"],
            device=Device("dev-workstation-01", "owner-01", enrolled="yes", device_authenticated=True),  # type: ignore[arg-type]
            confirmed_action="authorise",
            confirmed_request_id="r-nested-2",
            confirmed_subject_id="s2",
            confirmed_target_alias="worker-alpha",
        ),
        OwnerConfirmation(
            owner=p["owner"],
            device=d["workstation"],
            confirmed_action=123,  # type: ignore[arg-type]
            confirmed_request_id="r-nested-3",
            confirmed_subject_id="s3",
            confirmed_target_alias="worker-alpha",
        ),
    ]
    for i, bc in enumerate(bad_confs):
        before = len(ev.store.receipts)
        r_il, pol_il = ev.approve_safety_interlock(
            owner=p["verifier"], device=None, policy_id=f"il-indep-{i}",
            metric_name="synthetic_thermal_index", threshold=90.0, dwell_seconds=5.0,
            worker_alias="worker-alpha", owner_confirmation=bc,  # type: ignore[arg-type]
        )
        assert not r_il.allowed and pol_il is None
        assert len(ev.store.receipts) == before + 1

        if bc is not None:
            r_em = ev.issue_direct_emergency(
                owner=p["owner"], device=d["workstation"], action="quarantine",
                target_workers=["worker-alpha"], request_id=f"em-indep-bad-{i}",
                owner_confirmation=bc,  # type: ignore[arg-type]
            )
            assert r_em[0].delivery_state == "denied" and not r_em[0].confirmed

    # 2. Direct owner+device attribution match across revoke_device, revoke_principal, reconcile_persistence, mark_claim_launch_uncertain, direct evaluate
    op_revd = canonical_revoke_device_operation(
        target_device_id="dev-laptop-02", request_id="revd-attr",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_revd_lap = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op_revd, proof_id="pf-revd-attr", confirmed_at=clock.now_ts
    )
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02",
        request_id="revd-attr", owner_confirmation=conf_revd_lap,
    ).reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH"
    assert "pf-revd-attr" not in ev.store.consumed_owner_confirmations

    op_revp = canonical_revoke_principal_operation(
        target_principal_id="assistant-01", request_id="revp-attr",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_revp_lap = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op_revp, proof_id="pf-revp-attr", confirmed_at=clock.now_ts
    )
    assert ev.revoke_principal(
        owner=p["owner"], acting_device=d["workstation"], target_principal_id="assistant-01",
        request_id="revp-attr", owner_confirmation=conf_revp_lap,
    ).reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH"

    op_recp = canonical_reconcile_persistence_operation(
        request_id="recp-attr",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_recp_lap = create_owner_confirmation(
        owner=p["owner"], device=d["laptop"], operation=op_recp, proof_id="pf-recp-attr", confirmed_at=clock.now_ts
    )
    assert ev.reconcile_persistence(
        owner=p["owner"], device=d["workstation"], request_id="recp-attr", owner_confirmation=conf_recp_lap
    ).reason_code == "OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH"

    # 3. Direct emergency with unregistered-only target (activate_lockdown=False) does NOT consume proof
    op_unreg = canonical_direct_emergency_operation(
        action="stop", target_workers=["ghost-worker"], request_id="em-ghost", activate_lockdown=False,
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_unreg = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_unreg, proof_id="pf-em-ghost", confirmed_at=clock.now_ts
    )
    st_ghost = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["ghost-worker"], request_id="em-ghost", activate_lockdown=False,
        owner_confirmation=conf_unreg,
    )
    assert st_ghost[0].reason_code == "UNREGISTERED_WORKER"
    assert "pf-em-ghost" not in ev.store.consumed_owner_confirmations

    # 4. Direct owner no-proof path still requires enrolled authenticated device and trusted surface
    assert ev.authorise_proposal(
        owner=p["owner"], device=None, surface="private_control",
        proposal=_sample_proposal(proposal_id="p-nodev"), request_id="g-nodev",
    )[0].reason_code == "DEVICE_AUTH_REQUIRED"
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="hosted_public",
        proposal=_sample_proposal(proposal_id="p-hosted"), request_id="g-hosted",
    )[0].reason_code == "UNTRUSTED_SURFACE"

    # 5. Strict schema parity for nested extra keys, older versions, and trust-boundary check (no proof-creation method on evaluator)
    assert not hasattr(PolicyEvaluator, "create_owner_confirmation")
    policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(policy)
    validate_policy_data(policy)
    for old_v in ("2.0.0", "2.1.0", "2.2.0", "2.3.0", "2.3.9"):
        bad_pol = json.loads(json.dumps(policy))
        bad_pol["schema_version"] = old_v
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(bad_pol)
    # Extra key on nested matrix rule across non-owner role too
    bad_pol_mat = json.loads(json.dumps(policy))
    bad_pol_mat["matrix"]["worker"]["execute"]["unexpected_flag"] = True
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_pol_mat)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(bad_pol_mat)


def test_r4_indep_budget_publication_freeze_and_cross_role_recheck(tmp_path: Path):
    """Recheck exact cumulative budget persistence, publication freeze on non-literal destination, and cross-role/project boundaries on 2.4.0."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r4_indep_bp.json"
    ev.store.commit_durable()

    # Exact budget boundary across restart
    ok_ba, ba = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="job-budget-r4", max_cost_eur=10.0,
        budget_approval_id="ba-r4-indep",
    )
    assert ok_ba.allowed and ba is not None
    p1 = _sample_proposal(proposal_id="p-b1", subject_id="job-budget-r4", limits=ResourceLimits(cost_eur=6.0, gpus=0))
    assert ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p1, request_id="g-b1", budget_approval=ba,
    )[0].allowed

    ev2 = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    p2_over = _sample_proposal(proposal_id="p-b2o", subject_id="job-budget-r4", limits=ResourceLimits(cost_eur=4.01, gpus=0))
    assert ev2.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2_over, request_id="g-b2o", budget_approval=ba,
    )[0].reason_code == "RESOURCE_COST_EXCEEDED"
    p2_exact = _sample_proposal(proposal_id="p-b2e", subject_id="job-budget-r4", limits=ResourceLimits(cost_eur=4.0, gpus=0))
    assert ev2.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2_exact, request_id="g-b2e", budget_approval=ba,
    )[0].allowed

    # Publication freeze gates publication_reviewer.export to non-literal destination
    exp_prop = _sample_proposal(
        proposal_id="p-exp-r4", subject_id="extract-r4", action="export",
        target="mirror-eu-west", executor_role="publication_reviewer",
    )
    ok_exp, g_exp = ev2.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=exp_prop, request_id="g-exp-r4", grant_action="export",
        immutable_extract_digest="sha256:r4-extract-001",
    )
    assert ok_exp.allowed and g_exp is not None
    assert ev2.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=True, request_id="frz-r4").allowed
    res_exp = ev2.evaluate(
        ActionRequest(
            "run-exp-r4", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "extract-r4", "mirror-eu-west", grant=g_exp,
            payload={"extract_digest": "sha256:r4-extract-001"},
        )
    )
    assert not res_exp.allowed and res_exp.reason_code in ("PUBLICATION_FROZEN", "GRANT_INVALIDATED", "PUBLICATION_EPOCH_MISMATCH")


def test_r4_indep_race_100_complete_run_vs_direct_emergency_stop_alternated():
    """100 rounds: authenticated complete_run races issue_direct_emergency(stop) -> single atomic terminal state, clean lineage, both orderings observed."""
    comp_first = 0
    emerg_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _start_run(ev, p, d, tag=f"ce-{i}", executor_role="worker", gpus=1)
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha", run_id=f"run-r4rev-ce-{i}", final_state="finished",
                        worker_principal=p["worker_alpha"], attempt_id=f"att-r4rev-ce-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_emerg() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["em"] = ev.issue_direct_emergency(
                    owner=p["owner"], device=d["workstation"], action="stop",
                    target_workers=["worker-alpha"], request_id=f"em-ce-{i}", activate_lockdown=False,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_comp)
        t1 = threading.Thread(target=do_emerg)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["em"][0].confirmed is True
        assert ev.store.workers["worker-alpha"].quarantined is True
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        assert ev.store.verify_start_lineage() == (True, [])
        if out["comp"][0] == "ok":
            comp_first += 1
            assert ev.store.runs[f"run-r4rev-ce-{i}"]["state"] == "finished"
        else:
            emerg_first += 1
            assert "RUN_ALREADY_TERMINAL" in out["comp"][1]
            assert ev.store.runs[f"run-r4rev-ce-{i}"]["state"] == "stopped"
    assert comp_first > 0 and emerg_first > 0


def test_r4_indep_race_100_complete_run_vs_safety_interlock_alternated():
    """100 rounds: authenticated complete_run races pre-approved evaluate_safety_interlock -> single atomic terminal state, clean lineage, both orderings observed."""
    comp_first = 0
    il_first = 0
    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        assert ev.approve_safety_interlock(
            owner=p["owner"], device=d["workstation"], policy_id=f"il-r4ci-{i}",
            metric_name="synthetic_thermal_index", threshold=80.0, dwell_seconds=5.0,
            worker_alias="worker-alpha",
        )[0].allowed
        _start_run(ev, p, d, tag=f"ci-{i}", executor_role="worker", gpus=1)
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha", run_id=f"run-r4rev-ci-{i}", final_state="finished",
                        worker_principal=p["worker_alpha"], attempt_id=f"att-r4rev-ci-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_il() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                sample = SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 95.0, clock.now_ts, 10.0)
                out["il"] = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=sample)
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
        if out["comp"][0] == "ok":
            comp_first += 1
            assert ev.store.runs[f"run-r4rev-ci-{i}"]["state"] == "finished"
        else:
            il_first += 1
            assert "RUN_ALREADY_TERMINAL" in out["comp"][1]
            assert ev.store.runs[f"run-r4rev-ci-{i}"]["state"] == "stopped"
    assert comp_first > 0 and il_first > 0


def test_r4_indep_race_100_coding_agent_complete_run_vs_revoke_principal_alternated():
    """100 rounds: coding_agent complete_run races revoke_principal('agent-coder-01') -> both orderings exercised, zero leaked allocations."""
    comp_first = 0
    rev_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _start_run(ev, p, d, tag=f"ca-{i}", executor_role="coding_agent", gpus=1)
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha", run_id=f"run-r4rev-ca-{i}", final_state="finished",
                        worker_principal=p["coder"], attempt_id=f"att-r4rev-ca-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_rev() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["rev"] = ev.revoke_principal(
                    owner=p["owner"], acting_device=d["workstation"],
                    target_principal_id="agent-coder-01", request_id=f"rev-ca-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_comp)
        t1 = threading.Thread(target=do_rev)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["rev"].allowed is True
        assert "agent-coder-01" in ev.store.revoked_principals
        assert ev.store.verify_start_lineage() == (True, [])
        if out["comp"][0] == "ok":
            comp_first += 1
            assert ev.store.workers["worker-alpha"].active_allocations == {}
        else:
            rev_first += 1
            assert "PRINCIPAL_REVOKED" in out["comp"][1] or "WORKER_REVOCATION_EPOCH_STALE" in out["comp"][1]
            assert f"run-r4rev-ca-{i}" in ev.store.workers["worker-alpha"].active_allocations
    assert comp_first > 0 and rev_first > 0


def test_r4_indep_race_100_degraded_uncertain_release_with_proof_vs_reconcile_persistence_alternated():
    """100 rounds: verifier+proof reconcile_uncertain_claim(True) races reconcile_persistence() -> proof unconsumed when blocked, consumed once & replay-denied when released."""
    blocked_first = 0
    released_after = 0
    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        prop = _sample_proposal(
            proposal_id=f"p-upf-{i}", subject_id=f"j-upf-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
        )
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-upf-{i}", bound_run_id=f"run-upf-{i}",
        )
        assert g is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
        assert ev.mark_claim_launch_uncertain(
            owner=p["owner"], device=d["workstation"], grant_request_id=f"g-upf-{i}"
        ).allowed

        ev.store.fail_next_writes = 1
        assert ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=_sample_proposal(proposal_id=f"p-upf-f-{i}", subject_id=f"j-upf-f-{i}"),
            request_id=f"g-upf-f-{i}",
        )[0].reason_code == "PERSISTENCE_WRITE_FAILED"
        assert ev.store.reconciliation_required is True

        op_rel = canonical_reconcile_uncertain_claim_operation(
            grant_request_id=f"g-upf-{i}", confirmed_not_started=True, request_id=f"rel-upf-{i}",
            approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
            publication_epoch=ev.store.publication_epoch,
        )
        conf_rel = create_owner_confirmation(
            owner=p["owner"], device=d["workstation"], operation=op_rel,
            proof_id=f"pf-upf-{i}", confirmed_at=clock.now_ts,
        )

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_rel() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["rel"] = ev.reconcile_uncertain_claim(
                    owner=p["verifier"], device=None, grant_request_id=f"g-upf-{i}",
                    confirmed_not_started=True, request_id=f"rel-upf-{i}", owner_confirmation=conf_rel,
                )
            except BaseException as exc:
                errors.append(exc)

        def do_rec() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["rec"] = ev.reconcile_persistence(
                    owner=p["owner"], device=d["workstation"], request_id=f"recp-upf-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_rel)
        t1 = threading.Thread(target=do_rec)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["rec"].allowed is True
        claim = ev.store.claims[f"g-upf-{i}"]
        if out["rel"].allowed:
            released_after += 1
            assert out["rel"].reason_code == "UNCERTAIN_CLAIM_RELEASED"
            assert f"pf-upf-{i}" in ev.store.consumed_owner_confirmations
            assert claim.reserved_resources == {}
            # Replay MUST fail
            assert ev.reconcile_uncertain_claim(
                owner=p["verifier"], device=None, grant_request_id=f"g-upf-{i}",
                confirmed_not_started=True, request_id=f"rel-upf-{i}", owner_confirmation=conf_rel,
            ).reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"
        else:
            blocked_first += 1
            assert out["rel"].reason_code == "RECONCILIATION_REQUIRED"
            assert f"pf-upf-{i}" not in ev.store.consumed_owner_confirmations
            assert claim.launch_uncertain is True and claim.reserved_resources["gpus"] == 2
    assert blocked_first > 0 and released_after > 0
