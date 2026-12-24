# RIALU-C002 — G1: Customer Segment Hypotheses, Market Opportunities & Barriers to Adoption

**Brief:** [briefs/RIALU-C002.md](../../../briefs/RIALU-C002.md)
**Gate:** G1 — Segment Hypotheses
**Audit Date:** 2026-12-24
**Registration Commit:** `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb`
**Epistemic Legend:** `[EVIDENCE]` = verifiable dated external source (see [evidence-manifest.md](evidence-manifest.md)); `[DERIVED]` = transparent derivation from sourced facts; `[HYPOTHESIS]` = unvalidated assumption to be tested via customer interviews; `[UNKNOWN]` = awaiting interviews or C001 reconciliation.

> **Important Notice:** All customer segments, Jobs-to-be-Done, pain frequencies, and addressable sizing frameworks below are **unvalidated hypotheses** (`docs/commercial/README.md`). Market demand remains `PENDING` until live customer interviews are approved and executed.

---

## 1. Segment Architecture (Two Primary Target Segments + Exclusions)

Consistent with `docs/commercial/README.md`, RIALU-C002 evaluates two initial candidate segments, split into testable sub-segments because behavior, compute footprint, and willingness-to-pay differ sharply within each group:

| Segment ID | Label | Sub-Segment Split `[HYPOTHESIS]` | Initial Priority for Discovery `[HYPOTHESIS]` |
| --- | --- | --- | --- |
| **S1** | Independent AI Developers & Solo Researchers | **S1a:** Multi-host / local-GPU power builders (≥2 machines or local GPU + cloud, ≥2 AI providers)<br>**S1b:** Single-laptop cloud-only indie builders | **Secondary / Wedge** (S1a testable; S1b high risk of $0 WTP) |
| **S2** | Small AI Research & Engineering Teams (2–15 technical staff) | **S2a:** Applied AI / ML R&D startups & small engineering teams (hybrid local/cloud compute, parallel coding agents)<br>**S2b:** Independent research labs, academic groups & boutique AI consultancies (reproducibility, negative results, IP/client isolation) | **Primary Commercial Hypothesis** (highest governance & coordination pain, real team budget) |
| **S3** *(Excluded)* | Large Enterprises (>50 engineers) & Casual Single-IDE Hobbyists | **S3a:** Enterprises needing SOC 2 Type II, ISO 27001, SCIM, legal redlines, SLAs<br>**S3b:** Hobbyists using 1 IDE + 1 subscription | **Explicitly Out of Scope for Private Beta** |

---

## 2. Detailed Segment Hypotheses

### 2.1 Segment S1 — Independent AI Developers & Solo Applied Researchers `[HYPOTHESIS]`

#### Sub-Segment S1a: Multi-Host / Multi-Provider Independent Builders
- **Synthetic Profile:** Solo founder, independent ML/AI researcher, or staff-level contractor running 2–5 concurrent repos/projects across a laptop plus 1–3 local GPU workstations or cloud VMs, actively alternating between ≥2 model ecosystems (e.g., Claude Code, Codex, local open-weight models via DeepSeek/Qwen).
- **Jobs-to-be-Done (JTBD):**
  1. *"When I start my day across 4 active projects and 3 machines, help me immediately see what finished, what stalled or burned GPU/API spend overnight, and what needs my decision—without opening 12 SSH/tmux windows."*
  2. *"When I switch from one AI assistant to another (rate limits, model strengths, or privacy), preserve scoped project context and prior dead ends so I do not repeat failed experiments."*
  3. *"When I travel with my laptop, let me safely inspect or stop a runaway job on my home/office workstation without exposing an unauthenticated shell to the public internet."*
