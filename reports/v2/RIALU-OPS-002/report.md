# RIALU-OPS-002 — Operational Security & Boundary Remediation Report

**Date (UTC):** 2027-01-02  
**Verdict:** `PASS_ENGINEERING_BOUNDED_OPS_REMEDIATION` *(offline CPU-only disposable OPS remediation ONLY; NOT owner acceptance, NOT combined Wave 13 clearance, NOT live provider/auth/dispatch/migration/production/`main` authority)*  
**Owner Review:** `PENDING` · **Independent Non-Author Rerun on Combined Wave 13 Tip:** `REQUIRED`  
**Brief:** [briefs/RIALU-OPS-002.md](../../../briefs/RIALU-OPS-002.md) (`Status: done`)  
**Authority:** [docs/v2/wave13-execution.md](../../../docs/v2/wave13-execution.md)  
**Host:** `poppy` (CPU-only Linux; 24 cores, 62 GiB RAM / 58 GiB available, 2.3 TiB disk available, load `0.26, 0.15, 0.10`)  
**Runtime:** Python `3.12.3`, pytest `9.2.0`, Playwright Chromium `160.0.8195.19` (`/tmp/rialu-w12-integration-001-venv/bin/python`)  
**Execution Environment:** `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1` with `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB`, `RIALU_OPS_PREVIEW_DB`, `RIALU_002_DB` unset  
**Execution Branch:** `dev/v2.0-rialu-ops-002`  
**Isolated Worktree:** `/home/Projects/rialu-wt-ops-002` *(all 13 sibling worktrees verified clean with `0` modified files before and after execution)*  
**Exact Tested Commit:** `c0a42556a6637f3197370a15d4bbecce1c12dbc8` (tree `8ca17f933ae138d203130d4fd5763d5d976e4e16`)  
**Post-Test Drift:** Report deliverables (`reports/v2/RIALU-OPS-002/*`) and brief status (`briefs/RIALU-OPS-002.md`) ONLY — zero source or test changes after `c0a42556`.  
**Companion Artifacts:** [finding-matrix.md](finding-matrix.md) · [summary.json](summary.json) · [test-manifest.txt](test-manifest.txt) · [conformance-vectors.json](conformance-vectors.json)

---

## 1. G0 — Preflight, Pin Verification, Baseline Reproduction & Narrow Ownership Plan

### 1.1 Pinned Input Verification & Merge Accounting
- **Registration ref:** `origin/dev/v2.0-wave13-spec` = `74d5801c18d4e26fc3887a842ba79a1f10c47692` (tree `d5ff570a01d1a9ef1e58a8684d5c9ef60899bce1`) — verified exact.
- **W12 composition merge (`--no-ff`):** merged `1be7cec24ee45deec966194b55c534f53c6d5fe5` (tested `c91824a0d9dcbfb7068138a1f86953a855c4daed`, tree `15ad8e156cfdfe7d68f1a239ba29fb71ce56a911`) -> merge commit `5127136894015c552b2112466dd61ca9c994feea` (tree `564105c720cd66fe0f58bcc33e7a3d93828b8cf9`), **`0` conflicts**.
- **Independent review blob import:** imported `tests/w12_coder_review/*` (5 files) directly from pinned `RIALU-CODER-002` commit `b38269d6db4571f0b457f7196728d1ef5c0fd8d1` (tested `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac`, tree `c0692a1da7f9cf56cfb9348c637341a6c3f4cdad`) without merging unrelated branches; all 5 SHA-256 digests and Git blob SHAs preserved verbatim (see [finding-matrix.md](finding-matrix.md)).

### 1.2 Historical Baseline Reproduction (Pre-Fix)
- **Pinned `RIALU-OPS-001` (`db732d0c`, read-only via `PYTHONPATH=/home/Projects/rialu-wt-ops-001:.`):** `tests/w12_coder_review/red_findings_ops_review.py` reproduced **`7/7` FAILED** (3 `OPS-REV-01`, 1 `OPS-REV-02`, 1 `OPS-REV-03`, 1 `OPS-REV-04`, 1 `CODER-REV-06`).
- **Merged W12 composition (`1be7cec`):** `red_findings_ops_review.py` reproduced the exact same **`7/7` FAILED** (`0` previously resolved), `red_findings_coder_review.py` reproduced **`17/17` FAILED** (all Iris-owned), and `ops_ledger_green_verification.py` + `test_coder_independent_regression.py` passed **`11/11`**.

