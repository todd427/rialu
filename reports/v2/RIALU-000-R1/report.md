# RIALU-000-R1 — Acceptance Evidence Report

**Brief:** [briefs/RIALU-000-R1.md](../../../briefs/RIALU-000-R1.md) — Dispatch, audit continuity and emergency recovery
**PRD:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Date:** 2026-12-24
**Programme Registration SHA:** `a796add59c205a4423d098c7b004fb133d94bafd`
**RIALU-000 Result / Parent of R1 Registration SHA:** `3439ae5c9df40600882784b0dfee4cf7d9f72713` (Historical `PASS_ENGINEERING`; owner review finding recorded separately as `PARTIAL`)
**R1 Registration Branch / SHA:** `origin/dev/v2.0-rialu-000-r1-spec` @ `41656eb7551982f2c670ab9eac8bd67f6fd98980`
**Execution Branch:** `dev/v2.0-rialu-000-r1`
**Tested Implementation Commit SHA:** `22b95ca2b080fd448133fe0435c12c36bcf4ed2d` (qualified in a clean tree)
**Engineering Verdict:** `PASS_ENGINEERING` *(offline policy model only)*
**Owner Review Status:** `PENDING`

> **Offline Model Scope Notice:** This `PASS_ENGINEERING` verdict covers **only the simulated offline policy contract, evaluator, and test suite**. It does not prove live cryptography, distributed multi-host consensus, OS/power-loss filesystem crash durability, live Féith overlay routing, live Timire wire dispatch, live Taisce secret scoping, real hardware thermal thresholds, or production readiness. Active production services, deployed configuration, PRD, original brief, previous report, and sibling briefs remain untouched.

---

