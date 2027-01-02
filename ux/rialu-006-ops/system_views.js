/* Rialú Wave 12 — System Mode Views (Full 8-Category Functional Parity)
 * Renders all 8 existing main (8ca353fc) tabs over Iris-aligned read-model
 * consumer endpoints without placeholder pages, CDN assets, or Fónamh coupling:
 *   1. Work log        (stats, 30d/90d/1y inline SVG Build Activity chart, manual log, CSV)
 *   2. Projects        (divergence strip, open briefs, Cards/List/Kanban/Timeline, CRUD, milestones, untracked repos, CSV)
 *   3. Machines        (P06a helper, 7 Firstlight cards w/ Lily multi-GPU max + Daisy unknown + Lava intermittent, Claude, tmux, repos)
 *   4. Deployments     (Fly.io & Railway infrastructure monitoring ONLY — explicit Fónamh non-coupling boundary)
 *   5. Sentinel        (threat KPIs, top offenders, by-project, recent events, RFC 5737 blocklist, CSV)
 *   6. Budget & APIs   (EUR reconciled platform costs, Anthropic usage + CSV import parser, cost-by-project, Suim USD/hr, API registry, CSV)
 *   7. Mnemos          (stats, composition, 7d activity, scoped memory search)
 *   8. MCP             (14-entry Foxxe-MCP fleet.toml 3e69120 manifest reconciliation vs legacy 6, Ainm evidenced aliases, topology, unknown)
 */

