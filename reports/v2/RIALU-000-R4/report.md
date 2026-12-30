# RIALU-000-R4 — Bounded Offline Authority Remediation & Complete Regression Reconciliation Report

**Brief:** [briefs/RIALU-000-R4.md](../../../briefs/RIALU-000-R4.md) (Gates G0–G4)
**Controlling Receipt:** [docs/v2/owner-disposition-wave6-2026-12-30.md](../../../docs/v2/owner-disposition-wave6-2026-12-30.md)
**Date:** 2026-12-30
**Execution:** Iris (CPU-only, `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`, fresh implementation session distinct from independent review; isolated worktree `/home/Projects/rialu-wt-000-r4`, branch `dev/v2.0-rialu-000-r4`)
**Policy Contract:** [docs/v2/contracts/policy-v2.json](../../../docs/v2/contracts/policy-v2.json) (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`, Draft 2020-12 schema valid, stdlib-only verified)
**Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS` · `G4: PASS`
**Author Engineering Status:** **`PASS_AUTHOR_ENGINEERING`**
**Independent Non-Author R4 Review Status:** **`PENDING`** *(required prior to owner acceptance; zero self-certification)*
**Owner Acceptance Status:** **`PENDING`**
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, all live/privileged controls, production migration/deployment, and commercial release remain strictly held; zero live security clearance)*

---

## 1. Gate G0 — Pinned Git References, Clean Environment & Baseline Reproduction

### 1.1 Pinned Ancestors & Zero Post-Test Source Drift Verified

| Reference | Exact SHA / Value |
| --- | --- |
| Wave 7 registration (`origin/dev/v2.0-wave7-spec`) | `f9ae3b0e5886b5cd0ce932c71935fa30af8c76cc` |
| Independent R3 review tip (`origin/dev/v2.0-rialu-000-r3-review`) | `be4359a4b792cb8350877a5acd97452d7c7a894d` |
| R3 author report tip (`origin/dev/v2.0-rialu-000-r3`) | `7ba809a964848c3a7efed189ff620bdffa896921` *(verified ancestor of `be4359a4`)* |
| R3 tested implementation (`49bcb789`) | `49bcb789bd7aebc01d9d223e2d8db92dda408eaa` (`tree b6732ac46176db3ab556379802668eb85d623ddc`, verified zero post-test source drift vs `7ba809a9`) |
| Independent R2 review (`origin/dev/v2.0-rialu-000-r2-review`) | `f86d93ef727f4779fda0b37eb362bd29c6d4491b` *(verified historic `20/20` RED + `7/7` indep in disposable worktree)* |
| R4 merge of R3 review tip (`--no-ff`) | `2c41d42c1f5548be755732c56602984826859e0c` *(zero W5 non-privileged or 002/005 merges)* |
| **R4 Pinned Tested Implementation SHA** | **`0011885f133f88ad328e459ddd9ed1546adce276`** (`tree e00bf5acda82529e1c82fc70e0d00049cd0ba19e`) |
| **Report-Only Delta (`0011885f..HEAD`)** | Touches ONLY `briefs/RIALU-000-R4.md` status and `reports/v2/RIALU-000-R4/*` (zero post-test source drift) |

### 1.2 Host Environment, Clean Siblings & Headroom

- **Host & Isolation:** Iris (`linux x86_64`, 24 CPUs, CPU-only `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`, isolated disposable storage via `tmp_path`, zero live endpoints/credentials, no network calls except `git fetch`/`git push`).
- **Headroom at G0:** `1.4T` available on `/` (`60%` used of `3.6T`), `99Gi` available RAM (`125Gi` total, `19Gi` free), `6.2Gi` swap free.
- **Clean Sibling Worktrees Verified:** `/home/Projects/rialu`, `rialu-v2-000`, `rialu-v2-001`, `rialu-v2-001-r1`, `rialu-v2-001-r2`, and `rialu-wt-000-r3-review` all verified clean (`git status --short` empty).
- **Pre-Edit G0 Reproduction on Merged Review Tip (`2c41d42c`):**
  - Raw unfiltered `pytest tests/`: **`563 passed, 2 failed`** (`12` warnings) — exact match.
  - Filtered comparison (`--ignore=tests/r2_review/test_r2_independent_verification.py`): **`558 passed, 0 failed`** — exact match.
  - Frozen new R3 reds (`tests/r3_review/red_findings_r3_review.py`): **`9 failed, 0 passed`** — exact match.
  - Explicit R3 compat (`tests/r3_review/compat_r2_historical_r3.py`): **`8 passed, 0 failed`** — exact match.
  - Independent R3 green suite (`tests/r3_review/test_r3_independent_verification.py`): **`10 passed, 0 failed`** (600 non-vacuous alternated races) — exact match.
  - Policy suite (`tests/v2/`): **`135 passed, 0 failed`** — exact match.
  - Detached historic R2 (`f86d93ef`): **`20 failed`** on `red_findings_r2_review.py`, **`7 passed`** on `test_r2_independent_verification.py` — exact match.

