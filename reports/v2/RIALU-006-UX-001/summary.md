# RIALU-006-UX-001 — Prototype Delivery Summary & Handoff Contract

**Date:** 2026-12-31  
**Brief:** [briefs/RIALU-006-UX-001.md](../../../briefs/RIALU-006-UX-001.md) (`Status: done`)  
**Authority:** `docs/v2/owner-disposition-wave9-2026-12-31.md`, `docs/v2/wave10-execution.md`  
**Host:** Tulip (CPU-only Linux `x86_64`, `2.6T` free disk, `52 GiB` available RAM)  
**Branch:** `research/rialu-006-ux-001`  
**Worktree:** `/home/Projects/rialu-wt-006-ux-001`  
**Wave 10 Registration Commit:** `6c25ffe8a7b2952a6db50dd522d47a268be8f05c` (tree `e0b2d20c8c5a574bcf7d3f6111dac1daf9c71c99`)  
**Exact Tested Candidate Commit (G1–G2):** `62ea127d084882479d69351188fd63e1dce7688a` (tree `b71cb0747485f3a1be2379f82d12271d34f897b0`)  
**Audited W7 Reference (read-only):** Report `3e8f5b72e6a70c9c137204ead5ff60abde19a671` · Tested `7c604ea64c4861433bda0fc3cfec3d0439e17388` (tree `277ba5217562c3d3c93d0411402084b5ae3d14f4`)  

**Prototype Verdict:** **`PASS_PROTOTYPE`** *(bounded fixture-only interactive UX prototype ONLY — NOT full `RIALU-006` acceptance, NOT production readiness, NOT WCAG 2.2 AAA certification)*  
**Owner Usability Review:** **`PENDING`** *(5-minute owner walkthrough ready; no human trials have been run yet)*

---

## 1. Gate-by-Gate Status (G0–G3)

| Gate | Verdict | Evidence |
| --- | --- | --- |
| **G0 — Audit & Design** | **`PASS`** | Completed Wave 10 preflight on Tulip, audited W7 UI/fixtures/capability inventory read-only via `git show`, produced [design-rationale.md](design-rationale.md) and [workflow-mapping.md](workflow-mapping.md) with wireframes, terminology mapping, and AAA-verified 5-palette tokens prior to coding. |
| **G1 — Interactive Prototype** | **`PASS`** | Built self-contained `ux/rialu-006/` (`index.html`, `styles.css`, `fixtures.js`, `state.js`, `app.js`, `serve.py`) with zero production imports, zero remote assets, loopback-only serving, all 7 primary workflows, global search, `+ New idea`, stable deep links/back, draft persistence, scoped filtering + canary isolation, proposal-only decisions, non-authoritative placement helper, explicit `Unknown` vs `0`, and explicit Reset demo data. |
| **G2 — Accessibility & Usability Qualification** | **`PASS (Automated) / HUMAN TRIALS PENDING`** | Executed 13/13 real Google Chrome (`156.0.8078.47`) E2E tests in `tests/ux_006/test_ux_prototype.py` verifying all 5 palettes (including System Light & Dark), AAA contrast (`≥ 8.15:1` text / `≥ 4.18:1` UI), persistence, keyboard/Escape focus restoration, 44×44px targets, 320px reflow, 200% text scaling, scope isolation, and scripted interaction counts. Rendered and visually inspected 18 real desktop/mobile/palette screenshots, catching and fixing 5 layout defects. Manual screen-reader and owner timing trials explicitly recorded as `NOT_TESTED / PENDING` in [usability-and-a11y-matrix.md](usability-and-a11y-matrix.md). |
| **G3 — Publish & Stop** | **`PASS`** | All writes strictly confined to `ux/rialu-006/`, `tests/ux_006/`, `reports/v2/RIALU-006-UX-001/`, and `briefs/RIALU-006-UX-001.md`. Zero edits to `v2_workspace`, `v2_records`, `tools/v2_policy`, `main.py`, `routers/`, `static/`, existing tests, or sibling worktrees. |

---

## 2. Screenshot Evidence Index (`reports/v2/RIALU-006-UX-001/screenshots/`)

- **Desktop Light (`1440×900`):** `desktop-home-light.png`, `desktop-projects-light.png`, `desktop-project-detail-light.png`, `desktop-ideas-light.png`, `desktop-research-light.png`, `desktop-operations-light.png`, `desktop-machines-light.png`, `desktop-decisions-light.png`
- **Desktop Palettes (`1440×900`):** `desktop-home-dark.png`, `desktop-home-paper.png`, `desktop-home-contrast.png`
- **Mobile (`375×812`):** `mobile-home-light.png`, `mobile-projects-light.png`, `mobile-machines-light.png`, `mobile-operations-light.png`, `mobile-research-light.png`, `mobile-decisions-light.png`, `mobile-drawer-open.png`

---

## 3. How to View on Tulip

```bash
# On Tulip:
cd /home/Projects/rialu-wt-006-ux-001
python3 -m http.server 8772 --bind 127.0.0.1 --directory ux/rialu-006
# (or: python3 ux/rialu-006/serve.py --host 127.0.0.1 --port 8772)

# From your laptop/workstation (SSH port forward):
ssh -N -L 8772:127.0.0.1:8772 <user>@tulip
# Open http://127.0.0.1:8772/
```

See [owner-walkthrough.md](owner-walkthrough.md) for the 5-minute owner trial tasks and observation sheet.

---

## 4. Owner Approval Gate & Integration Handoff Contract

**Owner Gate (Required Before Any Integration):**
- Complete the 5-minute owner usability trial on Tulip and record an explicit disposition (`ACCEPTED` or `REVISION_REQUESTED` with specific visual/workflow tweaks).
- Parent brief `briefs/RIALU-006.md` remains `not-started` and gated on `002`/`003`/`004`/`005` + Wave 9 integration acceptance.

**Handoff Contract for Future `RIALU-006` Integration (No Merging into W9 or Live Runtime Now):**
1. **Token & CSS Reuse:** Lift `ux/rialu-006/styles.css` custom properties (`data-palette`, `data-text-scale`, `data-density`) directly as the shared token sheet for both hosted views and the separate private control view.
2. **State Adapter Seam:** Replace `ux/rialu-006/state.js` local fixture reads/writes with authenticated server API calls to the reconciled `v2_workspace/` endpoints while keeping client-side draft recovery (`localStorage` keyed by user/route) and preserving server-enforced scope filtering (never relying on browser-side filtering for security).
3. **Preserved Semantic Contracts:** Keep activity vs execution vs scientific verdict strictly separated; keep unknown/stale telemetry distinct from `0`; keep idle reserved GPUs never auto-released; keep hosted decisions proposal-only (`authority_conferred = 0`) and route all approve/dispatch/stop controls exclusively to the independent private control plane (`RIALU-008`).
4. **Remaining Qualification Required for Full `RIALU-006`:** Human keyboard-only and screen-reader (Orca/NVDA/VoiceOver) verification, cross-browser Firefox/Safari checks, forced-colours OS verification, live backend binding, and owner sign-off.
