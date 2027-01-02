# RIALU-001-R4 — Canonical Post-Rename Backfill Reconciliation Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-001-R4.md](../../../briefs/RIALU-001-R4.md) (`Status: done`)  
**Authority:** `docs/v2/owner-disposition-wave8-2026-12-30.md` and `docs/v2/wave9-execution.md`  
**Host:** `tulip` (CPU-only Linux `7.0.0-43-generic` x86_64, 24 cores, 62 GiB RAM / 52 GiB available, 2.6 TiB free disk)  
**Execution Branch:** `dev/v2.0-rialu-001-r4`  
**Worktree:** `/home/Projects/rialu-wt-001-r4`  
**Frozen Tested Commit:** `b3122ec6f25f111fc41e184ea62f4732aa86ac30` (`tree 81ce45912b123831f4af0e04deb7beece3024ae5`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(certifies faithful offline CPU-only G0–G3 qualification of frozen tested commit `b3122ec6f25f111fc41e184ea62f4732aa86ac30` ONLY — NOT owner acceptance, NOT W7 workspace merge, NOT live migration, NOT `003`/`004`/`009` release, NOT authority or cost clearance, NOT deployment or `main` merge)*

---

## 1. Executive Summary & Recommendation

`RIALU-001-R4` reconciles the Wave 8 backfill implementation on top of Tulip's pinned `RIALU-001-R3` candidate (`307501d7` / tested `6d4443a1`) by adding surgical reverse-direction `legacy_project_id` validation (by `entity_id = project_uid` in addition to forward `alias_value = str(legacy_id)`) in `v2_records/schema.py::_sync_project_legacy_aliases`, documenting owner-adopted net-new project `aliases_registered` semantics vs retained non-project row-processed semantics in `docs/v2/data-model.md`, preserving both original R3 candidates and all frozen comparison evidence byte-for-byte, and qualifying all applicable suites and diagnostic probes against the frozen tested commit `b3122ec6f25f111fc41e184ea62f4732aa86ac30`.

- **All applicable raw suites green:**
  - Exact `602 + 27 + 22` combined hypothesis (`--ignore=tests/v2/test_rialu_001_r4_reverse_identity_reconciliation.py`): **`651 passed, 0 failed`** (`651` unique nodeids, `0` duplicates, `12` pre-existing warnings, `27.70s`).
  - Full unfiltered raw suite (`602 + 27 + 22 + 12` R4 reverse-identity regressions): **`663 passed, 0 failed`** (`663` unique nodeids, `0` duplicates, `0` skipped, `0` xfailed, `12` pre-existing warnings, `27.91s`).
  - Frozen neutral common-invariants suite (`tests/r3_compare/r3_common_invariants_suite.py`, unchanged `sha256:ac5a95b2...`): **`33 passed, 0 failed`** (`1.88s`), closing both genuine reverse-direction defects that failed (`31/33`) on original Tulip `6d4443a1`.
  - New R4 reverse-identity regression suite (`tests/v2/test_rialu_001_r4_reverse_identity_reconciliation.py`): **`12 passed, 0 failed`** on R4 (`0.49s`) vs **`11 failed, 1 passed`** on original Tulip `6d4443a1` (`0.50s`).
  - Unchanged Tulip native suite (27): **`27 passed, 0 failed`** (`1.25s`).
  - Versioned Iris net-new adapted copy (22, 2-line count-only diff): **`22 passed, 0 failed`** (`1.08s`).
  - Frozen original Iris native suite (22, exact `sha256:b186ba56...`): **`21 passed, 1 failed`** (`1.12s`) — ONLY the documented count-semantics assertion on line 228 (`assert 0 == 1`), zero hidden errors.
  - W5 explicit backfill probe (unchanged `sha256:e3975d6a...`): **`1 passed, 0 failed`** (`0.06s`).
  - Unresolved non-backfill diagnostic probes preserved explicitly: W3 **`1P / 2F`**, R2 authority **`0P / 20F`**, COST-001-PREP **`0P / 11F`**.
- **Owner Recommendation:** Accept frozen tested commit `b3122ec6f25f111fc41e184ea62f4732aa86ac30` (`tree 81ce45912b123831f4af0e04deb7beece3024ae5`) as the canonical post-rename backfill implementation, keeping W7 workspace reconciliation, `003`/`004`/`009` release, authority/cost tracks, live migration, deployment, and `main` merge separately gated pending explicit owner disposition.

---

## 2. G0 — Preflight, Provenance & Baseline Reproduction

### 2.1 Assignment Preflight & Environment
Verified prior to any repository modification:
- **Hostname:** `tulip` (matches assigned host `Tulip`, case-insensitive).
- **Working directory:** `/home/Projects/rialu-wt-001-r4`.
- **Brief & Status:** `briefs/RIALU-001-R4.md` (`RIALU-001-R4`, `Status: ready` at start).
- **Branch & Registration SHA:** `dev/v2.0-rialu-001-r4` at `7cc4470c3a04ff2273d4ac0c87db21c946bdc024` (`tree 253d1bd43dd870e7ff0af5fbe5c08a6c898a9887`, matches `origin/dev/v2.0-wave9-spec`, parent `1283758e4d47e2ec4f4eeef7869e9308681963bf`).
- **Clean Worktrees:** All 8 worktrees (`/home/Projects/rialu`, `rialu-000-r2-review`, `rialu-cost-001-prep`, `rialu-wt-001-r3`, `rialu-wt-001-r3-compare`, `rialu-wt-001-r4`, `rialu-wt-005`, `rialu-wt-w4-integration-001`) verified clean before and after execution; both original R3 candidate branches/refs preserved untouched.
- **Runtime Environment:** `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`, `RIALU_DB` unset, `/tmp/venv-rialu-w4-integration-001/bin/python` (`Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0`), CPU-only, disposable per-test SQLite databases only.

### 2.2 Pinned Inputs & Source Lineage Verification

| Role | Commit SHA | Tree SHA | Verification |
| --- | --- | --- | --- |
| **Wave 9 registration** (`origin/dev/v2.0-wave9-spec`) | `7cc4470c3a04ff2273d4ac0c87db21c946bdc024` | `253d1bd43dd870e7ff0af5fbe5c08a6c898a9887` | Exact match; parent `1283758e` |
| **Pinned Tulip R3 report tip** (`origin/research/rialu-001-r3-tulip`) | `307501d70bb637086467864c67c4faf257a11023` | `0c10c0938d6ddb727228bf83890185bed4521f3b` | Merged `--no-ff` (`b822c14`); report-only delta above `6d4443a1` (0 source drift) |
| **Pinned Tulip R3 tested commit** | `6d4443a10ac23bea4103f6f58aacdc3feca70d7a` | `934dce6f5e96c048c246ba0fb10a71a5d849b2da` | Exact match; descends from W5 `8a93f5e0` |
| **Pinned Compare evidence tip** (`origin/research/rialu-001-r3-compare`) | `4a73e9ee9fb06c525b0fba0eb6e95b8710f91579` | `336886ea96242f91adcab7fde049d92fd2134e00` | Inspected (5 evidence-only files), merged `--no-ff` (`7fbe032`); bytes unchanged |
| **Pinned Iris R3 report tip** *(reference only — NOT merged)* | `eab18a3d5840f83ec16329c18e141669d7e38ec2` | `9fd1e2902c191ff1e8d1dcd250b67d9bbb4c8416` | Verified locally; NOT merged |
| **Pinned Iris R3 tested commit** *(reference only — NOT merged)* | `a2cd639db65cfcc12f6d62098190df1da739c325` | `5af14f038c1e1a3fd0e34b8f5584559d1b1333c0` | Verified locally; exact source of frozen Iris test file (`sha256:b186ba56...`) |
| **Common W5 report tip** | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | `0a979eb4aac9e6c7eaf99ec5db723647efc39eb4` | Verified common ancestor of both R3 candidates |
| **Common W5 tested commit** | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | `206978abfeb9779adbfe43b459611369b1b4532a` | Exact tree match |
| **R4 frozen tested commit** | `b3122ec6f25f111fc41e184ea62f4732aa86ac30` | `81ce45912b123831f4af0e04deb7beece3024ae5` | All G2 qualification runs executed against this exact clean commit |

### 2.3 Pre-Edit G0 Baseline Reproduction (On Merge Base `7fbe032`, Before Any Source Changes)

| Suite | Raw Command (env: `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`) | Result | Failure Reason |
| --- | --- | --- | --- |
| Native unfiltered | `pytest -q` | **`629 passed, 0 failed`** (`12` warnings, `23.79s`) | None |
| W5 explicit probe | `pytest -q tests/w5_integration/known_defect_probes_red.py` | **`1 passed, 0 failed`** (`0.07s`) | None |
| Iris frozen cross-test | `PYTHONPATH=. pytest -q <frozen_iris_copy> --tb=short` | **`21 passed, 1 failed`** (`1.05s`) | Line 228 count-only mismatch (`assert 0 == 1` on `sync_r1["aliases_registered"]`) |
| Combined raw | `PYTHONPATH=. pytest -q tests <frozen_iris_copy> --tb=short` | **`650 passed, 1 failed`** (`23.44s`) | Same single count-only mismatch |
| Neutral frozen 33 | `pytest -q tests/r3_compare/r3_common_invariants_suite.py --tb=short` | **`31 passed, 2 failed`** (`1.95s`) | Two genuine `DID NOT RAISE` failures: `conflicting_legacy_project_id_extra_alias_on_same_project_uid` & `orphaned_legacy_project_id_different_value_on_deterministic_uid` |

---

## 3. G1 — Surgical Implementation & Count Semantics Documentation

### 3.1 Surgical Diff in `v2_records/schema.py` (`+35 / -9`, net `+26` lines)
Inside `_sync_project_legacy_aliases`, Tulip previously validated `legacy_project_id` aliases only in the **forward** direction (`alias_value = str(legacy_id)`). `RIALU-001-R4` adds a **reverse** indexed query by `entity_id = project_uid` (using existing `idx_v2_aliases_entity`, zero DDL changes):

```diff
--- a/v2_records/schema.py
+++ b/v2_records/schema.py
@@ -368,21 +368,47 @@ def _sync_project_legacy_aliases(
     """
     registered = 0
 
-    # 1. Validate or register legacy_project_id alias
+    # 1. Validate or register legacy_project_id alias (forward by alias_value and reverse by project_uid)
+    legacy_id_str = str(legacy_id)
     pid_rows = _load_and_validate_alias_rows(
         conn,
         entity_type="project",
         alias_kind="legacy_project_id",
-        alias_value=str(legacy_id),
+        alias_value=legacy_id_str,
     )
-    if not had_prior_v2_project and pid_rows:
+    uid_pid_rows = conn.execute(
+        """
+        SELECT alias_value, valid_from_utc, valid_to_utc
+        FROM v2_entity_aliases
+        WHERE entity_type = 'project' AND alias_kind = 'legacy_project_id' AND entity_id = ?
+        ORDER BY alias_value ASC, valid_from_utc ASC
+        """,
+        (project_uid,),
+    ).fetchall()
+    if not had_prior_v2_project and (pid_rows or uid_pid_rows):
+        orphan_values = sorted(
+            {legacy_id_str for _ in pid_rows} | {str(r["alias_value"]) for r in uid_pid_rows}
+        )
+        raise AliasHistoryCorruptionError(
+            entity_type="project",
+            alias_kind="legacy_project_id",
+            alias_value=legacy_id_str,
+            detail=(
+                f"legacy_project_id alias(es) {orphan_values!r} already exist for project "
+                f"{legacy_id} ({project_uid!r}) even though v2_projects row was absent"
+            ),
+        )
+    conflicting_uid_values = sorted(
+        {str(r["alias_value"]) for r in uid_pid_rows if r["alias_value"] != legacy_id_str}
+    )
+    if conflicting_uid_values:
         raise AliasHistoryCorruptionError(
             entity_type="project",
             alias_kind="legacy_project_id",
-            alias_value=str(legacy_id),
+            alias_value=legacy_id_str,
             detail=(
-                f"legacy_project_id alias already exists for project {legacy_id} "
-                f"even though v2_projects row was absent"
+                f"project {legacy_id} ({project_uid!r}) has conflicting legacy_project_id "
+                f"alias value(s) {conflicting_uid_values!r}"
             ),
         )
```

- **Fail-closed guarantees:** Rejects atomically (inside existing `atomic_write_savepoint(conn, "sp_sync_legacy_backfill")`) both:
  1. Any orphaned `legacy_project_id` alias attached to deterministic `project_uid` when no `v2_projects` row exists (whether same-value, different-value, open, closed, empty, or malformed timestamp).
  2. Any extra or conflicting `legacy_project_id` alias (`alias_value != str(legacy_id)`) attached to an already-tracked `project_uid` (open, closed, empty, malformed timestamp, missing expected ID, or nullable `created_at`).
- **Preserved Tulip invariants:** Zero refactoring, zero DDL/migration changes, zero public signature changes; all Tulip strict missing-history/missing-alias checks, nullable `projects.created_at` handling, custom prelinked `create_project(..., legacy_project_id=...)` handling, temporal/transaction invariants, v1 originals, and all 6 pinned migration checksums remain intact.

### 3.2 Count Semantics & Caller Inspection (`docs/v2/data-model.md`)
- Documented owner-adopted **net-new** semantics for project aliases (`legacy_project_id` and `legacy_slug`: `0` on idempotent repeat when valid existing project aliases are retained) vs retained **row-processed** semantics for non-project legacy entity aliases (`decisions`, `sessions`, `milestones`, `worklog`, `agents`, `machine_heartbeats`).
- Inspected all callers of `sync_legacy_backfill` and `aliases_registered` across the codebase: the sole runtime caller is `v2_records/migrations.py:158` (`apply_v2_migrations`), which aggregates the returned dictionary into `"backfill"`. Zero consumers branch on `aliases_registered`; no unrelated consumers were modified.

---

## 4. G2 — Qualification Results (Executed Against Frozen Tested Commit `b3122ec6`)

### 4.1 Raw Suite Outcomes & Nodeid Accounting

| Suite / Invocation | Raw Command (`CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`) | Passed | Failed | Skipped / Xfail | Warnings | Duration | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Full unfiltered raw suite** | `pytest -q` | **663** | **0** | 0 / 0 | 12 | `27.91s` | `663` unique nodeids (`0` dupes) = `602` W5 + `27` Tulip + `22` Iris net-new + `12` R4 reverse-ID |
| **Exact 651 hypothesis** (`602+27+22`) | `pytest -q --ignore=tests/v2/test_rialu_001_r4_reverse_identity_reconciliation.py` | **651** | **0** | 0 / 0 | 12 | `27.70s` | `651` unique nodeids (`0` dupes), exact target met |
| **Frozen neutral suite (33)** | `pytest -q tests/r3_compare/r3_common_invariants_suite.py` | **33** | **0** | 0 / 0 | 0 | `1.88s` | Unchanged bytes (`sha256:ac5a95b2...`); was `31P/2F` on original Tulip `6d4443a1` |
| **Tulip native suite (27)** | `pytest -q tests/v2/test_rialu_001_r3_post_rename_backfill.py` | **27** | **0** | 0 / 0 | 0 | `1.25s` | Unchanged bytes (`sha256:b580f34c...`) |
| **Versioned Iris net-new copy (22)** | `pytest -q tests/v2/test_rialu_001_r4_iris_backfill_net_new_counts.py` | **22** | **0** | 0 / 0 | 0 | `1.08s` | 2-line count-only diff vs frozen Iris (§4.2) |
| **New R4 reverse-ID regressions (12)** | `pytest -q tests/v2/test_rialu_001_r4_reverse_identity_reconciliation.py` | **12** | **0** | 0 / 0 | 0 | `0.49s` | Proven `11F/1P` on original Tulip `6d4443a1` (`0.50s`) |
| **Frozen original Iris suite (22)** | `pytest -q tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py --tb=short` | **21** | **1** | 0 / 0 | 0 | `1.12s` | Exact `sha256:b186ba56...`; ONLY line 228 count mismatch (`assert 0 == 1`) |
| **W5 explicit backfill probe** | `pytest -q tests/w5_integration/known_defect_probes_red.py` | **1** | **0** | 0 / 0 | 0 | `0.06s` | Unchanged `sha256:e3975d6a...` |
| **W3 historical probes** | `pytest -q tests/w3_integration/known_defect_probes_red.py --tb=no` | **1** | **2** | 0 / 0 | 3 | `0.17s` | Expected unresolved R2 authority probes (no authority clearance claimed) |
| **R2 authority red findings** | `pytest -q tests/r2_review/red_findings_r2_review.py --tb=no` | **0** | **20** | 0 / 0 | 0 | `0.06s` | Expected unresolved R2 authority probes (no authority clearance claimed) |
| **COST-001-PREP desired invariants** | `pytest -q tests/cost_prep/desired_invariants_red.py --tb=no` | **0** | **11** | 0 / 0 | 3 | `0.50s` | Expected unresolved billing/deploy probes (no cost clearance claimed) |

*Note on the 12 pre-existing warnings in unfiltered `pytest -q`:* identical to W5/R3 baseline (`StarletteDeprecationWarning` in `fastapi/testclient.py`, `AuthSettings.validate_token_resource` deprecation in `foxxe_mcp`/`pydantic_settings`, and `os.fork()` multi-threaded deprecation in `tests/test_pty_terminal.py`). Zero new warnings introduced by `RIALU-001-R4`.

### 4.2 Exact Diff & Original Trace for Versioned Iris Net-New Copy
Original frozen Iris file `tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py` (`sha256:b186ba5678eff9ac56006c6cc6e2e0d00d4ee59d48fcbaae1f01cb883b57a144`) fails on exactly one historical count-semantics assertion (zero hidden errors):

```text
_ test_r3_repeat_backfill_after_single_and_multiple_renames_with_exact_half_open_boundaries _
tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py:228: in test_r3_repeat_backfill_after_single_and_multiple_renames_with_exact_half_open_boundaries
    assert sync_r1["aliases_registered"] == 1  # legacy_project_id only; legacy_slug retained
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   assert 0 == 1
1 failed, 21 passed in 1.12s
```

Exact `diff -u` between frozen original (`b186ba56...`) and versioned applicable copy `tests/v2/test_rialu_001_r4_iris_backfill_net_new_counts.py` (`f0421875...`) — literally only lines 228 and 257 changed (`== 1` -> `== 0`), with zero invariant weakening:

```diff
--- tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py
+++ tests/v2/test_rialu_001_r4_iris_backfill_net_new_counts.py
@@ -225,7 +225,7 @@
         sync_r1 = sync_legacy_backfill(conn)
         assert sync_r1["slug_history_inserted"] == 0
         assert sync_r1["v2_projects_inserted"] == 0
-        assert sync_r1["aliases_registered"] == 1  # legacy_project_id only; legacy_slug retained
+        assert sync_r1["aliases_registered"] == 0  # owner-adopted net-new project alias semantics (RIALU-001-R4)
         assert _snapshot_alias_and_slug_tables(conn) == snap_after_r1
 
     db_mod.init_db(include_v2=True)
@@ -254,7 +254,7 @@
         sync_r3 = sync_legacy_backfill(conn)
         assert sync_r3["slug_history_inserted"] == 0
         assert sync_r3["v2_projects_inserted"] == 0
-        assert sync_r3["aliases_registered"] == 1
+        assert sync_r3["aliases_registered"] == 0  # owner-adopted net-new project alias semantics (RIALU-001-R4)
         assert _snapshot_alias_and_slug_tables(conn) == snap_after_r3
 
         # Stable project identity & v1 metadata preserved
```

### 4.3 Independent Red-to-Green Proof, Snapshot Equivalence, Concurrency & Bounded Scale
- **Both neutral reds proven RED on original Tulip (`6d4443a1`) and GREEN on R4 (`b3122ec6`):**
  - Independent run in detached worktree of `6d4443a1`: neutral suite `31 passed, 2 failed` (`1.79s`); R4 reverse-identity suite `11 failed, 1 passed` (`0.50s`).
  - Identical suites on frozen R4 `b3122ec6`: neutral suite `33 passed, 0 failed` (`1.88s`); R4 reverse-identity suite `12 passed, 0 failed` (`0.49s`).
- **Exact Final DB Snapshot Equivalence (`tests/r3_compare/diff_harness.py`):**
  - Original Tulip (`6d4443a1`) vs R4 (`b3122ec6`): `snapshot_a_identical = True`, `snapshot_b_identical = True`, Scenario C & Scenario D behavior identical.
  - Original Iris (`a2cd639d`) vs R4 (`b3122ec6`): `snapshot_a_identical = True`, `snapshot_b_identical = True`.
- **Repeated Concurrency Schedule:** 5 consecutive runs × 3 concurrency tests (`test_nc_10` with 5 internal 4-thread barrier race iterations = 25 total neutral barrier races + 5 Tulip concurrent rename/backfill races + 5 Iris multi-thread races) -> **`5/5` runs green (`0.74s, 0.69s, 0.70s, 0.71s, 0.74s`), zero flakes, zero deadlocks, zero duplicates**.
- **Bounded-Scale Comparative Observations (50 projects × 3 renames + 200 legacy decisions, 5 repeated runs, disposable SQLite on `tulip` — diagnostic only, no production performance claim):**
  - Iris (`a2cd639d`): `1,427` SQL statements/run, timings `[7.853, 7.745, 7.730, 7.708, 7.683]` ms, median **`7.730 ms`**.
  - Tulip (`6d4443a1`): `1,228` SQL statements/run, timings `[6.843, 6.783, 6.733, 6.688, 6.678]` ms, median **`6.733 ms`**.
  - R4 (`b3122ec6`): `1,278` SQL statements/run (`+50` indexed reverse `SELECT`s = 1 per project, still `149` fewer SQL statements than Iris), timings `[7.117, 6.915, 6.928, 6.962, 6.908]` ms, median **`6.928 ms`**.
- **Tables & Six Pinned Migration / Contract Checksums:**
  - Default `init_db(include_v2=False)`: **`23`** active v1 tables (exact match to `V1_ACTIVE_TABLES`).
  - Explicit `init_db(include_v2=True)`: **`51`** tables.
  - All 6 pinned migration checksums verified byte-for-byte identical:
    - `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
    - `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
    - `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
    - `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
    - `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
    - `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6`
  - Unchanged contract checksums: `docs/v2/contracts/policy-schema-v2.json` (`5fe63120...`), `docs/v2/contracts/policy-v2.json` (`3cb3123b...`).

### 4.4 Key File SHA-256 Checksums

| Path | SHA-256 | Status |
| --- | --- | --- |
| `v2_records/schema.py` | `41374c2acb4ff5ae15e834dec1286818411a74ab2a21f5cec65e79db76979044` | Surgical R4 update (from Tulip `227f19f6...`) |
| `docs/v2/data-model.md` | `239d7d0ff85a1ce10334f93fc3fe3e044e81088725369ef13af9f45d2589f299` | Updated R4 reverse-ID & count semantics docs |
| `tests/v2/test_rialu_001_r3_post_rename_backfill.py` | `b580f34c3ec9390bed19e443b45d37fe73e346352d5e7fd4a7d4a48a655df3ca` | Preserved byte-for-byte unchanged |
| `tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py` | `b186ba5678eff9ac56006c6cc6e2e0d00d4ee59d48fcbaae1f01cb883b57a144` | Exact frozen Iris original (explicit invocation only) |
| `tests/v2/test_rialu_001_r4_iris_backfill_net_new_counts.py` | `f0421875862a1577d0d94d07e09570850f749a1be6d854fab04a70717517c8e5` | Versioned applicable copy (2-line count-only diff) |
| `tests/v2/test_rialu_001_r4_reverse_identity_reconciliation.py` | `d3ff93fa6cbb59b5e29fd57b389cf587c81abed89e929168066c93616dcd49b8` | 12 targeted reverse-identity regressions |
| `tests/r3_compare/r3_common_invariants_suite.py` | `ac5a95b268a85d9735b48dd7cca008d6aef2673566ac7c577a6b3e02baa7068c` | Preserved byte-for-byte unchanged |
| `tests/r3_compare/diff_harness.py` | `baf9ff9648f722dc586094927edcb7eba80dbd5a2394bc25a60e045571a7265e` | Preserved byte-for-byte unchanged |
| `tests/w5_integration/known_defect_probes_red.py` | `e3975d6ad6261e1414aa486378e4cc9f29f5aa35de1fad269df2364a7facc71d` | Preserved byte-for-byte unchanged |
| `reports/v2/RIALU-001-R3-COMPARE/report.md` | `fe19f572efdc4e9d9a312576cb3639d55898d36134abb5a8a6f30e9a298450c2` | Preserved byte-for-byte unchanged |
| `reports/v2/RIALU-001-R3-COMPARE/matrix.json` | `b852f8964b5eee23bce3a350c37be6f9a4b26947e4db3c0a67421fd9546cd301` | Preserved byte-for-byte unchanged |

---

## 5. Limitations, Retained Holds & Companion Artifacts

- **Known Residual Boundaries:**
  - *Both-timelines-wiped boundary (Scenario C):* A `v2_projects` row whose `project_slug_history` AND `legacy_slug` rows were both deleted remains structurally identical to a legitimate pre-linked `create_project(..., legacy_project_id=...)` prior to first backfill (unless later distinguished by deterministic `prj_leg_*` prefix).
  - *Pre-seeded slug history + manual `create_project` ordering (Scenario D):* Remains fail-closed by design to preserve Tulip's strict missing-alias detection on unrenamed tracked projects.
  - *Offline CPU-only scope:* Executed on disposable SQLite databases under `TZ=UTC RIALU_TEST=1`; bounded-scale SQL/timing figures are comparative fixture diagnostics only.
- **Explicitly Retained Holds:** No W7 workspace reconciliation, no live migration, no `RIALU-003`/`004`/`009` release, no authority (`RIALU-000-R5`/`R5-REVIEW`/`TIMIRE-SEC-001`/`GATE-008-PARITY-0`/`RIALU-SEC-001`/`RIALU-008`) or `COST-001` clearance, no privileged wiring, no deployment, no commercial release, and no `main` merge.
- **Companion Artifacts:** [summary.json](summary.json) and [test-manifest.txt](test-manifest.txt).
