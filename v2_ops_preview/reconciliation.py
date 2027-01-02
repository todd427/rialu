"""
v2_ops_preview/reconciliation.py — Identity-based brief & portfolio evidence
reconciliation engine for Wave 11 operations-preview (`ops-preview/0.1`).

KEY INVARIANTS:
- Reconciles projects, briefs, and duplicate evidence strictly by stable UID /
  identity tuple (`(brief_uid, commit, report_path, classification)`), NEVER by
  display text or mutable slug/alias.
- Primary / deployed host is NEVER used as execution host.
- Project phase "running" or a Git registration commit NEVER creates a live
  execution observation; missing or stale worker telemetry reconciles to
  `state="unknown"`.
- Conflicting records (e.g. PASS vs FAILED reports or registration vs report
  mismatch) are explicitly surfaced in `conflicts` and `source_mismatch`,
  preserving original evidence rather than dropping or relabelling verdicts.
- Explicit action derivation: `review`, `unresolved_blocker`, `auth_required`,
  `permission_required`, `missing_evidence`, or `none`.
- Routine accepted/dismissed/deferred/follow-on items leave `attention_count`
  ONLY when backed by an audited, valid-scope, durable receipt in the ledger
  (and for `follow_on`, ONLY when `linked_intent_uid` is durably present; and
  for `defer`, ONLY while `as_of_utc < revisit_at`).
- `attention_count` counts unresolved scoped brief actions, NOT projects.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from v2_ops_preview.contracts import (
    UNACCEPTABLE_VERDICTS,
    PreviewScope,
    parse_strict_utc,
)


def _evidence_identity_key(rec: dict[str, Any]) -> tuple[str, str, str, str]:
    """Stable identity tuple for deduplicating identical evidence across sources."""
    return (
        str(rec.get("brief_uid") or ""),
        str(rec.get("classification") or "unverified"),
        str(rec.get("commit") or ""),
        str(rec.get("report_path") or ""),
    )


def _reconcile_execution_observation(
    brief_obs: list[dict[str, Any]],
    as_of_dt: datetime,
) -> dict[str, Any]:
    """Derive observed execution state strictly from worker observations.

    Never infers execution state from Git registration, report worker,
    project phase, or project primary/deployment host!
    """
    if not brief_obs:
        return {
            "state": "unknown",
            "worker_uid": None,
            "observed_at": None,
            "freshness": "absent",
            "source": "none",
            "auth_state": "unknown",
            "permission_hold": False,
        }

    # Sort deterministically by observed_at descending, then observation_uid
    def _sort_key(item: dict[str, Any]) -> tuple[datetime, str]:
        return (
            parse_strict_utc(item["observed_at"], field_name="observed_at"),
            str(item.get("observation_uid") or ""),
        )

    latest = max(brief_obs, key=_sort_key)
    obs_dt = parse_strict_utc(latest["observed_at"], field_name="observed_at")
    age_s = (as_of_dt - obs_dt).total_seconds()
    stale_after = float(latest.get("stale_after_seconds") or 300.0)

    if age_s > stale_after:
        return {
            "state": "unknown",
            "worker_uid": latest.get("worker_uid"),
            "observed_at": latest["observed_at"],
            "freshness": "stale",
            "age_seconds": round(age_s, 1),
            "source": str(latest.get("source") or "worker_observation"),
            "auth_state": "unknown",
            "permission_hold": False,
            "uncertainty_note": "Worker observation is stale; live process state is unknown.",
        }

    return {
        "state": str(latest.get("state") or "unknown"),
        "worker_uid": latest.get("worker_uid"),
        "observed_at": latest["observed_at"],
        "freshness": "fresh",
        "age_seconds": round(max(age_s, 0.0), 1),
        "source": str(latest.get("source") or "worker_observation"),
        "auth_state": str(latest.get("auth_state") or "unknown"),
        "permission_hold": bool(latest.get("permission_hold", False)),
    }


def _deduplicate_and_analyze_evidence(
    brief_reg: dict[str, Any],
    raw_evidence: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Optional[str], list[str], bool]:
    """Reconcile evidence by identity, detect conflicts and source mismatches."""
    by_id: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    duplicates_collapsed = 0

    # Deterministic order: primary git_report_fixture before mirror sources, then evidence_ref
    ordered = sorted(
        raw_evidence,
        key=lambda r: (
            0 if r.get("source") == "git_report_fixture" else 1,
            str(r.get("observed_at") or ""),
            str(r.get("evidence_ref") or ""),
        ),
    )

    for rec in ordered:
        key = _evidence_identity_key(rec)
        if key in by_id:
            # Same identity tuple -> reconcile without duplicating; record mirror provenance
            existing = by_id[key]
            mirrors = existing.setdefault("corroborating_sources", [])
            src_name = str(rec.get("source") or "unknown")
            if src_name not in mirrors and src_name != existing["source"]:
                mirrors.append(src_name)
            # If two identical-identity records somehow disagree on verdict, flag conflict!
            if rec.get("verdict") != existing.get("verdict"):
                existing.setdefault("identity_verdict_conflict", []).append(rec.get("verdict"))
            duplicates_collapsed += 1
        else:
            entry = {
                "evidence_ref": str(rec["evidence_ref"]),
                "source": str(rec.get("source") or "unknown"),
                "ref": rec.get("ref"),
                "commit": rec.get("commit"),
                "report_path": rec.get("report_path"),
                "observed_at": rec.get("observed_at"),
                "last_checked": rec.get("last_checked"),
                "classification": str(rec.get("classification") or "unverified"),
                "verdict": rec.get("verdict"),
                "failed_gates": list(rec.get("failed_gates") or []),
                "execution_worker_uid": rec.get("execution_worker_uid"),
                "summary": str(rec.get("summary") or ""),
                "corroborating_sources": [],
            }
            by_id[key] = entry

    reconciled_refs = list(by_id.values())
    reports = [e for e in reconciled_refs if e["classification"] == "report"]

    conflicts: list[dict[str, Any]] = []
    source_mismatch = False

    # Check report verdict conflicts across distinct commits/reports
    distinct_report_verdicts = sorted({str(r["verdict"]) for r in reports if r.get("verdict")})
    if len(distinct_report_verdicts) > 1:
        source_mismatch = True
        conflicts.append({
            "kind": "conflicting_report_verdicts",
            "detail": f"Multiple distinct report verdicts recorded: {', '.join(distinct_report_verdicts)}",
            "evidence_refs": [r["evidence_ref"] for r in reports],
        })

    for r in reconciled_refs:
        if r.get("identity_verdict_conflict"):
            source_mismatch = True
            conflicts.append({
                "kind": "identity_verdict_conflict",
                "detail": f"Conflicting verdicts for identical evidence {r['evidence_ref']}",
                "evidence_refs": [r["evidence_ref"]],
            })

    # Check registration vs report status mismatch
    reg_state = str(brief_reg.get("registration_state") or "unknown")
    if reg_state == "done" and not reports:
        source_mismatch = True
        conflicts.append({
            "kind": "done_without_report",
            "detail": "Brief registration state is 'done' but no verified report artifact was found.",
            "evidence_refs": [r["evidence_ref"] for r in reconciled_refs],
        })
    if reg_state == "ready" and reports:
        source_mismatch = True
        conflicts.append({
            "kind": "registration_report_mismatch",
            "detail": "Brief registration still shows 'ready' while report evidence already exists.",
            "evidence_refs": [r["evidence_ref"] for r in reports],
        })

    # Aggregate failed gates & verdict (never erase failed gates!)
    failed_gates: list[str] = []
    for r in reports:
        for g in r.get("failed_gates") or []:
            if g not in failed_gates:
                failed_gates.append(g)

    verdict: Optional[str] = None
    if len(distinct_report_verdicts) > 1:
        # Preserve conflict: if any report failed/blocked/withheld, surface worst-case blocker!
        for severe in ("FAILED", "BLOCKED", "WITHHELD"):
            if severe in distinct_report_verdicts:
                verdict = severe
                break
        if verdict is None:
            verdict = "CONFLICTING"
    elif len(distinct_report_verdicts) == 1:
        verdict = distinct_report_verdicts[0]
    elif reg_state == "blocked":
        verdict = "BLOCKED"
    elif not reports and reg_state == "done":
        verdict = "UNVERIFIED"

    return reconciled_refs, conflicts, verdict, failed_gates, source_mismatch


def _derive_action(
    *,
    brief_reg: dict[str, Any],
    exec_obs: dict[str, Any],
    evidence_refs: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
    verdict: Optional[str],
    failed_gates: list[str],
    source_mismatch: bool,
) -> dict[str, Any]:
    """Derive explicit next_action and scientific acceptance admissibility."""
    if brief_reg.get("is_archived"):
        return {
            "action_kind": "none",
            "label": "Archived",
            "reason": "Historical archived brief; no active operator action required.",
            "admissible_for_accept": False,
            "blocking_reasons": ["Archived historical record."],
        }

    blocking_reasons: list[str] = []
    if failed_gates:
        blocking_reasons.append(f"Failed gate(s) intact: {', '.join(failed_gates)}.")
    if verdict and verdict.upper() in UNACCEPTABLE_VERDICTS:
        blocking_reasons.append(f"Verdict {verdict!r} is not admissible for scientific acceptance.")
    if source_mismatch:
        blocking_reasons.append("Conflicting or incomplete source evidence detected.")

    # Priority 1: Auth hold
    if exec_obs.get("auth_state") == "expired":
        blocking_reasons.append("Worker coder authentication expired.")
        return {
            "action_kind": "auth_required",
            "label": "Re-authenticate coder on worker",
            "reason": f"Worker {exec_obs.get('worker_uid')} reports expired coder authentication.",
            "admissible_for_accept": False,
            "blocking_reasons": blocking_reasons,
        }

    # Priority 2: Permission hold
    if exec_obs.get("permission_hold") or any(
        e.get("classification") == "worker" and "permission" in e.get("summary", "").lower()
        for e in evidence_refs
    ):
        blocking_reasons.append("Pending permission profile decision.")
        return {
            "action_kind": "permission_required",
            "label": "Review permission hold",
            "reason": "Worker reported a permission profile hold requiring operator review.",
            "admissible_for_accept": False,
            "blocking_reasons": blocking_reasons,
        }

    # Priority 3: Unresolved blocker / failed gate / withheld / blocked verdict
    if failed_gates or (verdict and verdict.upper() in {"BLOCKED", "FAILED", "WITHHELD"}):
        return {
            "action_kind": "unresolved_blocker",
            "label": "Resolve blocker / plan follow-on",
            "reason": "Blocked, withheld, or failed gate remains intact; cannot accept scientifically.",
            "admissible_for_accept": False,
            "blocking_reasons": blocking_reasons or ["Blocked/failed/withheld verdict."],
        }

    # Priority 4: Missing evidence or unresolved source conflict
    reports = [e for e in evidence_refs if e["classification"] == "report"]
    if (brief_reg.get("registration_state") == "done" and not reports) or conflicts:
        blocking_reasons.append("Verified non-conflicting report evidence is missing.")
        return {
            "action_kind": "missing_evidence",
            "label": "Inspect missing or conflicting evidence",
            "reason": "Registration/report mismatch or missing verification report.",
            "admissible_for_accept": False,
            "blocking_reasons": blocking_reasons,
        }

    # Priority 5: Admissible verified passing report awaiting owner review
    if reports and verdict and verdict.upper() not in UNACCEPTABLE_VERDICTS and not failed_gates:
        return {
            "action_kind": "review",
            "label": "Review & decide",
            "reason": f"Verified {verdict} report available for non-authoritative preview review.",
            "admissible_for_accept": True,
            "blocking_reasons": [],
        }

    return {
        "action_kind": "none",
        "label": "No action required",
        "reason": "Registered or active brief with no unresolved decision trigger.",
        "admissible_for_accept": False,
        "blocking_reasons": ["No completed verification report available."],
    }


def _apply_ledger_decision_suppression(
    *,
    next_action: dict[str, Any],
    ledger_state: Optional[dict[str, Any]],
    as_of_dt: datetime,
) -> tuple[str, bool]:
    """Determine review_state and whether brief still requires attention.

    Suppression rule: routine accepted/dismissed/deferred/follow-on items leave
    attention ONLY with an audited valid-scope durable receipt.
    - `follow_on`: suppresses ONLY if `linked_intent_uid` is durably recorded!
    - `defer`: suppresses ONLY if `revisit_at` is strictly in the future relative to `as_of_dt`!
    - `reopen`: explicitly restores attention (`review_state='reopened'`).
    """
    base_needs = next_action["action_kind"] != "none"
    if not ledger_state or not ledger_state.get("last_receipt_uid"):
        return ("needs_action" if base_needs else "no_action_needed"), base_needs

    disp = str(ledger_state.get("last_disposition") or "")
    if disp == "reopen":
        return "reopened", base_needs

    if disp == "accept_bounded":
        # Only valid if evidence was admissible and receipt audited
        if ledger_state.get("receipt_audited") and next_action.get("admissible_for_accept"):
            return "accepted_demo", False
        return "needs_action", True

    if disp == "decline":
        if ledger_state.get("receipt_audited"):
            return "declined_demo", False
        return "needs_action", True

    if disp == "retain_block":
        if ledger_state.get("receipt_audited"):
            return "block_retained", False
        return "needs_action", True

    if disp == "request_revision":
        if ledger_state.get("receipt_audited"):
            return "revision_requested_demo", False
        return "needs_action", True

    if disp == "follow_on":
        # CRITICAL CONTRACT RULE: Follow-on resolves attention ONLY after a durable linked intent receipt!
        if ledger_state.get("receipt_audited") and ledger_state.get("linked_intent_uid"):
            return "follow_on_requested", False
        return "needs_action", True

    if disp == "defer":
        revisit_raw = ledger_state.get("revisit_at")
        if ledger_state.get("receipt_audited") and revisit_raw:
            revisit_dt = parse_strict_utc(revisit_raw, field_name="revisit_at")
            if as_of_dt < revisit_dt:
                return "deferred", False
            # Revisit trigger elapsed -> automatically re-enters attention!
            return "reopened_revisit_due", base_needs
        return "needs_action", base_needs

    return ("needs_action" if base_needs else "no_action_needed"), base_needs


def reconcile_portfolio(
    fixture_bundle: dict[str, Any],
    *,
    scope: PreviewScope,
    ledger_brief_states: dict[str, dict[str, Any]],
    as_of_utc: Optional[str] = None,
    programme_uid: Optional[str] = None,
    project_uid: Optional[str] = None,
    query: str = "",
    view: str = "all",
) -> dict[str, Any]:
    """Reconcile full scoped portfolio hierarchy, coverage, and brief attention counts."""
    effective_as_of = as_of_utc or str(fixture_bundle["as_of_utc"])
    as_of_dt = parse_strict_utc(effective_as_of, field_name="as_of_utc")

    # Index evidence and worker observations by brief_uid
    ev_by_brief: dict[str, list[dict[str, Any]]] = {}
    for ev in fixture_bundle.get("evidence_records", []):
        ev_by_brief.setdefault(str(ev["brief_uid"]), []).append(ev)

    obs_by_brief: dict[str, list[dict[str, Any]]] = {}
    for obs in fixture_bundle.get("worker_observations", []):
        obs_by_brief.setdefault(str(obs["brief_uid"]), []).append(obs)

    briefs_by_project: dict[str, list[dict[str, Any]]] = {}
    for brf in fixture_bundle.get("brief_registrations", []):
        cls = str(brf.get("access_classification") or "internal")
        if not scope.allows_classification(cls):
            continue
        briefs_by_project.setdefault(str(brf["project_uid"]), []).append(brf)

    # Scoped programmes
    scoped_programmes = [
        dict(prg)
        for prg in fixture_bundle.get("programmes", [])
        if scope.allows_classification(str(prg.get("access_classification") or "internal"))
        and scope.allows_programme(str(prg["programme_uid"]))
    ]
    allowed_prg_uids = {p["programme_uid"] for p in scoped_programmes}

    index_meta = fixture_bundle.get("index_metadata", {})
    scanned_set = set(index_meta.get("scanned_project_uids") or [])

    reconciled_projects: list[dict[str, Any]] = []
    all_scoped_project_count = 0
    total_scoped_scanned = 0
    attention_count = 0
    ql = query.strip().lower()

    for proj in fixture_bundle.get("projects", []):
        p_cls = str(proj.get("access_classification") or "internal")
        p_prg = str(proj.get("programme_uid") or "")
        if not scope.allows_classification(p_cls) or p_prg not in allowed_prg_uids:
            continue

        all_scoped_project_count += 1
        p_uid = str(proj["project_uid"])
        is_scanned = p_uid in scanned_set
        if is_scanned:
            total_scoped_scanned += 1

        if programme_uid and programme_uid != "all" and p_prg != programme_uid:
            continue
        if project_uid and project_uid != "all" and p_uid != project_uid:
            continue

        raw_briefs = briefs_by_project.get(p_uid, [])
        proj_briefs: list[dict[str, Any]] = []

        for brf in raw_briefs:
            b_uid = str(brf["brief_uid"])
            exec_obs = _reconcile_execution_observation(obs_by_brief.get(b_uid, []), as_of_dt)
            ev_refs, conflicts, verdict, failed_gates, source_mismatch = _deduplicate_and_analyze_evidence(
                brf, ev_by_brief.get(b_uid, [])
            )
            next_action = _derive_action(
                brief_reg=brf,
                exec_obs=exec_obs,
                evidence_refs=ev_refs,
                conflicts=conflicts,
                verdict=verdict,
                failed_gates=failed_gates,
                source_mismatch=source_mismatch,
            )
            lstate = ledger_brief_states.get(b_uid)
            review_state, needs_attention = _apply_ledger_decision_suppression(
                next_action=next_action,
                ledger_state=lstate,
                as_of_dt=as_of_dt,
            )
            revision = int(lstate["revision"]) if lstate else 1

            brief_obj = {
                "brief_uid": b_uid,
                "project_uid": p_uid,
                "title": str(brf["title"]),
                "source_state": str(brf.get("registration_state") or "unknown"),
                "execution_observation": exec_obs,
                "verdict": verdict,
                "failed_gates": failed_gates,
                "evidence_refs": ev_refs,
                "conflicts": conflicts,
                "source_mismatch": source_mismatch,
                "next_action": next_action,
                "review_state": review_state,
                "needs_attention": needs_attention,
                "revision": revision,
                "is_archived": bool(brf.get("is_archived", False)),
                "last_decision_receipt_uid": lstate.get("last_receipt_uid") if lstate else None,
                "linked_intent_uid": lstate.get("linked_intent_uid") if lstate else None,
                "revisit_at": lstate.get("revisit_at") if lstate else None,
                "access_classification": str(brf.get("access_classification") or "internal"),
            }
            proj_briefs.append(brief_obj)

        # Apply search query across project + aliases + briefs
        if ql:
            proj_hay = " ".join([
                str(proj["name"]),
                p_uid,
                str(proj.get("phase") or ""),
                " ".join(proj.get("aliases") or []),
            ]).lower()
            matching_briefs = [
                b for b in proj_briefs
                if ql in (b["brief_uid"] + " " + b["title"] + " " + str(b["verdict"] or "") + " " + b["source_state"]).lower()
            ]
            if ql not in proj_hay and not matching_briefs:
                continue
            if ql not in proj_hay:
                proj_briefs = matching_briefs

        # Count unresolved scoped brief actions BEFORE view filter narrows display
        project_attention = sum(1 for b in proj_briefs if b["needs_attention"] and not b["is_archived"])
        attention_count += project_attention

        # Apply view filter
        if view == "attention":
            filtered_briefs = [b for b in proj_briefs if b["needs_attention"] and not b["is_archived"]]
            if not filtered_briefs:
                continue
        elif view == "running":
            filtered_briefs = [
                b for b in proj_briefs
                if b["execution_observation"]["state"] == "reported_running" and not b["is_archived"]
            ]
            if not filtered_briefs:
                continue
        elif view == "index":
            filtered_briefs = [b for b in proj_briefs if b["is_archived"]]
            if not filtered_briefs:
                continue
        else:
            filtered_briefs = [b for b in proj_briefs if not b["is_archived"]]

        reconciled_projects.append({
            "project_uid": p_uid,
            "name": str(proj["name"]),
            "programme_uid": p_prg,
            "primary_worker_uid": proj.get("primary_worker_uid"),
            "deployment": proj.get("deployment"),
            "phase": str(proj.get("phase") or "unknown"),
            "aliases": list(proj.get("aliases") or []),
            "repo_hint": proj.get("repo_hint"),
            "scan_status": "scanned" if is_scanned else "unscanned_unknown",
            "brief_status_note": (
                "Unscanned in current index; absence of briefs is NOT evidence of no work."
                if not is_scanned
                else None
            ),
            "attention_brief_count": project_attention,
            "briefs": filtered_briefs,
        })

    # Compute scoped coverage (never leaking restricted project count!)
    raw_completeness = str(index_meta.get("completeness") or "unknown")
    if total_scoped_scanned == 0:
        completeness = "zero"
    elif total_scoped_scanned < all_scoped_project_count or raw_completeness == "partial":
        completeness = "partial"
    else:
        completeness = raw_completeness

    coverage = {
        "source": str(index_meta.get("source") or "unknown"),
        "age_seconds": index_meta.get("age_seconds"),
        "count": total_scoped_scanned,
        "total_known": all_scoped_project_count,
        "completeness": completeness,
        "scan_order": str(index_meta.get("scan_order") or "unknown"),
        "notes": list(index_meta.get("notes") or []),
    }

    return {
        "projects": reconciled_projects,
        "programmes": scoped_programmes,
        "coverage": coverage,
        "attention_count": attention_count,
        "project_count": len(reconciled_projects),
        "total_scoped_projects": all_scoped_project_count,
    }
