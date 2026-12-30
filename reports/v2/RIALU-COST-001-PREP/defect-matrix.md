# RIALU-COST-001-PREP (G0a) — Billing & Deployment Defect Reproduction Matrix

**Pinned Baseline Commit:** `2135f11ca6516f7495f2c680c7817af7a6a90e5d` (`origin/integration/rialu-v2-baseline-w3`)
**Stage B Ancestor Tree:** `be49e868c01d40bbd49a9b511d75b0fcb6d043da`
**Execution Date:** 2026-12-30
**Harness:** Strictly offline `httpx.MockTransport` replay (`tests/cost_prep/replay_harness.py`) + FastAPI `TestClient` + live `static/index.html` AST/regex inspection. Zero network sockets, zero live credentials, zero runtime modifications.

---

## 1. Defect Disposition Summary

| Defect ID | Status | Source Location (`2135f11c`) | Before-State Reproduction (GREEN) | Desired Target Invariant (RED) | Target Owner / Gate |
| --- | --- | --- | --- | --- | --- |
| **`DEF-COST-01`** | **REPRODUCED** | `poller.py:262-266` (`poll_fly_billing`) | `test_repro_def_cost_01_suspended_and_dead_apps_zeroed_before_volume_poll` | `test_desired_def_cost_01_suspended_app_preserves_persistent_volume_charges` & `test_desired_def_cost_01_dead_app_orphan_volume_not_zeroed` | `RIALU-COST-001` G1/G2/G3 |
| **`DEF-COST-02`** | **REPRODUCED** | `poller.py:280-290` (`poll_fly_billing`) | `test_repro_def_cost_02_stopped_and_partial_machines_billed_full_month` | `test_desired_def_cost_02_stopped_machine_not_billed_full_month_compute` | `RIALU-COST-001` G1/G3 |
| **`DEF-COST-03`** | **REPRODUCED** | `poller.py:233-241,305`; `routers/usage.py:16-26` | `test_repro_def_cost_03_fixed_pricing_and_undated_fx_no_regional_provenance` | `test_desired_def_cost_03_dated_regional_pricing_and_fx_provenance` | `RIALU-COST-001` G1/G2 |
| **`DEF-COST-04`** | **REPRODUCED** | `db.py:98,114,141`; `poller.py:305`; `routers/budget.py:76-95,203`; `routers/export.py:73`; `seed_config.py:16-24`; `static/index.html:1798-1803` | `test_repro_def_cost_04_mixed_gbp_and_eur_summed_raw_as_eur` | `test_desired_def_cost_04_mixed_gbp_and_eur_not_summed_raw_as_eur` | `RIALU-COST-001` G1/G4 |
| **`DEF-COST-05`** | **REPRODUCED** | `poller.py:315-330` (`_upsert_budget`) | `test_repro_def_cost_05_upsert_overwrites_history_and_reactivates_inactive` | `test_desired_def_cost_05_billing_poll_preserves_estimate_history_and_inactive_flag` | `RIALU-COST-001` G1/G2 |
| **`DEF-COST-06`** | **REPRODUCED** | `poller.py:269-303`; `routers/budget.py:98-101` | `test_repro_def_cost_06_failed_machine_and_volume_polls_silent_degradation` | `test_desired_def_cost_06_failed_and_partial_polls_surface_coverage_and_preserve_volumes` | `RIALU-COST-001` G1/G2 |
| **`DEF-COST-07`** | **REPRODUCED** | `routers/usage.py:25-40,81,126,144,161`; `routers/export.py:86` | `test_repro_def_cost_07_anthropic_usage_writes_eur_into_cost_usd` | `test_desired_def_cost_07_usage_cost_usd_stores_true_usd_not_eur` | `RIALU-COST-001` G1/G4 |
| **`DEF-COST-08`** *(+ `08b`)* | **REPRODUCED** | `static/index.html:1794-1812` (`loadBudget`) | `test_repro_def_cost_08_budget_ui_cards_do_not_sum_to_total_all_in` | `test_desired_def_cost_08_budget_ui_cards_reconcile_to_total_all_in` & `test_desired_def_cost_08b_budget_ui_annual_period_and_other_platforms_reconcile` | `RIALU-COST-001` G4 / `RIALU-006` |
| **`DEF-DB-01`** | **REPRODUCED** | `db.py:162-172`; `routers/deployments.py:21-29`; `poller.py:34-62,87-226` | `test_repro_def_db_01_deploy_history_has_zero_writers_during_polls` | `test_desired_def_db_01_poller_writes_deploy_history_on_release_change` | `RIALU-COST-001` G1/G5 *(per BUILD-001 A-01d)* |

