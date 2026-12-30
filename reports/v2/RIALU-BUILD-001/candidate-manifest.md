# RIALU-BUILD-001 (G2) — Integration Candidate Manifest & Replay Recipe

**Date:** 2026-12-30
**Status:** **PROPOSED CANDIDATE ONLY — NOT AN ACCEPTED BASELINE** *(constructed on disposable local sub-worktree only; zero merges or cherry-picks applied to `dev/v2.0`, `main`, or `integration/rialu-build-001`)*
**Registration Base:** `8cef7d377efd64dab42ae4c81cd47b906179b163` (`origin/dev/v2.0-build-prep`, parent `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` = `origin/dev/v2.0`)

---

## 1. Pinned Source SHAs & Ancestry Verification

| Component | Source Ref | Exact Pinned Commit SHA | Merge-Base with `8cef7d3` | File Delta Count (from component base) |
| --- | --- | --- | --- | ---: |
| **Registration tip** | `origin/dev/v2.0-build-prep` | `8cef7d377efd64dab42ae4c81cd47b906179b163` | `8cef7d3` (self) | 2 files from `fd6522a` |
| **v2 Programme base** | `origin/dev/v2.0` | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | `fd6522a` (ancestor) | 9 files from `a796add` |
| **Authority reference model + R1 report** | `origin/dev/v2.0-rialu-000-r1` | `d92041e00f6f658996929af7c1c996aa236405de` *(tested impl: `22b95ca2b080fd448133fe0435c12c36bcf4ed2d`)* | `a796add` (`a796add -> 3439ae5 -> 41656eb -> 22b95ca -> d92041e`) | 22 files from `a796add` |
| **Accepted source/offline audit** | `origin/research/rialu-audit-001` | `ba00f94171f6549806a4ac2433bb144f4cadd0d6` | `fd6522a` | 9 files from `fd6522a` |
| **Decision authority addendum** | `origin/dev/v2.0-decision-authority` | `0d2d503caaf043963aa854a896feb7bddf64666d` | `fd6522a` | 2 files from `fd6522a` |
| **QA test-only candidate (separate)** | Commit in `origin/integration/c001-b-r1` (`ee255d4`) | `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` *(single commit only; excludes `39ef537` and `ee255d4`)* | `fd6522a` (via `39ef537`) | 3 test files (`39ef537..a191b2e`) |

**Excluded by Policy (Verified Absent in Candidate Tree):**
- Competing commercial authority harnesses (`tests/commercial/test_c001b_authority_boundaries.py` on `origin/commercial/c001-b`)
- Commercial-only programme docs/briefs/reports (`docs/commercial/*`, `briefs/RIALU-C001*..C005*`, `reports/commercial/*`, `39ef537`, `ee255d4`)
- Unapproved AUDIT-001 brief amendments (zero edits to `briefs/RIALU-001.md`..`RIALU-010.md`, `RIALU-COST-001.md`, `RIALU-PROD-001.md`, or `docs/rialu-prd-v2.md`)

---

## 2. Pairwise Path-Overlap & Conflict Verification

Programmatic comparison of all changed file sets relative to their respective bases confirmed:
- **`a796add..fd6522a` vs `a796add..d92041e`:** `0` overlapping paths.
- **`fd6522a..8cef7d3` vs `fd6522a..ba00f94` vs `fd6522a..0d2d503` vs `a796add..d92041e` vs `39ef537..a191b2e`:** `0` overlapping paths.
- Only expected linear evolution: `briefs/RIALU-AUDIT-001.md` created in `fd6522a` (`Status: ready`) and cleanly updated in `ba00f94` (`Status: done`).
- **Git merge/cherry-pick conflict count:** **`0`** across all 4 integration steps.

### 2.1 Candidate Stage Hashes (Deterministic Tree Hashes)

> Note: Git commit SHAs depend on merge commit timestamps/committer metadata, whereas **Git tree hashes (`HEAD^{tree}`) are bit-for-bit deterministic** across any replay of the exact recipe below.

