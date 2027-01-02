# RIALU-OPS-002 — Finding & 24-Probe Reconciliation Matrix

- **Tested Commit:** `c0a42556a6637f3197370a15d4bbecce1c12dbc8` (tree `8ca17f933ae138d203130d4fd5763d5d976e4e16`)
- **Pinned Review Input (`RIALU-CODER-002`):** `b38269d6db4571f0b457f7196728d1ef5c0fd8d1` (tested `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac`, tree `c0692a1da7f9cf56cfb9348c637341a6c3f4cdad`)
- **Historical OPS-001 Baseline:** `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64` (tree `2945e73c0139c08a72d9c456a6a3f68f9a8d48cb`)
- **Merged W12 Composition Base:** `1be7cec24ee45deec966194b55c534f53c6d5fe5` -> merge commit `5127136894015c552b2112466dd61ca9c994feea` (`0` conflicts)

---

## 1. Frozen Independent Test Preservation (SHA-256 & Git Blob Verified)

All 5 files in `tests/w12_coder_review/` were imported by exact pinned blob from `b38269d6db4571f0b457f7196728d1ef5c0fd8d1` with zero edits:

| File | Git Blob SHA | SHA-256 | Modified? |
| --- | --- | --- | --- |
| `tests/w12_coder_review/__init__.py` | `44d860cc8824f703cbd878923df6406f5588ffd6` | `10c68ea7aca66adcbdffd7210e1916223f04cbb6501e46a943a90163df68fb44` | No |
| `tests/w12_coder_review/ops_ledger_green_verification.py` | `6407e41a2dbec1df3c9f039aae94df01c68858d6` | `7b4b5e664471c2641922f2bb71c64e68ea6bb8d0e04c51e4909fd167e8dd594c` | No |
| `tests/w12_coder_review/red_findings_coder_review.py` | `e5ab05a9c47ba85701ea2e773ce53c4608bfac3e` | `e8c332b94e3add76ba8051eb1058d0e00a4d51ed3cde7b73e3e72fb0bfc9512b` | No |
| `tests/w12_coder_review/red_findings_ops_review.py` | `46c1516d361d179d46a27f3e88622f382ff5c97f` | `4f7666732badeb30c630e11b444bb3d00cfe278622aa2459d80bdab942807f70` | No |
| `tests/w12_coder_review/test_coder_independent_regression.py` | `a8c9bddb1d2db4f51ade8df39c51f7c962ff5e44` | `c6ddd3e68eb01b5d9672ea5afa1282d30e5b719282daa66682c3d662587f9270` | No |

---

## 2. Per-Finding Status Summary (OPS-Owned & Cross-Track)

