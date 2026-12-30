# RIALU-000-R3 — Gate G0: Pinned Evidence, Finding Matrix, and Canonical Authority Contract Design

**Brief:** `briefs/RIALU-000-R3.md` (Gate G0)
**Date:** 2026-12-30
**Branch:** `dev/v2.0-rialu-000-r3` (CPU-only, isolated worktree `/home/Projects/rialu-wt-000-r3`)
**Target Schema / Contract Version:** `2.3.0` (`policy_revision: RIALU-000-R3`)

---

## 1. Pinned Ancestors & Verified G0 Baseline Evidence

| Reference | Exact Commit SHA | Verification |
| --- | --- | --- |
| Canonical Wave 3 baseline | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | Ancestor verified (`git merge-base --is-ancestor`) |
| R2 tested implementation | `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` | Ancestor of R2 review verified |
| R2 author report commit | `0c86a9224d3a41ea6d794845d95aefcfe5271f9c` | Ancestor of R2 review verified |
| Pinned independent R2 review | `f86d93ef727f4779fda0b37eb362bd29c6d4491b` | Merged cleanly into `dev/v2.0-rialu-000-r3` (`ede5449`) |
| Wave 5 registration (`origin/dev/v2.0-wave5-spec`) | `f8acd895c0da822ad6a988973b0da646fcd76c30` | Worktree root verified |

