# RIALU-C002-R1 — W1: Owner-Ready Recruitment, Interview, Consent & Coding Pack

**Brief:** [briefs/RIALU-C002-R1.md](../../../briefs/RIALU-C002-R1.md)
**Frozen Protocol:** [protocol-freeze.md](protocol-freeze.md) (`v1.0-frozen`, `2026-12-24`)
**Anonymised Schema:** [anonymised-scorecard-schema.json](anonymised-scorecard-schema.json)
**Blank Data-Entry Template:** [anonymised-data-entry-template.json](anonymised-data-entry-template.json)
**Single-Page Evaluation Scorecard:** [evaluation-scorecard.md](evaluation-scorecard.md)
**Gate G1 Status:** `BLOCKED — OWNER APPROVAL & PRIVATE CUSTODY CONFIRMATION REQUIRED BEFORE ANY OUTREACH`

> **Mandatory Owner-Input Gate:** Do **NOT** send outreach messages, post publicly, pay incentives, or collect personal data until the owner has reviewed and explicitly signed off on all items in **Section 1 (Owner Pre-Launch Checklist)**. No personal data, transcripts, contact lists, company names, distinctive quotes, or operational topology may ever enter Git, Mnemos, or AI context.

---

## 1. Owner Pre-Launch Sign-Off Checklist (Gate G1)

Before contacting the first prospect, the owner must make and record these five decisions in **private owner-controlled storage** (never paste raw private paths, personal contact sheets, or credentials into Git):

| # | G1 Decision Required | Options / Requirements | Owner Decision (Record Privately) |
| --- | --- | --- | --- |
| **1.1** | **Private Custody Location** | Choose an encrypted, owner-controlled private folder/vault outside Git, outside Mnemos, and outside AI tool workspaces for: (a) participant contact & ID mapping key, (b) consent records, (c) raw notes and any consented local audio. Confirm backup/access control and deletion workflow. | `[ ] Confirmed (private path kept out of Git)` |
| **1.2** | **Consent & Retention Policy** | Approve the verbatim verbal consent script and written privacy/retention notice in **Section 4** (including default **30-day deletion** of any raw local audio/identifying notes after anonymised coding, no automatic recording/import, and right to withdraw prior to aggregation). | `[ ] Approved / [ ] Edited` |
| **1.3** | **Recruitment Channels & Public Posting** | Approve Wave 1 warm 1-to-1 network outreach. **Separate explicit owner determination required** before any (a) public community post (Draft B) or (b) cold third-party / OSS maintainer outreach (Draft C). | `[ ] Wave 1 Warm Only` / `[ ] Community Post Approved` / `[ ] OSS Outreach Approved` |
| **1.4** | **Incentive Policy & Budget Cap** | Choose **Option A:** €0 cash (anonymised findings summary + optional non-binding early-trial notification) OR **Option B:** modest honorarium (e.g., €40–€60 / $50 gift card or charity donation for verified `S2` leads, hard budget cap €800–€1,200). **Any paid spend requires separate explicit owner authorisation.** | `[ ] Option A (€0)` / `[ ] Option B (Cap: ____)` |
| **1.5** | **Outreach Wording & Neutrality Sign-Off** | Review Drafts A–C in **Section 3** and the 45-minute guide in **Section 5** to confirm neutral wording, zero product/launch promises, and accurate GDPR identity/contact details inserted privately by the owner before sending. | `[ ] Approved` |

---

## 2. Pre-Interview Screener & Deterministic Segment Classification

Send as a short async intake form (stored privately) or complete in 2 minutes before booking a 45-minute slot.

### 2.1 Screener Questions (Q1–Q7)

1. **Role & Team Size:** Which best describes your current working setup?
   - `(a)` Solo independent developer / researcher
   - `(b)` Small engineering / product startup team (2–15 technical staff)
   - `(c)` Research lab, academic group, or specialist AI consultancy (2–12 technical staff)
   - `(d)` Mid-market or large organisation (16–50 technical staff) *(note: >15 requires manual check; >50 excluded)*
   - `(e)` Large enterprise (>50 technical staff) → **`EXCLUDED (S3a)`**
2. **Active AI Model / Agent Providers (Last 30 Days):** Which AI coding/research providers have you personally or as a team used weekly in the last 30 days? *(Select all that apply)*
   - Claude / Claude Code · OpenAI / ChatGPT / Codex · GitHub Copilot · Gemini · Cursor / Grok Build · Local / self-hosted open-weight models (e.g., DeepSeek, Qwen, Llama) · Other
