# RIALU-C002-R1 — Single-Page Demand Validation Evaluation Scorecard

**Protocol:** [protocol-freeze.md](protocol-freeze.md) (`v1.0-frozen`, `2026-12-24`) · **Schema:** [anonymised-scorecard-schema.json](anonymised-scorecard-schema.json) · **Template:** [anonymised-data-entry-template.json](anonymised-data-entry-template.json)
**Pinned Commits:** Registration `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` · C002 Baseline `aac61503db20f7e567ff75ca33ba49f17ff904de`
**Current Demand Status:** `PENDING` · **Provisional Verdict:** `HOLD` *(0 real interviews conducted; awaiting G1 & G2)*

---

## 1. Study Gates & Quota Tracker `[OBSERVED]`

| Gate | Requirement | Status | Observed Progress |
| --- | --- | --- | --- |
| **G0** | Protocol, C002 sources, `L0`–`L4` rubric, quotas & `D1`–`D5` thresholds frozen | **PASS** | Frozen `2026-12-24` (`v1.0-frozen`) |
| **G1** | Owner-approved private custody, consent notice, outreach wording & incentive policy | **BLOCKED** | Awaiting owner sign-off (`0 / 5` G1 items signed) |
| **G2** | Minimum **16 eligible** (`≥10 S2a/S2b` + `≥6 S1a`), real consented interviews (`18–24` planned; `S1b` control additional only) | **BLOCKED** | Eligible: **0 / 16** (`S2a`: 0, `S2b`: 0 → `S2`: **0 / 10**; `S1a`: **0 / 6**; `S1b` control: 0) |
| **G3** | Validated anonymised coding (`W3`), missingness, bias & adverse-evidence check | **NOT_RUN** | 0 coded rows delivered |
| **G4** | Provisional `D1`–`D4` + kill-switch verdict (`D5` formally pending `C002-R2`) | **NOT_RUN** | `HOLD` until G1–G3 complete |

**Sample Bias & Funnel Snapshot `[OBSERVED]`:** Outreach sent: `0` · Declines: `0` · Non-responses: `0` · Screen-outs: `0` · Warm-network share of eligible: `N/A (target ≤40%)` · OSS-satisfied skeptics included: `0 (target ≥2–4)` · Spend: `€0`.

---

## 2. Frozen `D1`–`D5` Evaluation Matrix

| Dim | Frozen **GO** Threshold | Frozen **PIVOT / NARROW** | Frozen **NO-GO** | Observed Result (`n / N`) | Verdict |
| --- | --- | --- | --- | --- | --- |
| **D1 — Acute Behavioral Pain** | `≥60%` of target (`S2` or `S1a`) show `L2+` on `≥2` core capabilities | `35%–59%` `L2+`, concentrated in `1` core capability | `<35%` `L2+` (mostly `L0`/`L1`) | `S2`: `0 / 0` (`null`) · `S1a`: `0 / 0` (`null`) | **`NOT_RUN`** |
| **D2 — Segment Clarity** | `≥1` sub-segment (`S2a`/`S2b`/`S1a`) shows consistent JTBD, triggers & reachable channel | Pain fragmented into incompatible buyer needs | No coherent external segment emerges | `0` eligible interviews | **`NOT_RUN`** |
| **D3 — WTP & Packaging Fit** | `≥50%` of `S2` VW acceptable `≥$125/mo` (or `≥$1,500/yr` self-hosted) **AND** `≥40%` `S2` at `L3`/`L4` | `S2` WTP `$50–$124/mo` OR self-hosted annual only | Median `S2` `<$50/mo` (or solo-only `<$15/mo` & `<20%` `L3`/`L4`) | WTP `≥$125`: `0 / 0` (`null`) · `S2` `L3`/`L4`: `0 / 0` (`null`) · Median: `null` | **`NOT_RUN`** |
| **D4 — Trust, Deployment & Ceremony** | `≥60%` target accept OSS/inspectable host agent **AND** selective consequential approval | Want visibility/audit **without** decoupled Timire approval (read-only first) | `>50%` reject host daemon w/o SOC 2 OR reject governance outright | Accept both: `0 / 0` (`null`) · Reject w/o SOC 2: `0 / 0` (`null`) | **`NOT_RUN`** |
| **D5 — C001 Reconciliation & Feasibility** | Evaluated only in **`RIALU-C002-R2`** with `C001-A`, `C001-B`, WCAG AAA re-estimate & owner review | Evaluated in `C002-R2` | Evaluated in `C002-R2` | Formally deferred to `RIALU-C002-R2` | **`PENDING`** |

---

## 3. Mandatory Kill-Switches (`KS-1`–`KS-4`)

| ID | Trigger Condition | Observed Count / State | Status |
| --- | --- | --- | --- |
| **KS-1** | `<4` of `16+` eligible interviewees reach `L3` (replaceable budget line) or `L4` (concrete non-prod beta workflow/buyer intro) *(beta interest ≠ paid sale)* | `0 / 0` eligible | **`NOT_EVALUATED`** |
| **KS-2** | Demand exists only among solo devs unwilling to pay `>$15/mo` with zero viable `S2` pull | `0 / 0` eligible | **`NOT_EVALUATED`** |
| **KS-3** | Upstream prerequisites (`C001-A`, `C001-B`, `C002-R1`, `C002-R2`) not reconciled & owner-accepted | `C003` strictly held | **`ACTIVE_HOLD`** |
| **KS-4** | Any commercial path disrupts internal Rialú v2 development or live production | No production/v2 impact | **`CLEAR`** |

---

## 4. Hypothesis & Adverse-Evidence Tracker (Populated in W3/W4)

| Hypothesis Group | IDs Tracked (`Supported / Mixed / Disconfirmed / Not Tested`) | Observed Status |
| --- | --- | --- |
| **Segment & Governance (`H-S1`..`H-S6`)** | `H-S1` (`S1a` pain), `H-S2` (`S2` governance pain), `H-S3` (vendor neutrality), `H-S4` (decoupled approval), `H-S5` (negative-result ledger), `H-S6` (`S1b` exclusion) | `0 / 0 / 0 / 0` *(pending fieldwork)* |
| **Pricing & Scope (`H-P1`..`H-P5`)** | `H-P1` (solo $0 core / ≤$20), `H-P2` (`S2` $100–$200/mo), `H-P3` (flat team/node vs. metered), `H-P4` (ops ROI), `H-P5` (narrow single-org beta feasibility) | `0 / 0 / 0 / 0` *(pending fieldwork)* |
| **Deployment & Licence (`H-D1`)** | Self-hosted local-first (`0`) vs. Hosted UI + private authority (`0`) vs. SaaS-only (`0`) · Open-core vs. commercial licence preference | `0` *(pending fieldwork)* |
| **Top Coded Objections / Missingness** | Controlled objection counts (`host_agent_trust_gap`, `approval_ceremony_friction`, `oss_zero_dollar_floor`, `soc2_required`, etc.) + missingness counts | `0` *(pending fieldwork)* |

---

## 5. Provisional Disposition & Handoff Rule

- **Current Disposition:** **`HOLD`** *(Preparation package complete; stopped at Owner-Input Gate G1 and Quota Gate G2).*
- **Wave 1 Checkpoint Rule:** Pause after 12 interviews (`≥4 S2a`, `≥2 S2b`, `≥4 S1a`, up to `2 S1b` controls) to audit refusal bias, missingness, and interview quality before Wave 2.
- **Downstream Lock:** **`RIALU-C002-R2` and `RIALU-C003` remain strictly parked.** Aggregate results may only enter the public Git repository after explicit owner disclosure approval (`public_disclosure_approved: true`).
