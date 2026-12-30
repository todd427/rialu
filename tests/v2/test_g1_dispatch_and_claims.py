"""RIALU-000-R1 Gate G1 tests — Require Timire's claim at the worker.

Verifies the full sequence:
  held proposal -> independent approval -> one Timire claim -> worker recheck -> one recorded start
and every denial, identity mapping, payload binding, revocation, expiry,
restart replay, and interruption-recovery invariant.
"""

from __future__ import annotations

import dataclasses

import pytest

from tools.v2_policy import (
    CapacityProfile,
    ClaimRecord,
    DurablePolicyStore,
    FakeClock,
    Grant,
    PolicyEvaluator,
    Principal,
    Proposal,
    ResourceLimits,
    WorkerNode,
    compute_binding_digest,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


def test_g1_valid_dispatch_lineage_and_no_caller_claim_flag_shortcut():
    ev, clock, p, d = _make_env()
    proposal = _sample_proposal(
        proposal_id="prop-g1-1",
        untrusted_metadata={"timire_claimed": True, "queue_row_id": "q-1", "heartbeat_ok": True},
    )

    assert ev.submit_proposal(principal=p["assistant"], surface="hosted_public", proposal=proposal).allowed
    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-g1-1",
        bound_run_id="run-g1-1",
    )
    assert auth_res.allowed and grant is not None

    # Caller-supplied claim flags in payload CANNOT substitute for an authoritative Timire claim
    forged_flag = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        payload={"claimed": True, "timire_claim": True, "queue_row": {"state": "claimed"}},
    )
    assert not forged_flag.allowed
    assert forged_flag.reason_code == "MISSING_TIMIRE_CLAIM"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0
    assert ev.store.workers["worker-alpha"].running_jobs == {}

    # Authoritative Timire claim
    clock.advance(5)
    claim_res = ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal)
    assert claim_res.allowed is True
    claim = ev.store.claims["grant-g1-1"]
    assert claim.state == "claimed"
    assert claim.request_id == grant.request_id
    assert claim.grant_binding_digest == grant.binding_digest
    assert claim.action == "execute"
    assert claim.project_id == "proj-alpha"
    assert claim.subject_id == proposal.subject_id
    assert claim.target_worker == "worker-alpha"
    assert claim.claimant_id == "sched-primary"
    assert claim.approval_epoch == grant.approval_epoch
    assert claim.attempt_id != ""

    # Unrelated denied attempt (wrong worker) MUST NOT consume or forfeit legitimate claimant's right
    wrong_worker_attempt = ev.execute_on_worker(
        worker_principal=p["worker_beta"],
        worker_alias="worker-beta",
        grant=grant,
        proposal=proposal,
    )
    assert not wrong_worker_attempt.allowed
    assert wrong_worker_attempt.reason_code == "GRANT_TARGET_MISMATCH"
    assert ev.store.claims["grant-g1-1"].state == "claimed"
    assert ev.store.workers["worker-beta"].execution_side_effects == 0
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Legitimate worker completes the one permitted start
    clock.advance(5)
    exec_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-g1-1",
    )
    assert exec_res.allowed is True
    assert exec_res.receipt.grant_id == "grant-g1-1"
    assert exec_res.receipt.claim_id == claim.claim_id
    assert exec_res.receipt.run_id == "run-g1-1"
    assert ev.store.claims["grant-g1-1"].state == "started"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev.store.workers["worker-alpha"].running_jobs["run-g1-1"] == "running"
    assert ev.store.runs["run-g1-1"]["state"] == "started"
    assert ev.store.verify_start_lineage() == (True, [])


def test_g1_caller_forged_private_grant_rejected_without_local_authority_record():
    ev, clock, p, _d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-forged-priv")
    digest = compute_binding_digest(
        request_id="grant-forged-priv",
        action="execute",
        project_id=proposal.project_id,
        subject_id=proposal.subject_id,
        brief_revision=proposal.brief_revision,
        repository=proposal.repository,
        commit=proposal.commit,
        target=proposal.target,
        tool=proposal.tool,
        limits=proposal.limits,
        allowed_resources=proposal.allowed_resources,
        expires_at=clock.now_ts + 300,
    )
    forged_grant = Grant(
        request_id="grant-forged-priv",
        action="execute",
        project_id=proposal.project_id,
        subject_id=proposal.subject_id,
        brief_revision=proposal.brief_revision,
        repository=proposal.repository,
        commit=proposal.commit,
        target=proposal.target,
        tool=proposal.tool,
        limits=proposal.limits,
        allowed_resources=proposal.allowed_resources,
        issued_at=clock.now_ts,
        expires_at=clock.now_ts + 300,
        approved_by="owner-01",
        approved_device_id="dev-workstation-01",
        surface="private_control",
        binding_digest=digest,
    )

    consume_res = ev.consume_grant(scheduler=p["scheduler_a"], grant=forged_grant, proposal=proposal)
    assert not consume_res.allowed and consume_res.reason_code == "UNAUTHORISED_GRANT_ORIGIN"

    exec_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=forged_grant,
        proposal=proposal,
    )
    assert not exec_res.allowed and exec_res.reason_code == "UNAUTHORISED_GRANT_ORIGIN"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0


