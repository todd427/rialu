"""
v2_records/capability_inventory.py — G1 Legacy Capability Inventory & Disposition Matrix.

Reconciles the owner-accepted RIALU-AUDIT-001 inventory (ba00f941, pinned at
fd6522ad) with the Wave 3 canonical baseline (2135f11ca6516f7495f2c680c7817af7a6a90e5d).
Covers every registered router, main.py route, MCP tool category, all 23 active
v1 SQLite tables, APScheduler pollers, worker agent capabilities, browser SPA
views, Faire desktop capabilities, Timire capabilities, and explicitly
unverifiable runtime/live items.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Disposition = Literal[
    "retain",
    "adapt",
    "isolate",
    "defer",
    "retire_candidate",
    "unverified",
]


@dataclass(frozen=True)
class CapabilityEntry:
    """Single reconciled capability disposition record for RIALU-001 G1."""

    capability_id: str
    category: str
    surface: str
    name: str
    disposition: Disposition
    owner_brief: str
    test_ref: str
    rationale: str
    verified_in_source: bool = True
    notes: str = ""


PINNED_AUDIT_COMMIT = "ba00f94171f6549806a4ac2433bb144f4cadd0d6"
PINNED_AUDIT_BASE_COMMIT = "fd6522ad2e159dde22369f55580bbd8d0f72e3fe"
PINNED_WAVE3_BASELINE_COMMIT = "2135f11ca6516f7495f2c680c7817af7a6a90e5d"


ROUTER_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry(
        capability_id="RTR-MAIN",
        category="router",
        surface="main.py",
        name="main.py (health, version, SPA, /ws/agent, /ws/viewer, /ws/{token}, /ws/terminal, /ws/pane, /api/test-broadcast)",
        disposition="isolate",
        owner_brief="RIALU-SEC-001 / RIALU-008",
        test_ref="tests/test_origin_guard.py, tests/test_faire_hub.py, tests/test_teas_telemetry.py",
        rationale="Preserve /api/health, /version, /ws/agent, /ws/viewer; isolate hosted /ws/terminal & /ws/pane to private control plane (008) and remove /api/test-broadcast (SEC-001).",
    ),
    CapabilityEntry(
        capability_id="RTR-PROJECTS",
        category="router",
        surface="routers/projects.py",
        name="projects (13 routes: CRUD, milestones, sessions, dashboard, constellations, status refresh)",
        disposition="adapt",
        owner_brief="RIALU-001 / RIALU-003 / RIALU-SEC-001",
        test_ref="tests/test_projects.py, tests/test_project_dashboard.py, tests/test_constellations.py",
        rationale="Retain existing v1 HTTP contract; adapt in 003 for multi-repo/worktree/slug-history UX and SSRF guard on site_url in SEC-001.",
    ),
    CapabilityEntry(
        capability_id="RTR-WORKLOG",
        category="router",
        surface="routers/worklog.py",
        name="worklog (5 routes: CRUD, stats, GitHub LOC refresh)",
        disposition="retain",
        owner_brief="RIALU-001 / RIALU-005",
        test_ref="tests/test_worklog.py, tests/test_worklog_loc.py",
        rationale="Retain existing worklog API and link legacy worklog rows via stable aliases.",
    ),
    CapabilityEntry(
        capability_id="RTR-DEPLOYMENTS",
        category="router",
        surface="routers/deployments.py",
        name="deployments (3 routes: cache list, history list, manual refresh)",
        disposition="adapt",
        owner_brief="RIALU-COST-001 / RIALU-001",
        test_ref="tests/test_deployments.py",
        rationale="Retain read routes and link deployments to stable project_uid via v2_deploy_links; COST-001 owns populating deploy_history in poller.py.",
    ),
    CapabilityEntry(
        capability_id="RTR-BUDGET",
        category="router",
        surface="routers/budget.py",
        name="budget (13 routes: platform budget, API registry, project map, billing refresh, cost-by-project)",
        disposition="adapt",
        owner_brief="RIALU-COST-001",
        test_ref="tests/test_budget.py",
        rationale="Preserve existing budget routes and EUR semantics; extend under COST-001.",
    ),
    CapabilityEntry(
        capability_id="RTR-MACHINES",
        category="router",
        surface="routers/machines.py",
        name="machines (12 routes: 7 observation/read + 5 hosted privileged control routes)",
        disposition="isolate",
        owner_brief="RIALU-005 / RIALU-008",
        test_ref="tests/test_machines.py, tests/test_teas_telemetry.py",
        rationale="Retain observation/heartbeat routes (005); isolate all 5 hosted control routes (/api/agent/action, /send, /cc-session/start, /cc-session/stop, /init-repo) to private control plane in 008.",
    ),
    CapabilityEntry(
        capability_id="RTR-MCP-STATUS",
        category="router",
        surface="routers/mcp_status.py",
        name="mcp_status (2 routes: connector health check and refresh)",
        disposition="retain",
        owner_brief="RIALU-004",
        test_ref="tests/test_mcp_status.py",
        rationale="Retain read-only MCP health checks.",
    ),
    CapabilityEntry(
        capability_id="RTR-USAGE",
        category="router",
        surface="routers/usage.py",
        name="usage (5 routes: Anthropic CSV import, summary, breakdown)",
        disposition="adapt",
        owner_brief="RIALU-COST-001",
        test_ref="tests/test_usage.py",
        rationale="Retain CSV import/summary; fix DEF-COST-07 EUR-in-cost_usd labelling under COST-001.",
    ),
    CapabilityEntry(
        capability_id="RTR-SENTINEL",
        category="router",
        surface="routers/sentinel.py",
        name="sentinel (7 routes: 5 read proxy + 2 privileged settings GET/PATCH)",
        disposition="isolate",
        owner_brief="RIALU-SEC-001 / RIALU-008",
        test_ref="tests/test_sentinel.py",
        rationale="Retain threat read proxy with IP path validation (SEC-001); isolate /api/sentinel/settings mutations behind private control gate (008).",
    ),
    CapabilityEntry(
        capability_id="RTR-MILESTONE-REVIEW",
        category="router",
        surface="routers/milestone_review.py",
        name="milestone_review (2 routes: automated GitHub milestone verification and log)",
        disposition="adapt",
        owner_brief="RIALU-007",
        test_ref="tests/test_milestone_review.py",
        rationale="Convert auto-completion to proposal-only under RIALU-007 so automated observations never silently mark owner milestones complete.",
    ),
    CapabilityEntry(
        capability_id="RTR-MNEMOS",
        category="router",
        surface="routers/mnemos.py",
        name="mnemos (3 routes: stats, search, ingest proxy)",
        disposition="adapt",
        owner_brief="RIALU-002 / RIALU-007",
        test_ref="tests/test_mnemos.py, tests/test_mnemos_proxy.py",
        rationale="Retain behind provider-neutral recall interface in 002; move fire-and-forget ingest to durable v2_outbox_events in 007.",
    ),
    CapabilityEntry(
        capability_id="RTR-GITHUB",
        category="router",
        surface="routers/github.py",
        name="github (5 routes: repo discovery, untracked list, adopt, create, refresh)",
        disposition="adapt",
        owner_brief="RIALU-003 / RIALU-SEC-001",
        test_ref="tests/test_github.py",
        rationale="Extend for multi-repo linkage and private=True default in 003; read GITHUB_PAT per-call in SEC-001.",
    ),
    CapabilityEntry(
        capability_id="RTR-EXPORT",
        category="router",
        surface="routers/export.py",
        name="export (5 routes: CSV exports for projects, worklog, budget, usage, sentinel)",
        disposition="retain",
        owner_brief="RIALU-001 / RIALU-006",
        test_ref="tests/test_export.py",
        rationale="Retain read-only CSV exports unchanged.",
    ),
    CapabilityEntry(
        capability_id="RTR-DECISIONS",
        category="router",
        surface="routers/decisions.py",
        name="decisions (4 routes: list, get, create, respond)",
        disposition="adapt",
        owner_brief="RIALU-001 / RIALU-007",
        test_ref="tests/test_decisions.py",
        rationale="Preserve v1 decision queue; add DEC-001 authoritative register storage seam in 001 and replace hardcoded 'user' + wire private approval in 007.",
    ),
    CapabilityEntry(
        capability_id="RTR-AGENTS",
        category="router",
        surface="routers/agents.py",
        name="agents (4 routes: registry, heartbeat, event ingest, timeline)",
        disposition="adapt",
        owner_brief="RIALU-SEC-001 / RIALU-005",
        test_ref="tests/test_faire_hub.py",
        rationale="Harden HMAC fail-closed + replay protection in SEC-001; project into v2_sessions and v2_events in 005.",
    ),
    CapabilityEntry(
        capability_id="RTR-COMMITS",
        category="router",
        surface="routers/commits.py",
        name="commits (2 routes: per-project and global commit activity)",
        disposition="retain",
        owner_brief="RIALU-001 / RIALU-006",
        test_ref="tests/test_commits.py, tests/test_commit_worklog.py",
        rationale="Retain commit activity endpoints.",
    ),
    CapabilityEntry(
        capability_id="RTR-DIVERGENCE",
        category="router",
        surface="routers/divergence.py",
        name="divergence (3 routes: run, latest, history — activity & narrative staleness)",
        disposition="retain",
        owner_brief="RIALU-001 / RIALU-007",
        test_ref="tests/test_divergence.py",
        rationale="Retain orthogonal activity-vs-status and narrative-staleness digest.",
    ),
    CapabilityEntry(
        capability_id="RTR-SPEND",
        category="router",
        surface="routers/spend.py",
        name="spend (3 routes: Suim rollup receiver POST, summary, recent)",
        disposition="retain",
        owner_brief="RIALU-001 / RIALU-COST-001",
        test_ref="tests/test_spend.py",
        rationale="Preserve Suim idempotent accept-not-reject wire contract verbatim; slugs.py provides dated project_for_slug for future summary attribution.",
    ),
    CapabilityEntry(
        capability_id="RTR-BRIEFS",
        category="router",
        surface="routers/briefs.py",
        name="briefs (2 routes: list outstanding briefs, trigger GitHub scan)",
        disposition="adapt",
        owner_brief="RIALU-001 / RIALU-009",
        test_ref="tests/test_briefs.py",
        rationale="Preserve 5-state + unknown brief status vocabulary; v2_brief_revisions adds commit/hash pinning; 009 handles non-default branches.",
    ),
    CapabilityEntry(
        capability_id="RTR-LIFECYCLE",
        category="router",
        surface="routers/lifecycle.py",
        name="lifecycle (2 routes: Rian lifecycle batch receiver, GitHub start-date fallback, census)",
        disposition="retain",
        owner_brief="RIALU-001 / RIALU-009",
        test_ref="tests/test_lifecycle.py",
        rationale="Preserve monotonic Rian lifecycle ingestion and project census.",
    ),
)


MCP_TOOL_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry(
        capability_id="MCP-LIST-PROJECTS",
        category="mcp_tool",
        surface="mcp_server.py",
        name="list_projects",
        disposition="retain",
        owner_brief="RIALU-004",
        test_ref="tests/test_mcp_projects_crud.py, tests/test_mcp_oauth.py",
        rationale="Preserve lean portfolio projection and commits_since_narrative budget.",
    ),
    CapabilityEntry(
        capability_id="MCP-GET-PROJECT",
        category="mcp_tool",
        surface="mcp_server.py",
        name="get_project",
        disposition="retain",
        owner_brief="RIALU-004",
        test_ref="tests/test_mcp_projects_crud.py",
        rationale="Preserve single-project full record read.",
    ),
    CapabilityEntry(
        capability_id="MCP-CREATE-PROJECT",
        category="mcp_tool",
        surface="mcp_server.py",
        name="create_project",
        disposition="adapt",
        owner_brief="RIALU-003 / RIALU-004",
        test_ref="tests/test_mcp_projects_crud.py",
        rationale="Preserve existing signature in 001; adopt slugs.py collision-safe derivation in 003/004 without silent v1 breakage.",
    ),
    CapabilityEntry(
        capability_id="MCP-UPDATE-PROJECT",
        category="mcp_tool",
        surface="mcp_server.py",
        name="update_project",
        disposition="adapt",
        owner_brief="RIALU-003 / RIALU-004",
        test_ref="tests/test_mcp_update_project.py",
        rationale="Preserve existing signature in 001; explicit slug rename UX deferred to 003/004.",
    ),
    CapabilityEntry(
        capability_id="MCP-BRIEFS",
        category="mcp_tool",
        surface="mcp_server.py",
        name="briefs",
        disposition="retain",
        owner_brief="RIALU-004",
        test_ref="tests/test_briefs.py",
        rationale="Preserve lean outstanding-briefs projection.",
    ),
    CapabilityEntry(
        capability_id="MCP-PROJECT-CENSUS",
        category="mcp_tool",
        surface="mcp_server.py",
        name="project_census",
        disposition="retain",
        owner_brief="RIALU-004",
        test_ref="tests/test_lifecycle.py",
        rationale="Preserve derived started_at census without confusing registration date.",
    ),
    CapabilityEntry(
        capability_id="MCP-MACHINE-LOADS",
        category="mcp_tool",
        surface="mcp_server.py",
        name="machine_loads",
        disposition="retain",
        owner_brief="RIALU-004 / RIALU-005",
        test_ref="tests/test_teas_telemetry.py",
        rationale="Preserve NULL-safe 1-minute load average read.",
    ),
)


V1_TABLE_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry("TBL-PROJECTS", "v1_table", "db.py", "projects", "retain", "RIALU-001", "tests/test_db.py, tests/test_projects.py", "Preserved intact; linked 1:1 to v2_projects via legacy_project_id and project_slug_history without reassigning IDs or slugs."),
    CapabilityEntry("TBL-MILESTONES", "v1_table", "db.py", "milestones", "retain", "RIALU-001 / RIALU-007", "tests/test_projects.py", "Preserved intact; linked via v2_entity_aliases."),
    CapabilityEntry("TBL-SESSIONS", "v1_table", "db.py", "sessions", "retain", "RIALU-001 / RIALU-005", "tests/test_projects.py", "Preserved intact; linked via v2_entity_aliases and v2_sessions.legacy_session_id."),
    CapabilityEntry("TBL-WORKLOG", "v1_table", "db.py", "worklog", "retain", "RIALU-001", "tests/test_worklog.py, tests/test_commit_worklog.py", "Preserved intact; linked via v2_entity_aliases."),
    CapabilityEntry("TBL-BUDGET", "v1_table", "db.py", "budget", "retain", "RIALU-COST-001", "tests/test_budget.py", "Preserved intact (EUR stored in cost_gbp column); extended by COST-001."),
    CapabilityEntry("TBL-API-REGISTRY", "v1_table", "db.py", "api_registry", "retain", "RIALU-COST-001", "tests/test_budget.py", "Preserved intact for COST-001."),
    CapabilityEntry("TBL-API-PROJECT-MAP", "v1_table", "db.py", "api_project_map", "retain", "RIALU-COST-001", "tests/test_budget.py", "Preserved intact for COST-001."),
    CapabilityEntry("TBL-API-USAGE", "v1_table", "db.py", "api_usage", "retain", "RIALU-COST-001", "tests/test_budget.py", "Preserved intact for COST-001."),
    CapabilityEntry("TBL-DEPLOYMENTS-CACHE", "v1_table", "db.py", "deployments_cache", "retain", "RIALU-001 / RIALU-COST-001", "tests/test_deployments.py", "Preserved intact; linked stably via v2_deploy_links."),
    CapabilityEntry("TBL-DEPLOY-HISTORY", "v1_table", "db.py", "deploy_history", "adapt", "RIALU-COST-001 (writer) / RIALU-001 (stable link)", "tests/test_deployments.py, tests/v2/test_rialu_001_g2_migrations_and_slugs.py", "Zero-writer status verified in AUDIT-001 (DEF-DB-01): table retained intact and linked via v2_deploy_links; RIALU-COST-001 owns eventual poller write path.", notes="zero_writer_status=verified"),
    CapabilityEntry("TBL-MACHINE-HEARTBEATS", "v1_table", "db.py", "machine_heartbeats", "retain", "RIALU-001 / RIALU-005", "tests/test_machines.py, tests/test_teas_telemetry.py", "Preserved intact; linked via v2_entity_aliases and projected to v2_machines in 005."),
    CapabilityEntry("TBL-AGENT-ACTIONS", "v1_table", "db.py", "agent_actions", "isolate", "RIALU-008", "tests/test_machines.py", "Preserved for v1 compatibility; hosted action dispatch superseded by private authority + Timire claims in 008."),
    CapabilityEntry("TBL-TERMINAL-SESSIONS", "v1_table", "db.py", "terminal_sessions", "isolate", "RIALU-008", "tests/test_pty_terminal.py", "Preserved intact; terminal control moves to private console in 008."),
    CapabilityEntry("TBL-MILESTONE-REVIEW-LOG", "v1_table", "db.py", "milestone_review_log", "retain", "RIALU-007", "tests/test_milestone_review.py", "Preserved intact; converted to proposal provenance in 007."),
    CapabilityEntry("TBL-ANTHROPIC-USAGE", "v1_table", "db.py", "anthropic_usage", "retain", "RIALU-COST-001", "tests/test_usage.py", "Preserved intact; DEF-COST-07 addressed in COST-001."),
    CapabilityEntry("TBL-AGENTS", "v1_table", "db.py", "agents", "retain", "RIALU-001 / RIALU-005", "tests/test_faire_hub.py", "Preserved intact; linked via v2_entity_aliases."),
    CapabilityEntry("TBL-DECISIONS", "v1_table", "db.py", "decisions", "adapt", "RIALU-001 / RIALU-007", "tests/test_decisions.py, tests/v2/test_rialu_001_g4_verdicts_and_dec001.py", "Preserved intact for Faire decision queue; linked via v2_entity_aliases alongside additive DEC-001 v2_decisions seam."),
    CapabilityEntry("TBL-AGENT-EVENTS", "v1_table", "db.py", "agent_events", "retain", "RIALU-001 / RIALU-005", "tests/test_faire_hub.py", "Preserved intact; v2_events provides append-only provenance with idempotency."),
    CapabilityEntry("TBL-GITHUB-REPOS", "v1_table", "db.py", "github_repos", "retain", "RIALU-001 / RIALU-003", "tests/test_github.py", "Preserved intact; multi-repo mapping added in v2_repositories."),
    CapabilityEntry("TBL-DIVERGENCE-LOG", "v1_table", "db.py", "divergence_log", "retain", "RIALU-001 / RIALU-007", "tests/test_divergence.py", "Preserved intact."),
    CapabilityEntry("TBL-PROJECT-SPEND", "v1_table", "db.py", "project_spend", "retain", "RIALU-001 / RIALU-COST-001", "tests/test_spend.py", "Preserved intact; never rewritten on slug rename (resolved via project_slug_history)."),
    CapabilityEntry("TBL-BRIEFS", "v1_table", "db.py", "briefs", "retain", "RIALU-001 / RIALU-009", "tests/test_briefs.py", "Preserved intact; immutable revision pinning added in v2_brief_revisions."),
    CapabilityEntry("TBL-LIFECYCLE-RUNS", "v1_table", "db.py", "lifecycle_runs", "retain", "RIALU-001 / RIALU-009", "tests/test_lifecycle.py", "Preserved intact."),
)


POLLER_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry("POL-FLY", "poller", "poller.py", "poll_flyio", "adapt", "RIALU-COST-001", "tests/test_deployments.py", "Retain 60s Fly status poll; COST-001 owns adding deploy_history writes."),
    CapabilityEntry("POL-RAILWAY", "poller", "poller.py", "poll_railway", "adapt", "RIALU-COST-001", "tests/test_deployments.py", "Retain 60s Railway status poll; COST-001 owns deploy_history instrumentation."),
    CapabilityEntry("POL-FLY-BILLING", "poller", "poller.py", "poll_fly_billing", "adapt", "RIALU-COST-001", "tests/test_budget.py (0% coverage gap tracked)", "Currently 0% unit coverage; COST-001 owns synthetic fixtures and billing adapter."),
    CapabilityEntry("POL-GITHUB-LOC", "poller", "poller.py", "poll_github_loc", "retain", "RIALU-005", "tests/test_worklog_loc.py", "Retain 6h LOC poll."),
    CapabilityEntry("POL-GITHUB-REPOS", "poller", "poller.py", "poll_github_repos", "retain", "RIALU-003", "tests/test_github.py", "Retain 6h repo cache poll."),
    CapabilityEntry("POL-BRIEFS", "poller", "poller.py", "poll_briefs", "adapt", "RIALU-009", "tests/test_briefs.py", "Retain 6h brief scan; account for non-default branches in 009."),
    CapabilityEntry("POL-STATUS-SYNC", "poller", "poller.py", "sync_project_status", "adapt", "RIALU-009", "tests/test_status_sync.py", "Disable automatic shipped promotion in 009 so owner decisions govern closure/shipping."),
)


AGENT_AND_SPA_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry("AGT-TELEMETRY", "worker_agent", "agent/rialu-agent.py", "HeartbeatPacer, per-die CPU/GPU/load_1m telemetry, repo scan", "adapt", "RIALU-005", "tests/test_agent.py, tests/test_teas_telemetry.py", "Retain HeartbeatPacer and per-die telemetry; stop shipping raw last_lines and stop .env scan in 005."),
    CapabilityEntry("AGT-TERMINAL-ACTIONS", "worker_agent", "agent/rialu-agent.py", "PTY terminal, tmux pane attach/send_keys, handle_action (git_pull, process_kill, start/stop_cc_session, init_repo)", "isolate", "RIALU-005 / RIALU-008", "tests/test_pty_terminal.py (handle_action 0% coverage tracked)", "Isolate all remote execution actions behind Timire claims and private authority in 008; enforce REPO_DIRS containment in 005."),
    CapabilityEntry("SPA-BROWSER-VIEWS", "browser_spa", "static/index.html + static/term.html", "8 tabs (projects, worklog, machines, deployments, sentinel, budget, mnemos, mcp), 4 layouts, 4 themes, popout terminal", "adapt", "RIALU-006", "Browser SPA 0% automated coverage (tracked)", "Self-host 4 CDN assets, add WCAG 2.2 accessibility + 5 palettes + Decisions/Timeline views in 006."),
)


FAIRE_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry("FAIRE-PROJECTS-CONSTELLATIONS", "faire_desktop", "faire/src/main.js", "Project cards, filters, God Mode constellation grouping", "retire_candidate", "RIALU-010", "AUDIT-001 G2", "Full overlap with Rialú browser SPA; retirement evaluated in 010."),
    CapabilityEntry("FAIRE-CONTEXT-MNEMOS", "faire_desktop", "faire/src/main.js", "Context slide-out pane + inline Mnemos recall", "adapt", "RIALU-002 / RIALU-006", "AUDIT-001 G2", "Absorb inline contextual recall into Rialú browser investigation/project views."),
    CapabilityEntry("FAIRE-DECISIONS-TIMELINE", "faire_desktop", "faire/src/index.html + src/main.js", "Decisions queue tab, attention banner, aggregated activity Timeline tab", "adapt", "RIALU-006 / RIALU-007", "AUDIT-001 G2", "Backends exist in Rialú; build accessible browser UI in 006/007."),
    CapabilityEntry("FAIRE-DECISION-POPUP", "faire_desktop", "faire/src/decision-popup.html", "Always-on-top native decision popup window", "defer", "RIALU-006 / RIALU-010", "AUDIT-001 G2 (broken action='expired')", "Desktop-only UX with broken expiry action; evaluate optional thin shell in 010; never confers execution authority."),
    CapabilityEntry("FAIRE-AUTO-APPROVE-CONFIG", "faire_desktop", "faire/src/main.js (Config tab)", "Auto-approve rule builder", "isolate", "RIALU-008 / RIALU-010", "AUDIT-001 G2 (broken PUT drop)", "Conflicts with RIALU-000 single private authority; do not restore hosted auto-approve."),
    CapabilityEntry("FAIRE-WATCH-FIRST-CC", "faire_desktop", "faire/src/cc-terminal.html", "Watch-first Claude session mirror window", "adapt", "RIALU-006 / RIALU-008", "AUDIT-001 G2 (unauth WS drift)", "Absorb watch-first UX pattern into private console (006/008); legacy WS client is drifted/unauthenticated."),
    CapabilityEntry("FAIRE-TAURI-COMMANDS", "faire_desktop", "faire/src-tauri/src/lib.rs", "9 Tauri commands (get_config, api_proxy, kill_process, take_screenshot, open_claude_code, cc_session_start, cc_session_stop, open_teas, init_project_repo)", "isolate", "RIALU-008 / RIALU-010", "AUDIT-001 G2", "Desktop-only local execution surface with shell/kill risks; isolate/replace via private plane and assess thin shell vs retirement in 010."),
    CapabilityEntry("FAIRE-BROKEN-INTERFACES", "faire_desktop", "faire/src/* + tests/faire.spec.js", "6 broken/drifted interfaces (unauth /ws/pane, missing cf_preflight, dropped auto_approve_rules, action='expired', unrouted #/projects/{id}, missing src/dreaming.html)", "retire_candidate", "RIALU-010", "AUDIT-001 G2", "Documented as broken/drifted in source audit; include in 010 G4 retirement assessment."),
)


TIMIRE_DISPOSITIONS: tuple[CapabilityEntry, ...] = (
    CapabilityEntry("TIMIRE-STORAGE-CLI", "timire", "timire/timire.py", "SQLite schema v2 (jobs, machines, meta) and 11 CLI subcommands (add, run, status, standup, log, hold, release, set, done, fail, note)", "adapt", "TIMIRE-SEC-001 / RIALU-008", "AUDIT-001 G2 + TIMIRE-SEC-001 W0", "Keep Timire independently deployable; add atomic CAS claims and externally signed grant verification under TIMIRE-SEC-001 after accepted RIALU-000-R2."),
    CapabilityEntry("TIMIRE-MCP", "timire", "timire/timire_mcp.py", "10 Timire MCP tools (status, job_detail, log, standup, add, release_job, hold_machine, release_machine, job_done, job_fail)", "isolate", "TIMIRE-SEC-001 / RIALU-008", "TIMIRE-SEC-001 W0", "Currently exposes release_job/release_machine/job_done/job_fail on same bearer token as add; split/gate behind signed private grants in TIMIRE-SEC-001."),
    CapabilityEntry("TIMIRE-P06A-PLACEMENT", "timire", "timire/PRD.md §11", "P06a intelligent workload placement, thermal headroom, reservations, DEFERRED decisions", "defer", "RIALU-008 / TIMIRE-SEC-001", "AUDIT-001 G2 (spec-only)", "Spec-only at pinned commit 2cee19f; share P06a parity vectors via GATE-008-PARITY-0."),
)


UNVERIFIED_ENTRIES: tuple[CapabilityEntry, ...] = (
    CapabilityEntry(
        capability_id="UNV-LIVE-DEPLOYED-STATE",
        category="unverified",
        surface="production (Fly.io / Cloudflare Access / live SQLite)",
        name="Live production database rows, DNS/Access rules, Fly secrets, and deployed image drift",
        disposition="unverified",
        owner_brief="RIALU-009 / RIALU-010",
        test_ref="N/A (offline-only scope)",
        rationale="Out of scope for offline CPU-only RIALU-001 execution; must be verified only under explicit live qualification decision.",
        verified_in_source=False,
    ),
    CapabilityEntry(
        capability_id="UNV-FAIRE-RUNTIME-BUILD",
        category="unverified",
        surface="todd427/faire (Rust/Tauri build & Playwright E2E)",
        name="Faire desktop runtime execution and Playwright E2E suite",
        disposition="unverified",
        owner_brief="RIALU-010",
        test_ref="Blocked offline (missing Rust/Tauri/Playwright toolchains and live API + missing src/dreaming.html)",
        rationale="Explicitly marked unverifiable offline in AUDIT-001 G4.",
        verified_in_source=False,
    ),
    CapabilityEntry(
        capability_id="UNV-LIVE-HARDWARE-TELEMETRY",
        category="unverified",
        surface="Fleet hosts (multi-GPU thermal/VRAM/process telemetry & Timire live queue)",
        name="Live multi-GPU telemetry streams and running host scheduler state",
        disposition="unverified",
        owner_brief="RIALU-005 / RIALU-008",
        test_ref="N/A (synthetic fixtures only)",
        rationale="Protected live research hosts are never touched during offline engineering exercises.",
        verified_in_source=False,
    ),
    CapabilityEntry(
        capability_id="UNV-EXTERNAL-PROVIDER-APIS",
        category="unverified",
        surface="External APIs (Fly GraphQL/billing, Railway GraphQL, GitHub REST, Mnemos, Sentinel, Suim)",
        name="Live external provider responses and credentials",
        disposition="unverified",
        owner_brief="RIALU-COST-001 / RIALU-005 / RIALU-008",
        test_ref="Mocked/synthetic fixtures only",
        rationale="Network side effects are disabled under RIALU_TEST=1; external contract drift is not live-verified here.",
        verified_in_source=False,
    ),
)


ALL_CAPABILITIES: tuple[CapabilityEntry, ...] = (
    ROUTER_DISPOSITIONS
    + MCP_TOOL_DISPOSITIONS
    + V1_TABLE_DISPOSITIONS
    + POLLER_DISPOSITIONS
    + AGENT_AND_SPA_DISPOSITIONS
    + FAIRE_DISPOSITIONS
    + TIMIRE_DISPOSITIONS
    + UNVERIFIED_ENTRIES
)


def inventory_summary() -> dict[str, int]:
    """Return counts by category and disposition for verification and reporting."""
    by_category: dict[str, int] = {}
    by_disposition: dict[str, int] = {}
    for entry in ALL_CAPABILITIES:
        by_category[entry.category] = by_category.get(entry.category, 0) + 1
        by_disposition[entry.disposition] = by_disposition.get(entry.disposition, 0) + 1
    return {
        "total": len(ALL_CAPABILITIES),
        "verified_in_source": sum(1 for e in ALL_CAPABILITIES if e.verified_in_source),
        "unverified_entries": sum(1 for e in ALL_CAPABILITIES if not e.verified_in_source),
        **{f"cat_{k}": v for k, v in sorted(by_category.items())},
        **{f"disp_{k}": v for k, v in sorted(by_disposition.items())},
    }
