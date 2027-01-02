/* Rialú Wave 13 Canonical Command Console & System Client (ops-preview/0.1)
 * Direct client of the unified W12 canonical /api/ops/ SQLite ledger backend
 * and Iris's /api/system/ read-only PortfolioReadService seam.
 *
 * Closes TULIP-DELTA-D1..D10 directly against canonical /api/ops/:
 * - D1 (A2): Observed `sessions` strictly separated from `simulated_sessions`
 * - D2: Structured canonical `scope` object & `X-Preview-Scope` transport
 * - D3: Canonical `/api/ops/portfolio` (`total_scoped_projects`, `attention_count`,
 *       `verdict` string, `next_action`, `evidence_refs[].evidence_ref`)
 * - D4: Strict ISO-8601 UTC `revisit_at`, `403`/`400`/`409` handling, A1 `reopen`
 * - D5: Atomic A3 follow-on via `POST /api/ops/review-intents` + standalone `/api/ops/work-intents`
 * - D6: `POST /api/ops/auth-intents` driving real `WorkerAuthStateMachine`
 * - D7: Canonical `/api/ops/portfolio/{projects,briefs}/`, `/api/ops/workspace-bridge/`,
 *       `/api/ops/sessions/<uid>/simulate-event`, `/api/ops/incoming`, `/api/ops/export`
 * - D8: Canonical `/api/ops/workers` (`flower`, `policy_excluded`, `coder_matrix`, `coder_manifests`, `planner_recommendation`)
 * - D9: Canonical `/api/ops/decisions` (`decisions`, `work_intents`, `corrections`)
 * - D10: Two primary modes (Command console default + 8-category System via `PortfolioReadService`)
 *
 * Zero reliance on `ux/rialu-006-ops/preview_api.py`, zero password inputs, zero CDN assets.
 */

