# RIALU-C002 — G3: Pricing & Demand Assumptions and G4: Go/No-Go Criteria

**Brief:** [briefs/RIALU-C002.md](../../../briefs/RIALU-C002.md)
**Gates:** G3 — Pricing and Demand Assumptions; G4 — Explicit Go/No-Go Criteria
**Audit Date:** 2026-12-24
**Registration Commit:** `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb`
**Epistemic Legend:** `[EVIDENCE]` = verifiable dated published pricing/data (see [evidence-manifest.md](evidence-manifest.md)); `[DERIVED]` = arithmetic calculated transparently from evidence + stated assumptions; `[HYPOTHESIS]` = unvalidated commercial assumption requiring interview validation; `[UNKNOWN]` = depends on C001/C004 or future interviews.

> **Commercial Status Notice:** All Rialú pricing tiers, willingness-to-pay ranges, conversion rates, and unit-economics models below are **unvalidated hypotheses without launch or pricing commitment** (`docs/commercial/README.md`). Market demand validation remains `PENDING` actual interviews.

---

## Part I — G3: Quantified Alternatives & Pricing Hypotheses

### 1. Quantified Monthly Cost of Current Alternatives

Before proposing any price for Rialú, we quantify what target segments **actually pay today**—separating verifiable software cash outlay (`[EVIDENCE]`) from estimated developer glue/maintenance time (`[HYPOTHESIS]` / `[DERIVED]`).

#### 1.1 Independent AI Developer (`S1a`, 1 user, 2–3 hosts, ≥2 model providers)

| Stack Archetype | Component Breakdown `[EVIDENCE]` | Cash Outlay / Month `[DERIVED]` | Est. Glue / Ops Time `[HYPOTHESIS]` | Effective Monthly Cost @ $75/hr `[DERIVED]` |
| --- | --- | --- | --- | --- |
| **A. Baseline Model Spend (Already Paid — Non-Replaceable)** | e.g., Claude Pro ($20) + ChatGPT Plus ($20) = $40/mo; OR Claude Max ($100) + Copilot Pro+ ($39) + Cursor/Grok Build Super ($100) = $239/mo (`SRC-01`, `SRC-02`, `SRC-03`, `SRC-04`) | **$40–$239/mo** *(sunk baseline)* | N/A | N/A *(Rialú sits alongside, does NOT replace model spend)* |
| **B. Control Plane — DIY / Free-Tier OSS** | GitHub Free ($0) + Linear Free ($0, includes MCP) + Tailscale Personal ($0, ≤6 users) + Grafana Cloud Free ($0) + OpenHands/MLflow/Langfuse/LiteLLM OSS ($0) (`SRC-06`, `SRC-13`, `SRC-16`, `SRC-17`, `SRC-18`, `SRC-19`, `SRC-21`) | **$0/mo** *(plus ~$5–$15/mo optional VPS)* | **2–6 hrs/mo** (patching scripts, SSH/tmux hunting, reconciling bills, restarting stuck jobs) | **$150–$465/mo** *(imputed time; cash = $0–$15)* |
| **C. Control Plane — Modest Commercial Add-Ons** | Linear Basic ($12/mo) + Langfuse Core ($29/mo) or ClearML Pro ($15/mo) + Grafana Pro ($19/mo) (`SRC-12`, `SRC-16`, `SRC-18`, `SRC-21`) | **$46–$60/mo** | **1–3 hrs/mo** (still fragmented across 3–4 dashboards; no unified approval plane) | **$121–$285/mo** |

**Key G3 Pricing Takeaway for S1 `[DERIVED]`:** Because a solo developer's model spend is already $40–$239/mo and the DIY software cash floor is **$0/mo**, solo buyers evaluate a governance control plane against **cash friction** first—especially after Vibe Kanban's $30/mo commercial cloud closed (`SRC-10`). A solo tier above ~$15–$29/mo faces extreme resistance unless it demonstrably saves direct API/GPU waste exceeding the subscription price.

#### 1.2 Small AI Research / Engineering Team (`S2a/S2b`, 5 technical staff, shared local GPUs + cloud)

