# RIALU-OPS-001 — Evidence Reconciliation & Durable Non-Authoritative Operations Seam Report

**Date (UTC):** 2027-01-01  
**Verdict:** `PASS_ENGINEERING_BOUNDED` *(offline synthetic disposable preview only; owner review `PENDING`; NO real authority conferred, NO live dispatch, NO schema migration, NO production/commercial release, NO `main` merge)*  
**Brief:** [briefs/RIALU-OPS-001.md](../../../briefs/RIALU-OPS-001.md) (`Status: done`)  
**Authority:** [docs/v2/owner-disposition-wave10-2027-01-01.md](../../../docs/v2/owner-disposition-wave10-2027-01-01.md); [docs/v2/wave11-execution.md](../../../docs/v2/wave11-execution.md); [docs/v2/wave11-operations-contract.md](../../../docs/v2/wave11-operations-contract.md)  
**Host:** `poppy` (CPU-only Linux x86_64, `2.4T` available disk)  
**Runtime:** Python `3.12.3`, SQLite `3.45.1`, pytest `9.2.0` (`/tmp/rialu-w5-integration-001-venv/bin/python`)  
**Execution Environment:** `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1` with `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB`, `RIALU_OPS_PREVIEW_DB` unset  
**Execution Branch:** `dev/v2.0-rialu-ops-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-ops-001` *(all 12 pre-existing worktrees verified clean with `0` dirty files)*  
**Registration Commit:** `5419be9935489b9d909f0fa07cc7dc511cc60ac0`  
**Bounded W9 Reference Merge (`--no-ff`):** `9639c41424f9a11221e8bc4df7d172a0ff28bd80` (tree `48730955c10e360adf258ba127ab04a1f6a405b8`, `0` conflicts)  
**Exact Tested Commit:** `0c56f1f249a8ca244703229201eb8c8c1a2ab529` (tree `fb78f5517d8342d9f8cb64d3efbb85819e0eaa65`)  
**Companion Artifacts:** [summary.json](summary.json) · [test-manifest.txt](test-manifest.txt) · [contract-conformance-matrix.md](contract-conformance-matrix.md) · [conformance-vectors.json](conformance-vectors.json)

---

## 1. G0 — Preflight, Pinned Inputs, Baseline Reproduction & Seam Mapping

### 1.1 Exact Pinned Input Verification
| Pinned Input | Commit SHA | Verified Tree / Note | Source Drift |
| --- | --- | --- | --- |
| **Wave 11 Registration** | `5419be9935489b9d909f0fa07cc7dc511cc60ac0` | Parent `6c25ffe8a7b2952a6db50dd522d47a268be8f05c` | Exact match |
| **Pinned W9 Report Tip** | `434be95f833526407f2ec0fe7a8ddd10cf254e94` | Merged `--no-ff` into `dev/v2.0-rialu-ops-001` at `9639c414` (`0` conflicts) | None (`briefs/RIALU-W9-INTEGRATION-001.md` + `reports/v2/RIALU-W9-INTEGRATION-001/*` only vs tested commit) |
| **Pinned W9 Tested Commit** | `c39bd418765a274297e791a80ddbb9e7cb4a64e1` | Tree `1832a4e6765308c3ea685d64dc868a56e70c6d68` | Zero post-test source drift verified |

No UX (`RIALU-006-UX-*`) or authority (`RIALU-000-R5`) branch was merged.

### 1.2 Pre-G1 Baseline Test Reproduction (on W9 Merge `9639c414`)
- Raw unfiltered `pytest -q tests/`: **`730 passed, 0 failed`** (`12` pre-existing warnings)
- 33 neutral invariants (`tests/r3_compare/r3_common_invariants_suite.py`): **`33 passed`**
- W5 defect probe (`tests/w5_integration/known_defect_probes_red.py`): **`1 passed`**
- Historical frozen Iris cross-test (`tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py`): **`21 passed, 1 failed`** *(documented count-only mismatch; untouched)*
- Separate historical red suites (explicitly NOT normalized):
  - `tests/w3_integration/known_defect_probes_red.py`: **`1 passed, 2 failed`**
  - `tests/r2_review/red_findings_r2_review.py`: **`0 passed, 20 failed`**
  - `tests/cost_prep/desired_invariants_red.py`: **`0 passed, 11 failed`**

