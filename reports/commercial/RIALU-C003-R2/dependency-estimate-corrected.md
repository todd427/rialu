# RIALU-C003-R2 — Corrected Dependency DAG, Work-Package Split & Resource-Constrained Schedule Model

**Brief:** [briefs/RIALU-C003-R2.md](../../../briefs/RIALU-C003-R2.md)  
**Accepted Scope Pinned:** `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` (`origin/commercial/c003-r1`; `docs/commercial/PRD-provisional.md` unchanged)  
**Owner Acceptance Receipt:** [docs/commercial/owner-acceptance-c003-r1.md](../../../docs/commercial/owner-acceptance-c003-r1.md)  
**Machine-Readable Refined DAG:** [dependency-graph-refined.json](./dependency-graph-refined.json)  
**Deterministic Verifier & RCPSP Simulator:** [tools/commercial/schedule_verifier.py](../../../tools/commercial/schedule_verifier.py)  
**Date:** 2026-12-24

> **No Calendar Promise & Epistemic Notice:** Every figure below separates **engineering effort (person-weeks)** from **resource-constrained elapsed calendar duration (weeks)** and separates **finite internal engineering milestones** from **unestimated external gates (`BLOCKED / UNKNOWN_EXTERNAL_WAIT`)**. **No calendar delivery date is promised**, no commercial clearance or external beta is authorised, and all bounded AI-assistance assumptions are `[PLANNING_ESTIMATE_NOT_PROD_001]` (explicitly distinct from unmeasured `RIALU-PROD-001` trials). Original `RIALU-C003-R1` files remain **100% unmodified** on disk.

---

## 1. Gate G0 — Exact Reproduction of `RIALU-C003-R1` Critical-Path Discrepancies

Running [tools/commercial/schedule_verifier.py](../../../tools/commercial/schedule_verifier.py) directly against immutable [reports/commercial/RIALU-C003-R1/dependency-graph.json](../RIALU-C003-R1/dependency-graph.json) reproduces all original sums and exposes **five concrete discrepancies** in the R1 G4 report:

### 1.1 Reproduced Original R1 Totals (Verified Exact)
- **Total nodes:** `22` (`18` estimated, `4` unestimated external nodes: `C001-A-COUNSEL-WAVES`, `RIALU-C002-R1-FIELDWORK`, `RIALU-C002-R2`, `C005-ORIGINAL-EXTERNAL-BETA`).
- **Acyclicity & referential integrity:** Valid DAG (topological order length `22`, zero cycles, zero dangling edges, all finite durations non-negative).
- **View 3 Active Engineering Sum:** **`[30.75, 47.50]` eng-wks** (exact match to R1 JSON & report).
- **Shared v2 Deduction Sum:** **`[26.25, 40.50]` eng-wks**.
- **View 1 Net Commercial-Incremental Sum:** **`[4.50, 7.00]` eng-wks** (exact match to R1 JSON & report).

### 1.2 Independent Longest-Path Recomputation vs. R1 Reported Path

Under the original coarse R1 DAG's serial-node assumptions (summing node active effort along precedence edges):

| Target Node | Original R1 Prose Claim | Recomputed Exact Longest Path `[min, max]` | Tied Predecessor Count | Exact Longest Predecessor Path(s) |
| --- | ---: | ---: | :---: | --- |
| `RIALU-008` | *(not listed)* | **`18.75 – 28.00`** | `2` | `{RIALU-000-R1 \| RIALU-AUDIT-001} → RIALU-001-004 → RIALU-005 → RIALU-006 → RIALU-007 → RIALU-008` |
| `RIALU-009` | *(not listed)* | **`19.25 – 29.00`** | `2` | `… → RIALU-008 → RIALU-009` |
| `RIALU-010` | *(not listed)* | **`20.25 – 30.50`** | `2` | `… → RIALU-008 → RIALU-009 → RIALU-010` |
| `REM-09-COMMERCIAL-PACKAGING` | *(not listed)* | **`21.25 – 32.00`** | `2` | `… → RIALU-008 → RIALU-009 → REM-09-COMMERCIAL-PACKAGING` |
| **`RIALU-C005-R1-G3-G4`** | `~12.75 – 20.00` | **`21.75 – 33.00`** | **`2`** | **Path A:** `RIALU-000-R1(0.75/1.0) → RIALU-001-004(3.5/5.5) → RIALU-005(2.5/3.5) → RIALU-006(5.0/7.0) → RIALU-007(1.0/1.5) → RIALU-008(6.0/9.5) → RIALU-009(0.5/1.0) → REM-09-COMMERCIAL-PACKAGING(2.0/3.0) → RIALU-C005-R1-G3-G4(0.5/1.0)`<br>**Path B (Exact Tie):** `RIALU-AUDIT-001(0.75/1.0) → RIALU-001-004 → … → RIALU-C005-R1-G3-G4` |
| `C005-ORIGINAL-EXTERNAL-BETA` | *(external chain)* | **`21.75 – 33.00`** *(if `null` treated as `0` — INVALID; true state is **`BLOCKED / UNKNOWN_EXTERNAL_WAIT`**)* | `2` | Same two engineering paths + `C005-ORIGINAL-EXTERNAL-BETA(null)` — masks unbounded external legal/demand waits. |

