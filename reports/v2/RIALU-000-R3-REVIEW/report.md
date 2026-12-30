# RIALU-000-R3-REVIEW — Independent Offline Authority Security Qualification Report

**Brief:** [briefs/RIALU-000-R3-REVIEW.md](../../../briefs/RIALU-000-R3-REVIEW.md) — Independent offline authority qualification (G0–G3)
**Date:** 2026-12-30
**Reviewer Identity & Independence:** Fresh independent non-author security review session (Antigravity / Gemini Neon, assigned Iris CPU-only slot, isolated worktree `/home/Projects/rialu-wt-000-r3-review`, branch `dev/v2.0-rialu-000-r3-review`). Zero authorship of `RIALU-000-R3` (`49bcb789`, `7ba809a9`), `RIALU-000-R2` (`9ed6f417`), or `RIALU-000-R1` (`22b95ca2`). Zero corrective edits made to R3 authority implementation, policy contract, JSON schema, or any existing historical test file.
**Wave 6 Registration:** `origin/dev/v2.0-wave6-spec` @ `56baa8e5a34fee028e38848f97ce53c6d833bf19` (`tree 8d2da79b85fa9773e3f09691abf45d05a8226ee9`)
**Pinned Review Targets & Ancestors Verified:**
- R3 report tip (merged `--no-ff` at `7d1b19e4cc62741b6bab7b78c807327ec311fdbb`): `7ba809a964848c3a7efed189ff620bdffa896921` (`tree a405e5d0b5e251b3801a4490a307c58e87a7406c`)
- R3 tested implementation: `49bcb789bd7aebc01d9d223e2d8db92dda408eaa` (`tree b6732ac46176db3ab556379802668eb85d623ddc`) — verified **zero post-test source drift** (`49bcb789..7ba809a9` touches only `briefs/RIALU-000-R3.md` and `reports/v2/RIALU-000-R3/*`)
- R2 tested implementation: `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` (`tree c23d558637c3571a3d9d8bffd0e0546444348c5a`)
- R2 independent review: `f86d93ef727f4779fda0b37eb362bd29c6d4491b` (`tree c41b21c261fe0cdd2bc17468c9b24616b0326865`)

