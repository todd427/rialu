# RIALU-C003-R1 — Provisional Commercial Product Requirements Report

**Brief:** [briefs/RIALU-C003-R1.md](../../../briefs/RIALU-C003-R1.md) — Provisional commercial product requirements (engineering only)  
**Governing Programme & Amendment:** [docs/commercial/README.md](../../../docs/commercial/README.md), [docs/commercial/parallel-engineering.md](../../../docs/commercial/parallel-engineering.md)  
**Shared Product Contract:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)  
**Date:** 2026-12-24  
**Registration Commit Verified:** `1a901f67f512625c82a7d532461d68f95406f9c4` (`origin/commercial/readiness`)  
**Execution Branch:** `commercial/c003-r1` (isolated CPU-only worktree; zero runtime edits)  
**Brief Engineering Verdict:** **`PASS_ENGINEERING`** *(bounded provisional PRD & planning deliverable ONLY)*  
**Owner Review Status:** **`PENDING`**  
**Commercial / Rights / Security / Demand Clearance:** **`BLOCKED` / `UNRESOLVED` / `NOT_CLEARED` / `PENDING`**

> **Strict Scope & Disclosure Notice:** This report and its companion artifacts define **reversible engineering scope only** to unblock permitted planning/design preparation (`RIALU-C004-R1` once `AUDIT-001` is also accepted, and `RIALU-C005-R1` G0–G2 fixtures/planning) upon owner review. It does **NOT** constitute a `RIALU-C002-R2` GO decision, external beta authorisation, commercial launch commitment, legal/rights clearance, licensing grant, or production security clearance. Zero runtime code, database schemas, deployment configs, sibling briefs, or other worktrees were modified. Public-repository disclosure rules were verified: zero real credentials, endpoints, personal data, hostnames, internal topologies, or private ledger contents appear in any committed artifact.

---

## 1. Executive Summary

1. **Authoritative Baselines Pinned & Authority Contract Reconciled (`G0`):** Pinned all prerequisite commits by exact full SHA (`1a901f67` registration, `d54e9f3f` owner direction, `8ca353fc` `main`, `fd6522ad` `dev/v2.0`, `3439ae5c` `RIALU-000`, `41656eb7` `RIALU-000-R1` spec, `5ead813d` `C001`, `aac61503` `C002`, `7441c796` `C001-A`, `746de12f` `C001-B`, `0e4aa30d` `C002-R1`, plus pinned adjacent repos `timire`, `foxxe-mcp`, `git-mcp`, `faire`, `mnemos`) and verified current source directly (`19` routers, `24` SQLite tables, `7` MCP tools, `2,170`-line `static/index.html` with `0` ARIA/role attributes, `4` legacy themes, and `3` external CDN references). Adopted the authoritative **`RIALU-000-R1` (`41656eb7`)** authority defaults (`60s` max authority age, `30s` revocation propagation target, `900s` max approval-to-launch & interactive grant, `72h` max authorised run, `€0` default spend, `<=2` GPUs, arbitrary shell denied) and explicitly superseded `C001-B`'s non-authoritative `300s` example.
2. **Provisional Commercial PRD Authored (`G1`–`G3`):** Delivered [docs/commercial/PRD-provisional.md](../../../docs/commercial/PRD-provisional.md) preserving **local-first single-organisation operation**, **one Rialú browser UI** (no Faire/desktop shell, no hosted Mnemos, no hosted multi-tenancy), **mandatory private authority in every tier**, **vendor independence without implied provider parity** (`AGY`, `Codex`, `Claude Code`, `MiniMax MCode` + 5th reference adapter via `RIALU-005`), **optional clean-room BYO memory interface** strictly as a `[COMMERCIAL_HYPOTHESIS]` with zero personal corpus/code reuse, **WCAG 2.2 AAA across all five selectable palettes** (`Dark`, `Light`, `Paper`, `Contrast`, `System` Light + Dark) with mandatory manual assistive-technology evaluation, and an HCI/UX evaluation plan aligned to (never duplicating) `RIALU-PROD-001`.
3. **Zero Double Implementation Across Shared v2 & Commercial Tracks (`G0` / `G2`):** Mapped every `P01`–`P12` (including `P04a` & `P06a`), `REM-01`–`REM-11`, and `AC-PERM-01`–`11` criterion to its authoritative shared owner (`RIALU-000-R1`..`010`, `AUDIT-001`, `COST-001`, `PROD-001`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, `C001-B-R1`, `C004-R1`, `C005-R1`) in [traceability.md](./traceability.md) and [acceptance-criteria.json](./acceptance-criteria.json).
4. **Epistemic Separation & Preserved `C002-R1` Kill-Switches (`G0` / `G3`):** Documented all verified capabilities, unresolved rights/security blockers (`BLK-IP-01`–`12`, `REM-02`–`11`, `PRIV-HYG-01`–`06`), commercial hypotheses (`ASM-01`–`16`), pending owner decisions (`OD-A1`–`OD-A7`, `DEC-C003-01`–`09`), preserved `C002-R1` frozen `D1`–`D5` and `KS-1`–`KS-4`, and explicit PRD revision triggers for `GO`, `PIVOT/NARROW`, `HOLD`, and `NO-GO` in [assumptions-and-decisions.md](./assumptions-and-decisions.md).
5. **Dependency DAG & Non-Double-Counted Effort Estimates (`G4`):** Built [dependency-estimate.md](./dependency-estimate.md) and [dependency-graph.json](./dependency-graph.json) reconciling `C001-B`'s `16.0–24.5 eng-wk` prior into three explicit non-overlapping views:
   - **View 1 (Net Commercial-Incremental Delta Only, after shared-v2 deductions):** **`4.5 – 7.0 eng-wks`** active engineering (`5.4 – 8.35 eng-wks` incl. independent review).
   - **View 2 (Reconciled C001-B Remediation + Commercial R1 Prep):** **`19.25 – 30.0 eng-wks`** active (`22.40 – 34.40 eng-wks` incl. independent security/AT/arch review).
   - **View 3 (Full End-to-End Integrated Programme from `1a901f67`):** **`30.75 – 47.5 eng-wks`** active (`35.40 – 54.40 eng-wks` incl. independent review).
   - No calendar delivery date is promised; external legal (`C001-A`) and demand (`C002-R1`) tracks are tracked explicitly outside active engineering hours.

