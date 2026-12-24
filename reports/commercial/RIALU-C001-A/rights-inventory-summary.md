# RIALU-C001-A — Commercial Rights Inventory Summary (W1)

**Brief:** [briefs/RIALU-C001-A.md](../../../briefs/RIALU-C001-A.md)  
**Date:** 2026-12-24  
**Registration Commit:** `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f`  
**C001 Evidence Baseline:** `5ead813d8c4d9adb77c8dfe75b26f8da38011c20`  
**Legal Status:** `UNRESOLVED — FOR IRISH IP COUNSEL REVIEW ONLY (NO CLEARANCE ASSERTED)`

> Every section below explicitly separates **Confirmed Factual Evidence** (verified directly in pinned source revisions) from **Open Questions for Irish-Qualified IP Counsel**. Private company-specific details are held outside Git (`CNSL-01`–`CNSL-08`, `IP-PRIV-01`–`IP-PRIV-08`).

---

## 1. Component-Level Rights & Deployment Boundary Matrix

| Component & Pinned SHA | Release Boundary (Glicra MVP) | Repo Visibility & `LICENSE` File | Confirmed First-Party Authorship & Notice Facts | Third-Party / Copyleft Obligations | Distribution Channel & Obligations | Legal Clearance Status |
| --- | --- | --- | --- | --- | --- | --- |
| **Rialú Server & Web UI** (`8ca353fc` / `5ead813d`) | **IN SCOPE (Core)** | **PUBLIC** · **No `LICENSE` file** | 155 commits (`d54e9f3`); 0 third-party human contributors; 41 automated committer commits (26.5%); 80 `Co-Authored-By:` AI trailers (51.6%); 1 doc carries a corporate notice. | 46 permissive Python deps + **`certifi` (MPL-2.0)**; browser SPA loads **`chart.js@4` (MIT)** & `term.html` loads **`xterm@5.3.0` + `xterm-addon-fit@0.8.0` (MIT)** from CDN. | Distributed self-hosted Python package or container + browser assets. Must bundle JS locally, ship SBOM + `THIRD_PARTY_NOTICES`; Docker image adds Debian OS GPL/LGPL notice obligations. | **UNRESOLVED** (`BLK-IP-01..05, 07, 08`) |
| **rialu-agent** (`rialu/agent/`, `8ca353fc`) | **IN SCOPE (Core)** | **PUBLIC** *(in Rialú)* · **No `LICENSE` file** | Included in Rialú history above; 1,240 LOC Python. | `psutil==7.2.2` (BSD-3-Clause), `websockets==16.0` (BSD-3-Clause), Python stdlib. | Distributed to customer workstations/servers; cleanest candidate for permissive OSS inspectability (Option L2). | **UNRESOLVED** (`BLK-IP-01..04, 07`) |
| **Timire** (`2cee19fc`) | **IN SCOPE (Core)** | **PRIVATE** · **No `LICENSE` file** | 12 commits; 0 third-party human contributors; 6 automated committer commits (50.0%); 5 `Co-Authored-By:` AI trailers (41.7%); 0 copyright notices. | `timire.py` is Python stdlib-only; `timire_mcp.py` depends on `foxxe-mcp==0.5.2` (MIT) and its permissive/MPL-2.0 (`certifi`) transitive stack. | Distributed to customer coordinator host (wheel/CLI). Brand clearance explicitly deferred in `PRD.md`. | **UNRESOLVED** (`BLK-IP-01..04, 06, 07`) |
| **foxxe-mcp** (`3e691207`, `v0.6.2`) | **IN SCOPE (Shared Lib)** | **PRIVATE repo / PUBLIC PyPI** · **`LICENSE` (MIT)** | 52 commits; 0 third-party human contributors; 2 automated committer commits (3.8%); 30 `Co-Authored-By:` AI trailers (57.7%); `LICENSE` asserts individual copyright while metadata references fleet name. | `mcp>=1.29.1,<2` (MIT), `starlette` (BSD-3), `uvicorn` (BSD-3), `httpx` (BSD-3), `pydantic` (MIT), `pyjwt[crypto]` (MIT + Apache-2.0/BSD `cryptography`), transitive `certifi` (MPL-2.0). | Consumed via PyPI wheel under MIT; preserve MIT copyright & permission notice in commercial distribution. | **UNRESOLVED (Entity/Notice)** (`BLK-IP-01, 04, 07`) |
| **git-mcp** (`c9c9d553`) | **OPTIONAL / CONDITIONAL** | **PRIVATE** · **No `LICENSE` file** | 66 commits; 0 third-party human contributors; 31 automated committer commits (47.0%); 9 `Co-Authored-By:` AI trailers (13.6%); 1 audit doc carries corporate notice. | Python: `foxxe-mcp==0.6.2` (MIT + permissive/MPL-2.0). **Container (`Dockerfile`):** installs **`git` (GPL-2.0)** and **`cloc` (GPL-2.0)** via `apt` on Debian slim. | If distributed as Docker image, GPL-2.0 binary redistribution requires notices/source offer; if distributed as Python package (customer provides `git`), avoids container GPL redistribution. | **UNRESOLVED** (`BLK-IP-01..04, 07, 09`) |
| **BYO / Local Memory Adapter** *(vs `mnemos` `11449808`)* | **CONDITIONAL (Interface Only; Hosted Mnemos EXCLUDED)** | `mnemos` is **PRIVATE** · **No `LICENSE` file** | `mnemos`: 381 commits; 0 third-party human contributors; 134 automated committer commits (35.2%); 47 `Co-Authored-By:` AI trailers (12.3%); 11 files carry conflicting individual/corporate notices (`IP-PRIV-07`). | **`ebooklib>=0.18` (AGPL-3.0)** in root `requirements.txt` imported under `ingest/` (copied into `server/Dockerfile`); dead `chromadb==1.5.2` (Apache-2.0); `qdrant` (Apache-2.0), `torch` (BSD-3), `all-MiniLM-L6-v2` (Apache-2.0). | **Hosted Mnemos excluded.** If a local BYO adapter is built cleanly from scratch against an interface spec, Mnemos AGPL/corpus risks do not attach. Any reuse of Mnemos code is **BLOCKED** pending AGPL removal, corpus scrub, and counsel sign-off (`BLK-IP-10`). | **BLOCKED FOR CODE REUSE** (`BLK-IP-10`) |
| **Faire** (`2aefa83f`) & **Optional Desktop Shell** (`teas` `bb4bc4c8`) | **EXCLUDED (Initial MVP)** | **PRIVATE** · **No `LICENSE` file** | `faire`: 64 commits; 0 third-party human contributors; 3 automated committer commits (4.7%); 59 `Co-Authored-By:` AI trailers (92.2%); `tauri.conf.json` carries corporate copyright. | Direct deps MIT/Apache-2.0; Linux `.deb` links **LGPL-2.1+** `libwebkit2gtk-4.1-0` & `libgtk-3-0`; **460 Rust crates** (`faire`) / **524 crates** (`teas`) in `Cargo.lock` **UNSCANNED** (`cargo-deny` unavailable on audit host). | Not distributed in MVP; Faire brand permanently retired (`IP-PRIV-01`). **Incomplete Rust verification carried explicitly as blocking dependency `BLK-IP-11`** if any desktop shell enters future scope. | **EXCLUDED / BLOCKED IF RE-ADDED** (`BLK-IP-06, 11`) |
| **Supporting Internal Fleet** (`taisce`, `feith`, `rian`, `suim`, `sentinel`) | **EXCLUDED (Internal Only)** | All **PRIVATE** · 4/5 have no `LICENSE`; `sentinel/client/LICENSE` is Proprietary corporate. | Audited at pinned SHAs in C001 (`5ead813`); internal operational tools only. | Not part of Glicra MVP distribution. | Not distributed commercially. | **OUT OF SCOPE** |

