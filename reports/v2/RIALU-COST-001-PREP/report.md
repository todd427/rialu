# RIALU-COST-001-PREP — G0 / G0a Billing Baseline, Defect Reproduction & Frozen Synthetic Fixture Report

**Brief:** [briefs/RIALU-COST-001-PREP.md](../../../briefs/RIALU-COST-001-PREP.md)
**Parent Brief (HELD):** [briefs/RIALU-COST-001.md](../../../briefs/RIALU-COST-001.md) *(remains `Status: ready`; G1–G6 held)*
**Wave 3 Contract:** [docs/v2/wave3-execution.md](../../../docs/v2/wave3-execution.md)
**PRD:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Date:** 2026-12-30
**Execution Host:** Tulip (CPU-only Linux x86_64, 24 cores, 62 GiB RAM, isolated worktree, disposable `/tmp` virtualenv)
**Execution Branch:** `research/rialu-cost-001-prep`
**Prep Brief Status:** `done` *(strictly for G0/G0a preparation; parent `RIALU-COST-001` G1–G6 remains open/held)*
**Engineering Verdict:** **`PASS_ENGINEERING`** (`G0: PASS`, `G0a: PASS`)
**Owner Review Status:** **`PENDING`**
**Live / Billing / Commercial Clearance:** **`NOT_CLEARED`** *(zero live billing calls, credentials, invoices, migrations, or production changes)*

> **Public Repository Hygiene Notice:** All invoices, accounts, organisation IDs, domains, tokens, and API payloads in `tests/cost_prep/` and `reports/v2/RIALU-COST-001-PREP/` are 100% synthetic. Zero real invoices, credentials, account IDs, personal expenses, or live infrastructure endpoints appear in any committed artifact.

---

## 1. Gate Verdicts & Pinned Canonical Baseline Verification

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Inventory, baseline parity, frozen synthetic fixtures & acceptance rubric** | **`PASS`** | Verified and pinned canonical Wave 3 baseline receipt `2135f11ca6516f7495f2c680c7817af7a6a90e5d` (`origin/integration/rialu-v2-baseline-w3`); verified exact Stage A/B trees and `0` runtime delta vs `AUDIT-001` (`ba00f941` / `fd6522ad`); measured baseline `477/477` pass (`poll_fly_billing` `0%` covered); froze 4 synthetic fixtures covering all 10 financial taxonomy categories and verified exact minor-unit/FX/allocation/correction/run-rate reconciliation (`8/8` green G0 tests). |
| **G0a — Offline defect reproduction (`DEF-COST-01..08`, `DEF-DB-01`), safe replay harness & red/green separation** | **`PASS`** | Built strictly network-free `httpx.MockTransport` replay harness with deny-by-default URL guard; reproduced all **9/9** defects (`DEF-COST-01..08` + `DEF-COST-08b` + `DEF-DB-01`, `0` disconfirmed, `0` unresolved); verified legacy 23-table schema preservation and existing consumer compatibility (`13/13` green G0a tests); froze **11** separated RED desired-invariant tests in `tests/cost_prep/desired_invariants_red.py` (all `11/11` FAIL RED on unmodified baseline, NOT auto-collected by `pytest tests/`). |
| **Parent G1–G6 (`RIALU-COST-001`)** | **`HELD`** | Out of scope for this prep brief. Zero production code, poller, DB, UI, router, shared test, or dependency edits made. |

### Pinned Baseline Receipt Verification (`G-base`)
- **Canonical Baseline Branch / SHA:** `origin/integration/rialu-v2-baseline-w3` @ `2135f11ca6516f7495f2c680c7817af7a6a90e5d`
- **Baseline Tree (`HEAD^{tree}`):** `d9c1de3205decb7d0244972757b660c77a40bb3d`
- **Pre-Receipt Parent Commit / Tree:** `24dac099301bbdf097da7b884317064a8b4e7c5b` / `7f943744ce42a24a3262bd0e01010d9ff7485ecf` *(sole diff `HEAD~1..HEAD` verified as `reports/v2/WAVE3-BASELINE/receipt.md`)*
- **Stage B Ancestor Commit / Tree:** `bc226738f83a04797f657d9c48924a729a3e8559` / `be49e868c01d40bbd49a9b511d75b0fcb6d043da` *(EXACT MATCH)*
- **Stage A Ancestor Commit / Tree:** `6cd55b3f84cd4d491adef926dc5a7c1772213969` / `b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3` *(EXACT MATCH)*
- **Verified Ancestors:** `8cef7d37`, `d92041e0`, `ba00f941` (`RIALU-AUDIT-001`), `0d2d503c`, `6b90a6da` (`origin/dev/v2.0-wave3-spec`)
- **Commercial Files in Baseline:** `0`

