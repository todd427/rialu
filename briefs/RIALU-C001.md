# RIALU-C001: Product readiness and IP audit
**Status:** done
Dependencies: None
Engineering verdict: PASS_ENGINEERING; owner accepted engineering package 2026-12-24 and selected provisional local-first scope. Evidence: `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (commercial/c001). Commercial rights/security closure remain pending C001-A/B.

## Work
Inventory Rialú, Faire, Timire, Mnemos, git-mcp, agent and dependencies at exact revisions; map capabilities to v2 P01–P12; distinguish implemented, tested, planned and missing. Audit licenses, ownership, third-party obligations, trademarks and data rights; flag legal review rather than asserting clearance. Review trust boundaries, tenant risks, deployment and operational costs. Quantify gaps and effort ranges with assumptions.

## Acceptance gates
G0 pinned inventory; G1 capability evidence matrix; G2 license/IP inventory and unresolved rights; G3 security gap assessment with private findings; G4 cost and effort ranges; G5 owner decision on viable scope.

## Deliverables
Safe report, evidence manifest, gate results, limitations, decisions required and recommended next step under reports/commercial/RIALU-C001/. Record exact remote commit in handoff.

## Execution contract
Follow docs/rialu-prd-v2.md common execution contract. Read-only audit or synthetic isolated tests only; CPU by default. Pin source revisions and evidence. No live credentials, customer data, topology or sensitive security findings in this public repository. Private findings remain in owner-controlled storage. No deployment, customer outreach, billing activation, merge or production changes without separate approval. Report PASS_ENGINEERING, PARTIAL, BLOCKED or FAIL with evidence and stop for owner review.