### 1.3 Narrow Ownership Plan & Zero Drift on Protected Paths
- **Owned & modified:** `v2_ops_preview/{contracts.py,adapter_seam.py,ledger.py,backend.py,app.py,vectors.py}`, `v2_ops_integration/{composition.py,coder_bridge.py,scope.py,app.py}`, `tests/ops_preview/{test_edge_cases_and_injection.py,test_scope_idor_and_boundaries.py,test_ops_002_remediation_and_interop.py}`, `reports/v2/RIALU-OPS-002/*`, `briefs/RIALU-OPS-002.md`.
- **Zero drift (`git diff --exit-code 1be7cec -- ...` = 0 bytes):** `v2_coder_preview/`, `tests/coder_preview/`, `ux/`, `tests/ux_006/`, `tests/ux_006_ops/`, `v2_records/`, `v2_ideas/`, `v2_observations/`, `v2_workspace/`, `main.py`, `db.py`, `routers/`, `mcp_server.py`, `ws_hub.py`, `poller.py`.
- **Exact hash preservation:** all 5 files under `tests/w12_coder_review/` unchanged.

---

## 2. G1 — Remediation of `OPS-REV-01` through `OPS-REV-04`

1. **`OPS-REV-01` (High — Proposal-Only Hosted Assistant):**
   - `v2_ops_preview/contracts.py`: defined `OWNER_ONLY_REVIEW_DISPOSITIONS = REVIEW_DISPOSITIONS`.
   - `v2_ops_preview/backend.py::handle_post_review_intent`: enforces `scope.can_record_demo_decision` before any ledger mutation for **all 7 dispositions** (`accept_bounded`, `decline`, `retain_block`, `reopen`, `follow_on`, `request_revision`, `defer`), returning `403 OpsPreviewAccessDeniedError` with zero ledger mutation, zero revision increment, and zero `attention_count` change. Assistants propose via held `POST /work-intents` or `POST /drafts` only.
   - `v2_ops_integration/ux002_adapter.py` (`resolve_brief_follow_on`) inherits the owner-only `follow_on` refusal (`403`), and `v2_ops_integration/composition.py::post_p04a_review` enforces `scope.can_record_demo_decision` (`403` for non-owners).
2. **`OPS-REV-02` (Medium — Symmetric Programme Scope Enforcement):**
   - `v2_ops_preview/ledger.py`: added `programme_uid` columns to disposable preview tables (`ops_preview_brief_state`, `ops_preview_decision_events`, `ops_preview_work_intents`, `ops_preview_session_intents`, `ops_preview_drafts`) and enforced both `allowed_classifications` and `allowed_programme_uids` on `list_decision_events()`, `list_work_intents()` (also scoping unassigned intents to owner/creator), and `list_session_intents()`. Added `find_receipt_raw()`.
   - `v2_ops_preview/backend.py` & `app.py`, `v2_ops_integration/composition.py` & `app.py`: propagated `allowed_programmes` across `handle_get_brief_detail`, `handle_get_sessions`, `handle_get_decisions`, `handle_get_decisions_export` (also verifying parent project classification), `composition.get_sessions()` (`work_intents`), and added scoped `GET /receipts/<receipt_uid>` / `GET /api/ops/receipts/<receipt_uid>` with `403` cross-programme IDOR denial.
