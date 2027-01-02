# RIALU-W3-INTEGRATION-001 — Provisional Joint Qualification Report (Wave 3 Outputs)

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-W3-INTEGRATION-001.md](../../../briefs/RIALU-W3-INTEGRATION-001.md) (`Status: in-progress`)  
**Execution Branch:** `integration/rialu-w3-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w3-integration-001` (Poppy, CPU-only Linux x86_64)  
**Registration Commit:** `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` (`origin/dev/v2.0-wave4-spec`)  
**Clean Pinned Merged Candidate Commit (G1):** `30c624c7ffc708c99f214f95f7755a44900274b3` (`tree cd9960a4da7e167cfbe5a57835c391f73cd42bfd`)  
**Engineering Verdict:** **`PARTIAL`** *(provisional qualification did NOT pass cleanly due to 1/554 real cross-track regression from the known `RIALU-001` default migration activation defect; zero silent repair performed)*  
**Owner Review:** **`PENDING`**

> **PROVISIONAL NON-DEPLOYABLE NOTICE:** This branch combines the exact pinned Wave 3 execution tips *as authored prior to Wave 4 corrections*. It is **unsafe for live startup or deployment** (`db.py::init_db(*, include_v2: bool = True)` activates 28 additive v2/ledger/slug tables by default on ordinary startup), **NOT an accepted authority baseline** (`RIALU-000-R2` independent security review is `PENDING` with explicit confirmation/run-binding review gaps), and **NOT a release candidate**. No production files, live DBs, live credentials, or external endpoints were touched.

---

## 1. Gate-by-Gate Verdicts

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin & Inventory** | **`PASS`** | Verified canonical Wave 3 baseline `2135f11ca6516f7495f2c680c7817af7a6a90e5d` (`477/477` pass), Wave 4 registration `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a`, and all three pinned Wave 3 tips (`R2` `0c86a922`, `001` `4ab4a5c4`, `COST` `90a902ca`). Verified ancestry, `0` pairwise path overlaps across all `63` changed paths, `0` competing commercial files, clean existing worktrees, and exact individual test counts (`477`, `509` [+32], `501` [+24], `498` [+21]; exact union `554`, `0` test-ID overlaps). |
| **G1 — Merge Provisional Candidate** | **`PASS`** | Created `integration/rialu-w3-integration-001` at exact registration SHA `ecd25b48` in isolated worktree `/home/Projects/rialu-wt-w3-integration-001` and merged pinned tips with `--no-ff` in exact order **R2 (`222436c8`) -> 001 (`f187cfe1`) -> COST (`30c624c7`)**, producing clean tree `cd9960a4da7e167cfbe5a57835c391f73cd42bfd` with `0` merge conflicts, `0` source edits, and all historical reports/brief statuses preserved. |
| **G2 — Integrated Tests & Parity Interrogation** | **`FAIL`** | Collected exact `554` union test IDs (`0` missing, `0` extra, `0` skipped/xfail/suppressed). Full unfiltered suite returned **`553 passed, 1 failed`** (`exit=1`): `tests/cost_prep/test_g0a_baseline_compatibility.py::test_legacy_billing_and_deployment_schema_preserved` failed (`assert 51 == 23`) — directly proving the acknowledged `RIALU-001` default `init_db(include_v2=True)` activation defect breaks legacy v1 startup assumptions. All other G2 checks passed: `11/11` expected-red billing invariants (`desired_invariants_red.py`, all genuine `AssertionError`s, `0` crashes), `96/96` R2 subset, `31/31` RIALU-001 subset, Draft 2020-12 schema validation (`2.2.0`), stdlib-only imports, `7/7` new independent integration checks, and `3/3` separated known-defect red probes. |
| **G3 — Evidence & Stop** | **`PASS`** | Published `manifest.md`, `report.md`, and `test-manifest.txt` under `reports/v2/RIALU-W3-INTEGRATION-001/`, added strictly isolated tests under `tests/w3_integration/`, updated only `briefs/RIALU-W3-INTEGRATION-001.md` to `in-progress` (NOT `done`), preserved the full pinned merged candidate untouched, pushed branch-only, verified remote tip, and stopped for owner review. |

