# Wave 3 Canonical Provisional Baseline Receipt (`G-base`)

**Date:** 2026-12-30
**Branch:** `integration/rialu-v2-baseline-w3`
**Author / Executor:** Poppy (CPU-only, isolated worktree)
**Status:** **PROVISIONAL DEVELOPMENT BASELINE ONLY — NOT AN ACCEPTED AUTHORITY CONTRACT** *(not merged into `main` or `dev/v2.0`; no production changes, live authority, or external side effects)*
**Spec / Registration:** `origin/dev/v2.0-wave3-spec` @ `6b90a6da586dcccba97e6679f72d5498c536bfd4` ([docs/v2/wave3-execution.md](../../../docs/v2/wave3-execution.md), [docs/v2/owner-disposition-build-001-2026-12-30.md](../../../docs/v2/owner-disposition-build-001-2026-12-30.md))

---

## 1. Pinned Source SHAs & Origin Verification

All source commits were verified against `origin` (`https://github.com/todd427/rialu`) via `git ls-remote origin` prior to reconstruction, and `integration/rialu-v2-baseline-w3` was verified absent on both local refs and `origin` prior to creation:

| Role | Source Ref | Verified Commit SHA | Merge / Replay Mode |
| --- | --- | --- | --- |
| **Registration base** | `origin/dev/v2.0-build-prep` | `8cef7d377efd64dab42ae4c81cd47b906179b163` | Detached worktree base |
| **Authority reference model + R1 report** | `origin/dev/v2.0-rialu-000-r1` | `d92041e00f6f658996929af7c1c996aa236405de` *(tested impl: `22b95ca2b080fd448133fe0435c12c36bcf4ed2d`)* | `git merge --no-ff` |
| **Accepted source/offline audit** | `origin/research/rialu-audit-001` | `ba00f94171f6549806a4ac2433bb144f4cadd0d6` | `git merge --no-ff` |
| **Decision authority addendum** | `origin/dev/v2.0-decision-authority` | `0d2d503caaf043963aa854a896feb7bddf64666d` | `git merge --no-ff` |
| **QA test-only candidate** | Commit in `origin/integration/c001-b-r1` (`ee255d42`) | `a191b2e9c2b90b0727ee6fafb17cd6569492d17e` *(single commit only)* | `git cherry-pick -x` |
| **Wave 3 spec registration** | `origin/dev/v2.0-wave3-spec` | `6b90a6da586dcccba97e6679f72d5498c536bfd4` *(verified descendant of BUILD-001 `4ba9e1a676139e2b25e61bccacc4801244c3c027` and `8cef7d37`)* | `git merge --no-ff` |

---

## 2. Deterministic Tree Verification

Every stage matched the exact required deterministic Git tree hash (`HEAD^{tree}`) from `BUILD-001` `candidate-manifest.md` §4 with zero merge or cherry-pick conflicts:

| Stage | Commit SHA on `integration/rialu-v2-baseline-w3` | Deterministic Tree Hash (`HEAD^{tree}`) | Expected Tree Hash | Result |
| --- | --- | --- | --- | --- |
| **Base (`8cef7d37`)** | `8cef7d377efd64dab42ae4c81cd47b906179b163` | `28184ac13169f57013656bfc55095eda8a7f4bc4` | `28184ac13169f57013656bfc55095eda8a7f4bc4` | **EXACT MATCH** |
| **Stage A (Pre-QA)** | `6cd55b3f84cd4d491adef926dc5a7c1772213969` | `b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3` | `b72d13fc120d1b67ba22dc30f59bbb5a276dd5a3` | **EXACT MATCH** |
| **Stage B (With `a191b2e9`)** | `bc226738f83a04797f657d9c48924a729a3e8559` | `be49e868c01d40bbd49a9b511d75b0fcb6d043da` | `be49e868c01d40bbd49a9b511d75b0fcb6d043da` | **EXACT MATCH** |
| **Pre-Receipt Baseline (`Stage B + 6b90a6da`)** | `24dac099301bbdf097da7b884317064a8b4e7c5b` | `7f943744ce42a24a3262bd0e01010d9ff7485ecf` | Stage B + 13 non-runtime docs/briefs/reports | **VERIFIED** |

