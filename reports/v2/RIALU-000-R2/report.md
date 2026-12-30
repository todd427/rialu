# RIALU-000-R2 — Offline Authority Model Security Remediation Report

**Brief:** [briefs/RIALU-000-R2.md](../../../briefs/RIALU-000-R2.md) — Close offline authority model security findings
**Date:** 2026-12-30
**Author:** Poppy (CPU-only, isolated worktree on branch `dev/v2.0-rialu-000-r2`)
**Wave 3 Registration:** `origin/dev/v2.0-wave3-spec` @ `6b90a6da586dcccba97e6679f72d5498c536bfd4`
**Pinned Shared Baseline:** `origin/integration/rialu-v2-baseline-w3` @ `2135f11ca6516f7495f2c680c7817af7a6a90e5d` (Stage B tree `be49e868c01d40bbd49a9b511d75b0fcb6d043da`, 477/477 unfiltered baseline)
**Pinned R1 Evidence Preserved:** Impl `22b95ca2b080fd448133fe0435c12c36bcf4ed2d`, Report `d92041e00f6f658996929af7c1c996aa236405de`, BUILD-001 G1 Review `4ba9e1a676139e2b25e61bccacc4801244c3c027`
**G0 Frozen Red-Test Commit (unchanged R1):** `bdd9d12b422b3915ae98beda94c7ef2430561ec3` (`22 failed, 0 passed`)
**Pinned R2 Implementation Commit:** `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` (`tree c23d558637c3571a3d9d8bffd0e0546444348c5a`, qualified on clean tree)
**Author Self-Check Status (G0–G4):** `PASS_AUTHOR_ENGINEERING` *(offline model only — NOT independent review and NOT owner acceptance)*
**Independent Security Review Status:** **`PENDING`** *(must be executed by an independent reviewer distinct from the R2 author on pinned SHA `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` in a fresh session; no self-certification)*
**Owner Acceptance Status:** **`PENDING`** *(all downstream releases — `TIMIRE-SEC-001` G1, `GATE-008-PARITY-0`, `RIALU-SEC-001`, and live controls — remain HELD)*

> **Offline Model & Non-Claims Notice:** This remediation closes `SEC-R1-01` through `SEC-R1-18` strictly within the **offline reference policy model** (`tools/v2_policy/`, `docs/v2/contracts/policy-v2.json`, `policy-schema-v2.json`, `docs/v2/`, `tests/v2/`). No production runtime code, database schemas, hosted routes, agents, pollers, or deployment configurations were modified. Live asymmetric cryptography, cross-process SQLite WAL locking, distributed UUIDv7 receipt IDs, OS/power-loss crash durability, live Féith overlay routing, and real hardware thermal thresholds remain deferred to `RIALU-008`, `RIALU-SEC-001`, and `TIMIRE-SEC-001`.

---

## 1. Gate-by-Gate Summary

