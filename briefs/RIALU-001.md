# RIALU-001 — Unified records and legacy capability inventory
**Status:** ready

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — owner-approved provisional Stage B development baseline, BUILD-001 handoff, and accepted AUDIT-001. Explicit bounded waiver dated 2026-12-30 permits simulated private seam and additive persistence while 000-R2 runs; no privileged enforcement or accepted authority dependency is implied.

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


## Owner-approved execution amendment (2026-12-30)
Read [wave 3 execution contract](../docs/v2/wave3-execution.md), [owner disposition](../docs/v2/owner-disposition-build-001-2026-12-30.md), and the pinned BUILD-001 G3 handoff in reports/v2/RIALU-BUILD-001/. G1–G4 and common PRD acceptance requirements remain mandatory. Use canonical shared baseline integration/rialu-v2-baseline-w3, not an independently reconstructed moving branch; pin its verified commit receipt before execution.

- G1: accept AUDIT-001 ba00f941 as source/offline inventory and verify delta from fd6522ad; reconcile every router, legacy table, MCP category, Faire/Timire entry, including explicitly unverified features. Preserve legacy interfaces and all 23 active v1 tables. Document deploy_history zero-writer status and stable linking only; COST-001 owns eventual poller write path.
- G2: add transactional versioned migration ledger (version, checksum, applied UTC, explicit rollback provenance), v2-prefixed tables and opaque stable identifiers; preserve all legacy IDs, rows, unknowns, old slugs and existing HTTP/MCP behavior. Adopt unified slugs.py helper and dated project_slug_history resolution, without activating external rename UX, changing existing slug semantics or renaming repositories. Test collision/reuse/ambiguity, no silent reassignment, idempotent backfill and rollback on a copied fixture, unchanged legacy schema/row counts/query outputs, FK checks and failed/interrupted migrations.
- G3: explicit programme/project/repository/worktree/brief revision/job proposal/run/attempt/session/machine/allocation/result/decision/publication identities; independent state axes, source evidence, event/correction ledger, immutable IDs, retries, UTC occurrence/ingestion, deterministic pagination, compare-and-swap, duplicate vs conflicting replay and atomic outbox; independently test concurrent distinct runs, delayed/out-of-order events, terminal immutability and transaction rollback. Never let a held job confer authority.
- G4: accept a negative scientific outcome without closing its project, and model separate closure decision. Establish DEC-001 W0/storage half W1 only: stable scoped typed key/value/unit, immutable revisions, supersession/effective and recorded UTC, unknown effective date, compare-and-swap/idempotency and impact ledger seam. No competing authority, no approval workflow, no production funding seed, no live data. Full deterministic resolver and approval workflow remain 007; scoped read 004, UI 006/007. No dependency on unfinished R2 implementation details; simulated adapter is explicitly inert/fail-closed. Reconcile contract parity after R2 acceptance before any privileged release.
- Exclusive paths: db.py additive migrations, slugs.py, v2_records/, docs/v2/data-model.md, tests/test_db.py, tests/v2/test_rialu_001_*.py, reports/v2/RIALU-001/, this brief status. Do not edit tools/v2_policy/, authority contracts, original tests/v2 policy files, routers, agent, poller, static, mcp_server, Timire, other briefs. No runtime application wiring; testing disposable SQLite only. Record tests and exact migration checksums, rollback, changed paths, full unfiltered baseline regression, coverage and unresolved items. No production migration/merge/deployment. Push branch dev/v2.0-rialu-001, verify and stop.
