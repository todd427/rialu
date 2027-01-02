# RIALU-W9-INTEGRATION-001 — Canonical Non-Privileged Workspace Reconciliation Report

**Date (UTC):** 2026-12-31  
**Verdict:** `PASS_ENGINEERING` *(bounded synthetic offline integration only; NOT owner acceptance, UX replacement, authority/003/004/009 clearance, live migration, production/commercial release, or `main` merge)*  
**Brief:** [briefs/RIALU-W9-INTEGRATION-001.md](../../../briefs/RIALU-W9-INTEGRATION-001.md) (`Status: done`)  
**Authority:** [docs/v2/owner-disposition-wave9-2026-12-31.md](../../../docs/v2/owner-disposition-wave9-2026-12-31.md); [docs/v2/wave10-execution.md](../../../docs/v2/wave10-execution.md)  
**Host:** `poppy` (CPU-only Linux `7.0.0-42-generic` x86_64, `24` cores, `59 GiB` available / `62 GiB` total RAM, `2.3T` available disk)  
**Runtime:** Python `3.12.3`, SQLite `3.45.1`, pytest `9.2.0` (`/tmp/rialu-w5-integration-001-venv/bin/python`)  
**Execution Environment:** `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1` with `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB` unset  
**Execution Branch:** `integration/rialu-w9-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w9-integration-001` *(all 10 pre-existing sibling worktrees verified clean with 0 dirty files before and after execution)*  
**Exact Tested Commit:** `c39bd418765a274297e791a80ddbb9e7cb4a64e1` (tree `1832a4e6765308c3ea685d64dc868a56e70c6d68`)  
**Companion Artifacts:** [summary.json](summary.json) · [test-manifest.txt](test-manifest.txt) · [launch-guide.md](launch-guide.md)

---

## 1. G0 — Preflight, Provenance & Conflict Accounting

### 1.1 Exact Pinned Input Verification
All remote refs, commit hashes, exact tested trees, ancestry relationships, and zero post-test source drift were verified prior to merging:

| Pinned Input | Remote Ref | Report Commit | Tested Commit | Tested Tree | Source Drift (Tested -> Report) |
| --- | --- | --- | --- | --- | --- |
| **Wave 10 Registration** | `origin/dev/v2.0-wave10-spec` | `6c25ffe8a7b2952a6db50dd522d47a268be8f05c` | *(parent `7cc4470c3a04ff2273d4ac0c87db21c946bdc024`)* | `e0b2d20c8c5a574bcf7d3f6111dac1daf9c71c99` | Registration commit |
| **Pinned W7 Workspace** | `origin/integration/rialu-w7-integration-001` | `3e8f5b72e6a70c9c137204ead5ff60abde19a671` | `7c604ea64c4861433bda0fc3cfec3d0439e17388` | `277ba5217562c3d3c93d0411402084b5ae3d14f4` | **None** (`briefs/RIALU-W7-INTEGRATION-001.md` + `reports/v2/RIALU-W7-INTEGRATION-001/*` only) |
| **Pinned RIALU-001-R4** | `origin/dev/v2.0-rialu-001-r4` | `11e83aeec9f6a1824ba338c6ec4b881a6ab1e915` | `b3122ec6f25f111fc41e184ea62f4732aa86ac30` | `81ce45912b123831f4af0e04deb7beece3024ae5` | **None** (`briefs/RIALU-001-R4.md` + `reports/v2/RIALU-001-R4/*` only) |
| **Common W5 Ancestor** | `origin/integration/rialu-w5-integration-001` | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | `206978abfeb9779adbfe43b459611369b1b4532a` | **None** (`briefs/RIALU-W5-INTEGRATION-001.md` + `reports/v2/RIALU-W5-INTEGRATION-001/*` only) |

Ancestry verification confirmed `8a93f5e0` (W5) is an ancestor of both `3e8f5b72` (W7) and `11e83aee` (R4). Neither `dev/v2.0-rialu-000-r5`, `RIALU-006-UX-001`, nor any unrelated branch was merged.

### 1.2 Pre-Merge Clean Detached Worktree Reproductions
Before merging, both pinned tested commits were checked out into disposable detached worktrees (`/tmp/rialu-w9-repro-w7-*`, `/tmp/rialu-w9-repro-r4-*`), tested unfiltered without any modifications, and cleanly removed and pruned:

| Detached Worktree Target | Exact Commit / Tree | Command | Result |
| --- | --- | --- | --- |
| **W7 tested** | `7c604ea64c4861433bda0fc3cfec3d0439e17388` / `277ba5217562c3d3c93d0411402084b5ae3d14f4` | `pytest -q tests/` | **`654 passed, 0 failed`** (`12` warnings, `30.46s`) |
| **R4 tested** | `b3122ec6f25f111fc41e184ea62f4732aa86ac30` / `81ce45912b123831f4af0e04deb7beece3024ae5` | `pytest -q tests/` | **`663 passed, 0 failed`** (`12` warnings, `25.49s`) |

### 1.3 Merge Sequence, Intersections & Conflict Accounting
- **M1 (`--no-ff` merge of W7 `3e8f5b72` onto registration `6c25ffe8`):** Commit `1e3e231e9a67c0de30d462a8c41aea3f6f5e78df` (tree `979edb1644adc69490e7afe6e606069b418644f8`) — **0 conflicts** (clean `ort` merge).
- **M2 (`--no-ff` merge of R4 `11e83aee` onto M1 `1e3e231e`):** Commit `016383318526c38f37d140f8a4c922e0d5ef3b58` (tree `16e59f3f59773fe5d5c48bfe5f6d478d7f0a6b3a`) — **0 conflicts** (clean `ort` merge).
- **File Intersection Accounting (W5..W7 vs W5..R4):**
  - Source file intersection: **0 files** (`W5..W7` owns `v2_ideas/`, `v2_observations/`, `v2_workspace/`, `tests/v2/test_rialu_002_*`, `tests/v2/test_rialu_005_*`, `tests/w7_integration/`; `W5..R4` owns `v2_records/schema.py`, `docs/v2/data-model.md`, `tests/r3_compare/`, `tests/r4_backfill/`, `tests/v2/test_rialu_001_r3_*`, `tests/v2/test_rialu_001_r4_*`, `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py`).
  - Shared documentation/brief paths (`10` files in `briefs/` and `docs/v2/`): all identical or clean ancestors across Wave 7/8/9/10 registrations — **0 conflicts**.
- **Pre-G1 Combined Baseline Verification (on M2 `01638331`):**
  - Unfiltered `pytest -q tests/` returned **`715 passed, 0 failed`** (`12` warnings, `29.61s`), exactly matching `602 (W5) + 52 (W7) + 61 (R4) = 715` unique tests.

---

## 2. G1 — Launch Reliability Fixes & Authored Diff Accounting

### 2.1 Pre-Fix Reproduction of Owner-Observed Failures
Running `python3 -m v2_workspace.app --host 127.0.0.1 --port 8770` on Poppy prior to G1 edits reproduced both reported defects:
1. **Premature `runpy` import warning:**
   ```text
   <frozen runpy>:128: RuntimeWarning: 'v2_workspace.app' found in sys.modules after import of package 'v2_workspace', but prior to execution of 'v2_workspace.app'; this may result in unpredictable behaviour
   ```
   Caused by eager `from v2_workspace.app import (...)` inside `v2_workspace/__init__.py`.
2. **Unhandled `EADDRINUSE` traceback & cleanup gap:**
   `OSError: [Errno 98] Address already in use` propagated unhandled from `_DisposableWorkspaceHTTPServer((host, port), _Handler)` (outside the initialization cleanup guard), printing a raw traceback and leaking explicit disposable DB / WAL / SHM sidecars (and deferring temp-dir cleanup to GC finalizers).

### 2.2 Strictly Scoped Authored Changes (Tested Commit `c39bd418`)
Only the brief-authorized files were authored in the tested commit (`v2_workspace/workspace_ui.html`, `v2_workspace/fixtures.py`, `v2_records/`, `v2_ideas/`, `v2_observations/`, and all prior reports/tests remain byte-for-byte unchanged):

