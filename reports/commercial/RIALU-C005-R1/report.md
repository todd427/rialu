# RIALU-C005-R1 — Internal Beta Acceptance Specification & Synthetic Rehearsal Report (G0–G2)

**Brief:** [briefs/RIALU-C005-R1.md](../../../briefs/RIALU-C005-R1.md)  
**Owner Acceptance Input:** [docs/commercial/owner-acceptance-c003-r1.md](../../../docs/commercial/owner-acceptance-c003-r1.md) (`e4b68e626d193bd706aa24e31e85b49cf8d66087`)  
**Pinned C003-R1 Input (Read-Only):** `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` (`origin/commercial/c003-r1`)  
**Pinned Authoritative Authority Spec:** `41656eb7551982f2c670ab9eac8bd67f6fd98980` (`origin/dev/v2.0-rialu-000-r1-spec`)  
**Date:** 2026-12-24  
**Execution Branch:** `commercial/c005-r1` (base `e4b68e626d193bd706aa24e31e85b49cf8d66087`, isolated CPU-only worktree)  
**Brief Engineering Verdict:** **`PARTIAL`** *(G0–G2 Synthetic Preparation **`PASS`**; G3–G4 Integrated Internal Qualification **`BLOCKED` / `HELD`** — brief status intentionally remains open at `ready`, NOT `done`)*  
**Owner Review Status:** **`PENDING`**  
**Integrated Beta & External Commercial Clearance:** **`BLOCKED` / `HELD`** *(zero live jobs, zero integrated beta deployment, zero external customer contact)*

> **Explicit Stop-at-G3 Notice:** Per `briefs/RIALU-C005-R1.md` and `docs/commercial/owner-acceptance-c003-r1.md`, execution stopped explicitly after G0–G2 synthetic preparation. All synthetic fixtures, contrast math, and disposable SQLite WAL rehearsals passed, **and G3–G4 remain strictly `BLOCKED` / `HELD`**. No mock check is reported as integrated runtime assurance, security clearance, or WCAG 2.2 AAA conformance.

---

## 1. Executive Summary

1. **G0 — Scope Frozen, Revisions Pinned & Three Stages Separated (`PASS`):** Verified all prerequisite revisions by exact full SHA without merging sibling branches (`e4b68e62` Wave 2 registration & owner receipt, `3ef2490f` accepted C003-R1 PRD/criteria/HCI plan/traceability, `41656eb7` normative `RIALU-000-R1` authority spec, `fd6522ad` v2 baseline/`PROD-001`/`COST-001`, `ee255d42` `C001-B-R1`, `7441c796` `C001-A`, `0e4aa30d` `C002-R1`, `8ca353fc` `main`, plus concurrent non-blocking `C003-R2` at `945dbd06`). Preserved strict three-stage clearance separation in [release-gate-ledger.md](./release-gate-ledger.md).
2. **G1 — Synthetic Acceptance Scenarios, Personas, Five-Palette AAA Criteria & HCI/UX Harness Prepared (`PASS`):** Authored isolated synthetic fixtures under `tests/commercial/c005_r1/fixtures/` and fake interfaces under `tests/commercial/c005_r1/harness/` covering all 10 end-to-end scenarios (`SCN-01`–`SCN-10`), 5 realistic personas, all 11 actors (`AC-PERM-01`–`11`), onboarding and recovery (`J1`, `J7`), 4+1 non-parity provider adapters (`AGY`, `Codex`, `Claude Code`, `MCode`, `Reference5th`), `RIALU-000-R1` exact time/spend/resource/race boundaries (`60s`/`30s`/`900s`/`72h`/`€0`/`<=2` GPUs, `100`-thread atomic Timire claim race, superseded `300s` denied), `P04a` abandoned workloads (0 auto-kill), `P06a` thermal/VRAM/reservation placement (`HELD`), `COST-001` provenance/unknowns, archive/redacted export/purge, five-palette (6-mode) WCAG 2.2 AAA contrast verification (`108/108` token pairs pass), and the `PROD-001`-aligned automated Playwright+`axe-core` spec (`180` cells, guarded by `RIALU_C005_G3_APPROVED=1`). Documented full traceability in [acceptance-matrix.md](./acceptance-matrix.md).
3. **G2 — Install/Upgrade/Rollback Runbook, Disposable SQLite WAL Rehearsal & Support/SBOM Checklists Prepared (`PASS`):** Delivered [internal-beta-runbook.md](./internal-beta-runbook.md) and executed [disposable_db_rehearsal.py](../../../tests/commercial/c005_r1/harness/disposable_db_rehearsal.py) in temporary directories proving idempotent additive migration, zero-duplicate rerun, clean rollback to pre-migration schema/rows, online SQLite WAL backup + SHA-256 verification, proved restore with `PRAGMA integrity_check`, hash-chain tamper detection (`rcpt-db-000002`), post-restore consumed-grant replay denial, and hard purge preserving audit receipt chain integrity. All `19/19` synthetic tests pass (`0.104s`), and every unexecuted integrated runtime / browser / manual AT check is explicitly marked `NOT_RUN` / `UNVERIFIED` in [evidence-manifest.md](./evidence-manifest.md).
4. **G3 & G4 — Explicitly Stopped (`BLOCKED` / `HELD`):** Preserved all nine integrated engineering blockers (`INT-BLK-01`–`09`: accepted `RIALU-000-R1`, `AUDIT-001`, `C001-B-R1` disposition, `TIMIRE-SEC-001`, `RIALU-SEC-001`, shared v2 `001`–`010` incl. `006`/`008`/`009`/`010`, `C004-R1`, independent security & manual AT review, explicit owner G3 release) and all six commercial/external blockers (`COM-BLK-01`–`06`: `C002-R1` quotas, `C002-R2` disposition, `C001-A` counsel `BLK-IP-01`–`08`, `PRIV-HYG-01`–`06`, Stage B acceptance, separate external pilot authorisation).

