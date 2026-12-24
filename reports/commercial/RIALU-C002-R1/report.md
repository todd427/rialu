# RIALU-C002-R1 — Customer Demand Validation Report (Preparation Package — Stopped at Owner-Input Gate)

**Brief:** [briefs/RIALU-C002-R1.md](../../../briefs/RIALU-C002-R1.md) — Customer demand validation (owner-led)
**Programme Charter:** [docs/commercial/README.md](../../../docs/commercial/README.md)
**PRD Contract:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Date:** 2026-12-24
**Registration Commit:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)
**Pinned C002 Prerequisite Commit:** `aac61503db20f7e567ff75ca33ba49f17ff904de` (`origin/commercial/c002`)
**Execution Branch:** `commercial/c002-r1`
**Brief Status (in `briefs/RIALU-C002-R1.md`):** `in-progress` *(intentionally NOT marked `done`)*
**Brief Verdict (Current Stage):** `BLOCKED` *(W0–W1 preparation package complete; stopped at Owner-Input Gate G1 and Live Interview Quota Gate G2)*
**Demand Validation Status:** `PENDING` *(0 prospects contacted; 0 interviews conducted; €0 spent; 0 simulated responses counted)*
**Provisional Commercial Recommendation:** `HOLD` *(awaiting live owner-led interview evidence and downstream `D5` reconciliation in `RIALU-C002-R2`)*
**Owner Review Status:** `PENDING`

> **Epistemic & Governance Notice:** Preparation is **not** demand validation. Per `briefs/RIALU-C002-R1.md`, this run completes Work Packages **W0** (protocol, source, rubric, quota, and threshold freeze) and **W1** (owner-ready recruitment, interview, consent, coding, data-entry template, and single-page scorecard pack), then stops cleanly at the **Owner-Input Gate (G1)**. Zero prospects were contacted, zero funds were spent, and zero synthetic or simulated responses were counted as interviews. `RIALU-C002-R2` and `RIALU-C003` remain strictly parked.

---

## 1. Executive Summary & Exact Counts

| Metric | Observed Count (`2026-12-24`) | Target / Requirement | Status |
| --- | --- | --- | --- |
| Prospects contacted | **0** | Owner-led after G1 sign-off | Held at G1 |
| Funds / incentives spent | **€0** | Requires separate owner approval | Held at G1 |
| Planned completed interviews | **0 / 18–24** | 18–24 planned (Wave 1 pause at 12) | Pending W2 |
| Minimum eligible interviews (`S2a`+`S2b`+`S1a`) | **0 / 16** | ≥16 eligible required for G2 | Blocked at G2 |
| Eligible `S2a`/`S2b` (small hybrid AI teams & labs) | **0 / 10** | ≥10 required (`6–8 S2a`, `4–6 S2b` planned) | Blocked at G2 |
| Eligible `S1a` (multi-host independent builders) | **0 / 6** | ≥6 required (`6–7 S1a` planned) | Blocked at G2 |
| Additional `S1b` control interviews | **0** | 2–3 optional *(additional only; never substitutes for quotas)* | Pending W2 |
| Anonymised coded rows validated (W3) | **0** | Consent-verified opaque `R1-NNN` rows | Not run |
| Simulated / synthetic rows counted as interviews | **0** | Strictly prohibited | Compliant |

### What Was Delivered in This Preparation Package
1. **W0 Frozen Validation Protocol ([protocol-freeze.md](protocol-freeze.md)):** Pins registration commit `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` and owner-accepted C002 evidence `aac61503db20f7e567ff75ca33ba49f17ff904de` (with exact Git blob SHAs), aligns discovery to the `2026-12-24` Owner Decision Record (local-first single-org wedge for small hybrid teams/labs; solo secondary; comparing self-hosting vs. hosted UI/private execution without premature price or open-core licence commitment; one Rialú interface; WCAG 2.2 AAA preserved), and locks quotas, `L0`–`L4` evidence rubric, `H-S1`..`H-S6`/`H-P1`..`H-P5`/`H-D1`, `D1`–`D5` thresholds (with `D5` formally pending `C001-A`/`C001-B` + `C002-R2`), and kill-switches `KS-1`–`KS-4`.
2. **W1 Owner-Ready Recruitment, Interview, Consent & Coding Pack ([owner-interview-pack.md](owner-interview-pack.md)):** Includes the 5-point G1 Owner Pre-Launch Sign-Off Checklist, 7-question pre-interview screener with deterministic segment assignment, 3 draft outreach messages (clearly stamped DRAFT; separate owner determination required for public posting or third-party outreach), GDPR-aware written privacy/retention notice + verbatim call-start verbal consent script (no automatic recording/import; 30-day local audio deletion), two-zone privacy & redaction protocol, neutral 45-minute Mom-Test interview guide, and post-interview coding instructions.
3. **Strict Anonymised Schema & Blank Template ([anonymised-scorecard-schema.json](anonymised-scorecard-schema.json), [anonymised-data-entry-template.json](anonymised-data-entry-template.json)):** Draft 2020-12 JSON Schema enforcing `additionalProperties: false`, opaque IDs (`^R1-[0-9]{3}$`), `consent_verified: true`, controlled objection vocabularies (zero free-text PII or verbatim quotes), explicit `null` (`unknown`) vs. `0`, separation of observed data vs. frozen thresholds vs. derived metrics, and an `is_synthetic_fixture` safeguard.
4. **Single-Page Evaluation Scorecard ([evaluation-scorecard.md](evaluation-scorecard.md)):** Ready-to-use scorecard initialised at `0 / 16` eligible interviews, tracking Wave 1 and final quotas, recruitment bias/refusals, `D1`–`D5`, `KS-1`–`KS-4`, and `HOLD` provisional status.
5. **Pinned Evidence Manifest ([evidence-manifest.md](evidence-manifest.md)):** Records exact commit and blob SHAs, verifies same-day freshness (`2026-12-24`) of C002's 27 external sources, and documents zero primary customer records or PII in Git.

