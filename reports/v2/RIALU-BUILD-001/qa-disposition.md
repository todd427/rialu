# RIALU-BUILD-001 (G2) — Independent QA Candidate Disposition Review

**Candidate Reviewed:** `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` (`test(c001-b-r1): retire orphaned cc_wrapper test and repair usage/export date fixtures`)
**QA Report Reference:** `ee255d42978ba7b0df1a1ecd9eee962f58790337` (`origin/integration/c001-b-r1`)
**Compared Against Baseline:** `8cef7d377efd64dab42ae4c81cd47b906179b163` (`origin/dev/v2.0-build-prep`) and `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` (`origin/dev/v2.0`)
**Date:** 2026-12-30
**Reviewer Independence:** Independent non-author review executed in a separate session on an isolated disposable candidate worktree (no merge or cherry-pick onto `dev/v2.0`, `main`, or `integration/rialu-build-001`).
**Recommended Disposition:** **`RECOMMEND_ACCEPT_TEST_ONLY_CANDIDATE`** *(candidate remains unmerged and pending explicit owner approval)*

---

## 1. Scope Verified (`39ef537..a191b2e`)

Cherry-picking `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` alone touches **exactly 3 test files** (`+144 / -213` lines) and imports **zero** commercial packages, registration docs, production application code, or competing authority harnesses:

| Path | Change | Lines | Production / Commercial Code Touched? |
| --- | --- | ---: | --- |
| `tests/test_cc_wrapper.py` | Deleted | `-198` | None (orphaned test for retired module) |
| `tests/test_export.py` | Modified | `+20 / -1` | None (test fixture repair + 90/91-day boundary guard) |
| `tests/test_usage.py` | Modified | `+124 / -14` | None (dynamic UTC fixture helper + 4 boundary/TZ guards) |

**Explicit Exclusion Confirmed:** Parent commit `39ef53796ce4b67099ad8bda06a377b65617b065` (`briefs/RIALU-C001-B-R1.md`, `docs/commercial/parallel-engineering.md`), report commit `ee255d42978ba7b0df1a1ecd9eee962f58790337` (`reports/commercial/RIALU-C001-B-R1/*`), and `origin/commercial/c001-b`'s 1,491-line competing authority test (`tests/commercial/test_c001b_authority_boundaries.py`) are **NOT** imported into the integration candidate.

---

## 2. File-by-File Independent Audit

### 2.1 `tests/test_cc_wrapper.py` — Deletion Justified (`JUSTIFIED`)

1. **Git history verification:** `agent/cc_wrapper.py` was intentionally deleted in commit `b827f3e` (`chore: remove cc_wrapper.py (Dream engine, retired)`).
2. **Full-tree reference check at `8cef7d3`:** `git grep -n "cc_wrapper" 8cef7d3` confirms zero runtime or production imports anywhere in the repository; only historical documentation (`docs/faire-security-handoff.md`, `CLAUDE.md`) and `tests/test_cc_wrapper.py` itself mention `cc_wrapper`.
3. **Collection impact:** Leaving `tests/test_cc_wrapper.py` in place causes unfiltered `pytest tests/ -q` to abort collection immediately with exit code `2` (`ModuleNotFoundError: No module named 'cc_wrapper'`), preventing clean unfiltered verification of the 470+ active tests.
4. **Coverage gap check (non-suppression):** Deleting the orphaned test does not reduce coverage of any live module. However, as independently noted in `RIALU-AUDIT-001` (`ba00f94`) and `RIALU-C001-B-R1` (`ee255d4`), `routers/agents.py:_verify_agent_sig` (`POST /api/agents/{agent_id}/event`) still has 0% coverage with `RIALU_AGENT_KEY` set and fails open when unset. That defect remains explicitly tracked under **`REM-08` (`RIALU-SEC-001`)** and is neither hidden nor weakened by retiring `test_cc_wrapper.py`.

### 2.2 `tests/test_export.py` — Date Fixture Repair & Guard Justified (`JUSTIFIED`)

1. **Root cause of baseline failure:** `test_export_usage_with_data` hardcoded `'2026-03-24'`, which fell outside `routers/export.py`'s rolling `date('now', '-90 days')` query window after June 2026, causing `assert len(rows) == 1` to fail with `0 == 1`.
2. **Repair audit:** Replacing `'2026-03-24'` with SQLite `date('now')` matches the existing pattern in `test_export_worklog_with_data` and keeps all existing assertions (`status_code == 200`, `len(rows) == 1`, `rows[0]["api_key_name"] == "test-key"`, `rows[0]["input_tokens"] == "50000"`) intact verbatim.
3. **Added coverage:** `test_export_usage_excludes_stale_rows_outside_window` uses SQLite `date('now', '-91 days')` vs `date('now', '-90 days')` to prove exact 90-day inclusive inclusion and 91-day exclusion without relying on wall-clock Python-vs-SQLite conversion.