## 1. Gate-by-Gate Assessment

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin the baseline and record expected outcomes** | **PASS** | Verified isolated worktree on `dev/v2.0-rialu-000-r1`, exact ancestry (`a796add5` -> `3439ae5c` -> `41656eb7`), clean tree, CPU-only headroom (24 threads, 28 GiB available RAM, load `0.20–0.35`), and isolated disposable virtualenv. Executed baseline `tests/v2/` (`37 passed`), unfiltered `tests/` (`1 pre-existing collection error: tests/test_cc_wrapper.py`), and `--ignore=tests/test_cc_wrapper.py` (`439 passed, 6 pre-existing date-window failures`). Recorded expectation table and reproduced all baseline gaps before editing. |
| **G1 — Require Timire's claim at the worker** | **PASS** | Enforced strict sequence `held proposal -> independent approval -> one Timire claim -> worker recheck -> one recorded start`. Persisted authoritative `issued_grants` and `ClaimRecord` bound to digest, action, project, subject, target worker, authenticated claimant, approval epoch, and attempt. Added explicit unambiguous worker identity mapping, immutable dispatch payload validation (including proposal `action` and `target`), atomic start commit, zero side effects on denial, legitimate-claimant preservation on unrelated denied attempts, restart/quarantine/revocation/expiry between stages, and `verify_start_lineage()` invariant (`tests/v2/test_g1_dispatch_and_claims.py`). |
| **G2 — Preserve every decision** | **PASS** | Persisted monotonic `receipt_seq`, `attempt_seq`, `claim_seq`, and `order_seq` in `DurablePolicyStore`. Recreated evaluator over reopened snapshot preserves both earlier allow and later stale denial for the same `request_id`. Eliminated provisional allow receipts on failed approvals. Enforced identical redelivery deduplication, conflicting `receipt_id` rejection (`ReceiptConflictError`), deterministic equal-timestamp ordering `(occurrence_ts, receipt_seq, receipt_id)`, allowlisted `public_evidence`, `[REDACTED]` sentinel, concurrent writers, and degraded-persistence semantics (rolls back/blocks authority-increasing actions & starts while allowing emergency restrictions to take local effect with withheld `durable_ack=False` until explicit `reconcile_persistence`) (`tests/v2/test_g2_audit_continuity.py`). |
| **G3 — Exercise real contention within the offline model** | **PASS** | Retained sequential replay test and added barrier-synchronised multi-threaded contention tests with bounded timeouts over one shared `DurablePolicyStore` guarded internally by stdlib `threading.RLock` (zero sleeps, zero test-side locks). Ran 100 fresh rounds each of concurrent scheduler consumers (`100 wins, 100 denials, 100 claims, 0 missing/duplicate, 0 exceptions, 0 timeouts`) and concurrent worker deliveries (`100 wins, 100 denials, 100 starts, 100 side effects, 0 missing/duplicate, 0 exceptions, 0 timeouts`), plus distinct-request control, replay after restart, deterministic restriction-before-launch and launch-before-restriction ordering, and accidental disconnect job preservation (`tests/v2/test_g3_concurrency.py`). |
| **G4 — Make emergency recovery explicit** | **PASS** | Exercised 2 enrolled synthetic owner devices, 3 workers, lost-device revocation, unavailable hosted service, and unavailable scheduler. Persisted per-target `OutstandingOrder` across restarts and reconciled missed emergency orders on late reconnect even after fleet lockdown release. Enforced distinct single-use bound recovery scopes (`worker_resume`, `fleet_lockdown_release`, `publication_unfreeze`), blocked caller-flag scope widening (`SCOPE_WIDENING_DENIED`), invalidated pre-emergency grants/claims, blocked ordinary approvals during lockdown, proved both orders of worker/fleet recovery and restarts at every critical transition, rechecked all privileged action types, and modelled pre-approved local safety interlocks with synthetic telemetry (`tests/v2/test_g4_emergency_recovery.py`). |
| **G5 — Apply revised offline defaults** | **PASS** | Updated `policy-v2.json` (`schema_version: 2.1.0`), `policy-schema-v2.json` (Draft 2020-12), docs, matrix, ADR, and tests together. Enforced explicit policy compatibility validation rejecting `2.0.0`/malformed data (`PolicyCompatibilityError`). Applied all revised R1 settings (`60s` max auth age, `30s` non-SLA propagation target, `900s` grant & interact lifetime denying at expiry, `259200s`/72h runtime, `EUR 0.0` default spend requiring explicit scoped `BudgetApproval`, `<=2` GPUs and machine-specific CPU/memory via trusted fresh `CapacityProfile` without double-counting, arbitrary shell denied). Tested fake-clock boundaries below/at/above every limit, conservative clock rollback, delayed/isolated revocation reporting, capacity exhaustion, invalid numerics/profiles, and a simulated 47-hour experiment under a 900s launch grant (`tests/v2/test_g5_revised_defaults.py`). |
| **G6 — Verify, report and stop** | **PASS** | Verified allowed-path confinement, `jsonschema.Draft202012Validator` validation, stdlib-only import of `tools.v2_policy`, all 8 roles × 13 actions, zero skipped mandatory tests, zero new regressions, public-disclosure scan (`CLEAN`), clean-tree acceptance rerun at `22b95ca2b080fd448133fe0435c12c36bcf4ed2d`, separate evidence commit, branch-only push, and remote SHA verification. |

---

## 2. G0 Environment, Tooling & Expectation Table (Before vs After)

### 2.1 Environment and Tool Versions

- **Host Profile:** Isolated Linux CPU-only worktree, 24 CPU threads, 30 GiB RAM (~28 GiB available), low load (`0.20–0.35`), zero GPU use, zero production modifications.
- **Tool Versions:**
  - `git`: `2.43.0`
  - `python3`: `3.12.3`
  - Isolated disposable virtualenv packages (no host package changes): `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `fastapi 0.168.4`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`, `jsonschema 4.26.0`, `cryptography 51.0.1`, `PyJWT 2.15.1`

### 2.2 G0 Expectation Table & Safe Aggregate Before/After Evidence