### 1.3 Catalogue of All Five Original Discrepancies (`DISC-01` – `DISC-05`)

| ID | Discrepancy | Root Cause & Exact Evidence |
| --- | --- | --- |
| **`DISC-01`** | **Wrong critical path selected (`+9.00` min / `+13.00` max underestimate vs. R1 DAG)** | R1 `dependency-estimate.md` §3.1 traced `RIALU-000-R1 → TIMIRE-SEC-001 → RIALU-008 → …` (`11.25–18.0` in JSON), ignoring that `RIALU-008` in `dependency-graph.json` also depended on `RIALU-007 ← RIALU-006 ← RIALU-005 ← RIALU-001-004 ← {RIALU-000-R1, RIALU-AUDIT-001}`, whose `12.75–18.50` prefix dwarfs `TIMIRE-SEC-001` (`1.5–2.5`), yielding **`21.75–33.00`**. |
| **`DISC-02`** | **R1 prose vs. R1 JSON arithmetic mismatch on the claimed chain itself** | Even on the claimed `primary_security_execution_chain`, JSON node values sum to **`11.25–18.00`**, whereas prose §3.1 reported **`~12.75–20.00`** because prose wrote `RIALU-009` as `1.0–1.5` (JSON: `0.5–1.0`) and `RIALU-C005-R1-G3-G4` as `1.5–2.5` including review (JSON: `0.5–1.0` active). |
| **`DISC-03`** | **Non-existent direct edge in `co_critical_ui_accessibility_chain`** | R1 JSON listed `RIALU-006 → RIALU-010`, which does not exist directly in `RIALU-010.depends_on` (`["RIALU-009", "RIALU-SEC-001", "RIALU-COST-001"]`). Prose also split `RIALU-001 (1.5–2.0)` from `RIALU-001-004 (3.5–5.5)` and mixed review effort into `RIALU-006 (5.75–8.25)` without reflecting either in JSON. |
| **`DISC-04`** | **False serial edge in `external_beta_gating_chain`** | R1 JSON listed `RIALU-C002-R1-FIELDWORK → C001-A-COUNSEL-WAVES → RIALU-C002-R2`, but `C001-A-COUNSEL-WAVES` has `depends_on: []`; legal counsel and customer fieldwork are **parallel** external blockers feeding `RIALU-C002-R2`, not serial. |
| **`DISC-05`** | **Coarse-node false serialization, effort/duration conflation, and `null → 0` hazard** | Bundling `001–004`, `005`, `006`, `007`, `008`, `009`, and `010` forced `RIALU-005` to wait for `002–004` (contradicting `briefs/RIALU-005.md`: `Prerequisites — 001`), forced `RIALU-008` parity/identity work to wait for finished `RIALU-006` manual AT review, conflated engineer-weeks with calendar duration, and allowed `null` external nodes to look like `0`-week paths. |

---

## 2. Gate G1 — Justified Work-Package Split & Zero-Delta Effort Reconciliation

All coarse nodes from `RIALU-C003-R1` (`22` nodes) are refined into **`58` typed nodes** (`37` active engineering work packages, `1` accepted milestone, `15` explicit review/acceptance/release gates, and `5` external-unknown dependencies/gates) strictly grounded in actual brief prerequisites and gate definitions — **without modifying any v2 brief, assigning new owners, or inventing completion**.

### 2.1 Exact Parent-R1 Effort Conservation & Split Justification

