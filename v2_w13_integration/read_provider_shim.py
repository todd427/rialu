"""
v2_w13_integration/read_provider_shim.py — Tulip-owned read-provider integration
shim implementing `v2_ops_integration.read_model_seam.PortfolioReadModelProvider`
over Iris's actual `v2_portfolio_read.PortfolioReadService`.

OWNERSHIP & BOUNDARY CONTRACT:
- Does NOT modify `v2_portfolio_read/` (Iris) or `v2_ops_integration/` (Poppy).
- Opens Iris's `PortfolioReadService` strictly read-only over a disposable
  materialized 23-table SQLite fixture (`mode=ro` + `PRAGMA query_only = ON`).
- Never imports `ux/rialu-006-ops/preview_api.py`, `system_fixtures.py`, or
  `fixtures_data.py`.
- Preserves Iris's exact evidence-based MCP reconciliation:
  14 logical servers (`foxxe-mcp/fleet.toml@3e69120`), 15 evidenced deployments
  (including separated Ainm Sprite trial `dep_sprite_ainm-trial`), 6 legacy v1
  static entries (`routers/mcp_status.py`), 8 missing from legacy, `ainm-ay`
  evidenced trial alias, `ainm3` explicitly flagged `unevidenced` and NEVER
  conflated as a third deployment, zero live network probes.
- Classifies synthetic fixture counts honestly (172 OPS-ledger synthetic projects
  vs 8 PORTFOLIO-001 System-census synthetic projects; zero fake live records).
"""

from __future__ import annotations

import copy
import csv
import io
from pathlib import Path
import tempfile
from typing import Any, Optional

from v2_ops_integration.composition import OpsIntegrationComposition
from v2_ops_integration.read_model_seam import DefaultSyntheticOpsReadModelProvider
from v2_ops_integration.scope import IntegrationScope
from v2_ops_preview.contracts import new_preview_uid, utc_now
from v2_portfolio_read.contracts import (
    MCP_RECONCILE_CONTRACT_VERSION,
    OPS_CONTRACT_VERSION,
    SYSTEM_CONTRACT_VERSION,
    PortfolioAccessDeniedError,
    PortfolioValidationError,
)
from v2_portfolio_read.service import PortfolioReadService

SYSTEM_PROVENANCE_NOTE = (
    "Backed by Iris's read-only v2_portfolio_read.PortfolioReadService over a "
    "disposable 23-table SQLite fixture (mode=ro, PRAGMA query_only=ON). "
    "Synthetic offline models only — no live database, no live probes, no writes."
)

FONAMH_BOUNDARY_NOTICE = (
    "Infrastructure service monitoring only (Fly.io & Railway). "
    "Customer management, production release approvals, and commercial operations "
    "belong exclusively to Fónamh (independent repo & authority; zero coupling)."
)


def _portfolio_scope_for(scope: IntegrationScope) -> str:
    """Map IntegrationScope cleanly to PortfolioReadService scope vocabulary."""
    if scope.requested == "restricted_contributor":
        return "restricted_contributor"
    if scope.ops_scope in {"owner", "assistant", "viewer"}:
        return scope.ops_scope
    return "assistant"


