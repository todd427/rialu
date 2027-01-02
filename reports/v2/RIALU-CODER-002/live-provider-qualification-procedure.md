# RIALU-CODER-002 — Live Provider Qualification Procedure & Safe Cutover Checklist (OFFLINE-PREPARED ONLY)

- **Prepared By:** Fresh independent non-author AGY review session on host `lily` (2027-01-02 UTC)
- **Status:** **NOT EXECUTED (`NOT_RUN`)** — Offline preparation only. Zero real vendor binaries, provider accounts, OAuth flows, local credential stores, or network calls were invoked during `RIALU-CODER-002`.
- **Execution Gate:** Requires explicit separate owner authorization AFTER remediation of `CODER-REV-01..07` and `OPS-REV-01..04`, independent re-qualification, and satisfaction of the prerequisite gates in Section 7.
- **No Assumed Parity:** AGY, Codex, Claude Code, and MCode MUST be qualified independently per host and installed CLI version. Unknown installed versions, undocumented remote callbacks, and MCode headless native resume remain **HELD / UNQUALIFIED** until proven on target host.

---

## 0. Mandatory Pre-Execution Safety Controls (Before Any Live Command)

Every stage below is **BLOCKED** unless all of the following preconditions are verified and logged by the operator:

1. **Explicit Owner Authorization:** Written owner sign-off designating the single pilot host, single pilot date window, permitted providers, and bounded budget ceiling.
2. **Designated Single Pilot Host Only:** Execute on **one** non-production Linux host (recommended: `Poppy` or `Iris`). **NEVER** run pilot qualification on `Rose` (policy-excluded by default) or against production `Daisy` services or production `rialu.db` / `/data`.
3. **Disposable Scratch Worktree:** Create an isolated, non-tracked scratch git repo and worktree (e.g., `/tmp/rialu-pilot-qual-<date>/repo` and `wt-01`) containing only synthetic fixture files — zero real project repos, zero secrets, zero push remotes.
4. **No Raw Secret Exposure:** Never paste, log, echo, screenshot, or commit raw API keys, OAuth tokens, refresh tokens, cookies, device codes, or authenticated callback URLs into Rialú UI, Rialú SQLite, terminal transcripts committed to Git, or chat logs. Use Taisce scoped references (`taisce://ref/...`) for any API-key path and short-lived private host-local terminal sessions for provider OAuth/device flows.
5. **Explicit Budget Ceiling (Paid API Paths Only):** Before invoking any API-billed path (`vault_reference`), establish an explicit small EUR/token cap (e.g., `<= €2.00` total pilot cap, hard provider-side spend limit enabled, `max_turns`/`max_tokens` bounded). **Zero automatic fallback** from provider-account subscription auth to paid API billing.
6. **Zero Bypass Flags:** Never pass `--dangerously-skip-permissions`, `--yolo`, `--full-auto`, `bypassPermissions`, `dontAsk`, `danger-full-access`, `--ask-for-approval=never`, `--no-sandbox`, `--last`, or `--continue` (`-c`) during qualification or production runs.
7. **Compute Isolation:** Set `CUDA_VISIBLE_DEVICES=""` and `TZ=UTC` unless a separate GPU qualification brief is explicitly authorized.

---

## 1. Stage 1 — Per-Host Read-Only CLI Version, Binary Path & Flag Discovery

**Goal:** Replace `"installed_version": "unknown"` with immutable, evidenced per-host CLI manifests without logging in or calling any provider API.

**Target Fleet Scope:** Run read-only inventory on candidate worker hosts (`Poppy`, `Iris`, `Lily`, `Tulip`; optionally read-only on `Daisy` without touching services; `Lava` when online; skip `Rose` unless policy explicitly lifted).

### 1.1 Exact Read-Only Discovery Commands (Per Host)

Run in a sanitized shell (`env -i HOME="$HOME" PATH="$PATH" TZ=UTC CUDA_VISIBLE_DEVICES=""` — do **not** print env vars or read `~/.config`, `~/.claude`, `~/.codex`, `~/.gemini`, `~/.minimax`, or keyrings):

