# RIALU-002 — Ideas & Research Investigations (Wave 7 Bounded Qualification Report)

**Date:** 2026-12-30  
**Brief:** [briefs/RIALU-002.md](../../../briefs/RIALU-002.md) (`Status: done` — bounded Wave 7 scope)  
**Controlling Owner Receipt:** [docs/v2/owner-disposition-wave6-2026-12-30.md](../../../docs/v2/owner-disposition-wave6-2026-12-30.md)  
**Execution Branch:** `dev/v2.0-rialu-002`  
**Isolated Worktree:** `/home/Projects/rialu-wt-002` (Poppy, CPU-only Linux x86_64)  
**Pinned Wave 7 Registration Commit:** `f9ae3b0e5886b5cd0ce932c71935fa30af8c76cc` (`origin/dev/v2.0-wave7-spec`)  
**Pinned Accepted Non-Privileged Baseline:** `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` (`origin/integration/rialu-w5-integration-001`; tested `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff`, tree `206978abfeb9779adbfe43b459611369b1b4532a`)  
**Clean `--no-ff` Merge Commit:** `c19c110479e0bf0d8ebc8c39250be488ac2f8294`  
**Exact Tested Implementation Commit:** `2f259c316bd22a08ebe9707764f329e91ddd96c1` (`tree 613156be62077a6ed67059d07996a596736b3973`)  
**Engineering Verdict:** **`PASS_ENGINEERING`** *(Wave 7 bounded non-privileged scope ONLY — broader original live/privileged/unified-UI obligations explicitly deferred below)*  
**Owner Review:** **`PENDING`**

> **BOUNDED SCOPE NOTICE:** This implementation delivers working disposable-SQLite persistence, scoped local service APIs, synthetic related-record recall, non-privileged DEC-001 decision proposals (`state="proposal"` only), scoped search/export, and an unmounted standalone keyboard-operable local demo strictly inside `v2_ideas/`. Zero shared persistence or migration schemas were modified, zero existing routers or static assets were mounted/edited, zero live Mnemos/Git/network calls exist, zero infrastructure/projects/repos/jobs are provisioned, and zero privileged `approved`/`revoked` DEC-001 mutations occur.

---

