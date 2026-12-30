# RIALU-AUDIT-001 — G5 Remediation Ownership, Security Dependencies, Commercial Reconciliation & Proposed Brief Amendments

**Audit Date:** 2026-12-24  
**Scope:** Reconcile commercial remediation findings (`REM-01`–`REM-11`) with newly audited Rialú, Faire, and Timire source evidence; assign non-overlapping ownership; identify implications for commercial readiness and `RIALU-010`; propose scoped amendments to unstarted briefs for owner approval. **Zero existing briefs were rewritten or altered (except flipping `briefs/RIALU-AUDIT-001.md` upon completion).**

---

## 1. Security Dependency Graph

```mermaid
flowchart TD
    A0["RIALU-000-R1 (Offline Authority Contract)"] --> T1["TIMIRE-SEC-001 G1-G5 (REM-02)"]
    A0 --> S1["RIALU-SEC-001 (REM-05, REM-08)"]
    A0 --> R8["RIALU-008 (REM-03, REM-04, P06/P06a/P07)"]
    AU["RIALU-AUDIT-001 (This Audit)"] --> S1
    AU --> R1["RIALU-001 (Unified Records)"]
    AU --> C4["RIALU-C004-R1 (Design Start)"]
    Q1["RIALU-C001-B-R1 / R2 (REM-01 QA)"] --> R1
    R1 --> R5["RIALU-005 (Adapters, P04a, G7)"]
    R5 --> R6["RIALU-006 (REM-06 WCAG 2.2 AAA UI)"]
    R6 --> R7["RIALU-007 (Decisions, Outbox, REM-07)"]
    R7 --> R8
    T1 --> R8
    S1 --> R8
    R8 --> R9["RIALU-009 (Migration & Rollback)"]
    R9 --> R10["RIALU-010 (Integrated Acceptance & Faire Assessment)"]
    A0 --> C4
    C4 --> C5["RIALU-C005-R1 G3-G4 (Commercial Beta Prep)"]
    R10 --> C5
    R10 --> P1["RIALU-PROD-001 Arm D Trials"]
```

---

## 2. Prioritised Remediation Register (Reconciled With `C001-B` / `parallel-engineering.md` — Zero Duplicate Ownership)

Every item below cites exact source locations audited in G1/G2 without publishing exploit steps, credentials, or private host topology.

