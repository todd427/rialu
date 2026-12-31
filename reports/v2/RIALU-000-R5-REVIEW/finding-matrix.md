# RIALU-000-R5-REVIEW — Independent Finding Closure, Non-Blocking Notes & `SEC-R1` Traceability Matrix

**Reviewed Implementation:** `b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc` (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`, report tip `192167fa25d2a500b45099ed45e93e83bd2385d6`)
**Policy Contract:** `docs/v2/contracts/policy-v2.json` (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`, `IMPLEMENTATION_REVISION: RIALU-000-R5`)
**Independent Review Verdict:** **`PASS_ENGINEERING`** *(offline model only; 0 Critical, 0 High, 0 Medium open findings; 3 Low + 1 Informational fail-closed hardening notes; owner acceptance separate; all downstream live/privileged releases HELD)*

---

## Part A — Independent Closure Audit of `REV-R4-01`..`REV-R4-05` (All 9 Frozen R4 RED Probes: 9/9 FAILED on Detached R4 -> 9/9 GREEN on R5)

| Finding ID | Prior Sev | Linked `SEC-R1` / `REV-R3` | Frozen R4 RED Probe (`tests/r4_review/red_findings_r4_review.py`, Untouched) | Detached R4 (`bfe5efe` / `0011885f`) | Pinned R5 (`b04a10ef`) | Independent Closure Verification & Evidence |
| --- | :---: | --- | --- | :---: | :---: | --- |
| **REV-R4-01a** | Medium | `SEC-R1-06`, `15`, `REV-R3-01` | `test_rev_r4_01a_complete_run_must_reject_peer_coding_agent_on_same_worker` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** — `executed_by` persisted immutably in `executed_grants`, `runs`, and `"started"` events; `complete_run()` enforces exact `worker_principal.principal_id == exec_rec["executed_by"]` (`EXECUTOR_PRINCIPAL_MISMATCH`); independently verified with multi-agent, ambiguity, cross-worker, cross-project, and 200+ new races (`test_r5_indep_01_*`, `test_r5_indep_race_100_*`). |
| **REV-R4-01b** | Medium | `SEC-R1-06`, `15`, `REV-R3-01` | `test_rev_r4_01b_peer_coding_agent_must_not_complete_revoked_agent_run_and_lineage_must_match_started_actor` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** — peer `coding_agent` cannot bypass starting-agent revocation; `verify_start_lineage()` verifies `completed_by == executed_by`; legitimate restrictive emergency/interlock stops halt multi-run workers cleanly across restarts. |
| **REV-R4-02a** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_02a_direct_emergency_stop_under_clock_rollback_must_preserve_monotonic_start_lineage` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** *(Low audit note `NOTE-R5-02`)* — `_observe_raw_clock()` / `_is_clock_rolled_back()` separated from `_monotonic_event_ts(min_ts=_run_monotonic_floor(...))`; multi-run emergency stop under deep rollback preserves `terminal_ts >= max(T1, T2)`, `verify_start_lineage() == (True, [])`; `refresh_auth_state()` and all authority-increasing / `OwnerConfirmation` paths fail closed with `CLOCK_ROLLBACK_DETECTED` including after restart (`test_r5_indep_02_*`). |
| **REV-R4-02b** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_02b_worker_reconnect_order_reconciliation_under_clock_rollback_must_preserve_start_lineage` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** — `worker_reconnect()` reconciles stop orders monotonically under rollback (including simultaneous `fail_next_writes=1` degraded persistence), links `RECONNECT_RECONCILED_QUARANTINE` receipt, and NEVER refreshes `worker.last_auth_sync_ts` under rollback (`test_r5_indep_02_*`). |
| **REV-R4-03a** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_03a_verify_start_lineage_must_reject_start_receipt_substituted_as_completion_receipt` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** *(Low hardening note `NOTE-R5-03`)* — `verify_start_lineage()` verifies full persisted terminal receipt fields across all 4 terminal sources (`authenticated_completion`, `direct_emergency`, `emergency_order_reconciliation`, `safety_interlock`); rejects START receipt substitution, cross-source swaps, quarantine-for-stop swap, and tampered `public_evidence["final_state"]` (`test_r5_indep_03_*`). |
| **REV-R4-03b** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_03b_verify_start_lineage_must_reject_pending_deny_receipt_as_completion_receipt` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** — rejects uncommitted pending-only receipts and persisted/buffered DENY receipts; degraded emergency/reconnect/interlock paths honestly report `durable_ack=False` and reconcile cleanly via `reconcile_persistence()`. |
| **REV-R4-03c** | Medium | `SEC-R1-06`, `14`, `REV-R3-01` | `test_rev_r4_03c_verify_start_lineage_must_reject_missing_terminal_ts_on_terminal_run` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** — mandates presence, finite non-boolean numeric type (`is_valid_number_value`), and exact match (`terminal_ts >= executed_at`, `terminal_ts == latest_term_ts`) on every terminal run. |
| **REV-R4-04** | Low | `SEC-R1-16`, `REV-R3-05b` | `test_rev_r4_04_validate_policy_data_must_enforce_schema_const_security_ceilings` | FAILED | **PASSED** | **CLOSED_IN_OFFLINE_MODEL** — exact 1:1 Draft 2020-12 / stdlib parity verified for all 6 normative `const` ceilings (`60, 30, 900, 900, 259200, 2`), `max_claims_per_grant == 1`, `max_starts_per_grant == 1`, `uniqueItems`, and legacy `2.0.0`..`2.3.9` rejection (`test_r5_indep_04_*`). |
| **REV-R4-05** | Low | `SEC-R1-01`, `03`, `REV-R3-04` | `test_rev_r4_05_public_methods_must_fail_closed_with_audit_on_malformed_principal_projects_budget_and_targets` | FAILED | **PASSED** | **CLOSED_FOR_TARGETED_INPUTS** *(Low follow-on note `NOTE-R5-01`)* — malformed `principal`, `assigned_projects`, `budget_approval`, and `target_workers` return audited fail-closed denials with zero side effects (`test_r5_indep_05_*`). |