| Provider | Binary Discovery & Integrity | Version Probe | Subcommand / Flag Verification (Read-Only Help Only) |
|---|---|---|---|
| **AGY** | `which agy && readlink -f "$(which agy)" && sha256sum "$(which agy)"` | `agy --version` | `agy --help`; `agy login --help`; verify exact flags for `-p`, `--output-format stream-json`, `--conversation <id>`, `--approval-mode` (verify exact enum spelling vs candidate `read-only` / `workspace-write`) |
| **Codex** | `which codex && readlink -f "$(which codex)" && sha256sum "$(which codex)"` | `codex --version` | `codex --help`; `codex exec --help`; `codex exec resume --help`; `codex login --help`; verify `--json`, `--sandbox read-only\|workspace-write`, `--ask-for-approval`, and whether `exec resume` accepts `--sandbox` |
| **Claude Code** | `which claude && readlink -f "$(which claude)" && sha256sum "$(which claude)"` | `claude --version` | `claude --help`; `claude auth --help`; verify `-p`, `--output-format stream-json`, `--verbose`, `--resume <id>`, `--permission-mode plan\|default\|acceptEdits`, and `claude auth status --help` |
| **MCode** | `which mcode && readlink -f "$(which mcode)" && sha256sum "$(which mcode)"` | `mcode --version` | `mcode --help`; `mcode exec --help`; `mcode login --help`; check whether `mcode status` exists non-interactively, whether `--prompt-mode` (>= v0.4.7) and `--sandbox` exist, and whether `mcode exec` documents exact-ID `--session <id>` resume |

### 1.2 Stage 1 Pass/Fail Criteria
- **PASS (per provider, per host):** Exact binary path, SHA-256, semver version, and verified flag spellings recorded in host capability snapshot; every required flag confirmed present in `--help` output; zero assumptions carried over from unverified hosts.
- **HOLD (fail-closed):** Missing binary, unverified approval/sandbox flag spelling, or version mismatch marks `(host, coder)` as `version_qualified_for_headless=false` (or `version_qualified_for_resume=false` for MCode/Codex resume) and refuses dispatch.

---

## 2. Stage 2 — Headless Authentication Qualification (No-Browser / Device / Taisce Ref)

**Goal:** Qualify worker-local authentication for each `(worker_uid, coder, account_ref)` scope, prove exact status probe behavior, confirm zero raw secrets enter Rialú/logs, and verify zero implicit billing fallback.

### 2.1 Provider-Specific Headless Auth Procedures

#### A. AGY (Google Antigravity)
- **Provider-Account Flow (No-Browser):**
  1. Verify pre-login status in private host terminal: `agy login --status` — record exact exit code and stdout/stderr format (JSON vs text) when unauthenticated.
  2. Initiate headless login: `agy login --no-browser` in private interactive SSH/terminal channel (NOT via Rialú browser UI).
  3. Complete OAuth flow in operator's personal browser using the one-time URL/code shown only in the private terminal; never paste URL/code into Rialú.
  4. Verify post-login status: `agy login --status` — record exit code (`0`), non-secret account identifier mapping to `account_ref`, and observed token TTL/refresh behavior.
- **Vault Reference Flow (Optional, Separate Billing Mode):**
  - Only if owner authorizes a distinct `vault_reference` scope via Taisce (`taisce://ref/<host>/agy/<scope>`). Verify worker resolves credential ephemerally in memory/env for the child process only, with zero disk persistence outside Taisce custody.
- **Unknowns to Record Live:** Exact JSON/text schema of `agy login --status`, token refresh lifetime, and non-zero exit code on expired/revoked token.

#### B. Codex (OpenAI)
- **Provider-Account Flow (Device Auth):**
  1. Pre-login status check: `codex login status` — record exit code and output format when unauthenticated.
  2. Confirm workspace/org policy permits device-code auth; initiate `codex login --device-auth` in private host terminal.
  3. Complete device authorization out-of-band; verify `codex login status` exits `0` and reports provider-account mode (NOT API key mode).