| Finding ID | Severity | Owner | Baseline OPS-001 (`db732d0c`) | Baseline W12 (`1be7cec`) | Status on `c0a42556` | Remediation Summary |
| --- | --- | --- | --- | --- | --- | --- |
| **OPS-REV-01** | High | **Poppy** | RED (3/3 failed) | RED (3/3 failed) | **RESOLVED_OFFLINE (3/3 frozen probes GREEN)** | Enforced owner-only decision events across ALL 7 dispositions (`accept_bounded`, `decline`, `retain_block`, `reopen`, `follow_on`, `request_revision`, `defer`) in `v2_ops_preview/backend.py`, `v2_ops_integration/composition.py` (including P04a alert reviews), and `v2_ops_integration/ux002_adapter.py` (`resolve_brief_follow_on`). Assistant/restricted_contributor/viewer get `403` with zero state mutation or attention-count change; assistants propose via held `POST /work-intents` or `POST /drafts` only. |
| **OPS-REV-02** | Medium | **Poppy** | RED (1/1 failed) | RED (1/1 failed) | **RESOLVED_OFFLINE (1/1 frozen probe GREEN)** | Persisted `programme_uid` on `ops_preview_brief_state`, `ops_preview_decision_events`, `ops_preview_work_intents`, `ops_preview_session_intents`, and `ops_preview_drafts` inside the disposable preview ledger. Enforced both `allowed_classifications` and `allowed_programme_uids` symmetrically on `list_decision_events`, `list_work_intents`, `list_session_intents`, `handle_get_brief_detail`, `handle_get_sessions`, `handle_get_decisions`, `handle_get_decisions_export`, new scoped `GET /receipts/<uid>` / `GET /api/ops/receipts/<uid>`, and `v2_ops_integration/composition.py::get_sessions()`. |
| **OPS-REV-03** | Medium | **Poppy** | RED (1/1 failed) | RED (1/1 failed) | **RESOLVED_OFFLINE (1/1 frozen probe GREEN)** | Replaced `stage_safe_argv()` with typed allowlisted `StagedCommandPlan` (`v2_ops_preview/adapter_seam.py`): strict `stdin`-only prompt delivery (`prompt_sha256` + `prompt_length`, zero prompt in `argv` or public dict), explicit permission profile retention on BOTH `start` and `resume` (`--sandbox` on Codex, `--permission-mode`/`--output-format stream-json --verbose` on Claude, `--approval-mode`/`--output-format stream-json` on AGY; MCode resume denied), strict opaque validation of `native_session_ref` & `worktree_ref` (rejecting `--last`, `-c`, `--continue`, `--latest`, `last`, `latest`, path traversal), empty default `extra_flags` allowlist blocking `--full-auto` / `=value` / split-token overrides, plus defense-in-depth inside `v2_ops_integration/coder_bridge.py::plan_work()`. |
| **OPS-REV-04** | Low | **Poppy** | RED (1/1 failed) | RED (1/1 failed) | **RESOLVED_OFFLINE (1/1 frozen probe GREEN)** | Added strict `validate_positive_int_strict()` rejecting `bool`, `str`, `float`, `<=0` on `expected_generation` (`400`, zero mutation) plus strict string-type checks on optional `expected_*` / `target_*` params. Hardened `save_draft()` and `cancel_draft()` in `v2_ops_preview/ledger.py` to raise `403 OpsPreviewAccessDeniedError` on cross-actor `draft_uid` attempts with zero mutation (never false `201`). |
| **CODER-REV-06** | Medium | **Poppy (OPS side) + Iris (CODER side)** | RED (1/1 failed) | RED (1/1 failed) | **OPS_SIDE_RESOLVED / CROSS_TRACK_BLOCKED_ON_IRIS** | **OPS side complete:** canonical `wrk_<flower>` validation rejecting legacy `worker-poppy-01` (`400`); `vault_reference` parity across all 4 coders (`agy`, `codex`, `claude`, `mcode`) with explicit `taisce_ref` validation and credential-reference hold (`auto_billing_fallback_allowed=False`); `stdin` prompt transport; `unknown_uncertain` added to `FAKE_EXECUTOR_STATES`, `CODER_MANIFESTS`, `FakeExecutorAdapter`, and preserved in `v2_ops_integration/composition.py`; structured capability shapes; `handoff_session` + `linked_intent_uid` + expanded idempotency digest on `POST /session-intents`. **Blocked on Iris (`RIALU-CODER-003`):** frozen probe assertion #1 still fails because untouched `v2_coder_preview/vectors.py::build_synthetic_workers()` emits legacy `worker-poppy-01`..`worker-rose-01` instead of `wrk_<flower>`. Independent rerun on combined Wave 13 tip required. |

---

## 3. Complete 24-Probe Mapping Table (`tests/w12_coder_review/`)

### 3.1 OPS & Cross-Track Probes (7 Probes — `tests/w12_coder_review/red_findings_ops_review.py`)