| Stage | Description | Disposable Commit SHA (this run) | Deterministic Tree Hash (`HEAD^{tree}`) | Commercial Files |
| --- | --- | --- | --- | ---: |
| **Baseline** | Exact registration commit (`8cef7d3`) | `8cef7d377efd64dab42ae4c81cd47b906179b163` | `28184ac13169f57013656bfc55095eda8a7f4bc4` | `0` |
| **Stage A (Pre-QA)** | `8cef7d3` + merge `d92041e0` + merge `ba00f941` + merge `0d2d503c` | `2213f53b66cd48ee4740c967c14bfad5847bb655` | **`b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3`** | `0` |
| **Stage B (With QA Candidate)** | Stage A + `cherry-pick -x a191b2e9` | `020135acd027f66c4ff2731eb5ac6aea7333be2d` | **`be49e868c01d40bbd49a9b511d75b0fcb6d043da`** | `0` |

### 2.2 Candidate Delta Inventory (`8cef7d3..Stage B`, 36 files changed)

1. **From `d92041e0` (22 files — authority reference model & evidence, status history preserved):**
   - `briefs/RIALU-000.md` (`Status: done`, historical), `briefs/RIALU-000-R1.md` (`Status: done`, owner acceptance still `PENDING` per `docs/v2/owner-direction-2026-12-30.md`)
   - `docs/v2/adr-000-trust-architecture.md`, `docs/v2/architecture.md`, `docs/v2/authority-matrix.md`, `docs/v2/traceability.md`, `docs/v2/trust-boundaries.md`
   - `docs/v2/contracts/policy-schema-v2.json`, `docs/v2/contracts/policy-v2.json`
   - `reports/v2/RIALU-000/report.md`, `reports/v2/RIALU-000-R1/report.md`, `reports/v2/RIALU-000-R1/summary.json`
   - `tools/v2_policy/__init__.py`, `evaluator.py`, `models.py`, `store.py`
   - `tests/v2/test_g1_dispatch_and_claims.py`, `test_g2_audit_continuity.py`, `test_g3_concurrency.py`, `test_g4_emergency_recovery.py`, `test_g5_revised_defaults.py`, `test_policy_contract.py`
2. **From `ba00f941` (9 files — accepted source/offline audit):**
   - `briefs/RIALU-AUDIT-001.md` (`Status: done`)
   - `reports/v2/RIALU-AUDIT-001/{report.md, baseline-test-report.md, branch-reconciliation.md, faire-timire-reconciliation.md, file-capability-inventory.json, remediation-and-amendments.md, traceability-matrix.json, traceability-matrix.md}`
3. **From `0d2d503c` (2 files — decision authority addendum):**
   - `briefs/RIALU-DEC-001.md`, `docs/decision-authority-funding-fixture.json`
4. **From `a191b2e9` (3 files — separate QA test-only candidate):**
   - `tests/test_cc_wrapper.py` (deleted), `tests/test_export.py` (modified), `tests/test_usage.py` (modified)

---

## 3. Overlapping Documentation Reconciliation (No Silent Resolution)

No files collided on Git paths, but five semantic document overlaps exist across the merged tree. Each is preserved intact and documented explicitly rather than silently edited:

| Overlapping Documents | Nature of Overlap | Non-Silent Reconciliation Rule |
| --- | --- | --- |
| `docs/v2-capability-audit-2026-12-24.md` vs `reports/v2/RIALU-AUDIT-001/report.md` | Partial preliminary audit (24 tables cited) vs owner-accepted full source audit (23 active tables, 234 files). | Preserve preliminary audit as historical record; `reports/v2/RIALU-AUDIT-001/` supersedes it as source/offline inventory per `docs/v2/owner-direction-2026-12-30.md`. |
| `briefs/RIALU-000-R1.md` (`Status: done`) & `reports/v2/RIALU-000-R1/report.md` (`PASS_ENGINEERING`) vs `docs/v2/owner-direction-2026-12-30.md` & G1 review | R1 reports `PASS_ENGINEERING` on the offline model, while owner acceptance remains `PENDING` and independent G1 review found material model defects (`F-01`–`F-05`). | Preserve R1 files intact; authoritative governance status is `owner-direction-2026-12-30.md` + `reports/v2/RIALU-BUILD-001/g1-security-review.md` (`REVISION_RECOMMENDED` / bounded corrective `RIALU-000-R2`). |
| `docs/rialu-prd-v2.md` P05 vs `briefs/RIALU-DEC-001.md` | `RIALU-DEC-001` is an owner-approved requirement addendum specifying typed revisioned decisions, as-of resolution, and supersession under the single private authority. | Preserve both; `RIALU-DEC-001` extends P05 without creating a second authority (mapped across `RIALU-001`/`004`/`006`/`007` in G3 handoff). |
| `CLAUDE.md` (line 130 test count `408`, 6 pre-existing failures, `test_cc_wrapper.py`) vs Stage B candidate (`477` passing unfiltered) | `CLAUDE.md` documents the pre-QA baseline test count and known failures. | Do not edit `CLAUDE.md` until owner approves the integration base and QA candidate; update `CLAUDE.md` only in the approved integration/follow-on commit. |
| `reports/v2/RIALU-AUDIT-001/remediation-and-amendments.md` vs `briefs/RIALU-001.md`..`010.md` | Proposed amendments exist in the audit report, while unstarted briefs remain unmodified. | Do not edit unstarted briefs until owner approves specific amendment dispositions (`amendment-and-ownership-matrix.md`). |

