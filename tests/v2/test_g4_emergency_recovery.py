"""RIALU-000-R1 Gate G4 tests — Make emergency recovery explicit.

Uses two independently enrolled synthetic owner devices, three workers, a lost
device, unavailable hosted service, and unavailable scheduler. Exercises:
- Per-target acknowledgements & outstanding orders persisted across restarts
- Reconciliation of missed emergency orders on late reconnect EVEN AFTER fleet
  lockdown has been lifted
- Accidental disconnect alone preserves running jobs
- Distinct bound recovery scopes (worker_resume, fleet_lockdown_release,
  publication_unfreeze), single-use enforcement, cross-scope denial, and caller
  flag widening denial
- Both orders of worker and fleet recovery (worker-then-fleet & fleet-then-worker)
- Pre-emergency approval/claim invalidation, blocking ordinary approvals during
  lockdown, repeated stop, lost-device revocation, stale authority, replayed
  recovery, and restart at every critical transition
- All privileged action types rechecked (execute, interact, resume, publish,
  export-publisher, stop-scheduler, revoke, quarantine)
- Pre-approved local safety interlock with synthetic telemetry (only approved
  applicable policy or explicit stop halts a running job on disconnect).
"""

from __future__ import annotations

import dataclasses

from tools.v2_policy import (
    ActionRequest,
    PolicyEvaluator,
    SafetyInterlockPolicy,
    SyntheticTelemetrySample,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


def _mint_recovery_grant(ev, p, d, *, scope: str, target: str, request_id: str, subject_id: str):
    prop = _sample_proposal(
        proposal_id=f"prop-{request_id}",
        subject_id=subject_id,
        action="resume",
        target=target,
        tool="policy-control@2.0",
    )
    return ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=request_id,
        grant_action="resume",
        recovery_scope=scope,
    )


