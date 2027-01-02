# RIALU-W13-INTEGRATION-001 — Preliminary Unified Command Console & System Integration Report (G0–G3; G4 HELD)

**Date (UTC):** 2027-01-02  
**Preliminary Engineering Verdict:** `PASS_PRELIMINARY_INTEGRATION_WITH_KNOWN_SECURITY_BLOCKERS` *(G0–G3 preliminary integration ONLY — **NOT** final safety clearance, **NOT** owner acceptance, **NOT** G4 complete, **NOT** live data/authority/dispatch/migration/production release/`main` merge)*  
**G4 Final Integration Gate:** **`HELD`** *(pending owner assessment and release of remote-verified corrected Poppy `RIALU-OPS-002` and Iris `RIALU-CODER-003` tips, sequential merge, full rerun, and independent non-author verification)*  
**Owner Review:** `PENDING`  
**Brief:** [briefs/RIALU-W13-INTEGRATION-001.md](../../../briefs/RIALU-W13-INTEGRATION-001.md) (`Status: g0-g3-preliminary-done (G4 HELD)`)  
**Authority:** [docs/v2/wave13-execution.md](../../../docs/v2/wave13-execution.md)  
**Host:** `tulip` (CPU-only Linux `7.0.0-43-generic` x86_64, 24 vCPUs, 52 GiB available RAM, 2.6 TiB free disk, port `8783` free at preflight)  
**Runtime:** Python `3.12.3`, pytest `9.2.0`, Google Chrome `156.0.8078.47` (`/tmp/venv-rialu-w4-integration-001/bin/python`)  
**Execution Environment:** `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1` with `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB`, `RIALU_OPS_PREVIEW_DB`, `RIALU_002_DB` unset  
**Execution Branch:** `integration/rialu-w13-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w13-integration-001` *(all 11 sibling worktrees verified clean with `0` dirty files before and after execution)*  
**Exact Preliminary Tested Commit:** `61deba1de313be42e643c95699be6a428bbc6cac`  
**Exact Preliminary Tested Tree:** `a7abd2016511cb24f252a968b0a5992512dc7d07` *(zero post-test source drift; final commit adds `reports/v2/RIALU-W13-INTEGRATION-001/*` and `briefs/RIALU-W13-INTEGRATION-001.md` status only)*  
**Companion Artifacts:** [cross-track-matrix.md](cross-track-matrix.md) · [summary.json](summary.json) · [test-manifest.txt](test-manifest.txt) · [owner-walkthrough.md](owner-walkthrough.md) · [screenshots/](screenshots/) (20 real Chrome captures)

---

## 1. G0 — Pin Verification, Clean `--no-ff` Merges & Ownership Preservation

All pinned Wave 12/13 inputs were verified prior to merging. Zero post-test source drift existed between any input's tested commit and report tip (reports/brief status only). All three `--no-ff` merges completed with **0 conflicts**. The 5 immutable CODER-002 review probe files (`tests/w12_coder_review/*`) were imported by exact pinned blob from `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac` (zero branch cross-merge).

| Step / Pinned Input | Report Commit | Tested Commit (Verified Tree) | W13 Merge Commit (`--no-ff`) | Conflicts |
| --- | --- | --- | --- | ---: |
| **Wave 13 Registration** | `74d5801c18d4e26fc3887a842ba79a1f10c47692` | *(spec base `d5ff570a...`)* | *(worktree base)* | — |
| **M1 — W12 Composition** | `1be7cec24ee45deec966194b55c534f53c6d5fe5` | `c91824a0d9dcbfb7068138a1f86953a855c4daed` (`15ad8e15...`) | `151695f67fb25c50d78ce6595e208cbf36935091` | **0** |
| **M2 — UX-003 Candidate** | `25bfc1ca37d602f1c38b4e40c12ce5990debf092` | `42785e1f239f8927d78870563ccf3a96ab7f20a0` (`50cf4d7f...`) | `8c40690122da26c88e4926eccd17df7be54059f8` | **0** |
| **M3 — PORTFOLIO-001 Adapters** | `d972a6e424e11ef54d843c31b67c12c4890881f5` | `dc980432f9098858b0b0f09c9a2d2594a300f275` (`7b9f0d48...`) | `ecc1e57b01f3a5944b5817a483f70b9435698e0b` | **0** |
| **CODER-002 Frozen Blobs** | `b38269d6db4571f0b457f7196728d1ef5c0fd8d1` | `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac` (`c0692a1d...`) | *(exact blob import only — NOT merged)* | **0** |

