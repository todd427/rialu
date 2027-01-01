# RIALU-001-R3-COMPARE — Independent Implementation Cross-Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-001-R3-COMPARE.md](../../../briefs/RIALU-001-R3-COMPARE.md) (`Status: done`)  
**Authority:** `docs/v2/owner-disposition-wave8-backfill-compare-2026-12-30.md`  
**Registration Branch & Commit:** `origin/dev/v2.0-wave8-compare-spec` @ `1283758e4d47e2ec4f4eeef7869e9308681963bf` (`tree 58b03e07f7c296e8bd947167c82cb5dac35c8a6d`)  
**Execution Branch:** `research/rialu-001-r3-compare`  
**Primary Isolated Worktree:** `/home/Projects/rialu-wt-001-r3-compare`  
**Actual Execution Host:** `tulip` (CPU-only Linux x86_64 `7.0.0-43-generic`, 24 cores, 62 GiB RAM / 52 GiB available, load `0.12`)  
**Comparison Verdict:** **`PASS_ENGINEERING`** *(certifies faithful execution of independent G0–G3 cross-qualification ONLY — NOT candidate acceptance, NOT workspace reconciliation, NOT source merge, NOT `RIALU-003`/`004`/`009` release)*  
**Preferred Base Candidate (Pending Explicit Owner Disposition):** **Candidate T — Tulip** (`6d4443a10ac23bea4103f6f58aacdc3feca70d7a`, `tree 934dce6f5e96c048c246ba0fb10a71a5d849b2da`) **with a minimal ~15-LOC targeted reconciliation successor** (closing 2 reverse-direction `legacy_project_id` validation gaps borrowed from Candidate I). If a single existing pinned SHA must be accepted verbatim without a successor commit, **Candidate T (`6d4443a1`)** is strictly preferred over Candidate I (`a2cd639d`).

---

## 1. Executive Summary & Provenance Verification (G0)

Wave 8 accidentally produced two divergent implementations of `RIALU-001-R3` (`DEF-W5-BACKFILL-01`):
- **Candidate I (Iris):** Report tip `eab18a3d5840f83ec16329c18e141669d7e38ec2` on `origin/dev/v2.0-rialu-001-r3`; tested implementation `a2cd639db65cfcc12f6d62098190df1da739c325` (`tree 5af14f038c1e1a3fd0e34b8f5584559d1b1333c0`); native suite `tests/v2/test_rialu_001_r3_backfill_idempotency.py` (22 tests).
- **Candidate T (Tulip):** Report tip `307501d70bb637086467864c67c4faf257a11023` on `origin/research/rialu-001-r3-tulip`; tested implementation `6d4443a10ac23bea4103f6f58aacdc3feca70d7a` (`tree 934dce6f5e96c048c246ba0fb10a71a5d849b2da`); native suite `tests/v2/test_rialu_001_r3_post_rename_backfill.py` (27 tests).

### 1.1 Confirmed Provenance Discrepancy
Independent inspection of both reports against live `hostname` (`tulip`) and host telemetry confirms the provenance discrepancy recorded in `docs/v2/owner-disposition-wave8-backfill-compare-2026-12-30.md`:
- Candidate I's report (`eab18a3d`) mislabels its host as `"Tulip"`, yet reports **125 GiB RAM / 99 GiB available**, **7 existing sibling worktrees**, and virtualenv `/tmp/rialu-001-r2-venv` — matching **Iris**, not Tulip.
- Actual host `tulip` verified via `hostname`, `free -h`, and `git worktree list` has **62 GiB RAM / 52 GiB available**, **5 sibling worktrees** (6 total before creating this comparison worktree), and virtualenv `/tmp/venv-rialu-w4-integration-001` — matching Candidate T's report (`307501d7`).
- Both candidates descend from identical pre-fix merge-base tree `e4a8161973da50a9524d4c2e9acc08fba3daf2f3` (`df3ac20c` for Iris, `d39e2010` for Tulip), which merges accepted W5 report tip `8a93f5e0` into Wave 8 registration `bbb7ee26` with zero code/test changes relative to W5 tested commit `8b9fc59c` (`tree 206978abfeb9779adbfe43b459611369b1b4532a`).

### 1.2 Pinned Inputs, Ancestry, Environment & File Checksums

