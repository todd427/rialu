# RIALU-006-UX-003 — Command Console & System Parity Qualification Report

**Date (UTC):** 2027-01-02  
**Verdict:** `PASS_ENGINEERING_BOUNDED` *(offline synthetic qualification candidate over Wave 12 OPS `ops-preview/0.1` + Iris System read-model consumer contract; NOT owner acceptance, NOT full `RIALU-006` acceptance, NOT live authority/dispatch/rollout clearance)*  
**Owner Review:** `PENDING`  
**Brief:** [briefs/RIALU-006-UX-003.md](../../../briefs/RIALU-006-UX-003.md) (`Status: done`)  
**Authority:** [docs/v2/wave12-execution.md](../../../docs/v2/wave12-execution.md); [docs/v2/wave11-operations-contract.md](../../../docs/v2/wave11-operations-contract.md)  
**Host:** `tulip` (CPU-only Linux x86_64, `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`, `RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB` unset)  
**Execution Branch:** `research/rialu-006-ux-003`  
**Isolated Worktree:** `/home/Projects/rialu-wt-006-ux-003` *(all 11 sibling worktrees verified clean before and after execution)*  
**Registration Commit:** `a16c8267f136d8531f6ec63bb149ac4e01a37402`  
**UX-002 `--no-ff` Merge Commit:** `5f5bcc18b9a28666eb5680e8f63529427d62cb43` *(merged exact pinned UX-002 report tip `127d8d2f3a437e6dd365f307198517a5dd1ea76a`; read-only inspection of OPS `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64`, CODER `6246caf95f7987c25b7c24ea2aafbc0779e456f7`, and `main` `8ca353fc3fbabf50e3c4757283767caea7bfabb8`; zero cross-merges)*  
**Exact Tested Commit SHA:** `42785e1f239f8927d78870563ccf3a96ab7f20a0`  
**Exact Tested Tree SHA:** `50cf4d7fb551ca201c73c5bf77455c96623cebfa`  
**Preserved UX-001 Trees:** `ux/rialu-006` = `f457e3bceb007b12b4e02ccae3bfa4f6ce66275c`, `tests/ux_006` = `94b1e079305c0a22a92df262b4000cf7128abf16` *(byte-for-byte identical)*  
**Preserved v1 Production Baseline (`main` `8ca353fc`):** `0` bytes changed across `main.py`, `db.py`, `poller.py`, `routers/`, `static/`, `auth.py`, `cf_access.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`.  
**Companion Artifacts:** [parity-matrix.md](parity-matrix.md) · [owner-walkthrough.md](owner-walkthrough.md) · [test-manifest.txt](test-manifest.txt) · [screenshots/](screenshots/)

---

## 1. Gate Summary (G0–G3)

