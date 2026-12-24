# RIALU-AUDIT-001 — G2 Faire & Timire Source-Level Reconciliation

**Audit Date:** 2026-12-24  
**Pinned Commits Audited:**
- Rialú: `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` (`origin/dev/v2.0`)
- Faire: `2aefa83fb66853562435bccf430a5443f96bf8fd` (`origin/main`)
- Timire: `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` (`origin/main`) + `49dd3ab1e25ed03f994b62a056f530a9bfc3929b` (`origin/security/timire-sec-001`)

> **Governance Notice:** This report documents source-verified parity, overlaps, defects, integration opportunities, and retention/retirement *candidates*. **No retirement decision is made or authorised here** (retirement assessment belongs to `RIALU-010` after integrated acceptance and explicit owner decision).

---

## 1. Faire (`2aefa83`) vs Rialú (`fd6522a`) Feature & Interface Parity

Faire is a Tauri v2 desktop wrapper (`src-tauri/src/lib.rs`, 304 lines Rust; `src/main.js`, 1,585 lines vanilla JS; 4 HTML views; 86 tracked files total including 60 binary icon assets and `Cargo.lock`).

### 1.1 Capability-by-Capability Parity Matrix

| Faire Capability | Faire Source (`2aefa83`) | Rialú Browser SPA Equivalent (`fd6522a`) | Parity & Overlap Assessment | Disposition Candidate |
| --- | --- | --- | --- | --- |
| **Project cards & status filters** | `src/main.js:244-337` (`renderCard`, `renderGrid`, `setFilter`) | `static/index.html:783-851` (`renderProjectCards`, `filterProjects`, Cards/List/Kanban/Timeline) | **Full overlap** — Rialú SPA is richer (4 layouts, search, divergence pills, narrative age, started badge, commit counts, CSV export) | **Retain in Rialú browser** (retire candidate in Faire) |
| **God Mode (Constellation grouping)** | `src/main.js:285-337` (`toggleGodMode`, `renderGroupedGrid`) | `static/index.html:824-846` (constellation grouping in cards + dropdown filter) | **Full overlap** — Rialú SPA already groups cards by constellation and filters by constellation | **Retain in Rialú browser** |
| **Context slide-out pane + inline Mnemos recall** | `src/main.js:389-455` (`openContext`, `searchMnemos`) | `static/index.html:867-971` (expandable detail row) + separate `Mnemos` tab (`L1605-1688`) | **Partial parity** — Rialú has Mnemos search in a separate tab, NOT inline per-project context | **Extend Rialú browser** (`RIALU-002`/`006`: contextual recall inside investigation/project views) |
| **Decisions queue tab, attention banner & badge** | `src/index.html:46-52, 70-74`; `src/main.js:465-529` (`loadDecisions`, `renderDecisions`, `updateDecisionBanner`) | Backend `/api/decisions` exists (`routers/decisions.py`), **0 UI in `static/index.html`** | **Missing in Rialú browser** — backend is already implemented, browser UI absent | **Build in Rialú browser** (`RIALU-006`/`007` — Decisions view + review cursor) |
| **Native always-on-top Decision popup window** | `src/main.js:533-577` (`openDecisionPopup`), `src/decision-popup.html:1-298` | None in browser SPA | **Desktop-only UX** (also contains live bug: timer expiry sends `action='expired'` to `/api/decisions/{id}/respond` which returns HTTP 400) | **Evaluate in `RIALU-006`/`010`** (browser notifications vs thin optional shell; **never** confer execution authority from hosted popup) |
| **Aggregated activity Timeline tab** | `src/index.html:84-94`; `src/main.js:1165-1215` (`loadTimeline` -> `/api/agents/timeline`) | Backend `/api/agents/timeline` exists (`routers/agents.py:119`), **0 UI in `static/index.html`** (SPA Timeline is a project Gantt bar chart) | **Missing in Rialú browser** — backend exists, unmounted in SPA | **Extend Rialú browser** (`RIALU-001`/`006`/`007`) |
| **Auto-approve rule builder (`Config` tab)** | `src/main.js:1218-1297` (`loadConfig`, `addRule`, `deleteRule`) | `db.py:276` has `projects.auto_approve_rules` column, **silently dropped by `routers/projects.py:57-68` (`ProjectUpdate`)** | **Broken in both + conflicts with v2 P08** (hosted auto-approve rules cannot authorise privileged actions under RIALU-000) | **Retire / isolate** — do not restore hosted auto-approve; policy lives in private authority store (`RIALU-000`/`008`) |
| **Machine fleet cards & header status pills** | `src/index.html:32-37`; `src/main.js:874-1064` (`loadMachines`, `renderMachinesTab`, `checkAgentHealth`) | `static/index.html:1954-2050` (`loadMachines`, `renderMachineCards`, `renderRepoTable`) | **Overlap with drift** — both hardcode machine lists (Faire: 5 names at `L874`; Rialú dropdowns: 4 names) and neither renders per-die `gpus[]`, `cpu.temp_c`, or `load_1m` | **Extend Rialú browser** (`RIALU-005`/`006`: dynamic enrolled fleet + per-die telemetry) |
| **Watch-first Claude session mirror window** | `src/cc-terminal.html:1-189` (`setControl`, `Watching` vs `In control` toggle) | `static/term.html:1-52` (browser popout window, no watch-first mode for shell; pane mode is read-only in JS at `L44`) | **High-value UX pattern in Faire, broken transport** (`cc-terminal.html:119` connects unauthenticated to `/ws/pane`, broken since 2026-08-21 security fix) | **Retain watch-first UX pattern in private console (`RIALU-006`/`008`)**; **isolate** interactive control off hosted plane |
| **System theme (`prefers-color-scheme`) + zoom controls** | `src/main.js:710-805`, `src/index.html:9-18` (`system`/`dark`/`light`, live media listener, custom dropdown, `0.8`–`2.0` zoom) | `static/index.html:9-14, 581-590` (4 themes: `dark`/`light`/`slate`/`terminal`; no `system`, `paper`, or `contrast`; no zoom widget) | **Gap in Rialú browser** — Faire has `system` theme tracking that Rialú lacks | **Extend Rialú browser** (`RIALU-006`: all 5 palettes Dark/Light/Paper/Contrast/System + 200% text resize) |
| **Real-time WebSocket live updates (`faire_hub`)** | `src/main.js:146-240` (`initWebSocket`, `handleWsMessage`) | None in `static/index.html` (uses 10s polling on Machines tab only) | **Gap in Rialú browser** — backend `faire_hub.py` exists (`WS /ws/{token}` — token in URL must be fixed under `REM-05`) | **Repair & extend** (`REM-05` + `RIALU-006`: move auth off URL path, feed live updates to unified browser UI) |
| **Local privileged Tauri commands (`kill_process`, `open_claude_code`, `cc_session_start/stop`, `init_project_repo`)** | `src-tauri/src/lib.rs:81-295` | Remote equivalents exist on hosted Rialú (`routers/machines.py:258-327`, `agent/rialu-agent.py:1004-1143`) | **Security-sensitive local/remote execution overlap** — Faire `lib.rs` has shell injection (`open_claude_code` L137), arbitrary PID `kill -9` (L81), unvalidated repo path join (L249), and CLI-arg credential leak in `api_proxy` (`curl -H` L60-68) | **Isolate** — never carry forward unauthenticated local shell/kill shortcuts; privileged actions belong strictly to private control surface (`RIALU-000`/`008`, `REM-03`) |
| **Native desktop helpers (`take_screenshot`, `open_teas`, multi-window manager `openOrFocusWindow`)** | `src-tauri/src/lib.rs:96-130, 215-245`; `src/main.js:1405-1444` | Browser popout windows (`static/index.html:2112-2123`), no native OS screenshot or local `teas` launcher | **Desktop-only native affordances** (`take_screenshot` hardcodes a personal directory path) | **Defer / evaluate in `RIALU-010`** as optional thin shell only if owner deems native notifications/windowing necessary; excluded from initial commercial scope per `docs/commercial/README.md` |

