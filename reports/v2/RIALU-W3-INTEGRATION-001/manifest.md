# RIALU-W3-INTEGRATION-001 — Provisional Candidate Manifest

**Date:** 2026-12-30  
**Execution Branch:** `integration/rialu-w3-integration-001`  
**Isolated Worktree:** `/home/Projects/rialu-wt-w3-integration-001` (Poppy, CPU-only Linux x86_64)  
**Candidate Classification:** **PROVISIONAL NON-DEPLOYABLE INTEGRATION CANDIDATE — NOT ACCEPTED, UNSAFE FOR LIVE STARTUP**

> **Non-Deployment & Non-Acceptance Notice:** This candidate pins the exact three Wave 3 outputs *before* Wave 4 corrections (`RIALU-001-R1` explicit migration activation and `RIALU-000-R2-REVIEW` independent authority security review). `db.py::init_db(*, include_v2: bool = True)` currently activates additive v2 tables on ordinary startup and causes `1/554` unfiltered test failure (`test_legacy_billing_and_deployment_schema_preserved`). Do **not** merge into `main` or `dev/v2.0`, do **not** run live migrations, and do **not** deploy.

---

## 1. Pinned Input Verification (G0)

All input commits were fetched from `origin` (`https://github.com/todd427/rialu`) and verified for exact SHA, tree hash, parent lineage, and ancestry from canonical Wave 3 baseline `2135f11ca6516f7495f2c680c7817af7a6a90e5d`.

| Component | Source Ref | Verified Commit SHA | Tree Hash (`^{tree}`) | Parent Commit(s) | Descended from `2135f11c` |
| --- | --- | --- | --- | --- | --- |
| **Canonical W3 Baseline (`G-base`)** | `origin/integration/rialu-v2-baseline-w3` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | `d9c1de3205decb7d0244972757b660c77a40bb3d` | `24dac099301bbdf097da7b884317064a8b4e7c5b` | Base |
| **Wave 4 Registration** | `origin/dev/v2.0-wave4-spec` | `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` | `dfbee77f08244af3af548b2a9c7fd614d35239b6` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | Yes |
| **`RIALU-000-R2` Report Tip** | `origin/dev/v2.0-rialu-000-r2` | `0c86a9224d3a41ea6d794845d95aefcfe5271f9c` | `1a5d3b0b12492beed974443c170cf515869bc8ec` | `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` | Yes |
| *`RIALU-000-R2` Impl (ancestor)* | *parent of `0c86a922`* | `9ed6f4172a7d37390c89fc2e52d522d1b5773c7e` | `c23d558637c3571a3d9d8bffd0e0546444348c5a` | `bdd9d12b422b3915ae98beda94c7ef2430561ec3` | Yes |
| **`RIALU-001` Tip** | `origin/dev/v2.0-rialu-001` | `4ab4a5c4884540302a39e4627372139677859d91` | `30b4b46ab6886f74073397919431019b697326a0` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | Yes |
| **`RIALU-COST-001-PREP` Tip** | `origin/research/rialu-cost-001-prep` | `90a902ca471377ce4d54765c5921e94ee88ec185` | `c0550c257c16cfb196114d49ab6aed5c80c4f2f9` | `800eba1aba94d2cb63bcd0def9c367254c0b8bf9` | Yes |

**Excluded In-Flight Wave 4 Branches:** Zero commits merged from `dev/v2.0-rialu-000-r2-review` (Lily) or `dev/v2.0-rialu-001-r1` (Iris).  
**Commercial Exclusion Check:** `0` files matching `commercial` across `BASE`, `REG`, `R2`, `R001`, `COST`, and the merged candidate.

---

## 2. G1 Exact Merge Chain & Tree Hashes

Branch `integration/rialu-w3-integration-001` was created directly at registration commit `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` and merged via `git merge --no-ff` in the exact mandated order (**R2 -> 001 -> COST**) with **0 conflicts** and **0 source modifications**:

| Step | Operation | Resulting Commit SHA | Tree Hash (`HEAD^{tree}`) | Parent 1 | Parent 2 | Conflicts |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | Branch start at Wave 4 registration | `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` | `dfbee77f08244af3af548b2a9c7fd614d35239b6` | `2135f11ca6516f7495f2c680c7817af7a6a90e5d` | — | 0 |
| 1 | `git merge --no-ff` `RIALU-000-R2` | `222436c84f9170b94f3c9aa8ecfa8bc6025539fd` | `7a43e4e483b529d6c3a49008b2745c8e1c2df5fd` | `ecd25b480bb0e060ec895e9f1f47f1d33fcf968a` | `0c86a9224d3a41ea6d794845d95aefcfe5271f9c` | 0 |
| 2 | `git merge --no-ff` `RIALU-001` | `f187cfe16d5413e656b1fe60ce406ad6aaab2bd9` | `82e8fae7b2ba4cab469696dc150663678849ebc6` | `222436c84f9170b94f3c9aa8ecfa8bc6025539fd` | `4ab4a5c4884540302a39e4627372139677859d91` | 0 |
| 3 | `git merge --no-ff` `RIALU-COST-001-PREP` | `30c624c7ffc708c99f214f95f7755a44900274b3` | `cd9960a4da7e167cfbe5a57835c391f73cd42bfd` | `f187cfe16d5413e656b1fe60ce406ad6aaab2bd9` | `90a902ca471377ce4d54765c5921e94ee88ec185` | 0 |

The clean pinned candidate prior to adding G2/G3 integration evidence is commit `30c624c7ffc708c99f214f95f7755a44900274b3` (`tree cd9960a4da7e167cfbe5a57835c391f73cd42bfd`).

---

## 3. Pairwise Path Overlap Audit & Per-Source File Deltas

### Pairwise Overlap Matrix (Relative to Canonical Baseline `2135f11ca6516f7495f2c680c7817af7a6a90e5d`)

| Pair | Overlapping Paths |
| --- | --- |
| `REG (5)` ∩ `R2 (23)` | `0` |
| `REG (5)` ∩ `R001 (20)` | `0` |
| `REG (5)` ∩ `COST (15)` | `0` |
| `R2 (23)` ∩ `R001 (20)` | `0` |
| `R2 (23)` ∩ `COST (15)` | `0` |
| `R001 (20)` ∩ `COST (15)` | `0` |

Total paths changed in `2135f11c..30c624c7`: **63** (`5 + 23 + 20 + 15`); total paths changed in `ecd25b48..30c624c7`: **58** (`23 + 20 + 15`).

### 3.1 Wave 4 Registration Delta (`2135f11c..ecd25b48` — 5 files)
- `A` `briefs/RIALU-000-R2-REVIEW.md`
- `A` `briefs/RIALU-001-R1.md`
- `A` `briefs/RIALU-W3-INTEGRATION-001.md`
- `A` `docs/v2/owner-disposition-wave3-2026-12-30.md`
- `A` `docs/v2/wave4-execution.md`

### 3.2 `RIALU-000-R2` Delta (`2135f11c..0c86a922` — 23 files)
- `M` `briefs/RIALU-000-R2.md` *(preserved as `Status: in-progress`)*
- `M` `docs/v2/adr-000-trust-architecture.md`
- `M` `docs/v2/architecture.md`
- `M` `docs/v2/authority-matrix.md`
- `M` `docs/v2/contracts/policy-schema-v2.json`
- `M` `docs/v2/contracts/policy-v2.json`
- `M` `docs/v2/traceability.md`
- `M` `docs/v2/trust-boundaries.md`
- `A` `reports/v2/RIALU-000-R2/finding-matrix.md`
- `A` `reports/v2/RIALU-000-R2/g0-red-baseline.md`
- `A` `reports/v2/RIALU-000-R2/report.md`
- `A` `reports/v2/RIALU-000-R2/summary.json`
- `A` `reports/v2/RIALU-000-R2/test-manifest.txt`
- `M` `tests/v2/test_g1_dispatch_and_claims.py`
- `M` `tests/v2/test_g4_emergency_recovery.py`
- `M` `tests/v2/test_g5_revised_defaults.py`
- `M` `tests/v2/test_policy_contract.py`
- `A` `tests/v2/test_rialu_000_r2_adversarial.py`
- `A` `tests/v2/test_rialu_000_r2_security_findings.py`
- `M` `tools/v2_policy/__init__.py`
- `M` `tools/v2_policy/evaluator.py`
- `M` `tools/v2_policy/models.py`
- `M` `tools/v2_policy/store.py`