| Original R1 Node | R1 Effort `[min, max]` | Refined Work Packages & Explicit Gates | Refined Baseline Sum | Verified Remaining (`945dbd06`) | Brief / Source Justification for Split |
| --- | ---: | --- | ---: | ---: | --- |
| `RIALU-AUDIT-001` | `[0.75, 1.00]` | `WP-AUDIT-001` (`0.75–1.00`) + `GATE-AUDIT-001` (wait `0.20–0.40`) | `[0.75, 1.00]` | `[0.75, 1.00]` | Separates active source audit (`G0–G5`) from owner acceptance wait. |
| `RIALU-000-R1` | `[0.75, 1.00]` | `WP-000-R1` (`0.75–1.00`) + `GATE-000-R1` (wait `0.25–0.50`) | `[0.75, 1.00]` | `[0.75, 1.00]` | Separates offline contract execution (`G0–G6`) from independent review + owner acceptance gate. |
| `RIALU-C001-B-R1` | `[0.25, 0.50]` | `WP-C001-B-R1-G0-G3` (`0.15–0.25` **done at `ee255d42`**) + `WP-C001-B-R1-G4-CLOSE` (`0.10–0.25`) + `GATE-QA-C001-B-R1` | `[0.25, 0.50]` | **`[0.10, 0.25]`** | Deducts ONLY verified G0–G3 completion (`ee255d42`, `a191b2e9`, `413/413`); G4 & `C001-B-R2` remain pending owner disposition. |
| `RIALU-C003-R1` | `[0.00, 0.00]` | `MS-C003-R1-ACCEPTED` (`3ef2490f`, `DEC-C003-01`) | `[0.00, 0.00]` | `[0.00, 0.00]` | Accepted provisional scope milestone; companion `MS-C003-R2-REVIEW` is non-blocking for reversible design prep. |
| `TIMIRE-SEC-001` | `[1.50, 2.50]` | `WP-TIMIRE-SEC-W0` (`0.25–0.40` **done at `49dd3ab1`**) + `WP-TIMIRE-SEC-G1-G5` (`1.25–2.10`) + `GATE-TIMIRE-SEC` | `[1.50, 2.50]` | **`[1.25, 2.10]`** | G2 requirement: separates verified W0 audit (`49dd3ab1`) from G1–G5 implementation blocked on `GATE-000-R1`. |
| `RIALU-SEC-001` | `[2.00, 3.50]` | `GATE-SEC-001-UNLOCK` + `WP-SEC-001-REM05` (`1.00–2.00`) + `WP-SEC-001-REM08` (`1.00–1.50`) + `GATE-SEC-001-REVIEW` | `[2.00, 3.50]` | `[2.00, 3.50]` | `briefs/RIALU-SEC-001.md` G0–G1 (`REM-05`) vs G2–G3 (`REM-08`); separates audit/authority/path ownership from QA merge disposition. |
| `RIALU-001-004` | `[3.50, 5.50]` | `WP-001` (`1.25–2.00`), `WP-002` (`0.75–1.25`), `WP-003` (`0.75–1.00`), `WP-004` (`0.75–1.25`) | `[3.50, 5.50]` | `[3.50, 5.50]` | Unbundles 4 distinct v2 briefs; unlocks `RIALU-005`, `006-A`, `008-A` immediately after `WP-001` per actual brief prerequisites (`005` depends only on `001`). |
| `RIALU-005` | `[2.50, 3.50]` | `WP-005-A` (G1–G4 `P04`, `1.25–1.75`), `WP-005-B` (G5–G6 `P04a`, `0.75–1.00`), `WP-005-C` (G7 `P06a` telemetry, `0.50–0.75`) | `[2.50, 3.50]` | `[2.50, 3.50]` | Mirrors `briefs/RIALU-005.md` gates G1–G4, G5–G6, and G7; unlocks `WP-008-B` (`REM-04`) after `WP-005-A` without waiting for `P04a`/`P06a`. |
| `RIALU-006` | `[5.00, 7.00]` | `WP-006-A` (tokens/5 palettes/local assets/shell, `1.50–2.00`), `WP-006-B` (workflow UI `002–005`/`P04a`/`P06a`, `2.50–3.50`), `WP-006-C` (WCAG AAA matrix & AT remediation, `1.00–1.50`), `GATE-WCAG-AAA-AT` | `[5.00, 7.00]` | `[5.00, 7.00]` | `briefs/RIALU-006.md` Work 1–2 vs Work 3–6 vs G3–G4; allows design tokens/shell to run in parallel with `002–005` and keeps manual AT review strictly independent. |
| `RIALU-007` | `[1.00, 1.50]` | `WP-007-A` (G1–G3 receipts, 5-axis ledger, `REM-07` hash-chain, outbox, `0.65–1.00`), `WP-007-B` (G4 morning cursor UI, `0.35–0.50`) | `[1.00, 1.50]` | `[1.00, 1.50]` | `briefs/RIALU-007.md` backend receipt/ledger contract vs UI review cursor integration. |
| `RIALU-008` | `[6.00, 9.50]` | `WP-008-A` (Work 1 parity interface/simulator, `0.50–0.75`), `WP-008-B` (`REM-04` Ed25519/worker identity/60s, `2.00–3.00`), `WP-008-C` (`REM-03` private verifier/emergency, `2.00–3.25`), `WP-008-D` (final integration + `P06a` G5–G6 + runbook, `1.50–2.50`), `GATE-008-SEC-REVIEW` | `[6.00, 9.50]` | `[6.00, 9.50]` | G2 requirement: splits oversized `6.0–9.5` monolith into parity interface (`008-A`), `REM-04` (`008-B`), `REM-03` (`008-C`), and final integration/P06a (`008-D`). Matches C001-B Table 2.2 (`REM-03` `2.5–4.0` + `REM-04` `2.0–3.0` + `P06a` `1.5–2.5`). |
| `RIALU-COST-001` | `[1.50, 2.50]` | `WP-COST-001-PREP` (`0.50–0.75`, ready prep), `WP-COST-001-IMPL` (`1.00–1.75`) | `[1.50, 2.50]` | `[1.50, 2.50]` | `briefs/RIALU-COST-001.md` explicitly separates synthetic prep from integrated impl and notes `COST-001` is non-blocking for internal `RIALU-010` (while required for commercial `P10` before `C005-R1 G3`). |
| `RIALU-009` | `[0.50, 1.00]` | `WP-009-A` (Work 1–3 dry-run importer, `0.25–0.50`), `WP-009-B` (Work 4 clone/rollback rehearsal, `0.25–0.50`) | `[0.50, 1.00]` | `[0.50, 1.00]` | Separates schema/source mapping (`009-A`) from end-to-end clone rollback verification (`009-B`). |
| `RIALU-010` | `[1.00, 1.50]` | `WP-010-A` (manifest, `P12` extract boundary, `REM-07` WAL restore drill, `0.40–0.60`), `WP-010-B` (integrated walkthrough G1/G1a/G1b/G2/G4, `0.60–0.90`), `GATE-V2-ACCEPT` | `[1.00, 1.50]` | `[1.00, 1.50]` | Separates release manifest/restore verification from end-to-end acceptance walkthrough and owner adoption gate. |
| `RIALU-C004-R1` | `[1.00, 1.50]` | `WP-C004-R1-DESIGN` (G0/G1 draft/G3, `0.60–0.90`), `WP-C004-R1-AUTH-FINAL` (G1 final/G2/G4, `0.40–0.60`), `GATE-C004-R1-ACCEPT` | `[1.00, 1.50]` | `[1.00, 1.50]` | G2 requirement: separates design start (`C003-R1 + AUDIT-001`) from final authority-dependent gates (`000-R1`). |
| `RIALU-C005-R1-PREP` | `[1.00, 1.50]` | `WP-C005-R1-G0-G1` (`0.50–0.75`, **READY NOW**), `WP-C005-R1-G2` (`0.50–0.75`, **READY NOW**) | `[1.00, 1.50]` | `[1.00, 1.50]` | Unlocked immediately by `DEC-C003-01` owner acceptance (`e4b68e62`). |
| `REM-09-COMMERCIAL-PACKAGING` | `[2.00, 3.00]` | `GATE-REM09-AUTH` + `WP-REM09-A` (installer scaffold, SBOM/notices, brand scrub, `1.25–1.75`) + `WP-REM09-B` (integrated packaging & upgrade/rollback, `0.75–1.25`) | `[2.00, 3.00]` | `[2.00, 3.00]` | Separates owner commercial-build gate (`GATE-REM09-AUTH`, subject to `C002-R2 HOLD`), scaffold/SBOM/scrub (`REM09-A`), and final integrated packaging (`REM09-B`). |
| `RIALU-C005-R1-G3-G4` | `[0.50, 1.00]` | `GATE-C005-R1-G3-RELEASE` + `WP-C005-R1-G3` (`0.50–1.00`) + `GATE-C005-R1-G3-REVIEW` + `GATE-C005-R1-G4` | `[0.50, 1.00]` | `[0.50, 1.00]` | Separates owner integration release, active internal acceptance execution, mandatory independent security/AT review, and owner G4 internal-qualification decision. |
| External Nodes (`4` R1 + `EXT-PRIV-HYG`) | `null` | `EXT-C001-A-COUNSEL`, `EXT-C002-R1-FIELDWORK`, `EXT-PRIV-HYG`, `GATE-C002-R2`, `GATE-C005-EXTERNAL-BETA` | **`null` (`external_unknown`)** | **`null` (`external_unknown`)** | Explicitly classified as external dependencies with unknown elapsed waits — **never zero-duration promises**. |

