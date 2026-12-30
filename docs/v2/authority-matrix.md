# Rialú v2.0 — Authority Matrix and Permission Policy

**Brief:** RIALU-000 (Gate G2) · Revised by RIALU-000-R1, RIALU-000-R2, RIALU-000-R3 & RIALU-000-R4
**Status:** Proposed — Pending Independent Review & Owner Acceptance (`schema_version: 2.4.0`, `policy_revision: RIALU-000-R4`)
**Machine-Readable Policy:** [docs/v2/contracts/policy-v2.json](contracts/policy-v2.json)
**JSON Schema:** [docs/v2/contracts/policy-schema-v2.json](contracts/policy-schema-v2.json)
**Offline Reference Evaluator:** [tools/v2_policy/evaluator.py](../../tools/v2_policy/evaluator.py)

---

## 1. Core Policy Invariants

1. **Default deny:** Any unspecified role, unspecified action, unknown/missing principal, or unassigned project is **DENIED** (`deny_unspecified_actions = true`, `deny_cross_project = true`).
2. **No ambient or inherited owner authority:** None of the following signals may ever confer `owner` authority or satisfy privileged action checks (`non_authority_signals`):
   - `hosted_credential` (hosted Bearer token / API key)
   - `hosted_session` (hosted browser session / cookie)
   - `provider_account` (external AI provider identity / OAuth client)
   - `network_membership` (presence behind Cloudflare or on a private overlay alone)
   - `repository_write` (Git push or commit authorship)
   - `queue_entry` (presence of a proposal or item in Timire)
   - `machine_heartbeat` (worker HMAC heartbeat / telemetry stream)
3. **Independent confirmation on a trusted surface:** Owner approvals (`authorise`) MUST be displayed and confirmed on an independently trusted private surface (`private_control`) with separate user + enrolled non-revoked device authentication. Untrusted proposal metadata from `hosted_public` is stripped and ignored.
4. **No hosted terminal:** `interact` is prohibited on `hosted_public`. It is allowed only on `private_control` with separate user+device auth, a dedicated time-bounded `interact` grant (`max_interact_ttl_seconds = 900`), and full audit attribution.
5. **Exact field binding, approval-time `run_id` & Timire `attempt_id` lineage, and mandatory Timire claim (R3):** Every bound grant pins all 15 required fields (`approval_epoch`, `executor_role`, and `publication_epoch`, plus `recovery_scope`, `budget_approval_id`, `immutable_extract_digest`, and for every `execute` grant an authoritative immutable non-empty `bound_run_id` assigned at approval); **any material edit** invalidates approval immediately. Empty-string or padded request fields never skip binding checks. Timire `consume` binds `claim.run_id == grant.bound_run_id` and unique immutable `claim.attempt_id`; worker `execute` (for `worker` and `coding_agent`) forbids caller substitution of either `run_id` or `attempt_id`, verifies exact persisted `BudgetApproval` (no substitution), fresh worker sync (`last_auth_sync_ts > 0.0` and `<= 60s`), matching `last_revocation_epoch`, and fresh trusted per-machine capacity — no direct execution shortcut or caller-supplied claim flag is accepted.
6. **Strict auth-signal allowlist, canonical single-use `OwnerConfirmation`, unambiguous attribution & fail-closed validation (R4):** Only allowlisted `allowed_authority_signals` (`private_identity`) may authenticate `owner` anywhere, any privileged/export action, or any non-`hosted_public` surface; empty, padded, unknown, and all 7 `non_authority_signals` are denied fail-closed. `private_verifier` consequential actions require a canonical, immutable, scoped, single-use `OwnerConfirmation` created outside `PolicyEvaluator` binding `proof_id`, `operation_kind`, `operation_digest`, `proof_digest`, bounded `expires_at` (`<= 60s`), and `(approval_epoch, revocation_epoch, publication_epoch)`, persisted atomically on allowed mutations only. When a direct `owner + device` attaches an `OwnerConfirmation` (including optionally on `issue_direct_emergency` via `canonical_direct_emergency_operation`, with no expanded emergency authority), proof owner and device MUST match the acting owner and device unambiguously (`OWNER_CONFIRMATION_ATTRIBUTION_MISMATCH` otherwise). Malformed confirmation components (`owner=None`, non-object, invalid device, malformed numerics/epochs) fail closed with audit receipts and zero unhandled exceptions. All four surface trust flags are enforced at runtime.
7. **Policy version compatibility & strict recursive validation (R4):** The evaluator enforces `schema_version: 2.4.x` (`policy_revision: RIALU-000-R4`), recursively validates every declared normative policy section with strict exact-key enforcement mirroring Draft 2020-12 `additionalProperties: false` without raw `KeyError`, and explicitly rejects incompatible `2.0.0`, `2.1.0`, `2.2.0`, `2.3.0`, or malformed policy files with `PolicyCompatibilityError`.

