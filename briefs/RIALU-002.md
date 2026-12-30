# RIALU-002 — Ideas and research investigations
**Status:** ready

Registered 22 December 2026 on `dev/v2.0`. Prerequisite 001 satisfied for bounded non-privileged development by Wave 6 owner disposition. Wave 7 release below controls any broader original wording.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Support serious investigation before a project or repository exists. Deliver working persistence, scoped service methods and a keyboard-operable minimal workflow that can be integrated into the unified UI.

## Work

- Capture a one-sentence idea with optional working title, provenance, links, tags and priority. Allow direct investigation, incubation, reopening and reasoned closure without code or compute.
- Provide an investigation notebook for the question, context, prior attempts, literature and citations, competition, feasibility, costs, risks, alternatives, falsification criteria and smallest informative experiment. Include an optional commercial assessment. Distinguish missing evidence, hypothesis, observation and judgement.
- Suggest related records using authorised local sources. Show why a match appears. Use synthetic connectors until assigned. Never merge by name alone. Store source reference, author or provider, time, permitted excerpt and access classification for each contribution. Preserve contradictory claims and revisions.
- Present an owner decision with create, extend existing, investigate further, defer or abandon. Persist rationale and the specific evidence reviewed. Make deferred items retrievable by date or tag. Link an accepted investigation to subsequent project preparation without starting work.

## Acceptance

- G1. Capture and retrieve an idea without a project, repository, machine, deadline or model account.
- G2. Two contributors disagree with citations. A revision preserves both originals and a missing source remains visible.
- G3. Exercise all five decisions, including reopening and extension of an existing project. No path provisions infrastructure.
- G4. A scoped search and export exclude restricted notes. Keyboard and screen-reader labels identify every choice. Include an end-to-end fixture from one sentence to a reasoned decision.

## Wave 7 — explicit bounded implementation release (2026-12-30)

**Host:** Poppy. **Execution branch:** dev/v2.0-rialu-002. **Worktree:** /home/Projects/rialu-wt-002.
**Controlling owner receipt:** docs/v2/owner-disposition-wave6-2026-12-30.md.

### G0 — Preflight
Start isolated CPU-only worktree at the exact owner-supplied registration SHA on dev/v2.0-wave7-spec, then merge --no-ff 8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b (origin/integration/rialu-w5-integration-001, tested 8b9fc59c4e8dfecc254e9e7e46a498cf1187beff tree 206978abfeb9779adbfe43b459611369b1b4532a). Verify report-only delta, ancestry, zero R3/R4 ancestry, clean sibling worktrees, headroom and 602/602 baseline with RIALU_TEST=1 TZ=UTC and disposable DB. Record exact dependencies and count hypothesis before implementation. Read docs/rialu-prd-v2.md and reports/v2/RIALU-W5-INTEGRATION-001/readiness-matrix.md. Retain all six migration checksums, v1-only default 23 tables (explicit disposable opt-in 51), 87 HTTP/5 WS/7 MCP inherited paths, inert DEC-001, held proposals, no runtime policy imports. All shared persistence v2_records/, db.py, main.py, slugs.py, routers/, static/, agent/, cli/, mcp_server.py, ws_hub.py, faire_hub.py, poller.py, tools/v2_policy/ and contracts protected. If an additive schema or shared helper is required, report proposed coordinated migration and BLOCKED/PARTIAL rather than editing shared files or inventing a competing persistent authority. Do not exercise external slug rename/backfill after rename except existing synthetic regression; DEF-W5-BACKFILL-01 remains a separate blocker. No network except Git fetch/push, no live data, credentials, provisioning, dispatch, controls, live adapter calls, router mounts, main merge or deployment. Run full unfiltered suite plus relevant separately invoked frozen probes (2 W3 authority, 20 R2 review, 11 cost, 1 backfill red expected; unchanged, not counted as green); report counts, distinguish genuine failures, no dropped assertions. Verify exclusive path diff, public hygiene, tested SHA/tree, report-only delta, commands, limitations, rollback, scoped handoff, gate results and verdict. Mark done only if bounded work passed; broader original obligations explicitly deferred, not claimed. Push execution branch only, verify origin, stop for owner review.

### G1–G2 — Idea, investigation and contributions
Build v2_ideas/ as working scoped local service over existing repository helpers and disposable SQLite. Capture title optional, plain idea, tags, priority, provenance, independent investigation question, structured notebook domains from original brief. Preserve revisions and competing claims; separate observation, judgement, hypotheses, missing evidence and owner prose, citations with source/time/provider/classification, no fabricated citations or title-only identity matching. Synthetic fixture-only related-record recall, explicit ranking rationale, scoped results, no external recall. Persist and reload after connection reopen. Validate malformed input and idempotent retry, rollback and concurrency where relevant, enforce access on reads/writes/search/export including counts and snippets (synthetic scoped identity only; no real authentication claim).

### G3 — Decision proposals only
Implement all five named choices, rationale and cited evidence IDs/versions, defer by date/tag, reopen/extend history without rewriting previous decisions. Use existing DEC-001 seam state='proposal' only; never approved/revoked (even when recording owner's draft choice), no implicit new projects/repos/jobs or capability. Separate proposal from owner disposition; show UI status as proposal. Use existing records or fixture-owned references to future preparation; no schema edits. Prove each prohibited side effect absent and denied scope cannot mutate data. 

### G4 — Local accessible workflow
Build actual usable unmounted local demo (keyboard-operable semantic HTML or equivalent standalone harness under v2_ideas/, no existing router or shared UI mount) with idea capture, notebook/contribution comparison, scoped recall, decision proposal and revisit. No network; plain synthetic fixtures. Visible focus, meaningful labels, reading order, error feedback, large-text/reflow, contrast and status words. Use product Dark/Light/Paper/Contrast/System palette direction where feasible without creating shared styling; label any untested manual AT/AAA aspects, do not claim compliance by automated checks alone. End-to-end example from one sentence to reasoned decision proposal, contradictory evidence retained, restricted notes/canary withheld, reopen persisted. Provide launch/run instructions for disposable demo, screenshot only synthetic if safe. G5 final qualification/report per G0 contract.
**Exclusive writes:** v2_ideas/, tests/v2/test_rialu_002_*.py, reports/v2/RIALU-002/, this brief status. No shared mounts or actual owner approval, project creation, external sources. Original G3 refers to proposals, not privileged execution. Live recall, real private authorization and unified UI integration deferred.
