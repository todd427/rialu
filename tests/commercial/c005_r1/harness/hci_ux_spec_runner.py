"""HCI/UX harness validation aligned with RIALU-PROD-001 timing rules.

Self-tests monotonic non-overlapping active-time interval accounting and enforces
that unexecuted browser/manual AT evidence blocks any WCAG 2.2 AAA or usability claim.
"""

from __future__ import annotations

from typing import Any


def compute_non_overlapping_active_seconds(intervals: list[tuple[float, float]]) -> float:
    """Compute union length of monotonic active-human intervals without double-counting overlaps.

    Follows RIALU-PROD-001 §5: do not sum overlapping human intervals.
    """
    cleaned: list[tuple[float, float]] = []
    for start, end in intervals:
        if end < start:
            raise ValueError(f"Non-monotonic interval: ({start}, {end})")
        if end > start:
            cleaned.append((float(start), float(end)))
    if not cleaned:
        return 0.0
    cleaned.sort(key=lambda pair: (pair[0], pair[1]))
    merged: list[list[float]] = [[cleaned[0][0], cleaned[0][1]]]
    for start, end in cleaned[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return round(sum(end - start for start, end in merged), 3)


def evaluate_wcag_aaa_claim_eligibility(checklist: list[dict[str, Any]]) -> dict[str, Any]:
    """Strict conformance rule: ANY UNVERIFIED or FAIL criterion blocks WCAG 2.2 AAA claims."""
    unverified = [c["id"] for c in checklist if c["current_runtime_status"] == "UNVERIFIED"]
    failed = [c["id"] for c in checklist if c["current_runtime_status"] == "FAIL"]
    return {
        "wcag_2_2_aaa_claim_permitted": len(unverified) == 0 and len(failed) == 0,
        "unverified_criteria": unverified,
        "failed_criteria": failed,
        "status": "BLOCKED_MANUAL_AND_RUNTIME_UNVERIFIED" if (unverified or failed) else "ELIGIBLE",
    }


def evaluate_stage_b_readiness(hci_plan: dict[str, Any]) -> dict[str, Any]:
    """Verify Stage B tasks are honestly marked NOT_RUN during G0-G2 preparation."""
    tasks = hci_plan["stage_b_manual_usability_and_at"]["tasks"]
    not_run = [t["task_id"] for t in tasks if t["status"] == "NOT_RUN"]
    return {
        "total_tasks": len(tasks),
        "not_run_tasks": not_run,
        "all_unexecuted_marked_not_run": len(not_run) == len(tasks),
        "human_usability_claim_permitted": False,
        "prod_001_duplication_prevented": hci_plan["prod_001_non_duplication_contract"][
            "do_not_duplicate_comparative_4_arm_trial"
        ],
    }
