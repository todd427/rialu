"""RIALU-000-R1 Gate G3 tests — Exercise real contention within the offline model.

Concurrency boundary tested:
- In-process multi-threaded contention over a single shared authoritative
  `DurablePolicyStore` synchronised internally with stdlib `threading.RLock`.
- No network, no child processes, no sleep-based contention, no test-side locks
  wrapping evaluator calls.
- Does NOT claim distributed consensus, multi-host locking, or crash durability.
"""

from __future__ import annotations

import threading
from typing import Any

from tools.v2_policy import PolicyEvaluator
from tests.v2.test_policy_contract import _make_env, _sample_proposal

CONTENTION_ROUNDS = 100
THREAD_TIMEOUT_SECONDS = 5.0


def run_scheduler_contention_rounds(rounds: int = CONTENTION_ROUNDS) -> dict[str, Any]:
    """Run `rounds` fresh rounds of two concurrent scheduler consumers competing for one approval."""
    stats: dict[str, Any] = {
        "scenario": "concurrent_scheduler_consumers",
        "rounds": rounds,
        "participants_per_round": 2,
        "total_wins": 0,
        "total_denials": 0,
        "total_claims": 0,
        "missing_or_duplicate_events": 0,
        "exceptions": 0,
        "timeouts": 0,
    }

    for i in range(rounds):
        ev, _clock, p, d = _make_env()
        proposal = _sample_proposal(proposal_id=f"prop-g3-s-{i}", subject_id=f"job-g3-s-{i}")
        auth_res, grant = ev.authorise_proposal(
            owner=p["owner"],
            device=d["workstation"],
            surface="private_control",
            proposal=proposal,
            request_id=f"grant-g3-s-{i}",
        )
        assert auth_res.allowed and grant is not None

        barrier = threading.Barrier(2)
        ready_flags = [False, False]
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def contender(idx: int, sched_key: str) -> None:
            try:
                ready_flags[idx] = True
                barrier.wait(timeout=THREAD_TIMEOUT_SECONDS)
                outcomes[idx] = ev.consume_grant(
                    scheduler=p[sched_key],
                    grant=grant,
                    proposal=proposal,
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=contender, args=(0, "scheduler_a"))
        t1 = threading.Thread(target=contender, args=(1, "scheduler_b"))
        t0.start()
        t1.start()
        t0.join(timeout=THREAD_TIMEOUT_SECONDS)
        t1.join(timeout=THREAD_TIMEOUT_SECONDS)

        if t0.is_alive() or t1.is_alive():
            stats["timeouts"] += 1
            continue
        if errors:
            stats["exceptions"] += len(errors)
            continue

        assert ready_flags == [True, True]
        wins = [r for r in outcomes if r is not None and r.allowed]
        denials = [r for r in outcomes if r is not None and not r.allowed]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "GRANT_REPLAY_DENIED"
        assert len(ev.store.claims) == 1
        assert len(ev.store.consumed_grants) == 1

        consume_receipts = [r for r in ev.store.receipts.values() if r.action == "consume"]
        if len(consume_receipts) != 2 or len({r.receipt_id for r in consume_receipts}) != 2:
            stats["missing_or_duplicate_events"] += 1

        stats["total_wins"] += len(wins)
        stats["total_denials"] += len(denials)
        stats["total_claims"] += len(ev.store.claims)

    return stats