| Rem ID | Priority | Exact Source-Verified Findings (Rialú `fd6522a` / Timire `2cee19f` / Faire `2aefa83`) | Authoritative Owner (No Duplication) | Prerequisites | Target Verification |
| --- | --- | --- | --- | --- | --- |
| **REM-01** | **P0** | `tests/test_cc_wrapper.py` collection error (retired `cc_wrapper.py`) + 6 date-window failures in `tests/test_usage.py` and `tests/test_export.py` (reproduced in G4 Run A1/A2). | **`RIALU-C001-B-R1`** (`ee255d4`, candidate `a191b2e9`) -> **`RIALU-C001-B-R2`** (parked pending explicit owner G4 QA disposition) | External QA confirmation + owner G4 receipt | Unfiltered `pytest tests/ -q` green (`413+` tests, 0 errors, 0 failures) |
| **REM-02** | **P0** | Timire `timire_mcp.py:130-169` exposes `release_job`, `hold_machine`, `release_machine`, `job_done`, `job_fail` on same static bearer token as `add`; `timire.py:303-336` (`claim_round`) lacks atomic `BEGIN IMMEDIATE` + CAS predicate; `timire.py:181` (`cmd_add`) defaults `queued`; `timire.py:510` (`cmd_set`) mutates queued jobs; `timire.py:250` (`acceptance_ok`) executes arbitrary shell. | **`TIMIRE-SEC-001`** (Timire repo, W0 done at `49dd3ab`, G1 blocked) + **`RIALU-008`** (Rialú simulator/contract) | Owner-accepted `RIALU-000-R1` contract + interface fixtures | Negative MCP release test, 100+ concurrent claim race tests, pre-launch revocation check |
| **REM-03** | **P0** | Hosted Rialú exposes direct machine execution authority: `main.py:290-301` (`/ws/terminal/{m}`, `/ws/pane/{m}/{p}`), `ws_hub.py:415-560`, `routers/machines.py:213` (`/api/agent/action`), `258` (`/send`), `281` (`/cc-session/start`), `296` (`/cc-session/stop`), `316` (`/init-repo`), `routers/sentinel.py:110` (`PATCH /api/sentinel/settings`), and `agent/rialu-agent.py:720-733, 1004-1143` (unrestricted PTY bash, arbitrary PID `os.kill`, tmux kill/launch). Also Faire `src-tauri/src/lib.rs:81-295` local kill/shell shortcuts. | **`RIALU-000-R1`** (contract) -> **`RIALU-008`** (implementation & hosted-route cutover gate) | Accepted `RIALU-000-R1` + `REM-02` | Compromised hosted-plane negative tests (0 executions/shell/stops allowed); private-only time-bounded grants |
| **REM-04** | **P0** | Fleet-wide shared symmetric `RIALU_AGENT_KEY` across all agents, Teas viewers, and terminal fallback (`ws_hub.py:113-124`, `routers/machines.py:30-42`); **`ws_hub.py:_verify_agent_auth` (`L113-124`) and `routers/machines.py:verify_hmac` (`L30-42`) perform ZERO timestamp freshness or replay check**; any holder can impersonate/evict any machine or attach to `/ws/terminal/{any}`. | **`RIALU-005`** (worker identity) + **`RIALU-008`** (per-device/per-worker Ed25519/mTLS + replay bounds) | Accepted `RIALU-000-R1` + `REM-03` | Unenrolled key denial, revoked device denial, cross-worker impersonation denial, replay-window denial |
| **REM-05** | **P0** | (a) `mcp_server.py:155` / `foxxe-mcp==0.6.2` `auth_settings()` leaves `AuthSettings.validate_token_resource` unset (`DeprecationWarning`, RFC 8707 audience not validated; requires `mcp_server.py` override or `foxxe-mcp` repo update); (b) `mcp_server.py:137-144` 10-year `RIALU_MCP_STATIC_TOKEN` without `resource` + `refresh_token_ttl=None`; (c) `auth.py:19-28` fail-open when `FAIRE_WS_TOKEN` unset + non-constant-time `!=`; (d) `faire_hub.py:29` + `main.py:312` token in URL path + non-constant-time `!=`; (e) `main.py:341` live debug endpoint `POST /api/test-broadcast`; (f) `main.py:170` substring `"rialu.ie" not in host` check; (g) `ws_hub.py:434` `/ws/terminal` CF JWT check omits `_via_cloudflare` peer check; (h) Timire `pyproject.toml:14` pins stale `foxxe-mcp==0.5.2`. | **`RIALU-SEC-001`** (Rialú core) + separate `foxxe-mcp` assignment if library API changed + `TIMIRE-SEC-001` for Timire pin | Owner-accepted `RIALU-AUDIT-001` + `RIALU-000-R1` + path ownership agreement | Wrong-audience token rejection, fail-closed startup/auth tests, no-token-in-URL WS upgrade, constant-time checks, debug route removed |
| **REM-08** | **P1** | (a) `routers/agents.py:22-31` (`_verify_agent_sig`) fails open when `RIALU_AGENT_KEY` unset, has **0% test coverage** with key set, and lacks replay bounds; (b) `routers/projects.py:293-305` (`refresh_project_status`) performs unvalidated `httpx.head(proj["site_url"], follow_redirects=True)` (SSRF surface); (c) `routers/sentinel.py:79-82` (`ip_detail`) interpolates raw `{ip}` into upstream URL path without IP validation; (d) `agent/rialu-agent.py:1012-1020` (`git_pull`) and `1086-1122` (`init_repo`) lack `REPO_DIRS` containment / path-traversal checks; (e) `agent/rialu-agent.py:451` scans `.env` files in repos; (f) `agent/rialu-agent.py:660` ships raw terminal `last_lines` to hosted hub. | **`RIALU-SEC-001`** (Rialú core + agent regression hardening; coordinate path ownership with `RIALU-005`/`008`) | Owner-accepted `RIALU-AUDIT-001` + `RIALU-000-R1` + path ownership agreement | Private-IP/redirect SSRF denial tests, `{ip}` injection denial, `../` path-traversal denial, `routers/agents.py` HMAC positive/negative/fail-closed tests |
| **REM-06** | **P1** | `static/index.html` (`0` ARIA/role/skip-link/motion/forced-colors, 4 themes, 1 CDN link, 0% UI tests) + `static/term.html` (3 CDN links) + 2 live JS defects (`static/index.html:2065` literal `'y Enter'` with `send-keys -l`; `L2148,2154` broken `[data-tab="projects"]` selector). | **`RIALU-006`** (P09 WCAG 2.2 AAA + all 5 palettes + manual AT evaluation) | `RIALU-002`–`005` | Automated `axe-core`/Playwright across 5 palettes + mandatory manual AT/keyboard/cognitive review |
| **REM-07** | **P1** | No hash-chained tamper-evident audit receipts (`decisions.responded_by='user'` hardcoded, `ws_hub.py:283` null `project_id` bug); no SQLite WAL online backup/integrity/restore drill CLI. | **`RIALU-007`** (receipts/outbox) + **`RIALU-010`** (backup/restore rehearsal) | `REM-03` | Backup/corrupt/restore drill + receipt chain verification |
| **REM-09** | **P1** | Hardcoded single-owner defaults (`cf_access.py:42-46`, `routers/mnemos.py:19`, `routers/sentinel.py:17`, `routers/mcp_status.py:18-62`, `seed_config.py`, `fly.toml:9`, `agent/rialu-agent.service:21-24`); no `schema_migrations` table in `db.py`; `.env.example` drifts from code (`GITHUB_TOKEN` vs `GITHUB_PAT`). | **`RIALU-009`** (reversible migrations) + **`RIALU-C004-R1`** (design) + **`RIALU-C005-R1`** (internal acceptance); external distribution remains gated on `C002-R2`/`C004`/`C005` | `RIALU-AUDIT-001` + `RIALU-000-R1` + `C001-A` / `C002-R2` for any external release | Clean-room fresh install, upgrade + rollback dry-run |
| **REM-10 / REM-11** | **P2 / Deferred** | `REM-10` (BYO Git/Memory adapters): clean-room interface only per `OD-A5` / `docs/commercial/README.md` (zero `mnemos` code reuse unless rights cleared). `REM-11` (Multi-tenant SaaS & Faire desktop shell): out of initial commercial scope; Faire retirement remains strictly gated on `RIALU-010` + owner decision. | Separate repo briefs (`REM-10`); deferred (`REM-11`) | `C001-A` rights + `C002-R2` GO | Adapter isolation tests (if ever enabled) |

