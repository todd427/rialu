# RIALU-PORTFOLIO-001 — Complete System Parity & Read-Adapter Crosswalk

**Baseline Audited:** Rialú `main` `8ca353fc3fbabf50e3c4757283767caea7bfabb8` (`104` routes = `99` HTTP + `5` WS, `23` active SQLite tables, `7` pollers, `7` MCP tools, `8` SPA System tabs) reconciled against accepted `RIALU-AUDIT-001`.  
**Adapter Package:** `v2_portfolio_read/` (`ops-preview/0.1`, `system-read/0.1`, `mcp-reconcile/0.1`)

---

## 1. Source Adapter Table (Read-Only Contracts)

| Adapter Class | Module | Backing Source (Offline Fixture) | Future Approved Live Source (HELD) | Freshness / Stale Semantics | Write / Probe Guard |
| --- | --- | --- | --- | --- | --- |
| `ReadOnlySQLiteRegistryAdapter` / `InMemoryRegistryAdapter` | `v2_portfolio_read/source_adapters.py` | Disposable 23-table SQLite DB (`mode=ro`, `PRAGMA query_only = ON`) or in-memory dict | Read-only snapshot replica of Rialú SQLite DB (never production `/data/rialu.db` directly) | Preserves `checked_at`, `updated_at`, `narrative_written_at`, `started_at_source` | `PortfolioWriteForbiddenError` + engine `query_only=ON` + production path rejection |
| `GitEvidenceSourceAdapter` | `v2_portfolio_read/source_adapters.py` | Replayable Git refs, brief frontmatter, report verdicts, coverage fixtures | Authorized local clone / `git-mcp` read-only ref & report index | `ref_freshness` (`fresh`/`stale` > 24h/`absent`/`historical`), `coverage.completeness` (`complete`/`partial`/`zero`) | Read-only; never clones, fetches, or runs `git` subprocesses |
| `WorkerTelemetrySourceAdapter` | `v2_portfolio_read/source_adapters.py` | `machine_heartbeats` + per-brief worker observation fixtures | Approved read-only Rialú heartbeat/Teas projection | Stale > 300s -> live telemetry/execution state = `unknown` (`None`), never `0`; Lava stale != incident | Zero SSH, PTY, or agent command dispatch |
| `ExternalSnapshotSourceAdapter` | `v2_portfolio_read/source_adapters.py` | Cached Sentinel & Mnemos read-only snapshots | Approved cached read-only proxy snapshots | Explicit `availability` (`available`/`stale`/`unavailable`/`unconfigured`); unavailable -> `None`, never `0` | Zero HTTP calls, zero API keys |
| `McpFleetReconciler` | `v2_portfolio_read/mcp_reconciler.py` | `tomllib`-parsed Foxxe-MCP `fleet.toml` (14 entries) + legacy static 6 + persisted probe receipts | Signed manifest repo pin + persisted verification ledger | `unprobed`/`unprobeable_from_cloud`/`stale` (>24h)/`fresh`; health never inferred from registration | Zero HTTP probes, zero edits to `foxxe-mcp` or `routers/mcp_status.py` |

---

## 2. Eight System Tabs -> v1 Routes, Tables, Pollers & Read-Model Mapping