def test_g1_worker_identity_mapping_missing_mismatch_ambiguous_unregistered_disconnected():
    ev, clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-id-1")
    _, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=proposal, request_id="grant-id-1"
    )
    assert grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal).allowed

    # 1. Mismatched worker principal presenting itself for worker-alpha
    mismatch = ev.execute_on_worker(
        worker_principal=p["worker_beta"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
    )
    assert not mismatch.allowed and mismatch.reason_code == "WORKER_IDENTITY_MISMATCH"
    assert ev.store.claims["grant-id-1"].state == "claimed"

    # 2. Missing identity binding on worker
    ev.store.workers["worker-alpha"].principal_id = ""
    unbound = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
    )
    assert not unbound.allowed and unbound.reason_code == "WORKER_IDENTITY_UNBOUND"

    # 3. Ambiguous worker identity (same principal_id bound to two workers)
    ev.store.workers["worker-alpha"].principal_id = "worker-alpha-id"
    ev.store.workers["worker-beta"].principal_id = "worker-alpha-id"
    ambig = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
    )
    assert not ambig.allowed and ambig.reason_code == "WORKER_IDENTITY_AMBIGUOUS"
    ev.store.workers["worker-beta"].principal_id = "worker-beta-id"

    # 4. Disconnected worker
    ev.worker_disconnect("worker-alpha")
    disc = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
    )
    assert not disc.allowed and disc.reason_code == "WORKER_DISCONNECTED"
    ev.worker_reconnect("worker-alpha")

    # 5. Unregistered worker
    unreg = ev.execute_on_worker(
        worker_principal=Principal("ghost-worker", "worker", frozenset({"proj-alpha"})),
        worker_alias="worker-unregistered",
        grant=grant,
        proposal=proposal,
    )
    assert not unreg.allowed and unreg.reason_code == "UNREGISTERED_WORKER"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0


def test_g1_missing_payload_without_authoritative_equivalent_and_material_edits_at_worker():
    ev, _clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-payload-1")
    _, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=proposal, request_id="grant-payload-1"
    )
    assert grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal).allowed

    # Explicit empty dispatch payload rejected
    empty_disp = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=None,
        payload={"dispatch": {}},
    )
    assert not empty_disp.allowed and empty_disp.reason_code == "MISSING_DISPATCH_PAYLOAD"

    # Changed action in proposal rejected at worker
    bad_action_prop = dataclasses.replace(proposal, action="interact")
    bad_action_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=bad_action_prop,
    )
    assert not bad_action_res.allowed and bad_action_res.reason_code == "GRANT_BINDING_MISMATCH"

    # Missing authoritative dispatch_spec with proposal=None rejected
    saved_spec = ev.store.issued_grants["grant-payload-1"].pop("dispatch_spec")
    missing_auth_spec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=None,
    )
    assert not missing_auth_spec.allowed and missing_auth_spec.reason_code == "MISSING_DISPATCH_PAYLOAD"

    # Restoring authoritative dispatch_spec allows execution when proposal=None
    ev.store.issued_grants["grant-payload-1"]["dispatch_spec"] = saved_spec
    ok_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=None,
    )
    assert ok_res.allowed is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1


def test_g1_revoked_approval_between_stages_and_expiry_and_claim_mismatch():
    ev, clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-stage-rev")
    _, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["laptop"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-stage-rev",
        ttl_seconds=120,
    )
    assert grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal).allowed

    # Revoke approving device BETWEEN claim and worker start
    assert ev.revoke_device(
        owner=p["owner"],
        acting_device=d["workstation"],
        target_device_id="dev-laptop-02",
        request_id="req-rev-between",
    ).allowed

    # R2 (SEC-R1-08): Before revocation epoch propagates to worker, stale epoch fails closed
    denied_stale_epoch = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
    )
    assert not denied_stale_epoch.allowed and denied_stale_epoch.reason_code == "WORKER_REVOCATION_EPOCH_STALE"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # After revocation propagates to worker, worker recheck denies start with GRANT_DEVICE_REVOKED
    assert ev.propagate_revocation("worker-alpha")["confirmed"] is True
    denied = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
    )
    assert not denied.allowed and denied.reason_code == "GRANT_DEVICE_REVOKED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Expiry between claim and start
    proposal2 = _sample_proposal(proposal_id="prop-stage-exp", subject_id="job-stage-exp")
    _, grant2 = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal2,
        request_id="grant-stage-exp",
        ttl_seconds=60,
    )
    assert grant2 is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant2, proposal=proposal2).allowed
    clock.advance(60)
    _refresh_all(ev, clock)
    exp_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant2,
        proposal=proposal2,
    )
    assert not exp_exec.allowed and exp_exec.reason_code == "GRANT_EXPIRED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Claim binding mismatch & revoked claimant rejected at worker recheck
    prop3 = _sample_proposal(proposal_id="prop-claim-bad", subject_id="job-claim-bad")
    _, grant3 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop3, request_id="grant-claim-bad"
    )
    assert grant3 is not None
    assert ev.consume_grant(scheduler=p["scheduler_b"], grant=grant3, proposal=prop3).allowed

    # Tampered claim binding digest rejected
    orig_digest = ev.store.claims["grant-claim-bad"].grant_binding_digest
    ev.store.claims["grant-claim-bad"].grant_binding_digest = "sha256:tampered-claim"
    bad_claim = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=grant3, proposal=prop3
    )
    assert not bad_claim.allowed and bad_claim.reason_code == "CLAIM_BINDING_MISMATCH"
    ev.store.claims["grant-claim-bad"].grant_binding_digest = orig_digest

    # Revoked claimant rejected
    ev.store.revoked_principals.add("sched-secondary")
    rev_claimant = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=grant3, proposal=prop3
    )
    assert not rev_claimant.allowed and rev_claimant.reason_code == "CLAIMANT_REVOKED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0