---

## 2. Role-Action Authority Matrix

Legend:
- **ALLOW (P)** — Allowed on `private_control` only.
- **ALLOW (H/P)** — Allowed on `hosted_public` or `private_control` (project-scoped).
- **ALLOW (P+D)** — Allowed on `private_control` with **separate user + enrolled device auth** and fresh auth state.
- **ALLOW (P/E+D)** — Allowed on `private_control` or `worker_direct_emergency` with **separate user + enrolled device auth**.
- **ALLOW (P+G)** — Allowed on `private_control` with a **valid bound single-use/scoped Grant** and fresh auth state.
- **ALLOW (P+G+C)** — Allowed on `private_control` with a **valid bound single-use Grant**, an **authoritative persisted Timire Claim**, explicit worker identity mapping, fresh auth state, and fresh capacity profile.
- **ALLOW (P+D+G)** — Allowed on `private_control` with **separate user + device auth + dedicated single-use Grant** and fresh auth state.
- **ALLOW (Pub+G)** — Allowed on `publisher_isolated` with **owner-approved immutable extract Grant** AND **`publication_frozen == false`** AND fresh auth state.
- **DENY** — Explicitly prohibited (fail closed).

| Role \ Action | `read` | `propose` | `authorise` | `consume` | `execute` | `observe` | `interact` | `stop` | `quarantine` | `revoke` | `resume` | `export` | `publish` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`owner`** | ALLOW (H/P/E) | ALLOW (H/P) | **ALLOW (P+D)** | DENY | DENY | ALLOW (H/P/E) | **ALLOW (P+D+G)** | **ALLOW (P/E+D)** | **ALLOW (P/E+D)** | **ALLOW (P/E+D)** | **ALLOW (P+D+G)** | ALLOW (H/P) | DENY |
| **`research_assistant`** | ALLOW (H/P) | ALLOW (H/P) | DENY | DENY | DENY | ALLOW (H/P) | DENY | DENY | DENY | DENY | DENY | ALLOW (H/P) | DENY |
| **`coding_agent`** | ALLOW (P) | ALLOW (H/P) | DENY | DENY | **ALLOW (P+G+C)** | ALLOW (P) | DENY | DENY | DENY | DENY | DENY | ALLOW (P) | DENY |
| **`hosted_service`** | ALLOW (H) | ALLOW (H) | DENY | DENY | DENY | ALLOW (H) | DENY | DENY | DENY | DENY | DENY | ALLOW (H) | DENY |
| **`private_verifier`** | ALLOW (P) | DENY | ALLOW (P)* | DENY | DENY | ALLOW (P) | DENY | DENY | ALLOW (P)** | ALLOW (P)** | DENY | ALLOW (P) | DENY |
| **`scheduler`** | ALLOW (P) | DENY | DENY | **ALLOW (P+G)** | DENY | ALLOW (P) | DENY | **ALLOW (P+G)** | DENY | DENY | DENY | DENY | DENY |
| **`worker`** | ALLOW (P) | DENY | DENY | DENY | **ALLOW (P+G+C)** | ALLOW (P/E) | DENY | ALLOW (P/E)*** | ALLOW (P/E)*** | DENY | DENY | DENY | DENY |
| **`publication_reviewer`** | ALLOW (Pub/P) | DENY | DENY | DENY | DENY | ALLOW (Pub) | DENY | DENY | DENY | DENY | DENY | **ALLOW (Pub+G)** | **ALLOW (Pub+G)** |

