# RIALU-BUILD-001 — Internal v2 Integration Preparation, Independent Authority Review & `RIALU-001` Handoff Report

**Brief:** [briefs/RIALU-BUILD-001.md](../../../briefs/RIALU-BUILD-001.md)
**PRD:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Owner Direction:** [docs/v2/owner-direction-2026-12-30.md](../../../docs/v2/owner-direction-2026-12-30.md)
**Date:** 2026-12-30
**Registration Branch / Commit:** `origin/dev/v2.0-build-prep` @ `8cef7d377efd64dab42ae4c81cd47b906179b163`
**Execution Branch:** `integration/rialu-build-001` (isolated CPU-only worktree; zero mutations to existing worktrees, active services, or other branches)
**Brief Status (`briefs/RIALU-BUILD-001.md`):** `done` *(strictly for this preparation brief's own passed G0–G4 scope; all merges, implementations, and privileged releases remain held)*
**Preparation Brief Engineering Verdict:** **`PASS_ENGINEERING`** *(G0–G4 `PASS`)*
**`RIALU-000-R1` (`22b95ca2`) Independent Review Verdict:** **`REVISION_RECOMMENDED`** *(bounded corrective successor `RIALU-000-R2` recommended for confirmed model defects `SEC-R1-01`–`SEC-R1-16`; no silent edits)*
**Owner Review / Acceptance Status:** **`PENDING`** *(for `RIALU-000-R1`/R2, integration base, QA candidate `a191b2e9`, `RIALU-001` scope/amendments, `TIMIRE-SEC-001` G1 release, and `RIALU-SEC-001` path release)*

> **Public Repository Hygiene & Non-Claims Notice:** This report uses sanitized host resource metrics and synthetic identities only. No credentials, live endpoints, private hostnames/paths, running workload command lines, or actionable exploit steps are published. Zero production code, migrations, agents, deployments, sibling repositories, or other brief statuses were altered.

---

## 1. Reviewer Identity & Independence Attestation

- **Independent Review Execution:** Conducted on 2026-12-30 in an independent session (Antigravity / Gemini Neon, corroborated by a dedicated read-only security-auditor subagent pass), distinct from the 2026-12-24 authoring sessions that produced `RIALU-000-R1` (`22b95ca2` / `d92041e0`), `RIALU-AUDIT-001` (`ba00f941`), and `RIALU-C001-B-R1` (`a191b2e9` / `ee255d42`).
- **Isolation:** All G1 security inspection and synthetic adversarial tests executed read-only against a detached disposable checkout of `22b95ca2`. All G2 candidate integration and qualification tests executed on a separate detached disposable checkout rooted at `8cef7d37`. Both disposable checkouts were removed prior to final push verification.

---

## 2. Gate-by-Gate Verdicts

| Gate | Verdict | Summary & Companion Deliverable |
| --- | --- | --- |
| **G0 — Pin and reconcile** | **`PASS`** | Fetched `origin` without mutating any existing worktree; verified all 9 pinned SHAs across Rialú and Timire (`8cef7d37`, `fd6522ad`, `ba00f941`, `d92041e0`, `22b95ca2`, `ee255d42`, `a191b2e9`, `0d2d503c`, and Timire W0 `49dd3ab1`); verified exact commit ancestry and branch deltas (`0` unexpected drift or conflicting file paths); read PRD v2 and brief closing rules; verified CPU-only headroom with zero GPU or active-workload disruption. |
| **G1 — Independent 000-R1 security review** | **`PASS`** *(review gate complete; target `22b95ca2` rated `REVISION_RECOMMENDED`)* | Independently audited `policy-schema-v2.json`, `policy-v2.json`, `tools/v2_policy/{models,store,evaluator}.py`, `docs/v2/*`, and all 6 `tests/v2/*` files at `22b95ca2`. Re-ran `tests/v2/` (`64/64 pass`, `88%` coverage), full baseline (`1` unfiltered collection error; `466 passed, 6 failed` filtered), Draft 2020-12 schema check, stdlib-only import, and `19` novel synthetic adversarial probes across all 10 G1 dimensions. Surfaced **18 structured findings** (`3 Critical, 6 High, 6 Medium, 3 Low/Info`) and recommended bounded corrective successor **`RIALU-000-R2`** rather than silent edits, plus explicit production requirements for `008`/`SEC`/`Timire`. See [g1-security-review.md](g1-security-review.md). |
| **G2 — Prepare integration candidate** | **`PASS`** | Constructed disposable Stage A (`b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3`) and Stage B (`be49e868c01d40bbd49a9b511d75b0fcb6d043da`, with separately applied `a191b2e9`) from `8cef7d37` with `0` conflicts and `0` commercial-only files. Preserved status history and reconciled 5 semantic doc overlaps explicitly. Independently audited QA candidate `a191b2e9` (`RECOMMEND_ACCEPT_TEST_ONLY_CANDIDATE`). Ran unfiltered full suite on Stage B: **`477 passed, 0 failed, 0 skipped, 0 collection errors`** across `41` test files and `5` timezone boundaries (`UTC`, `Pacific/Kiritimati`, `Pacific/Honolulu`, `Europe/Dublin`, `America/Los_Angeles`). Saved exact replay recipe, rollback plan, and full 477-test ID manifest; zero merges/cherry-picks into `dev/v2.0` or `main`. See [candidate-manifest.md](candidate-manifest.md), [qa-disposition.md](qa-disposition.md), and [candidate-test-ids.txt](candidate-test-ids.txt). |
| **G3 — Prepare `RIALU-001` handoff** | **`PASS`** | Verified `0`-runtime-file delta from `AUDIT-001` base (`fd6522ad`) to `8cef7d37`; reconciled all `AUDIT-001` proposed amendments (`A-01a`..`A-11`, including `schema_migrations`, `slugs.py` / `project_slug_history`, and `deploy_history` split ownership) as `APPROVE` / `REVISE` / `DEFER`; mapped `RIALU-DEC-001` across `001`/`004`/`006`/`007` preserving one private authority and zero production funding seed; defined strict no-overlap path ownership across `000-R2`, `001`, `005`, `008`, `RIALU-SEC-001`, `TIMIRE-SEC-001`, and `COST-001`; specified early `GATE-008-PARITY-0` fixture gate and dependency-based next assignment sequence. See [amendment-and-ownership-matrix.md](amendment-and-ownership-matrix.md) and [rialu-001-handoff.md](rialu-001-handoff.md). |
| **G4 — Stop for bounded decisions** | **`PASS`** | Assembled complete public-safe evidence pack in `reports/v2/RIALU-BUILD-001/`, pinned exact candidate tree hashes and replay recipe, recorded reviewer independence and separate owner-acceptance states, flipped only `briefs/RIALU-BUILD-001.md` to `done` for its own passed scope, verified staged paths and remote tip, and stopped for owner review. |

---

## 3. G0 Pin, Ancestry & Host Resource Verification (Sanitized)

### 3.1 Pinned Commit Verification

| Artifact | Expected / Pinned SHA | Verified Ref / Lineage | Status |
| --- | --- | --- | --- |
| Registration branch tip | `8cef7d377efd64dab42ae4c81cd47b906179b163` | `origin/dev/v2.0-build-prep` (parent `fd6522ad`) | **VERIFIED** |
| v2 Programme base | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | `origin/dev/v2.0` (descendant of `origin/main` `8ca353fc` via `a796add5`) | **VERIFIED** |
| Accepted `RIALU-AUDIT-001` | `ba00f94171f6549806a4ac2433bb144f4cadd0d6` | `origin/research/rialu-audit-001` (parent `fd6522ad`) | **VERIFIED** |
| `RIALU-000-R1` report | `d92041e00f6f658996929af7c1c996aa236405de` | `origin/dev/v2.0-rialu-000-r1` (`a796add5 -> 3439ae5c -> 41656eb7 -> 22b95ca2 -> d92041e0`) | **VERIFIED** |
| `RIALU-000-R1` tested impl | `22b95ca2b080fd448133fe0435c12c36bcf4ed2d` | Parent of `d92041e0` | **VERIFIED** |
| QA report (`C001-B-R1`) | `ee255d42978ba7b0df1a1ecd9eee962f58790337` | `origin/integration/c001-b-r1` (`fd6522ad -> 39ef5379 -> a191b2e9 -> ee255d42`) | **VERIFIED** |
| QA test-only candidate | `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` | Parent of `ee255d42` (3 test files only; excludes `39ef5379` & `ee255d42`) | **VERIFIED** |
| Decision authority addendum | `0d2d503caaf043963aa854a896feb7bddf64666d` | `origin/dev/v2.0-decision-authority` (parent `fd6522ad`) | **VERIFIED** |
| Timire W0 (`TIMIRE-SEC-001`) | `49dd3ab1e25ed03f994b62a056f530a9bfc3929b` | `todd427/timire` `origin/security/timire-sec-001` (inspected read-only; G1 `BLOCKED`) | **VERIFIED** |

### 3.2 Host & Isolation Verification (Sanitized)
- **Compute & Memory:** Linux x86_64 host, 24 CPU cores (24 threads), 62 GiB total RAM (~58 GiB available), ~2.4 TiB free disk, baseline 1m/5m/15m load `0.06 / 0.09 / 0.06`.
- **Execution Mode:** Strictly **CPU-only**. Existing GPU processes and active background services were observed read-only and completely undisturbed (`0` GPU allocations, `0` restarts, `0` network side effects).
- **Worktree Hygiene:** Primary repository worktree (`main` @ `8ca353fc`) remained clean and untouched throughout. Execution ran exclusively in a new isolated worktree on branch `integration/rialu-build-001`; disposable G1/G2 checkouts and disposable test virtualenvs lived strictly outside tracked worktrees and were cleaned up after qualification.

---

## 4. Candidate Receipt & Replay Summary

- **Stage A (Pre-QA Proposed Integration Tree):** `b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3` (`8cef7d37` + merges of `d92041e0`, `ba00f941`, `0d2d503c`; `0` conflicts; `0` commercial files; `466 passed, 6 failed` filtered, `1` unfiltered collection error).
- **Stage B (With Separate QA Test-Only Candidate `a191b2e9`):** `be49e868c01d40bbd49a9b511d75b0fcb6d043da` (`0` conflicts; `0` commercial files; **`477 passed, 0 failed, 0 skipped, 0 errors`** unfiltered across `5` timezones).
- **Replay & Rollback:** Exact shell replay commands and rollback steps are documented in [candidate-manifest.md](candidate-manifest.md#4-exact-replay-recipe-disposable-worktree). No integration branch has been pushed or merged onto `dev/v2.0` or `main`.

---

## 5. Bounded Owner Decisions Requested

All real authority, privileged implementation, branch merges, rollouts, and production acceptance remain **HELD**. Explicit owner decisions are requested on the following five bounded items:

1. **`RIALU-000-R1` (`22b95ca2` / `d92041e0`) Disposition (`PENDING`):**
   - Review [g1-security-review.md](g1-security-review.md) (`3 Critical, 6 High, 6 Medium, 3 Low/Info` findings).
   - **Recommended decision:** Do **not** accept `22b95ca2` as the final authority contract yet; authorise a bounded corrective successor **`RIALU-000-R2`** fixing `SEC-R1-01`–`SEC-R1-16` with regression tests (`SEC-R1-18`), followed by independent re-verification and explicit owner acceptance.
2. **Integration Base & QA Candidate (`a191b2e9`) Approval:**
   - Approve whether to create the next internal v2 integration base from **Stage A** (`b72d13fc...`) + separate cherry-pick of test-only QA candidate **`a191b2e9`** -> **Stage B** (`be49e868...`, `477/477` green unfiltered, zero commercial leakage), per [qa-disposition.md](qa-disposition.md) and [candidate-manifest.md](candidate-manifest.md).
3. **`RIALU-001` Scope & Proposed Brief Amendments:**
   - Approve, revise, or defer the specific amendment dispositions (`A-01a`..`A-11`, notably `schema_migrations`, `slugs.py`/`project_slug_history`, `deploy_history` split to `COST-001`, and `RIALU-DEC-001` schema seam) in [amendment-and-ownership-matrix.md](amendment-and-ownership-matrix.md).
   - Authorise `RIALU-001` execution on the approved integration base per [rialu-001-handoff.md](rialu-001-handoff.md) (strictly additive persistence + simulated private seam; zero privileged runtime mutations).
4. **Separate Release of `TIMIRE-SEC-001` G1 (`todd427/timire`) & Early `GATE-008-PARITY-0`:**
   - Keep `TIMIRE-SEC-001` G1 **`BLOCKED`** until `RIALU-000-R2` is owner-accepted and `GATE-008-PARITY-0` (shared signed grant / claim / receipt / P06a fixture pack + framework/compatibility decisions on wire signatures, `foxxe-mcp` pin bump `0.5.2 -> 0.6.2+`, and legacy CLI mode) is independently reviewed and approved.
5. **Separate Release of `RIALU-SEC-001` Shared Paths:**
   - Approve the strict no-overlap path ownership table in [amendment-and-ownership-matrix.md §2](amendment-and-ownership-matrix.md#2-strict-no-overlap-path-ownership--cross-repo-boundary-matrix) and separately release `RIALU-SEC-001` (`REM-05`, `REM-08`) once `RIALU-000-R2` is accepted.

---

## 6. Deliverable Index & Rollback

### Allowed Files Committed on `integration/rialu-build-001`
- `briefs/RIALU-BUILD-001.md` (`**Status:** ready -> done`, scoped strictly to G0–G4 preparation)
- `reports/v2/RIALU-BUILD-001/report.md` *(this report)*
- `reports/v2/RIALU-BUILD-001/g1-security-review.md`
- `reports/v2/RIALU-BUILD-001/candidate-manifest.md`
- `reports/v2/RIALU-BUILD-001/candidate-test-ids.txt`
- `reports/v2/RIALU-BUILD-001/qa-disposition.md`
- `reports/v2/RIALU-BUILD-001/amendment-and-ownership-matrix.md`
- `reports/v2/RIALU-BUILD-001/rialu-001-handoff.md`

### Rollback
This execution branch contains documentation/evidence artifacts and its own brief status flip only (`0` runtime code, test, schema, config, or sibling brief changes). Rollback is `git reset --hard 8cef7d377efd64dab42ae4c81cd47b906179b163` or deleting branch `integration/rialu-build-001`.
