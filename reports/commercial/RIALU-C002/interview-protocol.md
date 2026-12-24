# RIALU-C002 — G2: Customer Interview Protocol & Recruitment Plan

**Brief:** [briefs/RIALU-C002.md](../../../briefs/RIALU-C002.md)
**Gate:** G2 — Interview Protocol
**Audit Date:** 2026-12-24
**Registration Commit:** `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb`

> **MANDATORY EXECUTION GATE — NO OUTREACH AUTHORIZED:**
> Per `briefs/RIALU-C002.md`, **no prospective customer may be contacted, recruited, surveyed, or pitched without explicit owner approval.** This document is a ready-to-execute discovery protocol only. Zero outreach has been performed during RIALU-C002.

---

## 1. Discovery Objectives & Anti-Bias Design

This protocol is designed to **falsify**—not merely confirm—the segment (`H-S1`..`H-S6`) and pricing (`H-P1`..`H-P5`) hypotheses in [segment-hypotheses.md](segment-hypotheses.md) and [pricing-and-go-no-go.md](pricing-and-go-no-go.md).

Core methodological rules:
1. **Past behavior over future promises (Mom Test):** Ask about concrete incidents from the last 7–90 days, tools currently installed, hours actually spent, and money already paid—never open with "Would you use a tool that does X?"
2. **No solution pitching in Parts 1–3:** Do not describe Rialú's architecture or feature list until Part 4, so interviewees reveal their actual mental model and priorities unprimed.
3. **Include negative/skeptic cases:** Deliberately interview 2–4 users who already rely exclusively on free OSS (`ClearML`/`MLflow`/`OpenHands`) or bundled platforms (`GitHub`/`Linear`) to understand switching barriers.
4. **Strict privacy & public-repo separation:** All prospect names, contact details, company names, audio/transcripts, and raw notes MUST stay exclusively in owner-controlled private storage—**never** in this public Git repository. Only anonymized aggregate tallies may enter repository reports.

---

## 2. Target Sample Plan (Post-Approval Execution)

**Total target sample:** **18–24 semi-structured interviews** (45 minutes each, video/audio or structured async written fallback where preferred), stratified across segments:

| Stratum | Target Count | Inclusion Criteria | Purpose |
| --- | --- | --- | --- |
| **S1a — Multi-Host / Multi-Model Solo Builders** | 6–7 | Independent dev/researcher; ≥2 machines (or local GPU + cloud); ≥2 AI coding/model providers used weekly | Test `H-S1`, `H-S3`, solo WTP ceiling (`H-P1`) |
| **S1b — Single-Laptop Indie Builders** | 2–3 | Solo dev on 1 machine using AI coding agents | Control group to test `H-S6` (expected exclusion) |
| **S2a — Small Applied AI / ML Engineering Teams (2–15 staff)** | 6–8 | CTO, Eng Lead, or Senior ML Engineer managing shared repos + agents + local/cloud compute | Test `H-S2`, `H-S3`, `H-S4`, team WTP (`H-P2`, `H-P3`) |
| **S2b — Independent Research Labs / AI Consultancies (2–12 staff)** | 4–6 | PI, Lab Lead, or Consultancy Principal handling multi-experiment research or NDA client work | Test `H-S4`, `H-S5` (negative-result lineage & private boundary) |

**Stopping rule:** Pause recruitment after the first 12 interviews (at least 4 S1a, 4 S2a, 2 S2b, 2 S1b) to run an interim synthesis; adjust screening criteria if a sub-segment shows zero pain, or complete the remaining 6–12 interviews to reach Go/No-Go statistical clarity.

---

## 3. Recruitment Plan & Channels (Requires Owner Approval Before Use)

