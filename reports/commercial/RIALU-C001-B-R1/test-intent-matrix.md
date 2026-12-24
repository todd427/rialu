# RIALU-C001-B-R1 — Test Intent Preservation & Mapping Matrix

**Brief:** [briefs/RIALU-C001-B-R1.md](../../../briefs/RIALU-C001-B-R1.md)  
**Date:** 2026-12-24  
**Qualified Source Commit:** `746de12fcd7582f0512d66416da480cc71e07b34` (`origin/commercial/c001-b`)  
**Candidate Test-Only Commit:** `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` (`integration/c001-b-r1`)  

This matrix accounts for **every test** touched, deleted, added, or rejected during qualification of `RIALU-C001-B` onto the pinned v2 baseline (`fd6522ad`), verifying zero weakened assertions, zero hidden skips, and zero duplicated v2 authority models.

---

## Part 1 — Retired `tests/test_cc_wrapper.py` (12 Tests -> Deleted)

`agent/cc_wrapper.py` was intentionally deleted in `b827f3e44e7a2f161bb6c6cb4bb8192d680b2dd8` (`2026-08-29`, Dream engine retired) and has zero active references on `fd6522ad`.

| Original Test ID (`tests/test_cc_wrapper.py`) | Original Intent | Disposition on `a191b2e9` | Replacement Coverage & Gap Mapping |
| --- | --- | --- | --- |
| `test_session_defaults` | Verify `CCSession` constructor defaults | **Retired** (target module deleted) | Dead code (`CCSession` removed in `b827f3e4`); no replacement required. |
| `test_needs_approval_empty` | Verify Dream tool gate default (`False`) | **Retired** (target module deleted) | Dead code; v2 approval gates are governed by `RIALU-000-R1` / `RIALU-008` (fail-closed, not client-side allowlist). |
| `test_needs_approval_configured` | Verify Dream tool gate configured list | **Retired** (target module deleted) | Dead code; superseded by v2 private authority policy (`RIALU-000-R1`). |
| `test_sign_no_key` | Verify `CCSession._sign()` returns `{}` when no key set | **Retired** (target module deleted) | **GAP -> `REM-08`:** `routers/agents.py:_verify_agent_sig` fails open (`return True`) when `RIALU_AGENT_KEY` is unset (unlike `routers/machines.py:verify_hmac` which returns `500` and is tested in `tests/test_agent.py::test_heartbeat_no_agent_key_configured`). Remediate + add server-side fail-closed test in `REM-08`. |
| `test_sign_with_key` | Verify `CCSession._sign()` produces `X-Rialu-Sig: sha256=<64 hex>` | **Retired** (target module deleted) | **Partial replacement + GAP -> `REM-08`:** `routers/machines.py:verify_hmac` is covered by `tests/test_agent.py` (missing/malformed/invalid/valid `X-Rialu-Sig`). However, `routers/agents.py:_verify_agent_sig` (`POST /api/agents/{agent_id}/event`) has **zero test coverage** with `RIALU_AGENT_KEY` set (`sha256=<hex>`, legacy raw `<hex>`, missing `403`, invalid `403`). Mapped to `REM-08` (no product fix here). Receipt durability/hash-chaining mapped to `REM-07`. |
| `test_handle_line_init` | Parse retired CC stream-json `system/init` line | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |
| `test_handle_line_text` | Parse retired CC stream-json `assistant/text` block | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |
| `test_handle_line_tool_use` | Parse retired CC stream-json `tool_use` block | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |
| `test_handle_line_result` | Parse retired CC stream-json `result` cost line | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |
| `test_handle_line_invalid_json` | Ignore malformed JSON in retired parser | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |
| `test_handle_line_empty_text` | Ignore whitespace-only text in retired parser | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |
| `test_handle_line_mixed_content` | Parse mixed text + tool_use in retired parser | **Retired** (target module deleted) | Dead code (`agent/cc_wrapper.py` deleted). |

---

## Part 2 — `tests/test_usage.py` (6 Original Preserved + 1 Ported Guard + 3 New Boundary Tests = 10 Tests)

