# RIALU-006-UX-002 — Action-First Operational Workspace Implementation Candidate

**Date (UTC):** 2027-01-01  
**Verdict:** `PASS_ENGINEERING_BOUNDED` *(standalone synthetic `ops-preview/0.1` candidate only; NOT owner acceptance, NOT full `RIALU-006` acceptance, NOT live dispatch/authority/rollout clearance)*  
**Owner Review:** `PENDING`  
**Brief:** [briefs/RIALU-006-UX-002.md](../../../briefs/RIALU-006-UX-002.md) (`Status: done`)  
**Authority:** [docs/v2/owner-disposition-wave10-2027-01-01.md](../../../docs/v2/owner-disposition-wave10-2027-01-01.md); [docs/v2/wave11-execution.md](../../../docs/v2/wave11-execution.md); [docs/v2/wave11-operations-contract.md](../../../docs/v2/wave11-operations-contract.md)  
**Host:** `tulip` (CPU-only Linux x86_64, `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1`, `RIALU_DB`/`RIALU_DEMO_DB`/`RIALU_WORKSPACE_DB` unset)  
**Execution Branch:** `research/rialu-006-ux-002`  
**Isolated Worktree:** `/home/Projects/rialu-wt-006-ux-002` *(all sibling worktrees verified clean before and after execution)*  
**Registration Commit:** `5419be9935489b9d909f0fa07cc7dc511cc60ac0`  
**UX-001 `--no-ff` Merge Commit:** `9cb8877308e5fa1128411aec4b413be478dd3676` *(merged exact pinned report tip `188448ac22935482c65003ec83d40e803b299062`; no W9 or R5 merge)*  
**Exact Tested Commit SHA:** `b90ff6d16d812d82ad491844fa39da4ef02d7ee0`  
**Exact Tested Tree SHA:** `13252e64e61b282aa1b531e27424fbfd187f8492`  
**Companion Artifacts:** [workflow-mapping.md](workflow-mapping.md) · [owner-walkthrough.md](owner-walkthrough.md) · [test-manifest.txt](test-manifest.txt) · [screenshots/](screenshots/)

---

## 1. Gate Summary

| Gate | Status | Evidence |
| --- | --- | --- |
| **G0 — Pin & Audit** | **PASS** | Exact Wave 11 preflight verified (`tulip`, exact path/branch/registration SHA `5419be9935489b9d909f0fa07cc7dc511cc60ac0`, clean tree, all sibling worktrees clean). Read W9 report `434be95f833526407f2ec0fe7a8ddd10cf254e94` / tested `c39bd418765a274297e791a80ddbb9e7cb4a64e1` (read-only), UX-001 report `188448ac22935482c65003ec83d40e803b299062` / tested `62ea127d084882479d69351188fd63e1dce7688a` (tree `b71cb0747485f3a1be2379f82d12271d34f897b0`), and sanitized reference `ux/reference/wave11-decision-reference.html`. Merged UX-001 report tip `--no-ff`; preserved `ux/rialu-006/` (`f457e3bceb007b12b4e02ccae3bfa4f6ce66275c`) and `tests/ux_006/` (`94b1e079305c0a22a92df262b4000cf7128abf16`) byte-for-byte. Zero Faire dependency; no sprawling sidebar; parent `RIALU-006` remains gated. |
| **G1 — Complete Interaction** | **PASS** | Isolated candidate built under `ux/rialu-006-ops/` implementing `ops-preview/0.1` over a disposable loopback Python stdlib transport with server-enforced scope restrictions, 168 synthetic projects (>=165 target), action-item counts (not project counts), Aire family dropdowns (`Aire`, `ASM Core`, `Aire-Python`, `Aire Studio`, `Mini-Aire`), visible 44px per-row contextual action buttons, 1-click decision drawer (<=2 interactions), immutable verdicts, failed/blocked accept refusal (`422`), offline-scope boundary warning, follow-on queue protection (not removed on cancel; removed only on acknowledged linked work-intent receipt), reopen as new immutable event, 4 Start Work entry points, Firstlight floral workers (Rose excluded, Lava stale/unknown), exact-identity session resume/pause/queue/cancel/handoff, MCode unsupported resume held, unknown real session discovery, auth user-action hold & Taisce reference (zero password/token inputs), and visibly held real production controls. |
| **G2 — Qualification** | **PASS (Automated; Human AT/Owner Trial Pending)** | `tests/ux_006_ops`: **13/13 passed** (`8` API contract/isolation/scope/concurrency/restart tests + `5` real Google Chrome 156 E2E/a11y/palette/responsive tests). Preserved `tests/ux_006`: **13/13 passed** separately. Verified 5 persistent palettes (including both System OS light & dark outcomes) clearing >= 7:1 contrast on tested normal text and primary action buttons, 44px targets, 200% text scale, 320px narrow reflow with stacked rows, and zero horizontal scrolling at `1440px`, `1280px`, and `1000px` split-pane. **17 real Chrome screenshots** captured and visually inspected. No new dependencies or network installs. |
| **G3 — Publish & Stop** | **PASS** | Writes strictly limited to `ux/rialu-006-ops/`, `tests/ux_006_ops/`, `reports/v2/RIALU-006-UX-002/`, and `briefs/RIALU-006-UX-002.md` status. Branch `research/rialu-006-ux-002` pushed and local==remote SHA verified. Stopped for owner review; no rollout, migration, or live dispatch. |