**Counts:** **9 reproduced** (`DEF-COST-01..08` + `DEF-DB-01`, plus secondary UI nuance `DEF-COST-08b`), **0 disconfirmed**, **0 unresolved**.

---

## 2. Detailed Before-State vs Desired Target Evidence

### `DEF-COST-01` — Suspended/Dead Apps Zeroed Before Persistent Resource Inspection
- **Scenario ID:** `SCEN-01-SUSPENDED-VOLUME` (`tests/cost_prep/fixtures/fly_replay_scenarios.json`)
- **Synthetic Input:** `synth-archive` (`status: "suspended"`, 50 GB volume = `$7.50/mo`, dedicated IPv4 = `$2.00/mo`) and `synth-legacy` (`status: "dead"`, 20 GB orphaned volume = `$3.00/mo`).
- **Observed Before-State:** `poller.py:262-266` writes `cost_gbp = 0.0`, `notes = "suspended — volume costs only"`, and executes `continue` before ever issuing `GET /v1/apps/{app}/volumes`. Replay trace confirms `0` calls to `/volumes` for both apps (`called_volumes_for(...) == False`).
- **Frozen Desired Target:** Always inspect persistent resources (volumes, snapshots, dedicated IPs) for suspended/dead apps and record non-zero persistent charges (`> $0.00`, e.g., `$7.50+` / `$9.50` for `synth-archive`, `$3.00` for `synth-legacy`) with explicit `accrued_estimate` provenance.

### `DEF-COST-02` — Machine Specs Billed as 100% Full-Month Compute Ignoring Runtime State
- **Scenario ID:** `SCEN-02-RUNTIME-STATES`
- **Synthetic Input:** Active app `synth-worker` with 3 machines: (1) `started` shared-1x/256MB (`$2.58/mo`), (2) `stopped` performance-2x/4096MB (`$94.80/mo` if billed 100%, `$0.00` compute when stopped), (3) `started` scale-to-zero shared-2x/512MB (`$5.16/mo` full vs `$1.03/mo` at 20% observed uptime).
- **Observed Before-State:** `poller.py:280-290` ignores `m["state"]` and runtime history completely, computing `$2.58 + $94.80 + $5.16 = $102.54/mo` (`94.34` written to `budget.cost_gbp`). The stopped performance machine alone injects a `$94.80` false overcharge.
- **Frozen Desired Target:** Exclude `stopped`/`suspended`/`destroyed` machines from running compute charges, weight scale-to-zero/partial runtime using observed state history or mark runtime provenance explicitly as upper-bound capacity estimate when uptime telemetry is absent.

