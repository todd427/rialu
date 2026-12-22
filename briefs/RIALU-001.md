# RIALU-001 — Unified records and legacy capability inventory
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 000.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Establish one record of work across the current web application and Faire. Use the accepted trust model. Deliver a capability matrix, entity model, transition specification, additive migrations and tested persistence layer.

## Work

1. Trace intended features in the existing projects, briefs, decisions, lifecycle, worklog, machine, deployment, cost and telemetry modules. Include desktop-only functions. For every capability record retain, adapt, isolate, defer or retire with rationale, owner and test. Preserve existing MCP and HTTP consumers.
2. Model stable IDs and joins for idea, investigation, contribution, project, repository, workstream, brief revision, job proposal, attempt, session, machine, resource allocation, result, decision and publication record. Link existing numeric IDs without reassigning them. Support several repositories per project and independent worktrees. Store observations and source provenance separately from owner-authored prose.
3. Define allowed transitions, terminal states and correction events. Separate scheduler claims from execution and scientific outcome. Record retry ancestry. Preserve unknown legacy values. Define cursor and idempotency behaviour, optimistic version checks, UTC timestamps and a durable event outbox.
4. Implement a versioned read model using the existing database helpers. Keep private authority simulated and separate. Supply upgrade, validation, recovery and rollback instructions for disposable SQLite fixtures.

## Acceptance

- G1. Feature map covers every registered router, existing MCP tool category and Faire feature within scope. Mark unverifiable entries explicitly.
- G2. Upgrade a representative v1 fixture twice and initialise an empty store. Verify foreign keys, old identifiers, legacy queries and equal second-pass counts. Demonstrate rollback on a copy.
- G3. Three simultaneous runs of the same project and two attempts at one brief remain distinct. Late events, duplicate deliveries, stale edits and interrupted writes do not corrupt totals.
- G4. Accept a failed experiment while the project remains open. Project closure requires its own recorded decision. Provide schema diagrams, migration tests and a reproducible fixture.