## 1. Gate-by-Gate Verdicts (G0–G5)

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Preflight & Baseline** | **`PASS`** | Isolated CPU-only worktree `/home/Projects/rialu-wt-002` created on Poppy (`24` cores, `58 GiB` available RAM, `2.4 TB` free disk) at exact registration SHA `f9ae3b0e5886b5cd0ce932c71935fa30af8c76cc`, merged `--no-ff` W5 baseline `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` (`c19c1104`, 0 conflicts). Verified W5 report-only delta (`8b9fc59c..8a93f5e0` = 5 report/brief files), W5 tested tree `206978abfeb9779adbfe43b459611369b1b4532a`, exact ancestry, zero `RIALU-000-R3`/`R4` ancestry (`be4359a4`, `7ba809a` absent), all 8 worktrees clean, offline venv `/tmp/rialu-w5-integration-001-venv` (`Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0`), and exact **`602/602`** baseline reproduction (`24.75s`, `12` baseline warnings) plus all 4 frozen expected-RED probe suites (`2` W3 authority, `20` R2 review, `11` COST, `1` W5 backfill). |
| **G1 — Ideas & Investigation Notebooks** | **`PASS`** | Implemented `v2_ideas/models.py`, `v2_ideas/access.py`, `v2_ideas/service.py` over existing `v2_ideas`, `v2_investigations`, `v2_contributions`, and `v2_events` tables (zero schema edits). Supports one-sentence idea capture with optional working title, provenance, validated links, tags, priority, classification, incubation, reasoned closure, reopening, and owner prose preservation without requiring project/repo/machine/deadline/model account. Structured 11 core notebook domains + explicitly optional `commercial_assessment` (`None` when omitted), strict epistemic separation (`owner_prose`, `observation`, `judgement`, `hypothesis`, `missing_evidence`), persistence across connection reopen, malformed input rejection, idempotent retry + conflict detection, atomic savepoint rollback, and 4-thread CAS concurrency (`5/5` G1 tests green). |
| **G2 — Contributions, Provenance & Synthetic Recall** | **`PASS`** | Implemented immutable competing contributions with validated citations (`source_ref`, `author_or_provider`, canonical UTC `observed_at_utc`, `permitted_excerpt`, `access_classification`, `availability`), prohibiting fabricated/placeholder citations and blocking non-owners from authoring/superseding `owner_prose` or writing restricted notes. Revisions via `supersedes_uid` preserve both disagreeing originals and keep missing sources/citations visible. Implemented `v2_ideas/recall.py` (`LocalSqliteRecallConnector`, `SyntheticFixtureRecallConnector`, `suggest_related_records`, `verify_not_name_only_merge`) with transparent match rationale, strict pre-rank/pre-count scope filtering, and hard anti-name-only-merge enforcement (`5/5` G2 tests green). |
| **G3 — Non-Privileged Decision Proposals** | **`PASS`** | Implemented `v2_ideas/decisions.py` over existing DEC-001 seam (`v2_decisions`, immutable `v2_decision_revisions`) strictly enforcing `state="proposal"` and `DEFAULT_INERT_AUTHORITY`. Exercises all 5 choices (`create`, `extend_existing`, `investigate_further`, `defer`, `abandon`) with required rationale and validated reviewed evidence contribution IDs/versions, deferral retrieval by UTC date window and/or tag, reopen/extend preserving all prior revisions immutably (SQLite trigger verified), and non-provisioning project preparation links (`work_started=False`, `project_provisioned=False`). Verified zero mutations across all 13 prohibited infrastructure/project/job/run/session tables, fail-closed rejection of `approved`/`revoked`, and denied-scope mutation blocking (`5/5` G3 tests green). |
| **G4 — Scoped Search, Export & Accessible Standalone Demo** | **`PASS`** | Implemented `v2_ideas/search_export.py`, `v2_ideas/demo_fixtures.py`, `v2_ideas/demo_ui.html`, and `v2_ideas/demo_app.py`. Scoped search and JSON/Markdown export withhold restricted notes, citations, canary tokens, snippets, and counts without count-oracle leakage. Built standalone unmounted loopback-only (`127.0.0.1`) demo over disposable SQLite with full end-to-end synthetic fixture, semantic HTML5 landmarks, skip link, keyboard-operable native controls, explicit `<label for>` for every input and all 5 decision radio choices (`fieldset`/`legend`), `:focus-visible` outlines, status words alongside badges, reflow CSS, 5 product palettes (`Dark`, `Light`, `Paper`, `Contrast`, `System`), and honest disclosure of untested manual AT/WCAG 2.2 AAA aspects (`5/5` G4 tests green). |
| **G5 — Final Qualification, Hygiene & Handoff** | **`PASS`** | Full unfiltered suite on tested commit `2f259c31`: **`622 passed, 0 failed, 0 skipped, 0 errors`** (`26.33s`, `12` pre-existing warnings, `0` new warnings). All 4 frozen probe suites unchanged (`1 passed / 2 failed` W3, `20 failed` R2, `11 failed` COST, `1 failed` W5 backfill — all genuine invariant failures, `0` crashes/setup errors). Stdlib-only `python3 -I` imports pass in multiple orders. Exclusive-path audit confirms zero edits to any protected/shared file, all 6 migration checksums intact, 23 v1 default / 51 opt-in tables intact, 87 HTTP / 5 WS / 7 MCP routes unchanged, and `0` public-repo hygiene hits. Report-only delta committed above `2f259c31`, pushed to `origin/dev/v2.0-rialu-002` only, remote SHA verified, stopped for owner review. |

---

## 2. Dependencies, Commands & Test Progression (`TZ=UTC RIALU_TEST=1`)

