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
        if self.actor_role == "read_only_viewer" and self.can_write:
            raise IdeasValidationError("read_only_viewer cannot have can_write=True.")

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
        level = validate_classification(classification)
        return level in self.allowed_classifications

    def can_access_record(
        self,
        *,
        tenant_scope: str,
        access_classification: str,
        idea_uid: Optional[str] = None,
        investigation_uid: Optional[str] = None,
    ) -> bool:
        """Fail-closed visibility predicate for reads, search, recall, counts, and exports."""
        if tenant_scope != self.tenant_scope:
            return False
        if not self.can_view_classification(access_classification):
            return False
        if self.assigned_idea_uids is not None and idea_uid is not None:
            if idea_uid not in self.assigned_idea_uids:
                return False
        if self.assigned_investigation_uids is not None and investigation_uid is not None:
            if investigation_uid not in self.assigned_investigation_uids:
                return False
        # When caller is pinned to specific investigations only, disallow unassigned idea-only rows
        if (
            self.assigned_investigation_uids is not None
            and investigation_uid is None
            and self.assigned_idea_uids is None
        ):
            return False
        return True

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
        if not self.can_write:
            raise ScopeAccessDeniedError(
                f"Write denied for read-only actor {self.actor_id!r} attempting to {action_label}."
            )
        if owner_only and not self.is_owner:
            raise ScopeAccessDeniedError(
                f"Owner scope required to {action_label}; actor {self.actor_id!r} has role {self.actor_role!r}."
            )
        if tenant_scope != self.tenant_scope:
            raise ScopeAccessDeniedError(
                f"Tenant scope mismatch for actor {self.actor_id!r} attempting to {action_label}."
            )
        if not self.can_view_classification(access_classification):
            raise ScopeAccessDeniedError(
                f"Classification {access_classification!r} exceeds scope for actor {self.actor_id!r} to {action_label}."
            )
        if self.assigned_idea_uids is not None and idea_uid is not None:
            if idea_uid not in self.assigned_idea_uids:
                raise ScopeAccessDeniedError(
                    f"Idea {idea_uid!r} is outside assigned scope for actor {self.actor_id!r}."
                )
        if self.assigned_investigation_uids is not None and investigation_uid is not None:
            if investigation_uid not in self.assigned_investigation_uids:
                raise ScopeAccessDeniedError(
                    f"Investigation {investigation_uid!r} is outside assigned scope for actor {self.actor_id!r}."
                )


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