| Stack Archetype | Component Breakdown `[EVIDENCE]` | Cash Outlay / Month (5-Person Team) `[DERIVED]` | Est. Glue / Ops Time `[HYPOTHESIS]` | Effective Monthly Cost @ $100/hr `[DERIVED]` |
| --- | --- | --- | --- | --- |
| **A. Baseline Model Spend (Already Paid — Non-Replaceable)** | 5× Claude Team Std ($125) to Team Prem ($625) OR 5× OpenAI Business Std ($125) + 5× Copilot Business ($95) (`SRC-01`, `SRC-02`, `SRC-03`) | **$125–$720+/mo** *(sunk baseline)* | N/A | N/A |
| **B. Control Plane — DIY OSS Stack** | ClearML OSS ($0) or MLflow+SkyPilot ($0) + OpenHands OSS ($0) + LiteLLM OSS ($0) + Tailscale Personal ($0, ≤6 users; $40/mo Standard if >6 or SCIM) + Grafana Free ($0) (`SRC-06`, `SRC-12`, `SRC-13`, `SRC-14`, `SRC-17`, `SRC-19`, `SRC-21`) | **$0–$80/mo** *(plus ~$50–$150/mo self-hosting infra)* | **8–20 hrs/mo** (maintaining 4–5 OSS services, GPU contention firefighting, audit prep, orphaned jobs) | **$850–$2,230/mo** |
| **C. Control Plane — Commercial Point-Tools Bundle (Mid-Tier)** | Linear Business (5×$16=$80) + W&B Pro ($60+) or ClearML Pro (5×$15=$75+) + Tailscale Standard (5×$8=$40) + Langfuse Core ($29) or LangSmith Plus (5×$39=$195) (`SRC-11`, `SRC-12`, `SRC-15`, `SRC-16`, `SRC-18`, `SRC-19`) | **$209–$390/mo** *(before overages)* | **4–8 hrs/mo** (still lacks unified brief-to-approval-to-fleet authority) | **$609–$1,190/mo** |
| **D. Control Plane — Commercial Agent Orchestrator Tiers** | OpenHands Teams ($500/mo for up to 10 seats, self-hosted) OR Warp Scale ($250/mo + $3/agent-hr overages) + Linear Business ($80) + W&B Pro ($60) (`SRC-06`, `SRC-07`, `SRC-11`, `SRC-18`) | **$390–$640+/mo** | **2–6 hrs/mo** | **$590–$1,240+/mo** |

**Key G3 Pricing Takeaway for S2 `[DERIVED]`:** A 5-person AI engineering team choosing commercial orchestration/tracking tools faces **$209–$640+/mo** in direct software spend—or **$0–$150/mo cash + 8–20 hrs/mo engineering overhead** on DIY OSS. Furthermore, OpenHands Teams sets a clear market ceiling/anchor at **$500/mo (10 users)** (`SRC-06`), Warp Scale at **$250/mo** (`SRC-07`), W&B Pro at **$60+/mo** (`SRC-11`), and ClearML Pro at **$15/seat/mo** (`SRC-12`).

---

### 2. Candidate Packaging & Pricing Hypotheses (Unvalidated)

Three candidate commercialization models should be tested against buyer preferences in interviews (Part 5 of [interview-protocol.md](interview-protocol.md)):

