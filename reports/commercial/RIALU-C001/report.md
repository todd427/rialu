# RIALU-C001 — Product Readiness and IP Audit Report

**Brief:** [briefs/RIALU-C001.md](../../../briefs/RIALU-C001.md) — Product readiness and IP audit  
**Programme Overview:** [docs/commercial/README.md](../../../docs/commercial/README.md)  
**Target Architecture Reference:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)  
**Audit Date:** 2026-12-24  
**Registration Commit Verified:** `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb` (`commercial/c001`, branching from `origin/commercial/readiness`)  
**Base Production Branch Verified:** `origin/main` @ `8ca353fc3fbabf50e3c4757283767caea7bfabb8`  
**Brief Engineering Verdict:** `PASS_ENGINEERING`  
**Owner Review Status:** `PENDING`

> **Public Repository Disclosure Notice:** This report is safe for publication in a public repository. All sensitive security findings, concrete exploit chains, internal topology details, unrotated operational credential follow-ups, specific third-party trademark conflict analyses, and private repository artifact references are stored **outside Git** in owner-controlled storage and referenced below only by opaque ledger IDs (`SEC-PRIV-01` through `SEC-PRIV-12`, `IP-PRIV-01` through `IP-PRIV-06`). No live services, control endpoints, GPUs, credentials, production databases, or sibling worktrees were accessed or modified during this audit.

---

## Executive Summary

An audit of the actual source repositories and pinned revisions across **Rialú**, **rialu-agent**, **Faire**, **Timire**, **Mnemos**, **git-mcp**, shared library **foxxe-mcp**, and supporting ecosystem repositories establishes four headline conclusions:

1. **Strong single-owner prototype, not yet a commercial multi-tenant product:** Across ~43,000 non-test source lines and 860+ passing offline unit tests (in the tested Python components), the existing suite demonstrates genuine operational maturity for a **single owner**. However, **0 of 14** v2 requirements (`P01`–`P12`, including `P04a` and `P06a`) meet full v2 acceptance criteria today: 5 are *Partially Implemented*, 2 have *Offline Model / Spec Only* on an unmerged branch, and 7 are *Missing*.
2. **Trust-boundary inversion blocks hosted SaaS today (P08):** Today's hosted Rialú instance holds standing credentials and direct remote-execution capabilities (interactive shells, keystroke injection, process termination, session launch) over connected machine agents. Multi-tenancy (`tenant_id`, RBAC, per-tenant keys/stores/queues/vectors) is absent across every audited component.
3. **Unresolved IP, licensing, trademark, and copyleft flags require legal review before commercial commitment:** 10 of 12 audited repositories have **no `LICENSE` file** (including the public `rialu` repository); copyright attribution is split between an individual and a corporate entity with no assignment agreement in repo; 4%–50% of commits per repo are attributed to an AI assistant identity; one copyleft AGPL-3.0 dependency is present in the Mnemos repository; and no product name has formal trademark clearance (with one legacy desktop name carrying high third-party conflict risk — see `IP-PRIV-01`).
4. **The 8–12 week private beta hypothesis is UNVIABLE for full scope, and CONDITIONALLY VIABLE only under a strictly narrowed scope:**
   - Full v2 + hosted multi-tenant Mnemos + desktop shell + WCAG 2.2 AAA requires **30–49 engineer-weeks** (~7.5–12+ months for 1 engineer).
   - A **narrowed local-first / single-organisation self-hosted governance MVP** (Rialú core + hardened agent + hardened Timire P06 + private approval boundary + WCAG 2.2 AA web UI, excluding hosted multi-tenant Mnemos and desktop shell) is estimated at **9–14 engineer-weeks** (borderline compatible with 8–12 weeks only if scope is strictly cut and legal work runs in parallel).
   - A **hosted multi-tenant control plane** (excluding hosted Mnemos) is estimated at **14–21 engineer-weeks** (~3.5–5 months for 1 engineer).

---

## 1. Gate-by-Gate Acceptance Results

| Gate | Requirement | Verdict | Evidence Summary |
| --- | --- | --- | --- |
| **G0** | Pinned inventory | **PASS** | Verified registration commit `1b316f6` on `commercial/c001` and `main` `8ca353f`; cloned and audited authoritative `origin` HEADs of all 6 primary components + 7 supporting components; recorded exact SHAs, code/test metrics, tool versions, and offline test baselines in §2 and [evidence-manifest.json](./evidence-manifest.json). Execution host deviation and unavailable tool checks recorded honestly in §7. |
| **G1** | Capability evidence matrix | **PASS** | Mapped all 14 v2 requirements (`P01`–`P12`, `P04a`, `P06a`) against actual source code, tests, and unmerged v2 branches (`dev/v2.0-rialu-000` @ `3439ae5`) in §3, distinguishing *Implemented & Tested*, *Partial*, *Planned / Offline Model Only*, and *Missing*. |
| **G2** | License/IP inventory and unresolved rights | **PASS** | Audited first-party license presence across 12 repos, verified 47 Python transitive dependency licenses via `pip-licenses`, inspected `Cargo.toml`/`Cargo.lock` (460/524 crates) and container packages, audited git authorship across full histories, and flagged all ownership, copyleft, AI-authorship, trademark, and data-rights items for legal review without asserting clearance (§4; private details in `IP-PRIV-01`–`IP-PRIV-06`). Incomplete Rust `cargo-deny` scan logged explicitly in §7. |
| **G3** | Security gap assessment with private findings | **PASS** | Audited authentication, middleware, WebSocket hubs, agent execution actions, desktop IPC, MCP OAuth, Git cache isolation, and storage boundaries across all 6 primary repos. Summarised safe architectural gaps in §5 and stored 12 detailed private security findings (`SEC-PRIV-01`–`SEC-PRIV-12`) + 6 private IP findings (`IP-PRIV-01`–`IP-PRIV-06`) in owner-controlled storage outside Git. |
| **G4** | Cost and effort ranges | **PASS** | Quantified current single-owner infrastructure baseline from deployment manifests, modelled 3 commercial deployment architectures at 10 / 100 / 1,000 tenants, listed non-infrastructure commercial costs, broke down engineering gaps across 8 workstreams with explicit assumptions, and tested the 8–12 week beta hypothesis (§6). |
| **G5** | Owner decision on viable scope | **NOT_RUN** | **Owner decision gate (`Owner Review Status: PENDING`).** Engineering decision package — 3 scoped options, legal/security prerequisites, and recommended next step — is delivered in §8. An engineering verdict never substitutes for owner approval; C003 remains `held` until owner acceptance of C001 and C002. |

