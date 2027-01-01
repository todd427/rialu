"""
v2_workspace/app.py — Unified standalone local-only Rialú workspace HTTP server
and testable controller composing RIALU-002 (`v2_ideas`) and RIALU-005
(`v2_observations`) on a strictly disposable v2-initialized SQLite database.

BOUNDARY CONTRACT:
- Loopback-only (`127.0.0.1`, `localhost`, `::1`); non-loopback bind refused.
- Strictly disposable SQLite DB via `validate_and_create_disposable_demo_db_path`
  (private 0o700 temp dir by default; fail-closed on existing DBs, symlinks,
  path traversal, real/default paths, sidecars, and env overrides).
- Reconstructs P04a, lineage, and Teas telemetry durably from SQLite `v2_events`
  on every request (no hidden memory-only divergence across restarts).
- ZERO mounts into `main.py`, `routers/*`, `static/*`, `mcp_server.py`, `ws_hub.py`.
- ZERO direct agent controls, ZERO raw capture, ZERO provisioning, ZERO
  privileged DEC-001 `approved`/`revoked` writes.

Launch:
    RIALU_TEST=1 TZ=UTC python3 -m v2_workspace.app --host 127.0.0.1 --port 8770
    # Or with an alternate loopback port (e.g., 8771, or 0 for OS-assigned ephemeral port):
    RIALU_TEST=1 TZ=UTC python3 -m v2_workspace.app --host 127.0.0.1 --port 8771
"""

from __future__ import annotations

import argparse
import errno
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import sqlite3
import sys
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

from v2_ideas.access import AccessContext, assistant_context, owner_context, viewer_context
from v2_ideas.decisions import (
    list_decision_proposals,
    list_deferred_items,
    propose_decision,
    reopen_after_decision,
)
from v2_ideas.demo_app import (
    ALLOWED_LOOPBACK_HOSTS,
    FORBIDDEN_ENV_OVERRIDES,
    _cleanup_created_db_files,
    validate_and_create_disposable_demo_db_path,
)
from v2_ideas.demo_fixtures import build_synthetic_recall_connectors
from v2_ideas.models import (
    DecisionProposalPolicyError,
    IdeasStateTransitionError,
    IdeasValidationError,
    NameOnlyMergeError,
    ScopeAccessDeniedError,
)
from v2_ideas.recall import suggest_related_records
from v2_ideas.search_export import (
    export_investigation_json,
    export_investigation_markdown,
    search_scoped_records,
)
from v2_ideas.service import (
    add_notebook_contribution,
    capture_idea,
    get_investigation_notebook,
    list_ideas,
    list_investigations,
)
from v2_observations.adapters import build_default_registry
from v2_observations.contracts import ControlExecutionHeldError, ObservationError
from v2_observations.lineage import ObservationLedger
from v2_observations.p04a import (
    P04aDetectorConfig,
    P04aDryRunDetector,
    ScopedReportPolicy,
)
from v2_observations.telemetry import (
    evaluate_machine_telemetry,
    load_reservations_from_db,
    load_telemetry_samples_from_db,
)
from v2_records.ids import utc_now
from v2_records.migrations import apply_v2_migrations
from v2_records.repository import IdempotencyConflictError, OptimisticLockError
from v2_workspace.fixtures import seed_unified_workspace_fixture

WORKSPACE_HTML_PATH = Path(__file__).with_name("workspace_ui.html")
WORKSPACE_FORBIDDEN_ENV_OVERRIDES = (*FORBIDDEN_ENV_OVERRIDES, "RIALU_WORKSPACE_DB")
WORKSPACE_PALETTES: tuple[str, ...] = ("system", "dark", "light", "paper", "contrast")
DEFAULT_AS_OF_UTC = "2026-12-30T12:15:00.000Z"

