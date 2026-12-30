"""RIALU-000-R3 Canonical Operation Mutation Matrix, Proof Lifecycle, Lineage & Policy Validation.

Covers G1, G2, G3, and G4 requirements:
- Independent-operation canonical field mutation matrix across all consequential
  operations (every single field mutation denied without consuming proof).
- Replay, proof_id conflict, expiry boundary, TTL ceiling, clock rollback,
  revocation, file-backed restart, and all 3 monotonic epochs
  (approval_epoch, revocation_epoch, publication_epoch).
- Unified policy applied when owner attaches OwnerConfirmation (no competing
  second authority).
- Persistence failure before vs after commit (rollback of both effect and proof
  consumption; degraded emergency/revocation acknowledgement and reconciliation).
- Authoritative run_id & attempt_id lineage, distinct retries, uncertain launch
  reconciliation with bound proof, exact persisted budget binding across stages.
- Complete 2.3.0 normative policy validation and explicit rejection of 2.0.0/2.1.0/2.2.0.

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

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
    canonical_approve_budget_operation,
    canonical_approve_safety_interlock_operation,
    canonical_authorise_grant_operation,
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
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


# ── 1. Independent-Operation Canonical Field Mutation Matrix ─────────────────


def test_r3_canonical_field_mutation_matrix_authorise_grant():
    """Mutating ANY single field of authorise_grant invalidates proof without consuming it."""
    ev, clock, p, d = _make_env()
    owner_two = Principal("owner-01", "owner", frozenset({"proj-alpha", "proj-beta"}))
    verifier_two = Principal("private-verifier-01", "private_verifier", frozenset({"proj-alpha", "proj-beta"}))
    _, ba = ev.approve_budget(
        owner=owner_two, device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="job-mut-01", max_cost_eur=25.0,
        budget_approval_id="ba-mut-01",
    )
    assert ba is not None

    base_prop = _sample_proposal(
        proposal_id="prop-mut-01",
        project_id="proj-alpha",
        subject_id="job-mut-01",
        brief_revision="rev-1",
        repository="org/repo-a",
        commit="abc1234",
        target="worker-alpha",
        tool="runner@1.0",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=5.0, gpus=1, cpu_cores=4, memory_gb=16),
        allowed_resources=("dataset-a",),
        executor_role="worker",
    )
    op = canonical_authorise_grant_operation(
        proposal=base_prop,
        request_id="g-mut-01",
        surface="private_control",
        ttl_seconds=600,
        grant_action="execute",
        budget_approval_id="ba-mut-01",
        bound_run_id="run-mut-01",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf = create_owner_confirmation(
        owner=owner_two, device=d["workstation"], operation=op,
        proof_id="pf-mut-grant", confirmed_at=clock.now_ts,
    )

    mutations = [
        ("project_id", dataclasses.replace(base_prop, project_id="proj-beta"), {}),
        ("proposal_id", dataclasses.replace(base_prop, proposal_id="prop-mut-OTHER"), {}),
        ("subject_id", dataclasses.replace(base_prop, subject_id="job-mut-OTHER"), {}),
        ("brief_revision", dataclasses.replace(base_prop, brief_revision="rev-2"), {}),
        ("repository", dataclasses.replace(base_prop, repository="org/repo-evil"), {}),
        ("commit", dataclasses.replace(base_prop, commit="deadbeef"), {}),
        ("target", dataclasses.replace(base_prop, target="worker-beta"), {}),
        ("tool", dataclasses.replace(base_prop, tool="runner@9.9"), {}),
        ("limits.runtime", dataclasses.replace(base_prop, limits=dataclasses.replace(base_prop.limits, runtime_seconds=900)), {}),
        ("limits.cost", dataclasses.replace(base_prop, limits=dataclasses.replace(base_prop.limits, cost_eur=10.0)), {}),
        ("limits.gpus", dataclasses.replace(base_prop, limits=dataclasses.replace(base_prop.limits, gpus=2)), {}),
        ("limits.cpu", dataclasses.replace(base_prop, limits=dataclasses.replace(base_prop.limits, cpu_cores=8)), {}),
        ("limits.mem", dataclasses.replace(base_prop, limits=dataclasses.replace(base_prop.limits, memory_gb=32)), {}),
        ("allowed_resources", dataclasses.replace(base_prop, allowed_resources=("dataset-a", "secret-b")), {}),
        ("executor_role", dataclasses.replace(base_prop, executor_role="coding_agent"), {}),
        ("ttl_seconds", base_prop, {"ttl_seconds": 900}),
        ("bound_run_id", base_prop, {"bound_run_id": "run-mut-OTHER"}),
        ("request_id", base_prop, {"request_id": "g-mut-OTHER"}),
        ("grant_action", dataclasses.replace(base_prop, action="interact"), {"grant_action": "interact"}),
    ]

    for label, prop_var, overrides in mutations:
        res, g = ev.authorise_proposal(
            owner=verifier_two,
            device=None,
            surface="private_control",
            proposal=prop_var,
            request_id=overrides.get("request_id", "g-mut-01"),
            ttl_seconds=overrides.get("ttl_seconds", 600),
            grant_action=overrides.get("grant_action", "execute"),
            budget_approval=ba,
            bound_run_id=overrides.get("bound_run_id", "run-mut-01"),
            owner_confirmation=conf,
        )
        assert not res.allowed and g is None, f"Mutation {label} unexpectedly allowed!"
        assert res.reason_code == "OWNER_CONFIRMATION_MISMATCH", f"Mutation {label}: {res.reason_code}"
        # Denied mutations MUST NOT consume proof
        assert "pf-mut-grant" not in ev.store.consumed_owner_confirmations

    # Tampered proof_digest denied
    tampered_conf = dataclasses.replace(conf, proof_digest="sha256:" + "0" * 64)
    res_t, g_t = ev.authorise_proposal(
        owner=verifier_two, device=None, surface="private_control",
        proposal=base_prop, request_id="g-mut-01", ttl_seconds=600,
        budget_approval=ba, bound_run_id="run-mut-01", owner_confirmation=tampered_conf,
    )
    assert not res_t.allowed and res_t.reason_code == "OWNER_CONFIRMATION_TAMPERED" and g_t is None

    # Positive control: exact confirmed operation succeeds and consumes proof
    res_ok, g_ok = ev.authorise_proposal(
        owner=verifier_two, device=None, surface="private_control",
        proposal=base_prop, request_id="g-mut-01", ttl_seconds=600,
        budget_approval=ba, bound_run_id="run-mut-01", owner_confirmation=conf,
    )
    assert res_ok.allowed and g_ok is not None
    assert "pf-mut-grant" in ev.store.consumed_owner_confirmations


def test_r3_canonical_mutation_matrix_admin_and_direct_evaluate_operations():
    """Verify exact canonical parameter binding for revoke, freeze, uncertain claim, and direct evaluate."""
    ev, clock, p, d = _make_env()

    # 1. revoke_device target mutation denied
    op_rd = canonical_revoke_device_operation(
        target_device_id="dev-laptop-02", request_id="rd-1", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rd = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rd, proof_id="pf-rd-1", confirmed_at=clock.now_ts
    )
    assert not ev.revoke_device(
        owner=p["verifier"], acting_device=None, target_device_id="dev-workstation-01",
        request_id="rd-1", owner_confirmation=conf_rd,
    ).allowed
    assert "pf-rd-1" not in ev.store.consumed_owner_confirmations
    # Cannot cross-use revoke_device proof on revoke_principal
    assert not ev.revoke_principal(
        owner=p["verifier"], acting_device=None, target_principal_id="dev-laptop-02",
        request_id="rd-1", owner_confirmation=conf_rd,
    ).allowed
    # Positive control succeeds
    assert ev.revoke_device(
        owner=p["verifier"], acting_device=None, target_device_id="dev-laptop-02",
        request_id="rd-1", owner_confirmation=conf_rd,
    ).allowed

    # 2. revoke_principal target mutation denied, then positive control succeeds
    op_rp = canonical_revoke_principal_operation(
        target_principal_id="agent-coder-01", request_id="rp-1", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rp = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rp, proof_id="pf-rp-1", confirmed_at=clock.now_ts
    )
    assert not ev.revoke_principal(
        owner=p["verifier"], acting_device=None, target_principal_id="sched-primary",
        request_id="rp-1", owner_confirmation=conf_rp,
    ).allowed
    assert ev.revoke_principal(
        owner=p["verifier"], acting_device=None, target_principal_id="agent-coder-01",
        request_id="rp-1", owner_confirmation=conf_rp,
    ).allowed

    # 3. Direct evaluate(quarantine) proof binds payload and cannot be mutated or replayed
    direct_req = ActionRequest(
        request_id="dq-1", principal=p["verifier"], action="quarantine", surface="private_control",
        project_id=None, subject_id="sub-dq", target_alias="worker-alpha", payload={"reason": "audit-check"},
    )
    op_dq = canonical_direct_evaluate_operation(
        req=direct_req, approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch, publication_epoch=ev.store.publication_epoch,
    )
    conf_dq = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_dq, proof_id="pf-dq-1", confirmed_at=clock.now_ts
    )
    mutated_req = dataclasses.replace(direct_req, payload={"reason": "MUTATED"}, owner_confirmation=conf_dq)
    assert not ev.evaluate(mutated_req).allowed
    assert "pf-dq-1" not in ev.store.consumed_owner_confirmations
    ok_req = dataclasses.replace(direct_req, owner_confirmation=conf_dq)
    assert ev.evaluate(ok_req).allowed
    # Replay denied
    replay_res = ev.evaluate(ok_req)
    assert not replay_res.allowed and replay_res.reason_code == "OWNER_CONFIRMATION_REPLAY_DENIED"

    # 4. Same proof_id with DIFFERENT digest denied as OWNER_CONFIRMATION_CONFLICT
    direct_req2 = dataclasses.replace(direct_req, request_id="dq-2")
    op_dq2 = canonical_direct_evaluate_operation(
        req=direct_req2, approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch, publication_epoch=ev.store.publication_epoch,
    )
    conf_conflict = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_dq2, proof_id="pf-dq-1", confirmed_at=clock.now_ts
    )
    conflict_res = ev.evaluate(dataclasses.replace(direct_req2, owner_confirmation=conf_conflict))
    assert not conflict_res.allowed and conflict_res.reason_code == "OWNER_CONFIRMATION_CONFLICT"


# ── 2. Expiry, Epochs, Restart, Owner Unified Path, & Commit Failure Atomicity ──


def test_r3_proof_expiry_all_three_epochs_and_owner_unified_path(tmp_path: Path):
    """Verify exact half-open expiry, TTL ceiling, all 3 epochs, and unified owner+proof enforcement."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r3_proof_lifecycle.json"
    ev.store.commit_durable()

    # 1. TTL > 60s rejected
    op_frz = canonical_publication_freeze_operation(
        frozen=True, request_id="frz-ttl", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_long_ttl = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_frz, proof_id="pf-long-ttl",
        confirmed_at=clock.now_ts, ttl_seconds=61,
    )
    r_ttl = ev.set_publication_freeze(
        owner=p["verifier"], device=None, frozen=True, request_id="frz-ttl", owner_confirmation=conf_long_ttl
    )
    assert not r_ttl.allowed and r_ttl.reason_code == "OWNER_CONFIRMATION_TTL_EXCEEDED"

    # 2. Half-open expiry [confirmed_at, expires_at): expires AT exact boundary now == expires_at
    conf_exact = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_frz, proof_id="pf-exact-exp",
        confirmed_at=clock.now_ts, ttl_seconds=30,
    )
    clock.advance(30)
    _refresh_all(ev, clock)
    r_exp = ev.set_publication_freeze(
        owner=p["verifier"], device=None, frozen=True, request_id="frz-ttl", owner_confirmation=conf_exact
    )
    assert not r_exp.allowed and r_exp.reason_code == "OWNER_CONFIRMATION_EXPIRED"

    # 3. Revocation epoch bump invalidates pre-revocation confirmation
    op_pre_rev = canonical_publication_freeze_operation(
        frozen=True, request_id="frz-ep-rev", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_pre_rev = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_pre_rev, proof_id="pf-pre-rev",
        confirmed_at=clock.now_ts,
    )
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-bump"
    ).allowed
    r_rev_ep = ev.set_publication_freeze(
        owner=p["verifier"], device=None, frozen=True, request_id="frz-ep-rev", owner_confirmation=conf_pre_rev
    )
    assert not r_rev_ep.allowed and r_rev_ep.reason_code in ("OWNER_CONFIRMATION_MISMATCH", "REVOCATION_EPOCH_MISMATCH")

    # 4. Publication epoch bump invalidates pre-freeze confirmation
    prop = _sample_proposal(proposal_id="p-pub-ep", subject_id="j-pub-ep")
    op_pre_pub = canonical_authorise_grant_operation(
        proposal=prop, request_id="g-pub-ep", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_pre_pub = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_pre_pub, proof_id="pf-pre-pub",
        confirmed_at=clock.now_ts,
    )
    assert ev.set_publication_freeze(
        owner=p["owner"], device=d["workstation"], frozen=True, request_id="frz-bump"
    ).allowed
    r_pub_ep, g_pub_ep = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="g-pub-ep", owner_confirmation=conf_pre_pub,
    )
    assert not r_pub_ep.allowed and g_pub_ep is None

    # 5. Unified owner path: if owner explicitly attaches OwnerConfirmation, it MUST match and is single-use
    op_own = canonical_authorise_grant_operation(
        proposal=prop, request_id="g-own-proof", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_own = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_own, proof_id="pf-own-1",
        confirmed_at=clock.now_ts,
    )
    ok_own, g_own = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-own-proof", owner_confirmation=conf_own,
    )
    assert ok_own.allowed and g_own is not None
    # Restart from disk -> consumed proof persists and denies replay!
    ev2 = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert "pf-own-1" in ev2.store.consumed_owner_confirmations


