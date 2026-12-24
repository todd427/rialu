# RIALU-C003-R2 — Stage Unlock Matrix, Gate Separations & Ownership Cross-Check (`G1` / `G2` / `G4`)

**Brief:** [briefs/RIALU-C003-R2.md](../../../briefs/RIALU-C003-R2.md)  
**Governing Acceptance & Boundary:** [docs/commercial/owner-acceptance-c003-r1.md](../../../docs/commercial/owner-acceptance-c003-r1.md), [docs/commercial/parallel-engineering.md](../../../docs/commercial/parallel-engineering.md)  
**Refined DAG:** [dependency-graph-refined.json](./dependency-graph-refined.json)  
**Date:** 2026-12-24

---

## 1. Gate G2 — Explicit Stage & Governance Separations

To prevent premature execution, hidden dependencies, or conflation of reversible engineering preparation with commercial release authority, every boundary mandated by Gate G2 is separated cleanly below:

| Separation Axis | Permitted / Unlocked Now (Reversible Prep Only) | Strictly Held / Gated Downstream | Hard Prerequisite to Unlock Downstream |
| --- | --- | --- | --- |
| **`RIALU-C004-R1` Design Start vs. Authority-Dependent Gates** | Once `RIALU-AUDIT-001` is owner-accepted, **`WP-C004-R1-DESIGN`** (G0, G1 draft org/role/packaging map, G3 tradeoffs) may start against accepted `C003-R1` (`3ef2490f`). `C003-R2` is **not** a blocking gate for reversible design. | **`WP-C004-R1-AUTH-FINAL`** (G1 final privileged contract, G2 synthetic authority verification, G4 architectural sign-off) | Owner-accepted **`RIALU-000-R1`** (`GATE-000-R1`) versioned policy/schema + independent architectural review (`GATE-C004-R1-ACCEPT`). No competing runtime authority implementation. |
| **`RIALU-C005-R1` G0–G2 vs. G3–G4** | **`WP-C005-R1-G0-G1` & `WP-C005-R1-G2`** are **`READY NOW`** per `owner-acceptance-c003-r1.md` (`e4b68e62`): synthetic acceptance scenarios, persona/UX/WCAG fixtures, dry-run install/rollback harness & runbook. Must stop cleanly at G3 `HELD`. | **`WP-C005-R1-G3`** (isolated integrated internal candidate evaluation) and **`GATE-C005-R1-G4`** (owner internal beta qualification) | Accepted `C004-R1`, accepted integrated v2 runtime (`GATE-V2-ACCEPT` incl. `006`/`008`/`009`/`010`), `TIMIRE-SEC-001`, `RIALU-SEC-001`, `WP-COST-001-IMPL`, QA disposition (`GATE-QA-C001-B-R1`), integrated `WP-REM09-B`, AND explicit new owner release (`GATE-C005-R1-G3-RELEASE`). |
| **`RIALU-SEC-001` Unlock vs. QA Disposition (`C001-B-R1` / `R2`)** | `WP-C001-B-R1-G0-G3` (`ee255d42`, `a191b2e9`) already audited agent test gaps (`routers/agents.py` mapped to `REM-08`). That read-only audit finding is usable as reference input to `WP-SEC-001-REM08` **without** requiring a branch merge. | **`WP-SEC-001-REM05` & `WP-SEC-001-REM08`** runtime hardening; **`RIALU-C001-B-R2`** selective test candidate | **`RIALU-SEC-001`** unlocks ONLY on `GATE-AUDIT-001` + `GATE-000-R1` + explicit owner path-ownership clearance (`GATE-SEC-001-UNLOCK`) on an approved v2 base (separate from `C001-B-R1` G4 owner merge disposition / `C001-B-R2`). |
| **`TIMIRE-SEC-001` W0 vs. G1 Implementation** | **`WP-TIMIRE-SEC-W0`** (`REM-02` authority audit, migration plan & test inventory) is **VERIFIED COMPLETE (`PASS`) at `49dd3ab1`** (`timire:security/timire-sec-001`). | **`WP-TIMIRE-SEC-G1-G5`** (`release_job` trust split, signed grant atomic claim, concurrency tests) & **`GATE-TIMIRE-SEC`** | Owner-accepted **`RIALU-000-R1`** (`GATE-000-R1`), approved cross-repo interface contract, and explicit owner release for G1 implementation. |
| **`RIALU-008` Parity Interface vs. Final Integration** | **`WP-008-A`** (Timire boundary & parity interface fixtures + local simulator) can start immediately after `GATE-000-R1` + `WP-001`, and **`WP-008-B`** (`REM-04` Ed25519/worker identity/60s) can start after `GATE-000-R1` + `WP-005-A` — unblocking cross-repo Timire parity early. | **`WP-008-C`** (`REM-03` private verifier/emergency) and **`WP-008-D`** (final integration, `P06a` placement replay G5–G6, private UI wiring & runbook) + **`GATE-008-SEC-REVIEW`** | `WP-008-C` requires `GATE-TIMIRE-SEC` + `008-A/B`; `WP-008-D` requires `008-C` + `005-C` (`P06a` telemetry) + `006-B` (UI) + `007-A` (receipts); `GATE-008-SEC-REVIEW` requires independent peer security review. |
| **Reversible Prep vs. Commercial-Only Build / `C002-R2 HOLD`** | Reversible design/planning (`C003-R2`, `C004-R1`, `C005-R1` G0–G2) and shared internal v2 tracks (`AUDIT-001`, `000-R1`, `001–010`, `COST-001`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, `C001-B-R1`) proceed under existing boundaries. | Commercial-only packaging build (**`WP-REM09-A/B`**), commercial distribution, pricing, licence change, contracts, outreach, spend | `WP-REM09-A/B` held behind **`GATE-REM09-AUTH`**; if `C002-R2` records **`HOLD`** or **`NO-GO`**, commercial-only packaging stops cleanly while shared internal v2 continues undisturbed. |
| **External Unestimated Dependencies** | Tracked explicitly as `external_dependency` / `external_gate` nodes with **`null` (`external_unknown`)** elapsed duration. | **`EXT-C001-A-COUNSEL`** (`OD-A1`–`A7`, `BLK-IP-01`–`08`), **`EXT-C002-R1-FIELDWORK`** (`>=16` consented interviews), **`EXT-PRIV-HYG`** (`PRIV-HYG-01`–`06`), **`GATE-C002-R2`**, **`GATE-C005-EXTERNAL-BETA`** | Explicit owner decisions (`OD-A1`–`A7`, `C002-R1` G1), real legal memos & interview quotas, signed `C002-R2` disposition, and separate external beta launch approval. **NEVER modeled as 0-duration promises.** |