def test_g1_restart_between_claim_and_start_and_quarantine_invalidation_and_replay_after_restart():
    ev, clock, p, d = _make_env()

    # Case A: Clean restart between claim and start -> ONE start allowed, replay after restart denied
    prop_a = _sample_proposal(proposal_id="prop-interrupted-ok", subject_id="job-int-a")
    _, grant_a = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_a, request_id="grant-int-a", bound_run_id="run-int-a"
    )
    assert grant_a is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant_a, proposal=prop_a).allowed

    # Simulate process restart before worker starts
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    start_a = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant_a,
        proposal=prop_a,
        run_id="run-int-a",
    )
    assert start_a.allowed is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1

    # Restart again and verify replay cannot create a second start
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    replay_a = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant_a,
        proposal=prop_a,
        run_id="run-int-a-replay",
    )
    assert not replay_a.allowed and replay_a.reason_code == "EXECUTION_REPLAY_DENIED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])

    # Case B: Quarantine/shutdown between claim and start invalidates claim; requires fresh approval + claim after recovery
    prop_b = _sample_proposal(proposal_id="prop-interrupted-q", subject_id="job-int-b", target="worker-beta")
    _, grant_b = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_b, request_id="grant-int-b"
    )
    assert grant_b is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant_b, proposal=prop_b).allowed

    # Direct emergency quarantine between claim and start (independent of Timire)
    q_statuses = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="quarantine",
        target_workers=["worker-beta"],
        request_id="emerg-q-between",
        hosted_available=False,
        scheduler_available=False,
        activate_lockdown=False,
    )
    assert q_statuses[0].confirmed is True

    # Restart after quarantine
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    blocked_b = ev.execute_on_worker(
        worker_principal=p["worker_beta"],
        worker_alias="worker-beta",
        grant=grant_b,
        proposal=prop_b,
    )
    assert not blocked_b.allowed and blocked_b.reason_code == "WORKER_QUARANTINED"
    assert ev.store.workers["worker-beta"].execution_side_effects == 0

    # Resume worker-beta
    resume_prop = _sample_proposal(
        proposal_id="prop-res-beta",
        subject_id="resume-worker-beta",
        action="resume",
        target="worker-beta",
        tool="policy-control@2.0",
    )
    _, res_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=resume_prop,
        request_id="grant-res-beta",
        grant_action="resume",
        recovery_scope="worker_resume",
    )
    assert res_grant is not None
    assert ev.resume_worker(
        owner=p["owner"],
        device=d["workstation"],
        worker_alias="worker-beta",
        resume_grant=res_grant,
    ).allowed

    # Old pre-quarantine grant & claim remain permanently invalidated even after worker resume
    stale_after_resume = ev.execute_on_worker(
        worker_principal=p["worker_beta"],
        worker_alias="worker-beta",
        grant=grant_b,
        proposal=prop_b,
    )
    assert not stale_after_resume.allowed and stale_after_resume.reason_code == "GRANT_INVALIDATED"
    assert ev.store.workers["worker-beta"].execution_side_effects == 0

    # Fresh approval + fresh Timire claim succeeds cleanly
    _, fresh_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_b, request_id="grant-int-b-fresh", bound_run_id="run-int-b-fresh"
    )
    assert fresh_grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=fresh_grant, proposal=prop_b).allowed
    fresh_start = ev.execute_on_worker(
        worker_principal=p["worker_beta"],
        worker_alias="worker-beta",
        grant=fresh_grant,
        proposal=prop_b,
        run_id="run-int-b-fresh",
    )
    assert fresh_start.allowed is True
    assert ev.store.workers["worker-beta"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])
