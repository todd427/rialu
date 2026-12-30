"""Data models for the Rialú v2.0 (contract 2.4.0, revision RIALU-000-R5) offline policy reference evaluator."""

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


def is_valid_id(value: Any) -> bool:
    """Return True iff value is a non-empty, already-trimmed string identifier."""
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def is_valid_int_value(value: Any) -> bool:
    """Return True iff value is an exact integer (and not a bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_valid_number_value(value: Any) -> bool:
    """Return True iff value is a finite real int/float (and not a bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def canonicalize_value(value: Any) -> Any:
    """Recursively validate and canonicalize JSON-safe values, distinguishing None from ''."""
    if value is None or isinstance(value, (bool, str)):
        return value
    if is_valid_int_value(value):
        return int(value)
    if is_valid_number_value(value):
        return round(float(value), 6)
    if isinstance(value, (list, tuple)):
        return [canonicalize_value(item) for item in value]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k in sorted(value.keys()):
            if not isinstance(k, str):
                raise ValueError(f"Canonical operation mapping key must be str, got {type(k).__name__}")
            out[k] = canonicalize_value(value[k])
        return out
    raise ValueError(f"Unsupported non-canonical value of type {type(value).__name__}")


VALID_OPERATION_KINDS = frozenset(
    {
        "authorise_grant",
        "approve_budget",
        "approve_safety_interlock",
        "revoke_device",
        "revoke_principal",
        "set_publication_freeze",
        "reconcile_persistence",
        "mark_claim_launch_uncertain",
        "reconcile_uncertain_claim",
        "direct_emergency",
        "direct_evaluate_authorise",
        "direct_evaluate_quarantine",
        "direct_evaluate_revoke",
    }
)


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
class CanonicalOperation:
    """Typed, immutable canonical representation of one consequential authority operation.

    Covers every consequential helper path and direct `evaluate()` path so owner
    confirmations and verifier checks share one deterministic canonical payload
    and digest (explicitly distinguishing missing `None` from empty `""` and
    rejecting non-finite/malformed values).
    """

    operation_kind: str
    action: str
    request_id: str
    project_id: Optional[str]
    subject_id: str
    target_alias: str
    surface: str
    parameters: dict[str, Any] = field(default_factory=dict)
    approval_epoch: int = 1
    revocation_epoch: int = 1
    publication_epoch: int = 1

    def canonical_payload(self) -> dict[str, Any]:
        if self.operation_kind not in VALID_OPERATION_KINDS:
            raise ValueError(f"Unsupported canonical operation_kind: {self.operation_kind!r}")
        if (
            not is_valid_int_value(self.approval_epoch)
            or self.approval_epoch < 1
            or not is_valid_int_value(self.revocation_epoch)
            or self.revocation_epoch < 1
            or not is_valid_int_value(self.publication_epoch)
            or self.publication_epoch < 1
        ):
            raise ValueError("CanonicalOperation epochs must be positive integers")
        return {
            "operation_kind": self.operation_kind,
            "action": self.action,
            "request_id": self.request_id,
            "project_id": self.project_id,
            "subject_id": self.subject_id,
            "target_alias": self.target_alias,
            "surface": self.surface,
            "parameters": canonicalize_value(self.parameters),
            "approval_epoch": int(self.approval_epoch),
            "revocation_epoch": int(self.revocation_epoch),
            "publication_epoch": int(self.publication_epoch),
        }

    def digest(self) -> str:
        encoded = json.dumps(
            self.canonical_payload(), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return "sha256:" + hashlib.sha256(encoded).hexdigest()


def compute_owner_confirmation_digest(
    *,
    proof_id: str,
    owner_id: str,
    device_id: str,
    confirmed_surface: str,
    confirmed_action: str,
    operation_kind: str,
    confirmed_request_id: str,
    confirmed_project_id: Optional[str],
    confirmed_subject_id: str,
    confirmed_target_alias: str,
    operation_digest: str,
    confirmed_at: float,
    expires_at: float,
    approval_epoch: int,
    revocation_epoch: int,
    publication_epoch: int,
) -> str:
    """Compute canonical SHA-256 integrity digest over an OwnerConfirmation proof.

    Standard SHA-256 over canonical JSON for offline reference integrity only
    (zero custom cryptography; asymmetric wire signing remains deferred).
    """
    canonical = {
        "proof_id": proof_id,
        "owner_id": owner_id,
        "device_id": device_id,
        "confirmed_surface": confirmed_surface,
        "confirmed_action": confirmed_action,
        "operation_kind": operation_kind,
        "confirmed_request_id": confirmed_request_id,
        "confirmed_project_id": confirmed_project_id,
        "confirmed_subject_id": confirmed_subject_id,
        "confirmed_target_alias": confirmed_target_alias,
        "operation_digest": operation_digest,
        "confirmed_at": round(float(confirmed_at), 3),
        "expires_at": round(float(expires_at), 3),
        "approval_epoch": int(approval_epoch),
        "revocation_epoch": int(revocation_epoch),
        "publication_epoch": int(publication_epoch),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class OwnerConfirmation:
    """Canonical, immutable, scoped, single-use owner + enrolled-device confirmation proof.

    Created strictly outside `PolicyEvaluator` (via `create_owner_confirmation`)
    to separate trusted owner/device proof creation from untrusted proposals and
    from verifier consumption. Any confirmation missing canonical R4 fields
    (`proof_id`, `operation_kind`, `operation_digest`, `expires_at`, epochs,
    `proof_digest`) or containing malformed components is strictly rejected
    fail-closed by the verifier.
    """

    owner: Principal
    device: Device
    confirmed_action: str
    confirmed_request_id: str
    confirmed_subject_id: str
    confirmed_target_alias: str
    confirmed_surface: str = "private_control"
    confirmed_at: float = 0.0
    proof_id: Optional[str] = None
    operation_kind: Optional[str] = None
    confirmed_project_id: Optional[str] = None
    operation_digest: Optional[str] = None
    expires_at: Optional[float] = None
    approval_epoch: Optional[int] = None
    revocation_epoch: Optional[int] = None
    publication_epoch: Optional[int] = None
    proof_digest: Optional[str] = None


def create_owner_confirmation(
    *,
    owner: Principal,
    device: Device,
    operation: CanonicalOperation,
    proof_id: str,
    confirmed_at: float,
    ttl_seconds: int = 60,
) -> OwnerConfirmation:
    """Trusted proof factory separate from untrusted proposals and verifier consumption."""
    if not is_valid_id(proof_id):
        raise ValueError("proof_id must be a non-empty trimmed string")
    if not is_valid_number_value(confirmed_at) or float(confirmed_at) <= 0.0:
        raise ValueError("confirmed_at must be a positive finite timestamp")
    if not is_valid_int_value(ttl_seconds) or ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be a positive integer")
    op_digest = operation.digest()
    conf_ts = float(confirmed_at)
    exp_ts = conf_ts + int(ttl_seconds)
    p_digest = compute_owner_confirmation_digest(
        proof_id=proof_id,
        owner_id=owner.principal_id,
        device_id=device.device_id,
        confirmed_surface=operation.surface,
        confirmed_action=operation.action,
        operation_kind=operation.operation_kind,
        confirmed_request_id=operation.request_id,
        confirmed_project_id=operation.project_id,
        confirmed_subject_id=operation.subject_id,
        confirmed_target_alias=operation.target_alias,
        operation_digest=op_digest,
        confirmed_at=conf_ts,
        expires_at=exp_ts,
        approval_epoch=operation.approval_epoch,
        revocation_epoch=operation.revocation_epoch,
        publication_epoch=operation.publication_epoch,
    )
    return OwnerConfirmation(
        owner=owner,
        device=device,
        confirmed_action=operation.action,
        confirmed_request_id=operation.request_id,
        confirmed_subject_id=operation.subject_id,
        confirmed_target_alias=operation.target_alias,
        confirmed_surface=operation.surface,
        confirmed_at=conf_ts,
        proof_id=proof_id,
        operation_kind=operation.operation_kind,
        confirmed_project_id=operation.project_id,
        operation_digest=op_digest,
        expires_at=exp_ts,
        approval_epoch=operation.approval_epoch,
        revocation_epoch=operation.revocation_epoch,
        publication_epoch=operation.publication_epoch,
        proof_digest=p_digest,
    )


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


# ── Canonical Operation Builders (Shared Single Source of Truth) ─────────────


def canonical_authorise_grant_operation(
    *,
    proposal: Proposal,
    request_id: str,
    surface: str = "private_control",
    ttl_seconds: int = 600,
    grant_action: str = "execute",
    immutable_extract_digest: Optional[str] = None,
    recovery_scope: Optional[str] = None,
    budget_approval_id: Optional[str] = None,
    bound_run_id: Optional[str] = None,
    executor_role: Optional[str] = None,
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `authorise_proposal`."""
    return CanonicalOperation(
        operation_kind="authorise_grant",
        action="authorise",
        request_id=request_id,
        project_id=proposal.project_id,
        subject_id=proposal.subject_id,
        target_alias=proposal.target,
        surface=surface,
        parameters={
            "proposal_id": proposal.proposal_id,
            "proposal_action": proposal.action,
            "grant_action": grant_action,
            "brief_revision": proposal.brief_revision,
            "repository": proposal.repository,
            "commit": proposal.commit,
            "target": proposal.target,
            "tool": proposal.tool,
            "limits": proposal.limits.to_dict(),
            "allowed_resources": list(proposal.allowed_resources),
            "executor_role": executor_role if executor_role is not None else proposal.executor_role,
            "ttl_seconds": ttl_seconds,
            "immutable_extract_digest": immutable_extract_digest,
            "recovery_scope": recovery_scope,
            "budget_approval_id": budget_approval_id,
            "bound_run_id": bound_run_id,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_approve_budget_operation(
    *,
    project_id: str,
    subject_id: str,
    max_cost_eur: float,
    budget_approval_id: str,
    ttl_seconds: int = 900,
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `approve_budget`."""
    return CanonicalOperation(
        operation_kind="approve_budget",
        action="authorise",
        request_id=budget_approval_id,
        project_id=project_id,
        subject_id=subject_id,
        target_alias="budget-authority",
        surface=surface,
        parameters={
            "budget_approval_id": budget_approval_id,
            "max_cost_eur": max_cost_eur,
            "ttl_seconds": ttl_seconds,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_approve_safety_interlock_operation(
    *,
    policy_id: str,
    metric_name: str,
    threshold: float,
    dwell_seconds: float,
    project_id: Optional[str],
    worker_alias: Optional[str] = None,
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `approve_safety_interlock`."""
    return CanonicalOperation(
        operation_kind="approve_safety_interlock",
        action="authorise",
        request_id=f"interlock-approve-{policy_id}",
        project_id=project_id,
        subject_id=policy_id,
        target_alias=worker_alias or "fleet",
        surface=surface,
        parameters={
            "policy_id": policy_id,
            "metric_name": metric_name,
            "threshold": threshold,
            "dwell_seconds": dwell_seconds,
            "worker_alias": worker_alias,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_mark_claim_uncertain_operation(
    *,
    grant_request_id: str,
    request_id: str = "mark-launch-uncertain",
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `mark_claim_launch_uncertain`."""
    return CanonicalOperation(
        operation_kind="mark_claim_launch_uncertain",
        action="quarantine",
        request_id=request_id,
        project_id=None,
        subject_id=grant_request_id,
        target_alias="claim-reconciliation",
        surface=surface,
        parameters={
            "grant_request_id": grant_request_id,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_reconcile_uncertain_claim_operation(
    *,
    grant_request_id: str,
    confirmed_not_started: bool,
    request_id: str = "reconcile-uncertain-claim",
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `reconcile_uncertain_claim`."""
    return CanonicalOperation(
        operation_kind="reconcile_uncertain_claim",
        action="quarantine",
        request_id=request_id,
        project_id=None,
        subject_id=grant_request_id,
        target_alias="claim-reconciliation",
        surface=surface,
        parameters={
            "grant_request_id": grant_request_id,
            "confirmed_not_started": confirmed_not_started,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_reconcile_persistence_operation(
    *,
    request_id: str = "reconcile-persistence",
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `reconcile_persistence`."""
    return CanonicalOperation(
        operation_kind="reconcile_persistence",
        action="quarantine",
        request_id=request_id,
        project_id=None,
        subject_id="persistence-reconciliation",
        target_alias="private-store",
        surface=surface,
        parameters={},
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_revoke_device_operation(
    *,
    target_device_id: str,
    request_id: str = "revoke-device",
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `revoke_device`."""
    return CanonicalOperation(
        operation_kind="revoke_device",
        action="revoke",
        request_id=request_id,
        project_id=None,
        subject_id=target_device_id,
        target_alias=target_device_id,
        surface=surface,
        parameters={
            "target_device_id": target_device_id,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_revoke_principal_operation(
    *,
    target_principal_id: str,
    request_id: str = "revoke-principal",
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `revoke_principal`."""
    return CanonicalOperation(
        operation_kind="revoke_principal",
        action="revoke",
        request_id=request_id,
        project_id=None,
        subject_id=target_principal_id,
        target_alias=target_principal_id,
        surface=surface,
        parameters={
            "target_principal_id": target_principal_id,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_publication_freeze_operation(
    *,
    frozen: bool = True,
    request_id: str = "pub-freeze",
    surface: str = "private_control",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `set_publication_freeze(frozen=True)`."""
    return CanonicalOperation(
        operation_kind="set_publication_freeze",
        action="quarantine",
        request_id=request_id,
        project_id=None,
        subject_id="publication-pipeline",
        target_alias="publisher-isolated",
        surface=surface,
        parameters={
            "frozen": frozen,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_direct_evaluate_operation(
    *,
    req: ActionRequest,
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for a direct `evaluate()` call on authorise/quarantine/revoke."""
    op_kind = f"direct_evaluate_{req.action}"
    params: dict[str, Any] = {
        "payload": dict(req.payload),
        "budget_approval_id": (
            req.budget_approval.budget_approval_id
            if isinstance(req.budget_approval, BudgetApproval)
            else None
        ),
        "grant_request_id": req.grant.request_id if req.grant else None,
    }
    if req.proposal is not None:
        p = req.proposal
        params["proposal"] = {
            "proposal_id": p.proposal_id,
            "project_id": p.project_id,
            "subject_id": p.subject_id,
            "action": p.action,
            "brief_revision": p.brief_revision,
            "repository": p.repository,
            "commit": p.commit,
            "target": p.target,
            "tool": p.tool,
            "limits": p.limits.to_dict(),
            "allowed_resources": list(p.allowed_resources),
            "executor_role": p.executor_role,
        }
    else:
        params["proposal"] = None
    return CanonicalOperation(
        operation_kind=op_kind,
        action=req.action,
        request_id=req.request_id,
        project_id=req.project_id,
        subject_id=req.subject_id,
        target_alias=req.target_alias,
        surface=req.surface,
        parameters=params,
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )


def canonical_direct_emergency_operation(
    *,
    action: str,
    target_workers: list[str],
    request_id: str,
    activate_lockdown: bool = False,
    surface: str = "worker_direct_emergency",
    approval_epoch: int = 1,
    revocation_epoch: int = 1,
    publication_epoch: int = 1,
) -> CanonicalOperation:
    """Build the canonical operation for `issue_direct_emergency`."""
    if not isinstance(target_workers, (list, tuple)) or any(
        not is_valid_id(w) for w in target_workers
    ):
        raise ValueError(
            "target_workers must be a list or tuple of valid non-empty worker alias strings"
        )
    targets = list(target_workers)
    return CanonicalOperation(
        operation_kind="direct_emergency",
        action=action,
        request_id=request_id,
        project_id=None,
        subject_id=f"emergency-{action}",
        target_alias="fleet" if (activate_lockdown and not targets) else ",".join(targets),
        surface=surface,
        parameters={
            "target_workers": targets,
            "activate_lockdown": activate_lockdown,
        },
        approval_epoch=approval_epoch,
        revocation_epoch=revocation_epoch,
        publication_epoch=publication_epoch,
    )
