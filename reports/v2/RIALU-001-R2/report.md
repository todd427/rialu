# RIALU-001-R2 — Temporal Alias Integrity & Unambiguous Resolution Qualification Report

**Date:** 2026-12-30  
**Execution Branch:** `dev/v2.0-rialu-001-r2`  
**Isolated Worktree:** `/home/Projects/rialu-v2-001-r2` (CPU-only Linux x86_64, Iris, 24 cores, 125 GiB RAM)  
**Exact Implementation Commit SHA:** `0dcc0cdd759abfbd4ff7c871bec3afd40cdd67db` *(tree `728f925e57721e1f7583069cb9ed3434e850f355`)*  
**Engineering Verdict:** **`PASS_ENGINEERING`**  
**Owner Review:** **`PENDING`** *(an engineering verdict never substitutes for owner acceptance; external alias/rename functionality remains held until owner acceptance and integration; live migration remains unapproved)*

---

## 1. Pinned Inputs, Ancestry & Environment Verification

| Input / Milestone | Ref / Source | Verified Commit SHA | Tree / Ancestry Check |
| --- | --- | --- | --- |
| **Canonical Wave 3 baseline (`G-base`)** | `origin/integration/rialu-v2-baseline-w3` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | Verified ancestor of both Wave 5 registration and `RIALU-001-R1` |
| **Wave 5 registration commit** | `origin/dev/v2.0-wave5-spec` | `f8acd895c0da822ad6a988973b0da646fcd76c30` | Branch start point for `dev/v2.0-rialu-001-r2` |
| **Accepted `RIALU-001-R1` tip** | `origin/dev/v2.0-rialu-001-r1` | `ee6bb4517a64d441fdbfd00ccb4bc54e22395267` *(tested `a87461615a9ce4d078f7f162d197737b4aecc02d`)* | Merged `--no-ff` cleanly with zero conflicts |
| **Pre-fix merge base on R2 branch** | `dev/v2.0-rialu-001-r2~1` | `9fad2450e95b357f135454bb36611407bc6f5295` | Tree `5f77bed58133dc9b7be7eee509a46565eb13e402` |
| **Tested R2 implementation commit** | `dev/v2.0-rialu-001-r2` | `0dcc0cdd759abfbd4ff7c871bec3afd40cdd67db` | Tree `728f925e57721e1f7583069cb9ed3434e850f355` |

- **Environment:** Disposable Python `3.12.3` virtualenv outside the repository (CPU-only, `sqlite3 3.45.1`, `pytest 9.2.0`, `fastapi 0.170.7`, `httpx 0.29.0`, `git 2.43.0`) under `RIALU_TEST=1` with per-test disposable SQLite databases.
- **Safety Boundary:** Zero live databases touched, zero production configs modified, zero network/poller/external rename side effects, `/home/Projects/rialu` (`main`) and sibling worktrees untouched.

---

