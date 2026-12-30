"""Thread-safe simulated durable state store for Rialú v2.0 (contract 2.4.0, revision RIALU-000-R5) offline policy model.

Concurrency and persistence boundary (documented explicitly):
- Synchronisation uses Python standard-library `threading.RLock` around atomic
  read-modify-write transactions inside a single process.
- Pending degraded audit receipts are buffered ATOMICALLY inside the store
  transaction while `_lock` is held, preventing unlocked races with
  `reconcile_persistence()`.
- Persistence supports deterministic JSON snapshot/restore (`to_json`, `from_json`,
  `simulate_restart`) and optional disposable file-backed atomic replacement
  (`snapshot_path` via temp file + `os.replace`), plus explicit fault injection
  (`fail_next_writes`, `persistence_unavailable`) for degraded-persistence tests.
- This offline store proves in-process multi-threaded atomicity and restart
  continuity over JSON state; it does NOT claim distributed multi-host consensus,
  cross-process locking, or OS/power-loss filesystem crash durability (deferred
  to RIALU-008 / RIALU-SEC-001 / TIMIRE-SEC-001).
"""

from __future__ import annotations

import json
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Optional

from .models import (
    BudgetApproval,
    ClaimRecord,
    Grant,
    OutstandingOrder,
    PersistenceWriteError,
    Receipt,
    ReceiptConflictError,
    SafetyInterlockPolicy,
    WorkerNode,
    is_valid_id,
    is_valid_number_value,
)