---

## 2. Test & Verification Counts

| Suite | Command | Result | Scope |
| --- | --- | --- | --- |
| **New UX-002 Candidate (`tests/ux_006_ops`)** | `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python3 -m unittest discover -s tests/ux_006_ops -v` | **13 passed, 0 failed** | 8 `ops-preview/0.1` API/contract/scope/idempotency/restart/isolation tests + 5 real headless Chrome 156 E2E/a11y/palette/responsive tests |
| **Preserved UX-001 (`tests/ux_006`)** | `CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 python3 -m unittest discover -s tests/ux_006 -v` | **13 passed, 0 failed** | Executed independently to verify historical prototype & tests remain intact |
| **Byte-for-Byte UX-001 Diff** | `git diff --exit-code 62ea127d084882479d69351188fd63e1dce7688a -- ux/rialu-006 tests/ux_006` | **0 bytes diff** | Exact preservation verified |

### Scripted Interaction Counts (Not Human Timings)
- Open Decision Drawer from default `Projects → Needs action` landing view: **1 click** (target `<= 2`).
- Switch persistent palette (`System`/`Light`/`Dark`/`Paper`/`Contrast`) from sticky top bar: **1 select change** (`<= 2`).
- Start work from global `+ Start work`: **1 click**; from `Incoming` chat handoff draft: **2 clicks**.
- *No human timing trials have been performed; no human usability timings or WCAG 2.2 AAA certification are claimed.*

---

## 3. `ops-preview/0.1` API Contract Coverage

Implemented in disposable local loopback transport ([ux/rialu-006-ops/preview_api.py](../../../ux/rialu-006-ops/preview_api.py), [ux/rialu-006-ops/serve.py](../../../ux/rialu-006-ops/serve.py)) using isolated temporary JSON storage (zero production routes, zero schema migration):

| Endpoint | Contract Behavior Verified |
| --- | --- |
| `GET /portfolio` | Returns `ops-preview/0.1` envelope, server-enforced scope, 168 synthetic projects (`167` in `restricted_contributor`), `attention_count` = brief actions (`9` owner / `8` restricted), programme/project/search filters, explicit partial scan coverage (`9` verified, `1` stale, `158` unscanned), separate deployment vs execution host. |
| `GET /sessions` | Strictly separates simulated demo sessions from existing reported work whose real native session ID is unavailable/unknown; includes held work-intent receipts and coder capability manifests. |
| `GET /workers` | Returns all 7 Firstlight floral workers (`Daisy 🌼`, `Iris 🪻`, `Rose 🌹`, `Lava 🌋`, `Lily 🪷`, `Poppy 🌺`, `Tulip 🌷`), explicit unknown vs zero telemetry, reservations never auto-released, Rose policy exclusion, Lava stale heartbeat, per-worker/per-coder capability & auth status matrix, and P06a recommendations (`reservation_implied: false`). |
| `GET /decisions` | Returns immutable decision event ledger (including explicit `reopened` events, evidence refs, linked follow-on receipts, `authority_conferred: 0`). |
| `POST /review-intents` | Supports `accept_bounded`, `request_revision`, `follow_on`, `defer` (requires `revisit_at`), `decline`, `retain_block`, `reopen`. Enforces idempotency (same ID+payload = same receipt; same ID+different payload = `409`), optimistic revision check (`409`), immutable verdict refusal on failed/blocked/unverified (`422`), offline-scope `downstream_gates_cleared: false`, and server-enforced scope denial (`403`). |
| `POST /work-intents` | Holds all submitted intents (`status: held`, `authority_conferred: 0`, `dispatch_performed: false`) with explicit hold reasons, rejects Rose (`422`), links follow-on resolution ONLY upon acknowledged receipt, supports unassigned drafts (no forced repo), persists across isolated `--state-dir` restarts. |
| `POST /session-intents` | Supports `resume`, `queue_followup`, `pause_at_checkpoint` (safe adapter boundary, never generic SIGSTOP), `cancel`, `handoff`. Enforces exact coder + native ID + worker + worktree + revision + auth verification; holds MCode headless resume; holds unknown discovered sessions; creates new session on cross-coder/worker handoff while preserving original. |
| `POST /auth-intents` | Supports `provider_account` and `vault_reference` (Taisce reference). Rejects any password/API key/token field (`400`); returns user-action hold metadata (`live_challenge_issued: false`) with safe public docs links; supports simulated verify and simulated expiry. |
| Companion scoped preview routes | `GET /projects/<uid>`, `GET /briefs/<uid>`, `GET/POST /ideas`, `GET /research`, `GET /operations/alerts`, `POST /operations/alerts/<uid>/review`, `GET /incoming`, `GET /export?format=json|md`, `POST /preview/scope`, `POST /preview/reset`. All enforce server-side scope (`403` / zero canary leakage). |

