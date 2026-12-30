# RIALU-BUILD-001 (G3) — Proposed Amendment Reconciliation, Path Ownership & Cross-Repo Dependency Matrix

**Date:** 2026-12-30
**Status:** **PROPOSED FOR OWNER APPROVAL — ZERO BRIEF OR RUNTIME EDITS APPLIED**
**Inputs Reconciled:**
- Accepted `RIALU-AUDIT-001` (`ba00f94171f6549806a4ac2433bb144f4cadd0d6`) — `remediation-and-amendments.md` & `file-capability-inventory.json`
- `RIALU-DEC-001` (`0d2d503caaf043963aa854a896feb7bddf64666d`)
- `TIMIRE-SEC-001` W0 (`49dd3ab1e25ed03f994b62a056f530a9bfc3929b`)
- `docs/cc-brief-project-slug-edit.md` (`8cef7d3`)
- `docs/v2/owner-direction-2026-12-30.md` (`8cef7d3`)

---

## 1. Reconciliation of `RIALU-AUDIT-001` Proposed Brief Amendments

Per `docs/v2/owner-direction-2026-12-30.md`, the 11 audit amendment proposals in `ba00f94` are **not** blanket-approved. Below is the structured disposition recommendation (`APPROVE` / `REVISE` / `DEFER`) for explicit owner sign-off before editing any brief:

| # | Target Brief | AUDIT-001 Proposed Amendment | Recommended Disposition | Rationale & Specific Refinement |
| --- | --- | --- | --- | --- |
| **A-01a** | `RIALU-001` | Treat `reports/v2/RIALU-AUDIT-001/file-capability-inventory.json` and `faire-timire-reconciliation.md` as pinned baseline input to `RIALU-001` G1 (verify delta from `fd6522a` rather than re-enumerating 234 files). | **`APPROVE`** | Eliminates redundant 234-file re-audit while preserving full delta accountability from `fd6522a` to execution base. |
| **A-01b** | `RIALU-001` | Add explicit versioned `schema_migrations` tracking table to `db.py`. | **`APPROVE`** | Required by PRD (`versioned additive migrations`) and `RIALU-001` G2 repeatable upgrade/rollback verification; resolves overlap with A-09 (own schema tracking in **`RIALU-001`**, consume in `RIALU-009`). |
| **A-01c** | `RIALU-001` | Fold `docs/cc-brief-project-slug-edit.md` (`slugs.py` single ASCII `slugify` + `project_slug_history`) into `RIALU-001` entity/alias migration. | **`REVISE`** | **Approve** the unified `slugs.py` helper + `project_slug_history` additive table + `project_for_slug()` resolver inside `RIALU-001` (matches stable IDs + legacy aliases); **defer** changing `routers/projects.py` / `mcp_server.py` external rename UX or live Geall slug mutations to an explicit compatibility sub-task or `RIALU-003`/`004` so `RIALU-001` does not silently alter existing MCP/HTTP error semantics (`test_create_project_slug_collision`). |
| **A-01d** | `RIALU-001` | Resolve dead `deploy_history` write path (`db.py:162`, `DEF-DB-01`). | **`REVISE`** | **Split ownership cleanly:** `RIALU-001` retains the existing `deploy_history` table schema intact (documents its zero-writer status in G1 inventory and links it by stable project/service ID in the additive v2 schema); **`RIALU-COST-001`** (which already owns `poller.py` Fly/Railway deploy & billing polling) owns populating `deploy_history` when poller instrumentation is tested. Prevents `RIALU-001` from expanding into `poller.py`. |
| **A-01e** | `RIALU-001` *(new)* | Include `RIALU-DEC-001` foundational schema/entity seam (typed decision key, immutable revision, state, effective/recorded UTC times, supersession edges, impact ledger stub) without building approval workflow or production funding seed. | **`APPROVE`** *(new)* | Reconciles `0d2d503` cleanly so `RIALU-007` does not need a breaking schema redesign later. |
| **A-02** | `RIALU-002` | Reuse `routers/mnemos.py` behind clean-room provider-neutral recall interface; adopt Faire inline contextual recall UX pattern. | **`APPROVE`** | Preserves existing recall route and avoids lock-in; non-blocking for `RIALU-001`. |
| **A-03** | `RIALU-003` | Extend `routers/github.py` & `routers/projects.py`; read `GITHUB_PAT` per-call; require explicit approval before `private=False`; decommission hosted `init-repo`. | **`REVISE`** | **Approve** extending existing routers and `private=True` default; assign `GITHUB_PAT` per-call / `.env.example` fix (`DEF-ENV-01`) to `RIALU-SEC-001` / `RIALU-003` and keep hosted `init-repo` cutover owned exclusively by **`RIALU-008`** (`REM-03`). |
| **A-04** | `RIALU-004` | Preserve all 7 existing `mcp_server.py` tools; coordinate `foxxe-mcp==0.6.2` `validate_token_resource` and static-token retirement with `RIALU-SEC-001` (`REM-05`). | **`APPROVE`** | Also add `RIALU-DEC-001` W2 scoped read MCP tools (`resolve_decision`, `list_history`, `list_impacts`) to `RIALU-004`. |
| **A-05** | `RIALU-005` | Retain `HeartbeatPacer`, `normalise_heartbeat()`, `/ws/viewer`; stop shipping raw `last_lines` by default; dynamic enrolled-fleet discovery; expand `rialu-agent.py` (31%) & `ws_hub.py` (29%) unit coverage. | **`APPROVE`** | High-value reuse + closes verified coverage and data-hygiene gaps (`REM-08(f)`). |
| **A-06** | `RIALU-006` | Self-host 4 CDN assets (`chart.js@4`, `xterm`, `fit`); fix `static/index.html` selector/timeline bugs (`DEF-UI-02`); absorb Faire Decisions/Timeline/Context/system-theme/zoom/watch-first UX. | **`APPROVE`** | Also include `RIALU-DEC-001` W3 UI views (current vs historical decision view, conflict queue, impact ledger) coordinated with `RIALU-007`. |
| **A-07** | `RIALU-007` | Extend `decisions` additively (replace hardcoded `'user'` with authenticated actor); convert `milestone_review.py` auto-completion to proposal; fix `ws_hub.py:283` null `project_id`; replace fire-and-forget Mnemos ingest with durable outbox. | **`APPROVE`** | Also assign `RIALU-DEC-001` W1/W2/W4 deterministic as-of resolution, supersession, CAS/idempotency, conflict handling, and private approval workflow integration to `RIALU-007` (building on `RIALU-001`'s schema seam). |
| **A-08** | `RIALU-008` | Pin `TIMIRE-SEC-001` (`49dd3ab`) & accepted `RIALU-000-R1`/successor contract; enumerate all 8 legacy hosted control routes for isolation/removal; share P06a placement vectors with Timire `PRD.md §11`. | **`APPROVE`** | Add mandatory early **008 / Timire parity interface fixture gate** (Section 3 below) prior to `TIMIRE-SEC-001` G2–G5 implementation. |
| **A-09** | `RIALU-009` | Add `schema_migrations` tracking; disable `poller.py:sync_project_status` automatic `shipped` promotion; account for default-branch-only `briefs.py` scans. | **`REVISE`** | Move `schema_migrations` creation to **`RIALU-001`** (A-01b) so `RIALU-009` consumes it; keep `sync_project_status` `shipped`-guard and non-default branch reconciliation in `RIALU-009`. |
| **A-10** | `RIALU-010` | Include Faire broken-interface list in G4 assessment; verify all 8 legacy hosted control routes disabled/migrated at cutover. | **`DEFER_UNTIL_010_ASSIGNMENT`** | Valid scope refinement; no need to amend `RIALU-010` before `001`–`009` progress. |
| **A-11** | `RIALU-COST-001` | Add `DEF-COST-07` (`routers/usage.py:39` EUR-in-`cost_usd`) and `DEF-COST-08` (`static/index.html:1810` summary-card mismatch) to G0a fixture list; note `poll_fly_billing` 0% coverage. | **`APPROVE`** | Additive defect evidence for existing `RIALU-COST-001` G0a; also confirm `deploy_history` write-path ownership (A-01d). |

---

## 2. Strict No-Overlap Path Ownership & Cross-Repo Boundary Matrix

To enable safe parallel or sequenced work without merge conflicts or duplicate security implementations across `RIALU-001`, `RIALU-005`, `RIALU-008`, `RIALU-SEC-001`, `TIMIRE-SEC-001`, and `RIALU-COST-001`:

| Workstream | Repository | Exclusive Write Paths | Read-Only / Consume Interfaces | Explicitly Prohibited Paths (No Overlap) | Hard Prerequisites |
| --- | --- | --- | --- | --- | --- |
| **`RIALU-000-R2`** *(recommended bounded corrective successor)* | `todd427/rialu` | `tools/v2_policy/*`, `docs/v2/contracts/*`, `docs/v2/*.md`, `tests/v2/*`, `reports/v2/RIALU-000-R2/*` | None | All v1 runtime files (`main.py`, `db.py`, `routers/*`, `agent/*`, `static/*`), sibling repos | Owner disposition of G1 findings `F-01`–`F-12` |
| **`RIALU-001`** *(Unified records & additive persistence)* | `todd427/rialu` | `db.py` (additive `schema_migrations` + v2 tables only), `slugs.py` (new helper), `v2_records/` (new read/write repository layer, transition specs, outbox, DEC-001 entity seam), `tests/v2/test_rialu_001_*.py`, `tests/test_db.py`, `docs/v2/data-model.md`, `reports/v2/RIALU-001/*` | `reports/v2/RIALU-AUDIT-001/*`, `docs/v2/contracts/policy-v2.json`, `briefs/RIALU-DEC-001.md` | `main.py`, `auth.py`, `cf_access.py`, `mcp_server.py`, `ws_hub.py`, `faire_hub.py`, `poller.py`, `agent/*`, `static/*`, `routers/machines.py`, `routers/agents.py`, `routers/sentinel.py`, `tools/v2_policy/*` | Owner approval of integration base + `RIALU-001` scope (note: simulated private authority only; privileged enforcement waits for accepted 000-R1/R2) |
| **`RIALU-SEC-001`** *(Core v1/MCP/egress hardening: `REM-05`, `REM-08`)* | `todd427/rialu` | `auth.py`, `cf_access.py`, `faire_hub.py`, `main.py` (origin guard, remove `/api/test-broadcast`, WS URL-token fix), `mcp_server.py` (RFC 8707 `validate_token_resource` + static token scoping), `routers/agents.py` (HMAC fail-closed + replay), `routers/projects.py` (SSRF check on `site_url` only), `routers/sentinel.py` (IP path validation only), `.env.example`, `tests/test_security_sec001_*.py`, `reports/v2/RIALU-SEC-001/*` | `db.py` (read-only), `tools/v2_policy/*`, `foxxe-mcp` | `db.py` schema, `v2_records/*`, `poller.py`, `static/*`, `agent/*` (coordinate `REM-08(d,e,f)` with `RIALU-005` or sequence sequentially), Timire repo, `foxxe-mcp` repo | Accepted `AUDIT-001` (done) + owner-accepted `RIALU-000-R1`/R2 + explicit path ownership approval |
| **`RIALU-005`** *(Machines, adapters, P04a, G7 telemetry)* | `todd427/rialu` | `agent/rialu-agent.py` (including `REM-08(d,e,f)`: `REPO_DIRS` containment, stop `.env` scan, stop raw `last_lines` default), `agent/adapters/*` (new), `ws_hub.py` (telemetry/session ingestion, fix `L283` null `project_id`, coordinate `/ws/terminal` CF peer check with `RIALU-SEC-001`/`008`), `routers/machines.py` (read/observation views only; do not add hosted execution), `tests/test_agent*.py`, `tests/v2/test_rialu_005_*.py`, `reports/v2/RIALU-005/*` | `v2_records/*` (from `001`), `docs/v2/contracts/*` | `db.py` core migrations (request additive columns via `001` seam or versioned `005` migration only after `001` lands), `auth.py`, `mcp_server.py`, `poller.py`, Timire repo | `RIALU-001` merged/pinned; coordinate `ws_hub.py` & `agent/` handoff with `RIALU-SEC-001` |
| **`RIALU-008`** *(Timire queue, P06a simulator, private controls, `REM-03`/`04`)* | `todd427/rialu` | `private_control/*` (new private plane boundary), `timire_adapter/*` (new simulator + P06a parity fixtures), `docs/v2/contracts/timire-parity-fixtures-v1.json`, `routers/machines.py` & `main.py` & `routers/sentinel.py` (8 hosted control-route isolation/cutover gates), `tests/v2/test_rialu_008_*.py`, `reports/v2/RIALU-008/*` | Accepted `tools/v2_policy/*`, `v2_records/*`, `agent/*`, Timire `PRD.md §11` & `TIMIRE-SEC-001` | Timire repo (zero direct edits to sibling repo from Rialú brief), live production Fly/systemd configs | Owner-accepted `RIALU-000-R1`/R2 + `RIALU-005` + `RIALU-006` + `RIALU-007` + early parity fixture gate (Section 3) |
| **`TIMIRE-SEC-001`** *(Timire G1–G5 authority enforcement: `REM-02`)* | `todd427/timire` | `timire.py`, `timire_mcp.py`, `pyproject.toml` (only if owner approves `foxxe-mcp` pin bump), `tests/test_timire*.py`, `reports/security/TIMIRE-SEC-001/*` | Owner-accepted `RIALU-000-R1`/R2 contract + `RIALU-008` parity fixtures | Rialú repo, Faire repo, live Timire SQLite/systemd | Owner-accepted `RIALU-000-R1`/R2 SHA + owner release of Timire G1 + parity interface fixtures |
| **`RIALU-COST-001`** *(Infrastructure expenditure & billing)* | `todd427/rialu` | `poller.py` (`poll_fly_billing`, `poll_flyio` deploy_history writer, `poll_railway`), `routers/budget.py`, `routers/deployments.py`, `routers/usage.py` (`DEF-COST-07`), `cost_adapters/*` (new), `tests/test_budget.py`, `tests/test_deployments.py`, `tests/test_cost_*.py`, `reports/v2/RIALU-COST-001/*` | `v2_records/*`, `routers/spend.py` (read-only; never alter Suim contract) | `auth.py`, `mcp_server.py`, `ws_hub.py`, `agent/*`, `tools/v2_policy/*`, Timire repo | Synthetic G0/G0a can proceed independently; integrated schema/UI waits on `RIALU-001`, `005`, `006` |

### 2.1 Cross-Repo Dependencies Flagged Explicitly

1. **`todd427/foxxe-mcp` (external fleet SDK):**
   - Rialú pins `foxxe-mcp==0.6.2`; Timire pins `foxxe-mcp==0.5.2`.
   - `foxxe-mcp==0.6.2`'s `auth_settings()` omits `AuthSettings.validate_token_resource` (`DeprecationWarning` observed on every MCP OAuth test; RFC 8707 audience not validated by default).
   - **Action:** `RIALU-SEC-001` must either override `AuthSettings(validate_token_resource=True)` in `mcp_server.py` (with static-token resource alignment) OR coordinate a separate `foxxe-mcp` release; `TIMIRE-SEC-001` G2 needs explicit owner direction on bumping Timire from `0.5.2` to `0.6.2+` for per-caller role/identity claims.
2. **`todd427/timire` (`TIMIRE-SEC-001` @ `49dd3ab`, `PRD.md §11` @ `2cee19f`):**
   - Strictly **one private authority** (`RIALU-000-R1`/R2 `private_verifier`): Timire verifies externally signed grants and emits durable claims; Timire MUST NEVER mint grants or define a second competing authority protocol.
   - `TIMIRE-SEC-001` G1 remains `BLOCKED` until: (a) owner accepts `RIALU-000-R1` (or bounded corrective `RIALU-000-R2`), and (b) the shared parity interface fixtures (Section 3) are approved.
3. **`todd427/faire` (`main` @ `2aefa83`):**
   - Read-only reference only; zero edits authorised. Retention vs thin-shell vs retirement remains exclusively in `RIALU-010` G4 after integrated v2 acceptance.
4. **Aire (`AIRE-DEC-001`):**
   - Per `briefs/RIALU-DEC-001.md`, coordinate the shared read contract shape (`resolve_decision`, `list_history`, `list_impacts` typed payload, status, revision, effective/recorded UTC, freshness/stale provenance) without requiring Aire to use Rialú as learner storage.

---

## 3. Early `RIALU-008` / Timire Parity Interface Fixture Gate

To unblock `TIMIRE-SEC-001` G1–G5 safely without waiting for all of `RIALU-002`..`007` AND without letting Timire invent a second authority:

### 3.1 Gate Definition (`GATE-008-PARITY-0`)
Before `TIMIRE-SEC-001` exits G1 (`BLOCKED`) or `RIALU-008` writes dispatcher/worker code, publish and independently review a **versioned, language-neutral JSON fixture pack** (e.g., `docs/v2/contracts/timire-parity-fixtures-v1.json`) pinned to the owner-accepted `RIALU-000-R1`/R2 policy SHA:

1. **Signed Grant Envelope Fixture Vectors** *(valid, tampered digest, expired at `now == expires_at`, revoked approver/device, wrong `approval_epoch`, wrong `job_revision`, wrong target/devices, missing `BudgetApproval` for `cost_eur > 0`, `arbitrary_shell=true`)*:
   - Defines exact canonical field set, signature verification interface (standard asymmetric cryptography, e.g., Ed25519 / JWS — **exact library & wire format require independent security review**, never custom crypto), and key-trust / revocation-epoch metadata.
2. **Timire Claim & Worker Pre-Launch Recheck Vectors** *(valid claim->start, missing claim, caller-flag substitution, claim/grant digest mismatch, wrong worker identity, worker disconnected/quarantined, claim replay across restart, uncertain launch reconciliation)*:
   - Shared verbatim between `TIMIRE-SEC-001` G3/G4 synthetic worker stub and `RIALU-008` worker verifier.
3. **Correlated Audit Receipt Vectors** *(allow, deny, duplicate redelivery, conflicting `receipt_id`, degraded persistence `durable_ack=false`, allowlisted public evidence, secret-key exclusion)*.
4. **P06a Placement Decision Vectors** *(aligned to Timire `PRD.md §11` @ `2cee19f`: thermal margin tie-break, proportional slack tie-break, stable ID tie-break, non-pooled per-device VRAM, host pin, overlapping research reservation, stale observation -> `DEFERRED`, P04a finding never clearing commitment)*.

### 3.2 Compatibility & Framework Choices Flagged for Independent Review
Before locking `GATE-008-PARITY-0` or implementing `RIALU-008` / `TIMIRE-SEC-001` G2+:
- **Wire signature format & key distribution:** Choose standard format (e.g., Ed25519 over JCS/RFC 8785 canonical JSON vs COSE/JWS) and verify Timire's dependency policy (`timire.py` is currently stdlib-only; adding `cryptography` or PyNaCl requires explicit owner approval).
- **Cross-process SQLite & multi-host durability:** Define exact SQLite `BEGIN IMMEDIATE` + WAL + `PRAGMA synchronous=FULL` + partial unique index (`one running job per machine`) semantics vs multi-host lock/reconciliation guarantees.
- **Revocation freshness transport:** Define how workers and Timire receive monotonic `revocation_epoch` snapshots within the 30s target and fail closed past 60s without depending on hosted Rialú.
- **Legacy CLI / script migration mode:** Explicit owner decision required (per `TIMIRE-SEC-001` W0 §6) on whether `timire add`/`timire release`/`scripts/roll-agent.sh` keep a dev/test-only fixture harness or move strictly to held-by-default + signed-grant enforcement everywhere.
- **MCP auth SDK alignment:** Independent review of `foxxe-mcp` RFC 8707 `validate_token_resource=True` + per-caller role claims across both Rialú (`0.6.2+`) and Timire (`0.5.2 -> 0.6.2+`).