def run_worker_delivery_contention_rounds(rounds: int = CONTENTION_ROUNDS) -> dict[str, Any]:
    """Run `rounds` fresh rounds of two concurrent worker deliveries competing for one valid claim."""
    stats: dict[str, Any] = {
        "scenario": "concurrent_worker_deliveries",
        "rounds": rounds,
        "participants_per_round": 2,
        "total_wins": 0,
        "total_denials": 0,
        "total_starts": 0,
        "total_side_effects": 0,
        "missing_or_duplicate_events": 0,
        "exceptions": 0,
        "timeouts": 0,
    }

    for i in range(rounds):
        ev, _clock, p, d = _make_env()
        proposal = _sample_proposal(proposal_id=f"prop-g3-w-{i}", subject_id=f"job-g3-w-{i}")
        auth_res, grant = ev.authorise_proposal(
            owner=p["owner"],
            device=d["workstation"],
            surface="private_control",
            proposal=proposal,
            request_id=f"grant-g3-w-{i}",
        )
        assert auth_res.allowed and grant is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal).allowed

        barrier = threading.Barrier(2)
        ready_flags = [False, False]
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def deliver(idx: int) -> None:
            try:
                ready_flags[idx] = True
                barrier.wait(timeout=THREAD_TIMEOUT_SECONDS)
                outcomes[idx] = ev.execute_on_worker(
                    worker_principal=p["worker_alpha"],
                    worker_alias="worker-alpha",
                    grant=grant,
                    proposal=proposal,
                    run_id=f"run-g3-w-{i}-t{idx}",
                    attempt_id=f"att-g3-w-{i}-t{idx}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=deliver, args=(0,))
        t1 = threading.Thread(target=deliver, args=(1,))
        t0.start()
        t1.start()
        t0.join(timeout=THREAD_TIMEOUT_SECONDS)
        t1.join(timeout=THREAD_TIMEOUT_SECONDS)

        if t0.is_alive() or t1.is_alive():
            stats["timeouts"] += 1
            continue
        if errors:
            stats["exceptions"] += len(errors)
            continue

        assert ready_flags == [True, True]
        wins = [r for r in outcomes if r is not None and r.allowed]
        denials = [r for r in outcomes if r is not None and not r.allowed]
        assert len(wins) == 1
        assert len(denials) == 1
        assert denials[0].reason_code == "EXECUTION_REPLAY_DENIED"
        assert ev.store.claims[f"grant-g3-w-{i}"].state == "started"
        assert len(ev.store.executed_grants) == 1
        assert ev.store.workers["worker-alpha"].execution_side_effects == 1
        assert len(ev.store.workers["worker-alpha"].running_jobs) == 1
        assert ev.store.verify_start_lineage() == (True, [])

        exec_receipts = [r for r in ev.store.receipts.values() if r.action == "execute"]
        if len(exec_receipts) != 2 or len({r.receipt_id for r in exec_receipts}) != 2:
            stats["missing_or_duplicate_events"] += 1

        stats["total_wins"] += len(wins)
        stats["total_denials"] += len(denials)
        stats["total_starts"] += len(ev.store.executed_grants)
        stats["total_side_effects"] += ev.store.workers["worker-alpha"].execution_side_effects

    return stats


def test_g3_100_rounds_concurrent_scheduler_consumers():
    stats = run_scheduler_contention_rounds(CONTENTION_ROUNDS)
    assert stats["rounds"] == 100
    assert stats["total_wins"] == 100
    assert stats["total_denials"] == 100
    assert stats["total_claims"] == 100
    assert stats["missing_or_duplicate_events"] == 0
    assert stats["exceptions"] == 0
    assert stats["timeouts"] == 0


def test_g3_100_rounds_concurrent_worker_deliveries():
    stats = run_worker_delivery_contention_rounds(CONTENTION_ROUNDS)
    assert stats["rounds"] == 100
    assert stats["total_wins"] == 100
    assert stats["total_denials"] == 100
    assert stats["total_starts"] == 100
    assert stats["total_side_effects"] == 100
    assert stats["missing_or_duplicate_events"] == 0
    assert stats["exceptions"] == 0
    assert stats["timeouts"] == 0


def test_g3_distinct_request_control_and_replay_after_state_reconstruction():
    ev, clock, p, d = _make_env()

    prop_a = _sample_proposal(proposal_id="prop-ctrl-a", subject_id="job-ctrl-a", target="worker-alpha")
    prop_b = _sample_proposal(proposal_id="prop-ctrl-b", subject_id="job-ctrl-b", target="worker-beta")
    _, grant_a = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_a, request_id="grant-ctrl-a"
    )
    _, grant_b = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control", proposal=prop_b, request_id="grant-ctrl-b"
    )
    assert grant_a is not None and grant_b is not None

    barrier = threading.Barrier(2)
    results: dict[str, Any] = {}
    errors: list[BaseException] = []

    def run_job(tag: str, sched: str, wrk: str, alias: str, grant: Any, prop: Any) -> None:
        try:
            barrier.wait(timeout=THREAD_TIMEOUT_SECONDS)
            c_res = ev.consume_grant(scheduler=p[sched], grant=grant, proposal=prop)
            e_res = ev.execute_on_worker(
                worker_principal=p[wrk], worker_alias=alias, grant=grant, proposal=prop, run_id=f"run-{tag}"
            )
            results[tag] = (c_res, e_res)
        except BaseException as exc:
            errors.append(exc)

    t0 = threading.Thread(target=run_job, args=("a", "scheduler_a", "worker_alpha", "worker-alpha", grant_a, prop_a))
    t1 = threading.Thread(target=run_job, args=("b", "scheduler_b", "worker_beta", "worker-beta", grant_b, prop_b))
    t0.start()
    t1.start()
    t0.join(timeout=THREAD_TIMEOUT_SECONDS)
    t1.join(timeout=THREAD_TIMEOUT_SECONDS)
    assert not t0.is_alive() and not t1.is_alive()
    assert errors == []

    # Distinct-request control: BOTH eligible jobs succeed
    assert results["a"][0].allowed and results["a"][1].allowed
    assert results["b"][0].allowed and results["b"][1].allowed
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev.store.workers["worker-beta"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])

    # Replay checks after full state reconstruction
    ev_reopened = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
    assert not ev_reopened.consume_grant(scheduler=p["scheduler_a"], grant=grant_a, proposal=prop_a).allowed
    replay_a = ev_reopened.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha", grant=grant_a, proposal=prop_a
    )
    assert not replay_a.allowed and replay_a.reason_code == "EXECUTION_REPLAY_DENIED"
    assert ev_reopened.store.workers["worker-alpha"].execution_side_effects == 1

    # Accidental disconnect preserves existing running job
    ev_reopened.worker_disconnect("worker-alpha")
    assert ev_reopened.store.workers["worker-alpha"].running_jobs["run-a"] == "running"