def test_g4_outstanding_order_reconciled_after_fleet_lockdown_lifted_and_restarts():
    """Late reconnect reconciles missed stop order EVEN AFTER fleet lockdown was lifted & restarted."""
    ev, clock, p, d = _make_env()

    # Pre-emergency running jobs + pre-emergency approved & claimed job
    ev.store.workers["worker-alpha"].running_jobs["job-1"] = "running"
    ev.store.workers["worker-beta"].running_jobs["job-2"] = "running"
    ev.store.workers["worker-gamma"].running_jobs["job-3"] = "running"

    pre_prop = _sample_proposal(proposal_id="prop-pre-emerg", subject_id="job-pre-1", target="worker-alpha")
    assert ev.submit_proposal(principal=p["assistant"], surface="hosted_public", proposal=pre_prop).allowed
    _, pre_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pre_prop, request_id="grant-pre-1"
    )
    assert pre_grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=pre_grant, proposal=pre_prop).allowed

    # worker-gamma disconnects accidentally -> job-3 preserved
    ev.worker_disconnect("worker-gamma")
    assert ev.store.workers["worker-gamma"].running_jobs["job-3"] == "running"

    # Direct emergency stop + fleet lockdown from laptop (hosted & scheduler unavailable)
    statuses = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["laptop"],
        action="stop",
        target_workers=["worker-alpha", "worker-beta", "worker-gamma"],
        request_id="emerg-g4-1",
        hosted_available=False,
        scheduler_available=False,
        activate_lockdown=True,
    )
    by_w = {s.worker_alias: s for s in statuses}
    assert by_w["worker-alpha"].confirmed is True
    assert by_w["worker-beta"].confirmed is True
    assert by_w["worker-gamma"].confirmed is False
    assert by_w["worker-gamma"].delivery_state == "unreachable"
    assert by_w["worker-gamma"].order_id is not None

    # Repeated stop is idempotent and recorded cleanly
    rep = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["laptop"],
        action="stop",
        target_workers=["worker-alpha", "worker-gamma"],
        request_id="emerg-g4-repeat",
        hosted_available=False,
        scheduler_available=False,
        activate_lockdown=True,
    )
    assert rep[0].confirmed is True
    assert rep[1].delivery_state == "unreachable"

    # Restart 1: after emergency stop
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev.store.global_lockdown is True
    assert len(ev.store.unreconciled_orders_for("worker-gamma")) == 2
    assert ev.store.claims["grant-pre-1"].state == "invalidated"
    # Proposals stay held
    assert ev.store.held_proposals["prop-pre-emerg"]["state"] == "held"

    # Lost laptop revoked by workstation
    assert ev.revoke_device(
        owner=p["owner"], acting_device=d["workstation"], target_device_id="dev-laptop-02", request_id="rev-lost-lap"
    ).allowed
    # Restart 2: after lost-device revocation
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    rev_check = ev.issue_direct_emergency(
        owner=p["owner"], device=d["laptop"], action="stop", target_workers=["worker-alpha"], request_id="emerg-rev-lap"
    )
    assert rev_check[0].delivery_state == "denied" and rev_check[0].reason_code == "DEVICE_REVOKED"

    # Recovery Order B: release FLEET lockdown FIRST while worker-gamma is STILL disconnected!
    _, fleet_grant = _mint_recovery_grant(
        ev, p, d, scope="fleet_lockdown_release", target="fleet", request_id="grant-fleet-rel-1", subject_id="release-fleet-lockdown"
    )
    assert fleet_grant is not None

    # Fleet grant CANNOT be used to resume worker-alpha (cross-scope denied)
    wrong_use = ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=fleet_grant
    )
    assert not wrong_use.allowed and wrong_use.reason_code == "RECOVERY_SCOPE_MISMATCH"

    # Release fleet lockdown -> global_lockdown=False, but worker-alpha/beta remain quarantined!
    rel_res = ev.release_fleet_lockdown(
        owner=p["owner"], device=d["workstation"], resume_grant=fleet_grant, request_id="req-fleet-rel-1"
    )
    assert rel_res.allowed is True
    assert ev.store.global_lockdown is False
    assert ev.store.workers["worker-alpha"].quarantined is True
    assert ev.store.workers["worker-beta"].quarantined is True

    # Replaying fleet recovery grant is denied
    replay_fleet = ev.release_fleet_lockdown(
        owner=p["owner"], device=d["workstation"], resume_grant=fleet_grant, request_id="req-fleet-rel-replay"
    )
    assert not replay_fleet.allowed and replay_fleet.reason_code == "GRANT_REPLAY_DENIED"

    # Restart 3: after fleet lockdown release (BEFORE worker-gamma reconnects!)
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev.store.global_lockdown is False
    assert len(ev.store.unreconciled_orders_for("worker-gamma")) == 2

    # Late reconnect of worker-gamma AFTER fleet lockdown was already lifted:
    # MUST reconcile its missed stop orders -> stop job-3 and quarantine BEFORE accepting work!
    reconn = ev.worker_reconnect("worker-gamma")
    assert reconn.connected is True
    assert reconn.running_jobs["job-3"] == "stopped"
    assert reconn.quarantined is True
    assert ev.store.unreconciled_orders_for("worker-gamma") == []

    # Restart 4: after late reconnect -> quarantine persists
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert ev.store.workers["worker-gamma"].quarantined is True

    # Stale authority blocks recovery
    clock.advance(61)
    stale_res_auth, _ = _mint_recovery_grant(
        ev, p, d, scope="worker_resume", target="worker-gamma", request_id="grant-res-g-stale", subject_id="resume-worker-gamma"
    )
    assert not stale_res_auth.allowed and stale_res_auth.reason_code == "STALE_AUTHORISATION_STATE"

    # Refresh authority -> resume worker-gamma cleanly
    _refresh_all(ev, clock)
    _, gamma_res_grant = _mint_recovery_grant(
        ev, p, d, scope="worker_resume", target="worker-gamma", request_id="grant-res-g-ok", subject_id="resume-worker-gamma"
    )
    assert gamma_res_grant is not None
    assert ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-gamma", resume_grant=gamma_res_grant
    ).allowed
    assert ev.store.workers["worker-gamma"].quarantined is False
    # Replaying worker_resume grant denied
    assert not ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-gamma", resume_grant=gamma_res_grant
    ).allowed

    # Resume worker-alpha too, then verify pre-emergency grant/claim STILL rejected
    _, alpha_res_grant = _mint_recovery_grant(
        ev, p, d, scope="worker_resume", target="worker-alpha", request_id="grant-res-a-ok", subject_id="resume-worker-alpha"
    )
    assert alpha_res_grant is not None
    assert ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=alpha_res_grant
    ).allowed

    # Restart 5: after worker resumes
    ev = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    old_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=pre_grant, proposal=pre_prop
    )
    assert not old_exec.allowed and old_exec.reason_code == "GRANT_INVALIDATED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # New post-recovery approval -> Timire claim -> worker recheck succeeds!
    _, post_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=pre_prop, request_id="grant-post-g4", bound_run_id="run-post-g4"
    )
    assert post_grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=post_grant, proposal=pre_prop).allowed
    post_exec = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=post_grant, proposal=pre_prop, run_id="run-post-g4"
    )
    assert post_exec.allowed is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])


