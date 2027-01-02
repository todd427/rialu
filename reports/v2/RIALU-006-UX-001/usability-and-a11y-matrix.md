# RIALU-006-UX-001 — Accessibility & Usability Qualification Matrix (G2)

**Host & Tooling Verified on Tulip (offline, zero network installs):**
- OS: `Linux tulip 7.0.0-43-generic x86_64` (CPU-only, `CUDA_VISIBLE_DEVICES=""`)
- Python: `Python 3.12.3` (stdlib `unittest` + stdlib CDP client; `pytest` and `playwright` not installed in system Python)
- Browsers installed: `Google Chrome 156.0.8078.47` (used for real headless DOM, style, contrast, reflow, and screenshot verification), `Mozilla Firefox 162.0` (installed; not automated in this run)
- Screen reader installed: `/usr/bin/orca` (installed on OS, **not tested** interactively because headless session has no human screen-reader evaluation)

> **Qualification Disclosure:** Automated headless Google Chrome tests verify structural landmarks, labels, keyboard/Escape focus restoration, computed colour contrast across all five palettes (including both System OS outcomes), 44×44 CSS px primary targets, 200% text scaling, and 320px reflow. **No WCAG 2.2 AAA conformance claim is made** without manual screen-reader (Orca/NVDA/VoiceOver), forced-colours OS verification, cognitive/reading review, and human owner usability testing, all of which remain explicitly **`NOT_TESTED / PENDING`**.

---

## 1. Five-Palette Computed Contrast Verification (Automated in Chrome)

| Palette (OS Media State) | Body Text / Canvas | Body Text / Card Surface | Muted Text / Canvas | Primary Button Text / Fill | Minimum Ratio Verified | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `system` (`prefers-color-scheme: light`) | `#12151a` / `#f6f7f5` (`17.02:1`) | `#12151a` / `#ffffff` (`18.29:1`) | `#404754` / `#f6f7f5` (`8.70:1`) | `#ffffff` / `#134275` (`10.18:1`) | `≥ 8.15:1` (AAA ≥ 7:1) | **AUTOMATED PASS** |
| `system` (`prefers-color-scheme: dark`) | `#f1f5f9` / `#0e1217` (`17.15:1`) | `#f1f5f9` / `#151b23` (`15.80:1`) | `#b8c4d4` / `#0e1217` (`10.63:1`) | `#091524` / `#7cc4fa` (`9.73:1`) | `≥ 8.74:1` (AAA ≥ 7:1) | **AUTOMATED PASS** |
| `light` | `#12151a` / `#f6f7f5` (`17.02:1`) | `#12151a` / `#ffffff` (`18.29:1`) | `#404754` / `#f6f7f5` (`8.70:1`) | `#ffffff` / `#134275` (`10.18:1`) | `≥ 8.15:1` (AAA ≥ 7:1) | **AUTOMATED PASS** |
| `dark` | `#f1f5f9` / `#0e1217` (`17.15:1`) | `#f1f5f9` / `#151b23` (`15.80:1`) | `#b8c4d4` / `#0e1217` (`10.63:1`) | `#091524` / `#7cc4fa` (`9.73:1`) | `≥ 8.74:1` (AAA ≥ 7:1) | **AUTOMATED PASS** |
| `paper` | `#1b1712` / `#f5f0e6` (`15.70:1`) | `#1b1712` / `#fdfaf3` (`17.10:1`) | `#463d33` / `#f5f0e6` (`9.36:1`) | `#fdfaf3` / `#15445c` (`10.01:1`) | `≥ 8.48:1` (AAA ≥ 7:1) | **AUTOMATED PASS** |
| `contrast` | `#ffffff` / `#000000` (`21.00:1`) | `#ffffff` / `#0a0a0a` (`19.80:1`) | `#e8e8e8` / `#000000` (`17.14:1`) | `#000000` / `#ffe600` (`16.57:1`) | `≥ 15.04:1` (AAA ≥ 7:1) | **AUTOMATED PASS** |

