# RIALU-W12-INTEGRATION-001 — Canonical Offline Operations Composition Report

**Date (UTC):** 2027-01-02  
**Verdict:** `PASS_ENGINEERING_BOUNDED` *(offline canonical composition candidate ONLY; NOT owner acceptance, NOT live pilot, NOT authority/Timire/008/COST clearance, NOT production deploy, NOT `main` merge)*  
**Owner Review:** `PENDING`  
**Brief:** [briefs/RIALU-W12-INTEGRATION-001.md](../../../briefs/RIALU-W12-INTEGRATION-001.md) (`Status: done`)  
**Authority:** [docs/v2/wave12-execution.md](../../../docs/v2/wave12-execution.md)  
**Host:** `poppy` (CPU-only Linux `7.0.0-42-generic` x86_64)  
**Runtime:** Python `3.12.3`, pytest `9.2.0`, Playwright Chromium `160.0.8195.19` (`/tmp/rialu-w12-integration-001-venv/bin/python`)  
**Execution Environment:** `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1` with `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB`, `RIALU_OPS_PREVIEW_DB` unset  
**Execution Branch:** `integration/rialu-w12-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w12-integration-001` *(all 12 sibling worktrees verified clean with `0` dirty files before and after execution)*  
**Exact Tested Commit:** `c91824a0d9dcbfb7068138a1f86953a855c4daed` (tree `15ad8e156cfdfe7d68f1a239ba29fb71ce56a911`)  
**Companion Artifacts:** [summary.json](summary.json) · [conformance-vectors.json](conformance-vectors.json) · [cross-track-matrix.md](cross-track-matrix.md) · [test-manifest.txt](test-manifest.txt)

---

## 1. G0 — Pin Verification, Ancestry & Merge Accounting

All pinned origin commits were verified prior to merging. Zero post-test source drift existed between any track's tested commit and report tip (reports/brief status only). File intersection across all four merged branches since Wave 11 registration (`5419be99`) was **0 files**; all four `--no-ff` merges completed cleanly with **0 conflicts**.

| Step / Pinned Input | Report Commit | Tested Commit | Merge Commit (`--no-ff`) | Merge Tree | Conflicts |
| --- | --- | --- | --- | --- | ---: |
| **Wave 12 Registration** | `a16c8267f136d8531f6ec63bb149ac4e01a37402` | *(spec base)* | *(worktree base)* | `a8a77a29b344f2c9bd6e8c4764a757f2129a6155` | — |
| **M1 — W9 Workspace** | `434be95f833526407f2ec0fe7a8ddd10cf254e94` | `c39bd418765a274297e791a80ddbb9e7cb4a64e1` | `4bd0405aebfc354fba9e169a25491d9946c40b6b` | `d2a45471f1ac44514989d39bd3bcc6ca388ddf14` | **0** |
| **M2 — OPS-001 Backend** | `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64` | `0c56f1f249a8ca244703229201eb8c8c1a2ab529` | `b8d3598124423ec79a74cc61dba33d22f96d2cb2` | `7b93224ddbaaed60a862e2ec554644654a487ef2` | **0** |
| **M3 — CODER-001 Adapters** | `6246caf95f7987c25b7c24ea2aafbc0779e456f7` | `67a5174df38af0813c9ac08ddd1f715235b27cde` | `0ab6f2fb96561fd92dad91ee9e224b228e70abf8` | `754561894622a2a0bce2286be02f96ade7fc11bd` | **0** |
| **M4 — UX-002 Static Assets** | `127d8d2f3a437e6dd365f307198517a5dd1ea76a` | `b90ff6d16d812d82ad491844fa39da4ef02d7ee0` | `ca697a9300d4a3b67d16464519e10ae3510f4a44` | `a1278ce7f0096443ff02849f65686043ecb76807` | **0** |

