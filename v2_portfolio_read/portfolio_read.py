"""
v2_portfolio_read/portfolio_read.py — Source-aware, scoped portfolio and brief
read-model adapter implementing G1 of RIALU-PORTFOLIO-001 and conforming to
`ops-preview/0.1` (`docs/v2/wave11-operations-contract.md`).

CORE EPISTEMIC & DATA INVARIANTS:
1. Actual observations vs stale records vs unknown vs engineering verdicts:
   - Brief `source_state` comes from brief frontmatter (`not-started|ready|in-progress|parked|done|unknown`).
   - `execution_observation` comes ONLY from worker telemetry observations; missing
     or stale observations reconcile to `state="unknown"` (never inferred from Git
     registration commits, project `runtime="running"`, or project `primary_worker_uid`).
   - Scientific/engineering `verdict` is immutable and strictly separated from
     `owner_disposition` (pending/accept_bounded/request_revision/follow_on/defer/decline/retain_block/reopened).
2. Primary vs execution host:
   - `primary_worker_uid` / `deployment_target` belongs to the project record.
   - `execution_worker_uid` belongs to the observed brief execution telemetry.
3. Action count distinct from register count:
   - `attention_count` counts unresolved scoped brief actions, NEVER projects.
   - `project_count` = total scoped projects (`active_project_count` + `archived_project_count`).
4. Inactive / retired / archived research:
   - Archived projects & briefs remain preserved in historical views & exports,
     explicitly flagged `is_archived=True`, `execution_observation.state="historical_inactive"`,
     NEVER `"running"`, and excluded from active work / `attention_count`.
5. Scope & IDOR fail-closed:
   - Restricted canary records never leak in lists, counts, totals, details, or exports.
   - Out-of-scope detail queries raise `PortfolioAccessDeniedError` (HTTP 403).
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any, Optional

from v2_portfolio_read.contracts import (
    BRIEF_SOURCE_STATUSES,
    EVIDENCE_CLASSIFICATIONS,
    OPS_CONTRACT_VERSION,
    OWNER_DISPOSITIONS,
    SCIENTIFIC_VERDICTS,
    UNACCEPTABLE_VERDICTS,
    PortfolioAccessDeniedError,
    PortfolioNotFoundError,
    PortfolioValidationError,
    ReadScope,
    assert_no_secrets_or_paths,
    compute_freshness,
    make_read_envelope,
    parse_strict_utc,
    payload_sha256,
    sanitize_csv_cell,
    validate_uid,
)
from v2_portfolio_read.source_adapters import (
    GitEvidenceSourceAdapter,
    ReadOnlyRegistrySource,
    WorkerTelemetrySourceAdapter,
)

VALID_PORTFOLIO_VIEWS: frozenset[str] = frozenset({
    "needs_action",
    "active",
    "all",
    "historical",
    "index",
})

GIT_REF_STALE_AFTER_SECONDS = 86400.0  # 24h


def _evidence_identity_key(ev: dict[str, Any]) -> tuple[str, str, str]:
    """Stable identity tuple for deduplicating evidence across mirrors."""
    return (
        str(ev.get("classification") or "unverified"),
        str(ev.get("commit") or ""),
        str(ev.get("report_path") or ""),
    )


def _reconcile_brief_execution(
    *,
    brief_obs: list[dict[str, Any]],
    is_archived: bool,
    as_of_dt: datetime,
) -> dict[str, Any]:
    """Reconcile worker execution observation for one brief.

    Archived briefs are explicitly historical_inactive and NEVER running, even if
    the parent project carries a stale `runtime='running'` registry column.
    """
    if is_archived:
        return {
            "state": "historical_inactive",
            "execution_worker_uid": None,
            "observed_at": None,
            "age_seconds": None,
            "freshness": "historical",
            "source": "archive_record",
            "auth_state": "not_applicable",
            "permission_hold": False,
            "uncertainty_note": "Archived research record; historical only, not running.",
        }

    if not brief_obs:
        return {
            "state": "unknown",
            "execution_worker_uid": None,
            "observed_at": None,
            "age_seconds": None,
            "freshness": "absent",
            "source": "none",
            "auth_state": "unknown",
            "permission_hold": False,
            "uncertainty_note": "No worker execution observation present; live state is unknown.",
        }

    latest = max(
        brief_obs,
        key=lambda o: (
            parse_strict_utc(o["observed_at"], field_name="observed_at"),
            str(o.get("observation_uid") or ""),
        ),
    )
    stale_after = float(latest.get("stale_after_seconds") or 300.0)
    freshness, age_s = compute_freshness(
        latest.get("observed_at"),
        as_of_dt,
        stale_after_seconds=stale_after,
        unobserved_state="absent",
    )

    if freshness != "fresh":
        return {
            "state": "unknown",
            "execution_worker_uid": latest.get("worker_uid"),
            "observed_at": latest.get("observed_at"),
            "age_seconds": age_s,
            "freshness": "stale",
            "source": str(latest.get("source") or "worker_observation"),
            "auth_state": "unknown",
            "permission_hold": False,
            "uncertainty_note": "Worker execution observation is stale; live state is unknown.",
        }

    return {
        "state": str(latest.get("state") or "unknown"),
        "execution_worker_uid": latest.get("worker_uid"),
        "observed_at": latest.get("observed_at"),
        "age_seconds": age_s,
        "freshness": "fresh",
        "source": str(latest.get("source") or "worker_observation"),
        "auth_state": str(latest.get("auth_state") or "unknown"),
        "permission_hold": bool(latest.get("permission_hold", False)),
        "uncertainty_note": None,
    }


def _reconcile_brief_evidence(
    raw_items: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]], int]:
    """Deduplicate evidence by identity, derive immutable verdict, surface conflicts."""
    ordered = sorted(
        raw_items,
        key=lambda r: (
            0 if r.get("source") == "git_report_fixture" else 1,
            str(r.get("observed_at") or ""),
            str(r.get("evidence_ref") or ""),
        ),
    )
    deduped: dict[tuple[str, str, str], dict[str, Any]] = {}
    duplicates_collapsed = 0
    for item in ordered:
        key = _evidence_identity_key(item)
        if key in deduped:
            duplicates_collapsed += 1
            continue
        cls = str(item.get("classification") or "unverified")
        if cls not in EVIDENCE_CLASSIFICATIONS:
            cls = "unverified"
        verdict = str(item.get("verdict") or "UNKNOWN")
        if verdict not in SCIENTIFIC_VERDICTS:
            verdict = "UNKNOWN"
        deduped[key] = {
            "evidence_ref": str(item.get("evidence_ref") or ""),
            "classification": cls,
            "source": str(item.get("source") or "unknown"),
            "commit": item.get("commit"),
            "report_path": item.get("report_path"),
            "verdict": verdict,
            "observed_at": item.get("observed_at"),
        }

    items = list(deduped.values())
    report_items = [i for i in items if i["classification"] == "report"]
    conflicts: list[dict[str, Any]] = []

    if not report_items:
        return items, "UNKNOWN", conflicts, duplicates_collapsed

    report_verdicts = {r["verdict"] for r in report_items if r["verdict"] not in {"UNKNOWN", "NONE"}}
    has_fail_or_block = bool(report_verdicts & {"FAIL", "BLOCKED", "WITHHELD"})
    has_pass = bool(report_verdicts & {"PASS_ENGINEERING", "PASS_ENGINEERING_BOUNDED"})

    if has_fail_or_block and has_pass:
        conflicts.append({
            "kind": "verdict_conflict",
            "detail": (
                "Conflicting engineering reports detected (PASS vs FAIL/BLOCKED); "
                "failing verdict preserved without relabelling."
            ),
            "verdicts_observed": sorted(report_verdicts),
        })

    # Immutable verdict derivation: FAIL/BLOCKED/WITHHELD never masked by an older PASS
    if "FAIL" in report_verdicts:
        derived_verdict = "FAIL"
    elif "BLOCKED" in report_verdicts:
        derived_verdict = "BLOCKED"
    elif "WITHHELD" in report_verdicts:
        derived_verdict = "WITHHELD"
    else:
        latest_report = max(
            report_items,
            key=lambda r: (str(r.get("observed_at") or ""), r["evidence_ref"]),
        )
        derived_verdict = latest_report["verdict"]

    return items, derived_verdict, conflicts, duplicates_collapsed


def _derive_next_action(
    *,
    source_state: str,
    verdict: str,
    owner_disposition: str,
    owner_disposition_receipt_uid: Optional[str],
    revisit_at: Optional[str],
    execution_obs: dict[str, Any],
    conflicts: list[dict[str, Any]],
    is_archived: bool,
    as_of_dt: datetime,
) -> tuple[str, bool]:
    """Derive explicit next action and whether this brief counts toward attention_count.

    Returns `(next_action, requires_attention)`.
    """
    if is_archived:
        return "none", False

    # Suppressed ONLY with audited receipt + valid disposition
    if owner_disposition_receipt_uid:
        if owner_disposition in {"accept_bounded", "decline"} and verdict not in UNACCEPTABLE_VERDICTS and not conflicts:
            return "none", False
        if owner_disposition == "defer" and revisit_at:
            revisit_dt = parse_strict_utc(revisit_at, field_name="revisit_at")
            if as_of_dt < revisit_dt:
                return "deferred", False
        if owner_disposition == "follow_on":
            return "none", False

    if execution_obs.get("permission_hold"):
        return "permission_required", True
    if execution_obs.get("auth_state") == "auth_required":
        return "auth_required", True
    if verdict in {"FAIL", "BLOCKED", "WITHHELD"} or conflicts:
        return "unresolved_blocker", True
    if verdict in {"PASS_ENGINEERING", "PASS_ENGINEERING_BOUNDED"}:
        if owner_disposition in {"pending", "reopened", "request_revision"}:
            return "review", True
        return "none", False
    if source_state in {"unknown", "in-progress", "ready"}:
        return "missing_evidence", True
    if source_state == "parked":
        return "none", False
    return "none", False


class PortfolioReadModel:
    """Source-aware, scoped portfolio & brief read-model adapter."""

    def __init__(
        self,
        *,
        registry_source: ReadOnlyRegistrySource,
        git_source: GitEvidenceSourceAdapter,
        worker_source: WorkerTelemetrySourceAdapter,
        project_meta: dict[int, dict[str, Any]],
        programmes: list[dict[str, Any]],
        as_of_utc: str,
    ) -> None:
        self._registry = registry_source
        self._git = git_source
        self._workers = worker_source
        self._project_meta = project_meta
        self._programmes = programmes
        self._as_of_utc = as_of_utc
        self._as_of_dt = parse_strict_utc(as_of_utc, field_name="as_of_utc")

    def _build_all_projects(self) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
        """Reconcile all registry projects with metadata, briefs, and worker observations."""
        reg_projects = self._registry.fetch_table("projects")
        reg_milestones = self._registry.fetch_table("milestones")
        reg_worklog = self._registry.fetch_table("worklog")
        brief_records = self._git.list_brief_records()
        worker_obs = self._workers.list_brief_observations()

        milestones_by_pid: dict[int, list[dict[str, Any]]] = {}
        for m in reg_milestones:
            milestones_by_pid.setdefault(int(m["project_id"]), []).append(m)

        obs_by_brief: dict[str, list[dict[str, Any]]] = {}
        for o in worker_obs:
            obs_by_brief.setdefault(str(o.get("brief_uid") or ""), []).append(o)

        briefs_by_project_uid: dict[str, list[dict[str, Any]]] = {}
        for raw_b in brief_records:
            b_uid = str(raw_b["brief_uid"])
            p_uid = str(raw_b["project_uid"])
            is_arch = bool(raw_b.get("is_archived", False))
            src_state = str(raw_b.get("source_state") or "unknown")
            if src_state not in BRIEF_SOURCE_STATUSES:
                src_state = "unknown"

            owner_disp = str(raw_b.get("owner_disposition") or "pending")
            if owner_disp not in OWNER_DISPOSITIONS:
                owner_disp = "pending"

            evidence_items, verdict, conflicts, dups = _reconcile_brief_evidence(
                raw_b.get("evidence_items") or []
            )
            exec_obs = _reconcile_brief_execution(
                brief_obs=obs_by_brief.get(b_uid, []),
                is_archived=is_arch,
                as_of_dt=self._as_of_dt,
            )

            ref_freshness, ref_age_s = compute_freshness(
                raw_b.get("ref_checked_at"),
                self._as_of_dt,
                stale_after_seconds=GIT_REF_STALE_AFTER_SECONDS,
                unobserved_state="absent",
            )
            if is_arch:
                ref_freshness = "historical"

            # Detect registration vs report commit mismatch
            reg_commit = raw_b.get("registration_commit")
            tested_commit = raw_b.get("tested_commit")
            source_mismatch = False
            if tested_commit and reg_commit and tested_commit != reg_commit and src_state == "ready":
                source_mismatch = True
                conflicts.append({
                    "kind": "registration_vs_tested_mismatch",
                    "detail": "Brief is still marked 'ready' while a newer tested commit exists.",
                })

            next_action, requires_attention = _derive_next_action(
                source_state=src_state,
                verdict=verdict,
                owner_disposition=owner_disp,
                owner_disposition_receipt_uid=raw_b.get("owner_disposition_receipt_uid"),
                revisit_at=raw_b.get("revisit_at"),
                execution_obs=exec_obs,
                conflicts=conflicts,
                is_archived=is_arch,
                as_of_dt=self._as_of_dt,
            )

            reconciled_brief = {
                "brief_uid": b_uid,
                "project_uid": p_uid,
                "repo": raw_b.get("repo"),
                "path": raw_b.get("path"),
                "title": raw_b.get("title"),
                "access_classification": str(raw_b.get("access_classification") or "internal"),
                "is_archived": is_arch,
                # Distinct axes — never collapsed:
                "source_state": src_state,
                "execution_observation": exec_obs,
                "execution_worker_uid": exec_obs.get("execution_worker_uid"),
                "verdict": verdict,
                "owner_disposition": owner_disp,
                "owner_disposition_receipt_uid": raw_b.get("owner_disposition_receipt_uid"),
                "owner_disposition_at": raw_b.get("owner_disposition_at"),
                "revisit_at": raw_b.get("revisit_at"),
                "review_state": owner_disp,  # ops-preview/0.1 compatibility alias
                "next_action": next_action,
                "requires_attention": requires_attention,
                "revision": int(raw_b.get("revision") or 1),
                # Git provenance & freshness:
                "git_ref": raw_b.get("git_ref"),
                "registration_commit": reg_commit,
                "tested_commit": tested_commit,
                "tested_tree": raw_b.get("tested_tree"),
                "ref_checked_at": raw_b.get("ref_checked_at"),
                "ref_age_seconds": ref_age_s,
                "ref_freshness": ref_freshness,
                "evidence_refs": [e["evidence_ref"] for e in evidence_items],
                "evidence": evidence_items,
                "duplicates_collapsed": dups,
                "conflicts": conflicts,
                "source_mismatch": source_mismatch,
            }
            briefs_by_project_uid.setdefault(p_uid, []).append(reconciled_brief)

        # Compute commits_7d and commits_since_narrative from worklog
        as_of_date = self._as_of_dt.date()
        commits_7d_by_pid: dict[int, int] = {}
        commits_since_narr_by_pid: dict[int, int] = {}
        narr_written_by_pid = {
            int(p["id"]): str(p["narrative_written_at"])[:10]
            for p in reg_projects
            if p.get("narrative_written_at")
        }
        for wl in reg_worklog:
            notes = str(wl.get("notes") or "")
            if not notes.startswith("[auto-git]"):
                continue
            pid = int(wl["project_id"])
            body = notes.replace("[auto-git] ", "", 1)
            cnt = len(body.split(" | ")) if body else 0
            wl_date_str = str(wl.get("date") or "")[:10]
            try:
                wl_date = datetime.fromisoformat(wl_date_str).date()
                if (as_of_date - wl_date).days <= 6:
                    commits_7d_by_pid[pid] = commits_7d_by_pid.get(pid, 0) + cnt
            except ValueError:
                pass
            narr_day = narr_written_by_pid.get(pid)
            if narr_day and wl_date_str > narr_day:
                commits_since_narr_by_pid[pid] = commits_since_narr_by_pid.get(pid, 0) + cnt

        projects: list[dict[str, Any]] = []
        brief_index: dict[str, dict[str, Any]] = {}

        for row in reg_projects:
            pid = int(row["id"])
            meta = self._project_meta.get(pid) or {}
            p_uid = str(meta.get("project_uid") or f"prj_reg_{pid}")
            programme_uid = str(meta.get("programme_uid") or "prg_infra")
            classification = str(meta.get("access_classification") or "internal")
            status = str(row.get("status") or "unknown")
            is_archived = bool(meta.get("is_archived", False)) or status in {"archived", "retired"}

            # Archived/retired projects MUST NOT be portrayed as running even if
            # legacy `runtime` column still says 'running'
            raw_runtime = row.get("runtime")
            if is_archived:
                observed_runtime_state = "historical_inactive"
                runtime_warning = (
                    "Registry runtime column ignored because project is archived/retired."
                    if raw_runtime == "running"
                    else None
                )
            else:
                observed_runtime_state = raw_runtime if raw_runtime else "unknown"
                runtime_warning = None

            proj_briefs = briefs_by_project_uid.get(p_uid, [])
            for b in proj_briefs:
                brief_index[b["brief_uid"]] = {
                    "brief": b,
                    "project_uid": p_uid,
                    "project_classification": classification,
                    "programme_uid": programme_uid,
                }

            proj_milestones = milestones_by_pid.get(pid, [])
            done_milestones = sum(1 for m in proj_milestones if int(m.get("done") or 0) == 1)

            project_entry = {
                "project_uid": p_uid,
                "registry_id": pid,
                "name": row["name"],
                "slug": row["slug"],
                "programme_uid": programme_uid,
                "constellation": row.get("constellation"),
                "access_classification": classification,
                "is_archived": is_archived,
                "lifecycle_status": status,
                "phase": row.get("phase"),
                "notes": row.get("notes"),
                "repo_url": row.get("repo_url"),
                "site_url": row.get("site_url"),
                # Primary / deployment host explicitly distinct from brief execution_worker_uid!
                "primary_worker_uid": meta.get("primary_worker_uid"),
                "registry_machine_alias": row.get("machine"),
                "deployment_target": meta.get("deployment_target"),
                "platform": row.get("platform"),
                "deployment": {
                    "platform": row.get("platform"),
                    "target": meta.get("deployment_target"),
                    "observed_runtime_state": observed_runtime_state,
                    "raw_registry_runtime": raw_runtime,
                    "runtime_warning": runtime_warning,
                },
                # Lifecycle dates with provenance (CLAUDE.md: created_at != started_at)
                "dates": {
                    "started_at": row.get("started_at"),
                    "started_at_source": row.get("started_at_source") or "unknown",
                    "registered_at": row.get("created_at"),
                    "registered_at_note": "Registration timestamp in Rialu register, not project start date.",
                    "first_seen": row.get("first_seen"),
                    "last_seen": row.get("last_seen"),
                    "last_seen_note": "Chat-export mention watermark; lags behind exports and is not live activity.",
                    "updated_at": row.get("updated_at"),
                },
                # Orthogonal health axes (activity health vs narrative staleness)
                "health": {
                    "activity_health": row.get("health") or "unknown",
                    "health_checked_at": row.get("health_checked_at"),
                    "narrative_health": row.get("narrative_health"),
                    "narrative_written_at": row.get("narrative_written_at"),
                    "commits_since_narrative": commits_since_narr_by_pid.get(pid, 0),
                    "revisit_trigger": row.get("revisit_trigger"),
                },
                "metrics": {
                    "commits_7d": commits_7d_by_pid.get(pid, 0),
                    "milestones_total": len(proj_milestones),
                    "milestones_done": done_milestones,
                    "cost_limit_hr_usd": row.get("cost_limit_hr"),
                },
                "briefs": proj_briefs,
            }
            projects.append(project_entry)

        return projects, brief_index

    def get_portfolio(
        self,
        scope: ReadScope,
        *,
        view: str = "all",
        programme_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        include_archived: Optional[bool] = None,
    ) -> dict[str, Any]:
        """Return scoped `ops-preview/0.1`-compatible portfolio read model."""
        if view not in VALID_PORTFOLIO_VIEWS:
            raise PortfolioValidationError(
                f"Invalid view {view!r}; expected one of {sorted(VALID_PORTFOLIO_VIEWS)}."
            )
        if programme_uid is not None:
            programme_uid = validate_uid(programme_uid, field_name="programme_uid")
            if not scope.allows_programme(programme_uid):
                raise PortfolioAccessDeniedError(
                    f"Programme {programme_uid!r} is outside scope {scope.selected!r}."
                )
        if project_uid is not None:
            project_uid = validate_uid(project_uid, field_name="project_uid")

        all_projects, _ = self._build_all_projects()
        coverage = self._git.get_coverage()

        # Filter programmes by scope
        scoped_programmes = [
            p for p in self._programmes
            if scope.allows_classification(p.get("access_classification"))
            and scope.allows_programme(p.get("programme_uid"))
        ]

        # Enforce scope filtering on every project and every nested brief
        scoped_projects: list[dict[str, Any]] = []
        target_found_any_scope = False
        for proj in all_projects:
            if project_uid and proj["project_uid"] == project_uid:
                target_found_any_scope = True
            if not scope.allows_classification(proj["access_classification"]) or not scope.allows_programme(proj["programme_uid"]):
                if project_uid and proj["project_uid"] == project_uid:
                    raise PortfolioAccessDeniedError(
                        f"Access denied to project {project_uid!r} under scope {scope.selected!r}."
                    )
                continue
            if programme_uid and proj["programme_uid"] != programme_uid:
                continue
            if project_uid and proj["project_uid"] != project_uid:
                continue

            visible_briefs = [
                b for b in proj["briefs"]
                if scope.allows_classification(b["access_classification"])
            ]
            proj_copy = dict(proj)
            proj_copy["briefs"] = visible_briefs
            scoped_projects.append(proj_copy)

        if project_uid and not scoped_projects and not target_found_any_scope:
            raise PortfolioNotFoundError(f"Project {project_uid!r} not found.")

        # Compute authoritative scoped reconciliation totals BEFORE view filtering
        total_register_count = len(scoped_projects)
        archived_project_count = sum(1 for p in scoped_projects if p["is_archived"])
        active_project_count = total_register_count - archived_project_count
        all_scoped_briefs = [b for p in scoped_projects for b in p["briefs"]]
        total_brief_count = len(all_scoped_briefs)
        attention_count = sum(1 for b in all_scoped_briefs if b["requires_attention"])
        conflict_brief_count = sum(1 for b in all_scoped_briefs if b["conflicts"])
        stale_execution_count = sum(
            1 for b in all_scoped_briefs if b["execution_observation"]["freshness"] == "stale"
        )
        unknown_execution_count = sum(
            1 for b in all_scoped_briefs if b["execution_observation"]["state"] == "unknown"
        )

        # Apply view filtering
        if include_archived is None:
            show_archived = view in {"all", "historical", "index"}
        else:
            show_archived = bool(include_archived)

        filtered_projects: list[dict[str, Any]] = []
        for p in scoped_projects:
            if not show_archived and p["is_archived"]:
                continue
            if view == "historical" and not p["is_archived"]:
                continue
            if view == "needs_action":
                action_briefs = [b for b in p["briefs"] if b["requires_attention"]]
                if not action_briefs:
                    continue
                p = dict(p)
                p["briefs"] = action_briefs
            elif view == "active":
                if p["is_archived"] or p["lifecycle_status"] in {"paused", "archived", "retired"}:
                    continue
            filtered_projects.append(p)

        body = {
            "view": view,
            "programmes": scoped_programmes,
            "projects": filtered_projects,
            "coverage": coverage,
            # Action count strictly distinct from project register count
            "attention_count": attention_count,
            "project_count": total_register_count,
            "active_project_count": active_project_count,
            "archived_project_count": archived_project_count,
            "brief_count": total_brief_count,
            "reconciliation_totals": {
                "register_projects_total": total_register_count,
                "active_projects_total": active_project_count,
                "archived_projects_total": archived_project_count,
                "returned_projects_total": len(filtered_projects),
                "briefs_total": total_brief_count,
                "unresolved_brief_actions_total": attention_count,
                "conflicting_briefs_total": conflict_brief_count,
                "stale_execution_observations_total": stale_execution_count,
                "unknown_execution_observations_total": unknown_execution_count,
                "attention_distinct_from_register": True,
            },
            "source_provenance": {
                "registry_source": self._registry.source_name,
                "git_evidence_source": self._git.source_name,
                "worker_telemetry_source": self._workers.source_name,
                "live_fleet_imported": False,
                "full_165_project_import_claimed": False,
            },
        }
        return make_read_envelope(
            contract_version=OPS_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body=body,
        )

    def get_project_detail(self, scope: ReadScope, project_uid: str) -> dict[str, Any]:
        """Return scoped detail for a single project; fails closed with 403 on IDOR."""
        project_uid = validate_uid(project_uid, field_name="project_uid")
        res = self.get_portfolio(scope, view="index", project_uid=project_uid, include_archived=True)
        return make_read_envelope(
            contract_version=OPS_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "project": res["projects"][0],
                "coverage": res["coverage"],
            },
        )

    def get_brief_detail(self, scope: ReadScope, brief_uid: str) -> dict[str, Any]:
        """Return scoped detail for a single brief; fails closed with 403 on IDOR."""
        brief_uid = validate_uid(brief_uid, field_name="brief_uid")
        _, brief_index = self._build_all_projects()
        entry = brief_index.get(brief_uid)
        if entry is None:
            raise PortfolioNotFoundError(f"Brief {brief_uid!r} not found.")
        brief = entry["brief"]
        if (
            not scope.allows_classification(brief["access_classification"])
            or not scope.allows_classification(entry["project_classification"])
            or not scope.allows_programme(entry["programme_uid"])
        ):
            raise PortfolioAccessDeniedError(
                f"Access denied to brief {brief_uid!r} under scope {scope.selected!r}."
            )
        return make_read_envelope(
            contract_version=OPS_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "brief": brief,
                "coverage": self._git.get_coverage(),
            },
        )

    def export_historical_portfolio(
        self,
        scope: ReadScope,
        *,
        fmt: str = "json",
        include_archived: bool = True,
    ) -> dict[str, Any]:
        """Scoped historical & portfolio export (JSON or sanitized CSV).

        Preserves archived research records and immutable verdicts while
        enforcing scope filtering, secret hygiene, and CSV formula safety.
        """
        if fmt not in {"json", "csv"}:
            raise PortfolioValidationError(f"Unsupported export format {fmt!r}; expected 'json' or 'csv'.")

        portfolio = self.get_portfolio(scope, view="index", include_archived=include_archived)
        projects = portfolio["projects"]

        if fmt == "json":
            export_payload = {
                "export_format": "json",
                "include_archived": include_archived,
                "project_count": len(projects),
                "archived_project_count": sum(1 for p in projects if p["is_archived"]),
                "projects": projects,
                "coverage": portfolio["coverage"],
                "reconciliation_totals": portfolio["reconciliation_totals"],
            }
            export_payload["integrity_sha256"] = payload_sha256(export_payload)
            return make_read_envelope(
                contract_version=OPS_CONTRACT_VERSION,
                scope=scope,
                generated_at=self._as_of_utc,
                source_mode="disposable_fixture_read_only",
                body=export_payload,
            )

        # CSV export mirroring GET /api/export/projects.csv with source-aware columns
        fieldnames = [
            "project_uid",
            "name",
            "slug",
            "programme_uid",
            "lifecycle_status",
            "is_archived",
            "phase",
            "primary_worker_uid",
            "platform",
            "observed_runtime_state",
            "activity_health",
            "narrative_health",
            "started_at",
            "started_at_source",
            "registered_at",
            "brief_count",
            "attention_brief_count",
        ]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for p in projects:
            row = {
                "project_uid": p["project_uid"],
                "name": sanitize_csv_cell(p["name"]),
                "slug": sanitize_csv_cell(p["slug"]),
                "programme_uid": p["programme_uid"],
                "lifecycle_status": p["lifecycle_status"],
                "is_archived": str(p["is_archived"]).lower(),
                "phase": sanitize_csv_cell(p.get("phase") or ""),
                "primary_worker_uid": p.get("primary_worker_uid") or "",
                "platform": p.get("platform") or "",
                "observed_runtime_state": p["deployment"]["observed_runtime_state"],
                "activity_health": p["health"]["activity_health"],
                "narrative_health": p["health"]["narrative_health"] or "",
                "started_at": p["dates"]["started_at"] or "",
                "started_at_source": p["dates"]["started_at_source"],
                "registered_at": p["dates"]["registered_at"] or "",
                "brief_count": len(p["briefs"]),
                "attention_brief_count": sum(1 for b in p["briefs"] if b["requires_attention"]),
            }
            writer.writerow(row)
        csv_text = buf.getvalue()
        assert_no_secrets_or_paths(csv_text)
        return make_read_envelope(
            contract_version=OPS_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "export_format": "csv",
                "filename": "rialu-projects-scoped.csv",
                "row_count": len(projects),
                "csv_content": csv_text,
                "integrity_sha256": payload_sha256({"csv_content": csv_text}),
            },
        )
