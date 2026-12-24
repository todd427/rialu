# RIALU-C003-R1 — Epistemic Ledger, Assumptions Register & Owner Decisions Required

**Brief:** [briefs/RIALU-C003-R1.md](../../../briefs/RIALU-C003-R1.md)  
**Provisional PRD:** [docs/commercial/PRD-provisional.md](../../../docs/commercial/PRD-provisional.md)  
**Date:** 2026-12-24  
**Registration Commit:** `1a901f67f512625c82a7d532461d68f95406f9c4` (`commercial/c003-r1`)

> **Strict Governance Rule:** No assumption below is treated as validated fact. Zero customer interviews have been conducted (`0 / 16+` in `C002-R1`), zero Irish IP counsel advice has been obtained (`C001-A`), zero production security remediation has landed (`C001-B`), and zero commercial launch, licensing, pricing, contract, or distribution approval exists.

---

## 1. Epistemic Four-Bucket Separation (`G0`)

| Bucket | Verified Contents (Pinned `2026-12-24`) | What This Permits / Prohibits |
| --- | --- | --- |
| **1. `[VERIFIED_CAPABILITY]`** | **Production source (`1a901f67` / `8ca353fc`):** FastAPI + SQLite (`24` tables, `19` routers, `7` MCP tools, `1,240`-line worker agent with CPU/RAM/GPU/thermal/load & Claude/tmux scan, Fly/Railway poller, Suim spend receiver, CF Access + origin guard). **Test-only branch (`746de12f`):** `420/420` offline pytest suite + `11/11` synthetic authority model (not yet reconciled to v2). **Unmerged offline model (`3439ae5c`):** `37` policy contract tests (superseded by `RIALU-000-R1` spec `41656eb7`). **Adjacent repos (`C001`):** `timire` (`42/42`), `foxxe-mcp` (`136/136`), `git-mcp` (`281/281`). | Permits reusing v2 data/API/agent/Timire foundations without creating a second runtime fork. **Prohibits** claiming full v2 `P01`–`P12` completion (`0/14` meet v2 acceptance today) or production security from offline simulations. |
| **2. `[UNRESOLVED_RIGHTS_SECURITY]`** | **Security (`C001-B`):** `REM-02`–`REM-09` unimplemented in production (`SEC-PRIV-01`..`12`); `PRIV-HYG-01`–`06` remain `OWNER_CUSTODY_UNVERIFIED_OFF_GIT`; `foxxe-mcp` `validate_token_resource` warning active. **Rights & Brand (`C001-A`):** `BLK-IP-01`–`BLK-IP-08` unresolved (`10/12` repos unlicensed including public `rialu`, split founder/corporate attribution without IP assignment deed, `12.3%`–`92.2%` AI `Co-Authored-By:` trailers, zero formal trademark clearance for `Glicra`/`Rialú`/`Timire`, residual `Faire` identifiers, external CDN assets, no commercial EULA/privacy notice); conditional `BLK-IP-09`/`10`/`11`. | **Strictly BLOCKS** external distribution, commercial contracts, licensing changes, public commercial branding, clean commercial repo creation, and any production security claim. |
| **3. `[COMMERCIAL_HYPOTHESIS]`** | Target segments (`S1a`, `S2a`, `S2b`), JTBD resonance, local-first self-hosting acceptance (`H-D1`), willingness-to-pay (`$125–$200/mo` team or `$1,500–$3,000/yr` self-hosted; `$0` or `$12–$20/mo` solo), licensing option (`L2` vs `L1` vs `L3`), flat team/host packaging (`H-P3`), optional clean-room BYO memory adapter demand (`OD-A5`), HCI usability targets, and `RIALU-PROD-001` business-planning uplift targets (`60–75%` overhead, `50–100%` uplift, `3x` capacity). | Permits reversible requirements design (`C003-R1`), synthetic architecture (`C004-R1`), and internal fixture planning (`C005-R1` G0–G2). **Prohibits** citing any price, segment size, conversion rate, or productivity uplift as validated demand. |
| **4. `[EVIDENCE_MISSING]`** | `0 / 16+` live consented interviews (`C002-R1` stopped at G1/G2); `RIALU-AUDIT-001` full file-level source audit not yet executed; `RIALU-000-R1` (`41656eb7`) offline execution & owner acceptance pending; `RIALU-C001-B-R1` independent test-repair qualification pending; `TIMIRE-SEC-001` & `RIALU-SEC-001` unexecuted; `AGY`/`Codex`/`MCode` installed-client qualification unexecuted; manual WCAG 2.2 AAA AT review (`NVDA`/`VoiceOver`/`Orca`) unexecuted; `RIALU-PROD-001` human trials unexecuted; Irish IP counsel written memo unobtained. | Every missing item MUST remain labelled `UNVERIFIED` / `NOT_RUN` / `BLOCKED` until real evidence lands. |

