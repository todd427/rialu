# Rialú v2.0 — Authority Matrix and Permission Policy

**Brief:** RIALU-000 (Gate G2)
**Status:** Proposed — Pending Owner Review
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
5. **Exact field binding:** Every bound grant pins all 12 required fields; **any material edit** invalidates approval immediately.

---

## 2. Role-Action Authority Matrix

Legend:
- **ALLOW (P)** — Allowed on `private_control` only.
- **ALLOW (H/P)** — Allowed on `hosted_public` or `private_control` (project-scoped).
- **ALLOW (P+D)** — Allowed on `private_control` with **separate user + enrolled device auth** and fresh auth state.
- **ALLOW (P/E+D)** — Allowed on `private_control` or `worker_direct_emergency` with **separate user + enrolled device auth**.
- **ALLOW (P+G)** — Allowed on `private_control` with a **valid bound single-use/scoped Grant** and fresh auth state.
- **ALLOW (P+D+G)** — Allowed on `private_control` with **separate user + device auth + dedicated Grant** and fresh auth state.
- **ALLOW (Pub+G)** — Allowed on `publisher_isolated` with **owner-approved immutable extract Grant** AND **`publication_frozen == false`** AND fresh auth state.
- **DENY** — Explicitly prohibited (fail closed).

| Role \ Action | `read` | `propose` | `authorise` | `consume` | `execute` | `observe` | `interact` | `stop` | `quarantine` | `revoke` | `resume` | `export` | `publish` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`owner`** | ALLOW (H/P/E) | ALLOW (H/P) | **ALLOW (P+D)** | DENY | DENY | ALLOW (H/P/E) | **ALLOW (P+D+G)** | **ALLOW (P/E+D)** | **ALLOW (P/E+D)** | **ALLOW (P/E+D)** | **ALLOW (P+D+G)** | ALLOW (H/P) | DENY |
| **`research_assistant`** | ALLOW (H/P) | ALLOW (H/P) | DENY | DENY | DENY | ALLOW (H/P) | DENY | DENY | DENY | DENY | DENY | ALLOW (H/P) | DENY |
| **`coding_agent`** | ALLOW (P) | ALLOW (H/P) | DENY | DENY | **ALLOW (P+G)** | ALLOW (P) | DENY | DENY | DENY | DENY | DENY | ALLOW (P) | DENY |
| **`hosted_service`** | ALLOW (H) | ALLOW (H) | DENY | DENY | DENY | ALLOW (H) | DENY | DENY | DENY | DENY | DENY | ALLOW (H) | DENY |
| **`private_verifier`** | ALLOW (P) | DENY | ALLOW (P)* | DENY | DENY | ALLOW (P) | DENY | DENY | ALLOW (P)** | ALLOW (P)** | DENY | ALLOW (P) | DENY |
| **`scheduler`** | ALLOW (P) | DENY | DENY | **ALLOW (P+G)** | DENY | ALLOW (P) | DENY | **ALLOW (P+G)** | DENY | DENY | DENY | DENY | DENY |
| **`worker`** | ALLOW (P) | DENY | DENY | DENY | **ALLOW (P+G)** | ALLOW (P/E) | DENY | ALLOW (P/E)*** | ALLOW (P/E)*** | DENY | DENY | DENY | DENY |
| **`publication_reviewer`** | ALLOW (Pub/P) | DENY | DENY | DENY | DENY | ALLOW (Pub) | DENY | DENY | DENY | DENY | DENY | **ALLOW (Pub+G)** | **ALLOW (Pub+G)** |

\* `private_verifier.authorise` mints grants strictly in response to verified `owner` + enrolled `device` confirmation on `private_control`; it never self-approves untrusted proposals.
\*\* `private_verifier.quarantine` / `revoke` records and enforces policy-mandated fail-closed containment (e.g., auto-quarantine on reconnect under lockdown) and owner-initiated revocations.
\*\*\* `worker.stop` / `quarantine` applies local enforcement on owned processes in response to verified owner emergency commands, local safety interlocks, or reconnect-under-lockdown policy.

### Why `owner.publish` and `owner.execute` Are `DENY` (Separation of Duties)

- `owner` **authorises** an execution or immutable publication extract on `private_control`, minting a bound grant.
- `scheduler` **consumes** the grant atomically; `worker` (or bounded `coding_agent`) **executes** after independent pre-launch verification.
- `publication_reviewer` (in `publisher_isolated`) **publishes** only after independently checking both the owner-approved immutable extract digest and `publication_frozen == false`. This ensures no single compromised surface — and no accidental owner click in an operational UI — can bypass the separate publisher's freeze and extract verification gates.