---

## 2. Stage-Unlock Table (Ordered Execution Readiness)

| Stage | Work Packages / Gates | Current Status (`2026-12-24`) | Exact Unlock Prerequisites | Required Non-Author Review / Acceptance | Blocking Impact If Delayed |
| :---: | --- | :---: | --- | --- | --- |
| **S0** | `MS-C003-R1-ACCEPTED` (`3ef2490f`), `WP-TIMIRE-SEC-W0` (`49dd3ab1`), `WP-C001-B-R1-G0-G3` (`ee255d42`) | **VERIFIED DONE** *(unmerged/pending downstream gates)* | None (already committed on pinned branches) | Owner disposition still required on `C001-B-R1` G4 (`GATE-QA-C001-B-R1`) & `TIMIRE-SEC-001` W0 | Low for `C001-B-R1` (`10.1–15.6` wks slack); W0 already unblocks `TIMIRE-SEC-001` once `000-R1` lands. |
| **S1** | **`WP-000-R1`**, **`WP-AUDIT-001`**, **`WP-C005-R1-G0-G1 → G2`**, **`MS-C003-R2-REVIEW`** | **READY NOW** *(highest priority: `000-R1` & `AUDIT-001`)* | None (`C005-R1` G0–G2 unlocked by `DEC-C003-01`; `000-R1` & `AUDIT-001` registered `ready`) | Independent security review + owner acceptance for `GATE-000-R1`; owner acceptance for `GATE-AUDIT-001` & `MS-C003-R2-REVIEW` | **`WP-000-R1` has `0.00` slack**; `WP-AUDIT-001` has `0.05–0.10` wk slack. Every 1 wk slip delays the entire programme 1:1. |
| **S2** | **`WP-001`**, **`WP-TIMIRE-SEC-G1-G5`**, **`WP-C004-R1-DESIGN`**, **`WP-COST-001-PREP`**, **`GATE-SEC-001-UNLOCK`** | **HELD ON S1** | `WP-C004-R1-DESIGN` & `WP-COST-001-PREP`: `GATE-AUDIT-001`; `WP-TIMIRE-SEC-G1-G5`: `GATE-000-R1`; `WP-001` & `GATE-SEC-001-UNLOCK`: `GATE-AUDIT-001` + `GATE-000-R1` | `GATE-TIMIRE-SEC` (independent peer sec review); `GATE-SEC-001-UNLOCK` (owner path-ownership clearance) | **`WP-001` has `0.00` slack**; `TIMIRE-SEC` has `2.95–4.05` wks slack; `C004-R1` design has `6.30–10.05` wks slack. |
| **S3** | **`WP-005-A/B/C`**, **`WP-002 → 003 → 004`**, **`WP-006-A`**, **`WP-008-A`**, **`WP-SEC-001-REM05/08`**, **`WP-C004-R1-AUTH-FINAL`** | **HELD ON S2** | `WP-001` unlocks `002`, `005-A`, `006-A`, `008-A`; `GATE-SEC-001-UNLOCK` unlocks `REM05/08`; `WP-C004-R1-DESIGN + GATE-000-R1` unlocks `C004-R1-AUTH-FINAL` | Independent security review on `GATE-SEC-001-REVIEW` & `C004-R1` G4 (`GATE-C004-R1-ACCEPT`) | **`WP-005-A` has `0.00` slack**; `002→003→004` has only `0.50–1.00` wk slack. Maximum parallel fan-out stage! |
| **S4** | **`WP-008-B`**, **`WP-008-C`**, **`WP-006-B`**, **`WP-007-A/B`**, **`WP-009-A`**, **`WP-COST-001-IMPL`**, **`WP-REM09-A`** *(gated)* | **HELD ON S3** | `008-B`: `005-A`; `008-C`: `008-A/B` + `GATE-TIMIRE-SEC`; `006-B`: `006-A + 002–005`; `REM09-A`: `GATE-REM09-AUTH + 006-A + 008-B` | Independent security review planned after `008-D`; owner release required for `GATE-REM09-AUTH` (subject to `C002-R2 HOLD`) | **`WP-008-B` & `WP-008-C` have `0.00` slack**; `WP-006-B` has `0.50–1.00` wk slack. |
| **S5** | **`WP-008-D → GATE-008-SEC-REVIEW`**, **`WP-006-C → GATE-WCAG-AAA-AT`**, **`WP-009-B`**, **`WP-REM09-B`** | **HELD ON S4** | `008-D`: `008-C + 005-C + 006-B + 007-A`; `006-C`: `006-B`; `009-B`: `009-A + 008-D + 007-B`; `REM09-B`: `REM09-A + 009-B + WCAG-AT + SEC-001` | **Mandatory independent peer security review (`GATE-008-SEC-REVIEW`)** + **Mandatory independent manual AT review (`GATE-WCAG-AAA-AT`, 2+ screen readers, 5 palettes / 6 modes)** | **`WP-008-D` & `GATE-008-SEC-REVIEW` have `0.00` slack**; `009-B` (`0.15–0.25`), `REM09-B` (`0.70–1.10`), `WCAG-AT` (`1.30–2.35`). |
| **S6** | **`WP-010-A → WP-010-B → GATE-V2-ACCEPT`** | **HELD ON S5** | `WP-009-B`, `GATE-SEC-001-REVIEW`, `GATE-008-SEC-REVIEW`, `GATE-WCAG-AAA-AT`, `GATE-QA-C001-B-R1` | Owner v2 adoption & Faire retirement decision (`RIALU-010` G4) | **`0.00` slack**; completes internal Rialú 2.0 even if commercial track is on `HOLD`. |
| **S7** | **`GATE-C005-R1-G3-RELEASE → WP-C005-R1-G3 → GATE-C005-R1-G3-REVIEW → GATE-C005-R1-G4`** | **HELD ON S6 + OWNER RELEASE** | `GATE-V2-ACCEPT`, `GATE-C004-R1-ACCEPT`, `WP-C005-R1-G2`, `WP-REM09-B`, `WP-COST-001-IMPL`, explicit owner release | Independent security & manual AT review (`GATE-C005-R1-G3-REVIEW`) + owner internal qualification decision (`GATE-C005-R1-G4`) | **`0.00` slack**; qualifies internal beta candidate only — **NO external pilot**. |
| **S8** | **`EXT-C001-A-COUNSEL`**, **`EXT-C002-R1-FIELDWORK`**, **`EXT-PRIV-HYG`**, **`GATE-C002-R2`**, **`GATE-C005-EXTERNAL-BETA`** | **BLOCKED / PARKED (`UNKNOWN_EXTERNAL_WAIT`)** | `OD-A1`–`A7`, `C002-R1` G1 sign-off, `>=16` live interviews, counsel written clearance (`BLK-IP-01`–`08`), signed `C002-R2` `GO` (or narrowed scope), separate owner external launch approval | Irish IP counsel legal sign-off + frozen `D1`–`D5` / `KS-1`–`KS-4` reconciliation + signed owner launch authority | **Hard-blocks external beta, distribution, pricing, licence change, contracts & branding.** |

