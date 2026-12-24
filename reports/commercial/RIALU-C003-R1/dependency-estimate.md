# RIALU-C003-R1 — Dependency DAG & Revised Engineering Effort Estimate (`G4`)

**Brief:** [briefs/RIALU-C003-R1.md](../../../briefs/RIALU-C003-R1.md)  
**Prior Effort Baseline:** `RIALU-C001-B` (`746de12fcd7582f0512d66416da480cc71e07b34`, `16.0 – 24.5 eng-wks` scoped local-first single-org beta preserving WCAG 2.2 AAA)  
**Governing Sequence:** [docs/commercial/parallel-engineering.md](../../../docs/commercial/parallel-engineering.md)  
**Machine-Readable Graph:** [dependency-graph.json](./dependency-graph.json)  
**Date:** 2026-12-24

> **Planning & No-Calendar-Promise Notice:** All figures below are **engineering planning ranges in engineer-weeks** for reversible internal preparation and `C002-R2` `D5` feasibility reconciliation. **No calendar delivery date is promised**, no external beta is authorised, and external legal/demand/review wait times are tracked separately from active engineering effort.

---

## 1. End-to-End Dependency DAG

```mermaid
flowchart TD
    %% Track A: Foundational Audits & Contracts
    AUDIT["RIALU-AUDIT-001\nFull source audit\n(ready, v2)"]
    R000R1["RIALU-000-R1\nAuthority contract 60s/30s/900s/72h\n(ready, v2)"]
    C001BR1["RIALU-C001-B-R1\nREM-01 test qualification\n(ready, integration)"]
    C003R1["RIALU-C003-R1\nProvisional Commercial PRD\n(this brief — owner review)"]

    %% Track B: Security & Shared v2 Core
    TIMIRE["TIMIRE-SEC-001\nREM-02 release_job split\n(W0 ready; impl held on 000-R1)"]
    RSEC["RIALU-SEC-001\nREM-05/08 auth, egress, agent tests\n(held on AUDIT-001 + 000-R1)"]
    V001["RIALU-001..004\nUnified IDs, Ideas/MCP, Provisioning\n(v2 core)"]
    V005["RIALU-005\n4+1 Adapters, P04a, P06a telemetry\n(v2 core, REM-04 partial)"]
    V006["RIALU-006\nUnified UI: WCAG 2.2 AAA + 5 Palettes\n(v2 core, REM-06)"]
    V007["RIALU-007\nDecisions, Negative Results, Receipts\n(v2 core, REM-07)"]
    V008["RIALU-008\nTimire Queue, P06a, Private Controls\n(v2 core, REM-03/04)"]
    V009["RIALU-009\nReversible Migration & Rollback\n(v2 core, P11)"]
    V010["RIALU-010\nIntegrated v2 Acceptance\n(v2 core, P12)"]
    VCOST["RIALU-COST-001\nSpend provenance & idle detection\n(v2 P10)"]
    VPROD["RIALU-PROD-001\nProductivity benchmark (A-D)\n(v2 — independent of beta)"]

    %% Track C: Commercial R1 Engineering Preparation
    C004R1["RIALU-C004-R1\nLocal-first arch & packaging design\n(held on C003-R1 + AUDIT-001)"]
    C005P["RIALU-C005-R1 G0-G2\nAcceptance & UX fixtures prep\n(held on C003-R1)"]
    REM09["REM-09 Implementation\nClean-room installer, SBOM, brand scrub\n(commercial incremental)"]
    C005G3["RIALU-C005-R1 G3-G4\nInternal Integrated Candidate Eval\n(held on owner release + manual AT/sec review)"]

    %% Track D: Legal, Demand & Commercial Release Gates
    C001AL["C001-A Counsel Waves 1-3\nOD-A1..A7, BLK-IP-01..08\n(external legal gate)"]
    C002R1["RIALU-C002-R1 W2-W4\nLive interviews >=16 (10 S2, 6 S1a)\n(blocked at owner G1)"]
    C002R2["RIALU-C002-R2\nOwner GO / PIVOT / HOLD / NO-GO\n(parked)"]
    C005EXT["C005 Original — External Beta\nBLOCKED until all commercial gates"]

    %% Dependencies
    AUDIT --> RSEC
    AUDIT --> C004R1
    R000R1 --> TIMIRE
    R000R1 --> RSEC
    R000R1 --> V001
    R000R1 --> V008
    R000R1 --> C004R1
    C001BR1 --> RSEC

    C003R1 --> C004R1
    C003R1 --> C005P

    V001 --> V005
    V001 --> V006
    V001 --> VCOST
    V005 --> V006
    V005 --> V007
    V005 --> V008
    V006 --> V007
    V006 --> V008
    V007 --> V008
    TIMIRE --> V008
    V008 --> V009
    V009 --> V010
    RSEC --> V010
    VCOST --> V010
    V010 --> VPROD

    C004R1 --> REM09
    V009 --> REM09
    C004R1 --> C005G3
    C005P --> C005G3
    REM09 --> C005G3
    V010 --> C005G3

    C001AL --> C002R2
    C002R1 --> C002R2
    C003R1 --> C002R2
    C005G3 --> C005EXT
    C002R2 --> C005EXT
    C001AL --> C005EXT
```

