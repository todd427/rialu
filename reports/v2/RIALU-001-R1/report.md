# RIALU-001-R1 — Explicit Migration Activation & Persistence Qualification Report

**Date:** 2026-12-30  
**Execution Branch:** `dev/v2.0-rialu-001-r1`  
**Isolated Worktree:** `/home/Projects/rialu-v2-001-r1` (CPU-only Linux x86_64, Iris, 24 cores, 125 GiB RAM)  
**Exact Implementation Commit SHA:** `a87461615a9ce4d078f7f162d197737b4aecc02d` *(tree `f68db43ca6aea4ec1c0c5b979b992ccc7684b118`)*  
**Engineering Verdict:** **`PASS_ENGINEERING`**  
**Owner Review:** **`PENDING`** *(an engineering verdict never substitutes for owner acceptance; `RIALU-000-R2` parity reconciliation and `RIALU-009` + separate owner authorisation remain mandatory before any privileged release or live migration)*

---

## 1. Pinned Inputs, Ancestry & Environment Verification

| Input / Milestone | Ref / Source | Verified Commit SHA | Tree / Ancestry Check |
| --- | --- | --- | --- |
| **Canonical Wave 3 baseline (`G-base`)** | `origin/integration/rialu-v2-baseline-w3` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | Verified ancestor of both Wave 4 spec and `RIALU-001` |
| **Wave 4 registration commit** | `origin/dev/v2.0-wave4-spec` | `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` | Branch start point for `dev/v2.0-rialu-001-r1` |
| **Pinned `RIALU-001` implementation** | `origin/dev/v2.0-rialu-001` | `4ab4a5c4884540302a39e4627372139677859d91` | Merged `--no-ff` cleanly with zero conflicts |
| **Pre-fix merge base on R1 branch** | `dev/v2.0-rialu-001-r1~1` | `46e56b6554a73d43816f74caba5c8584a8641ace` | Tree `1d91d6d180fb9a7b2d4e810bf6a712069394859c` |
| **Tested R1 implementation commit** | `dev/v2.0-rialu-001-r1` | `a87461615a9ce4d078f7f162d197737b4aecc02d` | Tree `f68db43ca6aea4ec1c0c5b979b992ccc7684b118` |

- **Environment:** Isolated disposable Python `3.12.3` virtualenv (CPU-only, `sqlite3 3.45.1`, `pytest 9.2.0`, `fastapi 0.170.6`, `httpx 0.29.0`, `git 2.43.0`) under `RIALU_TEST=1` with per-test disposable SQLite files.
- **Safety Boundary:** Zero live databases touched, zero production configs modified, zero network/poller side effects, `/home/Projects/rialu` (`main`) and sibling worktrees untouched.
- **Code Defect vs Live Deployment:** The defect was strictly a code default (`db.py:init_db(*, include_v2: bool = True)`) present only on unmerged branch `dev/v2.0-rialu-001` (`4ab4a5c4`). It was never merged to `main` or deployed, and no live SQLite database was modified.

---