### 1.2 Live Source Defects Found in Faire (`2aefa83`)

1. **`src/cc-terminal.html:119`**: Opens an unauthenticated WebSocket to `/ws/pane/{machine}/{slug}` (comment assumes no token gate); fails against Rialú post-2026-08-21 (`6a49fe2`).
2. **`src/main.js:120`**: Invokes unregistered Tauri command `cf_preflight` (not present in `src-tauri/src/lib.rs:299`).
3. **`src/main.js:1272, 1291`**: Sends `{auto_approve_rules: ...}` to `PUT /api/projects/{id}`, which `routers/projects.py:57-68` (`ProjectUpdate`) rejects (`400 No fields to update`).
4. **`src/decision-popup.html:240`**: Sends `action: "expired"` to `POST /api/decisions/{id}/respond`, which `routers/decisions.py:113` rejects (`400`).
5. **`src/main.js:1370`**: Links to `#/projects/{id}`, which `static/index.html` does not route.
6. **`src-tauri/src/lib.rs:40-78` (`api_proxy`)**: Passes auth tokens via `curl -H` command-line arguments (visible to local process inspection) and accepts unconstrained `path`.
7. **`src-tauri/src/lib.rs:133-159` (`open_claude_code`)**: Interpolates `path` unquoted into `bash -c 'cd {} && claude; bash'` (shell injection).
8. **`src-tauri/src/lib.rs:81-93` (`kill_process`) & `248-295` (`init_project_repo`)**: Arbitrary PID termination (`SIGTERM`/`SIGKILL`) and unvalidated path join under a hardcoded directory.
9. **`tests/faire.spec.js:2-4, 206-210`**: Requires live network Rialú API (not offline) and references removed `src/dreaming.html`.