- **Current Cobbled Alternative `[DERIVED]`:** GitHub Issues/Markdown + tmux/SSH + Tailscale Personal ($0) + local worktree wrapper (Paradev/Conductor) + manual Anthropic/OpenAI billing checks.
- **Acute Trigger Events:** Overnight runaway API spend or hung GPU training run; thermal throttling on local multi-GPU box; hitting a provider rate limit mid-investigation and losing context across tools; security scare from exposed dev port/tunnel.
- **Economic Buyer = User:** Pays out of personal pocket or small sole-proprietor expense budget; highly price-sensitive due to existing $40–$240/mo model subscriptions (`SRC-01`, `SRC-02`, `SRC-04`).

#### Sub-Segment S1b: Single-Laptop Cloud-Only Indie Developers
- **Synthetic Profile:** Indie SaaS builder working on 1–2 web/app repos on a single laptop using Claude Code / Copilot / Grok Build.
- **Hypothesis on Fit `[HYPOTHESIS]`:** **Weak commercial fit.** Single-machine developers rarely need multi-host fleet telemetry, thermal placement, or a separate private approval plane. Free local worktree managers (Paradev, Conductor) plus Linear Free / GitHub Projects cover most of their needs, and Vibe Kanban's commercial cloud closure (`SRC-10`) warns strongly against building a paid solo-only SaaS wrapper here. Included in discovery interviews specifically to test where the boundary of pain sits.

---

### 2.2 Segment S2 — Small AI Research & Engineering Teams (2–15 Technical Staff) `[HYPOTHESIS]`

#### Sub-Segment S2a: Small Applied AI / ML Engineering Teams & Startups (3–15 engineers)
- **Synthetic Profile:** Seed/Series-A AI product startups, robotics/bio/scientific-computing teams, or small platform teams sharing on-prem GPU servers (2–16 GPUs) plus cloud burst capacity, while engineers run parallel coding agents (Claude Code, Codex, OpenHands, Copilot) across shared repositories.
- **Jobs-to-be-Done (JTBD):**
  1. *"When multiple engineers and AI agents run concurrent jobs against shared repos and GPUs, enforce explicit human approval before consequential execution so an autonomous agent—or a compromised web tool—cannot burn compute, corrupt state, or leak credentials."*
  2. *"Give our technical lead one auditable view of active investigations, running workloads, abandoned containers/processes, per-project AI/compute spend, and why past experiments were stopped or rejected."*
  3. *"Avoid locking our entire engineering workflow and project memory into a single frontier-model vendor whose pricing, terms, or ownership may change."*
- **Current Cobbled Alternative `[DERIVED]`:** Linear ($10–$18/seat/mo) or GitHub Projects + W&B Pro ($60+/mo) or ClearML ($0 OSS / $15/seat) + Tailscale Standard ($8/seat/mo) + Grafana ($0–$19+/mo) + LiteLLM ($0 OSS) + Slack "who is using GPU 2?" messages.
- **Acute Trigger Events:** Two engineers/agents collide on a shared GPU box or leave zombie containers occupying VRAM; surprise 4-figure agent token bill; vendor acquisition/rebrand (e.g., Cursor → SpaceX/Grok Build, `SRC-04`) triggers vendor-independence review; enterprise customer or investor asks for AI execution audit trail / EU AI Act Article 50 / NIST AI RMF controls (`SRC-26`, `SRC-27`).
- **Economic Buyer vs. User:** CTO, Head of Engineering, or Principal ML Engineer (company card / engineering tooling budget).

#### Sub-Segment S2b: Independent Research Labs, Academic Groups & Boutique AI Consultancies (2–12 people)
- **Synthetic Profile:** University AI labs, non-profit/independent research collectives, or specialist AI engineering consultancies delivering client research under strict NDA/IP boundaries.
- **Jobs-to-be-Done (JTBD):**
  1. *"Preserve the full intellectual history of investigations—including negative results, superseded hypotheses, and cross-model disagreements—so new researchers or clients never re-run dead ends."*
  2. *"Keep private operational data, client repos, and execution control strictly on self-hosted or owner-controlled infrastructure, with explicit owner sign-off before anything is exported or published."*
