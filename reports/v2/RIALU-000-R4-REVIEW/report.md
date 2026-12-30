# RIALU-000-R4-REVIEW — Independent Offline Authority Security Qualification Report

**Brief:** [briefs/RIALU-000-R4-REVIEW.md](../../../briefs/RIALU-000-R4-REVIEW.md) — Independent offline authority qualification (2.4.0, Gates G0–G3)
**Authority:** [docs/v2/owner-disposition-wave7-2026-12-30.md](../../../docs/v2/owner-disposition-wave7-2026-12-30.md)
**Date:** 2026-12-30
**Reviewer Identity & Independence:** Fresh independent non-author security review session (Antigravity / Gemini Neon, assigned by owner to host `Iris`, CPU-only `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`, isolated worktree `/home/Projects/rialu-wt-000-r4-review`, branch `dev/v2.0-rialu-000-r4-review`; brief originally named `Lily`, owner reassigned execution to `Iris` in a fresh independent session). Zero authorship of `RIALU-000-R4` (`0011885f`, `742540e6`), `RIALU-000-R3` (`49bcb789`), `RIALU-000-R2` (`9ed6f417`), or `RIALU-000-R1` (`22b95ca2`). Zero corrective edits made to authority source, contracts, schema, docs, or prior tests.
**Pinned Review Targets & Ancestors Verified:**
- Wave 8 registration (`origin/dev/v2.0-wave8-spec`): `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` (`tree 8dacddb3d4a0789dfe13493bc8872bacfbcb6b98`)
- R4 report tip (merged `--no-ff` at `01882efd5830a7b1c439d45f552ae8081e83b201`): `742540e67f4cd2674e58a1606f59ecebf4c1b7cd` (`tree f82ab5ee81153c15da409675c79813efec04dff5`)
- **R4 tested implementation:** **`0011885f133f88ad328e459ddd9ed1546adce276`** (`tree e00bf5acda82529e1c82fc70e0d00049cd0ba19e`) — verified **zero post-test source drift** (`0011885f..742540e6` touches ONLY `briefs/RIALU-000-R4.md` status and `reports/v2/RIALU-000-R4/*`; note `briefs/RIALU-000-R4.md` status remained `in-progress` in `742540e6`)
- Prior R3 review: `be4359a4b792cb8350877a5acd97452d7c7a894d` *(verified ancestor of `0011885f`)*
- Prior R3 tested: `49bcb789bd7aebc01d9d223e2d8db92dda408eaa` *(verified ancestor of `be4359a4`, zero source drift vs `be4359a4`)*
- Prior R2 historic review: `f86d93ef727f4779fda0b37eb362bd29c6d4491b` *(verified ancestor of `49bcb789`)*
- Zero W5 workspace merge verified (`origin/integration/rialu-w5-integration-001` is NOT an ancestor of `HEAD`).

**Review Execution Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS`
**Independent Review Verdict on `RIALU-000-R4` (`0011885f`):** **`REVISION_REQUIRED`**
**Owner Acceptance Recommendation:** **`WITHHOLD_UNCONDITIONAL_ACCEPTANCE_PENDING_SURGICAL_REVISION`** *(all prior Critical/High findings are closed and raw unfiltered `pytest tests/` is genuinely 100% green `579/579 -> 587/587`, but fresh adversarial G2 testing uncovered 3 Medium and 2 Low open defects directly inside R4's new completion, terminal-lineage, schema-ceiling, and malformed-input code paths — frozen as 9 RED probes in `tests/r4_review/red_findings_r4_review.py`)*
**Downstream Release Status:** **`HELD`** *(`TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, all privileged controls, production migration/deployment, and commercial release remain strictly held; zero live security clearance)*

> **Public Repository Safety & Offline Scope Notice:** All tests, probes, and findings use synthetic offline identities, fake time, and disposable local storage only. No live targets, real credentials, network calls (except `git fetch`/`git push`), or real hardware thresholds are used. Asymmetric wire crypto, real device trust, cross-process/power-loss durability, live revocation routing, legacy control retirement, and real hardware thresholds remain explicitly unproved.

---

## 1. Executive Verdict & Rationale