| Baseline Probe | Baseline Behaviour (`41656eb7`) | Expected R1 Behaviour | Verified R1 Outcome (`22b95ca2`) |
| --- | --- | --- | --- |
| **1. Recovery sequence claims vs starts** | Ordinary grant minted during lockdown (`auth_during_lock_allowed=true`), then executed after recovery with **0 Timire claims and 1 start** (`consumed_grants=0`, `executed_grants=1`, `linked_claims_for_start=0`), and `resume_worker(..., clear_global_lockdown=True)` cleared global lockdown via caller flag. | Block ordinary approval during lockdown (`LOCKDOWN_ACTIVE`); reconcile missed stop order on reconnect; require distinct single-use `worker_resume` + `fleet_lockdown_release` (reject caller-flag widening); require new post-recovery approval + Timire claim + worker recheck (`linked_claims == starts`). | `auth_during_lock_allowed=false` (`LOCKDOWN_ACTIVE`), `worker_gamma` `job-3="stopped"` on reconnect, `consumed_grants=0`, `executed_grants=0`, `side_effects=0`; post-recovery flow requires fresh approval + Timire claim and passes `verify_start_lineage()`. |
| **2. Snapshot + fresh evaluator between two decisions on same `request_id` past freshness** | `_receipt_seq` reset to `0` on new `PolicyEvaluator`: both decisions emitted `rcpt-req-same-001-0001` (`receipt_id_collided=true`), silently dropping the stale denial (`persisted_count=1`, `persisted_decisions=["allow"]`, `returned_res2_matches_persisted=false`). | Persist monotonic `receipt_seq` and `attempt_seq` in `DurablePolicyStore` so fresh evaluator generates distinct IDs and preserves both earlier `allow` and later `deny`. | `rcpt-000001-req-same-001` (`allow`) and `rcpt-000002-req-same-001` (`deny`/`STALE_AUTHORISATION_STATE`); `receipt_id_collided=false`, `persisted_count=2`, `persisted_decisions=["allow", "deny"]`, `returned_res2_matches_persisted=true`. |
| **3. Failed approval (`authorise_proposal` TTL violation)** | Emitted provisional `allow` receipt (`rcpt-req-bad-ttl-0001`) followed by `deny` (`rcpt-req-bad-ttl-0002`) for a single failed approval. | Validate all approval invariants before emitting a single authoritative receipt matching the final decision (zero provisional `allow` receipts). | `returned_allowed=false` (`GRANT_TTL_EXCEEDS_POLICY`), `persisted_receipts_for_req=[["rcpt-000001-req-bad-ttl", "deny", "GRANT_TTL_EXCEEDS_POLICY"]]` (1 receipt, exact match). |
| **4. Original `test_competing_consumers_cannot_both_win`** | Called `consume_grant` twice sequentially in a single thread; proved only single-threaded sequential replay rejection, not real multi-threaded contention. | Retain sequential test AND add barrier-synchronised 2-thread contention tests over 100+ fresh rounds each for scheduler consumers and worker deliveries. | Sequential test retained; 100-round concurrent scheduler and 100-round concurrent worker contention suites both pass with 0 violations, 0 exceptions, 0 timeouts. |

---

## 3. Commands & Before/After Verification Results