---

## 2. Gate-by-Gate Evidence & Verdicts (`G0`–`G4`)

| Gate | Requirement Summary | Verdict | Deliverables & Supporting Evidence |
| --- | --- | :---: | --- |
| **G0** | Pin prerequisite reports, v2 audit/PRD, component revisions; separate proven capabilities, unresolved rights/security, hypotheses, missing evidence; map shared v2 ownership; list pending owner decisions. | **PASS** | [traceability.md](./traceability.md) §1–3, [assumptions-and-decisions.md](./assumptions-and-decisions.md) §1 & §4, [PRD-provisional.md](../../../docs/commercial/PRD-provisional.md) §0 & §2. All 15+ refs verified directly via `git rev-parse` and `git show`; direct source audit of `1a901f67` recorded; `RIALU-000-R1` (`41656eb7`) contract reconciled against `C001-B`. |
| **G1** | Provisional MVP PRD, `S1a` & `S2a`/`S2b` journeys, 8 lifecycle/failure journeys, `AGY`/`Codex`/`Claude Code`/`MCode` non-parity feasibility, actor/action/permission verifiable criteria, mandatory private authority, clean-room BYO memory hypothesis. | **PASS** | [PRD-provisional.md](../../../docs/commercial/PRD-provisional.md) §1, §3, §5, §6; [acceptance-criteria.json](./acceptance-criteria.json) (`AC-PERM-01`–`11`, `AC-ADAPT-01`–`05`). Zero implied provider parity; zero hosted Mnemos, Faire/desktop shell, or hosted multi-tenancy. |
| **G2** | Must-have vs deferred ranking; `P01`–`P12` (`P04a`/`P06a`) & `REM-01`–`11` ownership; onboarding + failure journeys; keyboard, `320px` reflow, all 5 palettes (`System` Light+Dark), per-criterion WCAG 2.2 AAA with manual AT review; HCI/UX plan aligned with `RIALU-PROD-001`. | **PASS** | [PRD-provisional.md](../../../docs/commercial/PRD-provisional.md) §4, §5, §7, §8; [traceability.md](./traceability.md) §2–3; [acceptance-criteria.json](./acceptance-criteria.json) (`AC-A11Y-01`–`10`); [hci-ux-evaluation-plan.json](./hci-ux-evaluation-plan.json) (`UX-P1`–`P5`, `UX-T01`–`T08`). No unsupported conformance claim; manual AT checks stay `UNVERIFIED` until executed. |
| **G3** | Draft pricing, packaging, support, privacy/retention/access, release criteria as hypotheses; preserve `C002-R1` frozen `D1`–`D5`/`KS-1`–`KS-4`; track assumptions/decisions & revision triggers for `GO`/`PIVOT`/`HOLD`/`NO-GO`; block distribution/contracts/brand pending rights clearance. | **PASS** | [PRD-provisional.md](../../../docs/commercial/PRD-provisional.md) §9–10; [assumptions-and-decisions.md](./assumptions-and-decisions.md) §2–5. Zero invented interviews, WTP, or licensing approvals; `BLK-IP-01`–`08` and `OD-A1`–`OD-A7` enforced. |
| **G4** | Dependency DAG, effort estimate anchored to `C001-B` `16–24.5 eng-wk` prior, critical path, parallelisable work, staffing/review needs, shared-v2 deductions without double counting; reversible engineering scope only. | **PASS** | [dependency-estimate.md](./dependency-estimate.md) §1–4; [dependency-graph.json](./dependency-graph.json). Machine-verified DAG acyclicity and arithmetic reconciliation across Views 1–3; zero promised calendar dates. |

