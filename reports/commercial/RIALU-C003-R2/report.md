# RIALU-C003-R2 — Schedule Model, Stage Dependencies & Critical-Path Reconciliation Report

**Brief:** [briefs/RIALU-C003-R2.md](../../../briefs/RIALU-C003-R2.md)  
**Accepted Scope Pinned:** `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` (`origin/commercial/c003-r1`) & [docs/commercial/owner-acceptance-c003-r1.md](../../../docs/commercial/owner-acceptance-c003-r1.md)  
**Wave 2 Registration Verified:** `e4b68e626d193bd706aa24e31e85b49cf8d66087` (`origin/commercial/readiness`), imported at `945dbd0638e20671846f8424351451cecb5274d9`  
**Execution Branch:** `commercial/c003-r2` (isolated CPU-only worktree; zero runtime edits; zero R1 mutations)  
**Date:** 2026-12-24  
**Brief Engineering Verdict:** **`PASS_ENGINEERING`** *(bounded schedule/DAG reconciliation deliverable ONLY)*  
**Owner Review Status:** **`PENDING`**  
**Commercial / Rights / Security / Demand Clearance:** **`BLOCKED` / `UNRESOLVED` / `NOT_CLEARED` / `PENDING`**

> **Strict Governance & No-Calendar-Promise Notice:** This report reconciles the `RIALU-C003-R1` G4 critical-path inconsistency and establishes a machine-validated, resource-constrained planning model for `1`, `2`, and `3` effective human engineering capacities plus explicitly bounded AI assistance. It does **NOT** modify the accepted provisional PRD (`docs/commercial/PRD-provisional.md`), frozen `C002-R1` thresholds, pricing hypotheses, licensing, or commercial release gates. **No calendar delivery date is promised**, no commercial-only build or external pilot is authorised, and all AI-assisted planning parameters are explicitly distinct from unmeasured `RIALU-PROD-001` trials.

---

## 1. Executive Summary

1. **Original `C003-R1` Critical-Path Discrepancy Reproduced & Explained (`G0`):** Independent deterministic verification of immutable [reports/commercial/RIALU-C003-R1/dependency-graph.json](../RIALU-C003-R1/dependency-graph.json) confirmed the original active effort sum (**`30.75 – 47.50` eng-wks**; View 1 **`4.50 – 7.00`**) while proving the coarse DAG's weighted longest path to `RIALU-C005-R1-G3-G4` is **`21.75 – 33.00`** summed node weeks across **two exact tied paths** (`RIALU-000-R1` and `RIALU-AUDIT-001` through `RIALU-001-004 → 005 → 006 → 007 → 008 → 009 → REM-09 → C005-R1-G3-G4`) — **not** the R1 report's `~12.75 – 20.00` prose claim (whose own JSON chain actually summed to `11.25 – 18.00` and missed the longer UI/core prefix into `RIALU-008`, alongside two non-existent direct edges in R1 JSON `critical_path`).
2. **Coarse Nodes Refined With Exact Zero-Delta Reconciliation (`G1`):** Split oversized nodes (`001–004`, `005`, `006`, `007`, `008`, `009`, `010`, `COST-001`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, `C004-R1`, `C005-R1`, `REM-09`) into **`58` typed nodes** (`37` work packages, `1` accepted milestone, `15` explicit review/acceptance/release gates, `5` external-unknown nodes) strictly grounded in actual v2/commercial brief gates. Preserved all three effort views with **`0.00` unexplained delta** against the `1a901f67` baseline, and honestly deducted **only** verified committed work (`0.40 – 0.65` eng-wks: `TIMIRE-SEC-001` W0 at `49dd3ab1` + `RIALU-C001-B-R1` G0–G3 at `ee255d42`), yielding remaining View 3 active effort of **`30.35 – 46.85` eng-wks** (`+ 4.65 – 6.90` eng-wks independent review/assurance).
3. **Stage Dependencies & Governance Gates Cleanly Separated (`G2`):** Separated `C004-R1` design start (`C003-R1 + AUDIT-001`) from final authority-dependent gates (`000-R1`); marked `C005-R1` G0–G2 `READY NOW` while holding G3/G4 on integrated v2 + owner release; separated `RIALU-SEC-001` audit/authority/path-ownership unlock from `C001-B-R1` QA disposition; separated `TIMIRE-SEC-001` W0 (`PASS`) from G1 (`BLOCKED`); separated `RIALU-008` parity interface (`WP-008-A`) from final integration (`WP-008-D`); gated commercial-only packaging (`WP-REM09-A/B`) behind `GATE-REM09-AUTH` (preserving internal v2 under any `C002-R2 HOLD`); and modeled all external legal/demand/hygiene blockers (`C001-A`, `C002-R1`, `PRIV-HYG`, `C002-R2`, `C005` external beta) as **`external_unknown`** (never zero-duration promises).
4. **Machine-Validated 1H / 2H / 3H Schedule Model & Bounded AI Analysis (`G3`):** Built a deterministic, stdlib-only event-driven RCPSP simulator + independent sweep-line feasibility auditor ([tools/commercial/schedule_verifier.py](../../../tools/commercial/schedule_verifier.py)) enforcing strict **conservation of human attention**, skill limits, single-threaded owner/security/AT reviewer slots, and bounded AI worktree capacity. To internal beta qualification (`GATE-C005-R1-G4` only; external beta stays `BLOCKED_UNKNOWN_WAIT`):
   - **Precedence floor (infinite capacity):** `10.50 – 16.50` wks active only; **`12.05 – 19.55` wks** including mandatory review/owner gate waits.
   - **`1H` (1 Effective Human):** **`31.20 – 48.55` wks** (`AI-0` unassisted) | **`25.55 – 39.94` wks** (`AI-B` bounded AI, `~18%` net savings) | **`26.40 – 41.64` wks** (`AI-B-HIGH-REV`, 2× review waits).
   - **`2H` (2 Effective Humans — Engineering Sweet Spot):** **`16.60 – 26.25` wks** (`AI-0`, `89–91%` util) | **`14.51 – 23.22` wks** (`AI-B`, `82–85%` util) | **`16.27 – 25.72` wks** (`AI-B-HIGH-REV` — slow human review erases `~85%` of AI coding gains).
   - **`3H` (3 Effective Humans — Diminishing Returns):** **`13.05 – 20.00` wks** (`AI-0`, `78%` util) | **`10.93 – 17.60` wks** (`AI-B`, `73–76%` util — within `0.40` wks of the `10.52–17.20` AI-B precedence floor) | **`12.83 – 22.07` wks** (`AI-B-HIGH-REV`, `58–65%` util).
   - **`GATE-C005-EXTERNAL-BETA`:** **`BLOCKED_UNKNOWN_WAIT`** across every staffing/AI scenario.
