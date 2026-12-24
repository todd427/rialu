# Rialú — Provisional Commercial Product Requirements Document (PRD)

**Document ID:** `RIALU-PRD-COMM-PROVISIONAL-R1`  
**Brief:** [briefs/RIALU-C003-R1.md](../../briefs/RIALU-C003-R1.md)  
**Governing Charter & Amendment:** [docs/commercial/README.md](README.md), [docs/commercial/parallel-engineering.md](parallel-engineering.md)  
**Shared Product Specification:** [docs/rialu-prd-v2.md](../rialu-prd-v2.md)  
**Date:** 2026-12-24  
**Registration Commit:** `1a901f67f512625c82a7d532461d68f95406f9c4` (`origin/commercial/readiness`)  
**Execution Branch:** `commercial/c003-r1`  
**Document Status:** `PROVISIONAL_ENGINEERING_DRAFT` — **Reversible engineering scope ONLY**  
**Owner Review Status:** `PENDING`  
**Commercial Clearance Status:** `BLOCKED` *(C002-R2 GO/disposition, legal/rights clearance, security clearance, and live demand evidence all pending)*

> **Governance & Epistemic Boundary Notice:** This provisional PRD defines reversible engineering scope to unblock scoped preparation (`RIALU-C004-R1` and `RIALU-C005-R1` planning/fixtures only, upon owner acceptance of `RIALU-C003-R1`). It is **NOT** a commercial launch commitment, **NOT** a `RIALU-C002-R2` GO decision, **NOT** a licence grant, **NOT** a security clearance, and **NOT** authorisation for external beta, customer distribution, contracts, branding, or spending. Internal Rialú v2 development and production remain undisturbed and authoritative for shared runtime code.

---

## 0. Epistemic Classification Legend

Every claim, requirement, and commercial assumption in this PRD is explicitly tagged so verified engineering facts are never conflated with unvalidated business hypotheses or unresolved gates:

| Tag | Meaning |
| --- | --- |
| **`[VERIFIED_CAPABILITY]`** | Observed directly in pinned repository source code and/or passing offline tests (distinguishing *Production Source* vs *Unmerged Offline Model Only*). |
| **`[UNRESOLVED_RIGHTS_SECURITY]`** | Known security remediation (`REM-02`–`REM-11`, `PRIV-HYG-01`–`06`) or legal/IP/brand blocker (`BLK-IP-01`–`12`, `OD-A1`–`OD-A7`) that remains open and blocks distribution or security claims. |
| **`[COMMERCIAL_HYPOTHESIS]`** | Unvalidated product positioning, buyer persona, pricing, packaging, support, or optional BYO-adapter assumption; zero live customer interviews completed (`0 / 16+` in `C002-R1`). |
| **`[EVIDENCE_MISSING]`** | Required engineering, manual accessibility, security, productivity, legal, or market evidence not yet executed or accepted. |

---

## 1. Product Vision, Non-Negotiable Principles & Scope Boundaries

### 1.1 Product Vision (`[COMMERCIAL_HYPOTHESIS]` grounded in v2 architecture)
Deliver **one vendor-independent, local-first AI research and engineering governance workspace** that answers four operator questions across heterogeneous coding agents and local/hybrid compute fleets:
1. *What is worth investigating?* (Ideas, structured investigations, dissenting evidence, and reasoned decisions before spending compute or creating repos.)
2. *What is running where?* (Enrolled machines, GPU/VRAM/CPU/thermal telemetry, concurrent worktrees, multi-provider sessions, and potentially abandoned workloads.)
3. *What finished and needs me?* (Held proposals requiring independent approval, completed runs with verified receipts, blocked/stale work, and negative results.)
4. *What did we learn and why did we stop or continue?* (Immutable decision lineage, negative-result preservation, cross-provider handovers, and scoped exports.)

### 1.2 Non-Negotiable Architectural & Product Principles
These constraints are fixed by the `2026-12-24` Owner Decision Record (`d54e9f3f`), `docs/rialu-prd-v2.md`, and `docs/commercial/parallel-engineering.md`:

1. **Local-First, Single-Organisation Operation:** Every provisional MVP deployment serves **one organisation** operating under its own control on local/private infrastructure (with optional self-hosted viewing/proposal plane separated from private execution authority). Multi-tenant hosted SaaS is explicitly **deferred**. Synthetic wrong-organisation and cross-project denial tests remain mandatory as a defence-in-depth security control, **not** as a multi-tenant feature commitment.
2. **One Rialú Browser Interface:** Deliver one unified, browser-first Rialú operator interface spanning all ten v2 views (`Overview`, `Ideas`, `Research`, `Projects`, `Operations`, `Machines`, `Queue`, `Decisions`, `Infrastructure`, `Archive`) plus an independently trusted private control view. **No separate Faire product, no second competing operator UI, and no desktop shell** in provisional MVP scope.
3. **Private Authority Is Mandatory — Never an Optional Plan:** Decoupled private execution authority (untrusted viewing/proposal plane; independent signed single-use owner approval; atomic Timire claim; worker pre-launch recheck; direct emergency containment from enrolled owner devices) is a **foundational safety invariant** across every edition, tier, and deployment. It MUST NEVER be gated behind a paid upsell or disabled as a convenience default.
4. **Vendor Independence Without Implied Provider Parity:** Support heterogeneous AI assistants and coding agents via versioned MCP and the `RIALU-005` adapter registry (`Google Antigravity (AGY)`, `OpenAI Codex`, `Claude Code`, `MiniMax MCode`, plus an extensible fifth adapter contract) without locking project records, decision lineage, or approvals to any single model vendor. Differences in vendor hooks, attachability, and telemetry MUST be declared explicitly; **never imply identical vendor behaviour or parity**.
5. **Reuse Shared v2 Core — Zero Second Runtime Fork:** Commercial Rialú builds strictly on the shared Rialú v2 codebase (`RIALU-000`–`010`, `AUDIT-001`, `COST-001`, `PROD-001`), independently deployable **Timire** (`TIMIRE-SEC-001`), and shared security hardening (`RIALU-SEC-001`). Do **not** fork runtime authority, scheduling, or UI implementations.
6. **WCAG 2.2 AAA Ambition & All Five Selectable Palettes Preserved:** Retain **WCAG 2.2 AAA** across complete workflows and all five selectable palettes (**Dark, Light, Paper, Contrast, and System** — explicitly verifying both `System → Light` and `System → Dark` outcomes) with mandatory manual assistive-technology (AT) evaluation. **No silent downgrade to WCAG 2.2 AA** and **no conformance claim without complete manual evidence**.
7. **Strict Scope Exclusions (Out of Provisional MVP):**
   - **No hosted multi-tenant SaaS** (`REM-11`, deferred pending post-`C002-R2` market proof and `C004` redesign).
   - **No hosted Mnemos service** and **zero reuse of personal Mnemos corpus or source code** (avoids `BLK-IP-10` AGPL-3.0 `ebooklib` and personal corpus contamination).
   - **No Faire desktop shell or separate Faire brand** (`BLK-IP-06`, `BLK-IP-11`; residual internal identifiers must be scrubbed before any external distribution).
   - **No automatic public showcase / AIHI feed** (`P12` requires explicit owner approval of an immutable extract on a separate publication boundary).
8. **Optional Clean-Room BYO Memory Interface (`[COMMERCIAL_HYPOTHESIS]` Only):** A minimal, clean-room Bring-Your-Own (BYO) local memory adapter interface (read/recall and idempotent summary outbox over an explicit versioned contract) is retained strictly as a **conditional commercial hypothesis** pending `OD-A5`, `C002-R1` demand validation, and `REM-10` security gating. It MUST contain zero `mnemos` code and zero personal corpus fixtures.

---

## 2. Verified Baseline vs. Unresolved Gates & Authority Contract Reconciliation

### 2.1 Pinned Prerequisite Baselines (`G0`)
All engineering facts in this PRD are anchored to exact immutable Git revisions verified on `2026-12-24` (full provenance in [traceability.md](../../reports/commercial/RIALU-C003-R1/traceability.md)):