`RIALU-000-R4` (`0011885f133f88ad328e459ddd9ed1546adce276`, policy contract `2.4.0`) achieved major, verifiable progress:
- Independently reproduced **100% of reported G1 numbers**: raw unfiltered `pytest tests/` **`579 passed, 0 failed, 0 skipped, 0 errors`** (`12` pre-existing warnings), `135/135` `tests/v2/`, `14/14` `tests/r4_regression/` (400 alternated race rounds), untouched `9/9` frozen R3 red probes converted to GREEN by source correction alone, untouched `8/8` R3 compat tests, untouched `10/10` R3 independent controls (600 alternated race rounds), `7/7` reconciled active historical R2 positives, `27/27` migrated regressions, `6/6` R3 author races (600 alternated rounds), untouched explicit frozen R2 reds `15/20` (with all 5 failures independently confirmed as obsolete R2 setup fixtures), Draft 2020-12 schema `2.4.0`, and stdlib-only `/usr/bin/python3` import.
- Independently reproduced prior red baselines on temporary detached worktrees (`be4359a4`: `9/9 FAILED` R3 reds, `5 passed / 2 failed` R2 independent suite; `f86d93ef`: `20/20 FAILED` R2 reds, `7/7 PASSED` R2 positives) and cleaned up temporary detached worktrees while preserving all 8 existing sibling worktrees untouched.
- Confirmed via line-by-line diff audit (`be4359a4..0011885f`) that all frozen evidence files (`tests/r2_review/red_findings_r2_review.py`, `tests/r3_review/*`, all prior `reports/v2/RIALU-000*`) are byte-for-byte untouched, all 96 retained R1/R2 and 135 R3 cases are preserved with zero weakened expectations, all 23 omitted malformed numerics (`29/29`), exact post-restart `p2_fit` budget boundary, branch state/reason/resource/side-effect checks, and genuinely eligible dual-outcome alternated races are restored.
- **Zero Critical and zero High findings remain open.** All 9 frozen R3 defect probes pass, `REV-R3-02` and `REV-R3-03` are cleanly closed, and fresh independent 400-round alternated races (`complete_run` vs `issue_direct_emergency`, `complete_run` vs `evaluate_safety_interlock`, `coding_agent` `complete_run` vs `revoke_principal`, degraded `reconcile_uncertain_claim` with proof vs `reconcile_persistence`) all pass with both orderings observed and zero invariant violations.

**However, fresh independent adversarial G2 review uncovered 5 new open findings (0 Critical, 0 High, 3 Medium, 2 Low) — frozen as 9 empirically reproducible RED probes in [tests/r4_review/red_findings_r4_review.py](../../../tests/r4_review/red_findings_r4_review.py) — directly within R4's new completion, terminal-lineage, schema-validation, and malformed-input code paths:**

