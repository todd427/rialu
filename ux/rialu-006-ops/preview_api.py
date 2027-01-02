"""Disposable preview engine implementing the Wave 11 ops-preview/0.1 contract.

Non-authoritative preview seam only:
- Temporary isolated JSON state storage (never touches production DB or repo)
- Server-enforced scope restrictions (never trusts browser-side filtering)
- Idempotency (same request_uid + payload -> same receipt; different payload -> conflict)
- Optimistic concurrency (stale expected_revision -> conflict)
- Immutable scientific verdicts (failed/blocked briefs cannot be accepted/relabelled)
- Immutable decision event log (reopen/undo appends a new event)
- Zero live dispatch, zero authority conferred (authority_conferred = 0, dispatch_performed = false)
"""

from __future__ import annotations

import copy
import csv
import datetime as dt
import hashlib
import io
import ipaddress
import json
import threading
from pathlib import Path
from typing import Any

from fixtures_data import (
    API_VERSION,
    CODERS,
    GENERATED_AT,
    PROGRAMMES,
    SCOPE_ALIASES,
    SCOPES,
    build_discovered_unknown_work,
    build_initial_ideas,
    build_initial_incoming_handoffs,
    build_initial_p04a_alerts,
    build_initial_projects,
    build_initial_research,
    build_initial_sessions,
    build_initial_workers,
)
from system_fixtures import (
    SYSTEM_PROVENANCE,
    build_commit_series_365d,
    build_initial_budget,
    build_initial_deployments,
    build_initial_machines_telemetry,
    build_initial_mcp_inventory,
    build_initial_mnemos,
    build_initial_sentinel,
    build_initial_system_projects_meta,
    build_initial_worklog,
)

ALLOWED_DISPOSITIONS = {
    "accept_bounded",
    "request_revision",
    "follow_on",
    "defer",
    "decline",
    "retain_block",
    "reopen",
}
ALLOWED_SESSION_OPS = {"resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"}
ALLOWED_AUTH_METHODS = {"provider_account", "vault_reference"}
ALLOWED_PROFILES = {"read_only_review", "standard_coding"}


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _base_post_response(
    request_uid: str,
    status: str,
    reason: str,
    revision: int,
    receipt_uid: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "contract_version": API_VERSION,
        "version": API_VERSION,
        "non_authoritative": True,
        "request_uid": request_uid,
        "status": status,
        "reason": reason,
        "revision": revision,
        "receipt_uid": receipt_uid,
        "authority_conferred": 0,
        "dispatch_performed": False,
        "simulated": True,
    }
    if extra:
        body.update(extra)
    return body


