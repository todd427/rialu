"""
v2_ops_integration/ux002_adapter.py — Stateless compatibility projection layer
serving exact unmodified UX-002 static assets (`ux/rialu-006-ops/{index.html,
styles.css,app.js}`) over the ONE canonical `OpsIntegrationComposition`
(OpsPreviewLedger SQLite + real `v2_coder_preview` fake adapter).

ARCHITECTURAL GUARANTEES:
- ZERO edits to `ux/` (exact static asset bytes served; SHA-256 verified).
- ZERO competing transient JSON store (`ux/rialu-006-ops/preview_api.py` is
  NEVER imported or executed).
- ZERO operational state stored in this adapter — every read and mutation
  flows through `OpsIntegrationComposition` -> `OpsPreviewLedger` (SQLite) +
  `CoderAdapterBridge` (`v2_coder_preview`).
- Every contract delta between UX-002 (`ux/rialu-006-ops/app.js`) and the
  canonical OPS `ops-preview/0.1` contract is explicitly catalogued in
  `UX002_CONTRACT_DELTAS` for Tulip (`RIALU-006-UX-003`), never silently hidden.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any, Optional

from v2_coder_preview import SUPPORTED_CODERS
from v2_ops_integration.composition import OpsIntegrationComposition
from v2_ops_integration.scope import INTEGRATION_CONTRACT_VERSION
from v2_ops_preview.contracts import (
    OpsPreviewAccessDeniedError,
    OpsPreviewValidationError,
    utc_now,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
UX002_STATIC_DIR = REPO_ROOT / "ux" / "rialu-006-ops"
UX002_STATIC_FILES: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}

_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Explicit catalog of cross-track contract deltas owned by Tulip (RIALU-006-UX-003)
UX002_CONTRACT_DELTAS: tuple[dict[str, Any], ...] = (
    {
        "delta_id": "TULIP-DELTA-D1",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "GET /sessions",
        "amendment": "A2",
        "ux002_behavior": "Reads simulated demo sessions from top-level `sessions` and observed unknown work from `discovered_unknown_work`.",
        "canonical_ops_target": "OPS A2 puts observed (real-equivalent) sessions in `sessions` (with unknown native IDs as `null`) and simulated sessions in `simulated_sessions` (`simulated_mixed_into_real: false`).",
        "w12_handling": "Canonical `/api/ops/sessions` enforces strict A2; stateless UX-002 compat route projects `simulated_sessions` -> `sessions` and observed `sessions` -> `discovered_unknown_work` without mixing identities.",
    },
    {
        "delta_id": "TULIP-DELTA-D2",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "Scope transport & POST /preview/scope",
        "amendment": "Scope reconciliation",
        "ux002_behavior": "Calls `POST /preview/scope` with `{scope: 'owner_preview' | 'restricted_contributor'}` and reads `port.scope` as a string plus `port.scope_meta.label`.",
        "canonical_ops_target": "OPS uses server-side header/query scope (`owner | assistant | viewer | restricted_contributor`) returning structured `scope: {selected, actor_id, actor_role, ...}` with explicit least-privilege authorization semantics.",
        "w12_handling": "Canonical `/api/ops/*` enforces structured scope object and explicit authorization mapping; compat route persists active preview scope in SQLite `ops_integ_meta` and projects `scope` + `scope_meta` for UX-002.",
    },
    {
        "delta_id": "TULIP-DELTA-D3",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "GET /portfolio",
        "amendment": "Schema convergence",
        "ux002_behavior": "Sends `?programme=&project=&q=` and reads `version`, `programme_slug`, `all_project_options`, `filtered_attention_count`, `brief.code`, `brief.archive`, `brief.verdict.{classification,label,accept_allowed}`, `brief.evidence_refs[].evidence_uid`.",
        "canonical_ops_target": "OPS uses `contract_version`, `?programme_uid=&project_uid=&q=&view=`, `brief.verdict` string, `brief.next_action` object, and `brief.evidence_refs[].evidence_ref`.",
        "w12_handling": "Canonical `/api/ops/portfolio` preserves exact OPS schema; compat `/portfolio` projects directly from the OPS SQLite reconciliation engine with identical authoritative per-brief `attention_count`.",
    },
    {
        "delta_id": "TULIP-DELTA-D4",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "POST /review-intents",
        "amendment": "A1 / A3 / Status codes",
        "ux002_behavior": "Defaults defer input `revisit_at` to date-only `YYYY-MM-DD`, reads `decision_event.disposition_label`, and used `422` in standalone preview_api for denied acceptance.",
        "canonical_ops_target": "Strict ISO-8601 UTC `revisit_at`, `403` for denied acceptance (Wave 12 spec), `400` for malformed input, `409` for CAS/idempotency conflict, A1 `reopen`, A3 `follow_on_intent`.",
        "w12_handling": "Canonical `/api/ops/review-intents` requires strict UTC and returns 403/400/409; compat `/review-intents` returns 403 on denied acceptance, normalizes `YYYY-MM-DD` -> `YYYY-MM-DDT00:00:00Z`, and attaches `decision_event` from the SQLite receipt.",
    },
    {
        "delta_id": "TULIP-DELTA-D5",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "POST /work-intents (follow-on linkage)",
        "amendment": "A3",
        "ux002_behavior": "Submits follow-on via `POST /work-intents` with `resolve_brief_follow_on: true` and navigates to `r.data.demo_session.session_uid`.",
        "canonical_ops_target": "A3 submits atomic follow-on via `POST /review-intents` (`disposition='follow_on'`, `follow_on_intent={...}`) so decision + linked work intent commit or roll back atomically.",
        "w12_handling": "Compat `/work-intents` translates `resolve_brief_follow_on=true` into the real atomic A3 `POST /review-intents` SQLite transaction and links the staged held simulated session to that exact `linked_intent_uid`.",
    },
    {
        "delta_id": "TULIP-DELTA-D6",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "POST /auth-intents",
        "amendment": "Coder auth state machine",
        "ux002_behavior": "Sends `action: 'request_challenge' | 'simulate_verify' | 'simulate_expire'` to `POST /auth-intents`.",
        "canonical_ops_target": "OPS base `POST /auth-intents` creates a held intent receipt with simulated challenge metadata; `v2_coder_preview.WorkerAuthStateMachine` models challenge/verify/expire/revoke transitions.",
        "w12_handling": "Both canonical `/api/ops/auth-intents` and compat `/auth-intents` compose OPS ledger receipting with real `WorkerAuthStateMachine` persisted in SQLite `ops_integ_worker_auth` (`authority_conferred=0`).",
    },
    {
        "delta_id": "TULIP-DELTA-D7",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "Companion route paths",
        "amendment": "Path convergence",
        "ux002_behavior": "Calls `/briefs/<uid>`, `/projects/<uid>`, `/ideas`, `/research`, `/operations/alerts`, `/incoming`, `/export?format=json|md`, `/preview/sessions/<uid>/complete-turn`.",
        "canonical_ops_target": "OPS uses `/portfolio/briefs/<uid>`, `/portfolio/projects/<uid>`, `/workspace-bridge/{ideas,research,p04a,export}`, `/decisions/export`, `/sessions/<uid>/simulate-event`.",
        "w12_handling": "Canonical routes live under `/api/ops/*`; compat aliases on root paths delegate 100% to `OpsIntegrationComposition`.",
    },
    {
        "delta_id": "TULIP-DELTA-D8",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "GET /workers",
        "amendment": "Worker & planner projection",
        "ux002_behavior": "Reads `workers[].icon`, `policy_eligible`, `coders`, `p04a_alert_count`, top-level `coders`, and `recommendation.{recommended, ranked_eligible, excluded}`.",
        "canonical_ops_target": "OPS uses `flower`, `policy_excluded`, `coder_matrix`, `coder_manifests`, and `planner_recommendation`.",
        "w12_handling": "Compat `/workers` projects OPS workers + live SQLite auth + `CoderManifestRegistry` + `CoderAdapterPlanner` without duplicating state.",
    },
    {
        "delta_id": "TULIP-DELTA-D9",
        "owner": "Tulip (RIALU-006-UX-003)",
        "endpoint": "GET /decisions",
        "amendment": "Decision history fields",
        "ux002_behavior": "Reads `decisions[].{brief_code, project_name, event_type, disposition_label, original_verdict_unchanged, linked_work_receipt_uid, recorded_at}` and `total_events`.",
        "canonical_ops_target": "OPS returns `decisions[].{event_uid, receipt_uid, brief_uid, disposition, linked_intent_uid, recorded_at_utc}` plus `work_intents` and `corrections`.",
        "w12_handling": "Compat `/decisions` projects directly from SQLite `ops_preview_decision_events` joined with immutable evidence snapshots and `ops_preview_work_intents`.",
    },
    {
        "delta_id": "TULIP-DELTA-D10",
        "owner": "Tulip (RIALU-006-UX-003) + Iris (RIALU-PORTFOLIO-001)",
        "endpoint": "Wave 12 Command Console + System tab parity",
        "amendment": "Owner Wave 12 direction",
        "ux002_behavior": "UX-002 has 3 Wave 11 tabs (`Projects | Sessions | Machines`) and predates the Wave 12 `Command console | System` (8 System categories) split.",
        "canonical_ops_target": "Two primary modes (`Command console` default + `System` tab covering Work log, Portfolio, Machines, Deployments, Sentinel, Budget & APIs, Mnemos, MCP).",
        "w12_handling": "Frozen UX-002 assets are NOT edited here; `GET /api/ops/read-model-seam` declares the exact 8-category seam for Iris & Tulip reconciliation.",
    },
)

_DISPOSITION_LABELS: dict[str, str] = {
    "accept_bounded": "Accepted bounded scope (demo)",
    "request_revision": "Revision requested (demo)",
    "follow_on": "Follow-on linked (demo)",
    "defer": "Deferred with revisit trigger (demo)",
    "decline": "Declined acceptance (demo)",
    "retain_block": "Block retained & review closed (demo)",
    "reopen": "Reopened for review (demo)",
}


def read_exact_ux002_static_asset(path: str) -> Optional[tuple[bytes, str, str]]:
    """Read exact unmodified bytes of a UX-002 static asset plus its SHA-256."""
    spec = UX002_STATIC_FILES.get(path)
    if spec is None:
        return None
    filename, content_type = spec
    file_path = (UX002_STATIC_DIR / filename).resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"Expected pinned UX-002 static asset missing: {file_path}")
    raw = file_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    return raw, content_type, digest


class UX002CompatAdapter:
    """100% stateless UX-002 projection layer over `OpsIntegrationComposition`."""

    def __init__(self, composition: OpsIntegrationComposition) -> None:
        self.comp = composition

    def _programme_slug_map(self) -> dict[str, str]:
        return {
            str(p["programme_uid"]): str(p["slug"])
            for p in self.comp._fixture_bundle.get("programmes", [])
        }

    def _project_name_map(self) -> dict[str, str]:
        return {
            str(p["project_uid"]): str(p["name"])
            for p in self.comp._fixture_bundle.get("projects", [])
        }

    def _coders_ux_map(self) -> dict[str, dict[str, Any]]:
        """Project `v2_coder_preview.CoderManifestRegistry` into UX-002 `coders` shape."""
        out: dict[str, dict[str, Any]] = {}
        for cid in SUPPORTED_CODERS:
            m = self.comp.coder_bridge.registry.get(cid)
            out[cid] = {
                "coder_id": m.coder,
                "label": m.display_name,
                "installed_version": m.installed_version or "unknown",
                "local_qualification": "unqualified_fixture_only",
                "supported_modes": ["headless"],
                "supported_operations": [
                    c.operation for c in m.capabilities if c.documented_support == "supported"
                ],
                "headless_resume_supported": bool(m.headless_resume_qualified_offline),
                "auth_methods": ["provider_account", "vault_reference"],
                "login_argv": list(m.auth.provider_account_login_template),
                "check_argv": list(m.auth.provider_status_template),
                "start_argv_template": list(m.headless_start_template),
                "resume_argv_template": list(m.headless_resume_template or []),
                "auth_guidance": m.auth.provider_policy_notes,
                "docs_url": m.auth.public_docs_url,
                "notes": m.parity_notes,
            }
        return out

    def _brief_code(self, brief_uid: str) -> str:
        return brief_uid.upper().replace("_", "-")

    def _project_verdict_obj(self, ops_brief: dict[str, Any]) -> dict[str, Any]:
        raw_v = str(ops_brief.get("verdict") or "UNKNOWN")
        upper = raw_v.upper()
        admissible = bool((ops_brief.get("next_action") or {}).get("admissible_for_accept", False))
        failed_gates = list(ops_brief.get("failed_gates") or [])
        if failed_gates or upper in {"FAILED", "WITHHELD"}:
            cls = "failed_withheld"
        elif upper == "BLOCKED":
            cls = "blocked"
        elif upper in {"UNVERIFIED", "CONFLICTING", "UNKNOWN"} or ops_brief.get("source_mismatch"):
            cls = "unverified"
        elif "OFFLINE" in upper or "BOUNDED" in upper or "ENGINEERING" in upper:
            cls = "pass_offline_scope"
        elif admissible:
            cls = "pass_bounded"
        else:
            cls = "unverified"
        boundary_warning = (
            "Offline/synthetic engineering pass only; accepting bounded demo scope NEVER clears "
            "live authority, Timire dispatch, RIALU-008, migration, or production release."
            if admissible
            else (
                " ".join((ops_brief.get("next_action") or {}).get("blocking_reasons") or [])
                or "Failed, blocked, conflicting, or unverified evidence cannot be scientifically accepted."
            )
        )
        return {
            "classification": cls,
            "label": raw_v,
            "accept_allowed": admissible,
            "boundary_warning": boundary_warning,
        }

    def _project_brief(self, ops_brief: dict[str, Any]) -> dict[str, Any]:
        ops_rev_state = str(ops_brief.get("review_state") or "no_action_needed")
        needs_att = bool(ops_brief.get("needs_attention", False))
        if ops_brief.get("is_archived"):
            ux_review_state = "archived"
        elif needs_att:
            ux_review_state = "needs_action"
        elif ops_brief.get("last_decision_receipt_uid") and ops_rev_state not in {"reopened", "reopened_revisit_due", "no_action_needed"}:
            ux_review_state = "resolved_demo"
        else:
            ux_review_state = "none"

        exec_obs = ops_brief.get("execution_observation") or {}
        src_state = "reported_running" if exec_obs.get("state") == "reported_running" else str(ops_brief.get("source_state") or "unknown")
        next_act = ops_brief.get("next_action") or {}
        ev_refs = []
        for ev in ops_brief.get("evidence_refs") or []:
            ev_refs.append({
                "evidence_uid": str(ev["evidence_ref"]),
                "evidence_ref": str(ev["evidence_ref"]),
                "classification": str(ev.get("classification") or "unverified"),
                "source": str(ev.get("source") or "unknown"),
                "ref": str(ev.get("ref") or "unrecorded"),
                "commit": str(ev.get("commit") or "unrecorded"),
                "summary": str(ev.get("summary") or ""),
                "observed_at": str(ev.get("observed_at") or "unknown"),
                "last_checked": str(ev.get("last_checked") or "unknown"),
            })

        # Derive owner disposition label if resolved
        owner_disp = None
        if ux_review_state == "resolved_demo":
            disp_map = {
                "accepted_demo": "Accepted bounded scope (demo)",
                "declined_demo": "Declined acceptance (demo)",
                "block_retained": "Block retained & review closed (demo)",
                "revision_requested_demo": "Revision requested (demo)",
                "follow_on_requested": "Follow-on linked (demo)",
                "deferred": "Deferred with revisit trigger (demo)",
            }
            owner_disp = disp_map.get(ops_rev_state, ops_rev_state)

        return {
            "brief_uid": str(ops_brief["brief_uid"]),
            "code": self._brief_code(str(ops_brief["brief_uid"])),
            "title": str(ops_brief["title"]),
            "archive": bool(ops_brief.get("is_archived", False)),
            "review_state": ux_review_state,
            "ops_review_state": ops_rev_state,
            "source_state": src_state,
            "revision": int(ops_brief.get("revision") or 1),
            "verdict": self._project_verdict_obj(ops_brief),
            "owner_disposition": owner_disp,
            "last_decision_receipt_uid": ops_brief.get("last_decision_receipt_uid"),
            "linked_intent_uid": ops_brief.get("linked_intent_uid"),
            "revisit_at": ops_brief.get("revisit_at"),
            "action_label": str(next_act.get("label") or "Review & decide"),
            "next_action": str(next_act.get("reason") or next_act.get("label") or ""),
            "execution_observation": {
                "worker_uid": exec_obs.get("worker_uid"),
                "state": str(exec_obs.get("state") or "unknown"),
                "observed_at": exec_obs.get("observed_at"),
                "freshness": str(exec_obs.get("freshness") or "unknown"),
            },
            "evidence_refs": ev_refs,
            "failed_gates": list(ops_brief.get("failed_gates") or []),
            "conflicts": list(ops_brief.get("conflicts") or []),
        }

    def _project_project(self, ops_proj: dict[str, Any], prg_slugs: dict[str, str], archived_by_proj: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
        p_uid = str(ops_proj["project_uid"])
        scan_status = str(ops_proj.get("scan_status") or "scanned")
        cov_status = "unscanned_in_window" if scan_status != "scanned" else "verified_fixture"
        briefs = [self._project_brief(b) for b in ops_proj.get("briefs", [])]
        for arch_b in archived_by_proj.get(p_uid, []):
            briefs.append(self._project_brief(arch_b))
        dep = ops_proj.get("deployment") or {}
        return {
            "project_uid": p_uid,
            "name": str(ops_proj["name"]),
            "programme_uid": str(ops_proj["programme_uid"]),
            "programme_slug": prg_slugs.get(str(ops_proj["programme_uid"]), str(ops_proj["programme_uid"])),
            "phase": str(ops_proj.get("phase") or "unknown"),
            "lifecycle_state": str(ops_proj.get("phase") or "development"),
            "primary_worker_uid": ops_proj.get("primary_worker_uid"),
            "deployment": {
                "target": str(dep.get("target") or "none"),
                "status": str(dep.get("state") or "none"),
            },
            "coverage_status": cov_status,
            "updated_at": self.comp.backend.as_of_utc,
            "briefs": briefs,
        }

    def _ux_envelope(self, scope_name: Optional[str], extra: dict[str, Any]) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        return {
            "version": INTEGRATION_CONTRACT_VERSION,
            "contract_version": INTEGRATION_CONTRACT_VERSION,
            "scope": scope.ux_scope,
            "scope_meta": scope.to_ux_meta(),
            "ops_scope": scope.to_ops_dict(),
            "generated_at": self.comp.backend.as_of_utc,
            "simulated": True,
            "canonical_ops_ledger": True,
            "authority_conferred": 0,
            "dispatch_performed": False,
            **extra,
        }

    # ── UX-002 GET Projections ───────────────────────────────────────────────

    def get_portfolio(
        self,
        scope_name: Optional[str] = None,
        *,
        programme: str = "all",
        project: str = "all",
        query: str = "",
    ) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        prg_slugs = self._programme_slug_map()

        # Full scoped portfolio for authoritative counts & dropdown options
        full_all = self.comp.get_portfolio(scope.requested, view="all")
        full_index = self.comp.get_portfolio(scope.requested, view="index")
        archived_by_proj: dict[str, list[dict[str, Any]]] = {}
        for p in full_index["projects"]:
            archived_by_proj[str(p["project_uid"])] = list(p.get("briefs", []))

        filtered_ops = self.comp.get_portfolio(
            scope.requested,
            programme_uid=None if programme in ("", "all") else programme,
            project_uid=None if project in ("", "all") else project,
            query=query,
            view="all",
        )

        ux_projects = [
            self._project_project(p, prg_slugs, archived_by_proj)
            for p in filtered_ops["projects"]
        ]
        all_options = [
            {
                "project_uid": str(p["project_uid"]),
                "name": str(p["name"]),
                "programme_slug": prg_slugs.get(str(p["programme_uid"]), str(p["programme_uid"])),
                "has_attention": bool(p.get("attention_brief_count", 0) > 0),
            }
            for p in full_all["projects"]
        ]
        verified_count = sum(1 for p in full_all["projects"] if p.get("scan_status") == "scanned")
        unscanned_count = len(full_all["projects"]) - verified_count
        running_brief_count = sum(
            1
            for p in full_all["projects"]
            for b in p.get("briefs", [])
            if (b.get("execution_observation") or {}).get("state") == "reported_running"
        )
        cov = full_all["coverage"]
        return self._ux_envelope(
            scope.requested,
            {
                "programmes": [
                    {
                        "programme_uid": str(pr["programme_uid"]),
                        "slug": str(pr["slug"]),
                        "name": str(pr["name"]),
                    }
                    for pr in full_all["programmes"]
                ],
                "projects": ux_projects,
                "all_project_options": all_options,
                "attention_count": int(full_all["attention_count"]),
                "filtered_attention_count": int(filtered_ops["attention_count"]),
                "running_brief_count": running_brief_count,
                "project_count": int(full_all["total_scoped_projects"]),
                "filtered_project_count": len(ux_projects),
                "coverage": {
                    "source": str(cov.get("source") or "synthetic_ops_ledger"),
                    "generated_at": self.comp.backend.as_of_utc,
                    "age_note": "; ".join(cov.get("notes") or []),
                    "verified_projects": verified_count,
                    "stale_projects": 1 if scope.can_view_restricted or verified_count > 0 else 0,
                    "unscanned_projects": unscanned_count,
                    "total_scoped_projects": int(full_all["total_scoped_projects"]),
                    "completeness": str(cov.get("completeness") or "complete"),
                },
            },
        )

    def get_project_detail(self, scope_name: Optional[str], project_uid: str) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        ops_detail = self.comp.get_project_detail(scope.requested, project_uid)
        prg_slugs = self._programme_slug_map()
        proj = self._project_project(ops_detail["project"], prg_slugs, {})
        return self._ux_envelope(scope.requested, {"project": proj})

    def get_brief_detail(self, scope_name: Optional[str], brief_uid: str) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        ops_detail = self.comp.get_brief_detail(scope.requested, brief_uid)
        prg_slugs = self._programme_slug_map()
        proj = ops_detail["project"]
        brief = self._project_brief(ops_detail["brief"])
        orig_verdict = str(ops_detail["brief"].get("verdict") or "UNKNOWN")

        # Map intent_uid -> receipt_uid for linked follow-on receipts
        intent_receipts = {
            str(wi["intent_uid"]): str(wi["receipt_uid"])
            for wi in ops_detail.get("linked_work_intents", [])
        }
        history = [
            {
                "event_uid": str(ev["event_uid"]),
                "receipt_uid": str(ev["receipt_uid"]),
                "brief_uid": str(ev["brief_uid"]),
                "brief_code": self._brief_code(str(ev["brief_uid"])),
                "project_name": str(proj["name"]),
                "disposition": str(ev["disposition"]),
                "event_type": "reopened" if ev["disposition"] == "reopen" else "disposition",
                "disposition_label": _DISPOSITION_LABELS.get(str(ev["disposition"]), str(ev["disposition"])),
                "original_verdict_unchanged": orig_verdict,
                "note": ev.get("note") or "",
                "revisit_at": ev.get("revisit_at"),
                "linked_work_receipt_uid": intent_receipts.get(str(ev.get("linked_intent_uid") or "")),
                "recorded_at": str(ev["recorded_at_utc"]),
            }
            for ev in ops_detail.get("decision_history", [])
        ]
        return self._ux_envelope(
            scope.requested,
            {
                "project": {
                    "project_uid": str(proj["project_uid"]),
                    "name": str(proj["name"]),
                    "programme_slug": prg_slugs.get(str(proj["programme_uid"]), str(proj["programme_uid"])),
                    "primary_worker_uid": proj.get("primary_worker_uid"),
                    "deployment": proj.get("deployment"),
                },
                "brief": brief,
                "decision_history": history,
            },
        )

    def get_sessions(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        """Project canonical A2 sessions into UX-002's expected keys (Delta D1)."""
        scope = self.comp.resolve_scope(scope_name)
        ops_sess = self.comp.get_sessions(scope.requested)
        proj_names = self._project_name_map()
        meta_map = self.comp._get_session_meta_map()

        # Map linked_intent_uid -> simulated session_uid for UX-002's "Inspect session" button
        intent_to_sess = {
            str(m["linked_intent_uid"]): s_uid
            for s_uid, m in meta_map.items()
            if m.get("linked_intent_uid")
        }

        ux_demo_sessions = []
        for s in ops_sess["simulated_sessions"]:
            ux_demo_sessions.append({
                "session_uid": str(s["session_uid"]),
                "display_id": str(s.get("display_id") or s["session_uid"]),
                "brief_uid": str(s["brief_uid"]),
                "brief_code": self._brief_code(str(s["brief_uid"])),
                "project_uid": str(s["project_uid"]),
                "project_name": proj_names.get(str(s["project_uid"]), str(s["project_uid"])),
                "coder": str(s["coder"]),
                "worker_uid": str(s["worker_uid"]),
                "native_session_ref": s.get("native_session_ref"),
                "worktree_ref": str(s.get("worktree_ref") or "wt_demo"),
                "worktree_generation": int(s.get("worktree_generation") or 1),
                "permission_profile": str(s.get("permission_profile") or "standard_coding"),
                "state": str(s["state"]),
                "auth_state": "unverified" if s.get("auth_state") == "not_verified" else str(s.get("auth_state") or "unverified"),
                "revision": int(s["revision"]),
                "purpose": str(s.get("purpose") or f"Simulated demo session for {s['brief_uid']}"),
                "parent_session_uid": s.get("parent_session_uid"),
                "events": list(s.get("events") or []),
            })

        ux_discovered = []
        for obs in ops_sess["sessions"]:
            ux_discovered.append({
                "discovery_uid": f"disc_{obs['session_uid']}",
                "session_uid": str(obs["session_uid"]),
                "brief_uid": str(obs["brief_uid"]),
                "brief_code": self._brief_code(str(obs["brief_uid"])),
                "project_uid": str(obs["project_uid"]),
                "project_name": proj_names.get(str(obs["project_uid"]), str(obs["project_uid"])),
                "worker_uid": str(obs["worker_uid"]),
                "observed_at": str(obs.get("observed_at") or self.comp.backend.as_of_utc),
                "native_session_ref": obs.get("native_session_ref"),
                "reason": (
                    "Real native session ID is unavailable/unknown; resume is held rather than falling back to latest."
                    if not obs.get("native_session_ref")
                    else f"Observed real-equivalent session (native ID: {obs['native_session_ref']}); separated from simulated demo list."
                ),
            })

        fallback_sess_uid = ux_demo_sessions[0]["session_uid"] if ux_demo_sessions else ""
        ux_work_intents = []
        for wi in ops_sess.get("work_intents", []):
            p_uid = str(wi.get("project_uid") or "")
            b_uid = str(wi.get("brief_uid") or "unassigned")
            ux_work_intents.append({
                "intent_uid": str(wi["intent_uid"]),
                "receipt_uid": str(wi["receipt_uid"]),
                "brief_uid": wi.get("brief_uid"),
                "brief_code": self._brief_code(b_uid),
                "project_name": proj_names.get(p_uid, "Unassigned draft") if p_uid else "Unassigned draft",
                "proposed_coder": str(wi["coder"]),
                "proposed_worker_uid": str(wi["worker"]),
                "permission_profile": str(wi["permission_profile"]),
                "hold_reasons": [str(wi.get("hold_reason") or "Held pending independent authority.")],
                "linked_session_uid": intent_to_sess.get(str(wi["intent_uid"]), fallback_sess_uid),
            })

        return self._ux_envelope(
            scope.requested,
            {
                "sessions": ux_demo_sessions,
                "discovered_unknown_work": ux_discovered,
                "held_work_intents": ux_work_intents,
                "coders": self._coders_ux_map(),
                "simulated_mixed_into_real": False,
                "ux002_delta_note": "TULIP-DELTA-D1: compat projection from canonical A2 sessions/simulated_sessions.",
            },
        )

    def get_workers(
        self,
        scope_name: Optional[str] = None,
        *,
        profile: str = "standard_coding",
        worker: str = "auto",
    ) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        ops_w = self.comp.get_workers(
            scope.requested,
            permission_profile=profile,
            requested_worker=worker,
        )
        p04a = self.comp.get_p04a_alerts(scope.requested)
        p04a_counts: dict[str, int] = {}
        for a in p04a["alerts"]:
            if a["review_state"] == "unresolved":
                p04a_counts[a["worker_uid"]] = p04a_counts.get(a["worker_uid"], 0) + 1

        ux_workers: list[dict[str, Any]] = []
        ranked: list[dict[str, Any]] = []
        excluded: list[dict[str, Any]] = []

        for w in ops_w["workers"]:
            w_uid = str(w["worker_uid"])
            policy_ok = not bool(w.get("policy_excluded", False))
            fresh = str(w.get("freshness")) == "fresh"
            res = w.get("resources") or {}
            gpu_free = res.get("gpu_free_count")
            res_count = res.get("reservations_count") or 0
            reservations = (
                [{"label": f"{res_count} active reservation(s) held (never auto-released)"}]
                if res_count
                else []
            )
            coders_map: dict[str, dict[str, Any]] = {}
            for cid, meta in (w.get("coder_matrix") or {}).items():
                st = str(meta.get("auth_status") or "unverified")
                if st == "not_verified":
                    st = "unverified"
                coders_map[cid] = {
                    "coder": cid,
                    "installed_version": str(meta.get("installed_version") or "unknown"),
                    "auth_status": st,
                    "account_ref": meta.get("account_ref"),
                    "auth_expires_at": meta.get("auth_expires_at"),
                }

            ux_w = {
                "worker_uid": w_uid,
                "slug": str(w["slug"]),
                "name": str(w["name"]),
                "icon": str(w["flower"]),
                "policy_eligible": policy_ok,
                "policy_note": (
                    "Excluded by default owner workload policy (Rose)."
                    if not policy_ok
                    else (
                        "Stale heartbeat — capacity and auth state unknown."
                        if not fresh
                        else "Eligible synthetic host (real CLI versions unknown until qualified)."
                    )
                ),
                "freshness": "fresh_fixture" if fresh else "stale_unknown",
                "observed_at": w.get("observed_at"),
                "resources": {
                    "cpu_load_1m": (round(max(0.2, 24.0 - float(res["cpu_free_cores"])) / 8.0, 2) if res.get("cpu_free_cores") is not None else None),
                    "thermal_c": 48 if fresh else None,
                    "thermal_margin": "comfortable" if fresh else "unknown",
                    "gpu_count": 0 if w_uid == "wrk_poppy" else (gpu_free if gpu_free is not None else 1),
                    "gpu_vram_free_gb": (gpu_free * 24 if isinstance(gpu_free, int) and gpu_free > 0 else None),
                    "gpu_vram_total_gb": (gpu_free * 24 if isinstance(gpu_free, int) and gpu_free > 0 else None),
                    "quota_policy": "unknown (not inferred from CPU load)",
                },
                "reservations": reservations,
                "coders": coders_map,
                "p04a_alert_count": p04a_counts.get(w_uid, 0),
            }
            ux_workers.append(ux_w)

            rec_entry = {
                "worker_uid": w_uid,
                "slug": str(w["slug"]),
                "name": str(w["name"]),
                "icon": str(w["flower"]),
                "reasons": list((w.get("recommendation") or {}).get("why") or []),
                "constraints": list((w.get("recommendation") or {}).get("why_not") or []),
                "score": 100 if w_uid == "wrk_poppy" else (85 if not res_count else 65),
            }
            if not policy_ok or not fresh:
                excluded.append({
                    "worker_uid": w_uid,
                    "name": str(w["name"]),
                    "icon": str(w["flower"]),
                    "reason": ux_w["policy_note"],
                })
            else:
                ranked.append(rec_entry)

        ranked.sort(key=lambda c: (-c["score"], c["name"]))
        if worker != "auto":
            chosen = next((c for c in ranked if c["worker_uid"] == worker), None)
            if chosen is None:
                raw_w = next((x for x in ux_workers if x["worker_uid"] == worker), None)
                chosen = (
                    {
                        "worker_uid": raw_w["worker_uid"],
                        "slug": raw_w["slug"],
                        "name": raw_w["name"],
                        "icon": raw_w["icon"],
                        "reasons": [],
                        "constraints": [raw_w["policy_note"]],
                        "score": 0,
                    }
                    if raw_w
                    else ranked[0]
                )
            note = "Explicit host selected — validated via CoderAdapterPlanner; no reservation or dispatch performed."
        else:
            chosen = ranked[0]
            note = "Auto recommendation from CoderAdapterPlanner + OPS ledger — does NOT reserve resources or grant authority."

        return self._ux_envelope(
            scope.requested,
            {
                "workers": ux_workers,
                "coders": self._coders_ux_map(),
                "recommendation": {
                    "recommended": chosen,
                    "ranked_eligible": ranked,
                    "excluded": excluded,
                    "note": note,
                    "reservation_implied": False,
                    "authority_conferred": 0,
                },
                "planner_recommendation": ops_w.get("planner_recommendation"),
            },
        )

    def get_decisions(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        ops_dec = self.comp.get_decisions(scope.requested)
        proj_names = self._project_name_map()
        snaps = self.comp.ledger.get_evidence_snapshots()
        intent_receipts = {
            str(wi["intent_uid"]): str(wi["receipt_uid"])
            for wi in ops_dec.get("work_intents", [])
        }
        items = []
        for ev in reversed(ops_dec["decisions"]):
            snap = snaps.get(str(ev["evidence_ref"])) or {}
            items.append({
                "event_uid": str(ev["event_uid"]),
                "receipt_uid": str(ev["receipt_uid"]),
                "brief_uid": str(ev["brief_uid"]),
                "brief_code": self._brief_code(str(ev["brief_uid"])),
                "project_name": proj_names.get(str(ev["project_uid"]), str(ev["project_uid"])),
                "disposition": str(ev["disposition"]),
                "event_type": "reopened" if ev["disposition"] == "reopen" else "disposition",
                "disposition_label": _DISPOSITION_LABELS.get(str(ev["disposition"]), str(ev["disposition"])),
                "original_verdict_unchanged": str(snap.get("scientific_verdict") or "UNKNOWN"),
                "note": ev.get("note") or "",
                "revisit_at": ev.get("revisit_at"),
                "linked_work_receipt_uid": intent_receipts.get(str(ev.get("linked_intent_uid") or "")),
                "recorded_at": str(ev["recorded_at_utc"]),
            })
        return self._ux_envelope(
            scope.requested,
            {
                "decisions": items,
                "total_events": len(items),
            },
        )

    def get_ideas(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        data = self.comp.get_ideas(scope.requested)
        return self._ux_envelope(scope.requested, {"ideas": data["ideas"]})

    def get_research(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        w9 = self.comp.backend.handle_get_w9_research(scope.ops_scope)
        notebooks = []
        for inv in w9.get("investigations", []):
            contribs = inv.get("contributions") or []
            notebooks.append({
                "investigation_uid": str(inv["investigation_uid"]),
                "title": str(inv.get("working_title") or inv["investigation_uid"]),
                "project_name": str(inv.get("programme_uid") or "research"),
                "updated_at": self.comp.backend.as_of_utc,
                "hypotheses": [str(inv.get("question") or "")],
                "contradictions": [str(c.get("claim_summary") or "") for c in contribs if c.get("claim_summary")],
                "missing_evidence": [f"Scientific status: {inv.get('scientific_status', 'unknown')}"],
                "related_unmerged": [],
            })
        return self._ux_envelope(scope.requested, {"notebooks": notebooks})

    def get_p04a_alerts(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        data = self.comp.get_p04a_alerts(scope.requested)
        return self._ux_envelope(
            scope.requested,
            {
                "alerts": data["alerts"],
                "unresolved_count": data["unresolved_count"],
                "coverage_summary": data["coverage_summary"],
            },
        )

    def get_incoming(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.comp.resolve_scope(scope_name)
        handoffs = [
            {
                "handoff_uid": "ho_synth_rialu_001",
                "title": "Follow-on verification draft for Rialú W9 offline integration",
                "project_uid": "prj_rialu_001",
                "project_name": "Rialú",
                "brief_uid": "brf_rialu_w9_001",
                "suggested_brief_code": "RIALU-W12-FOLLOWON-DRAFT",
                "source_conversation_ref": "chat:synth-handoff-2027-01-02-01",
                "instruction": "Verify offline integration receipts and preserve v1 migration invariants; stop for owner review.",
                "suggested_coder": "agy",
                "suggested_worker": "wrk_poppy",
                "permission_profile": "read_only_review",
                "source_evidence_refs": ["evd_rialu_w9_report"],
                "access_classification": "public_safe",
                "programme_uid": "prg_infra",
            },
            {
                "handoff_uid": "ho_synth_unassigned_002",
                "title": "Exploratory note — no repository required yet",
                "project_uid": None,
                "project_name": None,
                "brief_uid": None,
                "suggested_brief_code": "EXPLORATORY-DRAFT-001",
                "source_conversation_ref": "chat:synth-handoff-2027-01-02-02",
                "instruction": "Capture research question as a held work draft without creating a repository or worktree.",
                "suggested_coder": "auto",
                "suggested_worker": "auto",
                "permission_profile": "read_only_review",
                "source_evidence_refs": [],
                "access_classification": "public_safe",
                "programme_uid": "prg_aire",
            },
        ]
        if scope.can_view_restricted:
            handoffs.append({
                "handoff_uid": "ho_synth_canary_003",
                "title": "Restricted Canary Handoff (CANARY-RESTRICTED-OPS-PREVIEW-991)",
                "project_uid": "prj_canary_restricted_001",
                "project_name": "Restricted Canary Project (CANARY-RESTRICTED-OPS-PREVIEW-991)",
                "brief_uid": "brf_canary_restricted_001",
                "suggested_brief_code": "CANARY-HANDOFF-001",
                "source_conversation_ref": "chat:synth-canary-003",
                "instruction": "Owner-only restricted canary handoff draft.",
                "suggested_coder": "auto",
                "suggested_worker": "auto",
                "permission_profile": "read_only_review",
                "source_evidence_refs": [],
                "access_classification": "restricted",
                "programme_uid": "prg_restricted_canary",
            })
        visible = [
            h for h in handoffs
            if scope.allows_classification(h["access_classification"])
            and scope.allows_programme(h["programme_uid"])
        ]
        return self._ux_envelope(scope.requested, {"handoffs": visible})

    def get_export(self, scope_name: Optional[str], fmt: str = "json") -> tuple[str, str]:
        scope = self.comp.resolve_scope(scope_name)
        port = self.get_portfolio(scope.requested)
        decs = self.get_decisions(scope.requested)
        res = self.get_research(scope.requested)
        ideas = self.get_ideas(scope.requested)
        bundle = {
            "version": INTEGRATION_CONTRACT_VERSION,
            "scope": scope.ux_scope,
            "ops_scope": scope.to_ops_dict(),
            "exported_at": utc_now(),
            "simulated": True,
            "canonical_ops_ledger": True,
            "authority_conferred": 0,
            "attention_count": port["attention_count"],
            "project_count": port["project_count"],
            "decisions": decs["decisions"],
            "research_notebooks": res["notebooks"],
            "ideas": ideas["ideas"],
        }
        if fmt == "md":
            lines = [
                f"# Rialú Wave 12 Scoped Preview Export ({scope.ux_scope})",
                "",
                f"- Contract: `{INTEGRATION_CONTRACT_VERSION}` (single OPS SQLite ledger, `authority_conferred = 0`)",
                f"- Scoped projects: {bundle['project_count']}",
                f"- Unresolved brief actions: {bundle['attention_count']}",
                "",
                "## Recorded Demo Decision Events",
            ]
            if not decs["decisions"]:
                lines.append("- None recorded yet.")
            for d in decs["decisions"]:
                lines.append(f"- `{d['receipt_uid']}` · {d['brief_code']} · **{d['disposition']}** · {d['note'] or 'No note'}")
            return "text/markdown; charset=utf-8", "\n".join(lines) + "\n"
        return "application/json; charset=utf-8", json.dumps(bundle, indent=2, ensure_ascii=False)

    # ── UX-002 POST Translations (100% backed by OpsIntegrationComposition) ──

    def post_review_intent(self, scope_name: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        scope = self.comp.resolve_scope(scope_name)
        adapted = dict(body)
        # Delta D4: normalize UX-002 date-only revisit_at ("2027-01-08") -> strict ISO-8601 UTC
        revisit = adapted.get("revisit_at")
        if isinstance(revisit, str) and _DATE_ONLY_RE.match(revisit.strip()):
            adapted["revisit_at"] = revisit.strip() + "T00:00:00Z"

        # If UX-002 passed empty evidence_ref (e.g. brief without report), bind first reconciled ref if present
        if not adapted.get("evidence_ref") and adapted.get("brief_uid"):
            try:
                detail = self.comp.get_brief_detail(scope.requested, str(adapted["brief_uid"]))
                evs = detail["brief"].get("evidence_refs") or []
                if evs:
                    adapted["evidence_ref"] = evs[0]["evidence_ref"]
            except Exception:
                pass

        code, resp = self.comp.post_review_intent(scope.requested, adapted)
        if code in (200, 201):
            disp = str(resp.get("disposition") or adapted.get("disposition") or "")
            resp["decision_event"] = {
                "receipt_uid": resp.get("receipt_uid"),
                "brief_uid": resp.get("brief_uid"),
                "disposition": disp,
                "disposition_label": _DISPOSITION_LABELS.get(disp, disp),
                "revisit_at": resp.get("revisit_at"),
                "linked_intent_uid": resp.get("linked_intent_uid"),
            }
        return code, resp

    def post_work_intent(self, scope_name: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        scope = self.comp.resolve_scope(scope_name)
        # Delta D5: translate UX-002 `resolve_brief_follow_on=True` into atomic A3 `POST /review-intents`!
        if body.get("resolve_brief_follow_on") and body.get("brief_uid"):
            brief_uid = str(body["brief_uid"])
            detail = self.comp.get_brief_detail(scope.requested, brief_uid)
            evs = detail["brief"].get("evidence_refs") or []
            src_evs = body.get("source_evidence_refs") or []
            ev_ref = (src_evs[0] if src_evs else None) or (evs[0]["evidence_ref"] if evs else "")
            exp_rev = body.get("expected_revision") or detail["brief"]["revision"]

            review_body = {
                "request_uid": body.get("request_uid"),
                "brief_uid": brief_uid,
                "expected_revision": exp_rev,
                "evidence_ref": ev_ref,
                "disposition": "follow_on",
                "note": str(body.get("instruction") or "Follow-on work staged from UX-002 drawer."),
                "follow_on_intent": {
                    "instruction": str(body.get("instruction") or "").strip(),
                    "coder": str(body.get("coder") or "auto"),
                    "worker": str(body.get("worker") or "auto"),
                    "permission_profile": str(body.get("permission_profile") or "standard_coding"),
                },
            }
            code, resp = self.comp.post_review_intent(scope.requested, review_body)
            if code in (200, 201):
                chosen_coder = str(body.get("coder") or "auto")
                if chosen_coder == "auto":
                    chosen_coder = "agy"
                chosen_worker = str(body.get("worker") or "auto")
                if chosen_worker == "auto":
                    chosen_worker = "wrk_poppy"
                proj_uid = str(detail["project"]["project_uid"])
                proj_raw = self.comp.backend._find_project_raw(proj_uid)
                prg_uid = str(proj_raw["programme_uid"]) if proj_raw else "prg_infra"
                demo_sess = self.comp._create_held_simulated_session_in_db(
                    brief_uid=brief_uid,
                    project_uid=proj_uid,
                    programme_uid=prg_uid,
                    worker_uid=chosen_worker,
                    coder=chosen_coder,
                    permission_profile=str(body.get("permission_profile") or "standard_coding"),
                    purpose=str(body.get("instruction") or f"Follow-on for {brief_uid}"),
                    access_classification=str(detail["brief"].get("access_classification") or "public_safe"),
                    linked_intent_uid=resp.get("linked_intent_uid"),
                )
                resp["demo_session"] = demo_sess
                resp["intent_uid"] = resp.get("linked_intent_uid")
                resp["receipt_uid"] = resp.get("linked_intent_receipt_uid") or resp.get("receipt_uid")
                resp["review_receipt_uid"] = resp.get("receipt_uid")
                resp["atomic_a3_follow_on"] = True
            return code, resp

        return self.comp.post_work_intent(
            scope.requested,
            body,
            stage_simulated_session=True,
        )

    def post_session_intent(self, scope_name: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return self.comp.post_session_intent(
            scope_name,
            body,
            execute_fake_event_on_verified_resume=False,
        )

    def post_auth_intent(self, scope_name: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return self.comp.post_auth_intent(scope_name, body)

    def post_complete_turn(self, scope_name: Optional[str], session_uid: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        scenario = str(body.get("scenario") or "turn_completed").strip()
        instr = str(body.get("instruction") or "Complete bounded synthetic turn via FakeBinaryExecutor.").strip()
        res = self.comp.run_fake_executor_event(
            scope_name,
            session_uid,
            instruction=instr,
            scenario=scenario,
        )
        return 200, res