---

## 2. Gates G1 & G2 — Substantive Authority Remediation & `2.4.0` Contract

1. **G1 — `REV-R3-01` (High): Authenticated Run Completion & Terminal Lineage (`tools/v2_policy/evaluator.py`, `tools/v2_policy/store.py`):**
   - Public `PolicyEvaluator.complete_run()` now strictly requires a valid, non-revoked, allowlisted (`private_identity`), bound `worker_principal` matching the authoritative `executor_role` (`worker` vs `coding_agent`), `worker_alias`, and project scope, exact matching `attempt_id`, connected worker (`WORKER_DISCONNECTED` if offline), fresh auth sync (`<= 60s`), current `revocation_epoch` (`WORKER_REVOCATION_EPOCH_STALE`), non-degraded persistence (`reconciliation_required == False`), active run/allocation ownership across `runs`, `executed_grants`, `claims`, `running_jobs`, and `active_allocations`, and monotonic non-rollback timestamps (`now >= executed_at`, `now >= latest_ts`, no terminal event order violation). Zero public implicit trusted helper bypass exists.
   - Valid completion atomically updates `runs` and `running_jobs`, releases `active_allocations`, emits an allow audit `Receipt` (`RUN_COMPLETED`), records terminal attribution (`completed_by`, `completed_role`, `completed_attempt_id`, `terminal_ts`, `terminal_source="authenticated_completion"`, `completion_receipt_id`), and returns `durable_ack=True`.
   - Every denied call and repeat completion replay (`RUN_ALREADY_TERMINAL`) emits a safe `deny` audit `Receipt` without releasing capacity and raises `ValueError`.
   - On durable write failure (`PersistenceWriteError`), `store.transaction()` atomically rolls back all run state and restores `active_allocations`, sets `degraded_persistence=True` and `reconciliation_required=True`, and buffers explicit reconciliation evidence (`PERSISTENCE_WRITE_FAILED` receipt with `run_id`/`attempt_id`) into `pending_audit_reconciliation` under `_lock` before re-raising.
   - Extended `DurablePolicyStore.verify_start_lineage()` to validate terminal timestamps (`>= executed_at`), terminal identity/role/source, completion receipt linkage, and absence of leaked `active_allocations` on terminal runs. Restrictive emergency stops (`issue_direct_emergency`, `worker_reconnect` outstanding-order reconciliation, `evaluate_safety_interlock`) record restrictive `"stopped"` terminal lineage attributed to `"owner"` or bound `"worker"` without expanding authority.
2. **G2 — `REV-R3-03` (Medium): Degraded-Persistence Uncertain-Claim Reconciliation Safeguard (`tools/v2_policy/evaluator.py`):**
   - `reconcile_uncertain_claim(confirmed_not_started=True)` now checks `self.store.reconciliation_required` after auth verification and fails closed with `RECONCILIATION_REQUIRED`, retaining `launch_uncertain=True`, `claim.state="claimed"`, reserved capacity, and unconsumed `OwnerConfirmation` proof until `reconcile_persistence()` succeeds durably.
3. **G2 — `REV-R3-04` (Low): Fail-Closed Malformed Confirmation Handling (`tools/v2_policy/evaluator.py`):**
   - Guarded `approve_safety_interlock()`, `_build_receipt()`, `_persistence_failure_result()`, `_check_principal_identity_and_signal()`, `_check_device_identity()`, and `_verify_owner_confirmation()` against non-object confirmations, `owner=None`, non-`Principal` owners, non-`Device` devices, invalid `assigned_projects`, and malformed numerics/booleans/NaN/Inf before any dereference. Every malformed input returns fail-closed `DecisionResult(allowed=False, ...)` with a safe audit receipt and zero unhandled exceptions.