### `DEF-COST-03` — Hardcoded Fixed Pricing & Undated `USD_TO_EUR = 0.92` Without Provenance
- **Scenario ID:** `SCEN-03-REGIONAL-DATED-FX`
- **Synthetic Input:** Two identical `performance-1x / 2048MB` machines in `iad` vs `gru` evaluated on `2026-12-30` (where March 2026 `USD_TO_EUR = 0.92` is `290` days old vs dated reference `0.85`).
- **Observed Before-State:** Both `synth-iad` and `synth-gru` produce identical `cost_gbp = 43.61` (`$47.40 * 0.92`). `budget` table has no `currency`, `native_amount`, `fx_rate`, `fx_date`, `region`, or `price_date` columns, and emits no stale-rate warning.
- **Frozen Desired Target:** Store native currency + minor-unit/Decimal amount, regional rate-card lookup with `price_effective_date`, dated FX (`fx_rate`, `fx_date`, `fx_source`), and explicit staleness indicators past configured threshold (30d).

### `DEF-COST-04` — Legacy `cost_gbp` Silently Mixes Genuine GBP and EUR-Converted Values
- **Scenario ID:** `SCEN-04-LEGACY-GBP-EUR`
- **Synthetic Input:** Seeded GBP annual domain (`platform="domains"`, `cost_gbp=5.09` GBP/yr) + Fly EUR-converted monthly estimate (`2.37` EUR/mo written into `budget.cost_gbp`).
- **Observed Before-State:** `GET /api/budget/summary` computes `2.37 + (5.09 / 12) = 2.79` and returns it as `monthly_platform_eur` (summing raw EUR + raw GBP without conversion; true EUR at `1.18 EUR/GBP` is `2.87`). `GET /api/export/budget.csv` aliases `cost_gbp AS cost_eur` with no `currency` column, exporting GBP `5.09` as `cost_eur=5.09`.
- **Frozen Desired Target:** Tag every cost record with explicit native ISO currency; never sum different currencies without dated FX conversion; preserve legacy `cost_gbp` API compatibility via an explicit additive migration / adapter rather than silent reinterpretation.

### `DEF-COST-05` — `_upsert_budget()` Overwrites Previous Estimates and Forces `active=1`
- **Scenario ID:** `SCEN-05-HISTORY-OVERWRITE`
- **Synthetic Input:** Two sequential polls for `synth-scaling` (poll 1: 1 shared machine `2.37`; poll 2: 2 performance machines `174.43`) plus an operator-deactivated row (`active=0`) for `synth-deactivated`.
- **Observed Before-State:** Poll 2 executes `UPDATE budget SET cost_gbp = ?, notes = ?, active = 1 WHERE id = ?`, permanently destroying poll 1's `2.37` estimate (table retains `1` row with frozen `created_at`) and silently re-activating `synth-deactivated` back to `active=1`.
- **Frozen Desired Target:** Persist timestamped append-only estimate snapshots (separate from operator `budget` targets and `billed_actual` invoices) and never overwrite manual budget targets or `active=0` operator state.

### `DEF-COST-06` — Failed Machine/Volume Polls Silently Leave Stale or Partial Estimates
- **Scenario ID:** `SCEN-06-INCOMPLETE-POLLS`
- **Synthetic Input:** Initial complete poll (`synth-stale-api = 4.75`, `synth-vol-drop = 16.17` including 100 GB volume = `$15.00/mo`), followed by a degraded poll where `synth-stale-api` and `synth-new-500` return HTTP `500` on `/machines`, and `synth-vol-drop` returns HTTP `200` on `/machines` + HTTP `503` on `/volumes`.
- **Observed Before-State:**
  - `POST /api/budget/refresh` returns HTTP `200 {"status": "ok", "message": "Billing refreshed"}` with zero error/coverage fields.
  - `synth-stale-api` retains `4.75` silently with no stale marker.
  - `synth-vol-drop` silently drops the `$15.00` volume and overwrites `16.17` -> `2.37` (compute-only) with zero partial indicator.
  - `synth-new-500` is silently omitted.
- **Frozen Desired Target:** Record explicit poll coverage (`complete` / `partial` / `failed` / `stale`) and error diagnostics; never overwrite a complete estimate with an understated partial estimate masquerading as complete; never equate unknown to zero.