class PreviewStore:
    """Thread-safe disposable state engine persisted to an isolated temporary JSON file."""

    def __init__(self, state_file: Path) -> None:
        self._state_file = state_file
        self._lock = threading.RLock()
        self._state: dict[str, Any] = {}
        self._load_or_init()

    def _fresh_state(self) -> dict[str, Any]:
        return {
            "version": API_VERSION,
            "generated_at": GENERATED_AT,
            "active_scope": "owner_preview",
            "seq": 100,
            "projects": build_initial_projects(),
            "workers": build_initial_workers(),
            "sessions": build_initial_sessions(),
            "discovered_work": build_discovered_unknown_work(),
            "decisions": [],
            "work_intents": [],
            "auth_intents": [],
            "p04a_alerts": build_initial_p04a_alerts(),
            "ideas": build_initial_ideas(),
            "research": build_initial_research(),
            "incoming": build_initial_incoming_handoffs(),
            "idempotency": {},
            "system": {
                "worklog": build_initial_worklog(),
                "commit_series_365d": build_commit_series_365d(),
                "projects_meta": build_initial_system_projects_meta(),
                "machines": build_initial_machines_telemetry(),
                "deployments": build_initial_deployments(),
                "sentinel": build_initial_sentinel(),
                "budget": build_initial_budget(),
                "mnemos": build_initial_mnemos(),
                "mcp": build_initial_mcp_inventory(),
                "held_action_log": [],
            },
        }

    def _load_or_init(self) -> None:
        with self._lock:
            if self._state_file.exists():
                self._state = json.loads(self._state_file.read_text(encoding="utf-8"))
                if "system" not in self._state:
                    self._state["system"] = self._fresh_state()["system"]
                    self._persist()
            else:
                self._state = self._fresh_state()
                self._persist()

    def _persist(self) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._state_file)

    def _next_id(self, prefix: str) -> str:
        self._state["seq"] += 1
        return f"{prefix}-{self._state['seq']:04d}"

    @property
    def active_scope(self) -> str:
        return self._state["active_scope"]

    def _resolve_scope(self, scope_override: str | None = None) -> str:
        if scope_override:
            mapped = SCOPE_ALIASES.get(scope_override.strip().lower())
            if mapped:
                return mapped
            return "restricted_contributor"
        return self.active_scope

    def _scope_allows(self, record_scope: str, scope_id: str | None = None) -> bool:
        if record_scope == "public_fixture":
            return True
        eff = self._resolve_scope(scope_id)
        return SCOPES[eff]["can_view_restricted"]

    def _envelope(self, payload: dict[str, Any], scope_id: str | None = None) -> dict[str, Any]:
        eff = self._resolve_scope(scope_id)
        return {
            "contract_version": API_VERSION,
            "version": API_VERSION,
            "non_authoritative": True,
            "scope": eff,
            "ops_scope": SCOPES[eff]["ops_scope"],
            "scope_meta": SCOPES[eff],
            "generated_at": GENERATED_AT,
            "simulated": True,
            "authority_conferred": 0,
            "dispatch_performed": False,
            **payload,
        }

    def get_health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "contract_version": API_VERSION,
            "non_authoritative": True,
            "authority_conferred": 0,
            "dispatch_performed": False,
            "mode": "isolated_browser_test_stub_bridge",
        }

    def _check_idempotency(
        self, endpoint: str, request_uid: str, payload: dict[str, Any]
    ) -> tuple[int, dict[str, Any]] | None:
        key = f"{endpoint}:{request_uid}"
        p_hash = _payload_hash(payload)
        existing = self._state["idempotency"].get(key)
        if existing is None:
            return None
        if existing["payload_hash"] == p_hash:
            return existing["http_status"], copy.deepcopy(existing["response"])
        return (
            409,
            _base_post_response(
                request_uid=request_uid,
                status="conflict",
                reason="Idempotency conflict: request_uid was already used with a different payload.",
                revision=existing["response"].get("revision", 0),
                receipt_uid=None,
            ),
        )

    def _record_idempotency(
        self, endpoint: str, request_uid: str, payload: dict[str, Any], http_status: int, response: dict[str, Any]
    ) -> None:
        key = f"{endpoint}:{request_uid}"
        self._state["idempotency"][key] = {
            "payload_hash": _payload_hash(payload),
            "http_status": http_status,
            "response": copy.deepcopy(response),
        }

    def _find_brief(self, brief_uid: str) -> tuple[dict[str, Any], dict[str, Any]] | tuple[None, None]:
        for p in self._state["projects"]:
            for b in p["briefs"]:
                if b["brief_uid"] == brief_uid:
                    return p, b
        return None, None

    def _find_project(self, project_uid: str) -> dict[str, Any] | None:
        for p in self._state["projects"]:
            if p["project_uid"] == project_uid:
                return p
        return None

    def _find_worker(self, worker_uid: str) -> dict[str, Any] | None:
        for w in self._state["workers"]:
            if w["worker_uid"] == worker_uid or w["slug"] == worker_uid:
                return w
        return None

    def _find_session(self, session_uid: str) -> dict[str, Any] | None:
        for s in self._state["sessions"]:
            if s["session_uid"] == session_uid:
                return s
        return None

    def _recommend_worker(self, requested_worker: str, permission_profile: str) -> dict[str, Any]:
        """Compute deterministic P06a placement recommendation without reservation or dispatch."""
        candidates: list[dict[str, Any]] = []
        exclusions: list[dict[str, str]] = []
        for w in self._state["workers"]:
            if not w["policy_eligible"]:
                exclusions.append(
                    {
                        "worker_uid": w["worker_uid"],
                        "name": w["name"],
                        "icon": w["icon"],
                        "reason": w["policy_note"],
                    }
                )
                continue
            if w["freshness"] == "stale_unknown":
                exclusions.append(
                    {
                        "worker_uid": w["worker_uid"],
                        "name": w["name"],
                        "icon": w["icon"],
                        "reason": "Stale heartbeat (>6h old): capacity and thermal headroom are unknown; excluded from Auto.",
                    }
                )
                continue
            score = 100
            reasons: list[str] = []
            constraints: list[str] = []
            res = w["resources"]
            if res.get("thermal_margin") == "warm_constrained":
                score -= 35
                constraints.append(f"Warm thermal margin ({res.get('thermal_c')} C)")
            elif res.get("thermal_margin") == "unknown":
                score -= 20
                constraints.append("Thermal/VRAM sensor unknown (counter reset)")
            else:
                reasons.append(f"Comfortable thermal margin ({res.get('thermal_c')} C)")

            if w["reservations"]:
                score -= 25
                constraints.append(f"{len(w['reservations'])} active reservation(s) held (never auto-released)")
            else:
                reasons.append("No conflicting reservation windows")

            if permission_profile == "read_only_review" and res.get("gpu_count") == 0:
                score += 15
                reasons.append("CPU-only host well matched for read-only review")
            elif permission_profile == "standard_coding" and w["slug"] == "poppy":
                score += 10
                reasons.append("Fresh heartbeat with headroom on unreserved resources")

            load = res.get("cpu_load_1m")
            if load is not None:
                score -= int(load * 3)
                reasons.append(f"Observed load {load:.2f} (quota policy unknown, not inferred from CPU load)")
            candidates.append(
                {
                    "worker_uid": w["worker_uid"],
                    "slug": w["slug"],
                    "name": w["name"],
                    "icon": w["icon"],
                    "score": score,
                    "reasons": reasons,
                    "constraints": constraints,
                    "freshness": w["freshness"],
                    "observed_at": w["observed_at"],
                }
            )
        candidates.sort(key=lambda c: (-c["score"], c["name"]))
        if requested_worker == "auto":
            chosen = candidates[0]
            mode_note = "Auto recommendation only — does NOT reserve resources, grant authority, or dispatch."
        else:
            w = self._find_worker(requested_worker)
            chosen = next((c for c in candidates if w and c["worker_uid"] == w["worker_uid"]), None)
            if chosen is None and w is not None:
                chosen = {
                    "worker_uid": w["worker_uid"],
                    "slug": w["slug"],
                    "name": w["name"],
                    "icon": w["icon"],
                    "score": 0,
                    "reasons": [],
                    "constraints": [w["policy_note"]],
                    "freshness": w["freshness"],
                    "observed_at": w["observed_at"],
                }
            mode_note = "Explicit host selected — subject to worker capability, auth, and independent approval."
        return {
            "recommended": chosen,
            "ranked_eligible": candidates,
            "excluded": exclusions,
            "note": mode_note,
            "reservation_implied": False,
            "authority_conferred": 0,
        }

    # --- Public GET endpoints (ops-preview/0.1) ---

    def get_portfolio(
        self,
        programme: str = "all",
        project_uid: str = "all",
        query: str = "",
        scope_override: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            visible_projects = [p for p in self._state["projects"] if self._scope_allows(p["scope"], eff_scope)]
            q_lower = query.strip().lower()

            def match_project(p: dict[str, Any]) -> bool:
                if programme and programme != "all" and p["programme_slug"] != programme and p["programme_uid"] != programme:
                    return False
                if project_uid and project_uid != "all" and p["project_uid"] != project_uid:
                    return False
                if q_lower:
                    hay = " ".join(
                        [p["name"], p["phase"], p["project_uid"]]
                        + [f"{b['code']} {b['title']} {b['verdict']['label']} {b['next_action']}" for b in p["briefs"]]
                    ).lower()
                    if q_lower not in hay:
                        return False
                return True

            filtered = [copy.deepcopy(p) for p in visible_projects if match_project(p)]

            # Attention count = unresolved scoped brief actions (NOT project counts!)
            scoped_attention = sum(
                1
                for p in visible_projects
                for b in p["briefs"]
                if not b["archive"] and b["review_state"] == "needs_action"
            )
            filtered_attention = sum(
                1
                for p in filtered
                for b in p["briefs"]
                if not b["archive"] and b["review_state"] == "needs_action"
            )
            running_brief_count = sum(
                1
                for p in visible_projects
                for b in p["briefs"]
                if not b["archive"] and b["source_state"] == "reported_running"
            )
            verified_count = sum(1 for p in visible_projects if p["coverage_status"] == "verified_fixture")
            stale_count = sum(1 for p in visible_projects if p["coverage_status"] == "stale_partial")
            unscanned_count = sum(1 for p in visible_projects if p["coverage_status"] == "unscanned_in_window")

            return self._envelope(
                {
                    "programmes": copy.deepcopy(PROGRAMMES),
                    "projects": filtered,
                    "all_project_options": [
                        {
                            "project_uid": p["project_uid"],
                            "name": p["name"],
                            "programme_slug": p["programme_slug"],
                            "has_attention": any(not b["archive"] and b["review_state"] == "needs_action" for b in p["briefs"]),
                        }
                        for p in visible_projects
                    ],
                    "attention_count": scoped_attention,
                    "filtered_attention_count": filtered_attention,
                    "running_brief_count": running_brief_count,
                    "project_count": len(visible_projects),
                    "filtered_project_count": len(filtered),
                    "coverage": {
                        "source": "Synthetic portfolio scan fixture (oldest-first window incomplete)",
                        "generated_at": GENERATED_AT,
                        "age_note": "Primary fixture checked <10m ago; Lava heartbeat stale (>6h); 158 scaled projects unscanned in current window.",
                        "verified_projects": verified_count,
                        "stale_projects": stale_count,
                        "unscanned_projects": unscanned_count,
                        "total_scoped_projects": len(visible_projects),
                        "completeness": "partial_window_incomplete",
                    },
                },
                scope_id=eff_scope,
            )

    def get_project_detail(self, project_uid: str, scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            p = self._find_project(project_uid)
            if p is None or not self._scope_allows(p["scope"], eff_scope):
                return 404 if p is None else 403, self._envelope(
                    {"error": "Project unavailable in current preview scope.", "project": None},
                    scope_id=eff_scope,
                )
            return 200, self._envelope({"project": copy.deepcopy(p)}, scope_id=eff_scope)

    def get_brief_detail(self, brief_uid: str, scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            p, b = self._find_brief(brief_uid)
            if p is None or b is None or not self._scope_allows(p["scope"], eff_scope):
                return 404 if p is None else 403, self._envelope(
                    {"error": "Brief unavailable in current preview scope.", "brief": None},
                    scope_id=eff_scope,
                )
            history = [
                copy.deepcopy(d)
                for d in self._state["decisions"]
                if d["brief_uid"] == brief_uid and self._scope_allows(d["scope"], eff_scope)
            ]
            return 200, self._envelope(
                {
                    "project": {
                        "project_uid": p["project_uid"],
                        "name": p["name"],
                        "programme_slug": p["programme_slug"],
                        "primary_worker_uid": p["primary_worker_uid"],
                        "deployment": p["deployment"],
                    },
                    "brief": copy.deepcopy(b),
                    "decision_history": history,
                },
                scope_id=eff_scope,
            )

    def get_sessions(self, scope_override: str | None = None) -> dict[str, Any]:
        """Amendment A2: strictly separate real-equivalent observed sessions (`sessions`,
        where unqualified native_session_ref is null) from `simulated_sessions`
        (`simulated_mixed_into_real: false`)."""
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            sim_sessions = [copy.deepcopy(s) for s in self._state["sessions"] if self._scope_allows(s["scope"], eff_scope)]
            for s in sim_sessions:
                w = self._find_worker(s["worker_uid"])
                c_info = w["coders"][s["coder"]] if w and s["coder"] in w["coders"] else None
                s["auth_state"] = c_info["auth_status"] if c_info else "unverified"
                s["capabilities"] = CODERS.get(s["coder"], {})
            discovered = [copy.deepcopy(d) for d in self._state["discovered_work"] if self._scope_allows(d["scope"], eff_scope)]
            observed_sessions = [
                {
                    "session_uid": d["discovery_uid"],
                    "display_id": d["discovery_uid"],
                    "project_uid": d.get("project_uid"),
                    "project_name": d.get("project_name"),
                    "brief_uid": d.get("brief_uid"),
                    "brief_code": d.get("brief_code"),
                    "worker_uid": d["worker_uid"],
                    "coder": d.get("coder") or "unknown",
                    "native_session_ref": None,  # Unqualified real identity MUST stay null
                    "worktree_ref": d.get("worktree_ref"),
                    "state": "observed_unknown_identity",
                    "revision": 1,
                    "observed_at": d.get("observed_at"),
                    "source": d.get("source"),
                    "summary": d.get("summary"),
                    "why_unknown": d.get("why_unknown"),
                    "simulated": False,
                    "auth_state": "unknown",
                    "capabilities": CODERS.get(d.get("coder") or "", {}),
                }
                for d in discovered
            ]
            work_intents = [copy.deepcopy(wi) for wi in self._state["work_intents"] if self._scope_allows(wi["scope"], eff_scope)]
            return self._envelope(
                {
                    "sessions": observed_sessions,
                    "simulated_sessions": sim_sessions,
                    "simulated_mixed_into_real": False,
                    "discovered_unknown_work": discovered,
                    "held_work_intents": work_intents,
                    "coders": copy.deepcopy(CODERS),
                },
                scope_id=eff_scope,
            )

    def get_workers(self, profile: str = "standard_coding", worker: str = "auto", scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            workers = copy.deepcopy(self._state["workers"])
            alerts = [copy.deepcopy(a) for a in self._state["p04a_alerts"] if self._scope_allows(a["scope"], eff_scope)]
            for w in workers:
                w["p04a_alert_count"] = sum(
                    1 for a in alerts if a["worker_uid"] == w["worker_uid"] and a["review_state"] == "unresolved"
                )
            rec = self._recommend_worker(worker, profile if profile in ALLOWED_PROFILES else "standard_coding")
            return self._envelope(
                {
                    "workers": workers,
                    "coders": copy.deepcopy(CODERS),
                    "recommendation": rec,
                    "quota_inferred_from_cpu_load": False,
                    "reservation_implied": False,
                    "auth_intents": [copy.deepcopy(ai) for ai in self._state["auth_intents"]],
                },
                scope_id=eff_scope,
            )

    def get_decisions(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            items = [copy.deepcopy(d) for d in self._state["decisions"] if self._scope_allows(d["scope"], eff_scope)]
            return self._envelope({"decisions": list(reversed(items)), "total_events": len(items)}, scope_id=eff_scope)

    def get_ideas(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            items = [copy.deepcopy(i) for i in self._state["ideas"] if self._scope_allows(i["scope"], eff_scope)]
            return self._envelope({"ideas": items}, scope_id=eff_scope)

    def get_research(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            items = [copy.deepcopy(n) for n in self._state["research"] if self._scope_allows(n["scope"], eff_scope)]
            return self._envelope({"notebooks": items}, scope_id=eff_scope)

    def get_p04a_alerts(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            items = [copy.deepcopy(a) for a in self._state["p04a_alerts"] if self._scope_allows(a["scope"], eff_scope)]
            unresolved = sum(1 for a in items if a["review_state"] == "unresolved")
            return self._envelope(
                {
                    "alerts": items,
                    "unresolved_count": unresolved,
                    "coverage_summary": {
                        "fresh_hosts": ["Poppy", "Tulip", "Iris", "Daisy", "Lily"],
                        "stale_unknown_hosts": ["Lava (heartbeat >6h old — coverage incomplete)"],
                        "policy_excluded_hosts": ["Rose (excluded by owner policy)"],
                        "auto_intervention": False,
                        "cleanup_exposed": False,
                    },
                },
                scope_id=eff_scope,
            )

    def get_incoming(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            items = [copy.deepcopy(h) for h in self._state["incoming"] if self._scope_allows(h["scope"], eff_scope)]
            return self._envelope({"handoffs": items}, scope_id=eff_scope)

    def get_export(self, fmt: str = "json", scope_override: str | None = None) -> tuple[str, str]:
        """Server-scoped export (JSON or Markdown) — restricted items are strictly withheld."""
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            portfolio = self.get_portfolio(scope_override=eff_scope)
            decisions = self.get_decisions(scope_override=eff_scope)
            research = self.get_research(scope_override=eff_scope)
            ideas = self.get_ideas(scope_override=eff_scope)
            bundle = {
                "contract_version": API_VERSION,
                "version": API_VERSION,
                "scope": eff_scope,
                "ops_scope": SCOPES[eff_scope]["ops_scope"],
                "exported_at": _utc_now(),
                "simulated": True,
                "authority_conferred": 0,
                "attention_count": portfolio["attention_count"],
                "project_count": portfolio["project_count"],
                "decisions": decisions["decisions"],
                "research_notebooks": research["notebooks"],
                "ideas": ideas["ideas"],
            }
            if fmt == "md":
                lines = [
                    f"# Rialú Scoped Preview Export ({eff_scope})",
                    "",
                    f"- Contract: `{API_VERSION}` (demo simulation only, `authority_conferred = 0`)",
                    f"- Scoped projects: {bundle['project_count']}",
                    f"- Unresolved brief actions: {bundle['attention_count']}",
                    "",
                    "## Research Notebooks",
                ]
                for nb in research["notebooks"]:
                    lines.append(f"### {nb['title']} ({nb['project_name']})")
                    for h in nb["hypotheses"]:
                        lines.append(f"- Hypothesis: {h}")
                    for c in nb["contradictions"]:
                        lines.append(f"- Contradiction: {c}")
                lines.append("")
                lines.append("## Recorded Demo Decision Events")
                if not decisions["decisions"]:
                    lines.append("- None recorded yet.")
                for d in decisions["decisions"]:
                    lines.append(
                        f"- `{d['receipt_uid']}` · {d['brief_code']} · **{d['disposition']}** · {d['note'] or 'No note'}"
                    )
                return "text/markdown; charset=utf-8", "\n".join(lines) + "\n"
            return "application/json; charset=utf-8", json.dumps(bundle, indent=2, ensure_ascii=False)

    # --- Contract POST endpoints (ops-preview/0.1) ---

    def post_review_intent(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            request_uid = str(payload.get("request_uid") or "").strip()
            brief_uid = str(payload.get("brief_uid") or "").strip()
            disposition = str(payload.get("disposition") or "").strip()
            expected_rev = payload.get("expected_revision")
            evidence_ref = str(payload.get("evidence_ref") or "").strip()
            note = str(payload.get("note") or "").strip()
            revisit_at = str(payload.get("revisit_at") or "").strip() or None
            linked_work_receipt = str(payload.get("linked_work_receipt_uid") or "").strip() or None
            follow_on_intent = payload.get("follow_on_intent")

            if not request_uid or not brief_uid or disposition not in ALLOWED_DISPOSITIONS:
                return 400, _base_post_response(
                    request_uid or "missing",
                    "denied",
                    "Missing or invalid request_uid, brief_uid, or disposition.",
                    0,
                )

            cached = self._check_idempotency(f"review-intents:{eff_scope}", request_uid, payload)
            if cached is not None:
                return cached

            project, brief = self._find_brief(brief_uid)
            if project is None or brief is None:
                resp = _base_post_response(request_uid, "denied", "Unknown brief_uid.", 0)
                return 404, resp

            if not self._scope_allows(project["scope"], eff_scope):
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Scope restriction: brief is outside the active preview scope.",
                    0,
                )
                self._record_idempotency(f"review-intents:{eff_scope}", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            # Explicit scope authorization semantics: preview assistant is NOT an implicit role grant
            if disposition == "accept_bounded" and not SCOPES[eff_scope]["can_accept_bounded"]:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Scope authorization denied: restricted_contributor / assistant scope cannot record bounded acceptance.",
                    brief["revision"],
                )
                self._record_idempotency(f"review-intents:{eff_scope}", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            if not isinstance(expected_rev, int) or expected_rev != brief["revision"]:
                resp = _base_post_response(
                    request_uid,
                    "conflict",
                    f"Stale revision conflict: expected {expected_rev}, current revision is {brief['revision']}.",
                    brief["revision"],
                )
                return 409, resp

            # Enforce immutable failed/blocked verdict protection (Wave 12 OPS contract: 403 denied, zero state change)
            if disposition == "accept_bounded" and not brief["verdict"]["accept_allowed"]:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    (
                        f"Cannot accept brief {brief['code']} with verdict '{brief['verdict']['label']}'. "
                        "Failed, blocked, or unverified outcomes cannot be accepted or relabelled."
                    ),
                    brief["revision"],
                )
                self._record_idempotency(f"review-intents:{eff_scope}", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            # Enforce explicit revisit trigger on defer
            if disposition == "defer" and not revisit_at:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Defer requires an explicit revisit trigger or revisit_at date.",
                    brief["revision"],
                )
                return 400, resp

            # Follow-on only resolves attention if backed by an atomic follow_on_intent (A3) or durable linked work-intent receipt
            if disposition == "follow_on" and not linked_work_receipt and not isinstance(follow_on_intent, dict):
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Follow-on cannot clear attention without an atomic follow_on_intent or durable linked work-intent receipt.",
                    brief["revision"],
                )
                return 400, resp

            valid_ev_uids = {e["evidence_uid"] for e in brief["evidence_refs"]}
            if evidence_ref and evidence_ref not in valid_ev_uids:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Referenced evidence_ref does not match this brief's pinned evidence.",
                    brief["revision"],
                )
                return 400, resp
            if not evidence_ref and brief["evidence_refs"]:
                evidence_ref = brief["evidence_refs"][0]["evidence_uid"]

            # Amendment A3: validate atomic follow_on_intent BEFORE any state mutation (atomic rollback on error)
            atomic_work_intent = None
            atomic_demo_session = None
            if disposition == "follow_on" and isinstance(follow_on_intent, dict):
                fo_instr = str(follow_on_intent.get("instruction") or note or "").strip()
                fo_coder = str(follow_on_intent.get("coder") or "auto").strip()
                fo_worker = str(follow_on_intent.get("worker") or "auto").strip()
                fo_profile = str(follow_on_intent.get("permission_profile") or "standard_coding").strip()
                if not fo_instr:
                    return 400, _base_post_response(request_uid, "denied", "Atomic follow_on_intent requires an instruction.", brief["revision"])
                if fo_coder != "auto" and fo_coder not in CODERS:
                    return 400, _base_post_response(request_uid, "denied", f"Unsupported coder in follow_on_intent: {fo_coder}", brief["revision"])
                if fo_profile not in ALLOWED_PROFILES:
                    return 400, _base_post_response(request_uid, "denied", f"Unsupported permission_profile: {fo_profile}", brief["revision"])
                if fo_worker != "auto":
                    tw = self._find_worker(fo_worker)
                    if tw is None:
                        return 400, _base_post_response(request_uid, "denied", f"Unknown worker in follow_on_intent: {fo_worker}", brief["revision"])
                    if not tw["policy_eligible"]:
                        return 403, _base_post_response(
                            request_uid,
                            "denied",
                            f"Worker {tw['name']} is excluded by owner workload policy; atomic follow-on rolled back with zero state change.",
                            brief["revision"],
                        )
                rec = self._recommend_worker(fo_worker, fo_profile)
                chosen_worker_uid = rec["recommended"]["worker_uid"]
                chosen_coder = "agy" if fo_coder == "auto" else fo_coder
                worker_obj = self._find_worker(chosen_worker_uid)
                auth_status = worker_obj["coders"][chosen_coder]["auth_status"] if worker_obj else "unverified"
                linked_work_receipt = self._next_id("rcpt-wrk")
                session_uid = self._next_id("sess-demo")
                display_id = f"DEMO-{self._state['seq']}"
                hold_reasons = [
                    "Independent private authority grant (RIALU-000-R5 / RIALU-008) not issued in preview.",
                    f"Worker {worker_obj['name']} CLI capability version is unknown/unqualified.",
                ]
                if auth_status != "verified_demo":
                    hold_reasons.append(f"{CODERS[chosen_coder]['label']} authentication on {worker_obj['name']} is {auth_status}.")
                atomic_work_intent = {
                    "receipt_uid": linked_work_receipt,
                    "request_uid": f"{request_uid}:atomic-follow-on",
                    "project_uid": project["project_uid"],
                    "project_name": project["name"],
                    "brief_uid": brief["brief_uid"],
                    "brief_code": f"{brief['code']} · follow-on",
                    "source_conversation_ref": None,
                    "instruction": fo_instr,
                    "requested_coder": fo_coder,
                    "proposed_coder": chosen_coder,
                    "requested_worker": fo_worker,
                    "proposed_worker_uid": chosen_worker_uid,
                    "permission_profile": fo_profile,
                    "source_evidence_refs": [evidence_ref] if evidence_ref else [],
                    "status": "held",
                    "hold_reasons": hold_reasons,
                    "linked_session_uid": session_uid,
                    "created_at": _utc_now(),
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                    "scope": project["scope"],
                }
                atomic_demo_session = {
                    "session_uid": session_uid,
                    "display_id": display_id,
                    "project_uid": project["project_uid"],
                    "project_name": project["name"],
                    "brief_uid": brief["brief_uid"],
                    "brief_code": f"{brief['code']} · follow-on",
                    "worker_uid": chosen_worker_uid,
                    "coder": chosen_coder,
                    "model": "demo-synthetic-model",
                    "native_session_ref": None,
                    "worktree_ref": f"/tmp/demo-wt/{display_id.lower()}",
                    "permission_profile": fo_profile,
                    "state": "ready_demo" if auth_status == "verified_demo" else "auth_required",
                    "revision": 1,
                    "turn": 0,
                    "observed_at": _utc_now(),
                    "source": "Atomic follow-on work-intent preview (A3; held; no real dispatch)",
                    "simulated": True,
                    "scope": project["scope"],
                    "purpose": fo_instr,
                    "queued_instruction": None,
                    "parent_session_uid": None,
                    "source_evidence_refs": [evidence_ref] if evidence_ref else [],
                    "events": [
                        {
                            "at": _utc_now(),
                            "kind": "work_intent_held",
                            "message": f"Atomic follow-on work intent {linked_work_receipt} held: {'; '.join(hold_reasons)}",
                        }
                    ],
                }
                self._state["work_intents"].insert(0, atomic_work_intent)
                self._state["sessions"].insert(0, atomic_demo_session)

            receipt_uid = self._next_id("rcpt-rev")
            brief["revision"] += 1

            label_map = {
                "accept_bounded": (
                    "Accepted offline scope only (demo)"
                    if brief["verdict"]["classification"] == "pass_offline_scope"
                    else "Accepted bounded scope (demo)"
                ),
                "request_revision": "Revision requested (demo)",
                "follow_on": "Follow-on intent linked (demo)",
                "defer": f"Deferred until {revisit_at} (demo)",
                "decline": "Acceptance declined (demo)",
                "retain_block": "Block retained; review closed (demo)",
                "reopen": "Reopened for review (demo)",
            }

            if disposition == "reopen":
                brief["review_state"] = "needs_action"
                brief["owner_disposition"] = f"Reopened ({receipt_uid})"
            else:
                brief["review_state"] = "resolved_demo"
                brief["owner_disposition"] = label_map[disposition]

            event = {
                "receipt_uid": receipt_uid,
                "request_uid": request_uid,
                "event_type": "reopened" if disposition == "reopen" else "disposition_demo",
                "brief_uid": brief["brief_uid"],
                "brief_code": brief["code"],
                "project_uid": project["project_uid"],
                "project_name": project["name"],
                "disposition": disposition,
                "disposition_label": label_map[disposition],
                "note": note,
                "revisit_at": revisit_at,
                "evidence_ref": evidence_ref,
                "linked_work_receipt_uid": linked_work_receipt,
                "original_verdict_unchanged": brief["verdict"]["label"],
                "downstream_gates_cleared": False,
                "authority_conferred": 0,
                "dispatch_performed": False,
                "recorded_at": _utc_now(),
                "revision": brief["revision"],
                "scope": project["scope"],
            }
            self._state["decisions"].append(event)

            reason = (
                "Demo reopen event appended; original scientific verdict and prior disposition history preserved."
                if disposition == "reopen"
                else (
                    "Recorded simulated offline-scope disposition only. Downstream gates remain held; original verdict unchanged."
                    if brief["verdict"]["classification"] == "pass_offline_scope"
                    else "Recorded simulated disposition only. Original scientific verdict unchanged; no real owner approval conferred."
                )
            )
            extra_resp: dict[str, Any] = {
                "decision_event": event,
                "brief_review_state": brief["review_state"],
                "real_approval_granted": False,
            }
            if atomic_work_intent is not None:
                extra_resp["linked_intent_uid"] = atomic_work_intent["receipt_uid"]
                extra_resp["linked_intent_receipt_uid"] = linked_work_receipt
                extra_resp["work_intent"] = atomic_work_intent
                extra_resp["demo_session"] = atomic_demo_session

            resp = _base_post_response(
                request_uid=request_uid,
                status="recorded_demo",
                reason=reason,
                revision=brief["revision"],
                receipt_uid=receipt_uid,
                extra=extra_resp,
            )
            self._record_idempotency(f"review-intents:{eff_scope}", request_uid, payload, 200, resp)
            self._persist()
            return 200, resp

    def post_work_intent(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            request_uid = str(payload.get("request_uid") or "").strip()
            instruction = str(payload.get("instruction") or "").strip()
            coder = str(payload.get("coder") or "auto").strip()
            worker_req = str(payload.get("worker") or "auto").strip()
            profile = str(payload.get("permission_profile") or "standard_coding").strip()
            project_uid = payload.get("project_uid") or None
            brief_uid = payload.get("brief_uid") or None
            brief_title = str(payload.get("brief_title") or "").strip()
            source_conv = payload.get("source_conversation_ref") or None
            source_ev = payload.get("source_evidence_refs") or []
            expected_rev = payload.get("expected_revision")
            resolve_brief_follow_on = bool(payload.get("resolve_brief_follow_on", False))

            if not request_uid or not instruction:
                return 400, _base_post_response(
                    request_uid or "missing",
                    "denied",
                    "Both request_uid and instruction are required.",
                    0,
                )
            if coder != "auto" and coder not in CODERS:
                return 400, _base_post_response(request_uid, "denied", f"Unsupported coder: {coder}", 0)
            if profile not in ALLOWED_PROFILES:
                return 400, _base_post_response(request_uid, "denied", f"Unsupported permission_profile: {profile}", 0)

            cached = self._check_idempotency(f"work-intents:{eff_scope}", request_uid, payload)
            if cached is not None:
                return cached

            # Scope checks for referenced project/brief
            project = self._find_project(project_uid) if project_uid else None
            if project_uid and (project is None or not self._scope_allows(project["scope"], eff_scope)):
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Referenced project is unavailable in active preview scope.",
                    0,
                )
                self._record_idempotency(f"work-intents:{eff_scope}", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            brief = None
            if brief_uid:
                bp, b = self._find_brief(brief_uid)
                if bp is None or b is None or not self._scope_allows(bp["scope"], eff_scope):
                    resp = _base_post_response(
                        request_uid,
                        "denied",
                        "Referenced brief is unavailable in active preview scope.",
                        0,
                    )
                    self._record_idempotency(f"work-intents:{eff_scope}", request_uid, payload, 403, resp)
                    self._persist()
                    return 403, resp
                project = bp
                brief = b
                if expected_rev is not None and expected_rev != brief["revision"]:
                    return 409, _base_post_response(
                        request_uid,
                        "conflict",
                        f"Stale brief revision: expected {expected_rev}, current {brief['revision']}.",
                        brief["revision"],
                    )

            # Enforce policy exclusion for Rose (Wave 12 OPS contract: 403 denied, zero state change)
            if worker_req != "auto":
                target_w = self._find_worker(worker_req)
                if target_w is None:
                    return 400, _base_post_response(request_uid, "denied", f"Unknown worker: {worker_req}", 0)
                if not target_w["policy_eligible"]:
                    resp = _base_post_response(
                        request_uid,
                        "denied",
                        f"Worker {target_w['name']} is excluded by current owner workload policy.",
                        0,
                    )
                    self._record_idempotency(f"work-intents:{eff_scope}", request_uid, payload, 403, resp)
                    self._persist()
                    return 403, resp

            rec = self._recommend_worker(worker_req, profile)
            chosen_worker_uid = rec["recommended"]["worker_uid"]
            chosen_coder = "agy" if coder == "auto" else coder
            worker_obj = self._find_worker(chosen_worker_uid)
            auth_status = worker_obj["coders"][chosen_coder]["auth_status"] if worker_obj else "unverified"

            receipt_uid = self._next_id("rcpt-wrk")
            session_uid = self._next_id("sess-demo")
            display_id = f"DEMO-{self._state['seq']}"

            hold_reasons = [
                "Independent private authority grant (RIALU-000-R5 / RIALU-008) not issued in preview.",
                f"Worker {worker_obj['name']} CLI capability version is unknown/unqualified.",
            ]
            if worker_obj and worker_obj["freshness"] == "stale_unknown":
                hold_reasons.append(f"Selected worker {worker_obj['name']} has a stale heartbeat (capacity unknown).")
            if auth_status != "verified_demo":
                hold_reasons.append(f"{CODERS[chosen_coder]['label']} authentication on {worker_obj['name']} is {auth_status}.")

            work_intent = {
                "receipt_uid": receipt_uid,
                "request_uid": request_uid,
                "project_uid": project["project_uid"] if project else None,
                "project_name": project["name"] if project else "Unassigned draft (no repo created)",
                "brief_uid": brief["brief_uid"] if brief else None,
                "brief_code": brief_title or (f"{brief['code']} · follow-on" if brief else f"DRAFT-{self._state['seq']}"),
                "source_conversation_ref": source_conv,
                "instruction": instruction,
                "requested_coder": coder,
                "proposed_coder": chosen_coder,
                "requested_worker": worker_req,
                "proposed_worker_uid": chosen_worker_uid,
                "permission_profile": profile,
                "source_evidence_refs": list(source_ev),
                "status": "held",
                "hold_reasons": hold_reasons,
                "linked_session_uid": session_uid,
                "created_at": _utc_now(),
                "authority_conferred": 0,
                "dispatch_performed": False,
                "scope": project["scope"] if project else "public_fixture",
            }
            self._state["work_intents"].insert(0, work_intent)

            # Create corresponding simulated demo session (held/waiting for auth or ready for simulation)
            session_state = "ready_demo" if auth_status == "verified_demo" else "auth_required"
            demo_session = {
                "session_uid": session_uid,
                "display_id": display_id,
                "project_uid": work_intent["project_uid"],
                "project_name": work_intent["project_name"],
                "brief_uid": work_intent["brief_uid"],
                "brief_code": work_intent["brief_code"],
                "worker_uid": chosen_worker_uid,
                "coder": chosen_coder,
                "model": "demo-synthetic-model",
                "native_session_ref": None,
                "worktree_ref": f"/tmp/demo-wt/{display_id.lower()}",
                "permission_profile": profile,
                "state": session_state,
                "revision": 1,
                "turn": 0,
                "observed_at": _utc_now(),
                "source": "Simulated demo work-intent preview (held; no real dispatch)",
                "simulated": True,
                "scope": work_intent["scope"],
                "purpose": instruction,
                "queued_instruction": None,
                "parent_session_uid": None,
                "source_evidence_refs": list(source_ev),
                "events": [
                    {
                        "at": _utc_now(),
                        "kind": "work_intent_held",
                        "message": f"Work intent {receipt_uid} held: {'; '.join(hold_reasons)}",
                    }
                ],
            }
            self._state["sessions"].insert(0, demo_session)

            # If triggered as a decision follow-on, record immutable linked decision event and clear attention ONLY NOW
            linked_decision = None
            if resolve_brief_follow_on and brief is not None:
                rev_rcpt = self._next_id("rcpt-rev")
                brief["revision"] += 1
                brief["review_state"] = "resolved_demo"
                brief["owner_disposition"] = f"Follow-on held ({receipt_uid})"
                linked_decision = {
                    "receipt_uid": rev_rcpt,
                    "request_uid": f"{request_uid}:follow-on-link",
                    "event_type": "disposition_demo",
                    "brief_uid": brief["brief_uid"],
                    "brief_code": brief["code"],
                    "project_uid": project["project_uid"],
                    "project_name": project["name"],
                    "disposition": "follow_on",
                    "disposition_label": "Follow-on intent held (demo)",
                    "note": instruction,
                    "revisit_at": None,
                    "evidence_ref": source_ev[0] if source_ev else (brief["evidence_refs"][0]["evidence_uid"] if brief["evidence_refs"] else ""),
                    "linked_work_receipt_uid": receipt_uid,
                    "original_verdict_unchanged": brief["verdict"]["label"],
                    "downstream_gates_cleared": False,
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                    "recorded_at": _utc_now(),
                    "revision": brief["revision"],
                    "scope": project["scope"],
                }
                self._state["decisions"].append(linked_decision)

            resp = _base_post_response(
                request_uid=request_uid,
                status="held",
                reason="Work intent recorded and HELD for independent future authority; no repo created and no live dispatch performed.",
                revision=brief["revision"] if brief else 1,
                receipt_uid=receipt_uid,
                extra={
                    "work_intent": work_intent,
                    "demo_session": demo_session,
                    "linked_decision": linked_decision,
                    "recommendation": rec,
                },
            )
            self._record_idempotency(f"work-intents:{eff_scope}", request_uid, payload, 200, resp)
            self._persist()
            return 200, resp

    def post_session_intent(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            request_uid = str(payload.get("request_uid") or "").strip()
            session_uid = str(payload.get("session_uid") or "").strip()
            operation = str(payload.get("operation") or "").strip()
            expected_rev = payload.get("expected_revision")
            instruction = str(payload.get("instruction") or "").strip()
            target_coder = str(payload.get("target_coder") or "").strip()
            target_worker = str(payload.get("target_worker") or "").strip()

            if not request_uid or not session_uid or operation not in ALLOWED_SESSION_OPS:
                return 400, _base_post_response(
                    request_uid or "missing",
                    "denied",
                    "Missing or invalid request_uid, session_uid, or operation.",
                    0,
                )

            cached = self._check_idempotency(f"session-intents:{eff_scope}", request_uid, payload)
            if cached is not None:
                return cached

            # Check if user attempted to operate on an unknown discovered session directly
            disc = next((d for d in self._state["discovered_work"] if d["discovery_uid"] == session_uid), None)
            if disc is not None:
                resp = _base_post_response(
                    request_uid,
                    "held",
                    "Native session identity is unknown/unattested. Held: Rialú will not attach the latest session indiscriminately. Use handoff / new session from evidence.",
                    0,
                )
                self._record_idempotency(f"session-intents:{eff_scope}", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            session = self._find_session(session_uid)
            if session is None:
                return 404, _base_post_response(request_uid, "denied", "Unknown session_uid.", 0)
            if not self._scope_allows(session["scope"], eff_scope):
                resp = _base_post_response(request_uid, "denied", "Session is outside active preview scope.", 0)
                self._record_idempotency(f"session-intents:{eff_scope}", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            if not isinstance(expected_rev, int) or expected_rev != session["revision"]:
                return 409, _base_post_response(
                    request_uid,
                    "conflict",
                    f"Stale session revision: expected {expected_rev}, current {session['revision']}.",
                    session["revision"],
                )

            worker = self._find_worker(session["worker_uid"])
            coder_meta = CODERS[session["coder"]]
            auth_status = worker["coders"][session["coder"]]["auth_status"] if worker else "unverified"
            receipt_uid = self._next_id("rcpt-ses")

            if operation == "resume":
                if not instruction and session["state"] != "ready_demo":
                    return 400, _base_post_response(request_uid, "denied", "Resume requires a prompt/instruction.", session["revision"])
                if auth_status != "verified_demo":
                    session["revision"] += 1
                    session["state"] = "auth_required"
                    session["events"].append(
                        {
                            "at": _utc_now(),
                            "kind": "held_auth",
                            "message": f"Resume held ({receipt_uid}): {coder_meta['label']} auth on {worker['name']} is {auth_status}.",
                        }
                    )
                    resp = _base_post_response(
                        request_uid,
                        "held",
                        f"Held: {coder_meta['label']} authentication on {worker['name']} is {auth_status}. Verify auth first.",
                        session["revision"],
                        receipt_uid,
                        {"session": copy.deepcopy(session)},
                    )
                    self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                    self._persist()
                    return 200, resp

                # Starting a brand-new demo session from ready_demo captures an exact synthetic native ID
                if session["state"] == "ready_demo" and session["native_session_ref"] is None:
                    session["revision"] += 1
                    session["native_session_ref"] = f"demo-{session['coder']}-{session['display_id'].lower()}"
                    session["state"] = "demo_running"
                    session["turn"] += 1
                    session["observed_at"] = _utc_now()
                    session["events"].append(
                        {
                            "at": _utc_now(),
                            "kind": "demo_started",
                            "message": f"Demo adapter started ({receipt_uid}); exact native session ID captured: {session['native_session_ref']}",
                        }
                    )
                    resp = _base_post_response(
                        request_uid,
                        "recorded_demo",
                        "Simulated demo launch started; no real process executed.",
                        session["revision"],
                        receipt_uid,
                        {"session": copy.deepcopy(session)},
                    )
                    self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                    self._persist()
                    return 200, resp

                # Resuming an existing session requires exact native_session_ref AND qualified headless resume capability
                if not session["native_session_ref"]:
                    session["revision"] += 1
                    session["events"].append(
                        {
                            "at": _utc_now(),
                            "kind": "held_missing_native_id",
                            "message": f"Resume held ({receipt_uid}): missing exact native_session_ref; never falls back to latest.",
                        }
                    )
                    resp = _base_post_response(
                        request_uid,
                        "held",
                        "Held: missing exact native_session_ref. Rialú will not use latest session indiscriminately.",
                        session["revision"],
                        receipt_uid,
                        {"session": copy.deepcopy(session)},
                    )
                    self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                    self._persist()
                    return 200, resp

                if not coder_meta["headless_resume_supported"]:
                    session["revision"] += 1
                    session["state"] = "paused"
                    session["events"].append(
                        {
                            "at": _utc_now(),
                            "kind": "held_unsupported_resume",
                            "message": f"Resume held ({receipt_uid}): {coder_meta['label']} headless resume is not qualified. Use handoff or qualified interactive fallback.",
                        }
                    )
                    resp = _base_post_response(
                        request_uid,
                        "held",
                        f"Held: {coder_meta['label']} headless native resume is not qualified. Checkpoint preserved; use cross-coder/worker handoff instead.",
                        session["revision"],
                        receipt_uid,
                        {"session": copy.deepcopy(session)},
                    )
                    self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                    self._persist()
                    return 200, resp

                session["revision"] += 1
                session["state"] = "demo_running"
                session["turn"] += 1
                session["observed_at"] = _utc_now()
                session["events"].append(
                    {
                        "at": _utc_now(),
                        "kind": "demo_resumed",
                        "message": f"Exact demo resume on {session['native_session_ref']} ({worker['name']}): {instruction}",
                    }
                )
                resp = _base_post_response(
                    request_uid,
                    "recorded_demo",
                    f"Simulated exact resume recorded for {session['native_session_ref']}.",
                    session["revision"],
                    receipt_uid,
                    {"session": copy.deepcopy(session)},
                )
                self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            if operation == "queue_followup":
                if not instruction:
                    return 400, _base_post_response(request_uid, "denied", "Follow-up instruction required.", session["revision"])
                session["revision"] += 1
                session["queued_instruction"] = instruction
                session["events"].append(
                    {
                        "at": _utc_now(),
                        "kind": "queued_followup",
                        "message": f"Follow-up queued for next safe turn boundary ({receipt_uid}): {instruction}",
                    }
                )
                resp = _base_post_response(
                    request_uid,
                    "recorded_demo",
                    "Follow-up queued at next safe turn boundary (demo).",
                    session["revision"],
                    receipt_uid,
                    {"session": copy.deepcopy(session)},
                )
                self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            if operation == "pause_at_checkpoint":
                session["revision"] += 1
                session["state"] = "paused"
                session["observed_at"] = _utc_now()
                session["events"].append(
                    {
                        "at": _utc_now(),
                        "kind": "paused_checkpoint",
                        "message": f"Safe adapter checkpoint pause recorded ({receipt_uid}); never uses generic SIGSTOP.",
                    }
                )
                resp = _base_post_response(
                    request_uid,
                    "recorded_demo",
                    "Simulated checkpoint pause recorded (safe adapter boundary, not generic SIGSTOP).",
                    session["revision"],
                    receipt_uid,
                    {"session": copy.deepcopy(session)},
                )
                self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            if operation == "cancel":
                session["revision"] += 1
                session["state"] = "cancelled"
                session["observed_at"] = _utc_now()
                session["events"].append(
                    {
                        "at": _utc_now(),
                        "kind": "cancelled",
                        "message": f"Demo session cancelled ({receipt_uid}); prior evidence and checkpoint retained.",
                    }
                )
                resp = _base_post_response(
                    request_uid,
                    "recorded_demo",
                    "Simulated session cancelled; evidence preserved.",
                    session["revision"],
                    receipt_uid,
                    {"session": copy.deepcopy(session)},
                )
                self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            if operation == "handoff":
                new_coder = target_coder if target_coder in CODERS else session["coder"]
                new_worker_obj = self._find_worker(target_worker) if target_worker else worker
                if new_worker_obj is None:
                    return 400, _base_post_response(
                        request_uid,
                        "denied",
                        "Target worker is unknown.",
                        session["revision"],
                    )
                if not new_worker_obj["policy_eligible"]:
                    return 403, _base_post_response(
                        request_uid,
                        "denied",
                        "Target worker is excluded by owner workload policy.",
                        session["revision"],
                    )
                new_uid = self._next_id("sess-demo")
                new_display = f"DEMO-{self._state['seq']}"
                new_auth = new_worker_obj["coders"][new_coder]["auth_status"]
                new_session = {
                    "session_uid": new_uid,
                    "display_id": new_display,
                    "project_uid": session["project_uid"],
                    "project_name": session["project_name"],
                    "brief_uid": session["brief_uid"],
                    "brief_code": f"{session['brief_code']} · handoff",
                    "worker_uid": new_worker_obj["worker_uid"],
                    "coder": new_coder,
                    "model": "demo-synthetic-model",
                    "native_session_ref": None,
                    "worktree_ref": f"/tmp/demo-wt/{new_display.lower()}",
                    "permission_profile": session["permission_profile"],
                    "state": "ready_demo" if new_auth == "verified_demo" else "auth_required",
                    "revision": 1,
                    "turn": 0,
                    "observed_at": _utc_now(),
                    "source": f"Cross-coder/worker handoff from {session['display_id']} (new session intent, held)",
                    "simulated": True,
                    "scope": session["scope"],
                    "purpose": instruction or f"Continue from saved checkpoint & evidence of {session['display_id']}.",
                    "queued_instruction": None,
                    "parent_session_uid": session["session_uid"],
                    "source_evidence_refs": list(session["source_evidence_refs"]),
                    "events": [
                        {
                            "at": _utc_now(),
                            "kind": "handoff_created",
                            "message": (
                                f"New session intent {new_display} ({CODERS[new_coder]['label']} on {new_worker_obj['name']}) "
                                f"linked to evidence from {session['display_id']}. Original session preserved intact."
                            ),
                        }
                    ],
                }
                self._state["sessions"].insert(0, new_session)
                session["revision"] += 1
                session["events"].append(
                    {
                        "at": _utc_now(),
                        "kind": "handoff_referenced",
                        "message": f"Evidence handed off to new session {new_display} ({receipt_uid}); original session preserved.",
                    }
                )
                resp = _base_post_response(
                    request_uid,
                    "held",
                    f"Cross-coder/worker handoff created new session {new_display} referencing prior evidence; original session preserved.",
                    session["revision"],
                    receipt_uid,
                    {"session": copy.deepcopy(session), "handoff_session": copy.deepcopy(new_session)},
                )
                self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            return 400, _base_post_response(request_uid, "denied", "Unsupported operation.", session["revision"])

    def post_auth_intent(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            request_uid = str(payload.get("request_uid") or "").strip()
            worker_uid = str(payload.get("worker_uid") or "").strip()
            coder = str(payload.get("coder") or "").strip()
            method = str(payload.get("method") or "provider_account").strip()
            account_ref = str(payload.get("account_ref") or "").strip() or None
            action = str(payload.get("action") or "request_challenge").strip()  # request_challenge | simulate_verify | simulate_expire

            # Reject any accidental secret/password/token field in payload
            for forbidden_key in ("password", "api_key", "token", "secret", "raw_key", "device_code"):
                if forbidden_key in payload:
                    return 400, _base_post_response(
                        request_uid or "missing",
                        "denied",
                        f"Forbidden credential field '{forbidden_key}' rejected. Rialú never accepts passwords, API keys, or raw tokens.",
                        0,
                    )

            if not request_uid or not worker_uid or coder not in CODERS or method not in ALLOWED_AUTH_METHODS:
                return 400, _base_post_response(
                    request_uid or "missing",
                    "denied",
                    "Missing or invalid request_uid, worker_uid, coder, or auth method.",
                    0,
                )

            cached = self._check_idempotency(f"auth-intents:{eff_scope}", request_uid, payload)
            if cached is not None:
                return cached

            worker = self._find_worker(worker_uid)
            if worker is None:
                return 404, _base_post_response(request_uid, "denied", "Unknown worker_uid.", 0)
            if not worker["policy_eligible"]:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    f"Worker {worker['name']} is excluded by owner workload policy.",
                    0,
                )
                self._record_idempotency(f"auth-intents:{eff_scope}", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            c_state = worker["coders"][coder]
            receipt_uid = self._next_id("rcpt-auth")
            now = _utc_now()

            if action == "simulate_expire":
                c_state["auth_status"] = "expired"
                c_state["auth_expires_at"] = now
                for s in self._state["sessions"]:
                    if s["worker_uid"] == worker["worker_uid"] and s["coder"] == coder and s["state"] in ("demo_running", "waiting_instruction", "ready_demo"):
                        s["state"] = "auth_required"
                        s["revision"] += 1
                        s["events"].append(
                            {"at": now, "kind": "auth_expired", "message": f"Simulated auth expiry on {worker['name']} ({CODERS[coder]['label']}); checkpoint held."}
                        )
                status = "held"
                reason = f"Simulated auth expiry recorded for {CODERS[coder]['label']} on {worker['name']}; user-action hold active."
            elif action == "simulate_verify":
                c_state["auth_status"] = "verified_demo"
                c_state["auth_method"] = method
                c_state["account_ref"] = account_ref or (
                    f"taisce-ref:{worker['slug']}-{coder}-demo" if method == "vault_reference" else f"demo-acct:{worker['slug']}-{coder}"
                )
                c_state["auth_checked_at"] = now
                c_state["auth_expires_at"] = "2027-01-01T18:00:00Z"
                for s in self._state["sessions"]:
                    if s["worker_uid"] == worker["worker_uid"] and s["coder"] == coder and s["state"] == "auth_required":
                        s["state"] = "waiting_instruction" if s["native_session_ref"] else "ready_demo"
                        s["revision"] += 1
                        s["events"].append(
                            {"at": now, "kind": "auth_verified_demo", "message": f"Demo auth verified ({method}) on {worker['name']}; no real credentials stored."}
                        )
                status = "recorded_demo"
                reason = f"Simulated verification recorded for {CODERS[coder]['label']} on {worker['name']} ({method}); no real credentials accessed."
            else:
                # Default: request_challenge -> HELD user-action metadata only (no real URL/code/secret)
                c_state["auth_status"] = "held_user_action"
                c_state["auth_method"] = method
                c_state["account_ref"] = account_ref or (
                    f"taisce-ref:{worker['slug']}-{coder}-pending" if method == "vault_reference" else f"demo-acct:{worker['slug']}-{coder}-pending"
                )
                status = "held"
                reason = (
                    "User-action hold: in the connected product, the worker would issue a short-lived, "
                    "authenticated private provider challenge or verify a Taisce reference. No real URL, login code, or secret is generated here."
                )

            record = {
                "receipt_uid": receipt_uid,
                "request_uid": request_uid,
                "worker_uid": worker["worker_uid"],
                "worker_name": worker["name"],
                "coder": coder,
                "method": method,
                "account_ref": c_state["account_ref"],
                "action": action,
                "status": status,
                "recorded_at": now,
                "challenge_metadata": {
                    "channel": "private_worker_owned_short_lived",
                    "login_argv": CODERS[coder]["login_argv"],
                    "check_argv": CODERS[coder]["check_argv"],
                    "docs_url": CODERS[coder]["docs_url"],
                    "live_challenge_issued": False,
                    "no_secret_logged": True,
                },
            }
            self._state["auth_intents"].insert(0, record)

            resp = _base_post_response(
                request_uid=request_uid,
                status=status,
                reason=reason,
                revision=len(self._state["auth_intents"]),
                receipt_uid=receipt_uid,
                extra={"auth_record": record, "worker_coder_state": copy.deepcopy(c_state)},
            )
            self._record_idempotency(f"auth-intents:{eff_scope}", request_uid, payload, 200, resp)
            self._persist()
            return 200, resp

    # --- Companion preview actions (scoped, simulation-only) ---

    def simulate_session_turn_complete(self, session_uid: str, scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            s = self._find_session(session_uid)
            if s is None or not self._scope_allows(s["scope"], eff_scope):
                return 404, {"error": "Session unavailable."}
            now = _utc_now()
            s["revision"] += 1
            s["observed_at"] = now
            s["events"].append({"at": now, "kind": "turn_completed", "message": f"Demo turn {s['turn']} completed; checkpoint retained."})
            if s.get("queued_instruction"):
                queued = s["queued_instruction"]
                s["queued_instruction"] = None
                s["turn"] += 1
                s["state"] = "demo_running"
                s["events"].append({"at": now, "kind": "queued_dispatched", "message": f"Queued demo follow-up started at safe turn boundary: {queued}"})
            else:
                s["state"] = "waiting_instruction"
            self._persist()
            return 200, self._envelope({"session": copy.deepcopy(s)}, scope_id=eff_scope)

    def post_idea(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            action = str(payload.get("action") or "create")
            if action == "create":
                sentence = str(payload.get("sentence") or "").strip()
                if not sentence:
                    return 400, {"error": "One-sentence idea text is required."}
                project_uid = payload.get("project_uid") or None
                project = self._find_project(project_uid) if project_uid else None
                if project_uid and (project is None or not self._scope_allows(project["scope"], eff_scope)):
                    return 403, {"error": "Project outside active preview scope."}
                idea = {
                    "idea_uid": self._next_id("idea"),
                    "sentence": sentence,
                    "project_uid": project["project_uid"] if project else None,
                    "project_name": project["name"] if project else None,
                    "status": "active",
                    "created_at": _utc_now(),
                    "defer_reason": None,
                    "scope": "public_fixture",
                }
                self._state["ideas"].insert(0, idea)
                self._persist()
                return 200, self._envelope({"idea": idea}, scope_id=eff_scope)
            idea_uid = str(payload.get("idea_uid") or "")
            idea = next((i for i in self._state["ideas"] if i["idea_uid"] == idea_uid), None)
            if idea is None or not self._scope_allows(idea["scope"], eff_scope):
                return 404, {"error": "Idea unavailable."}
            if action == "defer":
                idea["status"] = "deferred"
                idea["defer_reason"] = str(payload.get("reason") or "Deferred in preview").strip()
            elif action == "reopen":
                idea["status"] = "active"
                idea["defer_reason"] = None
            self._persist()
            return 200, self._envelope({"idea": copy.deepcopy(idea)}, scope_id=eff_scope)

    def post_p04a_review(self, alert_uid: str, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            alert = next((a for a in self._state["p04a_alerts"] if a["alert_uid"] == alert_uid), None)
            if alert is None or not self._scope_allows(alert["scope"], eff_scope):
                return 404, {"error": "Alert unavailable."}
            disposition = str(payload.get("disposition") or "acknowledge")
            if disposition not in ("acknowledge", "expected_work", "reopen"):
                return 400, {"error": "Unsupported P04a disposition; no cleanup/termination actions exist."}
            alert["revision"] += 1
            if disposition == "acknowledge":
                alert["review_state"] = "acknowledged_demo"
                alert["expected_until"] = None
            elif disposition == "expected_work":
                alert["review_state"] = "expected_work_demo"
                alert["expected_until"] = str(payload.get("expected_until") or "2027-01-02T12:00:00Z")
            else:
                alert["review_state"] = "unresolved"
                alert["expected_until"] = None
            self._persist()
            return 200, self._envelope({"alert": copy.deepcopy(alert), "cleanup_performed": False}, scope_id=eff_scope)

    def set_scope(self, scope_id: str) -> tuple[int, dict[str, Any]]:
        with self._lock:
            mapped = SCOPE_ALIASES.get(scope_id.strip().lower())
            if not mapped or mapped not in SCOPES:
                return 400, {"error": f"Unknown scope: {scope_id}"}
            self._state["active_scope"] = mapped
            self._persist()
            return 200, self._envelope({"active_scope": mapped}, scope_id=mapped)

    def reset(self) -> dict[str, Any]:
        with self._lock:
            scope_keep = self._state.get("active_scope", "owner_preview")
            self._state = self._fresh_state()
            self._state["active_scope"] = scope_keep
            self._persist()
            return self._envelope({"reset": True})

    # --- Iris-aligned System read-model & disposable preview endpoints (8 categories) ---

    def _compute_worklog_stats(self, entries: list[dict[str, Any]]) -> dict[str, Any]:
        week_minutes = sum(int(e.get("minutes") or 0) for e in entries[:7])
        sessions_7d = len(entries[:7])
        loc_added = sum(int(e.get("loc_added") or 0) for e in entries[:7])
        loc_deleted = sum(int(e.get("loc_deleted") or 0) for e in entries[:7])
        by_proj: dict[str, int] = {}
        for e in entries[:7]:
            pname = e.get("project_name") or "Unknown"
            by_proj[pname] = by_proj.get(pname, 0) + int(e.get("minutes") or 0)
        top_project, top_min = ("—", 0)
        if by_proj:
            top_project, top_min = max(by_proj.items(), key=lambda kv: kv[1])
        unique_dates = sorted({str(e.get("date") or "") for e in entries if e.get("date")}, reverse=True)
        streak = 0
        if unique_dates:
            try:
                cur = dt.date.fromisoformat(unique_dates[0])
                for d_str in unique_dates:
                    d_val = dt.date.fromisoformat(d_str)
                    if d_val == cur:
                        streak += 1
                        cur -= dt.timedelta(days=1)
                    else:
                        break
            except ValueError:
                streak = len(unique_dates)
        return {
            "week_minutes": week_minutes,
            "sessions_7d": sessions_7d,
            "top_project": top_project,
            "top_project_minutes": top_min,
            "loc_added_week": loc_added,
            "loc_deleted_week": loc_deleted,
            "loc_changed_week": loc_added + loc_deleted,
            "streak_days": streak,
        }

    def get_system_overview(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            wl = [e for e in self._state["system"]["worklog"] if self._scope_allows(e.get("scope", "public_fixture"), eff_scope)]
            vis_projects = [p for p in self._state["projects"] if self._scope_allows(p["scope"], eff_scope)]
            mcp = self._state["system"]["mcp"]
            deps = self._state["system"]["deployments"]
            sent = self._state["system"]["sentinel"]
            bud = self._state["system"]["budget"]
            mn = self._state["system"]["mnemos"]
            return self._envelope(
                {
                    "provenance": SYSTEM_PROVENANCE,
                    "categories": [
                        {"id": "worklog", "label": "Work log", "summary": f"{len(wl)} entries · {sum(e['minutes'] for e in wl[:7])}m week"},
                        {"id": "projects", "label": "Projects", "summary": f"{len(vis_projects)} projects · 4 views"},
                        {"id": "machines", "label": "Machines", "summary": f"{len(self._state['workers'])} Firstlight hosts · per-die telemetry"},
                        {"id": "deployments", "label": "Deployments", "summary": f"{len(deps['services'])} infra services (Fly/Railway)"},
                        {"id": "sentinel", "label": "Sentinel", "summary": f"{sent['stats']['events_24h']} events (24h) · {sent['stats']['ips_blocked']} blocked"},
                        {"id": "budget", "label": "Budget & APIs", "summary": f"€{bud['platform_costs']['total_all_in_eur']:.2f}/mo EUR"},
                        {"id": "mnemos", "label": "Mnemos", "summary": f"{mn['stats']['total']:,} docs"},
                        {"id": "mcp", "label": "MCP", "summary": f"{mcp['manifest_entry_count']} manifest entries (vs {mcp['legacy_v1_router_count']} legacy)"},
                    ],
                },
                scope_id=eff_scope,
            )

    def get_system_worklog(self, days: int = 90, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            clamped_days = days if days in (30, 90, 365) else 90
            entries = [
                copy.deepcopy(e)
                for e in self._state["system"]["worklog"]
                if self._scope_allows(e.get("scope", "public_fixture"), eff_scope)
            ]
            series = self._state["system"]["commit_series_365d"][-clamped_days:]
            visible_projects = [
                {"project_uid": p["project_uid"], "name": p["name"]}
                for p in self._state["projects"][:20]
                if self._scope_allows(p["scope"], eff_scope)
            ]
            return self._envelope(
                {
                    "provenance": SYSTEM_PROVENANCE,
                    "stats": self._compute_worklog_stats(entries),
                    "entries": entries,
                    "commit_series": copy.deepcopy(series),
                    "range_days": clamped_days,
                    "project_choices": visible_projects,
                },
                scope_id=eff_scope,
            )

    def post_system_worklog(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            project_uid = str(payload.get("project_uid") or "").strip()
            session_type = str(payload.get("session_type") or "code").strip()
            notes = str(payload.get("notes") or "").strip()
            try:
                minutes = int(payload.get("minutes") or 0)
            except (TypeError, ValueError):
                return 400, {"error": "Duration minutes must be an integer between 1 and 720."}
            if session_type not in ("code", "debug", "deploy", "research", "writing", "design", "meeting"):
                return 400, {"error": f"Unsupported session_type: {session_type}"}
            if minutes < 1 or minutes > 720:
                return 400, {"error": "Duration must be between 1 and 720 minutes."}
            project = self._find_project(project_uid) if project_uid else None
            if project is None or not self._scope_allows(project["scope"], eff_scope):
                return 403 if project is not None else 400, {"error": "Valid scoped project_uid is required."}
            entry = {
                "entry_id": self._next_id("wl"),
                "date": "2027-01-02",
                "project_uid": project["project_uid"],
                "project_name": project["name"],
                "session_type": session_type,
                "minutes": minutes,
                "loc_added": 0,
                "loc_deleted": 0,
                "source_kind": "manual_preview",
                "machines": ["tulip"],
                "notes": notes or f"Manual {session_type} session logged in disposable preview.",
                "scope": project["scope"],
            }
            self._state["system"]["worklog"].insert(0, entry)
            self._persist()
            return 200, self._envelope(
                {
                    "status": "recorded_demo",
                    "entry": entry,
                    "reason": "Worklog session saved to disposable preview state only (no production DB write).",
                },
                scope_id=eff_scope,
            )

    def delete_system_worklog(self, entry_id: str, scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            wl = self._state["system"]["worklog"]
            idx = next((i for i, e in enumerate(wl) if e["entry_id"] == entry_id), None)
            if idx is None:
                return 404, {"error": "Worklog entry not found."}
            if not self._scope_allows(wl[idx].get("scope", "public_fixture"), eff_scope):
                return 403, {"error": "Worklog entry outside active preview scope."}
            removed = wl.pop(idx)
            self._persist()
            return 200, self._envelope(
                {"status": "recorded_demo", "deleted": removed["entry_id"], "reason": "Deleted from disposable preview state only."},
                scope_id=eff_scope,
            )

    def _enrich_system_project(self, p: dict[str, Any]) -> dict[str, Any]:
        meta_map = self._state["system"]["projects_meta"]["project_meta"]
        m = meta_map.get(p["project_uid"], {})
        default_constellation = {
            "aire": "ai-research",
            "infra": "core-ops",
            "research": "research-archive",
            "robotics": "robotics",
        }.get(p.get("programme_slug", ""), "ungrouped")
        default_status = "deployed" if p.get("deployment") else ("paused" if "archive" in p.get("phase", "").lower() else "development")
        default_runtime = "running" if p.get("deployment") else "stopped"
        return {
            "project_uid": p["project_uid"],
            "name": p["name"],
            "programme_slug": p["programme_slug"],
            "phase": p["phase"],
            "primary_worker_uid": p["primary_worker_uid"],
            "deployment": p.get("deployment"),
            "constellation": m.get("constellation", default_constellation),
            "v1_status": m.get("v1_status", default_status),
            "runtime": m.get("runtime", default_runtime),
            "health": m.get("health", "dormant-ok" if not p["briefs"] else "healthy"),
            "narrative_health": m.get("narrative_health", "narrative-fresh"),
            "commits_since_narrative": m.get("commits_since_narrative", 0),
            "commits_7d": m.get("commits_7d", 0),
            "started_at": m.get("started_at", "2026-06-01"),
            "started_at_source": m.get("started_at_source", "github"),
            "revisit_trigger": m.get("revisit_trigger"),
            "repo_url": m.get("repo_url", ""),
            "site_url": m.get("site_url", ""),
            "notes": m.get("notes", p.get("phase", "")),
            "milestones": copy.deepcopy(m.get("milestones", [])),
            "brief_count": len(p["briefs"]),
            "open_attention_count": sum(1 for b in p["briefs"] if not b["archive"] and b["review_state"] == "needs_action"),
            "scope": p["scope"],
        }

    def get_system_projects(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            visible = [
                self._enrich_system_project(p)
                for p in self._state["projects"]
                if self._scope_allows(p["scope"], eff_scope)
            ]
            divergence = {
                "stale_active": sum(1 for p in visible if p["health"] == "stale-active"),
                "no_trigger": sum(1 for p in visible if p["health"] == "no-trigger"),
                "narrative_stale": sum(1 for p in visible if p["narrative_health"] == "narrative-stale"),
                "healthy": sum(1 for p in visible if p["health"] == "healthy"),
            }
            constellations = sorted({p["constellation"] for p in visible if p["constellation"]})
            open_briefs = [
                {
                    "brief_uid": b["brief_uid"],
                    "code": b["code"],
                    "title": b["title"],
                    "project_uid": p["project_uid"],
                    "project_name": p["name"],
                    "status": b["source_state"],
                    "review_state": b["review_state"],
                    "age_days": 4 + (idx * 3),
                }
                for idx, (p, b) in enumerate(
                    (p, b)
                    for p in self._state["projects"]
                    if self._scope_allows(p["scope"], eff_scope)
                    for b in p["briefs"]
                    if not b["archive"] and b["review_state"] == "needs_action"
                )
            ]
            pmeta = self._state["system"]["projects_meta"]
            return self._envelope(
                {
                    "provenance": SYSTEM_PROVENANCE,
                    "projects": visible,
                    "total_projects": len(visible),
                    "constellations": constellations,
                    "divergence": divergence,
                    "open_briefs": open_briefs,
                    "untracked_repos": [copy.deepcopy(r) for r in pmeta["untracked_repos"] if self._scope_allows(r["scope"], eff_scope)],
                    "milestone_review_log": copy.deepcopy(pmeta["milestone_review_log"]),
                    "census": copy.deepcopy(pmeta["census"]),
                },
                scope_id=eff_scope,
            )

    def get_system_project_commits(
        self, project_uid: str, days: int = 90, fmt: str = "json", scope_override: str | None = None
    ) -> tuple[int, str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            p = self._find_project(project_uid)
            if p is None or not self._scope_allows(p["scope"], eff_scope):
                return (404 if p is None else 403), "application/json; charset=utf-8", {"error": "Project unavailable."}
            clamped = days if days in (30, 90, 365) else 90
            raw = self._state["system"]["commit_series_365d"][-clamped:]
            pts = []
            for row in raw:
                c = int(row["by_project"].get(project_uid, 0))
                if project_uid not in row["by_project"] and hash(project_uid + row["date"]) % 9 == 0:
                    c = 1
                pts.append({"date": row["date"], "commits": c, "loc_changed": c * 84})
            if fmt == "csv":
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["date", "project_uid", "project_name", "commits", "loc_changed"])
                for pt in pts:
                    w.writerow([pt["date"], project_uid, p["name"], pt["commits"], pt["loc_changed"]])
                return 200, "text/csv; charset=utf-8", buf.getvalue()
            return 200, "application/json; charset=utf-8", self._envelope(
                {"project_uid": project_uid, "project_name": p["name"], "days": clamped, "series": pts},
                scope_id=eff_scope,
            )

    def post_system_project(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            name = str(payload.get("name") or "").strip()
            if not name:
                return 400, {"error": "Project name is required."}
            status = str(payload.get("v1_status") or "development").strip()
            if status not in ("research", "development", "running", "deployed", "paused", "shipped"):
                return 400, {"error": f"Invalid status: {status}"}
            uid = self._next_id("prj-demo")
            phase = str(payload.get("phase") or "Initial preview registration").strip()
            worker = str(payload.get("primary_worker_uid") or "wrk-poppy").strip() or "wrk-poppy"
            new_proj = {
                "project_uid": uid,
                "name": name,
                "programme_uid": "prog-infra",
                "programme_slug": "infra",
                "phase": phase,
                "primary_worker_uid": worker,
                "deployment": None,
                "coverage_status": "verified_fixture",
                "scope": "public_fixture",
                "briefs": [],
            }
            self._state["projects"].insert(0, new_proj)
            self._state["system"]["projects_meta"]["project_meta"][uid] = {
                "constellation": str(payload.get("constellation") or "core-ops").strip() or "core-ops",
                "v1_status": status,
                "runtime": "running" if status in ("running", "deployed") else "stopped",
                "health": "healthy",
                "narrative_health": "narrative-fresh",
                "commits_since_narrative": 0,
                "commits_7d": 0,
                "started_at": str(payload.get("started_at") or "2027-01-02").strip(),
                "started_at_source": "manual",
                "revisit_trigger": None,
                "repo_url": str(payload.get("repo_url") or "").strip(),
                "site_url": str(payload.get("site_url") or "").strip(),
                "notes": str(payload.get("notes") or "").strip(),
                "milestones": [],
            }
            self._persist()
            return 200, self._envelope(
                {
                    "status": "recorded_demo",
                    "project": self._enrich_system_project(new_proj),
                    "reason": "Project added to disposable preview register only (no production DB write).",
                },
                scope_id=eff_scope,
            )

    def put_system_project(self, project_uid: str, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            p = self._find_project(project_uid)
            if p is None:
                return 404, {"error": "Project not found."}
            if not self._scope_allows(p["scope"], eff_scope):
                return 403, {"error": "Project outside active preview scope."}
            meta_map = self._state["system"]["projects_meta"]["project_meta"]
            m = meta_map.setdefault(project_uid, self._enrich_system_project(p))
            if "name" in payload and str(payload["name"]).strip():
                p["name"] = str(payload["name"]).strip()
            if "phase" in payload:
                new_phase = str(payload["phase"]).strip()
                if new_phase != p["phase"]:
                    p["phase"] = new_phase
                    m["narrative_health"] = "narrative-fresh"
                    m["commits_since_narrative"] = 0
            if "v1_status" in payload and payload["v1_status"] in ("research", "development", "running", "deployed", "paused", "shipped"):
                m["v1_status"] = payload["v1_status"]
            if "constellation" in payload:
                m["constellation"] = str(payload["constellation"]).strip() or "ungrouped"
            if "notes" in payload:
                new_notes = str(payload["notes"]).strip()
                if new_notes != m.get("notes", ""):
                    m["notes"] = new_notes
                    m["narrative_health"] = "narrative-fresh"
                    m["commits_since_narrative"] = 0
            if "started_at" in payload and str(payload["started_at"]).strip():
                m["started_at"] = str(payload["started_at"]).strip()
                m["started_at_source"] = "manual"
            if "repo_url" in payload:
                m["repo_url"] = str(payload["repo_url"]).strip()
            if "site_url" in payload:
                m["site_url"] = str(payload["site_url"]).strip()
            self._persist()
            return 200, self._envelope(
                {
                    "status": "recorded_demo",
                    "project": self._enrich_system_project(p),
                    "reason": "Project updated in disposable preview state only.",
                },
                scope_id=eff_scope,
            )

    def post_system_milestone(self, project_uid: str, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            p = self._find_project(project_uid)
            if p is None or not self._scope_allows(p["scope"], eff_scope):
                return (404 if p is None else 403), {"error": "Project unavailable."}
            title = str(payload.get("title") or "").strip()
            if not title:
                return 400, {"error": "Milestone title is required."}
            meta_map = self._state["system"]["projects_meta"]["project_meta"]
            m = meta_map.setdefault(project_uid, self._enrich_system_project(p))
            ms = {"milestone_id": self._next_id("ms"), "title": title, "done": False}
            m.setdefault("milestones", []).append(ms)
            self._persist()
            return 200, self._envelope({"status": "recorded_demo", "milestone": ms}, scope_id=eff_scope)

    def put_system_milestone(self, milestone_id: str, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            meta_map = self._state["system"]["projects_meta"]["project_meta"]
            for p_uid, m in meta_map.items():
                proj = self._find_project(p_uid)
                if proj and not self._scope_allows(proj["scope"], eff_scope):
                    continue
                for ms in m.get("milestones", []):
                    if ms["milestone_id"] == milestone_id:
                        ms["done"] = bool(payload.get("done", not ms["done"]))
                        self._persist()
                        return 200, self._envelope(
                            {
                                "status": "recorded_demo",
                                "milestone": copy.deepcopy(ms),
                                "mnemos_ingest_held": True,
                                "reason": "Milestone toggled in preview only; background Mnemos ingest held per REM-07.",
                            },
                            scope_id=eff_scope,
                        )
            return 404, {"error": "Milestone not found."}

    def get_system_machines(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            workers_resp = self.get_workers(scope_override=eff_scope)
            tel = self._state["system"]["machines"]
            enriched_workers = []
            for w in workers_resp["workers"]:
                extra = copy.deepcopy(tel["per_machine"].get(w["worker_uid"], {}))
                w_copy = copy.deepcopy(w)
                w_copy["telemetry"] = extra
                enriched_workers.append(w_copy)
            return self._envelope(
                {
                    "provenance": SYSTEM_PROVENANCE,
                    "workers": enriched_workers,
                    "recommendation": workers_resp["recommendation"],
                    "coders": workers_resp["coders"],
                    "tmux_sessions": copy.deepcopy(tel["tmux_sessions"]),
                    "claude_sessions": copy.deepcopy(tel["claude_sessions"]),
                    "repo_status": copy.deepcopy(tel["repo_status"]),
                    "security_boundary_note": (
                        "Remote interactive shells (/ws/terminal, /ws/pane) and raw tmux send-keys (REM-03 / DEF-UI-01) "
                        "are held off hosted preview pending RIALU-008 private control plane."
                    ),
                },
                scope_id=eff_scope,
            )

    def get_system_deployments(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            deps = copy.deepcopy(self._state["system"]["deployments"])
            return self._envelope({"provenance": SYSTEM_PROVENANCE, **deps}, scope_id=eff_scope)

    def get_system_sentinel(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            sent = copy.deepcopy(self._state["system"]["sentinel"])
            return self._envelope({"provenance": SYSTEM_PROVENANCE, **sent}, scope_id=eff_scope)

    def get_system_budget(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            bud = copy.deepcopy(self._state["system"]["budget"])
            return self._envelope({"provenance": SYSTEM_PROVENANCE, **bud}, scope_id=eff_scope)

    def post_system_budget_import_csv(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            csv_text = str(payload.get("csv_text") or "").strip()
            if not csv_text:
                return 400, {"error": "CSV text is required for preview usage import."}
            reader = csv.DictReader(io.StringIO(csv_text))
            rows_parsed = 0
            add_in = 0
            add_out = 0
            for row in reader:
                try:
                    in_tok = int(row.get("input_tokens") or row.get("Input Tokens") or 0)
                    out_tok = int(row.get("output_tokens") or row.get("Output Tokens") or 0)
                except ValueError:
                    continue
                add_in += max(0, in_tok)
                add_out += max(0, out_tok)
                rows_parsed += 1
            if rows_parsed == 0:
                return 400, {"error": "No valid token usage rows found (expected input_tokens,output_tokens columns)."}
            u = self._state["system"]["budget"]["anthropic_usage"]
            u["input_tokens"] += add_in
            u["output_tokens"] += add_out
            est_add_eur = round((add_in * 0.000003 + add_out * 0.000015) * 0.92, 2)
            u["est_cost_eur"] = round(u["est_cost_eur"] + est_add_eur, 2)
            pc = self._state["system"]["budget"]["platform_costs"]
            pc["anthropic_30d_eur"] = u["est_cost_eur"]
            pc["total_all_in_eur"] = round(
                pc["fly_eur"] + pc["railway_eur"] + pc["cloudflare_eur"] + pc["anthropic_30d_eur"], 2
            )
            self._persist()
            return 200, self._envelope(
                {
                    "status": "recorded_demo",
                    "rows_parsed": rows_parsed,
                    "added_input_tokens": add_in,
                    "added_output_tokens": add_out,
                    "added_cost_eur": est_add_eur,
                    "reason": "Parsed CSV into disposable preview budget only (total_all_in_eur reconciled; no live DB write).",
                },
                scope_id=eff_scope,
            )

    def get_system_mnemos(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            mn = copy.deepcopy(self._state["system"]["mnemos"])
            docs = [d for d in mn["documents"] if self._scope_allows(d["scope"], eff_scope)]
            return self._envelope(
                {
                    "provenance": SYSTEM_PROVENANCE,
                    "stats": mn["stats"],
                    "composition": mn["composition"],
                    "activity_7d": mn["activity_7d"],
                    "sample_count": len(docs),
                    "ingest_held_note": "Mnemos document ingest is held in offline preview (REM-07 durable outbox gate).",
                },
                scope_id=eff_scope,
            )

    def post_system_mnemos_search(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            q = str(payload.get("query") or "").strip().lower()
            flt = str(payload.get("filter") or "all").strip().lower()
            if flt not in ("all", "nonfiction", "personal", "project"):
                return 400, {"error": f"Invalid Mnemos filter: {flt}"}
            docs = [
                d for d in self._state["system"]["mnemos"]["documents"]
                if self._scope_allows(d["scope"], eff_scope)
            ]
            hits = []
            for d in docs:
                if flt != "all" and d["source"] != flt:
                    continue
                hay = f"{d['title']} {d['snippet']} {d['source']}".lower()
                if not q or any(tok in hay for tok in q.split()):
                    score = 0.94 if (q and q in hay) else 0.78
                    hits.append(
                        {
                            "doc_id": d["doc_id"],
                            "title": d["title"],
                            "source": d["source"],
                            "date": d["date"],
                            "score": score,
                            "snippet": d["snippet"],
                        }
                    )
            return 200, self._envelope({"query": q, "filter": flt, "hits": hits}, scope_id=eff_scope)

    def get_system_mcp(self, scope_override: str | None = None) -> dict[str, Any]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            mcp = copy.deepcopy(self._state["system"]["mcp"])
            return self._envelope({"provenance": SYSTEM_PROVENANCE, **mcp}, scope_id=eff_scope)

    def get_system_export_csv(self, kind: str, days: int = 90, scope_override: str | None = None) -> tuple[int, str, str]:
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            buf = io.StringIO()
            w = csv.writer(buf)
            if kind == "projects":
                data = self.get_system_projects(scope_override=eff_scope)
                w.writerow(["project_uid", "name", "constellation", "v1_status", "runtime", "health", "narrative_health", "started_at", "started_at_source", "commits_7d"])
                for p in data["projects"]:
                    w.writerow([p["project_uid"], p["name"], p["constellation"], p["v1_status"], p["runtime"], p["health"], p["narrative_health"], p["started_at"], p["started_at_source"], p["commits_7d"]])
                return 200, "rialu-projects-preview.csv", buf.getvalue()
            if kind == "worklog":
                data = self.get_system_worklog(days=days, scope_override=eff_scope)
                w.writerow(["entry_id", "date", "project_name", "session_type", "minutes", "loc_added", "loc_deleted", "source_kind", "notes"])
                for e in data["entries"]:
                    w.writerow([e["entry_id"], e["date"], e["project_name"], e["session_type"], e["minutes"], e["loc_added"], e["loc_deleted"], e["source_kind"], e["notes"]])
                return 200, "rialu-worklog-preview.csv", buf.getvalue()
            if kind == "commits":
                clamped = days if days in (30, 90, 365) else 90
                w.writerow(["date", "commits", "loc_added", "loc_deleted", "loc_changed"])
                for pt in self._state["system"]["commit_series_365d"][-clamped:]:
                    w.writerow([pt["date"], pt["commits"], pt["loc_added"], pt["loc_deleted"], pt["loc_changed"]])
                return 200, f"rialu-commits-{clamped}d-preview.csv", buf.getvalue()
            if kind == "budget":
                bud = self._state["system"]["budget"]
                pc = bud["platform_costs"]
                w.writerow(["category", "cost_eur", "currency", "note"])
                w.writerow(["fly.io", pc["fly_eur"], "EUR", "synthetic fixture"])
                w.writerow(["railway", pc["railway_eur"], "EUR", "synthetic fixture"])
                w.writerow(["cloudflare", pc["cloudflare_eur"], "EUR", "synthetic fixture"])
                w.writerow(["anthropic_30d", pc["anthropic_30d_eur"], "EUR", "synthetic fixture"])
                w.writerow(["total_all_in", pc["total_all_in_eur"], "EUR", "reconciled sum"])
                return 200, "rialu-budget-preview.csv", buf.getvalue()
            if kind == "usage":
                bud = self._state["system"]["budget"]["anthropic_usage"]
                w.writerow(["model", "input_tokens", "output_tokens", "cost_eur"])
                for row in bud["by_model"]:
                    w.writerow([row["model"], row["input_tokens"], row["output_tokens"], row["cost_eur"]])
                return 200, "rialu-usage-preview.csv", buf.getvalue()
            if kind == "sentinel":
                sent = self._state["system"]["sentinel"]
                w.writerow(["time", "ip", "path", "method", "code", "project", "score", "reported"])
                for ev in sent["events"]:
                    w.writerow([ev["time"], ev["ip"], ev["path"], ev["method"], ev["code"], ev["project"], ev["score"], ev["reported"]])
                return 200, "rialu-sentinel-preview.csv", buf.getvalue()
            return 404, "", f"Unknown CSV export kind: {kind}"

    def post_system_held_action(self, payload: dict[str, Any], scope_override: str | None = None) -> tuple[int, dict[str, Any]]:
        """Explicitly hold consequential external/destructive System actions with audit receipt."""
        with self._lock:
            eff_scope = self._resolve_scope(scope_override)
            action = str(payload.get("action") or "").strip()
            target = str(payload.get("target") or "").strip()
            if not action:
                return 400, _base_post_response("missing", "denied", "Missing held action identifier.", 0)
            if action == "sentinel_ip_lookup" and target:
                try:
                    ipaddress.ip_address(target)
                except ValueError:
                    return 400, _base_post_response("sentinel-ip", "denied", "Invalid IP address syntax rejected (REM-08).", 0)
            receipt_uid = self._next_id("rcpt-hold")
            gate_reasons = {
                "refresh_loc": "Held: live GitHub LOC polling disabled in offline preview.",
                "review_milestones": "Held: automated GitHub milestone scan and auto-write require external API authority.",
                "check_project_status": "Held: outbound site_url HTTP HEAD ping held pending REM-08 SSRF guard and live mode.",
                "delete_project": "Held: destructive project cascade delete requires independent RIALU-000-R5 authority.",
                "refresh_github_repos": "Held: live GitHub repo scan disabled in offline preview.",
                "adopt_github_repo": "Held: GitHub repo adoption proposal recorded; RIALU-003 checkpointed provisioning gate required.",
                "create_github_repo": "Held: external GitHub repository creation requires RIALU-003 authority (private=True default).",
                "open_terminal": "Held: interactive remote PTY shell (/ws/terminal) belongs to RIALU-008 private control plane (REM-03).",
                "attach_tmux_pane": "Held: remote tmux pane attach (/ws/pane) belongs to RIALU-008 private control plane (REM-03).",
                "claude_send_keys": "Held: raw remote send-keys disabled off hosted plane (REM-03 / DEF-UI-01 literal-mode bug).",
                "remove_machine": "Held: destructive machine removal held in offline preview (connected WS 409 & Lava intermittent safeguards apply).",
                "refresh_deployments": "Held: live Fly.io / Railway polling disabled in offline preview.",
                "refresh_sentinel": "Held: live Sentinel proxy polling disabled in offline preview.",
                "sentinel_admin_settings": "Held: Sentinel admin settings mutation held off hosted plane (REM-03).",
                "refresh_budget": "Held: live Fly.io billing poll disabled in offline preview (COST-001 G1–G6 held).",
                "refresh_mnemos": "Held: live Mnemos proxy refresh disabled in offline preview.",
                "mnemos_ingest": "Held: external Mnemos document ingest held pending REM-07 durable outbox.",
                "check_mcp_all": "Held: blind live MCP probes and provider auth disabled in offline preview; Iris read model supplies verified provenance.",
                "run_divergence": "Held: live divergence digest write held in offline preview.",
            }
            reason = gate_reasons.get(action, f"Held: consequential action '{action}' requires independent authority outside offline preview.")
            entry = {
                "receipt_uid": receipt_uid,
                "action": action,
                "target": target,
                "scope": eff_scope,
                "recorded_at": _utc_now(),
                "reason": reason,
            }
            self._state["system"]["held_action_log"].insert(0, entry)
            self._persist()
            return 200, _base_post_response(
                request_uid=str(payload.get("request_uid") or f"hold-{action}"),
                status="held",
                reason=reason,
                revision=len(self._state["system"]["held_action_log"]),
                receipt_uid=receipt_uid,
                extra={"held_entry": entry},
            )
