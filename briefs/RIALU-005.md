# RIALU-005 — Machines, coding agents and concurrent runs
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 001.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Answer what is running, where, under which agent, against which revision, and how recently that was observed. Retain the identity of the work when the agent changes.

## Work

- Introduce an adapter registry for Google Antigravity (AGY), OpenAI Codex, Claude Code and MiniMax MCode. Each declares versioned discovery, observation, attach, input, launch, resume, stop, result and handover capabilities. Unknown versions degrade to labelled observation or unsupported. Provide an example fifth adapter using the same public interface. Do not prescribe identical vendor behaviour.
- Use version-matched structured events or supported hooks when available. Model managed sessions and manually started view-only processes. Keep process existence, terminal activity, waiting for input, worker progress and completion evidence distinct. Never ingest raw terminal output or prompts by default.
- Identify each attempt by run ID and each attachment by independent session ID. Link machine identity, verified repository, revision, branch, worktree, host boot and process generation. Record uncertainty when attribution is ambiguous. Use unique terminal names. Never infer ownership from a slug or working directory alone.
- Discover enrolled machines dynamically. Report per-device GPU and VRAM, CPU, RAM, thermal state, reservations, source, timestamp and unknown versus idle. Associate resource use only with evidence. Read Teas-compatible fixtures. Render progress with numerator, denominator and unit when measurable. Mark estimates explicitly.
- Provide safe handover with checkpoints, outstanding gates, permitted changes and preserved evidence. Control requests remain inert proposals until the private integration is accepted.

## P04a — Potentially abandoned workloads

- Check every enrolled machine, including work launched outside Rialú. Use bounded, read-only local observations of host processes and Docker and Podman containers. Report coverage and last successful observation separately for each source. Mark stale, denied, unavailable or incomplete coverage as unknown. Do not grant the hosted service access to runtime sockets.
- Identify a process by machine, boot, PID and start time. Identify a container instance by machine, runtime, full container ID and start time. Group its process tree into one finding using observed membership. Preserve distinct host workloads. Link a project, run, session or launcher only with supporting evidence.
- Require repeated fresh observations across a configurable grace period and at least two independent signals. Examples include a one-shot task exceeding its expected duration while consuming sustained CPU, or a child surviving a confirmed launcher exit while its expected checkpoints have stopped. Use interval measurements. Distinguish verified stalled progress from unavailable progress data. Age, resource use, detachment, unknown ownership or missing telemetry alone never qualifies. Respect declared services, intentional detachment, expected waits and continuing progress.
- Report the machine alias, workload type and safe label, opaque instance reference, attribution with confidence, age, first and last observations, last verified progress, recent CPU and memory use, GPU use where available, and the evidence and thresholds behind the flag. Mark unknowns explicitly. Redact locally before transmission. Exclude raw arguments, environments, paths and logs. Provide the same report through a scoped read-only MCP query. Apply project and machine permissions before returning details or counts.
- Keep one open finding per workload instance. Update evidence without repeated alerts. Record acknowledgement and time-limited exceptions for expected work with an actor, reason and expiry. Reassess on expiry. Preserve findings as unconfirmed during outages. Resolve on verified exit or recovery and retain the history. Never stop, restart, delete, throttle or change run status on the strength of a finding.

## Acceptance

- G1. Contract tests cover four adapters plus a fifth without core changes. Label fixture validation separately from installed-client qualification.
- G2. Three runs on one host for one project, another host, a detached process, an external session, PID reuse and a laptop reconnect produce correct identities and counts.
- G3. Dropped, repeated and out-of-order heartbeats, including an explicit empty session list, cannot leave phantom running or completed work. Preserve last known state with freshness.
- G4. Simulate an AGY interruption and Codex continuation, maintaining one brief, one continuing run and distinct sessions. An explicit retry creates a new attempt. A model turn ending never implies scientific success.
- G5. With synthetic time and two hosts, exercise a one-shot browser container still busy beyond its deadline and a standalone worker with a confirmed departed launcher and missed expected checkpoints. Require zero findings before the grace period and exactly two afterwards. Exercise both runtimes, nested children, replay, PID reuse and container restart.
- G6. Keep a progressing multi-day experiment, a registered service and an intentional wait clear. Test denied access, offline and reconnect, scoped redaction, exception expiry and verified recovery. Verify no duplicate notifications, silent resolution on data loss, leaked canary secrets or control calls.
- G7. For P06a, provide versioned, time-stamped worker observations with boot identity, usable and free CPU cores by class, RAM, scratch, per-device GPU capability and free VRAM, CPU package and per-GPU temperature samples, relevant limits and throttle deltas. Account for manual workloads and distinguish observed use from outstanding reservations. Show source, age, coverage and uncertainty. Test missing sensors, stale measurements, counter resets and an idle reserved device. No inferred release from P04a.
