# RIALU-C004: Tenant isolation and deployment architecture
**Status:** parked
Dependencies: C003 owner acceptance and RIALU-000 architecture acceptance

## Work
Design tenant identity, RBAC, per-tenant data and memory isolation, scoped credentials, agent enrolment, revocation, audit, backup/restore and self-hosted packaging. Preserve private execution authority even if hosted service compromised. Threat model and synthetic two-tenant tests; evaluate storage options rather than assume migration. No real tenant data.

## Acceptance gates
G0 approved architecture; G1 threat model; G2 cross-tenant negative tests including search, logs, artifacts and jobs; G3 compromised-host denial tests; G4 recovery and revocation tests; G5 deployment design and independent review.

## Deliverables
Safe report, evidence manifest, gate results, limitations, decisions required and recommended next step under reports/commercial/RIALU-C004/. Record exact remote commit in handoff.

## Execution contract
Follow docs/rialu-prd-v2.md common execution contract. Read-only audit or synthetic isolated tests only; CPU by default. Pin source revisions and evidence. No live credentials, customer data, topology or sensitive security findings in this public repository. Private findings remain in owner-controlled storage. No deployment, customer outreach, billing activation, merge or production changes without separate approval. Report PASS_ENGINEERING, PARTIAL, BLOCKED or FAIL with evidence and stop for owner review.