### Strict Parallel Ownership Integrity (Zero Drift Verified)
- **Poppy-owned paths (`v2_ops_preview/`, existing `v2_ops_integration/`):** **`0` bytes modified**.
- **Iris-owned paths (`v2_coder_preview/`, `v2_portfolio_read/`):** **`0` bytes modified**.
- **v1 production runtime (`main.py`, `db.py`, `poller.py`, `routers/`, `static/`, `auth.py`, `cf_access.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`):** **`0` bytes modified** (`23` v1 tables, `51` opt-in v2 tables, `6` pinned migration checksums, `87` HTTP paths, `5` WS routes, `0` v2/W13 mounts).
- **Preserved parent evidence & UX-001 (`ux/rialu-006/`, `reports/v2/RIALU-006-UX-003/`, `reports/v2/RIALU-W12-INTEGRATION-001/`, `reports/v2/RIALU-PORTFOLIO-001/`):** **`0` bytes modified**.
- **No concurrent merge** of Poppy's `dev/v2.0-rialu-ops-002` or Iris's `research/rialu-coder-003`.

---

## 2. G1 — Single Application, Single Canonical Ledger (`v2_w13_integration/` + `ux/rialu-006-ops/`)

All new Tulip-owned wiring lives strictly inside `v2_w13_integration/` and presentation assets `ux/rialu-006-ops/{app.js,system_views.js}`:

- **[v2_w13_integration/read_provider_shim.py](../../../v2_w13_integration/read_provider_shim.py):** Implements `v2_ops_integration.read_model_seam.PortfolioReadModelProvider` over Iris's actual `v2_portfolio_read.PortfolioReadService.from_disposable_sqlite(...)` (`mode=ro` + `PRAGMA query_only = ON`). Exposes all 8 System categories directly from `PortfolioReadService` (composing live worker auth + `CoderAdapterPlanner` from `OpsIntegrationComposition` on Machines) with explicit `read_only=true`, `live_data_connected=false`, `unknown` != `0` honesty, and explicit `HELD` receipts (`authority_conferred=0`, `writes_performed=0`) for write/live controls.
- **[v2_w13_integration/app.py](../../../v2_w13_integration/app.py):** Single loopback-only (`127.0.0.1` / `localhost` / `::1`) application and CLI launcher on unique safe default port **`8783`** (`W13PortInUseError` fails clearly on `EADDRINUSE` without touching existing listeners or silently switching ports). Composes Poppy's `OpsIntegrationComposition` (ONE disposable SQLite ledger + real `v2_coder_preview` planner/auth/`FakeBinaryExecutor`) with `IrisPortfolioReadModelProvider` and serves UX-003 Command console (default) + 8-category System UI with **ZERO** import of `ux/rialu-006-ops/{preview_api,serve,fixtures_data,system_fixtures}.py`.
- **[ux/rialu-006-ops/app.js](../../../ux/rialu-006-ops/app.js):** Rewired as a direct canonical `/api/ops/*` client closing **`TULIP-DELTA-D1`..`D10`** directly against the W12 SQLite ledger: A1 append-only `reopen`, A2 strict `sessions` vs `simulated_sessions` (`simulated_mixed_into_real: false`), A3 atomic `follow_on` via `POST /api/ops/review-intents`, strict ISO-8601 UTC `revisit_at` normalization, `403`/`400`/`409` handling, `X-Preview-Scope` structured scope transport, incoming chat handoffs, visible launch/resume/sign-in holds, Firstlight floral glyphs (`🌼 🪻 🌹 🌋 🪷 🌺 🌷`), coder & machine choice (Rose disabled by policy), exact-ID resume, MCode headless native resume held, and real `FakeBinaryExecutor` turn simulation.
- **[ux/rialu-006-ops/system_views.js](../../../ux/rialu-006-ops/system_views.js):** Rewired as a direct `/api/system/*` client over Iris's `PortfolioReadService` across all **8 System categories** (`Work log`, `Projects`, `Machines`, `Deployments`, `Sentinel`, `Budget & APIs`, `Mnemos`, `MCP`), preserving all 5 persistent palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`), Firstlight icons, Fónamh non-coupling boundary, and zero external CDN assets. Adopts Iris's exact evidence-based MCP model: **14 logical servers** (`foxxe-mcp/fleet.toml@3e69120`), **15 evidenced deployments** (13 Fly + 1 local Timire systemd mesh `unprobeable_from_cloud` + 1 separated Ainm Sprite trial `dep_sprite_ainm-trial`), **6 legacy static entries**, **8 missing from legacy**, `ainm-ay` evidenced trial alias vs `ainm3` explicitly flagged `unevidenced` and NEVER conflated as a deployment, and **`0` live network probes**.

