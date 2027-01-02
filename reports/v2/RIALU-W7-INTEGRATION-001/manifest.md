# RIALU-W7-INTEGRATION-001 — Candidate Manifest & Exclusive Path Ownership

**Date:** 2026-12-30  
**Execution Branch:** `integration/rialu-w7-integration-001`  
**Isolated Worktree:** `rialu-wt-w7-integration-001`  

## 1. Pinned Input Verification

| Input | Pinned Commit SHA | Tested Commit SHA | Tested Tree SHA | Verification |
| --- | --- | --- | --- | --- |
| **Wave 8 Registration** (`origin/dev/v2.0-wave8-spec`) | `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` | — | `8dacddb3d4a0789dfe13493bc8872bacfbcb6b98` | Exact start commit |
| **Canonical W5 Baseline** (`origin/integration/rialu-w5-integration-001`) | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` | `206978abfeb9779adbfe43b459611369b1b4532a` | Ancestor of 002 & 005; report-only delta verified |
| **Accepted `RIALU-002`** (`origin/dev/v2.0-rialu-002`) | `d3b889d3e9a617f73cb116342e0ceff3fa5756b4` | `2f259c316bd22a08ebe9707764f329e91ddd96c1` | `613156be62077a6ed67059d07996a596736b3973` | Reproduced `622/622`; report-only delta verified |
| **Accepted `RIALU-005`** (`origin/dev/v2.0-rialu-005`) | `ce68d7509e07fb4d8813047d5c76f14779f77821` | `edbae6d626da89314c06bfd4a48fa6b26389cb60` | `a6e2da74716751f83c2f6b298553b7a6da448bb4` | Reproduced `618/618`; report-only delta verified |

## 2. Integration Commit Lineage

| Milestone | Commit SHA | Tree SHA | Notes |
| --- | --- | --- | --- |
| **Base (Wave 8 Registration)** | `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` | `8dacddb3d4a0789dfe13493bc8872bacfbcb6b98` | Exact registration tip |
| **M1 (`--no-ff` Merge `RIALU-002`)** | `1e4012c5f02befed81a99999d5b349579a4505f1` | `b54246cb4ceef96d84fb827c84f4cf7b88903115` | 0 conflicts |
| **M2 (`--no-ff` Merge `RIALU-005`)** | `2832ad33038dbeeaef33be2c010d6cfb16348acd` | `f1c0a6d002cabccfaa248a045473e7fdaa5f0879` | 0 conflicts; raw `638/638` reproduced |
| **Exact Tested Candidate (G1–G4)** | `7c604ea64c4861433bda0fc3cfec3d0439e17388` | `277ba5217562c3d3c93d0411402084b5ae3d14f4` | `654/654` green + all 4 probes & invariants verified |

## 3. Exclusive Path Diff (`2832ad33..HEAD`)

### Tested Implementation Commit (`2832ad33..7c604ea6` — 18 files)
- `M v2_ideas/access.py` — Symmetric fail-closed scope checks, role+classification ceiling, explicit `require_create`
- `M v2_ideas/decisions.py` — Parent-child `idea_uid` mismatch rejection
- `M v2_ideas/demo_app.py` — Strictly disposable DB validation & atomic `0o600` exclusive creation
- `M v2_ideas/recall.py` — Strict `can_access_record` enforcement across local SQLite & synthetic connectors
- `M v2_ideas/search_export.py` — Parent containment & idea-level decision proposal coverage
- `M v2_ideas/service.py` — Explicit creation policy, missing-metadata fail-closed, parent-child linkage/classification containment
- `M v2_observations/__init__.py` — Export durable telemetry helpers
- `M v2_observations/lineage.py` — Durable `ObservationLedger.from_db`/`load_from_db`, atomic handover savepoint, unproved-session `unknown` honesty
- `M v2_observations/p04a.py` — Versioned bounded redacted checkpoints in `v2_events`, `from_db`/`load_from_db`, auto-hydration, durable replay fallback, atomic savepoint + memory rollback
- `M v2_observations/telemetry.py` — Durable sample helpers & explicit single-sample unknown throttle-delta disclosure
- `A v2_workspace/__init__.py`
- `A v2_workspace/app.py`
- `A v2_workspace/fixtures.py`
- `A v2_workspace/workspace_ui.html`
- `A tests/w7_integration/__init__.py`
- `A tests/w7_integration/test_g1_002_demo_and_scope_hardening.py`
- `A tests/w7_integration/test_g2_005_durable_reconstruction.py`
- `A tests/w7_integration/test_g3_unified_workspace.py`

### Report-Only Tip Delta (`7c604ea6..HEAD`)
- `M briefs/RIALU-W7-INTEGRATION-001.md` (`Status: ready` -> `Status: done`)
- `A reports/v2/RIALU-W7-INTEGRATION-001/report.md`
- `A reports/v2/RIALU-W7-INTEGRATION-001/walkthrough.md`
- `A reports/v2/RIALU-W7-INTEGRATION-001/manifest.md`
- `A reports/v2/RIALU-W7-INTEGRATION-001/test-manifest.txt`

## 4. Protected Paths & Excluded Branches Confirmation
- **Zero edits** to `v2_records/`, migrations/checksums, `db.py`, `slugs.py`, `main.py`, `routers/`, `static/`, `mcp_server.py`, `ws_hub.py`, `agent/`, `cli/`, `tools/v2_policy/`, existing `tests/v2/*`, `tests/w5_integration/*`, or existing `reports/v2/*`.
- **Excluded concurrent tracks:** `origin/dev/v2.0-rialu-000-r3`, `origin/dev/v2.0-rialu-000-r4`, and `RIALU-001-R3` are strictly absent from branch ancestry.