---

## 4. Exact Replay Recipe (Disposable Worktree)

To reconstruct the exact Stage A and Stage B trees deterministically on any machine with `origin` fetched:

```bash
# 1. Create a disposable detached worktree from the exact registration commit
git worktree add --detach /tmp/rialu-candidate-replay 8cef7d377efd64dab42ae4c81cd47b906179b163
cd /tmp/rialu-candidate-replay

# 2. Construct Stage A (pinned internal v2 ancestry, zero conflicts)
git merge --no-ff --no-edit -m "candidate: merge RIALU-000-R1 (d92041e0)" d92041e00f6f658996929af7c1c996aa236405de
git merge --no-ff --no-edit -m "candidate: merge accepted RIALU-AUDIT-001 (ba00f941)" ba00f94171f6549806a4ac2433bb144f4cadd0d6
git merge --no-ff --no-edit -m "candidate: merge RIALU-DEC-001 addendum (0d2d503c)" 0d2d503caaf043963aa854a896feb7bddf64666d

# Verify deterministic Stage A tree hash:
# Expected: b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3
git rev-parse HEAD^{tree}

# 3. Separately apply QA test-only candidate (optional; ONLY after owner approval)
git cherry-pick -x a191b2e9c2b90b0727ee6fafb17cd6569492d17e

# Verify deterministic Stage B tree hash:
# Expected: be49e868c01d40bbd49a9b511d75b0fcb6d043da
git rev-parse HEAD^{tree}

# 4. Run full unfiltered test suite in an isolated disposable virtualenv
TZ=UTC RIALU_TEST=1 /path/to/disposable-venv/bin/python -m pytest tests/ -v
```

### Rollback Plan
- Disposable candidate worktrees live strictly outside tracked branches: remove with `git worktree remove --force /tmp/rialu-candidate-replay`.
- Zero commits were pushed or merged onto `main`, `dev/v2.0`, `dev/v2.0-build-prep`, or any sibling branch.
- If the owner later approves creating an integration branch from Stage A or Stage B and subsequently wishes to roll back, resetting to `8cef7d377efd64dab42ae4c81cd47b906179b163` (or `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`) restores the exact pre-integration state with zero runtime or database side effects.

---

## 5. Baseline vs Candidate Qualification Evidence

### 5.1 Tool & Dependency Versions (Isolated Disposable Virtualenv)
- **Python:** `3.12.3`
- **pytest:** `9.2.0` (`pytest-asyncio==1.5.0`, `pytest-cov==7.1.0`, `anyio==4.17.0`)
- **Core deps:** `fastapi==0.170.5`, `starlette==1.11.2`, `httpx==0.29.0`, `pydantic==2.14.4`, `foxxe-mcp==0.6.2`, `mcp==1.30.0`, `PyJWT==2.15.1`, `cryptography==51.0.1`, `jsonschema==4.26.0`, `APScheduler==3.11.4`, `websockets==17.4`, `psutil==7.2.2`

### 5.2 Baseline vs Stage A vs Stage B Test Counts