1. **`REV-R4-01` (Medium — `SEC-R1-06`, `SEC-R1-15`, `REV-R3-01`):** On multi-agent workers (`assigned_agent_ids` containing `>1` `coding_agent`), `execute_on_worker()` omits `executed_by` from `store.executed_grants` (`evaluator.py:2288-2332`, `store.py:504-540`), `complete_run()` checks only role equality and `assigned_agent_ids` membership (`evaluator.py:3558-3566`), and `verify_start_lineage()` checks `c_by in worker.assigned_agent_ids` (`store.py:811`). A peer `coding_agent` (`agent-coder-02`) on the same worker can forcibly cancel/complete `agent-coder-01`'s active run and release its GPU allocations — **even after `agent-coder-01` has been explicitly revoked via `revoke_principal()`** — and `verify_start_lineage()` still returns `(True, [])`. *(2 frozen RED probes: `test_rev_r4_01a..b`.)*
2. **`REV-R4-02` (Medium — `SEC-R1-06`, `SEC-R1-14`, `REV-R3-01`):** `_advance_clock_watermark()` (`evaluator.py:765-769`) clamps `store.last_observed_ts` monotonically **but returns the raw rolled-back `self.clock.now_ts`**. Consequently, legitimate restrictive `issue_direct_emergency(action="stop")` (`evaluator.py:4443, 4602-4607`) and `worker_reconnect()` order reconciliation (`evaluator.py:4712, 4723-4730`) under host clock rollback pass the rolled-back timestamp into `record_run_event(..., "stopped", now)`, recording `occurrence_ts < executed_at` and `terminal_ts < executed_at` and **permanently breaking `verify_start_lineage()`** even after restart. *(2 frozen RED probes: `test_rev_r4_02a..b`.)*
3. **`REV-R4-03` (Medium — `SEC-R1-06`, `SEC-R1-14`, `REV-R3-01`):** `DurablePolicyStore.verify_start_lineage()` (`store.py:785-789, 815-829`) misses three terminal-lineage tamperings: (a) does not verify `c_rcpt.reason_code == "RUN_COMPLETED"` (or completion disposition), allowing the **execution START receipt** (`POLICY_ALLOW`, same `decision="allow"`, `run_id`, `attempt_id`, `actor_id`, `actor_role`) to be substituted as `completion_receipt_id` and pass `(True, [])`; (b) checks only ID existence in `pending_audit_reconciliation`, allowing a buffered `PERSISTENCE_WRITE_FAILED` **DENY** receipt to pass as `completion_receipt_id`; (c) silently skips `terminal_ts` validation when `terminal_ts` is deleted/missing from a terminal run. *(3 frozen RED probes: `test_rev_r4_03a..c`.)*
4. **`REV-R4-04` (Low — `SEC-R1-16`, `REV-R3-05b`):** Runtime stdlib `validate_policy_data()` (`evaluator.py:382-411, 489-502`) enforces `max_owner_confirmation_ttl_seconds == 60`, but fails to enforce 6 other normative Draft 2020-12 `const` security ceilings (`max_auth_staleness_seconds=60`, `revocation_propagation_target_seconds=30`, `max_grant_ttl_seconds=900`, `max_interact_ttl_seconds=900`, `max_runtime_seconds=259200`, `max_gpus=2`), allowing weakened `2.4.0` policy files rejected by `policy-schema-v2.json` to load at runtime. *(1 frozen RED probe: `test_rev_r4_04_*`.)*
5. **`REV-R4-05` (Low — `SEC-R1-01`, `SEC-R1-03`, `REV-R3-04`):** Remaining pre-validation dereference crashes (unhandled `AttributeError`/`TypeError`, zero audit receipt) on malformed Python inputs in `evaluate()` (`evaluator.py:2190`, non-`Principal`), `_precheck_request()` and `complete_run()` (`evaluator.py:1988, 3569`, `assigned_projects=None`), `authorise_proposal()` (`evaluator.py:2739`, non-`BudgetApproval`), and `issue_direct_emergency()` (`models.py:1375`, non-string element in `target_workers`). *(1 frozen RED probe: `test_rev_r4_05_*`.)*

Because `briefs/RIALU-000-R4-REVIEW.md` requires zero material open findings for `PASS_ENGINEERING`, and `REV-R4-01`, `REV-R4-02`, and `REV-R4-03` are empirically proven **Medium** defects directly in R4's new completion and lineage paths, the independent verdict is **`REVISION_REQUIRED`**.

---

## 2. Gate G0 — Independence, Environment & Exact Pinned Inputs

- **Reviewer Independence:** Fresh independent non-author session on host `Iris` (Linux `7.0.0-44-generic` x86_64), CPU-only (`CUDA_VISIBLE_DEVICES=""`), `TZ=UTC`, `RIALU_TEST=1`, isolated worktree `/home/Projects/rialu-wt-000-r4-review`, branch `dev/v2.0-rialu-000-r4-review`, disposable `tmp_path` storage.
- **Headroom at G0:** `1.4T` available on `/` (`60%` used of `3.6T`), `100Gi` available RAM (`125Gi` total, `18Gi` free), `6.2Gi` swap free.
- **Tool Versions:** `git 2.43.0`, `/usr/bin/python3` (`Python 3.12.3`, stdlib-only verification), pre-built local virtualenv `/tmp/rialu-001-r2-venv/bin/python` (`Python 3.12.3`, `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `pytest-cov 7.1.0`, `jsonschema 4.26.0`, `fastapi 0.170.7`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`).
- **Clean Sibling Worktrees Preserved (8/8 clean):** `/home/Projects/rialu`, `rialu-v2-000`, `rialu-v2-001`, `rialu-v2-001-r1`, `rialu-v2-001-r2`, `rialu-wt-000-r3-review`, `rialu-wt-000-r4`, and `rialu-wt-001-r3` all verified `0` dirty before and after review.