| Artifact / Milestone | Commit SHA | Tree SHA | Verification |
| --- | --- | --- | --- |
| **Registration commit** (`origin/dev/v2.0-wave8-compare-spec`) | `1283758e4d47e2ec4f4eeef7869e9308681963bf` | `58b03e07f7c296e8bd947167c82cb5dac35c8a6d` | Verified exact match |
| **Common W5 report tip** | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | `0a979eb4aac9e6c7eaf99ec5db723647efc39eb4` | Report-only delta above `8b9fc59c` (5 files) |
| **Common W5 tested commit** | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | `206978abfeb9779adbfe43b459611369b1b4532a` | Exact tree match; ancestor of both candidates |
| **Candidate I report tip** (`origin/dev/v2.0-rialu-001-r3`) | `eab18a3d5840f83ec16329c18e141669d7e38ec2` | `9fd1e2902c191ff1e8d1dcd250b67d9bbb4c8416` | Report-only delta above `a2cd639d` (3 files) |
| **Candidate I tested commit** | `a2cd639db65cfcc12f6d62098190df1da739c325` | `5af14f038c1e1a3fd0e34b8f5584559d1b1333c0` | Exact tree match; 4 files modified vs `df3ac20c` |
| **Candidate T report tip** (`origin/research/rialu-001-r3-tulip`) | `307501d70bb637086467864c67c4faf257a11023` | `0c10c0938d6ddb727228bf83890185bed4521f3b` | Report-only delta above `6d4443a1` (3 files) |
| **Candidate T tested commit** | `6d4443a10ac23bea4103f6f58aacdc3feca70d7a` | `934dce6f5e96c048c246ba0fb10a71a5d849b2da` | Exact tree match; 4 files modified vs `d39e2010` |