---

## 2. Environment & Verified Tool Versions

Executed on **Poppy** (CPU-only Linux `x86_64`, `24` CPU cores, `62 GiB` RAM / `58 GiB` available, `2.4 TiB` disk available, `RIALU_TEST=1`, disposable SQLite files under `pytest` `tmp_path`, `httpx.MockTransport` offline replay, zero live network/scheduler/credentials):

- **Git:** `2.43.0`
- **Python:** `3.12.3` (disposable virtualenv `/tmp/rialu-w3-venv` + bare stdlib `/usr/bin/python3 -S`)
- **Test Stack:** `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `anyio==4.17.0`, `pluggy==1.7.0`
- **Runtime/Validation Packages:** `fastapi==0.170.6`, `starlette==1.11.2`, `httpx==0.29.0`, `pydantic==2.14.4`, `foxxe-mcp==0.6.2`, `mcp==1.30.0`, `PyJWT==2.15.1`, `cryptography==51.0.1`, `jsonschema==4.26.0`, `APScheduler==3.11.4`, `websockets==17.4`, `psutil==7.2.2`, `uvicorn==0.58.0`, `python-multipart==0.0.37`

---

## 3. Baseline vs Individual vs Integrated Test Reconciliation (G0 & G2)

| Run Scope | Commit / Target | Collected | Passed | Failed | Skipped / Errors | Duration | Exit | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **G0 Canonical W3 Baseline** | `2135f11c` (detached) | 477 | 477 | 0 | 0 / 0 | 17.30s | 0 | Exact reproduction of canonical W3 baseline |
| **G0 Individual `RIALU-000-R2`** | `0c86a922` (detached) | 509 | 509 | 0 | 0 / 0 | 19.33s | 0 | `+32` new tests, `0` dropped baseline tests |
| **G0 Individual `RIALU-001`** | `4ab4a5c4` (detached) | 501 | 501 | 0 | 0 / 0 | 21.23s | 0 | `+24` new tests, `0` dropped baseline tests |
| **G0 Individual `RIALU-COST-001-PREP`** | `90a902ca` (detached) | 498 | 498 | 0 | 0 / 0 | 18.88s | 0 | `+21` new tests, `0` dropped baseline tests |
| **G2 Merged Union (Pre-New-Tests)** | `30c624c7` (`tests/`) | **554** | **553** | **1** | **0 / 0** | 22.11s | 1 | Exact `477+32+24+21=554` set match; **1 real cross-track failure** |
| **G2 Separate R2 Policy Subset** | `30c624c7` (8 `tests/v2/` files) | 96 | 96 | 0 | 0 / 0 | 1.11s | 0 | All R2 contract, G1–G5, security findings, and adversarial tests pass |
| **G2 Separate `RIALU-001` Subset** | `30c624c7` (`test_db.py` + 4 `001` files) | 31 | 31 | 0 | 0 / 0 | 1.04s | 0 | `10` in `test_db.py` + `21` in `test_rialu_001_g1..g4` |
| **G2 Separate `COST-001-PREP` Green** | `30c624c7` (`tests/cost_prep/`) | 21 | 20 | 1 | 0 / 0 | 0.77s | 1 | Same single failure (`test_legacy_billing_and_deployment_schema_preserved`) |
| **G2 Separate `COST` Expected-RED** | `30c624c7` (`desired_invariants_red.py`) | **11** | **0** | **11** | **0 / 0** | 0.65s | 1 | **11/11 genuine `AssertionError` invariant violations** (`0` crashes) |
| **G2 New Passing Integration Checks** | `tests/w3_integration/` (auto) | **7** | **7** | **0** | **0 / 0** | 0.45s | 0 | Counted separately from 554 merged union |
| **G2 New Known-Defect Probes (RED)** | `known_defect_probes_red.py` | **3** | **0** | **3** | **0 / 0** | 0.19s | 1 | Explicitly separated; **3/3 genuine `AssertionError` confirmations** |
| **G2 Full Unfiltered (Post-New-Tests)** | `tests/` (with `w3_integration`) | **561** | **560** | **1** | **0 / 0** | 23.00s | 1 | `554 + 7 = 561`; sole failure remains the 001/COST activation conflict |

### 3.1 Exact Root Cause of the Single Unfiltered Failure (`1/554`)

- **Failing Test:** `tests/cost_prep/test_g0a_baseline_compatibility.py::test_legacy_billing_and_deployment_schema_preserved` (line 46)
- **Observed Error:** `AssertionError: assert 51 == 23`
- **Root Cause:** `RIALU-001` (`4ab4a5c4`) modified `db.py::init_db(*, include_v2: bool = True)` so ordinary `init_db()` (including `main.py::lifespan()` startup and the autouse fixture in `tests/cost_prep/test_g0a_baseline_compatibility.py`) unconditionally executes `apply_v2_migrations(...)`, creating `28` additive tables (`schema_migrations`, `schema_migration_log`, `project_slug_history`, `v2_entity_aliases`, and `24` `v2_*` tables) on top of the `23` active v1 tables (`23 + 28 = 51`).
- **Disposition:** **NOT silently repaired.** This failure is valuable cross-track confirmation of the exact defect already assigned to sibling Wave 4 brief `RIALU-001-R1` (making ordinary startup / default `init_db()` v1-only and requiring explicit opt-in for v2 migrations). All `7` legacy billing/deployment table column contracts asserted immediately after line 46 (`budget`, `api_registry`, `api_usage`, `deployments_cache`, `deploy_history`, `anthropic_usage`, `project_spend`) remain untouched in v1 schema, and `init_db(include_v2=False)` produces strictly `23` tables (`verified in test_w3_int_01`).

### 3.2 Separate Verification of the 11 Expected-RED Billing Invariants (`tests/cost_prep/desired_invariants_red.py`)

Invoked explicitly via `RIALU_TEST=1 /tmp/rialu-w3-venv/bin/python -m pytest tests/cost_prep/desired_invariants_red.py -v --tb=short` -> **`11 failed, 0 passed, 0 errors`** (`0.65s`). Every single test failed on its expected `AssertionError` billing/poller invariant (zero import, SQLite, or fixture crashes), confirming prep reproduction remains cleanly distinguished from parent `RIALU-COST-001` G1–G6 fixes:

| # | Test ID | Defect Ref | Verified Invariant Violation (`AssertionError`) |
| ---: | --- | --- | --- |
| 1 | `test_desired_def_cost_01_suspended_app_preserves_persistent_volume_charges` | `DEF-COST-01` | Suspended app skipped `/volumes` query (`called_volumes_for('synth-archive') is False`) |
| 2 | `test_desired_def_cost_01_dead_app_orphan_volume_not_zeroed` | `DEF-COST-01` | Dead app skipped `/volumes` query (`called_volumes_for('synth-legacy') is False`) |
| 3 | `test_desired_def_cost_02_stopped_machine_not_billed_full_month_compute` | `DEF-COST-02` | Stopped machine billed full-month compute (`94.34` vs `< 10.0`) |
| 4 | `test_desired_def_cost_03_dated_regional_pricing_and_fx_provenance` | `DEF-COST-03` | `gru` and `iad` flattened to identical flat rate (`43.61 == 43.61`) |
| 5 | `test_desired_def_cost_04_mixed_gbp_and_eur_not_summed_raw_as_eur` | `DEF-COST-04` | Budget CSV lacks native `currency` field and relabels `cost_gbp` as `cost_eur` |
| 6 | `test_desired_def_cost_05_billing_poll_preserves_estimate_history_and_inactive_flag` | `DEF-COST-05` | Poll 1 estimate (`2.37`) overwritten with zero historical estimate ledger |
| 7 | `test_desired_def_cost_06_failed_and_partial_polls_surface_coverage_and_preserve_volumes` | `DEF-COST-06` | Refresh returned clean `{"status": "ok"}` on HTTP `500`/`503` without `coverage`/`errors` |
| 8 | `test_desired_def_cost_07_usage_cost_usd_stores_true_usd_not_eur` | `DEF-COST-07` | `_estimate_cost` returned EUR-converted `5.98` instead of true USD `6.50` |
| 9 | `test_desired_def_cost_08_budget_ui_cards_reconcile_to_total_all_in` | `DEF-COST-08` | Visible cards sum to `21.72 EUR` while Total all-in shows `15.0 EUR` (`6.72 EUR` mismatch) |
| 10 | `test_desired_def_cost_08b_budget_ui_annual_period_and_other_platforms_reconcile` | `DEF-COST-08b` | Annual Fly row displayed raw `120.0 EUR` on `/month` card instead of `10.0 EUR` |
| 11 | `test_desired_def_db_01_poller_writes_deploy_history_on_release_change` | `DEF-DB-01` | Poller wrote `0` rows to `deploy_history` across Fly/Railway release changes |

### 3.3 Schema Validation & Pure Stdlib Import Checks

- **Draft 2020-12 Schema Validation:** `Draft202012Validator.check_schema(schema)` and `Draft202012Validator(schema).validate(contract)` **PASSED** on `docs/v2/contracts/policy-v2.json` against `docs/v2/contracts/policy-schema-v2.json` (`schema_version=2.2.0`, `$id=https://rialu.example/schemas/policy-v2.schema.json`).
- **Pure Stdlib-Only Imports (`/usr/bin/python3 -S`, zero site-packages):**
  - `import tools.v2_policy`: **PASS** (`27` public exports).
  - `import slugs, v2_records`: **PASS**.

