"""
v2_portfolio_read/system_read.py — Source-aware, scoped System parity read-model
adapters covering all existing v1 System operational tabs without creating a
competing database:
  1. Work log & Git commit/LOC series + CSV export
  2. Projects portfolio registry (census, constellations, milestones, health axes)
  3. Machines & repo health (7 Firstlight flowers, Lily dual-GPU max, Lava stale
     != incident, Rose excluded, WSL2 null temp, GitHub tracked/untracked repos,
     divergence digest)
  4. Deployments monitoring (deployments_cache freshness + deploy_history diagnostic)
  5. Sentinel threat intelligence (cached snapshot availability vs 0, IP redaction,
     CSV export)
  6. Budget, API registry, Anthropic usage & Suim spend (EUR vs USD provenance,
     sanitized key refs, over_budget detection, CSV exports)
  7. Mnemos memory metadata & read-only scoped search (availability vs 0 docs)
  8. Unified System overview integrating MCP fleet reconciliation counts
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from typing import Any, Optional

from v2_portfolio_read.contracts import (
    FIRSTLIGHT_WORKERS,
    SYSTEM_CONTRACT_VERSION,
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
    validate_positive_int,
    validate_uid,
)
from v2_portfolio_read.source_adapters import (
    ExternalSnapshotSourceAdapter,
    ReadOnlyRegistrySource,
    WorkerTelemetrySourceAdapter,
)

AUTO_GIT_PREFIX = "[auto-git] "
HEARTBEAT_STALE_AFTER_SECONDS = 300.0
DEPLOYMENT_STALE_AFTER_SECONDS = 300.0
EXTERNAL_STALE_AFTER_SECONDS = 900.0


def _parse_commit_count(notes: str) -> int:
    body = notes.replace(AUTO_GIT_PREFIX, "", 1)
    return len(body.split(" | ")) if body else 0


def _parse_commit_messages(notes: str) -> list[str]:
    body = notes.replace(AUTO_GIT_PREFIX, "", 1)
    messages: list[str] = []
    for entry in body.split(" | "):
        parts = entry.split(" ", 1)
        messages.append(parts[1] if len(parts) > 1 else parts[0])
    return messages


def _redact_ip(ip: str, scope: ReadScope) -> str:
    """Redact last octet of IP addresses for non-owner scopes."""
    if scope.can_view_sensitive_system_details:
        return ip
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.{parts[2]}.xxx"
    return "redacted"


def _to_csv_text(rows: list[dict[str, Any]], fieldnames: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        writer.writerow({k: sanitize_csv_cell(r.get(k, "")) for k in fieldnames})
    return buf.getvalue()


class SystemReadModel:
    """Scoped read-only System adapters mapping v1 routes to source-aware views."""

    def __init__(
        self,
        *,
        registry_source: ReadOnlyRegistrySource,
        worker_source: WorkerTelemetrySourceAdapter,
        external_source: ExternalSnapshotSourceAdapter,
        project_meta: dict[int, dict[str, Any]],
        as_of_utc: str,
    ) -> None:
        self._registry = registry_source
        self._workers = worker_source
        self._external = external_source
        self._project_meta = project_meta
        self._as_of_utc = as_of_utc
        self._as_of_dt = parse_strict_utc(as_of_utc, field_name="as_of_utc")

    def _scoped_project_maps(
        self, scope: ReadScope
    ) -> tuple[dict[int, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        """Return (by_id, by_slug, by_uid) ONLY for projects permitted in `scope`."""
        by_id: dict[int, dict[str, Any]] = {}
        by_slug: dict[str, dict[str, Any]] = {}
        by_uid: dict[str, dict[str, Any]] = {}
        for row in self._registry.fetch_table("projects"):
            pid = int(row["id"])
            meta = self._project_meta.get(pid) or {}
            cls = str(meta.get("access_classification") or "internal")
            prg = str(meta.get("programme_uid") or "prg_infra")
            if not scope.allows_classification(cls) or not scope.allows_programme(prg):
                continue
            p_uid = str(meta.get("project_uid") or f"prj_reg_{pid}")
            enriched = {
                **row,
                "project_uid": p_uid,
                "programme_uid": prg,
                "access_classification": cls,
                "is_archived": bool(meta.get("is_archived", False))
                or str(row.get("status") or "") in {"archived", "retired"},
            }
            by_id[pid] = enriched
            by_slug[str(row["slug"])] = enriched
            by_uid[p_uid] = enriched
        return by_id, by_slug, by_uid

    # ── 1. Worklog & Commit/LOC Series + CSV Export ──────────────────────────

    def get_worklog_view(self, scope: ReadScope, *, limit: int = 50) -> dict[str, Any]:
        """Maps `GET /api/worklog` + `GET /api/worklog/stats` with scope filtering."""
        limit = validate_positive_int(limit, field_name="limit", minimum=1, maximum=500)
        by_id, _, _ = self._scoped_project_maps(scope)
        raw_rows = self._registry.fetch_table("worklog")

        scoped_entries: list[dict[str, Any]] = []
        for r in raw_rows:
            pid = int(r["project_id"])
            proj = by_id.get(pid)
            if proj is None:
                continue
            notes = str(r.get("notes") or "")
            is_auto_git = notes.startswith(AUTO_GIT_PREFIX)
            scoped_entries.append({
                "entry_id": int(r["id"]),
                "project_uid": proj["project_uid"],
                "project_id": pid,
                "project_name": proj["name"],
                "project_status": proj["status"],
                "date": r["date"],
                "minutes": int(r["minutes"]),
                "session_type": r["session_type"],
                "notes": notes,
                "is_auto_git": is_auto_git,
                "commit_count": _parse_commit_count(notes) if is_auto_git else 0,
                "lines_added": int(r.get("lines_added") or 0),
                "lines_removed": int(r.get("lines_removed") or 0),
                "created_at": r.get("created_at"),
            })

        scoped_entries.sort(key=lambda e: (e["date"], e["entry_id"]), reverse=True)

        today = self._as_of_dt.date()
        week_start = (today - timedelta(days=6)).isoformat()
        week_entries = [e for e in scoped_entries if e["date"] >= week_start]

        minutes_week = sum(e["minutes"] for e in week_entries)
        sessions_7d = len(week_entries)
        loc_added_week = sum(e["lines_added"] for e in week_entries)
        loc_removed_week = sum(e["lines_removed"] for e in week_entries)

        by_proj_min: dict[str, int] = {}
        for e in week_entries:
            by_proj_min[e["project_name"]] = by_proj_min.get(e["project_name"], 0) + e["minutes"]
        top_project = None
        if by_proj_min:
            top_name = max(by_proj_min, key=lambda n: by_proj_min[n])
            top_project = {"name": top_name, "total": by_proj_min[top_name]}

        active_dates = {e["date"] for e in scoped_entries}
        streak = 0
        cursor = today
        for _ in range(31):
            if cursor.isoformat() in active_dates:
                streak += 1
                cursor -= timedelta(days=1)
            else:
                break

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "worklog",
                "v1_endpoints_mapped": [
                    "GET /api/worklog",
                    "GET /api/worklog/stats",
                    "GET /api/export/worklog.csv",
                ],
                "stats": {
                    "minutes_this_week": minutes_week,
                    "sessions_7d": sessions_7d,
                    "top_project": top_project,
                    "streak_days": streak,
                    "lines_added_week": loc_added_week,
                    "lines_removed_week": loc_removed_week,
                    "total_scoped_entries": len(scoped_entries),
                },
                "entries": scoped_entries[:limit],
            },
        )

    def get_commits_series(
        self,
        scope: ReadScope,
        *,
        days: int = 90,
        project_uid: Optional[str] = None,
        fmt: str = "json",
    ) -> dict[str, Any]:
        """Maps `GET /api/commits` and `GET /api/projects/{id}/commits` (JSON & CSV)."""
        days = validate_positive_int(days, field_name="days", minimum=1, maximum=365)
        if fmt not in {"json", "csv"}:
            raise PortfolioValidationError(f"Unsupported format {fmt!r}; expected 'json' or 'csv'.")

        by_id, _, by_uid = self._scoped_project_maps(scope)
        target_pid: Optional[int] = None
        target_proj: Optional[dict[str, Any]] = None

        if project_uid is not None:
            project_uid = validate_uid(project_uid, field_name="project_uid")
            # Check if project exists in raw registry (to distinguish 403 vs 404)
            all_meta_uids = {
                str(m.get("project_uid")): pid for pid, m in self._project_meta.items()
            }
            if project_uid in by_uid:
                target_proj = by_uid[project_uid]
                target_pid = int(target_proj["id"])
            elif project_uid in all_meta_uids:
                raise PortfolioAccessDeniedError(
                    f"Access denied to project {project_uid!r} commits under scope {scope.selected!r}."
                )
            else:
                raise PortfolioNotFoundError(f"Project {project_uid!r} not found.")

        since = (self._as_of_dt.date() - timedelta(days=days - 1)).isoformat()
        raw_rows = self._registry.fetch_table("worklog")

        day_map: dict[str, dict[str, Any]] = {}
        for r in raw_rows:
            pid = int(r["project_id"])
            proj = by_id.get(pid)
            if proj is None:
                continue
            if target_pid is not None and pid != target_pid:
                continue
            notes = str(r.get("notes") or "")
            if not notes.startswith(AUTO_GIT_PREFIX):
                continue
            d = str(r["date"])
            if d < since:
                continue
            cnt = _parse_commit_count(notes)
            msgs = _parse_commit_messages(notes)
            slot = day_map.setdefault(
                d,
                {
                    "date": d,
                    "total_commits": 0,
                    "lines_added": 0,
                    "lines_removed": 0,
                    "by_project": {},
                    "messages": [],
                },
            )
            slot["total_commits"] += cnt
            slot["lines_added"] += int(r.get("lines_added") or 0)
            slot["lines_removed"] += int(r.get("lines_removed") or 0)
            slot["messages"].extend(msgs)
            p_slot = slot["by_project"].setdefault(
                proj["project_uid"],
                {
                    "project_uid": proj["project_uid"],
                    "project_id": pid,
                    "name": proj["name"],
                    "commits": 0,
                },
            )
            p_slot["commits"] += cnt

        series: list[dict[str, Any]] = []
        for d in sorted(day_map):
            slot = day_map[d]
            entry: dict[str, Any] = {
                "date": d,
                "total_commits": slot["total_commits"],
                "lines_added": slot["lines_added"],
                "lines_removed": slot["lines_removed"],
                "by_project": sorted(
                    slot["by_project"].values(),
                    key=lambda p: (-p["commits"], p["name"]),
                ),
            }
            if target_proj is not None:
                entry["messages"] = slot["messages"]
            series.append(entry)

        total_commits = sum(e["total_commits"] for e in series)
        total_loc_added = sum(e["lines_added"] for e in series)
        total_loc_removed = sum(e["lines_removed"] for e in series)
        peak_day = (
            max(series, key=lambda e: (e["total_commits"], e["date"]))
            if series
            else None
        )

        body: dict[str, Any] = {
            "domain": "commits",
            "v1_endpoints_mapped": [
                "GET /api/commits",
                "GET /api/projects/{project_id}/commits",
            ],
            "from": since,
            "to": self._as_of_dt.date().isoformat(),
            "days": days,
            "project_uid": target_proj["project_uid"] if target_proj else None,
            "total_commits": total_commits,
            "total_days_active": len(series),
            "total_lines_added": total_loc_added,
            "total_lines_removed": total_loc_removed,
            "peak_day": (
                {"date": peak_day["date"], "commits": peak_day["total_commits"]}
                if peak_day
                else None
            ),
            "series": series,
        }

        if fmt == "csv":
            csv_rows: list[dict[str, Any]] = []
            for entry in series:
                for proj_item in entry["by_project"]:
                    csv_rows.append({
                        "date": entry["date"],
                        "project_uid": proj_item["project_uid"],
                        "project": proj_item["name"],
                        "commits": proj_item["commits"],
                        "lines_added": entry["lines_added"],
                        "lines_removed": entry["lines_removed"],
                    })
            csv_text = _to_csv_text(
                csv_rows,
                ["date", "project_uid", "project", "commits", "lines_added", "lines_removed"],
            )
            body["export_format"] = "csv"
            body["filename"] = (
                f"{target_proj['slug']}-commits.csv" if target_proj else "commits.csv"
            )
            body["csv_content"] = csv_text
            body["integrity_sha256"] = payload_sha256({"csv_content": csv_text})

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body=body,
        )

    def export_worklog_csv(self, scope: ReadScope, *, days: int = 90) -> dict[str, Any]:
        """Scoped equivalent of `GET /api/export/worklog.csv`."""
        days = validate_positive_int(days, field_name="days", minimum=1, maximum=3650)
        since = (self._as_of_dt.date() - timedelta(days=days)).isoformat()
        wl = self.get_worklog_view(scope, limit=500)
        rows = [
            {
                "id": e["entry_id"],
                "project_uid": e["project_uid"],
                "project": e["project_name"],
                "date": e["date"],
                "minutes": e["minutes"],
                "session_type": e["session_type"],
                "lines_added": e["lines_added"],
                "lines_removed": e["lines_removed"],
                "notes": e["notes"],
            }
            for e in wl["entries"]
            if e["date"] >= since
        ]
        csv_text = _to_csv_text(
            rows,
            [
                "id",
                "project_uid",
                "project",
                "date",
                "minutes",
                "session_type",
                "lines_added",
                "lines_removed",
                "notes",
            ],
        )
        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "worklog",
                "export_format": "csv",
                "filename": "rialu-worklog-scoped.csv",
                "row_count": len(rows),
                "csv_content": csv_text,
                "integrity_sha256": payload_sha256({"csv_content": csv_text}),
            },
        )

    # ── 2. Projects Census & Lifecycle View ──────────────────────────────────

    def get_projects_census_view(
        self, scope: ReadScope, *, year: Optional[int] = None
    ) -> dict[str, Any]:
        """Maps `GET /api/projects/census` and `lifecycle_runs` with provenance."""
        if year is not None:
            year = validate_positive_int(year, field_name="year", minimum=2000, maximum=2100)
        by_id, _, _ = self._scoped_project_maps(scope)
        projects = list(by_id.values())

        by_status: dict[str, int] = {}
        by_started_source: dict[str, int] = {}
        unknown_started_at = 0
        matched_year: list[dict[str, Any]] = []

        for p in projects:
            st = str(p.get("status") or "unknown")
            by_status[st] = by_status.get(st, 0) + 1
            src = str(p.get("started_at_source") or "unknown")
            by_started_source[src] = by_started_source.get(src, 0) + 1
            started = p.get("started_at")
            if not started:
                unknown_started_at += 1
            elif year is None or str(started).startswith(f"{year}-"):
                matched_year.append({
                    "project_uid": p["project_uid"],
                    "name": p["name"],
                    "status": st,
                    "is_archived": p["is_archived"],
                    "started_at": started,
                    "started_at_source": src,
                    "created_at_registration": p.get("created_at"),
                })

        lifecycle_runs = self._registry.fetch_table("lifecycle_runs")

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "projects_census",
                "v1_endpoints_mapped": [
                    "GET /api/projects/census",
                    "POST /api/lifecycle (held write)",
                ],
                "year_filter": year,
                "total_scoped_projects": len(projects),
                "matched_with_started_at": len(matched_year),
                "unknown_started_at_count": unknown_started_at,
                "by_status": by_status,
                "by_started_at_source": by_started_source,
                "projects": matched_year,
                "lifecycle_runs_count": len(lifecycle_runs),
                "epistemic_note": (
                    "created_at records register insertion (began March 2026), not project start; "
                    "projects without started_at are counted as unknown_started_at_count."
                ),
            },
        )

    # ── 3. Deployments Monitoring View ───────────────────────────────────────

    def get_deployments_view(self, scope: ReadScope) -> dict[str, Any]:
        """Maps `GET /api/deployments` & `GET /api/deployments/history`."""
        _, by_slug, _ = self._scoped_project_maps(scope)
        all_project_slugs = {
            str(r["slug"]): int(r["id"]) for r in self._registry.fetch_table("projects")
        }
        raw_deps = self._registry.fetch_table("deployments_cache")
        raw_hist = self._registry.fetch_table("deploy_history")

        deployments: list[dict[str, Any]] = []
        fresh_count = 0
        stale_count = 0
        unknown_count = 0

        for d in raw_deps:
            svc = str(d["service_name"])
            # Scope-filter deployments mapped to known projects
            if svc in all_project_slugs and svc not in by_slug:
                continue
            freshness, age_s = compute_freshness(
                d.get("checked_at"),
                self._as_of_dt,
                stale_after_seconds=DEPLOYMENT_STALE_AFTER_SECONDS,
                unobserved_state="absent",
            )
            if freshness == "fresh":
                fresh_count += 1
                effective_status = str(d.get("status") or "unknown")
            else:
                stale_count += 1
                # Stale cache MUST NOT assert live status as healthy
                effective_status = "unknown"
            if effective_status == "unknown":
                unknown_count += 1

            proj = by_slug.get(svc)
            deployments.append({
                "deployment_uid": f"dep_cache_{d['id']}",
                "project_uid": proj["project_uid"] if proj else None,
                "platform": d["platform"],
                "service_name": svc,
                "observed_status": effective_status,
                "last_cached_status": d.get("status"),
                "freshness": freshness,
                "checked_at": d.get("checked_at"),
                "age_seconds": age_s,
                "last_deploy_at": d.get("last_deploy_at"),
                "url": d.get("url"),
                "last_commit_hash": d.get("last_commit_hash"),
                "last_commit_message": d.get("last_commit_message"),
                "deploy_duration_s": d.get("deploy_duration_s"),
                "stale_note": (
                    "Deployment cache is stale; live runtime status is unknown."
                    if freshness != "fresh"
                    else None
                ),
            })

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "deployments",
                "v1_endpoints_mapped": [
                    "GET /api/deployments",
                    "GET /api/deployments/history",
                    "POST /api/deployments/refresh (held write)",
                ],
                "summary": {
                    "total_deployments": len(deployments),
                    "fresh_count": fresh_count,
                    "stale_count": stale_count,
                    "unknown_status_count": unknown_count,
                    "history_rows_count": len(raw_hist),
                },
                "deployments": deployments,
                "history": raw_hist,
                "known_v1_diagnostic": (
                    "AUDIT-001 verified that v1 deploy_history has zero INSERT write paths on main; "
                    "empty history is surfaced explicitly rather than fabricated."
                ),
            },
        )

    # ── 4. Machines & Repo Health View ───────────────────────────────────────

    def get_machines_and_repos_view(self, scope: ReadScope) -> dict[str, Any]:
        """Maps `GET /api/machines`, `/api/github/repos`, `/api/github/untracked`,
        and `/api/divergence/latest` with Firstlight 7-flower fleet semantics.
        """
        by_id, by_slug, _ = self._scoped_project_maps(scope)
        hb_by_name = {
            h["machine_name"]: h for h in self._workers.list_machine_heartbeats()
        }

        machines: list[dict[str, Any]] = []
        fresh_hosts = 0
        stale_hosts = 0
        absent_hosts = 0
        policy_excluded_hosts = 0

        for flower in FIRSTLIGHT_WORKERS:
            host = flower["hostname"]
            hb = hb_by_name.get(host)
            if flower["policy_excluded"]:
                policy_excluded_hosts += 1

            if hb is None:
                absent_hosts += 1
                machines.append({
                    "worker_uid": flower["worker_uid"],
                    "hostname": host,
                    "display_name": flower["display_name"],
                    "glyph": flower["glyph"],
                    "role": flower["role"],
                    "policy_excluded": flower["policy_excluded"],
                    "intermittent_by_design": flower["intermittent_by_design"],
                    "freshness": "absent",
                    "observed_at": None,
                    "age_seconds": None,
                    "incident_flagged": False,
                    "telemetry": {
                        "cpu_pct": None,
                        "ram_pct": None,
                        "gpu_pct": None,
                        "load_1m": None,
                        "cpu": {"load_pct": None, "temp_c": None},
                        "gpus": [],
                        "gpu_aggregation": "unknown",
                    },
                    "processes": [],
                    "repos": [],
                    "uncertainty_note": "No heartbeat received; telemetry is unknown (not zero).",
                })
                continue

            freshness, age_s = compute_freshness(
                hb.get("received_at"),
                self._as_of_dt,
                stale_after_seconds=HEARTBEAT_STALE_AFTER_SECONDS,
                unobserved_state="absent",
            )
            if freshness == "fresh":
                fresh_hosts += 1
                telemetry = {
                    "cpu_pct": hb["cpu_pct"],
                    "ram_pct": hb["ram_pct"],
                    "gpu_pct": hb["gpu_pct"],
                    "load_1m": hb["load_1m"],
                    "cpu": hb["cpu"],
                    "gpus": hb["gpus"],
                    "gpu_aggregation": hb["gpu_aggregation"],
                }
                uncertainty_note = (
                    "WSL2 host exposes no CPU thermal sensor; temp_c=null is unknown, not 0."
                    if hb["cpu"]["temp_c"] is None
                    else None
                )
                incident_flagged = False
            else:
                stale_hosts += 1
                # Stale telemetry -> live readings MUST be unknown (None), never 0!
                telemetry = {
                    "cpu_pct": None,
                    "ram_pct": None,
                    "gpu_pct": None,
                    "load_1m": None,
                    "cpu": {"load_pct": None, "temp_c": None},
                    "gpus": [],
                    "gpu_aggregation": "stale_unknown",
                    "last_known_snapshot": {
                        "cpu_pct": hb["cpu_pct"],
                        "ram_pct": hb["ram_pct"],
                        "gpu_pct": hb["gpu_pct"],
                        "load_1m": hb["load_1m"],
                        "observed_at": hb["received_at"],
                    },
                }
                if flower["intermittent_by_design"]:
                    incident_flagged = False
                    uncertainty_note = (
                        "Intermittent laptop by design; stale heartbeat is normal and NOT an incident; "
                        "live telemetry is unknown (not zero)."
                    )
                else:
                    incident_flagged = True
                    uncertainty_note = "Heartbeat is stale; live telemetry is unknown."

            # Filter reported repos so out-of-scope canary repo names never leak
            visible_repos = [
                r for r in hb["repos"]
                if not str(r.get("name") or "").startswith("canary") or scope.can_view_sensitive_system_details
            ]

            machines.append({
                "worker_uid": flower["worker_uid"],
                "hostname": host,
                "display_name": flower["display_name"],
                "glyph": flower["glyph"],
                "role": flower["role"],
                "policy_excluded": flower["policy_excluded"],
                "intermittent_by_design": flower["intermittent_by_design"],
                "freshness": freshness,
                "observed_at": hb["received_at"],
                "age_seconds": age_s,
                "incident_flagged": incident_flagged,
                "telemetry": telemetry,
                "processes": hb["processes"] if freshness == "fresh" else [],
                "repos": visible_repos,
                "uncertainty_note": uncertainty_note,
            })

        # GitHub repos (tracked vs untracked vs archived, scope-filtered for private repos)
        raw_repos = self._registry.fetch_table("github_repos")
        tracked_urls = {
            str(p.get("repo_url") or "").rstrip("/").lower()
            for p in by_id.values()
            if p.get("repo_url")
        }
        all_registry_urls = {
            str(p.get("repo_url") or "").rstrip("/").lower()
            for p in self._registry.fetch_table("projects")
            if p.get("repo_url")
        }
        repos_out: list[dict[str, Any]] = []
        untracked_count = 0
        archived_repo_count = 0

        for repo in raw_repos:
            is_private = bool(int(repo.get("private") or 0))
            if is_private and not scope.can_view_sensitive_system_details:
                continue
            html_norm = str(repo.get("html_url") or "").rstrip("/").lower()
            # If repo belongs to an out-of-scope project, hide it
            if html_norm in all_registry_urls and html_norm not in tracked_urls:
                continue
            tracked = html_norm in tracked_urls
            is_arch = bool(int(repo.get("archived") or 0))
            if not tracked and not is_arch:
                untracked_count += 1
            if is_arch:
                archived_repo_count += 1
            repos_out.append({
                "repo_id": repo["id"],
                "full_name": repo["full_name"],
                "name": repo["name"],
                "html_url": repo["html_url"],
                "language": repo.get("language"),
                "private": is_private,
                "archived": is_arch,
                "tracked_in_scope": tracked,
                "pushed_at": repo.get("pushed_at"),
                "checked_at": repo.get("checked_at"),
            })

        # Divergence summary (orthogonal activity health vs narrative staleness)
        raw_div = self._registry.fetch_table("divergence_log")
        scoped_div = [
            {
                "project_uid": by_id[int(d["project_id"])]["project_uid"],
                "project_name": d["project_name"],
                "flag": d["flag"],
                "axis": "narrative" if d["flag"] == "narrative-stale" else "activity",
                "detail": d.get("detail"),
                "window_days": d.get("window_days"),
                "checked_at": d.get("checked_at"),
            }
            for d in raw_div
            if int(d["project_id"]) in by_id
        ]

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "machines_and_repos",
                "v1_endpoints_mapped": [
                    "GET /api/machines",
                    "GET /api/machines/status",
                    "GET /api/github/repos",
                    "GET /api/github/untracked",
                    "GET /api/divergence/latest",
                    "GET /api/divergence/log",
                ],
                "fleet_summary": {
                    "canonical_host_count": len(machines),
                    "fresh_hosts": fresh_hosts,
                    "stale_hosts": stale_hosts,
                    "absent_hosts": absent_hosts,
                    "policy_excluded_hosts": policy_excluded_hosts,
                    "quota_inferred_from_cpu_load": False,
                },
                "machines": machines,
                "github_repos": {
                    "total_scoped": len(repos_out),
                    "untracked_active_count": untracked_count,
                    "archived_count": archived_repo_count,
                    "repos": repos_out,
                },
                "divergence": {
                    "total_entries": len(scoped_div),
                    "entries": scoped_div,
                },
            },
        )

    # ── 5. Sentinel Threat Intelligence View ─────────────────────────────────

    def get_sentinel_view(
        self, scope: ReadScope, *, export_csv: bool = False
    ) -> dict[str, Any]:
        """Maps `GET /api/sentinel/overview`, `/events`, `/stats`, `/blocklist`,
        and `/api/export/sentinel.csv`.

        Never turns an unavailable/unconfigured snapshot into `blocklist_count: 0`
        without flagging availability as `unavailable`/`unconfigured` and keeping
        metrics explicitly `None` (unknown)!
        """
        snap = self._external.get_sentinel_snapshot()
        availability = str(snap.get("availability") or "unknown")
        observed_at = snap.get("observed_at")

        if availability in {"unavailable", "unconfigured"} or snap.get("stats") is None:
            body: dict[str, Any] = {
                "domain": "sentinel",
                "v1_endpoints_mapped": [
                    "GET /api/sentinel/overview",
                    "GET /api/sentinel/events",
                    "GET /api/sentinel/stats",
                    "GET /api/sentinel/blocklist",
                    "GET /api/export/sentinel.csv",
                ],
                "availability": availability,
                "freshness": availability,
                "observed_at": observed_at,
                "age_seconds": None,
                "source": snap.get("source"),
                "stats": None,
                "blocklist_count": None,
                "blocklist_ips": [],
                "events": [],
                "reason": snap.get("reason") or "Sentinel snapshot unavailable; threat count is unknown, not zero.",
            }
            if export_csv:
                body["export_format"] = "csv"
                body["csv_content"] = _to_csv_text([], ["timestamp", "ip", "method", "path", "status_code", "project", "threat_score"])
            return make_read_envelope(
                contract_version=SYSTEM_CONTRACT_VERSION,
                scope=scope,
                generated_at=self._as_of_utc,
                source_mode="disposable_fixture_read_only",
                body=body,
            )

        freshness, age_s = compute_freshness(
            observed_at,
            self._as_of_dt,
            stale_after_seconds=EXTERNAL_STALE_AFTER_SECONDS,
            unobserved_state="absent",
        )
        if availability == "stale":
            freshness = "stale"

        raw_events = snap.get("events") or []
        scoped_events: list[dict[str, Any]] = []
        for ev in raw_events:
            ev_cls = str(ev.get("access_classification") or "public_safe")
            if not scope.allows_classification(ev_cls):
                continue
            scoped_events.append({
                "timestamp": ev.get("timestamp"),
                "ip": _redact_ip(str(ev.get("ip") or ""), scope),
                "method": ev.get("method"),
                "path": ev.get("path"),
                "status_code": ev.get("status_code"),
                "project": ev.get("project"),
                "threat_score": ev.get("threat_score"),
                "reported": ev.get("reported"),
                "user_agent": ev.get("user_agent"),
            })

        raw_bl = snap.get("blocklist") or {}
        ips = [_redact_ip(str(ip), scope) for ip in (raw_bl.get("ips") or [])[:20]]

        body = {
            "domain": "sentinel",
            "v1_endpoints_mapped": [
                "GET /api/sentinel/overview",
                "GET /api/sentinel/events",
                "GET /api/sentinel/stats",
                "GET /api/sentinel/blocklist",
                "GET /api/export/sentinel.csv",
            ],
            "availability": availability,
            "freshness": freshness,
            "observed_at": observed_at,
            "age_seconds": age_s,
            "source": snap.get("source"),
            "ip_redacted": not scope.can_view_sensitive_system_details,
            "stats": snap.get("stats"),
            "blocklist_count": raw_bl.get("count"),
            "blocklist_ips": ips,
            "events": scoped_events,
            "reason": snap.get("reason"),
        }
        if export_csv:
            csv_text = _to_csv_text(
                scoped_events,
                ["timestamp", "ip", "method", "path", "status_code", "project", "threat_score", "reported", "user_agent"],
            )
            body["export_format"] = "csv"
            body["filename"] = "rialu-sentinel-scoped.csv"
            body["csv_content"] = csv_text
            body["integrity_sha256"] = payload_sha256({"csv_content": csv_text})

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body=body,
        )

    # ── 6. Budget, API Registry, Anthropic Usage & Suim Spend ────────────────

    def get_budget_and_usage_view(
        self,
        scope: ReadScope,
        *,
        days: int = 30,
        lookback_hours: int = 24,
        export_kind: Optional[str] = None,
    ) -> dict[str, Any]:
        """Maps `budget.py`, `usage.py`, `spend.py`, and budget/usage CSV exports."""
        days = validate_positive_int(days, field_name="days", minimum=1, maximum=365)
        lookback_hours = validate_positive_int(
            lookback_hours, field_name="lookback_hours", minimum=1, maximum=720
        )
        if export_kind is not None and export_kind not in {"budget_csv", "usage_csv"}:
            raise PortfolioValidationError(
                f"Unsupported export_kind {export_kind!r}; expected 'budget_csv' or 'usage_csv'."
            )

        by_id, by_slug, _ = self._scoped_project_maps(scope)
        all_project_slugs = {
            str(r["slug"]): int(r["id"]) for r in self._registry.fetch_table("projects")
        }

        # Platform budget entries (stored in cost_gbp column, values are EUR)
        raw_budget = self._registry.fetch_table("budget")
        budget_items: list[dict[str, Any]] = []
        monthly_eur = 0.0
        annual_monthly_equiv_eur = 0.0
        for b in raw_budget:
            svc = str(b["service_name"])
            if svc in all_project_slugs and svc not in by_slug:
                continue
            active = bool(int(b.get("active") or 0))
            cost_eur = float(b.get("cost_gbp") or 0.0)
            if active:
                if b.get("period") == "monthly":
                    monthly_eur += cost_eur
                elif b.get("period") == "annual":
                    annual_monthly_equiv_eur += cost_eur / 12.0
            budget_items.append({
                "id": b["id"],
                "platform": b["platform"],
                "service_name": svc,
                "cost_eur": round(cost_eur, 2),
                "v1_column_name": "cost_gbp",
                "period": b["period"],
                "active": active,
                "notes": b.get("notes"),
            })

        # API registry (sanitized: auth_key_ref is opaque reference only)
        raw_apis = self._registry.fetch_table("api_registry")
        apis_out = [
            {
                "id": a["id"],
                "name": a["name"],
                "provider": a["provider"],
                "auth_key_ref": a.get("auth_key_ref") if scope.can_view_sensitive_system_details else "redacted_ref",
                "billing_model": a.get("billing_model"),
                "cost_unit": a.get("cost_unit"),
                "cost_per_unit_eur": a.get("cost_per_unit_gbp"),
                "active": bool(int(a.get("active") or 0)),
            }
            for a in raw_apis
        ]

        # API usage costs-by-project (scope-filtered; out-of-scope projects excluded)
        cutoff_usage = self._as_of_dt - timedelta(days=days)
        raw_api_usage = self._registry.fetch_table("api_usage")
        by_proj_usage: dict[Optional[str], dict[str, Any]] = {}
        api_30d_eur = 0.0
        for u in raw_api_usage:
            rec_dt = parse_strict_utc(u["recorded_at"], field_name="recorded_at")
            if rec_dt < cutoff_usage:
                continue
            pid = u.get("project_id")
            if pid is not None:
                proj = by_id.get(int(pid))
                if proj is None:
                    continue  # Out-of-scope project usage MUST NOT leak into totals!
                key = proj["project_uid"]
                name = proj["name"]
            else:
                key = None
                name = "Unattributed"
            cost_eur = float(u.get("cost_gbp") or 0.0)
            api_30d_eur += cost_eur
            slot = by_proj_usage.setdefault(
                key,
                {
                    "project_uid": key,
                    "project_name": name,
                    "cost_eur": 0.0,
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "calls": 0,
                },
            )
            slot["cost_eur"] = round(slot["cost_eur"] + cost_eur, 4)
            slot["tokens_in"] += int(u.get("tokens_in") or 0)
            slot["tokens_out"] += int(u.get("tokens_out") or 0)
            slot["calls"] += int(u.get("call_count") or 0)

        costs_by_project = sorted(
            by_proj_usage.values(),
            key=lambda x: (-x["cost_eur"], x["project_name"]),
        )

        # Anthropic Console CSV usage (only exposed in detail when permitted; totals preserved)
        raw_anth = self._registry.fetch_table("anthropic_usage")
        since_date = (self._as_of_dt.date() - timedelta(days=days)).isoformat()
        anth_rows = [r for r in raw_anth if str(r["usage_date"]) >= since_date]
        anth_total_in = sum(
            int(r["input_tokens"])
            + int(r["cache_write_5m"])
            + int(r["cache_write_1h"])
            + int(r["cache_read"])
            for r in anth_rows
        )
        anth_total_out = sum(int(r["output_tokens"]) for r in anth_rows)
        anth_total_eur = round(sum(float(r["cost_usd"]) for r in anth_rows), 2)
        by_model: dict[str, dict[str, Any]] = {}
        for r in anth_rows:
            m = str(r["model"])
            slot = by_model.setdefault(
                m,
                {"model": m, "input_total": 0, "output_total": 0, "estimated_eur": 0.0},
            )
            slot["input_total"] += (
                int(r["input_tokens"])
                + int(r["cache_write_5m"])
                + int(r["cache_write_1h"])
                + int(r["cache_read"])
            )
            slot["output_total"] += int(r["output_tokens"])
            slot["estimated_eur"] = round(slot["estimated_eur"] + float(r["cost_usd"]), 4)

        # Suim per-project spend rollups (native USD/hr vs projects.cost_limit_hr)
        spend_cutoff = self._as_of_dt - timedelta(hours=lookback_hours)
        raw_spend = self._registry.fetch_table("project_spend")
        spend_agg: dict[Optional[str], list[float]] = {}
        for sp in raw_spend:
            end_dt = parse_strict_utc(sp["window_end"], field_name="window_end")
            if end_dt < spend_cutoff:
                continue
            start_dt = parse_strict_utc(sp["window_start"], field_name="window_start")
            hours = (end_dt - start_dt).total_seconds() / 3600.0
            if hours <= 0:
                continue
            slug = sp.get("project_id")
            if slug is not None and slug in all_project_slugs and slug not in by_slug:
                continue  # Out-of-scope canary spend MUST NOT leak!
            slot = spend_agg.setdefault(slug, [0.0, 0.0])
            slot[0] += float(sp["cost_usd"])
            slot[1] += hours

        spend_projects: list[dict[str, Any]] = []
        for slug, (cost_usd, hours) in spend_agg.items():
            rate = round(cost_usd / hours, 6) if hours else 0.0
            proj = by_slug.get(slug) if slug else None
            limit_hr = proj.get("cost_limit_hr") if proj else None
            spend_projects.append({
                "project_uid": proj["project_uid"] if proj else None,
                "project_slug": slug,
                "spend_usd_per_hr": rate,
                "cost_limit_hr_usd": limit_hr,
                "over_budget": limit_hr is not None and rate > float(limit_hr),
                "currency": "USD",
            })
        spend_projects.sort(key=lambda x: -x["spend_usd_per_hr"])

        monthly_platform_eur = round(monthly_eur + annual_monthly_equiv_eur, 2)
        body: dict[str, Any] = {
            "domain": "budget_and_usage",
            "v1_endpoints_mapped": [
                "GET /api/budget",
                "GET /api/budget/summary",
                "GET /api/apis",
                "GET /api/apis/costs-by-project",
                "GET /api/usage/summary",
                "GET /api/usage/daily",
                "GET /api/usage/by-model",
                "GET /api/usage/by-key",
                "GET /api/spend/summary",
                "GET /api/spend/recent",
                "GET /api/export/budget.csv",
                "GET /api/export/usage.csv",
            ],
            "budget_summary": {
                "monthly_platform_eur": monthly_platform_eur,
                "api_window_eur": round(api_30d_eur, 2),
                "total_eur": round(monthly_platform_eur + api_30d_eur, 2),
                "currency": "EUR",
                "currency_provenance_note": "DB column cost_gbp stores EUR values per CLAUDE.md.",
            },
            "budget_entries": budget_items,
            "api_registry": apis_out,
            "costs_by_project": costs_by_project,
            "anthropic_usage": {
                "window_days": days,
                "total_input_tokens": anth_total_in,
                "total_output_tokens": anth_total_out,
                "estimated_cost_eur": anth_total_eur,
                "v1_column_provenance_note": (
                    "AUDIT-001 finding preserved: v1 routers/usage.py stores EUR-converted "
                    "estimates inside anthropic_usage.cost_usd; surfaced explicitly without mutation."
                ),
                "by_model": sorted(by_model.values(), key=lambda m: -m["estimated_eur"]),
            },
            "suim_spend": {
                "lookback_hours": lookback_hours,
                "currency": "USD",
                "projects": spend_projects,
            },
        }

        if export_kind == "budget_csv":
            csv_text = _to_csv_text(
                [
                    {
                        "platform": b["platform"],
                        "service_name": b["service_name"],
                        "cost_eur": b["cost_eur"],
                        "period": b["period"],
                        "active": int(b["active"]),
                        "notes": b["notes"] or "",
                    }
                    for b in budget_items
                ],
                ["platform", "service_name", "cost_eur", "period", "active", "notes"],
            )
            body["export_format"] = "csv"
            body["filename"] = "rialu-budget-scoped.csv"
            body["csv_content"] = csv_text
            body["integrity_sha256"] = payload_sha256({"csv_content": csv_text})
        elif export_kind == "usage_csv":
            csv_text = _to_csv_text(
                [
                    {
                        "usage_date": r["usage_date"],
                        "model": r["model"],
                        "api_key_name": (
                            r.get("api_key_name") or ""
                            if scope.can_view_sensitive_system_details
                            else "redacted_key_name"
                        ),
                        "input_tokens": r["input_tokens"],
                        "output_tokens": r["output_tokens"],
                        "estimated_eur_in_cost_usd_col": r["cost_usd"],
                    }
                    for r in anth_rows
                ],
                [
                    "usage_date",
                    "model",
                    "api_key_name",
                    "input_tokens",
                    "output_tokens",
                    "estimated_eur_in_cost_usd_col",
                ],
            )
            body["export_format"] = "csv"
            body["filename"] = "rialu-usage-scoped.csv"
            body["csv_content"] = csv_text
            body["integrity_sha256"] = payload_sha256({"csv_content": csv_text})

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body=body,
        )

    # ── 7. Mnemos Memory Metadata & Scoped Read-Only Search ──────────────────

    def get_mnemos_view(
        self, scope: ReadScope, *, query: Optional[str] = None, top: int = 6
    ) -> dict[str, Any]:
        """Maps `GET /api/mnemos/stats` and read-only `POST /api/mnemos/search`."""
        top = validate_positive_int(top, field_name="top", minimum=1, maximum=50)
        snap = self._external.get_mnemos_snapshot()
        availability = str(snap.get("availability") or "unknown")
        observed_at = snap.get("observed_at")

        if availability in {"unavailable", "unconfigured"} or snap.get("stats") is None:
            return make_read_envelope(
                contract_version=SYSTEM_CONTRACT_VERSION,
                scope=scope,
                generated_at=self._as_of_utc,
                source_mode="disposable_fixture_read_only",
                body={
                    "domain": "mnemos",
                    "v1_endpoints_mapped": [
                        "GET /api/mnemos/stats",
                        "POST /api/mnemos/search (read-only)",
                        "POST /api/mnemos/ingest (held write)",
                    ],
                    "availability": availability,
                    "freshness": availability,
                    "observed_at": observed_at,
                    "age_seconds": None,
                    "stats": None,
                    "total_documents": None,
                    "search": None if query is None else {"query": query, "hits": [], "count": None},
                    "reason": snap.get("reason") or "Mnemos snapshot unavailable; document count is unknown, not zero.",
                },
            )

        freshness, age_s = compute_freshness(
            observed_at,
            self._as_of_dt,
            stale_after_seconds=EXTERNAL_STALE_AFTER_SECONDS,
            unobserved_state="absent",
        )

        docs = [
            d for d in (snap.get("documents") or [])
            if scope.allows_classification(d.get("access_classification"))
        ]
        search_res = None
        if query is not None:
            if not isinstance(query, str) or not query.strip():
                raise PortfolioValidationError("Mnemos search query must be a non-empty string.")
            q_low = query.strip().lower()
            hits = [
                {
                    "doc_uid": d["doc_uid"],
                    "title": d["title"],
                    "source": d["source"],
                    "sft_tag": d["sft_tag"],
                    "snippet": d["snippet"],
                    "score": d["score"],
                }
                for d in docs
                if q_low in d["title"].lower() or q_low in d["snippet"].lower()
            ][:top]
            search_res = {
                "query": query.strip(),
                "count": len(hits),
                "hits": hits,
            }

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self._as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "mnemos",
                "v1_endpoints_mapped": [
                    "GET /api/mnemos/stats",
                    "POST /api/mnemos/search (read-only)",
                    "POST /api/mnemos/ingest (held write)",
                ],
                "availability": availability,
                "freshness": freshness,
                "observed_at": observed_at,
                "age_seconds": age_s,
                "stats": snap["stats"],
                "total_documents": snap["stats"].get("total"),
                "scoped_sample_documents_count": len(docs),
                "search": search_res,
                "reason": snap.get("reason"),
            },
        )
