"""RIALU-000-R3 Bounded Deterministic Concurrency & Contention Suite (G4).

Exercises >= 100 barrier-synchronised deterministic race rounds (zero sleeps,
zero unbounded waits) across EVERY relevant R3 authority path:
1. 100 rounds: Concurrent single-use OwnerConfirmation proof consumption race
2. 100 rounds: Concurrent competing grants reserving identical bound_run_id
3. 100 rounds: Concurrent competing Timire claims reserving identical attempt_id
4. 100 rounds: Concurrent budget-bound consume vs budget-approver device revocation
5. 100 rounds: Concurrent publisher export (non-literal target) vs publication freeze
6. 100 rounds: Concurrent emergency lockdown vs recovery & revocation ack under degraded persistence

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import threading
from typing import Any

from tools.v2_policy import (
    ActionRequest,
    ResourceLimits,
    canonical_authorise_grant_operation,
    create_owner_confirmation,
)
from tests.v2.test_policy_contract import _make_env, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


def test_r3_race_100_rounds_concurrent_owner_confirmation_consumption():
    """100 rounds: two private_verifier threads race the SAME single-use OwnerConfirmation proof_id."""
    wins_0 = 0
    wins_1 = 0
    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-pf-{i}", subject_id=f"j-pf-{i}")
        op = canonical_authorise_grant_operation(
            proposal=prop, request_id=f"g-pf-{i}", surface="private_control",
            ttl_seconds=600, grant_action="execute",
            approval_epoch=ev.store.approval_epoch, revocation_epoch=ev.store.revocation_epoch,
            publication_epoch=ev.store.publication_epoch,
        )
        conf = create_owner_confirmation(
            owner=p["owner"], device=d["workstation"], operation=op,
            proof_id=f"pf-race-{i}", confirmed_at=clock.now_ts,
        )
        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def do_auth(idx: int) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.authorise_proposal(
                    owner=p["verifier"], device=None, surface="private_control",
                    proposal=prop, request_id=f"g-pf-{i}", owner_confirmation=conf,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_auth, args=(0,))
        t1 = threading.Thread(target=do_auth, args=(1,))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r, g in outcomes if r.allowed and g is not None]
        denials = [r for r, g in outcomes if not r.allowed and g is None]
        assert len(wins) == 1 and len(denials) == 1
        assert denials[0].reason_code in ("OWNER_CONFIRMATION_REPLAY_DENIED", "DUPLICATE_GRANT_REQUEST_ID")
        assert len(ev.store.issued_grants) == 1
        assert len(ev.store.consumed_owner_confirmations) == 1
        if outcomes[0][0].allowed:
            wins_0 += 1
        else:
            wins_1 += 1
    assert wins_0 > 0 and wins_1 > 0


def test_r3_race_100_rounds_competing_grants_same_bound_run_id():
    """100 rounds: two distinct proposals race to reserve the SAME bound_run_id at approval."""
    wins_0 = 0
    wins_1 = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        p1 = _sample_proposal(proposal_id=f"p-r1-{i}", subject_id=f"j-r1-{i}", limits=ResourceLimits(gpus=0))
        p2 = _sample_proposal(proposal_id=f"p-r2-{i}", subject_id=f"j-r2-{i}", limits=ResourceLimits(gpus=0))
        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def do_mint(idx: int, prop: Any, req_id: str) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.authorise_proposal(
                    owner=p["owner"], device=d["workstation"], surface="private_control",
                    proposal=prop, request_id=req_id, bound_run_id=f"run-shared-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_mint, args=(0, p1, f"g-r1-{i}"))
        t1 = threading.Thread(target=do_mint, args=(1, p2, f"g-r2-{i}"))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r, g in outcomes if r.allowed and g is not None]
        denials = [r for r, g in outcomes if not r.allowed and g is None]
        assert len(wins) == 1 and len(denials) == 1
        assert denials[0].reason_code == "RUN_ID_CONFLICT"
        assert len(ev.store.issued_grants) == 1
        if outcomes[0][0].allowed:
            wins_0 += 1
        else:
            wins_1 += 1
    assert wins_0 > 0 and wins_1 > 0


def test_r3_race_100_rounds_competing_claims_same_attempt_id():
    """100 rounds: two schedulers race distinct grants with the SAME attempt_id at Timire consume."""
    wins_0 = 0
    wins_1 = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        p1 = _sample_proposal(proposal_id=f"p-a1-{i}", subject_id=f"j-a1-{i}", limits=ResourceLimits(gpus=0))
        p2 = _sample_proposal(proposal_id=f"p-a2-{i}", subject_id=f"j-a2-{i}", limits=ResourceLimits(gpus=0))
        _, g1 = ev.authorise_proposal(owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p1, request_id=f"g-a1-{i}")
        _, g2 = ev.authorise_proposal(owner=p["owner"], device=d["workstation"], surface="private_control", proposal=p2, request_id=f"g-a2-{i}")
        assert g1 is not None and g2 is not None
        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def do_claim(idx: int, sched: Any, grant: Any, prop: Any) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                outcomes[idx] = ev.consume_grant(
                    scheduler=sched, grant=grant, proposal=prop, attempt_id=f"att-shared-{i}"
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_claim, args=(0, p["scheduler_a"], g1, p1))
        t1 = threading.Thread(target=do_claim, args=(1, p["scheduler_b"], g2, p2))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        wins = [r for r in outcomes if r.allowed]
        denials = [r for r in outcomes if not r.allowed]
        assert len(wins) == 1 and len(denials) == 1
        assert denials[0].reason_code == "ATTEMPT_ID_CONFLICT"
        assert len(ev.store.claims) == 1
        if outcomes[0].allowed:
            wins_0 += 1
        else:
            wins_1 += 1
    assert wins_0 > 0 and wins_1 > 0


def test_r3_race_100_rounds_budget_consume_vs_approver_device_revocation():
    """100 rounds: budget-bound consume races revocation of budget-approving device (no substitution)."""
    consume_first = 0
    revoke_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _, ba1 = ev.approve_budget(
            owner=p["owner"], device=d["laptop"], surface="private_control",
            project_id="proj-alpha", subject_id=f"j-bdr-{i}", max_cost_eur=10.0,
            budget_approval_id=f"ba-bdr-{i}",
        )
        assert ba1 is not None
        prop = _sample_proposal(
            proposal_id=f"p-bdr-{i}", subject_id=f"j-bdr-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=10.0, gpus=0, cpu_cores=2, memory_gb=4),
        )
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-bdr-{i}", budget_approval=ba1,
        )
        assert g is not None
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_consume() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["consume"] = ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop)
            except BaseException as exc:
                errors.append(exc)

        def do_revoke() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["revoke"] = ev.revoke_device(
                    owner=p["owner"], acting_device=d["workstation"],
                    target_device_id="dev-laptop-02", request_id=f"rev-bdr-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_consume)
        t1 = threading.Thread(target=do_revoke)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []
        assert out["revoke"].allowed is True
        if out["consume"].allowed:
            consume_first += 1
        else:
            revoke_first += 1
        # Regardless of who won consume vs revoke, subsequent execute MUST be denied because ba1 device is revoked
        ev.propagate_revocation("worker-alpha")
        exec_res = ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=g, proposal=prop
        )
        assert not exec_res.allowed
        assert ev.store.workers["worker-alpha"].execution_side_effects == 0
    assert consume_first > 0 and revoke_first > 0


def test_r3_race_100_rounds_publisher_export_non_literal_target_vs_freeze():
    """100 rounds: publication_reviewer.export to non-literal approved destination races publication freeze."""
    export_won = 0
    freeze_won = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        digest = f"sha256:mirror-race-{i}"
        exp_prop = _sample_proposal(
            proposal_id=f"p-mr-{i}", subject_id=f"ext-mr-{i}", action="export",
            target="public-mirror-01", tool="publisher-pack@1.0", executor_role="publication_reviewer",
        )
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=exp_prop, request_id=f"g-mr-{i}", grant_action="export",
            immutable_extract_digest=digest,
        )
        assert g is not None
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_export() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["export"] = ev.evaluate(
                    ActionRequest(
                        f"req-mr-{i}", p["publisher"], "export", "publisher_isolated",
                        "proj-alpha", f"ext-mr-{i}", "public-mirror-01",
                        grant=g, payload={"extract_digest": digest},
                    )
                )
            except BaseException as exc:
                errors.append(exc)

        def do_freeze() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["freeze"] = ev.set_publication_freeze(
                    owner=p["owner"], device=d["workstation"], frozen=True, request_id=f"frz-mr-{i}"
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_export)
        t1 = threading.Thread(target=do_freeze)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []
        assert out["freeze"].allowed is True
        assert ev.store.publication_frozen is True
        if out["export"].allowed:
            export_won += 1
            # Export won strictly before freeze; replaying it MUST fail
            assert not ev.evaluate(
                ActionRequest(
                    f"req-mr-replay-{i}", p["publisher"], "export", "publisher_isolated",
                    "proj-alpha", f"ext-mr-{i}", "public-mirror-01",
                    grant=g, payload={"extract_digest": digest},
                )
            ).allowed
        else:
            freeze_won += 1
            assert out["export"].reason_code in ("PUBLICATION_FROZEN", "GRANT_INVALIDATED", "PUBLICATION_EPOCH_MISMATCH")
            assert f"g-mr-{i}" not in ev.store.consumed_single_use_grants
    assert export_won > 0 and freeze_won > 0


def test_r3_race_100_rounds_emergency_recovery_and_degraded_revocation_ack():
    """100 rounds: emergency lockdown vs direct evaluate(resume) AND degraded propagate_revocation truthfulness."""
    resume_first = 0
    emerg_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        ev.issue_direct_emergency(
            owner=p["owner"], device=d["workstation"], action="quarantine",
            target_workers=["worker-alpha"], request_id=f"em1-{i}", activate_lockdown=False,
        )
        r_prop = _sample_proposal(
            proposal_id=f"p-er-{i}", subject_id="resume-worker-alpha", action="resume",
            target="worker-alpha", tool="policy-control@2.0",
        )
        _, r_grant = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=r_prop, request_id=f"g-er-{i}", grant_action="resume", recovery_scope="worker_resume",
        )
        assert r_grant is not None

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_resume() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["resume"] = ev.evaluate(
                    ActionRequest(
                        f"req-er-{i}", p["owner"], "resume", "private_control",
                        "proj-alpha", "resume-worker-alpha", "worker-alpha",
                        device=d["workstation"], grant=r_grant,
                    )
                )
            except BaseException as exc:
                errors.append(exc)

        def do_new_emerg() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["emerg"] = ev.issue_direct_emergency(
                    owner=p["owner"], device=d["laptop"], action="quarantine",
                    target_workers=["worker-alpha"], request_id=f"em2-{i}", activate_lockdown=True,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_resume)
        t1 = threading.Thread(target=do_new_emerg)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        # New emergency ALWAYS wins final state (worker quarantined & global_lockdown True)
        assert ev.store.global_lockdown is True
        assert ev.store.workers["worker-alpha"].quarantined is True
        if out["resume"].allowed:
            resume_first += 1
        else:
            emerg_first += 1
            assert out["resume"].reason_code in ("GRANT_INVALIDATED", "APPROVAL_EPOCH_MISMATCH")
            assert f"g-er-{i}" not in ev.store.consumed_single_use_grants

        # Degraded persistence revocation + propagation MUST report confirmed=False, durable_ack=False
        ev.store.persistence_unavailable = True
        rev_res = ev.revoke_device(
            owner=p["owner"], acting_device=d["workstation"],
            target_device_id="dev-laptop-02", request_id=f"rev-deg-{i}",
        )
        assert rev_res.durable_ack is False
        prop_status = ev.propagate_revocation("worker-alpha")
        assert prop_status["confirmed"] is False and prop_status["durable_ack"] is False
        assert ev.store.degraded_persistence is True and ev.store.reconciliation_required is True
    assert resume_first > 0 and emerg_first > 0
