# RIALU-OPS-001 — Cross-Track Contract Conformance Matrix (`ops-preview/0.1`)

**Contract Authority:** [docs/v2/wave11-operations-contract.md](../../../docs/v2/wave11-operations-contract.md) *(unmodified)*  
**Tested Commit:** `0c56f1f249a8ca244703229201eb8c8c1a2ab529` (tree `fb78f5517d8342d9f8cb64d3efbb85819e0eaa65`)  
**Conformance Vectors:** [conformance-vectors.json](conformance-vectors.json) (`19` verified HTTP request/response vectors)

This matrix maps every shared `ops-preview/0.1` path, invariant, and adapter handshake requirement across the backend (`RIALU-OPS-001`), UI (`RIALU-006-UX-002`), and coder (`RIALU-CODER-001`) tracks.

---

## 1. Shared Preview REST-like Interface (`ops-preview/0.1`)

| Path | Consumer Tracks | Implemented Behavior | Verified Vectors | Conformance Status |
| --- | --- | --- | --- | --- |
| `GET /portfolio` | UX-002, OPS-001 | Returns `ops-preview/0.1` envelope with `projects` (`172` synthetic projects owner-scoped; `171` assistant-scoped), `programmes`, `coverage` (`complete`/`partial`/`zero`), `attention_count` (unresolved scoped brief actions, NOT projects), `project_count`, and explicit primary/deploy vs execution host separation. | `VEC-GET-PORTFOLIO-OWNER`, `VEC-GET-PORTFOLIO-ASSISTANT-NO-CANARY`, `VEC-GET-PORTFOLIO-PARTIAL-SCAN`, `VEC-GET-PORTFOLIO-ZERO-COVERAGE` | **CONFORMS** |
| `GET /portfolio/projects/<project_uid>` & `GET /portfolio/briefs/<brief_uid>` | UX-002, OPS-001 | Scoped project/brief detail drawers with immutable evidence refs, conflict diagnostics, decision history, and linked work intents; restricted canary IDOR returns `403`. | `VEC-GET-PORTFOLIO-CANARY-IDOR-DENIED` | **CONFORMS** |
| `GET /sessions` | UX-002, CODER-001, OPS-001 | Returns `sessions` (real-equivalent observations where unknown `native_session_ref` stays `null`) separated from `simulated_sessions` (`simulated_mixed_into_real: false`), plus `session_intents`. | `VEC-GET-SESSIONS-OWNER`, `VEC-GET-SESSIONS-ASSISTANT-NO-CANARY` | **CONFORMS** *(see Note A2)* |
| `GET /workers` | UX-002, CODER-001, OPS-001 | Returns all 7 Firstlight floral identities (`Daisy`, `Iris`, `Rose`, `Lava`, `Lily`, `Poppy`, `Tulip`), freshness, unknown-not-zero resources (`Lava` stale -> `null`/`unknown`), `Rose` excluded by default policy, `coder_matrix`, `coder_manifests`, `recommendation` (`why`/`why_not`, `reservation_implied: false`), `quota_inferred_from_cpu_load: false`. | `VEC-GET-WORKERS` | **CONFORMS** |
| `GET /decisions` & `GET /decisions/export` | UX-002, OPS-001 | Immutable disposition/proposal history (`dec001_state='proposal'`), linked `work_intents`, explicit `reopened` events, scope filtering, and export preserving original scientific verdicts/failed gates. | `VEC-GET-DECISIONS` | **CONFORMS** |
| `POST /review-intents` | UX-002, OPS-001 | Supports `accept_bounded`, `request_revision`, `follow_on`, `defer` (requires UTC `revisit_at`), `decline`, `retain_block`, plus `reopen` (see Note A1). Blocks scientific acceptance for blocked/failed/withheld/unverified/conflicting briefs (`403 denied`); atomic linked `work_intent` creation on `follow_on` (rollback on crash); `authority_conferred: 0`, `dispatch_performed: false`. | `VEC-POST-REVIEW-ACCEPT-BOUNDED-OWNER`, `VEC-POST-REVIEW-BLOCKED-ACCEPT-DENIED`, `VEC-POST-REVIEW-FOLLOW-ON-ATOMIC`, `VEC-POST-REVIEW-DEFER-WITH-REVISIT`, `VEC-POST-REVIEW-CANARY-ASSISTANT-DENIED` | **CONFORMS** *(see Notes A1, A3)* |
| `POST /work-intents` | UX-002, CODER-001, OPS-001 | Chat handoff (`source_conversation_ref`) idempotent by `request_uid`, emits `project_resolution_proposal` and `repo_resolution_proposal` without creating repos/worktrees, stages safe `argv` list, always returns `status: "held"` with explicit `held_reasons`, denies policy-excluded `wrk_rose`. | `VEC-POST-WORK-INTENT-CHAT-HANDOFF` | **CONFORMS** |
| `POST /session-intents` | UX-002, CODER-001, OPS-001 | Enforces exact binding (`coder`, `native_session_ref`, `worker_uid`, `worktree_ref`, `worktree_generation`) on `resume` (holds missing/stale/mcode instead of using latest); `handoff` creates new held work intent preserving original session; `pause_at_checkpoint` guarantees `generic_sigstop_used: false`; supports `queue_followup` & `cancel`. | `VEC-POST-SESSION-INTENT-MISSING-NATIVE-HELD`, `VEC-POST-SESSION-INTENT-CROSS-CODER-HANDOFF` | **CONFORMS** |
| `POST /auth-intents` | UX-002, CODER-001, OPS-001 | Supports `provider_account` and `vault_reference`, rejects embedded secrets/tokens/login codes, returns held simulated capability challenge metadata (`real_challenge_url: null`, `real_device_code: null`, official `public_provider_docs_url`, `credentials_logged: false`, `automatic_background_billing: false`). | `VEC-POST-AUTH-INTENT-PROVIDER` | **CONFORMS** |
| `GET /workspace-bridge/*` | UX-002, OPS-001 | Read-only adapter seam exposing W9 read models (`p04a`, `ideas`, `research`, `export/<uid>`) strictly from synthetic fixtures with symmetric scope enforcement. | `VEC-GET-W9-BRIDGE-EXPORT-CANARY-DENIED` | **CONFORMS** |