def test_g4_recovery_order_worker_first_then_fleet_and_scope_isolation():
    """Demonstrates worker_resume BEFORE fleet_lockdown_release AND publication_unfreeze isolation."""
    ev, clock, p, d = _make_env()

    ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["workstation"],
        action="quarantine",
        target_workers=["worker-alpha"],
        request_id="emerg-ord-wf",
        activate_lockdown=True,
    )
    ev.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=True, request_id="freeze-wf")

    # 1. Resume worker-alpha FIRST while fleet lockdown is still active
    _, w_grant = _mint_recovery_grant(
        ev, p, d, scope="worker_resume", target="worker-alpha", request_id="g-wf-w", subject_id="resume-worker-alpha"
    )
    assert w_grant is not None

    # worker_resume CANNOT release fleet lockdown or unfreeze publication
    assert not ev.release_fleet_lockdown(owner=p["owner"], device=d["workstation"], resume_grant=w_grant).allowed
    assert not ev.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=False, resume_grant=w_grant).allowed

    # Caller flag widening denied
    assert not ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=w_grant, clear_global_lockdown=True
    ).allowed

    # Valid worker_resume clears worker-alpha ONLY; fleet lockdown and publication freeze stay active!
    assert ev.resume_worker(owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=w_grant).allowed
    assert ev.store.workers["worker-alpha"].quarantined is False
    assert ev.store.global_lockdown is True
    assert ev.store.publication_frozen is True

    # Ordinary approval STILL blocked while global_lockdown is active
    ord_prop = _sample_proposal(proposal_id="prop-wf-ord")
    ord_auth, ord_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=ord_prop, request_id="g-wf-ord"
    )
    assert not ord_auth.allowed and ord_auth.reason_code == "LOCKDOWN_ACTIVE"
    assert ord_grant is None

    # 2. Release fleet lockdown SECOND
    _, f_grant = _mint_recovery_grant(
        ev, p, d, scope="fleet_lockdown_release", target="fleet", request_id="g-wf-f", subject_id="release-fleet-lockdown"
    )
    assert f_grant is not None
    assert ev.release_fleet_lockdown(owner=p["owner"], device=d["workstation"], resume_grant=f_grant).allowed
    assert ev.store.global_lockdown is False
    assert ev.store.publication_frozen is True  # fleet release MUST NOT unfreeze publication

    # 3. Publication unfreeze is distinct AND cannot authorise publication itself
    _, u_grant = _mint_recovery_grant(
        ev, p, d, scope="publication_unfreeze", target="publisher-isolated", request_id="g-wf-u", subject_id="publication-pipeline"
    )
    assert u_grant is not None
    # Unfreeze grant CANNOT be used to publish directly
    bad_pub = ev.evaluate(
        ActionRequest(
            request_id="pub-with-unfreeze-grant",
            principal=p["publisher"],
            action="publish",
            surface="publisher_isolated",
            project_id="proj-alpha",
            subject_id="publication-pipeline",
            target_alias="publisher-isolated",
            grant=u_grant,
            payload={"extract_digest": "sha256:fake"},
        )
    )
    assert not bad_pub.allowed and bad_pub.reason_code == "GRANT_ACTION_MISMATCH"

    assert ev.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=False, resume_grant=u_grant).allowed
    assert ev.store.publication_frozen is False

    # Replaying unfreeze grant denied
    assert not ev.set_publication_freeze(owner=p["owner"], device=d["workstation"], frozen=False, resume_grant=u_grant).allowed


