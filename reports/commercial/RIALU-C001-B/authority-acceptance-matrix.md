# RIALU-C001-B — Threat Model and Authority Acceptance Matrix (Single-Organisation Local-First)

**Brief:** [briefs/RIALU-C001-B.md](../../../briefs/RIALU-C001-B.md)
**Gates:** G2 — Threat Model and Authority Acceptance Matrix; G3 — Negative Synthetic Checks
**Date:** 2026-12-24
**Registration Commit:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)
**C001 Baseline Verified:** `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (`origin/commercial/c001`)
**Aligned v2 / Timire References:** `origin/dev/v2.0` @ `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`, `origin/dev/v2.0-rialu-000` @ `3439ae5c9df40600882784b0dfee4cf7d9f72713`, `origin/dev/v2.0-rialu-000-r1-spec` @ `41656eb7551982f2c670ab9eac8bd67f6fd98980`, Timire `main` @ `2cee19fcaa45b3bfb99b5e7002542e90b86163cd`

> **Boundary Notice:** All actors, devices, workloads, credentials, and topologies in this document are **generic synthetic abstractions**. No live credentials, production endpoints, internal hostnames, private topologies, or exploit instructions appear here. Passing the synthetic offline contract harness proves **model-level boundary feasibility only**—never production security clearance.

---

## 1. Scope & Provisional Target Architecture Alignment

Per the owner decision recorded on `2026-12-24` in `docs/commercial/README.md`:
- **Deployment Scope:** Local-first, **single-organisation self-hosted** Rialú governance workspace (one unified browser-first Rialú interface; Faire is **not** commercialised as a separate product; hosted Mnemos and native desktop shell are outside initial beta scope; BYO/local memory is permitted only subject to rights and security review).
- **Non-Duplication Rule:** This model **aligns with and depends on** active Rialú v2 (`P06`/`P06a`/`P07`/`P08`/`P09`, `RIALU-000`, `RIALU-000-R1`, `RIALU-008`) and Timire (`main` @ `2cee19f`) rather than replacing or competing with them.

```mermaid
flowchart LR
  subgraph Untrusted["Zone A: Viewing & Proposal Plane (Untrusted for Execution)"]
    U["Browser UI (WCAG 2.2 AAA, 5 Palettes)"]
    AI["AI Assistants / MCP Clients"]
    VP["Rialu View & Proposal Service (Drafts, Read Models, Proposals)"]
    U --> VP
    AI -->|Scoped OAuth 2.1 + RFC 8707| VP
  end

  subgraph Private["Zone B: Independent Private Authority (Single-Org Local/Private Overlay)"]
    OD["Enrolled Owner Devices (User + Per-Device Ed25519 Key)"]
    PA["Private Approval & Verification Authority (Durable SQLite + Hash-Chained Audit)"]
    TM["Independent Timire Scheduler (Single-Use Atomic Claim + Placement Recheck)"]
    OD -->|Signed Single-Use Bound Grant| PA
    VP -.->|Held Proposal Only (Untrusted Input)| PA
    PA -->|Verified Grant| TM
  end

  subgraph Workers["Zone C: Execution Workers (Least-Privilege Scoped)"]
    W1["Worker-01 (Per-Worker Scoped Cred + Local Recheck)"]
    W2["Worker-02 (Per-Worker Scoped Cred + Local Recheck)"]
    TM -->|Claimed Dispatch| W1
    TM -->|Claimed Dispatch| W2
    OD -.->|Direct Emergency Stop / Quarantine (Bypassing Zone A & Timire)| W1
    OD -.->|Direct Emergency Stop / Quarantine| W2
  end