---

## 2. Coder Track Adapter Handshake Alignment (`RIALU-CODER-001`)

| Requirement | Backend Preview Implementation (`v2_ops_preview/adapter_seam.py`) | Status |
| --- | --- | --- |
| Normalized manifest per coder (`agy`, `codex`, `claude`, `mcode`) | `installed_version: "unknown"` by default, `local_qualification: "unqualified_fixture_only"`, `documented_invocation`, `supported_modes`, `supported_operations`, `structured_events`, `auth_methods`, `public_docs_url`, `reason`, `evidence`. | **CONFORMS** |
| MCode headless native resume held | `headless_native_resume_qualified: false`; `POST /session-intents` with `operation="resume"` on `mcode` returns `status: "held"`, `binding_verified: false`. | **CONFORMS** |
| Safe argv staging | `stage_safe_argv()` returns pure `list[str]`, forbids shell concatenation (`shell_concatenation: false`), and rejects all unsafe approval bypass flags (`--dangerously-skip-permissions`, `--yolo`, `--no-sandbox`, etc.). | **CONFORMS** |
| Fake executor event stream | `held -> auth_required | ready -> demo_running -> waiting_instruction | paused | failed | cancelled | completed | timeout | unknown`; `process_exit_implies_scientific_acceptance: false`, `blind_retry_allowed: false`. | **CONFORMS** |
| Sentinel external-execution guard | All external side-effect methods (`spawn_worker_process`, `dispatch_job_to_timire`, `fetch_live_git_remote`, `connect_live_rialu_db`, `invoke_provider_auth_network`, `grant_execution_authority`) unconditionally raise `OpsPreviewExternalExecutionForbiddenError`. | **CONFORMS** |

---

## 3. Proposed Contract Clarifications / Amendments (Reported Only — Shared Contract Unmodified)

Per `docs/v2/wave11-operations-contract.md`, we did NOT modify the shared contract. The following three additive clarifications are reported for owner review during Wave 11 integration:

1. **Amendment Proposal A1 (`reopen` trigger path on `POST /review-intents`):**
   - *Observation:* The shared contract requires `GET /decisions` to include an explicit `reopened` event and UX reference supports undo/reopen, while `POST /review-intents` enumerates six dispositions (`accept_bounded | request_revision | follow_on | defer | decline | retain_block`) without naming the exact HTTP path/enum for reopening.
   - *Bounded Preview Choice:* Accepted `disposition: "reopen"` on `POST /review-intents` (preserving strict validation against all other unknown strings) so UI tracks can exercise transactional reopen with optimistic CAS and append-only `reopened` event history.
2. **Amendment Proposal A2 (`GET /sessions` top-level separation key `simulated_sessions`):**
   - *Observation:* The contract states *"All real identities unknown unless qualified evidence; no simulated native IDs mixed into real list."*
   - *Bounded Preview Choice:* `GET /sessions` returns real-equivalent observed sessions in `sessions` (with `native_session_ref: null` when unqualified) and simulated preview sessions in a distinct `simulated_sessions` array with `simulated_mixed_into_real: false`. UI and coder tracks should agree on this dual-key shape or a query toggle during Wave 12 integration.
3. **Amendment Proposal A3 (Optional `follow_on_intent` payload on `POST /review-intents`):**
   - *Observation:* The contract specifies *"Follow-on only resolves attention after a durable linked intent receipt, not clicking navigation."*
   - *Bounded Preview Choice:* Accepting an optional `follow_on_intent` object inside `POST /review-intents` (`disposition="follow_on"`) allows atomic single-transaction creation of both the review disposition and its linked held `work_intent` receipt (returning `linked_intent_uid` and `linked_intent_receipt_uid`), while draft creation/cancellation uses separate `POST /drafts` and `DELETE /drafts/<draft_uid>` endpoints that never alter attention.
