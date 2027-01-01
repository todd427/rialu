# RIALU-006-UX-002 — 5-Minute Owner Walkthrough Trial

**Purpose:** Validate the action-first Wave 11 operational workspace candidate (`ux/rialu-006-ops/`) with real owner feedback before any integration into backend/coder tracks.  
**Status:** Owner trial **PENDING** (no human timing or usability claims have been recorded).

## Launch on Tulip

```bash
cd /home/Projects/rialu-wt-006-ux-002
unset RIALU_DB RIALU_DEMO_DB RIALU_WORKSPACE_DB
CUDA_VISIBLE_DEVICES="" TZ=UTC python3 ux/rialu-006-ops/serve.py --host 127.0.0.1 --port 8773 --port-fallback
```

From your workstation:
```bash
ssh -N -L 8773:127.0.0.1:8773 <user>@tulip
```
Open `http://127.0.0.1:8773/` (press `Ctrl+C` on Tulip when finished).

---

## Suggested 5-Minute Owner Tasks

1. **Review & decide from default `Needs action` (~1 min):**
   - Confirm the landing view shows action item counts (`9`), not project totals (`168`), and visible `44px` action buttons without horizontal scrolling at your normal window / split-pane width (~1000 px).
   - Click **Review & approve →** on `DEMO-AUTHORITY` (1 click). Check the offline-scope boundary warning, record a simulated bounded accept, then click **Reopen for review (new event)** to confirm append-only history and immutable scientific verdict.
2. **Verify blocked-gate protection & follow-on queue behavior (~1 min):**
   - Click **Resolve / plan fix →** on `DEMO-SCALE` (`FAIL / Adoption withheld`). Confirm acceptance is unavailable.
   - Click **Start corrective follow-on**, then click **Cancel** — confirm `DEMO-SCALE` remains in `Needs action`.
   - Re-open and submit the follow-on (`Preview launch (hold intent)`) — confirm it creates a held work-intent receipt, updates the queue, and opens the simulated session.
3. **Inspect chat handoff, sessions, MCode hold & unknown discovery (~1 min):**
   - Click **Incoming** in the top bar and open an editable handoff draft (confirm no forced repository creation).
   - Go to **Sessions**: try resuming `DEMO-SCALE` (MCode) to see the unsupported headless-resume hold, try **Cross-coder / worker handoff**, and click **Discover session** on `DEMO-AGENT` to verify exact-identity protection.
   - Switch to **Operations & P04a alerts** inside Sessions to verify observation-only findings with zero cleanup actions.
4. **Check Machines, P06a recommendations & per-worker auth (~1 min):**
   - Go to **Machines**: verify all 7 Firstlight floral workers, Rose policy exclusion, Lava stale unknown telemetry, Daisy unknown vs zero sensor, and the P06a placement explanation.
   - Click **Coders & sign-ins** on **Iris**, open **Codex**, and verify user-action hold / Taisce reference options with no password or API-token fields.
5. **Check palettes, preserved Ideas & Research, and server-enforced scope (~1 min):**
   - Toggle palettes (`System`, `Light`, `Dark`, `Paper`, `Contrast`) from the top bar.
   - Open **Projects → Ideas & Research** to check one-sentence capture and research notebooks.
   - Open **Settings**, switch scope to **Scoped contributor**, and verify `Vespera Private Canary` disappears from counts, lists, and exports.

## Owner Feedback Fields (To Be Completed Only by Owner)
- **Disposition:** `[ ] ACCEPTED` · `[ ] REVISION_REQUESTED`
- **Layout / Split-Pane Clarity:** *(notes)*
- **Decision / Follow-On Flow:** *(notes)*
- **Sessions / Machines / Auth Flows:** *(notes)*
- **Requested Adjustments Before Integration:** *(notes)*
