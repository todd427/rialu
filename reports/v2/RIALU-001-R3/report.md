# RIALU-001-R3 — Post-Rename Backfill Idempotency & History Integrity Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-001-R3.md](../../../briefs/RIALU-001-R3.md) (`Status: done`)  
**Authority:** `docs/v2/owner-disposition-wave7-2026-12-30.md`  
**Execution Branch:** `dev/v2.0-rialu-001-r3`  
**Isolated Worktree:** `/home/Projects/rialu-wt-001-r3` (Tulip, CPU-only Linux x86_64, 24 cores, 125 GiB RAM / 99 GiB available)  
**Exact Tested Implementation Commit SHA:** `a2cd639db65cfcc12f6d62098190df1da739c325` *(tree `5af14f038c1e1a3fd0e34b8f5584559d1b1333c0`)*  
**Engineering Verdict:** **`PASS_ENGINEERING`**  
**Owner Acceptance & Subsequent Separate `RIALU-003`/`004`/`009` Release:** **`PENDING`** *(an engineering verdict never substitutes for owner acceptance; no live DB migrations, no external rename wiring, no workspace cross-merge, and no merge to `main` performed here)*

---

## 1. Pinned Inputs, Ancestry & Environment Verification (G0)

| Input / Milestone | Ref / Source | Verified Commit SHA | Tree / Ancestry Verification |
| --- | --- | --- | --- |
| **Wave 8 registration commit** | `origin/dev/v2.0-wave8-spec` | `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` | Branch start point for `dev/v2.0-rialu-001-r3`; excludes `002`, `005`, and `000-R4` |
| **Accepted W5 report tip** | `origin/integration/rialu-w5-integration-001` | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | Merged `--no-ff` (`0` conflicts); excludes `002`, `005`, and `000-R4` |
| **Accepted W5 tested commit** | `8a93f5e0~1` | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | Tree `206978abfeb9779adbfe43b459611369b1b4532a` exact match; `8b9fc59c..8a93f5e0` report-only delta (`5` files under `briefs/` and `reports/v2/RIALU-W5-INTEGRATION-001/`) |
| **Pre-fix merge base on R3 branch** | `dev/v2.0-rialu-001-r3~1` (pre-report) | `df3ac20c6bf46c39c9f807e8f3bae83fc25e2520` | Clean `--no-ff` merge of `8a93f5e0` into `bbb7ee26` |
| **Exact tested R3 implementation commit** | `dev/v2.0-rialu-001-r3` | `a2cd639db65cfcc12f6d62098190df1da739c325` | Tree `5af14f038c1e1a3fd0e34b8f5584559d1b1333c0` (`4` files changed) |
| **Report-only delta above tested commit** | `a2cd639d..HEAD` | *(commit publishing this report)* | Touches ONLY `briefs/RIALU-001-R3.md` and `reports/v2/RIALU-001-R3/*` |

- **Environment:** CPU-only Linux x86_64 (`24` cores, load `1.07`, `99 GiB` RAM available), offline isolated virtualenv `/tmp/rialu-001-r2-venv` (`Python 3.12.3`, `pytest 9.2.0`), `RIALU_TEST=1 TZ=UTC`, per-test disposable SQLite databases.
- **Worktree & Cross-Merge Isolation:** All 7 existing sibling worktrees verified clean and untouched. Verified `origin/dev/v2.0-rialu-002`, `origin/dev/v2.0-rialu-005`, and `origin/dev/v2.0-rialu-000-r4` are NOT ancestors of either `bbb7ee26` or `8a93f5e0` (nor of `dev/v2.0-rialu-001-r3`). Zero live DBs, zero credentials, zero network calls outside Git.

---