(() => {
  "use strict";

  const SYSTEM_CATEGORIES = [
    ["worklog", "Work log"],
    ["projects", "Projects"],
    ["machines", "Machines"],
    ["deployments", "Deployments"],
    ["sentinel", "Sentinel"],
    ["budget", "Budget & APIs"],
    ["mnemos", "Mnemos"],
    ["mcp", "MCP"],
  ];

  const sysState = {
    worklogDays: 90,
    worklogFormOpen: false,
    projectsLayout: "cards", // cards | list | kanban | timeline
    projectsHealthFilter: "all", // all | stale-active | no-trigger | narrative-stale | healthy
    projectsConstellation: "all",
    projectsAddOpen: false,
    projectsUntrackedOpen: false,
    projectsCreateRepoOpen: false,
    expandedProjectUid: null,
    editingProjectUid: null,
    projectCommitDays: 90,
    projectCommitCache: {},
    sentinelMinScore: 0,
    mnemosQuery: "",
    mnemosFilter: "all",
    mnemosResults: null,
    mcpFilter: "all", // all | manifest_only | legacy6 | local_mesh | aliases
    feedback: "",
  };

  function esc(val) {
    return String(val ?? "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[ch]));
  }

  function fmtTokens(n) {
    const v = Number(n || 0);
    if (v >= 1_000_000) return `${(v / 1_000_000).toFixed(2)}M`;
    if (v >= 1_000) return `${(v / 1_000).toFixed(1)}k`;
    return String(v);
  }

  function fmtUptime(s) {
    if (s == null) return "Unknown";
    const days = Math.floor(s / 86400);
    const hrs = Math.floor((s % 86400) / 3600);
    return days > 0 ? `${days}d ${hrs}h` : `${hrs}h`;
  }

  function startedIcon(src) {
    if (src === "rian") return "◈ Rian";
    if (src === "github") return "⌥ GitHub";
    if (src === "manual") return "✎ Manual";
    return "○ Unknown";
  }

  function statusTone(st) {
    if (["healthy", "running", "deployed", "shipped", "active", "ok"].includes(st)) return "tone-ok";
    if (["deploying", "development", "research", "sleeping", "stale-active", "narrative-stale", "waiting"].includes(st)) return "tone-warn";
    if (["error", "down", "over_budget"].includes(st)) return "tone-err";
    if (["held", "alias_reconciled"].includes(st)) return "tone-held";
    return "tone-muted";
  }

  function renderBuildActivitySvg(series, title) {
    if (!series || !series.length) {
      return '<div class="empty-box">No commit/LOC data available in window.</div>';
    }
    const maxBuckets = 30;
    const step = Math.max(1, Math.ceil(series.length / maxBuckets));
    const buckets = [];
    for (let i = 0; i < series.length; i += step) {
      const slice = series.slice(i, i + step);
      const commits = slice.reduce((a, r) => a + Number(r.commits || 0), 0);
      const loc = slice.reduce((a, r) => a + Number(r.loc_changed || 0), 0);
      buckets.push({
        label: slice[0].date,
        end: slice[slice.length - 1].date,
        commits,
        loc,
      });
    }
    const maxC = Math.max(1, ...buckets.map((b) => b.commits));
    const maxL = Math.max(1, ...buckets.map((b) => b.loc));
    const totalCommits = buckets.reduce((a, b) => a + b.commits, 0);
    const totalLoc = buckets.reduce((a, b) => a + b.loc, 0);

    const W = 720;
    const H = 180;
    const padL = 36;
    const padR = 36;
    const padT = 18;
    const padB = 28;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const barSlot = plotW / buckets.length;
    const barW = Math.max(4, Math.min(18, barSlot * 0.64));

    const bars = buckets
      .map((b, idx) => {
        const bh = Math.round((b.commits / maxC) * plotH);
        const x = padL + idx * barSlot + (barSlot - barW) / 2;
        const y = padT + plotH - bh;
        return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, bh)}" rx="2" fill="var(--brand)"><title>${esc(b.label)}..${esc(b.end)}: ${b.commits} commits, ${b.loc.toLocaleString()} LOC</title></rect>`;
      })
      .join("");

    const points = buckets
      .map((b, idx) => {
        const x = padL + idx * barSlot + barSlot / 2;
        const y = padT + plotH - (b.loc / maxL) * plotH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

    const startLbl = buckets[0].label;
    const midLbl = buckets[Math.floor(buckets.length / 2)].label;
    const endLbl = buckets[buckets.length - 1].end;

    return `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}: ${totalCommits} commits and ${totalLoc.toLocaleString()} lines changed across ${series.length} days">
        <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--border-ui)" stroke-width="1"/>
        <line x1="${padL}" y1="${padT}" x2="${W - padR}" y2="${padT}" stroke="var(--border-subtle)" stroke-dasharray="3 3" stroke-width="1"/>
        ${bars}
        <polyline fill="none" stroke="var(--warn-fg)" stroke-width="2.5" points="${points}"/>
        <text x="${padL}" y="${H - 8}" font-size="11" fill="var(--text-muted)">${esc(startLbl)}</text>
        <text x="${(W / 2).toFixed(0)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--text-muted)">${esc(midLbl)}</text>
        <text x="${W - padR}" y="${H - 8}" text-anchor="end" font-size="11" fill="var(--text-muted)">${esc(endLbl)}</text>
        <text x="${padL - 4}" y="${padT + 10}" text-anchor="end" font-size="10" fill="var(--text-muted)">${maxC}</text>
        <text x="${W - padR + 4}" y="${padT + 10}" text-anchor="start" font-size="10" fill="var(--warn-fg)">${fmtTokens(maxL)}</text>
      </svg>
      <div class="chart-legend">
        <span class="legend-item"><span class="legend-swatch" style="background:var(--brand)"></span> Commits (${totalCommits} total)</span>
        <span class="legend-item"><span class="legend-swatch" style="background:var(--warn-fg)"></span> LOC changed (${totalLoc.toLocaleString()} total)</span>
        <span class="legend-item">Window: ${series.length} days · zero external chart CDN</span>
      </div>
    `;
  }

  function renderFeedbackBox() {
    if (!sysState.feedback) return "";
    return `<div class="callout inline-feedback" id="system-feedback" role="status">${esc(sysState.feedback)}</div>`;
  }

  function renderSystemShell(activeCategory, bodyHtml, ctx) {
    const scopeLabel = ctx.state.portfolio?.scope_meta?.label || "Owner preview";
    return `
      <div class="page-heading">
        <div>
          <h1>System</h1>
          <p class="page-subtitle">
            Existing Rialú registers &amp; infrastructure telemetry · 8 functional categories · ${esc(scopeLabel)}
          </p>
        </div>
        <div class="scope-controls">
          <button type="button" class="btn btn-secondary" id="sys-back-command">← Return to Command console</button>
        </div>
      </div>

      <section class="panel" aria-label="System workspace">
        <nav class="sys-nav-bar" aria-label="System categories">
          ${SYSTEM_CATEGORIES.map(([id, label]) => `
            <button type="button" class="sys-tab-btn ${activeCategory === id ? "active" : ""}" id="sys-tab-${id}" data-sys-cat="${id}" ${activeCategory === id ? 'aria-current="page"' : ""}>
              ${esc(label)}
            </button>
          `).join("")}
        </nav>

        <div class="provenance-strip">
          <span><strong>Source provenance:</strong> Synthetic Iris read-model consumer fixture · <code>ops-preview/0.1</code> · no live production writes</span>
          <span>Customer &amp; release operations belong to <strong>Fónamh</strong> (separate repo)</span>
        </div>

        <div class="sys-section" id="sys-body">
          ${renderFeedbackBox()}
          ${bodyHtml}
        </div>
      </section>
    `;
  }

  // --- 1. WORK LOG ---
  function renderWorklogHtml(data, search) {
    const st = data.stats;
    const q = (search || "").trim().toLowerCase();
    const entries = (data.entries || []).filter((e) => {
      if (!q) return true;
      return `${e.project_name} ${e.session_type} ${e.notes} ${e.date}`.toLowerCase().includes(q);
    });

    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Work log &amp; Build activity</h2>
          <p class="page-subtitle">Manual sessions, multi-machine <code>[auto-git]</code> hash union, and GitHub LOC tracking</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_loc">↻ Refresh LOC (held)</button>
          <a class="btn btn-secondary" href="/system/export/worklog.csv?days=${sysState.worklogDays}" download>↓ Worklog CSV</a>
          <button type="button" class="btn btn-primary" id="wl-toggle-form">+ Log session</button>
        </div>
      </div>

      ${sysState.worklogFormOpen ? `
        <form class="form-card" id="wl-add-form">
          <h3 style="margin-top:0">Log manual session (disposable preview state)</h3>
          <div class="form-two">
            <label class="field">
              <span>Project</span>
              <select id="wl-f-project" required>
                ${(data.project_choices || []).map((p) => `<option value="${esc(p.project_uid)}">${esc(p.name)}</option>`).join("")}
              </select>
            </label>
            <label class="field">
              <span>Type</span>
              <select id="wl-f-type">
                <option value="code">code</option>
                <option value="debug">debug</option>
                <option value="deploy">deploy</option>
                <option value="research">research</option>
                <option value="writing">writing</option>
                <option value="design">design</option>
                <option value="meeting">meeting</option>
              </select>
            </label>
          </div>
          <div class="form-two">
            <label class="field">
              <span>Duration (minutes, 1–720)</span>
              <input id="wl-f-minutes" type="number" min="1" max="720" value="45" required>
            </label>
            <label class="field">
              <span>Notes</span>
              <input id="wl-f-notes" type="text" placeholder="What did you work on?" required>
            </label>
          </div>
          <div class="action-row-inline">
            <button type="submit" class="btn btn-primary" id="wl-f-submit">Save preview session</button>
            <button type="button" class="btn btn-secondary" id="wl-f-cancel">Cancel</button>
          </div>
        </form>
      ` : ""}

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">This week</span><span class="kpi-val" id="wl-kpi-min">${st.week_minutes}m</span><span class="kpi-sub">minutes logged</span></div>
        <div class="kpi-card"><span class="kpi-label">Sessions (7d)</span><span class="kpi-val" id="wl-kpi-sess">${st.sessions_7d}</span><span class="kpi-sub">recorded entries</span></div>
        <div class="kpi-card"><span class="kpi-label">Top project</span><span class="kpi-val">${esc(st.top_project)}</span><span class="kpi-sub">${st.top_project_minutes}m this week</span></div>
        <div class="kpi-card"><span class="kpi-label">Lines changed</span><span class="kpi-val">+${st.loc_added_week} / -${st.loc_deleted_week}</span><span class="kpi-sub">${st.loc_changed_week.toLocaleString()} LOC week</span></div>
        <div class="kpi-card"><span class="kpi-label">Streak</span><span class="kpi-val">${st.streak_days}d</span><span class="kpi-sub">consecutive days</span></div>
      </div>

      <div class="svg-chart-wrap" id="wl-build-chart">
        <div class="sys-toolbar" style="margin-bottom:0.65rem">
          <strong>Build Activity (Commits + LOC overlay)</strong>
          <div class="sys-toolbar-group">
            <div class="segmented-group" role="group" aria-label="Build activity range">
              ${[30, 90, 365].map((d) => `
                <button type="button" class="seg-btn ${sysState.worklogDays === d ? "active" : ""}" data-wl-range="${d}">${d === 365 ? "1y" : `${d}d`}</button>
              `).join("")}
            </div>
            <a class="btn btn-secondary" href="/system/export/commits.csv?days=${sysState.worklogDays}" download>↓ Commits CSV</a>
          </div>
        </div>
        ${renderBuildActivitySvg(data.commit_series, "Global Build Activity")}
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Work log sessions">
          <thead>
            <tr>
              <th>Date</th><th>Project</th><th>Type</th><th>Min</th><th>LOC</th><th>Source &amp; notes</th><th>Action</th>
            </tr>
          </thead>
          <tbody>
            ${entries.length ? entries.map((e) => `
              <tr>
                <td data-label="Date"><code>${esc(e.date)}</code></td>
                <td data-label="Project"><strong>${esc(e.project_name)}</strong></td>
                <td data-label="Type"><span class="status-pill tone-info">${esc(e.session_type)}</span></td>
                <td data-label="Min">${e.minutes}m</td>
                <td data-label="LOC"><code>+${e.loc_added} / -${e.loc_deleted}</code></td>
                <td data-label="Notes">
                  <div>${esc(e.notes)}</div>
                  <div class="kpi-sub">${esc(e.source_kind)} · hosts: ${esc((e.machines || []).join(", "))}</div>
                </td>
                <td data-label="Action">
                  <button type="button" class="btn btn-secondary" data-wl-delete="${esc(e.entry_id)}" aria-label="Delete worklog entry ${esc(e.entry_id)}">Delete</button>
                </td>
              </tr>
            `).join("") : '<tr><td colspan="7">No worklog entries match current search.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 2. SYSTEM PROJECTS PORTFOLIO ---
  function renderSystemProjectsHtml(data, search) {
    const q = (search || "").trim().toLowerCase();
    const div = data.divergence;
    const allProjs = data.projects || [];
    const filtered = allProjs.filter((p) => {
      if (sysState.projectsConstellation !== "all" && p.constellation !== sysState.projectsConstellation) return false;
      if (sysState.projectsHealthFilter === "stale-active" && p.health !== "stale-active") return false;
      if (sysState.projectsHealthFilter === "no-trigger" && p.health !== "no-trigger") return false;
      if (sysState.projectsHealthFilter === "narrative-stale" && p.narrative_health !== "narrative-stale") return false;
      if (sysState.projectsHealthFilter === "healthy" && p.health !== "healthy") return false;
      if (q) {
        const hay = `${p.name} ${p.phase} ${p.constellation} ${p.v1_status} ${p.notes} ${p.project_uid}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const displayed = filtered.slice(0, 36);
    const expandedProj = sysState.expandedProjectUid ? filtered.find((p) => p.project_uid === sysState.expandedProjectUid) || allProjs.find((p) => p.project_uid === sysState.expandedProjectUid) : null;

    let layoutHtml = "";
    if (sysState.projectsLayout === "cards") {
      const grouped = new Map();
      displayed.forEach((p) => {
        const k = p.constellation || "ungrouped";
        if (!grouped.has(k)) grouped.set(k, []);
        grouped.get(k).push(p);
      });
      layoutHtml = [...grouped.entries()].map(([constName, list]) => `
        <h3 style="margin:0.85rem 0 0.5rem">Constellation: ${esc(constName)} (${list.length})</h3>
        <div class="sys-card-grid">
          ${list.map((p) => `
            <article class="sys-card">
              <div class="sys-card-head">
                <h4 class="sys-card-title">${esc(p.name)}</h4>
                <span class="status-pill ${statusTone(p.v1_status)}">${esc(p.v1_status)}</span>
              </div>
              <div class="kpi-sub">${esc(p.phase)}</div>
              <div class="chip-list">
                <span class="status-pill ${statusTone(p.runtime)}">● ${esc(p.runtime)}</span>
                <span class="status-pill ${statusTone(p.health)}">${esc(p.health)}</span>
                ${p.narrative_health === "narrative-stale" ? `<span class="status-pill tone-warn">+${p.commits_since_narrative} since note</span>` : ""}
                <span class="chip">${startedIcon(p.started_at_source)} ${esc(p.started_at)}</span>
                <span class="chip">${p.commits_7d} commits / 7d</span>
              </div>
              <div class="action-row-inline" style="margin-top:auto">
                <button type="button" class="btn btn-secondary" data-sp-expand="${esc(p.project_uid)}">Details &amp; milestones</button>
                <button type="button" class="btn btn-secondary" data-sp-edit="${esc(p.project_uid)}">Edit</button>
              </div>
            </article>
          `).join("")}
        </div>
      `).join("");
    } else if (sysState.projectsLayout === "list") {
      layoutHtml = `
        <div class="sys-table-wrap">
          <table class="sys-table" aria-label="Projects list">
            <thead>
              <tr><th>Project</th><th>Status &amp; runtime</th><th>Health &amp; narrative</th><th>Started</th><th>7d commits</th><th>Actions</th></tr>
            </thead>
            <tbody>
              ${displayed.map((p) => `
                <tr>
                  <td data-label="Project"><strong>${esc(p.name)}</strong><div class="kpi-sub">${esc(p.constellation)} · ${esc(p.phase)}</div></td>
                  <td data-label="Status"><span class="status-pill ${statusTone(p.v1_status)}">${esc(p.v1_status)}</span> <span class="status-pill ${statusTone(p.runtime)}">${esc(p.runtime)}</span></td>
                  <td data-label="Health"><span class="status-pill ${statusTone(p.health)}">${esc(p.health)}</span>${p.narrative_health === "narrative-stale" ? ` <span class="status-pill tone-warn">narrative-stale (+${p.commits_since_narrative})</span>` : ""}</td>
                  <td data-label="Started"><code>${esc(p.started_at)}</code> (${esc(p.started_at_source)})</td>
                  <td data-label="7d commits">${p.commits_7d}</td>
                  <td data-label="Actions">
                    <button type="button" class="btn btn-secondary" data-sp-expand="${esc(p.project_uid)}">Inspect</button>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    } else if (sysState.projectsLayout === "kanban") {
      const cols = ["research", "development", "running", "deployed", "paused", "shipped"];
      layoutHtml = `
        <div class="kanban-grid" aria-label="Projects Kanban board">
          ${cols.map((stName) => {
            const colItems = displayed.filter((p) => p.v1_status === stName);
            return `
              <div class="kanban-col" data-kanban-col="${stName}">
                <div class="kanban-col-head"><span>${esc(stName)}</span><span>${colItems.length}</span></div>
                ${colItems.length ? colItems.map((p) => `
                  <div class="kanban-item">
                    <strong>${esc(p.name)}</strong>
                    <div class="kpi-sub">${esc(p.constellation)} · ${p.commits_7d}c/7d</div>
                    <label class="sr-only" for="kb-move-${esc(p.project_uid)}">Move ${esc(p.name)} status</label>
                    <select id="kb-move-${esc(p.project_uid)}" data-kb-move="${esc(p.project_uid)}" style="min-height:44px;width:100%">
                      ${cols.map((opt) => `<option value="${opt}" ${opt === p.v1_status ? "selected" : ""}>Status: ${opt}</option>`).join("")}
                    </select>
                  </div>
                `).join("") : '<div class="kpi-sub">No projects</div>'}
              </div>
            `;
          }).join("")}
        </div>
      `;
    } else {
      // Timeline Gantt using started_at (fixing v1 created_at defect!)
      const minDate = new Date("2025-10-01").getTime();
      const maxDate = new Date("2027-01-15").getTime();
      const span = Math.max(1, maxDate - minDate);
      layoutHtml = `
        <div class="callout">Timeline uses <strong><code>started_at</code></strong> with provenance (Rian / GitHub / Manual), never registration <code>created_at</code>.</div>
        <div class="timeline-list" aria-label="Projects timeline">
          ${displayed.slice(0, 18).map((p) => {
            const tStart = Math.max(minDate, Math.min(maxDate, new Date(p.started_at || "2026-06-01").getTime()));
            const leftPct = ((tStart - minDate) / span) * 100;
            const widthPct = Math.max(6, 100 - leftPct);
            return `
              <div class="timeline-row">
                <div>
                  <strong>${esc(p.name)}</strong>
                  <div class="kpi-sub">${startedIcon(p.started_at_source)} · ${esc(p.started_at)}</div>
                </div>
                <div class="timeline-track" title="${esc(p.name)} started ${esc(p.started_at)}">
                  <div class="timeline-bar" style="left:${leftPct.toFixed(1)}%;width:${widthPct.toFixed(1)}%"></div>
                </div>
              </div>
            `;
          }).join("")}
        </div>
      `;
    }

    let detailHtml = "";
    if (expandedProj) {
      const cachedSeries = sysState.projectCommitCache[expandedProj.project_uid];
      detailHtml = `
        <div class="form-card" id="sp-detail-card">
          <div class="sys-toolbar" style="margin-bottom:0.5rem">
            <div>
              <h3 style="margin:0">${esc(expandedProj.name)} — Project Dashboard &amp; Milestones</h3>
              <div class="kpi-sub">${esc(expandedProj.constellation)} · Started ${esc(expandedProj.started_at)} (${esc(expandedProj.started_at_source)}) · ${esc(expandedProj.notes)}</div>
            </div>
            <div class="sys-toolbar-group">
              <button type="button" class="btn btn-secondary" data-held-action="check_project_status" data-held-target="${esc(expandedProj.project_uid)}">↻ Check status (held)</button>
              <button type="button" class="btn btn-secondary" data-held-action="delete_project" data-held-target="${esc(expandedProj.project_uid)}">Delete (held)</button>
              <button type="button" class="btn btn-secondary" id="sp-close-detail">Close</button>
            </div>
          </div>

          ${cachedSeries ? `
            <div class="svg-chart-wrap">
              <div class="sys-toolbar" style="margin-bottom:0.4rem">
                <strong>Per-project Commit Activity (${sysState.projectCommitDays}d)</strong>
                <div class="sys-toolbar-group">
                  ${[30, 90, 365].map((d) => `<button type="button" class="seg-btn ${sysState.projectCommitDays === d ? "active" : ""}" data-sp-commit-days="${d}">${d === 365 ? "1y" : `${d}d`}</button>`).join("")}
                  <a class="btn btn-secondary" href="/system/projects/${encodeURIComponent(expandedProj.project_uid)}/commits?days=${sysState.projectCommitDays}&format=csv" download>↓ CSV</a>
                </div>
              </div>
              ${renderBuildActivitySvg(cachedSeries, `${expandedProj.name} Commit Activity`)}
            </div>
          ` : ""}

          <h4>Milestones (${(expandedProj.milestones || []).length})</h4>
          <div class="kv-list">
            ${(expandedProj.milestones || []).length ? expandedProj.milestones.map((ms) => `
              <div class="kv-item" style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem">
                <label style="display:flex;align-items:center;gap:0.5rem;min-height:44px;cursor:pointer">
                  <input type="checkbox" data-ms-toggle="${esc(ms.milestone_id)}" ${ms.done ? "checked" : ""}>
                  <span>${esc(ms.title)}</span>
                </label>
                <span class="status-pill ${ms.done ? "tone-ok" : "tone-muted"}">${ms.done ? "Done" : "Open"}</span>
              </div>
            `).join("") : '<div class="kpi-sub">No milestones yet.</div>'}
          </div>
          <form id="sp-add-ms-form" data-ms-proj="${esc(expandedProj.project_uid)}" class="action-row-inline">
            <label class="sr-only" for="sp-ms-title">New milestone title</label>
            <input id="sp-ms-title" type="text" placeholder="Add milestone…" style="min-height:44px;flex:1;min-width:180px;padding:0.45rem 0.7rem;border:1px solid var(--border-ui);border-radius:6px;background:var(--surface)">
            <button type="submit" class="btn btn-primary">+ Add milestone</button>
          </form>
        </div>
      `;
    }

    let editFormHtml = "";
    if (sysState.editingProjectUid) {
      const ep = allProjs.find((p) => p.project_uid === sysState.editingProjectUid);
      if (ep) {
        editFormHtml = `
          <form class="form-card" id="sp-edit-form" data-edit-uid="${esc(ep.project_uid)}">
            <h3 style="margin-top:0">Edit project: ${esc(ep.name)} (preview state)</h3>
            <div class="form-two">
              <label class="field"><span>Name</span><input id="spe-name" value="${esc(ep.name)}" required></label>
              <label class="field"><span>Status</span>
                <select id="spe-status">
                  ${["research", "development", "running", "deployed", "paused", "shipped"].map((s) => `<option value="${s}" ${s === ep.v1_status ? "selected" : ""}>${s}</option>`).join("")}
                </select>
              </label>
            </div>
            <div class="form-two">
              <label class="field"><span>Phase</span><input id="spe-phase" value="${esc(ep.phase)}"></label>
              <label class="field"><span>Constellation</span><input id="spe-const" value="${esc(ep.constellation)}"></label>
            </div>
            <label class="field"><span>Notes (resets narrative staleness on change)</span><textarea id="spe-notes">${esc(ep.notes)}</textarea></label>
            <div class="action-row-inline">
              <button type="submit" class="btn btn-primary">Save preview changes</button>
              <button type="button" class="btn btn-secondary" id="spe-cancel">Cancel</button>
            </div>
          </form>
        `;
      }
    }

    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Projects Portfolio Register</h2>
          <p class="page-subtitle">${filtered.length} of ${data.total_projects} scoped projects · Census (${data.census.year}): ${data.census.started_in_year} started, ${data.census.in_production_count} in production</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="review_milestones">↻ Review milestones (held)</button>
          <a class="btn btn-secondary" href="/system/export/projects.csv" download>↓ Projects CSV</a>
          <button type="button" class="btn btn-primary" id="sp-toggle-add">+ New project</button>
        </div>
      </div>

      <div class="kpi-grid" aria-label="Portfolio divergence filter">
        <button type="button" class="kpi-card clickable ${sysState.projectsHealthFilter === "stale-active" ? "active-filter" : ""}" data-sp-health="stale-active">
          <span class="kpi-label">Stale-active</span><span class="kpi-val">${div.stale_active}</span><span class="kpi-sub">click to filter</span>
        </button>
        <button type="button" class="kpi-card clickable ${sysState.projectsHealthFilter === "no-trigger" ? "active-filter" : ""}" data-sp-health="no-trigger">
          <span class="kpi-label">No trigger</span><span class="kpi-val">${div.no_trigger}</span><span class="kpi-sub">paused without trigger</span>
        </button>
        <button type="button" class="kpi-card clickable ${sysState.projectsHealthFilter === "narrative-stale" ? "active-filter" : ""}" data-sp-health="narrative-stale">
          <span class="kpi-label">Narrative-stale</span><span class="kpi-val">${div.narrative_stale}</span><span class="kpi-sub">commits since phase note</span>
        </button>
        <button type="button" class="kpi-card clickable ${sysState.projectsHealthFilter === "healthy" ? "active-filter" : ""}" data-sp-health="healthy">
          <span class="kpi-label">Healthy</span><span class="kpi-val">${div.healthy}</span><span class="kpi-sub">aligned status</span>
        </button>
      </div>

      <div class="sys-toolbar">
        <div class="segmented-group" role="group" aria-label="Project layout view">
          ${[["cards", "Cards"], ["list", "List"], ["kanban", "Kanban"], ["timeline", "Timeline"]].map(([v, lbl]) => `
            <button type="button" class="seg-btn ${sysState.projectsLayout === v ? "active" : ""}" id="sp-view-${v}" data-sp-layout="${v}">${lbl}</button>
          `).join("")}
        </div>
        <div class="sys-toolbar-group">
          <label class="sr-only" for="sp-const-filter">Filter by constellation</label>
          <select id="sp-const-filter" style="min-height:44px;padding:0.45rem 0.7rem;border:1px solid var(--border-ui);border-radius:6px;background:var(--surface)">
            <option value="all">All constellations</option>
            ${(data.constellations || []).map((c) => `<option value="${esc(c)}" ${sysState.projectsConstellation === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
        </div>
      </div>

      ${sysState.projectsAddOpen ? `
        <form class="form-card" id="sp-add-form">
          <h3 style="margin-top:0">New project (disposable preview state)</h3>
          <div class="form-two">
            <label class="field"><span>Name</span><input id="sp-f-name" required placeholder="e.g. Radharc v2"></label>
            <label class="field"><span>Status</span>
              <select id="sp-f-status"><option>research</option><option selected>development</option><option>running</option><option>deployed</option><option>paused</option><option>shipped</option></select>
            </label>
          </div>
          <div class="form-two">
            <label class="field"><span>Constellation</span><input id="sp-f-const" placeholder="core-ops"></label>
            <label class="field"><span>Phase</span><input id="sp-f-phase" placeholder="Initial exploration"></label>
          </div>
          <div class="action-row-inline">
            <button type="submit" class="btn btn-primary">Save preview project</button>
            <button type="button" class="btn btn-secondary" id="sp-add-cancel">Cancel</button>
          </div>
        </form>
      ` : ""}

      ${editFormHtml}
      ${detailHtml}
      ${layoutHtml}

      <div class="form-card">
        <div class="sys-toolbar" style="margin-bottom:0.5rem">
          <strong>Untracked GitHub repos (${(data.untracked_repos || []).length}) &amp; Create GitHub Repo (RIALU-003 held)</strong>
          <div class="sys-toolbar-group">
            <button type="button" class="btn btn-secondary" data-held-action="refresh_github_repos">↻ Refresh repos (held)</button>
            <button type="button" class="btn btn-secondary" data-held-action="create_github_repo">+ Create GitHub repo (held)</button>
          </div>
        </div>
        <div class="sys-table-wrap" style="margin-bottom:0">
          <table class="sys-table" aria-label="Untracked GitHub repositories">
            <thead><tr><th>Repository</th><th>Visibility</th><th>Language</th><th>Description</th><th>Action</th></tr></thead>
            <tbody>
              ${(data.untracked_repos || []).map((r) => `
                <tr>
                  <td data-label="Repo"><code>${esc(r.full_name)}</code></td>
                  <td data-label="Visibility">${r.private ? "Private" : "Public"}</td>
                  <td data-label="Language">${esc(r.language)}</td>
                  <td data-label="Description">${esc(r.description)}</td>
                  <td data-label="Action"><button type="button" class="btn btn-secondary" data-held-action="adopt_github_repo" data-held-target="${esc(r.full_name)}">Adopt (held)</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  // --- 3. SYSTEM MACHINES (DETAILED TELEMETRY, TMUX, CLAUDE, REPOS, P06a) ---
  function renderSystemMachinesHtml(data) {
    const workers = data.workers || [];
    const rec = data.recommendation;
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Machines &amp; Detailed Fleet Telemetry</h2>
          <p class="page-subtitle">7 Firstlight floral hosts · per-die CPU/GPU telemetry · Lily dual-GPU max rule · Lava intermittent by design</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="open_terminal">+ Terminal (held · RIALU-008)</button>
        </div>
      </div>

      <div class="warning-box">${esc(data.security_boundary_note)}</div>

      <div class="form-card">
        <strong>P06a Placement Recommendation:</strong>
        ${esc(rec.recommended.icon)} <strong>${esc(rec.recommended.name)}</strong> — ${esc(rec.note)}
        <div class="kpi-sub">reservation_implied = false · quota_inferred_from_cpu_load = false · Rose excluded by policy · Lava excluded while stale</div>
      </div>

      <h3>Firstlight Machine Fleet (${workers.length})</h3>
      <div class="sys-card-grid">
        ${workers.map((w) => {
          const t = w.telemetry || {};
          const cpuLoad = t.cpu?.load_pct;
          const cpuTemp = t.cpu?.temp_c;
          const gpus = t.gpus || [];
          const isLava = w.slug === "lava";
          const isRose = !w.policy_eligible;
          return `
            <article class="sys-card" data-sys-machine="${esc(w.worker_uid)}">
              <div class="sys-card-head">
                <h4 class="sys-card-title">${esc(w.icon)} ${esc(w.name)}</h4>
                <span class="status-pill ${isRose ? "tone-held" : t.ws_connected ? "tone-ok" : "tone-warn"}">
                  ${isRose ? "Policy excluded" : t.ws_connected ? "WS connected (fixture)" : isLava ? "Intermittent / stale (normal)" : "Offline"}
                </span>
              </div>
              <div class="kpi-sub">Uptime: ${fmtUptime(t.uptime_s)} · Load 1m: ${t.load_1m == null ? "Unknown" : t.load_1m} · Pace: ${t.heartbeat_pace_s ? `${t.heartbeat_pace_s}s` : "Unknown"}</div>

              <div class="meter-row">
                <div class="meter-label">
                  <span>CPU</span>
                  <span>${cpuLoad == null ? "Unknown" : `${cpuLoad}%`} · Temp: ${cpuTemp == null ? "Unknown (≠ 0)" : `${cpuTemp}°C`}</span>
                </div>
                <div class="meter-track"><div class="meter-fill" style="width:${cpuLoad == null ? 0 : cpuLoad}%"></div></div>
              </div>

              <div class="meter-row">
                <div class="meter-label"><span>RAM</span><span>${t.ram_pct == null ? "Unknown" : `${t.ram_pct}%`}</span></div>
                <div class="meter-track"><div class="meter-fill" style="width:${t.ram_pct == null ? 0 : t.ram_pct}%"></div></div>
              </div>

              ${gpus.length ? `
                <div class="kpi-sub"><strong>GPUs (scalar max = ${t.gpu_pct == null ? "Unknown" : `${t.gpu_pct}%`}, never mean):</strong></div>
                ${gpus.map((g) => `
                  <div class="meter-row">
                    <div class="meter-label">
                      <span>GPU ${g.index}: ${esc(g.name)}</span>
                      <span>${g.util_pct == null ? "Unknown" : `${g.util_pct}%`} · ${g.temp_c == null ? "Unknown" : `${g.temp_c}°C`}</span>
                    </div>
                    <div class="meter-track"><div class="meter-fill ${g.temp_c >= 75 ? "warn" : ""}" style="width:${g.util_pct == null ? 0 : g.util_pct}%"></div></div>
                  </div>
                `).join("")}
              ` : '<div class="kpi-sub">GPU: CPU-only host</div>'}

              ${isLava ? `<div class="callout" style="margin:0.25rem 0;padding:0.5rem 0.7rem">${esc(t.intermittent_note)}</div>` : ""}
              ${isRose ? `<div class="held-banner" style="margin:0.25rem 0;padding:0.5rem 0.7rem">${esc(t.policy_note)}</div>` : ""}

              <div class="action-row-inline" style="margin-top:auto">
                <button type="button" class="btn btn-secondary" data-machine-auth="${esc(w.worker_uid)}">Coders &amp; sign-ins</button>
                <button type="button" class="btn btn-secondary" data-held-action="open_terminal" data-held-target="${esc(w.slug)}">Terminal (held)</button>
                ${!t.ws_connected && !isLava ? `<button type="button" class="btn btn-secondary" data-held-action="remove_machine" data-held-target="${esc(w.slug)}">Remove (held)</button>` : ""}
              </div>
            </article>
          `;
        }).join("")}
      </div>

      <h3>Observed Claude Code / Coder Sessions</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Observed Claude Code sessions">
          <thead><tr><th>Machine</th><th>Pane</th><th>Project</th><th>State</th><th>Last observation</th><th>Controls</th></tr></thead>
          <tbody>
            ${(data.claude_sessions || []).map((c) => `
              <tr>
                <td data-label="Machine"><strong>${esc(c.machine)}</strong></td>
                <td data-label="Pane"><code>${esc(c.pane_id)}</code></td>
                <td data-label="Project">${esc(c.project)}</td>
                <td data-label="State"><span class="status-pill ${statusTone(c.claude_state)}">${esc(c.claude_state)}</span></td>
                <td data-label="Observation">${esc(c.last_lines)}</td>
                <td data-label="Controls">
                  <button type="button" class="btn btn-secondary" data-held-action="claude_send_keys" data-held-target="${esc(c.machine)}:${esc(c.pane_id)}">Send input (held)</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <h3>tmux Sessions &amp; Panes</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="tmux sessions">
          <thead><tr><th>Machine</th><th>Session</th><th>State</th><th>Panes</th><th>Action</th></tr></thead>
          <tbody>
            ${(data.tmux_sessions || []).map((s) => `
              <tr>
                <td data-label="Machine"><strong>${esc(s.machine)}</strong></td>
                <td data-label="Session"><code>${esc(s.session)}</code> (${s.windows} win)</td>
                <td data-label="State"><span class="status-pill ${s.attached ? "tone-ok" : "tone-muted"}">${s.attached ? "attached" : "detached"}</span></td>
                <td data-label="Panes">${s.panes.map((p) => `<code>${esc(p.pane_id)} ${esc(p.command)} (${esc(p.size)})</code>`).join(" · ")}</td>
                <td data-label="Action"><button type="button" class="btn btn-secondary" data-held-action="attach_tmux_pane" data-held-target="${esc(s.machine)}:${esc(s.panes[0]?.pane_id || "")}">Attach pane (held)</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <h3>Local Repository Git Status</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Local repository status">
          <thead><tr><th>Machine</th><th>Repo</th><th>Branch</th><th>Status</th><th>Ahead / Behind</th><th>Last commit</th></tr></thead>
          <tbody>
            ${(data.repo_status || []).map((r) => `
              <tr>
                <td data-label="Machine"><strong>${esc(r.machine)}</strong></td>
                <td data-label="Repo"><code>${esc(r.repo)}</code></td>
                <td data-label="Branch"><code>${esc(r.branch)}</code></td>
                <td data-label="Status"><span class="status-pill ${r.dirty ? "tone-warn" : "tone-ok"}">${r.dirty ? "dirty" : "clean"}</span></td>
                <td data-label="Ahead/Behind"><code>+${r.ahead} / -${r.behind}</code></td>
                <td data-label="Last commit">${esc(r.last_commit)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 4. DEPLOYMENTS (INFRASTRUCTURE MONITORING ONLY — NO FÓNAMH!) ---
  function renderSystemDeploymentsHtml(data) {
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Infrastructure Deployments</h2>
          <p class="page-subtitle">Cloud service monitoring (Fly.io &amp; Railway) · ${(data.services || []).length} infrastructure services</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_deployments">↻ Refresh pollers (held)</button>
        </div>
      </div>

      <div class="held-banner" id="fonamh-boundary-notice">
        <strong>Boundary — Not Customer / Release Operations:</strong> ${esc(data.boundary_notice)}
      </div>

      <div class="sys-card-grid">
        ${(data.services || []).map((s) => `
          <article class="sys-card">
            <div class="sys-card-head">
              <h3 class="sys-card-title">${esc(s.name)}</h3>
              <span class="status-pill ${statusTone(s.status)}">${esc(s.status)}</span>
            </div>
            <div class="chip-list">
              <span class="chip">${esc(s.platform)}</span>
              <span class="chip">region: ${esc(s.region)}</span>
              <span class="chip">machines: ${s.machines}</span>
              <span class="status-pill ${statusTone(s.runtime)}">${esc(s.runtime)}</span>
            </div>
            <div class="kpi-sub">Endpoint: <code>${esc(s.url)}</code></div>
            <div class="kpi-sub">Checked: ${esc(s.checked_at)} (${esc(s.freshness)})</div>
          </article>
        `).join("")}
      </div>

      <h3>Recent Infrastructure Deploys</h3>
      <div class="callout">${esc(data.history_provenance_note)}</div>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Recent infrastructure deployments">
          <thead><tr><th>When</th><th>Service</th><th>Platform</th><th>Result</th><th>Commit</th></tr></thead>
          <tbody>
            ${(data.history || []).map((h) => `
              <tr>
                <td data-label="When"><code>${esc(h.when)}</code></td>
                <td data-label="Service"><strong>${esc(h.service)}</strong></td>
                <td data-label="Platform">${esc(h.platform)}</td>
                <td data-label="Result"><span class="status-pill ${statusTone(h.result)}">${esc(h.result)}</span></td>
                <td data-label="Commit">${esc(h.commit)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 5. SENTINEL (THREAT INTELLIGENCE — SYNTHETIC RFC 5737 IPs) ---
  function renderSystemSentinelHtml(data) {
    const st = data.stats;
    const events = (data.events || []).filter((ev) => Number(ev.score || 0) >= sysState.sentinelMinScore);
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Sentinel Threat Intelligence</h2>
          <p class="page-subtitle">Read-only threat telemetry (RFC 5737 synthetic TEST-NET IPs only; admin mutation held per REM-03)</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_sentinel">↻ Refresh (held)</button>
          <button type="button" class="btn btn-secondary" data-held-action="sentinel_admin_settings">Admin settings (held)</button>
          <a class="btn btn-secondary" href="/system/export/sentinel.csv" download>↓ Sentinel CSV</a>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Events (24h)</span><span class="kpi-val">${st.events_24h}</span></div>
        <div class="kpi-card"><span class="kpi-label">Events (7d)</span><span class="kpi-val">${st.events_7d}</span></div>
        <div class="kpi-card"><span class="kpi-label">Reports sent</span><span class="kpi-val">${st.reports_sent}</span></div>
        <div class="kpi-card"><span class="kpi-label">IPs blocked</span><span class="kpi-val">${st.ips_blocked}</span></div>
      </div>

      <div class="two-col" style="padding:0;margin-bottom:1rem">
        <div class="sub-card">
          <h3>Top offenders (24h)</h3>
          <table class="sys-table" aria-label="Top offenders">
            <thead><tr><th>IP (TEST-NET)</th><th>Events</th></tr></thead>
            <tbody>
              ${(data.top_offenders || []).map((o) => `<tr><td data-label="IP"><code>${esc(o.ip)}</code></td><td data-label="Events">${o.events}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
        <div class="sub-card">
          <h3>By project (24h)</h3>
          <table class="sys-table" aria-label="Events by project">
            <thead><tr><th>Project</th><th>Events</th></tr></thead>
            <tbody>
              ${(data.by_project || []).map((p) => `<tr><td data-label="Project"><strong>${esc(p.project)}</strong></td><td data-label="Events">${p.events}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="sys-toolbar" style="margin-bottom:0.5rem">
        <h3 style="margin:0">Recent threat events (${events.length})</h3>
        <div class="segmented-group" role="group" aria-label="Minimum threat score">
          ${[[0, "All"], [40, "Score ≥ 40"], [80, "High ≥ 80"]].map(([v, lbl]) => `
            <button type="button" class="seg-btn ${sysState.sentinelMinScore === v ? "active" : ""}" data-sent-score="${v}">${lbl}</button>
          `).join("")}
        </div>
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Recent threat events">
          <thead><tr><th>Time</th><th>IP</th><th>Path</th><th>Method</th><th>Code</th><th>Project</th><th>Score</th><th>Reported</th></tr></thead>
          <tbody>
            ${events.map((ev) => `
              <tr>
                <td data-label="Time"><code>${esc(ev.time)}</code></td>
                <td data-label="IP"><code>${esc(ev.ip)}</code></td>
                <td data-label="Path"><code>${esc(ev.path)}</code></td>
                <td data-label="Method">${esc(ev.method)}</td>
                <td data-label="Code">${ev.code}</td>
                <td data-label="Project">${esc(ev.project)}</td>
                <td data-label="Score"><span class="status-pill ${ev.score >= 80 ? "tone-err" : ev.score >= 40 ? "tone-warn" : "tone-muted"}">${ev.score}</span></td>
                <td data-label="Reported">${ev.reported ? "Yes" : "No"}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <h3>Active Blocklist (${(data.blocklist || []).length})</h3>
      <div class="chip-list">
        ${(data.blocklist || []).map((ip) => `<span class="chip chip-err">${esc(ip)}</span>`).join("")}
      </div>
      <div class="kpi-sub">${esc(data.admin_settings_held_note)}</div>
    `;
  }

  // --- 6. BUDGET & APIS ---
  function renderSystemBudgetHtml(data) {
    const pc = data.platform_costs;
    const u = data.anthropic_usage;
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Budget &amp; APIs</h2>
          <p class="page-subtitle">Platform costs in <strong>EUR</strong> (reconciled sum) · Anthropic token usage · Suim spend rollups (USD/hr)</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_budget">↻ Refresh Fly billing (held)</button>
          <a class="btn btn-secondary" href="/system/export/budget.csv" download>↓ Budget CSV</a>
          <a class="btn btn-secondary" href="/system/export/usage.csv" download>↓ Usage CSV</a>
        </div>
      </div>

      <div class="callout">${esc(pc.fx_note)}</div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Fly.io / month</span><span class="kpi-val">€${pc.fly_eur.toFixed(2)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Railway / month</span><span class="kpi-val">€${pc.railway_eur.toFixed(2)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Cloudflare</span><span class="kpi-val">€${pc.cloudflare_eur.toFixed(2)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Anthropic 30d</span><span class="kpi-val" id="bud-api-val">€${pc.anthropic_30d_eur.toFixed(2)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Total all-in (EUR)</span><span class="kpi-val" id="bud-total-val">€${pc.total_all_in_eur.toFixed(2)}</span><span class="kpi-sub">reconciled sum</span></div>
      </div>

      <h3>Anthropic Token Usage — ${esc(u.month_label)}</h3>
      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Input tokens</span><span class="kpi-val">${fmtTokens(u.input_tokens)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Output tokens</span><span class="kpi-val">${fmtTokens(u.output_tokens)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Web searches</span><span class="kpi-val">${u.web_searches}</span></div>
        <div class="kpi-card"><span class="kpi-label">Est. cost (EUR)</span><span class="kpi-val">€${u.est_cost_eur.toFixed(2)}</span></div>
      </div>

      <form class="form-card" id="bud-csv-form">
        <label class="field" style="margin-top:0">
          <span>Preview Anthropic Usage CSV Import (disposable parser — updates preview totals only)</span>
          <textarea id="bud-csv-input" rows="2" placeholder="input_tokens,output_tokens&#10;500000,100000"></textarea>
        </label>
        <button type="submit" class="btn btn-secondary">↑ Parse &amp; import preview CSV</button>
      </form>

      <div class="two-col" style="padding:0;margin-bottom:1rem">
        <div class="sub-card">
          <h3>By model</h3>
          <table class="sys-table" aria-label="Usage by model">
            <thead><tr><th>Model</th><th>Input</th><th>Output</th><th>Cost (EUR)</th></tr></thead>
            <tbody>
              ${(u.by_model || []).map((m) => `<tr><td data-label="Model"><code>${esc(m.model)}</code></td><td data-label="Input">${fmtTokens(m.input_tokens)}</td><td data-label="Output">${fmtTokens(m.output_tokens)}</td><td data-label="Cost">€${m.cost_eur.toFixed(2)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
        <div class="sub-card">
          <h3>By API key (labels only — zero secrets)</h3>
          <table class="sys-table" aria-label="Usage by API key label">
            <thead><tr><th>Key label</th><th>Input</th><th>Output</th><th>Cost (EUR)</th></tr></thead>
            <tbody>
              ${(u.by_key || []).map((k) => `<tr><td data-label="Key">${esc(k.key_label)}</td><td data-label="Input">${fmtTokens(k.input_tokens)}</td><td data-label="Output">${fmtTokens(k.output_tokens)}</td><td data-label="Cost">€${k.cost_eur.toFixed(2)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <h3>Suim Spend Rollups (USD/hr vs project cost_limit_hr)</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Suim spend rollups">
          <thead><tr><th>Project</th><th>Recent $/hr (USD)</th><th>Limit $/hr (USD)</th><th>Budget status</th><th>Note</th></tr></thead>
          <tbody>
            ${(data.suim_spend_rollups || []).map((s) => `
              <tr>
                <td data-label="Project"><strong>${esc(s.project)}</strong></td>
                <td data-label="Recent">$${s.spend_usd_per_hr.toFixed(2)}/hr</td>
                <td data-label="Limit">$${s.cost_limit_hr_usd.toFixed(2)}/hr</td>
                <td data-label="Status"><span class="status-pill ${s.over_budget ? "tone-err" : "tone-ok"}">${s.over_budget ? "over_budget" : "within_limit"}</span></td>
                <td data-label="Note">${esc(s.note)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <h3>API Costs by Project (30d) &amp; API Registry</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="API costs by project">
          <thead><tr><th>Project</th><th>Tokens in</th><th>Tokens out</th><th>Calls</th><th>Cost (EUR)</th></tr></thead>
          <tbody>
            ${(data.api_costs_by_project || []).map((r) => `
              <tr>
                <td data-label="Project"><strong>${esc(r.project)}</strong></td>
                <td data-label="Tokens in">${fmtTokens(r.tokens_in)}</td>
                <td data-label="Tokens out">${fmtTokens(r.tokens_out)}</td>
                <td data-label="Calls">${r.calls}</td>
                <td data-label="Cost">€${r.cost_eur.toFixed(2)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="API registry">
          <thead><tr><th>API</th><th>Provider</th><th>Billing</th><th>Est./mo (EUR)</th><th>Poll</th><th>Status</th></tr></thead>
          <tbody>
            ${(data.api_registry || []).map((a) => `
              <tr>
                <td data-label="API"><strong>${esc(a.api)}</strong></td>
                <td data-label="Provider">${esc(a.provider)}</td>
                <td data-label="Billing">${esc(a.billing)}</td>
                <td data-label="Est./mo">€${a.est_mo_eur.toFixed(2)}</td>
                <td data-label="Poll">${esc(a.poll)}</td>
                <td data-label="Status"><span class="status-pill ${statusTone(a.status)}">${esc(a.status)}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 7. MNEMOS ---
  function renderSystemMnemosHtml(data) {
    const st = data.stats;
    const hits = sysState.mnemosResults?.hits || null;
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Mnemos Memory System</h2>
          <p class="page-subtitle">Collection composition, 7d ingest activity, and server-scoped memory search</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_mnemos">↻ Refresh (held)</button>
          <button type="button" class="btn btn-secondary" data-held-action="mnemos_ingest">+ Ingest document (held · REM-07)</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Documents</span><span class="kpi-val">${Number(st.total).toLocaleString()}</span></div>
        <div class="kpi-card"><span class="kpi-label">Date range</span><span class="kpi-val" style="font-size:1rem">${esc(st.date_range)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Undated</span><span class="kpi-val">${st.undated}</span></div>
        <div class="kpi-card"><span class="kpi-label">Last update</span><span class="kpi-val" style="font-size:1rem">${esc(st.last_update)}</span></div>
      </div>

      <div class="two-col" style="padding:0;margin-bottom:1rem">
        <div class="sub-card">
          <h3>Composition by source</h3>
          <table class="sys-table" aria-label="Mnemos composition">
            <thead><tr><th>Source</th><th>Docs</th><th>%</th></tr></thead>
            <tbody>
              ${(data.composition || []).map((c) => `<tr><td data-label="Source"><strong>${esc(c.source)}</strong></td><td data-label="Docs">${c.docs.toLocaleString()}</td><td data-label="%">${c.pct}%</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
        <div class="sub-card">
          <h3>Recent activity (7d)</h3>
          <table class="sys-table" aria-label="Mnemos 7d activity">
            <thead><tr><th>Date</th><th>Chunks</th></tr></thead>
            <tbody>
              ${(data.activity_7d || []).map((a) => `<tr><td data-label="Date"><code>${esc(a.date)}</code></td><td data-label="Chunks">${a.chunks}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <form class="form-card" id="mn-search-form">
        <h3 style="margin-top:0">Search memory (server-scoped synthetic corpus)</h3>
        <div class="action-row-inline">
          <label class="sr-only" for="mn-q">Search Mnemos</label>
          <input id="mn-q" type="search" value="${esc(sysState.mnemosQuery)}" placeholder="Search memory (e.g. Lily, MCP, Wave 12)…" style="min-height:44px;flex:1;min-width:180px;padding:0.45rem 0.7rem;border:1px solid var(--border-ui);border-radius:6px;background:var(--surface)">
          <label class="sr-only" for="mn-filter">Source filter</label>
          <select id="mn-filter" style="min-height:44px;padding:0.45rem 0.7rem;border:1px solid var(--border-ui);border-radius:6px;background:var(--surface)">
            ${[["all", "All"], ["nonfiction", "Nonfiction"], ["personal", "Personal"], ["project", "Project"]].map(([v, lbl]) => `
              <option value="${v}" ${sysState.mnemosFilter === v ? "selected" : ""}>${lbl}</option>
            `).join("")}
          </select>
          <button type="submit" class="btn btn-primary" id="mn-search-btn">Search</button>
        </div>
      </form>

      <div id="mn-results-box">
        ${hits === null ? '<div class="kpi-sub">Enter a query and click Search to query scoped Mnemos entries.</div>' : hits.length ? `
          <div class="sys-card-grid">
            ${hits.map((h) => `
              <article class="sys-card">
                <div class="sys-card-head">
                  <h4 class="sys-card-title">${esc(h.title)}</h4>
                  <span class="status-pill tone-info">${esc(h.source)} · ${Math.round(h.score * 100)}%</span>
                </div>
                <p style="margin:0;font-size:0.9rem">${esc(h.snippet)}</p>
                <div class="kpi-sub">${esc(h.date)} · ID: <code>${esc(h.doc_id)}</code></div>
              </article>
            `).join("")}
          </div>
        ` : '<div class="empty-box">No memory documents matched your query in the active preview scope.</div>'}
      </div>
    `;
  }

  // --- 8. MCP MANIFEST RECONCILIATION (14 vs LEGACY 6) ---
  function renderSystemMcpHtml(data) {
    const allEntries = data.entries || [];
    const filtered = allEntries.filter((e) => {
      if (sysState.mcpFilter === "legacy6") return e.in_legacy_v1_router;
      if (sysState.mcpFilter === "manifest_only") return !e.in_legacy_v1_router;
      if (sysState.mcpFilter === "local_mesh") return e.topology === "local_mesh";
      if (sysState.mcpFilter === "aliases") return (e.client_aliases || []).length > 0;
      return true;
    });

    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">MCP Fleet Inventory &amp; Reconciliation</h2>
          <p class="page-subtitle">${esc(data.manifest_source)}</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="check_mcp_all">↻ Check all (held — no blind probes)</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Manifest inventory</span><span class="kpi-val" id="mcp-manifest-count">${data.manifest_entry_count}</span><span class="kpi-sub">fleet.toml (3e69120)</span></div>
        <div class="kpi-card"><span class="kpi-label">Legacy v1 router</span><span class="kpi-val">${data.legacy_v1_router_count}</span><span class="kpi-sub">hard-coded in mcp_status.py</span></div>
        <div class="kpi-card"><span class="kpi-label">Evidenced client aliases</span><span class="kpi-val">${data.evidenced_client_alias_count}</span><span class="kpi-sub">ainm-ay, ainm3 → 1 deploy</span></div>
        <div class="kpi-card"><span class="kpi-label">Blind probes run</span><span class="kpi-val">0</span><span class="kpi-sub">unprobed stays unknown</span></div>
      </div>

      <div class="callout">
        <strong>Manifest reconciliation contract (Iris consumer):</strong> Distinguishes <em>source inventory</em>, <em>actual deployment</em>, <em>evidenced client aliases</em> (<code>ainm-ay</code> &amp; <code>ainm3</code> map to one Ainm deployment — 3 connectors ≠ 3 deployments), <em>topology</em> (local mesh vs cloud), <em>health</em>, <em>authenticated probe</em>, <em>version</em>, <em>freshness</em>, and <em>unknown</em>. Zero invented health or blind probes.
      </div>

      <div class="sys-toolbar" style="margin-bottom:0.65rem">
        <div class="segmented-group" role="group" aria-label="Filter MCP entries">
          ${[
            ["all", `All (${allEntries.length})`],
            ["manifest_only", `Missing from v1 (${allEntries.filter((e) => !e.in_legacy_v1_router).length})`],
            ["legacy6", `Legacy 6 (${allEntries.filter((e) => e.in_legacy_v1_router).length})`],
            ["local_mesh", "Local mesh"],
            ["aliases", "Client aliases"],
          ].map(([v, lbl]) => `
            <button type="button" class="seg-btn ${sysState.mcpFilter === v ? "active" : ""}" data-mcp-filter="${v}">${lbl}</button>
          `).join("")}
        </div>
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="MCP fleet manifest reconciliation">
          <thead>
            <tr>
              <th>Server ID &amp; source</th>
              <th>Deployment &amp; client aliases</th>
              <th>Topology</th>
              <th>Health vs Auth probe</th>
              <th>Version &amp; freshness</th>
            </tr>
          </thead>
          <tbody>
            ${filtered.map((e) => `
              <tr>
                <td data-label="Server ID">
                  <strong>${esc(e.display_name)}</strong> (<code>${esc(e.server_id)}</code>)
                  <div class="kpi-sub">${e.in_legacy_v1_router ? "In legacy v1 6-list" : "Manifest-only (not in v1 router)"}</div>
                  ${e.legacy_description_drift ? `<div class="kpi-sub">⚠ ${esc(e.legacy_description_drift)}</div>` : ""}
                </td>
                <td data-label="Deployment">
                  <div><code>${esc(e.deployment_id)}</code></div>
                  <div class="kpi-sub">${esc(e.deployment_label)}</div>
                  ${(e.client_aliases || []).length ? `
                    <div class="chip-list">
                      ${e.client_aliases.map((a) => `<span class="chip chip-info" title="${esc(a.evidence_ref)}">alias: ${esc(a.alias)}</span>`).join("")}
                    </div>
                    <div class="kpi-sub">${esc(e.alias_evidence)}</div>
                  ` : ""}
                </td>
                <td data-label="Topology">
                  <span class="status-pill ${e.topology === "local_mesh" ? "tone-info" : e.topology === "cloud" ? "tone-ok" : "tone-muted"}">${esc(e.topology)}</span>
                  <div class="kpi-sub">${esc(e.inventory_state)}</div>
                </td>
                <td data-label="Health vs Auth">
                  <div>Health: <span class="status-pill tone-muted">${esc(e.health_status)}</span></div>
                  <div style="margin-top:0.25rem">Auth probe: <span class="status-pill tone-muted">${esc(e.authenticated_probe_status)}</span></div>
                </td>
                <td data-label="Version &amp; freshness">
                  <div><code>foxxe_mcp: ${esc(e.version?.foxxe_mcp || "unknown")}</code></div>
                  <div class="kpi-sub">${esc(e.freshness?.age_label || "Unknown")}</div>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  async function loadSystemCategory(category, ctx) {
    if (category === "worklog") {
      const r = await ctx.apiGet(`/system/worklog?days=${sysState.worklogDays}`);
      ctx.state.systemData.worklog = r.data;
    } else if (category === "projects") {
      const r = await ctx.apiGet("/system/projects");
      ctx.state.systemData.projects = r.data;
    } else if (category === "machines") {
      const r = await ctx.apiGet("/system/machines");
      ctx.state.systemData.machines = r.data;
    } else if (category === "deployments") {
      const r = await ctx.apiGet("/system/deployments");
      ctx.state.systemData.deployments = r.data;
    } else if (category === "sentinel") {
      const r = await ctx.apiGet("/system/sentinel");
      ctx.state.systemData.sentinel = r.data;
    } else if (category === "budget") {
      const r = await ctx.apiGet("/system/budget");
      ctx.state.systemData.budget = r.data;
    } else if (category === "mnemos") {
      const r = await ctx.apiGet("/system/mnemos");
      ctx.state.systemData.mnemos = r.data;
    } else if (category === "mcp") {
      const r = await ctx.apiGet("/system/mcp");
      ctx.state.systemData.mcp = r.data;
    }
  }

  async function renderSystemMode(root, ctx) {
    const cat = ctx.state.systemCategory || "worklog";
    if (!ctx.state.systemData[cat]) {
      root.innerHTML = renderSystemShell(cat, '<div class="loading-box">Loading System category…</div>', ctx);
      await loadSystemCategory(cat, ctx);
      if (ctx.state.mode !== "system" || (ctx.state.systemCategory || "worklog") !== cat) {
        return;
      }
    }
    const data = ctx.state.systemData[cat];
    let bodyHtml = "";
    if (cat === "worklog") bodyHtml = renderWorklogHtml(data, ctx.state.search);
    else if (cat === "projects") bodyHtml = renderSystemProjectsHtml(data, ctx.state.search);
    else if (cat === "machines") bodyHtml = renderSystemMachinesHtml(data);
    else if (cat === "deployments") bodyHtml = renderSystemDeploymentsHtml(data);
    else if (cat === "sentinel") bodyHtml = renderSystemSentinelHtml(data);
    else if (cat === "budget") bodyHtml = renderSystemBudgetHtml(data);
    else if (cat === "mnemos") bodyHtml = renderSystemMnemosHtml(data);
    else bodyHtml = renderSystemMcpHtml(data);

    root.innerHTML = renderSystemShell(cat, bodyHtml, ctx);
    bindSystemEvents(root, ctx);
  }

  function bindSystemEvents(root, ctx) {
    const backBtn = root.querySelector("#sys-back-command");
    if (backBtn) {
      backBtn.addEventListener("click", () => {
        ctx.state.mode = "command";
        window.location.hash = "#/command";
        ctx.render();
      });
    }

    root.querySelectorAll("[data-sys-cat]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        sysState.feedback = "";
        ctx.state.systemCategory = btn.dataset.sysCat;
        const targetHash = `#/system/${ctx.state.systemCategory}`;
        if (window.location.hash !== targetHash) {
          window.history.replaceState(null, "", targetHash);
        }
        await loadSystemCategory(ctx.state.systemCategory, ctx);
        await renderSystemMode(root, ctx);
      });
    });

    // Held consequential actions
    root.querySelectorAll("[data-held-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await ctx.apiPost("/system/held-action", {
          action: btn.dataset.heldAction,
          target: btn.dataset.heldTarget || "",
        });
        sysState.feedback = `${res.data.reason} (Receipt: ${res.data.receipt_uid || "held"} · authority_conferred = 0)`;
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    });

    // Work log controls
    const wlToggle = root.querySelector("#wl-toggle-form");
    if (wlToggle) {
      wlToggle.addEventListener("click", () => {
        sysState.worklogFormOpen = !sysState.worklogFormOpen;
        renderSystemMode(root, ctx);
      });
    }
    const wlCancel = root.querySelector("#wl-f-cancel");
    if (wlCancel) {
      wlCancel.addEventListener("click", () => {
        sysState.worklogFormOpen = false;
        renderSystemMode(root, ctx);
      });
    }
    const wlForm = root.querySelector("#wl-add-form");
    if (wlForm) {
      wlForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await ctx.apiPost("/system/worklog", {
          project_uid: root.querySelector("#wl-f-project").value,
          session_type: root.querySelector("#wl-f-type").value,
          minutes: Number(root.querySelector("#wl-f-minutes").value),
          notes: root.querySelector("#wl-f-notes").value,
        });
        if (!res.ok) {
          sysState.feedback = `Error: ${res.data.error}`;
        } else {
          sysState.worklogFormOpen = false;
          sysState.feedback = res.data.reason;
          await loadSystemCategory("worklog", ctx);
        }
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }
    root.querySelectorAll("[data-wl-range]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        sysState.worklogDays = Number(btn.dataset.wlRange);
        await loadSystemCategory("worklog", ctx);
        await renderSystemMode(root, ctx);
      });
    });
    root.querySelectorAll("[data-wl-delete]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await fetch(`/system/worklog/${encodeURIComponent(btn.dataset.wlDelete)}`, { method: "DELETE" });
        const data = await res.json();
        sysState.feedback = res.ok ? data.reason : `Error: ${data.error}`;
        await loadSystemCategory("worklog", ctx);
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    });

    // Projects controls
    root.querySelectorAll("[data-sp-layout]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sysState.projectsLayout = btn.dataset.spLayout;
        renderSystemMode(root, ctx);
      });
    });
    root.querySelectorAll("[data-sp-health]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.dataset.spHealth;
        sysState.projectsHealthFilter = sysState.projectsHealthFilter === val ? "all" : val;
        renderSystemMode(root, ctx);
      });
    });
    const constSel = root.querySelector("#sp-const-filter");
    if (constSel) {
      constSel.addEventListener("change", () => {
        sysState.projectsConstellation = constSel.value;
        renderSystemMode(root, ctx);
      });
    }
    const spAddBtn = root.querySelector("#sp-toggle-add");
    if (spAddBtn) {
      spAddBtn.addEventListener("click", () => {
        sysState.projectsAddOpen = !sysState.projectsAddOpen;
        renderSystemMode(root, ctx);
      });
    }
    const spAddCancel = root.querySelector("#sp-add-cancel");
    if (spAddCancel) {
      spAddCancel.addEventListener("click", () => {
        sysState.projectsAddOpen = false;
        renderSystemMode(root, ctx);
      });
    }
    const spAddForm = root.querySelector("#sp-add-form");
    if (spAddForm) {
      spAddForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await ctx.apiPost("/system/projects", {
          name: root.querySelector("#sp-f-name").value,
          v1_status: root.querySelector("#sp-f-status").value,
          constellation: root.querySelector("#sp-f-const").value,
          phase: root.querySelector("#sp-f-phase").value,
        });
        sysState.feedback = res.ok ? res.data.reason : `Error: ${res.data.error}`;
        if (res.ok) {
          sysState.projectsAddOpen = false;
          await loadSystemCategory("projects", ctx);
        }
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }
    root.querySelectorAll("[data-sp-expand]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const uid = btn.dataset.spExpand;
        sysState.expandedProjectUid = uid;
        const r = await ctx.apiGet(`/system/projects/${encodeURIComponent(uid)}/commits?days=${sysState.projectCommitDays}`);
        if (r.ok) sysState.projectCommitCache[uid] = r.data.series;
        await renderSystemMode(root, ctx);
      });
    });
    const spCloseDetail = root.querySelector("#sp-close-detail");
    if (spCloseDetail) {
      spCloseDetail.addEventListener("click", () => {
        sysState.expandedProjectUid = null;
        renderSystemMode(root, ctx);
      });
    }
    root.querySelectorAll("[data-sp-commit-days]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        sysState.projectCommitDays = Number(btn.dataset.spCommitDays);
        if (sysState.expandedProjectUid) {
          const r = await ctx.apiGet(`/system/projects/${encodeURIComponent(sysState.expandedProjectUid)}/commits?days=${sysState.projectCommitDays}`);
          if (r.ok) sysState.projectCommitCache[sysState.expandedProjectUid] = r.data.series;
        }
        await renderSystemMode(root, ctx);
      });
    });
    root.querySelectorAll("[data-sp-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sysState.editingProjectUid = btn.dataset.spEdit;
        renderSystemMode(root, ctx);
      });
    });
    const speCancel = root.querySelector("#spe-cancel");
    if (speCancel) {
      speCancel.addEventListener("click", () => {
        sysState.editingProjectUid = null;
        renderSystemMode(root, ctx);
      });
    }
    const speForm = root.querySelector("#sp-edit-form");
    if (speForm) {
      speForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const uid = speForm.dataset.editUid;
        const res = await fetch(`/system/projects/${encodeURIComponent(uid)}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: root.querySelector("#spe-name").value,
            v1_status: root.querySelector("#spe-status").value,
            phase: root.querySelector("#spe-phase").value,
            constellation: root.querySelector("#spe-const").value,
            notes: root.querySelector("#spe-notes").value,
          }),
        });
        const data = await res.json();
        sysState.feedback = res.ok ? data.reason : `Error: ${data.error}`;
        if (res.ok) {
          sysState.editingProjectUid = null;
          await loadSystemCategory("projects", ctx);
        }
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }
    root.querySelectorAll("[data-kb-move]").forEach((sel) => {
      sel.addEventListener("change", async () => {
        const uid = sel.dataset.kbMove;
        const res = await fetch(`/system/projects/${encodeURIComponent(uid)}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ v1_status: sel.value }),
        });
        const data = await res.json();
        sysState.feedback = res.ok ? `Moved project to ${sel.value} (preview state only).` : `Error: ${data.error}`;
        await loadSystemCategory("projects", ctx);
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    });
    root.querySelectorAll("[data-ms-toggle]").forEach((cb) => {
      cb.addEventListener("change", async () => {
        const mid = cb.dataset.msToggle;
        const res = await fetch(`/system/milestones/${encodeURIComponent(mid)}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ done: cb.checked }),
        });
        const data = await res.json();
        sysState.feedback = res.ok ? data.reason : `Error: ${data.error}`;
        await loadSystemCategory("projects", ctx);
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    });
    const msForm = root.querySelector("#sp-add-ms-form");
    if (msForm) {
      msForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const title = root.querySelector("#sp-ms-title").value.trim();
        if (!title) return;
        const res = await ctx.apiPost(`/system/projects/${encodeURIComponent(msForm.dataset.msProj)}/milestones`, { title });
        sysState.feedback = res.ok ? "Milestone added to disposable preview state." : `Error: ${res.data.error}`;
        await loadSystemCategory("projects", ctx);
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }

    // Machines auth drawer hook
    root.querySelectorAll("[data-machine-auth]").forEach((btn) => {
      btn.addEventListener("click", () => ctx.openMachineAuthDrawer(btn.dataset.machineAuth));
    });

    // Sentinel score filter
    root.querySelectorAll("[data-sent-score]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sysState.sentinelMinScore = Number(btn.dataset.sentScore);
        renderSystemMode(root, ctx);
      });
    });

    // Budget CSV preview import
    const budForm = root.querySelector("#bud-csv-form");
    if (budForm) {
      budForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const csvText = root.querySelector("#bud-csv-input").value;
        const res = await ctx.apiPost("/system/budget/import-csv", { csv_text: csvText });
        sysState.feedback = res.ok
          ? `${res.data.reason} (+${res.data.rows_parsed} rows, +€${res.data.added_cost_eur.toFixed(2)})`
          : `Error: ${res.data.error}`;
        if (res.ok) await loadSystemCategory("budget", ctx);
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }

    // Mnemos search
    const mnForm = root.querySelector("#mn-search-form");
    if (mnForm) {
      mnForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        sysState.mnemosQuery = root.querySelector("#mn-q").value;
        sysState.mnemosFilter = root.querySelector("#mn-filter").value;
        const res = await ctx.apiPost("/system/mnemos/search", {
          query: sysState.mnemosQuery,
          filter: sysState.mnemosFilter,
        });
        sysState.mnemosResults = res.ok ? res.data : { hits: [] };
        sysState.feedback = `Mnemos search returned ${sysState.mnemosResults.hits.length} scoped fixture hit(s).`;
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }

    // MCP filter
    root.querySelectorAll("[data-mcp-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sysState.mcpFilter = btn.dataset.mcpFilter;
        renderSystemMode(root, ctx);
      });
    });
  }

  window.RialuSystemViews = {
    CATEGORIES: SYSTEM_CATEGORIES,
    loadSystemCategory,
    renderSystemMode,
    resetLocalState: () => {
      sysState.feedback = "";
      sysState.mnemosResults = null;
      sysState.expandedProjectUid = null;
      sysState.editingProjectUid = null;
      sysState.projectsHealthFilter = "all";
      sysState.projectsConstellation = "all";
      sysState.mcpFilter = "all";
    },
  };
})();
