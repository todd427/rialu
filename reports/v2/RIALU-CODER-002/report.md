# RIALU-CODER-002 — Independent Coder & Operational Boundary Qualification Report

- **Brief:** [briefs/RIALU-CODER-002.md](../../../briefs/RIALU-CODER-002.md) (`Status: done`)
- **Authority & Plan:** [docs/v2/wave12-execution.md](../../../docs/v2/wave12-execution.md); [docs/v2/wave11-operations-contract.md](../../../docs/v2/wave11-operations-contract.md)
- **Date (UTC):** `2027-01-02`
- **Reviewer Identity & Independence:** Fresh independent non-author AGY session on host `lily` (`Linux x86_64`, CPU-only `CUDA_VISIBLE_DEVICES=""`, `TZ=UTC`, `RIALU_TEST=1`, `RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB`/`RIALU_OPS_PREVIEW_DB` unset, 1.6T free disk, 51Gi available RAM, isolated worktree `/home/Projects/rialu-wt-coder-002`, branch `research/rialu-coder-002`). Zero authorship of `RIALU-CODER-001` (Iris) or `RIALU-OPS-001` (Poppy); zero corrective edits to implementation source, contracts, schema, or author tests; zero real vendor binaries, accounts, credentials, or live calls invoked.
- **Review Execution Gate Statuses:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS`
- **Independent Review Verdict:** **`REVISION_REQUIRED`** *(offline synthetic qualification boundary; owner acceptance withheld pending surgical remediation of `CODER-REV-01..07` and `OPS-REV-01..04`)*
- **Live Security / Pilot / Release Clearance:** **`NONE / HELD`** *(no clearance for `GATE-008-PARITY-0`, `TIMIRE-SEC-001 G1`, `RIALU-SEC-001`, `RIALU-008`, `COST-001 G1–G6`, `003`/`004`/`009`, live provider invocation, migration/deploy, `main` merge, or commercial release)*
- **Companion Deliverables:** [finding-matrix.md](finding-matrix.md) · [live-provider-qualification-procedure.md](live-provider-qualification-procedure.md) · [summary.json](summary.json) · [test-manifest.txt](test-manifest.txt)

---

## 1. Executive Verdict & Rationale

Independent non-author qualification of pinned **`RIALU-CODER-001`** (`67a5174df38af0813c9ac08ddd1f715235b27cde` / report tip `6246caf95f7987c25b7c24ea2aafbc0779e456f7`) and cross-track boundary verification against pinned **`RIALU-OPS-001`** (`0c56f1f249a8ca244703229201eb8c8c1a2ab529` / report tip `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64`, reproduced in an isolated detached worktree) yields **`REVISION_REQUIRED`**.

### What Holds Strongly (Verified Independently)
- **Offline baseline & process isolation fundamentals:** Pure stdlib `v2_coder_preview/` with zero v1 DB/FastAPI side effects, zero Faire dependency, immutable manifest provenance (`real_execution_exposed=False`, `real_qualification="NOT_RUN"`, `installed_version="unknown"`), `shell=False`, allowlist-only fake execution with SHA-256 tamper checks and symlink-escape rejection, owned process-group (`start_new_session=True`) multi-level child-tree cleanup without touching unrelated bystander sessions, strict MCode unqualified headless resume hold (`MCODE_HEADLESS_RESUME_UNQUALIFIED`), and `auth_is_not_authority` (`authority_conferred=0`, `dispatch_performed=False`).
- **OPS-001 SQLite transactional core:** Restricted canary isolation across all surfaces, `BEGIN IMMEDIATE` serialization under 8-thread concurrent double-submit storms, exact idempotent receipt replay across simulated HTTP server restart (`reuse_existing_db=True`), atomic follow-on intent rollback on fault injection (`before_follow_on_linkage` and `after_follow_on_linkage`), scientific acceptance blocks on failed/blocked/withheld/unverified briefs, DEC-001 proposal-only records, and all 6 external-execution sentinels.

### Why `REVISION_REQUIRED` (Blocking Findings — All Proven with Frozen RED Probes)
- **`v2_coder_preview` (CODER-001, owned by Iris) — 2 High, 5 Medium (`17` frozen RED probes):**
  1. **`CODER-REV-01` (High):** `planner.py:_validate_extra_flags()` permits `=value` overrides (`--sandbox=workspace-write`, `--permission-mode=acceptEdits`, `--approval-mode=workspace-write`), split-token approval-off (`--ask-for-approval`, `never`), and unallowlisted session/worktree hijack flags (`--resume`, `--cwd`) on `read_only_review` plans (`eligible=True`).
  2. **`CODER-REV-02` (High):** `parser.py` drops all stdout/stderr lines once `BoundedBuffer` fills (`500` lines / `64 KiB`) *before* JSON parsing — silently losing trailing security-critical control events (`provenance_conflict`, `auth_expired`, `quota_exhausted`, `permission_prompt`, `turn_completed`).
  3. **`CODER-REV-03` (Medium):** Path traversal (`wt/../../../etc`) passes `_SAFE_OPAQUE_ID_RE` into MCode `--cwd`; `sessions.py` omits `target_worktree_ref`/`target_account_ref`/`cancel_acknowledged`/`mcode_explicit_resume_qualified_version` from idempotency `payload_digest`; `resume` ignores `target_worktree_ref` mismatches and lacks `expected_generation` verification.
  4. **`CODER-REV-04` (Medium):** `run_demo_turn_with_fake_executor()` lacks pre-launch auth/state/plan-identity binding checks; `FakeBinaryExecutor` tracks attempt leases only in RAM (restarted executor launches duplicate child; altered `plan_digest` on reused `attempt_uid` is not rejected).
  5. **`CODER-REV-05` (Medium):** `auth.py` mutates an active `verified_demo` scope to `failed` (`revision += 1`) on `status="denied"` requests (violating Wave 12 *"no state change on denied"*); raw secrets in `account_ref` leak unredacted into `audit_log`; `redaction.py` misses `Authorization: Basic`, `Cookie:`/`Set-Cookie:` headers, and `https://user:pass@host` URL userinfo.
  6. **`CODER-REV-06` (Medium):** Seven concrete cross-track contract divergences between `CODER-001` and `OPS-001` (worker UID format, `vault_reference` support on `agy`/`mcode`, `argv` prompt separation, terminal uncertain state enum, W11 A2 `sessions` vs `simulated_sessions` + missing `capabilities`, and incompatible `/auth-intents` & `/session-intents` schemas).
  7. **`CODER-REV-07` (Medium):** `fake_executor.py` buffers unbounded unredacted output in RAM and parses only post-exit (hanging `permission_prompt` turns into `timed_out`/`unknown_uncertain`); `auth.py:on_worker_reconnect()` assumes `provider_account` stays `verified_demo` without requiring a local status re-probe.
