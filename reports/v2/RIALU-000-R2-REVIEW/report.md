# RIALU-000-R2-REVIEW — Independent Offline Authority Security Qualification Report

**Brief:** [briefs/RIALU-000-R2-REVIEW.md](../../../briefs/RIALU-000-R2-REVIEW.md) — Independent offline authority security qualification (G0–G3)
**Date:** 2026-12-30
**Reviewer Identity & Independence:** Fresh independent non-author security review session (Antigravity / Gemini Neon, assigned Lily slot on CPU-only isolated worktree, branch `dev/v2.0-rialu-000-r2-review`). Zero authorship of `RIALU-000-R2` (`bdd9d12b`, `9ed6f417`, `0c86a922`) or `RIALU-000-R1` (`22b95ca2`). Zero corrective edits made to R2 authority source, schema, contract, docs, or author tests.
**Wave 4 Registration:** `origin/dev/v2.0-wave4-spec` @ `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a`
**Pinned Review Targets & Ancestors Verified:**
- Canonical Wave 3 baseline: `2135f11ca6516f7495f2c680c7817af7a6a90e5d`
- R1 implementation: `22b95ca2b080fd448133fe0435c12c36bcf4ed2d`
- BUILD-001 G1 review: `4ba9e1a676139e2b25e61bccacc4801244c3c027`
- R2 frozen G0 red commit: `bdd9d12b422b3915ae98beda94c7ef2430561ec3`
- R2 pinned implementation commit: `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` (`tree c23d558637c3571a3d9d8bffd0e0546444348c5a`)
- R2 report commit merged for evidence: `0c86a9224d3a41ea6d794845d95aefcfe5271f9c`

