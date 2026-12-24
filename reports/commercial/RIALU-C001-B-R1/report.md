# RIALU-C001-B-R1 — Independent Qualification of Baseline QA Repairs for v2

**Brief:** [briefs/RIALU-C001-B-R1.md](../../../briefs/RIALU-C001-B-R1.md)  
**Programme Amendment:** [docs/commercial/parallel-engineering.md](../../../docs/commercial/parallel-engineering.md)  
**Target Architecture Reference:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)  
**Date:** 2026-12-24  
**Registration Ref Verified:** `1a901f67f512625c82a7d532461d68f95406f9c4` (`origin/commercial/readiness`)  
**Imported Registration Commit:** `39ef53796ce4b67099ad8bda06a377b65617b065` (`integration/c001-b-r1` base)  
**Clean v2 Baseline Verified:** `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` (`origin/dev/v2.0`)  
**C001-B Original / Repaired Commits Reproduced:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` -> `746de12fcd7582f0512d66416da480cc71e07b34` (`origin/commercial/c001-b`)  
**Candidate Test-Only Commit:** `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` (`integration/c001-b-r1`)  
**Execution Branch:** `integration/c001-b-r1` (isolated CPU-only worktree; no merge or deployment)  
**Brief Engineering Verdict:** **`PARTIAL`** *(G0–G3 `PASS`; G4 `PARTIAL` pending external independent reviewer confirmation — no self-certified independent acceptance; brief status intentionally left open at `ready`)*  
**Owner Review Status:** **`PENDING`**  
**Commercial / Production Security Clearance:** **`NOT_CLEARED`** *(bounded test-only qualification; no merge, deployment, or release authorised)*

> **Public Repository Safety Notice:** All evidence in this report uses generic environment descriptions, synthetic fixtures, and opaque remediation references (`REM-01`–`REM-11`). Zero live credentials, private hostnames, production endpoints, internal topologies, or exploit instructions appear in this report or in the candidate commits. Zero production application files, migrations, or v2 active branches were modified.

---

## 1. Executive Summary

`RIALU-C001-B-R1` independently reproduces, audits, and selectively qualifies the test-only repairs produced by `RIALU-C001-B` (`746de12f`) onto an isolated candidate branch (`integration/c001-b-r1`) rooted on the pinned v2 baseline (`fd6522ad`):

1. **Exact Reproduction Confirmed (G0 — `PASS`):** Reproduced both C001-B's pre-edit parent (`d54e9f3f`) and repaired commit (`746de12f`) in separate isolated disposable virtual environments (`pip freeze` SHA-256 `7e0dd0bc...`). Confirmed the exact collection error (`tests/test_cc_wrapper.py`, `ModuleNotFoundError: No module named 'cc_wrapper'`), the exact 6 pre-existing date-window failures (`402 passed, 6 failed` filtered), and C001-B's `420 passed, 0 failed` unfiltered result. Confirmed the pinned v2 baseline (`fd6522ad` / `39ef5379`) exhibits the identical collection error and identical 6 failures.
2. **All Three Existing Test Diffs Audited (G1 — `PASS`):**
   - **`tests/test_cc_wrapper.py` (Retire — Justified):** Confirmed via git history (`b827f3e4`, 2026-08-29) and full-tree search on `fd6522ad` that `agent/cc_wrapper.py` (Dream stream-json wrapper) was intentionally retired and has zero active runtime references. Reviewed replacement coverage for agent authentication and receipt handling: `routers/machines.py:verify_hmac` is covered by `tests/test_agent.py`, whereas `routers/agents.py:_verify_agent_sig` (`POST /api/agents/{agent_id}/event`) has **zero test coverage** with `RIALU_AGENT_KEY` configured, **fails open** when `RIALU_AGENT_KEY` is unset, lacks replay protection, and emits no tamper-evident receipts. All gaps are mapped to **`REM-08`** (and **`REM-07`** for hash-chained receipts) with zero product edits or suppression.
   - **`tests/test_usage.py` (Repair & Extend — Justified):** Ported C001-B's dynamic UTC date fixture helper (`_window_dates`) and stale-window regression guard while preserving all 6 original tests and every assertion verbatim. Verified month-start, month-end, non-leap/leap February, year-boundary, and non-UTC timezone (`Pacific/Kiritimati` UTC+14, `Pacific/Honolulu` UTC-10) behaviour, and added 3 focused boundary tests (`test_usage_exact_window_boundary`, `test_window_dates_boundaries`, `test_window_dates_uses_utc_not_local_tz`).
   - **`tests/test_export.py` (Repair & Extend — Justified):** Ported C001-B's `date('now')` fix in `test_export_usage_with_data` (matching the existing `test_export_worklog_with_data` pattern) and added `test_export_usage_excludes_stale_rows_outside_window` proving exact 90-day inclusion vs 91-day exclusion.
3. **1,491-Line Synthetic Authority Harness Held as Reference Only (G2 — `PASS`):** Did **not** port `tests/commercial/test_c001b_authority_boundaries.py`. Mapped all 11 tests to `RIALU-000` (`3439ae5c`) / `RIALU-000-R1` (`41656eb7`) and documented concrete duplications and conflicting policy defaults (`300s` vs `60s` authority age, `>` vs `>=` expiry check, competing 6-role/12-action taxonomy vs v2's 8-role/13-action schema, missing 72h runtime / EUR 0 spend / capacity / clock-rollback / interlock rules, and non-stdlib `cryptography` dependency). Zero competing contract or runtime model entered v2.
4. **Full Unfiltered Suite & v2 Contract Suite Verified (G3 — `PASS`):** Against the exact same isolated disposable venv (`venv-candidate`), the unfiltered suite moved from `1 collection error` (`402 passed, 6 failed` filtered) to **`413 passed, 0 failed, 0 errors, 0 skipped`** (`60.45s`). The count difference vs C001-B's `420/420` is fully accounted for: `420 - 11` (unported synthetic authority harness) `+ 4` (new focused date-boundary and outside-window guards) `= 413`. The existing v2 policy contract suite at `41656eb7` (`3439ae5c` `tests/v2/`) passed **`37/37`** (`0.21s`).
5. **Independent Review Gate Honestly Held Open (G4 — `PARTIAL`):** While this session is independent of the original C001-B implementation session (`746de12f`), this session authored the candidate commit `a191b2e9` on `integration/c001-b-r1`. Per G4, an independent external reviewer (not the authoring session) has not yet confirmed the candidate deletion/fixture rationale and before/after diff; therefore G4 and the overall brief verdict are recorded as **`PARTIAL`** with Owner Review **`PENDING`**, and `briefs/RIALU-C001-B-R1.md` remains open at `ready` until external review and owner approval complete.

---

## 2. Gate-by-Gate Acceptance Summary

| Gate | Requirement | Verdict | Summary Evidence |
| --- | --- | --- | --- |
| **G0** | Reproduce C001-B original (`d54e9f3f`) & repaired (`746de12f`) in isolated disposable venvs; inspect git history & v2/000-R1/AUDIT-001 ownership | **`PASS`** | Exact reproduction in dedicated venvs (`pip freeze` SHA-256 `7e0dd0bc...`): `d54e9f3f` -> 1 collection error / 402 passed, 6 failed; `746de12f` -> 420 passed, 0 failed; `39ef5379` -> identical baseline. See [evidence-manifest.md](evidence-manifest.md). |
| **G1** | Audit `test_cc_wrapper.py`, `test_usage.py`, `test_export.py`; prove retired wrapper unused; verify month/year/UTC boundaries & outside-window guard; map agent auth/receipt gaps to `REM-08`; no product fixes | **`PASS`** | `agent/cc_wrapper.py` proven retired at `b827f3e4` (0 runtime refs). Dynamic UTC fixtures verified across 11 calendar boundaries + UTC+14/UTC-10 + 30/31d & 90/91d outside-window guards. `routers/agents.py` auth/receipt gaps mapped to `REM-08`/`REM-07`. Zero production edits. |
| **G2** | Selectively port only justified baseline test repairs; keep 1,491-line authority harness reference-only; map to `000-R1` & identify conflicting defaults/duplication | **`PASS`** | Only 3 test files changed in `a191b2e9`. `tests/commercial/test_c001b_authority_boundaries.py` NOT imported; 8 concrete policy/schema conflicts & full 11-test mapping documented in §4 and [test-intent-matrix.md](test-intent-matrix.md). Zero duplicate or weakened coverage. |
| **G3** | Run full unfiltered `RIALU_TEST=1 python -m pytest tests/ -q` before & after on identical isolated deps, plus v2 contract suite & focused boundary tests; zero hidden skips; explain delta from 420/420 | **`PASS`** | Before (`39ef5379`): 1 collection error / 402 passed, 6 failed. After (`a191b2e9`): **`413 passed, 0 failed, 0 errors, 0 skipped`** (`60.45s`). Focused boundary suite: `21/21` (UTC, UTC+14, UTC-10). v2 contract suite (`41656eb7`): `37/37`. Exact `413` vs `420` delta explained. |
| **G4** | Independent reviewer confirms deletion/fixture rationale & before/after diff; exact candidate diff/commit & integration/rollback plan; if unavailable -> `PARTIAL` / owner review pending | **`PARTIAL`** | Candidate commit `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` and rollback plan provided (§6). External independent reviewer outside this authoring session is not available in-run -> recorded honestly as **`PARTIAL`** / Owner Review **`PENDING`** (no self-certified acceptance). |

---

## 3. Bounded Existing-Capability Discovery & Ownership Reconciliation (G0)

All relevant repository refs were pinned by exact SHA on `2026-12-24` without modifying any other worktree or active branch (full table in [evidence-manifest.md](evidence-manifest.md)):

| Area / Track | Pinned SHA / Ref | Active Owner | Classification in C001-B-R1 | Non-Overlap Action |
| --- | --- | --- | --- | --- |
| Clean v2 baseline (`dev/v2.0`) | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | v2 programme / `RIALU-AUDIT-001` | **Reuse** as clean base | Branched `integration/c001-b-r1` from `fd6522ad` (+ imported registration `39ef5379`); zero changes to `dev/v2.0`. |
| Registration & amendment (`commercial/readiness`) | `1a901f67f512625c82a7d532461d68f95406f9c4` | Commercial programme | **Reuse** verbatim | Verified zero diff between `1a901f67` and `39ef5379` for `briefs/RIALU-C001-B-R1.md` and `docs/commercial/parallel-engineering.md`. |
| C001-B baseline test repairs (`commercial/c001-b`) | `746de12fcd7582f0512d66416da480cc71e07b34` | `REM-01` / `C001-B-R1` | **Selectively integrate** (test-only) | Ported justified repairs for `test_cc_wrapper.py`, `test_usage.py`, `test_export.py`; extended boundary guards. |
| C001-B 1,491-line synthetic authority harness | `746de12fcd7582f0512d66416da480cc71e07b34` | Reference only (`RIALU-000-R1` owns model) | **Defer / Do Not Port** | Excluded from `integration/c001-b-r1`; conflicts & mapping recorded in §4. |
| v2 authority model & R1 spec (`dev/v2.0-rialu-000`, `dev/v2.0-rialu-000-r1-spec`) | `3439ae5c9df40600882784b0dfee4cf7d9f72713`, `41656eb7551982f2c670ab9eac8bd67f6fd98980` | `RIALU-000-R1` (`dev/v2.0-rialu-000-r1`) | **Reuse** (read-only verification) | Executed existing 37-test `tests/v2/` contract suite in disposable export; did not duplicate or alter `tools/v2_policy/` or `docs/v2/`. |
| Agent auth hardening & missing `routers/agents.py` auth tests | `fd6522ad` (`routers/agents.py`) | `REM-08` / `RIALU-SEC-001` | **Defer** (gap documented) | Documented fail-open default & test gap under `REM-08`; zero product edits in this brief. |
| Tamper-evident audit receipts | `fd6522ad` (`agent_events`, `agent_actions`) | `REM-07` / `RIALU-007` & `RIALU-010` | **Defer** (gap documented) | Documented absence of signed/hash-chained receipts; zero product edits. |
| Full capability audit (`RIALU-AUDIT-001`) | `fd6522ad` (`briefs/RIALU-AUDIT-001.md`) | `research/rialu-audit-001` | **No overlap** | Bounded strictly to C001-B test repair qualification; no broad router/UI/Faire/Timire audit duplicated. |

Note: `git diff d54e9f3f..fd6522ad` touches only `briefs/*.md` and `docs/*.md` (14 documentation/brief files; zero Python source or test files). Thus the runtime and test codebase at `fd6522ad` is bit-identical to C001-B's pre-edit parent `d54e9f3f`.

---

## 4. Audit of the Three Existing Test Diffs & Agent Auth/Receipt Coverage (G1)

Detailed test-by-test mapping is in [test-intent-matrix.md](test-intent-matrix.md). Key findings:

### 4.1 `tests/test_cc_wrapper.py` — Justified Retirement + `REM-08` Gap Mapping
- **Proof of non-presence and non-use on `fd6522ad`:**
  - `agent/cc_wrapper.py` does not exist on `fd6522ad` (only `agent/rialu-agent.py` and service/setup helpers remain under `agent/`).
  - Commit `b827f3e44e7a2f161bb6c6cb4bb8192d680b2dd8` (`2026-08-29`, `"chore: remove cc_wrapper.py (Dream engine, retired)"`) intentionally deleted `agent/cc_wrapper.py` (266 lines) and updated the comment in `routers/agents.py:29` to confirm `routers/agents.py` stays and accepts both signature formats, while overlooking `tests/test_cc_wrapper.py` (introduced in `eb6ed7ca`, `2026-03-23`).
  - Full-tree `git grep` across `HEAD` for `CCSession`, `cc_wrapper`, `cc_init`, `cc_text`, `cc_tool_call`, and `cc_cost_update` returns **zero runtime or production references** (only historical doc `docs/faire-security-handoff.md`, `CLAUDE.md`'s known-failure note, this brief, and `tests/test_cc_wrapper.py` itself).
- **Decision:** Retiring (`git rm`) `tests/test_cc_wrapper.py` is fully justified. 10 of its 12 tests exercised deleted `CCSession` stream-json parsing and Dream tool-gate logic; 2 tests (`test_sign_no_key`, `test_sign_with_key`) tested deleted client-side HMAC header formatting (`X-Rialu-Sig: sha256=<64 hex>`).
- **Replacement Coverage Audit — Agent Authentication & Receipt Handling (Mapped to `REM-08` / `REM-07`):**
  - **Covered:** `routers/machines.py:verify_hmac` (`/api/agent/heartbeat`, `/api/agent/result`, `/api/agent/action`) is covered by `tests/test_agent.py` (missing sig `401`, malformed sig `401`, wrong sig `401`, unset `RIALU_AGENT_KEY` `500`, valid `sha256=<hex>` `202`/`200`/`201`) and `tests/test_teas_telemetry.py`. Bearer auth on `GET /api/agents` and `GET /api/agents/timeline` is covered by `tests/test_auth.py`. Origin guard & Cloudflare Access JWT verification are covered by `tests/test_origin_guard.py` and `tests/test_cf_access.py`.
  - **Gaps Mapped to `REM-08` (no product fixes or suppression applied here):**
    1. **Zero HMAC test coverage on `routers/agents.py:_verify_agent_sig` (`POST /api/agents/{agent_id}/event`):** `tests/test_faire_hub.py` posts to `/api/agents/{id}/event` only with `RIALU_AGENT_KEY` unset. Neither `"sha256=<hex>"` prefixed signatures, nor legacy raw `"<hex>"` signatures, nor missing/invalid signatures (`403`) are currently exercised by any test.
    2. **Fail-open default when `RIALU_AGENT_KEY` is unset (`routers/agents.py:23-25`):** `if not secret: return True` accepts unauthenticated agent event writes when the key is absent, contrasting with `routers/machines.py:37-38` which fails closed (`HTTP 500`). Must be remediated and regression-tested under `REM-08` / `RIALU-SEC-001`.
    3. **Shared fleet secret & no replay protection:** Both `routers/agents.py` and `routers/machines.py` authenticate agents with one shared `RIALU_AGENT_KEY` (no per-worker scoped key) and accept replayed signed bodies without timestamp/nonce/event-ID deduplication (`REM-08` / `REM-03`).
    4. **No tamper-evident or signed receipts (mapped to `REM-07`):** `POST /api/agents/{agent_id}/event` returns only `{"id": uuid, "status": "ok"}` and writes an unchained row to `agent_events`; `POST /api/agent/result` mutates `agent_actions.status` in place without an append-only hash-chained receipt.

### 4.2 `tests/test_usage.py` — Dynamic Date Fixtures, Calendar/UTC Boundaries & Outside-Window Guard
- **Root Cause Verified (`9e2958c0`, `2026-03-22`):** Original `CSV_DATA` hardcoded `2026-03-22` and `2026-03-21`. `routers/usage.py` filters `/summary` by `usage_date >= date('now', 'start of month')` and `/daily`, `/by-model`, `/by-key` by `usage_date >= date('now', '-30 days')` (SQLite `date('now')` is UTC). Once April 2026 began, the hardcoded March dates fell outside both windows.
- **Audit of C001-B's `_window_dates()` Repair:**
  - Uses `datetime.now(timezone.utc).date()` to match SQLite UTC `date('now')`.
  - For `day >= 2`, uses `(today, today - 1 day)` — both strictly inside the current month and inside `-30 days`.
  - For `day == 1`, uses `(today + 1 day, today)` because `today - 1 day` falls in the previous month and would break `month_input_tokens == 350000` on day 1 of any month.
  - **Documented Assumption / Edge Condition:** `routers/usage.py` imposes lower bounds only (`>= start of month`, `>= -30 days`) and no upper bound (`<= date('now')`), so `(today + 1 day, today)` is valid on day 1 of any month under current production SQL. If a future change adds `AND usage_date <= date('now')` to `routers/usage.py`, day-1-of-month tests would require either single-date day-1 handling or controllable SQL time. Additionally, there is a theoretical sub-millisecond race if a test runs across `23:59:59.999 -> 00:00:00.001 UTC` on the last day of a month between Python's clock call and SQLite's `date('now')`.
- **Enhancements Applied on Candidate (Preserving All Original Assertions):**
  - Parameterised `_window_dates(today: date | None = None)` with identical runtime default.
  - Preserved all 6 original tests and every assertion verbatim, plus C001-B's `test_usage_excludes_stale_rows_outside_window` (`2020-01-15`).
  - Added 3 focused boundary tests:
    - `test_usage_exact_window_boundary`: verifies `today_utc - 30 days` is **included** and `today_utc - 31 days` is **excluded** across `/daily?days=30`, `/by-key?days=30`, and `/by-model?days=30`.
    - `test_window_dates_boundaries`: verifies `_window_dates(ref)` directly against SQLite `date(ref, 'start of month')` and `date(ref, '-30 days')` across 11 boundaries (Jan 1, Jan 31, Feb 1, Feb 28, Mar 1, Apr 30, Dec 1, Dec 31, 2027-01-01, leap day 2028-02-29, 2028-03-01).
    - `test_window_dates_uses_utc_not_local_tz`: verifies `_window_dates()` aligns with SQLite UTC `date('now')` under `TZ=Pacific/Kiritimati` (UTC+14), `TZ=Pacific/Honolulu` (UTC-10), and `TZ=UTC`.

### 4.3 `tests/test_export.py` — `date('now')` Repair & 90-Day Outside-Window Guard
- **Root Cause Verified (`90b7f7b7`, `2026-03-25`):** `test_export_usage_with_data` hardcoded `'2026-03-24'` against `routers/export.py`'s default `WHERE usage_date >= date('now', '-90 days')`, whereas `test_export_worklog_with_data` in the very same file already used SQLite `date('now')`.
- **Repair & Boundary Guard Applied:** Ported C001-B's `date('now')` change verbatim (preserving all 10 existing tests and assertions) and added `test_export_usage_excludes_stale_rows_outside_window` verifying `date('now', '-91 days')` is excluded while `date('now', '-90 days')` is included.

---

## 5. Reference-Only Evaluation of the 1,491-Line Synthetic Authority Harness (G2)

`tests/commercial/test_c001b_authority_boundaries.py` at `746de12f` is retained **strictly as reference evidence** and was **NOT** ported into `integration/c001-b-r1`. Porting it would introduce a competing authority model into v2 with multiple concrete conflicts against the governing `RIALU-000-R1` specification (`41656eb7`) and `RIALU-000` policy contract (`3439ae5c`):

| Dimension | Authoritative v2 Spec (`RIALU-000-R1` @ `41656eb7` + `policy-v2.json` @ `3439ae5c`) | C001-B Synthetic Harness (`746de12f`) | Disposition |
| --- | --- | --- | --- |
| **Max authority age** | **`60s`** (hard limit, `RIALU-000-R1` G5; explicitly flagged in `parallel-engineering.md`) | **`300s`** (`max_auth_staleness_s = 300`, lines 354, 965, 1266) | **Conflict — DO NOT PORT** |
| **Grant expiry boundary** | **Deny at expiry** (`now >= expires_at`; `RIALU-000-R1` G5 & `parallel-engineering.md`) | **Allows at expiry** (`self.clock.now() > grant["expires_at"]`, line 743 & `claim_grant`) | **Conflict — DO NOT PORT** |
| **Revocation propagation target** | **`30s` target** distinct from `60s` hard authority age; delayed/unconfirmed revocation reported honestly | Not modelled separately from `300s` sync age | **Omission / Conflict** |
| **Role & action taxonomy** | **8 roles** (`owner`, `research_assistant`, `coding_agent`, `hosted_service`, `private_verifier`, `scheduler`, `worker`, `publication_reviewer`) × **13 actions** (`read`, `propose`, `authorise`, `consume`, `execute`, `observe`, `interact`, `stop`, `quarantine`, `revoke`, `resume`, `export`, `publish`) | **6 roles** (`owner`, `assistant`, `view_plane`, `scheduler`, `worker`, `publisher`) × **12 actions** (merges assistant/coding_agent, omits `private_verifier`, `observe`, `export`, renames `consume`->`claim`, splits `resume`) | **Competing Schema — DO NOT PORT** |
| **Policy & JSON Schema authority** | Versioned `docs/v2/contracts/policy-v2.json` + `policy-schema-v2.json` validated with real JSON Schema validator | Hardcoded Python constants (`ALLOWED_ACTIONS`, `ROLE_ALLOWED_ACTIONS`); no schema file | **Competing Contract** |
| **Interactive TTL, 72h runtime & 47h run** | `900s` max launch grant, `900s` max interactive auth, `259200s` (72h) max authorised run + 47h simulated experiment test | Default `ttl_seconds=300` (tests pass `ttl=900`); no interactive TTL enforcement, no 72h runtime ceiling, no 47h run test | **Omission** |
| **Spend, capacity, shell & safety interlock** | EUR 0 default external spend (explicit scoped budget approval), GPU <= 2 bounded by approved capacity, CPU/RAM ceilings without double-counting, arbitrary shell denied, clock rollback handled conservatively, local safety interlock | Unparsed string `"cpu=2,ram_gb=4,gpu=0"`; no spend/budget rule, no capacity reservation check, no arbitrary-shell denial, no clock rollback test, no safety interlock | **Omission** |
| **Evaluator dependency boundary** | `tools/v2_policy/` must import with **Python standard library alone** (`RIALU-000-R1` G6) | Imports third-party `cryptography` (`Ed25519PrivateKey`) inside ~950-line embedded SQLite controller | **Architecture Conflict & Duplication** |

**Reuse Value Preserved as Reference Only:** Two patterns in `746de12f` remain useful design references for their rightful v2 owners without importing the file: (a) the 25-round `threading.Barrier` contention pattern aligns with `RIALU-000-R1` G3 (already owned by `dev/v2.0-rialu-000-r1`), and (b) the SQLite backup/wipe/restore receipt-chain & post-restore replay denial check (`test_backup_restore_preserves_receipt_chain_and_replay_denial`) is mapped to `REM-07` (`RIALU-007` / `RIALU-010`).

---

## 6. Regression, Boundary & v2 Contract Verification (G3)

All candidate before/after runs executed against the exact same isolated disposable venv (`venv-candidate`, `pip freeze` SHA-256 `7e0dd0bcf62ee05c5ad44cdbf6179f16fd400f65c2fa271980c919df9b4b2c17`) with `RIALU_TEST=1`, disposable per-test SQLite DBs (`fresh_db`), APScheduler stubbed (`no_scheduler`), and zero external network calls:

| Run | Commit / Target | Command | Collected | Passed | Failed | Errors | Skipped | Warnings | Duration |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **G0-orig (unfiltered)** | `d54e9f3f` (`venv-orig`) | `RIALU_TEST=1 python -m pytest tests/ -q` | Interrupted | 0 | 0 | **1** | 0 | 3 | 0.74s |
| **G0-orig (filtered)** | `d54e9f3f` (`venv-orig`) | `RIALU_TEST=1 python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py -rs` | 408 | **402** | **6** | 0 | 0 | 7 | 78.21s |
| **G0-repaired (unfiltered)** | `746de12f` (`venv-repaired`) | `RIALU_TEST=1 python -m pytest tests/ -q -rs` | 420 | **420** | 0 | 0 | 0 | 7 | 79.42s |
| **G3-before (unfiltered)** | `39ef5379` (`venv-candidate`) | `RIALU_TEST=1 python -m pytest tests/ -q` | Interrupted | 0 | 0 | **1** | 0 | 3 | 0.72s |
| **G3-before (filtered)** | `39ef5379` (`venv-candidate`) | `RIALU_TEST=1 python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py -rs` | 408 | **402** | **6** | 0 | 0 | 7 | 78.26s |
| **G3-after (focused boundary, UTC)** | `a191b2e9` (`venv-candidate`) | `RIALU_TEST=1 python -m pytest tests/test_usage.py tests/test_export.py -v -rs` | 21 | **21** | 0 | 0 | 0 | 3 | 2.83s |
| **G3-after (focused, UTC+14)** | `a191b2e9` (`venv-candidate`) | `TZ=Pacific/Kiritimati RIALU_TEST=1 python -m pytest tests/test_usage.py tests/test_export.py -q -rs` | 21 | **21** | 0 | 0 | 0 | 3 | 2.39s |
| **G3-after (focused, UTC-10)** | `a191b2e9` (`venv-candidate`) | `TZ=Pacific/Honolulu RIALU_TEST=1 python -m pytest tests/test_usage.py tests/test_export.py -q -rs` | 21 | **21** | 0 | 0 | 0 | 3 | 7.64s |
| **G3-after (full unfiltered)** | `a191b2e9` (`venv-candidate`) | `RIALU_TEST=1 python -m pytest tests/ -q -rs` | **413** | **413** | **0** | **0** | **0** | 7 | 60.45s |
| **G3-v2-contract** | `41656eb7` (`venv-candidate`, `tests/v2/`) | `RIALU_TEST=1 python -m pytest tests/v2/ -q -rs` | 37 | **37** | **0** | **0** | **0** | 0* | 0.21s |

*\*Note: `pytest_asyncio` emits 1 startup `PytestDeprecationWarning` on `asyncio_default_fixture_loop_scope` across all invocations; the 7 warnings in the full suite are pre-existing (`StarletteDeprecationWarning` for `httpx2`, plus 6 `foxxe_mcp`/`pydantic_settings` `AuthSettings.validate_token_resource` deprecation warnings already tracked under `REM-05`). Zero new warnings were introduced.*

- **Exact Count Reconciliation (`413` vs C001-B's `420`):**
  - Pre-edit baseline (excluding orphaned `tests/test_cc_wrapper.py`): `408` tests (`402 passed, 6 failed`).
  - C001-B (`746de12f`): `408` (6 repaired) `+ 1` (`test_usage_excludes_stale_rows_outside_window`) `+ 11` (`tests/commercial/test_c001b_authority_boundaries.py`) `= 420`.
  - Candidate (`a191b2e9`): `408` (6 repaired) `+ 1` (`test_usage_excludes_stale_rows_outside_window`) `+ 3` (new focused boundary tests in `tests/test_usage.py`) `+ 1` (new outside-window boundary test in `tests/test_export.py`) `= 413` (`420 - 11 + 4 = 413`).
- **Hidden Skips:** Verified `0` skipped tests (`-rs` produced zero skip lines; `--collect-only -q` confirmed `413 tests collected`, matching `413 passed`).

---

## 7. Independent Review, Candidate Diff & Integration/Rollback Recommendation (G4)

### 7.1 Candidate Test-Only Commit & Diff Scope
- **Exact Candidate Test Commit:** `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` (parent `39ef53796ce4b67099ad8bda06a377b65617b065`, clean v2 base `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`).
- **Authorised Test Files Changed (3 files, `+144 / -213` lines):**
  1. `tests/test_cc_wrapper.py` — **deleted** (`-198` lines)
  2. `tests/test_export.py` — **modified** (`+20 / -1` lines)
  3. `tests/test_usage.py` — **modified** (`+124 / -14` lines)
- **Untouched:** Zero production files (`main.py`, `db.py`, `routers/*`, `agent/*`, `static/*`, `mcp_server.py`, `auth.py`, `cf_access.py`, `ws_hub.py`, `faire_hub.py`), zero migrations, zero v2 contracts/specs (`docs/v2/*`, `tools/v2_policy/*`), zero active v2 branches.

### 7.2 Why G4 Is Recorded `PARTIAL`
Per `briefs/RIALU-C001-B-R1.md` G4: *"independent reviewer (not original implementation session) confirms deletion/fixture rationale and before/after diff. If unavailable, PARTIAL/owner review pending, no self-certified independent acceptance."*  
Although this session independently audited C001-B (`746de12f`), this session authored candidate commit `a191b2e9`. Because no external reviewer independent of this session has yet inspected and signed off on `a191b2e9`, G4 is strictly **`PARTIAL`**, overall verdict is **`PARTIAL`**, `briefs/RIALU-C001-B-R1.md` remains open at `ready`, and Owner Review is **`PENDING`**.

### 7.3 Integration & Rollback Recommendation
- **Integration (Only After G4 Independent Review + Explicit Owner Approval):**
  - Do **not** merge `commercial/c001-b` (`746de12f`) into `dev/v2.0` (that would import the competing 1,491-line authority harness and commercial-track history).
  - Instead, once an independent reviewer confirms `a191b2e9` and the owner approves integration, cherry-pick **only** the atomic test commit onto the approved `dev/v2.0` base:
    ```bash
    git checkout <approved-v2-base>
    git cherry-pick a191b2e9c2b90b0727ee6fafb17cd6569492d17e
    RIALU_TEST=1 <isolated-venv>/bin/python -m pytest tests/ -q -rs
    ```
  - Separately update `CLAUDE.md` line 130 (test baseline note) only if/when the owner authorises updating documentation on `dev/v2.0` (left untouched here per allowed-paths boundary).
- **Rollback:**
  - If integrated into `dev/v2.0` and any unexpected issue arises:
    ```bash
    git revert <cherry-picked-commit-sha>
    ```
  - On `integration/c001-b-r1` itself, rolling back to the unmodified registered base is simply `git reset --hard 39ef53796ce4b67099ad8bda06a377b65617b065` (or deleting the isolated branch `integration/c001-b-r1`). No database schema, production code, or external state was modified.

### 7.4 Limitations & Owner Decisions Needed
- **Limitations:**
  1. G4 external independent review is still required before closing `briefs/RIALU-C001-B-R1.md` as `done`.
  2. `routers/agents.py:_verify_agent_sig` remains fail-open when `RIALU_AGENT_KEY` is unset and untested under configured `RIALU_AGENT_KEY`; this is intentionally untouched here and tracked in `REM-08` (`RIALU-SEC-001`).
  3. On day 1 of a calendar month, `tests/test_usage.py:_window_dates()` relies on `routers/usage.py` not imposing an upper bound `usage_date <= date('now')`; documented in §4.2.
  4. `tests/v2/` (`37/37`) reflects the historical `RIALU-000` (`3439ae5c`) model inherited by `41656eb7`, not the yet-to-be-implemented `RIALU-000-R1` execution branch (`dev/v2.0-rialu-000-r1` was not present on `origin` at verification time).
- **Owner Decisions Required:**
  1. Assign/confirm independent reviewer for G4 sign-off on `a191b2e9c2b90b0727ee6fafb17cd6569492d17e`.
  2. Decide whether to cherry-pick `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` into `dev/v2.0` after G4 confirmation.
  3. Confirm `REM-08` (`RIALU-SEC-001`) ownership for remediating and testing `routers/agents.py:_verify_agent_sig` fail-open behaviour and replay/receipt gaps.