---

## 3. Gate G1 — Independent Reproduction & Historical Test Audit

| Verification Target | Worktree / SHA | Command | Observed Result | Author Claim | Classification |
| --- | --- | --- | --- | --- | --- |
| **Stdlib-Only Import** | Merged `01882efd` (`0011885f`) | `/usr/bin/python3 -c "from tools.v2_policy import PolicyEvaluator; ..."` | **PASS (`2.4.0 RIALU-000-R4`)** | PASS | Exact match |
| **Draft 2020-12 Schema** | Merged `01882efd` (`0011885f`) | `Draft202012Validator.check_schema` + `.validate(policy-v2.json)` | **VALID (`2.4.0 RIALU-000-R4`)** | VALID | Exact match |
| **Raw Unfiltered Full Suite (Pre-Review)** | Merged `01882efd` (`0011885f`) | `pytest tests/ -q` | **`579 passed, 0 failed, 0 skipped, 0 errors`** (`12` warnings, `24.91s`) | `579/579` | **100% GREEN raw unfiltered** |
| **v2 Policy Suite** | Merged `01882efd` | `pytest tests/v2/ -q` | **`135 passed, 0 failed`** (`2.45s`) | `135/135` | Exact match |
| **R4 Author Regression & Races** | Merged `01882efd` | `pytest tests/r4_regression/ -v` | **`14 passed, 0 failed`** (`1.12s`, `400` races) | `14/14` (`400` races) | Exact match |
| **Untouched Frozen R3 Reds** | Merged `01882efd` | `pytest tests/r3_review/red_findings_r3_review.py -v` | **`9 passed, 0 failed`** (`0.05s`) | `9/9` GREEN | Exact match; byte-for-byte untouched |
| **Untouched R3 Compat Suite** | Merged `01882efd` | `pytest tests/r3_review/compat_r2_historical_r3.py -v` | **`8 passed, 0 failed`** (`0.36s`) | `8/8` | Exact match; byte-for-byte untouched |
| **Untouched R3 Independent Controls** | Merged `01882efd` | `pytest tests/r3_review/test_r3_independent_verification.py -v` | **`10 passed, 0 failed`** (`0.76s`, `600` races) | `10/10` (`600` races) | Exact match; byte-for-byte untouched |
| **Reconciled R2 Independent Positives** | Merged `01882efd` | `pytest tests/r2_review/test_r2_independent_verification.py -v` | **`7 passed, 0 failed`** (`0.55s`) | `7/7` | Exact match; narrow setup + strengthened races |
| **Migrated 20+7 Regression Suite** | Merged `01882efd` | `pytest tests/v2/test_rialu_000_r3_r2_review_regression.py -q` | **`27 passed, 0 failed`** (`0.56s`) | `27/27` | Exact match; all 23 numerics + `p2_fit` + branches restored |
| **R3 Author Barrier Races** | Merged `01882efd` | `pytest tests/v2/test_rialu_000_r3_races.py -v` | **`6 passed, 0 failed`** (`0.67s`, `600` races) | `6/6` (`600` races) | Exact match; alternated dual orderings verified |
| **Untouched Frozen R2 Reds (Explicit)** | Merged `01882efd` | `pytest tests/r2_review/red_findings_r2_review.py -v` | **`15 passed, 5 failed`** (`0.09s`) | `15/20` | Separately classified: 5 obsolete R2 setup fixtures (`01d,02a,02b,07b,08b`) |
| **Detached Prior R3 Red Baseline** | Detached `be4359a4` | `pytest tests/r3_review/red_findings_r3_review.py -q` & `test_r2_independent_verification.py -q` | **`9 failed`**; **`5 passed, 2 failed`** | Prior red baseline | Confirmed & detached worktree removed |
| **Detached Prior R2 Red Baseline** | Detached `f86d93ef` | `pytest tests/r2_review/red_findings_r2_review.py -q` & `test_r2_independent_verification.py -q` | **`20 failed`**; **`7 passed`** | Prior red baseline | Confirmed & detached worktree removed |
| **New R4 Review Green Suite (Auto-Collected)** | Review branch (`HEAD`) | `pytest tests/r4_review/test_r4_independent_verification.py -v` | **`8 passed, 0 failed`** (`0.71s`, `400` new races) | New independent | Clean green; both race orderings verified |
| **New R4 Review Frozen RED Probes (Explicit)** | Review branch (`HEAD`) | `pytest tests/r4_review/red_findings_r4_review.py -v` | **`9 failed, 0 passed`** (`0.12s`) | New independent | Empirically proves `REV-R4-01`..`REV-R4-05` |
| **Raw Unfiltered Full Suite (Review Branch)** | Review branch (`HEAD`) | `pytest tests/ -q` | **`587 passed, 0 failed, 0 skipped, 0 errors`** (`12` warnings, `21.80s`) | New independent | **100% GREEN raw unfiltered** (`579 + 8`) |
| **Policy Statement Coverage** | Review branch (`HEAD`) | `pytest tests/v2/ tests/r2_review/test_*.py tests/r3_review/test_*.py tests/r4_regression/ tests/r4_review/test_*.py --cov=tools/v2_policy` | **`174 passed`, `86%` total stmt coverage** (`2,845` stmts, `387` miss) | R4 reported `86%` (`395` miss) | `__init__.py` 100%, `models.py` 97%, `store.py` 86%, `evaluator.py` 84% |