### Additional Non-Security Functional Defects Audited (Assign to Functional Brief Owners)

| Defect ID | Exact Location | Observed Defect | Assigned Owner |
| --- | --- | --- | --- |
| **DEF-COST-01..06** | `poller.py:236-320` (`poll_fly_billing`) | All 6 `RIALU-COST-001` defects confirmed verbatim in source (`0%` test coverage). | `RIALU-COST-001` (G0a) |
| **DEF-COST-07** | `routers/usage.py:29-40, 81` | `_estimate_cost()` multiplies USD by `0.92` (`USD_TO_EUR`) and writes EUR into `anthropic_usage.cost_usd`, which `/by-model`, `/by-key`, `/daily`, and `/export/usage.csv` expose as `cost_usd` while UI displays `€`. | `RIALU-COST-001` (G0a) |
| **DEF-COST-08** | `static/index.html:1800-1812` | `b-api` card is overwritten with `uSummary.month_cost_eur` while `b-total` remains `summary.total_eur` (based on `api_usage`), causing visible summary cards not to sum to `Total all-in`. | `RIALU-COST-001` / `RIALU-006` |
| **DEF-DB-01** | `db.py:162`, `routers/deployments.py:22` | `deploy_history` table has zero `INSERT` writers anywhere in the codebase. | `RIALU-001` / `RIALU-COST-001` |
| **DEF-SLUG-01** | `routers/projects.py:37`, `mcp_server.py:165`, `routers/github.py:27` | 3 duplicate `slugify` copies preserving non-ASCII diacritics + misleading collision suffix (`existing['id']`); tracked in open brief `docs/cc-brief-project-slug-edit.md`. | `RIALU-001` |
| **DEF-UI-01** | `static/index.html:2065-2068` | Claude quick-action buttons send `'y Enter'` / `'Enter'` / `'Escape'` to `send_keys`, which runs `tmux send-keys -l` (literal mode) — types the words instead of control keys. | `RIALU-006` / `RIALU-008` (remove hosted `send-keys` under `REM-03`) |
| **DEF-UI-02** | `static/index.html:2148, 2154` | Keyboard shortcuts `/` and `Ctrl+K` query `[data-tab="projects"]`, but tabs use `data-p="projects"`. | `RIALU-006` |
| **DEF-ENV-01** | `poller.py:67,134,319`, `routers/github.py:21`, `routers/mnemos.py:19`, `routers/sentinel.py:17`, `.env.example:12` | Env tokens read at module import time (not per-call); `.env.example` says `GITHUB_TOKEN` while code reads `GITHUB_PAT`. | `RIALU-001` / `RIALU-SEC-001` |
| **DEF-TIMIRE-01** | Timire `briefs/standup-outstanding-briefs.md` | Rialú `CLAUDE.md` claims Timire renders open briefs in standup, but Timire brief is `not-started` and unimplemented. | Timire repo (minor follow-on) |
| **DEF-FAIRE-01..05** | Faire `src/cc-terminal.html:119`, `src/main.js:120,1272,1370`, `src/decision-popup.html:240` | Broken unauthenticated `/ws/pane`, unregistered `cf_preflight`, dropped `auto_approve_rules`, invalid `action='expired'`, unrouted `#/projects/{id}` link. | Documented for `RIALU-010` parity assessment (do not invest in Faire fixes unless owner keeps Faire) |

