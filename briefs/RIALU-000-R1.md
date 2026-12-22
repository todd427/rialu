# RIALU-000-R1 — Dispatch, audit continuity and emergency recovery
**Status:** ready

Registered 22 December 2026. Execute this revision only. Read [the PRD](../docs/rialu-prd-v2.md), [RIALU-000](RIALU-000.md), [the original report](../reports/v2/RIALU-000/report.md), the architecture and authority documents under `docs/v2/`, and `CLAUDE.md`. The PRD's common execution contract applies. R1 supersedes conflicting offline policy defaults and acceptance examples. Keep the original result intact.

| Reference | Required value |
| --- | --- |
| Programme registration | `a796add59c205a4423d098c7b004fb133d94bafd` |
| RIALU-000 result and parent of R1 registration | `3439ae5c9df40600882784b0dfee4cf7d9f72713` |
| R1 registration branch | `dev/v2.0-rialu-000-r1-spec` |
| Execution branch | `dev/v2.0-rialu-000-r1` |
| Starting revision | Exact R1 registration SHA from the assignment, verified against origin and the parent above |

## Decision

Can an authorised job start at most once, on its assigned worker, after a matching Timire claim, with a durable account of every decision across restart and emergency recovery?

Owner review requested a revision to the offline contract. Carry forward ADR-001 through ADR-006 in principle. Preserve independent private approval, direct emergency controls from enrolled devices, separate publication review and the block on hosted machine authority at cutover. The original PASS_ENGINEERING is historical. Record the review finding of PARTIAL separately. R1 is pending owner review even if all engineering gates pass. Do not start RIALU-001.

## G0 — Pin the baseline and record expected outcomes

Use a fresh isolated worktree on the assigned host. Verify clean state, ancestry, assigned branch, headroom and tool versions. CPU only, modest memory and I/O, no interruption of other jobs. Use isolated dependencies, disposable local storage, fake time, synthetic identities, fictional capacity profiles and deterministic inputs. No secrets, listeners, real jobs, service connections, subprocess launches by the model, package changes to the host, custom cryptography or production changes. Keep real host names, topology, paths and private evidence out of this public repository.

Run the original 37 contract cases and full applicable baseline before edits. Capture the precise test IDs and reasons for any existing failures. Treat the previously reported wrapper collection problem and six date-window failures as comparisons to verify. Do not assume a current exception.

Record a small expectation table before repairing the model. Reproduce the original recovery sequence and count linked claims and starts. Recreate the evaluator and store from a snapshot between two decisions on the same request, advancing fake time beyond freshness. Compare returned and persisted decisions. Identify what the original sequential consumer test actually proves. Preserve safe aggregate before/after evidence and any unexpected baseline result. Do not require a timing-dependent failure on the parent.

## G1 — Require Timire's claim at the worker

1. Preserve the sequence held proposal → independent approval → one Timire claim → worker recheck → one recorded start. Only trusted local simulated authority can issue a grant or record a claim. A hosted proposal, queue row, heartbeat or caller-supplied claim flag cannot substitute for either. Keep the JSON policy and schema authoritative.
2. Persist a claim bound to the approved request, immutable grant contents, action, project, subject, target worker, authenticated claimant, approval epoch and attempt. Check all existing grant bindings, including the proposal action and target, against the actual immutable dispatch. Explicitly map authenticated worker identity to the assigned target. Reject missing or ambiguous identity, missing payload without an authoritative equivalent, mismatches and invalid or expired claims. Recheck device revocation, capacity, connection, lockdown and current authority immediately before recording a start.
3. Commit the one permitted simulated start, claim transition, run event and corresponding audit evidence consistently. Denial records evidence only. No job insertion, worker counter increment or loss of the legitimate claimant's right on an unrelated denied attempt. A retry or restart must never create a second start. Require fresh approval and claim after invalidation. Do not add a direct execution shortcut. Direct emergency restrictions remain independent of Timire.
4. Test valid dispatch, missing claim, wrong binding, changed material fields, unregistered or disconnected worker, revoked approval between stages, expiry, replay after restart and recovery after interruption between claim and start. Include shutdown or quarantine between claim and start. Every start must join to exactly one matching, earlier approval and claim.