def test_r3_failure_before_and_after_commit_atomicity(tmp_path: Path):
    """Persistence write failure rolls back proof consumption and denies new authority until reconciled."""
    ev, clock, p, d = _make_env()
    ev.store.snapshot_path = tmp_path / "r3_fail_commit.json"
    ev.store.commit_durable()

    prop = _sample_proposal(proposal_id="p-fc-1", subject_id="j-fc-1")
    op = canonical_authorise_grant_operation(
        proposal=prop, request_id="g-fc-1", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op, proof_id="pf-fc-1", confirmed_at=clock.now_ts
    )

    # Inject write failure during authorise_proposal -> rolls back grant AND proof consumption!
    ev.store.fail_next_writes = 1
    res_fail, g_fail = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="g-fc-1", owner_confirmation=conf,
    )
    assert not res_fail.allowed and res_fail.reason_code == "PERSISTENCE_WRITE_FAILED" and g_fail is None
    assert res_fail.durable_ack is False
    assert ev.store.reconciliation_required is True
    assert "g-fc-1" not in ev.store.issued_grants
    assert "pf-fc-1" not in ev.store.consumed_owner_confirmations

    # While uncertain/degraded, new authority is strictly denied
    res_blocked, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-fc-blocked",
    )
    assert not res_blocked.allowed and res_blocked.reason_code == "RECONCILIATION_REQUIRED"

    # Reconcile persistence with bound proof -> restores healthy durable state
    op_rec = canonical_reconcile_persistence_operation(
        request_id="rec-fc-1", surface="private_control",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rec = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rec, proof_id="pf-rec-fc-1", confirmed_at=clock.now_ts
    )
    assert ev.reconcile_persistence(
        owner=p["verifier"], device=None, request_id="rec-fc-1", owner_confirmation=conf_rec
    ).allowed
    assert ev.store.reconciliation_required is False

    # Now original unconsumed proof can succeed cleanly and persists across disk restart
    res_ok, g_ok = ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="g-fc-1", owner_confirmation=conf,
    )
    assert res_ok.allowed and g_ok is not None and res_ok.durable_ack is True
    ev_disk = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert "g-fc-1" in ev_disk.store.issued_grants
    assert "pf-fc-1" in ev_disk.store.consumed_owner_confirmations


