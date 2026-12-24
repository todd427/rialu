# RIALU-C002-R1 — W0 / G0: Frozen Customer Validation Protocol, Evidence Rubric & Go/No-Go Thresholds

**Brief:** [briefs/RIALU-C002-R1.md](../../../briefs/RIALU-C002-R1.md) — Customer demand validation (owner-led)
**Programme Charter:** [docs/commercial/README.md](../../../docs/commercial/README.md)
**PRD Contract:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Freeze Date:** 2026-12-24
**Protocol Version:** `v1.0-frozen`
**Registration Commit:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)
**Pinned C002 Prerequisite Commit:** `aac61503db20f7e567ff75ca33ba49f17ff904de` (`origin/commercial/c002`)
**Execution Branch:** `commercial/c002-r1`
**Gate G0 Status:** `PASS` *(Protocol, sources, rubric, quotas, thresholds, and kill-switches frozen prior to any interviews)*
**Demand Validation Status:** `PENDING` *(Zero prospects contacted; zero interviews conducted; awaiting Owner-Input Gate G1 and live fieldwork G2)*

> **Pre-Registration & Epistemic Integrity Lock:** This protocol is frozen **before** any prospective customer is contacted or interviewed. Quotas, behavioral evidence levels (`L0`–`L4`), evaluation thresholds (`D1`–`D5`), and kill-switches (`KS-1`–`KS-4`) may not be lowered post-hoc to manufacture a `GO` verdict. Any methodological amendment after Wave 1 begins requires a versioned addendum stating the exact change, date, and rationale.

---

## 1. Pinned Upstream Sources & Provenance

All C002 preparation artifacts and owner governance decisions are pinned by immutable Git commit and blob hashes (not branch names alone):

| Artifact / Record | Branch | Pinned Commit SHA | Blob SHA / Scope | Role in C002-R1 |
| --- | --- | --- | --- | --- |
| Programme charter & 2026-12-24 Owner Decision Record | `origin/commercial/readiness` | `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` | `docs/commercial/README.md` | Authorises discovery in principle; sets provisional wedge & scope boundaries |
| C002-R1 brief & C002 owner acceptance record | `origin/commercial/readiness` | `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` | `briefs/RIALU-C002-R1.md`, `briefs/RIALU-C002.md` | Governing work packages (`W0`–`W5`), gates (`G0`–`G4`), and contract |
| Original C002 Report | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `b64e94b39f590ee2869f7277721deb6595bf3a74` | Baseline synthesis (`PASS_ENGINEERING`, owner-accepted `2026-12-24`) |
| Original C002 Interview Protocol | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `c0754b5d4db66b37c470878b2fddce384a83fa0b` | Baseline Mom-Test guide, screener, and `L0`–`L4` rubric |
| Original C002 Segment Hypotheses | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `866607d3a4b03a6d3be27178fa6f7599997fdf25` | Baseline segments (`S1a`, `S1b`, `S2a`, `S2b`, `S3`), barriers, `H-S1`..`H-S6` |
| Original C002 Pricing & Go/No-Go | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `0eb56974710525ee1737cb561185c07113a9b8fa` | Quantified alternatives, `H-P1`..`H-P5`, frozen `D1`–`D5` and `KS-1`–`KS-4` |
| Original C002 Competitor Matrix | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `459b15afad99807210663448240a4c790e96f9a4` | 15 competitors across 4 categories (prices dated `2026-12-24`) |
| Original C002 Evidence Manifest | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `0b2b104736741be1210c3b5b5d2a7f07ac0f49e1` | 27 external dated primary/industry sources (`SRC-01`..`SRC-27`, retrieved `2026-12-24`) |

### Time-Sensitive Pricing Verification Note
All 27 external sources in `reports/commercial/RIALU-C002/evidence-manifest.md` (`SRC-01`..`SRC-27`) were retrieved and cross-checked on **`2026-12-24`**—the exact date of this W0 freeze. No staleness window has elapsed between C002 completion and this protocol freeze. **Mandatory refresh rule:** If owner-led fieldwork extends beyond 30 days from `2026-12-24`, or prior to `RIALU-C002-R2` reconciliation, all `High`-volatility vendor tiers (`SRC-01`..`SRC-05`, `SRC-07`) must be re-verified from primary vendor pricing pages with new retrieval dates.