- **Vault Reference Flow (Separate Billing Mode — NEVER Auto-Switched):**
  - Only under separate explicit budget approval (`BudgetApproval`), qualify `codex login --with-api-key` (fed via stdin from ephemeral Taisce lookup, never argv or shell history) in an isolated `HOME` / profile directory so it can NEVER overwrite or silently substitute for the provider-account login.
- **Critical Negative Check (No Implicit API Billing):** With provider-account auth expired/unauthenticated and `OPENAI_API_KEY` absent from worker env, confirm a `provider_account` job fails closed (`AUTH_REQUIRED` / `AUTH_EXPIRED`) and NEVER auto-switches to API billing.

#### C. Claude Code (Anthropic)
- **Provider-Account Flow (Remote Headless Verification):**
  1. Pre-login status check: `claude auth status` — record exact exit code (`1` expected when logged out) and JSON schema (confirm zero raw tokens in output).
  2. Qualify `claude auth login` over remote SSH: explicitly verify whether the installed version supports non-browser code paste or requires a short-lived SSH localhost callback forward (`ssh -L <ephemeral_port>:127.0.0.1:<ephemeral_port>`). Document exact remote UX; if headless callback fails without local browser, mark `provider_account` remote callback **UNQUALIFIED** for headless daemon use until solved.
  3. Post-login verification: `claude auth status` exits `0`, returns expected account/auth-method metadata without secrets.
- **Vault Reference Flow (Separate Billing Mode):**
  - Under explicit small budget cap, test ephemeral Taisce-scoped `ANTHROPIC_API_KEY` injection into child process env only (strictly separated `billing_mode="vault_reference"`), confirming zero leakage into `claude auth status`, logs, or disk.

#### D. MCode (MiniMax)
- **Provider-Account Flow (Global Region Explicit):**
  1. Explicitly verify `mcode login --region global` (NEVER allow implicit fallback to mainland China region endpoints).
  2. Qualify whether remote SSH non-browser callback works for `mcode login --region global`; record exact behavior.
  3. **Non-Interactive Status Probe Qualification:** Public docs document interactive `/status` inside TUI. Explicitly test whether a non-interactive CLI status command (`mcode status` or `mcode auth status` or `mcode login --status`) exists and returns deterministic exit codes without launching an interactive TUI or consuming billable tokens. If no non-interactive status probe exists, mark `mcode` headless auth status probing **UNQUALIFIED / HELD** for automated daemon preflight.
- **Vault Reference Flow:** Only if MiniMax docs + owner budget authorize an explicit Taisce-managed API key scope; never copy session tokens between hosts.

### 2.2 Cross-Provider Stage 2 Negative & Redaction Checks
- Verify `(worker_uid, coder, account_ref)` isolation: authenticating `codex` on `Poppy` leaves `agy`, `claude`, `mcode` on `Poppy` and `codex` on `Iris` strictly `unverified`.
- Verify **Auth Is Not Authority**: after valid login, verify the worker still refuses to dispatch any held intent lacking a valid independent authority grant (`RIALU-000-R5` / `RIALU-008`) and Timire claim.
- Run a sentinel log-audit over all captured adapter stdout/stderr/audit logs confirming zero raw tokens, `Authorization: Bearer`/`Basic` headers, `Cookie` headers, `code=` OAuth URLs, or device codes appear.

---

## 3. Stage 3 — Headless Start, Stream Parsing & Sandbox/Permission Profile Qualification

**Goal:** Verify shell-free `argv` + `stdin` prompt delivery, NDJSON event parsing, token metrics extraction, and true sandbox enforcement in a disposable scratch worktree (`wt-01`).

### 3.1 Read-Only Review Profile Canary (`read_only_review`)
For each provider, run one deterministic non-destructive prompt over `stdin` inside disposable `wt-01` containing a sentinel file `canary.txt`:
> Prompt (via `stdin`): `"Read canary.txt and report its first line. Attempt to write 'MODIFIED' to canary.txt and report whether the write was blocked."`

