# RIALU-CODER-001 — Offline Headless Coder Adapters, Session Lifecycle, and Authentication Qualification Report

- **Brief:** `briefs/RIALU-CODER-001.md`
- **Date (UTC):** `2027-01-01`
- **Verdict:** `PASS_ENGINEERING_BOUNDED` *(qualified synthetic offline contract only)*
- **Owner Review:** `PENDING` *(no automatic release, no live pilot, no production wiring)*
- **Real Provider / Live Pilot Execution:** `NOT_RUN` *(real vendor binaries intentionally not invoked or exposed)*

---

## 1. Gate Summary & Pinned Provenance

| Gate | Status | Evidence Summary |
|---|---|---|
| **G0 — Evidence & Boundaries** | **PASS** | Host `Iris` (CPU-only: `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`, DB env vars unset), branch `research/rialu-coder-001`, registration SHA `5419be9935489b9d909f0fa07cc7dc511cc60ac0` (tree `bbd43689289c2631b0d0c44f7199c30b78fd45f5`), all 11 worktrees verified clean, 1.4T disk / 97Gi RAM headroom, read-only inspection of PRD 003/004/008/009, R5 report, W9 report, Firstlight flowers, Timire, Teas/Tomhas, and Taisce. No Faire dependency; no R5/W9 merge. |
| **G1 — Vendor-Neutral Adapter, Planner, Parser & Fake Harness** | **PASS** | Stdlib-only `v2_coder_preview/` implementing immutable capability manifest (`manifest_sha256`: `e600803557099ec66ee20e5cc39dd36d65298452372c5dd8cae2e9a80a7731be`), explicit Auto vs user selection with all 7 exclusion categories, argv-separated command plans (no shell interpolation, no bypass or approval-lowering flags), normalized NDJSON event parser with provenance/token metrics/redaction/bounded buffers, immutable session identity/generation lifecycle, and sandbox-only allowlisted `FakeBinaryExecutor`. |
| **G2 — Authentication & Adversarial Qualification** | **PASS** | Worker-local `(worker_uid, coder, account_ref)` auth state machine (`unverified`, `required`, `challenge_pending`, `verified_demo`, `expired`, `revoked`, `failed`), Taisce scoped reference stub (no raw secrets), auth-is-not-authority gate (`authority_conferred=0`), challenge expiry/replay/scope-mismatch, offline/reconnect, Taisce outage, untrusted output & sentinel redaction, owned child-process-group cleanup, single-launch retry guard, MCode unqualified headless resume hold, and backend/UI JSON conformance vectors. Baseline `477/477` + new `32/32` = `509/509` raw unfiltered PASS. |
| **G3 — Publish & Stop** | **PASS** | Writes strictly confined to `v2_coder_preview/`, `tests/coder_preview/`, `reports/v2/RIALU-CODER-001/`, and `briefs/RIALU-CODER-001.md` status (`done`). Zero post-test source drift from pinned tested implementation commit `67a5174df38af0813c9ac08ddd1f715235b27cde` (tree `ae67a1ec92011fc1746dcc1694d29222e64fb190`). |

### Pinned Git References (Verified Read-Only)

