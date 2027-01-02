# RIALU-W13-INTEGRATION-001 — Cross-Track Reconciliation & 24-Probe Blocker Matrix

**Date (UTC):** 2027-01-02  
**Preliminary Tested Commit:** `61deba1de313be42e643c95699be6a428bbc6cac` (tree `a7abd2016511cb24f252a968b0a5992512dc7d07`)  
**G4 Status:** `HELD` *(awaiting owner release of remote-verified corrected Poppy `RIALU-OPS-002` and Iris `RIALU-CODER-003` branches)*

---

## 1. TULIP-DELTA-D1..D10 Closure Matrix (Closed Directly Over Canonical W12 Backend)

| Delta ID | Endpoint / Surface | W13 Status | Verified Evidence |
| --- | --- | --- | --- |
| **TULIP-DELTA-D1** | `GET /api/ops/sessions` (A2) | **CLOSED** | `ux/rialu-006-ops/app.js` reads observed sessions strictly from `sessions` (`native_session_ref: null` preserved) and simulated sessions strictly from `simulated_sessions` (`simulated_mixed_into_real: false`). |
| **TULIP-DELTA-D2** | Scope transport (`X-Preview-Scope` & structured `scope`) | **CLOSED** | Client transmits `X-Preview-Scope` and reads canonical `scope.{selected, actor_id, actor_role, implicit_role_grant, can_record_demo_decision}`. |
| **TULIP-DELTA-D3** | `GET /api/ops/portfolio` | **CLOSED** | Client reads canonical `total_scoped_projects` (`172`/`171`), `attention_count` (`11`/`10`), `verdict`, `next_action`, `evidence_refs[].evidence_ref`, and `?programme_uid=&project_uid=&q=&view=`. |
| **TULIP-DELTA-D4** | `POST /api/ops/review-intents` (A1 / 403 / 400 / 409) | **CLOSED** | Client normalizes date input to strict ISO-8601 UTC (`YYYY-MM-DDT00:00:00Z`), handles `403`/`400`/`409`, and executes A1 append-only `reopen` with SQLite receipt verification. |
| **TULIP-DELTA-D5** | Atomic A3 follow-on (`POST /api/ops/review-intents`) | **CLOSED** | Follow-on drawer submits `disposition: "follow_on"` with `follow_on_intent` atomically to `/api/ops/review-intents`; cancel leaves brief in Action queue with `0` SQLite mutations. |
| **TULIP-DELTA-D6** | `POST /api/ops/auth-intents` (`WorkerAuthStateMachine`) | **CLOSED** | Auth drawer drives `request_challenge`, `simulate_verify`, `simulate_expire` with `provider_account` and `vault_reference` (`taisce://ref/...`) persisted in SQLite `ops_integ_worker_auth`. |
| **TULIP-DELTA-D7** | Canonical companion `/api/ops/*` paths | **CLOSED** | Direct calls to `/api/ops/portfolio/{briefs,projects}/*`, `/api/ops/workspace-bridge/{ideas,research,p04a}`, `/api/ops/sessions/*/simulate-event`, `/api/ops/incoming`, `/api/ops/export`. |
| **TULIP-DELTA-D8** | `GET /api/ops/workers` | **CLOSED** | Reads canonical `flower` (7 Firstlight glyphs), `policy_excluded`, `coder_matrix`, `coder_manifests`, and `planner_recommendation`. |
| **TULIP-DELTA-D9** | `GET /api/ops/decisions` | **CLOSED** | Reads canonical `decisions`, `work_intents`, `receipt_uid`, `linked_intent_uid`, and `recorded_at_utc` directly from SQLite ledger. |
| **TULIP-DELTA-D10** | Two-mode Command console + 8 System categories | **CLOSED** | All 8 System categories served via `/api/system/*` from Iris's real read-only `PortfolioReadService` injected through `IrisPortfolioReadModelProvider` (`PortfolioReadModelProvider` seam). |

---