### 3.3 `RIALU-001` Delta (`2135f11c..4ab4a5c4` — 20 files)
- `M` `briefs/RIALU-001.md` *(preserved verbatim)*
- `M` `db.py` *(contains acknowledged default `init_db(include_v2=True)` activation defect — NOT silently modified)*
- `A` `docs/v2/data-model.md`
- `A` `reports/v2/RIALU-001/report.md`
- `A` `slugs.py`
- `M` `tests/test_db.py`
- `A` `tests/v2/test_rialu_001_g1_inventory.py`
- `A` `tests/v2/test_rialu_001_g2_migrations_and_slugs.py`
- `A` `tests/v2/test_rialu_001_g3_records_and_outbox.py`
- `A` `tests/v2/test_rialu_001_g4_verdicts_and_dec001.py`
- `A` `v2_records/__init__.py`
- `A` `v2_records/authority.py`
- `A` `v2_records/capability_inventory.py`
- `A` `v2_records/decision_seam.py`
- `A` `v2_records/ids.py`
- `A` `v2_records/migrations.py`
- `A` `v2_records/outbox.py`
- `A` `v2_records/repository.py`
- `A` `v2_records/schema.py`
- `A` `v2_records/transitions.py`

### 3.4 `RIALU-COST-001-PREP` Delta (`2135f11c..90a902ca` — 15 files)
- `M` `briefs/RIALU-COST-001-PREP.md` *(preserved verbatim)*
- `A` `reports/v2/RIALU-COST-001-PREP/acceptance-matrix.md`
- `A` `reports/v2/RIALU-COST-001-PREP/defect-matrix.md`
- `A` `reports/v2/RIALU-COST-001-PREP/report.md`
- `A` `reports/v2/RIALU-COST-001-PREP/test-manifest.txt`
- `A` `tests/cost_prep/__init__.py`
- `A` `tests/cost_prep/desired_invariants_red.py`
- `A` `tests/cost_prep/fixtures/acceptance_rubric.json`
- `A` `tests/cost_prep/fixtures/anthropic_usage_fixture.csv`
- `A` `tests/cost_prep/fixtures/fly_replay_scenarios.json`
- `A` `tests/cost_prep/fixtures/synthetic_invoices.json`
- `A` `tests/cost_prep/replay_harness.py`
- `A` `tests/cost_prep/test_g0_frozen_fixtures.py`
- `A` `tests/cost_prep/test_g0a_baseline_compatibility.py`
- `A` `tests/cost_prep/test_g0a_baseline_reproduction.py`

---

## 4. Extra Changes Permitted & Added by `RIALU-W3-INTEGRATION-001` (G2/G3)

Strictly restricted to the allowed paths (`briefs/RIALU-W3-INTEGRATION-001.md`, `reports/v2/RIALU-W3-INTEGRATION-001/*`, `tests/w3_integration/*`):
- `M` `briefs/RIALU-W3-INTEGRATION-001.md` (`Status: ready -> in-progress`; NOT marked `done` due to G2 `1/554` cross-track failure)
- `A` `reports/v2/RIALU-W3-INTEGRATION-001/manifest.md`
- `A` `reports/v2/RIALU-W3-INTEGRATION-001/report.md`
- `A` `reports/v2/RIALU-W3-INTEGRATION-001/test-manifest.txt`
- `A` `tests/w3_integration/__init__.py`
- `A` `tests/w3_integration/test_w3_provisional_integration.py` *(7 independent passing cross-track checks, counted separately)*
- `A` `tests/w3_integration/known_defect_probes_red.py` *(3 explicitly separated expected-RED probes, NOT auto-collected)*

Zero source modules, zero existing tests, zero historical reports, and zero sibling briefs were modified.