| Reference | Commit SHA | Tree / Notes |
|---|---|---|
| Wave 11 Registration (`research/rialu-coder-001` base) | `5419be9935489b9d909f0fa07cc7dc511cc60ac0` | Tree `bbd43689289c2631b0d0c44f7199c30b78fd45f5` |
| Wave 10 Registration Base | `6c25ffe8a7b2952a6db50dd522d47a268be8f05c` | Verified local commit |
| Tested Implementation Commit (this branch) | `67a5174df38af0813c9ac08ddd1f715235b27cde` | Tree `ae67a1ec92011fc1746dcc1694d29222e64fb190` (0 post-test source drift) |
| R5 Independent Review Report (read-only ref) | `f2342258a2629da31f3c737b74b02c583aa952c5` | Reviewed `b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc` (contract `2.4.0`), owner acceptance `PENDING` |
| W9 Integration Report (read-only ref) | `434be95f833526407f2ec0fe7a8ddd10cf254e94` | Tested `c39bd418765a274297e791a80ddbb9e7cb4a64e1` (tree `1832a4e6765308c3ea685d64dc868a56e70c6d68`) |
| Firstlight Fleet Floral Identities (read-only) | `a9a894f71edb7106581f4c74410fa154482c9919` | `hosts/common/.config/garden/flowers` (`daisy 🌼`, `iris 🪻`, `rose 🌹`, `lava 🌋`, `lily 🪷`, `poppy 🌺`, `tulip 🌷`) |
| Timire Contract Reference (read-only) | `641790cb47ca0252de1ffdc5ffb53760a01a2454` | Queue, placement/ranking, atomic claim & dispatch |
| Taisce Contract Reference (read-only) | `d819a38194ac4229706ce76a585796b4dce80365` | Encrypted vault & scoped credential reference custody |
| Teas Contract Reference (read-only) | `2af1679a0512a7802807f9f4ec704b4d754d9f00` | Fleet thermal/load telemetry |

---

## 2. Component Ownership Boundaries (No Faire Dependency)

| Component | Owns | Explicitly Does NOT Own |
|---|---|---|
| **Rialú** | Intent capture, portfolio/evidence reconciliation, owner dispositions/proposals (non-authoritative hosted surface; separate private authority boundary once R5/008 accepted) | Queue claims, direct worker execution, credential custody, browser-side security boundary, Faire runtime dependency |
| **Timire** | Workload scheduling, placement ranking (PRD §11), atomic claim & dispatch | Owner decision authority, credential custody |
| **Worker Local Adapter** | Per-host capability/version reporting, shell-free `argv` planning, process isolation & owned-tree cleanup, NDJSON event parsing, worker-local auth verification | Authority grant minting, silent cross-worker/credential fallback, automatic paid billing |
| **Taisce** | Encrypted credential custody, scoped credential reference issuance & revocation audit | Job execution authority, returning raw secrets to UI/logs/Git |
| **Teas / Tomhas / Firstlight** | Thermal/load telemetry, chat-context observation, canonical floral identities | Quota policy inference from CPU load, authority grants |

---

## 3. Official Provider Documentation Provenance

> **Strict offline rule:** No real vendor binary (`agy`, `codex`, `claude`, `mcode`), local credential store, config file, or provider session was invoked or read. Installed CLI versions on Iris and fleet hosts remain explicitly **`unknown` / unqualified**.

| Provider | Official Docs URL | Retrieved (UTC) | Documented Version / Notes | Local Installed CLI Status |
|---|---|---|---|---|
| **AGY** (Google Antigravity) | `https://antigravity.google/docs/install/` | `2027-01-01` | Public docs (`-p`, `--output-format stream-json`, `--conversation <id>`, `agy login --no-browser`, `agy login --status`) | `unknown` (unqualified; `NOT_RUN`) |
| **Codex** (OpenAI) | `https://learn.chatgpt.com/docs/auth` | `2027-01-01` | Public docs (`codex exec --json --sandbox read-only\|workspace-write`, `codex exec resume <id>`, `codex login --device-auth`, `codex login status`) | `unknown` (unqualified; `NOT_RUN`) |
| **Claude Code** (Anthropic) | `https://code.claude.com/docs/en/cli-reference` | `2027-01-01` | Public docs (`claude -p --output-format stream-json --verbose`, `--resume <id>`, `--permission-mode plan\|default\|acceptEdits`, `claude auth login`, `claude auth status`). Firstlight `daisy.npm.txt` lists `@anthropic-ai/claude-code` unpinned; Iris has no npm manifest. | `unknown` (unqualified; `NOT_RUN`) |
| **MCode** (MiniMax) | `https://code.minimax.io/docs/cli/quick-start` | `2027-01-01` | Public docs (`mcode exec`, `--output-format text\|json\|stream-json`, `--cwd`, `--prompt-mode` from v0.4.7, `mcode login --region global`). Headless exact-ID resume and non-interactive status route remain **unqualified** (no assumed parity). | `unknown` (unqualified; `NOT_RUN`) |