```

---

## 2. Single-Organisation Threat Model (Generic Actors & Trust Boundaries)

### 2.1 Generic Synthetic Actors
- **`owner`** (`owner-01`): Organisation owner authorised to approve execution grants, enrol/revoke devices, trigger emergency stops/lockdown, and authorise scoped recovery from an enrolled private device.
- **`assistant`** (`assistant-01`): Scoped AI research/coding assistant connecting over MCP; permitted only to read assigned project state and submit `held` proposals.
- **`view_plane`** (`view-plane-01`): Browser-facing or network-exposed viewing/draft service; **strictly untrusted for consequential actions**.
- **`scheduler`** (`scheduler-01` / Timire): Independent queue and placement engine; consumes a verified owner grant at most once via atomic claim.
- **`worker`** (`worker-01`, `worker-02`): Host execution agent holding a per-worker least-privilege scoped credential; rechecks grant validity, Timire claim, binding digest, revocation, and quarantine state immediately before launch.
- **`publisher`** (`publisher-01`): Separate release/export boundary requiring an explicit immutable extract grant and non-frozen publication state.

### 2.2 Threat Scenarios, Controls & Residual Risks

| Threat ID | Threat Scenario | C001 Gap Ref (Opaque) | Required Control (Local-First Single-Org) | Verification Status (`2026-12-24`) |
| --- | --- | --- | --- | --- |
| **TM-01** | **Compromised Viewing / Proposal Service:** Attacker gains full code/DB/token control over `view_plane` and injects forged `approved=True`, `claimed=True`, or arbitrary shell commands. | `SEC-PRIV-01` | Remove all direct shell/action execution from viewing plane; proposals arrive `held`; untrusted approval/claim flags stripped; private approval requires `private_control` surface + signed enrolled-device key. | **Prototype/Model Only** (`test_compromised_view_plane_cannot_authorise_claim_execute_or_stop` + `RIALU-000` unmerged). Fails on current `main`. |
| **TM-02** | **Co-Located Propose + Release Bypass:** Compromised AI assistant or MCP client calls `release_job` on the same credential/surface used to `add` a job. | `SEC-PRIV-02` | Split proposal (`propose`) from independent approval (`authorise`) and Timire atomic claim (`claim`); `assistant` role explicitly denied `authorise`, `claim`, and `execute`. | **Prototype/Model Only** (`test_absent_timire_claim_denied_even_with_valid_grant`). Fails on current Timire `main` (`2cee19f`). |
| **TM-03** | **Grant Replay & Concurrent Double-Dispatch Race:** Stale or duplicated grant/claim message replayed over network, across restart, or raced by two scheduler consumers. | `SEC-PRIV-06` | Unique nonce + atomic SQLite single-use claim & start transition (`claimed=0 -> 1`, `executed=0 -> 1`), persisted across restart and backup/restore. | **Prototype/Model Only** (`test_duplicate_and_replayed_grant_denied_across_restart`, `test_concurrent_claim_race_yields_single_winner` 25/25 barrier rounds). |
| **TM-04** | **Lost / Compromised Owner Device or Unenrolled Key:** Stolen laptop or attacker-generated key attempts to approve execution or lift lockdown. | `SEC-PRIV-05`, `SEC-PRIV-06` | Separate user + per-device Ed25519 enrolment; second enrolled device can immediately revoke lost device; worker/verifier fail closed on revoked or unenrolled keys. | **Prototype/Model Only** (`test_revoked_device_and_revoked_grant_between_claim_and_execute`). Not yet in production code. |
| **TM-05** | **Workload Tampering / Wrong Worker Redirect:** Proposal fields (`brief_rev`, `repo_commit`, `tool_spec`, `resource_limit`) altered after approval, or grant presented to wrong worker. | `SEC-PRIV-01`, `SEC-PRIV-06` | SHA-256 canonical binding digest pinned to all 8 workload/target fields in the signed grant; worker recomputes digest against actual workload spec and verifies `target_worker == self` before launch. | **Prototype/Model Only** (`test_wrong_worker_recipient_and_wrong_workload_mutation_denied`). |
| **TM-06** | **Shared Fleet Credential Compromise / Lateral Movement:** One compromised read-only telemetry viewer or single worker impersonates another worker or accesses admin routes. | `SEC-PRIV-06`, `SEC-PRIV-08` | Replace shared fleet symmetric key with per-worker scoped credentials (`worker:heartbeat` vs `worker:execute`, bound to `worker_id` & `org_id`); enable RFC 8707 resource validation on MCP OAuth; eliminate static bypasses. | **Prototype/Model Only** (`test_least_privilege_worker_scopes_and_cross_org_denied`). `foxxe-mcp` RFC 8707 warning observed live in pytest baseline. |
| **TM-07** | **Stale Authority / Revocation Split-Brain:** Network partition prevents revocation check; attacker attempts to authorise or launch work during stale window. | `SEC-PRIV-05`, `SEC-PRIV-11` | Enforce `max_auth_staleness_s` (300s default); **fail closed** (`STALE_AUTH_STATE`) on `authorise`, `claim`, `execute`, `resume_worker`, `release_lockdown`, `publish`. Preserve already-running jobs on accidental disconnect. | **Prototype/Model Only** (`test_expired_grant_and_stale_auth_state_fail_closed`, `test_host_unavailable_emergency_lockdown_quarantine_and_scoped_recovery`). |
| **TM-08** | **View Plane & Scheduler Outage During Incident:** Hosted UI and Timire are both unavailable when an operator must stop a runaway worker. | `SEC-PRIV-01`, `SEC-PRIV-11` | Direct owner-to-worker signed emergency stop/quarantine path (`worker_direct_emergency`); honest per-worker disposition (`acknowledged` vs `unreachable, confirmed=False`); persistent pending restriction auto-quarantines reconnecting workers; distinct recovery scopes. | **Prototype/Model Only** (`test_host_unavailable_emergency_lockdown_quarantine_and_scoped_recovery`). |
| **TM-09** | **Audit Tampering, Secret Leakage, or Backup Loss:** Secrets logged in audit trail, history altered silently, or local DB lost without verified restore. | `SEC-PRIV-12` | Hash-chained append-only audit receipts (`prev_hash` -> `entry_hash`), explicit sensitive-field redaction allowlist, atomic SQLite backup + verified restore retaining replay denial. | **Prototype/Model Only** (`test_backup_restore_preserves_receipt_chain_and_replay_denial`, secret sentinel check). |
| **TM-10** | **Desktop Shell / Hosted Multi-Tenant Drift:** Premature exposure of legacy desktop shell IPC or cross-org data mixing. | `SEC-PRIV-03`, `SEC-PRIV-04` | **Scope boundary control:** Faire desktop shell excluded from beta; single-org strict `org_id` + `project_id` assertions enforced (`CROSS_ORG_DENIED`, `CROSS_PROJECT_DENIED`) so schema remains multi-tenant-ready for C004 without claiming SaaS isolation today. | **Scope Control + Model Check** (`test_least_privilege_worker_scopes_and_cross_org_denied`). |

---

## 3. Authority Acceptance Matrix (Single-Organisation Local-First)

Legend:
- **ALLOW (V/P)** — Allowed on `view_plane` or `private_control` (org/project-scoped, read/propose only).
- **ALLOW (P+U+D)** — Allowed on `private_control` only with separate verified user identity + enrolled non-revoked device Ed25519 signature + fresh auth state.
- **ALLOW (P/E+U+D)** — Allowed on `private_control` or `worker_direct_emergency` with separate verified user + enrolled non-revoked device signature.
- **ALLOW (P+G)** — Allowed on `private_control` with valid, non-expired, non-revoked, bound single-use Grant + fresh auth state.
- **ALLOW (P+G+C+S)** — Allowed with valid Grant + matching authoritative Timire Claim + pre-launch binding digest recheck + per-worker least-privilege Scope + fresh auth state + non-quarantined worker.
- **DENY** — Default-deny (fail closed) with persisted audit receipt.

| Role \ Action | `read` | `propose` (held) | `authorise` | `claim` (Timire) | `execute` | `interact` | `stop` / `quarantine` | `revoke` | `resume_worker` | `release_lockdown` | `publish` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`owner`** | ALLOW (V/P/E) | ALLOW (V/P) | **ALLOW (P+U+D)** | DENY | DENY | **ALLOW (P+U+D+G)** | **ALLOW (P/E+U+D)** | **ALLOW (P/E+U+D)** | **ALLOW (P+U+D)** | **ALLOW (P+U+D)** | DENY |
| **`assistant` (MCP)** | ALLOW (V/P) | ALLOW (V/P) | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY |
| **`view_plane`** | ALLOW (V) | ALLOW (V) | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY |
| **`scheduler` (Timire)** | ALLOW (P) | DENY | DENY | **ALLOW (P+G)** | DENY | DENY | DENY | DENY | DENY | DENY | DENY |
| **`worker`** | ALLOW (P) | DENY | DENY | DENY | **ALLOW (P+G+C+S)** | DENY | ALLOW (local owned) | DENY | DENY | DENY | DENY |
| **`publisher`** | ALLOW (Pub) | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | **ALLOW (Pub+G+!Frozen)** |
| **`unknown` / cross-org** | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY | DENY |

### Non-Authority Signals (Never Confer Privilege)
Consistent with `RIALU-000` (`3439ae5`) and `RIALU-000-R1` (`41656eb`), none of the following may ever satisfy `authorise`, `claim`, `execute`, `interact`, `stop`, `revoke`, `resume_worker`, `release_lockdown`, or `publish`:
1. `view_plane` bearer token or browser session cookie
2. Caller-supplied boolean flags (`approved=True`, `claimed=True`, `owner_override=True`)
3. AI provider OAuth client identity alone
4. Network location / overlay presence alone (without user + enrolled device signature)
5. Git repository commit / push authorship alone
6. Presence of a row in a queue or proposal table
7. Worker heartbeat / telemetry message

---

## 4. G3 Synthetic Acceptance Test Traceability

All 11 test cases in [tests/commercial/test_c001b_authority_boundaries.py](../../../tests/commercial/test_c001b_authority_boundaries.py) execute offline with disposable SQLite, deterministic `FakeClock`, and standard `cryptography` Ed25519 keys:

| Acceptance Criterion (W2 / W3 / G3) | Synthetic Test Case | Outcome |
| --- | --- | --- |
| Valid held proposal -> private owner+device grant -> Timire claim -> worker recheck -> single start + hash-chained receipts | `test_happy_path_propose_authorise_claim_execute_once` | **PASS (Model)** |
| Compromised viewing/proposal plane cannot authorise, claim, execute, or leak secret sentinels | `test_compromised_view_plane_cannot_authorise_claim_execute_or_stop` | **PASS (Model)** |
| Duplicate / replayed grant denied immediately and after SQLite store restart | `test_duplicate_and_replayed_grant_denied_across_restart` | **PASS (Model)** |
| Concurrent scheduler claim race (25 barrier-synchronised rounds, zero sleeps) -> 1 winner, 1 denial | `test_concurrent_claim_race_yields_single_winner` | **PASS (Model)** |
| Wrong worker recipient & mutated workload fields (`brief_rev`, `repo_commit`, `tool_spec`, `resource_limit`) denied | `test_wrong_worker_recipient_and_wrong_workload_mutation_denied` | **PASS (Model)** |
| Absent Timire claim denied even with valid grant and forged `caller_claims_approved=True` | `test_absent_timire_claim_denied_even_with_valid_grant` | **PASS (Model)** |
| Expired grant and stale authority sync state (`>300s`) fail closed | `test_expired_grant_and_stale_auth_state_fail_closed` | **PASS (Model)** |
| Revoked/lost device, unenrolled device, and mid-flight grant revocation between claim and launch denied | `test_revoked_device_and_revoked_grant_between_claim_and_execute` | **PASS (Model)** |
| View plane + scheduler unavailable: running job preserved on disconnect; direct emergency stop acknowledges reachable / marks unreachable honestly; late reconnect auto-quarantines; distinct scoped recovery invalidates pre-emergency grants | `test_host_unavailable_emergency_lockdown_quarantine_and_scoped_recovery` | **PASS (Model)** |
| Least-privilege worker credential scopes, cross-worker impersonation, cross-org & cross-project denied | `test_least_privilege_worker_scopes_and_cross_org_denied` | **PASS (Model)** |
| SQLite backup + restore preserves hash-chained audit receipts and post-restore replay denial | `test_backup_restore_preserves_receipt_chain_and_replay_denial` | **PASS (Model)** |