3. **Compute & Machine Footprint:** Where do your coding agents, experiments, or workloads run?
   - `(a)` Single laptop only (no remote/local workstations or GPU servers)
   - `(b)` Laptop + 1 or more additional local workstations / home or office GPU machines
   - `(c)` Shared on-prem / office GPU server(s) or lab cluster
   - `(d)` Cloud VMs / cloud GPUs (e.g., AWS/GCP/RunPod/Lambda/Vast)
   - `(e)` Hybrid: local workstations/GPUs + cloud compute
4. **Current Tracking & Governance Stack:** Which tools do you use today to track projects, experiments, agent runs, spend, or machines? *(Select all that apply)*
   - GitHub Issues/Projects · Linear · W&B · ClearML · MLflow · SkyPilot · Langfuse / LangSmith · LiteLLM · Tailscale · Grafana · tmux / SSH / Slurm · Spreadsheets / Markdown / Notion · Custom scripts
5. **Monthly Tool Spend Band (Excluding GPU Hardware Purchase):** Roughly what is your personal or team monthly spend on AI models + DevOps/MLOps tooling?
   - `<$50` · `$50–$200` · `$200–$1,000` · `>$1,000` · `Unsure / Prefer not to say`
6. **Budget / Decision Role (Team Respondents Only):** When your team adopts a new $100–$250/month engineering or research tool, what is your role?
   - Final decision-maker / budget holder · Primary technical evaluator / recommender · Individual contributor (no budget influence) · N/A (solo)
7. **Consent & Recording Preference:** This is a 45-minute independent research conversation with **no sales pitch**. Do you consent to participate under our attached privacy notice? Select note-taking preference:
   - `Written notes only (no recording)` *(default)*
   - `Local audio recording for private transcription only (deleted within 30 days after anonymisation)`
   - `Decline / Do not proceed`

### 2.2 Deterministic Segment Assignment Table

| Screener Combination | Assigned Stratum | Eligible for G2 Quota? | Target Count |
| --- | --- | --- | --- |
| Q1 = `(b)` (2–15 tech staff) AND Q2 ≥ 2 providers AND Q3 ∈ `{b, c, d, e}` (hybrid/shared/multi-host) | **`S2a`** | **Yes** (counts toward `≥10 S2`) | 6–8 |
| Q1 = `(c)` (2–12 lab/consultancy) AND Q2 ≥ 2 providers *(or multi-experiment / strict IP boundary)* AND Q3 ∈ `{b, c, d, e}` | **`S2b`** | **Yes** (counts toward `≥10 S2`) | 4–6 |
| Q1 = `(a)` (solo) AND Q2 ≥ 2 providers AND Q3 ∈ `{b, c, d, e}` (≥2 machines or local GPU + cloud) | **`S1a`** | **Yes** (counts toward `≥6 S1a`) | 6–7 |
| Q1 = `(a)` (solo) AND Q3 = `(a)` (single laptop only) | **`S1b` (Control)** | **No — additional control only** | 2–3 max |
| Q1 = `(e)` (>50 staff), OR Q2 < 2 providers (non-research solo), OR Q7 = Decline | **`EXCLUDED`** | **No** (log in funnel only) | 0 |

*(Edge case: If Q1 = `(d)` 16–50 staff, exclude from primary `S2a`/`S2b` quota unless the respondent leads an autonomous 2–15 person AI research/engineering sub-team with independent tooling authority; log any such boundary case explicitly.)*

---

## 3. Owner-Ready Outreach Drafts (DRAFT ONLY — DO NOT SEND WITHOUT G1 SIGN-OFF)

> **Usage Guardrail:** Personalise bracketed placeholders privately. Never promise a product, feature, price, or launch date. Log every outreach batch count (and decline/no-response count) in the recruitment funnel tracker without storing personal identifiers in Git.

