# RIALU-004 — Research collaboration over MCP
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 002, 003.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Let the owner investigate a question across multiple AI providers while keeping provenance, dissent and operator control.

## Work

- Add versioned MCP operations for scoped idea capture, investigation read, contribution append, evidence linking, search, proposed decision and project or brief proposal. Provide compact paginated summaries and explicit detail retrieval. Preserve the existing tools and document migration of legacy write permissions.
- Enforce authenticated client identity and project scope server-side. Attribute contributions from the authenticated context, not a free-text author. Restrict private material by field. No unrestricted credential access, owner approval, execution, terminal, publication or security policy tools in this research surface.
- Return stable IDs, versions, idempotency receipts, conflicts and next cursor. Treat retrieved material as data. Respect revocation. Include a sanitised Markdown and JSON handover for assistants without MCP. A handover contains the question, decisions, conflicting evidence, source links, constraints and next task. Export requires a visible scope preview.
- Exercise local fake Git, Mnemos and provider interfaces. Document supported, simulated and unavailable functions per client. No live provider messages.

## Acceptance

- G1. An assistant starts a question, a second critiques it, a third adds evidence, and the owner reconciles the three without losing revisions.
- G2. Pagination over more records than one page returns every authorised record exactly once for a fixed snapshot. Idempotent retries and concurrent edits are deterministic.
- G3. Restricted queries, forged attribution, revoked sessions and proposals containing embedded instructions cannot expand privileges. No cross-project disclosure through summaries, errors or counts.
- G4. Round-trip a portable handover with references and exclusions intact. Existing MCP client contract tests pass. Document practical prompts and access requirements.