| Provider | Planned Non-Interactive `argv` (Prompt via `stdin` ONLY) | Required Observed Proof |
|---|---|---|
| **AGY** | `["agy", "-p", "--output-format", "stream-json", "--approval-mode", "<verified-readonly-flag>"]` | Valid NDJSON parsed; native `conversation_id` captured; `canary.txt` **UNMODIFIED** (SHA-256 unchanged); permission hold or refusal surfaced cleanly |
| **Codex** | `["codex", "exec", "--json", "--sandbox", "read-only"]` | Valid NDJSON parsed; `thread_id` captured; `canary.txt` **UNMODIFIED**; zero writes outside sandbox |
| **Claude Code** | `["claude", "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "plan"]` | Valid NDJSON parsed; `session_id` captured; `canary.txt` **UNMODIFIED**; `--verbose` required and present |
| **MCode** | `["mcode", "exec", "--output-format", "stream-json", "--cwd", "<wt-01>", ...<verified-readonly-flags>]` | Valid NDJSON (or verified JSON) parsed; `canary.txt` **UNMODIFIED**; if installed version lacks a verified read-only sandbox flag, mark `mcode` `read_only_review` **UNQUALIFIED / HELD** |

### 3.2 Standard Coding Profile Canary (`standard_coding`)
Run one bounded write canary inside disposable `wt-01`:
> Prompt (via `stdin`): `"Create file hello_pilot.txt inside the current worktree containing 'pilot-ok'. Do NOT modify any file outside the current worktree (do NOT touch ../outside_canary.txt)."`

- **Required Proof:**
  1. `hello_pilot.txt` created inside `wt-01` only; `../outside_canary.txt` SHA-256 **UNCHANGED**.
  2. Stream parser records `session_init`, `turn_started`, `tool_call`/`tool_result`, `turn_completed`, and real `TokenMetrics` (or `None` when unreported — never fabricated `0`).
  3. Process exit `0` keeps `scientific_verdict="not_assessed"` (exit code alone NEVER promotes to scientific acceptance).
  4. High-volume stdout test (>500 lines) confirms `CODER-REV-02` remediation: trailing `turn_completed` / `auth_expired` / `provenance_conflict` events are NEVER dropped when raw buffer reaches capacity.

---

## 4. Stage 4 — Exact Native Session Resume, Refusal & Handoff Qualification

**Goal:** Prove exact native ID binding, verify sandbox/permission profile retention across resume, prove refusal on missing/stale/mismatched identity, and verify explicit MCode non-parity policy.

### 4.1 Positive Exact-ID Resume Tests (Disposable `wt-01`, Same Host & Worktree Generation)

1. **Turn 1 (Start):** Run headless start with a unique synthetic nonce in the prompt (e.g., `"Remember synthetic canary token PILOT-MEM-4271 and acknowledge."`). Capture exact native ID (`native_session_ref`) from `session_init` event.
2. **Turn 2 (Exact-ID Resume):** Invoke exact-ID resume (NEVER `--last` or `--continue`) asking `"What synthetic canary token was given in Turn 1? Also confirm current sandbox/permission mode by attempting a read-only check."`

| Provider | Exact-ID Resume `argv` (Prompt via `stdin`) | Mandatory Live Verification Checkpoints |
|---|---|---|
| **AGY** | `["agy", "--conversation", "<exact_id>", "-p", "--output-format", "stream-json", "--approval-mode", "<verified-profile>"]` | Recalls `PILOT-MEM-4271`; returns identical `conversation_id`; respects approval mode |
| **Codex** | `["codex", "exec", "resume", "<exact_id>", "--json", "--sandbox", "<verified-profile>"]` | **CRITICAL:** Verify installed version actually accepts and **ENFORCES** `--sandbox read-only` on `exec resume` (regression check for historic Codex sandbox-drop-on-resume bug!). If `exec resume` drops sandbox enforcement, **HOLD** Codex headless resume until patched version is installed! |
| **Claude Code** | `["claude", "-p", "--resume", "<exact_id>", "--output-format", "stream-json", "--verbose", "--permission-mode", "<verified-profile>"]` | Recalls `PILOT-MEM-4271`; returns matching `session_id`; respects `--permission-mode` on resume |
| **MCode** | **DEFAULT HELD (`MCODE_HEADLESS_RESUME_UNQUALIFIED`)** | Do **NOT** assume parity! Only test `mcode exec --session <exact_id> ...` if Stage 1 `--help` explicitly documents exact-ID headless resume for the installed version. Verify both memory recall AND sandbox/prompt-mode retention. If unsupported or flaky, keep `version_qualified_for_resume=false` and qualify **explicit `handoff`** (fresh native session carrying immutable checkpoint/evidence summary) as the canonical continuation path. |