@dataclass
class DurablePolicyStore:
    """Thread-safe durable state with atomic transactions, snapshot/restore, and fault injection."""

    auth_state_refreshed_at: float = 1797926400.0
    last_observed_ts: Optional[float] = None
    revocation_epoch: int = 1
    approval_epoch: int = 1
    publication_epoch: int = 1
    global_lockdown: bool = False
    publication_frozen: bool = False
    revoked_principals: set[str] = field(default_factory=set)
    revoked_devices: set[str] = field(default_factory=set)
    issued_grants: dict[str, dict[str, Any]] = field(default_factory=dict)
    claims: dict[str, ClaimRecord] = field(default_factory=dict)
    consumed_grants: dict[str, dict[str, Any]] = field(default_factory=dict)
    executed_grants: dict[str, dict[str, Any]] = field(default_factory=dict)
    consumed_single_use_grants: dict[str, dict[str, Any]] = field(default_factory=dict)
    consumed_owner_confirmations: dict[str, dict[str, Any]] = field(default_factory=dict)
    budget_approvals: dict[str, BudgetApproval] = field(default_factory=dict)
    budget_spend_committed: dict[str, dict[str, float]] = field(default_factory=dict)
    safety_interlocks: dict[str, SafetyInterlockPolicy] = field(default_factory=dict)
    outstanding_orders: dict[str, list[OutstandingOrder]] = field(default_factory=dict)
    revocation_deliveries: dict[str, dict[str, Any]] = field(default_factory=dict)
    held_proposals: dict[str, dict[str, Any]] = field(default_factory=dict)
    workers: dict[str, WorkerNode] = field(default_factory=dict)
    runs: dict[str, dict[str, Any]] = field(default_factory=dict)
    receipts: dict[str, Receipt] = field(default_factory=dict)
    receipt_order: list[str] = field(default_factory=list)
    receipt_seq: int = 0
    attempt_seq: int = 0
    claim_seq: int = 0
    order_seq: int = 0
    run_seq: int = 0
    degraded_persistence: bool = False
    reconciliation_required: bool = False
    pending_audit_reconciliation: list[dict[str, Any]] = field(default_factory=list)
    # Transient runtime controls (not serialized)
    snapshot_path: Optional[Path] = field(default=None, repr=False, compare=False)
    fail_next_writes: int = field(default=0, repr=False, compare=False)
    persistence_unavailable: bool = field(default=False, repr=False, compare=False)
    _lock: threading.RLock = field(default_factory=threading.RLock, init=False, repr=False, compare=False)
    _last_persisted_json: Optional[str] = field(default=None, init=False, repr=False, compare=False)
    _unpersisted_receipt_seq: int = field(default=0, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.last_observed_ts is None:
            self.last_observed_ts = float(self.auth_state_refreshed_at)
        if self.snapshot_path is not None:
            self.snapshot_path = Path(self.snapshot_path)

    # ── Atomic Transaction & Simulated Durable Persistence ───────────────────

    def _capture_state_json(self) -> str:
        return self.to_json()

    def _restore_from_state_json(self, raw: str) -> None:
        restored = self.from_json(raw)
        self.auth_state_refreshed_at = restored.auth_state_refreshed_at
        self.last_observed_ts = restored.last_observed_ts
        self.revocation_epoch = restored.revocation_epoch
        self.approval_epoch = restored.approval_epoch
        self.publication_epoch = restored.publication_epoch
        self.global_lockdown = restored.global_lockdown
        self.publication_frozen = restored.publication_frozen
        self.revoked_principals = restored.revoked_principals
        self.revoked_devices = restored.revoked_devices
        self.issued_grants = restored.issued_grants
        self.claims = restored.claims
        self.consumed_grants = restored.consumed_grants
        self.executed_grants = restored.executed_grants
        self.consumed_single_use_grants = restored.consumed_single_use_grants
        self.consumed_owner_confirmations = restored.consumed_owner_confirmations
        self.budget_approvals = restored.budget_approvals
        self.budget_spend_committed = restored.budget_spend_committed
        self.safety_interlocks = restored.safety_interlocks
        self.outstanding_orders = restored.outstanding_orders
        self.revocation_deliveries = restored.revocation_deliveries
        self.held_proposals = restored.held_proposals
        self.workers = restored.workers
        self.runs = restored.runs
        self.receipts = restored.receipts
        self.receipt_order = restored.receipt_order
        self.receipt_seq = restored.receipt_seq
        self.attempt_seq = restored.attempt_seq
        self.claim_seq = restored.claim_seq
        self.order_seq = restored.order_seq
        self.run_seq = restored.run_seq
        self.degraded_persistence = restored.degraded_persistence
        self.reconciliation_required = restored.reconciliation_required
        self.pending_audit_reconciliation = restored.pending_audit_reconciliation

    def commit_durable(self) -> None:
        """Persist current store state durably or raise PersistenceWriteError."""
        with self._lock:
            if self.persistence_unavailable:
                raise PersistenceWriteError("Simulated durable persistence is unavailable")
            if self.fail_next_writes > 0:
                self.fail_next_writes -= 1
                raise PersistenceWriteError("Simulated durable write failure")
            serialized = self.to_json()
            if self.snapshot_path is not None:
                self.snapshot_path.parent.mkdir(parents=True, exist_ok=True)
                tmp_path = self.snapshot_path.with_suffix(
                    f"{self.snapshot_path.suffix}.tmp.{os.getpid()}.{threading.get_ident()}"
                )
                try:
                    with tmp_path.open("w", encoding="utf-8") as fh:
                        fh.write(serialized)
                        fh.flush()
                        os.fsync(fh.fileno())
                    os.replace(tmp_path, self.snapshot_path)
                except OSError as exc:
                    if tmp_path.exists():
                        try:
                            tmp_path.unlink()
                        except OSError:
                            pass
                    raise PersistenceWriteError(f"Durable snapshot write failed: {exc}") from exc
            self._last_persisted_json = serialized

    @contextmanager
    def transaction(self, *, allow_local_on_failure: bool = False) -> Iterator[dict[str, Any]]:
        """Execute an atomic read-modify-write transaction under the store lock.

        On PersistenceWriteError:
        - If `allow_local_on_failure=False`: rolls back all mutations cleanly,
          sets `degraded_persistence=True` and `reconciliation_required=True`,
          and raises PersistenceWriteError.
        - If `allow_local_on_failure=True` (emergency restriction): retains local
          restrictive state, marks `degraded_persistence=True` and
          `reconciliation_required=True`, buffers every receipt in
          `tx_info["emitted_receipts"]` into `pending_audit_reconciliation`
          ATOMICALLY under `_lock`, and records `tx_info["durable_ack"] = False`.
        """
        with self._lock:
            before_json = self._capture_state_json()
            tx_info: dict[str, Any] = {
                "durable_ack": True,
                "persistence_degraded": False,
                "emitted_receipts": [],
            }
            try:
                yield tx_info
            except Exception:
                self._restore_from_state_json(before_json)
                raise

            try:
                self.commit_durable()
            except PersistenceWriteError:
                if allow_local_on_failure:
                    self.degraded_persistence = True
                    self.reconciliation_required = True
                    tx_info["durable_ack"] = False
                    tx_info["persistence_degraded"] = True
                    existing_pending_ids = {
                        item.get("receipt_id") for item in self.pending_audit_reconciliation
                    }
                    for rcpt in tx_info["emitted_receipts"]:
                        rcpt_dict = rcpt.to_dict() if isinstance(rcpt, Receipt) else dict(rcpt)
                        rid = rcpt_dict.get("receipt_id")
                        if rid not in existing_pending_ids:
                            self.pending_audit_reconciliation.append(rcpt_dict)
                            existing_pending_ids.add(rid)
                else:
                    self._restore_from_state_json(before_json)
                    self.degraded_persistence = True
                    self.reconciliation_required = True
                    raise

    # ── Monotonic Sequence Helpers ───────────────────────────────────────────

    def next_receipt_seq(self) -> int:
        with self._lock:
            self.receipt_seq += 1
            return self.receipt_seq

    def next_unpersisted_receipt_seq(self) -> int:
        """Monotonic counter for unpersisted degraded-failure receipts (not rolled back)."""
        with self._lock:
            self._unpersisted_receipt_seq += 1
            return self._unpersisted_receipt_seq

    def buffer_pending_audit_receipt(self, receipt: Receipt | dict[str, Any]) -> None:
        """Atomically buffer a degraded-persistence audit receipt under `_lock`."""
        with self._lock:
            rcpt_dict = receipt.to_dict() if isinstance(receipt, Receipt) else dict(receipt)
            rid = rcpt_dict.get("receipt_id")
            if all(item.get("receipt_id") != rid for item in self.pending_audit_reconciliation):
                self.pending_audit_reconciliation.append(rcpt_dict)

    def next_attempt_id(self, prefix: str = "att") -> str:
        with self._lock:
            self.attempt_seq += 1
            return f"{prefix}-{self.attempt_seq:06d}"

    def next_claim_id(self, request_id: str) -> str:
        with self._lock:
            self.claim_seq += 1
            return f"claim-{self.claim_seq:06d}-{request_id}"

    def next_order_id(self, worker_alias: str) -> str:
        with self._lock:
            self.order_seq += 1
            return f"ord-{self.order_seq:06d}-{worker_alias}"

    def next_run_id(self, request_id: str) -> str:
        """Allocate a guaranteed-unique authoritative run_id across all store namespaces."""
        with self._lock:
            while True:
                self.run_seq += 1
                candidate = f"run-{self.run_seq:06d}-{request_id}"
                if not self.is_run_id_in_use(candidate):
                    return candidate

    def is_run_id_in_use(
        self, run_id: str, *, exclude_grant_request_id: Optional[str] = None
    ) -> bool:
        """Return True iff run_id is already reserved/used in grants, claims, runs, or workers."""
        with self._lock:
            if run_id in self.runs:
                if exclude_grant_request_id is None or self.runs[run_id].get("grant_id") != exclude_grant_request_id:
                    return True
            for w in self.workers.values():
                if run_id in w.running_jobs or run_id in w.active_allocations:
                    return True
            for req_id, entry in self.issued_grants.items():
                if req_id != exclude_grant_request_id and entry["grant"].get("bound_run_id") == run_id:
                    return True
            for req_id, claim in self.claims.items():
                if req_id != exclude_grant_request_id and claim.run_id == run_id:
                    return True
            return False

    def is_attempt_id_in_use(
        self, attempt_id: str, *, exclude_grant_request_id: Optional[str] = None
    ) -> bool:
        """Return True iff attempt_id is already bound to another claim, execution, or run."""
        with self._lock:
            for req_id, claim in self.claims.items():
                if req_id != exclude_grant_request_id and claim.attempt_id == attempt_id:
                    return True
            for req_id, exec_rec in self.executed_grants.items():
                if req_id != exclude_grant_request_id and exec_rec.get("attempt_id") == attempt_id:
                    return True
            for run_rec in self.runs.values():
                if (
                    run_rec.get("attempt_id") == attempt_id
                    and run_rec.get("grant_id") != exclude_grant_request_id
                ):
                    return True
            return False

    def check_owner_confirmation_replay(
        self, proof_id: str, proof_digest: str
    ) -> Optional[tuple[str, str]]:
        """Check without mutating whether proof_id has already been consumed."""
        with self._lock:
            existing = self.consumed_owner_confirmations.get(proof_id)
            if existing is None:
                return None
            if existing.get("proof_digest") == proof_digest:
                return ("OWNER_CONFIRMATION_REPLAY_DENIED", "denied_owner_confirmation_replay")
            return ("OWNER_CONFIRMATION_CONFLICT", "denied_owner_confirmation_conflict")

    def consume_owner_confirmation(
        self,
        *,
        proof_id: str,
        proof_digest: str,
        operation_digest: str,
        operation_kind: str,
        request_id: str,
        owner_id: str,
        device_id: str,
        consumed_at: float,
    ) -> Optional[tuple[str, str]]:
        """Atomically record single-use consumption of an OwnerConfirmation proof."""
        with self._lock:
            err = self.check_owner_confirmation_replay(proof_id, proof_digest)
            if err is not None:
                return err
            self.consumed_owner_confirmations[proof_id] = {
                "proof_id": proof_id,
                "proof_digest": proof_digest,
                "operation_digest": operation_digest,
                "operation_kind": operation_kind,
                "request_id": request_id,
                "owner_id": owner_id,
                "device_id": device_id,
                "consumed_at": float(consumed_at),
            }
            return None

    # ── Workers & Authoritative Records ──────────────────────────────────────

    def register_worker(self, worker: WorkerNode) -> None:
        with self._lock:
            if worker.last_auth_sync_ts == 0.0 and worker.connected:
                worker.last_auth_sync_ts = self.auth_state_refreshed_at
            self.workers[worker.worker_alias] = worker

    def record_issued_grant(self, grant: Grant, *, dispatch_spec: dict[str, Any]) -> None:
        with self._lock:
            self.issued_grants[grant.request_id] = {
                "grant": grant.to_dict(),
                "dispatch_spec": dict(dispatch_spec),
                "approval_epoch": grant.approval_epoch,
                "publication_epoch": grant.publication_epoch,
                "invalidated": False,
                "invalidated_reason": None,
            }

    def get_issued_grant(self, request_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            return self.issued_grants.get(request_id)

    def invalidate_grants_and_claims(
        self,
        *,
        reason: str,
        worker_alias: Optional[str] = None,
        approved_device_id: Optional[str] = None,
        approved_by: Optional[str] = None,
        claimant_id: Optional[str] = None,
        all_ordinary: bool = False,
        include_resume: bool = True,
        publication_only: bool = False,
    ) -> list[str]:
        """Invalidate unexecuted grants and unstarted non-uncertain claims matching the filter."""
        invalidated_ids: list[str] = []
        with self._lock:
            for req_id, entry in self.issued_grants.items():
                if entry.get("invalidated"):
                    continue
                if req_id in self.executed_grants or req_id in self.consumed_single_use_grants:
                    continue
                g = entry["grant"]
                g_action = g["action"]
                g_target = g["target"]
                g_scope = g.get("recovery_scope")

                matches = False
                if publication_only:
                    g_exec_role = g.get("executor_role")
                    if (
                        g_action == "publish"
                        or (
                            g_action == "export"
                            and (
                                g_exec_role == "publication_reviewer"
                                or g_target == "publisher-isolated"
                            )
                        )
                        or (g_action == "resume" and g_scope == "publication_unfreeze")
                    ):
                        matches = True
                elif all_ordinary:
                    if g_action == "resume":
                        matches = include_resume
                    else:
                        matches = True
                elif worker_alias is not None and g_target == worker_alias:
                    matches = include_resume or g_action != "resume"
                elif approved_device_id is not None and g["approved_device_id"] == approved_device_id:
                    matches = True
                elif approved_by is not None and g["approved_by"] == approved_by:
                    matches = True

                if matches:
                    entry["invalidated"] = True
                    entry["invalidated_reason"] = reason
                    invalidated_ids.append(req_id)

            for req_id, claim in self.claims.items():
                if claim.state != "claimed" or claim.launch_uncertain:
                    continue
                matches = False
                if all_ordinary:
                    matches = True
                elif worker_alias is not None and claim.target_worker == worker_alias:
                    matches = True
                elif claimant_id is not None and claim.claimant_id == claimant_id:
                    matches = True
                elif req_id in invalidated_ids:
                    matches = True
                if matches:
                    claim.state = "invalidated"
                    claim.invalidated_reason = reason
                    claim.reserved_resources = {}
                    if req_id not in invalidated_ids:
                        invalidated_ids.append(req_id)
        return invalidated_ids

    def reclaim_expired_claims(self, now_ts: float) -> list[str]:
        """Atomically reclaim expired strictly-unstarted, non-uncertain claims.

        Never frees capacity for live (`started`) or uncertain (`launch_uncertain`)
        launches, and never reclaims if clock rollback is detected (`now_ts < claimed_at`).
        """
        reclaimed: list[str] = []
        with self._lock:
            for req_id, claim in self.claims.items():
                if claim.state != "claimed":
                    continue
                if claim.launch_uncertain or claim.started_at is not None:
                    continue
                if req_id in self.executed_grants:
                    continue
                if now_ts < claim.claimed_at:
                    continue
                if now_ts >= claim.expires_at:
                    claim.state = "expired"
                    claim.invalidated_reason = "CLAIM_EXPIRED_RECLAIMED"
                    claim.reserved_resources = {}
                    reclaimed.append(req_id)
        return reclaimed

    def committed_budget_spend(
        self, budget_approval_id: str, *, exclude_grant_id: Optional[str] = None
    ) -> float:
        """Return total committed spend (EUR) under a BudgetApproval excluding an optional grant."""
        with self._lock:
            allocs = self.budget_spend_committed.get(budget_approval_id, {})
            total = sum(
                float(amt)
                for gid, amt in allocs.items()
                if gid != exclude_grant_id
            )
            return round(total, 6)

    def record_budget_spend(self, budget_approval_id: str, grant_request_id: str, cost_eur: float) -> None:
        with self._lock:
            self.budget_spend_committed.setdefault(budget_approval_id, {})[
                grant_request_id
            ] = round(float(cost_eur), 6)

    def claim_grant_atomic(
        self,
        request_id: str,
        consumer_id: str,
        now_ts: float,
        target: str,
        *,
        claim_record: Optional[ClaimRecord] = None,
    ) -> bool:
        """Atomically consume a single-use grant and persist its Timire claim."""
        with self._lock:
            if request_id in self.consumed_grants or request_id in self.claims:
                return False
            self.consumed_grants[request_id] = {
                "consumer_id": consumer_id,
                "consumed_at": now_ts,
                "target": target,
                "claim_id": claim_record.claim_id if claim_record else None,
            }
            if claim_record is not None:
                self.claims[request_id] = claim_record
            return True

    def mark_grant_executed(
        self,
        request_id: str,
        worker_alias: str,
        now_ts: float,
        *,
        claim_id: Optional[str] = None,
        attempt_id: str = "",
        run_id: Optional[str] = None,
        approval_epoch: int = 1,
        executor_role: str = "worker",
        executed_by: Optional[str] = None,
        project_id: Optional[str] = None,
        subject_id: Optional[str] = None,
    ) -> bool:
        """Record single execution of a grant on a worker. Returns False on replay."""
        with self._lock:
            if request_id in self.executed_grants:
                return False
            self.executed_grants[request_id] = {
                "worker_alias": worker_alias,
                "executed_at": now_ts,
                "claim_id": claim_id,
                "attempt_id": attempt_id,
                "run_id": run_id,
                "approval_epoch": approval_epoch,
                "executor_role": executor_role,
                "executed_by": executed_by,
                "project_id": project_id,
                "subject_id": subject_id,
            }
            return True

    def consume_single_use_grant(
        self, request_id: str, action: str, actor_id: str, now_ts: float
    ) -> bool:
        """Atomically mark a non-execute single-use grant (resume/publish/interact/stop/export) used."""
        with self._lock:
            if request_id in self.consumed_single_use_grants:
                return False
            self.consumed_single_use_grants[request_id] = {
                "action": action,
                "actor_id": actor_id,
                "used_at": now_ts,
            }
            return True

    def add_outstanding_order(self, order: OutstandingOrder) -> None:
        with self._lock:
            self.outstanding_orders.setdefault(order.worker_alias, []).append(order)

    def unreconciled_orders_for(self, worker_alias: str) -> list[OutstandingOrder]:
        with self._lock:
            return [
                o for o in self.outstanding_orders.get(worker_alias, [])
                if not o.reconciled
            ]

    def record_receipt(self, receipt: Receipt) -> bool:
        """Store a receipt idempotently by receipt_id.

        - Identical redelivery (matching canonical content): returns False without
          duplicating history.
        - Conflicting content under an existing receipt_id: raises
          `ReceiptConflictError` without overwriting existing history.
        - New receipt: stores and returns True.
        """
        with self._lock:
            existing = self.receipts.get(receipt.receipt_id)
            if existing is not None:
                if existing.canonical_content() == receipt.canonical_content():
                    return False
                raise ReceiptConflictError(
                    f"Conflicting receipt content for existing receipt_id={receipt.receipt_id}"
                )
            self.receipts[receipt.receipt_id] = receipt
            self.receipt_order.append(receipt.receipt_id)
            return True

    def chronological_receipts(self) -> list[Receipt]:
        """Return all receipts ordered deterministically by (occurrence_ts, receipt_seq, receipt_id)."""
        with self._lock:
            return sorted(
                self.receipts.values(),
                key=lambda r: (r.occurrence_ts, r.receipt_seq, r.receipt_id),
            )

    def record_run_event(
        self,
        run_id: str,
        event_type: str,
        occurrence_ts: float,
        *,
        grant_id: Optional[str] = None,
        claim_id: Optional[str] = None,
        attempt_id: Optional[str] = None,
        worker_alias: Optional[str] = None,
        actor_id: Optional[str] = None,
        actor_role: Optional[str] = None,
        terminal_source: Optional[str] = None,
        completion_receipt_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Record a run lifecycle event while enforcing monotonic terminal state and identity.

        - A late `started` event arriving after a terminal state (`finished`,
          `stopped`, `failed`, `cancelled`, `superseded`) is preserved in history
          but MUST NOT reopen the finished run.
        - An older terminal event (`occurrence_ts < latest_ts`) arriving after a
          newer terminal state is preserved in history but MUST NOT overwrite
          the newer terminal state or its completion attribution.
        """
        terminal_states = {"finished", "stopped", "failed", "cancelled", "superseded"}
        with self._lock:
            run = self.runs.setdefault(
                run_id,
                {
                    "run_id": run_id,
                    "state": "pending",
                    "latest_ts": -1.0,
                    "grant_id": grant_id,
                    "claim_id": claim_id,
                    "attempt_id": attempt_id,
                    "worker_alias": worker_alias,
                    "events": [],
                },
            )
            if grant_id and not run.get("grant_id"):
                run["grant_id"] = grant_id
            if claim_id and not run.get("claim_id"):
                run["claim_id"] = claim_id
            if attempt_id and not run.get("attempt_id"):
                run["attempt_id"] = attempt_id
            if worker_alias and not run.get("worker_alias"):
                run["worker_alias"] = worker_alias
            if event_type == "started":
                if actor_id and not run.get("executed_by"):
                    run["executed_by"] = actor_id
                if actor_role and not run.get("executor_role"):
                    run["executor_role"] = actor_role

            event: dict[str, Any] = {"event_type": event_type, "occurrence_ts": float(occurrence_ts)}
            if actor_id is not None:
                event["actor_id"] = actor_id
            if actor_role is not None:
                event["actor_role"] = actor_role
            if terminal_source is not None:
                event["terminal_source"] = terminal_source
            if event not in run["events"]:
                run["events"].append(event)
                run["events"].sort(key=lambda e: (e["occurrence_ts"], e["event_type"]))

            current_state = run["state"]
            if current_state in terminal_states:
                # Terminal state is monotonic: never reopen and never let an older
                # (or equal-timestamp competing) terminal event overwrite newer state.
                if event_type in terminal_states and occurrence_ts > run["latest_ts"]:
                    run["state"] = event_type
                    run["latest_ts"] = float(occurrence_ts)
                    run["terminal_ts"] = float(occurrence_ts)
                    if actor_id is not None:
                        run["completed_by"] = actor_id
                    if actor_role is not None:
                        run["completed_role"] = actor_role
                    if terminal_source is not None:
                        run["terminal_source"] = terminal_source
                    if completion_receipt_id is not None:
                        run["completion_receipt_id"] = completion_receipt_id
                    if attempt_id is not None:
                        run["completed_attempt_id"] = attempt_id
                return run

            if event_type in terminal_states:
                run["state"] = event_type
                run["latest_ts"] = max(float(run["latest_ts"]), float(occurrence_ts))
                run["terminal_ts"] = float(occurrence_ts)
                if actor_id is not None:
                    run["completed_by"] = actor_id
                if actor_role is not None:
                    run["completed_role"] = actor_role
                if terminal_source is not None:
                    run["terminal_source"] = terminal_source
                if completion_receipt_id is not None:
                    run["completion_receipt_id"] = completion_receipt_id
                if attempt_id is not None:
                    run["completed_attempt_id"] = attempt_id
            elif occurrence_ts >= run["latest_ts"]:
                run["state"] = event_type
                run["latest_ts"] = max(float(run["latest_ts"]), float(occurrence_ts))
            return run

    def verify_start_lineage(self) -> tuple[bool, list[str]]:
        """Verify that every recorded start and terminal transition joins cleanly in lineage."""
        errors: list[str] = []
        seen_run_ids: set[str] = set()
        seen_claim_ids: set[str] = set()
        seen_attempt_ids: set[str] = set()
        terminal_states = {"finished", "stopped", "failed", "cancelled", "superseded"}
        valid_terminal_sources = {
            "authenticated_completion",
            "direct_emergency",
            "emergency_order_reconciliation",
            "safety_interlock",
        }
        with self._lock:
            pending_rcpts_by_id: dict[str, dict[str, Any]] = {}
            for item in self.pending_audit_reconciliation:
                if isinstance(item, dict) and is_valid_id(item.get("receipt_id")):
                    pending_rcpts_by_id[item["receipt_id"]] = item
            for req_id, exec_rec in self.executed_grants.items():
                grant_entry = self.issued_grants.get(req_id)
                claim = self.claims.get(req_id)
                if grant_entry is None:
                    errors.append(f"start {req_id} has no authoritative approval")
                    continue
                if claim is None:
                    errors.append(f"start {req_id} has no authoritative Timire claim")
                    continue
                g = grant_entry["grant"]
                if claim.claim_id != exec_rec.get("claim_id"):
                    errors.append(f"start {req_id} claim_id mismatch")
                if claim.claim_id in seen_claim_ids:
                    errors.append(f"start {req_id} duplicate claim_id {claim.claim_id}")
                seen_claim_ids.add(claim.claim_id)
                if claim.state != "started":
                    errors.append(f"start {req_id} claim state is {claim.state!r}, expected 'started'")
                if claim.grant_binding_digest != g["binding_digest"]:
                    errors.append(f"start {req_id} claim digest mismatch")
                if claim.project_id != g["project_id"] or claim.subject_id != g["subject_id"]:
                    errors.append(f"start {req_id} project/subject mismatch")
                if claim.target_worker != exec_rec["worker_alias"] or g["target"] != exec_rec["worker_alias"]:
                    errors.append(f"start {req_id} target worker mismatch")
                if claim.executor_role != g.get("executor_role", "worker"):
                    errors.append(f"start {req_id} executor_role mismatch")
                if exec_rec.get("executor_role") and exec_rec["executor_role"] != claim.executor_role:
                    errors.append(f"start {req_id} executed executor_role mismatch")
                expected_role = exec_rec.get("executor_role") or claim.executor_role
                exec_by = exec_rec.get("executed_by")
                if not is_valid_id(exec_by):
                    errors.append(f"start {req_id} missing valid executed_by principal")
                else:
                    worker_for_exec = self.workers.get(exec_rec["worker_alias"])
                    if worker_for_exec is not None:
                        if expected_role == "worker" and exec_by != worker_for_exec.principal_id:
                            errors.append(f"start {req_id} executed_by worker principal mismatch")
                        elif (
                            expected_role == "coding_agent"
                            and exec_by not in worker_for_exec.assigned_agent_ids
                        ):
                            errors.append(f"start {req_id} executed_by coding_agent principal mismatch")
                g_bound_run = g.get("bound_run_id")
                exec_run_id = exec_rec.get("run_id")
                if not g_bound_run or not claim.run_id or not exec_run_id:
                    errors.append(f"start {req_id} missing bound run_id")
                elif not (g_bound_run == claim.run_id == exec_run_id):
                    errors.append(f"start {req_id} run_id mismatch")
                if exec_run_id:
                    if exec_run_id in seen_run_ids:
                        errors.append(f"start {req_id} duplicate run_id {exec_run_id}")
                    seen_run_ids.add(exec_run_id)
                exec_attempt_id = exec_rec.get("attempt_id")
                if not claim.attempt_id or not exec_attempt_id:
                    errors.append(f"start {req_id} missing attempt_id")
                elif claim.attempt_id != exec_attempt_id:
                    errors.append(f"start {req_id} attempt_id mismatch")
                if exec_attempt_id:
                    if exec_attempt_id in seen_attempt_ids:
                        errors.append(f"start {req_id} duplicate attempt_id {exec_attempt_id}")
                    seen_attempt_ids.add(exec_attempt_id)
                if claim.approval_epoch != g["approval_epoch"]:
                    errors.append(f"start {req_id} approval_epoch mismatch")
                if (
                    not is_valid_number_value(g.get("issued_at"))
                    or not is_valid_number_value(claim.claimed_at)
                    or not is_valid_number_value(exec_rec.get("executed_at"))
                ):
                    errors.append(f"start {req_id} invalid execution timestamp type")
                    exec_ts_val: Optional[float] = None
                else:
                    exec_ts_val = float(exec_rec["executed_at"])
                    if not (float(g["issued_at"]) <= float(claim.claimed_at) <= exec_ts_val):
                        errors.append(f"start {req_id} non-monotonic timestamps")
                if exec_run_id:
                    run_rec = self.runs.get(exec_run_id)
                    if run_rec is None:
                        errors.append(f"start {req_id} missing run record for {exec_run_id}")
                    else:
                        if run_rec.get("grant_id") != req_id:
                            errors.append(f"start {req_id} run grant_id mismatch")
                        if run_rec.get("claim_id") != claim.claim_id:
                            errors.append(f"start {req_id} run claim_id mismatch")
                        if run_rec.get("attempt_id") != claim.attempt_id:
                            errors.append(f"start {req_id} run attempt_id mismatch")
                        if run_rec.get("worker_alias") and run_rec["worker_alias"] != exec_rec["worker_alias"]:
                            errors.append(f"start {req_id} run worker_alias mismatch")
                        run_exec_by = run_rec.get("executed_by")
                        if not is_valid_id(run_exec_by):
                            errors.append(f"start {req_id} run record missing valid executed_by")
                        elif is_valid_id(exec_by) and run_exec_by != exec_by:
                            errors.append(f"start {req_id} run executed_by mismatch with executed_grants")
                        events = run_rec.get("events", [])
                        start_events = [
                            e for e in events
                            if isinstance(e, dict) and e.get("event_type") == "started"
                        ]
                        for se in start_events:
                            se_actor = se.get("actor_id")
                            se_role = se.get("actor_role")
                            if se_actor is not None and is_valid_id(exec_by) and se_actor != exec_by:
                                errors.append(f"start {req_id} started event actor_id mismatch with executed_by")
                            if se_role is not None and se_role != expected_role:
                                errors.append(f"start {req_id} started event actor_role mismatch with executor_role")
                        term_events = [
                            e for e in events
                            if isinstance(e, dict) and e.get("event_type") in terminal_states
                        ]
                        if term_events or run_rec.get("state") in terminal_states:
                            latest_term_ts: Optional[float] = None
                            if not term_events:
                                errors.append(f"start {req_id} terminal run state missing terminal event")
                            else:
                                if run_rec.get("state") not in terminal_states:
                                    errors.append(f"start {req_id} terminal run reopened to {run_rec.get('state')!r}")
                                valid_term_ts: list[float] = []
                                for te in term_events:
                                    te_ts = te.get("occurrence_ts")
                                    if not is_valid_number_value(te_ts):
                                        errors.append(f"start {req_id} terminal event has invalid timestamp {te_ts!r}")
                                    else:
                                        te_f = float(te_ts)
                                        valid_term_ts.append(te_f)
                                        if exec_ts_val is not None and te_f < exec_ts_val:
                                            errors.append(
                                                f"start {req_id} terminal timestamp {te_ts} precedes execution start {exec_rec['executed_at']}"
                                            )
                                if valid_term_ts:
                                    latest_term_ts = max(valid_term_ts)
                                    latest_rec_ts = run_rec.get("latest_ts")
                                    if not is_valid_number_value(latest_rec_ts):
                                        errors.append(f"start {req_id} run latest_ts invalid")
                                    else:
                                        if float(latest_rec_ts) < latest_term_ts:
                                            errors.append(f"start {req_id} terminal timestamp regression")
                                        if exec_ts_val is not None and float(latest_rec_ts) < exec_ts_val:
                                            errors.append(f"start {req_id} run latest_ts precedes execution start")

                            # REV-R4-03c: Require presence, valid numeric type, and exact match of terminal_ts
                            raw_term_ts = run_rec.get("terminal_ts")
                            if "terminal_ts" not in run_rec or not is_valid_number_value(raw_term_ts):
                                errors.append(f"start {req_id} terminal run missing valid terminal_ts")
                            else:
                                term_ts_val = float(raw_term_ts)
                                if exec_ts_val is not None and term_ts_val < exec_ts_val:
                                    errors.append(f"start {req_id} terminal_ts precedes execution start")
                                elif latest_term_ts is not None and term_ts_val != latest_term_ts:
                                    errors.append(f"start {req_id} terminal_ts mismatch with latest terminal event")

                            # Verify terminal identity, source, genuine terminal receipt, and allocation release
                            t_source = run_rec.get("terminal_source")
                            c_by = run_rec.get("completed_by")
                            c_role = run_rec.get("completed_role")
                            run_state = run_rec.get("state")
                            worker = self.workers.get(exec_rec["worker_alias"])
                            if (
                                t_source not in valid_terminal_sources
                                or not is_valid_id(c_by)
                                or not is_valid_id(c_role)
                            ):
                                errors.append(f"start {req_id} terminal run missing valid completion identity/source")
                            elif t_source == "authenticated_completion":
                                if c_role != expected_role:
                                    errors.append(
                                        f"start {req_id} completion role {c_role!r} does not match executor_role {expected_role!r}"
                                    )
                                # REV-R4-01: Exact authenticated executing principal binding
                                if is_valid_id(exec_by) and c_by != exec_by:
                                    errors.append(
                                        f"start {req_id} completed_by {c_by!r} does not match executing principal {exec_by!r}"
                                    )
                                if worker is not None:
                                    if c_role == "worker" and c_by != worker.principal_id:
                                        errors.append(f"start {req_id} completed_by worker principal mismatch")
                                    elif c_role == "coding_agent" and c_by not in worker.assigned_agent_ids:
                                        errors.append(f"start {req_id} completed_by coding_agent principal mismatch")
                                if run_rec.get("completed_attempt_id") != claim.attempt_id:
                                    errors.append(f"start {req_id} completed_attempt_id mismatch")
                                # REV-R4-03a/b: Require genuine persisted RUN_COMPLETED allow receipt;
                                # reject START receipt, DENY receipt, and uncommitted pending receipt.
                                c_rcpt_id = run_rec.get("completion_receipt_id")
                                if not is_valid_id(c_rcpt_id):
                                    errors.append(f"start {req_id} authenticated completion missing completion_receipt_id")
                                elif c_rcpt_id in self.receipts:
                                    c_rcpt = self.receipts[c_rcpt_id]
                                    if c_rcpt_id in pending_rcpts_by_id:
                                        errors.append(
                                            f"start {req_id} completion_receipt_id {c_rcpt_id!r} appears uncommitted in pending_audit_reconciliation"
                                        )
                                    if (
                                        c_rcpt.decision != "allow"
                                        or c_rcpt.action != "execute"
                                        or c_rcpt.reason_code != "RUN_COMPLETED"
                                        or c_rcpt.disposition != f"completed_{run_state}"
                                        or c_rcpt.run_id != exec_run_id
                                        or c_rcpt.attempt_id != claim.attempt_id
                                        or c_rcpt.grant_id != req_id
                                        or c_rcpt.claim_id != claim.claim_id
                                        or c_rcpt.actor_id != c_by
                                        or c_rcpt.actor_role != c_role
                                        or c_rcpt.target_alias != exec_rec["worker_alias"]
                                        or not is_valid_number_value(c_rcpt.occurrence_ts)
                                        or (exec_ts_val is not None and float(c_rcpt.occurrence_ts) < exec_ts_val)
                                        or c_rcpt.public_evidence.get("final_state") != run_state
                                    ):
                                        errors.append(f"start {req_id} completion receipt lineage mismatch")
                                elif c_rcpt_id in pending_rcpts_by_id:
                                    errors.append(
                                        f"start {req_id} completion_receipt_id {c_rcpt_id!r} is uncommitted in pending_audit_reconciliation"
                                    )
                                else:
                                    errors.append(f"start {req_id} completion_receipt_id {c_rcpt_id!r} not found in audit store")
                            elif t_source in ("direct_emergency", "emergency_order_reconciliation"):
                                if c_role != "owner" or run_state != "stopped":
                                    errors.append(f"start {req_id} invalid emergency terminal attribution/state")
                                c_rcpt_id = run_rec.get("completion_receipt_id")
                                if not is_valid_id(c_rcpt_id):
                                    errors.append(f"start {req_id} emergency terminal run missing completion_receipt_id")
                                elif c_rcpt_id not in self.receipts:
                                    if c_rcpt_id in pending_rcpts_by_id:
                                        errors.append(
                                            f"start {req_id} emergency terminal receipt {c_rcpt_id!r} is uncommitted in pending_audit_reconciliation"
                                        )
                                    else:
                                        errors.append(
                                            f"start {req_id} emergency terminal receipt {c_rcpt_id!r} not found in audit store"
                                        )
                                else:
                                    c_rcpt = self.receipts[c_rcpt_id]
                                    if t_source == "direct_emergency":
                                        valid_em = (
                                            c_rcpt.decision == "allow"
                                            and c_rcpt.action == "stop"
                                            and c_rcpt.reason_code == "POLICY_ALLOW"
                                            and c_rcpt.disposition == "allowed_stop"
                                            and c_rcpt.actor_id == c_by
                                            and c_rcpt.actor_role == "owner"
                                            and c_rcpt.target_alias == exec_rec["worker_alias"]
                                            and is_valid_number_value(c_rcpt.occurrence_ts)
                                            and (exec_ts_val is None or float(c_rcpt.occurrence_ts) >= exec_ts_val)
                                        )
                                    else:
                                        valid_em = (
                                            c_rcpt.decision == "allow"
                                            and c_rcpt.action == "quarantine"
                                            and c_rcpt.reason_code == "RECONNECT_RECONCILED_QUARANTINE"
                                            and c_rcpt.disposition == "reconciled_quarantine"
                                            and c_rcpt.actor_role == "private_verifier"
                                            and c_rcpt.target_alias == exec_rec["worker_alias"]
                                            and is_valid_number_value(c_rcpt.occurrence_ts)
                                            and (exec_ts_val is None or float(c_rcpt.occurrence_ts) >= exec_ts_val)
                                        )
                                    if not valid_em:
                                        errors.append(f"start {req_id} emergency terminal receipt lineage mismatch")
                                    elif c_rcpt_id in pending_rcpts_by_id:
                                        p_item = pending_rcpts_by_id[c_rcpt_id]
                                        if (
                                            p_item.get("decision") != "allow"
                                            or p_item.get("reason_code") != c_rcpt.reason_code
                                            or p_item.get("disposition") != c_rcpt.disposition
                                        ):
                                            errors.append(
                                                f"start {req_id} pending emergency terminal receipt mismatch"
                                            )
                            elif t_source == "safety_interlock":
                                if c_role != "worker" or run_state != "stopped":
                                    errors.append(f"start {req_id} invalid safety_interlock terminal attribution/state")
                                if worker is not None and c_by != worker.principal_id:
                                    errors.append(f"start {req_id} safety_interlock completed_by worker mismatch")
                                c_rcpt_id = run_rec.get("completion_receipt_id")
                                if not is_valid_id(c_rcpt_id):
                                    errors.append(f"start {req_id} safety_interlock terminal run missing completion_receipt_id")
                                elif c_rcpt_id not in self.receipts:
                                    if c_rcpt_id in pending_rcpts_by_id:
                                        errors.append(
                                            f"start {req_id} safety_interlock receipt {c_rcpt_id!r} is uncommitted in pending_audit_reconciliation"
                                        )
                                    else:
                                        errors.append(
                                            f"start {req_id} safety_interlock receipt {c_rcpt_id!r} not found in audit store"
                                        )
                                else:
                                    c_rcpt = self.receipts[c_rcpt_id]
                                    if (
                                        c_rcpt.decision != "allow"
                                        or c_rcpt.action != "stop"
                                        or c_rcpt.reason_code != "INTERLOCK_TRIGGERED_STOP"
                                        or c_rcpt.disposition != "stopped_by_approved_interlock"
                                        or c_rcpt.actor_id != c_by
                                        or c_rcpt.actor_role != "worker"
                                        or c_rcpt.target_alias != exec_rec["worker_alias"]
                                        or not is_valid_number_value(c_rcpt.occurrence_ts)
                                        or (exec_ts_val is not None and float(c_rcpt.occurrence_ts) < exec_ts_val)
                                    ):
                                        errors.append(f"start {req_id} safety_interlock receipt lineage mismatch")
                                    elif c_rcpt_id in pending_rcpts_by_id:
                                        p_item = pending_rcpts_by_id[c_rcpt_id]
                                        if (
                                            p_item.get("decision") != "allow"
                                            or p_item.get("reason_code") != c_rcpt.reason_code
                                            or p_item.get("disposition") != c_rcpt.disposition
                                        ):
                                            errors.append(
                                                f"start {req_id} pending safety_interlock receipt mismatch"
                                            )

                            if worker is not None:
                                if exec_run_id in worker.active_allocations:
                                    errors.append(f"start {req_id} terminal run still holds active allocation on {exec_rec['worker_alias']}")
                                if worker.running_jobs.get(exec_run_id) == "running":
                                    errors.append(f"start {req_id} terminal run still marked running on {exec_rec['worker_alias']}")
        return len(errors) == 0, errors

    # ── Serialization ────────────────────────────────────────────────────────

    def to_json(self) -> str:
        """Serialize durable state to canonical JSON."""
        with self._lock:
            payload = {
                "auth_state_refreshed_at": self.auth_state_refreshed_at,
                "last_observed_ts": self.last_observed_ts,
                "revocation_epoch": self.revocation_epoch,
                "approval_epoch": self.approval_epoch,
                "publication_epoch": self.publication_epoch,
                "global_lockdown": self.global_lockdown,
                "publication_frozen": self.publication_frozen,
                "revoked_principals": sorted(self.revoked_principals),
                "revoked_devices": sorted(self.revoked_devices),
                "issued_grants": self.issued_grants,
                "claims": {k: v.to_dict() for k, v in self.claims.items()},
                "consumed_grants": self.consumed_grants,
                "executed_grants": self.executed_grants,
                "consumed_single_use_grants": self.consumed_single_use_grants,
                "consumed_owner_confirmations": self.consumed_owner_confirmations,
                "budget_approvals": {k: v.to_dict() for k, v in self.budget_approvals.items()},
                "budget_spend_committed": {
                    k: dict(v) for k, v in self.budget_spend_committed.items()
                },
                "safety_interlocks": {k: v.to_dict() for k, v in self.safety_interlocks.items()},
                "outstanding_orders": {
                    k: [o.to_dict() for o in v] for k, v in self.outstanding_orders.items()
                },
                "revocation_deliveries": self.revocation_deliveries,
                "held_proposals": self.held_proposals,
                "workers": {k: v.to_dict() for k, v in self.workers.items()},
                "runs": self.runs,
                "receipts": {k: v.to_dict() for k, v in self.receipts.items()},
                "receipt_order": list(self.receipt_order),
                "receipt_seq": self.receipt_seq,
                "attempt_seq": self.attempt_seq,
                "claim_seq": self.claim_seq,
                "order_seq": self.order_seq,
                "run_seq": self.run_seq,
                "degraded_persistence": self.degraded_persistence,
                "reconciliation_required": self.reconciliation_required,
                "pending_audit_reconciliation": list(self.pending_audit_reconciliation),
            }
            return json.dumps(payload, sort_keys=True)

    @classmethod
    def from_json(
        cls, raw: str, *, snapshot_path: Optional[Path] = None
    ) -> "DurablePolicyStore":
        """Restore durable state from a serialized JSON snapshot."""
        data = json.loads(raw)
        return cls(
            auth_state_refreshed_at=float(data["auth_state_refreshed_at"]),
            last_observed_ts=float(
                data.get("last_observed_ts", data["auth_state_refreshed_at"])
            ),
            revocation_epoch=int(data["revocation_epoch"]),
            approval_epoch=int(data.get("approval_epoch", 1)),
            publication_epoch=int(data.get("publication_epoch", 1)),
            global_lockdown=bool(data["global_lockdown"]),
            publication_frozen=bool(data["publication_frozen"]),
            revoked_principals=set(data.get("revoked_principals", [])),
            revoked_devices=set(data.get("revoked_devices", [])),
            issued_grants=dict(data.get("issued_grants", {})),
            claims={
                k: ClaimRecord.from_dict(v)
                for k, v in data.get("claims", {}).items()
            },
            consumed_grants=dict(data.get("consumed_grants", {})),
            executed_grants=dict(data.get("executed_grants", {})),
            consumed_single_use_grants=dict(data.get("consumed_single_use_grants", {})),
            consumed_owner_confirmations=dict(data.get("consumed_owner_confirmations", {})),
            budget_approvals={
                k: BudgetApproval.from_dict(v)
                for k, v in data.get("budget_approvals", {}).items()
            },
            budget_spend_committed={
                str(k): {str(gid): float(amt) for gid, amt in v.items()}
                for k, v in data.get("budget_spend_committed", {}).items()
            },
            safety_interlocks={
                k: SafetyInterlockPolicy.from_dict(v)
                for k, v in data.get("safety_interlocks", {}).items()
            },
            outstanding_orders={
                k: [OutstandingOrder.from_dict(item) for item in v]
                for k, v in data.get("outstanding_orders", {}).items()
            },
            revocation_deliveries=dict(data.get("revocation_deliveries", {})),
            held_proposals=dict(data.get("held_proposals", {})),
            workers={
                k: WorkerNode.from_dict(v)
                for k, v in data.get("workers", {}).items()
            },
            runs=dict(data.get("runs", {})),
            receipts={
                k: Receipt.from_dict(v)
                for k, v in data.get("receipts", {}).items()
            },
            receipt_order=list(data.get("receipt_order", [])),
            receipt_seq=int(data.get("receipt_seq", 0)),
            attempt_seq=int(data.get("attempt_seq", 0)),
            claim_seq=int(data.get("claim_seq", 0)),
            order_seq=int(data.get("order_seq", 0)),
            run_seq=int(data.get("run_seq", 0)),
            degraded_persistence=bool(data.get("degraded_persistence", False)),
            reconciliation_required=bool(data.get("reconciliation_required", False)),
            pending_audit_reconciliation=list(data.get("pending_audit_reconciliation", [])),
            snapshot_path=snapshot_path,
        )

    def simulate_restart(self) -> "DurablePolicyStore":
        """Round-trip through JSON (or snapshot_path if persisted) to simulate a full process restart."""
        if self.snapshot_path is not None and self.snapshot_path.exists():
            raw = self.snapshot_path.read_text(encoding="utf-8")
            return self.from_json(raw, snapshot_path=self.snapshot_path)
        return self.from_json(self.to_json(), snapshot_path=self.snapshot_path)
