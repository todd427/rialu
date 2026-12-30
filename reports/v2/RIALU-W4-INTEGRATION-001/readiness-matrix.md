# RIALU-W4-INTEGRATION-001 — Proposed Non-Privileged Interface & Readiness Matrix (`RIALU-002` / `RIALU-005`)

**Status:** Proposal for owner review only — **`RIALU-002` and `RIALU-005` remain `not-started` and HELD.**  
**Prerequisites Before Canonical Non-Privileged Release:**
1. Owner accepts `RIALU-W4-INTEGRATION-001` (`PASS_ENGINEERING` provisional qualification).
2. `RIALU-001-R2` (Iris — temporal alias integrity & unambiguous resolution) completes, passes owner review, is reconciled into the corrected non-privileged candidate, and the full regression suite is re-run cleanly.
3. Explicit separate owner release decision authorising strictly scoped non-privileged `RIALU-002` and/or `RIALU-005` briefs against the reconciled canonical non-privileged SHA.

> **Hard Scope Boundary:** Neither `RIALU-002` nor `RIALU-005` may perform start, stop, restart, kill, dispatch, queue claim, terminal input, repo provisioning, live network calls, real authority verification, or autonomous side effects. Every privileged control and authority-parity seam remains strictly **HELD** until independently reviewed and accepted `RIALU-000-R3` and a separate interface/ownership release gate.

---

## 1. Non-Privileged Capability & Interface Readiness Matrix

| Track | Scope (Strictly Non-Privileged) | Ready Persistence / Contract Seams (from Accepted `001-R1`) | Explicitly Prohibited / Fail-Closed Operations | Remaining Holds & Prerequisites |
| --- | --- | --- | --- | --- |
| **`RIALU-002` — Ideas & Research Investigations** | Capture one-sentence ideas without project/repo/machine; open/update investigation notebooks; preserve disagreeing contributions with citations & provenance (`observation` vs `owner_prose` separation); synthetic local recall connectors (fixture/local DB only, never merge by name alone); record non-privileged owner-decision proposals/outcomes (`create`, `extend`, `investigate_further`, `defer`, `abandon`) and link to future project preparation without starting work; accessible keyboard/screen-reader UI components (`Ideas`, `Research`). | `v2_ideas`, `v2_investigations`, `v2_contributions`, `v2_decisions`, `v2_decision_revisions`, `v2_events`, `v2_outbox_events`; helpers in `v2_records/repository.py` (`create_idea`, `create_investigation`, `add_contribution`, `record_event`, `list_events`) and `v2_records/decision_seam.py` (`create_decision_register`, `append_decision_revision` with `state="proposal"` only). Explicit `init_db(include_v2=True)` in tests/dev only. | **Zero** project/repo/cloud provisioning (`github.py` create/adopt, `init-repo` untouched); **zero** job proposals auto-dispatched or runs started; **zero** live Mnemos/Git/network calls during engineering (synthetic connectors only); **zero** privileged `approved`/`revoked` DEC-001 mutations (`DEFAULT_INERT_AUTHORITY` fails closed); **zero** external alias/rename wiring. | **Held until:** (a) `001-R2` accepted & reconciled + full suite rerun; (b) explicit owner release of scoped `RIALU-002`. External slug/alias lookup wiring remains held until `001-R2`. Live Mnemos/Git connectors remain held for later assigned integration. |
| **`RIALU-005` — Machines, Coding Agents & Concurrent Runs (Read-Only / Dry-Run Observation Only)** | Versioned adapter registry contract (AGY, Codex, Claude Code, MiniMax MCode + example 5th adapter) declaring capabilities, degrading unknown versions to labelled observation/unsupported; read-only observation ingestion for managed & view-only processes (distinct liveness/activity/progress/completion; never ingest raw terminal output/prompts by default); synthetic Teas-compatible telemetry fixtures (CPU/RAM/VRAM/thermal/throttle/coverage/unknown vs idle); handover checkpoints & inert held proposals only; **P04a dry-run abandoned-process/container detection** (read-only fixture/local snapshot inputs, repeated-signal grace period, scoped local redaction, acknowledgement/exception records, zero intervention). | `v2_machines`, `v2_sessions`, `v2_runs`, `v2_run_attempts`, `v2_resource_allocations`, `v2_job_proposals` (`state='held'`, `authority_conferred=0` DB CHECK), `v2_events`, `v2_outbox_events`; helpers in `v2_records/repository.py` (`register_machine`, `create_session`, `create_run`, `create_attempt`, `create_resource_allocation`, `create_job_proposal`, `assert_proposal_cannot_authorise_execution`, `record_event`). | **Zero** `start`, `stop`, `restart`, `kill`, `throttle`, `send_keys`, `attach`/`input`, `dispatch`, or `claim` execution; **zero** hosted access to Docker/Podman sockets or worker PTYs; **zero** automatic run-status changes or interventions from P04a findings; **zero** direct real authority or `tools/v2_policy` runtime wiring; **zero** live host/SSH/agent/Teas network calls in engineering; **zero** external alias/rename wiring. | **Held until:** (a) `001-R2` accepted & reconciled + full suite rerun; (b) explicit owner release of scoped read-only `RIALU-005`. **Privileged controls** (`attach`/`input`/`launch`/`resume`/`stop` execution, Timire claim/dispatch, live agent control, `RIALU-008` parity) remain strictly **HELD** until independently reviewed & accepted `RIALU-000-R3` and a separate authority/interface gate. |

