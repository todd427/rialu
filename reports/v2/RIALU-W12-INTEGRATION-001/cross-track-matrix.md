# RIALU-W12-INTEGRATION-001 — Cross-Track Integration & Live Pilot Gate Matrix

**Tested Commit:** `c91824a0d9dcbfb7068138a1f86953a855c4daed` (tree `15ad8e156cfdfe7d68f1a239ba29fb71ce56a911`)  
**Authority:** `docs/v2/wave12-execution.md` (registration `a16c8267f136d8531f6ec63bb149ac4e01a37402`)  
**Status:** Offline canonical composition candidate ONLY — NOT owner acceptance, NOT live pilot, NOT `main` merge.

---

## 1. UI Contract Deltas Owned by Tulip (`RIALU-006-UX-003`)

Frozen unmodified UX-002 static assets (`ux/rialu-006-ops/{index.html,styles.css,app.js}`) are served verbatim over the single `OpsPreviewLedger` SQLite database via stateless `UX002CompatAdapter`. The following 10 contract deltas between UX-002 and canonical OPS `ops-preview/0.1` (`/api/ops/*`) are frozen as explicit probes in `tests/w12_integration/test_ux002_contract_probes.py` and exposed via `GET /api/ops/ui-deltas`:

| Delta ID | Endpoint / Surface | UX-002 Behavior (`127d8d2f`) | Canonical OPS Target (`/api/ops/*`) | W12 Integration Handling |
| --- | --- | --- | --- | --- |
| `TULIP-DELTA-D1` | `GET /sessions` (A2) | Reads simulated demo sessions from `sessions` and observed work from `discovered_unknown_work`. | Strict A2: observed real-equivalent sessions in `sessions` (unknown native IDs `null`), simulated sessions in `simulated_sessions` (`simulated_mixed_into_real: false`). | Canonical `/api/ops/sessions` enforces strict A2; stateless compat `/sessions` projects without mixing identities. |
| `TULIP-DELTA-D2` | Scope transport | Calls `POST /preview/scope` with `owner_preview` / `restricted_contributor`; expects string `scope` + `scope_meta`. | Server-side query/header scope (`owner`, `assistant`, `viewer`, `restricted_contributor`) returning structured `scope` object with `implicit_role_grant: false`. | Canonical `/api/ops/*` uses structured scope; compat route persists active preview scope in SQLite `ops_integ_meta`. |
| `TULIP-DELTA-D3` | `GET /portfolio` | Sends `?programme=&project=&q=`; reads `version`, `programme_slug`, `all_project_options`, `brief.code`, `brief.verdict.{classification,label,accept_allowed}`, `brief.evidence_refs[].evidence_uid`. | Uses `contract_version`, `?programme_uid=&project_uid=&q=&view=`, `brief.verdict` string, `brief.next_action` object, `brief.evidence_refs[].evidence_ref`. | Canonical `/api/ops/portfolio` preserves exact OPS schema; compat `/portfolio` projects directly from OPS SQLite reconciliation with identical per-brief `attention_count`. |
| `TULIP-DELTA-D4` | `POST /review-intents` | Sends date-only `revisit_at: "2027-01-08"`, reads `decision_event.disposition_label`, standalone preview used `422` for denied acceptance. | Strict ISO-8601 UTC `revisit_at`, `403` on denied acceptance (Wave 12 spec), `400` malformed, `409` CAS/idempotency conflict, A1 `reopen`, A3 `follow_on_intent`. | Canonical `/api/ops/review-intents` enforces strict UTC & `403`/`400`/`409`; compat route returns `403` on denied acceptance, normalizes `YYYY-MM-DD`, attaches `decision_event`. |
| `TULIP-DELTA-D5` | `POST /work-intents` (A3) | Submits follow-on via `POST /work-intents` with `resolve_brief_follow_on: true`; reads `demo_session.session_uid`. | A3 submits atomic follow-on via `POST /review-intents` (`disposition: "follow_on"`, `follow_on_intent: {...}`). | Compat `/work-intents` translates `resolve_brief_follow_on=true` into the real atomic A3 SQLite transaction and links the held simulated session. |
| `TULIP-DELTA-D6` | `POST /auth-intents` | Sends `action: request_challenge \| simulate_verify \| simulate_expire`. | OPS intent receipt + `v2_coder_preview.WorkerAuthStateMachine` persisted in SQLite `ops_integ_worker_auth`. | Both canonical and compat routes compose OPS receipting with real `WorkerAuthStateMachine` (`authority_conferred=0`). |
| `TULIP-DELTA-D7` | Companion routes | Calls `/briefs/<uid>`, `/projects/<uid>`, `/ideas`, `/research`, `/operations/alerts`, `/incoming`, `/export`, `/preview/sessions/<uid>/complete-turn`. | `/api/ops/portfolio/{briefs,projects}/<uid>`, `/api/ops/workspace-bridge/*`, `/api/ops/decisions/export`, `/api/ops/sessions/<uid>/simulate-event`. | Both canonical `/api/ops/*` and stateless compat aliases backed by ONE SQLite ledger. |
| `TULIP-DELTA-D8` | `GET /workers` | Reads `workers[].icon`, `policy_eligible`, `coders`, `p04a_alert_count`, `coders`, `recommendation`. | `flower`, `policy_excluded`, `coder_matrix`, `coder_manifests`, `planner_recommendation`. | Compat `/workers` projects live OPS + `CoderManifestRegistry` + `CoderAdapterPlanner`. |
| `TULIP-DELTA-D9` | `GET /decisions` | Reads `brief_code`, `project_name`, `event_type`, `disposition_label`, `original_verdict_unchanged`, `linked_work_receipt_uid`, `recorded_at`, `total_events`. | `event_uid`, `receipt_uid`, `brief_uid`, `disposition`, `linked_intent_uid`, `recorded_at_utc`, `work_intents`, `corrections`. | Compat `/decisions` joins SQLite `ops_preview_decision_events` + immutable snapshots + `ops_preview_work_intents`. |
| `TULIP-DELTA-D10` | Command Console + System parity | 3 Wave 11 tabs (`Projects \| Sessions \| Machines`); predates Wave 12 `Command console \| System` (8 System tabs). | Two primary modes (`Command console` default + `System` tab with 8 categories); no Fónamh/customer release controls. | UX-002 untouched; Tulip implements in `RIALU-006-UX-003` targeting `/api/ops/*` + Iris seam. |

