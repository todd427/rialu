# RIALU-000-R2 (G0) — Frozen Baseline Verification & Expected-Red Pre-Fix Evidence

**Date:** 2026-12-30
**Branch:** `dev/v2.0-rialu-000-r2`
**Pinned Shared Baseline:** `origin/integration/rialu-v2-baseline-w3` @ `2135f11ca6516f7495f2c680c7817af7a6a90e5d`
- Pre-receipt baseline commit: `24dac099301bbdf097da7b884317064a8b4e7c5b` (`tree 7f943744ce42a24a3262bd0e01010d9ff7485ecf`)
- Stage B tree verified: `be49e868c01d40bbd49a9b511d75b0fcb6d043da` (commit `bc226738f83a04797f657d9c48924a729a3e8559`)
- Stage A tree verified: `b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3` (commit `6cd55b3f84cd4d491adef926dc5a7c1772213969`)
- Pinned R1 implementation SHA: `22b95ca2b080fd448133fe0435c12c36bcf4ed2d`
- Pinned R1 report SHA: `d92041e00f6f658996929af7c1c996aa236405de`
- Pinned BUILD-001 G1 review SHA: `4ba9e1a676139e2b25e61bccacc4801244c3c027` (`reports/v2/RIALU-BUILD-001/g1-security-review.md`)
- Pinned Wave 3 spec registration SHA: `6b90a6da586dcccba97e6679f72d5498c536bfd4` (`origin/dev/v2.0-wave3-spec`)

---

## 1. Pre-Fix Baseline Suite Check (Unchanged R1)

Executed in isolated disposable virtualenv (`Python 3.12.3`, `pytest 9.2.0`, `jsonschema 4.26.0`, `RIALU_TEST=1`, CPU-only):
- **Full unfiltered baseline suite (`pytest tests/`):** `477 passed, 0 failed, 0 skipped, 0 errors` (verified at `2135f11ca6516f7495f2c680c7817af7a6a90e5d`)
- **Existing v2 policy suite (`pytest tests/v2/`):** `64 passed, 0 failed, 0 skipped` (`0.52s`)

---

## 2. Frozen Red Suite Execution on Unchanged R1 (`SEC-R1-01`..`SEC-R1-17`)

Command:
`RIALU_TEST=1 /tmp/rialu-w3-venv/bin/python -m pytest tests/v2/test_rialu_000_r2_security_findings.py -v --tb=short`

**Result on unchanged R1 (`2135f11c` / R1 impl `22b95ca2`):**
**`22 failed, 0 passed, 0 skipped, 0 errors` (`0.26s`)** — **100% empirical red reproduction** across all 17 material source findings and all subfindings (`SEC-R1-01a/b/c`, `02`, `03`, `04`, `05`, `06`, `07`, `08`, `09`, `10`, `11`, `12`, `13`, `14`, `15`, `16`, `17a/b/c/d`).

