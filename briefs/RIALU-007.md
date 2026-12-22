# RIALU-007 — Results, decisions and knowledge transfer
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 004, 005, 006.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Close the loop from execution evidence to a decision, transferable knowledge and an explicit next action. Remove the need to manually synchronise every run.

## Work

- Ingest scoped result receipts with run ID, source, revision, test evidence, expected artifacts, stopped gate, resources, uncertainty and links. Separate exit state, engineering assessment, scientific verdict, independent verification and owner disposition. Support sealed and deliberately unopened evaluation stages without reading them.
- Route discrepancies, missing results, waiting input, invalid runs and completed work to an owner queue. Group duplicate alerts. Include accessible explanations, a timeline, elapsed time and last verified evidence. Do not close a task on a commit, disconnect or provider message alone.
- Let the owner accept a negative result, request revisions, supersede, pause, create a successor or close a project with rationale. Pin the evidence reviewed. Changes create a new review. Generate a scoped handover and a proposed public summary separately.
- Send only authorised summaries through an idempotent outbox to a fake Mnemos endpoint. Track pending, delivered and failed deliveries independently of completion. Never publish to AIHI. Provide morning and historical reports with explicit review cursors, units and missing coverage.

## Acceptance

- G1. One successful execution with a failed hypothesis becomes accepted without changing the scientific verdict. A missing artifact stays unresolved. Sealed data remains untouched.
- G2. Duplicate completion and out-of-order evidence produce one current review and a traceable history. A changed report invalidates the prior approval for the new version.
- G3. Simulate Mnemos outage and recovery. No duplicate ingestion, loss of a decision, secret-bearing payload or automatic public action.
- G4. A passive dashboard read leaves the morning marker intact. Explicit acknowledgment advances it for that owner alone. Trace one project from initial question to decision and new brief.
