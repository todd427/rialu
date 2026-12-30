# RIALU-000-R5 — Per-Finding Closure & Complete `SEC-R1` / `REV-R2` / `REV-R3` / `REV-R4` Traceability Matrix

**Tested Implementation SHA:** `b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc` (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`)
**Policy Contract:** `docs/v2/contracts/policy-v2.json` (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`, `IMPLEMENTATION_REVISION: RIALU-000-R5`)
**Author Engineering Status:** **`PASS_ENGINEERING`** *(bounded offline author milestone only; independent Iris R5 review parked pending explicit owner release; zero self-certification)*

---

## Part A — Independent R4 Review Findings (`REV-R4-01`..`REV-R4-05`, All 9 Frozen R4 RED Probes -> 9/9 GREEN)

| Finding ID | Sev | Linked `SEC-R1` / `REV-R3` | Frozen R4 RED Probe (`tests/r4_review/red_findings_r4_review.py`, Untouched) | G0 (`552dc99d`) | R5 (`b04a10ef`) | R5 Implementation & Verification Evidence |
| --- | :---: | --- | --- | :---: | :---: | --- |
| **REV-R4-01a** | Medium | `SEC-R1-06`, `15`, `REV-R3-01` | `test_rev_r4_01a_complete_run_must_reject_peer_coding_agent_on_same_worker` | FAILED | **PASSED** | `store.py:mark_grant_executed()` & `record_run_event()` persist immutable `executed_by`; `evaluator.py:complete_run()` enforces `worker_principal.principal_id == exec_rec["executed_by"]` (`EXECUTOR_PRINCIPAL_MISMATCH`), verified in `test_r5_rev_r4_01_*` and `test_r5_race_100_peer_vs_owner_coding_agent_complete_run_alternated`. |
| **REV-R4-01b** | Medium | `SEC-R1-06`, `15`, `REV-R3-01` | `test_rev_r4_01b_peer_coding_agent_must_not_complete_revoked_agent_run_and_lineage_must_match_started_actor` | FAILED | **PASSED** | Peer `coding_agent` cannot bypass revocation of starting `coding_agent`; `store.py:verify_start_lineage()` verifies `executed_by` immutability across `executed_grants`/`runs`/`started` events and requires `completed_by == executed_by`; verified in `test_r5_rev_r4_01_revoked_starter_*` & `test_r5_race_100_coding_agent_complete_vs_revoke_and_peer_denial_alternated`. |
| **REV-R4-02a** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_02a_direct_emergency_stop_under_clock_rollback_must_preserve_monotonic_start_lineage` | FAILED | **PASSED** | `evaluator.py` separates `_observe_raw_clock()` from `_monotonic_event_ts(min_ts=_run_monotonic_floor(...))`; `issue_direct_emergency(action="stop")` succeeds monotonically under rollback (`terminal_ts >= executed_at`), links genuine `allowed_stop` receipt, and blocks `refresh_auth_state()` & authority-increasing actions under rollback (`test_r5_rev_r4_02_*`). |
| **REV-R4-02b** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_02b_worker_reconnect_order_reconciliation_under_clock_rollback_must_preserve_start_lineage` | FAILED | **PASSED** | `evaluator.py:worker_reconnect()` reconciles outstanding stop orders under rollback with monotonic `effective_now >= executed_at`, links genuine `RECONNECT_RECONCILED_QUARANTINE` receipt, and NEVER refreshes `worker.last_auth_sync_ts` under rollback (`test_r5_rev_r4_02_*`, `test_r5_race_100_reconnect_order_reconciliation_under_rollback_vs_complete_alternated`). |
| **REV-R4-03a** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_03a_verify_start_lineage_must_reject_start_receipt_substituted_as_completion_receipt` | FAILED | **PASSED** | `store.py:verify_start_lineage()` verifies `decision == "allow"`, `action == "execute"`, `reason_code == "RUN_COMPLETED"`, `disposition == f"completed_{state}"`, `grant_id`/`claim_id`/`run_id`/`attempt_id`, `actor_id`/`actor_role`, `target_alias`, monotonic `occurrence_ts`, and `public_evidence.final_state` (plus matching genuine terminal receipt checks on `direct_emergency`, `emergency_order_reconciliation`, `safety_interlock`), rejecting START receipt substitution (`test_r5_rev_r4_03_*`). |
| **REV-R4-03b** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_03b_verify_start_lineage_must_reject_pending_deny_receipt_as_completion_receipt` | FAILED | **PASSED** | `store.py:verify_start_lineage()` rejects any uncommitted receipt present only in `pending_audit_reconciliation` (including buffered `PERSISTENCE_WRITE_FAILED` DENY receipts) as well as persisted DENY receipts (`test_r5_rev_r4_03_*`). |
| **REV-R4-03c** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_03c_verify_start_lineage_must_reject_missing_terminal_ts_on_terminal_run` | FAILED | **PASSED** | `store.py:verify_start_lineage()` mandates presence, finite non-boolean numeric type (`is_valid_number_value`), and exact match of `terminal_ts` on every terminal run (`test_r5_rev_r4_03_*`). |
| **REV-R4-04** | Low | `SEC-R1-16`, `REV-R3-05b` | `test_rev_r4_04_validate_policy_data_must_enforce_schema_const_security_ceilings` | FAILED | **PASSED** | `evaluator.py:validate_policy_data()` enforces all 6 normative Draft 2020-12 `const` ceilings (`60, 30, 900, 900, 259200, 2`) plus `is_valid_int_value` on `max_claims_per_grant`/`max_starts_per_grant`, rejecting widened/narrowed/bool/float/str/None/NaN/Inf values (`test_r5_rev_r4_04_*`). |
| **REV-R4-05** | Low | `SEC-R1-01`, `03`, `REV-R3-04` | `test_rev_r4_05_public_methods_must_fail_closed_with_audit_on_malformed_principal_projects_budget_and_targets` | FAILED | **PASSED** | Pre-validation `isinstance` / `_has_project_scope()` guards in `evaluator.py` & `models.py` ensure malformed `principal`, `assigned_projects`, `budget_approval`, and `target_workers` return audited fail-closed denials with zero unhandled `AttributeError`/`TypeError` and zero side effects (`test_r5_rev_r4_05_*`). |

---

## Part B — Preserved Prior `REV-R3-01`..`05` (9/9 Frozen R3 Probes) & `REV-R2-01`..`08` (20 Subfindings) Traceability

| Prior Suite / Register | R5 Result on `b04a10ef` | Preserved Evidence & Notes |
| --- | :---: | --- |
| **REV-R3-01a..e, 03, 04, 05a, 05b** (`tests/r3_review/red_findings_r3_review.py`) | **9/9 PASSED** | Byte-for-byte untouched; all 9 frozen R3 probes remain GREEN alongside the 9 newly-GREEN frozen R4 probes (`18/18` combined frozen R3+R4 probes GREEN). |
| **REV-R3-02** (Full unfiltered suite & restored 23 numerics / `p2_fit` / branch checks / races) | **597/597 GREEN** | Zero skipped/xfail/suppressed; all 135 `tests/v2/`, 7 reconciled `r2_review`, 10 untouched `r3_review`, 14 untouched `r4_regression`, 8 untouched `r4_review`, and 10 new `r5_regression` pass unfiltered. |
| **REV-R3-05c** (Emergency canonical binding & doc consistency) | **CLOSED_IN_OFFLINE_MODEL** | `canonical_direct_emergency_operation` preserved with `allow_private_verifier_with_confirmation=False` and now strictly validates `target_workers`. |
| **REV-R2-01a..e, 02a..d, 03a..d, 04, 05, 06, 07a, 07b, 08a, 08b** (All 20 subfindings) | **CLOSED_IN_OFFLINE_MODEL** | Untouched `tests/r3_review/compat_r2_historical_r3.py` (`8/8`), `tests/v2/test_rialu_000_r3_r2_review_regression.py` (`27/27`), `tests/r2_review/test_r2_independent_verification.py` (`7/7`), and explicit untouched `tests/r2_review/red_findings_r2_review.py` (`15/20`, same 5 obsolete R2 setup fixtures `01d, 02a, 02b, 07b, 08b`). |

---

## Part C — Complete `SEC-R1-01`..`SEC-R1-18` Traceability on R5 (`b04a10ef`, Contract `2.4.0`, Revision `RIALU-000-R5`)

| `SEC-R1` ID | R4-REVIEW Status (`0011885f`) | R5 Author Status (`b04a10ef`) | Evidence |
| --- | --- | --- | --- |
| **SEC-R1-01** | CLOSED_IN_OFFLINE_MODEL_WITH_LOW_NOTE (`REV-R4-05`) | **CLOSED_IN_OFFLINE_MODEL** *(pending independent review)* | `test_sec_r1_01*`, `test_rev_r3_04_*` (GREEN), `test_rev_r4_05_*` (GREEN), `test_r5_rev_r4_05_*` |
| **SEC-R1-02** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_02*`, `test_r2_review_worker_self_containment_*`, `test_r4_indep_authenticated_completion_*` |
| **SEC-R1-03** | CLOSED_IN_OFFLINE_MODEL_WITH_LOW_NOTE (`REV-R4-05`) | **CLOSED_IN_OFFLINE_MODEL** *(pending independent review)* | `test_sec_r1_03*`, `test_rev_r3_04_*` & `05a_*` (GREEN), `test_rev_r4_05_*` (GREEN), `test_r5_rev_r4_05_*` |
| **SEC-R1-04** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_04*`, `test_r3_proof_expiry_all_three_epochs_*` |
| **SEC-R1-05** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_05*`, `test_r4_indep_budget_publication_freeze_*`, `test_r3_indep_race_100_publisher_*` |
| **SEC-R1-06** | PARTIAL — REVISION_REQUIRED (`REV-R4-01`, `02`, `03` Medium) | **CLOSED_IN_OFFLINE_MODEL** *(pending independent review)* | `test_rev_r3_01a..e` (5/5 GREEN), `test_rev_r4_01a/b`, `02a/b`, `03a/b/c` (7/7 GREEN), `test_r5_rev_r4_01..03_*`, `test_r5_race_100_*` (`400` rounds) |
| **SEC-R1-07** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_rev_r3_03_*` (GREEN), `test_r4_indep_degraded_uncertain_claim_*` |
| **SEC-R1-08** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_08*`, `test_r4_indep_race_100_coding_agent_*`, `test_r5_race_100_coding_agent_complete_vs_revoke_*` |
| **SEC-R1-09** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_r4_rev_r3_01_completion_write_failure_*`, `test_r5_rev_r4_01_revoked_starter_*`, `test_r5_rev_r4_02_*` |
| **SEC-R1-10** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_10*`, `test_r3_reg_rev_r2_08a_*` |
| **SEC-R1-11** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `store.py:buffer_pending_audit_receipt()` atomic under `_lock` |
| **SEC-R1-12** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_indep_03_*` (restored `p2_fit`), `test_r4_indep_budget_publication_freeze_*` |
| **SEC-R1-13** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_rev_r2_07a_*`, `test_r3_indep_race_100_reconnect_vs_resume_*`, `test_r5_race_100_reconnect_order_reconciliation_*` |
| **SEC-R1-14** | PARTIAL — REVISION_REQUIRED (`REV-R4-02`, `03` Medium) | **CLOSED_IN_OFFLINE_MODEL** *(pending independent review)* | `test_rev_r4_02a/b`, `03a/b/c` (5/5 GREEN), `test_r5_rev_r4_02_*`, `test_r5_rev_r4_03_*` |
| **SEC-R1-15** | PARTIAL — REVISION_REQUIRED (`REV-R4-01` Medium) | **CLOSED_IN_OFFLINE_MODEL** *(pending independent review)* | `test_rev_r4_01a/b` (2/2 GREEN), `test_r5_rev_r4_01_*`, `test_r5_race_100_peer_vs_owner_*` |
| **SEC-R1-16** | CLOSED_IN_OFFLINE_MODEL_WITH_LOW_NOTE (`REV-R4-04`) | **CLOSED_IN_OFFLINE_MODEL** *(pending independent review)* | `test_rev_r3_05b_*` (GREEN), `test_rev_r4_04_*` (GREEN), `test_r5_rev_r4_04_*` (exact 6 `const` ceilings + Draft 2020-12 parity) |
| **SEC-R1-17** | CLOSED_IN_OFFLINE_MODEL_WITH_FOLLOW_ON | **CLOSED_IN_OFFLINE_MODEL_WITH_FOLLOW_ON** | Distributed UUIDv7 receipt IDs remain deferred to `RIALU-008` / `RIALU-SEC-001`. |
| **SEC-R1-18** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | Raw unfiltered `pytest tests/` **597/597 GREEN** (`0` skipped/xfail), `18/18` frozen R3+R4 probes GREEN, `2,800+` total alternated race rounds verified. |
