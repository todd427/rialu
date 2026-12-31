# Rialú v2.0 — Unified Data Model, Capability Matrix & Migration Runbook (`RIALU-001`)

**Status:** Engineering specification & disposable SQLite implementation (`RIALU-001`, owner review pending)  
**Pinned Wave 3 Canonical Baseline:** `2135f11ca6516f7495f2c680c7817af7a6a90e5d` (`origin/integration/rialu-v2-baseline-w3`)  
**Pinned Audit Source Inventory:** `ba00f94171f6549806a4ac2433bb144f4cadd0d6` (`reports/v2/RIALU-AUDIT-001/`, pinned at `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`)  
**Governance Scope:** Strictly additive SQLite persistence (`v2_*`, `schema_migrations`, `schema_migration_log`, `project_slug_history`) and inert/fail-closed simulated private authority seam. **Zero live migration, zero production changes, zero privileged runtime wiring.**

---

## 1. G1 — Legacy Capability Inventory & Delta Reconciliation

### 1.1 Verified Delta (`fd6522ad -> 2135f11ca6516f7495f2c680c7817af7a6a90e5d`)

- **v1 production runtime files changed:** **`0`** (`main.py`, `db.py`, `routers/*`, `mcp_server.py`, `poller.py`, `ws_hub.py`, `faire_hub.py`, `agent/*`, `static/*`, `cli/*` were unchanged between `fd6522ad` and canonical Wave 3 baseline `2135f11`).
- **Baseline additions between `fd6522ad` and `2135f11`:** `briefs/RIALU-*`, `docs/v2/*`, `docs/decision-authority-funding-fixture.json`, `reports/v2/*`, `tools/v2_policy/*`, `tests/v2/*`, and the 3 QA-repaired test files (`tests/test_cc_wrapper.py` retired; `tests/test_usage.py` & `tests/test_export.py` date fixtures fixed).
- **Confirmed v1 SQLite Baseline:** All **23 active v1 tables** preserved byte-for-byte with zero destructive schema mutations (`projects`, `milestones`, `sessions`, `worklog`, `budget`, `api_registry`, `api_project_map`, `api_usage`, `deployments_cache`, `deploy_history`, `machine_heartbeats`, `agent_actions`, `terminal_sessions`, `milestone_review_log`, `anthropic_usage`, `agents`, `decisions`, `agent_events`, `github_repos`, `divergence_log`, `project_spend`, `briefs`, `lifecycle_runs`).
- **`deploy_history` Zero-Writer Reconciliation (`A-01d` / `DEF-DB-01`):** `deploy_history` has zero active writers in v1 `poller.py`. `RIALU-001` retains `deploy_history` untouched and adds stable linking via `v2_deploy_links` (`legacy_deploy_history_id -> v2_projects.project_uid`); **`RIALU-COST-001`** owns the eventual poller write path in `poller.py`.

### 1.2 Reconciled Capability Disposition Summary

The complete machine-checked registry lives in [`v2_records/capability_inventory.py`](../../v2_records/capability_inventory.py) and is programmatically verified by `tests/v2/test_rialu_001_g1_inventory.py` against live `main.py`, `mcp_server.py`, `db.py`, and `reports/v2/RIALU-AUDIT-001/file-capability-inventory.json`.