---

## 2. Provisional Wedge & Scope Constraints Under Test

Per the **2026-12-24 Owner Decision Record** (`docs/commercial/README.md` @ `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f`), interviews test the following provisional direction—explicitly treating it as an **unvalidated hypothesis**, not a committed product or pricing decision:

1. **Primary Proposed Wedge (`S2a`/`S2b`):** Local-first, single-organisation, vendor-independent AI research and engineering governance for small hybrid AI teams and independent labs (2–15 technical staff).
2. **Secondary Segment (`S1a`):** Multi-host, multi-provider independent developers and solo applied researchers (≥2 machines or local GPU + cloud, ≥2 AI providers weekly).
3. **Deployment Model Comparison (No Premature Commitment):** Explicitly compare **fully local-first / single-organisation self-hosting** against **hosted UI with a separate private execution authority** to measure trust, installation friction, and willingness to pay.
4. **Licensing & Pricing Neutrality:** Do **not** prematurely commit to either a price point or an open-core licence. Gather customer evidence on open-core vs. commercial self-hosted vs. hosted packaging to inform parallel legal review (`RIALU-C001-A`) and reconciliation (`RIALU-C002-R2`).
5. **Fixed Scope Exclusions (Protected During Discovery):**
   - **One Rialú product/interface** (no separate Faire product pitched or promised).
   - **Out of initial commercial scope:** hosted Mnemos memory service and standalone desktop shell (BYO/local memory remains subject to C001-A rights and C001-B security).
   - **Accessibility non-negotiable:** preserve WCAG 2.2 AAA design ambition, five selectable palettes, and applicable manual evaluation (no implicit downgrade to AA).
   - **Internal v2 protection:** internal Rialú v2 development and live production remain strictly undisturbed; the 8–12 week beta estimate and all pricing/revenue figures remain unvalidated hypotheses.

---

## 3. Frozen Recruitment Quotas, Stratification & Anti-Bias Rules

### 3.1 Sample Size & Mandatory Minimum Quotas

- **Planned completed interviews:** **18–24** semi-structured 45-minute interviews.
- **Mandatory minimum eligible sample for G2:** **≥16 eligible interviews**, satisfying **both** segment floors simultaneously:
  - **≥10 eligible `S2a`/`S2b` participants** (small hybrid AI research/engineering teams and independent labs/consultancies, 2–15 technical staff).
  - **≥6 eligible `S1a` participants** (multi-host, multi-provider independent builders/researchers).
- **Control group rule (`S1b`):** **2–3 `S1b` single-laptop cloud-only indie builders** may be interviewed as an **additional control group** to falsify `H-S6`. **`S1b` interviews NEVER count toward the 16-interview eligible minimum and NEVER substitute for `S2a/S2b` or `S1a` quotas.**

| Stratum Code | Segment Definition | Planned Target | Mandatory G2 Minimum | Counts Toward Minimum Eligible? | Key Hypotheses Tested |
| --- | --- | --- | --- | --- | --- |
| **`S2a`** | Small applied AI / ML engineering teams & startups (2–15 technical staff; hybrid local/cloud compute; ≥2 AI providers weekly) | 6–8 | **≥10 combined (`S2a` + `S2b`)** *(target ≥4 of each where feasible)* | **Yes** | `H-S2`, `H-S3`, `H-S4`, `H-S5`, `H-P2`, `H-P3`, `H-P4`, `H-P5`, `H-D1` |
| **`S2b`** | Independent research labs, academic groups & boutique AI consultancies (2–12 staff; multi-experiment / NDA / IP boundaries) | 4–6 | *(included in ≥10 S2 floor above)* | **Yes** | `H-S2`, `H-S3`, `H-S4`, `H-S5`, `H-P2`, `H-P3`, `H-D1` |
| **`S1a`** | Multi-host / multi-provider independent developers & solo researchers (≥2 machines or local GPU + cloud; ≥2 AI providers weekly) | 6–7 | **≥6** | **Yes** | `H-S1`, `H-S3`, `H-S4`, `H-P1`, `H-D1` |
| **`S1b`** *(Control)* | Single-laptop cloud-only indie builders (1 machine) | 2–3 | 0 *(optional additional control)* | **No (additional only)** | `H-S6` (expected exclusion boundary) |
| **`EXCLUDED`** | Enterprises >50 engineers (`S3a`), single-provider casual hobbyists (`S3b`), or unconsented/incomplete interviews | 0 | 0 | **No** | Logged in funnel only (screen-out) |
| **Total Eligible (`S2a` + `S2b` + `S1a`)** | Primary + secondary discovery sample | **16–21** *(18–24 incl. S1b controls)* | **≥16** *(≥10 S2 + ≥6 S1a)* | **Mandatory for G2** | Full `D1`–`D4` + `KS-1`–`KS-2` evaluation |

