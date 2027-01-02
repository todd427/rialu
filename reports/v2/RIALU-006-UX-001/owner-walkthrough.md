# RIALU-006-UX-001 — 5-Minute Owner Walkthrough & Usability Trial

> **Owner testing status:** **`PENDING`** — Metrics below must only be filled in when the owner runs the trial. Do not pre-fill or estimate timings.

---

## 1. How to Launch & View from Your Machine

### On Tulip (loopback-only, no production data touched)
Option A — standard library HTTP server (exact command from brief):
```bash
cd /home/Projects/rialu-wt-006-ux-001
python3 -m http.server 8772 --bind 127.0.0.1 --directory ux/rialu-006
```

Option B — scoped prototype launcher (prints URL, enforces loopback-only, disables caching, stops cleanly with `Ctrl+C`):
```bash
cd /home/Projects/rialu-wt-006-ux-001
python3 ux/rialu-006/serve.py --host 127.0.0.1 --port 8772
```

### Viewing from a Laptop / Desktop via SSH Port Forwarding
From your local machine:
```bash
ssh -N -L 8772:127.0.0.1:8772 <your-user>@tulip
```
Then open in your local browser:
- **URL:** `http://127.0.0.1:8772/`
- Stop with `Ctrl+C` in both terminals when finished. All edits stay inside your browser's `localStorage` and can be cleared anytime via **Settings → Reset demo data**.

---

## 2. Five-Minute Trial Tasks (Plain Language)

Start on **Home** (`http://127.0.0.1:8772/#/home`) in normal desktop width, then optionally resize narrow or try mobile width.

1. **Task 1 — Morning check (target < 5 seconds)**
   - *Prompt:* Look at Home and say which experiments finished overnight and what their results were.
   - *Expected answer:* **Sparse Retrieval Memory Pruning** finished with a **Negative result**; **Citation Offset Indexer** **Passed**.
   - *Follow-up (≤ 2 clicks):* Open the negative result's project page and confirm you can see its full summary and return to Projects cleanly.

2. **Task 2 — Where to run next (target < 10 seconds)**
   - *Prompt:* Find the best machine for a 24 GB GPU training run, and note why the other three hosts are not recommended right now.
   - *Expected answer:* **Heather** is the recommended fit (22.4 GB VRAM free, 51 °C). **Clover** is busy / has GPU 1 reserved, **Bramble** is too hot (83 °C, 2 °C margin) with a missing CPU sensor (`Unknown`), and **Thistle** is a stale laptop (`Unknown`, never `0`).

3. **Task 3 — Capture an idea & test draft safety (target < 15 seconds)**
   - *Prompt:* Click **+ New idea** (or press `n`), type a one-sentence idea without filling in a title, project, or machine, close the dialog using **Keep draft & close**, visit **Ideas**, verify your draft is still there, then save it. Also reopen the deferred idea in the revisit queue.

4. **Task 4 — Review an outstanding decision & research disagreement (≤ 2 clicks)**
   - *Prompt:* From Home, open the pending decision proposal for Sparse Retrieval (`DEC-301`), then follow its link to **Research** (`NB-201` / `NB-202`) to check assistant disagreements, missing evidence, the unmerged same-name record, and try **Export Markdown**.

5. **Task 5 — Palettes, text size & scoped view preview (≤ 2 clicks for palette)**
   - *Prompt:* Switch palettes in the top bar (**Paper**, **Dark**, **Contrast**, back to **System**), open **Settings**, try `125%` or `150%` text size, and switch **Viewing scope** to **Research Assistant** to confirm restricted items and `Bramble` disappear cleanly. Click **Return to normal owner view** or **Reset demo data** when done.

---

## 3. Owner Trial Observation Sheet (To Be Completed by Owner)

| Task | Completed? (Y/N) | Actual Time (s) | Errors / Friction | Cognitive Load (1 easy – 5 hard) | Satisfaction (1 low – 5 high) | Owner Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Morning completed check & project result | *Pending* | *Pending* | *Pending* | *Pending* | *Pending* | |
| 2. Best machine & placement reasons | *Pending* | *Pending* | *Pending* | *Pending* | *Pending* | |
| 3. One-sentence idea & draft retention | *Pending* | *Pending* | *Pending* | *Pending* | *Pending* | |
| 4. Decision proposal & research notebook | *Pending* | *Pending* | *Pending* | *Pending* | *Pending* | |
| 5. Palette switch, text size & scope preview | *Pending* | *Pending* | *Pending* | *Pending* | *Pending* | |

### Key Questions for Owner Disposition
1. Does the overall visual hierarchy and tone feel calm and scannable enough for daily morning use, or should any section be denser / quieter?
2. Are the seven left-sidebar sections (**Home, Projects, Ideas, Research, Operations, Machines, Decisions**) the right everyday grouping?
3. Are the provenance `<details>` disclosures and the `Demo data • no live controls` indicator pitched at the right level of visibility?
4. Which changes (if any) are needed before approving this UX direction as the target design for `RIALU-006` integration?
