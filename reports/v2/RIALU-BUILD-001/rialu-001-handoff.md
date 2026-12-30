# RIALU-BUILD-001 (G3) — `RIALU-001` Implementation Handoff

**Target Brief:** `briefs/RIALU-001.md` — Unified records and legacy capability inventory *(currently `not-started`; do not start until explicit owner approval)*
**Date:** 2026-12-30
**Pinned Inputs:**
- Registration base: `8cef7d377efd64dab42ae4c81cd47b906179b163` (`origin/dev/v2.0-build-prep`) / `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` (`origin/dev/v2.0`)
- Accepted source/offline audit: `ba00f94171f6549806a4ac2433bb144f4cadd0d6` (`reports/v2/RIALU-AUDIT-001/`)
- Authority reference model: `d92041e00f6f658996929af7c1c996aa236405de` *(pending G1 finding disposition / bounded corrective `RIALU-000-R2` and owner acceptance)*
- Decision authority requirement: `0d2d503caaf043963aa854a896feb7bddf64666d` (`briefs/RIALU-DEC-001.md`)
- QA candidate (recommended, unmerged): `a191b2e9c2b90b0727ee6fafb17cd6569492d17e`

---

## 1. `RIALU-001` G1 Baseline Inventory & Delta Verification

Per proposed amendment `A-01a`, `RIALU-001` G1 starts from the owner-accepted inventory in `reports/v2/RIALU-AUDIT-001/file-capability-inventory.json` (`ba00f94`) pinned at `fd6522a` rather than re-auditing all 234 files from scratch.

### Verified Delta from `fd6522a` to `8cef7d3` (Registration Base)
- **Production runtime files changed:** **`0`** (zero changes to `main.py`, `db.py`, `routers/*`, `mcp_server.py`, `poller.py`, `ws_hub.py`, `faire_hub.py`, `agent/*`, `static/*`, or `cli/*`).
- **Documentation / brief files added (`fd6522a..8cef7d3`):**
  - `briefs/RIALU-BUILD-001.md`
  - `docs/v2/owner-direction-2026-12-30.md`
- **If integrated with `d92041e` + `ba00f94` + `0d2d503` (+ optional `a191b2e`):** Still **`0`** v1 production runtime changes; adds offline policy reference model (`tools/v2_policy/*`, `docs/v2/*`, `tests/v2/*`), audit reports, `RIALU-DEC-001`, and optional 3-file test repair.
- **Confirmed v1 SQLite Baseline (`db.py` @ `8cef7d3`):** `23` active tables (`projects`, `milestones`, `sessions`, `worklog`, `budget`, `api_registry`, `api_project_map`, `api_usage`, `deployments_cache`, `deploy_history`, `machine_heartbeats`, `agent_actions`, `terminal_sessions`, `milestone_review_log`, `anthropic_usage`, `agents`, `decisions`, `agent_events`, `github_repos`, `divergence_log`, `project_spend`, `briefs`, `lifecycle_runs`), `4` dropped vault/credential tables, `20` `ALTER TABLE` statements, `12` indexes, `0` `schema_migrations` tracking table.

---

## 2. Proposed `RIALU-001` File & Ownership Map

Strict additive isolation — zero edits to existing HTTP route security handlers, MCP OAuth, WebSockets, pollers, agents, or UI:

| Path (New or Additive) | Responsibility | Legacy Compatibility Guarantee |
| --- | --- | --- |
| `db.py` *(additive only)* | Add `schema_migrations` table + versioned migration runner (`MIGRATION_ID`, `applied_at`, `checksum`, `reversible_plan`); register additive v2 migrations (`v2_001_*`) while preserving all 29 legacy `MIGRATIONS` idempotently. | Existing `init_db()`, `db()`, `row_to_dict()`, and all 23 v1 tables/columns remain 100% intact and query-compatible. |
| `slugs.py` *(new)* | Single canonical ASCII `slugify()`, `validate_slug()`, and `project_for_slug(conn, slug, at=None)` resolver (per `A-01c` / `docs/cc-brief-project-slug-edit.md`). | Existing project rows keep their current slugs untouched; `project_slug_history` backfilled idempotently from `projects`. |
| `v2_records/__init__.py` *(new)* | Public package exports for v2 unified persistence layer. | Zero import side effects on v1 startup. |
| `v2_records/schema.py` *(new)* | Additive DDL & deterministic rollback SQL for v2 tables (Section 3) + schema version registry. | All v2 tables use `v2_*` prefix (plus `schema_migrations`, `project_slug_history`) so zero v1 table names or triggers collide. |
| `v2_records/ids.py` *(new)* | Opaque stable ID generation (e.g., prefixed UUIDv7/ULID-compatible opaque IDs using stdlib `uuid`/UTC timestamp), legacy numeric alias resolution (`legacy_table`, `legacy_id -> entity_id`), and canonical UTC timestamp formatting. | Never reassigns or mutates v1 integer `projects.id`, `milestones.id`, `sessions.id`, `worklog.id`, or `decisions.id`. |
| `v2_records/transitions.py` *(new)* | Explicit state-machine transition guards, terminal-state monotonicity, separate orthogonal state axes (`project_lifecycle`, `brief_scan_status`, `job_state`, `observed_liveness`, `execution_state`, `scientific_verdict`, `owner_disposition`, `publication_approval`), and append-only correction rules. | Enforces PRD invariants: late `started` never reopens terminal run; failed experiment can be accepted while project stays open; project closure requires its own decision. |
| `v2_records/repository.py` *(new)* | Versioned read/write repository helpers using `with db() as conn:` with optimistic concurrency (`expected_version` CAS -> `OptimisticLockError`), event provenance & idempotency (`source_event_id`, `producer`, `correlation_id`, `causation_id`, `schema_version`), cursor pagination, and legacy projection adapters. | Preserves unknown legacy values without coercing to `0` or guessing; separates observations/provenance from owner-authored prose. |
| `v2_records/outbox.py` *(new)* | Durable transactional event outbox (`v2_outbox_events`) with idempotency keys, delivery state (`pending | delivered | failed | dead_letter`), retry metadata, and secret-hygiene allowlist. | Written inside the same SQLite transaction as entity mutations; zero live external calls. |
| `v2_records/decision_seam.py` *(new)* | `RIALU-DEC-001` foundational entity & storage seam (Section 4): typed decision records, immutable revisions, supersession edges, effective vs recorded UTC, CAS expected-revision checks, and impact ledger table — **simulated private authority boundary only**. | Keeps one private authority; does NOT expose hosted approval endpoints or seed production funding records. |
| `docs/v2/data-model.md` *(new)* | Mermaid ER diagrams, state transition diagrams, legacy-to-v2 capability disposition map (delta from `AUDIT-001`), upgrade/validation/recovery/rollback runbook for disposable SQLite fixtures. | Safe synthetic fixtures only; zero live DB migration instructions. |
| `tests/v2/test_rialu_001_*.py` *(new)* | Complete acceptance test suite covering G1–G4, idempotency, concurrency, rollback, legacy compatibility, and `DEC-001` seam (Section 5). | `RIALU_TEST=1`, disposable SQLite, zero network/scheduler side effects. |

---

## 3. Unified Entity Model, Migrations & Legacy Compatibility Design

### 3.1 Core Additive Tables (`v2_*` + `schema_migrations` + `project_slug_history`)

1. **`schema_migrations`**: `(version TEXT PRIMARY KEY, description TEXT NOT NULL, applied_at TEXT NOT NULL, checksum TEXT NOT NULL)` — idempotent tracking for all v2 additive migrations; backfills legacy baseline marker `v1_baseline_029`.
2. **`v2_entity_aliases`**: `(entity_type TEXT, entity_id TEXT, alias_kind TEXT, alias_value TEXT, valid_from_utc TEXT, valid_to_utc TEXT, PRIMARY KEY (entity_type, alias_kind, alias_value, valid_from_utc))` — links opaque v2 IDs (`prj_*`, `dec_*`, `run_*`, etc.) to preserved v1 numeric IDs (`legacy_project_id`, `legacy_decision_id`) and historical slugs without mutating v1 keys.
3. **`project_slug_history`**: `(id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, slug TEXT NOT NULL, from_ts TEXT NOT NULL, to_ts TEXT)` — dated slug resolution matching `docs/cc-brief-project-slug-edit.md`.
4. **Portfolio & Research Lineage:**
   - `v2_programmes` (optional grouping above projects/constellations)
   - `v2_ideas` & `v2_investigations` & `v2_contributions` (supports idea -> investigation -> project without requiring code or hardware; preserves abandoned/deferred intellectual history; separates provenance from owner prose)
   - `v2_projects` (1:1 link to legacy `projects.id` via `legacy_project_id UNIQUE`, opaque `project_uid PRIMARY KEY`, `version INTEGER NOT NULL DEFAULT 1`, orthogonal lifecycle/closure decision ref)
   - `v2_repositories` & `v2_worktrees` (N repositories per project; N independent worktrees per repository/host; never derives identity solely from slug, cwd, PID, or terminal name)
   - `v2_workstreams` & `v2_brief_revisions` (immutable brief revision records pinned by repo/path/commit/content hash; keeps the 5 existing brief status strings `not-started | ready | in-progress | parked | done` + `unknown`)
