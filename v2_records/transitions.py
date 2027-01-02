"""
v2_records/transitions.py — Orthogonal state axes, allowed transitions,
terminal monotonicity, unknown legacy preservation, and closure invariants.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


class InvalidTransitionError(ValueError):
    """Raised when a requested state transition violates state-machine rules."""


class ClosureDecisionRequiredError(InvalidTransitionError):
    """Raised when attempting to close a project without an explicit closure decision."""


class MissingReportVerdictError(ValueError):
    """Raised when attempting to record a positive verdict without report evidence."""


# ── Orthogonal State Vocabularies ────────────────────────────────────────────

PROJECT_LIFECYCLE_STATES = frozenset({
    "idea",
    "research",
    "active",
    "development",
    "deployed",
    "live",
    "running",
    "shipped",
    "paused",
    "archived",
    "closed",
    "unknown",
})

PROJECT_LIFECYCLE_TRANSITIONS: dict[str, frozenset[str]] = {
    "idea": frozenset({"research", "active", "development", "paused", "archived", "closed"}),
    "research": frozenset({"active", "development", "deployed", "paused", "archived", "closed"}),
    "active": frozenset({"development", "deployed", "live", "running", "shipped", "paused", "archived", "closed"}),
    "development": frozenset({"research", "active", "deployed", "live", "running", "shipped", "paused", "archived", "closed"}),
    "deployed": frozenset({"development", "live", "running", "shipped", "paused", "archived", "closed"}),
    "live": frozenset({"development", "deployed", "running", "shipped", "paused", "archived", "closed"}),
    "running": frozenset({"development", "deployed", "live", "shipped", "paused", "archived", "closed"}),
    "shipped": frozenset({"development", "deployed", "live", "paused", "archived", "closed"}),
    "paused": frozenset({"research", "active", "development", "deployed", "archived", "closed"}),
    "archived": frozenset({"active", "development", "closed"}),
    "closed": frozenset({"active", "development"}),  # Reopening is explicit, never silent
    "unknown": frozenset({"idea", "research", "active", "development", "deployed", "live", "running", "shipped", "paused", "archived", "closed"}),
}

BRIEF_SCAN_STATUSES = frozenset({
    "not-started",
    "ready",
    "in-progress",
    "parked",
    "done",
    "unknown",
})

JOB_PROPOSAL_STATES = frozenset({
    "held",
    "approved_simulated",
    "queued",
    "claimed",
    "cancelled",
    "superseded",
    "rejected",
    "unknown",
})

JOB_PROPOSAL_TRANSITIONS: dict[str, frozenset[str]] = {
    "held": frozenset({"approved_simulated", "cancelled", "superseded", "rejected"}),
    "approved_simulated": frozenset({"queued", "cancelled", "superseded", "rejected"}),
    "queued": frozenset({"claimed", "cancelled", "superseded"}),
    "claimed": frozenset({"superseded", "cancelled"}),
    "cancelled": frozenset(),
    "superseded": frozenset(),
    "rejected": frozenset(),
    "unknown": frozenset({"held", "cancelled", "superseded", "rejected"}),
}

SCHEDULER_CLAIM_STATES = frozenset({
    "unclaimed",
    "claimed",
    "released",
    "expired",
    "revoked",
    "unknown",
})

SCHEDULER_CLAIM_TRANSITIONS: dict[str, frozenset[str]] = {
    "unclaimed": frozenset({"claimed", "revoked"}),
    "claimed": frozenset({"released", "expired", "revoked"}),
    "released": frozenset(),
    "expired": frozenset(),
    "revoked": frozenset(),
    "unknown": frozenset({"unclaimed", "claimed", "released", "expired", "revoked"}),
}

OBSERVED_LIVENESS_STATES = frozenset({
    "unknown",
    "starting",
    "alive",
    "idle",
    "stale",
    "exited",
    "lost",
})

EXECUTION_STATES = frozenset({
    "pending",
    "starting",
    "running",
    "finished",
    "stopped",
    "failed",
    "cancelled",
    "superseded",
    "unknown",
})

TERMINAL_EXECUTION_STATES = frozenset({
    "finished",
    "stopped",
    "failed",
    "cancelled",
    "superseded",
})

EXECUTION_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"starting", "running", "cancelled", "superseded", "failed"}),
    "starting": frozenset({"running", "finished", "stopped", "failed", "cancelled", "superseded"}),
    "running": frozenset({"finished", "stopped", "failed", "cancelled", "superseded"}),
    "finished": frozenset(),
    "stopped": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
    "superseded": frozenset(),
    "unknown": frozenset({"pending", "starting", "running", "finished", "stopped", "failed", "cancelled", "superseded"}),
}

SCIENTIFIC_VERDICTS = frozenset({
    "pending",
    "positive",
    "negative",
    "inconclusive",
    "invalid",
    "not_applicable",
    "unknown",
})

OWNER_DISPOSITIONS = frozenset({
    "pending_review",
    "accepted",
    "rejected",
    "deferred",
    "needs_followup",
    "unknown",
})

PUBLICATION_APPROVAL_STATES = frozenset({
    "not_requested",
    "draft",
    "pending_review",
    "approved",
    "published",
    "withdrawn",
    "frozen",
    "unknown",
})

PUBLICATION_TRANSITIONS: dict[str, frozenset[str]] = {
    "not_requested": frozenset({"draft", "frozen"}),
    "draft": frozenset({"pending_review", "withdrawn", "frozen"}),
    "pending_review": frozenset({"approved", "draft", "withdrawn", "frozen"}),
    "approved": frozenset({"published", "withdrawn", "frozen"}),
    "published": frozenset({"withdrawn", "frozen"}),
    "withdrawn": frozenset({"draft"}),
    "frozen": frozenset({"draft", "withdrawn"}),
    "unknown": frozenset({"not_requested", "draft", "frozen"}),
}

DECISION_REVISION_STATES = frozenset({
    "proposal",
    "approved",
    "superseded",
    "revoked",
    "disputed",
})

DECISION_IMPACT_STATES = frozenset({
    "pending_review",
    "acknowledged",
    "reconciled",
    "disputed",
    "deferred",
})


@dataclass(frozen=True)
class TransitionOutcome:
    """Result of applying a state transition guard."""

    axis: str
    previous_state: str
    next_state: str
    applied: bool
    out_of_order: bool = False
    reason: str = ""


def normalize_legacy_project_status(raw_status: Optional[str]) -> tuple[str, Optional[str]]:
    """Map a legacy projects.status value to (lifecycle_state, legacy_raw_status).

    Preserves unknown legacy values verbatim rather than guessing or coercing.
    """
    if raw_status is None:
        return "unknown", None
    cleaned = raw_status.strip().lower()
    if cleaned in PROJECT_LIFECYCLE_STATES:
        return cleaned, raw_status
    return "unknown", raw_status


def normalize_brief_status(raw_status: Optional[str]) -> tuple[str, Optional[str]]:
    """Map a legacy brief status to (scan_status, legacy_raw_status)."""
    if raw_status is None:
        return "unknown", None
    cleaned = raw_status.strip().lower()
    if cleaned in BRIEF_SCAN_STATUSES:
        return cleaned, raw_status
    return "unknown", raw_status


def validate_project_lifecycle_transition(
    current: str,
    target: str,
    *,
    closure_decision_uid: Optional[str] = None,
) -> TransitionOutcome:
    """Validate project lifecycle transition; closure requires an explicit decision UID."""
    if current not in PROJECT_LIFECYCLE_STATES:
        raise InvalidTransitionError(f"Unknown current project lifecycle state: {current!r}")
    if target not in PROJECT_LIFECYCLE_STATES:
        raise InvalidTransitionError(f"Unknown target project lifecycle state: {target!r}")
    if current == target:
        return TransitionOutcome("project_lifecycle", current, target, applied=False, reason="no-op")
    if target == "closed" and not closure_decision_uid:
        raise ClosureDecisionRequiredError(
            "Closing a project requires an explicit recorded closure_decision_uid."
        )
    allowed = PROJECT_LIFECYCLE_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Disallowed project_lifecycle transition: {current!r} -> {target!r}"
        )
    return TransitionOutcome("project_lifecycle", current, target, applied=True)


def validate_job_proposal_transition(current: str, target: str) -> TransitionOutcome:
    """Validate job proposal transition. Proposals start held and never confer authority."""
    if current not in JOB_PROPOSAL_STATES:
        raise InvalidTransitionError(f"Unknown current job_proposal_state: {current!r}")
    if target not in JOB_PROPOSAL_STATES:
        raise InvalidTransitionError(f"Unknown target job_proposal_state: {target!r}")
    if current == target:
        return TransitionOutcome("job_proposal_state", current, target, applied=False, reason="no-op")
    allowed = JOB_PROPOSAL_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Disallowed job_proposal_state transition: {current!r} -> {target!r}"
        )
    return TransitionOutcome("job_proposal_state", current, target, applied=True)


def validate_scheduler_claim_transition(current: str, target: str) -> TransitionOutcome:
    """Validate scheduler claim transition independently of execution_state."""
    if current not in SCHEDULER_CLAIM_STATES:
        raise InvalidTransitionError(f"Unknown current scheduler_claim_state: {current!r}")
    if target not in SCHEDULER_CLAIM_STATES:
        raise InvalidTransitionError(f"Unknown target scheduler_claim_state: {target!r}")
    if current == target:
        return TransitionOutcome("scheduler_claim_state", current, target, applied=False, reason="no-op")
    allowed = SCHEDULER_CLAIM_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Disallowed scheduler_claim_state transition: {current!r} -> {target!r}"
        )
    return TransitionOutcome("scheduler_claim_state", current, target, applied=True)


def evaluate_execution_transition(
    current: str,
    target: str,
    *,
    allow_late_ignore: bool = True,
) -> TransitionOutcome:
    """Evaluate execution_state transition with strict terminal monotonicity.

    Terminal states (finished, stopped, failed, cancelled, superseded) are
    immutable. When allow_late_ignore=True, a late non-terminal event such as
    'starting' or 'running' arriving after a terminal state returns
    applied=False, out_of_order=True so the caller records the event in
    v2_events without reopening the run. Attempts to overwrite one terminal
    state with a different terminal state always raise InvalidTransitionError.
    """
    if current not in EXECUTION_STATES:
        raise InvalidTransitionError(f"Unknown current execution_state: {current!r}")
    if target not in EXECUTION_STATES:
        raise InvalidTransitionError(f"Unknown target execution_state: {target!r}")

    if current == target:
        return TransitionOutcome("execution_state", current, current, applied=False, reason="no-op")

    if current in TERMINAL_EXECUTION_STATES:
        if allow_late_ignore and target in {"pending", "starting", "running"}:
            return TransitionOutcome(
                axis="execution_state",
                previous_state=current,
                next_state=current,
                applied=False,
                out_of_order=True,
                reason=f"late '{target}' event ignored; terminal state '{current}' is immutable",
            )
        raise InvalidTransitionError(
            f"Terminal execution_state {current!r} is immutable and cannot transition to {target!r}"
        )

    allowed = EXECUTION_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Disallowed execution_state transition: {current!r} -> {target!r}"
        )
    return TransitionOutcome("execution_state", current, target, applied=True)


def validate_scientific_verdict(verdict: str, *, report_present: bool) -> str:
    """Validate scientific verdict; a missing report never becomes 'positive'."""
    if verdict not in SCIENTIFIC_VERDICTS:
        raise ValueError(f"Unknown scientific_verdict: {verdict!r}")
    if verdict == "positive" and not report_present:
        raise MissingReportVerdictError(
            "A missing report cannot be recorded as a positive scientific verdict."
        )
    return verdict


def validate_owner_disposition(disposition: str) -> str:
    """Validate owner disposition without mutating scientific_verdict or project lifecycle."""
    if disposition not in OWNER_DISPOSITIONS:
        raise ValueError(f"Unknown owner_disposition: {disposition!r}")
    return disposition


def validate_publication_transition(
    current: str,
    target: str,
    *,
    approval_ref: Optional[str] = None,
) -> TransitionOutcome:
    """Validate publication state; approving or publishing requires explicit approval_ref."""
    if current not in PUBLICATION_APPROVAL_STATES:
        raise InvalidTransitionError(f"Unknown current publication_approval: {current!r}")
    if target not in PUBLICATION_APPROVAL_STATES:
        raise InvalidTransitionError(f"Unknown target publication_approval: {target!r}")
    if current == target:
        return TransitionOutcome("publication_approval", current, target, applied=False, reason="no-op")
    if target in {"approved", "published"} and not approval_ref:
        raise InvalidTransitionError(
            f"Publication transition to {target!r} requires an explicit approval_ref."
        )
    allowed = PUBLICATION_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidTransitionError(
            f"Disallowed publication_approval transition: {current!r} -> {target!r}"
        )
    return TransitionOutcome("publication_approval", current, target, applied=True)