---

## 2. Commercial & Product Assumptions Register (`ASM-01` – `ASM-16`)

| ID | Category | Assumption Statement (`[COMMERCIAL_HYPOTHESIS]`) | Linked Validation Mechanism | Impact If Falsified |
| --- | --- | --- | --- | --- |
| **`ASM-01`** | Segment / Pain | Small hybrid AI teams (`S2a`/`S2b`, 2–15 staff) experience recurring `L2+` governance/fleet/decision pain across `>=2` Rialú capabilities (`H-S2`). | `C002-R1` `D1` (`>=60%` `L2+` across `>=10 S2`) | Triggers `D1` `PIVOT/NARROW` (single-capability wedge) or `NO-GO` (`<35%`). |
| **`ASM-02`** | Segment / Exclusion | Solo builders (`S1a`) serve primarily as a secondary wedge rather than standalone commercial SaaS economics (`H-P1`, `KS-2`). | `C002-R1` `KS-2` + `S1a` quota (`>=6`) | If `S2` pull fails and only `<=$15/mo` solo demand exists, **`KS-2` triggers automatic `NO-GO`** for commercial SaaS. |
| **`ASM-03`** | Deployment | Target `S2` buyers accept local-first single-organisation self-hosting (with inspectable host agent) without requiring hosted multi-tenant SaaS or SOC 2 Type II in private beta (`H-P5`, `H-D1`). | `C002-R1` `D4` + `H-D1` | If buyers refuse both self-hosting AND small-vendor SaaS without SOC 2, `D4` scores `NO-GO` (unbridgeable deployment deadlock). |
| **`ASM-04`** | Trust / Ceremony | Target buyers value decoupled human approval (`private_control` + Timire claim) for consequential jobs and do not reject it as excessive ceremony (`H-S4`). | `C002-R1` `D4` (`>=60%` acceptance) + `C005-R1` HCI timing (`<=60s` grant review) | If buyers demand passive visibility without gated dispatch, `D4` triggers `PIVOT/NARROW` to read-only observability + audit first (still preserving no-execution on hosted plane). |
| **`ASM-05`** | Pricing / WTP | `>=50%` of `S2` buyers report Van Westendorp acceptable price `>=$125/mo` per team (or `>=$1,500/yr` self-hosted) AND `>=40%` show `L3`/`L4` commitment (`H-P2`). | `C002-R1` `D3` + `KS-1` (`>=4/16+` `L3`/`L4`) | `$50–$124/mo` forces `PIVOT/NARROW` to lightweight annual self-hosted license; `<$50/mo` or `KS-1` triggers `NO-GO`. |
| **`ASM-06`** | Packaging | Buyers prefer predictable flat team + enrolled-host bands over metered per-token or per-agent-hour markups (`H-P3`). | `C002-R1` `H-P3` | Re-test packaging model in `C002-R2`; never add hidden token markups without buyer evidence. |
| **`ASM-07`** | Vendor Independence | Running `>=2` AI providers weekly and avoiding vendor lock-in is an active buying criterion (`H-S3`). | `C002-R1` `H-S3` | If single-vendor lock-in is acceptable to buyers, multi-provider adapter priority drops and value prop narrows to GPU/thermal/decision governance. |
| **`ASM-08`** | Negative Results | Preserving negative scientific/engineering results and stop-rationale in a searchable ledger is actively valued by `S2b`/`S2a` (`H-S5`). | `C002-R1` `H-S5` | Demote investigation notebook weight relative to fleet/queue controls in commercial messaging (keep in shared v2). |
| **`ASM-09`** | Licensing | Testing `L2` (permissive inspectable `rialu-agent` + proprietary governance core) against `L1` (all-proprietary) satisfies buyer trust (`B3`) while protecting commercial IP. | `C001-A` Irish counsel (`CNSL-03`) + `C002-R1` `H-D1` | Counsel or buyer feedback may mandate `L1`, `L3`, or `L4` (internal-only); zero licence change until `OD-A3` + counsel sign-off. |
| **`ASM-10`** | BYO Memory | A clean-room BYO local memory adapter interface (zero `mnemos` code/corpus reuse) satisfies recall demand without triggering `BLK-IP-10` AGPL/corpus risk. | `OD-A5` + `C002-R1` interviews | If buyers show zero recall demand, drop `REM-10` entirely; if buyers demand hosted Mnemos, keep out of MVP (`C001` showed unviable COGS/AGPL effort). |
| **`ASM-11`** | Provider Adapters | `AGY`, `Codex`, `Claude Code`, and `MCode` can be observed and invoked safely via bounded worker templates and portable handovers without pretending identical hook parity. | `RIALU-005` contract fixtures + separately approved installed-client qualification | Any provider lacking stable hooks degrades explicitly to `OBSERVATION_ONLY` + portable handover pack. |
| **`ASM-12`** | Accessibility Cost | Shared v2 `RIALU-006` delivers WCAG 2.2 AAA + all 5 palettes within `5.0–7.0 eng-wks` (including `0.5–1.0 wk` manual AT review). | `RIALU-006` execution + manual AT evaluation (`NVDA`/`VoiceOver`/`Orca`) | If manual AT remediation reveals complex widget gaps, schedule expands honestly; **no silent downgrade to AA**. |
| **`ASM-13`** | Packaging Format | Python wheel/package + customer-built container (`OD-A4` Candidate A) is acceptable to `S2` self-hosters and avoids container GPL-2.0 redistribution (`BLK-IP-09`). | `OD-A4` + `C002-R1` deployment questions + `C004-R1` G3 | If buyers insist on vendor-published pre-built Docker images, add `BLK-IP-09` GPL source-offer pipeline and effort buffer. |
| **`ASM-14`** | Support Burden | Single-org self-hosted teams (`S2`) can be supported asynchronously via runbooks and redacted diagnostic bundles without 24/7 SRE on-call or remote vendor access. | `C005-R1` internal rehearsal + future pilot support telemetry | If buyers require 24/7 SLA or managed hosting, commercial economics must be re-evaluated in `C002-R2`. |
| **`ASM-15`** | Shared v2 Delivery | Shared v2 tracks (`000-R1`, `AUDIT-001`, `001`–`010`, `TIMIRE-SEC-001`, `RIALU-SEC-001`) execute cleanly without destabilising live production (`KS-4`). | v2 gate acceptance + `RIALU-C001-B-R1` | Any risk to internal v2/production triggers **`KS-4` automatic `HOLD`**. |
| **`ASM-16`** | Productivity Claims | `RIALU-PROD-001` hypotheses (`60–75%` orchestration overhead reduction, `50–100%` productivity uplift, `3x` capacity) remain unestablished until measured. | `RIALU-PROD-001` G3–G8 blinded trials | Prohibited from appearing in any commercial marketing or ROI promise unless `RIALU-PROD-001` reaches `SUPPORTED` with CI lower bound `>= 1.5x` and passing quality gate. |