## 2. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Freeze Baseline & Reproduce** | **`PASS`** | Verified Wave 3 (`2135f11`) and `RIALU-001` (`4ab4a5c4`) ancestry; verified baseline `501 passed, 0 failed, 0 skipped, 0 errors` (`21.32s`); verified all 6 migration checksums; audited every `init_db` caller across the repo (`main.py:41`, `seed_config.py:148`, and tests); reproduced default `init_db()` / `main.lifespan` activating all 28 v2/ledger/slug tables and backfill on disposable v1 fixtures; froze red tests (`7 failed, 2 passed` pre-fix) and reproduced concurrent migration check-then-act race (`3/10` failures pre-fix). |
| **G1 — Explicitly Opt-In Activation** | **`PASS`** | Changed `db.init_db(*, include_v2: bool = False)` with strict `isinstance(include_v2, bool)` guard; zero env flags or implicit import/connection paths activate v2; preserved all 29 legacy v1 migrations and all 6 pinned `RIALU-001` checksums verbatim; eliminated check-then-act concurrency race in `v2_records/migrations.py` by moving ledger check inside `BEGIN IMMEDIATE` with `PRAGMA busy_timeout=15000`; updated `docs/v2/data-model.md`, `tests/test_db.py` (3 v2 tests), and `tests/v2/test_rialu_001_g2..g4` to pass explicit `include_v2=True` while preserving every assertion and all 477 baseline tests. |
| **G2 — Qualification & Bounded Risk Review** | **`PASS`** | Qualified empty store, 23-table populated v1 fixture, actual `main.lifespan` startup via `TestClient(main.app)`, repeat startup idempotency, explicit opt-in two-pass upgrade, existing-v2 coexistence without mutation or auto-advancing simulated future migration `v2_006`, concurrent opt-in & concurrent rollback serialization (`20/20` barrier stress trials, `0` race failures), mid-migration atomic failure rollback, checksum tamper isolation, and full disposable rollback + post-rollback restart. Full unfiltered suite: **`510 passed, 0 failed, 0 skipped, 0 errors`** (`20.34s`, `89%` coverage across `db.py`, `slugs.py`, `v2_records/`). Completed bounded persistence risk review and logged follow-on findings separately (§6). |
| **G3 — Report, Push & Stop** | **`PASS`** | Recorded all before/after test IDs, counts, activation matrix, rollback verification, exact implementation SHA (`a87461615a9ce4d078f7f162d197737b4aecc02d`), coverage, risk findings, and integration handoff; preserved original `reports/v2/RIALU-001/report.md` and `briefs/RIALU-001.md` untouched; confirmed strictly allowed paths and `0` public-repo hygiene hits. |

---

## 3. G0 Caller Audit & Before/After Red-to-Green Evidence

### 3.1 Exhaustive `init_db` / Migration Caller Audit

| Surface | Call Site | Pre-Fix Behaviour (`4ab4a5c4`) | Post-Fix Behaviour (`a8746161`) |
| --- | --- | --- | --- |
| **FastAPI startup** | `main.py:41` (`lifespan`) -> `init_db()` | **DEFECT:** Activated all 5 v2 migrations + ledger + backfill automatically on every app start | Runs `init_v1_db()` only (23 v1 tables; zero v2 tables/ledger/triggers) |
| **Seed script** | `seed_config.py:148` (`seed`) -> `init_db()` | **DEFECT:** Activated all 5 v2 migrations + ledger + backfill automatically | Runs `init_v1_db()` only |
| **Connection / DB helpers** | `db.py` (`get_connection`, `db`, `init_v1_db`) | No implicit v2 trigger | No implicit v2 trigger; no env var activates v2 |
| **Routers / MCP / Poller / WS / CLI / Agent** | `routers/*`, `mcp_server.py`, `poller.py`, `ws_hub.py`, `commit_worklog.py`, `cli/*`, `scripts/*`, `agent/*` | Zero calls to `init_db` or `v2_records` | Unchanged (zero edits outside allowed paths) |
| **Baseline v1 tests (477 tests)** | `tests/test_*.py` calling `init_db()` | Implicitly ran v2 migrations on every test DB | Runs v1-only (`init_v1_db()`); all 477/477 pass unchanged |
| **Explicit v2 opt-in paths** | `init_db(include_v2=True)` or `v2_records.migrations.apply_v2_migrations(...)` | Opt-in worked, but had concurrent check-then-act race outside `BEGIN IMMEDIATE` | Explicit opt-in only; serialized race-free inside `BEGIN IMMEDIATE` |

### 3.2 Before / After Red-to-Green Test Results (`tests/v2/test_rialu_001_r1_opt_in_migrations.py`)