Persistence across reload (`localStorage`) for palette, text scale (`100%–200%`), and spacing density (`comfortable`/`compact`) is **AUTOMATED PASS** (`test_02`).

---

## 2. WCAG 2.2 Qualification Matrix (Automated vs Manual vs Not Tested)

| Criterion / Check | Target | Evidence Type | Result | Notes & Gaps |
| --- | --- | --- | --- | --- |
| **1.1.1 Non-text Content** | Icons decorative (`aria-hidden`), meters have `role="img"` + `aria-label` + numeric fleet table | Automated DOM + code audit | **AUTOMATED PASS** | Manual screen-reader phrasing verification `NOT_TESTED` |
| **1.3.1 Info & Relationships** | Semantic `banner`, `navigation`, `main`, `contentinfo`, table `<caption>`, explicit `<label for>` | Automated Chrome (`test_10`) | **AUTOMATED PASS** | Manual screen-reader tree walk `NOT_TESTED` |
| **1.4.1 Use of Color** | Every state tag pairs geometric glyph (`✓`, `▲`, `✕`, `●`, `◆`, `○`) + plain word | Visual screenshot inspection + DOM | **AUTOMATED + VISUAL PASS** | Colour-vision simulation / human review `PENDING` |
| **1.4.4 Resize Text (200%)** | `data-text-scale="200"` on 1280×800 across core views with zero horizontal overflow | Automated Chrome (`test_10`) | **AUTOMATED PASS** | Browser native zoom (200% Ctrl+) manual check `NOT_TESTED` |
| **1.4.6 Contrast (Enhanced AAA)** | ≥ 7:1 normal text, ≥ 4.5:1 large text across all 5 palettes + System Light/Dark | Automated Chrome + token math (`test_02`) | **AUTOMATED PASS** | Full element-by-element manual audit `PENDING` |
| **1.4.10 Reflow (320 CSS px)** | Zero page horizontal scroll at `320×568`, `375×812`, `768×1024`, `1280×800`, `1440×900` | Automated Chrome (`test_10`) | **AUTOMATED PASS** | Wide tables intentionally scroll inside keyboard-focusable `.table-scroll` |
| **1.4.11 Non-text Contrast** | UI borders & focus rings ≥ 3:1 across all 5 palettes (`4.18:1` min) | Token math + visual screenshots | **AUTOMATED + VISUAL PASS** | Manual forced-colours OS test `NOT_TESTED` |
| **1.4.12 Text Spacing** | Flexible heights (`min-height`, no fixed text containers, `line-height: 1.5`) | CSS design inspection | **PARTIAL (DESIGN)** | Dedicated bookmarklet stress test `NOT_TESTED` |
| **2.1.1 / 2.1.2 Keyboard & No Trap** | Skip link, dialog/drawer Escape close, focus restoration, disableable shortcuts | Automated Chrome (`test_10`) | **AUTOMATED PASS** | Full end-to-end human keyboard-only walkthrough `PENDING` |
| **2.3.3 Animation from Interactions** | `@media (prefers-reduced-motion: reduce)` suppresses all transitions | CSS audit + Chrome media emulation | **AUTOMATED PASS** | — |
| **2.4.1 Bypass Blocks** | `.skip-link` jumps to `#main-content` | Automated Chrome (`test_10`) | **AUTOMATED PASS** | — |
| **2.4.11 / 2.4.13 Focus Not Obscured & Appearance** | `3px solid var(--focus)` outline + `scroll-margin-top` clears sticky top bar | CSS + visual inspection | **VISUAL PASS** | Full keyboard scroll-through manual verification `PENDING` |
| **2.5.5 Target Size (Enhanced AAA)** | `min-height: 44px` on buttons, nav items, inputs, selects, close buttons | Automated Chrome (`test_10`) | **AUTOMATED PASS** | Inline text links inside prose/tables follow standard WCAG inline exception |
| **3.1.5 Reading Level / Clear Copy** | Engineering jargon removed from primary labels; technical metadata moved to `<details>` | Automated assertion (`test_01`) + visual check | **AUTOMATED + VISUAL PASS** | Owner cognitive/reading review `PENDING` |
| **Screen Reader (Orca/NVDA/VoiceOver)** | Full task completion with spoken output | Manual AT session | **NOT_TESTED** | Required before any `RIALU-006` AAA claim |
| **Firefox Cross-Browser Check** | Manual verification in installed Firefox 162 | Manual browser check | **NOT_TESTED** | Automated suite ran on Google Chrome 156 |