---

## 2. Prior Reconciliation (`C001-B` `16.0–24.5 eng-wks`) & Shared-v2 Deductions Without Double Counting

### 2.1 Why Double Counting Must Be Prevented
`RIALU-C001-B` (`746de12f`) estimated **`16.0 – 24.5 engineer-weeks`** for a single engineer to close all security, WCAG 2.2 AAA UI, and packaging items (`REM-02`–`REM-09`) required for a local-first single-org beta. However, per `docs/commercial/parallel-engineering.md`, **nearly all of `REM-01`–`REM-08` are shared v2 / Timire / security engineering tracks that Rialú 2.0 already requires for internal adoption**, while only **`REM-09`**, **`C004-R1`**, **`C005-R1`**, and clean-room commercial packaging/hygiene (`BLK-IP-06`/`07`) are **net commercial-incremental work**. Conversely, `C001-B`'s prior focused on security/UI/packaging remediations and did **not** separately tally non-remediation v2 core briefs (`RIALU-001`–`004`, `P04a`/`P06a` full breadth, `RIALU-COST-001`, `RIALU-009`–`010`) or explicit independent assurance / owner-review buffers.

To give the owner complete financial and schedule honesty **without double counting a single week**, Table 2.2 splits every work item cleanly into:
1. **C001-B Prior (`16.0–24.5 eng-wks`)**
2. **Shared v2 / Timire / SEC Core Attribution** (deducted from commercial-incremental cost because it is built once on the shared v2 codebase)
3. **Net Commercial-Incremental Engineering Effort** (the marginal engineering effort *above* shared v2 required to produce an internal commercial beta candidate)
4. **Independent Assurance & Review Effort** (tracked explicitly so peer security review, manual WCAG 2.2 AAA AT review, and owner review are never hidden)

### 2.2 Itemised Effort Reconciliation Table (Engineer-Weeks, 1 FTE = 1 eng-wk)

