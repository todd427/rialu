# RIALU-C002 — Market and Customer Discovery Report

**Brief:** [briefs/RIALU-C002.md](../../../briefs/RIALU-C002.md) — Market and customer discovery
**Programme Charter:** [docs/commercial/README.md](../../../docs/commercial/README.md)
**PRD Reference:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Date:** 2026-12-24
**Registration Branch / Commit:** `origin/commercial/readiness` @ `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb` (registered `2026-12-23`)
**Execution Branch:** `commercial/c002`
**Independence Check:** Executed completely independently of `RIALU-C001` (zero C001 files read or assumed; reconciliation with C001 remains a mandatory gate before `RIALU-C003`).
**Brief Engineering Verdict:** `PASS_ENGINEERING`
**Demand Validation Status:** `PENDING` *(requires owner approval to run live customer interviews; zero prospects contacted)*
**Owner Review Status:** `PENDING`

> **Epistemic Hygiene Notice:** Every claim in this report pack distinguishes verifiable external facts (`[EVIDENCE]`), transparent calculations from sourced data (`[DERIVED]`), unvalidated commercial assumptions (`[HYPOTHESIS]`), and unresolved cross-brief/interview unknowns (`[UNKNOWN]`). No market demand, commercial rights, security readiness, or launch commitment is assumed.

---

## 1. Executive Summary

### 1.1 Key Findings (`[EVIDENCE]` vs. `[HYPOTHESIS]`)
1. **Verified structural tailwinds exist in late 2026 `[EVIDENCE]`:**
   - Multi-model development is now mainstream: **75%** of developers use 2–5 distinct AI products weekly (`SRC-23`, Oct 2026), and **61%** of Copilot users who manually choose models use more than one model (`SRC-22`, Oct 2026).
   - Agent volume is outpacing governance: **>40%** of GitHub PRs in September 2026 (~110M/month) began with an AI agent draft, up from 17% in March 2026 (`SRC-22`), while **30%** of developers report little/no trust in AI code accuracy (`SRC-24`, DORA 2025) and **93%** say source attribution matters for trust (`SRC-23`).
   - Interoperability is neutral while independent tools are consolidating: **MCP** transitioned into the Linux Foundation's Agentic AI Foundation (`SRC-25`, Dec 2025). Meanwhile, **Cursor** was acquired by SpaceX (Aug 2026) and rebranded to **Grok Build** (`2026-11-30`, `SRC-04`), **Conductor** joined **Meta** (`SRC-09`), and **Vibe Kanban** shut down its $30/user/mo commercial cloud (`SRC-10`).
   - Regulatory and security pressure is rising: EU AI Act general provisions & Article 50 transparency obligations took effect `2026-08-02` (`SRC-26`), alongside OWASP Top 10 for Agentic Applications highlighting excessive agency and memory poisoning (`SRC-27`).
2. **Severe commercial headwinds exist simultaneously `[EVIDENCE]` / `[DERIVED]`:**
   - **Solo WTP compression & subscription fatigue:** Developers already pay **$40–$239/mo** for model subscriptions (`SRC-01`..`SRC-04`). Standalone solo agent wrappers face a **$0 OSS floor** (`OpenHands`, `ClearML`, `MLflow`, `SkyPilot`, `Langfuse`, `LiteLLM`, `Linear Free` with MCP, `Tailscale Personal` up to 6 users), and Vibe Kanban's paid cloud closure (`SRC-10`) is a direct commercial warning.
   - **Unit-economics reality `[DERIVED]`:** Monetizing solo developers alone at $15/mo requires ~667 paying accounts for $10k MRR—creating unsustainable support load for a small team. Commercial viability plausibly depends on **small hybrid AI research/engineering teams (2–15 staff, Segment S2)** paying **$125–$200/mo per team** (or **$1,500–$3,000/yr** self-hosted), undercutting OpenHands Teams ($500/mo, `SRC-06`) and Warp Scale ($250/mo+, `SRC-07`), optionally fed by an open-core solo wedge (`[HYPOTHESIS]`).
   - **Adoption friction `[HYPOTHESIS]`:** Installing a privileged host agent from a small new vendor (B3) and introducing decoupled human approvals (B2) may encounter significant resistance unless agent code is open/inspectable and approvals apply selectively to consequential actions.
