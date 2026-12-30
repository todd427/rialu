"""RIALU-000-R4 Deterministic Alternated Barrier-Synchronised Concurrency Suite (400 Rounds).

Exercises G1 & G2 race requirements with genuine eligible contenders and
alternated thread start order (`i % 2`) verifying both allowed orderings are
exercised with zero invariant violations:
1. 100 rounds: `complete_run` vs `revoke_principal` (completion/revocation race)
2. 100 rounds: `complete_run` vs `complete_run` (repeat completion mutual exclusion)
3. 100 rounds: `complete_run` persistence write failure + restart recovery
4. 100 rounds: `reconcile_uncertain_claim(confirmed_not_started=True)` vs
   `reconcile_persistence()` under degraded persistence

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from tools.v2_policy import (
    PersistenceWriteError,
    PolicyEvaluator,
    ResourceLimits,
)
from tests.v2.test_policy_contract import _make_env, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


def test_r4_race_100_rounds_complete_run_vs_revoke_principal_alternated():
    """100 rounds: authenticated complete_run races revoke_principal of the worker (both orderings exercised)."""
    complete_first = 0
    revoke_first = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-crv-{i}", subject_id=f"j-crv-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-crv-{i}", bound_run_id=f"run-crv-{i}",
        )
        assert g is not None
        assert ev.consume_grant(
            scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id=f"att-crv-{i}"
        ).allowed
        assert ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
            grant=g, proposal=prop, run_id=f"run-crv-{i}", attempt_id=f"att-crv-{i}",
        ).allowed

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_complete() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["complete"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha", run_id=f"run-crv-{i}", final_state="finished",
                        worker_principal=p["worker_alpha"], attempt_id=f"att-crv-{i}",
                    ))
                except ValueError as exc:
                    out["complete"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_revoke() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["revoke"] = ev.revoke_principal(
                    owner=p["owner"], acting_device=d["workstation"],
                    target_principal_id="worker-alpha-id", request_id=f"rev-crv-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_complete)
        t1 = threading.Thread(target=do_revoke)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["revoke"].allowed is True
        assert "worker-alpha-id" in ev.store.revoked_principals
        status, payload = out["complete"]
        if status == "ok":
            complete_first += 1
            assert payload["state"] == "finished"
            assert ev.store.workers["worker-alpha"].active_allocations == {}
            assert ev.store.verify_start_lineage() == (True, [])
        else:
            revoke_first += 1
            assert "PRINCIPAL_REVOKED" in payload or "WORKER_REVOCATION_EPOCH_STALE" in payload
            assert ev.store.runs[f"run-crv-{i}"]["state"] == "started"
            assert f"run-crv-{i}" in ev.store.workers["worker-alpha"].active_allocations
            assert ev.store.verify_start_lineage() == (True, [])

    assert complete_first > 0 and revoke_first > 0, (
        f"Skewed race: complete_first={complete_first}, revoke_first={revoke_first}"
    )


def test_r4_race_100_rounds_repeat_complete_run_mutual_exclusion_alternated():
    """100 rounds: two threads race to complete the same active run -> strictly 1 wins, 1 denied RUN_ALREADY_TERMINAL."""
    wins_0 = 0
    wins_1 = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(proposal_id=f"p-rep-{i}", subject_id=f"j-rep-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-rep-{i}", bound_run_id=f"run-rep-{i}",
        )
        assert g is not None
        assert ev.consume_grant(
            scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id=f"att-rep-{i}"
        ).allowed
        assert ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
            grant=g, proposal=prop, run_id=f"run-rep-{i}", attempt_id=f"att-rep-{i}",
        ).allowed

        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def do_comp(idx: int, final_state: str) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    outcomes[idx] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha", run_id=f"run-rep-{i}", final_state=final_state,
                        worker_principal=p["worker_alpha"], attempt_id=f"att-rep-{i}",
                        request_id=f"comp-rep-{i}-{idx}",
                    ))
                except ValueError as exc:
                    outcomes[idx] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_comp, args=(0, "finished"))
        t1 = threading.Thread(target=do_comp, args=(1, "failed"))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        ok_list = [idx for idx, item in enumerate(outcomes) if item[0] == "ok"]
        deny_list = [idx for idx, item in enumerate(outcomes) if item[0] == "denied"]
        assert len(ok_list) == 1 and len(deny_list) == 1
        assert "RUN_ALREADY_TERMINAL" in outcomes[deny_list[0]][1]
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        assert ev.store.verify_start_lineage() == (True, [])
        if ok_list[0] == 0:
            wins_0 += 1
        else:
            wins_1 += 1

    assert wins_0 > 0 and wins_1 > 0


def test_r4_race_100_rounds_complete_run_persistence_failure_and_restart_recovery(tmp_path: Path):
    """100 rounds: concurrent complete_run under single transient write failure rolls back cleanly, recovers after reconciliation & restart."""
    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        ev.store.snapshot_path = tmp_path / f"r4_comp_fail_{i}.json"
        ev.store.commit_durable()

        prop = _sample_proposal(proposal_id=f"p-cf-{i}", subject_id=f"j-cf-{i}")
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-cf-{i}", bound_run_id=f"run-cf-{i}",
        )
        assert g is not None
        assert ev.consume_grant(
            scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id=f"att-cf-{i}"
        ).allowed
        assert ev.execute_on_worker(
            worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
            grant=g, proposal=prop, run_id=f"run-cf-{i}", attempt_id=f"att-cf-{i}",
        ).allowed

        ev.store.fail_next_writes = 1
        barrier = threading.Barrier(2)
        outcomes: list[Any] = [None, None]
        errors: list[BaseException] = []

        def do_comp(idx: int) -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    ev.complete_run(
                        worker_alias="worker-alpha", run_id=f"run-cf-{i}", final_state="finished",
                        worker_principal=p["worker_alpha"], attempt_id=f"att-cf-{i}",
                        request_id=f"comp-cf-{i}-{idx}",
                    )
                    outcomes[idx] = "ok"
                except PersistenceWriteError:
                    outcomes[idx] = "write_failed"
                except ValueError as exc:
                    outcomes[idx] = f"denied:{exc}"
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_comp, args=(0,))
        t1 = threading.Thread(target=do_comp, args=(1,))
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        # Neither thread may succeed: first hits PersistenceWriteError and rolls back + sets reconciliation_required;
        # second sees RECONCILIATION_REQUIRED!
        assert "ok" not in outcomes
        assert outcomes.count("write_failed") == 1
        assert any(str(x).startswith("denied:RECONCILIATION_REQUIRED") for x in outcomes)
        assert ev.store.reconciliation_required is True
        assert ev.store.runs[f"run-cf-{i}"]["state"] == "started"
        assert f"run-cf-{i}" in ev.store.workers["worker-alpha"].active_allocations

        # Reconcile, restart from disk, and complete cleanly
        assert ev.reconcile_persistence(owner=p["owner"], device=d["workstation"]).allowed
        ev2 = PolicyEvaluator(store=ev.store.simulate_restart(), clock=clock)
        rec = ev2.complete_run(
            worker_alias="worker-alpha", run_id=f"run-cf-{i}", final_state="finished",
            worker_principal=p["worker_alpha"], attempt_id=f"att-cf-{i}",
        )
        assert rec["state"] == "finished" and rec["durable_ack"] is True
        assert ev2.store.verify_start_lineage() == (True, [])


def test_r4_race_100_rounds_reconcile_uncertain_claim_vs_reconcile_persistence_alternated():
    """100 rounds: uncertain-claim release races reconcile_persistence while degraded -> both orderings exercised safely."""
    blocked_before_reconcile = 0
    released_after_reconcile = 0
    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        prop = _sample_proposal(
            proposal_id=f"p-urc-{i}",
            subject_id=f"j-urc-{i}",
            limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=2, cpu_cores=8, memory_gb=32),
        )
        _, g = ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=prop, request_id=f"g-urc-{i}", bound_run_id=f"run-urc-{i}",
        )
        assert g is not None
        assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop).allowed
        assert ev.mark_claim_launch_uncertain(
            owner=p["owner"], device=d["workstation"], grant_request_id=f"g-urc-{i}"
        ).allowed

        # Trigger degraded persistence
        ev.store.fail_next_writes = 1
        assert ev.authorise_proposal(
            owner=p["owner"], device=d["workstation"], surface="private_control",
            proposal=_sample_proposal(proposal_id=f"p-urc-f-{i}", subject_id=f"j-urc-f-{i}"),
            request_id=f"g-urc-f-{i}",
        )[0].reason_code == "PERSISTENCE_WRITE_FAILED"
        assert ev.store.reconciliation_required is True

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_release() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["release"] = ev.reconcile_uncertain_claim(
                    owner=p["owner"], device=d["workstation"], grant_request_id=f"g-urc-{i}",
                    confirmed_not_started=True, request_id=f"rel-urc-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        def do_rec_persist() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["persist"] = ev.reconcile_persistence(
                    owner=p["owner"], device=d["workstation"], request_id=f"recp-urc-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_release)
        t1 = threading.Thread(target=do_rec_persist)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["persist"].allowed is True
        assert ev.store.reconciliation_required is False
        claim = ev.store.claims[f"g-urc-{i}"]
        if out["release"].allowed:
            released_after_reconcile += 1
            assert out["release"].reason_code == "UNCERTAIN_CLAIM_RELEASED"
            assert claim.launch_uncertain is False and claim.reserved_resources == {}
        else:
            blocked_before_reconcile += 1
            assert out["release"].reason_code == "RECONCILIATION_REQUIRED"
            assert claim.launch_uncertain is True and claim.reserved_resources["gpus"] == 2

    assert blocked_before_reconcile > 0 and released_after_reconcile > 0, (
        f"Skewed race: blocked={blocked_before_reconcile}, released={released_after_reconcile}"
    )