---

## 2. Read-Model Adapter Seam Consumed by Iris (`RIALU-PORTFOLIO-001`)

- **Protocol:** `v2_ops_integration.read_model_seam.PortfolioReadModelProvider` (injected into `OpsIntegrationComposition(read_model_provider=...)` and `create_ops_integration_server(read_model_provider=...)`).
- **HTTP Discovery:** `GET /api/ops/read-model-seam?scope=owner`
- **System Parity Categories (0 placeholders counted as parity):**
  1. `worklog` — v1 `/api/worklog`, `/api/worklog/stats`, `/api/worklog/export` (manual + Git LOC graph preserved)
  2. `portfolio` — active 172 synthetic OPS fixture; Iris supplies source-aware registry/Git/brief reconciliation
  3. `machines` — active 7 Firstlight floral workers (`a9a894f7`); Iris supplies detailed fleet/repo health read models
  4. `deployments` — v1 `/api/deployments`, `/api/sites` read-only observations
  5. `sentinel` — v1 `/api/sentinel` read-only threat/blocklist status
  6. `budget_apis` — v1 `/api/budget`, `/api/apis` usage/finance read models
  7. `mnemos` — v1 `/api/mnemos` memory composition/search read models
  8. `mcp` — manifest-derived 14 entries (`foxxe-mcp/fleet.toml@3e69120`) vs v1 `routers/mcp_status.py` fixed 6; distinct server ID / deployment / evidenced client aliases (e.g. `ainm-ay`/`ainm3` only when evidenced); zero live probes or private credentials

---

## 3. Remaining Cross-Track & Live Pilot Gate Dependencies (ALL HELD)

| Dependency / Gate | Owner / Track | Current Status | Prerequisite for Next Milestone |
| --- | --- | --- | --- |
| **Independent Coder & Boundary Review** | Lily (`RIALU-CODER-002`) | Parallel in progress | Independent non-author verdict on `v2_coder_preview` + OPS ledger interoperability |
| **Command Console + System UI Parity** | Tulip (`RIALU-006-UX-003`) | Parallel in progress | Eliminate `TULIP-DELTA-D1..D10`, target `/api/ops/*` directly, deliver 8 System categories |
| **Source-Aware Portfolio & MCP Read Models** | Iris (`RIALU-PORTFOLIO-001`) | Parallel in progress | Deliver `v2_portfolio_read/` implementing `PortfolioReadModelProvider` + 14-entry MCP reconciliation |
| **Short Wave 12 Tip Reconciliation** | Poppy (follow-on after parallel tracks) | Pending parallel completion | Reconcile exact Tulip + Iris + Lily tips and qualify unified browser against one backend |
| **Owner Acceptance of W9, R5 (`2.4.0`), OPS-001, CODER-001, UX-002/003, W12** | Owner | **PENDING / HELD** | Explicit owner acceptance (never inferred from test pass) |
| **Private Authority Boundary (`RIALU-000-R5` / `RIALU-008`)** | Authority lane | **HELD** | Required before any real approval, grant minting, or `authority_conferred > 0` |
| **Timire Queue / Claim / Dispatch (`TIMIRE-SEC-001 G1`)** | Timire | **HELD** | Required before any live worker dispatch or job execution |
| **Taisce Live Credential Custody & Revocation** | Taisce | **HELD** | Required before any live provider API/account reference |
| **Per-Host Real CLI Qualification & Budget Approval (`COST G1–G6`)** | Owner / Live Pilot | **NOT_RUN / HELD** | Real `agy`/`codex`/`claude`/`mcode` binary version/flag/login qualification + explicit EUR/token budget |
| **Schema Migration, `main` Merge, Production Deploy** | Release lane | **HELD** | Separate gated cutover after all above clearances; Fónamh remains completely separate repo/authority |