# Shared single source of truth for the five selectable palettes (verified by automated contrast tests)
PALETTE_TOKENS: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#ffffff",
        "bg_surface": "#f5f4f0",
        "bg_elevated": "#ecebe4",
        "text": "#141413",
        "text_muted": "#45443f",
        "border": "#706e66",
        "accent": "#0f4c8a",
        "accent_bg": "#e6f0fa",
        "accent_fg": "#093562",
        "focus": "#005fcc",
        "ok_fg": "#1b5214",
        "ok_bg": "#e4f3df",
        "warn_fg": "#6b3d00",
        "warn_bg": "#fdf1d6",
        "err_fg": "#8c1919",
        "err_bg": "#fce8e8",
        "restricted_fg": "#541d75",
        "restricted_bg": "#f1e6fa",
    },
    "dark": {
        "bg": "#10131a",
        "bg_surface": "#181d27",
        "bg_elevated": "#222938",
        "text": "#f0f4fa",
        "text_muted": "#bcc9da",
        "border": "#62748c",
        "accent": "#7cc4fa",
        "accent_bg": "#152b44",
        "accent_fg": "#b8e0ff",
        "focus": "#9ad4ff",
        "ok_fg": "#7de2b2",
        "ok_bg": "#0f2c1f",
        "warn_fg": "#ffd370",
        "warn_bg": "#332506",
        "err_fg": "#ff9e9e",
        "err_bg": "#381414",
        "restricted_fg": "#dcb8ff",
        "restricted_bg": "#2a183c",
    },
    "paper": {
        "bg": "#fbf8f1",
        "bg_surface": "#f2ece0",
        "bg_elevated": "#e7decb",
        "text": "#1c1915",
        "text_muted": "#4a4338",
        "border": "#786d5c",
        "accent": "#1d4e6e",
        "accent_bg": "#e1eef6",
        "accent_fg": "#103247",
        "focus": "#1d4e6e",
        "ok_fg": "#1e5128",
        "ok_bg": "#e2f0e3",
        "warn_fg": "#6b3f04",
        "warn_bg": "#f9ebd0",
        "err_fg": "#821d1d",
        "err_bg": "#f8e2e2",
        "restricted_fg": "#4d2268",
        "restricted_bg": "#eee3f5",
    },
    "contrast": {
        "bg": "#000000",
        "bg_surface": "#0a0a0a",
        "bg_elevated": "#161616",
        "text": "#ffffff",
        "text_muted": "#e6e6e6",
        "border": "#ffffff",
        "accent": "#ffff00",
        "accent_bg": "#1f1f00",
        "accent_fg": "#ffff00",
        "focus": "#00ffff",
        "ok_fg": "#7dff7d",
        "ok_bg": "#002900",
        "warn_fg": "#ffea54",
        "warn_bg": "#2b2300",
        "err_fg": "#ff8a8a",
        "err_bg": "#330000",
        "restricted_fg": "#f0b3ff",
        "restricted_bg": "#240033",
    },
}


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_disposable_workspace_db(
    db_path: Path,
    *,
    seed: bool = True,
    _already_created: bool = False,
) -> dict[str, Any]:
    """Initialize a strictly disposable v2 SQLite DB for the unified standalone workspace."""
    import db as db_mod

    for env_key in WORKSPACE_FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            raise ValueError(
                f"Refusing environment override {env_key!r}; unified workspace uses strictly disposable storage."
            )

    if not _already_created:
        validated_path, _ = validate_and_create_disposable_demo_db_path(
            db_path,
            prefix="rialu-workspace-",
            default_filename="rialu_workspace_demo.db",
        )
    else:
        validated_path = Path(db_path)

    prev = os.environ.get("RIALU_DB")
    os.environ["RIALU_DB"] = str(validated_path)
    try:
        db_mod.init_v1_db()
        apply_v2_migrations(str(validated_path), legacy_migrations=db_mod.MIGRATIONS)
    except Exception:
        if not _already_created:
            _cleanup_created_db_files(validated_path)
        raise
    finally:
        if prev is None:
            os.environ.pop("RIALU_DB", None)
        else:
            os.environ["RIALU_DB"] = prev

    seed_info: dict[str, Any] = {}
    if seed:
        conn = _connect(validated_path)
        try:
            with conn:
                seed_info = seed_unified_workspace_fixture(conn)
        except Exception:
            conn.close()
            if not _already_created:
                _cleanup_created_db_files(validated_path)
            raise
        else:
            conn.close()
    return seed_info