| Test ID | Finding(s) | Reproduction Mode | Observed Failure on Unchanged R1 |
| --- | --- | --- | --- |
| `test_sec_r1_01a_interlock_rejects_unauthenticated_and_cross_worker_principals` | `SEC-R1-01` (auth/cross-worker) | Empirical red | `hosted_service` triggered `INTERLOCK_TRIGGERED_STOP` on `worker-alpha` |
| `test_sec_r1_01b_interlock_rejects_nan_inf_and_negative_dwell_or_timestamps` | `SEC-R1-01` (NaN/Inf/dwell) | Empirical red | `NaN` `observed_ts`/`dwell_observed_seconds` bypassed guards and halted `run-r1-01b` |
| `test_sec_r1_01c_interlock_rejects_revoked_approver_or_revoked_device` | `SEC-R1-01` (revoked approver/device) | Empirical red | Interlock approved by revoked `dev-laptop-02` still triggered stop |
| `test_sec_r1_02_worker_cannot_reconcile_lockdown_peer_or_freeze_publication` | `SEC-R1-02` (a, b, c, d) | Empirical red | `worker-alpha` with `device=None` cleared `reconciliation_required` (and could lockdown/stop peer/freeze) |
| `test_sec_r1_03_private_verifier_requires_verified_owner_device_proof` | `SEC-R1-03` (a, b, c, d) | Empirical red | `private_verifier` with `device=None` minted grant with `approved_device_id=""` |
| `test_sec_r1_04_pre_emergency_resume_export_stop_grants_invalidated_by_new_emergency` | `SEC-R1-04` (resume/export/stop) | Empirical red | Epoch-2 `fleet_lockdown_release` grant lifted epoch-3 lockdown (`POLICY_ALLOW`) |
| `test_sec_r1_05_freeze_invalidates_pre_freeze_publish_and_gates_publisher_export` | `SEC-R1-05` (a, b) | Empirical red | `publication_reviewer.export` allowed while `publication_frozen=True` (and pre-freeze publish survived unfreeze) |
| `test_sec_r1_06_run_id_collisions_rejected_without_corrupting_capacity_or_state` | `SEC-R1-06` (active & finished) | Empirical red | Active 2-GPU `run_id` overwritten to 0 GPUs; finished `run_id` diverged worker vs store |
| `test_sec_r1_07_expired_unstarted_claim_capacity_is_reclaimed` | `SEC-R1-07` | Empirical red | Expired unstarted 2-GPU claim permanently blocked new 1-GPU approval (`CAPACITY_GPU_EXHAUSTED`) |
| `test_sec_r1_08_worker_zero_negative_sync_ts_and_stale_revocation_epoch_fail_closed` | `SEC-R1-08` (sync_ts & epoch) | Empirical red | `last_auth_sync_ts=0.0` allowed execution (`POLICY_ALLOW`) |
| `test_sec_r1_09_degraded_persistence_buffers_reconnect_and_denials_never_claim_durable_ack` | `SEC-R1-09` (a, b) | Empirical red | `worker_reconnect` under `persistence_unavailable=True` left `pending_audit_reconciliation` empty (`0`) |
| `test_sec_r1_10_non_authority_signals_denied_on_export_and_private_surfaces` | `SEC-R1-10` (a, b) | Empirical red | `private_verifier.export` allowed with `auth_signal='hosted_credential'` |
| `test_sec_r1_11_pending_audit_reconciliation_atomic_inside_transaction` | `SEC-R1-11` | Empirical red | `pending_audit_reconciliation` remained `0` at transaction exit (appended after lock release) |
| `test_sec_r1_12_budget_approval_accounting_no_overwrite_and_all_actions_gated` | `SEC-R1-12` (a, b, c) | Empirical red | `approve_budget` silently overwrote `ba-12` from 10.0 to 50.0 EUR |
| `test_sec_r1_13_empty_string_bindings_and_direct_evaluate_invariants` | `SEC-R1-13` (a, b, c, d) | Empirical red | Direct `evaluate(action='authorise')` returned `POLICY_ALLOW` during active `global_lockdown` |
| `test_sec_r1_14_clock_watermark_and_file_backed_restart_persistence` | `SEC-R1-14` (a, b, c) | Empirical red | `worker_disconnect('worker-alpha')` lost (`connected=True`) after file-backed `simulate_restart()` |
| `test_sec_r1_15_emergency_targets_and_executor_role_binding` | `SEC-R1-15` (a, b, c) | Empirical red | `issue_direct_emergency(target_workers=[], activate_lockdown=True)` returned `[]` and left `global_lockdown=False` |
| `test_sec_r1_16_policy_validation_completeness_and_surface_flag_enforcement` | `SEC-R1-16` (a, b, c, d) | Empirical red | `validate_policy_data()` accepted empty `non_authority_signals=[]` without raising |
| `test_sec_r1_17a_revoke_principal_api_exists_and_revokes_and_invalidates` | `SEC-R1-17a` | Empirical red | `PolicyEvaluator.revoke_principal()` missing |
| `test_sec_r1_17b_approve_safety_interlock_blocked_during_lockdown_and_no_overwrite` | `SEC-R1-17b` | Empirical red | `approve_safety_interlock()` silently overwrote `il-17b` threshold from `10.0` to `9999.0` |
| `test_sec_r1_17c_unpersisted_failure_receipt_ids_do_not_collide_within_same_second` | `SEC-R1-17c` | Empirical red | Both failed receipts received identical `receipt_id='rcpt-unpersisted-req-17c-1797926400'` |
| `test_sec_r1_17d_older_terminal_run_event_cannot_overwrite_newer_terminal_state` | `SEC-R1-17d` | Empirical red | Older `stopped` event at `t0+100` overwrote `finished` state at `t0+200` |

Note on `SEC-R1-18`: regression and adversarial stress coverage (exhaustive role/action/surface matrix, malformed inputs, file-backed persistence failures, and >=100 bounded deterministic race rounds for competing distinct grants, concurrent recovery/publication replay, multi-worker lockdown atomicity, and degraded reconciliation) will be added in `tests/v2/test_rialu_000_r2_adversarial.py` in G4.

All 19 BUILD-001 synthetic probe categories are covered: every confirmed source defect (`SEC-R1-01`..`SEC-R1-17d`) was empirically reproduced above (`0` inspection-only gaps, `0` unresolved reproductions, `0` fake passes).
