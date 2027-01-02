"""
v2_portfolio_read/source_adapters.py — Strictly read-only source adapters for
the v1 SQLite project registry schema, Git ref/brief/report evidence bundles,
worker heartbeat observations, and cached external service snapshots.

INVARIANTS:
- Zero writes: SQLite adapter opens disposable fixture DBs with `mode=ro` and
  `PRAGMA query_only = ON`; any attempted mutation raises
  `PortfolioWriteForbiddenError`.
- Zero network calls, zero subprocesses, zero live production DB paths.
- Every adapter exposes explicit source provenance metadata.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from v2_portfolio_read.contracts import (
    PortfolioSecretHygieneError,
    PortfolioValidationError,
    PortfolioWriteForbiddenError,
    assert_no_secrets_or_paths,
)

# Tables allowed for read-only inspection in v1 fixture schema
ALLOWED_REGISTRY_TABLES: frozenset[str] = frozenset({
    "projects",
    "milestones",
    "sessions",
    "worklog",
    "budget",
    "api_registry",
    "api_project_map",
    "api_usage",
    "deployments_cache",
    "deploy_history",
    "machine_heartbeats",
    "agent_actions",
    "terminal_sessions",
    "milestone_review_log",
    "anthropic_usage",
    "agents",
    "decisions",
    "agent_events",
    "github_repos",
    "divergence_log",
    "project_spend",
    "briefs",
    "lifecycle_runs",
})


class ReadOnlyRegistrySource:
    """Protocol/base for read-only v1 registry table sources."""

    source_name: str = "registry_source"
    live_data_connected: bool = False

    def fetch_table(self, table_name: str) -> list[dict[str, Any]]:
        raise NotImplementedError

    def execute_write(self, *args: Any, **kwargs: Any) -> Any:
        raise PortfolioWriteForbiddenError(
            "Write operations are strictly forbidden in v2_portfolio_read adapters."
        )


class InMemoryRegistryAdapter(ReadOnlyRegistrySource):
    """Read-only adapter over a serializable synthetic fixture dictionary."""

    def __init__(self, registry_data: dict[str, list[dict[str, Any]]]) -> None:
        self.source_name = "synthetic_fixture_registry"
        self.live_data_connected = False
        self._data = copy.deepcopy(registry_data)

    def fetch_table(self, table_name: str) -> list[dict[str, Any]]:
        if table_name not in ALLOWED_REGISTRY_TABLES:
            raise PortfolioValidationError(f"Unsupported registry table: {table_name!r}")
        rows = copy.deepcopy(self._data.get(table_name, []))
        assert_no_secrets_or_paths(rows)
        return rows


class ReadOnlySQLiteRegistryAdapter(ReadOnlyRegistrySource):
    """Read-only adapter over a disposable SQLite fixture matching the 23-table v1 schema.

    Opens the database strictly with SQLite URI `mode=ro` and enforces
    `PRAGMA query_only = ON` on every connection. Rejects production paths
    such as `/data/rialu.db`.
    """

    def __init__(self, db_path: Path) -> None:
        resolved = Path(db_path).resolve()
        # Fail closed if someone passes a production or secret DB path
        assert_no_secrets_or_paths({"db_path": str(resolved)})
        if not resolved.exists():
            raise PortfolioValidationError(f"Disposable SQLite fixture not found: {resolved}")
        self._db_path = resolved
        self.source_name = "disposable_sqlite_v1_fixture"
        self.live_data_connected = False

    def _connect_ro(self) -> sqlite3.Connection:
        uri = f"file:{quote(str(self._db_path))}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        return conn

    def fetch_table(self, table_name: str) -> list[dict[str, Any]]:
        if table_name not in ALLOWED_REGISTRY_TABLES:
            raise PortfolioValidationError(f"Unsupported registry table: {table_name!r}")
        conn = self._connect_ro()
        try:
            rows = conn.execute(f"SELECT * FROM {table_name}").fetchall()
            out = [dict(r) for r in rows]
        finally:
            conn.close()
        assert_no_secrets_or_paths(out)
        return out

    def attempt_raw_sql_check(self, sql: str) -> None:
        """Diagnostic helper used in tests to prove SQLite rejects writes at the engine level."""
        conn = self._connect_ro()
        try:
            try:
                conn.execute(sql)
            except sqlite3.OperationalError as exc:
                raise PortfolioWriteForbiddenError(
                    f"Read-only SQLite rejected mutation: {exc}"
                ) from exc
        finally:
            conn.close()


class GitEvidenceSourceAdapter:
    """Read-only adapter for Git refs, briefs, reports, and scan coverage."""

    def __init__(self, git_evidence: dict[str, Any]) -> None:
        self.source_name = str(
            git_evidence.get("coverage", {}).get("source") or "git_evidence_fixture"
        )
        self._evidence = copy.deepcopy(git_evidence)

    def get_coverage(self) -> dict[str, Any]:
        cov = copy.deepcopy(self._evidence.get("coverage") or {})
        assert_no_secrets_or_paths(cov)
        return cov

    def list_brief_records(self) -> list[dict[str, Any]]:
        records = copy.deepcopy(self._evidence.get("briefs") or [])
        assert_no_secrets_or_paths(records)
        return records


class WorkerTelemetrySourceAdapter:
    """Read-only adapter for machine heartbeats and per-brief worker observations.

    Preserves v1 heartbeat normalization semantics (`routers/machines.py`):
    - `gpus` is always a list; `gpu_pct` = max across cards, NEVER mean.
    - Missing `cpu_temp_c` or `load_1m` remains None, NEVER 0.0.
    """

    def __init__(
        self,
        registry_source: ReadOnlyRegistrySource,
        brief_observations: list[dict[str, Any]],
    ) -> None:
        self.source_name = "worker_telemetry_fixture"
        self._registry = registry_source
        self._brief_observations = copy.deepcopy(brief_observations)

    def list_machine_heartbeats(self) -> list[dict[str, Any]]:
        raw_rows = self._registry.fetch_table("machine_heartbeats")
        # Latest heartbeat per machine_name
        latest_by_machine: dict[str, dict[str, Any]] = {}
        for row in raw_rows:
            name = str(row.get("machine_name") or "").strip().lower()
            if not name:
                continue
            prev = latest_by_machine.get(name)
            if prev is None or str(row.get("received_at") or "") > str(prev.get("received_at") or ""):
                latest_by_machine[name] = row

        normalized: list[dict[str, Any]] = []
        for name in sorted(latest_by_machine):
            r = latest_by_machine[name]
            gpus = self._parse_json_list(r.get("gpus_json"))
            processes = self._parse_json_list(r.get("processes_json"))
            repos = self._parse_json_list(r.get("repos_json"))
            loads = [
                g["load_pct"]
                for g in gpus
                if isinstance(g, dict) and g.get("load_pct") is not None
            ]
            # max across cards, never mean; legacy scalar fallback if gpus list empty
            gpu_pct = max(loads) if loads else r.get("gpu_pct")
            normalized.append({
                "machine_name": name,
                "cpu_pct": r.get("cpu_pct"),
                "ram_pct": r.get("ram_pct"),
                "gpu_pct": gpu_pct,
                "gpu_aggregation": "max_across_cards" if loads else "legacy_scalar_or_none",
                "load_1m": r.get("load_1m"),
                "cpu": {
                    "load_pct": r.get("cpu_pct"),
                    "temp_c": r.get("cpu_temp_c"),
                },
                "gpus": gpus,
                "processes": processes,
                "repos": repos,
                "received_at": r.get("received_at"),
            })
        assert_no_secrets_or_paths(normalized)
        return normalized

    def list_brief_observations(self) -> list[dict[str, Any]]:
        obs = copy.deepcopy(self._brief_observations)
        assert_no_secrets_or_paths(obs)
        return obs

    @staticmethod
    def _parse_json_list(raw: Any) -> list[Any]:
        if isinstance(raw, list):
            return raw
        if not raw or not isinstance(raw, str):
            return []
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return []
        return parsed if isinstance(parsed, list) else []


class ExternalSnapshotSourceAdapter:
    """Read-only adapter for cached external Sentinel & Mnemos snapshots.

    Never issues HTTP calls or loads API keys; surfaces explicit availability
    (`available`, `stale`, `unavailable`, `unconfigured`) instead of zeroing.
    """

    def __init__(self, snapshots: dict[str, Any]) -> None:
        self.source_name = "external_cached_snapshots_fixture"
        self._snapshots = copy.deepcopy(snapshots)

    def get_sentinel_snapshot(self) -> dict[str, Any]:
        snap = copy.deepcopy(
            self._snapshots.get("sentinel")
            or {
                "availability": "unconfigured",
                "observed_at": None,
                "source": "none",
                "stats": None,
                "blocklist": None,
                "events": None,
                "reason": "Sentinel snapshot source not configured.",
            }
        )
        assert_no_secrets_or_paths(snap)
        return snap

    def get_mnemos_snapshot(self) -> dict[str, Any]:
        snap = copy.deepcopy(
            self._snapshots.get("mnemos")
            or {
                "availability": "unconfigured",
                "observed_at": None,
                "source": "none",
                "stats": None,
                "documents": [],
                "reason": "Mnemos snapshot source not configured.",
            }
        )
        assert_no_secrets_or_paths(snap)
        return snap
