# RIALU-C001-A — Commercial Rights, Brand and Counsel Preparation Report

**Brief:** [briefs/RIALU-C001-A.md](../../../briefs/RIALU-C001-A.md) — Commercial rights, brand and counsel preparation  
**Programme Charter:** [docs/commercial/README.md](../../../docs/commercial/README.md)  
**Registration Commit Verified:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`origin/commercial/readiness`)  
**Prerequisite C001 Evidence Verified:** `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` (`origin/commercial/c001`)  
**Execution Branch:** `commercial/c001-a` (isolated CPU-only worktree)  
**Date:** 2026-12-24  
**Brief Engineering Verdict:** `PASS_ENGINEERING`  
**Owner Review Status:** `PENDING`  
**Legal / Rights Clearance Status:** `PENDING / UNRESOLVED` *(cannot be self-certified; requires qualified Irish IP counsel and owner decisions)*

> **Non-Clearance & Public Disclosure Notice:** Nothing in this report or its companion documents constitutes legal advice, a licence grant, a trademark clearance representation, or commercial launch authorisation. No external counsel was contacted, no filings or purchases were made, and no repository licences or source files were modified. Substantive company-specific chain-of-title facts, exact git authorship records, third-party trademark conflict details, and scoped legal questions are held **outside Git** in owner-controlled private storage (`CNSL-01`–`CNSL-08`, `IP-PRIV-01`–`IP-PRIV-08`).

---

## Executive Summary

Following the owner's 2026-12-24 provisional commercial direction (**Glicra**: a narrowly scoped, local-first, single-organisation **Rialú** AI research/engineering governance MVP, preserving one unified Rialú product/interface, excluding Faire as a second brand, excluding hosted Mnemos and desktop shells initially, and permitting scoped BYO/local memory only subject to rights and security assessment), this package prepares all engineering-side inputs needed for owner decisions and formal instruction of Irish-qualified IP counsel:

1. **Source Baseline Preserved & New Evidence Gaps Identified (W0):** All 12 audited ecosystem repository default branches remain bit-for-bit unchanged from C001 (`5ead813`). Deeper W0/W1 source inspection uncovered three material rights facts not previously detailed in C001:
   - **Zero third-party human contributors** exist across the commit histories of all 6 primary repositories — narrowing chain-of-title risk to founder-to-entity assignment, prior-work cleanliness, and AI-assisted authorship rather than external contractor CLAs.
   - **Pervasive AI `Co-Authored-By:` trailers** appear in **12.3%–92.2%** of commits across the primary repos (alongside 3.8%–50.0% automated committer identities), requiring specific Irish/EU/US legal advice (`CNSL-04`).
   - **Additional MIT browser CDN dependencies** (`xterm@5.3.0` and `xterm-addon-fit@0.8.0` in `static/term.html`, alongside `chart.js@4` in `static/index.html`) must be bundled locally or deprecated to prevent third-party CDN IP leakage and ensure license-notice compliance.
2. **Narrowed MVP Dramatically Reduces Immediate Copyleft & Licensing Exposure — But Does Not Eliminate It (W1):**
   - Excluding hosted Mnemos removes the immediate hosted AGPL-3.0 (`ebooklib`) hazard — **unless** any Mnemos code is reused for a BYO/local memory adapter without clean-room extraction and counsel review.
   - Excluding desktop shells removes the immediate 460-crate Rust / LGPL-2.1+ WebKitGTK obligation, which is carried forward explicitly as a **blocking dependency** (`BLK-IP-11`) if a desktop shell ever re-enters scope.
   - The core Python MVP stack (`rialu` + `rialu-agent` + `timire` + `foxxe-mcp`) has 46 permissive packages and 1 weak file-level copyleft dependency (`certifi`, MPL-2.0). Container distribution of `git-mcp` introduces GPL-2.0 subprocess binaries (`git`, `cloc`) plus Debian OS libraries, making wheel/source vs Docker-image distribution a distinct legal decision (`CNSL-05`).
