# RIALU-C001-B-R1 — Evidence Manifest

**Brief:** [briefs/RIALU-C001-B-R1.md](../../../briefs/RIALU-C001-B-R1.md)  
**Programme Amendment:** [docs/commercial/parallel-engineering.md](../../../docs/commercial/parallel-engineering.md)  
**Date:** 2026-12-24  
**Execution Branch:** `integration/c001-b-r1` (isolated CPU-only worktree)  
**Candidate Test-Only Commit:** `a191b2e9c2b90b0727ee6fafb17cd6569492d17e`  

---

## 1. Pinned Refs & Provenance Verified (`2026-12-24`)

| Ref / Role | Exact Verified SHA | Verification Basis |
| --- | --- | --- |
| `origin/main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | `git ls-remote origin` |
| `origin/dev/v2.0` (clean v2 base) | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | `git ls-remote origin` & parent of `39ef5379` |
| `origin/commercial/readiness` (exact registration ref) | `1a901f67f512625c82a7d532461d68f95406f9c4` | `git ls-remote origin`; `git diff 1a901f67 HEAD -- briefs/RIALU-C001-B-R1.md docs/commercial/parallel-engineering.md` returned empty (exact match) |
| `integration/c001-b-r1` (pre-edit imported base) | `39ef53796ce4b67099ad8bda06a377b65617b065` | `git rev-parse HEAD` before edits (`fd6522ad` + imported `briefs/RIALU-C001-B-R1.md` & `docs/commercial/parallel-engineering.md`) |
| `origin/commercial/c001-b` (repaired commit) | `746de12fcd7582f0512d66416da480cc71e07b34` | `git ls-remote origin` & reproduced via `git archive` |
| C001-B pre-edit parent (`746de12f^`) | `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` | `git rev-parse 746de12f^` & reproduced via `git archive` |
| `origin/dev/v2.0-rialu-000` (v2 policy model + 37 tests) | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | `git ls-remote origin` |
| `origin/dev/v2.0-rialu-000-r1-spec` (governing R1 spec) | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | `git ls-remote origin` & `tests/v2/` run via `git archive` |
| `origin/commercial/c001` | `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` | `git ls-remote origin` |
| `origin/commercial/c001-a` | `7441c7965fccc4b8c13e775ac2f2c374eade89ad` | `git ls-remote origin` |
| `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | `git ls-remote origin` |
| `origin/commercial/c002-r1` | `0e4aa30d23dae8d0cb729ee10eaae74645fda7f9` | `git ls-remote origin` |
| Candidate test-only commit (`integration/c001-b-r1`) | `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` | `git rev-parse HEAD` after committing the 3 test files |

### Historical Forensic Commits Verified
| Commit SHA | Date | Relevance |
| --- | --- | --- |
| `9e2958c0ad11a461dbea67e645cffe3078942036` | 2026-03-22 | Introduced `tests/test_usage.py` with hardcoded `2026-03-22` / `2026-03-21` CSV fixture dates |
| `d2595a616a67229b841df03a8a39175ad3a74bbf` | 2026-03-23 | Introduced `agent/cc_wrapper.py` (250 lines, Dream stream-json wrapper) |
| `eb6ed7caca7926b75e2e8797c6bd5f1f01eab0b4` | 2026-03-23 | Introduced `tests/test_cc_wrapper.py` (198 lines, 12 tests for `CCSession`) |
| `90b7f7b75dc9418d104ae7f42394dca909255ccb` | 2026-03-25 | Introduced `routers/export.py` and `tests/test_export.py` with `date('now')` for worklog but hardcoded `'2026-03-24'` for usage |
| `b827f3e44e7a2f161bb6c6cb4bb8192d680b2dd8` | 2026-08-29 | `chore: remove cc_wrapper.py (Dream engine, retired)` — removed `agent/cc_wrapper.py` (-266 lines) and updated `routers/agents.py:29` comment; left `tests/test_cc_wrapper.py` orphaned |

---

## 2. Isolated Execution Environment & Dependencies