## G2 — Preserve every decision

Distinguish the logical request, attempt and receipt identity. Persist generation state or use an established collision-resistant event identifier. A fresh evaluator over reopened state must preserve both an earlier allow and a later denial for the same request. The stored decision must match the final result. Avoid provisional success receipts for failed approvals.

Deduplicate an identical redelivery of the same event. Preserve distinct decisions and out-of-order events. Reject conflicting content under one receipt ID without overwriting history. Prove ordering under equal timestamps. Retain the PRD receipt fields and link grant, claim, attempt, run and decision with safe identifiers. Allowlist public evidence fields. Use synthetic redaction sentinels. Do not store raw proposals, secrets or transcripts in receipts.

Test evaluator recreation, repeated restarts, stale authorisation on retry, concurrent writers, duplicate delivery, conflicting delivery, reordered events and interrupted persistence. A failed durable write must block authority-increasing actions and prevent a simulated start. Emergency restrictions must still take local effect on audit failure. Report degraded persistence explicitly, withhold durable acknowledgement and require reconciliation before reopening dispatch. Document the limits of the chosen offline persistence model.

## G3 — Exercise real contention within the offline model

Keep the sequential replay test. Add synchronised concurrent tests using at least two independent caller threads, a start barrier and bounded timeouts over the same authoritative store. Use standard-library synchronisation or transactional storage. No network or child processes. Prove that the contenders were both ready, capture every result or exception and join every thread. Do not use sleep as evidence of contention or a test-side lock around calls.

- Run at least 100 fresh rounds each of two eligible scheduler consumers for one approval and two concurrent worker deliveries for one valid claim. Require exactly one winner, one recorded transition, explicit loser outcomes and complete receipts in every round. The launch case must show exactly one simulated side effect.
- Run a distinct-request control where both eligible jobs succeed. Repeat replay checks after state reconstruction. Use deterministic coordination to test a restriction committed before launch and the inverse order. Preserve existing jobs on accidental disconnect.
- Report rounds, participants, wins, denials, starts, missing or duplicate events, exceptions and timeouts. Any invariant violation fails this gate. State the actual concurrency boundary tested. Do not claim distributed, multi-host or crash durability from an in-process test.

## G4 — Make emergency recovery explicit

Use two independently enrolled synthetic owner devices, three workers, a lost device, an unavailable hosted service and an unavailable scheduler. Exercise both direct restriction and later recovery.

- Preserve per-target acknowledgement. A disconnected target remains unconfirmed. Keep an outstanding restriction for each missed emergency order across restarts. On reconnection reconcile it before accepting work, including when a fleet restriction has since been lifted. No ordinary disconnect alone should terminate an experiment.
- Give worker resume, fleet lockdown release and publication unfreeze distinct, explicitly bound scopes. Each needs its own fresh, single-use, independently approved recovery decision. A worker resume cannot release the fleet. A fleet release cannot clear worker quarantine. An unfreeze cannot authorise publication. A caller flag cannot widen the approved scope.
- Invalidate affected pre-emergency approvals and claims. Do not let an ordinary approval created during lockdown become executable after recovery. Keep proposals held. Require new post-recovery approval, a new Timire claim and a successful worker recheck. Demonstrate both orders of worker and fleet recovery, late reconnect, repeated stop, lost-device revocation, stale authority, replayed recovery and restart at each critical transition.
- Preserve the independent publisher freeze and immutable extract check. Recheck all privileged action types for their own scope, freshness and replay rules. Keep interactive access private and separately time bounded.
- Model a pre-approved local safety interlock with synthetic telemetry. Demonstrate that only an applicable approved policy or explicit stop can halt a running job on disconnect. Document the future telemetry interface. Do not select real thermal thresholds or operate hardware.

