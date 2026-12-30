# RIALU-W5-INTEGRATION-001 — Candidate Manifest & Delta Audit

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-W5-INTEGRATION-001.md](../../../briefs/RIALU-W5-INTEGRATION-001.md) (`Status: done`)  
**Execution Branch:** `integration/rialu-w5-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w5-integration-001`  
**Host & Runtime:** Poppy (`Linux poppy 7.0.0-42-generic x86_64`, CPU-only, 24 cores, 58 GiB available RAM, 2.4 TB free disk on `/home/Projects` and `/tmp`), `git 2.43.0`, `Python 3.12.3`, `SQLite 3.45.1`, isolated offline virtualenv `/tmp/rialu-w5-integration-001-venv` (`pytest 9.2.0`, `pytest-asyncio 1.5.0`, `fastapi 0.170.6`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`, `mcp 1.30.0`, `jsonschema 4.26.0`), `TZ=UTC`, `RIALU_TEST=1`.

---

## 1. Pinned Inputs, Verified Ancestry & G0 Reproductions

| Role | Branch / Ref | Exact Commit SHA | Tree Hash | Ancestry & G0 Verification |
| --- | --- | --- | --- | --- |
| **Canonical Wave 3 Baseline (`G-base`)** | `origin/integration/rialu-v2-baseline-w3` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | `d9c1de3205decb7d0244972757b660c77a40bb3d` | Verified ancestor of W5 registration parent and all inputs |
| **Wave 5 Registration Parent** | `origin/dev/v2.0-wave5-spec` | `f8acd895c0da822ad6a988973b0da646fcd76c30` | `6d9239e3080a9777d0790cf2c0697d4f88c1e35e` | Exact parent (`56baa8e5^`) of Wave 6 registration; ancestor of W4 tip and `001-R2` tip |
| **Wave 6 Registration (Branch Root)** | `origin/dev/v2.0-wave6-spec` | `56baa8e5a34fee028e38848f97ce53c6d833bf19` | `8d2da79b85fa9773e3f09691abf45d05a8226ee9` | `+4` registration files above `f8acd895` (`RIALU-000-R3-REVIEW.md`, `RIALU-W5-INTEGRATION-001.md`, `owner-disposition-wave5-2026-12-30.md`, `wave6-execution.md`) |
| **Accepted W4 Integration Report Tip** | `origin/integration/rialu-w4-integration-001` | `2d67960513cacda168e3169502d886c5bb39aa02` | `8d150289e00b6e87a2d168a4201f13e01b7f2d34` | Independently reproduced on detached disposable worktree: **`582 passed, 0 failed, 12 warnings`** (`24.00s`) |
| **Accepted `RIALU-001-R2` Tested Implementation** | `origin/dev/v2.0-rialu-001-r2~1` | `0dcc0cdd759abfbd4ff7c871bec3afd40cdd67db` | `728f925e57721e1f7583069cb9ed3434e850f355` | Exact tree verified; independently reproduced on detached disposable worktree: **`526 passed, 0 failed, 12 warnings`** (`19.57s`) |
| **Accepted `RIALU-001-R2` Report Tip** | `origin/dev/v2.0-rialu-001-r2` | `0112d8873e994fc35b4bdc7933f1dda4d8ac0cd0` | `594bc874f25fa2e4116c989fc72b989521534f8e` | Verified report-only delta above `0dcc0cdd`: `M briefs/RIALU-001-R2.md`, `A reports/v2/RIALU-001-R2/report.md` |

**Explicitly Excluded Branches (Verified NOT in Ancestry):**
- `origin/dev/v2.0-rialu-000-r3` (`7ba809a964848c3a7efed189ff620bdffa896921` — authority remediation R3 `2.3.0`, NOT merged)
- `dev/v2.0-rialu-000-r3-review` (parallel Iris review track, NOT merged)

**Sibling Worktrees Protected (Verified Clean Before & After):**
- `/home/Projects/rialu` (`main` `8ca353f`)
- `/home/Projects/rialu-wt-000-r2` (`dev/v2.0-rialu-000-r2` `0c86a92`)
- `/home/Projects/rialu-wt-000-r3` (`dev/v2.0-rialu-000-r3` `7ba809a`)
- `/home/Projects/rialu-wt-baseline-w3` (`integration/rialu-v2-baseline-w3` `2135f11`)
- `/home/Projects/rialu-wt-build-001` (`integration/rialu-build-001` `4ba9e1a`)
- `/home/Projects/rialu-wt-w3-integration-001` (`integration/rialu-w3-integration-001` `9a29cfd`)

---

## 2. G1 Clean Pinned Merge Chain & Tested Candidate Commit

Shared merge-bases of W4 tip (`2d679605`) and `001-R2` tip (`0112d887`) are `{f8acd895c0da822ad6a988973b0da646fcd76c30, ee6bb4517a64d441fdbfd00ccb4bc54e22395267}`, leaving **0 overlapping modified paths** and **0 merge conflicts**.

| Step | Operation | Resulting Commit SHA | Tree Hash | Parents | Conflicts |
| --- | --- | --- | --- | --- | ---: |
| **0 (Root)** | Branch `integration/rialu-w5-integration-001` from exact Wave 6 registration | `56baa8e5a34fee028e38848f97ce53c6d833bf19` | `8d2da79b85fa9773e3f09691abf45d05a8226ee9` | `f8acd895c0da822ad6a988973b0da646fcd76c30` | — |
| **1** | `git merge --no-ff 2d67960513cacda168e3169502d886c5bb39aa02` (Accepted W4 tip) | `93c16b7ee40432ebcbd03b76e8be90b7a3dc9177` | `d9fa364614f75410b7874653d6fb19d4a84ef946` | `56baa8e5a34fee028e38848f97ce53c6d833bf19`, `2d67960513cacda168e3169502d886c5bb39aa02` | `0` |
| **2 (Clean Raw Merge)** | `git merge --no-ff 0112d8873e994fc35b4bdc7933f1dda4d8ac0cd0` (Accepted `001-R2` tip) | **`1227ae0cff8fba187d327c65915c2d33231def09`** | **`0a856d378d44d81d4e62a8496ca9b41a12665f8e`** | `93c16b7ee40432ebcbd03b76e8be90b7a3dc9177`, `0112d8873e994fc35b4bdc7933f1dda4d8ac0cd0` | **`0`** |
| **3 (Tested Candidate)** | Reconcile `test_w4_int_05` + add `tests/w5_integration/` checks & backfill probe | **`8b9fc59c4e8dfecc254e9e7e46a498cf1187beff`** | **`206978abfeb9779adbfe43b459611369b1b4532a`** | `1227ae0cff8fba187d327c65915c2d33231def09` | — |
| **4 (Report Tip)** | Publish `reports/v2/RIALU-W5-INTEGRATION-001/*` and mark `briefs/RIALU-W5-INTEGRATION-001.md` done | *(HEAD of `integration/rialu-w5-integration-001` — report-only delta above `8b9fc59c`)* | *(verified in final handoff)* | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | — |

---

## 3. Exact Net Path Deltas & Protected-Path Audit

### 3.1 Accepted `RIALU-001-R2` Net Delta (`93c16b7e..1227ae0c` — 6 files)
- `M` `briefs/RIALU-001-R2.md`
- `M` `docs/v2/data-model.md` (§3.4 temporal alias specification)
- `A` `reports/v2/RIALU-001-R2/report.md`
- `M` `slugs.py` (shared canonical UTC parser/normaliser, strict history validation, atomic savepoint rename)
- `A` `tests/v2/test_rialu_001_r2_temporal_aliases.py` (`+16` temporal alias tests)
- `M` `v2_records/ids.py` (unambiguous non-falling-back resolution, `resolve_alias_detail`, transactional conflict-checked `register_alias` / `close_alias`)

### 3.2 Strictly Allowed W5 Qualification Delta (`1227ae0c..8b9fc59c` — 4 files)
- `M` `tests/w4_integration/test_w4_provisional_non_privileged_candidate.py` — Narrowly reconciled ONLY `test_w4_int_05_remaining_holds_characterized_truthfully_without_silent_repair` block 1 from obsolete closed-alias fallback expectation to assert corrected `RIALU-001-R2` expired/future non-resolution, half-open `[from, to)` historical boundaries, and fail-closed `AliasAmbiguityError`, while preserving all unrelated assertions (contract `2.2.0`, R2 parity gap, red probe files). Pre-reconciliation file preserved intact in git history at `2d679605` and `1227ae0c`.
- `A` `tests/w5_integration/__init__.py`
- `A` `tests/w5_integration/test_w5_canonical_non_privileged_candidate.py` (`+4` synthetic qualification checks, counted separately from the `598` reconciled merged baseline)
- `A` `tests/w5_integration/known_defect_probes_red.py` (`1` non-auto-collected expected-RED probe recording `DEF-W5-BACKFILL-01`)

### 3.3 Report-Only Handoff Delta (`8b9fc59c..HEAD` — 5 files)
- `M` `briefs/RIALU-W5-INTEGRATION-001.md` (`Status: ready -> done`)
- `A` `reports/v2/RIALU-W5-INTEGRATION-001/manifest.md`
- `A` `reports/v2/RIALU-W5-INTEGRATION-001/readiness-matrix.md`
- `A` `reports/v2/RIALU-W5-INTEGRATION-001/report.md`
- `A` `reports/v2/RIALU-W5-INTEGRATION-001/test-manifest.txt`

### 3.4 Verified Zero Changes to Protected Paths
- **`1227ae0c..HEAD`:** Zero edits to ANY runtime source (`db.py`, `slugs.py`, `v2_records/*`, `tools/v2_policy/*`, `main.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `auth.py`, `cf_access.py`, `routers/*`, `agent/*`, `cli/*`, `static/*`), schema/checksums, policy contracts (`docs/v2/contracts/*`), historical tests (`tests/v2/*`, `tests/w3_integration/*`, `tests/r2_review/*`, `tests/cost_prep/*`, `tests/test_*.py`), historical reports (`reports/v2/RIALU-000*`, `RIALU-001*`, `RIALU-COST-001-PREP`, `RIALU-W3-INTEGRATION-001`, `RIALU-W4-INTEGRATION-001`), or sibling briefs.
- **`2135f11c..HEAD` (canonical W3 to candidate):** `git diff --stat 2135f11c..8b9fc59c -- main.py mcp_server.py ws_hub.py faire_hub.py poller.py auth.py cf_access.py routers/ agent/ static/ cli/` is **empty** (`0` files changed).
