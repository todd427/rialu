# Wave 12 — Finish the internal development console

**Date:** 2027-01-02. **Scope:** isolated offline integration and qualification, not production release. Owner requests prioritising Rialú completion and starting independent Fónamh work concurrently.

## Owner design direction
Default **Command console** focuses on ongoing work, actionable attention, in-progress/ready/all work, programme/project filters, concrete actions, incoming handoffs, coder and machine choice, exact native resume/explicit new handoff, auth holds, evidence and durable decisions. Keep existing functionality in a separate **System** tab (Work log, Projects portfolio, Machines detailed telemetry, Deployments infrastructure monitoring, Sentinel, Budget & APIs, Mnemos, MCP). Retain five palettes and accessibility. No customer portal/release operations in Rialú: Fónamh independently owns production/customer lifecycle with its own repository and authority; no coupling, shared DB, or production command bridge. See ADR in fonamh. Do not remove existing v1 surfaces or replace existing work-log/metrics with placeholders in the final candidate. Preserving v1 code alone is not functional UI parity.

Existing main router mcp_status.py hard-codes six MCP entries versus fourteen in Foxxe-MCP fleet.toml at 3e69120. Treat manifest as source inventory, reconcile actual verified deployment/client aliases separately (Ainm client aliases (ainm-ay/ainm3) only when evidenced; do not assume three connectors are three deployments). Distinguish inventory, health, authenticated probe, version, freshness, local mesh vs cloud, unknown. No blind probes, live provider auth, or private credentials.

## Pins (report tips, not inferred acceptance)
- Wave 11 registration: `5419be9935489b9d909f0fa07cc7dc511cc60ac0`
- production-source main: `8ca353fc3fbabf50e3c4757283767caea7bfabb8`
- W9 report tip: `434be95f833526407f2ec0fe7a8ddd10cf254e94`
- W9 tested: `c39bd418765a274297e791a80ddbb9e7cb4a64e1`
- R5 review tip: `f2342258a2629da31f3c737b74b02c583aa952c5`
- R5 tested: `b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc`
- UX-002 report tip: `127d8d2f3a437e6dd365f307198517a5dd1ea76a`
- OPS-001 report tip: `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64`
- CODER-001 report tip: `6246caf95f7987c25b7c24ea2aafbc0779e456f7`
- Fónamh founding (separate repo): `27269c926256c8c1373cdccf374edc90f4457b65`
- Foxxe-MCP fleet manifest (separate repo): `3e69120`
- Firstlight flowers (separate repo): `a9a894f71edb7106581f4c74410fa154482c9919`
Wave 11 remote results bounded engineering pass: UX tested b90ff6d16d812d82ad491844fa39da4ef02d7ee0, OPS tested 0c56f1f249a8ca244703229201eb8c8c1a2ab529, CODER tested 67a5174df38af0813c9ac08ddd1f715235b27cde; report-only post-test changes. UX 13 new/13 preserved, OPS 760/760 raw and 794 applicable, CODER 509/509 raw 89% scoped; real CLI/login/dispatch NOT_RUN. W9/R5 offline acceptance is an explicit separate owner decision; development pins may be examined/prepared regardless, no acceptance inferred from test pass. All prior Timire G1, 008 parity, SEC-001, 003/004/009 release, COST G1–G6, live privileged actions, migration/deployment, main merge, commercial release HELD.

## Shared contract reconciliation (offline candidate)
Use OPS `ops-preview/0.1` shape as integration target, not UX temporary JSON persistence; map UX restricted_contributor to scope vocabulary only by explicit authorization semantics (preview assistant is not an implicit role grant); denied acceptance returns 403, malformed 400/422 consistently, revision/conflict 409; no state change on denied. A1 reopen append-only event, A2 distinct sessions and simulated_sessions, A3 atomic follow-on linked intent are proposed development choices. Test actual cross-track response shapes and authoritative per-brief action counts, no mixed synthetic/real identities. Preserve idempotency, exact IDs, CAS and receipt/rollback; prove malformed inputs and failures do not confer authority. Native resume exact binding; MCode native resume held; no automatic API billing. Poppy owns transport/adapters; Tulip owns presentation and frontend client; Iris owns read-model source adapters; Lily review-only. No concurrent branch merges; later reconcile exact tips and test integrated browser against one backend.

## Parallel assignment
| Host | Brief | Branch | Worktree |
|---|---|---|---|
| Poppy | RIALU-W12-INTEGRATION-001 | integration/rialu-w12-integration-001 | /home/Projects/rialu-wt-w12-integration-001 |
| Tulip | RIALU-006-UX-003 | research/rialu-006-ux-003 | /home/Projects/rialu-wt-006-ux-003 |
| Iris | RIALU-PORTFOLIO-001 | dev/v2.0-rialu-portfolio-001 | /home/Projects/rialu-wt-portfolio-001 |
| Lily | RIALU-CODER-002 | research/rialu-coder-002 | /home/Projects/rialu-wt-coder-002 |
| Daisy | FONAMH-001 (separate repository; existing brief) | research/fonamh-001 | /home/Projects/fonamh-wt-001 |

CPU-only, conditional on host-local preflight and no interference with GPU research, production Daisy services or other worktrees. No shared production DB, credential or sibling mutations. Record exact registration commit, pinned tested trees, git status and host. Fetch, verify pinned origin refs, create new isolated worktree from exact registration. Never reset existing worktree/branch. Stop if unexpected state or preflight fails. Publish report, branch, remote SHA after testing; no main merge/deploy. Fónamh stays in own repo. No real data exported to git.

## Definition of next integrated internal milestone
One command-console launch, actual source-aware read models (verified vs stale), retained System capabilities reachable, one ledger and browser session with fake adapter end-to-end including restart/durable history, scope and receipt integrity, exact session binding/explicit hold, independent review and owner usability trial. Do not misrepresent offline end-to-end as a live pilot. A subsequent short reconciliation and gated live pilot remains needed; no new parallel prototype loops after these tracks.