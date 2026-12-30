# RIALU-000 — Acceptance Evidence Report

**Brief:** [briefs/RIALU-000.md](../../../briefs/RIALU-000.md) — Architecture, security and trust boundaries
**PRD:** [docs/rialu-prd-v2.md](../../../docs/rialu-prd-v2.md)
**Date:** 2026-12-22
**Registration Branch / Commit:** `dev/v2.0` @ `a796add59c205a4423d098c7b004fb133d94bafd`
**Execution Branch:** `dev/v2.0-rialu-000`
**Brief Engineering Verdict:** `PASS_ENGINEERING`
**Owner Review Status:** `PENDING`

> **Simulation Boundary Notice:** An engineering pass on RIALU-000 proves **only the simulated offline policy contract** and internal documentation consistency. It does not prove live cryptography, live Féith overlay routing, live Timire dispatch, live Taisce secret scoping, live Cloudflare/Fly posture, or production readiness. No production files, deployed configuration, PRD, or sibling briefs were modified.

---

## 1. Gate-by-Gate Assessment

| Gate | Verdict | Evidence Summary |
| --- | --- | --- |
| **G0 — Record the starting point** | **PASS** | Verified registration commit `a796add59c205a4423d098c7b004fb133d94bafd` on `origin/dev/v2.0`; created isolated worktree on branch `dev/v2.0-rialu-000` (CPU-only, clean state, existing worktrees untouched); recorded host headroom and tool versions; read PRD, `CLAUDE.md`, existing docs, `main.py`, `auth.py`, `cf_access.py`, `db.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `agent/rialu-agent.py`, routers, tests, and `RIALU-001`–`RIALU-010`; executed full offline baseline (`402 passed, 6 pre-existing date-window failures, 1 pre-existing collection error`). |
| **G1 — Design and responsibilities** | **PASS** | Delivered [docs/v2/architecture.md](../../../docs/v2/architecture.md) and [docs/v2/trust-boundaries.md](../../../docs/v2/trust-boundaries.md) with component and end-to-end Mermaid sequence diagrams (idea -> held job -> independent approval -> worker execution -> evidence return -> owner review -> emergency stop & late-reconnect recovery), record ownership map, separate user + device auth on multi-device Féith overlay, compound outage matrix, live-trust-source dependency table, epistemic separation (current vs proposed vs unverified), and 4-stage Faire parity + legacy hosted machine-authority route decommission path. |
| **G2 — Model permissions** | **PASS** | Delivered [docs/v2/authority-matrix.md](../../../docs/v2/authority-matrix.md), [docs/v2/contracts/policy-v2.json](../../../docs/v2/contracts/policy-v2.json), and [docs/v2/contracts/policy-schema-v2.json](../../../docs/v2/contracts/policy-schema-v2.json). Models all 8 roles and all 13 actions with default-deny, cross-project denial, 12-field bound grants with material-edit invalidation, 7 explicit non-authority signals, private-only time-bounded terminal interaction, revocation lag, emergency precedence, durable denial across restart, explicit authorised recovery, and independent publication freeze enforcement. |
| **G3 — Demonstrate the contract offline** | **PASS** | Delivered Python stdlib-only reference evaluator in `tools/v2_policy/` (`models.py`, `store.py`, `evaluator.py`) loading `policy-v2.json` directly, plus 37 offline contract tests in [tests/v2/test_policy_contract.py](../../../tests/v2/test_policy_contract.py) (`37/37 passed` in `0.11s`). Uses synthetic identities, `FakeClock`, and JSON-serialised `DurablePolicyStore` with zero listeners, subprocesses, real credentials, or custom cryptography. |
| **G4 — Review** | **PASS** | Delivered [docs/v2/traceability.md](../../../docs/v2/traceability.md) (P01–P12 traceability), [docs/v2/adr-000-trust-architecture.md](../../../docs/v2/adr-000-trust-architecture.md) (ADR-001 through ADR-006), minimal recovery exercise, rollback procedure, baseline vs final test comparison, public-repo disclosure check, and this safe report. Flipped `briefs/RIALU-000.md` status to `done`. |

---

## 2. G0 Baseline Environment & Tooling

- **Execution Environment:** Isolated Linux CPU-only host, 24 CPU threads, ~90 GiB available RAM, low load average (`~1.05–1.49`), zero GPU usage.
- **Worktree Isolation:** Separate Git worktree created from verified registration commit `a796add59c205a4423d098c7b004fb133d94bafd` on new branch `dev/v2.0-rialu-000`; primary worktree left untouched and clean.
- **Tool Versions:**
  - `git`: `2.43.0`
  - `python3`: `3.12.3`
  - Isolated disposable test site packages (installed in `/tmp`, leaving system Python and all existing virtualenvs untouched): `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `fastapi 0.168.4`, `foxxe-mcp 0.6.2`, `jsonschema 4.26.0`
