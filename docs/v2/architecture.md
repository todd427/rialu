# Rialú v2.0 — System Architecture

**Brief:** RIALU-000 (Gate G1) · Revised by RIALU-000-R1, RIALU-000-R2, RIALU-000-R3 & RIALU-000-R4
**Status:** Proposed — Pending Independent Review & Owner Acceptance
**Base PRD:** [docs/rialu-prd-v2.md](../rialu-prd-v2.md)
**Policy Contract:** [docs/v2/contracts/policy-v2.json](contracts/policy-v2.json) (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`)

---

## 1. Architectural Question and Design Principle

> *How can a single workspace remain useful when its hosted copy is unavailable or untrusted?*

Rialú v2.0 separates **visibility and drafting** (which may be hosted for convenience) from **authority and execution** (which remain strictly private, owner-confirmed, and verifiable without the hosted copy). A single interaction model and versioned contract span the browser UI, the private control surface, and scoped MCP — while Faire's useful operator workflows are absorbed progressively into one product rather than split across two competing dashboards.

This architecture follows [NIST SP 800-207 (Zero Trust Architecture)](https://csrc.nist.gov/pubs/sp/800/207/final), the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html), the [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html), and [WCAG 2.2](https://www.w3.org/TR/WCAG22/).

---

## 2. Epistemic Classification: Current vs Proposed vs Unverified

To prevent specification drift or premature production claims, every capability is classified into one of three categories:

| Category | Definition | Examples in Rialú |
| --- | --- | --- |
| **Current documented capability** | Verified in repository source files at registration commit `a796add59c205a4423d098c7b004fb133d94bafd`. | FastAPI + SQLite WAL (`main.py`, `db.py`), two-door `CanonicalHostMiddleware` + `cf_access.py`, `auth.py` Bearer token check, `ws_hub.py` agent/viewer/terminal WebSocket bridge, `faire_hub.py` broadcast hub, `mcp_server.py` OAuth 2.1 with `FoxxeOAuthProvider` TOTP consent gate, `routers/machines.py` per-die telemetry normalisation, `routers/briefs.py` 5-state vocabulary scan, `routers/lifecycle.py` monotone sync, `routers/spend.py` idempotent rollup receiver, `routers/divergence.py` local-only digest, `routers/decisions.py` pending/respond queue. |
| **Proposed v2 design** | Specified in RIALU-000 and modelled offline in `tools/v2_policy/`; not yet deployed or wired into live code. | Separate Private Control Plane (`private_verifier`), separate user + device authentication on enrolled Féith devices, single-use field-bound execution grants, two-phase claim + pre-launch verification, direct owner-to-worker emergency control without hosted UI or scheduler, durable quarantine-on-reconnect, immutable publication extracts with independent freeze check, unified v2 read/write schema (RIALU-001..009). |
| **Unverified assumption / external dependency** | Relies on systems outside this repository or live infrastructure not exercised offline. | Live Féith overlay enrollment, peer discovery, and coordinator failover mechanics; live Timire scheduler wire protocol version and queue persistence; live Taisce scoped-secret issuance API and outage behaviour; live Cloudflare DNS/Access configuration and Fly deployment posture; installed coding-agent CLI hook parity across AGY, Codex, Claude Code, and MCode. |

---

## 3. Component Architecture

```mermaid
flowchart TB
    subgraph OwnerDevices["Owner Surfaces (Enrolled Devices)"]
        Browser["Browser UI (Hosted View / Drafts)"]
        PrivUI["Private Control Console (Workstation + Travelling Laptop)"]
        OptShell["Optional Thin Desktop Shell (Native Notifications/Windows)"]
    end

    subgraph ExternalAssistants["External AI Assistants & Clients"]
        MCPClients["Scoped MCP Clients (Research Assistants)"]
    end

    subgraph HostedPlane["Untrusted Hosted Plane (Public Edge)"]
        HostedApp["Hosted Rialu Service (Scoped Read Projections + Draft Proposals)"]
        HostedDB["Hosted Read/Draft Store (Untrusted Copy)"]
        HostedApp --> HostedDB
    end

    subgraph PrivatePlane["Authoritative Private Control Plane (Private Overlay)"]
        PrivVerifier["Private Authority & Verifier (Decisions, Grants, Revocations, Receipts)"]
        PrivDB["Authoritative Private Store (SQLite WAL + Append-Only Receipts)"]
        Timire["Timire Scheduler (Independent Queue, Claims & Dispatch)"]
        Taisce["Taisce (Scoped Secrets Service)"]
        Teas["Teas (Per-Die Telemetry Feed)"]
        Mnemos["Mnemos (Recall & Approved Summaries)"]
        GitStore["Git Repositories (Specs, Code, Safe Evidence)"]
        PrivVerifier --> PrivDB
    end

    subgraph Workers["Enrolled Worker Fleet (Synthetic Roles)"]
        W1["worker-alpha (Agent + Bounded Adapter Runner)"]
        W2["worker-beta (Agent + Bounded Adapter Runner)"]
        W3["worker-gamma (Intermittent / Travelling Worker)"]
    end

    subgraph PubPlane["Separate Publication Boundary"]
        PubReviewer["Publication Reviewer / Separate Publisher"]
        PublicShowcase["Separate Public Showcase (No Automatic Feed)"]
        PubReviewer --> PublicShowcase
    end

    Browser -->|Scoped read & untrusted drafts| HostedApp
    MCPClients -->|OAuth 2.1 scoped read & proposals| HostedApp
    OptShell -.->|Optional thin wrapper| Browser
    OptShell -.->|Optional thin wrapper| PrivUI

    HostedApp -.->|Untrusted proposals imported & verified| PrivVerifier
    PrivVerifier -->|Sanitised scoped read projections| HostedApp

    PrivUI -->|Separate User + Device Auth| PrivVerifier
    PrivUI -->|Direct Authenticated Emergency Control| W1
    PrivUI -->|Direct Authenticated Emergency Control| W2
    PrivUI -->|Direct Authenticated Emergency Control| W3

    PrivVerifier -->|Single-Use Bound Grants| Timire
    Timire -->|Dispatch with Grant + Pre-Launch Recheck| W1
    Timire -->|Dispatch with Grant + Pre-Launch Recheck| W2
    Timire -->|Dispatch with Grant + Pre-Launch Recheck| W3

    W1 -->|Worker-Attested Observations & Receipts| PrivVerifier
    W2 -->|Worker-Attested Observations & Receipts| PrivVerifier
    W3 -->|Worker-Attested Observations & Receipts| PrivVerifier

    W1 -.->|Per-die metrics| Teas
    PrivVerifier -.->|Approved summaries via outbox| Mnemos
    PrivVerifier -.->|Pinned revisions| GitStore
    Timire -.->|Scoped runtime secrets| Taisce

    PrivVerifier -->|Owner-Approved Immutable Extract + Freeze State| PubReviewer
```

### Architectural Invariants

1. **Hosted Rialú is never a trust root.** Even under complete hosted compromise, hosted Rialú holds no private approval credentials, cannot mint or mutate grants, cannot dispatch work, cannot open worker shells, and cannot publish.
2. **Private authority is the system of record for decisions and permissions.** Hosted edits arrive as untrusted drafts/proposals and are reconciled by stable opaque IDs and optimistic versions — never last-writer-wins.
3. **Timire remains independently deployable.** Rialú displays the queue and submits held proposals; Timire enforces queue claims, capacity, dependencies, and single-use grant consumption.
4. **Workers attest locally and verify independently.** Workers re-verify bound grants, revocation freshness, capacity, and quarantine state immediately before launch, and honour direct authenticated owner emergency commands without hosted Rialú or Timire.
5. **Publication is structurally decoupled.** Only an explicitly owner-approved immutable extract enters the separate publication boundary, where the independent `publication_reviewer` verifies both extract integrity and the publication freeze flag.

---

## 4. End-to-End Lifecycle Sequence Diagrams

### 4.1 Idea to Held Job, Independent Approval, Execution, Evidence Return, and Owner Review

```mermaid
sequenceDiagram
    autonumber
    actor Owner as Owner (Enrolled Device)
    participant Assist as Research Assistant (MCP)
    participant Hosted as Hosted Rialu (Untrusted)
    participant Priv as Private Verifier (Authority)
    participant Sched as Timire Scheduler
    participant Worker as Worker Node (worker-alpha)
    participant Pub as Separate Publisher

    Owner->>Hosted: Capture 1-sentence idea & open investigation
    Assist->>Hosted: Append scoped contribution & evidence links (read/propose)
    Hosted-->>Priv: Forward untrusted proposal (state=held, no authority)
    Priv-->>Priv: Strip untrusted claims; store held proposal

    Note over Owner,Priv: Owner opens independently trusted Private Control Surface
    Owner->>Priv: Authenticate User + Enrolled Device (separate proofs)
    Priv->>Owner: Display exact bound fields (repo, commit, target, tool, limits, expiry)
    Owner->>Priv: Confirm approval -> mint single-use bound Grant (request_id)

    Sched->>Priv: Atomically consume Grant -> persist authoritative Timire Claim + resource reservation
    Priv-->>Sched: ClaimRecord persisted (competing consumers denied atomically)
    Sched->>Worker: Dispatch immutable spec with bound Grant & Claim reference

    Worker->>Worker: Pre-launch recheck (persisted Timire Claim, identity map, bindings, expiry, 60s auth freshness, capacity without double-count, quarantine)
    Worker->>Worker: Atomically commit start, claim->started transition, run event & receipt (rollback on write failure)
    Worker->>Priv: Return worker-attested evidence & sanitised Receipt (allowlisted public evidence)
    Priv-->>Priv: Record receipt idempotently; preserve scientific vs engineering status
    Priv->>Hosted: Project sanitised status update (no secrets/raw transcripts)

    Owner->>Priv: Review evidence & record Owner Disposition (e.g., accept negative result)
    opt Explicit Public Release
        Owner->>Priv: Approve immutable extract digest (separate action)
        Pub->>Priv: Verify immutable extract grant & check publication_frozen == false
        Pub->>Pub: Publish immutable extract to separate public destination
    end
```

### 4.2 Direct Emergency Stop, Disconnected Worker, Late Reconnect, and Authorised Recovery

```mermaid
sequenceDiagram
    autonumber
    actor Owner as Owner (Travelling Laptop)
    actor OwnerDesk as Owner (Secondary Workstation)
    participant Hosted as Hosted Rialu [DOWN]
    participant Sched as Timire Scheduler [DOWN]
    participant WAlpha as worker-alpha [ONLINE]
    participant WGamma as worker-gamma [DISCONNECTED]
    participant Priv as Private Authority Store

    Note over Hosted,Sched: Hosted UI and Timire Scheduler are both unavailable
    Note over WGamma: Accidental disconnect preserves existing running job

    Owner->>WAlpha: Direct Emergency STOP + Lockdown (User + Device Auth)
    WAlpha->>WAlpha: Independently verify Owner + Device + local revocation state
    WAlpha->>WAlpha: Stop owned running jobs; persist quarantine & lockdown
    WAlpha-->>Owner: Receipt: acknowledged (confirmed=true)

    Owner->>WGamma: Direct Emergency STOP + Lockdown (User + Device Auth)
    WGamma--xOwner: Connection unavailable
    Owner->>Priv: Record TARGET_UNREACHABLE (confirmed=false) & persist OutstandingOrder across restarts

    Note over WAlpha,WGamma: Process restart occurs; durable restrictive state & OutstandingOrder persist
    Note over OwnerDesk,Priv: Even if fleet_lockdown_release runs first, WGamma's OutstandingOrder remains pending
    WGamma->>Priv: Late reconnect observed -> reconcile OutstandingOrder BEFORE accepting work
    WGamma->>WGamma: Stop missed job, enter durable QUARANTINED state & emit reconciliation receipt
    WGamma--xWGamma: Deny pre-emergency & lockdown work (0 side effects)

    Note over OwnerDesk,Priv: Distinct single-use recovery grants (worker_resume vs fleet_lockdown_release)
    OwnerDesk->>Priv: Verify fresh auth state (<=60s) & mint bound worker_resume Grant
    OwnerDesk->>WGamma: Issue authorised worker_resume (no caller-flag scope widening)
    WGamma->>WGamma: Clear worker quarantine only; post-recovery work needs fresh approval + Timire claim
```

---

## 5. Record Ownership, Identity, Freshness, Conflict, and Audit Rules

### 5.1 System-of-Record Ownership Map

| Domain / Entity | Authoritative Owner | Hosted Rialú Role | Notes |
| --- | --- | --- | --- |
| Specifications, code, briefs, safe evidence | **Git** | Read-only cached index / scan projection | Pinned by repository + exact commit SHA. |
| Owner decisions, permissions, grants, revocations, lockdowns, audit receipts | **Private Authority (`private_verifier`)** | Read-only projection; draft proposals only | Survives total loss or compromise of hosted Rialú. |
| Ideas, investigations, contributions, project metadata | **Private Authority** (reconciled from drafts) | Scoped read/write draft workspace | Hosted edits imported as untrusted versions; conflicts surfaced. |
| Queue claims, job dependencies, resource reservations, dispatches | **Timire (`scheduler`)** | Read-only queue projection & held proposal intake | Release/dispatch never equated with execution completion. |
| Local process state, worktree attribution, execution receipts | **Worker (`worker`)** | Sanitised observation view | Worker attests locally; no identity derived solely from slug/cwd/PID. |
| Per-die CPU/GPU/thermal telemetry | **Teas** (fed by workers) | Read-only gauge projection | Unknown stays `null`, distinct from `0`. |
| Recall index and approved summaries | **Mnemos** | Scoped recall search proxy | Delivered via idempotent outbox; never blocks run completion. |
| Runtime credentials and scoped secrets | **Taisce** | Zero secret access | Scoped per authorised service only; vault already removed from Rialú (migration 020). |
| Public extracts and publication freeze enforcement | **Separate Publisher (`publication_reviewer`)** | Read-only status link | No automatic public feed; publisher checks freeze independently. |

### 5.2 Stable Entity Identity and Envelope Metadata

Every v2 domain record separates:
- `programme`, `project`, `workstream`, `brief_revision`, `job_proposal`, `run_attempt`, `session`, `machine`, `artifact`, `observation`, `decision`, `publication_extract`.
- An agent switch creates a new `session` under the same `run_attempt`. A deliberate retry creates a new `run_attempt` with retry ancestry and requires new owner approval.
- Every event/receipt carries: opaque entity ID, `source_event_id`, `producer`, `entity_revision`, UTC `occurrence_ts`, UTC `ingested_ts`, `actor_id` / `actor_role` (+ `actor_device_id` where applicable), `correlation_id`, `causation_id`, and `schema_version`.
- Legacy v1 integer IDs are linked as external foreign keys during migration (RIALU-001/009) without reassigning them.

### 5.3 Orthogonal State Axes

The architecture strictly separates state dimensions that v1 conflated:
1. **Project lifecycle** (`research | development | running | deployed | paused | shipped | archived`) — cannot be closed solely by a commit, agent exit, or stale heartbeat.
2. **Brief scan status** — retains the existing 5-value fleet vocabulary (`not-started | ready | in-progress | parked | done`, plus `unknown`).
3. **Job proposal / queue state** (`held | approved | claimed | dispatched | cancelled | expired`).
4. **Observed liveness** (`online | stale | disconnected | unknown`) — intermittent laptops are normal, not incidents.
5. **Execution state** (`pending | running | waiting_input | stopped | blocked | failed | cancelled | finished | superseded`).
6. **Scientific verdict** (`supported | negative | inconclusive | invalid | sealed_unopened`) — independent of exit code; missing artifacts never become success.
7. **Owner disposition** (`pending_review | accepted | revision_requested | superseded | deferred | closed`) — a negative scientific result can be accepted without becoming a pass.
8. **Publication approval** (`private_only | extract_proposed | extract_approved | frozen | published`).

### 5.4 Freshness Limits, Conflict Resolution, and Audit Retention (R4)

| Mechanism | Revised R4 Contract (`policy-v2.json` `2.4.0`) | Behaviour on Violation / Edge Case |
| --- | --- | --- |
| Authorisation / revocation state freshness & proof lifetime | `max_auth_staleness_seconds = 60` (closed `[0, 60]`), `max_owner_confirmation_ttl_seconds = 60` (half-open `[confirmed_at, expires_at)`), `fail_closed_on_missing_worker_sync = true`, `enforce_worker_revocation_epoch = true` | **Fail closed** (`STALE_AUTHORISATION_STATE` / `OWNER_CONFIRMATION_EXPIRED`) past 60s or when `last_auth_sync_ts <= 0.0`; `CLOCK_ROLLBACK_DETECTED` on rollback across all paths including safety interlocks and `complete_run`; `WORKER_REVOCATION_EPOCH_STALE` when worker epoch lags store epoch. |
| Revocation propagation target | `revocation_propagation_target_seconds = 30` | Target distinct from hard 60s authority limit; delayed delivery, isolated workers, and persistence commit failures (`confirmed = false, durable_ack = false`) reported honestly after transaction exit; **no live SLA claimed**. Explicit `revoke_device` and `revoke_principal` APIs. |
| Approval-to-launch grant lifetime, completion & terminal lineage | `max_grant_ttl_seconds = 900` (15 min); approval-time immutable `bound_run_id` + Timire-bound `attempt_id` + authenticated `complete_run` | Half-open `[issued_at, expires_at)`: denies AT expiry (`now >= expires_at`). Does not terminate an already-running job. Worker cannot substitute `run_id` or `attempt_id`; public `complete_run()` requires valid non-revoked bound `worker_principal` matching `executor_role`, exact `attempt_id`, fresh sync/epoch/connection, non-degraded persistence, non-rollback monotonic time, and emits an audit receipt (write failure restores state/allocations and buffers reconciliation evidence). `verify_start_lineage()` verifies terminal timestamps (`>= executed_at`), completion identity/source, receipt linkage, and released allocations. Expired strictly-unstarted non-uncertain claims reclaim capacity atomically; uncertain launches never auto-reclaim and cannot be released while `reconciliation_required == true`. |
| Private terminal grant lifetime | `max_interact_ttl_seconds = 900` (15 min) | Single-use, private-only (`trusted_for_terminal = true`), half-open `[issued_at, expires_at)`. |
| Authorised job runtime ceiling | `max_runtime_seconds = 259200` (72 hours) | Supports multi-day runs (e.g., 47h experiments) launched within a 900s grant window. |
| External spend default | `default_cost_eur = 0.0` EUR | Any positive simulated spend across **all** actions requires an explicit, immutable scoped `BudgetApproval` with cumulative spend accounting; post-mint stages use strictly the exact persisted approval referenced by `grant.budget_approval_id` (no overwrite, caller substitution, or multi-grant overrun). |
| Capacity profile freshness & ceilings | `capacity_stale_after_seconds = 60`; `max_gpus = 2` per machine | Trusted fresh per-machine `CapacityProfile` required; CPU/memory/GPU bounded by machine ceiling and current available capacity without double-counting reservations; global `run_id`/`attempt_id` uniqueness across grants, claims, runs, and workers. |
| Telemetry freshness | `telemetry_stale_after_seconds = 120` | Rendered explicitly as stale with last observed UTC timestamp; unknown/non-finite (`NaN`/`Inf`) or rolled-back clock (`now < store.last_observed_ts`) rejected without halting; stale/unknown telemetry never triggers a local safety interlock halt. |
| Conflict resolution | No last-writer-wins for decisions or permissions | Optimistic version checks on stable IDs; conflicting content under one `receipt_id` rejected (`ReceiptConflictError`); conflicting/replayed `OwnerConfirmation.proof_id` denied without side effects; late `started` events cannot reopen terminal runs; older terminal events never overwrite newer terminal states. |
| Audit receipt continuity & degraded persistence | Append-only private store with persisted `receipt_seq`, `attempt_id`, `run_seq`, `consumed_owner_confirmations`, monotonic `_unpersisted_receipt_seq`, allowlisted `public_evidence`, `[REDACTED]` sentinel | Preserves every decision across evaluator recreation & file-backed restarts with deterministic equal-timestamp ordering; failed durable writes roll back authority-increasing actions (including grant-gated `scheduler.stop` and proof consumption) while letting emergency restrictions take local effect, buffering pending receipts **atomically inside the store lock**, and never returning `durable_ack = true` or `confirmed = true` on failed commits. |

### 5.5 Future Local Safety Interlock Telemetry Interface (Teas -> Worker)

To support autonomous local protection during accidental disconnect without mixing live hardware assumptions into the offline contract, future integration between Teas and worker nodes follows this interface contract:

| Interface Element | Contract Requirement |
| --- | --- |
| **Worker authentication & scope** | Only a known, non-revoked, allowlisted (`private_identity`) `worker` principal unambiguously bound to `sample.worker_alias` may invoke local interlock evaluation (works while disconnected); `hosted_service`, peer workers, `coding_agent`, empty/unknown auth signals, and revoked principals are denied. |
| **Input sample shape** | `{worker_alias, metric_name, value, observed_ts, dwell_observed_seconds, unknown}` where `value`, `observed_ts`, and `dwell_observed_seconds` MUST be finite numbers (`dwell >= 0`); `NaN`/`Inf`/`unknown = true`/`null` never halt a running job. |
| **Policy pre-approval** | Interlock policies MUST be pre-approved on `private_control` by an authenticated owner + enrolled non-revoked device (or `private_verifier` with canonical single-use `OwnerConfirmation` binding `policy_id`, `metric_name`, `threshold`, `dwell_seconds`, `worker_alias`, and epochs), blocked during `global_lockdown` or worker quarantine, and immutable (no duplicate `policy_id` overwrite). Policies whose approver or device was later revoked cannot trigger stops. |
| **Staleness & unknown handling** | Samples older than `telemetry_stale_after_seconds` (120s), host clock rollbacks (`now < store.last_observed_ts` or `now < policy.approved_at`), rolled-back sample timestamps, or `unknown = true` samples MUST NOT halt running jobs (`CLOCK_ROLLBACK_DETECTED` / `TELEMETRY_STALE_NO_HALT` / `TELEMETRY_UNKNOWN_NO_HALT`). |
| **Enforcement & receipts** | Only when a fresh, finite, known sample meets both `value >= threshold` and `dwell_observed_seconds >= dwell_seconds` for an applicable non-revoked approved policy does the worker stop owned running jobs, self-quarantine, invalidate pending local grants/claims (including `resume`), and emit a sanitised `INTERLOCK_TRIGGERED_STOP` receipt linked to `interlock_policy_id`. |
| **Hardware threshold boundary** | **No real thermal or power thresholds are selected in RIALU-000-R4.** Offline tests exercise synthetic dimensionless metrics only; real per-machine hardware thresholds require explicit owner approval prior to live deployment. |

---

## 6. Staged Path for Faire Parity and Legacy Compatibility

### 6.1 Hosted Routes Granting Machine Authority (v2 Release Blockers)

Inspection of the current codebase (`main.py`, `ws_hub.py`, `routers/machines.py`, `mcp_server.py`) identifies the following inherited hosted routes that currently exercise machine or write authority:

| Current Route / Surface | Current File | Authority Exercised Today | v2 Release Gate Requirement |
| --- | --- | --- | --- |
| `WS /ws/terminal/{machine}` | `main.py`, `ws_hub.py` | Interactive PTY shell on worker via hosted hub | **Blocks v2 release** until migrated to private control plane or disabled on hosted service. |
| `WS /ws/pane/{machine}/{pane_id}` | `main.py`, `ws_hub.py` | Live tmux pane mirror + keystroke injection via hosted hub | **Blocks v2 release** until migrated to private control plane or disabled on hosted service. |
| `POST /api/agent/action` | `routers/machines.py` | Remote `git_pull`, `process_kill`, agent actions via hosted hub | **Blocks v2 release** until replaced by Timire / private control grant path. |
| `POST /api/machines/{machine}/send` | `routers/machines.py` | Keystroke injection into remote tmux pane | **Blocks v2 release** until migrated to private control plane or disabled. |
| `POST /api/machines/{machine}/cc-session/start` & `/stop` | `routers/machines.py` | Remote launch/kill of coding-agent sessions | **Blocks v2 release** until routed through held proposal + bound grant + Timire. |
| `POST /api/machines/{machine}/init-repo` | `routers/machines.py` | Remote filesystem & git repository creation | **Blocks v2 release** until routed through RIALU-003 checkpointed private workflow. |
| `mcp_server.py` (`create_project`, `update_project`) | `mcp_server.py` | Direct database writes via hosted OAuth MCP | Document migration in RIALU-004: transition to scoped proposals / project-scoped permissions while preserving legacy compatibility until cutover. |
| `POST /api/decisions/{id}/respond` | `routers/decisions.py` | Decision resolution via hosted Bearer token | Transition to private authority ingestion; hosted responses become untrusted proposals unless confirmed on private surface. |

### 6.2 Four-Stage Migration Path

1. **Stage 1 — Foundation & Coexistence (RIALU-001 through RIALU-005):** Add versioned v2 tables and read/proposal endpoints strictly additively. Keep all existing v1/Faire endpoints and database schemas undisturbed so production workflows continue without interruption.
2. **Stage 2 — Unified Accessible Workspace & Private Control Plane (RIALU-006 through RIALU-008):** Deliver the unified browser UI (Overview, Ideas, Research, Projects, Operations, Machines, Queue, Decisions, Infrastructure, Archive) with WCAG 2.2 AAA target and selectable palettes, plus the separate Private Control Plane and Timire queue integration. Visually distinguish viewing, controlling, and emergency states.
3. **Stage 3 — Historical Reconciliation & Legacy Route Decommission Gate (RIALU-009):** Reconcile v1/Faire/Git/Timire/Rian/Mnemos records on disposable clones with dry-run totals and verified rollback. Prepare explicit owner-approved disablement/migration plan for every hosted machine-authority route in §6.1.
4. **Stage 4 — Integrated Acceptance & Faire Retirement Assessment (RIALU-010):** Evaluate full end-to-end parity against the capability inventory from RIALU-001. Retain an optional thin desktop shell only if native OS notifications or multi-window workflows still require it; retire standalone Faire state/API paths only upon explicit owner decision.

---

## 7. Recovery and Rollback Principles

- **Schema safety:** All v2 SQLite changes use additive migrations; rollback restores pre-cutover state without losing private owner decisions or audit receipts.
- **No silent auto-replay:** If a dispatch acknowledgement is ambiguous after a crash, Timire and workers reconcile state first rather than automatically replaying the job.
- **Independent recovery:** Recovery procedures do not assume hosted Rialú, public DNS, or any single fleet computer is online. See [trust-boundaries.md](trust-boundaries.md) for the complete failure-mode and outage resilience matrix.
