# RIALU-008 — Timire queue and private fleet controls
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 000, 005, 006, 007.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Expose Timire through the Rialú Queue while retaining a separate private executor. An operator must be able to contain an incident from any authenticated, authorised Féith device, particularly a travelling laptop.

## Work

1. Document the versioned Timire integration boundary. Model held proposals, dependency order, machine holds, resource reservations, budget, cancellation, acceptance conditions and explicit retries. Distinguish existing recorded briefs from executable jobs. Do not equate release with execution. Build a local simulator and adapter contract in this repository. Do not modify the scheduler repository or operate the fleet.
2. Require an independently confirmed, expiring, single-use grant for an exact job. Recheck at claim and immediately before launch against current identity, revocation, capacity, worktree and policy. Bind tool, version, approved revision, machine, limits and allowed effects. No arbitrary shell content from hosted proposals. A crash after an ambiguous acknowledgement must reconcile first. Never auto-replay an uncertain dispatch.
3. Define authenticated private operation from two or more distinct enrolled devices without the hosted UI. Provide independent per-worker emergency requests when the scheduler is down. Include suspend dispatch, hold worker, stop a named attempt, revoke agent/provider or lost device, freeze publication, isolate, lockdown and separately approved recovery. Explain enforcement point and limitations for each. Show requested, delivered, acknowledged, denied, expired and unreachable per target. Never report success based solely on sending.
4. Persist restrictive state across restart. Quarantine disconnected agents on return before accepting new work. Deny new work on stale authorisation. Distinguish accidental loss of contact from an explicit stop. Limit stop to owned processes. Keep private verification and recovery independent of any single fleet computer. Distinguish channels already established from those requiring reauthentication.
5. Produce a reconciliation and recovery runbook covering coordinator, DNS, uplink, vault, hosted copy, scheduler and worker loss. Mark simulations and later live qualifications separately. No production policy or credential changes.

## Acceptance

- G1. A provider and hosted administrator can propose work but cannot authorise it. Replay, expiry, altered budgets and duplicate claim races yield zero additional launches. Unknown capability fails closed.
- G2. Exercise a held machine, busy resource, multiple compatible jobs, failed dependency, stale lease and ambiguous acknowledgement. Show resource limits and decision history.
- G3. In a disconnected fixture, both owner devices can contact reachable workers with the hosted service and scheduler absent. Record unreachable targets honestly. Reconnect under lockdown and verify no new work until explicit restoration.
- G4. Demonstrate revoking the travelling device from a second device. Verify denial on stale credentials, per-action checks and independent receipts. Test publication freeze against a mock publisher. No release without separate live evidence.