- **Unavailable Checks Recorded Honestly:**
  - System `/usr/bin/python3` lacks `pytest` and `foxxe-mcp==0.6.2`, so the full regression baseline was executed via an isolated disposable `/tmp` package target (`PYTHONPATH`) using `RIALU_TEST=1` and per-test disposable SQLite databases (`fresh_db`, APScheduler stubbed).
  - `tests/test_cc_wrapper.py` fails to collect (`ModuleNotFoundError: No module named 'cc_wrapper'`) because `cc_wrapper` is not present in this repository (pre-existing, documented in `CLAUDE.md`).
  - Live network, live Cloudflare Access / Fly.io checks, live Féith overlay failover, live Timire dispatch, and live Taisce secret scoping were deliberately NOT run per RIALU-000 constraints.

---

## 3. Baseline vs Final Test Results

| Suite / Command | Baseline (`a796add`) | Final (`dev/v2.0-rialu-000`) | Delta / Notes |
| --- | --- | --- | --- |
| `RIALU_TEST=1 python3 -m pytest tests/ -q` | Collection error: `tests/test_cc_wrapper.py` (`ModuleNotFoundError: cc_wrapper`) | Identical pre-existing collection error (`tests/test_cc_wrapper.py`) | Zero change to pre-existing collection issue. |
| `RIALU_TEST=1 python3 -m pytest tests/ -q --ignore=tests/test_cc_wrapper.py` | **408 collected: 402 passed, 6 failed** | **445 collected: 439 passed, 6 failed** | **+37 passed, 0 new failures, 0 regressions.** All 6 failures are the pre-existing fixture date-window failures in `tests/test_usage.py` (5) and `tests/test_export.py::test_export_usage_with_data` (1) documented in `CLAUDE.md`. |
| `RIALU_TEST=1 python3 -m pytest tests/v2/test_policy_contract.py -v` | N/A | **37 collected: 37 passed** (`0.11s`) | Covers JSON Schema + matrix completeness, scoped read, held proposal, single-use dispatch, replay denial, competing-consumer race, all 8 roles, all 13 actions, all 7 non-authority signals, 9+ bound-field mutations, tampered digest, expiry, cross-project denial, revoked device, stale auth state, 6 resource/shell limit denials, hosted compromise (ordinary + emergency), multi-device direct emergency + unreachable worker + durable restart + late reconnect quarantine + authorised resume, publication freeze, private-only terminal, secret-sanitised receipts, duplicate & out-of-order receipts, and non-reopening of finished runs. |
| `python3 -c "import tools.v2_policy as p; p.PolicyEvaluator()"` (stdlib only, no third-party packages) | N/A | **PASS** (`rialu-v2-authority-policy 2.0.0`, 8 roles, 13 actions) | Confirms `tools/v2_policy/` requires only Python standard library. |

---

## 4. Minimal Offline Recovery Exercise

