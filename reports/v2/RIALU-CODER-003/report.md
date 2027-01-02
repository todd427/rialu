# RIALU-CODER-003 — Coder Planner, Session, and Authentication Remediation Report

- **Brief:** `briefs/RIALU-CODER-003.md`
- **Date (UTC):** `2027-01-02`
- **Host / Branch / Worktree:** `Iris` · `research/rialu-coder-003` · `/home/Projects/rialu-wt-coder-003`
- **Verdict:** **`PASS_ENGINEERING_BOUNDED_CANDIDATE`** *(offline CPU-only synthetic remediation; `authority_conferred=0`, `dispatch_performed=False`)*
- **Owner Review:** **`PENDING`** *(no automatic adoption; final independent non-author rerun required per `docs/v2/wave13-execution.md`)*
- **Real Provider / Live Pilot Execution:** **`NOT_RUN`** *(fake allowlisted sandbox executors only; zero real vendor binaries, logins, credentials, network calls, spend, or deployment)*

---

## 1. Gate Summary & Pinned Provenance

| Gate | Status | Evidence Summary |
|---|---|---|
| **G0 — Pin & Reproduce** | **PASS** | Verified host `Iris`, headroom (`24` CPUs, load `1.00`, `94Gi`/`125Gi` RAM available, `1.4T` disk free, `13/13` sibling worktrees clean), exact Wave 13 registration `origin/dev/v2.0-wave13-spec` (`74d5801c18d4e26fc3887a842ba79a1f10c47692`, tree `d5ff570a01d1a9ef1e58a8684d5c9ef60899bce1`). Merged exact W12 composition report tip `1be7cec24ee45deec966194b55c534f53c6d5fe5` via `--no-ff` with `0` conflicts (`d8177dafe8fd5d3a153d56bb8ee72b255f6735c9`). Imported frozen CODER-002 independent review tests by pinned blob from `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac` (`60cfa0f6a34b31af5193a59c2d70c91d75bed561`), verified all 5 SHA-256 digests unchanged, and reproduced `17/17 RED` coder probes on both original CODER-001 (`6246caf9`) and W12 composed candidate (`1be7cec2`). |
| **G1 — Correct CODER-REV-01..05 & 07** | **PASS** | Implemented strict typed per-provider extra-flag allowlist (`manifest.py`, `planner.py`), decoupled bounded display buffer from control-plane stream parsing (`parser.py`), hardened opaque identifier/worktree/generation validation + complete idempotency digest + exact resume binding (`planner.py`, `sessions.py`), enforced pre-launch auth freshness + exact plan/session binding + durable disposable SQLite attempt lease across restart (`sessions.py`, `fake_executor.py`), eliminated state mutation on denied auth + hardened secret-ref rejection and Basic/Cookie/Set-Cookie/URL-userinfo redaction (`auth.py`, `redaction.py`), replaced post-exit-only buffering with live streaming parse/redaction + immediate control-event short-circuiting and owned process-group cleanup (`fake_executor.py`), and required fresh simulated local observation on `provider_account` reconnect (`auth.py`). MCode headless resume remains `HELD_UNQUALIFIED`. |
| **G2 — CODER-REV-06 Interoperability** | **PASS** | Reconciled canonical Firstlight `wrk_<flower>` UIDs (with explicit legacy alias compatibility), aligned `vault_reference` capability declarations (`agy`/`mcode` unsupported; `codex`/`claude` supported), maintained stdin-only prompt transport, aligned `SESSION_STATES` to `ops-preview/0.1` (`timeout`/`unknown`), enforced Wave 11 A2 `sessions` (`[]` offline) vs `simulated_sessions` with contract-required `capabilities`, added `linked_intent_uid` on handoff, and published deterministic `conformance-vectors.json` (SHA-256 `5869ef4b5e5e107220930b7f3149a15725df58b5ca183f43bda66aa12a027337`) with explicit `ops_coordination_incompatibilities` for Poppy/Tulip. Zero edits to `v2_ops_preview/` or `v2_ops_integration/`. |
| **G3 — Qualification** | **PASS** | Tested exact implementation commit `50498bba79f424af060cc2d57c26ec2d3b7cf9c5` (tree `15f472f22f37e31381be3505461cc4d80f6d2070`): **`17/17` frozen coder probes GREEN unchanged**, **`7/7` frozen independent coder regression GREEN**, **`4/4` frozen OPS ledger green verification GREEN**, **`1/7` cross-track probe in `red_findings_ops_review.py` GREEN** (`6/7` OPS-owned probes recorded separately as RED for Poppy), **`42/42` `tests/coder_preview/` GREEN** (`32` baseline + `10` new hardening tests), **`66/66` combined coder suite GREEN** at **`90%` combined statement+branch coverage** (`2,197` statements, `694` branches), stdlib-only `/usr/bin/python3 -I` PASS, and **`822/822` full runnable repo suite GREEN** (excluding preexisting colliding UX/Playwright suites, with raw unfiltered collection errors explicitly reported). Zero post-test source/test drift. |