---

## 4. Gate G2 — Adversarial Review Technical Highlights & Trust Boundaries

- **Proof Trust Boundary (No Digest/Signature Confusion):** Confirmed `create_owner_confirmation()` stays cleanly outside `PolicyEvaluator` (which exposes zero proof-creation helper), uses stdlib SHA-256 over canonical JSON with zero custom crypto, and enforces strict single-use persistence, 3-epoch binding, `<= 60s` TTL, and direct owner/device attribution match. **SHA-256 digest binding proves offline structural integrity ONLY — it is NOT an asymmetric wire signature (Ed25519/JWS/mTLS/WebAuthn).**
- **Direct Owner No-Proof Path & Emergency Non-Expansion:** Confirmed the documented direct `owner + device` no-proof path requires actual enrolled authenticated owner+device on a trusted surface; confirmed `issue_direct_emergency()` wires `canonical_direct_emergency_operation` strictly for optional direct `owner + device` confirmation while preserving `allow_private_verifier_with_confirmation=False` (zero expanded emergency authority) and not consuming proof on denied unregistered-only targets.
- **400 New Independent Alternated Race Rounds (`tests/r4_review/test_r4_independent_verification.py`):** All 4 new 100-round barrier-synchronised races alternate thread start order (`i % 2`) and assert genuinely eligible competing operations with both outcomes exercised (`> 0`) without forcing exact scheduler ratios:
  1. `complete_run` vs `issue_direct_emergency(action="stop")` — both orderings observed, clean lineage, zero leaked allocations.
  2. `complete_run` vs `evaluate_safety_interlock` — both orderings observed, clean lineage, zero leaked allocations.
  3. `coding_agent` `complete_run` vs `revoke_principal("agent-coder-01")` — both orderings observed, zero leaked allocations.
  4. `reconcile_uncertain_claim(confirmed_not_started=True, owner_confirmation=...)` vs `reconcile_persistence()` — blocked rounds retain capacity & unconsumed proof; released rounds consume proof once and deny replay.

---

## 5. Residual Risks & Explicitly Unproved Production Boundaries

