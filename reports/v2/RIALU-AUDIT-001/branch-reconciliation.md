# RIALU-AUDIT-001 — G0 Branch, Ref & Commercial Reconciliation

**Audit Date:** 2026-12-24  
**Execution Branch:** `research/rialu-audit-001` (rooted at `fd6522ad2e159dde22369f55580bbd8d0f72e3fe`)  
**Scope:** Read-only pinning of local/remote refs and worktrees across Rialú, Faire, and Timire. Zero merges, zero checkouts of active worktrees, zero mutations to sibling repositories.

---

## 1. Pinned Repository Baselines (Exact SHAs)

### 1.1 Rialú (`todd427/rialu`)

| Ref (Local / Remote) | Exact SHA | Commit Date (UTC/Offset) | Ahead/Behind `origin/main` | Ahead/Behind `origin/dev/v2.0` | Epistemic State |
| --- | --- | --- | --- | --- | --- |
| `refs/heads/main` (local) | `a110f14f89da6b5f539e4fec2c1255b75d662e84` | 2026-06-15 12:40:47 +0100 | 0 ahead / **50 behind** | 0 ahead / 57 behind | **Stale local checkout** (not fast-forwarded; do not mutate active worktree) |
| `refs/remotes/origin/main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | 2026-12-19 12:45:40 +0000 | 0 / 0 | 0 ahead / 7 behind | **Production baseline ref** (deployed status not live-verified in this read-only audit) |
| `refs/remotes/origin/dev/v2.0` | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | 2026-12-24 13:31:56 +0000 | 7 ahead / 0 behind | 0 / 0 | **v2 programme registration tip** (PRD v2, 000–010, COST-001, PROD-001, AUDIT-001, partial audit) |
| `refs/heads/research/rialu-audit-001` | `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` | 2026-12-24 13:31:56 +0000 | 7 ahead / 0 behind | 0 / 0 | **This audit branch** (clean isolated worktree) |
| `refs/remotes/origin/dev/v2.0-rialu-000` | `3439ae5c9df40600882784b0dfee4cf7d9f72713` | 2026-12-22 09:05:13 +0000 | 2 ahead / 0 behind | 1 ahead / 6 behind (base `a796add`) | **Implemented & tested (offline model only)**; owner review recorded `PARTIAL` -> spawned `RIALU-000-R1`; **not merged** |
| `refs/remotes/origin/dev/v2.0-rialu-000-r1-spec` & local `dev/v2.0-rialu-000-r1` | `41656eb7551982f2c670ab9eac8bd67f6fd98980` | 2026-12-22 17:19:53 +0000 | 3 ahead / 0 behind | 2 ahead / 6 behind (base `a796add`) | **Registered (`ready`)**; R1 execution pending/not yet completed; **not accepted/merged** |
| `refs/remotes/origin/commercial/readiness` | `e4b68e626d193bd706aa24e31e85b49cf8d66087` | 2026-12-24 19:28:41 +0000 | 8 ahead / 0 behind | 5 ahead / 4 behind (base `b7edaa8`) | **Registered commercial governance tip** (C001–C005, R1 successors, RIALU-SEC-001, owner decisions for C001/C002/C003-R1) |
| `refs/remotes/origin/commercial/c001` | `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` | 2026-12-24 13:04:30 +0000 | 5 ahead / 0 behind | 2 ahead / 4 behind (base `b7edaa8`) | **Accepted (bounded audit deliverable only)**; no rights/security clearance; not merged |
| `refs/remotes/origin/commercial/c001-a` | `7441c7965fccc4b8c13e775ac2f2c374eade89ad` | 2026-12-24 18:58:14 +0000 | 7 ahead / 0 behind | 4 ahead / 4 behind (base `b7edaa8`) | **Engineering complete (`PASS_ENGINEERING`)**; legal rights `UNRESOLVED` (`BLK-IP-01..10`, `OD-A1..A7`); not merged |
| `refs/remotes/origin/commercial/c001-b` | `746de12fcd7582f0512d66416da480cc71e07b34` | 2026-12-24 19:03:04 +0000 | 7 ahead / 0 behind | 4 ahead / 4 behind (base `b7edaa8`) | **Accepted as bounded engineering preparation** (`420/420` on branch); test-only repairs held for independent v2 qualification (`C001-B-R1`); synthetic authority harness rejected for v2 port |
| `refs/remotes/origin/integration/c001-b-r1` | `ee255d42978ba7b0df1a1ecd9eee962f58790337` | 2026-12-24 19:22:21 +0000 | 10 ahead / 0 behind | 3 ahead / 0 behind (base `fd6522a`) | **Reported `PARTIAL`** (G0–G3 PASS, `413/413`; G4 awaiting external reviewer/owner disposition for test-only candidate `a191b2e9`); **not merged** |
| `refs/remotes/origin/commercial/c002` | `aac61503db20f7e567ff75ca33ba49f17ff904de` | 2026-12-24 12:58:05 +0000 | 5 ahead / 0 behind | 2 ahead / 4 behind (base `b7edaa8`) | **Accepted (bounded discovery deliverable only)**; no customer demand proof; not merged |
| `refs/remotes/origin/commercial/c002-r1` | `0e4aa30d23dae8d0cb729ee10eaae74645fda7f9` | 2026-12-24 18:59:45 +0000 | 7 ahead / 0 behind | 4 ahead / 4 behind (base `b7edaa8`) | **W0–W1 prepared; `BLOCKED` at owner G1/G2** (0 / 16+ live interviews); not merged |
| `refs/remotes/origin/commercial/c003-r1` | `3ef2490fb47108a83b21e9e5e74d7e45ba2c3d26` | 2026-12-24 19:23:00 +0000 | 8 ahead / 0 behind | 5 ahead / 4 behind (base `b7edaa8`) | **Owner `ACCEPTED_PROVISIONAL_SCOPE`** (`DEC-C003-01`); schedule calculation disputed -> spawned `C003-R2`; not a `C002-R2` GO |
| `refs/heads/commercial/c003-r2` (local only) | `945dbd0638e20671846f8424351451cecb5274d9` | 2026-12-24 19:31:04 +0000 | 9 ahead / 0 behind | 6 ahead / 4 behind (base `b7edaa8`) | **Registered locally (`ready`)**; schedule reconciliation not yet pushed or executed |

### 1.2 Faire (`todd427/faire`)

| Ref | Exact SHA | Commit Date | Status |
| --- | --- | --- | --- |
| `refs/heads/main` & `origin/main` | `2aefa83fb66853562435bccf430a5443f96bf8fd` | 2026-09-23 19:48:19 +0000 | **Implemented desktop client (Tauri v2)**; read-only clone verified clean; **offline automated tests blocked** (live-network Playwright suite + absent Rust/Node toolchains on audit host); **no retirement authorised** |

### 1.3 Timire (`todd427/timire`)

| Ref | Exact SHA | Commit Date | Epistemic State |
| --- | --- | --- | --- |
| `refs/heads/main` & `origin/main` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` | 2026-12-23 04:34:19 +0000 | **Implemented v0 + schema v2 + MCP (`42/42` offline tests pass)**; `PRD.md §11` (P06a) is **specification only** (0 lines implemented); `briefs/standup-outstanding-briefs.md` is **`not-started`** |
| `refs/remotes/origin/security/authority-spec` | `66e3228ecf20409193e42705ee14d66e72aa2259` | 2026-12-24 19:09:28 +0000 | **Registered (`TIMIRE-SEC-001`)** |
| `refs/heads/security/timire-sec-001` & `origin/security/timire-sec-001` | `49dd3ab1e25ed03f994b62a056f530a9bfc3929b` | 2026-12-24 19:20:33 +0000 | **W0 audit completed; `BLOCKED` at G1** pending owner-accepted `RIALU-000-R1` contract and interface fixtures |
| `refs/remotes/origin/v0-implementation` | `e2089f61e4e3332c754ad25c7940d1ad34d797db` | 2026-08-22 18:16:57 +0100 | Historical v0 branch |