\* `private_verifier.authorise` (`requires_owner_confirmation: true`) mints grants/budgets/interlocks strictly with a canonical, immutable, scoped, single-use `OwnerConfirmation` (created outside `PolicyEvaluator`, binding `proof_id`, `operation_kind`, canonical `operation_digest`, `proof_digest`, bounded `expires_at <= 60s`, and all three epochs); without it, every call is denied (`OWNER_CONFIRMATION_REQUIRED`).
\*\* `private_verifier.quarantine` / `revoke` (`requires_owner_confirmation: true`) requires the same canonical single-use `OwnerConfirmation` (including bounded lifetime `<= 60s` and epochs) on all public paths; internal policy-mandated fail-closed quarantine is strictly scoped to `worker_reconnect` and cannot confer new authority.
\*\*\* `worker.stop` / `quarantine` (`self_only_local_containment: true`) is strictly limited to local self-containment on the worker's own bound `worker_alias` (pre-approved local safety interlock or reconnect self-quarantine). A `worker` can NEVER clear `reconciliation_required`, freeze publication, lock down the fleet, or stop/quarantine peer workers.

### Why `owner.publish` and `owner.execute` Are `DENY` (Separation of Duties)

- `owner` **authorises** an execution or immutable publication extract on `private_control`, minting a bound grant.
- `scheduler` **consumes** the grant atomically; `worker` (or bounded `coding_agent`) **executes** after independent pre-launch verification.
- `publication_reviewer` (in `publisher_isolated`) **publishes** only after independently checking both the owner-approved immutable extract digest and `publication_frozen == false`. This ensures no single compromised surface — and no accidental owner click in an operational UI — can bypass the separate publisher's freeze and extract verification gates.

---

## 3. Required Grant Bindings and Material-Edit Invalidation

Every grant minted for `execute`, `interact`, `resume`, `export` (publisher), `stop` (scheduler), or `publish` MUST bind all 15 core fields specified in `policy-v2.json` (`required_grant_bindings`, enforced at runtime by `_verify_grant`) plus `recovery_scope` for `resume`, `budget_approval_id` for positive spend across any action, `immutable_extract_digest` for `publish` and publisher `export`, and optional `bound_run_id`:

| Field | Purpose | Invalidation Trigger |
| --- | --- | --- |
| `request_id` | Unique single-use grant / request identifier | Replay or competing consumer claim (`GRANT_REPLAY_DENIED` / `EXECUTION_REPLAY_DENIED`). |
| `action` | Exact authorised action (`execute`, `interact`, `resume`, `publish`) | Presenting an `execute` grant for `interact` or `publish` (`GRANT_ACTION_MISMATCH`). |
| `project_id` | Assigned project scope | Any cross-project target or mismatch (`CROSS_PROJECT_ACCESS_DENIED` / `GRANT_PROJECT_MISMATCH`). |
| `subject_id` | Exact job, session, worker, or extract entity ID | Target entity substitution (`GRANT_SUBJECT_MISMATCH`). |
| `brief_revision` | Exact approved brief revision identifier | Brief edited after approval (`GRANT_BINDING_MISMATCH`). |
| `repository` | Exact pinned repository identifier | Repository substitution (`GRANT_BINDING_MISMATCH`). |
| `commit` | Exact pinned Git commit SHA | Any commit change after approval (`GRANT_BINDING_MISMATCH` / `GRANT_BINDING_TAMPERED`). |
| `target` | Exact target worker alias or publisher boundary | Redirecting work to another machine (`GRANT_TARGET_MISMATCH` / `GRANT_BINDING_MISMATCH`). |
| `tool` | Exact allowed adapter/tool and version constraint | Switching adapter or invoking unapproved tool (`GRANT_BINDING_MISMATCH`). |
| `limits` | `runtime_seconds`, `cost_eur`, `gpus`, `cpu_cores`, `memory_gb`, `arbitrary_shell=false` | Exceeding policy ceilings or editing any limit after approval (`RESOURCE_*_EXCEEDED`, `ARBITRARY_SHELL_DENIED`, `GRANT_BINDING_MISMATCH`). |
| `allowed_resources` | Explicit allowlisted worktrees, datasets, or paths | Adding/changing resource paths after approval (`GRANT_BINDING_MISMATCH`). |
| `expires_at` | Bounded UTC expiration timestamp (`<= 900s` for grants and interactive sessions; half-open `[issued_at, expires_at)`) | Clock at or past expiry (`now >= expires_at` -> `GRANT_EXPIRED`), rollback (`CLOCK_ROLLBACK_DETECTED`), or TTL above ceiling (`GRANT_TTL_EXCEEDS_POLICY`). |
| `approval_epoch` | Authoritative monotonic epoch incremented on fleet emergency lockdown | Pre-emergency grant or claim (including `resume`, `export`, `stop`) invalidated by emergency (`GRANT_INVALIDATED` / `APPROVAL_EPOCH_MISMATCH` / `CLAIM_EPOCH_MISMATCH`). |
| `executor_role` | Exact role permitted to consume/execute the grant (`worker` vs `coding_agent` for `execute`; `owner` for `interact`/`resume`; `publication_reviewer` for `publish`/publisher `export`; `scheduler` for `stop`) | Cross-role execution misuse (`GRANT_EXECUTOR_ROLE_MISMATCH`). |
| `publication_epoch` | Authoritative monotonic epoch incremented on publication freeze | Pre-freeze `publish`, publisher `export`, or `publication_unfreeze` grant invalidated by freeze (`GRANT_INVALIDATED` / `PUBLICATION_EPOCH_MISMATCH`). |
| `recovery_scope` *(resume only)* | Distinct recovery scope: `worker_resume`, `fleet_lockdown_release`, or `publication_unfreeze` | Missing/invalid scope (`INVALID_RECOVERY_SCOPE`), cross-scope misuse (`RECOVERY_SCOPE_MISMATCH`), or caller-flag widening (`SCOPE_WIDENING_DENIED`). Enforced on direct `evaluate()` as well as helper methods. |
| `budget_approval_id` *(positive spend on any action)* | Authoritative immutable independently approved `BudgetApproval` with cumulative spend accounting | Missing (`BUDGET_APPROVAL_REQUIRED`), duplicate overwrite (`DUPLICATE_BUDGET_APPROVAL_ID`), wrong scope (`BUDGET_SCOPE_MISMATCH`), cumulative cap exceeded (`RESOURCE_COST_EXCEEDED`), expired, or revoked. |