3. **`OPS-REV-03` (Medium — Typed Allowlisted Command Plan & `stdin` Prompt Delivery):**
   - `v2_ops_preview/adapter_seam.py`: replaced `stage_safe_argv()` with typed allowlisted `StagedCommandPlan` (`prompt_delivery="stdin"`, `prompt_sha256`, `prompt_length`; raw instruction never embedded in `argv` or public dict). Retains explicit permission flags on **both `start` and `resume`** (`--sandbox` + `--json` on Codex, `--permission-mode` + `--output-format stream-json --verbose` on Claude, `--approval-mode` + `--output-format stream-json` on AGY; MCode resume denied). Strictly validates `native_session_ref` & `worktree_ref` (blocking `--last`, `-c`, `--continue`, `--latest`, `last`, `latest`, flag prefixes, `..`, `/`, `\`, whitespace) and enforces an empty default `extra_flags` allowlist blocking `--full-auto`, `=value` variants, and split-token approval overrides.
   - `v2_ops_integration/coder_bridge.py::plan_work()`: added fail-closed OPS-side transport defense-in-depth validating `worktree_ref`, `native_session_ref`, canonical `wrk_<flower>`, and `extra_flags` before delegating to `v2_coder_preview`.
   - `v2_ops_preview/contracts.py`: tightened `_SECRET_VALUE_PATTERNS` to also reject `Authorization: Basic`, `Cookie:`/`Set-Cookie:`, and URL userinfo (`https://user:pass@host`) while avoiding false positives on words like `skip-permissions`.
4. **`OPS-REV-04` (Low — Strict `bool`/Type Validation & Cross-Actor Draft Conflicts):**
   - `v2_ops_preview/contracts.py` & `backend.py`: added `validate_positive_int_strict()` rejecting `bool`, `str`, `float`, `<= 0` on `expected_generation` (`400`, zero mutation) plus strict string validation for `expected_*` / `target_*` params.
   - `v2_ops_preview/ledger.py`: hardened `save_draft()` and `cancel_draft()` to raise `403 OpsPreviewAccessDeniedError` on cross-actor `draft_uid` conflicts with zero mutation (never false `201`).

---

## 3. G2 — OPS Side of `CODER-REV-06` & Conformance Vectors

- **Canonical worker UIDs (`wrk_<flower>`):** `validate_canonical_worker_uid()` accepts only canonical `CANONICAL_WORKER_UIDS` (`wrk_daisy`..`wrk_tulip`) and rejects legacy `worker-poppy-01` (`400`) without weakening contract checks.
- **Credential reference capability & holds:** aligned `CODER_MANIFESTS[coder]["auth_methods"]` across all 4 coders (`agy`, `codex`, `claude`, `mcode`) to `["provider_account", "vault_reference"]` with explicit `credential_reference_policy` (`auto_billing_fallback_allowed=False`, `hold_until_qualified=True`). `POST /auth-intents` supports explicit `taisce_ref` alongside `account_ref`, emits `challenge_uid` + `real_login_url_or_code_omitted: true` + `credential_reference_hold`, and always remains `status="held"`, `authority_conferred=0`.
- **Uncertain state & capability shapes:** added `"unknown_uncertain"` to `FAKE_EXECUTOR_STATES`, `CODER_MANIFESTS[coder]["structured_events"]`, and `FakeExecutorAdapter.build_sanitized_event_stream()`; preserved `"unknown_uncertain"` in `v2_ops_integration/composition.py::run_fake_executor_event()`; added structured `capabilities`, `permission_profiles`, `prompt_delivery_mode="stdin"`, and `real_qualification="NOT_RUN"` to `CODER_MANIFESTS`.
- **Session handoff & idempotency:** `POST /session-intents` `handoff` emits both `linked_intent_uid` and structured `handoff_session` (`native_session_ref: null`, `original_session_preserved: true`) and includes `target_worktree_ref`, `target_account_ref`, `expected_account_ref`, and `permission_profile` in the idempotency digest.
- **Owner-neutral conformance vectors:** published **37** deterministic vectors (**28** OPS HTTP vectors + **9** W12 integration vectors) in [conformance-vectors.json](conformance-vectors.json) covering authorized & denied paths.
- **Explicit Iris Dependency (`RIALU-CODER-003`):** `tests/w12_coder_review/red_findings_ops_review.py::test_red_cross_track_coder_ops_worker_uid_auth_methods_and_state_enum_parity` remains **1 failed (blocked on Iris)** solely on assertion #1 because untouched `v2_coder_preview/vectors.py::build_synthetic_workers()` still emits `worker-iris-01`, `worker-lava-01`, `worker-poppy-01`, `worker-rose-01`. Assertions #2–#4 (`vault_reference` parity across all 4 coders, `unknown_uncertain` presence, and `SESSION_STATES.issubset(set(FAKE_EXECUTOR_STATES))`) are verified GREEN.

---

## 4. G3 — Qualification Results (Exact Tested Commit `c0a42556`)

| Suite | Command | Exit | Passed | Failed | Skipped | Errors | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Applicable main pytest** | `pytest -v tests/ --ignore=tests/ux_006 --ignore=tests/ux_006_ops` | `0` | **881** | **0** | 0 | 0 | `809` W12 + `7` frozen `test_coder_independent_regression.py` + `65` new OPS-002 controls (`12` pre-existing warnings, `0` new) |
| **33 neutral invariants** | `pytest -v tests/r3_compare/r3_common_invariants_suite.py` | `0` | **33** | **0** | 0 | 0 | Unchanged |
| **W5 defect probe** | `pytest -v tests/w5_integration/known_defect_probes_red.py` | `0` | **1** | **0** | 0 | 0 | Unchanged |
| **UX-002 preview API unittest** | `python -m unittest discover -s tests/ux_006_ops -p "test_preview_api.py" -v` | `0` | **8** | **0** | 0 | 0 | Unchanged |
| **Frozen CODER-002 OPS green** | `pytest -v tests/w12_coder_review/ops_ledger_green_verification.py` | `0` | **4** | **0** | 0 | 0 | Unchanged frozen independent verification |
| **Applicable Unique Passing Union** | | | **927** | **0** | 0 | 0 | **100% green** |

### Explicit Frozen Review Probes (Unedited, Hash-Verified)
| Suite | Command | Exit | Passed | Failed | Classification |
| --- | --- | ---: | ---: | ---: | --- |
| **CODER-002 OPS/Cross-Track (7 probes)** | `pytest -v tests/w12_coder_review/red_findings_ops_review.py` | `1` | **6** | **1** | **6/6 OPS-owned probes GREEN unchanged**; 1 cross-track probe explicitly blocked on Iris (`v2_coder_preview` worker UIDs) |
| **CODER-002 Coder-Only (17 probes)** | `pytest -v tests/w12_coder_review/red_findings_coder_review.py` | `1` | **0** | **17** | Owned by Iris (`RIALU-CODER-003`); `v2_coder_preview/` untouched |

### Raw Unfiltered Collection & Separate Historical Frozen / Red Suites (Explicitly Preserved)
- **Raw unfiltered `pytest -q tests/`:** exits **`2`** (`1` collection error: `ImportError: cannot import name 'HeadlessChromeOpsSession' from 'cdp_client'`). Pre-existing `sys.modules['cdp_client']` collision between untouched `tests/ux_006/` and `tests/ux_006_ops/`, owned by Tulip (`RIALU-W13-INTEGRATION-001` / `RIALU-006-UX-003`); left untouched and not concealed.
- **Frozen Iris R3 cross-test** (`tests/r4_backfill/iris_frozen_r3_backfill_idempotency.py`): **`21 passed, 1 failed`** (preserved untouched).
- **W3 red defect probes** (`tests/w3_integration/known_defect_probes_red.py`): **`1 passed, 2 failed`** (preserved untouched).
- **R2 authority review red findings** (`tests/r2_review/red_findings_r2_review.py`): **`0 passed, 20 failed`** (preserved untouched; R5 not mounted).
- **COST prep desired invariants** (`tests/cost_prep/desired_invariants_red.py`): **`0 passed, 11 failed`** (preserved untouched).
- **Total unique executed nodeids recorded in [test-manifest.txt](test-manifest.txt):** **`1007`**.

### Preservation Invariants (All Verified PASS on `c0a42556`)
- v1 active schema (`init_db()`): **`23`** tables (`V1_ACTIVE_TABLES` exact)
- Opt-in v2 schema (`apply_v2_migrations()`): **`51`** tables + all **`6`** pinned migration checksums (`v1_baseline_029`, `v2_001`..`v2_005`) exact
- v1 FastAPI surface: **`87`** HTTP paths, **`5`** WS routes, **`7`** MCP tools, `0` preview mounts
- W12 A1/A2/A3 + 4 real headless Chromium E2E tests (`tests/w12_integration/test_browser_e2e.py`): **`17/17` PASS**
- AST import isolation across `v2_ops_preview/*.py` and `v2_ops_integration/*.py`: **PASS**

---

## 5. Limits & Stop for Owner Review

- **Offline Synthetic Bounded Remediation Only:** CPU-only disposable SQLite state; zero live dispatch, zero provider authentication, zero real CLI execution, zero R5 mount, zero production changes, zero `main` merge, zero Faire dependency.
- **Sequential Reconciliation Required:** Cross-track `CODER-REV-06` probe clearance requires combining this Poppy tip with Iris's remediated `RIALU-CODER-003` tip under owner direction, followed by an independent non-author rerun.
- **Stopped for Owner Review:** No automatic adoption or downstream merge performed.