| Model | Structure `[HYPOTHESIS]` | Candidate Price Bands `[HYPOTHESIS — Unvalidated]` | Strategic Pros | Strategic Cons / Risks |
| --- | --- | --- | --- | --- |
| **Option 1 (Recommended Test Anchor): Open-Core Self-Hosted + Commercial Team Governance** | **Solo / Community Core (OSS):** $0 self-hosted (single user, basic fleet + MCP + local approval).<br>**Solo Pro / Hosted Companion:** $12–$19/mo (optional hosted view + backups).<br>**Team Governance (2–15 seats):** $99–$199/mo flat (up to 5 seats + 5 hosts; +$20–$25/extra seat or +$10/extra host) — adds multi-user RBAC, Timire multi-approver policies, audit exports, priority support.<br>**Lab / Annual License:** $1,500–$3,000/yr self-hosted annual key. | Solo: **$0 OSS / $15/mo hosted**<br>Team (5 users): **$125–$175/mo**<br>(Undercuts OpenHands Teams $500/mo by ~65–75% while staying above DIY churn zone) | Neutralizes B1 (solo WTP compression) and B3 (inspectable agent/security trust); mirrors proven Langfuse/ClearML/LiteLLM open-core pattern (`SRC-12`, `SRC-16`, `SRC-17`); lets solo devs adopt free and pull Rialú into S2 teams. | Risk of OSS cannibalization if free tier satisfies 90% of 3–5 person teams; requires disciplined open-core boundary and IP/license clarity from C001. |
| **Option 2: Pure Commercial Hybrid SaaS (Hosted UI + Private Local Authority)** | No free OSS server (open-source agent only).<br>**Solo:** $19–$29/mo.<br>**Team:** $29–$39/seat/mo (min 3 seats = $87–$117/mo). | Solo: **$19–$29/mo**<br>Team (5 users): **$145–$195/mo** | Simpler monetization boundary; lower OSS community maintenance overhead. | High risk of solo rejection (B1, Vibe Kanban precedent `SRC-10`); higher trust barrier for security-sensitive labs without SOC 2 (B3). |
| **Option 3: Team-Only Flat + Fleet Node Pricing (Skip Solo Monetization)** | Free/internal solo build or no solo support; sell exclusively to S2 teams at **$150–$250/mo** flat (up to 10 users, up to 8 machines; overages per active host). | Team only: **$150–$250/mo** | Eliminates low-ARPU solo support burden; aligns pricing with fleet/GPU value rather than seat-count tax. | Loses bottom-up developer adoption funnel; requires direct outbound/content sales to reach S2 technical leads. |

---

### 3. Testing the `docs/commercial/README.md` Unvalidated Hypotheses

`docs/commercial/README.md` explicitly flags two unvalidated hypotheses: **(1) pricing** and **(2) the 8–12 week beta estimate**.

#### 3.1 Pricing & Willingness-to-Pay Hypotheses (`H-P1`..`H-P5`)

| ID | Pricing / Demand Hypothesis `[HYPOTHESIS]` | Market Benchmark / Anchor `[EVIDENCE]` | Falsification Condition (in Interviews) |
| --- | --- | --- | --- |
| **H-P1** | Solo developers (`S1a`) will pay **$12–$20/mo** only for turnkey hosted convenience or direct spend/GPU savings; most expect a **$0 self-hosted core**. | Vibe Kanban $30/mo cloud shut down (`SRC-10`); Tailscale Personal $0 (`SRC-19`); Langfuse/OpenHands/ClearML OSS $0 (`SRC-06`, `SRC-12`, `SRC-16`). | Van Westendorp "too expensive" median for S1a sits below $12/mo with zero interest in paid add-ons. |
| **H-P2** | Small hybrid teams (`S2a`, 3–15 staff) will accept **$100–$200/mo per team** (or ~$25–$35/seat/mo) for unified vendor-independent execution governance, multi-GPU visibility, and audit history. | OpenHands Teams $500/mo (`SRC-06`), Warp Scale $250/mo (`SRC-07`), W&B Pro $60+/mo (`SRC-11`), ClearML Pro $15/seat (`SRC-12`), Linear Business $16/seat (`SRC-18`). | Van Westendorp "too expensive" median for 5-person S2a teams is <$75/mo, or teams refuse to pay unless SOC 2 Type II is already certified. |
| **H-P3** | Teams prefer **flat team + machine/node bands** (or predictable small-team flat tiers) over unpredictable per-token or per-agent-hour markups. | LiteLLM explicitly markets "never per token" (`SRC-17`); GitHub AI Credits & Warp agent-hours create billing unpredictability (`SRC-03`, `SRC-07`). | Interviewees prefer pure pay-as-you-go usage pricing with $0 base commitment. |
| **H-P4** | Avoiding **one** runaway overnight agent/GPU incident or saving **≥3 hrs/mo** of engineering ops time per team justifies a $125–$175/mo team subscription (`~1.5x–4x` perceived ROI `[DERIVED]`). | Imputed engineering time @ $100/hr (`[HYPOTHESIS]`) = $300/mo for 3 hrs saved. | Teams do not view ops/glue time as real cash savings and refuse budget unless an existing SaaS line item is directly cancelled. |
| **H-P5** | An **8–12 week private beta** is commercially viable *only* if scope is ruthlessly constrained to a narrow wedge (e.g., single-tenant self-hosted or isolated single-team beta with basic onboarding, without full enterprise RBAC/SSO/SOC 2/billing automation). | `docs/commercial/README.md` notes single-user internal starting point; C001 (IP/readiness) and C004 (tenant isolation) are unresolved (`[UNKNOWN]`). | Interviews reveal that even 3–10 person beta teams demand turnkey multi-tenant SaaS, SSO/SAML, polished mobile/desktop apps, and full billing before trying a beta (which would invalidate an 8–12 week timeline). |

