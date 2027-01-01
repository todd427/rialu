# RIALU-W4-INTEGRATION-001 — Corrected Migration & Provisional Non-Privileged Baseline Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-W4-INTEGRATION-001.md](../../../briefs/RIALU-W4-INTEGRATION-001.md) (`Status: done`)  
**Execution Branch:** `integration/rialu-w4-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w4-integration-001` (Tulip, CPU-only Linux x86_64)  
**Wave 5 Registration Commit:** `f8acd895c0da822ad6a988973b0da646fcd76c30` (`origin/dev/v2.0-wave5-spec`)  
**Clean Pinned Merged Candidate Commit (G1):** `9b5f01b102e211b70db90fed0b10f4dc094d4555` (`tree a7a18624a4844032f45e98e12c3554f6992e698d`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(for provisional non-privileged persistence qualification ONLY — NOT accepted authority, NOT final parity, NOT canonical non-privileged release)*  
**Owner Review:** **`PENDING`**

> **BOUNDED PROVISIONAL SCOPE NOTICE:** This candidate verifies that accepted `RIALU-001-R1` (`ee6bb451` / tested `a8746161`) eliminates the Wave 3 startup migration activation regression while preserving full legacy compatibility and strict route/authority isolation. It retains **unaccepted** offline `RIALU-000-R2` (`2.2.0`) alongside its independent review evidence (`f86d93ef`, `20` frozen RED findings), retains all `11` unresolved `COST-001-PREP` billing/deployment RED invariants, and contains **zero** in-flight `RIALU-000-R3` or `RIALU-001-R2` edits. Before a canonical non-privileged baseline and separate owner release of `RIALU-002`/`RIALU-005`, `RIALU-001-R2` (alias temporal integrity) must be accepted, reconciled, and re-qualified with a full suite rerun. Zero production deployment, live startup, live migration, or commercial release is authorised.

---

## 1. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin & Reconcile** | **`PASS`** | Verified canonical Wave 3 baseline `2135f11ca6516f7495f2c680c7817af7a6a90e5d`, Wave 5 registration `f8acd895c0da822ad6a988973b0da646fcd76c30`, W3 integration tip `9a29cfd358cb76bdabdc1d81ab796727a850c249` (`560/561`, `3` red probes, `11` cost reds), accepted `001-R1` tip `ee6bb4517a64d441fdbfd00ccb4bc54e22395267` (tested `a8746161`, `510/510`), and independent R2 review tip `f86d93ef727f4779fda0b37eb362bd29c6d4491b` (`516/516`, `20` frozen reds, R2 unaccepted). Verified ancestry, exact net path deltas (`0` conflicts), host headroom (`24` cores, `52 GiB` available RAM, `2.6 TB` free disk), clean sibling worktrees, and froze count hypothesis **`577`** auto-collected tests (`561 + 9 + 7`, zero review/defect/cost reds auto-collected). |
| **G1 — Merge Candidate & Diagnostic Test Reconciliation** | **`PASS`** | Created `integration/rialu-w4-integration-001` from exact `f8acd895`; merged `9a29cfd3`, `ee6bb451`, `f86d93ef` via `--no-ff` in exact `wave5-execution.md` order with **`0` conflicts** -> clean candidate `9b5f01b102e211b70db90fed0b10f4dc094d4555` (`tree a7a18624a4844032f45e98e12c3554f6992e698d`). Pre-reconciliation full run empirically reproduced `576 passed, 1 failed` (`test_w3_int_01` only, asserting the old 51-table bug; prior failing COST legacy schema test passed unchanged). Narrowly reconciled ONLY `tests/w3_integration/test_w3_provisional_integration.py::test_w3_int_01` to assert 23-table v1-only ordinary startup + explicit opt-in on a disposable copy while preserving all legacy HTTP/DB assertions. Confirmed `test_w3_int_07` still characterizes semantic parity gaps truthfully. Zero source, schema, policy, or other test edits. |
| **G2 — Qualification & Constrained Handoff** | **`PASS`** | Full unfiltered suite pre-W4 tests: **`577 passed, 0 failed, 0 skipped, 0 errors`** (`20.59s`). Post-W4 synthetic checks (`+5` in `tests/w4_integration/`): **`582 passed, 0 failed, 0 skipped, 0 errors`** (`20.95s`). Separately invoked probes: W3 known-defect probes **`1 passed, 2 failed`** (migration probe formerly RED now **GREEN**; 2 R2 authority probes remain genuine **RED**); independent R2 review probes **`20 failed, 0 passed`** (20 genuine invariant failures, 0 crashes); COST billing probes **`11 failed, 0 passed`** (11 genuine invariant failures, 0 crashes). Policy subset **`96/96`**, review green checks **`7/7`**, Draft 2020-12 schema valid (`2.2.0`), stdlib-only `python3 -I` imports OK for `tools.v2_policy` and `v2_records`. Proved zero newly loaded routes/MCP tools confer v2 approval/dispatch, isolated v1 control surfaces documented, known `001-R2` alias ambiguity & R2 parity holds documented, and proposed non-privileged `RIALU-002`/`RIALU-005` readiness matrix produced without starting or marking either ready. |
| **G3 — Report, Push & Stop** | **`PASS`** | Saved `manifest.md`, `report.md`, `readiness-matrix.md`, and `test-manifest.txt` under `reports/v2/RIALU-W4-INTEGRATION-001/`; updated only allowed paths; completed public-repo hygiene scan (`0` hits); verified branch push and stopped for owner review. |

---

## 2. Test Qualification & Before/After Reconciliation

### 2.1 Unfiltered Suite Progression & Count Reconciliation

| Stage / Suite | Command (`TZ=UTC RIALU_TEST=1`) | Observed Result | Notes |
| --- | --- | --- | --- |
| **Raw G1 Merge (`9b5f01b1`, pre-reconciliation)** | `pytest -q --tb=short` | `576 passed, 1 failed` (`20.42s`) | `test_legacy_billing_and_deployment_schema_preserved` turned **GREEN** unchanged; only `test_w3_int_01` failed (obsolete W3 diagnostic expectation of `51` tables on default startup). |
| **Reconciled Pre-W4 Full Suite (G1/G2)** | `pytest -q --tb=short` | **`577 passed, 0 failed`** (`20.59s`) | Exact hypothesis matched (`477` W3 base + `32` R2 + `24` 001 + `21` COST + `7` W3 int + `9` 001-R1 + `7` R2 review = `577`; `0` overlaps; `12` pre-existing baseline warnings). |
| **Final Full Suite Including New W4 Checks** | `pytest -q --tb=short` | **`582 passed, 0 failed`** (`20.95s`) | `577` reconciled merged baseline + `5` new `tests/w4_integration/` synthetic checks. |
| **96 Policy Subset** | `pytest -q tests/v2/test_policy_contract.py tests/v2/test_g1_dispatch_and_claims.py tests/v2/test_g2_*.py tests/v2/test_g3_*.py tests/v2/test_g4_emergency_recovery.py tests/v2/test_g5_revised_defaults.py tests/v2/test_rialu_000_r2_*.py` | **`96 passed`** (`1.14s`) | 64 R1 + 32 R2 policy tests intact. |
| **7 Independent R2 Review Green Checks** | `pytest -q tests/r2_review/test_r2_independent_verification.py` | **`7 passed`** (`0.60s`) | All independent R2 baseline/positive checks preserved. |
| **Draft 2020-12 Schema Validation** | `Draft202012Validator.check_schema` + `.validate(contract)` | **`PASS`** | `docs/v2/contracts/policy-v2.json` validates cleanly at `schema_version = 2.2.0`. |
| **Stdlib-Only Import Check** | `/usr/bin/python3 -I` importing `tools.v2_policy` and `v2_records` | **`PASS`** | Zero third-party package dependencies required for either package. |

### 2.2 Startup Migration Defect Correction Verification

| Check | Wave 3 Integration (`9a29cfd3`) | Wave 4 Integration (`integration/rialu-w4-integration-001`) | Status |
| --- | --- | --- | --- |
| `tests/cost_prep/test_g0a_baseline_compatibility.py::test_legacy_billing_and_deployment_schema_preserved` | **FAILED** (`51 != 23`) | **PASSED** (unchanged test, `23 == 23`) | **FIXED** |
| `tests/w3_integration/known_defect_probes_red.py::test_probe_red_001_default_startup_must_not_activate_v2_tables` | **FAILED** (expected RED, `51 != 23`) | **PASSED** (unchanged probe, `23 == 23`) | **FIXED** |
| `tests/w3_integration/test_w3_provisional_integration.py::test_w3_int_01_...` | Asserted `51` tables on default startup (characterizing bug) | Reconciled to require strictly `23` tables on default startup, zero v2/ledger/alias tables, all legacy HTTP assertions intact, then explicit `include_v2=True` on disposable copy -> `51` tables + integrity ok | **RECONCILED** |
| `tests/v2/test_rialu_001_r1_opt_in_migrations.py` (`9` tests) | Not present | **9/9 PASSED** (empty DB, v1 fixture, `main.lifespan`, repeat startup, opt-in upgrade, concurrency serialization, mid-migration rollback, checksum tamper, full rollback + restart) | **VERIFIED** |

---

## 3. Separately Invoked Expected-RED Defect Probes (Genuine Invariant Failures vs Crashes)

All expected-RED suites remain outside pytest auto-collection (`not test_*.py`), are never suppressed or weakened, and were explicitly executed to verify genuine invariant failures (zero crashes, zero import/setup errors):

| Suite | Command | Result | Genuine Invariant vs Crash Audit |
| --- | --- | --- | --- |
| **W3 Known Defect Probes** (`tests/w3_integration/known_defect_probes_red.py`) | `pytest -v --tb=line tests/w3_integration/known_defect_probes_red.py` | **`1 passed, 2 failed`** (`0.20s`) | `test_probe_red_001` **PASSED** (migration bug fixed by `001-R1`). Both R2 authority probes (`test_probe_red_r2_owner_confirmation_...`, `test_probe_red_r2_grant_minting_...`) failed with genuine `AssertionError` invariant violations (`allowed=True` where `False` required). **0 crashes.** |
| **Independent R2 Review Red Suite** (`tests/r2_review/red_findings_r2_review.py`) | `pytest -v --tb=line tests/r2_review/red_findings_r2_review.py` | **`20 failed, 0 passed`** (`0.07s`) | All **20/20** failed on genuine security invariant assertions (`19` `AssertionError` + `1` `pytest.raises(ValueError)` `DID NOT RAISE ValueError` in `test_rev_r2_07b`), reproducing all 8 independent findings (`REV-R2-01..08`: 1 Critical, 4 High, 2 Medium, 1 Low). **0 crashes.** |
| **COST-001-PREP Desired Invariants** (`tests/cost_prep/desired_invariants_red.py`) | `pytest -v --tb=line tests/cost_prep/desired_invariants_red.py` | **`11 failed, 0 passed`** (`0.52s`) | All **11/11** failed with genuine `AssertionError` billing/deployment invariant violations (`DEF-COST-01..08b` + `DEF-DB-01`). **0 crashes.** |

Exact per-test IDs and failure classifications are recorded in [test-manifest.txt](test-manifest.txt).

---

## 4. Route/Authority Isolation Proof & Inherited Control Surface Inventory

1. **Zero Newly Loaded Routes or Hosted Execution Paths (`test_w4_int_02`):**
   - `git diff --stat 2135f11ca6516f7495f2c680c7817af7a6a90e5d..HEAD -- main.py mcp_server.py ws_hub.py faire_hub.py poller.py auth.py cf_access.py routers/ agent/ static/ cli/` is **empty** (`0` files changed).
   - Live OpenAPI inspection confirms exactly **`87`** inherited v1 HTTP paths, **`5`** inherited WebSocket endpoints (`/ws/agent`, `/ws/pane/{machine}/{pane_id:path}`, `/ws/terminal/{machine}`, `/ws/viewer`, `/ws/{token}`), and **`7`** inherited MCP tools (`briefs`, `create_project`, `get_project`, `list_projects`, `machine_loads`, `project_census`, `update_project`).
   - Zero loaded routes or MCP tools reference `/v2/`, `timire`, `grant`, `authorise`/`authorize`, `dispatch`, `claim`, or `publish`.
   - Static AST audit confirms zero imports of `tools.v2_policy` or `v2_records` across `main.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, and all `routers/*.py`, and zero imports of `tools.v2_policy` inside `v2_records/` or `slugs.py`.
2. **Inert Authority Seam & Held Proposals (`test_w3_int_02`, `test_w3_int_03`, `test_w4_int_03`, `test_w4_int_04`):**
   - `DEFAULT_INERT_AUTHORITY.privileged_authority_active is False`; every privileged DEC-001 revision (`approved`, `revoked`) fails closed with `SimulatedAuthorityDeniedError`.
   - `v2_job_proposals` enforces SQLite `CHECK (authority_conferred = 0)` and `assert_proposal_cannot_authorise_execution()` raises `HeldJobAuthorityError`; mirroring a stored held proposal into `tools.v2_policy` fails closed (`MISSING_GRANT`).
   - Atomic outbox commit/rollback, secret-hygiene denial (`SecretHygieneError`), stable project IDs (`v2_deploy_links`), and offline billing replay coexistence remain verified (`test_w3_int_04`, `test_w3_int_05`, `test_w4_int_01`).
3. **Inherited v1 Control Surfaces Outside Candidate Release:**
   - The following inherited v1/Faire/Timire control surfaces remain explicitly marked `disposition == "isolate"` in `v2_records/capability_inventory.py` and remain **strictly outside candidate release** (zero live startup or deployment):
     - `routers/machines.py` (5 hosted control routes: `cc-session/start`, `cc-session/stop`, `init-repo`, `send`, `DELETE /api/machines/{machine}`)
     - `routers/sentinel.py` (2 privileged settings GET/PATCH routes)
     - `main.py` interactive WebSocket & broadcast control endpoints (`/ws/agent`, `/ws/terminal/{machine}`, `/ws/pane/{machine}/{pane_id:path}`, `/ws/{token}`, `/api/test-broadcast`)
     - Legacy tables `agent_actions` and `terminal_sessions`
     - `agent/rialu-agent.py` PTY/tmux/`handle_action` handlers, Faire desktop auto-approve & 9 Tauri commands, and Timire's 10 MCP tools.

---

## 5. Known Remaining Defects & Holds (Explicitly Preserved, Not Fixed Here)

1. **Temporal Alias Ambiguity (`RIALU-001-R2` in flight on Iris — NOT merged):**
   - As logged in `reports/v2/RIALU-001-R1/report.md` §6 and empirically confirmed in `test_w4_int_05`, `v2_records.ids.resolve_alias(..., at_utc=None)` still falls back to a closed alias when no open alias exists and uses `ORDER BY valid_from_utc DESC LIMIT 1`, while `slugs.record_project_slug_rename()` writes `YYYY-MM-DDTHH:MM:SSZ` vs `normalize_utc()`'s `.000Z`.
   - **Hold:** External alias/rename wiring (`RIALU-003`/`004`) and canonical non-privileged baseline promotion remain **HELD** until `RIALU-001-R2` is accepted, reconciled into this candidate, and re-verified with a full suite rerun.
2. **Unaccepted Authority Model & Semantic Parity Gaps (`RIALU-000-R2` unaccepted; `RIALU-000-R3` in flight on Poppy — NOT merged):**
   - `RIALU-000-R2` (`9ed6f417` / `0c86a922`, schema `2.2.0`) carries `REVISION_REQUIRED` (`20` frozen RED findings, `REV-R2-01..08`).
   - `test_w3_int_07` and `test_w4_int_05` truthfully characterize the intentional semantic parity gap between `v2_records.SimulatedAuthorityReceipt` and `tools.v2_policy.Grant` (`11` absent fields + missing `launch_uncertain` claim state), which will further expand under `RIALU-000-R3` (`2.3.0`).
   - **Hold:** `TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, and all privileged runtime/control work remain **HELD** until `RIALU-000-R3` passes fresh independent non-author review, owner acceptance, and formal parity verification.
3. **Billing & Deployment Defects (`RIALU-COST-001` G1–G6 — HELD):**
   - All `11` desired billing/deployment invariants in `tests/cost_prep/desired_invariants_red.py` remain faithfully RED.
4. **Non-Privileged `RIALU-002` / `RIALU-005` Handoff Proposal:**
   - Detailed interface/readiness matrix, read-only verification sources, and disjoint path ownership are documented in [readiness-matrix.md](readiness-matrix.md). Neither `RIALU-002` nor `RIALU-005` is marked ready or started here.

---

## 6. Public-Repository Hygiene, Limitations & Rollback

- **Public-Repository Hygiene:** Automated scan of all modified/added files (`9b5f01b1..HEAD`) for private IPs, personal emails, live keys/tokens, or real host details returned **`0` hits**. All fixtures use synthetic IDs (`synth-*`) and disposable temp SQLite databases.
- **Limitations:** Strictly CPU-only offline qualification (`RIALU_TEST=1`, scheduler disabled, mock/synthetic transports). Zero live databases, live Fly/Railway/Cloudflare/Anthropic credentials, GPU workloads, or production services were touched. The `12` pytest deprecation warnings match canonical baseline `2135f11c` verbatim.
- **Rollback Procedure:**
  - **Git (keep clean G1 merge only):** `git reset --hard 9b5f01b102e211b70db90fed0b10f4dc094d4555`
  - **Git (discard entire W4 integration branch):** delete `integration/rialu-w4-integration-001` locally and remotely and remove `/home/Projects/rialu-wt-w4-integration-001` (`main`, `dev/v2.0`, and all sibling worktrees remain untouched).
  - **Disposable SQLite rollback:** `v2_records.migrations.rollback_v2_migrations(copy_path)` verified in `test_w4_int_01` to strip all `v2_*` tables and `project_slug_history`, preserve all 23 v1 tables + legacy rows + FK integrity, and stay v1-only across subsequent ordinary `init_db()` restarts.

---

## 7. Next Gate & Explicit Stop

1. **Owner review of `RIALU-W4-INTEGRATION-001` (`PASS_ENGINEERING` — provisional non-privileged qualification only).**
2. **Await & accept `RIALU-001-R2` (Iris)** -> reconcile exact accepted `001-R2` SHA into the corrected non-privileged baseline and re-run the full regression suite before any owner decision releasing strictly scoped non-privileged `RIALU-002` / `RIALU-005`.
3. **Independently review & accept `RIALU-000-R3` (Poppy)** + complete formal `001` <-> `R3` parity gate before releasing any privileged control, `TIMIRE-SEC-001` G1, `RIALU-SEC-001`, or `RIALU-008`.
4. **No merge to `main`/`dev/v2.0`, no production migration, no live deployment, no commercial release.** Stopped cleanly for owner review.

### Companion Artifacts
- [manifest.md](manifest.md) — Pinned SHAs, G1 `--no-ff` merge chain, tree hashes, net deltas, and protected-path audit
- [readiness-matrix.md](readiness-matrix.md) — Proposed non-privileged `RIALU-002`/`RIALU-005` interface/readiness matrix, disjoint path ownership, and hold ledger
- [test-manifest.txt](test-manifest.txt) — Complete exact test IDs (`577` reconciled merged baseline + `5` W4 checks + `3` W3 probes + `20` R2 review reds + `11` COST reds)