- **Current Cobbled Alternative `[DERIVED]`:** Notion/Obsidian + Git + Slurm/SSH scripts + MLflow OSS + ad-hoc lab spreadsheets.
- **Buyer Constraint `[HYPOTHESIS]`:** Academic labs are grant-funded and often expect $0 open-source or low flat annual lab licenses; boutique consultancies have higher WTP when client IP isolation and auditability protect billable engagements.

---

### 2.3 Explicit Non-Target Segments (Excluded from Beta) `[HYPOTHESIS]`
- **S3a — Mid-Market & Large Enterprises (>50 engineers):** Require SOC 2 Type II, ISO 27001, SCIM/SAML, custom DPAs, procurement security questionnaires, and 24/7 SLAs before adoption. Attempting to serve S3a within a candidate 8–12 week beta is unrealistic and directly competes head-on with OpenHands Enterprise, GitHub Enterprise, W&B Enterprise, and ClearML Enterprise (`SRC-03`, `SRC-06`, `SRC-11`, `SRC-12`).
- **S3b — Single-Model Casual / Beginner Coders:** No multi-provider handover pain, no machine fleet, $0 willingness-to-pay above a $10–$20/mo coding subscription.

---

## 3. Market Opportunities (Grounded in Dated Evidence)

Every opportunity below separates verifiable external evidence from unvalidated hypotheses about Rialú's ability to capture it:

| Opportunity | Verifiable Market Evidence `[EVIDENCE]` | Candidate Rialú Alignment `[HYPOTHESIS]` |
| --- | --- | --- |
| **O1: Multi-Model & Post-Consolidation Independence** | 75% of developers use 2–5 AI products weekly (`SRC-23`, Oct 2026); 61% of manual-selecting Copilot users use >1 model (`SRC-22`, Oct 2026); MCP moved to Linux Foundation AAIF (`SRC-25`, Dec 2025); Cursor acquired by SpaceX & rebranded to Grok Build (`SRC-04`, Aug/Nov 2026); Conductor joined Meta (`SRC-09`). | Buyers who deliberately avoid single-lab lock-in need a neutral MCP-native workspace and cross-provider handover record that survives model/vendor churn. |
| **O2: Closing the AI Velocity-vs-Governance Gap** | >40% of GitHub PRs (~110M/mo in Sep 2026) started with an AI agent draft, up from 17% in Mar 2026 (`SRC-22`); DORA 2025 reports ~90% adoption vs. 30% low/no trust and rising delivery instability without guardrails (`SRC-24`); 93% of developers say source attribution matters for trust (`SRC-23`). | Rialú's brief-revision binding, held job proposals, independent human approval, and explicit negative-result/evidence records directly target the "verification tax" and audit gap. |
| **O3: Zero-Trust Execution Control for Autonomous Agents** | OWASP Top 10 for Agentic Applications highlights excessive agency, goal manipulation, and cross-session memory poisoning (`SRC-27`); EU AI Act general provisions & Article 50 took effect `2026-08-02` (`SRC-26`); Dockerfiles grew +120% YoY on GitHub in 2025 driven by agent sandboxing (`SRC-22`). | Rialú's architecture—where hosted UI compromise alone cannot start, change, stop, or publish work, and Timire enforces single-use independent approvals (`docs/rialu-prd-v2.md`)—is rare in lightweight tools below enterprise price points. |
| **O4: Unified Local/Hybrid GPU Fleet + Coding Agent Visibility** | OpenHands Teams starts at $500/mo (`SRC-06`), Warp Scale at $250/mo (`SRC-07`), and W&B corporate self-hosting requires custom Enterprise (`SRC-11`). Meanwhile small labs/startups combine local multi-GPU boxes, laptops, and cloud APIs. | A lightweight SQLite/FastAPI + agent control plane with per-die GPU telemetry, thermal placement, and abandoned-workload detection could undercut enterprise MLOps suites for 2–15 person hybrid teams. |