| Test ID (`tests/test_usage.py`) | Status Before (`39ef5379`) | Status After (`a191b2e9`) | Original Assertion / Intent | Post-Repair Change & Intent Verification |
| --- | --- | --- | --- | --- |
| `test_import_csv` | PASS | **PASS** | `POST /api/usage/import` returns `200`, `rows_imported == 3` | Uses dynamic UTC `_csv_data()`; **all assertions preserved verbatim**. |
| `test_import_csv_upserts` | **FAIL** (`0 == 2`) | **PASS** | Re-importing identical CSV upserts without duplicating dates (`len == 2`) | Uses dynamic UTC `_csv_data()`; **assertion preserved verbatim**. |
| `test_usage_summary` | **FAIL** (`0 == 350000`) | **PASS** | `month_input_tokens == 350000`, `month_output_tokens == 17000`, `month_cost_eur > 0`, `month_web_searches == 15` | Uses dynamic UTC `_csv_data()` (2 distinct dates within current month & 30d window); **all 4 numeric assertions preserved verbatim**. |
| `test_usage_by_model` | **FAIL** (empty set) | **PASS** | Both `claude-sonnet-4-20250514` and `claude-haiku-4-5-20251001` present | Uses dynamic UTC `_csv_data()`; **all assertions preserved verbatim**. |
| `test_usage_by_key` | **FAIL** (empty set) | **PASS** | Both `test-key` and `other-key` present | Uses dynamic UTC `_csv_data()`; **all assertions preserved verbatim**. |
| `test_usage_daily` | **FAIL** (empty list) | **PASS** | Both distinct fixture dates appear in `/api/usage/daily?days=30` | Asserts `d1 in dates` and `d2 in dates` matching dynamic `_csv_data()`; **intent preserved**. |
| `test_usage_excludes_stale_rows_outside_window` | *(new from `746de12f`)* | **PASS** | Guard against silent window relaxation: stale `2020-01-15` imports (`rows_imported == 1`) but is excluded from `/daily?days=30` (`[]`) and `/summary` (`month_input_tokens == 0`) | **Ported verbatim** from C001-B (`746de12f`). |
| `test_usage_exact_window_boundary` | *(added in `a191b2e9`)* | **PASS** | Exact 30-day inclusive boundary (`today_utc - 30d` included) vs 31-day exclusion (`today_utc - 31d` excluded) across `/daily?days=30`, `/by-key?days=30`, `/by-model?days=30` | **New focused boundary guard** verifying G1/G3 window semantics without mocking SQLite. |
| `test_window_dates_boundaries` | *(added in `a191b2e9`)* | **PASS** | Verifies `_window_dates(ref)` produces 2 distinct dates satisfying SQLite `date(ref, 'start of month')` and `date(ref, '-30 days')` across 11 month-start, month-end, leap-day, and year-boundary dates | **New focused boundary guard** verifying G1 month/year/leap-day invariants. |
| `test_window_dates_uses_utc_not_local_tz` | *(added in `a191b2e9`)* | **PASS** | Verifies `_window_dates()` uses UTC matching SQLite `date('now')` under `TZ=Pacific/Kiritimati` (UTC+14), `TZ=Pacific/Honolulu` (UTC-10), and `TZ=UTC` | **New focused UTC boundary guard** verifying G1 timezone safety. |

---

## Part 3 — `tests/test_export.py` (10 Original Preserved + 1 New Boundary Test = 11 Tests)

| Test ID (`tests/test_export.py`) | Status Before (`39ef5379`) | Status After (`a191b2e9`) | Original Assertion / Intent | Post-Repair Change & Intent Verification |
| --- | --- | --- | --- | --- |
| `test_export_projects_empty` | PASS | **PASS** | Empty projects CSV returns `200`, `text/csv` | Unchanged. |
| `test_export_projects_with_data` | PASS | **PASS** | Exported project row preserves `name`, `status`, `id`, `created_at` | Unchanged. |
| `test_export_worklog_empty` | PASS | **PASS** | Empty worklog CSV returns `200` | Unchanged. |
| `test_export_worklog_with_data` | PASS | **PASS** | Uses `date('now')`; verifies `project`, `minutes`, `lines_added` | Unchanged (existing reference pattern). |
| `test_export_budget_empty` | PASS | **PASS** | Empty budget CSV returns `200` | Unchanged. |
| `test_export_budget_with_data` | PASS | **PASS** | Exported budget row preserves `platform`, `cost_eur` | Unchanged. |
| `test_export_usage_empty` | PASS | **PASS** | Empty usage CSV returns `200` | Unchanged. |
| `test_export_usage_with_data` | **FAIL** (`0 == 1`) | **PASS** | Exported usage row has `len == 1`, `model == "claude-sonnet-4-6"`, `input_tokens == "50000"` | Replaced hardcoded `'2026-03-24'` with SQLite `date('now')` (matching `test_export_worklog_with_data`); **all assertions preserved verbatim**. |
| `test_export_usage_excludes_stale_rows_outside_window` | *(added in `a191b2e9`)* | **PASS** | Exact 90-day inclusive boundary (`date('now', '-90 days')` included) vs 91-day exclusion (`date('now', '-91 days')` excluded) in `/api/export/usage.csv` | **New focused boundary & outside-window guard** verifying G1/G3. |
| `test_export_sentinel_no_key` | PASS | **PASS** | Missing Sentinel env vars degrade gracefully to `200` empty CSV | Unchanged. |
| `test_csv_content_disposition` | PASS | **PASS** | `Content-Disposition` includes `rialu-projects.csv` | Unchanged. |

---

## Part 4 — Reference-Only `tests/commercial/test_c001b_authority_boundaries.py` at `746de12f` (11 Tests -> NOT Ported)

All 11 tests below remain reference evidence at `746de12f` only. None were imported into `integration/c001-b-r1`.