- **Host Profile:** Isolated CPU-only Linux x86_64 workstation (`24` logical CPUs, `30 GiB` RAM / `28 GiB` available, zero GPU use).
- **Disposable Envs:** Three independent virtual environments created outside Git (`venv-orig` for `d54e9f3f`, `venv-repaired` for `746de12f`, `venv-candidate` for both pre-edit `39ef5379` and post-edit `a191b2e9` plus `41656eb7` `tests/v2/`). Pinned commits (`d54e9f3f`, `746de12f`, `41656eb7`) were extracted read-only via `git archive` to disposable scratch directories without touching any active git worktree.
- **Test Isolation Controls:**
  - `RIALU_TEST=1` set on every run (`main.py` skips APScheduler startup).
  - `conftest.py` autouse `fresh_db` isolates every test function to a disposable per-test SQLite file under pytest's `tmp_path` (`RIALU_DB`).
  - `conftest.py` autouse `no_scheduler` stubs `poller.scheduler` with `MagicMock`.
  - `conftest.py` generates an ephemeral synthetic TOTP secret (`FOXXE_MCP_OWNER_TOTP_SECRET`) in memory.
  - Zero real credentials, zero production endpoints, zero live schedulers, zero external network outreach.
- **Verified Tool & Package Versions (Identical Across All 3 Venvs):**
  - `python3`: `3.12.3`
  - `pip freeze` SHA-256 (identical in `venv-orig`, `venv-repaired`, and `venv-candidate` before and after):  
    `7e0dd0bcf62ee05c5ad44cdbf6179f16fd400f65c2fa271980c919df9b4b2c17`
  - Key installed packages:
    - `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `anyio==4.16.0`, `pluggy==1.7.0`
    - `fastapi==0.168.4`, `starlette==1.11.2`, `uvicorn==0.58.0`, `httpx==0.29.0`, `pydantic==2.14.4`
    - `APScheduler==3.11.4`, `psutil==7.2.2`, `websockets==17.4`
    - `cryptography==51.0.1`, `PyJWT==2.15.1`, `foxxe-mcp==0.6.2`, `mcp==1.30.0`, `jsonschema==4.26.0`

---

## 3. Complete Command & Verification Log

### 3.1 G0 — C001-B Original Commit (`d54e9f3f`) in `venv-orig`
1. **Unfiltered:**
   - Command: `RIALU_TEST=1 <venv-orig>/bin/python -m pytest tests/ -q`
   - Result: `Interrupted: 1 error during collection` (`3 warnings, 1 error in 0.74s`)
   - Collection error ID: `ERROR collecting tests/test_cc_wrapper.py` -> `tests/test_cc_wrapper.py:12: ModuleNotFoundError: No module named 'cc_wrapper'`
2. **Filtered comparison (logging exact failure IDs):**
   - Command: `RIALU_TEST=1 <venv-orig>/bin/python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py -rs`
   - Result: `6 failed, 402 passed, 7 warnings in 78.21s` (`0 skipped`, `408 collected`)
   - Exact failure IDs (6):
     1. `tests/test_export.py::test_export_usage_with_data` (`assert 0 == 1`)
     2. `tests/test_usage.py::test_import_csv_upserts` (`assert 0 == 2`)
     3. `tests/test_usage.py::test_usage_summary` (`assert 0 == 350000`)
     4. `tests/test_usage.py::test_usage_by_model` (`assert 'claude-sonnet-4-20250514' in set()`)
     5. `tests/test_usage.py::test_usage_by_key` (`assert 'test-key' in set()`)
     6. `tests/test_usage.py::test_usage_daily` (`assert '2026-03-22' in []`)

### 3.2 G0 — C001-B Repaired Commit (`746de12f`) in `venv-repaired`
- Command: `RIALU_TEST=1 <venv-repaired>/bin/python -m pytest tests/ -q -rs`
- Result: `420 passed, 7 warnings in 79.42s` (`0 failed`, `0 errors`, `0 skipped`)

### 3.3 G3 — Pre-Edit Integration Candidate (`39ef5379` on `fd6522ad`) in `venv-candidate`
1. **Unfiltered:**
   - Command: `RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/ -q`
   - Result: `Interrupted: 1 error during collection` (`3 warnings, 1 error in 0.72s`)
   - Collection error ID: `ERROR collecting tests/test_cc_wrapper.py` -> `ModuleNotFoundError: No module named 'cc_wrapper'`
2. **Filtered comparison:**
   - Command: `RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py -rs`
   - Result: `6 failed, 402 passed, 7 warnings in 78.26s` (`0 skipped`, `408 collected`)
   - Exact failure IDs: Identical 6 IDs as `d54e9f3f` above.

### 3.4 G3 — Post-Edit Integration Candidate (`a191b2e9`) in `venv-candidate`
1. **Focused boundary suite (default UTC):**
   - Command: `RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/test_usage.py tests/test_export.py -v -rs`
   - Result: `21 passed, 3 warnings in 2.83s` (`0 failed`, `0 skipped`)
2. **Focused boundary suite (`TZ=Pacific/Kiritimati`, UTC+14):**
   - Command: `TZ=Pacific/Kiritimati RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/test_usage.py tests/test_export.py -q -rs`
   - Result: `21 passed, 3 warnings in 2.39s` (`0 failed`, `0 skipped`)
3. **Focused boundary suite (`TZ=Pacific/Honolulu`, UTC-10):**
   - Command: `TZ=Pacific/Honolulu RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/test_usage.py tests/test_export.py -q -rs`
   - Result: `21 passed, 3 warnings in 7.64s` (`0 failed`, `0 skipped`)
4. **Full unfiltered suite (post-edit):**
   - Command: `RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/ -q -rs`
   - Result: `413 passed, 7 warnings in 60.45s` (`0 failed`, `0 errors`, `0 skipped`)
5. **Collection count check:**
   - Command: `RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/ --collect-only -q`
   - Result: `413 tests collected in 0.25s`

### 3.5 G3 — Relevant v2 Policy Contract Suite (`41656eb7` inheriting `3439ae5c` `tests/v2/`) in `venv-candidate`
- Command: `RIALU_TEST=1 <venv-candidate>/bin/python -m pytest tests/v2/ -q -rs`
- Result: `37 passed in 0.21s` (`0 failed`, `0 errors`, `0 skipped`)

---

## 4. Authorised File Inventory on `integration/c001-b-r1`

Relative to clean v2 baseline `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`:

| Commit | Path | Action | Scope Classification |
| --- | --- | --- | --- |
| `39ef5379` | `briefs/RIALU-C001-B-R1.md` | Added (exact import from `1a901f67`) | Authorised brief registration (status left `ready` pending G4) |
| `39ef5379` | `docs/commercial/parallel-engineering.md` | Added (exact import from `1a901f67`) | Authorised programme amendment |
| `a191b2e9` | `tests/test_cc_wrapper.py` | Deleted (`-198` lines) | Authorised test repair (retired module) |
| `a191b2e9` | `tests/test_export.py` | Modified (`+20 / -1` lines) | Authorised test repair + 90/91-day boundary guard |
| `a191b2e9` | `tests/test_usage.py` | Modified (`+124 / -14` lines) | Authorised test repair + calendar/UTC/30-31-day boundary guards |
| *(evidence commit)* | `reports/commercial/RIALU-C001-B-R1/report.md` | Added | Required deliverable |
| *(evidence commit)* | `reports/commercial/RIALU-C001-B-R1/evidence-manifest.md` | Added | Required deliverable |
| *(evidence commit)* | `reports/commercial/RIALU-C001-B-R1/test-intent-matrix.md` | Added | Required deliverable |

**Explicit Exclusions Verified:**
- `tests/commercial/test_c001b_authority_boundaries.py`: **NOT imported** (reference evidence only at `746de12f`).
- Application / runtime / migration / config / active v2 spec files: **0 files modified**.

---

## 5. Pre-Existing Warnings Observed (Not Suppressed)

1. `pytest_asyncio/plugin.py:306` (`PytestDeprecationWarning`): `asyncio_default_fixture_loop_scope` unset.
2. `fastapi/testclient.py:1` (`StarletteDeprecationWarning`): `httpx` deprecation notice in `starlette.testclient`.
3. `foxxe_mcp/oauth/provider.py:320` & `pydantic_settings/main.py:292` (6 occurrences across `test_mcp_oauth.py` & import): `AuthSettings.validate_token_resource` unset — pre-existing security/library item tracked under `REM-05` (`RIALU-SEC-001`), preserved without suppression.