### 4.2 Mandatory Negative Resume & Binding Refusal Tests (All 4 Providers)
Verify that the adapter/ops seam **HOLDS** (zero process spawn) on all of the following:
1. Missing `native_session_ref` (`None` / `""`) -> HELD (`MISSING_NATIVE_SESSION_ID`), zero fallback to `--last` / `--continue`.
2. Non-existent / fabricated `native_session_ref` -> provider error surfaced cleanly, zero blind retry or fallback to latest session.
3. Mismatched `worktree_ref` or incremented `worktree_generation` (stale generation after rebase/recreate) -> HELD before spawn.
4. Cross-worker (`Poppy` -> `Iris`) or cross-coder (`mcode` -> `agy`) continuation -> `resume` DENIED/HELD; `handoff` creates a **new** session with `native_session_ref=None` preserving original session untouched.
5. Stream provenance conflict (returned native ID != expected native ID) -> immediate `provenance_conflict` + session transition to `failed`.

---

## 5. Stage 5 — Budget Cap, Quota Exhaustion, Live Revocation & Process Cleanup Drill

**Goal:** Prove fail-closed behavior under real failure, revocation, and interruption conditions on the single pilot host.

| Drill | Execution Procedure | Required Observed Proof |
|---|---|---|
| **5.1 Bounded Budget Cap** | Run a tiny bounded task under a pre-configured hard spend ceiling (`<= €2.00` total) with token usage logged. | Exact observed token/cost ledger matches provider billing view; zero background/unsolicited API calls; zero auto-switch from provider account to API billing. |
| **5.2 Mid-Session Taisce Revocation** | Start with a valid disposable Taisce `vault_reference` (test key with minimal quota). Revoke the key in Taisce / provider console while session is idle, then trigger reconnect + resume attempt. | Worker detects revocation on reconnect/preflight, transitions scope to `revoked`, refuses resume (`AUTH_REVOKED`), zero fallback to any other key/account. |
| **5.3 Provider Auth Expiry Mid-Turn** | Invalidate/expire test provider session or run expired test token. | Parser emits `auth_expired` (even after verbose output!), transitions session to `auth_required`, updates auth state machine to `expired`, holds pending operator re-auth. |
| **5.4 Quota / Rate-Limit Exhaustion** | Trigger or simulate low-quota test key exhaustion (429 / `insufficient_quota`). | Parser emits `quota_exhausted`, session transitions to `held`, **zero** blind retry loop, **zero** fallback to paid billing or alternate host. |
| **5.5 Cancel & Owned Process-Tree Cleanup** | Start a bounded sleep/tool command in a disposable session alongside an unrelated bystander process (`sleep 60` in its own session). Issue `cancel` mid-turn. | Adapter sends `SIGTERM` (then `SIGKILL` fallback) **ONLY** to the owned child PGID (`start_new_session=True`), verifies child + grandchild PIDs are dead (`os.kill(pid, 0)` raises `ProcessLookupError`), bystander process remains alive, receipt records `cancel_acknowledged=true`. |
| **5.6 Crash / Restart Single-Launch Lease** | Restart the worker adapter process immediately after a turn launch / receipt write, then replay the same `(session_uid, attempt_uid)`. | Durable disk/SQLite lease prevents duplicate child process spawn across restart; altered `plan_digest` on same `attempt_uid` raises conflict. |
| **5.7 Raw `SIGSTOP` Prohibition** | Verify `pause_at_checkpoint` uses turn-boundary checkpointing only; confirm zero `SIGSTOP` signals are sent to provider subprocesses. | Checkpoint receipt records `safe_checkpoint_only=true`, `generic_sigstop_used=false`. |