### 1.3 Existing Seam Mapping (Read-Only Reference — Zero Schema or Authority Reinterpretation)
- **`v2_workspace` public read/proposal seams:** Lazy PEP 562 package exports (`v2_workspace/__init__.py`); standalone loopback HTTP server (`v2_workspace/app.py`) exposing `/api/workspace/overview`, `/ideas`, `/research`, `/export/<uid>`, `/operations`, `/machines` plus non-privileged proposal/P04a writes (`WorkspaceBackend`), with `WorkspacePortInUseError` and disposable DB lifecycle cleanup.
- **`v2_records` IDs, events, corrections & outbox:** Time-sortable opaque UIDs (`v2_records/ids.py`: `ENTITY_PREFIXES`, `new_uid`, `canonical_json`, `payload_sha256`, half-open temporal alias resolution); append-only `v2_events` (`record_event` deduplicating exact `(producer, source_event_id)` replays and rejecting conflicting payloads with `IdempotencyConflictError`); append-only `v2_corrections` (`record_correction`); transactional secret-hygiene outbox (`v2_records/outbox.py`: `assert_secret_hygiene`, `enqueue_outbox_event`).
- **DEC-001 proposal-only boundary:** `v2_records/decision_seam.py` & `v2_records/authority.py` default to `DEFAULT_INERT_AUTHORITY` (fail-closed) denying all `approved`/`revoked` writes; `v2_ideas/decisions.py` writes strictly `state='proposal'`, keeping owner disposition explicitly `pending_private_owner_approval` with zero infrastructure table mutations.

---

## 2. G1 — Disposable Preview Seam (`v2_ops_preview/`)

All authored implementation files reside strictly inside `v2_ops_preview/` (pure Python stdlib, zero production side-effect imports, zero v1 mounts, zero schema migration):

- [`v2_ops_preview/__init__.py`](../../../v2_ops_preview/__init__.py): PEP 562 lazy exports preventing premature `runpy` import warnings.
- [`v2_ops_preview/contracts.py`](../../../v2_ops_preview/contracts.py): Shared `ops-preview/0.1` contract constants, Firstlight canonical floral worker registry (`Daisy 🌼`, `Iris 🪻`, `Rose 🌹`, `Lava 🌋`, `Lily 🪷`, `Poppy 🌺`, `Tulip 🌷`), server-side `PreviewScope`, recursive secret-hygiene enforcement (`assert_no_secrets`), strict UTC parsing, and `OpsPreviewPortInUseError`.
- [`v2_ops_preview/adapter_seam.py`](../../../v2_ops_preview/adapter_seam.py): Normalized fake-executor manifests for `agy`, `codex`, `claude`, `mcode`, safe `argv` list staging (`stage_safe_argv`, rejecting shell concatenation and unsafe bypass flags), fake executor state machine, `FakeExecutorAdapter` external-execution sentinel methods (all unconditionally raising `OpsPreviewExternalExecutionForbiddenError`), and `WorkspaceReadModelBridge` exposing W9 `P04a`, `ideas`, `research`, and `export` read models strictly from synthetic fixtures.
- [`v2_ops_preview/fixtures.py`](../../../v2_ops_preview/fixtures.py): Serializable synthetic fixture bundle containing **172 synthetic projects** (`>= 165`), the Aire family (`Aire`, `ASM Core`, `Aire-Python`, `Aire Studio`, `Mini-Aire`), multi-run Rialú briefs, duplicate display aliases, duplicate mirror report evidence, conflicting report verdicts, registration-vs-report mismatches, `default` / `partial_scan` (oldest-first `40/172`, `7200s` stale) / `zero_coverage` (`0/172`) coverage modes, separated observed vs simulated sessions, Firstlight workers (`Rose` policy-excluded, `Lava` stale & unknown resources), and restricted canary entities (`CANARY-RESTRICTED-OPS-PREVIEW-991`).
- [`v2_ops_preview/reconciliation.py`](../../../v2_ops_preview/reconciliation.py): Identity-based portfolio & brief reconciliation engine ensuring primary/deployed hosts and project `"running"` phase never fabricate execution hosts or active worker processes, stale/absent telemetry reconciles to `unknown`, explicit actions (`review`, `unresolved_blocker`, `auth_required`, `permission_required`, `missing_evidence`, `none`) are derived deterministically, suppression requires an audited valid-scope durable receipt (plus durable linked intent for `follow_on` and active future `revisit_at` for `defer`), and `attention_count` counts unresolved scoped brief actions rather than projects.
- [`v2_ops_preview/ledger.py`](../../../v2_ops_preview/ledger.py): Separate disposable SQLite transactional ledger (`ops_preview_*` tables, `BEGIN IMMEDIATE` serialization, immutable evidence snapshots, append-only decision/audit/correction logs, `CHECK (dec001_state = 'proposal')`, `CHECK (authority_conferred = 0)`, `CHECK (dispatch_performed = 0)`, `CHECK (generic_sigstop_used = 0)`, transactional idempotency, optimistic CAS revisions, atomic `follow_on` linkage with rollback, and drafts).
- [`v2_ops_preview/backend.py`](../../../v2_ops_preview/backend.py) & [`v2_ops_preview/app.py`](../../../v2_ops_preview/app.py): Scoped controller and loopback-only disposable HTTP server (`127.0.0.1` / `localhost` / `::1`) with safe `SIGINT`/`SIGTERM` teardown, `EADDRINUSE` handling without touching existing listeners or leaking temp files, and contract-compliant POST error envelopes.
- [`v2_ops_preview/vectors.py`](../../../v2_ops_preview/vectors.py): `19` deterministic JSON conformance vectors covering every shared preview path, zero coverage, and restricted canaries.