- **Ancestry note:** `434be95f` (W9) is a verified ancestor of `db732d0c` (OPS-001); `5419be99` (Wave 11 registration) is the common merge-base across OPS-001, CODER-001, UX-002, and Wave 12 registration.
- **R5 Boundary:** `RIALU-000-R5` (`f2342258a2629da31f3c737b74b02c583aa952c5` / tested `b04a10ef`) was **NOT merged** and NO authority runtime was mounted.
- **Zero Drift on Protected Sibling Tracks:**
  - `git diff --exit-code 127d8d2f -- ux/ tests/ux_006/ tests/ux_006_ops/` -> **0 bytes diff**
  - `git diff --exit-code 6246caf9 -- v2_coder_preview/ tests/coder_preview/` -> **0 bytes diff**
- **M4 Baseline Test Accounting (pre-G1):** `792 passed, 0 failed` across W9 (`730`) + OPS-001 (`30`) + CODER-001 (`32`) plus `8/8` UX-002 `test_preview_api.py` unittest pass.

---

## 2. G1 — One Canonical Composition (`v2_ops_integration/`)

All new composition code lives strictly in `v2_ops_integration/`, with one permitted 14-line surgical backend interop fix in `v2_ops_preview/backend.py` allowing opaque `taisce://ref/...` URIs on `POST /auth-intents` (`method="vault_reference"`) so CODER-001's `SyntheticTaisceResolver` interoperates cleanly with OPS-001's ledger validation.

- **[v2_ops_integration/scope.py](../../../v2_ops_integration/scope.py):** Explicit authorization-semantics scope mapping reconciling OPS (`owner`, `assistant`, `viewer`) and UX-002 (`owner_preview`, `restricted_contributor`). Both `assistant` and `restricted_contributor` explicitly carry `implicit_role_grant=False`, withhold `restricted` classifications (`CANARY-RESTRICTED-OPS-PREVIEW-991`), and deny `accept_bounded` (`403`). Client-supplied role/authority escalation keys in JSON bodies are rejected fail-closed (`403`) with zero state mutation.
- **[v2_ops_integration/coder_bridge.py](../../../v2_ops_integration/coder_bridge.py):** Composes real `v2_coder_preview` `CoderManifestRegistry`, `CoderAdapterPlanner`, `WorkerAuthStateMachine`, `SyntheticTaisceResolver`, `Redactor`, `StreamEventParser`, and `FakeBinaryExecutor` using 4 SHA-256 allowlisted synthetic Python scripts (`fake_{agy,codex,claude,mcode}_cli.py`) inside a private `0o700` temp sandbox. Zero real vendor binaries, `shell=False` hardcoded, stdin-only prompt delivery, owned process-group cleanup verified, and `scientific_verdict="not_assessed"`.
- **[v2_ops_integration/composition.py](../../../v2_ops_integration/composition.py):** Single `OpsIntegrationComposition` backed by **ONE disposable SQLite ledger** (`OpsPreviewLedger` + additive `ops_integ_*` tables in the same temp SQLite file). **Zero** `preview_api.py` import and **zero** duplicate transient JSON store. Enforces A1 (`reopen` append-only event), A2 (strict `sessions` vs `simulated_sessions` with `simulated_mixed_into_real: false`), A3 (atomic `follow_on` linked intent + rollback on fault), `403` denied acceptance/scope/policy, `400` malformed/secret-hygiene, `409` CAS/idempotency conflict, `authority_conferred=0`, and `dispatch_performed=False`.
- **[v2_ops_integration/read_model_seam.py](../../../v2_ops_integration/read_model_seam.py):** Injectable `PortfolioReadModelProvider` Protocol + `GET /api/ops/read-model-seam` declaring all 8 System parity categories (`worklog`, `portfolio`, `machines`, `deployments`, `sentinel`, `budget_apis`, `mnemos`, `mcp`) for Iris (`RIALU-PORTFOLIO-001` / `v2_portfolio_read/`), explicitly noting the 14-entry `foxxe-mcp/fleet.toml@3e69120` vs 6-entry legacy `routers/mcp_status.py` reconciliation and zero placeholders counted as parity.
- **[v2_ops_integration/ux002_adapter.py](../../../v2_ops_integration/ux002_adapter.py):** 100% stateless compatibility projection serving exact byte-for-byte unmodified `ux/rialu-006-ops/{index.html,styles.css,app.js}` (SHA-256 verified on HTTP responses) over `OpsIntegrationComposition`, PLUS structured catalog `UX002_CONTRACT_DELTAS` (`TULIP-DELTA-D1`..`D10`, exposed at `GET /api/ops/ui-deltas`) owned by Tulip (`RIALU-006-UX-003`).
- **[v2_ops_integration/app.py](../../../v2_ops_integration/app.py):** Loopback-only (`127.0.0.1` / `localhost` / `::1`), port-safe HTTP server & CLI (default port `8782`, clean `EADDRINUSE` without touching listeners, forbidden env var checks, `SIGINT`/`SIGTERM` clean teardown of temp DB & fake sandbox). Serves canonical `/api/ops/*` AND exact UX-002 UI + compat routes from the single SQLite ledger.
- **[v2_ops_integration/vectors.py](../../../v2_ops_integration/vectors.py):** 9 deterministic cross-track Wave 12 conformance vectors exported to [conformance-vectors.json](conformance-vectors.json).