---

## 2. G0 Existing-Surface Inventory & Source Delta vs `RIALU-AUDIT-001`

Reusing accepted `RIALU-AUDIT-001` (`ba00f941`, rooted at `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`), `git diff --stat fd6522ad..2135f11c` across all billing/deployment runtime files (`poller.py`, `db.py`, `routers/{budget,deployments,usage,spend,export}.py`, `static/index.html`, `seed_config.py`) confirmed **zero runtime source delta** (`0` files changed). The only delta in billing-adjacent files is the accepted QA test-only commit `a191b2e9` updating date windows in `tests/test_usage.py` (`+123/-15`) and `tests/test_export.py` (`+21/-1`).

### Pinned Billing & Deployment Surfaces (`2135f11c`)
- **Pollers (`poller.py`):** `poll_flyio` (`L87`, 60s), `poll_railway` (`L160`, 60s), `poll_fly_billing` (`L244`, 3600s), `_upsert_budget` (`L315`), `run_all_now` (`L618`).
- **HTTP Routes (26 billing/deployment/export routes):**
  - `routers/budget.py` (13 routes): `GET/POST /api/budget`, `GET /api/budget/summary`, `POST /api/budget/refresh`, `PUT/DELETE /api/budget/{entry_id}`, `GET/POST /api/apis`, `PUT/DELETE /api/apis/{api_id}`, `GET /api/apis/{api_id}/projects`, `GET /api/apis/costs-by-project`, `POST /api/apis/map`.
  - `routers/deployments.py` (3 routes): `GET /api/deployments`, `GET /api/deployments/history`, `POST /api/deployments/refresh`.
  - `routers/usage.py` (5 routes): `POST /api/usage/import`, `GET /api/usage/{summary,daily,by-model,by-key}`.
  - `routers/spend.py` (3 routes, Suim contract pinned — read-only for COST-001): `POST /api/spend`, `GET /api/spend/{summary,recent}`.
  - `routers/export.py` (2 billing CSV routes): `GET /api/export/budget.csv`, `GET /api/export/usage.csv`.
- **SQLite Tables (8 billing/deployment tables inside 23 active v1 tables in `db.py`):** `budget`, `api_registry`, `api_project_map`, `api_usage`, `deployments_cache`, `deploy_history` *(0 writers)*, `anthropic_usage`, `project_spend` *(Suim)*, plus `projects.cost_limit_hr`.
- **Browser SPA (`static/index.html`):** Deployments panel (`L420-425`, `L1552-1603`), Budget & APIs panel (`L454-510`, `L1785-1865`).
- **Existing Tests:** `tests/test_budget.py`, `tests/test_deployments.py`, `tests/test_usage.py`, `tests/test_spend.py`, `tests/test_export.py`, `tests/test_db.py`.

---

## 3. Isolated Test Execution, Tool Versions & Coverage Evidence