In the offline reference model, all bound fields are canonicalised into a SHA-256 `binding_digest`, persisted in authoritative `store.issued_grants`, and re-checked field-by-field (including proposal `action` and `target`) against the immutable dispatch at both scheduler claim (`consume`) and worker pre-launch (`execute`).

---

## 4. Revised Offline Defaults & Resource Ceilings (`policy-v2.json` — R1)

| Setting / Ceiling | R1 Default Limit | Interval / Enforcement Semantics | Failure Reason Code(s) |
| --- | --- | --- | --- |
| `max_auth_staleness_seconds` | `60` seconds | Closed interval `[0, 60]`; `> 60s` denied; clock rollback (`< 0`) denied conservatively. | `STALE_AUTHORISATION_STATE`, `CLOCK_ROLLBACK_DETECTED` |
| `revocation_propagation_target_seconds` | `30` seconds | Propagation **target** distinct from hard `60s` authority-age limit; delayed/isolated delivery reported honestly; **no live SLA claim**. | Reported via `delivery_state` (`confirmed_within_target` / `confirmed_delayed` / `unconfirmed_isolated`) |
| `max_grant_ttl_seconds` | `900` seconds (15 min) | TTL `1..900`; validity half-open `[issued_at, expires_at)` — denies AT `now == expires_at`. Does NOT terminate an already-running job. | `GRANT_TTL_EXCEEDS_POLICY`, `GRANT_EXPIRED` |
| `max_interact_ttl_seconds` | `900` seconds (15 min) | Private-only, single-use, half-open `[issued_at, expires_at)`. | `GRANT_TTL_EXCEEDS_POLICY`, `GRANT_EXPIRED`, `GRANT_REPLAY_DENIED` |
| `max_runtime_seconds` | `259200` seconds (72 hours) | Closed upper bound `1..259200` (supports multi-day experiments such as 47h runs). | `RESOURCE_RUNTIME_EXCEEDED`, `INVALID_RESOURCE_VALUE` |
| `default_cost_eur` | `0.0` EUR | EUR 0 by default; any positive amount requires an explicit, independently approved scoped `BudgetApproval`. No real spending. | `BUDGET_APPROVAL_REQUIRED`, `BUDGET_SCOPE_MISMATCH`, `RESOURCE_COST_EXCEEDED` |
| `max_gpus` | `2` per machine | Bounded by `min(2, machine.max_gpus, available_gpus)` using trusted fresh `CapacityProfile` (without double-counting Timire claim reservations). | `RESOURCE_GPU_EXCEEDED`, `CAPACITY_GPU_EXHAUSTED` |
| CPU & memory ceilings | Machine-specific ceiling & available capacity (whichever is lower) | Trusted, consistent, fresh (`<= 60s`) per-machine `CapacityProfile` required for every new allocation. | `CAPACITY_PROFILE_MISSING`, `CAPACITY_PROFILE_UNTRUSTED`, `CAPACITY_PROFILE_INVALID`, `CAPACITY_PROFILE_STALE`, `RESOURCE_CPU_EXCEEDED`, `RESOURCE_MEMORY_EXCEEDED`, `CAPACITY_CPU_EXHAUSTED`, `CAPACITY_MEMORY_EXHAUSTED` |
| `allow_arbitrary_shell` | `false` | Always denied at propose, authorise, consume, and execute. | `ARBITRARY_SHELL_DENIED` |

