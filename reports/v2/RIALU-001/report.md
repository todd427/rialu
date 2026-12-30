# RIALU-001 — Unified Records, Additive Persistence & Legacy Capability Inventory Report

**Date:** 2026-12-30  
**Execution Branch:** `dev/v2.0-rialu-001`  
**Isolated Worktree:** `/home/Projects/rialu-v2-001` (CPU-only Linux x86_64)  
**Engineering Verdict:** **`PASS_ENGINEERING`**  
**Owner Review:** **`PENDING`** *(an engineering verdict never substitutes for owner acceptance; parity recheck after accepted `RIALU-000-R2` is required before any privileged release)*

---

## 1. Pinned Inputs & Canonical Baseline Receipt Verification

| Input | Ref / Source | Verified Commit SHA | Deterministic Tree / Check |
| --- | --- | --- | --- |
| **Wave 3 spec registration** | `origin/dev/v2.0-wave3-spec` | `6b90a6da586dcccba97e6679f72d5498c536bfd4` | Verified ancestor of canonical baseline |
| **Canonical Wave 3 baseline (`G-base`)** | `origin/integration/rialu-v2-baseline-w3` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | Head tree `d9c1de3205decb7d0244972757b660c77a40bb3d`; `HEAD~1` (`24dac099`) tree `7f943744ce42a24a3262bd0e01010d9ff7485ecf`; Stage B (`bc226738`) tree `be49e868c01d40bbd49a9b511d75b0fcb6d043da`; sole `HEAD~1..HEAD` diff is `reports/v2/WAVE3-BASELINE/receipt.md` |
| **Accepted source/offline audit** | `origin/research/rialu-audit-001` | `ba00f94171f6549806a4ac2433bb144f4cadd0d6` | Verified ancestor; pinned at `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` |
| **Decision authority addendum** | `origin/dev/v2.0-decision-authority` | `0d2d503caaf043963aa854a896feb7bddf64666d` | Verified ancestor (`briefs/RIALU-DEC-001.md`) |

**Verified Baseline Regression Before Edits:** `477 passed, 0 failed, 0 skipped, 0 errors` (`17.07s`, exit code `0`) in isolated disposable virtualenv under `RIALU_TEST=1`.  
**Verified Delta (`fd6522ad -> 2135f11`):** `0` v1 production runtime files changed.

---

## 2. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G1 — Legacy Capability Inventory & Delta Reconciliation** | **`PASS`** | Reconciled all `20` route surfaces (`main.py` + `19` routers, `104` routes), all `7` Rialú MCP tools, all `23` active v1 SQLite tables, all `7` pollers, worker agent, browser SPA, Faire desktop features (including 6 broken/drifted interfaces), Timire capabilities, and `4` explicitly unverified offline entries in [`v2_records/capability_inventory.py`](../../../v2_records/capability_inventory.py) and [`docs/v2/data-model.md`](../../../docs/v2/data-model.md). Documented `deploy_history` zero-writer status (`DEF-DB-01`) with stable linking via `v2_deploy_links` and `RIALU-COST-001` poller write ownership. Programmatically verified by `tests/v2/test_rialu_001_g1_inventory.py` (`5/5` pass). |
| **G2 — Transactional Versioned Migrations, Stable IDs, `slugs.py` & Rollback** | **`PASS`** | Added `schema_migrations` + append-only `schema_migration_log`, `project_slug_history`, `v2_entity_aliases`, and `v2_*` tables via atomic `BEGIN IMMEDIATE` transactions. Unified ASCII `slugs.py` (`slugify`, `validate_slug`, dated `project_for_slug`, collision refusal, two-step reuse, temporal ambiguity error, no silent reassignment) without altering legacy slugs or external HTTP/MCP rename UX. Verified empty-store init, representative 23-table v1 fixture two-pass upgrade with identical row counts, untouched legacy schemas/IDs/slugs/unknowns, `PRAGMA foreign_key_check == []`, failed/interrupted atomic rollback, checksum tamper detection, and full & partial rollback on copied fixtures with explicit rollback provenance. Verified by `tests/test_db.py` (`10/10` pass) and `tests/v2/test_rialu_001_g2_migrations_and_slugs.py` (`7/7` pass). |
| **G3 — Unified Entities, Independent State Axes, Provenance, CAS & Atomic Outbox** | **`PASS`** | Implemented all required identities (`programme`, `idea`, `investigation`, `contribution`, `project`, multiple `repositories`, independent `worktrees`, `workstream`, `brief_revision`, `job_proposal`, `run`, `attempt`, `session`, `machine`, `resource_allocation`, `result`, `decision`, `publication_record`, `deploy_link`). Verified 3 simultaneous runs of one project and 2 attempts of one brief revision with retry ancestry, agent-switch distinct sessions, separation of observations/provenance from owner prose, duplicate vs conflicting replay, late out-of-order events recorded without reopening terminal runs, terminal & event/correction DB trigger immutability, `OptimisticLockError` CAS, interrupted transaction rollback consistency, atomic outbox with secret-hygiene rejection, deterministic keyset pagination, and held job proposals never conferring authority (`CHECK (authority_conferred = 0)` + guard). Verified by `tests/v2/test_rialu_001_g3_records_and_outbox.py` (`5/5` pass). |
| **G4 — Independent Verdicts, Explicit Closure & Simulated `DEC-001` Seam** | **`PASS`** | Verified accepting a failed/negative experiment keeps `scientific_verdict='negative'` and leaves project open, missing report never becomes `positive`, and closing a project requires an explicit recorded closure decision. Implemented `DEC-001` W0 / storage half of W1 (`v2_decisions`, trigger-immutable `v2_decision_revisions`, `v2_decision_impacts`) with scoped typed key/value/unit, supersession edges, nullable `effective_from_utc` (unknown date stays SQL `NULL`), mandatory `recorded_at_utc`, CAS, replay idempotency/conflict, fail-closed `DEFAULT_INERT_AUTHORITY` (zero dependency on unfinished `RIALU-000-R2`), and zero production funding seed. Provided Mermaid ER/state diagrams and disposable fixture runbook in [`docs/v2/data-model.md`](../../../docs/v2/data-model.md). Verified by `tests/v2/test_rialu_001_g4_verdicts_and_dec001.py` (`4/4` pass). |