### 2.1 Environment & Runtime Dependencies
- **Host:** Poppy (`Linux 7.0.0-42-generic x86_64`, CPU-only, `24` cores, `58 GiB` available RAM, `2.4 TB` free disk).
- **Test Environment:** Offline virtualenv `/tmp/rialu-w5-integration-001-venv` (`Python 3.12.3`, `SQLite 3.45.1`, `pytest 9.2.0`, `FastAPI 0.170.6`, `Pydantic 2.14.4`, `jsonschema 4.26.0`).
- **Package Dependencies (`v2_ideas/`):** **Python stdlib + existing `v2_records`, `slugs`, `db` ONLY** (zero new third-party dependencies; verified via `/usr/bin/python3 -I`).

### 2.2 Test Count Hypothesis vs Observed Results
- **Baseline Reproduced (G0 at `c19c1104`):** `602 passed, 0 failed, 0 skipped, 12 warnings` (`24.75s`).
- **Added RIALU-002 Tests (`tests/v2/test_rialu_002_*.py`):** `20` tests across 4 files (`5` G1 + `5` G2 + `5` G3 + `5` G4).
- **Final Unfiltered Suite (at tested commit `2f259c31`):** **`622 passed, 0 failed, 0 skipped, 0 errors`** (`26.33s`, `12` pre-existing warnings, `0` new warnings; `602 + 20 = 622`, `0` dropped assertions).

| Suite | Command (`TZ=UTC RIALU_TEST=1`) | Observed Result | Notes |
| --- | --- | --- | --- |
| **G0 Baseline (pre-implementation)** | `$PY -m pytest -q --tb=short` | **`602 passed, 0 failed`** (`24.75s`) | Exact match to accepted W5 baseline |
| **Final Full Unfiltered Suite (`2f259c31`)** | `$PY -m pytest -q --tb=short` | **`622 passed, 0 failed, 0 skipped`** (`26.33s`) | `602` baseline + `20` RIALU-002 tests; `0` new warnings |
| **RIALU-002 Subset (`2f259c31`)** | `$PY -m pytest -q --tb=short tests/v2/test_rialu_002_*.py` | **`20 passed, 0 failed`** (`1.51s`) | Covers G1, G2, G3, G4, loopback demo, a11y structure, isolation |
| **Stdlib-Only Import Check** | `/usr/bin/python3 -I -c "import v2_ideas, v2_records, slugs"` (2 orders) | **`PASS`** | Zero third-party deps or circular imports |
| **W3 Known-Defect Probes (Frozen)** | `$PY -m pytest -q --tb=no tests/w3_integration/known_defect_probes_red.py` | **`1 passed, 2 failed`** (`0.18s`) | Unchanged; 2 R2 authority reds expected (not counted as green) |
| **R2 Review Red Suite (Frozen)** | `$PY -m pytest -q --tb=no tests/r2_review/red_findings_r2_review.py` | **`20 failed, 0 passed`** (`0.07s`) | Unchanged; genuine invariant assertions |
| **COST-001-PREP Red Suite (Frozen)** | `$PY -m pytest -q --tb=no tests/cost_prep/desired_invariants_red.py` | **`11 failed, 0 passed`** (`0.56s`) | Unchanged; genuine billing/deploy invariants |
| **W5 Backfill Probe (Frozen)** | `$PY -m pytest -q --tb=no tests/w5_integration/known_defect_probes_red.py` | **`1 failed, 0 passed`** (`0.07s`) | Unchanged; `DEF-W5-BACKFILL-01` remains separate blocker |

---

## 3. Protected Boundaries & Public Hygiene Audit