#### 3.2 Illustrative Break-Even & Support-Load Sensitivity Model (`[DERIVED]` from Explicit Assumptions)

To prevent pursuing a commercially unviable price point, below is a transparent, non-forecast sensitivity check for a **small bootstrapped commercial product** (explicitly marking every input as `[HYPOTHESIS]`):

- **Assumed Monthly Direct Hosting & Tooling COGS per Paying Tenant `[HYPOTHESIS]`:**
  - Self-hosted commercial team license: ~$2–$5/mo (license/update/support infra only)
  - Hybrid hosted-UI + private-authority team tenant: ~$15–$30/mo (isolated container/DB, telemetry relay, backups, monitoring)
- **Assumed Fixed Commercial Overhead `[HYPOTHESIS]`:** ~$500–$1,500/mo (domain, billing/tax/VAT handling, legal/insurance reserve, CI/security scanning — excludes founder salary).
- **Assumed Support Burden `[HYPOTHESIS]`:** Solo customer ~0.5 hrs/mo; Team customer ~1.5–2.5 hrs/mo during beta/early growth.

| Commercial Scenario `[DERIVED]` | ARPU / Month | Gross Margin (Est.) | Accounts Needed for $10k MRR ($120k ARR) | Est. Monthly Support Hours @ $10k MRR | Operational Viability Assessment `[DERIVED]` |
| --- | --- | --- | --- | --- | --- |
| **Solo-Only ($15/mo)** | $15 | ~70–85% | **~667 paying solos** | **~333 hrs/mo** (2+ full-time support FTEs) | **Unviable for a tiny team** unless fully self-serve with near-zero support & viral distribution. |
| **Blended Open-Core (Teams $150/mo + Solos $15/mo)** | $150 (Team) / $15 (Solo) | ~80–90% | **55 teams + 115 solos** | **~140–195 hrs/mo** | **Tightly feasible** if solo tier is community-supported OSS and paid support is team-only. |
| **Team-Focused ($175/mo flat, 2–15 staff)** | $175 | ~85–92% | **~58 paying teams** | **~87–145 hrs/mo** | **Strongest bootstrapped unit economics**—manageable account count, aligns with governance value, leaves room for high-touch onboarding. |
| **Annual Self-Hosted Lab/Team ($2,400/yr = $200/mo eq.)** | $200 eq. | ~92–97% | **~50 annual licenses** | **~75–125 hrs/mo** | **Highest gross margin & zero multi-tenant SaaS liability**, strongly aligned with zero-trust private-authority architecture. |

*Note:* This sensitivity table is **not a revenue forecast**. It proves mathematically that **monetizing solo developers alone at $15–$20/mo cannot sustain commercial support overhead** for a small team; commercial viability depends on capturing **S2 small teams** (either directly or via an open-core solo-to-team funnel).

---

## Part II — G4: Explicit Go / Pivot / No-Go Decision Criteria

Advancement from discovery (`RIALU-C002`) and IP/readiness audit (`RIALU-C001`) into Commercial Product Requirements (`RIALU-C003`) **MUST NOT occur on enthusiasm alone**. After executing the approved interview plan (minimum **16 completed interviews**, including **≥10 in S2a/S2b** and **≥6 in S1a**) and reconciling with `RIALU-C001`, evaluate all five gates below:

### 4. Decision Gate Matrix

