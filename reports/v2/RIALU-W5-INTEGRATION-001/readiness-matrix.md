# RIALU-W5-INTEGRATION-001 — Updated Non-Privileged Readiness & Path-Ownership Matrix (`RIALU-002` / `RIALU-005`)

**Derived From:** [reports/v2/RIALU-W4-INTEGRATION-001/readiness-matrix.md](../RIALU-W4-INTEGRATION-001/readiness-matrix.md)  
**Qualified Candidate Commit:** `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` (`tree 206978abfeb9779adbfe43b459611369b1b4532a`, branch `integration/rialu-w5-integration-001`)  
**Status:** Proposal for owner review only — **`RIALU-002` and `RIALU-005` remain `not-started` and HELD until owner acceptance of this canonical non-privileged candidate and explicit separate owner release.**

> **Hard Scope Boundary:** Neither `RIALU-002` nor `RIALU-005` may perform start, stop, restart, kill, throttle, dispatch, queue claim, terminal input, raw terminal capture, repo/cloud provisioning, live network calls, real authority verification, or autonomous interventions. No HTTP/WS/MCP router mount is permitted unless later explicit owner scope authorises it. Authority parity (`RIALU-000-R3`, `GATE-008-PARITY-0`, `TIMIRE-SEC-001` G1, `RIALU-SEC-001`, `RIALU-008`) is independent and remains strictly **HELD**.

---

## 1. Updated Non-Privileged Capability & Readiness Matrix

With accepted `RIALU-001-R1` (explicit opt-in migrations) and `RIALU-001-R2` (canonical UTC temporal alias integrity) both reconciled and qualified at `8b9fc59c`, the persistence foundation required for strictly non-privileged `RIALU-002` and read-only `RIALU-005` is verified offline:

| Track | Strictly Non-Privileged Scope | Ready Persistence Seams (Candidate `8b9fc59c`) | Explicitly Prohibited / Fail-Closed Operations | Remaining Prerequisites & Holds |
| --- | --- | --- | --- | --- |
| **`RIALU-002` — Ideas, Investigations & Decision Proposals** | Capture one-sentence ideas without project/repo/machine; create and update investigation notebooks; preserve disagreeing contributions with citations & provenance (`observation` vs `owner_prose` strictly enforced); synthetic local recall connectors (fixture/local disposable SQLite only, never merge by name alone); record non-privileged owner-decision proposals (`state="proposal"` only: `create`, `extend`, `investigate_further`, `defer`, `abandon`) and link to future project preparation without starting work. | `v2_ideas`, `v2_investigations`, `v2_contributions`, `v2_decisions`, `v2_decision_revisions`, `v2_events`, `v2_outbox_events`; read/write helpers in `v2_records/repository.py` (`create_idea`, `create_investigation`, `add_contribution`, `record_event`, `list_events`) and `v2_records/decision_seam.py` (`create_decision_register`, `append_decision_revision` with `state="proposal"`). Explicit disposable `init_db(include_v2=True)` in tests/dev only. | **Zero** project/repo/cloud provisioning (`routers/github.py`, `init-repo` untouched); **zero** job dispatch or run launch; **zero** live Mnemos/Git/network/web/RPC calls (synthetic recall only); **zero** privileged `approved`/`revoked` DEC-001 mutations (`DEFAULT_INERT_AUTHORITY` fails closed); **zero** slug rename or external alias route wiring; **zero** router mounts unless later explicit owner scope. | **Held until:** (a) Owner accepts `RIALU-W5-INTEGRATION-001` (`8b9fc59c`) as canonical non-privileged baseline; (b) explicit separate owner release of scoped `RIALU-002`. Does **NOT** depend on `RIALU-000-R3` authority acceptance. |
| **`RIALU-005` — Read-Only Adapters, Telemetry, Checkpoints & P04a Dry-Run Detection** | Versioned read-only adapter registry contract (AGY, Codex, Claude Code, MiniMax MCode + 5th adapter example) declaring capabilities and degrading unknown versions to labelled observation/unsupported; read-only telemetry & synthetic Teas-compatible fixtures (explicit **`unknown` vs `idle`** distinction, CPU/RAM/VRAM/thermal/throttle/coverage); handover checkpoints & inert held proposals (`authority_conferred=0`); **P04a dry-run abandoned-process/container detection** (read-only fixture/local snapshot inputs, repeated-signal grace period, scoped local redaction, acknowledgement/exception records, **zero automatic intervention**, **zero raw terminal capture**). | `v2_machines`, `v2_sessions`, `v2_runs`, `v2_run_attempts`, `v2_resource_allocations`, `v2_job_proposals` (`state='held'`, SQLite `CHECK (authority_conferred = 0)`), `v2_events`, `v2_outbox_events`; helpers in `v2_records/repository.py` (`register_machine`, `create_session`, `create_run`, `create_attempt`, `create_resource_allocation`, `create_job_proposal`, `assert_proposal_cannot_authorise_execution`, `record_event`). | **Zero** automatic intervention or run-status mutation from P04a findings; **zero** raw terminal output/prompt capture; **zero** `start`, `stop`, `restart`, `kill`, `throttle`, `send_keys`, `attach`/`input`, `dispatch`, or `claim` execution; **zero** Docker/Podman socket, PTY, SSH, or live host/Teas calls; **zero** `tools/v2_policy` runtime wiring; **zero** router mounts unless later explicit owner scope. | **Held until:** (a) Owner accepts `RIALU-W5-INTEGRATION-001` (`8b9fc59c`) as canonical non-privileged baseline; (b) explicit separate owner release of scoped read-only `RIALU-005`. Does **NOT** depend on `RIALU-000-R3` authority acceptance. All privileged runtime controls remain **HELD** until accepted `R3` + parity gate. |