3. **Provisional Licensing & Open-Core Options Structured Without Granting Any Licence (W2):** Four options (`L1` All-Proprietary, `L2` Open-Core with Inspectable Permissive Agent, `L3` Open-Core with Optional Community Edition, `L4` Hold / Internal-Only) are compared across component boundaries, compliance overhead, and support impact (§3). **Recommendation for counsel testing:** test **L2** (inspectable permissive agent + proprietary governance core) against **L1** (all-proprietary) using both Irish counsel advice and `C002-R1` buyer feedback before committing to any licence.
4. **Brand Clearance Requirements Defined Without Asserting Availability (W2):** Formal Nice Class 9 & 42 clearance searches (IPOI Ireland, EUIPO, UKIPO, USPTO) are required for **`Glicra`**, **`Rialú`** (and ASCII `Rialu`), and **`Timire`**, plus complete removal of residual internal references to the retired legacy desktop name from customer-facing code/config (`BLK-IP-06`).
5. **Counsel Pack & Blocker Register Ready (W3/W4):** A complete confidential counsel instruction pack (`CNSL-01`–`CNSL-08`) is stored outside Git in owner-controlled storage, paired with a 12-item Blocking-Items Register (`BLK-IP-01`–`BLK-IP-12`) and unvalidated counsel budget estimates in [decision-and-blocker-register.md](./decision-and-blocker-register.md).

---

## 1. Gate-by-Gate Acceptance Results

| Gate | Requirement | Verdict | Evidence & Companion Files |
| --- | --- | --- | --- |
| **G0** | Source provenance and scope | **PASS** | Verified registration `d54e9f3f` and C001 `5ead813d` via `git show`; verified zero default-branch drift across all 12 audited repos; recorded `origin/dev/v2.0` advance (`fd6522a`) and exact Glicra MVP release boundary in [evidence-manifest.md](./evidence-manifest.md). |
| **G1** | Inventory traceable to component/version and deployment boundary | **PASS** | Delivered component-by-component rights, dependency, distribution (hosted vs distributed), AI-authorship, and data-rights inventory separating confirmed facts from counsel questions in [rights-inventory-summary.md](./rights-inventory-summary.md). |
| **G2** | Option comparison explicitly marks unknown/unresolved and no implicit rights grant | **PASS** | Delivered 4-option licensing boundary matrix (§3) and brand/trademark due-diligence protocol (§4) explicitly marking all legal outcomes `UNRESOLVED` with zero licence changes or availability claims. |
| **G3** | Counsel-ready private handoff and safe public summary | **PASS** | Private owner/counsel pack (`RIALU-C001-A-private-counsel-pack.md`, covering `CNSL-01`–`CNSL-08` and `IP-PRIV-01`–`IP-PRIV-08`) created and verified in owner-controlled storage outside Git; safe redacted summary in §5; zero private company details or secrets in Git. |
| **G4** | Rights blocker register and owner decision points | **PASS** | Delivered 12-item blocker register (`BLK-IP-01`–`BLK-IP-12`), sequencing order, unvalidated counsel budget ranges, explicit "unresolved if no counsel retained" rule, and owner decisions `OD-A1`–`OD-A7` in [decision-and-blocker-register.md](./decision-and-blocker-register.md). |

**Overall Brief Verdict:** `PASS_ENGINEERING` (engineering preparation complete) · **Owner Review:** `PENDING` · **Commercial Rights / Legal Clearance:** `PENDING / UNRESOLVED`.

---

## 2. Candidate Commercial Release Boundary (Glicra Local-First Single-Org MVP)

Per the 2026-12-24 owner direction recorded in [docs/commercial/README.md](../../../docs/commercial/README.md) and [briefs/RIALU-C001-A.md](../../../briefs/RIALU-C001-A.md):

