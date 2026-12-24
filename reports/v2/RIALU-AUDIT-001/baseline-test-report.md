# RIALU-AUDIT-001 — G4 Offline Baseline Test & Coverage Report

**Audit Date:** 2026-12-24  
**Execution Host:** Isolated Linux x86_64 CPU-only host (Python `3.12.3`, Node `v20.19.6`, Git `2.43.0`)  
**Isolation Guarantee:** All tests ran in disposable `/tmp/rialu-audit-001-work/` virtual environments with disposable SQLite databases, `RIALU_TEST=1` / `TIMIRE_SSH=local`, isolated `$HOME`, zero production secrets, zero live scheduler, zero external network side effects. Disposable `/tmp` environments were removed after execution.

> **Epistemic Boundary:** Offline test passes prove only local unit/integration behaviour against synthetic fixtures and stubs. **Source presence is not runtime verification, and offline test passes do not constitute live or production qualification.**

---

## 1. Test Environment & Installed Versions

| Disposable Environment | Key Installed Packages |
| --- | --- |
| `venv-rialu` (Rialú `fd6522a` + `RIALU-000` `3439ae5`) | `Python 3.12.3`, `fastapi==0.168.4`, `uvicorn==0.58.0`, `APScheduler==3.11.4`, `httpx==0.29.0`, `psutil==7.2.2`, `websockets==17.4`, `cryptography==51.0.1`, `PyJWT==2.15.1`, `foxxe-mcp==0.6.2`, `mcp==1.30.0`, `jsonschema==4.26.0`, `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `pytest-cov==7.1.0`, `coverage==7.18.0` |
| `venv-timire-stdlib` (Timire `2cee19f`, core only) | `Python 3.12.3`, `pytest==9.2.0`, `pytest-cov==7.1.0`, `coverage==7.18.0` (no `foxxe-mcp`) |
| `venv-timire-mcp` (Timire `2cee19f`, `mcp` extra) | `Python 3.12.3`, `foxxe-mcp==0.5.2`, `mcp==1.30.0`, `pytest==9.2.0`, `pytest-cov==7.1.0`, `coverage==7.18.0` |
| Faire static / blocked check (`2aefa83`) | `node v20.19.6`; `cargo`/`rustc` **NOT INSTALLED**; `node_modules` / `@playwright/test` / browser binaries **NOT INSTALLED** |

---

## 2. Summary of Offline Test Runs

| Run ID | Repo & Pinned Commit | Command | Result | Passed | Failed | Errors | Skipped | Warnings | Statement Coverage |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A1** | Rialú `fd6522a` (unfiltered) | `RIALU_TEST=1 python -m pytest tests/ -q` | **ERROR (collection)** | 0 | 0 | 1 | 0 | 3 | N/A |
| **A2** | Rialú `fd6522a` (ignoring retired wrapper test) | `RIALU_TEST=1 python -m pytest tests/ --ignore=tests/test_cc_wrapper.py --cov=. --cov-report=term-missing -q` | **FAIL (6 pre-existing date-window failures)** | **402** | **6** | 0 | 0 | 7 | **81%** overall (`6772` stmts, `1278` miss; includes test files — see §4 for production-only breakdown) |
| **B** | Rialú `RIALU-000` policy model `3439ae5` (archived read-only) | `python -m pytest tests/v2/test_policy_contract.py --cov=tools/v2_policy --cov-report=term-missing -q` | **PASS** | **37** | 0 | 0 | 0 | 1 | **95%** (`505` stmts, `24` miss) |
| **C1** | Timire `2cee19f` (stdlib-only, isolated `$HOME`) | `HOME=$TMP_HOME TIMIRE_SSH=local python -m pytest tests/ --cov=timire --cov-report=term-missing -q` | **PASS (MCP skipped)** | **24** | 0 | 0 | **1** | 0 | **88%** (`timire.py`: `403` stmts, `49` miss) |
| **C2** | Timire `2cee19f` (with pinned `foxxe-mcp==0.5.2`, isolated `$HOME`) | `HOME=$TMP_HOME TIMIRE_SSH=local python -m pytest tests/ --cov=timire --cov=timire_mcp --cov-report=term-missing -q` | **PASS** | **42** | 0 | 0 | 0 | 0 | **91%** (`timire.py` 90%, `timire_mcp.py` 97%) |
| **D1** | Faire `2aefa83` JS syntax check | `node --check src/main.js` | **PASS (syntax only)** | 1 | 0 | 0 | 0 | 0 | N/A |
| **D2** | Faire `2aefa83` Playwright browser suite (`tests/faire.spec.js`, 18 tests) | `npx playwright test` (not run — blocked) | **BLOCKED** | 0 | 0 | 0 | 0 | 0 | N/A — see §5 |
| **D3** | Faire `2aefa83` Rust/Tauri (`src-tauri/`) | `cargo test` (not run — blocked) | **BLOCKED** | 0 | 0 | 0 | 0 | 0 | N/A — `cargo`/`rustc` absent AND `src-tauri/src/lib.rs` defines **0** `#[test]` unit tests |

