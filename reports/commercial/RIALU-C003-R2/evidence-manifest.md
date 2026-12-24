# RIALU-C003-R2 — Evidence Manifest, Pinned Refs & Verification Log

**Brief:** [briefs/RIALU-C003-R2.md](../../../briefs/RIALU-C003-R2.md)  
**Date:** 2026-12-24  
**Execution Branch:** `commercial/c003-r2` (isolated CPU-only worktree `/home/Projects/rialu-c003-r2`)  
**Imported Registration Base SHA:** `945dbd0638e20671846f8424351451cecb5274d9` (exact parent: `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26`)

---

## 1. Exact Pinned Remote Refs & Sibling Status (Verified Directly via `git rev-parse` / `git ls-remote`)

| Track / Artifact | Remote / Local Ref | Exact Full SHA | Verified Governance / Execution State (`2026-12-24`) |
| --- | --- | --- | --- |
| **C003-R2 Execution Base** | `commercial/c003-r2` (pre-work HEAD) | `945dbd0638e20671846f8424351451cecb5274d9` | Parented directly on `3ef2490f`; imported ONLY `briefs/RIALU-C003-R2.md` & `docs/commercial/owner-acceptance-c003-r1.md` |
| **Wave 2 Registration & C003-R1 Acceptance** | `origin/commercial/readiness` | `e4b68e626d193bd706aa24e31e85b49cf8d66087` | Accepted C003-R1 provisional scope; released C005-R1 G0–G2 & C003-R2; parked C001-B-R2 |
| **C003-R1 Accepted Provisional Scope** | `origin/commercial/c003-r1` | `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` | `DEC-C003-01` `ACCEPTED_PROVISIONAL_SCOPE` (PRD & R1 files preserved untouched) |
| **Original Wave 1 Registration** | `origin/commercial/readiness~1` | `1a901f67f512625c82a7d532461d68f95406f9c4` | Registered parallel engineering amendment (`parallel-engineering.md`) |
| **Production Baseline (`main`)** | `origin/main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | Active v1 production (undisturbed) |
| **Shared v2 Baseline & `AUDIT-001`** | `origin/dev/v2.0` (`research/rialu-audit-001`) | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | Preliminary audit + `RIALU-AUDIT-001` (`ready`, not yet executed/accepted) |
| **Historical `RIALU-000` Model** | `origin/dev/v2.0-rialu-000` | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | Superseded historical offline model; owner review `PARTIAL` |
| **`RIALU-000-R1` Normative Spec** | `origin/dev/v2.0-rialu-000-r1-spec` (`dev/v2.0-rialu-000-r1`) | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | `60s`/`30s`/`900s`/`72h`/`€0` spec `ready`; execution & owner acceptance pending |
| **`TIMIRE-SEC-001` W0 Report** | `timire:origin/security/timire-sec-001` | `49dd3ab1e25ed03f994b62a056f530a9bfc3929b` | **W0 (`G0`) `PASS`**; stopped at **G1 `BLOCKED`** pending accepted `RIALU-000-R1` (reg `66e3228ecf20409193e42705ee14d66e72aa2259`, Timire `main` `2cee19fcaa45b3bfb99b5e7002542e90b86163cd`) |
| **`RIALU-C001-B-R1` Independent QA** | `origin/integration/c001-b-r1` | `ee255d42978ba7b0df1a1ecd9eee962f58790337` | `PARTIAL` (G0–G3 `PASS` at candidate `a191b2e9c2b90b0727ee6fafb17cd6569492d17e`, `413/413` tests; G4 pending owner disposition; no cherry-pick) |
| **`RIALU-C001` IP & Readiness Audit** | `origin/commercial/c001` | `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` | Owner `ACCEPTED` engineering audit (not legal/security clearance) |
| **`RIALU-C002` Market Discovery** | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | Owner `ACCEPTED` desk research (`0` interviews) |
| **`RIALU-C001-A` Rights & Counsel Prep** | `origin/commercial/c001-a` | `7441c7965fccc4b8c13e775ac2f2c374eade89ad` | `PASS_ENGINEERING`; Owner `PENDING`; Rights **`UNRESOLVED`** (`OD-A1`–`A7`, `BLK-IP-01`–`08`) |
| **`RIALU-C001-B` Security Prep** | `origin/commercial/c001-b` | `746de12fcd7582f0512d66416da480cc71e07b34` | Bounded prep accepted (`16.0–24.5 eng-wk` prior); **`NOT_CLEARED`** for production |
| **`RIALU-C002-R1` Demand Prep** | `origin/commercial/c002-r1` | `0e4aa30d23dae8d0cb729ee10eaae74645fda7f9` | `W0`–`W1` prep only; **`BLOCKED`** at G1/G2 (`0 / 16+` interviews, `€0` spent) |

---

## 2. Bounded Existing-Capability Discovery & Classification

| Capability / Asset | Source Location | Classification | Rationale |
| --- | --- | :---: | --- |
| Provisional Commercial PRD & Acceptance Criteria | `docs/commercial/PRD-provisional.md`, `reports/commercial/RIALU-C003-R1/{acceptance-criteria.json,hci-ux-evaluation-plan.json,traceability.md,assumptions-and-decisions.md}` | **`REUSE`** (Immutable) | Accepted at `3ef2490f`; preserved untouched without altering requirements or frozen `C002-R1` thresholds. |
| Original Coarse Dependency DAG & Estimate | `reports/commercial/RIALU-C003-R1/{dependency-graph.json,dependency-estimate.md}` | **`REPAIR`** (Supersede via R2; preserve R1 files) | Totals `[30.75, 47.50]` verified exact; longest-path computation & coarse serialization repaired in `RIALU-C003-R2` without mutating R1 history. |
| v2 Brief Gate & Prerequisite Definitions | `briefs/RIALU-001.md`..`010.md`, `RIALU-AUDIT-001.md`, `RIALU-COST-001.md`, `RIALU-000-R1.md`, `RIALU-SEC-001.md`, `TIMIRE-SEC-001.md` | **`REUSE`** (Read-Only) | Used directly to justify every work-package split and stage gate without altering any v2 brief or owner assignment. |
| Deterministic DAG Verifier & RCPSP Simulator | `tools/commercial/schedule_verifier.py`, `tools/commercial/test_schedule_verifier.py`, `tools/commercial/fixtures/inconsistent_dag_fixtures.json` | **`BUILD`** (New Planning Tool) | No existing scheduling/RCPSP verifier existed on `commercial/c003-r2`; built stdlib-only (`Python 3.12`) with zero runtime application changes. |
| Application Runtime, DB Schemas, Routers, UI, Live Fleet | `main.py`, `db.py`, `routers/`, `static/`, `agent/`, `tests/` | **`DEFER`** (Untouched) | Strictly outside C003-R2 scope; zero files modified. |

---

## 3. Environment, Tool Versions & Commands Executed

- **OS / Kernel:** `Linux-6.6.87.2-microsoft-standard-WSL2-x86_64` (isolated CPU-only worktree)
- **Tools:** `Python 3.12.3`, `git version 2.43.0` (standard library `unittest` used; zero external pip dependencies required)
- **Key Verification Commands & Outcomes:**
  1. `git rev-parse HEAD origin/commercial/readiness origin/commercial/c003-r1 origin/dev/v2.0 origin/dev/v2.0-rialu-000-r1-spec origin/integration/c001-b-r1 origin/main` + `git ls-remote origin` — **PASS** (all remote refs pinned by exact full SHA).
  2. `git -C /home/Projects/timire-sec-001 rev-parse HEAD origin/security/timire-sec-001` (read-only) — **PASS** (`49dd3ab1e25ed03f994b62a056f530a9bfc3929b` W0 verified).
  3. `python3 tools/commercial/schedule_verifier.py` — **PASS** (exit `0`; reproduces R1 `[30.75, 47.50]` sum, `[21.75, 33.00]` longest path with 2 tied paths, 5 discrepancies; validates 58-node refined DAG, zero-delta View 1/2/3 & R1-parent conservation, and all 18 `1H/2H/3H × AI-0/AI-B/AI-B-HIGH-REV × min/max` + 12 sensitivity schedules via independent sweep-line feasibility auditor).
  4. `python3 -m unittest discover -s tools/commercial -p "test_*.py" -v` — **PASS** (`15 / 15` tests passed, `0` failures, `0` errors, `0` skipped, including `10` intentionally inconsistent DAG/schedule negative tests).
  5. `git diff --name-only 945dbd0638e20671846f8424351451cecb5274d9` & `git status --short` — **PASS** (zero edits to R1 files, `docs/commercial/PRD-provisional.md`, runtime code, v2 briefs, or sibling worktrees).
  6. Public-repository disclosure scan across all new/changed files (checking for real hostnames, private domains, tokens, credentials, or personal data) — **PASS** (synthetic/generic planning artifacts only).
  7. `pytest` note: Application `tests/` suite was `NOT_RUN` in this documentation/planning worktree because zero application/runtime files were modified (`pytest` is not installed on bare system PATH); baseline `413/413` application QA evidence remains pinned to `RIALU-C001-B-R1` (`ee255d42`, candidate `a191b2e9`).

---

## 4. Deliverables & Allowed-Path Audit

| Path | Change Type | Purpose |
| --- | :---: | --- |
| `reports/commercial/RIALU-C003-R2/report.md` | Added | Final gate-by-gate executive report, verdicts, owner decisions, limitations & rollback |
| `reports/commercial/RIALU-C003-R2/dependency-graph-refined.json` | Added | Machine-readable 58-node refined DAG, rollups, resource/AI model & governance invariants |
| `reports/commercial/RIALU-C003-R2/dependency-estimate-corrected.md` | Added | G0 discrepancy reproduction, G1 work-package split & effort views, G3 1H/2H/3H RCPSP schedules & R1 amendment proposal |
| `reports/commercial/RIALU-C003-R2/stage-and-gate-matrix.md` | Added | G2 gate separations, Stage S0–S8 unlock table, `P01`–`P12`/`REM-01`–`11` ownership check & owner decision register |
| `reports/commercial/RIALU-C003-R2/evidence-manifest.md` | Added | Pinned SHAs, capability discovery, commands, test verdicts & rollback record |
| `tools/commercial/schedule_verifier.py` | Added | Standalone stdlib-only deterministic DAG validator, CPM analyzer, RCPSP simulator & sweep-line feasibility auditor |
| `tools/commercial/test_schedule_verifier.py` | Added | Deterministic `unittest` suite (`15` tests covering R1 reproduction, R2 verification, RCPSP & negative fixtures) |
| `tools/commercial/fixtures/inconsistent_dag_fixtures.json` | Added | Intentionally inconsistent synthetic DAG fixtures (`8` structural/governance failure cases) |
| `briefs/RIALU-C003-R2.md` | Edited (1 line) | Updated `**Status:**` to `done` for this bounded engineering planning deliverable only (owner review `PENDING`; commercial clearance `BLOCKED`) |

---

## 5. Rollback Procedure

All work is confined exclusively to branch `commercial/c003-r2` rooted on `945dbd0638e20671846f8424351451cecb5274d9`. Zero runtime files, database schemas, `RIALU-C003-R1` files, `PRD-provisional.md`, v2 briefs, or sibling branches were altered. Rollback is a single `git revert <commit-sha>` or `git reset --hard 945dbd0638e20671846f8424351451cecb5274d9` on `commercial/c003-r2` with zero impact on `main`, `dev/v2.0`, `commercial/c003-r1`, or `commercial/readiness`.
