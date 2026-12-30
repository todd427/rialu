"""
v2_ideas/demo_app.py — Standalone unmounted loopback-only local demo server
for RIALU-002 (Ideas, Investigation Notebooks, Synthetic Recall & Decision Proposals).

BOUNDARY CONTRACT:
- Runs strictly standalone on 127.0.0.1 over a disposable SQLite DB.
- ZERO mount into main.py, routers/*, mcp_server.py, or static/*.
- ZERO live Mnemos/Git/network calls, ZERO provisioning, ZERO privileged approvals.

Launch (disposable temp DB):
    RIALU_TEST=1 python3 -m v2_ideas.demo_app --port 8765
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sqlite3
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

from v2_ideas.access import AccessContext, assistant_context, owner_context, viewer_context
from v2_ideas.decisions import (
    list_decision_proposals,
    list_deferred_items,
    propose_decision,
    reopen_after_decision,
)
from v2_ideas.demo_fixtures import build_synthetic_recall_connectors, seed_end_to_end_fixture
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
from v2_records.migrations import apply_v2_migrations
from v2_records.repository import IdempotencyConflictError, OptimisticLockError

DEMO_HTML_PATH = Path(__file__).with_name("demo_ui.html")
ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def init_disposable_demo_db(db_path: Path, *, seed: bool = True) -> dict[str, Any]:
    """Initialise an isolated disposable SQLite DB with explicit opt-in v2 schema (never touches prod DB)."""
    import db as db_mod

    prev = os.environ.get("RIALU_DB")
    os.environ["RIALU_DB"] = str(db_path)
    try:
        db_mod.init_v1_db()
        apply_v2_migrations(str(db_path), legacy_migrations=db_mod.MIGRATIONS)
    finally:
        if prev is None:
            os.environ.pop("RIALU_DB", None)
        else:
            os.environ["RIALU_DB"] = prev

    seed_info: dict[str, Any] = {}
    if seed:
        conn = _connect(db_path)
        try:
            seed_info = seed_end_to_end_fixture(conn)
            conn.commit()
        finally:
            conn.close()
    return seed_info


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


class DemoBackend:
    """Testable controller backing the standalone RIALU-002 local demo."""

    def __init__(self, db_path: Path, *, seed_info: Optional[dict[str, Any]] = None) -> None:
        self.db_path = Path(db_path)
        self.seed_info = seed_info or {}
        self._html_bytes = DEMO_HTML_PATH.read_bytes()

    @property
    def html_content(self) -> str:
        return self._html_bytes.decode("utf-8")

    def resolve_scope(self, scope_name: str) -> AccessContext:
        cleaned = (scope_name or "owner").strip().lower()
        if cleaned == "owner":
            return owner_context(actor_id="owner-sim")
        if cleaned == "assistant":
            return assistant_context(
                actor_id="synth-assistant-alpha",
                include_internal=True,
                can_write=True,
            )
        if cleaned == "viewer":
            return viewer_context(
                actor_id="synth-viewer",
                allowed_classifications=frozenset({"public_safe"}),
            )
        raise IdeasValidationError(f"Unknown synthetic demo scope {scope_name!r}; use owner, assistant, or viewer.")

    def handle_get_state(self, scope_name: str) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            existing_prj_uid = ""
            if ctx.can_view_classification("internal"):
                row = conn.execute(
                    "SELECT project_uid FROM v2_projects ORDER BY created_at_utc ASC LIMIT 1"
                ).fetchone()
                if row is not None:
                    existing_prj_uid = str(row["project_uid"])
            return {
                "scope": scope_name,
                "synthetic_identity": True,
                "proposal_only": True,
                "existing_project_uid": existing_prj_uid,
                "ideas": list_ideas(conn, ctx),
                "investigations": list_investigations(conn, ctx),
            }
        finally:
            conn.close()

    def handle_get_notebook(self, scope_name: str, investigation_uid: str) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            notebook = get_investigation_notebook(conn, ctx, investigation_uid)
            proposals = list_decision_proposals(conn, ctx, investigation_uid=investigation_uid)
            return {
                "notebook": notebook,
                "proposals": proposals,
            }
        finally:
            conn.close()

    def handle_post_idea(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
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
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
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

    def handle_get_recall(
        self,
        scope_name: str,
        *,
        investigation_uid: Optional[str] = None,
        idea_uid: Optional[str] = None,
        query: Optional[str] = None,
    ) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            connectors = build_synthetic_recall_connectors(conn)
            return suggest_related_records(
                conn,
                ctx,
                investigation_uid=investigation_uid or None,
                idea_uid=idea_uid or None,
                query_text=query or None,
                connectors=connectors,
            )
        finally:
            conn.close()

    def handle_post_decision(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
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
                idempotency_key=body.get("idempotency_key") or f"ui-{secrets.token_hex(6)}",
            )
            conn.commit()
            return {"proposal": prop}
        finally:
            conn.close()

    def handle_get_deferred(
        self,
        scope_name: str,
        *,
        tag: Optional[str] = None,
        due_by_utc: Optional[str] = None,
    ) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            items = list_deferred_items(
                conn,
                ctx,
                tag=tag or None,
                due_by_utc=due_by_utc or None,
            )
            return {"items": items, "count": len(items)}
        finally:
            conn.close()

    def handle_post_reopen(self, scope_name: str, body: dict[str, Any]) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            stype = body.get("subject_type")
            suid = body.get("subject_uid")
            res = reopen_after_decision(
                conn,
                ctx,
                reason=body.get("reason", "Reopened in standalone demo."),
                investigation_uid=suid if stype == "investigation" else None,
                idea_uid=suid if stype == "idea" else None,
            )
            conn.commit()
            return res
        finally:
            conn.close()

    def handle_get_search(
        self,
        scope_name: str,
        *,
        query: str = "",
        tag: Optional[str] = None,
    ) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            return search_scoped_records(conn, ctx, query=query, tag=tag or None)
        finally:
            conn.close()

    def handle_get_export(
        self,
        scope_name: str,
        investigation_uid: str,
        *,
        fmt: str = "markdown",
    ) -> dict[str, Any]:
        ctx = self.resolve_scope(scope_name)
        conn = _connect(self.db_path)
        try:
            if fmt == "json":
                return {"format": "json", "bundle": export_investigation_json(conn, ctx, investigation_uid)}
            return {"format": "markdown", "markdown": export_investigation_markdown(conn, ctx, investigation_uid)}
        finally:
            conn.close()


def _error_status(exc: Exception) -> int:
    if isinstance(exc, (ScopeAccessDeniedError, DecisionProposalPolicyError)):
        return int(HTTPStatus.FORBIDDEN)
    if isinstance(exc, LookupError):
        return int(HTTPStatus.NOT_FOUND)
    if isinstance(exc, (OptimisticLockError, IdempotencyConflictError, NameOnlyMergeError)):
        return int(HTTPStatus.CONFLICT)
    if isinstance(exc, (IdeasValidationError, IdeasStateTransitionError, ValueError)):
        return int(HTTPStatus.BAD_REQUEST)
    return int(HTTPStatus.INTERNAL_SERVER_ERROR)


def create_demo_server(
    db_path: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    seed: bool = True,
) -> tuple[ThreadingHTTPServer, DemoBackend]:
    """Create a loopback-only standalone HTTP server bound to disposable db_path."""
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(f"Standalone demo refuses non-loopback host {host!r}; use 127.0.0.1.")

    seed_info = init_disposable_demo_db(db_path, seed=seed)
    backend = DemoBackend(db_path, seed_info=seed_info)

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return  # Quiet local demo output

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

        def do_GET(self) -> None:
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
                if path == "/api/demo/state":
                    self._send_json(HTTPStatus.OK, backend.handle_get_state(scope))
                    return
                if path.startswith("/api/demo/notebook/"):
                    inv_uid = path.removeprefix("/api/demo/notebook/")
                    self._send_json(HTTPStatus.OK, backend.handle_get_notebook(scope, inv_uid))
                    return
                if path == "/api/demo/recall":
                    self._send_json(
                        HTTPStatus.OK,
                        backend.handle_get_recall(
                            scope,
                            investigation_uid=(qs.get("investigation_uid") or [""])[0] or None,
                            idea_uid=(qs.get("idea_uid") or [""])[0] or None,
                            query=(qs.get("query") or [""])[0] or None,
                        ),
                    )
                    return
                if path == "/api/demo/deferred":
                    self._send_json(
                        HTTPStatus.OK,
                        backend.handle_get_deferred(
                            scope,
                            tag=(qs.get("tag") or [""])[0] or None,
                            due_by_utc=(qs.get("due_by_utc") or [""])[0] or None,
                        ),
                    )
                    return
                if path == "/api/demo/search":
                    self._send_json(
                        HTTPStatus.OK,
                        backend.handle_get_search(
                            scope,
                            query=(qs.get("q") or [""])[0],
                            tag=(qs.get("tag") or [""])[0] or None,
                        ),
                    )
                    return
                if path.startswith("/api/demo/export/"):
                    inv_uid = path.removeprefix("/api/demo/export/")
                    fmt = (qs.get("format") or ["markdown"])[0]
                    self._send_json(HTTPStatus.OK, backend.handle_get_export(scope, inv_uid, fmt=fmt))
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown demo path: {path}"})
            except Exception as exc:
                self._send_json(_error_status(exc), {"error": str(exc)})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            scope = (qs.get("scope") or ["owner"])[0]
            try:
                body = self._read_json_body()
                if path == "/api/demo/ideas":
                    self._send_json(HTTPStatus.CREATED, backend.handle_post_idea(scope, body))
                    return
                if path == "/api/demo/contributions":
                    self._send_json(HTTPStatus.CREATED, backend.handle_post_contribution(scope, body))
                    return
                if path == "/api/demo/decisions":
                    self._send_json(HTTPStatus.CREATED, backend.handle_post_decision(scope, body))
                    return
                if path == "/api/demo/reopen":
                    self._send_json(HTTPStatus.OK, backend.handle_post_reopen(scope, body))
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown demo path: {path}"})
            except Exception as exc:
                self._send_json(_error_status(exc), {"error": str(exc)})

    server = ThreadingHTTPServer((host, port), _Handler)
    return server, backend


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run standalone unmounted RIALU-002 local demo on 127.0.0.1 over a disposable SQLite DB."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Loopback TCP port (default: 8765)")
    parser.add_argument("--db-path", default=None, help="Optional explicit disposable SQLite DB path")
    parser.add_argument("--no-seed", action="store_true", help="Start empty without synthetic fixture")
    args = parser.parse_args(argv)

    tmp_dir: Optional[tempfile.TemporaryDirectory[str]] = None
    if args.db_path:
        db_path = Path(args.db_path)
    else:
        tmp_dir = tempfile.TemporaryDirectory(prefix="rialu-002-demo-")
        db_path = Path(tmp_dir.name) / "rialu_002_demo.db"

    server, _ = create_demo_server(db_path, host=args.host, port=args.port, seed=not args.no_seed)
    actual_host, actual_port = server.server_address[:2]
    print(f"RIALU-002 standalone local demo running at http://{actual_host}:{actual_port}/")
    print(f"Disposable SQLite DB: {db_path}")
    print("Boundary: synthetic data only · proposal-only decisions · zero network · Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if tmp_dir is not None:
            tmp_dir.cleanup()


if __name__ == "__main__":
    main()
