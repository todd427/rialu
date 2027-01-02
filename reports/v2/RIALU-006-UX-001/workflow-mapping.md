# RIALU-006-UX-001 — Workflow & Terminology Mapping (W7 & v1/Faire → Prototype → Full RIALU-006)

**Audited inputs:**
- W7 candidate (`7c604ea6:v2_workspace/workspace_ui.html`, `v2_workspace/fixtures.py`)
- Legacy v1/Faire capability inventory (`7c604ea6:v2_records/capability_inventory.py`, `docs/v2-capability-audit-2026-12-24.md`, `static/index.html`)
- Target specification (`docs/rialu-prd-v2.md`, `briefs/RIALU-006.md`)

---

## 1. Jargon Removal & Human Terminology Mapping

| W7 / Internal Implementation Label | New Prototype User-Facing Label | Where Technical Proof Lives |
| --- | --- | --- |
| `Unified Standalone Workspace Candidate` | `Rialú` + subtle pill `Demo data • no live controls` | Settings / About disclosure |
| `DEC-001 state="proposal" / pending_private_owner_approval` | `Proposal — awaiting private approval` | Decision detail `<details>Evidence & provenance</details>` |
| `authority_conferred = 0` / `held_proposal_only` | `Held proposal (not dispatched)` | Run / Decision detail disclosure |
| `P04a Dry-Run Findings (Zero Auto-Intervention)` | `Unattended workload alerts` (observation-only) | Alert detail `<details>Detection signals & coverage</details>` |
| `Orthogonal Truth Axes: Observed Liveness ≠ Scientific Verdict ≠ Execution State` | Three clean columns/fields: **Activity**, **Execution**, **Result** | Run detail explanation + disclosure |
| `4+1 Fixture-Validated Adapters (installed_client_qualified = false)` | `Assistant / Tool` column (`Claude Code`, `Codex`, `AGY`, `MCode`) | Run detail `<details>Tool & adapter provenance</details>` |
| `Synthetic Access Scope` (prominent top bar) | `View as` role switcher inside Settings + quiet footer indicator | Settings dialog with explicit "UI preview only, not production security" note |
| `Name-Only Overlap — Never Auto-Merged` | `Same name, different topic (not linked)` | Related records card in Research |
| `synth-host-alpha`, `synth-host-beta`, `synth-laptop-gamma` | Fictional floral demo hosts: **Clover**, **Heather**, **Bramble**, **Thistle** (explicitly labelled sample telemetry) | Machine detail `<details>Host telemetry provenance</details>` |
| `counter reset (unknown)` / `null` sensor | `Unknown (sensor unavailable)` / `Unknown (counter reset)` — strictly distinct from `0` | Machine detail sensor table |
| `Reservations Auto-Released: 0` | `Reserved — held for active research (never auto-released)` | Machine GPU row & placement explanation |

---

## 2. Navigation & Workflow Mapping

| Legacy v1 / Faire / W7 Surface | Prototype (`ux/rialu-006/`) Surface | Status in Prototype | Full `RIALU-006` / v2 Target |
| --- | --- | --- | --- |
| W7 `Overview` + Faire Attention Banner | **Home** (`#/home`): Needs attention, Completed awaiting review, Active runs, Next actions, Compact fleet | **Implemented (fixture)** | Live review cursor + change feed (`RIALU-006`/`007`) |
| v1 `Projects` tab (cards/list/kanban/timeline) + Faire Project Cards | **Projects** (`#/projects`, `#/projects/<id>`): Search, Status/Machine/Attention filters, brief title + ID, historical research/decisions/results | **Implemented (fixture)** | Multi-repo provisioning, constellations, live commit graphs (`003`/`006`) |
| W7 `Ideas` tab | **Ideas** (`#/ideas`) + global `+ New idea`: 1-sentence capture, draft persistence, defer/reopen queue, optional details | **Implemented (fixture)** | Durable SQLite + MCP capture (`002`/`004`) |
| W7 `Research` tab + Faire Context/Mnemos slide-out | **Research** (`#/research`, `#/research/<id>`): Master-detail notebook, hypotheses, contributions, contradictions, missing evidence, non-merged recall, scoped Markdown/JSON export, proposal entry | **Implemented (fixture)** | Live Mnemos/Git connectors + cross-provider MCP (`002`/`004`) |
| W7 `Operations` tab + v1 Worklog/Sessions | **Operations** (`#/operations`, `#/operations/run/<id>`, `#/operations/alert/<id>`): Separate Activity/Execution/Result, freshness, handovers, held proposals, unattended alerts + synthetic ack/expected-work exception | **Implemented (fixture)** | Live agent heartbeats, P04a durable ledger (`005`/`006`) |
| W7 `Machines` tab + v1 `Machines` + Timire P06a spec | **Machines** (`#/machines`, `#/machines/<id>`): Floral demo hosts, explicit Unknown vs 0, per-GPU VRAM/thermal/reservations, interactive placement recommendation helper (distinct from reservation/approval/dispatch) | **Implemented (fixture)** | Live Teas telemetry + Timire P06a parity (`005`/`008`) |
| Faire `Decisions` tab + W7 inline proposal form | **Decisions** (`#/decisions`, `#/decisions/<id>`): Proposal-only queue, filtered history, defer/reopen, evidence & negative-result handling, no approve/execute | **Implemented (fixture)** | Private control plane signed approval (`007`/`008`) |
| v1 `Budget & APIs`, `Deployments`, `Sentinel`, `MCP` | Deferred (documented in Settings / Scope note; not needed in core daily research prototype) | **Deferred** | Infrastructure & recovery summaries (`COST-001` / `RIALU-006`) |
| v1 Terminal popout / Faire `kill_process` / `cc-session` | Intentionally excluded; unavailable live controls visibly explained | **Isolated / Deferred** | Private control console (`RIALU-008` / `RIALU-000`) |
| v1 4 themes (`dark/light/slate/terminal`) → W7 5 palettes | **5 Palettes** (`System`, `Light`, `Dark`, `Paper`, `Contrast`) + Text size (`100%–200%`) + Density, persisted in `localStorage` | **Implemented & verified** | Shared token package across hosted + private UI (`RIALU-006`) |