| Tier | Components | Pinned Baseline SHA | Provisional Commercial Role | Distribution Mode |
| --- | --- | --- | --- | --- |
| **In Scope (Core MVP)** | **Rialú** (server, SQLite WAL, unified WCAG 2.2 AAA target web UI) | `8ca353fc` (`main`) / `5ead813d` (`c001`) | Single-organisation self-hosted governance control plane | Distributed (self-hosted package or container) |
| **In Scope (Core MVP)** | **rialu-agent** (`rialu/agent/`) | `8ca353fc` (`main`) | Lightweight customer-host telemetry & locally verified worker agent | Distributed (Python script/package on customer machines) |
| **In Scope (Core MVP)** | **Timire** (`timire.py`, `timire_mcp.py`) | `2cee19fc` (`main`) | Independently deployable job queue & execution policy authority | Distributed (Python package on customer coordinator host) |
| **In Scope (Shared Lib)** | **foxxe-mcp** (`v0.6.2`) | `3e691207` (`main`) | Shared MCP OAuth 2.1 / SDK pin library (currently public PyPI, MIT) | Upstream dependency (PyPI wheel) |
| **Conditional / Optional** | **git-mcp** | `c9c9d553` (`master`) | Optional local/org Git MCP adapter (subject to `GIT-MCP-001` & container GPL review) | Distributed (optional Python pkg or container) |
| **Conditional / Optional** | **BYO / Local Memory Adapter** | *(new interface; not hosted Mnemos)* | Scoped customer-local memory connector; any `mnemos` (`11449808`) reuse blocked pending AGPL/corpus scrub | Interface spec / optional local adapter |
| **Excluded (Initial MVP)** | **Faire** (`2aefa83f`), **Hosted Mnemos** (`11449808`), **Desktop Shell** (`faire`/`teas`), **Supporting Internal Fleet** (`taisce`, `teas`, `feith`, `rian`, `suim`, `sentinel`) | See [evidence-manifest.md](./evidence-manifest.md) | Retained strictly for internal/v2 use; **not** part of Glicra MVP. Desktop shell re-entry triggers `BLK-IP-11` (Rust/LGPL). | Not distributed commercially |

---

## 3. W2 — Provisional Component & Licensing Option Comparison

> **No Implicit Rights Grant:** All licence labels below are **hypothetical decision options for counsel evaluation only**. No repository licence has been added or changed, and open-core is treated strictly as a testable commercial hypothesis pending counsel advice (`CNSL-03`) and `C002-R1` customer evidence.

### 3.1 Four Provisional Licensing Options

| Dimension | Option L1 — All-Proprietary Commercial | Option L2 — Open-Core (Inspectable Permissive Agent + Proprietary Core) *(Recommended to Test)* | Option L3 — Open-Core with Community Edition (Apache-2.0 or Source-Available BSL/ELv2) | Option L4 — No-Distribution / Internal Hold |
| --- | --- | --- | --- | --- |
| **Rialú Server & Web UI** | Proprietary commercial EULA | Proprietary commercial EULA (clean commercial repo) | Community core (Apache-2.0 or BSL-1.1/ELv2) + proprietary enterprise/governance modules | Internal only (no commercial licence) |
| **`rialu-agent`** | Proprietary | **Permissive OSS (MIT or Apache-2.0)** — lets security-conscious teams audit what runs on their workstations | Permissive OSS (MIT or Apache-2.0) | Internal only |
| **Timire** | Proprietary | Proprietary *(or permissive OSS CLI + proprietary placement/policy modules — test with counsel)* | Community CLI + proprietary policy/placement modules | Internal only |
| **`foxxe-mcp`** | Keep MIT (existing public PyPI lib) | Keep MIT | Keep MIT | Keep MIT |
| **Optional `git-mcp` / BYO Memory Adapter** | Proprietary adapter (wheel-only to avoid container GPL) | Permissive adapter spec / wheel (or proprietary) | Permissive adapter | Internal only |
| **Public `todd427/rialu` Repo Handling** | Keep separate from commercial repo (counsel advises on public history, `CNSL-02`) | Separate clean commercial repo for proprietary core; publish inspectable agent explicitly under MIT/Apache-2.0 | Separate clean public Community repo + private commercial repo; requires CLA | Leave unchanged |
| **Third-Party Distribution Obligations** | SBOM + `THIRD_PARTY_NOTICES` (MIT/BSD/Apache + MPL-2.0 `certifi`); if shipping Docker images, GPL/LGPL OS notices/source-offer | Same as L1 + clean boundary ensuring proprietary modules do not leak into permissive agent repo | Same as L2 + CLA governance, dual-licensing boundary enforcement, trademark policy against rogue forks | None (internal use only) |
| **Compliance Cost & Complexity** | **Lowest** — single EULA, single build/SBOM, no CLA administration | **Low–Moderate** — strong trust advantage for customer-installed agent without open-sourcing core governance IP; minimal CLA scope | **High** — requires ongoing feature-gating discipline, contributor CLAs, fork/trademark policing, and dual-edition QA | Zero commercial cost |
| **Support & Maintenance Impact** | Paid customers only; predictable support scope | Paid customers + bounded OSS issue triage on small agent (~1.2k LOC) | Unpaid community support load + version-skew across Community vs Commercial builds | None |
| **Legal Clearance Status** | `UNRESOLVED` (`CNSL-01..05, 08`) | `UNRESOLVED` (`CNSL-01..05, 08`) | `UNRESOLVED` (`CNSL-01..05, 08`) | N/A |