def test_g3_deterministic_restriction_before_launch_and_launch_before_restriction():
    # Order A: Restriction committed BEFORE launch -> launch denied with 0 side effects
    ev_a, _clock_a, p_a, d_a = _make_env()
    prop_a = _sample_proposal(proposal_id="prop-ord-a", subject_id="job-ord-a")
    _, grant_a = ev_a.authorise_proposal(
        owner=p_a["owner"], device=d_a["workstation"], surface="private_control", proposal=prop_a, request_id="grant-ord-a"
    )
    assert grant_a is not None
    assert ev_a.consume_grant(scheduler=p_a["scheduler_a"], grant=grant_a, proposal=prop_a).allowed

    restriction_committed = threading.Event()
    out_a: dict[str, Any] = {}

    def restrict_first() -> None:
        out_a["emerg"] = ev_a.issue_direct_emergency(
            owner=p_a["owner"],
            device=d_a["laptop"],
            action="quarantine",
            target_workers=["worker-alpha"],
            request_id="emerg-ord-a",
            activate_lockdown=True,
        )
        restriction_committed.set()

    def launch_second() -> None:
        assert restriction_committed.wait(timeout=THREAD_TIMEOUT_SECONDS)
        out_a["exec"] = ev_a.execute_on_worker(
            worker_principal=p_a["worker_alpha"],
            worker_alias="worker-alpha",
            grant=grant_a,
            proposal=prop_a,
            run_id="run-ord-a",
        )

    ta1 = threading.Thread(target=restrict_first)
    ta2 = threading.Thread(target=launch_second)
    ta1.start()
    ta2.start()
    ta1.join(timeout=THREAD_TIMEOUT_SECONDS)
    ta2.join(timeout=THREAD_TIMEOUT_SECONDS)
    assert not ta1.is_alive() and not ta2.is_alive()

    assert out_a["emerg"][0].confirmed is True
    assert out_a["exec"].allowed is False
    assert out_a["exec"].reason_code == "LOCKDOWN_ACTIVE"
    assert ev_a.store.workers["worker-alpha"].execution_side_effects == 0
    assert ev_a.store.workers["worker-alpha"].running_jobs == {}

    # Order B: Launch committed BEFORE emergency stop -> job starts, then emergency stop halts it cleanly
    ev_b, _clock_b, p_b, d_b = _make_env()
    prop_b = _sample_proposal(proposal_id="prop-ord-b", subject_id="job-ord-b")
    _, grant_b = ev_b.authorise_proposal(
        owner=p_b["owner"], device=d_b["workstation"], surface="private_control", proposal=prop_b, request_id="grant-ord-b"
    )
    assert grant_b is not None
    assert ev_b.consume_grant(scheduler=p_b["scheduler_a"], grant=grant_b, proposal=prop_b).allowed

    launch_committed = threading.Event()
    out_b: dict[str, Any] = {}

    def launch_first() -> None:
        out_b["exec"] = ev_b.execute_on_worker(
            worker_principal=p_b["worker_alpha"],
            worker_alias="worker-alpha",
            grant=grant_b,
            proposal=prop_b,
            run_id="run-ord-b",
        )
        launch_committed.set()

    def stop_second() -> None:
        assert launch_committed.wait(timeout=THREAD_TIMEOUT_SECONDS)
        out_b["emerg"] = ev_b.issue_direct_emergency(
            owner=p_b["owner"],
            device=d_b["laptop"],
            action="stop",
            target_workers=["worker-alpha"],
            request_id="emerg-ord-b",
            activate_lockdown=True,
        )

    tb1 = threading.Thread(target=launch_first)
    tb2 = threading.Thread(target=stop_second)
    tb1.start()
    tb2.start()
    tb1.join(timeout=THREAD_TIMEOUT_SECONDS)
    tb2.join(timeout=THREAD_TIMEOUT_SECONDS)
    assert not tb1.is_alive() and not tb2.is_alive()

    assert out_b["exec"].allowed is True
    assert out_b["emerg"][0].confirmed is True
    assert ev_b.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev_b.store.workers["worker-alpha"].running_jobs["run-ord-b"] == "stopped"
    assert ev_b.store.runs["run-ord-b"]["state"] == "stopped"
    assert ev_b.store.workers["worker-alpha"].quarantined is True
    assert ev_b.store.verify_start_lineage() == (True, [])