## G5 — Apply revised offline defaults

Update the versioned policy, its schema, examples, matrix, decision notes and tests together. Keep the existing contract entry points usable. Record compatibility and reject incompatible policy data explicitly.

| Setting | R1 value |
| --- | --- |
| Maximum authority age | 60 seconds |
| Revocation propagation target | 30 seconds |
| Maximum approval-to-launch grant lifetime | 900 seconds |
| Maximum interactive authorisation | 900 seconds |
| Maximum authorised job runtime | 259200 seconds (72 hours) |
| External spend | EUR 0 by default. Any positive amount requires explicit scoped budget approval. No real spending. |
| GPU allocation | At most two per machine, bounded by the current approved available capacity |
| CPU and memory | Machine-specific approved ceilings and current available capacity, whichever is lower |
| Arbitrary shell | Denied |

Use trusted synthetic capacity profiles with reserved resources and concurrent allocations. Reject absent, inconsistent or stale capacity for a new allocation. Reject invalid numeric values. Recheck available capacity at claim and launch without double-counting a reservation. Bind any positive simulated budget to an independently approved amount and scope. No implicit spending authority from resource requests.

Use fake-clock tests immediately below, at and above each time boundary. Specify interval semantics, deny at grant expiry and handle clock rollback conservatively. Distinguish the 30-second propagation target from the hard authority-age limit. Simulate delayed delivery and isolation, report unconfirmed revocation honestly and make no live SLA claim. Exercise zero and positive budget cases, capacity exhaustion, invalid profiles and a simulated 47-hour experiment. A short launch window must not terminate an already authorised run. No wall-clock waits for long durations.

## G6 — Verify, report and stop

Allowed changes are confined to `tools/v2_policy/`, `tests/v2/`, relevant `docs/v2/` contracts and design records, `reports/v2/RIALU-000-R1/` and this brief's status. Leave the PRD, previous report, original brief, all other briefs, deployed app, database, agents, configuration and external repositories untouched. Preserve prior test intent. Where an old expectation conflicts with R1, retain the original commit as the baseline, explain the change and provide both the new denial and the corrected positive path. Do not delete coverage to obtain a pass.

Run in the same disposable environment before and after the change, with scheduler and external effects disabled and a disposable database.

```bash
RIALU_TEST=1 python -m pytest tests/v2/ -q
RIALU_TEST=1 python -m pytest tests/ -q
```

If the known collection issue reproduces, also run the following comparison on both revisions. Retain the unfiltered result.

```bash
RIALU_TEST=1 python -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py
```

Validate the JSON policy against the updated schema with a real validator. Verify the evaluator still imports with the standard library alone. Check all eight roles and thirteen actions, every G1–G5 invariant, zero new regressions and zero skipped mandatory cases. Compare failure identities as well as counts. Document pre-existing unrelated failures without changing those tests.

After required checks pass, commit the implementation and this brief's `done` status together. Rerun acceptance at that exact commit in a clean tree. Preserve failures, commit corrections separately and repeat qualification if needed. If incomplete, keep or restore an open status and report exactly what remains. Keep earlier results intact.

Supply `reports/v2/RIALU-000-R1/report.md` and `summary.json` in a separate evidence commit. Include registration and tested SHAs, commands, versions, original-to-revised test mapping, before/after counts, decision and contention evidence, gate results, limitations, rollback and owner decisions. Use PASS, FAIL, BLOCKED or NOT_RUN per gate. PASS_ENGINEERING requires G0–G6, complete mandatory evidence and no new regression. Use PARTIAL for incomplete coverage, BLOCKED for unavailable prerequisites and FAIL for a violated invariant. Owner review remains PENDING. The verdict covers only the offline model.

Review named staged paths and content for public disclosure. Push only the assigned execution branch, verify the remote SHA and clean worktree, and return the final SHA outside the commit. No merge, release, rollout, live integration or follow-on brief. Stop for owner review.
