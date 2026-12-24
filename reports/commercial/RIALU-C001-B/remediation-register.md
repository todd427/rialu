# RIALU-C001-B — Prioritised Local-First Remediation Backlog, Private Hygiene Checklist & WCAG 2.2 AAA Retention Plan

**Brief:** [briefs/RIALU-C001-B.md](../../../briefs/RIALU-C001-B.md)
**Gates:** G4 — Owner/Private Hygiene Checklist and Remediation Backlog; G5 — Scope and WCAG 2.2 AAA Retention
**Date:** 2026-12-24
**Registration Commit:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)
**C001 Baseline Verified:** `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (`origin/commercial/c001`)

> **No Release Readiness Claim:** This register is a **remediation and engineering planning specification** for the provisional local-first, single-organisation self-hosted scope (`docs/commercial/README.md`). It does **not** certify security readiness, commercial rights, or schedule feasibility.

---

## 1. Evidence Classification Legend

Every remediation item explicitly separates current evidence maturity:
- **`EXISTING_PROD`** — Verified in production source code and passing offline tests on `commercial/c001-b`.
- **`PROTOTYPE_MODEL_ONLY`** — Verified only in offline contract simulation (`dev/v2.0-rialu-000`, `tests/commercial/test_c001b_authority_boundaries.py`); **not** implemented in production code.
- **`FUTURE_WORK`** — Not implemented; requires scoped brief assignment and owner approval before execution.

---

## 2. Prioritised Local-First Single-Organisation Remediation Backlog

| ID | Priority | Work Item (Scoped to Local-First Single-Org MVP) | C001 Ref (Opaque) | Active Track Ownership & Non-Overlap | Prerequisites | Evidence Status Today | Proposed Automated & Manual Tests | Effort Range (1 Eng) | Independent Review Required? |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |
| **REM-01** | **P0 (Blocker)** | **Baseline QA Hygiene (Completed Test-Only Repairs):** Remove orphaned `test_cc_wrapper.py` (for retired `agent/cc_wrapper.py`), make `test_usage.py` / `test_export.py` date fixtures UTC-deterministic without weakening assertions, and add stale-window exclusion guard. | C001 G0 | **Completed on `commercial/c001-b`** (test-only; merge requires owner review) | None | **`EXISTING_PROD` (on branch)** | Full unfiltered `RIALU_TEST=1 pytest tests/ -q` passing with 0 collection errors and 0 failures | **Done** *(0.25 wk spent)* | Owner PR review |
| **REM-02** | **P0 (Blocker)** | **Split Timire Proposal vs Execution-Release Authority:** Remove `release_job` from untrusted AI-facing MCP surface; require an independent signed single-use owner approval grant and atomic claim recheck before launch. *(Requires separate assignment in Timire repo.)* | `SEC-PRIV-02` | **Timire track + `RIALU-008` (P06)** — do not duplicate in commercial repo | Owner acceptance of `RIALU-000-R1` (`41656eb`) & separate Timire repo assignment | **`PROTOTYPE_MODEL_ONLY`** | Negative MCP test (assistant cannot release), atomic concurrent claim race test (100+ rounds), pre-launch revocation test | **1.5 – 2.5 wks** | External/peer security review |
| **REM-03** | **P0 (Blocker)** | **Eliminate Direct Execution Authority from Hosted/Viewing Plane:** Strip interactive shell, keystroke injection, PID kill, and remote action execution from `view_plane` routes; route all consequential actions through the independent `private_control` verifier + per-device Ed25519/mTLS auth. | `SEC-PRIV-01` | **`RIALU-000` / `RIALU-000-R1` / `RIALU-008` (P07/P08)** | `RIALU-000-R1` acceptance + `REM-02` | **`PROTOTYPE_MODEL_ONLY`** | Compromised-view-plane negative suite (0 actions permitted), private-only time-bounded terminal grant test | **2.5 – 4.0 wks** | External/peer security review |
| **REM-04** | **P0 (Blocker)** | **Per-Device & Per-Worker Scoped Identity + Replay Protection:** Replace shared fleet symmetric key with per-device Ed25519 enrolment/revocation and per-worker least-privilege scoped credentials (`heartbeat` vs `execute`) with replay bounds and freshness ceilings. | `SEC-PRIV-06` | **`RIALU-005` / `RIALU-008` (P04/P07/P08)** | `REM-03` | **`PROTOTYPE_MODEL_ONLY`** | Unenrolled key denial, revoked device denial, cross-worker impersonation denial, read-only scope denial, replay across restart | **2.0 – 3.0 wks** | External/peer security review |
| **REM-05** | **P0 (Blocker)** | **Fail-Closed Auth Hardening & RFC 8707 OAuth Resource Validation:** Enable `validate_token_resource=True` in `foxxe-mcp` OAuth settings (fixing live pytest `DeprecationWarning`), remove long-lived static bearer bypasses and debug routes, move WS auth off query strings, enforce constant-time checks and fail-closed defaults. | `SEC-PRIV-05`, `SEC-PRIV-08` | **Rialú core + `foxxe-mcp` (distinct repo assignment for library pin if needed)** | Owner approval | **`FUTURE_WORK`** *(current origin guard `EXISTING_PROD`)* | Wrong-resource audience token rejection test, missing-config fail-closed startup test, no-token-in-URL WS upgrade test | **1.0 – 2.0 wks** | Peer security review |
| **REM-06** | **P1 (High)** | **Unified Accessible Browser UI — WCAG 2.2 AAA & All 5 Palettes:** Refactor 2,170-line `static/index.html` (currently `0` `aria-*` attrs, `0` `role=` attrs, 4 themes, external Chart.js CDN) into semantic accessible views covering Dark, Light, Paper, Contrast, and System palettes; bundle all JS/CSS/font assets locally; build keyboard-only workflows, focus restoration, 7:1/4.5:1/3:1 contrast, 44×44 CSS px targets, 320px reflow, reduced motion, and text alternatives for graphs. | P09 (`RIALU-006`) | **`RIALU-006` (P09)** — single Rialú UI; no Faire commercial product | `RIALU-001`–`005` or scoped commercial UI brief (`C003`) | **`FUTURE_WORK`** | Automated `axe-core`/Playwright checks across all 5 palettes + **mandatory manual keyboard, screen-reader, and cognitive review** | **5.0 – 7.0 wks** *(see §4 breakdown)* | Independent accessibility & manual AT review |
| **REM-07** | **P1 (High)** | **Single-Org Audit Receipts, Backup & Proved Restore:** Persist hash-chained tamper-evident decision/execution receipts with secret-redaction allowlists; implement automated SQLite WAL online backup, integrity check, and periodic restore drill CLI + runbook. | `SEC-PRIV-12`, P10 | **Rialú core (`RIALU-007` / `RIALU-010`)** | `REM-03` | **`PROTOTYPE_MODEL_ONLY`** | Automated backup/corrupt/restore test proving receipt chain integrity & post-restore replay denial | **1.0 – 1.5 wks** | Peer review |
| **REM-08** | **P1 (High)** | **Egress (SSRF) Validation, Agent Path Containment & Agent Event Test Coverage:** Enforce strict URL/egress allowlists on proxy endpoints, confine worker agent repo/filesystem operations to configured root allowlists, and add dedicated `routers/agents.py` signature/auth tests (confirming coverage after removing orphaned `test_cc_wrapper.py`). | `SEC-PRIV-10` | **Rialú core + `rialu-agent`** | None | **`FUTURE_WORK`** | Private-IP/metadata SSRF denial tests, path-traversal denial tests, invalid/missing HMAC signature tests on `/api/agents/events` | **1.0 – 1.5 wks** | Peer security review |
| **REM-09** | **P1 (High)** | **Self-Hosted Installation, Update, Rollback & Private Network Recovery (Design + Packaging):** Clean-room local-first installer (Docker Compose / systemd / binary bundle without hardcoded single-owner domain/proxy defaults), versioned reversible schema migration dry-run, rollback procedure, and private overlay recovery runbook (see §5). | `SEC-PRIV-11`, P11 | **Commercial packaging (`C004` / `C005`) + `RIALU-008` / `RIALU-009`** | `C001-A` license/distribution clearance + `C002-R2` GO | **`FUTURE_WORK`** | Clean-room fresh install smoke test, upgrade + rollback dry-run test, simulated outage/reconnect recovery drill | **2.0 – 3.0 wks** | Peer ops review |
| **REM-10** | **P2 (Conditional)** | **Scoped Local / BYO Git & Memory Adapter Security Gate:** Only if BYO local Git (`git-mcp`) or local memory (`mnemos`) is enabled in beta: complete `GIT-MCP-001` credential/cache isolation (`SEC-PRIV-07`), and enforce strict rights/copyleft clearance (`IP-PRIV-02`/`IP-PRIV-05`) before any memory adapter integration. | `SEC-PRIV-07`, `IP-PRIV-02` | **`git-mcp` / `mnemos` (separate repo assignments)** | `C001-A` rights clearance + `C002-R1` demand evidence | **`FUTURE_WORK`** | Adapter isolation, quota eviction, and zero-cross-project leakage tests | **2.0 – 4.0 wks** *(if included)* | Legal + security review |
| **REM-11** | **Deferred** | **Multi-Tenant SaaS Isolation & Legacy Desktop Shell:** Multi-tenant Postgres/OIDC/RBAC (`SEC-PRIV-04`) deferred to `C004` only if customer discovery demands hosted SaaS; Faire desktop shell (`SEC-PRIV-03`, `IP-PRIV-01`) **excluded** from initial commercial scope per owner direction. | `SEC-PRIV-03`, `SEC-PRIV-04` | **Deferred (`C004` / retired Faire)** | `C002-R2` GO + explicit owner scope change | **`FUTURE_WORK` (Out of initial scope)** | Multi-tenant isolation pentest / Cargo SPDX scan if ever re-scoped | **Deferred** *(+6–10 wks if re-scoped)* | External pentest before GA |

### Revised Local-First Single-Org Engineering Effort Summary (Preserving WCAG 2.2 AAA)
- **Core Security & QA Closure (`REM-02`–`REM-05`, `REM-07`, `REM-08`):** `9.0 – 14.5 engineer-weeks`
- **Unified WCAG 2.2 AAA Web UI + 5 Palettes (`REM-06`):** `5.0 – 7.0 engineer-weeks`
- **Self-Hosted Packaging, Update/Rollback & Recovery (`REM-09`):** `2.0 – 3.0 engineer-weeks`
- **Total Scoped Local-First Single-Org Beta (with WCAG 2.2 AAA, excluding hosted multi-tenant SaaS, hosted Mnemos, desktop shell, and optional `REM-10`):** **`16.0 – 24.5 engineer-weeks`** (1 engineer; ~10–15 calendar weeks with 2 parallel engineers on backend security + AAA frontend).
- **Schedule Reality Check (`docs/commercial/README.md`):** Preserving **WCAG 2.2 AAA + all 5 palettes** (per owner direction `2026-12-24`) adds **+2.0–3.0 engineer-weeks** over C001's AA-only Option A estimate (`9–14 wks`), and adding self-hosted clean-room packaging (`REM-09`) plus full `REM-05`/`REM-08` hardening pushes a single-engineer local-first beta to **`16.0 – 24.5 weeks`**, **exceeding the unvalidated 8–12 week beta hypothesis** unless staffed with 2 parallel engineers or phased with an explicit owner-approved milestone sequence (without silently downgrading AAA).

---

## 3. Owner-Operated Private Hygiene Checklist (Opaque IDs Only)

Per `RIALU-C001-B` W3 and G4, **no live credentials, operational accounts, or private finding contents were accessed, rotated, or verified by this engineering run**. Actual credential hygiene remains strictly under independent owner execution and private custody outside Git:

| Opaque Checklist ID | Corresponding C001 Opaque Ref | Scope (Generic Description Only) | Custody Location | Verification Status |
| --- | --- | --- | --- | --- |
| **`PRIV-HYG-01`** | `SEC-PRIV-09` | Owner-managed operational credential & token rotation follow-up | Owner-controlled private ledger outside Git | **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** |
| **`PRIV-HYG-02`** | `SEC-PRIV-06`, `SEC-PRIV-09` | Fleet agent shared-secret retirement plan prior to per-device key cutover | Owner-controlled private ledger outside Git | **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** |
| **`PRIV-HYG-03`** | `SEC-PRIV-08` | Inventory and retirement of any standing static MCP bearer tokens | Owner-controlled private ledger outside Git | **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** |
| **`PRIV-HYG-04`** | `SEC-PRIV-07` | Repository token scope minimisation / GitHub App migration decision | Owner-controlled private ledger outside Git | **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** |
| **`PRIV-HYG-05`** | `SEC-PRIV-11` | Edge proxy / DNS / certificate-renewal posture verification on live owner instance | Owner-controlled private ledger outside Git | **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** |
| **`PRIV-HYG-06`** | `SEC-PRIV-12` | Live database off-site backup encryption & private restore drill evidence | Owner-controlled private ledger outside Git | **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** |

---

## 4. G5 — WCAG 2.2 AAA & Five Selectable Palettes Retention Analysis

Per owner direction (`2026-12-24`) and `docs/rialu-prd-v2.md` (`P09`, `RIALU-006`):
- **No silent downgrade to WCAG 2.2 AA is permitted.** WCAG 2.2 AAA across retained browser workflows and all five palettes (**Dark, Light, Paper, Contrast, System** — covering both Light and Dark system outcomes) remains the explicit design target and acceptance ambition.
- **Verified Current Baseline (`static/index.html`, audited `2026-12-24`):**
  - `2,170` lines single-file vanilla HTML/CSS/JS SPA
  - **`0`** `aria-*` attributes, **`0`** `role=` attributes, **no** skip link
  - **No** `prefers-reduced-motion`, **no** `prefers-color-scheme`, **no** `forced-colors` media queries
  - **4** legacy themes (`dark`, `light`, `slate`, `terminal`) — missing `paper`, `contrast`, and `system`
  - **1** external JS CDN dependency (`cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js`)
- **Quantified Incremental Effort (`AA -> AAA` across 5 palettes):**

| Accessibility Work Component | Effort (Eng-Weeks) | Rationale & Acceptance Evidence Required |
| --- | ---: | --- |
| Semantic HTML landmarks, ARIA state/live regions, full keyboard navigation & focus restoration across retained views + self-hosted Chart.js + accessible data tables (baseline AA) | **3.0 – 4.0** | Required foundation regardless of AA vs AAA (`axe-core` + keyboard walkthrough). |
| **Incremental AAA delta:** 7:1 normal text / 4.5:1 large text / 3:1 non-text contrast tokens verified across all **5 palettes** (including both System light/dark outcomes & `forced-colors`), 44×44 CSS px target sizing (with documented exceptions), 320 CSS px reflow & 200% zoom, text spacing, reduced motion, readable terminology, visible Viewing/Controlling/Emergency state distinction | **1.5 – 2.0** | Design token verification matrix + automated contrast/reflow checks + synthetic-data screenshots across all 5 palettes. |
| **Mandatory Manual AAA Evaluation:** Structured human keyboard review, screen-reader testing (NVDA/VoiceOver/Orca), cognitive/plain-language review, and per-criterion WCAG 2.2 AAA matrix with justified inapplicability | **0.5 – 1.0** | Per `RIALU-006` G4: any uncompleted manual check MUST be recorded as `UNVERIFIED`—never claim AAA compliance from automated tools alone. |
| **Total P09 (`REM-06`) Effort** | **5.0 – 7.0** | Explicitly included in the `16.0 – 24.5` week revised local-first beta range above. |

---

## 5. Self-Hosted Installation, Update, Rollback & Private Network Recovery (Design Tasks Only)

No live deployment, installer code, or network changes are executed in C001-B. The following design tasks are queued into `REM-09` for `C003`/`C004`/`C005` once prerequisites pass:

1. **Clean-Room Self-Hosted Installation Design:**
   - Single-command reproducible deployment (Docker Compose or hardened systemd units) separating **Viewing/Proposal Service** (untrusted container/process) from **Private Authority + Timire** (local/private-network-only process) and **Worker Agents** (per-host enrolled Ed25519 keys).
   - Zero hardcoded personal domains, cloud providers, or single-owner proxy assumptions; fail-closed startup if required identity/signing config is missing.
   - First-run bootstrap wizard generating organisation root identity, enrolling ≥2 owner devices (primary + recovery device), and outputting offline recovery instructions.
2. **Versioned Update & Rollback Design:**
   - Pre-upgrade automated SQLite WAL snapshot + SHA-256 verification before running any additive schema migration.
   - Strict forward-compatible additive migrations + documented rollback procedure (stop services -> restore verified pre-upgrade DB snapshot + previous pinned release image -> verify receipt chain continuity -> resume).
3. **Private Network & Compound-Failure Recovery Design:**
   - **Lost Private Overlay / Coordinator / DNS:** Direct local LAN / secondary enrolled-device fallback for private authority; fail closed on new dispatches when revocation state exceeds `max_auth_staleness_s` (300s); preserve already-running worker jobs during accidental disconnect.
   - **Lost Enrolled Owner Device:** Immediate revocation from second enrolled device; persisted revocation list blocks lost device across restarts; re-enrolment requires explicit owner ceremony.
   - **Corrupted/Lost Control Host:** Rebuild host from clean image, restore latest verified SQLite backup, verify audit receipt hash chain, keep fleet quarantined until owner completes explicit scoped recovery (`release_lockdown` + per-worker `resume_worker`).
