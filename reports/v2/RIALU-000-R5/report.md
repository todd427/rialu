# RIALU-000-R5 — Surgical Offline Authority Contract Correction Report

**Brief:** [briefs/RIALU-000-R5.md](../../../briefs/RIALU-000-R5.md) (Gates G0–G3)
**Authority:** [docs/v2/owner-disposition-wave8-2026-12-30.md](../../../docs/v2/owner-disposition-wave8-2026-12-30.md) & [docs/v2/wave9-execution.md](../../../docs/v2/wave9-execution.md)
**Date:** 2026-12-30
**Execution Host & Isolation:** Poppy (`linux x86_64`, 24 CPUs, CPU-only `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`, `RIALU_DB` unset, disposable storage via `tmp_path`, isolated worktree `/home/Projects/rialu-wt-000-r5`, branch `dev/v2.0-rialu-000-r5`)
**Policy Contract & Implementation Revision:** [docs/v2/contracts/policy-v2.json](../../../docs/v2/contracts/policy-v2.json) (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`, `IMPLEMENTATION_REVISION: RIALU-000-R5`; Draft 2020-12 schema valid; stdlib-only verified)
**Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS`
**Author Engineering Status:** **`PASS_ENGINEERING`** *(bounded offline author milestone ONLY; all applicable unfiltered tests and all 9 frozen R4 RED probes pass)*
**Independent Non-Author R5 Review Status:** **`PARKED`** *(Iris R5 review remains parked pending owner-supplied exact report/tested SHA/tree and explicit release; zero self-certification; independently reviewed contract NOT claimed)*
**Owner Acceptance Status:** **`PENDING`**
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, `003`/`004`/`009` release, `COST-001` G1–G6, all privileged/live controls, production migration/deployment, `main` merge, and commercial release remain strictly held; zero live security clearance)*

> **Offline Scope Notice:** All tests, probes, and evidence use synthetic offline identities, fake time, and disposable local storage only. No live targets, real credentials, network calls (except `git fetch`/`git push`), GPUs, or production mutations are used.

---

## 1. Gate G0 — Assignment Preflight, Pinned References & Baseline Reproduction

### 1.1 Preflight & Pinned Git Topology Verified

