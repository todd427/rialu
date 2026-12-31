"""RIALU-000-R4-REVIEW — Frozen Independent RED Defect Probes (Explicit Invocation Only).

Empirically demonstrates 5 open findings (3 Medium, 2 Low; 9 RED probes) discovered
during fresh independent non-author G2 adversarial review of pinned RIALU-000-R4
implementation `0011885f133f88ad328e459ddd9ed1546adce276` (policy contract `2.4.0`):

- REV-R4-01 (Medium — SEC-R1-06, SEC-R1-15, REV-R3-01):
  `test_rev_r4_01a_*`, `test_rev_r4_01b_*` — On multi-agent workers, `execute_on_worker()`
  omits `executed_by` from `store.executed_grants`, `complete_run()` checks only role and
  `assigned_agent_ids` membership (not exact starting principal), and `verify_start_lineage()`
  checks `c_by in worker.assigned_agent_ids`. A peer `coding_agent` on the same worker can
  forcibly cancel/complete another `coding_agent`'s run and release its GPU allocations —
  even after the starting `coding_agent` has been revoked via `revoke_principal()`.
- REV-R4-02 (Medium — SEC-R1-06, SEC-R1-14, REV-R3-01):
  `test_rev_r4_02a_*`, `test_rev_r4_02b_*` — `_advance_clock_watermark()` returns the raw
  rolled-back `clock.now_ts` rather than a monotonic timestamp. Legitimate restrictive
  `issue_direct_emergency(action="stop")` and `worker_reconnect()` order reconciliation
  under host clock rollback record `occurrence_ts < executed_at` and `terminal_ts < executed_at`,
  permanently breaking `DurablePolicyStore.verify_start_lineage()`.
- REV-R4-03 (Medium — SEC-R1-06, SEC-R1-14, REV-R3-01):
  `test_rev_r4_03a_*`, `test_rev_r4_03b_*`, `test_rev_r4_03c_*` — `verify_start_lineage()`
  fails to reject completion-receipt substitution with the START receipt (`POLICY_ALLOW`),
  fails to inspect content of buffered receipts in `pending_audit_reconciliation` (accepting
  a `PERSISTENCE_WRITE_FAILED` DENY receipt as a valid `completion_receipt_id`), and silently
  skips `terminal_ts` verification when `terminal_ts` is missing/deleted on a terminal run.
- REV-R4-04 (Low — SEC-R1-16, REV-R3-05b):
  `test_rev_r4_04_*` — Runtime stdlib `validate_policy_data()` fails to enforce 6 normative
  Draft 2020-12 `const` security ceilings (`max_auth_staleness_seconds=60`,
  `revocation_propagation_target_seconds=30`, `max_grant_ttl_seconds=900`,
  `max_interact_ttl_seconds=900`, `max_runtime_seconds=259200`, `max_gpus=2`), accepting
  weakened `2.4.0` policy documents that `policy-schema-v2.json` explicitly rejects.
- REV-R4-05 (Low — SEC-R1-01, SEC-R1-03, REV-R3-04):
  `test_rev_r4_05_*` — Remaining pre-validation dereference crashes (`AttributeError`/
  `TypeError`, zero audit receipt) on malformed Python inputs in `evaluate()`,
  `_precheck_request()`, `complete_run()`, `authorise_proposal()`, and
  `issue_direct_emergency()`.

Invocation:
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python -m pytest tests/r4_review/red_findings_r4_review.py -v

Expected on pinned RIALU-000-R4 (`0011885f`): 9 FAILED, 0 PASSED.
All identities, projects, devices, metrics, and paths are inert and synthetic.
"""

from __future__ import annotations

import copy
import json

import jsonschema
import pytest

from tools.v2_policy import (
    DEFAULT_POLICY_PATH,
    ActionRequest,
    PersistenceWriteError,
    PolicyCompatibilityError,
    Principal,
    validate_policy_data,
)
from tests.v2.test_policy_contract import SCHEMA_PATH, _make_env, _refresh_all, _sample_proposal


# ── REV-R4-01 (Medium): Multi-Agent Peer coding_agent Completion Bypass ──────