---

## 2. Gate-by-Gate Assessment

| Gate | Status | Evidence / Blocker | Next Action |
| --- | --- | --- | --- |
| **G0 — Protocol, source & threshold freeze** | **PASS** | [protocol-freeze.md](protocol-freeze.md) and [evidence-manifest.md](evidence-manifest.md) pin `d54e9f3` and `aac6150`, freeze `18–24` plan / `≥16` eligible (`≥10 S2`, `≥6 S1a`), `L0`–`L4`, `D1`–`D5`, and `KS-1`–`KS-4` prior to any interviews. | None (frozen `v1.0-frozen`). |
| **G1 — Owner-approved private custody, recruitment, consent & incentive decisions** | **BLOCKED** | Owner-ready pack prepared in [owner-interview-pack.md](owner-interview-pack.md); awaiting owner confirmation of private custody location, consent/retention wording, recruitment channels/public-post rules, and incentive policy/budget cap. | Owner completes Section 1 G1 Checklist in private storage before any outreach. |
| **G2 — Minimum interview quotas satisfied with real, consented evidence** | **BLOCKED** | `0 / 16` eligible (`0 / 10 S2a/S2b`, `0 / 6 S1a`, `0 S1b` controls). No autonomous outreach or fabrication permitted. | Owner executes Wave 1 (12 interviews), runs interim check, then completes Wave 2 to ≥16 eligible (`18–24` planned). |
| **G3 — Reliable coded/aggregate D1–D4 assessment with adverse evidence & missingness** | **NOT_RUN** | Schema ([anonymised-scorecard-schema.json](anonymised-scorecard-schema.json)) and blank template ([anonymised-data-entry-template.json](anonymised-data-entry-template.json)) verified structurally; awaiting owner-redacted anonymised dataset. | Owner delivers consent-verified anonymised JSON (W3) for schema/missingness/quota validation. |
| **G4 — Provisional demand verdict with all original kill-switches considered (`D5` pending)** | **NOT_RUN** | Single-page scorecard ([evaluation-scorecard.md](evaluation-scorecard.md)) ready; currently `HOLD`. | Evaluate `D1`–`D4` and `KS-1`–`KS-4` after G2/G3; hand off to `RIALU-C002-R2` without authorising `C003`. |

---

## 3. Baseline Verification, Tooling & Validation Commands