### 3.2 Two-Wave Execution & Interim Quality Gate
1. **Wave 1 (First 12 interviews):** Target at least 4 `S2a`, 2 `S2b`, 4 `S1a`, and up to 2 `S1b` controls.
2. **Interim Wave 1 Check (Owner + Anonymised Coding Review):** Before launching Wave 2, inspect:
   - Completion rate, refusal rate, and screen-out reasons.
   - Channel concentration (ensure warm contacts do not dominate).
   - Missingness on key pricing, workaround, and deployment fields.
   - Evidence quality (confirm interviews elicit concrete past incidents rather than `L0` polite opinions).
3. **Wave 2 (Remaining 6–12 interviews):** Close remaining `S2a`/`S2b` and `S1a` quotas, deliberately recruiting cold/skeptic participants and addressing any sub-segment gaps identified after Wave 1.

### 3.3 Mandatory Anti-Bias & Recruitment Controls
- **No supporter-only echo chamber:** Warm personal/peer contacts (`warm_network`) should be capped at **≤40%** of eligible interviews (target ≤6 of 16, or ≤8 of 20) so external cold/community practitioners form the majority of evidence. If warm contacts exceed 40%, flag high politeness-bias risk in `D1`–`D4` evaluation.
- **Deliberate negative/skeptic inclusion:** Include at least **2–4 participants** actively satisfied with free OSS (`ClearML`, `MLflow`, `OpenHands`, `LiteLLM`, `Langfuse`) or incumbent bundles (`GitHub`, `Linear`) to measure real switching resistance.
- **Organisation independence:** Count at most **1 primary respondent per organisation** toward the `≥10 S2` team quota (a second colleague from the same team may be logged as supplemental context, never double-counted as a second independent team).
- **Refusal & selection-bias ledger:** Log aggregate counts of outreach sent, non-responses, declines (with high-level decline category), screen-outs, and no-shows by channel so survivorship and selection bias are quantified in W4.
- **No autonomous outreach or spending:** Only the owner (or an explicitly authorised delegate under separate written approval) may contact prospects, post publicly, or approve any paid honorarium.

---

## 4. Frozen Hypothesis Register

All 11 hypotheses from C002 (`H-S1`..`H-S6`, `H-P1`..`H-P5`) are frozen verbatim in substance, plus one packaging/deployment comparison hypothesis (`H-D1`) explicitly mandated by `briefs/RIALU-C002-R1.md` and the 2026-12-24 Owner Decision Record:

