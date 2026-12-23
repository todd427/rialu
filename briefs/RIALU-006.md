# RIALU-006 — Accessible workspace and selectable palettes
**Status:** not-started

Registered 22 December 2026 on `dev/v2.0`. Prerequisites — 002, 003, 004, 005.

Read the [Rialú v2.0 PRD](../docs/rialu-prd-v2.md) and follow its common execution contract, evidence rules and review gates. Execute only when assigned against recorded prerequisite revisions.

## Objective

Deliver one coherent browser-first operator experience and an accessible private control view. Make the first interaction useful on a laptop as well as a large display.

## Work

1. Build a single navigation hierarchy for all PRD views. Start at Overview with decisions and changes since review. Provide New, search, filters, stable detail links and return navigation. Show a short task description alongside reference codes. Enable the complete idea-to-project journey, machine selection, run inspection and read-only queue and history. Add accessible empty, offline, unavailable, stale, permission and partial-data states.
2. Use shared design tokens and scalable text. Provide Dark, Light, Paper, Contrast and System, with persisted preferences and system changes. Keep status words, icon shape and colour redundant. Any landscape artwork is decorative, quiet and removable. Provide density, spacing and text preferences. Include an accessible table or text alternative for every graph.
3. Private actions require an independently trusted interface and unambiguous scope confirmation. Hosted clients show only authorised activity and proposals. Integrate safe infrastructure summaries showing cost periods, dependencies and copy versus tested recovery status. Make the public showcase a separate review destination with no bundled private data.
4. Cover browser notifications, decision focus, keyboard shortcuts with disable/remap options, native integration parity and multi-window session continuity. Preserve drafts and focus on live updates. No focus theft, unexpected dispatch or automatic review acknowledgement.
5. Surface P04a in the morning overview with a count of new and unresolved potentially abandoned workloads and a separate coverage summary. Link to a fleet report in Operations filtered by machine, project, workload type and review state. Show the same finding on the machine page. Explain why it was flagged, what resources it uses and when evidence was last fresh. Offer acknowledgement and a time-limited “Expected work” disposition through the authorised review path. Do not expose cleanup actions in this report.
6. For P06a, use fixtures in Queue to answer “Where can this run and why?” Compare ranked hosts and devices, remaining resources, thermal margins, conflicting research windows and evidence freshness. Link to Machines and show the next review trigger if deferred. Distinguish a recommendation from a reservation, approval and dispatch. Explain exclusions without disclosing other projects' details.

## Acceptance

- G1. Walk through capture, investigation, import, filtered concurrent runs, negative-result review, lost connectivity and accessible emergency status with only a keyboard. Restore focus after every dialog. Test deep links.
- G2. Target WCAG 2.2 AAA across entire pages and complete processes. Use at least 7 to 1 normal text contrast, 4.5 to 1 large text, 3 to 1 meaningful non-text contrast and 44 by 44 CSS pixel targets with documented applicable exceptions. Verify focus visibility and non-obscuration, forced colours, 200% text resizing, 320 CSS pixel reflow, text spacing, reduced motion and readable terminology.
- G3. Test all palettes including both System outcomes, relevant interaction states and responsive sizes. Include automated checks, browser screenshots of synthetic data, human keyboard review, screen-reader results, cognitive and reading review, and a per-criterion matrix including justified inapplicability.
- G4. Record outstanding manual checks as unverified. No AAA claim or full acceptance with missing applicable evidence. Supply a fixture-only review launcher and compare workflows to the v1/Faire capability matrix.
- G5. With keyboard and screen reader, trace P04a from Overview to the filtered fleet report and machine evidence. Verify review, exception expiry, stale coverage and resolution without losing focus or double-counting a container's children.
- G6. Using only the keyboard, compare an eligible placement with a hot machine and a cool but reserved one. Verify accessible explanations for stale data, a pinned job that must wait and a changed recommendation requiring new approval.