---

## Part B — Non-Blocking Independent G2 Hardening Notes (`0 Critical, 0 High, 0 Medium`; `3 Low + 1 Informational`)

| Note ID | Severity | Linked `SEC-R1` | Source Location (`b04a10ef`) | Summary | Blocking? | Recommended Downstream Home |
| --- | :---: | --- | --- | --- | :---: | --- |
| **NOTE-R5-01** | **Low** | `SEC-R1-01`, `03` | `evaluator.py:2276, 2722, 2807, 3260, 3300, 4221, 4885, 4907, 5027, 5133, 5484, 5567`; `models.py:1320-1328` | Non-target wrong-typed Python objects (`grant="bad"`, `proposal="bad"`, `proposal.limits="bad"`, `proposal.allowed_resources=None`, `payload="bad"`, `sample="bad"`, `candidate_policy="bad"`, unregistered `worker_reconnect` alias) raise unhandled Python exceptions (`AttributeError`/`TypeError`/`ValueError`/`KeyError`) with `0` audit receipts. Fails closed with zero authority granted or state mutated. | No (Low / fail-closed) | `RIALU-008` / `RIALU-SEC-001` typed API boundary validation |
| **NOTE-R5-02** | **Low** | `SEC-R1-14` | `evaluator.py:4158-4174, 3370, 2320` | `propagate_revocation()` omits `occurrence_ts=now` on `self._build_receipt(...)`, stamping `REVOCATION_PROPAGATED` with raw rolled-back `clock.now_ts` under rollback (sorting before `allowed_revoke_principal` in `chronological_receipts()`); `mark_claim_launch_uncertain()` and direct ungranted `evaluate(stop/quarantine/revoke)` similarly stamp raw clock under rollback. Does not corrupt `verify_start_lineage()`, grant/refresh authority, or bypass revocation. | No (Low / audit ordering only) | `RIALU-008` audit timeline monotonic stamping |
| **NOTE-R5-03** | **Low** | `SEC-R1-06`, `14` | `store.py:748, 804-815, 901-965` | Defense-in-depth `verify_start_lineage()` checks under raw store corruption: checks `c_rcpt.occurrence_ts >= executed_at` rather than `== terminal_ts`, does not mandate a non-empty `"started"` event, does not check `delivery_state == "acknowledged"` on `direct_emergency` or `outstanding_orders_reconciled >= 1` + `actor_id == "private-verifier-system"` on `emergency_order_reconciliation`. Also flags historical completed `coding_agent` runs if that agent is later removed from `worker.assigned_agent_ids` (fail-closed); duplicate aliases in `target_workers` queue duplicate orders on disconnected workers (reconciled cleanly). | No (Low / defense-in-depth) | `RIALU-008` persistent lineage verifier & historical role assignment model |
| **NOTE-R5-04** | **Informational** | `SEC-R1-16` | `store.py:532, 640, 740, 931, 985` | Internal `DurablePolicyStore` JSON snapshots from pre-R5 R4 (`2.4.0`) lack `executed_by` and emergency/interlock `completion_receipt_id` and **fail closed** when loaded by R5 (`2.4.0` / `RIALU-000-R5`: `MISSING_EXECUTION_PRINCIPAL` on `complete_run`, `verify_start_lineage() == False`). Zero silent policy reinterpretation; safe for offline disposable storage. | No (Informational / fail-closed) | `RIALU-008` explicit durable store schema versioning |