---

## 2. Gate-by-Gate Verdicts (`G0`–`G4`)

| Gate | Scope | Verdict | Supporting Artifacts & Epistemic Boundary |
| :---: | --- | :---: | --- |
| **G0** | Freeze provisional scope, pin prerequisite SHAs, bounded capability discovery, 3-stage clearance separation | **PASS** | [release-gate-ledger.md](./release-gate-ledger.md) (read-only verification of `e4b68e62`, `3ef2490f`, `41656eb7`, `fd6522ad`, `ee255d42`, `7441c796`, `0e4aa30d`, `8ca353fc`) |
| **G1** | End-to-end synthetic scenarios, personas, env matrix, onboarding/recovery, adversarial denials, `P04a`/`P06a`/`COST-001`, 5-palette AAA + manual plan, HCI/UX aligned with `PROD-001` (fake providers/workers only) | **PASS** | [acceptance-matrix.md](./acceptance-matrix.md), `tests/commercial/c005_r1/fixtures/*.json`, `harness/{fakes,wcag_contrast,hci_ux_spec_runner}.py`, `playwright_hci_ux_spec.mjs` (`18/18` model/token tests pass; `108/108` contrast pairs pass; zero runtime claim) |
| **G2** | Reproducible install/upgrade/rollback, disposable DB migration/restore & audit/replay tests, privacy-safe logs/fixtures, support/runbook, SBOM/notices & incident checklist | **PASS** | [internal-beta-runbook.md](./internal-beta-runbook.md), [evidence-manifest.md](./evidence-manifest.md), `harness/disposable_db_rehearsal.py` (`1/1` disposable SQLite WAL rehearsal passes; all integrated runtime tests marked `NOT_RUN`) |
| **G3** | Integrated isolated runtime qualification, clean install/upgrade/rollback/restore on integrated candidate, independent security & manual WCAG 2.2 AAA AT review | **`BLOCKED` / `HELD`** | Held on `INT-BLK-01`–`09` ([release-gate-ledger.md](./release-gate-ledger.md) §4 Stage B). Zero integrated runtime tests executed (`NOT_RUN`). |
| **G4** | Owner internal beta qualification decision (strictly separate from `C002-R2` and external `C005` launch) | **`BLOCKED` / `HELD`** | Held pending G3 completion and owner disposition; external pilot additionally blocked by `COM-BLK-01`–`06`. |

---

## 3. Verification Summary (Model vs. Disposable DB vs. Tested Runtime)

