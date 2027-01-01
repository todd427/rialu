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
import datetime as dt
import hashlib
import json
import threading
from pathlib import Path
from typing import Any

from fixtures_data import (
    API_VERSION,
    CODERS,
    GENERATED_AT,
    PROGRAMMES,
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
        "version": API_VERSION,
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
        }

    def _load_or_init(self) -> None:
        with self._lock:
            if self._state_file.exists():
                self._state = json.loads(self._state_file.read_text(encoding="utf-8"))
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

    def _scope_allows(self, record_scope: str) -> bool:
        if record_scope == "public_fixture":
            return True
        return SCOPES[self.active_scope]["can_view_restricted"]

    def _envelope(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "version": API_VERSION,
            "scope": self.active_scope,
            "scope_meta": SCOPES[self.active_scope],
            "generated_at": GENERATED_AT,
            "simulated": True,
            "authority_conferred": 0,
            **payload,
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
    ) -> dict[str, Any]:
        with self._lock:
            visible_projects = [p for p in self._state["projects"] if self._scope_allows(p["scope"])]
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
                }
            )

    def get_project_detail(self, project_uid: str) -> tuple[int, dict[str, Any]]:
        with self._lock:
            p = self._find_project(project_uid)
            if p is None or not self._scope_allows(p["scope"]):
                return 404 if p is None else 403, self._envelope(
                    {"error": "Project unavailable in current preview scope.", "project": None}
                )
            return 200, self._envelope({"project": copy.deepcopy(p)})

    def get_brief_detail(self, brief_uid: str) -> tuple[int, dict[str, Any]]:
        with self._lock:
            p, b = self._find_brief(brief_uid)
            if p is None or b is None or not self._scope_allows(p["scope"]):
                return 404 if p is None else 403, self._envelope(
                    {"error": "Brief unavailable in current preview scope.", "brief": None}
                )
            history = [
                copy.deepcopy(d)
                for d in self._state["decisions"]
                if d["brief_uid"] == brief_uid and self._scope_allows(d["scope"])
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
                }
            )

    def get_sessions(self) -> dict[str, Any]:
        with self._lock:
            demo_sessions = [copy.deepcopy(s) for s in self._state["sessions"] if self._scope_allows(s["scope"])]
            for s in demo_sessions:
                w = self._find_worker(s["worker_uid"])
                c_info = w["coders"][s["coder"]] if w and s["coder"] in w["coders"] else None
                s["auth_state"] = c_info["auth_status"] if c_info else "unverified"
                s["capabilities"] = CODERS.get(s["coder"], {})
            discovered = [copy.deepcopy(d) for d in self._state["discovered_work"] if self._scope_allows(d["scope"])]
            work_intents = [copy.deepcopy(wi) for wi in self._state["work_intents"] if self._scope_allows(wi["scope"])]
            return self._envelope(
                {
                    "sessions": demo_sessions,
                    "discovered_unknown_work": discovered,
                    "held_work_intents": work_intents,
                    "coders": copy.deepcopy(CODERS),
                }
            )

    def get_workers(self, profile: str = "standard_coding", worker: str = "auto") -> dict[str, Any]:
        with self._lock:
            workers = copy.deepcopy(self._state["workers"])
            alerts = [copy.deepcopy(a) for a in self._state["p04a_alerts"] if self._scope_allows(a["scope"])]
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
                    "auth_intents": [copy.deepcopy(ai) for ai in self._state["auth_intents"]],
                }
            )

    def get_decisions(self) -> dict[str, Any]:
        with self._lock:
            items = [copy.deepcopy(d) for d in self._state["decisions"] if self._scope_allows(d["scope"])]
            return self._envelope({"decisions": list(reversed(items)), "total_events": len(items)})

    def get_ideas(self) -> dict[str, Any]:
        with self._lock:
            items = [copy.deepcopy(i) for i in self._state["ideas"] if self._scope_allows(i["scope"])]
            return self._envelope({"ideas": items})

    def get_research(self) -> dict[str, Any]:
        with self._lock:
            items = [copy.deepcopy(n) for n in self._state["research"] if self._scope_allows(n["scope"])]
            return self._envelope({"notebooks": items})

    def get_p04a_alerts(self) -> dict[str, Any]:
        with self._lock:
            items = [copy.deepcopy(a) for a in self._state["p04a_alerts"] if self._scope_allows(a["scope"])]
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
                }
            )

    def get_incoming(self) -> dict[str, Any]:
        with self._lock:
            items = [copy.deepcopy(h) for h in self._state["incoming"] if self._scope_allows(h["scope"])]
            return self._envelope({"handoffs": items})

    def get_export(self, fmt: str = "json") -> tuple[str, str]:
        """Server-scoped export (JSON or Markdown) — restricted items are strictly withheld."""
        with self._lock:
            portfolio = self.get_portfolio()
            decisions = self.get_decisions()
            research = self.get_research()
            ideas = self.get_ideas()
            bundle = {
                "version": API_VERSION,
                "scope": self.active_scope,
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
                    f"# Rialú Scoped Preview Export ({self.active_scope})",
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

    def post_review_intent(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            request_uid = str(payload.get("request_uid") or "").strip()
            brief_uid = str(payload.get("brief_uid") or "").strip()
            disposition = str(payload.get("disposition") or "").strip()
            expected_rev = payload.get("expected_revision")
            evidence_ref = str(payload.get("evidence_ref") or "").strip()
            note = str(payload.get("note") or "").strip()
            revisit_at = str(payload.get("revisit_at") or "").strip() or None
            linked_work_receipt = str(payload.get("linked_work_receipt_uid") or "").strip() or None

            if not request_uid or not brief_uid or disposition not in ALLOWED_DISPOSITIONS:
                return 400, _base_post_response(
                    request_uid or "missing",
                    "denied",
                    "Missing or invalid request_uid, brief_uid, or disposition.",
                    0,
                )

            cached = self._check_idempotency("review-intents", request_uid, payload)
            if cached is not None:
                return cached

            project, brief = self._find_brief(brief_uid)
            if project is None or brief is None:
                resp = _base_post_response(request_uid, "denied", "Unknown brief_uid.", 0)
                return 404, resp

            if not self._scope_allows(project["scope"]):
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Scope restriction: brief is outside the active preview scope.",
                    0,
                )
                self._record_idempotency("review-intents", request_uid, payload, 403, resp)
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

            # Enforce immutable failed/blocked verdict protection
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
                self._record_idempotency("review-intents", request_uid, payload, 422, resp)
                self._persist()
                return 422, resp

            # Enforce explicit revisit trigger on defer
            if disposition == "defer" and not revisit_at:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Defer requires an explicit revisit trigger or revisit_at date.",
                    brief["revision"],
                )
                return 400, resp

            # Follow-on only resolves attention if backed by a durable linked work intent receipt
            if disposition == "follow_on" and not linked_work_receipt:
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Follow-on cannot clear attention without a durable linked work-intent receipt.",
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
            resp = _base_post_response(
                request_uid=request_uid,
                status="recorded_demo",
                reason=reason,
                revision=brief["revision"],
                receipt_uid=receipt_uid,
                extra={"decision_event": event, "brief_review_state": brief["review_state"]},
            )
            self._record_idempotency("review-intents", request_uid, payload, 200, resp)
            self._persist()
            return 200, resp

    def post_work_intent(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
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

            cached = self._check_idempotency("work-intents", request_uid, payload)
            if cached is not None:
                return cached

            # Scope checks for referenced project/brief
            project = self._find_project(project_uid) if project_uid else None
            if project_uid and (project is None or not self._scope_allows(project["scope"])):
                resp = _base_post_response(
                    request_uid,
                    "denied",
                    "Referenced project is unavailable in active preview scope.",
                    0,
                )
                self._record_idempotency("work-intents", request_uid, payload, 403, resp)
                self._persist()
                return 403, resp

            brief = None
            if brief_uid:
                bp, b = self._find_brief(brief_uid)
                if bp is None or b is None or not self._scope_allows(bp["scope"]):
                    resp = _base_post_response(
                        request_uid,
                        "denied",
                        "Referenced brief is unavailable in active preview scope.",
                        0,
                    )
                    self._record_idempotency("work-intents", request_uid, payload, 403, resp)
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

            # Enforce policy exclusion for Rose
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
                    self._record_idempotency("work-intents", request_uid, payload, 422, resp)
                    self._persist()
                    return 422, resp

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
            self._record_idempotency("work-intents", request_uid, payload, 200, resp)
            self._persist()
            return 200, resp

    def post_session_intent(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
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

            cached = self._check_idempotency("session-intents", request_uid, payload)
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
                self._record_idempotency("session-intents", request_uid, payload, 200, resp)
                self._persist()
                return 200, resp

            session = self._find_session(session_uid)
            if session is None:
                return 404, _base_post_response(request_uid, "denied", "Unknown session_uid.", 0)
            if not self._scope_allows(session["scope"]):
                resp = _base_post_response(request_uid, "denied", "Session is outside active preview scope.", 0)
                self._record_idempotency("session-intents", request_uid, payload, 403, resp)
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
                if new_worker_obj is None or not new_worker_obj["policy_eligible"]:
                    return 422, _base_post_response(
                        request_uid,
                        "denied",
                        "Target worker is unknown or excluded by owner workload policy.",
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

    def post_auth_intent(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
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

            cached = self._check_idempotency("auth-intents", request_uid, payload)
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
                self._record_idempotency("auth-intents", request_uid, payload, 422, resp)
                self._persist()
                return 422, resp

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
            self._record_idempotency("auth-intents", request_uid, payload, 200, resp)
            self._persist()
            return 200, resp

    # --- Companion preview actions (scoped, simulation-only) ---

    def simulate_session_turn_complete(self, session_uid: str) -> tuple[int, dict[str, Any]]:
        with self._lock:
            s = self._find_session(session_uid)
            if s is None or not self._scope_allows(s["scope"]):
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
            return 200, self._envelope({"session": copy.deepcopy(s)})

    def post_idea(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            action = str(payload.get("action") or "create")
            if action == "create":
                sentence = str(payload.get("sentence") or "").strip()
                if not sentence:
                    return 400, {"error": "One-sentence idea text is required."}
                project_uid = payload.get("project_uid") or None
                project = self._find_project(project_uid) if project_uid else None
                if project_uid and (project is None or not self._scope_allows(project["scope"])):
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
                return 200, self._envelope({"idea": idea})
            idea_uid = str(payload.get("idea_uid") or "")
            idea = next((i for i in self._state["ideas"] if i["idea_uid"] == idea_uid), None)
            if idea is None or not self._scope_allows(idea["scope"]):
                return 404, {"error": "Idea unavailable."}
            if action == "defer":
                idea["status"] = "deferred"
                idea["defer_reason"] = str(payload.get("reason") or "Deferred in preview").strip()
            elif action == "reopen":
                idea["status"] = "active"
                idea["defer_reason"] = None
            self._persist()
            return 200, self._envelope({"idea": copy.deepcopy(idea)})

    def post_p04a_review(self, alert_uid: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            alert = next((a for a in self._state["p04a_alerts"] if a["alert_uid"] == alert_uid), None)
            if alert is None or not self._scope_allows(alert["scope"]):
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
            return 200, self._envelope({"alert": copy.deepcopy(alert), "cleanup_performed": False})

    def set_scope(self, scope_id: str) -> tuple[int, dict[str, Any]]:
        with self._lock:
            if scope_id not in SCOPES:
                return 400, {"error": f"Unknown scope: {scope_id}"}
            self._state["active_scope"] = scope_id
            self._persist()
            return 200, self._envelope({"active_scope": scope_id})

    def reset(self) -> dict[str, Any]:
        with self._lock:
            scope_keep = self._state.get("active_scope", "owner_preview")
            self._state = self._fresh_state()
            self._state["active_scope"] = scope_keep
            self._persist()
            return self._envelope({"reset": True})