---

## 4. Parity Interrogation, Confirmed Defects & Review Gaps (G2)

### 4.1 Verified Cross-Track Safety & Compatibility Invariants (`tests/w3_integration/test_w3_provisional_integration.py` — 7/7 PASS)

1. **Disposable Startup & v1 Route Compatibility (`test_w3_int_01`):** Explicit `init_db(include_v2=False)` stays strictly at `23` v1 tables; combined FastAPI `lifespan()` on a disposable DB (with `RIALU_TEST=1`, no scheduler/network) preserves all v1 HTTP queries (`/api/projects`, `/api/budget`, `/api/budget/summary`, `/api/deployments`, `/api/decisions`, `/api/spend/recent`), `PRAGMA foreign_key_check == []`, and `verify_schema_integrity(conn)["ok"] is True`, while confirming `51` tables on default startup.
2. **Retained Inert Authority Seam & Zero Second Authority (`test_w3_int_02`):** AST scan across all `v2_records/*.py` and `slugs.py` confirms **0 imports** of `tools.v2_policy`. `DEFAULT_INERT_AUTHORITY` (`privileged_authority_active == False`) fails closed (`SimulatedAuthorityDeniedError`) on `approved` and `revoked` DEC-001 revisions even with R2 `PolicyEvaluator` loaded in the same process. Shared `NON_AUTHORITY_SIGNALS` agree across `policy-v2.json` and `v2_records.authority`.
3. **Held Job Proposal Cannot Confer Approval (`test_w3_int_03`):** `v2_job_proposals` enforces `authority_conferred = 0` via SQLite `CHECK (authority_conferred = 0)` (`IntegrityError` on attempted flip) and `assert_proposal_cannot_authorise_execution` (`HeldJobAuthorityError`); mirroring that held proposal into R2 `PolicyEvaluator` with spoofed `untrusted_metadata` (`owner_approved=True`, `timire_claimed=True`) still fails closed (`MISSING_GRANT`).
4. **Atomic Outbox & Secret Hygiene (`test_w3_int_04`):** `record_event(..., outbox_topic=...)` commits event + outbox atomically, rolls back both on simulated crash before commit, and rejects secret-bearing keys (`api_key`) with `SecretHygieneError` leaving zero rows in either table.
5. **Stable Project ID & Billing Attribution Compatibility (`test_w3_int_05`):** Legacy projects created via `/api/projects`, offline Fly/Railway poller replay (`/api/deployments/refresh`, `/api/budget/refresh`), Suim `/api/spend`, and Anthropic CSV `/api/usage/import` coexist cleanly with `sync_legacy_backfill()`. Legacy `projects.id` and `slug` resolve deterministically to the same `v2_projects.project_uid`, and synthetic `deploy_history` rows link stably into `v2_deploy_links` without mutating `deploy_history` (while confirming `DEF-DB-01`: poller still writes `0` rows).
6. **No Live Control & No Competing Commercial Surface (`test_w3_int_06`):** `policy-v2.json` (`2.2.0`) passes Draft 2020-12 validation, `v2_records.capability_inventory` keeps all control surfaces (`machines.py`, `sentinel.py`, `main.py` WS terminal/pane, `agent_actions`, `terminal_sessions`) marked `isolate`, and `0` `commercial` files exist anywhere in the tree.
7. **Semantic Parity Gap Characterization (`test_w3_int_07`):** Explicitly characterizes the fields/states not yet aligned between `v2_records` and `tools/v2_policy` (detailed in §4.4 below).

