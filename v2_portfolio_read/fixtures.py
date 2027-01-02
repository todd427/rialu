"""
v2_portfolio_read/fixtures.py — Deterministic, anonymized, synthetic fixtures
for portfolio, Git evidence, System read-model domains, and Foxxe-MCP fleet
reconciliation.

STRICT BOUNDARY:
- 100% synthetic / anonymized data; zero real DB rows, zero live host data,
  zero real IPs, zero credentials or secret paths.
- Disposable SQLite fixture builder faithfully mirrors the exact 23-table v1
  schema in `db.py` (without importing or modifying `db.py` or migrating anything).
- MCP manifest fixture faithfully mirrors the 14-entry `fleet.toml` schema at
  Foxxe-MCP commit `3e69120` and the 6-entry static list from Rialú `main`
  `8ca353fc`, including evidenced `ainm`/`ainm-ay` aliases and optional
  unevidenced `ainm3` test vectors.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_AS_OF_UTC = "2027-01-02T12:00:00.000Z"

# Exact mirror of the 23 active v1 SQLite tables from db.py (read-only fixture schema)
V1_FIXTURE_SCHEMA_SQL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS projects (
        id                   INTEGER PRIMARY KEY AUTOINCREMENT,
        name                 TEXT NOT NULL,
        slug                 TEXT NOT NULL UNIQUE,
        phase                TEXT,
        status               TEXT NOT NULL DEFAULT 'development',
        notes                TEXT,
        repo_url             TEXT,
        site_url             TEXT,
        machine              TEXT,
        platform             TEXT,
        constellation        TEXT,
        runtime              TEXT,
        health               TEXT,
        health_checked_at    TEXT,
        revisit_trigger      TEXT,
        narrative_written_at TEXT,
        narrative_health     TEXT,
        cc_session_id        TEXT,
        cost_limit_hr        REAL DEFAULT 1.0,
        auto_approve_rules   TEXT,
        first_seen           TEXT,
        last_seen            TEXT,
        started_at           TEXT,
        started_at_source    TEXT,
        created_at           TEXT NOT NULL,
        updated_at           TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS milestones (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id  INTEGER NOT NULL REFERENCES projects(id),
        title       TEXT NOT NULL,
        due_date    TEXT,
        done        INTEGER NOT NULL DEFAULT 0,
        sort_order  INTEGER NOT NULL DEFAULT 0,
        created_at  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id       INTEGER NOT NULL REFERENCES projects(id),
        session_type     TEXT NOT NULL DEFAULT 'code',
        notes            TEXT,
        started_at       TEXT NOT NULL,
        ended_at         TEXT,
        duration_minutes INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS worklog (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id    INTEGER NOT NULL REFERENCES projects(id),
        date          TEXT NOT NULL,
        minutes       INTEGER NOT NULL,
        session_type  TEXT NOT NULL DEFAULT 'code',
        notes         TEXT,
        lines_added   INTEGER DEFAULT 0,
        lines_removed INTEGER DEFAULT 0,
        created_at    TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS budget (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        platform     TEXT NOT NULL,
        service_name TEXT NOT NULL,
        cost_gbp     REAL NOT NULL DEFAULT 0,
        period       TEXT NOT NULL DEFAULT 'monthly',
        active       INTEGER NOT NULL DEFAULT 1,
        notes        TEXT,
        created_at   TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_registry (
        id                 INTEGER PRIMARY KEY AUTOINCREMENT,
        name               TEXT NOT NULL,
        provider           TEXT NOT NULL,
        auth_key_ref       TEXT,
        billing_model      TEXT NOT NULL DEFAULT 'per_token',
        cost_unit          TEXT,
        cost_per_unit_gbp  REAL DEFAULT 0,
        billing_url        TEXT,
        usage_api_endpoint TEXT,
        notes              TEXT,
        active             INTEGER NOT NULL DEFAULT 1,
        created_at         TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_project_map (
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        api_id            INTEGER NOT NULL REFERENCES api_registry(id),
        project_id        INTEGER NOT NULL REFERENCES projects(id),
        usage_description TEXT,
        is_primary        INTEGER NOT NULL DEFAULT 0,
        UNIQUE(api_id, project_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_usage (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        api_id       INTEGER NOT NULL REFERENCES api_registry(id),
        project_id   INTEGER REFERENCES projects(id),
        period_start TEXT,
        period_end   TEXT,
        tokens_in    INTEGER,
        tokens_out   INTEGER,
        call_count   INTEGER,
        cost_gbp     REAL,
        source       TEXT NOT NULL DEFAULT 'manual',
        raw_response TEXT,
        recorded_at  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS deployments_cache (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        platform            TEXT NOT NULL,
        service_name        TEXT NOT NULL UNIQUE,
        status              TEXT NOT NULL DEFAULT 'unknown',
        last_deploy_at      TEXT,
        url                 TEXT,
        last_commit_hash    TEXT,
        last_commit_message TEXT,
        deploy_duration_s   INTEGER,
        checked_at          TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS deploy_history (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        service_name   TEXT NOT NULL,
        platform       TEXT NOT NULL,
        result         TEXT NOT NULL DEFAULT 'unknown',
        commit_hash    TEXT,
        commit_message TEXT,
        duration_s     INTEGER,
        deployed_at    TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS machine_heartbeats (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        machine_name   TEXT NOT NULL,
        cpu_pct        REAL,
        ram_pct        REAL,
        gpu_pct        REAL,
        cpu_temp_c     REAL,
        processes_json TEXT,
        repos_json     TEXT,
        gpus_json      TEXT,
        load_1m        REAL,
        received_at    TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_actions (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        machine_name TEXT NOT NULL,
        action_type  TEXT NOT NULL,
        payload      TEXT,
        status       TEXT NOT NULL DEFAULT 'pending',
        result       TEXT,
        created_at   TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS terminal_sessions (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        machine_name TEXT NOT NULL,
        channel_id   TEXT NOT NULL UNIQUE,
        pane_id      TEXT,
        opened_at    TEXT NOT NULL,
        closed_at    TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS milestone_review_log (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        milestone_id    INTEGER NOT NULL REFERENCES milestones(id),
        project_name    TEXT NOT NULL,
        milestone_title TEXT NOT NULL,
        action          TEXT NOT NULL,
        evidence        TEXT,
        reviewed_at     TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS anthropic_usage (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        usage_date     TEXT NOT NULL,
        model          TEXT NOT NULL,
        api_key_name   TEXT,
        input_tokens   INTEGER NOT NULL DEFAULT 0,
        cache_write_5m INTEGER NOT NULL DEFAULT 0,
        cache_write_1h INTEGER NOT NULL DEFAULT 0,
        cache_read     INTEGER NOT NULL DEFAULT 0,
        output_tokens  INTEGER NOT NULL DEFAULT 0,
        web_searches   INTEGER NOT NULL DEFAULT 0,
        cost_usd       REAL NOT NULL DEFAULT 0,
        imported_at    TEXT NOT NULL,
        UNIQUE(usage_date, model, api_key_name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agents (
        id         TEXT PRIMARY KEY,
        machine    TEXT NOT NULL,
        name       TEXT NOT NULL,
        status     TEXT NOT NULL DEFAULT 'offline',
        last_seen  TEXT,
        config     TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS decisions (
        id           TEXT PRIMARY KEY,
        project_id   INTEGER NOT NULL REFERENCES projects(id),
        trigger_type TEXT NOT NULL,
        priority     INTEGER DEFAULT 5,
        status       TEXT DEFAULT 'pending',
        payload      TEXT NOT NULL,
        context_refs TEXT,
        agent_id     TEXT REFERENCES agents(id),
        timeout_secs INTEGER DEFAULT 300,
        defer_until  TEXT,
        response     TEXT,
        responded_by TEXT,
        created_at   TEXT NOT NULL,
        resolved_at  TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_events (
        id         TEXT PRIMARY KEY,
        agent_id   TEXT NOT NULL REFERENCES agents(id),
        project_id INTEGER REFERENCES projects(id),
        event_type TEXT NOT NULL,
        payload    TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS github_repos (
        id          INTEGER PRIMARY KEY,
        full_name   TEXT NOT NULL UNIQUE,
        name        TEXT NOT NULL,
        description TEXT,
        html_url    TEXT NOT NULL,
        language    TEXT,
        private     INTEGER NOT NULL DEFAULT 0,
        fork        INTEGER NOT NULL DEFAULT 0,
        archived    INTEGER NOT NULL DEFAULT 0,
        stars       INTEGER NOT NULL DEFAULT 0,
        pushed_at   TEXT,
        created_at  TEXT,
        checked_at  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS divergence_log (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id   INTEGER NOT NULL REFERENCES projects(id),
        project_name TEXT NOT NULL,
        flag         TEXT NOT NULL,
        detail       TEXT,
        window_days  INTEGER NOT NULL DEFAULT 30,
        checked_at   TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_spend (
        rollup_key    TEXT PRIMARY KEY,
        project_id    TEXT,
        window_start  TEXT NOT NULL,
        window_end    TEXT NOT NULL,
        cost_usd      REAL NOT NULL,
        input_tokens  INTEGER NOT NULL,
        output_tokens INTEGER NOT NULL,
        received_at   TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS briefs (
        repo        TEXT NOT NULL,
        path        TEXT NOT NULL,
        title       TEXT,
        status      TEXT NOT NULL,
        authored    TEXT,
        age_days    INTEGER NOT NULL,
        last_commit TEXT,
        scanned_at  TEXT NOT NULL,
        PRIMARY KEY (repo, path)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lifecycle_runs (
        id          INTEGER PRIMARY KEY,
        source      TEXT NOT NULL,
        run_at      TEXT NOT NULL,
        received_at TEXT NOT NULL,
        matched     INTEGER NOT NULL,
        unmatched   INTEGER NOT NULL,
        payload     TEXT NOT NULL
    )
    """,
)


# ── Foxxe-MCP 14-entry Manifest TOML Fixture (structural mirror of 3e69120) ──