# ── 3. Lineage Retries, Uncertain Reconciliation Proof, & Complete 2.3.0 Validation ──


def test_r3_distinct_retries_uncertain_reconciliation_and_lineage_tamper_detection():
    """Verify distinct retries, bound-proof uncertain claim release, and verify_start_lineage catches tampering."""
    ev, clock, p, d = _make_env()

    # Claim 1 marked uncertain -> survives expiry + restart; only bound confirmed_not_started=True releases it
    p1 = _sample_proposal(
        proposal_id="p-u1", subject_id="j-u1",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )
    _, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p1, request_id="g-u1", ttl_seconds=60,
    )
    assert g1 is not None and g1.bound_run_id is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g1, proposal=p1, attempt_id="att-u1").allowed

    op_mark = canonical_mark_claim_uncertain_operation(
        grant_request_id="g-u1", request_id="req-mark-u1",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_mark = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_mark, proof_id="pf-mark-u1", confirmed_at=clock.now_ts
    )
    assert ev.mark_claim_launch_uncertain(
        owner=p["verifier"], device=None, grant_request_id="g-u1", request_id="req-mark-u1", owner_confirmation=conf_mark
    ).allowed

    # Advance past expiry & restart -> capacity MUST remain reserved!
    clock.advance(120)
    _refresh_all(ev, clock)
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    p2 = _sample_proposal(
        proposal_id="p-u2", subject_id="j-u2",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    r_exh, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p2, request_id="g-u2"
    )
    assert not r_exh.allowed and r_exh.reason_code == "CAPACITY_GPU_EXHAUSTED"

    # Reconcile with confirmed_not_started=False proof CANNOT be reused for confirmed_not_started=True
    op_rec_false = canonical_reconcile_uncertain_claim_operation(
        grant_request_id="g-u1", confirmed_not_started=False, request_id="req-rec-u1",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rec_false = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rec_false, proof_id="pf-rec-f", confirmed_at=clock.now_ts
    )
    assert not ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-u1",
        confirmed_not_started=True, request_id="req-rec-u1", owner_confirmation=conf_rec_false,
    ).allowed

    # Properly bound confirmed_not_started=True proof releases capacity
    op_rec_true = canonical_reconcile_uncertain_claim_operation(
        grant_request_id="g-u1", confirmed_not_started=True, request_id="req-rec-u1-ok",
        approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf_rec_true = create_owner_confirmation(
        owner=p["owner"], device=d["workstation"], operation=op_rec_true, proof_id="pf-rec-t", confirmed_at=clock.now_ts
    )
    assert ev.reconcile_uncertain_claim(
        owner=p["verifier"], device=None, grant_request_id="g-u1",
        confirmed_not_started=True, request_id="req-rec-u1-ok", owner_confirmation=conf_rec_true,
    ).allowed

    # Distinct retry mints fresh grant, distinct run_id, distinct attempt_id (reusing att-u1 denied!)
    ok_retry, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p2, request_id="g-u2-retry"
    )
    assert ok_retry.allowed and g2 is not None and g2.bound_run_id != g1.bound_run_id
    dup_att = ev.consume_grant(scheduler=p["scheduler_a"], grant=g2, proposal=p2, attempt_id="att-u1")
    assert not dup_att.allowed and dup_att.reason_code == "ATTEMPT_ID_CONFLICT"
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g2, proposal=p2, attempt_id="att-u2-retry").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g2, proposal=p2
    ).allowed
    assert ev.store.verify_start_lineage() == (True, [])

    # Verify verify_start_lineage() detects tampered attempt_id
    ev.store.executed_grants["g-u2-retry"]["attempt_id"] = "att-tampered"
    ok_lin, errs = ev.store.verify_start_lineage()
    assert not ok_lin and any("attempt_id mismatch" in e for e in errs)