| Gate | Status | Evidence |
| --- | --- | --- |
| **G0 — Audit Real Baseline** | **PASS** | Created isolated worktree `/home/Projects/rialu-wt-006-ux-003` from exact registration `a16c8267f136d8531f6ec63bb149ac4e01a37402`; merged UX-002 tip `127d8d2f3a437e6dd365f307198517a5dd1ea76a` `--no-ff` with zero conflicts. Audited `main` `8ca353fc` (`static/index.html`, `static/term.html`, `main.py`, all 19 mounted routers, 99 HTTP + 5 WS routes, 7 MCP tools, 7 pollers, 23 active SQLite tables, `routers/mcp_status.py` hard-coded 6 entries) and accepted `reports/v2/RIALU-AUDIT-001/`. Read-only inspected OPS (`db732d0c`) and CODER (`6246caf9`) pins. Delivered complete capability-to-destination matrix in [parity-matrix.md](parity-matrix.md) classifying every current flow as preserved parity, approved adapter substitution, explicitly held security/authority gate, or Fónamh out-of-scope exclusion. |
| **G1 — Owner Two-Mode Design & System Parity** | **PASS** | Implemented strictly **two primary modes**: **Command console** (default: Action queue, Active & ready [in-progress/ready briefs + observed/simulated sessions + P04a alerts], All work [168 projects + archived brief index], Decisions, Ideas & Research; programme/project dropdowns incl. Aire family; prominent 44px contextual action buttons; global `+ Start work` and `Incoming`) and **System** (full functional parity across all **8 existing categories**: Work log + inline SVG Build Activity chart 30d/90d/1y + manual log + CSV, Projects + divergence filter + 4 views Cards/List/Kanban/Timeline using `started_at` + CRUD + milestones + per-project SVG chart + untracked repos + CSV, Machines + 7 Firstlight floral hosts + Lily dual-GPU max-not-mean + Daisy unknown sensor ≠ 0 + Lava intermittent normal-stale + Rose excluded + Claude/tmux/repo tables + P06a + Auth drawer, Deployments infrastructure monitoring only with explicit Fónamh non-coupling notice, Sentinel with RFC 5737 TEST-NET IPs + score filter + CSV, Budget & APIs with reconciled EUR sum + CSV preview parser + Suim USD/hr rollup + API registry, Mnemos stats/composition/scoped search, and MCP 14-entry Foxxe-MCP `fleet.toml` `3e69120` manifest consumer contract vs legacy 6 with evidenced Ainm client aliases `ainm-ay`/`ainm3` → 1 deployment and zero blind probes). Zero placeholder pages counted as parity; zero Fónamh/customer release controls; zero external CDN assets. |
| **G2 — Shared OPS Contract & Presentation Integration** | **PASS** | Reconciled frontend client and isolated browser-test stub bridge (`ux/rialu-006-ops/`) to Wave 12 shared OPS-001 `ops-preview/0.1` conventions: canonical `/portfolio/projects/<uid>`, `/portfolio/briefs/<uid>`, `/workspace-bridge/*`, `/decisions/export`; `403` on denied `accept_bounded` (blocked/failed/unverified briefs AND assistant/restricted scope), policy-excluded Rose, and restricted IDOR with **zero state change**; `400` on malformed/secret-field inputs; `409` on revision/idempotency conflict; A1 append-only `reopen`; A2 distinct `sessions` (observed unknown `native_session_ref: null`) vs `simulated_sessions` (`simulated_mixed_into_real: false`); A3 atomic `follow_on_intent` creation & rollback; explicit scope mapping (`restricted_contributor` ↔ `assistant` with `implicit_role_grant: false`, `can_accept_bounded: false`); exact session binding & held MCode headless resume; provider-owned/Taisce auth references only (zero password/secret inputs); fixed v1 `DEF-UI-02` global `/` & `Ctrl+K` shortcut across both modes; preserved all 5 persistent palettes, 44px targets, keyboard focus restoration, 200% zoom, and 320px narrow reflow. Zero edits to v1 runtime, `ux/rialu-006/`, `v2_ops_preview/`, or `v2_portfolio_read/`. |
| **G3 — Qualification & Evidence** | **PASS (Automated; Human AT / Owner Trial Pending)** | Executed real Google Chrome `156.0.8078.47` walkthrough across Command console, all 8 System categories, 5 palettes (incl. System OS light + dark), `1440 / 1280 / 1000 / 320` widths, computed WCAG `>= 7:1` AAA contrast checks, and keyboard/skip-link/focus checks. **505/505 tests passed** (`15/15` UX-003 API+E2E, `13/13` preserved UX-001, `477/477` repo baseline pytest; `0` failures, `0` skipped). Captured and visually inspected **20 real Chrome screenshots**. |

---

## 2. Exact Test Results & Provenance (`test-manifest.txt`)

All tests executed on exact tested commit `42785e1f239f8927d78870563ccf3a96ab7f20a0` (tree `50cf4d7fb551ca201c73c5bf77455c96623cebfa`) with `env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`:

| Suite | Command | Result | Notes |
| --- | --- | --- | --- |
| **UX-003 API + Real Chrome E2E** | `python3 -m unittest discover -s tests/ux_006_ops -v` | **15 passed, 0 failed** (`14.32s`) | `9` API/isolation/OPS-contract/A1–A3/scope/8-System-category tests + `6` real Chrome 156 E2E/a11y/palette/contrast/keyboard/320px-reflow tests. |
| **Preserved UX-001 Suite** | `python3 -m unittest discover -s tests/ux_006 -v` | **13 passed, 0 failed** (`30.31s`) | Byte-for-byte preservation verification of `ux/rialu-006/` & `tests/ux_006/`. |
| **Repo Baseline Raw Pytest** | `/tmp/venv-rialu-w4-integration-001/bin/python -m pytest tests/ --ignore=tests/ux_006 --ignore=tests/ux_006_ops -v` | **477 passed, 0 failed, 0 skipped** (`17.13s`) | `12` pre-existing warnings (`httpx`/Starlette deprecation, `foxxe_mcp` `validate_token_resource` `REM-05`, `os.fork()` in `test_pty_terminal.py`). Zero regressions. |

*Note on historical reds:* No historical red probes exist on this Wave 12 registration branch (`a16c8267`), and `tests/test_cc_wrapper.py` (noted in `RIALU-AUDIT-001`) is absent from registration. All 477 repo baseline tests + 28 browser/API unittest tests (**505 total**) passed cleanly.

---

## 3. Shared Contract Reconciliation Summary (OPS-001 & Iris Consumer Alignment)

| Area | Wave 12 Shared Reconciliation Requirement | Verified Behavior in UX-003 (`ux/rialu-006-ops/`) |
| --- | --- | --- |
| **Error & denial codes** | Denied acceptance `403`, malformed `400`/`422`, conflict `409`; zero state change on denied | `POST /review-intents` returns `403` (`status: "denied"`) on blocked/failed/unverified briefs and assistant-scope accept attempts; `403` on policy-excluded `wrk-rose` and canary IDOR; `400` on malformed/secret fields; `409` on stale revision or idempotency mismatch. |
| **Scope vocabulary** | Map `restricted_contributor` to assistant vocabulary only by explicit authorization semantics | `SCOPES["restricted_contributor"]` maps to `ops_scope: "assistant"` with `implicit_role_grant: false`, `can_view_restricted: false`, `can_accept_bounded: false`. Canary withheld across Command console, System (`worklog`, `projects`, `mnemos`), and all CSV/JSON/MD exports. |
| **A1 Reopen** | Append-only `reopened` event | `POST /review-intents` (`disposition: "reopen"`) appends immutable `event_type: "reopened"`, bumps revision, retains original verdict & prior history. |
| **A2 Session separation** | Distinct `sessions` vs `simulated_sessions` | `GET /sessions` returns observed real-equivalent records in `sessions` (`native_session_ref: null`, `simulated: false`) separated from `simulated_sessions` with `simulated_mixed_into_real: false`. |
| **A3 Atomic follow-on** | Atomic linked intent on `POST /review-intents` | `POST /review-intents` (`disposition: "follow_on"`, `follow_on_intent: {...}`) validates worker/coder before mutating (atomic rollback on `wrk-rose` `403`), creates linked held work intent + demo session + review disposition atomically. |
| **MCP manifest reconciliation** | 14 Foxxe-MCP `fleet.toml` (`3e69120`) entries vs 6 legacy static list; Iris consumer contract | Renders 14 manifest entries dynamically vs legacy 6, separates `server_id`, `deployment_id`, evidenced Ainm client aliases (`ainm-ay`, `ainm3` → `fly:ainm`), `local_mesh` (Timire) vs `cloud`, `health_status`, `authenticated_probe_status`, `version`, `freshness`, and `unknown`. Zero blind probes (`blind_probes_performed: false`). |

---

