# RIALU-000-R3 — Offline Canonical Single-Use Authority & Execution Lineage Report

**Brief:** [briefs/RIALU-000-R3.md](../../../briefs/RIALU-000-R3.md) (Gates G0–G4)
**Date:** 2026-12-30
**Execution:** Poppy (CPU-only, isolated worktree `/home/Projects/rialu-wt-000-r3`, branch `dev/v2.0-rialu-000-r3`)
**Policy Contract:** [docs/v2/contracts/policy-v2.json](../../../docs/v2/contracts/policy-v2.json) (`schema_version: 2.3.0`, `policy_revision: RIALU-000-R3`)
**Author Engineering Status:** **`PASS_AUTHOR_ENGINEERING`**
**Independent Review Status:** **`PENDING`** *(fresh non-author independent review on pinned tested SHA required prior to owner acceptance; no self-certification)*
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, and all live/privileged controls remain strictly held; zero live security clearance)*

---

## 1. Pinned Git References & Scope Verification

| Reference | Exact SHA / Value |
| --- | --- |
| Canonical Wave 3 baseline | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` |
| Wave 5 registration (`origin/dev/v2.0-wave5-spec`) | `f8acd895c0da822ad6a988973b0da646fcd76c30` |
| R2 tested implementation | `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` |
| R2 author report commit | `0c86a9224d3a41ea6d794845d95aefcfe5271f9c` |
| Pinned independent R2 review (`origin/dev/v2.0-rialu-000-r2-review`) | `f86d93ef727f4779fda0b37eb362bd29c6d4491b` |
| R3 review-merge commit | `ede5449` |
| R3 G0 contract design checkpoint | `dc38452` |
| **R3 pinned tested implementation SHA** | **`49bcb789bd7aebc01d9d223e2d8db92dda408eaa`** (`tree b6732ac46176db3ab556379802668eb85d623ddc`) |

All 23 modified/added files in `ede5449..49bcb789` reside strictly within `Allowed writes` (`tools/v2_policy/`, `docs/v2/contracts/`, `docs/v2/{adr-000-trust-architecture,architecture,authority-matrix,traceability,trust-boundaries}.md`, `tests/v2/`, `reports/v2/RIALU-000-R3/`, plus `briefs/RIALU-000-R3.md` status update). `tests/r2_review/`, `reports/v2/RIALU-000-R2*`, `db.py`, `v2_records/`, `routers/`, and all live/production files remain completely untouched.

---

## 2. Architecture Summary (Unified Model — Not Piecemeal Patches)

1. **G1 — Typed Canonical Operation & Single-Use Proof Contract (`REV-R2-01`, `02`, `08`):**
   - Introduced `CanonicalOperation` (13 explicit `VALID_OPERATION_KINDS` covering every consequential helper AND direct `evaluate()` path) and pure canonical operation builders (`canonical_*_operation`) shared between trusted proof creation and verifier validation.
   - Separated trusted proof creation (`create_owner_confirmation` in `tools/v2_policy/models.py`) from untrusted `Proposal` and from `PolicyEvaluator` verifier consumption (standard SHA-256 canonical JSON integrity only; zero custom cryptography).
   - Every `OwnerConfirmation` binds `proof_id`, `operation_kind`, `operation_digest`, `proof_digest`, bounded `expires_at` (`<= 60s` half-open `[confirmed_at, expires_at)` enforced uniformly across ALL consequential paths including `revoke_device`, `revoke_principal`, `set_publication_freeze`, `mark_claim_launch_uncertain`, and direct `evaluate()`), and all three monotonic epochs (`approval_epoch`, `revocation_epoch`, `publication_epoch`).
   - Single-use proof consumption (`DurablePolicyStore.consumed_owner_confirmations`) commits atomically inside `store.transaction()` ONLY on allowed mutations (never consumed on denied mutations; rolled back on `PersistenceWriteError`). Replay (`OWNER_CONFIRMATION_REPLAY_DENIED`) and conflict (`OWNER_CONFIRMATION_CONFLICT`) deny across calls and restarts.
   - Applied identically when an `owner` attaches an `OwnerConfirmation` (no second competing authority). Explicitly documented the only two strictly restrictive local safety exceptions that cannot confer new authority (`worker_reconnect_fail_closed_quarantine` and `worker_self_only_local_containment`).
2. **G2 — Authoritative Approval-Time Run Lineage & Exact Budget Binding (`REV-R2-03`, `04`):**
   - Assigned immutable, globally unique non-empty `bound_run_id` **at approval (`authorise_proposal`)** for every `execute` grant (using persisted `store.next_run_id()` when not explicitly supplied), validated across `issued_grants`, `claims`, `runs`, and `workers`.
   - Timire `consume_grant` rejects malformed/mismatched/colliding `payload["run_id"]` and binds unique immutable `claim.attempt_id` alongside `claim.run_id == grant.bound_run_id`.
   - Worker `execute_on_worker` strictly forbids caller substitution of either `run_id` (`RUN_ID_BINDING_MISMATCH`) or `attempt_id` (`ATTEMPT_ID_BINDING_MISMATCH`). `store.verify_start_lineage()` verifies end-to-end `Grant -> Claim -> Execution -> Run` linkage including both IDs, `worker_alias`, `executor_role`, and monotonic terminal event ordering.
   - `_check_budget_approval(..., forbid_budget_substitution=True)` enforces that post-mint stages use strictly the exact persisted `BudgetApproval` referenced by `grant.budget_approval_id` (`BUDGET_APPROVAL_MISMATCH` on caller substitution), rechecking scope, expiry, revocation, epoch, digest, and cumulative spend at every stage.
3. **G3 — Role-Based Publication Freeze, Truthful Durability, Unified Recovery/Completion & Schema `2.3.0` (`REV-R2-05`..`08`):**
   - Publication freeze, `publication_epoch`, and `immutable_extract_digest` gate on actual publisher role/action (`executor_role == "publication_reviewer"` / `publish` / `publication_unfreeze`) and approved destination match rather than literal `"publisher-isolated"` alias.
   - `propagate_revocation()` inspects `tx_info["durable_ack"]` strictly after `store.transaction()` exits, reporting `confirmed=False, durable_ack=False, persistence_degraded=True` on write failure while buffering evidence atomically inside `_lock`.
   - Direct `evaluate(action="resume")` enforces identical connection, unreconciled-order, scope, and epoch preconditions as `resume_worker()` / `release_fleet_lockdown()` / `set_publication_freeze(frozen=False)` before single-use grant consumption.
   - `complete_run()` atomically validates worker ownership, run existence, non-terminal state, optional authenticated `worker_principal` and `attempt_id`, and allocation consistency (`ValueError` on mismatch with zero state divergence).
   - Enforced strict `allowed_authority_signals` allowlist (`["private_identity"]`), trimmed non-empty identities (`is_valid_id()`), interlock monotonic clock watermark check vs `store.last_observed_ts`, and complete `2.3.0` normative validation (including `quarantine_reconnecting_worker_under_lockdown`) rejecting `2.0.0`, `2.1.0`, and `2.2.0`.

---

## 3. Verification Results on Pinned Tested Implementation (`49bcb789`)

| Verification Check | Command / Target | Result |
| --- | --- | --- |
| **Stdlib-Only Import** | `/usr/bin/python3 -c "from tools.v2_policy import PolicyEvaluator; ..."` | **PASS (`2.3.0 RIALU-000-R3`)** |
| **JSON Schema Draft 2020-12** | `Draft202012Validator.check_schema` + `.validate(policy-v2.json)` | **VALID (`2.3.0 RIALU-000-R3`)** |
| **Full v2 Policy Suite (Auto-Collected)** | `TZ=UTC RIALU_TEST=1 pytest tests/v2/ -v` | **`135 passed, 0 failed, 0 skipped, 0 errors`** (`2.59s`; 64 R1 + 32 R2 + 27 migrated R2-review regression + 6 canonical/lineage/validation + 600 new R3 barrier race rounds) |
| **Full Repo Suite (Excl. Preserved R2 Fixture)** | `TZ=UTC RIALU_TEST=1 pytest tests/ --ignore=tests/r2_review/test_r2_independent_verification.py -q` | **`548 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings, `22.79s`) |
| **Completely Unfiltered Repo Suite** | `TZ=UTC RIALU_TEST=1 pytest tests/ -q` | **`553 passed, 2 failed`** (`12` warnings, `19.15s`) — see §4 below for exact analysis of the 2 untouched R2-fixture incompatibilities |
| **Frozen R2 Red Suite (Explicit Target)** | `TZ=UTC RIALU_TEST=1 pytest tests/r2_review/red_findings_r2_review.py -v` | **`15 passed, 5 failed`** (`0.05s`) — zero security invariant failures; all 5 failures are strictly old R2 positive-setup incompatibilities, mapped 1:1 to `20/20` passing migrated tests in `tests/v2/test_rialu_000_r3_r2_review_regression.py` (see §4) |