| ID | Category | Falsifiable Statement `[HYPOTHESIS]` | Confirmation Signal | Disconfirmation Signal |
| --- | --- | --- | --- | --- |
| **`H-S1`** | Segment (`S1a`) | Multi-host / multi-model solo builders (`S1a`) experience recurring (≥1×/month) loss of time, money, or work from fragmented agents, abandoned workloads, or cross-provider context loss. | ≥60% of `S1a` cite a concrete incident in the last 30–90 days with measurable wasted hours or compute/API cost (`L1`/`L2+`). | Most report "annoying but fine with tmux/GitHub" and recall no costly incident in the past 90 days. |
| **`H-S2`** | Segment (`S2a`/`S2b`) | Small hybrid AI teams (2–15 staff) experience stronger governance and visibility pain (shared GPU usage, approval of costly/risky agent runs, audit of failed experiments) than solo developers. | ≥60% of `S2` have already built internal scripts, Slack protocols, or paid tools for shared compute/agent governance (`L2+`). | Teams report native GitHub/Linear/W&B/ClearML already solves ≥90% of their workflow. |
| **`H-S3`** | Value Prop | Vendor independence (switching across Claude, OpenAI, Gemini, and local open-weight models via MCP without losing project/decision history) is a buying criterion, not merely nice-to-have. | ≥50% run ≥2 providers weekly AND cite lock-in, pricing, or ownership churn as an active workflow risk. | Treat switching as trivial ("just Git markdown files") and see zero value in a neutral governance layer. |
| **`H-S4`** | Governance / Trust | Zero-trust execution separation (hosted UI untrusted; independent human approval for consequential dispatch) is valued by small teams with sensitive IP/GPUs if routine work stays frictionless. | ≥50% of `S2` cite agent over-permissioning, credential risk, or runaway execution as a top-3 blocker to wider agent autonomy. | Reject decoupled approval as unacceptable ceremony; prefer local CLI prompts or pure SaaS. |
| **`H-S5`** | Research Lineage | Recording negative results and abandoned investigations in a searchable decision ledger is actively valued by applied research teams (`S2b`, `S2a`). | ≥50% of research-heavy teams recall repeating a dead end or losing stop-rationale within the last 6 months. | State Git/PRs/Notion already suffice and refuse structured decision logging. |
| **`H-S6`** | Exclusion (`S1b`) | Single-laptop indie builders (`S1b`) will not pay a recurring fee for execution governance. | <20% of `S1b` demonstrate behavioral WTP >$15/mo (confirms exclusion). | ≥50% of `S1b` demonstrate concrete WTP ≥$20/mo. |
| **`H-P1`** | Pricing (`S1a`) | Solo developers (`S1a`) pay $12–$20/mo only for turnkey convenience or direct spend/GPU savings; most expect a $0 self-hosted core. | `S1a` Van Westendorp acceptable band clusters ≤$20/mo with strong preference for $0 self-hosted core. | `S1a` "too expensive" median <$12/mo with zero paid add-on interest. |
| **`H-P2`** | Pricing (`S2`) | Small hybrid teams (`S2a`/`S2b`) accept $100–$200/mo per team (or $1,500–$3,000/yr self-hosted) for unified governance, GPU visibility, and audit history. | ≥50% of `S2` report acceptable price ≥$125/mo per team (or ≥$1,500/yr self-hosted). | `S2` "too expensive" median <$75/mo, or zero WTP without SOC 2 Type II. |
| **`H-P3`** | Packaging | Teams prefer flat team + machine/node bands (or predictable annual self-hosted tiers) over unpredictable per-token or per-agent-hour markups. | Majority of `S2` select flat team/node or annual self-hosted packaging over metered agent-hour/token markups. | Majority prefer pure pay-as-you-go usage pricing with $0 base commitment. |
| **`H-P4`** | ROI Framing | Avoiding one runaway agent/GPU incident or saving ≥3 hrs/mo engineering ops time justifies a $125–$175/mo team subscription. | Teams recognize incident prevention / ops recovery as fundable from engineering budget. | Teams refuse budget unless an existing SaaS line item is directly cancelled. |
| **`H-P5`** | Beta Scope | A narrowly scoped private beta is feasible only if early adopters accept local-first/single-org self-hosting or isolated single-team setup without enterprise SSO/SCIM/SOC 2/billing automation. | ≥50% of willing beta candidates accept a narrowly scoped single-org local-first or isolated beta without enterprise compliance gates. | Even 3–10 person teams demand turnkey multi-tenant SaaS, SSO/SAML, desktop/mobile apps, and SOC 2 before trialling. |
| **`H-D1`** | Deployment & Licence *(C002-R1 addition)* | Small hybrid teams (`S2a`/`S2b`) prefer local-first single-organisation self-hosting (with inspectable/open-source host agent) over a cloud-hosted SaaS UI, and distinguish open-source inspectability from free commercial team usage. | Clear directional preference measured between `self_hosted_only` vs. `hosted_ui_private_exec` vs. `saas_only`, plus explicit open-core vs. commercial licence feedback for `C001-A`/`C002-R2`. | Buyers refuse self-hosting setup overhead AND refuse hosted SaaS trust boundary simultaneously (unbridgeable deployment deadlock). |