To verify durable containment and explicit recovery without any external service, the following deterministic offline exercise was executed against `tools/v2_policy/`:

1. **Setup:** Two owner devices (`dev-workstation-01`, `dev-laptop-02`), two workers (`worker-alpha` running `job-1`, `worker-gamma` running `job-3`), `hosted_available=False`, `scheduler_available=False`.
2. **Accidental disconnect:** `worker-gamma` disconnects; `job-3` remains `running` (preserved by continuity rule).
3. **Direct emergency stop + lockdown from travelling laptop:**
   - `worker-alpha`: `('worker-alpha', 'acknowledged', True, 'EMERGENCY_ACKNOWLEDGED')` — `job-1` stopped, quarantined durably.
   - `worker-gamma`: `('worker-gamma', 'unreachable', False, 'TARGET_UNREACHABLE')` — explicitly unconfirmed, `job-3` not falsely reported stopped.
4. **Simulated process restart (`store.simulate_restart()`):**
   - Verified `global_lockdown=True`, `worker-alpha.quarantined=True` persist across JSON snapshot reload.
5. **Late reconnect of `worker-gamma`:**
   - `worker-gamma` immediately enters `quarantined=True` and `lockdown=True`; new execution attempts are denied with `execution_side_effects=0`.
6. **Lost-device revocation from secondary device:**
   - `dev-workstation-01` revokes `dev-laptop-02` (`allowed=True`, `revoked_devices=['dev-laptop-02']`); subsequent attempts by `dev-laptop-02` fail with `DEVICE_REVOKED`.
7. **Explicit authorised recovery:**
   - `dev-workstation-01` mints a `resume` grant on `private_control` with fresh auth state and executes `resume_worker(..., clear_global_lockdown=True)` -> `allowed=True`, `global_lockdown=False`, `worker-gamma.quarantined=False`.

---

## 5. Changed Files & Scope Verification

All modifications are strictly confined to the allowed paths in `briefs/RIALU-000.md`:

- `docs/v2/architecture.md` (new — G1)
- `docs/v2/trust-boundaries.md` (new — G1)
- `docs/v2/authority-matrix.md` (new — G2)
- `docs/v2/contracts/policy-v2.json` (new — G2)
- `docs/v2/contracts/policy-schema-v2.json` (new — G2)
- `docs/v2/traceability.md` (new — G4)
- `docs/v2/adr-000-trust-architecture.md` (new — G4)
- `tools/v2_policy/__init__.py` (new — G3)
- `tools/v2_policy/models.py` (new — G3)
- `tools/v2_policy/store.py` (new — G3)
- `tools/v2_policy/evaluator.py` (new — G3)
- `tests/v2/test_policy_contract.py` (new — G3)
- `reports/v2/RIALU-000/report.md` (new — G4)
- `briefs/RIALU-000.md` (updated `**Status:**` from `ready` to `done` — G4)