### 2.2 Preserved Three Effort Views — Baseline vs. Verified Remaining Effort (Zero Unexplained Delta)

| Planning View | Historical Baseline Active (`1a901f67`) | Verified Completed (`49dd3ab1` + `ee255d42`) | Remaining Active (`945dbd06`) | Independent Review / Assurance | Remaining Combined Total | Unexplained Delta vs. R1 |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| **View 1 — Net Commercial-Incremental Only** | `4.50 – 7.00` | `0.00 – 0.00` | **`4.50 – 7.00`** | `0.90 – 1.35` | **`5.40 – 8.35`** | `0.00` |
| **View 2 — Reconciled C001-B + Commercial R1** | `19.25 – 30.00` | `0.40 – 0.65` | **`18.85 – 29.35`** | `3.15 – 4.40` | **`22.00 – 33.75`** | `0.00` |
| **View 3 — Full Integrated Programme** | `30.75 – 47.50` | `0.40 – 0.65` | **`30.35 – 46.85`** | `4.65 – 6.90` | **`35.00 – 53.75`** | `0.00` |

*Notes:*
1. **Verified Completed Deductions (`0.40–0.65` eng-wks ONLY):** `WP-TIMIRE-SEC-W0` (`0.25–0.40` eng-wks, verified `PASS` at `49dd3ab1e25ed03f994b62a056f530a9bfc3929b`) and `WP-C001-B-R1-G0-G3` (`0.15–0.25` eng-wks, verified `PASS` G0–G3 at `ee255d42978ba7b0df1a1ecd9eee962f58790337`, candidate `a191b2e9`). Zero unexecuted work is marked complete.
2. **Assurance Accounting (`4.65–6.90` eng-wks):** Includes `0.25` net incremental independent manual AT sign-off for `RIALU-006` on top of the `0.50–1.00` manual AT effort already embedded inside `C001-B`'s `5.0–7.0` prior (`0.75–1.25` total manual AT review), preserving exact apples-to-apples continuity with `C003-R1` Table 2.2.
3. **Conditional Exclusions Preserved Separately:** `REM-10` (`1.5–3.5` active + `0.3` review), `BLK-IP-09` (`0.5–1.0` active + `0.2` review), and `RIALU-PROD-001` (`3.0–5.0` shared v2 research, `NOT_RUN`, off beta critical path).

---

## 3. Refined Dependency DAG & Milestone Precedence Floors (`G3`)