---

## 3. G2 — Qualification Results (Pinned Tested Commit `0c56f1f2`)

### 3.1 Applicable Suites (All Green)
| Suite | Command | Passed | Failed | Notes |
| --- | --- | ---: | ---: | --- |
| **Raw unfiltered full suite** | `pytest -v tests/` | **760** | **0** | Exact `730` W9 baseline + `30` new auto-collected `tests/ops_preview/` (`12` pre-existing warnings, `0` new warnings) |
| **New `ops_preview` suite** | `pytest -v tests/ops_preview/` | **30** | **0** | Transitions, reconciliation, IDOR/canaries, concurrency, rollback, sentinels, AST isolation, 19 HTTP vectors, EADDRINUSE, SIGINT/SIGTERM |
| **33 neutral invariants** | `pytest -v tests/r3_compare/r3_common_invariants_suite.py` | **33** | **0** | Unchanged |
| **W5 defect probe** | `pytest -v tests/w5_integration/known_defect_probes_red.py` | **1** | **0** | Unchanged |

- **Applicable unique passing union:** `760 + 33 + 1 = 794 / 794` (`100%`).

### 3.2 Historical Frozen Iris Cross-Test & Separate Historical Red Suites (Unedited — NOT Green)
| Separate Suite | Command | Passed | Failed | Classification |
| --- | --- | ---: | ---: | --- |
| **Historical frozen Iris R3 cross-test** | `pytest -v tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py` | **21** | **1** | Documented count-only mismatch (`aliases_registered == 1` vs canonical net-new `0`); untouched |
| **W3 red defect probes** | `pytest -v tests/w3_integration/known_defect_probes_red.py` | **1** | **2** | Intentionally unresolved historical authority probes |
| **R2 authority review red findings** | `pytest -v tests/r2_review/red_findings_r2_review.py` | **0** | **20** | Intentionally unresolved historical authority lane (R5 not merged here) |
| **COST prep desired invariants** | `pytest -v tests/cost_prep/desired_invariants_red.py` | **0** | **11** | Intentionally unresolved historical COST lane |

- **Total unique executed nodeids recorded in [test-manifest.txt](test-manifest.txt):** **`850`** (`794 + 22 + 3 + 20 + 11`).

### 3.3 Protected Boundary & Schema Invariants
| Invariant | Verified Value | Status |
| --- | --- | --- |
| v1 active schema tables (`init_v1_db()`) | **`23`** (`V1_ACTIVE_TABLES` exact match) | **PASS** |
| Opt-in v2 schema tables (`apply_v2_migrations()`) | **`51`** (`23` v1 + `28` v2) | **PASS** |
| Six pinned migration checksums | `v1_baseline_029` (`dad17b37...`), `v2_001` (`4346aa9f...`), `v2_002` (`7c295683...`), `v2_003` (`d8c88c56...`), `v2_004` (`cefcbb67...`), `v2_005` (`61c7049e...`) | **ALL 6 EXACT MATCH** |
| v1 OpenAPI / WS / MCP surface | **`87`** HTTP paths, **`5`** WS routes, **`7`** MCP tools, **`0`** `v2_ops_preview` refs | **PASS** |
| AST import isolation in `v2_ops_preview/*.py` | **`0`** imports of `subprocess`, `pty`, `socket`, `http.client`, `urllib.request`, `requests`, `httpx`, `tools.v2_policy`, `main`, `db`, `poller`, `mcp_server`, `ws_hub`, `routers` | **PASS** |
| Frozen W9/R4/shared-contract diff | `0` bytes changed across all protected paths | **PASS** |

