# RIALU-C005-R1 — Evidence Manifest & Rehearsal Verification Log (G0–G2)

**Brief:** [briefs/RIALU-C005-R1.md](../../../briefs/RIALU-C005-R1.md)  
**Date:** 2026-12-24  
**Registration / Base Commit:** `e4b68e626d193bd706aa24e31e85b49cf8d66087` (`origin/commercial/readiness`)  
**Execution Branch:** `commercial/c005-r1` (isolated CPU-only worktree; zero production files modified)  
**Pinned C003-R1 Input Commit:** `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` (`origin/commercial/c003-r1`, read-only)  
**Pinned Authority Spec Commit:** `41656eb7551982f2c670ab9eac8bd67f6fd98980` (`origin/dev/v2.0-rialu-000-r1-spec`, read-only)

---

## 1. Epistemic Classification of Evidence

Every evidence item in this manifest is classified strictly into one of four categories so mock/model checks are never mistaken for integrated runtime assurance:

| Tag | Meaning | Count in G0–G2 |
| --- | --- | :---: |
| **`MODEL_SYNTHETIC_PASS`** | Offline in-memory contract, authority boundary, contrast math, or fake-fleet dry-run verified deterministically | `18` unit test methods (`108/108` palette pairs, `100`-thread claim race, `SCN-01`–`SCN-09`) |
| **`DISPOSABLE_DB_PASS`** | Real SQLite `3.45.1` WAL migration, idempotency, rollback, online backup, proved restore, hash-chain tamper & replay denial in temporary disposable directory | `1` end-to-end disposable DB test method (`SCN-10`) |
| **`STATIC_BASELINE_VERIFIED`** | Direct read-only source inspection of pinned repo baseline `e4b68e62` | Verified (`static/index.html`, `static/term.html`, `Dockerfile`, `agent/`, `requirements*.txt`) |
| **`RUNTIME_NOT_RUN` / `UNVERIFIED`** | Integrated isolated v2 runtime, Playwright+axe live browser runs, installed coding-agent clients, independent security review, and human manual WCAG 2.2 AAA AT / usability trials | **ALL** G3–G4 runtime & manual items (`BLOCKED` / `HELD`) |

---

## 2. Environment & Tool Versions Recorded

| Tool / Component | Verified Version | Availability Notes |
| --- | --- | --- |
| OS / Kernel | `Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39` | CPU-only isolated worktree |
| Git | `git version 2.43.0` | Clean tree on `commercial/c005-r1` |
| Python | `Python 3.12.3` (`unittest` stdlib, `jsonschema 4.10.3`) | `pytest` not installed in bare system Python PATH (recorded honestly; suite is both `unittest`-runnable and `pytest`-compatible) |
| SQLite (via Python `sqlite3`) | `3.45.1` (WAL mode + `foreign_keys=ON`) | Standalone `sqlite3` CLI not installed; all disposable DB rehearsals executed via Python `sqlite3` |
| Node.js / npm | `v20.19.6` / `10.8.2` | ESM syntax and G3 guard verified; `@playwright/test`, `@axe-core/playwright`, and Chromium/Firefox/WebKit binaries not installed in G0–G2 worktree (`Stage A browser runtime = NOT_RUN`) |

---

## 3. Commands Executed & Observed Outcomes

