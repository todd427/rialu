# Rialú v2.0 — Architecture Decision Record (ADR-000)

**Brief:** RIALU-000 (Gate G4) · Revised by RIALU-000-R1, RIALU-000-R2, RIALU-000-R3 & RIALU-000-R4
**Status:** Proposed — Pending Independent Review & Owner Acceptance (R3 `49bcb789` was rated `REVISION_REQUIRED` in `RIALU-000-R3-REVIEW` [`be4359a4`]; R4 closes `REV-R3-01`..`REV-R3-05` in the offline model with `schema_version: 2.4.0`.)
**Date:** 2026-12-22 (R1 2026-12-24; R2, R3 & R4 corrective revisions 2026-12-30)
**Policy Contract:** [docs/v2/contracts/policy-v2.json](contracts/policy-v2.json) (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`)

This ADR records the foundational architectural and security boundary decisions proposed in RIALU-000. **Owner acceptance of this ADR precedes implementation of privileged boundaries in downstream briefs.**

---

## ADR-001: Split Untrusted Hosted Surface from Authoritative Private Control Plane

- **Status:** Proposed — Pending Owner Review
- **Context:** Rialú v1 serves both visibility (projects, telemetry, briefs, spend) and active machine control (browser terminals, tmux pane injection, remote agent actions, repo init) through a single hosted Fly.io origin behind Cloudflare Access. As documented in `docs/incident-2026-08-21-access-bypass.md`, any edge/DNS misconfiguration or hosted compromise exposes live shell authority.
- **Decision:** Demote hosted Rialú to a scoped read-projection and untrusted draft/proposal surface (`hosted_public`). Move all decision authority, grant minting, revocations, lockdowns, terminal interaction, and audit receipts to a separate Private Control Plane (`private_control`) reachable only over the private overlay.
- **Alternatives Considered:**
  1. *Harden hosted Rialú in place (keep shell/dispatch on hosted origin behind stronger edge auth):* Rejected — violates PRD P08 ("a simulated fully compromised hosted service alone cannot start, change, stop or publish work or obtain privileged credentials").
  2. *Eliminate hosted Rialú completely:* Rejected — degrades convenient read/draft access and public OAuth MCP research collaboration (PRD P02, P04).
- **Consequences:** Requires reconciliation between untrusted hosted drafts and authoritative private records using stable opaque IDs and optimistic versions (no last-writer-wins). Hosted compromise yields zero execution, admin, or publication capability.
- **Owner Judgement Needed:** Confirm hosting placement for the Private Control Plane (e.g., dedicated always-on private host vs replicated pair) — explicitly out of scope for RIALU-000 and deferred as an infrastructure decision per PRD.

---

## ADR-002: Separate User and Device Authentication with Multi-Device Direct Emergency Control

- **Status:** Proposed — Pending Owner Review
- **Context:** A solo operator works across a primary workstation and an intermittent travelling laptop. Relying on a single host, a shared bearer token, or hosted UI reachability creates a single point of failure or a lockout risk if a laptop is lost or the hosted/scheduler hosts go down.
- **Decision:** Authenticate the human owner (`principal`) and the enrolled Féith device (`device`) **separately** for every privileged action (`authorise`, `interact`, `stop`, `quarantine`, `revoke`, `resume`). Require at least two independent enrolled owner devices. Permit direct authenticated emergency commands (`stop`, `quarantine`, `revoke`) from any non-revoked enrolled device directly to reachable workers (`worker_direct_emergency`) without hosted Rialú or Timire.
- **Alternatives Considered:**
  1. *Shared owner bearer token across devices:* Rejected — cannot revoke a lost travelling laptop without breaking surviving devices or rotating secrets fleet-wide.
  2. *Route all emergency stops through Timire scheduler:* Rejected — fails when the scheduler host itself is unavailable or compromised (violates PRD P07).
- **Consequences:** Workers must maintain local verification material and local revocation state, and emergency commands must report honest per-worker delivery (`acknowledged`, `denied`, `unreachable`) rather than optimistic success.
- **Owner Judgement Needed:** Confirm the concrete cryptographic mechanism for enrolled device keys and interactive user step-up on each OS (e.g., FIDO2/WebAuthn + mTLS device certs vs Féith node identity + TOTP) before RIALU-008 implementation.

---

## ADR-003: Single-Use, Field-Bound Execution Grants with Two-Phase Verification

- **Status:** Proposed — Pending Owner Review
- **Context:** Approving an abstract "run job" action allows time-of-check-to-time-of-use (TOCTOU) tampering where a compromised hosted UI, assistant, or modified branch alters the commit, target host, tool, or cost limit after owner approval.
- **Decision:** Every execution approval mints a short-lived, single-use `Grant` bound to all 15 required fields (`request_id`, `action`, `project_id`, `subject_id`, `brief_revision`, `repository`, `commit`, `target`, `tool`, `limits`, `allowed_resources`, `expires_at`, `approval_epoch`, `executor_role`, `publication_epoch`, plus `budget_approval_id` for any positive spend across all actions, `recovery_scope` for recovery, and `bound_run_id` where supplied). Any material edit (including proposal `action`, `target`, or `executor_role`) invalidates approval. Verification occurs in two strict, non-bypassable phases: atomic consumption at Timire (`consume`) persisting an authoritative `ClaimRecord` with resource reservation and `executor_role`, followed by independent pre-launch re-verification at the target worker (`execute`) requiring that matching persisted claim, explicit worker identity mapping, matching `executor_role` (`worker` vs `coding_agent`), unique collision-free `run_id`/`attempt_id`, fresh worker sync and matching `revocation_epoch`, and fresh capacity profile (atomically reclaiming expired strictly-unstarted claims while never freeing uncertain launches). Direct worker execution shortcuts and caller-supplied claim flags are prohibited. Arbitrary shell parameters remain prohibited (`allow_arbitrary_shell = false`).
- **Alternatives Considered:**
  1. *Reusable project-wide execution tokens:* Rejected — enables replay, competing-consumer double dispatch, and silent cost/scope escalation.
  2. *Scheduler-only verification or optional worker claim check:* Rejected (R1 finding) — allowed direct worker execution to bypass Timire with zero linked claims.
- **Consequences:** Retries require explicit new run attempts and fresh owner grants. Proposals always arrive `held`. Every recorded start joins to exactly one matching, earlier approval and one matching, earlier Timire claim.
- **Owner Judgement Needed:** Review and approve or adjust the revised R1 offline policy defaults in `docs/v2/contracts/policy-v2.json`:
  - `max_auth_staleness_seconds`: `60` (1 min, closed `[0, 60]`; rollback fails closed)
  - `revocation_propagation_target_seconds`: `30` (propagation target only; no live SLA claimed)
  - `max_grant_ttl_seconds`: `900` (15 min, half-open `[issued_at, expires_at)` — denies at expiry)
  - `max_interact_ttl_seconds`: `900` (15 min, private-only, single-use)
  - `max_runtime_seconds`: `259200` (72 hours; short launch window never terminates an already-running job)
  - `default_cost_eur`: `0.0` EUR (any positive simulated spend requires an independently approved scoped `BudgetApproval`)
  - `max_gpus`: `2` per machine (bounded by current approved available capacity); CPU and memory bounded by machine-specific approved ceilings and current available capacity, whichever is lower.

---

## ADR-004: Legacy Hosted Machine-Authority Routes Block v2 Production Release

- **Status:** Proposed — Pending Owner Review
- **Context:** Current v1 Rialú exposes live machine-authority routes on the hosted app (`WS /ws/terminal/{machine}`, `WS /ws/pane/{machine}/{pane_id}`, `POST /api/agent/action`, `POST /api/machines/{machine}/send`, `POST /api/machines/{machine}/cc-session/start|stop`, `POST /api/machines/{machine}/init-repo`). Keeping these active on the hosted origin in v2 would nullify ADR-001 and PRD P08.
- **Decision:** Keep all v1 routes undisturbed during v2 development (RIALU-001..009) so current operations continue safely, but formally classify every hosted machine-authority route in `docs/v2/architecture.md §6.1` as a **hard v2 production release blocker** until each route is migrated to `private_control` or disabled on the hosted service with owner approval. Similarly, document legacy MCP write tools (`create_project`, `update_project`) for migration to scoped proposals in RIALU-004.
- **Alternatives Considered:**
  1. *Disable v1 terminal/action routes immediately in RIALU-000:* Rejected — violates RIALU-000 constraint ("keep all production code unchanged", "existing production routes stay undisturbed during development").
  2. *Keep hosted terminal as a fallback in v2:* Rejected — explicitly forbidden by RIALU-000 G2 ("No unrestricted shell through hosted Rialú") and PRD P08.
- **Consequences:** RIALU-009 and RIALU-010 must include explicit route-by-route migration/disablement verification before any v2 production cutover.
- **Owner Judgement Needed:** Confirm whether legacy `mcp_server.py` direct write tools (`create_project`, `update_project`) should remain behind an explicit compatibility flag during RIALU-004 or transition immediately to proposal-only mode for non-owner MCP clients.

---

## ADR-005: Fail-Closed Staleness, Quarantine-on-Reconnect, and Continuity on Accidental Disconnect

- **Status:** Proposed — Pending Owner Review
- **Context:** Intermittent connectivity (particularly on a travelling laptop or during an overlay/coordinator outage) must not cause silent insecurity OR needless destruction of long-running experiments.
- **Decision:**
  1. **Accidental disconnect preserves already-running jobs** unless an explicit emergency stop or an applicable pre-approved local safety interlock policy terminates them. Unknown or stale telemetry never halts a job.
  2. **Uncertain, stale (`> 60s`), or rolled-back authority denies all new work** (fail closed).
  3. **Restrictive states (revocations, quarantine, lockdown, publication freeze, consumed grants, outstanding emergency orders) persist durably across restarts.**
  4. **Outstanding emergency orders are persisted per disconnected worker and reconciled on reconnection before accepting work — even if fleet lockdown has since been lifted.**
  5. **Distinct, explicitly bound single-use recovery scopes (`worker_resume`, `fleet_lockdown_release`, `publication_unfreeze`) prevent scope widening.** Caller flags (such as `clear_global_lockdown=True` on worker resume) are rejected. Pre-emergency approvals and claims are invalidated, ordinary approvals during lockdown are blocked, and post-recovery work requires a fresh approval, fresh Timire claim, and worker recheck.
- **Alternatives Considered:**
  1. *Kill running jobs on heartbeat/connection loss:* Rejected — breaks long-running experiments on transient network blips and violates RIALU-000 G1 / R1 G4.
  2. *Auto-resume workers on reconnect or allow one flag to clear both worker quarantine and fleet lockdown:* Rejected (R1 finding) — conflates recovery scopes and risks silently reopening a worker that missed an emergency order.
- **Consequences:** Operators execute explicit scoped recovery steps in either order (`worker_resume` and `fleet_lockdown_release` independently) and mint fresh approvals for post-recovery runs.
- **Owner Judgement Needed:** Confirm real hardware safety interlock thresholds (e.g., thermal dwell or spend-rate cutoffs) separately prior to live deployment — RIALU-000-R1 models only synthetic dimensionless telemetry and selects no real thermal thresholds.

---

## ADR-006: Decoupled Publication Boundary with Immutable Extracts and Independent Freeze Check

- **Status:** Proposed — Pending Owner Review
- **Context:** PRD P12 requires that private research, operational records, and unreviewed artifacts never enter a public showcase automatically.
- **Decision:** Separate `owner` extract approval (`authorise` with `immutable_extract_digest`) from `publication_reviewer` execution (`publish` on `publisher_isolated`). The separate publisher MUST independently verify both the immutable extract digest and `publication_frozen == false` before publishing. `owner.publish` is denied directly to enforce two-step separation of duties; no automatic feed to AIHI is permitted.
- **Alternatives Considered:**
  1. *Allow hosted Rialú or owner dashboard button to push directly to public showcase:* Rejected — a compromised hosted UI or accidental click could leak private material and bypass freeze checks.
- **Consequences:** Public release always requires an immutable artifact hash, explicit owner extract approval, an unfrozen publication state, and execution by the isolated publisher boundary.
- **Owner Judgement Needed:** Confirm the target artifact packaging format (e.g., signed Markdown/JSON bundle + SHA-256 manifest) for the future separate publisher integration in RIALU-007/008.

---

## ADR-007 (R1 Addendum): Durable Audit Continuity, Degraded Persistence, and In-Process Concurrency Boundary

- **Status:** Proposed — Pending Owner Review (added in RIALU-000-R1)
- **Context:** Owner review of RIALU-000 (`3439ae5c`, review verdict `PARTIAL`) identified three gaps in the offline model: (a) recreating `PolicyEvaluator` from a snapshot reset an in-memory receipt sequence counter, causing receipt-ID collisions that silently dropped subsequent denials on the same `request_id`; (b) failed approvals emitted provisional `allow` receipts before failing TTL checks; and (c) competing-consumer tests ran sequentially on one thread rather than exercising real concurrent contention.
- **Decision:**
  1. Persist monotonic `receipt_seq`, `attempt_seq`, `claim_seq`, and `order_seq` inside `DurablePolicyStore` so evaluator recreation and restarts preserve every distinct decision with deterministic equal-timestamp ordering `(occurrence_ts, receipt_seq, receipt_id)`. Reject conflicting content under an existing `receipt_id` (`ReceiptConflictError`).
  2. Validate all approval invariants prior to emitting a single authoritative receipt matching the final decision (zero provisional success receipts).
  3. Guard all atomic store transactions with standard-library `threading.RLock` and snapshot rollback. On simulated durable write failure: roll back and block authority-increasing actions (preventing starts), while still enforcing local emergency restrictions, withholding durable acknowledgement (`durable_ack = false`), and requiring explicit owner reconciliation (`reconcile_persistence`) before reopening dispatch.
- **Explicit Simulation Limits:** The offline persistence and concurrency model exercises **in-process multi-threaded contention** over one shared `DurablePolicyStore` and JSON snapshot/temp-file replacement. It does **not** prove distributed consensus, multi-host locking, or OS/power-loss filesystem crash durability (deferred to RIALU-008/010 live qualification).

---

## ADR-008 (R2 Addendum): Role-Boundary Isolation, Owner Confirmation Proofs, Epoch-Wide Invalidation, and Atomic Degraded Buffering

- **Status:** Proposed — Pending Independent Review & Owner Acceptance (added in RIALU-000-R2, `schema_version: 2.2.0`)
- **Context:** Independent BUILD-001 G1 security review (`4ba9e1a6`) of R1 (`22b95ca2`) uncovered 18 findings (`SEC-R1-01`..`SEC-R1-18`) where matrix role conflation (`worker` performing owner admin actions), unenforced `private_verifier` owner+device confirmation, stale `resume`/`publish`/`export`/`stop` grants surviving new emergencies or freezes, `run_id` collisions, expired-claim capacity leaks, fail-open worker auth sync (`<= 0.0`), cumulative budget reuse, and unlocked degraded-receipt buffering violated stated invariants.
- **Decision:**
  1. **Strict role separation (`SEC-R1-01`, `02`, `03`, `15`):** `worker.stop` and `worker.quarantine` are restricted to `self_only_local_containment=true` (own `worker_alias` only) and can never reconcile persistence, lock down the fleet, stop peers, or freeze publication. `private_verifier` consequential actions (`authorise`, `quarantine`, `revoke`) strictly require an independently verified `OwnerConfirmation` (known non-revoked `owner` + enrolled non-revoked `device` bound to exact operation identity and freshness). Execution grants and claims bind `executor_role` (`worker` vs `coding_agent`).
  2. **Epoch-wide invalidation (`SEC-R1-04`, `05`):** Every emergency invalidates all affected grants including `resume`, `export`, and `stop`; `_verify_grant` enforces `approval_epoch` on all grants including `resume`. Publication freeze bumps `publication_epoch` and invalidates pre-freeze `publish`, publisher `export`, and `publication_unfreeze` grants; `publication_reviewer.export` enforces both freeze state and `immutable_extract_digest`.
  3. **Lifecycle, budget, and audit integrity (`SEC-R1-06`..`17`):** `run_id` uniqueness prevents active/finished allocation corruption; expired unstarted non-uncertain claims reclaim atomically while uncertain launches remain reserved; `BudgetApproval` is immutable with cumulative spend accounting across all actions; `worker_disconnect`, `refresh_auth_state`, and `propagate_revocation` persist durably and advance `last_observed_ts`; degraded pending receipts buffer atomically inside `store.transaction()` while `_lock` is held, and failed commits never return `durable_ack=true`.
  4. **Explicit compatibility bump:** Schema bumped `2.1.0 -> 2.2.0` (`policy_revision: RIALU-000-R2`), rejecting both `2.0.0` and `2.1.0` policy data.
- **Simulated vs Future Production Semantics:** `OwnerConfirmation`, SHA-256 `binding_digest`, monotonic `_unpersisted_receipt_seq`, `threading.RLock`, and file-backed JSON snapshots prove offline model invariants only. Real asymmetric signatures (Ed25519/JWS/mTLS/WebAuthn), cross-process SQLite WAL + `BEGIN IMMEDIATE`, distributed UUIDv7 receipt IDs, live Féith overlay routing, and live hardware interlock thresholds remain deferred to `RIALU-008`, `RIALU-SEC-001`, and `TIMIRE-SEC-001`.

---

## ADR-009 (R3 Addendum): Canonical Single-Use Authority, Approval-Time Run Lineage, Exact Budget Binding, and Role-Based Publication Freeze

- **Status:** Proposed — Pending Independent Review & Owner Acceptance (added in RIALU-000-R3, `schema_version: 2.3.0`)
- **Context:** Independent non-author security qualification of R2 (`RIALU-000-R2-REVIEW`, `f86d93ef`, verdict `REVISION_REQUIRED`) uncovered 8 unresolved offline-model findings (`REV-R2-01`..`REV-R2-08`, frozen as 20 RED tests): unbound `OwnerConfirmation` parameters, replayable/non-expiring/epoch-free confirmations, optional `bound_run_id=None` and unbound `attempt_id` allowing worker substitution, caller-supplied `BudgetApproval` substitution at consume/execute, literal `"publisher-isolated"` target alias bypass on `publication_reviewer.export`, premature `propagate_revocation` confirmation before durable commit failure, direct `evaluate(resume)` bypassing recovery preconditions, `complete_run` worker mismatch divergence, denylist `auth_signal` allowing empty/unknown values, missing interlock clock rollback watermark check, and missing `validate_policy_data` coverage of `quarantine_reconnecting_worker_under_lockdown`.
- **Decision:**
  1. **Unified typed canonical operation & single-use proof (`REV-R2-01`, `02`, `08`):** Represent every consequential operation across all helper and direct `evaluate()` paths as a frozen `CanonicalOperation` with strict finite validation (distinguishing `None` from `""`). Separate trusted proof creation (`create_owner_confirmation`) from untrusted `Proposal` and verifier consumption. Every `OwnerConfirmation` binds `proof_id`, `operation_kind`, `operation_digest`, `proof_digest`, bounded `expires_at` (`<= 60s` half-open on ALL consequential paths including revoke/freeze/uncertain-launch), and monotonic `(approval_epoch, revocation_epoch, publication_epoch)`. Consumed `proof_id` records persist atomically in `DurablePolicyStore.consumed_owner_confirmations` ONLY on allowed mutations; replay or conflict denies, and rollback on persistence failure reverts proof consumption cleanly. The same policy applies if an `owner` attaches an `OwnerConfirmation` (no competing second authority). Only two strictly restrictive local safety exceptions (`worker_reconnect` fail-closed quarantine and `worker` self-only local containment) are permitted and neither can confer new authority.
  2. **Authoritative approval-time `run_id` & Timire `attempt_id` lineage (`REV-R2-03`):** Every `execute` `Grant` authoritatively assigns and binds an immutable, globally unique non-empty `bound_run_id` at approval (`authorise_proposal`, via `store.next_run_id()` when not explicitly provided), checked across `issued_grants`, `claims`, `runs`, and `workers`. Timire `consume_grant` binds `claim.run_id == grant.bound_run_id` and unique immutable `claim.attempt_id`. Worker `execute_on_worker` rejects any caller substitution of either `run_id` or `attempt_id`. `store.verify_start_lineage()` verifies full `Grant -> Claim -> Execution -> Run` linkage including both IDs and monotonic terminal event ordering.
  3. **Exact persisted budget binding (`REV-R2-04`):** Post-mint stages (`consume`, `execute`, etc.) use strictly the exact persisted `BudgetApproval` referenced by `grant.budget_approval_id`; caller substitution of a different `BudgetApproval` is denied (`BUDGET_APPROVAL_MISMATCH`).
  4. **Role-based publication freeze, truthful durability, unified recovery/completion, and `2.3.0` contract (`REV-R2-05`..`08`):** Publication freeze, `publication_epoch`, and `immutable_extract_digest` apply by actual publisher role/action and approved destination match rather than literal alias. `propagate_revocation()` inspects `tx_info["durable_ack"]` strictly after `store.transaction()` exits and degrades truthfully (`confirmed=False, durable_ack=False`) while atomically buffering audit evidence. Direct `evaluate(action="resume")` enforces identical connection, unreconciled-order, scope, and epoch preconditions as helper methods without consuming single-use grants on denial. `complete_run()` validates worker ownership, optional worker principal, attempt_id, and allocation state atomically. Strict `allowed_authority_signals` allowlist, trimmed non-empty identities, interlock monotonic clock watermark, and complete `2.3.0` normative validation (rejecting `2.0.0`, `2.1.0`, `2.2.0`) are enforced.
- **No Live Security Claim:** RIALU-000-R3 remains an offline reference specification (stdlib-only, synthetic identities, `FakeClock`, in-process `RLock` + JSON snapshots). Production asymmetric cryptography, cross-process SQLite WAL atomicity, live Féith overlay routing, legacy route retirement, and live hardware interlock thresholds remain deferred and held until downstream qualification gates.

---

## ADR-010 (R4 Addendum): Authenticated Run Completion, Terminal Lineage, Degraded Reconciliation Safeguards, and Strict `2.4.0` Contract Validation

- **Status:** Proposed — Pending Independent Review & Owner Acceptance (added in RIALU-000-R4, `schema_version: 2.4.0`)
- **Context:** Independent non-author security qualification of R3 (`RIALU-000-R3-REVIEW`, `be4359a4`, verdict `REVISION_REQUIRED`) confirmed 19/20 prior `REV-R2` subfindings closed but uncovered 5 open findings (`REV-R3-01`..`REV-R3-05`, frozen as 9 RED probes): unauthenticated/role-blind/clock-rollback-permissive/un-audited public `complete_run()` and unverified terminal timestamps in `verify_start_lineage()`; incomplete historical test/assertion reconciliation; `reconcile_uncertain_claim(confirmed_not_started=True)` releasing capacity while `reconciliation_required == True`; unhandled `AttributeError` on malformed `OwnerConfirmation(owner=None)` in `approve_safety_interlock()`; split owner/device attribution when direct owner+device attaches another device's proof; permissive extra nested keys in `validate_policy_data()`; and dead `canonical_direct_emergency_operation` export plus stale `(R2)` doc references.
- **Decision:**
  1. **Authenticated completion & terminal lineage (`REV-R3-01`):** Public `PolicyEvaluator.complete_run()` strictly requires a non-revoked, allowlisted (`private_identity`), bound `worker_principal` matching the authoritative `executor_role` (`worker` vs `coding_agent`), `worker_alias`, and project scope, exact matching `attempt_id`, connected worker, fresh auth sync (`<= 60s`), current `revocation_epoch`, active run/allocation state, non-degraded persistence (`reconciliation_required == False`), and monotonic non-rollback timestamps (`now >= executed_at`, `now >= latest_ts`, no terminal order violation). There is NO public implicit trusted helper bypass. Valid completion atomically updates `runs` and releases `active_allocations`, emits an allow audit `Receipt`, and returns `durable_ack=True`. Replay of an already-terminal run and any denied call emit a safe deny audit `Receipt` without releasing capacity and raise `ValueError`. On durable write failure, `store.transaction()` rolls back state and restores `active_allocations`, sets `degraded_persistence=True` and `reconciliation_required=True`, and buffers explicit reconciliation audit evidence in `pending_audit_reconciliation` before raising `PersistenceWriteError`. `DurablePolicyStore.verify_start_lineage()` verifies terminal timestamps (`>= executed_at`), completion identity/role/source, completion audit receipt linkage, and absence of leaked allocations. Restrictive emergency stops (`issue_direct_emergency`, `worker_reconnect` outstanding-order reconciliation, `evaluate_safety_interlock`) record restrictive `"stopped"` terminal lineage attributed to `"owner"` or bound `"worker"` without expanding authority.
  2. **Degraded-persistence uncertain-claim safeguard (`REV-R3-03`):** `reconcile_uncertain_claim(confirmed_not_started=True)` fails closed with `RECONCILIATION_REQUIRED` while `store.reconciliation_required == True`, retaining `launch_uncertain=True`, reserved capacity, and unconsumed proof state until `reconcile_persistence()` succeeds durably.
  3. **Fail-closed malformed confirmation handling (`REV-R3-04`):** Every consequential path and receipt builder guards component types (`OwnerConfirmation`, `Principal`, `Device`, `assigned_projects`, finite numerics/integers) before dereference, returning fail-closed `DecisionResult(allowed=False, ...)` with safe audit receipts and zero unhandled exceptions.
  4. **Unambiguous direct attribution, strict recursive `2.4.0` validation, and reconciled emergency confirmation (`REV-R3-05`):** When a direct `owner + device` attaches an `OwnerConfirmation`, proof `owner.principal_id` and `device.device_id` must match the acting owner and device (`OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH` otherwise); the separate direct owner+device no-proof path remains governed strictly by `matrix.owner.*`. `issue_direct_emergency()` wires `canonical_direct_emergency_operation` for optional direct `owner + device` confirmation while preserving `allow_private_verifier_with_confirmation=False` (zero expanded emergency authority). `validate_policy_data()` enforces strict recursive exact-key validation across every nested section mirroring Draft 2020-12 `additionalProperties: false`, bumping schema `2.3.0 -> 2.4.0` (`policy_revision: RIALU-000-R4`, superseding `2.3.0` and explicitly rejecting `2.0.0`, `2.1.0`, `2.2.0`, and `2.3.0`).
  5. **Complete historical test reconciliation (`REV-R3-02`):** Restores all 23 omitted malformed-numeric checks, post-restart exact budget boundary, branch assertions, and non-vacuous alternated contention so raw unfiltered `pytest tests/` passes 100% green while preserving frozen R2/R3 red evidence and prior reports byte-for-byte.
- **Compatibility & Rollback Implications:** `2.4.0` is intentionally non-backward-compatible with `2.0.0`–`2.3.0` policy data and unauthenticated `complete_run()` callers; callers must supply valid authenticated `worker_principal` and matching `attempt_id` and load `2.4.0` policy data. Rollback reverts `dev/v2.0-rialu-000-r4` without modifying production runtime, v1/v2 database schemas, live routes, or frozen historical evidence.
- **No Live Security Claim:** RIALU-000-R4 remains strictly an offline reference specification (stdlib-only, synthetic identities, `FakeClock`, in-process `RLock` + JSON snapshots). Production asymmetric cryptography, cross-process SQLite WAL atomicity, live Féith overlay routing, legacy route retirement, and live hardware interlock thresholds remain deferred and held until independent R4 review, owner acceptance, and downstream live qualification gates.
