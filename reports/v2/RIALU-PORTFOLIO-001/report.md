# RIALU-PORTFOLIO-001 — Source-Aware Portfolio & System Read Models Report

**Brief:** [briefs/RIALU-PORTFOLIO-001.md](../../../briefs/RIALU-PORTFOLIO-001.md)  
**Wave Plan:** [docs/v2/wave12-execution.md](../../../docs/v2/wave12-execution.md)  
**Date:** 2027-01-02  
**Host:** Iris (CPU-only: `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`, `RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB` unset)  
**Execution Branch:** `dev/v2.0-rialu-portfolio-001`  
**Worktree:** `/home/Projects/rialu-wt-portfolio-001`  
**Registration Base Commit:** `a16c8267f136d8531f6ec63bb149ac4e01a37402`  
**Exact Tested Commit:** `dc980432f9098858b0b0f09c9a2d2594a300f275`  
**Exact Tested Tree:** `7b9f0d4804142bef0225d380eb8f0c4c7bd47ead` *(zero post-test source drift; this report commit adds `reports/v2/RIALU-PORTFOLIO-001/` only)*  
**Engineering Verdict:** **`PASS_ENGINEERING_BOUNDED`** *(offline synthetic/disposable fixture qualification only)*  
**Owner Review Status:** **`PENDING`**  
**Live Fleet / Production Connection Status:** **`NOT_CONNECTED`** *(no live DB, no live API/MCP probes, no credentials, no claim that fleet data is live or that all 165 actual projects were imported)*

---

## 1. Gate-by-Gate Verdicts (G0–G3)

| Gate | Verdict | Summary of Verified Evidence |
| --- | --- | --- |
| **G0 — Evidence & Contract** | **PASS** | Pinned and read-only inspected Wave 12 registration (`a16c8267`), Rialú `main` (`8ca353fc`), W9 (`434be95f`), OPS-001 (`db732d0c`), UX-002 (`127d8d2f`), accepted `RIALU-AUDIT-001`, Foxxe-MCP `fleet.toml` at `3e6912074d9519ff23e57801714e8de8b5129e34`, Firstlight `flowers` at `a9a894f71edb7106581f4c74410fa154482c9919`, and Ainm `docs/briefs/0002-findings.md` (evidencing `ainm-ay` Sprite trial). Zero cross-merges, zero live probes, zero sibling edits. Delivered complete System parity & source-adapter crosswalk in [system-parity-crosswalk.md](system-parity-crosswalk.md). |
| **G1 — Read Adapter Layer (`v2_portfolio_read/`)** | **PASS** | Implemented pure-stdlib, read-only, disposable fixture-backed adapters (`contracts.py`, `fixtures.py`, `source_adapters.py`, `portfolio_read.py`, `system_read.py`, `service.py`, `conformance.py`). Mirrors the exact 23-table v1 SQLite schema (`mode=ro` + `PRAGMA query_only = ON`) without migrating or editing `db.py`/`routers/`. Strictly distinguishes brief `source_state`, worker `execution_observation` (stale/absent -> `unknown`), immutable scientific `verdict`, separate `owner_disposition`, primary vs execution host, `attention_count` vs register `project_count`, and archived/retired research (`historical_inactive`, never `running`). Covers all 8 v1 System tabs + scoped JSON/CSV historical exports + IDOR 403 fail-closed enforcement + secret/path hygiene. |
| **G2 — MCP Reconciliation (`v2_portfolio_read/mcp_reconciler.py`)** | **PASS** | Parsed Foxxe-MCP 14-entry `fleet.toml` via stdlib `tomllib` and reconciled against Rialú v1's 6-entry static `MCP_SERVERS` list (`routers/mcp_status.py`) with zero live probes and zero edits to `foxxe-mcp` or v1 routers. Separated `server_id` (14), `deployment_id` (15 including evidenced `ainm-trial` Sprite), and `client_alias` (`ainm`, `ainm-ay` evidenced; `ainm3` explicitly flagged `unevidenced`, never counted as a 3rd deployment). Separated local Timire systemd mesh (`app=""`, `unprobeable_from_cloud`) from 13 Fly apps; never inferred health from registration; separated liveness `/health` from authenticated MCP tool probes (encoding the Ainm 2026-09-04 421 incident). Emitted proposed changes only plus missing live permissions and minimal later scopes. See [mcp-reconciliation.md](mcp-reconciliation.md). |
| **G3 — Qualification (`tests/portfolio_read/`)** | **PASS** | Added 23 deterministic synthetic tests across 4 files under `tests/portfolio_read/` achieving **95% statement coverage** across `v2_portfolio_read/` (1,337 statements). Full unfiltered pytest suite on exact tested commit `dc980432`: **500 passed, 0 failed, 12 warnings** (477 baseline + 23 new). Verified physical SQLite `query_only` write rejection, zero-socket/zero-subprocess sentinel, scope/IDOR isolation, canary non-leakage, `unknown`/`stale` != `0`, CSV formula sanitization, secret/path blocking, and deterministic conformance vectors + redacted sample receipt for Poppy & Tulip. |

---

## 2. Pinned Evidence Sources (Read-Only Inspection)