**Untouched (verified via `git diff`):** Existing application code (`main.py`, `auth.py`, `cf_access.py`, `db.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `routers/*`, `agent/*`, `static/*`, `conftest.py`), deployed configuration (`fly.toml`, `Dockerfile`, `requirements*.txt`), `docs/rialu-prd-v2.md`, and `briefs/RIALU-001.md` through `briefs/RIALU-010.md`.

**Public-Repository Disclosure Audit:**
- All new files use strictly synthetic identities (`owner-01`, `dev-workstation-01`, `dev-laptop-02`, `worker-alpha`, `worker-beta`, `worker-gamma`, `org-example/proj-alpha`).
- Automated grep scan across all new files confirmed zero private fleet hostnames, zero private IP addresses, zero credentials/tokens, zero Cloudflare AUD/team identifiers, and zero exploit steps.

---

## 6. Rollback Procedure

Because RIALU-000 is purely additive on isolated branch `dev/v2.0-rialu-000` with zero production or database modifications:

1. **To revert on the branch:** `git revert <commit-sha>` (or `git reset --hard a796add59c205a4423d098c7b004fb133d94bafd`).
2. **To discard the branch entirely:** Remove the isolated worktree (`git worktree remove <worktree-path>`) and delete branch `dev/v2.0-rialu-000`.
3. **Production impact:** None — no services, schemas, secrets, DNS records, or deployed containers were touched.

---

## 7. Simulation Limitations & Outstanding Risks

1. **Offline model only:** Binding integrity uses deterministic canonical SHA-256 comparison rather than live asymmetric signatures / mTLS / FIDO2 verification. Live cryptographic key management and device attestation remain to be engineered and qualified in RIALU-008.
2. **Legacy hosted machine-authority routes remain active in v1:** As documented in [docs/v2/architecture.md §6.1](../../../docs/v2/architecture.md#61-hosted-routes-granting-machine-authority-v2-release-blockers), current v1 routes (`/ws/terminal`, `/ws/pane`, `/api/agent/action`, `/api/machines/{machine}/send`, `/cc-session/start|stop`, `/init-repo`) grant live machine authority from the hosted origin. They are deliberately untouched in RIALU-000 and act as a hard gate blocking v2 production release until migrated or disabled.
3. **Overlay coordinator outage for unestablished peers:** As documented in [docs/v2/trust-boundaries.md §4](../../../docs/v2/trust-boundaries.md#4-failure-mode-and-degraded-operation-matrix), if a travelling laptop has no already-established peer channel to a worker when the Féith coordinator is down, direct emergency reachability cannot be guaranteed until connectivity resumes (fail-closed staleness still prevents new work).
4. **Pre-existing test baseline issues:** `tests/test_cc_wrapper.py` (missing module) and 6 date-sensitive tests in `tests/test_usage.py` / `tests/test_export.py` predate RIALU-000 and remain unfixed out of scope.
5. **External repository boundaries:** Live Timire wire contracts, Taisce secret-scoping APIs, Mnemos outbox endpoints, and separate publisher interfaces are outside this repository and remain unverified assumptions until their respective integration briefs.

---

## 8. Decisions Requiring Owner Review

Before authorising RIALU-001 or any privileged boundary implementation, owner review and recorded decision are requested on:

1. **Accept or revise ADR-001 through ADR-006** ([docs/v2/adr-000-trust-architecture.md](../../../docs/v2/adr-000-trust-architecture.md)) and the role-action matrix ([docs/v2/authority-matrix.md](../../../docs/v2/authority-matrix.md)).
2. **Approve or tune numeric policy defaults** in `docs/v2/contracts/policy-v2.json`:
   - `max_auth_staleness_seconds = 300`, `revocation_lag_sla_seconds = 60`
   - `max_grant_ttl_seconds = 1800`, `max_interact_ttl_seconds = 900`
   - Resource ceilings: `max_runtime_seconds = 14400`, `max_cost_eur = 25.0`, `max_gpus = 2`, `max_cpu_cores = 32`, `max_memory_gb = 128`.
3. **Private Control Plane hosting placement (ADR-001):** Choose where `private_verifier` and the private console will run (single always-on private host vs replicated pair) prior to RIALU-008.
4. **Device & user step-up authentication mechanism (ADR-002):** Select the concrete per-device credential + interactive user confirmation mechanism across workstation and travelling laptop OSes.
5. **Legacy MCP write compatibility policy (ADR-004):** Decide whether existing `mcp_server.py` `create_project` / `update_project` stay behind a compatibility flag or move to proposal-only mode for non-owner MCP clients in RIALU-004.
6. **Autonomous local safety interlocks during disconnect (ADR-005):** Decide whether thermal or spend-rate thresholds are pre-authorised to stop running jobs during accidental disconnect, and confirm thresholds.
7. **Authorise starting RIALU-001** against the pinned RIALU-000 commit once owner review is `ACCEPTED`.
