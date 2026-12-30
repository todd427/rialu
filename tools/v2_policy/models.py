"""Data models for the Rialú v2.0 (R2) offline policy reference evaluator."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


class PolicyCompatibilityError(ValueError):
    """Raised when a loaded policy file is incompatible or malformed."""


class ReceiptConflictError(ValueError):
    """Raised when conflicting receipt content is submitted under an existing receipt_id."""


class PersistenceWriteError(RuntimeError):
    """Raised when simulated durable persistence fails during a commit."""


def format_utc(ts: float) -> str:
    """Format a POSIX timestamp as canonical ISO-8601 UTC."""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_valid_int_value(value: Any) -> bool:
    """Return True iff value is an exact integer (and not a bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_valid_number_value(value: Any) -> bool:
    """Return True iff value is a finite real int/float (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


class FakeClock:
    """Deterministic clock for offline policy simulation.

    Normal progression uses `advance()` (monotonic non-negative).
    `simulate_rollback()` exists solely to test conservative fail-closed
    handling when a host clock moves backwards.
    """

    def __init__(self, start_ts: float = 1797926400.0) -> None:
        # Default: 2026-12-22T08:00:00Z
        self._now = float(start_ts)

    @property
    def now_ts(self) -> float:
        return self._now

    def now_iso(self) -> str:
        return format_utc(self._now)

    def advance(self, seconds: float) -> float:
        if not is_valid_number_value(seconds) or seconds < 0:
            raise ValueError("FakeClock.advance requires a finite non-negative delta")
        self._now += float(seconds)
        return self._now

    def simulate_rollback(self, seconds: float) -> float:
        if not is_valid_number_value(seconds) or seconds <= 0:
            raise ValueError("FakeClock.simulate_rollback requires a positive finite delta")
        self._now -= float(seconds)
        return self._now


@dataclass(frozen=True)
class Principal:
    """Synthetic actor identity."""

    principal_id: str
    role: str
    assigned_projects: frozenset[str] = field(default_factory=frozenset)
    known: bool = True
    # Distinguishes legitimate private identity from non-authority signals such as
    # hosted_credential, provider_account, network_membership, repository_write,
    # queue_entry, or machine_heartbeat.
    auth_signal: str = "private_identity"


@dataclass(frozen=True)
class Device:
    """Synthetic enrolled device identity, authenticated separately from the user."""

    device_id: str
    owner_id: str
    enrolled: bool = True
    device_authenticated: bool = True
    label: str = ""


@dataclass(frozen=True)
class OwnerConfirmation:
    """Explicit owner + enrolled-device confirmation proof required for private_verifier actions.

    Binds the verified owner principal, enrolled device, trusted confirmation
    surface, timestamp, and exact operation identity (action, request_id,
    subject_id, target_alias) so `private_verifier` can never mint grants,
    approve budgets, revoke credentials, or apply public quarantine without
    independently verified owner+device proof.
    """

    owner: Principal
    device: Device
    confirmed_action: str
    confirmed_request_id: str
    confirmed_subject_id: str
    confirmed_target_alias: str
    confirmed_surface: str = "private_control"
    confirmed_at: float = 0.0


@dataclass(frozen=True)
class ResourceLimits:
    """Bounded resource ceilings for an execution proposal or grant.

    Default external spend is EUR 0.0. Any positive spend requires an
    explicit, independently approved scoped BudgetApproval across all actions.
    """

    runtime_seconds: Any = 600
    cost_eur: Any = 0.0
    gpus: Any = 0
    cpu_cores: Any = 4
    memory_gb: Any = 16
    arbitrary_shell: Any = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "runtime_seconds": self.runtime_seconds,
            "cost_eur": self.cost_eur,
            "gpus": self.gpus,
            "cpu_cores": self.cpu_cores,
            "memory_gb": self.memory_gb,
            "arbitrary_shell": self.arbitrary_shell,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResourceLimits":
        return cls(
            runtime_seconds=data["runtime_seconds"],
            cost_eur=data["cost_eur"],
            gpus=data["gpus"],
            cpu_cores=data["cpu_cores"],
            memory_gb=data["memory_gb"],
            arbitrary_shell=data["arbitrary_shell"],
        )


def compute_budget_digest(
    *,
    budget_approval_id: str,
    project_id: str,
    subject_id: str,
    max_cost_eur: float,
    expires_at: float,
    approval_epoch: int,
) -> str:
    """Compute a deterministic canonical digest over a scoped budget approval."""
    canonical = {
        "budget_approval_id": budget_approval_id,
        "project_id": project_id,
        "subject_id": subject_id,
        "max_cost_eur": round(float(max_cost_eur), 4),
        "expires_at": round(float(expires_at), 3),
        "approval_epoch": int(approval_epoch),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class BudgetApproval:
    """Explicit, independently approved immutable scoped budget for positive simulated spend."""

    budget_approval_id: str
    project_id: str
    subject_id: str
    max_cost_eur: float
    issued_at: float
    expires_at: float
    approved_by: str
    approved_device_id: str
    surface: str
    approval_epoch: int
    binding_digest: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "budget_approval_id": self.budget_approval_id,
            "project_id": self.project_id,
            "subject_id": self.subject_id,
            "max_cost_eur": self.max_cost_eur,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "approved_by": self.approved_by,
            "approved_device_id": self.approved_device_id,
            "surface": self.surface,
            "approval_epoch": self.approval_epoch,
            "binding_digest": self.binding_digest,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BudgetApproval":
        return cls(
            budget_approval_id=str(data["budget_approval_id"]),
            project_id=str(data["project_id"]),
            subject_id=str(data["subject_id"]),
            max_cost_eur=float(data["max_cost_eur"]),
            issued_at=float(data["issued_at"]),
            expires_at=float(data["expires_at"]),
            approved_by=str(data["approved_by"]),
            approved_device_id=str(data["approved_device_id"]),
            surface=str(data["surface"]),
            approval_epoch=int(data["approval_epoch"]),
            binding_digest=str(data["binding_digest"]),
        )


@dataclass(frozen=True)
class CapacityProfile:
    """Trusted synthetic per-machine capacity profile with approved ceilings and reserves."""

    worker_alias: str
    max_gpus: Any
    max_cpu_cores: Any
    max_memory_gb: Any
    reserved_gpus: Any = 0
    reserved_cpu_cores: Any = 0
    reserved_memory_gb: Any = 0
    updated_at: Any = 0.0
    trusted_source: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "worker_alias": self.worker_alias,
            "max_gpus": self.max_gpus,
            "max_cpu_cores": self.max_cpu_cores,
            "max_memory_gb": self.max_memory_gb,
            "reserved_gpus": self.reserved_gpus,
            "reserved_cpu_cores": self.reserved_cpu_cores,
            "reserved_memory_gb": self.reserved_memory_gb,
            "updated_at": self.updated_at,
            "trusted_source": self.trusted_source,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CapacityProfile":
        return cls(
            worker_alias=str(data["worker_alias"]),
            max_gpus=data["max_gpus"],
            max_cpu_cores=data["max_cpu_cores"],
            max_memory_gb=data["max_memory_gb"],
            reserved_gpus=data.get("reserved_gpus", 0),
            reserved_cpu_cores=data.get("reserved_cpu_cores", 0),
            reserved_memory_gb=data.get("reserved_memory_gb", 0),
            updated_at=data.get("updated_at", 0.0),
            trusted_source=bool(data.get("trusted_source", True)),
        )


@dataclass(frozen=True)
class SafetyInterlockPolicy:
    """Pre-approved local safety interlock policy using synthetic telemetry metrics.

    Uses dimensionless synthetic metrics only; no real hardware thermal
    thresholds are selected or enforced by this offline model.
    """

    policy_id: str
    metric_name: str
    threshold: float
    dwell_seconds: float
    approved_by: str
    approved_device_id: str
    approved_at: float
    worker_alias: Optional[str] = None
    action: str = "stop"
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "metric_name": self.metric_name,
            "threshold": self.threshold,
            "dwell_seconds": self.dwell_seconds,
            "approved_by": self.approved_by,
            "approved_device_id": self.approved_device_id,
            "approved_at": self.approved_at,
            "worker_alias": self.worker_alias,
            "action": self.action,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SafetyInterlockPolicy":
        return cls(
            policy_id=str(data["policy_id"]),
            metric_name=str(data["metric_name"]),
            threshold=float(data["threshold"]),
            dwell_seconds=float(data["dwell_seconds"]),
            approved_by=str(data["approved_by"]),
            approved_device_id=str(data["approved_device_id"]),
            approved_at=float(data["approved_at"]),
            worker_alias=data.get("worker_alias"),
            action=str(data.get("action", "stop")),
            enabled=bool(data.get("enabled", True)),
        )


@dataclass(frozen=True)
class SyntheticTelemetrySample:
    """Synthetic telemetry input for local safety interlock evaluation."""

    worker_alias: str
    metric_name: str
    value: Optional[float]
    observed_ts: float
    dwell_observed_seconds: float = 0.0
    unknown: bool = False


def compute_binding_digest(
    *,
    request_id: str,
    action: str,
    project_id: str,
    subject_id: str,
    brief_revision: str,
    repository: str,
    commit: str,
    target: str,
    tool: str,
    limits: ResourceLimits,
    allowed_resources: tuple[str, ...],
    expires_at: float,
    immutable_extract_digest: Optional[str] = None,
    approval_epoch: int = 1,
    recovery_scope: Optional[str] = None,
    budget_approval_id: Optional[str] = None,
    executor_role: str = "worker",
    publication_epoch: int = 1,
    bound_run_id: Optional[str] = None,
) -> str:
    """Compute a deterministic canonical digest over all bound grant fields.

    Used strictly as an offline integrity check in this reference specification
    (standard SHA-256 over canonical JSON — not custom cryptography).
    """
    canonical = {
        "request_id": request_id,
        "action": action,
        "project_id": project_id,
        "subject_id": subject_id,
        "brief_revision": brief_revision,
        "repository": repository,
        "commit": commit,
        "target": target,
        "tool": tool,
        "limits": limits.to_dict(),
        "allowed_resources": list(allowed_resources),
        "expires_at": round(float(expires_at), 3),
        "immutable_extract_digest": immutable_extract_digest,
        "approval_epoch": int(approval_epoch),
        "recovery_scope": recovery_scope,
        "budget_approval_id": budget_approval_id,
        "executor_role": executor_role,
        "publication_epoch": int(publication_epoch),
        "bound_run_id": bound_run_id,
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class Proposal:
    """Untrusted proposal submitted via hosted UI, assistant, or coding agent.

    Any authority claims placed in `untrusted_metadata` (for example a spoofed
    `owner_approved: true` or `timire_claimed: true` flag) MUST be ignored.
    """

    proposal_id: str
    project_id: str
    subject_id: str
    action: str
    brief_revision: str
    repository: str
    commit: str
    target: str
    tool: str
    limits: ResourceLimits
    allowed_resources: tuple[str, ...]
    state: str = "held"
    untrusted_metadata: dict[str, Any] = field(default_factory=dict)
    executor_role: str = "worker"


@dataclass(frozen=True)
class Grant:
    """Single-use, expiring, field-bound authorisation minted on a trusted surface."""

    request_id: str
    action: str
    project_id: str
    subject_id: str
    brief_revision: str
    repository: str
    commit: str
    target: str
    tool: str
    limits: ResourceLimits
    allowed_resources: tuple[str, ...]
    issued_at: float
    expires_at: float
    approved_by: str
    approved_device_id: str
    surface: str
    binding_digest: str
    immutable_extract_digest: Optional[str] = None
    approval_epoch: int = 1
    recovery_scope: Optional[str] = None
    budget_approval_id: Optional[str] = None
    executor_role: str = "worker"
    publication_epoch: int = 1
    bound_run_id: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "action": self.action,
            "project_id": self.project_id,
            "subject_id": self.subject_id,
            "brief_revision": self.brief_revision,
            "repository": self.repository,
            "commit": self.commit,
            "target": self.target,
            "tool": self.tool,
            "limits": self.limits.to_dict(),
            "allowed_resources": list(self.allowed_resources),
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "approved_by": self.approved_by,
            "approved_device_id": self.approved_device_id,
            "surface": self.surface,
            "binding_digest": self.binding_digest,
            "immutable_extract_digest": self.immutable_extract_digest,
            "approval_epoch": self.approval_epoch,
            "recovery_scope": self.recovery_scope,
            "budget_approval_id": self.budget_approval_id,
            "executor_role": self.executor_role,
            "publication_epoch": self.publication_epoch,
            "bound_run_id": self.bound_run_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Grant":
        return cls(
            request_id=str(data["request_id"]),
            action=str(data["action"]),
            project_id=str(data["project_id"]),
            subject_id=str(data["subject_id"]),
            brief_revision=str(data["brief_revision"]),
            repository=str(data["repository"]),
            commit=str(data["commit"]),
            target=str(data["target"]),
            tool=str(data["tool"]),
            limits=ResourceLimits.from_dict(data["limits"]),
            allowed_resources=tuple(data["allowed_resources"]),
            issued_at=float(data["issued_at"]),
            expires_at=float(data["expires_at"]),
            approved_by=str(data["approved_by"]),
            approved_device_id=str(data["approved_device_id"]),
            surface=str(data["surface"]),
            binding_digest=str(data["binding_digest"]),
            immutable_extract_digest=data.get("immutable_extract_digest"),
            approval_epoch=int(data.get("approval_epoch", 1)),
            recovery_scope=data.get("recovery_scope"),
            budget_approval_id=data.get("budget_approval_id"),
            executor_role=str(data.get("executor_role", "worker")),
            publication_epoch=int(data.get("publication_epoch", 1)),
            bound_run_id=data.get("bound_run_id"),
        )


@dataclass
class ClaimRecord:
    """Authoritative persisted Timire claim linking approval to one permitted worker start."""

    claim_id: str
    request_id: str
    grant_binding_digest: str
    action: str
    project_id: str
    subject_id: str
    target_worker: str
    claimant_id: str
    approval_epoch: int
    attempt_id: str
    claimed_at: float
    expires_at: float
    state: str = "claimed"  # "claimed" | "started" | "invalidated" | "expired"
    reserved_resources: dict[str, int] = field(default_factory=dict)
    started_at: Optional[float] = None
    run_id: Optional[str] = None
    invalidated_reason: Optional[str] = None
    executor_role: str = "worker"
    launch_uncertain: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "request_id": self.request_id,
            "grant_binding_digest": self.grant_binding_digest,
            "action": self.action,
            "project_id": self.project_id,
            "subject_id": self.subject_id,
            "target_worker": self.target_worker,
            "claimant_id": self.claimant_id,
            "approval_epoch": self.approval_epoch,
            "attempt_id": self.attempt_id,
            "claimed_at": self.claimed_at,
            "expires_at": self.expires_at,
            "state": self.state,
            "reserved_resources": dict(self.reserved_resources),
            "started_at": self.started_at,
            "run_id": self.run_id,
            "invalidated_reason": self.invalidated_reason,
            "executor_role": self.executor_role,
            "launch_uncertain": self.launch_uncertain,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ClaimRecord":
        return cls(
            claim_id=str(data["claim_id"]),
            request_id=str(data["request_id"]),
            grant_binding_digest=str(data["grant_binding_digest"]),
            action=str(data["action"]),
            project_id=str(data["project_id"]),
            subject_id=str(data["subject_id"]),
            target_worker=str(data["target_worker"]),
            claimant_id=str(data["claimant_id"]),
            approval_epoch=int(data["approval_epoch"]),
            attempt_id=str(data["attempt_id"]),
            claimed_at=float(data["claimed_at"]),
            expires_at=float(data["expires_at"]),
            state=str(data.get("state", "claimed")),
            reserved_resources={k: int(v) for k, v in data.get("reserved_resources", {}).items()},
            started_at=float(data["started_at"]) if data.get("started_at") is not None else None,
            run_id=data.get("run_id"),
            invalidated_reason=data.get("invalidated_reason"),
            executor_role=str(data.get("executor_role", "worker")),
            launch_uncertain=bool(data.get("launch_uncertain", False)),
        )


@dataclass
class OutstandingOrder:
    """Persisted emergency restriction order awaiting reconciliation on a disconnected worker."""

    order_id: str
    worker_alias: str
    action: str  # "stop" | "quarantine"
    activate_lockdown: bool
    issued_at: float
    issued_by: str
    issued_device_id: str
    approval_epoch: int
    reconciled: bool = False
    reconciled_at: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "worker_alias": self.worker_alias,
            "action": self.action,
            "activate_lockdown": self.activate_lockdown,
            "issued_at": self.issued_at,
            "issued_by": self.issued_by,
            "issued_device_id": self.issued_device_id,
            "approval_epoch": self.approval_epoch,
            "reconciled": self.reconciled,
            "reconciled_at": self.reconciled_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OutstandingOrder":
        return cls(
            order_id=str(data["order_id"]),
            worker_alias=str(data["worker_alias"]),
            action=str(data["action"]),
            activate_lockdown=bool(data["activate_lockdown"]),
            issued_at=float(data["issued_at"]),
            issued_by=str(data["issued_by"]),
            issued_device_id=str(data["issued_device_id"]),
            approval_epoch=int(data["approval_epoch"]),
            reconciled=bool(data.get("reconciled", False)),
            reconciled_at=float(data["reconciled_at"]) if data.get("reconciled_at") is not None else None,
        )


@dataclass(frozen=True)
class ActionRequest:
    """Request submitted to the offline policy evaluator."""

    request_id: str
    principal: Optional[Principal]
    action: str
    surface: str
    project_id: Optional[str]
    subject_id: str
    target_alias: str
    device: Optional[Device] = None
    grant: Optional[Grant] = None
    proposal: Optional[Proposal] = None
    payload: dict[str, Any] = field(default_factory=dict)
    attempt_id: Optional[str] = None
    budget_approval: Optional[BudgetApproval] = None
    owner_confirmation: Optional[OwnerConfirmation] = None


@dataclass(frozen=True)
class Receipt:
    """Sanitised audit receipt emitted for every policy decision."""

    receipt_id: str
    actor_id: str
    actor_role: str
    actor_device_id: Optional[str]
    target_alias: str
    request_id: str
    action: str
    decision: str  # "allow" | "deny"
    reason_code: str
    utc_timestamp: str
    disposition: str
    occurrence_ts: float
    ingested_ts: float
    receipt_seq: int = 0
    attempt_id: str = ""
    grant_id: Optional[str] = None
    claim_id: Optional[str] = None
    run_id: Optional[str] = None
    approval_epoch: int = 1
    public_evidence: dict[str, Any] = field(default_factory=dict)

    def canonical_content(self) -> dict[str, Any]:
        """Semantic content used for duplicate vs conflicting-delivery detection."""
        return {
            "receipt_id": self.receipt_id,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "actor_device_id": self.actor_device_id,
            "target_alias": self.target_alias,
            "request_id": self.request_id,
            "action": self.action,
            "decision": self.decision,
            "reason_code": self.reason_code,
            "utc_timestamp": self.utc_timestamp,
            "disposition": self.disposition,
            "occurrence_ts": self.occurrence_ts,
            "attempt_id": self.attempt_id,
            "grant_id": self.grant_id,
            "claim_id": self.claim_id,
            "run_id": self.run_id,
            "approval_epoch": self.approval_epoch,
            "public_evidence": self.public_evidence,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "actor_device_id": self.actor_device_id,
            "target_alias": self.target_alias,
            "request_id": self.request_id,
            "action": self.action,
            "decision": self.decision,
            "reason_code": self.reason_code,
            "utc_timestamp": self.utc_timestamp,
            "disposition": self.disposition,
            "occurrence_ts": self.occurrence_ts,
            "ingested_ts": self.ingested_ts,
            "receipt_seq": self.receipt_seq,
            "attempt_id": self.attempt_id,
            "grant_id": self.grant_id,
            "claim_id": self.claim_id,
            "run_id": self.run_id,
            "approval_epoch": self.approval_epoch,
            "public_evidence": dict(self.public_evidence),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Receipt":
        return cls(
            receipt_id=str(data["receipt_id"]),
            actor_id=str(data["actor_id"]),
            actor_role=str(data["actor_role"]),
            actor_device_id=data.get("actor_device_id"),
            target_alias=str(data["target_alias"]),
            request_id=str(data["request_id"]),
            action=str(data["action"]),
            decision=str(data["decision"]),
            reason_code=str(data["reason_code"]),
            utc_timestamp=str(data["utc_timestamp"]),
            disposition=str(data["disposition"]),
            occurrence_ts=float(data["occurrence_ts"]),
            ingested_ts=float(data["ingested_ts"]),
            receipt_seq=int(data.get("receipt_seq", 0)),
            attempt_id=str(data.get("attempt_id", "")),
            grant_id=data.get("grant_id"),
            claim_id=data.get("claim_id"),
            run_id=data.get("run_id"),
            approval_epoch=int(data.get("approval_epoch", 1)),
            public_evidence=dict(data.get("public_evidence", {})),
        )


@dataclass(frozen=True)
class DecisionResult:
    """Outcome of a policy evaluation together with its audit receipt."""

    allowed: bool
    decision: str
    reason_code: str
    disposition: str
    receipt: Receipt
    details: dict[str, Any] = field(default_factory=dict)
    durable_ack: bool = True
    persistence_degraded: bool = False


@dataclass
class WorkerNode:
    """Simulated worker state for offline dispatch, capacity, and emergency tests."""

    worker_alias: str
    connected: bool = True
    quarantined: bool = False
    lockdown: bool = False
    running_jobs: dict[str, str] = field(default_factory=dict)
    execution_side_effects: int = 0
    last_auth_sync_ts: float = 0.0
    last_seen_ts: float = 0.0
    principal_id: str = ""
    assigned_agent_ids: list[str] = field(default_factory=list)
    capacity: Optional[CapacityProfile] = None
    active_allocations: dict[str, dict[str, int]] = field(default_factory=dict)
    last_revocation_epoch: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "worker_alias": self.worker_alias,
            "connected": self.connected,
            "quarantined": self.quarantined,
            "lockdown": self.lockdown,
            "running_jobs": dict(self.running_jobs),
            "execution_side_effects": self.execution_side_effects,
            "last_auth_sync_ts": self.last_auth_sync_ts,
            "last_seen_ts": self.last_seen_ts,
            "principal_id": self.principal_id,
            "assigned_agent_ids": list(self.assigned_agent_ids),
            "capacity": self.capacity.to_dict() if self.capacity is not None else None,
            "active_allocations": {
                k: dict(v) for k, v in self.active_allocations.items()
            },
            "last_revocation_epoch": self.last_revocation_epoch,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkerNode":
        cap_raw = data.get("capacity")
        return cls(
            worker_alias=str(data["worker_alias"]),
            connected=bool(data["connected"]),
            quarantined=bool(data["quarantined"]),
            lockdown=bool(data["lockdown"]),
            running_jobs=dict(data.get("running_jobs", {})),
            execution_side_effects=int(data.get("execution_side_effects", 0)),
            last_auth_sync_ts=float(data.get("last_auth_sync_ts", 0.0)),
            last_seen_ts=float(data.get("last_seen_ts", 0.0)),
            principal_id=str(data.get("principal_id", "")),
            assigned_agent_ids=list(data.get("assigned_agent_ids", [])),
            capacity=CapacityProfile.from_dict(cap_raw) if cap_raw is not None else None,
            active_allocations={
                str(k): {rk: int(rv) for rk, rv in v.items()}
                for k, v in data.get("active_allocations", {}).items()
            },
            last_revocation_epoch=int(data.get("last_revocation_epoch", 1)),
        )


@dataclass(frozen=True)
class EmergencyTargetStatus:
    """Per-worker delivery and acknowledgement status for an emergency command."""

    worker_alias: str
    delivery_state: str  # "acknowledged" | "unreachable" | "denied" | "local_effect_unpersisted"
    confirmed: bool
    reason_code: str
    receipt: Receipt
    local_effect_applied: bool = False
    durable_ack: bool = True
    persistence_degraded: bool = False
    order_id: Optional[str] = None