| Target | Tree Hash | Unfiltered `pytest tests/` | Filtered `--ignore=tests/test_cc_wrapper.py` | Skips | Warnings | Delta vs Baseline |
| --- | --- | --- | --- | ---: | ---: | --- |
| **Registration baseline (`8cef7d3`)** | `28184ac1...` | **1 collection error** (`tests/test_cc_wrapper.py`, exit 2) | **402 passed, 6 failed** (`408` collected, exit 1) | 0 | 12 | Baseline |
| **000-R1 tested (`22b95ca`)** | `89518bc7...` | **1 collection error** (`tests/test_cc_wrapper.py`, exit 2) | **466 passed, 6 failed** (`472` collected, exit 1; `tests/v2/`: 64/64 pass) | 0 | 12 | `+64` v2 tests |
| **Candidate Stage A (pre-QA)** | `b72d13fc...` | **1 collection error** (`tests/test_cc_wrapper.py`, exit 2) | **466 passed, 6 failed** (`472` collected, exit 1) | 0 | 12 | `+64` v2 tests, `0` regressions |
| **Candidate Stage B (with `a191b2e9`)** | `be49e868...` | **477 passed, 0 failed, 0 errors** (`477` collected, exit 0) | N/A (not needed; unfiltered green) | 0 | 12 | `+64` v2 + `6` fixed + `5` new boundary tests (`test_cc_wrapper.py` retired) |

### 5.3 Per-File Test Breakdown on Stage B (`477` tests across `41` files)

Complete test-ID listing (all 477 test IDs with pass status) is recorded in [candidate-test-ids.txt](candidate-test-ids.txt).

| File | Passed | File | Passed | File | Passed |
| --- | ---: | --- | ---: | --- | ---: |
| `tests/test_agent.py` | 21 | `tests/test_github.py` | 9 | `tests/test_sentinel.py` | 3 |
| `tests/test_auth.py` | 7 | `tests/test_lifecycle.py` | 27 | `tests/test_spend.py` | 8 |
| `tests/test_briefs.py` | 43 | `tests/test_machines.py` | 3 | `tests/test_status_sync.py` | 12 |
| `tests/test_budget.py` | 11 | `tests/test_mcp_oauth.py` | 4 | `tests/test_teas_telemetry.py` | 23 |
| `tests/test_cf_access.py` | 10 | `tests/test_mcp_projects_crud.py` | 6 | `tests/test_usage.py` | 10 |
| `tests/test_commits.py` | 19 | `tests/test_mcp_status.py` | 3 | `tests/test_worklog_loc.py` | 4 |
| `tests/test_commit_worklog.py` | 15 | `tests/test_mcp_update_project.py` | 4 | `tests/test_worklog.py` | 6 |
| `tests/test_constellations.py` | 9 | `tests/test_milestone_review.py` | 7 | `tests/v2/test_g1_dispatch_and_claims.py` | 6 |
| `tests/test_db.py` | 7 | `tests/test_mnemos_proxy.py` | 4 | `tests/v2/test_g2_audit_continuity.py` | 6 |
| `tests/test_decisions.py` | 14 | `tests/test_mnemos.py` | 9 | `tests/v2/test_g3_concurrency.py` | 4 |
| `tests/test_deployments.py` | 7 | `tests/test_origin_guard.py` | 15 | `tests/v2/test_g4_emergency_recovery.py` | 4 |
| `tests/test_divergence.py` | 36 | `tests/test_project_dashboard.py` | 5 | `tests/v2/test_g5_revised_defaults.py` | 6 |
| `tests/test_export.py` | 11 | `tests/test_projects.py` | 27 | `tests/v2/test_policy_contract.py` | 38 |
| `tests/test_faire_hub.py` | 9 | `tests/test_pty_terminal.py` | 5 | **TOTAL** | **477** |

### 5.4 Warnings Observed (Non-Blocking, Tracked)
1. `foxxe_mcp/oauth/provider.py:320` & `pydantic_settings`: `AuthSettings.validate_token_resource` unset (`DeprecationWarning`) — tracked under **`REM-05` (`RIALU-SEC-001`)**.
2. `agent/rialu-agent.py:744`: `os.fork()` in multi-threaded test process (`DeprecationWarning`) — tracked under **`RIALU-005`/`RIALU-008`** PTY/adapter modernisation.
3. `fastapi/testclient.py` (`StarletteDeprecationWarning`) and `pytest_asyncio` (`asyncio_default_fixture_loop_scope` unset).