These revised R1 defaults remain proposed offline contract settings pending owner review (see [adr-000-trust-architecture.md](adr-000-trust-architecture.md)).

---

## 5. Revocation Lag, Emergency Precedence, Durability, and Scoped Recovery (R1)

1. **Revocation propagation target vs hard authority age:**
   - Propagation target: `30s` (`revocation_propagation_target_seconds`, explicitly non-SLA; delayed delivery and isolated workers are reported honestly).
   - Hard maximum authorisation state age: `60s` (`max_auth_staleness_seconds`). If authority state or worker local sync exceeds `60s`, or if clock rollback is detected, all new authorisations, claims, launches, terminal sessions, resumes, exports, and publications **fail closed**.
   - Revoking a lost device (`revoke_device`) increments `revocation_epoch`, blocks the device, and invalidates unconsumed grants and claims approved by that device.
2. **Emergency precedence & outstanding orders across restarts:**
   - Emergency actions (`stop`, `quarantine`, `revoke`) preempt ordinary dispatch and execute directly from any enrolled non-revoked owner device without hosted Rialú or Timire.
   - Disconnected targets remain `unreachable` / `confirmed = false` (`TARGET_UNREACHABLE`) AND receive a durable `OutstandingOrder` persisted across restarts. On reconnection, the worker reconciles all outstanding orders before accepting work — **even when fleet lockdown has since been lifted**.
   - Accidental disconnect alone never terminates a running job; only an explicit owner stop or an applicable pre-approved local safety interlock (synthetic telemetry) can halt a running job during disconnect.
3. **Distinct bound recovery scopes (no caller-flag widening):**
   - `worker_resume`: clears quarantine/lockdown on one named connected worker only; cannot release fleet lockdown or unfreeze publication. Passing `clear_global_lockdown=True` is explicitly denied (`SCOPE_WIDENING_DENIED`).
   - `fleet_lockdown_release`: clears `global_lockdown` only (`target = "fleet"`); cannot clear worker quarantine or unfreeze publication.
   - `publication_unfreeze`: clears `publication_frozen` only (`target = "publisher-isolated"`); cannot authorise publication.
   - Each recovery requires its own fresh, single-use, independently approved grant. Both orders of worker and fleet recovery are supported; pre-emergency approvals and claims remain permanently invalidated, ordinary approvals during lockdown are blocked (`LOCKDOWN_ACTIVE`), proposals remain `held`, and post-recovery execution requires a fresh approval, fresh Timire claim, and worker recheck.
4. **Independent publication freeze & extract check by publisher role (R3):**
   - Both `publication_reviewer.publish` AND `publication_reviewer.export` independently verify `store.publication_frozen == false`, `grant.publication_epoch == store.publication_epoch`, approved destination match (`grant.target == req.target_alias`), and a matching single-use owner-approved `immutable_extract_digest` grant — gated by actual publisher role/action rather than a bypassable literal target alias.
   - Activating publication freeze (`set_publication_freeze(frozen=True)`) increments `publication_epoch` and invalidates all pre-freeze `publish`, publisher `export` (regardless of destination alias), and `publication_unfreeze` grants. Unfreeze alone never authorises publication; post-unfreeze release requires a fresh extract approval.
