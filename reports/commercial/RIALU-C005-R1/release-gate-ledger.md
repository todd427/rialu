# RIALU-C005-R1 — Release Gate, Dependency & Clearance Ledger (G0)

**Brief:** [briefs/RIALU-C005-R1.md](../../../briefs/RIALU-C005-R1.md)  
**Owner Acceptance Record:** [docs/commercial/owner-acceptance-c003-r1.md](../../../docs/commercial/owner-acceptance-c003-r1.md) (`e4b68e626d193bd706aa24e31e85b49cf8d66087`)  
**Governing Programme & Amendment:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md), [docs/commercial/parallel-engineering.md](../../../docs/commercial/parallel-engineering.md)  
**Date:** 2026-12-24  
**Execution Branch:** `commercial/c005-r1` (base `e4b68e626d193bd706aa24e31e85b49cf8d66087`, isolated CPU-only worktree)  
**Ledger Status:** G0–G2 Preparation Frozen (`PASS`); Integrated Internal Qualification (`G3`–`G4`) **`BLOCKED` / `HELD`**; External Commercial Beta / Distribution **`BLOCKED` / `PARKED`**

> **Strict Separation Rule:** Synthetic internal preparation (`C005-R1` G0–G2), integrated internal engineering evaluation (`C005-R1` G3–G4), and external commercial distribution (`C002-R2` + original `C003`–`C005`) are governed by separate approval gates. Passing synthetic fixtures in G1–G2 NEVER clears G3, NEVER constitutes runtime security or WCAG 2.2 AAA assurance, and NEVER authorises external pilots, billing, or customer outreach.

---

## 1. Frozen Provisional Scope (G0)

Anchored read-only to the owner-accepted **`RIALU-C003-R1`** deliverables at exact commit **`3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26`** (`origin/commercial/c003-r1`, no branch merge):

| Scope Invariant | Frozen Provisional Value | Authority / Source |
| --- | --- | --- |
| Deployment model | **Local-first, single-organisation** self-hosted (multi-tenant hosted SaaS deferred; synthetic wrong-org denial kept as security control `AC-PERM-11`) | `owner-acceptance-c003-r1.md`, `3ef2490f:docs/commercial/PRD-provisional.md` §1.2 |
| UI surface | **One Rialú browser UI** spanning 10 views (`Overview`, `Ideas`, `Research`, `Projects`, `Operations`, `Machines`, `Queue`, `Decisions`, `Infrastructure`, `Archive`) + independent private control view. **No Faire product/desktop shell; no hosted Mnemos.** | `owner-acceptance-c003-r1.md`, `3ef2490f:acceptance-criteria.json` |
| Private execution authority | **Mandatory across all tiers** — never an optional upsell. Untrusted viewing/proposal plane (`hosted_public`); independent signed single-use owner approval (`private_control`); atomic Timire claim; worker local pre-launch recheck; direct emergency containment (`worker_direct_emergency`). | `parallel-engineering.md`, `41656eb7:briefs/RIALU-000-R1.md` |
| Vendor independence | 4+1 adapter registry (`AGY`, `Codex`, `Claude Code`, `MiniMax MCode`, plus extensible 5th reference adapter) via shared v2 `RIALU-005` — **zero implied provider parity**. | `3ef2490f:docs/commercial/PRD-provisional.md` §6 |
| Optional BYO memory | Clean-room BYO local memory adapter interface retained **strictly as conditional `[COMMERCIAL_HYPOTHESIS]`** (`OD-A5`, `REM-10`); zero `mnemos` code or personal corpus reuse. | `owner-acceptance-c003-r1.md`, `3ef2490f:acceptance-criteria.json` |
| Accessibility | **WCAG 2.2 AAA** across complete workflows (`J1`–`J8`) and **all five selectable palettes** (`Dark`, `Light`, `Paper`, `Contrast`, and `System` verified in both `System → Light` and `System → Dark`) with mandatory manual AT review (`>=2` screen-reader stacks). **No silent downgrade to AA.** | `owner-acceptance-c003-r1.md`, `3ef2490f:PRD-provisional.md` §7 |
| Shared core reuse | Reuse shared internal v2 (`000-R1`..`010`, `AUDIT-001`, `COST-001`, `PROD-001`), Timire (`TIMIRE-SEC-001`), and shared security (`RIALU-SEC-001`). **Zero second runtime fork.** | `parallel-engineering.md` |

---

## 2. Authoritative Cross-Track Authority Contract Reconciliation

All synthetic acceptance scenarios and fixtures enforce the normative **`RIALU-000-R1`** parameters at **`41656eb7551982f2c670ab9eac8bd67f6fd98980`** and explicitly reject superseded planning examples:

| Parameter | Authoritative `RIALU-000-R1` (`41656eb7`) | Superseded Non-Authoritative Example | Verification Rule |
| --- | --- | --- | --- |
| Maximum authority age | **`60` seconds** | `300s` (`C001-B` planning text / `3439ae5c` draft) | Fail closed (`STALE_AUTHORITY_DENIED`) when `age > 60s` or clock rollback detected |
| Revocation propagation target | **`30` seconds** | `60s` (`3439ae5c` draft) | Target operational SLA distinct from `60s` hard limit; no live SLA claim from offline model |
| Max approval-to-launch grant TTL | **`900` seconds** (15 min) | `1800s` (`3439ae5c` draft) | Deny at exact expiry (`now >= expires_at`); does not terminate already-authorised running job |
| Max interactive authorisation | **`900` seconds** (15 min) | `900s` (aligned) | Private control surface only; separate user + enrolled device auth |
| Max authorised job runtime | **`259,200` seconds** (72 hours) | `14,400s` (4h, `3439ae5c` draft) | Multi-day runs (e.g., 47h) permitted when authorised within machine ceilings; `259,201s` denied |
| Default external spend | **`€0`** | `€25.0` (`3439ae5c` draft) | Any positive spend requires explicit scoped budget approval; zero implicit spend |
| GPU allocation ceiling | **`<= 2` GPUs per machine** | `<= 2` (aligned) | Bounded by approved available capacity minus manual workloads and reservations |
| Arbitrary shell execution | **Denied (`false`)** | `false` (aligned) | Hosted proposals cannot supply arbitrary shell commands |

---

## 3. Bounded Existing-Capability Discovery & Pinned Revisions (G0)

Verified directly via `git rev-parse`, `git show`, and read-only source inspection on `e4b68e62` (zero sibling worktrees modified):

| Track / Component | Remote / Branch Ref | Exact Full SHA | Observed Governance & Evidence State | Reuse Classification |
| --- | --- | --- | --- | --- |
| Wave 2 Registration & Owner Receipt | `origin/commercial/readiness` (`commercial/c005-r1` base) | `e4b68e626d193bd706aa24e31e85b49cf8d66087` | Owner accepted `C003-R1` provisional scope; released `C005-R1` G0–G2 only | `REUSE` (authoritative base) |
| Pinned C003-R1 Provisional PRD & Plans | `origin/commercial/c003-r1` | `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` | Owner `ACCEPTED_PROVISIONAL_SCOPE` (scope/traceability/UX/fixtures; not schedule or commercial hypothesis) | `REUSE` (read-only by SHA) |
| Concurrent Schedule Correction | `commercial/c003-r2` | `945dbd0638e20671846f8424351451cecb5274d9` | Registered in parallel; explicitly **NOT** a C005-R1 G0–G2 preparation gate | `DEFER` (non-blocking) |
| Production Baseline | `origin/main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | Active internal v1 production (`19` routers, `24` SQLite tables, `7` MCP tools, `0` ARIA/role attrs, `4` legacy themes, `4` CDN tags across `3` packages) | `EXTEND` / `REPAIR` (in v2) |
| v2 Programme Baseline | `origin/dev/v2.0` | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | `AUDIT-001`, `COST-001`, `PROD-001` registered; full `AUDIT-001` pending | `REUSE` (`PROD-001` method) / `INTEGRATE` |
| RIALU-000 Historical Model | `origin/dev/v2.0-rialu-000` | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | Historical `PASS_ENGINEERING`; superseded defaults; unmerged | `REUSE` (historical reference only) |
| Authoritative R1 Authority Spec | `origin/dev/v2.0-rialu-000-r1-spec` | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | Normative `60s`/`30s`/`900s`/`72h`/`€0` spec; execution & owner acceptance pending | `INTEGRATE` (G3 blocker) |
| C001 Readiness & IP Audit | `origin/commercial/c001` | `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` | Owner `ACCEPTED` engineering audit (not rights/security clearance) | `REUSE` |
| C001-A Rights & Counsel Prep | `origin/commercial/c001-a` | `7441c7965fccc4b8c13e775ac2f2c374eade89ad` | `PASS_ENGINEERING`; Owner `PENDING`; `BLK-IP-01`–`08` & `OD-A1`–`OD-A7` **`UNRESOLVED`** | `INTEGRATE` (external blocker) |
| C001-B Security Remediation Prep | `origin/commercial/c001-b` | `746de12fcd7582f0512d66416da480cc71e07b34` | Accepted bounded prep (`420/420`, `11/11` model); **`NOT_CLEARED`** for production | `REPAIR` (via `C001-B-R1`) |
| C001-B-R1 QA Qualification | `origin/integration/c001-b-r1` | `ee255d42978ba7b0df1a1ecd9eee962f58790337` (candidate `a191b2e9c2b90b0727ee6fafb17cd6569492d17e`) | Reported `PARTIAL`; no G4 owner disposition or cherry-pick authorised (`C001-B-R2` parked) | `REPAIR` (G3 prerequisite) |
| C002 Market Discovery | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | Owner `ACCEPTED` desk research (`0` live interviews) | `REUSE` |
| C002-R1 Demand Validation Prep | `origin/commercial/c002-r1` | `0e4aa30d23dae8d0cb729ee10eaae74645fda7f9` | `BLOCKED` at G1/G2 (`0 / 16+` interviews; `€0` spent) | `DEFER` (external blocker) |
| Adjacent `timire` / `TIMIRE-SEC-001` | `main` / `security/timire-sec-001` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` / W0 `49dd3ab1` | W0 verified; G1 implementation (`REM-02`) blocked on accepted `RIALU-000-R1` & owner decisions | `INTEGRATE` (G3 blocker) |
| Adjacent `foxxe-mcp` | `main` (per C001) | `3e6912074d9519ff23e57801714e8de8b5129e34` | Pinned `0.6.2`; `validate_token_resource` warning tracked in `REM-05` (`RIALU-SEC-001`) | `REPAIR` (G3 blocker) |
| Excluded `faire` / `mnemos` | `main` / `master` (per C001) | `2aefa83f...` / `11449808...` | **Excluded** from MVP (`BLK-IP-06`, `BLK-IP-10`, `BLK-IP-11`) | `OUT_OF_SCOPE` |

