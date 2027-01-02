/* Rialú Wave 13 — System Mode Views (8 Categories Wired to Iris PortfolioReadService)
 * Consumes canonical /api/system/ read-only endpoints backed by Iris's
 * `v2_portfolio_read.PortfolioReadService` (disposable read-only SQLite fixture)
 * and Poppy's `OpsIntegrationComposition` (worker auth & CoderAdapterPlanner).
 *
 * Zero reliance on `ux/rialu-006-ops/preview_api.py` or `system_fixtures.py`.
 * Zero external CDN assets, zero password inputs, zero live probes, zero Fónamh coupling.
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
    projectsLayout: "cards", // cards | list | kanban | timeline
    projectsHealthFilter: "all", // all | stale-active | no-trigger | narrative-stale | healthy
    projectsConstellation: "all",
    expandedProjectUid: null,
    projectCommitDays: 90,
    projectCommitCache: {},
    sentinelMinScore: 0,
    mnemosQuery: "",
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

  function startedIcon(src) {
    if (src === "rian") return "◈ Rian";
    if (src === "github") return "⌥ GitHub";
    if (src === "manual") return "✎ Manual";
    return "○ Unknown";
  }

  function statusTone(st) {
    const s = String(st || "").toLowerCase();
    if (["healthy", "running", "deployed", "shipped", "active", "ok", "verified_ok", "fresh", "available", "within_limit"].includes(s)) return "tone-ok";
    if (["deploying", "development", "research", "sleeping", "stale-active", "narrative-stale", "waiting", "stale", "degraded", "degraded_timeout_observed", "auth_required_401"].includes(s)) return "tone-warn";
    if (["error", "down", "over_budget", "unevidenced", "unavailable"].includes(s)) return "tone-err";
    if (["held", "alias_reconciled", "unprobeable_from_cloud", "evidenced_trial"].includes(s)) return "tone-held";
    return "tone-muted";
  }

  function scopeQs(ctx) {
    return `scope=${encodeURIComponent(ctx.state.activeScope || "owner")}`;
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
      const commits = slice.reduce((a, r) => a + Number(r.commits ?? r.total_commits ?? 0), 0);
      const loc = slice.reduce(
        (a, r) => a + Number(r.loc_changed ?? (Number(r.lines_added || 0) + Number(r.lines_removed || 0))),
        0
      );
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
    const barW = Math.max(8, Math.min(24, barSlot * 0.54));

    const bars = buckets
      .map((b, idx) => {
        const bh = Math.round((b.commits / maxC) * plotH);
        const x = padL + idx * barSlot + (barSlot - barW) / 2;
        const y = padT + plotH - bh;
        return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, bh)}" rx="2" fill="var(--brand)"><title>${esc(b.label)}..${esc(b.end)}: ${b.commits} commits, ${b.loc.toLocaleString()} LOC</title></rect>`;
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
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}: ${totalCommits} commits and ${totalLoc.toLocaleString()} lines changed across ${series.length} active day(s)">
        <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--border-ui)" stroke-width="1"/>
        <line x1="${padL}" y1="${padT}" x2="${W - padR}" y2="${padT}" stroke="var(--border-subtle)" stroke-dasharray="3 3" stroke-width="1"/>
        ${bars}
        ${buckets.length > 1 ? `<polyline fill="none" stroke="var(--warn-fg)" stroke-width="2.5" points="${points}"/>` : ""}
        <text x="${padL}" y="${H - 8}" font-size="11" fill="var(--text-muted)">${esc(startLbl)}</text>
        <text x="${(W / 2).toFixed(0)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--text-muted)">${esc(midLbl)}</text>
        <text x="${W - padR}" y="${H - 8}" text-anchor="end" font-size="11" fill="var(--text-muted)">${esc(endLbl)}</text>
        <text x="${padL - 4}" y="${padT + 10}" text-anchor="end" font-size="10" fill="var(--text-muted)">${maxC}</text>
        <text x="${W - padR + 4}" y="${padT + 10}" text-anchor="start" font-size="10" fill="var(--warn-fg)">${fmtTokens(maxL)}</text>
      </svg>
      <div class="chart-legend">
        <span class="legend-item"><span class="legend-swatch" style="background:var(--brand)"></span> Commits (${totalCommits} total)</span>
        <span class="legend-item"><span class="legend-swatch" style="background:var(--warn-fg)"></span> LOC changed (${totalLoc.toLocaleString()} total)</span>
        <span class="legend-item">Window: ${sysState.worklogDays} days · PortfolioReadService · zero external chart CDN</span>
      </div>
    `;
  }

  function renderFeedbackBox() {
    if (!sysState.feedback) return "";
    return `<div class="callout inline-feedback" id="system-feedback" role="status">${esc(sysState.feedback)}</div>`;
  }

  function renderSystemShell(activeCategory, bodyHtml, ctx, data) {
    const scopeObj = ctx.state.portfolio?.scope || {};
    const scopeRole = scopeObj.actor_role || ctx.state.activeScope || "owner";
    const contractVer = data?.contract_version || "system-read/0.1";
    return `
      <div class="page-heading">
        <div>
          <h1>System</h1>
          <p class="page-subtitle">
            Rialú registers &amp; infrastructure telemetry · 8 categories via Iris <code>PortfolioReadService</code> · scope: ${esc(scopeRole)}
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
          <span><strong>Source provenance:</strong> Iris <code>v2_portfolio_read.PortfolioReadService</code> (read-only disposable SQLite fixture · <code>${esc(contractVer)}</code> · <code>live_data_connected=false</code>)</span>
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
  function renderWorklogHtml(data, search, ctx) {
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
          <p class="page-subtitle">Read-only <code>PortfolioReadService</code> worklog, multi-machine <code>[auto-git]</code> hash union, and commit LOC series</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_loc">↻ Refresh LOC (held)</button>
          <a class="btn btn-secondary" href="/api/system/export/worklog.csv?days=${sysState.worklogDays}&amp;${scopeQs(ctx)}" download>↓ Worklog CSV</a>
          <button type="button" class="btn btn-secondary" data-held-action="log_manual_worklog">+ Log session (held)</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">This week</span><span class="kpi-val" id="wl-kpi-min">${st.week_minutes}m</span><span class="kpi-sub">minutes logged</span></div>
        <div class="kpi-card"><span class="kpi-label">Sessions (7d)</span><span class="kpi-val" id="wl-kpi-sess">${st.sessions_7d}</span><span class="kpi-sub">${st.total_scoped_entries} scoped total</span></div>
        <div class="kpi-card"><span class="kpi-label">Top project</span><span class="kpi-val">${esc(st.top_project)}</span><span class="kpi-sub">${st.top_project_minutes ? `${st.top_project_minutes}m this week` : "scoped fixture"}</span></div>
        <div class="kpi-card"><span class="kpi-label">Lines changed</span><span class="kpi-val">+${st.loc_added_week} / -${st.loc_deleted_week}</span><span class="kpi-sub">${st.loc_changed_week.toLocaleString()} LOC week</span></div>
        <div class="kpi-card"><span class="kpi-label">Streak</span><span class="kpi-val">${st.streak_days}d</span><span class="kpi-sub">consecutive days</span></div>
      </div>

      <div class="svg-chart-wrap" id="wl-build-chart">
        <div class="sys-toolbar" style="margin-bottom:0.65rem">
          <strong>Build Activity (Commits + LOC overlay · Window: ${data.days} days)</strong>
          <div class="sys-toolbar-group">
            <div class="segmented-group" role="group" aria-label="Build activity range">
              ${[30, 90, 365].map((d) => `
                <button type="button" class="seg-btn ${sysState.worklogDays === d ? "active" : ""}" data-wl-range="${d}">${d === 365 ? "1y" : `${d}d`}</button>
              `).join("")}
            </div>
            <a class="btn btn-secondary" href="/api/system/export/commits.csv?days=${sysState.worklogDays}&amp;${scopeQs(ctx)}" download>↓ Commits CSV</a>
          </div>
        </div>
        ${renderBuildActivitySvg(data.commit_series, "Global Build Activity")}
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Work log sessions">
          <thead>
            <tr>
              <th>Date</th><th>Project</th><th>Type</th><th>Min</th><th>LOC</th><th>Source &amp; notes</th>
            </tr>
          </thead>
          <tbody>
            ${entries.length ? entries.map((e) => `
              <tr>
                <td data-label="Date"><code>${esc(e.date)}</code></td>
                <td data-label="Project"><strong>${esc(e.project_name)}</strong><div class="kpi-sub">${esc(e.project_status)}</div></td>
                <td data-label="Type"><span class="status-pill tone-info">${esc(e.session_type)}</span></td>
                <td data-label="Min">${e.minutes}m</td>
                <td data-label="LOC"><code>+${e.loc_added} / -${e.loc_deleted}</code></td>
                <td data-label="Notes">
                  <div>${esc(e.notes)}</div>
                  <div class="kpi-sub">${esc(e.source_kind)} · commits: ${e.commit_count}</div>
                </td>
              </tr>
            `).join("") : '<tr><td colspan="6">No worklog entries match current search.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 2. SYSTEM PROJECTS PORTFOLIO (CENSUS + 4 VIEWS + DIVERGENCE) ---
  function renderSystemProjectsHtml(data, search, ctx) {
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

    const expandedProj = sysState.expandedProjectUid
      ? allProjs.find((p) => p.project_uid === sysState.expandedProjectUid)
      : null;

    let layoutHtml = "";
    if (sysState.projectsLayout === "cards") {
      const grouped = new Map();
      filtered.forEach((p) => {
        const k = p.constellation || "ungrouped";
        if (!grouped.has(k)) grouped.set(k, []);
        grouped.get(k).push(p);
      });
      layoutHtml = [...grouped.entries()].map(([constName, list]) => `
        <h3 style="margin:0.85rem 0 0.5rem">Programme: ${esc(constName)} (${list.length})</h3>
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
                <span class="chip">${startedIcon(p.started_at_source)} ${esc(p.started_at_display)}</span>
                <span class="chip">${p.commits_7d} commits / 7d</span>
              </div>
              <div class="action-row-inline" style="margin-top:auto">
                <button type="button" class="btn btn-secondary" data-sp-expand="${esc(p.project_uid)}">Details &amp; commits</button>
                <button type="button" class="btn btn-secondary" data-held-action="edit_project" data-held-target="${esc(p.project_uid)}">Edit (held)</button>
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
              <tr><th>Project</th><th>Status &amp; deployment</th><th>Health &amp; narrative</th><th>Started</th><th>7d commits</th><th>Actions</th></tr>
            </thead>
            <tbody>
              ${filtered.map((p) => `
                <tr>
                  <td data-label="Project"><strong>${esc(p.name)}</strong><div class="kpi-sub">${esc(p.constellation)} · ${esc(p.phase)}</div></td>
                  <td data-label="Status"><span class="status-pill ${statusTone(p.v1_status)}">${esc(p.v1_status)}</span> <span class="status-pill ${statusTone(p.runtime)}">${esc(p.deployment_target)}</span></td>
                  <td data-label="Health"><span class="status-pill ${statusTone(p.health)}">${esc(p.health)}</span>${p.narrative_health === "narrative-stale" ? ` <span class="status-pill tone-warn">narrative-stale</span>` : ""}</td>
                  <td data-label="Started"><code>${esc(p.started_at_display)}</code> (${esc(p.started_at_source)})</td>
                  <td data-label="7d commits">${p.commits_7d}</td>
                  <td data-label="Actions"><button type="button" class="btn btn-secondary" data-sp-expand="${esc(p.project_uid)}">Inspect</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    } else if (sysState.projectsLayout === "kanban") {
      const cols = ["research", "development", "running", "deployed", "paused", "archived"];
      layoutHtml = `
        <div class="kanban-grid" aria-label="Projects Kanban board">
          ${cols.map((stName) => {
            const colItems = filtered.filter((p) => p.v1_status === stName);
            return `
              <div class="kanban-col" data-kanban-col="${stName}">
                <div class="kanban-col-head"><span>${esc(stName)}</span><span>${colItems.length}</span></div>
                ${colItems.length ? colItems.map((p) => `
                  <div class="kanban-item">
                    <strong>${esc(p.name)}</strong>
                    <div class="kpi-sub">${esc(p.constellation)} · ${p.commits_7d}c/7d</div>
                    <button type="button" class="btn btn-secondary" data-held-action="move_project_status" data-held-target="${esc(p.project_uid)}">Change status (held)</button>
                  </div>
                `).join("") : '<div class="kpi-sub">No projects</div>'}
              </div>
            `;
          }).join("")}
        </div>
      `;
    } else {
      // Timeline using started_at provenance (explicitly never created_at!)
      const minDate = new Date("2025-01-01").getTime();
      const maxDate = new Date("2027-01-15").getTime();
      const span = Math.max(1, maxDate - minDate);
      layoutHtml = `
        <div class="callout">${esc(data.epistemic_note)}</div>
        <div class="timeline-list" aria-label="Projects timeline">
          ${filtered.map((p) => {
            if (!p.started_at) {
              return `
                <div class="timeline-row">
                  <div>
                    <strong>${esc(p.name)}</strong>
                    <div class="kpi-sub">○ Unknown started_at (not conflated with created_at)</div>
                  </div>
                  <div class="timeline-track"><div class="kpi-sub" style="padding:0.25rem 0.5rem">Start date unknown</div></div>
                </div>
              `;
            }
            const tStart = Math.max(minDate, Math.min(maxDate, new Date(p.started_at).getTime()));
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
              <h3 style="margin:0">${esc(expandedProj.name)} — Project Census &amp; Activity</h3>
              <div class="kpi-sub">${esc(expandedProj.constellation)} · Started ${esc(expandedProj.started_at_display)} (${esc(expandedProj.started_at_source)}) · ${esc(expandedProj.notes)}</div>
            </div>
            <div class="sys-toolbar-group">
              <button type="button" class="btn btn-secondary" data-held-action="check_project_status" data-held-target="${esc(expandedProj.project_uid)}">↻ Check status (held)</button>
              <button type="button" class="btn btn-secondary" id="sp-close-detail">Close</button>
            </div>
          </div>

          ${cachedSeries ? `
            <div class="svg-chart-wrap">
              <div class="sys-toolbar" style="margin-bottom:0.4rem">
                <strong>Per-project Commit Activity (${sysState.projectCommitDays}d)</strong>
                <div class="sys-toolbar-group">
                  ${[30, 90, 365].map((d) => `<button type="button" class="seg-btn ${sysState.projectCommitDays === d ? "active" : ""}" data-sp-commit-days="${d}">${d === 365 ? "1y" : `${d}d`}</button>`).join("")}
                  <a class="btn btn-secondary" href="/api/system/projects/${encodeURIComponent(expandedProj.project_uid)}/commits?days=${sysState.projectCommitDays}&amp;format=csv&amp;${scopeQs(ctx)}" download>↓ CSV</a>
                </div>
              </div>
              ${renderBuildActivitySvg(cachedSeries, `${expandedProj.name} Commit Activity`)}
            </div>
          ` : ""}
        </div>
      `;
    }

    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Projects Portfolio Census</h2>
          <p class="page-subtitle">
            ${filtered.length} of ${data.total_projects} PortfolioReadService fixture projects
            (${data.active_projects} active, ${data.archived_projects} archived; ${data.census.matched_with_started_at} with started_at, ${data.census.unknown_started_at_count} unknown; zero fake live records)
          </p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="review_milestones">↻ Review milestones (held)</button>
          <a class="btn btn-secondary" href="/api/system/export/projects.csv?${scopeQs(ctx)}" download>↓ Projects CSV</a>
          <button type="button" class="btn btn-secondary" data-held-action="create_project">+ New project (held)</button>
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
          <span class="kpi-label">Narrative-stale</span><span class="kpi-val">${div.narrative_stale}</span><span class="kpi-sub">commits since note</span>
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
          <label class="sr-only" for="sp-const-filter">Filter by programme</label>
          <select id="sp-const-filter" style="min-height:44px;padding:0.45rem 0.7rem;border:1px solid var(--border-ui);border-radius:6px;background:var(--surface)">
            <option value="all">All programmes</option>
            ${(data.constellations || []).map((c) => `<option value="${esc(c)}" ${sysState.projectsConstellation === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
        </div>
      </div>

      ${detailHtml}
      ${layoutHtml}

      <div class="form-card">
        <div class="sys-toolbar" style="margin-bottom:0.5rem">
          <strong>Untracked GitHub repos (${(data.untracked_repos || []).length}) &amp; Repo Actions (held)</strong>
          <div class="sys-toolbar-group">
            <button type="button" class="btn btn-secondary" data-held-action="refresh_github_repos">↻ Refresh repos (held)</button>
            <button type="button" class="btn btn-secondary" data-held-action="create_github_repo">+ Create GitHub repo (held)</button>
          </div>
        </div>
        <div class="sys-table-wrap" style="margin-bottom:0">
          <table class="sys-table" aria-label="Untracked GitHub repositories">
            <thead><tr><th>Repository</th><th>Visibility</th><th>Language</th><th>Action</th></tr></thead>
            <tbody>
              ${(data.untracked_repos || []).length ? data.untracked_repos.map((r) => `
                <tr>
                  <td data-label="Repo"><code>${esc(r.full_name || r.name)}</code></td>
                  <td data-label="Visibility">${r.private ? "Private" : "Public"}</td>
                  <td data-label="Language">${esc(r.language || "unknown")}</td>
                  <td data-label="Action"><button type="button" class="btn btn-secondary" data-held-action="adopt_github_repo" data-held-target="${esc(r.full_name || r.name)}">Adopt (held)</button></td>
                </tr>
              `).join("") : '<tr><td colspan="4">No untracked active repositories in current scope.</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  // --- 3. SYSTEM MACHINES (7 FIRSTLIGHT FLORAL HOSTS + LIVE OPS AUTH) ---
  function renderSystemMachinesHtml(data) {
    const workers = data.workers || [];
    const fs = data.fleet_summary || {};
    const rec = data.planner_recommendation || {};
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Machines &amp; Firstlight Fleet Telemetry</h2>
          <p class="page-subtitle">
            ${fs.canonical_host_count || workers.length} Firstlight floral hosts · ${fs.fresh_hosts || 0} fresh · ${fs.stale_hosts || 0} stale · ${fs.absent_hosts || 0} absent · Lily dual-GPU max rule · Lava intermittent by design
          </p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="open_terminal">+ Terminal (held · RIALU-008)</button>
        </div>
      </div>

      <div class="warning-box">${esc(data.security_boundary_note)}</div>

      <div class="form-card">
        <strong>P06a CoderAdapterPlanner Recommendation:</strong>
        Selected coder: <code>${esc(rec.selected_coder || "auto")}</code> · worker: <code>${esc(rec.selected_worker_uid || "unknown")}</code>
        <div class="kpi-sub">reservation_implied = false · quota_inferred_from_cpu_load = ${String(Boolean(fs.quota_inferred_from_cpu_load))} · authority_conferred = 0 · Rose excluded by policy</div>
      </div>

      <h3>Firstlight Machine Fleet (${workers.length})</h3>
      <div class="sys-card-grid">
        ${workers.map((w) => {
          const t = w.telemetry || {};
          const cpuLoad = t.cpu_pct;
          const cpuTemp = t.cpu_temp_c;
          const gpus = t.gpus || [];
          const isLava = w.intermittent_by_design;
          const isRose = w.policy_excluded;
          const isFresh = w.freshness === "fresh";
          return `
            <article class="sys-card" data-sys-machine="${esc(w.worker_uid)}">
              <div class="sys-card-head">
                <h4 class="sys-card-title">${esc(w.icon)} ${esc(w.name)}</h4>
                <span class="status-pill ${isRose ? "tone-held" : isFresh ? "tone-ok" : "tone-warn"}">
                  ${isRose ? "Policy excluded" : isFresh ? "Fresh (fixture)" : isLava ? "Intermittent / stale (normal)" : esc(w.freshness)}
                </span>
              </div>
              <div class="kpi-sub">Role: ${esc(w.role)} · Load 1m: ${t.load_1m == null ? "Unknown (≠ 0)" : t.load_1m} · Observed: ${esc(w.observed_at || "Unknown")}</div>

              <div class="meter-row">
                <div class="meter-label">
                  <span>CPU</span>
                  <span>${cpuLoad == null ? "Unknown (≠ 0)" : `${cpuLoad}%`} · Temp: ${cpuTemp == null ? "Unknown (≠ 0)" : `${cpuTemp}°C`}</span>
                </div>
                <div class="meter-track"><div class="meter-fill" style="width:${cpuLoad == null ? 0 : cpuLoad}%"></div></div>
              </div>

              <div class="meter-row">
                <div class="meter-label"><span>RAM</span><span>${t.ram_pct == null ? "Unknown (≠ 0)" : `${t.ram_pct}%`}</span></div>
                <div class="meter-track"><div class="meter-fill" style="width:${t.ram_pct == null ? 0 : t.ram_pct}%"></div></div>
              </div>

              ${gpus.length ? `
                <div class="kpi-sub"><strong>GPUs (scalar max = ${t.gpu_pct == null ? "Unknown" : `${t.gpu_pct}%`}, never mean · ${esc(t.gpu_aggregation)}):</strong></div>
                ${gpus.map((g) => `
                  <div class="meter-row">
                    <div class="meter-label">
                      <span>GPU ${g.index}: ${esc(g.name)}</span>
                      <span>${g.util_pct == null ? "Unknown" : `${g.util_pct}%`} · ${g.temp_c == null ? "Unknown" : `${g.temp_c}°C`}</span>
                    </div>
                    <div class="meter-track"><div class="meter-fill ${g.temp_c >= 75 ? "warn" : ""}" style="width:${g.util_pct == null ? 0 : g.util_pct}%"></div></div>
                  </div>
                `).join("")}
              ` : '<div class="kpi-sub">GPU: None / CPU-only or telemetry unknown</div>'}

              ${w.uncertainty_note ? `<div class="callout" style="margin:0.25rem 0;padding:0.5rem 0.7rem">${esc(w.uncertainty_note)}</div>` : ""}
              ${isRose ? '<div class="held-banner" style="margin:0.25rem 0;padding:0.5rem 0.7rem">Excluded by default owner workload policy (Rose).</div>' : ""}

              <div class="action-row-inline" style="margin-top:auto">
                <button type="button" class="btn btn-secondary" data-machine-auth="${esc(w.worker_uid)}">Coders &amp; sign-ins</button>
                <button type="button" class="btn btn-secondary" data-held-action="open_terminal" data-held-target="${esc(w.slug)}">Terminal (held)</button>
              </div>
            </article>
          `;
        }).join("")}
      </div>

      <h3>Observed Worker Processes (${(data.observed_processes || []).length})</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Observed worker processes">
          <thead><tr><th>Machine</th><th>ID / Kind</th><th>Project</th><th>State</th><th>Detail</th><th>Controls</th></tr></thead>
          <tbody>
            ${(data.observed_processes || []).length ? data.observed_processes.map((c) => `
              <tr>
                <td data-label="Machine"><strong>${esc(c.machine)}</strong></td>
                <td data-label="Kind"><code>${esc(c.process_uid)}</code> (${esc(c.kind)})</td>
                <td data-label="Project">${esc(c.project)}</td>
                <td data-label="State"><span class="status-pill ${statusTone(c.state)}">${esc(c.state)}</span></td>
                <td data-label="Detail">${esc(c.detail)}</td>
                <td data-label="Controls"><button type="button" class="btn btn-secondary" data-held-action="claude_send_keys" data-held-target="${esc(c.worker_uid)}:${esc(c.process_uid)}">Send input (held)</button></td>
              </tr>
            `).join("") : '<tr><td colspan="6">No active observed processes in fixture.</td></tr>'}
          </tbody>
        </table>
      </div>

      <h3>Local Repository Git Status (${(data.repo_status || []).length})</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Local repository status">
          <thead><tr><th>Machine</th><th>Repo</th><th>Branch</th><th>Status</th><th>Ahead / Behind</th><th>Last commit</th></tr></thead>
          <tbody>
            ${(data.repo_status || []).length ? data.repo_status.map((r) => `
              <tr>
                <td data-label="Machine"><strong>${esc(r.machine)}</strong></td>
                <td data-label="Repo"><code>${esc(r.repo)}</code></td>
                <td data-label="Branch"><code>${esc(r.branch)}</code></td>
                <td data-label="Status"><span class="status-pill ${r.dirty ? "tone-warn" : "tone-ok"}">${r.dirty ? "dirty" : "clean"}</span></td>
                <td data-label="Ahead/Behind"><code>+${r.ahead} / -${r.behind}</code></td>
                <td data-label="Last commit">${esc(r.last_commit)}</td>
              </tr>
            `).join("") : '<tr><td colspan="6">No local repositories in current scope.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 4. DEPLOYMENTS (INFRASTRUCTURE MONITORING ONLY — NO FÓNAMH!) ---
  function renderSystemDeploymentsHtml(data) {
    const deps = data.deployments || [];
    const sum = data.summary || {};
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Infrastructure Deployments</h2>
          <p class="page-subtitle">Cloud service monitoring · ${sum.total_deployments ?? deps.length} deployments (${sum.fresh_count ?? 0} fresh, ${sum.stale_count ?? 0} stale, ${sum.unknown_status_count ?? 0} unknown)</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_deployments">↻ Refresh pollers (held)</button>
        </div>
      </div>

      <div class="held-banner" id="fonamh-boundary-notice">
        <strong>Boundary — Not Customer / Release Operations:</strong> ${esc(data.boundary_notice)}
      </div>

      <div class="sys-card-grid">
        ${deps.map((s) => `
          <article class="sys-card">
            <div class="sys-card-head">
              <h3 class="sys-card-title">${esc(s.app_name || s.project_name || s.deployment_uid)}</h3>
              <span class="status-pill ${statusTone(s.status)}">${esc(s.status || "unknown")}</span>
            </div>
            <div class="chip-list">
              <span class="chip">${esc(s.platform || "unknown")}</span>
              <span class="chip">region: ${esc(s.region || "unknown")}</span>
              <span class="status-pill ${statusTone(s.freshness)}">${esc(s.freshness || "unknown")}</span>
            </div>
            <div class="kpi-sub">Project: <strong>${esc(s.project_name || s.project_uid)}</strong></div>
            <div class="kpi-sub">URL: <code>${esc(s.url || "unrecorded")}</code></div>
            <div class="kpi-sub">Observed: ${esc(s.observed_at || "Unknown")}</div>
          </article>
        `).join("")}
      </div>

      <h3>Recent Infrastructure Deploy History (${(data.history || []).length})</h3>
      <div class="callout">${esc(data.history_provenance_note)}</div>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Recent infrastructure deployments">
          <thead><tr><th>When</th><th>Project / App</th><th>Platform</th><th>Status</th><th>Detail</th></tr></thead>
          <tbody>
            ${(data.history || []).length ? data.history.map((h) => `
              <tr>
                <td data-label="When"><code>${esc(h.deployed_at || h.created_at || "unknown")}</code></td>
                <td data-label="App"><strong>${esc(h.app_name || h.project_name || h.deployment_uid)}</strong></td>
                <td data-label="Platform">${esc(h.platform || "unknown")}</td>
                <td data-label="Status"><span class="status-pill ${statusTone(h.status)}">${esc(h.status || "unknown")}</span></td>
                <td data-label="Detail">${esc(h.commit_sha || h.notes || "offline fixture")}</td>
              </tr>
            `).join("") : '<tr><td colspan="5">No recent deployment history rows.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 5. SENTINEL (THREAT INTELLIGENCE — SYNTHETIC RFC 5737 IPs) ---
  function renderSystemSentinelHtml(data, ctx) {
    const st = data.stats || {};
    const events = (data.events || []).filter((ev) => Number(ev.threat_score || 0) >= sysState.sentinelMinScore);
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Sentinel Threat Intelligence</h2>
          <p class="page-subtitle">Availability: <strong>${esc(data.availability)}</strong> · Freshness: <strong>${esc(data.freshness)}</strong> · RFC 5737 synthetic TEST-NET IPs only</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_sentinel">↻ Refresh (held)</button>
          <button type="button" class="btn btn-secondary" data-held-action="sentinel_admin_settings">Admin settings (held)</button>
          <a class="btn btn-secondary" href="/api/system/export/sentinel.csv?${scopeQs(ctx)}" download>↓ Sentinel CSV</a>
        </div>
      </div>

      ${data.availability !== "available" ? `<div class="warning-box">Sentinel unavailable: ${esc(data.reason || "offline snapshot unavailable")} (never fabricated as zero).</div>` : ""}

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Events (24h)</span><span class="kpi-val">${st.events_24h ?? "Unknown"}</span></div>
        <div class="kpi-card"><span class="kpi-label">Unique IPs</span><span class="kpi-val">${st.unique_ips ?? "Unknown"}</span></div>
        <div class="kpi-card"><span class="kpi-label">High threat</span><span class="kpi-val">${st.high_threat ?? "Unknown"}</span></div>
        <div class="kpi-card"><span class="kpi-label">Blocklist IPs</span><span class="kpi-val">${data.blocklist_count ?? "Unknown"}</span></div>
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
            ${events.length ? events.map((ev) => `
              <tr>
                <td data-label="Time"><code>${esc(ev.timestamp)}</code></td>
                <td data-label="IP"><code>${esc(ev.ip)}</code></td>
                <td data-label="Path"><code>${esc(ev.path)}</code></td>
                <td data-label="Method">${esc(ev.method)}</td>
                <td data-label="Code">${ev.status_code}</td>
                <td data-label="Project">${esc(ev.project)}</td>
                <td data-label="Score"><span class="status-pill ${ev.threat_score >= 80 ? "tone-err" : ev.threat_score >= 40 ? "tone-warn" : "tone-muted"}">${ev.threat_score}</span></td>
                <td data-label="Reported">${ev.reported ? "Yes" : "No"}</td>
              </tr>
            `).join("") : '<tr><td colspan="8">No threat events match the selected score filter.</td></tr>'}
          </tbody>
        </table>
      </div>

      <h3>Active Blocklist (${(data.blocklist_ips || []).length})</h3>
      <div class="chip-list">
        ${(data.blocklist_ips || []).map((ip) => `<span class="chip chip-err">${esc(ip)}</span>`).join("")}
      </div>
      <div class="kpi-sub">${esc(data.admin_settings_held_note)}</div>
    `;
  }

  // --- 6. BUDGET & APIS ---
  function renderSystemBudgetHtml(data, ctx) {
    const bs = data.budget_summary || {};
    const u = data.anthropic_usage || {};
    const suim = data.suim_spend || {};
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Budget &amp; APIs</h2>
          <p class="page-subtitle">Platform costs in <strong>${esc(bs.currency || "EUR")}</strong> (reconciled sum) · Anthropic token usage · Suim spend rollups (${esc(suim.currency || "USD")}/hr)</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_budget">↻ Refresh Fly billing (held)</button>
          <a class="btn btn-secondary" href="/api/system/export/budget.csv?${scopeQs(ctx)}" download>↓ Budget CSV</a>
          <a class="btn btn-secondary" href="/api/system/export/usage.csv?${scopeQs(ctx)}" download>↓ Usage CSV</a>
        </div>
      </div>

      <div class="callout">${esc(bs.currency_provenance_note || "")}</div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Platform / month</span><span class="kpi-val">€${Number(bs.monthly_platform_eur || 0).toFixed(2)}</span></div>
        <div class="kpi-card"><span class="kpi-label">API window (${u.window_days || 30}d)</span><span class="kpi-val" id="bud-api-val">€${Number(bs.api_window_eur || 0).toFixed(2)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Total all-in (EUR)</span><span class="kpi-val" id="bud-total-val">€${Number(bs.total_eur || 0).toFixed(2)}</span><span class="kpi-sub">reconciled sum</span></div>
        <div class="kpi-card"><span class="kpi-label">Input tokens</span><span class="kpi-val">${fmtTokens(u.total_input_tokens)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Output tokens</span><span class="kpi-val">${fmtTokens(u.total_output_tokens)}</span></div>
      </div>

      <form class="form-card" id="bud-csv-form">
        <label class="field" style="margin-top:0">
          <span>Offline Anthropic Usage CSV Preview Parser (stateless read-only preview — zero writes)</span>
          <textarea id="bud-csv-input" rows="2" placeholder="input_tokens,output_tokens&#10;500000,100000"></textarea>
        </label>
        <button type="submit" class="btn btn-secondary">↑ Parse preview CSV (read-only)</button>
      </form>

      <div class="two-col" style="padding:0;margin-bottom:1rem">
        <div class="sub-card">
          <h3>Platform entries (EUR)</h3>
          <table class="sys-table" aria-label="Platform budget entries">
            <thead><tr><th>Platform</th><th>Service</th><th>Period</th><th>Cost (EUR)</th></tr></thead>
            <tbody>
              ${(data.budget_entries || []).map((b) => `<tr><td data-label="Platform"><strong>${esc(b.platform)}</strong></td><td data-label="Service">${esc(b.service_name)}</td><td data-label="Period">${esc(b.period)}</td><td data-label="Cost">€${Number(b.cost_eur || 0).toFixed(2)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
        <div class="sub-card">
          <h3>Anthropic usage by model</h3>
          <table class="sys-table" aria-label="Usage by model">
            <thead><tr><th>Model</th><th>Input</th><th>Output</th><th>Cost (EUR)</th></tr></thead>
            <tbody>
              ${(u.by_model || []).map((m) => `<tr><td data-label="Model"><code>${esc(m.model)}</code></td><td data-label="Input">${fmtTokens(m.input_tokens)}</td><td data-label="Output">${fmtTokens(m.output_tokens)}</td><td data-label="Cost">€${Number(m.estimated_cost_eur || 0).toFixed(2)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <h3>Suim Spend Rollups (${esc(suim.currency || "USD")}/hr · ${suim.lookback_hours || 24}h lookback)</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="Suim spend rollups">
          <thead><tr><th>Project</th><th>Recent $/hr</th><th>Limit $/hr</th><th>Budget status</th></tr></thead>
          <tbody>
            ${(suim.projects || []).map((s) => `
              <tr>
                <td data-label="Project"><strong>${esc(s.project_name || s.project_uid)}</strong></td>
                <td data-label="Recent">$${Number(s.usd_per_hr || 0).toFixed(2)}/hr</td>
                <td data-label="Limit">${s.cost_limit_hr != null ? `$${Number(s.cost_limit_hr).toFixed(2)}/hr` : "No limit"}</td>
                <td data-label="Status"><span class="status-pill ${s.over_budget ? "tone-err" : "tone-ok"}">${s.over_budget ? "over_budget" : "within_limit"}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <h3>API Costs by Project &amp; API Registry (Non-secret key refs only)</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="API costs by project">
          <thead><tr><th>Project</th><th>Tokens in</th><th>Tokens out</th><th>Calls</th><th>Cost (EUR)</th></tr></thead>
          <tbody>
            ${(data.costs_by_project || []).map((r) => `
              <tr>
                <td data-label="Project"><strong>${esc(r.project_name)}</strong></td>
                <td data-label="Tokens in">${fmtTokens(r.tokens_in)}</td>
                <td data-label="Tokens out">${fmtTokens(r.tokens_out)}</td>
                <td data-label="Calls">${r.calls}</td>
                <td data-label="Cost">€${Number(r.cost_eur || 0).toFixed(2)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="API registry">
          <thead><tr><th>API</th><th>Provider</th><th>Auth key ref</th><th>Billing</th><th>Unit cost (EUR)</th><th>Status</th></tr></thead>
          <tbody>
            ${(data.api_registry || []).map((a) => `
              <tr>
                <td data-label="API"><strong>${esc(a.name)}</strong></td>
                <td data-label="Provider">${esc(a.provider)}</td>
                <td data-label="Key ref"><code>${esc(a.auth_key_ref || "none")}</code></td>
                <td data-label="Billing">${esc(a.billing_model)}</td>
                <td data-label="Cost">€${Number(a.cost_per_unit_eur || 0).toFixed(4)} / ${esc(a.cost_unit)}</td>
                <td data-label="Status"><span class="status-pill ${a.active ? "tone-ok" : "tone-muted"}">${a.active ? "active" : "inactive"}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  // --- 7. MNEMOS ---
  function renderSystemMnemosHtml(data) {
    const st = data.stats || {};
    const collections = st.collections || {};
    const searchData = sysState.mnemosResults?.search || data.search || null;
    const hits = searchData ? (searchData.hits || searchData.results || []) : null;
    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">Mnemos Memory System</h2>
          <p class="page-subtitle">Availability: <strong>${esc(data.availability)}</strong> · Freshness: <strong>${esc(data.freshness)}</strong> · server-scoped read-only search</p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="refresh_mnemos">↻ Refresh (held)</button>
          <button type="button" class="btn btn-secondary" data-held-action="mnemos_ingest">+ Ingest document (held · REM-07)</button>
        </div>
      </div>

      ${data.availability !== "available" ? `<div class="warning-box">Mnemos unavailable: ${esc(data.reason || "offline snapshot unavailable")} (never fabricated as zero).</div>` : ""}

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Documents</span><span class="kpi-val">${data.total_documents != null ? Number(data.total_documents).toLocaleString() : "Unknown"}</span></div>
        <div class="kpi-card"><span class="kpi-label">Scoped sample</span><span class="kpi-val">${data.scoped_sample_documents_count ?? 0}</span></div>
        <div class="kpi-card"><span class="kpi-label">Status</span><span class="kpi-val" style="font-size:1rem">${esc(st.status || data.availability)}</span></div>
        <div class="kpi-card"><span class="kpi-label">Last ingest</span><span class="kpi-val" style="font-size:1rem">${esc(st.last_ingest_at || "Unknown")}</span></div>
      </div>

      <div class="sub-card" style="margin-bottom:1rem">
        <h3>Composition by collection</h3>
        <table class="sys-table" aria-label="Mnemos composition">
          <thead><tr><th>Collection</th><th>Docs</th></tr></thead>
          <tbody>
            ${Object.entries(collections).length ? Object.entries(collections).map(([k, v]) => `<tr><td data-label="Collection"><strong>${esc(k)}</strong></td><td data-label="Docs">${Number(v).toLocaleString()}</td></tr>`).join("") : '<tr><td colspan="2">Collection counts unknown.</td></tr>'}
          </tbody>
        </table>
      </div>

      <form class="form-card" id="mn-search-form">
        <h3 style="margin-top:0">Search memory (server-scoped PortfolioReadService corpus)</h3>
        <div class="action-row-inline">
          <label class="sr-only" for="mn-q">Search Mnemos</label>
          <input id="mn-q" type="search" value="${esc(sysState.mnemosQuery)}" placeholder="Search memory (e.g. Lily, Aire, MCP)…" style="min-height:44px;flex:1;min-width:180px;padding:0.45rem 0.7rem;border:1px solid var(--border-ui);border-radius:6px;background:var(--surface)">
          <button type="submit" class="btn btn-primary" id="mn-search-btn">Search</button>
        </div>
      </form>

      <div id="mn-results-box">
        ${hits === null ? '<div class="kpi-sub">Enter a query and click Search to query scoped Mnemos fixture entries.</div>' : hits.length ? `
          <div class="sys-card-grid">
            ${hits.map((h) => `
              <article class="sys-card">
                <div class="sys-card-head">
                  <h4 class="sys-card-title">${esc(h.title)}</h4>
                  <span class="status-pill tone-info">${esc(h.source || h.collection || "memory")} · ${h.score != null ? `${Math.round(Number(h.score) * 100)}%` : "scoped"}</span>
                </div>
                <p style="margin:0;font-size:0.9rem">${esc(h.snippet)}</p>
                <div class="kpi-sub">ID: <code>${esc(h.doc_uid || h.doc_id || "unknown")}</code> · Tag: ${esc(h.sft_tag || h.access_classification || "scoped")}</div>
              </article>
            `).join("")}
          </div>
        ` : '<div class="empty-box">No memory documents matched your query in the active preview scope.</div>'}
      </div>
    `;
  }

  // --- 8. MCP EVIDENCE-BASED RECONCILIATION (IRIS 14 SERVERS / 15 DEPLOYMENTS / 6 LEGACY / 8 MISSING) ---
  function renderSystemMcpHtml(data) {
    const sum = data.reconciliation_summary || {};
    const src = data.sources || {};
    const allServers = data.servers || [];
    const allAliases = data.client_aliases || [];

    const filtered = allServers.filter((s) => {
      if (sysState.mcpFilter === "legacy6") return Boolean(s.in_legacy_static_list);
      if (sysState.mcpFilter === "manifest_only") return !s.in_legacy_static_list;
      if (sysState.mcpFilter === "local_mesh") {
        return (s.deployments || []).some((d) => String(d.transport_locality || "").includes("local_mesh"));
      }
      if (sysState.mcpFilter === "aliases") {
        return (s.client_aliases || []).length > 0 || (s.deployments || []).length > 1;
      }
      return true;
    });

    return `
      <div class="sys-toolbar">
        <div>
          <h2 style="margin:0">MCP Fleet Inventory &amp; Evidence-Based Reconciliation</h2>
          <p class="page-subtitle">
            Iris <code>mcp-reconcile/0.1</code> · Foxxe-MCP <code>fleet.toml@${esc(String(src.foxxe_mcp_manifest_commit || "").slice(0, 7))}</code> vs legacy v1 <code>routers/mcp_status.py</code>
          </p>
        </div>
        <div class="sys-toolbar-group">
          <button type="button" class="btn btn-secondary" data-held-action="check_mcp_all">↻ Check all (held — zero live probes)</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Logical servers</span><span class="kpi-val" id="mcp-manifest-count">${sum.manifest_server_count}</span><span class="kpi-sub">foxxe-mcp fleet.toml</span></div>
        <div class="kpi-card"><span class="kpi-label">Evidenced deployments</span><span class="kpi-val" id="mcp-deployment-count">${sum.total_distinct_deployments}</span><span class="kpi-sub">${sum.manifest_cloud_fly_count} Fly + ${sum.manifest_local_mesh_count} local mesh + ${sum.extra_evidenced_trial_deployments_count} Ainm trial</span></div>
        <div class="kpi-card"><span class="kpi-label">Legacy v1 / Missing</span><span class="kpi-val" id="mcp-legacy-gap">${sum.legacy_static_count} / ${sum.missing_from_legacy_count}</span><span class="kpi-sub">6 old entries · 8 missing</span></div>
        <div class="kpi-card"><span class="kpi-label">Client aliases</span><span class="kpi-val">${sum.evidenced_client_aliases_count} + ${sum.unevidenced_client_aliases_count}</span><span class="kpi-sub">ainm-ay evidenced · ainm3 unevidenced</span></div>
        <div class="kpi-card"><span class="kpi-label">Live probes run</span><span class="kpi-val">${src.live_probes_executed ?? 0}</span><span class="kpi-sub">unprobed stays unknown</span></div>
      </div>

      <div class="callout">
        <strong>Iris Evidence-Based MCP Model:</strong>
        Separates <strong>${sum.manifest_server_count} logical servers</strong> from <strong>${sum.total_distinct_deployments} evidenced deployments</strong> (including the separate Fly Sprite trial <code>dep_sprite_ainm-trial</code> for <code>ainm-ay</code>).
        Candidate alias <code>ainm3</code> is explicitly classified <strong>unevidenced</strong> and NEVER counted as a deployment or conflated with <code>ainm-ay</code>.
        Local mesh <code>timire</code> is <code>unprobeable_from_cloud</code>; liveness <code>/health</code> is tracked separately from authenticated MCP tool probes.
      </div>

      <div class="sys-toolbar" style="margin-bottom:0.65rem">
        <div class="segmented-group" role="group" aria-label="Filter MCP entries">
          ${[
            ["all", `All (${allServers.length})`],
            ["manifest_only", `Missing from v1 (${allServers.filter((s) => !s.in_legacy_static_list).length})`],
            ["legacy6", `Legacy 6 (${allServers.filter((s) => s.in_legacy_static_list).length})`],
            ["local_mesh", "Local mesh (Timire)"],
            ["aliases", "Aliases & Ainm trial"],
          ].map(([v, lbl]) => `
            <button type="button" class="seg-btn ${sysState.mcpFilter === v ? "active" : ""}" data-mcp-filter="${v}">${lbl}</button>
          `).join("")}
        </div>
      </div>

      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="MCP fleet manifest reconciliation">
          <thead>
            <tr>
              <th>Logical server (${filtered.length})</th>
              <th>Evidenced deployments</th>
              <th>Client aliases</th>
              <th>Liveness vs Auth tool probe</th>
              <th>Versions &amp; freshness</th>
            </tr>
          </thead>
          <tbody>
            ${filtered.map((s) => {
              const obs = s.primary_observation || {};
              const vers = obs.versions || {};
              return `
                <tr>
                  <td data-label="Server">
                    <strong>${esc(s.server_id)}</strong>
                    <div class="kpi-sub">${s.in_legacy_static_list ? "In legacy v1 6-list" : "Missing from legacy v1 router"}</div>
                    ${(s.legacy_drifts || []).map((dr) => `<div class="kpi-sub">⚠ ${esc(dr)}</div>`).join("")}
                  </td>
                  <td data-label="Deployments">
                    ${(s.deployments || []).map((d) => `
                      <div style="margin-bottom:0.3rem">
                        <code>${esc(d.deployment_id)}</code>
                        <span class="status-pill ${statusTone(d.evidence_status)}">${esc(d.transport_locality)}</span>
                        <div class="kpi-sub">${esc(d.evidence_status)} · ${esc(d.endpoint_url || "local_mesh_no_cloud_url")}</div>
                      </div>
                    `).join("")}
                  </td>
                  <td data-label="Client aliases">
                    ${(s.client_aliases || []).length ? (s.client_aliases || []).map((a) => `
                      <div style="margin-bottom:0.25rem">
                        <span class="status-pill ${a.evidence_status === "evidenced" ? "tone-info" : "tone-err"}">${esc(a.alias_name)} (${esc(a.evidence_status)})</span>
                        <div class="kpi-sub">→ ${esc(a.deployment_id || "no verified deployment")} · counted_as_deployment=${String(Boolean(a.counted_as_deployment))}</div>
                      </div>
                    `).join("") : '<span class="kpi-sub">None</span>'}
                  </td>
                  <td data-label="Health vs Auth">
                    <div>Overall: <span class="status-pill ${statusTone(obs.health)}">${esc(obs.health || "unknown")}</span></div>
                    <div class="kpi-sub">Liveness: ${esc(obs.liveness_health || "unknown")} · Auth tool: ${esc(obs.authenticated_tool_call || "unknown")}</div>
                    ${obs.uncertainty_note ? `<div class="kpi-sub">${esc(obs.uncertainty_note)}</div>` : ""}
                  </td>
                  <td data-label="Versions">
                    <div><code>foxxe_mcp: ${esc(vers.foxxe_mcp || "unknown")}</code></div>
                    <div class="kpi-sub">Freshness: ${esc(obs.freshness || "unknown")}</div>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>

      <h3>Client Alias Evidence Registry (${allAliases.length})</h3>
      <div class="sys-table-wrap">
        <table class="sys-table" aria-label="MCP client alias registry">
          <thead><tr><th>Alias</th><th>Server</th><th>Target deployment</th><th>Evidence status</th><th>Note</th></tr></thead>
          <tbody>
            ${allAliases.map((a) => `
              <tr>
                <td data-label="Alias"><code>${esc(a.alias_name)}</code> (${esc(a.client_surface)})</td>
                <td data-label="Server"><code>${esc(a.server_id)}</code></td>
                <td data-label="Deployment"><code>${esc(a.deployment_id || "none (unverified)")}</code></td>
                <td data-label="Evidence"><span class="status-pill ${a.evidence_status === "evidenced" ? "tone-ok" : "tone-err"}">${esc(a.evidence_status)}</span></td>
                <td data-label="Note">${esc(a.note)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  async function loadSystemCategory(category, ctx) {
    if (category === "worklog") {
      const r = await ctx.apiGet(`/api/system/worklog?days=${sysState.worklogDays}`);
      ctx.state.systemData.worklog = r.data;
    } else if (category === "projects") {
      const r = await ctx.apiGet("/api/system/projects");
      ctx.state.systemData.projects = r.data;
    } else if (category === "machines") {
      const r = await ctx.apiGet("/api/system/machines");
      ctx.state.systemData.machines = r.data;
    } else if (category === "deployments") {
      const r = await ctx.apiGet("/api/system/deployments");
      ctx.state.systemData.deployments = r.data;
    } else if (category === "sentinel") {
      const r = await ctx.apiGet("/api/system/sentinel");
      ctx.state.systemData.sentinel = r.data;
    } else if (category === "budget") {
      const r = await ctx.apiGet("/api/system/budget");
      ctx.state.systemData.budget = r.data;
    } else if (category === "mnemos") {
      const r = await ctx.apiGet("/api/system/mnemos");
      ctx.state.systemData.mnemos = r.data;
    } else if (category === "mcp") {
      const r = await ctx.apiGet("/api/system/mcp");
      ctx.state.systemData.mcp = r.data;
    }
  }

  async function renderSystemMode(root, ctx) {
    const cat = ctx.state.systemCategory || "worklog";
    if (!ctx.state.systemData[cat]) {
      root.innerHTML = renderSystemShell(cat, '<div class="loading-box">Loading System category from PortfolioReadService…</div>', ctx, null);
      bindSystemEvents(root, ctx);
      await loadSystemCategory(cat, ctx);
      if (ctx.state.mode !== "system" || (ctx.state.systemCategory || "worklog") !== cat) {
        return;
      }
    }
    const data = ctx.state.systemData[cat];
    let bodyHtml = "";
    if (cat === "worklog") bodyHtml = renderWorklogHtml(data, ctx.state.search, ctx);
    else if (cat === "projects") bodyHtml = renderSystemProjectsHtml(data, ctx.state.search, ctx);
    else if (cat === "machines") bodyHtml = renderSystemMachinesHtml(data);
    else if (cat === "deployments") bodyHtml = renderSystemDeploymentsHtml(data);
    else if (cat === "sentinel") bodyHtml = renderSystemSentinelHtml(data, ctx);
    else if (cat === "budget") bodyHtml = renderSystemBudgetHtml(data, ctx);
    else if (cat === "mnemos") bodyHtml = renderSystemMnemosHtml(data);
    else bodyHtml = renderSystemMcpHtml(data);

    root.innerHTML = renderSystemShell(cat, bodyHtml, ctx, data);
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

    // Held consequential/write actions (read-only PortfolioReadService)
    root.querySelectorAll("[data-held-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await ctx.apiPost("/api/system/held-action", {
          action: btn.dataset.heldAction,
          target: btn.dataset.heldTarget || "",
        });
        sysState.feedback = `${res.data.reason} (Receipt: ${res.data.receipt_uid || "held"} · authority_conferred = 0)`;
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    });

    // Work log range toggle
    root.querySelectorAll("[data-wl-range]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        sysState.worklogDays = Number(btn.dataset.wlRange);
        await loadSystemCategory("worklog", ctx);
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
    root.querySelectorAll("[data-sp-expand]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const uid = btn.dataset.spExpand;
        sysState.expandedProjectUid = uid;
        const r = await ctx.apiGet(`/api/system/projects/${encodeURIComponent(uid)}/commits?days=${sysState.projectCommitDays}`);
        if (r.ok) sysState.projectCommitCache[uid] = r.data.series_chart || r.data.series || [];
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
          const r = await ctx.apiGet(`/api/system/projects/${encodeURIComponent(sysState.expandedProjectUid)}/commits?days=${sysState.projectCommitDays}`);
          if (r.ok) sysState.projectCommitCache[sysState.expandedProjectUid] = r.data.series_chart || r.data.series || [];
        }
        await renderSystemMode(root, ctx);
      });
    });

    // Machines auth drawer hook (drives canonical /api/ops/auth-intents!)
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

    // Budget CSV offline preview parser (read-only)
    const budForm = root.querySelector("#bud-csv-form");
    if (budForm) {
      budForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const csvText = root.querySelector("#bud-csv-input").value;
        const res = await ctx.apiPost("/api/system/budget/preview-csv", { csv_text: csvText });
        sysState.feedback = res.ok
          ? res.data.reason
          : `Error: ${res.data.error || res.data.reason || "Invalid CSV"}`;
        ctx.announce(sysState.feedback);
        await renderSystemMode(root, ctx);
      });
    }

    // Mnemos server-scoped read-only search
    const mnForm = root.querySelector("#mn-search-form");
    if (mnForm) {
      mnForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        sysState.mnemosQuery = root.querySelector("#mn-q").value;
        const res = await ctx.apiPost("/api/system/mnemos/search", {
          query: sysState.mnemosQuery,
          top: 8,
        });
        sysState.mnemosResults = res.ok ? res.data : { search: { hits: [] } };
        const count = (sysState.mnemosResults?.search?.hits || sysState.mnemosResults?.search?.results || []).length;
        sysState.feedback = `Mnemos search returned ${count} scoped fixture hit(s) (read-only).`;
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
      sysState.projectsHealthFilter = "all";
      sysState.projectsConstellation = "all";
      sysState.mcpFilter = "all";
    },
  };
})();