class WorkspaceBackend:
    """Testable controller composing RIALU-002 and RIALU-005 over durable disposable SQLite."""

    def __init__(
        self,
        db_path: Path,
        *,
        seed_info: Optional[dict[str, Any]] = None,
        as_of_utc: str = DEFAULT_AS_OF_UTC,
    ) -> None:
        self.db_path = Path(db_path)
        self.seed_info = seed_info or {}
        self.as_of_utc = str(self.seed_info.get("as_of_utc") or as_of_utc)
        self._registry = build_default_registry(include_example_fifth=True)
        self._p04a_config = P04aDetectorConfig(grace_period_seconds=300.0)
        self._html_bytes = WORKSPACE_HTML_PATH.read_bytes()

    @property
    def html_content(self) -> str:
        return self._html_bytes.decode("utf-8")

    def _discover_scope_entities(self, conn: sqlite3.Connection) -> dict[str, Any]:
        projects = {
            str(r["name"]): str(r["project_uid"])
            for r in conn.execute("SELECT project_uid, name FROM v2_projects").fetchall()
        }
        machines = {
            str(r["machine_name"]): str(r["machine_uid"])
            for r in conn.execute("SELECT machine_uid, machine_name FROM v2_machines").fetchall()
        }
        return {
            "all_project_uids": frozenset(projects.values()),
            "all_machine_uids": frozenset(machines.values()),
            "alpha_project_uids": frozenset(
                uid for name, uid in projects.items() if "Alpha" in name or "Indexing" in name
            ),
            "alpha_machine_uids": frozenset(
                uid for alias, uid in machines.items() if alias == "synth-host-alpha"
            ),
        }

    def resolve_scopes(
        self,
        conn: sqlite3.Connection,
        scope_name: str,
    ) -> tuple[AccessContext, ScopedReportPolicy]:
        """Resolve local synthetic scope into symmetric 002 AccessContext + 005 ScopedReportPolicy."""
        cleaned = (scope_name or "owner").strip().lower()
        ent = self._discover_scope_entities(conn)

        if cleaned == "owner":
            return (
                owner_context(actor_id="owner-sim"),
                ScopedReportPolicy(
                    actor_id="owner-sim",
                    allowed_project_uids=ent["all_project_uids"],
                    allowed_machine_uids=ent["all_machine_uids"],
                    can_view_unattributed=True,
                ),
            )
        if cleaned == "assistant":
            return (
                assistant_context(
                    actor_id="synth-assistant-alpha",
                    include_internal=True,
                    can_write=True,
                ),
                ScopedReportPolicy(
                    actor_id="synth-assistant-alpha",
                    allowed_project_uids=ent["alpha_project_uids"],
                    allowed_machine_uids=ent["alpha_machine_uids"],
                    can_view_unattributed=False,
                ),
            )
        if cleaned == "viewer":
            return (
                viewer_context(
                    actor_id="synth-viewer",
                    allowed_classifications=frozenset({"public_safe"}),
                ),
                ScopedReportPolicy(
                    actor_id="synth-viewer",
                    allowed_project_uids=ent["alpha_project_uids"],
                    allowed_machine_uids=ent["alpha_machine_uids"],
                    can_view_unattributed=False,
                ),
            )
        raise IdeasValidationError(
            f"Unknown synthetic workspace scope {scope_name!r}; expected owner, assistant, or viewer."
        )

    def _collect_pending_proposals(
        self,
        conn: sqlite3.Connection,
        ctx: AccessContext,
    ) -> list[dict[str, Any]]:
        proposals: list[dict[str, Any]] = []
        seen: set[str] = set()
        for inv in list_investigations(conn, ctx):
            for prop in list_decision_proposals(conn, ctx, investigation_uid=inv["investigation_uid"]):
                if prop["revision_uid"] not in seen:
                    seen.add(prop["revision_uid"])
                    prop_copy = dict(prop)
                    prop_copy["subject_title"] = inv.get("working_title") or inv["question"]
                    proposals.append(prop_copy)
        for idea in list_ideas(conn, ctx):
            for prop in list_decision_proposals(conn, ctx, idea_uid=idea["idea_uid"]):
                if prop["revision_uid"] not in seen:
                    seen.add(prop["revision_uid"])
                    prop_copy = dict(prop)
                    prop_copy["subject_title"] = idea["title"]
                    proposals.append(prop_copy)
        proposals.sort(key=lambda p: (p["recorded_at_utc"], p["revision_uid"]), reverse=True)
        return proposals

    def _reconstruct_operations_and_p04a(
        self,
        conn: sqlite3.Connection,
        policy: ScopedReportPolicy,
    ) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
        """Reconstruct 005 state durably from SQLite `v2_events` & filter strictly by ScopedReportPolicy."""
        ledger = ObservationLedger.from_db(conn, self._registry, stale_after_seconds=120.0)
        obs_raw = ledger.snapshot_view(now_utc=self.as_of_utc)

        # Scope-filter machines & sessions by policy (never leak unauthorized machines/projects!)
        scoped_machines = [
            m for m in obs_raw["machines"]
            if m["machine_uid"] in policy.allowed_machine_uids
        ]
        scoped_sessions = []
        for s in obs_raw["sessions"]:
            m_uid = s["process_identity"]["machine_uid"]
            p_uid = s["attribution"]["project_uid"]
            if m_uid not in policy.allowed_machine_uids:
                continue
            if p_uid is None:
                if not policy.can_view_unattributed:
                    continue
            elif p_uid not in policy.allowed_project_uids:
                continue
            scoped_sessions.append(s)

        by_activity: dict[str, int] = {k: 0 for k in ("exited", "idle", "progressing", "stale", "unknown", "waiting")}
        for s in scoped_sessions:
            st = s["activity_state"]
            by_activity[st] = by_activity.get(st, 0) + 1

        distinct_runs = {
            s["attribution"]["run_uid"]
            for s in scoped_sessions
            if s["attribution"]["run_uid"] is not None
        }
        active_runs = {
            s["attribution"]["run_uid"]
            for s in scoped_sessions
            if s["attribution"]["run_uid"] is not None and s["observed_liveness"] not in {"exited", "lost"}
        }

        obs_scoped = {
            "observed_as_of_utc": obs_raw["observed_as_of_utc"],
            "reconstructed_from_db": True,
            "machines": scoped_machines,
            "sessions": scoped_sessions,
            "counts": {
                "machines_total": len(scoped_machines),
                "sessions_total": len(scoped_sessions),
                "sessions_active": sum(1 for s in scoped_sessions if s["observed_liveness"] not in {"exited", "lost"}),
                "sessions_exited": sum(1 for s in scoped_sessions if s["observed_liveness"] == "exited"),
                "distinct_runs_total": len(distinct_runs),
                "distinct_runs_active": len(active_runs),
                "by_activity_state": by_activity,
            },
        }

        scoped_handovers = [
            cp for cp in ledger.list_handovers()
            if cp["project_uid"] in policy.allowed_project_uids
        ]

        # Held job proposals from v2_job_proposals (strictly scoped by project_uid)
        jp_rows = conn.execute(
            """
            SELECT proposal_uid, project_uid, title, state, authority_conferred, proposed_by, created_at_utc
            FROM v2_job_proposals
            ORDER BY created_at_utc DESC, proposal_uid ASC
            """
        ).fetchall()
        held_job_proposals = [
            dict(r)
            for r in jp_rows
            if str(r["project_uid"]) in policy.allowed_project_uids
        ]

        # Durably reconstruct P04a from SQLite v2_events
        p04a_det = P04aDryRunDetector.from_db(conn, config=self._p04a_config)
        p04a_report = p04a_det.query_scoped_report(policy, now_utc=self.as_of_utc, include_resolved=True)
        p04a_report["reconstructed_from_db"] = True

        return obs_scoped, p04a_report, scoped_handovers, held_job_proposals

    def _reconstruct_machines_telemetry(
        self,
        conn: sqlite3.Connection,
        policy: ScopedReportPolicy,
        p04a_findings: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT machine_uid, machine_name, host_boot_id FROM v2_machines ORDER BY machine_name ASC"
        ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            m_uid = str(r["machine_uid"])
            if m_uid not in policy.allowed_machine_uids:
                continue
            samples = load_telemetry_samples_from_db(conn, m_uid, limit=10)
            reservations = [
                res for res in load_reservations_from_db(conn, m_uid)
                if res.get("project_uid") in policy.allowed_project_uids
            ]
            if not samples:
                out.append({
                    "machine_uid": m_uid,
                    "machine_alias": str(r["machine_name"]),
                    "host_boot_id": str(r["host_boot_id"] or "boot-unknown"),
                    "freshness_status": "unknown",
                    "coverage_status": "unknown",
                    "observed_at_utc": None,
                    "age_seconds": None,
                    "cpu": {"thermal_state": "unknown", "throttle_delta": None, "observed_free_cores_total": None},
                    "memory_and_scratch": {"ram_free_gb": None, "scratch_free_gb": None},
                    "gpus": [],
                    "reservations": {
                        "count": len(reservations),
                        "items": reservations,
                        "auto_released_count": 0,
                        "p04a_inferred_release_allowed": False,
                    },
                    "placement_decision_made": False,
                    "uncertainty_notes": ["No persisted telemetry samples found in store; availability is unknown."],
                })
                continue
            evaluated = evaluate_machine_telemetry(
                samples,
                now_utc=self.as_of_utc,
                reservations=reservations,
                p04a_findings=p04a_findings,
            )
            evaluated["reconstructed_from_db"] = True
            out.append(evaluated)
        return out

    # ── Read Handlers ────────────────────────────────────────────────────────

    def handle_get_overview(self, scope_name: str) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, policy = self.resolve_scopes(conn, scope_name)
            ideas = list_ideas(conn, ctx)
            investigations = list_investigations(conn, ctx)
            deferred = list_deferred_items(conn, ctx)
            proposals = self._collect_pending_proposals(conn, ctx)
            obs_scoped, p04a_report, handovers, held_jobs = self._reconstruct_operations_and_p04a(conn, policy)

            return {
                "workspace_version": "w7-integration-001",
                "synthetic_only": True,
                "proposal_only": True,
                "read_only_observations": True,
                "router_mounted": False,
                "not_rialu_006": True,
                "as_of_utc": self.as_of_utc,
                "scope": {
                    "selected": scope_name,
                    "actor_id": ctx.actor_id,
                    "actor_role": ctx.actor_role,
                    "allowed_classifications": sorted(ctx.allowed_classifications),
                    "can_write": ctx.can_write,
                    "synthetic_identity": True,
                },
                "summary_counts": {
                    "ideas": len(ideas),
                    "investigations": len(investigations),
                    "deferred_items": len(deferred),
                    "pending_decision_proposals": len(proposals),
                    "held_job_proposals": len(held_jobs),
                    "observed_machines": obs_scoped["counts"]["machines_total"],
                    "observed_sessions_active": obs_scoped["counts"]["sessions_active"],
                    "observed_sessions_total": obs_scoped["counts"]["sessions_total"],
                    "p04a_open_findings": p04a_report["counts"]["open"],
                    "p04a_excepted_findings": p04a_report["counts"]["excepted"],
                    "p04a_unconfirmed_findings": p04a_report["counts"]["unconfirmed"],
                    "handover_checkpoints": len(handovers),
                },
                "pending_proposals": proposals,
                "observed_work": obs_scoped["sessions"],
                "p04a_findings": p04a_report["findings"],
                "p04a_counts": p04a_report["counts"],
                "held_job_proposals": held_jobs,
                "orthogonal_separation_notice": (
                    "Observed liveness (host/process/session heartbeat freshness), scientific verdict "
                    "(independent research evaluation), and decision proposals (DEC-001 state='proposal' "
                    "pending private owner approval) are tracked as strictly independent axes."
                ),
            }
        finally:
            conn.close()

    def handle_get_ideas(
        self,
        scope_name: str,
        *,
        query: str = "",
        tag: Optional[str] = None,
    ) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            ideas = list_ideas(conn, ctx, tag=tag or None)
            deferred = list_deferred_items(conn, ctx, tag=tag or None)
            search_result = (
                search_scoped_records(conn, ctx, query=query, tag=tag or None)
                if (query or tag)
                else None
            )
            return {
                "scope": scope_name,
                "synthetic_identity": True,
                "ideas": ideas,
                "deferred_items": deferred,
                "search_result": search_result,
            }
        finally:
            conn.close()

    def handle_get_research(
        self,
        scope_name: str,
        *,
        investigation_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            investigations = list_investigations(conn, ctx)
            selected_uid = investigation_uid or (
                investigations[0]["investigation_uid"] if investigations else None
            )
            notebook = None
            proposals: list[dict[str, Any]] = []
            recall = None
            existing_project_uid = ""
            if ctx.can_access_record(
                tenant_scope="owner-internal",
                access_classification="internal",
                idea_uid=None,
                investigation_uid=None,
            ):
                prow = conn.execute(
                    "SELECT project_uid FROM v2_projects ORDER BY created_at_utc ASC LIMIT 1"
                ).fetchone()
                if prow is not None:
                    existing_project_uid = str(prow["project_uid"])

            if selected_uid:
                notebook = get_investigation_notebook(conn, ctx, selected_uid)
                proposals = list_decision_proposals(conn, ctx, investigation_uid=selected_uid)
                connectors = build_synthetic_recall_connectors(conn)
                recall = suggest_related_records(
                    conn,
                    ctx,
                    investigation_uid=selected_uid,
                    connectors=connectors,
                )

            return {
                "scope": scope_name,
                "synthetic_identity": True,
                "proposal_only": True,
                "existing_project_uid": existing_project_uid,
                "investigations": investigations,
                "selected_investigation_uid": selected_uid,
                "notebook": notebook,
                "proposals": proposals,
                "recall": recall,
            }
        finally:
            conn.close()

    def handle_get_export(
        self,
        scope_name: str,
        investigation_uid: str,
        *,
        fmt: str = "markdown",
    ) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            if fmt == "json":
                return {"format": "json", "bundle": export_investigation_json(conn, ctx, investigation_uid)}
            return {"format": "markdown", "markdown": export_investigation_markdown(conn, ctx, investigation_uid)}
        finally:
            conn.close()

    def handle_get_operations(self, scope_name: str) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            _, policy = self.resolve_scopes(conn, scope_name)
            obs_scoped, p04a_report, handovers, held_jobs = self._reconstruct_operations_and_p04a(conn, policy)
            adapters = {aid: prof.to_dict() for aid, prof in self._registry.inspect_all().items()}
            return {
                "scope": scope_name,
                "as_of_utc": self.as_of_utc,
                "read_only": True,
                "reconstructed_from_db": True,
                "observations": obs_scoped,
                "adapters": adapters,
                "handovers": handovers,
                "held_job_proposals": held_jobs,
                "p04a": p04a_report,
            }
        finally:
            conn.close()

    def handle_get_machines(self, scope_name: str) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            _, policy = self.resolve_scopes(conn, scope_name)
            _, p04a_report, _, _ = self._reconstruct_operations_and_p04a(conn, policy)
            machines = self._reconstruct_machines_telemetry(conn, policy, p04a_report["findings"])
            return {
                "scope": scope_name,
                "as_of_utc": self.as_of_utc,
                "read_only": True,
                "reconstructed_from_db": True,
                "placement_decision_made": False,
                "machines": machines,
                "p04a_coverage": p04a_report["coverage"],
            }
        finally:
            conn.close()

    # ── Non-Privileged Scoped Write Handlers ─────────────────────────────────

    def handle_post_idea(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            idea = capture_idea(
                conn,
                ctx,
                idea_sentence=body.get("idea_sentence", ""),
                title=body.get("title"),
                tags=body.get("tags"),
                priority=body.get("priority", "normal"),
                links=body.get("links"),
                access_classification=body.get("access_classification", "internal"),
                idempotency_key=body.get("idempotency_key"),
            )
            conn.commit()
            return {"idea": idea}
        finally:
            conn.close()

    def handle_post_contribution(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            contrib = add_notebook_contribution(
                conn,
                ctx,
                investigation_uid=body.get("investigation_uid"),
                idea_uid=body.get("idea_uid"),
                domain=body.get("domain", "feasibility"),
                epistemic_kind=body.get("epistemic_kind", "observation"),
                claim_summary=body.get("claim_summary", ""),
                body=body.get("body"),
                owner_prose=body.get("owner_prose"),
                citations=body.get("citations"),
                contradicts_uid=body.get("contradicts_uid"),
                supersedes_uid=body.get("supersedes_uid"),
                revision_reason=body.get("revision_reason"),
                access_classification=body.get("access_classification", "internal"),
                idempotency_key=body.get("idempotency_key"),
            )
            conn.commit()
            return {"contribution": contrib}
        finally:
            conn.close()

    def handle_post_decision(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            prop = propose_decision(
                conn,
                ctx,
                investigation_uid=body.get("investigation_uid"),
                idea_uid=body.get("idea_uid"),
                choice=body.get("choice", ""),
                rationale=body.get("rationale", ""),
                reviewed_evidence_uids=body.get("reviewed_evidence_uids") or [],
                existing_project_uid=body.get("existing_project_uid"),
                intended_project_title=body.get("intended_project_title"),
                next_investigation_focus=body.get("next_investigation_focus"),
                revisit_at_utc=body.get("revisit_at_utc"),
                defer_tags=body.get("defer_tags"),
                requested_state=body.get("requested_state", "proposal"),
                idempotency_key=body.get("idempotency_key") or f"ws-{secrets.token_hex(6)}",
            )
            conn.commit()
            return {"proposal": prop}
        finally:
            conn.close()

    def handle_post_reopen(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            stype = body.get("subject_type")
            suid = body.get("subject_uid")
            res = reopen_after_decision(
                conn,
                ctx,
                reason=body.get("reason", "Reopened in unified workspace."),
                investigation_uid=suid if stype == "investigation" else None,
                idea_uid=suid if stype == "idea" else None,
            )
            conn.commit()
            return res
        finally:
            conn.close()

    def handle_post_p04a_acknowledge(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            if not ctx.is_owner:
                raise ScopeAccessDeniedError(
                    f"Owner scope required to acknowledge P04a finding; actor {ctx.actor_id!r} has role {ctx.actor_role!r}."
                )
            det = P04aDryRunDetector.from_db(conn, config=self._p04a_config)
            updated = det.acknowledge_finding(
                finding_uid=str(body.get("finding_uid") or ""),
                actor_id=ctx.actor_id,
                reason=str(body.get("reason") or ""),
                expires_at_utc=str(body.get("expires_at_utc") or "2026-12-31T00:00:00.000Z"),
                at_utc=str(body.get("at_utc") or utc_now()),
                conn=conn,
            )
            conn.commit()
            return {"finding": updated}
        finally:
            conn.close()

    def handle_post_p04a_exception(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        conn = _connect(self.db_path)
        try:
            ctx, _ = self.resolve_scopes(conn, scope_name)
            if not ctx.is_owner:
                raise ScopeAccessDeniedError(
                    f"Owner scope required to record P04a exception; actor {ctx.actor_id!r} has role {ctx.actor_role!r}."
                )
            det = P04aDryRunDetector.from_db(conn, config=self._p04a_config)
            updated = det.record_exception(
                finding_uid=str(body.get("finding_uid") or ""),
                actor_id=ctx.actor_id,
                reason=str(body.get("reason") or ""),
                expires_at_utc=str(body.get("expires_at_utc") or "2026-12-31T00:00:00.000Z"),
                at_utc=str(body.get("at_utc") or utc_now()),
                conn=conn,
            )
            conn.commit()
            return {"finding": updated}
        finally:
            conn.close()


class WorkspacePortInUseError(OSError):
    """Raised when the requested loopback host:port is already occupied (EADDRINUSE)."""

    def __init__(self, host: str, port: int, cause: Optional[OSError] = None) -> None:
        self.host = host
        self.port = port
        alt_port = 8771 if port == 8770 else (port + 1 if 1 <= port < 65535 else 8771)
        self.user_message = (
            f"Requested loopback port {port} on {host} is already in use (EADDRINUSE). "
            f"No existing process was modified and the port was not silently changed. "
            f"Stop the existing listener or retry with an available loopback port, e.g.: "
            f"python3 -m v2_workspace.app --host {host} --port {alt_port} "
            f"(or --port 0 for an OS-assigned loopback port)."
        )
        err_no = cause.errno if (cause is not None and cause.errno is not None) else errno.EADDRINUSE
        super().__init__(err_no, self.user_message)


def _error_status(exc: Exception) -> int:
    if isinstance(exc, (ScopeAccessDeniedError, DecisionProposalPolicyError, ControlExecutionHeldError)):
        return int(HTTPStatus.FORBIDDEN)
    if isinstance(exc, LookupError):
        return int(HTTPStatus.NOT_FOUND)
    if isinstance(exc, (OptimisticLockError, IdempotencyConflictError, NameOnlyMergeError)):
        return int(HTTPStatus.CONFLICT)
    if isinstance(exc, (IdeasValidationError, IdeasStateTransitionError, ObservationError, ValueError)):
        return int(HTTPStatus.BAD_REQUEST)
    return int(HTTPStatus.INTERNAL_SERVER_ERROR)


def create_workspace_server(
    db_path: Optional[Path] = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8770,
    seed: bool = True,
) -> tuple[ThreadingHTTPServer, WorkspaceBackend]:
    """Create a loopback-only unified standalone workspace server on a strictly disposable DB."""
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(f"Unified workspace refuses non-loopback host {host!r}; use 127.0.0.1.")

    if isinstance(port, bool) or not isinstance(port, int) or port < 0 or port > 65535:
        raise ValueError(
            f"Invalid loopback TCP port {port!r}; expected an integer between 0 and 65535."
        )

    for env_key in WORKSPACE_FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            raise ValueError(
                f"Refusing environment override {env_key!r}; unified workspace uses strictly disposable storage."
            )

    resolved_path, owned_tmp_dir = validate_and_create_disposable_demo_db_path(
        db_path,
        prefix="rialu-workspace-",
        default_filename="rialu_workspace_demo.db",
    )

    def _cleanup_disposable() -> None:
        if owned_tmp_dir is not None:
            owned_tmp_dir.cleanup()
        else:
            _cleanup_created_db_files(resolved_path)

    try:
        seed_info = init_disposable_workspace_db(resolved_path, seed=seed, _already_created=True)
        backend = WorkspaceBackend(resolved_path, seed_info=seed_info)

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)

            def _read_json_body(self) -> dict[str, Any]:
                length = int(self.headers.get("Content-Length") or "0")
                if length > 256_000:
                    raise IdeasValidationError("Request payload exceeds 256 KiB limit.")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                except Exception as exc:
                    raise IdeasValidationError("Malformed JSON request body.") from exc
                if not isinstance(parsed, dict):
                    raise IdeasValidationError("JSON body must be an object.")
                return parsed

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                scope = (qs.get("scope") or ["owner"])[0]
                try:
                    if path in {"/", "/index.html"}:
                        html_bytes = backend._html_bytes
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.send_header("Content-Length", str(len(html_bytes)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(html_bytes)
                        return
                    if path == "/api/workspace/overview":
                        self._send_json(HTTPStatus.OK, backend.handle_get_overview(scope))
                        return
                    if path == "/api/workspace/ideas":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_ideas(
                                scope,
                                query=(qs.get("q") or [""])[0],
                                tag=(qs.get("tag") or [""])[0] or None,
                            ),
                        )
                        return
                    if path == "/api/workspace/research":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_research(
                                scope,
                                investigation_uid=(qs.get("investigation_uid") or [""])[0] or None,
                            ),
                        )
                        return
                    if path.startswith("/api/workspace/export/"):
                        inv_uid = path.removeprefix("/api/workspace/export/")
                        fmt = (qs.get("format") or ["markdown"])[0]
                        self._send_json(HTTPStatus.OK, backend.handle_get_export(scope, inv_uid, fmt=fmt))
                        return
                    if path == "/api/workspace/operations":
                        self._send_json(HTTPStatus.OK, backend.handle_get_operations(scope))
                        return
                    if path == "/api/workspace/machines":
                        self._send_json(HTTPStatus.OK, backend.handle_get_machines(scope))
                        return
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown workspace path: {path}"})
                except Exception as exc:
                    self._send_json(_error_status(exc), {"error": str(exc)})

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                scope = (qs.get("scope") or ["owner"])[0]
                try:
                    body = self._read_json_body()
                    if path == "/api/workspace/ideas":
                        self._send_json(HTTPStatus.CREATED, backend.handle_post_idea(scope, body))
                        return
                    if path == "/api/workspace/contributions":
                        self._send_json(HTTPStatus.CREATED, backend.handle_post_contribution(scope, body))
                        return
                    if path == "/api/workspace/decisions":
                        self._send_json(HTTPStatus.CREATED, backend.handle_post_decision(scope, body))
                        return
                    if path == "/api/workspace/reopen":
                        self._send_json(HTTPStatus.OK, backend.handle_post_reopen(scope, body))
                        return
                    if path == "/api/workspace/p04a/acknowledge":
                        self._send_json(HTTPStatus.OK, backend.handle_post_p04a_acknowledge(scope, body))
                        return
                    if path == "/api/workspace/p04a/exception":
                        self._send_json(HTTPStatus.OK, backend.handle_post_p04a_exception(scope, body))
                        return
                    if path.startswith("/api/workspace/control"):
                        raise ControlExecutionHeldError(
                            "Direct agent/machine control execution is strictly prohibited in Wave 8 workspace."
                        )
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown workspace path: {path}"})
                except Exception as exc:
                    self._send_json(_error_status(exc), {"error": str(exc)})

        class _DisposableWorkspaceHTTPServer(ThreadingHTTPServer):
            def server_close(self) -> None:
                try:
                    super().server_close()
                finally:
                    if owned_tmp_dir is not None:
                        owned_tmp_dir.cleanup()

        server = _DisposableWorkspaceHTTPServer((host, port), _Handler)
    except OSError as exc:
        _cleanup_disposable()
        if exc.errno == errno.EADDRINUSE:
            raise WorkspacePortInUseError(host, port, exc) from None
        raise
    except Exception:
        _cleanup_disposable()
        raise

    return server, backend


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run unified standalone Rialú workspace candidate (127.0.0.1, disposable SQLite)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=8770,
        help="Loopback TCP port (default: 8770; use e.g. 8771 if occupied, or 0 for an OS-assigned port)",
    )
    parser.add_argument("--db-path", default=None, help="Optional explicit new disposable SQLite DB path in temp dir")
    parser.add_argument("--no-seed", action="store_true", help="Start empty without synthetic fixture")
    args = parser.parse_args(argv)

    for env_key in ("RIALU_DB", *WORKSPACE_FORBIDDEN_ENV_OVERRIDES):
        if os.environ.get(env_key):
            print(
                f"ERROR: Refusing to launch unified workspace while {env_key} is set in environment; "
                "unset it so the workspace strictly uses its own disposable database.",
                file=sys.stderr,
            )
            raise SystemExit(2)

    explicit_path = Path(args.db_path) if args.db_path else None
    try:
        server, backend = create_workspace_server(
            explicit_path,
            host=args.host,
            port=args.port,
            seed=not args.no_seed,
        )
    except WorkspacePortInUseError as exc:
        print(f"ERROR: {exc.user_message}", file=sys.stderr)
        raise SystemExit(1) from None
    except (ValueError, FileExistsError, PermissionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    except OSError as exc:
        detail = exc.strerror or str(exc)
        print(
            f"ERROR: Unable to bind loopback workspace server on {args.host}:{args.port}: {detail}",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    actual_host, actual_port = server.server_address[:2]
    print(
        f"Rialú v2 unified standalone workspace running at http://{actual_host}:{actual_port}/",
        flush=True,
    )
    print(f"Disposable SQLite DB: {backend.db_path}", flush=True)
    print(
        "Boundary: synthetic data only · proposal-only DEC-001 · read-only observation · "
        "zero live integrations or router mounts · Ctrl+C to stop.",
        flush=True,
    )

    prev_sigterm: Any = None
    sigterm_installed = False
    try:
        def _handle_sigterm(signum: int, frame: Any) -> None:
            raise KeyboardInterrupt

        prev_sigterm = signal.signal(signal.SIGTERM, _handle_sigterm)
        sigterm_installed = True
    except (ValueError, AttributeError):
        sigterm_installed = False

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if sigterm_installed:
            signal.signal(signal.SIGTERM, prev_sigterm)
        server.server_close()


if __name__ == "__main__":
    main()