## 4. Screenshot Evidence (`reports/v2/RIALU-006-UX-003/screenshots/` — 20 Real Chrome Captures)

All 20 screenshots were rendered in headless Google Chrome `156.0.8078.47` and visually inspected:
- **Command console — 5 Palettes + System OS Dark (`1440×900`):** `command-1440-light.png`, `command-1440-dark.png`, `command-1440-paper.png`, `command-1440-contrast.png`, `command-1440-system-dark.png`
- **Command console — Responsive Widths (`1280×800`, `1000×800`, `320×640`):** `command-1280-laptop.png`, `command-1000-splitpane.png`, `command-320-reflow.png`
- **Command console — Key Workflows (`1440×900`):** `command-1440-decision-drawer.png`, `command-1440-active-sessions.png`
- **System — All 8 Functional Categories (`1440×900`):** `system-1440-worklog.png`, `system-1440-projects.png`, `system-1440-machines.png`, `system-1440-deployments.png`, `system-1440-sentinel.png`, `system-1440-budget.png`, `system-1440-mnemos.png`, `system-1440-mcp.png`
- **System — Split-Pane & Narrow Reflow (`1000×800`, `320×640`):** `system-1000-mcp-splitpane.png`, `system-320-worklog-reflow.png`

---

## 5. Port-Safe Loopback Launcher, SSH Tunnel & Stop Procedure

Run from `/home/Projects/rialu-wt-006-ux-003` on Tulip (default port `8774`, distinct from UX-001 `8772` and UX-002 `8773`; pass `--port-fallback` if busy):

```bash
unset RIALU_DB RIALU_DEMO_DB RIALU_WORKSPACE_DB
CUDA_VISIBLE_DEVICES="" TZ=UTC python3 ux/rialu-006-ops/serve.py --host 127.0.0.1 --port 8774 --port-fallback
```

- **Local URL on Tulip:** `http://127.0.0.1:8774/`
- **SSH tunnel from owner workstation:**
  ```bash
  ssh -N -L 8774:127.0.0.1:8774 <user>@tulip
  ```
  Then open `http://127.0.0.1:8774/` in a local browser.
- **Stop procedure:** Press `Ctrl+C` (or send `SIGINT`/`SIGTERM`); the server shuts down cleanly and removes its disposable ephemeral state directory.
- **Rollback:** Revert branch commits on `research/rialu-006-ux-003`; zero v1 runtime files, schemas, or sibling worktrees were modified.

---

## 6. Explicit Gaps, Human/AT Limitations & Non-Claim of Full `RIALU-006` Acceptance

1. **Human Accessibility & Assistive Technology Testing (Pending):** Automated contrast (`>= 7:1` computed across all 5 palettes + System OS light/dark), skip-link, keyboard Tab/Escape/`/` checks, 44px targets, 200% zoom, and 320px narrow reflow passed in headless Chrome; manual screen-reader verification (Orca/NVDA/VoiceOver), human keyboard-only walkthrough, cross-browser Safari/Firefox checks, and real OS forced-colors verification remain unverified. No real owner timing or WCAG 2.2 AAA certification is claimed.
2. **Offline Stub Bridge Only (Not Yet Wired to Live Backend):** Isolated browser tests run against the disposable `serve.py` / `preview_api.py` OPS/Iris-aligned stub bridge. Final integrated browser verification against Poppy's unified `v2_ops_integration/` ledger and Iris's live `v2_portfolio_read/` adapters (including direct parsing of Foxxe-MCP `fleet.toml` `3e69120` slots #10–#14) belongs to the subsequent Wave 12 reconciliation pass.
3. **Owner Usability Trial & Disposition Pending:** Owner 5-minute trial ([owner-walkthrough.md](owner-walkthrough.md)) and explicit disposition remain pending. Parent brief `briefs/RIALU-006.md` remains gated (`not-started`); no production rollout, main merge, or live authority grant is claimed.