- **Environment:** `Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0` (`/tmp/venv-rialu-w4-integration-001/bin/python`), `TZ=UTC`, `RIALU_TEST=1`, CPU-only, disposable per-test SQLite databases, disposable detached worktrees under `/tmp/rialu-r3-compare-wt-{w5,iris,tulip}` (removed cleanly after execution). All 6 preexisting worktrees (`/home/Projects/rialu`, `rialu-000-r2-review`, `rialu-cost-001-prep`, `rialu-wt-001-r3`, `rialu-wt-005`, `rialu-wt-w4-integration-001`) verified clean and untouched before and after execution.
- **Six Pinned Migration Checksums (Verified Byte-for-Byte Identical Across W5, Candidate I, and Candidate T):**
  - `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
  - `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
  - `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
  - `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
  - `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
  - `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6`
- **Exact File SHA-256 Checksums:**
  - `v2_records/schema.py`: W5 `061bb954f540e702d064a644c8687e4b1f630d424734994c1eb6e3727e16df1b` | Iris `367f7754ee935d451cbaf543c2d04346798e9abb465938c3dea6189b84a2b71b` | Tulip `227f19f688e56fb3fa302a3ecbf88ea9903f523fc48d77293bc1c96b42c94dc1`
  - `tests/w5_integration/known_defect_probes_red.py`: **Identical across W5/I/T** `e3975d6ad6261e1414aa486378e4cc9f29f5aa35de1fad269df2364a7facc71d`
  - `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py`: W5 `fba39e2dfbe1dd1e12b78f24d2abd6df88a99e65b13412af8917c53f6b8d1a56` | Iris `2135732b24ac55a40f637fd5448e2bfc0088e2f13f5926de6d4a9e36475462b9` | Tulip `02538d904c698d4a374d6f6e94556508327e3e7b34c68878ed4d4c6b3ff4decc`
  - `tests/v2/test_rialu_001_r3_backfill_idempotency.py` (Iris native, 22 tests): `b186ba5678eff9ac56006c6cc6e2e0d00d4ee59d48fcbaae1f01cb883b57a144` (public imports only; zero private helpers)
  - `tests/v2/test_rialu_001_r3_post_rename_backfill.py` (Tulip native, 27 tests): `b580f34c3ec9390bed19e443b45d37fe73e346352d5e7fd4a7d4a48a655df3ca` (public imports only; zero private helpers)
  - `tests/r3_compare/r3_common_invariants_suite.py` (New neutral suite, 33 tests): `ac5a95b268a85d9735b48dd7cca008d6aef2673566ac7c577a6b3e02baa7068c`
  - `tests/r3_compare/diff_harness.py` (Differential harness): `baf9ff9648f722dc586094927edcb7eba80dbd5a2394bc25a60e045571a7265e`

---

## 2. G0 Baseline & Native Suite Reproduction

Every claimed baseline and native count reproduced exactly on `tulip` (`TZ=UTC RIALU_TEST=1`):

| Target Commit | Suite | Raw Result | Duration | Notes |
| --- | --- | --- | --- | --- |
| **W5 Baseline (`8b9fc59c`)** | Full unfiltered (`pytest -q`) | **`602 passed, 0 failed`** | `26.50s` | `12` pre-existing warnings |
| **W5 Baseline (`8b9fc59c`)** | Original W5 backfill probe | **`1 failed, 0 passed`** | `0.08s` | Genuine `AliasConflictError` (`DEF-W5-BACKFILL-01`) |
| **W5 Baseline (`8b9fc59c`)** | Iris frozen native suite (22 tests) | **`18 failed, 4 passed`** | `1.04s` | 18 real defect/integrity/atomicity failures + 4 controls (0 setup errors) |
| **W5 Baseline (`8b9fc59c`)** | Tulip frozen native suite (27 tests) | **`13 failed, 14 passed`** | `1.26s` | 7 `DEF-W5-BACKFILL-01` reds + 6 silent-acceptance reds + 14 controls (0 setup errors) |
| **Candidate I (`a2cd639d`)** | Full unfiltered (`pytest -q`) | **`624 passed, 0 failed`** | `23.15s` | `12` pre-existing warnings |
| **Candidate I (`a2cd639d`)** | Native suite (22 tests) | **`22 passed, 0 failed`** | `1.05s` | Exact match |
| **Candidate I (`a2cd639d`)** | Original W5 backfill probe | **`1 passed, 0 failed`** | `0.07s` | Byte-for-byte unchanged |
| **Candidate T (`6d4443a1`)** | Full unfiltered (`pytest -q`) | **`629 passed, 0 failed`** | `24.54s` | `12` pre-existing warnings |
| **Candidate T (`6d4443a1`)** | Native suite (27 tests) | **`27 passed, 0 failed`** | `1.28s` | Exact match |
| **Candidate T (`6d4443a1`)** | Original W5 backfill probe | **`1 passed, 0 failed`** | `0.07s` | Byte-for-byte unchanged |

*Why W5 pre-fix red counts differed (18/22 Iris vs 13/27 Tulip):* Iris's parametrized corruption test checked for exact corruption/ambiguity exception subclasses (so pre-fix W5's accidental `AliasConflictError` from blind backdating caused 8 scenarios to fail red), whereas Tulip's parametrized corruption test accepted any of `(AliasError, AliasConflictError, ...)` (so pre-fix W5's accidental `AliasConflictError` counted as passing on 10 post-rename corruption cases, while failing on the 6 silent-acceptance cases where W5 did not raise at all). Both suites had **0 setup or collection errors** on unchanged W5.

---

## 3. G1 Symmetric Blinded Cross-Test & Frozen Probe Results

Both exact native test files were extracted byte-for-byte unchanged (SHA-256 verified) into detached worktrees of the opposing candidate as untracked files (`git diff` empty in both worktrees).

### 3.1 4-Cell Cross-Test Matrix & Combined Suites

| Cell / Suite | Implementation | Test Suite | Raw Outcome | Classification Summary |
| --- | --- | --- | --- | --- |
| **I × I** | Iris (`a2cd639d`) | Iris native (22) | **`22 passed, 0 failed`** (`1.13s`) | All native pass |
| **I × T** | Iris (`a2cd639d`) | Tulip native (27) | **`24 passed, 3 failed`** (`1.07s`) | **1 genuine silent-reconstruction defect**, **1 stricter unrenamed-alias policy failure**, **1 count-semantics mismatch masking a genuine `create_project` defect** |
| **T × I** | Tulip (`6d4443a1`) | Iris native (22) | **`21 passed, 1 failed`** (`1.15s`) | **1 documented count-semantics discrepancy ONLY** (`aliases_registered`: `0` vs `1`); **0 invariant failures** |
| **T × T** | Tulip (`6d4443a1`) | Tulip native (27) | **`27 passed, 0 failed`** (`1.08s`) | All native pass |
| **Combined R3 (49)** | Iris (`a2cd639d`) | Iris 22 + Tulip 27 | **`46 passed, 3 failed`** (`2.14s`) | 0 duplicate nodeids, 0 collection errors |
| **Combined R3 (49)** | Tulip (`6d4443a1`) | Iris 22 + Tulip 27 | **`48 passed, 1 failed`** (`2.24s`) | 0 duplicate nodeids, 0 collection errors |
| **Unfiltered Full (651)** | Iris (`a2cd639d`) | 602 + 22 + 27 | **`648 passed, 3 failed`** (`24.58s`) | 651 unique nodeids (`0` duplicates), `12` baseline warnings |
| **Unfiltered Full (651)** | Tulip (`6d4443a1`) | 602 + 22 + 27 | **`650 passed, 1 failed`** (`22.82s`) | 651 unique nodeids (`0` duplicates), `12` baseline warnings |

### 3.2 Exact G1 Cross-Test Failures & Classification

1. **`I × T` Failure 1 — GENUINE DEFECT (Silent Reconstruction):**
   - `tests/v2/test_rialu_001_r3_post_rename_backfill.py::test_r3_corrupt_missing_ambiguous_and_inconsistent_histories_fail_closed[unrenamed_missing_slug_history_while_aliases_exist]`
   - **Manifestation:** `Failed: DID NOT RAISE any of (AliasError, ...)`.
   - **Root Cause:** Iris runs `backfill_project_slug_history(conn)` *before* checking whether `v2_entity_aliases` already holds `legacy_slug` rows for an already-tracked project. On a renamed project, the subsequent `hist_timeline != alias_timeline` check catches it; on an **unrenamed** existing project whose `project_slug_history` was deleted, `backfill_project_slug_history` silently reconstructs a matching single row and validation passes. Tulip explicitly checks for this state *before* calling `backfill_project_slug_history` and fails closed with `AliasHistoryCorruptionError`.
2. **`I × T` Failure 2 — STRICTER DELIBERATE INCOMPATIBILITY / SILENT RE-REGISTRATION:**
   - `tests/v2/test_rialu_001_r3_post_rename_backfill.py::test_r3_corrupt_missing_ambiguous_and_inconsistent_histories_fail_closed[missing_all_legacy_slug_aliases_unrenamed_existing_project]`
   - **Manifestation:** `Failed: DID NOT RAISE any of (AliasError, ...)`.
   - **Root Cause:** When an unrenamed project already has both `v2_projects` and `project_slug_history` rows, deleting its `legacy_slug` alias leaves `raw_aliases == []` and `len(proj_hist) == 1`. Iris treats this as "genuinely absent" and silently re-registers `legacy_slug`; Tulip tracks `had_prior_v2_project and had_prior_slug_history` and fails closed with `AliasHistoryCorruptionError`. *(Tradeoff documented in §4.2 Scenario D.)*
3. **`I × T` Failure 3 — COUNT SEMANTICS MASKING A GENUINE `create_project` DEFECT:**
   - `tests/v2/test_rialu_001_r3_post_rename_backfill.py::test_r3_count_semantics_and_create_project_stable_uid_compatibility`
   - **Raw Manifestation:** Failed at line 818 with `AssertionError: {'aliases_registered': 1} != {'aliases_registered': 0}` (documented count-semantics discrepancy).
   - **Hidden Second Failure (Proven in G2 `test_nc_06`):** Even if line 818's count assertion is removed, line 838 crashes on Iris with **`AliasConflictError`** because `create_project(conn, ..., legacy_project_id=2, created_at_utc="2026-02-05T00:00:00.000Z")` registered `legacy_project_id='2'` at `2026-02-05T00:00:00.000Z`, and Iris unconditionally calls `register_alias(..., alias_kind="legacy_project_id", valid_from_utc=projects.created_at)` (`2026-02-01T00:00:00.000Z`).
4. **`T × I` Failure 1 — PURE COUNT-SEMANTICS DISCREPANCY ONLY:**
   - `tests/v2/test_rialu_001_r3_backfill_idempotency.py::test_r3_repeat_backfill_after_single_and_multiple_renames_with_exact_half_open_boundaries`
   - **Manifestation:** Line 228 `assert sync_r1["aliases_registered"] == 1` failed with `assert 0 == 1`.
   - **Root Cause:** Iris counts idempotent `legacy_project_id` `register_alias()` calls (`+1` per project on repeat); Tulip counts only newly registered project aliases (`0` on repeat). Zero invariant, history, rollback, or concurrency failures occurred in `T × I`.

### 3.3 Separately Invoked Frozen Probes & Repeated Concurrency Schedule

| Probe / Schedule | Candidate I (`a2cd639d`) | Candidate T (`6d4443a1`) | Classification |
| --- | --- | --- | --- |
| **W5 Backfill Probe** (`tests/w5_integration/known_defect_probes_red.py`) | **`1 passed, 0 failed`** (`0.07s`) | **`1 passed, 0 failed`** (`0.07s`) | Unchanged byte-for-byte; `DEF-W5-BACKFILL-01` closed on both |
| **W3 Probes** (`tests/w3_integration/known_defect_probes_red.py`) | **`1 passed, 2 failed`** (`0.21s`) | **`1 passed, 2 failed`** (`0.18s`) | Genuine R2 authority reds preserved; 0 crashes/setup errors |
| **R2 Review Reds** (`tests/r2_review/red_findings_r2_review.py`) | **`0 passed, 20 failed`** (`0.16s`) | **`0 passed, 20 failed`** (`0.13s`) | All 20 genuine security reds preserved; 0 crashes/setup errors |
| **COST Prep Reds** (`tests/cost_prep/desired_invariants_red.py`) | **`0 passed, 11 failed`** (`0.56s`) | **`0 passed, 11 failed`** (`0.56s`) | All 11 genuine billing/deploy reds preserved; 0 crashes/setup errors |
| **Repeated Concurrency (5 fixed runs × both suites)** | **`10/10 passed`** (`0.22–0.25s`) | **`10/10 passed`** (`0.22–0.23s`) | Zero flake, zero deadlock, zero duplicate rows |

---

## 4. G2 Neutral Common-Invariant & Differential Qualification

### 4.1 Independent Neutral Suite (`tests/r3_compare/r3_common_invariants_suite.py`, 33 Tests)

Executed with identical bytes (`sha256:ac5a95b268a85d9735b48dd7cca008d6aef2673566ac7c577a6b3e02baa7068c`), public seams only, count-semantics-neutral assertions:

- **W5 Baseline (`8b9fc59c`):** **`15 passed, 18 failed`** (`1.43s`)
- **Candidate I — Iris (`a2cd639d`):** **`29 passed, 4 failed`** (`1.73s`)
- **Candidate T — Tulip (`6d4443a1`):** **`31 passed, 2 failed`** (`1.87s`)

| Neutral Test / Invariant | W5 | Candidate I (Iris) | Candidate T (Tulip) | Differential Finding |
| --- | --- | --- | --- | --- |
| `test_nc_01` Never-renamed import, 23/51 tables, 6 checksums | PASS | **PASS** | **PASS** | Parity |
| `test_nc_02` Multiple renames, exact microsecond half-open boundaries | FAIL | **PASS** | **PASS** | Parity |
| `test_nc_03` Slug reuse/reacquisition, mixed UTC formats & non-ASCII no-rewrite | FAIL | **PASS** | **PASS** | Parity |
| `test_nc_04` New legacy project + immutable `v2_decisions` & `v2_deploy_links` | FAIL | **PASS** | **PASS** | Parity |
| `test_nc_05` Custom pre-linked `create_project(..., legacy_project_id=...)` (same TS) | FAIL | **PASS** | **PASS** | Parity |
| **`test_nc_06` Custom pre-linked `create_project` (later `created_at_utc` / default `utc_now`)** | FAIL | **FAIL (`AliasConflictError`)** | **PASS** | **GENUINE DEFECT IN IRIS:** Breaks real-world `create_project(..., legacy_project_id=...)` workflow because Iris unconditionally re-registers `legacy_project_id` with `projects.created_at`. |
| **`test_nc_07` Nullable `projects.created_at = NULL` repeat sync & post-rename** | FAIL | **FAIL (`AliasConflictError`)** | **PASS** | **GENUINE DEFECT IN IRIS:** Iris's explicit `created_at is None` branch passes fresh `utc_now()` to `register_alias(legacy_project_id)` on every call, crashing on repeat sync. Tulip skips re-registering existing `legacy_project_id` and aligns `legacy_slug` to `slug_timeline[0][1]`. |
| `test_nc_08` (19 shared corruption/drift/overlap/orphan/conflict cases) | 12P/7F | **19/19 PASS** | **19/19 PASS** | Full parity on all 19 shared fail-closed cases (zero DB mutation verified) |
| **`test_nc_08[missing_slug_history_unrenamed_existing]`** | FAIL | **FAIL (DID NOT RAISE)** | **PASS** | **GENUINE DEFECT IN IRIS:** Silently re-seeds deleted `project_slug_history` on unrenamed tracked project. |
| **`test_nc_08[missing_all_aliases_unrenamed_existing]`** | FAIL | **FAIL (DID NOT RAISE)** | **PASS** | **POLICY TRADEOFF / SILENT RE-REGISTRATION IN IRIS:** Re-registers deleted `legacy_slug` on unrenamed tracked project. |
| **`test_nc_08[conflicting_legacy_project_id_extra_alias_on_same_project_uid]`** | PASS* | **PASS** | **FAIL (DID NOT RAISE)** | **GENUINE VALIDATION GAP IN TULIP:** Tulip checks `legacy_project_id` only by `alias_value=str(legacy_id)`, never by `entity_id=project_uid`, missing a corrupt extra `legacy_project_id='999'` row on the same `project_uid`. |
| **`test_nc_08[orphaned_legacy_project_id_different_value_on_deterministic_uid]`** | FAIL | **PASS** | **FAIL (DID NOT RAISE)** | **GENUINE VALIDATION GAP IN TULIP:** Same root cause when `v2_projects` row is absent — misses an orphaned `legacy_project_id='999'` row attached to deterministic `project_uid`. |
| `test_nc_09` Mid-write trigger `ABORT` + fault caught inside existing outer transaction | FAIL | **PASS** | **PASS** | Full parity: nested `SAVEPOINT` preserves outer transaction while rolling back all partial backfill writes |
| `test_nc_10` 5-iteration 4-thread barrier races (repeat backfill & rename+backfill) | FAIL | **PASS** | **PASS** | Full parity (5/5 iterations green on both) |
| `test_nc_11` Restart/retry & `rollback_v2_migrations` roundtrip | FAIL | **PASS** | **PASS** | Full parity |

*\*Note: W5 passed `conflicting_legacy_project_id_extra_alias_on_same_project_uid` accidentally via its pre-fix `DEF-W5-BACKFILL-01` `AliasConflictError` on the renamed slug, not by detecting the extra `legacy_project_id`.*

### 4.2 Differential Snapshot, Edge-Case & Bounded Scale Comparison (`diff_harness.py`)

- **Semantic Final DB Snapshots (Scenarios A & B):** **100% byte-for-byte identical** across `projects`, `project_slug_history`, `v2_projects`, `v2_entity_aliases`, and `v2_deploy_links` (including exact literal stored timestamp strings — zero rewrites).
- **Scenario C — Missing BOTH Timelines (`project_slug_history` AND `legacy_slug` wiped while `v2_projects` + `legacy_project_id` remain):** **Both Iris and Tulip SUCCEED** (re-seeding both tables). This is a structural equivalence boundary: `(v2_projects + legacy_project_id present, both slug tables empty)` is indistinguishable from a legitimate pre-linked `create_project(conn, legacy_project_id=...)` before its first `sync_legacy_backfill` call unless deterministic `prj_leg_*` UIDs are explicitly distinguished from ULID `prj_01...` UIDs.
- **Scenario D — `backfill_project_slug_history(conn)` called manually BEFORE `create_project(..., legacy_project_id=1)` + `sync_legacy_backfill(conn)`:** Iris **succeeds**; Tulip **raises `AliasHistoryCorruptionError`** (due to `had_prior_v2_project and had_prior_slug_history`). This clarifies the exact tradeoff behind Tulip's unrenamed missing-alias check.
- **Scenario E — Bounded Synthetic Scale (50 projects × 3 renames + 200 legacy decisions, 5 repeated sync runs, identical environment):**
  - **Candidate I (Iris):** `1,427` SQL statements/run; timings `[7.895, 7.724, 7.831, 7.783, 7.750]` ms (median **`7.783 ms`**).
  - **Candidate T (Tulip):** `1,228` SQL statements/run; timings `[6.713, 6.684, 6.670, 6.649, 6.679]` ms (median **`6.679 ms`** — ~14% fewer SQL statements because Tulip avoids unconditional `register_alias` savepoint roundtrips on already-validated `legacy_project_id` rows). *(Bounded fixture diagnostic only; no production performance claims.)*

### 4.3 `aliases_registered` Count Semantics Evaluation & Recommendation

| Scenario | Candidate I (Iris) | Candidate T (Tulip) | Non-Slug Step 2 |
| --- | --- | --- | --- |
| Initial import (1 project, 0 non-slug) | `2` | `2` | `0` |
| Repeat never-renamed (1 project, 0 non-slug) | `1` *(legacy_project_id call)* | `0` *(net-new project aliases)* | `0` |
| Repeat post-rename (1 project, 0 non-slug) | `1` *(legacy_project_id call)* | `0` *(net-new project aliases)* | `0` |
| Repeat post-rename (1 project, 1 decision) | `2` *(1 project_id + 1 decision)* | `1` *(0 project + 1 decision)* | `+1` on both (unchanged) |

- **Downstream Call Sites:** Only `v2_records/migrations.py:158` (`apply_v2_migrations`) calls `sync_legacy_backfill` and exposes the dict under `"backfill"`. Zero runtime code branches on `aliases_registered`; both candidates documented their respective semantics in docstrings and `docs/v2/data-model.md`.
- **Assessment:** Neither convention is automatically a bug, **but Tulip's convention is strictly cleaner and less error-prone**:
  1. On a project-only repeat sync, Tulip reports `{0, 0, 0, 0}` across all four counters rather than Iris's hybrid `{0, 0, 1, 0}` (where `legacy_slug` counts net-new while `legacy_project_id` counts idempotent calls).
  2. Avoiding unconditional `register_alias()` calls on existing `legacy_project_id` rows is directly why Tulip avoided Iris's `create_project` (`test_nc_06`) and `NULL created_at` (`test_nc_07`) bugs!
- **Recommended Consistent Future Semantics:** Standardize on **Tulip's net-new convention for project aliases** now, and if Step 2 non-slug backfill is ever refactored in a later wave, have `register_alias` return an `inserted: bool` flag (or return separate `aliases_inserted` vs `aliases_checked` counters) so all entity kinds share uniform net-new semantics.

---

## 5. Per-Invariant Coverage Overlap & Source Complexity / Maintainability

### 5.1 Unique Coverage vs Duplicated Semantic Cases (Iris 22 vs Tulip 27)

| Coverage Area | Iris (`22` tests) | Tulip (`27` tests) | Overlap / Unique Contribution |
| --- | --- | --- | --- |
| Never-renamed control, 23/51 tables, 6 checksums | 1 test | 1 test | **Duplicated semantic coverage** |
| Single & multiple renames, half-open boundaries, `sync=True/False` | 1 test | 1 test | **Duplicated** (Iris asserts `aliases_registered==1`) |
| Slug reuse & original-holder reacquisition | 1 test | 1 test | **Duplicated** |
| Mixed UTC precision/offsets & non-ASCII no-rewrite | 1 test | 1 test | **Duplicated** |
| New legacy project, immutable decisions/deploy links | 1 test | 1 test | **Duplicated** (Tulip pairs with backdated overlap) |
| Post-rename corruption/drift/overlap/gap/amputation | 11 parametrized cases | 15 parametrized cases | **10 core cases duplicated**; Iris uniquely covers `two_simultaneous_open_slugs_same_project`, `orphaned_aliases_without_v2_project`, `inverted_slug_history_interval`, `backdated_new_project_overlapping_retired_slug` (as parametrized); Tulip uniquely covers `competing_entity_overlapping_alias_row`, `inverted_alias_interval`, `malformed_slug_history_timestamp`, `extra_unexplained_alias_row`, `missing_slug_history_while_aliases_exist` |
| Unrenamed existing project corruption checks | **0 cases** | **4 parametrized cases** | **Unique to Tulip** (exposed Iris's silent slug-history reconstruction) |
| Mid-write injected SQLite `ABORT` rollback | 1 test | 1 test | **Duplicated** (both test trigger abort + clean retry) |
| Concurrency races | 1 test (2 waves: repeat backfill + new legacy) | 1 test (2 waves: repeat backfill + **concurrent rename+backfill**) | Tulip uniquely tests **concurrent `record_project_slug_rename` + `sync_legacy_backfill`** |
| Clean `rollback_v2_migrations` after post-rename sync | 1 test | **0 dedicated tests** | **Unique to Iris** |
| `create_project(..., legacy_project_id=...)` custom UID + count semantics | **0 tests** | **1 test** | **Unique to Tulip** (exposed Iris's `create_project` `AliasConflictError`) |
| *Neither candidate tested before G2* | — | — | **Added in neutral G2 suite:** `test_nc_06` (isolated `create_project` later TS), `test_nc_07` (`NULL created_at`), `test_nc_08` (reverse-direction extra/orphaned `legacy_project_id` on `project_uid`), `test_nc_09` Part B (fault caught inside existing outer transaction) |

### 5.2 Source Complexity, Maintainability & Transactional Guarantees

| Metric (`v2_records/schema.py` vs W5 `904` lines) | Candidate I (Iris) | Candidate T (Tulip) | Assessment |
| --- | --- | --- | --- |
| Total file lines | `1,474` | `1,413` | Tulip is 61 lines shorter |
| Raw diff (`git diff --numstat`) | `+690 / -120` | `+625 / -116` | Both narrowly scoped to `v2_records/schema.py` |
| Logical code delta (`git diff -w`, excl. blanks/comments) | **`+540 / -15`** | **`+492 / -23`** | Tulip has ~48 fewer added logical LOC |
| Helper structure (lines / branches) | 4 funcs: `63L/12`, `79L/12`, **`285L/47`**, `245L/26` (`97` total branches) | 4 funcs: `101L/21`, `108L/17`, `196L/24`, `213L/24` (`86` total branches) | Tulip avoids Iris's 285-line / 47-branch monolith and splits slug vs alias timeline loaders symmetrically |
| Cross-module coupling | Public imports only (duplicates ~140L of global slug/alias row parsing) | Imports 2 private sibling helpers (`slugs._load_and_validate_slug_rows`, `v2_records.ids._load_and_validate_alias_rows`) | Tradeoff: Tulip avoids parser drift via reuse, at the cost of underscore imports |
| Transactional guard | `atomic_write_savepoint(conn, "sp_sync_legacy_backfill")` | `atomic_write_savepoint(conn, "sp_sync_legacy_backfill")` | Identical `BEGIN IMMEDIATE` + nested `SAVEPOINT` atomicity; both pass outer-tx fault-catch and 5/5 concurrency races |
| Runtime / privileged / protected files touched | **0** (4 allowed files only) | **0** (4 allowed files only) | Both strictly honor scope boundaries |

---

## 6. Verdict, Recommendation & Minimal Successor Specification (G3)

### 6.1 Engineering Verdict
- **Comparison Verdict:** **`PASS_ENGINEERING`** — All gates G0–G3 executed faithfully on `tulip` (CPU-only) with zero edits to either pinned candidate, zero live DBs, zero credentials, and zero suppressed failures. **`PASS_ENGINEERING` does NOT constitute owner acceptance of either candidate.**

### 6.2 Recommendation: Candidate T (Tulip) Base + Targeted Reconciliation Successor

We recommend **selecting Candidate T — Tulip (`6d4443a10ac23bea4103f6f58aacdc3feca70d7a`, `tree 934dce6f5e96c048c246ba0fb10a71a5d849b2da`) as the canonical base implementation**, followed by a **minimal, surgical targeted reconciliation successor commit** (NOT performed here) before merging into the workspace candidate:

1. **Why Candidate T (`6d4443a1`) is the stronger base over Candidate I (`a2cd639d`):**
   - **Higher correctness on real public workflows:** Candidate I breaks `create_project(..., legacy_project_id=...)` whenever `v2_projects.created_at_utc != projects.created_at` (`test_nc_06`), breaks repeat sync on `created_at IS NULL` (`test_nc_07`), and silently reconstructs deleted `project_slug_history` on unrenamed tracked projects (`test_nc_08[missing_slug_history_unrenamed_existing]`). Candidate T passes all three cleanly.
   - **Zero invariant failures against Candidate I's entire 22-test suite:** `T × I` passes `21/22`, with the lone failure being Iris's hybrid `aliases_registered == 1` count expectation.
   - **Cleaner modularity, fewer SQL roundtrips, and cleaner count semantics:** `-48` fewer logical LOC, max function `213L/24br` vs `285L/47br`, `1,228` vs `1,427` SQL statements on the 50-project fixture, and uniform `0` net-new project-alias counts on repeat sync.
2. **Why a tiny targeted reconciliation successor (~15–20 LOC) is recommended on top of Candidate T:**
   - Independent G2 testing exposed **2 genuine validation gaps in Candidate T** (both caused by the same single omission: `_sync_project_legacy_aliases` queries `legacy_project_id` aliases only by `alias_value = str(legacy_id)` and never by `entity_id = project_uid`):
     1. `conflicting_legacy_project_id_extra_alias_on_same_project_uid` (corrupt second `legacy_project_id='999'` row attached to the same `project_uid`).
     2. `orphaned_legacy_project_id_different_value_on_deterministic_uid` (orphaned `legacy_project_id='999'` row on deterministic `project_uid` when `v2_projects` row is absent).
   - **Minimal Successor Scope (NO code changes performed here):**
     1. In `v2_records/schema.py` (based on `6d4443a1`), add a ~15-LOC reverse-direction check querying `v2_entity_aliases WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND entity_id = ?` (rejecting any `alias_value != str(legacy_id)` with `AliasHistoryCorruptionError`, both when `v2_projects` already exists and when absent for deterministic `project_uid`).
     2. Optionally raise `AliasHistoryCorruptionError` (instead of base `AliasError`) on empty `projects.slug` for uniform error taxonomy, and either promote/document the two sibling validation helpers (`_load_and_validate_slug_rows`, `_load_and_validate_alias_rows`).
     3. Port Iris's unique regression cases (`two_simultaneous_open_slugs_same_project`, `rollback_v2_migrations` post-rename roundtrip) plus the 33 neutral G2 invariants into the canonical R3 test suite, targeting **`33/33`** neutral invariants passing alongside `0` regressions on the full suite.
3. **If Owner Requires Verbatim Selection of One Existing Pinned SHA (No Successor Commit):**
   - Select **Candidate T (`6d4443a10ac23bea4103f6f58aacdc3feca70d7a`)** over Candidate I (`a2cd639db65cfcc12f6d62098190df1da739c325`), and track the reverse-direction `legacy_project_id` check as a small follow-up hardening item prior to `RIALU-009` live dry-run.

### 6.3 Retained Gates, Residual Risks & Companion Artifacts
- **Residual Risks:**
  - *Both-timelines-wiped boundary (Scenario C):* Neither candidate rejects a `v2_projects` row whose `project_slug_history` AND `legacy_slug` aliases were *both* deleted, because that state is structurally identical to a pre-linked `create_project(..., legacy_project_id=...)` row prior to first backfill. If stricter detection for deterministic `prj_leg_*` rows is later desired, it can be gated on `project_uid.startswith("prj_leg_")`.
  - *Pre-seeded slug history + `create_project` ordering (Scenario D):* Tulip rejects manual `backfill_project_slug_history` followed by `create_project` before `sync_legacy_backfill` (deliberate tradeoff to catch deleted aliases on unrenamed tracked projects).
  - *Offline CPU-only scope:* All tests ran on disposable SQLite fixtures under `TZ=UTC RIALU_TEST=1`.
- **Retained Owner & Workspace Gates:** Preferred canonical SHA (`6d4443a1` + optional minimal successor) awaits **explicit owner disposition**. Workspace reconciliation with W7 (`002`/`005`), `RIALU-000-R4-REVIEW`, `RIALU-003`, `RIALU-004`, `RIALU-009`, privileged authority, `COST-001`, production deployment, and commercial release all remain **HELD**.
- **Companion Machine-Readable Matrix:** [matrix.json](matrix.json)
- **Neutral Verification Suite & Differential Harness:** [r3_common_invariants_suite.py](../../../tests/r3_compare/r3_common_invariants_suite.py) and [diff_harness.py](../../../tests/r3_compare/diff_harness.py)
