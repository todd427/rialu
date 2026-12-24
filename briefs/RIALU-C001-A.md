# RIALU-C001-A — Commercial rights, brand and counsel preparation
**Status:** ready
**Depends on:** owner acceptance of C001 engineering report at `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (commercial/c001); owner direction recorded 2026-12-24 in commercial readiness charter.
**Execution:** CPU-only isolated worktree; independent of C001-B and C002-R1. No legal clearance inferred.

## Objective
Provide a complete, actionable rights and licensing decision package for the proposed Glicra local-first, single-organisation Rialú governance MVP. Keep the existing internal service and v2 programme independent. Treat open-core as a testable option, not a licence grant. Preserve a single Rialú product/interface; do not commercialise Faire as a second brand. Initially exclude hosted Mnemos and desktop shell; permit scoped BYO/local memory only subject to rights and security assessment. No new public licence, trademark filing, incorporation, IP transfer, contract or commercial commitment is authorised here.

## Work packages
- W0 Verify pinned C001 public report and manifest via git show; preserve source revisions. Identify evidence gaps by component and exact candidate release boundary; re-pin any changes rather than silently updating the audit baseline.
- W1 Create an inventory of first-party ownership/assignments, upstream dependencies and transitive obligations, distribution (agent, server, client, bundled packages), hosted vs distributed use, data/corpus rights and AI-assisted authorship questions. Record confirmed evidence separately from questions for Irish qualified IP counsel. Include missing LICENSE records and the previously flagged copyleft dependency; assess exclusion/replacement options without assuming they clear obligations. If the optional desktop shell is later in scope, carry the incomplete Rust verification as a blocking dependency.
- W2 Define provisional component/licence boundary for proprietary vs open-core vs no-distribution choices, inspectable agent and optional community edition; compare distribution obligations, compliance cost and support implications. No code licence change or disclosure. Compile product-name/domain/trademark due-diligence questions, including clearance of surviving candidate name; no representation that a name is available.
- W3 Prepare counsel instruction/meeting pack: scoped factual inventory, IP assignment questions, chain-of-title and founder/company ownership, third-party compliance including notices/SBOM, AI-authored code and data rights, brand and commercial customer terms/privacy questions. Identify decisions requiring documented counsel advice. Use owner-controlled private storage for substantive company-specific findings; keep private ledger contents outside Git and AI context.
- W4 Produce a blocking-items register with owner, dependency, required evidence and suggested order; propose limited counsel budget ranges as estimates only (obtain written quotes and owner approval before expenditure). Owner/counsel must resolve applicable blockers before distribution or C003 GO. If no counsel is retained, report unresolved rather than pass commercial rights.

## Gates
G0 source provenance and scope PASS; G1 inventory traceable to component/version and deployment boundary; G2 option comparison explicitly marks unknown/unresolved and no implicit rights grant; G3 counsel-ready private handoff and safe public summary; G4 rights blocker register and owner decision points. Engineering preparation may PASS_ENGINEERING with legal disposition PENDING; legal clearance remains separate and cannot be self-certified. No customer data or unapproved private material in Git.

## Deliverables
`reports/commercial/RIALU-C001-A/report.md`, `rights-inventory-summary.md`, `decision-and-blocker-register.md`, `evidence-manifest.md`; private owner/counsel pack held outside the repo (public report lists only opaque IDs and custody/availability). If private storage is not available, stop at BLOCKED for that portion. Include pinned reports, work log, constraints, gate results and final remote SHA.

## Contract
Follow docs/rialu-prd-v2.md common contract and docs/commercial/README.md. Read-only research; no external counsel/contact, purchases, filings, disclosures, publishing, changes to licences or source components. Mark done only for complete engineering preparation; distinguish owner acceptance and legal clearance. Push assigned branch only and stop.