---

## 2. First-Party Ownership, Chain of Title & Missing Licences

### Confirmed Factual Evidence
- **Zero External Human Contributors:** Across all 730 total commits in the 6 primary repositories (`rialu`, `faire`, `timire`, `mnemos`, `git-mcp`, `foxxe-mcp`), every human commit belongs to the sole founder (across multiple personal/domain email addresses). No third-party human contributor or external contractor appears in git history or `Co-Authored-By:` trailers.
- **Missing Licence Files (`10/12` Repos):** None of `rialu` (public), `timire`, `git-mcp`, `mnemos`, `faire`, `taisce`, `teas`, `feith`, `rian`, or `suim` contain a `LICENSE` file. Only `foxxe-mcp` (MIT) and `sentinel/client/LICENSE` (Proprietary) declare licences.
- **Conflicting Legal-Entity Notices (`IP-PRIV-03`, `IP-PRIV-07`):** Repository files contain conflicting ownership references between the founder individually and a corporate entity name, with an internal note flagging historical entity-status issues (full details held strictly outside Git in `RIALU-C001-A-private-counsel-pack.md`, `CNSL-01`). No written IP assignment agreement exists in any repository.
- **Public Repository Exposure (`todd427/rialu`):** Publicly readable on GitHub since 2026-03-19 without a `LICENSE` file.