Direct source audit of existing packaging/runtime surfaces at `e4b68e62`:
- `Dockerfile` uses `python:3.11-slim`, installs `requirements.txt` (including `foxxe-mcp==0.6.2`), and binds `uvicorn main:app --host 0.0.0.0 --port 8080` with no view/private split yet (`BUILD`/`EXTEND` in `C004-R1`/v2 `008`/`009`).
- `agent/setup-agent.sh`, `agent/rialu-agent.example.json`, and `agent/rialu-agent.service` contain hardcoded internal v1 template paths/defaults requiring clean-room parameterisation (`REM-09` / `BLK-IP-08`); no live agent files were modified here.
- `static/index.html` and `static/term.html` confirmed read-only: `0` `aria-*`, `0` `role=`, `4` legacy themes (missing `paper`, `contrast`, `system`), and `4` external CDN asset tags across `3` packages (`chart.js@4`, `xterm@5.3.0` CSS+JS, `xterm-addon-fit@0.8.0`). Owned by shared v2 `RIALU-006` (`REM-06`).

---

## 4. Three-Stage Clearance & Release Gate Ledger

### Stage A — Synthetic Internal Preparation (`RIALU-C005-R1` G0–G2)

| Gate | Requirement | Status | Evidence |
| --- | --- | :---: | --- |
| **G0** | Freeze provisional scope, pin all prerequisite SHAs, separate the three stages, preserve `BLOCKED` for unready downstream stages | **PASS** | This ledger, pinned refs verified via `git rev-parse`/`git show`, read-only C003-R1 consumption at `3ef2490f` |
| **G1** | Prepare end-to-end synthetic acceptance scenarios, realistic personas, environment matrix, onboarding/recovery, role-scoped workflows, agent enrolment, held proposal/approval/claim, adversarial denials, `P04a`/`P06a`, `COST-001`, archive/export/delete, five-palette WCAG 2.2 AAA + manual review, HCI/UX aligned with `PROD-001` (fake providers/workers only) | **PASS** | `tests/commercial/c005_r1/fixtures/*.json`, `harness/*.py`, `playwright_hci_ux_spec.mjs`, `acceptance-matrix.md`; `19/19` synthetic tests + `108/108` WCAG token checks pass |
| **G2** | Prepare reproducible install/upgrade/rollback, disposable DB migration/restore & audit/replay tests, privacy-safe logs/fixtures, support/runbook, SBOM/notices & incident checklist; dry-run only on synthetic interfaces; mark every unexecuted runtime test `NOT_RUN` | **PASS** | `internal-beta-runbook.md`, `disposable_db_rehearsal.py`, `evidence-manifest.md`; disposable SQLite WAL dry-run passes; all integrated runtime tests explicitly `NOT_RUN` |

### Stage B — Integrated Internal Qualification (`RIALU-C005-R1` G3–G4) — **`BLOCKED` / `HELD`**