```mermaid
flowchart TD
    %% Foundations
    C003R1["MS-C003-R1-ACCEPTED\n(accepted 3ef2490f)"]
    AUDIT["WP-AUDIT-001 -> GATE-AUDIT-001"]
    R000["WP-000-R1 -> GATE-000-R1"]
    QA["WP-C001-B-R1-G0-G3 (done)\n-> G4-CLOSE -> GATE-QA"]

    %% Parallel tracks
    TIMIRE["WP-TIMIRE-SEC-W0 (done)\n-> G1-G5 -> GATE-TIMIRE-SEC"]
    SEC["GATE-SEC-001-UNLOCK\n-> REM05 + REM08 -> GATE-SEC-001-REVIEW"]
    W001["WP-001 (IDs/Migrations)"]
    W0024["WP-002 -> WP-003 -> WP-004"]
    W005A["WP-005-A (P04 Adapters)"]
    W005BC["WP-005-B (P04a) & WP-005-C (P06a)"]
    W006A["WP-006-A (Tokens/5 Palettes/Shell)"]
    W006B["WP-006-B (Workflow UI)"]
    W006C["WP-006-C -> GATE-WCAG-AAA-AT"]
    W007["WP-007-A (Receipts) -> WP-007-B (UI)"]
    W008A["WP-008-A (Parity Interface)"]
    W008B["WP-008-B (REM-04 Ed25519/60s)"]
    W008C["WP-008-C (REM-03 Verifier/Emerg)"]
    W008D["WP-008-D (P06a + Final) -> GATE-008-SEC-REVIEW"]
    WCOST["WP-COST-001-PREP -> WP-COST-001-IMPL"]
    W009["WP-009-A -> WP-009-B"]
    W010["WP-010-A -> WP-010-B -> GATE-V2-ACCEPT"]

    %% Commercial R1
    C004D["WP-C004-R1-DESIGN"]
    C004F["WP-C004-R1-AUTH-FINAL -> GATE-C004-R1-ACCEPT"]
    C005P["WP-C005-R1-G0-G1 -> G2 (READY NOW)"]
    REM09["GATE-REM09-AUTH -> WP-REM09-A -> WP-REM09-B"]
    C005G3["GATE-C005-R1-G3-RELEASE -> WP-C005-R1-G3\n-> GATE-C005-R1-G3-REVIEW -> GATE-C005-R1-G4"]

    %% External unknown blockers
    EXTL["EXT-C001-A-COUNSEL (UNKNOWN)"]
    EXTD["EXT-C002-R1-FIELDWORK (UNKNOWN)"]
    EXTH["EXT-PRIV-HYG (UNKNOWN)"]
    C002R2["GATE-C002-R2 (PARKED / UNKNOWN)"]
    C005EX["GATE-C005-EXTERNAL-BETA (BLOCKED / UNKNOWN)"]

    C003R1 --> C004D
    C003R1 --> C005P
    AUDIT --> W001
    AUDIT --> C004D
    AUDIT --> SEC
    AUDIT --> WCOST
    R000 --> W001
    R000 --> TIMIRE
    R000 --> SEC
    R000 --> W008A
    R000 --> W008B
    R000 --> C004F
    QA --> W010

    W001 --> W0024
    W001 --> W005A
    W001 --> W006A
    W001 --> W008A
    W005A --> W005BC
    W005A --> W008B
    W005A --> W007
    W0024 --> W006B
    W0024 --> W007
    W005BC --> W006B
    W006A --> W006B
    W006B --> W006C
    W006B --> W007
    W006B --> W008D
    W006B --> WCOST

    W008A --> W008C
    W008B --> W008C
    TIMIRE --> W008C
    W008C --> W008D
    W005BC --> W008D
    W007 --> W008D
    W008D --> W009
    W008D --> W010
    SEC --> W010
    W006C --> W010
    W009 --> W010

    C004D --> C004F
    C004F --> REM09
    W006A --> REM09
    W008B --> REM09
    W009 --> REM09
    W006C --> REM09
    SEC --> REM09

    W010 --> C005G3
    C004F --> C005G3
    C005P --> C005G3
    REM09 --> C005G3
    WCOST --> C005G3

    EXTL --> C002R2
    EXTD --> C002R2
    C003R1 --> C002R2
    C005G3 --> C005EX
    C002R2 --> C005EX
    EXTL --> C005EX
    EXTH --> C005EX
```

### 3.1 Weighted Precedence Floors by Milestone (Infinite Engineering Capacity — Lower Bound Only)

