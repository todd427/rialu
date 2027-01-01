/* Rialú UX Prototype — Interactive Application & Accessible Router */
(function (global) {
  "use strict";

  const { loadState, saveState, createFreshState, scopeMeta, getScopedData, evaluatePlacement, searchScoped, exportNotebook } = global.RialuState;
  const { WORKLOAD_PROFILES } = global.RialuFixtures;

  let state = loadState();
  let lastTriggerEl = null;
  let lastExportBundle = null;
  let pendingGoShortcut = false;
  let goShortcutTimer = null;

  const htmlEl = document.documentElement;
  const viewRoot = document.getElementById("view-root");
  const liveStatus = document.getElementById("live-status");
  const liveAlert = document.getElementById("live-alert");
  const contextBar = document.getElementById("context-bar");
  const searchInput = document.getElementById("global-search-input");
  const searchPopover = document.getElementById("global-search-results");
  const mobileDrawer = document.getElementById("mobile-drawer");
  const drawerBackdrop = document.getElementById("drawer-backdrop");
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");

  const ICONS = {
    ok: "✓",
    warn: "▲",
    err: "✕",
    info: "●",
    restricted: "◆",
    neutral: "○",
  };

  function esc(val) {
    return String(val === null || val === undefined ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function statusTag(label, tone) {
    const t = tone || "neutral";
    const icon = ICONS[t] || ICONS.neutral;
    return `<span class="status-tag status-${esc(t)}"><span aria-hidden="true">${icon}</span><span>${esc(label)}</span></span>`;
  }

  function announce(msg) {
    liveAlert.hidden = true;
    liveAlert.textContent = "";
    liveStatus.textContent = msg;
    liveStatus.hidden = !msg;
  }

  function announceError(msg) {
    liveStatus.hidden = true;
    liveStatus.textContent = "";
    liveAlert.textContent = msg;
    liveAlert.hidden = !msg;
  }

  function clearBanners() {
    liveStatus.hidden = true;
    liveStatus.textContent = "";
    liveAlert.hidden = true;
    liveAlert.textContent = "";
  }

  function persist() {
    saveState(state);
  }

  /* Preferences & visual tokens */
  function applyPreferences() {
    const p = state.prefs;
    htmlEl.setAttribute("data-palette", p.palette);
    htmlEl.setAttribute("data-text-scale", p.textScale);
    htmlEl.setAttribute("data-density", p.density);

    document.querySelectorAll("[data-palette-control]").forEach((sel) => {
      if (sel.value !== p.palette) sel.value = p.palette;
    });
    const tsSel = document.getElementById("settings-text-scale");
    if (tsSel) tsSel.value = p.textScale;
    const denSel = document.getElementById("settings-density");
    if (denSel) denSel.value = p.density;
    const scChk = document.getElementById("settings-shortcuts");
    if (scChk) scChk.checked = p.shortcutsEnabled;
    const scopeSel = document.getElementById("settings-scope");
    if (scopeSel) scopeSel.value = p.scope;
    const simSel = document.getElementById("settings-sim-mode");
    if (simSel) simSel.value = p.simMode;

    const sm = scopeMeta(p.scope);
    const sideScope = document.getElementById("sidebar-scope-name");
    if (sideScope) sideScope.textContent = sm.label;
    const mobScope = document.getElementById("mobile-scope-chip");
    if (mobScope) mobScope.textContent = sm.shortLabel;

    updateContextBar();
  }

  function updateContextBar() {
    const notices = [];
    if (state.prefs.scope !== "owner") {
      notices.push("Viewing as " + scopeMeta(state.prefs.scope).label + " (UI preview scope only — restricted records hidden)");
    }
    if (state.prefs.simMode === "offline") {
      notices.push("Simulated offline mode — cached demo views and local drafts remain available; background sync is paused");
    } else if (state.prefs.simMode === "stale") {
      notices.push("Simulated stale telemetry — all machine capacity readings are shown as Unknown rather than 0");
    } else if (state.prefs.simMode === "empty") {
      notices.push("Simulated empty workspace — previewing zero-data states");
    }

    if (notices.length === 0) {
      contextBar.hidden = true;
      contextBar.innerHTML = "";
    } else {
      contextBar.hidden = false;
      contextBar.innerHTML = `
        <span><strong>Preview state:</strong> ${esc(notices.join(" · "))}</span>
        <button type="button" class="btn btn-sm" id="context-reset-mode-btn">Return to normal owner view</button>
      `;
      const btn = document.getElementById("context-reset-mode-btn");
      if (btn) {
        btn.addEventListener("click", () => {
          state.prefs.scope = "owner";
          state.prefs.simMode = "normal";
          persist();
          applyPreferences();
          renderCurrentRoute();
          announce("Returned to normal Owner demo view.");
        });
      }
    }
  }

  /* Route parser */
  function parseRoute() {
    const raw = (global.location.hash || "#/home").replace(/^#/, "");
    const parts = raw.split("/").filter(Boolean);
    const section = parts[0] || "home";
    const sub = parts[1] || null;
    const subId = parts[2] || null;
    const valid = ["home", "projects", "ideas", "research", "operations", "machines", "decisions"];
    if (!valid.includes(section)) {
      return { section: "home", sub: null, subId: null };
    }
    return { section, sub, subId };
  }

  function navigate(hash) {
    if (global.location.hash === hash) {
      renderCurrentRoute();
    } else {
      global.location.hash = hash;
    }
  }

  function updateNavCounts(scoped) {
    const openAlerts = scoped.alerts.filter((a) => a.status === "Needs review").length;
    const pendingDecs = scoped.decisions.filter((d) => d.status === "Pending proposal").length;
    const activeRuns = scoped.runs.filter((r) => r.execution === "Running" || r.execution === "Interrupted").length;
    const counts = {
      projects: scoped.projects.length,
      ideas: scoped.ideas.length,
      research: scoped.notebooks.length,
      operations: activeRuns + openAlerts,
      machines: scoped.machines.length,
      decisions: pendingDecs,
    };
    Object.entries(counts).forEach(([k, val]) => {
      const el = document.getElementById("nav-count-" + k);
      if (el) el.textContent = String(val);
    });
  }

  function updateActiveNav(section) {
    document.querySelectorAll(".nav-item").forEach((a) => {
      if (a.getAttribute("data-route") === section) {
        a.setAttribute("aria-current", "page");
      } else {
        a.removeAttribute("aria-current");
      }
    });
  }

  /* Helper lookups */
  function machineNameById(scoped, id) {
    const m = scoped.machines.find((x) => x.id === id);
    return m ? m.name : "Restricted / unavailable host";
  }

  function projectById(scoped, id) {
    return scoped.projects.find((x) => x.id === id) || null;
  }

  /* Guarded write helper */
  function ensureCanWrite(classification) {
    const sm = scopeMeta(state.prefs.scope);
    if (!sm.canWrite) {
      announceError("Read-Only Viewer cannot modify demo items. Switch to Owner or Research Assistant in Settings to test edits.");
      return false;
    }
    if (classification && !sm.allowedClassifications.includes(classification)) {
      announceError("Your current viewing scope (" + sm.shortLabel + ") cannot create restricted items.");
      return false;
    }
    return true;
  }

  /* ===================== VIEWS ===================== */

  function renderHome(scoped) {
    const pendingDecisions = scoped.decisions.filter((d) => d.status === "Pending proposal");
    const openAlerts = scoped.alerts.filter((a) => a.status === "Needs review");
    const interruptedRuns = scoped.runs.filter((r) => r.execution === "Interrupted");
    const completedRuns = scoped.runs.filter((r) => r.awaitingReview && !r.reviewedInDemo);
    const activeRuns = scoped.runs.filter((r) => r.execution === "Running" || r.execution === "Interrupted");
    const deferredIdeas = scoped.ideas.filter((i) => i.status === "Deferred");
    const placement = evaluatePlacement(scoped.machines, state.filters.placementProfileId);

    const attentionCount = pendingDecisions.length + openAlerts.length + interruptedRuns.length;
    const coverageGaps = scoped.machines.reduce(
      (sum, m) => sum + m.coverage.filter((c) => c.status !== "Observed").length,
      0
    );

    if (
      scoped.projects.length === 0 &&
      scoped.runs.length === 0 &&
      scoped.machines.length === 0 &&
      scoped.ideas.length === 0
    ) {
      viewRoot.innerHTML = `
        <div class="page-head">
          <div class="page-title-group">
            <h1>Morning overview</h1>
            <p class="page-subtitle">No demo workspace items are loaded in this preview condition.</p>
          </div>
        </div>
        <div class="empty-state">
          <h2>Your workspace is empty</h2>
          <p class="helper-text">Capture a one-sentence idea to start, or restore normal demo data in Settings.</p>
          <div class="inline-actions">
            <button type="button" class="btn btn-primary" id="empty-new-idea-btn">+ New idea</button>
            <button type="button" class="btn btn-subtle" id="empty-restore-normal-btn">Load normal demo data</button>
          </div>
        </div>
      `;
      document.getElementById("empty-new-idea-btn").addEventListener("click", (e) => openIdeaDialog(e.currentTarget));
      document.getElementById("empty-restore-normal-btn").addEventListener("click", () => {
        state.prefs.simMode = "normal";
        persist();
        applyPreferences();
        renderCurrentRoute();
        announce("Restored normal demo data.");
      });
      return;
    }

    const reviewLabel = state.lastReviewAckLabel
      ? "Last review marked " + state.lastReviewAckLabel + " (demo)"
      : "Changes since Dec 30, 19:10 UTC (glancing does not clear items)";

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Morning overview</h1>
          <p class="page-subtitle">${esc(reviewLabel)}</p>
        </div>
        <div class="inline-actions">
          <button type="button" class="btn btn-subtle" id="home-mark-reviewed-btn">
            Mark completed reviewed (demo)
          </button>
        </div>
      </div>

      <section class="summary-strip" aria-label="Workspace summary">
        <a href="#/decisions" class="summary-tile">
          <span class="summary-value">${esc(attentionCount)}</span>
          <span class="summary-label">Needs attention</span>
        </a>
        <a href="#/projects" class="summary-tile">
          <span class="summary-value">${esc(completedRuns.length)}</span>
          <span class="summary-label">Completed awaiting review</span>
        </a>
        <a href="#/operations" class="summary-tile">
          <span class="summary-value">${esc(activeRuns.length)}</span>
          <span class="summary-label">Active &amp; paused runs</span>
        </a>
        <a href="#/machines" class="summary-tile">
          <span class="summary-value">${esc(placement.ranked.find((r) => r.bestFit)?.machine.name || "Check fleet")}</span>
          <span class="summary-label">Best fit host (sample)</span>
        </a>
      </section>

      <div class="home-grid">
        <div class="home-primary">
          <!-- Completed awaiting review: fast <5s answer -->
          <section class="panel-section" aria-labelledby="home-completed-heading">
            <div class="section-head">
              <h2 id="home-completed-heading">Completed awaiting review</h2>
              <span class="section-meta num">${esc(completedRuns.length)} experiment${completedRuns.length === 1 ? "" : "s"}</span>
            </div>
            ${
              completedRuns.length
                ? `<ul class="item-list">
                    ${completedRuns
                      .map((r) => {
                        const prj = projectById(scoped, r.projectId);
                        return `
                        <li class="list-row">
                          <div class="list-row-main">
                            <div class="tag-row">
                              ${statusTag(r.verdict, r.verdictTone)}
                              <span class="ref-code">${esc(prj ? prj.code : r.code)}</span>
                              <span class="section-meta">${esc(machineNameById(scoped, r.machineId))} · ${esc(r.freshnessLabel)}</span>
                            </div>
                            <a href="#/projects/${esc(r.projectId)}" class="list-row-title">${esc(prj ? prj.title : r.title)} — ${esc(r.title)}</a>
                            <p class="list-row-sub">${esc(r.progressNote)}</p>
                          </div>
                          <div class="list-row-actions">
                            <a href="#/projects/${esc(r.projectId)}" class="btn btn-sm">Inspect result</a>
                          </div>
                        </li>`;
                      })
                      .join("")}
                  </ul>`
                : `<p class="helper-text">All visible completed experiments have been reviewed in this demo session.</p>`
            }
          </section>

          <!-- Actionable Attention Queue -->
          <section class="panel-section" aria-labelledby="home-attention-heading">
            <div class="section-head">
              <h2 id="home-attention-heading">Needs attention</h2>
              <span class="section-meta num">${esc(attentionCount)} item${attentionCount === 1 ? "" : "s"} · ${esc(coverageGaps)} observation coverage gap${coverageGaps === 1 ? "" : "s"}</span>
            </div>
            ${
              attentionCount
                ? `<ul class="item-list">
                    ${pendingDecisions
                      .map((d) => `
                        <li class="list-row">
                          <div class="list-row-main">
                            <div class="tag-row">
                              ${statusTag("Decision proposal", "warn")}
                              <span class="ref-code">${esc(d.code)}</span>
                              ${d.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
                            </div>
                            <a href="#/decisions/${esc(d.id)}" class="list-row-title">${esc(d.title)}</a>
                            <p class="list-row-sub">${esc(d.evidenceSummary)}</p>
                          </div>
                          <div class="list-row-actions">
                            <a href="#/decisions/${esc(d.id)}" class="btn btn-sm">Review proposal</a>
                          </div>
                        </li>`)
                      .join("")}
                    ${openAlerts
                      .map((a) => `
                        <li class="list-row">
                          <div class="list-row-main">
                            <div class="tag-row">
                              ${statusTag("Unattended workload", "err")}
                              <span class="ref-code">${esc(a.code)}</span>
                              <span class="section-meta">${esc(machineNameById(scoped, a.machineId))} · ${esc(a.resources)}</span>
                            </div>
                            <a href="#/operations/alert/${esc(a.id)}" class="list-row-title">${esc(a.title)}</a>
                            <p class="list-row-sub">${esc(a.whyFlagged)}</p>
                          </div>
                          <div class="list-row-actions">
                            <a href="#/operations/alert/${esc(a.id)}" class="btn btn-sm">Inspect alert</a>
                          </div>
                        </li>`)
                      .join("")}
                    ${interruptedRuns
                      .map((r) => `
                        <li class="list-row">
                          <div class="list-row-main">
                            <div class="tag-row">
                              ${statusTag("Handover paused", "warn")}
                              <span class="ref-code">${esc(r.code)}</span>
                              <span class="section-meta">${esc(machineNameById(scoped, r.machineId))}</span>
                            </div>
                            <a href="#/operations/run/${esc(r.id)}" class="list-row-title">${esc(r.title)}</a>
                            <p class="list-row-sub">${esc(r.progressNote)}</p>
                          </div>
                          <div class="list-row-actions">
                            <a href="#/operations/run/${esc(r.id)}" class="btn btn-sm">View handover</a>
                          </div>
                        </li>`)
                      .join("")}
                  </ul>`
                : `<p class="helper-text">Nothing requires immediate attention in your current view.</p>`
            }
          </section>

          <!-- Active runs -->
          <section class="panel-section" aria-labelledby="home-active-heading">
            <div class="section-head">
              <h2 id="home-active-heading">Active &amp; paused runs</h2>
              <a href="#/operations" class="section-meta">All operations →</a>
            </div>
            ${
              activeRuns.length
                ? `<div class="table-scroll" tabindex="0" role="region" aria-label="Active runs table">
                    <table>
                      <caption>Observed runs with separate activity, execution, and result states</caption>
                      <thead>
                        <tr>
                          <th>Run</th>
                          <th>Host</th>
                          <th>Activity</th>
                          <th>Execution</th>
                          <th>Freshness</th>
                        </tr>
                      </thead>
                      <tbody>
                        ${activeRuns
                          .map((r) => `
                            <tr>
                              <td>
                                <a href="#/operations/run/${esc(r.id)}"><strong>${esc(r.title)}</strong></a><br>
                                <span class="ref-code">${esc(r.code)}</span> · <span class="section-meta">${esc(r.assistant)}</span>
                              </td>
                              <td><a href="#/machines/${esc(r.machineId)}">${esc(machineNameById(scoped, r.machineId))}</a></td>
                              <td>${statusTag(r.activity, r.activityTone)}</td>
                              <td>${statusTag(r.execution, r.executionTone)}</td>
                              <td class="num">${esc(r.freshnessLabel)}</td>
                            </tr>`)
                          .join("")}
                      </tbody>
                    </table>
                  </div>`
                : `<p class="helper-text">No active runs visible in this scope.</p>`
            }
          </section>
        </div>

        <div class="home-secondary">
          <!-- Compact Fleet Readiness: fast <10s answer to "Where to run?" -->
          <section class="panel-section" aria-labelledby="home-fleet-heading">
            <div class="section-head">
              <h2 id="home-fleet-heading">Where to run next</h2>
              <a href="#/machines" class="section-meta">Compare hosts →</a>
            </div>
            <p class="helper-text">Sample telemetry for a 24 GB GPU run. Recommendations never reserve or dispatch.</p>
            <ul class="item-list">
              ${placement.ranked
                .map((item) => {
                  const m = item.machine;
                  const g0 = m.gpus[0];
                  const quickSpec =
                    m.freshness === "stale"
                      ? "Free capacity Unknown (stale)"
                      : g0
                        ? (g0.vramFreeGb !== null ? g0.vramFreeGb.toFixed(1) + " GB VRAM free" : "VRAM Unknown") +
                          " · " +
                          (g0.tempC !== null ? g0.tempC + " °C" : "Temp Unknown")
                        : "CPU host";
                  return `
                  <li class="list-row">
                    <div class="list-row-main">
                      <div class="tag-row">
                        <a href="#/machines/${esc(m.id)}" class="list-row-title">${esc(m.name)}</a>
                        ${statusTag(item.verdict, item.tone)}
                      </div>
                      <p class="list-row-sub num">${esc(quickSpec)} · ${esc(m.lastObservedLabel)}</p>
                    </div>
                  </li>`;
                })
                .join("")}
            </ul>
          </section>

          <!-- Next Actions -->
          <section class="panel-section" aria-labelledby="home-next-heading">
            <div class="section-head">
              <h2 id="home-next-heading">Next actions</h2>
              <a href="#/ideas" class="section-meta">Ideas →</a>
            </div>
            <ul class="item-list">
              ${
                deferredIdeas.length
                  ? deferredIdeas
                      .map((i) => `
                        <li class="list-row">
                          <div class="list-row-main">
                            <div class="tag-row">
                              ${statusTag("Deferred revisit", "info")}
                              <span class="section-meta num">Revisit ${esc(i.revisitAt || "when ready")}</span>
                            </div>
                            <a href="#/ideas" class="list-row-title">${esc(i.title)}</a>
                            <p class="list-row-sub">${esc(i.deferReason || i.sentence)}</p>
                          </div>
                        </li>`)
                      .join("")
                  : ""
              }
              <li class="list-row">
                <div class="list-row-main">
                  <div class="tag-row">${statusTag("Quick capture", "neutral")}</div>
                  <span class="list-row-title">Have a new question or follow-up?</span>
                  <p class="list-row-sub">Capture one sentence without picking a project or machine first.</p>
                </div>
                <div class="list-row-actions">
                  <button type="button" class="btn btn-sm" id="home-quick-idea-btn">+ New idea</button>
                </div>
              </li>
            </ul>
          </section>
        </div>
      </div>
    `;

    const markBtn = document.getElementById("home-mark-reviewed-btn");
    if (markBtn) {
      markBtn.addEventListener("click", () => {
        if (!ensureCanWrite("public_safe")) return;
        const visibleIds = new Set(completedRuns.map((r) => r.id));
        state.data.runs.forEach((r) => {
          if (visibleIds.has(r.id)) r.reviewedInDemo = true;
        });
        state.lastReviewAckLabel = "just now";
        persist();
        renderCurrentRoute();
        announce("Marked visible completed runs as reviewed in demo data.");
      });
    }
    const qBtn = document.getElementById("home-quick-idea-btn");
    if (qBtn) {
      qBtn.addEventListener("click", (e) => openIdeaDialog(e.currentTarget));
    }
  }

  function renderProjectsList(scoped) {
    const f = state.filters.projects;
    const filtered = scoped.projects.filter((p) => {
      if (f.query) {
        const q = f.query.toLowerCase();
        const hay = [p.code, p.title, p.summary, p.latestResult && p.latestResult.summary].join(" ").toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (f.status !== "all" && p.status !== f.status) return false;
      if (f.machine !== "all" && !(p.machines || []).includes(f.machine)) return false;
      if (f.attention === "needs_attention" && !p.needsAttention) return false;
      if (f.attention === "awaiting_review" && !p.completedAwaitingReview) return false;
      return true;
    });

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Projects</h1>
          <p class="page-subtitle">Filter by status, machine, or review need. Open any project for full results and decision history.</p>
        </div>
        <span class="section-meta num">${esc(filtered.length)} of ${esc(scoped.projects.length)} visible</span>
      </div>

      <section class="filter-bar" aria-label="Filter projects">
        <div class="field field-grow">
          <label for="prj-filter-query">Search projects</label>
          <input type="search" id="prj-filter-query" value="${esc(f.query)}" placeholder="Title, code, or result…">
        </div>
        <div class="field">
          <label for="prj-filter-status">Status</label>
          <select id="prj-filter-status">
            <option value="all" ${f.status === "all" ? "selected" : ""}>All statuses</option>
            <option value="Active" ${f.status === "Active" ? "selected" : ""}>Active</option>
            <option value="Research" ${f.status === "Research" ? "selected" : ""}>Research</option>
            <option value="Paused" ${f.status === "Paused" ? "selected" : ""}>Paused</option>
          </select>
        </div>
        <div class="field">
          <label for="prj-filter-machine">Machine</label>
          <select id="prj-filter-machine">
            <option value="all" ${f.machine === "all" ? "selected" : ""}>All machines</option>
            ${scoped.machines.map((m) => `<option value="${esc(m.id)}" ${f.machine === m.id ? "selected" : ""}>${esc(m.name)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="prj-filter-attention">Attention</label>
          <select id="prj-filter-attention">
            <option value="all" ${f.attention === "all" ? "selected" : ""}>Any</option>
            <option value="needs_attention" ${f.attention === "needs_attention" ? "selected" : ""}>Needs attention</option>
            <option value="awaiting_review" ${f.attention === "awaiting_review" ? "selected" : ""}>Completed awaiting review</option>
          </select>
        </div>
        <button type="button" class="btn btn-subtle" id="prj-filter-clear">Clear filters</button>
      </section>

      ${
        filtered.length
          ? `<div class="table-scroll" tabindex="0" role="region" aria-label="Projects list">
              <table>
                <caption>Projects matching current filters</caption>
                <thead>
                  <tr>
                    <th>Project</th>
                    <th>Status</th>
                    <th>Latest result</th>
                    <th>Machines</th>
                    <th>Attention</th>
                  </tr>
                </thead>
                <tbody>
                  ${filtered
                    .map((p) => `
                      <tr>
                        <td>
                          <a href="#/projects/${esc(p.id)}"><strong>${esc(p.title)}</strong></a>
                          <span class="ref-code"> ${esc(p.code)}</span>
                          ${p.classification === "restricted" ? " " + statusTag("Restricted", "restricted") : ""}
                          <p class="list-row-sub">${esc(p.summary)}</p>
                        </td>
                        <td>${statusTag(p.status, p.status === "Active" ? "ok" : p.status === "Research" ? "info" : "neutral")}</td>
                        <td>
                          ${statusTag(p.latestResult.verdict, p.latestResult.verdictTone)}
                          <p class="list-row-sub">${esc(p.latestResult.completedAtLabel)}</p>
                        </td>
                        <td>
                          ${
                            p.machines.length
                              ? p.machines.map((mid) => `<a href="#/machines/${esc(mid)}">${esc(machineNameById(scoped, mid))}</a>`).join(", ")
                              : "—"
                          }
                        </td>
                        <td>
                          ${p.completedAwaitingReview ? statusTag("Awaiting review", "warn") : p.needsAttention ? statusTag("Needs attention", "warn") : statusTag("Clear", "neutral")}
                        </td>
                      </tr>`)
                    .join("")}
                </tbody>
              </table>
            </div>`
          : `<div class="empty-state">
              <h2>No projects match these filters</h2>
              <p class="helper-text">Try clearing filters or broadening your search term.</p>
              <button type="button" class="btn btn-subtle" id="prj-empty-clear">Reset project filters</button>
            </div>`
      }
    `;

    const bind = (id, key, evt) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener(evt || "change", () => {
          state.filters.projects[key] = el.value;
          persist();
          renderProjectsList(scoped);
          const refocused = document.getElementById(id);
          if (refocused && evt === "input") {
            refocused.focus();
            refocused.setSelectionRange(refocused.value.length, refocused.value.length);
          }
        });
      }
    };
    bind("prj-filter-query", "query", "input");
    bind("prj-filter-status", "status");
    bind("prj-filter-machine", "machine");
    bind("prj-filter-attention", "attention");

    const clearFn = () => {
      state.filters.projects = { query: "", status: "all", machine: "all", attention: "all" };
      persist();
      renderProjectsList(scoped);
      announce("Cleared project filters.");
    };
    const clearBtn = document.getElementById("prj-filter-clear");
    if (clearBtn) clearBtn.addEventListener("click", clearFn);
    const emptyClear = document.getElementById("prj-empty-clear");
    if (emptyClear) emptyClear.addEventListener("click", clearFn);
  }

  function renderProjectDetail(scoped, projectId) {
    const p = projectById(scoped, projectId);
    if (!p) {
      renderNotFound("Project not available", "This project does not exist or is hidden in your current viewing scope.", "#/projects", "Back to Projects");
      return;
    }
    const runs = scoped.runs.filter((r) => r.projectId === p.id);
    const notebooks = scoped.notebooks.filter((n) => n.projectId === p.id || (p.linkedNotebookIds || []).includes(n.id));
    const decisions = scoped.decisions.filter((d) => d.projectId === p.id);

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <a href="#/projects" class="back-link">← Back to Projects</a>
          <div class="tag-row">
            <span class="ref-code">${esc(p.code)}</span>
            ${statusTag(p.status, p.status === "Active" ? "ok" : "info")}
            ${p.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
            ${p.commitsSinceSummary >= 15 ? statusTag(p.narrativeStatus, "warn") : statusTag(p.narrativeStatus, "neutral")}
          </div>
          <h1>${esc(p.title)}</h1>
          <p class="page-subtitle">${esc(p.summary)}</p>
        </div>
      </div>

      <section class="panel-section" aria-labelledby="prj-latest-result-heading">
        <div class="section-head">
          <h2 id="prj-latest-result-heading">Latest result</h2>
          ${statusTag(p.latestResult.verdict, p.latestResult.verdictTone)}
        </div>
        <p>${esc(p.latestResult.summary)}</p>
        <div class="inline-actions">
          ${p.latestResult.runId ? `<a href="#/operations/run/${esc(p.latestResult.runId)}" class="btn btn-sm">Open run details</a>` : ""}
          ${notebooks[0] ? `<a href="#/research/${esc(notebooks[0].id)}" class="btn btn-sm btn-subtle">Open research notebook</a>` : ""}
        </div>
        <div class="unavailable-box">
          <button type="button" class="btn btn-sm" disabled>Start new run (unavailable in demo)</button>
          <p class="unavailable-note">Launching jobs or changing repositories requires the private control console.</p>
        </div>
      </section>

      <section class="panel-section" aria-labelledby="prj-runs-heading">
        <div class="section-head">
          <h2 id="prj-runs-heading">Runs &amp; experiments</h2>
          <span class="section-meta num">${esc(runs.length)} run${runs.length === 1 ? "" : "s"}</span>
        </div>
        ${
          runs.length
            ? `<div class="table-scroll" tabindex="0" role="region" aria-label="Project runs">
                <table>
                  <caption>Runs linked to ${esc(p.title)}</caption>
                  <thead><tr><th>Run</th><th>Host</th><th>Activity</th><th>Execution</th><th>Result</th></tr></thead>
                  <tbody>
                    ${runs
                      .map((r) => `
                        <tr>
                          <td><a href="#/operations/run/${esc(r.id)}"><strong>${esc(r.title)}</strong></a> <span class="ref-code">${esc(r.code)}</span></td>
                          <td><a href="#/machines/${esc(r.machineId)}">${esc(machineNameById(scoped, r.machineId))}</a></td>
                          <td>${statusTag(r.activity, r.activityTone)}</td>
                          <td>${statusTag(r.execution, r.executionTone)}</td>
                          <td>${statusTag(r.verdict, r.verdictTone)}</td>
                        </tr>`)
                      .join("")}
                  </tbody>
                </table>
              </div>`
            : `<p class="helper-text">No runs recorded for this project in the current view.</p>`
        }
      </section>

      <section class="panel-section" aria-labelledby="prj-history-heading">
        <div class="section-head">
          <h2 id="prj-history-heading">Research, decisions &amp; timeline</h2>
        </div>
        <ul class="item-list">
          ${p.history
            .map((h) => `
              <li class="list-row">
                <div class="list-row-main">
                  <div class="tag-row">
                    ${statusTag(h.kind, h.kind === "Result" ? "info" : "neutral")}
                    <span class="section-meta num">${esc(h.date)}</span>
                  </div>
                  <strong class="list-row-title">${esc(h.title)}</strong>
                  <p class="list-row-sub">${esc(h.detail)}</p>
                </div>
              </li>`)
            .join("")}
        </ul>
        ${
          decisions.length
            ? `<h3 style="margin-top:1rem;margin-bottom:0.5rem;">Linked decision proposals</h3>
               <ul class="item-list">
                 ${decisions
                   .map((d) => `
                     <li class="list-row">
                       <div class="list-row-main">
                         <div class="tag-row">${statusTag(d.status, d.status === "Pending proposal" ? "warn" : "neutral")} <span class="ref-code">${esc(d.code)}</span></div>
                         <a href="#/decisions/${esc(d.id)}" class="list-row-title">${esc(d.title)}</a>
                       </div>
                     </li>`)
                   .join("")}
               </ul>`
            : ""
        }
        <details class="disclosure">
          <summary>Technical details &amp; provenance</summary>
          <div class="disclosure-body">
            <dl class="kv-list">
              <div><dt>Stable project ID</dt><dd><code>${esc(p.provenance.uid)}</code></dd></div>
              <div><dt>Sample repository</dt><dd><code>${esc(p.provenance.repo)}</code></dd></div>
              <div><dt>Branch</dt><dd><code>${esc(p.provenance.branch)}</code></dd></div>
              <div><dt>Brief revision</dt><dd><code>${esc(p.provenance.commit)}</code></dd></div>
            </dl>
          </div>
        </details>
      </section>
    `;
  }

  function renderIdeas(scoped) {
    const activeIdeas = scoped.ideas.filter((i) => i.status === "Active");
    const deferredIdeas = scoped.ideas.filter((i) => i.status === "Deferred");
    const d = state.drafts.idea;
    const hasDraft = Boolean(d.sentence.trim() || d.title.trim() || d.tags.trim());

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Ideas</h1>
          <p class="page-subtitle">Capture a question in one sentence. No title, project, repository, or machine is required.</p>
        </div>
      </div>

      <section class="panel-section" aria-labelledby="idea-capture-heading">
        <div class="section-head">
          <h2 id="idea-capture-heading">Quick capture</h2>
          ${hasDraft ? `<span class="draft-badge">Draft saved automatically</span>` : ""}
        </div>
        <form id="inline-idea-form">
          <div class="field">
            <label for="inline-idea-sentence">One-sentence idea</label>
            <textarea id="inline-idea-sentence" rows="2" required placeholder="What is worth investigating next?">${esc(d.sentence)}</textarea>
          </div>
          <details class="disclosure" ${d.title || d.tags ? "open" : ""}>
            <summary>Optional details (working title, tags, visibility)</summary>
            <div class="disclosure-body">
              <div class="settings-grid">
                <div class="field">
                  <label for="inline-idea-title">Working title (optional)</label>
                  <input type="text" id="inline-idea-title" value="${esc(d.title)}" placeholder="Derived from sentence if blank">
                </div>
                <div class="field">
                  <label for="inline-idea-tags">Tags (comma-separated, optional)</label>
                  <input type="text" id="inline-idea-tags" value="${esc(d.tags)}" placeholder="memory, laptops">
                </div>
                <div class="field">
                  <label for="inline-idea-visibility">Visibility</label>
                  <select id="inline-idea-visibility">
                    <option value="internal" ${d.classification === "internal" ? "selected" : ""}>Internal workspace</option>
                    <option value="public_safe" ${d.classification === "public_safe" ? "selected" : ""}>Shared / public-safe</option>
                    <option value="restricted" ${d.classification === "restricted" ? "selected" : ""}>Restricted (owner only)</option>
                  </select>
                </div>
              </div>
            </div>
          </details>
          <div class="inline-actions" style="margin-top:0.85rem;">
            <button type="submit" class="btn btn-primary">Save idea</button>
            ${hasDraft ? `<button type="button" class="btn btn-subtle" id="inline-idea-clear-draft">Clear draft</button>` : ""}
          </div>
        </form>
      </section>

      <section class="panel-section" aria-labelledby="active-ideas-heading">
        <div class="section-head">
          <h2 id="active-ideas-heading">Active ideas</h2>
          <span class="section-meta num">${esc(activeIdeas.length)} active</span>
        </div>
        ${
          activeIdeas.length
            ? `<ul class="item-list">
                ${activeIdeas
                  .map((i) => `
                    <li class="list-row">
                      <div class="list-row-main">
                        <div class="tag-row">
                          <strong class="list-row-title">${esc(i.title)}</strong>
                          ${i.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
                          <span class="section-meta">${esc(i.createdAtLabel)}</span>
                        </div>
                        <p class="list-row-sub">${esc(i.sentence)}</p>
                        ${i.tags && i.tags.length ? `<div class="tag-row">${i.tags.map((t) => `<span class="ref-code">#${esc(t)}</span>`).join(" ")}</div>` : ""}
                      </div>
                      <div class="list-row-actions">
                        ${i.linkedNotebookId ? `<a href="#/research/${esc(i.linkedNotebookId)}" class="btn btn-sm">Open notebook</a>` : ""}
                        <button type="button" class="btn btn-sm btn-subtle" data-defer-idea="${esc(i.id)}">Defer for later</button>
                      </div>
                    </li>`)
                  .join("")}
              </ul>`
            : `<p class="helper-text">No active ideas in this view.</p>`
        }
      </section>

      <section class="panel-section" aria-labelledby="deferred-ideas-heading">
        <div class="section-head">
          <h2 id="deferred-ideas-heading">Deferred revisit queue</h2>
          <span class="section-meta num">${esc(deferredIdeas.length)} deferred</span>
        </div>
        ${
          deferredIdeas.length
            ? `<ul class="item-list">
                ${deferredIdeas
                  .map((i) => `
                    <li class="list-row">
                      <div class="list-row-main">
                        <div class="tag-row">
                          ${statusTag("Deferred", "warn")}
                          <strong class="list-row-title">${esc(i.title)}</strong>
                          <span class="section-meta num">Revisit: ${esc(i.revisitAt || "unscheduled")}</span>
                        </div>
                        <p class="list-row-sub">${esc(i.sentence)}</p>
                        ${i.deferReason ? `<p class="list-row-sub"><strong>Reason:</strong> ${esc(i.deferReason)}</p>` : ""}
                      </div>
                      <div class="list-row-actions">
                        <button type="button" class="btn btn-sm" data-reopen-idea="${esc(i.id)}">Reopen idea</button>
                      </div>
                    </li>`)
                  .join("")}
              </ul>`
            : `<p class="helper-text">No deferred ideas waiting to be revisited.</p>`
        }
      </section>
    `;

    const sentenceEl = document.getElementById("inline-idea-sentence");
    const titleEl = document.getElementById("inline-idea-title");
    const tagsEl = document.getElementById("inline-idea-tags");
    const visEl = document.getElementById("inline-idea-visibility");

    const syncDraft = () => {
      state.drafts.idea = {
        sentence: sentenceEl.value,
        title: titleEl.value,
        tags: tagsEl.value,
        classification: visEl.value,
      };
      persist();
    };
    [sentenceEl, titleEl, tagsEl, visEl].forEach((el) => el.addEventListener("input", syncDraft));

    document.getElementById("inline-idea-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      submitIdeaFromDraft(state.drafts.idea);
    });

    const clearBtn = document.getElementById("inline-idea-clear-draft");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        state.drafts.idea = { sentence: "", title: "", tags: "", classification: "internal" };
        persist();
        renderIdeas(getScopedData(state));
        announce("Cleared saved idea draft.");
      });
    }

    viewRoot.querySelectorAll("[data-defer-idea]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!ensureCanWrite("public_safe")) return;
        const id = btn.getAttribute("data-defer-idea");
        const idea = state.data.ideas.find((x) => x.id === id);
        if (idea) {
          idea.status = "Deferred";
          idea.revisitAt = "2027-01-31";
          idea.deferReason = "Deferred from Ideas view for later review.";
          persist();
          renderCurrentRoute();
          announce("Moved \"" + idea.title + "\" to the deferred revisit queue.");
        }
      });
    });

    viewRoot.querySelectorAll("[data-reopen-idea]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!ensureCanWrite("public_safe")) return;
        const id = btn.getAttribute("data-reopen-idea");
        const idea = state.data.ideas.find((x) => x.id === id);
        if (idea) {
          idea.status = "Active";
          persist();
          renderCurrentRoute();
          announce("Reopened \"" + idea.title + "\" (prior defer history preserved).");
        }
      });
    });
  }

  function submitIdeaFromDraft(draft) {
    const sentence = (draft.sentence || "").trim();
    if (!sentence) {
      announceError("Enter at least one sentence for your idea.");
      return false;
    }
    const cls = draft.classification || "internal";
    if (!ensureCanWrite(cls)) return false;

    const derivedTitle =
      (draft.title || "").trim() ||
      sentence.split(/[.!?]/)[0].trim().slice(0, 68);
    const tags = (draft.tags || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    state.idCounter += 1;
    const newIdea = {
      id: "ide-" + state.idCounter,
      title: derivedTitle,
      sentence,
      status: "Active",
      tags,
      classification: cls,
      createdAtLabel: "Just now",
      linkedNotebookId: null,
    };
    state.data.ideas.unshift(newIdea);
    state.drafts.idea = { sentence: "", title: "", tags: "", classification: "internal" };
    persist();
    renderCurrentRoute();
    announce("Saved idea: \"" + derivedTitle + "\".");
    return true;
  }

  function renderResearch(scoped, selectedId) {
    if (!scoped.notebooks.length) {
      viewRoot.innerHTML = `
        <div class="page-head">
          <div class="page-title-group">
            <h1>Research</h1>
            <p class="page-subtitle">No research notebooks are visible in this view.</p>
          </div>
        </div>
        <div class="empty-state">
          <h2>No notebooks available</h2>
          <p class="helper-text">Start from an idea or switch back to normal demo data in Settings.</p>
          <a href="#/ideas" class="btn btn-primary">Go to Ideas</a>
        </div>
      `;
      return;
    }

    const activeNb =
      (selectedId && scoped.notebooks.find((n) => n.id === selectedId)) ||
      (!selectedId && scoped.notebooks[0]) ||
      null;

    if (selectedId && !activeNb) {
      renderNotFound("Notebook not available", "This research notebook does not exist or is restricted in your current scope.", "#/research", "Back to Research");
      return;
    }

    const nb = activeNb;
    const linkedDecisions = scoped.decisions.filter((d) => d.notebookId === nb.id);
    const rpDraft = state.drafts.researchProposal;

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Research notebooks</h1>
          <p class="page-subtitle">Compare hypotheses, assistant disagreements, missing evidence, and related records before proposing a next step.</p>
        </div>
      </div>

      <div class="master-detail">
        <aside aria-label="Research notebooks list" class="master-list">
          ${scoped.notebooks
            .map((item) => `
              <a href="#/research/${esc(item.id)}" class="master-item" aria-current="${item.id === nb.id ? "true" : "false"}">
                <div class="tag-row">
                  <span class="ref-code">${esc(item.code)}</span>
                  ${item.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
                </div>
                <strong>${esc(item.title)}</strong>
                <span class="list-row-sub">${esc(item.status)} · ${esc(item.updatedAtLabel)}</span>
              </a>`)
            .join("")}
        </aside>

        <article class="detail-pane" aria-labelledby="nb-detail-heading">
          <section class="panel-section">
            <div class="section-head">
              <div>
                <div class="tag-row">
                  <span class="ref-code">${esc(nb.code)}</span>
                  ${statusTag(nb.status, "info")}
                  ${nb.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
                </div>
                <h2 id="nb-detail-heading" style="margin-top:0.35rem;">${esc(nb.title)}</h2>
              </div>
              <div class="inline-actions">
                <button type="button" class="btn btn-sm btn-subtle" id="export-md-btn">Export Markdown</button>
                <button type="button" class="btn btn-sm btn-subtle" id="export-json-btn">Export JSON</button>
              </div>
            </div>
            <p>${esc(nb.question)}</p>
            ${nb.projectId && projectById(scoped, nb.projectId) ? `<p class="helper-text">Linked project: <a href="#/projects/${esc(nb.projectId)}">${esc(projectById(scoped, nb.projectId).title)}</a></p>` : ""}

            <h3 style="margin-top:1rem;margin-bottom:0.5rem;">Hypotheses</h3>
            <ul class="item-list">
              ${nb.hypotheses
                .map((h) => `
                  <li class="list-row">
                    <div class="list-row-main">
                      <span>${esc(h.text)}</span>
                    </div>
                    ${statusTag(h.status, h.status.includes("Supported") ? "ok" : h.status.includes("Refuted") || h.status.includes("Disputed") ? "warn" : "info")}
                  </li>`)
                .join("")}
            </ul>

            <h3 style="margin-top:1.15rem;margin-bottom:0.5rem;">Disagreements &amp; contradictions</h3>
            ${
              nb.contradictions.length
                ? nb.contradictions
                    .map((c) => `
                      <div class="contradiction-pair">
                        <div class="claim-side">
                          <strong>${esc(c.leftAuthor)}</strong>
                          <p class="list-row-sub">${esc(c.leftClaim)}</p>
                        </div>
                        <div class="claim-side">
                          <strong>${esc(c.rightAuthor)}</strong>
                          <p class="list-row-sub">${esc(c.rightClaim)}</p>
                        </div>
                      </div>`)
                    .join("")
                : `<p class="helper-text">No recorded contradictions on this notebook.</p>`
            }

            <h3 style="margin-top:1.15rem;margin-bottom:0.5rem;">Contributions (all revisions preserved)</h3>
            <ul class="item-list">
              ${nb.contributions
                .map((c) => `
                  <li class="list-row">
                    <div class="list-row-main">
                      <div class="tag-row">
                        <strong>${esc(c.author)}</strong>
                        ${statusTag(c.kind, c.kind === "Counter-evidence" ? "warn" : "info")}
                        <span class="section-meta">${esc(c.revision)}</span>
                      </div>
                      <p class="list-row-sub">${esc(c.summary)}</p>
                    </div>
                    <span class="ref-code">${esc(c.citation)}</span>
                  </li>`)
                .join("")}
            </ul>

            <h3 style="margin-top:1.15rem;margin-bottom:0.5rem;">Missing evidence &amp; unavailable sources</h3>
            ${
              nb.missingEvidence.length
                ? `<ul class="item-list">
                    ${nb.missingEvidence
                      .map((m) => `
                        <li class="list-row">
                          <div class="list-row-main">
                            <strong>${esc(m.item)}</strong>
                            <p class="list-row-sub">${esc(m.reason)}</p>
                          </div>
                          ${statusTag("Missing evidence", "warn")}
                        </li>`)
                      .join("")}
                  </ul>`
                : `<p class="helper-text">No missing evidence flagged.</p>`
            }

            <h3 style="margin-top:1.15rem;margin-bottom:0.5rem;">Related records (never auto-merged)</h3>
            ${
              nb.relatedRecords.length
                ? `<ul class="item-list">
                    ${nb.relatedRecords
                      .map((r) => `
                        <li class="list-row">
                          <div class="list-row-main">
                            <div class="tag-row">
                              <strong>${esc(r.title)}</strong>
                              ${r.nameOnlyCollision ? statusTag("Same name, different topic", "warn") : statusTag(r.relation, "neutral")}
                              ${r.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
                            </div>
                            <p class="list-row-sub">${esc(r.source)} — ${esc(r.reason)}</p>
                          </div>
                        </li>`)
                      .join("")}
                  </ul>`
                : `<p class="helper-text">No related records visible in this scope.</p>`
            }

            <details class="disclosure">
              <summary>Provenance &amp; notebook metadata</summary>
              <div class="disclosure-body">
                <dl class="kv-list">
                  <div><dt>Notebook ID</dt><dd><code>${esc(nb.provenance.uid)}</code></dd></div>
                  <div><dt>Created UTC</dt><dd><code>${esc(nb.provenance.createdUtc)}</code></dd></div>
                  <div><dt>Commercial assessment</dt><dd>${esc(nb.provenance.commercialAssessment)}</dd></div>
                  <div><dt>Visibility</dt><dd>${esc(nb.classification)}</dd></div>
                </dl>
              </div>
            </details>
          </section>

          <section class="panel-section" aria-labelledby="nb-proposal-heading">
            <div class="section-head">
              <h2 id="nb-proposal-heading">Propose next step (proposal only)</h2>
              ${rpDraft.rationale.trim() ? `<span class="draft-badge">Draft saved</span>` : ""}
            </div>
            <p class="helper-text">Proposals are queued for owner review. Submitting a proposal never creates a repository or launches hardware.</p>
            <form id="research-proposal-form">
              <fieldset class="radio-grid">
                <legend>Proposed direction</legend>
                ${[
                  ["create", "Create project"],
                  ["extend_existing", "Extend existing"],
                  ["investigate_further", "Investigate further"],
                  ["defer", "Defer"],
                  ["abandon", "Close / abandon"],
                ]
                  .map(([val, lbl]) => `
                    <label class="radio-card">
                      <input type="radio" name="nb-choice" value="${val}" ${rpDraft.choice === val ? "checked" : ""}>
                      <span>${lbl}</span>
                    </label>`)
                  .join("")}
              </fieldset>
              <div class="field">
                <label for="nb-proposal-rationale">Why this direction? (required)</label>
                <textarea id="nb-proposal-rationale" rows="2" required placeholder="Summarise the evidence and any open questions…">${esc(rpDraft.rationale)}</textarea>
              </div>
              <div class="field" style="margin-top:0.65rem;">
                <label for="nb-proposal-tags">Revisit tag (optional; helpful if deferring)</label>
                <input type="text" id="nb-proposal-tags" value="${esc(rpDraft.deferTags)}" placeholder="q1-review">
              </div>
              <div class="inline-actions" style="margin-top:0.85rem;">
                <button type="submit" class="btn btn-primary">Record proposal</button>
              </div>
            </form>

            ${
              linkedDecisions.length
                ? `<h3 style="margin-top:1.15rem;margin-bottom:0.5rem;">Recorded proposals for this notebook</h3>
                   <ul class="item-list">
                     ${linkedDecisions
                       .map((d) => `
                         <li class="list-row">
                           <div class="list-row-main">
                             <div class="tag-row">
                               ${statusTag(d.status, d.status === "Pending proposal" ? "warn" : "neutral")}
                               <span class="ref-code">${esc(d.code)}</span>
                               <span class="section-meta">${esc(d.choice)} · ${esc(d.recordedAtLabel)}</span>
                             </div>
                             <a href="#/decisions/${esc(d.id)}" class="list-row-title">${esc(d.title)}</a>
                             <p class="list-row-sub">${esc(d.rationale)}</p>
                           </div>
                         </li>`)
                       .join("")}
                   </ul>`
                : ""
            }
          </section>
        </article>
      </div>
    `;

    document.getElementById("export-md-btn").addEventListener("click", (e) => openExportDialog(nb.id, "markdown", e.currentTarget));
    document.getElementById("export-json-btn").addEventListener("click", (e) => openExportDialog(nb.id, "json", e.currentTarget));

    const ratEl = document.getElementById("nb-proposal-rationale");
    const tagsEl = document.getElementById("nb-proposal-tags");
    const syncRpDraft = () => {
      const checked = viewRoot.querySelector('input[name="nb-choice"]:checked');
      state.drafts.researchProposal = {
        choice: checked ? checked.value : "extend_existing",
        rationale: ratEl.value,
        deferTags: tagsEl.value,
      };
      persist();
    };
    viewRoot.querySelectorAll('input[name="nb-choice"]').forEach((r) => r.addEventListener("change", syncRpDraft));
    ratEl.addEventListener("input", syncRpDraft);
    tagsEl.addEventListener("input", syncRpDraft);

    document.getElementById("research-proposal-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      if (!ensureCanWrite(nb.classification)) return;
      const rationale = ratEl.value.trim();
      if (!rationale) {
        announceError("Please add a short rationale before recording a proposal.");
        return;
      }
      const checked = viewRoot.querySelector('input[name="nb-choice"]:checked');
      const choiceVal = checked ? checked.value : "extend_existing";
      const labelMap = {
        create: "Create project",
        extend_existing: "Extend existing",
        investigate_further: "Investigate further",
        defer: "Defer",
        abandon: "Close / abandon",
      };
      state.idCounter += 1;
      state.data.decisions.unshift({
        id: "dec-" + state.idCounter,
        code: "DEC-" + state.idCounter,
        title: labelMap[choiceVal] + ": " + nb.title,
        choice: labelMap[choiceVal],
        status: choiceVal === "defer" ? "Deferred" : "Pending proposal",
        projectId: nb.projectId,
        notebookId: nb.id,
        classification: nb.classification,
        rationale,
        evidenceSummary: "Proposed from research notebook " + nb.code + ".",
        recordedAtLabel: "Just now",
        revisitAt: choiceVal === "defer" ? "2027-01-31" : null,
        tags: tagsEl.value.split(",").map((s) => s.trim()).filter(Boolean),
        provenance: {
          revisionUid: "dec_rev_demo_" + state.idCounter,
          proposalState: choiceVal === "defer" ? "deferred proposal" : "proposal (awaiting private owner approval)",
          authorityConferred: "None (0)",
        },
      });
      state.drafts.researchProposal = { choice: "extend_existing", rationale: "", deferTags: "" };
      persist();
      renderCurrentRoute();
      announce("Recorded proposal for " + nb.title + " (proposal only — no live action taken).");
    });
  }

  function renderOperations(scoped, sub, subId) {
    if (sub === "run" && subId) {
      renderRunDetail(scoped, subId);
      return;
    }
    if (sub === "alert" && subId) {
      renderAlertDetail(scoped, subId);
      return;
    }

    const f = state.filters.operations;
    const filteredRuns = scoped.runs.filter((r) => {
      if (f.machine !== "all" && r.machineId !== f.machine) return false;
      if (f.project !== "all" && r.projectId !== f.project) return false;
      if (f.attention === "active" && r.execution !== "Running" && r.execution !== "Interrupted") return false;
      if (f.attention === "review" && !r.awaitingReview) return false;
      return true;
    });

    const filteredAlerts = scoped.alerts.filter((a) => {
      if (f.machine !== "all" && a.machineId !== f.machine) return false;
      if (f.project !== "all" && a.projectId !== f.project) return false;
      return true;
    });

    const openAlertsCount = scoped.alerts.filter((a) => a.status === "Needs review").length;
    const coverageSummary = scoped.machines.map((m) => {
      const nonObs = m.coverage.filter((c) => c.status !== "Observed");
      return {
        machine: m,
        label: nonObs.length ? nonObs.map((c) => c.source + ": " + c.status).join("; ") : "All sources observed",
        ok: nonObs.length === 0,
      };
    });

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Operations</h1>
          <p class="page-subtitle">Activity, execution state, and scientific results are shown separately so a finished or paused run is never misread as a pass or failure.</p>
        </div>
      </div>

      <section class="filter-bar" aria-label="Filter operations">
        <div class="field">
          <label for="ops-filter-machine">Machine</label>
          <select id="ops-filter-machine">
            <option value="all" ${f.machine === "all" ? "selected" : ""}>All machines</option>
            ${scoped.machines.map((m) => `<option value="${esc(m.id)}" ${f.machine === m.id ? "selected" : ""}>${esc(m.name)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="ops-filter-project">Project</label>
          <select id="ops-filter-project">
            <option value="all" ${f.project === "all" ? "selected" : ""}>All projects</option>
            ${scoped.projects.map((p) => `<option value="${esc(p.id)}" ${f.project === p.id ? "selected" : ""}>${esc(p.code)} · ${esc(p.title)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="ops-filter-attention">Runs shown</label>
          <select id="ops-filter-attention">
            <option value="all" ${f.attention === "all" ? "selected" : ""}>All runs</option>
            <option value="active" ${f.attention === "active" ? "selected" : ""}>Active &amp; paused only</option>
            <option value="review" ${f.attention === "review" ? "selected" : ""}>Completed awaiting review</option>
          </select>
        </div>
        <button type="button" class="btn btn-subtle" id="ops-filter-clear">Clear filters</button>
      </section>

      <section class="panel-section" aria-labelledby="ops-runs-heading">
        <div class="section-head">
          <h2 id="ops-runs-heading">Runs &amp; handovers</h2>
          <span class="section-meta num">${esc(filteredRuns.length)} run${filteredRuns.length === 1 ? "" : "s"}</span>
        </div>
        ${
          filteredRuns.length
            ? `<div class="table-scroll" tabindex="0" role="region" aria-label="Operations runs table">
                <table>
                  <caption>Observed runs with separate activity, execution, and scientific result</caption>
                  <thead>
                    <tr>
                      <th>Run &amp; project</th>
                      <th>Host</th>
                      <th>Activity</th>
                      <th>Execution</th>
                      <th>Result</th>
                      <th>Freshness</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${filteredRuns
                      .map((r) => {
                        const prj = projectById(scoped, r.projectId);
                        return `
                        <tr>
                          <td>
                            <a href="#/operations/run/${esc(r.id)}"><strong>${esc(r.title)}</strong></a>
                            <span class="ref-code"> ${esc(r.code)}</span><br>
                            <span class="section-meta">${esc(prj ? prj.title : "")} · ${esc(r.assistant)}</span>
                            ${r.heldProposal ? `<div style="margin-top:0.25rem;">${statusTag("Held retry proposal", "warn")}</div>` : ""}
                          </td>
                          <td><a href="#/machines/${esc(r.machineId)}">${esc(machineNameById(scoped, r.machineId))}</a></td>
                          <td>${statusTag(r.activity, r.activityTone)}</td>
                          <td>${statusTag(r.execution, r.executionTone)}</td>
                          <td>${statusTag(r.verdict, r.verdictTone)}</td>
                          <td class="num">${esc(r.freshnessLabel)}</td>
                        </tr>`;
                      })
                      .join("")}
                  </tbody>
                </table>
              </div>`
            : `<p class="helper-text">No runs match the current filters.</p>`
        }
      </section>

      <section class="panel-section" aria-labelledby="ops-alerts-heading">
        <div class="section-head">
          <h2 id="ops-alerts-heading">Unattended workload alerts (observation only)</h2>
          <span class="section-meta num">${esc(openAlertsCount)} open alert${openAlertsCount === 1 ? "" : "s"}</span>
        </div>
        <p class="helper-text">Flags idle containers or detached processes holding resources. Review or mark expected work below; no automatic cleanup or termination is performed.</p>
        ${
          filteredAlerts.length
            ? `<ul class="item-list">
                ${filteredAlerts
                  .map((a) => `
                    <li class="list-row">
                      <div class="list-row-main">
                        <div class="tag-row">
                          ${statusTag(a.status, a.status === "Needs review" ? "err" : a.status === "Expected work" ? "info" : "ok")}
                          <span class="ref-code">${esc(a.code)}</span>
                          <span class="section-meta">${esc(machineNameById(scoped, a.machineId))} · ${esc(a.workloadType)} · ${esc(a.resources)}</span>
                        </div>
                        <a href="#/operations/alert/${esc(a.id)}" class="list-row-title">${esc(a.title)}</a>
                        <p class="list-row-sub">${esc(a.whyFlagged)}</p>
                        ${a.acknowledgement ? `<p class="list-row-sub"><strong>Review note:</strong> ${esc(a.acknowledgement)}</p>` : ""}
                      </div>
                      <div class="list-row-actions">
                        <a href="#/operations/alert/${esc(a.id)}" class="btn btn-sm">Inspect &amp; review</a>
                      </div>
                    </li>`)
                  .join("")}
              </ul>`
            : `<p class="helper-text">No unattended workload alerts visible for these filters.</p>`
        }

        <details class="disclosure">
          <summary>Observation coverage summary (${esc(scoped.machines.length)} hosts)</summary>
          <div class="disclosure-body">
            <ul class="item-list">
              ${coverageSummary
                .map((c) => `
                  <li class="list-row">
                    <div class="list-row-main">
                      <a href="#/machines/${esc(c.machine.id)}" class="list-row-title">${esc(c.machine.name)}</a>
                      <p class="list-row-sub">${esc(c.label)}</p>
                    </div>
                    ${statusTag(c.ok ? "Complete" : "Partial / Stale", c.ok ? "ok" : "warn")}
                  </li>`)
                .join("")}
            </ul>
          </div>
        </details>
      </section>
    `;

    const bind = (id, key) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("change", () => {
          state.filters.operations[key] = el.value;
          persist();
          renderOperations(scoped, null, null);
        });
      }
    };
    bind("ops-filter-machine", "machine");
    bind("ops-filter-project", "project");
    bind("ops-filter-attention", "attention");
    const clr = document.getElementById("ops-filter-clear");
    if (clr) {
      clr.addEventListener("click", () => {
        state.filters.operations = { machine: "all", project: "all", attention: "all" };
        persist();
        renderOperations(scoped, null, null);
      });
    }
  }

  function renderRunDetail(scoped, runId) {
    const r = scoped.runs.find((x) => x.id === runId);
    if (!r) {
      renderNotFound("Run not available", "This run does not exist or is hidden in your current viewing scope.", "#/operations", "Back to Operations");
      return;
    }
    const prj = projectById(scoped, r.projectId);

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <a href="#/operations" class="back-link">← Back to Operations</a>
          <div class="tag-row">
            <span class="ref-code">${esc(r.code)}</span>
            ${statusTag("Activity: " + r.activity, r.activityTone)}
            ${statusTag("Execution: " + r.execution, r.executionTone)}
            ${statusTag("Result: " + r.verdict, r.verdictTone)}
          </div>
          <h1>${esc(r.title)}</h1>
          <p class="page-subtitle">${esc(r.freshnessLabel)} · Host: <a href="#/machines/${esc(r.machineId)}">${esc(machineNameById(scoped, r.machineId))}</a>${prj ? ` · Project: <a href="#/projects/${esc(prj.id)}">${esc(prj.title)}</a>` : ""}</p>
        </div>
      </div>

      <section class="panel-section">
        <h2>Observed summary</h2>
        <p>${esc(r.progressNote)}</p>
        <dl class="kv-list">
          <div><dt>Assistant / tool</dt><dd>${esc(r.assistant)}</dd></div>
          <div><dt>Activity state</dt><dd>${esc(r.activity)}</dd></div>
          <div><dt>Execution state</dt><dd>${esc(r.execution)}</dd></div>
          <div><dt>Scientific result</dt><dd>${esc(r.verdict)}</dd></div>
        </dl>

        ${
          r.handover
            ? `<div class="list-row" style="margin-top:1rem;">
                <div class="list-row-main">
                  <div class="tag-row">${statusTag("Handover checkpoint", "info")} <strong>${esc(r.handover.fromAssistant)} → ${esc(r.handover.toAssistant)}</strong></div>
                  <p class="list-row-sub">${esc(r.handover.checkpointSummary)}</p>
                </div>
              </div>`
            : ""
        }

        ${
          r.heldProposal
            ? `<div class="list-row" style="margin-top:0.75rem;">
                <div class="list-row-main">
                  <div class="tag-row">${statusTag("Held proposal", "warn")} <strong>${esc(r.heldProposal.title)}</strong></div>
                  <p class="list-row-sub">${esc(r.heldProposal.status)}</p>
                </div>
              </div>`
            : ""
        }

        <div class="unavailable-box">
          <button type="button" class="btn btn-sm" disabled>Stop run (unavailable)</button>
          <button type="button" class="btn btn-sm" disabled>Dispatch retry (unavailable)</button>
          <p class="unavailable-note">Stopping runs or dispatching held proposals is not available in this demo preview; live actions require the private console.</p>
        </div>

        <details class="disclosure">
          <summary>Evidence &amp; provenance</summary>
          <div class="disclosure-body">
            <dl class="kv-list">
              <div><dt>Run ID</dt><dd><code>${esc(r.provenance.runUid)}</code></dd></div>
              <div><dt>Attempt ID</dt><dd><code>${esc(r.provenance.attemptUid)}</code></dd></div>
              <div><dt>Brief commit</dt><dd><code>${esc(r.provenance.briefCommit)}</code></dd></div>
              <div><dt>Observed UTC</dt><dd><code>${esc(r.provenance.observedUtc)}</code></dd></div>
            </dl>
          </div>
        </details>
      </section>
    `;
  }

  function renderAlertDetail(scoped, alertId) {
    const a = scoped.alerts.find((x) => x.id === alertId);
    if (!a) {
      renderNotFound("Alert not available", "This alert does not exist or is hidden in your current viewing scope.", "#/operations", "Back to Operations");
      return;
    }
    const prj = projectById(scoped, a.projectId);

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <a href="#/operations" class="back-link">← Back to Operations</a>
          <div class="tag-row">
            <span class="ref-code">${esc(a.code)}</span>
            ${statusTag(a.status, a.status === "Needs review" ? "err" : a.status === "Expected work" ? "info" : "ok")}
            <span class="section-meta">${esc(a.freshnessLabel)}</span>
          </div>
          <h1>${esc(a.title)}</h1>
          <p class="page-subtitle">Host: <a href="#/machines/${esc(a.machineId)}">${esc(machineNameById(scoped, a.machineId))}</a> · ${esc(a.workloadType)}${prj ? ` · Project: <a href="#/projects/${esc(prj.id)}">${esc(prj.title)}</a>` : ""}</p>
        </div>
      </div>

      <section class="panel-section">
        <h2>Why this was flagged</h2>
        <p>${esc(a.whyFlagged)}</p>
        <dl class="kv-list">
          <div><dt>Resources held</dt><dd class="num">${esc(a.resources)}</dd></div>
          <div><dt>Reservation impact</dt><dd>${esc(a.reservationNote)}</dd></div>
          <div><dt>Current review state</dt><dd>${esc(a.status)}${a.expectedUntil ? " (until " + esc(a.expectedUntil) + ")" : ""}</dd></div>
          <div><dt>Latest note</dt><dd>${esc(a.acknowledgement || "None recorded yet")}</dd></div>
        </dl>

        <form id="alert-review-form" style="margin-top:1.15rem;">
          <div class="field">
            <label for="alert-review-note">Review note (demo)</label>
            <input type="text" id="alert-review-note" placeholder="e.g. Verified idle container after sweep finished" required>
          </div>
          <div class="inline-actions" style="margin-top:0.75rem;">
            <button type="submit" class="btn btn-primary" data-review-action="ack">Acknowledge alert (demo)</button>
            <button type="button" class="btn btn-subtle" id="alert-expected-btn">Mark as expected work for 24h (demo)</button>
          </div>
        </form>

        <div class="unavailable-box">
          <button type="button" class="btn btn-sm" disabled>Clean up / terminate process (unavailable)</button>
          <p class="unavailable-note">Unattended workload reports are observation-only and never kill containers or release reservations automatically.</p>
        </div>

        <details class="disclosure">
          <summary>Detection signals &amp; coverage provenance</summary>
          <div class="disclosure-body">
            <dl class="kv-list">
              <div><dt>Finding ID</dt><dd><code>${esc(a.provenance.findingUid)}</code></dd></div>
              <div><dt>Signals</dt><dd><code>${esc(a.provenance.signals.join(", "))}</code></dd></div>
              <div><dt>Coverage</dt><dd>${esc(a.provenance.coverage)}</dd></div>
            </dl>
          </div>
        </details>
      </section>
    `;

    const noteEl = document.getElementById("alert-review-note");
    const targetAlert = state.data.alerts.find((x) => x.id === a.id);

    document.getElementById("alert-review-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      if (!ensureCanWrite(a.classification)) return;
      const note = noteEl.value.trim();
      if (!note) {
        announceError("Please enter a short review note.");
        return;
      }
      targetAlert.status = "Acknowledged";
      targetAlert.acknowledgement = note + " (" + scopeMeta(state.prefs.scope).shortLabel + ", demo)";
      targetAlert.expectedUntil = null;
      persist();
      renderCurrentRoute();
      announce("Acknowledged alert " + a.code + " in demo workspace.");
    });

    document.getElementById("alert-expected-btn").addEventListener("click", () => {
      if (!ensureCanWrite(a.classification)) return;
      const note = noteEl.value.trim() || "Expected background work";
      targetAlert.status = "Expected work";
      targetAlert.expectedUntil = "2027-01-01 08:45 UTC";
      targetAlert.acknowledgement = note + " (time-limited exception, demo)";
      persist();
      renderCurrentRoute();
      announce("Marked " + a.code + " as expected work for 24h in demo workspace.");
    });
  }

  function renderMeter(label, valueText, pct, tone) {
    if (pct === null || pct === undefined) {
      return `
        <div class="meter-block">
          <div class="meter-head"><span>${esc(label)}</span><span class="meter-unknown">${esc(valueText)}</span></div>
          <div class="meter-track" role="img" aria-label="${esc(label + ": " + valueText)}"></div>
        </div>
      `;
    }
    const clamped = Math.max(0, Math.min(100, Math.round(pct)));
    const cls = tone ? " meter-" + tone : "";
    return `
      <div class="meter-block">
        <div class="meter-head"><span>${esc(label)}</span><strong class="num">${esc(valueText)}</strong></div>
        <div class="meter-track" role="img" aria-label="${esc(label + ": " + valueText)}">
          <div class="meter-fill${cls}" style="width:${clamped}%"></div>
        </div>
      </div>
    `;
  }

  function renderMachines(scoped, machineId) {
    if (machineId) {
      renderMachineDetail(scoped, machineId);
      return;
    }

    if (!scoped.machines.length) {
      viewRoot.innerHTML = `
        <div class="page-head">
          <div class="page-title-group"><h1>Machines</h1><p class="page-subtitle">No demo hosts available in this preview state.</p></div>
        </div>
        <div class="empty-state">
          <h2>No machines loaded</h2>
          <p class="helper-text">Switch back to normal demo data in Settings to inspect the floral sample fleet.</p>
        </div>
      `;
      return;
    }

    const placement = evaluatePlacement(scoped.machines, state.filters.placementProfileId);

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Machines</h1>
          <p class="page-subtitle">Fictional sample fleet telemetry. Missing or stale readings are always marked Unknown — never 0.</p>
        </div>
      </div>

      <!-- P06a Placement Recommendation Helper -->
      <section class="panel-section placement-card" aria-labelledby="placement-heading">
        <div class="section-head">
          <div>
            <h2 id="placement-heading">Where can my next run go?</h2>
            <p class="helper-text" style="margin-bottom:0;">Compares free GPU memory, thermal headroom, active reservations, and telemetry freshness. <strong>Recommendation only — does not reserve, approve, or dispatch.</strong></p>
          </div>
          <div class="field" style="min-width:260px;">
            <label for="placement-profile-select">Sample workload</label>
            <select id="placement-profile-select">
              ${WORKLOAD_PROFILES.map((p) => `<option value="${esc(p.id)}" ${p.id === placement.profile.id ? "selected" : ""}>${esc(p.label)}</option>`).join("")}
            </select>
          </div>
        </div>

        <div class="item-list">
          ${placement.ranked
            .map((item) => `
              <div class="placement-row ${item.bestFit ? "placement-best" : ""}">
                <div>
                  <a href="#/machines/${esc(item.machine.id)}" class="list-row-title">${esc(item.machine.name)}</a>
                  <div style="margin-top:0.25rem;">${statusTag(item.verdict, item.tone)}</div>
                </div>
                <p class="list-row-sub" style="margin:0;">${esc(item.reason)}</p>
                <a href="#/machines/${esc(item.machine.id)}" class="btn btn-sm">Inspect host</a>
              </div>`)
            .join("")}
        </div>
      </section>

      <!-- Fleet Cards -->
      <section class="fleet-grid" aria-label="Machine cards">
        ${scoped.machines
          .map((m) => {
            const cpuUsedPct = m.cpu.freeCores === null ? null : ((m.cpu.totalCores - m.cpu.freeCores) / m.cpu.totalCores) * 100;
            const ramUsedPct = m.memory.freeGb === null ? null : ((m.memory.totalGb - m.memory.freeGb) / m.memory.totalGb) * 100;
            const alertsCount = scoped.alerts.filter((a) => a.machineId === m.id && a.status === "Needs review").length;
            return `
            <article class="panel-section" style="margin-bottom:0;">
              <div class="section-head">
                <div>
                  <h2 style="display:flex;align-items:center;gap:0.5rem;">
                    <a href="#/machines/${esc(m.id)}">${esc(m.name)}</a>
                  </h2>
                  <p class="list-row-sub">${esc(m.role)}</p>
                </div>
                <div class="tag-row">
                  ${statusTag(m.freshness === "fresh" ? "Fresh · " + m.lastObservedLabel : m.lastObservedLabel, m.freshness === "fresh" ? "ok" : "warn")}
                  ${alertsCount ? statusTag(alertsCount + " alert", "err") : ""}
                </div>
              </div>

              ${renderMeter(
                "CPU cores",
                m.cpu.freeCores === null ? "Unknown (stale)" : m.cpu.freeCores + " of " + m.cpu.totalCores + " free · " + (m.cpu.tempC !== null ? m.cpu.tempC + " °C" : "Temp Unknown"),
                cpuUsedPct,
                "info"
              )}
              ${renderMeter(
                "Memory (RAM)",
                m.memory.freeGb === null ? "Unknown (stale)" : m.memory.freeGb + " of " + m.memory.totalGb + " GB free",
                ramUsedPct,
                "info"
              )}
              ${m.gpus
                .map((g) => {
                  const vramPct = g.vramUsedGb === null ? null : (g.vramUsedGb / g.vramTotalGb) * 100;
                  const tempTone = g.tempC !== null && g.tempLimitC - g.tempC < 8 ? "err" : g.reservation ? "warn" : "ok";
                  const labelText =
                    g.vramFreeGb === null
                      ? "Unknown (stale)"
                      : g.vramFreeGb.toFixed(1) + "/" + g.vramTotalGb + " GB free · " + g.tempC + " °C · " + g.status;
                  return renderMeter(g.name, labelText, vramPct, tempTone);
                })
                .join("")}

              <p class="list-row-sub" style="margin-top:0.5rem;">${esc(m.notes)}</p>
              <div class="inline-actions" style="margin-top:0.85rem;">
                <a href="#/machines/${esc(m.id)}" class="btn btn-sm">Open machine details</a>
              </div>
            </article>`;
          })
          .join("")}
      </section>

      <!-- Accessible Text/Table Alternative for All Fleet Metrics -->
      <section class="panel-section" style="margin-top:var(--section-gap);" aria-labelledby="fleet-table-heading">
        <div class="section-head">
          <h2 id="fleet-table-heading">Fleet capacity table (accessible summary)</h2>
        </div>
        <div class="table-scroll" tabindex="0" role="region" aria-label="Fleet capacity comparison table">
          <table>
            <caption>Numeric comparison of sample floral fleet capacity and freshness</caption>
            <thead>
              <tr>
                <th>Machine</th>
                <th>Last observed</th>
                <th>CPU free</th>
                <th>RAM free</th>
                <th>GPUs &amp; thermal</th>
                <th>Reservations</th>
              </tr>
            </thead>
            <tbody>
              ${scoped.machines
                .map((m) => `
                  <tr>
                    <td><a href="#/machines/${esc(m.id)}"><strong>${esc(m.name)}</strong></a></td>
                    <td class="num">${esc(m.lastObservedLabel)}</td>
                    <td class="num">${m.cpu.freeCores === null ? "Unknown" : esc(m.cpu.freeCores + " / " + m.cpu.totalCores + " cores")}</td>
                    <td class="num">${m.memory.freeGb === null ? "Unknown" : esc(m.memory.freeGb + " / " + m.memory.totalGb + " GB")}</td>
                    <td class="num">${m.gpus.map((g) => esc(g.name + ": " + (g.vramFreeGb === null ? "Unknown" : g.vramFreeGb.toFixed(1) + " GB free, " + g.tempC + " °C"))).join("<br>")}</td>
                    <td>${m.gpus.some((g) => g.reservation) ? esc(m.gpus.filter((g) => g.reservation).map((g) => g.name + " (" + g.reservation + ")").join("; ")) : "None"}</td>
                  </tr>`)
                .join("")}
            </tbody>
          </table>
        </div>
      </section>
    `;

    const sel = document.getElementById("placement-profile-select");
    if (sel) {
      sel.addEventListener("change", () => {
        state.filters.placementProfileId = sel.value;
        persist();
        renderMachines(scoped, null);
        announce("Updated placement comparison for selected workload.");
      });
    }
  }

  function renderMachineDetail(scoped, machineId) {
    const m = scoped.machines.find((x) => x.id === machineId);
    if (!m) {
      renderNotFound("Machine not available", "This machine does not exist or is restricted in your current viewing scope.", "#/machines", "Back to Machines");
      return;
    }
    const runs = scoped.runs.filter((r) => r.machineId === m.id);
    const alerts = scoped.alerts.filter((a) => a.machineId === m.id);

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <a href="#/machines" class="back-link">← Back to Machines</a>
          <div class="tag-row">
            ${statusTag(m.freshness === "fresh" ? "Fresh · " + m.lastObservedLabel : m.lastObservedLabel, m.freshness === "fresh" ? "ok" : "warn")}
            <span class="section-meta">${esc(m.role)}</span>
          </div>
          <h1>${esc(m.name)}</h1>
          <p class="page-subtitle">${esc(m.notes)}</p>
        </div>
      </div>

      <section class="panel-section">
        <h2>GPUs &amp; reservations</h2>
        <div class="table-scroll" tabindex="0" role="region" aria-label="GPU details table">
          <table>
            <caption>Per-device GPU memory, temperature, and reservation status on ${esc(m.name)}</caption>
            <thead>
              <tr><th>Device</th><th>VRAM free / total</th><th>Utilisation</th><th>Temperature / limit</th><th>Status &amp; reservation</th></tr>
            </thead>
            <tbody>
              ${m.gpus
                .map((g) => `
                  <tr>
                    <td><strong>${esc(g.name)}</strong></td>
                    <td class="num">${g.vramFreeGb === null ? "Unknown" : esc(g.vramFreeGb.toFixed(1) + " / " + g.vramTotalGb + " GB")}</td>
                    <td class="num">${g.utilPct === null ? "Unknown" : esc(g.utilPct + "%")}</td>
                    <td class="num">${g.tempC === null ? "Unknown" : esc(g.tempC + " °C / " + g.tempLimitC + " °C")}</td>
                    <td>
                      ${statusTag(g.status, g.status.includes("Available") ? "ok" : g.status.includes("Warm") ? "err" : "warn")}
                      ${g.reservation ? `<p class="list-row-sub" style="margin-top:0.25rem;">${esc(g.reservation)}</p>` : ""}
                    </td>
                  </tr>`)
                .join("")}
            </tbody>
          </table>
        </div>
      </section>

      <section class="panel-section">
        <h2>CPU, memory &amp; observation coverage</h2>
        <dl class="kv-list">
          <div><dt>CPU cores free / reserved</dt><dd class="num">${m.cpu.freeCores === null ? "Unknown" : esc(m.cpu.freeCores + " free / " + m.cpu.reservedCores + " reserved (of " + m.cpu.totalCores + ")")}</dd></div>
          <div><dt>CPU thermal &amp; throttle</dt><dd class="num">${m.cpu.tempC === null ? esc(m.cpu.thermalStatus) : esc(m.cpu.tempC + " °C (" + m.cpu.thermalStatus + ")")} · Throttle delta: ${m.cpu.throttleDelta === null ? esc(m.cpu.throttleNote || "Unknown") : esc(m.cpu.throttleDelta)}</dd></div>
          <div><dt>RAM free / reserved</dt><dd class="num">${m.memory.freeGb === null ? "Unknown" : esc(m.memory.freeGb + " GB free / " + m.memory.reservedGb + " GB reserved (of " + m.memory.totalGb + " GB)")}</dd></div>
          <div><dt>Scratch disk free</dt><dd class="num">${m.memory.scratchFreeGb === null ? "Unknown" : esc(m.memory.scratchFreeGb + " / " + m.memory.scratchTotalGb + " GB")}</dd></div>
        </dl>

        <h3 style="margin-top:1.15rem;margin-bottom:0.5rem;">Per-source observation coverage</h3>
        <ul class="item-list">
          ${m.coverage
            .map((c) => `
              <li class="list-row">
                <div class="list-row-main">
                  <strong>${esc(c.source)}</strong>
                  <p class="list-row-sub">${esc(c.detail)}</p>
                </div>
                ${statusTag(c.status, c.status === "Observed" ? "ok" : c.status === "Unavailable" ? "err" : "warn")}
              </li>`)
            .join("")}
        </ul>

        <div class="unavailable-box">
          <button type="button" class="btn btn-sm" disabled>Reserve GPU or dispatch job (unavailable)</button>
          <p class="unavailable-note">Host reservations and dispatch require private control plane approval. Demo view is read-only.</p>
        </div>

        <details class="disclosure">
          <summary>Telemetry provenance</summary>
          <div class="disclosure-body">
            <dl class="kv-list">
              <div><dt>Last observed UTC</dt><dd><code>${esc(m.lastObservedUtc)}</code></dd></div>
              <div><dt>Sample boot ID</dt><dd><code>${esc(m.bootId)}</code></dd></div>
              <div><dt>Data source</dt><dd>Fictional local demo fixture (not live fleet telemetry)</dd></div>
            </dl>
          </div>
        </details>
      </section>

      ${
        alerts.length || runs.length
          ? `<section class="panel-section">
              <h2>Linked runs &amp; alerts on ${esc(m.name)}</h2>
              <ul class="item-list">
                ${alerts
                  .map((a) => `
                    <li class="list-row">
                      <div class="list-row-main">
                        <div class="tag-row">${statusTag("Alert · " + a.status, a.status === "Needs review" ? "err" : "ok")} <span class="ref-code">${esc(a.code)}</span></div>
                        <a href="#/operations/alert/${esc(a.id)}" class="list-row-title">${esc(a.title)}</a>
                      </div>
                    </li>`)
                  .join("")}
                ${runs
                  .map((r) => `
                    <li class="list-row">
                      <div class="list-row-main">
                        <div class="tag-row">${statusTag(r.activity, r.activityTone)} ${statusTag(r.verdict, r.verdictTone)} <span class="ref-code">${esc(r.code)}</span></div>
                        <a href="#/operations/run/${esc(r.id)}" class="list-row-title">${esc(r.title)}</a>
                      </div>
                    </li>`)
                  .join("")}
              </ul>
            </section>`
          : ""
      }
    `;
  }

  function renderDecisions(scoped, decisionId) {
    if (decisionId) {
      renderDecisionDetail(scoped, decisionId);
      return;
    }

    const filterStatus = state.filters.decisions.status;
    const filtered = scoped.decisions.filter((d) => filterStatus === "all" || d.status === filterStatus);
    const pendingCount = scoped.decisions.filter((d) => d.status === "Pending proposal").length;
    const dp = state.drafts.decisionProposal;

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <h1>Decisions</h1>
          <p class="page-subtitle">Proposal-only queue and decision history. Recording or deferring a proposal here never approves or executes live changes.</p>
        </div>
        <span class="section-meta num">${esc(pendingCount)} pending proposal${pendingCount === 1 ? "" : "s"}</span>
      </div>

      <section class="filter-bar" aria-label="Filter decisions">
        <div class="field">
          <label for="dec-filter-status">Show</label>
          <select id="dec-filter-status">
            <option value="all" ${filterStatus === "all" ? "selected" : ""}>All proposals &amp; history</option>
            <option value="Pending proposal" ${filterStatus === "Pending proposal" ? "selected" : ""}>Pending proposals</option>
            <option value="Deferred" ${filterStatus === "Deferred" ? "selected" : ""}>Deferred</option>
          </select>
        </div>
      </section>

      <section class="panel-section" aria-labelledby="dec-queue-heading">
        <div class="section-head">
          <h2 id="dec-queue-heading">Decision proposals</h2>
          <span class="section-meta num">${esc(filtered.length)} item${filtered.length === 1 ? "" : "s"}</span>
        </div>
        ${
          filtered.length
            ? `<ul class="item-list">
                ${filtered
                  .map((d) => `
                    <li class="list-row">
                      <div class="list-row-main">
                        <div class="tag-row">
                          ${statusTag(d.status, d.status === "Pending proposal" ? "warn" : "neutral")}
                          ${statusTag(d.choice, "info")}
                          <span class="ref-code">${esc(d.code)}</span>
                          ${d.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
                          <span class="section-meta">${esc(d.recordedAtLabel)}</span>
                        </div>
                        <a href="#/decisions/${esc(d.id)}" class="list-row-title">${esc(d.title)}</a>
                        <p class="list-row-sub">${esc(d.rationale)}</p>
                      </div>
                      <div class="list-row-actions">
                        <a href="#/decisions/${esc(d.id)}" class="btn btn-sm">Inspect evidence</a>
                        ${
                          d.status === "Deferred"
                            ? `<button type="button" class="btn btn-sm btn-subtle" data-reopen-dec="${esc(d.id)}">Reopen</button>`
                            : `<button type="button" class="btn btn-sm btn-subtle" data-defer-dec="${esc(d.id)}">Defer</button>`
                        }
                      </div>
                    </li>`)
                  .join("")}
              </ul>`
            : `<p class="helper-text">No decision proposals match this filter.</p>`
        }
      </section>

      <section class="panel-section" aria-labelledby="dec-new-heading">
        <div class="section-head">
          <h2 id="dec-new-heading">Add a decision proposal</h2>
          ${dp.title.trim() || dp.rationale.trim() ? `<span class="draft-badge">Draft saved</span>` : ""}
        </div>
        <form id="new-decision-form">
          <div class="settings-grid">
            <div class="field">
              <label for="dec-new-title">Proposal summary (required)</label>
              <input type="text" id="dec-new-title" value="${esc(dp.title)}" required placeholder="e.g. Run 40% pruning follow-up on Heather">
            </div>
            <div class="field">
              <label for="dec-new-choice">Direction</label>
              <select id="dec-new-choice">
                ${[
                  ["investigate_further", "Investigate further"],
                  ["extend_existing", "Extend existing"],
                  ["create", "Create project"],
                  ["defer", "Defer"],
                  ["abandon", "Close / abandon"],
                ]
                  .map(([v, l]) => `<option value="${v}" ${dp.choice === v ? "selected" : ""}>${l}</option>`)
                  .join("")}
              </select>
            </div>
            <div class="field">
              <label for="dec-new-project">Related project</label>
              <select id="dec-new-project">
                <option value="">None</option>
                ${scoped.projects.map((p) => `<option value="${esc(p.id)}" ${dp.projectId === p.id ? "selected" : ""}>${esc(p.code)} · ${esc(p.title)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="field" style="margin-top:0.75rem;">
            <label for="dec-new-rationale">Evidence &amp; rationale (required)</label>
            <textarea id="dec-new-rationale" rows="2" required placeholder="Note what results or disagreements support this proposal…">${esc(dp.rationale)}</textarea>
          </div>
          <div class="inline-actions" style="margin-top:0.85rem;">
            <button type="submit" class="btn btn-primary">Record proposal (demo)</button>
          </div>
        </form>
      </section>
    `;

    document.getElementById("dec-filter-status").addEventListener("change", (ev) => {
      state.filters.decisions.status = ev.target.value;
      persist();
      renderDecisions(scoped, null);
    });

    viewRoot.querySelectorAll("[data-defer-dec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!ensureCanWrite("public_safe")) return;
        const d = state.data.decisions.find((x) => x.id === btn.getAttribute("data-defer-dec"));
        if (d) {
          d.status = "Deferred";
          d.revisitAt = "2027-01-31";
          persist();
          renderCurrentRoute();
          announce("Deferred proposal " + d.code + ".");
        }
      });
    });

    viewRoot.querySelectorAll("[data-reopen-dec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!ensureCanWrite("public_safe")) return;
        const d = state.data.decisions.find((x) => x.id === btn.getAttribute("data-reopen-dec"));
        if (d) {
          d.status = "Pending proposal";
          persist();
          renderCurrentRoute();
          announce("Reopened proposal " + d.code + " to pending queue.");
        }
      });
    });

    const tEl = document.getElementById("dec-new-title");
    const cEl = document.getElementById("dec-new-choice");
    const pEl = document.getElementById("dec-new-project");
    const rEl = document.getElementById("dec-new-rationale");
    const syncDp = () => {
      state.drafts.decisionProposal = {
        title: tEl.value,
        choice: cEl.value,
        projectId: pEl.value,
        rationale: rEl.value,
        deferTags: "",
      };
      persist();
    };
    [tEl, cEl, pEl, rEl].forEach((el) => el.addEventListener("input", syncDp));

    document.getElementById("new-decision-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      if (!ensureCanWrite("public_safe")) return;
      const title = tEl.value.trim();
      const rationale = rEl.value.trim();
      if (!title || !rationale) {
        announceError("Please provide both a summary and rationale.");
        return;
      }
      const labelMap = {
        investigate_further: "Investigate further",
        extend_existing: "Extend existing",
        create: "Create project",
        defer: "Defer",
        abandon: "Close / abandon",
      };
      state.idCounter += 1;
      state.data.decisions.unshift({
        id: "dec-" + state.idCounter,
        code: "DEC-" + state.idCounter,
        title,
        choice: labelMap[cEl.value] || "Investigate further",
        status: cEl.value === "defer" ? "Deferred" : "Pending proposal",
        projectId: pEl.value || null,
        notebookId: null,
        classification: "public_safe",
        rationale,
        evidenceSummary: "Entered directly in Decisions queue (demo).",
        recordedAtLabel: "Just now",
        revisitAt: cEl.value === "defer" ? "2027-01-31" : null,
        tags: [],
        provenance: {
          revisionUid: "dec_rev_demo_" + state.idCounter,
          proposalState: "proposal (awaiting private owner approval)",
          authorityConferred: "None (0)",
        },
      });
      state.drafts.decisionProposal = { title: "", choice: "investigate_further", projectId: "prj-104", rationale: "", deferTags: "" };
      persist();
      renderCurrentRoute();
      announce("Recorded decision proposal DEC-" + state.idCounter + " (proposal only).");
    });
  }

  function renderDecisionDetail(scoped, decisionId) {
    const d = scoped.decisions.find((x) => x.id === decisionId);
    if (!d) {
      renderNotFound("Decision not available", "This proposal does not exist or is restricted in your current viewing scope.", "#/decisions", "Back to Decisions");
      return;
    }
    const prj = d.projectId ? projectById(scoped, d.projectId) : null;
    const nb = d.notebookId ? scoped.notebooks.find((n) => n.id === d.notebookId) : null;

    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <a href="#/decisions" class="back-link">← Back to Decisions</a>
          <div class="tag-row">
            <span class="ref-code">${esc(d.code)}</span>
            ${statusTag(d.status, d.status === "Pending proposal" ? "warn" : "neutral")}
            ${statusTag(d.choice, "info")}
            ${d.classification === "restricted" ? statusTag("Restricted", "restricted") : ""}
          </div>
          <h1>${esc(d.title)}</h1>
          <p class="page-subtitle">Recorded ${esc(d.recordedAtLabel)}${prj ? ` · Project: <a href="#/projects/${esc(prj.id)}">${esc(prj.title)}</a>` : ""}${nb ? ` · Notebook: <a href="#/research/${esc(nb.id)}">${esc(nb.title)}</a>` : ""}</p>
        </div>
      </div>

      <section class="panel-section">
        <h2>Rationale &amp; supporting evidence</h2>
        <p>${esc(d.rationale)}</p>
        <dl class="kv-list">
          <div><dt>Evidence linked</dt><dd>${esc(d.evidenceSummary)}</dd></div>
          <div><dt>Revisit target</dt><dd class="num">${esc(d.revisitAt || "Not scheduled")}</dd></div>
        </dl>

        <div class="inline-actions" style="margin-top:1rem;">
          ${
            d.status === "Deferred"
              ? `<button type="button" class="btn btn-primary" id="dec-detail-reopen">Reopen proposal (demo)</button>`
              : `<button type="button" class="btn btn-subtle" id="dec-detail-defer">Defer proposal (demo)</button>`
          }
        </div>

        <div class="unavailable-box">
          <button type="button" class="btn btn-sm" disabled>Approve &amp; execute (unavailable)</button>
          <p class="unavailable-note">Approving decisions, creating repositories, or dispatching jobs requires the private owner console. This view records proposals only.</p>
        </div>

        <details class="disclosure">
          <summary>Proposal provenance &amp; authority boundary</summary>
          <div class="disclosure-body">
            <dl class="kv-list">
              <div><dt>Revision ID</dt><dd><code>${esc(d.provenance.revisionUid)}</code></dd></div>
              <div><dt>Proposal state</dt><dd>${esc(d.provenance.proposalState)}</dd></div>
              <div><dt>Execution authority conferred</dt><dd>${esc(d.provenance.authorityConferred)}</dd></div>
            </dl>
          </div>
        </details>
      </section>
    `;

    const realDec = state.data.decisions.find((x) => x.id === d.id);
    const deferBtn = document.getElementById("dec-detail-defer");
    if (deferBtn) {
      deferBtn.addEventListener("click", () => {
        if (!ensureCanWrite(d.classification)) return;
        realDec.status = "Deferred";
        realDec.revisitAt = "2027-01-31";
        persist();
        renderCurrentRoute();
        announce("Deferred proposal " + d.code + ".");
      });
    }
    const reopenBtn = document.getElementById("dec-detail-reopen");
    if (reopenBtn) {
      reopenBtn.addEventListener("click", () => {
        if (!ensureCanWrite(d.classification)) return;
        realDec.status = "Pending proposal";
        persist();
        renderCurrentRoute();
        announce("Reopened proposal " + d.code + ".");
      });
    }
  }

  function renderNotFound(title, message, backHref, backLabel) {
    viewRoot.innerHTML = `
      <div class="page-head">
        <div class="page-title-group">
          <a href="${esc(backHref)}" class="back-link">← ${esc(backLabel)}</a>
          <h1>${esc(title)}</h1>
        </div>
      </div>
      <div class="empty-state">
        <p class="helper-text">${esc(message)}</p>
        <a href="${esc(backHref)}" class="btn btn-primary">${esc(backLabel)}</a>
      </div>
    `;
  }

  function renderCurrentRoute() {
    const route = parseRoute();
    const scoped = getScopedData(state);
    updateActiveNav(route.section);
    updateNavCounts(scoped);

    if (route.section === "home") renderHome(scoped);
    else if (route.section === "projects") {
      if (route.sub) renderProjectDetail(scoped, route.sub);
      else renderProjectsList(scoped);
    } else if (route.section === "ideas") renderIdeas(scoped);
    else if (route.section === "research") renderResearch(scoped, route.sub);
    else if (route.section === "operations") renderOperations(scoped, route.sub, route.subId);
    else if (route.section === "machines") renderMachines(scoped, route.sub);
    else if (route.section === "decisions") renderDecisions(scoped, route.sub);
  }

  /* ===================== DIALOGS & DRAWER ===================== */

  function openModal(dialogId, triggerEl) {
    lastTriggerEl = triggerEl || document.activeElement;
    const dlg = document.getElementById(dialogId);
    if (!dlg) return;
    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.setAttribute("open", "");
    }
  }

  function closeModal(dialogId) {
    const dlg = document.getElementById(dialogId);
    if (!dlg) return;
    if (typeof dlg.close === "function" && dlg.open) {
      dlg.close();
    } else {
      dlg.removeAttribute("open");
    }
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      lastTriggerEl.focus();
      lastTriggerEl = null;
    }
  }

  function openIdeaDialog(triggerEl) {
    const d = state.drafts.idea;
    document.getElementById("quick-idea-sentence").value = d.sentence;
    document.getElementById("quick-idea-title").value = d.title;
    document.getElementById("quick-idea-tags").value = d.tags;
    document.getElementById("quick-idea-visibility").value = d.classification;
    openModal("idea-dialog", triggerEl);
    document.getElementById("quick-idea-sentence").focus();
  }

  function openExportDialog(notebookId, format, triggerEl) {
    const bundle = exportNotebook(state, notebookId, format);
    if (!bundle) {
      announceError("Unable to export this notebook in your current viewing scope.");
      return;
    }
    lastExportBundle = bundle;
    document.getElementById("export-dialog-title").textContent = "Scoped " + format.toUpperCase() + " export";
    document.getElementById("export-dialog-meta").textContent =
      "Generated for " + scopeMeta(state.prefs.scope).label + " · File: " + bundle.filename + " · Restricted items excluded outside Owner scope.";
    document.getElementById("export-dialog-pre").textContent = bundle.content;
    openModal("export-dialog", triggerEl);
  }

  function openMobileDrawer() {
    lastTriggerEl = document.activeElement;
    drawerBackdrop.hidden = false;
    mobileDrawer.hidden = false;
    mobileMenuBtn.setAttribute("aria-expanded", "true");
    document.getElementById("drawer-close-btn").focus();
  }

  function closeMobileDrawer() {
    drawerBackdrop.hidden = true;
    mobileDrawer.hidden = true;
    mobileMenuBtn.setAttribute("aria-expanded", "false");
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      lastTriggerEl.focus();
      lastTriggerEl = null;
    }
  }

  /* ===================== GLOBAL SEARCH ===================== */

  function renderSearchPopover(query) {
    const q = (query || "").trim();
    if (!q) {
      searchPopover.hidden = true;
      searchPopover.innerHTML = "";
      searchInput.setAttribute("aria-expanded", "false");
      return;
    }
    const hits = searchScoped(state, q);
    searchInput.setAttribute("aria-expanded", "true");
    searchPopover.hidden = false;

    if (!hits.length) {
      searchPopover.innerHTML = `<div class="search-meta">0 matches in ${esc(scopeMeta(state.prefs.scope).shortLabel)} scope for "${esc(q)}"</div>`;
      return;
    }
    searchPopover.innerHTML = `
      <div class="search-meta num">${esc(hits.length)} match${hits.length === 1 ? "" : "es"} in ${esc(scopeMeta(state.prefs.scope).shortLabel)} scope</div>
      ${hits
        .slice(0, 12)
        .map((h) => `
          <a href="${esc(h.href)}" class="search-hit">
            <div class="search-hit-head">
              <strong>${esc(h.title)}</strong>
              <span class="search-hit-kind">${esc(h.kind)}</span>
            </div>
            <span class="search-hit-sub">${esc(h.subtitle)}</span>
          </a>`)
        .join("")}
    `;
    searchPopover.querySelectorAll(".search-hit").forEach((a) => {
      a.addEventListener("click", () => {
        searchPopover.hidden = true;
        searchInput.setAttribute("aria-expanded", "false");
      });
    });
  }

  /* ===================== WIRING ===================== */

  // Palette controls (all stay in sync)
  document.querySelectorAll("[data-palette-control]").forEach((sel) => {
    sel.addEventListener("change", () => {
      state.prefs.palette = sel.value;
      persist();
      applyPreferences();
      announce("Colour palette set to " + sel.value + ".");
    });
  });

  // React smoothly if OS light/dark preference changes while on System
  if (global.matchMedia) {
    const mq = global.matchMedia("(prefers-color-scheme: dark)");
    if (mq.addEventListener) {
      mq.addEventListener("change", () => {
        if (state.prefs.palette === "system") {
          announce("System palette updated to match OS appearance.");
        }
      });
    }
  }

  // Settings controls
  document.getElementById("settings-text-scale").addEventListener("change", (ev) => {
    state.prefs.textScale = ev.target.value;
    persist();
    applyPreferences();
    announce("Text size set to " + ev.target.value + "%.");
  });

  document.getElementById("settings-density").addEventListener("change", (ev) => {
    state.prefs.density = ev.target.value;
    persist();
    applyPreferences();
    announce("Layout spacing set to " + ev.target.value + ".");
  });

  document.getElementById("settings-shortcuts").addEventListener("change", (ev) => {
    state.prefs.shortcutsEnabled = ev.target.checked;
    persist();
    announce(ev.target.checked ? "Keyboard shortcuts enabled." : "Keyboard shortcuts disabled.");
  });

  document.getElementById("settings-scope").addEventListener("change", (ev) => {
    state.prefs.scope = ev.target.value;
    persist();
    applyPreferences();
    renderCurrentRoute();
    if (searchInput.value.trim()) renderSearchPopover(searchInput.value);
    announce("Viewing scope changed to " + scopeMeta(ev.target.value).label + ".");
  });

  document.getElementById("settings-sim-mode").addEventListener("change", (ev) => {
    state.prefs.simMode = ev.target.value;
    persist();
    applyPreferences();
    renderCurrentRoute();
    announce("Workspace condition set to " + ev.target.value + ".");
  });

  // Dialog openers & closers
  document.getElementById("new-idea-btn").addEventListener("click", (e) => openIdeaDialog(e.currentTarget));
  document.getElementById("topbar-settings-btn").addEventListener("click", (e) => openModal("settings-dialog", e.currentTarget));
  document.getElementById("sidebar-settings-btn").addEventListener("click", (e) => openModal("settings-dialog", e.currentTarget));
  document.getElementById("drawer-settings-btn").addEventListener("click", () => {
    closeMobileDrawer();
    openModal("settings-dialog", mobileMenuBtn);
  });
  document.getElementById("open-reset-btn").addEventListener("click", (e) => {
    closeModal("settings-dialog");
    openModal("reset-dialog", e.currentTarget);
  });

  document.querySelectorAll("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.getAttribute("data-close-dialog")));
  });

  document.querySelectorAll("dialog.modal").forEach((dlg) => {
    dlg.addEventListener("cancel", (ev) => {
      ev.preventDefault();
      closeModal(dlg.id);
    });
  });

  // Quick idea modal draft sync & submit
  const qSentence = document.getElementById("quick-idea-sentence");
  const qTitle = document.getElementById("quick-idea-title");
  const qTags = document.getElementById("quick-idea-tags");
  const qVis = document.getElementById("quick-idea-visibility");
  const syncQuickDraft = () => {
    state.drafts.idea = {
      sentence: qSentence.value,
      title: qTitle.value,
      tags: qTags.value,
      classification: qVis.value,
    };
    persist();
  };
  [qSentence, qTitle, qTags, qVis].forEach((el) => el.addEventListener("input", syncQuickDraft));

  document.getElementById("quick-idea-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    if (submitIdeaFromDraft(state.drafts.idea)) {
      closeModal("idea-dialog");
    }
  });

  // Export actions
  document.getElementById("export-copy-btn").addEventListener("click", async () => {
    if (!lastExportBundle) return;
    try {
      await navigator.clipboard.writeText(lastExportBundle.content);
      announce("Copied scoped export to clipboard.");
    } catch (_err) {
      announce("Clipboard unavailable in this browser context — select text inside the preview box.");
    }
  });

  document.getElementById("export-download-btn").addEventListener("click", () => {
    if (!lastExportBundle) return;
    const blob = new Blob([lastExportBundle.content], { type: lastExportBundle.mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = lastExportBundle.filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    announce("Downloaded " + lastExportBundle.filename + ".");
  });

  // Reset confirmation
  document.getElementById("confirm-reset-btn").addEventListener("click", () => {
    const keep = document.getElementById("reset-keep-prefs").checked;
    const preserved = keep
      ? {
          palette: state.prefs.palette,
          textScale: state.prefs.textScale,
          density: state.prefs.density,
          shortcutsEnabled: state.prefs.shortcutsEnabled,
        }
      : null;
    state = createFreshState(preserved);
    persist();
    applyPreferences();
    closeModal("reset-dialog");
    renderCurrentRoute();
    announce("Demo data reset to initial sample fixtures.");
  });

  // Mobile drawer
  mobileMenuBtn.addEventListener("click", openMobileDrawer);
  document.getElementById("drawer-close-btn").addEventListener("click", closeMobileDrawer);
  drawerBackdrop.addEventListener("click", closeMobileDrawer);
  document.querySelectorAll("#drawer-nav .nav-item").forEach((a) => {
    a.addEventListener("click", closeMobileDrawer);
  });

  // Global search wiring
  searchInput.addEventListener("input", () => renderSearchPopover(searchInput.value));
  searchInput.addEventListener("focus", () => {
    if (searchInput.value.trim()) renderSearchPopover(searchInput.value);
  });
  searchInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      searchPopover.hidden = true;
      searchInput.setAttribute("aria-expanded", "false");
    } else if (ev.key === "ArrowDown" && !searchPopover.hidden) {
      const first = searchPopover.querySelector(".search-hit");
      if (first) {
        ev.preventDefault();
        first.focus();
      }
    }
  });
  document.addEventListener("click", (ev) => {
    if (!ev.target.closest(".search-wrap")) {
      searchPopover.hidden = true;
      searchInput.setAttribute("aria-expanded", "false");
    }
  });

  // Keyboard shortcuts (disableable in Settings) & Escape for drawer
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !mobileDrawer.hidden) {
      ev.preventDefault();
      closeMobileDrawer();
      return;
    }
    if (!state.prefs.shortcutsEnabled) return;
    if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
    const tag = (ev.target && ev.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || ev.target.isContentEditable) return;
    if (document.querySelector("dialog[open]")) return;

    if (pendingGoShortcut) {
      pendingGoShortcut = false;
      clearTimeout(goShortcutTimer);
      const map = { h: "#/home", p: "#/projects", i: "#/ideas", r: "#/research", o: "#/operations", m: "#/machines", d: "#/decisions" };
      const dest = map[ev.key.toLowerCase()];
      if (dest) {
        ev.preventDefault();
        navigate(dest);
      }
      return;
    }

    if (ev.key === "/") {
      ev.preventDefault();
      searchInput.focus();
    } else if (ev.key.toLowerCase() === "n") {
      ev.preventDefault();
      openIdeaDialog(document.getElementById("new-idea-btn"));
    } else if (ev.key.toLowerCase() === "g") {
      pendingGoShortcut = true;
      goShortcutTimer = setTimeout(() => {
        pendingGoShortcut = false;
      }, 900);
    }
  });

  // Hash navigation + scroll & focus management
  global.addEventListener("hashchange", () => {
    clearBanners();
    searchPopover.hidden = true;
    searchInput.setAttribute("aria-expanded", "false");
    renderCurrentRoute();
    const main = document.getElementById("main-content");
    if (main) main.focus({ preventScroll: false });
    global.scrollTo(0, 0);
  });

  // Boot
  applyPreferences();
  if (!global.location.hash) {
    global.location.replace("#/home");
  }
  renderCurrentRoute();
})(window);