---

## 5. Frozen Behavioral Evidence Rubric (`L0`–`L4`) & Coding Discipline

Every eligible interview MUST be scored on its **highest verified behavioral evidence level** within 24 hours of the conversation (using private notes before anonymisation). Polite agreement NEVER counts as demand validation.

| Level | Label | Concrete Behavioral Definition | Eligible for `D1` Pain? | Eligible for `D3` / `KS-1` Commitment? |
| --- | --- | --- | --- | --- |
| **`L0`** | Polite Opinion | Hypothetical praise ("looks cool", "I'd probably try that", "maybe $50/mo") with no recalled incident, workaround, or budget tie. | **No** (explicitly discounted) | **No** |
| **`L1`** | Recalled Incident | Specific, dated incident in the last 90 days (runaway job, wasted GPU/API spend, lost cross-model handover, repeated dead end, hardware collision) with concrete details, but no active workaround built or tool paid. | Partial (tracked separately; **does not satisfy `L2+` threshold**) | **No** |
| **`L2`** | Active Workaround | Already built/maintains custom scripts, cron jobs, Slack protocols, manual spreadsheets, or spends **≥2 hours/month** managing the gap (or suffered a quantified costly incident prompting active tool evaluation). | **Yes (`L2+`)** | **No** |
| **`L3`** | Active Budget Spend / Reallocation | Currently pays for a commercial alternative in this workflow AND explicitly identifies the existing tool/budget line and sign-off authority that could fund or be displaced by a solution. | **Yes (`L2+`)** | **Yes (`L3/L4`)** |
| **`L4`** | Concrete Next-Step Action | Voluntarily offers a specific non-production workflow/machine footprint for a structured trial OR introduces the economic buyer/technical decision-maker. *(Still NOT a paid sale or binding contract.)* | **Yes (`L2+`)** | **Yes (`L3/L4`)** |

### Mandatory Epistemic & Data-Hygiene Rules (W3–W4)
1. **Observed vs. Hypothesised vs. Derived Separation:** Every metric in W3/W4 reports must explicitly tag `[OBSERVED]` (coded from consented interviews), `[HYPOTHESIS]` (pre-frozen price bands or assumptions), `[DERIVED]` (ratios/medians computed from observed denominators), or `[UNKNOWN]` (missing/unanswered fields).
2. **`unknown` (`null`) is never `0`:** If a participant declined to answer or did not know their monthly spend, Van Westendorp price, or glue hours, record `null` (`unknown`) and report the **exact observed denominator** (`n_answered / n_eligible`) alongside missingness rates. Never impute missing values as zero or as positive support.
3. **Adverse & Negative Evidence Preserved:** Objections, rejections of decoupled approval ceremony, refusal to install host daemons, satisfaction with `$0` OSS, and sub-threshold prices MUST be coded and surfaced prominently—never filtered out as outliers.
4. **No Proxy or Synthetic Data Counted:** Zero simulated interviews, LLM-generated personas, social-media scraping proxies, or informal chats without recorded consent may be counted toward any quota or gate. Synthetic fixtures (if used solely to unit-test JSON schema/scoring tooling) MUST carry `"is_synthetic_fixture": true` and be excluded from all evidence tables.
5. **Beta Interest ≠ Paid Sale:** An `L4` expression of interest in a private beta is a pre-beta behavioral signal only—it is NEVER reported as committed revenue, a signed contract, or validated commercial conversion.

---

## 6. Frozen Go / Pivot-Narrow / No-Go / Hold Thresholds (`D1`–`D5`) & Kill-Switches