5. **Execution, Runs, Attempts, Sessions & Machines:**
   - `v2_job_proposals` (always created `held`; tracks `proposal_uid`, `brief_revision_uid`, `expected_version`, `state`, never implies dispatch authority)
   - `v2_runs` & `v2_run_attempts` (deliberate retry creates a new `run_uid`; one job can have multiple attempts with retry ancestry `parent_attempt_uid` and distinct `claim_ref` / `grant_ref`; separates `scheduler_claim_state`, `execution_state`, `scientific_verdict`, `owner_disposition`)
   - `v2_sessions` (agent switch creates a new `session_uid` linked to the same `run_uid`/`attempt_uid`; stores `machine_uid`, `worktree_uid`, `host_boot_id`, `process_generation`)
   - `v2_machines` & `v2_resource_allocations` (enrolled machine opaque IDs + reservation/allocation evidence separate from observed telemetry)
   - `v2_results` & `v2_publication_records` (explicit immutable extract digest, owner approval ref, separate publication status; never auto-published)
6. **Event Provenance, Idempotency, Corrections & Outbox:**
   - `v2_events` (append-only provenance log: `event_uid PRIMARY KEY`, `source_event_id`, `producer`, `entity_type`, `entity_uid`, `entity_revision`, `event_type`, `occurred_at_utc`, `ingested_at_utc`, `actor_id`, `actor_role`, `correlation_id`, `causation_id`, `schema_version`, `payload_json`, `UNIQUE(producer, source_event_id)` for exact replay deduplication)
   - `v2_corrections` (append-only correction records pointing to `supersedes_event_uid` / `target_entity_uid`; never overwrites original evidence)
   - `v2_outbox_events` (durable outbox with `outbox_uid`, `idempotency_key UNIQUE`, `topic`, `entity_uid`, `payload_json`, `status`, `attempts`, `created_at_utc`, `delivered_at_utc`)

### 3.2 Optimistic Concurrency, Unknowns & Reversible Additive Rollback
- **Optimistic versions:** Every mutable projection row carries `version INTEGER NOT NULL DEFAULT 1`. Updates execute `UPDATE ... SET ..., version = version + 1 WHERE uid = ? AND version = ?`; `rowcount == 0` raises `OptimisticLockError` (no last-writer-wins).
- **Unknown vs zero:** Numeric/status observation columns remain nullable (`NULL` = unknown, distinct from `0` or `false`); legacy unrecognised enum values are preserved verbatim in `legacy_raw_*` / `unknown` state rather than silently coerced.
- **Reversible additive rollback:** Because `RIALU-001` makes **zero destructive mutations** to any of the 23 v1 tables, rollback on a disposable copy executes a deterministic down-migration dropping `v2_*`, `project_slug_history`, and removing `v2_001_*` rows from `schema_migrations`, verifying identical pre-upgrade v1 table row counts, foreign keys (`PRAGMA foreign_key_check`), and legacy query outputs.

---

## 4. `RIALU-DEC-001` Contract Mapping Across Briefs

`briefs/RIALU-DEC-001.md` (`0d2d503`) is an owner-approved requirement addendum to PRD P05. It MUST preserve the single private authority (`RIALU-000-R1`/R2 `private_verifier`) and NEVER introduce a competing authority or seed production funding data.

