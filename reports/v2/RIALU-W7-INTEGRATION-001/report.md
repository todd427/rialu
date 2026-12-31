# RIALU-W7-INTEGRATION-001 — Common Non-Privileged Workspace Candidate & Restart Safety Qualification Report

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-W7-INTEGRATION-001.md](../../../briefs/RIALU-W7-INTEGRATION-001.md) (`Status: done`)  
**Authority:** [docs/v2/owner-disposition-wave7-2026-12-30.md](../../../docs/v2/owner-disposition-wave7-2026-12-30.md); [docs/v2/wave8-execution.md](../../../docs/v2/wave8-execution.md)  
**Host:** Poppy (CPU-only Linux x86_64, `24` cores, `58 GiB` available RAM, `2.4 TB` free disk, load `0.09`)  
**Execution Branch:** `integration/rialu-w7-integration-001`  
**Isolated Worktree:** `rialu-wt-w7-integration-001` (all 7 pre-existing sibling worktrees preserved clean and untouched)  
**Wave 8 Registration Commit:** `bbb7ee2666fdc8fa833ab384c45e5aae359c13d5` (`origin/dev/v2.0-wave8-spec`, tree `8dacddb3d4a0789dfe13493bc8872bacfbcb6b98`)  
**Clean `--no-ff` Merge M1 (`RIALU-002`):** `1e4012c5f02befed81a99999d5b349579a4505f1` (tree `b54246cb4ceef96d84fb827c84f4cf7b88903115`)  
**Clean `--no-ff` Merge M2 (`RIALU-005`):** `2832ad33038dbeeaef33be2c010d6cfb16348acd` (tree `f1c0a6d002cabccfaa248a045473e7fdaa5f0879`)  
**Exact Tested Candidate Commit (G1–G4):** `7c604ea64c4861433bda0fc3cfec3d0439e17388` (`tree 277ba5217562c3d3c93d0411402084b5ae3d14f4`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(bounded local non-privileged workspace candidate and restart-safety qualification ONLY — NOT RIALU-006 production UI, NOT installed-client qualification, NOT live monitoring, NOT authority acceptance)*  
**Owner Acceptance:** **`PENDING`**

> **BOUNDED SCOPE NOTICE:** This integration combines accepted bounded `RIALU-002` (`d3b889d3`) and `RIALU-005` (`ce68d750`) onto exact Wave 8 registration `bbb7ee26`, closes every specified G1/G2 integration safeguard (strictly disposable demo DBs, symmetric fail-closed synthetic access scoping, durable SQLite P04a/lineage/telemetry reconstruction, atomic rollback under DB/outbox fault injection), and delivers a unified standalone loopback-only workspace under `v2_workspace/` with Overview, Ideas, Research, Operations, and Machines views plus five selectable palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`). It achieves **`654/654`** clean unfiltered regression (`638` reproduced merged baseline + `16` new qualification tests; `12` pre-existing warnings, `0` new warnings), preserves default `23`-table v1 startup / `51`-table opt-in schema, all `6` pinned migration checksums, exact `87` HTTP / `5` WS / `7` MCP inherited paths, zero runtime `tools.v2_policy` imports, inert DEC-001 (`state='proposal'` only), and held job proposals (`CHECK (authority_conferred = 0)`). Concurrent `RIALU-001-R3`, `RIALU-000-R3`, and `RIALU-000-R4` branches are strictly excluded.

---

## 1. Gate-by-Gate Verdicts (G0–G4)

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Pin, Reproduce, Merge** | **`PASS`** | Verified Poppy CPU-only headroom (`24` cores, `58 GiB` available RAM, `2.4 TB` free disk), offline venv (`Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0`), `RIALU_TEST=1 TZ=UTC`, and all 7 sibling worktrees clean. Verified all pinned commits, tested trees, ancestry, and report-only deltas (`W5` `8b9fc59c..8a93f5e0`, `002` `2f259c31..d3b889d3`, `005` `edbae6d6..ce68d750`). Independently reproduced both suites in disposable detached worktrees: `002` = **`622/622`** (`26.11s`), `005` = **`618/618`** (`23.27s`), then removed detached worktrees cleanly. Created isolated worktree from exact `bbb7ee26`, merged `--no-ff` `002` (`1e4012c5`, 0 conflicts) then `005` (`2832ad33`, 0 conflicts, 0 overlapping runtime writes). Confirmed `RIALU-000-R3`/`R4` absent from ancestry. Reproduced raw merged baseline **`638/638`** (`23.16s`) and proved exact nodeid union `638 = 602 + 20 + 16` (`0` dropped, `0` extra, `0` duplicates). |
| **G1 — 002 Demo & Scope Hardening** | **`PASS`** | Froze `8` reproducible red tests in `tests/w7_integration/test_g1_002_demo_and_scope_hardening.py` (verified **`8/8 RED`** before edits). Hardened `v2_ideas/demo_app.py` with fail-closed `validate_and_create_disposable_demo_db_path` (default `0o700` private temp dir + `0o600` `O_CREAT\|O_EXCL\|O_NOFOLLOW`; rejects existing arbitrary DBs, symlinks, symlinked parents, `..` traversal, real/default paths, pre-existing WAL/SHM/journal sidecars, active `RIALU_DB`, and env overrides without ever opening suspect files). Hardened `v2_ideas/access.py`, `service.py`, `decisions.py`, `recall.py`, and `search_export.py` for full read/write symmetry across tenant, role+classification ceiling, assigned idea/investigation scope, absent-identity fail-closed denial, explicit `require_create` policy, parent-child ID mismatch & classification containment, and missing-metadata fail-closed denial. Result: **`8/8` G1 tests GREEN + `20/20` original RIALU-002 tests GREEN**. |
| **G2 — 005 Durable Observation Reconstruction** | **`PASS`** | Froze `4` comprehensive red tests in `tests/w7_integration/test_g2_005_durable_reconstruction.py` (verified **`4/4 RED`** before edits). Implemented versioned, bounded, redacted checkpoint persistence (`p04a.checkpoint.v1`, `schema_version="1.1"`) over existing `v2_events`/`v2_outbox_events` seams (zero new shared tables) plus `P04aDryRunDetector.from_db`/`load_from_db`, automatic fresh-instance hydration, durable replay fallback, and atomic `atomic_write_savepoint` + in-memory rollback across `evaluate_machine_snapshot`, `acknowledge_finding`, and `record_exception`. Verified multi-restart preservation of `_coverage`, `_trackers` (grace timers/progress), `_findings`, `_active_by_instance`, `_seen_snapshots`, `_latest_machine_ts`, acknowledgements, exceptions/expiry, outage `unconfirmed` state, verified recovery/exit, PID/container/boot distinction, zero duplicate outbox notifications, cross-process Python subprocess reconstruction, and DB/outbox fault-injection rollback. Audited and added durable `ObservationLedger.from_db` (marking unproved persisted `v2_sessions` strictly `unknown`, never fabricated) and Teas sample persistence + explicit single-sample unknown throttle-delta disclosure. Result: **`4/4` G2 tests GREEN + `16/16` original RIALU-005 tests GREEN**. |
| **G3 — Unified Standalone Workspace** | **`PASS`** | Built unmounted loopback-only `v2_workspace/` (`app.py`, `fixtures.py`, `workspace_ui.html`) on strictly disposable SQLite composing existing 002 & 005 service interfaces with durable DB reconstruction per request. Provides Overview, Ideas, Research, Operations, and Machines views; consistent 5-palette selector (`System`, `Light`, `Dark`, `Paper`, `Contrast`); text scaling (`100%`/`125%`/`150%`); keyboard tablist navigation; explicit `<label for>` bindings; orthogonal liveness vs scientific verdict vs proposal-only DEC-001 axes; synthetic scope filtering across both 002 and 005; zero external URLs; zero direct controls. Automated WCAG 2.1 contrast audit verified every token pair (`>= 7.0:1` primary text, `>= 4.5:1` muted/badges, `>= 15:1` Contrast palette) while explicitly documenting manual accessibility gaps (no WCAG 2.2 AAA claim). Existing `v2_ideas.demo_app` and `v2_observations.demo` preserved and verified runnable. Result: **`4/4` G3 tests GREEN**. |
| **G4 — Qualification & Stop** | **`PASS`** | On exact tested commit `7c604ea6` (`tree 277ba521`): unfiltered full suite **`654 passed, 0 failed, 0 skipped, 0 errors, 12 baseline warnings`** (`33.16s`, `0` new warnings); exact `638 + 16 = 654` nodeid proof. Separately invoked probes unchanged: W3 **`1 passed, 2 failed`** (startup green, 2 authority reds), R2 **`20 failed`**, COST **`11 failed`**, W5 backfill **`1 failed`**. Verified `23` default / `51` opt-in tables, all `6` pinned migration checksums, `87` HTTP / `5` WS / `7` MCP surfaces, `0` runtime `tools.v2_policy` imports across `55` files, stdlib-only `python3 -I` imports in both orders, exclusive path diff strictly within allowed paths, and `0` public-hygiene hits. |

---

## 2. Before / After Integration Safeguards Matrix

| Safeguard | Before (Raw Merged `2832ad33`) | After (Tested `7c604ea6`) | Verification |
| --- | --- | --- | --- |
| **Strictly disposable demo DBs** | `v2_ideas/demo_app.py` opened any `--db-path` directly with `sqlite3.connect`, migrating/mutating existing files, following symlinks, allowing `..` traversal, and honoring arbitrary paths/env. | `validate_and_create_disposable_demo_db_path` (shared by `v2_ideas.demo_app` & `v2_workspace.app`) defaults to private `0o700` temp dir + `0o600` `O_CREAT\|O_EXCL\|O_NOFOLLOW`, fails closed on existing files/sidecars/symlinks/traversal/real paths/`RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB` without opening suspect files. | `test_g1_demo_*` (5 tests) + `test_g3_workspace_disposable_db_safety_and_loopback_enforcement` |
| **Scoped read/write symmetry & absent-identity fail-closed** | `AccessContext.can_access_record` skipped assigned-idea checks when `idea_uid=None`; `require_write` omitted unassigned-idea/investigation checks; non-owners could construct `restricted` contexts; recall bypassed `can_access_record` for `v2_projects` & fixtures; unscoped `list_contributions` skipped parent classification; missing metadata defaulted to `internal`; mismatched `idea_uid` was ignored on standalone investigations/decisions. | Symmetric fail-closed `_matches_assigned_scope` used identically by `can_access_record` and `require_write`; explicit `require_create` policy; `ROLE_MAX_CLASSIFICATIONS` enforced; parent-child ID mismatch & classification downgrade blocked; unscoped `list_contributions` & `search_scoped_records` enforce parent containment and include idea-level proposals; missing metadata fails closed. | `test_g1_scope_*`, `test_g1_role_*`, `test_g1_parent_child_*` (3 tests) + 20 original 002 tests |
| **Durable P04a restart reconstruction** | All 6 `P04aDryRunDetector` maps (`_coverage`, `_trackers`, `_findings`, `_active_by_instance`, `_seen_snapshots`, `_latest_machine_ts`) were in-memory only; fresh instance/connection reset grace timers, lost acks/exceptions/coverage/replay cache, and re-emitted notifications. | Versioned redacted `p04a.snapshot.evaluated` / `p04a.snapshot.out_of_order` checkpoints in existing `v2_events` (`producer='v2_observations.p04a'`) + `from_db` / `load_from_db` + auto-hydration on fresh instances; zero new shared tables. | `test_g2_p04a_restart_*`, `test_g2_p04a_cross_process_*` |
| **Replay dedupe & notification consistency** | Replay cache lost across restarts; re-evaluating after restart risked duplicate `p04a.finding.opened` outbox notifications. | In-memory replay cache reconstructed from `v2_events` with durable SQLite fallback query; `notification_count` stays `1` and strictly 1 `p04a.finding.opened` outbox record per stable finding across 4 restarts & exception expiry. | `test_g2_p04a_restart_*` (verified `COUNT(*)` in `v2_outbox_events` == `2` across 3+ restarts) |
| **Atomic persistence & fault rollback** | Mid-operation DB/outbox error left mutated in-memory maps divergent from rolled-back SQLite state. | Deep-copied pre-call memory snapshot + `atomic_write_savepoint` across `evaluate_machine_snapshot`, `acknowledge_finding`, `record_exception`, and `create_handover_checkpoint`; any DB/outbox fault rolls back both SQLite and memory cleanly; retry succeeds cleanly. | `test_g2_p04a_atomic_rollback_on_db_outbox_fault_injection` |
| **Lineage & telemetry restart truth** | Fresh `ObservationLedger` lost handovers and session observations; single post-restart Teas sample omitted explicit missing-baseline uncertainty note. | `ObservationLedger.from_db` reconstructs handovers and durable heartbeat checkpoints while explicitly marking unproved `v2_sessions`/`v2_machines` rows `unknown` (never fabricated); Teas samples support durable `v2_events` persistence and explicitly flag missing prior baseline when `throttle_delta is None`. | `test_g2_lineage_and_telemetry_restart_honesty_unknown_not_fabricated` |

---

## 3. Schema, Checksums, Surfaces & Separately Invoked Probes

- **Tables:** Default `init_db()` = **`23`** active v1 tables (`V1_ACTIVE_TABLES`); explicit opt-in `init_db(include_v2=True)` = **`51`** tables (`0` shared schema changes).
- **Six Pinned Migration Checksums (Verified Unchanged):**
  - `v1_baseline_029`: `sha256:dad17b3749570c52963fa60bf4d6d218c096c3c0141723185e3e185c3c825810`
  - `v2_001_slug_history_and_aliases`: `sha256:4346aa9f196dc1501029f012879372c4455c70c3c4808d4f34209b8679bb8425`
  - `v2_002_unified_portfolio_and_execution`: `sha256:7c295683029e043b9e6f9f19753b51418c84cc374828bb51e3099f7a2efbb1c3`
  - `v2_003_events_corrections_outbox`: `sha256:d8c88c56997b9235e615c5cafbd7652833f8cf73edff9755afdb7aed4f9865d9`
  - `v2_004_dec001_decision_seam`: `sha256:cefcbb6737a10cba1126c791daf38d7f38651dd0ac1171d903870c1b25847636`
  - `v2_005_legacy_v1_backfill`: `sha256:61c7049ee29f1e67c22f635ec3019f1664e21b8b5627e86e1fc6`
- **Inherited Surfaces:** **`87` HTTP / `5` WS / `7` MCP** paths unchanged; `0` runtime `tools.v2_policy` imports across `55` runtime files; stdlib-only `python3 -I` imports green across `v2_ideas`, `v2_observations`, and `v2_workspace`.
- **Unfiltered Suite & Frozen Expected-RED Probes:**
  - Unfiltered full suite: **`654 passed, 0 failed, 0 skipped, 0 errors, 12 warnings`** (`33.16s`)
  - `tests/w3_integration/known_defect_probes_red.py`: **`1 passed, 2 failed`** (startup probe GREEN; 2 R2 authority reds unchanged)
  - `tests/r2_review/red_findings_r2_review.py`: **`20 failed, 0 passed`** (unchanged)
  - `tests/cost_prep/desired_invariants_red.py`: **`11 failed, 0 passed`** (unchanged)
  - `tests/w5_integration/known_defect_probes_red.py`: **`1 failed, 0 passed`** (`DEF-W5-BACKFILL-01` unchanged; held for concurrent `RIALU-001-R3`)

---

## 4. Known Gaps, Bounded Retention Risks & Limitations

1. **Bounded Replay & Checkpoint Retention Risk (Documented):**
   - `P04aDryRunDetector` stores per-machine snapshot checkpoints (`p04a.snapshot.evaluated`) in `v2_events` with per-finding history capped at `64` entries in checkpoint payloads (`history_truncated` + `total_history_events` tracked explicitly while full immutable events remain in `v2_events`), and bounds the in-memory `_seen_snapshots` cache at `4096` entries with durable SQLite fallback against `v2_events`.
   - Under long-lived high-frequency production polling (deferred beyond Wave 8), unbounded append-only `v2_events` replay on cold startup will grow linearly with event count; before any future live operational activation, an explicit separately-versioned additive projection/compaction migration (e.g. a dedicated checkpoint compaction or projection table) should be proposed and qualified.
2. **Manual Accessibility Gaps (No WCAG 2.2 AAA Claim):**
   - Automated checks verify semantic landmarks (`header`, `nav`, `main`, `footer`), skip link, keyboard tablist navigation, explicit `<label for>` bindings on every static control, `3px :focus-visible` outlines, responsive reflow (`overflow-wrap: anywhere`), text scaling (`100%`/`125%`/`150%`), and exact WCAG 2.1 contrast ratios across all five palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`).
   - Manual screen-reader testing (NVDA, VoiceOver, Orca), physical keyboard-only walkthrough with live assistive tech, high-magnification (400%) visual audit, and cognitive readability review remain unperformed and are explicitly deferred to `RIALU-006`.
