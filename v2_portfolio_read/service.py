"""
v2_portfolio_read/service.py — Unified, strictly read-only facade combining:
- Source-aware scoped Portfolio & Brief read model (`PortfolioReadModel`)
- Scoped System parity read models (`SystemReadModel`)
- Foxxe-MCP 14-vs-6 fleet & alias reconciler (`McpFleetReconciler`)
- Poppy (`v2_ops_preview`) & Tulip (`RIALU-006-UX-003`) read-only consumer seams

Guarantees zero writes, zero live DB/network calls, fail-closed scope checks,
and secret/path hygiene on every response.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Optional

from v2_portfolio_read.contracts import (
    PINNED_EVIDENCE_REFS,
    SYSTEM_CONTRACT_VERSION,
    PortfolioWriteForbiddenError,
    ReadScope,
    make_read_envelope,
    payload_sha256,
    resolve_read_scope,
)
from v2_portfolio_read.fixtures import (
    DEFAULT_AS_OF_UTC,
    build_synthetic_fixture_bundle,
    materialize_disposable_v1_sqlite,
)
from v2_portfolio_read.mcp_reconciler import McpFleetReconciler
from v2_portfolio_read.portfolio_read import PortfolioReadModel
from v2_portfolio_read.source_adapters import (
    ExternalSnapshotSourceAdapter,
    GitEvidenceSourceAdapter,
    InMemoryRegistryAdapter,
    ReadOnlyRegistrySource,
    ReadOnlySQLiteRegistryAdapter,
    WorkerTelemetrySourceAdapter,
)
from v2_portfolio_read.system_read import SystemReadModel


class PortfolioReadService:
    """Single read-only entry point for RIALU-PORTFOLIO-001 adapters."""

    def __init__(
        self,
        *,
        fixture_bundle: Optional[dict[str, Any]] = None,
        sqlite_fixture_path: Optional[Path] = None,
        as_of_utc: Optional[str] = None,
        coverage_mode: str = "complete",
        sentinel_mode: str = "available",
        mnemos_mode: str = "available",
        include_unevidenced_ainm3: bool = False,
        include_mcp_conflict: bool = False,
    ) -> None:
        self.bundle = (
            copy.deepcopy(fixture_bundle)
            if fixture_bundle is not None
            else build_synthetic_fixture_bundle(
                as_of_utc=as_of_utc or DEFAULT_AS_OF_UTC,
                coverage_mode=coverage_mode,
                sentinel_mode=sentinel_mode,
                mnemos_mode=mnemos_mode,
                include_unevidenced_ainm3=include_unevidenced_ainm3,
                include_mcp_conflict=include_mcp_conflict,
            )
        )
        self.as_of_utc = as_of_utc or str(self.bundle["as_of_utc"])

        if sqlite_fixture_path is not None:
            self.registry_source: ReadOnlyRegistrySource = ReadOnlySQLiteRegistryAdapter(
                sqlite_fixture_path
            )
        else:
            self.registry_source = InMemoryRegistryAdapter(self.bundle["registry"])

        self.git_source = GitEvidenceSourceAdapter(self.bundle["git_evidence"])
        self.worker_source = WorkerTelemetrySourceAdapter(
            self.registry_source,
            self.bundle.get("worker_observations", []),
        )
        self.external_source = ExternalSnapshotSourceAdapter(
            self.bundle.get("external_snapshots", {})
        )

        self.portfolio = PortfolioReadModel(
            registry_source=self.registry_source,
            git_source=self.git_source,
            worker_source=self.worker_source,
            project_meta=self.bundle.get("project_meta", {}),
            programmes=self.bundle.get("programmes", []),
            as_of_utc=self.as_of_utc,
        )
        self.system = SystemReadModel(
            registry_source=self.registry_source,
            worker_source=self.worker_source,
            external_source=self.external_source,
            project_meta=self.bundle.get("project_meta", {}),
            as_of_utc=self.as_of_utc,
        )
        mcp_src = self.bundle["mcp_sources"]
        self.mcp = McpFleetReconciler(
            manifest_toml=mcp_src["manifest_toml"],
            manifest_commit=mcp_src["manifest_commit"],
            legacy_static_servers=mcp_src["legacy_static_servers"],
            legacy_static_commit=mcp_src["legacy_static_commit"],
            extra_deployments=mcp_src.get("extra_deployments", []),
            client_aliases=mcp_src.get("client_aliases", []),
            persisted_observations=mcp_src.get("persisted_observations", []),
            as_of_utc=self.as_of_utc,
        )

    @classmethod
    def from_disposable_sqlite(
        cls,
        db_path: Path,
        *,
        as_of_utc: str = DEFAULT_AS_OF_UTC,
        coverage_mode: str = "complete",
        sentinel_mode: str = "available",
        mnemos_mode: str = "available",
        include_unevidenced_ainm3: bool = False,
        include_mcp_conflict: bool = False,
    ) -> "PortfolioReadService":
        """Materialize a disposable 23-table v1 fixture DB and open it strictly read-only."""
        bundle = build_synthetic_fixture_bundle(
            as_of_utc=as_of_utc,
            coverage_mode=coverage_mode,
            sentinel_mode=sentinel_mode,
            mnemos_mode=mnemos_mode,
            include_unevidenced_ainm3=include_unevidenced_ainm3,
            include_mcp_conflict=include_mcp_conflict,
        )
        materialize_disposable_v1_sqlite(db_path, bundle)
        return cls(fixture_bundle=bundle, sqlite_fixture_path=db_path, as_of_utc=as_of_utc)

    # ── Read-only boundary guard ─────────────────────────────────────────────

    def mutate(self, *args: Any, **kwargs: Any) -> Any:
        raise PortfolioWriteForbiddenError(
            "PortfolioReadService is strictly read-only; mutations belong to authorized write seams."
        )

    # ── Portfolio endpoints ──────────────────────────────────────────────────

    def get_portfolio(
        self,
        scope_name: str,
        *,
        view: str = "all",
        programme_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        include_archived: Optional[bool] = None,
    ) -> dict[str, Any]:
        scope = resolve_read_scope(scope_name)
        return self.portfolio.get_portfolio(
            scope,
            view=view,
            programme_uid=programme_uid,
            project_uid=project_uid,
            include_archived=include_archived,
        )

    def get_project_detail(self, scope_name: str, project_uid: str) -> dict[str, Any]:
        scope = resolve_read_scope(scope_name)
        return self.portfolio.get_project_detail(scope, project_uid)

    def get_brief_detail(self, scope_name: str, brief_uid: str) -> dict[str, Any]:
        scope = resolve_read_scope(scope_name)
        return self.portfolio.get_brief_detail(scope, brief_uid)

    def export_portfolio(
        self, scope_name: str, *, fmt: str = "json", include_archived: bool = True
    ) -> dict[str, Any]:
        scope = resolve_read_scope(scope_name)
        return self.portfolio.export_historical_portfolio(
            scope, fmt=fmt, include_archived=include_archived
        )

    # ── System endpoints (all 8 v1 tabs) ─────────────────────────────────────

    def get_worklog(self, scope_name: str, *, limit: int = 50) -> dict[str, Any]:
        return self.system.get_worklog_view(resolve_read_scope(scope_name), limit=limit)

    def get_commits(
        self,
        scope_name: str,
        *,
        days: int = 90,
        project_uid: Optional[str] = None,
        fmt: str = "json",
    ) -> dict[str, Any]:
        return self.system.get_commits_series(
            resolve_read_scope(scope_name),
            days=days,
            project_uid=project_uid,
            fmt=fmt,
        )

    def export_worklog_csv(self, scope_name: str, *, days: int = 90) -> dict[str, Any]:
        return self.system.export_worklog_csv(resolve_read_scope(scope_name), days=days)

    def get_projects_census(self, scope_name: str, *, year: Optional[int] = None) -> dict[str, Any]:
        return self.system.get_projects_census_view(resolve_read_scope(scope_name), year=year)

    def get_deployments(self, scope_name: str) -> dict[str, Any]:
        return self.system.get_deployments_view(resolve_read_scope(scope_name))

    def get_machines_and_repos(self, scope_name: str) -> dict[str, Any]:
        return self.system.get_machines_and_repos_view(resolve_read_scope(scope_name))

    def get_sentinel(self, scope_name: str, *, export_csv: bool = False) -> dict[str, Any]:
        return self.system.get_sentinel_view(resolve_read_scope(scope_name), export_csv=export_csv)

    def get_budget_and_usage(
        self,
        scope_name: str,
        *,
        days: int = 30,
        lookback_hours: int = 24,
        export_kind: Optional[str] = None,
    ) -> dict[str, Any]:
        return self.system.get_budget_and_usage_view(
            resolve_read_scope(scope_name),
            days=days,
            lookback_hours=lookback_hours,
            export_kind=export_kind,
        )

    def get_mnemos(
        self, scope_name: str, *, query: Optional[str] = None, top: int = 6
    ) -> dict[str, Any]:
        return self.system.get_mnemos_view(
            resolve_read_scope(scope_name), query=query, top=top
        )

    def get_mcp_reconciliation(self, scope_name: str) -> dict[str, Any]:
        return self.mcp.reconcile(resolve_read_scope(scope_name))

    def get_system_overview(self, scope_name: str) -> dict[str, Any]:
        """Unified System tab overview across all 8 v1 System domains + MCP."""
        scope = resolve_read_scope(scope_name)
        portfolio = self.portfolio.get_portfolio(scope, view="all")
        worklog = self.system.get_worklog_view(scope)
        deployments = self.system.get_deployments_view(scope)
        machines = self.system.get_machines_and_repos_view(scope)
        sentinel = self.system.get_sentinel_view(scope)
        budget = self.system.get_budget_and_usage_view(scope)
        mnemos = self.system.get_mnemos_view(scope)
        mcp = self.mcp.reconcile(scope)

        return make_read_envelope(
            contract_version=SYSTEM_CONTRACT_VERSION,
            scope=scope,
            generated_at=self.as_of_utc,
            source_mode="disposable_fixture_read_only",
            body={
                "domain": "system_overview",
                "system_tabs": {
                    "projects_portfolio": {
                        "register_projects_total": portfolio["project_count"],
                        "active_projects_total": portfolio["active_project_count"],
                        "archived_projects_total": portfolio["archived_project_count"],
                        "unresolved_brief_actions": portfolio["attention_count"],
                        "coverage_completeness": portfolio["coverage"]["completeness"],
                    },
                    "worklog": worklog["stats"],
                    "machines_and_repos": machines["fleet_summary"],
                    "deployments": deployments["summary"],
                    "sentinel": {
                        "availability": sentinel["availability"],
                        "freshness": sentinel["freshness"],
                        "blocklist_count": sentinel["blocklist_count"],
                    },
                    "budget_and_usage": {
                        "monthly_platform_eur": budget["budget_summary"]["monthly_platform_eur"],
                        "api_window_eur": budget["budget_summary"]["api_window_eur"],
                        "total_eur": budget["budget_summary"]["total_eur"],
                        "suim_over_budget_count": sum(
                            1 for p in budget["suim_spend"]["projects"] if p["over_budget"]
                        ),
                    },
                    "mnemos": {
                        "availability": mnemos["availability"],
                        "freshness": mnemos["freshness"],
                        "total_documents": mnemos["total_documents"],
                    },
                    "mcp": mcp["reconciliation_summary"],
                },
                "pinned_evidence_refs": dict(PINNED_EVIDENCE_REFS),
            },
        )

    def build_redacted_read_receipt(self, scope_name: str) -> dict[str, Any]:
        """Emit a deterministic, redacted sample read receipt for qualification & handoff."""
        scope = resolve_read_scope(scope_name)
        overview = self.get_system_overview(scope_name)
        portfolio = self.get_portfolio(scope_name, view="needs_action")
        mcp = self.get_mcp_reconciliation(scope_name)

        receipt_core = {
            "receipt_type": "portfolio_read_qualification_receipt",
            "contract_versions": {
                "portfolio": portfolio["contract_version"],
                "system": overview["contract_version"],
                "mcp": mcp["contract_version"],
            },
            "read_only": True,
            "writes_performed": 0,
            "live_db_accessed": False,
            "live_probes_executed": 0,
            "credentials_present": False,
            "synthetic_only": True,
            "scope": scope.to_dict(),
            "generated_at": self.as_of_utc,
            "source_adapters": {
                "registry": self.registry_source.source_name,
                "git_evidence": self.git_source.source_name,
                "worker_telemetry": self.worker_source.source_name,
                "external_snapshots": self.external_source.source_name,
                "mcp_manifest_commit": mcp["sources"]["foxxe_mcp_manifest_commit"],
            },
            "totals_snapshot": {
                "register_projects_total": portfolio["project_count"],
                "active_projects_total": portfolio["active_project_count"],
                "archived_projects_total": portfolio["archived_project_count"],
                "attention_count": portfolio["attention_count"],
                "mcp_manifest_servers": mcp["reconciliation_summary"]["manifest_server_count"],
                "mcp_legacy_static_servers": mcp["reconciliation_summary"]["legacy_static_count"],
                "mcp_missing_from_legacy": mcp["reconciliation_summary"]["missing_from_legacy_count"],
                "mcp_distinct_deployments": mcp["reconciliation_summary"]["total_distinct_deployments"],
                "mcp_evidenced_aliases": mcp["reconciliation_summary"]["evidenced_client_aliases_count"],
            },
        }
        receipt_core["receipt_sha256"] = payload_sha256(receipt_core)
        return receipt_core