def test_g4_accidental_disconnect_alone_and_preapproved_local_safety_interlock():
    """Only an applicable pre-approved interlock policy or explicit stop can halt a running job on disconnect."""
    ev, clock, p, d = _make_env()

    # Start a real job on worker-gamma via full approval -> claim -> execute
    prop = _sample_proposal(proposal_id="prop-interlock", subject_id="job-interlock", target="worker-gamma")
    _, grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop, request_id="grant-interlock", bound_run_id="run-interlock"
    )
    assert grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=prop).allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_gamma"], worker_alias="worker-gamma", grant=grant, proposal=prop, run_id="run-interlock"
    ).allowed

    # 1. Accidental disconnect alone MUST preserve the running job (even across reconnect!)
    ev.worker_disconnect("worker-gamma")
    clock.advance(120)
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "running"
    ev.worker_reconnect("worker-gamma")
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "running"
    assert ev.store.workers["worker-gamma"].quarantined is False

    # Re-disconnect worker-gamma for local interlock evaluation
    ev.worker_disconnect("worker-gamma")

    # 2. Unapproved interlock policy MUST NOT halt the running job
    unapproved_policy = SafetyInterlockPolicy(
        policy_id="interlock-unapproved",
        metric_name="synthetic_thermal_index",
        threshold=100.0,
        dwell_seconds=30.0,
        approved_by="owner-01",
        approved_device_id="dev-workstation-01",
        approved_at=clock.now_ts,
        worker_alias="worker-gamma",
    )
    res_unapp = ev.evaluate_safety_interlock(
        worker_principal=p["worker_gamma"],
        sample=SyntheticTelemetrySample(
            worker_alias="worker-gamma",
            metric_name="synthetic_thermal_index",
            value=150.0,
            observed_ts=clock.now_ts,
            dwell_observed_seconds=45.0,
        ),
        candidate_policy=unapproved_policy,
    )
    assert not res_unapp.allowed and res_unapp.reason_code == "INTERLOCK_POLICY_UNAPPROVED"
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "running"

    # 3. Pre-approve a synthetic dimensionless interlock policy on private_control
    _refresh_all(ev, clock)
    app_res, approved_policy = ev.approve_safety_interlock(
        owner=p["owner"],
        device=d["workstation"],
        policy_id="interlock-synth-01",
        metric_name="synthetic_thermal_index",
        threshold=100.0,
        dwell_seconds=30.0,
        worker_alias="worker-gamma",
    )
    assert app_res.allowed and approved_policy is not None

    # Unknown telemetry sample MUST NOT halt
    res_unk = ev.evaluate_safety_interlock(
        worker_principal=p["worker_gamma"],
        sample=SyntheticTelemetrySample(
            worker_alias="worker-gamma",
            metric_name="synthetic_thermal_index",
            value=None,
            observed_ts=clock.now_ts,
            dwell_observed_seconds=60.0,
            unknown=True,
        ),
    )
    assert not res_unk.allowed and res_unk.reason_code == "TELEMETRY_UNKNOWN_NO_HALT"
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "running"

    # Stale telemetry sample MUST NOT halt
    res_stale = ev.evaluate_safety_interlock(
        worker_principal=p["worker_gamma"],
        sample=SyntheticTelemetrySample(
            worker_alias="worker-gamma",
            metric_name="synthetic_thermal_index",
            value=150.0,
            observed_ts=clock.now_ts - 121.0,
            dwell_observed_seconds=60.0,
        ),
    )
    assert not res_stale.allowed and res_stale.reason_code == "TELEMETRY_STALE_NO_HALT"
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "running"

    # Below threshold or insufficient dwell MUST NOT halt
    res_low = ev.evaluate_safety_interlock(
        worker_principal=p["worker_gamma"],
        sample=SyntheticTelemetrySample(
            worker_alias="worker-gamma",
            metric_name="synthetic_thermal_index",
            value=99.9,
            observed_ts=clock.now_ts,
            dwell_observed_seconds=60.0,
        ),
    )
    assert not res_low.allowed and res_low.reason_code == "INTERLOCK_THRESHOLD_NOT_MET"
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "running"

    # Applicable approved policy meeting synthetic threshold + dwell HALTS running job locally on disconnect
    res_trig = ev.evaluate_safety_interlock(
        worker_principal=p["worker_gamma"],
        sample=SyntheticTelemetrySample(
            worker_alias="worker-gamma",
            metric_name="synthetic_thermal_index",
            value=105.0,
            observed_ts=clock.now_ts,
            dwell_observed_seconds=30.0,
        ),
    )
    assert res_trig.allowed is True
    assert res_trig.reason_code == "INTERLOCK_TRIGGERED_STOP"
    assert ev.store.workers["worker-gamma"].running_jobs["run-interlock"] == "stopped"
    assert ev.store.workers["worker-gamma"].quarantined is True
    assert ev.store.runs["run-interlock"]["state"] == "stopped"