---

## 3. G2 — Qualification & Real Browser End-to-End Evidence (Tested Commit `c91824a0`)

### 3.1 Exercised Real Browser Flows (Playwright Headless Chromium `160.0.8195.19`)
All 10 required G2 end-to-end flows were exercised in real headless Chromium against live disposable `v2_ops_integration` servers with **zero JS console/page errors**, verifying UI state matches actual SQLite ledger receipts (`tests/w12_integration/test_browser_e2e.py`):

| # | Flow Exercised in Real Chromium | Verified Evidence |
| --- | --- | --- |
| 1 | **Decide (`accept_bounded`) + receipt match** | Opened `brf_rialu_w9_001` drawer, accepted bounded offline pass; attention count dropped `11 -> 10`; UI receipt UID matched SQLite `ops_preview_decision_events` row (`dec001_state='proposal'`, `authority_conferred=0`). |
| 2 | **A1 Reopen (append-only)** | Clicked `Reopen for review (new event)`; attention restored `10 -> 11`; SQLite recorded both immutable events (`accept_bounded`, `reopen`) with distinct receipt UIDs rendered in UI. |
| 3 | **Blocked/failed acceptance refusal (`403`)** | Opened `brf_aire_scale_001` (WITHHELD/failed gate); accept button absent (`#accept-blocked-notice` shown) AND direct browser `fetch('/review-intents', ...)` returned `403 denied` with `0` ledger rows written. |
| 4 | **Defer with revisit trigger** | Deferred `brf_rialu_r5_001` to `2027-01-08`; SQLite persisted `revisit_at='2027-01-08T00:00:00.000Z'` and UI status matched receipt. |
| 5 | **Follow-on queue protection & A3 atomic linkage** | Cancelled follow-on drawer -> brief stayed in `Needs action` (`0` work intents); resubmitted with `codex` + `wrk_poppy` -> atomic A3 decision + held `ops_preview_work_intents` receipt committed (`status='held'`, `authority_conferred=0`, `dispatch_performed=0`), UI receipt matched SQLite. (Fault-injected atomic rollback verified in `test_a1_a2_a3_and_atomic_rollback`.) |
| 6 | **Stage standalone work + machine/coder selection** | Verified `wrk_rose` disabled by policy in UI (and `403` on direct POST); staged `agy` + `wrk_poppy` + `read_only_review` held work intent persisted to SQLite. |
| 7 | **Simulated auth challenge -> verify -> expiry -> re-verify** | Exercised `wrk_poppy` / `agy` auth drawer through real `WorkerAuthStateMachine` persisted in SQLite `ops_integ_worker_auth` (`authority_conferred=0`); worker-local isolation (`wrk_poppy` expiry never touches `wrk_lily`) + Taisce `taisce://ref/poppy-claude-01` verified. |
| 8 | **Exact native resume, MCode refusal, fake event, handoff** | MCode (`ses_demo_mcode_001`) resume held (`binding_verified=False`); AGY (`ses_demo_cothu_001`) resumed on exact `demo-agy-cothu-001` -> triggered real `FakeBinaryExecutor` (`fake_agy_cli.py`) -> normalized NDJSON events (`session_init`, `turn_started`, `checkpoint_reached`, `turn_completed`) persisted in SQLite and rendered in UI (`child_cleanup_verified=True`, `scientific_verdict='not_assessed'`); cross-coder handoff (`codex` on `wrk_iris`) created new held session with lineage preserving original. |
| 9 | **No cross-scope data leakage (`restricted_contributor`)** | Switched scope via Settings -> `172 -> 171` projects, `11 -> 10` actions, zero `CANARY-RESTRICTED-OPS-PREVIEW-991` across DOM/Sessions/Export JSON, direct `/briefs/brf_canary_restricted_001` returned `403`. |
| 10 | **Stale CAS (`409`) + Real subprocess restart & idempotent retry** | Stale `expected_revision: 1` returned `409 conflict` with zero mutation. Real CLI subprocess (`v2_ops_integration.app`) mutated via Chromium -> clean `SIGINT` (exit `0`, empty `stderr`) -> relaunched with `--reuse-existing-db` -> Chromium reloaded durable receipt/history AND retrying exact `request_uid` + payload returned identical `deduplicated: true` receipt without duplicating rows. |