| Test ID | Pre-Fix (`46e56b65`) | Pre-Fix Failure Mode | Post-Fix (`a8746161`) |
| --- | --- | --- | --- |
| `test_r1_default_init_db_on_empty_store_is_v1_only_and_idempotent` | **RED (FAILED)** | `init_db()` created 28 extra v2/ledger/slug tables on empty store | **GREEN (PASSED)** |
| `test_r1_default_init_db_on_v1_fixture_adds_no_v2_schema_ledger_or_mutations` | **RED (FAILED)** | `init_db()` created 28 extra v2/ledger/slug tables + backfill on 23-table v1 fixture | **GREEN (PASSED)** |
| `test_r1_fastapi_lifespan_startup_stays_v1_only_on_empty_and_populated_fixture` | **RED (FAILED)** | `TestClient(main.app)` lifespan invoked `init_db()` and created 28 v2/ledger/slug tables | **GREEN (PASSED)** |
| `test_r1_no_env_flag_or_implicit_connection_activates_v2` | **RED (FAILED)** | `inspect.signature(init_db).parameters['include_v2'].default` was `True` instead of `False` | **GREEN (PASSED)** |
| `test_r1_explicit_opt_in_preserves_pinned_checksums_and_two_pass_idempotency` | PASSED | Explicit `include_v2=True` already matched pinned checksums | **GREEN (PASSED)** |
| `test_r1_existing_v2_not_dropped_mutated_or_auto_advanced_by_ordinary_startup` | **RED (FAILED)** | Ordinary `init_db()` auto-ran v2 path (plus MCP session manager test isolation refined in G1) | **GREEN (PASSED)** |
| `test_r1_concurrent_explicit_migrations_serialize_cleanly_and_preserve_v1` | **RED under barrier stress (`3/10` failed)** | `MigrationError: UNIQUE constraint failed: schema_migrations.version` (check-then-act outside `BEGIN IMMEDIATE`) | **GREEN (PASSED)** + `20/20` barrier stress trials (`0` failures) |
| `test_r1_failed_migration_and_rollback_leave_v1_fixture_intact` | **RED (FAILED)** | Ordinary `init_db()` after full rollback silently re-created all v2 tables | **GREEN (PASSED)** |
| `test_r1_checksum_mismatch_blocks_opt_in_and_does_not_affect_ordinary_startup` | **RED (FAILED)** | Ordinary `init_db()` crashed with `MigrationChecksumError` by invoking v2 runner | **GREEN (PASSED)** |

### 3.3 Exact Suite Counts

| Suite Segment | Baseline (`46e56b65`) | Post-Fix (`a8746161`) | Notes |
| --- | ---: | ---: | --- |
| Unchanged Wave 3 baseline tests (incl. `64/64` original `tests/v2/` policy tests) | `477 / 477` | **`477 / 477`** | Now execute on genuine v1-only startup (`init_db()`) |
| `RIALU-001` tests (`3` in `tests/test_db.py`, `5` G1, `7` G2, `5` G3, `4` G4) | `24 / 24` | **`24 / 24`** | Updated to explicit `init_db(include_v2=True)` only; zero assertions weakened |
| New `RIALU-001-R1` qualification tests (`test_rialu_001_r1_opt_in_migrations.py`) | `2 pass / 7 fail` | **`9 / 9`** | All frozen red tests + concurrency/coexistence/rollback tests green |
| **Total Unfiltered Suite (`RIALU_TEST=1 pytest`)** | **`501 passed`** | **`510 passed, 0 failed, 0 skipped, 0 errors`** | `20.34s`, exit code `0`, `12` pre-existing baseline warnings (`0` new warnings) |

---

## 4. Migration Activation Matrix, Checksums & Rollback Verification

### 4.1 Migration Activation Matrix