### 3.1 Candidate Recruitment Channels (Low-Spam, High-Signal)
1. **Warm Personal & Peer Network (First Wave — 6–8 interviews):** Direct 1-to-1 invitations to known independent AI engineers, small-lab founders, and open-source maintainers (must guard against politeness bias by strictly enforcing behavioral evidence scoring).
2. **Targeted Technical Communities (Second Wave — 8–10 interviews):** Opt-in research posts (following each community's rules) in relevant forums: local-LLM / self-hosted GPU communities, MCP developer forums, MLOps community channels, indie AI founder groups, and Hacker News / Lobste.rs / Reddit technical threads where practitioners publicly discuss multi-agent or GPU-fleet pain.
3. **Public OSS & Maintainer Outreach (Third Wave — 4–6 interviews):** Thoughtful, non-sales 1-to-1 outreach to active contributors or issue authors on multi-agent, MCP, or local-GPU tooling repos who have publicly described workflow/governance friction.

### 3.2 Incentive Policy `[HYPOTHESIS — Owner Decision Required]`
- **Option A (No cash incentive):** Offer a summarized, anonymized copy of the benchmark/discovery findings + optional early private-beta invite (lowers incentive-hunter bias, slower recruitment).
- **Option B (Modest honorarium):** €40–€60 / $50 gift card or charity donation for verified S2 technical leads (speeds cold recruitment; requires strict screener verification).
- **Budget cap for 20 interviews (if Option B chosen):** €800–€1,200 (`[DERIVED]` — requires explicit owner budget sign-off).

### 3.3 Pre-Interview 6-Question Screener (Async Form or 2-Min Intake)
1. **Role & Team Size:** Solo independent / 2–5 technical staff / 6–15 technical staff / 16–50 / >50 *(filter out >50 except as explicit non-target check)*.
2. **Active AI Providers (Last 30 Days):** Which AI coding/research providers have you used? *(Claude, OpenAI/Codex, GitHub Copilot, Gemini, Grok Build/Cursor, local open-weight models, other — require ≥2 for S1a/S2)*.
3. **Compute Footprint:** Where do your coding agents or experiments run? *(Single laptop only / Laptop + home or office workstation / Shared on-prem GPU server(s) / Cloud VMs or GPUs / Hybrid local + cloud)*.
4. **Current Governance / Tracking Tools:** Which tools do you use today to track projects, runs, spend, or machines? *(Linear, GitHub Projects, W&B, ClearML, MLflow, Langfuse/LangSmith, LiteLLM, Tailscale, Grafana, tmux/SSH, spreadsheets/markdown)*.
5. **Monthly Tool Spend Band:** Roughly how much does your personal or team AI + DevOps tooling cost per month (excluding raw GPU hardware purchase)? *(<$50 / $50–$200 / $200–$1,000 / >$1,000 / Unsure)*.
6. **Consent Check:** Confirm willingness to participate in a 45-minute research conversation with no sales pitch, and select recording preference (no recording / audio-only transcript / notes only).

### 3.4 Outreach Message Template (Draft Only — Do Not Send Without Approval)
> **Subject:** Quick 30–45 min research chat on multi-model AI workflows & compute tracking (not a sales pitch)
>
> Hi [Name],
>
> I'm doing independent product discovery on how solo AI builders and small research/engineering teams keep track of multi-model coding agents, experiments, spend, and local/cloud machines without getting locked into one AI vendor.
>
> I'm not selling anything—I'm trying to learn where current tools (GitHub, Linear, tmux, W&B, ClearML, etc.) work well and where they actually break down in day-to-day work. Would you have 30–45 minutes next week to walk through how your setup works today? Happy to share an anonymized summary of what we learn across ~20 teams afterward.
>
> Best,
> [Owner / Researcher Name]

---

## 4. Consent & Privacy Script (Read Verbatim at Start of Call)

> "Thank you for making time today. Before we start: this is strictly product discovery—I am not pitching or selling a product. Anything you share will be kept private and anonymized; neither your name, your company, nor any proprietary system details will ever be published or committed to any public repository. You can skip any question or stop at any time. Is it okay if I take written notes? [If recording requested:] Would you also consent to local audio recording solely for my private notes, which will be deleted within 30 days after anonymization? Saying no to recording is completely fine."

---

## 5. Semi-Structured Interview Guide (45 Minutes)

### Part 1: Context & Current Stack Inventory (5 min)
*Goal: Ground the conversation in concrete reality from the last 7 days.*
1. Walk me through what you (and your team) actually built or experimented on in the **last 7 days**.
2. Which AI assistants/agents, repositories, and machines were involved?
3. When you open your laptop in the morning, **how do you figure out** what is still running, what finished overnight, and what needs your attention?

### Part 2: Concrete Incident Walkthroughs (12 min)
*Goal: Separate real, recurring pain from hypothetical annoyance.*
4. Tell me about the **last time** an AI agent run, training job, or experiment went sideways, stalled, or quietly kept running without you noticing. What happened, how did you catch it, and what did it cost you (time, GPU hours, API spend, or rework)?
5. Tell me about the **last time** you switched from one AI provider/model to another mid-project (or handed an investigation to a teammate). How did you transfer context, and what got lost?
6. Tell me about the **last time** you or a teammate stopped an experiment or abandoned an idea because it didn't work. Where does that "why we stopped" record live today? Have you ever accidentally repeated a dead end?
7. *(Team S2 only)* Tell me about the **last time** two people or two agents collided on shared hardware, a repo branch, or a budget cap. How did you resolve it?

### Part 3: Current Workarounds & Existing Spend (10 min)
*Goal: Establish behavioral proof of priority—what have they already built or paid for?*
8. Have you written any custom scripts, dashboards, Slack rules, cron jobs, or wrapper tools to manage agents, machines, or AI spend? How many hours did setting it up and maintaining it take over the last 3 months?
9. What tools are you **currently paying for** in this workflow (models, trackers, observability, VPN, CI, project tracking)? Which one would you cancel last, and which one feels like the worst value?
10. Have you tried and **abandoned** any agent orchestrators, MLOps platforms, or observability tools in the last 12 months (e.g., W&B, ClearML, OpenHands, Cursor/Grok Build, Devin, LangSmith, Vibe Kanban)? Why did you stop using them?

### Part 4: Governance, Trust Boundaries & Ceremony Trade-Offs (10 min)
*Goal: Test Rialú's specific architectural bets without leading the witness.*
11. If an AI agent wants to run a costly job, touch a shared GPU machine, modify a repo, or publish results, **what level of human approval feels right** vs. what feels like annoying bureaucracy you would immediately turn off?
12. How comfortable are you giving a **cloud-hosted SaaS web app** credentials or execution authority over your local workstations/GPU servers? What would have to be true (open-source agent, self-hosted control plane, zero-trust separation, offline kill-switch) for you to install a host agent?
13. *(Now briefly present a neutral 60-second concept description—no sales hype:)*
    > "Imagine a single self-hostable or hybrid workspace that connects via MCP across Claude/OpenAI/Gemini/local models, tracks ideas through decisions including negative results, monitors your local/cloud machines and idle/abandoned jobs, and keeps execution approval in a separate private authority so even a compromised web UI cannot start or change jobs."
    - **Unprompted reaction:** What part of that sounds genuinely useful vs. overkill or redundant with what you already have?
    - **Deal-breaker check:** What single missing feature, security gap, or setup hurdle would make you reject it on day one?

### Part 5: Willingness-to-Pay & Budget Reallocation (8 min)
*Goal: Avoid fake "yeah I'd pay $50" answers; force realistic trade-offs.*
14. **Budget Reallocation (Forced Choice):** If you adopted a tool that solved [the top pain they actually described in Part 2], **which existing tool or spend line** would it replace, or would it require brand-new budget? Who signs off on that budget?
15. **Van Westendorp Price Sensitivity Probe** *(calibrated to Solo monthly USD/EUR or Team monthly USD/EUR for their team size)*:
    - At what monthly price would this feel **so cheap** you'd question its quality or long-term sustainability?
    - At what monthly price would it feel like a **bargain / easy yes**?
    - At what monthly price would it start to feel **expensive**, though you'd still consider it?
    - At what monthly price would it be **too expensive** to consider regardless of features?
16. **Packaging Preference:** Would you prefer (a) open-source free solo core + paid team governance, (b) flat monthly per-seat fee, (c) flat per-team + per-node/machine fee, or (d) annual self-hosted license? Why?
17. **Behavioral Commitment Check (Non-Binding):** If a private beta existed in ~3 months addressing [their top stated pain], would you want to be notified for a hands-on trial, or would you wait until it's mature? *(Note: Do NOT promise a launch date or collect payments.)*

---

## 6. Post-Interview Scoring & Evidence Hygiene Rubric

Within 24 hours of each interview (stored privately outside Git), score every respondent on **behavioral evidence levels** so synthesis resists optimism bias:

| Evidence Level | Definition | Counts Toward Go/No-Go? |
| --- | --- | --- |
| **L0 — Polite Opinion** | "Sounds cool", "I might try it", vague future interest | **No** (explicitly discounted) |
| **L1 — Recalled Incident** | Specific dated incident in last 90 days (wasted time/compute/lost handover) | Partial (pain awareness) |
| **L2 — Active Workaround** | Built scripts, cron jobs, Slack protocols, or spends ≥2 hrs/mo managing the gap | **Yes** (strong pain proof) |
| **L3 — Active Budget Spend** | Currently pays for a commercial tool or explicitly reallocates existing budget | **Yes** (strong WTP proof) |
| **L4 — Concrete Next-Step Action** | Volunteers specific workflow/machine footprint for scoped trial or introduces economic buyer | **Yes** (strongest pre-beta signal) |

### Required Structured Fields per Anonymized Interview Record
- `interview_id` (synthetic, e.g., `INT-001`), `date_utc`, `segment_code` (`S1a`/`S1b`/`S2a`/`S2b`)
- `providers_used_weekly` (count + list), `machine_count` (local GPUs / workstations / cloud)
- `top_3_incidents_last_90d` + quantified cost/hours
- `current_monthly_stack_spend_usd` + `est_monthly_glue_hours`
- `governance_ceremony_reaction` (`values_strict_split` / `wants_selective_approval` / `rejects_ceremony`)
- `deployment_requirement` (`must_self_host` / `hybrid_private_ok` / `saas_only`)
- `vw_prices` (`too_cheap`, `bargain`, `expensive`, `too_expensive`) + `preferred_packaging`
- `highest_evidence_level` (`L0`..`L4`) + `key_objections`
- `hypotheses_supported` / `hypotheses_disconfirmed` (`H-S1..H-S6`, `H-P1..H-P5`)
