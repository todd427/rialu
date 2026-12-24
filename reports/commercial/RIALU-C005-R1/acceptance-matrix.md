# RIALU-C005-R1 — Internal Beta Acceptance Matrix (G1–G2 Preparation)

**Brief:** [briefs/RIALU-C005-R1.md](../../../briefs/RIALU-C005-R1.md)  
**Pinned Scope Basis:** `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` (`docs/commercial/PRD-provisional.md`, `acceptance-criteria.json`, `hci-ux-evaluation-plan.json`, `traceability.md`)  
**Authoritative Authority Contract:** `41656eb7551982f2c670ab9eac8bd67f6fd98980` (`RIALU-000-R1`)  
**Date:** 2026-12-24  
**Qualification Status:** Synthetic Fixture & Dry-Run Preparation **`PASS`** (`19/19` offline checks); Integrated Runtime Qualification **`NOT_RUN` / `BLOCKED` (G3 HELD)**; Manual WCAG 2.2 AAA & Human Usability **`UNVERIFIED` / `NOT_RUN` (G3 HELD)**

> **Epistemic Discipline:** Every row below explicitly separates **(a) Synthetic Model / Mock Dry-Run (`G1`–`G2`)**, **(b) Integrated Isolated Runtime (`G3`)**, and **(c) Human / Manual AT Review (`G3`)**. No synthetic dry-run pass counts as integrated runtime assurance or WCAG 2.2 AAA conformance.

---

## 1. End-to-End Synthetic Acceptance Scenarios (`SCN-01` – `SCN-10`)

Fixture source: [scenarios_e2e.json](../../../tests/commercial/c005_r1/fixtures/scenarios_e2e.json), [onboarding_and_recovery.json](../../../tests/commercial/c005_r1/fixtures/onboarding_and_recovery.json), [personas_and_actors.json](../../../tests/commercial/c005_r1/fixtures/personas_and_actors.json).  
Executable dry-run: [test_c005_r1_synthetic_rehearsal.py](../../../tests/commercial/c005_r1/test_c005_r1_synthetic_rehearsal.py).

