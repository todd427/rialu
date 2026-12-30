# Rialú v2.0 — Trust Boundaries, Private Controls, and Failure Resilience

**Brief:** RIALU-000 (Gate G1) · Revised by RIALU-000-R1, RIALU-000-R2, RIALU-000-R3 & RIALU-000-R4
**Status:** Proposed — Pending Independent Review & Owner Acceptance
**Companion Documents:** [architecture.md](architecture.md) · [authority-matrix.md](authority-matrix.md) · [contracts/policy-v2.json](contracts/policy-v2.json) (`schema_version: 2.4.0`)

---

## 1. Trust Zones and Boundary Definitions

Rialú v2.0 partitions the system into five explicit trust zones. Every cross-zone transition is authenticated, schema-validated, least-privileged, and fail-closed.

```mermaid
flowchart LR
    Z0["Zone 0: Public Internet & External AI Providers"]
    Z1["Zone 1: Untrusted Hosted Plane (Public Web UI, Hosted API, Public MCP)"]
    Z2["Zone 2: Enrolled Owner Devices (Workstation + Travelling Laptop on Private Overlay)"]
    Z3["Zone 3: Authoritative Private Control Plane (Private Verifier, Timire, Taisce, Audit Store)"]
    Z4["Zone 4: Enrolled Worker Nodes (Bounded Execution & Local Attestation)"]
    Z5["Zone 5: Isolated Publication Boundary (Publication Reviewer & Public Showcase)"]

    Z0 -->|OAuth 2.1 / Scoped Reads & Proposals| Z1
    Z1 -.->|Untrusted Proposals Only - Never Authority| Z3
    Z3 -->|Sanitised Scoped Projections| Z1
    Z2 -->|Separate User + Device Auth| Z3
    Z2 ==>|Direct Authenticated Emergency Path| Z4
    Z3 -->|Single-Use Bound Grants| Z4
    Z4 -->|Attested Receipts & Telemetry| Z3
    Z3 -->|Owner-Approved Immutable Extract + Freeze State| Z5
```

### Zone Rules

- **Zone 0 (Public / External AI Providers):** Completely untrusted. AI provider accounts, prompt outputs, and external webhooks never hold owner, execution, or administrative authority.
- **Zone 1 (Hosted Rialú):** Convenient but **architecturally untrusted for control**. Current v1 hardening (`CanonicalHostMiddleware` two-door origin guard, `cf_access.py` RS256 JWKS verification by `kid`, `FoxxeOAuthProvider` TOTP consent gate) protects availability and confidentiality at the edge, *but* v2 assumes Zone 1 can still be completely compromised (e.g., edge misconfiguration, host compromise, or stolen hosted credentials) without yielding worker execution, administrative control, credential disclosure, or unauthorised publication.
- **Zone 2 (Enrolled Owner Devices):** Two or more independent owner devices (e.g., primary workstation and travelling laptop) enrolled on the private Féith overlay. User identity and device identity are authenticated **separately** so that neither a stolen password/token nor a stolen unlocked network peer alone suffices, and a lost laptop can be revoked immediately from a surviving device.
- **Zone 3 (Private Control Plane):** Authoritative store for owner decisions, permissions, single-use grants, revocation epochs, and append-only audit receipts. Houses `private_verifier`, independently deployable `scheduler` (Timire), and references scoped secrets from Taisce.
- **Zone 4 (Enrolled Workers):** Execute only bounded work backed by valid, unexpired, field-bound grants after local pre-launch re-verification. Accept direct authenticated owner emergency commands from Zone 2 even when Zone 1 and Timire are unreachable.
- **Zone 5 (Isolated Publication Boundary):** Separate publisher/reviewer process that accepts only immutable extracts paired with an owner extract-approval grant and independently checks `publication_frozen == false`.

---

## 2. Private Control Surface and Separate User + Device Authentication

### 2.1 Requirements for Any Enrolled Féith Device (Including a Travelling Laptop)