---

## 3. Preserved `C002-R1` Frozen Gates (`D1`–`D5`) & Mandatory PRD Revision Matrix (`G3`)

Per `briefs/RIALU-C003-R1.md` G3 and `0e4aa30d:reports/commercial/RIALU-C002-R1/protocol-freeze.md`, `D1`–`D5` and `KS-1`–`KS-4` remain **100% frozen and unwaived**. When `RIALU-C002-R2` produces a signed owner disposition, this provisional PRD MUST be revised strictly according to the table below:

| `C002-R2` Disposition | Trigger Condition (Frozen `C002-R1` / `C002-R2` Rules) | Mandatory Action on `docs/commercial/PRD-provisional.md` & Downstream Tracks |
| --- | --- | --- |
| **`GO`** | `C002-R1` G1 & G2 quotas met (`>=16` eligible: `>=10 S2`, `>=6 S1a`), zero kill-switches (`KS-1`–`KS-4`) fired, `D1`–`D4` all score `GO`, AND `D5` reconciles `C001-A` counsel memo + `C001-B` security plan + WCAG 2.2 AAA effort + explicit signed owner approval. | Promote this provisional draft into final `C003` PRD (updating Sections 3 & 9 with observed `C002-R1` segment/WTP/packaging/BYO evidence and counsel-approved licensing `OD-A3`/`OD-A4`). Unlock `C004`/`C005` external-beta tracks **only as each `BLK-IP-01`–`08` and `REM-01`–`09` gate closes**. |
| **`PIVOT / NARROW`** | Zero kill-switches fired, zero dimensions score `NO-GO`, and `>=1` of `D1`–`D5` scores `PIVOT/NARROW` (e.g., `D1` single-capability wedge, `D3` `$50–$124/mo` annual self-hosted only, or `D4` passive visibility/audit before gated dispatch). | Issue scoped `PRD-v1-narrowed.md` cutting unvalidated journeys (e.g., drop optional `REM-10` BYO memory; sequence passive observability + `P04a`/`P06a`/audit ahead of full dispatch workflow if `D4` pivots). **Preserve** untrusted-view-plane safety (`P08`), private authority for any enabled action (`P07`), and WCAG 2.2 AAA + 5 palettes (`P09`) unless owner signs a separate written amendment. Re-estimate `dependency-estimate.md`. |
| **`HOLD`** | `C002-R1` quotas unmet (`<16` eligible or high missingness), `KS-3` active (missing counsel/security/owner reconciliation), or unresolved `OD-A1`–`OD-A7`. | Keep `PRD-provisional.md` frozen as reversible planning scope. **Block** all commercial-only build/distribution/contract/brand spend (`C003`–`C005` original stay parked). Continue **only** shared internal v2 tracks (`000-R1`, `AUDIT-001`, `001`–`010`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, `C001-B-R1`) that serve internal operations. |
| **`NO-GO`** | `KS-1` (`<4/16+` `L3`/`L4`) or `KS-2` (solo-only `<=$15/mo` with zero `S2` pull) fires, OR any of `D1`–`D5` scores `NO-GO`, OR owner declines commercialisation. | Mark `PRD-provisional.md` `ARCHIVED_NO_GO`. Permanently cancel commercial packaging (`REM-09` commercial distribution), pricing, EULA, trademark filings, and external beta (`C003`–`C005`). Preserve all shared v2 engineering assets (`P01`–`P12`, WCAG 2.2 AAA, private authority) strictly for internal Rialú 2.0 (or separately approved non-commercial open source). |

