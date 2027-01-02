# RIALU-PORTFOLIO-001 — Live Read-Only Connection Qualification Checklist

**Current Status:** **`HELD / NOT AUTHORIZED`** *(Wave 12 is strictly isolated offline qualification using synthetic/disposable fixtures; live read-only data connection requires a separate explicit owner authorization gate).*

---

## 1. Missing Live Read Permissions & Minimal Later Approved Scopes

| Permission ID | Target Data Source | Current State (Wave 12) | Minimal Approved Future Read Scope | Explicitly Forbidden |
| --- | --- | --- | --- | --- |
| `perm_rialu_db_ro_snapshot` | Rialú portfolio & System SQLite (`projects`, `worklog`, `deployments_cache`, `machine_heartbeats`, `budget`, `api_usage`, `anthropic_usage`, `project_spend`, `briefs`, `divergence_log`, `github_repos`, `lifecycle_runs`) | Not authorized offline | Read-only snapshot replica opened strictly with SQLite URI `mode=ro` + `PRAGMA query_only = ON`, filtered by explicit `ReadScope` | Direct write handle to production `/data/rialu.db`; schema migrations; exporting real private rows to Git |
| `perm_git_evidence_index_ro` | Registered repository refs, `briefs/*.md`, `reports/v2/*` | Local clone inspection only | Read-only `git-mcp` / GitHub REST API reader scoped to declared repos with explicit rate-limit & partial-coverage reporting | `git push`, branch creation, worktree mutation, or unverified commit inference |
| `perm_worker_telemetry_ro` | Firstlight machine heartbeats (Daisy, Iris, Rose, Lava, Lily, Poppy, Tulip) | Fixture-only | Read-only projection of normalized heartbeats (`/api/machines` / Teas viewer); Rose policy-excluded; Lava stale != incident | Agent command execution (`/ws/terminal`, `/ws/pane`, `send`, `init-repo`, `DELETE /api/machines/{m}`) |
| `perm_external_cache_ro` | Sentinel threat overview & Mnemos memory metadata | Fixture-only | Read-only cached summary views with explicit `availability` (`unavailable` != `0`) and IP/key redaction for lower scopes | Raw `SENTINEL_API_KEY` / `MNEMOS_API_KEY` exposure; `PATCH /api/sentinel/settings`; `POST /api/mnemos/ingest` |
| `perm_mcp_unauth_version_read` | Cloud Fly MCP servers (`/version`, `/health`, `/.well-known/oauth-authorization-server`) | Not authorized offline | Approved poller performing rate-limited `GET /version` + metadata discovery; persists timestamped observation receipt | Blind unthrottled probes; inferring authenticated MCP health from `/health` 200 |
| `perm_mcp_auth_tool_probe` | Authenticated MCP `initialize` + `tools/list` + read-only health tool call | Held (requires owner grant + Taisce-scoped token) | Least-privilege, short-lived read-only probe client per server calling read-only tools only | Static 10-year tokens; write/mutating MCP tools; logging tokens, codes, or OAuth state |
| `perm_timire_mesh_status_read` | Local Timire systemd service on Daisy over Féith mesh | Unprobeable from cloud | Daisy-local read-only status/version heartbeat emitted over authenticated agent channel | Public internet exposure of Timire or opening Daisy queue SQLite from remote hosts |
| `perm_client_connector_inventory_read` | MCP client connector registrations (Claude.ai / ChatGPT / AGY) | No automated client API | Owner-curated signed alias inventory (`server_id`, `deployment_id`, `alias_name`, `evidence_source`) | Guessing unverified aliases (e.g. `ainm3`) as active deployments |

---

## 2. Pre-Connection Qualification Checklist (Must All Pass Before Live Read Gate)

- [ ] **Owner written authorization:** Separate owner sign-off referencing exact reconciled integration commit (Poppy + Tulip + Iris) and independent review verdict (Lily).
- [ ] **Read-only transport proof:** Verify `mode=ro` + `PRAGMA query_only = ON` on target read replica and zero write routes mounted in `v2_portfolio_read/`.
- [ ] **Scope & IDOR parity check:** Verify live actor authentication maps fail-closed to `ReadScope` (`owner`/`assistant`/`viewer`/`restricted_contributor` non-elevating) with zero browser-side security boundary.
- [ ] **Secret & path hygiene gate:** Confirm `assert_no_secrets_or_paths()` runs on all live responses and CSV/JSON exports; verify zero `/data/oauth.db`, `/data/rialu.db`, Taisce secrets, or raw bearer tokens appear in logs or payloads.
- [ ] **Full-register scale & pagination verification:** Qualify `PortfolioReadModel` against the full production project count (~165+ projects) with explicit `coverage.completeness` and no silent truncation (preserving `docs/cc-brief-list-projects-truncation.md` and `docs/cc-brief-outstanding-briefs.md` cap visibility).
- [ ] **Freshness & unknown validation:** Confirm stale Lava heartbeats, absent/unprobed MCP entries, unconfigured Sentinel/Mnemos, and empty `deploy_history` render as `unknown`/`stale`/`unavailable`, never `0` or `healthy`.
- [ ] **Rollback safety:** Confirm live read-only adapter can be detached without modifying v1 SQLite schema, v1 routers, or the 6 frozen v2 migration checksums.