1. **Multi-device independence:** At least two distinct owner devices (`dev-workstation-01`, `dev-laptop-02`, or additional enrolled devices) hold independent device credentials and independent emergency reachability. Loss or compromise of any one device does not strand the fleet.
2. **Separate User and Device Authentication:**
   - **Device proof:** Unique per-device enrolled identity (e.g., hardware-bound or OS-keystore private key / mutual TLS client certificate / enrolled Féith node key). Never shared across devices.
   - **User proof:** Fresh interactive owner authentication (e.g., hardware security key / FIDO2 / TOTP step-up confirmation on the private control surface) binding the human owner to the exact action preview shown on the trusted surface.
   - Both proofs must bind to the same owner principal (`device.owner_id == principal.principal_id`), and neither the principal nor the device may appear in the revocation set.
3. **Visible Mode Distinction:** Per PRD navigation requirements, the private UI visibly distinguishes **Viewing**, **Controlling**, and **Emergency** states with redundant text, icon, and contrast indicators so an operator never confuses an untrusted hosted view with an authoritative private control session.

### 2.2 Direct Owner-to-Worker Emergency Path

When hosted Rialú and/or the normal scheduler (Timire) are unavailable or suspected compromised:
- An authenticated owner on any non-revoked enrolled Féith device reaches reachable workers directly over the private overlay (`surface = worker_direct_emergency`).
- Each worker independently verifies: (a) owner identity, (b) enrolled device identity, (c) that neither user nor device is revoked in the worker's revocation state, and (d) command scope/type (`stop`, `quarantine`, `revoke` local trust).
- Workers execute emergency stops **only against owned managed processes** (never arbitrary host destruction) and persist quarantine/lockdown state durably to local disk so restarts cannot clear containment.
- Each target reports an honest per-worker disposition: `acknowledged` (confirmed), `denied`, `expired`, or `unreachable` (explicitly `confirmed = false`). **Sending a command never counts as success.**

---

## 3. Dependency on Live Trust Sources vs Offline Continuity

Not all operations have the same failure-mode tolerance. The table below specifies which functions require a live trust source and which degrade safely:

| Function | Live Trust Source Required? | Behaviour When Trust Source Is Stale or Unreachable |
| --- | --- | --- |
| **Approve new execution grant (`authorise`)** | **Yes** (`max_auth_staleness_seconds = 60`, closed `[0, 60]`) | **Fail closed** (`STALE_AUTHORISATION_STATE` / `CLOCK_ROLLBACK_DETECTED`). Blocked during lockdown (`LOCKDOWN_ACTIVE`) or target quarantine. |
| **Claim / dispatch queued job (`consume`)** | **Yes** (`<= 60s` auth & capacity freshness) | **Fail closed**. Persists authoritative `ClaimRecord` with resource reservation; competing consumers denied atomically. |
| **Launch new job on worker (`execute`)** | **Yes** (`<= 60s` local revocation sync with `last_auth_sync_ts > 0.0`, matching `revocation_epoch`, fresh capacity + authoritative Timire claim + matching `executor_role`) | **Fail closed**. Worker refuses launch with zero execution side effects; no direct execution shortcut without a matching Timire claim; `run_id` collisions rejected. |
| **Open private terminal (`interact`)** | **Yes** (separate fresh single-use grant `<= 900s`, `trusted_for_terminal = true`) | **Fail closed**. No unverified or hosted interactive shells. |
| **Resume from quarantine / lockdown / freeze (`resume`)** | **Yes** (fresh trust state + distinct scoped single-use grant matching current `approval_epoch` / `publication_epoch`: `worker_resume`, `fleet_lockdown_release`, or `publication_unfreeze`) | **Fail closed**. Restrictive states and outstanding orders survive restarts until reconciled and explicitly lifted per scope; new emergencies/freezes invalidate pre-existing recovery grants (no caller-flag widening). |
| **Publish / package immutable extract (`publish`, publisher `export`)** | **Yes** (fresh freeze status + single-use verified extract grant matching current `publication_epoch`) | **Fail closed**. Freeze invalidates pre-freeze publish/export grants; unfreeze alone never authorises publication. |
| **Continue already-running jobs during accidental disconnect** | **No** | **Preserve running jobs** unless an explicit owner emergency stop or an applicable pre-approved local safety interlock policy terminates them (unknown/stale telemetry never halts a job). |
| **Direct emergency `stop` / `quarantine` / `revoke` against reachable workers** | **Local independent verification** (must not wait on hosted UI or scheduler) | **Permitted** from any non-revoked enrolled owner device; unreachable workers receive a durable `OutstandingOrder` reconciled on reconnect even after fleet lockdown release. On audit write failure, local containment still takes effect while withholding durable ack until explicit reconciliation. |
| **Read-only local inspection / cached status (`read`, `observe`)** | **No** (read-only) | Permitted with explicit staleness banner, last-seen UTC timestamp, and `unknown` markers (never zeroed). |