---

## 4. Complete Pending Owner Decisions Register (`G0` / `G3`)

No decision below may be self-authorised by engineering.

### 4.1 Inherited Rights & Brand Decisions (`C001-A` — `OD-A1`–`OD-A7`, All Still `PENDING`)

| ID | Decision Required | Blocks | Current Status |
| --- | --- | --- | --- |
| **`OD-A1`** | Select target Irish legal entity to hold commercial IP & contract with customers | `BLK-IP-01`, `CNSL-01`, commercial contracts | `PENDING` |
| **`OD-A2`** | Authorise obtaining 2–3 written fee quotes for Stage 1 Irish IP counsel memo (`€1.5k–€3.5k` est., unvalidated) and decide timing vs `C002-R1` Wave 1 | `BLK-IP-01`..`05` | `PENDING` |
| **`OD-A3`** | Select provisional licensing hypothesis (`L2` inspectable agent + proprietary core vs `L1` all-proprietary vs `L3` open-core CE) to test with counsel & `C002-R1` | `BLK-IP-04`, `CNSL-03`, final packaging | `PENDING` |
| **`OD-A4`** | Select preferred distribution format: Python wheel/package + customer-built container vs vendor-published Docker images | `BLK-IP-07`, `BLK-IP-09`, `C004-R1` G3 | `PENDING` |
| **`OD-A5`** | Confirm clean-room BYO local memory interface (zero `mnemos` code/corpus reuse) vs keeping memory completely out of MVP | Determines whether `BLK-IP-10` stays bypassed | `PENDING` |
| **`OD-A6`** | Select primary commercial mark(s) (`Glicra`, `Rialú`/`Rialu`, `Timire`) for formal Class 9 & 42 trademark clearance searches | `BLK-IP-05`, public commercial branding | `PENDING` |
| **`OD-A7`** | Confirm clean separate commercial repository (if `C002-R2` approves `GO`) to protect public internal `rialu` repo | `BLK-IP-02`, `CNSL-02` | `PENDING` |

### 4.2 Programme, Architecture & Commercial Scope Decisions (`DEC-C003-01` – `DEC-C003-09`)