| Check / Command | Baseline (`41656eb7`) | Clean-Tree R1 (`22b95ca2`) | Delta / Verification |
| --- | --- | --- | --- |
| `RIALU_TEST=1 python -m pytest tests/v2/ -q` | `37 passed` (`0.19s`, exit `0`) | `64 passed` (`0.48s`, exit `0`) | **+27 passed, 0 failed, 0 skipped.** |
| `RIALU_TEST=1 python -m pytest tests/ -q` *(unfiltered)* | `ERROR collecting tests/test_cc_wrapper.py` (`ModuleNotFoundError: No module named 'cc_wrapper'`, exit `2`) | Identical pre-existing collection error (`tests/test_cc_wrapper.py`, exit `2`) | Unchanged pre-existing collection issue; retained unfiltered result honestly. |
| `RIALU_TEST=1 python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py` | `439 passed, 6 failed` (`60.80s`, exit `1`) | `466 passed, 6 failed` (`58.18s`, exit `1`) | **+27 passed, 0 new failures, 0 regressions.** Exact same 6 pre-existing failure IDs below. |
| `jsonschema.Draft202012Validator(schema).validate(policy)` | `2.0.0` valid | `2.1.0` (`RIALU-000-R1`) valid (`PASS`) | Validated against updated Draft 2020-12 schema with `jsonschema 4.26.0`. |
| `/usr/bin/python3 -c "import tools.v2_policy as p; p.PolicyEvaluator()"` *(stdlib only)* | `rialu-v2-authority-policy 2.0.0` | `rialu-v2-authority-policy 2.1.0 RIALU-000-R1` | Confirmed zero third-party runtime dependencies in `tools/v2_policy/`. |

### Exact Pre-Existing Unrelated Failure Identities (Identical Before & After; Untouched)

1. `tests/test_export.py::test_export_usage_with_data` (`assert 0 == 1`, fixture CSV date outside current query window)
2. `tests/test_usage.py::test_import_csv_upserts` (`assert 0 == 2`, fixture CSV date outside current query window)
3. `tests/test_usage.py::test_usage_summary` (`assert 0 == 350000`, fixture CSV date outside current query window)
4. `tests/test_usage.py::test_usage_by_model` (`'claude-sonnet-4-20250514' in set()`, fixture CSV date outside current query window)
5. `tests/test_usage.py::test_usage_by_key` (`'test-key' in set()`, fixture CSV date outside current query window)
6. `tests/test_usage.py::test_usage_daily` (`'2026-03-22' in []`, fixture CSV date outside current query window)
- Plus pre-existing collection error: `tests/test_cc_wrapper.py` (`ModuleNotFoundError: No module named 'cc_wrapper'`).

---

## 4. Original-to-Revised Test Mapping (G6)

Every original RIALU-000 test in `tests/v2/test_policy_contract.py` was retained; where an old expectation conflicted with R1, both the new R1 denial and the corrected positive path are explicitly verified:

| Original Test (`3439ae5c` / `41656eb7`) | Conflict with R1 | Revised Test Coverage (`22b95ca2`) |
| --- | --- | --- |
| `_make_env` / `_sample_proposal` | Default `cost_eur=3.5` without `BudgetApproval`; workers lacked explicit `principal_id` and `CapacityProfile`. | Updated default `cost_eur=0.0` and registered worker `principal_id` + trusted fresh `CapacityProfile`. Positive spend without/with `BudgetApproval` and missing/invalid worker identity & capacity profiles are explicitly tested in `test_g1_dispatch_and_claims.py` and `test_g5_revised_defaults.py`. |
| `test_allowed_scoped_read_and_held_proposal_and_approved_dispatch_and_replay_denied` | Did not assert denial of direct execute without Timire claim. | Added explicit R1 denial (`MISSING_TIMIRE_CLAIM`) before Timire claim, then verified positive path (`consume_grant` -> `execute_on_worker` -> `verify_start_lineage()`). |
| `test_deny_expired_grant_and_wrong_project` | Tested expiry at `ttl+1` (`121s`) without asserting denial AT exact expiry (`120s`). | Verified denial AT exact expiry (`120s`, half-open `[issued_at, expires_at)`); full below/at/above matrix tested in `test_g5_revised_defaults.py`. |
| `test_any_material_edit_invalidates_approval` | Did not include `action` mutation; mutated `cost_eur` from `3.5` to `4.0`. | Added `{"action": "interact"}` mutation (10 total mutations) and mutated `cost_eur` from `0.0` to `1.0`. |
| `test_tampered_grant_digest_denied` | Tested tampered grant directly on worker without an earlier Timire claim. | Added legitimate Timire claim first so the worker reaches and asserts `GRANT_BINDING_TAMPERED` rather than failing earlier on `MISSING_TIMIRE_CLAIM`. |
| `test_revoked_or_lost_device_and_stale_auth_state_fail_closed` | Advanced clock `301s` for old `300s` authority age limit. | Updated staleness check to `61s` for R1's `60s` authority age limit (full `59/60/61` + rollback tests in `test_g5_revised_defaults.py`). |
| `test_deny_excessive_resource_requests_and_arbitrary_shell` | Treated `99999s` as excessive (R1 max is `259200s`), `cost_eur=99.0` as `RESOURCE_COST_EXCEEDED` rather than `BUDGET_APPROVAL_REQUIRED`, and checked CPU/mem against global static caps rather than per-machine `CapacityProfile`. | Updated runtime ceiling check to `259201s`, cost denial to `BUDGET_APPROVAL_REQUIRED` at `authorise`, and CPU/memory ceiling denials against per-machine `CapacityProfile` (while preserving `held` proposal non-authority). |
| `test_publication_controls_and_independent_freeze_check` | Minted `resume` grant without `recovery_scope`. | Added new denial for missing `recovery_scope` (`INVALID_RECOVERY_SCOPE`) and corrected positive path with `recovery_scope="publication_unfreeze"`. |
| `test_every_matrix_role_exercised_allowed_and_denied` | `coding_agent.execute` ran without a Timire claim. | Added new denial (`MISSING_TIMIRE_CLAIM`) for unclaimed `coding_agent.execute` and corrected positive path via `consume_grant` -> bounded `execute`. |
| `test_two_owner_devices_absent_hosted_and_scheduler_disconnected_worker_and_recovery` | Authorised an ordinary grant during lockdown, executed it directly without Timire after resume, and cleared fleet lockdown via `clear_global_lockdown=True` on `resume_worker`. | Added new denials for lockdown approval (`LOCKDOWN_ACTIVE`) and caller-flag widening (`SCOPE_WIDENING_DENIED`); verified corrected positive path with missed-order reconciliation, separate `worker_resume` + `fleet_lockdown_release`, and post-recovery fresh approval -> Timire claim -> worker execute. |

---

## 5. Gate G3 Contention Evidence

**Concurrency Boundary Tested:** In-process multi-threaded contention (`threading.Thread` + `threading.Barrier(2)` + `5.0s` bounded join timeout) over one shared `DurablePolicyStore` synchronised internally by stdlib `threading.RLock`. Zero network calls, zero subprocesses, zero sleep-based synchronisation, zero test-side locks around calls.

| Contention Suite | Rounds | Participants / Round | Wins | Denials | Claims / Starts | Side Effects | Missing / Duplicate Events | Exceptions | Timeouts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Concurrent scheduler consumers (`consume_grant`) | 100 | 2 | 100 | 100 | 100 claims | N/A | 0 | 0 | 0 |
| Concurrent worker deliveries (`execute_on_worker`) | 100 | 2 | 100 | 100 | 100 starts | 100 | 0 | 0 | 0 |

Additional G3 checks verified:
- Distinct-request control: 2 concurrent distinct approvals both claim and start cleanly (`2 wins, 0 denials, 2 starts, 2 side effects`).
- State reconstruction replay check: `simulate_restart()` + fresh `PolicyEvaluator` denies replayed consume and execute with zero extra side effects.
- Deterministic restriction-vs-launch ordering (`threading.Event`):
  - Restriction before launch -> launch denied (`LOCKDOWN_ACTIVE`, `0` side effects).
  - Launch before emergency stop -> launch succeeds (`1` side effect), stop halts job (`running_jobs[run] == "stopped"`, worker quarantined).
- Accidental disconnect preserves running job (`running_jobs["run-a"] == "running"`).

---

## 6. Changed Files & Scope Verification