5. **Unified direct `evaluate(resume)`, authenticated `complete_run()`, and terminal lineage (R4):**
   - Direct `evaluate(action="resume")` enforces the exact same worker connection, unreconciled `OutstandingOrder`, recovery scope, and epoch preconditions as `resume_worker()` / `release_fleet_lockdown()` / `set_publication_freeze(frozen=False)` BEFORE single-use grant consumption so denied mutations never consume authority.
   - Public `complete_run()` requires a valid, non-revoked, allowlisted (`private_identity`), bound `worker_principal` matching the authoritative `executor_role` (`worker` vs `coding_agent`), `worker_alias`, and project scope, exact matching `attempt_id`, connected worker, fresh auth sync, current `revocation_epoch`, non-degraded persistence (`reconciliation_required == False`), active run/allocation state, and non-rollback monotonic timestamps (`now >= executed_at`, `now >= latest_ts`). Replay of an already-terminal run and any denied call emit a safe deny audit receipt without releasing capacity and raise `ValueError`; durable write failure restores all state/allocations and buffers reconciliation evidence truthfully before raising `PersistenceWriteError`.
   - `verify_start_lineage()` verifies terminal timestamps (`>= executed_at`), completion identity/role/source, completion audit receipt linkage, and absence of leaked allocations. Restrictive emergency stops (`issue_direct_emergency`, `worker_reconnect` outstanding orders, `evaluate_safety_interlock`) record `"stopped"` terminal lineage attributed to `"owner"` or bound `"worker"` without expanding authority.

---

## 6. Audit Receipt Specification and Offline Persistence Limits (R4)

Every allow and deny decision emits a structured receipt persisted independently of hosted Rialú:

- **Required PRD fields:** `receipt_id`, `actor_id`, `actor_role`, `target_alias`, `request_id`, `action`, `decision`, `reason_code`, `utc_timestamp`, `disposition`.
- **R4 continuity & linkage fields:** `attempt_id`, `receipt_seq` (persisted monotonic store counter surviving evaluator recreation & file-backed restarts), `_unpersisted_receipt_seq` (monotonic in-process counter preventing same-second collisions on rolled-back persistence failures), `grant_id`, `claim_id`, `run_id`, `approval_epoch`, `public_evidence` (strictly filtered through `public_evidence_allowlist`, including `confirmed_by_owner_id`/`confirmed_by_device_id`, `proof_id`, `operation_kind`, and completion fields `completed_by`/`completed_role`/`final_state`).
- **Secret hygiene & redaction:** Forbidden keys (`secret`, `token`, `password`, `api_key`, `private_key`, `raw_prompt`, `raw_transcript`, `raw_proposal`, `env_dump`, `cookie`) are excluded from receipts and store state; diagnostic redaction views replace them with synthetic sentinel `"[REDACTED]"`.
- **No provisional success receipts:** All approval invariants (TTL, limits, cumulative budget, capacity, lockdown, recovery scope, extract digest, executor role) are validated before emitting a single authoritative receipt matching the final decision.
- **Deduplication, conflict rejection, equal-timestamp & terminal run ordering:** Identical redelivery deduplicates cleanly; conflicting content under an existing `receipt_id` raises `ReceiptConflictError` without overwriting history; `chronological_receipts()` orders deterministically by `(occurrence_ts, receipt_seq, receipt_id)`; older terminal run events never overwrite newer terminal states.
- **Degraded persistence semantics, uncertain-claim safeguards & atomic buffering:** A failed durable write rolls back and blocks authority-increasing and capacity-releasing actions (including grant-gated `scheduler.stop`, `complete_run()`, and `reconcile_uncertain_claim(confirmed_not_started=True)` — which fails closed with `RECONCILIATION_REQUIRED` while degraded persistence remains unreconciled, retaining capacity and proof state). Direct emergency restrictions (`stop`, `quarantine`, `revoke`, safety interlock, `worker_reconnect`) still take local effect, buffer pending audit receipts **atomically inside `store.transaction()` while `_lock` is held** (eliminating races with `reconcile_persistence()`), withhold durable acknowledgement (`durable_ack = false`, `confirmed = false` for both allow and deny outcomes), and require explicit owner+device reconciliation (`reconcile_persistence`) before reopening dispatch or releasing uncertain capacity.
- **Offline persistence limits (simulated vs production):** The reference store uses in-process `threading.RLock` transactions with JSON snapshot/restore (and optional disposable temp-file + `os.replace` writes) plus monotonic in-process unpersisted receipt counters. It proves in-process multi-threaded atomicity and snapshot restart continuity only — NOT asymmetric wire cryptography, distributed consensus, cross-process SQLite WAL locking, distributed UUIDv7 receipt IDs, or OS/power-loss filesystem crash durability (all explicitly deferred to `RIALU-008`, `RIALU-SEC-001`, and `TIMIRE-SEC-001`).