---

## Part C — Preserved Prior `REV-R3` (9/9 Frozen GREEN) & `REV-R2` (20 Subfindings) Equivalence

| Prior Suite / Register | R5 Result on `b04a10ef` | Hash / Integrity Verification |
| --- | :---: | --- |
| **Frozen R3 RED Probes** (`tests/r3_review/red_findings_r3_review.py`) | **9/9 PASSED** | Byte-for-byte untouched (`526837db...`); combined with R4 reds = **18/18 frozen probes GREEN**. |
| **R3 Independent Controls & Compat** (`tests/r3_review/test_r3_*.py`, `compat_r2_historical_r3.py`) | **10/10 + 8/8 PASSED** | Byte-for-byte untouched (`cf84a0a3...`, `36e95b5e...`); `600` alternated race rounds. |
| **R4 Independent & Author Suites** (`tests/r4_review/test_*.py`, `tests/r4_regression/`) | **8/8 + 14/14 PASSED** | Byte-for-byte untouched (`5419fcc5...`, `97f3cc6d...`, `f5e964b4...`); `800` alternated race rounds. |
| **Reconciled R2 Positives & Migrated 27** (`tests/r2_review/test_*.py`, `test_rialu_000_r3_r2_review_regression.py`) | **7/7 + 27/27 PASSED** | Unchanged vs `bfe5efe` (`efd80517...`, `58c1918d...`); all 23 numerics + `p2_fit` + branch assertions + 400 R2 races retained. |
| **Frozen Historical R2 RED Suite (Explicit)** (`tests/r2_review/red_findings_r2_review.py`) | **15/20 PASSED, 5 FAILED** | Byte-for-byte untouched (`1660892d...`); all 5 failures are the same obsolete R2 setup fixtures (`01d, 02a, 02b` on `OWNER_CONFIRMATION_INVALID`; `07b, 08b` on `RUN_ID_BINDING_MISMATCH`), semantically closed `8/8` in R3 compat & `27/27` in migrated regression. |

---

## Part D — Complete Independent `SEC-R1-01`..`SEC-R1-18` Traceability (`b04a10ef`, Contract `2.4.0`, Revision `RIALU-000-R5`)