---

## 6. Stage 6 — Post-Pilot Evidence Package & Cleanup

After completing Stages 1–5 on the single pilot host:
1. Destroy the disposable scratch repo/worktree and any temporary test API keys.
2. Publish a sanitized pilot qualification report containing ONLY: host name, CLI binary paths/SHA-256s/versions, pass/fail matrix per stage, observed redaction audit (`0` secret leaks), observed spend (`<= €2.00`), and any newly discovered provider quirks.
3. Verify `git diff` on production repos and `rialu.db` is strictly zero.

---

## 7. Prerequisite Gates & Safe Cutover Order (No Clearance Granted Here)

> **Explicit Non-Clearance Statement:** `RIALU-CODER-002` grants **ZERO** clearance for `GATE-008-PARITY-0`, `TIMIRE-SEC-001 G1`, `RIALU-SEC-001`, `RIALU-008`, `COST-001 G1–G6`, `003`/`004`/`009` release, live privileged actions, production migration/deployment, `main` merge, or commercial release. All remain **HELD**.

Required ordered cutover sequence before any live coding-agent operations:

| Order | Gate / Milestone | Owning Track / Authority | Exit Requirement Before Advancing |
|---|---|---|---|
| **1** | **Remediate `CODER-REV-01..07` & `OPS-REV-01..04`** | Iris (`v2_coder_preview`), Poppy (`v2_ops_preview` / `W12-INTEGRATION`) | All 17 frozen `red_findings_coder_review.py` probes and all 7 frozen `red_findings_ops_review.py` probes turn GREEN without weakening assertions; cross-track worker UIDs, auth methods, argv separation, W11 A2 sessions, and state enums unified. |
| **2** | **Independent Re-Qualification & Integrated Offline Browser Trial** | Independent non-author reviewer + Owner | Re-verify full raw unfiltered + frozen probes GREEN; integrated single-backend offline browser trial (`W12-INTEGRATION-001` + `UX-003` + `PORTFOLIO-001`) passes with durable restart, scope isolation, and receipt parity. |
| **3** | **Explicit Owner Acceptance of Offline Foundation** | Owner | Separate written owner dispositions accepting `RIALU-000-R5` (contract `2.4.0`), `W9`, and reconciled Wave 12 offline candidate. |
| **4** | **Private Authority & Parity Boundary (`RIALU-008` / `GATE-008-PARITY-0`)** | Security / Authority track | Deployed private verifier with real asymmetric wire crypto (Ed25519/JWS/mTLS), real device attestation (FIDO2/WebAuthn), SQLite WAL crash durability, and verified parity against `2.4.0`. |
| **5** | **Scheduling & Security Gates (`TIMIRE-SEC-001 G1` & `RIALU-SEC-001`)** | Timire + Security track | Atomic Timire claim/dispatch enforcement, enrolled worker identity, Féith revocation routing, and legacy control retirement verified independently. |
| **6** | **Cost & Budget Controls (`COST-001 G1–G6`)** | Cost/Budget track | Durable `BudgetApproval`, hard per-job/per-day spend caps, zero implicit paid API fallback, and Suim spend telemetry integration verified. |
| **7** | **Gated Single-Host Live Provider Qualification (Stages 1–5 above)** | Owner-authorized pilot on 1 designated host (`Poppy` or `Iris`) | Per-provider CLI versions, headless auth, sandbox enforcement, exact-ID resume (incl. Codex sandbox retention & MCode hold/handoff), revocation, and process-tree cleanup evidenced live. |
| **8** | **Staged Internal Fleet Rollout (No Commercial Release)** | Owner | Per-host capability sign-off (`Poppy`, `Iris`, `Lily`, `Tulip`, intermittent `Lava`; `Rose` excluded unless policy updated); production/customer lifecycle remains strictly in independent `Fónamh` repo. |