4. **G2 — `REV-R3-05a/b/c` (Low) & Proposed Policy Contract `2.4.0` (`docs/v2/contracts/policy-v2.json`, `policy-schema-v2.json`, `tools/v2_policy/`, `docs/v2/`):**
   - **05a:** When a direct `owner + device` attaches an `OwnerConfirmation`, `_verify_owner_confirmation()` strictly requires `conf.owner.principal_id == req.principal.principal_id` and `conf.device.device_id == req.device.device_id` (`OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH` otherwise, without consuming the proof). The separate documented direct owner+device no-proof path remains governed strictly by `matrix.owner.*`.
   - **05b:** Rewrote `validate_policy_data()` with strict recursive exact-key helpers (`_require_exact_keys`, `_require_allowed_keys`) rejecting unexpected extra keys across EVERY nested section (`compatibility`, `trust_surfaces.*`, `owner_confirmation_contract`, `freshness_and_revocation`, `dispatch_contract`, `resource_ceilings`, `emergency_precedence`, `recovery_scopes`, `safety_interlock_contract`, `publication_controls`, `conflict_rules`, `receipt_requirements`, `matrix.*.*`), mirroring Draft 2020-12 `additionalProperties: false`.
   - **05c:** Wired `canonical_direct_emergency_operation` into `issue_direct_emergency()` as an optional direct `owner + device` confirmation check while strictly preserving `allow_private_verifier_with_confirmation=False` (zero new emergency authority); removed stale `(R2)` docstring references (`PolicyEvaluator`, `models.py`, `store.py`, `__init__.py`, and authority docs updated to R4 / `2.4.0`).
   - **Version `2.4.0` (`RIALU-000-R4`):** Bumped contract schema `2.3.0 -> 2.4.0` (`backward_compatible_with_v2_0..v2_3: false`, explicitly rejecting `2.0.0`, `2.1.0`, `2.2.0`, and `2.3.0`) because public `complete_run()` authentication/attempt binding, degraded uncertain-claim release gating, unambiguous direct owner/device confirmation attribution, and strict nested schema enforcement are deliberate breaking tightenings. Verified stdlib-only (`/usr/bin/python3`) import and Draft 2020-12 schema parity with zero custom crypto.

---

## 3. Gate G3 & G4 — Verification Results on Pinned Tested Implementation (`0011885f`)