| ID | Decision Required from Owner | Prerequisite / Source | What It Unlocks (Bounded Only) | Current Status |
| --- | --- | --- | --- | --- |
| **`DEC-C003-01`** | Review and record `ACCEPTED` / `REVISION_REQUESTED` on **`RIALU-C003-R1`** provisional PRD, traceability, HCI/UX plan, and dependency estimate | This delivery (`commercial/c003-r1`) | Unlocks **`RIALU-C004-R1`** (once `AUDIT-001` also accepted) and **`RIALU-C005-R1` G0–G2** (planning/fixtures only). **Does NOT unlock external beta.** | `PENDING` |
| **`DEC-C003-02`** | Review and accept **`RIALU-000-R1`** execution & updated `policy-v2.json` (`60s`/`30s`/`900s`/`72h`/`€0` defaults) | `dev/v2.0-rialu-000-r1` | Authoritative authority contract for `TIMIRE-SEC-001`, `RIALU-SEC-001`, `RIALU-008`, and `C004-R1` G1–G2 finalisation | `PENDING` |
| **`DEC-C003-03`** | Review and accept **`RIALU-AUDIT-001`** complete source/file capability inventory | `research/rialu-audit-001` | Unlocks `RIALU-SEC-001` path ownership and `RIALU-C004-R1` G0 reconciliation | `PENDING` |
| **`DEC-C003-04`** | Review **`RIALU-C001-B-R1`** independent test-repair qualification on v2 baseline | `integration/c001-b-r1` | Authorises (or rejects) porting `REM-01` test-only fixes to v2 | `PENDING` |
| **`DEC-C003-05`** | Execute and track private hygiene ledger **`PRIV-HYG-01`–`PRIV-HYG-06`** off-Git | `C001-B` `746de12f` (owner custody) | Mandatory pre-beta hygiene before any external candidate sharing | `OWNER_CUSTODY_UNVERIFIED_OFF_GIT` |
| **`DEC-C003-06`** | Complete **`RIALU-C002-R1`** G1 5-point owner sign-off (recruitment channels, incentive cap, private storage, outreach text, privacy notice) | `C002-R1` `0e4aa30d` | Unblocks live owner-led interviews (`>=16` eligible) | `PENDING` |
| **`DEC-C003-07`** | Acknowledge revised effort estimate (C001-B prior `16.0–24.5 eng-wks` vs shared-v2 deductions & commercial-incremental delta in `dependency-estimate.md`) and staffing choice (1 vs 2 engineers) | `C003-R1` G4 (`dependency-estimate.md`) | Realistic resource planning for `C002-R2` `D5` (no calendar promise) | `PENDING` |
| **`DEC-C003-08`** | Release and sign **`RIALU-C002-R2`** commercial reconciliation (`GO` / `PIVOT` / `HOLD` / `NO-GO`) | Accepted `C001-A` counsel + `C001-B` + `C002-R1` real interviews | Governs whether original `C003`–`C005` unpark or archive | `PARKED` |
| **`DEC-C003-09`** | Separate explicit release approvals for (a) **`C005-R1` G3** isolated internal candidate evaluation and (b) **`C005` original** external private beta | Stage 1 & Stage 2 gates in PRD §10 | Strictly separate approvals; engineering pass never implies commercial release | `BLOCKED` |

---

## 5. Rights, Contracts & Brand Blocking Notice (`G3`)

Per `briefs/RIALU-C003-R1.md` G3 and `C001-A` (`7441c796`), the following activities remain **hard-blocked** until applicable written legal clearance from Irish IP counsel and explicit owner sign-off are recorded:
1. **Product Distribution** (wheels, packages, containers, or binaries to any external third party) — blocked by `BLK-IP-01`, `BLK-IP-02`, `BLK-IP-03`, `BLK-IP-04`, `BLK-IP-06`, `BLK-IP-07`, and `BLK-IP-09` (if containers).
2. **Customer Contracts, EULAs, Pilot Agreements & Privacy Notices** — blocked by `BLK-IP-01`, `BLK-IP-03`, `BLK-IP-08`.
3. **Commercial Branding & Marketing (`Glicra`, `Rialú`/`Rialu`, `Timire`)** — blocked by `BLK-IP-05` (Class 9 & 42 searches across IPOI/EUIPO/UKIPO/USPTO) and `BLK-IP-06` (complete removal of retired `Faire` identifiers).
4. **Licence Changes or Clean Commercial Repo Creation** — blocked by `BLK-IP-02`, `BLK-IP-04`, `OD-A3`, `OD-A7`.
