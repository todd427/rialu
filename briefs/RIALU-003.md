# RIALU-003 — Project creation and repository workflow
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 002.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Turn an approved investigation or a direct request into a traceable project. Keep the decision to run a task separate.

## Work

1. Offer New project, Import repository and Extend existing. Preview owner, name, slug, visibility, programme, source investigation, repository choice, objectives, initial phase and optional brief. Default new repositories to private. Detect aliases, archived projects, destination conflicts and linked repositories before proposing writes.
2. Specify an allowlisted Git connector contract with an offline test double. Stage an owner-readable plan showing exact target, visibility and files. Prepare README, agent-neutral guidance, specification, research references, decision log and first brief with tests, limits, branch and review expectations. Derive provider-specific instructions from one source. Preserve existing files on import.
3. Use a request ID and durable checkpoints for registration, provision, initial commit, remote verification and linking. On a timeout reconcile ownership and provenance before retrying. Never auto-delete repositories or overwrite a conflicting branch. Provide a resume action and a manual resolution path.
4. Expose both UI and API paths through the same authorisation and validation layer. Leave the first job held and unassigned unless explicitly specified. No live provisioning in acceptance.

## Acceptance

- G1. Exercise direct creation and investigation conversion. Confirm one consistent linked record and verified revision on the fake remote.
- G2. Simulate a crash after each checkpoint, retry with the same ID and prove zero duplicate projects, repos or initial commits.
- G3. Import preserves history and files. Extension creates no new project. Conflicting ownership or visibility halts writes.
- G4. An unapproved proposal or an assistant turning private into public cannot provision, publish or dispatch. Supply test fixtures and a recovery runbook.