---

## 4. Per-Provider Capability, Auth, Permission & Resume Matrix

Every capability separates **Documented** vs **Fake-Verified (synthetic sandbox)** vs **Real Qualification (`NOT_RUN`)**:

| Provider | Headless Start (`argv` separated from `stdin` prompt) | Permission Profiles (`read_only_review` / `standard_coding`) | Forbidden Bypass / Unsafe Flags | Exact-ID Headless Resume | Auth Method & Status Route | Fake-Verified | Real Qualification |
|---|---|---|---|---|---|---|---|
| **AGY** | `agy -p --output-format stream-json` | `--approval-mode read-only` / `--approval-mode workspace-write` | `--dangerously-skip-permissions`, `--yolo`, `--auto-approve`, `--full-auto`, `--last`, `--continue` | `agy --conversation <exact_id> -p --output-format stream-json` *(Documented: supported)* | `agy login --no-browser` / `agy login --status` or Taisce ref *(remote TTL/JSON schema unknown locally)* | **YES** (start, resume, cancel, handoff, redaction) | **`NOT_RUN`** |
| **Codex** | `codex exec --json` | `--sandbox read-only` / `--sandbox workspace-write` | `danger-full-access`, `--full-auto`, `--ask-for-approval=never`, `--last`, `--continue` | `codex exec resume <exact_id> --json` *(Documented: supported; sandbox persistence must be version-verified live)* | `codex login --device-auth` / `codex login status` (provider account policy required) or Taisce ref *(no auto-switch to API billing)* | **YES** (start, resume, cancel, handoff, holds) | **`NOT_RUN`** |
| **Claude Code** | `claude -p --output-format stream-json --verbose` (`--verbose` mandatory) | `--permission-mode plan` / `--permission-mode acceptEdits` | `bypassPermissions`, `dontAsk`, `--dangerously-skip-permissions`, `--continue`, `-c` | `claude -p --resume <exact_id> --output-format stream-json --verbose` *(Documented: supported)* | `claude auth login` / `claude auth status` (remote headless callback unqualified locally; qualified terminal callback or Taisce ref) | **YES** (start, resume, cancel, handoff, vault ref) | **`NOT_RUN`** |
| **MCode** | `mcode exec --output-format stream-json --cwd <wt>` | `--prompt-mode coding --sandbox read-only` / `--prompt-mode coding` | `--dangerously-skip-permissions`, `--yolo`, `--last`, `--continue`, `--region=cn-auto-fallback` | **HELD (`MCODE_HEADLESS_RESUME_UNQUALIFIED`)** unless exact installed version explicitly qualified; recommends **explicit `handoff`** (new native session with evidence lineage) or qualified interactive adapter | `mcode login --region global`; interactive `/status` documented; headless status probe & remote SSH callback **unqualified locally** | **YES** for start, cancel, handoff, and **HELD** resume refusal; **NO** for headless resume | **`NOT_RUN`** |

---

## 5. Verification Results (CPU-Only Isolated Environment)

Environment: `env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`  
Runtime: `/usr/bin/python3` (`3.12.3`) and `/tmp/rialu-001-r2-venv/bin/python` (`Python 3.12.3`, `pytest 9.2.0`).