| Scenario | Trigger | Result on v1 Tables / Data | Result on v2 / Ledger / Slug Tables | Verified By |
| --- | --- | --- | --- | --- |
| Empty disposable DB, ordinary startup | `init_db()` / `main.lifespan` | Creates exact 23 v1 tables; FK & integrity OK | **0** v2 tables, **0** ledger tables, **0** triggers | `test_r1_default_init_db_on_empty_store_is_v1_only_and_idempotent`, `test_r1_fastapi_lifespan_startup_stays_v1_only_on_empty_and_populated_fixture` |
| Populated 23-table v1 fixture, repeat ordinary startup (2x) | `init_db()` / `TestClient(main.app)` | 100% unchanged schemas, row counts, legacy slugs (`dréacht`), unknown statuses, HTTP `GET /api/projects` | **0** v2 tables, **0** ledger tables, **0** triggers, **0** backfill | `test_r1_default_init_db_on_v1_fixture_adds_no_v2_schema_ledger_or_mutations`, `test_r1_fastapi_lifespan_startup_stays_v1_only_on_empty_and_populated_fixture` |
| Env vars set (`RIALU_INCLUDE_V2=1`, etc.) or `get_connection()` | `init_db()`, `init_db(include_v2=False)` | v1-only; non-bool `include_v2="false"` raises `TypeError` | **0** v2 activation | `test_r1_no_env_flag_or_implicit_connection_activates_v2` |
| Explicit opt-in on v1 fixture (2 passes) | `init_db(include_v2=True)` or `apply_v2_migrations(...)` | 100% unchanged v1 schemas, IDs, slugs, unknowns, row counts | All 5 v2 migrations + `v1_baseline_029` applied with pinned checksums; identical counts pass 1 == pass 2; `0` `v2_decisions` rows; inert authority | `test_r1_explicit_opt_in_preserves_pinned_checksums_and_two_pass_idempotency`, `test_g2_upgrade_v1_fixture_twice_and_rollback_on_copy` |
| Existing v2 store + simulated pending `v2_006`, ordinary startup | `init_db()` & `TestClient(main.app)` | v1 intact | Existing v2 rows, outbox, and ledger untouched; **`v2_006` NOT auto-applied**; only explicit `apply_v2_migrations` advances it | `test_r1_existing_v2_not_dropped_mutated_or_auto_advanced_by_ordinary_startup` |
| Concurrent explicit opt-in & concurrent rollback (4 threads + barrier) | Parallel `apply_v2_migrations` / `rollback_v2_migrations` | 100% intact across all 23 v1 tables | Serialized cleanly via `BEGIN IMMEDIATE` + `busy_timeout=15000`; each version applied/rolled back once; `20/20` stress trials passed | `test_r1_concurrent_explicit_migrations_serialize_cleanly_and_preserve_v1` |
| Mid-migration SQL failure | `apply_v2_migrations` with failing DDL | All 23 v1 tables & rows 100% intact | Atomic `ROLLBACK`; zero partial tables or ledger rows | `test_r1_failed_migration_and_rollback_leave_v1_fixture_intact`, `test_g2_failed_interrupted_migration_rolls_back_atomically` |
| Tampered checksum in `schema_migrations` | `init_db()` vs `init_db(include_v2=True)` | Ordinary `init_db()` unaffected (v1-only) | Explicit opt-in fails closed with `MigrationChecksumError` and logs `verify_failed` | `test_r1_checksum_mismatch_blocks_opt_in_and_does_not_affect_ordinary_startup` |
| Full rollback on copied disposable fixture + subsequent restart | `rollback_v2_migrations(copy_path)` then `init_db()` | Exact pre-upgrade counts & rows preserved across all 23 v1 tables; `PRAGMA foreign_key_check == []`, `integrity_check == ['ok']` | All `v2_*` tables, `project_slug_history`, and triggers removed; 5 rollback provenance rows in `schema_migration_log`; subsequent ordinary `init_db()` does **not** re-add v2 | `test_r1_failed_migration_and_rollback_leave_v1_fixture_intact`, `test_g2_upgrade_v1_fixture_twice_and_rollback_on_copy` |

### 4.2 Preserved Pinned Migration Checksums (Zero Drift vs `4ab4a5c4`)

| Version | Pinned Checksum (`4ab4a5c4` == `a8746161`) |
| --- | --- |
| `v1_baseline_029` | `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810` |
| `v2_001_slug_history_and_aliases` | `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425` |
| `v2_002_unified_portfolio_and_execution` | `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3` |
| `v2_003_events_corrections_outbox` | `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9` |
| `v2_004_dec001_decision_seam` | `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636` |
| `v2_005_legacy_v1_backfill` | `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6` |

---

