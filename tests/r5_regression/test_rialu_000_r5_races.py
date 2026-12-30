"""RIALU-000-R5 Deterministic Alternated Barrier-Synchronised Concurrency Suite (400 Rounds).

Four 100-round non-vacuous barrier-synchronised concurrency suites with
alternated thread start ordering (`i % 2`) and zero test scheduler forcing:
1. Peer `coding_agent` `complete_run` vs legitimate starting `coding_agent`
   `complete_run` on a shared multi-agent worker (100 rounds).
2. Starting `coding_agent` `complete_run` vs `revoke_principal` with post-race
   peer-bypass denial and legitimate restrictive emergency stop cleanup (100 rounds).
3. Starting `coding_agent` `complete_run` vs owner `issue_direct_emergency(stop)`
   verifying exact atomic terminal attribution, terminal receipt, and lineage (100 rounds).
4. `worker_reconnect` order reconciliation under host clock rollback vs
   `complete_run`, verifying monotonic terminal lineage and zero auth refresh (100 rounds).

All identities, projects, devices, metrics, and paths are inert and synthetic.
Zero network calls, zero subprocesses, zero sleeps, zero production mutations.
"""

from __future__ import annotations

import threading
from typing import Any

from tools.v2_policy import Principal, ResourceLimits
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal

RACE_ROUNDS = 100
THREAD_TIMEOUT = 5.0


def _start_coding_run(ev, p, d, *, tag: str, gpus: int = 1):
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset(
        {"agent-coder-01", "agent-coder-02"}
    )
    prop = _sample_proposal(
        proposal_id=f"p-r5race-{tag}",
        subject_id=f"j-r5race-{tag}",
        target="worker-alpha",
        executor_role="coding_agent",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=0.0, gpus=gpus, cpu_cores=4, memory_gb=16),
    )
    res_a, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=prop,
        request_id=f"g-r5race-{tag}",
        bound_run_id=f"run-r5race-{tag}",
    )
    assert res_a.allowed and grant is not None
    assert ev.consume_grant(
        scheduler=p["scheduler_a"],
        grant=grant,
        proposal=prop,
        attempt_id=f"att-r5race-{tag}",
    ).allowed
    assert ev.execute_on_worker(
        worker_principal=p["coder"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=prop,
        run_id=f"run-r5race-{tag}",
        attempt_id=f"att-r5race-{tag}",
    ).allowed
    return prop, grant


def test_r5_race_100_peer_vs_owner_coding_agent_complete_run_alternated():
    """100 rounds: peer coding_agent races starting coding_agent on complete_run -> peer ALWAYS denied, starter ALWAYS wins, both orderings observed."""
    peer_before_starter = 0
    peer_after_starter = 0
    coder_peer = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))

    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _start_coding_run(ev, p, d, tag=f"po-{i}", gpus=1)
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_starter() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["starter"] = ev.complete_run(
                    worker_alias="worker-alpha",
                    run_id=f"run-r5race-po-{i}",
                    final_state="finished",
                    worker_principal=p["coder"],
                    attempt_id=f"att-r5race-po-{i}",
                )
            except BaseException as exc:
                errors.append(exc)

        def do_peer() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["peer"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha",
                        run_id=f"run-r5race-po-{i}",
                        final_state="cancelled",
                        worker_principal=coder_peer,
                        attempt_id=f"att-r5race-po-{i}",
                    ))
                except ValueError as exc:
                    out["peer"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_starter)
        t1 = threading.Thread(target=do_peer)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["starter"]["state"] == "finished"
        assert out["starter"]["completed_by"] == "agent-coder-01"
        assert out["peer"][0] == "denied"
        if "EXECUTOR_PRINCIPAL_MISMATCH" in out["peer"][1]:
            peer_before_starter += 1
        elif "RUN_ALREADY_TERMINAL" in out["peer"][1]:
            peer_after_starter += 1
        else:
            raise AssertionError(f"Unexpected peer denial reason: {out['peer'][1]}")
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        assert ev.store.verify_start_lineage() == (True, [])

    assert peer_before_starter > 0 and peer_after_starter > 0


def test_r5_race_100_coding_agent_complete_vs_revoke_and_peer_denial_alternated():
    """100 rounds: starting coding_agent complete_run races revoke_principal; when revoke wins, peer is still blocked and owner emergency stop cleans up."""
    comp_first = 0
    rev_first = 0
    coder_peer = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))

    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _start_coding_run(ev, p, d, tag=f"cr-{i}", gpus=1)
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha",
                        run_id=f"run-r5race-cr-{i}",
                        final_state="finished",
                        worker_principal=p["coder"],
                        attempt_id=f"att-r5race-cr-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_rev() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["rev"] = ev.revoke_principal(
                    owner=p["owner"],
                    acting_device=d["workstation"],
                    target_principal_id="agent-coder-01",
                    request_id=f"rev-r5race-cr-{i}",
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
        if out["comp"][0] == "ok":
            comp_first += 1
            assert ev.store.workers["worker-alpha"].active_allocations == {}
            assert ev.store.verify_start_lineage() == (True, [])
        else:
            rev_first += 1
            assert "PRINCIPAL_REVOKED" in out["comp"][1] or "WORKER_REVOCATION_EPOCH_STALE" in out["comp"][1]
            # Propagate revocation so peer has fresh epoch, then verify peer STILL cannot bypass!
            assert ev.propagate_revocation("worker-alpha")["confirmed"] is True
            try:
                ev.complete_run(
                    worker_alias="worker-alpha",
                    run_id=f"run-r5race-cr-{i}",
                    final_state="cancelled",
                    worker_principal=coder_peer,
                    attempt_id=f"att-r5race-cr-{i}",
                )
                raise AssertionError("Peer coding_agent should have been denied")
            except ValueError as exc:
                assert "EXECUTOR_PRINCIPAL_MISMATCH" in str(exc)
            assert f"run-r5race-cr-{i}" in ev.store.workers["worker-alpha"].active_allocations
            # Legitimate owner direct emergency stop releases resources cleanly
            st = ev.issue_direct_emergency(
                owner=p["owner"],
                device=d["workstation"],
                action="stop",
                target_workers=["worker-alpha"],
                request_id=f"em-r5race-cr-{i}",
                activate_lockdown=False,
            )
            assert st[0].confirmed is True
            assert ev.store.workers["worker-alpha"].active_allocations == {}
            assert ev.store.verify_start_lineage() == (True, [])

    assert comp_first > 0 and rev_first > 0


