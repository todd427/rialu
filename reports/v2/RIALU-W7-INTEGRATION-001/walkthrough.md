# RIALU-W7-INTEGRATION-001 — 5-Minute End-to-End Owner Walkthrough

> **Boundary Notice:** Loopback-only (`127.0.0.1`), 100% synthetic data, strictly disposable SQLite database owned and exclusively created by the workspace, proposal-only DEC-001 (`state="proposal"`), read-only observations, zero live host/Mnemos/Git calls, zero direct controls, and zero mounts into `main.py`, `routers/`, `static/`, `mcp_server.py`, or `ws_hub.py`. **Not completion of `RIALU-006`, `RIALU-003`, or `RIALU-004`.**

---

## 1. Launch Commands

### Unified Standalone Workspace (`v2_workspace`, Default Private Disposable Temp DB)
Ensure `RIALU_DB` is unset (the launcher fails closed if `RIALU_DB`, `RIALU_DEMO_DB`, or `RIALU_WORKSPACE_DB` is set so real/active databases can never be touched):

```bash
env -u RIALU_DB RIALU_TEST=1 TZ=UTC python3 -m v2_workspace.app --host 127.0.0.1 --port 8770
```

Expected startup output:
```text
Rialú v2 unified standalone workspace running at http://127.0.0.1:8770/
Disposable SQLite DB: /tmp/rialu-workspace-xxxxxx/rialu_workspace_demo.db
Boundary: synthetic data only · proposal-only DEC-001 · read-only observation · zero live integrations or router mounts · Ctrl+C to stop.
```

Open **`http://127.0.0.1:8770/`** in a local browser. Press **`Ctrl+C`** in the terminal to stop cleanly and automatically delete the private `0o700` temp directory and disposable SQLite DB.

*(Optional: pass `--db-path /tmp/my_fresh_ws_demo.db` only for a brand-new non-existent file inside `/tmp` without symlinks or `..` traversal if you wish to inspect the SQLite DB after shutdown. Existing files, symlinks, real paths, and env overrides fail closed without being opened.)*

### Preserved Existing Standalone Demos (Still Runnable Independently)
- **RIALU-002 Standalone Ideas & Research Demo:**
  ```bash
  env -u RIALU_DB RIALU_TEST=1 TZ=UTC python3 -m v2_ideas.demo_app --host 127.0.0.1 --port 8765
  ```
- **RIALU-005 Standalone Read-Only Observation Demo:**
  ```bash
  RIALU_TEST=1 TZ=UTC python3 -m v2_observations.demo --serve --port 8766
  ```

---

## 2. Five-Minute End-to-End Owner Walkthrough

### Minute 1 — Accessibility Controls, Five Palettes & Overview (`Overview` tab)
1. Press **`Tab`** immediately on page load to verify the visible **`Skip to main content`** link and `3px` focus outline.
2. Cycle **Colour Palette** across all five modes: `System`, `Light`, `Dark`, `Paper`, and `Contrast`.
3. Change **Text Size** (`100%` -> `125%` -> `150%`) and verify clean responsive reflow with zero clipped controls.
4. Inspect the **Overview** tab:
   - Verify the **Orthogonal Truth Axes** banner separating **Observed Liveness**, **Scientific Verdict**, and **Decision Proposals** (`state="proposal"` pending private owner approval).
   - Confirm scoped summary metrics (`3` synthetic machines, `2` open P04a dry-run findings, pending DEC-001 proposals, and active/stale observed work).

### Minute 2 — Idea Capture, Scoped Search & Deferred Revisit (`Ideas` tab)
1. Use `ArrowRight` on the tab bar (or click **Ideas**) to switch views.
2. Submit a one-sentence idea **without** entering a working title, project, repo, or machine -> confirm it persists immediately with a derived display title and stable `ide_...` UID.
3. In **Scoped Search**, search for `CANARY-RESTRICTED-OWNER-NOTE-RIALU002` under **`Owner`** -> visible.
4. Switch **Synthetic Access Scope** to **`Scoped Research Assistant`** and re-run the same search -> **`Visible matches: 0`**, zero restricted snippets, zero count leakage.
5. Switch back to **`Owner`** and activate **Reopen** on the deferred idea in the **Deferred Revisit Queue** -> confirm reopening succeeds while keeping prior DEC-001 proposal history intact.

