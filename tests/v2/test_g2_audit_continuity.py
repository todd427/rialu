"""RIALU-000-R1 Gate G2 tests — Preserve every decision.

Verifies:
- Distinct request, attempt, and receipt identities across evaluator recreation and restarts
- Earlier allow AND later denial for the same request_id both preserved after snapshot restore
- Stored decision matches final result; zero provisional allow receipts on failed approvals
- Identical redelivery deduplication vs conflicting receipt_id rejection without overwriting
- Deterministic ordering under equal timestamps and out-of-order deliveries
- Allowlisted public evidence, synthetic redaction sentinels, zero secret/raw-proposal leakage
- Concurrent writers over shared store
- Interrupted/failed durable writes: blocks authority-increasing actions & prevents starts,
  while emergency restrictions still take local effect, withhold durable ack, and require
  explicit reconciliation before reopening dispatch.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from tools.v2_policy import (
    ActionRequest,
    DurablePolicyStore,
    FakeClock,
    PolicyEvaluator,
    Receipt,
    ReceiptConflictError,
    ResourceLimits,
)
from tests.v2.test_policy_contract import _make_env, _refresh_all, _sample_proposal


def test_g2_recreated_evaluator_preserves_allow_and_later_denial_for_same_request(tmp_path: Path):
    ev1, clock, p, d = _make_env()
    snap_file = tmp_path / "policy_store.json"
    ev1.store.snapshot_path = snap_file

    req = ActionRequest(
        request_id="req-g2-same-001",
        principal=p["owner"],
        device=d["workstation"],
        action="authorise",
        surface="private_control",
        project_id="proj-alpha",
        subject_id="job-g2-001",
        target_alias="worker-alpha",
    )

    # First decision: ALLOW
    res1 = ev1.evaluate(req)
    assert res1.allowed is True
    assert res1.decision == "allow"
    assert snap_file.exists()

    # Reopen store from persisted snapshot into a fresh PolicyEvaluator, advance clock beyond freshness (60s)
    reopened_store = DurablePolicyStore.from_json(snap_file.read_text(encoding="utf-8"), snapshot_path=snap_file)
    clock.advance(61)
    ev2 = PolicyEvaluator(store=reopened_store, clock=clock)

    # Second decision on SAME request_id: DENY (stale)
    res2 = ev2.evaluate(req)
    assert res2.allowed is False
    assert res2.decision == "deny"
    assert res2.reason_code == "STALE_AUTHORISATION_STATE"

    # Receipt and attempt identities MUST be distinct; BOTH decisions MUST be persisted
    assert res1.receipt.receipt_id != res2.receipt.receipt_id
    assert res1.receipt.attempt_id != res2.receipt.attempt_id
    assert res1.receipt.receipt_seq < res2.receipt.receipt_seq

    persisted = [r for r in ev2.store.chronological_receipts() if r.request_id == "req-g2-same-001"]
    assert len(persisted) == 2
    assert [(r.decision, r.reason_code) for r in persisted] == [
        ("allow", "POLICY_ALLOW"),
        ("deny", "STALE_AUTHORISATION_STATE"),
    ]

    # Repeated restarts preserve both decisions and keep monotonic sequence
    ev3 = PolicyEvaluator(store=ev2.store.simulate_restart(), clock=clock)
    res3 = ev3.evaluate(req)
    assert not res3.allowed
    persisted3 = [r for r in ev3.store.chronological_receipts() if r.request_id == "req-g2-same-001"]
    assert len(persisted3) == 3
    assert len({r.receipt_id for r in persisted3}) == 3
    assert len({r.attempt_id for r in persisted3}) == 3


def test_g2_no_provisional_success_receipt_on_failed_approval():
    ev, _clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-g2-bad-ttl")

    # Exceed max_grant_ttl_seconds (900) -> MUST NOT emit any provisional "allow" receipt
    res, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="req-g2-bad-ttl",
        ttl_seconds=901,
    )
    assert res.allowed is False
    assert res.reason_code == "GRANT_TTL_EXCEEDS_POLICY"
    assert grant is None

    for_req = [r for r in ev.store.chronological_receipts() if r.request_id == "req-g2-bad-ttl"]
    assert len(for_req) == 1
    assert for_req[0].decision == "deny"
    assert for_req[0].reason_code == "GRANT_TTL_EXCEEDS_POLICY"

    # Also verify positive cost without budget approval emits ONLY a single deny receipt
    costly = _sample_proposal(
        proposal_id="prop-g2-bad-cost",
        limits=ResourceLimits(runtime_seconds=600, cost_eur=10.0, gpus=1, cpu_cores=8, memory_gb=32),
    )
    res_c, grant_c = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=costly,
        request_id="req-g2-bad-cost",
    )
    assert not res_c.allowed and res_c.reason_code == "BUDGET_APPROVAL_REQUIRED"
    assert grant_c is None
    for_cost = [r for r in ev.store.chronological_receipts() if r.request_id == "req-g2-bad-cost"]
    assert len(for_cost) == 1
    assert for_cost[0].decision == "deny"


def test_g2_deduplication_conflict_rejection_and_equal_timestamp_ordering():
    ev, clock, p, _d = _make_env()
    t0 = clock.now_ts

    # Three distinct events with the EXACT SAME occurrence timestamp
    r1 = ev.evaluate(ActionRequest("req-eq", p["assistant"], "read", "hosted_public", "proj-alpha", "s1", "t1"))
    r2 = ev.evaluate(ActionRequest("req-eq", p["assistant"], "read", "hosted_public", "proj-beta", "s2", "t2"))
    r3 = ev.evaluate(ActionRequest("req-eq", p["assistant"], "observe", "hosted_public", "proj-alpha", "s3", "t3"))

    assert r1.receipt.occurrence_ts == r2.receipt.occurrence_ts == r3.receipt.occurrence_ts == t0
    ordered = [r for r in ev.store.chronological_receipts() if r.request_id == "req-eq"]
    assert [r.receipt_id for r in ordered] == [
        r1.receipt.receipt_id,
        r2.receipt.receipt_id,
        r3.receipt.receipt_id,
    ]
    assert [r.decision for r in ordered] == ["allow", "deny", "allow"]

    # Identical redelivery (even with later ingested_ts) deduplicates cleanly
    redelivered = Receipt(
        **{**r1.receipt.to_dict(), "ingested_ts": t0 + 99.0}
    )
    assert ev.store.record_receipt(redelivered) is False
    assert len([r for r in ev.store.receipts.values() if r.receipt_id == r1.receipt.receipt_id]) == 1

    # Conflicting content under the SAME receipt_id is REJECTED without overwriting history
    conflicting = Receipt(
        **{**r1.receipt.to_dict(), "decision": "deny", "reason_code": "FORGED_OVERWRITE"}
    )
    with pytest.raises(ReceiptConflictError):
        ev.store.record_receipt(conflicting)

    # Original receipt remains untouched
    stored = ev.store.receipts[r1.receipt.receipt_id]
    assert stored.decision == "allow"
    assert stored.reason_code == "POLICY_ALLOW"

    # Reordered events (earlier occurrence_ts arriving later) preserve chronological order
    late_r = Receipt(
        receipt_id="rcpt-g2-reord-late",
        actor_id="worker-alpha-id",
        actor_role="worker",
        actor_device_id=None,
        target_alias="worker-alpha",
        request_id="req-reord",
        action="observe",
        decision="allow",
        reason_code="POLICY_ALLOW",
        utc_timestamp="2026-12-22T08:05:00Z",
        disposition="allowed_observe",
        occurrence_ts=t0 + 300.0,
        ingested_ts=t0 + 301.0,
        receipt_seq=900,
        attempt_id="att-reord-2",
    )
    early_r = Receipt(
        receipt_id="rcpt-g2-reord-early",
        actor_id="worker-alpha-id",
        actor_role="worker",
        actor_device_id=None,
        target_alias="worker-alpha",
        request_id="req-reord",
        action="observe",
        decision="allow",
        reason_code="POLICY_ALLOW",
        utc_timestamp="2026-12-22T08:01:00Z",
        disposition="allowed_observe",
        occurrence_ts=t0 + 60.0,
        ingested_ts=t0 + 305.0,
        receipt_seq=901,
        attempt_id="att-reord-1",
    )
    assert ev.store.record_receipt(late_r) is True
    assert ev.store.record_receipt(early_r) is True
    reord_ids = [r.receipt_id for r in ev.store.chronological_receipts() if r.request_id == "req-reord"]
    assert reord_ids == ["rcpt-g2-reord-early", "rcpt-g2-reord-late"]


def test_g2_allowlisted_public_evidence_and_redaction_sentinels():
    ev, _clock, p, _d = _make_env()
    sentinel = ev.policy["receipt_requirements"]["redaction_sentinel"]
    assert sentinel == "[REDACTED]"

    raw_diag = {
        "surface": "hosted_public",
        "project_id": "proj-alpha",
        "secret": "SYNTHETIC_SECRET_123",
        "raw_proposal": "RAW_PROPOSAL_BODY_456",
        "raw_transcript": "RAW_TRANSCRIPT_789",
        "unlisted_private_note": "PRIVATE_NOTE_SHOULD_NOT_ENTER_PUBLIC_EVIDENCE",
    }

    # Allowlist strips unlisted and forbidden keys completely
    pub = ev.sanitize_public_evidence(raw_diag)
    assert pub == {"surface": "hosted_public", "project_id": "proj-alpha"}

    # Redaction view replaces forbidden keys with synthetic sentinel
    redacted = ev.redact_evidence_view(raw_diag)
    assert redacted["secret"] == "[REDACTED]"
    assert redacted["raw_proposal"] == "[REDACTED]"
    assert redacted["raw_transcript"] == "[REDACTED]"
    assert redacted["surface"] == "hosted_public"

    # End-to-end receipt carries no raw proposal, secret, or transcript
    prop = _sample_proposal(
        proposal_id="prop-g2-redact",
        untrusted_metadata={
            "secret": "SYNTHETIC_SECRET_123",
            "raw_transcript": "RAW_TRANSCRIPT_789",
            "raw_proposal": "RAW_PROPOSAL_BODY_456",
        },
    )
    res = ev.submit_proposal(principal=p["assistant"], surface="hosted_public", proposal=prop)
    serialized = ev.store.to_json()
    for leak in ("SYNTHETIC_SECRET_123", "RAW_TRANSCRIPT_789", "RAW_PROPOSAL_BODY_456"):
        assert leak not in serialized
        assert leak not in json.dumps(res.receipt.to_dict())


def test_g2_concurrent_receipt_writers_preserve_every_decision():
    ev, _clock, p, _d = _make_env()
    n_threads = 4
    per_thread = 25
    barrier = threading.Barrier(n_threads)
    errors: list[BaseException] = []
    emitted_ids: list[str] = []
    lock = threading.Lock()

    def worker_fn(tid: int) -> None:
        try:
            barrier.wait(timeout=5.0)
            local_ids = []
            for i in range(per_thread):
                r = ev.evaluate(
                    ActionRequest(
                        request_id=f"req-cw-{tid}-{i}",
                        principal=p["assistant"],
                        action="read",
                        surface="hosted_public",
                        project_id="proj-alpha" if i % 2 == 0 else "proj-beta",
                        subject_id=f"sub-{tid}-{i}",
                        target_alias="hosted-view",
                    )
                )
                local_ids.append(r.receipt.receipt_id)
            with lock:
                emitted_ids.extend(local_ids)
        except BaseException as exc:  # pragma: no cover - asserted empty
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=worker_fn, args=(t,)) for t in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10.0)
        assert not t.is_alive()

    assert errors == []
    assert len(emitted_ids) == n_threads * per_thread
    assert len(set(emitted_ids)) == n_threads * per_thread
    assert len(ev.store.receipts) == n_threads * per_thread


def test_g2_interrupted_persistence_blocks_start_preserves_emergency_and_requires_reconciliation():
    ev, clock, p, d = _make_env()
    proposal = _sample_proposal(proposal_id="prop-g2-persist")

    # Normal approval & Timire claim succeed while persistence is healthy
    auth_ok, grant = ev.authorise_proposal(
        owner=p["owner"],
        device=d["workstation"],
        surface="private_control",
        proposal=proposal,
        request_id="grant-g2-persist",
        bound_run_id="run-g2-ok",
    )
    assert auth_ok.allowed and grant is not None
    assert ev.consume_grant(scheduler=p["scheduler_a"], grant=grant, proposal=proposal).allowed

    # Inject durable write failure BEFORE worker launch -> MUST block start and roll back side effects!
    ev.store.fail_next_writes = 1
    failed_start = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-g2-ok",
    )
    assert failed_start.allowed is False
    assert failed_start.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert failed_start.durable_ack is False
    assert failed_start.persistence_degraded is True
    assert ev.store.degraded_persistence is True
    assert ev.store.reconciliation_required is True
    # Zero side effects committed on rolled-back start!
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0
    assert ev.store.workers["worker-alpha"].running_jobs == {}
    assert "grant-g2-persist" not in ev.store.executed_grants
    assert ev.store.claims["grant-g2-persist"].state == "claimed"

    # While reconciliation_required is True, authority-increasing actions remain blocked even when writes recover
    blocked_reopen = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-g2-blocked-2",
    )
    assert blocked_reopen.allowed is False
    assert blocked_reopen.reason_code == "RECONCILIATION_REQUIRED"
    assert ev.store.workers["worker-alpha"].execution_side_effects == 0

    # Emergency restriction MUST STILL take local effect even when persistence is unavailable!
    ev.store.workers["worker-beta"].running_jobs["job-live-beta"] = "running"
    ev.store.persistence_unavailable = True
    emerg_statuses = ev.issue_direct_emergency(
        owner=p["owner"],
        device=d["laptop"],
        action="stop",
        target_workers=["worker-beta"],
        request_id="emerg-during-audit-failure",
        hosted_available=False,
        scheduler_available=False,
        activate_lockdown=False,
    )
    st = emerg_statuses[0]
    # Local effect applied, but durable acknowledgement explicitly withheld!
    assert st.local_effect_applied is True
    assert st.durable_ack is False
    assert st.persistence_degraded is True
    assert st.confirmed is False
    assert st.delivery_state == "local_effect_unpersisted"
    assert ev.store.workers["worker-beta"].running_jobs["job-live-beta"] == "stopped"
    assert ev.store.workers["worker-beta"].quarantined is True
    assert len(ev.store.pending_audit_reconciliation) >= 1

    # Attempting reconciliation while persistence is still unavailable fails cleanly
    rec_fail = ev.reconcile_persistence(owner=p["owner"], device=d["workstation"])
    assert not rec_fail.allowed and rec_fail.reason_code == "PERSISTENCE_WRITE_FAILED"
    assert ev.store.reconciliation_required is True

    # Restore persistence and run explicit reconciliation -> flushes pending audit and reopens dispatch
    ev.store.persistence_unavailable = False
    rec_ok = ev.reconcile_persistence(owner=p["owner"], device=d["workstation"])
    assert rec_ok.allowed is True
    assert rec_ok.reason_code == "PERSISTENCE_RECONCILED"
    assert rec_ok.durable_ack is True
    assert ev.store.degraded_persistence is False
    assert ev.store.reconciliation_required is False
    assert ev.store.pending_audit_reconciliation == []

    # Now worker-alpha's legitimate claim can start cleanly
    clock.advance(2)
    _refresh_all(ev, clock)
    ok_start = ev.execute_on_worker(
        worker_principal=p["worker_alpha"],
        worker_alias="worker-alpha",
        grant=grant,
        proposal=proposal,
        run_id="run-g2-ok",
    )
    assert ok_start.allowed is True
    assert ok_start.durable_ack is True
    assert ev.store.workers["worker-alpha"].execution_side_effects == 1
    assert ev.store.verify_start_lineage() == (True, [])