SYNTHETIC_FLEET_TOML = """
# Synthetic replayable fixture mirroring Foxxe-MCP fleet.toml at commit 3e69120.
# Fourteen manifest entries: thirteen Fly apps + one local systemd server (timire).

[[server]]
name = "ainm"
app = "ainm-foxxelabs"
migrated = true
bound = true
shape = "serve"
note = "OAUTH PILOT 2026-12-11 (foxxe-mcp 0.6.2 + mcp 1.30.0). Past 2026-09-04 incident: /health green while authenticated /mcp returned 421."

[[server]]
name = "tomhas"
app = "tomhas-foxxelabs"
migrated = true
bound = true
shape = "mounted"
note = "Mounted FastAPI shape on foxxe-mcp 0.5.0."

[[server]]
name = "taithi"
app = "taithi"
migrated = true
bound = true
shape = "serve"
deploy_args = ". --config mcp/fly.toml --dockerfile mcp/Dockerfile"
note = "Auto-stop suspend with min_machines_running = 0; foxxe-mcp 0.5.0."

[[server]]
name = "rialu"
app = "rialu"
migrated = true
bound = true
shape = "mounted"
note = "OAuth owner gate 2026-12-12 on foxxe-mcp 0.6.2 + mcp 1.30.0; vault removed 2026-06-03."

[[server]]
name = "eric"
app = "mark-foxxelabs"
migrated = true
bound = true
shape = "mounted"
repo = "mark"
note = "Serves eric.foxxelabs.ie/mcp from repo mark on foxxe-mcp 0.5.0."

[[server]]
name = "fiosru"
app = "fiosru-foxxelabs"
migrated = true
bound = true
shape = "serve"
note = "Hash-pinned lockfile on foxxe-mcp 0.5.0 + mcp 1.29.1."

[[server]]
name = "mnemos"
app = "mnemos"
migrated = true
bound = true
shape = "mounted"
note = "OAuth owner gate + provenance on foxxe-mcp 0.6.2 + mcp 1.30.0."

[[server]]
name = "flyer"
app = "fly-mcp-foxxelabs"
migrated = true
bound = true
shape = "serve"
repo = "mnemos/mcp-servers/fly-mcp"
note = "Advertises serverInfo name FlyMCP; foxxe-mcp 0.5.0 + mcp 1.30.0."

[[server]]
name = "git-mcp"
app = "git-mcp-foxxelabs"
migrated = true
bound = true
shape = "serve"
note = "OAuth owner gate 2026-12-12 on foxxe-mcp 0.6.2 + mcp 1.30.0."

[[server]]
name = "taisce"
app = "taisce"
migrated = true
bound = true
shape = "mounted"
note = "Vault server; non-fatal MCP init; CanonicalHostMiddleware; foxxe-mcp 0.5.0 + mcp 1.30.0."

[[server]]
name = "timire"
app = ""
migrated = true
bound = true
shape = "serve"
repo = "timire"
note = "Local systemd service on Daisy over Feith mesh; app='' deliberate so cloud probes skip."

[[server]]
name = "sentinel"
app = "sentinel-foxxelabs"
migrated = true
bound = true
shape = "mounted"
note = "Stateful stateless_http=False on foxxe-mcp 0.5.0 + mcp 1.29.1."

[[server]]
name = "testy"
app = "testy-foxxelabs"
migrated = true
bound = true
shape = "serve"
note = "Client-behaviour probe server on foxxe-mcp 0.5.4 + mcp 1.30.0."

[[server]]
name = "testy-auth"
app = "testy-auth-foxxelabs"
migrated = true
bound = true
shape = "serve"
repo = "testy"
deploy_args = "-c fly.probe.toml"
note = "Second deployment of testy repo for OAuth dance probing; single machine, in-memory state; foxxe-mcp 0.5.4."
"""

# Exact mirror of the 6-entry static MCP_SERVERS list in routers/mcp_status.py (main 8ca353fc)
LEGACY_STATIC_MCP_SERVERS: tuple[dict[str, Any], ...] = (
    {
        "name": "Rialú",
        "url": "https://rialu.ie",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "DevOps command centre — vault + projects",
    },
    {
        "name": "Sentinel",
        "url": "https://sentinel-foxxelabs.fly.dev",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "IP threat intelligence",
    },
    {
        "name": "Mnemos",
        "url": "https://mnemos.foxxelabs.ie",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "Personal memory system",
    },
    {
        "name": "git-mcp",
        "url": "https://git-mcp-foxxelabs.fly.dev",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "Git operations",
    },
    {
        "name": "Flyer",
        "url": "https://fly-mcp-foxxelabs.fly.dev",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "Fly.io management",
    },
    {
        "name": "Eric",
        "url": "https://mark-foxxelabs.fly.dev",
        "mcp_path": "/mcp",
        "platform": "fly.io",
        "description": "M. Eric Ting — marketing intelligence agent",
    },
)


