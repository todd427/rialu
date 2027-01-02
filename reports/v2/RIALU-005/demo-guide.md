# RIALU-005 — Standalone Read-Only Local Demo Guide

This guide explains how to run and inspect the bounded Wave 7 standalone local demonstration implemented in [`v2_observations/demo.py`](../../../v2_observations/demo.py) and [`v2_observations/fixtures.py`](../../../v2_observations/fixtures.py).

## Safety & Scope Guarantees
- **100% synthetic data:** Uses disposable temporary SQLite storage and synthetic hosts (`synth-host-alpha`, `synth-host-beta`, `synth-laptop-gamma`), synthetic projects, and synthetic repo SHAs.
- **Strictly read-only:** Zero control actions, zero live process/Docker/Podman/SSH/PTY/Teas calls, and zero HTTP/WS/MCP route mounting in `main.py` or `mcp_server.py`.
- **Loopback-only optional server:** `--serve` refuses non-loopback bind addresses and serves `GET /` (HTML) and `GET /state.json` (redacted JSON) only.

## Quick Start

### Option 1 — Generate a Self-Contained Static HTML File
```bash
cd /home/Projects/rialu-wt-005
RIALU_TEST=1 TZ=UTC /tmp/venv-rialu-w4-integration-001/bin/python -m v2_observations.demo --output /tmp/rialu_005_demo.html
```
Open `/tmp/rialu_005_demo.html` in any browser (no network or running backend required).

### Option 2 — Serve Locally on Loopback (`127.0.0.1`)
```bash
cd /home/Projects/rialu-wt-005
RIALU_TEST=1 TZ=UTC /tmp/venv-rialu-w4-integration-001/bin/python -m v2_observations.demo --serve --port 8765
```
Visit `http://127.0.0.1:8765/` (or inspect `http://127.0.0.1:8765/state.json`), then press `Ctrl-C` to stop.

## What the Demo Shows
1. **Concurrent Runs & Sessions tab:**
   - Three concurrent runs on `synth-host-alpha` for `Synth Project Alpha`, a view-only external session on `synth-host-beta` with weak slug-only attribution (`confidence: unknown`) and unknown degraded adapter version, and a travelling laptop session on `synth-laptop-gamma`.
   - Distinct status badges + words for all five operational activity states: **Progressing**, **Waiting for input**, **Idle**, **Stale**, and **Unknown**.
   - Expandable lineage & uncertainty drawers showing unique terminal names, process generations, repository provenance, and orthogonal `execution_state` vs `scientific_verdict`.
2. **Adapters (4+1) tab:**
   - Google Antigravity (`agy`), OpenAI Codex (`codex`), Anthropic Claude Code (`claude_code`), MiniMax MCode (`mcode`), plus the dynamically registered fifth adapter (`synth_lab_agent`).
   - Explicit `fixture_validated (installed: no)` qualification label and per-capability split between `observation_only`, `held_proposal_only`, and `unsupported`.
3. **Handover & Retries tab:**
   - AGY -> Codex scoped handover checkpoint retaining one brief, one run, and one attempt, with outstanding gates, permitted changes, preserved evidence, and explicit note that model turn end never implies scientific success.
   - Explicit retry attempt (`#2`) linked to an inert held `v2_job_proposals` (`state: held`, `authority_conferred: 0`).
4. **Machines & P06a Telemetry tab:**
   - `synth-host-alpha`: per-class CPU cores (`performance` + `efficiency`), RAM/scratch, throttle deltas, manual notebook workload, active GPU 0, and **idle reserved GPU 1** (`idle_reserved`, never auto-released).
   - `synth-host-beta`: missing CPU/GPU sensors (`unknown`, never `0`/`idle`) and monotonic throttle **counter reset** (`delta unknown`).
   - `synth-laptop-gamma`: **stale** telemetry (>120s age) causing availability to report `unknown`.
5. **P04a Dry-Run Findings tab:**
   - Two explainable findings across two hosts (Docker one-shot browser container with grouped child process; standalone orphan host worker with departed launcher and missed checkpoints), acknowledgement status, and per-source coverage table (`docker_containers` denied -> `unknown`).
   - Progressing multi-day experiment and registered Podman service stay clear.

## Keyboard & Accessibility Walkthrough
- Press `Tab` immediately on page load to reveal and activate the **Skip to main content** link.
- Use `Tab` to reach the view tabs (`role="tablist"`), then `ArrowRight` / `ArrowLeft` or `Enter` / `Space` to switch panels; updates announce via `aria-live="polite"`.
- Use the **Toggle high-contrast mode** button (`aria-pressed`) and session activity filter buttons (`All`, `Progressing`, `Waiting`, `Idle`, `Stale`, `Unknown`).
- Expand session lineage drawers with `Enter` / `Space` (`aria-expanded` / `aria-controls`).
- Shared UI integration and manual WCAG 2.2 AAA qualification remain explicitly deferred to `RIALU-006`.