| # | Command | Scope & Epistemic Label | Outcome |
| :---: | --- | --- | :---: |
| 1 | `git rev-parse` / `git for-each-ref` / `git show 3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26:<path>` / `git show 41656eb7551982f2c670ab9eac8bd67f6fd98980:briefs/RIALU-000-R1.md` | G0 read-only pinning & capability discovery | **PASS** |
| 2 | `python3 -m unittest discover -s tests/commercial/c005_r1 -p "test_*.py" -v` | G1–G2 synthetic scenarios (`SCN-01`–`SCN-10`), `RIALU-000-R1` boundary/race/adversarial denials, five-palette contrast math, disposable SQLite WAL rehearsal, `PROD-001` interval self-test, privacy redaction (`MODEL_SYNTHETIC` + `DISPOSABLE_DB`) | **PASS** (`19/19` tests in `0.104s`) |
| 3 | `node --input-type=module -e "import { STAGE_A_MATRIX, registerStageASuite } from './tests/commercial/c005_r1/playwright_hci_ux_spec.mjs'; ..."` | Stage A Playwright+axe ESM syntax, `180`-cell matrix verification & fail-closed `G3 HELD` guard | **PASS** (`180` cells; G3 guard refused execution as required) |
| 4 | `python3 -c "... verify_five_palette_tokens(...)"` | Exact WCAG 2.2 AAA relative-luminance contrast math across all 6 palette modes (`dark`, `light`, `paper`, `contrast`, `system_light`, `system_dark`) | **PASS** (`108/108` pairs; `0` failures) |
| 5 | Existing baseline `RIALU_TEST=1 python -m pytest tests/ -q` | Integrated v1/v2 repository pytest suite | **`NOT_RUN`** (`pytest` absent from bare system Python PATH; zero runtime or existing test files modified; baseline QA qualification pinned to `C001-B-R1` at `ee255d42`) |
| 6 | Stage A Playwright + `axe-core` browser execution against integrated v2 UI | G3 isolated integrated runtime | **`NOT_RUN`** (G3 HELD; `RIALU-006` UI & Playwright binaries absent) |
| 7 | Stage B manual WCAG 2.2 AAA AT (`NVDA`/`Orca` + `VoiceOver`) & consenting human usability tasks (`UX-T01`–`T08`) | G3 human evaluation | **`NOT_RUN` / `UNVERIFIED`** (G3 HELD) |

---

## 4. Artifact Inventory & Checksums

### 4.1 Isolated Synthetic Fixtures & Harness (`tests/commercial/c005_r1/`)

