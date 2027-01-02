# RIALU-006-UX-003 — Command console and System parity

**Status:** ready  
**Date:** 2027-01-02  
**Host:** Tulip  
**Branch:** research/rialu-006-ux-003  
**Worktree:** /home/Projects/rialu-wt-006-ux-003

## G0 — Audit real baseline
Merge exact UX-002 tip from registration. Inspect main 8ca353fc, all eight tabs, static/index.html and term.html, 19 mounted router modules, background pollers, inventory and accepted AUDIT-001. Produce capability-to-destination matrix for every current operator flow and status, read vs consequential actions. Reuse existing view/data contracts where possible; preserve v1 unchanged. Mark deliberate deferrals and authority gates, not missing functions as retired. Read OPS/CODER pins; no cross-merge.

## G1 — Owner design
Two primary modes only: Command console default (action queue, active/ready/all work, programme/project dropdown, search, prominent per-row review/resolve/start/resume/check, global Start work and Incoming); System (work log, portfolio, detailed fleet, infrastructure deployments, Sentinel, Budget & APIs, Mnemos, MCP). No Fónamh/customer release administration. Preserve useful historic data and actual functions: project CRUD/adoption/milestones/graphs/exports, work log manual+Git LOC graph and export, telemetry/tmux/terminal/session/repo status, deployment monitoring/history, threat/status/blocklist, finance/usage registry, memory composition/search, MCP inventory/check. Preserve existing permission checks and hold consequential preview control. Work log and graph must not be discarded. Prototype must not imply real telemetry; fixtures labelled. MCP manifest-driven plus alias/health reconciliation, not fixed six, consumer contract from Iris. No invented health or status.

## G2 — Presentation integration
Frontend targets OPS shared interface, not private JSON store. Shared conformance error/receipt/identity conventions from spec; use stub bridge only for isolated browser tests, not new competing backend. Support unknown/partial coverage, immutable status/result and owner decision distinction. Session exact binding; held native MCode. Authentication provider-owned/Taisce references only, no codes/secrets. Preserve five persistent palettes, keyboard/focus, 44px target and 320px narrow reflow; real owner timing not claimed. Source provenance explicit. Launch/discovery/rollback proposals held. Maintain UX-002 path ux/rialu-006-ops/, browser tests tests/ux_006_ops/ plus additive scoped fixtures. Poppy owns ledger, Iris adapters; no changes there.

## G3 — Qualification
Browser walkthrough all eight System categories, key command action workflows, screen widths 1000/1280/1440/320, actual contrast and keyboard checks, screenshot evidence. Every parity matrix row preserved, substituted by approved adapter, or explicitly held/gap with reason. No placeholder page counted as parity. Report human/AT gaps and exact test/branch provenance in reports/v2/RIALU-006-UX-003/. Provide owner 5-min walkthrough, not claim full 006 acceptance.

## Common preflight and stop rule
Follow docs/v2/wave12-execution.md. CPU-only (CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1, unset RIALU_DB/RIALU_DEMO_DB/RIALU_WORKSPACE_DB); disposable data, no production nor real credential/dispatch/auth. Preserve all sibling worktrees. Pin exact tested commit/tree and report, full raw tests (separate historical red diagnostics, don't hide). Commit/push assigned branch, verify remote full SHA; update only own brief done if actual gates pass, stop for owner. No merge to main, deployment, external write, real provider invocation or authorization.