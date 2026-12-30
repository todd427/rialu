# RIALU-000-R4 — Complete Finding, Probe, Historical Reconciliation & Traceability Matrix

**Tested Implementation SHA:** `0011885f133f88ad328e459ddd9ed1546adce276` (`tree e00bf5acda82529e1c82fc70e0d00049cd0ba19e`)
**Policy Contract:** `docs/v2/contracts/policy-v2.json` (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`)
**Author Engineering Status:** `PASS_AUTHOR_ENGINEERING` *(fresh independent non-author R4 review & explicit owner acceptance required; zero self-certification)*

---

## Part A — Independent R3 Review Findings (`REV-R3-01`..`REV-R3-05`, All 9 Frozen RED Probes -> 9/9 GREEN)

| Finding ID | Sev | Linked `SEC-R1` / `REV-R2` | Frozen R3 Probe (`tests/r3_review/red_findings_r3_review.py`, Untouched) | G0 (`be4359a4`) | R4 (`0011885f`) | R4 Source & New Verification Evidence |
| --- | --- | --- | --- | :---: | :---: | --- |
| **REV-R3-01a** | High | `SEC-R1-06`, `15`, `REV-R2-07b` | `test_rev_r3_01a_complete_run_must_reject_unauthenticated_and_post_revocation_call` | FAILED | **PASSED** | `evaluator.py:complete_run()` requires valid non-revoked bound `worker_principal` (zero implicit public helper bypass); denies with audit receipt & preserves allocations (`test_r4_rev_r3_01_*`, `test_r4_race_100_rounds_complete_run_vs_revoke_principal_alternated`). |
| **REV-R3-01b** | High | `SEC-R1-06`, `REV-R2-07b` | `test_rev_r3_01b_complete_run_must_require_matching_attempt_id` | FAILED | **PASSED** | `evaluator.py:complete_run()` requires valid non-empty `attempt_id` matching `exec_rec`, `run_rec`, and `claim` (`INVALID_ATTEMPT_ID` / `ATTEMPT_ID_BINDING_MISMATCH`). |
| **REV-R3-01c** | High | `SEC-R1-06`, `15` | `test_rev_r3_01c_complete_run_must_reject_cross_executor_role_completion` | FAILED | **PASSED** | `evaluator.py:complete_run()` enforces `worker_principal.role == exec_rec["executor_role"] == claim.executor_role` (`EXECUTOR_ROLE_MISMATCH` blocks both `coding_agent -> worker` and `worker -> coding_agent`). |
| **REV-R3-01d** | High | `SEC-R1-06`, `14` | `test_rev_r3_01d_complete_run_must_reject_clock_rollback_and_lineage_detect_inverted_terminal` | FAILED | **PASSED** | `evaluator.py:complete_run()` rejects clock rollback (`now < last_observed_ts`, `now < executed_at`, `now < latest_ts`) and terminal order violations; `store.py:verify_start_lineage()` verifies terminal timestamps (`>= executed_at`), identity/role/source, receipt linkage, and released allocations. |
| **REV-R3-01e** | High | `SEC-R1-06`, `14` | `test_rev_r3_01e_complete_run_must_emit_audit_receipt` | FAILED | **PASSED** | `evaluator.py:complete_run()` emits allow receipt (`RUN_COMPLETED`) on completion, deny receipt on every rejected call, and rolls back state/allocations + buffers `PERSISTENCE_WRITE_FAILED` reconciliation evidence on write failure (`test_r4_rev_r3_01_completion_write_failure_*`, `test_r4_race_100_rounds_complete_run_persistence_failure_and_restart_recovery`). |
| **REV-R3-02** | Medium | `SEC-R1-18` | Reproduced raw `563/565` & truncated `indep_02..06` at G0 | RED/TRUNC | **CLOSED (579/579 GREEN)** | Restored all 23 omitted malformed-numeric cases, exact post-restart budget positive `p2_fit`, branch state/reason/resource/side-effect checks, and alternated non-vacuous races in `test_rialu_000_r3_r2_review_regression.py` + `test_rialu_000_r3_races.py`; narrowly reconciled active historical setup in `tests/r2_review/test_r2_independent_verification.py` (see Part B below). Raw unfiltered `pytest tests/` is **579 passed, 0 failed, 0 skipped**. |
| **REV-R3-03** | Medium | `SEC-R1-07`, `09` | `test_rev_r3_03_reconcile_uncertain_claim_must_not_release_capacity_while_reconciliation_required` | FAILED | **PASSED** | `evaluator.py:reconcile_uncertain_claim()` denies `confirmed_not_started=True` with `RECONCILIATION_REQUIRED` while `store.reconciliation_required` is `True`, retaining capacity/claim/proof until verified `reconcile_persistence()` (`test_r4_rev_r3_03_*`, `test_r4_race_100_rounds_reconcile_uncertain_claim_vs_reconcile_persistence_alternated`). |
| **REV-R3-04** | Low | `SEC-R1-01`, `03` | `test_rev_r3_04_approve_safety_interlock_must_fail_closed_on_owner_none_confirmation` | FAILED | **PASSED** | Guarded `approve_safety_interlock()`, `_build_receipt()`, `_persistence_failure_result()`, `_check_principal_identity_and_signal()`, `_check_device_identity()`, and `_verify_owner_confirmation()` against malformed confirmation objects/owners/devices/numerics (`test_r4_rev_r3_04_*`). |
| **REV-R3-05a** | Low | `SEC-R1-03` | `test_rev_r3_05a_direct_owner_attached_confirmation_must_match_acting_device` | FAILED | **PASSED** | `_verify_owner_confirmation()` enforces unambiguous owner `principal_id` & device `device_id` match when direct `owner + device` attaches `OwnerConfirmation` (`OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH`); documented no-proof direct owner+device path preserved (`test_r4_rev_r3_05a_*`). |
| **REV-R3-05b** | Low | `SEC-R1-16` | `test_rev_r3_05b_validate_policy_data_must_reject_unexpected_nested_section_keys` | FAILED | **PASSED** | `validate_policy_data()` enforces strict recursive `_require_exact_keys` / `_require_allowed_keys` across all 14 nested sections mirroring Draft 2020-12 `additionalProperties: false`; contract bumped to `2.4.0` (`RIALU-000-R4`), rejecting `2.0.0`–`2.3.0` (`test_r4_rev_r3_05b_*`). |
| **REV-R3-05c** | Low | `SEC-R1-03`, `16` | Doc & dead-code audit (`canonical_direct_emergency_operation`, `(R2)` docstring) | OPEN | **CLOSED** | Wired `canonical_direct_emergency_operation` into `issue_direct_emergency()` strictly for optional direct `owner + device` confirmation (`allow_private_verifier_with_confirmation=False` preserved — zero new emergency authority); updated stale `(R2)` docstrings and docs to R4 / `2.4.0` (`test_r4_rev_r3_05c_*`). |

---

## Part B — Complete Before/After Historical Test & Assertion Reconciliation Mapping (`REV-R3-02`)

Originals remain preserved byte-for-byte in Git history at pinned commits `f86d93ef727f4779fda0b37eb362bd29c6d4491b` (R2 review) and `be4359a4b792cb8350877a5acd97452d7c7a894d` (R3 review). Frozen files `tests/r2_review/red_findings_r2_review.py` and `tests/r3_review/*` are byte-for-byte untouched in this branch (`git diff be4359a4` empty).

| File / Test Function | Before (at `be4359a4`) | After (at `0011885f`) | Exact Reason & Non-Weakening Proof |
| --- | --- | --- | --- |
| `tests/r2_review/test_r2_independent_verification.py::test_r2_review_worker_self_containment_vs_owner_and_fleet_denials` | Setup omitted `bound_run_id` at `authorise_proposal`, passed `run_id="run-rev-w1"` at `execute_on_worker` -> failed `RUN_ID_BINDING_MISMATCH`. | Narrowly added `bound_run_id="run-rev-w1"` to `authorise_proposal`. | Setup aligned to `2.3.0+` approval-time `run_id` binding; 100% of original assertions untouched. |
| `tests/r2_review/test_r2_independent_verification.py::test_r2_review_cross_project_cross_role_and_file_backed_restart` | Setup omitted `bound_run_id` for `cod_g`. | Narrowly added `bound_run_id="run-cod-rev"` to `authorise_proposal`. | Setup aligned to valid `2.4.0` approval binding; 100% of original assertions untouched. |
| `tests/r2_review/test_r2_independent_verification.py::test_r2_review_100_rounds_concurrent_execute_vs_mark_launch_uncertain` | Setup omitted `bound_run_id` -> `execute_on_worker` always failed `RUN_ID_BINDING_MISMATCH` (vacuous 0/100 exec wins). | Added `bound_run_id=f"run-ur-{i}"`, alternated thread start (`i % 2`), and added non-vacuity assertion `exec_wins > 0 and unc_wins > 0`. | Eliminated vacuous victory; strengthened with genuine dual-winner contention. |
| `tests/r2_review/test_r2_independent_verification.py::test_r2_review_100_rounds_concurrent_reconnect_and_resume_recovery_race` | Setup omitted `bound_run_id` -> failed `RUN_ID_BINDING_MISMATCH`. | Added `bound_run_id=f"run-rr-{i}"`, alternated thread start (`i % 2`), and added `res_ok > 0 and res_deny > 0`. | Setup aligned to valid approval binding; strengthened with dual-outcome check. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_indep_02_*` | Checked only 6 of 29 malformed numeric cases (dropped 23 cases). | Restored ALL 29 cases (10 `ResourceLimits` + 9 `approve_budget` + 6 `approve_safety_interlock` + 4 `CapacityProfile`). | 100% parity restored with original `test_r2_independent_verification.py`. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_indep_03_*` | Omitted post-restart exact budget-boundary positive `p2_fit` (`7.0 + 3.0 == 10.0`). | Restored exact `p2_fit` positive control assertion. | 100% parity restored. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_indep_04_*` | Omitted `denials[0].reason_code == "RESOURCE_COST_EXCEEDED"` and alternated start. | Restored reason assertion + alternated `i % 2` + `wins_a > 0 and wins_b > 0`. | Full assertions + non-vacuous dual wins restored. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_indep_05_*` | Omitted branch `claim.state`/`launch_uncertain`/`reason_code`/`execution_side_effects` checks and alternated start (`0/100` exec wins). | Restored all branch assertions + alternated `i % 2` + `exec_wins > 0 and unc_wins > 0`. | Full assertions + genuine eligible dual contention restored. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_indep_06_*` | Omitted `dev-laptop-02 in revoked_devices`, `reserved_resources == {}`, denial `reason_code`, and alternated start. | Restored all omitted assertions + alternated `i % 2` + `consume_first > 0 and revoke_first > 0`. | 100% parity + dual ordering restored. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_indep_07_*` | Omitted denial `reason_code` and alternated start. | Restored `reason_code` check + alternated `i % 2` + `res_ok > 0 and res_deny > 0`. | 100% parity + dual ordering restored. |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py::test_r3_reg_rev_r2_07b_*` | Tested wrong-worker `complete_run` without principal only. | Retained original check AND added authenticated wrong-worker check (`worker_principal=p["worker_beta"], attempt_id=att_id`). | Strictly stronger coverage under `2.4.0`. |
| `tests/v2/test_rialu_000_r3_races.py` (6 tests, 600 rounds) | Fixed `t0.start(); t1.start()` order without dual-ordering check. | Alternated `i % 2` thread start order + verified both allowed orderings exercised across all 600 rounds. | Proves genuine eligible contention across all 6 author races. |
| `tests/v2/test_g5_revised_defaults.py` (`431`, `532`) & `test_rialu_000_r2_security_findings.py` (`493`) | Unauthenticated `complete_run(worker_alias=..., run_id=...)` (and stale 47h sync at `532`). | Updated callers strictly with proven valid `worker_principal=p["worker_alpha"]`, matching `attempt_id`, and `_refresh_all(ev, clock)` after 47h simulated elapsed time. | Required by `2.4.0` `REV-R3-01`; zero assertions weakened. |
| `tests/v2/test_policy_contract.py` (`175`) & `test_rialu_000_r3_canonical_authority_and_lineage.py` (`485`) | Asserted `2.3.0 / RIALU-000-R3` and rejected `2.0.0..2.2.0`. | Updated to `2.4.0 / RIALU-000-R4` and extended rejection list to include `2.3.0` / `2.3.9`. | Reflects versioned `2.4.0` contract. |

---

## Part C — All 20 `REV-R2-01`..`08` Subfindings & All 18 `SEC-R1-01`..`18` Findings Traceability on `2.4.0` (`0011885f`)

### C.1 — All 20 `REV-R2` Subfindings

| Subfinding | Disposition on `0011885f` (`2.4.0`) | Evidence |
| --- | --- | --- |
| `REV-R2-01a`, `01b`, `01c`, `01d`, `01e` | **CLOSED_IN_OFFLINE_MODEL** | `test_rialu_000_r3_r2_review_regression.py` (5/5), `compat_r2_historical_r3.py` (`01d`), `test_r3_independent_verification.py`, `test_r4_rev_r3_04_*` / `05a_*` |
| `REV-R2-02a`, `02b`, `02c`, `02d` | **CLOSED_IN_OFFLINE_MODEL** | `test_rialu_000_r3_r2_review_regression.py` (4/4), `compat_r2_historical_r3.py` (`02a`, `02b`), `test_r3_independent_verification.py`, `test_rialu_000_r3_races.py` |
| `REV-R2-03a`, `03b`, `03c`, `03d` | **CLOSED_IN_OFFLINE_MODEL** | `test_rialu_000_r3_r2_review_regression.py` (4/4), `test_r3_independent_verification.py`, `test_r4_rev_r3_01_*` (now including full completion & terminal lineage) |
| `REV-R2-04` | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_rev_r2_04_*`, `test_r3_indep_full_*`, `test_r3_race_100_rounds_budget_consume_vs_approver_device_revocation` |
| `REV-R2-05` | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_rev_r2_05_*`, `test_r3_indep_race_100_publisher_*`, `test_r3_race_100_rounds_publisher_export_*` |
| `REV-R2-06` | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_rev_r2_06_*`, `test_r3_race_100_rounds_emergency_recovery_and_degraded_revocation_ack` |
| `REV-R2-07a` | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_rev_r2_07a_*`, `test_r3_indep_race_100_reconnect_vs_resume_with_alternated_order` |
| `REV-R2-07b` | **CLOSED_IN_OFFLINE_MODEL** *(completion gap fully closed in R4)* | `test_r3_reg_rev_r2_07b_*`, `compat_r2_historical_r3.py` (`07b`), `red_findings_r3_review.py` (`01a..e` 5/5 GREEN), `test_r4_rev_r3_01_*`, `test_r4_race_100_rounds_complete_run_*` |
| `REV-R2-08a`, `08b` | **CLOSED_IN_OFFLINE_MODEL** *(nested schema gap fully closed in R4)* | `test_r3_reg_rev_r2_08a/b_*`, `compat_r2_historical_r3.py` (`08b`), `red_findings_r3_review.py` (`05b` GREEN), `test_r4_rev_r3_05b_*` |

### C.2 — All 18 `SEC-R1-01`..`SEC-R1-18` Findings

| `SEC-R1` ID | R3-REVIEW Status (`49bcb789`) | R4 Status (`0011885f`, `2.4.0`) | Evidence |
| --- | --- | --- | --- |
| `SEC-R1-01` | CLOSED_IN_OFFLINE_MODEL *(Low note `REV-R3-04`)* | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_01*`, `test_rev_r3_04_*` (GREEN), `test_r4_rev_r3_04_*` |
| `SEC-R1-02` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_02*`, `test_r2_review_worker_self_containment_*`, `test_r3_indep_direct_owner_*` |
| `SEC-R1-03` | CLOSED_WITH_LOW_NOTES (`REV-R3-04`, `05a`) | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_03*`, `test_rev_r3_04_*` & `05a_*` (GREEN), `test_r4_rev_r3_04_*`, `05a_*`, `05c_*` |
| `SEC-R1-04` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_04*`, `test_r3_proof_expiry_all_three_epochs_*` |
| `SEC-R1-05` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_05*`, `test_r3_reg_rev_r2_05_*`, `test_r3_indep_race_100_publisher_*` |
| `SEC-R1-06` | PARTIAL (`REV-R3-01` High) | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_06*`, `test_rev_r3_01a..e` (5/5 GREEN), `test_r4_rev_r3_01_*`, `test_r4_race_100_rounds_complete_run_*` |
| `SEC-R1-07` | PARTIAL (`REV-R3-03` Medium) | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_07*`, `test_rev_r3_03_*` (GREEN), `test_r4_rev_r3_03_*`, `test_r4_race_100_rounds_reconcile_uncertain_claim_*` |
| `SEC-R1-08` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_08*`, `test_r3_indep_race_100_consume_vs_revoke_*` |
| `SEC-R1-09` | CLOSED_IN_OFFLINE_MODEL *(linked `REV-R3-03`)* | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_09*`, `test_r3_reg_rev_r2_06_*`, `test_r4_rev_r3_01_completion_write_failure_*`, `test_r4_rev_r3_03_*` |
| `SEC-R1-10` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_10*`, `test_r3_reg_rev_r2_08a_*` |
| `SEC-R1-11` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_11*`, `store.py:buffer_pending_audit_receipt()` atomic under `_lock` |
| `SEC-R1-12` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_12*`, `test_r3_reg_rev_r2_04_*`, `test_r3_reg_indep_03_*` (with restored `p2_fit`) |
| `SEC-R1-13` | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_13*`, `test_r3_reg_rev_r2_07a_*`, `test_r3_indep_race_100_reconnect_vs_resume_*` |
| `SEC-R1-14` | CLOSED_IN_OFFLINE_MODEL *(linked `REV-R3-01d`)* | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_14*`, `test_rev_r3_01d_*` (GREEN), `test_r4_rev_r3_01_completion_clock_rollback_*` |
| `SEC-R1-15` | CLOSED_IN_OFFLINE_MODEL *(linked `REV-R3-01c`)* | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_15*`, `test_rev_r3_01c_*` (GREEN), `test_r4_rev_r3_01_completion_rejects_*` |
| `SEC-R1-16` | CLOSED_WITH_LOW_NOTE (`REV-R3-05b`) | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_16*`, `test_rev_r3_05b_*` (GREEN), `test_r4_rev_r3_05b_*` (recursive strict `2.4.0` parity) |
| `SEC-R1-17` | CLOSED_IN_MODEL_WITH_FOLLOW_ON | **CLOSED_IN_OFFLINE_MODEL_WITH_FOLLOW_ON** | `test_sec_r1_17*`, `test_r4_rev_r3_01_*`; distributed UUIDv7 receipt IDs remain deferred to `RIALU-008` / `RIALU-SEC-001` |
| `SEC-R1-18` | PARTIAL (`REV-R3-02` Medium) | **CLOSED_IN_OFFLINE_MODEL** | Raw unfiltered `pytest tests/` **579/579 GREEN**; all omitted checks restored; 2,000+ alternated race rounds verified |