### G0 Baseline Re-Run Results (Pre-Edit)
- **Full unfiltered green suite (`TZ=UTC RIALU_TEST=1 python -m pytest tests/ -q`):** **`516 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings, `18.94s`).
- **Frozen 20 independent review red tests (`TZ=UTC RIALU_TEST=1 python -m pytest tests/r2_review/red_findings_r2_review.py -v`):** **`20 failed, 0 passed, 0 skipped, 0 errors`** (`0.14s`) — all 20 verified as genuine security invariant failures on R2 (`9ed6f417`), zero setup artifacts.
- **Historical evidence:** `tests/r2_review/`, `reports/v2/RIALU-000-R2/`, `reports/v2/RIALU-000-R2-REVIEW/`, and `briefs/RIALU-000-R2*.md` remain strictly preserved and unmodified.

---

## 2. Frozen Finding-to-Invariant-to-Test Matrix (`REV-R2-01`..`08` & `SEC-R1-01`..`18`)

| Finding / Subfinding | Severity | Linked `SEC-R1` | Target R3 Security Invariant | Frozen Red Test (`tests/r2_review/red_findings_r2_review.py`) | R3 Contract Mechanism |
| --- | --- | --- | --- | --- | --- |
| **REV-R2-01a** | Critical | `SEC-R1-03` | `OwnerConfirmation` binds full canonical `authorise_grant` operation (`project_id`, `grant_action`, `proposal_id`, `brief_revision`, `repository`, `commit`, `tool`, `limits`, `allowed_resources`, `executor_role`, `ttl_seconds`, `budget_approval_id`, `bound_run_id`, `immutable_extract_digest`, `recovery_scope`). | `test_rev_r2_01a_owner_confirmation_cannot_authorise_substituted_proposal_or_project` | `CanonicalOperation("authorise_grant")` + `operation_digest` + `proof_digest` |
| **REV-R2-01b** | Critical | `SEC-R1-03` | `OwnerConfirmation` for `approve_budget` binds `project_id`, `subject_id`, `max_cost_eur`, `ttl_seconds`, `budget_approval_id`. | `test_rev_r2_01b_owner_confirmation_cannot_inflate_budget_max_cost` | `CanonicalOperation("approve_budget")` |
| **REV-R2-01c** | Critical | `SEC-R1-03` | `OwnerConfirmation` for `approve_safety_interlock` binds `policy_id`, `metric_name`, `threshold`, `dwell_seconds`, `worker_alias`, `project_id`. | `test_rev_r2_01c_owner_confirmation_cannot_tamper_safety_interlock_parameters` | `CanonicalOperation("approve_safety_interlock")` |
| **REV-R2-01d** | Critical | `SEC-R1-03`, `SEC-R1-07` | Distinct `operation_kind` (`mark_claim_launch_uncertain` vs `reconcile_uncertain_claim`) and explicit `confirmed_not_started` parameter binding prevent release confusion. | `test_rev_r2_01d_mark_uncertain_confirmation_cannot_release_uncertain_claim_capacity` | Separate `CanonicalOperation` kinds + single-use consumption |
| **REV-R2-01e** | Critical | `SEC-R1-03`, `SEC-R1-05` | `OwnerConfirmation` binds `immutable_extract_digest` (for `publish`/publisher `export`) and `recovery_scope` (for `resume`). | `test_rev_r2_01e_owner_confirmation_cannot_substitute_extract_digest_or_recovery_scope` | Included in `CanonicalOperation("authorise_grant")` canonical parameters |
| **REV-R2-02a** | High | `SEC-R1-03` | Consumed `OwnerConfirmation` (`proof_id`) is persisted atomically in `DurablePolicyStore.consumed_owner_confirmations`; replay across calls or `simulate_restart()` denied. | `test_rev_r2_02a_owner_confirmation_cannot_be_replayed_across_calls_or_restarts` | Atomic durable proof consumption + conflict/replay denial |
| **REV-R2-02b** | High | `SEC-R1-03` | Single-use + distinct `operation_kind` prevents one proof from minting both `BudgetApproval` and `Grant`. | `test_rev_r2_02b_owner_confirmation_cannot_cross_mint_budget_and_grant` | Distinct `operation_kind` + single-use `proof_id` persistence |
| **REV-R2-02c** | High | `SEC-R1-03`, `SEC-R1-04` | `OwnerConfirmation` binds `(approval_epoch, revocation_epoch, publication_epoch)`; any epoch bump invalidates pre-bump proofs. | `test_rev_r2_02c_owner_confirmation_must_not_survive_approval_epoch_bump` | Mandatory monotonic epoch equality checks |
| **REV-R2-02d** | High | `SEC-R1-03`, `SEC-R1-08` | `OwnerConfirmation` carries bounded `expires_at` (`<= max_owner_confirmation_ttl_seconds = 60s`), half-open `[confirmed_at, expires_at)`, and fails closed on staleness/expiry/rollback on EVERY consequential path including `revoke_device`, `revoke_principal`, `set_publication_freeze`, `mark_claim_launch_uncertain`, and direct `evaluate()`. | `test_rev_r2_02d_stale_owner_confirmation_rejected_on_revoke_and_freeze` | Uniform proof lifetime & clock watermark verification across all paths |
| **REV-R2-03a** | High | `SEC-R1-06` | Immutable non-empty `bound_run_id` is authoritatively assigned at `authorise_proposal` (via persisted `store.next_run_id()` when not explicitly provided) and bound into `Grant.binding_digest` and `ClaimRecord.run_id`; worker cannot substitute `run_id` at `execute`. | `test_rev_r2_03a_run_id_must_be_authoritatively_bound_before_execute_no_caller_substitution` | Authoritative approval-time `bound_run_id` assignment + immutable propagation |
| **REV-R2-03b** | High | `SEC-R1-06` | `bound_run_id` uniqueness checked across `issued_grants`, `claims`, `runs`, and `workers` at `authorise_proposal`, `consume_grant`, and `execute_on_worker`. | `test_rev_r2_03b_authorise_proposal_must_reject_duplicate_bound_run_id_across_grants` | Global uniqueness scan across all 4 namespaces inside transaction lock |
| **REV-R2-03c** | High | `SEC-R1-06` | `consume_grant` rejects missing/malformed/mismatched/colliding `payload["run_id"]` against `grant.bound_run_id`. | `test_rev_r2_03c_consume_grant_must_reject_mismatched_or_colliding_payload_run_id` | Strict `payload["run_id"]` validation & equality check in `_precheck_request` / `consume` |
| **REV-R2-03d** | High | `SEC-R1-06` | `attempt_id` is authoritatively bound at Timire `consume` (unique across claims/executions/runs), strictly enforced equal at `execute` (rejecting worker substitution), and verified in `store.verify_start_lineage()` alongside `run_id` and terminal event ordering. | `test_rev_r2_03d_attempt_id_must_be_bound_across_claim_and_execute_and_verified_in_lineage` | Exact `claim.attempt_id == exec_attempt_id` & `claim.run_id == exec_run_id` + full lineage verification |
| **REV-R2-04** | High | `SEC-R1-12` | Budget verification uses ONLY the exact persisted `BudgetApproval` referenced by `grant.budget_approval_id`; caller substitution of a different `BudgetApproval` at `consume`/`execute` is denied (`BUDGET_APPROVAL_MISMATCH`), rechecking scope, expiry, revocation, epoch, digest, and cumulative spend at every stage. | `test_rev_r2_04_caller_cannot_substitute_different_budget_approval_at_consume_or_execute` | Exact `grant.budget_approval_id` lookup + caller-substitution denial |
| **REV-R2-05** | High | `SEC-R1-05` | Publication freeze, `publication_epoch`, and `immutable_extract_digest` apply by actual publisher role/action/approved destination (`action == "publish"` OR `action == "export"` with `executor_role == "publication_reviewer"` or `target == "publisher-isolated"`), never a bypassable literal alias. | `test_rev_r2_05_publisher_export_non_literal_target_cannot_bypass_freeze_or_epoch` | Role/action-based `_is_publisher_grant()` + `invalidate_grants_and_claims(publication_only=True)` + destination match |
| **REV-R2-06** | Medium | `SEC-R1-09` | `propagate_revocation()` reports `confirmed` / `durable_ack` strictly AFTER `store.transaction()` commits; on write failure sets `confirmed=False`, `durable_ack=False`, `persistence_degraded=True`, `reconciliation_required=True`, and preserves evidence atomically. | `test_rev_r2_06_propagate_revocation_must_not_report_confirmed_on_persistence_failure` | Post-transaction `tx_info["durable_ack"]` inspection + atomic degraded evidence buffering |
| **REV-R2-07a** | Medium | `SEC-R1-13` | Direct `evaluate(action="resume")` enforces the exact same worker connection, unreconciled `OutstandingOrder`, scope, and epoch checks as `resume_worker()` / `release_fleet_lockdown()` / `set_publication_freeze(frozen=False)`, and does NOT consume the single-use resume grant on denied mutation. | `test_rev_r2_07a_direct_evaluate_resume_must_deny_disconnected_or_unreconciled_worker` | Unified recovery preconditions in `_precheck_request()` before single-use consumption |
| **REV-R2-07b** | Medium | `SEC-R1-06` | `complete_run()` validates matching worker ownership, run existence, active state, optional authenticated `worker_principal` and `attempt_id`, and rejects mismatched `worker_alias` with `ValueError` before mutating `store.runs` or worker allocations. | `test_rev_r2_07b_complete_run_with_wrong_worker_alias_must_not_diverge_store_and_worker` | Atomic ownership/attempt/allocation validation inside transaction |
| **REV-R2-08a** | Low | `SEC-R1-10`, `SEC-R1-01` | Strict `allowed_authority_signals` allowlist (rejecting empty/unknown/untrimmed signals) and trimmed non-empty identity validation on all principals, devices, and IDs. | `test_rev_r2_08a_empty_auth_signal_and_whitespace_ids_must_be_denied` | Policy `allowed_authority_signals` allowlist + `_is_valid_id()` across all paths |
| **REV-R2-08b** | Low | `SEC-R1-01`, `SEC-R1-16` | `evaluate_safety_interlock()` checks monotonic clock rollback vs `store.last_observed_ts` before advancing watermark; `validate_policy_data()` validates all normative fields including `quarantine_reconnecting_worker_under_lockdown` and bumps schema to `2.3.0`. | `test_rev_r2_08b_interlock_clock_rollback_watermark_and_policy_validation_gap` | Clock watermark guard in interlock + complete `2.3.0` policy validator |

---

## 3. Unified Typed Canonical Operation & Proof Contract (Pre-Edit Design)

### 3.1 Core Typed Primitives (`tools/v2_policy/models.py`)
1. **`CanonicalOperation` (frozen dataclass):**
   - Fields: `operation_kind`, `action`, `request_id`, `project_id`, `subject_id`, `target_alias`, `surface`, `parameters` (canonical nested JSON-safe mapping with finite numbers only; missing `None` explicitly distinguished from empty `""`), `approval_epoch`, `revocation_epoch`, `publication_epoch`.
   - Supported `VALID_OPERATION_KINDS` (13 distinct canonical kinds covering every consequential helper AND direct `evaluate()` path so proofs can never cross-operate):
     - `authorise_grant`
     - `approve_budget`
     - `approve_safety_interlock`
     - `revoke_device`
     - `revoke_principal`
     - `set_publication_freeze`
     - `reconcile_persistence`
     - `mark_claim_launch_uncertain`
     - `reconcile_uncertain_claim`
     - `direct_emergency`
     - `direct_evaluate_authorise`
     - `direct_evaluate_quarantine`
     - `direct_evaluate_revoke`
   - `digest() -> str`: deterministic `"sha256:..."` over canonical UTF-8 JSON (`sort_keys=True, separators=(",", ":")`) after validating all nested values are finite JSON-safe scalars/lists/dicts (rejecting `NaN`, `Inf`, non-JSON objects).
2. **`OwnerConfirmation` (frozen dataclass) & Separate Trusted Proof Creation (`create_owner_confirmation`):**
   - Created strictly outside `PolicyEvaluator` (representing the trusted owner + enrolled-device boundary, separated from untrusted `Proposal` and from verifier consumption; standard SHA-256 canonical integrity check only, zero custom crypto).
   - Binds: `proof_id`, `owner`, `device`, `confirmed_surface`, `confirmed_action`, `operation_kind`, `confirmed_request_id`, `confirmed_project_id`, `confirmed_subject_id`, `confirmed_target_alias`, `operation_digest`, `confirmed_at`, `expires_at`, `approval_epoch`, `revocation_epoch`, `publication_epoch`, and `proof_digest`.
   - Legacy R2 `OwnerConfirmation(...)` instantiations lacking the R3 canonical fields remain constructible without raising a setup `TypeError`, and are deterministically denied by `_verify_owner_confirmation()` with `OWNER_CONFIRMATION_INVALID` + audit receipt.
3. **Uniform Consumption & Atomicity:**
   - Every consequential operation constructs its exact expected `CanonicalOperation` from the actual authoritative inputs inside `store.transaction()`.
   - Both `owner`+`device` direct calls and `private_verifier`+`OwnerConfirmation` calls share the same strict identity, auth-signal allowlist, canonical parameter validation, and clock watermark rules. If an `owner` also passes an `OwnerConfirmation`, it is validated and consumed identically rather than creating a competing authority path.
   - `OwnerConfirmation` consumption (`store.consume_owner_confirmation(...)`) executes atomically inside the same `store.transaction()` as the durable state change and audit receipt — **ONLY on allowed mutations** (never consumed on denied mutations; rolled back on `PersistenceWriteError`).
   - Replaying any consumed `proof_id` (across calls or after `simulate_restart()`) is denied (`OWNER_CONFIRMATION_REPLAY_DENIED` on identical digest, `OWNER_CONFIRMATION_CONFLICT` on conflicting digest/operation) with zero new authority or side effect.
4. **Explicitly Documented Local Safety Exceptions (Cannot Confer New Authority):**
   - **Exception 1 (`worker_reconnect` fail-closed quarantine):** Internal `private-verifier-system` reconciliation of persisted `OutstandingOrder`s and active `global_lockdown` on worker reconnect is strictly restrictive (halts missed stop orders, enforces quarantine/lockdown) and cannot mint, consume, execute, resume, unfreeze, or publish.
   - **Exception 2 (`worker` self-only local containment):** Authenticated `worker` triggering its own pre-approved non-revoked `SafetyInterlockPolicy` or self-quarantine (`self_only_local_containment=true` on own `worker_alias` only) is strictly restrictive and cannot affect peers, fleet lockdown, reconciliation, or confer new authority.

### 3.2 Authoritative `run_id` & `attempt_id` Assignment Decision (G2)
- **Decision:** Assign immutable non-empty `bound_run_id` **at approval (`authorise_proposal`)** for every `grant_action == "execute"` grant (validating and reserving caller-provided `bound_run_id`, or atomically generating `store.next_run_id(request_id)` if omitted).
- **Justification:**
  1. Binds `bound_run_id` directly inside the owner-approved `Grant.binding_digest`, eliminating unanchored execution grants (`bound_run_id=None`).
  2. Prevents duplicate `run_id` reservation immediately at approval time across `issued_grants`, `claims`, `runs`, and `workers`.
  3. Propagates immutably into `ClaimRecord.run_id` at Timire `consume_grant` (which simultaneously binds unique `ClaimRecord.attempt_id`) and is strictly equality-enforced at `execute_on_worker` for both `run_id` and `attempt_id` — preventing any worker substitution.
  4. Enables full end-to-end lineage verification in `store.verify_start_lineage()` across `Grant -> Claim -> Execution -> Run`.

### 3.3 Anticipated Breaking-API Fixture Compatibility Note (G4)
Because R3 closes `REV-R2-01/02` (forbidding unbound `OwnerConfirmation`) and `REV-R2-03` (forbidding worker-chosen `run_id` at `execute_on_worker`), frozen R2-era fixtures under `tests/r2_review/` that rely on the old R2 behavior in positive setup steps are preserved untouched as historical evidence, while semantic-equivalent R3 migrated regression tests under `tests/v2/test_rialu_000_r3_r2_review_regression.py` (auto-collected) preserve and strengthen every invariant with explicit positive and negative controls and a 1:1 mapping documented in the G4 report.