---

## 2. Exact Pinned Provenance & Hashes

| Artifact / Reference | Exact SHA / Hash | Notes |
|---|---|---|
| Wave 13 Registration (`origin/dev/v2.0-wave13-spec`) | `74d5801c18d4e26fc3887a842ba79a1f10c47692` | Tree `d5ff570a01d1a9ef1e58a8684d5c9ef60899bce1` |
| W12 Composition Report Tip (merged `--no-ff`) | `1be7cec24ee45deec966194b55c534f53c6d5fe5` | Tested `c91824a0d9dcbfb7068138a1f86953a855c4daed` (tree `15ad8e156cfdfe7d68f1a239ba29fb71ce56a911`) |
| W12 Merge Commit on This Branch | `d8177dafe8fd5d3a153d56bb8ee72b255f6735c9` | Tree `564105c720cd66fe0f58bcc33e7a3d93828b8cf9` (`0` conflicts) |
| CODER-002 Independent Review Pin | `b38269d6db4571f0b457f7196728d1ef5c0fd8d1` | Tested `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac` (tree `c0692a1da7f9cf56cfb9348c637341a6c3f4cdad`) |
| Pinned Frozen Blob Import Commit | `60cfa0f6a34b31af5193a59c2d70c91d75bed561` | Exact blob checkout of `tests/w12_coder_review/` |
| **Tested Implementation Commit (This Branch)** | **`50498bba79f424af060cc2d57c26ec2d3b7cf9c5`** | **Tree `15f472f22f37e31381be3505461cc4d80f6d2070` (`0` post-test source/test drift)** |
| Production `main` (unchanged) | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | Untouched |
| Immutable Coder Manifest SHA-256 | `a37671223a969e4ada05fc6de2e108b8333a1d31513386861e161af43191088d` | `ops-preview/0.1`, `real_qualification=NOT_RUN`, `real_execution_exposed=False` |
| Frozen `red_findings_coder_review.py` SHA-256 | `e8c332b94e3add76ba8051eb1058d0e00a4d51ed3cde7b73e3e72fb0bfc9512b` | Unchanged byte-for-byte from CODER-002 |
| Frozen `red_findings_ops_review.py` SHA-256 | `4f7666732badeb30c630e11b444bb3d00cfe278622aa2459d80bdab942807f70` | Unchanged byte-for-byte from CODER-002 |
| Frozen `test_coder_independent_regression.py` SHA-256 | `c6ddd3e68eb01b5d9672ea5afa1282d30e5b719282daa66682c3d662587f9270` | Unchanged byte-for-byte from CODER-002 |
| Frozen `ops_ledger_green_verification.py` SHA-256 | `7b4b5e664471c2641922f2bb71c64e68ea6bb8d0e04c51e4909fd167e8dd594c` | Unchanged byte-for-byte from CODER-002 |

---

## 3. Qualification Test Runs & Coverage (All Executed Under Isolated Env)

Common test environment:
`env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`

