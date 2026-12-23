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

### P06a — Intelligent workload placement

Use [Timire PRD §11 at registration](https://github.com/todd427/timire/blob/2cee19fcaa45b3bfb99b5e7002542e90b86163cd/PRD.md#11-intelligent-workload-placement-p06a) as the placement contract. Timire owns eligibility, ranking, reservations and execution. Implement the contract with offline fixtures and a local simulator here. Hosted Rialú may display or propose work only.

- Capture the job revision, exact pin or allowed pool, duration bound, dependencies, CPU core count and class, RAM, scratch, GPU count and VRAM per device, data and software needs, and protocol restrictions. Protect active runs, exclusive benchmarks, frozen assignments, interactive and service reserves and future bookings through setup, execution and cleanup. No preemption or silent migration.
- Exclude incompatible, held, unavailable or insufficiently observed targets before ranking. Deduct manual use, unconsumed reservations and safety margins once. Compare the CPU package and each required GPU with its policy ceiling over a recent window. Require sufficient margins, no recent throttling and sustained recovery. Unknown required evidence defers that candidate. A low load or P04a finding cannot clear a commitment.
- Show a scoped decision ID, job and policy revisions, reservation revision, observation watermark, expiry, reasons and measurements in Queue and read-only MCP. Rank eligible options by minimum thermal margin above required headroom, then minimum proportional resource slack, then stable machine and device IDs. If none qualify, show DEFERRED with the next review trigger. Preserve the held proposal and exact pin.
- Recheck against current worker evidence and authoritative commitments at atomic claim and immediately before launch. Bind approval to the exact target and devices. A conflict or stale decision prevents launch. Any change of target or scope requires independent fresh approval. Reconcile uncertain dispatch before releasing resources.

## Acceptance

- G1. A provider and hosted administrator can propose work but cannot authorise it. Replay, expiry, altered budgets and duplicate claim races yield zero additional launches. Unknown capability fails closed.
- G2. Exercise a held machine, busy resource, multiple compatible jobs, failed dependency, stale lease and ambiguous acknowledgement. Show resource limits and decision history.
- G3. In a disconnected fixture, both owner devices can contact reachable workers with the hosted service and scheduler absent. Record unreachable targets honestly. Reconnect under lockdown and verify no new work until explicit restoration.
- G4. Demonstrate revoking the travelling device from a second device. Verify denial on stale credentials, per-action checks and independent receipts. Test publication freeze against a mock publisher. No release without separate live evidence.
- G5. Replay Timire §11 fixtures with synthetic time. Check identical ranks, exclusions and deferrals, per-device VRAM, host pins, ongoing manual work, overlapping bookings, thermal recovery and stale inputs. Prefer the worker with greater thermal margin above the requirement when both are eligible and other constraints are equal.
- G6. Race two claims, then separately inject a new booking, a thermal excursion and revoked approval before launch. Verify at most one matching claim, no invalid launches and no changes to running experiments.