---

## 3. Deliverables Produced & Allowed-Path Audit

| Path | Action | Purpose |
| --- | --- | --- |
| `docs/commercial/PRD-provisional.md` | Added | Provisional commercial MVP PRD (G0–G3, reversible engineering scope) |
| `reports/commercial/RIALU-C003-R1/report.md` | Added | Final gate-by-gate report, commands, limitations, rollback, owner decisions |
| `reports/commercial/RIALU-C003-R1/traceability.md` | Added | Pinned SHAs, direct source audit, `P01`–`P12`/`P04a`/`P06a` & `REM-01`–`11` shared ownership matrix |
| `reports/commercial/RIALU-C003-R1/assumptions-and-decisions.md` | Added | Four-bucket epistemic ledger, `ASM-01`–`16`, `OD-A1`–`OD-A7`, `DEC-C003-01`–`09`, `C002-R2` revision matrix |
| `reports/commercial/RIALU-C003-R1/dependency-estimate.md` | Added | Mermaid DAG, `C001-B` prior reconciliation, shared-v2 deductions, critical path, staffing & risks |
| `reports/commercial/RIALU-C003-R1/acceptance-criteria.json` | Added | Machine-readable authority defaults, `AC-PERM-01`–`11`, `AC-ADAPT-01`–`05`, WCAG 2.2 AAA & 5-palette criteria |
| `reports/commercial/RIALU-C003-R1/hci-ux-evaluation-plan.json` | Added | Machine-readable HCI/UX personas (`UX-P1`–`P5`), scripted + manual tasks (`UX-T01`–`T08`), metrics & `PROD-001` alignment |
| `reports/commercial/RIALU-C003-R1/dependency-graph.json` | Added | Machine-readable dependency DAG, effort ranges, shared-v2 deductions, roll-ups & critical path |
| `briefs/RIALU-C003-R1.md` | Edited (1 line) | Updated `**Status:**` to `done` for this bounded engineering deliverable only (commercial clearance remains `BLOCKED`) |

**Zero runtime edits verified:** No `.py`, `.html`, `.sh`, test, schema, Dockerfile, dependency, or sibling brief files were modified.

---

## 4. Commands Executed, Tool Versions & Verification Results

- **Environment & Tools:** `git version 2.43.0`, `Python 3.12.3` (`Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39`), CPU-only isolated worktree (`/home/Projects/rialu-c003-r1`, branch `commercial/c003-r1`).
- **Baseline & Source Inspection Commands (Read-Only):**
  - `git rev-parse HEAD origin/commercial/readiness origin/commercial/c001 origin/commercial/c001-a origin/commercial/c001-b origin/commercial/c002 origin/commercial/c002-r1 origin/dev/v2.0 origin/dev/v2.0-rialu-000 origin/dev/v2.0-rialu-000-r1-spec origin/main` — all exact SHAs pinned and matched.
  - `git show <sha>:<path>` across `C001`, `C001-A`, `C001-B`, `C002`, `C002-R1`, `dev/v2.0`, and `dev/v2.0-rialu-000-r1-spec` — zero sibling worktrees touched.
  - `wc -l`, `grep` on `db.py`, `mcp_server.py`, `static/index.html`, `static/term.html`, `routers/` — directly verified `24` tables, `19` routers, `7` MCP tools, `0` ARIA/role attrs, `4` legacy themes, `3` CDN links.