| Workstream / Item | Owner Track | C001-B Prior (eng-wks) | Revised Total Effort (eng-wks) | Shared v2 Deduction (eng-wks) | Net Commercial-Incremental (eng-wks) | Independent Review / QA Overhead (eng-wks) | Notes & Reconciliation Rationale |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **`REM-01` (Baseline QA qualification)** | `RIALU-C001-B-R1` | 0.0 *(0.25 spent)* | **0.25 – 0.5** | `0.25 – 0.5` | **0.0** | `0.2` (independent reviewer) | Independent audit & selective port of `C001-B` test-only fixes onto v2. |
| **`REM-02` (Timire `release_job` split)** | `TIMIRE-SEC-001` | 1.5 – 2.5 | **1.5 – 2.5** | `1.5 – 2.5` | **0.0** | `0.3 – 0.5` (peer sec review) | Shared Timire hardening; cross-repo assignment after `RIALU-000-R1`. |
| **`REM-03` (Strip view-plane execution / private verifier)** | v2 `000-R1` + `008` | 2.5 – 4.0 | **2.5 – 4.0** | `2.5 – 4.0` | **0.0** | `0.5 – 0.75` (peer sec review) | Shared v2 trust boundary (`P07`/`P08`). |
| **`REM-04` (Per-device Ed25519 + scoped worker identity)** | v2 `005` + `008` | 2.0 – 3.0 | **2.0 – 3.0** | `2.0 – 3.0` | **0.0** | `0.3 – 0.5` (peer sec review) | Shared v2 fleet identity & `60s` staleness / replay bounds. |
| **`REM-05` (Fail-closed OAuth/WS auth hardening)** | `RIALU-SEC-001` (+ `foxxe-mcp` if needed) | 1.0 – 2.0 | **1.0 – 2.0** | `1.0 – 2.0` | **0.0** | `0.25 – 0.4` (peer sec review) | Fixes `validate_token_resource`, static bearer bypass, WS query-string auth. |
| **`REM-06` (Unified UI: WCAG 2.2 AAA + 5 Palettes + local assets)** | v2 `RIALU-006` | 5.0 – 7.0 | **5.0 – 7.0** | `5.0 – 7.0` | **0.0** | `0.75 – 1.25` *(manual AT review across 2+ screen readers — incl. 0.5–1.0 inside prior + 0.25 independent sign-off)* | Zero AA downgrade; all 5 palettes (`System` Light+Dark); bundles Chart.js locally (`BLK-IP-07`). |
| **`REM-07` (Hash-chained receipts + WAL backup/proved restore)** | v2 `RIALU-007` + `010` | 1.0 – 1.5 | **1.0 – 1.5** | `1.0 – 1.5` | **0.0** | `0.2` (peer review) | Shared v2 audit & recovery integrity. |
| **`REM-08` (Egress SSRF + path containment + agent route tests)** | `RIALU-SEC-001` | 1.0 – 1.5 | **1.0 – 1.5** | `1.0 – 1.5` | **0.0** | `0.25` (peer sec review) | Replaces lost agent route coverage from `test_cc_wrapper.py` retirement. |
| **`REM-09` (Local-first installer, upgrade/rollback, recovery runbook, SBOM/notices, brand scrub)** | `C004-R1` + `C005-R1` + v2 `009` | 2.0 – 3.0 | **2.5 – 4.0** | `0.5 – 1.0` *(v2 `009` migration/rollback core)* | **2.0 – 3.0** | `0.4 – 0.6` (ops/packaging review) | Includes `+0.5–1.0` wk delta for CycloneDX/SPDX SBOM, `THIRD_PARTY_NOTICES`, `BLK-IP-06` retired brand scrub & single-org bootstrap UX. |
| **Subtotal A — C001-B Prior Reconciled (`REM-01`–`REM-09`)** | **Shared + Commercial** | **`16.0 – 24.5`** | **`16.75 – 26.0`** | **`14.75 – 23.0`** | **`2.0 – 3.0`** | **`2.65 – 3.65` *(net incremental beyond prior's embedded 0.5–1.0 AT)*** | **Exact bridge from C001-B prior (`+0.75–1.5` wks for `C001-B-R1` + `BLK-IP-06/07` hygiene).** |
| **Commercial R1 Design & Internal Acceptance Prep (`C004-R1` + `C005-R1` G0–G4)** | Commercial R1 | *(Not in C001-B)* | **2.5 – 4.0** | `0.0` | **2.5 – 4.0** | `0.5 – 0.75` (independent arch/UX review) | `C004-R1` architecture/threat/packaging design (`1.0–1.5`), `C005-R1` synthetic harness/UX fixtures (`1.0–1.5`), `C005-R1` G3–G4 integrated execution & manual UX sessions (`0.5–1.0`). |
| **Additional Shared v2 Core Needed for Full MVP Journeys (`000-R1`, `AUDIT-001`, `001`–`004`, `005` adapters/`P04a`, `008` `P06a`, `COST-001`, `010`)** | Shared v2 Core | *(Assumed internal v2 in C001-B)* | **11.5 – 17.5** | `11.5 – 17.5` | **0.0** | `1.5 – 2.5` (v2 gate reviews) | `AUDIT-001` + `000-R1` (`1.5–2.0`), `001`–`004` (`3.5–5.5`), `005` 4+1 adapters & `P04a` (`2.5–3.5`), `008` `P06a` placement (`1.5–2.5`), `COST-001` (`1.5–2.5`), `010` integration (`1.0–1.5`). |
| **Conditional Items (Excluded from Base Totals)** | | | | | | | |
| *`REM-10` (Clean-room BYO memory interface + optional `git-mcp`)* | Conditional (`OD-A5`) | *(2.0 – 4.0 if incl.)* | **1.5 – 3.5** *(if triggered)* | `0.5 – 1.0` | **1.0 – 2.5** *(if triggered)* | `0.3` (legal + sec review) | Zero `mnemos` code reuse; `git-mcp` only if selected. |
| *`BLK-IP-09` (Vendor-published Docker GPL compliance pipeline)* | Conditional (`OD-A4`) | *(Not in C001-B)* | **0.5 – 1.0** *(if Docker)* | `0.0` | **0.5 – 1.0** *(if Docker)* | `0.2` (counsel review) | Avoided if `OD-A4` selects wheel/package + customer-built container. |
| *`RIALU-PROD-001` (4-arm productivity benchmark)* | Shared v2 Research | *(Separate)* | **3.0 – 5.0** *(separate)* | `3.0 – 5.0` | **0.0** | Blinded assessors | Explicitly **not** on the beta critical path; feeds post-beta evidence only. |

### 2.3 Three Non-Overlapping Roll-Up Views (Zero Double Counting)

| Planning View | Active Engineering Effort | Independent Review / Manual AT / Assurance | Combined Total Effort | What It Answers for Owner (`C002-R2` `D5`) |
| --- | ---: | ---: | ---: | --- |
| **View 1 — Net Commercial-Incremental Delta Only** *(assuming shared v2 `000-R1`..`010` + `TIMIRE-SEC-001` + `RIALU-SEC-001` + `REM-06` are already funded for internal Rialú 2.0)* | **`4.5 – 7.0 eng-wks`** (`REM-09` `2.0–3.0` + `C004-R1`/`C005-R1` `2.5–4.0`) | **`0.9 – 1.35 eng-wks`** | **`5.4 – 8.35 eng-wks`** | True marginal engineering cost of commercialising local-first Rialú on top of completed internal v2. |
| **View 2 — Reconciled C001-B Remediation + Commercial Scope** *(direct apples-to-apples revision of C001-B's `16.0–24.5` prior, assuming v2 feature foundations exist)* | **`19.25 – 30.0 eng-wks`** (Subtotal A `16.75–26.0` + `C004-R1`/`C005-R1` `2.5–4.0`) | **`3.15 – 4.40 eng-wks`** | **`22.40 – 34.40 eng-wks`** | Full security + WCAG AAA + packaging + internal acceptance effort without counting v2 feature briefs (`001`–`004`, `P04a`/`P06a`, `COST-001`). |
| **View 3 — Full End-to-End Integrated Programme** *(if commercial timeline must absorb 100% of unstarted shared v2 + Timire + SEC + commercial packaging from today's `1a901f67` baseline)* | **`30.75 – 47.5 eng-wks`** (`19.25–30.0` + `11.5–17.5` v2 core) | **`4.65 – 6.90 eng-wks`** | **`35.40 – 54.40 eng-wks`** | Honest ceiling if a single team builds all unstarted shared v2 + commercial MVP sequentially from scratch. Confirms the original `8–12 week` hypothesis is **structurally unviable** for full integrated delivery without either prior v2 completion or explicit scope narrowing. |

---

## 3. Critical Path & Parallelisable Workstreams

### 3.1 Critical Path (Serial Bottleneck Chain)
Starting from `2026-12-24` (`1a901f67`):

1. **Critical Path — Shared Security & Execution Track (Longest Technical Chain):**
   `RIALU-000-R1` (`0.75–1.0 wk` + owner review) → `TIMIRE-SEC-001` (`REM-02`, `1.5–2.5 wks`) → `RIALU-008` (`REM-03`/`04` + `P06a`, `6.0–9.5 wks` combined) → `RIALU-009` (`1.0–1.5 wks`) → `REM-09` Packaging (`2.0–3.0 wks`) → `RIALU-C005-R1` G3–G4 Internal Acceptance + Independent Security/AT Review (`1.5–2.5 wks`).
   - **Critical Path Active Engineering Length:** **`~12.75 – 20.0 eng-wks`** (plus owner/security/AT review gates between stages).
2. **Co-Critical Path — Accessible UI Track (`P09` / `REM-06`):**
   `RIALU-001` (`1.5–2.0 wks`) → `RIALU-005` (`2.5–3.5 wks`) → `RIALU-006` (`REM-06` WCAG 2.2 AAA + 5 Palettes + local assets + manual AT evaluation, `5.75–8.25 wks` incl. review) → `RIALU-010` / `C005-R1` G3 (`1.5–2.5 wks`).
   - **Co-Critical Path Active Engineering Length:** **`~11.25 – 16.25 eng-wks`**.
3. **External Non-Engineering Commercial Critical Path (Blocks External Beta `C005` Original — NOT Internal `C005-R1`):**
   Owner `C002-R1` G1 sign-off → `C002-R1` Live Interviews (`>=16` eligible) + `C001-A` Irish Counsel Stages 1–3 & 5 (`OD-A1`–`OD-A7`, `BLK-IP-01`–`08`) → `C002-R2` Owner Disposition → External Beta Launch Approval.

### 3.2 Parallelisable Tracks (Zero Merge-Conflict / Clean Ownership Boundaries)

| Parallel Lane | Eligible Work Items | Prerequisites to Start |
| --- | --- | --- |
| **Lane 1 — Contracts, Audit & Security Core** | `RIALU-000-R1`, `RIALU-AUDIT-001`, `RIALU-C001-B-R1`, then `TIMIRE-SEC-001`, `RIALU-SEC-001`, `RIALU-008` | `000-R1`/`AUDIT-001`/`C001-B-R1` ready now; `TIMIRE-SEC-001` W0 ready now |
| **Lane 2 — Data Model, Collaboration & Fleet Observation** | `RIALU-001` → `RIALU-002`/`003`/`004` + `RIALU-005` (4+1 adapters, `P04a`, `P06a` telemetry) + `RIALU-COST-001` + `RIALU-007` | Accepted `RIALU-000-R1` + `AUDIT-001` |
| **Lane 3 — Accessible UI & UX Assurance** | `RIALU-006` (`REM-06`: design tokens for all 5 palettes, semantic layout, Playwright/`axe-core`, manual AT review) + `C005-R1` UX harness | `RIALU-001` contracts (token & layout system can prototype against synthetic fixtures early) |
| **Lane 4 — Commercial R1 Design & Rehearsal Prep** | `RIALU-C004-R1` (architecture/packaging design) + `RIALU-C005-R1` G0–G2 (synthetic acceptance & UX fixtures) | Owner acceptance of **`RIALU-C003-R1`** (+ `AUDIT-001` for `C004-R1`) |
| **Lane 5 — Owner-Led Legal & Customer Discovery** | `C001-A` Stage 1 counsel quotes/instruction (`OD-A2`) + `C002-R1` live interviews (owner-controlled) + `PRIV-HYG-01`–`06` off-Git | Explicit owner decisions (`OD-A1`–`OD-A7`, `C002-R1` G1) |

---

## 4. Staffing Scenarios, Review Needs & External Dependency Risks

### 4.1 Staffing Scenarios (Active Engineering Throughput — No Promised Calendar Dates)

| Staffing Profile | Best-Fit Lane Split | Expected Compression vs 1-Engineer Serial | Required Non-Author Reviewers |
| --- | --- | --- | --- |
| **1 Full-Stack / Systems Engineer** | Serial across Lanes 1 → 2 → 3 → 4 | `1.0×` (baseline; every view above runs sequentially) | Independent peer security reviewer (`REM-02`..`05`, `08`), independent manual AT/WCAG reviewer (`REM-06`), owner gate reviewer. |
| **2 Engineers (Recommended if `C002-R2` = `GO`)** | **Eng A:** Security/Backend/Timire/Packaging (Lanes 1 + 4 + `001`/`005`/`008`/`009`) **Eng B:** Accessible Frontend/UX/Workflows (Lane 3 `RIALU-006` + `002`/`003`/`004`/`007`/`COST-001` UI + `C005-R1` Playwright/`axe`) | Compresses elapsed active engineering by **`~35%–45%`** (bounded by the `~12.75–20.0 eng-wk` critical path plus gate handoffs). | Same independent reviewers (Eng A & Eng B can peer-review each other's non-security code, but **independent security & manual AT review** remain required before qualification claims). |

### 4.2 External & Programme Dependency Risk Register

| Risk ID | Risk Description | Likelihood | Impact | Mitigation / Guardrail |
| --- | --- | :---: | :---: | --- |
| **`RISK-DEP-01`** | **Irish IP Counsel & Trademark Clearance Latency (`BLK-IP-01`–`08`):** External legal memos, IP assignment deed, and Class 9/42 searches run on external schedules outside engineering control. | High | Blocks external beta (`C005` original) & `C002-R2` `D5` | Stage 1 scoping memo (`€1.5k–€3.5k` est.) decouples legal feasibility early (`OD-A2`) before committing Stage 2–5 spend. |
| **`RISK-DEP-02`** | **`C002-R1` Live Interview Recruitment Pace (`>=16` eligible, `<=40%` warm):** Recruiting `>=10` independent `S2` teams with real consent takes unpredictable calendar time and may yield `PIVOT` or `NO-GO`. | High | Directly reshapes or stops commercial scope (`C002-R2`) | Keep `C003-R1` / `C004-R1` / `C005-R1` G0–G2 strictly reversible and avoid building commercial-only code (`REM-09`) before `C002-R2` signal. |
| **`RISK-DEP-03`** | **Cross-Repository Coordination (`timire`, `foxxe-mcp`, optional `git-mcp`):** `REM-02`, potential `REM-05` library pins, and optional `REM-10` live in separate repos requiring distinct assignments and version alignment (`BLK-IP-12`). | Medium | Critical-path slip on `RIALU-008` / `RIALU-SEC-001` | Pin exact SHAs across repos; keep Rialú local simulators aligned to accepted `RIALU-000-R1` & Timire §11 contracts. |
| **`RISK-DEP-04`** | **Manual Assistive-Technology & WCAG 2.2 AAA Verification Bottleneck:** Automated `axe-core` cannot certify AAA; real screen-reader (`NVDA`/`VoiceOver`/`Orca`) and cognitive/reflow review can surface late interaction defects. | Medium | Blocks WCAG 2.2 AAA conformance claim (`RIALU-006` G4) | Embed semantic landmarks, 5-palette AAA contrast tokens, `44×44` targets, and `320px` reflow from day 1 of `RIALU-006`; schedule mid-build AT checkpoint before G3. |
| **`RISK-DEP-05`** | **AI Provider CLI / Hook Churn (`AGY`, `Codex`, `Claude Code`, `MCode`):** Third-party agent CLIs change flags, hooks, and pricing frequently (`C002` `SRC-01`..`05`). | High | Adapter maintenance overhead | Enforce explicit version-range declarations, automatic degradation to `OBSERVATION_ONLY`, portable Markdown/JSON handovers, and zero implied provider parity. |
| **`RISK-DEP-06`** | **`RIALU-AUDIT-001` / `RIALU-000-R1` Discovery Surprises:** Full line-by-line audit of all 19 routers and Faire/Timire sources may uncover additional hidden coupling or legacy route authority. | Medium | Expands `RIALU-SEC-001` or `RIALU-001` scope | Gate `RIALU-SEC-001` and `C004-R1` explicitly on accepted `RIALU-AUDIT-001` and `RIALU-000-R1` before writing runtime security code. |