- **Exclusive Writable Paths Verified:** Only `v2_ideas/*`, `tests/v2/test_rialu_002_*.py`, `reports/v2/RIALU-002/*`, and `briefs/RIALU-002.md` were created or modified.
- **Zero Protected-Path Diff:** `v2_records/*`, `v2_observations/*`, `db.py`, `main.py`, `slugs.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*`, `static/*`, `agent/*`, `cli/*`, `tools/v2_policy/*`, and `docs/v2/contracts/*` have **0 lines changed**.
- **Inherited Guardrails Preserved:** Default `init_db()` creates strictly `23` v1 tables; explicit opt-in `init_db(include_v2=True)` creates strictly `51` tables matching all 6 pinned checksums; exact `87` HTTP / `5` WS / `7` MCP paths; zero imports of `tools.v2_policy`, `routers`, `requests`, `httpx`, `subprocess`, or `socket` in `v2_ideas/*.py`; `DEFAULT_INERT_AUTHORITY` remains fail-closed; `v2_job_proposals` `CHECK (authority_conferred = 0)` remains intact.
- **Public-Repository Hygiene:** Automated scan across all added files for RFC1918/Tailscale IPs, personal emails, live tokens/keys, and private hostnames returned **`0` hits**. All fixtures and demo data are 100% synthetic.

---

## 4. Explicit Limitations & Deferred Original Brief Obligations

The following broader obligations from the original `RIALU-002` brief remain **explicitly deferred** (NOT claimed as complete here):
1. **Live Mnemos & Live Git Recall Connectors:** Only local disposable SQLite and in-memory synthetic fixture connectors are implemented (`v2_ideas/recall.py`). Live Mnemos/Git connector wiring waits on separate assignment (`RIALU-004` / later waves).
2. **Real Authentication & Private Authorization:** `v2_ideas/access.py` enforces **synthetic scoped identity only** (`synthetic_identity=True` mandatory). Real cryptographic user/device authentication and private-verifier enforcement remain held for `RIALU-000-R4` / `RIALU-SEC-001` / `RIALU-008`.
3. **Privileged Owner Decision Approval & Revocation:** All decisions recorded by `v2_ideas/decisions.py` use DEC-001 `state="proposal"` only with `owner_disposition="pending_private_owner_approval"`. Actual `approved`/`revoked` execution waits on `RIALU-007` + accepted authority parity.
4. **Project, Repository, Worktree & Compute Provisioning:** `create` and `extend_existing` record non-provisioning preparation references only (`work_started=False`, `project_provisioned=False`). Actual project/repo creation belongs to `RIALU-003` (currently held on `DEF-W5-BACKFILL-01`).
5. **Unified Browser UI Integration & Router Mounting:** The standalone demo (`v2_ideas/demo_app.py` + `v2_ideas/demo_ui.html`) is strictly unmounted from `main.py`, `routers/`, and `static/`. Unified workspace integration belongs to `RIALU-006`.
6. **Manual Assistive Technology & WCAG 2.2 AAA Evaluation:** Automated structural HTML checks verify landmarks, labels, radio fieldsets, live regions, focus CSS, and palette selectors, but **do NOT constitute WCAG 2.2 AAA compliance**. Manual screen-reader (NVDA/VoiceOver/Orca), high-zoom visual, and forced-colors evaluations are required in `RIALU-006`.

---

## 5. Rollback & Scoped Handoff

- **Rollback to Clean W5 Merge Base:** `git reset --hard c19c110479e0bf0d8ebc8c39250be488ac2f8294`
- **Discard Branch Entirely:** Delete `dev/v2.0-rialu-002` locally and remotely and remove `/home/Projects/rialu-wt-002` (`main`, `dev/v2.0-wave7-spec`, W5 baseline, and all sibling worktrees remain completely untouched).
- **Companion Artifacts:**
  - [demo-instructions.md](demo-instructions.md) — Exact commands to launch and exercise the disposable standalone local demo
  - [manifest.md](manifest.md) — Pinned SHAs, file inventory, exclusive-path proof, and commit chain
  - [test-manifest.txt](test-manifest.txt) — Complete exact nodeid list (`622` auto-collected + `35` separately invoked probe nodeids = `657` total)
- **Owner Review Needed:** Review bounded `RIALU-002` engineering evidence on `dev/v2.0-rialu-002`, verify standalone demo if desired, and issue disposition (`ACCEPTED` or `REVISION_REQUESTED`). Stopped cleanly with no merge to `main` and no deployment.
