# RIALU-AUDIT-001 — Complete Existing-Capability Audit & Brief Reconciliation Report

**Brief:** [briefs/RIALU-AUDIT-001.md](../../../briefs/RIALU-AUDIT-001.md)  
**Supersedes (without rewriting):** Partial source audit [docs/v2-capability-audit-2026-12-24.md](../../../docs/v2-capability-audit-2026-12-24.md)  
**Audit Date:** 2026-12-24  
**Execution Branch:** `research/rialu-audit-001` (rooted at `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`)  
**Brief Engineering Verdict:** **`PASS_ENGINEERING`** *(G0–G5 `PASS` for read-only source audit & supported offline tests; Faire desktop/browser runtime tests explicitly reported `BLOCKED` inside G4 per brief contract; zero runtime or production changes)*  
**Owner Review Status:** **`PENDING`**  
**Live / Production / Commercial Clearance:** **`NOT_CLEARED`** *(source presence and offline test passes are not runtime/live verification or commercial clearance)*

---

## 1. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence & Explicit Blockers |
| --- | --- | --- |
| **G0 — Pin refs & reconcile branches** | **PASS** | Pinned all local/remote refs and worktrees across Rialú (14 branches/refs, 11 clean worktrees), Faire (`main` `2aefa83`), and Timire (`main` `2cee19f`, `security/timire-sec-001` `49dd3ab`, 2 clean worktrees). Read all v2, commercial (`C001`–`C003-R2`, `C001-B-R1`), and `TIMIRE-SEC-001` reports/dispositions. Zero merges or active-worktree checkouts. See [branch-reconciliation.md](branch-reconciliation.md). |
| **G1 — Complete file, symbol, route, schema, UI, agent & dependency audit** | **PASS** | Enumerated **234 tracked files** across all 3 repos (**128** Rialú + **86** Faire + **20** Timire) with **0 unresolved files**. Excluded 60 binary icons and 1 `Cargo.lock` in Faire with explicit rationale; read all 173 source/config/test/doc files across Rialú (100%), Faire (100% non-binary/non-lock), and Timire (100%). Catalogued **104** Rialú routes (99 HTTP + 5 WS) + 2 mounts, **7** Rialú MCP tools, **23** active SQLite tables (4 dropped legacy tables, 20 `ALTER`s, 12 indexes), **7** pollers, **81** SPA JS functions, **9** Faire Tauri commands, **10** Timire MCP tools, and every declared dependency vs actual usage. See [file-capability-inventory.json](file-capability-inventory.json). |
| **G2 — Faire & Timire source-level reconciliation** | **PASS** | Audited Faire `src-tauri/src/lib.rs`, `src/main.js`, all 4 HTML views, `tests/faire.spec.js`, and Timire `timire.py`, `timire_mcp.py`, `PRD.md §11`, briefs, scripts, and tests. Identified 9 live Faire defects/drifts, 7 Timire security/implementation gaps (reconciled with `TIMIRE-SEC-001` `49dd3ab`), 6 cross-repo integration seams, and retention vs retirement candidates (**no retirement decision made**). See [faire-timire-reconciliation.md](faire-timire-reconciliation.md). |
| **G3 — Traceability matrix (`P01`–`P12`, `000`–`010`, `COST-001`, `PROD-001`)** | **PASS** | Mapped every `P01`–`P12` (including `P04a` and `P06a`) and every brief/gate across `000`–`010`, `COST-001`, and `PROD-001` with exact `file:symbol:line:commit` evidence, classification, verified gaps, security/cross-brief dependencies, single owner, tests, effort range, and proposed amendment. Zero unsupported percentage complete. See [traceability-matrix.md](traceability-matrix.md) and [traceability-matrix.json](traceability-matrix.json). |
| **G4 — Isolated offline baseline tests & coverage** | **PASS** *(Faire browser/Rust `BLOCKED` explicitly reported)* | Executed in disposable `/tmp` virtualenvs (`RIALU_TEST=1`, `TIMIRE_SSH=local`, isolated `$HOME`, zero secrets/network): Rialú unfiltered (`1` collection error `test_cc_wrapper.py`), Rialú filtered (`402 passed, 6 failed` date-window, `81%` overall / `27%` `poller.py`, `29%` `ws_hub.py`, `31%` `rialu-agent.py`, `0%` SPA), `RIALU-000` policy model (`37/37 passed`, `95%` cov), Timire stdlib (`24 passed, 1 skipped`, `88%` cov), Timire + `foxxe-mcp==0.5.2` (`42/42 passed`, `91%` cov), Faire JS syntax (`node --check` PASS). **Explicit blockers:** Faire Playwright (`tests/faire.spec.js`, 18 tests) blocked by missing `node_modules`/browsers, live-API design, and deleted `src/dreaming.html`; Faire Rust/Tauri blocked by absent `cargo`/`rustc` (and `0` `#[test]` funcs in `lib.rs`). See [baseline-test-report.md](baseline-test-report.md). |
| **G5 — Deliverables, remediation, commercial reconciliation & amendments** | **PASS** | Delivered machine-readable inventory + traceability JSON, branch reconciliation, Faire/Timire reconciliation, baseline test report, prioritised remediation & non-overlapping ownership (`REM-01`–`REM-11` + 10 functional defects), commercial & `RIALU-010` implications, proposed scoped amendments to unstarted briefs (preserving all accepted/running briefs untouched), and portfolio discovery principle. See [remediation-and-amendments.md](remediation-and-amendments.md). |