## 2. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin and Reproduce** | **`PASS`** | Verified all pinned SHAs, tree `206978ab`, report-only W5 delta, absence of `002`/`005`/`R4` merges, CPU headroom, clean siblings, and all 6 pinned checksums. Reproduced unfiltered **`602 passed, 0 failed`** (`25.55s`) and explicit `tests/w5_integration/known_defect_probes_red.py` **`1 failed`** (`AliasConflictError` reproducing `DEF-W5-BACKFILL-01`). Audited W5 report §4.2, `001-R2` report §6, `docs/v2/data-model.md` §3.4, `v2_records/schema.py`, `migrations.py`, `ids.py`, `slugs.py`, `repository.py`, and all call sites. Froze 22 new tests in `tests/v2/test_rialu_001_r3_backfill_idempotency.py` pre-fix: **`18 failed, 4 passed`** (18 real defect/integrity/atomicity failures + 4 controls). |
| **G1 — Narrow Backfill Fix** | **`PASS`** | Narrowly updated ONLY `v2_records/schema.py` (`sync_legacy_backfill` + private validation helpers); zero edits to `slugs.py`, `v2_records/ids.py`, `v2_records/migrations.py`, `db.py`, migration SQL, or hook tags. Wrapped `sync_legacy_backfill` in `atomic_write_savepoint` (`BEGIN IMMEDIATE` + `SAVEPOINT`). Initial `legacy_slug` alias registered only when genuinely absent and `project_slug_history` has only the matching initial un-renamed row; existing `legacy_slug` history is strictly validated via parsed UTC `datetime`s (without blind skip, backdating, silent interval inference, or rewriting stored strings) against `projects`, `v2_projects`, `project_slug_history`, and global per-slug timelines. Preserved all 6 checksums verbatim and non-slug/deploy-link semantics unchanged. |
| **G2 — Verify Original Probe Green & Reconcile Obsolete Diagnostic** | **`PASS`** | Original frozen W5 probe `tests/w5_integration/known_defect_probes_red.py` **PASSED (`1 passed, 0 failed`, `0.07s`) byte-for-byte unchanged**. Narrowly reconciled ONLY block 3 of `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py::test_w5_int_03` (keeping nodeid and all other assertions intact; pre-reconciliation file preserved at `8a93f5e0` / `8b9fc59c`). All **22/22** new `RIALU-001-R3` tests pass. Full unfiltered suite: **`624 passed, 0 failed, 0 skipped, 0 errors`** (`27.28s`, `12` pre-existing warnings, `0` new warnings, `88%` coverage across `db`/`slugs`/`v2_records`). Separate frozen probes confirmed untouched: W3 **`1 passed, 2 failed`** (2 R2 authority reds), R2 review **`20 failed`**, COST **`11 failed`**, W5 backfill now **`1 passed`** (`0` crashes/setup errors). Stdlib-only `/usr/bin/python3 -I` imports passed across all 3 orders. |
| **G3 — Report and Stop** | **`PASS`** | Published this report and [test-manifest.txt](test-manifest.txt) (`659` exact nodeids) as a report-only commit above tested commit `a2cd639d`; updated `briefs/RIALU-001-R3.md` status to `done`; confirmed `0` public-repo hygiene hits and strictly allowed changed paths; pushed `dev/v2.0-rialu-001-r3`, verified remote SHA == local HEAD, and stopped for owner review. |

---

## 3. Before / After Test & Probe Matrix (`RIALU_TEST=1 TZ=UTC`)

### 3.1 Unfiltered Regression Suite & Targeted Suites

| Suite / Stage | Pre-Fix (`df3ac20c`) | Post-Fix (`a2cd639d`) | Notes |
| --- | --- | --- | --- |
| **Unfiltered Baseline Suite** | **`602 passed, 0 failed`** (`25.55s`) | **`602 passed, 0 failed`** (incl. reconciled `test_w5_int_03`) | Zero dropped/suppressed assertions |
| **New `RIALU-001-R3` Frozen Suite** (`tests/v2/test_rialu_001_r3_backfill_idempotency.py`) | **`18 failed, 4 passed`** (`0.94s`) | **`22 passed, 0 failed`** | All 18 real defect/integrity/rollback failures turned green alongside 4 controls |
| **Total Unfiltered Suite (`pytest -q`)** | `602 passed` (before R3 suite) | **`624 passed, 0 failed, 0 skipped, 0 errors`** (`27.28s`) | `12` pre-existing warnings (`0` new); `88%` total coverage (`v2_records/schema.py`: `87%`) |
| **Stdlib-Only Imports (`/usr/bin/python3 -I`)** | — | **`PASS` (3/3 orders)** | Zero circular import hazards across `slugs`, `v2_records`, `v2_records.ids`, `v2_records.schema` |

### 3.2 Pre-Fix (`df3ac20c`) vs Post-Fix (`a2cd639d`) Manifestations on Frozen R3 Tests