## 5. Changed Paths & Statement Coverage

### 5.1 Strictly Allowed Changed Paths (`46e56b65..HEAD`)

- `db.py` — Default `init_db(*, include_v2: bool = False)`, strict `bool` type check, explicit opt-in docstring/boundary.
- `v2_records/migrations.py` — Necessary concurrency fix (moved ledger check inside `BEGIN IMMEDIATE` in `apply_v2_migrations` & `rollback_v2_migrations`; `timeout=15.0` + `PRAGMA busy_timeout=15000`); zero DDL/checksum changes.
- `docs/v2/data-model.md` — Documented explicit opt-in activation boundary (`RIALU-001-R1`) and updated runbook examples to `init_db(include_v2=True)`.
- `tests/test_db.py` — Explicit `include_v2=True` on the 3 v2 tests only; all 7 original baseline tests remain bare `init_db()`.
- `tests/v2/test_rialu_001_g2_migrations_and_slugs.py` — Explicit `include_v2=True` only; all assertions preserved.
- `tests/v2/test_rialu_001_g3_records_and_outbox.py` — Explicit `include_v2=True` only; all assertions preserved.
- `tests/v2/test_rialu_001_g4_verdicts_and_dec001.py` — Explicit `include_v2=True` only; all assertions preserved.
- `tests/v2/test_rialu_001_r1_opt_in_migrations.py` *(new)* — 9 qualification tests covering G0–G2.
- `briefs/RIALU-001-R1.md` — Status updated to `done`.
- `reports/v2/RIALU-001-R1/report.md` *(new)* — This qualification report.

**Verified Untouched Protected Paths:** `main.py`, `routers/*`, `agent/*`, `poller.py`, `static/*`, `mcp_server.py`, `tools/v2_policy/*`, original `tests/v2/` policy tests, `briefs/RIALU-001.md`, `reports/v2/RIALU-001/report.md`, and all other repositories.

### 5.2 Statement Coverage (`RIALU_TEST=1 pytest -q --cov=db --cov=slugs --cov=v2_records --cov-report=term-missing`)

| Module | Statements | Missed | Coverage |
| --- | ---: | ---: | ---: |
| `db.py` | 42 | 2 | **95%** |
| `slugs.py` | 172 | 22 | **87%** |
| `v2_records/__init__.py` | 10 | 0 | **100%** |
| `v2_records/authority.py` | 43 | 2 | **95%** |
| `v2_records/capability_inventory.py` | 35 | 0 | **100%** |
| `v2_records/decision_seam.py` | 138 | 17 | **88%** |
| `v2_records/ids.py` | 75 | 15 | **80%** |
| `v2_records/migrations.py` | 133 | 16 | **88%** |
| `v2_records/outbox.py` | 101 | 15 | **85%** |
| `v2_records/repository.py` | 323 | 32 | **90%** |
| `v2_records/schema.py` | 101 | 3 | **97%** |
| `v2_records/transitions.py` | 118 | 24 | **80%** |
| **TOTAL** | **1,291** | **148** | **89%** |

---

## 6. Bounded Persistence Risk Review (Non-Scope Findings Reported Separately)

Per G2, the following persistence surfaces were audited without expanding scope or editing files outside allowed paths:

1. **Legacy Alias Temporal Ambiguity (`v2_records/ids.py:153-197` & `slugs.py:381`) — *Material Follow-On Finding*:**
   - Unlike `slugs.project_for_slug()` (which raises `SlugAmbiguityError` on overlapping intervals), `v2_records.ids.resolve_alias()` uses `ORDER BY valid_from_utc DESC LIMIT 1`, silently picking one candidate if overlapping aliases exist; when `at_utc=None` and no open alias (`valid_to_utc IS NULL`) exists, it also silently falls back to the latest closed alias.
   - Additionally, `slugs.record_project_slug_rename()` writes `v2_entity_aliases.valid_to_utc` as `YYYY-MM-DDTHH:MM:SSZ` (without `.000`), whereas `v2_records.ids.register_alias()` / `normalize_utc()` formats `valid_from_utc` as `YYYY-MM-DDTHH:MM:SS.000Z`. Because SQLite compares strings lexicographically (`'Z'` > `'.'`), a query at the exact rename second could match both closed and opened intervals. **Recommendation:** Address in a bounded follow-on prior to `RIALU-003`/`004` alias query wiring (normalize `slugs.py` via `normalize_utc` and detect multi-row ambiguity in `resolve_alias`).