---

## 4. Launch Command, Port & Fixture-Only Walkthrough

### 4.1 Launch Command
```bash
env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB \
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
  python3 -W error::RuntimeWarning -m v2_ops_preview.app --host 127.0.0.1 --port 8780
```
*(Use `--port 8781` if `8780` is occupied, `--port 0` for an OS-assigned ephemeral loopback port, and optional `--coverage-mode partial_scan` or `--coverage-mode zero_coverage` to inspect incomplete-scan behavior.)*

### 4.2 Verified Live Loopback Walkthrough Evidence
Executed on pinned tested commit `0c56f1f2` via real subprocess (`--host 127.0.0.1 --port 0`, bound to `http://127.0.0.1:36449`, private disposable ledger `/tmp/rialu-ops-preview-j8abk7ew/rialu_ops_preview.db`):
1. `GET /health` -> `200 OK` (`contract_version: "ops-preview/0.1"`, `authority_conferred: 0`, `dispatch_performed: false`).
2. `GET /portfolio?scope=owner&view=all` -> `200 OK` (`project_count: 172`, `attention_count: 11`).
3. `GET /portfolio?scope=assistant&view=all` -> `200 OK` (`project_count: 171`, `attention_count: 10`; zero restricted canary leakage).
4. `GET /sessions?scope=owner` & `GET /workers?scope=owner` -> `200 OK` (7 Firstlight workers, Rose policy-excluded, Lava stale/unknown, observed vs simulated sessions separated).
5. `POST /review-intents?scope=owner` (`brf_rialu_w9_001`, `accept_bounded`) -> `201 Created` (`status: "recorded_demo"`, `receipt_uid: rcpt_01a2d18005dbd8a2229018eb9584`, `authority_conferred: 0`, `dispatch_performed: false`).
6. `POST /review-intents?scope=owner` (`brf_aire_scale_001`, `accept_bounded`) -> `403 Forbidden` (`status: "denied"`, failed gate intact).
7. `POST /work-intents?scope=owner` (chat handoff) -> `201 Created` (`status: "held"`, `authority_conferred: 0`, `dispatch_performed: false`).
8. `POST /session-intents?scope=owner` (`ses_obs_aire_py_001`, `resume` with unknown native ID) -> `201 Created` (`status: "held"`, no fallback to latest).
9. `POST /auth-intents?scope=owner` (`wrk_poppy`, `codex`, `provider_account`) -> `201 Created` (`status: "held"`, simulated challenge metadata only).
10. `GET /decisions?scope=owner` & `GET /workspace-bridge/p04a?scope=owner` -> `200 OK`.
11. Teardown via `SIGINT` -> exit code `0`, empty `stderr`, disposable SQLite DB and temporary directory completely removed.

---

## 5. Disclosed Limitations, Rollback & Owner Decisions Needed

1. **Non-authoritative preview boundary:** No real owner approval, authority grant, Timire dispatch, repository creation, provider login, or live Git/Rialú connection exists in this package. All decisions are simulated DEC-001 proposals (`authority_conferred=0`, `dispatch_performed=false`).
2. **Rollback:** Purely additive across `v2_ops_preview/`, `tests/ops_preview/`, `reports/v2/RIALU-OPS-001/`, and `briefs/RIALU-OPS-001.md` status; zero v1/v2 database migrations or shared file edits were made.
3. **Owner decisions required:**
   - Review and disposition `RIALU-OPS-001` (`PASS_ENGINEERING_BOUNDED`) alongside sibling Wave 11 branches (`RIALU-006-UX-002` and `RIALU-CODER-001`).
   - Decide whether to adopt proposed contract clarifications A1–A3 in [contract-conformance-matrix.md](contract-conformance-matrix.md) for the subsequent Wave 12 integration brief.
