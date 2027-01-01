# RIALU-006-UX-001 — G0 Design Rationale, Architecture & Wireframes

**Brief:** `briefs/RIALU-006-UX-001.md`  
**Host:** Tulip (CPU-only, `Linux x86_64`)  
**Branch:** `research/rialu-006-ux-001`  
**Wave 10 Registration Commit:** `6c25ffe8a7b2952a6db50dd522d47a268be8f05c` (tree `e0b2d20c8c5a574bcf7d3f6111dac1daf9c71c99`)  
**Audited W7 Reference (read-only):** Report `3e8f5b72e6a70c9c137204ead5ff60abde19a671` · Tested `7c604ea64c4861433bda0fc3cfec3d0439e17388` (tree `277ba5217562c3d3c93d0411402084b5ae3d14f4`)  
**Scope Boundary:** Bounded fixture-only interactive UX prototype (`ux/rialu-006/`). Parent `RIALU-006` remains `not-started` and gated by `002`/`003`/`004`/`005`. No production imports, no live fleet claims, no privileged control wiring.

---

## 1. Diagnosis of W7 UI (`v2_workspace/workspace_ui.html`)

Owner feedback on W7 was direct: *"This UI is pretty bad."* Auditing `7c604ea6:v2_workspace/workspace_ui.html` explains why:

1. **Engineering jargon dominates the foreground.** Every section leads with contract and implementation labels (`"DEC-001 state='proposal'"`, `"authority_conferred = 0"`, `"Orthogonal Truth Axes"`, `"P04a Dry-Run Findings (Zero Auto-Intervention)"`, `"4+1 Fixture-Validated Adapters (installed_client_qualified = false)"`, `"Durable SQLite Reconstruction"`). A researcher checking what finished overnight has to translate system internals before reading the work itself.
2. **Flat visual hierarchy and visual noise.** Heavy `1.5px–2px` borders surround every card, fieldset, metric, and banner equally. A large top controls bar (scope, palette, text scale, refresh) plus verbose subtitle and guardrails banners push real content below the fold on laptop screens.
3. **Missing core everyday workflows.** W7 exposes only 5 tabs (`Overview`, `Ideas`, `Research`, `Operations`, `Machines`), omitting **Projects** and **Decisions**, global search, a fast `+ New idea` trigger from any page, detail drill-downs with stable deep links/back navigation, and an actionable **"Where can I run next?"** placement comparison.
4. **Raw identifiers precede human meaning.** Items highlight synthetic host aliases (`synth-host-alpha`) and raw opaque IDs (`ide_...`, `inv_...`, `rev_...`) at the same weight as project titles and results.
5. **Defensive disclaimers crowd primary space.** Instead of one calm persistent demo indicator plus expandable provenance disclosures, every heading and footer repeats compliance disclaimers.

---

## 2. Grounding in the Five Daily Questions

Every layout decision maps directly to the owner's five recurring questions:

| Daily question | Primary home surface | Dedicated workflow surface | Target effort |
| --- | --- | --- | --- |
| **1. What is happening?** | Home → *Active runs* concise table (activity, freshness, host) | **Operations** (activity vs execution vs result separated clearly) | Immediate glance |
| **2. What needs attention?** | Home → *Needs attention* queue (decisions waiting, unattended workload alerts, blocked handovers, stale host) | **Decisions** & **Operations** detail views | ≤ 2 interactions |
| **3. What finished?** | Home → *Completed awaiting review* (scientific verdict, project title, machine, direct link) | **Projects** detail (results, history) & **Operations** run detail | < 5 seconds |
| **4. What is next?** | Home → *Next actions* (deferred ideas due for revisit, held follow-up proposals) | **Ideas** (quick capture + revisit queue) & **Decisions** | < 15s capture / ≤ 2 clicks |
| **5. Where to run?** | Home → *Fleet readiness* compact strip (4 floral hosts, best-fit cue) | **Machines** (interactive workload placement comparison + GPU/thermal/reservation/staleness details) | < 10 seconds |