| Category | Coverage | Disposition Breakdown | Key Owner Briefs |
| --- | --- | --- | --- |
| **HTTP & WS Routers** | `main.py` + all `19` registered routers (`104` routes total: `99` HTTP + `5` WS) | `retain` (6), `adapt` (11), `isolate` (3: `main.py` `/ws/terminal` & `/ws/pane`, `machines.py` 5 control routes, `sentinel.py` 2 settings routes) | `001`, `002`, `003`, `004`, `005`, `007`, `008`, `009`, `COST-001`, `SEC-001` |
| **Rialú MCP Tools** | All `7` tools (`list_projects`, `get_project`, `create_project`, `update_project`, `briefs`, `project_census`, `machine_loads`) | `retain` (5), `adapt` (2: `create_project`, `update_project` deferred to `003`/`004`) | `003`, `004`, `005` |
| **Active v1 SQLite Tables** | All `23` active tables in `db.py` | `retain` (19), `adapt` (2: `deploy_history`, `decisions`), `isolate` (2: `agent_actions`, `terminal_sessions`) | `001`, `005`, `007`, `008`, `COST-001` |
| **APScheduler Pollers** | All `7` jobs in `poller.py` | `retain` (2), `adapt` (5: Fly/Railway `deploy_history` + billing in `COST-001`, `poll_briefs` & `sync_project_status` in `009`) | `003`, `005`, `009`, `COST-001` |
| **Worker Agent & Browser SPA** | `agent/rialu-agent.py` + `static/index.html` + `static/term.html` | `adapt` (telemetry & WCAG/CDN SPA), `isolate` (PTY/tmux/`handle_action` remote control) | `005`, `006`, `008` |
| **Faire Desktop (`2aefa83`)** | Cards/God Mode, Context+Mnemos, Decisions/Timeline, Decision Popup, Auto-Approve Config, Watch-first CC, 9 Tauri commands, 6 broken/drifted interfaces | `adapt` (3), `isolate` (2), `defer` (1), `retire_candidate` (2 — assessment strictly in `RIALU-010`) | `002`, `006`, `007`, `008`, `010` |
| **Timire (`2cee19f` + `49dd3ab`)** | Schema v2 (`jobs`, `machines`, `meta`), 11 CLI subcommands, 10 MCP tools, P06a placement spec | `adapt` (storage/CLI), `isolate` (MCP mutation tools behind signed grants), `defer` (P06a parity vectors) | `TIMIRE-SEC-001`, `RIALU-008` |
| **Explicitly Unverified (Offline)** | Live Fly/Access/DB state, Faire Rust/Playwright runtime, live multi-GPU host telemetry, live external APIs | `unverified` (4 explicit entries — zero live calls or claims) | `005`, `008`, `009`, `010`, `COST-001` |

---

## 2. G2 — Entity Model & Schema Architecture

### 2.1 Portfolio, Research Lineage & Legacy Alias ER Diagram

```mermaid
erDiagram
    v2_programmes ||--o{ v2_ideas : "groups"
    v2_programmes ||--o{ v2_investigations : "groups"
    v2_programmes ||--o{ v2_projects : "groups"
    v2_ideas ||--o{ v2_investigations : "spawns"
    v2_investigations ||--o{ v2_projects : "graduates_to"
    v2_ideas ||--o{ v2_contributions : "receives"
    v2_investigations ||--o{ v2_contributions : "receives"
    v2_projects ||--o{ v2_contributions : "receives"
    projects ||--o| v2_projects : "legacy_project_id"
    projects ||--o{ project_slug_history : "dated_slugs"
    v2_projects ||--o{ v2_repositories : "owns_many"
    v2_repositories ||--o{ v2_worktrees : "checked_out_as"
    v2_machines ||--o{ v2_worktrees : "hosts"
    v2_projects ||--o{ v2_workstreams : "organises"
    v2_projects ||--o{ v2_brief_revisions : "pins"
    v2_workstreams ||--o{ v2_brief_revisions : "contains"
    v2_repositories ||--o{ v2_brief_revisions : "sources"
    v2_projects ||--o{ v2_deploy_links : "stably_links"
    deploy_history ||--o{ v2_deploy_links : "legacy_deploy_history_id"
```

### 2.2 Execution, Attempts, Sessions, Results, Publications & Provenance ER Diagram