| Path | Role | SHA-256 (Verified Pre-Commit) |
| --- | --- | --- |
| `tests/commercial/c005_r1/README.md` | Harness overview & run instructions | `2736489638a27b20384af2ab2d5351de3d2c217489ca2a27582b2175678ef068` |
| `tests/commercial/c005_r1/fixtures/personas_and_actors.json` | 5 synthetic personas & 11 actors (`AC-PERM-01`–`11`) | `b71c5bbe29299fa27a4686e2c6f1952705fb0e2a577f2c29a3232b575ba12ede` |
| `tests/commercial/c005_r1/fixtures/onboarding_and_recovery.json` | J1 bootstrap, fail-closed startup, interrupted reload, J7 emergency & scoped recovery | `267cc124aa4035fb79ba016e1f46b9ca1af64b0017ef1f5c6456738f7502c4e1` |
| `tests/commercial/c005_r1/fixtures/scenarios_e2e.json` | `SCN-01`–`SCN-10` definitions + `P04a`, `P06a`, `COST-001` synthetic snapshots | `57299374cad382fa865abfb8c346bbd89d106e9ef7f26f3767771abf659d4596` |
| `tests/commercial/c005_r1/fixtures/palettes_wcag_aaa.json` | 5-palette (6-mode) WCAG 2.2 AAA tokens & `AC-A11Y-01`–`10` checklist | `b82270ed8009a967ff48e4967dd46d0f70715cae21717d61ce82fccb5e6e1e67` |
| `tests/commercial/c005_r1/fixtures/hci_ux_harness_plan.json` | Stage A (`180`-cell) & Stage B (`UX-T01`–`T08`) `PROD-001`-aligned plan | `1e74a7a45a6830d152dfe74e2ce09022b2bf1abdd4ad7a62bf01d5e9e65eecee` |
| `tests/commercial/c005_r1/fixtures/environment_matrix.json` | Supported OS, Python, SQLite, browser, AT & adapter matrix | `b0f9d9aab99458aed23f506fe5cb5955ef4e97020e244ddc952153fb82bbbbf6` |
| `tests/commercial/c005_r1/harness/__init__.py` | Harness package marker | `f607640986ed0ffe02eba2b0ed46524417a00b2a7f8dc9d99d3524784945b145` |
| `tests/commercial/c005_r1/harness/fakes.py` | Fake clock, audit ledger, privacy redactor, `RIALU-000-R1` fake authority/Timire/worker, 4+1 adapters, `P04a`/`P06a`/`COST-001` fakes | `d0d0a48ae0dee72efe8dc9d0295e41bea1cdbdac412f8458caf5582f7be51d1e` |
| `tests/commercial/c005_r1/harness/wcag_contrast.py` | WCAG 2.2 contrast math & read-only v1 static UI baseline auditor | `9231414f11ddc0081480e7b2623c0e77aa95688d34f42de86139850b8716f16f` |
| `tests/commercial/c005_r1/harness/disposable_db_rehearsal.py` | Disposable SQLite WAL migration, idempotency, rollback, WAL backup, proved restore, hash-chain & replay checks | `7bfec2be1d149b8e6954fb6baf9d179cf69ec8c144dc11237ad0d6c97c00ca4f` |
| `tests/commercial/c005_r1/harness/hci_ux_spec_runner.py` | `PROD-001` non-overlapping interval union & WCAG/Stage-B claim guards | `6d271a59d32d1c2249b115d7bdb1fbc954c2fc5cd94905bc230faf5679a0cb11` |
| `tests/commercial/c005_r1/playwright_hci_ux_spec.mjs` | Ready-to-run G3 Stage A Playwright + `axe-core` spec (guarded by `RIALU_C005_G3_APPROVED=1`) | `216e4c51db19aab665fcf7b18694f2b8296faa651a6aaeda532a0859db85865a` |
| `tests/commercial/c005_r1/test_c005_r1_synthetic_rehearsal.py` | Executable `unittest`/`pytest` synthetic rehearsal suite (`19/19` passing) | `6d92d74b4855bbe531b1f5cca57446814deb41bc78cca46b79431af4414a61f0` |

### 4.2 Reports & Ledgers (`reports/commercial/RIALU-C005-R1/`)

| Path | Role |
| --- | --- |
| `reports/commercial/RIALU-C005-R1/report.md` | Final G0–G2 summary report, gate verdicts, limitations, rollback & owner decisions |
| `reports/commercial/RIALU-C005-R1/acceptance-matrix.md` | Full internal beta acceptance matrix (`SCN-01`–`SCN-10`, 5-palette AAA, HCI/UX & env matrix) |
| `reports/commercial/RIALU-C005-R1/internal-beta-runbook.md` | Clean install, upgrade, rollback, WAL backup/proved restore, privacy/redaction, SBOM & incident checklists |
| `reports/commercial/RIALU-C005-R1/release-gate-ledger.md` | Frozen G0 scope, pinned SHAs, capability classification & 3-stage clearance ledger |
| `reports/commercial/RIALU-C005-R1/evidence-manifest.md` | This manifest (commands, versions, checksums, epistemic boundary & public-repo audit) |

### 4.3 Untouched Production & Programme Files Verified
- Zero modifications to `briefs/RIALU-C005-R1.md` (intentionally retained at `**Status:** ready (G0–G2 only; G3–G4 held)` per brief rule: *"no done until G3–G4 requirements met and owner disposition recorded"*).
- Zero modifications to `main.py`, `db.py`, `routers/`, `agent/`, `static/`, `tests/test_*.py`, `Dockerfile`, `requirements*.txt`, or any sibling brief or worktree.
- Public-repository disclosure check verified across all new files: zero real credentials, personal emails, private domains, internal hostnames, production topologies, or live session screenshots.