| Test / Scenario | Pre-Fix (`df3ac20c`) | Pre-Fix Failure Manifestation | Post-Fix (`a2cd639d`) |
| --- | --- | --- | --- |
| `test_r3_control_never_renamed_initial_import_opt_in_table_counts_and_six_checksums` | **PASSED (control)** | Positive control (23 vs 51 tables, 6 checksums, never-renamed sync) | **PASSED** |
| `test_r3_repeat_backfill_after_single_and_multiple_renames_with_exact_half_open_boundaries` | **FAILED (RED)** | `AliasConflictError` backdating `slug-v2` to `2026-01-01` | **PASSED** |
| `test_r3_slug_reuse_and_reacquisition_across_projects_on_repeat_sync` | **FAILED (RED)** | `AliasConflictError` backdating `geall-watchdog` to `2026-01-01` | **PASSED** |
| `test_r3_mixed_precision_timezones_and_non_ascii_names_and_slugs_preserved` | **FAILED (RED)** | `AliasConflictError` backdating `dreacht-cafe` to `2026-01-10T08:00:00.000123Z` | **PASSED** |
| `test_r3_new_legacy_project_on_repeat_sync_preserves_stable_ids_decisions_and_deploy_links` | **FAILED (RED)** | `AliasConflictError` backdating `core-svc-v2` to `2026-01-01` | **PASSED** |
| `direct_v1_slug_drift` | **FAILED (RED)** | **DID NOT RAISE** — silently backdated drifted v1 slug to `created_at` | **PASSED** (fails closed atomically) |
| `absent_aliases_with_renamed_slug_history` | **FAILED (RED)** | **DID NOT RAISE** — silently backdated renamed slug to `created_at` | **PASSED** (fails closed atomically) |
| `backdated_new_project_overlapping_retired_slug` | **FAILED (RED)** | Partial write leaked project 2 into `project_slug_history` without rollback | **PASSED** (fails closed + rolled back) |
| `closed_only_alias_no_open`, `divergent_boundary_timestamp`, `missing_alias_row_after_rename`, `missing_initial_interval_both_tables`, `internal_gap_in_project_timeline`, `inverted_slug_history_interval`, `two_simultaneous_open_slugs_same_project`, `orphaned_aliases_without_v2_project` (8 scenarios) | **FAILED (RED)** | Failed with wrong error (`AliasConflictError` from blind backdating) instead of integrity corruption/ambiguity checks | **PASSED** (exact corruption/ambiguity exceptions, zero DB mutation) |
| `malformed_alias_timestamp`, `overlapping_duplicate_alias_same_project`, `conflicting_legacy_project_id_mapping` (3 scenarios) | **PASSED (control)** | Already rejected by `RIALU-001-R2` `register_alias` checks | **PASSED** |
| `test_r3_atomic_rollback_on_mid_write_injected_failure_and_mid_sync_corruption` | **FAILED (RED)** | `AliasConflictError` on Project 1 before reaching Project 2/3; no function-level savepoint | **PASSED** (all-or-nothing rollback verified) |
| `test_r3_concurrent_repeat_backfill_after_renames_and_new_legacy_projects` | **FAILED (RED)** | `AliasConflictError` on renamed projects under concurrent waves | **PASSED** (4-thread barrier races clean) |
| `test_r3_preserves_checksums_and_clean_rollback_after_post_rename_sync` | **FAILED (RED)** | `AliasConflictError` on repeat opt-in after rename | **PASSED** |

### 3.3 Separately Invoked Frozen Probes Audit (`a2cd639d`, Byte-for-Byte Immutable)

Verified `git diff 8a93f5e0 -- tests/w5_integration/known_defect_probes_red.py tests/w3_integration/known_defect_probes_red.py tests/r2_review/red_findings_r2_review.py tests/cost_prep/desired_invariants_red.py` is **empty**:

| Frozen Probe File | Result at `a2cd639d` | Exact Manifestation & Classification |
| --- | --- | --- |
| **`tests/w5_integration/known_defect_probes_red.py`** | **`1 passed, 0 failed`** (`0.07s`) | **NOW GREEN (unchanged byte-for-byte)** — `DEF-W5-BACKFILL-01` closed |
| **`tests/w3_integration/known_defect_probes_red.py`** | **`1 passed, 2 failed`** (`0.18s`) | `test_probe_red_001` PASSED (v1-only default); 2 R2 authority probes failed with genuine `AssertionError` (`allowed=True` where `False` required). **0 setup/crash errors.** |
| **`tests/r2_review/red_findings_r2_review.py`** | **`20 failed, 0 passed`** (`0.10s`) | All 20/20 failed on genuine R2 authority security assertions (`19` `AssertionError` + `1` `DID NOT RAISE ValueError` in `test_rev_r2_07b`). **0 setup/crash errors.** |
| **`tests/cost_prep/desired_invariants_red.py`** | **`11 failed, 0 passed`** (`0.51s`) | All 11/11 failed on genuine `AssertionError` billing/deploy invariants (`DEF-COST-01..08b`, `DEF-DB-01`). **0 setup/crash errors.** |

### 3.4 Obsolete Diagnostic Reconciliation (`test_w5_int_03`)

