# RIALU-C001-A — Provenance, Evidence Manifest & Work Log (W0)

**Brief:** [briefs/RIALU-C001-A.md](../../../briefs/RIALU-C001-A.md)  
**Date:** 2026-12-24  
**Registration Branch & Commit Verified:** `origin/commercial/readiness` @ `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f`  
**Prerequisite C001 Evidence Commit Verified:** `origin/commercial/c001` @ `5ead813d8c4d9adb77c8dfe75b26f8da38011c20`  
**Execution Branch:** `commercial/c001-a` (fresh isolated CPU-only worktree created from `d54e9f3f`)  
**Final Remote Commit SHA:** *Recorded in the handoff message outside this commit (per PRD common contract §4).*

---

## 1. Verified Prerequisite & Baseline Provenance

### 1.1 Registration & C001 Verification (via `git show`)
- Verified `origin/commercial/readiness` HEAD equals `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (`Record C001 and C002 owner acceptance and preserve commercial release gates`), parent `ed78d93` (`Register commercial readiness follow-ons and gated reconciliation`).
- Verified completed C001 evidence at `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` via `git show`:
  - `5ead813d:reports/commercial/RIALU-C001/report.md` (288 lines, `PASS_ENGINEERING`, registration `1b316f6637ba1a4113b7f5ce7df99ec5da5f94bb`)
  - `5ead813d:reports/commercial/RIALU-C001/evidence-manifest.json` (239 lines, valid JSON, 7 primary + 6 supporting pinned repositories)

### 1.2 Re-Pinned Repository Verification (2026-12-24 ~18:53 UTC vs C001 Baseline)

All 12 audited ecosystem repository default branches were re-checked via `git ls-remote` against `origin`. **Zero default-branch drift occurred since C001:**

| Repository | Default Branch | C001 Pinned SHA | C001-A Re-Verified SHA | Drift vs C001 | Glicra MVP Boundary |
| --- | --- | --- | --- | :---: | --- |
| `rialu` | `main` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | `8ca353fc3fbabf50e3c4757283767caea7bfabb8` | None | **In Scope (Core + `agent/`)** |
| `timire` | `main` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` | `2cee19fcaa45b3bfb99b5e7002542e90b86163cd` | None | **In Scope (Core)** |
| `foxxe-mcp` | `main` | `3e6912074d9519ff23e57801714e8de8b5129e34` | `3e6912074d9519ff23e57801714e8de8b5129e34` | None | **In Scope (Shared Lib, MIT)** |
| `git-mcp` | `master` | `c9c9d553acdb599a788fb9ac5d0752348ad871a3` | `c9c9d553acdb599a788fb9ac5d0752348ad871a3` | None | **Optional / Conditional** |
| `mnemos` | `master` | `11449808fc2d2d844185df93c60d83c21d5b03e5` | `11449808fc2d2d844185df93c60d83c21d5b03e5` | None | **Hosted Excluded / Reuse Blocked** |
| `faire` | `main` | `2aefa83fb66853562435bccf430a5443f96bf8fd` | `2aefa83fb66853562435bccf430a5443f96bf8fd` | None | **Excluded (Brand Retired)** |
| `taisce` | `main` | `d819a38194ac4229706ce76a585796b4dce80365` | `d819a38194ac4229706ce76a585796b4dce80365` | None | Excluded (Internal) |
| `teas` | `main` | `bb4bc4c81d55218bfc01a7feaa1e356beb90efdb` | `bb4bc4c81d55218bfc01a7feaa1e356beb90efdb` | None | Excluded (Internal) |
| `feith` | `main` | `ab6e7501d0ce6c6a3899943a8a619dc339bb67a1` | `ab6e7501d0ce6c6a3899943a8a619dc339bb67a1` | None | Excluded (Docs-Only) |
| `rian` | `main` | `3ef5373ad220a6e587a4fd50883f03d5837ed951` | `3ef5373ad220a6e587a4fd50883f03d5837ed951` | None | Excluded (Internal) |
| `suim` | `main` | `f7f22479bf5ba3092263f8353beeb0ddfd4bd7ab` | `f7f22479bf5ba3092263f8353beeb0ddfd4bd7ab` | None | Excluded (Internal) |
| `sentinel` | `main` | `e0d113de226e16ccc03ded8c4237218cce99bcd1` | `e0d113de226e16ccc03ded8c4237218cce99bcd1` | None | Excluded (Internal) |

**Non-Default Branch Advances Re-Pinned Honestly:**
- `origin/commercial/readiness`: advanced `1b316f6` → `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` (owner acceptance & follow-on brief registrations).
- `origin/dev/v2.0`: advanced `b7edaa8` → `fd6522ad2e159dde22369f55580bbd8d0f72e3fe` (preliminary v2 capability reconciliation & `RIALU-AUDIT-001`; no source code or licence mutations affecting C001-A).