---

## 2. Disjoint Path-Ownership Matrix (Zero Overlap Across Parallel Tracks)

Enforcing strict directory isolation ensures zero merge conflicts between `RIALU-002`, `RIALU-005`, `RIALU-000-R3`/`R3-REVIEW`, and future `RIALU-003`/`004`/`009`/`COST-001` tracks:

| Track | Exclusive Writable Paths (When Explicitly Released) | Strictly Forbidden Paths (Shared / Protected / Held) |
| --- | --- | --- |
| **`RIALU-002` (Non-Privileged)** | `v2_ideas/` (new package: services, notebooks, contribution provenance, synthetic recall connectors, non-privileged decision-proposal workflow), `tests/v2/test_rialu_002_*.py`, `reports/v2/RIALU-002/`, `briefs/RIALU-002.md` *(no router mount unless explicitly added to future owner brief)* | `v2_observations/*`, `v2_records/*` (all shared persistence, migrations, schema/checksums, alias helpers, authority seam), `db.py`, `main.py`, `slugs.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*`, `tools/v2_policy/*`, `docs/v2/contracts/*`, `agent/*`, `cli/*`, `static/*` |
| **`RIALU-005` (Read-Only / Dry-Run)** | `v2_observations/` (new package: versioned read-only adapter registry, synthetic Teas telemetry ingestion distinguishing `unknown` vs `idle`, handover checkpoint builder, P04a dry-run abandoned-workload detector & local redactor), `tests/v2/test_rialu_005_*.py`, `reports/v2/RIALU-005/`, `briefs/RIALU-005.md` *(no router mount unless explicitly added to future owner brief)* | `v2_ideas/*`, `v2_records/*` (all shared persistence, migrations, schema/checksums, alias helpers, authority seam), `db.py`, `main.py`, `slugs.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*`, `tools/v2_policy/*`, `docs/v2/contracts/*`, `agent/*`, `cli/*`, `static/*` |
| **Shared Persistence & Future Additive Migrations Rule** | Shared persistence (`v2_records/*`), startup (`db.py`, `main.py`), migrations & all 6 pinned checksums (`v2_records/schema.py`, `v2_records/migrations.py`), alias helpers (`slugs.py`, `v2_records/ids.py`), authority (`v2_records/authority.py`, `tools/v2_policy/*`), and all existing routes (`routers/*`) are **strictly forbidden** to both `002` and `005`. Any future additive schema migration needed by `002` or `005` MUST be explicitly coordinated as a separately registered, versioned additive migration (never concurrent edits to `v2_records/schema.py` or existing `v2_001..v2_005` checksums). | — |