1. **`v2_workspace/__init__.py`** (`+34 / -9` lines):
   - Replaced eager imports with PEP 562 lazy module `__getattr__` and `__dir__`, keeping `__all__` and every public export (`ALLOWED_LOOPBACK_HOSTS`, `PALETTE_TOKENS`, `WORKSPACE_PALETTES`, `WorkspaceBackend`, `WorkspacePortInUseError`, `create_workspace_server`, `init_disposable_workspace_db`, `seed_unified_workspace_fixture`) intact while eliminating premature `v2_workspace.app` loading under `python -m v2_workspace.app`.
2. **`v2_workspace/app.py`** (`+218 / -141` lines, mostly indenting `_Handler` under the unified cleanup `try/except`):
   - Added `WorkspacePortInUseError(OSError)` carrying `host`, `port`, and a clear actionable message naming the requested port, stating that no existing process was modified and the port was not silently changed, and suggesting an alternate loopback port (`--port 8771` or `--port 0`).
   - Added strict TCP port range validation (`0 <= port <= 65535`, non-bool int) before any DB or temp-dir creation.
   - Wrapped both disposable DB initialization and `_DisposableWorkspaceHTTPServer` bind inside one cleanup guard (`_cleanup_disposable()`) so any bind/startup failure deterministically deletes the owned private temp dir or newly created explicit DB + sidecars.
   - Updated `main()` to handle `WorkspacePortInUseError`, `ValueError`/`FileExistsError`/`PermissionError`, and other `OSError` cleanly on `stderr` with nonzero exit codes (`1` / `2`) and zero Python tracebacks; flushed startup banner lines (`flush=True`) so actual bound ports (including `--port 0`) print immediately; installed a clean `SIGTERM` handler restoring prior signal disposition and triggering `server.server_close()` on normal shutdown as well as `Ctrl+C` (`SIGINT`).
   - Preserved zero `socket`/`subprocess`/v1/policy imports (passing W7's AST isolation check) and zero UI changes.
3. **`tests/w9_integration/`** (`3` new files, `15` new tests):
   - [test_g1_launch_and_port_reliability.py](../../../tests/w9_integration/test_g1_launch_and_port_reliability.py) (`7` tests): `-W error::RuntimeWarning` lazy import & public API preservation; programmatic & subprocess occupied-port `EADDRINUSE` handling via disposable socket with zero leak and undisturbed holder; real subprocess loopback 5-view HTTP walkthrough on both explicit alternate port and `--port 0` with `SIGINT` cleanup; `SIGTERM` cleanup; rejection of non-loopback host, invalid ports, unsafe `--db-path` (existing file, symlink, `..`, `rialu.db`, repo path), and env overrides (`RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_002_DB`, `RIALU_WORKSPACE_DB`) leaving canary bytes untouched.
   - [test_g1_g2_reconciled_composition_and_invariants.py](../../../tests/w9_integration/test_g1_g2_reconciled_composition_and_invariants.py) (`8` tests): R4 renamed/backfilled `project_uid` stability composed across `v2_ideas` (`extend_existing` proposal-only), `v2_observations` (session, held job `authority_conferred=0`, unknown telemetry freshness), and cross-process P04a restart/replay; injected reverse `legacy_project_id` alias corruption atomic rollback preserving workspace state; **5 repeated concurrent backfill + rollback schedules** confirming exact canonical snapshot equivalence; G2 schema/checksum/route/AST boundary invariant verification.

---

## 3. G2 — Full Qualification & Boundary Evidence (On Tested Commit `c39bd418`)

All commands ran offline on Poppy with `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1` and `RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB` unset. Zero skips, zero xfails, zero suppressions.

### 3.1 Applicable Test Suites (All Green — `764` Unique Applicable Nodeids)

| Suite / Scope | Command | Passed | Failed | Skipped / Xfail | Duration | Notes |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **Full unfiltered suite** | `pytest -v --tb=short tests/` | **730** | **0** | 0 / 0 | `30.60s` | `715` pre-new + `15` new W9 tests (`730` unique nodeids; `12` pre-existing warnings) |
| **R4 unchanged neutral invariants** | `pytest -q tests/r3_compare/r3_common_invariants_suite.py` | **33** | **0** | 0 / 0 | `1.69s` | Frozen file SHA-256 unchanged (`ac5a95b2...`) |
| **Original W5 explicit probe** | `pytest -q tests/w5_integration/known_defect_probes_red.py` | **1** | **0** | 0 / 0 | `0.07s` | Frozen file SHA-256 unchanged (`e3975d6a...`) |
| **R4 new reverse-ID regression** | `pytest -q tests/v2/test_rialu_001_r4_reverse_identity_reconciliation.py` | **12** | **0** | 0 / 0 | `0.46s` | Included in unfiltered `730` |
| **Tulip R3 post-rename backfill** | `pytest -q tests/v2/test_rialu_001_r3_post_rename_backfill.py` | **27** | **0** | 0 / 0 | `1.07s` | Included in unfiltered `730` |
| **Iris applicable net-new counts** | `pytest -q tests/v2/test_rialu_001_r4_iris_backfill_net_new_counts.py` | **22** | **0** | 0 / 0 | `1.04s` | Included in unfiltered `730` |
| **W7 safeguard suite** | `pytest -q tests/w7_integration/` | **16** | **0** | 0 / 0 | `1.66s` | Included in unfiltered `730` |
| **Unchanged RIALU-002 suite** | `pytest -q tests/v2/test_rialu_002_*.py` | **20** | **0** | 0 / 0 | `1.44s` | Included in unfiltered `730` |
| **Unchanged RIALU-005 suite** | `pytest -q tests/v2/test_rialu_005_*.py` | **16** | **0** | 0 / 0 | `0.59s` | Included in unfiltered `730` |
| **New W9 integration & launch suite** | `pytest -v tests/w9_integration/` | **15** | **0** | 0 / 0 | `2.54s` | Included in unfiltered `730`; includes 5 concurrency schedules |

- **Unique applicable nodeids:** `730` (auto-collected `tests/`) + `33` (explicit neutral) + `1` (explicit W5 probe) = **`764` unique applicable tests, `764/764` passed**.

### 3.2 Historical Frozen Iris Cross-Test & Intentionally Unresolved Red Probes (Reported Separately — NOT Green)

| Separate Suite | Command | Passed | Failed | Classification |
| --- | --- | ---: | ---: | --- |
| **Historical frozen Iris R3 cross-test** | `pytest -q tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py` | **21** | **1** | **Documented count-only incompatibility** (`test_r3_repeat_backfill_after_single_and_multiple_renames_with_exact_half_open_boundaries`: frozen Iris asserts `aliases_registered == 1` vs owner-adopted canonical net-new `0`; file bytes unchanged `b186ba56...`, zero weakening) |
| **W3 red defect probes** | `pytest -q tests/w3_integration/known_defect_probes_red.py` | **1** | **2** | **Intentionally unresolved — NOT green** (2 authority-layer probes held outside non-privileged lane) |
| **R2 authority review red findings** | `pytest -q tests/r2_review/red_findings_r2_review.py` | **0** | **20** | **Intentionally unresolved — NOT green** (held authority lane; R5 is under separate independent Iris review and NOT merged here) |
| **COST prep desired invariants** | `pytest -q tests/cost_prep/desired_invariants_red.py` | **0** | **11** | **Intentionally unresolved — NOT green** (COST-001 G1–G6 held by owner disposition) |

- **Total unique nodeids executed across all categories:** `764 + 22 + 3 + 20 + 11 = 820` unique nodeids (documented in [test-manifest.txt](test-manifest.txt)).

### 3.3 Boundary, Schema, Migration & Frozen-Bytes Invariants

| Invariant | Verified Value | Status |
| --- | --- | --- |
| v1 default schema tables (`init_v1_db()`) | **`23`** (`V1_ACTIVE_TABLES` exact match) | Verified |
| Opt-in v2 schema tables (`apply_v2_migrations()`) | **`51`** (`23` v1 + `28` v2) | Verified |
| Six pinned migration checksums | `v1_baseline_029` (`dad17b37...`), `v2_001` (`4346aa9f...`), `v2_002` (`7c295683...`), `v2_003` (`d8c88c56...`), `v2_004` (`cefcbb67...`), `v2_005` (`61c7049e...`) | All 6 exact match |
| Inherited v1 API / WS / MCP surface | **`87`** OpenAPI HTTP paths, **`5`** WebSocket routes, **`7`** MCP tools | Verified unchanged |
| Runtime `tools.v2_policy` imports in v2 packages | **`0`** across `v2_records/`, `v2_ideas/`, `v2_observations/`, `v2_workspace/` | Verified via AST |
| v1 route/static mounts for v2 workspace/ideas/obs | **`0`** references in `main.py`, `routers/*`, OpenAPI paths | Verified |
| DEC-001 proposals & held job authority | `state='proposal'` only (`approved`/`revoked` -> `403`); held jobs `authority_conferred=0`; direct controls -> `403` | Verified |
| Frozen reports & prior test bytes | `git diff` vs W7 (`3e8f5b72`) and R4 (`11e83aee`) across all frozen paths = empty (`0` bytes changed) | Verified |

### 3.4 Real Loopback HTTP Session Evidence (All Five Workspace Views)
Launched via real subprocess (`python3 -W error::RuntimeWarning -m v2_workspace.app --host 127.0.0.1 --port 0`), bound on `http://127.0.0.1:45923` with private disposable DB `/tmp/rialu-workspace-o3iqdpub/rialu_workspace_demo.db`:
- `GET /` -> `200 OK` (`45,872` bytes HTML shell; all 5 tabs `tab-overview`, `tab-ideas`, `tab-research`, `tab-operations`, `tab-machines` present; zero external URLs)
- `GET /api/workspace/overview?scope=owner` -> `200 OK` (`3` ideas, `1` investigation, `1` deferred, `3` pending proposals, `1` held job, `3` machines, `6` sessions, `2` open P04a findings, `1` handover checkpoint)
- `GET /api/workspace/overview?scope=assistant` -> `200 OK` (`2` ideas, `1` machine, `4` sessions, `1` open P04a finding; zero restricted canary or `synth-host-beta` leakage)
- `GET /api/workspace/ideas?scope=owner` -> `200 OK`
- `GET /api/workspace/research?scope=owner` + `GET /api/workspace/export/<uid>?scope=owner&format=markdown` -> `200 OK` (`5,908` chars)
- `GET /api/workspace/operations?scope=owner` -> `200 OK` (`reconstructed_from_db: true`)
- `GET /api/workspace/machines?scope=owner` -> `200 OK` (`placement_decision_made: false`)
- Shutdown via `SIGINT` -> exit code `0`, empty `stderr`, disposable DB and `/tmp/rialu-workspace-o3iqdpub` completely removed.

---

## 4. Disclosed Limitations, Risks & Non-Goals

1. **Fully erased history vs legitimate first import ambiguity (inherited R4 risk):** If both `v2_projects` and all `v2_entity_aliases` rows are completely wiped outside normal migrations, a subsequent backfill is indistinguishable from a legitimate first import. No live migration clearance is granted here.
2. **Manual accessibility gaps (no WCAG 2.2 AAA claim):** Automated HTML/contrast tests confirm landmarks, skip link, labels, keyboard tablist structure, and WCAG contrast ratios across all five palettes, but manual screen-reader (NVDA/VoiceOver/Orca), magnification, and assistive-technology usability testing have not been performed.
3. **Synthetic / offline boundary:** Zero live host telemetry, SSH/PTY, Mnemos, Git, Fly, or provider wiring exists; all fixtures are synthetic and strictly disposable.
4. **Pre-existing non-blocking warnings (`12` in unfiltered pytest):**
   - `pytest.console_main()` deprecation warning from `/tmp/rialu-w5-integration-001-venv/bin/pytest` launcher script (venv packaging).
   - `pytest-asyncio` unset `asyncio_default_fixture_loop_scope` deprecation warning.
   - `starlette.testclient` `httpx` -> `httpx2` deprecation warning (`1`).
   - `foxxe_mcp` / `pydantic_settings` `AuthSettings.validate_token_resource` deprecation warnings (`6`).
   - `os.fork()` in multi-threaded process deprecation warnings (`5`) from legacy `agent/rialu-agent.py:744` during `tests/test_pty_terminal.py`.
   - Zero `runpy` / `v2_workspace` warnings remain.
5. **Strict non-goals respected:** No UI redesign (owned separately by `RIALU-006-UX-001`), no merge of `RIALU-000-R5` or authority changes, no `RIALU-003`/`004`/`009` release, no `COST-001` implementation, no production/commercial release, and no merge into `main`. Stopped here for owner review.