---

## 4. Transparent Analysis of Preserved Frozen R2-Era Fixtures (`tests/r2_review/`)

Per `briefs/RIALU-000-R3.md` G4 & `Allowed writes`, `tests/r2_review/` is preserved strictly untouched as frozen historical evidence. Because R3 (`2.3.0`) intentionally breaks two insecure R2 (`2.2.0`) behaviors (`REV-R2-01/02`: unbound `OwnerConfirmation` MUST be denied; `REV-R2-03`: worker-chosen `run_id` at `execute_on_worker` without approval/claim binding MUST be denied), old R2-era test fixtures that relied on those behaviors in **positive setup steps** fail on R3 by design:

1. **In untouched `tests/r2_review/red_findings_r2_review.py` (`15 passed, 5 failed`):**
   - `01d`, `02a`, `02b` (3 tests): positive setup constructs legacy unbound `OwnerConfirmation(...)` and asserts `.allowed` before testing cross-op/replay denial. Under R3, unbound `OwnerConfirmation` is immediately denied (`OWNER_CONFIRMATION_INVALID`) — which is the exact invariant proved by `01b` (whose inputs are identical in shape to `02b`'s setup).
   - `07b`, `08b` (2 tests): positive setup omits `bound_run_id` at `authorise_proposal`, then calls `execute_on_worker(..., run_id="run-07b"/"run-08b")` and asserts `.allowed`. Under R3, worker `run_id` substitution is strictly denied (`RUN_ID_BINDING_MISMATCH`).
   - All 20 findings & subfindings (`REV-R2-01a..e`, `02a..d`, `03a..d`, `04`, `05`, `06`, `07a..b`, `08a..b`) pass **`20/20`** with BOTH positive controls and negative controls in auto-collected [tests/v2/test_rialu_000_r3_r2_review_regression.py](../../../tests/v2/test_rialu_000_r3_r2_review_regression.py).
2. **In untouched `tests/r2_review/test_r2_independent_verification.py` (`5 passed, 2 failed`):**
   - `test_r2_review_worker_self_containment_vs_owner_and_fleet_denials` and `test_r2_review_100_rounds_concurrent_reconnect_and_resume_recovery_race` fail strictly on `execute_on_worker(..., run_id="run-...")` without approval-time `bound_run_id` (`RUN_ID_BINDING_MISMATCH`).
   - Additionally, we explicitly note that `test_r2_review_100_rounds_concurrent_execute_vs_mark_launch_uncertain` in the untouched R2 file passed vacuously because `execute_on_worker` returned `RUN_ID_BINDING_MISMATCH` (`False`) while `mark_claim_launch_uncertain` returned `True`. In our migrated auto-collected `test_r3_reg_indep_05_*` in `test_rialu_000_r3_r2_review_regression.py`, `bound_run_id` is properly bound at approval so all 100 rounds genuinely race eligible `execute` vs `mark_claim_launch_uncertain`.
   - All 7 independent green controls pass **`7/7`** in auto-collected `tests/v2/test_rialu_000_r3_r2_review_regression.py`.

---

## 5. Residual Risks & Explicitly Unproved Production Boundaries

Green offline tests in `RIALU-000-R3` do **NOT** constitute live security clearance. The following remain explicitly unproved and deferred to named downstream gates:

1. **Asymmetric Wire Cryptography & Hardware Device Keys (`RIALU-008`, `TIMIRE-SEC-001`):** Offline SHA-256 canonical digests prove model binding structure only; Ed25519/JWS/mTLS + FIDO2/WebAuthn verification over untrusted wire transport remains deferred (zero custom crypto).
2. **Cross-Process Atomicity & OS/Power-Loss Crash Durability (`TIMIRE-SEC-001`, `RIALU-007`, `RIALU-008`):** `threading.RLock` + JSON snapshot temp-file replacement proves in-process multi-threaded atomicity only; cross-process SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL`, distributed UUIDv7 receipts, and power-loss crash recovery remain deferred.
3. **Live Overlay Revocation Routing & Legacy Route Retirement (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`):** Live Féith direct emergency transport, partitioned revocation latency against the 30s non-SLA target, retirement of inherited hosted machine-authority routes, and `RIALU-SEC-001` hosted/MCP hardening remain held.
4. **Live Hardware Safety Interlock Thresholds (`RIALU-008` / Owner Decision):** Offline tests use synthetic dimensionless metrics only; no real thermal or power thresholds are selected or proved.

Full finding-by-finding traceability is in [finding-matrix.md](finding-matrix.md). Full 135-test manifest is in [test-manifest.txt](test-manifest.txt). Structured machine-readable summary is in [summary.json](summary.json).
