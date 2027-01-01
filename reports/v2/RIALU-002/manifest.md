# RIALU-002 — Engineering Manifest & Pinned Commit Audit

## 1. Pinned Git References & Ancestry

| Reference | SHA / Value | Verification |
| --- | --- | --- |
| **Wave 7 Registration Branch** | `origin/dev/v2.0-wave7-spec` | Exact pinned ref |
| **Wave 7 Registration Commit** | `f9ae3b0e5886b5cd0ce932c71935fa30af8c76cc` | Ancestor of HEAD (`YES`) |
| **Accepted Non-Privileged W5 Baseline** | `8a93f5e0dce6c6b426371d5b3f1e981f4ef6fb4b` | Merged `--no-ff` (`YES`, 0 conflicts) |
| **W5 Tested Candidate Commit / Tree** | `8b9fc59c4e8dfecc254e9e7e46a498cf1187beff` / `206978abfeb9779adbfe43b459611369b1b4532a` | Verified exact tree & 5-file report-only delta `8b9fc59c..8a93f5e0` |
| **`RIALU-000-R3` / `R3-REVIEW` Ancestry** | `7ba809a`, `be4359a4b792cb8350877a5acd97452d7c7a894d` | Excluded (`NO` — zero R3/R4 ancestry) |
| **Clean Merge Base Commit** | `c19c110479e0bf0d8ebc8c39250be488ac2f8294` | `f9ae3b0e` + `--no-ff 8a93f5e0` |
| **Exact Tested Implementation Commit** | `2f259c316bd22a08ebe9707764f329e91ddd96c1` | Tested `622/622` green |
| **Exact Tested Tree SHA** | `613156be62077a6ed67059d07996a596736b3973` | Frozen code + test snapshot |
| **Execution Branch & Worktree** | `dev/v2.0-rialu-002` at `/home/Projects/rialu-wt-002` | Isolated CPU-only worktree; all 7 sibling worktrees clean (`0` dirty files) |

## 2. Exclusive File Inventory (`c19c1104..HEAD`)

### Implementation Package (`v2_ideas/`)
- `v2_ideas/__init__.py` — Public package exports (62 symbols, stdlib-only import clean)
- `v2_ideas/models.py` — Domain vocabularies, typed exceptions, link/tag/priority/citation validators
- `v2_ideas/access.py` — Synthetic `AccessContext` (`owner`, `assistant`, `viewer`), fail-closed visibility & write guards
- `v2_ideas/service.py` — Ideas, lifecycle transitions, owner prose preservation, investigation notebooks, immutable contributions & contradictions
- `v2_ideas/recall.py` — Local SQLite & synthetic fixture recall connectors, transparent match rationale, anti-name-only-merge guard
- `v2_ideas/decisions.py` — Non-privileged DEC-001 `state="proposal"` decision workflow (all 5 choices), deferral retrieval, reopen/extend, infrastructure invariant snapshot
- `v2_ideas/search_export.py` — Scoped search & scoped JSON/Markdown export excluding restricted notes/citations/canaries/counts
- `v2_ideas/demo_fixtures.py` — Reproducible synthetic end-to-end fixture from one sentence to reasoned decision proposal
- `v2_ideas/demo_ui.html` — Unmounted keyboard-operable semantic HTML demo with 5 palettes (`Dark`/`Light`/`Paper`/`Contrast`/`System`), visible focus, labels, reflow, and honest a11y disclosure
- `v2_ideas/demo_app.py` — Loopback-only (`127.0.0.1`) standalone HTTP demo server & testable controller over disposable SQLite

### Test Suite (`tests/v2/test_rialu_002_*.py`)
- `tests/v2/test_rialu_002_g1_ideas_and_notebooks.py` (`5` tests)
- `tests/v2/test_rialu_002_g2_contributions_provenance_and_recall.py` (`5` tests)
- `tests/v2/test_rialu_002_g3_decision_proposals.py` (`5` tests)
- `tests/v2/test_rialu_002_g4_search_export_and_demo.py` (`5` tests)

### Report-Only Delta (`2f259c31..HEAD`)
- `reports/v2/RIALU-002/report.md`
- `reports/v2/RIALU-002/demo-instructions.md`
- `reports/v2/RIALU-002/manifest.md`
- `reports/v2/RIALU-002/test-manifest.txt`
- `briefs/RIALU-002.md` (`Status: ready` -> `Status: done` for bounded Wave 7 scope)

## 3. Protected Paths Audit

Zero edits confirmed across all forbidden/shared paths:
`v2_observations/*`, `v2_records/*`, `db.py`, `main.py`, `slugs.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*`, `static/*`, `agent/*`, `cli/*`, `tools/v2_policy/*`, `docs/v2/contracts/*`.