- **`v2_ops_preview` (OPS-001, owned by Poppy) — 1 High, 2 Medium, 1 Low (`7` frozen RED probes):**
  1. **`OPS-REV-01` (High):** `backend.py:422-427` only blocks `accept_bounded` for hosted `assistant`, allowing `assistant` (`can_record_demo_decision=False`) to execute `reopen` (overriding owner acceptance), `decline`, and `retain_block` (suppressing operator `attention_count`) — violating Wave 11 *"Hosted assistant may propose only"*.
  2. **`OPS-REV-02` (Medium):** `ledger.py` `list_decision_events()`, `list_work_intents()`, and `list_session_intents()` filter by `allowed_classifications` only and omit `allowed_programme_uids`, leaking cross-programme `public_safe` records to `viewer`.
  3. **`OPS-REV-03` (Medium):** `adapter_seam.py:stage_safe_argv()` places raw `instruction` directly into `argv`, uses a 6-flag blocklist that admits `--full-auto` and `native_session_ref="--last"`, and drops `--sandbox`/`--permission-mode`/`--output-format stream-json --verbose` on resume/start.
  4. **`OPS-REV-04` (Low):** `expected_generation=True` coerces via `int(True) == 1` in `handle_post_session_intent()`; cross-actor `save_draft()` returns `201` on 0-row no-op.

See [finding-matrix.md](finding-matrix.md) for exact file:line citations, reproducers, and owning remediation actions.