---

## 4. Barriers to Adoption & Commercial Risks

An objective discovery must weight adoption barriers equally with opportunities:

| Barrier | Severity `[HYPOTHESIS]` | Evidence / Basis | Impact on Commercial Viability |
| --- | --- | --- | --- |
| **B1: AI Subscription Fatigue & Solo WTP Compression** | **High** | Developers already spend $20–$200/mo on Claude (`SRC-01`), ChatGPT/Codex (`SRC-02`), Copilot (`SRC-03`), or Grok Build (`SRC-04`). Vibe Kanban wound down its $30/user/mo hosted cloud (`SRC-10`); Paradev/OpenHands/ClearML/MLflow/Langfuse offer $0 OSS cores (`SRC-06`, `SRC-08`, `SRC-12`, `SRC-13`, `SRC-16`). | Solo developers (especially S1b) may refuse any recurring SaaS fee above $0–$15/mo for a governance/orchestration layer. |
| **B2: Governance "Ceremony" vs. Developer Speed** | **High** | DORA 2025 shows teams struggle to balance velocity with guardrails (`SRC-24`); solo devs adopt local wrappers for *faster* parallel execution, not stricter approvals. | If Timire's held-proposal + independent-approval flow feels bureaucratic during rapid local iteration, users will bypass it unless approvals are scoped strictly to consequential actions (compute dispatch, spend thresholds, remote hosts, publication). |
| **B3: Agent Installation & Host Security Friction** | **High** | Installing a privileged host daemon (`rialu-agent`) on workstations/GPU servers triggers immediate security scrutiny—especially from a new, small vendor without SOC 2 or third-party penetration test reports. | Open-source/inspectable agent code, self-hosted private authority, and clear read-only vs. control modes are likely mandatory trust prerequisites (`[HYPOTHESIS]`). |
| **B4: Incumbent Feature Absorption** | **Medium–High** | Linear already ships MCP + Agent Platform on its $0 Free tier (`SRC-18`); GitHub Copilot/Actions bundles multi-model agents + approval environments (`SRC-03`); OpenHands already markets an open-source MIT "Agent Control Plane" (`SRC-06`). | Any feature that is purely a Kanban board, basic MCP connector, or API spend cap is already commoditized; Rialú must win on *integrated execution governance + heterogeneous fleet + research decision lineage*, or risk being absorbed. |
| **B5: Onboarding & Multi-Component Complexity** | **Medium–High** | Rialú v2 spans hosted/local UI, private authority boundary, Timire queue, machine agents, MCP, and optional memory/telemetry/vault integrations (`docs/rialu-prd-v2.md`). | If time-to-first-value exceeds 15–30 minutes for a solo developer or 1–2 hours for a small team, trial drop-off will be severe. |
| **B6: Product, IP & Multi-Tenant Readiness Gaps** | **High (`[UNKNOWN]` pending C001)** | `docs/commercial/README.md` explicitly states Rialú is currently a single-user internal system with unvalidated commercial rights, tenant isolation, and security readiness. | Commercial viability cannot be confirmed until C001 (IP/readiness) and C004 (tenant isolation) are reconciled with C002 demand evidence. |

---

## 5. Addressable Market Sizing Framework (Transparent Bounds — Not Fabricated TAM)

Per RIALU-C002's requirement to distinguish evidence from estimates, this section **does not invent a top-down multi-billion-dollar TAM**. Instead, it anchors on verifiable developer-population evidence and states an explicit bottom-up **serviceable hypothesis** for a bootstrapped/small-team commercial beta:

- **Global Developer Anchor `[EVIDENCE]`:** GitHub crossed 180 million developer accounts in 2025 (`SRC-22`). Roughly 73% of surveyed developers use AI tools daily and 75% use 2–5 distinct AI products weekly (`SRC-23`, Oct 2026).
- **Bottom-Up Beta & Year-1 Serviceable Target `[HYPOTHESIS]` / `[DERIVED]`:**
  - A commercial product built by a very small team does not need millions of users; it needs a repeatable, reachable niche with acute pain.
  - **Hypothesized Serviceable Beachhead (S1a + S2a/S2b):**
    - Independent multi-host / local-GPU AI builders (`S1a`): estimated `25,000–100,000` globally `[HYPOTHESIS — unverified]`.
    - Small AI research & applied engineering teams of 2–15 people operating hybrid local/cloud compute (`S2a + S2b`): estimated `10,000–40,000` teams globally `[HYPOTHESIS — unverified]`.
  - **Minimum Viable Commercial Traction Check `[DERIVED]`:** Achieving $10,000 MRR ($120k ARR) requires e.g. `~100` small teams at `$100/mo` average revenue per team, OR `~40` teams at `$150/mo` + `~200` solo power users at `$20/mo`. Whether acquisition cost and support load make those numbers viable is modeled in [pricing-and-go-no-go.md](pricing-and-go-no-go.md) and must be validated in customer interviews.

---

## 6. Falsifiable Segment Hypotheses (To Test in Interviews)

| Hypothesis ID | Falsifiable Statement `[HYPOTHESIS]` | Confirmation Signal (in Interviews) | Disconfirmation Signal (Pivot / Reject) |
| --- | --- | --- | --- |
| **H-S1** | Multi-host / multi-model AI developers (`S1a`) experience recurring (≥1x/month) loss of time, money, or work from fragmented agents, abandoned workloads, or cross-provider context loss. | ≥60% of S1a interviewees cite a concrete incident in the last 30 days with measurable wasted hours or compute/API cost. | Most report "annoying but fine with tmux/GitHub" and recall no costly incident in the past 90 days. |
| **H-S2** | Small hybrid AI teams (`S2a/S2b`, 2–15 people) experience stronger *governance and visibility* pain (who is running what on which GPU, approval of costly/risky agent runs, audit of failed experiments) than solo developers. | ≥60% of S2 interviewees have already built internal scripts, Slack rules, or paid tools to manage shared compute/agent governance. | Teams report native GitHub/Linear/W&B/ClearML already solves 90%+ of their workflow with no appetite for another control plane. |
| **H-S3** | Vendor independence (switching across Claude, OpenAI, Gemini, and local open-weight models via MCP without losing project/decision history) is a **buying criterion**, not merely a nice-to-have. | ≥50% of interviewees actively run ≥2 model providers weekly AND express concern about lock-in/pricing/ownership changes affecting their workflow state. | Interviewees treat provider switching as trivial ("everything is just in Git markdown files") and see zero value in a vendor-neutral governance layer. |
| **H-S4** | Zero-trust execution separation (hosted UI untrusted; independent human approval required for consequential dispatch) is valued by small teams with sensitive IP/GPUs, provided routine read/draft work stays frictionless. | ≥50% of S2 interviewees cite agent over-permissioning, credential risk, or runaway execution as a top-3 blocker to giving agents broader autonomy. | Interviewees view decoupled approval as unacceptable friction and prefer pure local CLI permission prompts or fully cloud-hosted SaaS. |
| **H-S5** | Recording negative results and abandoned investigations in a searchable decision ledger is actively valued by applied research teams (`S2b`, `S2a`), rather than ignored as extra documentation overhead. | ≥50% of research-heavy interviewees cite repeating failed experiments or losing rationale for past stops within the last 6 months. | Interviewees state Git commits/PRs/Notion already suffice and refuse manual decision logging. |
| **H-S6** | Single-laptop indie builders (`S1b`) will not pay a recurring fee for execution governance. | <20% of S1b interviewees demonstrate behavioral WTP >$15/mo, confirming exclusion from paid focus. | ≥50% of S1b demonstrate concrete WTP ≥$20/mo (would justify re-evaluating S1b). |