| Blocker ID | Prerequisite Gate / Dependency | Owner Track | Current Status | Blocks |
| --- | --- | --- | :---: | --- |
| **INT-BLK-01** | Execution and owner acceptance of `RIALU-000-R1` (`60s`/`30s`/`900s`/`72h`/`€0` policy & offline model) | `dev/v2.0-rialu-000-r1` | `PENDING` | `TIMIRE-SEC-001` G1, `RIALU-SEC-001`, `C004-R1` final, `C005-R1` G3 |
| **INT-BLK-02** | Execution and owner acceptance of `RIALU-AUDIT-001` full source capability audit | `research/rialu-audit-001` | `PENDING` | `RIALU-SEC-001`, `C004-R1`, `C005-R1` G3 |
| **INT-BLK-03** | Owner disposition on `RIALU-C001-B-R1` (`REM-01` test repairs) & parked `C001-B-R2` | `integration/c001-b-r1` | `PARTIAL / PENDING` | Shared QA baseline for `C005-R1` G3 |
| **INT-BLK-04** | Implementation & acceptance of `TIMIRE-SEC-001` (`REM-02`: `release_job` split + atomic claim + `P06a`) | Timire repo | `W0 ONLY / G1 HELD` | `C005-R1` G3 (`SCN-03`, `SCN-07`) |
| **INT-BLK-05** | Implementation & acceptance of `RIALU-SEC-001` (`REM-05`/`08`: RFC 8707 `validate_token_resource`, fail-closed auth, SSRF, path containment, `routers/agents.py` tests) | `security/rialu-sec-001` | `HELD` | `C005-R1` G3 (`SCN-06`) |
| **INT-BLK-06** | Shared v2 runtime implementation covering `001`–`010` — specifically including **`RIALU-006`** (unified 10-view WCAG 2.2 AAA + 5 palettes + zero CDN), **`RIALU-008`** (private authority/emergency controls + `P06a`), **`RIALU-009`** (migration/rollback), **`RIALU-010`** (integrated acceptance/publication freeze), plus `RIALU-005` (`P04a`/4+1 adapters), `RIALU-007` (`REM-07` hash-chained receipts), and `RIALU-COST-001` (or explicit owner-approved equivalent evidence) | Shared v2 (`dev/v2.0`) | `NOT_STARTED / IN_PROGRESS` | `C005-R1` G3 (all integrated runtime checks) |
| **INT-BLK-07** | Owner acceptance of **`RIALU-C004-R1`** local-first architecture & synthetic packaging design | `commercial/c004-r1` | `HELD` | `C005-R1` G3 packaging qualification |
| **INT-BLK-08** | Independent security review + manual WCAG 2.2 AAA AT review (`NVDA`/`Orca` + `VoiceOver`, keyboard, `forced-colors`, cognitive) on isolated integrated candidate | Independent reviewers + `C005-R1` G3 | `NOT_RUN / UNVERIFIED` | `C005-R1` G3–G4 qualification & any AAA claim |
| **INT-BLK-09** | Explicit owner release authorising isolated integrated candidate pinning & `C005-R1` G3 execution | Owner decision | `HELD` | `C005-R1` G3 entry (`RIALU_C005_G3_APPROVED`) |

### Stage C — External Commercial Beta & Customer Distribution (`C002-R2` + Original `C003`–`C005`) — **`BLOCKED` / `PARKED`**

| Blocker ID | Mandatory Commercial / Legal / Security Clearance | Source | Current Status |
| --- | --- | --- | :---: |
| **COM-BLK-01** | **`RIALU-C002-R1`** live consented demand quotas met (`>=16` eligible: `>=10 S2`, `>=6 S1a`, `<=40%` warm network, zero synthetic interviews) | `0e4aa30d:protocol-freeze.md` | `BLOCKED` (`0 / 16+` interviews) |
| **COM-BLK-02** | **`RIALU-C002-R2`** positive owner disposition (`GO` or `PIVOT/NARROW`) reconciling `D1`–`D5` and zero fired kill-switches (`KS-1`–`KS-4`) | `docs/commercial/README.md` | `PARKED` |
| **COM-BLK-03** | Irish IP counsel clearance closing **`BLK-IP-01`–`08`** (licensing, IP assignment, AI authorship, brand searches `Glicra`/`Rialú`/`Timire`, `Faire` scrub, local asset bundling/notices, EULA/privacy notice) & **`OD-A1`–`OD-A7`** | `7441c796` (`C001-A`) | `UNRESOLVED` |
| **COM-BLK-04** | Off-Git private hygiene ledger **`PRIV-HYG-01`–`06`** closed under owner custody | `746de12f` (`C001-B`) | `OWNER_CUSTODY_UNVERIFIED_OFF_GIT` |
| **COM-BLK-05** | Stage B (`C005-R1` G3–G4) internal integrated qualification **ACCEPTED**, independent security clearance, and complete manual WCAG 2.2 AAA evidence | `C005-R1` G3–G4 | `BLOCKED / HELD` |
| **COM-BLK-06** | Separate explicit owner authorisation for external pilot activation (no billing beyond mock, no customer recruitment or data collection before approval) | `briefs/RIALU-C005-R1.md` G4 | `BLOCKED` |
