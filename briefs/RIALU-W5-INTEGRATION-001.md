# RIALU-W5-INTEGRATION-001 — Canonical non-privileged baseline qualification

**Status:** ready
**Authored:** 2026-12-30
**Host:** Poppy (CPU-only)
**Execution branch:** integration/rialu-w5-integration-001
**Registration:** dev/v2.0-wave6-spec (owner-supplied exact SHA; no moving refs after G0)
**Authority:** docs/v2/owner-disposition-wave5-2026-12-30.md; docs/v2/wave6-execution.md.

Goal: combine accepted temporal alias corrections with accepted provisional W4 integration, qualify one reproducible candidate for later explicit owner release of non-privileged 002/005. No R3 merge: retain unaccepted R2 2.2.0 as isolated offline model, not an accepted authority. Independent R3 review is separate and not a dependency.

## G0 — Pin, preflight, reproduce
Confirm clean isolated worktree, host headroom, sibling worktrees protected, disposable test DBs, RIALU_TEST=1, TZ=UTC, pinned/reported dependency environment, no live services or credentials. Verify registration and exact origin refs:
- W5 registration parent f8acd895c0da822ad6a988973b0da646fcd76c30; canonical W3 2135f11ca6516f7495f2c680c7817af7a6a90e5d.
- W4 integration report tip 2d67960513cacda168e3169502d886c5bb39aa02 (582/582; reports/v2/RIALU-W4-INTEGRATION-001/).
- 001-R2 report tip 0112d8873e994fc35b4bdc7933f1dda4d8ac0cd0; tested 0dcc0cdd759abfbd4ff7c871bec3afd40cdd67db tree 728f925e57721e1f7583069cb9ed3434e850f355 (526/526). Verify tested trees and report-only deltas, ancestry and diffs; reproduce prior collected suites on detached disposable worktrees or record exact blocking condition.
- Freeze test manifest/count hypothesis 582+16=598 before additional tests (not a measured result); preserve W4 old alias diagnostic and all earlier historical reports as evidence.

## G1 — Reconcile isolated candidate
From exact registration, merge --no-ff W4 tip then 001-R2 tip, recording ancestry, conflicts, resolution and allowed path diff. Do not merge R3 or reviewer branch. Do not edit runtime source to make tests pass: expected source changes solely accepted alias branch. If unexpected conflict needs source or migration decisions, BLOCKED and stop. Reproduce raw merged suite; reconcile only obsolete diagnostic expectations (notably W4 test_w4_int_05 old closed-alias fallback) to assert corrected ambiguity, expired/future non-resolution and historical half-open intervals while retaining all unrelated assertions; retain old file at pinned historical SHA and record before/after test reason. Inspect W3 parity diagnostics and preserve true authority gaps. No silent skip, xfail, deletion or count manipulation.

## G2 — Full qualification and boundary regression
Run unfiltered auto-collected full suite (598 expected before separately justified new checks), complete manifests, 16 alias cases, opt-in and checksum verification, policy 96 and independent R2 green 7; exact counts, commands, environment and failures. Re-run explicit W3 known-defect probes (startup now green, 2 authority reds), frozen 20 independent R2 red tests and 11 COST red tests; classify actual invariant failure vs setup/collection failure. Preserve reds, never declare clearance. Verify v1 default 23 tables, explicit disposable opt-in 51 tables, all six pinned checksums, numeric IDs, non-ASCII names, alias reuse, exact millisecond/microsecond/timezone boundaries, strict parser/corruption failures, concurrent writers, atomic rollback, old mixed-format records and dry-run repeated backfill after rename (no stale or duplicate aliases, no implicit repair; record any genuine defect and block if material). Verify default startup remains v1 and no new loaded HTTP/WS/MCP routes, no runtime policy imports, inert DEC-001 approved/revoked denial, held proposal DB constraint, legacy control surfaces isolated not retired. Retain all original non-alias checks. Any new finding that breaches non-privileged boundary or data integrity blocks qualification. No production DBs, live host access, web/RPC/agent calls, repo provisioning, real authority verification, or launch/dispatch/stop actions.

## G3 — Handoff and stop
Report exact tested commit/tree and report tip, full test list, diff and scope, unresolved reds/risks, owner-disposition crosswalk. Provide updated readiness/path-ownership matrix derived from W4 readiness-matrix.md: 002 ideas/investigations/notebooks/contributions/decision proposals with synthetic recall; 005 read-only adapter/telemetry/checkpoints/P04a dry-run detection (unknown vs idle, no automatic intervention, no raw terminal capture). Separate v2_ideas/ and v2_observations/ writes; shared persistence, startup, migrations, alias helpers, authority and existing routes forbidden; any future additive migrations explicitly coordinated. Neither track started, no router mount unless later explicit scope. Recommend canonical non-privileged candidate only if full applicable regression clean with exact collection reconciliation and no material defects; verdict PASS_ENGINEERING / PARTIAL / BLOCKED / FAIL, owner acceptance and explicit 002/005 release pending. Do not advance authority parity. Push only execution branch, verify remote SHA, stop.

Allowed writes beyond merging accepted source: narrow tests/w4_integration/ and tests/w5_integration/ qualification/diagnostic changes, reports/v2/RIALU-W5-INTEGRATION-001/, this brief status. All other code, historical tests/reports, contract, schema/checksums and production config immutable. No main merge or deployment.