class IrisPortfolioReadModelProvider:
    """Concrete `PortfolioReadModelProvider` backed by Iris's `PortfolioReadService`."""

    provider_id = "iris_portfolio_read_service_shim/0.1"
    synthetic_only = True

    def __init__(
        self,
        *,
        coverage_mode: str = "default",
        portfolio_coverage_mode: str = "complete",
        sentinel_mode: str = "available",
        mnemos_mode: str = "available",
        include_unevidenced_ainm3: bool = True,
        include_mcp_conflict: bool = False,
        readonly_sqlite_dir: Optional[Path] = None,
    ) -> None:
        self._coverage_mode = coverage_mode
        self._ops_fixture_provider = DefaultSyntheticOpsReadModelProvider(coverage_mode=coverage_mode)
        self._owned_tmp_dir: Optional[tempfile.TemporaryDirectory[str]] = None
        if readonly_sqlite_dir is not None:
            sqlite_dir = Path(readonly_sqlite_dir).resolve()
            sqlite_dir.mkdir(parents=True, exist_ok=True)
        else:
            self._owned_tmp_dir = tempfile.TemporaryDirectory(prefix="rialu-w13-portfolio-ro-")
            sqlite_dir = Path(self._owned_tmp_dir.name)
        self.readonly_db_path = sqlite_dir / "portfolio_read_fixture_ro.db"
        self.service = PortfolioReadService.from_disposable_sqlite(
            self.readonly_db_path,
            coverage_mode=portfolio_coverage_mode,
            sentinel_mode=sentinel_mode,
            mnemos_mode=mnemos_mode,
            include_unevidenced_ainm3=include_unevidenced_ainm3,
            include_mcp_conflict=include_mcp_conflict,
        )

    def close(self) -> None:
        if self._owned_tmp_dir is not None:
            self._owned_tmp_dir.cleanup()
            self._owned_tmp_dir = None

    # ── PortfolioReadModelProvider Protocol methods ──────────────────────────

    def build_fixture_bundle(self, *, coverage_mode: str = "default") -> dict[str, Any]:
        """Return canonical OPS-ledger synthetic fixture bundle (172 OPS fixture projects)."""
        return self._ops_fixture_provider.build_fixture_bundle(
            coverage_mode=coverage_mode or self._coverage_mode
        )

    def get_source_provenance(self) -> dict[str, Any]:
        mcp = self.service.get_mcp_reconciliation("owner")
        summary = mcp["reconciliation_summary"]
        portfolio_read = self.service.get_portfolio("owner", view="all")
        return {
            "provider_id": self.provider_id,
            "service_class": "v2_portfolio_read.service.PortfolioReadService",
            "registry_source": self.service.registry_source.source_name,
            "synthetic_only": True,
            "read_only": True,
            "live_data_connected": False,
            "no_live_probes": True,
            "live_probes_executed": int(mcp["sources"]["live_probes_executed"]),
            "no_private_credentials": True,
            "no_fake_live_records": True,
            "contract_versions": {
                "portfolio": OPS_CONTRACT_VERSION,
                "system": SYSTEM_CONTRACT_VERSION,
                "mcp": MCP_RECONCILE_CONTRACT_VERSION,
            },
            "fixture_count_classification": {
                "ops_ledger_synthetic_projects_owner": 172,
                "ops_ledger_synthetic_projects_restricted": 171,
                "ops_ledger_attention_briefs_owner": 11,
                "ops_ledger_attention_briefs_restricted": 10,
                "portfolio_read_system_census_projects_owner": int(portfolio_read["project_count"]),
                "portfolio_read_system_census_active": int(portfolio_read["active_project_count"]),
                "portfolio_read_system_census_archived": int(portfolio_read["archived_project_count"]),
                "live_imported_projects": 0,
                "note": (
                    "Counts reflect two explicitly separated offline synthetic fixture sets "
                    "(W12 OPS ledger 172-project scale model vs PORTFOLIO-001 8-project System census fixture); "
                    "zero live portfolio records are imported."
                ),
            },
            "mcp_reconciliation": {
                "foxxe_mcp_manifest_commit": mcp["sources"]["foxxe_mcp_manifest_commit"],
                "manifest_server_count": int(summary["manifest_server_count"]),
                "total_distinct_deployments": int(summary["total_distinct_deployments"]),
                "legacy_static_count": int(summary["legacy_static_count"]),
                "missing_from_legacy_count": int(summary["missing_from_legacy_count"]),
                "evidenced_client_aliases_count": int(summary["evidenced_client_aliases_count"]),
                "unevidenced_client_aliases_count": int(summary["unevidenced_client_aliases_count"]),
                "ainm_trial_separated": True,
                "ainm3_unevidenced": True,
            },
        }

    def get_system_read_model_contract(self, scope: IntegrationScope) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        overview = self.service.get_system_overview(p_scope)
        categories = [
            {
                "category": "worklog",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W13-INTEGRATION-001 (Tulip)",
                "endpoint": "/api/system/worklog",
                "integration_seam_status": "active_offline_portfolio_read_service",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "portfolio",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W13-INTEGRATION-001 (Tulip)",
                "endpoint": "/api/system/projects",
                "integration_seam_status": "active_offline_portfolio_read_service",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "machines",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W12-INTEGRATION-001 (Poppy)",
                "endpoint": "/api/system/machines",
                "integration_seam_status": "active_offline_portfolio_read_service_plus_ops_auth",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "deployments",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W13-INTEGRATION-001 (Tulip)",
                "endpoint": "/api/system/deployments",
                "integration_seam_status": "active_offline_portfolio_read_service",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "sentinel",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W13-INTEGRATION-001 (Tulip)",
                "endpoint": "/api/system/sentinel",
                "integration_seam_status": "active_offline_portfolio_read_service",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "budget_apis",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W13-INTEGRATION-001 (Tulip)",
                "endpoint": "/api/system/budget",
                "integration_seam_status": "active_offline_portfolio_read_service",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "mnemos",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / RIALU-W13-INTEGRATION-001 (Tulip)",
                "endpoint": "/api/system/mnemos",
                "integration_seam_status": "active_offline_portfolio_read_service",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
            {
                "category": "mcp",
                "owner_track": "RIALU-PORTFOLIO-001 (Iris) / Foxxe-MCP fleet.toml@3e69120",
                "endpoint": "/api/system/mcp",
                "integration_seam_status": "active_offline_portfolio_read_service_14_servers_15_deployments",
                "read_only": True,
                "placeholder_counted_as_parity": False,
            },
        ]
        return {
            "seam_version": "portfolio-read-seam/0.1",
            "provider_id": self.provider_id,
            "synthetic_only": True,
            "read_only": True,
            "live_data_connected": False,
            "scope": scope.to_ops_dict(),
            "categories": categories,
            "system_overview": overview["system_tabs"],
            "source_provenance": self.get_source_provenance(),
        }

    # ── Direct 8-Category System Read Adapters ───────────────────────────────

    def get_system_overview(self, scope: IntegrationScope) -> dict[str, Any]:
        return self.service.get_system_overview(_portfolio_scope_for(scope))

    def get_system_worklog(self, scope: IntegrationScope, *, days: int = 90) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        clamped_days = days if days in {30, 90, 365} else 90
        wl = self.service.get_worklog(p_scope, limit=100)
        cm = self.service.get_commits(p_scope, days=clamped_days, fmt="json")
        st = wl["stats"]
        commit_series = [
            {
                "date": str(row["date"]),
                "commits": int(row["total_commits"]),
                "loc_changed": int(row["lines_added"]) + int(row["lines_removed"]),
                "lines_added": int(row["lines_added"]),
                "lines_removed": int(row["lines_removed"]),
            }
            for row in cm.get("series", [])
        ]
        entries = [
            {
                "entry_id": str(e["entry_id"]),
                "project_uid": str(e["project_uid"]),
                "project_name": str(e["project_name"]),
                "project_status": str(e["project_status"]),
                "date": str(e["date"]),
                "minutes": int(e["minutes"]),
                "session_type": str(e["session_type"]),
                "notes": str(e["notes"]),
                "is_auto_git": bool(e["is_auto_git"]),
                "source_kind": "auto-git (fixture)" if e["is_auto_git"] else "manual (fixture)",
                "commit_count": int(e.get("commit_count") or 0),
                "loc_added": int(e.get("lines_added") or 0),
                "loc_deleted": int(e.get("lines_removed") or 0),
            }
            for e in wl.get("entries", [])
        ]
        top_raw = st.get("top_project")
        if isinstance(top_raw, dict):
            top_name = str(top_raw.get("name") or "None")
            top_mins = int(top_raw.get("total") or 0)
        else:
            top_name = str(top_raw or "None")
            top_mins = 0
        return {
            "contract_version": wl["contract_version"],
            "domain": "worklog",
            "read_only": True,
            "synthetic_only": True,
            "live_data_connected": False,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
            "scope": wl["scope"],
            "generated_at": wl["generated_at"],
            "days": clamped_days,
            "stats": {
                "week_minutes": int(st["minutes_this_week"]),
                "sessions_7d": int(st["sessions_7d"]),
                "top_project": top_name,
                "top_project_minutes": top_mins,
                "streak_days": int(st["streak_days"]),
                "loc_added_week": int(st["lines_added_week"]),
                "loc_deleted_week": int(st["lines_removed_week"]),
                "loc_changed_week": int(st["lines_added_week"]) + int(st["lines_removed_week"]),
                "total_scoped_entries": int(st["total_scoped_entries"]),
            },
            "commit_summary": {
                "from": cm["from"],
                "to": cm["to"],
                "total_commits": int(cm["total_commits"]),
                "total_days_active": int(cm["total_days_active"]),
                "total_lines_added": int(cm["total_lines_added"]),
                "total_lines_removed": int(cm["total_lines_removed"]),
                "peak_day": cm.get("peak_day"),
            },
            "commit_series": commit_series,
            "entries": entries,
            "raw_worklog": wl,
        }

    def get_system_projects(self, scope: IntegrationScope) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        census = self.service.get_projects_census(p_scope)
        port = self.service.get_portfolio(p_scope, view="all")
        mach = self.service.get_machines_and_repos(p_scope)

        div_entries = mach.get("divergence", {}).get("entries", [])
        div_by_uid = {str(d["project_uid"]): d for d in div_entries}
        census_by_uid = {str(p["project_uid"]): p for p in census.get("projects", [])}

        projects_out: list[dict[str, Any]] = []
        constellations: set[str] = set()
        div_counts = {"stale_active": 0, "no_trigger": 0, "narrative_stale": 0, "healthy": 0}

        for p in port.get("projects", []):
            p_uid = str(p["project_uid"])
            c_rec = census_by_uid.get(p_uid, {})
            d_rec = div_by_uid.get(p_uid, {})
            prg_uid = str(p.get("programme_uid") or "ungrouped")
            constellations.add(prg_uid)

            v1_status = str(c_rec.get("status") or p.get("lifecycle_state") or "development")
            if v1_status not in {"research", "development", "running", "deployed", "paused", "shipped", "archived"}:
                v1_status = "development"
            health = str(d_rec.get("health") or "healthy")
            narrative_health = str(d_rec.get("narrative_health") or "aligned")
            if health == "stale-active":
                div_counts["stale_active"] += 1
            elif health == "no-trigger":
                div_counts["no_trigger"] += 1
            else:
                div_counts["healthy"] += 1
            if narrative_health == "narrative-stale":
                div_counts["narrative_stale"] += 1

            started_at = c_rec.get("started_at")
            started_src = str(c_rec.get("started_at_source") or "unknown")
            dep = p.get("deployment") or {}
            projects_out.append({
                "project_uid": p_uid,
                "name": str(p["name"]),
                "programme_uid": prg_uid,
                "constellation": prg_uid,
                "v1_status": v1_status,
                "is_archived": bool(p.get("is_archived", False)),
                "phase": str(p.get("phase") or "unknown"),
                "runtime": str(dep.get("status") or "unknown"),
                "deployment_target": str(dep.get("target") or "none"),
                "health": health,
                "narrative_health": narrative_health,
                "commits_since_narrative": int(d_rec.get("commits_since_narrative") or 0),
                "commits_7d": int(d_rec.get("commits_7d") or 0),
                "started_at": str(started_at) if started_at else None,
                "started_at_display": str(started_at) if started_at else "Unknown",
                "started_at_source": started_src,
                "created_at_registration": c_rec.get("created_at_registration"),
                "brief_count": len(p.get("briefs") or []),
                "notes": str(d_rec.get("reason") or f"Read-only PortfolioReadService census entry ({started_src})."),
            })

        gh = mach.get("github_repos", {})
        untracked = [
            r for r in gh.get("repos", []) if not r.get("tracked") and not r.get("archived")
        ]

        return {
            "contract_version": census["contract_version"],
            "domain": "projects_portfolio",
            "read_only": True,
            "synthetic_only": True,
            "live_data_connected": False,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
            "epistemic_note": census["epistemic_note"],
            "scope": census["scope"],
            "generated_at": census["generated_at"],
            "total_projects": int(port["project_count"]),
            "active_projects": int(port["active_project_count"]),
            "archived_projects": int(port["archived_project_count"]),
            "census": {
                "total_scoped_projects": int(census["total_scoped_projects"]),
                "matched_with_started_at": int(census["matched_with_started_at"]),
                "unknown_started_at_count": int(census["unknown_started_at_count"]),
                "by_status": copy.deepcopy(census["by_status"]),
                "by_started_at_source": copy.deepcopy(census["by_started_at_source"]),
                "lifecycle_runs_count": int(census["lifecycle_runs_count"]),
            },
            "divergence": div_counts,
            "constellations": sorted(constellations),
            "projects": projects_out,
            "untracked_repos": untracked,
            "github_repos_summary": {
                "total_scoped": int(gh.get("total_scoped", 0)),
                "untracked_active_count": int(gh.get("untracked_active_count", 0)),
                "archived_count": int(gh.get("archived_count", 0)),
            },
        }

    def get_system_project_commits(
        self,
        scope: IntegrationScope,
        project_uid: str,
        *,
        days: int = 90,
        fmt: str = "json",
    ) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        clamped_days = days if days in {30, 90, 365} else 90
        data = self.service.get_commits(p_scope, days=clamped_days, project_uid=project_uid, fmt=fmt)
        if fmt == "json":
            data["series_chart"] = [
                {
                    "date": str(row["date"]),
                    "commits": int(row["total_commits"]),
                    "loc_changed": int(row["lines_added"]) + int(row["lines_removed"]),
                }
                for row in data.get("series", [])
            ]
        return data

    def get_system_machines(
        self,
        scope: IntegrationScope,
        ops_comp: OpsIntegrationComposition,
    ) -> dict[str, Any]:
        """Compose Iris's 7 Firstlight machine telemetry read models with live W12 OPS auth & planner."""
        p_scope = _portfolio_scope_for(scope)
        mach = self.service.get_machines_and_repos(p_scope)
        ops_workers_resp = ops_comp.get_workers(scope.requested)
        ops_w_by_uid = {str(w["worker_uid"]): w for w in ops_workers_resp["workers"]}

        workers_out: list[dict[str, Any]] = []
        observed_processes: list[dict[str, Any]] = []
        repo_rows: list[dict[str, Any]] = []

        for m in mach.get("machines", []):
            w_uid = str(m["worker_uid"])
            ops_w = ops_w_by_uid.get(w_uid, {})
            tel = m.get("telemetry") or {}
            gpus_raw = tel.get("gpus") or []
            gpus = [
                {
                    "index": int(g.get("index", idx)),
                    "name": str(g.get("name") or f"GPU {idx}"),
                    "util_pct": g.get("load_pct"),
                    "temp_c": g.get("temp_c"),
                    "mem_used_mb": g.get("mem_used_mb"),
                    "mem_total_mb": g.get("mem_total_mb"),
                }
                for idx, g in enumerate(gpus_raw)
            ]
            workers_out.append({
                "worker_uid": w_uid,
                "slug": str(m["hostname"]),
                "name": str(m["display_name"]),
                "icon": str(m["glyph"]),
                "role": str(m.get("role") or "worker"),
                "policy_eligible": not bool(m.get("policy_excluded", False)),
                "policy_excluded": bool(m.get("policy_excluded", False)),
                "intermittent_by_design": bool(m.get("intermittent_by_design", False)),
                "freshness": str(m.get("freshness") or "unknown"),
                "observed_at": m.get("observed_at"),
                "age_seconds": m.get("age_seconds"),
                "uncertainty_note": m.get("uncertainty_note"),
                "telemetry": {
                    "cpu_pct": tel.get("cpu_pct"),
                    "cpu_temp_c": (tel.get("cpu") or {}).get("temp_c"),
                    "ram_pct": tel.get("ram_pct"),
                    "gpu_pct": tel.get("gpu_pct"),
                    "gpu_aggregation": str(tel.get("gpu_aggregation") or "unknown"),
                    "load_1m": tel.get("load_1m"),
                    "gpus": gpus,
                    "last_known_snapshot": tel.get("last_known_snapshot"),
                },
                "coder_matrix": ops_w.get("coder_matrix", {}),
            })
            for proc in m.get("processes", []):
                observed_processes.append({
                    "machine": f"{m['glyph']} {m['display_name']}",
                    "worker_uid": w_uid,
                    "process_uid": str(proc.get("process_uid") or proc.get("pane_id") or proc.get("pid") or "proc"),
                    "kind": str(proc.get("kind") or proc.get("command") or "session"),
                    "project": str(proc.get("project_name") or proc.get("project") or "unknown"),
                    "state": str(proc.get("state") or proc.get("status") or "unknown"),
                    "detail": str(proc.get("summary") or proc.get("last_lines") or proc.get("command") or ""),
                })
            for repo in m.get("repos", []):
                repo_rows.append({
                    "machine": f"{m['glyph']} {m['display_name']}",
                    "worker_uid": w_uid,
                    "repo": str(repo.get("repo_name") or repo.get("name") or "unknown"),
                    "branch": str(repo.get("branch") or "unknown"),
                    "dirty": bool(repo.get("dirty", False)),
                    "ahead": int(repo.get("ahead") or 0),
                    "behind": int(repo.get("behind") or 0),
                    "last_commit": str(repo.get("last_commit") or repo.get("head_sha") or "unknown"),
                })

        return {
            "contract_version": mach["contract_version"],
            "domain": "machines_and_repos",
            "read_only": True,
            "synthetic_only": True,
            "live_data_connected": False,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
            "security_boundary_note": (
                "Observation-only telemetry (PortfolioReadService) + simulated worker auth ledger "
                "(OpsIntegrationComposition). Interactive PTY terminals, send-keys, and live worker "
                "claims remain HELD (RIALU-008 / authority_conferred = 0)."
            ),
            "scope": mach["scope"],
            "generated_at": mach["generated_at"],
            "fleet_summary": mach["fleet_summary"],
            "planner_recommendation": ops_workers_resp.get("planner_recommendation"),
            "workers": workers_out,
            "observed_processes": observed_processes,
            "repo_status": repo_rows,
        }

    def get_system_deployments(self, scope: IntegrationScope) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        dep = self.service.get_deployments(p_scope)
        return {
            **dep,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
            "boundary_notice": FONAMH_BOUNDARY_NOTICE,
            "history_provenance_note": (
                "Deployment records come strictly from Iris's offline PortfolioReadService fixture; "
                "live Fly.io / Railway polling and mutations remain HELD."
            ),
        }

    def get_system_sentinel(self, scope: IntegrationScope) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        sent = self.service.get_sentinel(p_scope)
        return {
            **sent,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
            "admin_settings_held_note": (
                "Sentinel admin mutations and live blocklist pushes are HELD (REM-03 / authority_conferred = 0). "
                "Only RFC 5737 synthetic TEST-NET IP addresses are used."
            ),
        }

    def get_system_budget(
        self,
        scope: IntegrationScope,
        *,
        days: int = 30,
        lookback_hours: int = 24,
    ) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        bud = self.service.get_budget_and_usage(p_scope, days=days, lookback_hours=lookback_hours)
        return {
            **bud,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
        }

    def preview_budget_csv(self, csv_text: str) -> dict[str, Any]:
        """Stateless offline preview parser for Anthropic usage CSV — ZERO persistence or mutation."""
        text = (csv_text or "").strip()
        if not text:
            raise PortfolioValidationError("CSV input must be non-empty.")
        reader = csv.DictReader(io.StringIO(text))
        rows_parsed = 0
        total_in = 0
        total_out = 0
        for row in reader:
            try:
                inp = int(str(row.get("input_tokens") or "0").strip())
                out = int(str(row.get("output_tokens") or "0").strip())
            except ValueError as exc:
                raise PortfolioValidationError("CSV rows must contain integer input_tokens and output_tokens.") from exc
            if inp < 0 or out < 0:
                raise PortfolioValidationError("Token counts must be non-negative.")
            total_in += inp
            total_out += out
            rows_parsed += 1
        if rows_parsed == 0:
            raise PortfolioValidationError("No data rows found in CSV (expected header input_tokens,output_tokens).")
        est_eur = round((total_in / 1_000_000.0) * 3.0 + (total_out / 1_000_000.0) * 15.0, 2)
        return {
            "status": "preview_only_no_write",
            "read_only": True,
            "writes_performed": 0,
            "authority_conferred": 0,
            "rows_parsed": rows_parsed,
            "input_tokens": total_in,
            "output_tokens": total_out,
            "estimated_cost_eur": est_eur,
            "reason": (
                f"Parsed {rows_parsed} CSV row(s) offline ({total_in:,} in / {total_out:,} out ≈ €{est_eur:.2f}); "
                "read-only preview only — persistent budget ledger writes remain HELD."
            ),
        }

    def get_system_mnemos(
        self,
        scope: IntegrationScope,
        *,
        query: Optional[str] = None,
        top: int = 8,
    ) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        mn = self.service.get_mnemos(p_scope, query=query, top=top)
        return {
            **mn,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
        }

    def get_system_mcp(self, scope: IntegrationScope) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        mcp = self.service.get_mcp_reconciliation(p_scope)
        return {
            **mcp,
            "provenance_note": SYSTEM_PROVENANCE_NOTE,
        }

    def export_system_csv(
        self,
        scope: IntegrationScope,
        kind: str,
        *,
        days: int = 90,
    ) -> tuple[str, str]:
        """Generate scoped CSV exports directly from PortfolioReadService."""
        p_scope = _portfolio_scope_for(scope)
        if kind == "worklog":
            res = self.service.export_worklog_csv(p_scope, days=days)
            return "text/csv; charset=utf-8", str(res["csv_content"])
        if kind == "commits":
            res = self.service.get_commits(p_scope, days=days, fmt="csv")
            return "text/csv; charset=utf-8", str(res["csv_content"])
        if kind == "projects":
            res = self.service.export_portfolio(p_scope, fmt="csv", include_archived=True)
            return "text/csv; charset=utf-8", str(res["csv_content"])
        if kind == "sentinel":
            res = self.service.get_sentinel(p_scope, export_csv=True)
            return "text/csv; charset=utf-8", str(res["csv_content"])
        if kind == "budget":
            res = self.service.get_budget_and_usage(p_scope, export_kind="budget_csv")
            return "text/csv; charset=utf-8", str(res["csv_content"])
        if kind == "usage":
            res = self.service.get_budget_and_usage(p_scope, export_kind="usage_csv")
            return "text/csv; charset=utf-8", str(res["csv_content"])
        raise PortfolioValidationError(f"Unknown CSV export kind: {kind!r}")

    def record_held_system_action(
        self,
        scope: IntegrationScope,
        action: str,
        target: str = "",
    ) -> dict[str, Any]:
        """Return an explicit, non-mutating HELD response for live/write System controls."""
        act = str(action or "unknown").strip() or "unknown"
        tgt = str(target or "").strip()
        receipt_uid = new_preview_uid("held-sys")
        return {
            "contract_version": SYSTEM_CONTRACT_VERSION,
            "status": "held",
            "action": act,
            "target": tgt,
            "receipt_uid": receipt_uid,
            "scope": scope.to_ops_dict(),
            "read_only": True,
            "writes_performed": 0,
            "authority_conferred": 0,
            "dispatch_performed": False,
            "generated_at": utc_now(),
            "reason": (
                f"System action '{act}'"
                + (f" ({tgt})" if tgt else "")
                + " is explicitly HELD in offline qualification (read-only PortfolioReadService; "
                "zero live network probes, zero external writes, authority_conferred = 0)."
            ),
        }

    # ── Direct PortfolioReadService delegation for conformance verification ──

    def get_portfolio_read_detail(
        self, scope: IntegrationScope, kind: str, uid: str
    ) -> dict[str, Any]:
        p_scope = _portfolio_scope_for(scope)
        if kind == "project":
            return self.service.get_project_detail(p_scope, uid)
        if kind == "brief":
            return self.service.get_brief_detail(p_scope, uid)
        raise PortfolioValidationError(f"Unknown portfolio read detail kind: {kind!r}")
