"""
v2_ideas/access.py — Synthetic scoped identity & fail-closed access control.

IMPORTANT BOUNDARY DISCLOSURE:
This module implements synthetic scoped identity checks for offline RIALU-002
qualification and disposable local demos ONLY. It does NOT implement real
cryptographic authentication, private verifier enforcement, or production
authorisation (which remain held for RIALU-000-R4 / RIALU-SEC-001 / RIALU-008).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from v2_ideas.models import (
    ACCESS_CLASSIFICATIONS,
    IdeasValidationError,
    ScopeAccessDeniedError,
    validate_classification,
)

ALLOWED_ROLES: frozenset[str] = frozenset({
    "owner",
    "research_assistant",
    "external_reviewer",
    "read_only_viewer",
})

ROLE_MAX_CLASSIFICATIONS: dict[str, frozenset[str]] = {
    "owner": frozenset({"public_safe", "internal", "restricted"}),
    "research_assistant": frozenset({"public_safe", "internal"}),
    "external_reviewer": frozenset({"public_safe", "internal"}),
    "read_only_viewer": frozenset({"public_safe", "internal"}),
}


def _validate_optional_uid_set(uids: Optional[frozenset[str]], *, field_name: str) -> None:
    if uids is None:
        return
    if not isinstance(uids, frozenset):
        raise IdeasValidationError(f"{field_name} must be a frozenset of strings or None.")
    for uid in uids:
        if not isinstance(uid, str) or not uid.strip():
            raise IdeasValidationError(f"{field_name} entries must be non-empty strings.")


def _normalize_optional_uid(uid: Optional[str]) -> tuple[bool, Optional[str]]:
    """Return (is_valid, cleaned_uid). Rejects blank/non-string non-None identities."""
    if uid is None:
        return True, None
    if not isinstance(uid, str):
        return False, None
    cleaned = uid.strip()
    if not cleaned:
        return False, None
    return True, cleaned


@dataclass(frozen=True)
class AccessContext:
    """Synthetic caller scope enforced fail-closed across reads, writes, recall, search, and export."""

    actor_id: str
    actor_role: str
    tenant_scope: str = "owner-internal"
    allowed_classifications: frozenset[str] = frozenset({"public_safe", "internal"})
    assigned_idea_uids: Optional[frozenset[str]] = None
    assigned_investigation_uids: Optional[frozenset[str]] = None
    can_write: bool = False
    synthetic_identity: bool = True

    def __post_init__(self) -> None:
        if not self.synthetic_identity:
            raise IdeasValidationError(
                "RIALU-002 enforces synthetic scoped identity only; real authentication is not active."
            )
        if not isinstance(self.actor_id, str) or not self.actor_id.strip():
            raise IdeasValidationError("AccessContext.actor_id must be a non-empty string.")
        if self.actor_role not in ALLOWED_ROLES:
            raise IdeasValidationError(
                f"Unknown AccessContext.actor_role {self.actor_role!r}; expected one of {sorted(ALLOWED_ROLES)}."
            )
        if not isinstance(self.tenant_scope, str) or not self.tenant_scope.strip():
            raise IdeasValidationError("AccessContext.tenant_scope must be a non-empty string.")
        if not self.allowed_classifications or not self.allowed_classifications.issubset(ACCESS_CLASSIFICATIONS):
            raise IdeasValidationError(
                f"Invalid allowed_classifications: {self.allowed_classifications!r}"
            )
        role_ceiling = ROLE_MAX_CLASSIFICATIONS[self.actor_role]
        if not self.allowed_classifications.issubset(role_ceiling):
            raise IdeasValidationError(
                f"Role {self.actor_role!r} cannot hold classifications {sorted(self.allowed_classifications - role_ceiling)}."
            )
        if self.actor_role == "read_only_viewer" and self.can_write:
            raise IdeasValidationError("read_only_viewer cannot have can_write=True.")
        _validate_optional_uid_set(self.assigned_idea_uids, field_name="assigned_idea_uids")
        _validate_optional_uid_set(self.assigned_investigation_uids, field_name="assigned_investigation_uids")

    @property
    def is_owner(self) -> bool:
        return self.actor_role == "owner"

    @property
    def author_kind(self) -> str:
        if self.actor_role == "owner":
            return "owner"
        if self.actor_role == "external_reviewer":
            return "external_reviewer"
        return "research_assistant"

    def can_view_classification(self, classification: str) -> bool:
        try:
            level = validate_classification(classification)
        except IdeasValidationError:
            return False
        return (
            level in self.allowed_classifications
            and level in ROLE_MAX_CLASSIFICATIONS[self.actor_role]
        )

    def _matches_assigned_scope(
        self,
        *,
        idea_uid: Optional[str],
        investigation_uid: Optional[str],
    ) -> bool:
        """Fail-closed entity assignment predicate: absent identity NEVER broadens restricted scope."""
        ok_idea, norm_idea = _normalize_optional_uid(idea_uid)
        ok_inv, norm_inv = _normalize_optional_uid(investigation_uid)
        if not ok_idea or not ok_inv:
            return False

        has_idea_scope = self.assigned_idea_uids is not None
        has_inv_scope = self.assigned_investigation_uids is not None

        if not has_idea_scope and not has_inv_scope:
            return True

        # Restricted scope cannot match records with missing/absent identity
        if norm_idea is None and norm_inv is None:
            return False

        if has_idea_scope and not has_inv_scope:
            assert self.assigned_idea_uids is not None
            return norm_idea is not None and norm_idea in self.assigned_idea_uids

        if has_inv_scope and not has_idea_scope:
            assert self.assigned_investigation_uids is not None
            return norm_inv is not None and norm_inv in self.assigned_investigation_uids

        # Both assigned_idea_uids and assigned_investigation_uids are pinned
        assert self.assigned_idea_uids is not None and self.assigned_investigation_uids is not None
        if norm_inv is not None:
            if norm_inv not in self.assigned_investigation_uids:
                return False
            if norm_idea is not None and norm_idea not in self.assigned_idea_uids:
                return False
            return True
        return norm_idea is not None and norm_idea in self.assigned_idea_uids

    def can_access_record(
        self,
        *,
        tenant_scope: str,
        access_classification: str,
        idea_uid: Optional[str] = None,
        investigation_uid: Optional[str] = None,
    ) -> bool:
        """Fail-closed visibility predicate for reads, search, recall, counts, and exports."""
        if not isinstance(tenant_scope, str) or not tenant_scope.strip():
            return False
        if tenant_scope != self.tenant_scope:
            return False
        if not self.can_view_classification(access_classification):
            return False
        return self._matches_assigned_scope(
            idea_uid=idea_uid,
            investigation_uid=investigation_uid,
        )

    def require_read(
        self,
        *,
        tenant_scope: str,
        access_classification: str,
        idea_uid: Optional[str] = None,
        investigation_uid: Optional[str] = None,
        resource_label: str = "record",
    ) -> None:
        if not self.can_access_record(
            tenant_scope=tenant_scope,
            access_classification=access_classification,
            idea_uid=idea_uid,
            investigation_uid=investigation_uid,
        ):
            raise ScopeAccessDeniedError(
                f"Access denied for actor {self.actor_id!r} ({self.actor_role}) reading {resource_label}."
            )

    def require_write(
        self,
        *,
        tenant_scope: str,
        access_classification: str,
        owner_only: bool = False,
        idea_uid: Optional[str] = None,
        investigation_uid: Optional[str] = None,
        action_label: str = "mutate record",
    ) -> None:
        """Symmetric fail-closed write check for mutating an existing identified record."""
        if not self.can_write:
            raise ScopeAccessDeniedError(
                f"Write denied for read-only actor {self.actor_id!r} attempting to {action_label}."
            )
        if owner_only and not self.is_owner:
            raise ScopeAccessDeniedError(
                f"Owner scope required to {action_label}; actor {self.actor_id!r} has role {self.actor_role!r}."
            )
        ok_idea, norm_idea = _normalize_optional_uid(idea_uid)
        ok_inv, norm_inv = _normalize_optional_uid(investigation_uid)
        if not ok_idea or not ok_inv or (norm_idea is None and norm_inv is None):
            raise ScopeAccessDeniedError(
                f"Missing or ambiguous record identity for actor {self.actor_id!r} attempting to {action_label}."
            )
        if not isinstance(tenant_scope, str) or not tenant_scope.strip() or tenant_scope != self.tenant_scope:
            raise ScopeAccessDeniedError(
                f"Tenant scope mismatch for actor {self.actor_id!r} attempting to {action_label}."
            )
        if not self.can_view_classification(access_classification):
            raise ScopeAccessDeniedError(
                f"Classification {access_classification!r} exceeds scope for actor {self.actor_id!r} to {action_label}."
            )
        if not self._matches_assigned_scope(idea_uid=norm_idea, investigation_uid=norm_inv):
            raise ScopeAccessDeniedError(
                f"Record ({norm_idea!r}, {norm_inv!r}) is outside assigned scope for actor {self.actor_id!r} to {action_label}."
            )

    def require_create(
        self,
        *,
        entity_type: str,
        tenant_scope: str,
        access_classification: str,
        owner_only: bool = True,
        idea_uid: Optional[str] = None,
        action_label: str = "create record",
    ) -> None:
        """Explicit creation policy: prevents scoped callers from minting out-of-scope entities."""
        if not self.can_write:
            raise ScopeAccessDeniedError(
                f"Create denied for read-only actor {self.actor_id!r} attempting to {action_label}."
            )
        if owner_only and not self.is_owner:
            raise ScopeAccessDeniedError(
                f"Owner scope required to {action_label}; actor {self.actor_id!r} has role {self.actor_role!r}."
            )
        if not isinstance(tenant_scope, str) or not tenant_scope.strip() or tenant_scope != self.tenant_scope:
            raise ScopeAccessDeniedError(
                f"Tenant scope mismatch for actor {self.actor_id!r} attempting to {action_label}."
            )
        if not self.can_view_classification(access_classification):
            raise ScopeAccessDeniedError(
                f"Classification {access_classification!r} exceeds scope for actor {self.actor_id!r} to {action_label}."
            )
        ok_idea, norm_idea = _normalize_optional_uid(idea_uid)
        if not ok_idea:
            raise ScopeAccessDeniedError(
                f"Ambiguous parent idea_uid for actor {self.actor_id!r} attempting to {action_label}."
            )
        if entity_type == "idea":
            if self.assigned_idea_uids is not None or self.assigned_investigation_uids is not None:
                raise ScopeAccessDeniedError(
                    f"Assigned-scope actor {self.actor_id!r} cannot create new unassigned ideas."
                )
            return
        if entity_type == "investigation":
            if self.assigned_investigation_uids is not None:
                raise ScopeAccessDeniedError(
                    f"Investigation-pinned actor {self.actor_id!r} cannot mint new investigations outside assigned scope."
                )
            if self.assigned_idea_uids is not None:
                if norm_idea is None or norm_idea not in self.assigned_idea_uids:
                    raise ScopeAccessDeniedError(
                        f"Idea-pinned actor {self.actor_id!r} can only open investigations linked to an assigned idea."
                    )
            return
        raise ScopeAccessDeniedError(f"Unsupported creation entity_type {entity_type!r}.")


def owner_context(
    *,
    actor_id: str = "owner-sim",
    tenant_scope: str = "owner-internal",
) -> AccessContext:
    """Synthetic owner context with full local read/write access across classifications."""
    return AccessContext(
        actor_id=actor_id,
        actor_role="owner",
        tenant_scope=tenant_scope,
        allowed_classifications=frozenset({"public_safe", "internal", "restricted"}),
        can_write=True,
        synthetic_identity=True,
    )


def assistant_context(
    *,
    actor_id: str = "assistant-sim",
    tenant_scope: str = "owner-internal",
    assigned_idea_uids: Optional[set[str] | frozenset[str]] = None,
    assigned_investigation_uids: Optional[set[str] | frozenset[str]] = None,
    include_internal: bool = True,
    can_write: bool = True,
) -> AccessContext:
    """Synthetic scoped research assistant context (never permitted restricted notes or owner prose)."""
    classes = {"public_safe", "internal"} if include_internal else {"public_safe"}
    return AccessContext(
        actor_id=actor_id,
        actor_role="research_assistant",
        tenant_scope=tenant_scope,
        allowed_classifications=frozenset(classes),
        assigned_idea_uids=frozenset(assigned_idea_uids) if assigned_idea_uids is not None else None,
        assigned_investigation_uids=(
            frozenset(assigned_investigation_uids) if assigned_investigation_uids is not None else None
        ),
        can_write=can_write,
        synthetic_identity=True,
    )


def viewer_context(
    *,
    actor_id: str = "viewer-sim",
    tenant_scope: str = "owner-internal",
    allowed_classifications: frozenset[str] = frozenset({"public_safe"}),
    assigned_idea_uids: Optional[set[str] | frozenset[str]] = None,
    assigned_investigation_uids: Optional[set[str] | frozenset[str]] = None,
) -> AccessContext:
    """Synthetic read-only viewer context."""
    return AccessContext(
        actor_id=actor_id,
        actor_role="read_only_viewer",
        tenant_scope=tenant_scope,
        allowed_classifications=allowed_classifications,
        assigned_idea_uids=frozenset(assigned_idea_uids) if assigned_idea_uids is not None else None,
        assigned_investigation_uids=(
            frozenset(assigned_investigation_uids) if assigned_investigation_uids is not None else None
        ),
        can_write=False,
        synthetic_identity=True,
    )


def filter_citations_for_context(
    citations: list[dict[str, Any]],
    ctx: AccessContext,
) -> list[dict[str, Any]]:
    """Return ONLY citations permitted by ctx (zero restricted excerpt or count leakage)."""
    return [
        dict(c)
        for c in citations
        if ctx.can_view_classification(c.get("access_classification", "internal"))
    ]