### 4.2 Confirmed Known Defects & R2 Independent Review Gaps (`tests/w3_integration/known_defect_probes_red.py` — 3/3 EXPECTED RED)

All three separated probes failed on genuine `AssertionError`s (zero fixture crashes):

1. **`test_probe_red_001_default_startup_must_not_activate_v2_tables` (`RIALU-001` defect -> `RIALU-001-R1`):**
   - **Location:** `db.py:452` (`def init_db(*, include_v2: bool = True)`), called unconditionally by `main.py:41` (`lifespan()`).
   - **Observed:** Default startup on a fresh disposable DB created `51` tables (`23` v1 + `28` v2/ledger/slug tables) without explicit opt-in. **Unsafe for live startup.**
2. **`test_probe_red_r2_owner_confirmation_must_bind_proposal_limits_and_commit` (`RIALU-000-R2` review gap -> `RIALU-000-R2-REVIEW`):**
   - **Location:** `tools/v2_policy/models.py:100-115` (`OwnerConfirmation`) and `tools/v2_policy/evaluator.py:768-819`.
   - **Observed:** `OwnerConfirmation` checks only `(confirmed_action, confirmed_request_id, confirmed_subject_id, confirmed_target_alias, confirmed_surface, confirmed_at)`. It does **not** bind `project_id`, `proposal_revision` / canonical `binding_digest`, `repository`, `commit`, `tool`, `resource_limits` / `cost_eur`, `allowed_resources`, `recovery_scope`, `immutable_extract_digest`, or `approval_epoch`/`publication_epoch`, and has no single-use consumption tracking. In the probe, `private_verifier` successfully minted a grant for a mutated proposal (`commit='f'*40`, `tool='bash-alt'`, `gpus=2`, `runtime_seconds=1800`) using an `OwnerConfirmation` that never bound those fields.