- **File:** `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py::test_w5_int_03_dry_run_repeated_backfill_after_rename_no_stale_duplicates_and_records_fail_closed_defect`
- **Reconciliation:** Updated ONLY block 3 (`with pytest.raises(AliasConflictError): ...`) to assert idempotent success of `sync_legacy_backfill(conn)` (`slug_history_inserted == 0`, `v2_projects_inserted == 0`) and `db_mod.init_db(include_v2=True)`. All surrounding checks (`backfill_project_slug_history == 0`, `apply_v2_migrations(..., run_backfill_sync=False)`, exact alias/slug-history snapshots, expired/historical/current resolution) and `test_w5_int_01`, `02`, `04` remain preserved verbatim.
- **Historical Preservation:** Pre-reconciliation file remains preserved verbatim at pinned W5 SHA `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` (`8b9fc59c4e8dfecc254e9e7e46a498cf1187beff`).

---

## 4. Checksums, Integrity, Atomicity, Count Semantics & Preexisting Non-Slug Notes

### 4.1 All Six Preserved Migration Checksums (`8a93f5e0` == `a2cd639d`)

- `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
- `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
- `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
- `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
- `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
- `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6`

### 4.2 Integrity, Rollback & Concurrency Verification

- **Transactional Atomicity:** Wrapping the full body of `sync_legacy_backfill` (including `backfill_project_slug_history`) inside `atomic_write_savepoint(conn, "sp_sync_legacy_backfill")` guarantees:
  1. Concurrent direct callers (`isolation_level=None`) and concurrent `apply_v2_migrations` callers serialize via `BEGIN IMMEDIATE`; verified across two 4-thread barrier races with post-rename projects and newly inserted legacy projects (exactly 1 insert per new project, 0 errors, 0 duplicates).
  2. Any mid-sync corruption or injected SQLite `BEFORE INSERT ... RAISE(ABORT)` rolls back all earlier inserts in `project_slug_history`, `v2_projects`, `v2_entity_aliases`, and `v2_deploy_links` all-or-nothing, even when a caller catches the exception inside an open connection.
- **No Blind Skip / No Silent Repair:** Verified across 14 distinct failure scenarios that out-of-band `projects.slug` drift, closed-only aliases, absent aliases on renamed history, divergent timestamps, missing initial intervals, internal per-project timeline gaps, malformed/inverted rows, overlapping duplicates, conflicting `legacy_project_id` mappings, orphaned aliases, and backdated slug reuse all fail closed atomically without altering existing history.
- **Mixed-Format Read Preservation:** Verified preexisting SQLite space, `Z`, `+02:00`, `-05:00`, `+05:30`, and microsecond strings validate cleanly via `parse_utc` without rewriting stored historical strings.

### 4.3 Count Semantics & Preexisting Non-Slug Nuances (Documented Separately)

- **Count Semantics (`sync_legacy_backfill` return dict):**
  - `slug_history_inserted`: net new rows inserted into `project_slug_history`.
  - `v2_projects_inserted`: net new rows inserted into `v2_projects`.
  - `aliases_registered`: number of `register_alias()` calls executed — `+1` per project for `legacy_project_id`, `+1` per project for `legacy_slug` **only when genuinely absent and newly registered** (`+0` when existing valid `legacy_slug` history is validated and retained), plus `+1` per non-slug legacy row (unchanged). Note that `register_alias()` itself is an idempotent no-op on exact semantic matches, so `legacy_project_id` and non-slug rows count calls rather than net new inserts (preserving preexisting non-slug semantics).
  - `deploy_links_inserted`: net new rows inserted into `v2_deploy_links`.
- **Preexisting Non-Slug / Deployment Linking Nuances (Intentionally Unchanged):**
  1. `v2_deploy_links` matching (section 3 of `sync_legacy_backfill`) matches `deploy_history.service_name` against current `projects.slug`/`projects.name` only. Existing prior links remain immutable and stably bound to `v2_projects.project_uid` across renames and repeat syncs, but a brand-new post-rename `deploy_history` row bearing a retired historical slug will not be linked unless matched by `projects.name` (tracked for `RIALU-COST-001` / `RIALU-009` if historical service-name linking is later desired).
  2. Non-slug `legacy_alias_specs` (`machine_heartbeats` by `machine_name`, `decisions`, `sessions`, `milestones`, `worklog`, `agents`) continue to use unchanged `register_alias(..., valid_from_utc=normalize_utc(ts) or now)` semantics; multiple `machine_heartbeats` rows for the same `machine_name` with differing `received_at` timestamps would conflict under `RIALU-001-R2` overlap rules (though v1's heartbeat write path replaces per machine).

---

## 5. Changed Paths, Hygiene, Residual Risks & Reconciliation Plan

### 5.1 Strictly Allowed Changed Paths (`df3ac20c..HEAD`)

- **Tested Implementation Commit (`a2cd639d`):**
  - `v2_records/schema.py` — Narrow post-rename validation helpers and atomic savepoint in `sync_legacy_backfill` (zero migration SQL/checksum edits).
  - `tests/v2/test_rialu_001_r3_backfill_idempotency.py` *(new)* — 22 frozen G0/G2 tests.
  - `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py` — Narrowly reconciled `test_w5_int_03` block 3 only.
  - `docs/v2/data-model.md` — Relevant §3.5 amendment documenting post-rename backfill validation, atomicity, and count semantics.
- **Report-Only Commit (`a2cd639d..HEAD`):**
  - `briefs/RIALU-001-R3.md` — Status updated from `ready` to `done`.
  - `reports/v2/RIALU-001-R3/report.md` *(new)* — This qualification report.
  - `reports/v2/RIALU-001-R3/test-manifest.txt` *(new)* — Complete list of 659 exact nodeids.

**Verified Untouched Protected Paths:** `db.py`, `slugs.py`, `v2_records/ids.py`, `v2_records/migrations.py`, `v2_records/authority.py`, `v2_records/repository.py`, `v2_records/decision_seam.py`, `main.py`, `routers/*`, `mcp_server.py`, `poller.py`, `tools/v2_policy/*`, all frozen red probe files, and all prior reports.

- **Public-Repository Hygiene Scan:** `0` hits for RFC1918/Tailscale IPs, personal emails, private keys, or API/cloud tokens across all modified/added files.

### 5.2 Residual Risks & Limitations

1. **Offline CPU-Only Qualification:** Executed strictly on disposable SQLite fixtures under `RIALU_TEST=1 TZ=UTC`. No live databases, production services, or external rename routes were touched.
2. **Pre-existing Manual/Out-of-Band `projects.slug` Mutations on Live Stores:** Because `sync_legacy_backfill` fails closed on unexplained `projects.slug` drift or missing intervals, any future `RIALU-009` dry-run against a live database that had ad-hoc SQL slug edits before v2 history was enabled will intentionally halt for explicit operator reconciliation rather than silently rewriting history.
3. **Concurrent `init_db(include_v2=True)` Wrapper vs `apply_v2_migrations`:** `apply_v2_migrations` and direct `sync_legacy_backfill` on autocommit connections both acquire `BEGIN IMMEDIATE` with `busy_timeout=15000`; `init_db()`'s inner `init_v1_db()` uses `db.get_connection()`'s default 5-second SQLite timeout (unchanged in `db.py`).

### 5.3 Proposed Later Reconciliation Into Workspace Branch (NOT Performed Here)

Per `docs/v2/owner-disposition-wave7-2026-12-30.md`, `RIALU-001-R3` is intentionally isolated from the parallel Wave 8 workspace integration (`RIALU-W7-INTEGRATION-001`, which combines `002`/`005`). After owner acceptance of `RIALU-001-R3` (`a2cd639d`):
1. Merge `dev/v2.0-rialu-001-r3` (`--no-ff`) into the accepted post-W7 workspace integration branch in a dedicated reconciliation pass; expected zero merge conflicts because `RIALU-001-R3` touches only `v2_records/schema.py`, `tests/v2/test_rialu_001_r3_backfill_idempotency.py`, `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py::test_w5_int_03`, `docs/v2/data-model.md`, `briefs/RIALU-001-R3.md`, and `reports/v2/RIALU-001-R3/`.
2. Re-run the combined workspace regression suite + `tests/w5_integration/known_defect_probes_red.py` + all 6 checksum checks on the merged workspace candidate.
3. Only after owner acceptance of that reconciled baseline and **explicit separate release** may `RIALU-003` (HTTP rename routes), `RIALU-004` (MCP alias/rename queries), or `RIALU-009` (live migration dry-run/authorisation) be released.

### 5.4 Rollback & Handoff

- **Git Rollback:** Revert `a2cd639d` or discard `dev/v2.0-rialu-001-r3` locally and remotely and remove `/home/Projects/rialu-wt-001-r3` (`main`, `dev/v2.0`, W5 baseline, and all sibling worktrees remain untouched).
- **Verdict:** **`PASS_ENGINEERING`** — **`PENDING OWNER REVIEW`**. Stopped cleanly after branch push and remote SHA verification.