### Open Questions for Irish-Qualified IP Counsel
1. What written IP assignment instrument and corporate entity cleanup are required to vest clean, auditable title in the commercialising Irish entity (`CNSL-01`)?
2. Are any prior employment, consultancy, or academic/university IP policies implicated, requiring written confirmation or clean-room boundaries (`CNSL-01`)?
3. What is the cleanest legal path to separate commercial Glicra releases from the already-public unlicensed `todd427/rialu` repository (`CNSL-02`)?

---

## 3. Upstream Dependencies, Transitive Obligations & Copyleft Exclusion Analysis

### Confirmed Factual Evidence
- **Python Core Stack (`pip-licenses`, 47 verified packages):** 46 permissive packages (MIT, BSD-2/3-Clause, Apache-2.0, PSF-2.0, MIT-0) and 1 weak file-level copyleft package: **`certifi` (`MPL-2.0`)**.
- **Frontend External CDN Dependencies:**
  - `rialu/static/index.html` loads `chart.js@4` (MIT) from `cdn.jsdelivr.net`.
  - `rialu/static/term.html` loads `xterm@5.3.0` (MIT) and `xterm-addon-fit@0.8.0` (MIT) from `cdn.jsdelivr.net`.
  - Neither file currently ships a local bundle or `THIRD_PARTY_NOTICES` attribution file.
- **Copyleft Flag #1 — `ebooklib` (AGPL-3.0) in `mnemos` (`IP-PRIV-02`):** Declared in `mnemos/requirements.txt`, imported in `mnemos/ingest/ingest_epub.py`, and copied into `mnemos/server/Dockerfile` via `COPY ingest/ ./ingest/`.
- **Copyleft Flag #2 — `git` & `cloc` (GPL-2.0) in `git-mcp/Dockerfile` (`IP-PRIV-06`):** Installed via `apt-get` inside the container image and invoked as subprocesses.
- **Copyleft / Incomplete Scan Flag #3 — Desktop Shell Rust & LGPL (`IP-PRIV-06`):** `faire` (460 Cargo crates) and `teas` (524 Cargo crates) were not SPDX-scanned with `cargo-deny` (no Rust toolchain on the audit workstation); Linux `.deb` runtime links LGPL-2.1+ `libwebkit2gtk-4.1-0` and `libgtk-3-0`.

### Exclusion / Replacement Assessment *(Without Asserting Clearance)*
- **`ebooklib` (AGPL-3.0):**
  - *Option A (Current MVP Default):* **Exclude `mnemos` entirely** from MVP and define a clean-room BYO/local memory adapter interface with zero Mnemos code reuse. *Assessment:* Eliminates exposure only if zero Mnemos source code is copied; counsel must confirm clean boundary if a local Mnemos adapter is ever offered (`CNSL-05`).
  - *Option B (If local Mnemos code is ever reused):* Strip `ebooklib`, `ingest_epub.py`, and all personal book/corpus ingestion code from a fresh commercial branch/repo; replace EPUB support (if ever wanted) with a permissive parser or omit entirely. *Assessment:* Removal from a clean distribution likely eliminates AGPL triggers going forward, **subject to counsel verification** that no AGPL-derived code remains (`BLK-IP-10`).