---

## 2. Verified Source of Read-Only / Non-Privileged Status

Every non-privileged boundary is empirically verified in the corrected candidate (`tests/w3_integration/` and `tests/w4_integration/`):

| Guarantee | Authoritative Enforcement Mechanism | Verified Location & Test Proof |
| --- | --- | --- |
| **Default startup v1-only (23 tables)** | `db.init_db(*, include_v2: bool = False)` with strict `isinstance(include_v2, bool)` guard; zero env flags or implicit hooks activate v2 | `db.py`, `v2_records/migrations.py`; `tests/v2/test_rialu_001_r1_opt_in_migrations.py` (`9/9`), `test_w3_int_01`, `test_w4_int_01`, `test_probe_red_001` (now GREEN) |
| **Zero newly loaded HTTP/WS/MCP routes confer v2 approval or dispatch** | Exact 87 inherited OpenAPI paths, 5 inherited WebSocket paths, and 7 inherited MCP tools; zero routes containing `/v2/`, `timire`, `grant`, `authorise`, `dispatch`, `claim`, or `publish`; zero AST imports of `tools.v2_policy` or `v2_records` in `main.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, or `routers/*.py` | `test_w4_int_02_no_loaded_route_or_mcp_tool_confers_v2_approval_or_dispatch` |
| **Inert authority seam fails closed** | `DEFAULT_INERT_AUTHORITY.privileged_authority_active is False`; `verify()` raises `SimulatedAuthorityDeniedError` on every `approved`/`revoked` DEC-001 mutation; zero imports of `tools.v2_policy` inside `v2_records/` or `slugs.py` | `v2_records/authority.py`, `v2_records/decision_seam.py`; `test_w3_int_02`, `test_w4_int_03` |
| **Held job proposals cannot confer execution authority** | SQLite `CHECK (authority_conferred = 0)` on `v2_job_proposals` + `assert_proposal_cannot_authorise_execution()` raising `HeldJobAuthorityError` + R2 evaluator denying with `MISSING_GRANT` | `v2_records/schema.py`, `v2_records/repository.py`; `test_w3_int_03`, `test_w4_int_04` |
| **Owner prose protected from assistant overwrite** | `add_contribution()` raises `RepositoryError` if `author_kind != "owner"` attempts to write `owner_prose` | `v2_records/repository.py:385`; `test_w4_int_03` |
| **Inherited v1 control surfaces explicitly isolated** | `v2_records.capability_inventory.ALL_CAPABILITIES` marks `machines` (5 control routes), `sentinel` (2 settings routes), `main.py` WS/terminal/pane routes, `agent_actions`, `terminal_sessions`, worker agent PTY/action handlers, Faire desktop commands, and Timire MCP tools as `disposition == "isolate"` (outside candidate release) | `v2_records/capability_inventory.py`; `test_w3_int_06`, `test_w4_int_02` |

---

## 3. Proposed Disjoint Path Ownership Matrix (Zero Overlap Between Concurrent Tracks)

When the owner separately authorises non-privileged `RIALU-002` and `RIALU-005` after `001-R2` acceptance/reconciliation, enforcing the following path ownership guarantees **zero merge conflicts** between `002`, `005`, `000-R3`, `001-R2`, and `COST-001`:

| Track | Proposed Exclusive Write Paths | Strictly Forbidden Paths (Owned Elsewhere / Held) |
| --- | --- | --- |
| **`RIALU-002` (Non-Privileged)** | `v2_ideas/` (new package: services, synthetic recall connectors, notebooks, decision-proposal workflow), `routers/v2_ideas.py` *(only if explicitly opted-in/mounted by owner brief, default inert)*, `tests/v2/test_rialu_002_*.py`, `reports/v2/RIALU-002/`, `briefs/RIALU-002.md` | `db.py` default, `slugs.py`, `v2_records/ids.py`, `v2_records/migrations.py`, `v2_records/authority.py`, `tools/v2_policy/*`, `routers/machines.py`, `routers/sentinel.py`, `routers/github.py`, `agent/*`, `poller.py`, `v2_observations/*`, `main.py` privileged routes |
| **`RIALU-005` (Non-Privileged Read-Only / Dry-Run)** | `v2_observations/` (new package: adapter registry contract + 5 synthetic adapters, read-only telemetry/Teas fixture ingestion, handover checkpoint builder, P04a dry-run abandoned-workload detector & local redactor), `routers/v2_observations.py` *(read-only/dry-run only if mounted by owner brief)*, `tests/v2/test_rialu_005_*.py`, `reports/v2/RIALU-005/`, `briefs/RIALU-005.md` | `db.py` default, `slugs.py`, `v2_records/ids.py`, `v2_records/migrations.py`, `v2_records/authority.py`, `tools/v2_policy/*`, `routers/machines.py` control endpoints, `routers/sentinel.py`, `ws_hub.py`, `agent/rialu-agent.py` execution handlers, `poller.py`, `v2_ideas/*`, `v2_records/schema.py` existing migration checksums |
| **Shared `v2_records/` Rule** | Neither `002` nor `005` modifies existing `v2_001..v2_005` migration SQL/checksums or `v2_records/ids.py` / `slugs.py`. Any future additive schema table needed by `002` or `005` must be a separately versioned additive migration coordinated explicitly at registration time (not ad-hoc concurrent edits to `v2_records/schema.py`). | — |

---

## 4. Explicit Hold Ledger (Not Released Here)

| Item | Status | Governing Gate |
| --- | --- | --- |
| **`RIALU-002` & `RIALU-005` Execution** | **HELD (`not-started`)** | Accept `RIALU-001-R2`, reconcile into corrected non-privileged candidate, rerun full suite, then explicit owner release |
| **External Rename / Alias Wiring (`RIALU-003` / `RIALU-004`)** | **HELD** | `RIALU-001-R2` accepted & reconciled (`v2_records/ids.py` + `slugs.py` temporal precision & ambiguity resolution) |
| **Authority Acceptance & `001` <-> Authority Semantic Parity** | **HELD** | `RIALU-000-R3` (`2.3.0`) completed + fresh independent non-author review + owner acceptance + formal parity gate |
| **`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, Privileged Controls** | **HELD** | Independently accepted `RIALU-000-R3` + separate interface/ownership release |
| **`RIALU-COST-001` G1–G6 (11 Billing/Deployment Defects)** | **HELD** | Accepted corrected persistence baseline + `005`/`006`/private authority prerequisites |
| **Production Migration, Live Startup, Commercial Release** | **HELD** | `RIALU-009` / `RIALU-010` + explicit owner production authorisation |
