# RIALU-006-UX-003 — 5-Minute Owner Walkthrough

**Scope:** Guided interactive review of the two-mode **Command console + System** candidate on isolated loopback preview (`ops-preview/0.1` synthetic fixtures only; `authority_conferred = 0`; zero live credentials, probes, or production mutations).

---

## Launch (30 seconds)

On **Tulip** in `/home/Projects/rialu-wt-006-ux-003`:
```bash
unset RIALU_DB RIALU_DEMO_DB RIALU_WORKSPACE_DB
CUDA_VISIBLE_DEVICES="" TZ=UTC python3 ux/rialu-006-ops/serve.py --host 127.0.0.1 --port 8774 --port-fallback
```

From your workstation:
```bash
ssh -N -L 8774:127.0.0.1:8774 <user>@tulip
```
Open `http://127.0.0.1:8774/` in your browser.

---

## Minute 1 — Two-Mode Shell & Command Console Action Queue
1. Verify the primary header contains **only two primary modes**: **Command console** (default) and **System**, plus Search, 5-palette selector, `Incoming`, `+ Start work`, and `Settings`.
2. On **Command console → Action queue**, confirm the header reports **unresolved brief actions** (`9`), distinct from scoped project totals (`168`), and **Programme** → `Aire` lists `Aire`, `ASM Core`, `Aire-Python`, `Aire Studio`, and `Mini-Aire`.
3. Click **`Review & approve →`** on `DEMO-AUTHORITY` (1 click). Confirm the offline-scope warning (`NEVER clears downstream gates`), record a bounded demo acceptance, then click **Reopen for review** and verify the immutable history shows 2 events. Press `Escape` to verify focus returns.
4. Click **`Resolve / plan fix →`** on blocked brief `DEMO-SCALE`: confirm there is **no Accept button** (blocked/failed verdicts are immutable). Click **Start corrective follow-on**, click **Cancel**, and verify the queue count did **not** drop. Re-open and submit to see the atomic follow-on receipt (`status: held`) open the linked session.

## Minute 2 — Active & Ready Sessions, Incoming Handoffs & Auth Holds
1. Open **Command console → Active & ready** to see in-progress/ready briefs, **Simulated preview sessions**, **Observed existing work** (`native_session_ref: null`, strictly separate from simulated IDs), held work intents, and **P04a alerts** (observation-only; zero cleanup buttons).
2. Open `DEMO-002` (MCode) and try resuming: verify headless MCode resume is **held** with handoff guidance.
3. Click **`Discover session`** on observed existing work: confirm Rialú refuses to attach an indiscriminate `latest` session.
4. Click **`Incoming`** in the topbar to preview a chat handoff draft (`Send it to Rialú`) with Rose disabled by policy and no forced repo creation.

## Minute 3 — System: Work Log, Projects (4 Views) & Machines Telemetry
1. Click **System** in the primary nav. Confirm all **8 System categories** are immediately accessible (`Work log`, `Projects`, `Machines`, `Deployments`, `Sentinel`, `Budget & APIs`, `Mnemos`, `MCP`).
2. **Work log:** Check the 5 rolling KPI cards and inline SVG **Build Activity** chart (`30d / 90d / 1y`, zero CDN), download `Worklog CSV` / `Commits CSV`, and click **`+ Log session`** to add and delete a preview entry.
3. **Projects:** Click the **Divergence** tiles (`Stale-active`, `No trigger`, `Narrative-stale`, `Healthy`), switch across **Cards / List / Kanban / Timeline** (note Timeline uses `started_at` with provenance, not `created_at`), expand `Rialú` to inspect its per-project commit graph & milestones, and confirm untracked GitHub repo adoption / repo creation are visibly held.
4. **Machines:** Verify all 7 Firstlight floral hosts, **Lily**'s dual-GPU per-die display (`scalar max = 88%`, never mean), **Daisy**'s `Temp: Unknown (≠ 0)`, **Lava**'s intermittent-by-design notice, **Rose**'s policy exclusion, observed Claude/tmux/repo tables, and **`Coders & sign-ins`** (provider-owned / Taisce references only — zero password/API-key inputs).

## Minute 4 — System: Deployments, Sentinel, Budget & APIs, Mnemos & MCP
1. **Deployments:** Confirm Fly.io & Railway infrastructure services, the honest `DEF-DB-01` deploy-history provenance note, and the explicit **Fónamh boundary banner** (customer & production release operations belong exclusively to Fónamh).
2. **Sentinel:** Filter events by threat score (`≥ 80`) and verify all IPs are RFC 5737 synthetic TEST-NET addresses (`192.0.2.x`, `198.51.100.x`, `203.0.113.x`) with admin settings held.
3. **Budget & APIs:** Confirm all 5 EUR platform cost cards sum accurately to `Total all-in (€115.70)`, inspect **Suim spend rollups** (`USD/hr` vs `cost_limit_hr` with `over_budget` flag), and optionally paste `input_tokens,output_tokens\n500000,100000` into the preview CSV parser to see `Total all-in` stay reconciled.
4. **Mnemos:** Search `Lily` to see scoped memory hits.
5. **MCP:** Confirm **14 manifest entries** (vs 6 legacy `routers/mcp_status.py`), click **Client aliases** to verify `ainm-ay` and `ainm3` reconcile to **1** Ainm deployment, click **Local mesh** for Timire, and click `Check all (held)` to confirm zero blind probes (`authority_conferred = 0`).

## Minute 5 — Palettes, Scope Isolation, Keyboard & Narrow Viewport
1. Switch through all **5 palettes** (`System`, `Light`, `Dark`, `Paper`, `Contrast`) from the header selector and reload to confirm persistence.
2. Press `/` while in System mode to confirm global search focuses cleanly (`DEF-UI-02` fixed).
3. Open **Settings**, switch scope to **Scoped contributor / assistant**, and verify restricted canary records disappear across Command console, System Work log/Projects, Mnemos search, and CSV exports.
4. Resize the browser to **~1000px** split-pane and **320px** mobile width to verify visible 44px action buttons and zero horizontal scrolling.
5. Press `Ctrl+C` in the Tulip terminal to stop cleanly and delete the disposable preview state directory.
