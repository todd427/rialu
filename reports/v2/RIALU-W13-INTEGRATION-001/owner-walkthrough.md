# Rialú Wave 13 — Unified Command Console & System Owner Walkthrough (Preliminary G0–G3)

> **Boundary Notice:** Offline, CPU-only, disposable synthetic qualification build ONLY. Zero live fleet data, zero real provider credentials/logins, zero real dispatch (`authority_conferred = 0`, `dispatch_performed = false`). **G4 final security integration is HELD** pending owner release of corrected Poppy (`RIALU-OPS-002`) and Iris (`RIALU-CODER-003`) branches (24 known security probes remain intentionally RED on this immutable W12 base).

---

## 1. Launch on Tulip (Unique Safe Loopback Port `8783`)

From `/home/Projects/rialu-wt-w13-integration-001` on **Tulip**:

```bash
cd /home/Projects/rialu-wt-w13-integration-001
env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB -u RIALU_002_DB \
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
  python3 -W error::RuntimeWarning -m v2_w13_integration.app --host 127.0.0.1 --port 8783
```

- **Fail-clear port guard:** If port `8783` is already occupied, the launcher exits `1` with a clear `EADDRINUSE` error without touching the existing process or silently changing ports. Pass `--port 8784` (or `--port 0`) if needed.
- **Local URL on Tulip:** `http://127.0.0.1:8783/`
- **Canonical APIs:** `http://127.0.0.1:8783/api/ops/health` · `http://127.0.0.1:8783/api/system/overview`

### SSH Tunnel from Owner Workstation
```bash
ssh -N -L 8783:127.0.0.1:8783 <user>@tulip
```
Then open `http://127.0.0.1:8783/` in your local browser.

### Clean Stop Procedure
Press `Ctrl+C` (`SIGINT` or `SIGTERM`) in the terminal running the launcher. The server exits cleanly with code `0` and automatically deletes its private temporary SQLite ledger, read-only portfolio fixture DB, and fake-executor sandbox directory.

---

## 2. Five-Minute Owner Walkthrough

1. **Command Console (Default Action-First View):**
   - Lands directly on **Command console → Action queue** (`11` unresolved brief actions across `172` scoped OPS-ledger synthetic projects — counts kept strictly distinct).
   - Filter **Programme → Aire** to confirm all 5 Aire-family projects (`Aire`, `ASM Core`, `Aire-Python`, `Aire Studio`, `Mini-Aire`).
   - Click **Review & decide →** on `BRF-RIALU-W9-001`, record a demo `Accept offline scope only`, observe the SQLite receipt UID (`authority_conferred = 0`), then click **Reopen for review (new event)** (A1 append-only history).
   - Open blocked brief `BRF-AIRE-SCALE-001`: confirm acceptance is unavailable (`403` fail-closed), click **Start corrective follow-on (atomic A3)**, test **Cancel** (attention count stays `11`), then submit a follow-on (`codex` on `🌺 Poppy`; confirm `🌹 Rose` is disabled by policy).

2. **Active & Ready Sessions, Auth & Fake Executor:**
   - Open **Command console → Active & ready** to see **Simulated preview sessions** strictly separated from **Observed real-equivalent sessions** (A2, `simulated_mixed_into_real = false`, unknown native IDs stay `null`).
   - Open `BRF-AIRE-EDU-001` (MCode) and try to resume → explicitly **HELD** (unqualified headless native resume).
   - Open `BRF-COTHU-001` (AGY on Poppy) → launch demo simulation → click **Simulate turn complete (FakeBinaryExecutor)** to see real redacted NDJSON events persisted in SQLite, then try **Cross-coder handoff** to Codex on Iris.
   - Click **Incoming (2)** in the top bar to preview editable chat handoffs, or **+ Start work** to stage standalone held work intents.

3. **System Mode — All 8 Categories Wired to Iris's Read-Only `PortfolioReadService`:**
   - Click **System** in the top navigation bar (strictly two primary modes: **Command console** and **System**).
   - Step through all **8 categories**:
     1. **Work log:** SVG Build Activity chart (`30d` / `90d` / `1y`), worklog table, CSV exports, explicitly held write buttons.
     2. **Projects:** `8` PortfolioReadService census projects (honestly distinguished from the `172`-project OPS scale fixture — zero fake live records), Cards / List / Kanban / Timeline (`started_at` provenance, never `created_at`), divergence filter, CSV export.
     3. **Machines:** All **7 Firstlight floral hosts** (`🌼 Daisy`, `🪻 Iris`, `🌹 Rose` policy-excluded, `🌋 Lava` intermittent/stale normal, `🪷 Lily` dual-GPU scalar max = `88%` never mean, `🌺 Poppy`, `🌷 Tulip` absent/unknown ≠ `0`), P06a `CoderAdapterPlanner` recommendation, and **Coders & sign-ins** driving `/api/ops/auth-intents` (zero password inputs).
     4. **Deployments:** Fly.io/Railway infrastructure monitoring with explicit **Fónamh non-coupling notice**.
     5. **Sentinel:** RFC 5737 synthetic TEST-NET IPs, score filters, CSV export, held admin settings.
     6. **Budget & APIs:** Reconciled EUR platform sum, offline stateless CSV preview parser (`writes_performed = 0`), Suim USD/hr rollups, API registry (key refs only).
     7. **Mnemos:** Collection composition and server-scoped read-only search (e.g. search `Aire`).
     8. **MCP:** Iris's exact evidence-based reconciliation — **14** logical servers (`fleet.toml@3e69120`), **15** evidenced deployments (including separated Ainm Sprite trial `dep_sprite_ainm-trial`), **6** legacy v1 entries / **8** missing, `ainm-ay` evidenced vs `ainm3` explicitly flagged `unevidenced` and NOT conflated, local Timire mesh `unprobeable_from_cloud`, **`0` live probes**.

4. **Palettes, Scope Isolation & Keyboard Navigation:**
   - Switch across all **5 palettes** (`System`, `Light`, `Dark`, `Paper`, `Contrast`) from the top bar or **Settings** (including `200%` text scale and compact density).
   - In **Settings → Server-enforced preview scope**, switch to **Scoped contributor (`restricted_contributor`)** → attention drops `11 → 10`, projects `172 → 171`, and `CANARY-RESTRICTED-OPS-PREVIEW-991` disappears completely across Command console, System, deep links (`403`), and exports.
   - Press `/` (or `Ctrl+K`) from either mode to jump to global search, and `Escape` to close any drawer with focus restoration.
