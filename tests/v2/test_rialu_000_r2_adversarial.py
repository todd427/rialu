"""RIALU-000-R2 Gate G4 Reusable Adversarial & Contention Suite (SEC-R1-18).

Exercises:
- Exhaustive 8 roles x 13 actions x 4 trust surfaces matrix (416 combinations)
- Positive & negative OwnerConfirmation flows for private_verifier
- Uncertain launch claims (never auto-reclaimed past expiry until explicitly reconciled)
- Cumulative multi-grant BudgetApproval accounting (e.g. 6 + 4 = 10 allowed, +1 denied)
- Malformed inputs, policy tampering, trust_surface flag tampering, and real OSError file persistence faults
- >=100 bounded deterministic race rounds (barrier-synchronised, zero sleeps, bounded timeouts) for:
  1. Competing distinct grants racing for the last GPU capacity slot
  2. Concurrent single-use recovery (`resume`) replay
  3. Concurrent single-use `publish` replay & concurrent `publish` vs `set_publication_freeze`
  4. Concurrent degraded-persistence emergency vs `reconcile_persistence`
  5. Concurrent multi-worker atomic `issue_direct_emergency(activate_lockdown=True)` vs worker launch

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import dataclasses
import json
import threading
from pathlib import Path
from typing import Any

import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    CapacityProfile,
    Device,
    DurablePolicyStore,
    OwnerConfirmation,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SyntheticTelemetrySample,
    canonical_authorise_grant_operation,
    canonical_direct_evaluate_operation,
    create_owner_confirmation,
    validate_policy_data,
)
from tests.v2.test_policy_contract import (
    ALL_ACTIONS,
    ALL_ROLES,
    _make_env,
    _refresh_all,
    _sample_proposal,
)

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0
ALL_SURFACES = [
    "hosted_public",
    "private_control",
    "worker_direct_emergency",
    "publisher_isolated",
]


# ── 1. Exhaustive 8 x 13 x 4 Privilege-Action / Surface Matrix ───────────────


def test_r2_exhaustive_role_action_surface_matrix_416_combinations():
    """Verify every single (role, action, surface) triple against policy-v2.json."""
    ev_ref, _c_ref, p_ref, _d_ref = _make_env()
    matrix = ev_ref.policy["matrix"]

    checked = 0
    for role in ALL_ROLES:
        for action in ALL_ACTIONS:
            rule = matrix[role][action]
            allowed_surfaces = set(rule.get("surfaces", []))
            for surface in ALL_SURFACES:
                checked += 1
                ev, clock, p, d = _make_env()
                principal_map = {
                    "owner": p["owner"],
                    "research_assistant": p["assistant"],
                    "coding_agent": p["coder"],
                    "hosted_service": p["hosted"],
                    "private_verifier": p["verifier"],
                    "scheduler": p["scheduler_a"],
                    "worker": p["worker_alpha"],
                    "publication_reviewer": p["publisher"],
                }
                actor = principal_map[role]
                should_allow = bool(rule["allow"]) and (surface in allowed_surfaces)

                # Prepare valid supporting credentials/grants when the cell is supposed to be allowed
                device = d["workstation"] if role == "owner" else None
                owner_conf = None
                grant = None
                proposal = None
                payload: dict[str, Any] = {}
                target_alias = "worker-alpha"
                subject_id = f"sub-{role}-{action}"
                project_id: str | None = "proj-alpha" if rule.get("requires_project_scope", False) else None
                req_id = f"mtx-{role}-{action}-{surface}"

                if should_allow and rule.get("requires_owner_confirmation", False):
                    op_direct = canonical_direct_evaluate_operation(
                        req=ActionRequest(
                            request_id=req_id,
                            principal=actor,
                            device=device,
                            action=action,
                            surface=surface,
                            project_id=project_id,
                            subject_id=subject_id,
                            target_alias=target_alias,
                            grant=grant,
                            proposal=proposal,
                            payload=payload,
                        ),
                        approval_epoch=ev.store.approval_epoch,
                        revocation_epoch=ev.store.revocation_epoch,
                        publication_epoch=ev.store.publication_epoch,
                    )
                    owner_conf = create_owner_confirmation(
                        owner=p["owner"],
                        device=d["workstation"],
                        operation=op_direct,
                        proof_id=f"proof-{req_id}",
                        confirmed_at=clock.now_ts,
                    )

                if should_allow and rule.get("requires_grant", False):
                    if action == "consume":
                        prop = _sample_proposal(proposal_id=f"p-{req_id}", subject_id=subject_id, target="worker-alpha")
                        _, grant = ev.authorise_proposal(
                            owner=p["owner"], device=d["workstation"], surface="private_control",
                            proposal=prop, request_id=f"g-{req_id}",
                        )
                        proposal = prop
                    elif action == "execute":
                        prop = _sample_proposal(
                            proposal_id=f"p-{req_id}", subject_id=subject_id, target="worker-alpha",
                            executor_role=role,
                        )
                        _, grant = ev.authorise_proposal(
                            owner=p["owner"], device=d["workstation"], surface="private_control",
                            proposal=prop, request_id=f"g-{req_id}",
                        )
                        assert grant is not None
                        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed
                        proposal = prop
                    elif action == "interact":
                        prop = _sample_proposal(
                            proposal_id=f"p-{req_id}", subject_id=subject_id, action="interact",
                            target="worker-alpha", tool="private-pty@2.0",
                        )
                        _, grant = ev.authorise_proposal(
                            owner=p["owner"], device=d["workstation"], surface="private_control",
                            proposal=prop, request_id=f"g-{req_id}", grant_action="interact",
                        )
                    elif action == "stop":
                        prop = _sample_proposal(
                            proposal_id=f"p-{req_id}", subject_id=subject_id, action="stop",
                            target="worker-alpha", tool="timire-cancel@2.0",
                        )
                        _, grant = ev.authorise_proposal(
                            owner=p["owner"], device=d["workstation"], surface="private_control",
                            proposal=prop, request_id=f"g-{req_id}", grant_action="stop",
                        )
                    elif action == "resume":
                        target_alias = "worker-alpha"
                        prop = _sample_proposal(
                            proposal_id=f"p-{req_id}", subject_id=subject_id, action="resume",
                            target="worker-alpha", tool="policy-control@2.0",
                        )
                        _, grant = ev.authorise_proposal(
                            owner=p["owner"], device=d["workstation"], surface="private_control",
                            proposal=prop, request_id=f"g-{req_id}", grant_action="resume",
                            recovery_scope="worker_resume",
                        )
                        project_id = grant.project_id if grant else None
                    elif action in ("publish", "export") and role == "publication_reviewer":
                        target_alias = "publisher-isolated"
                        digest = f"sha256:mtx-{req_id}"
                        prop = _sample_proposal(
                            proposal_id=f"p-{req_id}", subject_id=subject_id, action=action,
                            target="publisher-isolated", tool="publisher@1.0",
                        )
                        _, grant = ev.authorise_proposal(
                            owner=p["owner"], device=d["workstation"], surface="private_control",
                            proposal=prop, request_id=f"g-{req_id}", grant_action=action,
                            immutable_extract_digest=digest,
                        )
                        payload["extract_digest"] = digest

                res = ev.evaluate(
                    ActionRequest(
                        request_id=req_id,
                        principal=actor,
                        device=device,
                        action=action,
                        surface=surface,
                        project_id=project_id,
                        subject_id=subject_id,
                        target_alias=target_alias,
                        grant=grant,
                        proposal=proposal,
                        payload=payload,
                        owner_confirmation=owner_conf,
                    )
                )
                assert res.allowed is should_allow, (
                    f"Matrix mismatch for ({role}, {action}, {surface}): "
                    f"expected {should_allow}, got {res.allowed} ({res.reason_code})"
                )

    assert checked == 8 * 13 * 4 == 416


# ── 2. OwnerConfirmation Positive & Adversarial Edge Cases (SEC-R1-03) ───────


def test_r2_private_verifier_owner_confirmation_positive_and_adversarial():
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="prop-pv-ok", subject_id="job-pv-ok")

    # Valid canonical OwnerConfirmation bound to exact operation & epochs
    op_ok = canonical_authorise_grant_operation(
        proposal=prop,
        request_id="grant-pv-ok",
        surface="private_control",
        ttl_seconds=600,
        grant_action="execute",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    conf = create_owner_confirmation(
        owner=p["owner"],
        device=d["workstation"],
        operation=op_ok,
        proof_id="proof-pv-ok",
        confirmed_at=clock.now_ts,
    )
    res_ok, grant = ev.authorise_proposal(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        proposal=prop,
        request_id="grant-pv-ok",
        owner_confirmation=conf,
    )
    assert res_ok.allowed and grant is not None
    assert grant.approved_by == "owner-01"
    assert grant.approved_device_id == "dev-workstation-01"

    # Tampered confirmation (reused for a different request_id) MUST fail
    res_replay_conf, g_bad = ev.authorise_proposal(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        proposal=prop,
        request_id="grant-pv-different-id",
        owner_confirmation=conf,
    )
    assert not res_replay_conf.allowed and res_replay_conf.reason_code == "OWNER_CONFIRMATION_MISMATCH"
    assert g_bad is None

    # Stale/expired confirmation (>60s old) MUST fail
    op_stale = canonical_authorise_grant_operation(
        proposal=prop,
        request_id="grant-pv-stale",
        surface="private_control",
        ttl_seconds=600,
        grant_action="execute",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    stale_conf = create_owner_confirmation(
        owner=p["owner"],
        device=d["workstation"],
        operation=op_stale,
        proof_id="proof-pv-stale",
        confirmed_at=clock.now_ts,
    )
    clock.advance(61)
    _refresh_all(ev, clock)
    res_stale, _ = ev.authorise_proposal(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        proposal=prop,
        request_id="grant-pv-stale",
        owner_confirmation=stale_conf,
    )
    assert not res_stale.allowed and res_stale.reason_code in ("OWNER_CONFIRMATION_EXPIRED", "STALE_AUTHORISATION_STATE")

    # Confirmation from non-owner principal or revoked device MUST fail
    op_nonowner = canonical_authorise_grant_operation(
        proposal=prop,
        request_id="grant-pv-nonowner",
        surface="private_control",
        ttl_seconds=600,
        grant_action="execute",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    non_owner_conf = create_owner_confirmation(
        owner=p["assistant"],
        device=d["workstation"],
        operation=op_nonowner,
        proof_id="proof-pv-nonowner",
        confirmed_at=clock.now_ts,
    )
    assert not ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="grant-pv-nonowner", owner_confirmation=non_owner_conf,
    )[0].allowed

    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-pv-lap"
    ).allowed
    op_revdev = canonical_authorise_grant_operation(
        proposal=prop,
        request_id="grant-pv-revdev",
        surface="private_control",
        ttl_seconds=600,
        grant_action="execute",
        approval_epoch=ev.store.approval_epoch,
        revocation_epoch=ev.store.revocation_epoch,
        publication_epoch=ev.store.publication_epoch,
    )
    rev_dev_conf = create_owner_confirmation(
        owner=p["owner"],
        device=d["laptop"],
        operation=op_revdev,
        proof_id="proof-pv-revdev",
        confirmed_at=clock.now_ts,
    )
    assert ev.authorise_proposal(
        owner=p["verifier"], device=None, surface="private_control",
        proposal=prop, request_id="grant-pv-revdev", owner_confirmation=rev_dev_conf,
    )[0].reason_code == "DEVICE_REVOKED"


# ── 3. Uncertain Launch Protection & Cumulative Budget Accounting (SEC-R1-07/12) ──


def test_r2_uncertain_launch_never_reclaimed_past_expiry_until_reconciled():
    ev, clock, p, d = _make_env()

    prop1 = _sample_proposal(
        proposal_id="prop-unc-1", subject_id="job-unc-1",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )
    _, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop1, request_id="g-unc-1", ttl_seconds=60,
    )
    assert g1 is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g1, proposal=prop1).allowed

    # Mark claim launch uncertain (e.g. network drop during launch ack)
    assert ev.mark_claim_launch_uncertain(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-unc-1"
    ).allowed

    # Advance 300s past expiry and restart -> capacity MUST STILL BE RESERVED!
    clock.advance(300)
    _refresh_all(ev, clock)
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)

    prop2 = _sample_proposal(
        proposal_id="prop-unc-2", subject_id="job-unc-2",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    blocked, _ = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2, request_id="g-unc-2",
    )
    assert not blocked.allowed and blocked.reason_code == "CAPACITY_GPU_EXHAUSTED"

    # Reconciling with confirmed_not_started=False keeps capacity reserved
    still_unc = ev.reconcile_uncertain_claim(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-unc-1", confirmed_not_started=False
    )
    assert not still_unc.allowed and still_unc.reason_code == "LAUNCH_STILL_UNCERTAIN"

    # Reconciling with confirmed_not_started=True safely releases capacity
    released = ev.reconcile_uncertain_claim(
        owner=p["owner"], device=d["workstation"], grant_request_id="g-unc-1", confirmed_not_started=True
    )
    assert released.allowed and released.reason_code == "UNCERTAIN_CLAIM_RELEASED"

    ok2, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2, request_id="g-unc-2-ok",
    )
    assert ok2.allowed and g2 is not None


def test_r2_cumulative_budget_accounting_across_multiple_grants():
    ev, _clock, p, d = _make_env()
    _, ba = ev.approve_budget(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        project_id="proj-alpha", subject_id="job-cum", max_cost_eur=10.0, budget_approval_id="ba-cum-10",
    )
    assert ba is not None

    # Grant 1: EUR 6.0 -> allowed (total 6.0 <= 10.0)
    p1 = _sample_proposal(proposal_id="p-c1", subject_id="job-cum", limits=ResourceLimits(cost_eur=6.0, gpus=0))
    r1, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p1, request_id="g-c1", budget_approval=ba, bound_run_id="run-c1",
    )
    assert r1.allowed and g1 is not None

    # Grant 2: EUR 4.0 -> allowed (total 10.0 <= 10.0)
    p2 = _sample_proposal(proposal_id="p-c2", subject_id="job-cum", limits=ResourceLimits(cost_eur=4.0, gpus=0))
    r2, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p2, request_id="g-c2", budget_approval=ba, bound_run_id="run-c2",
    )
    assert r2.allowed and g2 is not None

    # Grant 3: EUR 0.01 -> DENIED (total 10.01 > 10.0)
    p3 = _sample_proposal(proposal_id="p-c3", subject_id="job-cum", limits=ResourceLimits(cost_eur=0.01, gpus=0))
    r3, g3 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=p3, request_id="g-c3", budget_approval=ba,
    )
    assert not r3.allowed and r3.reason_code == "RESOURCE_COST_EXCEEDED" and g3 is None

    # Both already-committed grants (g1 & g2) still consume and execute without double-counting themselves!
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g1, proposal=p1).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g1, proposal=p1, run_id="run-c1"
    ).allowed
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g2, proposal=p2).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g2, proposal=p2, run_id="run-c2"
    ).allowed


# ── 4. Malformed Policy & File-Backed OS Persistence Failure Tests ───────────


def test_r2_malformed_policy_variants_and_real_file_persistence_oserror(tmp_path: Path):
    base = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))

    # Trust surface flag tampering rejected
    bad_hosted = json.loads(json.dumps(base))
    bad_hosted["trust_surfaces"]["hosted_public"]["trusted_for_terminal"] = True
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_hosted)

    # Missing required_grant_bindings field rejected
    bad_rgb = json.loads(json.dumps(base))
    bad_rgb["required_grant_bindings"].remove("executor_role")
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_rgb)

    # Weakening worker self_only_local_containment rejected
    bad_wk = json.loads(json.dumps(base))
    bad_wk["matrix"]["worker"]["stop"]["self_only_local_containment"] = False
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_wk)

    # Weakening private_verifier requires_owner_confirmation rejected
    bad_pv = json.loads(json.dumps(base))
    bad_pv["matrix"]["private_verifier"]["authorise"]["requires_owner_confirmation"] = False
    with pytest.raises(PolicyCompatibilityError):
        validate_policy_data(bad_pv)

    # Real OSError on file-backed persistence: point snapshot_path at an existing directory so os.replace fails
    dir_as_file = tmp_path / "snapshot_dir_collision"
    dir_as_file.mkdir()
    ev, _clock, p, d = _make_env()
    ev.store.snapshot_path = dir_as_file
    prop = _sample_proposal(proposal_id="prop-oserr")
    res_fail, g_fail = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-oserr",
    )
    assert not res_fail.allowed
    assert res_fail.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert res_fail.durable_ack is False
    assert g_fail is None
    assert "g-oserr" not in ev.store.issued_grants
    assert ev.store.reconciliation_required is True

    # Point snapshot_path at a valid file, reconcile, and verify persistence recovers cleanly
    ev.store.snapshot_path = tmp_path / "healthy_store.json"
    rec = ev.reconcile_persistence(owner=p["owner"], device=d["workstation"])
    assert rec.allowed and rec.durable_ack is True
    assert (tmp_path / "healthy_store.json").exists()


# ── 5. Bounded Deterministic 100-Round Contention Races (Zero Sleeps) ────────


def test_r2_100_rounds_competing_distinct_grants_last_gpu_capacity():
    """100 rounds: two distinct approved 1-GPU grants race for the single remaining GPU on worker-alpha."""
    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        ev.store.workers["worker-alpha"].capacity = CapacityProfile(
            worker_alias="worker-alpha",
            max_gpus=2, max_cpu_cores=16, max_memory_gb=64,
            reserved_gpus=1, reserved_cpu_cores=0, reserved_memory_gb=0,
            updated_at=clock.now_ts, trusted_source=True,
        )
        prop_a = _sample_proposal(
            proposal_id=f"p-cap-a-{i}", subject_id=f"j-cap-a-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
        )
        prop_b = _sample_proposal(
            proposal_id=f"p-cap-b-{i}", subject_id=f"j-cap-b-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
        )
        _, ga = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop_a, request_id=f"g-cap-a-{i}",
        )
        _, gb = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop_b, request_id=f"g-cap-b-{i}",
        )
        assert ga is not None and gb is not None

        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def claim_fn(idx: int, sched_key: str, grant: Any, prop: Any) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.consume_grant(scheduler=p[sched_key], grant=grant, proposal=prop)
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=claim_fn, args=(0, "scheduler_a", ga, prop_a))
        t1 = threading.Thread(target=claim_fn, args=(1, "scheduler_b", gb, prop_b))
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r in outcomes if r and r.allowed]
        denials = [r for r in outcomes if r and not r.allowed]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "CAPACITY_GPU_EXHAUSTED"
        assert len(ev.store.claims) == 1


def test_r2_100_rounds_concurrent_single_use_recovery_replay():
    """100 rounds: two threads race to execute the same single-use worker_resume grant."""
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        ev.issue_direct_emergency(
            owner=p["owner"], device=d["workstation"], action="quarantine",
            target_workers=["worker-alpha"], request_id=f"em-res-{i}", activate_lockdown=False,
        )
        r_prop = _sample_proposal(
            proposal_id=f"p-res-{i}", subject_id="resume-worker-alpha", action="resume",
            target="worker-alpha", tool="policy-control@2.0",
        )
        _, r_grant = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=r_prop, request_id=f"g-res-{i}", grant_action="resume", recovery_scope="worker_resume",
        )
        assert r_grant is not None

        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def resume_fn(idx: int) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.resume_worker(
                    owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha",
                    resume_grant=r_grant, request_id=f"req-res-{i}-{idx}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=resume_fn, args=(0,))
        t1 = threading.Thread(target=resume_fn, args=(1,))
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r in outcomes if r and r.allowed]
        denials = [r for r in outcomes if r and not r.allowed]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "GRANT_REPLAY_DENIED"


def test_r2_100_rounds_concurrent_publish_replay_and_freeze_race():
    """100 rounds: two threads race on the same single-use publish grant; plus 100 rounds publish vs freeze."""
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        digest = f"sha256:race-pub-{i}"
        pub_prop = _sample_proposal(
            proposal_id=f"p-pub-{i}", subject_id=f"ext-{i}", action="publish",
            target="publisher-isolated", tool="pub@1.0",
        )
        _, pub_grant = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=pub_prop, request_id=f"g-pub-{i}", grant_action="publish",
            immutable_extract_digest=digest,
        )
        assert pub_grant is not None

        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def pub_fn(idx: int) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.evaluate(
                    ActionRequest(
                        f"req-pub-{i}-{idx}", p["publisher"], "publish", "publisher_isolated",
                        "proj-alpha", f"ext-{i}", "publisher-isolated",
                        grant=pub_grant, payload={"extract_digest": digest},
                    )
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=pub_fn, args=(0,))
        t1 = threading.Thread(target=pub_fn, args=(1,))
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r in outcomes if r and r.allowed]
        denials = [r for r in outcomes if r and not r.allowed]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "GRANT_REPLAY_DENIED"

    # Concurrent publish vs freeze race (100 rounds)
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        digest = f"sha256:race-frz-{i}"
        pub_prop = _sample_proposal(
            proposal_id=f"p-frz-{i}", subject_id=f"ext-f-{i}", action="publish",
            target="publisher-isolated", tool="pub@1.0",
        )
        _, pub_grant = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=pub_prop, request_id=f"g-frz-{i}", grant_action="publish",
            immutable_extract_digest=digest,
        )
        assert pub_grant is not None

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors2: list[BaseException] = []

        def do_pub() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["pub"] = ev.evaluate(
                    ActionRequest(
                        f"req-rpub-{i}", p["publisher"], "publish", "publisher_isolated",
                        "proj-alpha", f"ext-f-{i}", "publisher-isolated",
                        grant=pub_grant, payload={"extract_digest": digest},
                    )
                )
            except BaseException as exc:
                errors2.append(exc)

        def do_freeze() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["freeze"] = ev.set_publication_freeze(
                    owner=p["owner"], device=d["workstation"], frozen=True, request_id=f"req-rfrz-{i}"
                )
            except BaseException as exc:
                errors2.append(exc)

        t0 = threading.Thread(target=do_pub)
        t1 = threading.Thread(target=do_freeze)
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors2 == []
        assert out["freeze"].allowed is True
        assert ev.store.publication_frozen is True
        if not out["pub"].allowed:
            assert out["pub"].reason_code in ("PUBLICATION_FROZEN", "GRANT_INVALIDATED", "PUBLICATION_EPOCH_MISMATCH")


def test_r2_100_rounds_concurrent_degraded_emergency_and_reconcile_persistence():
    """100 rounds (SEC-R1-11): degraded emergency vs reconcile_persistence never loses pending receipts."""
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        ev.store.fail_next_writes = 1  # Exactly the first commit fails, second succeeds

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_emerg() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["emerg"] = ev.issue_direct_emergency(
                    owner=p["owner"], device=d["workstation"], action="quarantine",
                    target_workers=["worker-alpha"], request_id=f"em-deg-{i}", activate_lockdown=False,
                )
            except BaseException as exc:
                errors.append(exc)

        def do_reconcile() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["rec"] = ev.reconcile_persistence(
                    owner=p["owner"], device=d["workstation"], request_id=f"rec-deg-{i}"
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_emerg)
        t1 = threading.Thread(target=do_reconcile)
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        # Critical invariant: NEVER have non-empty pending_audit_reconciliation while reconciliation_required is False!
        if ev.store.pending_audit_reconciliation:
            assert ev.store.reconciliation_required is True
            assert ev.store.degraded_persistence is True

        # Every emitted emergency receipt MUST be present in store.receipts (either durably or after final reconcile)
        emerg_rcpt_id = out["emerg"][0].receipt.receipt_id
        if ev.store.reconciliation_required:
            final_rec = ev.reconcile_persistence(
                owner=p["owner"], device=d["workstation"], request_id=f"rec-final-{i}"
            )
            assert final_rec.allowed is True
        assert emerg_rcpt_id in ev.store.receipts
        assert ev.store.pending_audit_reconciliation == []
        assert ev.store.reconciliation_required is False


def test_r2_100_rounds_atomic_multi_worker_lockdown_vs_worker_launch():
    """100 rounds (SEC-R1-15): multi-worker emergency lockdown commits atomically before per-worker handling."""
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop_b = _sample_proposal(proposal_id=f"p-atom-{i}", subject_id=f"j-atom-{i}", target="worker-beta")
        _, g_b = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop_b, request_id=f"g-atom-{i}",
        )
        assert g_b is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g_b, proposal=prop_b).allowed

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_lockdown() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["emerg"] = ev.issue_direct_emergency(
                    owner=p["owner"], device=d["laptop"], action="stop",
                    target_workers=["worker-alpha", "worker-beta", "worker-gamma"],
                    request_id=f"em-atom-{i}", activate_lockdown=True,
                )
            except BaseException as exc:
                errors.append(exc)

        def do_launch_beta() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["exec"] = ev.execute_on_worker(
                    worker_principal=p["worker_beta"], worker_alias="worker-beta",
                    grant=g_b, proposal=prop_b, run_id=f"run-atom-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_lockdown)
        t1 = threading.Thread(target=do_launch_beta)
        t0.start(); t1.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert ev.store.global_lockdown is True
        assert ev.store.workers["worker-beta"].quarantined is True
        # Either launch lost to atomic lockdown (0 side effects) OR launched first and was immediately stopped!
        if out["exec"].allowed:
            assert ev.store.workers["worker-beta"].running_jobs[f"run-atom-{i}"] == "stopped"
            assert ev.store.runs[f"run-atom-{i}"]["state"] == "stopped"
        else:
            assert ev.store.workers["worker-beta"].execution_side_effects == 0
            assert ev.store.workers["worker-beta"].running_jobs == {}