| Verification Check | Command / Target | Result | Notes |
| --- | --- | --- | --- |
| **Stdlib-Only Import** | `/usr/bin/python3 -c "from tools.v2_policy import PolicyEvaluator; ..."` | **PASS (`2.4.0 RIALU-000-R4`)** | Zero third-party runtime dependencies |
| **Draft 2020-12 Schema** | `Draft202012Validator.check_schema` + `.validate(policy-v2.json)` | **VALID (`2.4.0 RIALU-000-R4`)** | 1:1 parity with `validate_policy_data()` |
| **Raw Unfiltered Full Repo Suite** | `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 pytest tests/ -q` | **`579 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings, `20.93s`, `EXIT=0`) | **100% GREEN raw unfiltered** (`413` v1/non-v2 + `135` `tests/v2/` + `7` reconciled `r2_review` + `10` untouched `r3_review` + `14` new `r4_regression`) |
| **v2 Policy Suite** | `pytest tests/v2/ -q` | **`135 passed, 0 failed`** (`2.39s`) | All 96 retained R1/R2 + 27 fully restored R2-review migrated + 6 R3 canonical/lineage + 6 R3 alternated 600-round races |
| **New R4 Remediation & Race Suite** | `pytest tests/r4_regression/ -v` | **`14 passed, 0 failed`** | 10 REV-R3-01..05 positive/negative/restart tests + 4 alternated 400-round races |
| **Frozen R3 RED Defect Probes (Untouched)** | `pytest tests/r3_review/red_findings_r3_review.py -v` | **`9 passed, 0 failed`** (`0.04s`) | All 9 frozen R3 reds converted to **9/9 GREEN** by source correction alone (byte-for-byte untouched) |
| **Explicit R3 Compat Suite (Untouched)** | `pytest tests/r3_review/compat_r2_historical_r3.py -v` | **`8 passed, 0 failed`** (`0.35s`) | Byte-for-byte untouched |
| **Independent R3 Green Suite (Untouched)** | `pytest tests/r3_review/test_r3_independent_verification.py -v` | **`10 passed, 0 failed`** (`0.75s`) | Byte-for-byte untouched (600 non-vacuous alternated races) |
| **Reconciled R2 Independent Suite** | `pytest tests/r2_review/test_r2_independent_verification.py -v` | **`7 passed, 0 failed`** | Narrow setup reconciliation (`bound_run_id` + non-vacuous alternated races); 100% original assertions retained; original accessible at `f86d93ef` / `be4359a4` |
| **Frozen R2 RED Suite (Untouched, Explicit)** | `pytest tests/r2_review/red_findings_r2_review.py -q` | `15 passed, 5 failed` (raw historic observation) | Byte-for-byte untouched; all 5 obsolete R2 setup fixtures semantically verified 8/8 in `compat_r2_historical_r3.py` and 27/27 in `test_rialu_000_r3_r2_review_regression.py` |
| **Policy Statement Coverage** | `pytest tests/v2/ tests/r2_review/test_*.py tests/r3_review/test_*.py tests/r4_regression/ --cov=tools/v2_policy` | **`166 passed`, `86%` total stmt coverage** | `__init__.py` 100%, `models.py` 97%, `store.py` 86%, `evaluator.py` 84% (`2,845` stmts, `395` miss) |

---

## 4. Allowed Writes Verification, Compatibility, Rollback & Residual Risk

- **Allowed Writes Strictly Honored:** Every modified/added file in `2c41d42c..HEAD` lies strictly inside `tools/v2_policy/`, `docs/v2/contracts/`, directly implicated authority docs (`docs/v2/{adr-000-trust-architecture,architecture,authority-matrix,traceability,trust-boundaries}.md`), `tests/v2/`, narrowly justified `tests/r2_review/test_r2_independent_verification.py`, new `tests/r4_regression/`, `reports/v2/RIALU-000-R4/`, and `briefs/RIALU-000-R4.md` status. Frozen red evidence (`tests/r2_review/red_findings_r2_review.py`, `tests/r3_review/*`) and all prior reports (`reports/v2/RIALU-000*`) are verified byte-for-byte unmodified. Zero changes to live runtime, `v2_records/`, SQLite schemas/migrations, routes, Timire, or other projects.
- **Compatibility & Rollback:** Contract `2.4.0` intentionally breaks `2.0.0`–`2.3.0` policy data and unauthenticated `complete_run()` callers. Downstream callers migrating to `2.4.0` must supply authenticated bound `worker_principal` and matching `attempt_id` on `complete_run()`, ensure direct owner-attached confirmations match acting owner/device, and conform strictly to `policy-schema-v2.json` (`2.4.0`). Rollback is isolated cleanly to branch `dev/v2.0-rialu-000-r4` with zero impact on `main`, v1 runtime, or historical evidence.
- **Residual Risks (Explicitly Deferred & Unproved Offline):**
  1. Asymmetric wire cryptography (Ed25519/JWS/mTLS/WebAuthn) over untrusted transport (`RIALU-008`, `TIMIRE-SEC-001`).
  2. Cross-process SQLite WAL atomicity, distributed UUIDv7 receipt IDs, and OS/power-loss filesystem durability (`TIMIRE-SEC-001`, `RIALU-007`, `RIALU-008`).
  3. Live Féith overlay revocation propagation against the 30s non-SLA target, legacy hosted route retirement, and `RIALU-SEC-001` hosted/MCP hardening (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`).
  4. Selection and calibration of real hardware thermal/power safety interlock thresholds (`RIALU-008` / owner decision).

Full finding-by-finding traceability (`REV-R3-01..05`, all 9 probes, all 20 `REV-R2` subfindings, `SEC-R1-01..18`, and exact before/after fixture/assertion reconciliation mappings) is in [finding-matrix.md](finding-matrix.md). Complete 203-test authority/policy manifest is in [test-manifest.txt](test-manifest.txt). Structured machine-readable summary is in [summary.json](summary.json).