3. **`test_probe_red_r2_grant_minting_must_require_authoritative_bound_run_id` (`RIALU-000-R2` review gap -> `RIALU-000-R2-REVIEW`):**
   - **Location:** `tools/v2_policy/models.py:350,433` (`Grant.bound_run_id: Optional[str] = None`) and `tools/v2_policy/evaluator.py:1350-1365, 1679-1683, 2101`.
   - **Observed:** `authorise_proposal(..., bound_run_id=None)` permits minting a grant without an authoritatively bound run identity, and `execute_on_worker(...)` then accepted caller-supplied `run_id='caller-chosen-arbitrary-run-999'`. Independent review (`RIALU-000-R2-REVIEW`) must determine whether optional `bound_run_id` satisfies the PRD/R2 exact run-binding requirement or requires a bounded R2 revision.

### 4.3 Documented Semantic Parity Gaps for Future Accepted-R2 Alignment Gate

These gaps are **expected and intentional** under the Wave 3 waiver (since `RIALU-001` was prohibited from depending on unfinished `RIALU-000-R2`), and MUST be closed in a dedicated parity gate after independent R2 acceptance + `RIALU-001-R1`:

| Dimension | `RIALU-001` (`v2_records/`) | `RIALU-000-R2` (`tools/v2_policy/`) | Required Future Alignment |
| --- | --- | --- | --- |
| **Authority Receipt / Grant Schema** | `SimulatedAuthorityReceipt` has 7 coarse fields (`receipt_id`, `approver_id`, `authority_scope`, `action`, `subject_ref`, `source_signal`, `simulated`) | `Grant` binds 20+ fields including `approved_device_id`, `surface`, `binding_digest`, `approval_epoch`, `publication_epoch`, `expires_at`, `executor_role`, `budget_approval_id`, `immutable_extract_digest`, `recovery_scope`, `bound_run_id` + `OwnerConfirmation` | Replace interim simulated receipt with accepted R2/008 signed grant + device/epoch/digest verification |
| **Run / Attempt Grant & Claim Binding** | `v2_run_attempts` stores free-text nullable `claim_ref`, `grant_ref` without digest/epoch/executor constraints | `ClaimRecord` binds `grant_binding_digest`, `approval_epoch`, `attempt_id`, `executor_role`, `reserved_resources`, `launch_uncertain` | Bind `v2_run_attempts` to immutable accepted grant digest, approval epoch, executor role, and authoritative run/attempt IDs |
| **Uncertain Launch State** | `SCHEDULER_CLAIM_STATES` = `{unclaimed, claimed, released, expired, revoked, unknown}` (no `launch_uncertain`) | `ClaimRecord.launch_uncertain: bool` blocks automatic expiry reclaim until explicit `reconcile_uncertain_claim()` | Model uncertain-launch reconciliation state in persistence before `TIMIRE-SEC-001` / `RIALU-008` |
| **Public Evidence Redaction** | `v2_records/outbox.py` uses recursive key-substring denylist (`FORBIDDEN_SECRET_SUBSTRINGS`) | `tools/v2_policy` uses strict field allowlist (`allowlisted_public_evidence`) + redaction sentinels | Enforce strict allowlist projection for any public/hosted outbox projection (`RIALU-007`/`008`) |
| **Proposal Spec Fields** | `v2_job_proposals.command_spec_json` is untyped JSON; `brief_revision_uid` nullable | `Proposal` requires typed `brief_revision`, `repository`, `commit`, `target`, `tool`, `limits`, `allowed_resources`, `executor_role` | Define canonical typed proposal schema & digest shared between persistence and private verifier |
| **Billing / Deployment Writer Seam** | `v2_deploy_links` stably links `deploy_history` -> `v2_projects.project_uid`; `deploy_history` untouched | N/A (`COST-001-PREP` reproduces `DEF-DB-01` zero-writer status + `DEF-COST-01..08b`) | Keep `RIALU-COST-001` G1–G6 held until accepted corrected `001-R1` + `005` + `006` + private authority |

