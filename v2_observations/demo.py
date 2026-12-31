"""
v2_observations/demo.py — Standalone read-only local demonstration for RIALU-005 (G7).

100% synthetic data on a disposable SQLite database, zero live host probes,
zero control endpoints, and zero FastAPI/WS/MCP route mounting.

Accessibility design (bounded local demo; shared UI integration and manual
WCAG 2.2 AAA qualification are explicitly deferred to RIALU-006):
- Semantic HTML5 landmarks (`header`, `nav`, `main`, `section`, `footer`)
  with a skip-to-content link.
- Keyboard-operable section tabs, status filters, high-contrast theme toggle,
  and expandable detail panels (`button`, `aria-pressed`, `aria-expanded`,
  `aria-controls`, `aria-live="polite"`, visible 3px `:focus-visible` ring).
- Status icons paired with explicit status words (`progressing`, `waiting`,
  `idle`, `stale`, `unknown`, `open`, `acknowledged`, `idle_reserved`) — never
  color alone.
- Responsive reflow layout safe at 320px viewport / 400% browser zoom with
  no horizontal clipping.

Usage:
    # Generate self-contained read-only HTML file from disposable SQLite:
    RIALU_TEST=1 TZ=UTC python -m v2_observations.demo --output /tmp/rialu_005_demo.html

    # Or serve locally (read-only loopback 127.0.0.1 only):
    RIALU_TEST=1 TZ=UTC python -m v2_observations.demo --serve --port 8765
"""

from __future__ import annotations

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from typing import Any, Optional

import db as db_mod
from v2_observations.fixtures import build_synthetic_demo_bundle

_ACTIVITY_BADGE: dict[str, tuple[str, str, str]] = {
    "progressing": ("▶", "Progressing", "status-progressing"),
    "waiting": ("⏸", "Waiting for input", "status-waiting"),
    "idle": ("○", "Idle", "status-idle"),
    "stale": ("⏱", "Stale", "status-stale"),
    "unknown": ("?", "Unknown", "status-unknown"),
    "exited": ("■", "Exited", "status-exited"),
}


def build_demo_state(*, disposable_db_path: Optional[Path] = None) -> dict[str, Any]:
    """Build the complete synthetic read-only demo state using a disposable SQLite DB."""
    prev_db_env = os.environ.get("RIALU_DB")
    tmp_dir_ctx = None
    try:
        if disposable_db_path is None:
            tmp_dir_ctx = tempfile.TemporaryDirectory(prefix="rialu_005_demo_")
            db_path = Path(tmp_dir_ctx.name) / "demo_disposable.db"
        else:
            db_path = Path(disposable_db_path)
            db_path.parent.mkdir(parents=True, exist_ok=True)
        os.environ["RIALU_DB"] = str(db_path)
        db_mod.init_db(include_v2=True)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                state = build_synthetic_demo_bundle(conn)
            return state
        finally:
            conn.close()
    finally:
        if prev_db_env is None:
            os.environ.pop("RIALU_DB", None)
        else:
            os.environ["RIALU_DB"] = prev_db_env
        if tmp_dir_ctx is not None:
            tmp_dir_ctx.cleanup()


def _badge_html(state_key: str) -> str:
    icon, label, css_cls = _ACTIVITY_BADGE.get(state_key, ("?", state_key, "status-unknown"))
    return (
        f'<span class="badge {css_cls}" role="status">'
        f'<span aria-hidden="true">{escape(icon)}</span> '
        f"<span>{escape(label)}</span></span>"
    )