| Gate | Author Status | Evidence & Companion Artifact |
| --- | --- | --- |
| **G-base — Canonical Shared Baseline** | `PASS` | Reconstructed Stage A (`b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3`) and Stage B (`be49e868c01d40bbd49a9b511d75b0fcb6d043da`) from `8cef7d37`, merged `6b90a6da` (`0` runtime diffs, `0` commercial files), verified `477/477` unfiltered tests, published `reports/v2/WAVE3-BASELINE/receipt.md`, and pushed `integration/rialu-v2-baseline-w3` @ `2135f11ca6516f7495f2c680c7817af7a6a90e5d`. |
| **G0 — Pin & Freeze Red Evidence** | `PASS` | Verified baseline receipt and pinned R1/BUILD-001 SHAs on isolated branch `dev/v2.0-rialu-000-r2`. Authored and committed `tests/v2/test_rialu_000_r2_security_findings.py` (22 tests covering all 17 source findings and every subfinding in `SEC-R1-01`..`SEC-R1-17d`) plus `g0-red-baseline.md` and frozen `finding-matrix.md` at `bdd9d12b422b3915ae98beda94c7ef2430561ec3` prior to any corrective code. Observed **`22 failed, 0 passed`** empirically on unchanged R1 (`0` inspection-only gaps, `0` fake passes). |
| **G1 — Authority & Scope Correctness (`01–05, 10, 13, 15, 17`)** | `PASS` | Hardened `evaluate_safety_interlock` (authenticated bound worker principal even while disconnected, finite telemetry/timestamp/dwell, revoked approver/device checks); enforced `self_only_local_containment` for `worker` (blocked worker from reconciling persistence, locking down fleet, stopping peers, or freezing publication); added `OwnerConfirmation` proof for `private_verifier` consequential actions; enforced `approval_epoch` on ALL grants including `resume` and invalidated `resume`/`export`/`stop` on emergency; added `publication_epoch` invalidation on freeze and freeze+extract enforcement on `publication_reviewer.export`; denied `non_authority_signals` on `export` and all non-`hosted_public` surfaces; eliminated empty-string binding skips and direct `evaluate()` lockdown/scope/rollback bypasses; made multi-worker `issue_direct_emergency` atomic with explicit empty/unregistered target handling and `executor_role` binding (`worker` vs `coding_agent`). |
| **G2 — Resource & Lifecycle Integrity (`06–08, 12, 14–15`)** | `PASS` | Enforced unique collision-free `run_id` / `attempt_id` across active/finished runs and workers (with optional `bound_run_id`); added atomic `reclaim_expired_claims()` for strictly-unstarted expired claims while protecting `launch_uncertain` claims until explicit `reconcile_uncertain_claim()`; failed closed on `last_auth_sync_ts <= 0.0` and stale `worker.last_revocation_epoch`; made `BudgetApproval` immutable (rejecting overwrite) with cumulative spend accounting across grants and positive-spend gating across ALL actions; advanced `last_observed_ts` watermark across all authoritative methods and persisted `worker_disconnect`, `refresh_auth_state`, and `propagate_revocation` durably across file-backed restarts. |
| **G3 — Audit, Degraded Persistence & Contract Completeness (`09, 11, 14, 16–18`)** | `PASS` | Moved `pending_audit_reconciliation` buffering atomically inside `store.transaction()` while `_lock` is held (eliminating `SEC-R1-11` race and `worker_reconnect` dead code); eliminated early returns inside `allow_local_on_failure=True` transactions so failed commits NEVER return `durable_ack=True` (for allow or deny); added `revoke_principal()`, `approve_safety_interlock()` lockdown/overwrite/deterministic-project guards, monotonic `_unpersisted_receipt_seq` (no same-second collision), and monotonic terminal `record_run_event()` ordering; completed `validate_policy_data()`, enforced all 4 surface trust flags and `required_grant_bindings`, and bumped contract `2.1.0 -> 2.2.0` (`RIALU-000-R2`) with synchronized schema, matrix, ADR-008, architecture, trust boundaries, and traceability docs. |
| **G4 — Qualification & Adversarial Suite (`SEC-R1-18`)** | `PASS` *(author self-check; independent review `PENDING`)* | All `22/22` frozen G0 red tests now pass (`GREEN`). All `64/64` baseline policy tests pass (with 5 explicitly justified R2 contract updates documented in §3). Added `tests/v2/test_rialu_000_r2_adversarial.py` (`10/10` pass): exhaustive 416-cell (8×13×4) role/action/surface matrix, `OwnerConfirmation` positive/negative cases, uncertain-launch protection, cumulative multi-grant budget accounting, malformed policy/real `OSError` file-write fault tests, and 600 barrier-synchronised bounded race rounds (100 each for last-GPU competing grants, recovery replay, publish replay, publish-vs-freeze, degraded emergency-vs-reconcile, and atomic lockdown-vs-launch; zero sleeps). Full unfiltered suite: **`509 passed, 0 failed, 0 skipped, 0 errors`**. |
| **G5 — Report & Stop** | `PASS` *(stopped pending independent review)* | Wrote `reports/v2/RIALU-000-R2/{report.md,summary.json,finding-matrix.md,test-manifest.txt}` + `g0-red-baseline.md`. Marked `briefs/RIALU-000-R2.md` `in-progress` and `independent_review_status: PENDING`. Ready for independent fresh-session review on pinned SHA `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`. |

---

## 2. Qualification Verification Results (Pinned SHA `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e`)

