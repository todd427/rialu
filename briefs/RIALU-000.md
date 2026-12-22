# RIALU-000 — Architecture, security and trust boundaries
**Status:** ready

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — None.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute this brief first.

## Question

How can a single workspace remain useful when its hosted copy is unavailable or untrusted? Deliver a reviewable architecture and an executable offline model of the policy before changing any live behaviour. This is the first authorised unit. Start from the exact published registration on `dev/v2.0` in a fresh worktree on branch `dev/v2.0-rialu-000`. No privileged rollout.

## Deliverables and gates

### G0 — Record the starting point

Confirm the assigned host, worktree isolation, CPU and memory headroom, baseline commit and clean state. Use an isolated test environment. Read the PRD, `CLAUDE.md`, the existing product documents, `main.py`, `auth.py`, `cf_access.py`, `db.py`, `mcp_server.py`, relevant routers, hubs, agent and tests for intended interfaces. Run the existing offline regression baseline. Record unavailable checks honestly. No production testing or access to secrets.

### G1 — Design and responsibilities

Write `docs/v2/architecture.md` and `docs/v2/trust-boundaries.md`. Include component and sequence diagrams for an idea becoming a held job, independent approval, worker execution, evidence return, owner review and emergency stop. Map record owners, identities, freshness limits, conflict rules, revocation, audit retention, recovery and rollback. Distinguish current documented capabilities, proposed design and unverified assumptions. Define a staged path for Faire parity and legacy compatibility. Keep sensitive deployment details out of Git.

Specify a private control surface available from any enrolled Féith device, including a laptop away from home. Authenticate user and device separately. Cover loss of hosted UI, normal scheduler, DNS, coordinator, credential service and their combinations. Describe how authorised owners reach reachable agents directly with independent verification. Show which functions require a live trust source. Preserve existing jobs on accidental disconnect unless an approved safety policy says otherwise. Deny new work when authority is uncertain. Show offline nodes as unconfirmed.

### G2 — Model permissions

Write `docs/v2/authority-matrix.md` and a machine-readable policy under `docs/v2/contracts/`. Model owner, research assistant, coding agent, hosted service, private verifier, scheduler, worker and publication reviewer. Distinguish read, propose, authorise, consume, execute, observe, interact, stop, quarantine, revoke, resume, export and publish. Deny unspecified actions and cross-project access. Approval must be displayed and confirmed on an independently trusted surface. Bind action, subject, brief revision, repository and commit, target, tool, limits, allowed resources, expiry and unique request identity. Any material edit invalidates approval.

Neither a hosted credential, provider account, network membership, repository write, queue entry nor a machine heartbeat may confer owner authority. Keep terminal interaction private, separately authorised, time bounded and attributable. No unrestricted shell through hosted Rialú. Define revocation lag, emergency precedence, durable denial after restart and explicit recovery. A publication freeze must be checked by the separate publisher.

### G3 — Demonstrate the contract offline

Implement a dependency-light reference evaluator in `tools/v2_policy/` and tests in `tests/v2/test_policy_contract.py`. Use inert synthetic identities, fake time, simulated durable state, no listeners, subprocess launches, real credentials or custom cryptography. Separate trusted approval input from untrusted proposal fields. This is an executable specification only. Keep all production code unchanged.

- Show one allowed scoped read, one allowed held proposal, one valid independently approved dispatch and one replay denied. Competing consumers must not both win.
- Deny missing or unknown principals, expired grants, wrong project, changed fields, spoofed owner claims in hosted data, revoked or lost device, stale authorisation state, excessive resource requests and unapproved publication. Exercise every matrix role.
- Simulate hosted compromise with full hosted data and request control but no private credentials. Show that it cannot authorise execution or administrative changes. Exercise ordinary and emergency operations separately.
- Simulate two independent owner devices, absent hosted service, unavailable scheduler, one disconnected worker and a late reconnect. Require per-worker acknowledgements, explicit uncertainty, quarantine before new work and a separate authorised resume. Ensure a denied command has no execution side effect.
- Check receipts for actor, target alias, request, decision reason, UTC and disposition without secret-bearing inputs. Include tests for duplicate and out-of-order receipts.

### G4 — Review

Write a traceability table linking P01–P12 to components, future briefs, tests and unresolved assumptions. Run the new tests and applicable full suite. Record baseline versus final results and clearly label simulation limits. Provide the architecture decision record, minimal recovery exercise, rollback, verdict per gate and specific issues needing owner judgement.

Allowed changes are the three design documents, contract directory, traceability and decision documents under `docs/v2/`, the offline model, its tests, safe report and this brief's status. Keep the existing app, deployed configuration, PRD and other briefs untouched. Push and verify the execution branch. Stop before RIALU-001. A model pass proves only the simulated contract.