### 3.2 Full Test Suite Results (On Pinned Tested Commit `c91824a0`)

| Suite | Command | Passed | Failed | Notes |
| --- | --- | ---: | ---: | --- |
| **Full pytest suite (applicable)** | `pytest -v tests/ --ignore=tests/ux_006 --ignore=tests/ux_006_ops` | **809** | **0** | `730` W9 + `30` OPS-001 + `32` CODER-001 + `17` new W12 (`12` pre-existing warnings, `0` new) |
| **New `w12_integration` suite** | `pytest -v tests/w12_integration/` | **17** | **0** | `4` real Chromium E2E + `7` composition/contract/preservation/launcher + `6` frozen UX-002 delta probes |
| **33 neutral invariants** | `pytest -v tests/r3_compare/r3_common_invariants_suite.py` | **33** | **0** | Unchanged |
| **W5 defect probe** | `pytest -v tests/w5_integration/known_defect_probes_red.py` | **1** | **0** | Unchanged |
| **UX-002 API unittest** | `python -m unittest discover -s tests/ux_006_ops -p "test_preview_api.py" -v` | **8** | **0** | Unchanged |
| **Applicable Unique Passing Union** | | **851** | **0** | **100% green** |

#### Raw Unfiltered Collection & Host Diagnostics (Explicitly Reported — Not Hidden)
1. **Raw unfiltered `pytest -q tests/`:** Exits code **`2`** during collection (`ImportError: cannot import name 'HeadlessChromeOpsSession' from 'cdp_client'`). Cause: untouched `tests/ux_006/cdp_client.py` and `tests/ux_006_ops/cdp_client.py` share top-level module name `cdp_client` (authored as separate `unittest discover` suites on UX-001 and UX-002). Per brief boundary (`avoid editing ux/ or v2_coder_preview/`), `tests/ux_006*` were left 100% untouched and the collision is explicitly reported here for Tulip's `RIALU-006-UX-003` cleanup.
2. **Host browser binary note:** Untouched `tests/ux_006*/cdp_client.py` searches `PATH` for system `google-chrome`/`chromium` (absent on Poppy); Poppy's Playwright Chromium `160.0.8195.19` is exercised directly by `tests/w12_integration/test_browser_e2e.py`.

