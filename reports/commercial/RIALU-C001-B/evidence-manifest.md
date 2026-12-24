# RIALU-C001-B — Evidence Manifest

**Brief:** [briefs/RIALU-C001-B.md](../../../briefs/RIALU-C001-B.md)
**Date:** 2026-12-24
**Registration Commit Verified:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)
**Execution Branch:** `commercial/c001-b` (isolated worktree, CPU-only)
**C001 Evidence Verified:** `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (`origin/commercial/c001`)

---

## 1. Pinned Source & Branch Reconciliation (W0 / G0)

| Repository / Ref | C001 Audited SHA (`2026-12-24` AM) | Current Verified SHA (`2026-12-24` PM) | Delta & Capability Reconciliation |
| --- | --- | --- | --- |
| `rialu` `origin/main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | **Unchanged.** Production baseline identical to C001 audit. |
| `rialu` `origin/commercial/readiness` | `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb` | `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` | **Advanced (+2 commits: `ed78d93`, `d54e9f3`).** Recorded owner acceptance of C001 & C002, provisional local-first single-org direction, Faire/Mnemos/desktop exclusion, WCAG 2.2 AAA + 5 palettes retention, and follow-on briefs (`C001-A`, `C001-B`, `C002-R1`, `C002-R2`). |
| `rialu` `origin/commercial/c001` | *(not yet pushed at reg)* | `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` | **Verified owner-accepted C001 public report & manifest.** |
| `rialu` `origin/commercial/c002` | *(not yet pushed at reg)* | `aac61503db20f7e567ff75ca33ba49f17ff904de` | **Verified owner-accepted C002 market discovery report.** |
| `rialu` `origin/dev/v2.0` | `b7edaa8` *(at C001 reg)* | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | **Advanced (+4 doc/brief commits: `29eeb55`, `c7e987e`, `97a4f18`, `fd6522a`).** Registered `RIALU-PROD-001`, `RIALU-COST-001`, `docs/v2-capability-audit-2026-12-24.md`, and `briefs/RIALU-AUDIT-001.md`. Zero production runtime code changes; confirms v2 reuse-before-rebuild posture. |
| `rialu` `origin/dev/v2.0-rialu-000` | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | **Unchanged.** Architecture docs, policy contract JSON, stdlib offline evaluator & 37 tests; historical `PASS_ENGINEERING`, owner review noted `PARTIAL` pending `RIALU-000-R1`. |
| `rialu` `origin/dev/v2.0-rialu-000-r1-spec` | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | **Unchanged.** Spec requiring Timire claim binding at worker, durable decision/audit continuity, real thread-barrier contention, and explicit scoped emergency recovery. C001-B synthetic harness aligns directly with these invariants. |
| `timire` `origin/main` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` | **Unchanged** (verified via read-only `git ls-remote`; `v0-implementation` @ `e2089f61e4e3332c754ad25c7940d1ad34d797db`). No new Timire code landed since C001; `SEC-PRIV-02` and `P06a` remain open in Timire's separate track. |
| `rialu` historical deletion ref | — | `b827f3e44e7a2f161bb6c6cb4bb8192d680b2dd8` | Verified forensic cause of `tests/test_cc_wrapper.py` collection error: `chore: remove cc_wrapper.py (Dream engine, retired)` (`2026-08-29`) deleted `agent/cc_wrapper.py` while leaving `tests/test_cc_wrapper.py` orphaned. |

---

## 2. Active Workstreams & Non-Overlap Boundary

| Workstream / Branch | Ownership Scope | Overlap Protection in C001-B |
| --- | --- | --- |
| `commercial/c001-a` | Rights, licensing, brand, counsel preparation | **Zero overlap:** C001-B makes no licensing/trademark decisions and does not touch `commercial/c001-a` worktree. |
| `commercial/c002-r1` | Owner-led customer demand validation | **Zero overlap:** C001-B conducts no outreach and makes no demand claims. |
| `dev/v2.0` / `RIALU-000-R1` / `RIALU-008` / `RIALU-006` / `RIALU-AUDIT-001` | Internal v2 architecture, policy model, private fleet controls, WCAG 2.2 AAA workspace, full source audit | **Zero runtime competition:** C001-B modifies zero production files and isolates its synthetic contract harness strictly under `tests/commercial/`; maps remediation backlog items directly onto existing v2/Timire owners. |
| `timire` (`main`) | Independent queue, claim/release split, P06a placement | **Zero sibling-repo edits:** Timire repository was queried read-only via `git ls-remote`; any Timire code changes require a distinct assignment. |

---

## 3. Execution Environment & Verified Tooling

- **Host Profile:** Assigned auxiliary Linux x86_64 workstation, CPU-only (`24` logical CPUs, `30 GiB` total RAM / `28 GiB` available, zero GPU usage).
- **Disposable Test Environment:** Isolated virtual environment created outside Git under `/tmp/rialu-c001-b-venv` (leaving system Python and all existing virtualenvs untouched).
- **Pinned Package Versions Verified:**
  - `git` `2.43.0`, `python3` `3.12.3`
  - `pytest` `9.2.0`, `pytest-asyncio` `1.5.0`, `anyio` `4.16.0`
  - `fastapi` `0.168.4`, `uvicorn` `0.58.0`, `httpx` `0.29.0`, `APScheduler` `3.11.4`
  - `foxxe-mcp` `0.6.2`, `mcp` `1.30.0`, `PyJWT` `2.15.1`, `cryptography` `51.0.1`, `psutil` `7.2.2`, `websockets` `17.4`
- **Unavailable / Deliberately Unrun Tool Checks (Recorded Honestly):**
  - `cargo` / `rustc` / `cargo-deny`: **Not installed** on host (desktop shell excluded from beta scope; remains pending if ever re-scoped).
  - Faire Playwright suite: **Not run** (excluded from beta scope; targets live endpoints prohibited by contract).
  - Mnemos Qdrant/ML/PyTorch suite: **Not run** (hosted Mnemos excluded from beta scope; heavy ML deps omitted from CPU-only test venv).
  - Live credentials, live Fly.io / Cloudflare Access / Timire / worker endpoints: **Deliberately not accessed** per contract.

---

## 4. Test Baseline vs Post-Repair Results (W1 / G1 & W3 / G3)

| Execution Stage | Exact Command | Collected | Passed | Failed | Errors | Warnings | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Baseline (Unfiltered, Pre-Edit)** | `RIALU_TEST=1 /tmp/rialu-c001-b-venv/bin/python -m pytest tests/ -q` | Interrupted | 0 | 0 | **1** | 3 | `ERROR collecting tests/test_cc_wrapper.py` (`ModuleNotFoundError: No module named 'cc_wrapper'`). |
| **Baseline (Filtered, Pre-Edit)** | `RIALU_TEST=1 /tmp/rialu-c001-b-venv/bin/python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py` | 408 | **402** | **6** | 0 | 7 | Reproduces exact 6 C001 hardcoded date-window failures: `tests/test_export.py::test_export_usage_with_data` (1) and `tests/test_usage.py` (`test_import_csv_upserts`, `test_usage_summary`, `test_usage_by_model`, `test_usage_by_key`, `test_usage_daily`) (5). |
| **Targeted Repair + G3 Synthetic Suite** | `RIALU_TEST=1 /tmp/rialu-c001-b-venv/bin/python -m pytest tests/test_usage.py tests/test_export.py tests/commercial/test_c001b_authority_boundaries.py -v` | 28 | **28** | **0** | 0 | 3 | `test_usage.py` (7/7, incl. new stale-window guard), `test_export.py` (10/10), `test_c001b_authority_boundaries.py` (11/11). Duration `3.05s`. |
| **Final Full Unfiltered Suite (Post-Edit)** | `RIALU_TEST=1 /tmp/rialu-c001-b-venv/bin/python -m pytest tests/ -q` | **420** | **420** | **0** | **0** | 7 | **0 regressions; +18 passing vs baseline** (+6 repaired, +1 stale-window regression guard, +11 G3 synthetic security tests; orphaned `test_cc_wrapper.py` removed). Duration `98.58s`. Note: `foxxe_mcp` `validate_token_resource` deprecation warning preserved and tracked in `REM-05`. |

---

## 5. Explicitly Listed Test-Only File Changes (Zero Production Code Modified)

| File Path | Action | Justification | Protections / Assertions Preserved? |
| --- | --- | --- | --- |
| `tests/test_cc_wrapper.py` | **Deleted** | Tested retired `agent/cc_wrapper.py` intentionally removed in `b827f3e4` (`2026-08-29`); blocked unfiltered pytest collection. | Yes — no active production module lost coverage; `routers/agents.py` signature-test gap logged in `REM-08`. |
| `tests/test_usage.py` | **Edited** | Replaced hardcoded `'2026-03-22'`/`'2026-03-21'` dates with deterministic UTC current-month / 30-day dates (`_window_dates()`) and added `test_usage_excludes_stale_rows_outside_window`. | Yes — all original assertions (`350000`, `17000`, `15`, 2 distinct dates, model/key breakdowns) preserved intact and strengthened with explicit stale-date exclusion guard. |
| `tests/test_export.py` | **Edited** | Replaced hardcoded `'2026-03-24'` in `test_export_usage_with_data` with SQLite `date('now')` (matching `test_export_worklog_with_data` on line 58 of the same file). | Yes — all assertions preserved identically. |
| `tests/commercial/test_c001b_authority_boundaries.py` | **Added** | Isolated test-only synthetic security acceptance harness exercising W2/W3/G3 single-org authority boundaries (`11/11` passing). | Test-only contract simulation; zero production runtime files touched. |

---

## 6. Private Checklist Custody Record (Opaque IDs Only)

No private findings, secrets, live hostnames, or credential rotation records are stored in Git or loaded into AI context:
- **C001 Public Opaque Refs Referenced:** `SEC-PRIV-01` through `SEC-PRIV-12`, `IP-PRIV-01`, `IP-PRIV-02`, `IP-PRIV-05` (originally catalogued in owner-accepted `5ead813d:reports/commercial/RIALU-C001/report.md`).
- **Owner-Operated Private Hygiene Checklist IDs:** `PRIV-HYG-01` through `PRIV-HYG-06` (defined in [remediation-register.md](remediation-register.md) §3).
- **Custody & Verification Status:** **`OWNER_CUSTODY_UNVERIFIED_OFF_GIT`** — owned and operated strictly outside this repository by the owner; not executed or claimed verified by RIALU-C001-B.