def render_demo_html(state: dict[str, Any]) -> str:
    """Render a self-contained, keyboard-operable, read-only HTML5 demo page."""
    obs = state["observations"]
    counts = obs["counts"]
    sessions = obs["sessions"]
    adapters = state["adapters"]
    handovers = state["handovers"]
    retry = state["retry_example"]
    p04a = state["p04a"]
    telemetry = state["telemetry"]

    # Sessions cards
    session_cards: list[str] = []
    for idx, s in enumerate(sessions):
        act = s["activity_state"]
        prov = s.get("repo_provenance")
        prov_text = (
            f"{prov['repository_full_name']} @ {prov['revision_sha'][:10]} ({prov['branch_name']})"
            if prov and prov.get("verified")
            else "Unverified / unavailable"
        )
        attr = s["attribution"]
        prog = s["progress"]
        detail_id = f"session-detail-{idx}"
        unc_html = "".join(f"<li>{escape(str(u))}</li>" for u in s.get("uncertainty_notes", []))
        if not unc_html:
            unc_html = "<li>None recorded</li>"
        session_cards.append(
            f"""
            <article class="card session-card" data-activity="{escape(act)}">
              <div class="card-head">
                <div>
                  <h3>{escape(s['safe_summary'])}</h3>
                  <p class="meta">Host: <strong>{escape(s['process_identity']['machine_alias'])}</strong>
                    &middot; Adapter: <code>{escape(s['adapter_id'])} {escape(str(s['adapter_version'] or 'unknown'))}</code>
                    &middot; Mode: <span>{escape(s['session_mode'])}</span></p>
                </div>
                {_badge_html(act)}
              </div>
              <dl class="kv-grid">
                <div><dt>Observed liveness</dt><dd>{escape(s['observed_liveness'])} ({escape(s['freshness_status'])})</dd></div>
                <div><dt>Progress</dt><dd>{escape(prog['display'])}</dd></div>
                <div><dt>Execution state</dt><dd>{escape(s['execution_state'])}</dd></div>
                <div><dt>Scientific verdict</dt><dd>{escape(s['scientific_verdict'])}</dd></div>
                <div><dt>Attribution</dt><dd>{escape(attr['confidence'])} (Run: <code>{escape(str(attr['run_uid'] or 'none'))}</code>)</dd></div>
                <div><dt>Repo provenance</dt><dd>{escape(prov_text)}</dd></div>
              </dl>
              <button type="button" class="toggle-btn" aria-expanded="false" aria-controls="{detail_id}">
                Show lineage &amp; uncertainty details
              </button>
              <div id="{detail_id}" class="details-panel" hidden>
                <p><strong>Terminal name:</strong> <code>{escape(s['terminal_name'])}</code>
                  &middot; <strong>Process generation:</strong> <code>{escape(s['process_identity']['process_generation'])}</code>
                  &middot; <strong>Last observed UTC:</strong> <code>{escape(s['last_observed_at_utc'])}</code></p>
                <p><strong>Waiting for input:</strong> {escape(str(s['waiting_for_input']))}
                  &middot; <strong>Model turn ended:</strong> {escape(str(s['model_turn_ended']))}</p>
                <p><strong>Uncertainty notes:</strong></p>
                <ul>{unc_html}</ul>
              </div>
            </article>
            """
        )

    # Adapter rows
    adapter_rows: list[str] = []
    for aid, prof in adapters.items():
        ro_caps = [k for k, v in prof["capabilities"].items() if v["execution_mode"] == "observation_only"]
        held_caps = [k for k, v in prof["capabilities"].items() if v["execution_mode"] == "held_proposal_only"]
        unsup_caps = [k for k, v in prof["capabilities"].items() if v["execution_mode"] == "unsupported"]
        adapter_rows.append(
            f"""
            <tr>
              <th scope="row">{escape(prof['display_name'])} (<code>{escape(aid)}</code>)</th>
              <td>{escape(str(prof['declared_version']))} ({escape(prof['version_status'])})</td>
              <td>{escape(prof['qualification_scope'])} (installed: no)</td>
              <td>{escape(', '.join(ro_caps))}</td>
              <td>{escape(', '.join(held_caps) or 'none')}</td>
              <td>{escape(', '.join(unsup_caps) or 'none')}</td>
            </tr>
            """
        )

    # Handovers
    handover_cards: list[str] = []
    for cp in handovers:
        gates = "".join(f"<li>{escape(g)}</li>" for g in cp["outstanding_gates"])
        changes = "".join(f"<li><code>{escape(p)}</code></li>" for p in cp["permitted_changes"])
        notes = "".join(f"<li>{escape(n)}</li>" for n in cp["uncertainty_notes"])
        handover_cards.append(
            f"""
            <article class="card">
              <h3>Handover {escape(cp['handover_uid'])}: {escape(cp['from_adapter_id'])} &rarr; {escape(cp['target_adapter_id'])}</h3>
              <p>{escape(cp['checkpoint_summary'])}</p>
              <dl class="kv-grid">
                <div><dt>Brief revision</dt><dd><code>{escape(cp['brief_revision_uid'])}</code></dd></div>
                <div><dt>Continuing run / attempt</dt><dd><code>{escape(cp['run_uid'])}</code> / <code>{escape(cp['attempt_uid'])}</code></dd></div>
                <div><dt>Model turn ended</dt><dd>{escape(str(cp['model_turn_ended']))}</dd></div>
                <div><dt>Scientific verdict</dt><dd>{escape(cp['scientific_verdict'])} (never inferred from turn end)</dd></div>
              </dl>
              <div class="split-list">
                <div><strong>Outstanding gates</strong><ul>{gates}</ul></div>
                <div><strong>Permitted changes</strong><ul>{changes}</ul></div>
              </div>
              <p><strong>Uncertainty &amp; guardrails:</strong></p>
              <ul>{notes}</ul>
            </article>
            """
        )

    # Telemetry cards
    telemetry_cards: list[str] = []
    for tm in telemetry:
        gpu_rows = []
        for g in tm["gpus"]:
            vram_txt = (
                f"{g['vram_free_mb']} / {g['vram_total_mb']} MB free"
                if g["vram_free_mb"] is not None and g["vram_total_mb"] is not None
                else "Unknown VRAM"
            )
            temp_txt = f"{g['temperature_c']} C (limit {g['temp_limit_c']} C)" if g["temperature_c"] is not None else "Unknown (sensor missing)"
            throt_txt = (
                "Counter reset (delta unknown)"
                if g["counter_reset_detected"]
                else (str(g["throttle_delta"]) if g["throttle_delta"] is not None else "Unknown")
            )
            gpu_rows.append(
                f"<tr><th scope='row'>{escape(g['device_uid'])} ({escape(g['model_label'])})</th>"
                f"<td>{escape(g['occupancy_state'])}</td>"
                f"<td>{escape(vram_txt)}</td>"
                f"<td>{escape(temp_txt)} &middot; {escape(g['thermal_state'])}</td>"
                f"<td>{escape(throt_txt)}</td></tr>"
            )
        gpu_section = (
            f"<div class='table-wrap'><table><caption>Per-GPU telemetry on {escape(tm['machine_alias'])}</caption>"
            "<thead><tr><th scope='col'>Device</th><th scope='col'>Occupancy</th><th scope='col'>VRAM</th>"
            "<th scope='col'>Thermal</th><th scope='col'>Throttle delta</th></tr></thead>"
            f"<tbody>{''.join(gpu_rows)}</tbody></table></div>"
            if gpu_rows
            else "<p class='meta'>No GPUs reported on this synthetic host.</p>"
        )
        unc_items = "".join(f"<li>{escape(u)}</li>" for u in tm["uncertainty_notes"]) or "<li>All sensors fresh and nominal.</li>"
        cpu_info = tm["cpu"]
        mem_info = tm["memory_and_scratch"]
        telemetry_cards.append(
            f"""
            <article class="card">
              <div class="card-head">
                <div>
                  <h3>{escape(tm['machine_alias'])} (<code>{escape(tm['host_boot_id'])}</code>)</h3>
                  <p class="meta">Source: {escape(tm['source'])} &middot; Observed: <code>{escape(tm['observed_at_utc'])}</code>
                    &middot; Age: {escape(str(tm['age_seconds']))}s &middot; Coverage: {escape(tm['coverage_status'])}</p>
                </div>
                {_badge_html('stale' if tm['is_stale'] else ('unknown' if tm['freshness_status'] == 'unknown' else 'progressing'))}
              </div>
              <dl class="kv-grid">
                <div><dt>CPU free / reserved / manual</dt><dd>{escape(str(cpu_info['observed_free_cores_total']))} free &middot; {escape(str(cpu_info['reserved_cores_total']))} reserved &middot; {escape(str(cpu_info['manual_used_cores_total']))} manual</dd></div>
                <div><dt>CPU thermal / throttle delta</dt><dd>{escape(str(cpu_info['package_temp_c']))} C ({escape(cpu_info['thermal_state'])}) &middot; delta: {escape('reset/unknown' if cpu_info['counter_reset_detected'] else str(cpu_info['throttle_delta']))}</dd></div>
                <div><dt>RAM free / reserved</dt><dd>{escape(str(mem_info['ram_free_gb']))} GB free / {escape(str(mem_info['ram_reserved_gb']))} GB reserved</dd></div>
                <div><dt>Scratch free</dt><dd>{escape(str(mem_info['scratch_free_gb']))} / {escape(str(mem_info['scratch_total_gb']))} GB</dd></div>
              </dl>
              {gpu_section}
              <p><strong>Telemetry uncertainty &amp; guardrails (no auto-release / no placement):</strong></p>
              <ul>{unc_items}</ul>
            </article>
            """
        )

    # P04a findings cards
    finding_cards: list[str] = []
    for f in p04a["findings"]:
        sigs = "".join(
            f"<li><strong>{escape(sig['signal'])}:</strong> {escape(sig['detail'])}</li>"
            for sig in f["matched_signals"]
        )
        ack_txt = (
            f"Acknowledged by {escape(f['acknowledgement']['actor_id'])} until "
            f"{escape(f['acknowledgement']['expires_at_utc'])} ({escape(f['acknowledgement']['reason'])})"
            if f.get("acknowledgement")
            else "Not acknowledged"
        )
        finding_cards.append(
            f"""
            <article class="card">
              <div class="card-head">
                <div>
                  <h3>{escape(f['safe_label'])} &mdash; {escape(f['workload_type'])}</h3>
                  <p class="meta">Host: <strong>{escape(f['machine_alias'])}</strong>
                    &middot; Ref: <code>{escape(f['instance_ref'])}</code>
                    &middot; Grouped members: {escape(str(f['grouped_member_count']))}</p>
                </div>
                <span class="badge status-finding" role="status"><span aria-hidden="true">!</span> Finding: {escape(f['status'])}</span>
              </div>
              <dl class="kv-grid">
                <div><dt>Age / First &rarr; Last observed</dt><dd>{escape(str(round(f['age_seconds'], 1)))}s ({escape(f['first_observed_at_utc'])} &rarr; {escape(f['last_observed_at_utc'])})</dd></div>
                <div><dt>Attribution confidence</dt><dd>{escape(f['attribution']['confidence'])}</dd></div>
                <div><dt>Recent CPU / Mem / GPU</dt><dd>CPU: {escape(str(f['recent_cpu_pct']))}% &middot; Mem: {escape(str(f['recent_memory_mb']))} MB &middot; GPU: {escape(str(f['recent_gpu_pct']))}</dd></div>
                <div><dt>Acknowledgement</dt><dd>{ack_txt}</dd></div>
              </dl>
              <p><strong>Independent evidence signals (dry-run only; zero intervention):</strong></p>
              <ul>{sigs}</ul>
            </article>
            """
        )

    coverage_rows = "".join(
        f"<tr><th scope='row'>{escape(c['machine_alias'])}</th><td>{escape(c['source_name'])}</td>"
        f"<td>{escape(c['status'])} (effective: {escape(c['effective_state'])})</td>"
        f"<td><code>{escape(str(c['last_successful_observation_utc'] or 'never'))}</code></td></tr>"
        for c in p04a["coverage"]
    )

    state_json_safe = escape(json.dumps(state, indent=2, sort_keys=True))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Rialú v2.0 — RIALU-005 Read-Only Standalone Observation Demo</title>
  <style>
    :root {{
      --bg: #ffffff;
      --surface: #f5f7fa;
      --text: #111827;
      --muted: #374151;
      --border: #4b5563;
      --accent: #0b4f8c;
      --focus: #b45309;
      --badge-bg: #eef2ff;
      --badge-text: #1e3a8a;
    }}
    body.high-contrast {{
      --bg: #000000;
      --surface: #111111;
      --text: #ffffff;
      --muted: #e5e7eb;
      --border: #ffffff;
      --accent: #7dd3fc;
      --focus: #facc15;
      --badge-bg: #1f2937;
      --badge-text: #fef08a;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .skip-link {{
      position: absolute;
      left: -9999px;
      top: 0;
      background: var(--accent);
      color: #ffffff;
      padding: 0.5rem 1rem;
      z-index: 100;
    }}
    .skip-link:focus {{ left: 0.5rem; top: 0.5rem; }}
    :focus-visible {{
      outline: 3px solid var(--focus);
      outline-offset: 2px;
    }}
    header, main, footer {{
      max-width: 74rem;
      margin: 0 auto;
      padding: 1rem;
    }}
    .banner {{
      border: 2px solid var(--border);
      background: var(--surface);
      padding: 0.75rem 1rem;
      border-radius: 6px;
      margin-bottom: 1rem;
    }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
      margin-top: 0.75rem;
    }}
    nav.tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin: 1rem 0;
      border-bottom: 2px solid var(--border);
      padding-bottom: 0.5rem;
    }}
    button {{
      font: inherit;
      padding: 0.45rem 0.85rem;
      border: 2px solid var(--border);
      border-radius: 4px;
      background: var(--surface);
      color: var(--text);
      cursor: pointer;
    }}
    button[aria-selected="true"], button[aria-pressed="true"] {{
      background: var(--accent);
      color: #ffffff;
      border-color: var(--accent);
      font-weight: 700;
    }}
    body.high-contrast button[aria-selected="true"],
    body.high-contrast button[aria-pressed="true"] {{
      background: #facc15;
      color: #000000;
      border-color: #facc15;
    }}
    .summary-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
      gap: 0.75rem;
      margin: 1rem 0;
    }}
    .stat {{
      border: 1.5px solid var(--border);
      background: var(--surface);
      padding: 0.75rem;
      border-radius: 6px;
    }}
    .stat-num {{ font-size: 1.5rem; font-weight: 700; display: block; }}
    .card {{
      border: 1.5px solid var(--border);
      background: var(--surface);
      padding: 1rem;
      border-radius: 6px;
      margin-bottom: 1rem;
    }}
    .card-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.5rem;
    }}
    .meta {{ color: var(--muted); font-size: 0.92rem; margin: 0.2rem 0 0; }}
    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      padding: 0.2rem 0.6rem;
      border-radius: 4px;
      border: 1.5px solid var(--border);
      background: var(--badge-bg);
      color: var(--badge-text);
      font-weight: 700;
      font-size: 0.9rem;
    }}
    .kv-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
      gap: 0.5rem 1rem;
      margin: 0.75rem 0;
    }}
    dt {{ font-weight: 700; font-size: 0.85rem; color: var(--muted); }}
    dd {{ margin: 0; overflow-wrap: anywhere; }}
    .split-list {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr));
      gap: 1rem;
    }}
    .details-panel {{
      margin-top: 0.75rem;
      padding-top: 0.75rem;
      border-top: 1px solid var(--border);
    }}
    .table-wrap {{ overflow-x: auto; max-width: 100%; }}
    table {{ width: 100%; border-collapse: collapse; margin: 0.5rem 0; font-size: 0.92rem; }}
    th, td {{ border: 1px solid var(--border); padding: 0.45rem 0.6rem; text-align: left; vertical-align: top; }}
    caption {{ text-align: left; font-weight: 700; margin-bottom: 0.35rem; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.9em; overflow-wrap: anywhere; }}
    footer {{ border-top: 2px solid var(--border); font-size: 0.9rem; color: var(--muted); margin-top: 2rem; }}
  </style>
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <header>
    <h1>Rialú v2.0 &mdash; RIALU-005 Observation, Telemetry &amp; P04a Dry-Run Demo</h1>
    <div class="banner" role="region" aria-label="Scope notice">
      <strong>Read-only standalone synthetic demonstration.</strong>
      All hosts, runs, telemetry samples, and P04a findings are deterministic fixtures from disposable SQLite storage.
      Zero live host probes, zero runtime sockets, zero agent control actions, and zero HTTP/WS/MCP route mounting.
      <div class="toolbar">
        <button type="button" id="contrast-toggle" aria-pressed="false">Toggle high-contrast mode</button>
        <span aria-live="polite" id="live-status" class="meta">Viewing snapshot at {escape(state['generated_at_utc'])}</span>
      </div>
    </div>
    <div class="summary-grid" aria-label="Fleet summary counts">
      <div class="stat"><span class="stat-num">{counts['machines_total']}</span>Enrolled synthetic hosts</div>
      <div class="stat"><span class="stat-num">{counts['distinct_runs_active']}</span>Active distinct runs</div>
      <div class="stat"><span class="stat-num">{counts['sessions_total']}</span>Observed sessions</div>
      <div class="stat"><span class="stat-num">{len(adapters)}</span>Versioned adapters (4+1)</div>
      <div class="stat"><span class="stat-num">{p04a['counts']['open']}</span>Open P04a dry-run findings</div>
    </div>
    <nav class="tabs" role="tablist" aria-label="Demo views">
      <button type="button" role="tab" id="tab-runs" aria-selected="true" aria-controls="panel-runs">Concurrent Runs &amp; Sessions</button>
      <button type="button" role="tab" id="tab-adapters" aria-selected="false" aria-controls="panel-adapters">Adapters (4+1)</button>
      <button type="button" role="tab" id="tab-handover" aria-selected="false" aria-controls="panel-handover">Handover &amp; Retries</button>
      <button type="button" role="tab" id="tab-machines" aria-selected="false" aria-controls="panel-machines">Machines &amp; P06a Telemetry</button>
      <button type="button" role="tab" id="tab-p04a" aria-selected="false" aria-controls="panel-p04a">P04a Dry-Run Findings</button>
    </nav>
  </header>

  <main id="main-content" tabindex="-1">
    <section id="panel-runs" role="tabpanel" aria-labelledby="tab-runs">
      <h2>Concurrent Runs &amp; Sessions</h2>
      <div class="toolbar" role="group" aria-label="Filter sessions by activity state">
        <button type="button" class="filter-btn" data-filter="all" aria-pressed="true">All ({counts['sessions_total']})</button>
        <button type="button" class="filter-btn" data-filter="progressing" aria-pressed="false">Progressing ({counts['by_activity_state']['progressing']})</button>
        <button type="button" class="filter-btn" data-filter="waiting" aria-pressed="false">Waiting ({counts['by_activity_state']['waiting']})</button>
        <button type="button" class="filter-btn" data-filter="idle" aria-pressed="false">Idle ({counts['by_activity_state']['idle']})</button>
        <button type="button" class="filter-btn" data-filter="stale" aria-pressed="false">Stale ({counts['by_activity_state']['stale']})</button>
        <button type="button" class="filter-btn" data-filter="unknown" aria-pressed="false">Unknown ({counts['by_activity_state']['unknown']})</button>
      </div>
      {''.join(session_cards)}
    </section>

    <section id="panel-adapters" role="tabpanel" aria-labelledby="tab-adapters" hidden>
      <h2>Versioned Coding-Agent Adapters (Fixture-Validated)</h2>
      <p>Fixture validation is explicitly separated from installed-client qualification. All control capabilities remain inert held proposals.</p>
      <div class="table-wrap">
        <table>
          <caption>Registered adapters and per-capability Wave 7 posture</caption>
          <thead>
            <tr>
              <th scope="col">Adapter</th>
              <th scope="col">Version &amp; Status</th>
              <th scope="col">Qualification</th>
              <th scope="col">Observation-only</th>
              <th scope="col">Held proposal only</th>
              <th scope="col">Unsupported</th>
            </tr>
          </thead>
          <tbody>{''.join(adapter_rows)}</tbody>
        </table>
      </div>
    </section>

    <section id="panel-handover" role="tabpanel" aria-labelledby="tab-handover" hidden>
      <h2>Agent Handover Checkpoints &amp; Explicit Retries</h2>
      {''.join(handover_cards)}
      <article class="card">
        <h3>Explicit Retry Attempt (Inert Held Proposal)</h3>
        <dl class="kv-grid">
          <div><dt>Run UID</dt><dd><code>{escape(retry['run_uid'])}</code></dd></div>
          <div><dt>Original attempt &rarr; Retry attempt</dt><dd><code>{escape(retry['original_attempt_uid'])}</code> &rarr; <code>{escape(retry['retry_attempt_uid'])}</code> (#{retry['retry_attempt_number']})</dd></div>
          <div><dt>Held job proposal</dt><dd><code>{escape(retry['held_proposal_uid'])}</code> (state: {escape(retry['held_proposal_state'])}, authority_conferred: {retry['authority_conferred']})</dd></div>
        </dl>
      </article>
    </section>

    <section id="panel-machines" role="tabpanel" aria-labelledby="tab-machines" hidden>
      <h2>Machines &amp; P06a Teas-Compatible Telemetry</h2>
      {''.join(telemetry_cards)}
    </section>

    <section id="panel-p04a" role="tabpanel" aria-labelledby="tab-p04a" hidden>
      <h2>P04a Potentially Abandoned Workloads (Dry-Run Only)</h2>
      <p>Requires repeated fresh observations across the grace period and at least two independent signals. Zero automatic intervention.</p>
      {''.join(finding_cards)}
      <div class="table-wrap">
        <table>
          <caption>Per-machine, per-source P04a coverage</caption>
          <thead>
            <tr><th scope="col">Host</th><th scope="col">Source</th><th scope="col">Coverage</th><th scope="col">Last successful UTC</th></tr>
          </thead>
          <tbody>{coverage_rows}</tbody>
        </table>
      </div>
    </section>

    <details class="card">
      <summary>Inspect raw redacted synthetic JSON snapshot</summary>
      <pre><code>{state_json_safe}</code></pre>
    </details>
  </main>

  <footer>
    <p>RIALU-005 bounded Wave 7 standalone local demo. Shared UI integration and manual WCAG 2.2 AAA qualification are deferred to RIALU-006. Installed-client probes and live topology integration are deferred.</p>
  </footer>

  <script>
    (function () {{
      const liveStatus = document.getElementById('live-status');
      const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
      const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

      function selectTab(tab) {{
        tabs.forEach((t) => t.setAttribute('aria-selected', String(t === tab)));
        panels.forEach((p) => {{ p.hidden = (p.id !== tab.getAttribute('aria-controls')); }});
        if (liveStatus) liveStatus.textContent = 'Switched view to ' + tab.textContent.trim();
      }}

      tabs.forEach((tab, i) => {{
        tab.addEventListener('click', () => selectTab(tab));
        tab.addEventListener('keydown', (ev) => {{
          if (ev.key === 'ArrowRight') {{ ev.preventDefault(); const n = tabs[(i + 1) % tabs.length]; n.focus(); selectTab(n); }}
          if (ev.key === 'ArrowLeft') {{ ev.preventDefault(); const n = tabs[(i - 1 + tabs.length) % tabs.length]; n.focus(); selectTab(n); }}
        }});
      }});

      const filterBtns = Array.from(document.querySelectorAll('.filter-btn'));
      const sessionCards = Array.from(document.querySelectorAll('.session-card'));
      filterBtns.forEach((btn) => {{
        btn.addEventListener('click', () => {{
          const target = btn.getAttribute('data-filter');
          filterBtns.forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
          let shown = 0;
          sessionCards.forEach((c) => {{
            const match = target === 'all' || c.getAttribute('data-activity') === target;
            c.hidden = !match;
            if (match) shown += 1;
          }});
          if (liveStatus) liveStatus.textContent = 'Showing ' + shown + ' session(s) for filter ' + target;
        }});
      }});

      document.querySelectorAll('.toggle-btn').forEach((btn) => {{
        btn.addEventListener('click', () => {{
          const panel = document.getElementById(btn.getAttribute('aria-controls'));
          const expanded = btn.getAttribute('aria-expanded') === 'true';
          btn.setAttribute('aria-expanded', String(!expanded));
          if (panel) panel.hidden = expanded;
        }});
      }});

      const contrastBtn = document.getElementById('contrast-toggle');
      if (contrastBtn) {{
        contrastBtn.addEventListener('click', () => {{
          const active = document.body.classList.toggle('high-contrast');
          contrastBtn.setAttribute('aria-pressed', String(active));
          if (liveStatus) liveStatus.textContent = active ? 'High-contrast mode enabled' : 'Standard contrast mode enabled';
        }});
      }}
    }})();
  </script>
</body>
</html>
"""


def write_demo_html(output_path: Path, *, disposable_db_path: Optional[Path] = None) -> Path:
    """Build synthetic state and write the standalone read-only HTML demo to `output_path`."""
    state = build_demo_state(disposable_db_path=disposable_db_path)
    html = render_demo_html(state)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def serve_demo(*, host: str = "127.0.0.1", port: int = 8765) -> None:
    """Serve the synthetic read-only HTML demo on local loopback ONLY (GET/HEAD only)."""
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Standalone demo may only bind to loopback (127.0.0.1 / localhost).")
    state = build_demo_state()
    html_bytes = render_demo_html(state).encode("utf-8")
    json_bytes = json.dumps(state, indent=2, sort_keys=True).encode("utf-8")

    class _ReadOnlyDemoHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path in {"/", "/index.html"}:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
            elif self.path == "/state.json":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(json_bytes)))
                self.end_headers()
                self.wfile.write(json_bytes)
            else:
                self.send_error(404, "Not found")

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = HTTPServer((host, port), _ReadOnlyDemoHandler)
    print(f"RIALU-005 standalone read-only demo serving at http://{host}:{port}/ (Ctrl-C to stop)")
    try:
        server.serve_forever()
    finally:
        server.server_close()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="RIALU-005 standalone read-only synthetic demo")
    parser.add_argument("--output", type=Path, default=None, help="Write standalone HTML to this path")
    parser.add_argument("--serve", action="store_true", help="Serve read-only demo on 127.0.0.1")
    parser.add_argument("--port", type=int, default=8765, help="Loopback port for --serve")
    args = parser.parse_args(argv)

    if args.serve:
        serve_demo(port=args.port)
        return 0

    out = args.output or Path(tempfile.gettempdir()) / "rialu_005_standalone_demo.html"
    written = write_demo_html(out)
    print(f"Wrote RIALU-005 standalone read-only demo to {written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