## 2. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Reproduce and Freeze** | **`PASS`** | Verified Wave 3 (`2135f11`), Wave 5 (`f8acd895`), and accepted `001-R1` (`ee6bb451`) ancestry; re-ran 510-test baseline (`510 passed, 0 failed, 0 skipped, 0 errors`, `18.32s`); audited `v2_records/ids.py`, `slugs.py`, `v2_records/schema.py`, `v2_records/migrations.py`, `v2_records/repository.py`, and all callers; froze 13 synthetic tests on unchanged `001-R1` reproducing **11 real invariant violations** while both controls (`positive historical query` + `001-R1 opt-in/checksums`) passed (`11 failed, 2 passed`). |
| **G1 — Canonical Temporal Resolution** | **`PASS`** | Unified UTC parsing (`parse_utc`), canonical formatting (`format_canonical_utc`/`normalize_utc`), and half-open `[from, to)` interval evaluation (`instant_in_interval`, `intervals_overlap`) in one shared implementation with zero circular imports across all 3 import orders; eliminated SQLite lexical timestamp comparisons; eliminated expired-alias fallback and silent `LIMIT 1` ambiguity; implemented strict duplicate-row and corruption detection (`AliasAmbiguityError`, `AliasConflictError`, `AliasHistoryCorruptionError`, `SlugHistoryCorruptionError`), structured `resolve_alias_detail()` distinguishing `active`/`historical`/`future`/`expired`/`absent`, and `BEGIN IMMEDIATE` + `SAVEPOINT` transactional writes in `register_alias`, `close_alias`, and `record_project_slug_rename`. |
| **G2 — Compatibility and Qualification** | **`PASS`** | Preserved `001-R1` default v1-only startup (`include_v2=False`), explicit opt-in, all **6 pinned migration checksums** verbatim, all 23 v1 tables, legacy numeric IDs, non-ASCII legacy slugs (`dréacht`), and every existing 001/001-R1 test untouched; used a safe Python UTC comparison adapter over preexisting mixed-format rows (zero destructive migration or checksum rewrite); verified preexisting mixed-format fixtures, exact millisecond/microsecond/timezone boundaries, alias reuse & re-acquisition, bounded windows, 4-thread x 10-trial concurrent barrier races, and mid-write SQLite trigger abort rollback; full unfiltered suite: **`526 passed, 0 failed, 0 skipped, 0 errors`** (`21.24s`, `89%` coverage across `db.py`, `slugs.py`, `v2_records/`). Documented deferred `RIALU-003`/`004`/`009` external wiring requirements. |
| **G3 — Report and Stop** | **`PASS`** | Recorded exact SHAs, frozen before/after test mapping, design justifications (including duplicate-row policy and safe adapter rationale), coverage, deferred wiring checklist, and rollback instructions; preserved original `reports/v2/RIALU-001/report.md` and `reports/v2/RIALU-001-R1/report.md` untouched; confirmed strictly allowed paths and `0` public-repo hygiene hits; marked `briefs/RIALU-001-R2.md` done, pushed branch, verified remote SHA == local HEAD, and stopped for owner review. |

---

## 3. G0 Source Audit & Before/After Red-to-Green Evidence

### 3.1 Audited Alias/Slug Surfaces & Pre-Fix Defects