- **Automated Validation Checks (Run on All Created Artifacts):**
  - Python JSON parsing, DAG acyclicity & referential-integrity validation, effort-arithmetic reconciliation across `dependency-graph.json`, `acceptance-criteria.json`, and `hci-ux-evaluation-plan.json` — **PASS**.
  - Public-repository disclosure check (scanning staged files for private domains, real hostnames, emails, or credential strings) — **PASS**.
  - `pytest` note: `pytest` is not installed in the bare system Python PATH of this documentation-only worktree (`NOT_RUN` — acceptable and documented honestly because **zero** runtime, schema, or test files were altered by `RIALU-C003-R1`; baseline pytest evidence remains pinned to `C001-B` `746de12f` and pending v2 qualification in `RIALU-C001-B-R1`).

---

## 5. Overlap, Limitations & Rollback Procedure

### 5.1 Overlap & Non-Duplication Audit
- **Internal v2 (`000-R1`..`010`, `AUDIT-001`, `COST-001`, `PROD-001`):** Preserved completely undisturbed; every shared capability (`P01`–`P12`, `P04a`, `P06a`) is owned by its existing v2 brief with zero second runtime fork.
- **Timire (`TIMIRE-SEC-001`) & Shared Security (`RIALU-SEC-001`) & QA (`C001-B-R1`):** Referenced by exact ownership without duplicating `REM-01`–`REM-08`.
- **Original `C003`–`C005` & `C002-R2`:** Remain strictly `parked` and untouched.

### 5.2 Limitations
1. **Provisional Engineering Scope Only:** Acceptance of `RIALU-C003-R1` unlocks `RIALU-C004-R1` (subject to `AUDIT-001` acceptance) and `RIALU-C005-R1` G0–G2 planning/fixtures only; **no external beta or commercial distribution is authorised**.
2. **Unverified Runtime & Manual Evidence:** `RIALU-000-R1`, `RIALU-AUDIT-001`, `RIALU-C001-B-R1`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, manual WCAG 2.2 AAA AT reviews, and `RIALU-PROD-001` trials have not yet completed; all remain honestly marked `NOT_RUN` / `UNVERIFIED` / `PENDING`.
3. **Zero Live Demand or Legal Clearance:** `C002-R1` has `0 / 16+` live interviews (`BLOCKED` at G1/G2); `C001-A` legal rights (`BLK-IP-01`–`08`) remain `UNRESOLVED` pending Irish IP counsel.

### 5.3 Rollback Procedure
All deliverables are purely additive markdown and JSON files under `docs/commercial/PRD-provisional.md` and `reports/commercial/RIALU-C003-R1/`, plus a 1-line `**Status:**` update in `briefs/RIALU-C003-R1.md`, confined strictly to execution branch `commercial/c003-r1`. Rollback is a single `git revert <commit-sha>` or resetting `commercial/c003-r1` to registration commit `1a901f67f512625c82a7d532461d68f95406f9c4` with zero impact on `main`, `dev/v2.0`, `commercial/readiness`, or any sibling branch.

---

## 6. Owner Decisions Required & Next Step

1. **Owner Review of `RIALU-C003-R1` (`DEC-C003-01`):** Record `ACCEPTED` or `REVISION_REQUESTED` on `docs/commercial/PRD-provisional.md` and `reports/commercial/RIALU-C003-R1/`. Acceptance unlocks only `RIALU-C004-R1` (alongside accepted `RIALU-AUDIT-001`) and `RIALU-C005-R1` G0–G2 preparation.
2. **Parallel Prerequisite Approvals:** Complete owner review/execution sequencing for `RIALU-000-R1`, `RIALU-AUDIT-001`, `RIALU-C001-B-R1`, `OD-A1`–`OD-A7` (`C001-A` counsel quotes), `PRIV-HYG-01`–`06` off-Git hygiene, and `C002-R1` G1 pre-launch sign-off (full register in [assumptions-and-decisions.md](./assumptions-and-decisions.md) §4).
3. **Keep Commercial Release Gates Parked:** Keep `RIALU-C002-R2` and original `C003`–`C005` parked until real `C002-R1` interview quotas, applicable Irish IP counsel clearances (`BLK-IP-01`–`08`), and integrated security/accessibility evidence are reconciled under signed owner disposition.