### 2.3 `tests/test_usage.py` — Dynamic UTC Fixture & Boundary Guards Justified (`JUSTIFIED_WITH_MINOR_NOTE`)

1. **Root cause of baseline failures:** Hardcoded `'2026-03-22'` and `'2026-03-21'` in `CSV_DATA` fell outside `routers/usage.py`'s `date('now', 'start of month')` and `date('now', '-30 days')` windows, breaking all 5 query tests (`test_import_csv_upserts`, `test_usage_summary`, `test_usage_by_model`, `test_usage_by_key`, `test_usage_daily`).
2. **Existing assertion preservation:** Verified line-by-line that all 6 original test functions retain every original HTTP call and every original numeric/key/model/date assertion (`rows_imported == 3`, `len(resp.json()) == 2`, `month_input_tokens == 350000`, `claude-sonnet-4-20250514`, `claude-haiku-4-5-20251001`, `test-key`, `other-key`, both distinct dates present).
3. **Calendar & SQL compatibility check:** Verified `routers/usage.py` SQL predicates (`WHERE usage_date >= date('now', 'start of month')` and `WHERE usage_date >= date('now', '-? days')`). Because neither predicate imposes an upper bound `<= date('now')`, `_window_dates()` returning `(ref + 1 day, ref)` on day 1 of a month and `(ref, ref - 1 day)` on days 2..31 satisfies both current-month and 30-day predicates across all calendar boundaries (year start, 31-day/30-day month ends, non-leap Feb 28 -> Mar 1, leap Feb 29 -> Mar 1).
4. **Added coverage (+4 tests):**
   - `test_usage_excludes_stale_rows_outside_window` (regression guard proving old rows like `2020-01-15` remain excluded).
   - `test_usage_exact_window_boundary` (verifies exact `-30 days` inclusive vs `-31 days` exclusive across `/daily`, `/by-key`, `/by-model`).
   - `test_window_dates_boundaries` (validates `_window_dates()` against SQLite across 11 calendar boundary dates).
   - `test_window_dates_uses_utc_not_local_tz` (verifies UTC alignment under `Pacific/Kiritimati`, `Pacific/Honolulu`, and `UTC`).
5. **Minor non-blocking caveats recorded honestly:**
   - *UTC midnight straddle:* If a test process evaluates Python `datetime.now(timezone.utc).date()` at `23:59:59.999 UTC` and SQLite evaluates `date('now')` at `00:00:00.001 UTC`, `test_usage_exact_window_boundary` (or day-1 month rollover) could straddle the day boundary. Acceptable for test-only fixture; could later be eliminated if `routers/usage.py` accepts injectable clock/as-of date.
   - *Future upper-bound SQL coupling:* If `routers/usage.py` ever adds `AND usage_date <= date('now')`, `_window_dates()` day-1 `ref + 1 day` would need adjustment. No current impact.

---

## 3. Independent Timezone & Full-Suite Verification

Executed in an isolated disposable virtualenv (`Python 3.12.3`, `pytest 9.2.0`, `RIALU_TEST=1`, CPU-only, disposable SQLite) on the Stage B integration candidate (`be49e868c01d40bbd49a9b511d75b0fcb6d043da`):

| Test Command / TZ | Scope | Result | Exit Code |
| --- | --- | --- | ---: |
| `TZ=UTC pytest tests/ -v` | Full suite unfiltered (all 41 files) | **477 passed, 0 failed, 0 skipped, 0 errors** | `0` |
| `TZ=UTC pytest tests/test_usage.py tests/test_export.py -q` | Usage + export (UTC) | **21 passed, 0 failed** | `0` |
| `TZ=Pacific/Kiritimati pytest tests/test_usage.py tests/test_export.py -q` | Usage + export (UTC+14) | **21 passed, 0 failed** | `0` |
| `TZ=Pacific/Honolulu pytest tests/test_usage.py tests/test_export.py -q` | Usage + export (UTC-10) | **21 passed, 0 failed** | `0` |
| `TZ=Europe/Dublin pytest tests/test_usage.py tests/test_export.py -q` | Usage + export (Europe/Dublin) | **21 passed, 0 failed** | `0` |
| `TZ=America/Los_Angeles pytest tests/test_usage.py tests/test_export.py -q` | Usage + export (UTC-8) | **21 passed, 0 failed** | `0` |

---

## 4. Disposition Recommendation for Owner

- **QA Recommendation:** **`APPROVE_CHERRY_PICK_OF_a191b2e9`** onto the future owner-approved v2 integration base, **excluding** `39ef5379` (commercial registration) and `ee255d42` (commercial report directory) so the internal v2 tree remains free of commercial-only packages.
- **Current Status:** Held as a disposable candidate only (`NOT` merged into `dev/v2.0` or `main`, and `NOT` committed on `integration/rialu-build-001`). Requires explicit owner approval before application.