Even after a surgical follow-on closes `REV-R4-01`..`REV-R4-05`, offline tests NEVER constitute live security clearance. Explicitly unproved boundaries deferred to downstream gates:
1. **Asymmetric Wire Cryptography & Real Device Trust (`RIALU-008`, `TIMIRE-SEC-001`):** Offline SHA-256 digests do not authenticate untrusted network/wire messages; Ed25519/JWS/mTLS + hardware FIDO2/WebAuthn attestation remain unproved.
2. **Cross-Process Atomicity & OS/Power-Loss Crash Durability (`TIMIRE-SEC-001`, `RIALU-007`, `RIALU-008`):** `threading.RLock` + JSON temp-file replacement proves single-process multi-threaded atomicity only; cross-process SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL`, distributed UUIDv7 receipts, and power-loss crash recovery remain unproved.
3. **Live Overlay Revocation Routing & Legacy Control Retirement (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`):** Live Féith direct emergency transport, partitioned revocation propagation vs 30s non-SLA target, retirement of inherited hosted machine-authority routes, and `RIALU-SEC-001` hosted/MCP hardening remain held.
4. **Real Hardware Safety Interlock Thresholds (`RIALU-008` / Owner Decision):** Synthetic dimensionless metrics only; no real thermal or power thresholds are selected or proved.

---

## 6. Owner Acceptance & Bounded Revision Recommendation

- **Independent Acceptance Recommendation:** **DO NOT unconditionally accept `RIALU-000-R4` (`0011885f`).** Verdict is **`REVISION_REQUIRED`** (0 Critical, 0 High, 3 Medium, 2 Low open findings).
- **Recommended Surgical Corrective Successor (`RIALU-000-R5` / `RIALU-000-R4.1`):**
  1. **`REV-R4-01` (Medium):** Persist `executed_by` (the exact executing `principal_id`) in `store.mark_grant_executed()`, enforce `worker_principal.principal_id == exec_rec["executed_by"]` in `complete_run()`, and verify `c_by == exec_rec["executed_by"]` in `verify_start_lineage()` so peer `coding_agent`s cannot complete/cancel another agent's run (nor bypass its revocation).
  2. **`REV-R4-02` (Medium):** Use a monotonic event timestamp (`max(now, last_observed_ts, exec_ts)`) when recording restrictive emergency stops in `issue_direct_emergency(action="stop")` and `worker_reconnect()` so legitimate emergency stops under host clock rollback never corrupt `verify_start_lineage()`.
  3. **`REV-R4-03` (Medium):** Harden `DurablePolicyStore.verify_start_lineage()` to require `c_rcpt.reason_code == "RUN_COMPLETED"` and matching completion disposition for `authenticated_completion`, inspect full receipt content (not just ID membership) for any `pending_audit_reconciliation` entry, and require `run_rec.get("terminal_ts")` to be present on every terminal run.
  4. **`REV-R4-04` (Low):** Enforce the 6 remaining Draft 2020-12 `const` ceilings (`max_auth_staleness_seconds == 60`, `revocation_propagation_target_seconds == 30`, `max_grant_ttl_seconds == 900`, `max_interact_ttl_seconds == 900`, `max_runtime_seconds == 259200`, `max_gpus == 2`) in `validate_policy_data()`.
  5. **`REV-R4-05` (Low):** Add `isinstance` pre-checks for `req.principal` in `evaluate()`, `assigned_projects` in `_precheck_request()` and `complete_run()`, `budget_approval` in `authorise_proposal()`, and `target_workers` elements in `issue_direct_emergency()` / `canonical_direct_emergency_operation()` so malformed Python inputs always return fail-closed results with audit receipts and zero unhandled exceptions.
- **Hold Posture:** Maintain strict hold on `TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, all privileged controls, production migration/deployment, and commercial release.
- **Allowed Writes & Rollback:** This review branch (`dev/v2.0-rialu-000-r4-review`) modifies ONLY `tests/r4_review/`, `reports/v2/RIALU-000-R4-REVIEW/`, and `briefs/RIALU-000-R4-REVIEW.md` status; all prior source, tests, docs, schemas, and reports are untouched.

Full per-finding severity/closure register, 20+7 equivalence audit, and `SEC-R1-01..18` traceability are in [finding-matrix.md](finding-matrix.md). Complete manifest is in [test-manifest.txt](test-manifest.txt). Structured machine-readable summary is in [summary.json](summary.json).
