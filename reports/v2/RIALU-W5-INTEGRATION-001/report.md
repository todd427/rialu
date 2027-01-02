# RIALU-W5-INTEGRATION-001 — Canonical Non-Privileged Baseline Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-W5-INTEGRATION-001.md](../../../briefs/RIALU-W5-INTEGRATION-001.md) (`Status: done`)  
**Execution Branch:** `integration/rialu-w5-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w5-integration-001` (Poppy, CPU-only Linux x86_64)  
**Wave 6 Registration Commit:** `56baa8e5a34fee028e38848f97ce53c6d833bf19` (`origin/dev/v2.0-wave6-spec`)  
**Clean Raw Merged Candidate Commit (G1):** `1227ae0cff8fba187d327c65915c2d33231def09` (`tree 0a856d378d44d81d4e62a8496ca9b41a12665f8e`)  
**Exact Tested Candidate Commit (G1/G2):** `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` (`tree 206978abfeb9779adbfe43b459611369b1b4532a`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(canonical non-privileged persistence & alias baseline candidate ONLY — NOT accepted authority, NOT final parity, NOT production migration/deployment)*  
**Owner Acceptance & Explicit `RIALU-002`/`RIALU-005` Release:** **`PENDING`**

> **BOUNDED CANONICAL NON-PRIVILEGED SCOPE NOTICE:** This candidate combines accepted provisional W4 integration (`2d679605`) with accepted `RIALU-001-R2` temporal alias corrections (`0112d887` / tested `0dcc0cdd`) on exact Wave 6 registration `56baa8e5`. It achieves **`598/598`** clean reconciled regression (`602/602` including 4 W5 checks), preserves default 23-table v1-only startup, all six pinned migration checksums, zero new HTTP/WS/MCP routes, zero runtime `tools.v2_policy` imports, inert DEC-001 authority denial, and SQLite `CHECK (authority_conferred = 0)` held-proposal enforcement. It does **NOT** merge `RIALU-000-R3` (unaccepted `RIALU-000-R2` `2.2.0` stays isolated offline alongside its 20 frozen RED review findings, 2 W3 authority probes, and 11 COST reds). One pre-documented downstream defect (`DEF-W5-BACKFILL-01`, recorded in accepted `RIALU-001-R2` §6(3) & `docs/v2/data-model.md` §3.4) was empirically verified during dry-run repeated backfill after rename: `sync_legacy_backfill` fails closed with `AliasConflictError` (zero stale/duplicate aliases, zero corruption, zero impact on non-rename `002`/`005` scope; hard prerequisite hold before `RIALU-003`/`004`/`009`). Neither `RIALU-002` nor `RIALU-005` is started here.

---

## 1. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin, Preflight & Reproduce** | **`PASS`** | Verified Poppy headroom (`24` cores, `58 GiB` available RAM, `2.4 TB` free disk), clean isolated worktree `/home/Projects/rialu-wt-w5-integration-001`, all 6 sibling worktrees clean/untouched, offline isolated virtualenv `/tmp/rialu-w5-integration-001-venv` (`Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0`), `TZ=UTC`, `RIALU_TEST=1`, zero live services/credentials. Verified all pinned SHAs, trees, ancestry, report-only delta (`0dcc0cdd..0112d887`), and exclusion of `RIALU-000-R3`. Independently reproduced both prior suites on detached disposable worktrees: W4 `2d679605` = **`582/582`** (`24.00s`), `001-R2` `0dcc0cdd` (`tree 728f925e`) = **`526/526`** (`19.57s`). Froze hypothesis `582 + 16 = 598`. |
| **G1 — Reconcile Isolated Candidate** | **`PASS`** | From exact registration `56baa8e5`, merged `--no-ff` W4 tip `2d679605` (`93c16b7e`, 0 conflicts) then `001-R2` tip `0112d887` (`1227ae0c`, `tree 0a856d37`, 0 conflicts). Confirmed `R3` absent from ancestry and M1..M2 delta contains solely the 6 accepted `001-R2` files. Raw merged suite reproduced exact **`597 passed, 1 failed`** (`test_w4_int_05` ONLY, asserting old closed-alias fallback). Narrowly reconciled ONLY `test_w4_int_05` block 1 to verify corrected expired/future non-resolution, half-open `[from, to)` historical bounds, and `AliasAmbiguityError`, while preserving all unrelated assertions and retaining the pre-reconciliation file at `2d679605`/`1227ae0c`. Inspected W3 parity diagnostic `test_w3_int_07` and preserved all 11 receipt/Grant parity gaps + missing `launch_uncertain` untouched. Reconciled pre-W5 run: **`598 passed, 0 failed`** (`21.09s`). Zero runtime source edits. |
| **G2 — Full Qualification & Boundary Regression** | **`PASS`** | Final unfiltered suite (`598` reconciled + `4` new `tests/w5_integration/` checks): **`602 passed, 0 failed, 0 skipped, 0 errors`** (`21.57s`, `12` pre-existing warnings, `0` new warnings). Subsets: `16/16` alias, `9/9` opt-in & checksums, `96/96` policy, `7/7` independent R2 green, Draft 2020-12 schema valid (`2.2.0`), stdlib-only `python3 -I` imports OK across all 3 orders. Separately invoked expected-RED probes: W3 **`1 passed, 2 failed`** (startup GREEN; 2 R2 authority reds), R2 review **`20 failed, 0 passed`**, COST **`11 failed, 0 passed`**, W5 backfill probe **`1 failed, 0 passed`** (`DEF-W5-BACKFILL-01`) — 100% genuine invariant failures, `0` crashes/setup errors. Verified 23-table v1 default, 51-table opt-in, all 6 exact checksums, numeric IDs, non-ASCII slugs, alias reuse, ms/us/tz boundaries, strict parser/corruption fail-closed, 4-thread concurrency, atomic rollback, mixed-format adapter, dry-run repeated backfill after rename (zero stale/duplicate aliases, fail-closed `DEF-W5-BACKFILL-01` recorded), zero new routes, zero runtime policy imports, inert DEC-001 `approved`/`revoked` denial, DB held-proposal CHECK, and isolated legacy control surfaces. |
| **G3 — Handoff & Stop** | **`PASS`** | Produced `manifest.md`, `report.md`, `readiness-matrix.md`, and `test-manifest.txt` (`637` exact nodeids) under `reports/v2/RIALU-W5-INTEGRATION-001/` as a report-only commit above tested commit `8b9fc59c`; marked `briefs/RIALU-W5-INTEGRATION-001.md` done; confirmed zero protected-path changes and `0` public-repo hygiene hits; pushed only `integration/rialu-w5-integration-001`, verified remote SHA == local HEAD, and stopped for owner review. |

---

## 2. Test Qualification & Before/After Reconciliation

### 2.1 Unfiltered Suite & Subset Progression (`TZ=UTC RIALU_TEST=1`)

| Stage / Suite | Command | Observed Result | Notes |
| --- | --- | --- | --- |
| **G0 Repro — W4 Tip (`2d679605`)** | `$PY -m pytest -q --tb=short` | **`582 passed, 0 failed`** (`24.00s`) | Detached disposable worktree; exact match |
| **G0 Repro — `001-R2` Tested (`0dcc0cdd`)** | `$PY -m pytest -q --tb=short` | **`526 passed, 0 failed`** (`19.57s`) | Detached disposable worktree; exact match |
| **G1 Raw Merge (`1227ae0c`, pre-reconciliation)** | `$PY -m pytest -q --tb=short` | `597 passed, 1 failed` (`22.63s`) | ONLY `test_w4_int_05` failed (`assert None == 'prj_synth_closed_only'`) |
| **G1 Reconciled Pre-W5 Full Suite** | `$PY -m pytest -q --tb=short` | **`598 passed, 0 failed`** (`21.09s`) | Exact match to frozen hypothesis (`582 + 16 = 598`, `0` overlaps) |
| **G2 Final Full Suite (`8b9fc59c`, incl. `+4` W5 checks)** | `$PY -m pytest -q --tb=short` | **`602 passed, 0 failed, 0 skipped, 0 errors`** (`21.57s`) | `598` reconciled merged baseline + `4` `tests/w5_integration/` checks; `12` baseline warnings (`0` new) |
| **16 Temporal Alias Cases** | `$PY -m pytest -q tests/v2/test_rialu_001_r2_temporal_aliases.py` | **`16 passed`** (`0.96s`) | All `001-R2` temporal alias integrity & concurrency tests green |
| **9 Opt-In & Checksum Cases** | `$PY -m pytest -q tests/v2/test_rialu_001_r1_opt_in_migrations.py` | **`9 passed`** (`0.64s`) | Default 23-table v1 startup, explicit opt-in, concurrency, rollback, tamper checks |
| **96 Policy Subset** | `$PY -m pytest -q tests/v2/test_policy_contract.py tests/v2/test_g1_dispatch_and_claims.py tests/v2/test_g2_*.py tests/v2/test_g3_*.py tests/v2/test_g4_emergency_recovery.py tests/v2/test_g5_revised_defaults.py tests/v2/test_rialu_000_r2_*.py` | **`96 passed`** (`1.21s`) | 64 R1 + 32 R2 policy tests intact (`2.2.0` isolated offline model) |
| **7 Independent R2 Review Green Checks** | `$PY -m pytest -q tests/r2_review/test_r2_independent_verification.py` | **`7 passed`** (`0.50s`) | All independent R2 positive/baseline controls intact |
| **Draft 2020-12 Schema Validation** | `Draft202012Validator.check_schema` + `.validate(contract)` | **`PASS`** | `docs/v2/contracts/policy-v2.json` validates cleanly at `schema_version = 2.2.0` |
| **Stdlib-Only Imports (3 Orders)** | `/usr/bin/python3 -I` importing `tools.v2_policy`, `v2_records`, `v2_records.ids`, `slugs` | **`PASS`** | Zero third-party deps or circular import hazards across all 3 orders |

### 2.2 Before / After Diagnostic Reconciliation Record

| Test | Pre-Reconciliation (`2d679605` / `1227ae0c`) | Post-Reconciliation (`8b9fc59c`) | Reason & Preservation |
| --- | --- | --- | --- |
| `tests/w4_integration/test_w4_provisional_non_privileged_candidate.py::test_w4_int_05_remaining_holds_characterized_truthfully_without_silent_repair` | Block 1 asserted `resolve_alias(..., at_utc=None) == "prj_synth_closed_only"` (old W4 diagnostic characterizing open `001-R1` closed-alias fallback bug). Failed with `AssertionError: assert None == 'prj_synth_closed_only'` after merging accepted `001-R2`. | Block 1 updated to assert: expired alias returns `None` (`status == "expired"`), half-open `[from, to)` historical resolution (inclusive start, exclusive end), future alias returns `None` on current lookup (`status == "future"`), and overlapping history raises `AliasAmbiguityError`. Blocks 2–4 (contract `2.2.0`, R2 parity gap, red probe suite presence) retained verbatim. | Accepted `RIALU-001-R2` fixed closed-alias fallback. Old pre-reconciliation file preserved verbatim at pinned SHAs `2d679605` and `1227ae0c`. |
| `tests/w3_integration/test_w3_provisional_integration.py::test_w3_int_07_documented_semantic_parity_gaps_between_001_seam_and_r2_model` | Passed (`11` absent Grant fields + missing `launch_uncertain` claim state). | **Unchanged** — still passes truthfully. | Authority parity intentionally NOT advanced; true authority gaps preserved. |

---

## 3. Separately Invoked Expected-RED Defect Probes (Invariant vs Setup/Crash Audit)

All expected-RED probe files remain outside pytest auto-collection (`not test_*.py`), are never suppressed or marked `xfail`, and were explicitly executed at `8b9fc59c`:

| Suite | Command (`TZ=UTC RIALU_TEST=1`) | Result | Invariant Failure vs Setup/Collection Audit |
| --- | --- | --- | --- |
| **W3 Known-Defect Probes** (`tests/w3_integration/known_defect_probes_red.py`) | `$PY -m pytest -v --tb=line tests/w3_integration/known_defect_probes_red.py` | **`1 passed, 2 failed`** (`0.17s`) | `test_probe_red_001` **PASSED** (v1-only startup verified). Both R2 authority probes (`test_probe_red_r2_owner_confirmation_...`, `test_probe_red_r2_grant_minting_...`) failed with genuine `AssertionError` invariant violations (`allowed=True` where `False` required). **0 setup/collection/crash errors.** |
| **Frozen Independent R2 Review Red Suite** (`tests/r2_review/red_findings_r2_review.py`) | `$PY -m pytest -v --tb=line tests/r2_review/red_findings_r2_review.py` | **`20 failed, 0 passed`** (`0.07s`) | All **20/20** failed on genuine security invariant assertions (`19` `AssertionError` + `1` `pytest.raises(ValueError)` `DID NOT RAISE ValueError` in `test_rev_r2_07b`), faithfully preserving `REV-R2-01..08`. **0 setup/collection/crash errors.** |
| **COST-001-PREP Desired Invariants** (`tests/cost_prep/desired_invariants_red.py`) | `$PY -m pytest -v --tb=line tests/cost_prep/desired_invariants_red.py` | **`11 failed, 0 passed`** (`0.54s`) | All **11/11** failed on genuine `AssertionError` billing/deployment invariants (`DEF-COST-01..08b` + `DEF-DB-01`). **0 setup/collection/crash errors.** |
| **W5 Post-Rename Backfill Probe** (`tests/w5_integration/known_defect_probes_red.py`) | `$PY -m pytest -v --tb=line tests/w5_integration/known_defect_probes_red.py` | **`1 failed, 0 passed`** (`0.07s`) | Genuine `AliasConflictError` invariant failure reproducing `DEF-W5-BACKFILL-01` (pre-documented in accepted `001-R2` §6(3) & `docs/v2/data-model.md` §3.4). **0 setup/collection/crash errors.** |

---

## 4. Boundary Verification, Pinned Checksums & Recorded Finding (`DEF-W5-BACKFILL-01`)

### 4.1 Verified Non-Privileged & Persistence Invariants (`test_w5_int_01..04`)
1. **Default v1-only startup & opt-in migrations (`test_w5_int_01`):** `main.lifespan` / `init_db()` creates strictly **`23`** v1 tables. Explicit disposable opt-in `init_db(include_v2=True)` creates **`51`** tables and matches all **6 pinned migration checksums** byte-for-byte:
   - `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
   - `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
   - `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
   - `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
   - `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
   - `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6`
2. **Legacy compatibility & temporal alias matrix (`test_w5_int_01`, `test_w5_int_02`):** Verified legacy numeric IDs (`42`), non-ASCII names/slugs (`Dréacht Café α` / `dréacht-café`), exact microsecond/millisecond/timezone offset (`+02:00`, `-05:00`, `Z`, SQLite space) half-open boundaries, mixed-format safe read adapter (zero implicit rewrite), alias reuse & backdated-takeover rollback, strict parser rejection (`ValueError`), corruption fail-closed (`AliasHistoryCorruptionError`, `SlugHistoryCorruptionError`), 4-thread barrier contention (`1` winner, `3` `AliasConflictError`), and clean atomic migration rollback preserving all 23 v1 tables + rows + FK integrity.
3. **Route, authority & control-surface isolation (`test_w5_int_04`):** Exact **`87`** inherited HTTP paths, **`5`** inherited WebSocket endpoints, **`7`** inherited MCP tools (zero new routes/tools); static AST check confirms zero imports of `tools.v2_policy` across `main.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*.py`, `slugs.py`, and `v2_records/*.py`; `DEFAULT_INERT_AUTHORITY` fails closed (`SimulatedAuthorityDeniedError`) for both `approved` and `revoked` DEC-001 revisions; `v2_job_proposals` enforces SQLite `CHECK (authority_conferred = 0)` (`sqlite3.IntegrityError` on direct `UPDATE`) plus `HeldJobAuthorityError`; all legacy control surfaces remain explicitly marked `disposition == "isolate"` (`0` marked `retire`).

### 4.2 Recorded Finding: Dry-Run Repeated Backfill After Rename (`DEF-W5-BACKFILL-01`)
- **Empirical Observation (`test_w5_int_03` + `tests/w5_integration/known_defect_probes_red.py`):**
  1. After explicit opt-in `init_db(include_v2=True)` followed by `record_project_slug_rename(conn, pid, "synth-bf-new", changed_at="2026-06-01T00:00:00.000Z")`:
     - `backfill_project_slug_history(conn)` returns **`0`** (skips tracked project cleanly; zero duplicate rows).
     - `apply_v2_migrations(db_path, run_backfill_sync=False)` succeeds idempotently (`applied=[]`, `already_applied=5`, zero stale/duplicate aliases).
     - `sync_legacy_backfill(conn)` — and therefore repeated `init_db(include_v2=True)` / `apply_v2_migrations(..., run_backfill_sync=True)` — raises **`AliasConflictError`** (`interval [2026-01-01T00:00:00.000Z, None) overlaps existing [2026-06-01T00:00:00.000Z, None)`), because `v2_records/schema.py:174-182` unconditionally calls `register_alias(..., alias_kind="legacy_slug", alias_value=str(row["slug"]), valid_from_utc=created_utc)` without skipping projects that already have `v2_entity_aliases` `legacy_slug` history.
  2. **Data Integrity Verification:** Because `RIALU-001-R2` enforces savepoint rollback and interval-overlap rejection, repeated backfill **fails closed** with **zero stale aliases, zero duplicate aliases, zero implicit repair, and zero history corruption**. All current and historical lookups remain 100% accurate before and after.
  3. **Materiality & Hold Classification:**
     - **Not a new breach:** Pre-identified in accepted `RIALU-001-R2` (`reports/v2/RIALU-001-R2/report.md` §6(3) and `docs/v2/data-model.md` §3.4) because `v2_records/schema.py` was immutable in `001-R2` and remains immutable in `RIALU-W5-INTEGRATION-001`.
     - **Non-blocking for non-privileged `RIALU-002` / `RIALU-005`:** Neither track invokes `record_project_slug_rename()` or modifies `v2_records/schema.py` / `slugs.py`, and repeated `init_db(include_v2=True)` without slug renames remains 100% idempotent.
     - **Hard prerequisite blocker for `RIALU-003` / `RIALU-004` / `RIALU-009`:** Before external rename wiring or live migration/reconciliation is ever released, `sync_legacy_backfill` must skip `legacy_slug` registration for `project_uid`s that already have `v2_entity_aliases` `legacy_slug` history (tracked by `tests/w5_integration/known_defect_probes_red.py`).

---

## 5. Owner-Disposition Crosswalk (`docs/v2/owner-disposition-wave5-2026-12-30.md`)

| Disposition Item | Wave 5 Owner Requirement | Status on `integration/rialu-w5-integration-001` (`8b9fc59c`) |
| --- | --- | --- |
| **`RIALU-001-R2` (`0112d887` / `0dcc0cdd`)** | `ACCEPTED_INTERNAL_INTEGRATION`; integrate into W4 candidate; external rename wiring & live migration remain held | **Integrated cleanly (`0` conflicts)**; `16/16` alias tests green; external rename wiring & live migration remain **HELD** |
| **`RIALU-W4-INTEGRATION-001` (`2d679605`)** | `ACCEPTED_PROVISIONAL_NON_PRIVILEGED`; not canonical until alias reconciliation & review | **Integrated & reconciled** (`598/598` reconciled baseline + `4/4` W5 checks = `602/602`); candidate ready for owner review |
| **`RIALU-000-R3` (`7ba809a9`) & `RIALU-000-R3-REVIEW`** | Authority acceptance NOT granted; independent parallel review on Iris; do NOT merge R3 | **NOT merged** (`git merge-base --is-ancestor` = NO); unaccepted `R2 2.2.0` retained isolated offline with `20` frozen reds + `2` W3 probes |
| **`RIALU-002` & `RIALU-005`** | Remain `not-started`/held until clean reconciled baseline and explicit owner release; may then proceed without authority acceptance in non-privileged scope | **NOT started**; updated non-privileged interface & disjoint path-ownership matrix published in [readiness-matrix.md](readiness-matrix.md); explicit owner release **PENDING** |
| **`RIALU-003`/`004`/`009`, Timire G1, `GATE-008-PARITY-0`, `SEC-001`, `008`, `COST-001` G1–G6, live/prod/commercial** | All held; existing v1 deployments untouched; no merge to `main` | **All holds preserved** (`11/11` COST reds preserved, `DEF-W5-BACKFILL-01` logged as `003`/`004`/`009` blocker, zero live/prod/main edits) |

---

## 6. Hygiene, Limitations, Rollback & Recommendation

- **Public-Repository Hygiene:** Automated scan across all added/modified files (`1227ae0c..HEAD`) for RFC1918/Tailscale IPs, personal emails, live keys/tokens, or private credentials returned **`0` hits**. All tests use synthetic IDs (`synth-*`) and disposable temp SQLite databases.
- **Limitations:** Strictly CPU-only offline qualification (`RIALU_TEST=1`, `TZ=UTC`, scheduler disabled, synthetic transports). Zero live databases, production services, host SSH/PTYs, or external APIs were touched. The `12` pytest warnings match canonical baseline `2135f11c` verbatim.
- **Rollback Procedure:**
  - Keep raw clean merge only: `git reset --hard 1227ae0cff8fba187d327c65915c2d33231def09`
  - Discard entire W5 integration branch: delete `integration/rialu-w5-integration-001` locally and remotely and remove `/home/Projects/rialu-wt-w5-integration-001` (`main`, `dev/v2.0`, and all 6 sibling worktrees remain untouched).
- **Recommendation & Verdict:**
  - **Engineering Verdict:** **`PASS_ENGINEERING`**
  - **Recommendation:** Recommend **`8b9fc59c4e8dfecc254e9e7e46a498cf1187beff`** (`tree 206978abfeb9779adbfe43b459611369b1b4532a`, report tip on `integration/rialu-w5-integration-001`) as the **canonical non-privileged baseline candidate** for owner acceptance and later **explicit separate release** of strictly non-privileged `RIALU-002` and read-only `RIALU-005`, subject to:
    1. Owner acceptance of this candidate and explicit separate release of `RIALU-002`/`RIALU-005` under the disjoint path-ownership rules in [readiness-matrix.md](readiness-matrix.md);
    2. Retaining `DEF-W5-BACKFILL-01` as a mandatory pre-release fix before `RIALU-003`/`RIALU-004` external rename wiring or `RIALU-009` live migration;
    3. Retaining all authority, privileged control, `COST-001`, production migration, and commercial holds until independently reviewed & accepted `RIALU-000-R3` and formal parity verification.
  - **Stopped cleanly for owner review.** No merge to `main`, no deployment, no live migration, and neither `RIALU-002` nor `RIALU-005` started.

### Companion Artifacts
- [manifest.md](manifest.md) — Pinned SHAs, G0 reproductions, G1 `--no-ff` merge chain, exact tested/report commits, and protected-path audit
- [readiness-matrix.md](readiness-matrix.md) — Updated non-privileged `RIALU-002`/`RIALU-005` interface, disjoint path-ownership matrix, and hold ledger
- [test-manifest.txt](test-manifest.txt) — Complete exact nodeid list (`602` auto-collected + `3` W3 probes + `20` R2 review reds + `11` COST reds + `1` W5 backfill probe = `637` total)