Frozen verbatim in decision logic from `reports/commercial/RIALU-C002/pricing-and-go-no-go.md` (`aac61503db20f7e567ff75ca33ba49f17ff904de`), with `HOLD` explicitly codified per `briefs/RIALU-C002-R1.md`:

### 6.1 Five-Dimension Decision Matrix (`D1`–`D5`)

| Dimension | **GO (Provisional until D5)** | **PIVOT / NARROW (Provisional until D5)** | **NO-GO (Stop Commercialization)** | **HOLD (Insufficient / Blocked Evidence)** |
| --- | --- | --- | --- | --- |
| **`D1` — Acute Behavioral Pain** | **≥60%** of target segment interviewees (`S2` or `S1a`) provide **`L2+`** evidence for **≥2 core Rialú capabilities** (multi-provider governance, execution approval, fleet/abandoned-job visibility, or decision lineage). | **35%–59%** show `L2+` pain, concentrated narrowly in **one** capability (e.g., *only* local GPU abandoned-workload/thermal queue, or *only* MCP handover ledger) rather than the full workspace. | **<35%** show `L2+` pain; most report `L0`/`L1` mild annoyance adequately solved by GitHub, Linear, ClearML, or tmux. | Eligible quota not met (`<16`, `<10 S2`, or `<6 S1a`), or missingness >25% prevents reliable denominator calculation. |
| **`D2` — Segment Clarity & Concentration** | At least **one** concrete sub-segment (`S2a`, `S2b`, or `S1a`) shows consistent JTBD, repeatable trigger events, and identifiable recruitment channels. | Pain exists across interviews, but buyers fragment into incompatible needs (e.g., academic labs demanding `$0` vs. enterprises demanding SOC 2). | No coherent segment emerges; pain is idiosyncratic rather than shared across external teams. | Sample skewed overwhelmingly to warm contacts (>60%) or single sub-segment incomplete. |
| **`D3` — Willingness-to-Pay & Packaging Fit** | **≥50%** of target `S2` interviewees report Van Westendorp acceptable price **≥$125/mo per team** (or **≥$1,500/yr** self-hosted) **AND** **≥40%** of `S2` show **`L3`/`L4`** evidence (replaceable budget line or concrete beta commitment). | `S2` acceptable WTP sits at **$50–$124/mo per team** OR buyers accept **only** self-hosted annual licensing (no hosted SaaS) → narrow `C003`/`C004` to lightweight self-hosted model. | Median acceptable `S2` team price **<$50/mo** (or solo-only **<$15/mo** with `<20%` `L3`/`L4` commitment) — below sustainable support floor. | Van Westendorp / budget-authority responses missing for >30% of `S2` interviewees or `S2` quota `<10`. |
| **`D4` — Trust, Deployment & Ceremony Acceptance** | **≥60%** of target interviewees confirm willingness to install an open-source/inspectable host agent **AND** accept selective human approval for consequential jobs without rejecting the workflow as excessive ceremony. | Buyers want fleet/decision visibility **without** decoupled Timire approval (or require read-only mode first) → pivot MVP to passive observability + audit before gated dispatch. | **>50%** reject installing a host daemon from a small vendor without SOC 2 Type II / third-party pen test, **OR** reject the governance model outright. | Trust/deployment/ceremony questions omitted or uncoded in >25% of eligible interviews. |
| **`D5` — Upstream Reconciliation & Build Feasibility** | **FORMALLY PENDING IN C002-R1.** Evaluated only in `RIALU-C002-R2` after owner acceptance of `RIALU-C001-A` (rights/brand/counsel), `RIALU-C001-B` (security/QA baseline), WCAG 2.2 AAA effort re-estimation, and `C002-R1` demand evidence. | Evaluated only in `RIALU-C002-R2`. | Evaluated only in `RIALU-C002-R2`. | **Always `PENDING / HOLD` during `RIALU-C002-R1`.** No `C002-R1` result may mark `D5` passed or authorise `RIALU-C003`. |