---

## 2. G0 — Pinned Inventory & Offline Test Baselines

### 2.1 Audit Environment & Tooling

- **Execution Mode:** CPU-only, read-only source audit + isolated offline unit tests using disposable SQLite databases and synthetic credentials. Zero GPUs used; zero live control endpoints contacted; zero production services or sibling worktrees modified.
- **Host Note:** The assignment targeted the primary research workstation, while the isolated `commercial/c001` worktree was provisioned on an auxiliary WSL2 Linux x86_64 workstation (24 vCPUs, 30 GiB RAM, Python 3.12.3, Node/npm present, no Rust/Cargo toolchain). Because local checkouts on this host were behind remote `origin`, all external component audits were conducted against fresh read-only clones of authoritative GitHub `origin` HEADs in isolated scratch storage outside the repository.
- **Verified Tool & Runtime Versions (Isolated Disposable Test Venv):**
  - `git` `2.43.0`, `python3` `3.12.3`, `pytest` `9.2.0`, `pytest-asyncio` `1.5.0`, `jsonschema` `4.26.0`
  - Core runtime deps: `fastapi` `0.168.4`, `uvicorn` `0.58.0`, `foxxe-mcp` `0.6.2`, `mcp` `1.30.0`, `httpx` `0.29.0`, `PyJWT` `2.15.1`, `cryptography` `51.0.1`, `psutil` `7.2.2`, `websockets` `17.4`, `APScheduler` `3.11.4`

### 2.2 Primary Audited Components (Pinned Revisions as of 2026-12-24)