---

## 3. `P01`–`P12` (`P04a`/`P06a`) & `REM-01`–`REM-11` Ownership Cross-Check (`G1`)

Verified directly against `docs/commercial/parallel-engineering.md`, `reports/commercial/RIALU-C003-R1/traceability.md`, and all individual v2/security/commercial briefs. **Zero new implementation owners were invented, zero original v2 briefs were modified, and zero duplicate effort exists:**

| ID | Authoritative Owner (Preserved Unchanged) | Mapped Refined Work Package(s) | Duplicate-Effort Check | Reassignment Proposal? |
| --- | --- | --- | :---: | --- |
| **`P01`** | v2 `RIALU-001`, `RIALU-006` | `WP-001`, `WP-006-A/B` | PASS (0 dup) | None |
| **`P02`** | v2 `RIALU-002`, `RIALU-004` | `WP-002`, `WP-004` | PASS (0 dup) | None |
| **`P03`** | v2 `RIALU-003` | `WP-003` | PASS (0 dup) | None |
| **`P04`** | v2 `RIALU-005`, `RIALU-SEC-001` (`REM-08`) | `WP-005-A`, `WP-SEC-001-REM08` | PASS (0 dup) | None |
| **`P04a`** | v2 `RIALU-005` (G5–G6), `RIALU-006` (G5), `RIALU-010` (G1a) | `WP-005-B`, `WP-006-B`, `WP-010-B` | PASS (0 dup) | None |
| **`P05`** | v2 `RIALU-007` (`REM-07`) | `WP-007-A`, `WP-007-B` | PASS (0 dup) | None |
| **`P06`** | `TIMIRE-SEC-001` (`REM-02`), v2 `RIALU-000-R1`, `RIALU-008` | `WP-000-R1`, `WP-TIMIRE-SEC-W0/G1-G5`, `WP-008-A/C/D` | PASS (0 dup) | None |
| **`P06a`** | Timire §11, v2 `RIALU-005` (G7), `RIALU-006` (G6), `RIALU-008` (G5–G6), `RIALU-010` (G1b) | `WP-005-C`, `WP-006-B`, `WP-008-D`, `WP-010-B` | PASS (0 dup) | None |
| **`P07` / `P08`** | v2 `RIALU-000-R1`, `RIALU-008` (`REM-03/04`), `RIALU-SEC-001` (`REM-05/08`), `TIMIRE-SEC-001` (`REM-02`) | `WP-000-R1`, `WP-008-A/B/C/D`, `WP-SEC-001-REM05/08`, `WP-TIMIRE-SEC-G1-G5` | PASS (0 dup) | None |
| **`P09`** | v2 `RIALU-006` (`REM-06`) | `WP-006-A`, `WP-006-B`, `WP-006-C`, `GATE-WCAG-AAA-AT` | PASS (0 dup) | None |
| **`P10`** | v2 `RIALU-COST-001`, `RIALU-007`/`010` (`REM-07`) | `WP-COST-001-PREP/IMPL`, `WP-010-A` | PASS (0 dup) | None *(note: `COST-001` is optional for v2 `010` per its brief, required for commercial `P10` before `C005-R1 G3`)* |
| **`P11`** | v2 `RIALU-009` + Commercial `C004-R1`/`C005-R1` (`REM-09`) | `WP-009-A/B`, `WP-C004-R1-*`, `WP-C005-R1-*`, `WP-REM09-A/B` | PASS (0 dup) | None |
| **`P12`** | v2 `RIALU-010`, `RIALU-008` (freeze) | `WP-010-A/B`, `WP-008-C` | PASS (0 dup) | None |
| **`REM-01`** | `RIALU-C001-B-R1` (and parked `C001-B-R2`) | `WP-C001-B-R1-G0-G3`, `WP-C001-B-R1-G4-CLOSE`, `GATE-QA-C001-B-R1` | PASS (0 dup) | None |
| **`REM-02`** | `TIMIRE-SEC-001` | `WP-TIMIRE-SEC-W0`, `WP-TIMIRE-SEC-G1-G5`, `GATE-TIMIRE-SEC` | PASS (0 dup) | None |
| **`REM-03`** | v2 `RIALU-000-R1` + `RIALU-008` | `WP-008-A` (`0.50–0.75`), `WP-008-C` (`2.00–3.25`) | PASS (0 dup) | None *(clean internal split of `008` parity vs verifier)* |
| **`REM-04`** | v2 `RIALU-005` + `RIALU-008` | `WP-005-A` (adapter identity), `WP-008-B` (`2.00–3.00`, Ed25519/60s) | PASS (0 dup) | None |
| **`REM-05` / `REM-08`** | `RIALU-SEC-001` (+ separate `foxxe-mcp` assignment if library changes) | `WP-SEC-001-REM05`, `WP-SEC-001-REM08` | PASS (0 dup) | None |
| **`REM-06`** | v2 `RIALU-006` | `WP-006-A/B/C`, `GATE-WCAG-AAA-AT` | PASS (0 dup) | None |
| **`REM-07`** | v2 `RIALU-007` + `RIALU-010` | `WP-007-A` (hash-chained receipts), `WP-010-A` (WAL backup/restore drill) | PASS (0 dup) | None |
| **`REM-09`** | `C004-R1` (design) + `C005-R1` (internal rehearsal) + v2 `RIALU-009` (migration core) | `WP-009-A/B`, `WP-C004-R1-*`, `WP-C005-R1-*`, `GATE-REM09-AUTH`, `WP-REM09-A/B` | PASS (0 dup) | None *(commercial packaging implementation gated behind explicit `GATE-REM09-AUTH`)* |
| **`REM-10`** | Conditional (`OD-A5` + separate `git-mcp` brief) | Conditional excluded (`1.5–3.5` active + `0.3` review) | PASS (0 dup) | None |
| **`REM-11`** | Deferred (`C004` multi-tenant SaaS) / Excluded (`Faire`) | Out of provisional MVP | PASS (0 dup) | None |