---

## 3. Exact Versioned Migration Checksums & Rollback Provenance

| Version | Deterministic SHA-256 Checksum | Rollback Scope |
| --- | --- | --- |
| `v1_baseline_029` | `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810` | Preserved intact; never dropped by v2 rollback |
| `v2_001_slug_history_and_aliases` | `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425` | Drops `v2_entity_aliases`, `project_slug_history` |
| `v2_002_unified_portfolio_and_execution` | `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3` | Drops all 18 `v2_*` portfolio/execution/result/publication/deploy-link tables in reverse FK order |
| `v2_003_events_corrections_outbox` | `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9` | Drops immutability triggers, `v2_outbox_events`, `v2_corrections`, `v2_events` |
| `v2_004_dec001_decision_seam` | `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636` | Drops immutability triggers, `v2_decision_impacts`, `v2_decision_revisions`, `v2_decisions` |
| `v2_005_legacy_v1_backfill` | `sha256:61c7049ee29f1e67c22f63e9675cbb6f635ec3019f1664e21b8b5627e86e1fc6` | Removes backfilled legacy-linked rows without touching any v1 table |

All rollback runs execute transactionally via `v2_records.migrations.rollback_v2_migrations()`, verify `PRAGMA foreign_key_check == []`, and append explicit `action='rollback'` provenance rows (version, checksum, UTC timestamp, actor, reason) to `schema_migration_log`.

---

## 4. Exclusive Path Compliance & Changed Files

Every modified or created path lies strictly within the `RIALU-001` exclusive ownership list:

- `db.py` *(additive `init_v1_db()` + versioned v2 runner call inside `init_db()`; all 29 legacy `MIGRATIONS` untouched)*
- `slugs.py` *(new unified ASCII slug helper and dated `project_slug_history` resolver)*
- `v2_records/__init__.py`
- `v2_records/authority.py`
- `v2_records/capability_inventory.py`
- `v2_records/decision_seam.py`
- `v2_records/ids.py`
- `v2_records/migrations.py`
- `v2_records/outbox.py`
- `v2_records/repository.py`
- `v2_records/schema.py`
- `v2_records/transitions.py`
- `docs/v2/data-model.md`
- `tests/test_db.py` *(additive tests only; all 7 existing tests preserved)*
- `tests/v2/test_rialu_001_g1_inventory.py`
- `tests/v2/test_rialu_001_g2_migrations_and_slugs.py`
- `tests/v2/test_rialu_001_g3_records_and_outbox.py`
- `tests/v2/test_rialu_001_g4_verdicts_and_dec001.py`
- `reports/v2/RIALU-001/report.md`
- `briefs/RIALU-001.md` *(status flipped `ready` -> `done` per PRD closing rule)*

**Prohibited / Overlapping Paths Touched:** `0` (`tools/v2_policy/*`, `docs/v2/contracts/*`, original `tests/v2/test_g*` and `test_policy_contract.py`, `main.py`, `routers/*`, `mcp_server.py`, `poller.py`, `agent/*`, `ws_hub.py`, `faire_hub.py`, `static/*`, other briefs, and sibling repositories are completely untouched).

---

## 5. Full Unfiltered Test Execution, Tool Versions & Coverage