---

## 2. Key Factual Corrections vs Preliminary Partial Audit (`docs/v2-capability-audit-2026-12-24.md`)

1. **Exact SQLite table count is `23`, not `24`:** Direct inspection of `db.py` (`fd6522a`) confirmed **23** active `CREATE TABLE IF NOT EXISTS` statements (`projects`, `milestones`, `sessions`, `worklog`, `budget`, `api_registry`, `api_project_map`, `api_usage`, `deployments_cache`, `deploy_history`, `machine_heartbeats`, `agent_actions`, `terminal_sessions`, `milestone_review_log`, `anthropic_usage`, `agents`, `decisions`, `agent_events`, `github_repos`, `divergence_log`, `project_spend`, `briefs`, `lifecycle_runs`) plus **4** `DROP TABLE IF EXISTS` statements for retired vault/credential tables, **20** `ALTER TABLE ADD COLUMN` statements, and **12** indexes. `C003-R1` also carried the `24` count and should note `23` at next revision.
2. **Dead write table discovered:** `deploy_history` (`db.py:162`, `routers/deployments.py:22`) has **zero `INSERT` statements** anywhere in the repository.
3. **Local `main` worktree drift:** Local `refs/heads/main` (`a110f14`, 2026-06-15) is **50 commits behind** `origin/main` (`8ca353f`, 2026-12-19). `origin/main` and `origin/dev/v2.0` (`fd6522a`) are byte-identical in application code (the 7 commits on `dev/v2.0` are documentation/briefs only).
4. **CDN count across `static/` is `4`, not `1` or `3`:** `static/index.html:202` loads `chart.js@4`, and `static/term.html:4,11,12` loads 3 `xterm` CDN assets.
5. **Timire standup open-briefs line is NOT implemented:** Contrary to Rialú `CLAUDE.md`, Timire's `briefs/standup-outstanding-briefs.md` is `**Status:** not-started` and `timire.py:standup_text()` makes zero calls to Rialú `GET /api/briefs`.
6. **Newly audited security & functional defects beyond the preliminary audit:**
   - `ws_hub.py:_verify_agent_auth` (`L113-124`) & `routers/machines.py:verify_hmac` (`L30-42`) lack timestamp freshness / replay bounds (`REM-04`).
   - `foxxe-mcp==0.6.2` `FoxxeOAuthProvider.auth_settings()` does not expose `validate_token_resource`, causing live RFC 8707 `DeprecationWarning`, while `RialuOAuthProvider` static bearer returns a 10-year token with no `resource` (`REM-05`).
   - `auth.py:19-28` (`verify_faire_token`) fails open when `FAIRE_WS_TOKEN` is unset and uses non-constant-time `!=`; `faire_hub.py:29` puts the token in the URL path and uses `!=`; `main.py:341` leaves debug `POST /api/test-broadcast` mounted (`REM-05`).
   - `routers/agents.py:22-31` (`_verify_agent_sig`) fails open when `RIALU_AGENT_KEY` is unset and has **0% test coverage** with the key set; `routers/projects.py:293` (`site_url` ping) has unvalidated outbound HTTP redirects (SSRF); `routers/sentinel.py:79` interpolates raw `{ip}` into the upstream URL path; `agent/rialu-agent.py:1012,1086` lacks path containment on `git_pull`/`init_repo` (`REM-08`).
   - `routers/usage.py:29-40` writes EUR-converted estimates into `anthropic_usage.cost_usd`, and `static/index.html:1810` overwrites `b-api` without updating `b-total` (`RIALU-COST-001`).
   - `static/index.html:2065` sends `'y Enter'` to `tmux send-keys -l` (literal mode) and `L2148,2154` queries `[data-tab="projects"]` instead of `[data-p="projects"]` (`RIALU-006`).
   - Faire has 5 drifted/broken interfaces against current Rialú (`cc-terminal.html:119` unauthenticated `/ws/pane`, unregistered `cf_preflight`, dropped `auto_approve_rules`, invalid `action='expired'`, unrouted `#/projects/{id}`) plus local shell-injection/arbitrary-kill/CLI-secret issues in `src-tauri/src/lib.rs`.