2. **Atomic Event / Outbox Writes (`v2_records/repository.py`, `v2_records/outbox.py`) — *Verified with Advisory*:**
   - Entity mutations, `v2_events`, and `v2_outbox_events` share the caller's SQLite transaction (`with db() as conn:`) and roll back atomically on exception.
   - *Advisory:* `assert_secret_hygiene()` inspects dictionary key names (`FORBIDDEN_SECRET_SUBSTRINGS`) but does not scan free-text values for embedded bearer/JWT/key literals; callers using raw `get_connection()` must manage explicit transactions.
3. **Immutable Decision Revisions (`v2_records/schema.py`, `v2_records/decision_seam.py`) — *Verified with Advisory*:**
   - SQLite `BEFORE UPDATE`/`BEFORE DELETE` triggers enforce revision immutability; `effective_from_utc=None` remains SQL `NULL`; CAS and `idempotency_key` replay conflict detection hold.
   - *Advisory for `RIALU-007`:* `canonical_payload` for `idempotency_key` replay digest omits `tenant_scope` and `actor_id` (currently mitigated by global uniqueness of `decision_key`).
4. **Simulated Receipt Boundary (`v2_records/authority.py`) — *Verified Inert/Fail-Closed*:**
   - `DEFAULT_INERT_AUTHORITY` has `privileged_authority_active = False` and fails closed on every `verify()`. `SimulatedPrivateAuthority` rejects `simulated=False` and all `NON_AUTHORITY_SIGNALS`. It carries no cryptographic signature or replay store by design (test-only storage seam) and must never be wired to runtime handlers.
5. **No Live Approval or Production Seed — *Verified*:**
   - `v2_decisions`, `v2_decision_revisions`, and `v2_decision_impacts` contain `0` rows after opt-in migration; ordinary startup creates zero v2 tables.

---

## 7. Public-Repository Hygiene, Limitations & Handoff to Integration

- **Public-Repository Hygiene Scan:** Automated regex scan across all 8 modified/added code/doc/test files (plus this report) for RFC1918/Tailscale IPs, personal emails, private keys, and live API/cloud tokens returned **`0` hits**.
- **Limitations:**
  1. Runtime startup was exercised via isolated `TestClient(main.app)` under `RIALU_TEST=1` (poller disabled, disposable SQLite DB, no network). Production Fly.io volume mount (`/data/rialu.db`), APScheduler live polling, and live Cloudflare Access posture remain intentionally unexercised offline.
  2. `RIALU-000-R2` authority contract parity remains pending independent review and owner acceptance of `RIALU-000-R2`.
  3. Production database migration remains unapproved; `RIALU-009` must later qualify production migration and the owner must separately authorise it.
- **Git & Disposable SQLite Rollback:**
  - Git rollback: revert or discard `dev/v2.0-rialu-001-r1` (`main` and `dev/v2.0` untouched).
  - SQLite rollback: `v2_records.migrations.rollback_v2_migrations(copy_path)` on a copied fixture, verified to leave all 23 v1 tables intact with `0` FK violations and to remain v1-only across subsequent ordinary `init_db()` restarts.
- **Handoff to Wave 4 Reconciliation / Next Integration Candidate:**
  - Pin corrective implementation SHA **`a87461615a9ce4d078f7f162d197737b4aecc02d`** (and the report tip commit on `origin/dev/v2.0-rialu-001-r1`) for reconciliation with the independent `RIALU-000-R2` review verdict in the next integrated candidate with fresh full regression and parity verification.
  - **Acceptance status:** **`PENDING OWNER REVIEW`**. Stopped cleanly after branch push and remote SHA verification.