| Surface | Pre-Fix Defect (`9fad2450` / `ee6bb451`) | Post-Fix Behaviour (`0dcc0cdd`) |
| --- | --- | --- |
| `v2_records/ids.py:resolve_alias` (`at_utc=None`) | Fell back to the latest closed/expired alias when no open row existed; used `ORDER BY valid_from_utc DESC LIMIT 1` hiding multiple open aliases; returned future-dated open rows as current. | Evaluates parsed UTC `datetime`s against `now_utc`; returns `entity_id` iff exactly one mapping is active; closed/expired and future-dated return `None`; overlapping rows raise `AliasAmbiguityError`; malformed/inverted rows raise `AliasHistoryCorruptionError`. |
| `v2_records/ids.py:resolve_alias` (`at_utc!=None`) | Used SQLite lexical string comparisons (`valid_from_utc <= ? AND ? < valid_to_utc`) and `LIMIT 1`; failed on mixed precision (`Z` vs `.000Z` vs `.5Z`), SQLite space timestamps, and timezone offsets; `at_utc=""` raised `AssertionError`. | Safe comparison adapter parses all rows via shared `parse_utc` and checks `[from_dt, to_dt)` in Python; validates pairwise disjointness across the alias timeline; raises `ValueError` on malformed `at_utc`. |
| `v2_records/ids.py:register_alias` | Used `INSERT OR IGNORE` with zero interval overlap checks; silently dropped PK collisions from competing entities; accepted `valid_to_utc <= valid_from_utc`; guessed epoch `1970-01-01` on `valid_from_utc=""`. | Runs inside `BEGIN IMMEDIATE` + `SAVEPOINT`; rejects malformed timestamps (`ValueError`) and non-positive intervals (`AliasError`); exact semantic retries (including timezone-equivalent spellings) are idempotent no-ops; any interval overlap raises `AliasConflictError`. |
| `slugs.py:record_project_slug_rename` | Truncated sub-second timestamps via `format_sqlite_utc`; wrote `YYYY-MM-DDTHH:MM:SSZ` to `v2_entity_aliases` (mismatching `.000Z`); silently guessed `now()` on malformed `changed_at`; omitted target-slug interval overlap checks and savepoint rollback. | Uses single shared `normalize_utc` across `project_slug_history`, `projects.updated_at`, and `v2_entity_aliases`; rejects malformed `changed_at` (`ValueError`) and overlapping/backdated renames (`SlugCollisionError`/`SlugError`); executes atomically inside `BEGIN IMMEDIATE` + `SAVEPOINT`. |
| `slugs.py:project_for_slug` | Silently skipped rows with malformed `from_ts`; treated malformed `to_ts` as open forever (`None`); collapsed duplicate overlapping rows for the same `project_id`; returned future-dated open rows on `at=None`. | Strictly parses every row (`SlugHistoryCorruptionError` on malformed/inverted rows); enforces pairwise disjointness even for same-project duplicates (`SlugAmbiguityError`); checks `now` on `at=None` so expired and future-dated rows return `None`. |
| `v2_records/ids.py:normalize_utc` / `slugs.py:parse_utc` | Divergent parsers; truncated microsecond precision (`[:-3]`); `normalize_utc("")` returned `None`; accepted date-only strings; `parse_utc` swallowed malformed strings as `None`. | Single shared parser/normaliser (`re.ASCII`); preserves `None` (no guessed time); formats ms as `.mmmZ` and non-zero us as `.ffffffZ`; rejects empty/malformed/date-only/non-ASCII-digit/sub-microsecond-lossy inputs with `ValueError`. |

### 3.2 Before / After Test Mapping (`tests/v2/test_rialu_001_r2_temporal_aliases.py`)