- **`git` / `cloc` (GPL-2.0 in `git-mcp`):**
  - *Option A (Wheel/Package Distribution):* Distribute `git-mcp` as a Python package where the customer supplies system `git` (and omit `cloc` or make LOC counting optional/pure-Python). *Assessment:* Avoids redistributing GPL binaries directly; counsel to confirm subprocess invocation boundary (`CNSL-05`).
  - *Option B (Container Image Distribution):* Ship Debian/GPL notices, SBOM, and written source-offer compliance pipeline for every published container image.
- **CDN JS Assets (`chart.js`, `xterm.js`):** Bundle locally (or drop `term.html` when hosted shell is removed per P08) and include full MIT license texts in `THIRD_PARTY_NOTICES`.
- **Rust / Desktop Shell:** Excluded from MVP; carried explicitly as blocking dependency `BLK-IP-11` (`cargo-deny` + LGPL notice review required before any desktop binary ships).

### Open Questions for Irish-Qualified IP Counsel
1. Confirm exact SBOM, `THIRD_PARTY_NOTICES`, and MPL-2.0 (`certifi`) notice wording required for local-first Python package distribution (`CNSL-05`).
2. Confirm whether shipping pre-built Docker images triggers practical GPL/LGPL source-offer obligations for Debian base layers and `git`/`cloc`, vs shipping Python packages + customer-built Dockerfiles (`CNSL-05`).
3. Confirm clean-room criteria required if any BYO/local memory adapter interacts with or reuses non-AGPL modules from `mnemos` (`CNSL-05`).

---

## 4. AI-Assisted Authorship & Commit Metadata

### Confirmed Factual Evidence
- Automated committer identities (`26.5%` in `rialu`, `50.0%` in `timire`, `47.0%` in `git-mcp`, `35.2%` in `mnemos`, `4.7%` in `faire`, `3.8%` in `foxxe-mcp`) and AI `Co-Authored-By:` trailers (`51.6%` in `rialu`, `41.7%` in `timire`, `57.7%` in `foxxe-mcp`, `13.6%` in `git-mcp`, `12.3%` in `mnemos`, `92.2%` in `faire`) appear extensively in git histories prior to the internal convention change recorded in `git-mcp/CLAUDE.md` (which replaced `Co-Authored-By:` with a neutral policy stating AI is a development tool).
- Exact model trailer lists and commit statistics are preserved in the private counsel pack (`IP-PRIV-04`, `IP-PRIV-08`, `CNSL-04`).

### Open Questions for Irish-Qualified IP Counsel
1. How do Irish CRRA 2000 (s. 21(f) computer-generated works), EU originality jurisprudence, and US Copyright Office human-authorship rules apply to this codebase and its git metadata (`CNSL-04`)?
2. Do the applicable commercial terms of the AI coding providers used during 2026 grant full commercial ownership/redistribution rights without conflicting restrictions (`CNSL-04`)?
3. What provenance documentation practices and customer IP-warranty/indemnity caps are required before commercial release (`CNSL-04`, `CNSL-08`)?

---

## 5. Data, Corpus & Privacy Rights

### Confirmed Factual Evidence
- Personal development repositories contain non-commercial personal records (`rialu/seed_config.py`, personal docs/logs/CSVs in `mnemos`, and personal conversation/email/book ingestion scripts in `mnemos/ingest/`).
- No customer data exists in any repository, and none was accessed in this audit.
- Local-first single-organisation MVP architecture keeps customer projects, briefs, execution logs, and optional local memory on customer-controlled infrastructure rather than vendor-hosted servers.

### Open Questions for Irish-Qualified IP Counsel
1. Confirm clean-room repository/fixture separation required to guarantee zero personal or third-party copyrighted data contamination (`CNSL-07`).
2. Confirm whether purely local-first self-hosted distribution avoids GDPR Data Processor / DPA status for customer workload data (and identify which vendor touchpoints — licensing checks, crash reports, support tickets, billing — remain in scope as Controller) (`CNSL-07`).
3. Define required EULA / subscription disclaimers for customer-operated AI execution governance and encryption/export-control notices (`CNSL-08`).