def build_synthetic_fixture_bundle(
    *,
    as_of_utc: str = DEFAULT_AS_OF_UTC,
    coverage_mode: str = "complete",
    sentinel_mode: str = "available",
    mnemos_mode: str = "available",
    include_unevidenced_ainm3: bool = False,
    include_mcp_conflict: bool = False,
) -> dict[str, Any]:
    """Build a complete, replayable synthetic fixture bundle.

    Contains:
    - `programmes`: scoped programme definitions including a restricted canary
    - `registry`: rows matching v1 SQLite schema (`projects`, `milestones`,
      `worklog`, `deployments_cache`, `deploy_history`, `machine_heartbeats`,
      `budget`, `api_registry`, `api_project_map`, `api_usage`,
      `anthropic_usage`, `project_spend`, `github_repos`, `divergence_log`,
      `briefs`, `lifecycle_runs`)
    - `project_meta`: stable UIDs, programmes, classifications, archived flags
    - `git_evidence`: briefs, git refs/commits/trees, reports, mirror duplicates,
      verdicts, and separate owner dispositions
    - `worker_observations`: brief execution observations (distinct from primary host)
    - `external_snapshots`: cached Sentinel & Mnemos read-only snapshots
    - `mcp_sources`: manifest TOML, legacy 6-entry list, evidenced deployments,
      client aliases, and persisted verification observations
    """
    if coverage_mode not in {"complete", "partial", "zero"}:
        raise ValueError(f"Unsupported coverage_mode: {coverage_mode!r}")

    programmes = [
        {
            "programme_uid": "prg_aire",
            "name": "Aire Synthetic Programme",
            "access_classification": "public_safe",
        },
        {
            "programme_uid": "prg_infra",
            "name": "Fleet Infrastructure Synthetic",
            "access_classification": "public_safe",
        },
        {
            "programme_uid": "prg_research",
            "name": "Archived & Exploratory Research",
            "access_classification": "internal",
        },
        {
            "programme_uid": "prg_restricted_canary",
            "name": "Restricted Canary Programme",
            "access_classification": "restricted",
        },
    ]

    # 8 synthetic projects exercising every schema/lifecycle/scope/archive edge case:
    # 1. Aire Core (active development, primary_worker=iris, execution_worker=lily, healthy + narrative-stale!)
    # 2. Fleet Control (deployed, primary_worker=daisy, fresh deployment, started_at=manual)
    # 3. Sensor Bridge (development, primary_worker=lava [stale!], stale execution observation)
    # 4. Parked Experiment (research/parked with NO revisit_trigger -> no-trigger divergence)
    # 5. Retired Compiler Study (archived research! MUST stay historical, never running)
    # 6. Suspended Service (deployed, stale deployment observation, started_at=None unknown)
    # 7. Restricted Canary Vault Ops (restricted classification — MUST NEVER leak to assistant/viewer!)
    # 8. Internal Notebook Sync (internal classification — visible to owner & assistant, hidden from viewer)
    registry_projects = [
        {
            "id": 101,
            "name": "Aire Core (Synth)",
            "slug": "aire-core-synth",
            "phase": "Phase 2 benchmark validation",
            "status": "development",
            "notes": "Synthetic active development project; primary workstation iris.",
            "repo_url": "https://github.com/synth-org/aire-core",
            "site_url": "https://aire-core.synth.invalid",
            "machine": "iris",
            "platform": "fly.io",
            "constellation": "aire",
            "runtime": "running",
            "health": "healthy",
            "health_checked_at": "2027-01-02T11:30:00.000Z",
            "revisit_trigger": None,
            "narrative_written_at": "2026-12-10T09:00:00.000Z",
            "narrative_health": "narrative-stale",
            "cc_session_id": None,
            "cost_limit_hr": 2.50,
            "auto_approve_rules": None,
            "first_seen": "2025-11-04T00:00:00.000Z",
            "last_seen": "2026-12-15T00:00:00.000Z",
            "started_at": "2025-11-04T00:00:00.000Z",
            "started_at_source": "rian",
            "created_at": "2026-03-14T10:00:00.000Z",
            "updated_at": "2027-01-02T10:45:00.000Z",
        },
        {
            "id": 102,
            "name": "Fleet Control (Synth)",
            "slug": "fleet-control-synth",
            "phase": "Wave 12 internal console parity",
            "status": "deployed",
            "notes": "Synthetic control plane project; deployed on Fly.",
            "repo_url": "https://github.com/synth-org/fleet-control",
            "site_url": "https://fleet-control.synth.invalid",
            "machine": "daisy",
            "platform": "fly.io",
            "constellation": "infra",
            "runtime": "running",
            "health": "healthy",
            "health_checked_at": "2027-01-02T11:30:00.000Z",
            "revisit_trigger": None,
            "narrative_written_at": "2027-01-01T12:00:00.000Z",
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 1.50,
            "auto_approve_rules": None,
            "first_seen": "2026-02-01T00:00:00.000Z",
            "last_seen": "2026-12-28T00:00:00.000Z",
            "started_at": "2026-01-15T00:00:00.000Z",
            "started_at_source": "manual",
            "created_at": "2026-03-15T08:00:00.000Z",
            "updated_at": "2027-01-02T11:00:00.000Z",
        },
        {
            "id": 103,
            "name": "Sensor Bridge (Synth)",
            "slug": "sensor-bridge-synth",
            "phase": "Telemetry adapter draft",
            "status": "development",
            "notes": "Synthetic edge telemetry bridge assigned to laptop Lava.",
            "repo_url": "https://github.com/synth-org/sensor-bridge",
            "site_url": None,
            "machine": "lava",
            "platform": "local",
            "constellation": "infra",
            "runtime": None,
            "health": "stale-active",
            "health_checked_at": "2027-01-01T06:00:00.000Z",
            "revisit_trigger": None,
            "narrative_written_at": "2026-11-20T08:00:00.000Z",
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 1.00,
            "auto_approve_rules": None,
            "first_seen": None,
            "last_seen": None,
            "started_at": "2026-08-19T12:00:00.000Z",
            "started_at_source": "github",
            "created_at": "2026-08-19T13:00:00.000Z",
            "updated_at": "2026-12-20T15:00:00.000Z",
        },
        {
            "id": 104,
            "name": "Parked Acoustic Probe (Synth)",
            "slug": "parked-acoustic-synth",
            "phase": "Exploratory literature review",
            "status": "paused",
            "notes": "Paused without revisit trigger for divergence check.",
            "repo_url": "https://github.com/synth-org/parked-acoustic",
            "site_url": None,
            "machine": None,
            "platform": None,
            "constellation": "research",
            "runtime": "stopped",
            "health": "no-trigger",
            "health_checked_at": "2027-01-01T06:00:00.000Z",
            "revisit_trigger": None,
            "narrative_written_at": "2026-09-01T10:00:00.000Z",
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 0.50,
            "auto_approve_rules": None,
            "first_seen": "2026-06-10T00:00:00.000Z",
            "last_seen": "2026-09-02T00:00:00.000Z",
            "started_at": "2026-06-10T00:00:00.000Z",
            "started_at_source": "rian",
            "created_at": "2026-06-11T09:00:00.000Z",
            "updated_at": "2026-09-02T12:00:00.000Z",
        },
        {
            "id": 105,
            "name": "Retired Compiler Study (Synth)",
            "slug": "retired-compiler-synth",
            "phase": "Archived 2026 Q2 findings",
            "status": "archived",
            "notes": "Retired research artifact; historical reference only, not running.",
            "repo_url": "https://github.com/synth-org/retired-compiler",
            "site_url": None,
            "machine": "iris",
            "platform": None,
            "constellation": "research",
            "runtime": "running",  # Deliberate stale v1 runtime field! Must NOT render as running when archived!
            "health": None,
            "health_checked_at": None,
            "revisit_trigger": None,
            "narrative_written_at": "2026-05-01T10:00:00.000Z",
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 0.0,
            "auto_approve_rules": None,
            "first_seen": "2025-07-12T00:00:00.000Z",
            "last_seen": "2026-05-01T00:00:00.000Z",
            "started_at": "2025-07-12T00:00:00.000Z",
            "started_at_source": "rian",
            "created_at": "2026-03-14T10:05:00.000Z",
            "updated_at": "2026-05-01T14:00:00.000Z",
        },
        {
            "id": 106,
            "name": "Suspended Worker Relay (Synth)",
            "slug": "suspended-relay-synth",
            "phase": "Scale-to-zero service",
            "status": "deployed",
            "notes": "Auto-suspended Fly service with unknown start date.",
            "repo_url": "https://github.com/synth-org/suspended-relay",
            "site_url": "https://suspended-relay.synth.invalid",
            "machine": None,
            "platform": "railway",
            "constellation": "infra",
            "runtime": "sleeping",
            "health": "healthy",
            "health_checked_at": "2027-01-01T06:00:00.000Z",
            "revisit_trigger": "trigger: next traffic benchmark",
            "narrative_written_at": None,
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 1.00,
            "auto_approve_rules": None,
            "first_seen": None,
            "last_seen": None,
            "started_at": None,
            "started_at_source": None,
            "created_at": "2026-04-02T11:00:00.000Z",
            "updated_at": "2026-11-10T10:00:00.000Z",
        },
        {
            "id": 107,
            "name": "Canary Governance Audit (Synth)",
            "slug": "canary-governance-synth",
            "phase": "Restricted canary fixture",
            "status": "development",
            "notes": "Synthetic restricted canary record — must never leak to assistant/viewer.",
            "repo_url": "https://github.com/synth-org/canary-governance",
            "site_url": None,
            "machine": "daisy",
            "platform": "local",
            "constellation": "canary",
            "runtime": None,
            "health": "healthy",
            "health_checked_at": "2027-01-02T11:00:00.000Z",
            "revisit_trigger": None,
            "narrative_written_at": "2027-01-01T00:00:00.000Z",
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 5.00,
            "auto_approve_rules": None,
            "first_seen": "2026-12-01T00:00:00.000Z",
            "last_seen": "2027-01-01T00:00:00.000Z",
            "started_at": "2026-12-01T00:00:00.000Z",
            "started_at_source": "rian",
            "created_at": "2026-12-01T10:00:00.000Z",
            "updated_at": "2027-01-02T10:00:00.000Z",
        },
        {
            "id": 108,
            "name": "Internal Notebook Sync (Synth)",
            "slug": "internal-notebook-synth",
            "phase": "Internal indexing study",
            "status": "research",
            "notes": "Internal classification; visible to owner and assistant, hidden from viewer.",
            "repo_url": "https://github.com/synth-org/internal-notebook",
            "site_url": None,
            "machine": "poppy",
            "platform": "local",
            "constellation": "research",
            "runtime": None,
            "health": "healthy",
            "health_checked_at": "2027-01-02T10:00:00.000Z",
            "revisit_trigger": "trigger: Q1 milestone review",
            "narrative_written_at": "2026-12-20T00:00:00.000Z",
            "narrative_health": None,
            "cc_session_id": None,
            "cost_limit_hr": 1.25,
            "auto_approve_rules": None,
            "first_seen": "2026-10-01T00:00:00.000Z",
            "last_seen": "2026-12-29T00:00:00.000Z",
            "started_at": "2026-10-01T00:00:00.000Z",
            "started_at_source": "rian",
            "created_at": "2026-10-02T09:00:00.000Z",
            "updated_at": "2026-12-30T09:00:00.000Z",
        },
    ]

    project_meta = {
        101: {
            "project_uid": "prj_aire_core",
            "programme_uid": "prg_aire",
            "access_classification": "public_safe",
            "primary_worker_uid": "wrk_iris",
            "deployment_target": "fly:aire-core-synth",
            "is_archived": False,
        },
        102: {
            "project_uid": "prj_fleet_control",
            "programme_uid": "prg_infra",
            "access_classification": "public_safe",
            "primary_worker_uid": "wrk_daisy",
            "deployment_target": "fly:fleet-control-synth",
            "is_archived": False,
        },
        103: {
            "project_uid": "prj_sensor_bridge",
            "programme_uid": "prg_infra",
            "access_classification": "public_safe",
            "primary_worker_uid": "wrk_lava",
            "deployment_target": None,
            "is_archived": False,
        },
        104: {
            "project_uid": "prj_parked_acoustic",
            "programme_uid": "prg_research",
            "access_classification": "internal",
            "primary_worker_uid": None,
            "deployment_target": None,
            "is_archived": False,
        },
        105: {
            "project_uid": "prj_retired_compiler",
            "programme_uid": "prg_research",
            "access_classification": "internal",
            "primary_worker_uid": "wrk_iris",
            "deployment_target": None,
            "is_archived": True,
        },
        106: {
            "project_uid": "prj_suspended_relay",
            "programme_uid": "prg_infra",
            "access_classification": "public_safe",
            "primary_worker_uid": None,
            "deployment_target": "railway:suspended-relay-synth",
            "is_archived": False,
        },
        107: {
            "project_uid": "prj_canary_governance",
            "programme_uid": "prg_restricted_canary",
            "access_classification": "restricted",
            "primary_worker_uid": "wrk_daisy",
            "deployment_target": "local:canary-governance",
            "is_archived": False,
        },
        108: {
            "project_uid": "prj_internal_notebook",
            "programme_uid": "prg_research",
            "access_classification": "internal",
            "primary_worker_uid": "wrk_poppy",
            "deployment_target": None,
            "is_archived": False,
        },
    }

    milestones = [
        {
            "id": 1,
            "project_id": 101,
            "title": "Synthetic benchmark harness",
            "due_date": "2027-01-15",
            "done": 1,
            "sort_order": 1,
            "created_at": "2026-11-01T10:00:00.000Z",
        },
        {
            "id": 2,
            "project_id": 101,
            "title": "Memory ceiling qualification",
            "due_date": "2027-01-25",
            "done": 0,
            "sort_order": 2,
            "created_at": "2026-12-01T10:00:00.000Z",
        },
        {
            "id": 3,
            "project_id": 102,
            "title": "Source-aware System parity",
            "due_date": "2027-01-10",
            "done": 0,
            "sort_order": 1,
            "created_at": "2026-12-20T10:00:00.000Z",
        },
        {
            "id": 4,
            "project_id": 107,
            "title": "Canary secret boundary check",
            "due_date": "2027-01-12",
            "done": 0,
            "sort_order": 1,
            "created_at": "2026-12-22T10:00:00.000Z",
        },
    ]

    worklog = [
        {
            "id": 1,
            "project_id": 101,
            "date": "2027-01-02",
            "minutes": 95,
            "session_type": "code",
            "notes": "[auto-git] a1b2c3d Add synthetic evaluator | d4e5f6a Fix fixture edge case",
            "lines_added": 240,
            "lines_removed": 45,
            "created_at": "2027-01-02T10:30:00.000Z",
        },
        {
            "id": 2,
            "project_id": 101,
            "date": "2027-01-01",
            "minutes": 60,
            "session_type": "research",
            "notes": "Manual review of benchmark latency distribution",
            "lines_added": 0,
            "lines_removed": 0,
            "created_at": "2027-01-01T16:00:00.000Z",
        },
        {
            "id": 3,
            "project_id": 102,
            "date": "2027-01-02",
            "minutes": 110,
            "session_type": "code",
            "notes": "[auto-git] 1122334 Implement read model contracts | 5566778 Add scope checks | 9900aab Verify MCP manifest",
            "lines_added": 520,
            "lines_removed": 30,
            "created_at": "2027-01-02T11:15:00.000Z",
        },
        {
            "id": 4,
            "project_id": 102,
            "date": "2026-12-31",
            "minutes": 45,
            "session_type": "code",
            "notes": "[auto-git] 7788990 Prepare Wave 12 parity crosswalk",
            "lines_added": 180,
            "lines_removed": 12,
            "created_at": "2026-12-31T18:00:00.000Z",
        },
        {
            "id": 5,
            "project_id": 105,
            "date": "2026-04-20",
            "minutes": 120,
            "session_type": "code",
            "notes": "[auto-git] dead001 Finalize archived compiler notes",
            "lines_added": 90,
            "lines_removed": 10,
            "created_at": "2026-04-20T14:00:00.000Z",
        },
        {
            "id": 6,
            "project_id": 107,
            "date": "2027-01-02",
            "minutes": 30,
            "session_type": "code",
            "notes": "[auto-git] cafeb01 Restricted canary verification commit",
            "lines_added": 50,
            "lines_removed": 5,
            "created_at": "2027-01-02T09:00:00.000Z",
        },
        {
            "id": 7,
            "project_id": 108,
            "date": "2026-12-28",
            "minutes": 50,
            "session_type": "code",
            "notes": "[auto-git] beef101 Update internal notebook parser",
            "lines_added": 115,
            "lines_removed": 20,
            "created_at": "2026-12-28T15:00:00.000Z",
        },
    ]

    deployments_cache = [
        {
            "id": 1,
            "platform": "fly.io",
            "service_name": "aire-core-synth",
            "status": "started",
            "last_deploy_at": "2027-01-02T08:00:00.000Z",
            "url": "https://aire-core.synth.invalid",
            "last_commit_hash": "a1b2c3d",
            "last_commit_message": "Add synthetic evaluator",
            "deploy_duration_s": 42,
            "checked_at": "2027-01-02T11:58:00.000Z",  # fresh (120s old)
        },
        {
            "id": 2,
            "platform": "fly.io",
            "service_name": "fleet-control-synth",
            "status": "started",
            "last_deploy_at": "2027-01-02T09:30:00.000Z",
            "url": "https://fleet-control.synth.invalid",
            "last_commit_hash": "9900aab",
            "last_commit_message": "Verify MCP manifest",
            "deploy_duration_s": 58,
            "checked_at": "2027-01-02T11:59:00.000Z",  # fresh (60s old)
        },
        {
            "id": 3,
            "platform": "railway",
            "service_name": "suspended-relay-synth",
            "status": "sleeping",
            "last_deploy_at": "2026-11-10T10:00:00.000Z",
            "url": "https://suspended-relay.synth.invalid",
            "last_commit_hash": "1020304",
            "last_commit_message": "Initial relay deploy",
            "deploy_duration_s": 31,
            "checked_at": "2027-01-02T05:00:00.000Z",  # stale (7h old vs 300s threshold)
        },
        {
            "id": 4,
            "platform": "local",
            "service_name": "canary-governance-synth",
            "status": "started",
            "last_deploy_at": "2027-01-02T07:00:00.000Z",
            "url": None,
            "last_commit_hash": "cafeb01",
            "last_commit_message": "Restricted canary deploy",
            "deploy_duration_s": 12,
            "checked_at": "2027-01-02T11:57:00.000Z",
        },
    ]

    # Intentionally empty to mirror verified AUDIT-001 finding (0 INSERTs on main)
    deploy_history: list[dict[str, Any]] = []

    # Machine heartbeats across Firstlight fleet (note: Tulip intentionally absent
    # to test unobserved worker handling; Lava stale by design; Rose excluded;
    # Lily dual dissimilar GPUs; WSL2/legacy null cpu_temp_c & load_1m)
    machine_heartbeats = [
        {
            "id": 1,
            "machine_name": "daisy",
            "cpu_pct": 18.5,
            "ram_pct": 42.0,
            "gpu_pct": None,
            "cpu_temp_c": 46.2,
            "processes_json": json.dumps([
                {"name": "timire-mcp", "pid": 4102, "status": "running"},
            ]),
            "repos_json": json.dumps([
                {"name": "fleet-control", "branch": "main", "dirty": False, "ahead": 0, "behind": 0},
            ]),
            "gpus_json": json.dumps([]),
            "load_1m": 0.64,
            "received_at": "2027-01-02T11:59:30.000Z",  # fresh (30s)
        },
        {
            "id": 2,
            "machine_name": "iris",
            "cpu_pct": 24.0,
            "ram_pct": 51.3,
            "gpu_pct": 12.0,
            "cpu_temp_c": 52.0,
            "processes_json": json.dumps([]),
            "repos_json": json.dumps([
                {"name": "aire-core", "branch": "dev/synth", "dirty": True, "ahead": 2, "behind": 0},
                {"name": "fleet-control", "branch": "dev/v2.0-rialu-portfolio-001", "dirty": False, "ahead": 0, "behind": 0},
            ]),
            "gpus_json": json.dumps([
                {"index": 0, "name": "Synthetic GPU A", "load_pct": 12.0, "temp_c": 44.0, "mem_used_mb": 1024, "mem_total_mb": 16384},
            ]),
            "load_1m": 1.15,
            "received_at": "2027-01-02T11:59:40.000Z",  # fresh (20s)
        },
        {
            "id": 3,
            "machine_name": "lily",
            "cpu_pct": 41.0,
            "ram_pct": 63.5,
            "gpu_pct": 88.0,  # max(88.0, 0.0) — NEVER mean(44.0)!
            "cpu_temp_c": 61.5,
            "processes_json": json.dumps([
                {"name": "synth-eval-runner", "pid": 8820, "status": "running"},
            ]),
            "repos_json": json.dumps([
                {"name": "aire-core", "branch": "exp/bench-01", "dirty": False, "ahead": 1, "behind": 0},
            ]),
            "gpus_json": json.dumps([
                {"index": 0, "name": "RTX 5080 (Synth)", "load_pct": 88.0, "temp_c": 72.0, "mem_used_mb": 12288, "mem_total_mb": 16384},
                {"index": 1, "name": "RTX 5070 Ti (Synth)", "load_pct": 0.0, "temp_c": 38.0, "mem_used_mb": 256, "mem_total_mb": 16384},
            ]),
            "load_1m": 2.40,
            "received_at": "2027-01-02T11:59:45.000Z",  # fresh (15s)
        },
        {
            "id": 4,
            "machine_name": "lava",
            "cpu_pct": 14.0,
            "ram_pct": 38.0,
            "gpu_pct": None,
            "cpu_temp_c": None,  # WSL2 host — null, never 0.0!
            "processes_json": json.dumps([]),
            "repos_json": json.dumps([
                {"name": "sensor-bridge", "branch": "main", "dirty": True, "ahead": 0, "behind": 3},
            ]),
            "gpus_json": json.dumps([]),
            "load_1m": None,  # Old/WSL2 agent without load_1m — null, never 0.0!
            "received_at": "2027-01-01T18:00:00.000Z",  # stale (18h) — intermittent laptop by design
        },
        {
            "id": 5,
            "machine_name": "rose",
            "cpu_pct": 9.0,
            "ram_pct": 30.0,
            "gpu_pct": None,
            "cpu_temp_c": None,
            "processes_json": json.dumps([]),
            "repos_json": json.dumps([]),
            "gpus_json": json.dumps([]),
            "load_1m": None,
            "received_at": "2027-01-02T11:59:00.000Z",  # fresh, but excluded by policy default
        },
        {
            "id": 6,
            "machine_name": "poppy",
            "cpu_pct": 31.0,
            "ram_pct": 47.0,
            "gpu_pct": 5.0,
            "cpu_temp_c": 49.0,
            "processes_json": json.dumps([]),
            "repos_json": json.dumps([
                {"name": "internal-notebook", "branch": "main", "dirty": False, "ahead": 0, "behind": 0},
            ]),
            "gpus_json": json.dumps([
                {"index": 0, "name": "Synthetic GPU P", "load_pct": 5.0, "temp_c": 40.0, "mem_used_mb": 512, "mem_total_mb": 12288},
            ]),
            "load_1m": 0.92,
            "received_at": "2027-01-02T11:59:20.000Z",  # fresh
        },
        # tulip intentionally has NO heartbeat row -> freshness = "absent", metrics = None/unknown
    ]

    budget = [
        {
            "id": 1,
            "platform": "fly.io",
            "service_name": "fleet-control-synth",
            "cost_gbp": 12.50,  # Stored in cost_gbp column, currency is EUR per CLAUDE.md
            "period": "monthly",
            "active": 1,
            "notes": "Synthetic Fly monthly app cost (EUR)",
            "created_at": "2026-04-01T00:00:00.000Z",
        },
        {
            "id": 2,
            "platform": "railway",
            "service_name": "suspended-relay-synth",
            "cost_gbp": 60.00,  # Annual EUR -> 5.00 EUR/month
            "period": "annual",
            "active": 1,
            "notes": "Synthetic annual hosting fee (EUR)",
            "created_at": "2026-04-01T00:00:00.000Z",
        },
        {
            "id": 3,
            "platform": "fly.io",
            "service_name": "retired-service-synth",
            "cost_gbp": 10.00,
            "period": "monthly",
            "active": 0,
            "notes": "Inactive entry — excluded from monthly total",
            "created_at": "2026-04-01T00:00:00.000Z",
        },
    ]

    api_registry = [
        {
            "id": 1,
            "name": "Anthropic Console (Synth)",
            "provider": "anthropic",
            "auth_key_ref": "taisce://synth/anthropic-main",  # Reference only, never a secret
            "billing_model": "per_token",
            "cost_unit": "1M_tokens",
            "cost_per_unit_gbp": 3.00,
            "billing_url": "https://console.anthropic.com",
            "usage_api_endpoint": None,
            "notes": "Synthetic provider registration",
            "active": 1,
            "created_at": "2026-04-01T00:00:00.000Z",
        },
        {
            "id": 2,
            "name": "Fly Billing GraphQL (Synth)",
            "provider": "fly.io",
            "auth_key_ref": "taisce://synth/fly-billing",
            "billing_model": "usage",
            "cost_unit": "machine_hr",
            "cost_per_unit_gbp": 0.02,
            "billing_url": "https://fly.io/dashboard",
            "usage_api_endpoint": None,
            "notes": "Synthetic platform billing registration",
            "active": 1,
            "created_at": "2026-04-01T00:00:00.000Z",
        },
    ]

    api_project_map = [
        {
            "id": 1,
            "api_id": 1,
            "project_id": 101,
            "usage_description": "Synthetic coding & benchmark evaluation",
            "is_primary": 1,
        },
        {
            "id": 2,
            "api_id": 2,
            "project_id": 102,
            "usage_description": "Control plane hosting",
            "is_primary": 1,
        },
    ]

    api_usage = [
        {
            "id": 1,
            "api_id": 1,
            "project_id": 101,
            "period_start": "2026-12-20T00:00:00.000Z",
            "period_end": "2027-01-02T00:00:00.000Z",
            "tokens_in": 450000,
            "tokens_out": 85000,
            "call_count": 42,
            "cost_gbp": 6.40,
            "source": "synthetic_fixture",
            "raw_response": None,
            "recorded_at": "2027-01-02T10:00:00.000Z",
        },
        {
            "id": 2,
            "api_id": 1,
            "project_id": 107,  # Restricted canary usage — excluded from assistant/viewer!
            "period_start": "2027-01-01T00:00:00.000Z",
            "period_end": "2027-01-02T00:00:00.000Z",
            "tokens_in": 120000,
            "tokens_out": 15000,
            "call_count": 9,
            "cost_gbp": 3.10,
            "source": "synthetic_fixture",
            "raw_response": None,
            "recorded_at": "2027-01-02T10:05:00.000Z",
        },
        {
            "id": 3,
            "api_id": 1,
            "project_id": None,  # Unattributed bucket
            "period_start": "2027-01-01T00:00:00.000Z",
            "period_end": "2027-01-02T00:00:00.000Z",
            "tokens_in": 50000,
            "tokens_out": 10000,
            "call_count": 5,
            "cost_gbp": 0.90,
            "source": "synthetic_fixture",
            "raw_response": None,
            "recorded_at": "2027-01-02T10:10:00.000Z",
        },
    ]

    anthropic_usage = [
        {
            "id": 1,
            "usage_date": "2027-01-02",
            "model": "claude-sonnet-4-6",
            "api_key_name": "synth-dev-key",
            "input_tokens": 300000,
            "cache_write_5m": 20000,
            "cache_write_1h": 0,
            "cache_read": 150000,
            "output_tokens": 45000,
            "web_searches": 2,
            "cost_usd": 1.56,  # Matches v1 quirk: routers/usage.py stores EUR-converted estimate in cost_usd
            "imported_at": "2027-01-02T11:00:00.000Z",
        },
        {
            "id": 2,
            "usage_date": "2027-01-01",
            "model": "claude-opus-4-6",
            "api_key_name": "synth-review-key",
            "input_tokens": 100000,
            "cache_write_5m": 10000,
            "cache_write_1h": 0,
            "cache_read": 50000,
            "output_tokens": 20000,
            "web_searches": 0,
            "cost_usd": 2.99,
            "imported_at": "2027-01-02T11:00:00.000Z",
        },
    ]

    project_spend = [
        {
            "rollup_key": "aire-core-synth|2027-01-02T10:00:00Z|2027-01-02T11:00:00Z",
            "project_id": "aire-core-synth",
            "window_start": "2027-01-02T10:00:00.000Z",
            "window_end": "2027-01-02T11:00:00.000Z",
            "cost_usd": 3.20,  # Exceeds cost_limit_hr (2.50) -> over_budget = True
            "input_tokens": 220000,
            "output_tokens": 35000,
            "received_at": "2027-01-02T11:05:00.000Z",
        },
        {
            "rollup_key": "fleet-control-synth|2027-01-02T10:00:00Z|2027-01-02T11:00:00Z",
            "project_id": "fleet-control-synth",
            "window_start": "2027-01-02T10:00:00.000Z",
            "window_end": "2027-01-02T11:00:00.000Z",
            "cost_usd": 0.75,
            "input_tokens": 90000,
            "output_tokens": 12000,
            "received_at": "2027-01-02T11:05:00.000Z",
        },
        {
            "rollup_key": "canary-governance-synth|2027-01-02T10:00:00Z|2027-01-02T11:00:00Z",
            "project_id": "canary-governance-synth",
            "window_start": "2027-01-02T10:00:00.000Z",
            "window_end": "2027-01-02T11:00:00.000Z",
            "cost_usd": 1.80,
            "input_tokens": 75000,
            "output_tokens": 10000,
            "received_at": "2027-01-02T11:05:00.000Z",
        },
        {
            "rollup_key": "unresolved|2027-01-02T10:00:00Z|2027-01-02T11:00:00Z",
            "project_id": None,
            "window_start": "2027-01-02T10:00:00.000Z",
            "window_end": "2027-01-02T11:00:00.000Z",
            "cost_usd": 0.40,
            "input_tokens": 30000,
            "output_tokens": 4000,
            "received_at": "2027-01-02T11:05:00.000Z",
        },
    ]

    github_repos = [
        {
            "id": 9001,
            "full_name": "synth-org/aire-core",
            "name": "aire-core",
            "description": "Synthetic Aire core repo",
            "html_url": "https://github.com/synth-org/aire-core",
            "language": "Python",
            "private": 0,
            "fork": 0,
            "archived": 0,
            "stars": 12,
            "pushed_at": "2027-01-02T10:25:00.000Z",
            "created_at": "2025-11-05T00:00:00.000Z",
            "checked_at": "2027-01-02T11:00:00.000Z",
        },
        {
            "id": 9002,
            "full_name": "synth-org/fleet-control",
            "name": "fleet-control",
            "description": "Synthetic control plane repo",
            "html_url": "https://github.com/synth-org/fleet-control",
            "language": "Python",
            "private": 0,
            "fork": 0,
            "archived": 0,
            "stars": 5,
            "pushed_at": "2027-01-02T11:10:00.000Z",
            "created_at": "2026-01-20T00:00:00.000Z",
            "checked_at": "2027-01-02T11:00:00.000Z",
        },
        {
            "id": 9003,
            "full_name": "synth-org/untracked-sandbox",
            "name": "untracked-sandbox",
            "description": "Untracked synthetic repo discovered by GitHub poller",
            "html_url": "https://github.com/synth-org/untracked-sandbox",
            "language": "Rust",
            "private": 0,
            "fork": 0,
            "archived": 0,
            "stars": 0,
            "pushed_at": "2026-12-22T09:00:00.000Z",
            "created_at": "2026-12-01T00:00:00.000Z",
            "checked_at": "2027-01-02T11:00:00.000Z",
        },
        {
            "id": 9004,
            "full_name": "synth-org/retired-compiler",
            "name": "retired-compiler",
            "description": "Archived synthetic research repository",
            "html_url": "https://github.com/synth-org/retired-compiler",
            "language": "C",
            "private": 0,
            "fork": 0,
            "archived": 1,
            "stars": 3,
            "pushed_at": "2026-05-01T12:00:00.000Z",
            "created_at": "2025-07-15T00:00:00.000Z",
            "checked_at": "2027-01-02T11:00:00.000Z",
        },
        {
            "id": 9005,
            "full_name": "synth-org/canary-governance",
            "name": "canary-governance",
            "description": "Private synthetic canary repo",
            "html_url": "https://github.com/synth-org/canary-governance",
            "language": "Python",
            "private": 1,
            "fork": 0,
            "archived": 0,
            "stars": 0,
            "pushed_at": "2027-01-02T08:50:00.000Z",
            "created_at": "2026-12-01T00:00:00.000Z",
            "checked_at": "2027-01-02T11:00:00.000Z",
        },
    ]

    divergence_log = [
        {
            "id": 1,
            "project_id": 101,
            "project_name": "Aire Core (Synth)",
            "flag": "healthy",
            "detail": "Active commits within 30d window",
            "window_days": 30,
            "checked_at": "2027-01-02T11:30:00.000Z",
        },
        {
            "id": 2,
            "project_id": 101,
            "project_name": "Aire Core (Synth)",
            "flag": "narrative-stale",
            "detail": "18 commits since narrative authored on 2026-12-10",
            "window_days": 30,
            "checked_at": "2027-01-02T11:30:00.000Z",
        },
        {
            "id": 3,
            "project_id": 103,
            "project_name": "Sensor Bridge (Synth)",
            "flag": "stale-active",
            "detail": "Declared development with 0 commits in 30d",
            "window_days": 30,
            "checked_at": "2027-01-01T06:00:00.000Z",
        },
        {
            "id": 4,
            "project_id": 104,
            "project_name": "Parked Acoustic Probe (Synth)",
            "flag": "no-trigger",
            "detail": "Paused without revisit_trigger",
            "window_days": 30,
            "checked_at": "2027-01-01T06:00:00.000Z",
        },
    ]

    registry_briefs = [
        {
            "repo": "synth-org/aire-core",
            "path": "briefs/AIRE-BENCH-001.md",
            "title": "Aire Synthetic Benchmark Suite",
            "status": "in-progress",
            "authored": "2026-12-28",
            "age_days": 5,
            "last_commit": "2027-01-02T10:25:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
        {
            "repo": "synth-org/aire-core",
            "path": "briefs/AIRE-MEM-002.md",
            "title": "Aire Memory Gate Remediation",
            "status": "in-progress",
            "authored": "2026-12-29",
            "age_days": 4,
            "last_commit": "2027-01-02T09:00:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
        {
            "repo": "synth-org/fleet-control",
            "path": "briefs/FLEET-PARITY-001.md",
            "title": "System Read-Model Parity",
            "status": "ready",
            "authored": "2027-01-02",
            "age_days": 0,
            "last_commit": "2027-01-02T11:10:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
        {
            "repo": "synth-org/fleet-control",
            "path": "briefs/FLEET-DONE-000.md",
            "title": "Bounded Foundation Audit",
            "status": "done",
            "authored": "2026-12-24",
            "age_days": 9,
            "last_commit": "2026-12-24T18:00:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
        {
            "repo": "synth-org/sensor-bridge",
            "path": "briefs/SENSOR-SYNC-001.md",
            "title": "Edge Heartbeat Normalizer",
            "status": "unknown",
            "authored": None,
            "age_days": 14,
            "last_commit": "2026-12-19T12:00:00.000Z",
            "scanned_at": "2026-12-30T06:00:00.000Z",
        },
        {
            "repo": "synth-org/retired-compiler",
            "path": "briefs/COMPILER-ARCHIVE-001.md",
            "title": "Archived Compiler Study Closeout",
            "status": "done",
            "authored": "2026-04-01",
            "age_days": 246,
            "last_commit": "2026-05-01T12:00:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
        {
            "repo": "synth-org/canary-governance",
            "path": "briefs/CANARY-GOV-001.md",
            "title": "Restricted Canary Brief",
            "status": "in-progress",
            "authored": "2027-01-01",
            "age_days": 1,
            "last_commit": "2027-01-02T08:50:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
        {
            "repo": "synth-org/internal-notebook",
            "path": "briefs/NOTEBOOK-IDX-001.md",
            "title": "Internal Notebook Indexer",
            "status": "ready",
            "authored": "2026-12-28",
            "age_days": 5,
            "last_commit": "2026-12-28T15:00:00.000Z",
            "scanned_at": "2027-01-02T11:45:00.000Z",
        },
    ]

    lifecycle_runs = [
        {
            "id": 1,
            "source": "rian",
            "run_at": "2027-01-01T00:00:00.000Z",
            "received_at": "2027-01-01T00:05:00.000Z",
            "matched": 6,
            "unmatched": 2,
            "payload": json.dumps({"source": "rian", "matched_count": 6, "unmatched_count": 2}),
        },
    ]

    # Git refs, report evidence & separate owner dispositions
    git_brief_records = [
        {
            "brief_uid": "brf_aire_bench_001",
            "project_uid": "prj_aire_core",
            "repo": "synth-org/aire-core",
            "path": "briefs/AIRE-BENCH-001.md",
            "title": "Aire Synthetic Benchmark Suite",
            "source_state": "in-progress",
            "access_classification": "public_safe",
            "is_archived": False,
            "git_ref": "refs/heads/exp/bench-01",
            "registration_commit": "1111111111111111111111111111111111111111",
            "tested_commit": "2222222222222222222222222222222222222222",
            "tested_tree": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "ref_checked_at": "2027-01-02T11:55:00.000Z",
            "owner_disposition": "pending",
            "owner_disposition_receipt_uid": None,
            "owner_disposition_at": None,
            "revisit_at": None,
            "revision": 3,
            "evidence_items": [
                {
                    "evidence_ref": "ev_aire_bench_report_001",
                    "classification": "report",
                    "source": "git_report_fixture",
                    "commit": "2222222222222222222222222222222222222222",
                    "report_path": "reports/v2/AIRE-BENCH-001/report.md",
                    "verdict": "PASS_ENGINEERING_BOUNDED",
                    "observed_at": "2027-01-02T11:40:00.000Z",
                },
                # Intentional duplicate evidence from mirror source -> must deduplicate by identity!
                {
                    "evidence_ref": "ev_aire_bench_report_001_mirror",
                    "classification": "report",
                    "source": "git_mirror_fixture",
                    "commit": "2222222222222222222222222222222222222222",
                    "report_path": "reports/v2/AIRE-BENCH-001/report.md",
                    "verdict": "PASS_ENGINEERING_BOUNDED",
                    "observed_at": "2027-01-02T11:41:00.000Z",
                },
            ],
        },
        {
            "brief_uid": "brf_aire_mem_002",
            "project_uid": "prj_aire_core",
            "repo": "synth-org/aire-core",
            "path": "briefs/AIRE-MEM-002.md",
            "title": "Aire Memory Gate Remediation",
            "source_state": "in-progress",
            "access_classification": "public_safe",
            "is_archived": False,
            "git_ref": "refs/heads/fix/mem-gate",
            "registration_commit": "3333333333333333333333333333333333333333",
            "tested_commit": "4444444444444444444444444444444444444444",
            "tested_tree": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "ref_checked_at": "2027-01-02T11:50:00.000Z",
            "owner_disposition": "retain_block",
            "owner_disposition_receipt_uid": "rcpt_synth_retain_001",
            "owner_disposition_at": "2027-01-02T11:52:00.000Z",
            "revisit_at": None,
            "revision": 2,
            # Conflicting verdicts across reports -> surfaced as conflict, FAIL preserved!
            "evidence_items": [
                {
                    "evidence_ref": "ev_aire_mem_fail_001",
                    "classification": "report",
                    "source": "git_report_fixture",
                    "commit": "4444444444444444444444444444444444444444",
                    "report_path": "reports/v2/AIRE-MEM-002/report-fail.md",
                    "verdict": "FAIL",
                    "observed_at": "2027-01-02T11:20:00.000Z",
                },
                {
                    "evidence_ref": "ev_aire_mem_pass_stale",
                    "classification": "report",
                    "source": "git_report_fixture",
                    "commit": "3333333333333333333333333333333333333333",
                    "report_path": "reports/v2/AIRE-MEM-002/report-prev.md",
                    "verdict": "PASS_ENGINEERING_BOUNDED",
                    "observed_at": "2027-01-01T18:00:00.000Z",
                },
            ],
        },
        {
            "brief_uid": "brf_fleet_parity_001",
            "project_uid": "prj_fleet_control",
            "repo": "synth-org/fleet-control",
            "path": "briefs/FLEET-PARITY-001.md",
            "title": "System Read-Model Parity",
            "source_state": "ready",
            "access_classification": "public_safe",
            "is_archived": False,
            "git_ref": "refs/heads/dev/v2.0-rialu-portfolio-001",
            "registration_commit": "a16c8267f136d8531f6ec63bb149ac4e01a37402",
            "tested_commit": None,
            "tested_tree": None,
            "ref_checked_at": "2027-01-02T11:58:00.000Z",
            "owner_disposition": "pending",
            "owner_disposition_receipt_uid": None,
            "owner_disposition_at": None,
            "revisit_at": None,
            "revision": 1,
            "evidence_items": [
                {
                    "evidence_ref": "ev_fleet_parity_reg",
                    "classification": "registration",
                    "source": "git_registration_fixture",
                    "commit": "a16c8267f136d8531f6ec63bb149ac4e01a37402",
                    "report_path": None,
                    "verdict": "UNKNOWN",
                    "observed_at": "2027-01-02T11:30:00.000Z",
                },
            ],
        },
        {
            "brief_uid": "brf_fleet_done_000",
            "project_uid": "prj_fleet_control",
            "repo": "synth-org/fleet-control",
            "path": "briefs/FLEET-DONE-000.md",
            "title": "Bounded Foundation Audit",
            "source_state": "done",
            "access_classification": "public_safe",
            "is_archived": False,
            "git_ref": "refs/heads/main",
            "registration_commit": "8ca353fc3fbabf50e3c4757283767caea7bfabb8",
            "tested_commit": "8ca353fc3fbabf50e3c4757283767caea7bfabb8",
            "tested_tree": "cccccccccccccccccccccccccccccccccccccccc",
            "ref_checked_at": "2027-01-02T11:55:00.000Z",
            "owner_disposition": "accept_bounded",
            "owner_disposition_receipt_uid": "rcpt_synth_accept_000",
            "owner_disposition_at": "2026-12-30T14:00:00.000Z",
            "revisit_at": None,
            "revision": 4,
            "evidence_items": [
                {
                    "evidence_ref": "ev_fleet_done_report",
                    "classification": "report",
                    "source": "git_report_fixture",
                    "commit": "8ca353fc3fbabf50e3c4757283767caea7bfabb8",
                    "report_path": "reports/v2/RIALU-AUDIT-001/report.md",
                    "verdict": "PASS_ENGINEERING",
                    "observed_at": "2026-12-24T18:00:00.000Z",
                },
            ],
        },
        {
            "brief_uid": "brf_sensor_sync_001",
            "project_uid": "prj_sensor_bridge",
            "repo": "synth-org/sensor-bridge",
            "path": "briefs/SENSOR-SYNC-001.md",
            "title": "Edge Heartbeat Normalizer",
            "source_state": "unknown",
            "access_classification": "public_safe",
            "is_archived": False,
            "git_ref": "refs/heads/main",
            "registration_commit": "5555555555555555555555555555555555555555",
            "tested_commit": None,
            "tested_tree": None,
            "ref_checked_at": "2026-12-30T06:00:00.000Z",  # stale ref scan (> 24h)
            "owner_disposition": "pending",
            "owner_disposition_receipt_uid": None,
            "owner_disposition_at": None,
            "revisit_at": None,
            "revision": 1,
            "evidence_items": [],
        },
        {
            "brief_uid": "brf_compiler_archive_001",
            "project_uid": "prj_retired_compiler",
            "repo": "synth-org/retired-compiler",
            "path": "briefs/COMPILER-ARCHIVE-001.md",
            "title": "Archived Compiler Study Closeout",
            "source_state": "done",
            "access_classification": "internal",
            "is_archived": True,
            "git_ref": "refs/tags/archive-2026-q2",
            "registration_commit": "6666666666666666666666666666666666666666",
            "tested_commit": "6666666666666666666666666666666666666666",
            "tested_tree": "dddddddddddddddddddddddddddddddddddddddd",
            "ref_checked_at": "2026-05-01T12:00:00.000Z",
            "owner_disposition": "accept_bounded",
            "owner_disposition_receipt_uid": "rcpt_synth_archive_001",
            "owner_disposition_at": "2026-05-02T10:00:00.000Z",
            "revisit_at": None,
            "revision": 2,
            "evidence_items": [
                {
                    "evidence_ref": "ev_compiler_archive_report",
                    "classification": "report",
                    "source": "git_report_fixture",
                    "commit": "6666666666666666666666666666666666666666",
                    "report_path": "reports/archive/COMPILER-001.md",
                    "verdict": "PASS_ENGINEERING",
                    "observed_at": "2026-05-01T12:00:00.000Z",
                },
            ],
        },
        {
            "brief_uid": "brf_canary_gov_001",
            "project_uid": "prj_canary_governance",
            "repo": "synth-org/canary-governance",
            "path": "briefs/CANARY-GOV-001.md",
            "title": "Restricted Canary Brief",
            "source_state": "in-progress",
            "access_classification": "restricted",
            "is_archived": False,
            "git_ref": "refs/heads/canary/gov-001",
            "registration_commit": "7777777777777777777777777777777777777777",
            "tested_commit": "7777777777777777777777777777777777777777",
            "tested_tree": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            "ref_checked_at": "2027-01-02T11:50:00.000Z",
            "owner_disposition": "pending",
            "owner_disposition_receipt_uid": None,
            "owner_disposition_at": None,
            "revisit_at": None,
            "revision": 1,
            "evidence_items": [
                {
                    "evidence_ref": "ev_canary_gov_report",
                    "classification": "report",
                    "source": "git_report_fixture",
                    "commit": "7777777777777777777777777777777777777777",
                    "report_path": "reports/v2/CANARY-GOV-001/report.md",
                    "verdict": "PASS_ENGINEERING_BOUNDED",
                    "observed_at": "2027-01-02T11:30:00.000Z",
                },
            ],
        },
        {
            "brief_uid": "brf_notebook_idx_001",
            "project_uid": "prj_internal_notebook",
            "repo": "synth-org/internal-notebook",
            "path": "briefs/NOTEBOOK-IDX-001.md",
            "title": "Internal Notebook Indexer",
            "source_state": "ready",
            "access_classification": "internal",
            "is_archived": False,
            "git_ref": "refs/heads/main",
            "registration_commit": "8888888888888888888888888888888888888888",
            "tested_commit": None,
            "tested_tree": None,
            "ref_checked_at": "2027-01-02T11:50:00.000Z",
            "owner_disposition": "defer",
            "owner_disposition_receipt_uid": "rcpt_synth_defer_001",
            "owner_disposition_at": "2027-01-01T12:00:00.000Z",
            "revisit_at": "2027-01-10T00:00:00.000Z",  # Future revisit -> suppressed from attention_count
            "revision": 2,
            "evidence_items": [],
        },
    ]

    # Execution observations strictly separated from primary_worker_uid!
    # Notice prj_aire_core has primary_worker_uid="wrk_iris" while brf_aire_bench_001
    # executes on execution_worker_uid="wrk_lily" (dual-GPU box).
    # Notice brf_sensor_sync_001 has a stale observation from Lava -> reconciles to state="unknown"!
    worker_observations = [
        {
            "observation_uid": "obs_aire_bench_lily_01",
            "brief_uid": "brf_aire_bench_001",
            "worker_uid": "wrk_lily",
            "state": "running",
            "observed_at": "2027-01-02T11:58:30.000Z",  # fresh (90s)
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
            "auth_state": "verified",
            "permission_hold": False,
        },
        {
            "observation_uid": "obs_sensor_lava_stale",
            "brief_uid": "brf_sensor_sync_001",
            "worker_uid": "wrk_lava",
            "state": "running",
            "observed_at": "2027-01-01T18:00:00.000Z",  # stale (18h) -> MUST reconcile to unknown!
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
            "auth_state": "unknown",
            "permission_hold": False,
        },
        {
            "observation_uid": "obs_fleet_parity_auth_hold",
            "brief_uid": "brf_fleet_parity_001",
            "worker_uid": "wrk_iris",
            "state": "held",
            "observed_at": "2027-01-02T11:59:00.000Z",  # fresh
            "stale_after_seconds": 300,
            "source": "worker_heartbeat_fixture",
            "auth_state": "auth_required",
            "permission_hold": False,
        },
    ]

    if coverage_mode == "zero":
        git_scan_coverage = {
            "source": "git_evidence_fixture",
            "completeness": "zero",
            "scanned_repos": 0,
            "total_registered_repos": 7,
            "truncated_at_limit": False,
            "oldest_first_incomplete": True,
            "last_checked": None,
            "age_seconds": None,
            "note": "Zero repositories scanned; absence of briefs is unknown, NOT zero work.",
        }
        git_brief_records = []
    elif coverage_mode == "partial":
        git_scan_coverage = {
            "source": "git_evidence_fixture",
            "completeness": "partial",
            "scanned_repos": 4,
            "total_registered_repos": 7,
            "truncated_at_limit": True,
            "oldest_first_incomplete": True,
            "last_checked": "2027-01-02T11:45:00.000Z",
            "age_seconds": 900.0,
            "note": "Partial oldest-first scan (4/7 repos); unscanned repos remain unknown.",
        }
    else:
        git_scan_coverage = {
            "source": "git_evidence_fixture",
            "completeness": "complete",
            "scanned_repos": 7,
            "total_registered_repos": 7,
            "truncated_at_limit": False,
            "oldest_first_incomplete": False,
            "last_checked": "2027-01-02T11:55:00.000Z",
            "age_seconds": 300.0,
            "note": "Complete synthetic fixture scan across all 7 fixture repositories.",
        }

    # Cached Sentinel snapshot (synthetic RFC 5737 TEST-NET IPs only: 192.0.2.x / 198.51.100.x)
    if sentinel_mode == "unavailable":
        sentinel_snapshot: dict[str, Any] = {
            "availability": "unavailable",
            "observed_at": None,
            "source": "sentinel_cache_fixture",
            "stats": None,
            "blocklist": None,
            "events": None,
            "reason": "Upstream Sentinel snapshot unavailable; zero threats NOT inferred.",
        }
    elif sentinel_mode == "stale":
        sentinel_snapshot = {
            "availability": "stale",
            "observed_at": "2027-01-01T00:00:00.000Z",
            "source": "sentinel_cache_fixture",
            "stats": {"events_24h": 14, "unique_ips": 3, "high_threat": 1},
            "blocklist": {"count": 2, "ips": ["192.0.2.10", "198.51.100.22"]},
            "events": [
                {
                    "timestamp": "2026-12-31T23:40:00.000Z",
                    "ip": "192.0.2.10",
                    "method": "GET",
                    "path": "/wp-login.php",
                    "status_code": 404,
                    "project": "fleet-control-synth",
                    "threat_score": 82,
                    "reported": True,
                    "user_agent": "synth-scanner/1.0",
                },
            ],
            "reason": "Persisted Sentinel cache exceeds freshness window.",
        }
    else:
        sentinel_snapshot = {
            "availability": "available",
            "observed_at": "2027-01-02T11:55:00.000Z",
            "source": "sentinel_cache_fixture",
            "stats": {"events_24h": 27, "unique_ips": 5, "high_threat": 2},
            "blocklist": {"count": 3, "ips": ["192.0.2.10", "198.51.100.22", "203.0.113.44"]},
            "events": [
                {
                    "timestamp": "2027-01-02T11:40:00.000Z",
                    "ip": "192.0.2.10",
                    "method": "GET",
                    "path": "/.git/config",
                    "status_code": 403,
                    "project": "fleet-control-synth",
                    "threat_score": 91,
                    "reported": True,
                    "user_agent": "synth-probe/2.0",
                    "access_classification": "public_safe",
                },
                {
                    "timestamp": "2027-01-02T11:45:00.000Z",
                    "ip": "198.51.100.22",
                    "method": "POST",
                    "path": "/api/admin/probe",
                    "status_code": 403,
                    "project": "canary-governance-synth",
                    "threat_score": 95,
                    "reported": True,
                    "user_agent": "synth-probe/2.1",
                    "access_classification": "restricted",
                },
            ],
            "reason": None,
        }

    # Cached Mnemos snapshot
    if mnemos_mode == "unavailable":
        mnemos_snapshot: dict[str, Any] = {
            "availability": "unavailable",
            "observed_at": None,
            "source": "mnemos_cache_fixture",
            "stats": None,
            "documents": [],
            "reason": "Mnemos read snapshot unavailable; 0 documents NOT inferred.",
        }
    else:
        mnemos_snapshot = {
            "availability": "available",
            "observed_at": "2027-01-02T11:50:00.000Z",
            "source": "mnemos_cache_fixture",
            "stats": {
                "status": "ok",
                "total": 420,
                "collections": {"nonfiction": 310, "notes": 110},
                "last_ingest_at": "2027-01-02T10:00:00.000Z",
            },
            "documents": [
                {
                    "doc_uid": "mnm_synth_001",
                    "title": "Wave 12 Portfolio Read Model Notes",
                    "source": "rialu-synth",
                    "sft_tag": "notes",
                    "snippet": "Distinguish actual observations, stale records, unknown, and engineering verdicts.",
                    "score": 0.94,
                    "access_classification": "public_safe",
                },
                {
                    "doc_uid": "mnm_synth_002",
                    "title": "Aire Synthetic Benchmark Design",
                    "source": "aire-synth",
                    "sft_tag": "nonfiction",
                    "snippet": "Dual-GPU workstation telemetry preserves max load rather than mean.",
                    "score": 0.87,
                    "access_classification": "internal",
                },
                {
                    "doc_uid": "mnm_synth_canary",
                    "title": "Restricted Canary Memory Entry",
                    "source": "canary-synth",
                    "sft_tag": "notes",
                    "snippet": "Restricted canary fixture — must never leak to assistant or viewer.",
                    "score": 0.99,
                    "access_classification": "restricted",
                },
            ],
            "reason": None,
        }

    # MCP reconciliation fixtures (no live probes; persisted observation receipts only)
    mcp_deployments = [
        # Extra evidenced trial deployment for Ainm (Brief 0002 Sprite trial)
        {
            "deployment_id": "dep_sprite_ainm-trial",
            "server_id": "ainm",
            "runtime_platform": "fly.io_sprite",
            "transport_locality": "cloud_fly_sprite_trial",
            "app_name": "ainm-trial",
            "endpoint_url": "https://ainm-trial-boyw2.sprites.app/mcp",
            "is_production": False,
            "evidence_source": "ainm/docs/briefs/0002-findings.md",
            "evidence_status": "evidenced_trial",
            "note": "Parallel Fly Sprite trial instance; production Machine ainm-foxxelabs untouched.",
        },
    ]

    mcp_client_aliases = [
        {
            "alias_id": "alias_claude_ainm",
            "alias_name": "ainm",
            "client_surface": "claude.ai",
            "server_id": "ainm",
            "deployment_id": "dep_fly_ainm-foxxelabs",
            "evidence_source": "foxxe-mcp@3e69120:fleet.toml",
            "evidence_status": "evidenced",
            "note": "Production Ainm connector pointing to Fly Machine ainm-foxxelabs.",
        },
        {
            "alias_id": "alias_claude_ainm_ay",
            "alias_name": "ainm-ay",
            "client_surface": "claude.ai",
            "server_id": "ainm",
            "deployment_id": "dep_sprite_ainm-trial",
            "evidence_source": "ainm/docs/briefs/0002-findings.md",
            "evidence_status": "evidenced",
            "note": "Temporary Claude.ai test connector for Brief 0002 Sprite trial; scheduled for cleanup when brief closes.",
        },
        {
            "alias_id": "alias_claude_flyer",
            "alias_name": "Flyer",
            "client_surface": "claude.ai",
            "server_id": "flyer",
            "deployment_id": "dep_fly_fly-mcp-foxxelabs",
            "advertised_server_info_name": "FlyMCP",
            "evidence_source": "foxxe-mcp@3e69120:fleet.toml",
            "evidence_status": "evidenced",
            "note": "Server advertises as FlyMCP while manifest name is flyer and Fly app is fly-mcp-foxxelabs.",
        },
        {
            "alias_id": "alias_claude_eric",
            "alias_name": "Eric",
            "client_surface": "claude.ai",
            "server_id": "eric",
            "deployment_id": "dep_fly_mark-foxxelabs",
            "evidence_source": "foxxe-mcp@3e69120:fleet.toml",
            "evidence_status": "evidenced",
            "note": "Manifest server eric maps to repo mark, Fly app mark-foxxelabs, host eric.foxxelabs.ie/mcp.",
        },
    ]

    if include_unevidenced_ainm3:
        mcp_client_aliases.append({
            "alias_id": "alias_candidate_ainm3",
            "alias_name": "ainm3",
            "client_surface": "unknown_client",
            "server_id": "ainm",
            "deployment_id": None,
            "evidence_source": None,
            "evidence_status": "unevidenced",
            "note": "Unevidenced client alias candidate; MUST NOT be counted as a third Ainm server deployment.",
        })

    # Persisted last-verified observations (synthetic fixture timestamps; NO live probes!)
    # Deliberately covers:
    # - fresh verified with authenticated tool call (rialu, mnemos, git-mcp)
    # - liveness green + authenticated probe FAILED (ainm historical pattern reproduced as fixture case)
    # - stale verified observation (sentinel, flyer)
    # - unprobed manifest entries (tomhas, taithi, fiosru, taisce, testy, testy-auth, eric -> health='unknown'!)
    # - local mesh systemd (timire -> unprobeable_from_cloud, local_mesh_systemd)
    mcp_persisted_observations = [
        {
            "observation_uid": "mcp_obs_rialu_01",
            "server_id": "rialu",
            "deployment_id": "dep_fly_rialu",
            "observed_at": "2027-01-02T11:30:00.000Z",  # fresh (30m < 24h)
            "provenance": "persisted_verification_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            "authenticated_tool_call": "verified_ok",
            "verified_tool_name": "list_projects",
            "foxxe_mcp_version": "0.6.2",
            "mcp_sdk_version": "1.30.0",
            "fastmcp_version": None,
        },
        {
            "observation_uid": "mcp_obs_mnemos_01",
            "server_id": "mnemos",
            "deployment_id": "dep_fly_mnemos",
            "observed_at": "2027-01-02T11:25:00.000Z",
            "provenance": "persisted_verification_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            "authenticated_tool_call": "verified_ok",
            "verified_tool_name": "query_memory",
            "foxxe_mcp_version": "0.6.2",
            "mcp_sdk_version": "1.30.0",
            "fastmcp_version": None,
        },
        {
            "observation_uid": "mcp_obs_git_mcp_01",
            "server_id": "git-mcp",
            "deployment_id": "dep_fly_git-mcp-foxxelabs",
            "observed_at": "2027-01-02T11:20:00.000Z",
            "provenance": "persisted_verification_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            "authenticated_tool_call": "verified_ok",
            "verified_tool_name": "git_list_repos",
            "foxxe_mcp_version": "0.6.2",
            "mcp_sdk_version": "1.30.0",
            "fastmcp_version": None,
        },
        {
            "observation_uid": "mcp_obs_ainm_prod_01",
            "server_id": "ainm",
            "deployment_id": "dep_fly_ainm-foxxelabs",
            "observed_at": "2027-01-02T11:15:00.000Z",
            "provenance": "persisted_verification_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            "authenticated_tool_call": "verified_ok",
            "verified_tool_name": "check_domains",
            "foxxe_mcp_version": "0.6.2",
            "mcp_sdk_version": "1.30.0",
            "fastmcp_version": None,
        },
        {
            "observation_uid": "mcp_obs_ainm_sprite_01",
            "server_id": "ainm",
            "deployment_id": "dep_sprite_ainm-trial",
            "observed_at": "2026-10-09T00:47:00.000Z",  # stale historical trial observation
            "provenance": "ainm/docs/briefs/0002-findings.md",
            "liveness_health": "degraded_timeout_observed",
            "oauth_discovery": "ok",
            "mcp_handshake": "ok",
            "authenticated_tool_call": "verified_ok",
            "verified_tool_name": "check_name",
            "foxxe_mcp_version": None,
            "mcp_sdk_version": None,
            "fastmcp_version": None,
        },
        {
            "observation_uid": "mcp_obs_sentinel_stale",
            "server_id": "sentinel",
            "deployment_id": "dep_fly_sentinel-foxxelabs",
            "observed_at": "2026-12-20T12:00:00.000Z",  # stale (> 24h)
            "provenance": "persisted_verification_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            "authenticated_tool_call": "verified_ok",
            "verified_tool_name": "sentinel_stats",
            "foxxe_mcp_version": "0.5.0",
            "mcp_sdk_version": "1.29.1",
            "fastmcp_version": None,
        },
        {
            "observation_uid": "mcp_obs_flyer_liveness_only",
            "server_id": "flyer",
            "deployment_id": "dep_fly_fly-mcp-foxxelabs",
            "observed_at": "2027-01-02T11:10:00.000Z",
            "provenance": "persisted_verification_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            # Liveness green, but authenticated tool call NOT verified!
            "authenticated_tool_call": "unverified",
            "verified_tool_name": None,
            "foxxe_mcp_version": "0.5.0",
            "mcp_sdk_version": "1.30.0",
            "fastmcp_version": None,
        },
    ]

    if include_mcp_conflict:
        # Simulate a conflicting observation: liveness ok but auth tool call failed 421,
        # plus version drift against manifest note (0.5.0 observed vs 0.6.2 in manifest).
        mcp_persisted_observations.append({
            "observation_uid": "mcp_obs_ainm_conflict_421",
            "server_id": "ainm",
            "deployment_id": "dep_fly_ainm-foxxelabs",
            "observed_at": "2027-01-02T11:50:00.000Z",
            "provenance": "persisted_conflict_fixture",
            "liveness_health": "ok",
            "oauth_discovery": "ok",
            "mcp_handshake": "auth_required_401",
            "authenticated_tool_call": "failed_http_421",
            "verified_tool_name": "check_domains",
            "foxxe_mcp_version": "0.5.0",
            "mcp_sdk_version": "1.29.1",
            "fastmcp_version": None,
        })

    return {
        "as_of_utc": as_of_utc,
        "coverage_mode": coverage_mode,
        "programmes": programmes,
        "project_meta": project_meta,
        "registry": {
            "projects": registry_projects,
            "milestones": milestones,
            "worklog": worklog,
            "deployments_cache": deployments_cache,
            "deploy_history": deploy_history,
            "machine_heartbeats": machine_heartbeats,
            "budget": budget,
            "api_registry": api_registry,
            "api_project_map": api_project_map,
            "api_usage": api_usage,
            "anthropic_usage": anthropic_usage,
            "project_spend": project_spend,
            "github_repos": github_repos,
            "divergence_log": divergence_log,
            "briefs": registry_briefs,
            "lifecycle_runs": lifecycle_runs,
        },
        "git_evidence": {
            "coverage": git_scan_coverage,
            "briefs": git_brief_records,
        },
        "worker_observations": worker_observations,
        "external_snapshots": {
            "sentinel": sentinel_snapshot,
            "mnemos": mnemos_snapshot,
        },
        "mcp_sources": {
            "manifest_commit": "3e6912074d9519ff23e57801714e8de8b5129e34",
            "manifest_toml": SYNTHETIC_FLEET_TOML,
            "legacy_static_commit": "8ca353fc3fbabf50e3c4757283767caea7bfabb8",
            "legacy_static_servers": copy.deepcopy(list(LEGACY_STATIC_MCP_SERVERS)),
            "extra_deployments": mcp_deployments,
            "client_aliases": mcp_client_aliases,
            "persisted_observations": mcp_persisted_observations,
        },
    }


def materialize_disposable_v1_sqlite(db_path: Path, bundle: dict[str, Any]) -> Path:
    """Create a disposable SQLite fixture DB matching the exact 23-table v1 schema.

    Used strictly for offline test fixtures; production adapters open it read-only
    (`mode=ro` + `PRAGMA query_only = ON`).
    """
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        for stmt in V1_FIXTURE_SCHEMA_SQL:
            conn.execute(stmt)

        reg = bundle["registry"]

        def _insert_rows(table: str, rows: list[dict[str, Any]]) -> None:
            if not rows:
                return
            cols = list(rows[0].keys())
            placeholders = ", ".join("?" for _ in cols)
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
            for row in rows:
                conn.execute(sql, [row.get(c) for c in cols])

        for table_name in (
            "projects",
            "milestones",
            "worklog",
            "budget",
            "api_registry",
            "api_project_map",
            "api_usage",
            "deployments_cache",
            "deploy_history",
            "machine_heartbeats",
            "anthropic_usage",
            "github_repos",
            "divergence_log",
            "project_spend",
            "briefs",
            "lifecycle_runs",
        ):
            _insert_rows(table_name, reg.get(table_name, []))

        conn.commit()
    finally:
        conn.close()
    return db_path