def test_r5_race_100_coding_agent_complete_vs_direct_emergency_stop_alternated():
    """100 rounds: starting coding_agent complete_run races owner direct emergency stop -> single atomic terminal state, valid receipt, both orderings observed."""
    comp_first = 0
    emerg_first = 0

    for i in range(RACE_ROUNDS):
        ev, _clock, p, d = _make_env()
        _start_coding_run(ev, p, d, tag=f"ce-{i}", gpus=1)
        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha",
                        run_id=f"run-r5race-ce-{i}",
                        final_state="finished",
                        worker_principal=p["coder"],
                        attempt_id=f"att-r5race-ce-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        def do_emerg() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["em"] = ev.issue_direct_emergency(
                    owner=p["owner"],
                    device=d["workstation"],
                    action="stop",
                    target_workers=["worker-alpha"],
                    request_id=f"em-r5race-ce-{i}",
                    activate_lockdown=False,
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
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        run_rec = ev.store.runs[f"run-r5race-ce-{i}"]
        assert run_rec.get("completion_receipt_id") in ev.store.receipts
        assert ev.store.verify_start_lineage() == (True, [])
        if out["comp"][0] == "ok":
            comp_first += 1
            assert run_rec["state"] == "finished"
            assert run_rec["terminal_source"] == "authenticated_completion"
            assert run_rec["completed_by"] == "agent-coder-01"
        else:
            emerg_first += 1
            assert "RUN_ALREADY_TERMINAL" in out["comp"][1]
            assert run_rec["state"] == "stopped"
            assert run_rec["terminal_source"] == "direct_emergency"
            assert run_rec["completed_by"] == "owner-01"

    assert comp_first > 0 and emerg_first > 0


def test_r5_race_100_reconnect_order_reconciliation_under_rollback_vs_complete_alternated():
    """100 rounds: worker_reconnect under clock rollback races complete_run -> monotonic terminal lineage, zero auth refresh, both pre/post reconnect denials observed."""
    comp_before_reconnect = 0
    comp_after_reconnect = 0

    for i in range(RACE_ROUNDS):
        ev, clock, p, d = _make_env()
        clock.advance(100)
        _refresh_all(ev, clock)
        _start_coding_run(ev, p, d, tag=f"rr-{i}", gpus=1)
        exec_ts = ev.store.executed_grants[f"g-r5race-rr-{i}"]["executed_at"]
        sync_before = ev.store.workers["worker-alpha"].last_auth_sync_ts

        ev.worker_disconnect("worker-alpha")
        ev.issue_direct_emergency(
            owner=p["owner"],
            device=d["workstation"],
            action="stop",
            target_workers=["worker-alpha"],
            request_id=f"em-r5race-rr-{i}",
            activate_lockdown=False,
        )
        clock.simulate_rollback(40)

        barrier = threading.Barrier(2)
        out: dict[str, Any] = {}
        errors: list[BaseException] = []

        def do_reconnect() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                out["rec"] = ev.worker_reconnect("worker-alpha")
            except BaseException as exc:
                errors.append(exc)

        def do_comp() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT)
                try:
                    out["comp"] = ("ok", ev.complete_run(
                        worker_alias="worker-alpha",
                        run_id=f"run-r5race-rr-{i}",
                        final_state="finished",
                        worker_principal=p["coder"],
                        attempt_id=f"att-r5race-rr-{i}",
                    ))
                except ValueError as exc:
                    out["comp"] = ("denied", str(exc))
            except BaseException as exc:
                errors.append(exc)

        t0 = threading.Thread(target=do_reconnect)
        t1 = threading.Thread(target=do_comp)
        if i % 2 == 0:
            t0.start(); t1.start()
        else:
            t1.start(); t0.start()
        t0.join(timeout=THREAD_TIMEOUT); t1.join(timeout=THREAD_TIMEOUT)
        assert not t0.is_alive() and not t1.is_alive() and errors == []

        assert out["comp"][0] == "denied"
        if "WORKER_DISCONNECTED" in out["comp"][1]:
            comp_before_reconnect += 1
        elif "CLOCK_ROLLBACK_DETECTED" in out["comp"][1] or "RUN_ALREADY_TERMINAL" in out["comp"][1]:
            comp_after_reconnect += 1
        else:
            raise AssertionError(f"Unexpected denial reason: {out['comp'][1]}")

        run_rec = ev.store.runs[f"run-r5race-rr-{i}"]
        assert run_rec["state"] == "stopped"
        assert run_rec["terminal_source"] == "emergency_order_reconciliation"
        assert run_rec["terminal_ts"] >= exec_ts
        assert ev.store.workers["worker-alpha"].last_auth_sync_ts == sync_before
        assert ev.store.workers["worker-alpha"].active_allocations == {}
        assert ev.store.verify_start_lineage() == (True, [])

    assert comp_before_reconnect > 0 and comp_after_reconnect > 0