| Test ID | Pre-Fix (`9fad2450`) | Pre-Fix Failure Mode | Post-Fix (`0dcc0cdd`) |
| --- | --- | --- | --- |
| `test_r2_control_positive_historical_query_and_legacy_numeric_ids` | **PASSED (control)** | Positive historical query & legacy numeric ID control | **GREEN (PASSED)** |
| `test_r2_multiple_simultaneous_active_aliases_raise_ambiguity` | **RED (FAILED)** | Silently returned `'prj_leg_2583fa3e25d6fdbd57f89ca9'` instead of raising ambiguity | **GREEN (PASSED)** |
| `test_r2_overlapping_historical_as_of_intervals_raise_ambiguity` | **RED (FAILED)** | Silently returned `'prj_leg_2583fa3e25d6fdbd57f89ca9'` via `LIMIT 1` | **GREEN (PASSED)** |
| `test_r2_closed_only_alias_returns_none_for_current_but_resolves_historically` | **RED (FAILED)** | Silently fell back to expired `'prj_leg_25b767e9f2ca200f5479b5d5'` on `at_utc=None` | **GREEN (PASSED)** |
| `test_r2_exact_rename_boundary_mixed_precision_and_timezones` | **RED (FAILED)** | Old alias leaked `'prj_leg_25b767e9f2ca200f5479b5d5'` at exact close instant (`'.000Z' < 'Z'`) | **GREEN (PASSED)** |
| `test_r2_preexisting_mixed_format_stored_rows_compare_without_lexical_bugs` | **RED (FAILED)** | Returned wrong entity (`uid_49` instead of `uid_130`) on mixed `+02:00`/`Z`/`.000Z` boundary | **GREEN (PASSED)** |
| `test_r2_alias_reuse_immediate_handoff_reacquisition_and_stable_legacy_ids` | **RED (FAILED)** | Allowed backdated rename overlapping prior holder without raising `SlugCollisionError` | **GREEN (PASSED)** |
| `test_r2_distinguish_current_open_future_validity_historical_and_absence` | **RED (FAILED)** | Future-dated `2099-01-01` alias falsely resolved as current (`at_utc=None`) | **GREEN (PASSED)** |
| `test_r2_malformed_timestamps_and_corrupted_history_fail_closed_with_no_guessed_time` | **RED (FAILED)** | Empty/malformed timestamp did not raise `ValueError`; corrupted history skipped/misread | **GREEN (PASSED)** |
| `test_r2_register_alias_idempotent_retry_and_conflict_rejection` | **RED (FAILED)** | `INSERT OR IGNORE` silently returned `None` on competing entity PK collision | **GREEN (PASSED)** |
| `test_r2_concurrent_alias_registration_and_rename_serialize_without_overlap` | **RED (FAILED)** | Both concurrent writers returned `'ok'` (`['ok', 'ok']`) instead of 1 winner + 1 conflict | **GREEN (PASSED)** |
| `test_r2_failed_rename_rolls_back_atomically_preserving_history` | **RED (FAILED)** | Rename silently committed over conflicting `v2_entity_aliases` row | **GREEN (PASSED)** |
| `test_r2_preserves_001_r1_opt_in_default_and_all_six_pinned_checksums` | **PASSED (control)** | Default `include_v2=False` and all 6 pinned checksums control | **GREEN (PASSED)** |
| `test_r2_bounded_window_gap_fill_microsecond_overlap_and_strict_parsers` | *(added in G2)* | Verifies bounded `now_utc` transitions, exact gap fill, 1us overlap, and strict parser hardening | **GREEN (PASSED)** |
| `test_r2_preexisting_mixed_format_rename_and_mid_write_db_abort_rollback` | *(added in G2)* | Verifies renaming mixed-format preexisting row + mid-write SQLite trigger `ABORT` savepoint rollback | **GREEN (PASSED)** |
| `test_r2_concurrent_barrier_stress_four_threads` | *(added in G2)* | Verifies 4-thread x 10-trial barrier contention yields exactly 1 winner and 3 `AliasConflictError` losers per trial | **GREEN (PASSED)** |

### 3.3 Exact Unfiltered Suite Counts

| Suite Segment | Baseline (`9fad2450`) | Post-Fix (`0dcc0cdd`) | Notes |
| --- | ---: | ---: | --- |
| Wave 3 baseline tests (incl. `64/64` policy tests) | `477 / 477` | **`477 / 477`** | Unchanged; v1-only default startup preserved |
| `RIALU-001` tests (`test_db.py` + G1–G4) | `24 / 24` | **`24 / 24`** | Zero edits; all original assertions preserved |
| `RIALU-001-R1` opt-in & concurrency qualification tests | `9 / 9` | **`9 / 9`** | Zero edits; all 6 pinned checksums verified identical |
| New `RIALU-001-R2` temporal alias integrity tests | `2 pass / 11 fail` | **`16 / 16`** | All 11 frozen red tests + 2 controls + 3 extended G2 tests green |
| **Total Unfiltered Suite (`RIALU_TEST=1 pytest tests/ -q`)** | **`510 passed`** | **`526 passed, 0 failed, 0 skipped, 0 errors`** | `21.24s`, exit code `0`, `12` pre-existing warnings (`0` new warnings) |

---

## 4. Key Design Justifications & Compatibility Verification