| Source | Exact Pinned Commit | Inspection Method | Modified? |
| --- | --- | --- | --- |
| Rialú Wave 12 Registration | `a16c8267f136d8531f6ec63bb149ac4e01a37402` | Worktree base (`dev/v2.0-rialu-portfolio-001`) | Base commit |
| Rialú `main` (v1 baseline) | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | Local worktree read-only (`db.py`, 19 routers, `static/index.html`) | No |
| Rialú W9 Integration Tip | `434be95f833526407f2ec0fe7a8ddd10cf254e94` | `git show` read-only (no cross-merge) | No |
| Rialú OPS-001 Report Tip | `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64` | `git show` read-only (no cross-merge) | No |
| Rialú UX-002 Report Tip | `127d8d2f3a437e6dd365f307198517a5dd1ea76a` | `git show` read-only (no cross-merge) | No |
| Foxxe-MCP `fleet.toml` | `3e6912074d9519ff23e57801714e8de8b5129e34` | Temporary read-only shallow clone in `/tmp` (deleted after read); `/home/Projects/foxxe-mcp` untouched | No |
| Firstlight `flowers` | `a9a894f71edb7106581f4c74410fa154482c9919` | `git -C /home/Projects/firstlight show` read-only | No |
| Ainm Brief 0002 Findings | `3b3c18c` (`/home/Projects/ainm`) | Read-only file inspection of `docs/briefs/0002-findings.md` | No |

---

## 3. Qualification Test Accounting (Exact Tested Commit `dc980432`)

- **Command (scoped coverage):**
  ```bash
  env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
    /tmp/rialu-001-r2-venv/bin/python -m pytest tests/portfolio_read/ --cov=v2_portfolio_read --cov-report=term-missing -q
  ```
  - **Result:** `23 passed in 1.47s` — **95% coverage** (`1,337` statements, `62` missed; `100%` on `service.py` and `__init__.py`, `97%` on `system_read.py`, `96%` on `mcp_reconciler.py`, `fixtures.py`, `conformance.py`, `93%` on `contracts.py`, `portfolio_read.py`, `source_adapters.py`).
- **Command (full unfiltered suite on `dc980432`):**
  ```bash
  env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
    /tmp/rialu-001-r2-venv/bin/python -m pytest tests/ -q
  ```
  - **Result:** `500 passed, 12 warnings in 16.91s` (`477` baseline tests preserved intact + `23` new tests in `tests/portfolio_read/`, `0` failures, `0` skipped, `0` collection errors).
  - **Warnings (pre-existing baseline only, unchanged):** 1 Starlette/httpx deprecation, 6 `foxxe-mcp` `validate_token_resource` deprecations (documented in `AUDIT-001` `REM-05`), 5 `os.fork()` multi-threaded warnings in `test_pty_terminal.py`. Zero warnings emitted by `v2_portfolio_read/`.

---

## 4. Deliverable Index (`reports/v2/RIALU-PORTFOLIO-001/`)

| Artifact | Purpose |
| --- | --- |
| [report.md](report.md) | Executive summary, gate verdicts, pinned refs, test accounting, epistemic boundaries |
| [system-parity-crosswalk.md](system-parity-crosswalk.md) | Complete route/table/poller/MCP/tab System parity crosswalk and adapter source table |
| [mcp-reconciliation.md](mcp-reconciliation.md) | Full 14-vs-6 Foxxe-MCP manifest reconciliation, Ainm alias/deployment analysis, proposed changes |
| [live-connection-checklist.md](live-connection-checklist.md) | Live read-only connection qualification checklist, missing permissions, minimal approved scopes |
| [conformance-vectors.json](conformance-vectors.json) | 16 deterministic HTTP-equivalent request/response conformance vectors for Poppy & Tulip |
| [redacted-sample-receipt.json](redacted-sample-receipt.json) | Deterministic redacted sample read receipt (`assistant` scope, zero secrets, zero writes) |
| [summary.json](summary.json) | Machine-readable gate verdicts, pinned SHAs, test counts, and reconciliation totals |
| [test-manifest.txt](test-manifest.txt) | Exact list of all 23 collected test node IDs in `tests/portfolio_read/` |

---

## 5. Epistemic Boundaries & Owner Decisions Required

1. **Synthetic/disposable fixtures only:** All read models were qualified against anonymized synthetic fixtures and a disposable 23-table SQLite fixture database. **No claim is made that fleet data is live, that production `/data/rialu.db` was read, or that all 165 actual portfolio projects were imported.**
2. **Zero external side effects:** No live HTTP/MCP health probes, no credential access, no Taisce queries, no database migrations, and zero edits to v1 routers, `db.py`, `main.py`, `foxxe-mcp`, `firstlight`, `ainm`, or sibling worktrees.
3. **Owner review & next integration step:**
   - Poppy (`RIALU-W12-INTEGRATION-001`) can consume `PortfolioReadService` and [conformance-vectors.json](conformance-vectors.json) during the bounded post-track reconciliation pass without merging branches concurrently.
   - Tulip (`RIALU-006-UX-003`) can consume the `system-read/0.1` and `mcp-reconcile/0.1` vector shapes directly for all 8 System tabs and manifest-driven MCP inventory.
   - Any future live read-only connection remains **HELD** pending explicit owner approval against [live-connection-checklist.md](live-connection-checklist.md).