- **Implementation commit (`22b95ca2b080fd448133fe0435c12c36bcf4ed2d`):**
  - `docs/v2/contracts/policy-schema-v2.json`
  - `docs/v2/contracts/policy-v2.json`
  - `docs/v2/authority-matrix.md`
  - `docs/v2/adr-000-trust-architecture.md`
  - `docs/v2/architecture.md`
  - `docs/v2/trust-boundaries.md`
  - `docs/v2/traceability.md`
  - `tools/v2_policy/__init__.py`
  - `tools/v2_policy/models.py`
  - `tools/v2_policy/store.py`
  - `tools/v2_policy/evaluator.py`
  - `tests/v2/test_policy_contract.py`
  - `tests/v2/test_g1_dispatch_and_claims.py`
  - `tests/v2/test_g2_audit_continuity.py`
  - `tests/v2/test_g3_concurrency.py`
  - `tests/v2/test_g4_emergency_recovery.py`
  - `tests/v2/test_g5_revised_defaults.py`
  - `briefs/RIALU-000-R1.md` (`**Status:**` flipped `ready` -> `done`)
- **Separate evidence commit (this commit):**
  - `reports/v2/RIALU-000-R1/report.md`
  - `reports/v2/RIALU-000-R1/summary.json`
- **Untouched:** `docs/rialu-prd-v2.md`, `briefs/RIALU-000.md`, `briefs/RIALU-001.md`..`RIALU-010.md`, `reports/v2/RIALU-000/report.md`, production application files, database migrations, agents, and deployment configuration.

---

## 7. Explicit Limitations

1. **Offline model only:** Binding integrity uses deterministic canonical SHA-256 checks rather than live asymmetric signatures, hardware keys, or mTLS certificates.
2. **In-process concurrency boundary:** G3 proves thread-safe atomicity inside one Python process sharing one `DurablePolicyStore` (`threading.RLock`). It does **not** prove distributed consensus, multi-host locking, or cross-process contention.
3. **Offline persistence boundary:** `DurablePolicyStore` uses in-memory snapshots plus optional temp-file + `os.replace` writes in disposable storage. It does **not** claim OS/kernel/power-loss filesystem crash durability or distributed WAL replication.
4. **No live SLA claim:** The `30s` revocation propagation value is modelled strictly as a target with honest delayed/isolated reporting (`live_sla_claimed = false`).
5. **No real hardware thresholds:** Local safety interlocks use dimensionless synthetic telemetry metrics only; real thermal or power thresholds are deliberately unselected and require explicit owner approval before live use.
6. **Legacy hosted machine-authority routes remain active in v1:** Untouched per brief scope; remain a hard release blocker for v2 cutover (ADR-004).

---

## 8. Rollback Procedure

1. To revert the evidence and implementation commits on `dev/v2.0-rialu-000-r1`: `git reset --hard 41656eb7551982f2c670ab9eac8bd67f6fd98980` (or revert both commits individually).
2. To discard the branch entirely: remove the isolated worktree and delete `dev/v2.0-rialu-000-r1`.
3. Production impact: **None** — zero production code, services, databases, secrets, or configs were altered.

---

## 9. Decisions Requiring Owner Review

1. Confirm acceptance of the revised R1 offline contract (`policy-v2.json` `2.1.0`) and ADR-001 through ADR-007.
2. Confirm the revised default thresholds (`60s` authority age, `30s` propagation target, `900s` grant & interact lifetime, `72h` max runtime, `EUR 0` default spend with scoped `BudgetApproval`, `<=2` GPUs per machine bounded by capacity profile).
3. Record formal owner review verdict (`ACCEPTED` or `REVISION_REQUESTED`) for RIALU-000-R1 before authorising `RIALU-001` or any downstream live boundary work.
4. Separately decide real hardware safety interlock thresholds, Private Control Plane hosting placement, concrete device/user step-up auth mechanism, and legacy MCP write compatibility policy prior to RIALU-004 / RIALU-008.