| Component | Branch | Pinned Commit SHA | Visibility | Commits | Prod LOC | Test LOC | Offline Test Baseline (Verified 2026-12-24) |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| **Rialú** (core app, SPA, routers, MCP) | `commercial/c001` (`main`) | `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb` (`8ca353fc3fbabf50e3c4757283767caea7bfabb8`) | Public | 153 | 11,026 | 5,634 | Unfiltered: **1 collection error** (`tests/test_cc_wrapper.py`, missing removed module `cc_wrapper`). Filtered (`--ignore=tests/test_cc_wrapper.py`): **402 passed, 6 failed** (all 6 pre-existing hardcoded `2026-03-22` CSV date-window failures in `test_usage.py` / `test_export.py`). |
| **Rialú v2 Ref Branch** *(unmerged)* | `origin/dev/v2.0-rialu-000` (`...-r1-spec`) | `3439ae5c9df40600882784b0dfee4cf7d9f72713` (`41656eb7551982f2c670ab9eac8bd67f6fd98980`) | Public | +1 (+2) | *(spec + offline model)* | *(1,153)* | Offline policy evaluator & 37 contract tests exist on unmerged branch only; not integrated into production code or `commercial/c001`. |
| **rialu-agent** (`rialu/agent/`) | `commercial/c001` (`main`) | `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb` (`8ca353fc...`) | Public *(in Rialú)* | *(in Rialú)* | 1,240 *(included above)* | *(in Rialú)* | Covered by `tests/test_agent.py` (21), `test_teas_telemetry.py` (23), `test_pty_terminal.py` (5) — all pass within Rialú suite. |
| **Faire** (desktop shell) | `main` | `2aefa83fb66853562435bccf430a5443f96bf8fd` | Private | 64 | 3,317 | 236 | **NOT_RUN (blocked):** `tests/faire.spec.js` (18 Playwright tests) targets a live Rialú API (prohibited by execution contract) and contains a stale `dreaming.html` test after Dream removal; Rust/Tauri build unavailable on this host (no `cargo`). |
| **Timire** (queue, dispatcher, MCP) | `main` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` | Private | 12 | 1,234 | 647 | **42 passed, 0 failed** (3.16s, isolated disposable SQLite + local dispatch mode). |
| **Mnemos** (hybrid RAG memory + fly-mcp) | `master` | `11449808fc2d2d844185df93c60d83c21d5b03e5` | Private | 381 | 20,200 | 8,311 | **Partial offline run:** 38 passed on stdlib/chunking/FTS/OAuth-unit subset; remaining server tests require `qdrant-client`/`sentence-transformers`/`torch` and `fly-mcp` tests require `respx` + writable CLI config dir (omitted from lightweight CPU audit venv). |
| **git-mcp** (GitHub MCP server) | `master` | `c9c9d553acdb599a788fb9ac5d0752348ad871a3` | Private | 66 | 1,264 | 3,311 | **281 passed, 0 failed** (9.24s, synthetic PAT & isolated local git fixtures). |
| **foxxe-mcp** *(direct shared library)* | `main` | `3e6912074d9519ff23e57801714e8de8b5129e34` | Private repo / Public PyPI (`0.6.2`) | 52 | 6,120 | 2,283 | **136 passed, 0 failed** (1.76s, full OAuth 2.1 / CIMD / TOTP / Email OTP / interop suite). |

### 2.3 Supporting Ecosystem Repositories Referenced by PRD / Rialú

| Component | Branch | Pinned Commit SHA | Visibility | Role in PRD / Ecosystem | Code & Test Maturity |
| --- | --- | --- | --- | --- | --- |
| **Taisce** | `main` | `d819a38194ac4229706ce76a585796b4dce80365` | Private | Standalone encrypted personal vault (extracted from Rialú 2026-06-03) | Active FastAPI + SQLite + Shamir/vault app; 22 test files (not executed; out of primary 6 scope). |
| **Teas** | `main` | `bb4bc4c81d55218bfc01a7feaa1e356beb90efdb` | Private | Tauri v2 fleet temperature/load viewer subscribing to `/ws/viewer` | 524 Cargo.lock crates; **0 automated tests**. |
| **Féith** | `main` | `ab6e7501d0ce6c6a3899943a8a619dc339bb67a1` | Private | Planned Headscale WireGuard overlay for private controls (P07) | **Documentation-only** (8 files, 0 source code, 0 tests, not deployed per repo docs). |
| **Rian** | `main` | `3ef5373ad220a6e587a4fd50883f03d5837ed951` | Private | Chat-export project timeline extractor feeding `/api/lifecycle` | Python CLI/web; **0 automated tests**. |
| **Suim** | `main` | `f7f22479bf5ba3092263f8353beeb0ddfd4bd7ab` | Private | Spend-rollup warehouse feeding `/api/spend` | 17 test files; open operational incident brief (volume-full silent drops). |
| **Sentinel** | `main` | `e0d113de226e16ccc03ded8c4237218cce99bcd1` | Private | IP threat-intel microservice proxied by `routers/sentinel.py` | FastAPI + SQLite (`foxxe-mcp==0.5.0`); 1 test file; proprietary client package. |

---

## 3. G1 — Capability Evidence Matrix (Rialú v2 P01–P12, P04a, P06a)

Classification definitions:
- **Implemented & Tested:** Meets the full v2 acceptance criterion in production source code with automated tests passing.
- **Partial:** Core v1/prototype functionality exists and is tested, but fails specific v2 acceptance criteria.
- **Planned / Offline Model Only:** Specified in PRDs/briefs and/or demonstrated only in the unmerged offline policy model (`dev/v2.0-rialu-000`), with no production implementation.
- **Missing:** No implementation in audited source revisions.

| ID | v2 Capability | Status | Implemented & Tested Evidence | Specific Gaps vs v2 Acceptance Criteria |
| --- | --- | --- | --- | --- |
| **P01** | Global overview, projects, constellations, history & archive | **Partial** | `routers/projects.py`, `commits.py`, `divergence.py`, `briefs.py`, `lifecycle.py`; 113+ passing tests (`test_projects.py`, `test_constellations.py`, `test_divergence.py`, `test_briefs.py`, `test_lifecycle.py`). | No distinct `workstream`, `brief_revision`, or `run_attempt` entities (two simultaneous runs of one brief cannot be tracked distinctly); no non-consuming acknowledged review marker; no archive view or reconciled totals invariant. |
| **P02** | Ideas, investigation notebooks & cross-provider handovers | **Missing** | Mnemos hybrid search (`query_memory`, `get_conversation`) + verified provider provenance (`claude`/`chatgpt`/`gemini` in `mnemos/server/oauth_provider.py`); Rialú search proxy (`routers/mnemos.py`). | No Idea records, no Investigation notebooks, no scoped cross-provider handover contracts, no disagreement preservation without overwrite. Faire's earlier Dream prototype was deleted (`2026-08-30`). Planned in RIALU-002 & RIALU-004. |
| **P03** | New project, import or extend | **Partial** | `routers/projects.py` (`POST /api/projects`), `routers/github.py` (`/adopt`, `/create`), `mcp_server.py` (`create_project`), `routers/machines.py` (`/init-repo`), `git-mcp` (`git_create_repo`); 15 passing tests (`test_github.py`, `test_mcp_projects_crud.py`). | Not idempotent across partial provisioning: `POST /api/github/create` creates the GitHub repo first without an idempotency key or reconciliation record; a retry after partial failure hits `409 Repo already exists` and leaves an unlinked repo. `git-mcp` repo creation is uncoupled from Rialú. |
| **P04** | Operations, agents & machines | **Partial** | `agent/rialu-agent.py` (adaptive 30s/2s per-die CPU/GPU telemetry, tmux + process CC detection, hash-merged git worklogs), `routers/machines.py`, `ws_hub.py`, `commit_worklog.py`; 64 passing tests (`test_agent.py`, `test_teas_telemetry.py`, `test_commit_worklog.py`, `test_pty_terminal.py`). | `projects.machine` is a single scalar TEXT column (cannot model multiple hosts per project); `machine_heartbeats` stores only 1 latest row per machine (no history); no concurrent worktree entity model; non-tmux sessions are PID/cwd-only and view-only; no detached job attempt model. |
| **P04a** | Detect & report potentially abandoned containers and host processes | **Missing** | `get_filtered_processes()` only matches `KNOWN_PROJECTS` name substrings. | Zero container inspection (Docker/Podman), zero abandonment heuristics, zero coverage-gap reporting, and no finding model across Overview/Operations/Machines/MCP. Planned in RIALU-005. |
| **P05** | Decisions & evidence | **Partial** | `routers/decisions.py` (`ai_approval`, `deploy_gate`, `error_triage`, `cost_threshold`; `approve`/`reject`/`defer`), `tests/test_decisions.py` (14 passing), Faire popup/table UI. | `responded_by` is hardcoded `'user'`; no immutable evidence or brief-revision binding; no separation of `execution_state`, `scientific_verdict`, and `owner_disposition`; no explicit negative-result acceptance or missing-report guard. Planned in RIALU-007. |
| **P06** | Timire queue & resource planning | **Partial** | `timire/timire.py` + `timire_mcp.py` (SQLite WAL queue, `held` state on MCP `add`, dependencies, priority, machine hold, standup); **42/42 tests pass**. | **Trust-boundary failure:** `timire_mcp.py` exposes `release_job` on the same static-bearer MCP surface as `add` (`SEC-PRIV-02`). No independent approval grant or single-use replay protection; no Rialú Queue UI integration; `brief` jobs are never dispatched. |
| **P06a** | Intelligent workload placement across the fleet | **Missing (Planned)** | Spec added to `timire/PRD.md` §11 (`2cee19f`, 2026-12-23) and `docs/rialu-prd-v2.md` (`b7edaa8`). | `timire.py` `claim_round()` requires explicit `--machine` and checks only busy/held/SSH reachability. Zero CPU/RAM/per-device VRAM/thermal-headroom/commitment-window/ranking/revalidation code exists. Planned in RIALU-008. |
| **P07** | Independent private controls | **Planned / Offline Model Only** | Design & 37 offline simulation tests exist on unmerged branch `origin/dev/v2.0-rialu-000` (`3439ae5`). | **Féith** (`ab6e750`) is docs-only and undeployed. Zero private control console, zero direct owner-to-agent authenticated path, zero separate user+device auth. Hosted outage blocks all Rialú/Faire operations today. |
| **P08** | Security & privacy (compromised host cannot execute/publish) | **Missing (Fails Today)** | Origin hardening (`cf_access.py`, `CanonicalHostMiddleware`, `test_origin_guard.py` 11, `test_cf_access.py` 10) and `foxxe-mcp==0.6.2` OAuth owner gate (`test_mcp_oauth.py` 4, `foxxe-mcp` 136 tests) exist. Offline policy model on unmerged `dev/v2.0-rialu-000`. | **Actively fails P08 acceptance today:** Hosted Rialú holds `RIALU_AGENT_KEY`, `GITHUB_PAT`, `MNEMOS_API_KEY` and can directly open interactive shells, inject keystrokes, kill PIDs, and mutate repos (`SEC-PRIV-01`, `SEC-PRIV-06`). Zero multi-tenancy across all 6 components (`SEC-PRIV-04`). |
| **P09** | Accessible UI (5 palettes + WCAG 2.2 AAA) | **Missing** | Rialú SPA (`static/index.html`, 2,170 lines) has 4 themes (`dark`, `light`, `slate`, `terminal`); Faire has 3 (`dark`, `light`, `system`) + zoom. | Rialú SPA has **0 `aria-*` attributes**, **0 `role=` attributes**, no skip link, missing `paper`/`contrast`/`system` palettes, external Chart.js CDN, and zero WCAG 2.2 AA/AAA automated or manual verification. Planned in RIALU-006. |
| **P10** | Infrastructure & recovery | **Partial** | `poller.py` (Fly/Railway polling + cost estimator), `routers/deployments.py`, `budget.py`, `spend.py` (26 passing tests); Mnemos S3/B2 backup (`mnemos/server/backup.py`). | No census/recovery evidence import, exposure-class tagging, dependency blast-radius map, or proved-restore tracking. Rialú's own SQLite DB has no automated off-site backup/restore verification in repo (`SEC-PRIV-12`). |
| **P11** | Migration & compatibility | **Missing** | `db.py` has 29 idempotent forward-only SQLite migrations (`test_db.py` 7 passing). | No migration dry-run harness, no reconciliation totals, no rollback rehearsal, no Faire feature-parity retirement checklist. Planned in RIALU-009 & RIALU-010. |
| **P12** | Owner control of public release | **Missing (Offline Model Only)** | Publication freeze modelled offline on unmerged `dev/v2.0-rialu-000`. | No approved immutable extract pipeline, no separate publisher check. `todd427/rialu` itself is already public with no automated release-redaction gate. Planned in RIALU-007/008/010. |

**Capability Summary:** `0/14` Implemented & Tested · `6/14` Partial (`P01`, `P03`, `P04`, `P05`, `P06`, `P10`) · `2/14` Offline Model / Spec Only (`P07`, `P12`) · `6/14` Missing (`P02`, `P04a`, `P06a`, `P08` [fails today], `P09`, `P11`).

---

## 4. G2 — License, Ownership, Third-Party Obligations, Trademarks & Data Rights

> **Legal Review Disclaimer:** Nothing in this section constitutes legal advice or asserts IP/trademark/licensing clearance. Every unresolved right below is explicitly flagged for review by qualified IP/commercial counsel prior to commercial launch or customer contracting.

### 4.1 First-Party Repository License & Ownership Audit

| Scope | Observed State in Source Revisions | Risk & Legal Review Flag |
| --- | --- | --- |
| **License files** | **10 of 12** audited repos (`rialu` [PUBLIC], `faire`, `timire`, `mnemos`, `git-mcp`, `taisce`, `teas`, `feith`, `rian`, `suim`) have **no `LICENSE` file**. Only `foxxe-mcp` (MIT, individual copyright) and `sentinel/client/LICENSE` (Proprietary, corporate copyright) declare licenses. | **LEGAL REVIEW REQUIRED (`IP-PRIV-03`):** Public `rialu` repo without a license creates commercial ambiguity and undermines trade-secret posture; all commercial repos require an explicit licensing strategy (proprietary vs open-core) and `LICENSE`/`NOTICE` files. |
| **Chain of title / entity split** | Repository ownership and notices split between personal individual ownership (personal GitHub account, individual copyright in `foxxe-mcp/LICENSE`, multiple human email identities) and corporate entity notices (desktop bundle metadata, `sentinel/client/LICENSE`, internal audit headers). No IP assignment document exists in repo. | **LEGAL REVIEW REQUIRED (`IP-PRIV-03`):** Execute formal written IP assignment from individual author to the commercialising legal entity before signing customer contracts or raising capital. |
| **AI-assisted authorship** | Full git history audit shows **3.8%–50.0%** of commits per primary repo authored under an automated AI assistant identity (`timire` 50.0%, `git-mcp` 47.0%, `mnemos` 35.2%, `rialu` 25.5%, `faire` 4.7%, `foxxe-mcp` 3.8%), in addition to AI-assisted edits committed under human authorship. | **LEGAL REVIEW REQUIRED (`IP-PRIV-04`):** Counsel should evaluate copyrightability under EU/Irish and US law, provider commercial-terms compliance for code generation, and appropriate customer IP warranty/indemnification limits. |

### 4.2 Third-Party Dependency License Inventory

1. **Python Core Stack (`rialu`, `agent`, `git-mcp`, `timire`, `foxxe-mcp`) — 47 Packages Verified via `pip-licenses`:**
   - **Permissive (46/47 packages):** MIT (`fastapi`, `pydantic`, `pydantic-core`, `APScheduler`, `PyJWT`, `mcp`, `foxxe-mcp`, `anyio`, `attrs`, `h11`, `httptools`, `jsonschema`, `PyYAML`, `watchfiles`, `pytest`, etc.), BSD-2/3-Clause (`starlette`, `uvicorn`, `httpx`, `httpcore`, `psutil`, `websockets`, `click`, `idna`, `sse-starlette`, `python-dotenv`, `Pygments`, etc.), Apache-2.0 (`python-multipart`, `opentelemetry-api`, `pytest-asyncio`), dual Apache-2.0/BSD (`cryptography`, `packaging`), dual Apache-2.0/MIT (`uvloop`), PSF-2.0 (`typing_extensions`), MIT-0 (`cffi`).
   - **Weak File-Level Copyleft (1/47 packages):** **`certifi`** (`MPL-2.0`) — commercially compatible when unmodified with license notice preservation.
2. **Mnemos ML/Vector Stack (`mnemos/requirements.txt` & `server/requirements-server.txt`):**
   - **CRITICAL COPYLEFT FLAG (`IP-PRIV-02`):** Root `mnemos/requirements.txt` declares **`ebooklib>=0.18` (AGPL-3.0)** used by an EPUB ingestion module whose parent `ingest/` directory is copied into the server container image. **Must be removed entirely** from any commercial distribution and reviewed by counsel.
   - Server runtime deps are permissive (`qdrant-client`, `qdrant/qdrant:v1.18.2`, `sentence-transformers`, `all-MiniLM-L6-v2` weights, `boto3`, dead legacy `chromadb==1.5.2`: Apache-2.0; `torch==2.10.0+cpu`, `jinja2`: BSD-3-Clause; `feedparser`: BSD-2-Clause; `apscheduler`: MIT). Dead `chromadb` dependency should be stripped to cut image size and CVE surface.
3. **Container OS & Subprocess Binaries (`git-mcp`, `mnemos`, `rialu` Dockerfiles):**
   - `git-mcp/Dockerfile` installs **`git` (GPL-2.0)** and **`cloc` (GPL-2.0)** via `apt` (invoked as subprocesses, not linked); all containers use Debian `python:3.11/3.12-slim` (containing GPL/LGPL system libraries). SaaS-only hosting avoids distribution triggers, whereas **shipping self-hosted container images commercially** requires third-party GPL/LGPL notice and source-offer compliance (`IP-PRIV-06`).
4. **Desktop Shell (`faire` & `teas` — Tauri v2 / Rust / npm):**
   - Direct Rust/JS deps (`tauri`, `tauri-plugin-opener`, `serde`, `serde_json`, `@tauri-apps/api`, `@playwright/test`) are MIT / Apache-2.0.
   - Linux `.deb` bundle dynamically links **`libwebkit2gtk-4.1-0`** and **`libgtk-3-0`** (**LGPL-2.1+**; compatible via dynamic linking with attribution/notice).
   - **Incomplete Sub-Check (`IP-PRIV-06`):** `faire/src-tauri/Cargo.lock` contains **460 transitive crates** (524 in `teas`). Automated SPDX verification (`cargo-deny` / `cargo-about`) could not run on this host (no Rust toolchain installed) and is mandatory before shipping any Tauri binary commercially.
5. **Frontend Third-Party CDNs:**
   - Rialú SPA loads `Chart.js@4` (MIT) from `cdn.jsdelivr.net`; Faire CSP references `cdn.jsdelivr.net` and Google Fonts (SIL OFL). Commercial deployments must self-host/bundle all JS/CSS/font assets to eliminate GDPR third-party IP leakage and CDN supply-chain risk.

### 4.3 Trademarks & Brand Clearance

- **Status: UNCLEARED — LEGAL REVIEW REQUIRED (`IP-PRIV-01`).**
- No formal trademark clearance search has been performed for `Rialú`, `Faire`, `Timire`, `Mnemos`, `Taisce`, `Teas`, `Féith`, or `FoxxeLabs` (explicitly acknowledged as deferred in `timire/PRD.md`).
- **High-Risk Legacy Name Flag (`IP-PRIV-01`):** One legacy companion name in the stack conflicts directly with a prominent existing international commercial brand in overlapping software/SaaS classes. Aligning with the v2 PRD's consolidation into a single product brand avoids this conflict, while all surviving commercial names require formal EUIPO / Ireland IPO / UKIPO / USPTO searches in Nice Classes 9 & 42 prior to launch.

### 4.4 Data Rights, Privacy & Corpus Hygiene

- **Status: LEGAL & ENGINEERING REMEDIATION REQUIRED (`IP-PRIV-05`).**
- Source repositories currently include personal operational artifacts, historical seed configs, and (in Mnemos) ingestion pipelines designed for personal chat exports, emails, and third-party books. Commercial builds must ship from clean-room repositories/branches with synthetic fixtures only.
- Commercial operation processes customer source code, prompts, machine telemetry, and memory corpora — requiring GDPR Data Processing Agreements (DPAs), subprocessor disclosures, regional data-residency options, tenant export/deletion workflows, and retention policies (scoped for C003–C005).

---

## 5. G3 — Safe Architectural Trust-Boundary & Security Gap Assessment

> Detailed vulnerability locations, concrete exploit paths, and operational credential follow-ups are kept strictly outside this public repository in the private owner-controlled findings ledger (`SEC-PRIV-01` through `SEC-PRIV-12`).

### 5.1 Current vs Target Trust Boundaries

```mermaid
flowchart LR
  subgraph Current["Current Single-Owner Architecture (Audited)"]
    U1["Owner Browser / Desktop"] -->|CF Access / Shared Bearer| HR["Hosted Rialu (holds agent key, Git PAT, Mnemos key)"]
    HR -->|Direct PTY / send_keys / kill / actions| AG["Machine Agents (shared symmetric key)"]
    AI["AI Assistants"] -->|OAuth 2.1 / Static Bearer| MCP["Rialu / git-mcp / Mnemos / Timire MCP"]
    MCP -->|Co-located propose + release| TM["Timire SSH Dispatcher"]
  end