3. **Unvalidated `docs/commercial/README.md` hypotheses remain unvalidated:**
   - Neither pricing viability nor the 8–12 week private beta estimate is validated yet. Both require (a) owner-approved customer interviews using [interview-protocol.md](interview-protocol.md) and (b) reconciliation with `RIALU-C001` before `RIALU-C003` may begin.

---

## 2. Gate-by-Gate Assessment

| Gate | Verdict | Deliverable | Evidence Summary |
| --- | --- | --- | --- |
| **G0 — Sourced competitor matrix** | **PASS** | [competitor-matrix.md](competitor-matrix.md) | 15 competitors/alternatives across 4 categories compared on workflow, vendor independence, execution governance, local GPU fleet support, published pricing (`2026-12-24`), deployment, and gaps, backed by 27 dated sources in [evidence-manifest.md](evidence-manifest.md). |
| **G1 — Segment hypotheses** | **PASS** | [segment-hypotheses.md](segment-hypotheses.md) | Formalized S1 (`S1a` multi-host power builders vs. `S1b` single-laptop control), S2 (`S2a` small hybrid AI eng teams vs. `S2b` labs/consultancies), explicit S3 exclusions, 4 evidenced opportunities, 6 structural barriers, transparent bottom-up sizing bounds, and 6 falsifiable hypotheses (`H-S1`..`H-S6`). |
| **G2 — Interview protocol** | **PASS** | [interview-protocol.md](interview-protocol.md) | Ready-to-execute Mom-Test 45-min interview guide, stratified 18–24 interview sample plan, 6-question screener, outreach templates, GDPR consent script, private-storage hygiene rule, and L0–L4 behavioral evidence rubric. **Zero prospects contacted.** |
| **G3 — Pricing and demand assumptions** | **PASS** | [pricing-and-go-no-go.md](pricing-and-go-no-go.md) (Part I) | Quantified solo and 5-person team alternatives (cash outlay vs. imputed glue hours), 3 candidate packaging models, 5 falsifiable pricing/timeline hypotheses (`H-P1`..`H-P5`), and transparent break-even/support sensitivity analysis. Demand validation explicitly marked `PENDING`. |
| **G4 — Explicit go/no-go criteria** | **PASS** | [pricing-and-go-no-go.md](pricing-and-go-no-go.md) (Part II) | 5-dimension quantitative Go / Pivot / No-Go gate matrix (D1–D5) plus 4 mandatory kill-switches (including C001 reconciliation and internal v2 protection). |

---

## 3. Baseline Verification, Tooling & Execution Hygiene

- **Registration Commit Verified:** `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb` (`Register parallel commercial readiness programme C001-C005`, `2026-12-23T08:40:37Z`), verified directly via `git show --stat 1b316f6`.
- **Branch & Worktree Isolation:** Isolated worktree on `commercial/c002`, starting clean at `1b316f6`. CPU-only, no live production endpoints touched, no external customer outreach performed, no concurrent worktrees modified.
- **Tool Versions Recorded:**
  - `git`: `2.43.0`
  - `python3`: `3.12.3`
- **Test Baseline Recorded Honestly:**
  - Ran `RIALU_TEST=1 python3 -m pytest tests/ -q` inside standard sandbox: failed immediately with `/usr/bin/python3: No module named pytest` (unavailable dependency in sandboxed system Python).
  - Because `RIALU-C002` is a pure market-discovery and documentation brief modifying **zero application, schema, router, agent, or test code**, no application regression surface was altered.
- **Changed Files (Allowed Paths Only):**
  - `reports/commercial/RIALU-C002/report.md` (new)
  - `reports/commercial/RIALU-C002/competitor-matrix.md` (new)
  - `reports/commercial/RIALU-C002/segment-hypotheses.md` (new)
  - `reports/commercial/RIALU-C002/interview-protocol.md` (new)
  - `reports/commercial/RIALU-C002/pricing-and-go-no-go.md` (new)
  - `reports/commercial/RIALU-C002/evidence-manifest.md` (new)
  - `briefs/RIALU-C002.md` (updated status line per repository brief closing rule; engineering deliverables G0–G4 complete, owner review & demand validation pending)