| Milestone | Active Engineering Path Only `[min, max]` | Active + Mandatory Gate/Review Waits `[min, max]` | Calendar Forecast Status |
| --- | ---: | ---: | --- |
| `GATE-AUDIT-001` | `0.75 – 1.00` wks | `0.95 – 1.40` wks | Finite engineering-only floor |
| `GATE-000-R1` | `0.75 – 1.00` wks | `1.00 – 1.50` wks | Finite engineering-only floor |
| `WP-C005-R1-G2` *(ready now)* | `1.00 – 1.50` wks | `1.00 – 1.50` wks | Finite engineering-only floor |
| `GATE-C004-R1-ACCEPT` | `1.75 – 2.50` wks | `2.20 – 3.40` wks | Finite engineering-only floor |
| `GATE-TIMIRE-SEC` (`REM-02`) | `2.00 – 3.10` wks | `2.55 – 4.20` wks | Finite engineering-only floor |
| `GATE-SEC-001-REVIEW` (`REM-05/08`) | `1.75 – 3.00` wks | `2.45 – 4.40` wks | Finite engineering-only floor |
| `GATE-WCAG-AAA-AT` (`REM-06`) | `7.75 – 11.50` wks | `8.50 – 13.00` wks | Finite engineering-only floor |
| `GATE-008-SEC-REVIEW` (`REM-03/04` + `P06a`) | `8.75 – 13.50` wks | `9.40 – 14.75` wks | Finite engineering-only floor |
| `WP-REM09-B` (integrated packaging) | `9.75 – 15.25` wks | `10.00 – 15.75` wks | Finite engineering-only floor *(held on `GATE-REM09-AUTH`)* |
| `GATE-V2-ACCEPT` (`RIALU-010` G4) | `10.00 – 15.50` wks | `10.70 – 16.85` wks | Finite engineering-only floor |
| **`GATE-C005-R1-G4`** *(Internal Beta Qualification)* | **`10.50 – 16.50` wks** | **`12.05 – 19.55` wks** | Finite internal engineering-only floor (**NOT external beta**) |
| `GATE-C002-R2` *(Commercial Go/No-Go)* | **`BLOCKED_UNKNOWN`** | **`BLOCKED_UNKNOWN`** | Blocked on `EXT-C001-A-COUNSEL`, `EXT-C002-R1-FIELDWORK` |
| **`GATE-C005-EXTERNAL-BETA`** *(External Pilot)* | **`BLOCKED_UNKNOWN`** | **`BLOCKED_UNKNOWN`** | Hard-blocked on `EXT-C001-A-COUNSEL`, `EXT-C002-R1-FIELDWORK`, `EXT-PRIV-HYG`, `GATE-C002-R2` |

### 3.2 Critical Path vs. Near-Critical & High-Slack Tasks (to `GATE-C005-R1-G4`, Active + Gate Waits)

- **Critical Path (`slack = 0.00` on BOTH min & max — `12.05 – 19.55` wks floor):**
  `WP-000-R1 (0.75/1.00)` → `GATE-000-R1 (0.25/0.50)` → `WP-001 (1.25/2.00)` → `WP-005-A (1.25/1.75)` → `WP-008-B (2.00/3.00)` → `WP-008-C (2.00/3.25)` → `WP-008-D (1.50/2.50)` → `GATE-008-SEC-REVIEW (0.40/0.75)` → `WP-010-A (0.40/0.60)` → `WP-010-B (0.60/0.90)` → `GATE-V2-ACCEPT (0.30/0.60)` → `GATE-C005-R1-G3-RELEASE (0.25/0.50)` → `WP-C005-R1-G3 (0.50/1.00)` → `GATE-C005-R1-G3-REVIEW (0.35/0.70)` → `GATE-C005-R1-G4 (0.25/0.50)`.
- **Near-Critical Chains (Slack `<= 2.5` wks — immediately turn critical on minor slip or resource contention):**
  - `WP-AUDIT-001 → GATE-AUDIT-001`: slack **`0.05 – 0.10` wks** (effectively co-critical at day 1!)
  - `WP-009-B`: slack **`0.15 – 0.25` wks**
  - `WP-002 → WP-003 → WP-004 → WP-006-B`: slack **`0.50 – 1.00` wks**
  - `WP-REM09-B`: slack **`0.70 – 1.10` wks**
  - `WP-005-B` (`P04a`) / `WP-005-C` (`P06a`): slack **`0.75 – 2.00` wks**
  - `WP-006-C → GATE-WCAG-AAA-AT` (`REM-06` manual AT): slack **`1.30 – 2.35` wks**
- **Moderate / High-Slack Parallel Work (Ideal for Early Parallel Lanes / Background Agents):**
  - `WP-007-A/B` (`1.80–3.50` wks), `WP-008-A` parity interface (`2.75–4.00` wks), `WP-TIMIRE-SEC-G1-G5 → GATE-TIMIRE-SEC` (`2.95–4.05` wks), `WP-COST-001-IMPL` (`2.70–4.60` wks), `WP-REM09-A` (`3.20–5.60` wks), `WP-C004-R1` (`6.30–10.05` wks), `WP-SEC-001-REM05/08` (`6.95–10.85` wks), `WP-C005-R1-G0-G2` (`9.70–15.35` wks), `WP-C001-B-R1-G4-CLOSE` (`10.10–15.60` wks).

---

## 4. Machine-Validated RCPSP Schedule Model: 1, 2 & 3 Effective Human Capacities + Bounded AI (`G3`)

### 4.1 Model Mechanics & Explicit Distinction from `RIALU-PROD-001`
Unlike naive `effort / headcount` division, [tools/commercial/schedule_verifier.py](../../../tools/commercial/schedule_verifier.py) executes an **exact event-driven Resource-Constrained Project Scheduling Problem (RCPSP)** simulator followed by an **independent sweep-line feasibility auditor** verifying zero precedence violations, zero resource over-allocations, zero hidden/duplicate allocations, and strict **conservation of human attention**:
$$\text{human\_attention} \times \text{task\_duration} = \alpha_{\text{category}} \times \text{remaining\_effort} \times \text{split\_overhead}$$