1. **Duplicate-Row Fail-Closed Policy:** Overlapping rows raise `AliasAmbiguityError` / `SlugAmbiguityError` even when both rows map to the **same** entity ID. In `v2_entity_aliases`, the text primary key `(entity_type, alias_kind, alias_value, valid_from_utc)` can be bypassed by mixed-format equivalent timestamps (`'2026-10-01T10:00:00Z'` vs `'2026-10-01T10:00:00.000Z'`), and `project_slug_history` has an autoincrement PK. Silently collapsing duplicate overlapping rows on read would hide contradictory validity boundaries and cause latent split-brain closure bugs on subsequent renames. By contrast, exact semantic retries on `register_alias` (identical `entity_id`, parsed `from_dt`, parsed `to_dt`) are handled cleanly as idempotent no-ops on write.
2. **Safe Comparison Adapter (Zero Checksum Drift / Zero Destructive Migration):** Rather than rewriting preexisting mixed-format rows or modifying any existing migration DDL, `_load_and_validate_alias_rows` and `_load_and_validate_slug_rows` parse every stored timestamp with the shared `parse_utc` parser and perform exact `datetime` half-open `[from, to)` comparisons in Python. All 6 pinned migration checksums (`v1_baseline_029`, `v2_001`..`v2_005`) remain byte-for-byte identical, and `v2_records/schema.py` and `v2_records/migrations.py` required zero edits.
3. **All 6 Preserved Pinned Checksums (`ee6bb451` == `0dcc0cdd`):**
   - `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
   - `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
   - `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
   - `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
   - `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
   - `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6`
4. **Zero Circular Import Verification:** Verified fresh interpreter imports in all 3 orders (`import slugs, v2_records, v2_records.ids`; `import v2_records, slugs`; `import v2_records.ids, slugs, v2_records`) — all succeed cleanly with zero import-time DB side effects.

---

## 5. Changed Paths & Statement Coverage

### 5.1 Strictly Allowed Changed Paths (`9fad2450..HEAD`)

- `slugs.py` — Shared canonical UTC parsing/normalisation/interval helpers (`parse_utc`, `format_canonical_utc`, `normalize_utc`, `utc_now`, `intervals_overlap`, `instant_in_interval`, `atomic_write_savepoint`), `SlugHistoryCorruptionError`, strict history validation in `project_for_slug`, and atomic savepoint/overlap-checked `record_project_slug_rename`.
- `v2_records/ids.py` — Shared UTC/interval import from `slugs.py`, typed `AliasError`/`AliasConflictError`/`AliasAmbiguityError`/`AliasHistoryCorruptionError`, `AliasResolution`, `resolve_alias_detail`, unambiguous non-falling-back `resolve_alias`, transactional conflict-checked `register_alias` and `close_alias`.
- `docs/v2/data-model.md` — Added §3.4 documenting canonical UTC normalization, half-open interval semantics, duplicate-row fail-closed policy, transactional savepoints, and deferred `RIALU-003`/`004`/`009` wiring requirements.
- `tests/v2/test_rialu_001_r2_temporal_aliases.py` *(new)* — 16 frozen G0/G2 temporal alias integrity and concurrency tests.
- `briefs/RIALU-001-R2.md` — Status updated to `done`.
- `reports/v2/RIALU-001-R2/report.md` *(new)* — This qualification report.

**Verified Untouched Protected Paths:** `db.py`, `v2_records/schema.py`, `v2_records/migrations.py`, `v2_records/__init__.py`, `v2_records/authority.py`, `v2_records/decision_seam.py`, `v2_records/outbox.py`, `v2_records/repository.py`, `main.py`, `routers/*`, `mcp_server.py`, `poller.py`, `agent/*`, `static/*`, `tools/v2_policy/*`, all existing tests, `reports/v2/RIALU-001/report.md`, `reports/v2/RIALU-001-R1/report.md`, and all other repositories.

### 5.2 Statement Coverage (`RIALU_TEST=1 pytest tests/ -q --cov=db --cov=slugs --cov=v2_records --cov-report=term-missing`)

| Module | Statements | Missed | Coverage |
| --- | ---: | ---: | ---: |
| `db.py` | 42 | 2 | **95%** |
| `slugs.py` | 304 | 39 | **87%** |
| `v2_records/__init__.py` | 10 | 0 | **100%** |
| `v2_records/authority.py` | 43 | 2 | **95%** |
| `v2_records/capability_inventory.py` | 35 | 0 | **100%** |
| `v2_records/decision_seam.py` | 138 | 17 | **88%** |
| `v2_records/ids.py` | 221 | 23 | **90%** |
| `v2_records/migrations.py` | 133 | 16 | **88%** |
| `v2_records/outbox.py` | 101 | 15 | **85%** |
| `v2_records/repository.py` | 323 | 32 | **90%** |
| `v2_records/schema.py` | 101 | 3 | **97%** |
| `v2_records/transitions.py` | 118 | 24 | **80%** |
| **TOTAL** | **1,569** | **173** | **89%** |

---

## 6. Deferred External Wiring Requirements (`RIALU-003` / `RIALU-004` / `RIALU-009`)

External rename and alias lookup routes remain **explicitly held** until owner acceptance of `RIALU-001-R2` and integration into the candidate baseline. When wired in downstream briefs:

1. **`RIALU-003` (HTTP Project Rename & Creation Routes):**
   - Route handlers calling `record_project_slug_rename()` MUST translate `SlugCollisionError`/`AliasConflictError` to HTTP `409 Conflict` naming the conflicting holder/interval, `SlugError`/`ValueError` to `400 Bad Request`, `LookupError` to `404 Not Found`, and `SlugAmbiguityError`/`AliasAmbiguityError`/`*HistoryCorruptionError` to explicit conflict/diagnostic errors (never silent fallback or auto-repair).
   - Callers MUST NOT bypass `record_project_slug_rename()` with direct `UPDATE projects SET slug = ...` statements once v2 history is active.
2. **`RIALU-004` (MCP Read/Write & Historical Alias Resolution):**
   - MCP/API alias queries MUST expose `resolve_alias_detail()` status (`active`, `historical`, `future`, `expired`, `absent`) explicitly so expired or future-dated slugs/aliases are never confused with active mappings or silently redirected.
   - `at_utc` parameters MUST pass through strict UTC validation (`400 Bad Request` on malformed values; no guessed clock fallback).
3. **`RIALU-009` (Historical Reconciliation & Live Migration):**
   - Before any live migration, `RIALU-009` dry-run reconciliation must verify zero overlapping or malformed rows in any preexisting alias/slug history and ensure post-rename backfill sync skips `projects` rows that already have `v2_entity_aliases` `legacy_slug` history instead of re-registering current `projects.slug` with `projects.created_at`.

---

## 7. Hygiene, Limitations, Rollback & Handoff

- **Public-Repository Hygiene Scan:** Automated regex scan across all modified/added code, doc, test, and report files for RFC1918/Tailscale IPs, personal emails, private keys, and API/cloud tokens returned **`0` hits**.
- **Limitations:**
  1. All qualification executed offline on disposable SQLite stores under `RIALU_TEST=1` (CPU-only, zero live DBs, zero external rename routes wired).
  2. `v2_records/__init__.py` was intentionally kept untouched per G3 allowed paths; callers needing new typed alias exceptions (`AliasError`, `AliasConflictError`, `AliasAmbiguityError`, `AliasHistoryCorruptionError`, `AliasResolution`, `resolve_alias_detail`, `close_alias`) import them directly from `v2_records.ids` (and `SlugHistoryCorruptionError` from `slugs`).
- **Rollback Plan:**
  - Git rollback: revert or discard `dev/v2.0-rialu-001-r2` (`main`, `dev/v2.0`, and `dev/v2.0-rialu-001-r1` remain completely untouched).
  - SQLite rollback: unchanged from `RIALU-001-R1` (`rollback_v2_migrations` on disposable copy; zero schema/migration changes added).
- **Handoff for Owner Review:**
  - Tested implementation SHA: **`0dcc0cdd759abfbd4ff7c871bec3afd40cdd67db`**.
  - **Acceptance status:** **`PENDING OWNER REVIEW`**. External alias/rename functionality remains held until owner acceptance and integration. Stopped cleanly after branch push and remote SHA verification.