| # | Finding | Probe NodeID | Owner | OPS-001 (`db732d0c`) | W12 (`1be7cec`) | OPS-002 (`c0a42556`) | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | OPS-REV-01 | `red_findings_ops_review.py::test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision[decline]` | Poppy | FAILED | FAILED | **PASSED** | Unchanged frozen probe |
| 2 | OPS-REV-01 | `red_findings_ops_review.py::test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision[retain_block]` | Poppy | FAILED | FAILED | **PASSED** | Unchanged frozen probe |
| 3 | OPS-REV-01 | `red_findings_ops_review.py::test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision[reopen]` | Poppy | FAILED | FAILED | **PASSED** | Unchanged frozen probe |
| 4 | OPS-REV-02 | `red_findings_ops_review.py::test_red_ops_rev_02_viewer_decisions_and_work_intents_enforce_allowed_programmes` | Poppy | FAILED | FAILED | **PASSED** | Unchanged frozen probe |
| 5 | OPS-REV-03 | `red_findings_ops_review.py::test_red_ops_rev_03_stage_safe_argv_separates_prompt_and_blocks_bypass_flags` | Poppy | FAILED | FAILED | **PASSED** | Unchanged frozen probe |
| 6 | OPS-REV-04 | `red_findings_ops_review.py::test_red_ops_rev_04_expected_generation_rejects_boolean` | Poppy | FAILED | FAILED | **PASSED** | Unchanged frozen probe |
| 7 | CODER-REV-06 | `red_findings_ops_review.py::test_red_cross_track_coder_ops_worker_uid_auth_methods_and_state_enum_parity` | Poppy + Iris | FAILED | FAILED | **FAILED (BLOCKED ON IRIS)** | OPS assertions (#2 `vault_reference` parity, #3 `unknown_uncertain`, #4 `SESSION_STATES` subset) verified GREEN in `test_ops_002_remediation_and_interop.py`; assertion #1 blocked on untouched `v2_coder_preview/vectors.py::build_synthetic_workers()` emitting `worker-*-01` instead of `wrk_<flower>`. |

### 3.2 Coder-Only Probes (17 Probes — `tests/w12_coder_review/red_findings_coder_review.py`, Owned by Iris)

Zero edits were made to `v2_coder_preview/`. All 17 probes remain RED on `c0a42556` and are owned by Iris (`RIALU-CODER-003`):

| # | Finding | Probe NodeID | Owner | W12 (`1be7cec`) | OPS-002 (`c0a42556`) |
| ---: | --- | --- | --- | --- | --- |
| 8 | CODER-REV-01 | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[codex-worker-poppy-01-provider_account-malicious_flags0]` | Iris | FAILED | FAILED (out of Poppy scope) |
| 9 | CODER-REV-01 | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[codex-worker-poppy-01-provider_account-malicious_flags1]` | Iris | FAILED | FAILED (out of Poppy scope) |
| 10 | CODER-REV-01 | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[claude-worker-iris-01-vault_reference-malicious_flags2]` | Iris | FAILED | FAILED (out of Poppy scope) |
| 11 | CODER-REV-01 | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[agy-worker-poppy-01-provider_account-malicious_flags3]` | Iris | FAILED | FAILED (out of Poppy scope) |
| 12 | CODER-REV-01 | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[claude-worker-iris-01-vault_reference-malicious_flags4]` | Iris | FAILED | FAILED (out of Poppy scope) |
| 13 | CODER-REV-01 | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[mcode-worker-poppy-01-provider_account-malicious_flags5]` | Iris | FAILED | FAILED (out of Poppy scope) |
| 14 | CODER-REV-02 | `red_findings_coder_review.py::test_red_coder_rev_02_control_events_not_dropped_when_stdout_buffer_fills` | Iris | FAILED | FAILED (out of Poppy scope) |
| 15 | CODER-REV-03 | `red_findings_coder_review.py::test_red_coder_rev_03a_path_traversal_in_worktree_ref_rejected` | Iris | FAILED | FAILED (out of Poppy scope) |
| 16 | CODER-REV-03 | `red_findings_coder_review.py::test_red_coder_rev_03b_session_intent_idempotency_includes_worktree_and_account` | Iris | FAILED | FAILED (out of Poppy scope) |
| 17 | CODER-REV-03 | `red_findings_coder_review.py::test_red_coder_rev_03c_resume_enforces_worktree_and_generation_binding` | Iris | FAILED | FAILED (out of Poppy scope) |
| 18 | CODER-REV-04 | `red_findings_coder_review.py::test_red_coder_rev_04a_run_demo_turn_must_refuse_unauthenticated_and_mismatched_plan` | Iris | FAILED | FAILED (out of Poppy scope) |
| 19 | CODER-REV-04 | `red_findings_coder_review.py::test_red_coder_rev_04b_executor_retry_across_restart_and_plan_conflict` | Iris | FAILED | FAILED (out of Poppy scope) |
| 20 | CODER-REV-05 | `red_findings_coder_review.py::test_red_coder_rev_05a_denied_auth_request_must_not_clobber_verified_state` | Iris | FAILED | FAILED (out of Poppy scope) |
| 21 | CODER-REV-05 | `red_findings_coder_review.py::test_red_coder_rev_05b_secret_in_account_ref_and_basic_cookie_url_userinfo_redacted` | Iris | FAILED | FAILED (out of Poppy scope) |
| 22 | CODER-REV-06 | `red_findings_coder_review.py::test_red_coder_rev_06_sessions_projection_conforms_to_wave11_a2_and_capabilities` | Iris | FAILED | FAILED (out of Poppy scope) |
| 23 | CODER-REV-07 | `red_findings_coder_review.py::test_red_coder_rev_07a_live_permission_prompt_detected_without_waiting_for_eof` | Iris | FAILED | FAILED (out of Poppy scope) |
| 24 | CODER-REV-07 | `red_findings_coder_review.py::test_red_coder_rev_07b_provider_account_auth_rechecked_after_disconnect_reconnect` | Iris | FAILED | FAILED (out of Poppy scope) |