3. **Held & Deferred Scope:**
   - Strictly synthetic offline data, loopback-only, zero live Mnemos/Git/SSH/PTY/Docker/Podman/Teas connections, zero installed-client qualification, zero privileged DEC-001 `approved`/`revoked` actions, zero production router/static/MCP/WS mounting, and zero merge of `RIALU-000-R3`, `RIALU-000-R4`, or `RIALU-001-R3`.

---

## 5. Rollback & Recommendation

- **Rollback:**
  - Keep raw clean merge only (`638/638`): `git reset --hard 2832ad33038dbeeaef33be2c010d6cfb16348acd`
  - Discard branch cleanly: delete `integration/rialu-w7-integration-001` locally/remotely and remove worktree `rialu-wt-w7-integration-001` (`main` and all 7 sibling worktrees remain completely untouched).
- **Verdict & Recommendation:** **`PASS_ENGINEERING`** — ready for owner review of the unified standalone workspace candidate and G1/G2 safeguard qualification. Stopped cleanly pending owner disposition; no rollout, live integration, or `main` merge performed.

### Companion Artifacts
- [walkthrough.md](walkthrough.md) — 5-minute end-to-end owner walkthrough, launch commands, accessibility checklist & clean shutdown
- [manifest.md](manifest.md) — Pinned inputs, merge commits, tested SHA/tree, and exclusive path-ownership manifest
- [test-manifest.txt](test-manifest.txt) — Complete exact nodeid list (`654` auto-collected + `35` separately invoked frozen probe nodeids)