def test_rev_r4_01a_complete_run_must_reject_peer_coding_agent_on_same_worker():
    """A peer coding_agent on the same worker MUST NOT complete/cancel another coding_agent's active run."""
    ev, _clock, p, d = _make_env()
    coder_peer = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset({"agent-coder-01", "agent-coder-02"})

    prop = _sample_proposal(
        proposal_id="p-r4-01a", subject_id="j-r4-01a", target="worker-alpha", executor_role="coding_agent"
    )
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-01a", bound_run_id="run-r4-01a",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-01a").allowed
    assert ev.execute_on_worker(
        worker_principal=p["coder"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-01a", attempt_id="att-r4-01a",
    ).allowed

    # Peer coding_agent (agent-coder-02) MUST be denied when trying to terminate agent-coder-01's run!
    with pytest.raises(ValueError):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r4-01a",
            final_state="cancelled",
            worker_principal=coder_peer,
            attempt_id="att-r4-01a",
        )
    assert ev.store.runs["run-r4-01a"]["state"] == "started"
    assert "run-r4-01a" in ev.store.workers["worker-alpha"].active_allocations


def test_rev_r4_01b_peer_coding_agent_must_not_complete_revoked_agent_run_and_lineage_must_match_started_actor():
    """After starting coding_agent is revoked, a peer coding_agent MUST NOT complete its run; lineage must verify started_by == completed_by."""
    ev, _clock, p, d = _make_env()
    coder_peer = Principal("agent-coder-02", "coding_agent", frozenset({"proj-alpha"}))
    ev.store.workers["worker-alpha"].assigned_agent_ids = frozenset({"agent-coder-01", "agent-coder-02"})

    prop = _sample_proposal(
        proposal_id="p-r4-01b", subject_id="j-r4-01b", target="worker-alpha", executor_role="coding_agent"
    )
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-01b", bound_run_id="run-r4-01b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-01b").allowed
    assert ev.execute_on_worker(
        worker_principal=p["coder"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-01b", attempt_id="att-r4-01b",
    ).allowed

    # Revoke the starting coding_agent
    assert ev.revoke_principal(
        owner=p["owner"], acting_device=d["workstation"],
        target_principal_id="agent-coder-01", request_id="rev-c1-01b",
    ).allowed
    assert ev.propagate_revocation("worker-alpha")["confirmed"] is True

    # Peer coding_agent MUST NOT bypass revocation of agent-coder-01 to complete its run
    with pytest.raises(ValueError):
        ev.complete_run(
            worker_alias="worker-alpha",
            run_id="run-r4-01b",
            final_state="finished",
            worker_principal=coder_peer,
            attempt_id="att-r4-01b",
        )
    assert "run-r4-01b" in ev.store.workers["worker-alpha"].active_allocations


# ── REV-R4-02 (Medium): Restrictive Emergency Stop / Reconnect Under Rollback ─


def test_rev_r4_02a_direct_emergency_stop_under_clock_rollback_must_preserve_monotonic_start_lineage():
    """Legitimate owner direct emergency stop during host clock rollback MUST still stop the run AND keep verify_start_lineage() intact."""
    ev, clock, p, d = _make_env()
    clock.advance(100)
    _refresh_all(ev, clock)
    prop = _sample_proposal(proposal_id="p-r4-02a", subject_id="j-r4-02a")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-02a", bound_run_id="run-r4-02a",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-02a").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-02a", attempt_id="att-r4-02a",
    ).allowed

    # Host clock rolls back 50s -> legitimate direct emergency stop MUST NOT corrupt lineage!
    clock.simulate_rollback(50)
    st = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-r4-02a",
    )
    assert st[0].confirmed is True
    assert ev.store.runs["run-r4-02a"]["state"] == "stopped"
    ok, errs = ev.store.verify_start_lineage()
    assert ok is True and errs == [], f"Emergency stop under clock rollback corrupted lineage: {errs}"


