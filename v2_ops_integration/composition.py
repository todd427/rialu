"""
v2_ops_integration/composition.py — Single canonical offline composition of
W9 workspace bridge, OPS-001 disposable SQLite ledger, CODER-001 fake headless
adapters, and Iris read-model provider seam (`ops-preview/0.1`).

INVARIANTS:
- ONE disposable SQLite ledger (`OpsPreviewLedger` + additive `ops_integ_*`
  tables inside the exact same disposable temp DB). ZERO duplicate JSON store!
- ZERO v1 runtime mounts, ZERO v1/v2 schema migration changes.
- Real `v2_coder_preview` planner, `WorkerAuthStateMachine`, `Redactor`,
  `StreamEventParser`, and sandbox-only allowlisted `FakeBinaryExecutor`.
- Consistent HTTP semantics:
  - 403 on denied scientific acceptance, scope/IDOR violation, policy exclusion,
    or client authority escalation.
  - 400 on malformed JSON, invalid enums/timestamps, missing required fields,
    or secret hygiene violations.
  - 409 on optimistic CAS revision mismatch or idempotency payload conflict.
  - 404 on unknown non-restricted resource.
- A1 reopen append-only event, A2 distinct `sessions` vs `simulated_sessions`,
  A3 atomic follow-on linked intent + rollback on fault.
- `authority_conferred = 0`, `dispatch_performed = False` across every path.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import threading
from typing import Any, Callable, Optional

from v2_ops_integration.coder_bridge import CoderAdapterBridge
from v2_ops_integration.read_model_seam import (
    DefaultSyntheticOpsReadModelProvider,
    PortfolioReadModelProvider,
)
from v2_ops_integration.scope import (
    INTEGRATION_CONTRACT_VERSION,
    IntegrationScope,
    reject_client_authority_escalation,
    resolve_integration_scope,
)
from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    FIRSTLIGHT_BY_UID,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewNotFoundError,
    OpsPreviewValidationError,
    assert_no_secrets,
    canonical_json,
    new_preview_uid,
    utc_now,
    validate_uid,
)
from v2_ops_preview.ledger import init_disposable_ops_preview_db

INTEGRATION_ADDITIVE_DDL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS ops_integ_meta (
        meta_key        TEXT PRIMARY KEY,
        meta_value      TEXT NOT NULL,
        updated_at_utc  TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_integ_worker_auth (
        worker_uid      TEXT NOT NULL,
        coder           TEXT NOT NULL,
        auth_status     TEXT NOT NULL,
        account_ref     TEXT,
        auth_method     TEXT,
        auth_expires_at TEXT,
        last_reason     TEXT,
        revision        INTEGER NOT NULL DEFAULT 1,
        updated_at_utc  TEXT NOT NULL,
        PRIMARY KEY (worker_uid, coder)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_integ_fake_events (
        event_seq       INTEGER PRIMARY KEY AUTOINCREMENT,
        event_uid       TEXT NOT NULL UNIQUE,
        session_uid     TEXT NOT NULL,
        attempt_uid     TEXT,
        kind            TEXT NOT NULL,
        message         TEXT NOT NULL,
        payload_json    TEXT NOT NULL,
        observed_at_utc TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_integ_session_meta (
        session_uid         TEXT PRIMARY KEY,
        display_id          TEXT NOT NULL,
        purpose             TEXT NOT NULL,
        permission_profile  TEXT NOT NULL,
        parent_session_uid  TEXT,
        linked_intent_uid   TEXT,
        created_at_utc      TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_integ_ideas (
        idea_uid                TEXT PRIMARY KEY,
        programme_uid           TEXT NOT NULL,
        project_uid             TEXT,
        title                   TEXT NOT NULL,
        sentence                TEXT NOT NULL,
        status                  TEXT NOT NULL DEFAULT 'active',
        defer_reason            TEXT,
        access_classification   TEXT NOT NULL DEFAULT 'public_safe',
        created_at_utc          TEXT NOT NULL,
        updated_at_utc          TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_integ_p04a_reviews (
        finding_uid     TEXT PRIMARY KEY,
        review_state    TEXT NOT NULL DEFAULT 'unresolved',
        expected_until  TEXT,
        updated_at_utc  TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_integ_fake_ev_sess ON ops_integ_fake_events(session_uid, event_seq)",
)


class OpsIntegrationComposition:
    """Single canonical Wave 12 offline composition backed by ONE SQLite ledger."""

    def __init__(
        self,
        db_path: Path,
        *,
        coverage_mode: str = "default",
        read_model_provider: Optional[PortfolioReadModelProvider] = None,
        fixture_bundle: Optional[dict[str, Any]] = None,
        reuse_existing_db: bool = False,
        sandbox_root: Optional[Path] = None,
    ) -> None:
        self.db_path = Path(db_path).resolve()
        self.coverage_mode = coverage_mode
        self.read_model_provider: PortfolioReadModelProvider = (
            read_model_provider
            if read_model_provider is not None
            else DefaultSyntheticOpsReadModelProvider(coverage_mode=coverage_mode)
        )
        self._lock = threading.RLock()
        self._fixture_bundle = (
            copy.deepcopy(fixture_bundle)
            if fixture_bundle is not None
            else self.read_model_provider.build_fixture_bundle(coverage_mode=coverage_mode)
        )
        if not reuse_existing_db:
            init_disposable_ops_preview_db(self.db_path, self._fixture_bundle, _already_created=True)

        self.backend = OpsPreviewBackend(
            self.db_path,
            fixture_bundle=self._fixture_bundle,
            coverage_mode=coverage_mode,
        )
        self.ledger = self.backend.ledger
        self.coder_bridge = CoderAdapterBridge(sandbox_root=sandbox_root)

        self._init_integration_tables(seed_if_empty=True)
        self._hydrate_coder_auth()

    def close(self) -> None:
        self.coder_bridge.close()

    # ── Additive Integration Tables Inside the SAME Disposable SQLite DB ─────

    def _init_integration_tables(self, *, seed_if_empty: bool = True) -> None:
        now = utc_now()
        with self.ledger.write_transaction() as conn:
            for ddl in INTEGRATION_ADDITIVE_DDL:
                conn.execute(ddl)

            if not seed_if_empty:
                return

            conn.execute(
                """
                INSERT OR IGNORE INTO ops_integ_meta (meta_key, meta_value, updated_at_utc)
                VALUES ('active_preview_scope', 'owner_preview', ?)
                """,
                (now,),
            )

            # Seed worker-coder auth rows from OPS fixture workers (idempotent across restart)
            for w in self._fixture_bundle.get("workers", []):
                w_uid = str(w["worker_uid"])
                for coder, meta in (w.get("coder_matrix") or {}).items():
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO ops_integ_worker_auth (
                            worker_uid, coder, auth_status, account_ref, auth_method,
                            auth_expires_at, last_reason, revision, updated_at_utc
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                        """,
                        (
                            w_uid,
                            str(coder),
                            str(meta.get("auth_status") or "unverified"),
                            meta.get("account_ref"),
                            "provider_account" if meta.get("auth_status") == "verified_demo" else None,
                            "2027-01-02T12:00:00Z" if meta.get("auth_status") == "verified_demo" else None,
                            "SEEDED_FROM_OPS_FIXTURE",
                            now,
                        ),
                    )

            # Seed session display metadata & initial seed events for simulated sessions
            for idx, s in enumerate(self._fixture_bundle.get("sessions", []), start=1):
                s_uid = str(s["session_uid"])
                disp_id = f"SES-{idx:03d}"
                purpose = (
                    f"Simulated offline session for {s['brief_uid']} on {s['worker_uid']} ({s['coder']})."
                    if s.get("is_simulated")
                    else f"Observed existing work for {s['brief_uid']} (real native ID {'attested' if s.get('native_session_ref') else 'unknown'})."
                )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ops_integ_session_meta (
                        session_uid, display_id, purpose, permission_profile,
                        parent_session_uid, linked_intent_uid, created_at_utc
                    ) VALUES (?, ?, ?, 'standard_coding', NULL, NULL, ?)
                    """,
                    (s_uid, disp_id, purpose, now),
                )
                if s.get("is_simulated"):
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO ops_integ_fake_events (
                            event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                        ) VALUES (?, ?, NULL, 'session_seeded', ?, ?, ?)
                        """,
                        (
                            f"ev_seed_{s_uid}",
                            s_uid,
                            f"Seeded simulated session {disp_id} ({s['coder']} on {s['worker_uid']}); no real process started.",
                            canonical_json({"source": "ops_preview_fixture", "authority_conferred": 0}),
                            str(s.get("observed_at") or now),
                        ),
                    )

            # Seed W9 ideas into ops_integ_ideas (idempotent across restart)
            w9 = self._fixture_bundle.get("w9_read_models", {})
            for idea in w9.get("ideas", []):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ops_integ_ideas (
                        idea_uid, programme_uid, project_uid, title, sentence,
                        status, defer_reason, access_classification, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, NULL, ?, ?, 'active', NULL, ?, ?, ?)
                    """,
                    (
                        str(idea["idea_uid"]),
                        str(idea.get("programme_uid") or "prg_aire"),
                        str(idea.get("title") or ""),
                        str(idea.get("idea_sentence") or idea.get("title") or ""),
                        str(idea.get("access_classification") or "public_safe"),
                        now,
                        now,
                    ),
                )
            for df in w9.get("deferred_items", []):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ops_integ_ideas (
                        idea_uid, programme_uid, project_uid, title, sentence,
                        status, defer_reason, access_classification, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, NULL, ?, ?, 'deferred', ?, ?, ?, ?)
                    """,
                    (
                        str(df["idea_uid"]),
                        str(df.get("programme_uid") or "prg_infra"),
                        str(df.get("title") or ""),
                        str(df.get("title") or ""),
                        str(df.get("reason") or "Deferred"),
                        str(df.get("access_classification") or "public_safe"),
                        now,
                        now,
                    ),
                )

            # Seed W9 P04a review states (observation-only, never cleanup)
            for finding in w9.get("p04a_findings", []):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ops_integ_p04a_reviews (
                        finding_uid, review_state, expected_until, updated_at_utc
                    ) VALUES (?, 'unresolved', NULL, ?)
                    """,
                    (str(finding["finding_uid"]), now),
                )

    def _hydrate_coder_auth(self) -> None:
        with self.ledger.read_connection() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM ops_integ_worker_auth").fetchall()]
        self.coder_bridge.sync_auth_from_rows(rows)

    def _load_persisted_auth_map(self) -> dict[tuple[str, str], dict[str, Any]]:
        with self.ledger.read_connection() as conn:
            rows = conn.execute("SELECT * FROM ops_integ_worker_auth").fetchall()
            return {(str(r["worker_uid"]), str(r["coder"])): dict(r) for r in rows}

    def get_active_preview_scope_name(self) -> str:
        with self.ledger.read_connection() as conn:
            row = conn.execute(
                "SELECT meta_value FROM ops_integ_meta WHERE meta_key = 'active_preview_scope'"
            ).fetchone()
            return str(row["meta_value"]) if row else "owner_preview"

    def set_active_preview_scope_name(self, scope_name: str) -> IntegrationScope:
        scope = resolve_integration_scope(scope_name)
        now = utc_now()
        with self.ledger.write_transaction() as conn:
            conn.execute(
                """
                INSERT INTO ops_integ_meta (meta_key, meta_value, updated_at_utc)
                VALUES ('active_preview_scope', ?, ?)
                ON CONFLICT(meta_key) DO UPDATE SET meta_value = excluded.meta_value, updated_at_utc = excluded.updated_at_utc
                """,
                (scope.ux_scope, now),
            )
        return scope

    def reset_disposable_ledger(self) -> None:
        """Reset ONLY this disposable SQLite DB to fresh synthetic fixture state."""
        with self._lock:
            with self.ledger.write_transaction() as conn:
                tables = (
                    "ops_preview_decision_events",
                    "ops_preview_work_intents",
                    "ops_preview_drafts",
                    "ops_preview_session_intents",
                    "ops_preview_auth_intents",
                    "ops_preview_idempotency",
                    "ops_preview_corrections",
                    "ops_preview_audit_log",
                    "ops_preview_brief_state",
                    "ops_preview_sessions",
                    "ops_preview_evidence_snapshots",
                    "ops_integ_meta",
                    "ops_integ_worker_auth",
                    "ops_integ_fake_events",
                    "ops_integ_session_meta",
                    "ops_integ_ideas",
                    "ops_integ_p04a_reviews",
                )
                for tbl in tables:
                    conn.execute(f"DELETE FROM {tbl}")
            init_disposable_ops_preview_db(self.db_path, self._fixture_bundle, _already_created=True)
            self._init_integration_tables(seed_if_empty=True)
            self._hydrate_coder_auth()

    # ── Scope Normalization Helpers ──────────────────────────────────────────

    def resolve_scope(self, scope_name: Optional[str]) -> IntegrationScope:
        if scope_name is None:
            scope_name = self.get_active_preview_scope_name()
        return resolve_integration_scope(scope_name)

    def _enrich_envelope_scope(self, payload: dict[str, Any], scope: IntegrationScope) -> dict[str, Any]:
        out = dict(payload)
        out["scope"] = scope.to_ops_dict()
        out["contract_version"] = INTEGRATION_CONTRACT_VERSION
        out["authority_conferred"] = 0
        out["dispatch_performed"] = False
        out["non_authoritative"] = True
        out["synthetic_only"] = True
        return out

    # ── Canonical OPS `ops-preview/0.1` GET Endpoints ────────────────────────

    def get_health(self) -> dict[str, Any]:
        return {
            "contract_version": INTEGRATION_CONTRACT_VERSION,
            "service": "v2_ops_integration",
            "storage_engine": "ops_preview_sqlite_single_ledger",
            "duplicate_json_store": False,
            "non_authoritative": True,
            "synthetic_only": True,
            "authority_conferred": 0,
            "dispatch_performed": False,
            "coverage_mode": self.coverage_mode,
            "coder_manifest_sha256": self.coder_bridge.registry.manifest_sha256,
            "fake_executor_spawn_count": self.coder_bridge.executor.spawn_count,
            "read_model_provider": self.read_model_provider.get_source_provenance(),
        }

    def get_read_model_seam(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        return self.read_model_provider.get_system_read_model_contract(scope)

    def get_portfolio(
        self,
        scope_name: Optional[str] = None,
        *,
        programme_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        query: str = "",
        view: str = "all",
        as_of_utc: Optional[str] = None,
    ) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        # Allow programme slug lookup cleanly (e.g. "aire" -> "prg_aire")
        resolved_prg = programme_uid
        if resolved_prg and resolved_prg != "all":
            for prg in self._fixture_bundle.get("programmes", []):
                if prg["slug"] == resolved_prg:
                    resolved_prg = str(prg["programme_uid"])
                    break
        data = self.backend.handle_get_portfolio(
            scope.ops_scope,
            programme_uid=resolved_prg,
            project_uid=project_uid,
            query=query,
            view=view,
            as_of_utc=as_of_utc,
        )
        return self._enrich_envelope_scope(data, scope)

    def get_project_detail(self, scope_name: Optional[str], project_uid: str) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_project_detail(scope.ops_scope, project_uid)
        return self._enrich_envelope_scope(data, scope)

    def get_brief_detail(self, scope_name: Optional[str], brief_uid: str) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_brief_detail(scope.ops_scope, brief_uid)
        return self._enrich_envelope_scope(data, scope)

    def get_session_events(self, session_uid: str) -> list[dict[str, Any]]:
        with self.ledger.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT event_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                FROM ops_integ_fake_events
                WHERE session_uid = ?
                ORDER BY event_seq ASC
                """,
                (session_uid,),
            ).fetchall()
            return [
                {
                    "event_uid": str(r["event_uid"]),
                    "attempt_uid": r["attempt_uid"],
                    "kind": str(r["kind"]),
                    "message": str(r["message"]),
                    "payload": json.loads(r["payload_json"]),
                    "at": str(r["observed_at_utc"]),
                }
                for r in rows
            ]

    def _get_session_meta_map(self) -> dict[str, dict[str, Any]]:
        with self.ledger.read_connection() as conn:
            rows = conn.execute("SELECT * FROM ops_integ_session_meta").fetchall()
            return {str(r["session_uid"]): dict(r) for r in rows}

    def get_sessions(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        """Canonical A2 GET /sessions: observed `sessions` strictly separated from `simulated_sessions`."""
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_sessions(scope.ops_scope)
        auth_map = self._load_persisted_auth_map()
        meta_map = self._get_session_meta_map()

        def _enrich(sess_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
            enriched: list[dict[str, Any]] = []
            for s in sess_list:
                item = dict(s)
                pa = auth_map.get((str(s["worker_uid"]), str(s["coder"])))
                if pa is not None:
                    item["auth_state"] = str(pa["auth_status"])
                m = meta_map.get(str(s["session_uid"]))
                if m is not None:
                    item["display_id"] = str(m["display_id"])
                    item["purpose"] = str(m["purpose"])
                    item["permission_profile"] = str(m["permission_profile"])
                    item["parent_session_uid"] = m["parent_session_uid"]
                    item["linked_intent_uid"] = m["linked_intent_uid"]
                item["events"] = self.get_session_events(str(s["session_uid"]))
                enriched.append(item)
            return enriched

        data["sessions"] = _enrich(data["sessions"])
        data["simulated_sessions"] = _enrich(data["simulated_sessions"])
        data["simulated_mixed_into_real"] = False
        data["coder_manifests"] = self.coder_bridge.manifests_dict()
        data["work_intents"] = self.ledger.list_work_intents(
            allowed_classifications=scope.allowed_classifications,
            allowed_programmes=scope.allowed_programme_uids,
            caller_actor_id=scope.actor_id,
        )
        return self._enrich_envelope_scope(data, scope)

    def get_workers(
        self,
        scope_name: Optional[str] = None,
        *,
        permission_profile: str = "standard_coding",
        requested_worker: str = "auto",
        requested_coder: str = "auto",
    ) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_workers(scope.ops_scope)
        auth_map = self._load_persisted_auth_map()

        for w in data["workers"]:
            w_uid = str(w["worker_uid"])
            cmatrix = w.get("coder_matrix") or {}
            for coder, meta in cmatrix.items():
                pa = auth_map.get((w_uid, str(coder)))
                if pa is not None:
                    meta["auth_status"] = str(pa["auth_status"])
                    meta["account_ref"] = pa["account_ref"]
                    meta["auth_method"] = pa["auth_method"]
                    meta["auth_expires_at"] = pa["auth_expires_at"]

        profile = permission_profile if permission_profile in {"read_only_review", "standard_coding"} else "standard_coding"
        plan_dec = self.coder_bridge.plan_work(
            request_uid="preview-worker-recommendation",
            instruction="Preview placement evaluation only; no launch.",
            coder=requested_coder if requested_coder in {"auto", "agy", "codex", "claude", "mcode"} else "auto",
            worker=requested_worker if requested_worker in {"auto", *FIRSTLIGHT_BY_UID.keys()} else "auto",
            operation="start",
            permission_profile=profile,
            worktree_ref="wt-preview-eval",
            ops_workers=data["workers"],
            persisted_auth=auth_map,
        )
        data["coder_manifests"] = self.coder_bridge.manifests_dict()
        data["planner_recommendation"] = {
            "eligible": plan_dec.eligible,
            "selected_coder": plan_dec.selected_coder,
            "selected_worker_uid": plan_dec.selected_worker_uid,
            "selection_mode": plan_dec.selection_mode,
            "exclusions": [e.to_dict() for e in plan_dec.exclusions],
            "hold_reasons": [h.to_dict() if hasattr(h, "to_dict") else str(h) for h in plan_dec.hold_reasons],
            "reservation_implied": False,
            "authority_conferred": 0,
            "dispatch_performed": False,
        }
        return self._enrich_envelope_scope(data, scope)

    def get_decisions(
        self,
        scope_name: Optional[str] = None,
        *,
        brief_uid: Optional[str] = None,
        project_uid: Optional[str] = None,
        disposition: Optional[str] = None,
    ) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_decisions(
            scope.ops_scope,
            brief_uid=brief_uid,
            project_uid=project_uid,
            disposition=disposition,
        )
        return self._enrich_envelope_scope(data, scope)

    def get_decisions_export(
        self,
        scope_name: Optional[str] = None,
        *,
        brief_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_decisions_export(scope.ops_scope, brief_uid=brief_uid)
        return self._enrich_envelope_scope(data, scope)

    def get_receipt(self, scope_name: Optional[str], receipt_uid: str) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        data = self.backend.handle_get_receipt(scope.ops_scope, receipt_uid)
        return self._enrich_envelope_scope(data, scope)

    # ── Canonical OPS `ops-preview/0.1` POST / Mutation Endpoints ────────────

    def post_review_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
        *,
        fault_injector: Optional[Callable[[str], None]] = None,
    ) -> tuple[int, dict[str, Any]]:
        scope = self.resolve_scope(scope_name)
        reject_client_authority_escalation(body)
        code, resp = self.backend.handle_post_review_intent(
            scope.ops_scope,
            body,
            fault_injector=fault_injector,
        )
        return code, self._enrich_envelope_scope(resp, scope)

    def _create_held_simulated_session_in_db(
        self,
        *,
        brief_uid: str,
        project_uid: str,
        programme_uid: str,
        worker_uid: str,
        coder: str,
        permission_profile: str,
        purpose: str,
        access_classification: str,
        parent_session_uid: Optional[str] = None,
        linked_intent_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        """Insert a held simulated session (`is_simulated=1`) into the ONE SQLite ledger."""
        now = utc_now()
        auth_map = self._load_persisted_auth_map()
        pa = auth_map.get((worker_uid, coder))
        auth_state = str(pa["auth_status"]) if pa else "unverified"
        if auth_state == "not_verified":
            auth_state = "unverified"
        initial_state = "ready_demo" if auth_state == "verified_demo" else "auth_required"
        session_uid = new_preview_uid("ses_demo")
        native_ref = f"demo-{coder}-{session_uid[-8:]}"
        worktree_ref = f"wt_demo_{project_uid}_{session_uid[-6:]}"

        with self.ledger.write_transaction() as conn:
            cnt = int(conn.execute("SELECT COUNT(*) FROM ops_preview_sessions").fetchone()[0]) + 1
            display_id = f"SES-{cnt:03d}"
            caps = (
                ["pause_at_checkpoint", "cancel", "handoff"]
                if coder == "mcode"
                else ["resume", "queue_followup", "pause_at_checkpoint", "cancel", "handoff"]
            )
            conn.execute(
                """
                INSERT INTO ops_preview_sessions (
                    session_uid, is_simulated, brief_uid, project_uid, programme_uid,
                    worker_uid, coder, model, native_session_ref, worktree_ref,
                    worktree_generation, state, revision, observed_at, source,
                    capabilities_json, auth_state, access_classification
                ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 1, ?, 'ops_integration_demo_staged', ?, ?, ?)
                """,
                (
                    session_uid,
                    brief_uid,
                    project_uid,
                    programme_uid,
                    worker_uid,
                    coder,
                    f"demo-{coder}-model-1",
                    native_ref,
                    worktree_ref,
                    initial_state,
                    now,
                    canonical_json(caps),
                    auth_state,
                    access_classification,
                ),
            )
            conn.execute(
                """
                INSERT INTO ops_integ_session_meta (
                    session_uid, display_id, purpose, permission_profile,
                    parent_session_uid, linked_intent_uid, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_uid,
                    display_id,
                    purpose,
                    permission_profile,
                    parent_session_uid,
                    linked_intent_uid,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO ops_integ_fake_events (
                    event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                ) VALUES (?, ?, NULL, 'session_staged_held', ?, ?, ?)
                """,
                (
                    new_preview_uid("ev"),
                    session_uid,
                    f"Staged held simulated session {display_id} ({coder} on {worker_uid}); authority_conferred=0, dispatch_performed=false.",
                    canonical_json({
                        "linked_intent_uid": linked_intent_uid,
                        "parent_session_uid": parent_session_uid,
                        "authority_conferred": 0,
                        "dispatch_performed": False,
                    }),
                    now,
                ),
            )
        return {
            "session_uid": session_uid,
            "display_id": display_id,
            "brief_uid": brief_uid,
            "project_uid": project_uid,
            "programme_uid": programme_uid,
            "worker_uid": worker_uid,
            "coder": coder,
            "native_session_ref": native_ref,
            "worktree_ref": worktree_ref,
            "worktree_generation": 1,
            "state": initial_state,
            "auth_state": auth_state,
            "revision": 1,
            "purpose": purpose,
            "permission_profile": permission_profile,
            "parent_session_uid": parent_session_uid,
            "linked_intent_uid": linked_intent_uid,
            "is_simulated": True,
        }

    def post_work_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
        *,
        stage_simulated_session: bool = False,
    ) -> tuple[int, dict[str, Any]]:
        scope = self.resolve_scope(scope_name)
        reject_client_authority_escalation(body)

        # Validate plan & exclusions via real CoderAdapterPlanner before ledger commit
        workers_resp = self.get_workers(scope.requested)
        auth_map = self._load_persisted_auth_map()
        req_coder = str(body.get("coder") or "auto").strip()
        req_worker = str(body.get("worker") or "auto").strip()
        req_profile = str(body.get("permission_profile") or "standard_coding").strip()
        req_instr = str(body.get("instruction") or "").strip()

        code, resp = self.backend.handle_post_work_intent(scope.ops_scope, body)

        # Compute real CoderAdapterPlanner plan metadata (argv separated from stdin prompt)
        plan_dec = self.coder_bridge.plan_work(
            request_uid=str(resp.get("request_uid") or "wrk-plan"),
            instruction=req_instr or "staged preview instruction",
            coder=req_coder,
            worker=req_worker,
            operation="start",
            permission_profile=req_profile,
            worktree_ref="wt-staged-preview",
            ops_workers=workers_resp["workers"],
            persisted_auth=auth_map,
        )
        resp["coder_plan"] = {
            "eligible": plan_dec.eligible,
            "selected_coder": plan_dec.selected_coder,
            "selected_worker_uid": plan_dec.selected_worker_uid,
            "argv": list(plan_dec.command_plan.argv) if plan_dec.command_plan else [],
            "prompt_delivery": "stdin",
            "exclusions": [e.to_dict() for e in plan_dec.exclusions],
            "hold_reasons": [h.to_dict() if hasattr(h, "to_dict") else str(h) for h in plan_dec.hold_reasons],
            "authority_conferred": 0,
            "dispatch_performed": False,
        }

        if stage_simulated_session and code in (200, 201) and not resp.get("deduplicated"):
            proj_uid = str(body.get("project_uid") or "prj_rialu_001")
            brief_uid = str(body.get("brief_uid") or body.get("brief_title") or "brf_staged_draft")
            proj_raw = self.backend._find_project_raw(proj_uid)
            prg_uid = str(proj_raw["programme_uid"]) if proj_raw else "prg_infra"
            access_cls = str(proj_raw.get("access_classification") or "public_safe") if proj_raw else "internal"
            chosen_coder = str(plan_dec.selected_coder or resp.get("recommended_coder") or "agy")
            chosen_worker = str(plan_dec.selected_worker_uid or resp.get("recommended_worker") or "wrk_poppy")
            demo_sess = self._create_held_simulated_session_in_db(
                brief_uid=brief_uid,
                project_uid=proj_uid,
                programme_uid=prg_uid,
                worker_uid=chosen_worker,
                coder=chosen_coder,
                permission_profile=req_profile,
                purpose=req_instr,
                access_classification=access_cls,
                linked_intent_uid=str(resp.get("intent_uid") or ""),
            )
            resp["demo_session"] = demo_sess

        return code, self._enrich_envelope_scope(resp, scope)

    def post_session_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
        *,
        execute_fake_event_on_verified_resume: bool = False,
        fake_scenario: str = "turn_completed",
    ) -> tuple[int, dict[str, Any]]:
        scope = self.resolve_scope(scope_name)
        reject_client_authority_escalation(body)

        # Ensure ops_preview_sessions.auth_state reflects persisted SQLite worker_auth before OPS check
        session_uid = str(body.get("session_uid") or "").strip()
        if session_uid:
            ses = self.ledger.get_session(session_uid)
            if ses is not None:
                auth_map = self._load_persisted_auth_map()
                pa = auth_map.get((str(ses["worker_uid"]), str(ses["coder"])))
                if pa is not None and str(pa["auth_status"]) != str(ses["auth_state"]):
                    with self.ledger.write_transaction() as conn:
                        conn.execute(
                            "UPDATE ops_preview_sessions SET auth_state = ? WHERE session_uid = ?",
                            (str(pa["auth_status"]), session_uid),
                        )

        code, resp = self.backend.handle_post_session_intent(scope.ops_scope, body)
        if code not in (200, 201) or resp.get("deduplicated"):
            return code, self._enrich_envelope_scope(resp, scope)

        op = str(resp.get("operation") or "")
        ses_after = self.ledger.get_session(session_uid)
        now = utc_now()

        if ses_after is not None and ses_after.get("is_simulated"):
            binding_ok = bool((resp.get("binding") or {}).get("binding_verified", False))
            if op == "resume" and binding_ok:
                new_state = "demo_running"
                with self.ledger.write_transaction() as conn:
                    conn.execute(
                        "UPDATE ops_preview_sessions SET state = ?, observed_at = ? WHERE session_uid = ?",
                        (new_state, now, session_uid),
                    )
                    conn.execute(
                        """
                        INSERT INTO ops_integ_fake_events (
                            event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                        ) VALUES (?, ?, NULL, 'resume_intent_verified', ?, ?, ?)
                        """,
                        (
                            new_preview_uid("ev"),
                            session_uid,
                            f"Exact native resume binding verified ({ses_after['coder']}:{ses_after['native_session_ref']}); held intent receipt {resp['receipt_uid']}.",
                            canonical_json({"receipt_uid": resp["receipt_uid"], "authority_conferred": 0}),
                            now,
                        ),
                    )
                if execute_fake_event_on_verified_resume:
                    fake_res = self.run_fake_executor_event(
                        scope.requested,
                        session_uid,
                        instruction=str(body.get("instruction") or "Continue from last safe checkpoint."),
                        scenario=fake_scenario,
                        attempt_uid=f"att-{resp['request_uid']}",
                    )
                    resp["fake_execution"] = fake_res
            elif op == "resume" and not binding_ok:
                with self.ledger.write_transaction() as conn:
                    conn.execute(
                        """
                        INSERT INTO ops_integ_fake_events (
                            event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                        ) VALUES (?, ?, NULL, 'resume_held', ?, ?, ?)
                        """,
                        (
                            new_preview_uid("ev"),
                            session_uid,
                            f"Resume HELD ({resp['receipt_uid']}): {resp['reason']}",
                            canonical_json({"receipt_uid": resp["receipt_uid"], "binding_verified": False}),
                            now,
                        ),
                    )
            elif op == "pause_at_checkpoint":
                with self.ledger.write_transaction() as conn:
                    conn.execute(
                        "UPDATE ops_preview_sessions SET state = 'paused', observed_at = ? WHERE session_uid = ?",
                        (now, session_uid),
                    )
                    conn.execute(
                        """
                        INSERT INTO ops_integ_fake_events (
                            event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                        ) VALUES (?, ?, NULL, 'checkpoint_paused', ?, ?, ?)
                        """,
                        (
                            new_preview_uid("ev"),
                            session_uid,
                            f"Paused at safe turn checkpoint (generic_sigstop_used=false; receipt {resp['receipt_uid']}).",
                            canonical_json({"generic_sigstop_used": False, "receipt_uid": resp["receipt_uid"]}),
                            now,
                        ),
                    )
            elif op == "queue_followup":
                with self.ledger.write_transaction() as conn:
                    conn.execute(
                        """
                        INSERT INTO ops_integ_fake_events (
                            event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                        ) VALUES (?, ?, NULL, 'followup_queued', ?, ?, ?)
                        """,
                        (
                            new_preview_uid("ev"),
                            session_uid,
                            f"Queued follow-up for next safe turn boundary ({resp['receipt_uid']}): {body.get('instruction')}",
                            canonical_json({"receipt_uid": resp["receipt_uid"]}),
                            now,
                        ),
                    )
            elif op == "cancel":
                with self.ledger.write_transaction() as conn:
                    conn.execute(
                        "UPDATE ops_preview_sessions SET state = 'cancelled', observed_at = ? WHERE session_uid = ?",
                        (now, session_uid),
                    )
                    conn.execute(
                        """
                        INSERT INTO ops_integ_fake_events (
                            event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                        ) VALUES (?, ?, NULL, 'session_cancelled', ?, ?, ?)
                        """,
                        (
                            new_preview_uid("ev"),
                            session_uid,
                            f"Demo session cancelled ({resp['receipt_uid']}); prior evidence preserved.",
                            canonical_json({"receipt_uid": resp["receipt_uid"]}),
                            now,
                        ),
                    )

        # For handoff on ANY scoped session (observed OR simulated), create a NEW held simulated session
        # referencing original session lineage while keeping original session untouched!
        if op == "handoff" and ses_after is not None:
            target_coder = str(body.get("target_coder") or ses_after["coder"])
            if target_coder == "auto":
                target_coder = "agy"
            target_worker = str(body.get("target_worker") or ses_after["worker_uid"])
            if target_worker == "auto":
                target_worker = "wrk_poppy"
            handoff_sess = self._create_held_simulated_session_in_db(
                brief_uid=str(ses_after["brief_uid"]),
                project_uid=str(ses_after["project_uid"]),
                programme_uid=str(ses_after["programme_uid"]),
                worker_uid=target_worker,
                coder=target_coder,
                permission_profile="standard_coding",
                purpose=str(
                    body.get("instruction")
                    or f"Handoff continuation referencing {session_uid} (original session preserved)."
                ),
                access_classification=str(ses_after["access_classification"]),
                parent_session_uid=session_uid,
                linked_intent_uid=resp.get("linked_intent_uid"),
            )
            resp["handoff_session"] = handoff_sess

        return code, self._enrich_envelope_scope(resp, scope)

    def post_auth_intent(
        self,
        scope_name: Optional[str],
        body: dict[str, Any],
    ) -> tuple[int, dict[str, Any]]:
        """Process POST /auth-intents through OPS ledger + real `v2_coder_preview.WorkerAuthStateMachine`."""
        scope = self.resolve_scope(scope_name)
        reject_client_authority_escalation(body)
        assert_no_secrets(body)

        action = str(body.get("action") or "request_challenge").strip()
        if action not in {"request_challenge", "simulate_verify", "simulate_expire", "revoke"}:
            raise OpsPreviewValidationError(
                f"Invalid auth action {action!r}; expected request_challenge, simulate_verify, simulate_expire, or revoke."
            )

        # Normalize optional Taisce ref if user passed vault_reference
        worker_uid = validate_uid(body.get("worker_uid"), field_name="worker_uid")
        coder = str(body.get("coder") or "").strip()
        method = str(body.get("method") or "provider_account").strip()
        raw_acct = body.get("account_ref")
        raw_taisce = body.get("taisce_ref")
        short_worker = worker_uid.removeprefix("wrk_")
        default_acct = f"acct_synth_{short_worker}_{coder}"
        acct_str = str(raw_acct).strip() if isinstance(raw_acct, str) and raw_acct.strip() else default_acct
        taisce_ref: Optional[str] = None
        if method == "vault_reference":
            if isinstance(raw_taisce, str) and raw_taisce.strip():
                taisce_ref = raw_taisce.strip()
            elif acct_str.startswith("taisce://ref/"):
                taisce_ref = acct_str
                acct_str = str(body.get("account_label") or default_acct).strip()
            else:
                taisce_ref = f"taisce://ref/{short_worker}-{coder}-01"
        elif raw_taisce is not None:
            raise OpsPreviewValidationError("taisce_ref is only valid when method='vault_reference'.")

        ops_body = {
            "request_uid": body.get("request_uid"),
            "worker_uid": worker_uid,
            "coder": coder,
            "method": method,
            "account_ref": taisce_ref if (method == "vault_reference" and raw_taisce is None) else acct_str,
            **({"taisce_ref": taisce_ref} if raw_taisce is not None else {}),
        }
        code, resp = self.backend.handle_post_auth_intent(scope.ops_scope, ops_body)

        if code not in (200, 201) or resp.get("deduplicated"):
            return code, self._enrich_envelope_scope(resp, scope)

        # Drive real v2_coder_preview.WorkerAuthStateMachine
        if taisce_ref is not None:
            self.coder_bridge.ensure_synthetic_taisce_ref(
                taisce_ref=taisce_ref,
                worker_uid=worker_uid,
                coder=coder,
                account_ref=acct_str,
            )

        now = utc_now()
        sm_state = "challenge_pending"
        expires_at: Optional[str] = None
        sm_reason = resp["reason"]

        if action == "request_challenge":
            sm_resp = self.coder_bridge.auth.initiate_auth_intent(
                request_uid=f"sm-{resp['request_uid']}",
                worker_uid=worker_uid,
                coder=coder,
                account_ref=acct_str,
                method=method,
                taisce_ref=taisce_ref,
            )
            rec = self.coder_bridge.auth.get_state(worker_uid, coder, acct_str)
            sm_state = "held_user_action" if rec.state == "challenge_pending" else rec.state
            expires_at = rec.expires_at_utc
            sm_reason = sm_resp.reason
        elif action == "simulate_verify":
            if method == "vault_reference":
                sm_resp = self.coder_bridge.auth.initiate_auth_intent(
                    request_uid=f"sm-v-{resp['request_uid']}",
                    worker_uid=worker_uid,
                    coder=coder,
                    account_ref=acct_str,
                    method="vault_reference",
                    taisce_ref=taisce_ref,
                )
                rec = self.coder_bridge.auth.get_state(worker_uid, coder, acct_str)
                sm_state = rec.state
                expires_at = rec.expires_at_utc or "2027-01-02T12:00:00Z"
                sm_reason = sm_resp.reason
            else:
                init_resp = self.coder_bridge.auth.initiate_auth_intent(
                    request_uid=f"sm-init-{resp['request_uid']}",
                    worker_uid=worker_uid,
                    coder=coder,
                    account_ref=acct_str,
                    method="provider_account",
                )
                ch_uid = (init_resp.challenge_metadata or {}).get("challenge_uid")
                if ch_uid:
                    done_resp = self.coder_bridge.auth.complete_challenge(
                        request_uid=f"sm-done-{resp['request_uid']}",
                        challenge_uid=str(ch_uid),
                        worker_uid=worker_uid,
                        coder=coder,
                        account_ref=acct_str,
                    )
                    sm_reason = done_resp.reason
                rec = self.coder_bridge.auth.get_state(worker_uid, coder, acct_str)
                sm_state = rec.state
                expires_at = rec.expires_at_utc or "2027-01-02T12:00:00Z"
            resp["status"] = "recorded_demo"
            resp["reason"] = (
                f"Simulated demo verification recorded for {coder} on {worker_uid} "
                "(authority_conferred=0; auth never grants execution authority)."
            )
        elif action == "simulate_expire":
            rec = self.coder_bridge.auth.expire(
                worker_uid, coder, acct_str, reason="SIMULATED_AUTH_EXPIRED"
            )
            sm_state = rec.state
            expires_at = None
            sm_reason = rec.last_reason
            resp["status"] = "held"
            resp["reason"] = (
                f"Simulated auth expiry recorded for {coder} on {worker_uid}; "
                "sessions on this worker+coder now require re-authentication."
            )
        else:  # revoke
            rec = self.coder_bridge.auth.revoke(
                worker_uid, coder, acct_str, reason="SIMULATED_AUTH_REVOKED"
            )
            sm_state = rec.state
            expires_at = None
            sm_reason = rec.last_reason
            resp["status"] = "held"
            resp["reason"] = f"Simulated credential revocation recorded for {coder} on {worker_uid}."

        # Persist worker-coder auth state in SQLite AND propagate to matching sessions
        with self.ledger.write_transaction() as conn:
            conn.execute(
                """
                INSERT INTO ops_integ_worker_auth (
                    worker_uid, coder, auth_status, account_ref, auth_method,
                    auth_expires_at, last_reason, revision, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(worker_uid, coder) DO UPDATE SET
                    auth_status = excluded.auth_status,
                    account_ref = excluded.account_ref,
                    auth_method = excluded.auth_method,
                    auth_expires_at = excluded.auth_expires_at,
                    last_reason = excluded.last_reason,
                    revision = ops_integ_worker_auth.revision + 1,
                    updated_at_utc = excluded.updated_at_utc
                """,
                (worker_uid, coder, sm_state, taisce_ref or acct_str, method, expires_at, sm_reason, now),
            )
            conn.execute(
                """
                UPDATE ops_preview_sessions
                SET auth_state = ?,
                    state = CASE
                        WHEN is_simulated = 1 AND ? IN ('expired', 'revoked') AND state NOT IN ('cancelled', 'completed') THEN 'auth_required'
                        WHEN is_simulated = 1 AND ? = 'verified_demo' AND state = 'auth_required' THEN 'ready_demo'
                        ELSE state
                    END
                WHERE worker_uid = ? AND coder = ?
                """,
                (sm_state, sm_state, sm_state, worker_uid, coder),
            )

        resp["auth_state_machine"] = {
            "worker_uid": worker_uid,
            "coder": coder,
            "account_ref": taisce_ref or acct_str,
            "state": sm_state,
            "method": method,
            "expires_at": expires_at,
            "reason": sm_reason,
            "authority_conferred": 0,
            "dispatch_performed": False,
        }
        return code, self._enrich_envelope_scope(resp, scope)

    # ── Real FakeBinaryExecutor Event Execution (Simulated Sessions ONLY!) ───

    def run_fake_executor_event(
        self,
        scope_name: Optional[str],
        session_uid: str,
        *,
        instruction: str = "Complete bounded synthetic turn.",
        scenario: str = "turn_completed",
        attempt_uid: Optional[str] = None,
    ) -> dict[str, Any]:
        """Run allowlisted `FakeBinaryExecutor` script for a simulated session and persist events in SQLite."""
        scope = self.resolve_scope(scope_name)
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(
                f"Scope {scope.requested!r} cannot trigger simulated fake-executor events."
            )
        ses = self.ledger.get_session(session_uid)
        if ses is None:
            raise OpsPreviewNotFoundError(f"Session {session_uid!r} not found.")
        if (
            not scope.allows_classification(str(ses["access_classification"]))
            or not scope.allows_programme(str(ses["programme_uid"]))
        ):
            raise OpsPreviewAccessDeniedError(
                f"Access denied to session {session_uid!r} under scope {scope.requested!r}."
            )
        if not ses["is_simulated"]:
            raise OpsPreviewAccessDeniedError(
                f"Refusing fake executor event on observed (non-simulated) session {session_uid!r}; "
                "simulated execution stays strictly inside isolated simulated fixtures."
            )

        workers_resp = self.get_workers(scope.requested)
        auth_map = self._load_persisted_auth_map()
        att_uid = attempt_uid or new_preview_uid("att")
        now = utc_now()
        # For MCode, fake execution runs under operation="start" (since resume is held by policy!)
        exec_op = "start" if ses["coder"] == "mcode" else "resume"

        decision, fake_res = self.coder_bridge.run_fake_turn(
            session_uid=session_uid,
            attempt_uid=att_uid,
            coder=str(ses["coder"]),
            worker_uid=str(ses["worker_uid"]),
            worktree_ref=str(ses.get("worktree_ref") or "wt_demo_sandbox"),
            native_session_ref=str(ses.get("native_session_ref") or f"demo-{ses['coder']}-conv"),
            instruction=instruction,
            operation=exec_op,
            session_generation=int(ses.get("worktree_generation") or 1),
            scenario=scenario,
            ops_workers=workers_resp["workers"],
            persisted_auth=auth_map,
            observed_at_utc=now,
        )
        if fake_res is None:
            return {
                "contract_version": INTEGRATION_CONTRACT_VERSION,
                "session_uid": session_uid,
                "attempt_uid": att_uid,
                "executed": False,
                "status": "held",
                "hold_reasons": [h.to_dict() if hasattr(h, "to_dict") else str(h) for h in decision.hold_reasons],
                "exclusions": [e.to_dict() for e in decision.exclusions],
                "authority_conferred": 0,
                "dispatch_performed": False,
            }

        # Map fake outcome -> simulated session state in SQLite (preserve unknown_uncertain explicitly!)
        outcome_to_state = {
            "turn_completed": "waiting_instruction",
            "permission_prompt": "paused",
            "auth_expired": "auth_required",
            "quota_exhausted": "paused",
            "cancelled": "cancelled",
            "failed": "failed",
            "unknown_uncertain": "unknown_uncertain",
        }
        next_state = outcome_to_state.get(fake_res.outcome, "waiting_instruction")

        with self.ledger.write_transaction() as conn:
            for ev in fake_res.events:
                ev_dict = ev.to_dict()
                msg = str(ev_dict.get("message") or f"Fake executor event {ev.event_type}")
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ops_integ_fake_events (
                        event_uid, session_uid, attempt_uid, kind, message, payload_json, observed_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"fev_{att_uid}_{ev.event_uid}",
                        session_uid,
                        att_uid,
                        ev.event_type,
                        msg,
                        canonical_json(ev_dict),
                        ev.observed_at_utc,
                    ),
                )
            conn.execute(
                """
                UPDATE ops_preview_sessions
                SET state = ?, observed_at = ?, revision = revision + 1
                WHERE session_uid = ?
                """,
                (next_state, now, session_uid),
            )
            if fake_res.outcome == "auth_expired":
                conn.execute(
                    """
                    UPDATE ops_integ_worker_auth
                    SET auth_status = 'expired', last_reason = 'FAKE_EXECUTOR_AUTH_EXPIRED', updated_at_utc = ?
                    WHERE worker_uid = ? AND coder = ?
                    """,
                    (now, str(ses["worker_uid"]), str(ses["coder"])),
                )
                conn.execute(
                    "UPDATE ops_preview_sessions SET auth_state = 'expired' WHERE worker_uid = ? AND coder = ?",
                    (str(ses["worker_uid"]), str(ses["coder"])),
                )
            self.ledger.append_audit(
                conn,
                endpoint="/sessions/simulate-event",
                request_uid=att_uid,
                receipt_uid=f"fev-rcpt-{att_uid}",
                outcome_status="recorded_demo",
                actor_id=scope.actor_id,
                actor_role=scope.actor_role,
                detail={
                    "session_uid": session_uid,
                    "coder": ses["coder"],
                    "outcome": fake_res.outcome,
                    "event_count": len(fake_res.events),
                    "total_redactions": fake_res.total_redactions,
                    "child_cleanup_verified": fake_res.child_cleanup_verified,
                    "scientific_verdict": fake_res.scientific_verdict,
                },
                now_utc=now,
            )

        return {
            "contract_version": INTEGRATION_CONTRACT_VERSION,
            "session_uid": session_uid,
            "attempt_uid": att_uid,
            "executed": True,
            "status": "recorded_demo",
            "next_session_state": next_state,
            "fake_result": fake_res.to_dict(),
            "authority_conferred": 0,
            "dispatch_performed": False,
        }

    # ── W9 Bridge + Ideas / P04a SQLite Persistence ──────────────────────────

    def get_ideas(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        with self.ledger.read_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM ops_integ_ideas ORDER BY created_at_utc DESC, idea_uid ASC"
            ).fetchall()
        items: list[dict[str, Any]] = []
        for r in rows:
            if not scope.allows_classification(str(r["access_classification"])):
                continue
            if not scope.allows_programme(str(r["programme_uid"])):
                continue
            items.append({
                "idea_uid": str(r["idea_uid"]),
                "programme_uid": str(r["programme_uid"]),
                "project_uid": r["project_uid"],
                "project_name": None,
                "title": str(r["title"]),
                "sentence": str(r["sentence"]),
                "status": str(r["status"]),
                "defer_reason": r["defer_reason"],
            })
        return {"ideas": items, "scope": scope.to_ops_dict()}

    def post_idea_action(self, scope_name: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        scope = self.resolve_scope(scope_name)
        reject_client_authority_escalation(body)
        assert_no_secrets(body)
        if not scope.can_submit_intents:
            raise OpsPreviewAccessDeniedError(f"Scope {scope.requested!r} cannot modify preview ideas.")
        action = str(body.get("action") or "create").strip()
        now = utc_now()
        if action == "create":
            sentence = str(body.get("sentence") or "").strip()
            if not sentence:
                raise OpsPreviewValidationError("Idea sentence must be non-empty.")
            uid = new_preview_uid("ide")
            with self.ledger.write_transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO ops_integ_ideas (
                        idea_uid, programme_uid, project_uid, title, sentence,
                        status, defer_reason, access_classification, created_at_utc, updated_at_utc
                    ) VALUES (?, 'prg_aire', NULL, ?, ?, 'active', NULL, 'public_safe', ?, ?)
                    """,
                    (uid, sentence[:80], sentence, now, now),
                )
            return 201, {"idea_uid": uid, "status": "recorded_demo", "authority_conferred": 0}
        idea_uid = validate_uid(body.get("idea_uid"), field_name="idea_uid")
        with self.ledger.write_transaction() as conn:
            row = conn.execute("SELECT * FROM ops_integ_ideas WHERE idea_uid = ?", (idea_uid,)).fetchone()
            if row is None:
                raise OpsPreviewNotFoundError(f"Idea {idea_uid!r} not found.")
            if not scope.allows_classification(str(row["access_classification"])) or not scope.allows_programme(str(row["programme_uid"])):
                raise OpsPreviewAccessDeniedError(f"Idea {idea_uid!r} is outside active scope.")
            if action == "defer":
                reason = str(body.get("reason") or "Deferred in preview").strip()
                conn.execute(
                    "UPDATE ops_integ_ideas SET status = 'deferred', defer_reason = ?, updated_at_utc = ? WHERE idea_uid = ?",
                    (reason, now, idea_uid),
                )
            elif action == "reopen":
                conn.execute(
                    "UPDATE ops_integ_ideas SET status = 'active', defer_reason = NULL, updated_at_utc = ? WHERE idea_uid = ?",
                    (now, idea_uid),
                )
            else:
                raise OpsPreviewValidationError(f"Unknown idea action: {action!r}")
        return 200, {"idea_uid": idea_uid, "status": "recorded_demo", "authority_conferred": 0}

    def get_p04a_alerts(self, scope_name: Optional[str] = None) -> dict[str, Any]:
        scope = self.resolve_scope(scope_name)
        w9 = self.backend.handle_get_w9_p04a(scope.ops_scope)
        with self.ledger.read_connection() as conn:
            rev_map = {
                str(r["finding_uid"]): dict(r)
                for r in conn.execute("SELECT * FROM ops_integ_p04a_reviews").fetchall()
            }
        proj_names = {p["project_uid"]: p["name"] for p in self._fixture_bundle.get("projects", [])}
        alerts: list[dict[str, Any]] = []
        for f in w9.get("findings", []):
            fid = str(f["finding_uid"])
            rv = rev_map.get(fid, {})
            alerts.append({
                "alert_uid": fid,
                "finding_uid": fid,
                "title": str(f.get("explanation") or fid),
                "project_uid": str(f["project_uid"]),
                "project_name": proj_names.get(str(f["project_uid"]), str(f["project_uid"])),
                "worker_uid": str(f["worker_uid"]),
                "workload_type": str(f.get("classification") or "abandoned_candidate"),
                "coverage_note": "Observation-only finding; zero cleanup controls exposed.",
                "resources": {"ram_gb": 12.4, "child_processes": 2},
                "review_state": str(rv.get("review_state") or "unresolved"),
                "expected_until": rv.get("expected_until"),
                "observed_at": self.backend.as_of_utc,
                "auto_intervention_allowed": False,
            })
        return {
            "alerts": alerts,
            "unresolved_count": sum(1 for a in alerts if a["review_state"] == "unresolved"),
            "coverage": w9.get("coverage"),
            "coverage_summary": {
                "fresh_hosts": ["Daisy", "Iris", "Lily", "Poppy", "Tulip"],
                "stale_unknown_hosts": ["Lava (stale telemetry — coverage incomplete)"],
                "policy_excluded_hosts": ["Rose (excluded by owner policy)"],
                "auto_intervention": False,
                "cleanup_exposed": False,
            },
            "scope": scope.to_ops_dict(),
        }

    def post_p04a_review(
        self, scope_name: Optional[str], alert_uid: str, body: dict[str, Any]
    ) -> tuple[int, dict[str, Any]]:
        scope = self.resolve_scope(scope_name)
        reject_client_authority_escalation(body)
        assert_no_secrets(body)
        if not scope.can_record_demo_decision:
            raise OpsPreviewAccessDeniedError(
                f"Scope {scope.requested!r} ({scope.actor_role}) cannot record P04a alert review decisions; "
                "review decisions are owner-only."
            )
        # Verify finding is in scope
        current = self.get_p04a_alerts(scope.requested)
        if not any(a["alert_uid"] == alert_uid for a in current["alerts"]):
            raise OpsPreviewAccessDeniedError(f"P04a finding {alert_uid!r} unavailable in active scope.")
        disp = str(body.get("disposition") or "").strip()
        if disp == "acknowledge":
            new_state = "acknowledged_demo"
            exp_until = None
        elif disp == "expected_work":
            new_state = "expected_work_demo"
            exp_until = str(body.get("expected_until") or "2027-01-02T12:00:00Z")
        elif disp == "reopen":
            new_state = "unresolved"
            exp_until = None
        else:
            raise OpsPreviewValidationError(f"Invalid P04a review disposition: {disp!r}")
        now = utc_now()
        with self.ledger.write_transaction() as conn:
            conn.execute(
                """
                INSERT INTO ops_integ_p04a_reviews (finding_uid, review_state, expected_until, updated_at_utc)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(finding_uid) DO UPDATE SET
                    review_state = excluded.review_state,
                    expected_until = excluded.expected_until,
                    updated_at_utc = excluded.updated_at_utc
                """,
                (alert_uid, new_state, exp_until, now),
            )
        return 200, {
            "alert_uid": alert_uid,
            "review_state": new_state,
            "expected_until": exp_until,
            "cleanup_performed": False,
            "authority_conferred": 0,
        }