---

## 3. Aesthetic Direction & Typography

- **Restrained professional research aesthetic:** Calm, quiet, tool-like clarity suited to long reading and review sessions—no decorative gradients, no neon accents, no pill clutter.
- **Colour restraint:** Neutral canvas (`--bg`) and elevated white/linen/slate cards (`--surface`) do the work; semantic hues appear only when signifying real state (`Passed`, `Needs review`, `Negative result`, `Warm/Excluded`, `Restricted`), always paired with a distinct geometric/glyph icon and plain word so colour is never the sole carrier of meaning.
- **Typography & numerals:** System humanist sans-serif for crisp legibility on Linux/macOS/Windows without remote web fonts; `font-variant-numeric: tabular-nums` on every metric, temperature, VRAM figure, and timestamp so table columns align cleanly; monospace reserved for subtle secondary IDs and technical disclosures.
- **Spacing & hierarchy:** Generous vertical rhythm (`1.5rem–2rem` section gaps, `1rem–1.25rem` card padding), subtle hairline borders (`1px`) in Light/Dark/Paper, `2px` crisp borders in High Contrast, and calm expandable `<details>` blocks for audit/provenance metadata (commit refs, revision IDs, observation timestamps, coverage caveats).
- **Quiet boundary honesty:** A single compact persistent badge — **`Demo data • no live controls`** — sits cleanly in the sidebar and top bar. Unimplemented privileged actions (`Approve & execute`, `Stop run`, `Dispatch job`) are clearly labelled as unavailable in this demo preview with a brief 1-line explanation—never hidden silently, never dead clicks, never fake success.

---

## 4. Information Architecture & Responsive Wireframes

### Navigation Choice Justification
- **Desktop (`≥ 1024px`):** Persistent `240px` left sidebar keeps all 7 primary workspaces (**Home**, **Projects**, **Ideas**, **Research**, **Operations**, **Machines**, **Decisions**) visible in a fixed spatial order while leaving maximum vertical height above the fold for the morning Home queue. Global Search, `+ New idea`, quick Palette switcher, and Settings live in a single slim sticky top bar (`56px`), keeping palette switching and idea capture within 1–2 interactions from every page.
- **Tablet (`768px–1023px`) & Mobile (`320px–767px`):** The sidebar collapses cleanly into an accessible slide-over navigation drawer toggled by a `44×44px` menu button with focus trap/restoration and `Escape` dismissal. Tables sit inside keyboard-scrollable containers with accessible captions and responsive summary layouts so 320px reflow never clips or introduces page-level horizontal scroll.

### Desktop Wireframe (`1440px / 1280px`)
```text
+------------------+------------------------------------------------------------------+
| Rialú            | [ Search projects, ideas, runs... (/) ]  [+ New idea] [Palette] [Settings] |
| Demo data • no   +------------------------------------------------------------------+
| live controls    |                                                                  |
|                  |  Morning overview                                                |
| > Home           |  Since last review · 3 need attention · 2 completed   [Mark reviewed] |
|   Projects       |                                                                  |
|   Ideas          |  +----------------------------------+  +-----------------------+ |
|   Research       |  | Needs attention (3)              |  | Fleet readiness       | |
|   Operations     |  |  • [Decision] Extend Sparse...   |  |  Heather  Best fit    | |
|   Machines       |  |  • [Alert] Unattended GPU job    |  |  Clover   1 reserved  | |
|   Decisions      |  |  • [Handover] Interrupted sweep  |  |  Bramble  Hot (83°C)  | |
|                  |  +----------------------------------+  |  Thistle  Stale       | |
|                  |                                        |  [Compare placement →]| |
|                  |  +----------------------------------+  +-----------------------+ |
|                  |  | Completed awaiting review (2)    |                            |
|                  |  |  Sparse Retrieval · Negative res |  +-----------------------+ |
|                  |  |  Citation Indexer · Passed       |  | Next actions          | |
|                  |  +----------------------------------+  |  • Revisit deferred   | |
|                  |                                        |  • Held retry prop.   | |
|                  |  +----------------------------------+  +-----------------------+ |
|                  |  | Active runs (3)  [View all →]    |                            |
|                  |  |  Run | Project | Activity | Host |                            |
|                  |  +----------------------------------+                            |
+------------------+------------------------------------------------------------------+
```