---

## 4. Failure-Mode and Degraded-Operation Matrix

The table below defines required behaviour across single and compound infrastructure failures, explicitly distinguishing **already-established channels** from **new connections requiring reauthentication**:

| Failure Scenario | What Fails | What Still Works | Required Policy Behaviour & Limitations |
| --- | --- | --- | --- |
| **1. Hosted Rialú unavailable (outage or DNS un-proxied)** | Hosted web SPA, public MCP proxy, hosted drafts. | Private Control Plane, Timire queue, direct owner-to-worker controls, worker execution, audit receipts. | Decisions and receipts persist privately; hosted view reconciles when restored. No operational authority is lost. |
| **2. Hosted Rialú fully compromised** | Confidentiality of hosted-permitted projections only. | Private Control Plane, worker execution boundaries, Taisce secrets, separate publisher. | Hosted compromise yields **zero** approvals, dispatches, executions, terminals, revocations, or publications. Owner can activate lockdown/freeze directly from private console. |
| **3. Normal scheduler (Timire host) down** | Automated queue claims, new scheduled dispatches, dependency orchestration. | Already-running jobs on workers; direct owner-to-worker `observe`, `stop`, `quarantine`, `revoke`; private decision recording. | New proposals remain `held`. Ambiguous in-flight dispatches reconcile before retry on scheduler recovery; no automatic replay. |
| **4. Public DNS unavailable** | Public domain resolution for hosted UI and external webhooks. | Private overlay name/peer addressing (Féith), local worker execution, direct owner-to-worker emergency controls. | Private control endpoints and workers do not depend on public DNS to authenticate or enforce containment. |
| **5. Overlay coordinator unavailable** | **New** peer discovery, **new** key exchanges, and **new** reauthentication for previously unconnected peers. | **Already-established** peer tunnels/channels continue while session keys remain valid; local worker safety interlocks and durable local quarantine persist. | Distinguish established channels from new connections honestly: if a travelling laptop has no established peer path to a worker when the coordinator is down, that worker is reported `unreachable` until connectivity returns. No new work starts once auth freshness expires. |
| **6. Credential service (Taisce) unavailable** | Issuance/refresh of new scoped runtime secrets for new jobs requiring external credentials. | Already-running jobs using in-memory scoped credentials; direct owner emergency `stop`/`quarantine`/`revoke` (which use device/owner keys, not Taisce runtime secrets); read-only inspection. | New jobs requiring Taisce secrets fail closed before launch; emergency containment does **not** depend on Taisce availability. |
| **7. Compound outage: Hosted UI + Scheduler + Public DNS simultaneously down (owner on travelling laptop)** | Hosted SPA, public MCP, automated scheduling, public DNS lookups. | Direct authenticated owner-to-worker `observe`, `stop`, `quarantine`, and `revoke` over private Féith overlay to all reachable workers; durable local receipts. | Reachable workers acknowledge individually and persist lockdown/quarantine; disconnected workers are marked `unconfirmed / unreachable`, preserve running jobs until explicit stop or reconnect, and auto-quarantine on late reconnect before accepting any new work. |
| **8. Lost or stolen travelling laptop** | Trust in the lost device (`dev-laptop-02`). | Secondary enrolled device (`dev-workstation-01`) immediately issues `revoke` for `dev-laptop-02`. | Revocation increments `revocation_epoch`, persists durably across restarts, blocks the lost device immediately, and invalidates unconsumed grants and claims minted by the lost device. Propagation is tracked against the 30s target (non-SLA); isolated workers are reported unconfirmed and fail closed past 60s. |
| **9. Degraded / interrupted durable audit persistence (R4)** | Durable commit of new authority-increasing actions (including grant-gated `scheduler.stop`), capacity-releasing `complete_run()` and `reconcile_uncertain_claim(confirmed_not_started=True)`, and durable acknowledgement of emergency / revocation-propagation receipts. | Direct emergency restrictions (`stop`, `quarantine`, `revoke`, `propagate_revocation`, safety interlock, `worker_reconnect`) still enforce local containment immediately; pending audit receipts buffer **atomically inside the store transaction lock**. | Authority-increasing and capacity-releasing actions roll back cleanly (including `OwnerConfirmation` consumption and `active_allocations`) and fail closed (`PERSISTENCE_WRITE_FAILED` -> `RECONCILIATION_REQUIRED`). `reconcile_uncertain_claim(confirmed_not_started=True)` and `complete_run()` fail closed with `RECONCILIATION_REQUIRED` until explicit owner+device reconciliation (`reconcile_persistence`) succeeds once storage recovers. Emergency and `propagate_revocation()` actions evaluate commit outcome strictly after transaction exit and withhold durable ack (`confirmed = false, durable_ack = false` for both allow and deny outcomes). |