### Explicit Fixture Count Classification (No Fake Live Records)
- **W12 OPS Ledger Synthetic Scale Model (`/api/ops/*`):** `172` synthetic projects (`171` restricted scope), `11` unresolved brief actions (`10` restricted scope).
- **Iris `PortfolioReadService` System Census Fixture (`/api/system/*`):** `8` synthetic projects (`7` active, `1` archived; `7` with `started_at`, `1` unknown `started_at` — never conflated with registration `created_at`).
- **Live Imported Projects / Live Probes:** **`0`** (`live_data_connected: false`, `no_fake_live_records: true`).

---

## 3. G2 — Pytest Collision Resolution, Full Qualification & Real Browser Evidence

### 3.1 `cdp_client` Collision Resolved (Raw Unfiltered `pytest` 100% Green)
- Isolated `tests/ux_006/` and `tests/ux_006_ops/` as explicit packages (`__init__.py`) with isolated `importlib` module loading (`ux_rialu_006_serve`, `ux_rialu_006_ops_serve`) and `sys.modules` hygiene so neither suite collides on `cdp_client`, `serve`, or `preview_api`.
- Updated `tests/ux_006_ops/cdp_client.py`, `tests/ux_006_ops/test_ops_e2e.py`, and `tests/w12_integration/test_browser_e2e.py` to drive real headless Google Chrome `156.0.8078.47` directly against the unified `v2_w13_integration` server (and real subprocess `python -m v2_w13_integration.app` for restart durability) with zero external Playwright dependency and zero weakened assertions.
- Fixed an 80ms < 120ms CSS transition timing race in `tests/ux_006/test_ux_prototype.py::test_02` (`time.sleep(0.08)` -> `0.20`) without touching `ux/rialu-006/` or weakening any `>= 7:1` WCAG AAA contrast assertion.

### 3.2 Exact Test Results on Pinned Tested Commit `61deba1de313be42e643c95699be6a428bbc6cac`

| Suite | Exact Command | Passed | Failed | Skipped | Errors | Notes |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **Raw Unfiltered Pytest (`tests/`)** | `pytest -v tests/` | **873** | **0** | **0** | **0** | **ZERO `--ignore` flags**, ZERO collection errors (`12` pre-existing warnings, `0` new; `96.00s`) |
| **Independent OPS Ledger Green** | `pytest -v tests/w12_coder_review/ops_ledger_green_verification.py` | **4** | **0** | **0** | **0** | Frozen blob `6407e41a...` |
| **Neutral R3 Invariants** | `pytest -v tests/r3_compare/r3_common_invariants_suite.py` | **33** | **0** | **0** | **0** | Unchanged |
| **W5 Defect Probe** | `pytest -v tests/w5_integration/known_defect_probes_red.py` | **1** | **0** | **0** | **0** | Unchanged |
| **Applicable Unique Passing Union** | | **911** | **0** | **0** | **0** | **100% green** |
| **Standalone UX-001 Unittest** | `python3 -m unittest discover -s tests/ux_006 -v` | **13** | **0** | **0** | **0** | Verified independently (`30.28s`) |
| **Standalone UX-003/W13 Unittest** | `python3 -m unittest discover -s tests/ux_006_ops -v` | **15** | **0** | **0** | **0** | Verified independently (`15.02s`) |

#### G3 Explicit 24 Frozen Independent CODER-002 Security Probes (Preserved RED — Blockers for G4)

