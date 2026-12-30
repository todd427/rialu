"""
db.py — SQLite initialisation, migrations, and connection helper.
Database file lives at /data/rialu.db in production (Fly.io volume),
or ./rialu.db locally.

DB_PATH is resolved dynamically on every get_connection() call so that
tests can override RIALU_DB per-test via the environment.
"""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def _db_path() -> str:
    if os.environ.get("FLY_APP_NAME"):
        return "/data/rialu.db"
    return os.environ.get("RIALU_DB", str(Path(__file__).parent / "rialu.db"))


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


MIGRATIONS = [
    # 001 — core tables
    """
    CREATE TABLE IF NOT EXISTS projects (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL,
        slug        TEXT NOT NULL UNIQUE,
        phase       TEXT,
        status      TEXT NOT NULL DEFAULT 'development',
        notes       TEXT,
        repo_url    TEXT,
        machine     TEXT,
        platform    TEXT,
        created_at  TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS milestones (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        title       TEXT NOT NULL,
        due_date    TEXT,
        done        INTEGER NOT NULL DEFAULT 0,
        sort_order  INTEGER NOT NULL DEFAULT 0,
        created_at  TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        session_type    TEXT NOT NULL DEFAULT 'code',
        notes           TEXT,
        started_at      TEXT NOT NULL DEFAULT (datetime('now')),
        ended_at        TEXT,
        duration_minutes INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS worklog (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        date            TEXT NOT NULL DEFAULT (date('now')),
        minutes         INTEGER NOT NULL,
        session_type    TEXT NOT NULL DEFAULT 'code',
        notes           TEXT,
        created_at      TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS budget (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        platform        TEXT NOT NULL,
        service_name    TEXT NOT NULL,
        cost_gbp        REAL NOT NULL DEFAULT 0,
        period          TEXT NOT NULL DEFAULT 'monthly',
        active          INTEGER NOT NULL DEFAULT 1,
        notes           TEXT,
        created_at      TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_registry (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        name                TEXT NOT NULL,
        provider            TEXT NOT NULL,
        auth_key_ref        TEXT,
        billing_model       TEXT NOT NULL DEFAULT 'per_token',
        cost_unit           TEXT,
        cost_per_unit_gbp   REAL DEFAULT 0,
        billing_url         TEXT,
        usage_api_endpoint  TEXT,
        notes               TEXT,
        active              INTEGER NOT NULL DEFAULT 1,
        created_at          TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_project_map (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        api_id              INTEGER NOT NULL REFERENCES api_registry(id) ON DELETE CASCADE,
        project_id          INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        usage_description   TEXT,
        is_primary          INTEGER NOT NULL DEFAULT 0,
        UNIQUE(api_id, project_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_usage (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        api_id          INTEGER NOT NULL REFERENCES api_registry(id) ON DELETE CASCADE,
        project_id      INTEGER REFERENCES projects(id) ON DELETE SET NULL,
        period_start    TEXT,
        period_end      TEXT,
        tokens_in       INTEGER,
        tokens_out      INTEGER,
        call_count      INTEGER,
        cost_gbp        REAL,
        source          TEXT NOT NULL DEFAULT 'manual',
        raw_response    TEXT,
        recorded_at     TEXT NOT NULL DEFAULT (datetime('now'))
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
        checked_at          TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS deploy_history (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        service_name        TEXT NOT NULL,
        platform            TEXT NOT NULL,
        result              TEXT NOT NULL DEFAULT 'unknown',
        commit_hash         TEXT,
        commit_message      TEXT,
        duration_s          INTEGER,
        deployed_at         TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS machine_heartbeats (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        machine_name    TEXT NOT NULL,
        cpu_pct         REAL,
        ram_pct         REAL,
        gpu_pct         REAL,
        processes_json  TEXT,
        repos_json      TEXT,
        received_at     TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_actions (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        machine_name    TEXT NOT NULL,
        action_type     TEXT NOT NULL,
        payload         TEXT,
        status          TEXT NOT NULL DEFAULT 'pending',
        result          TEXT,
        created_at      TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    # 002 — terminal sessions
    """
    CREATE TABLE IF NOT EXISTS terminal_sessions (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        machine_name    TEXT NOT NULL,
        channel_id      TEXT NOT NULL UNIQUE,
        pane_id         TEXT,
        opened_at       TEXT NOT NULL DEFAULT (datetime('now')),
        closed_at       TEXT
    )
    """,
    # 003 — indexes
    "CREATE INDEX IF NOT EXISTS idx_worklog_date ON worklog(date)",
    "CREATE INDEX IF NOT EXISTS idx_worklog_project ON worklog(project_id)",
    "CREATE INDEX IF NOT EXISTS idx_milestones_project ON milestones(project_id)",
    "CREATE INDEX IF NOT EXISTS idx_heartbeats_machine ON machine_heartbeats(machine_name, received_at)",
    # 004 — worklog auto-git lookup
    "CREATE INDEX IF NOT EXISTS idx_worklog_autogit ON worklog(project_id, date, session_type)",
    # 005 — key vault: removed (extracted to Taisce, dropped in migration 020)
    # 007 — milestone review log
    """
    CREATE TABLE IF NOT EXISTS milestone_review_log (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        milestone_id    INTEGER NOT NULL REFERENCES milestones(id) ON DELETE CASCADE,
        project_name    TEXT NOT NULL,
        milestone_title TEXT NOT NULL,
        action          TEXT NOT NULL,
        evidence        TEXT,
        reviewed_at     TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_milestone_review ON milestone_review_log(reviewed_at)",
    # 008 — lines of code in worklog
    "ALTER TABLE worklog ADD COLUMN lines_added INTEGER DEFAULT 0",
    "ALTER TABLE worklog ADD COLUMN lines_removed INTEGER DEFAULT 0",
    # 006 — anthropic token usage (from CSV export)
    """
    CREATE TABLE IF NOT EXISTS anthropic_usage (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        usage_date          TEXT NOT NULL,
        model               TEXT NOT NULL,
        api_key_name        TEXT,
        input_tokens        INTEGER NOT NULL DEFAULT 0,
        cache_write_5m      INTEGER NOT NULL DEFAULT 0,
        cache_write_1h      INTEGER NOT NULL DEFAULT 0,
        cache_read          INTEGER NOT NULL DEFAULT 0,
        output_tokens       INTEGER NOT NULL DEFAULT 0,
        web_searches        INTEGER NOT NULL DEFAULT 0,
        cost_usd            REAL NOT NULL DEFAULT 0,
        imported_at         TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(usage_date, model, api_key_name)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_anthropic_usage_date ON anthropic_usage(usage_date)",
    # 009 — project site URL
    "ALTER TABLE projects ADD COLUMN site_url TEXT",
    # 010 — agents table (Faire Phase 1)
    """
    CREATE TABLE IF NOT EXISTS agents (
        id          TEXT PRIMARY KEY,
        machine     TEXT NOT NULL,
        name        TEXT NOT NULL,
        status      TEXT NOT NULL DEFAULT 'offline',
        last_seen   TEXT,
        config      TEXT,
        created_at  TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    # 011 — decisions queue (Faire Phase 1)
    """
    CREATE TABLE IF NOT EXISTS decisions (
        id            TEXT PRIMARY KEY,
        project_id    INTEGER NOT NULL REFERENCES projects(id),
        trigger_type  TEXT NOT NULL,
        priority      INTEGER DEFAULT 5,
        status        TEXT DEFAULT 'pending',
        payload       TEXT NOT NULL,
        context_refs  TEXT,
        agent_id      TEXT REFERENCES agents(id),
        timeout_secs  INTEGER DEFAULT 300,
        defer_until   TEXT,
        response      TEXT,
        responded_by  TEXT,
        created_at    TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
        resolved_at   TEXT
    )
    """,
    # 012 — agent event stream (Faire Phase 1)
    """
    CREATE TABLE IF NOT EXISTS agent_events (
        id          TEXT PRIMARY KEY,
        agent_id    TEXT NOT NULL REFERENCES agents(id),
        project_id  INTEGER REFERENCES projects(id),
        event_type  TEXT NOT NULL,
        payload     TEXT,
        created_at  TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
    )
    """,
    # 013 — extend projects for Faire
    "ALTER TABLE projects ADD COLUMN cc_session_id TEXT",
    "ALTER TABLE projects ADD COLUMN cost_limit_hr REAL DEFAULT 1.0",
    "ALTER TABLE projects ADD COLUMN auto_approve_rules TEXT",
    # 014 — Faire indexes
    "CREATE INDEX IF NOT EXISTS idx_decisions_status ON decisions(status, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_decisions_project ON decisions(project_id)",
    "CREATE INDEX IF NOT EXISTS idx_agent_events_agent ON agent_events(agent_id, created_at)",
    # 015 — GitHub repo cache
    """
    CREATE TABLE IF NOT EXISTS github_repos (
        id              INTEGER PRIMARY KEY,
        full_name       TEXT NOT NULL UNIQUE,
        name            TEXT NOT NULL,
        description     TEXT,
        html_url        TEXT NOT NULL,
        language        TEXT,
        private         INTEGER NOT NULL DEFAULT 0,
        fork            INTEGER NOT NULL DEFAULT 0,
        archived        INTEGER NOT NULL DEFAULT 0,
        stars           INTEGER NOT NULL DEFAULT 0,
        pushed_at       TEXT,
        created_at      TEXT,
        checked_at      TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    # 016 — project constellations (Phase 7)
    "ALTER TABLE projects ADD COLUMN constellation TEXT",
    # 017–018 — credential store (logins): removed (extracted to Taisce, dropped in migration 020)
    # 019 — runtime state for projects (separate from lifecycle status)
    "ALTER TABLE projects ADD COLUMN runtime TEXT",
    # 020 — drop vault tables: keys + logins migrated to Taisce (taisce.irish).
    # Children (audit logs) first, then parents.
    "DROP TABLE IF EXISTS key_audit_log",
    "DROP TABLE IF EXISTS key_store",
    "DROP TABLE IF EXISTS credential_audit_log",
    "DROP TABLE IF EXISTS credential_store",
    # 021 — divergence digest log (one row per project per run)
    """
    CREATE TABLE IF NOT EXISTS divergence_log (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        project_name TEXT NOT NULL,
        flag        TEXT NOT NULL,
        detail      TEXT,
        window_days INTEGER NOT NULL DEFAULT 30,
        checked_at  TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_divergence_checked ON divergence_log(checked_at)",
    # 022 — current health on projects (first-class, avoids max-by-date subquery)
    "ALTER TABLE projects ADD COLUMN health TEXT",
    "ALTER TABLE projects ADD COLUMN health_checked_at TEXT",
    # 023 — revisit trigger (enables clean no-trigger detection)
    "ALTER TABLE projects ADD COLUMN revisit_trigger TEXT",
    # 024 — Suim per-project spend rollups (see docs/suim-spend-rollup-receiver-prd.md).
    # rollup_key == project_id|window_start|window_end is the idempotency key: Suim
    # re-sends after a lost ack, so the receiver upserts on it (never double-counts).
    # project_id is a projects.slug or NULL (unresolved); store cost_usd as Suim sends.
    """
    CREATE TABLE IF NOT EXISTS project_spend (
        rollup_key    TEXT PRIMARY KEY,
        project_id    TEXT,
        window_start  TEXT NOT NULL,
        window_end    TEXT NOT NULL,
        cost_usd      REAL NOT NULL,
        input_tokens  INTEGER NOT NULL,
        output_tokens INTEGER NOT NULL,
        received_at   TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_spend_project ON project_spend(project_id, window_start)",
    # 025 — narrative staleness (see docs/cc-brief-narrative-staleness.md).
    # narrative_written_at is when the free-text phase/notes were last *authored*.
    # It is deliberately NOT updated_at: updated_at moves on any field change, so
    # an incidental edit silently resets the apparent freshness of prose nobody
    # re-read. Written only on a real value change to phase/notes.
    # narrative_health holds the second, orthogonal flag ('narrative-stale'|NULL) —
    # a project can be healthy on activity and narrative-stale at the same time.
    "ALTER TABLE projects ADD COLUMN narrative_written_at TEXT",
    "ALTER TABLE projects ADD COLUMN narrative_health TEXT",
    # Backfill: updated_at is the only defensible starting point. It is wrong for
    # rows touched since their prose was written, and self-corrects on the next
    # real narrative edit. Guarded on NULL, so it never overwrites a real value.
    "UPDATE projects SET narrative_written_at = updated_at WHERE narrative_written_at IS NULL",
    # 026 — per-die telemetry for Teas (docs/cc-brief-teas-per-die-telemetry.md).
    # cpu_temp_c is nullable by design: the WSL2 hosts (lava, rose) expose no
    # thermal sensor, and a machine that cannot report a temperature must still
    # be able to send a valid heartbeat.
    # gpus_json follows the processes_json/repos_json convention — one JSON list,
    # one entry per card, in nvidia-smi index order. Deliberately NOT a normalised
    # table: machine_heartbeats holds exactly one row per machine (the write path
    # deletes before inserting), so there is no history to model and a join buys
    # nothing. The scalar gpu_pct column stays for Faire's back-compat.
    "ALTER TABLE machine_heartbeats ADD COLUMN cpu_temp_c REAL",
    "ALTER TABLE machine_heartbeats ADD COLUMN gpus_json TEXT",
    # 027 — fleet-wide outstanding-briefs scan (docs/cc-brief-outstanding-briefs.md).
    # One row per brief file found in a registered repo. The scanner does a full
    # replace per repo (delete, then insert), so a brief deleted from its repo
    # disappears on the next scan rather than lingering as a ghost. status is the
    # §2 vocabulary or 'unknown' — never guessed. age_days is measured from the
    # file's last commit date, not mtime, and is the standup's only sort key.
    """
    CREATE TABLE IF NOT EXISTS briefs (
        repo        TEXT NOT NULL,        -- GitHub owner/name
        path        TEXT NOT NULL,
        title       TEXT,
        status      TEXT NOT NULL,        -- not-started|ready|in-progress|parked|done|unknown
        authored    TEXT,                 -- the **Authored:** line, verbatim, if present
        age_days    INTEGER NOT NULL,
        last_commit TEXT,
        scanned_at  TEXT NOT NULL,
        PRIMARY KEY (repo, path)
    )
    """,
    # 028 — Rian lifecycle sync (docs/rian-lifecycle-sync-prd.md).
    # created_at is the *registration* date and the register only began in March
    # 2026, so it cannot answer "what did we start this year". Rian computes a
    # first/last mention per project from the chat exports and POSTs them here;
    # GitHub repo created_at is the fallback for anything that never appeared in
    # chat. Both raw dates are kept alongside the derived started_at, so when the
    # two sources disagree the disagreement stays visible instead of being
    # resolved by deletion.
    "ALTER TABLE projects ADD COLUMN first_seen TEXT",
    "ALTER TABLE projects ADD COLUMN last_seen TEXT",
    "ALTER TABLE projects ADD COLUMN started_at TEXT",
    # started_at_source: 'rian' | 'github' | 'manual' | NULL
    "ALTER TABLE projects ADD COLUMN started_at_source TEXT",
    # One row per received batch, payload verbatim, so a bad run can be seen and
    # reverted without asking Rian to re-derive what it sent.
    """
    CREATE TABLE IF NOT EXISTS lifecycle_runs (
        id          INTEGER PRIMARY KEY,
        source      TEXT NOT NULL,
        run_at      TEXT NOT NULL,
        received_at TEXT NOT NULL DEFAULT (datetime('now')),
        matched     INTEGER NOT NULL,
        unmatched   INTEGER NOT NULL,
        payload     TEXT NOT NULL
    )
    """,
    # 029 — 1-minute load average on the heartbeat (docs/cc-brief-teas-load-1m.md).
    # Nullable: NULL means "platform has none / old agent", never 0.0.
    "ALTER TABLE machine_heartbeats ADD COLUMN load_1m REAL",
]


def init_v1_db() -> None:
    """Run only the 29 legacy v1 migrations idempotently (preserves all 23 v1 tables)."""
    with db() as conn:
        for sql in MIGRATIONS:
            try:
                conn.execute(sql)
            except sqlite3.OperationalError as e:
                if "duplicate column" not in str(e).lower():
                    raise


def init_db(*, include_v2: bool = False) -> None:
    """Initialise the SQLite database.

    Ordinary startup (`init_db()` / `include_v2=False`) runs ONLY the 29 legacy
    v1 migrations idempotently (`init_v1_db()`), preserving v1 startup behaviour
    and creating zero v2 tables, migration ledger tables, or slug history rows.

    Additive versioned v2 migrations are strictly opt-in via explicit
    `init_db(include_v2=True)` or offline `v2_records.migrations.apply_v2_migrations(...)`.
    No environment variable or implicit import/connection path activates v2.
    Explicit opt-in is for disposable SQLite qualification only and does NOT
    constitute owner approval for live/production migration (which requires
    RIALU-009 qualification and separate owner authorisation).
    """
    if not isinstance(include_v2, bool):
        raise TypeError(f"include_v2 must be a bool, got {type(include_v2).__name__}")
    init_v1_db()
    if include_v2:
        from v2_records.migrations import apply_v2_migrations

        apply_v2_migrations(_db_path(), legacy_migrations=MIGRATIONS)


def row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row) if row else {}