## 2. Iris `RIALU-PORTFOLIO-001` & W12 Conformance Vectors Over Live HTTP

- **16/16 Iris Conformance Vectors (`v2_portfolio_read.conformance.build_conformance_vector_bundle`):** **PASS** over live HTTP (`/api/system/*`), including owner/assistant/restricted_contributor scoping, partial/zero coverage modes, historical archived view, canary project & brief IDOR `403`, invalid scope & view `400`, System overview, commits series, 7-flower Machines telemetry, unavailable Sentinel/Mnemos honest degradation, and 14/15 MCP reconciliation with `ainm-ay` separated and `ainm3` unevidenced + 421 conflict.
- **9/9 W12 Conformance Vectors (`v2_ops_integration.vectors.build_w12_conformance_vectors`):** **PASS** over live HTTP (`/api/ops/*`).
- **Iris MCP Reconciliation Model Adopted as Single Source:** `14` logical servers (`foxxe-mcp/fleet.toml@3e69120`), `15` evidenced deployments (`13` Fly + `1` local Timire systemd mesh `unprobeable_from_cloud` + `1` separated Ainm Sprite trial `dep_sprite_ainm-trial`), `6` legacy static entries (`routers/mcp_status.py`), `8` missing from legacy, `4` evidenced client aliases (`ainm`, `ainm-ay`, `Flyer`, `Eric`), `1` explicitly `unevidenced` alias candidate (`ainm3`, `deployment_id: null`, `counted_as_deployment: false`), `0` live probes.

---

## 3. G3 — 24 Frozen CODER-002 Security Probes (Explicitly Executed & Preserved RED)

Executed unmodified on exact tested commit `61deba1de313be42e643c95699be6a428bbc6cac` against immutable Wave 12 `v2_coder_preview/` and `v2_ops_preview/` base. **All 24 probes remain RED by design until G4 merges corrected Poppy and Iris tips.**