(() => {
  "use strict";

  const STORAGE_KEYS = {
    palette: "rialu-ops-palette",
    textScale: "rialu-ops-text-scale",
    density: "rialu-ops-density",
    ideaDraftPrefix: "rialu-ops-idea-draft:",
  };

  const DISPOSITION_LABELS = {
    accept_bounded: "Accepted bounded scope (demo)",
    request_revision: "Revision requested (demo)",
    follow_on: "Follow-on linked (demo)",
    defer: "Deferred with revisit trigger (demo)",
    decline: "Declined acceptance (demo)",
    retain_block: "Block retained & review closed (demo)",
    reopen: "Reopened for review (demo)",
  };

  const REVIEW_STATE_LABELS = {
    accepted_demo: "Accepted bounded scope (demo)",
    declined_demo: "Declined acceptance (demo)",
    block_retained: "Block retained & review closed (demo)",
    revision_requested_demo: "Revision requested (demo)",
    follow_on_requested: "Follow-on linked (demo)",
    deferred: "Deferred with revisit trigger (demo)",
  };

  const state = {
    mode: "command", // command | system (ONLY two primary modes)
    commandTab: "attention", // attention | active | all | decisions | research
    systemCategory: "worklog", // worklog | projects | machines | deployments | sentinel | budget | mnemos | mcp
    systemData: {},
    programme: "all", // programme slug or "all"
    projectFilter: "all",
    search: "",
    allProjectsPageLimit: 25,
    openedGroups: new Set([
      "prj_rialu_001",
      "prj_aire_001",
      "prj_asm_core_001",
      "prj_aire_python_001",
      "prj_aire_studio_001",
      "prj_mini_aire_001",
      "prj_cothu_001",
      "prj_canary_restricted_001",
    ]),
    activeScope: "owner", // owner | restricted_contributor | assistant | viewer
    recProfile: "standard_coding",
    portfolio: null,
    portfolioFull: null,
    archivedIndex: null,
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

  function briefCode(briefUid) {
    return String(briefUid || "").toUpperCase().replaceAll("_", "-");
  }

  function normalizeRevisitIsoUtc(raw) {
    const s = String(raw || "").trim();
    if (!s) return "";
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return `${s}T00:00:00Z`;
    return s;
  }

  function scopeHeaders() {
    const h = { Accept: "application/json" };
    if (state.activeScope) h["X-Preview-Scope"] = state.activeScope;
    return h;
  }

  async function apiGet(path) {
    const res = await fetch(path, { headers: scopeHeaders() });
    const data = await res.json();
    return { ok: res.ok, status: res.status, data };
  }

  async function apiPost(path, payload) {
    const res = await fetch(path, {
      method: "POST",
      headers: { ...scopeHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    return { ok: res.ok, status: res.status, data };
  }

  // --- Canonical A2 session accessors (NEVER mix simulated into observed!) ---
  function getSimulatedSessions() {
    return state.sessionsData?.simulated_sessions || [];
  }

  function getObservedSessions() {
    return state.sessionsData?.sessions || [];
  }

  // --- Canonical helpers ---
  function programmeSlugMap() {
    const map = {};
    for (const pr of state.portfolioFull?.programmes || state.portfolio?.programmes || []) {
      map[pr.programme_uid] = pr.slug;
    }
    return map;
  }

  function projectNameMap() {
    const map = {};
    for (const p of state.portfolioFull?.projects || state.portfolio?.projects || []) {
      map[p.project_uid] = p.name;
    }
    return map;
  }

  function workerByUid(uid) {
    if (!uid || !state.workersData) return null;
    return state.workersData.workers.find((w) => w.worker_uid === uid || w.slug === uid) || null;
  }

  function formatWorker(uid) {
    const w = workerByUid(uid);
    if (!w) return "Unknown";
    return `${w.flower} ${w.name}`;
  }

  function coderManifest(coderId) {
    const manifests = state.workersData?.coder_manifests || state.sessionsData?.coder_manifests || {};
    return manifests[coderId] || null;
  }

  function formatCoder(coderId) {
    if (coderId === "auto") return "Auto — recommend";
    if (!coderId || coderId === "unknown") return "Unknown";
    const m = coderManifest(coderId);
    return m?.display_name || coderId;
  }

  function authLabel(authStatus) {
    const map = {
      verified_demo: "Demo verified",
      unverified: "Not verified",
      not_verified: "Not verified",
      expired: "Expired — user action required",
      revoked: "Revoked — user action required",
      challenge_pending: "Held — awaiting user sign-in",
      held_user_action: "Held — awaiting user sign-in",
    };
    return map[authStatus] || "Unknown";
  }

  function verdictClassification(brief) {
    const rawV = String(brief.verdict || "UNKNOWN").toUpperCase();
    const admissible = Boolean(brief.next_action?.admissible_for_accept);
    const failed = (brief.failed_gates || []).length > 0;
    if (failed || rawV === "FAILED" || rawV === "WITHHELD") return "failed_withheld";
    if (rawV === "BLOCKED") return "blocked";
    if (rawV === "UNVERIFIED" || rawV === "CONFLICTING" || rawV === "UNKNOWN" || brief.source_mismatch) return "unverified";
    if (rawV.includes("OFFLINE") || rawV.includes("BOUNDED") || rawV.includes("ENGINEERING")) return "pass_offline_scope";
    if (admissible) return "pass_bounded";
    return "unverified";
  }

  function isBriefResolvedDemo(brief) {
    if (brief.is_archived || brief.needs_attention) return false;
    const rs = String(brief.review_state || "");
    return Boolean(brief.last_decision_receipt_uid) && !["reopened", "reopened_revisit_due", "no_action_needed"].includes(rs);
  }

  function briefDispositionLabel(brief) {
    return REVIEW_STATE_LABELS[brief.review_state] || brief.review_state || "Reviewed (demo)";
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
    const cls = verdictClassification(b);
    if (isBriefResolvedDemo(b)) {
      return `<span class="status-pill tone-ok"><span aria-hidden="true">✓</span> ${esc(briefDispositionLabel(b))}</span>`;
    }
    if (cls === "failed_withheld" || cls === "blocked") {
      return `<span class="status-pill tone-err"><span aria-hidden="true">!</span> ${esc(b.verdict)}</span>`;
    }
    if (cls === "unverified") {
      return `<span class="status-pill tone-warn"><span aria-hidden="true">⚠</span> ${esc(b.verdict)}</span>`;
    }
    if (b.execution_observation?.state === "reported_running") {
      return `<span class="status-pill tone-info"><span aria-hidden="true">●</span> Reported running</span>`;
    }
    if (b.needs_attention) {
      return `<span class="status-pill tone-warn"><span aria-hidden="true">●</span> ${esc(b.verdict || "Needs action")}</span>`;
    }
    return `<span class="status-pill tone-muted"><span aria-hidden="true">○</span> ${esc(b.verdict || b.review_state)}</span>`;
  }

  // --- Preferences (5 Palettes, Text Scale, Density) ---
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

  // --- Data loading directly from canonical `/api/ops/*` ---
  async function loadAllData() {
    const qs = new URLSearchParams({ view: "all" });
    if (state.programme && state.programme !== "all") qs.set("programme_uid", state.programme);
    if (state.projectFilter && state.projectFilter !== "all") qs.set("project_uid", state.projectFilter);
    if (state.search.trim()) qs.set("q", state.search.trim());

    const [port, portFull, archIdx, sess, wrk, dec, ideas, res, p04a, inc] = await Promise.all([
      apiGet(`/api/ops/portfolio?${qs.toString()}`),
      apiGet("/api/ops/portfolio?view=all"),
      apiGet("/api/ops/portfolio?view=index"),
      apiGet("/api/ops/sessions"),
      apiGet(`/api/ops/workers?profile=${encodeURIComponent(state.recProfile)}`),
      apiGet("/api/ops/decisions"),
      apiGet("/api/ops/workspace-bridge/ideas"),
      apiGet("/api/ops/workspace-bridge/research"),
      apiGet("/api/ops/workspace-bridge/p04a"),
      apiGet("/api/ops/incoming"),
    ]);

    state.portfolio = port.data;
    state.portfolioFull = portFull.data;
    state.archivedIndex = archIdx.data;
    state.sessionsData = sess.data;
    state.workersData = wrk.data;
    state.decisionsData = dec.data;
    state.ideasData = ideas.data;
    state.researchData = res.data;
    state.p04aData = p04a.data;
    state.incomingData = inc.data;

    const scopeObj = portFull.data?.scope || {};
    const scopeRole = scopeObj.actor_role || "owner";
    const scopeLabel = scopeRole === "owner" ? "Owner preview" : `Scoped contributor (${scopeRole})`;

    $("#incoming-count").textContent = String((inc.data?.handoffs || []).length);
    $("#footer-scope").textContent = `Scope: ${scopeLabel} (${scopeObj.selected || state.activeScope}) · ${portFull.data?.contract_version || "ops-preview/0.1"}`;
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
    $("#drawer").innerHTML = "";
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

  // --- Render dispatcher (strictly two primary modes: Command console | System) ---
  function render() {
    $$(".nav-btn").forEach((btn) => {
      const isActive = btn.dataset.nav === state.mode;
      btn.classList.toggle("active", isActive);
      if (isActive) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    if (state.mode === "system") {
      window.RialuSystemViews.renderSystemMode($("#view-root"), {
        state,
        apiGet,
        apiPost,
        announce,
        render,
        openMachineAuthDrawer,
      });
    } else {
      renderCommandConsoleView();
    }
  }

  // --- Active & Ready Sub-Tab inside Command Console ---
  function renderActiveAndReadyHtml(runningProjects) {
    const simSessions = getSimulatedSessions();
    const observedSessions = getObservedSessions();
    const heldIntents = state.sessionsData?.work_intents || [];
    const projNames = projectNameMap();
    const p04a = state.p04aData || { alerts: [], unresolved_count: 0, coverage_summary: { fresh_hosts: [] } };
    const cov = p04a.coverage_summary || { fresh_hosts: [] };

    const runningGroupsHtml = runningProjects.map((p) => {
      const visibleBriefs = (p.briefs || []).filter(
        (b) => !b.is_archived && (b.execution_observation?.state === "reported_running" || b.review_state === "ready")
      );
      return renderProjectGroupHtml(p, visibleBriefs);
    }).join("");

    return `
      <div class="section-label">
        <span>In-progress &amp; ready briefs</span>
        <span>Deployment &amp; execution host tracked separately</span>
      </div>
      ${runningGroupsHtml ? `
        <div class="grid-hdr" aria-hidden="true">
          <div>Project / brief</div><div>Work &amp; evidence</div><div>Execution host</div><div>Status / action</div>
        </div>
        ${runningGroupsHtml}
      ` : '<div class="empty-box">No in-progress or ready briefs in current filter.</div>'}

      <div class="section-label">
        <span>Simulated preview sessions (${simSessions.length}) · exact coder, native ID, worker &amp; worktree</span>
        <span>simulated_mixed_into_real = ${String(Boolean(state.sessionsData?.simulated_mixed_into_real))} · MCode headless resume held</span>
      </div>
      <div class="data-hdr" aria-hidden="true">
        <div>Project / brief</div><div>Coder &amp; machine</div><div>Session state &amp; auth</div><div>Action</div>
      </div>
      ${simSessions.map((s) => `
        <div class="data-row" data-session-uid="${esc(s.session_uid)}">
          <div>
            <button type="button" class="link-btn" data-open-session="${esc(s.session_uid)}">${esc(briefCode(s.brief_uid))}</button>
            <div class="cell-sub">${esc(projNames[s.project_uid] || s.project_uid)} · ${esc(s.display_id || s.session_uid)} · Native: ${esc(s.native_session_ref || "Not created")}</div>
          </div>
          <div>
            <div>${esc(formatCoder(s.coder))} · ${esc(formatWorker(s.worker_uid))}</div>
            <div class="cell-sub">Profile: ${esc(s.permission_profile || "standard_coding")} · Rev ${s.revision}</div>
          </div>
          <div>
            ${sessionStateBadge(s.state)}
            <div class="cell-sub">Auth: ${esc(authLabel(s.auth_state))}</div>
          </div>
          <div>
            <button type="button" class="btn btn-primary btn-action-row" data-open-session="${esc(s.session_uid)}">
              ${s.state === "auth_required" ? "Sign in →" : s.state === "waiting_instruction" || s.state === "paused" ? "Resume / inspect →" : s.state === "ready_demo" ? "Launch demo →" : "Open session →"}
            </button>
          </div>
        </div>
      `).join("")}

      <div class="section-label">
        <span>Observed real-equivalent sessions (${observedSessions.length}) · separated from simulated list (A2)</span>
        <span>Unknown native ID stays null — never inferred or resumed as latest</span>
      </div>
      ${observedSessions.map((obs) => `
        <div class="data-row" data-observed-session="${esc(obs.session_uid)}">
          <div>
            <strong>${esc(briefCode(obs.brief_uid))}</strong>
            <div class="cell-sub">${esc(projNames[obs.project_uid] || obs.project_uid)} · Observed ${esc(obs.observed_at || "unknown")}</div>
          </div>
          <div>
            <div>${esc(formatCoder(obs.coder))} · ${esc(formatWorker(obs.worker_uid))}</div>
            <div class="cell-sub">Native session ID: <code>${esc(obs.native_session_ref || "null (unknown)")}</code></div>
          </div>
          <div>
            <span class="status-pill ${obs.native_session_ref ? "tone-info" : "tone-muted"}">
              ${obs.native_session_ref ? "Observed (attested ID)" : "? Real identity unavailable"}
            </span>
          </div>
          <div>
            <button type="button" class="btn btn-secondary" data-discover="${esc(obs.session_uid)}">Inspect observed</button>
          </div>
        </div>
      `).join("")}

      <div class="section-label">
        <span>Held work intents &amp; SQLite receipts (${heldIntents.length})</span>
        <span>authority_conferred = 0 · dispatch_performed = false</span>
      </div>
      ${heldIntents.length ? heldIntents.map((wi) => `
        <div class="data-row">
          <div>
            <strong>${esc(briefCode(wi.brief_uid || "unassigned"))}</strong>
            <div class="cell-sub">${esc(wi.receipt_uid)} · ${esc(projNames[wi.project_uid] || wi.project_uid || "Unassigned draft")}</div>
          </div>
          <div>
            <div>${esc(formatCoder(wi.coder))} · ${esc(formatWorker(wi.worker))}</div>
            <div class="cell-sub">${esc(wi.permission_profile)}</div>
          </div>
          <div>
            <span class="status-pill tone-held"><span aria-hidden="true">◆</span> Held</span>
            <div class="cell-sub">${esc(wi.hold_reason || "Held pending independent authority.")}</div>
          </div>
          <div>
            <span class="cell-sub"><code>${esc(wi.intent_uid)}</code></span>
          </div>
        </div>
      `).join("") : '<div class="empty-box">No new work intents submitted yet. Use + Start work or a brief follow-on to preview a held work intent.</div>'}

      <div class="section-label">
        <span>P04a potentially abandoned workloads (${p04a.unresolved_count} unresolved · observation-only)</span>
        <span>Coverage: ${(cov.fresh_hosts || []).length} fresh · Lava stale · Rose excluded · zero cleanup exposed</span>
      </div>
      ${(p04a.alerts || []).map((a) => `
        <div class="data-row">
          <div>
            <strong>${esc(a.title)}</strong>
            <div class="cell-sub">${esc(a.project_name)} · ${esc(a.workload_type)} · ${esc(a.coverage_note)}</div>
          </div>
          <div>
            <div>${esc(formatWorker(a.worker_uid))}</div>
            <div class="cell-sub">RAM: ${a.resources?.ram_gb ?? "?"} GB · Children: ${a.resources?.child_processes ?? "?"}</div>
          </div>
          <div>
            <span class="status-pill ${a.review_state === "unresolved" ? "tone-warn" : "tone-ok"}">
              ${esc(String(a.review_state || "unresolved").replaceAll("_", " "))}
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
  }

  // --- Command Console View (Default Primary Mode) ---
  function renderCommandConsoleView() {
    const port = state.portfolio;
    const portFull = state.portfolioFull;
    const dec = state.decisionsData;
    const ideas = state.ideasData;
    const research = state.researchData;
    const simSessions = getSimulatedSessions();
    const prgSlugs = programmeSlugMap();
    const root = $("#view-root");

    const projects = port.projects || [];
    const allOptions = (portFull.projects || [])
      .map((p) => ({
        project_uid: p.project_uid,
        name: p.name,
        programme_slug: prgSlugs[p.programme_uid] || p.programme_uid,
      }))
      .filter((p) => state.programme === "all" || p.programme_slug === state.programme);

    const attentionProjects = projects.filter((p) =>
      (p.briefs || []).some((b) => !b.is_archived && b.needs_attention)
    );
    const runningProjects = projects.filter((p) =>
      (p.briefs || []).some((b) => !b.is_archived && b.execution_observation?.state === "reported_running")
    );
    const archivedBriefs = (state.archivedIndex?.projects || []).flatMap((p) =>
      (p.briefs || []).map((b) => ({ project: p, brief: b }))
    );

    const runningCount = runningProjects.reduce(
      (acc, p) => acc + (p.briefs || []).filter((b) => !b.is_archived && b.execution_observation?.state === "reported_running").length,
      0
    );

    const tabItems = [
      ["attention", "Action queue", port.attention_count],
      ["active", "Active & ready", runningCount + simSessions.length],
      ["all", "All work", projects.length],
      ["decisions", "Decisions", (dec.decisions || []).length],
      ["research", "Ideas & Research", (ideas.ideas || []).length + (research.investigations || []).length],
    ];

    const cov = portFull.coverage || {};
    const verifiedCount = (portFull.projects || []).filter((p) => p.scan_status === "scanned").length;
    const unscannedCount = (portFull.projects || []).length - verifiedCount;

    let bodyHtml = "";
    if (state.commandTab === "decisions") {
      bodyHtml = renderDecisionsTabHtml();
    } else if (state.commandTab === "research") {
      bodyHtml = renderIdeasResearchTabHtml();
    } else if (state.commandTab === "active") {
      bodyHtml = renderActiveAndReadyHtml(runningProjects);
    } else {
      let chosen = state.commandTab === "attention"
        ? attentionProjects
        : [...projects].sort((a, b) => {
            const aAtt = (a.briefs || []).some((x) => !x.is_archived && x.needs_attention) ? 1 : 0;
            const bAtt = (b.briefs || []).some((x) => !x.is_archived && x.needs_attention) ? 1 : 0;
            if (bAtt !== aAtt) return bAtt - aAtt;
            const aHas = (a.briefs || []).length ? 1 : 0;
            const bHas = (b.briefs || []).length ? 1 : 0;
            if (bHas !== aHas) return bHas - aHas;
            return a.name.localeCompare(b.name);
          });

      const totalChosen = chosen.length;
      const truncated = state.commandTab === "all" && totalChosen > state.allProjectsPageLimit;
      if (truncated) {
        chosen = chosen.slice(0, state.allProjectsPageLimit);
      }

      const groupsHtml = chosen.map((p) => {
        const visibleBriefs = (p.briefs || []).filter((b) => {
          if (b.is_archived) return false;
          if (state.commandTab === "attention") return Boolean(b.needs_attention);
          return true;
        });
        return renderProjectGroupHtml(p, visibleBriefs);
      }).join("");

      const archiveBlock = state.commandTab === "all" && archivedBriefs.length ? `
        <div class="section-label">
          <span>Historical brief index · ${archivedBriefs.length} archived document(s) · not active runs</span>
          <span>Immutable provenance retained</span>
        </div>
        ${archivedBriefs.map(({ project, brief }) => renderBriefRowHtml(project, brief)).join("")}
      ` : "";

      bodyHtml = `
        <div class="grid-hdr" aria-hidden="true">
          <div>Project / brief</div>
          <div>Work &amp; evidence</div>
          <div>Execution host</div>
          <div>Status / action</div>
        </div>
        ${groupsHtml || '<div class="empty-box">No matching items in this view. Try switching to All work or clearing filters.</div>'}
        ${truncated ? `
          <div class="panel-footer">
            <span>Showing ${chosen.length} of ${totalChosen} scoped OPS-ledger fixture projects (unscanned marked unknown, never fake inactive).</span>
            <div class="action-row-inline" style="margin:0;">
              <button type="button" class="btn btn-secondary" id="load-more-projects">Show 50 more</button>
              <button type="button" class="btn btn-secondary" id="load-all-projects">Show all ${totalChosen}</button>
            </div>
          </div>
        ` : ""}
        ${archiveBlock}
      `;
    }

    root.innerHTML = `
      <div class="page-heading">
        <div>
          <h1>Command console</h1>
          <p class="page-subtitle">
            <strong>${portFull.attention_count}</strong> unresolved brief action${portFull.attention_count === 1 ? "" : "s"}
            · ${portFull.total_scoped_projects} scoped projects
            · <span title="Primary deployment target is tracked separately from per-run execution host">Deployment &amp; execution separate</span>
          </p>
        </div>
        <div class="scope-controls">
          <label class="sr-only" for="programme-filter">Programme</label>
          <select id="programme-filter" class="scope-select" aria-label="Programme">
            <option value="all"${state.programme === "all" ? " selected" : ""}>All programmes</option>
            ${(portFull.programmes || []).map((pr) => `<option value="${esc(pr.slug)}"${state.programme === pr.slug ? " selected" : ""}>${esc(pr.name)}</option>`).join("")}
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
          <strong>Data coverage:</strong> ${verifiedCount} scanned · ${unscannedCount} unscanned in window
          (${esc(cov.completeness || "complete")} · synthetic OPS SQLite ledger).
        </span>
        <span><strong>Contract:</strong> ${esc(portFull.contract_version)} · canonical <code>/api/ops/*</code> · <button type="button" class="link-btn" id="jump-system-link">Open System registers →</button></span>
      </div>

      <section class="panel" aria-label="Command console workspace">
        <div class="tabs" role="tablist" aria-label="Command console views">
          ${tabItems.map(([id, label, count]) => `
            <button
              type="button"
              role="tab"
              aria-selected="${state.commandTab === id ? "true" : "false"}"
              class="tab-btn${state.commandTab === id ? " on" : ""}"
              data-command-tab="${id}"
            >
              ${esc(label)} <span class="badge-count">${count}</span>
            </button>
          `).join("")}
        </div>
        ${bodyHtml}
        <div class="panel-footer">
          <span>Counts reflect scoped brief actions (${portFull.attention_count}), not project totals (${portFull.total_scoped_projects}).</span>
          <span>Single W12 SQLite ledger · simulated decisions only · original scientific verdicts immutable</span>
        </div>
      </section>
    `;

    // Bind events
    $("#jump-system-link", root)?.addEventListener("click", () => {
      state.mode = "system";
      window.location.hash = `#/system/${state.systemCategory}`;
      render();
    });

    $("#programme-filter", root).addEventListener("change", async (e) => {
      state.programme = e.target.value;
      state.projectFilter = "all";
      await refreshAndRender();
      announce(`Filtered to programme ${state.programme}`);
    });

    $("#project-filter", root).addEventListener("change", async (e) => {
      state.projectFilter = e.target.value;
      if (state.projectFilter !== "all") {
        state.openedGroups.add(state.projectFilter);
        state.commandTab = "all";
      }
      await refreshAndRender();
      announce("Updated project filter");
    });

    $$("[data-command-tab]", root).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.commandTab = btn.dataset.commandTab;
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
    $$("[data-open-session]", root).forEach((btn) => {
      btn.addEventListener("click", () => openSessionDrawer(btn.dataset.openSession));
    });
    $$("[data-discover]", root).forEach((btn) => {
      btn.addEventListener("click", () => openDiscoveryDrawer(btn.dataset.discover));
    });
    $$("[data-p04a-ack]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost(`/api/ops/workspace-bridge/p04a/${encodeURIComponent(btn.dataset.p04aAck)}/review`, { disposition: "acknowledge" });
        await refreshAndRender();
        announce("P04a finding acknowledged in demo preview");
      });
    });
    $$("[data-p04a-exp]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost(`/api/ops/workspace-bridge/p04a/${encodeURIComponent(btn.dataset.p04aExp)}/review`, {
          disposition: "expected_work",
          expected_until: "2027-01-02T12:00:00Z",
        });
        await refreshAndRender();
        announce("P04a finding marked expected work for 24h in demo preview");
      });
    });
    $$("[data-p04a-reopen]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost(`/api/ops/workspace-bridge/p04a/${encodeURIComponent(btn.dataset.p04aReopen)}/review`, { disposition: "reopen" });
        await refreshAndRender();
        announce("P04a finding reopened");
      });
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
    const prgSlugs = programmeSlugMap();
    const isOpen =
      state.openedGroups.has(project.project_uid) ||
      state.projectFilter !== "all" ||
      Boolean(state.search.trim());
    const actionCount = visibleBriefs.filter((b) => b.needs_attention).length;
    const hosts = [...new Set(visibleBriefs.map((b) => b.execution_observation?.worker_uid).filter(Boolean))]
      .map(formatWorker)
      .join(" · ");
    const briefSummary = visibleBriefs.length
      ? visibleBriefs.slice(0, 2).map((b) => briefCode(b.brief_uid)).join(", ") + (visibleBriefs.length > 2 ? ` +${visibleBriefs.length - 2}` : "")
      : project.scan_status !== "scanned"
      ? "Not scanned in current window (status unknown)"
      : "No active briefs in this view";

    const statusLine = actionCount
      ? `<span class="status-pill tone-warn"><span aria-hidden="true">●</span> ${actionCount} action${actionCount === 1 ? "" : "s"} needed</span>`
      : project.scan_status !== "scanned"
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
            <div class="cell-sub">${esc(prgSlugs[project.programme_uid] || project.programme_uid)} · ${esc(String(project.phase || "development").replaceAll("_", " "))}</div>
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
          <div class="cell-sub">Deployment: ${esc(project.deployment?.target || "none")} (${esc(project.deployment?.state || "none")})</div>
          <div class="cell-sub">Primary host: ${project.primary_worker_uid ? esc(formatWorker(project.primary_worker_uid)) : "None assigned"}</div>
          <div class="cell-sub">Scan: ${esc(project.scan_status || "unknown")}</div>
        </div>
      </details>
    `;
  }

  function renderBriefRowHtml(project, brief) {
    const needsAction = !brief.is_archived && Boolean(brief.needs_attention);
    const resolvedDemo = isBriefResolvedDemo(brief);
    const ev = brief.evidence_refs?.[0];
    const execHost = brief.execution_observation?.worker_uid
      ? formatWorker(brief.execution_observation.worker_uid)
      : "Unknown";
    const actionText = brief.next_action?.label || "Review & decide";
    const code = briefCode(brief.brief_uid);

    return `
      <div class="brief-row" data-brief-uid="${esc(brief.brief_uid)}">
        <div>
          <button type="button" class="link-btn" data-open-brief="${esc(brief.brief_uid)}">${esc(code)}</button>
          <div class="cell-sub">${esc(brief.execution_observation?.state || "Observed state unknown")}</div>
        </div>
        <div>
          <div><strong>${esc(brief.title)}</strong></div>
          <div class="cell-sub">
            Evidence (${esc(ev?.classification || "unverified")}): ${esc(ev?.source || "Unknown")}
            ${brief.next_action?.reason ? ` · ${esc(brief.next_action.reason)}` : ""}
          </div>
        </div>
        <div>
          <div>${esc(execHost)}</div>
          <div class="cell-sub">${brief.execution_observation?.observed_at ? esc(String(brief.execution_observation.observed_at).slice(11, 16) + " UTC") : "Time unknown"}</div>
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
    const events = (state.decisionsData?.decisions || []).slice().reverse();
    const projNames = projectNameMap();
    const intentReceipts = {};
    for (const wi of state.decisionsData?.work_intents || []) {
      intentReceipts[wi.intent_uid] = wi.receipt_uid;
    }

    if (!events.length) {
      return `
        <div class="section-label">
          <span>Immutable decision history · single W12 SQLite ledger</span>
          <span>Original scientific verdicts are never modified</span>
        </div>
        <div class="empty-box">
          No simulated decisions recorded yet. Click any contextual action button in Action queue to record a bounded demo disposition.
        </div>
      `;
    }
    return `
      <div class="section-label">
        <span>Immutable decision history (${events.length} event${events.length === 1 ? "" : "s"}) · W12 SQLite ledger</span>
        <span>Reopen appends a new event · authority_conferred = 0</span>
      </div>
      <div class="data-hdr" aria-hidden="true">
        <div>Brief / receipt</div><div>Disposition &amp; ledger state</div><div>Note / follow-on</div><div>Action</div>
      </div>
      ${events.map((d) => {
        const linkedReceipt = d.linked_intent_uid ? intentReceipts[d.linked_intent_uid] : null;
        return `
          <div class="data-row">
            <div>
              <strong>${esc(briefCode(d.brief_uid))}</strong>
              <div class="cell-sub">${esc(projNames[d.project_uid] || d.project_uid)} · <code>${esc(d.receipt_uid)}</code></div>
            </div>
            <div>
              <span class="status-pill ${d.disposition === "reopen" ? "tone-info" : "tone-ok"}">
                ${esc(DISPOSITION_LABELS[d.disposition] || d.disposition)}
              </span>
              <div class="cell-sub">DEC-001 state: ${esc(d.dec001_state || "proposal")} · authority_conferred: 0</div>
            </div>
            <div>
              <div>${esc(d.note || "No note supplied")}</div>
              <div class="cell-sub">
                ${d.revisit_at ? `Revisit: ${esc(d.revisit_at)} · ` : ""}
                ${linkedReceipt ? `Linked intent: ${esc(linkedReceipt)} · ` : ""}
                ${esc(d.recorded_at_utc)}
              </div>
            </div>
            <div>
              <button type="button" class="btn btn-secondary" data-open-decision="${esc(d.brief_uid)}">
                View / reopen
              </button>
            </div>
          </div>
        `;
      }).join("")}
    `;
  }

  function renderIdeasResearchTabHtml() {
    const ideas = state.ideasData?.ideas || [];
    const investigations = state.researchData?.investigations || [];
    const scopeParam = encodeURIComponent(state.activeScope || "owner");
    let savedDraft = "";
    try {
      savedDraft = localStorage.getItem(STORAGE_KEYS.ideaDraftPrefix + state.activeScope) || "";
    } catch {}

    return `
      <div class="section-label">
        <span>Preserved UX-001 workflows: Ideas capture &amp; Research notebooks</span>
        <div class="action-row-inline" style="margin:0;">
          <a class="btn btn-secondary" href="/api/ops/export?format=json&amp;scope=${scopeParam}" download="rialu-scoped-export.json">Export scoped JSON</a>
          <a class="btn btn-secondary" href="/api/ops/export?format=md&amp;scope=${scopeParam}" download="rialu-scoped-export.md">Export scoped Markdown</a>
        </div>
      </div>
      <div class="two-col">
        <div class="sub-card">
          <h2>Ideas (one-sentence capture)</h2>
          <p class="cell-sub">Capture an idea without forced title, project, repository, or launch. Persisted to the W12 SQLite ledger.</p>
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
          <h2>Research notebooks (W9 bridge)</h2>
          <p class="cell-sub">Hypotheses, cross-assistant contributions, contradictions, and scientific status from the canonical W9 bridge.</p>
          ${investigations.map((inv) => `
            <article class="kv-item">
              <h3>${esc(inv.working_title || inv.investigation_uid)}</h3>
              <div class="cell-sub">${esc(inv.programme_uid || "research")} · Scientific status: ${esc(inv.scientific_status || "unknown")}</div>
              <p><strong>Question:</strong> ${esc(inv.question || "")}</p>
              ${(inv.contributions || []).length ? `
                <div class="warning-box">
                  <strong>Contributions:</strong>
                  ${(inv.contributions || []).map((c) => esc(c.claim_summary || "")).join(" · ")}
                </div>
              ` : ""}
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
      const res = await apiPost("/api/ops/workspace-bridge/ideas", { action: "create", sentence });
      if (res.ok) {
        try { localStorage.removeItem(STORAGE_KEYS.ideaDraftPrefix + state.activeScope); } catch {}
        await refreshAndRender();
        announce("Idea saved to W12 SQLite ledger");
      }
    });
    $$("[data-idea-defer]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost("/api/ops/workspace-bridge/ideas", { action: "defer", idea_uid: btn.dataset.ideaDefer, reason: "Deferred in preview" });
        await refreshAndRender();
        announce("Idea deferred");
      });
    });
    $$("[data-idea-reopen]", root).forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiPost("/api/ops/workspace-bridge/ideas", { action: "reopen", idea_uid: btn.dataset.ideaReopen });
        await refreshAndRender();
        announce("Idea reopened");
      });
    });
  }

  // --- Decision Drawer (Direct Canonical `/api/ops/portfolio/briefs/<uid>` & `/api/ops/review-intents`) ---
  async function openDecisionDrawer(briefUid) {
    const res = await apiGet(`/api/ops/portfolio/briefs/${encodeURIComponent(briefUid)}`);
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

    const { project, brief, decision_history: history = [], linked_work_intents: linkedIntents = [] } = res.data;
    const ev = brief.evidence_refs?.[0];
    const code = briefCode(brief.brief_uid);
    const cls = verdictClassification(brief);
    const isResolved = isBriefResolvedDemo(brief);
    const canAccept = Boolean(brief.next_action?.admissible_for_accept);
    const isBlockedOrFailed = ["failed_withheld", "blocked", "unverified"].includes(cls);
    const boundaryWarning = canAccept
      ? "Offline/synthetic engineering pass only; accepting bounded demo scope NEVER clears downstream gates (live authority, Timire dispatch, RIALU-008, migration, or production release)."
      : ((brief.next_action?.blocking_reasons || []).join(" ") || "Failed, blocked, conflicting, or unverified evidence cannot be scientifically accepted.");

    const intentReceiptByUid = {};
    for (const wi of linkedIntents) intentReceiptByUid[wi.intent_uid] = wi.receipt_uid;

    const historyHtml = history.length ? `
      <h3>Immutable decision history (${history.length})</h3>
      <div class="kv-list">
        ${history.slice().reverse().map((h) => `
          <div class="kv-item">
            <div><strong>${esc(DISPOSITION_LABELS[h.disposition] || h.disposition)}</strong> · <code>${esc(h.receipt_uid)}</code></div>
            <div class="cell-sub">
              ${esc(h.note || "No note")}
              ${h.revisit_at ? ` · Revisit: ${esc(h.revisit_at)}` : ""}
              ${h.linked_intent_uid && intentReceiptByUid[h.linked_intent_uid] ? ` · Linked intent: <code>${esc(intentReceiptByUid[h.linked_intent_uid])}</code>` : ""}
            </div>
            <div class="cell-sub">Original verdict unchanged: ${esc(brief.verdict)} · authority_conferred: 0 · ${esc(h.recorded_at_utc)}</div>
          </div>
        `).join("")}
      </div>
    ` : "";

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Decision review · canonical W12 SQLite ledger (authority_conferred = 0)</div>
          <h2 id="drawer-title">${esc(code)} — ${esc(brief.title)}</h2>
          <div class="cell-sub">${esc(project.name)} · Execution host: ${esc(formatWorker(brief.execution_observation?.worker_uid))} · Rev ${brief.revision}</div>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      <div class="callout">
        <strong>Scientific / engineering verdict (immutable): ${esc(brief.verdict)}</strong>
        <p>Observed execution: ${esc(brief.execution_observation?.state || "Unknown")}</p>
        ${ev ? `<p>Evidence (${esc(ev.classification)}): ${esc(ev.summary)}<br>Ref: <code>${esc(ev.ref || ev.evidence_ref)}</code> · Commit: <code>${esc(String(ev.commit || "unrecorded").slice(0, 10))}</code> · Checked: ${esc(ev.last_checked || "unknown")}</p>` : ""}
      </div>

      <div class="warning-box">
        <strong>Scope boundary:</strong> ${esc(boundaryWarning)}
      </div>

      <div id="decision-feedback"></div>

      ${isResolved ? `
        <div class="callout">
          <strong>Current demo disposition: ${esc(briefDispositionLabel(brief))}</strong>
          <p>The original scientific verdict remains unchanged. Reopening appends a new immutable A1 event.</p>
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
            <span>Revisit trigger date (ISO UTC normalized for Defer)</span>
            <input id="decision-revisit" type="text" placeholder="2027-01-08" value="2027-01-08">
          </label>
          <div class="action-stack">
            ${canAccept ? `
              <button type="button" class="btn btn-primary" id="btn-accept">
                ${cls === "pass_offline_scope" ? "Accept offline scope only (demo)" : `Accept bounded scope (demo)`}
              </button>
            ` : `
              <div class="error-box" id="accept-blocked-notice">
                <strong>Acceptance unavailable:</strong> Failed, blocked, or unverified outcomes cannot be accepted or relabelled. Use a corrective follow-on, defer, or retain block.
              </div>
            `}
            <button type="button" class="btn ${isBlockedOrFailed ? "btn-primary" : "btn-secondary"}" id="btn-follow-on">
              ${isBlockedOrFailed ? "Start corrective follow-on (atomic A3)" : "Request revision / follow-on (atomic A3)"}
            </button>
            <button type="button" class="btn btn-secondary" id="btn-defer">Defer with revisit trigger (demo)</button>
            <button type="button" class="btn btn-secondary" id="btn-decline-or-block">
              ${isBlockedOrFailed ? "Retain block &amp; close review (demo)" : "Decline acceptance (demo)"}
            </button>
          </div>
        </form>
      `}

      ${historyHtml}
      <p class="cell-sub">Canonical offline OPS ledger only. Recording a demo disposition never grants real authority, never edits Git, and never dispatches work.</p>
    `, `Decision drawer for ${code}`);

    const submitDisposition = async (disposition) => {
      const note = $("#decision-note")?.value.trim() || "";
      const revisitRaw = $("#decision-revisit")?.value.trim() || "";
      const payload = {
        request_uid: nextReqUid("rev"),
        brief_uid: brief.brief_uid,
        expected_revision: brief.revision,
        evidence_ref: ev?.evidence_ref || "",
        disposition,
        note,
      };
      if (disposition === "defer") {
        payload.revisit_at = normalizeRevisitIsoUtc(revisitRaw);
      }
      const r = await apiPost("/api/ops/review-intents", payload);
      const fb = $("#decision-feedback");
      if (!r.ok) {
        if (fb) fb.innerHTML = `<div class="error-box">${esc(r.data.reason || r.data.error || "Request refused")}</div>`;
        announce(r.data.reason || "Disposition refused");
        return;
      }
      await refreshAndRender();
      announce(`${DISPOSITION_LABELS[disposition] || disposition} recorded (${r.data.receipt_uid})`);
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
        brief_title: `${code} · follow-on`,
        instruction: note || `Prepare a bounded corrective or follow-on brief addressing ${brief.title}. Preserve existing evidence and gates; stop for owner approval.`,
        coder: "auto",
        worker: "auto",
        permission_profile: "standard_coding",
        source_evidence_refs: ev ? [ev.evidence_ref] : [],
        expected_revision: brief.revision,
        resolve_brief_follow_on: true,
      });
    });
  }

  // --- Brief Details Drawer ---
  async function openBriefDrawer(briefUid) {
    const res = await apiGet(`/api/ops/portfolio/briefs/${encodeURIComponent(briefUid)}`);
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
    const code = briefCode(brief.brief_uid);

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">${esc(project.name)} · Brief details</div>
          <h2 id="drawer-title">${esc(code)} — ${esc(brief.title)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      <div class="kv-list">
        <div class="kv-item"><strong>Observed execution state:</strong> ${esc(brief.execution_observation?.state || "Unknown")}</div>
        <div class="kv-item"><strong>Execution host:</strong> ${esc(formatWorker(brief.execution_observation?.worker_uid))}</div>
        <div class="kv-item"><strong>Scientific verdict (immutable):</strong> ${esc(brief.verdict)}</div>
        <div class="kv-item"><strong>Owner disposition:</strong> ${esc(isBriefResolvedDemo(brief) ? briefDispositionLabel(brief) : "None recorded")}</div>
        ${ev ? `
          <div class="kv-item">
            <strong>Evidence (${esc(ev.classification)}):</strong> ${esc(ev.summary)}
            <div class="cell-sub">Source: ${esc(ev.source)} · Ref: <code>${esc(ev.ref || ev.evidence_ref)}</code> · Commit: <code>${esc(String(ev.commit || "unrecorded").slice(0, 12))}</code></div>
            <div class="cell-sub">Observed: ${esc(ev.observed_at || "unknown")} · Last checked: ${esc(ev.last_checked || "unknown")}</div>
          </div>
        ` : ""}
      </div>

      <div class="action-row-inline">
        ${brief.needs_attention || isBriefResolvedDemo(brief)
          ? `<button type="button" class="btn btn-primary" id="brief-open-decision">Open decision review</button>`
          : ""}
        ${!brief.is_archived ? `<button type="button" class="btn btn-secondary" id="brief-continue-work">Continue from brief</button>` : ""}
      </div>
    `, `Brief ${code}`);

    $("#brief-open-decision")?.addEventListener("click", () => openDecisionDrawer(brief.brief_uid));
    $("#brief-continue-work")?.addEventListener("click", () => {
      openStartWorkDrawer({
        project_uid: project.project_uid,
        brief_uid: brief.brief_uid,
        brief_title: `${code} · follow-on`,
        instruction: `Continue from pinned evidence for ${code} (${brief.title}).`,
        coder: "auto",
        worker: "auto",
        permission_profile: "standard_coding",
        source_evidence_refs: ev ? [ev.evidence_ref] : [],
        expected_revision: brief.revision,
        resolve_brief_follow_on: false,
      });
    });
  }

  // --- Project Details Drawer ---
  async function openProjectDrawer(projectUid) {
    const res = await apiGet(`/api/ops/portfolio/projects/${encodeURIComponent(projectUid)}`);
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
    const prgSlugs = programmeSlugMap();
    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Project details · ${esc(prgSlugs[p.programme_uid] || p.programme_uid)}</div>
          <h2 id="drawer-title">${esc(p.name)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <p>${esc(p.phase)}</p>
      <div class="kv-list">
        <div class="kv-item"><strong>Deployment target (separate from execution):</strong> ${esc(p.deployment?.target || "none")} (${esc(p.deployment?.state || "none")})</div>
        <div class="kv-item"><strong>Primary machine:</strong> ${p.primary_worker_uid ? esc(formatWorker(p.primary_worker_uid)) : "Not assigned"}</div>
        <div class="kv-item"><strong>Scan status:</strong> ${esc(p.scan_status || "unknown")}</div>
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

  // --- Incoming Chat Handoff Drawer ---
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

  // --- Start Work / Atomic A3 Follow-on Launch Drawer ---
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

    const projOpts = (state.portfolioFull?.projects || []).slice(0, 30);
    const workers = state.workersData?.workers || [];
    const manifests = state.workersData?.coder_manifests || {};

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Work intent preview · canonical W12 SQLite ledger</div>
          <h2 id="drawer-title">${d.resolve_brief_follow_on ? "Start follow-on work (atomic A3)" : "Start work"}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>

      ${d.resolve_brief_follow_on ? `
        <div class="warning-box">
          <strong>Queue protection (A3):</strong> Cancelling this drawer leaves the original brief in <strong>Action queue</strong>. The attention item is resolved ONLY after an atomic decision + linked held work-intent SQLite transaction commits.
        </div>
      ` : ""}

      <div id="launch-feedback"></div>

      <form id="start-work-form">
        <label class="field">
          <span>Project (optional — no forced repository)</span>
          <select id="lw-project">
            <option value="">(Unassigned draft — no repo created)</option>
            ${projOpts.map((p) => `<option value="${esc(p.project_uid)}"${p.project_uid === d.project_uid ? " selected" : ""}>${esc(p.name)}</option>`).join("")}
          </select>
        </label>

        <label class="field">
          <span>Operation / brief title</span>
          <input id="lw-title" type="text" value="${esc(d.brief_title)}" placeholder="e.g. BRF-AIRE-SCALE-001 · follow-on" required>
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
              ${Object.entries(manifests).map(([cid, m]) => `<option value="${esc(cid)}"${d.coder === cid ? " selected" : ""}>${esc(m.display_name || cid)}</option>`).join("")}
            </select>
          </label>

          <label class="field">
            <span>Machine</span>
            <select id="lw-worker">
              <option value="auto"${d.worker === "auto" ? " selected" : ""}>Auto — eligible worker</option>
              ${workers.map((w) => `
                <option value="${esc(w.worker_uid)}"${d.worker === w.worker_uid ? " selected" : ""}${w.policy_excluded ? " disabled" : ""}>
                  ${esc(w.flower)} ${esc(w.name)}${w.policy_excluded ? " — excluded by policy" : w.freshness !== "fresh" ? " — stale heartbeat (unknown)" : ""}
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

        <div class="preflight-box" id="lw-preflight">Checking CoderAdapterPlanner recommendation &amp; auth status…</div>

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
      const coderEl = $("#lw-coder");
      const workerEl = $("#lw-worker");
      const profileEl = $("#lw-profile");
      if (!coderEl || !workerEl || !profileEl) return;
      const coderVal = coderEl.value;
      const workerVal = workerEl.value;
      const profileVal = profileEl.value;
      const r = await apiGet(`/api/ops/workers?profile=${encodeURIComponent(profileVal)}&worker=${encodeURIComponent(workerVal)}&coder=${encodeURIComponent(coderVal)}`);
      const pf = $("#lw-preflight");
      if (!pf) return;
      const rec = r.data.planner_recommendation || {};
      const chosenW = (r.data.workers || []).find((x) => x.worker_uid === rec.selected_worker_uid) || workerByUid(workerVal);
      const chosenCoder = rec.selected_coder || (coderVal === "auto" ? "agy" : coderVal);
      const cMatrix = chosenW?.coder_matrix?.[chosenCoder];
      pf.innerHTML = `
        <div><strong>Planner recommendation (headless): ${esc(formatCoder(chosenCoder))} · ${chosenW ? `${esc(chosenW.flower)} ${esc(chosenW.name)}` : esc(rec.selected_worker_uid || "unknown")}</strong></div>
        <div class="cell-sub" style="margin-top:0.3rem;">Eligible: ${String(Boolean(rec.eligible))} · reservation_implied: false · authority_conferred: 0</div>
        <div class="cell-sub"><strong>CLI version:</strong> ${esc(cMatrix?.installed_version || "unknown")} · <strong>Auth:</strong> ${esc(authLabel(cMatrix?.auth_status))}</div>
        ${(rec.hold_reasons || []).length ? `<div class="cell-sub"><strong>Hold notices:</strong> ${rec.hold_reasons.map((h) => esc(typeof h === "string" ? h : h.reason || JSON.stringify(h))).join("; ")}</div>` : ""}
      `;
    };

    $("#lw-coder").addEventListener("change", updatePreflight);
    $("#lw-worker").addEventListener("change", updatePreflight);
    $("#lw-profile").addEventListener("change", updatePreflight);
    $("#lw-cancel").addEventListener("click", closeDrawer);
    updatePreflight();

    $("#start-work-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const instruction = $("#lw-instruction").value.trim();
      const coder = $("#lw-coder").value;
      const worker = $("#lw-worker").value;
      const permission_profile = $("#lw-profile").value;

      let r;
      if (d.resolve_brief_follow_on && d.brief_uid) {
        // Amendment A3: atomic follow-on linked intent via canonical POST /api/ops/review-intents
        r = await apiPost("/api/ops/review-intents", {
          request_uid: nextReqUid("rev-fo"),
          brief_uid: d.brief_uid,
          expected_revision: d.expected_revision,
          evidence_ref: (d.source_evidence_refs || [])[0] || "",
          disposition: "follow_on",
          note: instruction,
          stage_simulated_session: true,
          follow_on_intent: {
            instruction,
            coder,
            worker,
            permission_profile,
          },
        });
      } else {
        const payload = {
          request_uid: nextReqUid("wrk"),
          project_uid: $("#lw-project").value || "prj_rialu_001",
          brief_uid: d.brief_uid || undefined,
          brief_title: $("#lw-title").value.trim(),
          instruction,
          coder,
          worker,
          permission_profile,
          stage_simulated_session: true,
        };
        r = await apiPost("/api/ops/work-intents", payload);
      }

      if (!r.ok) {
        $("#launch-feedback").innerHTML = `<div class="error-box">${esc(r.data.reason || r.data.error || "Work intent refused")}</div>`;
        return;
      }
      await refreshAndRender();
      const receiptId = r.data.linked_intent_receipt_uid || r.data.receipt_uid;
      announce(`Work intent ${receiptId} held; demo session staged`);
      state.mode = "command";
      state.commandTab = "active";
      render();
      if (r.data.demo_session?.session_uid) {
        openSessionDrawer(r.data.demo_session.session_uid, {
          receipt_uid: receiptId,
          reason: r.data.reason,
        });
      } else {
        closeDrawer();
      }
    });
  }

  // --- Session Detail Drawer (Direct Canonical `/api/ops/session-intents` & `/api/ops/sessions/*/simulate-event`) ---
  function openSessionDrawer(sessionUid, receiptContext = null) {
    const s = getSimulatedSessions().find((x) => x.session_uid === sessionUid);
    if (!s) return;
    const m = coderManifest(s.coder) || { display_name: s.coder, headless_start_template: [], headless_resume_template: [], parity_notes: "" };
    const projNames = projectNameMap();
    const argvPreview = s.native_session_ref && m.headless_resume_template?.length
      ? m.headless_resume_template
      : m.headless_start_template || [];
    const closed = s.state === "cancelled" || s.state === "completed";
    const canResume = s.state === "waiting_instruction" || s.state === "paused";
    const isRunning = s.state === "demo_running";
    const workers = state.workersData?.workers || [];
    const manifests = state.workersData?.coder_manifests || {};

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Simulated session · ${esc(s.display_id || s.session_uid)} · Rev ${s.revision}</div>
          <h2 id="drawer-title">${esc(briefCode(s.brief_uid))}</h2>
          <div class="cell-sub">${esc(projNames[s.project_uid] || s.project_uid)} · ${esc(m.display_name || s.coder)} · ${esc(formatWorker(s.worker_uid))}</div>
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
        <p>${esc(s.purpose || `Simulated session for ${s.brief_uid}`)}</p>
        <p><strong>Exact native session ID:</strong> <code>${esc(s.native_session_ref || "Not created yet")}</code><br>
        <strong>Worktree:</strong> <code>${esc(s.worktree_ref)}</code> · <strong>Profile:</strong> ${esc(s.permission_profile || "standard_coding")}<br>
        <strong>Auth on ${esc(formatWorker(s.worker_uid))}:</strong> ${esc(authLabel(s.auth_state))}</p>
        ${s.parent_session_uid ? `<p><strong>Handoff lineage:</strong> Created as new session referencing evidence from <code>${esc(s.parent_session_uid)}</code></p>` : ""}
      </div>

      ${s.state === "auth_required" ? `
        <div class="action-row-inline">
          <button type="button" class="btn btn-primary" id="sess-auth-btn">Sign in / verify ${esc(m.display_name || s.coder)} on ${esc(formatWorker(s.worker_uid))}</button>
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
        ${!m.headless_resume_qualified_offline ? `<div class="warning-box"><strong>Capability notice:</strong> ${esc(m.parity_notes || "Headless native resume is unqualified and explicitly held.")}</div>` : ""}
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
          <button type="button" class="btn btn-secondary" id="sess-turn-done-btn">Simulate turn complete (FakeBinaryExecutor)</button>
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
                  ${Object.entries(manifests).map(([cid, cm]) => `<option value="${esc(cid)}"${cid !== s.coder ? " selected" : ""}>${esc(cm.display_name || cid)}</option>`).join("")}
                </select>
              </label>
              <label class="field">
                <span>Target machine</span>
                <select id="ho-worker">
                  ${workers.filter((w) => !w.policy_excluded).map((w) => `<option value="${esc(w.worker_uid)}"${w.worker_uid === s.worker_uid ? " selected" : ""}>${esc(w.flower)} ${esc(w.name)}</option>`).join("")}
                </select>
              </label>
            </div>
            <label class="field">
              <span>Handoff instruction</span>
              <textarea id="ho-instruction" rows="2">Continue from saved checkpoint and evidence of ${esc(s.display_id || s.session_uid)}. Preserve original session intact.</textarea>
            </label>
            <button type="submit" class="btn btn-primary">Create handoff session (held)</button>
          </form>
        </details>
        <div class="action-row-inline">
          <button type="button" class="btn btn-danger" id="sess-cancel-btn">Cancel demo session</button>
        </div>
      ` : ""}

      <h3>Staged argv template (no shell concatenation)</h3>
      <pre>${esc(JSON.stringify(argvPreview))}</pre>
      <p class="cell-sub">Actual argv is constructed as a token array by the allowlisted adapter; prompts travel via stdin.</p>

      <h3>Session evidence &amp; fake-executor event log (${(s.events || []).length})</h3>
      <div class="kv-list">
        ${(s.events || []).slice().reverse().map((ev) => `
          <div class="kv-item">
            <div><strong>${esc(ev.kind)}</strong> · <span class="cell-sub">${esc(ev.at)}</span></div>
            <div>${esc(ev.message)}</div>
          </div>
        `).join("")}
      </div>
    `, `Session ${s.display_id || s.session_uid}`);

    const postOp = async (op, extra = {}) => {
      const r = await apiPost("/api/ops/session-intents", {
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
    $("#sess-start-btn")?.addEventListener("click", () => postOp("resume", { instruction: s.purpose || "Start bounded demo turn." }));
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
      await apiPost(`/api/ops/sessions/${encodeURIComponent(s.session_uid)}/simulate-event`, {
        instruction: "Complete bounded synthetic turn via FakeBinaryExecutor.",
        scenario: "turn_completed",
      });
      await refreshAndRender();
      openSessionDrawer(s.session_uid);
      announce("Simulated FakeBinaryExecutor turn completed");
    });
    $("#sess-expire-btn")?.addEventListener("click", async () => {
      await apiPost("/api/ops/auth-intents", {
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

  // --- Observed Session Inspection Drawer (A2) ---
  function openDiscoveryDrawer(sessionUid) {
    const obs = getObservedSessions().find((x) => x.session_uid === sessionUid);
    if (!obs) return;
    const projNames = projectNameMap();
    const code = briefCode(obs.brief_uid);
    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Observed real-equivalent session · Amendment A2</div>
          <h2 id="drawer-title">${esc(code)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <div class="warning-box">
        <strong>${obs.native_session_ref ? "Attested observed session (read-only in offline preview):" : "Native session ID unknown:"}</strong>
        ${obs.native_session_ref
          ? `Native ref ${obs.native_session_ref} is kept strictly separate from simulated_sessions.`
          : "Real native session ID is null/unknown; resume is held rather than falling back to latest."}
      </div>
      <div class="kv-list">
        <div class="kv-item"><strong>Project:</strong> ${esc(projNames[obs.project_uid] || obs.project_uid)}</div>
        <div class="kv-item"><strong>Worker:</strong> ${esc(formatWorker(obs.worker_uid))}</div>
        <div class="kv-item"><strong>Coder:</strong> ${esc(formatCoder(obs.coder))}</div>
        <div class="kv-item"><strong>Native session ref:</strong> <code>${esc(obs.native_session_ref || "null")}</code></div>
        <div class="kv-item"><strong>Observed at:</strong> ${esc(obs.observed_at || "unknown")}</div>
      </div>
      <div class="action-row-inline">
        <button type="button" class="btn btn-primary" id="disc-new-from-ev">Continue from evidence instead</button>
      </div>
    `, `Observed session ${code}`);

    $("#disc-new-from-ev")?.addEventListener("click", () => {
      openStartWorkDrawer({
        project_uid: obs.project_uid,
        brief_uid: obs.brief_uid,
        brief_title: `${code} · follow-on`,
        instruction: `Create a new bounded session from verified evidence for ${code} (observed real session untouched).`,
        coder: "auto",
        worker: obs.worker_uid,
        permission_profile: "standard_coding",
        resolve_brief_follow_on: false,
      });
    });
  }

  // --- Machine Capabilities & Auth Drawers (Direct Canonical `/api/ops/auth-intents`) ---
  function openMachineAuthDrawer(workerUid) {
    const w = workerByUid(workerUid);
    if (!w) return;
    const manifests = state.workersData?.coder_manifests || {};

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Worker capabilities &amp; authentication · real WorkerAuthStateMachine</div>
          <h2 id="drawer-title">${esc(w.flower)} ${esc(w.name)}</h2>
        </div>
        <button type="button" class="btn btn-secondary" id="drawer-close">Close</button>
      </div>
      <p class="cell-sub">Installed CLI versions default to unknown until qualified by the worker. Credentials stay on the worker or in Taisce; no passwords or API tokens are entered here.</p>
      <div class="kv-list">
        ${Object.entries(manifests).map(([cid, meta]) => {
          const st = w.coder_matrix?.[cid] || { auth_status: "unverified", installed_version: "unknown" };
          return `
            <div class="kv-item" style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
              <div>
                <strong>${esc(meta.display_name || cid)}</strong>
                <div class="cell-sub">Auth: ${esc(authLabel(st.auth_status))} · Version: ${esc(st.installed_version || "unknown")}</div>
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
    const meta = coderManifest(coderId) || { display_name: coderId, auth: {} };
    const st = w?.coder_matrix?.[coderId] || { auth_status: "unverified" };
    const authMeta = meta.auth || {};

    openDrawer(`
      <div class="drawer-top">
        <div>
          <div class="cell-sub">Headless authentication · WorkerAuthStateMachine (user-action hold)</div>
          <h2 id="drawer-title">${esc(meta.display_name || coderId)} on ${esc(w.flower)} ${esc(w.name)}</h2>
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
          <option value="vault_reference">Approved Taisce credential reference (taisce://ref/...)</option>
        </select>
      </label>

      <label class="field">
        <span>Non-secret account or Taisce reference label (optional)</span>
        <input id="auth-account-ref" type="text" value="${esc(st.account_ref || "")}" placeholder="e.g. taisce://ref/${esc(w.slug)}-${esc(coderId)}-01">
      </label>

      <div id="auth-guidance-box">
        <h3>Provider sign-in guidance</h3>
        <p>${esc(authMeta.provider_policy_notes || "Worker-owned headless authentication only.")}</p>
        <pre>${esc(JSON.stringify(authMeta.provider_account_login_template || []))}</pre>
      </div>

      <h3>Worker verification command</h3>
      <pre>${esc(JSON.stringify(authMeta.provider_status_template || []))}</pre>

      <div class="action-row-inline">
        <button type="button" class="btn btn-secondary" id="auth-hold-btn">Request private challenge (user-action hold)</button>
        <button type="button" class="btn btn-primary" id="auth-verify-demo-btn">Simulate verified sign-in (demo)</button>
        ${st.auth_status === "verified_demo" ? `<button type="button" class="btn btn-danger" id="auth-expire-demo-btn">Simulate expiry</button>` : ""}
        <button type="button" class="btn btn-secondary" id="auth-back-btn">Back</button>
      </div>
    `, `Authentication for ${meta.display_name || coderId} on ${w.name}`);

    const submitAuth = async (action) => {
      const r = await apiPost("/api/ops/auth-intents", {
        request_uid: nextReqUid("auth"),
        worker_uid: w.worker_uid,
        coder: coderId,
        method: $("#auth-method-select").value,
        account_ref: $("#auth-account-ref").value.trim() || undefined,
        action,
      });
      delete state.systemData.machines;
      await refreshAndRender();
      if (action === "simulate_verify" && returnSessionUid) {
        announce(`Demo auth verified for ${meta.display_name || coderId} on ${w.name}`);
        openSessionDrawer(returnSessionUid);
        return;
      }
      openAuthDrawer(w.worker_uid, coderId, returnSessionUid);
      const fb = $("#auth-feedback");
      if (fb) {
        fb.innerHTML = `<div class="${r.data.status === "held" ? "warning-box" : "callout"}"><strong>${esc(r.data.status)}</strong> (${esc(r.data.receipt_uid)}): ${esc(r.data.reason)}</div>`;
      }
      announce(r.data.reason || action);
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
          <option value="owner"${state.activeScope === "owner" ? " selected" : ""}>Owner preview (includes restricted canary)</option>
          <option value="restricted_contributor"${state.activeScope === "restricted_contributor" ? " selected" : ""}>Scoped contributor (restricted records withheld by server)</option>
          <option value="assistant"${state.activeScope === "assistant" ? " selected" : ""}>Assistant scope (restricted withheld, accept_bounded denied)</option>
          <option value="viewer"${state.activeScope === "viewer" ? " selected" : ""}>Viewer scope (read-only)</option>
        </select>
      </label>
      <p class="cell-sub">Scope is enforced on the canonical W12 backend &amp; PortfolioReadService across counts, lists, deep links, exports, and POST intents — never trusted to browser-side filtering.</p>

      <h3>Real production controls (visibly held)</h3>
      <div class="kv-list">
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Real owner approval &amp; policy grant</strong> — Requires independent RIALU-000-R5 / RIALU-008 authority.</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Live worker claim, coder dispatch &amp; remote shells</strong> — Allowlisted fake executor sandbox only; PTY shells &amp; send-keys held per REM-03 / RIALU-008.</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Live process/container cleanup (P04a) &amp; blind MCP probes</strong> — Observation-only; zero termination or live external probes.</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Customer &amp; production release operations</strong> — Exclusively owned by Fónamh (separate repo &amp; authority; zero coupling).</div>
        <div class="kv-item"><span class="status-pill tone-held">◆ HELD</span> <strong>Production DB migration &amp; release</strong> — Existing v1 service untouched; G4 final integration held pending Poppy &amp; Iris remediation.</div>
      </div>

      <div class="action-row-inline">
        <button type="button" class="btn btn-danger" id="set-reset-btn">Reset disposable SQLite ledger</button>
      </div>
    `, "Settings");

    $("#set-palette").addEventListener("change", (e) => applyPalette(e.target.value, true));
    $("#set-text-scale").addEventListener("change", (e) => applyTextScale(e.target.value, true));
    $("#set-density").addEventListener("change", (e) => applyDensity(e.target.value, true));
    $("#set-scope").addEventListener("change", async (e) => {
      state.activeScope = e.target.value;
      await apiPost("/api/ops/preview-scope", { scope: state.activeScope });
      state.projectFilter = "all";
      state.systemData = {};
      window.RialuSystemViews.resetLocalState();
      await refreshAndRender();
      announce(`Preview scope switched to ${state.activeScope}`);
      closeDrawer();
    });
    $("#set-reset-btn").addEventListener("click", async () => {
      await apiPost("/api/ops/preview-reset", {});
      state.systemData = {};
      window.RialuSystemViews.resetLocalState();
      await refreshAndRender();
      announce("Disposable SQLite ledger reset");
      closeDrawer();
    });
  }

  // --- Hash routing ---
  async function handleHashRoute() {
    const raw = window.location.hash || "#/command";
    const parts = raw.replace(/^#\/?/, "").split("/").filter(Boolean);
    const head = parts[0] || "command";
    const arg = parts[1] ? decodeURIComponent(parts[1]) : null;
    const validSysCats = new Set(["worklog", "projects", "machines", "deployments", "sentinel", "budget", "mnemos", "mcp"]);

    if (head === "system") {
      state.mode = "system";
      if (arg && validSysCats.has(arg)) state.systemCategory = arg;
      render();
    } else if (head === "machines") {
      state.mode = "system";
      state.systemCategory = "machines";
      render();
      if (arg) openMachineAuthDrawer(arg);
    } else if (head === "sessions") {
      state.mode = "command";
      state.commandTab = "active";
      render();
      if (arg && arg !== "p04a") openSessionDrawer(arg);
    } else if (head === "decisions") {
      state.mode = "command";
      state.commandTab = "decisions";
      render();
    } else if (head === "research" || head === "ideas") {
      state.mode = "command";
      state.commandTab = "research";
      render();
    } else if (head === "brief" && arg) {
      state.mode = "command";
      render();
      await openBriefDrawer(arg);
    } else if (head === "decision" && arg) {
      state.mode = "command";
      render();
      await openDecisionDrawer(arg);
    } else if (head === "project" && arg) {
      state.mode = "command";
      render();
      await openProjectDrawer(arg);
    } else {
      state.mode = "command";
      if (head === "command" && arg && ["attention", "active", "all", "decisions", "research"].includes(arg)) {
        state.commandTab = arg;
      }
      render();
    }
  }

  // --- Bootstrap ---
  async function init() {
    initPreferences();

    $$(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.mode = btn.dataset.nav;
        const targetHash = state.mode === "system" ? `#/system/${state.systemCategory}` : "#/command";
        if (window.location.hash !== targetHash) {
          window.history.replaceState(null, "", targetHash);
        }
        render();
      });
    });

    $("#brand-link").addEventListener("click", (e) => {
      e.preventDefault();
      state.mode = "command";
      state.commandTab = "attention";
      state.programme = "all";
      state.projectFilter = "all";
      state.search = "";
      $("#global-search").value = "";
      window.location.hash = "#/command";
      refreshAndRender();
    });

    let searchTimer = null;
    $("#global-search").addEventListener("input", (e) => {
      state.search = e.target.value;
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(async () => {
        if (state.mode === "command") {
          if (state.search.trim()) state.commandTab = "all";
          await refreshAndRender();
        } else {
          render();
        }
      }, 120);
    });

    $("#incoming-btn").addEventListener("click", openIncomingDrawer);
    $("#start-work-btn").addEventListener("click", () => openStartWorkDrawer());
    $("#settings-btn").addEventListener("click", openSettingsDrawer);

    $("#drawer-overlay").addEventListener("click", (e) => {
      if (e.target.id === "drawer-overlay") closeDrawer();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && state.drawerOpen) {
        closeDrawer();
        return;
      }
      // Fixed DEF-UI-02: global '/' and Ctrl/Cmd+K shortcut works from ANY mode/tab
      const tag = (document.activeElement?.tagName || "").toLowerCase();
      const inField = ["input", "textarea", "select"].includes(tag);
      if ((e.key === "/" && !inField && !e.metaKey && !e.ctrlKey) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        const searchEl = $("#global-search");
        if (searchEl) {
          searchEl.focus();
          searchEl.select();
        }
      }
    });
    window.addEventListener("hashchange", handleHashRoute);

    // Sync initial server active scope if set
    const scRes = await apiGet("/api/ops/preview-scope");
    if (scRes.ok && scRes.data?.scope?.selected) {
      state.activeScope = scRes.data.scope.selected === "owner_preview" ? "owner" : scRes.data.scope.selected;
    }

    await loadAllData();
    await handleHashRoute();
  }

  init();
})();