---

## 3. Required Grant Bindings and Material-Edit Invalidation

Every grant minted for `execute`, `interact`, `resume`, `export` (publisher), or `publish` MUST bind all 12 fields specified in `policy-v2.json`:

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
| `expires_at` | Bounded UTC expiration timestamp (`<= max_grant_ttl_seconds` / `max_interact_ttl_seconds`) | Clock past expiry (`GRANT_EXPIRED`) or TTL above ceiling (`GRANT_TTL_EXCEEDS_POLICY`). |

In the offline reference model, all bound fields (plus optional `immutable_extract_digest` for publication) are canonicalised into a SHA-256 `binding_digest` and re-checked field-by-field against the execution payload at both scheduler claim (`consume`) and worker pre-launch (`execute`).

---

## 4. Resource Ceilings (`policy-v2.json`)

| Ceiling | Default Limit | Failure Reason Code |
| --- | --- | --- |
| `max_runtime_seconds` | `14400` (4 hours) | `RESOURCE_RUNTIME_EXCEEDED` |
| `max_cost_eur` | `25.0` EUR | `RESOURCE_COST_EXCEEDED` |
| `max_gpus` | `2` | `RESOURCE_GPU_EXCEEDED` |
| `max_cpu_cores` | `32` | `RESOURCE_CPU_EXCEEDED` |
| `max_memory_gb` | `128` GB | `RESOURCE_MEMORY_EXCEEDED` |
| `allow_arbitrary_shell` | `false` | `ARBITRARY_SHELL_DENIED` |

These defaults are proposed policy ceilings pending owner review (see [adr-000-trust-architecture.md](adr-000-trust-architecture.md)).

---

## 5. Revocation Lag, Emergency Precedence, Durability, and Recovery

1. **Revocation lag & fail-closed staleness:**
   - Target revocation propagation SLA: `60s` (`revocation_lag_sla_seconds`).
   - Maximum permitted authorisation state age: `300s` (`max_auth_staleness_seconds`). If a verifier, scheduler, worker, or publisher has not refreshed revocation/authority state within 300s, all new authorisations, claims, launches, terminal sessions, resumes, and publications **fail closed** (`STALE_AUTHORISATION_STATE`).
   - Revoking a lost device (`revoke_device`) immediately increments `revocation_epoch`, blocks the device, and invalidates any previously issued unconsumed grants approved by that device (`GRANT_DEVICE_REVOKED`).
2. **Emergency precedence:**
   - Emergency actions (`stop`, `quarantine`, `revoke`) preempt ordinary dispatch and execution (`preempts_ordinary_dispatch = true`).
   - Emergency actions can be delivered directly from any enrolled non-revoked owner device to reachable workers without hosted Rialú or Timire (`bypass_hosted_service = true`, `bypass_scheduler = true`).
   - Unreachable targets are recorded as `unreachable` / `confirmed = false` (`TARGET_UNREACHABLE`) — never falsely marked stopped.
3. **Durable denial across restart:**
   - Consumed grants, executed grants, revoked principals, revoked devices, worker quarantine flags, global lockdown, and publication freeze are persisted durably before returning acknowledgement. A restart cannot reopen a revoked device, replay a consumed grant, un-quarantine a worker, or lift a publication freeze.
4. **Explicit two-step recovery:**
   - A worker reconnecting during global lockdown enters `quarantined = true` before accepting any new work.
   - Clearing quarantine, global lockdown, or publication freeze requires a separate owner-authorised `resume` grant issued on `private_control` with fresh authorisation state from a non-revoked enrolled device.
5. **Independent publication freeze check:**
   - `publication_reviewer` checks `store.publication_frozen` immediately before `publish`. Even with a valid owner-approved immutable extract grant, `publish` is denied with `PUBLICATION_FROZEN` while the freeze is active.

---

## 6. Audit Receipt Specification

Every allow and deny decision emits a structured receipt persisted independently of hosted Rialú:

- **Required fields:** `receipt_id`, `actor_id`, `actor_role`, `target_alias`, `request_id`, `action`, `decision`, `reason_code`, `utc_timestamp`, `disposition` (plus optional `actor_device_id`, `occurrence_ts`, `ingested_ts`).
- **Secret hygiene:** Receipts and decision metadata MUST NEVER contain secret-bearing keys (`secret`, `token`, `password`, `api_key`, `private_key`, `raw_prompt`, `raw_transcript`, `env_dump`, `cookie`).
- **Idempotency & ordering:** Receipts are deduplicated by `receipt_id`; out-of-order deliveries preserve complete chronological ordering by `occurrence_ts`.