5. **Deterministic Verification Suite Passing (`G4`):** `15 / 15` unit tests in [tools/commercial/test_schedule_verifier.py](../../../tools/commercial/test_schedule_verifier.py) pass (`0.05s`), covering R1 reproduction, R2 zero-delta reconciliation, RCPSP feasibility & monotonicity, reviewer capacity caps, determinism, and `10` intentionally inconsistent DAG/schedule negative tests.

---

## 2. Gate-by-Gate Verification Summary (`G0` – `G4`)

| Gate | Requirement Summary | Verdict | Primary Supporting Deliverable(s) |
| :---: | --- | :---: | --- |
| **G0** | Pin registration, PRD/report, R1 DAG & latest v2/AUDIT-001/000-R1/Timire/QA status; reproduce sums & exact longest paths (`min`/`max`, ties, predecessors); record discrepancies; deterministic DAG validation. | **PASS** | [dependency-estimate-corrected.md](./dependency-estimate-corrected.md) §1, [evidence-manifest.md](./evidence-manifest.md) §1–3, `schedule_verifier.py` (`verify_original_r1`). |
| **G1** | Split coarse `001–004`, `005`, `006`, `007`, `008`, `009`/`010` & bundled nodes per actual brief gates; separate effort vs duration, active vs review waits, milestones vs tasks; cross-check `P01`–`P12`/`REM-01`–`11` ownership; reconcile all 3 views + remaining effort vs baseline without inventing completion. | **PASS** | [dependency-graph-refined.json](./dependency-graph-refined.json), [dependency-estimate-corrected.md](./dependency-estimate-corrected.md) §2, [stage-and-gate-matrix.md](./stage-and-gate-matrix.md) §3. |
| **G2** | Separate `C004-R1` design start vs `000-R1` authority gates; `C005-R1` G0–G2 ready vs G3/G4 held; `SEC-001` unlock vs QA disposition; `TIMIRE-SEC-001` W0 vs G1; `RIALU-008` parity interface vs final integration; `C002-R2 HOLD` vs reversible prep; external tasks as `external_unknown` (never 0-duration). | **PASS** | [stage-and-gate-matrix.md](./stage-and-gate-matrix.md) §1–2, [dependency-graph-refined.json](./dependency-graph-refined.json). |
| **G3** | Compute lower/upper weighted precedence paths to each milestone; model `1H`/`2H`/`3H` + explicitly bounded AI using feasible RCPSP allocations (not headcount division); critical/slack analysis; sensitivities; distinguish estimates from unmeasured `PROD-001`. | **PASS** | [dependency-estimate-corrected.md](./dependency-estimate-corrected.md) §3–4, `schedule_verifier.py` (`simulate_rcpsp`, `audit_schedule`). |
| **G4** | Deterministic verifier + tests including intentionally inconsistent fixtures; comparison vs original R1; traceable amendment proposal preserving R1 files; stage-unlock table & owner decisions; zero runtime edits, zero calendar promise. | **PASS** | `tools/commercial/{schedule_verifier.py,test_schedule_verifier.py,fixtures/inconsistent_dag_fixtures.json}`, [dependency-estimate-corrected.md](./dependency-estimate-corrected.md) §5, [stage-and-gate-matrix.md](./stage-and-gate-matrix.md) §4. |