### `DEF-COST-07` — `routers/usage.py:_estimate_cost()` Writes EUR into `anthropic_usage.cost_usd`
- **Scenario ID:** `tests/cost_prep/fixtures/anthropic_usage_fixture.csv`
- **Synthetic Input:** `1,000,000` input + `200,000` output tokens of `claude-sonnet-4-6` + `50` web searches = exact `$6.50 USD` (`$3.00 + $3.00 + $0.50`), plus Haiku `$0.80 USD` -> total `$7.30 USD`.
- **Observed Before-State:** `_estimate_cost()` multiplies `$6.50 * 0.92 = 5.98` (EUR) and writes `5.98` into `anthropic_usage.cost_usd`. `/api/usage/by-model`, `/by-key`, `/daily`, and `/api/export/usage.csv` expose `5.98` under field name `cost_usd`, while `/api/usage/summary` reports `month_cost_eur = 6.72` (`SUM(cost_usd)`). Meanwhile `project_spend.cost_usd` (Suim) stores true USD (`6.50`), creating conflicting currency semantics for identically named `cost_usd` columns in the same SQLite database.
- **Frozen Desired Target:** Store true USD (`6.50`) in `cost_usd`; compute EUR display totals via explicit dated FX conversion (`fx_rate`, `fx_date`, `fx_source`) without altering `project_spend`'s Suim contract.

### `DEF-COST-08` *(and `DEF-COST-08b`)* — Visible Summary Cards Do Not Reconcile to `Total all-in`
- **Scenario ID:** Live `static/index.html:loadBudget()` inspection + FastAPI `TestClient` payloads
- **Synthetic Input:** Fly `€10.00/mo`, Railway `€5.00/mo`, Domains `€12.00/yr` (`€1.00/mo`), Anthropic CSV `€6.72` current month, `api_usage` empty (`€0.00`).
- **Observed Before-State:**
  - `DEF-COST-08`: `static/index.html:1803` sets `b-api` to `summary.api_30d_eur` (`€0.00`) and `b-total` to `summary.total_eur` (`€16.00`), then line `1810` overwrites `b-api` with `uSummary.month_cost_eur` (`€6.72`) without recomputing `b-total`. Visible cards sum to `€10 + €5 + €0 + €6.72 = €21.72` while `Total all-in` shows `€16.00` (mismatch `+€5.72`; or `+€6.72` without the domain row).
  - `DEF-COST-08b` *(additional source finding)*: `b-fly`/`b-rail`/`b-cf` (`static/index.html:1795-1797`) do not divide `period === 'annual'` rows by `12` (so an annual `€120` Fly row renders as `€120.00` on the `/ month` card instead of `€10.00`), and non-listed active platforms (`domains`) are included in `b-total` without any visible card.
- **Frozen Desired Target:** Reconcile all visible summary cards and period normalisations to one authoritative currency-safe total, clearly distinguishing billed actuals, estimates, and AI usage sources without double-counting.

### `DEF-DB-01` — `deploy_history` Zero-Writer Defect *(COST-001 Ownership per BUILD-001 A-01d)*
- **Scenario ID:** `SCEN-DB-01-DEPLOY-HISTORY`
- **Synthetic Input:** Two sequential `poll_flyio()` polls (`v12` -> `v13` on `synth-api`) and two sequential `poll_railway()` polls (`abc1111` -> `def2222` on `synth-rail-web`).
- **Observed Before-State:** Static scan across all non-test `.py` files confirms `0` `INSERT INTO deploy_history` statements. After all 4 polls, `GET /api/deployments` reflects the latest state in `deployments_cache`, while `GET /api/deployments/history` returns `[]` (`0` rows).
- **Frozen Desired Target:** Preserve legacy `deploy_history` schema intact during prep; in parent `RIALU-COST-001`, emit idempotent release/deploy transition rows in `poller.py` (`poll_flyio` / `poll_railway`) linked to stable project/service IDs from `RIALU-001`.