| Reference | Exact SHA / Value |
| --- | --- |
| Assignment host / cwd / branch | `poppy` / `/home/Projects/rialu-wt-000-r5` / `dev/v2.0-rialu-000-r5` |
| Host headroom at G0 | 24 CPUs, `58Gi` available RAM (`62Gi` total), `2.4T` available disk (`33%` used of `3.6T`) |
| Sibling worktrees verified clean | `9/9` sibling worktrees (`dirty=0`: `rialu`, `rialu-wt-000-r2`, `rialu-wt-000-r3`, `rialu-wt-002`, `rialu-wt-baseline-w3`, `rialu-wt-build-001`, `rialu-wt-w3-integration-001`, `rialu-wt-w5-integration-001`, `rialu-wt-w7-integration-001`) |
| Wave 9 registration (`origin/dev/v2.0-wave9-spec`) | `7cc4470c3a04ff2273d4ac0c87db21c946bdc024` |
| Independent R4 review tip (`origin/dev/v2.0-rialu-000-r4-review`) | `bfe5efefa0fcb348f14283eb09e4020c87fa6d3c` *(verified review-allowed writes only; zero `tools/` or `docs/v2/contracts/` drift vs `742540e6`)* |
| R4 report tip | `742540e67f4cd2674e58a1606f59ecebf4c1b7cd` *(verified report-only delta vs `0011885f`)* |
| R4 tested implementation | `0011885f133f88ad328e459ddd9ed1546adce276` (`tree e00bf5acda82529e1c82fc70e0d00049cd0ba19e`, policy `2.4.0`) |
| Prior R3 review & tested | `be4359a4b792cb8350877a5acd97452d7c7a894d` / `49bcb789bd7aebc01d9d223e2d8db92dda408eaa` |
| Prior R2 historic review | `f86d93ef727f4779fda0b37eb362bd29c6d4491b` |
| Merge `--no-ff` of R4 review tip into R5 | `552dc99d1db0647dd4dfa9df251796b8d79060ef` *(resolved single status-line conflict in `briefs/RIALU-000-R4-REVIEW.md` keeping Wave 9 `Status: done`; verified NO W5/W7 or backfill merge)* |
| **R5 Tested Implementation SHA** | **`b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc`** (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`) |
| **R5 Report-Only Final Commit (`b04a10ef..HEAD`)** | Touches ONLY `reports/v2/RIALU-000-R5/*` and `briefs/RIALU-000-R5.md` status (**zero post-test source drift**) |

### 1.2 Pre-Edit G0 Reproduction on Merged R4 Baseline (`552dc99d`)

Reproduced 100% of pinned G0 baseline counts on `552dc99d`:
- Stdlib-only `/usr/bin/python3` import: **PASS** (`2.4.0 RIALU-000-R4`).
- Draft 2020-12 schema check: **VALID** (`2.4.0 RIALU-000-R4`).
- Raw unfiltered `pytest tests/ -q`: **`587 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings; `579` before R4 independent additions + `8` R4 independent tests).
- Explicit frozen R4 RED probes (`tests/r4_review/red_findings_r4_review.py`): **`9 failed, 0 passed`** (empirically reproducing `REV-R4-01a/b`, `02a/b`, `03a/b/c`, `04`, `05`).
- Prior sub-suites: R4 independent `8/8`, frozen R3 reds `9/9` green, R4 author regression `14/14` (`400` races), R3 independent `10/10` (`600` races), R3 compat `8/8`, historical frozen R2 reds `15/20` (`5` obsolete R2 setup fixtures), reconciled R2 positives `7/7`, migrated regressions `27/27`, R3 author races `6/6` (`600` races), `tests/v2/` `135/135`.

---

## 2. Gate G1 — Surgical Remediation of `REV-R4-01`..`REV-R4-05` & Contract Version Decision

### 2.1 Coherent Lifecycle Remediation (`REV-R4-01`, `REV-R4-02`, `REV-R4-03`) + Parity & Input Hardening (`REV-R4-04`, `REV-R4-05`)

1. **`REV-R4-01` (Medium — Exact Executing Principal Binding & Immutable Execution Lineage):**
   - `tools/v2_policy/store.py` (`mark_grant_executed`, `record_run_event`, `verify_start_lineage`): persists immutable `executed_by` in both `store.executed_grants[request_id]` and `store.runs[run_id]` (alongside `executor_role` and the `"started"` event's `actor_id`/`actor_role`).
   - `tools/v2_policy/evaluator.py` (`evaluate` `action == "execute"`, `complete_run`): `execute_on_worker()` passes `executed_by=req.principal.principal_id`; `complete_run()` enforces `is_valid_id(exec_rec.get("executed_by"))` (`MISSING_EXECUTION_PRINCIPAL`) and exact identity match `worker_principal.principal_id == exec_rec["executed_by"]` with cross-check against `run_rec.get("executed_by")` (`EXECUTOR_PRINCIPAL_MISMATCH`). Peer `coding_agent`s sharing `worker.assigned_agent_ids` can no longer complete/cancel another agent's run or bypass revocation of the starting agent. Legitimate restrictive emergency stops (`issue_direct_emergency(action="stop")`, `evaluate_safety_interlock`) remain able to halt runs and release resources cleanly.
2. **`REV-R4-02` (Medium — Raw Clock Observation vs Authoritative Monotonic Effective Timestamps):**
   - `tools/v2_policy/evaluator.py`: separated `_observe_raw_clock()` and `_is_clock_rolled_back()` from `_monotonic_event_ts(min_ts=...)` and `_run_monotonic_floor(run_ids)`.
   - Legitimate restrictive operations (`issue_direct_emergency`, `worker_reconnect`, `revoke_device`, `revoke_principal`, `propagate_revocation`, `set_publication_freeze(frozen=True)`) remain possible under host clock rollback while recording strictly monotonic effective timestamps `>= max(last_observed_ts, executed_at, latest_ts)` so `verify_start_lineage()` remains intact across restarts.
   - Prevented granting or refreshing authority via a rolled-back clock: `refresh_auth_state()` raises `ValueError("CLOCK_ROLLBACK_DETECTED: ...")` under rollback without mutating `auth_state_refreshed_at` or `last_auth_sync_ts`; `worker_reconnect()` and `propagate_revocation()` do NOT refresh `worker.last_auth_sync_ts` when clock rollback is active; all authority-increasing paths and `OwnerConfirmation`-attached calls continue to fail closed with `CLOCK_ROLLBACK_DETECTED`.
3. **`REV-R4-03` (Medium — Strict Terminal Receipt, `terminal_ts`, and Honest Durability Verification):**
   - `tools/v2_policy/evaluator.py`: linked genuine terminal audit receipts (`completion_receipt_id`) on ALL four terminal sources: `authenticated_completion` (`RUN_COMPLETED` / `completed_<state>`), `direct_emergency` (`POLICY_ALLOW` / `allowed_stop`), `emergency_order_reconciliation` (`RECONNECT_RECONCILED_QUARANTINE` / `reconciled_quarantine`), and `safety_interlock` (`INTERLOCK_TRIGGERED_STOP` / `stopped_by_approved_interlock`).
   - `tools/v2_policy/store.py` (`verify_start_lineage`):
     - Requires presence, valid finite non-boolean numeric type (`is_valid_number_value`), and exact match (`terminal_ts >= executed_at`, `terminal_ts == latest_term["occurrence_ts"]`) on EVERY terminal run.
     - Validates `executed_by` immutability across `executed_grants`, `runs`, and `"started"` events, and requires `completed_by == executed_by` for `authenticated_completion`.
     - Verifies full persisted terminal receipt content (`decision == "allow"`, exact `action`, `reason_code`, `disposition`, `run_id`/`attempt_id`/`grant_id`/`claim_id`, `actor_id`/`actor_role`, `target_alias`, monotonic `occurrence_ts`, `public_evidence.final_state`), rejecting substituted START receipts (`POLICY_ALLOW`), DENY receipts, wrong-run receipts, and uncommitted receipts present only in `pending_audit_reconciliation`. On restrictive degraded paths (`allow_local_on_failure=True`), verifies any matching entry in `pending_audit_reconciliation` agrees with the persisted allow receipt.
4. **`REV-R4-04` (Low — Exact Six Normative `const` Ceilings Runtime Parity):**
   - `tools/v2_policy/evaluator.py` (`validate_policy_data`): enforces `NORMATIVE_FRESHNESS_CONSTS` (`max_auth_staleness_seconds == 60`, `max_owner_confirmation_ttl_seconds == 60`, `revocation_propagation_target_seconds == 30`, `max_grant_ttl_seconds == 900`, `max_interact_ttl_seconds == 900`) and `NORMATIVE_CEILING_INT_CONSTS` (`max_runtime_seconds == 259200`, `max_gpus == 2`) with `is_valid_int_value` (rejecting widened, narrowed, boolean, float, string, None, NaN, and infinite values), and adds `is_valid_int_value` checks on `max_claims_per_grant == 1` and `max_starts_per_grant == 1` to eliminate `True == 1` coercion loopholes.
5. **`REV-R4-05` (Low — Pre-Validation Fail-Closed Input Guards):**
   - `tools/v2_policy/evaluator.py` & `tools/v2_policy/models.py`: added `_has_project_scope()` (rejecting `None`, `str`/`bytes`, `int`, `dict`, non-string elements) used across `_precheck_request()`, `complete_run()`, and `_verify_owner_confirmation()`; guarded `req.principal` with `isinstance(..., Principal)` in `evaluate()`, `authorise_proposal()`, and `evaluate_safety_interlock()`; guarded `budget_approval` with `isinstance(..., BudgetApproval)` in `_precheck_request()`, `_check_budget_approval()`, `authorise_proposal()` (even on zero-cost proposals), and `canonical_direct_evaluate_operation()`; validated `target_workers` as a `list`/`tuple` of valid trimmed non-empty strings before dereference in `issue_direct_emergency()` (returning audited fail-closed denial `INVALID_TARGET_WORKERS` with zero side effects) and `canonical_direct_emergency_operation()` (raising explicit `ValueError`). Zero blanket exception suppression used.

### 2.2 Explicit Contract Schema Version Decision (`2.4.0` Preserved vs `2.5.0`)

Per G1 (*"Update offline contract/schema/version coherently only as required (proposed 2.5.0, document backward incompatibility explicitly, never silent policy reinterpretation)"*) and G3 (*"Allowed authored writes only tools/v2_policy/, applicable docs/v2/contracts/, new tests/r5_regression/ and reports/v2/RIALU-000-R5/, this brief status"*):
- All five corrections (`REV-R4-01..05`) implement invariants **already declared** in `docs/v2/contracts/policy-v2.json` (`2.4.0`) and `docs/v2/contracts/policy-schema-v2.json` (`2.4.0`) — in particular, the 6 normative `const` ceilings were already present in `policy-schema-v2.json` (`REV-R4-04`), and exact worker/completion identity, monotonic terminal lineage, completion audit receipts, and fail-closed default-deny were already normative in `2.4.0`. No new schema key, public API signature break, or new authority was introduced.
- Bumping `schema_version` to `2.5.0` / `policy_revision` to `RIALU-000-R5` was therefore **not required**, and would have broken two untouched historical tests outside G3 allowed write paths (`tests/v2/test_policy_contract.py:175-176` and `tests/r4_regression/test_rialu_000_r4_remediation.py:680`).
- Preserving `docs/v2/contracts/policy-v2.json` and `docs/v2/contracts/policy-schema-v2.json` unchanged at `2.4.0` (`RIALU-000-R4`) while recording `IMPLEMENTATION_REVISION = "RIALU-000-R5"` and `CONTRACT_SCHEMA_VERSION = "2.4.0"` in `tools/v2_policy/__init__.py` achieves zero silent policy reinterpretation, 100% Draft 2020-12 / stdlib runtime parity, zero writes outside G3 scope, and **597/597** clean unfiltered execution (`587` baseline + `10` new R5 tests).

---

## 3. Gate G2 — Qualification Results on Pinned Tested Implementation (`b04a10ef`)

| Verification Check | Command / Target | Result | Notes |
| --- | --- | --- | --- |
| **Stdlib-Only Import** | `/usr/bin/python3 -c "from tools.v2_policy import PolicyEvaluator, DurablePolicyStore, validate_policy_data, IMPLEMENTATION_REVISION, CONTRACT_SCHEMA_VERSION; ..."` | **PASS (`2.4.0 RIALU-000-R4 / RIALU-000-R5`)** | Zero third-party runtime dependencies |
| **Draft 2020-12 Schema & Runtime Agreement** | `Draft202012Validator.check_schema` + `.validate(policy)` + `validate_policy_data(policy)` | **VALID (`2.4.0 RIALU-000-R4`)** | 1:1 parity incl. all 6 normative `const` ceilings |
| **Raw Unfiltered Full Repo Suite** | `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 pytest tests/ -q` | **`597 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings, `23.28s`, `EXIT=0`) | Exact unique count: `413` v1/non-v2 + `135` `tests/v2/` + `7` `r2_review` + `10` `r3_review` + `14` `r4_regression` + `8` `r4_review` + `10` new `r5_regression` |
| **Untouched Frozen R4 RED Probes (Explicit)** | `pytest tests/r4_review/red_findings_r4_review.py -v` | **`9 passed, 0 failed`** (`0.05s`) | **9/9 RED -> GREEN** by source correction alone; byte-for-byte untouched |
| **New R5 Remediation & Race Suite** | `pytest tests/r5_regression/ -v` | **`10 passed, 0 failed`** (`0.82s`) | `6` boundary/fault/restart tests + `4` non-vacuous alternated races (`400` rounds, both orderings observed) |
| **Untouched Frozen R4 Independent Suite** | `pytest tests/r4_review/test_r4_independent_verification.py -q` | **`8 passed, 0 failed`** (`0.72s`, `400` races) | Byte-for-byte untouched |
| **Untouched Frozen R3 RED Probes (Explicit)** | `pytest tests/r3_review/red_findings_r3_review.py -q` | **`9 passed, 0 failed`** (`0.04s`) | Byte-for-byte untouched |
| **Untouched R3 Compat Suite (Explicit)** | `pytest tests/r3_review/compat_r2_historical_r3.py -q` | **`8 passed, 0 failed`** (`0.37s`) | Byte-for-byte untouched |
| **Untouched Frozen R3 Independent Suite** | `pytest tests/r3_review/test_r3_independent_verification.py -q` | **`10 passed, 0 failed`** (`0.77s`, `600` races) | Byte-for-byte untouched |
| **Untouched R4 Author Regression Suite** | `pytest tests/r4_regression/ -q` | **`14 passed, 0 failed`** (`1.25s`, `400` races) | Byte-for-byte untouched |
| **Reconciled R2 Independent Positives** | `pytest tests/r2_review/test_r2_independent_verification.py -q` | **`7 passed, 0 failed`** (`0.55s`, `400` races) | Byte-for-byte untouched vs `552dc99d` |
| **Untouched Frozen R2 RED Suite (Explicit)** | `pytest tests/r2_review/red_findings_r2_review.py -q` | **`15 passed, 5 failed`** (`0.07s`) | Byte-for-byte untouched; same 5 obsolete R2 setup fixtures (`01d, 02a, 02b, 07b, 08b`) semantically closed in `compat_r2_historical_r3.py` (`8/8`) & `test_rialu_000_r3_r2_review_regression.py` (`27/27`) |
| **v2 Policy Suite (Incl. 27 Migrated & 6 Author Races)** | `pytest tests/v2/ -q` | **`135 passed, 0 failed`** (`2.47s`) | `27/27` migrated (`23` restored numerics + `p2_fit` + branch checks), `6/6` author races (`600` rounds), `96` retained R1/R2 |
| **Policy Statement Coverage (Comparable Scope)** | `coverage run --source=tools/v2_policy -m pytest tests/v2/ tests/r2_review/test_*.py tests/r3_review/test_*.py tests/r4_regression/ tests/r4_review/test_*.py tests/r5_regression/ -q` | **`184 passed`, `87%` total stmt coverage** (`3,027` stmts, `405` miss) | `__init__.py` `100%` (`6/6`), `models.py` `97%` (`415/11`), `store.py` `86%` (`633/91`), `evaluator.py` `85%` (`1,973/303`) vs prior `86%` |

### 3.1 Coverage Gap Explanation (Coverage Does NOT Prove Security)

Statement coverage on `tools/v2_policy/` rose from `86%` (`2,845` stmts, `387` miss) to **`87%`** (`3,027` stmts, `405` miss). Remaining uncovered statements consist primarily of:
- `tools/v2_policy/evaluator.py` (`303` miss): defensive fail-closed error branches for rarely triggered malformed sub-structures inside `validate_policy_data()` (e.g., individual corrupted boolean flags or empty-string list items), redundant defense-in-depth checks behind earlier `_precheck_request()` gates, and secondary degraded-transaction / write-failure error branches on helper paths.
- `tools/v2_policy/store.py` (`91` miss): OS-level `OSError` / temp-file `unlink()` failure handlers during `commit_durable()`, and defensive corrupt-store checks in `verify_start_lineage()` for malformed hand-edited snapshot structures (duplicate `claim_id`/`run_id`/`attempt_id`, missing approval/claim records, pending receipt mismatches).
- `tools/v2_policy/models.py` (`11` miss): defensive non-string dict key rejection in `canonicalize_value()` and unused property/serialization fallbacks.

**Explicit Security Disclaimer:** Statement coverage is a diagnostic completeness metric only; **87% coverage does NOT prove security**, absence of logic bugs, or fitness for live/privileged deployment.

---

## 4. Line-Level Implementation Delta & File SHA-256 Hashes

### 4.1 Line-Level Delta (`552dc99d..b04a10ef`, Tested Implementation Commit)

- **`tools/v2_policy/__init__.py` (+6 / -1):** Updated module docstring to R5 and exported `IMPLEMENTATION_REVISION = "RIALU-000-R5"` and `CONTRACT_SCHEMA_VERSION = "2.4.0"`.
- **`tools/v2_policy/models.py` (+17 / -6):** Line 1321: guarded `req.budget_approval.budget_approval_id` with `isinstance(req.budget_approval, BudgetApproval)`; lines 1373–1389: validated `target_workers` as a `list`/`tuple` of valid trimmed non-empty strings in `canonical_direct_emergency_operation()`, raising explicit `ValueError` instead of `TypeError`.
- **`tools/v2_policy/store.py` (+204 / -29):** Line 40: imported `is_valid_number_value`; lines 516–535: added `executed_by: Optional[str] = None` to `mark_grant_executed()`; lines 639–643: persisted immutable `executed_by` and `executor_role` on `runs[run_id]` at `"started"` event; lines 709–1025: hardened `verify_start_lineage()` to validate `executed_by` immutability across `executed_grants`/`runs`/`started` events, exact `completed_by == executed_by` binding, finite non-boolean numeric timestamps and mandatory `terminal_ts` presence/match, and full persisted terminal receipt content across all 4 terminal sources while rejecting START receipts, DENY receipts, and uncommitted pending-only receipts.
- **`tools/v2_policy/evaluator.py` (+619 / -382, net +237 including indentation of `issue_direct_emergency` guard):** Lines 152–172: added `NORMATIVE_FRESHNESS_CONSTS`, `NORMATIVE_CEILING_INT_CONSTS`, and `_has_project_scope()`; lines 431–535: enforced all 6 normative `const` ceilings and `is_valid_int_value` on `max_claims_per_grant`/`max_starts_per_grant` in `validate_policy_data()`; lines 797–853: added `_observe_raw_clock()`, `_is_clock_rolled_back()`, `_monotonic_event_ts()`, and `_run_monotonic_floor()`; lines 1239, 1466, 2039, 2075, 2276–2300, 2829–2870, 3681, 5498: added pre-validation `isinstance` / `_has_project_scope()` guards for `principal`, `assigned_projects`, and `budget_approval`; lines 2372–2386 & 3699–3716: persisted `executed_by` on start and enforced exact `executed_by` match in `complete_run()`; lines 2507–2517: blocked `refresh_auth_state()` under clock rollback; lines 3942–4285, 4367–4845, 4900–5005, 5667–5703: applied monotonic effective timestamps, zero auth-sync refresh under rollback, `target_workers` pre-validation in `issue_direct_emergency()`, and genuine terminal `completion_receipt_id` linkage on `direct_emergency`, `emergency_order_reconciliation`, and `safety_interlock`.
- **`tests/r5_regression/` (+1,171 / -0):** Added `__init__.py`, `test_rialu_000_r5_remediation.py` (6 comprehensive positive/negative boundary tests), and `test_rialu_000_r5_races.py` (4 × 100 = 400 non-vacuous alternated race rounds).

### 4.2 Original (`552dc99d`) vs New (`b04a10ef`) SHA-256 Hashes

| File | Original SHA-256 (`552dc99d`) | New SHA-256 (`b04a10ef`) | Status |
| --- | --- | --- | --- |
| `tests/r4_review/red_findings_r4_review.py` | `037350b5e6b410575017bcb8b9f7c53dcf50fe915b1bef9f54403b77483b51ad` | `037350b5e6b410575017bcb8b9f7c53dcf50fe915b1bef9f54403b77483b51ad` | **FROZEN (UNCHANGED)** |
| `tests/r4_review/test_r4_independent_verification.py` | `5419fcc556d1f9fc50e5fbd80d7c9bb6bc41b3a4657ddc481f20ea0a0e590e10` | `5419fcc556d1f9fc50e5fbd80d7c9bb6bc41b3a4657ddc481f20ea0a0e590e10` | **FROZEN (UNCHANGED)** |
| `tests/r4_review/__init__.py` | `1ef86eb8c083344cd3909f39f700cd42e423ed47d85455e8659c05ca7155cf0e` | `1ef86eb8c083344cd3909f39f700cd42e423ed47d85455e8659c05ca7155cf0e` | **FROZEN (UNCHANGED)** |
| `tests/r3_review/red_findings_r3_review.py` | `526837db59fbaa6abb5a08b3b80510b4a4e0c7952454791fa585d28c4e82d012` | `526837db59fbaa6abb5a08b3b80510b4a4e0c7952454791fa585d28c4e82d012` | **FROZEN (UNCHANGED)** |
| `tests/r3_review/test_r3_independent_verification.py` | `cf84a0a3089e17af31435e114b6988b3a5815d866333b153dfd75d496643422f` | `cf84a0a3089e17af31435e114b6988b3a5815d866333b153dfd75d496643422f` | **FROZEN (UNCHANGED)** |
| `tests/r3_review/compat_r2_historical_r3.py` | `36e95b5eb72e95367dc6ce4bc2072f0a1aecef714bec0e05cdb92b0d4569b348` | `36e95b5eb72e95367dc6ce4bc2072f0a1aecef714bec0e05cdb92b0d4569b348` | **FROZEN (UNCHANGED)** |
| `tests/r2_review/red_findings_r2_review.py` | `1660892d2391bbfee8381668e3c25b2af6c648292432ec9a9a80a2e553a87ef5` | `1660892d2391bbfee8381668e3c25b2af6c648292432ec9a9a80a2e553a87ef5` | **FROZEN (UNCHANGED)** |
| `tests/r2_review/test_r2_independent_verification.py` | `efd80517fee91dfe26d372c859b5337095294d147c31ff814fccbf2100d24bcf` | `efd80517fee91dfe26d372c859b5337095294d147c31ff814fccbf2100d24bcf` | **PRESERVED (UNCHANGED)** |
| `docs/v2/contracts/policy-v2.json` | `3e4f3366ec8a43389a42e8be98628ae958331a27fb7baef5a9157d5344ff19ab` | `3e4f3366ec8a43389a42e8be98628ae958331a27fb7baef5a9157d5344ff19ab` | **2.4.0 UNCHANGED** |
| `docs/v2/contracts/policy-schema-v2.json` | `102f2df94a519e92b04039e7f11b87273be52c378bb6cad82de6fe8a52f09025` | `102f2df94a519e92b04039e7f11b87273be52c378bb6cad82de6fe8a52f09025` | **2.4.0 UNCHANGED** |
| `tools/v2_policy/__init__.py` | `31f7758dfa24c8855dcde9828ae928d6dab52af340d987cd5922da6c546d058a` | `c5267766926439d65cb688f7c2899dc7c7ba0093ff7ef509937b64bfbf0913e6` | **MODIFIED (ALLOWED)** |
| `tools/v2_policy/models.py` | `6e335f98f6c563c409a9353e12e13279a938c8f5db2aad6e5d00d3a63cde14cf` | `775fe36064ee7da7bf993337b530ab962a24a374ad7691f2523b991c106c6108` | **MODIFIED (ALLOWED)** |
| `tools/v2_policy/store.py` | `8322a3ce5a7d4c70197d34d8bddffc68e11f9b288e36709da3af6ce1f2f85ccf` | `e0a1216317e2273fa5abad1ea30b52f538a9f063fc202dd3815a1ed95b999846` | **MODIFIED (ALLOWED)** |
| `tools/v2_policy/evaluator.py` | `4c5c158722f9a1c8e1d58d95c77b3746f24f3ef333b7fe80995c49c65db89bbf` | `636b884c4b0f8caaf5adf62ba16f84e5648981989110f9086de010cb632e1ca3` | **MODIFIED (ALLOWED)** |
| `tests/r5_regression/__init__.py` | *(new)* | `c66b37e6862895f2fa3daee8ecdf0407bc6475b1397cd194ebc2c4a8a7acf707` | **ADDED (ALLOWED)** |
| `tests/r5_regression/test_rialu_000_r5_remediation.py` | *(new)* | `0271783f652adcfec39533c3b374ebcae0f00e17935088dcb9c0ce9e2c7970e2` | **ADDED (ALLOWED)** |
| `tests/r5_regression/test_rialu_000_r5_races.py` | *(new)* | `96f70d220f8aebc09c6aaa6728e4e554caa8ffd5443eb6bedf6ee5ec55fb6a89` | **ADDED (ALLOWED)** |

---

## 5. Unresolved Limitations, Allowed Writes & Owner Recommendation

- **Allowed Writes Strictly Honored:** Every authored change lies strictly inside `tools/v2_policy/`, new `tests/r5_regression/`, `reports/v2/RIALU-000-R5/`, and `briefs/RIALU-000-R5.md` status. Zero edits to Timire, live controls, workspace/backfill, deployment, dependencies, DB migrations, v1 code, prior tests, or prior reports.
- **Unresolved Offline Limitations (Explicitly Deferred & Unproved):**
  1. **Asymmetric Wire Cryptography & Real Device Trust (`RIALU-008`, `TIMIRE-SEC-001`):** Offline SHA-256 digests prove structural integrity only; Ed25519/JWS/mTLS and FIDO2/WebAuthn attestation remain unproved.
  2. **Cross-Process Atomicity & OS/Power-Loss Durability (`TIMIRE-SEC-001`, `RIALU-007`, `RIALU-008`):** `threading.RLock` + JSON snapshot replacement proves single-process multi-threaded atomicity only; cross-process SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL`, distributed UUIDv7 receipt IDs (`SEC-R1-17`), and power-loss crash recovery remain unproved.
  3. **Live Overlay Revocation Routing & Legacy Control Retirement (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`):** Live Féith direct emergency transport, partitioned revocation propagation vs 30s non-SLA target, retirement of inherited hosted machine-authority routes, and `RIALU-SEC-001` hosted/MCP hardening remain held.
  4. **Real Hardware Safety Interlock Thresholds (`RIALU-008` / Owner Decision):** Synthetic dimensionless metrics only; no real thermal or power thresholds are selected or proved.
- **Owner Recommendation:**
  - Record **`PASS_ENGINEERING`** for the bounded `RIALU-000-R5` offline author milestone at tested commit **`b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc`** (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`).
  - **Do NOT treat this author milestone as an independently reviewed or accepted contract.** When ready, release the parked independent `RIALU-000-R5-REVIEW` on Iris against the exact pushed report tip SHA and tested SHA `b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc` (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`).
  - Keep all downstream privileged/live/commercial holds strictly intact.

Complete finding-by-finding closure and `SEC-R1-01..18` / `REV-R2` / `REV-R3` / `REV-R4` traceability matrix is in [finding-matrix.md](finding-matrix.md). Complete 230-test policy/authority manifest is in [test-manifest.txt](test-manifest.txt). Structured machine-readable summary is in [summary.json](summary.json).
