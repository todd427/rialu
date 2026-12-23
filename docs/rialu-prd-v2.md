# Rialú 2.0 — From a question to a decision
**Status:** ready

Registered 22 December 2026 on `dev/v2.0`. Base `8ca353fc3fbabf50e3c4757283767caea7bfabb8`. This is a development specification. The current service remains in operation. Start with [RIALU-000](../briefs/RIALU-000.md).

## Purpose

Give the owner one place to answer four questions. What is worth investigating? What is running where? What finished and needs me? What did we learn and why did we stop or continue?

Rialú absorbs the useful operator features of Faire. Keep a single product, shared interaction model and versioned contracts across browser, private console and MCP. A thin optional desktop shell may supply native notifications and windows. Keep Timire independently deployable, with its own authority to enforce execution policy. The public research showcase remains separate.

## A morning in Rialú

The overview opens with changes since the owner's last acknowledged review, grouped by decisions needed, blocked work, completed work and running jobs. A glance never consumes the review marker. Show last contact, observed time and confidence. Select a machine to inspect resource use, a run to see its brief revision and evidence, or a decision to accept a negative result and create a successor. Return to the same selection and filters. A completed experiment can belong to a continuing project.

Choose **New** from any main view. Capture a thought with one sentence, open an investigation directly, create a project, or import an existing repository. Ideas require neither code nor hardware. Recall prior work from authorised Mnemos, Git and portfolio records. Develop the idea with one or more AI assistants, compare evidence and disagreements, then create, extend, defer or close with a reason. Keep the intellectual history of abandoned work searchable.

### Product requirements

| ID | Owner capability | Acceptance evidence |
| --- | --- | --- |
| P01 | Global overview, projects, constellations, history and archive | Two simultaneous runs of one brief remain distinct and filters reconcile to stable totals. |
| P02 | Ideas, investigation notebooks and cross-provider handovers | A second assistant can resume from a scoped handover and disagree without overwriting earlier work. |
| P03 | New project, import or extend | A retry after partial provisioning leaves one linked project and one intended repository. No run starts implicitly. |
| P04 | Operations, agents and machines | Concurrent worktrees, multiple hosts per project, manually opened sessions, detached jobs and stale telemetry are represented accurately. |
| P04a | Detect and report potentially abandoned containers and host processes across the fleet | One explainable finding per affected workload across Overview, Operations, Machines and scoped MCP. Distinguish abandoned-work candidates from legitimate long runs and gaps in coverage. No automatic intervention. |
| P05 | Decisions and evidence | A negative result can be accepted without becoming a pass. A missing report never becomes success. |
| P06 | Timire queue and resource planning | Proposals arrive held. One valid independent approval permits at most one matching dispatch. |
| P06a | Intelligent workload placement across the fleet | For each proposed job, explain Timire's recommended machine and devices or why the job must wait. Enforce available resources, thermal headroom and research commitments together. A recommendation leaves the job held. |
| P07 | Independent private controls | An authenticated owner on any enrolled Féith device, including a travelling laptop, can reach eligible workers without hosted Rialú or the normal scheduler host. |
| P08 | Security and privacy | A simulated fully compromised hosted service alone cannot start, change, stop or publish work or obtain privileged credentials. |
| P09 | Accessible UI | Dark, Light, Paper, Contrast and System across whole workflows. WCAG 2.2 AAA assessment includes manual evaluation. |
| P10 | Infrastructure and recovery | Import safe summaries of census and recovery evidence. Show cost, exposure class, dependencies, last copy, last proved restore, unknowns and impact of lost services. |
| P11 | Migration and compatibility | Repeatable dry run, reconciliation totals, rollback rehearsal and feature parity decision for every retained v1/Faire capability. |
| P12 | Owner control of public release | Only an explicitly approved immutable extract can enter a separate publication process. No automatic AIHI feed. |

## Contracts and ownership

- The private record of owner decisions and permissions is authoritative. Hosted Rialú provides scoped views, draft edits and proposals. Treat its contents as untrusted when the private service imports them. Reconcile by stable IDs and versions, surface conflicts and retain the original evidence. No last-writer-wins for decisions or permissions.
- Use the existing FastAPI, SQLite, browser, machine-agent and MCP foundations where appropriate. Keep database access through the repository helpers and use versioned additive migrations. Introduce a private service boundary for consequential actions. Avoid a second competing operator UI. Existing production routes stay undisturbed during development. An inherited hosted route that grants machine authority blocks v2 release until separately migrated or disabled.
- Git holds versioned specifications, code and safe evidence. Mnemos supports recall and approved summaries. Taisce supplies scoped secrets to authorised services only. Teas supplies telemetry. Timire owns queue claims and dispatch. Workers attest to their own local observations. Rialú links these records and preserves their source and uncertainty. Hosting placement remains a separate infrastructure decision.
- Distinguish programme, project, workstream, brief revision, job proposal, run attempt, session, machine, artifact, observation and decision. An agent switch creates another session. A deliberate retry creates a new run. One job can have several attempts with new approval. No identity derives solely from a project slug, current directory, PID or terminal name.
- Use opaque identifiers, source event ID, producer, entity revision, UTC occurrence and ingestion times, actor, correlation, causation and schema version. Deduplicate replayed events. Handle delayed events, clock skew and network partitions. A late start cannot reopen a finished run. Provide localised display with timezone and source timestamp. Keep unknown data distinct from zero.
- Track project lifecycle, brief scan status, job state, observed liveness, execution state, scientific verdict, owner disposition and publication approval independently. Keep the existing five brief status strings. Explicitly record stopped, blocked, failed, cancelled and superseded outcomes. Show the authoritative source of every derived status. A commit, agent exit or stale heartbeat alone cannot close a project.
- Treat work and operational data as private by default. Allow access only to assigned records. Use least privilege, bounded views, explicit retention and deletion policies, audit receipts and export controls. Keep transcripts, prompts, addresses, environment details and secrets out of telemetry and general logs. Operational receipts must survive loss of hosted Rialú. Fail closed when identity, revocation freshness or authority cannot be established.