| Reference | Branch / Component | Exact Full SHA | Observed Governance State |
| --- | --- | --- | --- |
| Registration & Amendment | `origin/commercial/readiness` (`commercial/c003-r1` base) | `1a901f67f512625c82a7d532461d68f95406f9c4` | Registered `2026-12-24` |
| Owner Acceptance Record | `origin/commercial/readiness~1` | `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` | Owner direction recorded `2026-12-24` |
| Production Baseline | `origin/main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | Active v1 production (untouched) |
| v2 Programme Baseline | `origin/dev/v2.0` | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | Preliminary audit (`docs/v2-capability-audit-2026-12-24.md`), `AUDIT-001`, `COST-001`, `PROD-001` registered |
| RIALU-000 Offline Model | `origin/dev/v2.0-rialu-000` | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | Historical `PASS_ENGINEERING`; owner review `PARTIAL` (unmerged) |
| **Authoritative R1 Authority Spec** | `origin/dev/v2.0-rialu-000-r1-spec` | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | **Normative authority defaults** (implementation & acceptance still pending on `dev/v2.0-rialu-000-r1`) |
| C001 Readiness & IP Audit | `origin/commercial/c001` | `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` | Owner `ACCEPTED` engineering audit (not rights/security clearance) |
| C002 Market Discovery | `origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | Owner `ACCEPTED` desk research (0 live interviews) |
| C001-A Rights & Counsel Prep | `origin/commercial/c001-a` | `7441c7965fccc4b8c13e775ac2f2c374eade89ad` | `PASS_ENGINEERING`; Owner `PENDING`; Rights **`UNRESOLVED`** |
| C001-B Security Remediation Prep | `origin/commercial/c001-b` | `746de12fcd7582f0512d66416da480cc71e07b34` | Accepted as bounded prep (`420/420` suite, `11/11` model); test repairs require `C001-B-R1` v2 qualification; **`NOT_CLEARED`** for production |
| C002-R1 Demand Validation Prep | `origin/commercial/c002-r1` | `0e4aa30d23dae8d0cb729ee10eaae74645fda7f9` | `BLOCKED` at G1/G2 (`0` interviews, `€0` spent); `W0`–`W1` prep only |
| Adjacent Core Components | `timire` (`main`) / `foxxe-mcp` (`main`) / `git-mcp` (`master`) | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` / `3e6912074d9519ff23e57801714e8de8b5129e34` / `c9c9d553acdb599a788fb9ac5d0752348ad71a3` | Pinned per C001/v2 audit; separate repo assignments required for changes |

### 2.2 Authoritative Cross-Track Authority Contract (`RIALU-000-R1` Normative Defaults)
Per `docs/commercial/parallel-engineering.md` and `41656eb7:briefs/RIALU-000-R1.md` (G5), **all** commercial product requirements, architecture (`C004-R1`), and acceptance tests (`C005-R1`) MUST enforce the `RIALU-000-R1` parameter table below. **Conflicting examples in `RIALU-C001-B` (`300s` stale-authority example) and pre-R1 `3439ae5c:docs/v2/contracts/policy-v2.json` (`300s` staleness, `60s` revocation SLA, `1800s` grant TTL, `14400s` max runtime) are explicitly NON-AUTHORITATIVE and superseded:**

| Contract Parameter | Authoritative `RIALU-000-R1` (`41656eb7`) Value | Superseded Non-Authoritative Value | Enforcement Rule |
| --- | --- | --- | --- |
| **Maximum authority age** | **`60` seconds** | `300s` (`C001-B` planning example / `000` draft) | Fail closed on any authority-requiring action if revocation/authority state age `> 60s` (or clock rollback detected). |
| **Revocation propagation target** | **`30` seconds** | `60s` (`000` draft) | Target operational propagation SLA; distinguished explicitly from the hard `60s` authority-age limit. No live SLA claim from offline simulation. |
| **Maximum approval-to-launch grant lifetime** | **`900` seconds** (15 min) | `1800s` (`000` draft) | Single-use bound grant; **deny at exact expiry** (`now >= expires_at`). Does not terminate an already-authorised running job. |
| **Maximum interactive authorisation** | **`900` seconds** (15 min) | `900s` (aligned) | Private control surface only; separate user + enrolled device auth; never available on hosted/viewing plane. |
| **Maximum authorised job runtime** | **`259,200` seconds** (72 hours) | `14,400s` (4h, `000` draft) | Supports multi-day research runs (e.g., 47h experiments) without premature termination when authorised within machine ceilings. |
| **Default external spend** | **`€0` by default** | `€25.0` default ceiling (`000` draft) | Any positive external spend requires explicit scoped budget approval. Zero implicit spending authority. |
| **GPU allocation ceiling** | **`<= 2` GPUs per machine** | `<= 2` (aligned) | Bounded by current approved available capacity minus manual workloads and unconsumed reservations. |
| **CPU and memory allocation** | **Min(machine ceiling, current available capacity)** | Static ceiling (`000` draft) | Reject absent, inconsistent, negative, or stale capacity profiles; never double-count reservations. |
| **Arbitrary shell execution** | **Denied (`false`)** | `false` (aligned) | Hosted proposals cannot supply arbitrary shell commands. |

> **`[EVIDENCE_MISSING]` Dependency Note:** Because `RIALU-000-R1` is registered at `41656eb7` (`status: ready`) and its execution/acceptance on `dev/v2.0-rialu-000-r1` is not yet owner-accepted, `policy-v2.json` on `41656eb7` still carries pre-R1 values until `RIALU-000-R1` completes. No runtime security boundary implementation in `C004-R1`, `TIMIRE-SEC-001`, or `RIALU-SEC-001` may claim contract compliance until `RIALU-000-R1` is executed and owner-accepted.

---

## 3. Target Personas & Single-Organisation Actor/Permission Model (`G1`)

### 3.1 Provisional Target Personas (`[COMMERCIAL_HYPOTHESIS]` — Pending `C002-R1`)

| Persona ID | Segment Ref | Profile & Environment | Primary Jobs-to-Be-Done (JTBD) | Key Adoption Friction to Test |
| --- | --- | --- | --- | --- |
| **PER-S1A** | `S1a` (Secondary / Wedge) | **Independent Multi-Host AI Builder:** 1 operator managing 2–3 machines (travelling laptop + local GPU workstation + optional cloud VPS) and `>=2` AI coding providers weekly (e.g., Claude Code + Codex + AGY). | Track concurrent worktrees and background runs across hosts; prevent abandoned GPU/container waste; resume investigations across providers without losing decision history; contain runaway work from a travelling laptop. | `$0` OSS floor (`H-P1`); intolerance for heavy setup ceremony (`D4`). |
| **PER-S2A** | `S2a` (Primary) | **Small Hybrid AI Engineering Team (2–15 staff):** Shared local GPU servers + cloud services; 1–2 technical leads/owners + 2–12 engineers running multiple coding agents concurrently. | Unified visibility across shared machines and projects; scoped team roles where engineers and AI agents propose work while designated approvers authorise consequential dispatches; cost/idle infrastructure clarity; auditable history for IP/client/regulatory review (e.g., EU AI Act transparency). | Agent trust (`B3`: inspectable code required); selective vs excessive approval ceremony (`H-S4`, `D4`); self-hosting setup time (`H-D1`). |
| **PER-S2B** | `S2b` (Primary) | **Small Applied AI Research Lab (2–15 staff):** Multi-day GPU experiments, negative results, competing model hypotheses, thermal/VRAM contention on shared workstations. | Preserve negative results and stop-rationale without losing intellectual history (`H-S5`); prevent thermal throttling and reservation collisions (`P06a`); distinguish legitimate multi-day runs from abandoned processes (`P04a`); transfer context cleanly across model providers. | Academic/grant budget ceilings (`D2`, `D3`); refusal to alter working cluster schedulers unless Timire integration is transparent. |

*Explicitly excluded persona:* **`S1b` (Single-Laptop Indie Builder)** — excluded from primary commercial targeting per `C002` `H-S6` (tested only as a small control group in `C002-R1`).

### 3.2 Single-Organisation Role Mapping & Verifiable Permission Matrix (`G1`)
To avoid creating a competing permission model, single-organisation commercial operator roles map directly onto the **8 normative `RIALU-000-R1` roles** and **13 normative actions**, enforcing `default_decision: deny`, `deny_unspecified_actions: true`, and `deny_cross_project: true`. Every row below carries a mandatory verifiable acceptance criterion (machine-readable in [acceptance-criteria.json](../../reports/commercial/RIALU-C003-R1/acceptance-criteria.json)):

| Commercial Org Role / Principal | Normative `RIALU-000-R1` Role | Permitted Trust Surfaces | Allowed Actions | Explicitly Denied Actions | Verifiable Acceptance Criterion (`AC-PERM-*`) |
| --- | --- | --- | --- | --- | --- |
| **Org Owner / Designated Approver** (enrolled human device) | `owner` | `private_control`, `worker_direct_emergency` (read-only/drafts on `hosted_public` carry zero authority) | `read`, `propose`, `authorise`, `observe`, `interact` (private + 900s grant), `stop`, `quarantine`, `revoke`, `resume`, `export` (private scoped) | `consume`, `execute`, `publish` (separation of duties: owner authorises immutable extract; separate publisher publishes) | **`AC-PERM-01`:** Owner on enrolled non-revoked device can approve a held job on `private_control`, minting a 12-field bound grant (`<=900s` TTL), and directly issue `stop`/`quarantine`/`revoke`/`resume` on `worker_direct_emergency` with `hosted_public` and `scheduler` offline. Owner action on `hosted_public` alone CANNOT authorise dispatch or open terminal. |
| **Team Maintainer / Researcher** *(S2 single-org role; non-approver)* | `research_assistant` / scoped `owner_delegate` (read + propose only unless separately enrolled as org approver) | `hosted_public` (view/propose), scoped `private_control` (read/propose/export assigned projects only) | `read` (assigned projects), `propose` (ideas, investigations, briefs, job proposals, decision drafts), `observe` (assigned projects) | `authorise`, `consume`, `execute`, `interact`, `stop`, `quarantine`, `revoke`, `resume`, `publish` | **`AC-PERM-02`:** Maintainer assigned to Project A can submit a job proposal and record investigation evidence in Project A, is **denied** read/propose on unassigned Project B (`CROSS_PROJECT_ACCESS_DENIED`), and is **denied** `authorise`/`execute`/`interact`/`revoke` (`ROLE_ACTION_DENIED`). |
| **Org Observer / Auditor** *(read-only team member)* | Scoped read-only projection | `hosted_public` or `private_control` (read-only) | `read` (assigned projects, receipts, redacted reports), `observe` (read-only telemetry/findings) | `propose`, `authorise`, `consume`, `execute`, `interact`, `stop`, `quarantine`, `revoke`, `resume`, `export` (unapproved), `publish` | **`AC-PERM-03`:** Observer can inspect morning overview, decisions, P04a findings, and cost summaries for assigned projects without advancing another user's review cursor and receives `403` / `ROLE_ACTION_DENIED` on any mutating or proposal endpoint. |
| **AI Research Assistant (MCP Client)** | `research_assistant` | `hosted_public` (scoped MCP) | `read` (assigned projects), `propose` (ideas, contributions, evidence links, held brief/job proposals) | `authorise`, `consume`, `execute`, `interact`, `stop`, `quarantine`, `revoke`, `resume`, `export`, `publish` | **`AC-PERM-04`:** Authenticated MCP assistant with valid RFC 8707 resource-bound token appends a contribution attributed server-side (cannot forge author), leaves any proposed job strictly `HELD`, and is denied on wrong-audience token, cross-project query, `release_job`, or embedded prompt-injection escalation. |
| **Coding Agent Adapter** | `coding_agent` | `private_control` (bound worker execution only) | `read` (assigned worktree/brief), `propose` (checkpoints, handovers, result drafts), `execute` (ONLY within worker-verified bound grant), `observe` (self-telemetry) | `authorise`, `consume`, `interact`, `stop` (unowned), `quarantine`, `revoke`, `resume`, `publish` | **`AC-PERM-05`:** Coding agent cannot self-authorise, widen `allowed_resources`, alter `commit`/`limits`, invoke `arbitrary_shell`, or close a project on turn exit. |
| **Viewing / Proposal Service** | `hosted_service` | `hosted_public` | `read` (scoped views), `propose` (relay untrusted draft edits & proposals), `observe` (display telemetry snapshots) | `authorise`, `consume`, `execute`, `interact`, `stop`, `quarantine`, `revoke`, `resume`, `export` (privileged), `publish` | **`AC-PERM-06`:** Simulated full compromise of `hosted_service` (forging headers, sessions, queue rows, or approval flags) yields **zero** authorised dispatches, **zero** interactive terminals, **zero** stops/revocations, and **zero** credential disclosure (`P08`). |
| **Private Policy Verifier** | `private_verifier` | `private_control` | `read`, `authorise` (strictly upon verified owner+device confirmation), `observe`, `quarantine` (fail-closed policy), `revoke`, `export` (audit receipts) | `propose`, `consume`, `execute`, `interact`, `stop`, `resume`, `publish` | **`AC-PERM-07`:** Verifier denies grant minting when authority age `>60s`, device is revoked, TTL `>900s`, spend `>€0` without explicit budget approval, or any of the 12 binding fields is missing/invalid; persists durable receipt before returning allow. |
| **Timire Scheduler** | `scheduler` | `private_control` | `read`, `consume` (atomic single-use bound grant claim), `observe`, `stop` (bounded authorised cancellation of owned dispatched run) | `propose`, `authorise`, `execute`, `interact`, `quarantine`, `revoke`, `resume`, `export`, `publish` | **`AC-PERM-08`:** Under `>=100` barrier-synchronised concurrent claim races for one valid grant, exactly **one** claim succeeds, losers receive explicit denial receipts, mutated/expired/revoked grants are rejected, and placement (`P06a`) never auto-releases a held proposal. |
| **Enrolled Worker Agent** | `worker` | `private_control`, `worker_direct_emergency` | `read`, `execute` (ONLY with valid matching Timire claim + fresh grant + local recheck), `observe`, `stop` (owned processes on verified emergency/interlock), `quarantine` (self-quarantine on reconnect under lockdown) | `propose`, `authorise`, `consume`, `interact`, `revoke`, `resume`, `export`, `publish` | **`AC-PERM-09`:** Worker rejects dispatch lacking a persisted matching Timire claim, wrong worker binding, stale authority `>60s`, insufficient local capacity/thermal headroom, or active quarantine/lockdown; enforces path allowlist containment (`REM-08`); preserves running job on accidental disconnect while quarantining on reconnect under lockdown. |
| **Isolated Publication Reviewer** | `publication_reviewer` | `publisher_isolated` | `read`, `observe`, `export` (verified immutable extract), `publish` (ONLY with owner-approved extract digest + `publication_frozen == false`) | `propose`, `authorise`, `consume`, `execute`, `interact`, `stop`, `quarantine`, `revoke`, `resume` | **`AC-PERM-10`:** Any publication attempt without an exact matching immutable extract grant digest or while `publication_frozen == true` fails closed with zero external side effects (`P12`). |
| **Synthetic Wrong-Org / Wrong-Project Principal** *(security control)* | Any role with mismatched `org_id` or unassigned `project_id` | Any surface | **None** | **All 13 actions** | **`AC-PERM-11`:** Every API, WebSocket, MCP, and CLI boundary rejects mismatched `org_id` or unassigned `project_id` before business logic runs, revealing zero counts, titles, or existence leaks in responses or error messages. *(Security control only; NOT a multi-tenant SaaS commitment.)* |

---

## 4. Prioritised MVP Scope & Shared v2 Ownership Mapping (`G2`)

Every capability is ranked into four strict tiers (`MUST_HAVE`, `CONDITIONAL`, `DEFERRED`, `OUT_OF_SCOPE`) and mapped to its authoritative shared owner so **zero runtime code is duplicated** between v2 and commercial packaging. Full gate-level traceability appears in [traceability.md](../../reports/commercial/RIALU-C003-R1/traceability.md).

### 4.1 Priority Ranking of `P01`–`P12` (Including `P04a` & `P06a`) and `REM-01`–`REM-11`

| Scope Tier | Requirement / Remediation IDs | Commercial MVP Scope Definition | Authoritative Engineering Owner (No Double Implementation) | Reuse Classification |
| --- | --- | --- | --- | --- |
| **MUST_HAVE (Core MVP)** | **`P01`**, **`P03`**, **`P04`**, **`P05`**, **`P06`**, **`P07`**, **`P08`**, **`P09`** | Unified browser overview, projects/import/extend, concurrent multi-host runs & 4+1 agent adapters, negative-result decision ledger, held Timire queue with independent approval, independent private controls & emergency recovery, compromise-resilient trust boundary, and WCAG 2.2 AAA + 5-palette unified UI. | Shared v2: `RIALU-000-R1`, `AUDIT-001`, `001`, `003`, `005`, `006`, `007`, `008`, `010`; Timire: `TIMIRE-SEC-001`; Security/QA: `C001-B-R1`, `RIALU-SEC-001` | `REUSE` + `EXTEND` + `INTEGRATE` + `REPAIR` |
| **MUST_HAVE (Core Security & Packaging Closure)** | **`REM-01`**, **`REM-02`**, **`REM-03`**, **`REM-04`**, **`REM-05`**, **`REM-06`**, **`REM-07`**, **`REM-08`**, **`REM-09`** | Qualified baseline test suite (`REM-01`), Timire release split (`REM-02`), view-plane execution removal (`REM-03`), per-device Ed25519 + replay bounds (`REM-04`), fail-closed OAuth/WS auth (`REM-05`), WCAG 2.2 AAA + 5 palettes + local asset bundling (`REM-06`), hash-chained receipts + backup/proved restore (`REM-07`), egress/path containment + agent route tests (`REM-08`), local-first install/upgrade/rollback/recovery packaging (`REM-09`). | `C001-B-R1` (`REM-01`); `TIMIRE-SEC-001` (`REM-02`); v2 `000-R1`/`005`/`008` (`REM-03`/`04`); `RIALU-SEC-001` (`REM-05`/`08`); v2 `006` (`REM-06`); v2 `007`/`010` (`REM-07`); `C004-R1`/`C005-R1`/v2 `009` (`REM-09`) | `REPAIR` + `EXTEND` + `BUILD` (packaging only) |
| **MUST_HAVE (Safety & Fleet Differentiators)** | **`P04a`**, **`P06a`**, **`P10` (safe summary + `COST-001` provenance)**, **`P11` (clean install + migration rehearsal)**, **`P12` (publication freeze + explicit extract boundary)** | Explainable read-only abandoned-workload detection (`P04a`, zero auto-kill), explainable thermal/VRAM/reservation placement (`P06a`, leaves proposal held), truthful cost/unknowns/backup-restore summaries (`P10` / `COST-001`), reversible schema migration & rollback rehearsal (`P11`), and fail-closed publication freeze (`P12`). | v2 `RIALU-005` (`P04a`), v2 `RIALU-008` + Timire §11 (`P06a`), v2 `RIALU-COST-001` (`P10`), v2 `RIALU-009` (`P11`), v2 `RIALU-010` (`P12`) | `EXTEND` + `INTEGRATE` |
| **MUST_HAVE (MVP-Scoped Ideas & Cross-Provider MCP)** | **`P02`** (`RIALU-002` + `RIALU-004`) | Scoped idea capture, investigation notebook with dissenting evidence, and versioned MCP collaboration + portable sanitised Markdown/JSON handovers across providers (without hosted Mnemos). | v2 `RIALU-002`, `RIALU-004` | `EXTEND` (MCP) + `BUILD` (notebook persistence in v2) |
| **CONDITIONAL (`[COMMERCIAL_HYPOTHESIS]`)** | **`REM-10`** (Clean-room BYO Memory Adapter Interface & optional `git-mcp` integration) | Versioned, clean-room BYO local memory adapter contract (zero `mnemos` code/corpus reuse) and optional local `git-mcp` adapter. Triggered ONLY if `OD-A5` confirms clean-room strategy, `C002-R1` validates buyer pull, and `C001-A`/`REM-10` gates clear. | `C004-R1` (interface contract only); separate repo brief for `git-mcp` (`GIT-MCP-001`) if bundled | `DEFER` until `OD-A5` + `C002-R2` |
| **DEFERRED (Post-Beta)** | **`REM-11` (Multi-Tenant Hosted SaaS)**, Enterprise SSO/SAML/SCIM, Automated Billing/Stripe, Mobile Native Apps, Multi-Org Billing | Explicitly deferred outside provisional MVP. Evaluated only if `C002-R2` + post-beta demand proves hosted multi-tenant economics justify `+6–10` extra eng-wks + external pentest + SOC 2 investment. | Parked (`C004` future track) | `DEFER` |
| **OUT_OF_SCOPE (Excluded)** | **Faire Desktop Shell / Second Brand (`BLK-IP-06`, `BLK-IP-11`)**, **Hosted Mnemos (`BLK-IP-10`)**, **Automatic AIHI/Public Feed** | Explicitly excluded per `2026-12-24` Owner Decision Record. Residual `Faire` identifiers must be scrubbed before external commercial distribution (`BLK-IP-06`). | Excluded | `OUT_OF_SCOPE` |

---

## 5. End-to-End Product & Failure-State Journeys (`G1` / `G2`)

Every journey specifies both the **nominal path** and **mandatory failure/recovery states**. No silent data loss, no invented progress percentages, no auto-replayed ambiguous dispatches, and no focus loss on error.

### J1 — Local-First Onboarding, First-Run Bootstrap & Interrupted Ceremony Recovery
- **Nominal Flow:**
  1. Operator installs the self-hosted local-first bundle (packaging format pending `OD-A4`: Python package/wheel + customer-built container or hardened systemd; zero hardcoded personal domains or external CDNs).
  2. Startup verifies required identity/signing configuration; **fails closed** with plain-language diagnostic instructions if secrets, signing keys, or storage paths are missing.
  3. First-run bootstrap wizard (keyboard-accessible, WCAG 2.2 AAA, clear `CONTROLLING` state banner) creates the organisation root identity (`org_id`), enrols **Owner Device 1 (Primary)** via Ed25519 keypair, and prompts enrolment of **Owner Device 2 (Recovery)** plus offline recovery kit verification (displaying recovery checksum once; never logged).
  4. Operator enrols first worker host (`worker-gpu-01`) with a least-privilege per-worker credential (`heartbeat` vs `execute` scopes) and allowlisted workspace root paths.
  5. Operator selects preferred palette (`Dark`, `Light`, `Paper`, `Contrast`, or `System`) and lands on `Overview` with truthful empty states and explicit coverage indicators.
- **Failure & Recovery States:**
  - *Interrupted bootstrap midway (browser close / power loss):* Re-opening resumes from the last committed checkpoint with an explicit "Resume setup" or "Reset uninitialised state" choice; never leaves an unauthenticated open admin surface or half-enrolled implicit owner.
  - *Single-device warning:* If operator skips Device 2 enrolment during trial setup, UI persists a non-dismissible, non-blocking recovery advisory banner explaining lost-device risk without claiming full recovery readiness.
  - *Unreachable worker during enrolment:* Displays `UNREACHABLE` with last attempted timestamp and actionable checklist; never marks worker `ACTIVE` or `IDLE` on missing heartbeat.

### J2 — Idea, Investigation, Project Creation / Import / Extend & Partial Provisioning Recovery (`P01`, `P02`, `P03`)
- **Nominal Flow:**
  1. From any main view, operator selects **New** (keyboard-accessible) to capture a 1-sentence idea (no repo, machine, or model account required), open an investigation notebook, create a project, import an existing repo, or extend an existing project.
  2. In an investigation notebook, multiple AI assistants (via scoped MCP or portable handover) contribute hypotheses, citations, and critiques. Disagreements are preserved side-by-side with server-verified actor attribution, timestamps, and missing-source markers — **never overwritten**.
  3. Owner records an explicit investigation disposition (`Create Project`, `Extend Existing`, `Investigate Further`, `Defer`, or `Abandon`) with rationale pinned to reviewed evidence.
  4. Creating or importing a repository previews exact target, default `private` visibility, files, and provider-neutral brief/specification templates. Checkpoints (`registration → provision → initial_commit → remote_verify → link`) run with an idempotent `request_id`. **No execution job starts implicitly.**
- **Failure & Recovery States:**
  - *Crash or timeout after partial provisioning:* Retrying with the same `request_id` reconciles ownership and existing remote state, leaving exactly **one** linked project and **one** intended repository; never auto-deletes repos or force-overwrites conflicting branches.
  - *Assistant attempts to change repo visibility from `private` to `public` or provision unapproved repo:* Halted and denied (`PRIVILEGE_ESCALATION_DENIED`), logged as an audit receipt.
  - *Conflicting edit / stale revision:* Optimistic version check surfaces both revisions cleanly; no silent last-writer-wins on decisions or permissions.

### J3 — Brief, Held Proposal, Independent Approval, Timire Claim & Ambiguous Dispatch Recovery (`P06`, `P06a`, `P08`)
- **Nominal Flow:**
  1. Human maintainer or MCP assistant proposes a job tied to an exact `brief_revision`, `repository`, `commit`, `target` (or allowed pool), `tool`, resource `limits`, and `allowed_resources`. Proposal arrives strictly **`HELD`** in `Queue`.
  2. Timire (`P06a`) evaluates eligible workers using fresh worker observations, manual workloads, unconsumed reservations, and thermal ceilings (`CPU package` + `per-GPU` headroom), displaying a scoped placement decision ID, observation watermark, ranked eligible targets (or `DEFERRED` + next review trigger), and reasons. **Recommendation leaves the job `HELD`.**
  3. On `private_control` (visibly marked `CONTROLLING`), an enrolled Owner verifies the canonical 12-field summary (stripped of untrusted hosted display hints) and confirms approval with separate device auth, minting a single-use bound grant (`TTL <= 900s`, default spend `€0`).
  4. Timire atomically claims (`consume`) the single-use grant after rechecking freshness (`<=60s`), revocation, and current commitments/thermal headroom.
  5. Assigned worker independently rechecks the persisted matching Timire claim, grant bindings, revocation freshness (`<=60s`), non-quarantined state, local capacity, and path allowlist before starting exactly **one** run attempt.
- **Failure & Recovery States:**
  - *Material edit after approval (commit, target, tool, budget, or resource list changed):* Binding digest mismatch invalidates approval (`GRANT_BINDING_MISMATCH`); fresh owner approval required.
  - *Grant expires before claim/launch (`now >= expires_at`):* Denied (`GRANT_EXPIRED`); job remains `HELD`; never auto-reapproved.
  - *Authority/revocation state stale (`>60s`) or clock rollback:* Fails closed (`STALE_AUTHORITY_DENIED`); zero launches.
  - *Capacity withdrawn or thermal excursion between claim and launch:* Worker defers/denies launch cleanly without falling back to an unapproved machine or disrupting running experiments.
  - *Crash after ambiguous dispatch acknowledgement:* Enters `RECONCILIATION_REQUIRED`; operator reconciles worker state before releasing reservations or issuing a new attempt; **never auto-replays** an uncertain dispatch.

### J4 — Multi-Provider Execution & Cross-Provider Handover (`P02`, `P04`, `RIALU-004`, `RIALU-005`)
- **Nominal Flow:**
  1. Work executes under an enrolled adapter (e.g., `AGY` Session 1 on `worker-gpu-01`, worktree A) while two other runs for the same project operate concurrently on another worktree and on `worker-cpu-02`. Each attempt keeps a unique `run_id`; each attachment keeps a unique `session_id` linked to machine boot + process generation (never inferred solely from slug, cwd, or PID).
  2. If `AGY` is interrupted (rate limit, crash, or owner pause), operator generates a **scoped portable handover** (Markdown + JSON) with visible scope/redaction preview containing: question, brief revision, checkpoints, outstanding gates, conflicting evidence, permitted changes, and explicit exclusions.
  3. A second provider (e.g., `Codex` or `Claude Code`, Session 2) resumes from the handover on the **same continuing run** (or creates a new `attempt` on deliberate retry) without overwriting earlier evidence or conflating model turn exit with scientific completion.
- **Failure & Recovery States:**
  - *Unknown or unverified adapter version:* Degrades cleanly to labelled `OBSERVATION_ONLY` or `UNSUPPORTED`; never pretends full control parity.
  - *Dropped, reordered, or empty heartbeats:* Last known state preserved with explicit `observed_at` and `STALE` badge (`>120s`); empty session list never fabricates `COMPLETED` or silently erases an active run.
  - *PID reuse after host reboot:* Boot identity + process start time prevents misattributing a new process to an old run.

### J5 — Evidence, Negative Results & Decision Ledger (`P05`, `RIALU-007`)
- **Nominal Flow:**
  1. Run completes (or stops/fails) and emits a scoped result receipt linking `run_id`, `commit`, test evidence, expected artifacts, stopped gate, resource usage, and uncertainty.
  2. Rialú tracks **five independent status axes**: (a) project lifecycle, (b) execution/exit state, (c) engineering verdict (`PASS_ENGINEERING`/`PARTIAL`/`BLOCKED`/`FAIL`), (d) scientific verdict (`SUPPORTED`/`REFUTED`/`INCONCLUSIVE`/`NOT_EVALUATED`), and (e) owner disposition (`ACCEPTED`/`REVISION_REQUESTED`/`SUPERSEDED`/`DEFERRED`/`CLOSED`), plus separate publication approval.
  3. On `Overview`, morning changes since the owner's last acknowledged review cursor appear grouped by *Decisions Needed*, *Blocked*, *Completed*, and *Running*. **Passive reading NEVER advances the review cursor.**
  4. Owner accepts a **negative scientific result** (`PASS_ENGINEERING` + `REFUTED` + `ACCEPTED`) with rationale, preserving the intellectual history in searchable `Archive` and optionally spawning a successor brief — while keeping the parent project open until explicitly closed.
- **Failure & Recovery States:**
  - *Missing expected report or artifact:* Stays `UNRESOLVED` / `INCOMPLETE`; a missing report, agent exit, or Git commit **never** becomes success.
  - *Sealed evaluation stage:* Remains unopened and unreadable by Rialú; receipt records sealed status verbatim.
  - *Changed report after prior review:* Automatically invalidates prior approval for the new revision and queues a fresh review item.
  - *Audit persistence failure on decision write:* Authority-increasing actions block immediately with `AUDIT_WRITE_FAILED` banner; emergency local restrictions still take local effect with degraded-persistence warning requiring reconciliation before reopening dispatch.

### J6 — Fleet Telemetry, Abandoned Workloads (`P04a`), Thermal Placement (`P06a`) & Cost Awareness (`P10` / `COST-001`)
- **Nominal Flow:**
  1. `Machines` and `Operations` display per-machine CPU, RAM, per-GPU VRAM, package/GPU temperature, throttle deltas, active reservations, coverage status, and observation age — distinguishing `UNKNOWN` from `0` and `IDLE` from `RESERVED`.
  2. Read-only local worker inspection (`P04a`) reports **one deduplicated finding per potentially abandoned workload** (host process tree or Docker/Podman container) ONLY after repeated fresh observations across a configurable grace period with `>=2` independent signals (excluding legitimate long runs, registered services, intentional waits, and coverage gaps). Operator can acknowledge or add a time-limited exception with reason and expiry. **Zero automatic kill, restart, or throttle.**
  3. `Infrastructure` (`P10` / `COST-001`) displays provider-neutral spend provenance (imported invoices / actuals vs accrued estimates vs forecasts, native currency + dated FX, unattributed remainder, idle/persistent-charge candidates, and backup vs last proved restore timestamps).
- **Failure & Recovery States:**
  - *Missing sensor, denied container socket, or offline host:* Marks source coverage `UNAVAILABLE`/`DENIED`/`STALE` — never reports `0 findings` as clean coverage and never silently resolves an existing `P04a` finding on data loss.
  - *Incomplete billing period or missing FX rate:* Displays explicit `INCOMPLETE_PERIOD` / `FX_UNKNOWN` warning; never sums mismatched currencies without dated conversion or invents monthly cost totals.

### J7 — Direct Private Control, Emergency Containment & Compound Failure Recovery (`P07`, `P08`, `RIALU-008`)
- **Nominal Flow:**
  1. Private control view visibly distinguishes three operational modes via redundant colour + iconography + persistent mode banner: **`VIEWING`** (read/propose), **`CONTROLLING`** (active private authority session), and **`EMERGENCY`** (containment/lockdown active).
  2. From any enrolled owner device (including a travelling laptop) — **even when `hosted_public` and `scheduler` are completely down** — owner reaches reachable workers directly via `worker_direct_emergency` to issue: `suspend_dispatch`, `hold_worker`, `stop` (named owned attempt only), `revoke` (agent/provider/lost device), `freeze_publication`, `isolate`, or `lockdown`.
  3. UI reports exact per-target delivery state (`REQUESTED`, `DELIVERED`, `ACKNOWLEDGED`, `DENIED`, `EXPIRED`, `UNREACHABLE`) — **never reporting success solely upon sending**.
  4. Recovery requires distinct, explicitly bound, fresh single-use approvals: `resume_worker` cannot release fleet lockdown; `release_lockdown` cannot clear individual worker quarantine; `unfreeze_publication` cannot authorise publishing an extract.
- **Failure & Recovery States:**
  - *Lost travelling laptop:* Owner revokes lost device from Device 2; persisted revocation list blocks lost device across restarts within the `30s` propagation target (hard `60s` max authority age ceiling).
  - *Worker disconnects during outage and reconnects under lockdown (or after missed emergency order):* Running job is NOT killed by ordinary disconnect alone (unless pre-approved local safety interlock fires); upon reconnect, worker self-quarantines and reconciles missed restrictions before accepting any new work — even if fleet lockdown was subsequently lifted.
  - *Pre-emergency approvals/claims:* Invalidated by lockdown; ordinary approvals minted before or during lockdown cannot execute post-recovery.

### J8 — Scoped Export, Archive, Retention, Deletion & Proved Restore (`P10`, `P11`, `REM-07`)
- **Nominal Flow:**
  1. Operator previews exact scope, project filter, and redaction policy before exporting a project dossier, decision ledger, handover bundle, or audit receipt chain (JSON/Markdown/CSV). Restricted notes, raw transcripts, prompts, environment variables, and credentials are stripped via allowlist redaction before export.
  2. Archiving a project retains searchable read-only history, decisions, negative results, and immutable links without active scheduling slots.
  3. Operator runs automated SQLite WAL online backup with SHA-256 checksum and executes a **disposable restore drill** verifying schema integrity, receipt hash-chain continuity, and post-restore replay denial.
- **Failure & Recovery States:**
  - *Corrupted backup or broken receipt hash chain:* Restore verification fails closed with exact divergence receipt ID; fleet remains quarantined until owner explicitly reconciles.
  - *Cross-project export attempt:* Denied (`CROSS_PROJECT_ACCESS_DENIED`); zero partial archive emitted.

---

## 6. Multi-Provider Adapter Feasibility & Non-Parity Contract (`G1`)

All agent integrations are implemented once via the **`RIALU-005` versioned adapter registry** (shared v2 owner; zero commercial-only fork). Each adapter MUST publish a machine-readable capability manifest declaring exact support level (`SUPPORTED`, `OBSERVATION_ONLY`, `DEGRADED`, `UNSUPPORTED`) per operation and exact tested client version range.

### 6.1 Adapter Feasibility Matrix (No Implied Provider Parity)

| Capability Operation | Google Antigravity (`AGY`) | OpenAI Codex (`Codex`) | Claude Code (`Claude Code`) | MiniMax MCode (`MCode`) | Reference 5th Adapter (`Custom/Mock`) | Epistemic Status Today |
| --- | --- | --- | --- | --- | --- | --- |
| **Discovery (local process / session)** | Process + declared hook/metadata when installed | Process + CLI session metadata when installed | Process + tmux/session detection (`EXISTING_PROD` partial in `agent/rialu-agent.py`) | Process / CLI wrapper discovery | Fixture-driven discovery contract | Claude partial `[VERIFIED_CAPABILITY]`; AGY/Codex/MCode/5th `[EVIDENCE_MISSING]` (`RIALU-005`) |
| **Structured Observation (status / waiting / progress)** | Version-matched hooks/events if exposed; else labelled observation | Version-matched CLI events if exposed; else labelled observation | Existing agent event route (`/api/agents/events`) + heartbeat | Labelled observation unless structured hooks verified | Full synthetic event stream | Claude partial `[VERIFIED_CAPABILITY]`; others `[EVIDENCE_MISSING]` |
| **Private Interactive Attach (`interact`)** | Only via private `900s` grant if adapter supports PTY/session attach; else `UNSUPPORTED` | Private `900s` PTY grant where CLI runs in managed session | Private `900s` PTY grant (migrating legacy hosted WS PTY off `hosted_public` per `REM-03`) | Private `900s` PTY grant if managed; else `UNSUPPORTED` | Simulated private attach grant | Legacy hosted PTY `[UNRESOLVED_RIGHTS_SECURITY]` (`REM-03`); private bounded attach `[EVIDENCE_MISSING]` |
| **Input Injection** | Disabled on `hosted_public`; private bounded session only if declared | Disabled on `hosted_public`; private bounded session only if declared | Disabled on `hosted_public`; private bounded session only | Disabled on `hosted_public`; private bounded session only if declared | Simulated private input | `[UNRESOLVED_RIGHTS_SECURITY]` (`REM-03`) |
| **Bounded Launch (via Timire Claim + Grant)** | Supported only via approved worker invocation template (no arbitrary shell) | Supported via approved worker invocation template | Supported via approved worker invocation template | Supported via approved worker invocation template | Simulated launch | `[EVIDENCE_MISSING]` (`REM-02`/`03`/`RIALU-005`) |
| **Resume / Continuation** | Adapter-declared native resume OR portable handover pack | Adapter-declared native resume OR portable handover pack | Adapter-declared native resume OR portable handover pack | Portable handover pack (native resume only if verified) | Handover round-trip | `[EVIDENCE_MISSING]` (`RIALU-004`/`005`) |
| **Scoped Stop (owned process only)** | Owned PID/process-group stop via enrolled worker | Owned PID/process-group stop via enrolled worker | Owned PID/process-group stop via enrolled worker | Owned PID/process-group stop via enrolled worker | Simulated owned stop | `[EVIDENCE_MISSING]` (`RIALU-008`) |
| **Result Receipt Ingestion** | Structured receipt + Git/artifact verification (turn exit != pass) | Structured receipt + Git/artifact verification | Structured receipt + Git/artifact verification | Structured receipt + Git/artifact verification | Synthetic receipt | `[EVIDENCE_MISSING]` (`RIALU-007`) |
| **Cross-Provider Handover (MCP + Portable Pack)** | Scoped MCP + sanitised Markdown/JSON pack | Scoped MCP + sanitised Markdown/JSON pack | Scoped MCP + sanitised Markdown/JSON pack | Portable Markdown/JSON pack (+ MCP if client supports) | Round-trip contract test | `[EVIDENCE_MISSING]` (`RIALU-004`) |

### 6.2 Mandatory Non-Parity & Qualification Rules
1. **No Implied Parity:** Every UI card, queue form, and MCP tool response MUST display the adapter's declared capability badges and tested version string. Unsupported actions MUST be visibly disabled with plain-language rationale rather than silently failing or emulating unsafe shell hacks.
2. **Graceful Degradation:** An unrecognised client version or missing hook MUST degrade automatically to `OBSERVATION_ONLY` or `UNSUPPORTED` — never failing open into arbitrary command execution.
3. **Strict Separation of Evidence:** Fixture-based adapter contract tests (`RIALU-005` G1) MUST be labelled **`CONTRACT_FIXTURE_VERIFIED`** and kept strictly distinct from **`INSTALLED_CLIENT_QUALIFIED`** (requiring real versioned client qualification under separate owner approval without live billing side effects).
4. **No Default Prompt/Transcript Capture:** Raw terminal buffers, prompts, and environment variables MUST NOT be ingested into general telemetry, heartbeats, or public logs.

---

## 7. Unified Accessible Browser UI, Five Palettes & WCAG 2.2 AAA Specification (`G2`)

Owned by shared v2 **`RIALU-006`** (`REM-06`); zero separate commercial UI fork.

### 7.1 Verified Baseline Gap (`[VERIFIED_CAPABILITY]` / `[EVIDENCE_MISSING]`)
Direct inspection of `static/index.html` (`2,170` lines) and `static/term.html` (`52` lines) at `1a901f67` confirms:
- `0` `aria-*` attributes, `0` `role=` attributes, no skip-to-main link, no `prefers-reduced-motion`, no `prefers-color-scheme`, no `forced-colors` support.
- `4` legacy themes (`dark`, `light`, `slate`, `terminal`) — missing `Paper`, `Contrast`, and `System`.
- External third-party CDN dependencies (`chart.js@4`, `xterm@5.3.0`, `xterm-addon-fit@0.8.0`) — MUST be locally bundled or retired (`BLK-IP-07`, offline local-first requirement).

### 7.2 Mandatory Navigation, Layout & State Requirements
1. **Single Navigation Hierarchy:** `Overview`, `Ideas`, `Research`, `Projects`, `Operations`, `Machines`, `Queue`, `Decisions`, `Infrastructure`, and `Archive`, plus persistent **New** trigger, scoped search, stable deep links, and exact return navigation (preserving active filters and selection).
2. **Visible Trust-Mode Separation:** Every view MUST unambiguously distinguish **`VIEWING`** (read/propose), **`CONTROLLING`** (authenticated private control active), and **`EMERGENCY`** (lockdown/containment active) using redundant cues: explicit text badge + distinct icon shape + semantic surface token.
3. **Complete State Coverage:** Every view and workflow MUST implement accessible `empty`, `loading`, `offline`, `unavailable`, `stale` (with exact source timestamp), `permission-denied`, `partial-data`, and `interrupted-workflow recovery` states.
4. **Live Updates Without Disruption:** Live telemetry/heartbeat updates MUST NEVER steal focus, clear unsaved draft text, trigger unexpected dispatch, or auto-acknowledge the morning review marker.

### 7.3 All Five Selectable Palettes (Mandatory)
Every workflow, modal, chart/table alternative, and trust-mode banner MUST pass token and visual verification across **all six rendered modes** (five user selections, with `System` verified in both OS outcomes):

| Palette ID | User Label | Design Purpose | Mandatory Contrast Minimums (WCAG 2.2 AAA) | Special Rules |
| --- | --- | --- | --- | --- |
| `dark` | **Dark** | Low-glare dark workspace | `>= 7:1` normal text, `>= 4.5:1` large text, `>= 3:1` UI/non-text & focus | Persisted preference; zero colour-only status |
| `light` | **Light** | Standard daytime workspace | `>= 7:1` normal text, `>= 4.5:1` large text, `>= 3:1` UI/non-text & focus | Persisted preference; zero colour-only status |
| `paper` | **Paper** | Warm low-contrast-glare reading surface for long investigations & reviews | `>= 7:1` normal text, `>= 4.5:1` large text, `>= 3:1` UI/non-text & focus | Warm paper background token tuned to preserve full `7:1` AAA contrast |
| `contrast` | **Contrast** | Maximum legibility & distinct structural borders | `>= 10:1` target (`>= 7:1` floor) normal text; high-visibility borders & focus outlines | Explicit alignment with OS `forced-colors` / Windows High Contrast Mode |
| `system` (`light` + `dark`) | **System** | Follows OS `prefers-color-scheme` dynamically | Same AAA floors across **both** `System → Light` and `System → Dark` | Live reaction to OS colour-scheme change without page reload or draft loss |

### 7.4 Per-Criterion WCAG 2.2 AAA Assessment Framework (`G2`)
Every applicable **WCAG 2.2 Level A, AA, and AAA** success criterion MUST be tracked individually (see machine-readable checklist in [acceptance-criteria.json](../../reports/commercial/RIALU-C003-R1/acceptance-criteria.json)):

- **Mandatory Technical & Interaction Controls:**
  - **Keyboard & Focus (2.1.1, 2.1.2, 2.1.3, 2.1.4, 2.4.3, 2.4.7, 2.4.11, 2.4.12, 2.4.13):** 100% keyboard-operable across J1–J8 with zero traps; focus indicator `>= 2 CSS px` perimeter with `>= 3:1` contrast (Enhanced `2.4.13`); never obscured by sticky headers/drawers (`2.4.12` Focus Not Obscured Enhanced); focus restored after every dialog/drawer close; single-key shortcuts disableable and remappable (`2.1.4`).
  - **Reflow, Zoom & Spacing (1.4.4, 1.4.10, 1.4.12):** Full usability at **`320 CSS px`** viewport width without horizontal scrolling for primary workflows; **`200%` text resize** without clipping/overlap; full WCAG text-spacing override tolerance (`1.4.12`); density/spacing/text-size user controls.
  - **Contrast & Visual Presentation (1.4.6, 1.4.8, 1.4.11):** `7:1` normal text, `4.5:1` large text (`1.4.6` Contrast Enhanced); `3:1` non-text UI components and graphical objects (`1.4.11`); accessible data table or structured text alternative for every chart/graph (`1.1.1`); decorative artwork quiet and removable; `forced-colors` respected.
  - **Target Size & Pointer Safety (2.5.1, 2.5.2, 2.5.5, 2.5.7, 2.5.8):** **`44 × 44 CSS px`** target size (`2.5.5` Target Size Enhanced) with any inline/dense-table exceptions explicitly documented and justified; no dragging-only interactions (`2.5.7`).
  - **Motion, Timing & Interruptions (2.2.1, 2.2.3, 2.2.4, 2.3.3):** Respect `prefers-reduced-motion` (`2.3.3` Animation from Interactions); quiet notifications without unrequested interruptions (`2.2.4`); clear warning and safe recovery on `900s` private control grant expiry (preserving drafts, never silently dropping input).
  - **Cognitive, Readable Terminology & Error Prevention (3.1.5, 3.2.5, 3.3.4, 3.3.5, 3.3.6, 3.3.7, 3.3.8, 3.3.9):** Plain-language task summaries paired with reference codes; context-sensitive help (`3.3.5`); reversible/verified/confirmed consequential submissions (`3.3.6` Error Prevention All); no redundant entry (`3.3.7`); no cognitive-function-test authentication barriers (`3.3.9`).
- **Mandatory Manual Assistive-Technology (AT) Review & No Unsupported Claim Rule:**
  1. Automated scans (`axe-core`, Playwright keyboard/reflow/contrast scripts) are **necessary but NEVER sufficient** for WCAG 2.2 AAA.
  2. Mandatory manual evaluation MUST execute: (a) full human keyboard-only walkthrough of J1–J8; (b) screen-reader testing across at least **two distinct AT stacks** (e.g., **NVDA + Firefox/Chrome**, **VoiceOver + Safari**, or **Orca + Firefox** on Linux); (c) OS `forced-colors` / high-contrast + `200%` zoom + `320px` reflow manual check; (d) cognitive/plain-language review.
  3. **Strict Conformance Rule:** Every criterion is recorded as `PASS_AUTOMATED_AND_MANUAL`, `PASS_MANUAL_ONLY`, `NOT_APPLICABLE_JUSTIFIED` (e.g., live synchronised audio/video captions if zero audio/video media exists), `FAIL`, or `UNVERIFIED`. **Any uncompleted manual check MUST remain `UNVERIFIED` and strictly blocks any WCAG 2.2 AAA conformance claim.**

---

## 8. HCI / UX Evaluation Plan & `RIALU-PROD-001` Alignment (`G2`)

Full machine-readable specification: [hci-ux-evaluation-plan.json](../../reports/commercial/RIALU-C003-R1/hci-ux-evaluation-plan.json).

### 8.1 Explicit Non-Duplication Boundary with `RIALU-PROD-001`
`RIALU-PROD-001` (`fd6522ad:briefs/RIALU-PROD-001.md`) owns the **comparative human productivity benchmark** (4-arm Latin-square `A/B/C/D`, primary contrast `D vs C` accepted deliverables per active human hour, `>=24` matched task families, blinded quality gate, human-subject ethics/consent). **Commercial `C003-R1`/`C005-R1` MUST NOT duplicate a competing productivity trial.** Instead:

| Evaluation Concern | Owner | Method & Output |
| --- | --- | --- |
| **Comparative productivity & orchestration-time uplift (`D vs C`)** | **`RIALU-PROD-001`** (shared v2) | 4-arm matched task families (`96+` attempts), active-time accounting, blinded quality rubrics. Commercial PRD treats PROD-001's 60–75% overhead / 50–100% uplift / 3x capacity figures strictly as unvalidated `[COMMERCIAL_HYPOTHESIS]` until PROD-001 G3–G8 completes. |
| **HCI / UX usability, comprehension, accessibility & failure recovery** | **`RIALU-006` + `C005-R1`** (consuming PROD-001 event/clock instrumentation) | Scripted automated UX/accessibility harness + structured manual usability & assistive-tech task sessions over synthetic fixtures testing learnability, trust-boundary comprehension, error recovery, and WCAG 2.2 AAA conformance. |

### 8.2 Synthetic HCI / UX Evaluation Personas
1. **`UX-P1` (Multi-Host Independent Builder — `S1a`):** Experienced CLI/Git/tmux user; low patience for approval ceremony; tests J1 onboarding, J3 approval speed, J4 AGY→Codex handover, and J7 travelling-laptop emergency stop.
2. **`UX-P2` (Small Hybrid Team Lead / Approver — `S2a`):** Technical lead overseeing 5 engineers and 2 shared GPU hosts; tests morning review cursor safety, J3 Timire `P06a` thermal placement review, J5 negative-result acceptance, and J6 `P04a` abandoned-container triage + `COST-001` spend review.
3. **`UX-P3` (Applied Research Team Maintainer — `S2b`, Non-Approver):** Researcher without approval privileges; tests J2 competing investigation contributions, submitting held proposals, understanding permission-denied explanations, and verifying negative results remain searchable.
4. **`UX-P4` (Keyboard-Only & Screen-Reader Operator — AT Profile):** Navigates exclusively via keyboard + NVDA/VoiceOver/Orca with `Contrast` and `Paper` palettes and `200%` zoom; tests J1–J8 landmark semantics, focus restoration, live-region politeness, chart table alternatives, and trust-mode announcements.
5. **`UX-P5` (High-Cognitive-Load / Small-Viewport Incident Responder):** Operating on a `320 CSS px` mobile/narrow split pane during a simulated compound outage (hosted plane + scheduler down); tests J7 `EMERGENCY` clarity, per-target acknowledgement comprehension, and explicit scoped recovery without accidental fleet release.

### 8.3 Two-Stage Evaluation Protocol & Quantitative Acceptance Targets
- **Stage A — Scripted Automated Checks (CI / Synthetic Fixtures — `C005-R1` G1–G2):**
  - Playwright + `axe-core` across all 10 views × 6 palette modes (`Dark`, `Light`, `Paper`, `Contrast`, `System→Light`, `System→Dark`) × 3 viewports (`320px`, `1280px`, `1920px`) × `200%` text zoom × `prefers-reduced-motion` × `forced-colors`.
  - Automated keyboard traversal asserting: zero focus traps, visible non-obscured focus indicator, exact focus restoration after modal/drawer dismissal, zero focus theft on live heartbeat injection, and `0` critical/serious `axe-core` violations.
  - Automated failure-state fixture injection verifying truthful `STALE`, `UNREACHABLE`, `DENIED`, `RECONCILIATION_REQUIRED`, and `DEGRADED_PERSISTENCE` UI states.
- **Stage B — Manual Usability & Assistive-Technology Evaluation (Internal Integrated Candidate — `C005-R1` G3; Human Consent Required):**
  - Executed on the integrated isolated candidate (`C005-R1` G3) with real consenting evaluators (never LLM/scripted proxies counted as human usability evidence; founder-only walkthroughs labelled separately and never generalised to external buyers).
  - **Metrics (reusing `RIALU-PROD-001` monotonic event timestamps and optional consented NASA-TLX / SUS instruments):**

| Metric | Operational Definition | Provisional Internal Beta Target (`[COMMERCIAL_HYPOTHESIS]`) | Blocking Failure Condition |
| --- | --- | --- | --- |
| **Task Completion Rate (Unassisted)** | % of core J1–J8 benchmark tasks completed accurately without facilitator rescue | `>= 90%` across nominal tasks; `>= 85%` across failure/recovery tasks | `< 80%` on any safety-critical task (J3 approval, J7 emergency containment, J8 scoped export) |
| **Time-on-Task** | Median active seconds per task (monotonic event clock; overlaps not double-counted per `PROD-001`) | J1 bootstrap `<= 10 min`; J3 grant review/approve `<= 60s`; J7 emergency stop `<= 30s`; J5 negative-result decision `<= 90s` | Approval or emergency containment exceeds `2×` target median due to UI confusion |
| **Critical Comprehension Error Rate** | % of trials where evaluator misreads `VIEWING` vs `CONTROLLING` vs `EMERGENCY`, mistakes `HELD` recommendation for `DISPATCHED`, or misreads `UNKNOWN` as `0` | **`0%` critical misinterpretation errors** | Any single unrecovered misinterpretation of trust mode, held state, or negative-result verdict |
| **Error Recovery Rate & Time** | % of injected failure states (stale auth, partial provisioning, ambiguous dispatch, lost device) recovered safely using UI guidance alone | `>= 90%` safe recovery within `<= 3 min` | Evaluator attempts unsafe workaround or loses draft/evidence during recovery |
| **Manual AT & WCAG 2.2 AAA Pass Rate** | Per-criterion status across all applicable Level A/AA/AAA checks on `>=2` screen-reader stacks | `100%` of applicable criteria verified (`PASS` or `NOT_APPLICABLE_JUSTIFIED`) before any AAA claim | Any `UNVERIFIED` or `FAIL` criterion blocks AAA conformance claim |
| **Optional Consented Usability / Load** | SUS (0–100) and optional NASA-TLX (0–100) — never inferred covertly | SUS `>= 75`; NASA-TLX `<= 55` on routine governance | Recorded honestly alongside qualitative friction notes; never silently suppressed |

---

## 9. Provisional Commercial Hypotheses: Packaging, Pricing, Support, Privacy & Release (`G3`)

> **Strict Non-Commitment Notice:** Everything in Section 9 is tagged **`[COMMERCIAL_HYPOTHESIS]`** and **`[UNRESOLVED_RIGHTS_SECURITY]`**. Zero live interviews (`0 / 16+` in `C002-R1`), zero willingness-to-pay validation, zero Irish counsel opinion (`C001-A`), and zero licensing decisions exist today. **Product distribution, customer contracts, EULA, licensing changes, and public brand usage remain strictly `BLOCKED` until applicable rights, security, and demand clearances are completed.**

### 9.1 Provisional Packaging & Licensing Hypotheses (`[COMMERCIAL_HYPOTHESIS]` — Held Pending `OD-A3`/`OD-A4` + Counsel + `C002-R1`)
All tiers enforce **mandatory private execution authority** (never an upsell), **single-organisation local-first deployment**, **one Rialú UI**, and **WCAG 2.2 AAA + 5 palettes**:

| Hypothesis Option | Proposed Packaging Boundary | Indicative Price Band (`[COMMERCIAL_HYPOTHESIS]` — Unvalidated) | Licensing Hypothesis (`C001-A` Ref) | Key Open Dependencies |
| --- | --- | --- | --- | --- |
| **Solo Self-Hosted Wedge (`S1a`)** | Single operator, up to 3 enrolled hosts, full private authority, Timire integration, 4+1 adapters, WCAG AAA UI. | `$0` community/source-available OR `$12–$20/mo` (`€120–€200/yr`) for turnkey packaged updates & support *(subject to `H-P1` and `KS-2`)* | Test **`L2`** (MIT/Apache inspectable `rialu-agent` + proprietary governance core) vs **`L1`** (all-proprietary) vs **`L3`** (open-core CE) | `OD-A3`, `BLK-IP-01`..`04`, `C002-R1` `H-P1`/`H-D1` |
| **Team Self-Hosted Governance (`S2a`/`S2b` — Primary Commercial Hypothesis)** | Single organisation (up to 15 users, 10–25 enrolled hosts), org role separation (Owner/Approver, Maintainer, Observer), Timire `P06a` placement, `P04a` abandoned-workload findings, `COST-001` infrastructure summaries, hash-chained audit export & backup/restore CLI, business-hours support. | **`$125–$200/mo` per team** OR **`$1,500–$3,000/yr` annual self-hosted licence** (flat team + host band; zero per-token or per-agent-hour markups per `H-P2`/`H-P3`) | Subject to Irish IP counsel (`BLK-IP-01`–`04`, `BLK-IP-08`) and clean commercial repository separation (`OD-A7`) | `C002-R1` `D3` (`>=50%` `S2` acceptable `>= $125/mo` or `>= $1,500/yr` AND `>=40%` `L3`/`L4`), `OD-A1`–`OD-A7` |
| **Distribution Format (`OD-A4`)** | Candidate A: Python wheel/package + customer-built Dockerfile (avoids redistributing GPL-2.0 `git`/OS binaries). Candidate B: Vendor-published signed container images (triggers `BLK-IP-09` GPL compliance pipeline). | Included in tier | Must bundle all JS/CSS assets locally + CycloneDX/SPDX SBOM + `THIRD_PARTY_NOTICES` (`BLK-IP-07`) | `OD-A4`, `BLK-IP-07`, `BLK-IP-09`, `C004-R1` G3 |

### 9.2 Provisional Customer Support, Privacy, Retention & Access Policy (`[COMMERCIAL_HYPOTHESIS]`)
- **Customer Support Boundaries:**
  - *Self-hosted boundary:* Vendor provides reproducible install/upgrade/rollback runbooks, diagnostic bundle redaction CLI (customer-reviewed before sharing), security advisory notices, and asynchronous ticket support during defined business hours (no SLA penalty commitments in beta).
  - *Zero remote vendor backdoor:* Vendor **never** holds customer signing keys, worker credentials, or remote root access into a customer's private control plane or fleet.
- **Privacy, Data Custody & GDPR Posture (Local-First Advantage — Counsel Review Required per `BLK-IP-08`):**
  - Customer remains sole **Data Controller** (and operator) for all source code, briefs, decisions, worker telemetry, and audit receipts stored locally in the customer's SQLite database.
  - Zero telemetry "phone-home" by default; zero third-party browser CDNs (`BLK-IP-07`); zero collection of customer prompts, transcripts, or secrets.
  - Explicit configurable retention & deletion controls per organisation: soft-archive (default searchable history) vs hard purge of project artifacts/observations while preserving minimal redacted security-audit receipt integrity (documented transparently in counsel-reviewed privacy notice).
  - *Personal data hygiene:* Zero personal owner data, production topology, or real credentials in any installer fixture, test seed, or documentation (`BLK-IP-08`).

### 9.3 Preserved `C002-R1` Frozen Gates (`D1`–`D5`), Kill-Switches (`KS-1`–`KS-4`) & PRD Revision Criteria
This provisional PRD **preserves verbatim** the frozen `C002-R1` decision matrix (`0e4aa30d:reports/commercial/RIALU-C002-R1/protocol-freeze.md`):
- **Frozen Quotas:** `>=16` eligible consented interviews (`>=10 S2a/S2b`, `>=6 S1a`), `<=40%` warm-network cap, `0` synthetic interviews counted.
- **Frozen Dimensions:** `D1` Acute Behavioral Pain (`>=60%` `L2+` for `>=2` core capabilities), `D2` Segment Clarity, `D3` WTP & Packaging Fit (`>=50%` `S2` acceptable `>=$125/mo` or `>=$1,500/yr` AND `>=40%` `L3`/`L4`), `D4` Trust/Deployment/Ceremony Acceptance (`>=60%` open/inspectable agent + selective human approval), `D5` Upstream Reconciliation (`C001-A` + `C001-B` + WCAG AAA effort + `C002-R1` reconciled in `C002-R2`).
- **Frozen Kill-Switches:** `KS-1` (`<4/16+` `L3`/`L4` commitment → automatic `NO-GO`/`HOLD`), `KS-2` (solo-only demand `<=$15/mo` with zero `S2` pull → automatic `NO-GO` for commercial SaaS), `KS-3` (unresolved `C001-A`/`C001-B`/`C002-R1`/`C002-R2` reconciliation → automatic `HOLD`), `KS-4` (any threat to internal v2/production → automatic `HOLD`/reject).

**Mandatory PRD Revision Triggers on `RIALU-C002-R2` Disposition** (tracked in detail in [assumptions-and-decisions.md](../../reports/commercial/RIALU-C003-R1/assumptions-and-decisions.md)):
- **`GO`:** Lock final `C003` commercial PRD from this provisional draft (reconciling any interview-driven packaging/licensing/BYO adjustments), confirm `OD-A1`–`OD-A7`, proceed only after `BLK-IP-01`–`08` and `REM-01`–`09` gates clear.
- **`PIVOT / NARROW`:** Revise PRD scope strictly along the evidenced pivot (e.g., passive fleet observability + `P04a`/`P06a`/audit ledger before full gated dispatch if `D4` pivots; lightweight annual self-hosted license if `D3` sits at `$50–$124/mo`; drop optional `REM-10` BYO memory if zero pull) while preserving private-authority safety invariants and WCAG 2.2 AAA unless owner records an explicit written scope amendment.
- **`HOLD`:** Freeze all commercial-incremental packaging build work (`REM-09`, external beta prep); continue only shared internal v2 engineering (`000-R1`..`010`, `TIMIRE-SEC-001`, `RIALU-SEC-001`) that delivers standalone internal value.
- **`NO-GO`:** Permanently archive commercial packaging, pricing, brand, and external-beta sections (`C003`–`C005`); retain all shared v2 engineering improvements (`P01`–`P12`, WCAG 2.2 AAA, private authority) exclusively for internal Rialú 2.0 (or separately approved non-commercial OSS).

---

## 10. Staged Release Criteria (Strict Separation of Engineering vs. Commercial Clearance)

| Stage | Purpose | Mandatory Entry & Exit Evidence | Authorised Today? |
| --- | --- | --- | --- |
| **Stage 0 — Provisional Scope (`C003-R1`)** | Reversible commercial PRD, traceability, HCI/UX plan, dependency DAG & effort estimate | Owner review `ACCEPTED` on `C003-R1` deliverables (unlocks `C004-R1` design & `C005-R1` G0–G2 planning/fixtures only) | **In review (this brief)** |
| **Stage 1 — Internal Integrated Engineering Candidate (`C005-R1` G3–G4)** | Isolated internal evaluation with synthetic fixtures; zero external users | Accepted `RIALU-000-R1`, `AUDIT-001`, `C001-B-R1`, `C004-R1`, `TIMIRE-SEC-001`, `RIALU-SEC-001`, shared v2 `001`–`010` (or explicit equivalent), `REM-01`–`REM-09` passing offline & integrated tests, independent security review, manual WCAG 2.2 AAA AT review, explicit owner release | **HELD** |
| **Stage 2 — External Private Beta (`C005` Original)** | First external non-production customer trial | **All Stage 1 gates PLUS:** `C002-R1` live quotas met (`>=16` eligible), `C002-R2` signed owner `GO`/`PIVOT`, Irish IP counsel clearance (`BLK-IP-01`–`08`, `OD-A1`–`07`), `PRIV-HYG-01`–`06` closed off-Git, clean commercial repo & SBOM/notices, counsel-approved EULA/privacy notice, zero residual `Faire` branding, separate explicit owner launch authorisation | **BLOCKED (Parked)** |