---

## 5. Security Boundary Lessons Incorporated from v1

Documented repository history (see `docs/incident-2026-08-21-access-bypass.md` and `tests/test_origin_guard.py`) established core invariants that v2 elevates into structural guarantees rather than edge-only controls:

1. **Never treat an upstream proxy as an unverified security assumption.** Origin verification must stand on cryptographic proof, and v2 goes further by removing shell and execution authority from the hosted origin altogether.
2. **Never gate authority on caller-controlled headers or network membership alone.** Neither `Host`, `Cf-*` headers, Cloudflare edge membership, nor private overlay membership alone grants owner authority.
3. **No unrestricted shell through hosted Rialú.** Interactive terminal sessions (`interact`) are private-only, separately authorised with a short-lived grant (`max_interact_ttl_seconds = 900`), and fully attributable to user + device + target + UTC receipt.
4. **Revocation and containment survive restarts.** Any restrictive state (revoked device/principal, consumed grant, worker quarantine, global lockdown, publication freeze) is written durably before acknowledging and reloaded before accepting work after restart.

---

## 6. Unverified Assumptions Requiring Live Qualification (Outside RIALU-000 / R1 / R2 / R3 / R4)

The following items are **explicitly not proved** by this offline specification and require separate owner-approved live qualification in RIALU-008 / RIALU-SEC-001 / TIMIRE-SEC-001 / RIALU-010:

- Actual Féith overlay peer-mesh persistence during a live coordinator outage from an off-LAN travelling network.
- Hardware-backed key storage, real asymmetric signatures (Ed25519 / JWS / mTLS / WebAuthn), and interactive step-up verification UX on each enrolled owner device OS.
- Actual live revocation-epoch propagation latency across intermittently connected workers against the 30-second propagation target (R4 makes **no live SLA claim**).
- Distributed multi-host locking, cross-process SQLite WAL coordination (`TIMIRE-SEC-001`), globally unique distributed UUIDv7 receipt IDs (`RIALU-008`), and OS/power-loss crash durability beyond the in-process `threading.RLock` + JSON snapshot boundary tested offline.
- Selection and live calibration of real per-machine hardware thermal or power interlock thresholds (R4 uses dimensionless synthetic telemetry only).
- Live Taisce secret-scoping token lifetimes and behaviour under Taisce downtime.
- Production cutover and disablement verification of all inherited hosted machine-authority routes listed in [architecture.md §6.1](architecture.md#61-hosted-routes-granting-machine-authority-v2-release-blockers).