| `DEC-001` Requirement / Work Package | Primary Owner | Exact Boundary & Deliverables |
| --- | --- | --- |
| **Foundational entity & schema seam (`W0` + schema half of `W1`)** | **`RIALU-001`** | Additive tables: `v2_decisions` (stable `decision_key`, `scope`, `subject`, `tenant_scope`, `active_revision_uid`, `version`), `v2_decision_revisions` (immutable `revision_uid`, `decision_key`, `value_json`, `value_type`, `unit`, `state` in `proposal|approved|superseded|revoked|disputed`, `approver_id`, `authority_scope`, `source_refs_json`, `effective_from_utc` nullable so unknown original effective date stays `NULL`, `effective_to_utc`, `recorded_at_utc`, `supersedes_revision_uid`, `reason`, `expected_parent_revision_uid`, `idempotency_key`), `v2_decision_impacts` (`impact_uid`, `decision_key`, `revision_uid`, `document_ref`, `expected_revision`, `proposed_amendment`, `reconciled_state`). Append-only audit events in `v2_events`. Link legacy `decisions.id` via `v2_entity_aliases`. **Zero hosted approval write path; zero production funding seed.** |
| **Deterministic resolution, as-of queries, conflict/offline handling & private approval workflow (logic half of `W1`, write half of `W2`, `W4` synthetic rehearsal, `W5` freeze tests)** | **`RIALU-007`** | Implement deterministic resolver (`resolve_decision(key, as_of_utc)` enforcing at most one active approved revision per key+interval else explicit `disputed`/`unknown`; never falls back to superseded value on authority service failure — returns `unavailable`/`stale` with provenance; never last-writer-wins or semantic similarity). Integrate strictly with the **existing private approval workflow** (`private_verifier`) — hosted/UI/MCP callers propose only. Execute `W5` freeze tests using synthetic/private regression fixtures (`docs/decision-authority-funding-fixture.json` treated strictly as regression fixture, NOT production permission or funding seed; separates EUR 500k raise, EUR 50k STEP requirement, EUR 40k hardware estimate; zero edits to business plan/deck/financial docs). |
| **Authenticated scoped read MCP & API (`W2` read surface)** | **`RIALU-004`** | Expose scoped read-only MCP/API operations `resolve_decision`, `list_history`, `list_impacts` returning typed value, unit, status, scope, revision, effective/recorded UTC, citations, and freshness/unavailable provenance, plus proposal-only submission. Enforce project/tenant access scope server-side (coordinate shared read schema with `AIRE-DEC-001`). |
| **Current vs historical UI, comparison, conflict queue & impact ledger (`W3`)** | **`RIALU-006`** *(UI shell & accessibility)* + **`RIALU-007`** *(decision workflow wiring)* | Render current vs superseded revisions, conflict queue, and impact ledger (affected documents, expected revision, proposed amendment, owner review, reconciled state) with zero silent automatic document edits or publication. |

---

## 5. Proposed `RIALU-001` Acceptance Test Matrix

All tests execute offline under `RIALU_TEST=1` with disposable SQLite fixtures and zero live services:

| Gate / Area | Test Cases Required | Pass Criterion |
| --- | --- | --- |
| **G1 — Complete Capability & Delta Map** | Programmatic assertion verifying every registered router in `main.py`, all 7 MCP tools in `mcp_server.py`, all 23 SQLite tables in `db.py`, and all Faire/Timire inventory entries from `AUDIT-001` (`ba00f94`) appear in the disposition table with explicit `retain|adapt|isolate|defer|retire_candidate|unverified` label, owner, and test ref. | 0 unmapped routes, tools, or tables; unverifiable entries labelled explicitly. |
| **G2 — Idempotent Migration & Rollback** | (a) Initialise empty DB; (b) populate representative v1 fixture (all 23 tables, legacy numeric IDs, non-ASCII slugs, unknown status values, pending decisions, Suim rollups); (c) run upgrade pass #1 and upgrade pass #2 -> verify equal row counts, `PRAGMA foreign_key_check == []`, unchanged legacy numeric IDs, all existing v1 query tests pass; (d) copy DB and execute rollback -> verify pre-upgrade v1 counts/queries restored cleanly. | Equal counts across passes 1 & 2; 0 FK errors; 100% existing v1 regression pass; clean rollback verified. |
| **G3 — Concurrent Runs, Attempts, Idempotency & Optimistic Locks** | (a) 3 simultaneous runs of the same project across distinct worktrees/hosts + 2 attempts of one brief revision remain distinct with intact retry ancestry; (b) duplicate `source_event_id` delivery deduplicates cleanly; (c) late `started` event after `finished`/`stopped`/`failed`/`cancelled`/`superseded` is recorded in `v2_events` without reopening the run; (d) stale `expected_version` update raises `OptimisticLockError` (no LWW); (e) interrupted/rolled-back SQLite write leaves totals and outbox consistent; (f) append-only correction preserves original record. | Zero corrupted totals, zero reopened terminal runs, zero duplicate events, atomic outbox parity. |
| **G4 — Independent Verdicts & Project Closure** | Accept a failed experiment (`execution_state=finished`, `scientific_verdict=negative`, `owner_disposition=accepted`) while project remains `open`/`development`; verify project closure requires its own explicit recorded closure decision; verify schema ER/transition diagrams and reproducible disposable fixture. | Failed experiment accepted without flipping verdict to pass or closing project. |
| **`DEC-001` Seam & `slugs.py` Tests** | (a) `slugify`/`validate_slug`/`project_for_slug` temporal resolution (including freed slug reuse); (b) `v2_decision_revisions` rejects duplicate revision overwrite, preserves `effective_from_utc=NULL` (no invented date), enforces CAS `expected_parent_revision_uid`, links `v2_decision_impacts`, keeps `v2_decisions` private-authority-only with zero production seed rows. | All seam invariants pass; zero changes to existing `projects.slug` rows on migration. |

