# RIALU-W12-INTEGRATION-001 — Canonical operations composition

**Status:** ready  
**Date:** 2027-01-02  
**Host:** Poppy  
**Branch:** integration/rialu-w12-integration-001  
**Worktree:** /home/Projects/rialu-wt-w12-integration-001  
**Authority:** offline integration preparation only

## G0 — Pin and compose
Read Wave 12 spec, merge exact W9, OPS, CODER and UX-002 report tips in isolated worktree from registration. Record ancestry, conflicts, expected test accounting. Resolve only bounded integration conflicts; never silently drop assertions or runtime functions. R5 read-only as offline contract context unless specifically accepted and separately released for merge; no authority runtime mounting. No shared v1 startup change, six migration checksums, storage and inherited HTTP/WS/MCP surface preserved. Pin exact implementation and evidence. Provisional candidate only, not owner acceptance.

## G1 — One composition
Serve exact UX-002 static assets over actual OPS ledger interface and fake CODER adapters via explicit offline transport. No duplicate transient JSON operational store or competing authority model. Adapt conformance vectors, version response schemas, request identity, scope, revision, errors and receipt links; A1–A3 as specified. Validate backend against real fake executor events (no vendor binary). Simulated execution stays in isolated fixture, actual intent statuses held; no actual authority invoked. Explicitly document UI deltas owned by Tulip, and adapter seam consumed by Iris; avoid editing ux/ or v2_coder_preview/ except stop/report if unavoidable. All new composition code in v2_ops_integration/, permitted backend-specific fixes v2_ops_preview/.

## G2 — Prove end-to-end as bounded candidate
Real browser against disposable server: decide, reopen, defer, follow-on, stage work, choose machine/coder, simulated auth required/verified/expiry, exact native identity resume/refusal, handoff, fake event, no cross-scope data, stale CAS conflict, retry across process restart, linked atomic rollback; verify UI status corresponds to receipt. If UX-002 incompatible, freeze failing interface probes, report gap instead of silently implementing second UI. Full unfiltered tests, historical reds explicitly separated, preservation checks, port-safe launcher and tunnel. Record which flows actually exercised.

## G3 — Publish
Report in reports/v2/RIALU-W12-INTEGRATION-001/, tests/w12_integration/, exact pinned source and report tip; matrix of remaining cross-track integration and live gate dependencies. Ready for final merge review, not live operations.

## Common preflight and stop rule
Follow docs/v2/wave12-execution.md. CPU-only (CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1, unset RIALU_DB/RIALU_DEMO_DB/RIALU_WORKSPACE_DB); disposable data, no production nor real credential/dispatch/auth. Preserve all sibling worktrees. Pin exact tested commit/tree and report, full raw tests (separate historical red diagnostics, don't hide). Commit/push assigned branch, verify remote full SHA; update only own brief done if actual gates pass, stop for owner. No merge to main, deployment, external write, real provider invocation or authorization.