### Draft A — Warm 1-to-1 Network Invitation (Wave 1 — Owner-Approved Contacts)
> **Subject:** Quick 45-min research chat on multi-model AI workflows & compute tracking (not a sales pitch)
>
> Hi [Name],
>
> I'm running a structured research study on how independent AI builders and small research/engineering teams keep track of multi-model coding agents, experiments, spend, and local/cloud machines without locking into a single AI vendor.
>
> This is strictly discovery—not a sales pitch, and I'm not launching or selling anything on the call. I'm trying to learn where existing tools (GitHub, Linear, tmux/SSH, W&B, ClearML, LiteLLM, etc.) already work well and where day-to-day workflows genuinely break down.
>
> Would you have 45 minutes in the next week or two to walk through how your current setup works? Notes stay private and strictly anonymised (no recording unless you opt in), and I'm glad to share an anonymised summary of the cross-team findings afterward.
>
> Best,
> [Owner Name]

### Draft B — Opt-In Technical Community Post *(Requires Separate Owner Determination Before Any Public Posting)*
> **Title:** [Research] 45-min practitioner interviews: how small AI teams & multi-host builders manage multi-model agents and local/cloud GPUs (no pitch)
>
> I'm conducting 18–24 structured 45-minute research interviews with:
> 1. Technical leads / ML engineers at **small AI teams or research labs (2–15 people)** running hybrid local/cloud compute and multiple AI coding/model providers, and
> 2. **Independent multi-host builders** running coding agents or experiments across ≥2 machines and ≥2 AI providers.
>
> **Goal:** Understand actual workflow incidents, workarounds, trust boundaries around host agents/approvals, and where existing OSS or commercial stacks (GitHub, Linear, ClearML, MLflow, W&B, OpenHands, LiteLLM, tmux) are already good enough vs. where they break.
>
> **Ground rules:**
> - Strictly research—no sales pitch, no product demo required, no commitment.
> - Strict privacy: no names, employers, or proprietary details published; audio recording is opt-in only and deleted within 30 days of anonymisation.
> - Every participant receives an anonymised summary of findings once the study completes. [If Option B approved by owner: *Verified small-team leads may optionally claim a €XX / $XX gift card or charity donation.*]
>
> If you fit either profile and are open to sharing candidly (especially if you're happy with your current OSS stack and skeptical of new control planes!), please fill out this 2-minute intake [Private Screener Link] or DM me.

### Draft C — Public OSS / Technical Practitioner 1-to-1 Outreach *(Requires Separate Owner Determination Before Third-Party Outreach)*
> **Subject:** Research question on your [topic: multi-agent / local GPU / MCP] workflow (no sales pitch)
>
> Hi [Name],
>
> I read your public [post / issue / discussion] on [specific technical friction, e.g., tracking multi-machine agent runs / GPU contention across providers]. I'm doing an independent 20-interview research study on how small AI teams and multi-host engineers handle multi-model workflows, execution governance, and machine visibility—specifically testing where existing OSS stacks already suffice and where real pain persists.
>
> There's nothing for sale here. Would you be willing to spare 45 minutes to walk through what actually works and breaks in your workflow? Everything is kept private and anonymised (recording off by default), and I'm happy to send back the anonymised findings report.
>
> No worries at all if you're busy—thanks either way.
>
> Best,
> [Owner Name]

---

## 4. Consent, Privacy & Data-Retention Materials

### 4.1 Written Pre-Interview Privacy & Retention Notice (Send With Calendar Invite)

> **Research Participant Privacy & Consent Notice**
>
> - **Research Controller:** [Owner Legal Name / Entity] ([Owner Contact Email — inserted privately before sending]).
> - **Purpose:** Independent product discovery interviews to understand real-world workflows, challenges, alternatives, and governance preferences in multi-model AI development and research compute management. This is not a marketing or sales call.
> - **Voluntary Participation:** Participation is completely voluntary. You may skip any question, decline recording, or end the interview at any time without penalty.
> - **Data Collected:** Your contact details (for scheduling and optional findings delivery), your screening responses, and written interview notes. **No automatic recording, third-party AI notetakers, or cloud transcription bots will join the call.** Local audio recording occurs only if you explicitly opt in.
> - **Anonymisation & Confidentiality:** Within 24–72 hours of the interview, structured observations are coded under an opaque non-identifying ID (e.g., `R1-001`) with all personal names, emails, employer/lab names, distinctive quotes, repository names, and infrastructure topology stripped out. Only anonymised aggregate statistics and non-identifying coded patterns may be analysed or shared in research summaries.
> - **Storage & Retention:** Raw notes, consent logs, and contact keys are kept solely in private, access-controlled storage managed by the researcher—never in public repositories or shared AI training datasets. Any consented local audio recording is permanently deleted within **30 days** of anonymised coding. Raw identifying contact records are deleted within **90 days** after study completion (or earlier upon your request), unless you separately opt in to receive the anonymised findings summary or a future trial notification.
> - **Your Rights (GDPR / Data Protection):** You may request access to, correction of, or deletion of your raw identifying interview record at any time prior to anonymised aggregation by emailing [Owner Contact Email].

### 4.2 Verbatim Verbal Consent Script (Read Aloud Before Question 1)

> "Thank you for making time today. Before we start, I want to confirm three quick things. First, this is strictly research—I'm not pitching or selling anything, and I'm not promising a product or launch date. Second, everything you share stays private: I am not using any AI meeting bot or cloud recorder, and neither your name, your organisation, nor any proprietary system details will ever enter a public repository or AI prompt. Third, you can skip any question or stop at any point.
>
> Do I have your consent to proceed and take written notes?
> [Wait for explicit 'Yes' and log timestamp privately.]
> [Only if participant opted into audio on screener:] You indicated audio recording is okay—just to re-confirm, do you consent to a local-only audio recording for my private notes, which will be permanently deleted within 30 days once anonymised? Saying no is completely fine.
> [Wait for explicit 'Yes' or 'No' and log privately.]"

### 4.3 Two-Zone Privacy & Redaction Protocol (Before Any W3 Handoff to AGY)

| Zone | Allowed Contents | Prohibited Contents | Storage |
| --- | --- | --- | --- |
| **Zone 1 — Owner Private Vault** | Contact info, screener forms, signed/logged consents, raw notes, consented local audio (≤30 days), private `Name ↔ R1-NNN` lookup key | N/A (owner private custody) | Owner-chosen encrypted private storage (**strictly outside Git, Mnemos, and AI context**) |
| **Zone 2 — Anonymised Coded Dataset** | `anonymised-data-entry-template.json` populated strictly per `anonymised-scorecard-schema.json`: opaque IDs (`R1-001`), enums, numeric ranges, coded objection tags | **ZERO** names, emails, handles, employers, universities, client names, hostnames, IP/domain topology, repo URLs, transcripts, or distinctive verbatim quotes | Delivered by owner for W3/W4 validation; public aggregate publication only after explicit owner disclosure approval |

**Mandatory Pre-Handoff Redaction Check (Owner verifies before passing JSON to AGY):**
- [ ] Every row uses an opaque `R1-NNN` ID with zero embedded initials, dates, or company codes.
- [ ] Zero raw transcripts or verbatim quotes are present anywhere in the file.
- [ ] Zero employer names, project names, repo names, hostnames, or unique team-size + location combinations that could re-identify a small lab.
- [ ] Every coded row has verified logged consent (`consent_verified: true`).

---

## 5. Neutral 45-Minute Semi-Structured Interview Guide (Mom Test)

### Interviewer Guardrails (Read Before Every Call)
1. **Past behavior first, opinions last:** Ask about the **last 7–90 days**—actual incidents, hours spent, scripts written, money paid, tools abandoned. Never open with "Would you use..."
2. **Zero pitching in Parts 1–3:** Do not explain Rialú's architecture, features, or name before Part 4.
3. **Never promise:** Do not promise features, pricing, open-source licensing, private beta availability, or launch dates.
4. **Probe disconfirming answers neutrally:** When a participant says "my current stack works fine" or "I'd never pay for this," explore *why* with genuine curiosity—disconfirming evidence is just as valuable as confirming evidence.

---

### Part 1: Context & Current Stack Inventory (5 min)
*Purpose: Anchor in concrete recent reality and verify segment classification.*
1. Walk me through what you (and your team) actually built, ran, or experimented on in the **last 7 days**.
2. Which AI coding assistants/models, repositories, and machines (laptops, local workstations/GPUs, cloud instances) were involved?
3. When you sit down in the morning, **how do you figure out** what is still running, what finished or failed overnight, and what needs your decision?

### Part 2: Concrete Behavioral Incident Walkthroughs (12 min)
*Purpose: Test `H-S1`, `H-S2`, `H-S3`, `H-S5` and separate `L0` opinions from `L1`/`L2+` facts.*
4. **Runaway / Abandoned Work:** Tell me about the **last time** an AI agent run, container, training job, or experiment went sideways, stalled, or quietly kept running without you noticing. What actually happened, how did you discover it, and what did it cost (hours, GPU time, API spend, or rework)?
5. **Cross-Provider / Teammate Handover:** Tell me about the **last time** you switched AI providers or models mid-project (or handed an ongoing investigation to a teammate). How did you move context across, and what broke or got lost?
6. **Negative Results & Dead Ends:** Tell me about the **last time** you or a teammate stopped an experiment or dropped an approach because it didn't work. Where does that "why we stopped" record live today? Have you ever accidentally re-run a dead end in the last 6 months?
7. *(Team `S2a`/`S2b` only)* **Shared Resource & Governance Collision:** Tell me about the **last time** two people or two AI agents collided on a shared GPU machine, repository branch, or API/compute budget. How did you detect and resolve it?

### Part 3: Current Workarounds, Alternatives, Budget Authority & Procurement Barriers (10 min)
*Purpose: Establish `L2`/`L3` behavioral proof, quantify status-quo costs, and test `H-P4` & adoption barriers.*
8. **Custom Glue & Workaround Cost:** Have you written custom scripts, cron jobs, Slack rules, dashboards, or spreadsheets to track agents, machines, or AI spend? Roughly how many hours did building and maintaining that take over the **last 3 months**?
9. **Current Paid Stack & Value Rank:** What tools are you **currently paying for** across this workflow (model subscriptions, issue trackers, MLOps/experiment trackers, observability, VPN, CI)? Which one would you cancel last, and which feels like the worst value?
10. **Abandoned Tools:** Have you tried and **stopped using** any agent orchestrator, MLOps platform, or observability tool in the last 12 months (e.g., W&B, ClearML, OpenHands, Cursor/Grok Build, Devin, LangSmith, Langfuse, Vibe Kanban)? What made you drop it?
11. **Budget Authority & Procurement Reality:** *(Especially `S2`)* When you want to adopt a new developer or research tool costing ~$100–$250/month (or ~$1,500–$3,000/year), **who actually approves the spend**, what payment method is used (company card vs. invoice/PO), and what security/procurement checks (security questionnaire, DPA, SOC 2, legal review, open-source audit) are mandatory before anyone can install it?

### Part 4: Trust, Host-Agent Install, Deployment & Approval Ceremony (10 min)
*Purpose: Test `H-S4`, `H-D1`, `H-P5`, `D4`, and barriers `B2`/`B3`/`B5` neutrally.*
12. **Approval Ceremony vs. Speed:** If an AI agent wants to launch a costly compute job, use a shared GPU, alter a repo, or publish output, **what level of human approval feels genuinely helpful** vs. what feels like annoying bureaucracy you'd immediately disable?
13. **Host-Agent Trust & Install Hurdles:** Imagine a lightweight daemon installed on your workstation or shared GPU server to report hardware/process state and execute approved jobs. From a **small, new vendor without SOC 2 Type II**, what would have to be true for you to even consider installing it (e.g., inspectable open-source agent code, read-only mode first, self-hosted control plane only, zero outbound cloud connection)? What would be an instant **no**?
14. **Deployment Model Comparison (Self-Hosted vs. Hosted UI + Private Authority):** Compare two architectures for a small team or solo power user:
    - **Model A (Local-first single-organisation self-hosted):** Everything runs inside your own machine/network; no external SaaS server holds your data or UI; you maintain the lightweight local install.
    - **Model B (Hosted web UI + separate private execution authority):** A hosted web interface lets you view status and draft proposals from anywhere, but execution approval stays strictly in your own private authority so even a compromised hosted UI cannot start, change, or stop jobs.
    - **Probe:** Which model fits your security and ops tolerance better, and why? Would either one be a deal-breaker?
15. **Neutral 60-Second Concept Check (Only After Q1–Q14):**
    > *"For context, the concept I'm stress-testing is a single local-first, single-organisation workspace that connects across AI providers via MCP, keeps idea-to-decision history including negative results, tracks heterogeneous local/cloud machines and potentially abandoned jobs, and enforces independent human approval for consequential runs—with a single interface rather than separate tools."*
    - **Unprompted gut check:** What part of that (if any) addresses a problem you actually felt in Parts 1–3, and what part sounds redundant or overkill?
    - **Day-1 deal-breaker:** What single missing capability, setup burden, or trust gap would make you reject it on day one?

### Part 5: Pricing, Packaging & Non-Binding Pilot Readiness (8 min)
*Purpose: Test `H-P1`–`H-P5`, `D3`, `KS-1`, `KS-2` without accepting cheap hypothetical "yes" answers.*
16. **Forced Budget Reallocation:** If a tool genuinely solved **[insert the #1 concrete pain they described in Part 2]**, which **existing tool or spend line** would it replace—or would it require brand-new budget? How realistic is getting that budget approved in the next 6 months?
17. **Van Westendorp Price Sensitivity (Calibrated to Their Setup — Solo Monthly or Team Monthly / Annual Self-Hosted):**
    - Specify currency clearly (USD or EUR) and unit (e.g., *"for your [N]-person team per month"* or *"annual self-hosted team licence"*):
      1. At what price would it feel **so cheap** you'd doubt its quality or long-term maintenance? (`too_cheap`)
      2. At what price would it feel like a **bargain / easy yes**? (`bargain`)
      3. At what price would it start to feel **expensive**, though you'd still seriously consider it? (`expensive`)
      4. At what price would it be **too expensive** to consider regardless of features? (`too_expensive`)
18. **Packaging & Open-Core Preference (No Commitment):** Without assuming any licence model is decided yet, which packaging aligns best with how you actually buy tools—and why?
    - `(a)` Open-source free core + paid commercial team governance/support (open-core)
    - `(b)` Commercial self-hosted flat annual team licence (with inspectable/source-available agent)
    - `(c)` Flat monthly team + machine/node band
    - `(d)` Per-seat monthly fee
    - `(e)` Usage/metered fee (per token or agent-hour)
    - `(f)` Would only ever use a 100% free open-source tool (`$0` WTP)
19. **Non-Binding Behavioral Pilot Check (`L4` vs. `L0`):** If a narrow, early local-first prototype existed later addressing **[their top stated pain]** (no launch date promised, no payment requested), would you wait until it's mature—or do you have a specific non-production machine/workflow where you'd actually want to test it? *(If they volunteer a specific workflow/machine or economic buyer intro, log `L4` privately; if polite "keep me posted," log `L0`.)*

---

## 6. Post-Interview Coding Guide (Owner Execution Within 24 Hours)

1. **Assign Opaque ID Immediately:** Map participant privately in Zone 1 to sequential `R1-001`, `R1-002`, etc. (never reuse skipped IDs).
2. **Score Highest Behavioral Evidence Level (`L0`–`L4`):** Apply the strict rubric in [protocol-freeze.md](protocol-freeze.md#5-frozen-behavioral-evidence-rubric-l0l4--coding-discipline). When uncertain between two levels, **score the lower level** (conservative bias).
3. **Code Core Capabilities Affected (`L2+` only):** Tag which of the 4 core Rialú capabilities had verified `L2+` behavioral pain:
   - `multi_provider_governance`
   - `execution_approval`
   - `fleet_abandoned_job_visibility`
   - `decision_lineage_negative_results`
4. **Preserve `null` (`unknown`) vs. `0`:**
   - Respondent stated "0 hours spent on glue scripts" → `0`.
   - Respondent said "no idea / didn't answer" → `null`.
5. **Validate Van Westendorp Monotonicity:** Verify `too_cheap <= bargain <= expensive <= too_expensive` (ignoring `null` if skipped). If non-monotonic or respondent said "$0 only", record `vw_monotonic: false` or `$0` explicitly—never edit their numbers to make them fit.
6. **Use Controlled Objection Tags (No Verbatim Quotes):** Select from the schema's controlled `key_objections` enum (e.g., `host_agent_trust_gap`, `approval_ceremony_friction`, `oss_zero_dollar_floor`, `soc2_required`, `setup_complexity`, `subscription_fatigue`, `incumbent_bundle_sufficient`, `vendor_longevity_concern`, `pricing_too_high`, `no_multi_host_pain`, `single_provider_only`) rather than pasting distinctive verbatim quotes.
7. **Populate & Check Template:** Add the coded object to a private copy of [anonymised-data-entry-template.json](anonymised-data-entry-template.json), run the redaction checklist in Section 4.3, and deliver only the anonymised JSON for W3/W4 validation and scoring against [evaluation-scorecard.md](evaluation-scorecard.md).