---

## 2. New Evidence Gaps & Facts Uncovered in C001-A (Delta Beyond C001)

| Finding | Component(s) | Significance for C001-A |
| --- | --- | --- |
| **Zero third-party human contributors verified** | All 6 primary repos | Confirmed via full `git shortlog` and `Co-Authored-By:` extraction; eliminates external human contractor CLA risk while focusing chain-of-title on founder-to-entity assignment (`BLK-IP-01`). |
| **Pervasive AI `Co-Authored-By:` trailers quantified** | All 6 primary repos (`rialu` 51.6%, `faire` 92.2%, `foxxe-mcp` 57.7%, `timire` 41.7%, `git-mcp` 13.6%, `mnemos` 12.3%) | Materially strengthens counsel briefing on Irish CRRA 2000 / EU / USCO authorship rules (`CNSL-04`, `BLK-IP-03`). |
| **Additional external CDN JS/CSS assets identified** | `rialu/static/term.html` (`xterm@5.3.0`, `xterm-addon-fit@0.8.0` via jsDelivr) | Must be bundled locally with MIT attribution (or deprecated when hosted shell is removed under P08) (`BLK-IP-07`). |
| **Conflicting historical entity-status notices corroborated** | Multiple repo docs & metadata | Escalated to private counsel pack (`CNSL-01`, `IP-PRIV-07`, `BLK-IP-01`) without disclosing private entity specifics in public Git. |
| **Incomplete Rust verification preserved as deferred blocker** | `faire` (460 crates) / `teas` (524 crates) | Explicitly carried as `BLK-IP-11` so future desktop-shell re-entry cannot silently bypass SPDX/LGPL verification. |

---

## 3. Private Storage Custody & Availability Manifest

| Opaque Artifact ID | Contents Summary | Custody Location Class | Status | In Public Git? |
| --- | --- | --- | --- | :---: |
| `RIALU-C001-private-findings` (`SEC-PRIV-01..12`, `IP-PRIV-01..06`) | C001 private security and IP findings ledger | Owner-controlled local storage outside Git | **AVAILABLE** | **NO** |
| `RIALU-C001-A-private-counsel-pack` (`CNSL-01..08`, `IP-PRIV-01..08`) | C001-A confidential Irish IP counsel instruction pack, entity/chain-of-title facts, exact git authorship tables, and pre-instruction owner checklist | Owner-controlled local storage outside Git | **AVAILABLE** | **NO** |

---

## 4. Work Log & Execution Constraints Verification

### 4.1 Work Log (2026-12-24 UTC)
1. Fetched `origin`, verified registration commit `d54e9f3f8345211c77b83d6397d4aa82fdcfca2f` on `origin/commercial/readiness`, and verified C001 evidence commit `5ead813d8c4d9adb77c8dfe75b26f8da38011c20` via `git show`.
2. Created isolated CPU-only worktree and branch `commercial/c001-a` from `d54e9f3f`, preserving all existing worktrees (`main`, `commercial/c001`, `commercial/c002`).
3. Re-verified all 12 ecosystem repository `origin` HEAD SHAs (confirming zero default-branch drift) and recorded `origin/dev/v2.0` (`fd6522a`).
4. Inspected copyright/license notices, binary/data assets, `Co-Authored-By:` trailers, committer lists, and `static/term.html` CDN references across pinned repositories.
5. Authored private owner/counsel instruction pack outside Git (`CNSL-01`–`CNSL-08`) and public safe deliverables (`report.md`, `rights-inventory-summary.md`, `decision-and-blocker-register.md`, `evidence-manifest.md`), and updated `briefs/RIALU-C001-A.md` status to `done` (engineering preparation complete; owner review & legal clearance `PENDING`).
6. Ran automated public-disclosure redaction verification across all staged files before committing and pushing `origin/commercial/c001-a`.

### 4.2 Contract Constraints Verification
- [x] CPU-only isolated worktree (`commercial/c001-a`) created from verified registration commit `d54e9f3f`.
- [x] Read-only source research only; zero changes to repository licences, production code, tests, sibling briefs, PRD, or external repositories.
- [x] Zero legal clearance asserted; zero trademark availability representations made; zero implicit licence grants.
- [x] Zero external counsel contacted; zero purchases, filings, incorporations, or expenditures incurred.
- [x] Private company-specific findings and counsel pack stored strictly outside Git; automated redaction scan passed with 0 hits.
- [x] Sibling worktrees and running services completely untouched; no merge to `main` or `commercial/readiness`.