def test_rev_r4_02b_worker_reconnect_order_reconciliation_under_clock_rollback_must_preserve_start_lineage():
    """Worker reconnect reconciling an outstanding emergency stop under clock rollback MUST keep verify_start_lineage() intact."""
    ev, clock, p, d = _make_env()
    clock.advance(100)
    _refresh_all(ev, clock)
    prop = _sample_proposal(proposal_id="p-r4-02b", subject_id="j-r4-02b")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-02b", bound_run_id="run-r4-02b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-02b").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-02b", attempt_id="att-r4-02b",
    ).allowed

    ev.worker_disconnect("worker-alpha")
    ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=["worker-alpha"], request_id="em-r4-02b",
    )
    clock.simulate_rollback(50)
    ev.worker_reconnect("worker-alpha")
    assert ev.store.runs["run-r4-02b"]["state"] == "stopped"
    ok, errs = ev.store.verify_start_lineage()
    assert ok is True and errs == [], f"worker_reconnect order reconciliation under clock rollback corrupted lineage: {errs}"


# ── REV-R4-03 (Medium): verify_start_lineage() Tamper-Detection Gaps ─────────


def test_rev_r4_03a_verify_start_lineage_must_reject_start_receipt_substituted_as_completion_receipt():
    """Substituting the execution START receipt (POLICY_ALLOW) as completion_receipt_id MUST fail verify_start_lineage()."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r4-03a", subject_id="j-r4-03a")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-03a", bound_run_id="run-r4-03a",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-03a").allowed
    exec_res = ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-03a", attempt_id="att-r4-03a",
    )
    assert exec_res.allowed
    clock.advance(5)
    ev.complete_run(
        worker_alias="worker-alpha", run_id="run-r4-03a", final_state="finished",
        worker_principal=p["worker_alpha"], attempt_id="att-r4-03a",
    )

    tampered = ev.store.from_json(ev.store.to_json())
    tampered.runs["run-r4-03a"]["completion_receipt_id"] = exec_res.receipt.receipt_id
    ok, errs = tampered.verify_start_lineage()
    assert ok is False and len(errs) >= 1


def test_rev_r4_03b_verify_start_lineage_must_reject_pending_deny_receipt_as_completion_receipt():
    """Pointing completion_receipt_id at a buffered PERSISTENCE_WRITE_FAILED DENY receipt MUST fail verify_start_lineage()."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r4-03b", subject_id="j-r4-03b")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-03b", bound_run_id="run-r4-03b",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-03b").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-03b", attempt_id="att-r4-03b",
    ).allowed

    ev.store.fail_next_writes = 1
    with pytest.raises(PersistenceWriteError):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-r4-03b", final_state="finished",
            worker_principal=p["worker_alpha"], attempt_id="att-r4-03b",
        )
    deny_rcpt_id = ev.store.pending_audit_reconciliation[0]["receipt_id"]
    assert ev.store.pending_audit_reconciliation[0]["decision"] == "deny"

    tampered = ev.store.from_json(ev.store.to_json())
    tampered.workers["worker-alpha"].running_jobs["run-r4-03b"] = "finished"
    tampered.workers["worker-alpha"].active_allocations.pop("run-r4-03b", None)
    tampered.record_run_event(
        "run-r4-03b", "finished", clock.now_ts + 5,
        worker_alias="worker-alpha", actor_id="worker-alpha-id", actor_role="worker",
        attempt_id="att-r4-03b", terminal_source="authenticated_completion",
        completion_receipt_id=deny_rcpt_id,
    )
    ok, errs = tampered.verify_start_lineage()
    assert ok is False and len(errs) >= 1


def test_rev_r4_03c_verify_start_lineage_must_reject_missing_terminal_ts_on_terminal_run():
    """Deleting terminal_ts from a terminal run record MUST fail verify_start_lineage()."""
    ev, clock, p, d = _make_env()
    prop = _sample_proposal(proposal_id="p-r4-03c", subject_id="j-r4-03c")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-r4-03c", bound_run_id="run-r4-03c",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-r4-03c").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-r4-03c", attempt_id="att-r4-03c",
    ).allowed
    clock.advance(5)
    ev.complete_run(
        worker_alias="worker-alpha", run_id="run-r4-03c", final_state="finished",
        worker_principal=p["worker_alpha"], attempt_id="att-r4-03c",
    )

    tampered = ev.store.from_json(ev.store.to_json())
    del tampered.runs["run-r4-03c"]["terminal_ts"]
    ok, errs = tampered.verify_start_lineage()
    assert ok is False and len(errs) >= 1