### Tool Versions (Disposable `/tmp/rialu-cost-001-prep-venv`)
- `git 2.43.0`, `Python 3.12.3`, `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `pytest-cov 7.1.0`, `coverage 7.18.1`
- `fastapi 0.170.6`, `starlette 1.11.2`, `httpx 0.29.0`, `pydantic 2.14.4`, `APScheduler 3.11.4`, `foxxe-mcp 0.6.2`, `mcp 1.30.0`, `uvicorn 0.58.0`

### Commands & Observed Results

1. **Unmodified Baseline Suite (before adding `tests/cost_prep/`):**
   ```bash
   RIALU_TEST=1 python -m pytest tests/ --cov=poller --cov=routers.budget \
     --cov=routers.deployments --cov=routers.usage --cov=routers.spend \
     --cov=routers.export --cov=db --cov-report=term-missing -q
   ```
   - **Result:** `477 passed, 0 failed, 0 skipped, 0 errors` (`12` pre-existing warnings, `22.65s`, exit `0`).
   - **Confirmed baseline coverage gap:** `poller.py` `27%` (`poll_fly_billing` L248–312 & `_upsert_budget` L317–327 **`0%` covered**).

2. **Full Unfiltered Green Suite (with `tests/cost_prep/` added):**
   ```bash
   RIALU_TEST=1 python -m pytest tests/ --cov=poller --cov=routers.budget \
     --cov=routers.deployments --cov=routers.usage --cov=routers.spend \
     --cov=routers.export --cov=db --cov-report=term-missing -q
   ```
   - **Result:** **`498 passed, 0 failed, 0 skipped, 0 errors`** (`477` existing + `21` new green `tests/cost_prep/` tests; `12` pre-existing warnings; `20.06s`; exit `0`).
   - **`desired_invariants_red.py` NOT auto-collected:** Confirmed zero collection break and zero test suppression (`0` `xfail`, `0` `skip`).

3. **Separated RED Desired-Invariant Suite (explicit target invocation):**
   ```bash
   RIALU_TEST=1 python -m pytest tests/cost_prep/desired_invariants_red.py -v --tb=line
   ```
   - **Result:** **`11 failed, 0 passed, 0 skipped, 0 errors`** (exit `1`, `0.52s`) — every target desired invariant for `DEF-COST-01..08` (`+ 08b`) and `DEF-DB-01` fails RED cleanly against the unmodified baseline.

### Coverage Comparison (Before vs With Offline Replay Harness — Zero Production Edits)

| Module | Baseline Cover (`477` tests) | With `tests/cost_prep/` (`498` tests) | Key Change |
| --- | ---: | ---: | --- |
| `poller.py` | **27%** (`205` miss) | **59%** (`115` miss) | `poll_fly_billing`, `_upsert_budget`, `poll_flyio`, `poll_railway` exercised offline |
| `routers/budget.py` | **89%** (`15` miss) | **91%** (`12` miss) | `POST /api/budget/refresh` (`L100-101`) now covered |
| `routers/deployments.py` | 100% | 100% | Legacy compatibility confirmed |
| `routers/export.py` | 86% | 86% | `budget.csv` / `usage.csv` confirmed |
| `routers/spend.py` | 94% | 94% | Suim contract coexistence confirmed |
| `routers/usage.py` | 98% | 98% | `DEF-COST-07` before-state pinned |
| `db.py` | 94% | 94% | All 23 legacy tables preserved |
| **Combined 7-module total** | **64%** | **78%** | `+14` percentage points without any runtime edit |

---

## 4. Defect Reproduction Summary (`G0a`)

Full per-defect evidence, payloads, before-state outputs, and desired targets are recorded in [defect-matrix.md](defect-matrix.md). Summary:

- **Reproduced (9 / 9):** `DEF-COST-01`, `DEF-COST-02`, `DEF-COST-03`, `DEF-COST-04`, `DEF-COST-05`, `DEF-COST-06`, `DEF-COST-07`, `DEF-COST-08` *(plus secondary finding `DEF-COST-08b`: unnormalised annual rows and omitted active platforms on UI cards)*, and `DEF-DB-01` (`deploy_history` zero-writer).
- **Disconfirmed:** `0`
- **Unresolved:** `0`

---

## 5. No-Duplication Reuse Plan & Path Ownership / Dependencies

### Reuse-First Architecture for Parent `RIALU-COST-001` (G1–G6, Held)
1. **No parallel polling or duplicate app inventory:** Extend `poller.py` (`poll_fly_billing`, `poll_flyio`, `poll_railway`) in place; populate `deploy_history` (`DEF-DB-01`) directly from existing deployment pollers rather than adding a second deployment tracker.
2. **Additive billing ledger & provider-neutral adapters (`cost_adapters/`):** Store billed actuals, line items, adjustments, taxes, payments, dated FX rates, versioned allocation rules, and append-only estimate snapshots in additive tables linked to `RIALU-001` stable project/service IDs; preserve `budget` and `api_usage` legacy API compatibility via explicit adapters rather than silent currency reinterpretation.
3. **Preserve Suim wire contract untouched:** Read `project_spend` (`routers/spend.py`, `docs/suim-spend-rollup-receiver-prd.md`) read-only as per-project AI ground truth; display alongside account-wide `anthropic_usage` without summing the two.
4. **Extend existing Budget/Deployments UI (`static/index.html` / `RIALU-006`):** Fix `DEF-COST-08`/`08b` card reconciliation and extend the existing tab with estate totals, drill-downs, actual-vs-run-rate, and read-only optimisation queue — no second billing UI.

### Path Ownership & Cross-Brief Dependencies

| Track / Brief | Exclusive Write Paths | Interface / Dependency with `RIALU-COST-001` |
| --- | --- | --- |
| **`RIALU-COST-001-PREP` (this branch)** | `tests/cost_prep/*`, `reports/v2/RIALU-COST-001-PREP/*`, `briefs/RIALU-COST-001-PREP.md` | Zero overlap with Wave 3 siblings (`RIALU-000-R2`, `RIALU-001`) |
| **`RIALU-001` (Lily, Wave 3)** | `db.py` (`schema_migrations` + v2 tables), `slugs.py`, `v2_records/*`, `docs/v2/data-model.md` | Supplies stable project/service IDs & `schema_migrations` ledger consumed by `COST-001` G1; `RIALU-001` preserves `deploy_history` schema while `COST-001` owns its poller write path (`BUILD-001 A-01d`) |
| **`RIALU-000-R2` (Poppy, Wave 3) & `RIALU-008`** | `tools/v2_policy/*`, `docs/v2/contracts/*`, future `private_control/*` | Supplies accepted private authority & non-disclosure boundaries before any live billing credentials or G5 security sign-off |
| **`RIALU-005` (held)** | `agent/*`, `ws_hub.py`, `routers/machines.py` | Supplies utilisation/liveness telemetry required by `COST-001` G3 idle detection |
| **`RIALU-006` (held)** | `static/index.html` / WCAG 2.2 AAA UI | Coordinates `DEF-COST-08`/`08b` UI fix and accessible Infrastructure/Costs view in G4 |
| **`RIALU-COST-001` (parent, held)** | `poller.py`, `routers/budget.py`, `routers/deployments.py`, `routers/usage.py`, `cost_adapters/*`, `tests/test_cost_*.py`, `reports/v2/RIALU-COST-001/*` | G1–G6 held pending accepted `001`/`005`/`006` and applicable private authority contracts |

---

## 6. Limitations, Rollback & Owner Decisions

### Limitations
- **Offline synthetic verification only:** Zero live Fly.io, Railway, Cloudflare, Anthropic, or registrar endpoints were contacted. Real provider invoice CSV formats and live API pagination/rate cards require separate owner-authorised live read-only qualification later (parent G5/G6).
- **Browser JS runtime (`node` absent on Tulip):** `DEF-COST-08`/`08b` was verified by statically parsing the exact live `loadBudget()` JS function from `static/index.html` and evaluating its exact card expressions against real FastAPI `TestClient` payloads; full browser DOM / WCAG 2.2 AAA execution remains held for `RIALU-006` / `RIALU-COST-001` G4.
- **No runtime fixes applied:** All 9 defects remain live in the unmodified baseline by design of this prep brief.

### Rollback
Changes are strictly additive inside `tests/cost_prep/`, `reports/v2/RIALU-COST-001-PREP/`, and `briefs/RIALU-COST-001-PREP.md` on isolated branch `research/rialu-cost-001-prep` (`0` runtime/schema/router/UI/shared-test/dependency changes). Rollback is `git reset --hard 2135f11ca6516f7495f2c680c7817af7a6a90e5d` or deleting branch `research/rialu-cost-001-prep`.

### Deliverable Index
- [report.md](report.md) *(this report)*
- [defect-matrix.md](defect-matrix.md) *(full `DEF-COST-01..08`, `DEF-COST-08b`, `DEF-DB-01` before/after evidence)*
- [acceptance-matrix.md](acceptance-matrix.md) *(10-category taxonomy, frozen synthetic invoice oracle, G0–G6 gate matrix)*
- [test-manifest.txt](test-manifest.txt) *(exact list of frozen fixtures, 21 green prep tests, and 11 separated red desired-invariant tests)*
- `tests/cost_prep/` *(frozen JSON/CSV fixtures, `replay_harness.py`, green G0/G0a suites, and `desired_invariants_red.py`)*

### Owner Review / Next Decisions Requested
1. **Accept `RIALU-COST-001-PREP` (G0/G0a):** Confirm acceptance of the frozen synthetic fixtures, 10-category financial taxonomy, defect reproduction pack, and separated red/green harness as the pinned baseline input for future `RIALU-COST-001` G1–G6.
2. **Keep Parent `RIALU-COST-001` G1–G6 Held Until Prerequisites Land:** Maintain hold until `RIALU-001` (stable IDs + `schema_migrations`), `RIALU-005` (utilisation telemetry), `RIALU-006` (accessible UI), and accepted private authority boundaries (`RIALU-000-R2` / `RIALU-008`) are ready.
3. **Keep Live Billing Access & Spending Held:** No live credentials, billing API fetches, migrations, or optimisation actions are authorised by this prep report.