---

## 3. Delta Audit (`Stage B -> Pre-Receipt`) & Commercial Exclusion Check

`git diff --stat bc226738f83a04797f657d9c48924a729a3e8559..24dac099301bbdf097da7b884317064a8b4e7c5b` confirmed **13 files changed** (`+1201 / -3`), strictly restricted to `BUILD-001` evidence/status and Wave 3 registration docs/briefs:

- `briefs/RIALU-000-R2.md`
- `briefs/RIALU-001.md`
- `briefs/RIALU-BUILD-001.md`
- `briefs/RIALU-COST-001-PREP.md`
- `docs/v2/owner-disposition-build-001-2026-12-30.md`
- `docs/v2/wave3-execution.md`
- `reports/v2/RIALU-BUILD-001/amendment-and-ownership-matrix.md`
- `reports/v2/RIALU-BUILD-001/candidate-manifest.md`
- `reports/v2/RIALU-BUILD-001/candidate-test-ids.txt`
- `reports/v2/RIALU-BUILD-001/g1-security-review.md`
- `reports/v2/RIALU-BUILD-001/qa-disposition.md`
- `reports/v2/RIALU-BUILD-001/report.md`
- `reports/v2/RIALU-BUILD-001/rialu-001-handoff.md`

- **Runtime diff vs Stage B:** `0` files.
- **Competing commercial harness or commercial docs (`git ls-files | grep -i commercial`):** `0` files.

---

## 4. Isolated Qualification Run & Exact Tool Versions

Executed in a fresh isolated disposable virtualenv on CPU-only Linux x86_64 (`24` cores, `62 GiB` RAM, `~58 GiB` available, system timezone `GMT`):

### Tool & Dependency Versions
- **Git:** `2.43.0`
- **Python:** `3.12.3`
- **pytest:** `9.2.0` (`pytest-asyncio==1.5.0`, `anyio==4.17.0`, `pluggy==1.7.0`)
- **Core dependencies:** `fastapi==0.170.6`, `starlette==1.11.2`, `httpx==0.29.0`, `pydantic==2.14.4`, `foxxe-mcp==0.6.2`, `mcp==1.30.0`, `PyJWT==2.15.1`, `cryptography==51.0.1`, `jsonschema==4.26.0`, `APScheduler==3.11.4`, `websockets==17.4`, `psutil==7.2.2`, `uvicorn==0.58.0`, `python-multipart==0.0.37`

### Full Unfiltered Suite Result
- **Command:** `RIALU_TEST=1 <disposable-venv>/bin/python -m pytest tests/ -v --tb=short`
- **Result:** **`477 passed, 0 failed, 0 skipped, 0 errors`** (`12` known pre-existing non-blocking warnings; duration `17.21s`, exit code `0`).
- **v2 Policy Suite Subset (`tests/v2/`):** `64 passed, 0 failed, 0 skipped`.

---

## 5. Consumer Pin & Verification Instructions (Poppy, Lily, Tulip)

This receipt commit is the sole commit added on top of pre-receipt commit `24dac099301bbdf097da7b884317064a8b4e7c5b` (`tree 7f943744ce42a24a3262bd0e01010d9ff7485ecf`) on `origin/integration/rialu-v2-baseline-w3`.

To consume this canonical baseline:
1. `git fetch origin integration/rialu-v2-baseline-w3`
2. Pin exact remote tip `BASE_SHA=$(git rev-parse origin/integration/rialu-v2-baseline-w3)`
3. Verify parent commit is `24dac099301bbdf097da7b884317064a8b4e7c5b`, parent tree is `7f943744ce42a24a3262bd0e01010d9ff7485ecf`, and Stage B ancestor `bc226738f83a04797f657d9c48924a729a3e8559` has tree `be49e868c01d40bbd49a9b511d75b0fcb6d043da`, with the sole diff `HEAD~1..HEAD` being `reports/v2/WAVE3-BASELINE/receipt.md`.
4. Branch your isolated execution worktree directly from `$BASE_SHA` (`dev/v2.0-rialu-000-r2`, `dev/v2.0-rialu-001`, or `research/rialu-cost-001-prep`). Do not merge into `main` or `dev/v2.0`.