---

## 2. Timire (`2cee19f` + `security/timire-sec-001` @ `49dd3ab`) vs Rialú (`fd6522a`) Reconciliation

Timire is a compact, independently deployable stdlib-only Python scheduler (`timire.py`, 693 lines) plus an optional `foxxe-mcp==0.5.2` MCP server (`timire_mcp.py`, 178 lines), backed by SQLite WAL (`schema = 2`, 3 tables: `jobs`, `machines`, `meta`).

### 2.1 Verified Current Capabilities (`2cee19f`)

| Capability | Source Location | Verified Status |
| --- | --- | --- |
| SQLite WAL queue + lossless v1->v2 migration (`held` state) | `timire.py:34-126` | **Implemented & offline-tested** (`test_a_schema_1_database_migrates_losslessly`, `test_migration_is_idempotent`) |
| Job types (`shell`, `brief`) + priority/FIFO ordering + dependency chains | `timire.py:163-188, 282-336` | **Implemented & offline-tested** (`brief` jobs are never dispatched by `claim_round`, surfaced in standup only) |
| Machine hold / release & held-job release | `timire.py:191-214, 540-551` | **Implemented & offline-tested** |
| Transitive dependent blocking on failure & manual `done`/`fail` | `timire.py:217-231, 282-300` | **Implemented & offline-tested** |
| Stale running-job reconciliation on dispatcher restart (`running -> needs_decision`) | `timire.py:268-279` | **Implemented & offline-tested** |
| Non-interactive SSH execution (`BatchMode=yes`, `ConnectTimeout=5`) & acceptance check | `timire.py:235-264, 339-371` | **Implemented & offline-tested** (`TIMIRE_SSH=local` mode) |
| Morning standup report with `meta.last_standup` cursor & `--peek` | `timire.py:442-498` | **Implemented & offline-tested** (`peek=True` default on MCP) |
| 10 MCP tools (`status`, `job_detail`, `log`, `standup`, `add`, `release_job`, `hold_machine`, `release_machine`, `job_done`, `job_fail`) | `timire_mcp.py:61-169` | **Implemented & offline-tested** (`42/42` with `foxxe-mcp==0.5.2`), **authority split REQUIRED** (`REM-02`) |

### 2.2 Critical Gaps, Overlaps & Security Findings (Reconciled with `TIMIRE-SEC-001` @ `49dd3ab`)

