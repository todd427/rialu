# RIALU-C001-B — Security Remediation Plan and Baseline Assurance Report

**Brief:** [briefs/RIALU-C001-B.md](../../../briefs/RIALU-C001-B.md) — Security remediation plan and baseline assurance
**Programme Charter:** [docs/commercial/README.md](../../../docs/commercial/README.md)
**Target Architecture Reference:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Date:** 2026-12-24
**Registration Commit Verified:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)
**C001 Evidence Verified:** `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (`origin/commercial/c001`)
**Execution Branch:** `commercial/c001-b` (CPU-only isolated worktree)
**Brief Engineering Verdict:** `PASS_ENGINEERING`
**Security Clearance Status:** `NOT_CLEARED` *(bounded remediation preparation & offline synthetic model ONLY — NOT a production security qualification)*
**Owner Review Status:** `PENDING`

> **Public Repository & Scope Boundary Notice:** This report is safe for publication in a public repository. Zero live credentials, production endpoints, internal hostnames, private topologies, exploit instructions, or private ledger contents were accessed or included. Private hygiene follow-ups are tracked strictly via opaque IDs (`PRIV-HYG-01`–`PRIV-HYG-06`, status `OWNER_CUSTODY_UNVERIFIED_OFF_GIT`). Zero production application files, database migrations, deployment configs, sibling repositories, or other worktrees were modified.

---

## 1. Executive Summary

`RIALU-C001-B` translates the owner-accepted C001 readiness audit (`5ead813d`) and the owner's `2026-12-24` provisional commercial direction (`d54e9f3f`: **local-first, single-organisation self-hosted Rialú governance workspace**, preserving **WCAG 2.2 AAA** and **all five selectable palettes**, excluding Faire desktop shell and hosted Mnemos from initial scope) into a verified baseline, an executable synthetic security contract harness, and a prioritised remediation backlog aligned with active Rialú v2 (`RIALU-000` / `RIALU-000-R1` / `RIALU-006` / `RIALU-008`) and Timire tracks:

1. **Exact Branch & Capability Reconciliation (`W0` / `G0`):** Verified `origin/main` (`8ca353fc`, unchanged), Timire `origin/main` (`2cee19fc`, unchanged), `origin/dev/v2.0-rialu-000` (`3439ae5c`, unchanged), `origin/dev/v2.0-rialu-000-r1-spec` (`41656eb7`, unchanged), and reconciled `origin/dev/v2.0` advancing to `fd6522ad` (`RIALU-AUDIT-001`, `docs/v2-capability-audit-2026-12-24.md`, `RIALU-COST-001`, `RIALU-PROD-001`). Active ownership is preserved with zero runtime code duplication.
2. **Regression Baseline Reproduced & Defective Test Fixtures Repaired (`W1` / `G1`):** Reproduced the exact C001 baseline in an isolated disposable venv (`1` collection error in `tests/test_cc_wrapper.py`; `402 passed, 6 failed` filtered). Confirmed via git history (`b827f3e4`) that `agent/cc_wrapper.py` was retired in August 2026 and that the 6 date-window failures were hardcoded March 2026 test fixtures. Applied strictly test-only repairs without weakening assertions or touching production code, bringing the **full unfiltered suite to `420 passed, 0 failed, 0 errors`** (`98.58s`).
3. **Single-Organisation Local-First Threat Model, Authority Matrix & Synthetic Negative Checks (`W2`–`W3` / `G2`–`G3`):** Delivered [authority-acceptance-matrix.md](authority-acceptance-matrix.md) and an isolated test-only synthetic harness ([tests/commercial/test_c001b_authority_boundaries.py](../../../tests/commercial/test_c001b_authority_boundaries.py), **11/11 passing**) using Ed25519 device signatures, disposable SQLite, `FakeClock`, and a 25-round barrier-synchronised contention test. Proves within the offline model that a compromised viewing/proposal plane cannot authorise, claim, or execute work; duplicate/replayed, mutated, expired, stale, revoked, wrong-worker, and absent-claim attempts all fail closed; direct emergency containment works when view plane & scheduler are unavailable; and SQLite backup/restore preserves receipt hash chains and replay denial.
4. **Prioritised Remediation Backlog & Honest WCAG 2.2 AAA Effort Re-Estimate (`W4` / `G4`–`G5`):** Delivered [remediation-register.md](remediation-register.md) (`REM-01`–`REM-11`) plus owner-custody opaque hygiene checklist (`PRIV-HYG-01`–`PRIV-HYG-06`) and self-hosted install/update/rollback/recovery design tasks. Retaining **WCAG 2.2 AAA across all 5 palettes** (`+2.0–3.0 wks` incremental over AA, total `5.0–7.0 wks` for `REM-06`) plus full security closure and clean-room packaging brings a scoped local-first single-org beta to **`16.0 – 24.5 engineer-weeks` (1 engineer)**—explicitly exceeding the unvalidated 8–12 week beta hypothesis unless parallelised across 2 engineers or phased by owner decision.

---

## 2. Gate-by-Gate Acceptance Results

| Gate | Requirement | Verdict | Evidence & Deliverable |
| --- | --- | --- | --- |
| **G0** | Provenance, scope and non-overlap | **PASS** | Verified `d54e9f3f` (`origin/commercial/readiness`), `5ead813d` (`origin/commercial/c001`), `aac61503` (`origin/commercial/c002`), `8ca353fc` (`origin/main`), `fd6522ad` (`origin/dev/v2.0`), `3439ae5c` (`dev/v2.0-rialu-000`), `41656eb7` (`dev/v2.0-rialu-000-r1-spec`), and Timire `2cee19fc`. Isolated worktree on `commercial/c001-b`; zero overlap with `C001-A`, `C002-R1`, v2 branches, or sibling repos. See [evidence-manifest.md](evidence-manifest.md). |
| **G1** | Test baseline and justified test-only repairs | **PASS** | Reproduced exact baseline (`1` collection error, `402 passed / 6 failed` filtered). Removed orphaned `tests/test_cc_wrapper.py`, repaired hardcoded dates in `tests/test_usage.py` (+ stale-window regression guard) and `tests/test_export.py`. Full unfiltered suite now passes **`420/420`** (`0` failures, `0` errors). Unavailable checks (`cargo`, Faire Playwright, Mnemos ML/Qdrant) recorded honestly. |
| **G2** | Threat model and authority acceptance matrix | **PASS** | Delivered [authority-acceptance-matrix.md](authority-acceptance-matrix.md): 10 single-org threat scenarios (`TM-01`–`TM-10`), 3-zone trust architecture, 6-role × 11-action deny-by-default matrix, 7 non-authority signals, aligned with `RIALU-000` / `RIALU-000-R1` / `RIALU-008`. Generic synthetic actors only. |
| **G3** | Negative synthetic checks complete and bounded to model (fail closed) | **PASS** | Delivered [tests/commercial/test_c001b_authority_boundaries.py](../../../tests/commercial/test_c001b_authority_boundaries.py) (**11/11 passed**): compromised view plane, duplicate/replay across restart, 25-round barrier claim race, wrong worker & 4 field mutations, absent Timire claim, expiry & stale auth fail-closed, revoked/unenrolled device & mid-flight revocation, outage emergency lockdown + late-reconnect quarantine + distinct scoped recovery, least-privilege worker scopes, cross-org/project denial, and backup/restore receipt-chain verification. Explicitly bounded to offline model. |
| **G4** | Owner/private hygiene checklist and remediation backlog with dependencies/effort | **PASS** | Delivered [remediation-register.md](remediation-register.md): 11 prioritised items (`REM-01`–`REM-11`) with C001 opaque refs, active track ownership, prerequisites, evidence class (`EXISTING_PROD` / `PROTOTYPE_MODEL_ONLY` / `FUTURE_WORK`), proposed tests, effort ranges, independent review gates, self-hosted install/update/rollback/recovery design tasks, and opaque private checklist (`PRIV-HYG-01`–`PRIV-HYG-06`). |
| **G5** | Scope and WCAG 2.2 AAA requirement retained | **PASS** | Single Rialú browser UI retained; Faire, hosted Mnemos, and desktop shell excluded from initial beta; audited `static/index.html` (`2,170` lines, `0` ARIA/role attrs, `4` themes, external CDN); **WCAG 2.2 AAA + all 5 palettes retained without silent AA downgrade** and quantified honestly (`5.0–7.0 eng-wks` total; `16.0–24.5 eng-wks` full local-first beta). No commercial release readiness claim made. |

---

## 3. Summary of Test-Only Changes (Zero Production Code Modified)

1. **`tests/test_cc_wrapper.py` (Deleted):** Orphaned unit test referencing `agent/cc_wrapper.py`, which was intentionally deleted in `b827f3e44e7a2f161bb6c6cb4bb8192d680b2dd8` (`2026-08-29`, Dream engine retirement). Removing it restores unfiltered pytest collection without suppressing any active test; dedicated `routers/agents.py` signature-validation test coverage is logged as `REM-08`.
2. **`tests/test_usage.py` (Edited):** Replaced hardcoded `2026-03-22` / `2026-03-21` CSV dates with UTC-aligned `_window_dates()` (safe on day 1 of any month as well as mid-month) and added `test_usage_excludes_stale_rows_outside_window` to guard the window boundary. All original numeric and structural assertions preserved unchanged.
3. **`tests/test_export.py` (Edited):** Replaced hardcoded `'2026-03-24'` in `test_export_usage_with_data` with SQLite `date('now')`, matching `test_export_worklog_with_data` in the same file.
4. **`tests/commercial/test_c001b_authority_boundaries.py` (Added):** Test-only synthetic single-org authority contract simulation (`11/11` passing).
5. **`briefs/RIALU-C001-B.md` (Edited):** Updated `**Status:**` to `done` per repository brief closing rule (engineering preparation complete; security clearance and owner review remain pending).

---

## 4. Gaps, Limitations & Rollback Procedure

### 4.1 Explicit Gaps & Limitations
1. **Offline Model ≠ Production Security Clearance:** Passing `tests/commercial/test_c001b_authority_boundaries.py` proves boundary feasibility in a synthetic model only. Current `origin/main` (`8ca353fc`) and Timire `origin/main` (`2cee19fc`) still fail `P06`/`P07`/`P08` in live runtime until `REM-02`–`REM-05` are implemented and independently reviewed.
2. **Private Operational Hygiene Unverified:** `PRIV-HYG-01`–`PRIV-HYG-06` remain `OWNER_CUSTODY_UNVERIFIED_OFF_GIT`; no live credentials or deployments were touched or verified.
3. **Unavailable Tooling Recorded Honestly:** Rust/Cargo (`cargo-deny` for desktop shells), Faire live Playwright tests, and Mnemos Qdrant/ML tests were not run (all three components are also outside initial local-first beta scope per owner direction).
4. **Live `foxxe-mcp` OAuth Warning Observed:** Running `test_mcp_oauth.py` emitted `DeprecationWarning: AuthSettings.validate_token_resource is not set` (corroborating `SEC-PRIV-08`), tracked for remediation in `REM-05` without touching production code on this branch.
5. **Cross-Repository Implementation Boundary:** `REM-02` (Timire), `REM-05` (if `foxxe-mcp` pin updates are required), and conditional `REM-10` (`git-mcp` / `mnemos`) require distinct assignments in their respective repositories.

### 4.2 Rollback Procedure
All edits are confined strictly to isolated branch `commercial/c001-b` (3 existing test files, 1 new isolated test file under `tests/commercial/`, 4 markdown reports under `reports/commercial/RIALU-C001-B/`, and `briefs/RIALU-C001-B.md` status). Zero production source files, migrations, deployment configs, sibling briefs, or external repositories were modified. Full rollback is `git revert <commit-sha>` or deleting branch `commercial/c001-b` and its worktree without impacting `main`, `dev/v2.0`, `commercial/readiness`, `commercial/c001`, `commercial/c001-a`, or `commercial/c002`.

---

## 5. Owner Decisions Required & Recommended Next Step

1. **Owner Review of `RIALU-C001-B`:** Record `ACCEPTED` or `REVISION_REQUESTED` on this report and test-only diff.
2. **Confirm Schedule / Staffing Impact of Retaining WCAG 2.2 AAA:** Acknowledge the revised **`16.0 – 24.5 engineer-week`** single-engineer estimate for local-first single-org beta (preserving WCAG 2.2 AAA + 5 palettes + full security remediation + clean-room packaging) as an input to `RIALU-C002-R2` reconciliation.
3. **Private Hygiene Execution (`PRIV-HYG-01`–`PRIV-HYG-06`):** Track and close owner-operated credential/hygiene items privately outside Git prior to any external beta sharing.
4. **Sequence Active v2 / Timire Prerequisites:** Complete `RIALU-000-R1` (`dev/v2.0-rialu-000-r1`) and `RIALU-AUDIT-001` (`origin/dev/v2.0` @ `fd6522ad`) on the internal v2 track, and issue a distinct assignment for Timire `REM-02` (`release_job` trust split), while keeping `C002-R2`, `C003`, `C004`, and `C005` parked until `C001-A`, `C001-B`, and `C002-R1` are all owner-accepted and reconciled.