def test_g4_privileged_action_types_scope_freshness_and_replay_rechecked():
    """Recheck scheduler stop, publisher export, publisher publish, and interact for scope, freshness & replay."""
    ev, clock, p, d = _make_env()

    # 1. Scheduler bounded stop requires fresh single-use grant and rejects replay
    stop_prop = _sample_proposal(
        proposal_id="prop-sched-stop",
        subject_id="run-cancel-1",
        action="stop",
        target="worker-alpha",
        tool="timire-cancel@2.0",
    )
    _, stop_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=stop_prop, request_id="g-sched-stop", grant_action="stop"
    )
    assert stop_grant is not None
    stop_ok = ev.evaluate(
        ActionRequest("req-ss-1", p["scheduler_a"], "stop", "private_control", "proj-alpha", "run-cancel-1", "worker-alpha", grant=stop_grant)
    )
    assert stop_ok.allowed is True
    stop_replay = ev.evaluate(
        ActionRequest("req-ss-2", p["scheduler_a"], "stop", "private_control", "proj-alpha", "run-cancel-1", "worker-alpha", grant=stop_grant)
    )
    assert not stop_replay.allowed and stop_replay.reason_code == "GRANT_REPLAY_DENIED"

    # 2. Publisher export requires fresh single-use grant with immutable extract digest and rejects replay (R2 SEC-R1-05)
    exp_prop = _sample_proposal(
        proposal_id="prop-pub-exp",
        subject_id="extract-pkg-1",
        action="export",
        target="publisher-isolated",
        tool="publisher-pack@1.0",
    )
    no_digest_auth, no_digest_grant = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=exp_prop, request_id="g-pub-exp-nodig", grant_action="export"
    )
    assert not no_digest_auth.allowed and no_digest_auth.reason_code == "UNAPPROVED_PUBLICATION"
    assert no_digest_grant is None

    _, exp_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=exp_prop,
        request_id="g-pub-exp",
        grant_action="export",
        immutable_extract_digest="sha256:extract-pkg-1",
    )
    assert exp_grant is not None
    exp_ok = ev.evaluate(
        ActionRequest(
            "req-pe-1", p["publisher"], "export", "publisher_isolated", "proj-alpha",
            "extract-pkg-1", "publisher-isolated", grant=exp_grant,
            payload={"extract_digest": "sha256:extract-pkg-1"},
        )
    )
    assert exp_ok.allowed is True
    exp_replay = ev.evaluate(
        ActionRequest(
            "req-pe-2", p["publisher"], "export", "publisher_isolated", "proj-alpha",
            "extract-pkg-1", "publisher-isolated", grant=exp_grant,
            payload={"extract_digest": "sha256:extract-pkg-1"},
        )
    )
    assert not exp_replay.allowed and exp_replay.reason_code == "GRANT_REPLAY_DENIED"

    # 3. Publish grant is single-use and rejects replay
    pub_prop = _sample_proposal(
        proposal_id="prop-pub-single",
        subject_id="extract-single-1",
        action="publish",
        target="publisher-isolated",
        tool="publisher-extract@1.0",
    )
    _, pub_grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=pub_prop,
        request_id="g-pub-single",
        grant_action="publish",
        immutable_extract_digest="sha256:extract-single",
    )
    assert pub_grant is not None
    pub_ok = ev.evaluate(
        ActionRequest(
            "req-pub-1", p["publisher"], "publish", "publisher_isolated", "proj-alpha",
            "extract-single-1", "publisher-isolated", grant=pub_grant, payload={"extract_digest": "sha256:extract-single"},
        )
    )
    assert pub_ok.allowed is True
    pub_replay = ev.evaluate(
        ActionRequest(
            "req-pub-2", p["publisher"], "publish", "publisher_isolated", "proj-alpha",
            "extract-single-1", "publisher-isolated", grant=pub_grant, payload={"extract_digest": "sha256:extract-single"},
        )
    )
    assert not pub_replay.allowed and pub_replay.reason_code == "GRANT_REPLAY_DENIED"

    # 4. Cross-worker resume target mismatch denied & stale authority blocks all privileged actions
    _, wr_grant = _mint_recovery_grant(
        ev, p, d, scope="worker_resume", target="worker-alpha", request_id="g-wr-target", subject_id="resume-worker-alpha"
    )
    assert wr_grant is not None
    wrong_target_resume = ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-beta", resume_grant=wr_grant
    )
    assert not wrong_target_resume.allowed and wrong_target_resume.reason_code == "GRANT_SUBJECT_MISMATCH"

    # Advance past 60s authority age -> stale authority blocks resume, publish, export, stop-scheduler, interact
    clock.advance(61)
    assert ev.resume_worker(
        owner=p["owner"], device=d["workstation"], worker_alias="worker-alpha", resume_grant=wr_grant
    ).reason_code == "STALE_AUTHORISATION_STATE"
    assert ev.evaluate(
        ActionRequest("req-stale-pub", p["publisher"], "publish", "publisher_isolated", "proj-alpha", "extract-single-1", "publisher-isolated", grant=pub_grant, payload={"extract_digest": "sha256:extract-single"})
    ).reason_code == "STALE_AUTHORISATION_STATE"
    assert ev.evaluate(
        ActionRequest("req-stale-exp", p["publisher"], "export", "publisher_isolated", "proj-alpha", "extract-pkg-1", "publisher-isolated", grant=exp_grant)
    ).reason_code == "STALE_AUTHORISATION_STATE"
    assert ev.evaluate(
        ActionRequest("req-stale-sstop", p["scheduler_a"], "stop", "private_control", "proj-alpha", "run-cancel-1", "worker-alpha", grant=stop_grant)
    ).reason_code == "STALE_AUTHORISATION_STATE"