**Review Execution Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS`
**Independent Review Verdict on `RIALU-000-R3` (`49bcb789`):** **`REVISION_REQUIRED`**
**Owner Acceptance Status of `RIALU-000-R3`:** **`WITHHELD_PENDING_BOUNDED_REVISION_AND_TEST_RECONCILIATION`** *(do NOT self-certify or unconditionally accept; authorize bounded corrective successor addressing `REV-R3-01`..`05` + historical fixture reconciliation)*
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, all privileged controls, production migration/deployment, and commercial release remain strictly held; zero live security clearance)*

> **Public Repository Safety & Offline Scope Notice:** All tests, probes, and findings use synthetic offline identities, fake time, and disposable local storage only. No live targets, real credentials, network calls (except git fetch/push), or real hardware thresholds are used. Asymmetric wire verification, cross-process/power-loss durability, live revocation routing, hardware thermal/power thresholds, and legacy route retirement remain explicitly unproved.

---

## 1. Executive Verdict & Rationale

`RIALU-000-R3` (`49bcb789bd7aebc01d9d223e2d8db92dda408eaa`, policy contract `2.3.0`) represents a **substantial security improvement** over `RIALU-000-R2` (`9ed6f417`):
- Independently reproduced **100% of reported G1 metrics** (`553 passed / 2 failed` raw unfiltered, `548/548` excluding frozen R2 fixture, `15/20` frozen red suite, `5/7` original independent suite, `27/27` migrated regression suite, `135/135` `tests/v2/`, `600` R3 barrier race rounds, Draft 2020-12 schema `2.3.0`, stdlib-only `/usr/bin/python3` import, and `20 failed / 7 passed` on unchanged R2 `f86d93ef`).
- Confirmed via 1:1 provenance compatibility re-execution (`tests/r3_review/compat_r2_historical_r3.py`, **`8/8 passed`**) that **all 5 frozen R2 red failures (`01d`, `02a`, `02b`, `07b`, `08b`) and both raw unfiltered failures (`indep_01`, `indep_07`) are strictly obsolete R2 positive-setup fixtures**, NOT regressions, and confirmed zero unintended assertion weakening across all **96 retained R1/R2 tests** (`9ed6f417..49bcb789`).
- Independently verified closure in the offline model of **19 of the 20** original `REV-R2` subfindings — including canonical operation binding (`REV-R2-01a..e`), single-use proof persistence/epochs/expiry (`REV-R2-02a..d`), approval-time `bound_run_id` and claim-time `attempt_id` start lineage (`REV-R2-03a..d`), exact persisted `BudgetApproval` binding (`REV-R2-04`), role-based publication freeze & destination match (`REV-R2-05`), truthful `propagate_revocation()` durability (`REV-R2-06`), direct `evaluate(action="resume")` parity (`REV-R2-07a`), and strict signal allowlist / watermark / policy validation (`REV-R2-08a..b`).

**However, fresh independent adversarial review (G2) uncovered 5 open findings (1 High, 2 Medium, 2 Low) — including 9 empirically reproducible RED defect probes frozen in [tests/r3_review/red_findings_r3_review.py](../../../tests/r3_review/red_findings_r3_review.py) — that prevent unconditional `PASS_ENGINEERING`:**

1. **`REV-R3-01` (High — `SEC-R1-06` / `14` / `15` / `REV-R2-07b`):** Public `PolicyEvaluator.complete_run()` (`tools/v2_policy/evaluator.py:3192-3267`) leaves `worker_principal` and `attempt_id` optional (`None`) without distinguishing an untrusted public completion API from a trusted internal test helper. Omitting `worker_principal` completes any active run and releases its GPU/CPU/memory `active_allocations` with zero authentication — **even after the worker's bound principal (`worker-alpha-id`) has been explicitly revoked via `revoke_principal()`**. Omitting `attempt_id` skips attempt-identity verification. Worse, **even when BOTH `worker_principal` and `attempt_id` are supplied**, `complete_run()` omits `worker_principal.role == exec_rec["executor_role"]`, enabling a `coding_agent` (`agent-coder-01`) to forcibly terminate a `worker`-owned run (releasing its GPUs) and vice versa. Additionally, `complete_run()` accepts host clock rollback (recording `"finished"` earlier than `"started"`, undetected by `DurablePolicyStore.verify_start_lineage()` at `store.py:678-686`) and emits zero audit receipt. *(5 frozen RED probes: `test_rev_r3_01a..e`.)*
2. **`REV-R3-02` (Medium — `SEC-R1-18` / Unfiltered Collection & Migrated Assertion Truncation):** Raw unfiltered `pytest tests/` remains **RED** (`553 passed, 2 failed` on `49bcb789`; `563 passed, 2 failed` with `tests/r3_review/`) due to preserved R2-era fixtures in `tests/r2_review/test_r2_independent_verification.py`. Furthermore, independent line-by-line audit discovered that the author's migrated `test_r3_reg_indep_02..06` in `tests/v2/test_rialu_000_r3_r2_review_regression.py` silently dropped **23 of 29** malformed-numeric checks (all 9 `approve_budget`, all 6 `approve_safety_interlock`, all 4 `CapacityProfile`, and 4 of 10 `ResourceLimits` cases), dropped the post-restart exact-budget boundary positive control (`p2_fit`), dropped branch state/reason checks, and did not alternate thread start order in `indep_05` (`0/100` execute wins vs `100/100` uncertain wins). Simply retiring `tests/r2_review/` without restoring those assertions would silently reduce test coverage.
3. **`REV-R3-03` (Medium — `SEC-R1-07` / `09`):** `reconcile_uncertain_claim(confirmed_not_started=True)` (`tools/v2_policy/evaluator.py:3095-3186`) calls `_check_owner_admin_auth()` directly instead of checking `self.store.reconciliation_required`, allowing uncertain-launch capacity to be released (`UNCERTAIN_CLAIM_RELEASED`) while degraded persistence remains unreconciled. *(1 frozen RED probe: `test_rev_r3_03_*`.)*
4. **`REV-R3-04` (Low — `SEC-R1-01` / `03`):** `approve_safety_interlock()` (`tools/v2_policy/evaluator.py:4468-4470`) dereferences `owner_confirmation.owner.assigned_projects` before entering `store.transaction()` / `_verify_owner_confirmation()`, crashing with unhandled `AttributeError` instead of returning fail-closed `DecisionResult(allowed=False, reason_code="OWNER_CONFIRMATION_INVALID")` + audit receipt when `owner_confirmation.owner` is `None`. *(1 frozen RED probe: `test_rev_r3_04_*`.)*
5. **`REV-R3-05` (Low — `SEC-R1-03` / `16`):** (a) Direct `owner` + `device` attaching a valid `OwnerConfirmation` from a different device/owner succeeds with split `approved_device_id` vs `confirmed_by_device_id` attribution (`evaluator.py:1100-1140, 1255-1260, 3313`); (b) `validate_policy_data()` permits unexpected extra keys inside nested policy sub-sections (`evaluator.py:210-560`) unlike Draft 2020-12 `additionalProperties: false`; (c) `canonical_direct_emergency_operation` / `"direct_emergency"` is exported/imported dead code never called by `issue_direct_emergency()` (`models.py:78,1356`, `evaluator.py:46,3779`), and `PolicyEvaluator` docstring (`evaluator.py:617`) still cites `(R2)`. *(2 frozen RED probes: `test_rev_r3_05a..b`.)*

**Verdict: `REVISION_REQUIRED`.** Do not unconditionally accept `49bcb789`; recommend a single small bounded corrective successor (`RIALU-000-R4` or `RIALU-000-R3.1`) closing `REV-R3-01`..`05` and performing clean historical fixture reconciliation so raw unfiltered `pytest tests/` passes 100% green with zero dropped assertions.

---

## 2. Gate G0 — Independence, Environment & Exact Pinned Inputs

- **Reviewer Independence:** Fresh non-author agent session on host `Iris` (Linux `7.0.0-44-generic` x86_64, Intel Core Ultra 9 285, 24 CPUs), strictly CPU-only (`CUDA_VISIBLE_DEVICES=""` enforced on all invocations; GPU physically present on host and isolated/unused). Zero shared session or authorship with R3 author (`Poppy` / `49bcb789` / `7ba809a9`).
- **Environment & Tooling:** `git 2.43.0`, `/usr/bin/python3` (`Python 3.12.3`, used for stdlib-only check), local pre-built virtualenv `/tmp/rialu-001-r2-venv/bin/python` (`Python 3.12.3`, `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `pytest-cov 7.1.0`, `jsonschema 4.26.0`, `fastapi 0.170.7`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`), `TZ=UTC`, `RIALU_TEST=1`. Zero network calls except `git fetch`/`git push`.
- **Clean Sibling Worktrees Verified:** `/home/Projects/rialu`, `rialu-v2-000`, `rialu-v2-001`, `rialu-v2-001-r1`, `rialu-v2-001-r2` all verified clean and untouched.
- **Worktree & Ancestry Verification:**
  - Review worktree `/home/Projects/rialu-wt-000-r3-review` created on branch `dev/v2.0-rialu-000-r3-review` at exact Wave 6 registration `56baa8e5a34fee028e38848f97ce53c6d833bf19`, then merged `--no-ff` pinned R3 report tip `7ba809a964848c3a7efed189ff620bdffa896921` at merge commit `7d1b19e4cc62741b6bab7b78c807327ec311fdbb`.
  - Verified `git diff 49bcb789bd7aebc01d9d223e2d8db92dda408eaa HEAD -- tools/ docs/v2/contracts/ tests/` is **empty** (zero post-test drift) and `49bcb789^{tree}` equals `b6732ac46176db3ab556379802668eb85d623ddc`.
  - Verified `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` is an ancestor of `f86d93ef727f4779fda0b37eb362bd29c6d4491b` with empty diff on `tools/`, `docs/v2/contracts/`, `tests/v2/`.
  - Historical reproductions executed in disposable detached worktrees (`/tmp/rialu-wt-r3-tested-49bcb789` and `/tmp/rialu-wt-r2-review-f86d93ef`), cleaned up prior to handoff.

---

## 3. Gate G1 — Independent Reproduction & Historical Test Adjudication

### 3.1 Separate Raw Unfiltered vs Applicable vs Explicit Suite Accounting

> **Transparency Rule:** Filtered/applicable counts are NEVER presented as a clean full unfiltered suite. Raw unfiltered counts are reported separately alongside applicable and explicit targets.

| Verification Check | Target Worktree / SHA | Command | Observed Result | Author Claim | Notes |
| --- | --- | --- | --- | --- | --- |
| **Stdlib-Only Import** | Detached `49bcb789` | `/usr/bin/python3 -c "from tools.v2_policy import PolicyEvaluator; ..."` | **PASS (`2.3.0 RIALU-000-R3`)** | PASS | Exact match |
| **Draft 2020-12 Schema** | Detached `49bcb789` | `Draft202012Validator.check_schema` + `.validate(policy-v2.json)` | **VALID (`2.3.0 RIALU-000-R3`)** | VALID | Exact match |
| **Raw Unfiltered Full Suite (Original R3 Tree)** | Detached `49bcb789` | `pytest tests/ -q` | **`553 passed, 2 failed`** (`12` warnings, `19.17s`, `EXIT=1`) | `553 passed, 2 failed` | Exact match; **collection is RED** (`indep_01`, `indep_07` fail on `RUN_ID_BINDING_MISMATCH`) |
| **Filtered Comparison (Original R3 Tree, Comparison Only)** | Detached `49bcb789` | `pytest tests/ --ignore=tests/r2_review/test_r2_independent_verification.py -q` | **`548 passed, 0 failed`** (`12` warnings, `18.64s`, `EXIT=0`) | `548 passed, 0 failed` | Comparison only — NOT raw unfiltered |
| **v2 Policy Suite** | Detached `49bcb789` | `pytest tests/v2/ -v` | **`135 passed, 0 failed`** (`EXIT=0`) | `135 passed` | Exact match |
| **Migrated 20+7 Regression Suite** | Detached `49bcb789` | `pytest tests/v2/test_rialu_000_r3_r2_review_regression.py -v` | **`27 passed, 0 failed`** (`0.53s`, `EXIT=0`) | `27 passed` | Passes, **but `indep_02..06` truncated assertions (`REV-R3-02`)** |
| **R3 600-Round Barrier Races** | Detached `49bcb789` | `pytest tests/v2/test_rialu_000_r3_races.py -v` | **`6 passed, 0 failed`** (`0.57s`, `EXIT=0`) | `6 passed` (`600` rounds) | Exact match |
| **Frozen R2 Red Suite on R3** | Detached `49bcb789` | `pytest tests/r2_review/red_findings_r2_review.py -v` | **`15 passed, 5 failed`** (`0.11s`, `EXIT=1`) | `15 passed, 5 failed` | Confirmed all 5 failures are obsolete R2 setups (`01d,02a,02b`: `OWNER_CONFIRMATION_INVALID`; `07b,08b`: `RUN_ID_BINDING_MISMATCH`) |
| **Original R2 Independent Suite on R3** | Detached `49bcb789` | `pytest tests/r2_review/test_r2_independent_verification.py -v` | **`5 passed, 2 failed`** (`0.36s`, `EXIT=1`) | `5 passed, 2 failed` | Confirmed both failures obsolete R2 setups; confirmed `indep_05` passed vacuously (`0` exec wins) |
| **Unchanged R2 Historical Red** | Detached `f86d93ef` | `pytest tests/r2_review/red_findings_r2_review.py -v` | **`20 failed, 0 passed`** (`0.15s`, `EXIT=1`) | `20 failed` | All 20 original defects reproduced |
| **Unchanged R2 Independent Positives** | Detached `f86d93ef` | `pytest tests/r2_review/test_r2_independent_verification.py -v` | **`7 passed, 0 failed`** (`0.50s`, `EXIT=0`) | `7 passed` | All 7 original positives reproduced |
| **New Review Green Suite (Auto-Collected)** | Review branch (`HEAD`) | `pytest tests/r3_review/test_r3_independent_verification.py -v` | **`10 passed, 0 failed`** (`0.81s`, `EXIT=0`) | New independent | Includes 600 non-vacuous alternated race rounds (`50/50` dual winners) |
| **New Review Compat Re-Run (Explicit)** | Review branch (`HEAD`) | `pytest tests/r3_review/compat_r2_historical_r3.py -v` | **`8 passed, 0 failed`** (`0.36s`, `EXIT=0`) | New independent | 100% original assertion parity on 5 obsolete reds + 2 failed controls + de-vacuated race |
| **New Review RED Defect Probes (Explicit)** | Review branch (`HEAD`) | `pytest tests/r3_review/red_findings_r3_review.py -v` | **`9 failed, 0 passed`** (`0.05s`, `EXIT=1`) | New independent | Empirically proves `REV-R3-01`, `03`, `04`, `05` |
| **Policy Coverage (`tests/v2/` + `tests/r3_review/test_*.py`)** | Review branch (`HEAD`) | `pytest tests/v2/ tests/r3_review/test_r3_independent_verification.py --cov=tools/v2_policy` | **`145 passed` (`86%` total stmt coverage)** | New independent | `__init__.py` 100%, `models.py` 97%, `store.py` 90%, `evaluator.py` 83% (`2,617` stmts, `360` miss) |
| **Raw Unfiltered Full Suite (Review Branch)** | Review branch (`HEAD`) | `pytest tests/ -q` | **`563 passed, 2 failed`** (`12` warnings, `22.89s`, `EXIT=1`) | New independent | Raw unfiltered still RED (`tests/r2_review/test_r2_independent_verification.py`) |
| **Applicable Suite Excl. Obsolete R2 Fixture (Review Branch)** | Review branch (`HEAD`) | `pytest tests/ --ignore=tests/r2_review/test_r2_independent_verification.py -q` | **`558 passed, 0 failed`** (`12` warnings, `19.27s`, `EXIT=0`) | New independent | Clean applicable suite (`548` R3 + `10` independent review controls) |

### 3.2 Audit of 96 Retained R1/R2 Tests (`9ed6f417..49bcb789`)
Line-by-line diff audit of `tests/v2/{test_g1_dispatch_and_claims,test_g2_audit_continuity,test_g3_concurrency,test_g4_emergency_recovery,test_g5_revised_defaults,test_policy_contract,test_rialu_000_r2_adversarial,test_rialu_000_r2_security_findings}.py` confirmed:
- **Zero tests deleted** (`64` R1 + `32` R2 = `96` retained).
- **Zero unintended assertion weakening:** every amendment strictly reflects R3 contract tightenings (`bound_run_id` passed at `authorise_proposal`, canonical `create_owner_confirmation` construction, `2.3.0/RIALU-000-R3` contract version + `2.2.0` rejection, removal of caller-substituted `run_id`/`attempt_id` in `test_g3_concurrency.py::run_worker_delivery_contention_rounds`, and accepting `"OWNER_CONFIRMATION_EXPIRED"` alongside `"STALE_AUTHORISATION_STATE"` when advancing 61s past the new 60s `expires_at` ceiling).

---

## 4. Gate G2 — Independent Adversarial Audit & Key Technical Assessments

### 4.1 Canonical Proof Creation Trust Boundary (Digest Is Not Signature)
Independently verified (`test_r3_indep_canonical_proof_trust_boundary_and_all_active_kinds`):
- `create_owner_confirmation()` resides in `tools/v2_policy/models.py` outside `PolicyEvaluator` (which exposes zero proof-creation helper), cleanly separating the simulated trusted owner+device boundary from untrusted `Proposal` inputs and verifier consumption.
- `CanonicalOperation.digest()` and `compute_owner_confirmation_digest()` use standard SHA-256 over canonical UTF-8 JSON (`sort_keys=True, separators=(",", ":")`) with zero custom cryptography. **Critically, SHA-256 digest verification proves structural payload integrity inside the offline Python model only — it is NOT an asymmetric cryptographic signature (Ed25519/JWS/WebAuthn/mTLS) over untrusted wire bytes.** Any wire-transport caller that can construct a Python `OwnerConfirmation` dataclass in-process can compute a valid SHA-256 digest; wire authentication remains explicitly deferred to `RIALU-008` / `TIMIRE-SEC-001`.

### 4.2 Direct Owner Operation Confirmation Challenge & Local Safety Exceptions
- **Direct Owner + Enrolled Device (`owner_confirmation=None`):** Explicitly permitted under `policy-v2.json` (`matrix.owner.*` sets `requires_separate_device_auth: true`, not `requires_owner_confirmation: true`). Verified that omitting `device`, using an unauthenticated/wrong-owner/revoked device, or calling from an untrusted surface fails closed across every consequential method.
- **Direct Owner + Enrolled Device WITH Attached `OwnerConfirmation`:** Verified that altered, tampered, expired, wrong-epoch, cross-operation, or replayed confirmations are strictly denied without consuming the proof on every consequential path (`authorise_proposal`, `approve_budget`, `approve_safety_interlock`, `revoke_device`, `revoke_principal`, `set_publication_freeze(frozen=True)`, `reconcile_persistence`, `mark_claim_launch_uncertain`, `reconcile_uncertain_claim`, and direct `evaluate()`). Found one Low attribution gap (`REV-R3-05a`): attaching a valid confirmation created by a *different* enrolled device of the owner succeeds with split `approved_device_id` vs `confirmed_by_device_id`.
- **Restrictive Local Safety Exceptions:** Independently verified both declared exceptions (`worker_reconnect_fail_closed_quarantine` and `worker_self_only_local_containment`) are strictly restrictive and cannot confer execution, budget, resume, unfreeze, or peer-control authority.

### 4.3 `complete_run()` Optional Identity Investigation (`REV-R3-01` — High)
Per G2 mandate, `PolicyEvaluator.complete_run()` (`tools/v2_policy/evaluator.py:3192-3267`) was audited across both untrusted public API and trusted internal helper lenses:
- **Public API Boundary Violation:** `complete_run()` is exposed as a standard public method on `PolicyEvaluator` (unlike a `_test_*` simulation harness fixture) and directly mutates both `store.runs` AND `worker.active_allocations` (releasing GPUs/CPUs/memory for subsequent scheduling). Because `worker_principal: Optional[Principal] = None` and `attempt_id: Optional[str] = None` are optional, omitting them bypasses authentication and attempt-binding entirely — **allowing completion and GPU release even after `worker-alpha-id` has been revoked via `revoke_principal()`** (`test_rev_r3_01a_*`, `test_rev_r3_01b_*`).
- **Authenticated Path Cross-Role Breach:** Even when a caller supplies BOTH `worker_principal` and `attempt_id`, `complete_run()` only verifies `_check_worker_identity(worker_principal, worker_alias)` and never verifies `worker_principal.role == exec_rec["executor_role"]`. Because `worker_alpha.assigned_agent_ids` contains `agent-coder-01` (`coding_agent`), `coding_agent` can forcibly cancel/complete a `worker`-owned run and free its GPUs — and vice versa (`test_rev_r3_01c_*`).
- **Clock Rollback & Lineage Blind Spot + Missing Audit Receipt:** `complete_run()` accepts host clock rollback (`finished` recorded 50s earlier than `started`), `verify_start_lineage()` fails to detect `latest_term["occurrence_ts"] < exec_rec["executed_at"]`, and `complete_run()` records zero audit `Receipt` (`test_rev_r3_01d_*`, `test_rev_r3_01e_*`).
- **Distinction & Required Fix:** Either (a) require authenticated `worker_principal` (matching `exec_rec["executor_role"]`, non-revoked) and matching `attempt_id` on public `complete_run()`, enforce clock rollback monotonic checks + `verify_start_lineage()` terminal `>= executed_at` verification, and emit an audit receipt (updating existing test calls cleanly), OR (b) enforce strict authentication on public `complete_run()` and isolate any unauthenticated test-only state fixture under a clearly named private/test-harness helper never exposed as a public completion API.

### 4.4 Independent Non-Vacuous Concurrency Race Counters (600 Rounds)
All 6 independent 100-round barrier races in [tests/r3_review/test_r3_independent_verification.py](../../../tests/r3_review/test_r3_independent_verification.py) alternate thread start order (`i % 2`) to prove genuine simultaneous competitor eligibility (replacing the vacuous `0/100` R2 `execute_vs_mark_launch_uncertain` race):

| Independent 100-Round Barrier Race | Competitor A Wins | Competitor B Wins | Invariant Violations |
| --- | :---: | :---: | :---: |
| `execute_on_worker` vs `mark_claim_launch_uncertain` (non-vacuous) | **50** (`exec_wins`) | **50** (`uncertain_wins`) | **0** |
| `authorise_proposal` Thread A vs Thread B (same `proof_id`, conflict) | **50** (`thread_a_wins`) | **50** (`thread_b_wins`) | **0** |
| `worker_reconnect` vs direct `evaluate(action="resume")` | **50** (`resume_allowed`) | **50** (`resume_denied_pre_reconnect`) | **0** |
| Competing `authorise_proposal` A vs B (`6.0 + 6.0 > 10.0 EUR` budget) | **50** (`proposal_a_wins`) | **50** (`proposal_b_wins`) | **0** |
| Non-literal `publication_reviewer.export` vs `set_publication_freeze` | **50** (`export_won_pre_freeze`) | **50** (`freeze_blocked_export`) | **0** |
| `consume_grant` vs `revoke_device` (approving device) | **50** (`consume_first_then_invalidated`) | **50** (`revoke_blocked_consume`) | **0** |

---

## 5. Residual Risks & Explicitly Unproved Production Boundaries

Even after a bounded successor closes `REV-R3-01`..`REV-R3-05`, offline tests NEVER constitute live security clearance. Explicitly unproved boundaries deferred to downstream gates:
1. **Asymmetric Wire Cryptography & Hardware Device Keys (`RIALU-008`, `TIMIRE-SEC-001`):** Offline SHA-256 digests do not authenticate untrusted network/wire messages; Ed25519/JWS/mTLS + FIDO2/WebAuthn step-up verification remain deferred.
2. **Cross-Process Atomicity & OS/Power-Loss Crash Durability (`TIMIRE-SEC-001`, `RIALU-007`, `RIALU-008`):** `threading.RLock` + JSON snapshot temp-file replacement proves single-process multi-threaded atomicity only; cross-process SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL`, distributed UUIDv7 receipts, and power-loss crash recovery remain unproved.
3. **Live Overlay Revocation Routing & Legacy Route Retirement (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`):** Live Féith direct emergency transport, partitioned revocation propagation vs 30s non-SLA target, retirement of inherited hosted machine-authority routes, and `RIALU-SEC-001` hosted/MCP hardening remain held.
4. **Live Hardware Safety Interlock Thresholds (`RIALU-008` / Owner Decision):** Synthetic dimensionless metrics only; no real thermal or power thresholds are selected or proved.

---

## 6. Acceptance, Substantive Revision & Fixture Reconciliation Recommendation

- **Independent Acceptance Recommendation:** **DO NOT unconditionally accept `RIALU-000-R3` (`49bcb789`).** Verdict is **`REVISION_REQUIRED`**.
- **Recommended Bounded Successor (`RIALU-000-R4` / `RIALU-000-R3.1`):**
  1. **Substantive Source Fixes (closing all 9 frozen RED probes in `tests/r3_review/red_findings_r3_review.py`):**
     - `REV-R3-01`: Require authenticated `worker_principal` (matching `exec_rec["executor_role"]`, non-revoked) and matching `attempt_id` on public `complete_run()` (clearly separating any internal simulation fixture if needed), reject host clock rollback (`now < store.last_observed_ts` or `now < exec_rec["executed_at"]`), enforce `latest_term["occurrence_ts"] >= exec_rec["executed_at"]` in `verify_start_lineage()`, and emit an audit `Receipt`.
     - `REV-R3-03`: Reject `reconcile_uncertain_claim(confirmed_not_started=True)` with `RECONCILIATION_REQUIRED` when `self.store.reconciliation_required` is `True`.
     - `REV-R3-04`: Guard `owner_confirmation.owner is None` inside `approve_safety_interlock()` before dereferencing `assigned_projects`.
     - `REV-R3-05`: Enforce direct `owner` + attached `OwnerConfirmation` owner/device identity match; reject unexpected nested keys inside `validate_policy_data()` to mirror Draft 2020-12 `additionalProperties: false`; remove or wire dead `canonical_direct_emergency_operation` and fix `PolicyEvaluator` docstring `(R2)->(R3)`.
  2. **Explicit Bounded Test-Only Fixture Reconciliation (`REV-R3-02`):**
     - Restore all 23 dropped malformed-numeric checks, exact post-restart budget positive control (`p2_fit`), branch state/reason checks, and alternated thread-start order into `tests/v2/test_rialu_000_r3_r2_review_regression.py` (parity with `tests/r3_review/test_r3_independent_verification.py`).
     - Archive/rename the R2-era auto-collected file `tests/r2_review/test_r2_independent_verification.py` to a non-auto-collected historical evidence name (e.g., `tests/r2_review/historical_r2_independent_verification.py`, preserving its contents verbatim as frozen R2 evidence just like `red_findings_r2_review.py`) so completely unfiltered `pytest tests/` runs 100% green (`0 failed, 0 skipped, 0 xfailed`) without suppressing or weakening any historical evidence.
- **Hold Posture:** Maintain strict hold on `TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, all privileged controls, production migration/deployment, and commercial release.
- **Rollback:** This review branch (`dev/v2.0-rialu-000-r3-review`) writes ONLY `tests/r3_review/`, `reports/v2/RIALU-000-R3-REVIEW/`, and `briefs/RIALU-000-R3-REVIEW.md` status; zero authority source, contract, schema, existing test, or runtime files were touched.

Full 20+7 equivalence matrix, `SEC-R1-01..18` traceability, and severity-ranked findings are in [finding-matrix.md](finding-matrix.md). Complete 27-test manifest is in [test-manifest.txt](test-manifest.txt). Structured machine-readable summary is in [summary.json](summary.json).