1. **CRITICAL — MCP single-surface authority bypass (`REM-02` / `TIMIRE-SEC-001`):** `timire_mcp.py:114` queues new jobs as `state="held"`, **but `timire_mcp.py:130` (`release_job`), `138` (`hold_machine`), `146` (`release_machine`), `153` (`job_done`), and `163` (`job_fail`) share the exact same MCP endpoint and static bearer token (`MCP_BEARER_TOKENS`).** Any MCP caller can immediately self-release a job it just added.
2. **CRITICAL — Non-atomic `claim_round()` race (`REM-02` / `TIMIRE-SEC-001`):** `timire.py:303-336` selects `state='queued'` outside a write transaction, runs an SSH reachability probe (`up to 15s`), and then executes `UPDATE jobs SET state='running' WHERE id=?` without `BEGIN IMMEDIATE` or `AND state='queued'` CAS predicate. Concurrent dispatchers can double-dispatch.
3. **HIGH — CLI bypass & post-release mutation:** `timire.py:181` (`cmd_add`) defaults to `state='queued'` (skipping `held`), `timire.py:510-519` (`cmd_set`) mutates `machine`/`priority`/`acceptance` on queued jobs with no revision or grant invalidation, and `timire.py:250` (`acceptance_ok`) runs arbitrary shell commands over SSH when `acceptance` contains whitespace/shell characters.
4. **HIGH — `PRD.md §11` (P06a) is 100% unimplemented at `2cee19f`:** Zero code exists for resource schemas, per-device VRAM checks, CPU/GPU thermal headroom or throttle deltas, reservations/bookings, deterministic ranking, `DEFERRED` explanations, or signed single-use grant verification.
5. **MEDIUM — Outstanding briefs standup integration not yet built:** Rialú's `CLAUDE.md` states *"Timire renders the standup line"*, but `timire/briefs/standup-outstanding-briefs.md` is **`**Status:** not-started`** and `timire.py:standup_text()` makes zero calls to Rialú `GET /api/briefs`.
6. **MEDIUM — `foxxe-mcp` version skew:** Timire `pyproject.toml:14` pins `foxxe-mcp==0.5.2` (static bearer only) vs Rialú `requirements.txt:23` pinning `foxxe-mcp==0.6.2` (owner consent gate, CIMD, private_key_jwt).
7. **MEDIUM — Clean integration boundary (do NOT duplicate scheduler in Rialú):** Rialú currently has **zero** job queue or scheduler (its `APScheduler` in `poller.py` is strictly read-only cloud/GitHub polling; `agent_actions` in `db.py:195` is an un-scheduled one-shot action table). Rialú v2 (`RIALU-008`) MUST **integrate Timire** via the versioned `RIALU-000-R1` / Timire §11 contract rather than building a second queue inside Rialú, while keeping Timire independently deployable and independently enforcing execution policy.

### 2.3 Integration Opportunities Across Rialú, Faire & Timire

| Integration Seam | Current State | Target v2 Ownership | Action |
| --- | --- | --- | --- |
| **Project slug join (`timire.jobs.project` <-> `rialu.projects.slug`)** | Loose string convention; Rialú slugs are currently non-editable and non-ASCII-leaky (`docs/cc-brief-project-slug-edit.md`) | `RIALU-001` / `RIALU-008` | Move to opaque stable `project_id` + versioned slug history (`slugs.py` pattern); keep legacy slug compatibility |
| **Worker telemetry (`rialu-agent` / Teas -> Timire P06a)** | `rialu-agent.py` emits per-die GPU load/temp/VRAM + CPU temp/load_1m; missing boot ID, free CPU cores by class, RAM/scratch bytes, throttle deltas, coverage/freshness | `RIALU-005` G7 -> `RIALU-008` / Timire P06a | Extend existing `rialu-agent` / Teas telemetry envelope rather than adding a second host telemetry daemon |
| **Outstanding briefs (`rialu /api/briefs` -> `timire standup`)** | Rialú scanner implemented (`routers/briefs.py`); Timire consumer `not-started` | Timire (`standup-outstanding-briefs.md`) + `RIALU-008` | Consume Rialú's existing projection cleanly; distinguish registered briefs from executable Timire jobs |
| **Decisions & live events (`faire_hub` + `routers/decisions.py` -> Rialú browser)** | Implemented in backend for Faire; completely unwired in Rialú browser SPA | `RIALU-006` + `RIALU-007` + `REM-05` | Reuse backend tables/endpoints (extended with evidence receipts & orthogonal verdicts); fix WS token-in-URL (`REM-05`); wire into unified browser UI |
| **Watch-first terminal UX (`faire/src/cc-terminal.html`)** | Watch-first toggle prevents accidental input; transport broken/hosted | `RIALU-006` + `RIALU-008` | Port watch-first UX pattern into the **private control console** backed by time-bounded private grants (`REM-03`) |
| **Spend & cost rollups (`routers/spend.py` + `poller.py` + `routers/budget.py`)** | Suim receiver clean & idempotent; Fly estimator has 6 verified defects; `usage.py` stores EUR in `cost_usd` | `RIALU-COST-001` | Extend existing modules & reconcile currencies; do NOT build a second billing poller or ledger |