---

## 2. G0 — Pinned Provenance, Ancestry & W11 A1–A3 Conformance

| Pinned Reference | Commit SHA | Verified Tree / Role | Drift Status |
|---|---|---|---|
| **Wave 12 Registration (`origin/dev/v2.0-wave12-spec`)** | `a16c8267f136d8531f6ec63bb149ac4e01a37402` | Tree `a8a77a29b344f2c9bd6e8c4764a757f2129a6155` | Exact base of `research/rialu-coder-002` |
| **CODER-001 Report Tip (merged `--no-ff` at `ba060e71`)** | `6246caf95f7987c25b7c24ea2aafbc0779e456f7` | Tree `ae3a75c22ac516d2a6ec9b8f511244a2238a75ff` | `0` conflicts; report-only vs tested |
| **CODER-001 Tested Implementation** | `67a5174df38af0813c9ac08ddd1f715235b27cde` | Tree `ae67a1ec92011fc1746dcc1694d29222e64fb190` | **Zero source/test drift** (`v2_coder_preview/`, `tests/coder_preview/` byte-identical) |
| **OPS-001 Report Tip (detached disposable inspection only)** | `db732d0c9b36adbe8906fa9f56bde5ce9cf28b64` | Tree `2945e73c0139c08a72d9c456a6a3f68f9a8d48cb` | Report-only vs tested; not merged into this branch |
| **OPS-001 Tested Implementation** | `0c56f1f249a8ca244703229201eb8c8c1a2ab529` | Tree `fb78f5517d8342d9f8cb64d3efbb85819e0eaa65` | Zero source/test drift verified |
| **R5 Independent Review Tip (read-only ref)** | `f2342258a2629da31f3c737b74b02c583aa952c5` | Reviewed `b04a10ef2b5ee789cce039df90c7b0e6aa26e0cc` (`2.4.0`) | Owner acceptance `PENDING`; not mounted |
| **W9 Integration Report Tip (read-only ref)** | `434be95f833526407f2ec0fe7a8ddd10cf254e94` | Tested `c39bd418765a274297e791a80ddbb9e7cb4a64e1` | Read-only ref; not merged |
| **Production-Source `main`** | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | Tree `4311ace2b8dad02d2782ac74134a71cb1a9455fa` | Untouched |
| **This Branch Tested Implementation Commit** | `b56424eb5d5a86f4f119b0bfa07e0c641ac164ac` | Tree `c0692a1da7f9cf56cfb9348c637341a6c3f4cdad` | Adds ONLY `tests/w12_coder_review/*`; zero post-test source/test drift |

### Wave 11 A1–A3 Conformance Assessment
- **A1 (Reopen append-only event):** Implemented in `OPS-001` (`disposition="reopen"` writes append-only `ops_preview_decision_events` row and restores attention), **FAILS authorization boundary** because hosted `assistant` is allowed to invoke `reopen` (`OPS-REV-01`).
- **A2 (Distinct `sessions` and `simulated_sessions`):** Implemented in `OPS-001` (`simulated_mixed_into_real: false`); **NOT IMPLEMENTED** in `CODER-001` conformance vectors (`sessions_projection` flat list without `capabilities`, `CODER-REV-06`).
- **A3 (Atomic follow-on linked intent):** **PASSES** in `OPS-001` — independently verified transactional rollback at `before_follow_on_linkage` and `after_follow_on_linkage`, durable receipt + linked `work_intent` persistence across HTTP server restart, and attention suppression strictly contingent on `linked_intent_uid`.

---

## 3. G1 & G2 — Independent Reproduction, Coverage & Test Accounting

Environment: `env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`  
Runtime: Isolated disposable venv (`Python 3.12.3`, `pytest 9.2.0`, `coverage`).