| C001-B Test ID (`746de12f`) | Mapped v2 Acceptance Owner (`RIALU-000` @ `3439ae5c` / `RIALU-000-R1` @ `41656eb7`) | Duplication / Policy Conflict Identified | Disposition |
| --- | --- | --- | --- |
| `test_happy_path_propose_authorise_claim_execute_once` | `RIALU-000-R1` G1 + `tests/v2/test_policy_contract.py::test_allowed_scoped_read_and_held_proposal_and_approved_dispatch_and_replay_denied` | Duplicates dispatch lifecycle with competing 6-role/12-action model and `cryptography` Ed25519 dependency | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_compromised_view_plane_cannot_authorise_claim_execute_or_stop` | `RIALU-000-R1` G1/G4 + `test_simulated_full_hosted_compromise_cannot_execute_or_administer`, `test_spoofed_owner_claims_in_hosted_data_ignored` | Duplicates P08 compromise check using `view_plane` instead of v2 `hosted_service` role | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_duplicate_and_replayed_grant_denied_across_restart` | `RIALU-000-R1` G1/G2 + `test_allowed_scoped_read_and_held_proposal_and_approved_dispatch_and_replay_denied` | Duplicates single-use replay denial with embedded SQLite store instead of `tools/v2_policy/store.py` | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_concurrent_claim_race_yields_single_winner` | `RIALU-000-R1` G3 (real barrier-synchronised contention) | Reference pattern for G3; must live in `tests/v2/` against `tools/v2_policy/`, not a competing controller | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_wrong_worker_recipient_and_wrong_workload_mutation_denied` | `RIALU-000-R1` G1 + `test_any_material_edit_invalidates_approval`, `test_tampered_grant_digest_denied`, `test_device_auth_edge_cases_and_individual_worker_quarantine_and_grant_mismatches` | Duplicates material-mutation & target-binding checks on reduced binding schema | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_absent_timire_claim_denied_even_with_valid_grant` | `RIALU-000-R1` G1 (require Timire claim at worker) | Owned by `RIALU-000-R1` G1 against `tools/v2_policy/` | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_expired_grant_and_stale_auth_state_fail_closed` | `RIALU-000-R1` G5 + `test_deny_expired_grant_and_wrong_project`, `test_revoked_or_lost_device_and_stale_auth_state_fail_closed` | **Direct policy conflicts:** uses `max_auth_staleness_s=300` (v2 R1 requires **`60s`**) and `now > expires_at` (v2 R1 requires **deny at expiry `>=`**); omits `30s` revocation propagation target & clock rollback | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_revoked_device_and_revoked_grant_between_claim_and_execute` | `RIALU-000-R1` G1/G2/G5 + `test_revoked_or_lost_device_and_stale_auth_state_fail_closed` | Duplicates revocation-between-stages check under conflicting `300s` staleness model | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_host_unavailable_emergency_lockdown_quarantine_and_scoped_recovery` | `RIALU-000-R1` G4 + `test_two_owner_devices_absent_hosted_and_scheduler_disconnected_worker_and_recovery` | Duplicates emergency recovery using non-v2 action names (`resume_worker`, `release_lockdown` vs v2 `resume`) and omits local safety interlock & 47h run check | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_least_privilege_worker_scopes_and_cross_org_denied` | `RIALU-000-R1` G1/G5 + `test_every_matrix_role_exercised_allowed_and_denied`, `test_deny_expired_grant_and_wrong_project` | Duplicates cross-project & worker-identity binding; cross-org denial is a security control only (multi-tenant SaaS deferred per `parallel-engineering.md`) | **`DO_NOT_PORT_REFERENCE_ONLY`** |
| `test_backup_restore_preserves_receipt_chain_and_replay_denial` | `REM-07` (`RIALU-007` / `RIALU-010`) + `RIALU-000-R1` G2 (durable audit continuity) | Reference pattern for backup/restore receipt continuity; owned by `REM-07` / `RIALU-007` / `RIALU-010`, not a competing authority engine | **`DO_NOT_PORT_REFERENCE_ONLY`** |

---

## Part 5 — Suite Count Reconciliation Summary

| Metric | Count | Exact Derivation |
| --- | ---: | --- |
| Pre-edit baseline (`39ef5379`, filtered `--ignore=tests/test_cc_wrapper.py`) | **408** | 402 passed + 6 failed (`test_usage.py`: 5, `test_export.py`: 1); 1 collection error if unfiltered (`test_cc_wrapper.py`, 12 orphaned tests never collected) |
| C001-B repaired (`746de12f`, unfiltered) | **420** | `408` (6 repaired) `+ 1` (`test_usage.py` stale guard) `+ 11` (`tests/commercial/test_c001b_authority_boundaries.py`) |
| `integration/c001-b-r1` candidate (`a191b2e9`, unfiltered) | **413** | `408` (6 repaired) `+ 1` (`test_usage.py` stale guard) `+ 3` (`test_usage.py` calendar/UTC/exact-30d boundary guards) `+ 1` (`test_export.py` 90/91d outside-window guard) = `420 - 11 + 4` |
| Existing v2 contract suite (`41656eb7` `tests/v2/`, read-only reference run) | **37** | `37 passed, 0 failed, 0 skipped` (`tests/v2/test_policy_contract.py`) |