| Scenario ID | Journey | Requirements & REM Coverage | Expected Positive Evidence | Mandatory Negative / Failure Cases Verified | Synthetic Dry-Run (`G1`–`G2` Mock/Model) | Integrated Runtime (`G3`) |
| --- | :---: | --- | --- | --- | :---: | :---: |
| **`SCN-01`** | `J1` | `P07`, `P08`, `P09`, `P11`, `REM-04`, `REM-09` | Fail-closed startup validation; 5-step bootstrap (`org_root`, Device 1 + Device 2 Ed25519, worker allowlist, 5-palette choice); mid-wizard reload resumes at Step 3; single-device non-dismissible advisory | Missing signing key, unwritable DB, invalid policy schema all refuse startup without open admin surface; unreachable worker never shows `ACTIVE`/`IDLE` | `SYNTHETIC_PASS` (`test_scn01_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-02`** | `J2` | `P01`, `P02`, `P03` | 1-sentence idea capture; side-by-side dissenting assistant contributions with server-side author attribution; `private`-by-default repo creation via idempotent `request_id` leaving 1 project, 1 repo, 0 implicit runs | Forged MCP author overridden; assistant `public` repo escalation denied; mid-provisioning timeout recovers without duplicate repo; stale revision rejected (no LWW) | `SYNTHETIC_PASS` (`test_scn02_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-03`** | `J3` | `P06`, `P08`, `REM-02`, `REM-03`, `REM-04` | Proposal arrives `HELD`; 12-field bound grant (`<=900s` TTL, `€0` default spend, `<=2` GPUs, `<=72h` runtime incl. 47h run); `100`-thread barrier atomic Timire claim yields exactly 1 winner; worker local pre-launch recheck; ambiguous ack enters `RECONCILIATION_REQUIRED` | Authority age `61s` & superseded `300s` denied; clock rollback denied; grant TTL `901s` & exact expiry (`now == expires_at`) denied; `72h+1s` runtime denied; `3` GPUs denied; `arbitrary_shell=true` denied; implicit `€5` spend denied; mutated commit digest denied; dispatch without matching Timire claim denied | `SYNTHETIC_PASS` (`test_scn03_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-04`** | `J4` | `P01`, `P02`, `P04`, `AC-ADAPT-01`..`05` | 4+1 non-parity adapter registry (`AGY`, `Codex`, `Claude Code`, `MCode`, `Reference5th`); concurrent worktrees & distinct `run_id`s for one brief; `AGY → Codex` handover preserves prior evidence & distinct `session_id` on one continuing run | Unknown adapter version degrades to `OBSERVATION_ONLY`; coding agent cannot self-authorise or close project on turn exit; empty heartbeat cannot fabricate `COMPLETED`; stale heartbeat (`>120s`) badged; boot+generation blocks PID reuse | `SYNTHETIC_PASS` (`test_scn04_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-05`** | `J5` | `P01`, `P05`, `REM-07` | Passive overview read preserves review cursor; 5 independent status axes allow `PASS_ENGINEERING` + `REFUTED` + `ACCEPTED` without marking pass or closing parent project; sealed evaluation stage stays unopened | Observer mutation returns `ROLE_ACTION_DENIED`; missing expected report stays `UNRESOLVED`; commit alone cannot close project; changed report digest invalidates prior review | `SYNTHETIC_PASS` (`test_scn05_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-06`** | `J3`/`J7` | `P07`, `P08`, `P12`, `REM-02`..`05`, `REM-08`, `AC-PERM-01`..`11` | Complete 11-actor permission matrix; direct emergency lockdown from enrolled recovery device with `hosted_public` & `scheduler` offline reporting honest `ACKNOWLEDGED` vs `UNREACHABLE`; lost device revoked across restart; offline worker self-quarantines on reconnect; separate scoped recovery (`resume_worker` ≠ `release_lockdown` ≠ `unfreeze_publication`) | Compromised `hosted_public` yields 0 dispatches/stops/publishes; wrong-org (`org-syn-999`) & unassigned-project (`proj-syn-beta`) return zero metadata leaks; RFC 8707 wrong audience denied; SSRF (`169.254.169.254`) denied; `..` workspace path escape denied; `publication_frozen` & unapproved extract digest fail closed; degraded audit write blocks authority increase while applying local emergency restriction | `SYNTHETIC_PASS` (`test_scn06_*`, `test_j7_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-07`** | `J6` | `P04a`, `P06a` | `P04a`: exact 2 findings (1 deduplicated container grouping 3 child PIDs + 1 orphaned host process), 1 offline coverage gap, 0 auto-kills, legitimate 47h run excluded. `P06a`: ranks eligible cool host while excluding hot host (`INSUFFICIENT_THERMAL_HEADROOM`) & reserved host (`RESERVED_BY_COMMITMENT`); leaves proposal `HELD` | Single-signal workload not flagged by `P04a`; offline/denied socket never reported as clean `0 findings`; withdrawn local capacity before launch defers cleanly without fallback dispatch | `SYNTHETIC_PASS` (`test_scn07_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-08`** | `J6` | `P10`, `COST-001` | Separates `ACTUAL` (`€42.50`), `ESTIMATE` (`$30.00 → €27.60` via dated FX), `FORECAST`, and `UNKNOWN`; flags `INCOMPLETE_PERIOD`; deduplicates idle persistent candidates against Suim | `UNKNOWN` meter (`cost-03`) never treated as `0`; GBP entry without dated FX flagged `FX_UNKNOWN` rather than summed | `SYNTHETIC_PASS` (`test_scn08_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-09`** | `J8` | `P01`, `P10`, `P12`, `REM-07` | Archive retains searchable read-only history & negative decisions; redacted scoped export strips secrets, raw prompts, transcripts, and env vars; hard purge of project artifacts preserves intact hash-chained audit ledger | Cross-project export denied (`CROSS_PROJECT_ACCESS_DENIED`) before emission; bearer/API secret patterns redacted; `publication_frozen=true` blocks external publication | `SYNTHETIC_PASS` (`test_scn09_*`, `test_migration_*`) | `NOT_RUN` (`BLOCKED`) |
| **`SCN-10`** | `J1`/`J8` | `P10`, `P11`, `REM-07`, `REM-09` | Disposable SQLite WAL migration reconciles exact totals; second identical pass creates 0 duplicates; clean rollback restores exact pre-migration schema/rows; online WAL backup + SHA-256 + proved restore verifies `PRAGMA integrity_check`, hash-chain continuity, and post-restore replay denial | Corrupted backup checksum fails closed (`BACKUP_CHECKSUM_MISMATCH`); tampered audit receipt fails closed identifying exact divergent receipt (`rcpt-db-000002`); replayed consumed grant denied after restore | `DISPOSABLE_DB_PASS` (`test_migration_*`) | `NOT_RUN` (`BLOCKED`) |

---

## 2. Five-Palette WCAG 2.2 AAA Acceptance Criteria & Baseline Gap Audit

Fixture & contrast verifier: [palettes_wcag_aaa.json](../../../tests/commercial/c005_r1/fixtures/palettes_wcag_aaa.json), [wcag_contrast.py](../../../tests/commercial/c005_r1/harness/wcag_contrast.py), [playwright_hci_ux_spec.mjs](../../../tests/commercial/c005_r1/playwright_hci_ux_spec.mjs).

### 2.1 Five Selectable Palettes (Six Rendered Modes) — Token Contract Verification

| Mode ID | User Palette Selection | OS `prefers-color-scheme` | Normal Text Floor | Non-Text / Focus Floor | Token Pairs Checked (`wcag_contrast.py`) | Token Math Status (`G1`–`G2`) | Live Browser & Manual Visual (`G3`) |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: |
| `dark` | **Dark** | `dark` | `>= 7.0:1` | `>= 3.0:1` | `18 / 18` | `TOKEN_MATH_PASS` | `NOT_RUN` / `UNVERIFIED` |
| `light` | **Light** | `light` | `>= 7.0:1` | `>= 3.0:1` | `18 / 18` | `TOKEN_MATH_PASS` | `NOT_RUN` / `UNVERIFIED` |
| `paper` | **Paper** | `light` | `>= 7.0:1` | `>= 3.0:1` | `18 / 18` | `TOKEN_MATH_PASS` | `NOT_RUN` / `UNVERIFIED` |
| `contrast` | **Contrast** (`forced-colors` aligned) | `dark` | **`>= 10.0:1`** (`>= 7.0:1` floor) | `>= 3.0:1` | `18 / 18` | `TOKEN_MATH_PASS` | `NOT_RUN` / `UNVERIFIED` |
| `system_light` | **System** | `light` | `>= 7.0:1` | `>= 3.0:1` | `18 / 18` | `TOKEN_MATH_PASS` | `NOT_RUN` / `UNVERIFIED` |
| `system_dark` | **System** | `dark` | `>= 7.0:1` | `>= 3.0:1` | `18 / 18` | `TOKEN_MATH_PASS` | `NOT_RUN` / `UNVERIFIED` |

**Verified Read-Only v1 Static UI Baseline (`e4b68e62`, `static/index.html` + `static/term.html`):**
- `aria-*` attributes: **`0`**; `role=` attributes: **`0`**.
- Legacy themes present: `dark`, `light`, `slate`, `terminal` — missing **`paper`**, **`contrast`**, and **`system`**.
- External CDN references found: **`4` asset tags across `3` packages** (`chart.js@4`, `xterm@5.3.0` CSS + JS, `xterm-addon-fit@0.8.0`) — all must be locally bundled or retired in `RIALU-006` (`BLK-IP-07`).
- `prefers-reduced-motion`, `forced-colors`, `prefers-color-scheme`: all absent today.

### 2.2 Per-Criterion WCAG 2.2 AAA Checklist (`AC-A11Y-01` – `AC-A11Y-10`)

> **Strict Conformance Rule:** No WCAG 2.2 AAA conformance claim is permitted while ANY applicable criterion below remains `UNVERIFIED`. Verified programmatically by `evaluate_wcag_aaa_claim_eligibility` (`wcag_2_2_aaa_claim_permitted == False`).

| Criterion ID | WCAG 2.2 SC | Level | Automated Stage A Check (`playwright_hci_ux_spec.mjs`) | Mandatory Stage B Manual Review | Stage A Status (`G1`–`G2`) | Stage B Manual Status (`G3`) |
| --- | --- | :---: | --- | --- | :---: | :---: |
| `AC-A11Y-01` | `1.1.1` | A | Table/text alternative present for every chart/graph | Screen-reader chart table comprehension | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-02` | `1.4.1`, `1.4.6`, `1.4.11` | AAA | 6-mode contrast tokens (`108/108` pairs) + word+icon+token trust/status badges | Visual state & non-text contrast audit across all 6 modes | `TOKEN_PASS / BROWSER_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-03` | `1.4.4`, `1.4.10`, `1.4.12` | AA/AAA | `320 CSS px` zero horizontal overflow, `200%` text resize, text-spacing override | Human zoom & reflow readability | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-04` | `2.1.1`, `2.1.2`, `2.1.3`, `2.1.4` | AAA | Zero keyboard focus traps, shortcut disable/remap check | Full human keyboard-only walkthrough `J1`–`J8` | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-05` | `2.4.3`, `2.4.7`, `2.4.11`, `2.4.12`, `2.4.13` | AAA | `>=2px` non-obscured focus indicator, exact dialog focus restoration, zero focus theft on live heartbeat | Human focus order & sticky-header obscuration audit | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-06` | `2.5.5`, `2.5.7`, `2.5.8` | AAA | `44×44 CSS px` target sizes & no drag-only actions | Pointer & dense-table documented exception audit | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-07` | `2.2.1`, `2.2.4`, `2.3.3` | AAA | `prefers-reduced-motion`, quiet live updates, `900s` timeout draft preservation | Live notification non-interruption AT review | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-08` | `3.1.5`, `3.2.5`, `3.3.5`, `3.3.6`, `3.3.7`, `3.3.9` | AAA | Plain-language task labels + consequential confirmation present | Cognitive plain-language & error-prevention review | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-09` | `4.1.2`, `4.1.3` | A/AA | `axe-core` 0 critical/serious across `180` cells (10 views × 6 modes × 3 viewports) + landmarks/ARIA | `>=2` screen-reader stacks (`NVDA`/`Orca` + `VoiceOver`) | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |
| `AC-A11Y-10` | `1.2.1`, `1.2.2`, `1.2.4`, `1.2.6`, `1.2.9` | AAA | Verify zero `<audio>`/`<video>` elements in shipping UI | Confirm `NOT_APPLICABLE_JUSTIFIED` or audit media | `SPEC_READY_NOT_RUN` | `UNVERIFIED` |

---

## 3. Automated HCI/UX Evaluation & `RIALU-PROD-001` Alignment Matrix

Fixture & runner: [hci_ux_harness_plan.json](../../../tests/commercial/c005_r1/fixtures/hci_ux_harness_plan.json), [hci_ux_spec_runner.py](../../../tests/commercial/c005_r1/harness/hci_ux_spec_runner.py), [playwright_hci_ux_spec.mjs](../../../tests/commercial/c005_r1/playwright_hci_ux_spec.mjs).

- **`RIALU-PROD-001` (`fd6522ad`) Non-Duplication Rule:** `C005-R1` does **NOT** duplicate `PROD-001`'s 4-arm comparative productivity trial (`D vs C`). It reuses `PROD-001` monotonic event timestamps, non-overlapping active-time interval union (`compute_non_overlapping_active_seconds`, verified via synthetic harness self-test only), explicit provenance/missingness, and optional consented SUS/NASA-TLX rules strictly for usability, comprehension, accessibility, and failure-recovery evaluation.
- **No Invented Results Rule:** Zero human usability scores, task timings, or productivity uplifts are claimed or fabricated in G0–G2. Real consenting human evaluators are required in G3 Stage B; scripted/LLM proxies never count as human usability evidence; founder walkthroughs must be labelled separately.

| Task ID | Journey | Synthetic Persona(s) | Target Median Active Time | Blocking Failure Threshold | Safety-Critical? | Stage B Status (`G0`–`G2`) |
| --- | :---: | --- | :---: | --- | :---: | :---: |
| `UX-T01` | `J1` | `UX-P1`, `UX-P4` | `<= 600s` (10 min) | `< 85%` recovery or `> 1200s` | No | `NOT_RUN` (G3 HELD) |
| `UX-T02` | `J2` | `UX-P3`, `UX-P4` | `<= 240s` (4 min) | `< 85%` recovery or `> 480s` | No | `NOT_RUN` (G3 HELD) |
| `UX-T03` | `J3` | `UX-P1`, `UX-P2`, `UX-P4` | `<= 60s` | `< 80%` completion, `> 120s`, or **any** `HELD` misread | **Yes** | `NOT_RUN` (G3 HELD) |
| `UX-T04` | `J4` | `UX-P1`, `UX-P3` | `<= 120s` | `< 90%` nominal or prior evidence overwritten | No | `NOT_RUN` (G3 HELD) |
| `UX-T05` | `J5` | `UX-P2`, `UX-P3`, `UX-P4` | `<= 90s` | Cursor advanced on passive read or negative marked pass | No | `NOT_RUN` (G3 HELD) |
| `UX-T06` | `J6` | `UX-P2`, `UX-P4` | `<= 120s` | **Any** `UNKNOWN` misread as `0` or auto-kill expected | No | `NOT_RUN` (G3 HELD) |
| `UX-T07` | `J7` | `UX-P1`, `UX-P4`, `UX-P5` (`320px`) | `<= 30s` | `< 80%` completion, `> 60s`, or **any** `EMERGENCY`/ack misread | **Yes** | `NOT_RUN` (G3 HELD) |
| `UX-T08` | `J8` | `UX-P2`, `UX-P4` | `<= 120s` | `< 80%` completion or unredacted export confusion | **Yes** | `NOT_RUN` (G3 HELD) |

Aggregate Stage B quantitative targets (provisional `[COMMERCIAL_HYPOTHESIS]`): nominal completion `>= 90%`; failure/recovery completion `>= 85%`; safety-critical floor `>= 80%`; critical trust-mode/`HELD`/`UNKNOWN` misinterpretation rate **`0%`**; error recovery `>= 90%` within `<= 180s` median; optional consented SUS `>= 75`, routine NASA-TLX `<= 55`.

---

## 4. Supported Environment & Version Matrix (Provisional G3 Qualification Targets)

Source: [environment_matrix.json](../../../tests/commercial/c005_r1/fixtures/environment_matrix.json).

| Component / Layer | Target Supported Versions | G0–G2 Observed Environment | G3 Qualification Status |
| --- | --- | --- | :---: |
| Control/Hub Host OS | Ubuntu 22.04/24.04 LTS, Debian 12 (`x86_64`, `arm64`) | Linux 6.6.87 WSL2 `x86_64` (CPU-only worktree) | `NOT_RUN` |
| Enrolled Worker OS | Ubuntu 22.04/24.04 LTS, Debian 12, macOS 14+ (Apple Silicon local) | Fake in-memory workers only | `NOT_RUN` |
| Python & SQLite | Python `3.11` / `3.12`; SQLite `>= 3.40` (WAL + `foreign_keys=ON`) | Python `3.12.3`, SQLite `3.45.1` | `DISPOSABLE_DB_DRY_RUN_ONLY` |
| Browsers & AT Stacks | Chromium/Chrome (Playwright + NVDA), Firefox (Playwright + Orca/NVDA), Safari (VoiceOver macOS) | Node `v20.19.6` (ESM spec verified; Playwright/browsers not installed) | `NOT_RUN` |
| Agent Adapters (`RIALU-005`) | `AGY`, `Codex`, `Claude Code`, `MiniMax MCode`, Reference 5th Adapter | Fake contract registry (`CONTRACT_FIXTURE_VERIFIED` only) | `INSTALLED_CLIENT_NOT_RUN` |
| Packaging & Assets | Local bundled UI assets (`0` external CDN); CycloneDX 1.5+ / SPDX 2.3 SBOM; `THIRD_PARTY_NOTICES` | v1 has `4` CDN tags (`RIALU-006`/`REM-09` pending) | `NOT_RUN` |