### 3.2 Hosted vs Distributed Use Implications (Key Compliance Distinction)

- **Local-First Self-Hosted Distribution (Glicra MVP):** Delivering software to customer machines **is distribution** under copyright and open-source licences:
  - Triggers mandatory **license notice & copyright attribution** (`THIRD_PARTY_NOTICES` + SBOM) for MIT, BSD, Apache-2.0, and MPL-2.0 (`certifi`) components.
  - If distributed as **pre-built Docker images**, includes Debian OS libraries (GPL/LGPL) and (if `git-mcp` is included) GPL-2.0 `git` and `cloc` — triggering container GPL/LGPL source-offer and notice compliance (`CNSL-05`). Delivering **Python packages/wheels + customer-built Dockerfile** avoids redistributing Debian/GPL binaries directly.
  - **Major GDPR Advantage:** When all customer code, prompts, and logs remain on customer hardware with zero vendor telemetry ingestion, vendor privacy/DPA exposure is substantially lower than hosted SaaS (subject to counsel confirmation under `CNSL-07`).
- **Future Hosted SaaS Tier (Deferred to C004+):** Network interaction triggers **AGPL-3.0** obligations (reinforcing total exclusion of `ebooklib` / un-scrubbed Mnemos) and full GDPR Data Processor / DPA / subprocessor obligations.

---

## 4. W2 — Brand, Domain & Trademark Due-Diligence Requirements

> **Zero Availability Representation:** Listing candidate names below makes **no representation** that any mark, domain, or handle is available, registrable, or free of third-party rights.

| Candidate Mark | Intended Role | Current Clearance Status | Specific Due-Diligence Questions for Counsel (`CNSL-06`) |
| --- | --- | --- | --- |
| **`Glicra`** | Primary commercial product / umbrella brand for local-first MVP | **UNCLEARED** | Run knock-out + comprehensive similarity searches in **Nice Classes 9 & 42** across **IPOI (Ireland)**, **EUIPO (EU)**, **UKIPO (UK)**, and **USPTO (US)**; check common-law software/GitHub/PyPI/npm conflicts and `.com`/`.ie`/`.dev`/`.ai` domain ownership/availability. |
| **`Rialú`** *(and ASCII `Rialu`)* | Core governance engine / interface name | **UNCLEARED** | Assess distinctiveness/descriptiveness risk of an Irish dictionary word (*"control"*) before IPOI & EUIPO; evaluate protection strategy for accented `Rialú` vs unaccented `Rialu`; check international Class 9/42 conflicts and domain parity beyond `.ie`. |
| **`Timire`** | Independently deployable queue & execution-policy engine | **UNCLEARED** *(explicitly deferred in `timire/PRD.md`)* | Run Class 9/42 clearance searches if exposed as a customer-facing sub-brand or standalone CLI/package name; evaluate runner-up alternatives only if conflicts arise. |
| **Company / Legal Entity Brand** | Contracting & copyright-holder entity | **UNCLEARED (`IP-PRIV-07`)** | Reconcile conflicting historical entity notices across repositories; confirm active/target Irish legal entity name before any filing or commercial contract (`CNSL-01`). |
| **`Faire`** *(legacy desktop name)* | **EXCLUDED** (owner confirmed 2026-12-24) | **DO NOT COMMERCIALISE (`IP-PRIV-01`)** | Remove all residual internal identifiers/env vars/module references naming `Faire` from any customer-facing commercial distribution (`BLK-IP-06`). |

---

## 5. W3 — Private Owner & Counsel Instruction Pack (Safe Summary)

Substantive company-specific findings, exact git authorship records, entity-status discrepancies, and full legal instruction questions are stored **outside Git** in owner-controlled storage:

- **Custody Status:** **AVAILABLE** (created and verified 2026-12-24 outside the repository in owner-controlled local artifact storage: `RIALU-C001-A-private-counsel-pack.md`, building on C001's `RIALU-C001-private-findings.md`). Zero private pack contents have been committed to Git.
- **Opaque Topic Coverage Index (Public Reference Only):**

| Counsel Topic ID | Scope Covered in Private Pack | Linked Private Finding ID(s) |
| --- | --- | --- |
| `CNSL-01` | Irish corporate entity status, chain-of-title reconciliation, IP Assignment Deed, prior-work cleanliness | `IP-PRIV-03`, `IP-PRIV-07` |
| `CNSL-02` | Public unlicensed `rialu` repository exposure, trade-secret boundary, clean commercial repo strategy | `IP-PRIV-03` |
| `CNSL-03` | Commercial licensing model comparison (L1–L4), open-core boundaries, CLA & trademark fork policy | `IP-PRIV-03` |
| `CNSL-04` | AI-assisted / AI-attributed code under Irish CRRA 2000, EU originality, USCO rules, provider terms & indemnity caps | `IP-PRIV-04`, `IP-PRIV-08` |
| `CNSL-05` | Third-party compliance (MPL-2.0, MIT bundling, SBOM/notices, Docker GPL binaries, AGPL exclusion, deferred Rust blocker) | `IP-PRIV-02`, `IP-PRIV-06` |
| `CNSL-06` | Trademark & brand clearance (`Glicra`, `Rialú`, `Timire`), Irish-word distinctiveness, complete removal of retired name | `IP-PRIV-01` |
| `CNSL-07` | Local-first GDPR Controller/Processor posture, personal corpus hygiene, BYO memory boundary & DPA scope | `IP-PRIV-05` |
| `CNSL-08` | Self-hosted governance EULA, execution-risk liability caps, acceptable-use terms & encryption/export notices | *(Commercial contracting)* |

---

## 6. Companion Deliverables, Work Log, Constraints & Rollback

### 6.1 Companion Files in `reports/commercial/RIALU-C001-A/`
- [rights-inventory-summary.md](./rights-inventory-summary.md) — Full W1 component/version/distribution rights inventory separating confirmed facts from Irish counsel questions.
- [decision-and-blocker-register.md](./decision-and-blocker-register.md) — Full W4 blocking-items register (`BLK-IP-01`–`BLK-IP-12`), sequencing order, unvalidated counsel budget ranges, and owner decision prompts (`OD-A1`–`OD-A7`).
- [evidence-manifest.md](./evidence-manifest.md) — Full W0 provenance, pinned SHA verification, delta findings, work log, and constraint verification.

### 6.2 Constraints & Limitations
- **Strict Non-Mutation Compliance:** CPU-only isolated worktree (`commercial/c001-a`); no external counsel contacted; no trademark filings, domain purchases, incorporations, IP transfers, or licence changes executed; no live services or sibling worktrees modified.
- **Unchanged C001 Limitations Carried Forward:** Rust `cargo-deny` transitive scan for deferred desktop shells (`faire` 460 crates, `teas` 524 crates) remains unrun (carried explicitly as `BLK-IP-11`); legal determinations remain **UNRESOLVED** until qualified Irish IP counsel is instructed and provides written advice.
- **Rollback:** Additive documentation and `briefs/RIALU-C001-A.md` status update on isolated branch `commercial/c001-a` only; rollback is a single `git revert` or resetting `commercial/c001-a` to registration commit `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f`.

### 6.3 Recommended Next Step
1. Owner reviews this public package alongside the private counsel pack (`RIALU-C001-A-private-counsel-pack.md`, held outside Git) and completes the Pre-Instruction Owner Preparation Checklist (entity status, prior-work cleanliness, AI terms records).
2. Owner records provisional answers to **OD-A1–OD-A7** in [decision-and-blocker-register.md](./decision-and-blocker-register.md), obtains written fee quotes from 2–3 Irish IP/tech law firms, and decides whether to instruct counsel before or alongside `C002-R1` demand interviews.
3. Keep **`C002-R2`** and **`C003`** parked until applicable blocking rights items (`BLK-IP-01`–`BLK-IP-08`) receive documented legal/owner resolution and `C001-B` + `C002-R1` gates are satisfied.