```mermaid
erDiagram
    v2_projects ||--o{ v2_job_proposals : "proposes_held"
    v2_brief_revisions ||--o{ v2_job_proposals : "specifies"
    v2_projects ||--o{ v2_runs : "executes"
    v2_job_proposals ||--o{ v2_runs : "originates"
    v2_brief_revisions ||--o{ v2_runs : "targeted_by"
    v2_worktrees ||--o{ v2_runs : "runs_in"
    v2_machines ||--o{ v2_runs : "runs_on"
    v2_runs ||--o{ v2_runs : "parent_run_uid"
    v2_runs ||--o{ v2_run_attempts : "attempts"
    v2_run_attempts ||--o{ v2_run_attempts : "parent_attempt_uid"
    v2_runs ||--o{ v2_sessions : "hosts_agents"
    v2_run_attempts ||--o{ v2_sessions : "linked_attempt"
    v2_machines ||--o{ v2_resource_allocations : "allocates"
    v2_runs ||--o{ v2_results : "produces"
    v2_results ||--o{ v2_publication_records : "extracts_to"
    v2_events ||--o{ v2_corrections : "supersedes_event_uid"
    v2_events ||--o{ v2_outbox_events : "emits_atomically"
```

### 2.3 DEC-001 Authoritative Decision Register Storage Seam ER Diagram

```mermaid
erDiagram
    v2_projects ||--o{ v2_decisions : "optional_scope"
    v2_decisions ||--o{ v2_decision_revisions : "immutable_revisions"
    v2_decision_revisions ||--o{ v2_decision_revisions : "supersedes_revision_uid"
    v2_decisions ||--o{ v2_decision_impacts : "tracks_documents"
    v2_decision_revisions ||--o{ v2_decision_impacts : "requires_reconcile"
```

### 2.4 Versioned Additive Migrations (Explicit Opt-In Only)

> **Activation Boundary (`RIALU-001-R1`):** Ordinary application startup (`init_db()` / `main.lifespan` / `seed_config.py`) runs **v1 migrations only** (`include_v2=False` by default) and creates zero v2 tables, ledger tables, or slug history rows. No environment variable or implicit import/connection path activates v2. Once v2 tables exist on a store, subsequent ordinary `init_db()` startups leave v2 records untouched and do **not** auto-advance newer pending migration generations. Additive v2 migrations run **only** when explicitly requested via `init_db(include_v2=True)` or offline `v2_records.migrations.apply_v2_migrations(...)`. Explicit opt-in is strictly for disposable SQLite qualification and does **not** constitute owner approval for live/production data (`RIALU-009` + separate owner authorisation required).

| Version | Description | Reversible Plan |
| --- | --- | --- |
| `v1_baseline_029` | Baseline marker for the 29 legacy idempotent v1 migrations (23 active tables) | Never dropped by v2 rollback |
| `v2_001_slug_history_and_aliases` | `project_slug_history` + `v2_entity_aliases` + lookup indexes | Drop `v2_entity_aliases`, `project_slug_history` |
| `v2_002_unified_portfolio_and_execution` | 18 additive `v2_*` portfolio, execution, machine, result, publication, and deploy-link tables | Drop all 18 tables in reverse FK dependency order |
| `v2_003_events_corrections_outbox` | Append-only `v2_events` & `v2_corrections` (with SQLite `BEFORE UPDATE`/`DELETE` immutability triggers) + durable `v2_outbox_events` | Drop triggers then drop outbox, corrections, events |
| `v2_004_dec001_decision_seam` | `v2_decisions`, immutable `v2_decision_revisions` (with immutability triggers), `v2_decision_impacts` | Drop triggers then drop impacts, revisions, decisions |
| `v2_005_legacy_v1_backfill` | Idempotent backfill of `project_slug_history`, `v2_projects`, `v2_entity_aliases`, and `v2_deploy_links` without mutating any v1 row | Remove backfilled legacy-linked rows without touching v1 tables |

---

## 3. G3 — Orthogonal State Axes, Provenance & Concurrency Contracts

### 3.1 Independent Execution State Machine (Terminal Monotonicity)

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> starting
    pending --> running
    pending --> cancelled
    pending --> superseded
    pending --> failed
    starting --> running
    starting --> finished
    starting --> stopped
    starting --> failed
    starting --> cancelled
    starting --> superseded
    running --> finished
    running --> stopped
    running --> failed
    running --> cancelled
    running --> superseded
    finished --> [*]
    stopped --> [*]
    failed --> [*]
    cancelled --> [*]
    superseded --> [*]