| Frozen Review Suite (Pinned Blob SHA) | Exact Command | Passed | Failed | Owning Track / Dependency |
| --- | --- | ---: | ---: | --- |
| **17 Frozen CODER Probes** (`e5ab05a9...`) | `pytest -v tests/w12_coder_review/red_findings_coder_review.py` | **0** | **17** | **Iris (`RIALU-CODER-003`)** — `CODER-REV-01..07` in `v2_coder_preview/` |
| **7 Frozen OPS + Cross-Track Probes** (`46c1516d...`) | `pytest -v tests/w12_coder_review/red_findings_ops_review.py` | **0** | **7** | **Poppy (`RIALU-OPS-002`)** — `OPS-REV-01..04` in `v2_ops_preview/` (+ Iris `CODER-REV-06` interop) |

#### Separate Historical Frozen / Intentional-Red Suites (Preserved Unchanged)

| Historical Suite | Exact Command | Passed | Failed | Classification |
| --- | --- | ---: | ---: | --- |
| **Frozen Iris R3 Backfill** | `pytest -v tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py` | **21** | **1** | Documented historical count-only mismatch |
| **W3 Red Defect Probes** | `pytest -v tests/w3_integration/known_defect_probes_red.py` | **1** | **2** | Intentionally unresolved historical authority probes |
| **R2 Authority Review Red Findings** | `pytest -v tests/r2_review/red_findings_r2_review.py` | **0** | **20** | Historical authority lane (R5 not merged) |
| **COST Prep Desired Invariants** | `pytest -v tests/cost_prep/desired_invariants_red.py` | **0** | **11** | Historical COST lane (HELD) |

- **Total unique executed nodeids recorded in [test-manifest.txt](test-manifest.txt):** **`991`**.

### 3.3 Real Browser Trial & 20 Visually Verified Screenshots
All browser qualification flows ran in real headless Google Chrome `156.0.8078.47` with **zero JS console/page errors**, verifying Command console action queue, Aire programme/project filtering, accept/reopen/defer/blocked-403/atomic-A3-follow-on with SQLite receipt matching, standalone start work, simulated auth challenge/verify/expire/re-verify, MCode resume hold, AGY exact-ID resume + real `FakeBinaryExecutor` NDJSON events + cross-coder handoff, restricted-scope zero canary leakage, real OS subprocess restart durability + idempotent retry, all 8 System categories backed by Iris's `PortfolioReadService`, computed WCAG `>= 7:1` AAA contrast across all 5 palettes (+ System OS light/dark), 200% zoom, 320px narrow reflow across both modes, and global `/` / Tab / Escape keyboard navigation. All **20 screenshots** in [screenshots/](screenshots/) were visually inspected.

---

## 4. Known Blockers & Requested Upstream Seam Patches (G4 HELD)

1. **24 Frozen CODER-002 Security Blockers (24/24 RED — Expected on Immutable W12 Base):** See [cross-track-matrix.md](cross-track-matrix.md) for the complete 24-probe breakdown and exact ownership across Iris (`RIALU-CODER-003`, 17 probes) and Poppy (`RIALU-OPS-002`, 7 probes). No corrective edits were made to `v2_ops_preview/`, `v2_ops_integration/`, or `v2_coder_preview/` in Tulip's lane, and no failing probe was suppressed.
2. **Requested Seam Patch for Poppy (`v2_ops_integration/composition.py:389`):** `OpsIntegrationComposition.get_health()` currently accesses `self.coder_bridge.registry.manifest_sha256`, which raises `AttributeError` against pinned `v2_coder_preview.CoderManifestRegistry`. `v2_w13_integration/app.py` works around this cleanly in `_build_w13_health()` without modifying Poppy's file; Poppy should reconcile `get_health()` during `RIALU-OPS-002` / G4.
3. **Human Accessibility / Assistive Technology & Owner Trial Pending:** Automated contrast, keyboard, landmark, zoom, and reflow checks passed; manual screen-reader (Orca/NVDA/VoiceOver), cross-browser Safari/Firefox, and owner usability trial ([owner-walkthrough.md](owner-walkthrough.md)) remain pending.
4. **Stop at G4:** G4 final integration is **HELD** pending owner disposition and release of remote-verified corrected `RIALU-OPS-002` and `RIALU-CODER-003` tips for sequential merge, full rerun, and independent non-author review. All live gates (`RIALU-000-R5`, `TIMIRE-SEC-001 G1`, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, `COST-001 G1–G6`, live connections, migration, deployment, `main` merge) remain **HELD**.
