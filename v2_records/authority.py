"""
v2_records/authority.py — Explicitly inert, fail-closed simulated private authority seam.

Per the RIALU-001 2026-12-30 owner-approved amendment:
- Zero dependency on unfinished RIALU-000-R2 implementation details (does NOT
  import tools/v2_policy/).
- Default adapter is inert and fail-closed: it denies all privileged approvals,
  revocations, and dispatch claims.
- A held job proposal or hosted signal NEVER confers execution or approval authority.
- Test-only simulated receipts allow exercising storage seams (e.g. DEC-001
  approved/revoked revision storage and closure decisions) in disposable SQLite
  fixtures without implying live or accepted authority.
- Contract parity with accepted RIALU-000-R2 is a separate mandatory gate before
  any privileged release.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

NON_AUTHORITY_SIGNALS = frozenset({
    "hosted_credential",
    "hosted_session",
    "provider_account",
    "network_membership",
    "repository_write",
    "queue_entry",
    "held_job_proposal",
    "machine_heartbeat",
})


class SimulatedAuthorityDeniedError(PermissionError):
    """Raised whenever a privileged mutation lacks a valid simulated authority check."""


@dataclass(frozen=True)
class SimulatedAuthorityReceipt:
    """Explicitly non-production simulated receipt for offline storage seam tests."""

    receipt_id: str
    approver_id: str
    authority_scope: str
    action: str
    subject_ref: str
    source_signal: str = "simulated_private_verifier"
    simulated: bool = True


class InertPrivateAuthority:
    """Default fail-closed adapter: denies every privileged action."""

    mode: str = "simulated_inert"
    privileged_authority_active: bool = False

    def verify(
        self,
        *,
        action: str,
        subject_ref: str,
        receipt: Optional[SimulatedAuthorityReceipt] = None,
    ) -> None:
        raise SimulatedAuthorityDeniedError(
            f"Inert private authority seam is fail-closed: action={action!r} "
            f"on {subject_ref!r} denied (no live or accepted authority active)."
        )


class SimulatedPrivateAuthority:
    """Explicit opt-in test-only adapter for disposable SQLite storage seam tests.

    Still fail-closed: denies missing receipts, non-simulated claims, hosted or
    held-job non-authority signals, action mismatches, and subject mismatches.
    """

    mode: str = "simulated_test_only"
    privileged_authority_active: bool = False

    def __init__(self, *, allowed_approvers: frozenset[str] = frozenset({"owner-sim"})) -> None:
        self._allowed_approvers = allowed_approvers

    def verify(
        self,
        *,
        action: str,
        subject_ref: str,
        receipt: Optional[SimulatedAuthorityReceipt] = None,
    ) -> SimulatedAuthorityReceipt:
        if receipt is None:
            raise SimulatedAuthorityDeniedError(
                f"Simulated private authority requires an explicit receipt for {action!r}."
            )
        if not receipt.simulated:
            raise SimulatedAuthorityDeniedError(
                "Production/live authority receipts are not accepted by RIALU-001 simulated seam."
            )
        if receipt.source_signal in NON_AUTHORITY_SIGNALS:
            raise SimulatedAuthorityDeniedError(
                f"Non-authority signal {receipt.source_signal!r} cannot confer authority."
            )
        if receipt.source_signal != "simulated_private_verifier":
            raise SimulatedAuthorityDeniedError(
                f"Unrecognised simulated authority signal {receipt.source_signal!r}."
            )
        if receipt.approver_id not in self._allowed_approvers:
            raise SimulatedAuthorityDeniedError(
                f"Approver {receipt.approver_id!r} is not authorised in simulated seam."
            )
        if receipt.action != action:
            raise SimulatedAuthorityDeniedError(
                f"Receipt action {receipt.action!r} does not match requested {action!r}."
            )
        if receipt.subject_ref != subject_ref:
            raise SimulatedAuthorityDeniedError(
                f"Receipt subject {receipt.subject_ref!r} does not match {subject_ref!r}."
            )
        if not receipt.authority_scope or not receipt.receipt_id:
            raise SimulatedAuthorityDeniedError(
                "Simulated receipt must carry non-empty receipt_id and authority_scope."
            )
        return receipt


DEFAULT_INERT_AUTHORITY = InertPrivateAuthority()
