# RIALU-COST-001-PREP (G0/G0a) — Acceptance Matrix, Financial Taxonomy & Frozen Synthetic Oracle

**Fixture Pack:** `tests/cost_prep/fixtures/` (`COST-PREP-SYNTH-INVOICES-V1`, `COST-PREP-FLY-REPLAY-V1`, `anthropic_usage_fixture.csv`, `COST-PREP-ACCEPTANCE-RUBRIC-V1`)
**Frozen Date:** 2026-12-30
**Rounding Policy:** Integer minor units + `Decimal` `ROUND_HALF_EVEN` for FX conversion.

---

## 1. Ten-Category Financial Taxonomy Contract (G0)

Every cost/billing record in `RIALU-COST-001` MUST belong to an explicit, non-overlapping category so operators and downstream tools never conflate estimates, targets, actual invoices, or incomplete data:

| # | Category (`record_kind`) | Semantic Meaning | Non-Conflation Invariant |
| --- | --- | --- | --- |
| 1 | `billed_actual` | Authoritative provider invoice / statement line item | Never overwritten by `accrued_estimate`; immutable once recorded (corrected only via `historic_correction`) |
| 2 | `accrued_estimate` | Poller/spec-derived estimate prior to invoice issuance | Explicitly tagged as estimate + coverage + pricing/FX provenance; never summed with `billed_actual` for the same period |
| 3 | `budget` | Operator spending cap or threshold (monthly estate cap, `projects.cost_limit_hr`) | Control threshold only; never mutated by billing pollers |
| 4 | `payment` | Cash settlement / refund / credit application | Tracks cash flow (`settled`, `open`, `credit_applied`, `refunded`) distinct from accrued expense |
| 5 | `run_rate` | Extrapolated annualised spend from selected complete billing periods | Must explicitly list included complete months, excluded incomplete months, dates, and warn if `<3` complete months; distinct from actual YTD/trailing 12m |
| 6 | `credits_tax` | Discounts, promo/SLA credits, refunds, VAT/tax lines | Represented as explicit signed minor-unit lines; `gross + adjustments + tax == invoice_total` |
| 7 | `currency_fx` | Native ISO currency (`USD`, `EUR`, `GBP`) + dated FX (`rate`, `rate_date`, `source`) | Never sum heterogeneous native currencies raw; flag stale FX past 30-day threshold |
| 8 | `incomplete_unknown` | Missing period, partial export, failed poll, unreachable telemetry | Stored as `null`/`unknown` with explicit `coverage_reason`; **unknown is NEVER zero** |
| 9 | `allocation` | Mapping billed resources to stable project IDs (`direct`, `alias_resolved`, `rule_allocated`, `unmapped`) | Versioned rules (`alloc-rule-v1`); `sum(allocated) + unallocated == gross_billed`; separates `company`, `personal`, `shared`, `unattributed` |
| 10 | `historic_correction` | Credit memo / retroactive adjustment referencing prior `invoice_id` | Append-only ledger entry preserving original invoice verbatim while reconciling net period spend |

### Cost Domain Separation (Non-Double-Counting)
- **`hosting`:** Fly.io, Railway, Cloudflare, Domains (provider invoices + estimates).
- **`ai_api_account`:** Account-wide Anthropic Console CSV (`anthropic_usage`).
- **`ai_api_project_ground_truth`:** Per-project windowed Suim rollups (`project_spend`, wire contract `docs/suim-spend-rollup-receiver-prd.md` — **complements `anthropic_usage`, NEVER summed together**).
- **`energy_and_capex`:** Local Féith host electricity & hardware amortisation (used only in G3 optimisation net-savings analysis, never mixed into cloud invoice totals).

---

## 2. Frozen Synthetic Invoice Oracle (`COST-PREP-SYNTH-INVOICES-V1`)

All figures below are 100% synthetic and verified programmatically in `tests/cost_prep/test_g0_frozen_fixtures.py`:

| Invoice ID | Kind | Provider | Period | Coverage | Native Currency | Gross (minor) | Adjustments (minor) | Tax (minor) | Total Native (minor) | Dated FX -> EUR | Total EUR (minor) |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `INV-FLY-2026-09` | `billed_actual` | `fly.io` | `2026-09` | `complete` | `USD` | `6200` (`$62.00`) | `-200` (`-$2.00`) | `1380` (`$13.80`) | `7380` (`$73.80`) | `0.9000` (`2026-09-30`) | `6642` (`€66.42`) |
| `INV-FLY-2026-10` | `billed_actual` | `fly.io` | `2026-10` | `complete` | `USD` | `7000` (`$70.00`) | `0` | `1610` (`$16.10`) | `8610` (`$86.10`) | `0.8800` (`2026-10-31`) | `7577` (`€75.77`) |
| `INV-FLY-2026-10-CORR1` | `historic_correction` | `fly.io` | `2026-10` | `complete` | `USD` | `0` | `-500` (`-$5.00`) | `-115` (`-$1.15`) | `-615` (`-$6.15`) | `0.8800` (`2026-11-05`) | `-541` (`-€5.41`) |
| `INV-DOM-2026-10` | `billed_actual` | `domains` | `2026-10` | `complete` | `GBP` | `1500` (`£15.00`) | `0` | `0` | `1500` (`£15.00`) | `1.1800` (`2026-10-31`) | `1770` (`€17.70`) |
| `INV-CF-2026-10` | `billed_actual` | `cloudflare` | `2026-10` | `complete` | `EUR` | `150` (`€1.50`) | `0` | `35` (`€0.35`) | `185` (`€1.85`) | `1.0000` (`IDENTITY`) | `185` (`€1.85`) |
| `INV-FLY-2026-11-INCOMPLETE` | `incomplete_unknown` | `fly.io` | `2026-11` | `incomplete` | `USD` | `720` (`$7.20`) | `0` | `null` | **`null` (unknown)** | `null` | **`null` (unknown)** |