7. **Severe hidden test coverage gaps:** While filtered Rialú pytest reports `81%` overall (inflated by 100%-covered test files), core runtime modules are heavily under-tested: `poller.py` (**27%**, `poll_fly_billing` **0%**), `ws_hub.py` (**29%**), `agent/rialu-agent.py` (**31%**, all 5 `handle_action` handlers **0%**), `routers/milestone_review.py` (**48%**), `routers/sentinel.py` (**50%**), and browser SPA (**0%**).

---

## 3. Deliverable Index (`reports/v2/RIALU-AUDIT-001/`)

| File | Purpose |
| --- | --- |
| [report.md](report.md) | Executive summary, gate verdicts, factual corrections, limitations, rollback, owner decisions |
| [branch-reconciliation.md](branch-reconciliation.md) | G0 pinned SHAs, worktree status, branch deltas, commercial & epistemic state reconciliation |
| [file-capability-inventory.json](file-capability-inventory.json) | G1/G2 machine-readable inventory of all 234 tracked files, 104 Rialú routes, 17 MCP tools (7 Rialú + 10 Timire), 23 DB tables, 9 Faire Tauri commands, UI views, agent commands, and dependency-vs-usage map |
| [faire-timire-reconciliation.md](faire-timire-reconciliation.md) | G2 source-level Faire & Timire parity matrix, live defects, integration seams, retention/retirement candidates |
| [traceability-matrix.md](traceability-matrix.md) & [traceability-matrix.json](traceability-matrix.json) | G3 requirement-to-source traceability across `P01`–`P12` (incl. `P04a`/`P06a`), `000`–`010`, `COST-001`, and `PROD-001` |
| [baseline-test-report.md](baseline-test-report.md) | G4 offline test commands, versions, counts, exact failures, skips, warnings, coverage tables, and explicit Faire blockers |
| [remediation-and-amendments.md](remediation-and-amendments.md) | G5 security dependency DAG, prioritised `REM-01`–`REM-11` + functional defect ownership, commercial & `RIALU-010` implications, proposed scoped amendments to unstarted briefs, and portfolio discovery template |

---

## 4. Limitations, Hygiene Verification & Rollback

### 4.1 Limitations
- **Read-only source + offline tests only:** Zero production files, migrations, schemas, dependencies, live services, or sibling repositories were modified.
- **No live verification:** Deployed production posture, live DNS/Access rules, live credentials, live Timire queues, and live hardware telemetry were not inspected.
- **Faire runtime tests blocked:** Playwright browser tests and Rust/Tauri compilation could not run offline on this host (missing toolchains + live-API test design + missing `src/dreaming.html`).

### 4.2 Public-Repository Disclosure Check
All deliverables under `reports/v2/RIALU-AUDIT-001/` were scanned prior to commit to verify zero private IP addresses, private domain inventories, personal email addresses, Cloudflare Access AUD tags, credentials/tokens, live session screenshots, or actionable exploit instructions appear in staged artifacts.

### 4.3 Rollback
All changes are strictly additive documentation/JSON artifacts under `reports/v2/RIALU-AUDIT-001/` plus a 1-line `**Status:**` update in `briefs/RIALU-AUDIT-001.md` on isolated branch `research/rialu-audit-001` (`0` runtime/code/test/config edits). Rollback is `git reset --hard fd6522ad2e159dde22369f55580bbd8d0f72e3fe` or deleting `research/rialu-audit-001`.

---

## 5. Owner Decisions Required Next

1. **Accept `RIALU-AUDIT-001`:** Confirm acceptance of this baseline inventory and traceability matrix as the pinned input for `RIALU-001`, `RIALU-SEC-001`, and `RIALU-C004-R1` design start.
2. **Approve proposed scoped brief amendments:** Review the 11 scoped amendment proposals in [remediation-and-amendments.md §4](remediation-and-amendments.md#4-proposed-scoped-amendments-to-existing-unstarted-briefs-owner-approval-required) before applying any edits to unstarted briefs (`RIALU-001`–`010`, `COST-001`).
3. **Prioritise `RIALU-000-R1` completion & owner acceptance:** `RIALU-000-R1` (`41656eb`) remains the primary shared gate blocking `TIMIRE-SEC-001` G1–G5 (`REM-02`), `RIALU-SEC-001` (`REM-05`/`08`), `RIALU-008` (`REM-03`/`04`), and final `RIALU-C004-R1` authority contracts.
4. **Decide `foxxe-mcp` RFC 8707 handling (`REM-05`):** Choose whether `RIALU-SEC-001` overrides `AuthSettings.validate_token_resource=True` inside `mcp_server.py` (with static-token `resource` alignment) or waits for a separate `foxxe-mcp` `0.6.3+` library release (and whether to align Timire from `0.5.2` -> `0.6.x`).
5. **Independent G4 QA disposition on `RIALU-C001-B-R1` (`ee255d4`):** Separate owner decision remains open to unblock `RIALU-C001-B-R2` test-only cleanup (`REM-01`) on `dev/v2.0`.
6. **Keep Faire retirement held until `RIALU-010`:** No retirement, merge, deployment, or live change is authorised by this report.