```

- **Terminal states (`finished`, `stopped`, `failed`, `cancelled`, `superseded`) are strictly immutable.** Late `starting`/`running` events arriving after a terminal state are recorded in `v2_events` as out-of-order observations (`out_of_order=True`) without reopening the run.
- **Orthogonal axes:** `scheduler_claim_state`, `execution_state`, `observed_liveness`, `scientific_verdict`, `owner_disposition`, `project_lifecycle`, and `publication_approval` are stored and transitioned independently.

### 3.2 Independent Verdict vs Project Closure

```mermaid
flowchart LR
    EXP["Run execution_state = finished or failed"] --> VER["scientific_verdict = negative"]
    VER --> DISP["owner_disposition = accepted (verdict stays negative)"]
    DISP --> OPEN["v2_projects.lifecycle_state stays open / development"]
    DEC["Explicit recorded closure decision in v2_decisions"] --> CLOSE["v2_projects.lifecycle_state = closed"]
```

- Accepting a `negative` (failed) experiment sets `owner_disposition='accepted'` while preserving `scientific_verdict='negative'` and leaving `v2_projects.lifecycle_state` open.
- A missing report (`report_present=0`) can NEVER be recorded as `scientific_verdict='positive'`.
- Closing a project requires a recorded `closure_decision_uid` in `v2_decisions`; calling `transition_project_lifecycle(..., target_state="closed")` without it raises `ClosureDecisionRequiredError`.
- A held job proposal (`v2_job_proposals.state='held'`, `authority_conferred=0` enforced by `CHECK (authority_conferred = 0)`) NEVER confers execution authority.

### 3.3 Idempotency, CAS, Pagination & Durable Outbox

- **Event replay:** `v2_events` enforces `UNIQUE(producer, source_event_id)` plus `payload_sha256`. Exact replay returns `deduplicated=True` with zero duplicate writes; conflicting replay under the same key raises `IdempotencyConflictError`.
- **Append-only immutability:** SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers prevent in-place modification of `v2_events`, `v2_corrections`, and `v2_decision_revisions`. Corrections append to `v2_corrections` referencing `supersedes_event_uid`.
- **Optimistic concurrency:** Mutable projection rows carry `version INTEGER NOT NULL DEFAULT 1`. Updates guard `WHERE uid = ? AND version = ?` and raise `OptimisticLockError` on stale edits (no last-writer-wins).
- **Deterministic cursor pagination:** `list_events`, `list_runs_for_project`, and `list_outbox_events` use stable `(timestamp_utc, uid)` keyset cursors encoded as URL-safe base64.
- **Durable outbox:** `v2_outbox_events` rows are inserted inside the same SQLite transaction as entity mutations (atomic rollback on error) and validated against secret-bearing keys (`SecretHygieneError`).

### 3.4 Canonical Temporal Alias Integrity & Resolution (`RIALU-001-R2`)

- **Single shared UTC representation:** `slugs.py` and `v2_records/ids.py` share one strict UTC parser (`parse_utc`) and canonical normaliser (`normalize_utc`). Whole-second and millisecond instants format as `YYYY-MM-DDTHH:MM:SS.mmmZ`, while non-zero microsecond instants preserve all 6 fractional digits (`YYYY-MM-DDTHH:MM:SS.ffffffZ`). Timezone offsets (`+02:00`, `-05:00`, `+0000`, `Z`, `z`) and SQLite UTC space-separated timestamps convert losslessly to UTC; `None` is preserved verbatim (never guessed as current time or epoch on query), and empty/malformed/date-only/non-ASCII-digit/sub-microsecond-lossy inputs fail closed with `ValueError`.
- **Half-open validity intervals `[valid_from_utc, valid_to_utc)`:** All interval membership (`valid_from <= t < valid_to`) and overlap checks (`(a_to is None or b_from < a_to) and (b_to is None or a_from < b_to)`) evaluate parsed UTC `datetime` objects directly in Python — never SQLite lexical string comparison. This acts as a safe comparison adapter over preexisting mixed-format rows without altering any of the 6 pinned migration checksums or destructively rewriting historical records.
- **No silent expired or ambiguous resolution:**
  - Current lookup (`at_utc=None` / `at=None`) resolves an alias only if exactly one valid mapping is active at the current UTC instant (`now_utc`). Closed/expired aliases and future-dated aliases return `None` (never falling back to an outdated ID); `resolve_alias_detail()` explicitly classifies `active`, `historical`, `future`, `expired`, and `absent`.
  - As-of historical lookup (`at_utc=...` / `at=...`) returns the unique match at that instant or `None` if absent/in a gap.
  - **Fail-closed duplicate & corruption policy:** Overlapping intervals raise `AliasAmbiguityError` / `SlugAmbiguityError` even when multiple overlapping rows point to the **same** entity (preventing silent collapse of mixed-format PK duplicates or split-brain history boundaries). Malformed stored timestamps or non-positive intervals (`valid_to <= valid_from`) raise `AliasHistoryCorruptionError` / `SlugHistoryCorruptionError`.
- **Transactional writes & atomic rename:** `register_alias`, `close_alias`, and `record_project_slug_rename` execute inside `BEGIN IMMEDIATE` + SQLite `SAVEPOINT` guards, rejecting overlapping intervals (`AliasConflictError` / `SlugCollisionError`) while treating exact semantic retries as idempotent no-ops. Any mid-rename conflict or SQLite write error rolls back `projects.slug`, `project_slug_history`, and `v2_entity_aliases` atomically, preserving legacy numeric IDs, legacy non-ASCII slugs, and `narrative_written_at`.
- **Post-Rename Backfill Idempotency, Reverse Identity Validation & History Integrity (`RIALU-001-R3` / `RIALU-001-R4`, closes `DEF-W5-BACKFILL-01`):**
  - `v2_records/schema.py::sync_legacy_backfill` executes inside `atomic_write_savepoint` (`BEGIN IMMEDIATE` + `SAVEPOINT`) so concurrent invocations serialize cleanly and any validation, corruption, conflict, or mid-write SQLite abort rolls back all-or-nothing across `project_slug_history`, `v2_projects`, `v2_entity_aliases`, and `v2_deploy_links` (preserving any enclosing outer transaction if the caller catches the error).
  - Initial `legacy_project_id` and `legacy_slug` aliases are registered **only when genuinely absent** on an unrenamed project whose `project_slug_history` confirms a single open interval matching `(projects.slug, projects.created_at, NULL)`.
  - When a project already has `v2_entity_aliases` `legacy_slug` history, `sync_legacy_backfill` **never blindly skips** the project and **never backdates** `projects.slug` to `projects.created_at`. Instead, it strictly validates via parsed UTC `datetime` semantics (preserving preexisting mixed-format timestamp strings without rewrite):
    1. **Bidirectional `legacy_project_id` identity validation (`RIALU-001-R4`):** validates both **forward** by `alias_value = str(legacy_id)` (single open active row pointing to `project_uid`, no conflicting owner, no orphan when `v2_projects` row is absent) and **reverse** by `entity_id = project_uid` (failing closed atomically on any extra/conflicting `legacy_project_id` alias value attached to an already-tracked `project_uid` and on any orphaned different-value `legacy_project_id` alias attached to a deterministic `project_uid` when no `v2_projects` row exists). Valid prelinked `create_project(..., legacy_project_id=...)` identities (including custom UIDs and later/default `created_at_utc`), exact existing aliases, nullable `projects.created_at`, and legitimate first imports remain accepted with zero automatic deletion, repair, rebinding, or history rewrite;
    2. Single-project timeline validity and contiguity (no malformed timestamps, non-positive intervals, overlaps, or unexplained gaps) in both `project_slug_history` and `v2_entity_aliases`;
    3. Exact active open slug correspondence to `projects.slug` and earliest interval correspondence to `projects.created_at` (when non-NULL);
    4. Exact 1-to-1 `(slug, from_dt, to_dt)` correspondence between `project_slug_history` and `v2_entity_aliases`, plus global pairwise disjointness across all projects for every referenced slug.
  - Corrupt, ambiguous, conflicting, missing, or unexplained inconsistent histories (including direct v1 `UPDATE projects SET slug = ...` mutations bypassing `record_project_slug_rename`, deleted `project_slug_history` or `v2_entity_aliases` rows, extra/orphaned conflicting `legacy_project_id` aliases, boundary mismatches, gaps, or backdated overlapping slug reuse) are rejected fail closed without inferring missing intervals or rewriting historic rows.
  - **Count semantics (owner-adopted in `RIALU-001-R4`):**
    - `slug_history_inserted`, `v2_projects_inserted`, and `deploy_links_inserted` count **net-new** inserted rows (`0` on idempotent repeat).
    - `aliases_registered` uses **net-new** semantics for project aliases (`legacy_project_id` and `legacy_slug`: `2` on initial import of a new project, `1` when registering `legacy_slug` for a prelinked `create_project` row whose `legacy_project_id` already exists, and **`0` on idempotent repeat** when existing valid project aliases are retained), while **retaining row-processed semantics** for non-project legacy entity aliases (`decisions`, `sessions`, `milestones`, `worklog`, `agents`, `machine_heartbeats` — incremented once per non-NULL legacy row passed to idempotent `register_alias()`). Callers (`v2_records/migrations.py::apply_v2_migrations` exposes the return dict under `"backfill"`) do not branch on `aliases_registered`.
  - All 6 pinned migration checksums (`v1_baseline_029`, `v2_001`..`v2_005`), default 23-table v1 startup, and explicit 51-table opt-in remain byte-for-byte unchanged.
- **Deferred External Wiring Requirements (`RIALU-003` / `RIALU-004` / `RIALU-009`):** External HTTP/MCP project rename, alias-resolution routes, and live/production migration remain **HELD** until owner acceptance of `RIALU-001-R4`, later reconciliation into the workspace candidate branch, and explicit separate release of `RIALU-003`/`004`/`009`. When wired in `RIALU-003`/`004`, callers MUST: (1) map `SlugCollisionError`/`AliasConflictError` to HTTP `409 Conflict`, `SlugAmbiguityError`/`AliasAmbiguityError`/`*HistoryCorruptionError` to explicit conflict/diagnostic errors (never silent fallback), and malformed `at_utc` query parameters to `400 Bad Request`; (2) surface `resolve_alias_detail()` status explicitly so expired vs future vs absent aliases remain distinguishable to clients; (3) ensure `RIALU-009` live migration dry-run reconciliation verifies zero corrupt/inconsistent alias or slug histories prior to cutover.

---

## 4. G4 — Disposable SQLite Upgrade, Validation, Recovery & Rollback Runbook

> **WARNING:** All procedures below apply strictly to **disposable SQLite test fixtures** under `RIALU_TEST=1`. **No live or production migration is authorised by `RIALU-001` or `RIALU-001-R1`.** Explicit opt-in (`include_v2=True` or `apply_v2_migrations(...)`) is required to activate v2 DDL/backfill; ordinary `init_db()` startup remains v1-only. `RIALU-009` must later qualify production migration and the owner must separately authorise any live migration.

### 4.1 Initialise Empty Disposable Store (Explicit v2 Opt-In)

```bash
RIALU_TEST=1 RIALU_DB=/tmp/rialu_empty.db python -c "
from db import init_db, db
from v2_records.migrations import verify_schema_integrity
init_db(include_v2=True)
with db() as conn:
    print(verify_schema_integrity(conn))