Executed in isolated disposable virtualenv (`Python 3.12.3`, `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `jsonschema 4.26.0`, `RIALU_TEST=1`, CPU-only, clean tree):

| Check | Command | Baseline (`2135f11c`) | G0 Red (`bdd9d12b`) | R2 Pinned (`9ed6f417`) | Result |
| --- | --- | --- | --- | --- | --- |
| **Frozen Finding Suite** | `RIALU_TEST=1 pytest tests/v2/test_rialu_000_r2_security_findings.py -v` | N/A | **`22 failed, 0 passed`** | **`22 passed, 0 failed`** | **RED -> GREEN** |
| **Adversarial & Contention Suite** | `RIALU_TEST=1 pytest tests/v2/test_rialu_000_r2_adversarial.py -v` | N/A | N/A | **`10 passed, 0 failed`** (`416` matrix cells, `600` race rounds) | **PASS** |
| **Full v2 Policy Suite** | `RIALU_TEST=1 pytest tests/v2/ -v` | `64 passed` | `64 passed, 22 failed` | **`96 passed, 0 failed, 0 skipped`** | **PASS (+32)** |
| **Full Unfiltered Repo Suite** | `RIALU_TEST=1 pytest tests/ -q` | `477 passed, 0 failed` | `477 passed, 22 failed` | **`509 passed, 0 failed, 0 skipped, 0 errors`** (`12` known pre-existing warnings, `18.30s`) | **PASS (+32, 0 regressions)** |
| **JSON Schema Draft 2020-12** | `Draft202012Validator.check_schema(s)` + `.validate(p)` | `2.1.0` valid | `2.1.0` valid | **`2.2.0` (`RIALU-000-R2`) valid** | **PASS** |
| **Stdlib-Only Model Import** | `/usr/bin/python3 -c "from tools.v2_policy import PolicyEvaluator; PolicyEvaluator()"` | `2.1.0` | `2.1.0` | **`2.2.0 RIALU-000-R2`** | **PASS** |

Complete 96-test v2 manifest is recorded in [test-manifest.txt](test-manifest.txt). Complete finding-by-finding before/after traceability is recorded in [finding-matrix.md](finding-matrix.md).

---

## 3. Justified Expectation Updates to Retained 64 Baseline Policy Tests

All 64 baseline tests in the six existing `tests/v2/*.py` files were retained (`0` tests deleted, `0` weakened). Exactly 5 tests required explicit, security-tightening R2 expectation updates:

1. `tests/v2/test_policy_contract.py::test_policy_contract_matches_json_schema_and_completeness` — updated asserted contract version from `2.1.0` / `RIALU-000-R1` to `2.2.0` / `RIALU-000-R2` (matching explicit compatibility bump per `SEC-R1-16`).
2. `tests/v2/test_policy_contract.py::test_publication_controls_and_independent_freeze_check` — updated per `SEC-R1-05` to assert that a pre-freeze `publish` grant is **denied** (`GRANT_INVALIDATED`) after `freeze -> unfreeze`, followed by minting a fresh post-unfreeze extract grant for the positive path.
3. `tests/v2/test_policy_contract.py::test_every_matrix_role_exercised_allowed_and_denied` — updated `coding_agent` execute test per `SEC-R1-15` to set `executor_role="coding_agent"` on the proposal, assert `worker` cannot execute a `coding_agent` grant (`GRANT_EXECUTOR_ROLE_MISMATCH`), and verify the positive `coding_agent` execution path.
4. `tests/v2/test_g1_dispatch_and_claims.py::test_g1_revoked_approval_between_stages_and_expiry_and_claim_mismatch` — updated per `SEC-R1-08` to assert BOTH fail-closed `WORKER_REVOCATION_EPOCH_STALE` prior to revocation propagation AND `GRANT_DEVICE_REVOKED` after `propagate_revocation("worker-alpha")`.
5. `tests/v2/test_g4_emergency_recovery.py::test_g4_privileged_action_types_scope_freshness_and_replay_rechecked` — updated per `SEC-R1-05` to assert that minting a `publication_reviewer.export` grant without `immutable_extract_digest` is denied (`UNAPPROVED_PUBLICATION`), and supplied a matching extract digest on the positive path.
*(Also extended `tests/v2/test_g5_revised_defaults.py::test_g5_policy_compatibility_rejects_incompatible_and_v2_0_data` to verify BOTH `2.0.0` and `2.1.0` are explicitly rejected.)*

---

## 4. Exclusive Write-Path Verification & Preserved Evidence

All modified/created files on `dev/v2.0-rialu-000-r2` relative to `2135f11ca6516f7495f2c680c7817af7a6a90e5d` lie strictly within the exclusive write paths in `briefs/RIALU-000-R2.md`:
- `tools/v2_policy/{__init__,models,store,evaluator}.py`
- `docs/v2/contracts/{policy-v2,policy-schema-v2}.json`
- `docs/v2/{adr-000-trust-architecture,architecture,authority-matrix,traceability,trust-boundaries}.md`
- `tests/v2/{test_policy_contract,test_g1_dispatch_and_claims,test_g4_emergency_recovery,test_g5_revised_defaults}.py`
- `tests/v2/{test_rialu_000_r2_security_findings,test_rialu_000_r2_adversarial}.py`
- `reports/v2/RIALU-000-R2/{g0-red-baseline.md,finding-matrix.md,report.md,summary.json,test-manifest.txt}`
- `briefs/RIALU-000-R2.md` (`Status: ready -> in-progress`)

**Verified untouched:** `reports/v2/RIALU-000/`, `reports/v2/RIALU-000-R1/`, `reports/v2/RIALU-BUILD-001/`, `tests/v2/test_rialu_001_*` (none), `db.py`, `routers/`, `static/`, `agent/`, `poller.py`, `main.py`, `mcp_server.py`, `fly.toml`, and all other briefs.

---

## 5. Remaining Risk & Explicitly Deferred Production Gates

Zero Critical, High, Medium, or Low offline-model findings remain unresolved in `tools/v2_policy/` (`0` blocking model issues). The following production-only controls remain explicitly outside the offline model and are tracked under named downstream gates:

1. **Asymmetric Wire Signatures & Hardware Device Keys (`RIALU-008`, `TIMIRE-SEC-001`):** Replace `OwnerConfirmation` dataclass + canonical SHA-256 `binding_digest` with standard asymmetric cryptography (Ed25519 / JWS / mTLS + WebAuthn/FIDO2; zero custom crypto).
2. **Cross-Process & Distributed Atomicity (`TIMIRE-SEC-001`, `RIALU-008`):** Replace in-process `threading.RLock` with cross-process SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL` + partial unique active-machine index and multi-host uncertain-launch reconciliation.
3. **Distributed Unique Receipt IDs & Crash Durability (`RIALU-007`, `RIALU-008`, `RIALU-SEC-001` — `SEC-R1-17c` production follow-on):** Model-level uniqueness is proved via monotonic `_unpersisted_receipt_seq`; globally unique distributed UUIDv7/hash-chained receipts and OS/power-loss crash-durable WAL journals require `RIALU-007`/`RIALU-008`/`RIALU-SEC-001`.
4. **Live Overlay, Revocation Transport & Legacy Hosted Route Cutover (`RIALU-008`, `RIALU-SEC-001`, `RIALU-009`):** Live Féith direct emergency transport, signed monotonic revocation propagation, legacy hosted machine-authority route removal, and `RIALU-SEC-001` core hosted/MCP hardening.
5. **Hardware Safety Interlock Thresholds (`RIALU-008` / Owner Decision):** No real thermal or power thresholds are selected in R2.

---

## 6. Independent Review Instructions & Rollback

### For the Independent Reviewer (Fresh Session, Distinct from R2 Author)
1. Check out frozen G0 red commit `bdd9d12b422b3915ae98beda94c7ef2430561ec3` in a disposable worktree and run `RIALU_TEST=1 pytest tests/v2/test_rialu_000_r2_security_findings.py -v` -> confirm **`22 failed, 0 passed`** on unchanged R1.
2. Check out pinned R2 implementation commit `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` (or branch tip) and rerun `RIALU_TEST=1 pytest tests/ -v`, Draft 2020-12 schema validation, stdlib-only import, and adversarial line-by-line inspection across `SEC-R1-01`..`SEC-R1-18`.
3. Record independent review verdict separately prior to owner acceptance. Do **not** release `TIMIRE-SEC-001` G1, early `GATE-008-PARITY-0`, `RIALU-SEC-001`, or live controls until independent review PASS and explicit owner acceptance of R2.

### Rollback
- Revert `dev/v2.0-rialu-000-r2` to shared baseline: `git reset --hard 2135f11ca6516f7495f2c680c7817af7a6a90e5d` (or delete branch `dev/v2.0-rialu-000-r2` and its isolated worktree).
- Production impact: **None** (`0` production files, migrations, services, or live configs touched).
