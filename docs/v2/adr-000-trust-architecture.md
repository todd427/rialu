# Rialú v2.0 — Architecture Decision Record (ADR-000)

**Brief:** RIALU-000 (Gate G4)
**Status:** Proposed — Pending Owner Review
**Date:** 2026-12-22
**Policy Contract:** [docs/v2/contracts/policy-v2.json](contracts/policy-v2.json)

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
- **Decision:** Every execution approval mints a short-lived, single-use `Grant` bound to all 12 fields (`request_id`, `action`, `project_id`, `subject_id`, `brief_revision`, `repository`, `commit`, `target`, `tool`, `limits`, `allowed_resources`, `expires_at`). Any material edit invalidates approval. Verification occurs in two phases: atomic consumption at Timire (`consume`) and independent pre-launch re-verification at the target worker (`execute`). Arbitrary shell parameters from proposals are prohibited (`allow_arbitrary_shell = false`).
- **Alternatives Considered:**
  1. *Reusable project-wide execution tokens:* Rejected — enables replay, competing-consumer double dispatch, and silent cost/scope escalation.
  2. *Scheduler-only verification:* Rejected — fails if scheduler state is tampered with or out of sync with worker revocation/quarantine state.
- **Consequences:** Retries require explicit new run attempts and fresh owner grants. Proposals always arrive `held`.
- **Owner Judgement Needed:** Review and approve or adjust the proposed default policy ceilings in `docs/v2/contracts/policy-v2.json`:
  - `max_auth_staleness_seconds`: `300` (5 min)
  - `revocation_lag_sla_seconds`: `60` (1 min)
  - `max_grant_ttl_seconds`: `1800` (30 min)
  - `max_interact_ttl_seconds`: `900` (15 min)
  - `max_runtime_seconds`: `14400` (4 hr), `max_cost_eur`: `25.0`, `max_gpus`: `2`, `max_cpu_cores`: `32`, `max_memory_gb`: `128`.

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
  1. **Accidental disconnect preserves already-running jobs** unless an approved local safety interlock or explicit emergency stop terminates them.
  2. **Uncertain or stale authority (`> 300s`) denies all new work** (fail closed).
  3. **Restrictive states (revocations, quarantine, lockdown, publication freeze, consumed grants) persist durably across restarts.**
  4. **Any worker reconnecting during lockdown enters `quarantined` state before accepting new work** and requires a separate, explicitly authorised `resume` grant from a non-revoked owner device with fresh auth state.
- **Alternatives Considered:**
  1. *Kill running jobs on heartbeat/connection loss:* Rejected — breaks long-running experiments on transient network blips and violates RIALU-000 G1.
  2. *Auto-resume workers on reconnect:* Rejected — allows a partitioned worker to miss an emergency stop/lockdown and silently execute new jobs upon reconnecting.
- **Consequences:** Operators must perform an explicit `resume` step after lockdown/quarantine before a reconnected worker accepts new work.
- **Owner Judgement Needed:** Confirm whether any specific local safety interlocks (e.g., thermal dwell threshold or spend-rate ceiling) should be pre-authorised to stop running jobs autonomously during disconnect, and what thresholds apply.

---

## ADR-006: Decoupled Publication Boundary with Immutable Extracts and Independent Freeze Check

- **Status:** Proposed — Pending Owner Review
- **Context:** PRD P12 requires that private research, operational records, and unreviewed artifacts never enter a public showcase automatically.
- **Decision:** Separate `owner` extract approval (`authorise` with `immutable_extract_digest`) from `publication_reviewer` execution (`publish` on `publisher_isolated`). The separate publisher MUST independently verify both the immutable extract digest and `publication_frozen == false` before publishing. `owner.publish` is denied directly to enforce two-step separation of duties; no automatic feed to AIHI is permitted.
- **Alternatives Considered:**
  1. *Allow hosted Rialú or owner dashboard button to push directly to public showcase:* Rejected — a compromised hosted UI or accidental click could leak private material and bypass freeze checks.
- **Consequences:** Public release always requires an immutable artifact hash, explicit owner extract approval, an unfrozen publication state, and execution by the isolated publisher boundary.
- **Owner Judgement Needed:** Confirm the target artifact packaging format (e.g., signed Markdown/JSON bundle + SHA-256 manifest) for the future separate publisher integration in RIALU-007/008.
