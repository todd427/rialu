# RIALU-C005: Private beta readiness
**Status:** parked
Dependencies: C004 and applicable v2 acceptance gates, owner approval

## Work
Build isolated beta candidate with synthetic onboarding, agent enrolment, approvals, audit, export and recovery. Test installation, upgrade, rollback, accessibility and support runbooks. Define pilot consent, data processing, retention, incident response, cost and success metrics. Billing sandbox only. External pilot activation separately authorised.

## Acceptance gates
G0 dependencies; G1 end-to-end workflows; G2 security and accessibility review; G3 recovery/rollback; G4 pilot documentation and cost evidence; G5 owner release decision. No public activation.

## Deliverables
Safe report, evidence manifest, gate results, limitations, decisions required and recommended next step under reports/commercial/RIALU-C005/. Record exact remote commit in handoff.

## Execution contract
Follow docs/rialu-prd-v2.md common execution contract. Read-only audit or synthetic isolated tests only; CPU by default. Pin source revisions and evidence. No live credentials, customer data, topology or sensitive security findings in this public repository. Private findings remain in owner-controlled storage. No deployment, customer outreach, billing activation, merge or production changes without separate approval. Report PASS_ENGINEERING, PARTIAL, BLOCKED or FAIL with evidence and stop for owner review.
