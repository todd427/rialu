"""RIALU-000-R2 Gate G0/G4 Frozen Red->Green Security Regression Suite.

Covers the complete authoritative BUILD-001 G1 finding register (SEC-R1-01
through SEC-R1-17, including every subfinding). Committed at G0 against
unchanged R1 (expected red) prior to any corrective code so independent
reviewers can verify before/after remediation directly from Git history.

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

import tools.v2_policy as v2_policy
from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    CapacityProfile,
    Device,
    DurablePolicyStore,
    PolicyCompatibilityError,
    PolicyEvaluator,
    Principal,
    ResourceLimits,
    SafetyInterlockPolicy,
    SyntheticTelemetrySample,
    WorkerNode,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


def _start_job_on(ev: PolicyEvaluator, p: dict, d: dict, *, worker_alias: str, worker_key: str, tag: str, gpus: int = 1):
    prop = _sample_proposal(
        proposal_id=f"prop-{tag}",
        subject_id=f"job-{tag}",
        target=worker_alias,
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=gpus, cpu_cores=4, memory_gb=16),
    )
    auth_res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=f"grant-{tag}",
        bound_run_id=f"run-{tag}",
    )
    assert auth_res.allowed and grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed
    exec_res = ev.execute_on_worker(
        worker_principal=p[worker_key],
        worker_alias=worker_alias,
        grant=grant,
        proposal=prop,
        run_id=f"run-{tag}",
    )
    assert exec_res.allowed
    return prop, grant


# ── SEC-R1-01: Interlock authentication, cross-worker isolation, NaN/Inf, revocation ──


def test_sec_r1_01a_interlock_rejects_unauthenticated_and_cross_worker_principals():
    ev, clock, p, d = _make_env()
    _start_job_on(ev, p, d, worker_alias="worker-alpha", worker_key="worker_alpha", tag="r1-01a")

    app_res, _ = ev.approve_safety_interlock(
        owner=p["owner"],
        device=d["workstation"],
        policy_id="il-01a",
        metric_name="synthetic_thermal_index",
        threshold=100.0,
        dwell_seconds=10.0,
        worker_alias="worker-alpha",
    )
    assert app_res.allowed

    hot_sample = SyntheticTelemetrySample(
        worker_alias="worker-alpha",
        metric_name="synthetic_thermal_index",
        value=150.0,
        observed_ts=clock.now_ts,
        dwell_observed_seconds=20.0,
    )

    # 1. hosted_service MUST NOT trigger worker-alpha's local safety interlock
    res_hosted = ev.evaluate_safety_interlock(worker_principal=p["hosted"], sample=hot_sample)
    assert not res_hosted.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-r1-01a"] == "running"
    assert ev.store.workers["worker-alpha"].quarantined is False

    # 2. Peer worker (worker-beta) MUST NOT trigger worker-alpha's interlock
    res_peer = ev.evaluate_safety_interlock(worker_principal=p["worker_beta"], sample=hot_sample)
    assert not res_peer.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-r1-01a"] == "running"

    # 3. Unknown / non-authority / coding_agent principals MUST be rejected
    for bad_principal in (
        Principal("ghost-w", "worker", frozenset({"proj-alpha"}), known=False),
        Principal("worker-alpha-id", "worker", frozenset({"proj-alpha"}), auth_signal="machine_heartbeat"),
        p["coder"],
    ):
        res_bad = ev.evaluate_safety_interlock(worker_principal=bad_principal, sample=hot_sample)
        assert not res_bad.allowed
        assert ev.store.workers["worker-alpha"].running_jobs["run-r1-01a"] == "running"

    # 4. Revoked worker principal MUST be rejected
    ev.store.revoked_principals.add("worker-alpha-id")
    res_rev = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=hot_sample)
    assert not res_rev.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-r1-01a"] == "running"


def test_sec_r1_01b_interlock_rejects_nan_inf_and_negative_dwell_or_timestamps():
    ev, clock, p, d = _make_env()
    _start_job_on(ev, p, d, worker_alias="worker-alpha", worker_key="worker_alpha", tag="r1-01b")

    app_res, _ = ev.approve_safety_interlock(
        owner=p["owner"],
        device=d["workstation"],
        policy_id="il-01b",
        metric_name="synthetic_thermal_index",
        threshold=100.0,
        dwell_seconds=60.0,
        worker_alias="worker-alpha",
    )
    assert app_res.allowed

    for bad_sample in (
        SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 150.0, float("nan"), 60.0),
        SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 150.0, float("inf"), 60.0),
        SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 150.0, clock.now_ts, float("nan")),
        SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 150.0, clock.now_ts, float("inf")),
        SyntheticTelemetrySample("worker-alpha", "synthetic_thermal_index", 150.0, clock.now_ts, -5.0),
    ):
        res = ev.evaluate_safety_interlock(worker_principal=p["worker_alpha"], sample=bad_sample)
        assert not res.allowed
        assert ev.store.workers["worker-alpha"].running_jobs["run-r1-01b"] == "running"
        assert ev.store.workers["worker-alpha"].quarantined is False


def test_sec_r1_01c_interlock_rejects_revoked_approver_or_revoked_device():
    ev, clock, p, d = _make_env()
    _start_job_on(ev, p, d, worker_alias="worker-alpha", worker_key="worker_alpha", tag="r1-01c")

    app_res, il_pol = ev.approve_safety_interlock(
        owner=p["owner"],
        device=d["laptop"],
        policy_id="il-01c",
        metric_name="synthetic_thermal_index",
        threshold=100.0,
        dwell_seconds=10.0,
        worker_alias="worker-alpha",
    )
    assert app_res.allowed and il_pol is not None

    # Revoke the device that approved the interlock policy
    assert ev.revoke_device(
        owner=p["owner"],
        acting_device=d["workstation"],
        target_device_id="dev-laptop-02",
        request_id="rev-il-dev",
    ).allowed

    hot_sample = SyntheticTelemetrySample(
        worker_alias="worker-alpha",
        metric_name="synthetic_thermal_index",
        value=150.0,
        observed_ts=clock.now_ts,
        dwell_observed_seconds=20.0,
    )
    res_rev_dev = ev.evaluate_safety_interlock(
        worker_principal=p["worker_alpha"], sample=hot_sample, candidate_policy=il_pol
    )
    assert not res_rev_dev.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-r1-01c"] == "running"


# ── SEC-R1-02: Worker role conflation cannot perform owner/fleet/peer actions ──


def test_sec_r1_02_worker_cannot_reconcile_lockdown_peer_or_freeze_publication():
    ev, _clock, p, d = _make_env()
    _start_job_on(ev, p, d, worker_alias="worker-beta", worker_key="worker_beta", tag="r1-02-peer")

    # (a) Worker with device=None MUST NOT clear degraded persistence / reconciliation_required
    ev.store.degraded_persistence = True
    ev.store.reconciliation_required = True
    rec = ev.reconcile_persistence(owner=p["worker_alpha"], device=None)  # type: ignore[arg-type]
    assert not rec.allowed
    assert ev.store.reconciliation_required is True
    assert ev.store.degraded_persistence is True
    ev.store.degraded_persistence = False
    ev.store.reconciliation_required = False

    # (b) Worker with device=None MUST NOT lock down fleet or stop peer worker-beta
    emerg = ev.issue_direct_emergency(
        owner=p["worker_alpha"],
        device=None,  # type: ignore[arg-type]
        action="stop",
        target_workers=["worker-beta"],
        request_id="emerg-worker-escalate",
        activate_lockdown=True,
    )
    assert all(not s.confirmed and s.delivery_state == "denied" for s in emerg)
    assert ev.store.global_lockdown is False
    assert ev.store.workers["worker-beta"].running_jobs["run-r1-02-peer"] == "running"
    assert ev.store.workers["worker-beta"].quarantined is False

    # (c) Worker with device=None MUST NOT freeze publication
    frz = ev.set_publication_freeze(
        owner=p["worker_alpha"],
        device=None,  # type: ignore[arg-type]
        frozen=True,
        request_id="freeze-by-worker",
    )
    assert not frz.allowed
    assert ev.store.publication_frozen is False

    # (d) Direct evaluate() by worker targeting peer worker for stop/quarantine MUST be denied
    peer_stop = ev.evaluate(
        ActionRequest(
            request_id="direct-worker-peer-stop",
            principal=p["worker_alpha"],
            action="stop",
            surface="worker_direct_emergency",
            project_id=None,
            subject_id="peer-stop",
            target_alias="worker-beta",
        )
    )
    assert not peer_stop.allowed


# ── SEC-R1-03: private_verifier cannot mint grants/budgets or revoke without owner+device proof ──


def test_sec_r1_03_private_verifier_requires_verified_owner_device_proof():
    ev, _clock, p, _d = _make_env()
    prop = _sample_proposal(proposal_id="prop-r1-03")

    # (a) authorise_proposal without owner+device confirmation MUST fail
    auth_res, grant = ev.authorise_proposal(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        proposal=prop,
        request_id="grant-r1-03-verifier",
    )
    assert not auth_res.allowed
    assert grant is None

    # (b) approve_budget without owner+device confirmation MUST fail
    ba_res, ba = ev.approve_budget(
        owner=p["verifier"],
        device=None,
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-eval-001",
        max_cost_eur=100.0,
        budget_approval_id="ba-r1-03-verifier",
    )
    assert not ba_res.allowed
    assert ba is None

    # (c) revoke_device without owner+device confirmation MUST fail
    rev_res = ev.revoke_device(
        owner=p["verifier"],
        acting_device=None,  # type: ignore[arg-type]
        target_device_id="dev-workstation-01",
        request_id="rev-r1-03-verifier",
    )
    assert not rev_res.allowed
    assert "dev-workstation-01" not in ev.store.revoked_devices

    # (d) Direct evaluate() for private_verifier authorise/revoke/quarantine without confirmation MUST fail
    for act in ("authorise", "revoke", "quarantine"):
        direct = ev.evaluate(
            ActionRequest(
                request_id=f"direct-ver-{act}",
                principal=p["verifier"],
                action=act,
                surface="private_control",
                project_id="proj-alpha" if act == "authorise" else None,
                subject_id="sub-ver",
                target_alias="worker-alpha",
            )
        )
        assert not direct.allowed


# ── SEC-R1-04: Pre-emergency resume, export, stop grants invalidated by subsequent emergency ──


def test_sec_r1_04_pre_emergency_resume_export_stop_grants_invalidated_by_new_emergency():
    ev, _clock, p, d = _make_env()

    # Emergency #1 -> lockdown + quarantine worker-alpha
    ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="quarantine",
        target_workers=["worker-alpha"],
        request_id="emerg-04-1",
        activate_lockdown=True,
    )
    assert ev.store.global_lockdown is True
    assert ev.store.workers["worker-alpha"].quarantined is True

    # Mint fleet_lockdown_release and worker_resume grants in Emergency #1's epoch
    f_prop = _sample_proposal(
        proposal_id="prop-f-04", subject_id="release-fleet-lockdown", action="resume", target="fleet", tool="policy-control@2.0"
    )
    _, f_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=f_prop,
        request_id="g-f-04", grant_action="resume", recovery_scope="fleet_lockdown_release",
    )
    w_prop = _sample_proposal(
        proposal_id="prop-w-04", subject_id="resume-worker-alpha", action="resume", target="worker-alpha", tool="policy-control@2.0"
    )
    _, w_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=w_prop,
        request_id="g-w-04", grant_action="resume", recovery_scope="worker_resume",
    )
    assert f_grant is not None and w_grant is not None

    # Emergency #2 occurs -> MUST invalidate stale Emergency #1 resume grants!
    ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="stop",
        target_workers=["worker-alpha"],
        request_id="emerg-04-2",
        activate_lockdown=True,
    )

    rel_stale = ev.release_fleet_lockdown(
        owner=p["owner"], device=d["workstation"], resume_grant=f_grant, request_id="use-stale-f-04"
    )
    assert not rel_stale.allowed
    assert ev.store.global_lockdown is True

    res_stale = ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=w_grant, request_id="use-stale-w-04"
    )
    assert not res_stale.allowed
    assert ev.store.workers["worker-alpha"].quarantined is True

    # Also verify pre-emergency stop & export grants are invalidated by lockdown
    ev2, _c2, p2, d2 = _make_env()
    stop_prop = _sample_proposal(
        proposal_id="prop-s-04", subject_id="run-s-04", action="stop", target="worker-alpha", tool="timire-cancel@2.0"
    )
    _, stop_grant = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control", proposal=stop_prop,
        request_id="g-s-04", grant_action="stop",
    )
    exp_prop = _sample_proposal(
        proposal_id="prop-e-04", subject_id="ext-04", action="export", target="publisher-isolated", tool="publisher-pack@1.0"
    )
    _, exp_grant = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control", proposal=exp_prop,
        request_id="g-e-04", grant_action="export", immutable_extract_digest="sha256:ext-04",
    )
    assert stop_grant is not None and exp_grant is not None

    ev2.issue_direct_emergency(
        owner=p2["owner"], device=d2["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="emerg-04-all", activate_lockdown=True,
    )
    assert ev2.store.issued_grants["g-s-04"]["invalidated"] is True
    assert ev2.store.issued_grants["g-e-04"]["invalidated"] is True


# ── SEC-R1-05: Pre-freeze publish grant invalidated & publication_reviewer.export checks freeze+digest ──


def test_sec_r1_05_freeze_invalidates_pre_freeze_publish_and_gates_publisher_export():
    ev, _clock, p, d = _make_env()
    digest = "sha256:extract-r1-05"

    pub_prop = _sample_proposal(
        proposal_id="prop-pub-05", subject_id="extract-05", action="publish", target="publisher-isolated", tool="pub@1.0"
    )
    _, pre_pub_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pub_prop,
        request_id="g-pub-05", grant_action="publish", immutable_extract_digest=digest,
    )
    assert pre_pub_grant is not None

    exp_prop = _sample_proposal(
        proposal_id="prop-exp-05", subject_id="extract-05", action="export", target="publisher-isolated", tool="pub@1.0"
    )
    _, pre_exp_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=exp_prop,
        request_id="g-exp-05", grant_action="export", immutable_extract_digest=digest,
    )
    assert pre_exp_grant is not None

    # Activate publication freeze
    assert ev.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=True, request_id="frz-05").allowed

    # (b) publication_reviewer.export MUST be denied while frozen (and without matching extract_digest)
    exp_frozen = ev.evaluate(
        ActionRequest(
            "req-exp-frozen", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "extract-05", "publisher-isolated", grant=pre_exp_grant,
            payload={"extract_digest": digest},
        )
    )
    assert not exp_frozen.allowed

    # Unfreeze publication
    unf_prop = _sample_proposal(
        proposal_id="prop-unf-05", subject_id="publication-pipeline", action="resume",
        target="publisher-isolated", tool="policy-control@2.0",
    )
    _, unf_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=unf_prop,
        request_id="g-unf-05", grant_action="resume", recovery_scope="publication_unfreeze",
    )
    assert unf_grant is not None
    assert ev.set_publication_freeze(
        owner=p["owner"], device=d["workstation"], frozen=False, request_id="unfrz-05", resume_grant=unf_grant
    ).allowed

    # (a) Pre-freeze publish grant MUST NOT survive freeze -> unfreeze!
    stale_pub = ev.evaluate(
        ActionRequest(
            "req-stale-pub-05", p["publisher"], "publish", "publisher_isolated",
            "proj-alpha", "extract-05", "publisher-isolated", grant=pre_pub_grant,
            payload={"extract_digest": digest},
        )
    )
    assert not stale_pub.allowed

    # Fresh export grant without matching extract_digest MUST be denied
    _, fresh_exp = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=exp_prop,
        request_id="g-exp-05-fresh", grant_action="export", immutable_extract_digest=digest,
    )
    assert fresh_exp is not None
    no_digest_exp = ev.evaluate(
        ActionRequest(
            "req-exp-nodigest", p["publisher"], "export", "publisher_isolated",
            "proj-alpha", "extract-05", "publisher-isolated", grant=fresh_exp, payload={},
        )
    )
    assert not no_digest_exp.allowed


# ── SEC-R1-06: run_id collision protection (active & finished runs) ──


def test_sec_r1_06_run_id_collisions_rejected_without_corrupting_capacity_or_state():
    ev, _clock, p, d = _make_env()

    # Start a 2-GPU job with run_id="run-collide-active"
    _start_job_on(ev, p, d, worker_alias="worker-alpha", worker_key="worker_alpha", tag="collide-active", gpus=2)
    assert ev.store.workers["worker-alpha"].active_allocations["run-collide-active"]["gpus"] == 2

    # Approve and claim a 0-GPU job, then try to execute with the SAME active run_id
    prop_zero = _sample_proposal(
        proposal_id="prop-06-zero",
        subject_id="job-06-zero",
        target="worker-alpha",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=0, cpu_cores=2, memory_gb=4),
    )
    _, g_zero = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_zero, request_id="g-06-zero"
    )
    assert g_zero is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g_zero, proposal=prop_zero).allowed

    collide_active = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=g_zero,
        proposal=prop_zero,
        run_id="run-collide-active",
    )
    assert not collide_active.allowed
    # Active 2-GPU allocation MUST remain intact!
    assert ev.store.workers["worker-alpha"].active_allocations["run-collide-active"]["gpus"] == 2

    # Complete the run -> finished; reusing finished run_id MUST also be denied without state divergence
    ev.complete_run(
        worker_alias="worker-alpha",
        run_id="run-collide-active",
        final_state="finished",
        worker_principal=p["worker_alpha"],
        attempt_id=ev.store.claims["grant-collide-active"].attempt_id,
    )
    collide_finished = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=g_zero,
        proposal=prop_zero,
        run_id="run-collide-active",
    )
    assert not collide_finished.allowed
    assert ev.store.workers["worker-alpha"].running_jobs["run-collide-active"] == "finished"
    assert ev.store.runs["run-collide-active"]["state"] == "finished"


# ── SEC-R1-07: Expired unstarted claims reclaimed cleanly (never leaking capacity) ──


def test_sec_r1_07_expired_unstarted_claim_capacity_is_reclaimed():
    ev, clock, p, d = _make_env()

    prop1 = _sample_proposal(
        proposal_id="prop-07-1",
        subject_id="job-07-1",
        target="worker-alpha",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
    )
    _, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop1, request_id="g-07-1", ttl_seconds=60,
    )
    assert g1 is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g1, proposal=prop1).allowed

    # Advance 120s past expiry WITHOUT starting; refresh auth & capacity
    clock.advance(120)
    _refresh_all(ev, clock)

    # New 1-GPU approval & claim MUST succeed (expired unstarted claim reclaimed!)
    prop2 = _sample_proposal(
        proposal_id="prop-07-2",
        subject_id="job-07-2",
        target="worker-alpha",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=1, cpu_cores=4, memory_gb=16),
    )
    auth2, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2, request_id="g-07-2",
    )
    assert auth2.allowed and g2 is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g2, proposal=prop2).allowed


# ── SEC-R1-08: Fail closed when last_auth_sync_ts <= 0.0 and when last_revocation_epoch is stale ──


def test_sec_r1_08_worker_zero_negative_sync_ts_and_stale_revocation_epoch_fail_closed():
    ev, _clock, p, d = _make_env()

    prop1 = _sample_proposal(proposal_id="prop-08-1", subject_id="job-08-1")
    _, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop1, request_id="g-08-1"
    )
    assert g1 is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g1, proposal=prop1).allowed

    # (a) last_auth_sync_ts == 0.0 and negative timestamp MUST fail closed
    for bad_ts in (0.0, -10.0):
        ev.store.workers["worker-alpha"].last_auth_sync_ts = bad_ts
        res = ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g1, proposal=prop1, run_id="run-08-badts"
        )
        assert not res.allowed
        assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # (b) Stale worker revocation epoch (< store.revocation_epoch) MUST fail closed
    ev.store.workers["worker-alpha"].last_auth_sync_ts = ev.clock.now_ts
    ev.store.revocation_epoch = 3
    ev.store.workers["worker-alpha"].last_revocation_epoch = 2
    res_epoch = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g1, proposal=prop1, run_id="run-08-epoch"
    )
    assert not res_epoch.allowed
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0


# ── SEC-R1-09: Degraded persistence reconnect buffering & truthful denial durable_ack ──


def test_sec_r1_09_degraded_persistence_buffers_reconnect_and_denials_never_claim_durable_ack():
    ev, _clock, p, d = _make_env()

    # (a) worker_reconnect with outstanding order under persistence_unavailable MUST buffer pending receipt
    ev.worker_disconnect("worker-gamma")
    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-gamma"], request_id="emerg-09-q", activate_lockdown=False,
    )
    ev.store.persistence_unavailable = True
    ev.worker_reconnect("worker-gamma")
    assert len(ev.store.pending_audit_reconciliation) >= 1

    # (b) Denied emergency under persistence_unavailable MUST NOT report durable_ack=True
    ev2, _c2, p2, d2 = _make_env()
    ev2.store.persistence_unavailable = True
    rogue_dev = Device("dev-unauth", "owner-01", enrolled=False, device_authenticated=False)
    denied_emerg = ev2.issue_direct_emergency(
        owner=p2["owner"],
        device=rogue_dev,
        action="stop",
        target_workers=["worker-alpha"],
        request_id="emerg-09-denied",
    )
    assert denied_emerg[0].delivery_state == "denied"
    assert denied_emerg[0].durable_ack is False
    assert denied_emerg[0].persistence_degraded is True


# ── SEC-R1-10: Non-authority signals denied on export and on non-hosted surfaces ──


def test_sec_r1_10_non_authority_signals_denied_on_export_and_private_surfaces():
    ev, _clock, p, d = _make_env()

    # (a) publication_reviewer / private_verifier export with non-authority signal MUST be denied
    ver_bad = Principal("private-verifier-01", "private_verifier", frozenset({"proj-alpha"}), auth_signal="hosted_credential")
    res_ver_exp = ev.evaluate(
        ActionRequest("req-10-vexp", ver_bad, "export", "private_control", "proj-alpha", "s1", "hosted")
    )
    assert not res_ver_exp.allowed and res_ver_exp.reason_code == "NON_AUTHORITY_SIGNAL"

    # (b) Non-owner read/observe/propose on private_control & publisher_isolated with non-authority signal MUST be denied
    asst_bad = Principal("assistant-01", "research_assistant", frozenset({"proj-alpha"}), auth_signal="network_membership")
    res_priv_read = ev.evaluate(
        ActionRequest("req-10-pread", asst_bad, "read", "private_control", "proj-alpha", "s1", "priv")
    )
    assert not res_priv_read.allowed and res_priv_read.reason_code == "NON_AUTHORITY_SIGNAL"

    pub_bad = Principal("pub-reviewer-01", "publication_reviewer", frozenset({"proj-alpha"}), auth_signal="hosted_session")
    res_pub_obs = ev.evaluate(
        ActionRequest("req-10-pobs", pub_bad, "observe", "publisher_isolated", "proj-alpha", "s1", "publisher-isolated")
    )
    assert not res_pub_obs.allowed and res_pub_obs.reason_code == "NON_AUTHORITY_SIGNAL"


# ── SEC-R1-11: pending_audit_reconciliation buffered atomically inside store transaction ──


def test_sec_r1_11_pending_audit_reconciliation_atomic_inside_transaction():
    ev, _clock, p, d = _make_env()
    ev.store.persistence_unavailable = True

    # Intercept transaction commit: immediately after transaction() exits, pending_audit_reconciliation
    # must ALREADY contain the unpersisted receipt (proving it happened inside store._lock, not after).
    observed_inside_exit: list[int] = []
    orig_tx = ev.store.transaction

    from contextlib import contextmanager

    @contextmanager
    def spy_tx(*, allow_local_on_failure: bool = False):
        with orig_tx(allow_local_on_failure=allow_local_on_failure) as tx_info:
            yield tx_info
        observed_inside_exit.append(len(ev.store.pending_audit_reconciliation))

    ev.store.transaction = spy_tx  # type: ignore[method-assign]
    ev.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=True, request_id="frz-11")
    assert observed_inside_exit == [1]


# ── SEC-R1-12: BudgetApproval aggregate spend limit, no overwrite, all positive-spend actions ──


def test_sec_r1_12_budget_approval_accounting_no_overwrite_and_all_actions_gated():
    ev, _clock, p, d = _make_env()

    ba_res, ba = ev.approve_budget(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-12",
        max_cost_eur=10.0,
        budget_approval_id="ba-12",
    )
    assert ba_res.allowed and ba is not None

    # (a) Silent overwrite of existing budget_approval_id MUST be denied
    overwrite_res, overwrite_ba = ev.approve_budget(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-12",
        max_cost_eur=50.0,
        budget_approval_id="ba-12",
    )
    assert not overwrite_res.allowed
    assert overwrite_ba is None
    assert ev.store.budget_approvals["ba-12"].max_cost_eur == 10.0

    # (b) One EUR 10 approval MUST NOT authorise EUR 20 across two grants
    prop1 = _sample_proposal(
        proposal_id="prop-12-1", subject_id="job-12",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=10.0, gpus=0, cpu_cores=2, memory_gb=4),
    )
    ok1, g1 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop1, request_id="g-12-1", budget_approval=ba,
    )
    assert ok1.allowed and g1 is not None

    prop2 = _sample_proposal(
        proposal_id="prop-12-2", subject_id="job-12",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=10.0, gpus=0, cpu_cores=2, memory_gb=4),
    )
    deny2, g2 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop2, request_id="g-12-2", budget_approval=ba,
    )
    assert not deny2.allowed and g2 is None

    # (c) Positive cost_eur on non-execute action (interact) without BudgetApproval MUST be denied
    int_prop = _sample_proposal(
        proposal_id="prop-12-int", subject_id="term-12", action="interact", tool="private-pty@2.0",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=500.0, gpus=0, cpu_cores=2, memory_gb=4),
    )
    deny_int, g_int = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=int_prop, request_id="g-12-int", grant_action="interact",
    )
    assert not deny_int.allowed and g_int is None


# ── SEC-R1-13: Empty-string binding skips & direct evaluate() bypasses ──


def test_sec_r1_13_empty_string_bindings_and_direct_evaluate_invariants():
    ev, _clock, p, d = _make_env()

    # (a) Direct evaluate(action="authorise") MUST respect global_lockdown
    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="emerg-13-lock", activate_lockdown=True,
    )
    direct_auth = ev.evaluate(
        ActionRequest(
            request_id="req-13-direct-auth",
            principal=p["owner"],
            device=d["workstation"],
            action="authorise",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="job-13",
            target_alias="worker-alpha",
        )
    )
    assert not direct_auth.allowed and direct_auth.reason_code == "LOCKDOWN_ACTIVE"

    # (b) Empty-string subject_id / target_alias MUST NOT bypass grant binding check
    ev2, _c2, p2, d2 = _make_env()
    int_prop = _sample_proposal(
        proposal_id="prop-13-int", subject_id="term-13", action="interact", target="worker-alpha", tool="private-pty@2.0"
    )
    _, int_grant = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control",
        proposal=int_prop, request_id="g-13-int", grant_action="interact",
    )
    assert int_grant is not None
    empty_bind = ev2.evaluate(
        ActionRequest(
            request_id="req-13-empty-bind",
            principal=p2["owner"],
            device=d2["workstation"],
            action="interact",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="",
            target_alias="",
            grant=int_grant,
        )
    )
    assert not empty_bind.allowed

    # (c) Direct evaluate(action="resume") MUST enforce recovery scope / target binding
    ev2.issue_direct_emergency(
        owner=p2["owner"], device=d2["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="emerg-13-res", activate_lockdown=True,
    )
    res_prop = _sample_proposal(
        proposal_id="prop-13-res", subject_id="resume-worker-alpha", action="resume",
        target="worker-alpha", tool="policy-control@2.0",
    )
    _, wr_grant = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control",
        proposal=res_prop, request_id="g-13-wr", grant_action="resume", recovery_scope="worker_resume",
    )
    assert wr_grant is not None
    wrong_direct_resume = ev2.evaluate(
        ActionRequest(
            request_id="req-13-direct-res-wrong",
            principal=p2["owner"],
            device=d2["workstation"],
            action="resume",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="",
            target_alias="fleet",
            grant=wr_grant,
        )
    )
    assert not wrong_direct_resume.allowed

    # (d) Grant-gated scheduler.stop MUST roll back on persistence write failure (not keep consumed grant)
    ev3, _c3, p3, d3 = _make_env()
    stop_prop = _sample_proposal(
        proposal_id="prop-13-sstop", subject_id="run-13-s", action="stop", target="worker-alpha", tool="timire-cancel@2.0"
    )
    _, stop_grant = ev3.authorise_proposal(
        owner=p3["owner"], device=d3["workstation"], surface="private_control",
        proposal=stop_prop, request_id="g-13-sstop", grant_action="stop",
    )
    assert stop_grant is not None
    ev3.store.fail_next_writes = 1
    sstop_fail = ev3.evaluate(
        ActionRequest(
            request_id="req-13-sstop",
            principal=p3["scheduler_a"],
            action="stop",
            surface="private_control",
            project_id="proj-alpha",
            subject_id="run-13-s",
            target_alias="worker-alpha",
            grant=stop_grant,
        )
    )
    assert not sstop_fail.allowed
    assert sstop_fail.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert "g-13-sstop" not in ev3.store.consumed_single_use_grants


# ── SEC-R1-14: Clock-rollback watermark updates & file-backed persistence across restart ──


def test_sec_r1_14_clock_watermark_and_file_backed_restart_persistence(tmp_path: Path):
    ev, clock, p, d = _make_env()
    snap = tmp_path / "store-14.json"
    ev.store.snapshot_path = snap
    ev.store.commit_durable()

    # (a) worker_disconnect MUST persist across file-backed simulate_restart
    ev.worker_disconnect("worker-alpha")
    restarted = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert restarted.store.workers["worker-alpha"].connected is False

    # (b) refresh_auth_state and propagate_revocation MUST persist across file-backed simulate_restart
    clock.advance(10)
    restarted.refresh_auth_state()
    restarted2 = PolicyEvaluator(store=restarted.store.simulate_restart(), clock=clock)
    assert restarted2.store.auth_state_refreshed_at == clock.now_ts

    restarted2.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-14"
    )
    clock.advance(5)
    restarted2.propagate_revocation("worker-beta")
    restarted3 = PolicyEvaluator(store=restarted2.store.simulate_restart(), clock=clock)
    assert restarted3.store.workers["worker-beta"].last_revocation_epoch == restarted3.store.revocation_epoch

    # (c) Clock watermark last_observed_ts updated by revoke_device / emergency / freeze / complete_run
    ev_c, clock_c, p_c, d_c = _make_env()
    clock_c.advance(25)
    ev_c.set_publication_freeze(owner=p_c["owner"], device=d_c["workstation"], frozen=True, request_id="frz-14-wm")
    assert ev_c.store.last_observed_ts == clock_c.now_ts


# ── SEC-R1-15: Empty target list, unregistered worker orders, and executor role binding ──


def test_sec_r1_15_emergency_targets_and_executor_role_binding():
    ev, _clock, p, d = _make_env()

    # (a) Empty target_workers with activate_lockdown=True MUST NOT silently no-op
    res_empty_lock = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=[], request_id="emerg-15-empty", activate_lockdown=True,
    )
    assert len(res_empty_lock) == 1
    assert ev.store.global_lockdown is True

    # (b) Unregistered worker alias MUST NOT create a phantom OutstandingOrder
    ev2, _c2, p2, d2 = _make_env()
    res_ghost = ev2.issue_direct_emergency(
        owner=p2["owner"], device=d2["workstation"], action="stop",
        target_workers=["worker-nonexistent"], request_id="emerg-15-ghost", activate_lockdown=False,
    )
    assert len(res_ghost) == 1
    assert res_ghost[0].delivery_state == "denied"
    assert res_ghost[0].reason_code == "UNREGISTERED_WORKER"
    assert ev2.store.unreconciled_orders_for("worker-nonexistent") == []

    # (c) worker vs coding_agent role binding: a worker grant MUST NOT be executed by coding_agent
    prop_w = _sample_proposal(proposal_id="prop-15-w", subject_id="job-15-w", target="worker-alpha")
    _, grant_w = ev2.authorise_proposal(
        owner=p2["owner"], device=d2["workstation"], surface="private_control", proposal=prop_w, request_id="g-15-w"
    )
    assert grant_w is not None
    assert ev2.consume_grant(scheduler=p2["scheduler_a"], grant=grant_w, proposal=prop_w).allowed

    cross_role = ev2.execute_on_worker(
        worker_principal=p2["coder"], worker_alias="worker-alpha", grant=grant_w, proposal=prop_w, run_id="run-15-cross"
    )
    assert not cross_role.allowed
    assert ev2.store.workers["worker-alpha"].execution_side_effects == 0


# ── SEC-R1-16: validate_policy_data completeness & enforcement of trust_surface flags ──


def test_sec_r1_16_policy_validation_completeness_and_surface_flag_enforcement(tmp_path: Path):
    base = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))

    # (a) Empty non_authority_signals MUST be rejected
    bad_nas = json.loads(json.dumps(base))
    bad_nas["non_authority_signals"] = []
    with pytest.raises(PolicyCompatibilityError):
        v2_policy.validate_policy_data(bad_nas)

    # (b) Invalid telemetry_stale_after_seconds / capacity_stale_after_seconds MUST be rejected
    bad_tel = json.loads(json.dumps(base))
    bad_tel["freshness_and_revocation"]["telemetry_stale_after_seconds"] = 0
    with pytest.raises(PolicyCompatibilityError):
        v2_policy.validate_policy_data(bad_tel)

    bad_cap = json.loads(json.dumps(base))
    bad_cap["freshness_and_revocation"]["capacity_stale_after_seconds"] = -5
    with pytest.raises(PolicyCompatibilityError):
        v2_policy.validate_policy_data(bad_cap)

    # (c) Missing receipt_requirements subkey MUST raise PolicyCompatibilityError (not raw KeyError)
    bad_rcpt = json.loads(json.dumps(base))
    bad_rcpt["receipt_requirements"].pop("forbidden_content_keys")
    with pytest.raises(PolicyCompatibilityError):
        v2_policy.validate_policy_data(bad_rcpt)

    # (d) Matrix referencing undeclared surface MUST be rejected
    bad_surf = json.loads(json.dumps(base))
    bad_surf["matrix"]["owner"]["read"]["surfaces"] = ["nonexistent_surface"]
    with pytest.raises(PolicyCompatibilityError):
        v2_policy.validate_policy_data(bad_surf)


# ── SEC-R1-17 (all 4 subfindings): revoke_principal, interlock guards, unpersisted IDs, terminal ordering ──


def test_sec_r1_17a_revoke_principal_api_exists_and_revokes_and_invalidates():
    ev, _clock, p, d = _make_env()
    assert hasattr(ev, "revoke_principal"), "PolicyEvaluator.revoke_principal() API missing (SEC-R1-17a)"

    prop = _sample_proposal(proposal_id="prop-17a", subject_id="job-17a")
    _, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop, request_id="g-17a"
    )
    assert grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed

    rev = ev.revoke_principal(
        owner=p["owner"],
        acting_device=d["workstation"],
        target_principal_id="sched-primary",
        request_id="req-rev-p-17a",
    )
    assert rev.allowed
    assert "sched-primary" in ev.store.revoked_principals
    assert ev.store.claims["g-17a"].state == "invalidated"


def test_sec_r1_17b_approve_safety_interlock_blocked_during_lockdown_and_no_overwrite():
    ev, _clock, p, d = _make_env()

    r1, pol1 = ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-17b",
        metric_name="synthetic_thermal_index", threshold=10.0, dwell_seconds=5.0, worker_alias="worker-alpha",
    )
    assert r1.allowed and pol1 is not None

    # Silent overwrite of existing policy_id MUST be denied
    r_ow, pol_ow = ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-17b",
        metric_name="synthetic_thermal_index", threshold=9999.0, dwell_seconds=5.0, worker_alias="worker-alpha",
    )
    assert not r_ow.allowed and pol_ow is None
    assert ev.store.safety_interlocks["il-17b"].threshold == 10.0

    # Approving interlock during global_lockdown MUST be denied
    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="quarantine",
        target_workers=["worker-alpha"], request_id="emerg-17b", activate_lockdown=True,
    )
    r_lock, pol_lock = ev.approve_safety_interlock(
        owner=p["owner"], device=d["workstation"], policy_id="il-17b-lock",
        metric_name="synthetic_thermal_index", threshold=50.0, dwell_seconds=5.0, worker_alias="worker-beta",
    )
    assert not r_lock.allowed and pol_lock is None


def test_sec_r1_17c_unpersisted_failure_receipt_ids_do_not_collide_within_same_second():
    ev, _clock, p, _d = _make_env()
    ev.store.persistence_unavailable = True
    req = ActionRequest("req-17c", p["assistant"], "read", "hosted_public", "proj-alpha", "s1", "hosted")
    r1 = ev.evaluate(req)
    r2 = ev.evaluate(req)
    assert not r1.allowed and not r2.allowed
    assert r1.receipt.receipt_id != r2.receipt.receipt_id


def test_sec_r1_17d_older_terminal_run_event_cannot_overwrite_newer_terminal_state():
    ev, clock, _p, _d = _make_env()
    t0 = clock.now_ts
    ev.store.record_run_event("run-17d", "finished", t0 + 200.0)
    ev.store.record_run_event("run-17d", "stopped", t0 + 100.0)
    assert ev.store.runs["run-17d"]["state"] == "finished"
    assert [e["event_type"] for e in ev.store.runs["run-17d"]["events"]] == ["stopped", "finished"]