### Minute 3 — Research Notebook, Contradictions, Recall & Proposal-Only Decisions (`Research` tab)
1. Switch to **Research** and inspect the seeded investigation notebook (`Offline Notebook Indexing Memory`):
   - Verify competing claims from `synth-assistant-alpha` and `synth-assistant-beta` remain preserved alongside `alpha`'s v2 revision.
   - Verify missing evidence (`mnemos:synth:archived-2024-baseline` and NVMe write-amplification gap) stays visible and `Commercial Assessment` shows `Not provided (optional)`.
   - Inspect **Synthetic Related-Record Recall** and confirm `Offline Notebook Indexing Memory` is flagged **`Name-Only Overlap — Never Auto-Merged`**.
2. Navigate the 5-choice radio group (`Create`, `Extend Existing`, `Investigate Further`, `Defer`, `Abandon`) with keyboard arrows and submit a proposal -> verify it records **`state="proposal"` / `pending_private_owner_approval`** with zero infrastructure provisioning.
3. Switch scope to **`Scoped Research Assistant`** and click **Export Scoped Markdown** and **Export Scoped JSON** -> verify `CANARY-RESTRICTED-OWNER-NOTE-RIALU002` is completely absent.

### Minute 4 — Operations, 4+1 Adapters, Handovers & Durable P04a Acknowledgements (`Operations` tab)
1. Switch to **Operations** under **`Owner`**:
   - Inspect **Observed Runs & Sessions** across `synth-host-alpha`, `synth-host-beta`, and `synth-laptop-gamma` showing distinct activity states (`progressing`, `waiting`, `idle`, `stale`, `unknown`), freshness age, and orthogonal `execution_state` vs `scientific_verdict`.
   - Inspect **4+1 Fixture-Validated Adapters** (`agy`, `codex`, `claude_code`, `mcode`, `synth_lab_agent`), all labelled `fixture_validated (installed: no)` with controls strictly `held_proposal_only` or `unsupported`.
   - Inspect the AGY -> Codex handover checkpoint and held retry proposal (`state: held`, `authority_conferred: 0`).
2. Under **P04a Dry-Run Findings**, select the `synth-host-alpha` finding and submit a durable owner acknowledgement -> click **Refresh Active View** (which opens a fresh SQLite connection and reconstructs P04a state via `P04aDryRunDetector.from_db`) and confirm the acknowledgement persists with `Notifications: 1` (zero duplicate alerts).
3. Switch scope to **`Scoped Research Assistant`** -> confirm `synth-host-beta` findings, sessions, and counts disappear cleanly (zero cross-scope leakage). Switch to **`Read-Only Public-Safe Viewer`** and attempt an acknowledgement -> confirm `role="alert"` HTTP `403` error and zero mutation.

### Minute 5 — Machines, P06a Teas Telemetry & Clean Shutdown (`Machines` tab)
1. Switch to **Machines** under **`Owner`**:
   - On `synth-host-alpha`: verify `synth-alpha-gpu1` displays **`idle_reserved`** with **`Reservations Auto-Released: 0`** (never auto-released despite open P04a finding).
   - On `synth-host-beta`: verify missing sensors display **`unknown`** (never `0`/`idle`) and throttle delta reports **`counter reset (unknown)`**.
   - On `synth-laptop-gamma`: verify **`Freshness: stale`** marks free cores/RAM/GPU occupancy **`unknown`**.
   - Review the **Per-Source P04a Observation Coverage** table (`docker_containers` on `synth-host-beta` = `denied` / effective `unknown`).
2. Return to the terminal and press **`Ctrl+C`**. Verify the server exits cleanly and the private `/tmp/rialu-workspace-*` directory has been deleted automatically.

---

## 3. Limitations & Manual Accessibility Disclosure
- Automated tests verify semantic landmarks, skip link, keyboard tablist navigation, explicit form labels, `3px` focus outlines, responsive reflow, and WCAG 2.1 contrast ratios across all five palettes.
- **No WCAG 2.2 AAA claim is made** without manual screen-reader (NVDA/VoiceOver/Orca) and human assistive-technology testing, which remains deferred to `RIALU-006`.
- Zero live host/Mnemos/Git/SSH/PTY/Teas calls, zero privileged approvals, and zero production router mounts exist in this workspace.
