"""Data models for the Rialú v2.0 offline policy reference evaluator."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


def format_utc(ts: float) -> str:
    """Format a POSIX timestamp as canonical ISO-8601 UTC."""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeClock:
    """Deterministic clock for offline policy simulation."""

    def __init__(self, start_ts: float = 1797926400.0) -> None:
        # Default: 2026-12-22T08:00:00Z
        self._now = float(start_ts)

    @property
    def now_ts(self) -> float:
        return self._now

    def now_iso(self) -> str:
        return format_utc(self._now)

    def advance(self, seconds: float) -> float:
        if seconds < 0:
            raise ValueError("FakeClock cannot move backwards")
        self._now += float(seconds)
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
class ResourceLimits:
    """Bounded resource ceilings for an execution proposal or grant."""

    runtime_seconds: int = 600
    cost_eur: float = 2.0
    gpus: int = 0
    cpu_cores: int = 4
    memory_gb: int = 16
    arbitrary_shell: bool = False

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
            runtime_seconds=int(data["runtime_seconds"]),
            cost_eur=float(data["cost_eur"]),
            gpus=int(data["gpus"]),
            cpu_cores=int(data["cpu_cores"]),
            memory_gb=int(data["memory_gb"]),
            arbitrary_shell=bool(data["arbitrary_shell"]),
        )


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
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class Proposal:
    """Untrusted proposal submitted via hosted UI, assistant, or coding agent.

    Any authority claims placed in `untrusted_metadata` (for example a spoofed
    `owner_approved: true` flag) MUST be ignored by the policy evaluator.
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


@dataclass
class WorkerNode:
    """Simulated worker state for offline resilience and emergency tests."""

    worker_alias: str
    connected: bool = True
    quarantined: bool = False
    lockdown: bool = False
    running_jobs: dict[str, str] = field(default_factory=dict)
    execution_side_effects: int = 0
    last_auth_sync_ts: float = 0.0
    last_seen_ts: float = 0.0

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
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkerNode":
        return cls(
            worker_alias=str(data["worker_alias"]),
            connected=bool(data["connected"]),
            quarantined=bool(data["quarantined"]),
            lockdown=bool(data["lockdown"]),
            running_jobs=dict(data.get("running_jobs", {})),
            execution_side_effects=int(data.get("execution_side_effects", 0)),
            last_auth_sync_ts=float(data.get("last_auth_sync_ts", 0.0)),
            last_seen_ts=float(data.get("last_seen_ts", 0.0)),
        )


@dataclass(frozen=True)
class EmergencyTargetStatus:
    """Per-worker delivery and acknowledgement status for an emergency command."""

    worker_alias: str
    delivery_state: str  # "acknowledged" | "unreachable" | "denied"
    confirmed: bool
    reason_code: str
    receipt: Receipt