**Review Execution Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS`
**Independent Review Verdict on `RIALU-000-R2` (`9ed6f417`):** **`REVISION_REQUIRED`**
**Owner Acceptance Status of `RIALU-000-R2`:** **`BLOCKED_PENDING_REVISION`** *(recommend bounded corrective successor **`RIALU-000-R3`**; do NOT silently repair in integration or down-classify)*
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, and all live controls remain strictly held; zero live security clearance)*

> **Public Repository Safety & Offline Scope Notice:** All tests, probes, and findings use synthetic offline identities, fake time, and disposable local storage only. No live targets, credentials, real hardware thresholds, or operational exploit details are included. Production-only asymmetric cryptography, distributed cross-process atomicity/durability, live overlay revocation routing, and hardware thermal thresholds remain explicitly unproved and deferred.

---

## 1. Executive Verdict & Rationale

`RIALU-000-R2` (`9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`) cleanly reproduced its frozen red-to-green evidence (`22 failed -> 22 passed`, `96/96` v2 tests, `509/509` unfiltered suite, Draft 2020-12 schema `2.2.0`, stdlib-only import, `416` matrix cells, `600` new race rounds) and genuinely closed **12 of the 17** BUILD-001 source findings in the offline model (`SEC-R1-01`, `02`, `04`, `07`, `08`, `10`, `11`, `14`, `15`, `16`, `17a–d`, plus `SEC-R1-18` baseline adversarial coverage, with minor low-severity hardening notes on `01`, `10`, `16`).

However, independent source inspection and novel adversarial testing in G2 uncovered **8 unresolved findings** (**1 Critical, 4 High, 2 Medium, 1 Low**), empirically frozen as **`20 failed, 0 passed`** RED invariant tests in [tests/r2_review/red_findings_r2_review.py](../../../tests/r2_review/red_findings_r2_review.py):

1. **`REV-R2-01` (Critical — `SEC-R1-03` incomplete):** `OwnerConfirmation` only binds `(action, request_id, subject_id, target_alias)` and does **not** bind the canonical immutable consequential operation (`project_id`, `grant_action`, proposal revision/repo/commit/tool/limits/allowed_resources/executor_role, `immutable_extract_digest`, `recovery_scope`, TTL/expiry, budget `max_cost_eur`, interlock `metric_name`/`threshold`/`dwell_seconds`, or `confirmed_not_started`). One valid `OwnerConfirmation` allows `private_verifier` to authorise a completely substituted proposal (different project, commit, tool, GPUs, runtime, or `coding_agent` role), inflate a budget to arbitrary EUR, tamper safety interlock thresholds, substitute an unapproved extract digest, or turn `mark_claim_launch_uncertain` into `reconcile_uncertain_claim(confirmed_not_started=True)` to release uncertain capacity.
2. **`REV-R2-02` (High — `SEC-R1-03` incomplete):** `OwnerConfirmation` is **not** single-use (zero consumed-proof tracking in `DurablePolicyStore`), allowing unlimited replay across calls and `simulate_restart()` (`reconcile_persistence`, `set_publication_freeze`, `revoke_device`, `revoke_principal`, direct `evaluate()`) and cross-operation double-minting (one confirmation mints both a `BudgetApproval` and an `interact`/`stop` `Grant`). It binds **no** `approval_epoch`, `revocation_epoch`, or `publication_epoch` (surviving emergencies, revocations, and freezes), carries no `expires_at`, and is accepted arbitrarily stale (e.g., 1 day old) on every `require_fresh=False` admin path (`revoke_device`, `revoke_principal`, `set_publication_freeze`, `mark_claim_launch_uncertain`, direct `evaluate(quarantine|revoke)`).
3. **`REV-R2-03` (High — `SEC-R1-06` & PRD/R2 exact-binding requirement):** Optional `Grant.bound_run_id: Optional[str] = None` is **incompatible** with the PRD/R2 exact-binding requirement. By default (`bound_run_id=None`), `ClaimRecord.run_id` stays `None` after `consume`, leaving the worker caller free to choose an arbitrary `run_id` at `execute` time (or silently fall back to `grant.request_id`) without atomic, immutable authoritative assignment before start. Additionally: (a) `authorise_proposal()` checks `bound_run_id` only against `store.runs`, allowing duplicate `bound_run_id` across distinct grants/claims; (b) `consume_grant()` silently ignores mismatched or malformed `payload["run_id"]` and performs zero uniqueness checks on it; and (c) `attempt_id` is completely unbound between `consume` and `execute` (`claim.attempt_id != executed_grants[id]["attempt_id"]` on every normal run, caller substitution at `execute` succeeds, and `verify_start_lineage()` never checks `claim.attempt_id == exec_rec["attempt_id"]`).
4. **`REV-R2-04` (High — `SEC-R1-12` bypass):** `_check_budget_approval()` prefers caller-passed `req.budget_approval` without checking `ba.budget_approval_id == grant.budget_approval_id`. A grant bound to an expired or device-revoked `BudgetApproval` (`ba-1`) can still `consume` and `execute` by substituting another valid `BudgetApproval` (`ba-2`), and that spend is never recorded in `budget_spend_committed["ba-2"]`, enabling budget-ceiling overrun on `ba-2`.
5. **`REV-R2-05` (High — `SEC-R1-05` bypass):** `authorise_proposal()`, `_is_publisher_grant()`, and `invalidate_grants_and_claims(publication_only=True)` gate publisher `export` on literal `target == "publisher-isolated"` rather than `executor_role == "publication_reviewer"` (or enforcing `target == "publisher-isolated"`). A `publication_reviewer.export` grant targeting any other alias (e.g., `"public-mirror-01"`) bypasses mint-during-freeze checks, survives `set_publication_freeze(frozen=True)`, ignores `publication_epoch`, and executes immediately after unfreeze.
6. **`REV-R2-06` (Medium — `SEC-R1-09` residual):** `propagate_revocation()` returns `status` from inside `with self.store.transaction(allow_local_on_failure=True):` before `__exit__` runs `commit_durable()`. Under `persistence_unavailable=True`, `store.degraded_persistence` and `reconciliation_required` flip `True`, yet callers receive `{"confirmed": True, "delivery_state": "confirmed_within_target"}`.
7. **`REV-R2-07` (Medium — `SEC-R1-13` / `SEC-R1-06` residual):** (a) Direct `evaluate(action="resume")` with a `worker_resume` grant succeeds and consumes the grant on a disconnected worker with unreconciled `OutstandingOrder`s (bypassing checks in `resume_worker()`); (b) `complete_run(worker_alias=wrong_worker, run_id=...)` marks `store.runs[run_id]` terminal while leaving the actual worker's `running_jobs` and `active_allocations` stuck active.
8. **`REV-R2-08` (Low — `SEC-R1-01` / `10` / `16` hardening):** (a) `Principal.auth_signal` uses a denylist rather than an allowlist, accepting `auth_signal=""` or arbitrary unknown signals for `owner`, and `principal_id`/`device_id` accept whitespace-only strings (`"   "`); (b) `evaluate_safety_interlock()` checks `now < stored.approved_at` but not `now < store.last_observed_ts` on host clock rollback; (c) `validate_policy_data()` omits `quarantine_reconnecting_worker_under_lockdown` (which raises raw `KeyError` in `worker_reconnect()` if absent).

**Because 1 Critical and 4 High offline-model findings remain unresolved, `RIALU-000-R2` (`9ed6f417`) MUST NOT be accepted.** Recommend authorizing a tightly bounded corrective successor **`RIALU-000-R3`** (schema `2.3.0`) addressing `REV-R2-01`..`REV-R2-08` against the frozen 20-test RED suite in `tests/r2_review/red_findings_r2_review.py`, followed by fresh independent re-qualification before owner acceptance.

---

## 2. Gate G0 — Pinning, Independence & Diff Verification

- **Host & Environment:** Linux x86_64, CPU-only, `git 2.43.0`, `Python 3.12.3`, isolated disposable virtualenv (`pytest 9.2.0`, `pytest-asyncio 1.5.0`, `pytest-cov 7.1.0`, `fastapi 0.170.6`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`, `jsonschema 4.26.0`), `TZ=UTC`, `RIALU_TEST=1`, zero network services, zero live credentials.
- **Worktree Isolation:**
  - Review branch worktree: isolated worktree (`dev/v2.0-rialu-000-r2-review` branched from `ecd25b48`, cleanly merged `0c86a922` at merge commit `933cced9`).
  - Detached red worktree: disposable detached worktree @ `bdd9d12b422b3915ae98beda94c7ef2430561ec3`.
  - Detached green worktree: disposable detached worktree @ `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`.
  - Existing main and sibling worktrees left untouched.