---

## 3. Commercial Reconciliation & Implications for `RIALU-010` Acceptance

### 3.1 Implications for Commercial Track (`C001`–`C005`, `R1` Successors)
1. **Unblocks `RIALU-C004-R1` design start & `RIALU-SEC-001` (once owner accepts `AUDIT-001` + `RIALU-000-R1`):** Per `docs/commercial/owner-acceptance-c003-r1.md`, `RIALU-C004-R1` was held pending accepted `AUDIT-001` (with final authority-dependent contracts gated on accepted `RIALU-000-R1`), and `RIALU-SEC-001` was held pending accepted `AUDIT-001`, accepted `RIALU-000-R1`, and explicit path ownership. This audit supplies the exact file/symbol/line evidence both briefs require.
2. **Confirms zero duplicate runtime fork:** All shared capabilities (`P01`–`P12`, `P04a`, `P06a`, `REM-01`–`REM-09`) map cleanly to existing internal v2 briefs (`RIALU-000-R1`–`010`, `RIALU-SEC-001`, `TIMIRE-SEC-001`, `RIALU-COST-001`). Commercial tracks (`C003-R2`, `C004-R1`, `C005-R1`) should reference these owners and evidence manifests rather than duplicating code or tests.
3. **Schedule input for `RIALU-C003-R2`:** Source-level findings add two concrete technical constraints to `C003-R2`'s precedence/effort model:
   - `foxxe-mcp==0.6.2` `auth_settings()` does not expose `validate_token_resource`, creating a verified cross-repo interface dependency for `REM-05` (`RIALU-SEC-001`) unless overridden in `mcp_server.py` (with static-token `resource` alignment).
   - `poller.py` (27%), `ws_hub.py` (29%), `agent/rialu-agent.py` (31%), and `static/index.html` (0%) have substantially lower test coverage than the overall 81% figure (which is inflated by 100%-covered test files themselves!). `C003-R2` and `C005-R1` should account for baseline regression-harness hardening on these low-coverage modules.
4. **Factual correction to `C003-R1` & partial audit:** Both cited `24` SQLite tables in `db.py`; exact source count at `fd6522a` is **`23` active `CREATE TABLE IF NOT EXISTS` statements** (plus `4` `DROP TABLE` statements for retired vault/credential tables). Also `static/` carries **`4` external CDN links** (`1` in `index.html` + `3` in `term.html`), not `3`.
5. **Commercial clearance unchanged:** This audit does **not** resolve `C001-A` legal rights (`BLK-IP-01..10`, `OD-A1..A7`), `C002-R1` customer demand (`0/16+` interviews), or `C002-R2` GO/NO-GO. Original `C002-R2` and `C003`–`C005` release gates remain strictly intact.