- **Preserved Untouched:** `docs/rialu-prd-v2.md`, `docs/commercial/README.md`, `briefs/RIALU-C001.md`, `briefs/RIALU-C003.md`–`RIALU-C005.md`, `briefs/RIALU-000.md`–`RIALU-010.md`, and all application/deployment/test files.
- **Public-Repository Disclosure Check:** Audited all new/edited files prior to commit. Contains zero live credentials, zero personal emails/domains, zero internal fleet host names or network topology, zero real prospect/customer data, and zero exploit/security findings.
- **Rollback Procedure:** Purely additive documentation + 1-line brief status change on branch `commercial/c002`. Full rollback is a single `git revert <commit-sha>` or deleting branch `commercial/c002` without affecting `main`, `dev/v2.0`, `commercial/readiness`, or `commercial/c001`.

---

## 4. Limitations

1. **Demand Is Unvalidated:** Desk research cannot prove willingness-to-pay or behavioral switching. All demand, WTP, and segment size statements remain `[HYPOTHESIS]` until the owner authorizes and completes the G2 interview protocol.
2. **High Vendor Pricing Volatility:** Major AI vendors changed tiers, credit models, and ownership multiple times in 2025–2026 (`SRC-01`..`SRC-05`). Competitor pricing must be re-verified before `RIALU-C003`.
3. **No C001 Coupling:** Per brief constraints, C002 did not inspect C001's IP/licensing/security readiness results. Technical buildability, open-core licensing legality, and multi-tenant isolation cost remain `[UNKNOWN]` until C001 reconciliation.
4. **English-Language / Western Market Skew:** Primary pricing and survey benchmarks skew toward USD/EUR English-speaking developer markets; non-Western regional pricing elasticity was not studied.
5. **No Live Pytest Execution in Sandbox:** Sandboxed system Python lacks `pytest`; acceptable only because zero code or configuration files were modified.

---

## 5. Decisions Required from Owner

Before any outreach or downstream brief (`RIALU-C003`) is authorized, the owner must decide:

1. **Brief Acceptance (`RIALU-C002`):** Accept, request revisions to, or reject this discovery-prep package (`PENDING` -> `ACCEPTED` / `REVISION_REQUESTED`).
2. **Customer Outreach Authorization:** Explicitly approve (or decline) executing [interview-protocol.md](interview-protocol.md) with 18–24 prospective users, and choose:
   - Recruitment channels (warm network first vs. community posts)
   - Incentive policy (Option A: €0 / findings share vs. Option B: €40–€60 honorarium, capped at €800–€1,200)
   - Private storage location outside Git for raw notes/transcripts
3. **Strategic Positioning Preference (To Inform Interview Framing):** Confirm whether the owner is open to an **open-core self-hosted model** (Option 1 in [pricing-and-go-no-go.md](pricing-and-go-no-go.md)), or strictly prefers closed-source commercial licensing (which materially affects `H-P1` and `B3`).
4. **C001 + C002 Reconciliation Gate:** Confirm that `RIALU-C003` remains **held** until *both* `RIALU-C001` is owner-accepted *and* post-interview Go/No-Go evaluation (G4) passes (or receives an explicit written owner waiver).

---

## 6. Recommended Next Step

1. **Owner reviews and accepts `RIALU-C002` deliverables** (and separately reviews `RIALU-C001`).
2. **If owner wishes to validate commercial demand:** Grant explicit written authorization to execute Wave 1 of [interview-protocol.md](interview-protocol.md) (12 initial interviews across `S2a`, `S2b`, `S1a`, and `S1b` control), storing raw notes strictly in private owner storage, then publish an anonymized post-interview Go/No-Go scorecard against G4 (`D1`–`D5`).
3. **Reconcile `RIALU-C001` + post-interview `RIALU-C002`:** Only if all five G4 dimensions clear **GO** (or an explicit **PIVOT/NARROW** scope is approved with zero kill-switches triggered) should the owner unlock `RIALU-C003`. Otherwise, **NO-GO** commercialization cleanly and preserve Rialú as a high-value internal v2 platform (or community open-source tool without commercial SaaS overhead).