### Tablet (`768px`) & Mobile (`375px / 320px`) Wireframe
```text
+--------------------------------------+     Drawer (open):
| [☰] Rialú   [🔍] [+ Idea] [⚙]        |     +------------------------+
| Demo data • no live controls         |     | Rialú            [✕]   |
+--------------------------------------+     | > Home                 |
| Morning overview                     |     |   Projects             |
| 3 need attention · 2 completed       |     |   Ideas                |
|                                      |     |   Research             |
| [Needs attention]                    |     |   Operations           |
|  • Decision waiting ...              |     |   Machines             |
|  • Unattended workload alert ...     |     |   Decisions            |
|                                      |     | ---------------------- |
| [Completed awaiting review]          |     | Palette: [System ▾]    |
|  • Sparse Retrieval · Negative res.  |     | Scope:   [Owner ▾]     |
|  • Citation Indexer · Passed         |     +------------------------+
|                                      |
| [Fleet readiness — Where to run?]    |
|  • Heather — Ready (best fit)        |
|  • Clover — Busy / 1 GPU reserved    |
|  ...                                 |
+--------------------------------------+
```

---

## 5. Five-Palette Shared Token System (WCAG 2.2 AAA Ambition)

All five palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`) are defined via CSS custom properties on `html[data-palette]` and persisted in `localStorage`. `System` tracks `prefers-color-scheme` dynamically without reload.

| Palette | Canvas (`--bg`) | Surface (`--surface`) | Ink (`--text`) | Muted (`--text-muted`) | Accent (`--accent`) | Min Text Ratio | Min UI Border Ratio |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **System (Light)** / **Light** | `#f6f7f5` | `#ffffff` | `#12151a` | `#404754` | `#134275` | `8.15:1` (AAA ≥ 7:1) | `4.65:1` (≥ 3:1) |
| **System (Dark)** / **Dark** | `#0e1217` | `#151b23` | `#f1f5f9` | `#b8c4d4` | `#7cc4fa` | `8.74:1` (AAA ≥ 7:1) | `4.18:1` (≥ 3:1) |
| **Paper** | `#f5f0e6` | `#fdfaf3` | `#1b1712` | `#463d33` | `#15445c` | `8.48:1` (AAA ≥ 7:1) | `4.79:1` (≥ 3:1) |
| **Contrast** | `#000000` | `#0a0a0a` | `#ffffff` | `#e8e8e8` | `#ffe600` | `15.04:1` (AAA ≥ 7:1) | `19.80:1` (≥ 3:1) |

All semantic state chips (`ok`, `warn`, `err`, `info`, `restricted`) also exceed `8.6:1` contrast across all five palettes.

---

## 6. Deferred Full RIALU-006 Capabilities

This prototype explicitly defers to full `RIALU-006` / `007` / `008` / `010`:
- Live backend integration (`v2_workspace/`, FastAPI routers, SQLite persistence, WebSockets, Teas telemetry streams, Mnemos/Git live connectors).
- Independent private control plane authentication, signed transaction grants, job dispatch, repository creation, and process termination (`RIALU-000`/`008`).
- Server-enforced access control (the prototype's `Owner` / `Research Assistant` / `Read-Only Viewer` scope switcher demonstrates UI-level scope filtering and zero-leakage presentation only, NOT authenticated production security).
- Infrastructure & recovery summaries (`P10` / `RIALU-COST-001`), public showcase publication flow (`P12`), and optional native desktop shell parity (`RIALU-010`).
- Human screen-reader (Orca/NVDA/VoiceOver), human cognitive/reading evaluation, and live owner usability trials required before any WCAG 2.2 AAA compliance or `RIALU-006` acceptance claim.