---

## 4. Owner Decisions Required for Schedule Acceptance (`G4`)

| Decision ID | Decision Required from Owner | Options / Tradeoffs | What It Unlocks (Bounded Only) |
| --- | --- | --- | --- |
| **`DEC-C003-R2-01`** | **Accept corrected `RIALU-C003-R2` schedule model & refined DAG (`MS-C003-R2-REVIEW`)** | `ACCEPTED` / `REVISION_REQUESTED` | Replaces disputed R1 critical-path prose (`12.75–20.0`) with machine-validated `dependency-graph-refined.json` for `C002-R2` `D5` feasibility and staffing analysis. **Not a calendar commitment or release approval.** |
| **`DEC-C003-R2-02`** | **Confirm immediate Stage S1 execution priority (`RIALU-000-R1` & `RIALU-AUDIT-001`)** | Prioritise both immediately (already registered `ready`, `0.00`–`0.10` wk slack) alongside `C005-R1` G0–G2 | Eliminates the `0.00`-slack bottleneck blocking `WP-001`, `TIMIRE-SEC-001` G1, `RIALU-SEC-001`, `RIALU-008`, and `C004-R1` authority gates. |
| **`DEC-C003-R2-03`** | **Select planning staffing tier (`1H` vs `2H` vs `3H`) & independent reviewer resourcing** | **`1H`:** `25.55–39.94` (`AI-B`) / `31.20–48.55` (`AI-0`) wks<br>**`2H` (Engineering Sweet Spot):** `14.51–23.22` (`AI-B`) / `16.60–26.25` (`AI-0`) wks (`82–91%` util)<br>**`3H` (Diminishing Returns):** `10.93–17.60` (`AI-B`) / `13.05–20.00` (`AI-0`) wks (`73–78%` util, precedence-bound) | Guides realistic internal resource planning and dedicated independent security (`sec_reviewer`) & manual WCAG AAA (`at_reviewer`) scheduling. No staffing spend committed without separate approval. |
| **`DEC-C003-R2-04`** | **Disposition on `RIALU-C001-B-R1` G4 (`ee255d42`, `a191b2e9`) & parked `RIALU-C001-B-R2`** | Keep `C001-B-R2` parked vs release selective test candidate after external static review sign-off | Unlocks `GATE-QA-C001-B-R1` without blocking `RIALU-SEC-001` unlock. |
| **`DEC-C003-R2-05`** | **Preserve commercial-only build gate (`GATE-REM09-AUTH`) & external gates (`C002-R2`, `C005` external)** | Keep `WP-REM09-A/B`, `C005-R1` G3/G4, `C002-R2`, and `C005` external beta **held/parked** until `C001-A` (`OD-A1`–`A7`), `C002-R1` (`>=16` interviews), and `PRIV-HYG-01`–`06` clear | Protects internal v2 delivery and prevents unapproved commercial-only spend or premature distribution. |