---

## 6. Dependency-Based Next Assignment Sequence (No Commercial Calendar)

Work is sequenced strictly by technical and governance dependencies — not calendar dates or commercial release schedules:

```mermaid
flowchart LR
    OWN["Owner Gate:<br/>Review G1 Findings &<br/>Approve Base + QA + Amendments"] --> R02["Step 1a: Bounded Corrective<br/>RIALU-000-R2 (Fix F-01..F-12)<br/>+ Owner Acceptance"]
    OWN --> R01["Step 1b (Can Start on Approved Base):<br/>RIALU-001 Unified Records<br/>(Simulated Private Seam Only)"]
    R02 --> PAR["Step 2: GATE-008-PARITY-0<br/>Shared Grant/Claim/P06a<br/>Interface Fixtures"]
    R02 --> SEC["Step 2b: RIALU-SEC-001<br/>(REM-05, REM-08 Core Hardening)<br/>w/ Approved Path Boundaries"]
    PAR --> TSEC["Step 3a: TIMIRE-SEC-001 G1-G5<br/>(Timire Repo — REM-02)"]
    R01 --> R05["Step 3b: RIALU-005<br/>(Adapters, P04a, G7 Telemetry)"]
    R01 --> R02_04["Step 3c: RIALU-002 -> 003 -> 004<br/>(Ideas, Repos, Scoped MCP + DEC-001 Read)"]
    R01 --> COST["Optional Parallel:<br/>RIALU-COST-001 G0/G0a<br/>(Synthetic Billing Fixtures)"]
    R05 --> R06["Step 4: RIALU-006<br/>(Accessible UI + 5 Palettes)"]
    R02_04 --> R06
    R06 --> R07["Step 5: RIALU-007<br/>(Decisions/DEC-001, Outbox, REM-07)"]
    R07 --> R08["Step 6: RIALU-008<br/>(Timire Integration, Private Controls, REM-03/04)"]
    TSEC --> R08
    SEC --> R08
    R08 --> R09["Step 7: RIALU-009 -> RIALU-010<br/>(Migration, Integrated Acceptance, Faire Assessment)"]
```

1. **Immediate Owner Decision Gate (Now):**
   - Accept or request bounded corrective revision (`RIALU-000-R2`) for the G1 findings (`F-01`–`F-12`) in `tools/v2_policy/`.
   - Approve exact v2 integration base (`Stage A` + separate test-only QA cherry-pick `a191b2e9` -> `Stage B`).
   - Approve scoped `RIALU-001` brief amendments (`A-01a`..`A-01e`) and path ownership boundaries.
2. **Next Engineering Assignments (Unblocked After Owner Gate):**
   - **Track 1 (Authority Critical Path):** Execute bounded corrective `RIALU-000-R2` (fixing `F-01`–`F-12` + re-review) -> obtain explicit owner acceptance -> publish `GATE-008-PARITY-0` fixtures -> release **`TIMIRE-SEC-001` G1–G5** and **`RIALU-SEC-001`**.
   - **Track 2 (Foundational Data Path — can run in parallel once integration base + `001` scope approved):** Execute **`RIALU-001`** on the approved base (strictly additive persistence + simulated private authority seam; zero privileged runtime changes), which unblocks `RIALU-002`, `RIALU-005`, and integrated `RIALU-COST-001`.