---

## 5. Blockers, Limitations, Rollback & Explicit Next Gate

### 5.1 Active Blockers to Acceptance / Downstream Release
1. **`BLK-INT-01` (`RIALU-001` default v2 activation):** `1/554` unfiltered test failure (`test_legacy_billing_and_deployment_schema_preserved`, `51 != 23`) and unsafe default startup mutation. Blocked on **`RIALU-001-R1`** completion and owner acceptance.
2. **`BLK-INT-02` (`RIALU-000-R2` independent security review pending):** Independent review (`RIALU-000-R2-REVIEW`) has not yet delivered a verdict; `OwnerConfirmation` canonical binding and optional `bound_run_id` are confirmed review gaps (`known_defect_probes_red.py`). Blocked on independent verdict + any bounded R2 revision + explicit owner acceptance.
3. **`BLK-INT-03` (Semantic parity unaligned):** `v2_records` inert seam and `tools/v2_policy` remain intentionally decoupled pending accepted R2 and `001-R1`.

### 5.2 Limitations
- Strictly offline CPU-only execution on disposable SQLite databases and `httpx.MockTransport` replay. Zero live services, live DBs, credentials, Fly/Railway/Cloudflare/Anthropic APIs, GPU workloads, or production deployments were exercised.
- `12` pre-existing non-blocking warnings from Starlette/FastAPI `TestClient`, `foxxe-mcp`, and `os.fork()` in `test_pty_terminal.py` match the canonical `2135f11c` baseline verbatim.
- `tests/w3_integration/test_w3_provisional_integration.py::test_w3_int_01` patches `main._mcp.mcp._session_manager` to a no-op async context manager during `TestClient(app)` lifespan entry so it exercises `main.lifespan()` -> `init_db()` without disturbing FastMCP's single-use session manager in `tests/test_mcp_oauth.py`.