"
```

### 4.2 Two-Pass Upgrade & Idempotency Verification on a Disposable v1 Fixture

```bash
cp /path/to/disposable_v1_fixture.db /tmp/rialu_upgrade_test.db
RIALU_TEST=1 RIALU_DB=/tmp/rialu_upgrade_test.db python -c "
from db import init_db, db
from v2_records.migrations import verify_schema_integrity

init_db(include_v2=True)  # Explicit opt-in Pass 1
with db() as conn:
    c1 = {t: conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
          for (t,) in conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\")}

init_db(include_v2=True)  # Explicit opt-in Pass 2 (must produce identical counts)
with db() as conn:
    c2 = {t: conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
          for (t,) in conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\")}
    integrity = verify_schema_integrity(conn)

assert c1 == c2, f'Pass mismatch: {c1} vs {c2}'
assert integrity['ok'], integrity
print('Two-pass upgrade verified:', integrity)
"
```

### 4.3 Rollback & Recovery on a Copied Disposable Fixture

```bash
cp /tmp/rialu_upgrade_test.db /tmp/rialu_rollback_copy.db
RIALU_TEST=1 RIALU_DB=/tmp/rialu_rollback_copy.db python -c "
from db import db
from v2_records.migrations import rollback_v2_migrations, get_migration_log, verify_schema_integrity

res = rollback_v2_migrations('/tmp/rialu_rollback_copy.db', actor='operator-sim', reason='rollback_drill')
print('Rollback result:', res)
assert res['foreign_key_violations'] == []
with db() as conn:
    print('Integrity:', verify_schema_integrity(conn))
    print('Rollback provenance entries:', [e for e in get_migration_log(conn) if e['action'] == 'rollback'])
"
```

### 4.4 Failure Recovery Behaviour

Each versioned migration checks and executes inside an explicit SQLite `BEGIN IMMEDIATE ... COMMIT` transaction (`isolation_level=None`, `PRAGMA busy_timeout=15000`), serializing concurrent explicit migration calls safely. If any DDL statement or backfill hook raises an error or is interrupted mid-migration:
1. SQLite rolls back the entire transaction atomically (including `CREATE TABLE` statements already run inside that migration), leaving all 23 v1 tables intact.
2. `schema_migrations` receives no partial row for the failed migration.
3. Re-running explicit `init_db(include_v2=True)` (or `apply_v2_migrations(...)`) after resolving the error cleanly retries from the last committed migration version; ordinary `init_db()` startup stays v1-only and never auto-retries or auto-advances v2 migrations.
4. Any post-apply checksum drift raises `MigrationChecksumError` on explicit opt-in and records a `verify_failed` entry in `schema_migration_log`.

---

## 5. DEC-001 Seam Boundaries & Post-R2 Parity Checklist

- **Implemented in `RIALU-001` (W0 + storage half of W1):** `v2_decisions`, immutable `v2_decision_revisions` (nullable `effective_from_utc` so unknown original effective dates stay `NULL`, mandatory `recorded_at_utc`, supersession edge `supersedes_revision_uid`, CAS `expected_parent_revision_uid` + `expected_version`, replay `idempotency_key`), `v2_decision_impacts`, append-only audit events, and `DEFAULT_INERT_AUTHORITY` (fail-closed simulated adapter). Zero production funding rows seeded.
- **Deferred cleanly to downstream briefs:**
  - `RIALU-007`: deterministic as-of resolver, conflict/disputed detection, offline/stale provenance handling, private approval workflow integration, W4/W5 freeze tests.
  - `RIALU-004`: scoped read MCP/API (`resolve_decision`, `list_history`, `list_impacts`).
  - `RIALU-006`: current vs historical UI, conflict queue, and impact ledger views.
- **Mandatory Post-`RIALU-000-R2` Parity Gate:** Before any privileged enforcement or production release, `v2_records/authority.py` must be reconciled against the owner-accepted `RIALU-000-R2` verifier contract (`tools/v2_policy/` / `GATE-008-PARITY-0`).
