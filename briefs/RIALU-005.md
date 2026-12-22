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

## Acceptance

- G1. Contract tests cover four adapters plus a fifth without core changes. Label fixture validation separately from installed-client qualification.
- G2. Three runs on one host for one project, another host, a detached process, an external session, PID reuse and a laptop reconnect produce correct identities and counts.
- G3. Dropped, repeated and out-of-order heartbeats, including an explicit empty session list, cannot leave phantom running or completed work. Preserve last known state with freshness.
- G4. Simulate an AGY interruption and Codex continuation, maintaining one brief, one continuing run and distinct sessions. An explicit retry creates a new attempt. A model turn ending never implies scientific success.