| # | Finding ID | Severity | Frozen Probe Node ID | G3 Result | Owning Remediation Lane |
| ---: | --- | --- | --- | --- | --- |
| 1 | `CODER-REV-01` | High | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[codex-...-flags0]` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 2 | `CODER-REV-01` | High | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[codex-...-flags1]` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 3 | `CODER-REV-01` | High | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[claude-...-flags2]` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 4 | `CODER-REV-01` | High | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[agy-...-flags3]` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 5 | `CODER-REV-01` | High | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[claude-...-flags4]` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 6 | `CODER-REV-01` | High | `red_findings_coder_review.py::test_red_coder_rev_01_extra_flags_cannot_escalate_profile_or_hijack_argv[mcode-...-flags5]` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 7 | `CODER-REV-02` | High | `red_findings_coder_review.py::test_red_coder_rev_02_control_events_not_dropped_when_stdout_buffer_fills` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/parser.py`) |
| 8 | `CODER-REV-03` | Medium | `red_findings_coder_review.py::test_red_coder_rev_03a_path_traversal_in_worktree_ref_rejected` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/planner.py`) |
| 9 | `CODER-REV-03` | Medium | `red_findings_coder_review.py::test_red_coder_rev_03b_session_intent_idempotency_includes_worktree_and_account` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/sessions.py`) |
| 10 | `CODER-REV-03` | Medium | `red_findings_coder_review.py::test_red_coder_rev_03c_resume_enforces_worktree_and_generation_binding` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/sessions.py`) |
| 11 | `CODER-REV-04` | Medium | `red_findings_coder_review.py::test_red_coder_rev_04a_run_demo_turn_must_refuse_unauthenticated_and_mismatched_plan` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/sessions.py`) |
| 12 | `CODER-REV-04` | Medium | `red_findings_coder_review.py::test_red_coder_rev_04b_executor_retry_across_restart_and_plan_conflict` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/fake_executor.py`) |
| 13 | `CODER-REV-05` | Medium | `red_findings_coder_review.py::test_red_coder_rev_05a_denied_auth_request_must_not_clobber_verified_state` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/auth.py`) |
| 14 | `CODER-REV-05` | Medium | `red_findings_coder_review.py::test_red_coder_rev_05b_secret_in_account_ref_and_basic_cookie_url_userinfo_redacted` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/redaction.py`) |
| 15 | `CODER-REV-06` | Medium | `red_findings_coder_review.py::test_red_coder_rev_06_sessions_projection_conforms_to_wave11_a2_and_capabilities` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/vectors.py`) |
| 16 | `CODER-REV-07` | Medium | `red_findings_coder_review.py::test_red_coder_rev_07a_live_permission_prompt_detected_without_waiting_for_eof` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/fake_executor.py`) |
| 17 | `CODER-REV-07` | Medium | `red_findings_coder_review.py::test_red_coder_rev_07b_provider_account_auth_rechecked_after_disconnect_reconnect` | **FAILED (RED)** | Iris (`RIALU-CODER-003` / `v2_coder_preview/auth.py`) |
| 18 | `OPS-REV-01` | High | `red_findings_ops_review.py::test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision[decline]` | **FAILED (RED)** | Poppy (`RIALU-OPS-002` / `v2_ops_preview/backend.py`) |
| 19 | `OPS-REV-01` | High | `red_findings_ops_review.py::test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision[retain_block]` | **FAILED (RED)** | Poppy (`RIALU-OPS-002` / `v2_ops_preview/backend.py`) |
| 20 | `OPS-REV-01` | High | `red_findings_ops_review.py::test_red_ops_rev_01_assistant_cannot_suppress_attention_or_reopen_owner_decision[reopen]` | **FAILED (RED)** | Poppy (`RIALU-OPS-002` / `v2_ops_preview/backend.py`) |
| 21 | `OPS-REV-02` | Medium | `red_findings_ops_review.py::test_red_ops_rev_02_viewer_decisions_and_work_intents_enforce_allowed_programmes` | **FAILED (RED)** | Poppy (`RIALU-OPS-002` / `v2_ops_preview/backend.py`) |
| 22 | `OPS-REV-03` | Medium | `red_findings_ops_review.py::test_red_ops_rev_03_stage_safe_argv_separates_prompt_and_blocks_bypass_flags` | **FAILED (RED)** | Poppy (`RIALU-OPS-002` / `v2_ops_preview/adapter_seam.py`) |
| 23 | `OPS-REV-04` | Low | `red_findings_ops_review.py::test_red_ops_rev_04_expected_generation_rejects_boolean` | **FAILED (RED)** | Poppy (`RIALU-OPS-002` / `v2_ops_preview/backend.py`) |
| 24 | `CODER-REV-06` | Medium | `red_findings_ops_review.py::test_red_cross_track_coder_ops_worker_uid_auth_methods_and_state_enum_parity` | **FAILED (RED)** | Poppy (`RIALU-OPS-002`) + Iris (`RIALU-CODER-003`) |

---

## 4. Requested Upstream Seam Patches (Not Edited in Tulip Lane)

| Owning Lane | File / Location | Observed Issue | W13 Integration Shim Handling |
| --- | --- | --- | --- |
| **Poppy (`RIALU-OPS-002`)** | `v2_ops_integration/composition.py:389` | `OpsIntegrationComposition.get_health()` references `self.coder_bridge.registry.manifest_sha256`, which raises `AttributeError` on `CoderManifestRegistry`. | `v2_w13_integration/app.py::_build_w13_health()` safely falls back to SHA-256 of `comp.coder_bridge.manifests_dict()` without touching `v2_ops_integration/`. |
| **Poppy (`RIALU-OPS-002`) + Iris (`RIALU-CODER-003`)** | `v2_ops_preview/` + `v2_coder_preview/` | All 24 frozen CODER-002 probes above (`CODER-REV-01..07`, `OPS-REV-01..04`). | Explicitly reproduced and preserved RED for G4 sequential reconciliation upon owner release. |