---

## 4. Screenshot Evidence (`reports/v2/RIALU-006-UX-002/screenshots/`)

All 17 screenshots were rendered in headless Google Chrome `156.0.8078.47` against the live loopback preview server and visually inspected:
- **Five Palettes + System Dark (`1440×900`):** `desktop-1440-projects-light.png`, `desktop-1440-projects-dark.png`, `desktop-1440-projects-paper.png`, `desktop-1440-projects-contrast.png`, `desktop-1440-projects-system-dark.png`
- **Laptop & Split-Pane Zero-Horizontal-Scroll (`1280×800`, `1000×800`):** `laptop-1280-projects-needs-action.png`, `splitpane-1000-projects-needs-action.png`
- **Core Action Drawers (`1440×900`):** `desktop-1440-decision-drawer.png`, `desktop-1440-decision-blocked.png`, `desktop-1440-start-work-drawer.png`
- **All Views & Preserved Workflows (`1440×900`):** `desktop-1440-sessions.png`, `desktop-1440-machines.png`, `desktop-1440-ideas-research.png`, `desktop-1440-p04a-alerts.png`
- **Tablet & Mobile Stacked Reflow (`768×1024`, `390×844`, `320×640`):** `tablet-768-projects.png`, `mobile-390-projects-stacked.png`, `mobile-320-reflow.png`

---

## 5. Port-Safe Loopback Launcher, SSH Tunnel & Stop Procedure

Run from `/home/Projects/rialu-wt-006-ux-002` on Tulip (default port `8773`, distinct from UX-001's `8772`; pass `--port-fallback` to automatically select a free loopback port if `8773` is busy):

```bash
unset RIALU_DB RIALU_DEMO_DB RIALU_WORKSPACE_DB
CUDA_VISIBLE_DEVICES="" TZ=UTC python3 ux/rialu-006-ops/serve.py --host 127.0.0.1 --port 8773 --port-fallback
```

- **Local URL on Tulip:** `http://127.0.0.1:8773/` *(or actual printed port if `--port-fallback` chose an alternate free port)*
- **SSH tunnel from owner workstation:**
  ```bash
  ssh -N -L 8773:127.0.0.1:8773 <user>@tulip
  ```
  Then open `http://127.0.0.1:8773/` in a local browser.
- **Stop procedure:** Press `Ctrl+C` (or send `SIGINT`/`SIGTERM`) in the launcher terminal; the server closes cleanly and removes its temporary ephemeral state directory automatically.
- **Rollback:** Delete `ux/rialu-006-ops/`, `tests/ux_006_ops/`, and `reports/v2/RIALU-006-UX-002/` (or revert the commits on `research/rialu-006-ux-002`); zero shared files, schemas, or deployed services were modified.

---

## 6. Open Gaps & Owner Acceptance Gate

1. **Human Accessibility & Assistive Technology Testing (Pending):** Automated contrast, landmarks, focus restoration, 44px targets, 200% zoom, and 320px reflow passed in Chrome; manual screen-reader evaluation (Orca/NVDA/VoiceOver), human keyboard-only walkthrough, cross-browser Safari/Firefox checks, and real OS forced-colors verification remain unverified. No WCAG 2.2 AAA claim is made.
2. **Owner 5-Minute Trial (Pending):** Owner usability trial and explicit disposition (`ACCEPTED` or `REVISION_REQUESTED`) are pending; see [owner-walkthrough.md](owner-walkthrough.md).
3. **Backend & Coder Track Integration (Future Wave):** This candidate binds to its isolated disposable `ops-preview/0.1` JSON seam; wiring to `RIALU-OPS-001`, `RIALU-CODER-001`, `RIALU-000-R5` authority, and `RIALU-008` private control plane remains gated on separate owner disposition and integration brief.
4. **Parent `RIALU-006` Remains Gated:** Parent brief `briefs/RIALU-006.md` remains `not-started`.