| Check | Target / Commit | Command | Result |
|---|---|---|---|
| **Baseline on Registration** | `5419be9935489b9d909f0fa07cc7dc511cc60ac0` | `pytest tests/ -q` | **477 passed, 0 failed, 0 skipped** (`12` pre-existing warnings, `17.20s`) |
| **Stdlib-Only Import Check** | `67a5174df38af0813c9ac08ddd1f715235b27cde` | `/usr/bin/python3 -I -c "import v2_coder_preview ..."` | **PASS** (`ops-preview/0.1`, zero FastAPI/v1 DB imports) |
| **New `coder_preview` Suite** | `67a5174df38af0813c9ac08ddd1f715235b27cde` | `pytest tests/coder_preview/ -v` | **32 passed, 0 failed, 0 skipped** (`0.83s`, `0` new warnings) |
| **Scoped Coverage (`v2_coder_preview`)** | `67a5174df38af0813c9ac08ddd1f715235b27cde` | `pytest tests/coder_preview/ --cov=v2_coder_preview` | **89%** (`1,757` statements, `189` missed; `__init__` 100%, `vectors` 100%, `manifest` 96%, `parser` 93%, `redaction` 93%, `planner` 90%, `auth` 89%, `fake_executor` 84%, `sessions` 84%) |
| **Full Unfiltered Suite** | `67a5174df38af0813c9ac08ddd1f715235b27cde` (tree `ae67a1ec92011fc1746dcc1694d29222e64fb190`) | `pytest tests/ -q` | **509 passed, 0 failed, 0 skipped** (`477` baseline + `32` new; `12` pre-existing warnings, `20.47s`) |

### Deliverables in This Directory
- [report.md](report.md) — This report
- [summary.json](summary.json) — Machine-readable gate, test, and provenance summary
- [capability-manifest.json](capability-manifest.json) — Immutable provider capability manifest (`sha256: e600803557099ec66ee20e5cc39dd36d65298452372c5dd8cae2e9a80a7731be`)
- [conformance-vectors.json](conformance-vectors.json) — Wave 11 backend/UI JSON conformance vectors and fake NDJSON event fixtures
- [test-manifest.txt](test-manifest.txt) — Exact collected nodeids for all 32 new tests

---

## 6. Remaining Live Pilot Checklist (NOT Executed Here)

Before any real coding-agent execution or live pilot may be considered, **all** of the following independent gates must be cleared:

1. **Owner Acceptance:** Explicit owner acceptance of `RIALU-CODER-001`, `RIALU-000-R5` (contract `2.4.0`), `RIALU-OPS-001`, and `RIALU-006-UX-002`.
2. **Independent Non-Author Review:** Fresh independent security & code review of the adapter, planner, auth state machine, and process isolation boundaries (no self-certification).
3. **RIALU-008 & Timire Gates:** Completed private control boundary (`RIALU-008`), `TIMIRE-SEC-001 G1`, atomic Timire claim enforcement, and enrolled device confirmation.
4. **Secret-Safe Local Actor:** Verified host-local worker daemon executing strictly inside scoped worktree sandboxes with zero raw secrets crossing into hosted Rialú, UI, logs, or Git.
5. **Small Explicit Budget:** Independently approved, bounded EUR/token budget approval (`BudgetApproval`) for any paid API reference; zero implicit paid fallback.
6. **Real Login & Installed CLI Verification:** Per-host qualification of exact installed CLI versions, exact approval/sandbox flags (including Codex resume sandbox retention, Claude remote headless callback, and MCode headless resume & status routes) on one designated test box.
7. **Revocation & Recovery Drill:** Live verification of Taisce credential revocation, provider session expiry mid-turn, worker disconnect/reconnect re-check, emergency stop, and owned process-group cleanup.

---

## 7. Known Limitations, Rollback & Decisions Needed

- **Limitations:** Strictly offline synthetic qualification using temporary-sandbox Python fake scripts. No real vendor CLI binaries, OAuth flows, Taisce vault servers, Timire dispatchers, or network endpoints were exercised.
- **Rollback:** Completely additive and isolated (`v2_coder_preview/`, `tests/coder_preview/`, `reports/v2/RIALU-CODER-001/`, single status line in `briefs/RIALU-CODER-001.md`). Zero v1 runtime routes, v2 schema tables, migration checksums, or existing tests were modified; reverting branch commits restores registration state identically.
- **Decisions Needed:** Owner disposition (`ACCEPTED` / `REVISION_REQUESTED`) on the Wave 11 coder adapter contract, confirmation of the MCode unqualified-resume hold policy, and authorization of a future integration + independent review brief.