### Tool & Dependency Versions
- **Git:** `2.43.0`
- **Python:** `3.12.3` · **SQLite:** `3.45.1`
- **Test stack:** `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `pytest-cov==7.1.0`
- **Core dependencies:** `fastapi==0.170.6`, `starlette==1.11.2`, `httpx==0.29.0`, `pydantic==2.14.4`, `foxxe-mcp==0.6.2`, `mcp==1.30.0`, `PyJWT==2.15.1`, `cryptography==51.0.1`, `jsonschema==4.26.0`, `APScheduler==3.11.4`, `websockets==17.4`, `psutil==7.2.2`

### Command & Result
```bash
RIALU_TEST=1 <disposable-venv>/bin/python -m pytest tests/ -q --tb=short \
  --cov=db --cov=slugs --cov=v2_records --cov-report=term-missing
```
- **Outcome:** **`501 passed, 0 failed, 0 skipped, 0 errors`** (`23.50s`, exit code `0`, `12` pre-existing non-blocking baseline warnings; `0` new warnings).
  - Unchanged baseline regression suite: **`477/477`** passed (including all `64/64` original `tests/v2/` policy tests).
  - New `RIALU-001` tests: **`24/24`** passed (`3` in `tests/test_db.py`, `5` G1, `7` G2, `5` G3, `4` G4).

### Statement Coverage (`db.py`, `slugs.py`, `v2_records/`)

| Module | Statements | Missed | Coverage |
| --- | ---: | ---: | ---: |
| `db.py` | 40 | 2 | **95%** |
| `slugs.py` | 172 | 22 | **87%** |
| `v2_records/__init__.py` | 10 | 0 | **100%** |
| `v2_records/authority.py` | 43 | 2 | **95%** |
| `v2_records/capability_inventory.py` | 35 | 0 | **100%** |
| `v2_records/decision_seam.py` | 138 | 17 | **88%** |
| `v2_records/ids.py` | 75 | 15 | **80%** |
| `v2_records/migrations.py` | 124 | 15 | **88%** |
| `v2_records/outbox.py` | 101 | 15 | **85%** |
| `v2_records/repository.py` | 323 | 32 | **90%** |
| `v2_records/schema.py` | 101 | 3 | **97%** |
| `v2_records/transitions.py` | 118 | 24 | **80%** |
| **TOTAL** | **1,280** | **147** | **89%** |

---

## 6. Public-Repository Hygiene, Limitations, Unresolved Items & Rollback

### 6.1 Public-Repository Disclosure Check
Automated regex hygiene scan across all changed/added files confirmed **`0` hits** for RFC1918/Tailscale IPs, personal emails, private keys, or live credentials; all fixtures use synthetic role names (`owner-sim`, `assistant-a`, `sim-host-1`, `sim.programme.budget.cap`).

### 6.2 Limitations & Unresolved Items
1. **Mandatory Post-`RIALU-000-R2` Parity Recheck:** `v2_records/authority.py` is intentionally inert and fail-closed with zero dependency on unfinished `RIALU-000-R2` internals. Contract parity with the owner-accepted `RIALU-000-R2` verifier must be reconciled before any privileged release.
2. **Offline Scope Only:** Live production database rows, deployed Cloudflare/Fly posture, live hardware telemetry, Faire Rust/Playwright builds, and external APIs remain explicitly `unverified` (no live migration or network side effects).
3. **Downstream Scope Deferred Cleanly:**
   - External HTTP/MCP slug rename UX and `routers/spend.py` history wiring remain deferred to `RIALU-003`/`004`.
   - `deploy_history` poller write path remains owned by `RIALU-COST-001`.
   - `DEC-001` deterministic as-of resolver, conflict/offline resolution, private approval workflow, and W4/W5 freeze tests remain `RIALU-007`; scoped read MCP/API remains `RIALU-004`; UI remains `RIALU-006`/`007`.

### 6.3 Git & SQLite Rollback
- **Git rollback:** `dev/v2.0-rialu-001` branches cleanly from `2135f11ca6516f7495f2c680c7817af7a6a90e5d` with zero merges to `main` or `dev/v2.0`; reverting is `git reset --hard 2135f11ca6516f7495f2c680c7817af7a6a90e5d` or deleting `dev/v2.0-rialu-001`.
- **Disposable SQLite rollback:** Execute `v2_records.migrations.rollback_v2_migrations(copy_path)` on a copied fixture as documented in [`docs/v2/data-model.md §4.3`](../../../docs/v2/data-model.md).

### 6.4 Owner Decisions Needed
1. Review and accept `RIALU-001` G1–G4 engineering deliverables on `dev/v2.0-rialu-001`.
2. Coordinate post-`RIALU-000-R2` acceptance parity verification prior to releasing downstream privileged work (`RIALU-008`, `RIALU-SEC-001`, `TIMIRE-SEC-001`).