---

## 3. Functional & Scope Verification Summary (Automated in Chrome)

| Test Case | Coverage | Result |
| --- | --- | --- |
| `test_no_remote_dependencies_or_production_imports` | Zero CDN/remote URLs, zero production code imports in `ux/rialu-006/` | **PASS** |
| `test_launcher_rejects_non_loopback_bind` | `serve.py` refuses `0.0.0.0` bind | **PASS** |
| `test_01_all_routes_and_clean_copy` | All 13 routes & detail views load with zero console/page errors and zero leaked jargon | **PASS** |
| `test_02_five_palettes_system_outcomes_contrast_and_persistence` | All 5 palettes + System Light/Dark + AAA contrast + `localStorage` reload persistence | **PASS** |
| `test_03_ideas_capture_draft_retention_and_reopen` | 1-sentence capture without forced metadata, draft preserved across navigation, reopen deferred idea | **PASS** |
| `test_04_projects_filters_deep_link_and_back_navigation` | Machine filter, detail deep link, `history.back()` restores filter state | **PASS** |
| `test_05_research_notebook_contradictions_proposal_and_scoped_exports` | Disagreements, missing evidence, non-merged name collision, proposal entry, zero canary leakage in Markdown/JSON exports under Assistant scope | **PASS** |
| `test_06_operations_alerts_ack_and_viewer_readonly_enforcement` | Synthetic alert ack + Read-Only Viewer write denial (`role="alert"`) with zero mutation | **PASS** |
| `test_07_machines_unknown_vs_zero_and_placement_recommendation` | Floral hosts, `Unknown` vs `0` for stale/missing sensors, reserved GPU never auto-released, `Heather` ranked best fit with non-authority notice | **PASS** |
| `test_08_scope_isolation_search_canary_and_direct_deep_link` | Canary visible in Owner search, `0` matches in Assistant search, direct deep link to restricted project/machine reveals nothing | **PASS** |
| `test_09_edge_states_and_reset_demo_data` | Empty, Stale, Offline simulated modes + explicit Reset demo data keeping preferences | **PASS** |
| `test_10_accessibility_landmarks_labels_focus_touch_targets_and_reflow` | Landmarks, Escape focus restoration, 44px targets, form labels, 0px overflow across 5 viewports + 200% scale, mobile drawer | **PASS** |
| `test_11_scripted_task_interaction_counts` | Scripted interaction counts for all key workflows | **PASS** |

---

## 4. Human Usability Goal Definitions & Scripted vs Human Status

*Per G2, automated runs count scripted interactions only and NEVER fabricate human completion times or infer usability from automation.*