| Gate Dimension | **GO (Advance to C003)** | **PIVOT / NARROW (Re-Scope Before C003)** | **NO-GO (Stop Commercialization; Keep Internal / OSS)** |
| --- | --- | --- | --- |
| **D1. Acute Behavioral Pain** | **≥60%** of target segment interviewees (`S2` or `S1a`) provide **L2+ evidence** (active scripts/workarounds or costly incidents in last 90 days) for ≥2 core Rialú capabilities (multi-provider governance, execution approval, fleet/abandoned-job visibility, or decision lineage). | **35%–59%** show L2+ pain, concentrated narrowly in **one** capability (e.g., *only* local GPU abandoned-workload & thermal queue, or *only* MCP handover ledger) rather than the full workspace. | **<35%** show L2+ pain; most interviewees report L0/L1 mild annoyance adequately solved by GitHub/Linear/ClearML/tmux. |
| **D2. Segment Clarity & Concentration** | At least **one** concrete sub-segment (`S2a`, `S2b`, or `S1a`) shows consistent JTBD, repeatable trigger events, and identifiable recruitment channels. | Pain exists across interviews, but buyers fragment into incompatible needs (e.g., academic labs demanding $0 vs. enterprises demanding SOC 2). | No coherent segment emerges; pain is idiosyncratic to Rialú's original creator rather than shared across external teams. |
| **D3. Willingness-to-Pay & Packaging Fit** | **≥50%** of target `S2` interviewees report Van Westendorp acceptable price **≥$125/mo per team** (or **≥$1,500/yr** self-hosted) AND **≥40%** show **L3/L4 evidence** (replaceable budget line or concrete beta commitment). | WTP sits at **$50–$124/mo per team** or buyers accept **only** self-hosted annual licensing (no hosted SaaS) → requires narrowing C003/C004 architecture to lightweight self-hosted license model to preserve margin. | Median acceptable team price **<$50/mo** (or solo-only **<$15/mo** with <20% L3/L4 commitment) — below sustainable support/maintenance floor. |
| **D4. Trust, Deployment & Ceremony Acceptance** | **≥60%** of target interviewees confirm they would install an open-source/inspectable host agent AND accept selective human approval for consequential jobs without rejecting the workflow as excessive ceremony. | Buyers want fleet/decision visibility **without** decoupled Timire approval (or require read-only mode first) → pivot MVP to passive observability + audit before gated dispatch. | **>50%** reject installing a host daemon from a small vendor without SOC 2 Type II / third-party pen test, OR reject the governance model outright. |
| **D5. C001 Reconciliation & Build Feasibility** | `RIALU-C001` (owner-accepted) confirms clear commercial IP/licensing rights, no disqualifying security debt, and a realistic path to deliver the **interview-validated wedge** within an owner-approved beta window (re-evaluating the 8–12 week hypothesis honestly). | `RIALU-C001` identifies resolvable license/refactoring/isolation work that stretches beta beyond 12 weeks → requires explicit revised schedule/budget decision before C003. | `RIALU-C001` identifies blocking IP contamination, unsustainable rewrite cost, or security/liability exposure disproportionate to validated WTP. |

### 5. Mandatory Kill-Switches (Automatic NO-GO or Hold)

Regardless of positive qualitative feedback, commercialization **MUST STOP or HOLD** if any of the following trigger:
1. **Zero L3/L4 commitment:** Fewer than **4 of 16+ interviewees** are willing to either (a) name an existing budget/tool line Rialú would displace or (b) commit a real non-production test machine/workflow to a structured private beta.
2. **Solo-only demand trap:** Interviews confirm demand exists *only* among solo developers unwilling to pay >$15/mo (`H-P1` ceiling with zero `S2` pull) — in that case, open-sourcing or keeping Rialú internal is strictly superior to commercial SaaS.
3. **Unresolved C001 dependency:** `RIALU-C003` remains **strictly held** until *both* `RIALU-C001` and `RIALU-C002` (including post-interview demand validation, or an explicit owner waiver documented in writing) receive `ACCEPTED` status from the owner.
4. **Internal v2 disruption:** Any commercialization path that threatens or destabilizes Rialú's internal v2 development or live production service violates `docs/commercial/README.md` and is an automatic hold.