## Navigation and accessibility

Use Overview, Ideas, Research, Projects, Operations, Machines, Queue, Decisions, Infrastructure and Archive. Preserve deep links and keyboard navigation. Provide a compact layout, large-text reflow, clear action labels, status icons plus words, quiet notifications and an accessible history. Do not invent progress percentages, remaining time or resource costs. Give each estimate a source. The private UI must visibly distinguish viewing, controlling and emergency states. Show a recovery option after any interrupted multi-step workflow.

## Programme and dependencies

| Brief | Depends on | Delivers |
| --- | --- | --- |
| [RIALU-000](../briefs/RIALU-000.md) | None | Architecture, security and trust boundaries |
| [RIALU-001](../briefs/RIALU-001.md) | 000 | Unified records and legacy capability inventory |
| [RIALU-002](../briefs/RIALU-002.md) | 001 | Ideas and research investigations |
| [RIALU-003](../briefs/RIALU-003.md) | 002 | Project creation and repository workflow |
| [RIALU-004](../briefs/RIALU-004.md) | 002, 003 | Research collaboration over MCP |
| [RIALU-005](../briefs/RIALU-005.md) | 001 | Machines, coding agents and concurrent runs |
| [RIALU-006](../briefs/RIALU-006.md) | 002, 003, 004, 005 | Accessible workspace and selectable palettes |
| [RIALU-007](../briefs/RIALU-007.md) | 004, 005, 006 | Results, decisions and knowledge transfer |
| [RIALU-008](../briefs/RIALU-008.md) | 000, 005, 006, 007 | Timire queue and private fleet controls |
| [RIALU-009](../briefs/RIALU-009.md) | 001 through 008 | Historical reconciliation and migration |
| [RIALU-010](../briefs/RIALU-010.md) | 000 through 009 | Integrated acceptance and Faire retirement assessment |

Only 000 is ready for initial execution. Later briefs are registered and sequenced. Owner acceptance of the architecture precedes implementation of its privileged boundaries. Work may proceed independently on satisfied dependencies when assigned. Record prerequisite evidence by commit, never by branch name alone.

## Common execution contract

1. Read the assigned brief and relevant repository guidance. Verify the registration and prerequisite commits. Use an isolated worktree on the assigned host, CPU only by default, with no changes to running experiments or existing worktrees. Never discard concurrent edits. Record tool versions and baseline results.
2. Develop on the assigned execution branch. Keep changes additive and reversible. Disable external side effects in tests. Use disposable storage, synthetic examples, local fakes and isolated local processes. Do not contact live control endpoints, provision accounts, run real jobs, change network rules or migrate real data during these engineering exercises. Any necessary live qualification has its own explicit owner decision. No commits to other repositories without separate assignment.
3. Test the applicable acceptance cases, failure paths and existing regressions. Use `RIALU_TEST=1 python -m pytest tests/ -q` in an isolated test environment with disposable DB, no production secrets, network side effects or scheduler. Record collection failures, skipped tests and unavailable dependencies. Do not weaken existing protections to make tests pass.
4. Follow the repository brief closing rule. Mark the assigned brief done with its completed implementation only when its required work has passed. Preserve other registrations and the PRD until their own completion. An engineering verdict never substitutes for owner approval. Add safe reports under `reports/v2/RIALU-NNN/` with commit references, changed files, commands, results, limitations, rollback and decisions needed. Record the final remote SHA in the handoff outside that commit.
5. The repository is public. Use synthetic role names and fixtures throughout. Never publish real topology, private records, credential details, sensitive findings, exploit steps or screenshots of live sessions. Keep private operational evidence outside Git and AI context. Review the staged diff and allowed paths before pushing. Stop on potential disclosure.
6. Push the assigned branch only. Verify remote tip equals local HEAD, report clean or explain remaining files, and stop for review. No merge to main, release, rollout, service shutdown, public activation, provider change or retirement is authorised by this programme registration.

### Acceptance vocabulary

Use PASS_ENGINEERING, PARTIAL, BLOCKED or FAIL per brief. Record each gate as PASS, FAIL, BLOCKED or NOT_RUN with supporting evidence. Missing required evidence precludes a pass. Report owner review separately as PENDING, ACCEPTED or REVISION_REQUESTED. Preserve failed attempts and version corrections.

### Reference standards

Use the [WCAG 2.2 Recommendation](https://www.w3.org/TR/WCAG22/), [NIST zero trust architecture](https://csrc.nist.gov/pubs/sp/800/207/final), [OWASP transaction authorisation guidance](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) and [WebSocket guidance](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html). Verify installed tool capabilities and record tested versions. Avoid assumptions about provider parity.