> **Van Westendorp "Acceptable Price" Operational Definition (Frozen):** For `D3`, a respondent's acceptable price range spans from `vw_bargain` (cheap/good value) to `vw_expensive` (starting to get expensive, still considered). A respondent clears the `$125/mo` team threshold (or `$1,500/yr` self-hosted equivalent) if their `vw_expensive` ≥ `$125/mo` (or `$1,500/yr`) **and** `vw_too_expensive` > `$125/mo` (with `vw_too_cheap` ≤ `vw_bargain` ≤ `vw_expensive` ≤ `vw_too_expensive`; non-monotonic responses are flagged as invalid/excluded from the WTP numerator and reported in missingness). EUR responses are converted to USD at the spot rate recorded on the evaluation date (explicitly logged in `evidence-manifest.md`), while preserving original currency figures in the coded dataset.

### 6.2 Frozen Mandatory Kill-Switches (`KS-1`–`KS-4`)

Any single triggered kill-switch overrides positive qualitative feedback:

| Kill-Switch ID | Trigger Condition | Mandatory Disposition | Status in C002-R1 |
| --- | --- | --- | --- |
| **`KS-1` — Insufficient L3/L4 Commitment** | Fewer than **4 of 16+ eligible interviewees** either (a) name an existing budget/tool line Rialú would displace (`L3`) or (b) commit a real non-production test machine/workflow to a structured private beta (`L4`). | **Automatic `NO-GO` or `HOLD`** (cannot pass `GO`) | Evaluated in W4 after G2 |
| **`KS-2` — Solo-Only Demand Trap** | Interviews confirm demand exists *only* among solo developers (`S1a`) unwilling to pay `>$15/mo` (`H-P1` ceiling) with zero viable `S2` team pull. | **Automatic `NO-GO`** for commercial SaaS (keep internal v2 or evaluate non-commercial OSS) | Evaluated in W4 after G2 |
| **`KS-3` — Unresolved Reconciliation Dependency** | `RIALU-C001-A`, `RIALU-C001-B`, `RIALU-C002-R1`, or `RIALU-C002-R2` lacks required owner acceptance / legal & security resolution. | **Automatic `HOLD`** on `RIALU-C003` (no silent waiver) | **Active Gate** (enforced throughout C002-R1) |
| **`KS-4` — Internal v2 Disruption** | Any proposed commercial path threatens or destabilises internal Rialú v2 development or live production service. | **Automatic `HOLD` / Reject Path** | **Active Guardrail** |

### 6.3 Overall Provisional Verdict Roll-Up Rule (W4)
- **`HOLD`:** Triggered if G1 (owner consent/custody) or G2 (minimum quotas: `≥16` eligible, `≥10 S2a/S2b`, `≥6 S1a`) is unmet, or if missingness/consent integrity invalidates `D1`–`D4`.
- **`NO-GO`:** Triggered if `KS-1` or `KS-2` fires on a complete eligible sample, OR if **any** of `D1`–`D4` scores `NO-GO`.
- **`PIVOT-NARROW [PROVISIONAL]`:** Triggered if zero kill-switches fire, zero dimensions score `NO-GO`, and one or more of `D1`–`D4` score `PIVOT/NARROW`.
- **`GO [PROVISIONAL — PENDING D5 RECONCILIATION]`:** Triggered **only** if G1 and G2 pass, zero kill-switches fire, and **all four** of `D1`, `D2`, `D3`, and `D4` score `GO`. Still formally provisional until `RIALU-C002-R2` reconciles `D5` and obtains explicit signed owner disposition.

---

## 7. Governance Separation: Engineering Completion vs. Commercial Outcome

Per `briefs/RIALU-C002-R1.md` and `docs/rialu-prd-v2.md`:
- A **scientific/commercial outcome** of `NO-GO` or `PIVOT-NARROW` backed by real, rigorous, consented interview evidence is a **successful execution** of demand validation (`PASS_ENGINEERING` for the study, `NO-GO` for commercialisation).
- Conversely, a **preparation package without real interviews** is NEVER marked `done` or `demand validated`—it stops at `BLOCKED` (owner-input gate) with brief status `in-progress` and demand status `PENDING`.
