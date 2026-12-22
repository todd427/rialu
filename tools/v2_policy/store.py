"""Simulated durable state store for the Rialú v2.0 offline policy model.

Supports full JSON serialization and `simulate_restart()` so tests can prove
that restrictive states (revocations, quarantine, lockdown, publication freeze,
consumed grants, and audit receipts) persist durably across restarts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .models import Receipt, WorkerNode


@dataclass
class DurablePolicyStore:
    """In-memory durable state with JSON snapshot/restore across restarts."""

    auth_state_refreshed_at: float = 1797926400.0
    revocation_epoch: int = 1
    global_lockdown: bool = False
    publication_frozen: bool = False
    revoked_principals: set[str] = field(default_factory=set)
    revoked_devices: set[str] = field(default_factory=set)
    consumed_grants: dict[str, dict[str, Any]] = field(default_factory=dict)
    executed_grants: dict[str, dict[str, Any]] = field(default_factory=dict)
    held_proposals: dict[str, dict[str, Any]] = field(default_factory=dict)
    workers: dict[str, WorkerNode] = field(default_factory=dict)
    runs: dict[str, dict[str, Any]] = field(default_factory=dict)
    receipts: dict[str, Receipt] = field(default_factory=dict)
    receipt_order: list[str] = field(default_factory=list)

    def register_worker(self, worker: WorkerNode) -> None:
        self.workers[worker.worker_alias] = worker

    def claim_grant_atomic(self, request_id: str, consumer_id: str, now_ts: float, target: str) -> bool:
        """Atomically consume a single-use grant. Returns False if already consumed."""
        if request_id in self.consumed_grants:
            return False
        self.consumed_grants[request_id] = {
            "consumer_id": consumer_id,
            "consumed_at": now_ts,
            "target": target,
        }
        return True

    def mark_grant_executed(self, request_id: str, worker_alias: str, now_ts: float) -> bool:
        """Record single execution of a grant on a worker. Returns False on replay."""
        if request_id in self.executed_grants:
            return False
        self.executed_grants[request_id] = {
            "worker_alias": worker_alias,
            "executed_at": now_ts,
        }
        return True

    def record_receipt(self, receipt: Receipt) -> bool:
        """Store a receipt idempotently by receipt_id.

        Returns True if newly inserted, False if duplicate. Preserves full
        chronological history ordered by (occurrence_ts, receipt_id) even when
        receipts arrive out of order.
        """
        if receipt.receipt_id in self.receipts:
            return False
        self.receipts[receipt.receipt_id] = receipt
        self.receipt_order.append(receipt.receipt_id)
        return True

    def chronological_receipts(self) -> list[Receipt]:
        """Return all receipts sorted by occurrence timestamp, then receipt_id."""
        return sorted(
            self.receipts.values(),
            key=lambda r: (r.occurrence_ts, r.receipt_id),
        )

    def record_run_event(self, run_id: str, event_type: str, occurrence_ts: float) -> dict[str, Any]:
        """Record a run lifecycle event while enforcing monotonic terminal state.

        A late `started` event arriving after a `finished`, `stopped`, or `failed`
        state is preserved in history but MUST NOT reopen the finished run.
        """
        terminal_states = {"finished", "stopped", "failed", "cancelled", "superseded"}
        run = self.runs.setdefault(
            run_id,
            {
                "run_id": run_id,
                "state": "pending",
                "latest_ts": -1.0,
                "events": [],
            },
        )
        event = {"event_type": event_type, "occurrence_ts": occurrence_ts}
        if event not in run["events"]:
            run["events"].append(event)
            run["events"].sort(key=lambda e: (e["occurrence_ts"], e["event_type"]))

        current_state = run["state"]
        if current_state in terminal_states and event_type == "started":
            # Never reopen a finished/terminal run on a late start event.
            return run

        if occurrence_ts >= run["latest_ts"] or event_type in terminal_states:
            if current_state not in terminal_states or event_type in terminal_states:
                run["state"] = event_type
                run["latest_ts"] = max(run["latest_ts"], occurrence_ts)
        return run

    def to_json(self) -> str:
        """Serialize durable state to JSON (simulating disk/SQLite persistence)."""
        payload = {
            "auth_state_refreshed_at": self.auth_state_refreshed_at,
            "revocation_epoch": self.revocation_epoch,
            "global_lockdown": self.global_lockdown,
            "publication_frozen": self.publication_frozen,
            "revoked_principals": sorted(self.revoked_principals),
            "revoked_devices": sorted(self.revoked_devices),
            "consumed_grants": self.consumed_grants,
            "executed_grants": self.executed_grants,
            "held_proposals": self.held_proposals,
            "workers": {k: v.to_dict() for k, v in self.workers.items()},
            "runs": self.runs,
            "receipts": {k: v.to_dict() for k, v in self.receipts.items()},
            "receipt_order": list(self.receipt_order),
        }
        return json.dumps(payload, sort_keys=True)

    @classmethod
    def from_json(cls, raw: str) -> "DurablePolicyStore":
        """Restore durable state from a serialized JSON snapshot."""
        data = json.loads(raw)
        store = cls(
            auth_state_refreshed_at=float(data["auth_state_refreshed_at"]),
            revocation_epoch=int(data["revocation_epoch"]),
            global_lockdown=bool(data["global_lockdown"]),
            publication_frozen=bool(data["publication_frozen"]),
            revoked_principals=set(data.get("revoked_principals", [])),
            revoked_devices=set(data.get("revoked_devices", [])),
            consumed_grants=dict(data.get("consumed_grants", {})),
            executed_grants=dict(data.get("executed_grants", {})),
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
        )
        return store

    def simulate_restart(self) -> "DurablePolicyStore":
        """Round-trip through JSON to simulate a full process restart."""
        return self.from_json(self.to_json())
