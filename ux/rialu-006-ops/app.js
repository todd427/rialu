/* Rialú Wave 11 Operational Workspace UI Client (ops-preview/0.1)
 * Talks strictly to the local disposable preview JSON seam.
 * Zero production routes, zero browser-side security boundary, zero raw secrets.
 */

(() => {
  "use strict";

  const STORAGE_KEYS = {
    palette: "rialu-ops-palette",
    textScale: "rialu-ops-text-scale",
    density: "rialu-ops-density",
    ideaDraftPrefix: "rialu-ops-idea-draft:",
  };

  const state = {
    mode: "projects", // projects | sessions | machines
    projectsTab: "attention", // attention | all | running | index | decisions | research
    sessionsTab: "sessions", // sessions | p04a
    programme: "all",
    projectFilter: "all",
    search: "",
    allProjectsPageLimit: 25,
    openedGroups: new Set(["prj-rialu", "prj-aire", "prj-asm-core", "prj-mini-aire", "prj-vespera-restricted"]),
    activeScope: "owner_preview",
    recProfile: "standard_coding",
    portfolio: null,
    sessionsData: null,
    workersData: null,
    decisionsData: null,
    ideasData: null,
    researchData: null,
    p04aData: null,
    incomingData: null,
    lastFocus: null,
    drawerOpen: false,
    reqSeq: 1,
    activeWorkDraft: null,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  function esc(val) {
    return String(val ?? "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[ch]));
  }

  function nextReqUid(prefix) {
    state.reqSeq += 1;
    return `${prefix}-${Date.now()}-${state.reqSeq}`;
  }

  function announce(msg) {
    const region = $("#live-region");
    if (!region) return;
    region.textContent = "";
    window.setTimeout(() => {
      region.textContent = msg;
    }, 20);
  }

  async function apiGet(path) {
    const res = await fetch(path, { headers: { Accept: "application/json" } });
    const data = await res.json();
    return { ok: res.ok, status: res.status, data };
  }

  async function apiPost(path, payload) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    return { ok: res.ok, status: res.status, data };
  }

  // --- Preferences (Palette, Text Scale, Density) ---
  function initPreferences() {
    const palSelect = $("#palette-select");
    let savedPalette = "system";
    let savedScale = "100";
    let savedDensity = "comfortable";
    try {
      savedPalette = localStorage.getItem(STORAGE_KEYS.palette) || "system";
      savedScale = localStorage.getItem(STORAGE_KEYS.textScale) || "100";
      savedDensity = localStorage.getItem(STORAGE_KEYS.density) || "comfortable";
    } catch {
      // ignore storage failure
    }
    applyPalette(savedPalette, false);
    applyTextScale(savedScale, false);
    applyDensity(savedDensity, false);
    if (palSelect) {
      palSelect.value = savedPalette;
      palSelect.addEventListener("change", () => applyPalette(palSelect.value, true));
    }
  }

  function applyPalette(value, persist = true) {
    const valid = ["system", "light", "dark", "paper", "contrast"].includes(value) ? value : "system";
    document.documentElement.setAttribute("data-palette", valid);
    const sel = $("#palette-select");
    if (sel && sel.value !== valid) sel.value = valid;
    if (persist) {
      try { localStorage.setItem(STORAGE_KEYS.palette, valid); } catch {}
      announce(`Palette set to ${valid}`);
    }
  }

  function applyTextScale(value, persist = true) {
    const valid = ["100", "125", "150", "200"].includes(String(value)) ? String(value) : "100";
    document.documentElement.setAttribute("data-text-scale", valid);
    if (persist) {
      try { localStorage.setItem(STORAGE_KEYS.textScale, valid); } catch {}
      announce(`Text size set to ${valid}%`);
    }
  }

  function applyDensity(value, persist = true) {
    const valid = ["comfortable", "compact"].includes(value) ? value : "comfortable";
    document.documentElement.setAttribute("data-density", valid);
    if (persist) {
      try { localStorage.setItem(STORAGE_KEYS.density, valid); } catch {}
      announce(`Density set to ${valid}`);
    }
  }

  // --- Worker helpers ---
  function workerByUid(uid) {
    if (!uid || !state.workersData) return null;
    return state.workersData.workers.find((w) => w.worker_uid === uid || w.slug === uid) || null;
  }

  function formatWorker(uid) {
    const w = workerByUid(uid);
    if (!w) return "Unknown";
    return `${w.icon} ${w.name}`;
  }

  function formatCoder(coderId) {
    const coders = state.workersData?.coders || state.sessionsData?.coders || {};
    if (coderId === "auto") return "Auto — recommend";
    if (coderId === "unknown") return "Unknown";
    return coders[coderId]?.label || coderId || "Unknown";
  }

  function authLabel(authStatus) {
    const map = {
      verified_demo: "Demo verified",
      unverified: "Not verified",
      expired: "Expired — user action required",
      held_user_action: "Held — awaiting user sign-in",
    };
    return map[authStatus] || "Unknown";
  }

  function sessionStateBadge(st) {
    const map = {
      demo_running: ["●", "Demo running", "tone-ok"],
      waiting_instruction: ["⏸", "Waiting for instruction", "tone-info"],
      paused: ["⏸", "Paused at checkpoint", "tone-warn"],
      ready_demo: ["▸", "Ready to launch (demo)", "tone-info"],
      auth_required: ["!", "Sign-in required (held)", "tone-warn"],
      cancelled: ["×", "Cancelled", "tone-muted"],
      completed: ["✓", "Completed (demo)", "tone-ok"],
      held: ["◆", "Held", "tone-held"],
    };
    const [icon, text, cls] = map[st] || ["?", st || "Unknown", "tone-muted"];
    return `<span class="status-pill ${cls}"><span aria-hidden="true">${icon}</span> ${esc(text)}</span>`;
  }

  function briefStatusBadge(b) {
    const cls = b.verdict?.classification;
    if (b.review_state === "resolved_demo") {
      return `<span class="status-pill tone-ok"><span aria-hidden="true">✓</span> ${esc(b.owner_disposition || "Reviewed (demo)")}</span>`;
    }
    if (cls === "failed_withheld" || cls === "blocked") {
      return `<span class="status-pill tone-err"><span aria-hidden="true">!</span> ${esc(b.verdict.label)}</span>`;
    }
    if (cls === "unverified") {
      return `<span class="status-pill tone-warn"><span aria-hidden="true">⚠</span> ${esc(b.verdict.label)}</span>`;
    }
    if (b.source_state === "reported_running") {
      return `<span class="status-pill tone-info"><span aria-hidden="true">●</span> Reported running</span>`;
    }
    if (b.review_state === "needs_action") {
      return `<span class="status-pill tone-warn"><span aria-hidden="true">●</span> ${esc(b.verdict?.label || "Needs action")}</span>`;
    }
    return `<span class="status-pill tone-muted"><span aria-hidden="true">○</span> ${esc(b.verdict?.label || b.source_state)}</span>`;
  }

  // --- Data loading ---
  async function loadAllData() {
    const qs = new URLSearchParams({
      programme: state.programme,
      project: state.projectFilter,
      q: state.search,
    });
    const [port, sess, wrk, dec, ideas, res, p04a, inc] = await Promise.all([
      apiGet(`/portfolio?${qs.toString()}`),
      apiGet("/sessions"),
      apiGet(`/workers?profile=${encodeURIComponent(state.recProfile)}`),
      apiGet("/decisions"),
      apiGet("/ideas"),
      apiGet("/research"),
      apiGet("/operations/alerts"),
      apiGet("/incoming"),
    ]);
    state.portfolio = port.data;
    state.sessionsData = sess.data;
    state.workersData = wrk.data;
    state.decisionsData = dec.data;
    state.ideasData = ideas.data;
    state.researchData = res.data;
    state.p04aData = p04a.data;
    state.incomingData = inc.data;
    state.activeScope = port.data.scope;

    $("#incoming-count").textContent = String(inc.data.handoffs.length);
    $("#footer-scope").textContent = `Scope: ${port.data.scope_meta.label} · ${port.data.version}`;
  }

  async function refreshAndRender() {
    await loadAllData();
    render();
  }

  // --- Drawer management with focus restoration ---
  function openDrawer(html, titleText = "") {
    if (!state.drawerOpen) {
      state.lastFocus = document.activeElement;
    }
    const overlay = $("#drawer-overlay");
    const drawer = $("#drawer");
    drawer.innerHTML = html;
    overlay.hidden = false;
    state.drawerOpen = true;
    const closeBtn = $("#drawer-close", drawer);
    if (closeBtn) {
      closeBtn.addEventListener("click", closeDrawer);
      closeBtn.focus();
    } else {
      drawer.focus();
    }
    if (titleText) announce(`Opened ${titleText}`);
  }

  function closeDrawer() {
    if (!state.drawerOpen) return;
    $("#drawer-overlay").hidden = true;
    state.drawerOpen = false;
    const target = state.lastFocus;
    state.lastFocus = null;
    if (target && typeof target.focus === "function" && document.contains(target)) {
      target.focus();
    } else {
      $("#main-content").focus();
    }
    announce("Closed panel");
  }

  // --- Render dispatcher ---
  function render() {
    $$(".nav-btn").forEach((btn) => {
      const isActive = btn.dataset.nav === state.mode;
      btn.classList.toggle("active", isActive);
      if (isActive) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    if (state.mode === "projects") renderProjectsView();
    else if (state.mode === "sessions") renderSessionsView();
    else renderMachinesView();
  }

  // --- Projects View ---
  function renderProjectsView() {
    const port = state.portfolio;
    const dec = state.decisionsData;
    const ideas = state.ideasData;
    const research = state.researchData;
    const root = $("#view-root");

    const projects = port.projects || [];
    const allOptions = (port.all_project_options || []).filter(
      (p) => state.programme === "all" || p.programme_slug === state.programme
    );

    const attentionProjects = projects.filter((p) =>
      p.briefs.some((b) => !b.archive && b.review_state === "needs_action")
    );
    const runningProjects = projects.filter((p) =>
      p.briefs.some((b) => !b.archive && b.source_state === "reported_running")
    );
    const archivedBriefs = projects.flatMap((p) =>
      p.briefs.filter((b) => b.archive).map((b) => ({ project: p, brief: b }))
    );

    const tabItems = [
      ["attention", "Needs action", port.filtered_attention_count],
      ["all", "All projects", port.filtered_project_count],
      ["running", "Reported running", runningProjects.reduce((acc, p) => acc + p.briefs.filter((b) => !b.archive && b.source_state === "reported_running").length, 0)],
      ["index", "Brief index", archivedBriefs.length],
      ["decisions", "Decisions", dec.total_events],
      ["research", "Ideas & Research", ideas.ideas.length + research.notebooks.length],
    ];

    const cov = port.coverage;
    let bodyHtml = "";

    if (state.projectsTab === "decisions") {
      bodyHtml = renderDecisionsTabHtml();
    } else if (state.projectsTab === "research") {
      bodyHtml = renderIdeasResearchTabHtml();
    } else if (state.projectsTab === "index") {
      bodyHtml = `
        <div class="section-label">
          <span>Historical brief index · ${archivedBriefs.length} archived document(s) · not active runs</span>
          <span>Immutable provenance retained</span>
        </div>
        <div class="grid-hdr" aria-hidden="true">
          <div>Project / brief</div><div>Work &amp; evidence</div><div>Execution host</div><div>Status</div>
        </div>
        ${archivedBriefs.length
          ? archivedBriefs.map(({ project, brief }) => renderBriefRowHtml(project, brief)).join("")
          : '<div class="empty-box">No archived briefs in current filter.</div>'}
      `;
    } else {
      let chosen = state.projectsTab === "attention"
        ? attentionProjects
        : state.projectsTab === "running"
        ? runningProjects
        : [...projects].sort((a, b) => {
            const aAtt = a.briefs.some((x) => !x.archive && x.review_state === "needs_action") ? 1 : 0;
            const bAtt = b.briefs.some((x) => !x.archive && x.review_state === "needs_action") ? 1 : 0;
            if (bAtt !== aAtt) return bAtt - aAtt;
            const aHas = a.briefs.length ? 1 : 0;
            const bHas = b.briefs.length ? 1 : 0;
            if (bHas !== aHas) return bHas - aHas;
            return a.name.localeCompare(b.name);
          });

      const totalChosen = chosen.length;
      const truncated = state.projectsTab === "all" && totalChosen > state.allProjectsPageLimit;
      if (truncated) {
        chosen = chosen.slice(0, state.allProjectsPageLimit);
      }

      const groupsHtml = chosen.map((p) => {
        const visibleBriefs = p.briefs.filter((b) => {
          if (b.archive) return false;
          if (state.projectsTab === "attention") return b.review_state === "needs_action";
          if (state.projectsTab === "running") return b.source_state === "reported_running";
          return true;
        });
        return renderProjectGroupHtml(p, visibleBriefs);
      }).join("");

      bodyHtml = `
        <div class="grid-hdr" aria-hidden="true">
          <div>Project / brief</div>
          <div>Work &amp; evidence</div>
          <div>Execution host</div>
          <div>Status / action</div>
        </div>
        ${groupsHtml || '<div class="empty-box">No matching items in this view. Try switching to All projects or clearing filters.</div>'}
        ${truncated ? `
          <div class="panel-footer">
            <span>Showing ${chosen.length} of ${totalChosen} scoped projects (unscanned projects marked unknown, never fake inactive).</span>
            <div class="action-row-inline" style="margin:0;">
              <button type="button" class="btn btn-secondary" id="load-more-projects">Show 50 more</button>
              <button type="button" class="btn btn-secondary" id="load-all-projects">Show all ${totalChosen}</button>
            </div>
          </div>
        ` : ""}
      `;
    }

    root.innerHTML = `
      <div class="page-heading">
        <div>
          <h1>Projects</h1>
          <p class="page-subtitle">
            <strong>${port.attention_count}</strong> unresolved brief action${port.attention_count === 1 ? "" : "s"}
            · ${port.project_count} scoped projects
            · <span title="Primary deployment target is tracked separately from per-run execution host">Deployment &amp; execution separate</span>
          </p>
        </div>
        <div class="scope-controls">
          <label class="sr-only" for="programme-filter">Programme</label>
          <select id="programme-filter" class="scope-select" aria-label="Programme">
            <option value="all"${state.programme === "all" ? " selected" : ""}>All programmes</option>
            ${port.programmes.map((pr) => `<option value="${esc(pr.slug)}"${state.programme === pr.slug ? " selected" : ""}>${esc(pr.name)}</option>`).join("")}
          </select>

          <label class="sr-only" for="project-filter">Project</label>
          <select id="project-filter" class="scope-select" aria-label="Project">
            <option value="all"${state.projectFilter === "all" ? " selected" : ""}>All projects (${allOptions.length})</option>
            ${allOptions.map((p) => `<option value="${esc(p.project_uid)}"${state.projectFilter === p.project_uid ? " selected" : ""}>${esc(p.name)}</option>`).join("")}
          </select>
        </div>
      </div>

      <div class="coverage-bar" role="region" aria-label="Data coverage and freshness">
        <span>
          <strong>Data coverage:</strong> ${cov.verified_projects} verified · ${cov.stale_projects} stale · ${cov.unscanned_projects} unscanned in window
          (incomplete scan — unknown status is not assumed inactive).
        </span>
        <span><strong>Preview contract:</strong> ${esc(port.version)} · synthetic fixtures</span>
      </div>

      <section class="panel" aria-label="Projects workspace">
        <div class="tabs" role="tablist" aria-label="Project views">
          ${tabItems.map(([id, label, count]) => `
            <button
              type="button"
              role="tab"
              aria-selected="${state.projectsTab === id ? "true" : "false"}"
              class="tab-btn${state.projectsTab === id ? " on" : ""}"
              data-projects-tab="${id}"
            >
              ${esc(label)} <span class="badge-count">${count}</span>
            </button>
          `).join("")}
        </div>
        ${bodyHtml}
        <div class="panel-footer">
          <span>Counts reflect scoped brief actions (${port.attention_count}), not project totals (${port.project_count}).</span>
          <span>Simulated decisions only · original scientific verdicts immutable</span>
        </div>
      </section>
    `;

    // Bind events
    $("#programme-filter", root).addEventListener("change", async (e) => {
      state.programme = e.target.value;
      state.projectFilter = "all";
      if (state.programme !== "all" && state.projectsTab === "attention") {
        // Stay on attention if items exist, otherwise show all
      }
      await refreshAndRender();
      announce(`Filtered to programme ${state.programme}`);
    });

    $("#project-filter", root).addEventListener("change", async (e) => {
      state.projectFilter = e.target.value;
      if (state.projectFilter !== "all") {
        state.openedGroups.add(state.projectFilter);
        state.projectsTab = "all";
      }
      await refreshAndRender();
      announce("Updated project filter");
    });

    $$("[data-projects-tab]", root).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.projectsTab = btn.dataset.projectsTab;
        render();
        announce(`Switched to ${btn.textContent.trim()}`);
      });
    });

    $$("details.project-group", root).forEach((det) => {
      det.addEventListener("toggle", () => {
        const uid = det.dataset.projectUid;
        if (det.open) state.openedGroups.add(uid);
        else state.openedGroups.delete(uid);
      });
    });

    $$("[data-open-decision]", root).forEach((btn) => {
      btn.addEventListener("click", () => openDecisionDrawer(btn.dataset.openDecision));
    });
    $$("[data-open-brief]", root).forEach((btn) => {
      btn.addEventListener("click", () => openBriefDrawer(btn.dataset.openBrief));
    });
    $$("[data-open-project]", root).forEach((btn) => {
      btn.addEventListener("click", () => openProjectDrawer(btn.dataset.openProject));
    });

    const loadMore = $("#load-more-projects", root);
    if (loadMore) {
      loadMore.addEventListener("click", () => {
        state.allProjectsPageLimit += 50;
        render();
      });
    }
    const loadAll = $("#load-all-projects", root);
    if (loadAll) {
      loadAll.addEventListener("click", () => {
        state.allProjectsPageLimit = 500;
        render();
      });
    }

    bindIdeasResearchEvents(root);
  }

  function renderProjectGroupHtml(project, visibleBriefs) {
    const isOpen =
      state.openedGroups.has(project.project_uid) ||
      state.projectFilter !== "all" ||
      Boolean(state.search.trim());
    const actionCount = visibleBriefs.filter((b) => b.review_state === "needs_action").length;
    const hosts = [...new Set(visibleBriefs.map((b) => b.execution_observation?.worker_uid).filter(Boolean))]
      .map(formatWorker)
      .join(" · ");
    const briefSummary = visibleBriefs.length
      ? visibleBriefs.slice(0, 2).map((b) => b.code).join(", ") + (visibleBriefs.length > 2 ? ` +${visibleBriefs.length - 2}` : "")
      : project.coverage_status === "unscanned_in_window"
      ? "Not scanned in current window (status unknown)"
      : "No active briefs in this view";

    const statusLine = actionCount
      ? `<span class="status-pill tone-warn"><span aria-hidden="true">●</span> ${actionCount} action${actionCount === 1 ? "" : "s"} needed</span>`
      : project.coverage_status === "stale_partial"
      ? `<span class="status-pill tone-warn"><span aria-hidden="true">⚠</span> Stale coverage</span>`
      : project.coverage_status === "unscanned_in_window"
      ? `<span class="status-pill tone-muted"><span aria-hidden="true">?</span> Coverage unknown</span>`
      : `<span class="status-pill tone-muted"><span aria-hidden="true">○</span> ${visibleBriefs.length} tracked</span>`;

    return `
      <details class="project-group" data-project-uid="${esc(project.project_uid)}"${isOpen ? " open" : ""}>
        <summary class="project-summary">
          <div>
            <div class="group-title">
              <span class="group-arrow" aria-hidden="true">›</span>
              <span>${esc(project.name)}</span>
            </div>
            <div class="cell-sub">${esc(project.programme_slug)} · ${esc(project.lifecycle_state.replaceAll("_", " "))}</div>
          </div>
          <div class="cell-sub">${esc(briefSummary)}</div>
          <div>${hosts ? esc(hosts) : '<span class="cell-sub">Host: Unknown</span>'}</div>
          <div>${statusLine}</div>
        </summary>
        ${visibleBriefs.map((b) => renderBriefRowHtml(project, b)).join("")}
        <div class="project-meta-row">
          <div>
            <button type="button" class="link-btn" data-open-project="${esc(project.project_uid)}">Project details</button>
          </div>
          <div class="cell-sub">Deployment: ${esc(project.deployment?.target || "unknown")} (${esc(project.deployment?.status || "unknown")})</div>
          <div class="cell-sub">Primary host: ${project.primary_worker_uid ? esc(formatWorker(project.primary_worker_uid)) : "None assigned"}</div>
          <div class="cell-sub">${project.updated_at ? `Updated ${esc(project.updated_at.slice(0, 10))}` : "Last scan: Unknown"}</div>
        </div>
      </details>
    `;
  }

  function renderBriefRowHtml(project, brief) {
    const needsAction = !brief.archive && brief.review_state === "needs_action";
    const resolvedDemo = brief.review_state === "resolved_demo";
    const ev = brief.evidence_refs?.[0];
    const execHost = brief.execution_observation?.worker_uid
      ? formatWorker(brief.execution_observation.worker_uid)
      : "Unknown";
    const actionText = brief.action_label || "Review & decide";

    return `
      <div class="brief-row" data-brief-uid="${esc(brief.brief_uid)}">
        <div>
          <button type="button" class="link-btn" data-open-brief="${esc(brief.brief_uid)}">${esc(brief.code)}</button>
          <div class="cell-sub">${esc(brief.execution_observation?.state || "Observed state unknown")}</div>
        </div>
        <div>
          <div><strong>${esc(brief.title)}</strong></div>
          <div class="cell-sub">
            Evidence (${esc(ev?.classification || "unverified")}): ${esc(ev?.source || "Unknown")}
            ${brief.next_action ? ` · Next: ${esc(brief.next_action)}` : ""}
          </div>
        </div>
        <div>
          <div>${esc(execHost)}</div>
          <div class="cell-sub">${brief.execution_observation?.observed_at ? esc(brief.execution_observation.observed_at.slice(11, 16) + " UTC") : "Time unknown"}</div>
        </div>
        <div class="action-cell">
          ${briefStatusBadge(brief)}
          ${needsAction ? `
            <button
              type="button"
              class="btn-action-row"
              data-open-decision="${esc(brief.brief_uid)}"
            >
              <span>${esc(actionText)}</span>
              <span aria-hidden="true">→</span>
            </button>
          ` : resolvedDemo ? `
            <button
              type="button"
              class="btn-decision-recorded"
              data-open-decision="${esc(brief.brief_uid)}"
            >
              View / reopen (demo)
            </button>
          ` : ""}
        </div>
      </div>
    `;
  }

  function renderDecisionsTabHtml() {
    const events = state.decisionsData?.decisions || [];
    if (!events.length) {
      return `
        <div class="section-label">
          <span>Immutable decision history · demonstration only</span>
          <span>Original scientific verdicts are never modified</span>
        </div>
        <div class="empty-box">
          No simulated decisions recorded yet. Click any contextual action button in Needs action to record a bounded demo disposition.
        </div>
      `;
    }
    return `
      <div class="section-label">
        <span>Immutable decision history (${events.length} event${events.length === 1 ? "" : "s"}) · demonstration only</span>
        <span>Reopen appends a new event · authority_conferred = 0</span>
      </div>
      <div class="data-hdr" aria-hidden="true">
        <div>Brief / receipt</div><div>Disposition &amp; verdict</div><div>Note / follow-on</div><div>Action</div>
      </div>
      ${events.map((d) => `
        <div class="data-row">
          <div>
            <strong>${esc(d.brief_code)}</strong>
            <div class="cell-sub">${esc(d.project_name)} · ${esc(d.receipt_uid)}</div>
          </div>
          <div>
            <span class="status-pill ${d.event_type === "reopened" ? "tone-info" : "tone-ok"}">
              ${esc(d.disposition_label)}
            </span>
            <div class="cell-sub">Verdict retained: ${esc(d.original_verdict_unchanged)}</div>
          </div>
          <div>
            <div>${esc(d.note || "No note supplied")}</div>
            <div class="cell-sub">
              ${d.revisit_at ? `Revisit: ${esc(d.revisit_at)} · ` : ""}
              ${d.linked_work_receipt_uid ? `Linked intent: ${esc(d.linked_work_receipt_uid)} · ` : ""}
              ${esc(d.recorded_at)}
            </div>
          </div>
          <div>
            <button type="button" class="btn btn-secondary" data-open-decision="${esc(d.brief_uid)}">
              View / reopen
            </button>
          </div>
        </div>
      `).join("")}
    `;
  }

  function renderIdeasResearchTabHtml() {
    const ideas = state.ideasData?.ideas || [];
    const notebooks = state.researchData?.notebooks || [];
    let savedDraft = "";
    try {
      savedDraft = localStorage.getItem(STORAGE_KEYS.ideaDraftPrefix + state.activeScope) || "";
    } catch {}

    return `
      <div class="section-label">
        <span>Preserved UX-001 workflows: Ideas capture &amp; Research notebooks</span>
        <div class="action-row-inline" style="margin:0;">
          <a class="btn btn-secondary" href="/export?format=json" download="rialu-scoped-export.json">Export scoped JSON</a>
          <a class="btn btn-secondary" href="/export?format=md" download="rialu-scoped-export.md">Export scoped Markdown</a>
        </div>
      </div>
      <div class="two-col">
        <div class="sub-card">
          <h2>Ideas (one-sentence capture)</h2>
          <p class="cell-sub">Capture an idea without forced title, project, repository, or launch. Draft is retained per scope.</p>
          <form id="idea-capture-form">
            <label class="field">
              <span>One-sentence idea</span>
              <textarea id="idea-sentence-input" rows="2" placeholder="What question is worth investigating?" required>${esc(savedDraft)}</textarea>
            </label>
            <button type="submit" class="btn btn-primary">Save idea (demo)</button>
          </form>
          <div class="kv-list">
            ${ideas.map((idea) => `
              <div class="kv-item">
                <div><strong>${esc(idea.sentence)}</strong></div>
                <div class="cell-sub">
                  Status: ${esc(idea.status)}
                  ${idea.project_name ? ` · ${esc(idea.project_name)}` : " · No project required"}
                  ${idea.defer_reason ? ` · ${esc(idea.defer_reason)}` : ""}
                </div>
                <div class="action-row-inline" style="margin:0.45rem 0 0;">
                  ${idea.status === "active"
                    ? `<button type="button" class="btn btn-secondary" data-idea-defer="${esc(idea.idea_uid)}">Defer</button>`
                    : `<button type="button" class="btn btn-secondary" data-idea-reopen="${esc(idea.idea_uid)}">Reopen</button>`}
                </div>
              </div>
            `).join("")}
          </div>
        </div>

        <div class="sub-card">
          <h2>Research notebooks</h2>
          <p class="cell-sub">Hypotheses, cross-assistant contributions, contradictions, missing evidence, and non-merged related records.</p>
          ${notebooks.map((nb) => `
            <article class="kv-item">
              <h3>${esc(nb.title)}</h3>
              <div class="cell-sub">${esc(nb.project_name)} · Updated ${esc(nb.updated_at)}</div>
              <p><strong>Hypotheses:</strong></p>
              <ul>${nb.hypotheses.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>
              ${nb.contradictions.length ? `<div class="warning-box"><strong>Contradictions preserved:</strong> ${nb.contradictions.map(esc).join(" ")}</div>` : ""}
              ${nb.missing_evidence.length ? `<p><strong>Missing evidence:</strong> ${nb.missing_evidence.map(esc).join("; ")}</p>` : ""}
              ${nb.related_unmerged.length ? `<div class="cell-sub"><strong>Related (never auto-merged):</strong> ${nb.related_unmerged.map((r) => `${esc(r.title)} (${esc(r.reason)})`).join("; ")}</div>` : ""}
            </article>
          `).join("")}
        </div>
      </div>
    `;
  }

  function bindIdeasResearchEvents(root) {
    const form = $("#idea-capture-form", root);
    if (!form) return;
    const input = $("#idea-sentence-input", root);
    input.addEventListener("input", () => {
      try { localStorage.setItem(STORAGE_KEYS.ideaDraftPrefix + state.activeScope, input.value); } catch {}
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const sentence = input.value.trim();
      if (!sentence) return;
      const res = await apiPost("/ideas", { action: "create", sentence });
      if (res.ok) {
        try { localStorage.removeItem(STORAGE_KEYS.ideaDraftPrefix + state.activeScope); } catch {}
        await refreshAndRender();
        announce("Idea saved in demo preview");
      }
    });
    $$("[data-idea-defer]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost("/ideas", { action: "defer", idea_uid: btn.dataset.ideaDefer, reason: "Deferred in preview" });
        await refreshAndRender();
        announce("Idea deferred");
      });
    });
    $$("[data-idea-reopen]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost("/ideas", { action: "reopen", idea_uid: btn.dataset.ideaReopen });
        await refreshAndRender();
        announce("Idea reopened");
      });
    });
  }

  // --- Sessions & Operations/P04a View ---
  function renderSessionsView() {
    const root = $("#view-root");
    const sess = state.sessionsData;
    const p04a = state.p04aData;

    const tabsHtml = `
      <div class="tabs" role="tablist" aria-label="Sessions and operations">
        <button type="button" role="tab" aria-selected="${state.sessionsTab === "sessions"}" class="tab-btn${state.sessionsTab === "sessions" ? " on" : ""}" data-sess-tab="sessions">
          Sessions <span class="badge-count">${sess.sessions.length}</span>
        </button>
        <button type="button" role="tab" aria-selected="${state.sessionsTab === "p04a"}" class="tab-btn${state.sessionsTab === "p04a" ? " on" : ""}" data-sess-tab="p04a">
          Operations &amp; P04a alerts <span class="badge-count">${p04a.unresolved_count}</span>
        </button>
      </div>
    `;

    let bodyHtml = "";
    if (state.sessionsTab === "p04a") {
      const cov = p04a.coverage_summary;
      bodyHtml = `
        <div class="section-label">
          <span>P04a potentially abandoned workloads (observation-only · zero cleanup actions exposed)</span>
          <span>Coverage: ${cov.fresh_hosts.length} fresh · Lava stale · Rose excluded</span>
        </div>
        ${p04a.alerts.map((a) => `
          <div class="data-row">
            <div>
              <strong>${esc(a.title)}</strong>
              <div class="cell-sub">${esc(a.project_name)} · ${esc(a.workload_type)} · ${esc(a.coverage_note)}</div>
            </div>
            <div>
              <div>${esc(formatWorker(a.worker_uid))}</div>
              <div class="cell-sub">RAM: ${a.resources.ram_gb} GB · Children: ${a.resources.child_processes} (1 finding)</div>
            </div>
            <div>
              <span class="status-pill ${a.review_state === "unresolved" ? "tone-warn" : "tone-ok"}">
                ${esc(a.review_state.replaceAll("_", " "))}
              </span>
              <div class="cell-sub">${a.expected_until ? `Expected until ${esc(a.expected_until)}` : `Observed ${esc(a.observed_at)}`}</div>
            </div>
            <div class="action-cell">
              ${a.review_state === "unresolved" ? `
                <button type="button" class="btn btn-secondary" data-p04a-ack="${esc(a.alert_uid)}">Acknowledge (demo)</button>
                <button type="button" class="btn btn-secondary" data-p04a-exp="${esc(a.alert_uid)}">Expected work (24h)</button>
              ` : `
                <button type="button" class="btn btn-secondary" data-p04a-reopen="${esc(a.alert_uid)}">Reopen finding</button>
              `}
            </div>
          </div>
        `).join("")}
      `;
    } else {
      bodyHtml = `
        <div class="section-label">
          <span>Simulated demo sessions · bound to exact coder, native session ID, worker &amp; worktree</span>
          <span>No real processes executed</span>
        </div>
        <div class="data-hdr" aria-hidden="true">
          <div>Project / brief</div><div>Coder &amp; machine</div><div>Session state &amp; auth</div><div>Action</div>
        </div>
        ${sess.sessions.map((s) => `
          <div class="data-row" data-session-uid="${esc(s.session_uid)}">
            <div>
              <button type="button" class="link-btn" data-open-session="${esc(s.session_uid)}">${esc(s.brief_code)}</button>
              <div class="cell-sub">${esc(s.project_name)} · ${esc(s.display_id)} · Native: ${esc(s.native_session_ref || "Not created")}</div>
            </div>
            <div>
              <div>${esc(formatCoder(s.coder))} · ${esc(formatWorker(s.worker_uid))}</div>
              <div class="cell-sub">Profile: ${esc(s.permission_profile)} · Rev ${s.revision}</div>
            </div>
            <div>
              ${sessionStateBadge(s.state)}
              <div class="cell-sub">Auth: ${esc(authLabel(s.auth_state))}</div>
            </div>
            <div>
              <button type="button" class="btn btn-primary" data-open-session="${esc(s.session_uid)}">
                ${s.state === "auth_required" ? "Sign in" : s.state === "waiting_instruction" || s.state === "paused" ? "Resume / inspect" : s.state === "ready_demo" ? "Launch demo" : "Open session"}
              </button>
            </div>
          </div>
        `).join("")}

        <div class="section-label">
          <span>Reported existing work · real native session identity unavailable / unknown</span>
          <span>Never mixed with simulated IDs</span>
        </div>
        ${sess.discovered_unknown_work.map((d) => `
          <div class="data-row">
            <div>
              <strong>${esc(d.brief_code)}</strong>
              <div class="cell-sub">${esc(d.project_name)} · Observed ${esc(d.observed_at)}</div>
            </div>
            <div>
              <div>Coder: Unknown · ${esc(formatWorker(d.worker_uid))}</div>
              <div class="cell-sub">Native session ID: Unknown</div>
            </div>
            <div>
              <span class="status-pill tone-muted"><span aria-hidden="true">?</span> Real identity unavailable</span>
            </div>
            <div>
              <button type="button" class="btn btn-secondary" data-discover="${esc(d.discovery_uid)}">Discover session</button>
            </div>
          </div>
        `).join("")}

        <div class="section-label">
          <span>Held work intents &amp; audit receipts (${sess.held_work_intents.length})</span>
          <span>authority_conferred = 0 · dispatch_performed = false</span>
        </div>
        ${sess.held_work_intents.length ? sess.held_work_intents.map((wi) => `
          <div class="data-row">
            <div>
              <strong>${esc(wi.brief_code)}</strong>
              <div class="cell-sub">${esc(wi.receipt_uid)} · ${esc(wi.project_name)}</div>
            </div>
            <div>
              <div>${esc(formatCoder(wi.proposed_coder))} · ${esc(formatWorker(wi.proposed_worker_uid))}</div>
              <div class="cell-sub">${esc(wi.permission_profile)}</div>
            </div>
            <div>
              <span class="status-pill tone-held"><span aria-hidden="true">◆</span> Held</span>
              <div class="cell-sub">${esc(wi.hold_reasons[0] || "")}</div>
            </div>
            <div>
              <button type="button" class="btn btn-secondary" data-open-session="${esc(wi.linked_session_uid)}">Inspect session</button>
            </div>
          </div>
        `).join("") : '<div class="empty-box">No new work intents submitted yet. Use + Start work or a brief follow-on to preview a held work intent.</div>'}
      `;
    }

    root.innerHTML = `
      <div class="page-heading">
        <div>
          <h1>Sessions &amp; Operations</h1>
          <p class="page-subtitle">Launch, exact-identity resume, checkpoint pause, handoff, and P04a alerts · simulated preview only</p>
        </div>
      </div>

      <div class="held-banner" role="note">
        <strong>Control boundary:</strong> Working controls below execute strictly against the local disposable demo seam (<code>ops-preview/0.1</code>).
        <strong>Real production controls</strong> (live worker claim, live process dispatch, live container cleanup) remain <strong>HELD</strong> pending independent authority (<code>RIALU-000-R5</code> / <code>RIALU-008</code>).
      </div>

      <section class="panel" aria-label="Sessions workspace">
        ${tabsHtml}
        ${bodyHtml}
      </section>
    `;

    $$("[data-sess-tab]", root).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.sessionsTab = btn.dataset.sessTab;
        render();
      });
    });
    $$("[data-open-session]", root).forEach((btn) => {
      btn.addEventListener("click", () => openSessionDrawer(btn.dataset.openSession));
    });
    $$("[data-discover]", root).forEach((btn) => {
      btn.addEventListener("click", () => openDiscoveryDrawer(btn.dataset.discover));
    });
    $$("[data-p04a-ack]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost(`/operations/alerts/${encodeURIComponent(btn.dataset.p04aAck)}/review`, { disposition: "acknowledge" });
        await refreshAndRender();
        announce("P04a finding acknowledged in demo preview");
      });
    });
    $$("[data-p04a-exp]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost(`/operations/alerts/${encodeURIComponent(btn.dataset.p04aExp)}/review`, {
          disposition: "expected_work",
          expected_until: "2027-01-02T12:00:00Z",
        });
        await refreshAndRender();
        announce("P04a finding marked expected work for 24h in demo preview");
      });
    });
    $$("[data-p04a-reopen]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost(`/operations/alerts/${encodeURIComponent(btn.dataset.p04aReopen)}/review`, { disposition: "reopen" });
        await refreshAndRender();
        announce("P04a finding reopened");
      });
    });
  }

  // --- Machines View ---
  function renderMachinesView() {
    const root = $("#view-root");
    const wd = state.workersData;
    const rec = wd.recommendation;

    root.innerHTML = `
      <div class="page-heading">
        <div>
          <h1>Machines</h1>
          <p class="page-subtitle">Firstlight floral fleet · per-worker coder capabilities, auth status, unknown vs zero telemetry, and P06a recommendations</p>
        </div>
      </div>

      <section class="panel" aria-label="Machines and placement recommendations">
        <div class="rec-panel">
          <div class="page-heading" style="margin-bottom:0.5rem;">
            <div>
              <h2 style="margin:0;font-size:1.15rem;">Where can this run and why? (P06a recommendation preview)</h2>
              <p class="cell-sub">${esc(rec.note)}</p>
            </div>
            <div>
              <label class="sr-only" for="rec-profile-select">Recommendation profile</label>
              <select id="rec-profile-select" class="scope-select" aria-label="Recommendation profile">
                <option value="standard_coding"${state.recProfile === "standard_coding" ? " selected" : ""}>Standard coding</option>
                <option value="read_only_review"${state.recProfile === "read_only_review" ? " selected" : ""}>Read-only review</option>
              </select>
            </div>
          </div>

          <div class="rec-grid">
            <div class="rec-card">
              <div><strong>Top recommendation: ${esc(rec.recommended.icon)} ${esc(rec.recommended.name)}</strong></div>
              <ul>${rec.recommended.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
              ${rec.recommended.constraints.length ? `<div class="cell-sub">Constraints: ${rec.recommended.constraints.map(esc).join("; ")}</div>` : ""}
            </div>
            <div class="rec-card">
              <div><strong>Other ranked eligible hosts</strong></div>
              <ul>
                ${rec.ranked_eligible.slice(1).map((c) => `
                  <li>${esc(c.icon)} ${esc(c.name)} — ${esc(c.constraints[0] || c.reasons[0] || "Eligible")}</li>
                `).join("")}
              </ul>
            </div>
            <div class="rec-card">
              <div><strong>Excluded from Auto</strong></div>
              <ul>
                ${rec.excluded.map((x) => `<li>${esc(x.icon)} ${esc(x.name)} — ${esc(x.reason)}</li>`).join("")}
              </ul>
            </div>
          </div>
        </div>

        <div class="fleet-grid">
          ${wd.workers.map((w) => {
            const res = w.resources;
            const freshBadge = !w.policy_eligible
              ? '<span class="status-pill tone-err"><span aria-hidden="true">×</span> Excluded by policy</span>'
              : w.freshness === "stale_unknown"
              ? '<span class="status-pill tone-warn"><span aria-hidden="true">⚠</span> Stale heartbeat (unknown)</span>'
              : '<span class="status-pill tone-ok"><span aria-hidden="true">●</span> Fresh fixture</span>';
            const verifiedCount = Object.values(w.coders).filter((c) => c.auth_status === "verified_demo").length;
            const expiredCount = Object.values(w.coders).filter((c) => c.auth_status === "expired").length;

            return `
              <article class="machine-card" data-worker-uid="${esc(w.worker_uid)}">
                <div class="machine-card-head">
                  <h2>${esc(w.icon)} ${esc(w.name)}</h2>
                  ${freshBadge}
                </div>
                <p class="machine-kv">${esc(w.policy_note)}</p>
                <p class="machine-kv"><strong>Load 1m:</strong> ${res.cpu_load_1m != null ? res.cpu_load_1m.toFixed(2) : "Unknown"} · <strong>Thermal:</strong> ${res.thermal_c != null ? `${res.thermal_c} °C` : "Unknown"}</p>
                <p class="machine-kv"><strong>GPU VRAM free:</strong> ${res.gpu_count === 0 ? "CPU-only host" : res.gpu_vram_free_gb != null ? `${res.gpu_vram_free_gb} / ${res.gpu_vram_total_gb} GB` : "Unknown (not zero)"}</p>
                <p class="machine-kv"><strong>Quota policy:</strong> ${esc(res.quota_policy)}</p>
                ${w.reservations.length ? `<p class="machine-kv"><strong>Reservations:</strong> ${esc(w.reservations[0].label)}</p>` : ""}
                <p class="machine-kv"><strong>Coders:</strong> ${verifiedCount} demo verified${expiredCount ? `, ${expiredCount} expired` : ""} · CLI versions unknown</p>
                ${w.p04a_alert_count ? `<p class="machine-kv"><span class="status-pill tone-warn">⚠ ${w.p04a_alert_count} P04a finding</span></p>` : ""}
                <div class="machine-card-actions">
                  <button type="button" class="btn btn-secondary" data-machine-auth="${esc(w.worker_uid)}"${!w.policy_eligible ? " disabled" : ""}>
                    ${w.policy_eligible ? "Coders & sign-ins" : "Policy excluded"}
                  </button>
                  ${w.p04a_alert_count ? `<button type="button" class="btn btn-secondary" data-jump-p04a="1">View P04a</button>` : ""}
                </div>
              </article>
            `;
          }).join("")}
        </div>
      </section>
    `;

    $("#rec-profile-select", root).addEventListener("change", async (e) => {
      state.recProfile = e.target.value;
      await refreshAndRender();
      announce(`Updated recommendation profile to ${state.recProfile}`);
    });
    $$("[data-machine-auth]", root).forEach((btn) => {
      btn.addEventListener("click", () => openMachineAuthDrawer(btn.dataset.machineAuth));
    });
    $$("[data-jump-p04a]", root).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.mode = "sessions";
        state.sessionsTab = "p04a";
        render();
      });
    });
  }

  // --- Decision Drawer ---
  async function openDecisionDrawer(briefUid) {
    const res = await apiGet(`/briefs/${encodeURIComponent(briefUid)}`);
    if (!res.ok) {
      openDrawer(`
        <div class="drawer-top">
          <h2 id="drawer-title">Restricted or unavailable brief</h2>
          <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
        </div>
        <div class="error-box">${esc(res.data.error || "Access denied in current preview scope.")}</div>
      `, "Restricted brief");
      return;
    }

    const { project, brief, decision_history: history } = res.data;
    const ev = brief.evidence_refs?.[0];
    const isResolved = brief.review_state === "resolved_demo";
    const canAccept = Boolean(brief.verdict?.accept_allowed);
    const isBlockedOrFailed = ["failed_withheld", "blocked", "unverified"].includes(brief.verdict?.classification);

    const historyHtml = history.length ? `
      <h3>Immutable decision history (${history.length})</h3>
      <div class="kv-list">
        ${history.slice().reverse().map((h) => `
          <div class="kv-item">
            <div><strong>${esc(h.disposition_label)}</strong> · <code>${esc(h.receipt_uid)}</code></div>
            <div class="cell-sub">${esc(h.note || "No note")} ${h.revisit_at ? `· Revisit: ${esc(h.revisit_at)}` : ""}</div>
            <div class="cell-sub">Original verdict unchanged: ${esc(h.original_verdict_unchanged)} · authority_conferred: 0</div>
          </div>
        `).join("")}
      </div>
    ` : "";

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Decision review · simulated preview (authority_conferred = 0)</div>
          <h2 id="drawer-title">${esc(brief.code)} — ${esc(brief.title)}</h2>
          <div class="cell-sub">${esc(project.name)} · Execution host: ${esc(formatWorker(brief.execution_observation?.worker_uid))} · Rev ${brief.revision}</div>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      <div class="callout">
        <strong>Scientific / engineering verdict (immutable): ${esc(brief.verdict.label)}</strong>
        <p>Observed execution: ${esc(brief.execution_observation?.state || "Unknown")}</p>
        ${ev ? `<p>Evidence (${esc(ev.classification)}): ${esc(ev.summary)}<br>Ref: <code>${esc(ev.ref)}</code> · Commit: <code>${esc(ev.commit.slice(0, 10))}</code> · Checked: ${esc(ev.last_checked)}</p>` : ""}
      </div>

      <div class="warning-box">
        <strong>Scope boundary:</strong> ${esc(brief.verdict.boundary_warning)}
      </div>

      <div id="decision-feedback"></div>

      ${isResolved ? `
        <div class="callout">
          <strong>Current demo disposition: ${esc(brief.owner_disposition)}</strong>
          <p>The original scientific verdict remains unchanged. Reopening appends a new immutable event.</p>
        </div>
        <div class="action-row-inline">
          <button type="button" class="btn btn-primary" id="reopen-decision-btn">Reopen for review (new event)</button>
        </div>
      ` : `
        <form id="decision-form">
          <label class="field">
            <span>Decision note (optional)</span>
            <textarea id="decision-note" rows="3" placeholder="Conditions, rationale, or follow-on instructions…"></textarea>
          </label>
          <label class="field">
            <span>Revisit trigger / date (required for Defer)</span>
            <input id="decision-revisit" type="text" placeholder="e.g. 2027-01-08 or after cold-cache rerun" value="2027-01-08">
          </label>
          <div class="action-stack">
            ${canAccept ? `
              <button type="button" class="btn btn-primary" id="btn-accept">
                ${brief.verdict.classification === "pass_offline_scope" ? "Accept offline scope only (demo)" : `Accept bounded scope: ${esc(brief.next_action)} (demo)`}
              </button>
            ` : `
              <div class="error-box" id="accept-blocked-notice">
                <strong>Acceptance unavailable:</strong> Failed, blocked, or unverified outcomes cannot be accepted or relabelled. Use a corrective follow-on, defer, or retain block.
              </div>
            `}
            <button type="button" class="btn ${isBlockedOrFailed ? "btn-primary" : "btn-secondary"}" id="btn-follow-on">
              ${isBlockedOrFailed ? "Start corrective follow-on (opens launch form)" : "Request revision / follow-on (opens launch form)"}
            </button>
            <button type="button" class="btn btn-secondary" id="btn-defer">Defer with revisit trigger (demo)</button>
            <button type="button" class="btn btn-secondary" id="btn-decline-or-block">
              ${isBlockedOrFailed ? "Retain block &amp; close review (demo)" : "Decline acceptance (demo)"}
            </button>
          </div>
        </form>
      `}

      ${historyHtml}
      <p class="cell-sub">Simulated preview only. Recording a demo disposition never grants real authority, never edits Git, and never dispatches work.</p>
    `, `Decision drawer for ${brief.code}`);

    const submitDisposition = async (disposition) => {
      const note = $("#decision-note")?.value.trim() || "";
      const revisit = $("#decision-revisit")?.value.trim() || "";
      const payload = {
        request_uid: nextReqUid("rev"),
        brief_uid: brief.brief_uid,
        expected_revision: brief.revision,
        evidence_ref: ev?.evidence_uid || "",
        disposition,
        note,
        revisit_at: disposition === "defer" ? revisit : undefined,
      };
      const r = await apiPost("/review-intents", payload);
      const fb = $("#decision-feedback");
      if (!r.ok) {
        if (fb) fb.innerHTML = `<div class="error-box">${esc(r.data.reason || r.data.error || "Request refused")}</div>`;
        announce(r.data.reason || "Disposition refused");
        return;
      }
      await refreshAndRender();
      announce(`${r.data.decision_event.disposition_label} recorded (${r.data.receipt_uid})`);
      await openDecisionDrawer(brief.brief_uid);
    };

    $("#reopen-decision-btn")?.addEventListener("click", () => submitDisposition("reopen"));
    $("#btn-accept")?.addEventListener("click", () => submitDisposition("accept_bounded"));
    $("#btn-defer")?.addEventListener("click", () => submitDisposition("defer"));
    $("#btn-decline-or-block")?.addEventListener("click", () => submitDisposition(isBlockedOrFailed ? "retain_block" : "decline"));
    $("#btn-follow-on")?.addEventListener("click", () => {
      const note = $("#decision-note")?.value.trim() || "";
      openStartWorkDrawer({
        project_uid: project.project_uid,
        brief_uid: brief.brief_uid,
        brief_title: `${brief.code} · follow-on`,
        instruction: note || `Prepare a bounded corrective or follow-on brief addressing ${brief.next_action || brief.title}. Preserve existing evidence and gates; stop for owner approval.`,
        coder: "auto",
        worker: "auto",
        permission_profile: "standard_coding",
        source_evidence_refs: ev ? [ev.evidence_uid] : [],
        expected_revision: brief.revision,
        resolve_brief_follow_on: true,
      });
    });
  }

  // --- Brief Details Drawer ---
  async function openBriefDrawer(briefUid) {
    const res = await apiGet(`/briefs/${encodeURIComponent(briefUid)}`);
    if (!res.ok) {
      openDrawer(`
        <div class="drawer-top">
          <h2 id="drawer-title">Brief unavailable</h2>
          <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
        </div>
        <div class="error-box">${esc(res.data.error || "Brief outside current preview scope.")}</div>
      `, "Brief unavailable");
      return;
    }
    const { project, brief } = res.data;
    const ev = brief.evidence_refs?.[0];

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">${esc(project.name)} · Brief details</div>
          <h2 id="drawer-title">${esc(brief.code)} — ${esc(brief.title)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      <div class="kv-list">
        <div class="kv-item"><strong>Observed execution state:</strong> ${esc(brief.execution_observation?.state || "Unknown")}</div>
        <div class="kv-item"><strong>Execution host:</strong> ${esc(formatWorker(brief.execution_observation?.worker_uid))}</div>
        <div class="kv-item"><strong>Scientific verdict (immutable):</strong> ${esc(brief.verdict.label)}</div>
        <div class="kv-item"><strong>Owner disposition:</strong> ${esc(brief.owner_disposition || "None recorded")}</div>
        ${ev ? `
          <div class="kv-item">
            <strong>Evidence (${esc(ev.classification)}):</strong> ${esc(ev.summary)}
            <div class="cell-sub">Source: ${esc(ev.source)} · Ref: <code>${esc(ev.ref)}</code> · Commit: <code>${esc(ev.commit.slice(0, 12))}</code></div>
            <div class="cell-sub">Observed: ${esc(ev.observed_at)} · Last checked: ${esc(ev.last_checked)}</div>
          </div>
        ` : ""}
      </div>

      <div class="action-row-inline">
        ${brief.review_state === "needs_action" || brief.review_state === "resolved_demo"
          ? `<button type="button" class="btn btn-primary" id="brief-open-decision">Open decision review</button>`
          : ""}
        ${!brief.archive ? `<button type="button" class="btn btn-secondary" id="brief-continue-work">Continue from brief</button>` : ""}
      </div>
    `, `Brief ${brief.code}`);

    $("#brief-open-decision")?.addEventListener("click", () => openDecisionDrawer(brief.brief_uid));
    $("#brief-continue-work")?.addEventListener("click", () => {
      openStartWorkDrawer({
        project_uid: project.project_uid,
        brief_uid: brief.brief_uid,
        brief_title: `${brief.code} · follow-on`,
        instruction: `Continue from pinned evidence for ${brief.code} (${brief.title}).`,
        coder: "auto",
        worker: "auto",
        permission_profile: "standard_coding",
        source_evidence_refs: ev ? [ev.evidence_uid] : [],
        expected_revision: brief.revision,
        resolve_brief_follow_on: false,
      });
    });
  }

  // --- Project Details Drawer ---
  async function openProjectDrawer(projectUid) {
    const res = await apiGet(`/projects/${encodeURIComponent(projectUid)}`);
    if (!res.ok) {
      openDrawer(`
        <div class="drawer-top">
          <h2 id="drawer-title">Project unavailable</h2>
          <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
        </div>
        <div class="error-box">${esc(res.data.error || "Project outside current preview scope.")}</div>
      `, "Project unavailable");
      return;
    }
    const p = res.data.project;
    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Project details · ${esc(p.programme_slug)}</div>
          <h2 id="drawer-title">${esc(p.name)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <p>${esc(p.phase)}</p>
      <div class="kv-list">
        <div class="kv-item"><strong>Lifecycle state:</strong> ${esc(p.lifecycle_state)}</div>
        <div class="kv-item"><strong>Deployment target (separate from execution):</strong> ${esc(p.deployment?.target || "Unknown")} (${esc(p.deployment?.status || "Unknown")})</div>
        <div class="kv-item"><strong>Primary machine:</strong> ${p.primary_worker_uid ? esc(formatWorker(p.primary_worker_uid)) : "Not assigned"}</div>
        <div class="kv-item"><strong>Coverage status:</strong> ${esc(p.coverage_status)}</div>
      </div>
      <p class="cell-sub">Primary/deployment machine is distinct from per-run execution host. Unknown brief status is never evidence of inactivity.</p>
      <div class="action-row-inline">
        <button type="button" class="btn btn-primary" id="project-start-work">Start work on ${esc(p.name)}</button>
      </div>
    `, `Project ${p.name}`);

    $("#project-start-work")?.addEventListener("click", () => {
      openStartWorkDrawer({
        project_uid: p.project_uid,
        brief_uid: null,
        brief_title: "",
        instruction: "",
        coder: "auto",
        worker: "auto",
        permission_profile: "standard_coding",
        source_evidence_refs: [],
        resolve_brief_follow_on: false,
      });
    });
  }

  // --- Incoming Chat Handoff Drawer ("Send it to Rialú") ---
  function openIncomingDrawer() {
    const handoffs = state.incomingData?.handoffs || [];
    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Chat handoff drafts · "Send it to Rialú"</div>
          <h2 id="drawer-title">Incoming work drafts (${handoffs.length})</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <p class="cell-sub">Brainstorming stays in chat. Structured handoffs arrive as editable drafts — no forced repository creation or automatic launch.</p>
      <div class="kv-list">
        ${handoffs.length ? handoffs.map((h) => `
          <div class="kv-item">
            <div><strong>${esc(h.title)}</strong></div>
            <div class="cell-sub">
              ${h.project_name ? esc(h.project_name) : "No project/repo required yet"}
              · Ref: <code>${esc(h.source_conversation_ref)}</code>
            </div>
            <p style="margin:0.4rem 0;">${esc(h.instruction)}</p>
            <button type="button" class="btn btn-primary" data-use-handoff="${esc(h.handoff_uid)}">Open editable launch draft</button>
          </div>
        `).join("") : '<div class="empty-box">No incoming handoff drafts in active scope.</div>'}
      </div>
    `, "Incoming handoff drafts");

    $$("[data-use-handoff]", $("#drawer")).forEach((btn) => {
      btn.addEventListener("click", () => {
        const h = handoffs.find((x) => x.handoff_uid === btn.dataset.useHandoff);
        if (!h) return;
        openStartWorkDrawer({
          project_uid: h.project_uid,
          brief_uid: h.brief_uid,
          brief_title: h.suggested_brief_code,
          instruction: h.instruction,
          coder: h.suggested_coder || "auto",
          worker: h.suggested_worker || "auto",
          permission_profile: h.permission_profile || "standard_coding",
          source_conversation_ref: h.source_conversation_ref,
          source_evidence_refs: h.source_evidence_refs || [],
          resolve_brief_follow_on: false,
        });
      });
    });
  }

  // --- Start Work / Follow-on Launch Drawer ---
  function openStartWorkDrawer(draftInit = null) {
    const d = {
      project_uid: null,
      brief_uid: null,
      brief_title: "",
      instruction: "",
      coder: "auto",
      worker: "auto",
      permission_profile: "standard_coding",
      source_conversation_ref: null,
      source_evidence_refs: [],
      expected_revision: null,
      resolve_brief_follow_on: false,
      ...(draftInit || {}),
    };
    state.activeWorkDraft = d;

    const projOpts = state.portfolio?.all_project_options || [];
    const workers = state.workersData?.workers || [];
    const coders = state.workersData?.coders || {};

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Work intent preview · held for independent authority</div>
          <h2 id="drawer-title">${d.resolve_brief_follow_on ? "Start follow-on work" : "Start work"}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      ${d.resolve_brief_follow_on ? `
        <div class="warning-box">
          <strong>Queue protection:</strong> Cancelling this drawer leaves the original brief in <strong>Needs action</strong>. The attention item is resolved ONLY after a durable linked work-intent receipt is acknowledged.
        </div>
      ` : ""}

      <div id="launch-feedback"></div>

      <form id="start-work-form">
        <label class="field">
          <span>Project (optional — no forced repository)</span>
          <select id="lw-project">
            <option value="">(Unassigned draft — no repo created)</option>
            ${projOpts.slice(0, 30).map((p) => `<option value="${esc(p.project_uid)}"${p.project_uid === d.project_uid ? " selected" : ""}>${esc(p.name)}</option>`).join("")}
          </select>
        </label>

        <label class="field">
          <span>Operation / brief title</span>
          <input id="lw-title" type="text" value="${esc(d.brief_title)}" placeholder="e.g. DEMO-SCALE · follow-on or exploratory review" required>
        </label>

        <label class="field">
          <span>Instruction</span>
          <textarea id="lw-instruction" rows="3" placeholder="What bounded task should be prepared?" required>${esc(d.instruction)}</textarea>
        </label>

        <div class="form-two">
          <label class="field">
            <span>Coder</span>
            <select id="lw-coder">
              <option value="auto"${d.coder === "auto" ? " selected" : ""}>Auto — recommend</option>
              ${Object.entries(coders).map(([cid, c]) => `<option value="${esc(cid)}"${d.coder === cid ? " selected" : ""}>${esc(c.label)}</option>`).join("")}
            </select>
          </label>

          <label class="field">
            <span>Machine</span>
            <select id="lw-worker">
              <option value="auto"${d.worker === "auto" ? " selected" : ""}>Auto — eligible worker</option>
              ${workers.map((w) => `
                <option value="${esc(w.worker_uid)}"${d.worker === w.worker_uid ? " selected" : ""}${!w.policy_eligible ? " disabled" : ""}>
                  ${esc(w.icon)} ${esc(w.name)}${!w.policy_eligible ? " — excluded by policy" : w.freshness === "stale_unknown" ? " — stale heartbeat (unknown)" : ""}
                </option>
              `).join("")}
            </select>
          </label>
        </div>

        <label class="field">
          <span>Permission profile</span>
          <select id="lw-profile">
            <option value="standard_coding"${d.permission_profile === "standard_coding" ? " selected" : ""}>Standard coding (bounded worktree)</option>
            <option value="read_only_review"${d.permission_profile === "read_only_review" ? " selected" : ""}>Read-only review</option>
          </select>
        </label>

        <div class="preflight-box" id="lw-preflight">Checking recommendation &amp; auth status…</div>

        <div class="callout">
          <strong>Held preview boundary:</strong> Submitting creates a held work-intent receipt (<code>status: held</code>, <code>authority_conferred: 0</code>, <code>dispatch_performed: false</code>). No repository, worktree, billing, or provider launch occurs.
        </div>

        <div class="action-row-inline">
          <button type="submit" class="btn btn-primary" id="lw-submit">Preview launch (hold intent)</button>
          <button type="button" class="btn btn-secondary" id="lw-cancel">Cancel</button>
        </div>
      </form>
    `, "Start work drawer");

    const updatePreflight = async () => {
      const coderVal = $("#lw-coder").value;
      const workerVal = $("#lw-worker").value;
      const profileVal = $("#lw-profile").value;
      const r = await apiGet(`/workers?profile=${encodeURIComponent(profileVal)}&worker=${encodeURIComponent(workerVal)}`);
      const rec = r.data.recommendation;
      const chosenW = workerByUid(rec.recommended.worker_uid) || r.data.workers.find((x) => x.worker_uid === rec.recommended.worker_uid);
      const chosenCoder = coderVal === "auto" ? "agy" : coderVal;
      const cMatrix = chosenW?.coders?.[chosenCoder];
      $("#lw-preflight").innerHTML = `
        <div><strong>Proposed assignment (headless): ${esc(formatCoder(chosenCoder))} · ${esc(rec.recommended.icon)} ${esc(rec.recommended.name)}</strong></div>
        <div class="cell-sub" style="margin-top:0.3rem;">${esc(rec.note)}</div>
        <div class="cell-sub"><strong>CLI version:</strong> ${esc(cMatrix?.installed_version || "unknown")} · <strong>Auth:</strong> ${esc(authLabel(cMatrix?.auth_status))}</div>
        <div class="cell-sub"><strong>Capacity:</strong> ${chosenW?.freshness === "stale_unknown" ? "Unknown (stale heartbeat)" : "Observed fixture only — quota policy unknown"}</div>
        ${rec.recommended.reasons.length ? `<div class="cell-sub"><strong>Reasons:</strong> ${rec.recommended.reasons.map(esc).join("; ")}</div>` : ""}
        ${rec.recommended.constraints.length ? `<div class="cell-sub"><strong>Constraints:</strong> ${rec.recommended.constraints.map(esc).join("; ")}</div>` : ""}
      `;
    };

    $("#lw-coder").addEventListener("change", updatePreflight);
    $("#lw-worker").addEventListener("change", updatePreflight);
    $("#lw-profile").addEventListener("change", updatePreflight);
    $("#lw-cancel").addEventListener("click", closeDrawer);
    updatePreflight();

    $("#start-work-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        request_uid: nextReqUid("wrk"),
        project_uid: $("#lw-project").value || null,
        brief_uid: d.brief_uid || null,
        brief_title: $("#lw-title").value.trim(),
        source_conversation_ref: d.source_conversation_ref || null,
        instruction: $("#lw-instruction").value.trim(),
        coder: $("#lw-coder").value,
        worker: $("#lw-worker").value,
        permission_profile: $("#lw-profile").value,
        source_evidence_refs: d.source_evidence_refs || [],
        expected_revision: d.expected_revision,
        resolve_brief_follow_on: Boolean(d.resolve_brief_follow_on),
      };
      const r = await apiPost("/work-intents", payload);
      if (!r.ok) {
        $("#launch-feedback").innerHTML = `<div class="error-box">${esc(r.data.reason || r.data.error || "Work intent refused")}</div>`;
        return;
      }
      await refreshAndRender();
      announce(`Work intent ${r.data.receipt_uid} held; demo session created`);
      state.mode = "sessions";
      state.sessionsTab = "sessions";
      render();
      openSessionDrawer(r.data.demo_session.session_uid, r.data);
    });
  }

  // --- Session Detail Drawer ---
  function openSessionDrawer(sessionUid, receiptContext = null) {
    const s = state.sessionsData?.sessions.find((x) => x.session_uid === sessionUid);
    if (!s) return;
    const coderMeta = state.sessionsData.coders[s.coder];
    const argvPreview = s.native_session_ref ? coderMeta.resume_argv_template : coderMeta.start_argv_template;
    const closed = s.state === "cancelled" || s.state === "completed";
    const canResume = s.state === "waiting_instruction" || s.state === "paused";
    const isRunning = s.state === "demo_running";
    const workers = state.workersData?.workers || [];
    const coders = state.workersData?.coders || {};

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Simulated session · ${esc(s.display_id)} · Rev ${s.revision}</div>
          <h2 id="drawer-title">${esc(s.brief_code)}</h2>
          <div class="cell-sub">${esc(s.project_name)} · ${esc(coderMeta.label)} · ${esc(formatWorker(s.worker_uid))}</div>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      ${receiptContext ? `
        <div class="callout">
          <strong>Work intent held (${esc(receiptContext.receipt_uid)})</strong>
          <p>${esc(receiptContext.reason)}</p>
        </div>
      ` : ""}

      <div id="session-feedback"></div>

      <div class="callout">
        <div>${sessionStateBadge(s.state)}</div>
        <p>${esc(s.purpose)}</p>
        <p><strong>Exact native session ID:</strong> <code>${esc(s.native_session_ref || "Not created yet")}</code><br>
        <strong>Worktree:</strong> <code>${esc(s.worktree_ref)}</code> · <strong>Profile:</strong> ${esc(s.permission_profile)}<br>
        <strong>Auth on ${esc(formatWorker(s.worker_uid))}:</strong> ${esc(authLabel(s.auth_state))}</p>
        ${s.parent_session_uid ? `<p><strong>Handoff lineage:</strong> Created as new session referencing evidence from <code>${esc(s.parent_session_uid)}</code></p>` : ""}
      </div>

      ${s.state === "auth_required" ? `
        <div class="action-row-inline">
          <button type="button" class="btn btn-primary" id="sess-auth-btn">Sign in / verify ${esc(coderMeta.label)} on ${esc(formatWorker(s.worker_uid))}</button>
        </div>
      ` : ""}

      ${s.state === "ready_demo" ? `
        <div class="action-row-inline">
          <button type="button" class="btn btn-primary" id="sess-start-btn">Launch demo simulation</button>
        </div>
      ` : ""}

      ${canResume ? `
        <form id="sess-resume-form">
          <label class="field">
            <span>Next prompt / resume instruction (exact session ${esc(s.native_session_ref || "none")})</span>
            <textarea id="sess-resume-prompt" rows="2" placeholder="Continue from last safe checkpoint…" required></textarea>
          </label>
          <button type="submit" class="btn btn-primary">Resume exact session (demo)</button>
        </form>
        ${!coderMeta.headless_resume_supported ? `<div class="warning-box"><strong>Capability notice:</strong> ${esc(coderMeta.notes)}</div>` : ""}
      ` : ""}

      ${isRunning ? `
        <form id="sess-queue-form">
          <label class="field">
            <span>Queue follow-up at next safe turn boundary</span>
            <textarea id="sess-queue-prompt" rows="2" placeholder="Follow-up instruction for next safe turn…" required></textarea>
          </label>
          <button type="submit" class="btn btn-secondary">Queue follow-up</button>
        </form>
        <div class="action-row-inline">
          <button type="button" class="btn btn-secondary" id="sess-pause-btn">Pause at safe checkpoint</button>
          <button type="button" class="btn btn-secondary" id="sess-turn-done-btn">Simulate turn complete</button>
          <button type="button" class="btn btn-secondary" id="sess-expire-btn">Simulate auth expiry</button>
        </div>
      ` : ""}

      ${!closed ? `
        <details style="margin:0.85rem 0;">
          <summary class="btn btn-secondary">Cross-coder / worker handoff (new session)</summary>
          <form id="sess-handoff-form" style="margin-top:0.6rem;">
            <div class="form-two">
              <label class="field">
                <span>Target coder</span>
                <select id="ho-coder">
                  ${Object.entries(coders).map(([cid, c]) => `<option value="${esc(cid)}"${cid !== s.coder ? " selected" : ""}>${esc(c.label)}</option>`).join("")}
                </select>
              </label>
              <label class="field">
                <span>Target machine</span>
                <select id="ho-worker">
                  ${workers.filter((w) => w.policy_eligible).map((w) => `<option value="${esc(w.worker_uid)}"${w.worker_uid === s.worker_uid ? " selected" : ""}>${esc(w.icon)} ${esc(w.name)}</option>`).join("")}
                </select>
              </label>
            </div>
            <label class="field">
              <span>Handoff instruction</span>
              <textarea id="ho-instruction" rows="2">Continue from saved checkpoint and evidence of ${esc(s.display_id)}. Preserve original session intact.</textarea>
            </label>
            <button type="submit" class="btn btn-primary">Create handoff session (held)</button>
          </form>
        </details>
        <div class="action-row-inline">
          <button type="button" class="btn btn-danger" id="sess-cancel-btn">Cancel demo session</button>
        </div>
      ` : ""}

      <h3>Staged argv preview (no shell concatenation)</h3>
      <pre>${esc(JSON.stringify(argvPreview))}</pre>
      <p class="cell-sub">Actual argv is constructed as a token array by the qualified adapter; no blanket approval bypass.</p>

      <h3>Session evidence &amp; event log (${s.events.length})</h3>
      <div class="kv-list">
        ${s.events.slice().reverse().map((ev) => `
          <div class="kv-item">
            <div><strong>${esc(ev.kind)}</strong> · <span class="cell-sub">${esc(ev.at)}</span></div>
            <div>${esc(ev.message)}</div>
          </div>
        `).join("")}
      </div>
    `, `Session ${s.display_id}`);

    const postOp = async (op, extra = {}) => {
      const r = await apiPost("/session-intents", {
        request_uid: nextReqUid("ses"),
        session_uid: s.session_uid,
        expected_revision: s.revision,
        operation: op,
        ...extra,
      });
      await refreshAndRender();
      if (op === "handoff" && r.ok && r.data.handoff_session) {
        announce(`Handoff session ${r.data.handoff_session.display_id} created`);
        openSessionDrawer(r.data.handoff_session.session_uid);
        return;
      }
      openSessionDrawer(s.session_uid);
      const fb = $("#session-feedback");
      if (fb) {
        fb.innerHTML = `<div class="${r.data.status === "held" ? "warning-box" : r.ok ? "callout" : "error-box"}"><strong>${esc(r.data.status)}</strong> (${esc(r.data.receipt_uid || "no receipt")}): ${esc(r.data.reason)}</div>`;
      }
      announce(r.data.reason || op);
    };

    $("#sess-auth-btn")?.addEventListener("click", () => openAuthDrawer(s.worker_uid, s.coder, s.session_uid));
    $("#sess-start-btn")?.addEventListener("click", () => postOp("resume", { instruction: s.purpose }));
    $("#sess-resume-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      postOp("resume", { instruction: $("#sess-resume-prompt").value.trim() });
    });
    $("#sess-queue-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      postOp("queue_followup", { instruction: $("#sess-queue-prompt").value.trim() });
    });
    $("#sess-pause-btn")?.addEventListener("click", () => postOp("pause_at_checkpoint"));
    $("#sess-turn-done-btn")?.addEventListener("click", async () => {
      await apiPost(`/preview/sessions/${encodeURIComponent(s.session_uid)}/complete-turn`, {});
      await refreshAndRender();
      openSessionDrawer(s.session_uid);
      announce("Simulated turn completed");
    });
    $("#sess-expire-btn")?.addEventListener("click", async () => {
      await apiPost("/auth-intents", {
        request_uid: nextReqUid("auth-exp"),
        worker_uid: s.worker_uid,
        coder: s.coder,
        method: "provider_account",
        action: "simulate_expire",
      });
      await refreshAndRender();
      openSessionDrawer(s.session_uid);
      announce("Simulated auth expiry recorded");
    });
    $("#sess-handoff-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      postOp("handoff", {
        target_coder: $("#ho-coder").value,
        target_worker: $("#ho-worker").value,
        instruction: $("#ho-instruction").value.trim(),
      });
    });
    $("#sess-cancel-btn")?.addEventListener("click", () => postOp("cancel"));
  }

  // --- Discovery Drawer (missing/unknown real identity) ---
  function openDiscoveryDrawer(discoveryUid) {
    const d = state.sessionsData?.discovered_unknown_work.find((x) => x.discovery_uid === discoveryUid);
    if (!d) return;
    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Session discovery · real identity unavailable</div>
          <h2 id="drawer-title">${esc(d.brief_code)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <div class="warning-box">
        <strong>Native session ID unknown:</strong> ${esc(d.reason)}
      </div>
      <div class="kv-list">
        <div class="kv-item"><strong>Project:</strong> ${esc(d.project_name)}</div>
        <div class="kv-item"><strong>Worker:</strong> ${esc(formatWorker(d.worker_uid))}</div>
        <div class="kv-item"><strong>Coder:</strong> Unknown</div>
        <div class="kv-item"><strong>Last observation:</strong> ${esc(d.observed_at)}</div>
      </div>
      <div class="action-row-inline">
        <button type="button" class="btn btn-primary" id="disc-new-from-ev">Continue from evidence instead</button>
      </div>
    `, `Discover ${d.brief_code}`);

    $("#disc-new-from-ev")?.addEventListener("click", () => {
      openStartWorkDrawer({
        project_uid: d.project_uid,
        brief_uid: d.brief_uid,
        brief_title: `${d.brief_code} · follow-on`,
        instruction: `Create a new bounded session from verified evidence for ${d.brief_code} (previous native session identity unavailable).`,
        coder: "auto",
        worker: d.worker_uid,
        permission_profile: "standard_coding",
        resolve_brief_follow_on: false,
      });
    });
  }

  // --- Machine Capabilities & Auth Drawers ---
  function openMachineAuthDrawer(workerUid) {
    const w = workerByUid(workerUid);
    if (!w) return;
    const coders = state.workersData.coders;

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Worker capabilities &amp; authentication · preview</div>
          <h2 id="drawer-title">${esc(w.icon)} ${esc(w.name)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <p class="cell-sub">Installed CLI versions default to unknown until qualified by the worker. Credentials stay on the worker or in Taisce; no passwords or API tokens are entered here.</p>
      <div class="kv-list">
        ${Object.entries(coders).map(([cid, meta]) => {
          const st = w.coders[cid];
          return `
            <div class="kv-item" style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
              <div>
                <strong>${esc(meta.label)}</strong>
                <div class="cell-sub">Auth: ${esc(authLabel(st.auth_status))} · Version: ${esc(st.installed_version)}</div>
                ${st.account_ref ? `<div class="cell-sub">Ref: <code>${esc(st.account_ref)}</code> ${st.auth_expires_at ? `· Expires: ${esc(st.auth_expires_at)}` : ""}</div>` : ""}
              </div>
              <button type="button" class="btn btn-secondary" data-open-auth="${esc(cid)}">
                ${st.auth_status === "verified_demo" ? "Manage auth" : "Sign in / verify"}
              </button>
            </div>
          `;
        }).join("")}
      </div>
    `, `Capabilities for ${w.name}`);

    $$("[data-open-auth]", $("#drawer")).forEach((btn) => {
      btn.addEventListener("click", () => openAuthDrawer(w.worker_uid, btn.dataset.openAuth, null));
    });
  }

  function openAuthDrawer(workerUid, coderId, returnSessionUid = null) {
    const w = workerByUid(workerUid);
    const meta = state.workersData.coders[coderId];
    const st = w.coders[coderId];

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Headless authentication · simulation (user-action hold)</div>
          <h2 id="drawer-title">${esc(meta.label)} on ${esc(w.icon)} ${esc(w.name)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      <div id="auth-feedback"></div>

      <div class="callout">
        <strong>Status: ${esc(authLabel(st.auth_status))}</strong>
        <p>Account reference: <code>${esc(st.account_ref || "None")}</code> · Expires: ${esc(st.auth_expires_at || "Unknown")}</p>
        <p>No password, API key, raw token, or live login URL/device code is ever requested or displayed here.</p>
      </div>

      <label class="field">
        <span>Authentication method</span>
        <select id="auth-method-select">
          <option value="provider_account">Provider account sign-in (worker-owned challenge)</option>
          <option value="vault_reference">Approved Taisce credential reference (no raw key)</option>
        </select>
      </label>

      <label class="field">
        <span>Non-secret account or Taisce reference label (optional)</span>
        <input id="auth-account-ref" type="text" value="${esc(st.account_ref || "")}" placeholder="e.g. taisce-ref:${esc(w.slug)}-${esc(coderId)}">
      </label>

      <div id="auth-guidance-box">
        <h3>Provider sign-in guidance</h3>
        <p>${esc(meta.auth_guidance)}</p>
        <pre>${esc(JSON.stringify(meta.login_argv))}</pre>
        <p><a href="${esc(meta.docs_url)}" target="_blank" rel="noopener noreferrer">Official provider documentation ↗</a></p>
      </div>

      <h3>Worker verification command</h3>
      <pre>${esc(JSON.stringify(meta.check_argv))}</pre>

      <div class="action-row-inline">
        <button type="button" class="btn btn-secondary" id="auth-hold-btn">Request private challenge (user-action hold)</button>
        <button type="button" class="btn btn-primary" id="auth-verify-demo-btn">Simulate verified sign-in (demo)</button>
        ${st.auth_status === "verified_demo" ? `<button type="button" class="btn btn-danger" id="auth-expire-demo-btn">Simulate expiry</button>` : ""}
        <button type="button" class="btn btn-secondary" id="auth-back-btn">Back</button>
      </div>
    `, `Authentication for ${meta.label} on ${w.name}`);

    $("#auth-method-select").addEventListener("change", (e) => {
      const box = $("#auth-guidance-box");
      if (e.target.value === "vault_reference") {
        box.innerHTML = `
          <h3>Approved Taisce credential reference</h3>
          <p>Reference an authorised Taisce credential on ${esc(w.name)}. Raw API keys never leave Taisce or enter Rialú UI, logs, or receipts.</p>
        `;
      } else {
        box.innerHTML = `
          <h3>Provider sign-in guidance</h3>
          <p>${esc(meta.auth_guidance)}</p>
          <pre>${esc(JSON.stringify(meta.login_argv))}</pre>
          <p><a href="${esc(meta.docs_url)}" target="_blank" rel="noopener noreferrer">Official provider documentation ↗</a></p>
        `;
      }
    });

    const submitAuth = async (action) => {
      const r = await apiPost("/auth-intents", {
        request_uid: nextReqUid("auth"),
        worker_uid: w.worker_uid,
        coder: coderId,
        method: $("#auth-method-select").value,
        account_ref: $("#auth-account-ref").value.trim() || undefined,
        action,
      });
      await refreshAndRender();
      if (action === "simulate_verify" && returnSessionUid) {
        announce(`Demo auth verified for ${meta.label} on ${w.name}`);
        openSessionDrawer(returnSessionUid);
        return;
      }
      openAuthDrawer(w.worker_uid, coderId, returnSessionUid);
      const fb = $("#auth-feedback");
      if (fb) {
        fb.innerHTML = `<div class="${r.data.status === "held" ? "warning-box" : "callout"}"><strong>${esc(r.data.status)}</strong> (${esc(r.data.receipt_uid)}): ${esc(r.data.reason)}</div>`;
      }
      announce(r.data.reason);
    };

    $("#auth-hold-btn").addEventListener("click", () => submitAuth("request_challenge"));
    $("#auth-verify-demo-btn").addEventListener("click", () => submitAuth("simulate_verify"));
    $("#auth-expire-demo-btn")?.addEventListener("click", () => submitAuth("simulate_expire"));
    $("#auth-back-btn").addEventListener("click", () => {
      if (returnSessionUid) openSessionDrawer(returnSessionUid);
      else openMachineAuthDrawer(w.worker_uid);
    });
  }

  // --- Settings, Scope & Real-Controls-Held Drawer ---
  function openSettingsDrawer() {
    const curPalette = document.documentElement.getAttribute("data-palette") || "system";
    const curScale = document.documentElement.getAttribute("data-text-scale") || "100";
    const curDensity = document.documentElement.getAttribute("data-density") || "comfortable";

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Display, scope &amp; operational boundaries</div>
          <h2 id="drawer-title">Settings &amp; preview controls</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      <label class="field">
        <span>Palette</span>
        <select id="set-palette">
          <option value="system"${curPalette === "system" ? " selected" : ""}>System (follows OS)</option>
          <option value="light"${curPalette === "light" ? " selected" : ""}>Light</option>
          <option value="dark"${curPalette === "dark" ? " selected" : ""}>Dark</option>
          <option value="paper"${curPalette === "paper" ? " selected" : ""}>Paper</option>
          <option value="contrast"${curPalette === "contrast" ? " selected" : ""}>Contrast (High contrast)</option>
        </select>
      </label>

      <div class="form-two">
        <label class="field">
          <span>Text size</span>
          <select id="set-text-scale">
            <option value="100"${curScale === "100" ? " selected" : ""}>100% (Default)</option>
            <option value="125"${curScale === "125" ? " selected" : ""}>125%</option>
            <option value="150"${curScale === "150" ? " selected" : ""}>150%</option>
            <option value="200"${curScale === "200" ? " selected" : ""}>200%</option>
          </select>
        </label>

        <label class="field">
          <span>Density</span>
          <select id="set-density">
            <option value="comfortable"${curDensity === "comfortable" ? " selected" : ""}>Comfortable</option>
            <option value="compact"${curDensity === "compact" ? " selected" : ""}>Compact</option>
          </select>
        </label>
      </div>

      <label class="field">
        <span>Server-enforced preview scope</span>
        <select id="set-scope">
          <option value="owner_preview"${state.activeScope === "owner_preview" ? " selected" : ""}>Owner preview (includes restricted canary)</option>
          <option value="restricted_contributor"${state.activeScope === "restricted_contributor" ? " selected" : ""}>Scoped contributor (restricted records withheld by server)</option>
        </select>
      </label>
      <p class="cell-sub">Scope is enforced on the disposable preview server across counts, lists, deep links, exports, and POST intents — never trusted to browser-side filtering.</p>

      <h3>Real production controls (visibly held)</h3>
      <div class="kv-list">
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Real owner approval &amp; policy grant</strong> — Requires independent RIALU-000-R5 / RIALU-008 authority.</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Live worker claim &amp; coder dispatch</strong> — Fake/demo adapter seam only in Wave 11.</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Live process/container cleanup (P04a)</strong> — Observation-only; no termination controls exposed.</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Production DB migration &amp; release</strong> — Existing v1 service untouched; parent RIALU-006 remains gated.</div>
      </div>

      <div class="action-row-inline">
        <button type="button" class="btn btn-danger" id="set-reset-btn">Reset disposable demo state</button>
      </div>
    `, "Settings");

    $("#set-palette").addEventListener("change", (e) => applyPalette(e.target.value, true));
    $("#set-text-scale").addEventListener("change", (e) => applyTextScale(e.target.value, true));
    $("#set-density").addEventListener("change", (e) => applyDensity(e.target.value, true));
    $("#set-scope").addEventListener("change", async (e) => {
      await apiPost("/preview/scope", { scope: e.target.value });
      state.projectFilter = "all";
      await refreshAndRender();
      announce(`Preview scope switched to ${e.target.value}`);
      closeDrawer();
    });
    $("#set-reset-btn").addEventListener("click", async () => {
      await apiPost("/preview/reset", {});
      await refreshAndRender();
      announce("Disposable demo state reset");
      closeDrawer();
    });
  }

  // --- Hash routing (deep links) ---
  async function handleHashRoute() {
    const raw = window.location.hash || "#/projects";
    const parts = raw.replace(/^#\/?/, "").split("/").filter(Boolean);
    const head = parts[0] || "projects";
    const arg = parts[1] ? decodeURIComponent(parts[1]) : null;

    if (head === "sessions") {
      state.mode = "sessions";
      state.sessionsTab = arg === "p04a" ? "p04a" : "sessions";
      render();
      if (arg && arg !== "p04a") openSessionDrawer(arg);
    } else if (head === "machines") {
      state.mode = "machines";
      render();
      if (arg) openMachineAuthDrawer(arg);
    } else if (head === "decisions") {
      state.mode = "projects";
      state.projectsTab = "decisions";
      render();
    } else if (head === "research" || head === "ideas") {
      state.mode = "projects";
      state.projectsTab = "research";
      render();
    } else if (head === "brief" && arg) {
      state.mode = "projects";
      render();
      await openBriefDrawer(arg);
    } else if (head === "decision" && arg) {
      state.mode = "projects";
      render();
      await openDecisionDrawer(arg);
    } else if (head === "project" && arg) {
      state.mode = "projects";
      render();
      await openProjectDrawer(arg);
    } else {
      state.mode = "projects";
      render();
    }
  }

  // --- Bootstrap ---
  async function init() {
    initPreferences();

    $$(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.mode = btn.dataset.nav;
        window.location.hash = `#/${state.mode}`;
        render();
      });
    });

    $("#brand-link").addEventListener("click", (e) => {
      e.preventDefault();
      state.mode = "projects";
      state.projectsTab = "attention";
      state.programme = "all";
      state.projectFilter = "all";
      state.search = "";
      $("#global-search").value = "";
      window.location.hash = "#/projects";
      refreshAndRender();
    });

    let searchTimer = null;
    $("#global-search").addEventListener("input", (e) => {
      state.search = e.target.value;
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(async () => {
        state.mode = "projects";
        if (state.search.trim()) state.projectsTab = "all";
        await refreshAndRender();
      }, 120);
    });

    $("#incoming-btn").addEventListener("click", openIncomingDrawer);
    $("#start-work-btn").addEventListener("click", () => openStartWorkDrawer());
    $("#settings-btn").addEventListener("click", openSettingsDrawer);

    $("#drawer-overlay").addEventListener("click", (e) => {
      if (e.target.id === "drawer-overlay") closeDrawer();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && state.drawerOpen) closeDrawer();
    });
    window.addEventListener("hashchange", handleHashRoute);

    await loadAllData();
    await handleHashRoute();
  }

  init();
})();