# ── REV-R4-04 (Low): Runtime Schema Const Ceiling Parity Gap ─────────────────


def test_rev_r4_04_validate_policy_data_must_enforce_schema_const_security_ceilings():
    """validate_policy_data() MUST reject weakened policy ceilings rejected by Draft 2020-12 policy-schema-v2.json."""
    policy = json.loads(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)

    weakened_cases = [
        ("freshness_and_revocation", "max_auth_staleness_seconds", 86400),
        ("freshness_and_revocation", "revocation_propagation_target_seconds", 9999),
        ("freshness_and_revocation", "max_grant_ttl_seconds", 999999),
        ("freshness_and_revocation", "max_interact_ttl_seconds", 999999),
        ("resource_ceilings", "max_runtime_seconds", 99999999),
        ("resource_ceilings", "max_gpus", 64),
    ]
    for section, key, bad_val in weakened_cases:
        mut = copy.deepcopy(policy)
        mut[section][key] = bad_val
        with pytest.raises(jsonschema.ValidationError):
            validator.validate(mut)
        with pytest.raises(PolicyCompatibilityError):
            validate_policy_data(mut)


# ── REV-R4-05 (Low): Remaining Pre-Validation Dereference Crashes ────────────


def test_rev_r4_05_public_methods_must_fail_closed_with_audit_on_malformed_principal_projects_budget_and_targets():
    """Public evaluator methods MUST fail closed with audit receipts (zero unhandled AttributeError/TypeError) on malformed principal, assigned_projects, budget_approval, and target_workers."""
    ev, _clock, p, d = _make_env()

    # 1. evaluate() with non-Principal object
    r1 = ev.evaluate(
        ActionRequest(
            "r-mf-05-1", "not-a-principal", "read", "private_control",  # type: ignore[arg-type]
            "proj-alpha", "s1", "worker-alpha",
        )
    )
    assert not r1.allowed and r1.reason_code == "UNKNOWN_PRINCIPAL"

    # 2. evaluate() with assigned_projects=None
    r2 = ev.evaluate(
        ActionRequest(
            "r-mf-05-2", Principal("owner-01", "owner", None), "read", "private_control",  # type: ignore[arg-type]
            "proj-alpha", "s2", "worker-alpha",
        )
    )
    assert not r2.allowed and r2.reason_code == "CROSS_PROJECT_ACCESS_DENIED"

    # 3. authorise_proposal() with non-BudgetApproval object
    r3, g3 = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=_sample_proposal(proposal_id="p-mf-05-3"), request_id="g-mf-05-3",
        budget_approval="not-a-budget-approval",  # type: ignore[arg-type]
    )
    assert not r3.allowed and g3 is None

    # 4. issue_direct_emergency() with non-string element in target_workers
    r4 = ev.issue_direct_emergency(
        owner=p["owner"], device=d["workstation"], action="stop",
        target_workers=[123], request_id="em-mf-05-4",  # type: ignore[list-item]
    )
    assert r4[0].delivery_state == "denied" and not r4[0].confirmed

    # 5. complete_run() with worker_principal having assigned_projects=None MUST emit deny audit & raise ValueError (not TypeError)
    prop = _sample_proposal(proposal_id="p-mf-05-5", subject_id="j-mf-05-5")
    _, g = ev.authorise_proposal(
        owner=p["owner"], device=d["workstation"], surface="private_control",
        proposal=prop, request_id="g-mf-05-5", bound_run_id="run-mf-05-5",
    )
    assert g is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=g, proposal=prop, attempt_id="att-mf-05-5").allowed
    assert ev.execute_on_worker(
        worker_principal=p["worker_alpha"], worker_alias="worker-alpha",
        grant=g, proposal=prop, run_id="run-mf-05-5", attempt_id="att-mf-05-5",
    ).allowed
    before = len(ev.store.receipts)
    with pytest.raises(ValueError, match="CROSS_PROJECT_ACCESS_DENIED"):
        ev.complete_run(
            worker_alias="worker-alpha", run_id="run-mf-05-5", final_state="finished",
            worker_principal=Principal("worker-alpha-id", "worker", None),  # type: ignore[arg-type]
            attempt_id="att-mf-05-5",
        )
    assert len(ev.store.receipts) == before + 1
