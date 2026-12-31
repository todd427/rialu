# RIALU-W4-INTEGRATION-001 — Candidate Manifest & Delta Audit

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-W4-INTEGRATION-001.md](../../../briefs/RIALU-W4-INTEGRATION-001.md) (`Status: done`)  
**Execution Branch:** `integration/rialu-w4-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w4-integration-001`  
**Host & Runtime:** Tulip (CPU-only Linux x86_64, 24 cores, 52 GiB available RAM, 2.6 TB free disk), `git 2.43.0`, `Python 3.12.3`, `SQLite 3.45.1`, isolated disposable virtualenv (`pytest 9.2.0`, `pytest-asyncio 1.5.0`, `pytest-cov 7.1.0`, `fastapi 0.170.7`, `httpx 0.29.0`, `foxxe-mcp 0.6.2`, `jsonschema 4.26.0`), `TZ=UTC`, `RIALU_TEST=1`.

---

## 1. Pinned Inputs & Verified Ancestry

| Role | Branch / Ref | Exact Commit SHA | Tree Hash | Ancestry Check |
| --- | --- | --- | --- | --- |
| **Canonical Wave 3 Baseline (`G-base`)** | `origin/integration/rialu-v2-baseline-w3` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | `d9c1de3205decb7d0244972757b660c77a40bb3d` | Ancestor of all four Wave 4/5 inputs below |
| **Wave 5 Registration (Branch Root)** | `origin/dev/v2.0-wave5-spec` | `f8acd895c0da822ad6a988973b0da646fcd76c30` | `6d9239e3080a9777d0790cf2c0697d4f88c1e35e` | Descends from `2135f11c` (`+5` registration files) |
| **Pinned W3 Integration Tip** | `origin/integration/rialu-w3-integration-001` | `9a29cfd358cb76bdabdc1d81ab796727a850c249` | `cc2601a4cd509f27ae83f4255f4d2909aaa0afac` | Descends from `2135f11c` (`560/561`, 3 red probes, 11 cost reds) |
| **Pinned Accepted `RIALU-001-R1` Tip** | `origin/dev/v2.0-rialu-001-r1` | `ee6bb4517a64d441fdbfd00ccb4bc54e22395267` | `d48ef60573bfb4b99a1d29daaf15ecf950515f05` | Descends from `2135f11c` and tested impl `a87461615a9ce4d078f7f162d197737b4aecc02d` (`510/510`) |
| **Pinned Independent R2 Review Tip** | `origin/dev/v2.0-rialu-000-r2-review` | `f86d93ef727f4779fda0b37eb362bd29c6d4491b` | `c41b21c261fe0cdd2bc17468c9b24616b0326865` | Descends from `2135f11c` (`516/516`, separately `20` frozen reds; R2 unaccepted) |

**Explicitly Excluded In-Flight Sibling Branches:**
- `dev/v2.0-rialu-000-r3` (Poppy — authority remediation R3, NOT merged)
- `dev/v2.0-rialu-001-r2` (Iris — alias temporal integrity correction, NOT merged)

---

## 2. G1 Clean Pinned Merge Chain (`--no-ff`, Exact Order Per `docs/v2/wave5-execution.md`)

| Step | Operation | Resulting Commit SHA | Tree Hash | Parents | Conflicts |
| --- | --- | --- | --- | --- | ---: |
| **0 (Root)** | Branch `integration/rialu-w4-integration-001` from Wave 5 registration | `f8acd895c0da822ad6a988973b0da646fcd76c30` | `6d9239e3080a9777d0790cf2c0697d4f88c1e35e` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | — |
| **1** | `git merge --no-ff 9a29cfd358cb76bdabdc1d81ab796727a850c249` (W3 integration tip) | `fd998a34f5b7d6dc81fd98a0c40ea9cac00be556` | `04c73c8f70824d021baa73abb62e85d08ee9b122` | `f8acd895c0da822ad6a988973b0da646fcd76c30`, `9a29cfd358cb76bdabdc1d81ab796727a850c249` | `0` |
| **2** | `git merge --no-ff ee6bb4517a64d441fdbfd00ccb4bc54e22395267` (Accepted `001-R1` tip) | `b4fecddc8f3009f32869e91b313d185ab4493493` | `c3c073ed0df92ed745e52bab3571b77dc64ade5c` | `fd998a34f5b7d6dc81fd98a0c40ea9cac00be556`, `ee6bb4517a64d441fdbfd00ccb4bc54e22395267` | `0` |
| **3 (Clean Candidate)** | `git merge --no-ff f86d93ef727f4779fda0b37eb362bd29c6d4491b` (Independent R2 review tip) | **`9b5f01b102e211b70db90fed0b10f4dc094d4555`** | **`a7a18624a4844032f45e98e12c3554f6992e698d`** | `b4fecddc8f3009f32869e91b313d185ab4493493`, `f86d93ef727f4779fda0b37eb362bd29c6d4491b` | **`0`** |

The clean pinned candidate prior to adding G1 diagnostic test reconciliation and G2/G3 qualification evidence is commit **`9b5f01b102e211b70db90fed0b10f4dc094d4555`** (`tree a7a18624a4844032f45e98e12c3554f6992e698d`).

---

## 3. Per-Source Unique Path Deltas & Zero-Conflict Audit

