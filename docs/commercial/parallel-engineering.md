# Rialú — parallel engineering and commercial decision boundary
**Status:** registered, 2026-12-24. This amendment governs the R1 engineering successors; original briefs and frozen interview thresholds remain historical/unchanged.
 
## Decision
Accept C001-B as bounded engineering preparation (reported G0–G5 PASS, 420/420 suite, 11/11 offline model at `746de12fcd7582f0512d66416da480cc71e07b34`); the test-only repairs still require independent qualification on v2. No production security clearance. C001-A engineering complete at 7441c796, legal rights unresolved; C002-R1 W0–W1 prepared at 0e4aa30d, blocked at owner G1/G2 with zero live interviews. No implied acceptance of OD-A1–A7, legal engagement, budget, commercial license or actual fieldwork. C002-R2 retains all frozen customer and applicable legal/security gates, including owner GO/PIVOT/NARROW/NO-GO/HOLD; need explicit owner release for it. No external pilot, customer distribution, hosted commercial service or launch absent the original C003–C005 release approvals. A prototype or accepted engineering plan never substitutes for those gates.

## Scope
One Rialú browser product: local-first, single organisation, private independent execution authority, separate Timire queue/claim/policy, scoped agent integrations, optional clean-room BYO adapter interface only, no hosted Mnemos or Faire/desktop shell. Preserve v2 P01–P12 including P04a/P06a, WCAG 2.2 AAA across retained workflows and all five selectable palettes with manual verification; no silent downgrade. Multi-tenant SaaS deferred; synthetic tenant/org-boundary denial is a security control, not a feature commitment. Keep internal v2 as the shared implementation; avoid a second runtime fork, avoid preempting ongoing 000/001–010/AUDIT-001/COST-001/PROD-001 work. No clean commercial repository creation or transfer of rights before separately approved.

## Engineering sequence
| Brief | Execution branch / base | Initial status | Unlock |
|---|---|---|---|
| RIALU-C001-B-R1 | integration/c001-b-r1 / pinned v2 baseline fd6522ad | ready | independent test-only reconciliation; no merge |
| RIALU-C003-R1 | commercial/c003-r1 / this registration | ready | provisional PRD, not C002-R2 GO |
| TIMIRE-SEC-001 | security/timire-sec-001 / Timire security/authority-spec | ready W0 only | implementation held until accepted RIALU-000-R1 authority contract and scope review |
| RIALU-SEC-001 | security/rialu-sec-001 / owner-designated accepted v2 base | held | accepted AUDIT-001 + approved 000-R1 architecture, path ownership confirmed |
| RIALU-C004-R1 | commercial/c004-r1 / this registration | held | accepted C003-R1 provisional scope plus accepted audit; design-only authority mapping, privileged integration separately gated |
| RIALU-C005-R1 | commercial/c005-r1 / this registration | held | accepted C003-R1; planning/fixtures only, may overlap C004-R1; integrated test requires accepted C004-R1, relevant v2/Timire/SEC implementation and explicit owner approval |
| RIALU-C002-R2 | original branch assignment | parked | original gates intact; real consented evidence, applicable rights/security decisions and owner release |
| C003/C004/C005 (original) | original programme | parked | original commercial release dependencies unchanged; reconcile R1 outputs at positive owner disposition, do not redo accepted work |

C001-B-R1 (REM-01) transfers only independently justified tests; TIMIRE-SEC-001 owns REM-02; REM-03/04 stay under v2 000/005/008; RIALU-SEC-001 owns REM-05/08 subject to audit reconciliation and separate assignment if shared library changes required; REM-06 via 006; REM-07 via 007/010; REM-09 design via C004-R1 and internal acceptance via C005-R1/009, distribution remains gated; REM-10 conditional on approvals and separate repo briefs; REM-11 deferred. C004-R1 maps each to owner and evidence, not duplicate code. The revised 16–24.5 engineer-week estimate is planning only; derive critical path and subtract shared v2 work, include owner review/independent assurance and external dependency risk. No promised calendar date.

## Cross-track authority contract
Use the accepted RIALU-000-R1 versioned contract and final evidence, not a separate invented protocol. The existing R1 specification at 41656eb7 requires 60s maximum authority age, 30s revocation propagation target, 900s maximum approval-to-launch and interactive grants, and 72h maximum authorised run. C001-B planning text uses a conflicting 300s stale-authority example; it is NOT authoritative. Verify accepted policy/schema and test exact boundary values, deny at expiry, fail closed. Keep proposals held, no implicit spend, recommendation not authorisation, matching single-use owner grant and atomic scheduler claim with independent worker pre-launch check. Never claim distributed/runtime security from offline simulation. Do not merge any sibling branch or count a synthetic check as live evidence.

## Artifact handling
Reports under reports/commercial/<brief>/ (or reports/v2/ for shared security). Cite remote refs by full SHA; import safe spec/test paths explicitly when executing on a different base, do not merge unrelated branch histories. All new briefs follow the v2 common execution contract. Disposition is independent of test verdict. The previous charter's parking restriction remains in force for original C003–C005 and C002-R2; only the R1 engineering preparations listed above are now authorised for scoped execution.

## Owner acceptance and Wave 2 registration — 2026-12-24
[Owner acceptance of C003-R1](owner-acceptance-c003-r1.md) supersedes the earlier *initial status* of C005-R1 only (G0–G2 ready). C003-R2 ready for schedule correction; C001-B-R2 parked pending separate QA approval. C004-R1 remains held pending accepted audit, with final privileged contract gated on accepted 000-R1; original commercial release gates unchanged. Use owner receipt and pinned report refs, no branch merge. No new execution has started.
