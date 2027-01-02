/* Rialú UX Prototype — Local Fixture State, Persistence & Scoped Projections
 * Stores preferences, drafts, filters, and synthetic interactions in localStorage.
 * Browser-side scope filtering demonstrates UI behaviour only, not production security.
 */
(function (global) {
  "use strict";

  const STORAGE_KEY = "rialu_ux_006_state_v1";
  const VALID_PALETTES = ["system", "light", "dark", "paper", "contrast"];
  const VALID_SCALES = ["100", "125", "150", "200"];
  const VALID_DENSITIES = ["comfortable", "compact"];
  const VALID_SCOPES = ["owner", "assistant", "viewer"];
  const VALID_SIM_MODES = ["normal", "empty", "stale", "offline"];

  function defaultPreferences() {
    return {
      palette: "system",
      textScale: "100",
      density: "comfortable",
      shortcutsEnabled: true,
      scope: "owner",
      simMode: "normal",
    };
  }

  function defaultDrafts() {
    return {
      idea: { sentence: "", title: "", tags: "", classification: "internal" },
      researchProposal: { choice: "extend_existing", rationale: "", deferTags: "" },
      decisionProposal: { title: "", choice: "investigate_further", projectId: "prj-104", rationale: "", deferTags: "" },
    };
  }

  function defaultFilters() {
    return {
      projects: { query: "", status: "all", machine: "all", attention: "all" },
      operations: { machine: "all", project: "all", attention: "all" },
      decisions: { status: "all" },
      placementProfileId: "gpu-24g-train",
    };
  }

  function createFreshState(keepPrefs) {
    const prefs = keepPrefs || defaultPreferences();
    return {
      prefs: { ...defaultPreferences(), ...prefs },
      data: global.RialuFixtures.createInitialFixtures(),
      drafts: defaultDrafts(),
      filters: defaultFilters(),
      lastReviewAckLabel: null,
      idCounter: 700,
    };
  }

  function loadState() {
    try {
      const raw = global.localStorage.getItem(STORAGE_KEY);
      if (!raw) return createFreshState();
      const parsed = JSON.parse(raw);
      const fresh = createFreshState();
      if (!parsed || typeof parsed !== "object" || !parsed.data || !parsed.prefs) {
        return fresh;
      }
      const p = parsed.prefs;
      parsed.prefs = {
        palette: VALID_PALETTES.includes(p.palette) ? p.palette : "system",
        textScale: VALID_SCALES.includes(String(p.textScale)) ? String(p.textScale) : "100",
        density: VALID_DENSITIES.includes(p.density) ? p.density : "comfortable",
        shortcutsEnabled: typeof p.shortcutsEnabled === "boolean" ? p.shortcutsEnabled : true,
        scope: VALID_SCOPES.includes(p.scope) ? p.scope : "owner",
        simMode: VALID_SIM_MODES.includes(p.simMode) ? p.simMode : "normal",
      };
      parsed.drafts = {
        idea: { ...fresh.drafts.idea, ...(parsed.drafts && parsed.drafts.idea) },
        researchProposal: { ...fresh.drafts.researchProposal, ...(parsed.drafts && parsed.drafts.researchProposal) },
        decisionProposal: { ...fresh.drafts.decisionProposal, ...(parsed.drafts && parsed.drafts.decisionProposal) },
      };
      parsed.filters = {
        projects: { ...fresh.filters.projects, ...(parsed.filters && parsed.filters.projects) },
        operations: { ...fresh.filters.operations, ...(parsed.filters && parsed.filters.operations) },
        decisions: { ...fresh.filters.decisions, ...(parsed.filters && parsed.filters.decisions) },
        placementProfileId: (parsed.filters && parsed.filters.placementProfileId) || "gpu-24g-train",
      };
      return parsed;
    } catch (_err) {
      return createFreshState();
    }
  }

  function saveState(state) {
    try {
      global.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_err) {
      // Ignore storage quota / private-browsing exceptions gracefully.
    }
  }

  function scopeMeta(scope) {
    if (scope === "assistant") {
      return {
        id: "assistant",
        shortLabel: "Assistant",
        label: "Research Assistant (scoped)",
        canWrite: true,
        allowedClassifications: ["public_safe", "internal"],
        allowOwnerHost: false,
      };
    }
    if (scope === "viewer") {
      return {
        id: "viewer",
        shortLabel: "Read-only",
        label: "Read-Only Viewer (shared only)",
        canWrite: false,
        allowedClassifications: ["public_safe"],
        allowOwnerHost: false,
      };
    }
    return {
      id: "owner",
      shortLabel: "Owner",
      label: "Owner (demo)",
      canWrite: true,
      allowedClassifications: ["public_safe", "internal", "restricted"],
      allowOwnerHost: true,
    };
  }

  function isRecordVisible(record, scope) {
    if (!record) return false;
    const meta = scopeMeta(scope);
    const cls = record.classification || "public_safe";
    if (!meta.allowedClassifications.includes(cls)) return false;
    if (record.hostScope === "owner_only" && !meta.allowOwnerHost) return false;
    return true;
  }

  function applyStaleOverlayToMachine(machine) {
    return {
      ...machine,
      freshness: "stale",
      lastObservedLabel: "14m ago (stale — simulated)",
      cpu: {
        ...machine.cpu,
        freeCores: null,
        tempC: null,
        thermalStatus: "Unknown (stale telemetry)",
        throttleDelta: null,
      },
      memory: {
        ...machine.memory,
        freeGb: null,
        scratchFreeGb: null,
      },
      gpus: machine.gpus.map((g) => ({
        ...g,
        vramUsedGb: null,
        vramFreeGb: null,
        utilPct: null,
        tempC: null,
        powerW: null,
        status: g.reservation ? "Unknown (stale · reserved)" : "Unknown (stale)",
      })),
      coverage: machine.coverage.map((c) => ({
        ...c,
        status: "Stale",
        detail: "Simulated stale telemetry — values shown as Unknown rather than 0",
      })),
    };
  }

  function getScopedData(state) {
    const scope = state.prefs.scope;
    const simMode = state.prefs.simMode;
    if (simMode === "empty") {
      return {
        machines: [],
        projects: [],
        ideas: [],
        notebooks: [],
        runs: [],
        alerts: [],
        decisions: [],
      };
    }

    let machines = state.data.machines.filter((m) => isRecordVisible(m, scope));
    if (simMode === "stale") {
      machines = machines.map(applyStaleOverlayToMachine);
    }
    const visibleMachineIds = new Set(machines.map((m) => m.id));

    const projects = state.data.projects
      .filter((p) => isRecordVisible(p, scope))
      .map((p) => ({
        ...p,
        machines: (p.machines || []).filter((mid) => visibleMachineIds.has(mid)),
      }));

    const ideas = state.data.ideas.filter((i) => isRecordVisible(i, scope));

    const notebooks = state.data.notebooks
      .filter((n) => isRecordVisible(n, scope))
      .map((n) => ({
        ...n,
        relatedRecords: (n.relatedRecords || []).filter((r) => isRecordVisible(r, scope)),
      }));

    let runs = state.data.runs.filter((r) => isRecordVisible(r, scope) && visibleMachineIds.has(r.machineId));
    if (simMode === "stale") {
      runs = runs.map((r) =>
        r.execution === "Running"
          ? { ...r, activity: "Stale", activityTone: "warn", freshness: "stale", freshnessLabel: "Last seen 14m ago (stale)" }
          : r
      );
    }

    const alerts = state.data.alerts.filter((a) => isRecordVisible(a, scope) && visibleMachineIds.has(a.machineId));
    const decisions = state.data.decisions.filter((d) => isRecordVisible(d, scope));

    return { machines, projects, ideas, notebooks, runs, alerts, decisions };
  }

  function evaluatePlacement(machines, profileId) {
    const profile =
      global.RialuFixtures.WORKLOAD_PROFILES.find((p) => p.id === profileId) ||
      global.RialuFixtures.WORKLOAD_PROFILES[0];

    const ranked = machines.map((m) => {
      if (m.freshness === "stale") {
        return {
          machine: m,
          tier: 4,
          verdict: "Unavailable — stale data",
          tone: "warn",
          bestFit: false,
          reason: "Telemetry is stale (" + m.lastObservedLabel + "). Free GPU, CPU, and RAM are Unknown (never assumed free or 0).",
        };
      }

      if (profile.needsGpu) {
        const eligibleGpus = m.gpus.filter((g) => {
          if (g.vramFreeGb === null || g.tempC === null) return false;
          if (g.reservation) return false;
          const headroom = g.tempLimitC - g.tempC;
          if (headroom < 8) return false;
          return g.vramFreeGb >= profile.minVramGb;
        });

        if (eligibleGpus.length > 0 && m.memory.freeGb !== null && m.memory.freeGb >= profile.minRamGb && m.cpu.freeCores !== null && m.cpu.freeCores >= profile.minCores) {
          const bestGpu = eligibleGpus[0];
          const headroom = bestGpu.tempLimitC - bestGpu.tempC;
          return {
            machine: m,
            tier: 1,
            verdict: "Recommended fit",
            tone: "ok",
            bestFit: true,
            reason:
              bestGpu.name +
              " has " +
              bestGpu.vramFreeGb.toFixed(1) +
              " GB free VRAM, " +
              bestGpu.tempC +
              " °C (" +
              headroom +
              " °C thermal headroom), and no conflicting reservation.",
          };
        }

        const hotGpu = m.gpus.find((g) => g.tempC !== null && g.tempLimitC - g.tempC < 8);
        if (hotGpu) {
          const headroom = hotGpu.tempLimitC - hotGpu.tempC;
          return {
            machine: m,
            tier: 3,
            verdict: "Excluded — thermal margin",
            tone: "err",
            bestFit: false,
            reason:
              hotGpu.name +
              " is at " +
              hotGpu.tempC +
              " °C (only " +
              headroom +
              " °C below its " +
              hotGpu.tempLimitC +
              " °C limit)." +
              (m.cpu.tempC === null ? " CPU temperature sensor is Unknown." : ""),
          };
        }

        const reservedGpu = m.gpus.find((g) => Boolean(g.reservation));
        if (reservedGpu) {
          return {
            machine: m,
            tier: 2,
            verdict: "Wait — busy or reserved",
            tone: "warn",
            bestFit: false,
            reason:
              "GPU 0 is active and GPU 1 is held by an existing research reservation (never auto-released). Next review when current sweep finishes.",
          };
        }

        return {
          machine: m,
          tier: 3,
          verdict: "Insufficient GPU memory",
          tone: "neutral",
          bestFit: false,
          reason: "No unreserved GPU meets the " + profile.minVramGb + " GB free VRAM requirement.",
        };
      }

      // CPU-only workload
      if (m.cpu.freeCores !== null && m.cpu.freeCores >= profile.minCores && m.memory.freeGb !== null && m.memory.freeGb >= profile.minRamGb) {
        const hasMissingSensor = m.cpu.tempC === null;
        if (hasMissingSensor) {
          return {
            machine: m,
            tier: 2,
            verdict: "Eligible with caveat",
            tone: "warn",
            bestFit: false,
            reason:
              m.cpu.freeCores +
              " free cores and " +
              m.memory.freeGb +
              " GB free RAM, but CPU temperature sensor is Unknown (not 0) and GPU 0 is warm.",
          };
        }
        return {
          machine: m,
          tier: 1,
          verdict: "Recommended fit",
          tone: "ok",
          bestFit: true,
          reason:
            m.cpu.freeCores +
            " of " +
            m.cpu.totalCores +
            " CPU cores free, " +
            m.memory.freeGb +
            " GB RAM free, CPU at " +
            m.cpu.tempC +
            " °C.",
        };
      }

      return {
        machine: m,
        tier: 3,
        verdict: "Wait — capacity busy",
        tone: "warn",
        bestFit: false,
        reason: "Not enough free CPU cores or RAM currently available.",
      };
    });

    ranked.sort((a, b) => a.tier - b.tier || a.machine.name.localeCompare(b.machine.name));
    // Ensure only the top tier-1 machine is highlighted as primary bestFit
    let markedBest = false;
    for (const item of ranked) {
      if (item.tier === 1 && !markedBest) {
        item.bestFit = true;
        markedBest = true;
      } else {
        item.bestFit = false;
      }
    }
    return { profile, ranked };
  }

  function searchScoped(state, query) {
    const q = (query || "").trim().toLowerCase();
    if (!q) return [];
    const scoped = getScopedData(state);
    const hits = [];

    for (const p of scoped.projects) {
      const hay = [p.code, p.title, p.summary, p.status, p.latestResult && p.latestResult.summary].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Project",
          title: p.title,
          subtitle: p.code + " · " + p.status + " · " + (p.latestResult ? p.latestResult.verdict : ""),
          href: "#/projects/" + p.id,
        });
      }
    }
    for (const i of scoped.ideas) {
      const hay = [i.id, i.title, i.sentence, i.status, (i.tags || []).join(" ")].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Idea",
          title: i.title,
          subtitle: i.status + " · " + i.sentence.slice(0, 78),
          href: "#/ideas",
        });
      }
    }
    for (const n of scoped.notebooks) {
      const contribText = (n.contributions || []).map((c) => c.summary).join(" ");
      const hay = [n.code, n.title, n.question, contribText].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Research",
          title: n.title,
          subtitle: n.code + " · " + n.status,
          href: "#/research/" + n.id,
        });
      }
    }
    for (const r of scoped.runs) {
      const hay = [r.code, r.title, r.activity, r.execution, r.verdict, r.progressNote].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Run",
          title: r.title,
          subtitle: r.code + " · " + r.activity + " · " + r.verdict,
          href: "#/operations/run/" + r.id,
        });
      }
    }
    for (const a of scoped.alerts) {
      const hay = [a.code, a.title, a.whyFlagged, a.status].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Alert",
          title: a.title,
          subtitle: a.code + " · " + a.status,
          href: "#/operations/alert/" + a.id,
        });
      }
    }
    for (const m of scoped.machines) {
      const hay = [m.name, m.role, m.notes, m.freshness].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Machine",
          title: m.name,
          subtitle: m.role + " · " + m.lastObservedLabel,
          href: "#/machines/" + m.id,
        });
      }
    }
    for (const d of scoped.decisions) {
      const hay = [d.code, d.title, d.rationale, d.status, d.choice].join(" ").toLowerCase();
      if (hay.includes(q)) {
        hits.push({
          kind: "Decision",
          title: d.title,
          subtitle: d.code + " · " + d.status,
          href: "#/decisions/" + d.id,
        });
      }
    }
    return hits;
  }

  function exportNotebook(state, notebookId, format) {
    const scoped = getScopedData(state);
    const nb = scoped.notebooks.find((n) => n.id === notebookId);
    if (!nb) return null;
    const linkedDecisions = scoped.decisions.filter((d) => d.notebookId === nb.id);
    const scopeLabel = scopeMeta(state.prefs.scope).label;

    const payload = {
      export_notice: "Demo data export — scoped to " + scopeLabel + " (UI preview only)",
      scope: state.prefs.scope,
      exported_at_utc: new Date().toISOString(),
      notebook: {
        code: nb.code,
        title: nb.title,
        question: nb.question,
        status: nb.status,
        classification: nb.classification,
        hypotheses: nb.hypotheses,
        contributions: nb.contributions,
        contradictions: nb.contradictions,
        missing_evidence: nb.missingEvidence,
        related_records: nb.relatedRecords,
        decision_proposals: linkedDecisions.map((d) => ({
          code: d.code,
          title: d.title,
          choice: d.choice,
          status: d.status,
          rationale: d.rationale,
          authority_conferred: 0,
        })),
      },
    };

    if (format === "json") {
      return {
        filename: nb.code.toLowerCase() + "-" + state.prefs.scope + ".json",
        mime: "application/json",
        content: JSON.stringify(payload, null, 2),
      };
    }

    const lines = [
      "# " + nb.title + " (" + nb.code + ")",
      "",
      "- **Status:** " + nb.status,
      "- **Export scope:** " + scopeLabel + " (demo data only)",
      "- **Question:** " + nb.question,
      "",
      "## Hypotheses",
      ...nb.hypotheses.map((h) => "- [" + h.status + "] " + h.text),
      "",
      "## Contributions",
      ...nb.contributions.map((c) => "- **" + c.author + "** (" + c.revision + ", " + c.kind + "): " + c.summary + " `[" + c.citation + "]`"),
      "",
      "## Disagreements & Contradictions",
      ...(nb.contradictions.length
        ? nb.contradictions.map((c) => "- **" + c.topic + ":** " + c.leftAuthor + " — " + c.leftClaim + " vs " + c.rightAuthor + " — " + c.rightClaim)
        : ["- None recorded."]),
      "",
      "## Missing Evidence",
      ...(nb.missingEvidence.length
        ? nb.missingEvidence.map((m) => "- **" + m.item + ":** " + m.reason)
        : ["- None recorded."]),
      "",
      "## Related Records (Never Auto-Merged)",
      ...(nb.relatedRecords.length
        ? nb.relatedRecords.map((r) => "- **" + r.title + "** (" + r.relation + "): " + r.reason)
        : ["- None visible in this scope."]),
      "",
      "## Decision Proposals (Proposal Only — No Live Execution)",
      ...(linkedDecisions.length
        ? linkedDecisions.map((d) => "- **" + d.code + " (" + d.choice + ", " + d.status + "):** " + d.title + " — " + d.rationale)
        : ["- None recorded."]),
      "",
    ];

    return {
      filename: nb.code.toLowerCase() + "-" + state.prefs.scope + ".md",
      mime: "text/markdown",
      content: lines.join("\n"),
    };
  }

  global.RialuState = {
    STORAGE_KEY,
    createFreshState,
    loadState,
    saveState,
    scopeMeta,
    isRecordVisible,
    getScopedData,
    evaluatePlacement,
    searchScoped,
    exportNotebook,
  };
})(window);