### 3.2 Implications for `RIALU-010` Integrated Acceptance & Faire Retirement Assessment
1. **Hosted machine-authority cutover checklist (hard blocker for `RIALU-010`):** Before v2 adoption, every hosted control route verified in G1 (`ws_terminal`, `ws_pane`, `POST /api/machines/{m}/send`, `cc-session/start`, `cc-session/stop`, `init-repo`, `POST /api/agent/action`, `PATCH /api/sentinel/settings`) MUST be migrated to the private control plane or explicitly disabled on hosted Rialú.
2. **Faire parity baseline is clearer and narrower than README suggests:** Several Faire features are already duplicated in Rialú browser (cards, constellations, machine stats, repo table) or currently broken against post-August Rialú (`cc-terminal.html`, `cf_preflight`, `auto_approve_rules`, `expired` decision action, `#/projects/{id}` link). The **genuinely valuable Faire features to absorb into Rialú browser / private console** before any `RIALU-010` retirement recommendation are:
   - Decisions queue view + attention banner (`RIALU-006`/`007`)
   - Aggregated activity timeline view (`RIALU-006`/`007`)
   - Contextual inline Mnemos recall in project/investigation pane (`RIALU-002`/`006`)
   - Watch-first (`Watching` vs `In control`) session mirror UX in the **private** console (`RIALU-006`/`008`)
   - System theme (`prefers-color-scheme`) + zoom/reflow controls (`RIALU-006`)
   - Real-time WebSocket live updates with fixed non-URL auth (`REM-05` + `RIALU-006`)
   - Evaluation of whether native desktop notifications / always-on-top popups / local `teas` launch justify a thin optional shell (`RIALU-010` G4 — **no retirement decision made here**).
3. **`RIALU-COST-001` remains non-blocking for `RIALU-010`** unless owner decides otherwise, per `briefs/RIALU-COST-001.md`.

---

## 4. Proposed Scoped Amendments to Existing Unstarted Briefs (Owner Approval Required)

> **Preservation Rule:** Per G5, **none of the briefs below have been edited by this audit.** These are scoped amendment proposals for explicit owner review before assigning each brief. Accepted/running briefs (`RIALU-000`, `RIALU-000-R1`, `RIALU-C001*`, `C002*`, `C003-R1`, `C003-R2`, `TIMIRE-SEC-001`) are not rewritten.

1. **`RIALU-001` (Unified records & legacy capability inventory):**
   - **Proposed amendment:** Treat `reports/v2/RIALU-AUDIT-001/file-capability-inventory.json` and `faire-timire-reconciliation.md` as the pinned baseline input to `RIALU-001` G1 (verify delta from `fd6522a` rather than re-enumerating 234 files). Add an explicit versioned `schema_migrations` table to `db.py`, resolve the dead `deploy_history` write path (`db.py:162`), and fold the ready slug-unification design (`docs/cc-brief-project-slug-edit.md` — single ASCII `slugify` + `project_slug_history`) into the v2 entity/alias migration.
2. **`RIALU-002` (Ideas & research investigations):**
   - **Proposed amendment:** Reuse `routers/mnemos.py` behind a clean-room provider-neutral recall adapter interface (supporting synthetic local connectors in tests and aligning with `OD-A5` commercial BYO separation); adopt Faire's inline contextual-recall UX pattern inside the investigation/project pane.
3. **`RIALU-003` (Project creation & repository workflow):**
   - **Proposed amendment:** Extend `routers/github.py` (`create_repo`, `adopt_repo`, `untracked_repos`) and `routers/projects.py` rather than introducing a parallel router; read `GITHUB_PAT` per-call (fixing import-time capture); require explicit owner approval before flipping `private=True` to `False`; explicitly decommission/isolate hosted `POST /api/machines/{m}/init-repo` (`REM-03`/`REM-08`).
4. **`RIALU-004` (Research collaboration over MCP):**
   - **Proposed amendment:** Preserve all 7 existing tools in `mcp_server.py` (`list_projects`, `update_project`, `create_project`, `get_project`, `briefs`, `project_census`, `machine_loads`); record `foxxe-mcp==0.6.2`'s `auth_settings()` `validate_token_resource` gap and coordinate RFC 8707 audience enforcement & static-token retirement with `RIALU-SEC-001` (`REM-05`).
5. **`RIALU-005` (Machines, coding agents, P04a & G7 telemetry):**
   - **Proposed amendment:** Retain `agent/rialu-agent.py` `HeartbeatPacer`, `normalise_heartbeat()`, and `ws_hub.py:/ws/viewer` rather than rebuilding telemetry transport; stop transmitting raw terminal `last_lines` (`agent/rialu-agent.py:660`) to hosted Rialú by default; replace hardcoded machine lists with dynamic enrolled-fleet discovery; explicitly expand unit coverage on `agent/rialu-agent.py` (currently 31%) and `ws_hub.py` (currently 29%).