```

```mermaid
flowchart LR
  subgraph Target["Required Commercial Architecture (v2 P07/P08 + C004)"]
    TU["Tenant Users (OIDC/Passkey + RBAC)"] --> HC["Untrusted Hosted Control Plane (Tenant-Scoped Views & Drafts Only)"]
    OD["Enrolled Owner Device (User + Device Auth)"] -->|Signed Short-Lived Single-Use Grant| PV["Private Verifier / Local Timire"]
    PV -->|Per-Machine mTLS / Ed25519 + Revalidation| WA["Isolated Worker Agents (Local Verification)"]
    AI2["Scoped AI Assistants"] -->|Tenant-Scoped OAuth 2.1 + RFC 8707| MCP2["Tenant-Isolated MCP Adapters (Propose-Only)"]
  end
```

### 5.2 Redacted Security & Multi-Tenant Gap Summary

| Gap Category | Severity | Components Affected | Private Ledger Ref(s) | Commercial Impact |
| --- | --- | --- | --- | --- |
| **Hosted service retains direct remote-execution authority** | **Critical** | Rialú, `rialu-agent` | `SEC-PRIV-01` | Violates v2 P08; compromise of hosted control plane compromises every connected customer machine. |
| **Proposal & execution-release trust boundary not separated** | **Critical** | Timire MCP | `SEC-PRIV-02` | AI assistant can bypass held-job human approval gate; violates v2 P06 & P08. |
| **Desktop shell IPC, webview CSP & local credential-handling gaps** | **Critical** | Faire | `SEC-PRIV-03` | Unsafe to distribute commercially; reinforces retiring Faire in favour of unified web UI (or full clean-room rewrite if thin shell needed). |
| **Zero multi-tenancy & cross-tenant isolation** | **Critical** | All 6 primary repos + `foxxe-mcp` | `SEC-PRIV-04` | Hard blocker for any multi-customer SaaS; single DB/Qdrant/FTS5/cache/WS broadcast domain. |
| **Fail-open configuration defaults, token-in-URL & debug routes** | **High** | Rialú, Faire | `SEC-PRIV-05` | Must harden to fail-closed, constant-time checks, header/ticket WS auth, and remove debug endpoints. |
| **Shared symmetric fleet credential & missing replay protection** | **High** | Rialú, `rialu-agent`, Teas | `SEC-PRIV-06` | Single compromised viewer or laptop exposes entire fleet; must move to per-device asymmetric auth with replay bounds. |
| **Git credential storage hygiene, shared OAuth/cache volume & token scope** | **High** | `git-mcp` | `SEC-PRIV-07` | Must complete `GIT-MCP-001` and replace single PAT with per-tenant GitHub App installations. |
| **OAuth resource-indicator validation & static bearer bypasses** | **High** | `foxxe-mcp`, Rialú, `git-mcp`, Mnemos | `SEC-PRIV-08` | Enable RFC 8707 `validate_token_resource`, bound refresh lifetimes, eliminate long-lived static bypasses. |
| **Pre-programme operational credential hygiene** | **High** | Internal fleet ops | `SEC-PRIV-09` | Must complete outstanding rotations before sharing any operational accounts or infrastructure. |
| **Server-side egress validation (SSRF) & agent path containment** | **Medium** | Rialú, `rialu-agent` | `SEC-PRIV-10` | Required before accepting untrusted tenant URLs or remote repo parameters. |
| **Single-owner edge coupling & hardcoded deployment defaults** | **Medium** | Rialú | `SEC-PRIV-11` | Replace single-team proxy assumptions with multi-tenant IdP + dynamic edge verification. |
| **Missing automated Rialú DB backup/restore & tamper-evident audit receipts** | **Medium** | Rialú, Mnemos | `SEC-PRIV-12` | Required for v2 P10, incident forensics, and commercial SLA commitments. |

---

## 6. G4 — Deployment, Operational Costs & Engineering Gap Effort Ranges

### 6.1 Current Single-Owner Baseline Cost Estimate (Derived from Audited Manifests)

> **Epistemic Note:** Values below are **estimates derived from audited `fly.toml` VM/volume specs and `poller.py`'s `FLY_PRICING` rates**, not live billing invoices.

| Component | Audited Compute & Storage Spec | Est. Monthly Cost (EUR) | Notes |
| --- | --- | ---: | --- |
| **Rialú** | `shared-cpu-1x`, 512 MB, `auto_stop=stop`, `min=0`, volume | €2 – €4 | Very cheap; mostly sleeping when idle. |
| **git-mcp** | `shared-cpu-1x`, 1 GB, `min=1`, 30 GB volume | €8 – €10 | Storage grows with cached clones until `GIT-MCP-001` eviction lands. |
| **Mnemos** | `performance-2x`, 4 GB, `min=1`, volume + S3/B2 backup | **€90 – €100** | **~85%+ of core infra cost** due to dedicated CPU for CPU-only embeddings + in-container Qdrant. |
| **Core 3-Service Total** | Rialú + git-mcp + Mnemos | **€100 – €114 / mo** | **€10 – €14 / mo without Mnemos.** |
| Supporting fleet *(optional)* | Taisce, Suim, Sentinel, Rian, Féith (if deployed) + domains/SMTP | €15 – €35 | Not required for core commercial MVP. |

### 6.2 Commercial Hosting Cost Models (10 / 100 / 1,000 Active Tenants)

Assumptions: Managed Postgres HA (for multi-tenant control plane), 2x stateless API instances, S3 backups, observability, transactional email, Cloudflare Pro; excludes customer's own LLM API spend and customer's own local compute/GPUs.

| Deployment Model | 10 Beta Tenants | 100 Tenants | 1,000 Tenants | Unit Economics & Viability |
| --- | --- | --- | --- | --- |
| **Model A — Local-First / Self-Hosted** *(customer runs Rialú/Timire/Agent; vendor runs docs/licensing/updates)* | €50 – €150/mo fixed | €80 – €200/mo fixed | €200 – €500/mo fixed | **Near-zero marginal COGS (~€0.20–€0.50/tenant at 1k).** Naturally enforces P07/P08 private execution authority and avoids hosted multi-tenant blast radius. |
| **Model B — Hosted Multi-Tenant Control Plane (NO Hosted Mnemos)** *(customer-local Agent + Timire; BYO Git/Memory)* | €80 – €180/mo (€8–€18/t) | €250 – €550/mo (€2.50–€5.50/t) | €1,200 – €2,800/mo (€1.20–€2.80/t) | **Viable gross margin (>75%) at €15–€30/mo pricing** once >50 paying tenants; watch git-cache storage/egress if hosting `git-mcp` centrally. |
| **Model C — Full Hosted Stack INCLUDING Hosted Mnemos** *(shared multi-tenant Qdrant + batched embedding workers)* | €200 – €400/mo (€20–€40/t) | €600 – €1,400/mo (€6–€14/t) | €3,500 – €8,000/mo (€3.50–€8/t) | **Naive dedicated-container Mnemos (~€90/tenant) is economically unviable.** Even shared multi-tenant Qdrant compresses indie margins and adds heavy GDPR/cross-tenant search risk. Recommend **BYO/local Mnemos** or premium tier add-on only. |

**Estimated Non-Infrastructure Commercial Fixed Costs (Unvalidated Estimates — Verify Before Spend):**
- Legal (IP assignment, corporate licensing, ToS/Privacy/DPA, EU/UK/US trademark clearance & filings): **€5,000 – €20,000** one-off.
- External security review / penetration test (before paid GA): **€8,000 – €25,000**.
- Billing / Merchant-of-Record fees (e.g., Paddle / Stripe Tax): **~5% + €0.50** per transaction.
- Desktop code-signing certificates (only if shipping macOS/Windows thin shell): **€400 – €600/yr**.

### 6.3 Engineering Gap Effort Ranges & Evaluation of the 8–12 Week Beta Hypothesis

**Assumptions:** 1 senior full-stack/systems engineer working 35–40 productive hrs/week with AI coding assistance, including automated tests, security negative tests, and documentation (calendar time = engineer-weeks for 1 engineer; ~0.6× with 2 engineers working in parallel on decoupled streams).

| # | Workstream | Scope Mapped | Effort Range (Eng-Weeks) | Key Cost/Risk Drivers |
| --- | --- | --- | ---: | --- |
| **W1** | Commercial multi-tenancy & auth foundations | C004, `SEC-PRIV-04/05/08/11` | **4 – 7** | SQLite -> multi-tenant Postgres (or strict tenant DB isolation), OIDC/passkey auth, RBAC, tenant-scoped MCP OAuth, GDPR export/delete. |
| **W2** | Private execution authority & trust boundaries | P07, P08, RIALU-000/008, `SEC-PRIV-01/02/06` | **4 – 6** | Remove hosted shell/action authority, per-machine Ed25519/mTLS enrollment + revocation, signed single-use grants, private control CLI/surface, split Timire `add` vs `release_job`. |
| **W3** | Core v2 workflow records & handovers | P01, P02, P03, P05 | **5 – 8** | Unified entity schema (`workstream`, `brief_revision`, `run_attempt`), idempotent repo/project provisioning, Ideas/Investigation notebooks, cross-provider handovers, verdict vs disposition separation. |
| **W4** | Fleet placement & abandoned workload detection | P04, P04a, P06, P06a | **3 – 5** | Multi-host projects, P06a thermal/VRAM/commitment scheduler + explainable decision contract, P04a container/host abandonment detector, Queue UI. |
| **W5** | Accessible unified UI & Faire consolidation | P09, `SEC-PRIV-03` | **4 – 7** *(web)* / **7 – 12** *(+desktop)* | Refactor 2,170-line SPA (0 ARIA attrs today), 5 palettes, WCAG 2.2 AA (3–4 wks) or **WCAG 2.2 AAA + manual audit** (5–7 wks); self-host assets; cross-platform thin desktop shell adds +3–5 wks. |
| **W6** | `git-mcp` reliability & multi-tenant GitHub App | `GIT-MCP-001`, `SEC-PRIV-07` | **3 – 5** | Remote API reads, cache/OAuth storage isolation, quotas, credential helper, per-tenant GitHub App OAuth replacing single PAT. |
| **W7** | Mnemos commercial isolation & cleanup *(optional)* | `IP-PRIV-02/05`, `SEC-PRIV-04` | **4 – 6** | Strip AGPL `ebooklib` & personal artifacts, remove dead `chromadb`, per-tenant Qdrant + FTS5 isolation, per-tenant backup/deletion, RAM optimization. |
| **W8** | IP/license hygiene, ops, backups & beta packaging | P10, P11, P12, C005, `SEC-PRIV-12` | **3 – 5** | License/NOTICE files, fix broken/stale tests (`test_cc_wrapper.py`, date-window tests), CI/CD, installer/Docker Compose, backup/restore drills, billing sandbox, support runbooks. |
| | **Total — Full v2 + Hosted Mnemos + Desktop Shell** | All P01–P12 + C004/C005 | **30 – 49 eng-wks** | **7.5 – 12+ months (1 eng). Refutes 8–12 wk hypothesis for full scope.** |

**Verdict on the 8–12 Week Beta Hypothesis:**
- **Full v2 + full multi-tenant hosted stack:** **REFUTED** (30–49 eng-weeks; ~3×–4× the hypothesis).
- **Scoped Option A (Self-Hosted / Local-First Governance MVP — W2 + pared-down W3 [P01/P03/P05 core] + W5 [WCAG AA web UI, no desktop] + W8, deferring multi-tenant SaaS W1, P02/P04a/P06a, hosted `git-mcp`, and hosted Mnemos):** **9 – 14 eng-weeks** — *borderline compatible* with the 8–12 week window for 1 engineer (6–8 weeks for 2 engineers), provided legal/IP clearances run concurrently.
- **Scoped Option B (Hosted Multi-Tenant Control Plane + Customer-Local Agent/Timire — W1 + W2 + pared-down W3 + W5 [WCAG AA web] + W8, deferring hosted Mnemos, P04a/P06a, desktop shell):** **14 – 21 eng-weeks** — *exceeds* 8–12 weeks by ~1.5×–2× for 1 engineer.

---

## 7. Limitations, Unavailable Checks & Rollback

### 7.1 Limitations & Unavailable Checks (Recorded Honestly)
1. **Execution Host Deviation:** Workspace was provisioned on an auxiliary WSL2 Linux workstation rather than the named primary research host. All authoritative repository audits ran against fresh read-only clones of remote `origin` HEADs; no local services or GPUs were touched.
2. **Rust / Tauri Build & Transitive Cargo License Scan Unavailable:** `cargo`, `rustc`, and `cargo-deny` are not installed on the audit host. `faire` (460 crates) and `teas` (524 crates) `Cargo.toml`/`Cargo.lock` files were parsed statically, but automated SPDX verification of all transitive Rust crates remains **PENDING** on a Rust-provisioned build host if any desktop shell is retained.
3. **Faire Live Playwright Suite Not Run:** `faire/tests/faire.spec.js` targets live Rialú endpoints (prohibited by the offline execution contract) and contains a stale `dreaming.html` test.
4. **Mnemos Heavy ML / Qdrant Test Subset Not Run:** Installing `torch`, `sentence-transformers`, `qdrant-client`, and `chromadb` was intentionally skipped in the lightweight CPU-only audit venv; 38 non-Qdrant unit tests passed while Qdrant/ML-dependent tests remain unexecuted in this audit pass.
5. **No Live Cost / Billing Invoice Access:** Operational cost baselines (§6.1) are computed from audited `fly.toml` specs and `poller.py`'s pricing table, not verified against live cloud invoices.
6. **Legal / Trademark Assessment Non-Authoritative:** IP, copyright, copyleft, and trademark findings (§4) flag risks for qualified legal counsel and never assert legal clearance.

### 7.2 Rollback Procedure
This brief is a read-only audit with additive documentation deliverables only (`reports/commercial/RIALU-C001/` and `briefs/RIALU-C001.md` status update) on isolated branch `commercial/c001`. Zero production code, database migrations, deployment configs, sibling briefs, or external repositories were modified. Rollback is a single `git revert` of the `commercial/c001` commit(s) or resetting the branch to registration commit `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb`.

---

## 8. G5 — Owner Decisions Required & Recommended Next Step

**Owner Review Status: `PENDING`** (C003 remains `held` until owner acceptance of both C001 and C002).

### 8.1 Viable Commercial Scope Options for Owner Decision (G5)

| Option | Included in Private Beta | Explicitly Excluded / Deferred | Effort (1 Eng) | Hosting COGS (100 Tenants) | Key Trade-Off |
| --- | --- | --- | ---: | ---: | --- |
| **Option A (Recommended for 8–12 wk test): Local-First / Self-Hosted Governance MVP** | Single-org self-hosted Rialú core + hardened `rialu-agent` (per-device keys) + hardened Timire P06 (split approval boundary) + private approval CLI + WCAG 2.2 AA web UI + BYO local Git/memory adapters | Hosted multi-tenant SaaS, hosted Mnemos, Faire desktop shell, P02 notebooks, P04a/P06a, WCAG AAA | **9 – 14 wks** | ~€80–€200/mo fixed | Fits near 8–12 wk hypothesis; solves P07/P08 naturally; zero hosted multi-tenant blast radius; requires testing customer willingness to self-host in C002. |
| **Option B: Hosted Multi-Tenant Control Plane + Customer-Local Execution** | Multi-tenant Rialú SaaS (Postgres + OIDC/RBAC) + customer-local Agent & Timire + signed private approval grants + WCAG 2.2 AA web UI; BYO/local memory | Hosted Mnemos, Faire desktop shell, P04a/P06a, hosted `git-mcp` clones | **14 – 21 wks** | €250–€550/mo (€2.50–€5.50/t) | Better SaaS onboarding UX, but requires full C004 multi-tenant engineering + pentest before beta and exceeds 12 weeks. |
| **Option C: Full v2 Platform + Hosted Mnemos + Desktop Shell** | Full P01–P12, multi-tenant Rialú + Mnemos + `git-mcp`, WCAG 2.2 AAA, cross-platform desktop shell | None | **30 – 49 wks** | €600–€1,400/mo (€6–€14/t) | Unviable for an 8–12 week indie beta; high infra COGS and security surface. |

### 8.2 Concrete Decisions Required from Owner

1. **D1 — Commercial Scope & Deployment Model (G5):** Select **Option A** (self-hosted/local-first MVP), **Option B** (hosted multi-tenant control plane without Mnemos), **Option C** (full platform with extended timeline), or **Park/No-Go** pending C002 market evidence.
2. **D2 — Faire Retirement & Brand Strategy:** Confirm that **Faire will NOT be commercialised as a separate product or brand** (resolving both `SEC-PRIV-03` and `IP-PRIV-01`) and authorise formal trademark clearance searches on the surviving candidate brand name(s).
3. **D3 — Mnemos Commercial Inclusion:** Confirm whether Mnemos is **excluded from beta** (BYO memory adapter / local-only) or funded for AGPL `ebooklib` removal (`IP-PRIV-02`), corpus scrubbing (`IP-PRIV-05`), and multi-tenant redesign.
4. **D4 — IP Assignment & Licensing Posture:** Decide commercial licensing model (proprietary vs open-core) for `rialu` (currently public with no `LICENSE`) and private sibling repos, and authorise legal counsel engagement on individual-to-entity IP assignment (`IP-PRIV-03`) and AI-authored code copyright/indemnity posture (`IP-PRIV-04`).
5. **D5 — Pre-Programme Security Hygiene & v2 Alignment:** Review the private findings ledger (`RIALU-C001-private-findings.md`, stored outside Git), prioritise completion of remaining operational credential rotations (`SEC-PRIV-09`), and confirm whether `RIALU-000` (`origin/dev/v2.0-rialu-000`) architecture acceptance precedes C004.

### 8.3 Recommended Next Step

1. **Owner reviews** this public report alongside the private findings ledger (`RIALU-C001-private-findings.md` outside Git) and reconciles C001's technical/cost/IP constraints with **RIALU-C002** (market & customer discovery, specifically testing willingness to self-host Option A vs pay for Option B, and demand for hosted memory vs BYO).
2. **Do not unhold C003** until owner decisions **D1–D5** are recorded and C002 completes.
3. **In parallel (internal hygiene, independent of commercial go/no-go):** complete remaining incident credential rotations (`SEC-PRIV-09`), split Timire's `release_job` trust boundary (`SEC-PRIV-02`), strip AGPL `ebooklib` from Mnemos's server build scope (`IP-PRIV-02`), and fix the 7 broken/orphaned baseline tests in Rialú (`test_cc_wrapper.py` and hardcoded date-window tests).