### Frozen Reconciliation & Run-Rate Assertions
- **Net Fly.io `2026-10` (post-correction):** `8610 + (-615) = 7995` USD minor (`$79.95`); `7577 + (-541) = 7036` EUR minor (`€70.36`).
- **Complete Estate YTD (EUR, dated FX):** `6642 + 7577 - 541 + 1770 + 185 = 15633` EUR minor (`€156.33`).
- **Fly.io Annualised Run-Rate:**
  - Included complete periods: `["2026-09", "2026-10"]` (`2` months; warning: `< 3 complete months`)
  - Excluded incomplete period: `["2026-11"]` (`INV-FLY-2026-11-INCOMPLETE`)
  - Two-month net EUR: `6642 + 7036 = 13678` minor (`€136.78`) -> monthly average `6839` minor (`€68.39/mo`) -> annualised run-rate `82068` minor (`€820.68/yr`).
- **Gross Allocation Reconciliation (`alloc-rule-v1`: `synth-shared-db` split 60% alpha / 40% beta):**
  - `INV-FLY-2026-09`: `proj-synth-alpha` `1500` (`900 + 600`) + `proj-synth-beta` `3550` (`3150 + 400`) + `proj-synth-archive` `950` (`750 vol + 200 ipv4`, suspended) + `unallocated` `200` = **`6200`** (`0` drift).
  - `INV-FLY-2026-10` *(with alias `synth-api` -> `synth-api-v2`)*: `proj-synth-alpha` `2016` (`1116 + 300 + 600`) + `proj-synth-beta` `3900` (`3500 + 400`) + `proj-synth-archive` `950` + `unallocated` `134` = **`7000`** (`0` drift).
- **Stale FX Detection:** Hardcoded March 2026 `USD_TO_EUR = 0.92` (`2026-03-15`) has age `290` days on `2026-12-30` (`> 30` day threshold -> `stale: true`).

---

## 3. Gate-by-Gate Acceptance Matrix (`G0`/`G0a` Executed; `G1`–`G6` Held)

| Gate | Scope | Status in Prep | Required Acceptance Evidence |
| --- | --- | --- | --- |
| **G0** | Inventory, baseline parity, frozen synthetic invoices & acceptance rubric | **PASS** | Baseline receipt verified (`2135f11c`), delta from `AUDIT-001` verified (`0` runtime diff), baseline coverage measured (`poll_fly_billing` `0%`), 4 frozen fixture files + 8 green G0 tests passing |
| **G0a** | Offline defect reproduction (`DEF-COST-01..08`, `DEF-DB-01`), safe replay harness, compatibility & separated red/green suites | **PASS** | All 9 defects reproduced in `test_g0a_baseline_reproduction.py`, legacy schema & consumer compatibility proven in `test_g0a_baseline_compatibility.py`, 11 target invariants frozen in `desired_invariants_red.py` (all 11 FAIL RED against unmodified baseline, not auto-collected by `pytest tests/`) |
| **G1** | Multi-currency invoice import, credits/tax, correction ledger, idempotency, unknown preservation | **HELD** | Pending accepted `RIALU-001`/`005`/`006` + owner release; must turn `desired_invariants_red.py` (`DEF-COST-01..07`, `DEF-DB-01`) GREEN |
| **G2** | Resource mapping (shared/unmapped/renamed/suspended), YTD vs run-rate, stale FX & incomplete-period warnings | **HELD** | Pending G1; must reconcile `COST-PREP-SYNTH-INVOICES-V1` to 0 minor-unit drift |
| **G3** | Idle/oversized/persistent-charge detection + read-only optimisation proposals | **HELD** | Pending `RIALU-005` telemetry & Timire `P06a` reservations; no state changes or automatic shutdown |
| **G4** | Budget alerts, spike detection, WCAG 2.2 AAA UI reconciliation (`DEF-COST-08`/`08b`), Suim coexistence | **HELD** | Pending `RIALU-006` UI + `RIALU-004` scoped read-only MCP; must turn `DEF-COST-08`/`08b` GREEN |
| **G5** | Security/privacy review, regression proof, live read-only qualification readiness | **HELD** | Pending accepted `RIALU-000-R2` & `RIALU-008` boundaries; prove zero public billing disclosure |
| **G6** | Reproducible fixture demo, full evidence pack, owner decisions | **HELD** | Live billing qualification remains a separate explicit owner approval |