- **Upstream Verification:**
  - Verified `origin/commercial/readiness` tip = `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`Record C001 and C002 owner acceptance and preserve commercial release gates`, `2026-12-24`).
  - Verified `origin/commercial/c002` tip = `aac61503db20f7e567ff75ca33ba49f17ff904de` (`docs(commercial): deliver RIALU-C002 market and customer discovery report`, `2026-12-24`) and pinned all 7 blob SHAs.
- **Worktree & Branch Isolation:** Isolated CPU-only worktree created from `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` on execution branch `commercial/c002-r1`. Zero existing worktrees, live production services, or running experiments touched.
- **Tool Versions Recorded:**
  - `git`: `2.43.0`
  - `python3`: `3.12.3` (`jsonschema`: `4.10.3`)
  - `jq`: installed (`/usr/bin/jq`)
- **Application Test Baseline Recorded Honestly:**
  - Ran `RIALU_TEST=1 python3 -m pytest tests/ -q` → failed with `/usr/bin/python3: No module named pytest` (unavailable dependency in system Python, matching the baseline recorded in C002).
  - Because `RIALU-C002-R1` preparation modifies **zero application, schema, router, agent, or test code**, no application regression surface was altered.
- **Deliverable Validation Checks (Run Prior to Commit):**
  - Validated JSON syntax of `anonymised-scorecard-schema.json` and `anonymised-data-entry-template.json` via `jq` and `python3`.
  - Validated `anonymised-scorecard-schema.json` as a valid Draft 2020-12 meta-schema and validated `anonymised-data-entry-template.json` against it using `jsonschema` `4.10.3` (`Draft202012Validator`), plus ran offline in-memory positive and negative tests verifying that opaque coded rows pass while forbidden PII fields (`email`, `transcript`, non-opaque `row_id`, `consent_verified: false`) are rejected (`additionalProperties: false`). No synthetic fixtures were committed.
  - Verified all relative Markdown links across `reports/commercial/RIALU-C002-R1/*.md` resolve cleanly.
  - Audited all new/changed files for public-repository safety: zero live credentials, zero personal emails/domains, zero internal fleet host names or network topology, zero real prospect PII, and zero exploit/security findings.

### Changed Files (Allowed Paths Only)
- `briefs/RIALU-C002-R1.md` (updated `**Status:** ready` → `**Status:** in-progress`; brief intentionally NOT marked `done`)
- `reports/commercial/RIALU-C002-R1/protocol-freeze.md` (new)
- `reports/commercial/RIALU-C002-R1/owner-interview-pack.md` (new)
- `reports/commercial/RIALU-C002-R1/anonymised-scorecard-schema.json` (new)
- `reports/commercial/RIALU-C002-R1/anonymised-data-entry-template.json` (new)
- `reports/commercial/RIALU-C002-R1/evaluation-scorecard.md` (new)
- `reports/commercial/RIALU-C002-R1/evidence-manifest.md` (new)
- `reports/commercial/RIALU-C002-R1/report.md` (new)

**Preserved Untouched:** `docs/rialu-prd-v2.md`, `docs/commercial/README.md`, `briefs/RIALU-C001*.md`, `briefs/RIALU-C002.md`, `briefs/RIALU-C002-R2.md`, `briefs/RIALU-C003.md`–`RIALU-C005.md`, `briefs/RIALU-000.md`–`RIALU-010.md`, and all application/deployment/test files.

---

## 4. Limitations & Risks

1. **Zero Primary Demand Evidence Yet:** This commit delivers preparation and governance controls only. Market demand, willingness-to-pay, deployment preference, and open-core reception remain completely unvalidated `[HYPOTHESIS]` until real interviews complete.
2. **Recruitment & Politeness Bias Risk:** Wave 1 relies partly on owner warm contacts; enforcing the ≤40% warm-network cap, deliberate inclusion of 2–4 satisfied OSS users, and strict `L0` discounting is essential to prevent false-positive `GO` signals.
3. **Time-Sensitive Competitor Pricing:** C002 pricing anchors were retrieved `2026-12-24` (same day as this freeze); if fieldwork spans >30 days, high-volatility tiers (`SRC-01`..`SRC-05`, `SRC-07`) must be re-verified before `RIALU-C002-R2`.
4. **D5 Upstream Dependency:** Technical, legal/IP (`RIALU-C001-A`), security/QA (`RIALU-C001-B`), and WCAG 2.2 AAA effort feasibility remain outside C002-R1 scope and are formally gated in `RIALU-C002-R2`.
5. **No Live Pytest Execution:** System Python lacks `pytest`; acceptable only because zero code or runtime configuration files were touched.

---

## 5. Rollback Procedure

All changes on `commercial/c002-r1` are purely additive documentation/JSON files plus a 1-line brief status transition (`ready` → `in-progress`). Complete rollback is a single `git revert <commit-sha>` or deleting branch `commercial/c002-r1`, with zero impact on `main`, `dev/v2.0`, `commercial/readiness`, `commercial/c001*`, or `commercial/c002`.

---

## 6. Owner Decisions Required & Next Actions (Owner-Input Gate)

To unlock **G1** and begin **W2** owner-led fieldwork:
1. **Review & Sign Off G1 Checklist** ([owner-interview-pack.md](owner-interview-pack.md#1-owner-pre-launch-sign-off-checklist-gate-g1)) in private storage:
   - Confirm encrypted private storage location outside Git, Mnemos, and AI context.
   - Approve/personalise the consent/privacy notice and outreach drafts (inserting legal/contact details privately).
   - Decide recruitment channel permissions (Wave 1 warm network vs. separate explicit approval for public community posts or cold OSS outreach).
   - Decide incentive policy (Option A: €0 cash vs. Option B: capped honorarium with explicit spend limit).
2. **Run Wave 1 (First 12 Interviews):** Use the deterministic screener and neutral 45-minute Mom-Test guide; record raw notes privately and code anonymised rows into a private copy of [anonymised-data-entry-template.json](anonymised-data-entry-template.json) within 24 hours of each call.
3. **Pause for Wave 1 Quality Check, Then Complete Wave 2:** Reach **18–24 completed interviews** with **≥16 eligible** (`≥10 S2a/S2b` + `≥6 S1a`; `S1b` controls additional only).
4. **Deliver Anonymised Coded JSON for W3/W4:** Run the Section 4.3 redaction checklist, confirm zero PII/transcripts/quotes/topology, and provide the anonymised JSON so AGY can validate quotas/missingness, score `D1`–`D4` and `KS-1`–`KS-4`, and prepare the `C002-R2` handoff (publishing aggregate outputs only after explicit owner disclosure approval).