### 5.3 Rollback
All changes are isolated strictly to branch `integration/rialu-w3-integration-001` and worktree `/home/Projects/rialu-wt-w3-integration-001` (`0` changes to `main`, `dev/v2.0`, existing worktrees, or production):
- To discard the G2/G3 evidence commit and keep only the clean G1 merged candidate: `git reset --hard 30c624c7ffc708c99f214f95f7755a44900274b3`.
- To discard the entire provisional integration branch: delete `integration/rialu-w3-integration-001` (local and remote) and remove worktree `/home/Projects/rialu-wt-w3-integration-001`.

### 5.4 Explicit Next Gate & Proposed Follow-Up Sequence
1. **Complete Wave 4 Parallel Reviews/Corrections:**
   - Complete `RIALU-000-R2-REVIEW` (Lily) with independent verdict on `9ed6f417` / `0c86a922` (including `OwnerConfirmation` canonical binding and `bound_run_id` requirements) -> if `REVISION_REQUIRED`, execute bounded successor (e.g., `RIALU-000-R3`) and re-verify independently before owner acceptance.
   - Complete `RIALU-001-R1` (Iris) to make default `init_db()` / ordinary startup strictly v1-only (`23` tables) with explicit opt-in v2 activation -> obtain owner acceptance.
2. **Create a NEW Corrected Integration Candidate (e.g., `RIALU-W4-INTEGRATION-001`):**
   - Pin the exact accepted `R2` (or `R3`) SHA + accepted `RIALU-001-R1` SHA + `RIALU-COST-001-PREP` SHA (`90a902ca`) on a fresh integration branch.
   - Repeat full unfiltered regression (confirm `554/554` green — specifically `test_legacy_billing_and_deployment_schema_preserved` turning GREEN — plus `11/11` expected-red billing invariants still cleanly RED) and execute the formal `001` <-> accepted `R2` semantic parity gate.
3. **Hold All Downstream Releases Until Next Gate Passes:** Keep `RIALU-002`, `RIALU-005`, `RIALU-006`, `RIALU-008`, `RIALU-SEC-001`, `TIMIRE-SEC-001` G1, `RIALU-COST-001` G1–G6, and all live migrations/deployments **HELD** until the new corrected integration candidate passes and receives explicit owner acceptance.

### 5.5 Companion Artifacts
- [manifest.md](manifest.md) — Pinned SHAs, G1 merge chain, tree hashes, pairwise 0-overlap audit, and exact file deltas
- [test-manifest.txt](test-manifest.txt) — Complete reconciled ID manifest (`554` Wave 3 union + `7` new integration checks + `11` COST expected-RED + `3` W3 known-defect RED probes)
- `tests/w3_integration/test_w3_provisional_integration.py` — 7 independent safe cross-track checks
- `tests/w3_integration/known_defect_probes_red.py` — 3 explicitly separated known-defect RED probes