---

## 3. Exact Errors, Failures & Notable Warnings

### 3.1 Rialú Collection Error (Run A1)
- `ERROR tests/test_cc_wrapper.py` — `ModuleNotFoundError: No module named 'cc_wrapper'` at `tests/test_cc_wrapper.py:12`.
- **Root cause:** `agent/cc_wrapper.py` (Dream stream-json wrapper) was intentionally removed in commit `b827f3e` (2026-08-29) while `tests/test_cc_wrapper.py` remained tracked. Reconciled in `RIALU-C001-B` (`746de12`) / `RIALU-C001-B-R1` (`ee255d4`, pending G4 owner disposition & `RIALU-C001-B-R2`).

### 3.2 Rialú Pre-Existing Failures (Run A2 — 6 / 408)
All 6 failures stem from hardcoded March 2026 fixture dates (`2026-03-21`, `2026-03-22`) falling outside SQLite's `date('now', '-30 days')` / `date('now', 'start of month')` / `date('now', '-90 days')` query windows on `2026-12-24`:
1. `tests/test_export.py::test_export_usage_with_data` — `assert 0 == 1`
2. `tests/test_usage.py::test_import_csv_upserts` — `assert 0 == 2`
3. `tests/test_usage.py::test_usage_summary` — `assert 0 == 350000`
4. `tests/test_usage.py::test_usage_by_model` — `AssertionError: assert 'claude-sonnet-4-20250514' in set()`
5. `tests/test_usage.py::test_usage_by_key` — `AssertionError: assert 'test-key' in set()`
6. `tests/test_usage.py::test_usage_daily` — `AssertionError: assert '2026-03-22' in []`

### 3.3 Security-Relevant Warning Captured Live (Runs A1 & A2)
- `foxxe_mcp/oauth/provider.py:320: DeprecationWarning: AuthSettings.validate_token_resource is not set, so bearer tokens are not checked against resource_server_url; it will default to True in 3.0 when resource_server_url is set.`
- **Verified API finding:** Inspecting `foxxe-mcp==0.6.2`'s `FoxxeOAuthProvider.auth_settings()` confirmed it does **not** expose a `validate_token_resource` parameter when constructing `mcp.server.auth.settings.AuthSettings`, even though `mcp==1.30.0` supports `validate_token_resource: bool | None`. Furthermore, `RialuOAuthProvider.load_access_token` (`mcp_server.py:139`) returns static-token `AccessToken` without a `resource` attribute. Directly feeds `RIALU-SEC-001` (`REM-05`) and potential `foxxe-mcp` follow-on assignment.

### 3.4 Timire Skip (Run C1)
- `tests/test_timire_mcp.py` — 1 module-level skip via `pytest.importorskip("foxxe_mcp", reason="the MCP surface is the mcp extra")`. When run in `venv-timire-mcp` with exact pinned `foxxe-mcp==0.5.2` (Run C2), all 18 MCP tests + 24 core tests pass (`42/42`).
- Note: Timire's `TIMIRE_SSH=local` path runs `sh -lc <cmd>`, which sources `$HOME/.profile`; running with an isolated disposable `$HOME` prevents host shell-profile contamination (matching `TIMIRE-SEC-001` W0 findings).

---

## 4. Rialú Production-Code Coverage Breakdown (Run A2)

Excluding test modules themselves, production code statement coverage exposes **major untested surfaces** that must not be assumed runtime-verified from source presence alone:

| Module | Stmts | Miss | Cover | High-Risk Uncovered Paths |
| --- | ---: | ---: | ---: | --- |
| `poller.py` | 282 | 205 | **27%** | `poll_flyio`, `poll_railway`, `poll_fly_billing`, `poll_github_loc`, `poll_github_repos`, `run_all_now` — **0% covered** |
| `ws_hub.py` | 311 | 220 | **29%** | `handle_agent`, `_handle_agent_message`, `_store_heartbeat`, `_check_cc_waiting`, `_store_api_scan`, `handle_browser_terminal` bridge, `run_agent_action` |
| `agent/rialu-agent.py` | 631 | 438 | **31%** | `get_filtered_processes`, `scan_repos`, `scan_repo_apis`, `enumerate_tmux`, `detect_claude_sessions`, `detect_claude_processes`, **all 5 `handle_action` handlers**, main loops |
| `routers/milestone_review.py` | 139 | 72 | **48%** | `_check_milestone` (GitHub search & confidence scoring L89–183) |
| `routers/sentinel.py` | 64 | 32 | **50%** | `_sentinel_get`, `_sentinel_patch`, `GET`/`PATCH /api/sentinel/settings` |
| `seed_config.py` | 60 | 60 | **0%** | Entire seeder |
| `routers/mcp_status.py` | 73 | 25 | **66%** | OAuth/MCP probe parsing paths |
| `faire_hub.py` | 37 | 12 | **68%** | `broadcast` error cleanup |
| `routers/mnemos.py` | 66 | 20 | **70%** | `_mnemos_get`, `_mnemos_post`, `ingest_activity` |
| `routers/agents.py` | 91 | 23 | **75%** | **`_verify_agent_sig` L26–31 (0% tested with `RIALU_AGENT_KEY` set) and 403 rejection L59** |
| `routers/briefs.py` | 168 | 41 | **76%** | `fetch_github_briefs` live GitHub REST paths |
| `routers/machines.py` | 168 | 25 | **85%** | **`cc_session_start_remote` (L283–292), `cc_session_stop_remote` (L298–307), `init_repo_remote` (L318–327)** |
| `routers/export.py` | 50 | 7 | **86%** | `export_sentinel` |
| `main.py` | 151 | 17 | **89%** | `lifespan` scheduler branch, WS route wrappers, `POST /api/test-broadcast` |
| `routers/budget.py` | 133 | 15 | **89%** | `refresh_budget`, `api_projects`, `map_api_project` |
| `routers/github.py` | 81 | 7 | **91%** | `refresh_repos`, error branches |
| `routers/lifecycle.py` | 133 | 12 | **91%** | Default GitHub API fallback |
| `auth.py`, `routers/projects.py`, `routers/worklog.py`, `db.py`, `routers/spend.py`, `cf_access.py`, `routers/decisions.py`, `commit_worklog.py`, `routers/usage.py`, `routers/divergence.py`, `mcp_server.py`, `routers/commits.py`, `routers/deployments.py` | 1,100 | 35 | **93–100%** | Well-covered unit/route surfaces (note: `routers/projects.py:293-305` `site_url` ping and `auth.py:21` fail-open branch uncovered) |
| **Browser SPA (`static/index.html`, `static/term.html`)** | 2,222 lines | — | **0%** | **Zero automated browser/JS/accessibility tests exist in Rialú** |

---

## 5. Blocked Dependencies & Unverified Runtime Surfaces (Reported Explicitly)

1. **Faire Browser/Playwright Tests (`tests/faire.spec.js`, 18 tests) — `BLOCKED`:**
   - Host lacks `node_modules`, `@playwright/test`, and Playwright browser binaries (`no purchases` / no offline mock server).
   - `tests/faire.spec.js:3` explicitly requires a live network Rialú API (prohibited by G4 offline constraint).
   - `tests/faire.spec.js:206` asserts against `src/dreaming.html`, which does not exist at `2aefa83`.
2. **Faire Rust/Tauri Compilation & Unit Tests (`src-tauri/`) — `BLOCKED`:**
   - `cargo` and `rustc` are not installed on the audit host.
   - Source inspection of `src-tauri/src/lib.rs` (304 lines) confirmed **zero** `#[test]` functions exist.
3. **Rialú Browser SPA (`static/index.html`, `static/term.html`) — `UNVERIFIED`:**
   - Zero automated JS/Playwright/accessibility (`axe-core`) tests exist in Rialú at `fd6522a`.
   - Two live JS defects were verified by static source inspection (`static/index.html:2065` literal `'y Enter'` with `send-keys -l`, and `static/index.html:2148,2154` broken `[data-tab="projects"]` selector vs `data-p="projects"`).
4. **Live Infrastructure & Deployment Verification — `OUT_OF_SCOPE / UNVERIFIED`:**
   - No live Fly.io app, Railway service, Cloudflare Access policy, Taisce secret store, Mnemos/Sentinel endpoint, SSH worker, or live SQLite database was queried. Live qualification requires separate explicit owner authority.
