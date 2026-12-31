# RIALU-005 — Bounded Wave 7 Engineering Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-005.md](../../../briefs/RIALU-005.md) (`Status: done` — bounded Wave 7 scope)  
**Controlling Release:** [docs/v2/owner-disposition-wave6-2026-12-30.md](../../../docs/v2/owner-disposition-wave6-2026-12-30.md) & [docs/v2/wave7-execution.md](../../../docs/v2/wave7-execution.md)  
**Execution Branch:** `dev/v2.0-rialu-005`  
**Isolated Worktree:** `/home/Projects/rialu-wt-005` (CPU-only Linux x86_64, 24 cores, 52 GiB available RAM, 2.6 TB free disk)  
**Wave 7 Registration Commit:** `f9ae3b0e5886b5cd0ce932c71935fa30af8c76cc` (`origin/dev/v2.0-wave7-spec`)  
**Merged Non-Privileged Baseline (W5 Report Tip):** `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` (`origin/integration/rialu-w5-integration-001`; tested `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff`, tree `206978abfeb9779adbfe43b459611369b1b4532a`)  
**Clean Merge Commit (G0):** `4c965f6910cd5b1d6ca18b287417370d9b74b0c7` (`tree a4f9b5022a3f46a6730555fe691ac6f7bb7c07df`)  
**Exact Tested Implementation Commit (G1–G7):** `edbae6d626da89314c06bfd4a48fa6b26389cb60` (`tree a6e2da74716751f83c2f6b298553b7a6da448bb4`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(bounded Wave 7 read-only / dry-run / fixture scope ONLY — broader live/installed-client/shared-UI obligations explicitly deferred)*  
**Owner Review:** **`PENDING`**

> **BOUNDED WAVE 7 SCOPE NOTICE:** This implementation delivers the complete read-only observation package under `v2_observations/`, `16` new synthetic acceptance & boundary tests under `tests/v2/test_rialu_005_*.py`, and a standalone read-only local demonstration. It achieves **`618/618`** clean unfiltered regression (`602` reproduced W5 baseline + `16` new RIALU-005 tests; `12` pre-existing baseline warnings, `0` new warnings), retains all `6` pinned migration checksums, default `23`-table v1-only startup (`51` explicit opt-in), exact `87` HTTP / `5` WS / `7` MCP inherited paths, inert DEC-001, SQLite `CHECK (authority_conferred = 0)` held proposals, and zero runtime `tools.v2_policy` imports. All live host probes, installed-client qualification, runtime sockets, SSH/PTY/terminal capture, agent control, automatic interventions, HTTP/WS/MCP route mounting, and shared UI / manual WCAG 2.2 AAA qualification remain explicitly **DEFERRED** and **NOT CLAIMED**.

---

## 1. Gate-by-Gate Verdicts (G0–G8)

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Preflight & Baseline Reproduction** | **`PASS`** | Fetched `origin`, verified exact registration SHA `f9ae3b0e`, verified W5 tested SHA `8b9fc59c` (`tree 206978ab`), confirmed report-only delta `8b9fc59c..8a93f5e0` (`briefs/RIALU-W5-INTEGRATION-001.md` + `reports/v2/RIALU-W5-INTEGRATION-001/*`), created isolated CPU-only worktree `/home/Projects/rialu-wt-005` on `dev/v2.0-rialu-005`, merged `--no-ff` `8a93f5e0` (`4c965f69`, `0` conflicts), confirmed zero `R3`/`R3-REVIEW` ancestry, verified all sibling worktrees clean, verified host headroom (`24` cores, `52 GiB` avail RAM, `2.6 TB` free disk), and reproduced **`602 passed, 0 failed, 12 warnings`** (`22.20s`) with `RIALU_TEST=1 TZ=UTC` + all 4 frozen expected-RED probe suites. Count hypothesis frozen: `602 + 16 = 618`. |
| **G1 — Versioned Adapter Registry (4 + 5th)** | **`PASS`** | Implemented `v2_observations/contracts.py` and `v2_observations/adapters.py`: distinct versioned fixture adapters for Google Antigravity (`agy`), OpenAI Codex (`codex`), Anthropic Claude Code (`claude_code`), MiniMax MCode (`mcode`), plus dynamically registered `ExampleFifthAdapter` (`synth_lab_agent`) and a verified 6th custom adapter test with zero core edits. Explicitly separates `qualification_scope="fixture_validated"` (`installed_client_qualified=False`) from installed-client qualification. Unknown/missing versions degrade to `unknown_degraded` (labelled observation-only); explicitly unsupported versions refuse parsing (`coverage_status="unavailable"`). All control capabilities (`attach`, `input`, `launch`, `resume`, `stop`) remain `held_proposal_only` or `unsupported`; direct execution raises `ControlExecutionHeldError`; proposals persist as inert `v2_job_proposals` (`state='held'`, `authority_conferred=0` enforced by SQLite `CHECK`). Boundary redaction strips raw terminal output, prompts, transcripts, env, cmdline, and canary secrets (`7/7` tests in `test_rialu_005_g1_adapters.py`). |
| **G2 — Concurrent Runs, Sessions & Identities** | **`PASS`** | Implemented `v2_observations/lineage.py`: verified 3 concurrent runs on `synth-host-alpha` for one project, 1 run on `synth-host-beta`, detached worker, external view-only session, PID reuse (new `process_start_time_utc` yields new `process_generation`), host reboot (`host_boot_id` change marks prior boot processes exited), unique terminal names even on raw-name collision, and laptop reconnect (`synth-laptop-gamma` stale -> fresh with `reconnect_count=1`). Enforces that slug/cwd/PID alone or ambiguous candidates never confer verified ownership (`confidence="unknown"` / `"ambiguous"`). |
| **G3 — Heartbeat Resilience & Freshness** | **`PASS`** | Verified exact replay deduplication (`deduplicated=True`), conflicting replay rejection (`IdempotencyConflictError`), dropped heartbeats transitioning to `stale` while preserving `last_known_activity_state` and `last_observed_at_utc`, degraded/denied coverage preserving last state as `unknown` without false exit, explicit empty session list (`sessions=[]`, `coverage_status="complete"`) clearing active sessions to `exited` without fabricating execution `finished` or scientific `positive`, and out-of-order delayed heartbeats unable to reopen exited work. |
| **G4 — Handover Checkpoints & Explicit Retries** | **`PASS`** | Verified AGY interruption -> redacted handover checkpoint (`outstanding_gates`, `permitted_changes`, `preserved_evidence_refs`, canary scrubbing) -> Codex continuation retaining strictly 1 `brief_revision_uid`, 1 `run_uid`, 1 `attempt_uid`, and 2 distinct `v2_sessions` records. Verified explicit retry creates a new distinct `attempt_uid` (`attempt_number=2`, `parent_attempt_uid=att_1`) paired with an inert held `v2_job_proposals` (`authority_conferred=0`). Verified `model_turn_ended=True` keeps `scientific_verdict="pending"` and rejects automatic promotion to `"positive"` (`3/3` tests in `test_rialu_005_g2_g4_lineage_and_handover.py`). |
| **G5 — P04a Dry-Run Detection (Two-Host Grace & Grouping)** | **`PASS`** | Implemented `v2_observations/p04a.py`: pure deterministic snapshot evaluation over synthetic hosts. Verified 0 findings before configurable `grace_period_seconds` and **exact 2 findings** after grace (Docker one-shot browser container past deadline + sustained interval CPU; standalone worker with confirmed departed launcher + verified stalled checkpoints). Verified Docker & Podman runtimes, nested child process grouping (`grouped_member_count=2`), distinct host workload preservation, replay deduplication, PID reuse & container restart generating new opaque `instance_ref`s, and non-qualification of single signals or unavailable progress. |
| **G6 — P04a Exemptions, Outages, Scoped Reports & History** | **`PASS`** | Verified progressing multi-day experiment, registered Podman service, intentional detachment, and expected wait all stay clear. Verified denied source access and full host offline preserve open findings as `unconfirmed` (zero silent resolution on data loss) with per-source coverage and last successful observation timestamps. Verified reconnect re-confirms without duplicate notifications (`notification_count=1`), time-limited exception expires & reassesses, verified exit/recovery resolves cleanly retaining history in `v2_events`, canary secrets never leak into reports/`v2_events`/`v2_outbox_events`, scoped queries filter **both details and counts** by project & machine permissions, and zero mutations occur on `v2_runs` (`2/2` tests in `test_rialu_005_g5_g6_p04a_dry_run.py`). |
| **G7 — P06a Teas Telemetry & Standalone Demo** | **`PASS`** | Implemented `v2_observations/telemetry.py`, `v2_observations/fixtures.py`, and `v2_observations/demo.py`: verified versioned Teas-compatible fixtures (`teas_schema_version="1.0"`), boot/device identity, per-class CPU cores, RAM/scratch, per-GPU VRAM/capability/temp/power/limits, interval throttle deltas, counter resets (decrease & reboot -> `throttle_delta=None`, never negative), missing sensors & non-finite `NaN`/`Inf` sanitized to `unknown` (never `0`/`idle`), stale telemetry marked `unknown`, manual workloads vs outstanding `v2_resource_allocations` reservations, `idle_reserved` GPUs preserved, and zero inferred release from P04a findings. Delivered standalone read-only accessible local HTML demo (`python -m v2_observations.demo`) with zero route mounting (`4/4` tests in `test_rialu_005_g7_telemetry_and_demo.py`). |
| **G8 — Final Qualification, Hygiene & Handoff** | **`PASS`** | Full unfiltered suite at `edbae6d6`: **`618 passed, 0 failed, 0 skipped, 0 errors`** (`22.09s`, `12` baseline warnings, `0` new warnings). All 4 separately invoked frozen probe suites unchanged. Stdlib-only `python3 -I` imports passed across 3 orders. Static AST audit verified zero forbidden imports in `v2_observations/`. Exclusive path diff verified, `0` public-repo hygiene hits, report-only commit published above `edbae6d6`, branch `dev/v2.0-rialu-005` pushed & verified against `origin`, stopped for owner review. |

---

## 2. Environment, Tool Versions & Test Results

### 2.1 Environment & Dependencies
- **OS / Hardware:** `Linux 7.0.0-43-generic x86_64`, CPU-only (`24` cores, `52 GiB` available RAM, `2.6 TB` free disk)
- **Git:** `2.43.0`
- **Python & SQLite:** `Python 3.12.3`, `SQLite 3.45.1`
- **Offline Test Environment:** `/tmp/venv-rialu-w4-integration-001/bin/python` (`pytest 9.2.0`, `pytest-asyncio 1.5.0`, `fastapi 0.170.7`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`, `mcp 1.30.0`, `jsonschema 4.26.0`, `APScheduler 3.11.4`, `cryptography 51.0.1`, `PyJWT 2.15.1`), `RIALU_TEST=1`, `TZ=UTC`, disposable SQLite DB per test.

### 2.2 Test Execution Summary (`RIALU_TEST=1 TZ=UTC`)

| Suite | Command | Result | Notes |
| --- | --- | --- | --- |
| **G0 Baseline Reproduction (`4c965f69`)** | `$PY -m pytest -q --tb=short` | **`602 passed, 0 failed`** (`22.20s`, `12` warnings) | Exact match to accepted W5 baseline |
| **RIALU-005 New Suite (`edbae6d6`)** | `$PY -m pytest -v --tb=short tests/v2/test_rialu_005_*.py` | **`16 passed, 0 failed`** (`0.59s`) | `7` G1 + `3` G2–G4 + `2` G5–G6 + `4` G7/G8 tests |
| **Final Full Unfiltered Suite (`edbae6d6`)** | `$PY -m pytest -q --tb=short` | **`618 passed, 0 failed, 0 skipped, 0 errors`** (`22.09s`, `12` baseline warnings, `0` new) | Exact match to frozen hypothesis (`602 + 16 = 618`) |
| **Stdlib-Only Imports (3 Orders)** | `/usr/bin/python3 -I` importing `v2_observations`, `v2_records`, `slugs` | **`PASS`** | Zero third-party runtime dependencies |
| **Standalone CLI Demo Build** | `RIALU_TEST=1 TZ=UTC $PY -m v2_observations.demo --output /tmp/rialu_005_demo_verify.html` | **`PASS`** (`120 KiB` self-contained HTML, `0` warnings) | Verified cleanly on disposable SQLite |
| **W3 Known-Defect Probes (Frozen RED)** | `$PY -m pytest -q --tb=no tests/w3_integration/known_defect_probes_red.py` | **`1 passed, 2 failed`** (`0.17s`) | Unchanged; 2 genuine R2 authority reds |
| **Independent R2 Review Suite (Frozen RED)** | `$PY -m pytest -q --tb=no tests/r2_review/red_findings_r2_review.py` | **`20 failed, 0 passed`** (`0.05s`) | Unchanged; genuine security invariants |
| **COST-001-PREP Invariants (Frozen RED)** | `$PY -m pytest -q --tb=no tests/cost_prep/desired_invariants_red.py` | **`11 failed, 0 passed`** (`0.54s`) | Unchanged; genuine billing/deploy invariants |
| **W5 Backfill Probe (Frozen RED)** | `$PY -m pytest -q --tb=no tests/w5_integration/known_defect_probes_red.py` | **`1 failed, 0 passed`** (`0.06s`) | Unchanged; `DEF-W5-BACKFILL-01` preserved |

---

## 3. Persistence Seam Audit & Optional Future Additive Migration Proposal

- **Current Wave 7 Persistence (Zero Schema Mutations):**
  - All `6` pinned migration checksums (`v1_baseline_029`, `v2_001..v2_005`), default `23`-table v1 startup, and explicit opt-in `51`-table schema remain **100% untouched**.
  - `v2_observations/` persists runs, attempts, sessions, machines, reservations, inert held control proposals (`v2_job_proposals` with `CHECK (authority_conferred = 0)`), handover checkpoints (`handover.checkpoint_created`, `handover.session_continued`), observation heartbeats (`observation.heartbeat`), and P04a finding lifecycle events (`p04a.finding.opened`, `p04a.finding.evidence_updated`, `p04a.finding.acknowledged`, `p04a.finding.exception_recorded`, `p04a.finding.exception_expired`, `p04a.finding.unconfirmed`, `p04a.finding.resolved`) strictly through existing `v2_records` repository and append-only `v2_events` / `v2_outbox_events` seams.
- **Proposed Future Coordinated Additive Migration (Deferred / Advisory Only):**
  - If downstream `RIALU-006` / `RIALU-008` / `RIALU-009` require indexed relational projection tables for high-volume P04a finding queries, exception expiry sweeps, handover lookups, or Teas time-series retention beyond event-log replay from `v2_events`, a separately registered coordinated migration `v2_006_observations_projections` is recommended containing strictly additive tables:
    1. `v2_p04a_findings` (keyed by `finding_uid`, unique active constraint on `instance_ref`)
    2. `v2_p04a_actor_actions` (immutable acknowledgements & time-limited exceptions with `actor_id`, `reason`, `expires_at_utc`)
    3. `v2_handover_checkpoints` (indexed by `run_uid`, `brief_revision_uid`, `created_at_utc`)
    4. `v2_teas_telemetry_samples` (indexed by `machine_uid`, `host_boot_id`, `observed_at_utc`)
  - Per Wave 7 rules, no shared schema edits were made in `RIALU-005`.

---

## 4. Exclusive Path Diff, Public Hygiene & Deferred Obligations

### 4.1 Exact Changed Paths (`4c965f69..HEAD`)
- **Tested Implementation Commit (`4c965f69..edbae6d6` — 12 new files):**
  - `v2_observations/__init__.py`
  - `v2_observations/contracts.py`
  - `v2_observations/adapters.py`
  - `v2_observations/lineage.py`
  - `v2_observations/p04a.py`
  - `v2_observations/telemetry.py`
  - `v2_observations/fixtures.py`
  - `v2_observations/demo.py`
  - `tests/v2/test_rialu_005_g1_adapters.py`
  - `tests/v2/test_rialu_005_g2_g4_lineage_and_handover.py`
  - `tests/v2/test_rialu_005_g5_g6_p04a_dry_run.py`
  - `tests/v2/test_rialu_005_g7_telemetry_and_demo.py`
- **Report-Only Commit (`edbae6d6..HEAD` — 4 files):**
  - `briefs/RIALU-005.md` (`Status: ready -> done`, bounded Wave 7 completion)
  - `reports/v2/RIALU-005/report.md`
  - `reports/v2/RIALU-005/demo-guide.md`
  - `reports/v2/RIALU-005/test-manifest.txt` (`653` exact nodeids)
- **Protected Paths Touched:** **`0`** (zero edits to `v2_records/`, `db.py`, `main.py`, `slugs.py`, `routers/`, `static/`, `agent/`, `cli/`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `tools/v2_policy/`, `docs/v2/contracts/`, or any sibling brief/test/report).

### 4.2 Public-Repository Hygiene
- Automated regex scan across all added files (`v2_observations/` and `tests/v2/test_rialu_005_*.py`) for private/Tailscale IPs, home directory paths, real hostnames, emails, and live secret tokens returned **`0` hits**.
- All fixtures use synthetic identifiers (`synth-host-alpha`, `synth-host-beta`, `synth-laptop-gamma`, `synth-org/synth-alpha-sim`).

### 4.3 Explicitly Deferred Obligations (NOT Claimed in Wave 7)
1. **Installed-client qualification** against live Google Antigravity, OpenAI Codex, Anthropic Claude Code, and MiniMax MCode binaries/hooks.
2. **Live host, process, Docker/Podman, SSH, PTY, and Teas telemetry collection** (all runtime sockets and live probes remain excluded).
3. **HTTP, WebSocket, and MCP router mounting** of observation, telemetry, handover, and P04a scoped query endpoints (deferred to explicit integration release).
4. **Shared Rialú v2 UI integration and manual WCAG 2.2 AAA qualification** (deferred to `RIALU-006`).
5. **Privileged agent controls** (`attach`, `input`, `launch`, `resume`, `stop`, `throttle`), **Timire placement/dispatch**, and **private authority integration** (remain strictly held pending accepted `RIALU-000-R4` / `GATE-008-PARITY-0` / `RIALU-008`).
6. **External slug rename / post-rename backfill fix (`DEF-W5-BACKFILL-01`)** (remains a separate blocker for `RIALU-003` / `RIALU-004` / `RIALU-009`).

---

## 5. Standalone Demo Instructions & Rollback

### 5.1 Running the Read-Only Standalone Demo
See [demo-guide.md](demo-guide.md) for full details. Quick commands from `/home/Projects/rialu-wt-005`:
```bash
# Option A: Generate a self-contained static HTML snapshot from disposable SQLite
RIALU_TEST=1 TZ=UTC /tmp/venv-rialu-w4-integration-001/bin/python -m v2_observations.demo --output /tmp/rialu_005_demo.html

# Option B: Serve read-only on local loopback (127.0.0.1:8765, GET-only, synthetic fixtures only)
RIALU_TEST=1 TZ=UTC /tmp/venv-rialu-w4-integration-001/bin/python -m v2_observations.demo --serve --port 8765
```

### 5.2 Rollback Procedure
- Revert report-only commit (keep tested code): `git reset --hard edbae6d626da89314c06bfd4a48fa6b26389cb60`
- Revert all RIALU-005 additions (keep clean W5 merge): `git reset --hard 4c965f6910cd5b1d6ca18b287417370d9b74b0c7`
- Discard branch entirely: remove worktree `/home/Projects/rialu-wt-005` and delete `dev/v2.0-rialu-005` locally and remotely (`main` and all sibling worktrees remain untouched).

### Companion Artifacts
- [demo-guide.md](demo-guide.md) — Standalone read-only local demonstration runbook & accessibility checklist
- [test-manifest.txt](test-manifest.txt) — Complete exact nodeid list (`618` auto-collected + `35` separately invoked frozen expected-RED probes = `653` total)