---

## 3. Verified Non-Privileged Guardrails at `8b9fc59c`

| Guarantee | Authoritative Enforcement & Verification Proof |
| --- | --- |
| **Default startup v1-only (23 tables)** | `db.init_db(*, include_v2: bool = False)` strict bool guard; `tests/v2/test_rialu_001_r1_opt_in_migrations.py` (`9/9`), `test_w3_int_01`, `test_w4_int_01`, `test_w5_int_01`, `test_probe_red_001` (GREEN) |
| **All 6 migration checksums intact** | Exact SHA-256 verification for `v1_baseline_029` and `v2_001..v2_005` in `test_w5_int_01` and `test_r2_preserves_001_r1_opt_in_default_and_all_six_pinned_checksums` |
| **Canonical UTC temporal alias integrity** | `16/16` `RIALU-001-R2` tests + reconciled `test_w4_int_05` + `test_w5_int_02` (expired/future non-resolution, half-open `[from, to)`, ms/us/tz boundaries, mixed-format read adapter, ambiguity/corruption fail-closed, 4-thread concurrency) |
| **Zero new HTTP/WS/MCP routes & zero runtime policy imports** | Exact `87` HTTP, `5` WS, `7` MCP tools; static AST audit across `main.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*.py`, `slugs.py`, `v2_records/*.py` (`test_w4_int_02`, `test_w5_int_04`) |
| **Inert DEC-001 & DB held-proposal constraint** | `DEFAULT_INERT_AUTHORITY` raises `SimulatedAuthorityDeniedError` for both `approved` and `revoked`; SQLite `CHECK (authority_conferred = 0)` raises `sqlite3.IntegrityError` + `HeldJobAuthorityError` (`test_w3_int_02`, `test_w3_int_03`, `test_w4_int_03`, `test_w4_int_04`, `test_w5_int_04`) |
| **Legacy control surfaces isolated, not retired** | `v2_records/capability_inventory.py` marks `machines`, `sentinel`, `main.py` WS/terminal/pane, `agent_actions`, `terminal_sessions`, agent PTY/action handlers, Faire desktop commands, and Timire MCP tools as `disposition == "isolate"` (`0` retired; `test_w3_int_06`, `test_w4_int_02`, `test_w5_int_04`) |

---

## 4. Explicit Hold Ledger (All Existing Holds Preserved)

| Held Track / Gate | Status | Blocking Prerequisite |
| --- | --- | --- |
| **`RIALU-002` & `RIALU-005` Execution** | **HELD (`not-started`)** | Owner acceptance of `RIALU-W5-INTEGRATION-001` (`8b9fc59c`) + explicit separate owner release brief |
| **External Rename / Alias Wiring (`RIALU-003` / `RIALU-004`) & Live Migration (`RIALU-009`)** | **HELD** | Fix `DEF-W5-BACKFILL-01` (`v2_records/schema.py::sync_legacy_backfill` skipping projects with existing `v2_entity_aliases` `legacy_slug` history, tracked by `tests/w5_integration/known_defect_probes_red.py`) + explicit owner release |
| **Authority Acceptance (`RIALU-000-R3`) & `001` <-> Authority Semantic Parity** | **HELD** | Independent Iris review (`RIALU-000-R3-REVIEW`) + owner acceptance + formal parity gate (`20` frozen R2 review reds & `2` W3 authority probes preserved) |
| **`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, Privileged Runtime Controls** | **HELD** | Independently accepted `RIALU-000-R3` + separate authority/interface ownership release |
| **`RIALU-COST-001` G1–G6 (11 Billing/Deployment Defects)** | **HELD** | Accepted canonical persistence baseline + `005`/`006`/private authority prerequisites (`11` COST reds preserved) |
| **Production Migration, Live Startup, Main Merge, Commercial Release** | **HELD** | `RIALU-009` / `RIALU-010` + explicit owner production authorisation |