---

## 2. Worktree Cleanliness Verification (Read-Only Snapshot)

All 11 Rialú worktrees and both Timire worktrees on the audit host reported `0` dirty entries (`git status --porcelain`) at G0 snapshot time. Zero sibling worktrees were modified, checked out, or merged.

---

## 3. Critical Branch Divergence & Epistemic Distinctions

1. **Local `main` drift (50 commits behind `origin/main`):** The primary local `main` worktree sits at `a110f14` (2026-06-15), missing 50 commits on `origin/main` (`8ca353f`, 2026-12-19) including the 2026-08-21 security fix (`6a49fe2`, `f7f06bc`), `foxxe-mcp==0.6.2` OAuth migration (`eedf5a0`), per-die telemetry (`fb44e89`), `load_1m` (`0758af3`), Rian lifecycle sync (`ea1e77d`), outstanding briefs scan (`a12dd2e`), Suim spend rollup (`e9a407c`), narrative staleness (`df60e07`), and `cc_wrapper.py` retirement (`b827f3e`). Any future brief referencing `main` MUST pin `origin/main` (`8ca353f`) or `origin/dev/v2.0` (`fd6522a`), never bare local `main`.
2. **Code parity across `origin/main` (`8ca353f`) and `origin/dev/v2.0` (`fd6522a`):** All 7 commits on `origin/dev/v2.0` ahead of `origin/main` are purely specification/brief/audit documentation (`docs/rialu-prd-v2.md`, `docs/v2-capability-audit-2026-12-24.md`, `briefs/RIALU-000..010`, `RIALU-COST-001`, `RIALU-PROD-001`, `RIALU-AUDIT-001`). **Zero production runtime code differs between `origin/main` (`8ca353f`) and `origin/dev/v2.0` (`fd6522a`).**
3. **`dev/v2.0-rialu-000` (`3439ae5`) & `dev/v2.0-rialu-000-r1-spec` (`41656eb`) divergence from `origin/dev/v2.0` (`fd6522a`):** Both branched from `a796add` (initial v2 registration), so they do **not** contain P04a (`b466cc7`), P06a (`b7edaa8`), `RIALU-PROD-001` (`29eeb55`), `RIALU-COST-001` (`c7e987e` / `97a4f18`), or `RIALU-AUDIT-001` (`fd6522a`). Conversely, `origin/dev/v2.0` does **not** contain `docs/v2/*`, `tools/v2_policy/*`, or `tests/v2/test_policy_contract.py`.
4. **Commercial branches (`commercial/readiness` @ `e4b68e6`) divergence from `origin/dev/v2.0` (`fd6522a`):** `commercial/readiness` branched from `b7edaa8` (includes P04a and P06a, but lacks `RIALU-PROD-001`, `RIALU-COST-001`, and `RIALU-AUDIT-001`), whereas `integration/c001-b-r1` (`ee255d4`) was re-rooted cleanly on `fd6522a` and contains the only runtime-repo test edits (3 test files: deleting `tests/test_cc_wrapper.py`, fixing date determinism in `tests/test_usage.py` and `tests/test_export.py` — still awaiting external G4 review & owner merge decision).
5. **Cross-track authority parameter reconciliation (verified):** `docs/commercial/parallel-engineering.md` explicitly supersedes `C001-B`'s non-authoritative `300s` stale-authority planning text in favour of `RIALU-000-R1` (`41656eb`): `60s` max authority age, `30s` revocation propagation target, `900s` max approval-to-launch and interactive grant TTL, `259200s` (72h) max authorised run, `EUR 0` default external spend, and `allow_arbitrary_shell=false`.

---

## 4. Epistemic Legend Applied Across This Audit

| Label | Meaning |
| --- | --- |
| **Registered** | Brief or specification committed on a branch; zero implementation assumed. |
| **Implemented (Source)** | Code present in pinned commit; not automatically tested or verified. |
| **Tested (Offline)** | Executed in an isolated disposable environment with pinned dependencies and recorded pass/fail/coverage. |
| **Accepted (Owner)** | Explicit owner decision record on file (bounded scope; never implies production or commercial clearance unless explicitly stated). |
| **Deployed (Live)** | Verified on live infrastructure under separate explicit authority (**none claimed by this audit**). |