6. **`RIALU-006` (Accessible workspace & 5 palettes):**
   - **Proposed amendment:** Self-host all 4 CDN assets (`chart.js@4` in `static/index.html` and `xterm` + `fit` in `static/term.html`); fix `static/index.html:2148,2154` keyboard-shortcut selector bug and `L1165` timeline `started_at` vs `created_at` bug; absorb Faire's Decisions tab, Activity Timeline tab, Context-pane Mnemos recall, `system` theme tracking, zoom controls, and watch-first mirror UX (private console only).
7. **`RIALU-007` (Results, decisions & knowledge transfer):**
   - **Proposed amendment:** Extend `db.py:decisions` and `routers/decisions.py` additively (replacing hardcoded `responded_by='user'` with authenticated actor attribution); convert `routers/milestone_review.py` auto-completion (`UPDATE milestones SET done = 1`) into a non-authoritative evidence proposal; fix `ws_hub.py:283` null `project_id` insert bug; replace fire-and-forget `routers/mnemos.py:ingest_activity` with the durable idempotent outbox.
8. **`RIALU-008` (Timire queue, P06a & private fleet controls):**
   - **Proposed amendment:** Pin `TIMIRE-SEC-001` (`49dd3ab`) and `RIALU-000-R1` (`41656eb`) as the mandatory shared interface contract; enumerate the exact 8 legacy hosted control routes (`ws_terminal`, `ws_pane`, `send_keys`, `cc-session/start`, `cc-session/stop`, `init-repo`, `agent/action`, `PATCH /api/sentinel/settings`) for isolation/removal; share P06a placement fixture vectors with Timire `PRD.md §11`.
9. **`RIALU-009` (Historical reconciliation & migration):**
   - **Proposed amendment:** Add explicit `schema_migrations` version tracking to `db.py` (adopting Timire's transactional schema rebuild pattern); disable `poller.py:sync_project_status` automatic `shipped` promotion (`L528`) so legacy commits/milestones cannot close projects without an owner decision; account for `routers/briefs.py` default-branch-only scans when reconciling non-default dev branches.
10. **`RIALU-010` (Integrated acceptance & Faire retirement assessment):**
    - **Proposed amendment:** Include the verified Faire broken-interface list (`cc-terminal.html`, `cf_preflight`, `auto_approve_rules`, `expired` response, `#/projects/{id}`) in the G4 maintenance-cost vs thin-shell assessment, and require explicit verification that all 8 legacy hosted control routes are disabled/migrated at cutover.
11. **`RIALU-COST-001` (already amended at `97a4f18`, additive G0a note):**
    - **Proposed additive note:** Add newly audited defects `DEF-COST-07` (`routers/usage.py:39` EUR-in-`cost_usd`) and `DEF-COST-08` (`static/index.html:1810` summary-card mismatch) to Gate G0a's defect-reproduction fixture list, and note `poller.py:poll_fly_billing` starts at `0%` test coverage.

---

## 5. Portfolio Principle — Bounded Existing-Capability Discovery Template

Per `briefs/RIALU-AUDIT-001.md`, every new Glicra brief and material scope amendment should open with a bounded existing-capability discovery block (without retroactively disturbing running experiments):

1. **Pinned refs:** Record exact commit SHAs of the target repository, relevant branches, Rialú, Mnemos, and adjacent implementations (`Faire`, `Timire`, `Teas`, `Suim`, `Rian`, `Taisce`, `foxxe-mcp` as applicable).
2. **Source & test inspection:** Cite exact `file:symbol:line` for existing routes, tables, UI views, scripts, and tests; distinguish `source_present`, `tested_offline`, `accepted_owner`, and `verified_live`.
3. **Classification:** Tag every candidate requirement `retain | extend | integrate | repair | build | isolate | defer | retire_candidate | unverified`.
4. **Non-duplication justification:** Explicitly justify any new component where an adjacent module already exists; name the owner of any shared security/QA defect rather than re-implementing it.
5. **Coverage & blockers:** Report offline test counts, coverage gaps, and blocked dependencies honestly before implementation begins.
