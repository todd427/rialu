# RIALU-000-R5-REVIEW — Independent Offline Authority Security Qualification Report

**Brief:** [briefs/RIALU-000-R5-REVIEW.md](../../../briefs/RIALU-000-R5-REVIEW.md) — Independent offline authority qualification (Gates G0–G3)
**Authority:** [docs/v2/owner-disposition-wave9-2026-12-31.md](../../../docs/v2/owner-disposition-wave9-2026-12-31.md) & [docs/v2/wave10-execution.md](../../../docs/v2/wave10-execution.md)
**Date:** 2026-12-31
**Reviewer Identity & Independence:** Fresh independent non-author security review session on host `Iris` (`Linux x86_64`, 24 CPUs, `99Gi` available RAM, `1.4T` available disk, CPU-only `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`, `RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB` unset, disposable storage via `tmp_path`, isolated worktree `/home/Projects/rialu-wt-000-r5-review`, branch `dev/v2.0-rialu-000-r5-review`). Zero authorship of `RIALU-000-R5` (`b04a10ef`, `192167fa`) or prior `R1`–`R4`; zero shared author session/context; zero corrective edits made to authority source, contracts, schema, docs, or author/historical tests.

**Pinned Review Targets & Ancestors Verified:**
- Wave 10 registration (`origin/dev/v2.0-wave10-spec`): `6c25ffe8a7b2952a6db50dd522d47a268be8f05c` *(parent `7cc4470c3a04ff2273d4ac0c87db21c946bdc024`)*
- R5 report tip (`origin/dev/v2.0-rialu-000-r5`, merged `--no-ff` at `7ec9f683e126fa36f2b785f2ba0220b2ee1c8117`): **`192167fa25d2a500b45099ed45e93e83bd2385d6`** (`tree ac604396422fc45f0331d4020cf20f6bd367104a`)
- **R5 tested implementation:** **`b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc`** (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`) — verified **zero post-test source drift** (`b04a10ef..192167fa` touches ONLY `briefs/RIALU-000-R5.md` status and `reports/v2/RIALU-000-R5/*`; zero `tools/`, `docs/v2/contracts/`, or `tests/` drift)
- Merge conflict note (`7ec9f683`): single documented status-line conflict in `briefs/RIALU-000-R5.md` (`done` vs historical nonstandard `"complete (...)"`), resolved strictly to `**Status:** done` per `docs/v2/wave10-execution.md` with exact prior brief text preserved and historical report untouched.
- Pinned R4 independent review: `bfe5efefa0fcb348f14283eb09e4020c87fa6d3c` *(verified ancestor of `b04a10ef`, zero `tools/` or `docs/v2/contracts/` drift vs `0011885f`)*
- Pinned R4 tested implementation: `0011885f133f88ad328e459ddd9ed1546adce276` (`tree e00bf5acda82529e1c82fc70e0d00049cd0ba19e`) *(verified ancestor of `bfe5efe`)*
- Pinned R3 review: `be4359a4b792cb8350877a5acd97452d7c7a894d` *(verified ancestor of `0011885f`)*
- Pinned R2 review: `f86d93ef727f4779fda0b37eb362bd29c6d4491b` *(verified ancestor of `be4359a4`)*
- Non-ancestry verified: `origin/integration/rialu-w5-integration-001`, `origin/integration/rialu-w7-integration-001`, and `origin/dev/v2.0-rialu-001-r4` are NOT ancestors of `192167fa`. All 10 existing worktrees verified clean (`dirty=0`) at preflight.

**Review Execution Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS`
**Independent Review Verdict on `RIALU-000-R5` (`b04a10ef`):** **`PASS_ENGINEERING`** *(offline model only — all five `REV-R4-01..05` findings are closed, all applicable qualification and fresh adversarial evidence passes, and zero Critical, High, or Medium open findings exist; 3 Low + 1 Informational fail-closed hardening notes are transparently recorded below for owner visibility and downstream `RIALU-008` / `RIALU-SEC-001`)*
**Owner Acceptance Status:** **`PENDING_SEPARATE_OWNER_DECISION`** *(no automatic release on PASS)*
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, `003`/`004`/`009` release, `COST-001` G1–G6, all privileged/live wiring, production migration/deployment, `main` merge, and commercial release remain strictly held; zero live security clearance)*

> **Offline Scope & Unproved Boundaries Notice:** All tests, controls, and concurrency races use synthetic offline identities, `FakeClock`, in-process `threading.RLock`, and disposable JSON storage only. No live targets, real credentials, network calls (except `git fetch`/`git push`), GPUs, or production mutations are used. Asymmetric wire cryptography (Ed25519/JWS/mTLS), real device attestation (FIDO2/WebAuthn), cross-process SQLite WAL atomicity and OS/power-loss durability, live Féith revocation routing, legacy control retirement, and real hardware safety interlock thresholds remain **explicitly unproved**.

---

## 1. Executive Verdict & Rationale

Independent non-author qualification of `RIALU-000-R5` (`b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc`, policy contract `2.4.0`, `IMPLEMENTATION_REVISION = "RIALU-000-R5"`) confirms that all five `REV-R4` findings (`REV-R4-01`..`REV-R4-05`, 3 Medium and 2 Low) are genuinely remediated without introducing any Critical, High, or Medium regressions:

1. **100% G1 Reproduction Match:** Every single reported R5 figure was reproduced identically on Iris:
   - Raw unfiltered pre-review `pytest tests/ -q`: **`597 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings, `23.69s`).
   - New R5 author suite `tests/r5_regression/`: **`10 passed`** (`400` non-vacuous alternated race rounds).
   - Untouched frozen R4 RED probes (`tests/r4_review/red_findings_r4_review.py`): **`9 passed, 0 failed`** on R5 (`b04a10ef`) — and independently proved **`9 failed, 0 passed`** on a temporary detached worktree at `bfe5efefa0fcb348f14283eb09e4020c87fa6d3c` (verified zero `tools/` and `docs/v2/contracts/` diff vs exact R4 tested `0011885f`), which was cleanly removed after proof.
   - Untouched frozen R3 RED probes (`tests/r3_review/red_findings_r3_review.py`): **`9 passed`** (`18/18` combined frozen R3+R4 probes GREEN).
   - All prior suites byte-for-byte untouched and GREEN: R4 independent `8/8` (`400` races), R4 author regression `14/14` (`400` races), R3 independent `10/10` (`600` races), R3 compat `8/8`, R3 author races `6/6` (`600` races), reconciled R2 positives `7/7` (`400` races), migrated `27/27` (all 23 numerics + `p2_fit` + branch assertions intact), `tests/v2/` `135/135`, and explicit frozen R2 historical reds `15/20` (same 5 obsolete R2 setup fixtures `01d, 02a, 02b, 07b, 08b` separately accounted for).
   - Scoped statement coverage across the 184 pre-review policy tests: **`87%`** (`3,027` stmts, `405` miss) — exact statement-for-statement match to R5's report.
   - Stdlib-only `/usr/bin/python3` import and Draft 2020-12 schema `2.4.0` validation: **PASS**.
2. **Full Delta & Fresh Adversarial G2 Audit (`2,017` additions / `418` deletions across 7 files in `b04a10ef`, including `1,005` changed lines in `evaluator.py` and `233` in `store.py`):**
   - Line-by-line review of `tools/v2_policy/{__init__.py,models.py,store.py,evaluator.py}` and `tests/r5_regression/` confirmed zero weakened expectations, zero modifications to pre-existing tests/contracts/reports, coherent lifecycle remediation across `REV-R4-01`..`03`, exact 1:1 Draft 2020-12 parity on all 6 normative `const` ceilings (`REV-R4-04`), and pre-validation guards across the targeted `REV-R4-05` paths.
   - Fresh independent adversarial suite `tests/r5_review/test_r5_independent_verification.py` (**`9/9 PASSED`**, **`400` new alternated race rounds**, pushing total raw unfiltered suite to **`606/606 PASSED`** and policy coverage to `3,027` stmts / `397` miss / **`87%`**) exercised multi-agent ambiguity/cross-worker isolation, multi-run emergency/interlock stops under deep clock rollback, combined rollback + degraded persistence on `worker_reconnect()` and `evaluate_safety_interlock()`, cross-source terminal receipt swaps, corrupt JSON snapshot fail-closed loading, R4 `2.4.0` -> R5 `2.4.0` snapshot fail-closed behavior, structural/uniqueItems schema parity, budget-device revocation, uncertain-claim restart/reconciliation, and 4 new 100-round alternated races (`complete_run` vs `safety_interlock`, `complete_run` vs `worker_disconnect`, `issue_direct_emergency(stop)` vs `worker_disconnect`, concurrent `authorise_proposal` against shared `BudgetApproval`).
3. **Zero Material Open Findings (`0 Critical, 0 High, 0 Medium`):**
   - Four strictly non-blocking **Low / Informational** observations (`NOTE-R5-01`..`NOTE-R5-04`) were identified during deep adversarial probing. Every one of them **fails closed** with zero authorization bypass, zero revocation bypass, zero resource leak, and zero silent policy reinterpretation. They are recorded transparently in Section 4 and [finding-matrix.md](finding-matrix.md) for owner awareness and downstream hardening (`RIALU-008` / `RIALU-SEC-001`).

---

## 2. Gate G0 & G1 — Provenance, Reproduction & File Hash Verification

### 2.1 Execution Environment & Tool Versions

- **Host:** `Iris` (`Linux Iris 7.0.0-44-generic x86_64`, Intel Core Ultra 9 285, 24 CPUs)
- **Headroom at G0:** `99Gi` available RAM (`125Gi` total), `1.4T` available disk (`60%` used of `3.6T`), `10/10` worktrees clean (`dirty=0`)
- **Env:** `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`; `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB` unset
- **Tools:** `git 2.43.0`, `/usr/bin/python3` `3.12.3` (stdlib check), `/tmp/rialu-001-r2-venv` (`pytest 9.2.0`, `pytest-asyncio 1.5.0`, `pytest-cov 7.1.0`, `coverage 7.18.1`, `jsonschema 4.26.0`, `fastapi 0.170.7`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`)

### 2.2 Complete G1 & G2 Verification Table

| Check | Target / Ref | Command (Env: `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`) | Observed Result | Author Claim | Comparison |
| --- | --- | --- | --- | --- | --- |
| **Stdlib-Only Import** | Merged `7ec9f683` (`b04a10ef`) | `/usr/bin/python3 -c "import tools.v2_policy as vp; ev = vp.PolicyEvaluator(); ..."` | **PASS (`2.4.0 RIALU-000-R4 / RIALU-000-R5`)** | PASS | Exact match |
| **Draft 2020-12 Schema** | Merged `7ec9f683` (`b04a10ef`) | `Draft202012Validator.check_schema` + `.validate(policy-v2.json)` | **VALID (`2.4.0 RIALU-000-R4`)** | VALID | Exact match |
| **Raw Unfiltered Suite (Pre-Review)** | Merged `7ec9f683` (`b04a10ef`) | `pytest tests/ -q` | **`597 passed, 0 failed, 0 skipped, 0 errors`** (`12` warnings, `23.69s`) | `597/597` | **Exact match** |
| **R5 Author Regression & Races** | Merged `7ec9f683` | `pytest tests/r5_regression/ -v` | **`10 passed, 0 failed`** (`0.76s`, `400` races) | `10/10` (`400` races) | Exact match |
| **Untouched Frozen R4 RED Probes (R5)** | Merged `7ec9f683` | `pytest tests/r4_review/red_findings_r4_review.py -v` | **`9 passed, 0 failed`** (`0.08s`) | `9/9` GREEN | Exact match; byte-for-byte untouched |
| **Detached Exact R4 Baseline Proof** | Detached `bfe5efe` (`tools/` == `0011885f`) | `pytest tests/r4_review/red_findings_r4_review.py -v` | **`9 failed, 0 passed`** (`0.20s`) | `9/9` FAILED | Confirmed & temp worktree removed |
| **Untouched R4 Independent Suite** | Merged `7ec9f683` | `pytest tests/r4_review/test_r4_independent_verification.py -v` | **`8 passed, 0 failed`** (`0.67s`, `400` races) | `8/8` (`400` races) | Exact match |
| **Untouched R4 Author Regression** | Merged `7ec9f683` | `pytest tests/r4_regression/ -v` | **`14 passed, 0 failed`** (`1.06s`, `400` races) | `14/14` (`400` races) | Exact match |
| **Untouched Frozen R3 RED Probes** | Merged `7ec9f683` | `pytest tests/r3_review/red_findings_r3_review.py -v` | **`9 passed, 0 failed`** (`0.05s`) | `9/9` GREEN | Exact match |
| **Untouched R3 Compat Suite** | Merged `7ec9f683` | `pytest tests/r3_review/compat_r2_historical_r3.py -v` | **`8 passed, 0 failed`** (`0.38s`) | `8/8` | Exact match |
| **Untouched R3 Independent Controls** | Merged `7ec9f683` | `pytest tests/r3_review/test_r3_independent_verification.py -v` | **`10 passed, 0 failed`** (`0.77s`, `600` races) | `10/10` (`600` races) | Exact match |
| **R3 Author Barrier Races** | Merged `7ec9f683` | `pytest tests/v2/test_rialu_000_r3_races.py -v` | **`6 passed, 0 failed`** (`0.68s`, `600` races) | `6/6` (`600` races) | Exact match |
| **Reconciled R2 Independent Positives** | Merged `7ec9f683` | `pytest tests/r2_review/test_r2_independent_verification.py -v` | **`7 passed, 0 failed`** (`0.57s`, `400` races) | `7/7` | Exact match |
| **Migrated 20+7 Regression Suite** | Merged `7ec9f683` | `pytest tests/v2/test_rialu_000_r3_r2_review_regression.py -q` | **`27 passed, 0 failed`** (`0.58s`) | `27/27` | Exact match (23 numerics + `p2_fit` + branches intact) |
| **v2 Policy Suite** | Merged `7ec9f683` | `pytest tests/v2/ -q` | **`135 passed, 0 failed`** (`2.50s`) | `135/135` | Exact match |
| **Untouched Frozen R2 Reds (Explicit)** | Merged `7ec9f683` | `pytest tests/r2_review/red_findings_r2_review.py -v` | **`15 passed, 5 failed`** (`0.09s`) | `15/20` | Exact match; 5 obsolete R2 fixtures (`01d, 02a, 02b, 07b, 08b`) explicitly reconciled in R3 compat & migrated 27 |
| **Scoped Coverage (Pre-Review 184 Tests)** | Merged `7ec9f683` | `pytest ... --cov=tools/v2_policy --cov-report=term-missing -q` | **`184 passed`, `87%`** (`3,027` stmts, `405` miss) | `87%` (`3,027` / `405`) | Exact match (`__init__` 100%, `models` 97%, `store` 86%, `evaluator` 85%) |
| **New R5 Independent Suite (G2)** | Review branch (`HEAD`) | `pytest tests/r5_review/test_r5_independent_verification.py -v` | **`9 passed, 0 failed`** (`0.69s`, `400` new races) | New independent | 100% GREEN; both orderings asserted on all 4 races |
| **Raw Unfiltered Suite (Review Branch)** | Review branch (`HEAD`) | `pytest tests/ -q` | **`606 passed, 0 failed, 0 skipped, 0 errors`** (`12` warnings, `23.25s`) | New independent | **100% GREEN raw unfiltered (`597 + 9`)** |
| **Scoped Coverage (Review Branch 193 Tests)** | Review branch (`HEAD`) | `pytest ... tests/r5_review/test_*.py --cov=tools/v2_policy --cov-report=term -q` | **`193 passed`, `87%`** (`3,027` stmts, `397` miss) | New independent | Coverage reduced miss `405 -> 397`; **coverage does not prove security** |

**Total Non-Vacuous Alternated Concurrency Race Evidence:** `3,200` alternated barrier-synchronised rounds (`400` new `r5_review` + `400` `r5_regression` + `400` `r4_review` + `400` `r4_regression` + `600` `r3_review` + `600` `r3_races` + `400` `r2_review`), all passing with both competing orderings observed and zero test scheduler forcing.

### 2.3 SHA-256 File Integrity Verification

| File | Verified SHA-256 | Integrity Status |
| --- | --- | --- |
| `tests/r4_review/red_findings_r4_review.py` | `037350b5e6b410575017bcb8b9f7c53dcf50fe915b1bef9f54403b77483b51ad` | Frozen — matches R4 review & R5 report |
| `tests/r4_review/test_r4_independent_verification.py` | `5419fcc556d1f9fc50e5fbd80d7c9bb6bc41b3a4657ddc481f20ea0a0e590e10` | Frozen — matches R4 review & R5 report |
| `tests/r4_regression/test_rialu_000_r4_remediation.py` | `97f3cc6d3d7d7f7d98e42ee2bc990e87bff3b7a515681e017635af7e93797344` | Unchanged vs `bfe5efe` |
| `tests/r4_regression/test_rialu_000_r4_races.py` | `f5e964b40ee17efe187950c2f15ec78fb3a2d4e6fe048871597a753ba5277dbd` | Unchanged vs `bfe5efe` |
| `tests/r3_review/red_findings_r3_review.py` | `526837db59fbaa6abb5a08b3b80510b4a4e0c7952454791fa585d28c4e82d012` | Frozen — unchanged since R3 review |
| `tests/r3_review/test_r3_independent_verification.py` | `cf84a0a3089e17af31435e114b6988b3a5815d866333b153dfd75d496643422f` | Frozen — unchanged since R3 review |
| `tests/r3_review/compat_r2_historical_r3.py` | `36e95b5eb72e95367dc6ce4bc2072f0a1aecef714bec0e05cdb92b0d4569b348` | Frozen — unchanged since R3 review |
| `tests/r2_review/red_findings_r2_review.py` | `1660892d2391bbfee8381668e3c25b2af6c648292432ec9a9a80a2e553a87ef5` | Frozen — unchanged since R2 review |
| `tests/r2_review/test_r2_independent_verification.py` | `efd80517fee91dfe26d372c859b5337095294d147c31ff814fccbf2100d24bcf` | Preserved — unchanged vs `bfe5efe` |
| `tests/v2/test_rialu_000_r3_r2_review_regression.py` | `58c1918da796c24fea187b89f07720c11697379600386be8b953cc3aabdf5885` | Preserved — unchanged vs `bfe5efe` |
| `docs/v2/contracts/policy-v2.json` | `3e4f3366ec8a43389a42e8be98628ae958331a27fb7baef5a9157d5344ff19ab` | 2.4.0 contract unchanged |
| `docs/v2/contracts/policy-schema-v2.json` | `102f2df94a519e92b04039e7f11b87273be52c378bb6cad82de6fe8a52f09025` | 2.4.0 schema unchanged |
| `tools/v2_policy/__init__.py` | `c5267766926439d65cb688f7c2899dc7c7ba0093ff7ef509937b64bfbf0913e6` | Exact match to `b04a10ef` (unmodified by review) |
| `tools/v2_policy/models.py` | `775fe36064ee7da7bf993337b530ab962a24a374ad7691f2523b991c106c6108` | Exact match to `b04a10ef` (unmodified by review) |
| `tools/v2_policy/store.py` | `e0a1216317e2273fa5abad1ea30b52f538a9f063fc202dd3815a1ed95b999846` | Exact match to `b04a10ef` (unmodified by review) |
| `tools/v2_policy/evaluator.py` | `636b884c4b0f8caaf5adf62ba16f84e5648981989110f9086de010cb632e1ca3` | Exact match to `b04a10ef` (unmodified by review) |
| `tests/r5_regression/__init__.py` | `c66b37e6862895f2fa3daee8ecdf0407bc6475b1397cd194ebc2c4a8a7acf707` | Exact match to `b04a10ef` |
| `tests/r5_regression/test_rialu_000_r5_remediation.py` | `0271783f652adcfec39533c3b374ebcae0f00e17935088dcb9c0ce9e2c7970e2` | Exact match to `b04a10ef` |
| `tests/r5_regression/test_rialu_000_r5_races.py` | `96f70d220f8aebc09c6aaa6728e4e554caa8ffd5443eb6bedf6ee5ec55fb6a89` | Exact match to `b04a10ef` |
| `tests/r5_review/__init__.py` | `fdbad227fe43484d6dd833e948cf255b4320a9215edd24455e2369e53c126f7f` | New independent review file |
| `tests/r5_review/test_r5_independent_verification.py` | `897c219786d0f416f4f02ec5dba5193903c65fb7a2ec51413416c4f21381a476` | New independent review file |

---

## 3. Gate G2 — Independent Technical Assessment of Full R5 Delta

Full diff inspection of `b04a10ef` (`7 files changed, 2,017 insertions(+), 418 deletions(-)`; zero changes to pre-existing tests, contracts, docs, or v1 runtime) confirmed:

- **Exact Executing Principal Binding & Restrictive Terminal Authority (`REV-R4-01`):** `mark_grant_executed()` and `record_run_event()` persist immutable `executed_by` across `executed_grants[req_id]`, `runs[run_id]`, and `"started"` events. `complete_run()` enforces exact `worker_principal.principal_id == exec_rec["executed_by"]` plus cross-check with `run_rec.get("executed_by")`, blocking peer `coding_agent` completion both normally and post-revocation of the starting agent. Dual-worker agent assignment fails closed with `WORKER_IDENTITY_AMBIGUOUS`, cross-worker completion fails closed with `WORKER_IDENTITY_UNBOUND`, cross-project completion fails closed with `CROSS_PROJECT_ACCESS_DENIED`, while legitimate completion of an already-running job under quarantine/lockdown and restrictive multi-run emergency/interlock stops operate cleanly with atomic allocation release.
- **Clock Rollback Separation & Monotonic Lifecycle vs Freshness (`REV-R4-02`):** `_observe_raw_clock()` and `_is_clock_rolled_back()` are cleanly separated from `_monotonic_event_ts(min_ts=_run_monotonic_floor(...))`. Under host clock rollback, restrictive `issue_direct_emergency(stop/quarantine)`, `worker_reconnect()`, `revoke_device()`, `revoke_principal()`, `propagate_revocation()`, and `set_publication_freeze(frozen=True)` preserve strictly monotonic lineage (including multi-run `max(T1, T2)` floors and combined rollback + persistence-write-failure reconnect reconciliation), while `refresh_auth_state()` raises `ValueError("CLOCK_ROLLBACK_DETECTED")`, `worker_reconnect()`/`propagate_revocation()` refuse to refresh `last_auth_sync_ts`, `last_observed_ts` survives restart, and all authority-increasing and `OwnerConfirmation`-attached operations fail closed with `CLOCK_ROLLBACK_DETECTED`.
- **Terminal Receipt Authenticity, `terminal_ts`, & Durability (`REV-R4-03`):** `verify_start_lineage()` strictly enforces `terminal_ts` presence, finite non-boolean numeric type, and exact match to `latest_term_ts`, and validates genuine persisted terminal receipts across all 4 terminal sources (`authenticated_completion`, `direct_emergency`, `emergency_order_reconciliation`, `safety_interlock`). Substituted START receipts, persisted/pending DENY receipts, uncommitted pending-only receipts, cross-source receipt swaps (e.g., interlock vs direct emergency, quarantine vs stop), tampered `public_evidence["final_state"]`, and wrong-run receipts are all rejected. Degraded local emergency/reconnect/interlock paths honestly report `durable_ack=False, persistence_degraded=True`, buffer reconciliation receipts atomically under `_lock`, and reconcile cleanly upon `reconcile_persistence()`.
- **Contract / Schema / Runtime Parity (`REV-R4-04`) & `2.4.0` Version Decision:** `validate_policy_data()` enforces exact integer equality for all 6 normative Draft 2020-12 `const` security ceilings (`60, 30, 900, 900, 259200, 2`), `max_owner_confirmation_ttl_seconds == 60`, and `is_valid_int_value` on `max_claims_per_grant`/`max_starts_per_grant` (eliminating `True == 1` coercion), matching `policy-schema-v2.json` across `const`, `uniqueItems`, `additionalProperties: false`, and legacy `2.0.0`..`2.3.9` rejection. Preserving policy contract `2.4.0` (`policy_revision: RIALU-000-R4`, `IMPLEMENTATION_REVISION: RIALU-000-R5`) introduces zero silent policy reinterpretation; the internal `DurablePolicyStore` JSON snapshot delta is assessed in `NOTE-R5-04`.
- **Input Validation, Budget/Resource/Grant/Scope & Corrupt State (`REV-R4-05` & Prior Invariants):** Targeted malformed inputs (`principal`, `assigned_projects` including `str` substring traps, `budget_approval`, `target_workers`) fail closed with audited denial receipts and zero side effects. Cumulative budget spend, write-failure rollback, budget-device revocation (`BUDGET_DEVICE_REVOKED`), single-use grants, recovery scope isolation, uncertain-claim restart/degraded protection, and corrupt JSON snapshot rejection (`DurablePolicyStore.from_json()`) all hold cleanly.

---

## 4. Non-Blocking Residual Hardening Notes (`0 Critical, 0 High, 0 Medium`; `3 Low + 1 Informational`)

All four observations below **fail closed** with zero authorization bypass, zero revocation bypass, zero resource leak, and zero silent policy reinterpretation. None blocks offline `PASS_ENGINEERING`; all are documented for owner transparency and downstream `RIALU-008` / `RIALU-SEC-001` implementation:

| Note ID | Severity | Source Location (`b04a10ef`) | Independent Observation & Why Non-Blocking |
| --- | :---: | --- | --- |
| **NOTE-R5-01** | **Low** | `tools/v2_policy/evaluator.py:2276, 2722, 2807, 3260, 3300, 4221, 4885, 4907, 5027, 5133, 5484, 5567`; `models.py:1320-1328` | Beyond the four `REV-R4-05` input classes fixed in R5 (`principal`, `assigned_projects`, `budget_approval`, `target_workers`), passing wrong-typed Python objects for *other* parameters — e.g. `grant="bad"`, `proposal="bad"`, `proposal.limits="bad"`, `proposal.allowed_resources=None`, `payload="bad"` to `evaluate()`/`authorise_proposal()`/`consume_grant()`/`execute_on_worker()`/`submit_proposal()`/`resume_worker()`/`release_fleet_lockdown()`/`set_publication_freeze()`, `sample="bad"`/`candidate_policy="bad"` to `evaluate_safety_interlock()`, or an unregistered alias to `worker_reconnect()`/`worker_disconnect()` — raises unhandled `AttributeError`/`TypeError`/`ValueError`/`KeyError` with `0` audit receipts. **Fail-closed:** aborts with zero authority granted and zero state mutated; enforce typed boundary deserialization + audited denial at live API entrypoints (`RIALU-008` / `RIALU-SEC-001`). |
| **NOTE-R5-02** | **Low** | `tools/v2_policy/evaluator.py:4158-4174` (`propagate_revocation`), `3370` (`mark_claim_launch_uncertain`), `2320` (direct `evaluate` emergency) | `propagate_revocation()` computes monotonic `now = self._monotonic_event_ts()` and stores `delivered_at = now`, but omits `occurrence_ts=now` on `self._build_receipt(...)`, so under clock rollback the `REVOCATION_PROPAGATED` receipt stamps the raw rolled-back clock (sorting before the `allowed_revoke_principal` receipt in `chronological_receipts()`). Similarly, `mark_claim_launch_uncertain()` and direct ungranted `evaluate(stop/quarantine/revoke)` stamp receipts with raw clock under rollback. **Fail-closed:** does not affect `verify_start_lineage()`, does not refresh/grant authority, and does not bypass revocation. |
| **NOTE-R5-03** | **Low** | `tools/v2_policy/store.py:748, 804-815, 901-965` (`verify_start_lineage`) | Defense-in-depth tamper checks (only reachable if an attacker already holds raw write access to corrupt internal `DurablePolicyStore` dicts AND holds another genuine allow receipt on the same worker after `executed_at`): `verify_start_lineage()` verifies `c_rcpt.occurrence_ts >= executed_at` rather than exact `c_rcpt.occurrence_ts == terminal_ts`, does not require a non-empty `"started"` event in `run_rec["events"]`, does not require `public_evidence.get("delivery_state") == "acknowledged"` on `direct_emergency` receipts (distinguishing `issue_direct_emergency` from non-mutating `evaluate(action="stop")`), and does not require `outstanding_orders_reconciled >= 1` and `actor_id == "private-verifier-system"` on `emergency_order_reconciliation` receipts. Also note operationally that removing a `coding_agent` from `worker.assigned_agent_ids` after a historical run completed flags that historical run in `verify_start_lineage()` (fail-closed; model historical agent assignment immutably in `RIALU-008`), and passing duplicate worker aliases in `issue_direct_emergency(target_workers=["w", "w"])` for a disconnected worker queues duplicate `OutstandingOrder` entries (reconciled cleanly on reconnect). |
| **NOTE-R5-04** | **Informational** | `tools/v2_policy/store.py:532, 640, 740, 931, 985` vs `policy-v2.json` (`2.4.0`) | R5's decision to retain policy contract `schema_version: 2.4.0` (`IMPLEMENTATION_REVISION: RIALU-000-R5`) is sound for the policy contract with zero silent reinterpretation. However, R5's internal `DurablePolicyStore` JSON format now requires `executed_by` (on `executed_grants`/`runs`) and `completion_receipt_id` (on emergency/interlock terminal runs) without an explicit store-format version field; loading a pre-R5 R4 `2.4.0` snapshot into R5 **fails closed** (`MISSING_EXECUTION_PRINCIPAL` on `complete_run`, `verify_start_lineage() == False`, recoverable via owner emergency stop). Safe for offline disposable storage; track explicit durable store schema versioning in `RIALU-008`. |

---

## 5. Gate G3 — Allowed Writes, Unresolved Limitations & Owner Recommendation

- **Allowed Writes Strictly Honored:** Only new `tests/r5_review/`, `reports/v2/RIALU-000-R5-REVIEW/`, and `briefs/RIALU-000-R5-REVIEW.md` status (`done`), plus the single documented `briefs/RIALU-000-R5.md` merge-conflict status normalization (`done`) per `docs/v2/wave10-execution.md`. Zero edits to `tools/v2_policy/`, `docs/v2/contracts/`, author tests, frozen probes, historical reports, v1 code, migrations, or production/live paths.
- **Explicitly Unproved / Deferred Boundaries (NO Live Security Claim):**
  1. Asymmetric wire cryptography (Ed25519/JWS/mTLS) and real device attestation (FIDO2/WebAuthn) — deferred to `RIALU-008` / `TIMIRE-SEC-001`.
  2. Cross-process atomicity (SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL`), distributed UUIDv7 receipt IDs (`SEC-R1-17`), and OS/power-loss crash durability — deferred to `TIMIRE-SEC-001` / `RIALU-008`.
  3. Live Féith emergency/revocation transport, partitioned revocation propagation vs 30s non-SLA target, retirement of inherited hosted machine-authority routes, and hosted/MCP hardening (`RIALU-SEC-001`) — strictly held.
  4. Real hardware safety interlock thresholds — synthetic dimensionless metrics only; real thresholds require explicit owner decision prior to live wiring.
- **Owner Recommendation:**
  - Record **`PASS_ENGINEERING` (offline model only)** for `RIALU-000-R5` at tested commit **`b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc`** (`tree 8c5e746f83e2bdbbf91291403deb24fb0a508621`, report tip `192167fa25d2a500b45099ed45e93e83bd2385d6`).
  - Owner acceptance of the offline `2.4.0` / `RIALU-000-R5` authority model remains a **separate owner decision**.
  - Maintain all downstream holds (`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, `003`/`004`/`009` release, `COST-001` G1–G6, privileged/live controls, production migration/deployment, `main` merge, commercial release) until explicit owner release; carry `NOTE-R5-01`..`NOTE-R5-04` into downstream `RIALU-008` / `RIALU-SEC-001` hardening checklists.

Complete closure & traceability matrix is in [finding-matrix.md](finding-matrix.md). Machine-readable summary is in [summary.json](summary.json). Full test manifest is in [test-manifest.txt](test-manifest.txt).