| Suite / Check | Target | Collected | Passed | Failed | Skipped | Notes |
|---|---|---|---|---|---|---|
| **G1 Raw Unfiltered Reproduction (pre-review tests)** | Merged `ba060e71` (`67a5174d` source) | `509` | **`509`** | `0` | `0` | Exact reproduction of CODER-001 (`477` baseline + `32` `coder_preview`); `12` pre-existing warnings (`22.91s`) |
| **G1 CODER-001 Scoped Coverage** | `tests/coder_preview/` | `32` | **`32`** | `0` | `0` | `89%` stmt (`1757` stmts, `189` miss) / `87%` branch (`514` branches, `101` partial) |
| **G1 Detached OPS-001 Scoped Reproduction** | Detached `db732d0c` (`0c56f1f2` source) | `30` | **`30`** | `0` | `0` | Exact reproduction of OPS-001 preview suite (`3.85s`) |
| **G2 New Auto-Collected Independent GREEN Suite** | `tests/w12_coder_review/test_coder_independent_regression.py` | `7` | **`7`** | `0` | `0` | Positive invariants across manifest, argv, auth, sessions, multi-level cleanup, parser, exit-0 semantics |
| **G2 Full Raw Unfiltered Suite (Pinned Tested Commit `b56424eb`)** | `pytest -q` (entire repo) | `516` | **`516`** | `0` | `0` | `509` + `7` new auto-collected green; `12` pre-existing warnings (`20.41s`); `0` source/author-test edits |
| **G2 Combined Scoped Coverage (`32` + `7`)** | `v2_coder_preview/` | `39` | **`39`** | `0` | `0` | `90%` combined (`1757` stmts, `144` miss; `514` branches, `82` partial) |
| **G2 Frozen CODER RED Probes (Explicit)** | `tests/w12_coder_review/red_findings_coder_review.py` | `17` | `0` | **`17`** | `0` | **17/17 RED** — proves `CODER-REV-01..07` reproducibly without hiding defects |
| **G2 Independent OPS Ledger GREEN Verification (Explicit, Detached OPS)** | `tests/w12_coder_review/ops_ledger_green_verification.py` | `4` | **`4`** | `0` | `0` | Proves canary isolation, 8-thread CAS race, atomic rollback + HTTP restart durability, A1/A2/sentinels |
| **G2 Frozen OPS + Cross-Track RED Probes (Explicit, Detached OPS)** | `tests/w12_coder_review/red_findings_ops_review.py` | `7` | `0` | **`7`** | `0` | **7/7 RED** — proves `OPS-REV-01..04` and `CODER-REV-06` cross-track divergences |

---

## 4. Offline-Prepared Live Provider Qualification & Cutover Summary

Full copy-ready procedure and checklist are published in [live-provider-qualification-procedure.md](live-provider-qualification-procedure.md):
- **Zero live binaries or credentials invoked here (`NOT_RUN`).**
- Covers per-host read-only CLI version/SHA-256/`--help` discovery, headless authentication (`agy login --no-browser` / `--status`, `codex login --device-auth` / `login status`, `claude auth login` remote SSH callback / `auth status`, `mcode login --region global` + non-interactive status probe check, plus isolated Taisce `vault_reference` with zero implicit paid fallback), read-only vs workspace-write canaries, exact-ID resume (explicitly checking Codex resume sandbox-retention and holding MCode headless resume unless version-qualified), small explicit budget cap (`<= €2.00`), mid-turn revocation/expiry/quota drills, owned process-tree cleanup, and the 8-step safe cutover order keeping `GATE-008-PARITY-0`, `TIMIRE-SEC-001 G1`, `RIALU-SEC-001`, `RIALU-008`, and `COST-001 G1–G6` strictly held.

---

## 5. Stop-for-Owner Disposition

- **Recommended Owner Action:** Issue `REVISION_REQUIRED` disposition directing:
  - **Iris** to remediate `CODER-REV-01..05, 07` (and coordinate `CODER-REV-06`) in `v2_coder_preview/` until all `17` frozen probes in `tests/w12_coder_review/red_findings_coder_review.py` turn GREEN.
  - **Poppy** to remediate `OPS-REV-01..04` and unify cross-track contracts (`CODER-REV-06`) in `v2_ops_preview/` / `v2_ops_integration/` until all `7` frozen probes in `tests/w12_coder_review/red_findings_ops_review.py` turn GREEN.
- **No implementation repairs, live execution, deployment, or `main` merge performed.** Stopped for owner review.