- **Executed & Verified (`G1`–`G2` Synthetic Dry-Run):**
  - `python3 -m unittest discover -s tests/commercial/c005_r1 -p "test_*.py" -v` → **`19/19` OK (`0.104s`)** (`18` `MODEL_SYNTHETIC_PASS` + `1` `DISPOSABLE_DB_PASS`).
  - `node --input-type=module` validation of `playwright_hci_ux_spec.mjs` → **`180` Stage A cells verified; G3 guard refused execution (`C005-R1 G3 HELD`)**.
  - `wcag_contrast.verify_five_palette_tokens` → **`108/108` pairs pass across `dark`, `light`, `paper`, `contrast`, `system_light`, `system_dark` (`0` failures)**.
  - Read-only v1 static UI baseline audit (`static/index.html`, `static/term.html`) → confirmed `0` ARIA/role attrs, missing `paper`/`contrast`/`system`, and **`4` external CDN asset tags across `3` packages** (refining C003-R1's summary of 3 CDN packages with exact tag count).
- **Explicitly `NOT_RUN` / `UNVERIFIED`:**
  - Existing repository `pytest tests/ -q` (`pytest` not installed in bare system Python PATH; zero runtime or existing test files modified; baseline QA qualification tracked in `C001-B-R1` at `ee255d42`).
  - Integrated v2 runtime execution (`RIALU-000-R1`..`010`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, `C004-R1`).
  - Live Playwright + `axe-core` browser execution across `180` cells (Playwright/browsers and `RIALU-006` UI not yet present/integrated).
  - Installed coding-agent client qualification (`AGY`, `Codex`, `Claude Code`, `MCode`).
  - Manual WCAG 2.2 AAA AT review (`NVDA`/`Orca` + `VoiceOver`) and consenting human Stage B usability tasks (`UX-T01`–`T08`).

---

## 4. Overlap Audit, Limitations & Rollback Procedure

### 4.1 Non-Duplication & Overlap Audit
- **Shared v2 (`000-R1`..`010`, `AUDIT-001`, `COST-001`, `PROD-001`):** Zero runtime code forked or duplicated; `C005-R1` consumes `PROD-001` active-time accounting rules without duplicating its 4-arm comparative trial, and consumes `RIALU-000-R1` (`41656eb7`) contract parameters verbatim.
- **Sibling commercial/security branches (`C003-R1`, `C003-R2`, `C001-B-R1`, `C004-R1`):** Zero branch merges, zero sibling worktrees touched; `C003-R2` schedule correction ran concurrently and remained non-blocking for G0–G2 preparation.
- **Original `C002-R2` and `C003`–`C005`:** Remain strictly `parked` and untouched.

### 4.2 Key Limitations
1. **No Integrated Runtime Assurance:** All G1–G2 dry-runs exercised fake in-memory interfaces and disposable rehearsal SQLite schemas only. Live v1 production at `8ca353fc` still lacks private authority separation (`REM-02`–`05`), `RIALU-006` accessible five-palette UI (`REM-06`), hash-chained receipts (`REM-07`), and clean-room self-hosted packaging (`REM-09`).
2. **No WCAG 2.2 AAA Conformance Claim:** All `10/10` per-criterion manual checks (`AC-A11Y-01`–`10`) remain `UNVERIFIED`; automated token checks never substitute for human keyboard/screen-reader evaluation.
3. **No Commercial, Legal, or Demand Clearance:** `0 / 16+` `C002-R1` interviews completed; `BLK-IP-01`–`08` and `OD-A1`–`OD-A7` remain unresolved pending Irish IP counsel; `PRIV-HYG-01`–`06` remain under private off-Git owner custody.

### 4.3 Rollback Procedure
All deliverables are strictly additive files under `reports/commercial/RIALU-C005-R1/` and `tests/commercial/c005_r1/` confined to branch `commercial/c005-r1`. Zero existing repository files were edited. Full rollback is `git revert <commit-sha>` or resetting `commercial/c005-r1` to `e4b68e626d193bd706aa24e31e85b49cf8d66087` with zero impact on `main`, `dev/v2.0`, `commercial/readiness`, or any sibling branch.

---

## 5. Owner Decisions Required & Next Steps

1. **Review G0–G2 Preparation Deliverables (`C005-R1`):** Record `ACCEPTED` or `REVISION_REQUESTED` on the synthetic acceptance matrix, five-palette AAA criteria, automated HCI/UX harness plan, disposable DB rehearsal, runbook, and release gate ledger.
2. **Keep `C005-R1` G3–G4 Held Until Prerequisites Close:** Do not authorise `C005-R1` G3 until `INT-BLK-01`–`09` close (`RIALU-000-R1`, `AUDIT-001`, `C001-B-R1` disposition, `TIMIRE-SEC-001`, `RIALU-SEC-001`, shared v2 `006`/`008`/`009`/`010` or accepted equivalent, `C004-R1`, and explicit owner release of the pinned isolated integrated candidate).
3. **Preserve Original External Commercial Gates:** Keep external beta, customer distribution, pricing/licence changes, and outreach blocked behind `C002-R1` live interviews, `C002-R2` owner disposition, Irish IP counsel clearance (`BLK-IP-01`–`08`), `PRIV-HYG-01`–`06`, security clearance, manual WCAG 2.2 AAA evidence, and separate explicit owner authorisation.