| `SEC-R1` ID | R4-REVIEW Status (`0011885f`) | R5-REVIEW Independent Status (`b04a10ef`) | Evidence & Residual Notes |
| --- | --- | --- | --- |
| **SEC-R1-01** | CLOSED_WITH_LOW_NOTE (`REV-R4-05`) | **CLOSED_IN_OFFLINE_MODEL** *(Low note `NOTE-R5-01`)* | `test_rev_r3_04_*` (GREEN), `test_rev_r4_05_*` (GREEN), `test_r5_indep_05_*` |
| **SEC-R1-02** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_02*`, `test_r4_indep_authenticated_completion_*`, `test_r5_indep_01_*` |
| **SEC-R1-03** | CLOSED_WITH_LOW_NOTE (`REV-R4-05`) | **CLOSED_IN_OFFLINE_MODEL** *(Low note `NOTE-R5-01`)* | `test_rev_r3_04_*` & `05a_*` (GREEN), `test_rev_r4_05_*` (GREEN), `test_r5_indep_05_*` |
| **SEC-R1-04** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_04*`, `test_r3_proof_expiry_all_three_epochs_*` |
| **SEC-R1-05** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_05*`, `test_r5_indep_05_*`, `test_r5_indep_race_100_concurrent_budget_*` |
| **SEC-R1-06** | PARTIAL — REVISION_REQUIRED (`REV-R4-01..03`) | **CLOSED_IN_OFFLINE_MODEL** *(Low note `NOTE-R5-03`)* | `test_rev_r3_01a..e` (5/5 GREEN), `test_rev_r4_01a/b, 02a/b, 03a/b/c` (7/7 GREEN), `test_r5_indep_01..03_*`, `800` R5 author+independent races |
| **SEC-R1-07** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_rev_r3_03_*` (GREEN), `test_r4_indep_degraded_uncertain_claim_*`, `test_r5_indep_05_*` |
| **SEC-R1-08** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_08*`, `test_r5_indep_01_*`, `test_r5_indep_race_100_coding_agent_*` |
| **SEC-R1-09** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_r5_rev_r4_01_revoked_starter_*`, `test_r5_indep_02_*`, `test_r5_indep_03_*` |
| **SEC-R1-10** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_sec_r1_10*`, `test_r3_reg_rev_r2_08a_*` |
| **SEC-R1-11** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `store.py:buffer_pending_audit_receipt()` atomic under `_lock`; `test_r5_indep_02_*`, `03_*` |
| **SEC-R1-12** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_indep_03_*`, `test_r5_indep_05_*`, `test_r5_indep_race_100_concurrent_budget_*` |
| **SEC-R1-13** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | `test_r3_reg_rev_r2_07a_*`, `test_r5_indep_02_*`, `test_r5_indep_race_100_emergency_stop_vs_worker_disconnect_*` |
| **SEC-R1-14** | PARTIAL — REVISION_REQUIRED (`REV-R4-02`, `03`) | **CLOSED_IN_OFFLINE_MODEL** *(Low notes `NOTE-R5-02`, `03`)* | `test_rev_r4_02a/b, 03a/b/c` (5/5 GREEN), `test_r5_indep_02_*`, `test_r5_indep_03_*` |
| **SEC-R1-15** | PARTIAL — REVISION_REQUIRED (`REV-R4-01`) | **CLOSED_IN_OFFLINE_MODEL** | `test_rev_r4_01a/b` (2/2 GREEN), `test_r5_indep_01_*`, `test_r5_indep_race_100_coding_agent_*` |
| **SEC-R1-16** | CLOSED_WITH_LOW_NOTE (`REV-R4-04`) | **CLOSED_IN_OFFLINE_MODEL** *(Info note `NOTE-R5-04`)* | `test_rev_r3_05b_*` (GREEN), `test_rev_r4_04_*` (GREEN), `test_r5_indep_04_*` (exact 6 `const` + Draft 2020-12 parity) |
| **SEC-R1-17** | CLOSED_WITH_FOLLOW_ON | **CLOSED_IN_OFFLINE_MODEL_WITH_FOLLOW_ON** | Distributed UUIDv7 receipt IDs remain explicitly deferred to `RIALU-008` / `RIALU-SEC-001`. |
| **SEC-R1-18** | CLOSED_IN_OFFLINE_MODEL | **CLOSED_IN_OFFLINE_MODEL** | Raw unfiltered `pytest tests/` **`606/606 GREEN`** (`597` pre-review + `9` new independent; `0` skipped/xfail), `18/18` frozen R3+R4 probes GREEN, `3,200` total alternated race rounds verified. |