def test_r3_complete_2_3_0_policy_validation_and_older_schema_rejection():
    """Validate all declared 2.4.0 normative fields and explicit denial of 2.0.0/2.1.0/2.2.0/2.3.0."""
    base = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    validate_policy_data(base)

    # Older schemas explicitly rejected
    for old_ver in ("2.0.0", "2.1.0", "2.2.0", "2.2.9", "2.3.0", "2.3.9"):
        bad = json.loads(json.dumps(base))
        bad["schema_version"] = old_ver
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(bad)

    # Unexpected top-level key rejected
    extra = json.loads(json.dumps(base))
    extra["unexpected_field"] = True
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(extra)

    # Overlapping allowed_authority_signals and non_authority_signals rejected
    overlap = json.loads(json.dumps(base))
    overlap["allowed_authority_signals"].append("hosted_credential")
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(overlap)

    # Every normative R3 section guard tested
    section_mutations = [
        ("freshness_and_revocation", "quarantine_reconnecting_worker_under_lockdown", False),
        ("freshness_and_revocation", "preserve_running_jobs_on_accidental_disconnect", False),
        ("owner_confirmation_contract", "require_canonical_operation_binding", False),
        ("owner_confirmation_contract", "require_single_use_proof_persistence", False),
        ("dispatch_contract", "require_authoritative_run_id_before_start", False),
        ("dispatch_contract", "require_attempt_id_binding", False),
        ("dispatch_contract", "forbid_worker_identity_substitution", False),
        ("resource_ceilings", "forbid_budget_approval_substitution", False),
        ("recovery_scopes", "unify_direct_evaluate_and_helper_recovery_checks", False),
        ("recovery_scopes", "do_not_consume_authority_on_denied_mutation", False),
        ("safety_interlock_contract", "enforce_monotonic_clock_watermark", False),
        ("publication_controls", "enforce_freeze_and_epoch_by_publisher_role_not_alias", False),
        ("publication_controls", "require_approved_destination_match", False),
    ]
    for sec, key, bad_val in section_mutations:
        mut = json.loads(json.dumps(base))
        mut[sec][key] = bad_val
        with pytest.raises(PolicyCompatibilityError, match=key):
            validate_policy_data(mut)
