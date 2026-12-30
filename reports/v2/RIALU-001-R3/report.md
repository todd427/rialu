# RIALU-001-R3 — Post-Rename Backfill Idempotency & History Integrity Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-001-R3.md](../../../briefs/RIALU-001-R3.md) (`Status: done`)  
**Authority:** `docs/v2/owner-disposition-wave7-2026-12-30.md`  
**Execution Branch:** `dev/v2.0-rialu-001-r3`  
**Isolated Worktree:** `/home/Projects/rialu-wt-001-r3` (Tulip, CPU-only Linux x86_64, 24 cores, 52 GiB available RAM)  
**Wave 8 Registration Commit:** `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` (`origin/dev/v2.0-wave8-spec`)  
**Merged Accepted W5 Baseline Commit:** `d39e201016db129d025b9780f15854eb44c9882a` (`tree e4a8161973da50a9524d4c2e9acc08fba3daf2f3`)  
**Exact Tested Implementation Commit SHA:** `6d4443a10ac23bea4103f6f58aacdc3feca70d7a` (`tree 934dce6f5e96c048c246ba0fb10a71a5d849b2da`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(offline post-rename backfill correction ONLY — NOT owner acceptance, NOT workspace reconciliation, NOT `RIALU-003`/`004`/`009` release, NOT live migration)*  
**Owner Review & Separate `RIALU-003`/`004`/`009` Release:** **`PENDING`**

---

## 1. Pinned Inputs, Ancestry & Report-Only Delta

| Input / Milestone | Ref / Source | Verified Commit SHA | Tree / Ancestry Verification |
| --- | --- | --- | --- |
| **Wave 8 registration commit** | `origin/dev/v2.0-wave8-spec` | `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` | Branch start point for `dev/v2.0-rialu-001-r3` |
| **Accepted W5 report tip** | `origin/integration/rialu-w5-integration-001` | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | Merged `--no-ff` (`0` conflicts) into `d39e2010` |
| **Accepted W5 tested commit** | W5 tested ancestor | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | `tree 206978abfeb9779adbfe43b459611369b1b4532a`; verified ancestor of `8a93f5e0` with strictly report/brief-only delta (5 files) |
| **Pre-fix merged baseline** | `dev/v2.0-rialu-001-r3` (`HEAD~2` from report tip) | `d39e201016db129d025b9780f15854eb44c9882a` | `tree e4a8161973da50a9524d4c2e9acc08fba3daf2f3` |
| **Tested implementation commit** | `dev/v2.0-rialu-001-r3` (`HEAD~1` from report tip) | `6d4443a10ac23bea4103f6f58aacdc3feca70d7a` | `tree 934dce6f5e96c048c246ba0fb10a71a5d849b2da` |
| **Report-only tip commit** | `dev/v2.0-rialu-001-r3` (`HEAD`) | *(parent `6d4443a1`)* | Strictly report/brief-only delta (`briefs/RIALU-001-R3.md`, `reports/v2/RIALU-001-R3/report.md`, `reports/v2/RIALU-001-R3/test-manifest.txt`) |

- **Excluded Unrelated Branches (Verified NOT in Ancestry):** `RIALU-002` (`d3b889d3`), `RIALU-005` (`ce68d750`), and `RIALU-000-R4` (`742540e6`) are verified absent from both `bbb7ee26` and `8a93f5e0` (`git merge-base --is-ancestor` = NO). No cross-merge with `integration/rialu-w7-integration-001`.
- **Environment & Safety Boundary:** CPU-only Linux x86_64 (`tulip`, 24 cores, load `0.29`, 52 GiB available RAM), existing read-only virtualenv `/tmp/venv-rialu-w4-integration-001` (`Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0`), `TZ=UTC`, `RIALU_TEST=1`, disposable per-test SQLite stores only. All 5 sibling worktrees (`/home/Projects/rialu`, `rialu-000-r2-review`, `rialu-cost-001-prep`, `rialu-wt-005`, `rialu-wt-w4-integration-001`) verified clean (`0` dirty) before and after execution. Zero live DBs, credentials, or external network calls (except Git).

---

## 2. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin and Reproduce** | **`PASS`** | Verified all pinned SHAs, W5 tested tree `206978ab`, W5 report-only delta (`8b9fc59c..8a93f5e0`), absence of `002`/`005`/`R4`, 6 pinned checksums, CPU headroom, and clean siblings. Reproduced unfiltered **`602 passed, 0 failed`** (`22.32s`) and original explicit `tests/w5_integration/known_defect_probes_red.py` **`1 failed`** (`AliasConflictError`, genuine `DEF-W5-BACKFILL-01`). Audited W5 §4.2, 001-R2 §6, `docs/v2/data-model.md` §3.4, `v2_records/schema.py`, `migrations.py`, `ids.py`, `slugs.py`, `db.py`, `v2_records/repository.py`, and all call sites. Froze 27 synthetic tests in `tests/v2/test_rialu_001_r3_post_rename_backfill.py` pre-fix (`13 failed, 14 passed`). |
| **G1 — Narrow Backfill Fix** | **`PASS`** | Narrowly updated `v2_records/schema.py::sync_legacy_backfill` plus 3 private validation helpers (`_load_and_validate_project_slug_timeline`, `_load_and_validate_project_alias_timeline`, `_sync_project_legacy_aliases`). Zero edits to `slugs.py`, `v2_records/ids.py`, `v2_records/migrations.py`, `db.py`, or any migration SQL/checksum. Enforced `atomic_write_savepoint` (`BEGIN IMMEDIATE` + `SAVEPOINT`), strict UTC parsed-datetime validation, exact 1-to-1 `project_slug_history` <-> `v2_entity_aliases` correspondence, fail-closed corruption/ambiguity/inconsistency denial, and preservation of mixed-format rows, non-ASCII names/slugs, stable `project_uid`s, decisions, and deploy links. |
| **G2 — Verify Probe Green & Reconcile Diagnostic** | **`PASS`** | Verified `tests/w5_integration/known_defect_probes_red.py` byte-for-byte identical to `8a93f5e0` and now **`1 passed, 0 failed`** (`0.06s`). Pre-reconciliation full suite gave `628 passed, 1 failed` (`test_w5_int_03` ONLY). Narrowly reconciled ONLY block 3 + docstring of `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py::test_w5_int_03` (retaining all other assertions and preserving historical file at `8a93f5e0`/`8b9fc59c`). Final unfiltered suite on `6d4443a1`: **`629 passed, 0 failed, 0 skipped, 0 errors`** (`23.16s`, `12` pre-existing warnings, `0` new warnings; `89%` coverage across `db`/`slugs`/`v2_records`). Separate frozen probes: W5 backfill **`1 passed`**, W3 **`1 passed, 2 failed`**, R2 review **`20 failed`**, COST **`11 failed`** — 0 setup/crash errors. All 6 pinned checksums byte-for-byte unchanged; stdlib-only imports clean across all 3 orders. |
| **G3 — Report and Stop** | **`PASS`** | Amended `docs/v2/data-model.md` §3.4, published `reports/v2/RIALU-001-R3/report.md` and `test-manifest.txt` (`664` exact nodeids) as a report-only commit above tested commit `6d4443a1`, updated `briefs/RIALU-001-R3.md` status to `done`, confirmed strictly allowed changed paths and `0` public-repo hygiene hits, pushed `dev/v2.0-rialu-001-r3`, verified remote SHA == local HEAD, and stopped for owner review. |

---

## 3. Before / After Qualification & Frozen Probe Audit

### 3.1 Suite Progression (`TZ=UTC RIALU_TEST=1`)

| Stage / Suite | Command | Observed Result | Notes |
| --- | --- | --- | --- |
| **G0 Baseline (`d39e2010`)** | `$PY -m pytest -q --tb=short` | **`602 passed, 0 failed`** (`22.32s`) | Exact reproduction of accepted W5 baseline (`12` baseline warnings) |
| **G0 Original W5 Backfill Probe** | `$PY -m pytest -v tests/w5_integration/known_defect_probes_red.py` | **`1 failed, 0 passed`** (`0.09s`) | Genuine `AliasConflictError` reproducing `DEF-W5-BACKFILL-01` |
| **G0 Frozen R3 Suite (Pre-Fix)** | `$PY -m pytest -v tests/v2/test_rialu_001_r3_post_rename_backfill.py` | **`13 failed, 14 passed`** (`1.18s`) | Control passed; 7 post-rename/atomicity/concurrency/count tests failed on `DEF-W5-BACKFILL-01`, plus 6 corruption/inconsistency tests failed because pre-fix code silently accepted direct v1 slug mutation, missing aliases/slug history, malformed slug history, and extra alias rows |
| **G1/G2 Pre-Reconciliation Full Suite** | `$PY -m pytest -q --tb=short` | `628 passed, 1 failed` (`22.79s`) | ONLY `test_w5_int_03` failed (`DID NOT RAISE AliasConflictError`) |
| **G2 Final Full Suite (`6d4443a1`)** | `$PY -m pytest -q --tb=short` | **`629 passed, 0 failed, 0 skipped, 0 errors`** (`23.16s`) | `602` reconciled W5 baseline + `27` new `RIALU-001-R3` tests (`12` baseline warnings, `0` new) |
| **G2 Original W5 Backfill Probe (Unchanged)** | `$PY -m pytest -v tests/w5_integration/known_defect_probes_red.py` | **`1 passed, 0 failed`** (`0.06s`) | `git diff 8a93f5e0 -- tests/w5_integration/known_defect_probes_red.py` is empty |
| **Stdlib-Only Imports (3 Orders)** | `/usr/bin/python3 -I` importing `slugs`, `v2_records`, `v2_records.ids`, `v2_records.schema` | **`PASS`** | Zero third-party deps or circular imports across all 3 orders |

### 3.2 Narrow Reconciliation of Obsolete W5 Diagnostic

| Test | Pre-Reconciliation (`8a93f5e0` / `8b9fc59c`) | Post-Reconciliation (`6d4443a1`) | Preservation |
| --- | --- | --- | --- |
| `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py::test_w5_int_03_dry_run_repeated_backfill_after_rename_no_stale_duplicates_and_records_fail_closed_defect` | Block 3 asserted `pytest.raises(AliasConflictError)` on repeated `sync_legacy_backfill(conn)` and `init_db(include_v2=True)` to characterize open `DEF-W5-BACKFILL-01`. | Block 3 updated to assert `sync_legacy_backfill(conn)` returns all-zero counts (`slug_history_inserted=0, v2_projects_inserted=0, aliases_registered=0, deploy_links_inserted=0`) and `init_db(include_v2=True)` succeeds idempotently. | Blocks 1, 2, and 4 (exact alias & slug history equality, expired/historical/current resolution checks) and all other W5 tests (`test_w5_int_01`, `02`, `04`) preserved verbatim; original file preserved at `8a93f5e0` / `8b9fc59c`. |

### 3.3 Separately Invoked Frozen Probes (Exact Manifestations & Failure Classification)

| Probe Suite | Result | Exact Manifestations & Classification |
| --- | --- | --- |
| **W5 Backfill Defect Probe** (`tests/w5_integration/known_defect_probes_red.py`) | **`1 passed, 0 failed`** (`0.06s`) | **NOW GREEN** byte-for-byte unchanged. `DEF-W5-BACKFILL-01` closed offline. |
| **W3 Known-Defect Probes** (`tests/w3_integration/known_defect_probes_red.py`) | **`1 passed, 2 failed`** (`0.18s`) | `test_probe_red_001` **PASSED** (v1-only default startup). `test_probe_red_r2_owner_confirmation_...` and `test_probe_red_r2_grant_minting_...` failed on genuine `AssertionError` invariant checks (`allowed=True` where `False` required; unaccepted R2 `2.2.0` intentionally untouched). **0 setup/crash errors.** |
| **Frozen Independent R2 Review Red Suite** (`tests/r2_review/red_findings_r2_review.py`) | **`20 failed, 0 passed`** (`0.08s`) | All **20/20** genuine security invariant failures (`19` `AssertionError` + `1` `DID NOT RAISE ValueError` in `test_rev_r2_07b`; `REV-R2-01..08` untouched). **0 setup/crash errors.** |
| **COST-001-PREP Desired Invariants** (`tests/cost_prep/desired_invariants_red.py`) | **`11 failed, 0 passed`** (`0.51s`) | All **11/11** genuine `AssertionError` billing/deployment invariants (`DEF-COST-01..08b` + `DEF-DB-01` untouched). **0 setup/crash errors.** |

---

## 4. Checksum Evidence, History Integrity, Atomicity & Concurrency

### 4.1 Six Pinned Migration Checksums (Verified Byte-for-Byte Unchanged)

- `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
- `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
- `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
- `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
- `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
- `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6`

### 4.2 Design, Validation & Count Semantics

1. **No Blind Skipping — Strict Cross-Table History Validation:**
   - Before seeding `project_slug_history`, `sync_legacy_backfill` rejects any already-tracked project that has `v2_entity_aliases` `legacy_slug` rows while missing `project_slug_history` (preventing silent reconstruction of deleted slug history).
   - For each legacy project, `_sync_project_legacy_aliases` verifies:
     - `legacy_project_id` maps to a single active open alias for `project_uid` (rejecting conflicting owners with `AliasConflictError` and closed/duplicate rows with `AliasHistoryCorruptionError`, while supporting pre-linked `create_project(..., legacy_project_id=...)` custom UIDs);
     - Initial `legacy_slug` alias registration occurs **only when genuinely absent** on an unrenamed project whose `project_slug_history` confirms a single open row matching `(projects.slug, projects.created_at, NULL)`;
     - Existing `legacy_slug` history is strictly parsed via `parse_utc`, checked for per-project contiguity (no overlaps, no unexplained gaps), global pairwise disjointness across all projects for every referenced slug, active open slug equality with `projects.slug`, earliest start equality with `projects.created_at` (when non-NULL), and exact 1-to-1 `(slug, from_dt, to_dt)` correspondence with `project_slug_history`.
   - Verified fail-closed across **19 distinct corruption/missing/ambiguous/inconsistent scenarios** (direct v1 `UPDATE projects SET slug = ...`, all aliases closed, deleted closed/all aliases on renamed or unrenamed projects, deleted slug history, 1s boundary mismatch, malformed/inverted timestamps, overlapping duplicates/competing entities, wrong `legacy_project_id` owner, timeline gap, amputated earliest interval, unexplained extra alias row) with zero DB mutation.
2. **Mixed Precision, Timezones & Non-ASCII:** Comparisons operate strictly on parsed UTC `datetime`s, retaining preexisting SQLite space/`+02:00`/`-05:00`/microsecond `.000001Z` strings verbatim without rewrite, and preserving non-ASCII project names/slugs (`Dréacht Café α` / `dréacht-café`) and v1 originals untouched.
3. **Atomicity, Rollback & Concurrency:** Wrapping the entire `sync_legacy_backfill` execution in `atomic_write_savepoint(conn, "sp_sync_legacy_backfill")` (`BEGIN IMMEDIATE` + `SAVEPOINT`) guarantees:
   - Mid-write SQLite `BEFORE INSERT` trigger `ABORT` (both on direct `sync_legacy_backfill` and via `init_db(include_v2=True)`) rolls back all `project_slug_history`, `v2_projects`, and `v2_entity_aliases` writes all-or-nothing, and clean retry succeeds once the fault clears;
   - Backdated overlapping slug reuse on a newly inserted legacy project fails closed and rolls back the new project's `project_slug_history` and `v2_projects` inserts atomically;
   - 4-thread barrier races across `apply_v2_migrations(..., run_backfill_sync=True)` and concurrent `sync_legacy_backfill` + `record_project_slug_rename` serialize cleanly with zero errors, zero torn reads, and zero duplicate rows.
4. **Count Semantics (`sync_legacy_backfill` return dict):**
   - `slug_history_inserted`: newly inserted `project_slug_history` rows (`0` on repeat).
   - `v2_projects_inserted`: newly inserted `v2_projects` rows (`0` on repeat).
   - `aliases_registered`: newly registered project aliases (`legacy_project_id` and `legacy_slug`; `+2` for a fresh legacy project, `+1` when completing a pre-linked `create_project(..., legacy_project_id=...)` project, `0` when existing valid project aliases are retained) **plus** non-slug legacy alias rows processed in Step 2 (unchanged legacy semantics).
   - `deploy_links_inserted`: newly inserted `v2_deploy_links` rows (`0` on repeat).

---

## 5. Changed Paths & Statement Coverage

### 5.1 Strictly Allowed Changed Paths (`d39e2010..HEAD`)

- **Tested Commit (`6d4443a1`, `tree 934dce6f`):**
  - `v2_records/schema.py` — Narrow `sync_legacy_backfill` rewrite + 3 private validation helpers (`_load_and_validate_project_slug_timeline`, `_load_and_validate_project_alias_timeline`, `_sync_project_legacy_aliases`); zero edits to migration DDL, `down_sql`, `post_up_hook_tag`, or checksums.
  - `tests/v2/test_rialu_001_r3_post_rename_backfill.py` *(new)* — 27 frozen G0/G2 qualification tests covering post-rename idempotency, half-open boundaries, reuse/re-acquisition, mixed UTC/non-ASCII, new legacy rows, 19 corruption/inconsistency denials, mid-write rollback, 4-thread concurrency, count semantics, and opt-in boundaries.
  - `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py` — Narrow reconciliation of ONLY obsolete `DEF-W5-BACKFILL-01` defect expectation in `test_w5_int_03` (all other assertions and tests preserved verbatim).
  - `docs/v2/data-model.md` — §3.4 amendment documenting `RIALU-001-R3` post-rename backfill validation, atomicity, count semantics, and retained holds.
- **Report-Only Commit (`6d4443a1..HEAD`):**
  - `reports/v2/RIALU-001-R3/report.md` *(new)* — This qualification report.
  - `reports/v2/RIALU-001-R3/test-manifest.txt` *(new)* — Exact manifest of all `664` nodeids (`629` auto-collected + `35` explicit probes).
  - `briefs/RIALU-001-R3.md` — Status updated from `ready` to `done`.

**Verified Untouched Protected Paths:** `tests/w5_integration/known_defect_probes_red.py` (byte-for-byte identical to `8a93f5e0`), `db.py`, `slugs.py`, `v2_records/ids.py`, `v2_records/migrations.py`, `v2_records/__init__.py`, `v2_records/authority.py`, `v2_records/decision_seam.py`, `v2_records/outbox.py`, `v2_records/repository.py`, `tools/v2_policy/*`, `main.py`, `routers/*`, `mcp_server.py`, `poller.py`, all prior reports, and all other test suites.

### 5.2 Statement Coverage (`--cov=db --cov=slugs --cov=v2_records`)

- `TOTAL`: `1,714` statements, `189` missed (**`89%`**)
- `v2_records/schema.py`: `246` statements, `26` missed (**`89%`**)
- `v2_records/migrations.py`: `133` statements, `13` missed (**`90%`**)
- `v2_records/ids.py`: `221` statements, `23` missed (**`90%`**)
- `slugs.py`: `304` statements, `36` missed (**`88%`**)
- `db.py`: `42` statements, `2` missed (**`95%`**)

---

## 6. Preexisting Defects, Residual Risks & Proposed Later Reconciliation

### 6.1 Documented Preexisting Defects / Limitations (Intentionally Out of Scope)

1. **Legacy Non-Slug Alias Count Semantics (`v2_records/schema.py` Step 2):** Unchanged per brief. `sync_legacy_backfill` calls `register_alias` for every row in `decisions`, `sessions`, `milestones`, `worklog`, `agents`, and `machine_heartbeats` and increments `aliases_registered += 1` per row processed (even on idempotent no-op retries where `register_alias` writes zero duplicate rows).
2. **Legacy `v2_deploy_links` Current-Slug Matching (`v2_records/schema.py` Step 3):** Unchanged per brief. Prior `v2_deploy_links` rows remain immutably bound to their original `project_uid` across renames and repeat backfills via `INSERT OR IGNORE` on deterministic `deploy_link_uid`. However, if an *unlinked* historical `deploy_history` row referencing a *retired* slug is imported *after* a project rename, Step 3 matches only current `projects.slug`/`projects.name` rather than performing temporal alias resolution at `deployed_at`. Tracking/resolving historical deploy-link attribution belongs to `RIALU-COST-001` / `RIALU-009`.
3. **Offline CPU-Only Scope:** Verified exclusively on disposable SQLite fixtures (`RIALU_TEST=1`, `TZ=UTC`). Zero live databases, production configurations, or external HTTP/MCP rename routes were touched.

### 6.2 Proposed Later Reconciliation into Workspace Candidate (Not Performed Here)

- **No cross-merge performed here.** `dev/v2.0-rialu-001-r3` stays strictly independent of `integration/rialu-w7-integration-001` (`RIALU-002` + `RIALU-005`) and `dev/v2.0-rialu-000-r4-review`.
- **Clean later merge path:** After owner acceptance of `RIALU-001-R3` and owner acceptance of `RIALU-W7-INTEGRATION-001`, merging `dev/v2.0-rialu-001-r3` (`--no-ff`) into the next canonical integration branch is expected to be conflict-free because path ownership is strictly disjoint (`v2_records/schema.py`, `tests/v2/test_rialu_001_r3_post_rename_backfill.py`, `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py`, `docs/v2/data-model.md`, `reports/v2/RIALU-001-R3/` vs workspace packages and W7 integration tests).
- **Retained Holds:** Owner acceptance of `RIALU-001-R3`, reconciliation into the canonical candidate, and **separate explicit owner release** are required before starting `RIALU-003` (HTTP rename routes), `RIALU-004` (MCP alias/rename surface), or `RIALU-009` (live migration dry-run & cutover). All authority, privileged control, `COST-001`, production deployment, and commercial holds remain in force.

### 6.3 Hygiene, Rollback & Handoff

- **Public-Repository Hygiene Scan:** Automated regex scan across all added/modified files (`d39e2010..HEAD`) for RFC1918/Tailscale IPs, personal emails, private keys, and API/cloud tokens returned **`0` hits**.
- **Rollback Procedure:**
  - Git rollback: revert `6d4443a10ac23bea4103f6f58aacdc3feca70d7a` or delete branch `dev/v2.0-rialu-001-r3` and worktree `/home/Projects/rialu-wt-001-r3` (`main`, `dev/v2.0-wave8-spec`, `integration/rialu-w5-integration-001`, and all 5 sibling worktrees remain untouched).
  - SQLite rollback: unchanged from `RIALU-001-R1`/`R2` (`rollback_v2_migrations` on disposable copy; zero migration SQL/checksum changes).
- **Verdict & Stop:** **`PASS_ENGINEERING`**. Pushed `dev/v2.0-rialu-001-r3`, verified remote SHA == local HEAD, and stopped cleanly for owner review.

### Companion Artifact
- [test-manifest.txt](test-manifest.txt) — Complete exact nodeid list (`629` auto-collected + `1` W5 backfill probe + `3` W3 probes + `20` R2 review reds + `11` COST reds = `664` total)