| Goal | Target | Exact Start → Finish → Correct Result | Scripted Interactions (Verified) | Measured Human Time |
| --- | --- | --- | --- | --- |
| **Identify completed experiments awaiting review** | `< 5s` | Start: Home (`#/home`) loaded → Finish: identify both completed runs & their verdicts (`PRJ-104` Negative result, `PRJ-108` Passed) | `0` clicks (visible above the fold on Desktop & Mobile) | **PENDING (owner trial)** |
| **Identify best eligible machine & why** | `< 10s` | Start: Home (`#/home`) → Finish: name `Heather` as best fit for 24 GB GPU run and explain why Clover (reserved/busy), Bramble (hot 83 °C), Thistle (stale/unknown) are not | `0` clicks for quick answer on Home; `1` click to full Machines placement comparison | **PENDING (owner trial)** |
| **Capture one-sentence idea** | `< 15s` | Start: any page → Finish: click `+ New idea` (or press `n`), type 1 sentence, click `Save idea` → appears in Active ideas with derived title | `2` clicks + text entry (no title/project/machine forced) | **PENDING (owner trial)** |
| **Open latest project result** | `≤ 2` interactions | Start: Home (`#/home`) or Global Search → Finish: project detail (`#/projects/prj-104`) showing Latest result | `1` click (`≤ 2`) | **PENDING (owner trial)** |
| **Open outstanding decision proposal** | `≤ 2` interactions | Start: Home (`#/home`) → Finish: decision detail (`#/decisions/dec-301`) showing rationale, evidence, and proposal-only state | `1` click (`≤ 2`) | **PENDING (owner trial)** |
| **Switch colour palette** | `≤ 2` interactions | Start: any page → Finish: select any of 5 palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`) and observe immediate update | `1` control change / `2` clicks (`≤ 2`) | **PENDING (owner trial)** |

---

## 5. Visual Issues Found & Fixed During Screenshot Inspection

Inspecting the actual rendered desktop and mobile screenshots caught five concrete defects that were fixed and re-verified before publication:
1. **Mobile grid overflow (`201px`):** Grid children containing `.table-scroll` lacked `min-width: 0`, expanding mobile pages past `375px`. Fixed by adding `min-width: 0` across grid containers and `minmax(0, 1fr)` mobile tracks.
2. **200% text-scale overflow (`122px`):** Multi-column desktop grids overflowed at 200% root font scaling on `1280×800`. Fixed with dedicated `data-text-scale="150|200"` reflow rules.
3. **Desktop stray menu button:** `.btn { display: inline-flex; }` overrode `.mobile-only { display: none; }` on desktop. Fixed with explicit responsive display rules.
4. **Hidden `#context-bar` yellow stripe & programmatic `<main>` focus outline:** `.context-bar { display: flex; }` overrode `[hidden]`, and focusing `<main tabindex="-1">` drew a full-width top outline on route changes. Fixed with `[hidden] { display: none !important; }` and `main#main-content:focus { outline: none; }`.
5. **Mid-word table breaks (`Resear\nch`, `Heathe\nr`, `Interrupte\nd`):** `overflow-wrap: anywhere` broke short words inside table cells. Replaced with `overflow-wrap: break-word` and single-line `.status-tag` pills on desktop.

---

## 6. Tradeoffs vs W7 (`v2_workspace/workspace_ui.html`) & Full `RIALU-006`

| Dimension | W7 Candidate (`v2_workspace/`) | This Prototype (`ux/rialu-006/`) | Tradeoff & Next Step |
| --- | --- | --- | --- |
| **Backend & persistence** | FastAPI + disposable SQLite (`v2_ideas` + `v2_observations`) | Pure browser static bundle + `localStorage` fixtures | Prototype cannot verify backend SQL/restart safety (already proved in W7); integration later binds this UI layer to the accepted W9 API. |
| **Navigation & workflows** | 5 flat tabs, no Projects/Decisions, no global search, no detail back-nav | Persistent desktop sidebar + mobile drawer, 7 views, global search, `+ New idea`, stable deep links & back nav | Adds light hash-router state; cleanly maps to REST endpoints in `RIALU-006`. |
| **Terminology & visual calm** | Exposes `DEC-001`, `P04a`, `authority_conferred=0`, heavy bordered boxes | Plain research copy in foreground, subtle `Demo data • no live controls` pill, technical provenance in `<details>` | Requires owner confirmation during the 5-minute trial that no critical operational signal feels too quiet. |
| **Placement (P06a)** | Explicitly omitted ("Zero workload placement decisions") | Interactive host ranking helper comparing VRAM, thermal headroom, reservations, and staleness (non-authoritative) | Uses local demo evaluator; full `RIALU-006`/`008` will read Timire's P06a parity response. |