Shared merge-bases explain every apparent overlap from `2135f11c`:
- `merge-base(W3_INT, R001_R1) = {ecd25b48, 4ab4a5c4}`
- `merge-base(W3_INT, R2_REVIEW) = {ecd25b48, 0c86a922}`
- `merge-base(R001_R1, R2_REVIEW) = {ecd25b48}`

Net unique path deltas above shared ancestors had **0 pairwise conflicts**:

### 3.1 Wave 5 Registration (`2135f11c..f8acd895` — 5 files)
- `A` `briefs/RIALU-000-R3.md`
- `A` `briefs/RIALU-001-R2.md`
- `A` `briefs/RIALU-W4-INTEGRATION-001.md`
- `A` `docs/v2/owner-disposition-wave4-2026-12-30.md`
- `A` `docs/v2/wave5-execution.md`

### 3.2 Pinned W3 Integration Tip (`2135f11c..9a29cfd3` — 69 files)
Includes Wave 4 registration (`5` files), `RIALU-000-R2` (`23` files, unaccepted offline authority model), `RIALU-001` (`20` files), `RIALU-COST-001-PREP` (`15` files), and `RIALU-W3-INTEGRATION-001` (`6` added files + `briefs/RIALU-W3-INTEGRATION-001.md` status update). All historical reports and briefs are preserved intact.

### 3.3 Accepted `RIALU-001-R1` Unique Delta (`9a29cfd3..ee6bb451` — 10 files)
- `M` `briefs/RIALU-001-R1.md`
- `M` `db.py` (`init_db(*, include_v2: bool = False)` explicit opt-in default + strict `bool` guard)
- `M` `docs/v2/data-model.md`
- `A` `reports/v2/RIALU-001-R1/report.md`
- `M` `tests/test_db.py`
- `M` `tests/v2/test_rialu_001_g2_migrations_and_slugs.py`
- `M` `tests/v2/test_rialu_001_g3_records_and_outbox.py`
- `M` `tests/v2/test_rialu_001_g4_verdicts_and_dec001.py`
- `A` `tests/v2/test_rialu_001_r1_opt_in_migrations.py` (`+9` tests)
- `M` `v2_records/migrations.py` (serialized `BEGIN IMMEDIATE` + `busy_timeout=15000`; all 6 checksums unchanged)

### 3.4 Independent R2 Review Unique Delta (`9a29cfd3..f86d93ef` — 8 files)
- `M` `briefs/RIALU-000-R2-REVIEW.md`
- `A` `reports/v2/RIALU-000-R2-REVIEW/finding-matrix.md`
- `A` `reports/v2/RIALU-000-R2-REVIEW/report.md`
- `A` `reports/v2/RIALU-000-R2-REVIEW/summary.json`
- `A` `reports/v2/RIALU-000-R2-REVIEW/test-manifest.txt`
- `A` `tests/r2_review/__init__.py`
- `A` `tests/r2_review/red_findings_r2_review.py` (`20` frozen expected-RED findings, NOT auto-collected)
- `A` `tests/r2_review/test_r2_independent_verification.py` (`+7` auto-collected green verification checks)

---

## 4. Strictly Allowed Extra Changes (`9b5f01b1..HEAD`)

Verified exclusively within `briefs/RIALU-W4-INTEGRATION-001.md` G3 allowed paths:
- `M` `briefs/RIALU-W4-INTEGRATION-001.md` (`Status: ready -> done`)
- `M` `tests/w3_integration/test_w3_provisional_integration.py` (narrowly justified reconciliation of `test_w3_int_01` ONLY — asserting 23-table v1-only ordinary startup, zero v2/ledger/alias tables or backfill, preserving every legacy HTTP/DB compatibility assertion, then explicit `include_v2=True` opt-in on a disposable copy for v2 integrity assertions; old test preserved by ancestry in `9a29cfd3` / `9b5f01b1`)
- `A` `tests/w4_integration/__init__.py`
- `A` `tests/w4_integration/test_w4_provisional_non_privileged_candidate.py` (`+5` synthetic qualification checks, counted separately from the `577` merged baseline)
- `A` `reports/v2/RIALU-W4-INTEGRATION-001/manifest.md`
- `A` `reports/v2/RIALU-W4-INTEGRATION-001/readiness-matrix.md`
- `A` `reports/v2/RIALU-W4-INTEGRATION-001/report.md`
- `A` `reports/v2/RIALU-W4-INTEGRATION-001/test-manifest.txt`

**Verified Zero Changes to Protected Paths (`9b5f01b1..HEAD`):**
- Zero production source edits (`db.py`, `main.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `auth.py`, `cf_access.py`, `routers/*`, `agent/*`, `cli/*`, `static/*`, `slugs.py`, `v2_records/*`, `tools/v2_policy/*`)
- Zero schema or policy contract edits (`docs/v2/contracts/*`, `v2_records/schema.py`, `v2_records/migrations.py`)
- Zero edits to other tests, historical reports (`RIALU-000*`, `RIALU-001*`, `RIALU-COST-001-PREP`, `RIALU-W3-INTEGRATION-001`), or sibling briefs (`RIALU-002.md`, `RIALU-005.md`, `RIALU-000-R3.md`, `RIALU-001-R2.md`)
- Zero changes to `main`, `dev/v2.0`, existing sibling worktrees (`/home/Projects/rialu`, `/home/Projects/rialu-000-r2-review`, `/home/Projects/rialu-cost-001-prep`), or external repositories.