- **Resource Pools Enforced Simultaneously:**
  - `human_eng`: `1.0`, `2.0`, or `3.0` effective human engineers (with realistic skill caps across `systems_security`, `backend_core`, `frontend_a11y`, `commercial_qa_ops`).
  - `owner_gate`: `1.0` (single-threaded owner review/decision authority — NEVER parallelized across AI).
  - `sec_reviewer`: `1.0` independent security reviewer (distinct from author; NEVER self-reviewed or AI-accelerated).
  - `at_reviewer`: `1.0` independent manual assistive-technology reviewer (`NVDA`/`VoiceOver`/`Orca`; NEVER AI-accelerated).
  - `ai_worktree_compute`: `2` isolated CPU worktree/CI slots (`1H`) or `4` slots (`2H`/`3H`).
- **Three Explicitly Bounded AI-Assistance Regimes (`[PLANNING_ESTIMATE_NOT_PROD_001]`):**
  - **`AI-0` (Unassisted Human Baseline):** $\alpha = 1.00$ across all tasks, `1.0` human focus per task (`0%` AI compression).
  - **`AI-B` (Bounded Parallel AI-Assisted):** Amdahl-capped human effort factors: `0.75` for `implementation_scaffold_tests`, `0.88` for `security_authority_protocol`, `0.95` for `manual_human_at_ux_acceptance`, and **`1.00` (0% compression)** for all human gates and independent reviews. Non-critical implementation work may split human attention (`0.50` human + `10%` context-switch overhead + `1` AI worktree slot); critical, security, and manual AT tasks receive dedicated `1.0` human focus. Blended human active effort reduction is **`~18.6%`** (`1.23×` effective throughput — strictly conservative and far below unmeasured `RIALU-PROD-001`'s `1.5×–3×` hypothesis, which remains **`NOT_RUN`** and prohibited as a planning commitment).
  - **`AI-B-HIGH-REV` (Review Bottleneck Stress Test):** Same coding bounds as `AI-B`, plus `+25%` independent review load, `2.0×` gate/review turnaround waits, and `1.15×` split context-switch overhead.

### 4.2 Feasible Resource-Constrained Elapsed Calendar Weeks to Internal Beta Qualification (`GATE-C005-R1-G4`)

> **Reminder:** These are **elapsed calendar weeks to internal isolated beta qualification (`GATE-C005-R1-G4`) ONLY**, assuming continuous staffing, timely owner gates, and authorised internal packaging (`GATE-REM09-AUTH`). **External beta (`GATE-C005-EXTERNAL-BETA`) remains `BLOCKED / UNKNOWN_EXTERNAL_WAIT` in every row.**

| Effective Human Capacity | AI Regime (`[NOT PROD-001]`) | Remaining Active Effort (eng-wks) | Effective Human Effort (eng-wks) | Independent Review Effort (eng-wks) | Precedence Floor (wks) | **Feasible Elapsed Makespan to `GATE-C005-R1-G4` (wks)** | Elapsed to `GATE-V2-ACCEPT` (wks) | Human Utilization | Avg / Peak AI Worktrees |
| :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`1H`** | `AI-0` (Unassisted) | `30.35 – 46.85` | `30.35 – 46.85` | `4.65 – 6.90` | `12.05 – 19.55` | **`31.20 – 48.55`** | `29.85 – 44.85` | `96.5% – 97.3%` | `0.00 / 0` |
| **`1H`** | `AI-B` (Bounded AI) | `30.35 – 46.85` | `24.70 – 38.24` | `4.65 – 6.90` | `10.52 – 17.20` | **`25.55 – 39.94`** | `23.79 – 36.23` | `95.7% – 96.7%` | `0.85–0.86 / 1` |
| **`1H`** | `AI-B-HIGH-REV` (2× waits) | `30.35 – 46.85` | `24.70 – 38.24` | `5.81 – 8.63` | `12.32 – 20.75` | **`26.40 – 41.64`** | `23.17 – 33.24` | `91.8% – 93.6%` | `0.81–0.83 / 1` |
| **`2H`** | `AI-0` (Unassisted) | `30.35 – 46.85` | `30.35 – 46.85` | `4.65 – 6.90` | `12.05 – 19.55` | **`16.60 – 26.25`** | `15.05 – 23.55` | `89.2% – 91.4%` | `0.00 / 0` |
| **`2H`** | `AI-B` (Bounded AI) | `30.35 – 46.85` | `24.70 – 38.24` | `4.65 – 6.90` | `10.52 – 17.20` | **`14.51 – 23.22`** | `12.36 – 19.39` | `82.3% – 85.1%` | `1.46–1.51 / 2` |
| **`2H`** | `AI-B-HIGH-REV` (2× waits) | `30.35 – 46.85` | `24.70 – 38.24` | `5.81 – 8.63` | `12.32 – 20.75` | **`16.27 – 25.72`** | `13.41 – 20.68` | `74.3% – 75.9%` | `1.31–1.35 / 2` |
| **`3H`** | `AI-0` (Unassisted) | `30.35 – 46.85` | `30.35 – 46.85` | `4.65 – 6.90` | `12.05 – 19.55` | **`13.05 – 20.00`** | `11.70 – 17.30` | `77.5% – 78.1%` | `0.00 / 0` |
| **`3H`** | `AI-B` (Bounded AI) | `30.35 – 46.85` | `24.70 – 38.24` | `4.65 – 6.90` | `10.52 – 17.20` | **`10.93 – 17.60`** | `9.60 – 14.95` | `72.8% – 75.7%` | `2.04–2.12 / 3` |
| **`3H`** | `AI-B-HIGH-REV` (2× waits) | `30.35 – 46.85` | `24.70 – 38.24` | `5.81 – 8.63` | `12.32 – 20.75` | **`12.83 – 22.07`** | `10.66 – 17.72` | `58.4% – 64.9%` | `1.71–1.90 / 3` |

### 4.3 Key Analytical Takeaways & Sensitivity Tests

| Sensitivity Scenario | Result (`[min, max]` wks) | Strategic / Planning Takeaway |
| --- | ---: | --- |
| **Linear-scaling refutation (`1H → 2H → 3H`, `AI-0`)** | `31.20–48.55` → `16.60–26.25` → `13.05–20.00` | `2H` captures `~46–47%` calendar reduction (`89–91%` utilization). `3H` adds `+50%` staffing cost for only `3.55–6.25` wks saved (`78%` util) because the `12.05–19.55` wk serial security/review precedence floor dominates. Naive `1H/3` (`10.40–16.18`) is **infeasible**. |
| **Human review bottleneck (`2H AI-B` vs `2H AI-B-HIGH-REV`)** | `14.51–23.22` → `16.27–25.72` (`+1.76–2.50` wks) | Doubling human review/gate turnaround waits **erases ~85% of bounded AI coding gains** (bringing `2H AI-B-HIGH-REV` right back to unassisted `2H AI-0` `16.60–26.25`). Investing in timely independent security & AT reviewers yields more calendar leverage than adding more parallel AI agents. |
| **Slow review on unassisted `2H AI-0` (`2.0×` gate waits)** | `18.15 – 29.65` wks (`+1.55–3.40` wks) | Confirms owner & independent review latency sits directly on the critical path (`6` serial review/owner gates on the critical chain!). |
| **Skill specialization vs. fungible staff (`2H/3H`, no skill caps)** | `2H AI-0`: `16.35–26.05` (`-0.25` wks); `3H AI-B`: `10.93–17.60` (`0.00` wks) | Skill caps add only `0.20–0.25` wks at `2H` and `0.00` wks at `3H` because precedence (`000-R1 → 001 → 005-A → 008-B/C/D → 010 → C005-R1 G3`) is the true bottleneck — **provided** at least 1 dedicated `systems_security` engineer and 1 dedicated `frontend_a11y` engineer are staffed. |
| **Formal `C002-R2 HOLD` (`GATE-REM09-AUTH` blocked)** | Shared v2 `GATE-V2-ACCEPT`: **`11.65–18.59`** (`2H AI-B`); `GATE-C005-R1-G4`: **`BLOCKED_UNKNOWN_WAIT`** | Proves architectural decoupling: if `C002-R2` records `HOLD`, shared internal Rialú 2.0 still completes cleanly with zero wasted commercial-only packaging spend. |
| **External Beta (`GATE-C005-EXTERNAL-BETA`, `3H AI-B`)** | **`BLOCKED_UNKNOWN_WAIT`** (`null`) | Even with 3 engineers + AI, external private beta has **no finite calendar forecast** until `EXT-C001-A-COUNSEL`, `EXT-C002-R1-FIELDWORK`, `EXT-PRIV-HYG`, and `GATE-C002-R2` clear. Confirms the historical `8–12 week` external beta hypothesis remains **structurally unviable**. |

---

## 5. Exact Traceable Amendment Proposal for Preserved `RIALU-C003-R1` Files (`G4`)

Per `briefs/RIALU-C003-R2.md`, **no file under `reports/commercial/RIALU-C003-R1/` or `docs/commercial/PRD-provisional.md` has been modified**. If the owner later chooses to issue a formal pointer amendment (never rewriting `3ef2490f` history), the exact minimal traceable errata are:

1. **`reports/commercial/RIALU-C003-R1/dependency-graph.json` (`critical_path` object, lines 60–81):**
   - **Erratum:** Superseded by [reports/commercial/RIALU-C003-R2/dependency-graph-refined.json](./dependency-graph-refined.json) (`schema_version: 2.0.0`). Record that the original 22-node coarse graph's weighted longest path to `RIALU-C005-R1-G3-G4` is `[21.75, 33.00]` (2 tied paths via `RIALU-000-R1` and `RIALU-AUDIT-001`), not the `primary_security_execution_chain` (`[11.25, 18.00]`), and remove the non-existent direct edges `RIALU-006 → RIALU-010` and `RIALU-C002-R1-FIELDWORK → C001-A-COUNSEL-WAVES`.
2. **`reports/commercial/RIALU-C003-R1/dependency-estimate.md` (§3.1 & §4.1, lines 135–165):**
   - **Erratum:** Supersede the `~12.75–20.0 eng-wks` critical-path claim and `~35%–45%` 2-engineer compression prose with the machine-validated work-package DAG (`10.50–16.50` active / `12.05–19.55` active+gate precedence floor) and RCPSP 1H/2H/3H schedule matrix in Sections 3–4 of this document.
3. **`docs/commercial/PRD-provisional.md`:** **ZERO changes required** (accepted provisional scope, personas, authority defaults, WCAG 2.2 AAA + 5 palettes, and frozen `C002-R1` thresholds remain 100% intact).