---

## 3. Deliverables Index

- [reports/commercial/RIALU-C003-R2/report.md](./report.md) — Executive summary, gate verdicts, limitations & owner actions.
- [reports/commercial/RIALU-C003-R2/dependency-graph-refined.json](./dependency-graph-refined.json) — Machine-readable 58-node refined DAG, rollups, resource/AI profiles & governance invariants.
- [reports/commercial/RIALU-C003-R2/dependency-estimate-corrected.md](./dependency-estimate-corrected.md) — G0 discrepancy audit, G1 work-package split & effort reconciliation, G3 precedence floors & `1H/2H/3H × AI-0/AI-B/AI-B-HIGH-REV` RCPSP results, sensitivities & traceable R1 errata proposal.
- [reports/commercial/RIALU-C003-R2/stage-and-gate-matrix.md](./stage-and-gate-matrix.md) — G2 gate separations, Stage S0–S8 unlock table, `P01`–`P12`/`REM-01`–`11` ownership cross-check & owner decision register.
- [reports/commercial/RIALU-C003-R2/evidence-manifest.md](./evidence-manifest.md) — Pinned remote SHAs, capability discovery, commands, test verdicts & rollback procedure.
- [tools/commercial/schedule_verifier.py](../../../tools/commercial/schedule_verifier.py), [tools/commercial/test_schedule_verifier.py](../../../tools/commercial/test_schedule_verifier.py), [tools/commercial/fixtures/inconsistent_dag_fixtures.json](../../../tools/commercial/fixtures/inconsistent_dag_fixtures.json) — Isolated stdlib-only deterministic verifier, negative fixtures & 15-test regression suite.

---

## 4. Limitations, Overlap & Rollback

1. **Planning Ranges Only — No Calendar Commitment:** All active effort, review effort, gate wait, and bounded AI parameters (`AI-B`) are conservative engineering planning estimates (`[PLANNING_ESTIMATE_NOT_PROD_001]`), not empirical throughput measurements and not committed delivery dates.
2. **External Gates Unestimated:** Legal clearance (`C001-A`), live customer interviews (`C002-R1`), off-Git private hygiene (`PRIV-HYG-01`–`06`), `C002-R2` commercial disposition, and external beta launch (`C005`) have unknown external wait times and remain explicitly `BLOCKED_UNKNOWN_WAIT`.
3. **Zero Overlap / Zero Disruption:** Zero edits to `reports/commercial/RIALU-C003-R1/*`, `docs/commercial/PRD-provisional.md`, runtime application code, database schemas, v2 briefs, or sibling worktrees/branches. Full rollback is `git reset --hard 945dbd0638e20671846f8424351451cecb5274d9` on `commercial/c003-r2`.

---

## 5. Next Step — Stop for Owner Review

Work stops here on branch `commercial/c003-r2` pending owner review of `DEC-C003-R2-01` through `DEC-C003-R2-05` in [stage-and-gate-matrix.md](./stage-and-gate-matrix.md) §4:
1. Review and record owner acceptance of this corrected schedule model before any staffing or calendar planning commitments.
2. Prioritise immediate Stage S1 execution of **`RIALU-000-R1`** (`0.00` slack) and **`RIALU-AUDIT-001`** (`0.05–0.10` wk slack) alongside already-unlocked **`RIALU-C005-R1` G0–G2**.
3. Preserve all commercial release gates (`GATE-REM09-AUTH`, `GATE-C005-R1-G3-RELEASE`, `GATE-C002-R2`, `GATE-C005-EXTERNAL-BETA`) until applicable prerequisite acceptances, legal/security clearances, and live `C002-R1` evidence are recorded.