| Suite | Command | Result | Notes |
|---|---|---|---|
| **G0 Original CODER-001 Repro** | `pytest tests/w12_coder_review/red_findings_coder_review.py -v` (in isolated `git archive 6246caf9`) | `0 passed, 17 failed, 0 skipped` | Reproduced all 17 RED findings on original CODER-001 without touching sibling worktree |
| **G0 W12 Composed Baseline Repro** | `pytest tests/w12_coder_review/red_findings_coder_review.py -v` (on `60cfa0f6`) | `0 passed, 17 failed, 0 skipped` | Identical 17 RED coder probes; `red_findings_ops_review.py` `0 passed, 7 failed` |
| **G3 Frozen Coder Probes (Unchanged)** | `/tmp/rialu-001-r2-venv/bin/pytest tests/w12_coder_review/red_findings_coder_review.py -v` | **`17 passed, 0 failed, 0 skipped`** | `17/17 GREEN` (`0.11s`) with identical SHA-256 |
| **G3 Frozen OPS + Cross-Track Probes** | `/tmp/rialu-001-r2-venv/bin/pytest tests/w12_coder_review/red_findings_ops_review.py -v --tb=no` | **`1 passed, 6 failed, 0 skipped`** | Cross-track `CODER-REV-06` parity probe PASSED; 6 OPS-owned probes (`OPS-REV-01..04`) remain RED for Poppy |
| **G3 Frozen Independent Regression + OPS Green** | `/tmp/rialu-001-r2-venv/bin/pytest tests/w12_coder_review/test_coder_independent_regression.py tests/w12_coder_review/ops_ledger_green_verification.py -v` | **`11 passed, 0 failed, 0 skipped`** | `7/7` coder independent regression + `4/4` OPS ledger green |
| **G3 Scoped Coder Suite + Branch Coverage** | `/tmp/rialu-001-r2-venv/bin/pytest tests/coder_preview/ tests/w12_coder_review/test_coder_independent_regression.py tests/w12_coder_review/red_findings_coder_review.py --cov=v2_coder_preview --cov-branch -q` | **`66 passed, 0 failed, 0 skipped`** | **`90%` combined coverage** (`2,197` stmts / `166` miss, `694` branches / `105` partial; `__init__` 100%, `vectors` 100%, `manifest` 96%, `redaction` 93%, `parser` 92%, `sessions` 91%, `auth` 90%, `planner` 88%, `fake_executor` 87%) |
| **G3 Stdlib-Only Isolation** | `/usr/bin/python3 -I -c "... import v2_coder_preview ..."` | **PASS** | Zero `fastapi`, zero `db`, zero v1 imports; `authority_conferred=0`, `real_execution_exposed=False` |
| **G3 Raw Unfiltered Repo Collection** | `/tmp/rialu-001-r2-venv/bin/pytest tests/ -q` | **`2 collection errors`** (preexisting) | (1) `tests/ux_006_ops/test_ops_e2e.py`: `ImportError` collision with `tests/ux_006/cdp_client.py`; (2) `tests/w12_integration/test_browser_e2e.py`: `ModuleNotFoundError: playwright` |
| **G3 Repo Excluding 2 Collection Errors + UX E2E** | `pytest tests/ --ignore=tests/ux_006_ops/test_ops_e2e.py --ignore=tests/w12_integration/test_browser_e2e.py --ignore=tests/ux_006/test_ux_e2e.py -q` | `837 passed, 6 failed, 0 skipped` (`12` warnings) | All 6 failures are preexisting `tests/ux_006_ops/test_preview_api.py` collisions with `ux/rialu-006/serve.py` |
| **G3 Full Runnable Repo (Excl. Colliding UX & Playwright)** | `pytest tests/ --ignore=tests/ux_006 --ignore=tests/ux_006_ops --ignore=tests/w12_integration/test_browser_e2e.py -q` | **`822 passed, 0 failed, 0 skipped`** (`12` preexisting warnings) | Includes all W9, OPS, CODER, W12 integration contract/composition tests (`13/13`), and frozen independent regression (`7/7`) |

---

## 4. Cross-Track Dependencies & Coordination (Poppy & Tulip)

- **Poppy (`RIALU-OPS-002` — owns `v2_ops_preview/` and `v2_ops_integration/`):**
  - Owns remediation of the `6` remaining RED probes in `tests/w12_coder_review/red_findings_ops_review.py` (`OPS-REV-01`, `OPS-REV-02`, `OPS-REV-03`, `OPS-REV-04`).
  - For `OPS-REV-03` and `CODER-REV-06`, Poppy should retire duplicate inline-prompt `stage_safe_argv()` in `v2_ops_preview/adapter_seam.py` in favor of delegating to remediated `v2_coder_preview.planner.CoderAdapterPlanner` (strict `stdin` prompt transport + typed allowlisted flags + exact profile preservation on resume) and harmonize `POST /auth-intents` and `POST /session-intents` payloads against `reports/v2/RIALU-CODER-003/conformance-vectors.json`.
- **Tulip (`RIALU-W13-INTEGRATION-001`):**
  - Consumes `reports/v2/RIALU-CODER-003/conformance-vectors.json` (canonical `wrk_<flower>` UIDs, W11 A2 `sessions` vs `simulated_sessions`, `capabilities`, `linked_intent_uid`, and `timeout`/`unknown` states) once owner assesses Iris and Poppy tips and releases exact tested commits for sequential G4 reconciliation.
- **No concurrent merge / no automatic adoption:** Stopping here for owner review and subsequent independent non-author rerun.

---

## 5. Explicit Limits & Held Gates

- CPU-only disposable synthetic qualification; zero real provider binaries (`agy`, `codex`, `claude`, `mcode`), accounts, credentials, network calls, or spend.
- MCode native headless resume remains `HELD_UNQUALIFIED` (requires explicit installed-version qualification evidence or explicit `handoff`).
- Real provider qualification (`NOT_RUN`), `TIMIRE-SEC-001 G1`, `GATE-008-PARITY-0`, `RIALU-SEC-001`, `RIALU-008`, `COST G1-G6`, W9/R5 offline owner acceptance, live data connections, migrations, production deployment, `main` merge, and commercial release remain **HELD**.