#### Separate Historical Frozen / Red Suites (Unedited — NOT Green)
| Separate Historical Suite | Command | Passed | Failed | Classification |
| --- | --- | ---: | ---: | --- |
| **Frozen Iris R3 cross-test** | `pytest -v tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py` | **21** | **1** | Documented count-only mismatch; untouched |
| **W3 red defect probes** | `pytest -v tests/w3_integration/known_defect_probes_red.py` | **1** | **2** | Intentionally unresolved historical authority probes |
| **R2 authority review red findings** | `pytest -v tests/r2_review/red_findings_r2_review.py` | **0** | **20** | Historical authority lane (R5 not merged here) |
| **COST prep desired invariants** | `pytest -v tests/cost_prep/desired_invariants_red.py` | **0** | **11** | Historical COST lane |

- **Total unique executed nodeids recorded in [test-manifest.txt](test-manifest.txt):** **`907`**.

### 3.3 Preservation & Boundary Invariants
- v1 active schema (`init_db()`): **`23`** tables (`V1_ACTIVE_TABLES` exact match) — **PASS**
- Opt-in v2 schema (`apply_v2_migrations()`): **`51`** tables + all **`6`** pinned migration checksums (`v1_baseline_029`, `v2_001`..`v2_005`) exact match — **PASS**
- v1 FastAPI HTTP / WS / MCP surface: **`87`** HTTP paths, **`5`** WS routes, **`7`** MCP tools, **`0`** `v2_ops_integration` mounts — **PASS**
- AST import isolation across `v2_ops_integration/*.py`: **`0`** imports of `main`, `db`, `poller`, `mcp_server`, `ws_hub`, `routers`, `tools`, `preview_api`, `subprocess`, `pty` — **PASS**

---

## 4. Port-Safe Loopback Launcher & SSH Tunnel

```bash
cd /home/Projects/rialu-wt-w12-integration-001
env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB \
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
  /tmp/rialu-w12-integration-001-venv/bin/python -W error::RuntimeWarning \
  -m v2_ops_integration.app --host 127.0.0.1 --port 8782
```
- **Local URL on Poppy:** `http://127.0.0.1:8782/` (UX-002 UI over real OPS SQLite ledger) and `http://127.0.0.1:8782/api/ops/health` (canonical OPS `ops-preview/0.1` API). Use `--port 8783` if `8782` is occupied, or `--port 0` for an OS-assigned loopback port.
- **SSH tunnel from owner workstation:**
  ```bash
  ssh -N -L 8782:127.0.0.1:8782 <user>@poppy
  ```
- **Stop procedure:** `Ctrl+C` (`SIGINT` / `SIGTERM`) exits `0` and automatically removes the disposable temp SQLite DB and fake-executor sandbox directory.

---

## 5. Limitations, Rollback & Owner Review

- **Offline Synthetic Candidate Only:** All data is synthetic (`172` projects, Firstlight floral fixture workers, allowlisted sandbox fake coder scripts). Real provider CLIs, OAuth/Taisce live custody, live Rialú/Git connections, Timire dispatch, and real owner authority (`RIALU-000-R5` / `RIALU-008`) remain **HELD / NOT_RUN**.
- **Rollback:** Purely additive across `v2_ops_integration/`, `tests/w12_integration/`, `reports/v2/RIALU-W12-INTEGRATION-001/`, the 14-line `taisce://ref/...` interop fix in `v2_ops_preview/backend.py`, and `briefs/RIALU-W12-INTEGRATION-001.md` status. Zero v1/v2 schema, startup, or sibling worktree changes.
- **Next Steps Pending Owner Review:** See [cross-track-matrix.md](cross-track-matrix.md) for the full cross-track reconciliation matrix (Tulip `RIALU-006-UX-003`, Iris `RIALU-PORTFOLIO-001`, Lily `RIALU-CODER-002`) and gated live pilot prerequisites.