- **Exact Pinned Ancestry & Diff Check:** Verified all 7 pinned SHAs (`2135f11c`, `22b95ca2`, `4ba9e1a6`, `bdd9d12b`, `9ed6f417`, `0c86a922`, `ecd25b48`), merge-base `2135f11c`, and verified `2135f11c..0c86a922` touched 23 files strictly within R2's exclusive write paths (`tools/v2_policy/`, `docs/v2/`, `tests/v2/`, `reports/v2/RIALU-000-R2/`, `briefs/RIALU-000-R2.md`), preserving all R1/BUILD-001 evidence and zero runtime files.

---

## 3. Gate G1 — Independent Reproduction of Frozen Red/Green Evidence

All G1 checks were executed from scratch on the detached red (`bdd9d12b`) and detached green (`9ed6f417`) worktrees:

| Check | Detached Worktree / Target | Observed Result | Author Claim | Deviation |
| --- | --- | --- | --- | --- |
| **Frozen Finding Suite (Red)** | `bdd9d12b` (`tests/v2/test_rialu_000_r2_security_findings.py`) | **`22 failed, 0 passed, 0 skipped, 0 errors`** (`0.27s`) | `22 failed, 0 passed` | None — every failure inspected and confirmed to be a genuine invariant violation on unchanged R1 (zero setup/assertion artifacts) |
| **Frozen Finding Suite (Green)** | `9ed6f417` (`tests/v2/test_rialu_000_r2_security_findings.py`) | **`22 passed, 0 failed, 0 skipped, 0 errors`** (`0.18s`) | `22 passed, 0 failed` | None |
| **v2 Policy Suite + Coverage** | `9ed6f417` (`tests/v2/` with `--cov=tools/v2_policy`) | **`96 passed, 0 failed, 0 skipped`** (`2.70s`; `85%` total stmt coverage: `__init__.py` 100%, `models.py` 98%, `store.py` 92%, `evaluator.py` 80% [1,484 stmts / 290 miss]) | `96 passed`, `416` cells, `600` new race rounds | None (coverage was not reported in R2 summary; recorded independently here) |
| **Full Unfiltered Suite** | `9ed6f417` (`tests/ -q`) | **`509 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings, `17.64s`) | `509 passed, 0 failed` | None |
| **JSON Schema Draft 2020-12** | `9ed6f417` (`policy-schema-v2.json` + `policy-v2.json`) | **VALID (`2.2.0 RIALU-000-R2`)** | Valid `2.2.0` | None |
| **Stdlib-Only Model Import** | `9ed6f417` (`/usr/bin/python3` outside venv) | **PASS (`2.2.0 RIALU-000-R2`)** | Pass | None |

### Reconciliation of Retained 64 Baseline Tests
Direct diff inspection of `tests/v2/{test_g1_dispatch_and_claims,test_g4_emergency_recovery,test_g5_revised_defaults,test_policy_contract}.py` (`2135f11c..9ed6f417`) confirmed **all 64 original baseline tests were retained** with **zero deletions and zero expectation weakening**. All 5 modified tests strictly tightened expectations for R2 invariants:
1. `test_policy_contract_matches_json_schema_and_completeness`: `2.1.0/RIALU-000-R1 -> 2.2.0/RIALU-000-R2`.
2. `test_publication_controls_and_independent_freeze_check`: added denial check on pre-freeze publish grant after freeze->unfreeze (`GRANT_INVALIDATED`) before minting a fresh post-unfreeze grant.
3. `test_every_matrix_role_exercised_allowed_and_denied`: bound `executor_role="coding_agent"` and added negative check denying `worker` execution (`GRANT_EXECUTOR_ROLE_MISMATCH`).
4. `test_g1_revoked_approval_between_stages_and_expiry_and_claim_mismatch`: added fail-closed `WORKER_REVOCATION_EPOCH_STALE` check prior to `propagate_revocation()`, then verified `GRANT_DEVICE_REVOKED`.
5. `test_g4_privileged_action_types_scope_freshness_and_replay_rechecked`: added negative check denying `publication_reviewer.export` mint without `immutable_extract_digest` (`UNAPPROVED_PUBLICATION`).
*(Plus `test_g5_policy_compatibility_rejects_incompatible_and_v2_0_data` extended to reject both `2.0.0` and `2.1.0`.)*

---

## 4. Gate G2 — Independent Adversarial Audit & Newly Committed Test Evidence

### 4.1 Model Trust Boundary vs Future Signed Wire Transport (`OwnerConfirmation`)
In this offline reference model (`tools/v2_policy/`), `OwnerConfirmation` represents a **trusted model input** simulating an out-of-band owner + enrolled-device confirmation (not yet an asymmetric Ed25519/JWS/WebAuthn signature verified over untrusted wire bytes, which remains deferred to `RIALU-008` / `TIMIRE-SEC-001`). Even strictly within the offline model trust boundary, however, an authoritative policy model MUST enforce:
- **Canonical immutable operation binding** (analogous to `compute_binding_digest` on `Grant`): binding owner ID, enrolled device ID, trusted surface, operation kind, `project_id`, `request_id`, `subject_id`, `target_alias`, `approval_epoch`, `revocation_epoch`, `publication_epoch`, `confirmed_at`, explicit `expires_at`, AND the canonical digest of every consequential parameter (proposal revision/repo/commit/tool/limits/allowed_resources/executor_role, `grant_action`, `immutable_extract_digest`, `recovery_scope`, `budget_approval_id`/`max_cost_eur`, interlock `metric_name`/`threshold`/`dwell_seconds`, or `confirmed_not_started`).
- **Single-use consumption persisted durably in `DurablePolicyStore`** (so a confirmation cannot be replayed across calls, across operations, or across `simulate_restart()`).
- **Mandatory freshness/expiry and epoch validation** across all `private_verifier` consequential actions (not only those with `requires_fresh_auth_state: true`).

`RIALU-000-R2` currently lacks all three, causing **`REV-R2-01` (Critical)** and **`REV-R2-02` (High)**.

### 4.2 Exact-Binding Assessment of Optional `bound_run_id` & `attempt_id` (`REV-R2-03`)
The brief explicitly requires determining whether optional `bound_run_id` is compatible with the PRD/R2 exact-binding requirement, not merely collision avoidance. **Assessment: INCOMPATIBLE — revision required.**
- In R2, `Grant.bound_run_id` defaults to `None` and is omitted from `required_grant_bindings`; `consume_grant()` leaves `ClaimRecord.run_id = None` unless a caller supplies `payload["run_id"]` (which itself is unvalidated for mismatch, collision, or type). Consequently, on the default dispatch flow, **neither the Grant nor the Timire Claim authoritatively binds `run_id` before worker start** — the worker caller supplies an arbitrary `run_id` at `execute` time.
- Even if run identity is assigned at Timire claim time rather than at owner approval time, R2 does **not** prove atomic, immutable authoritative assignment before start bound across claim and worker recheck: `claim.run_id` is `None` by default, and `attempt_id` is completely unbound between `consume` and `execute` (`claim.attempt_id` is generated during `consume`, then a fresh or caller-supplied `attempt_id` is recorded in `executed_grants` during `execute`, with zero equality enforcement in `_verify_timire_claim`, `_validate_run_and_attempt_uniqueness`, or `verify_start_lineage()`).
- **Required R3 remediation:** Authoritatively assign and persist a non-empty, immutable, collision-checked `run_id` (either required at `authorise_proposal` or atomically assigned by Timire at `consume` when not pre-bound, rejecting any conflicting/malformed caller `payload["run_id"]`), enforce exact equality `claim.run_id == exec_run_id` and `claim.attempt_id == exec_attempt_id` (rejecting arbitrary caller substitution at `execute`), check `bound_run_id` uniqueness across `issued_grants`, `claims`, `workers`, and `runs`, and assert both `run_id` and `attempt_id` equality in `verify_start_lineage()`.

### 4.3 Independent Test Suites Committed Under `tests/r2_review/`
1. **Green Independent Verification Suite** ([tests/r2_review/test_r2_independent_verification.py](../../../tests/r2_review/test_r2_independent_verification.py), auto-collected by `pytest tests/`):
   - **`7 passed, 0 failed`** (`0.65s`), including **400 new bounded barrier-synchronised race rounds** (100× competing proposals vs shared `BudgetApproval`, 100× `execute` vs `mark_claim_launch_uncertain`, 100× `consume` vs `revoke_device`, 100× `worker_reconnect` vs `resume_worker`), plus worker disconnected self-containment vs owner/fleet denial, malformed numeric/bool/NaN/Inf rejection across all models, cross-project/cross-role denial, and cumulative budget & coding-agent revocation persistence across file-backed `simulate_restart()`.
   - Full unfiltered suite on `dev/v2.0-rialu-000-r2-review`: **`516 passed, 0 failed, 0 skipped, 0 errors`** (`509` R2 + `7` independent green tests; `12` pre-existing warnings, `18.80s`).
2. **Frozen RED Finding Suite** ([tests/r2_review/red_findings_r2_review.py](../../../tests/r2_review/red_findings_r2_review.py), intentionally NOT named `test_*.py` so unfiltered collection is neither broken nor weakened by `xfail`/`skip`; run explicitly via `TZ=UTC RIALU_TEST=1 pytest tests/r2_review/red_findings_r2_review.py -v`):
   - **`20 failed, 0 passed, 0 skipped, 0 errors`** (`0.08s`), empirically proving every finding and subfinding in `REV-R2-01a..e`, `REV-R2-02a..d`, `REV-R2-03a..d`, `REV-R2-04`, `REV-R2-05`, `REV-R2-06`, `REV-R2-07a..b`, and `REV-R2-08a..b`.

Full finding-by-finding traceability covering both `SEC-R1-01`..`SEC-R1-18` and `REV-R2-01`..`REV-R2-08` is recorded in [finding-matrix.md](finding-matrix.md). Complete manifest of all 27 new review tests is recorded in [test-manifest.txt](test-manifest.txt).

---

## 5. Residual Risk & Explicitly Unproved Production Boundaries

Even after a bounded `RIALU-000-R3` closes `REV-R2-01`..`REV-R2-08` in the offline model, **green offline tests NEVER constitute live security clearance**. The following remain explicitly unproved and deferred to named downstream gates:

1. **Asymmetric Wire Cryptography & Hardware Device Keys (`RIALU-008`, `TIMIRE-SEC-001`):** Ed25519 / JWS / mTLS + FIDO2/WebAuthn step-up verification of grants, claims, and owner confirmations over untrusted transport (zero custom crypto).
2. **Distributed / Cross-Process Atomicity & Crash Durability (`TIMIRE-SEC-001`, `RIALU-007`, `RIALU-008`):** Cross-process SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL`, partial unique active-machine index, multi-host uncertain-launch reconciliation, globally unique distributed UUIDv7 / hash-chained receipts, and OS/power-loss crash durability.
3. **Live Overlay Revocation Routing & Legacy Route Retirement (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`):** Live Féith direct emergency control independent of hosted Rialú and Timire, signed monotonic revocation propagation across partitioned workers, retirement of inherited hosted machine-authority routes, and `RIALU-SEC-001` hosted/MCP hardening.
4. **Live Hardware Safety Interlock Thresholds (`RIALU-008` / Owner Decision):** No real hardware thermal or power thresholds are selected or proved.

---

## 6. Recommended Next Action & Rollback

- **Recommended Owner Disposition:** Keep `RIALU-000-R2` (`9ed6f417`) **unaccepted** and authorize a bounded corrective successor **`RIALU-000-R3`** (schema `2.3.0`) targeting `REV-R2-01`..`REV-R2-08`, using `tests/r2_review/red_findings_r2_review.py` (`20 failed`) as its frozen red baseline, followed by fresh independent verification. Do **not** silently patch R2 inside `integration/rialu-w3-integration-001`.
- **Hold Posture:** Maintain strict hold on `TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, and all live controls.
- **Rollback:** This review branch (`dev/v2.0-rialu-000-r2-review`) adds only `tests/r2_review/`, `reports/v2/RIALU-000-R2-REVIEW/`, and `briefs/RIALU-000-R2-REVIEW.md` status; zero authority source, contract, or production files were modified. Deleting the branch or resetting to `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` cleanly reverts all review artifacts.
