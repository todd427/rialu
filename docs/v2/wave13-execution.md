# Wave 13 — converge Rialú and independently qualify Fónamh

**Date:** 2027-01-02. Owner agreed to Wave 12 assessment and the five parallel follow-ons. Internal Rialú completion first; Fónamh remains independent. No live authority granted.

## Dispositions
- W12 integration ACCEPTED_BOUNDED_FOUNDATION (851 applicable unique green; 809 pytest excluding two UX suites; raw unfiltered collection collision). Not final release.
- UX-003 ACCEPTED_UI_CANDIDATE for integration (505/505 separately run; 20 browser screenshots); owner usability/AT pending. Actual UI must be wired to one canonical ledger, not standalone stub.
- PORTFOLIO-001 ACCEPTED_BOUNDED_ADAPTERS (500/500, 95% scoped coverage; no actual portfolio import or live data). Adopt Iris's evidence-based MCP model: 14 logical servers, 15 evidenced deployments including Ainm trial, 6 old entries, 8 missing; ainm-ay trial and ainm3 unevidenced, not conflated.
- CODER-002 ACCEPTED_REVIEW_EVIDENCE, implementation REVISION_REQUIRED (516 raw green; 24 frozen RED probes across 11 findings, 3 high, 7 medium, 1 low). Do not infer safety from engineering passes.
- FONAMH-001 ACCEPTED_BOUNDED_PROTOTYPE subject to owner design trial, no real production authority. Separate repo 89086b1fc2777e6f0a4971a1c7e21fec32efdde6, 11/11 plus browser checks; closeout status and tested provenance deficient.

## Exact inputs
- Wave 12 registration: a16c8267f136d8531f6ec63bb149ac4e01a37402
- W12 composition report: 1be7cec24ee45deec966194b55c534f53c6d5fe5 (tested c91824a0d9dcbfb7068138a1f86953a855c4daed, tree 15ad8e156cfdfe7d68f1a239ba29fb71ce56a911)
- UX-003 report: 25bfc1ca37d602f1c38b4e40c12ce5990debf092 (tested 42785e1f239f8927d78870563ccf3a96ab7f20a0, tree 50cf4d7fb551ca201c73c5bf77455c96623cebfa)
- PORTFOLIO-001 report: d972a6e424e11ef54d843c31b67c12c4890881f5 (tested dc980432f9098858b0b0f09c9a2d2594a300f275, tree 7b9f0d4804142bef0225d380eb8f0c4c7bd47ead)
- CODER-002 independent review: b38269d6db4571f0b457f7196728d1ef5c0fd8d1 (tested b56424eb5d5a86f4f119b0bfa07e0c641ac164ac, tree c0692a1da7f9cf56cfb9348c637341a6c3f4cdad)
- OPS-001 report db732d0c9b36adbe8906fa9f56bde5ce9cf28b64; CODER-001 report 6246caf95f7987c25b7c24ea2aafbc0779e456f7.
- W9 report 434be95f833526407f2ec0fe7a8ddd10cf254e94; R5 review f2342258a2629da31f3c737b74b02c583aa952c5; production main 8ca353fc3fbabf50e3c4757283767caea7bfabb8 (unchanged).

## Work assignments
| Host | Brief | Execution branch | New worktree |
|---|---|---|---|
| Poppy | RIALU-OPS-002 | dev/v2.0-rialu-ops-002 | /home/Projects/rialu-wt-ops-002 |
| Iris | RIALU-CODER-003 | research/rialu-coder-003 | /home/Projects/rialu-wt-coder-003 |
| Tulip | RIALU-W13-INTEGRATION-001 | integration/rialu-w13-integration-001 | /home/Projects/rialu-wt-w13-integration-001 |
| Lily | FONAMH-001-REVIEW | research/fonamh-001-review | /home/Projects/fonamh-wt-001-review |
| Daisy | FONAMH-002 | research/fonamh-002 | /home/Projects/fonamh-wt-002 |

Rialú three tracks all start from this registration and merge exact W12 tip independently (--no-ff, report conflicts). Import frozen independent review test files as exact evidence by pinned blob; do not merge unrelated review branches. Poppy owns v2_ops_preview plus existing v2_ops_integration transport/security internals; Iris owns v2_coder_preview; Tulip owns UX presentation/frontend and new read-provider wiring/launcher modules and UX/integration tests. Tulip may extend Iris's existing adapters only via a new integration shim; no corrective edits to coder or OPS in Tulip lane. Where unavoidable shared seam changes are needed, document requested patch and have owning lane implement; do not silently duplicate. Use shared ops-preview/0.1 shapes, explicit A1/A2/A3, proposal-only assistant on every decision including reopen/decline/retain_block, exact RBAC and programme scope, allowlisted typed plans, verified session and account binding, no secret-bearing argv. No concurrent merging of in-progress results. Tulip G0–G2 can complete on W12 baseline with pinned UX/portfolio; G3 preliminary qualification exposes existing security reds, cannot claim cleared. G4 final integration held until owner assesses Poppy/Iris results and releases exact tested tips for sequential reconciliation; no automatic adoption. Final independent non-author rerun required after correction. Do not mount R5 or create competing authority. W9/R5 separate offline owner acceptance still pending; TIMIRE-SEC-001 G1, GATE-008-PARITY-0, RIALU-SEC-001, RIALU-008, 003/004/009 release, COST G1–G6, live data connections, actual provider login/dispatch, migration, production deployment, main merge, commercial release HELD. Fónamh reviews immutable 001 pin concurrently with 002 design refinements (no source changes to 001). No Faire.