| # | v1 System Tab (`static/index.html`) | v1 Read Routes Mapped | v1 Tables / Pollers | v2 Read Adapter Method | Held / Separate Mutation Routes (NOT in `v2_portfolio_read`) |
| --- | --- | --- | --- | --- | --- |
| 1 | **Projects (Portfolio)** | `GET /api/projects`, `/api/projects/{id}`, `/api/projects/{id}/dashboard`, `/api/projects/{id}/milestones`, `/api/projects/census`, `/api/briefs`, `/api/divergence/latest`, `/api/divergence/log`, `/api/milestones/review/log`, `/api/export/projects.csv`, MCP `list_projects`, `get_project`, `briefs`, `project_census` | `projects`, `milestones`, `sessions`, `briefs`, `divergence_log`, `lifecycle_runs`, `milestone_review_log`; pollers: `briefs` (6h), `status_sync` (2m) | `get_portfolio()`, `get_project_detail()`, `get_brief_detail()`, `get_projects_census()`, `export_portfolio(fmt="json"\|"csv")` | `POST/PUT/DELETE /api/projects*`, `POST /api/projects/{id}/refresh`, `POST /api/milestones/review`, `POST /api/briefs/scan`, `POST /api/divergence/run`, `POST /api/lifecycle*` (held for authorized write plane) |
| 2 | **Work log** | `GET /api/worklog`, `/api/worklog/stats`, `/api/commits`, `/api/projects/{id}/commits`, `/api/export/worklog.csv` | `worklog`, `projects`; poller: `github_loc` (6h) | `get_worklog()`, `get_commits(days, project_uid, fmt="json"\|"csv")`, `export_worklog_csv()` | `POST/DELETE /api/worklog*`, `POST /api/worklog/refresh-loc` |
| 3 | **Machines** | `GET /api/machines`, `/api/machines/status`, `/api/machines/claude`, `/api/machines/{machine}/tmux`, `/api/github/repos`, `/api/github/untracked`, `/api/agents`, `/api/agents/events`, `/api/agents/timeline`, MCP `machine_loads`, WS `/ws/viewer` | `machine_heartbeats`, `github_repos`, `agents`, `agent_events`, `terminal_sessions`; poller: `github_repos` (6h) | `get_machines_and_repos()` (all 7 Firstlight floral hosts, Lily dual-GPU max, Lava intermittent stale=unknown, Rose policy-excluded, WSL2 null temp, GitHub tracked/untracked/archived, divergence) | `POST /api/agent/*`, `POST /api/machines/{m}/send`, `cc-session/start\|stop`, `init-repo`, `DELETE /api/machines/{m}`, `POST /api/github/adopt\|create\|refresh`, WS `/ws/agent`, `/ws/terminal/*`, `/ws/pane/*` |
| 4 | **Deployments** | `GET /api/deployments`, `/api/deployments/history` | `deployments_cache`, `deploy_history` (0 INSERTs verified on main); pollers: `fly` (60s), `railway` (60s) | `get_deployments()` (explicit per-row freshness/staleness + `deploy_history` diagnostic) | `POST /api/deployments/refresh` |
| 5 | **Sentinel** | `GET /api/sentinel/overview`, `/api/sentinel/events`, `/api/sentinel/stats`, `/api/sentinel/blocklist`, `/api/sentinel/ip/{ip}`, `/api/sentinel/settings`, `/api/export/sentinel.csv` | External proxy snapshot (no local Sentinel DB table) | `get_sentinel(export_csv=False\|True)` (cached snapshot availability vs 0, scoped IP redaction) | `PATCH /api/sentinel/settings` (held admin mutation) |
| 6 | **Budget & APIs** | `GET /api/budget`, `/api/budget/summary`, `/api/apis`, `/api/apis/{id}/projects`, `/api/apis/costs-by-project`, `/api/usage/summary`, `/api/usage/daily`, `/api/usage/by-model`, `/api/usage/by-key`, `/api/spend/summary`, `/api/spend/recent`, `/api/export/budget.csv`, `/api/export/usage.csv` | `budget`, `api_registry`, `api_project_map`, `api_usage`, `anthropic_usage`, `project_spend`; poller: `fly_billing` (1h) | `get_budget_and_usage(days, lookback_hours, export_kind)` (EUR vs USD provenance, sanitized `auth_key_ref`, Suim over-budget detection, CSV exports) | `POST/PUT/DELETE /api/budget*`, `POST /api/budget/refresh`, `POST/PUT/DELETE /api/apis*`, `POST /api/usage/import`, `POST /api/spend` |
| 7 | **Mnemos** | `GET /api/mnemos/stats`, `POST /api/mnemos/search` (read-only query) | External proxy snapshot | `get_mnemos(query, top)` (cached availability vs 0 docs, scoped read-only search) | `POST /api/mnemos/ingest` (write held) |
| 8 | **MCP** | `GET /api/mcp`, `GET /api/mcp/servers` | Hard-coded 6-entry list (`routers/mcp_status.py`) vs 14-entry `foxxe-mcp` `fleet.toml` | `get_mcp_reconciliation()` | Live HTTP probes & manifest/router edits explicitly held |

---

## 3. Cross-Cutting Routes & Decision / Auth Surfaces

| Surface | v1 Routes | Disposition in Wave 12 Architecture |
| --- | --- | --- |
| **Health & Version** | `GET /api/health`, `GET /version`, `GET /` | Preserved unchanged in v1 `main.py`. |
| **Faire Decisions & Broadcast** | `GET/POST /api/decisions*`, `POST /api/test-broadcast`, WS `/ws/{token}` | Preserved unchanged in v1; v2 proposal-only decision ledger owned by Poppy (`v2_ops_preview` / `RIALU-W12-INTEGRATION-001`), never mutated by `v2_portfolio_read/`. |
| **Scope Mapping (`restricted_contributor`)** | UX-002 scope vocabulary | Mapped explicitly in `contracts.py:resolve_read_scope()` to non-elevating `viewer` read scope with audit `mapping_note`; never grants owner/assistant or write authority. |
| **Fónamh Boundary** | Out of scope for Rialú | Zero customer-portal, release-ops, or shared-DB coupling present in `v2_portfolio_read/`. |
