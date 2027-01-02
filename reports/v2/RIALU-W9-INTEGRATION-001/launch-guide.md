# RIALU-W9-INTEGRATION-001 — 5-Minute Launch, Check & Stop Guide

> **Boundary Notice:** Loopback-only (`127.0.0.1`), 100% synthetic data, strictly disposable SQLite DB in a private `0o700` temp dir, proposal-only DEC-001 (`state="proposal"`), read-only observations, zero live integrations, zero direct controls, and zero v1 router/static mounts. **Not completion of `RIALU-006`, `RIALU-003`, `RIALU-004`, or live release.**

---

## 1. Launch on Poppy (or Any Local Host)

Always unset `RIALU_DB`, `RIALU_DEMO_DB`, and `RIALU_WORKSPACE_DB` so the fail-closed launcher guarantees no real database can ever be referenced:

```bash
cd /home/Projects/rialu-wt-w9-integration-001
env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB \
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
  /tmp/rialu-w5-integration-001-venv/bin/python -m v2_workspace.app --host 127.0.0.1 --port 8770
```

Expected clean startup (zero `runpy` warnings):
```text
Rialú v2 unified standalone workspace running at http://127.0.0.1:8770/
Disposable SQLite DB: /tmp/rialu-workspace-xxxxxx/rialu_workspace_demo.db
Boundary: synthetic data only · proposal-only DEC-001 · read-only observation · zero live integrations or router mounts · Ctrl+C to stop.
```

### Port Troubleshooting (`EADDRINUSE`)
If port `8770` is already in use, the launcher **never kills existing processes, never silently switches ports, never leaks a temp dir or DB, and exits nonzero without a Python traceback**:
```text
ERROR: Requested loopback port 8770 on 127.0.0.1 is already in use (EADDRINUSE). No existing process was modified and the port was not silently changed. Stop the existing listener or retry with an available loopback port, e.g.: python3 -m v2_workspace.app --host 127.0.0.1 --port 8771 (or --port 0 for an OS-assigned loopback port).
```
Choose an explicit available loopback port (`8771`) or an OS-assigned ephemeral loopback port (`0`, which prints the exact bound URL immediately):
```bash
# Explicit alternate port:
env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB \
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
  /tmp/rialu-w5-integration-001-venv/bin/python -m v2_workspace.app --host 127.0.0.1 --port 8771

# Or OS-assigned ephemeral loopback port (prints actual http://127.0.0.1:<port>/):
env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB \
  CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \
  /tmp/rialu-w5-integration-001-venv/bin/python -m v2_workspace.app --host 127.0.0.1 --port 0
```
*Note: Non-loopback hosts (e.g., `--host 0.0.0.0`), invalid ports, existing DB files, symlinks, `..` traversal, `rialu.db`, or `RIALU_DB`/`RIALU_WORKSPACE_DB` env overrides are rejected fail-closed.*

---

## 2. Safe SSH Local Port Forward from Iris (Never Bind `0.0.0.0`)

Because the workspace strictly binds loopback (`127.0.0.1`) on Poppy, view it safely in a browser on **Iris** (or your workstation) using an **SSH local forward** (`-L`, loopback-only on both ends, no remote gateway ports):

```bash
# On Iris (replace 8771 with whichever port Poppy bound, e.g. 8770 or 8771):
ssh -N -L 127.0.0.1:8771:127.0.0.1:8771 poppy
```
Then open **`http://127.0.0.1:8771/`** in the browser on Iris. Press `Ctrl+C` in the SSH terminal when done to tear down the tunnel.

---

## 3. Five-Minute Verification Checklist (All 5 Views)

1. **Overview (`tab-overview`) & Palettes:** Confirm all 5 palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`), text scaling, orthogonal truth axes notice, and scoped counts (`Owner`: `3` machines / `2` open P04a findings; `Scoped Research Assistant`: `1` machine / `1` open P04a finding, zero `synth-host-beta`).
2. **Ideas (`tab-ideas`):** Capture a 1-sentence idea; search `CANARY-RESTRICTED-OWNER-NOTE-RIALU002` under `Owner` (found) vs `Scoped Research Assistant` (`0` matches, zero leakage); reopen deferred item.
3. **Research (`tab-research`):** Inspect competing notebook claims, name-only recall overlap notice, submit a DEC-001 proposal (confirms `state="proposal"`), and verify scoped Markdown/JSON exports exclude the restricted canary.
4. **Operations (`tab-operations`):** Inspect 4+1 fixture-validated adapters, AGY -> Codex handover checkpoint, held job proposal (`authority_conferred: 0`), and submit a durable P04a owner acknowledgement that survives clicking **Refresh Active View** (fresh SQLite reconstruction).
5. **Machines (`tab-machines`):** Confirm `synth-alpha-gpu1` stays `idle_reserved` (`Reservations Auto-Released: 0`), `synth-host-beta` missing sensors show `unknown`, and `synth-laptop-gamma` stale freshness marks availability `unknown`.

---

## 4. Clean Stop & Verification

Press **`Ctrl+C`** (or send `SIGTERM`) in the workspace terminal on Poppy:
- Server exits cleanly with code `0` and zero tracebacks.
- The private `/tmp/rialu-workspace-*` directory and disposable SQLite DB are automatically deleted.

*(Preserved standalone demos remain runnable independently via `python3 -m v2_ideas.demo_app --host 127.0.0.1 --port 8765` and `python3 -m v2_observations.demo --serve --port 8766`.)*
