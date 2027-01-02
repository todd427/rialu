"""
v2_ops_integration/scope.py — Explicit authorization-semantics scope mapping
reconciling OPS-001 scopes (`owner`, `assistant`, `viewer`) and UX-002 preview
scope vocabulary (`owner_preview`, `restricted_contributor`).

SECURITY INVARIANTS (Wave 12 shared contract reconciliation):
- Map UX `restricted_contributor` to OPS scope vocabulary ONLY by explicit
  least-privilege authorization semantics; preview `assistant` is NOT an
  implicit role grant.
- Neither `assistant` nor `restricted_contributor` can read `restricted`
  classifications or record `accept_bounded` decisions.
- Client-supplied role/authority fields inside JSON request bodies are rejected
  or ignored fail-closed; browser UI is NEVER a security boundary.
- Every resolved scope carries `synthetic_identity=True`,
  `implicit_role_grant=False`, `authority_conferred=0`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from v2_ops_preview.contracts import (
    CONTRACT_VERSION,
    OpsPreviewAccessDeniedError,
    OpsPreviewValidationError,
)

INTEGRATION_CONTRACT_VERSION = CONTRACT_VERSION  # "ops-preview/0.1"

CLIENT_ESCALATION_FORBIDDEN_FIELDS: frozenset[str] = frozenset({
    "actor_role",
    "actor_id",
    "grant_authority",
    "authority_conferred",
    "authority_grant_id",
    "is_owner",
    "bypass_scope",
    "override_scope",
    "allow_restricted",
    "dispatch_immediately",
})


@dataclass(frozen=True)
class IntegrationScope:
    """Explicit server-side authorization semantics for offline integration."""

    requested: str
    ops_scope: str  # Exact scope passed to OpsPreviewBackend ("owner" | "assistant" | "viewer")
    ux_scope: str  # Explicit UX-002 compatibility scope label
    actor_id: str
    actor_role: str
    label: str
    description: str
    allowed_classifications: frozenset[str]
    allowed_programme_uids: Optional[frozenset[str]]
    can_view_restricted: bool
    can_record_demo_decision: bool
    can_submit_intents: bool
    implicit_role_grant: bool = False
    mapping_basis: str = "explicit_authorization_semantics"

    def allows_classification(self, classification: str) -> bool:
        return classification in self.allowed_classifications

    def allows_programme(self, programme_uid: Optional[str]) -> bool:
        if self.allowed_programme_uids is None:
            return True
        return programme_uid in self.allowed_programme_uids

    def to_ops_dict(self) -> dict[str, Any]:
        return {
            "selected": self.ops_scope,
            "requested": self.requested,
            "ux_alias": self.ux_scope,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "allowed_classifications": sorted(self.allowed_classifications),
            "can_view_restricted": self.can_view_restricted,
            "can_record_demo_decision": self.can_record_demo_decision,
            "can_submit_intents": self.can_submit_intents,
            "implicit_role_grant": False,
            "mapping_basis": self.mapping_basis,
            "synthetic_identity": True,
            "browser_security_boundary": False,
        }

    def to_ux_meta(self) -> dict[str, Any]:
        return {
            "scope_id": self.ux_scope,
            "ops_scope": self.ops_scope,
            "actor_role": self.actor_role,
            "label": self.label,
            "description": self.description,
            "can_view_restricted": self.can_view_restricted,
            "can_record_demo_decision": self.can_record_demo_decision,
            "implicit_role_grant": False,
        }


_SCOPE_TABLE: dict[str, IntegrationScope] = {
    "owner": IntegrationScope(
        requested="owner",
        ops_scope="owner",
        ux_scope="owner_preview",
        actor_id="owner-sim",
        actor_role="owner",
        label="Owner preview (full synthetic fixture)",
        description=(
            "Offline synthetic owner preview backed by OpsPreviewLedger SQLite. "
            "Includes restricted canary records. Non-authoritative (authority_conferred = 0)."
        ),
        allowed_classifications=frozenset({"public_safe", "internal", "restricted"}),
        allowed_programme_uids=None,
        can_view_restricted=True,
        can_record_demo_decision=True,
        can_submit_intents=True,
        implicit_role_grant=False,
        mapping_basis="canonical_ops_owner_preview",
    ),
    "owner_preview": IntegrationScope(
        requested="owner_preview",
        ops_scope="owner",
        ux_scope="owner_preview",
        actor_id="owner-sim",
        actor_role="owner",
        label="Owner preview (full synthetic fixture)",
        description=(
            "Explicit non-authoritative alias for canonical OPS owner preview scope "
            "(authority_conferred = 0)."
        ),
        allowed_classifications=frozenset({"public_safe", "internal", "restricted"}),
        allowed_programme_uids=None,
        can_view_restricted=True,
        can_record_demo_decision=True,
        can_submit_intents=True,
        implicit_role_grant=False,
        mapping_basis="explicit_ux002_owner_preview_alias",
    ),
    "assistant": IntegrationScope(
        requested="assistant",
        ops_scope="assistant",
        ux_scope="restricted_contributor",
        actor_id="synth-assistant-alpha",
        actor_role="assistant",
        label="Scoped assistant (propose only; restricted withheld)",
        description=(
            "Explicit non-privileged assistant preview scope: restricted records withheld "
            "and all review decision events (accept_bounded, decline, retain_block, reopen, "
            "follow_on, request_revision, defer) denied with 403. Assistants propose via "
            "held work intents or drafts only; preview assistant is NOT an implicit role grant."
        ),
        allowed_classifications=frozenset({"public_safe", "internal"}),
        allowed_programme_uids=frozenset({"prg_aire", "prg_infra", "prg_robotics", "prg_research"}),
        can_view_restricted=False,
        can_record_demo_decision=False,
        can_submit_intents=True,
        implicit_role_grant=False,
        mapping_basis="canonical_ops_assistant_non_grant",
    ),
    "restricted_contributor": IntegrationScope(
        requested="restricted_contributor",
        ops_scope="assistant",
        ux_scope="restricted_contributor",
        actor_id="synth-restricted-contributor",
        actor_role="restricted_contributor",
        label="Scoped contributor (restricted items withheld)",
        description=(
            "Explicit least-privilege contributor scope mapped by authorization semantics "
            "(public_safe+internal only, restricted withheld, all review decision events "
            "denied with 403, no implicit assistant or owner role grant)."
        ),
        allowed_classifications=frozenset({"public_safe", "internal"}),
        allowed_programme_uids=frozenset({"prg_aire", "prg_infra", "prg_robotics", "prg_research"}),
        can_view_restricted=False,
        can_record_demo_decision=False,
        can_submit_intents=True,
        implicit_role_grant=False,
        mapping_basis="explicit_ux002_restricted_contributor_least_privilege",
    ),
    "viewer": IntegrationScope(
        requested="viewer",
        ops_scope="viewer",
        ux_scope="restricted_contributor",
        actor_id="synth-viewer",
        actor_role="viewer",
        label="Read-only viewer (public_safe only)",
        description="Read-only synthetic viewer scope; all mutations denied (403).",
        allowed_classifications=frozenset({"public_safe"}),
        allowed_programme_uids=frozenset({"prg_aire", "prg_infra"}),
        can_view_restricted=False,
        can_record_demo_decision=False,
        can_submit_intents=False,
        implicit_role_grant=False,
        mapping_basis="canonical_ops_viewer_readonly",
    ),
}


def resolve_integration_scope(scope_name: Optional[str]) -> IntegrationScope:
    """Fail-closed resolution of canonical OPS + explicit UX-002 scope names."""
    cleaned = (scope_name if scope_name is not None else "owner").strip().lower()
    if cleaned in _SCOPE_TABLE:
        return _SCOPE_TABLE[cleaned]
    raise OpsPreviewValidationError(
        f"Unknown integration scope {scope_name!r}; expected one of "
        "('owner', 'owner_preview', 'assistant', 'restricted_contributor', 'viewer')."
    )


def reject_client_authority_escalation(payload: Mapping[str, Any]) -> None:
    """Reject client-supplied role/authority escalation attempts fail-closed (403)."""
    if not isinstance(payload, Mapping):
        return
    for key in payload:
        if str(key).strip().lower() in CLIENT_ESCALATION_FORBIDDEN_FIELDS:
            raise OpsPreviewAccessDeniedError(
                f"Client-supplied authority/role escalation field {key!r} is forbidden; "
                "scope and authorization are server-enforced and authority_conferred remains 0."
            )
