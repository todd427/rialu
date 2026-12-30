# Wave 9 — corrective workstreams
Registration branch dev/v2.0-wave9-spec; exact registration commit supplied by owner in launch instructions. Parent 1283758e4d47e2ec4f4eeef7869e9308681963bf. See owner-disposition-wave8-2026-12-30.md.

| Brief | Host | Execution branch | Worktree | Gate |
|---|---|---|---|---|
| RIALU-001-R4 | Tulip | dev/v2.0-rialu-001-r4 | /home/Projects/rialu-wt-001-r4 | ready |
| RIALU-000-R5 | Poppy | dev/v2.0-rialu-000-r5 | /home/Projects/rialu-wt-000-r5 | ready |
| RIALU-000-R5-REVIEW | Iris | dev/v2.0-rialu-000-r5-review | /home/Projects/rialu-wt-000-r5-review | parked pending owner release with exact R5 report and tested SHA/tree |

First two may run simultaneously; do not launch the third yet. No cross-merges. Mandatory preflight: print hostname (case-insensitive comparison), pwd, exact brief ID/path/status, current branch and full registration SHA; compare to owner launch assignment before any writes/merges. Stop if mismatched, existing execution branch/worktree, dirty or unexpected state, missing exact input, or inadequate CPU/disk headroom. Never substitute another brief or silently override host. Preserve all sibling worktrees and branches, including original divergent R3 candidates. CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1, unset RIALU_DB and use only disposable DB/storage; network only Git fetch/push. No production/live access. Push only assigned execution branch, verify remote full SHA, stop for owner assessment. Registration holds apply throughout.
