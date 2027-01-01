# Wave 11 — actionable workspace, evidence/intent seam, coder adapters
Registration branch dev/v2.0-wave11-spec based on exact Wave 10 registration 6c25ffe8a7b2952a6db50dd522d47a268be8f05c. Obtain the exact full registration SHA from the owner launch instruction; do not use a moving tip or a different brief.

| Ready brief | Assigned host | Execution branch | Isolated worktree |
|---|---|---|---|
| RIALU-006-UX-002 | Tulip | research/rialu-006-ux-002 | /home/Projects/rialu-wt-006-ux-002 |
| RIALU-OPS-001 | Poppy | dev/v2.0-rialu-ops-001 | /home/Projects/rialu-wt-ops-001 |
| RIALU-CODER-001 | Iris | research/rialu-coder-001 | /home/Projects/rialu-wt-coder-001 |

Concurrent independent branches, no cross-merges. G0: hostname case-insensitive, exact path/branch/brief and status, exact registration full SHA, git status, pinned Git refs and trees, sibling worktree cleanliness/headroom; stop on mismatch or existing unexpected branch/worktree, no resets/force push/substitution. Existing AGY sessions and processes preserved. CPU-only (CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1); unset RIALU_DB RIALU_DEMO_DB RIALU_WORKSPACE_DB. Temporary isolated DB/HOME/storage; no production DB, actual fleet agent, cloud or credential access. Network only git fetch/push and reading public vendor documentation if available; no installs, provider sessions or billing. Tests must use fake binaries and fake secrets only; do not source Taisce or environment secrets. Never terminate unrelated processes or bind to nonloopback. Stop after report committed/pushed to assigned branch with local==remote SHA, clean worktree, exact tested tree + manifest. No automatic release on PASS. Preserve reports, historical tests and frozen artifacts; don't alter shared registration or other briefs.
Each branch reads owner-disposition-wave10-2027-01-01.md and wave11-operations-contract.md plus PRD; use the sanitized reference design for interaction intent only. No real snapshots/private notes in Git; synthetic fixtures clearly distinguish demonstration.
