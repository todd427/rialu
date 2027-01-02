# RIALU-002 — Standalone Local Demo Launch & Walkthrough Instructions

> **Boundary Notice:** This demo runs strictly on loopback (`127.0.0.1`) over a **disposable temporary SQLite database** using **100% synthetic data**, zero network calls, zero live Mnemos/Git connectors, zero router mounts, zero infrastructure provisioning, and DEC-001 **`state="proposal"` only**. It never touches `./rialu.db`, `/data/rialu.db`, `main.py`, or `static/`.

---

## 1. Prerequisites

- Python `3.12+` (uses Python standard library + repository `v2_ideas/`, `v2_records/`, `slugs.py`, `db.py` only — **no third-party packages required**).
- Working directory: `/home/Projects/rialu-wt-002` (branch `dev/v2.0-rialu-002`).

## 2. Launch Command (Disposable Temp SQLite DB)

```bash
cd /home/Projects/rialu-wt-002
RIALU_TEST=1 TZ=UTC python3 -m v2_ideas.demo_app --host 127.0.0.1 --port 8765
```

Expected startup output:
```text
RIALU-002 standalone local demo running at http://127.0.0.1:8765/
Disposable SQLite DB: /tmp/rialu-002-demo-xxxxxx/rialu_002_demo.db
Boundary: synthetic data only · proposal-only decisions · zero network · Ctrl+C to stop.
```

Then open **`http://127.0.0.1:8765/`** in a local browser. Press `Ctrl+C` in the terminal to stop and automatically delete the temporary SQLite database.

*(Optional: pass `--db-path /tmp/my_disposable_002.db` if you want to inspect the SQLite file after stopping, or `--no-seed` to start from an empty v2-initialised disposable DB.)*

## 3. Keyboard-Operable Walkthrough Checklist

1. **Skip Link & Palette / Text Scale Controls:**
   - Press `Tab` immediately on page load -> `Skip to main content` link becomes visibly focused with a `3px` focus outline.
   - Switch **Colour Palette** between `System`, `Dark`, `Light`, `Paper`, and `Contrast`.
   - Switch **Text Size** (`100%`, `125%`, `150%`) and narrow the viewport to verify clean reflow.
2. **1. Idea Capture (No Project / Repo / Machine Required):**
   - Inspect the seeded primary one-sentence idea (captured with `title=None`, derived display title).
   - Submit a new one-sentence idea without a working title and confirm it persists immediately in the list.
3. **2. Investigation Notebook & Contradictory Contributions:**
   - Open tab `2. Investigation Notebook & Disagreements`.
   - Verify the **Contradictory Claims & Preserved Originals** section shows both `synth-assistant-alpha` (`synth-codex`) and `synth-assistant-beta` (`synth-claude`) alongside `alpha`'s v2 revision without overwriting either original.
   - Verify **Missing Evidence & Unavailable Sources** keeps both the missing citation (`mnemos:synth:archived-2024-baseline`) and the missing NVMe SMART write-amplification entry visible.
   - Verify **Commercial Assessment** displays `Not provided (optional)`.
4. **3. Synthetic Related-Record Recall:**
   - Open tab `3. Synthetic Recall` and press **Run Scoped Synthetic Recall**.
   - Inspect explicit **Why matched** reasons (`Shared citation`, `Shared tag`, `Shared substantive term`) and verify the name-only collision (`Offline Notebook Indexing Memory`) is explicitly flagged **`Name-Only Overlap — Never Auto-Merged`**.
5. **4. Decision Proposal & Deferred Revisit Queue:**
   - Open tab `4. Decision Proposal & Revisit`.
   - Inspect the immutable proposal history showing **Rev 1 (`defer`)** -> **Reopened** -> **Rev 2 (`extend_existing`)**, both marked **`Status: proposal — pending_private_owner_approval`**.
   - Use Tab/Arrow keys to navigate all five radio choices inside the `<fieldset>` (`create`, `extend_existing`, `investigate_further`, `defer`, `abandon`), check reviewed evidence boxes, and submit a proposal.
   - Filter the **Deferred Items Revisit Queue** by tag (`q1-review`) or UTC date (`2027-02-01T00:00:00.000Z`), then activate **Reopen idea** to verify reopening persists without rewriting prior proposal history.
6. **5. Scoped Search, Export & Restricted Canary Exclusion:**
   - In the top bar, verify **Synthetic Access Scope** is `Owner`. Under tab `5. Scoped Search & Export`, search for `CANARY-RESTRICTED-OWNER-NOTE-RIALU002` -> visible to Owner.
   - Switch **Synthetic Access Scope** to `Scoped Research Assistant (synthetic · excludes restricted)` and re-run the exact same search -> **`Visible matches: 0`**, zero restricted snippets, zero count leakage.
   - Click **Generate Scoped Markdown Export** and **Generate Scoped JSON Export** as `Scoped Research Assistant` -> verify `CANARY-RESTRICTED-OWNER-NOTE-RIALU002` is completely absent.
   - Switch to `Read-Only Public-Safe Viewer` and attempt to capture an idea -> verify clear `role="alert"` HTTP 403 error feedback and zero mutations.
7. **6. Accessibility & Limits Disclosure:**
   - Open tab `6. Accessibility & Limits` to review what is verified by automated structural checks versus what still requires manual screen-reader and WCAG 2.2 AAA human evaluation in `RIALU-006`.
