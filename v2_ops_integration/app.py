"""
v2_ops_integration/app.py — Loopback-only, port-safe HTTP transport and CLI
launcher for Wave 12 canonical offline operations composition (`ops-preview/0.1`).

SERVES:
1. Exact unmodified UX-002 static assets (`ux/rialu-006-ops/{index.html,styles.css,app.js}`)
   over stateless `UX002CompatAdapter` -> single `OpsIntegrationComposition` SQLite ledger.
2. Canonical OPS `ops-preview/0.1` API surface under `/api/ops/*` (strict A1–A3,
   real `v2_coder_preview` planner/auth/FakeBinaryExecutor, Iris read-model seam,
   Tulip UX-002 contract delta catalog).

BOUNDARY CONTRACT:
- Loopback-only (`127.0.0.1`, `localhost`, `::1`); non-loopback refused.
- Separate disposable SQLite ledger (private 0o700 temp dir by default; refuses
  forbidden production env vars `RIALU_DB`, `RIALU_DEMO_DB`, `RIALU_WORKSPACE_DB`,
  `RIALU_OPS_PREVIEW_DB`, `RIALU_002_DB`).
- Clean `EADDRINUSE` diagnostics without modifying existing listeners or silently
  switching ports (default port `8782`; pass `--port 8783` or `--port 0`).
- Safe `SIGINT`/`SIGTERM` teardown removing disposable temp DB and fake sandbox.

Launch:
    env -u RIALU_DB -u RIALU_DEMO_DB -u RIALU_WORKSPACE_DB -u RIALU_OPS_PREVIEW_DB \\
      CUDA_VISIBLE_DEVICES="" TZ=UTC RIALU_TEST=1 \\
      python3 -m v2_ops_integration.app --host 127.0.0.1 --port 8782
"""

from __future__ import annotations

import argparse
import errno
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import sys
from typing import Any, Optional
from urllib.parse import parse_qs, unquote, urlparse

from v2_ops_integration.composition import OpsIntegrationComposition
from v2_ops_integration.read_model_seam import PortfolioReadModelProvider
from v2_ops_integration.scope import (
    INTEGRATION_CONTRACT_VERSION,
    reject_client_authority_escalation,
    resolve_integration_scope,
)
from v2_ops_integration.ux002_adapter import (
    UX002_CONTRACT_DELTAS,
    UX002_STATIC_FILES,
    UX002CompatAdapter,
    read_exact_ux002_static_asset,
)
from v2_ops_preview.contracts import (
    ALLOWED_LOOPBACK_HOSTS,
    CLI_FORBIDDEN_ENV_OVERRIDES,
    FORBIDDEN_ENV_OVERRIDES,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewNotFoundError,
    OpsPreviewSecretHygieneError,
    OpsPreviewValidationError,
    utc_now,
)
from v2_ops_preview.ledger import (
    cleanup_disposable_db_files,
    validate_and_create_disposable_ops_db_path,
)

MAX_JSON_BODY_BYTES = 256_000
DEFAULT_INTEGRATION_PORT = 8782


class OpsIntegrationPortInUseError(OSError):
    """Raised on loopback EADDRINUSE without touching existing listeners."""

    def __init__(self, host: str, port: int, cause: Optional[OSError] = None) -> None:
        self.host = host
        self.port = port
        alt_port = 8783 if port == DEFAULT_INTEGRATION_PORT else (port + 1 if 1 <= port < 65535 else 8783)
        self.user_message = (
            f"Requested loopback port {port} on {host} is already in use (EADDRINUSE). "
            "No existing process was modified and the port was not silently changed. "
            f"Retry with an available loopback port, e.g.: "
            f"python3 -m v2_ops_integration.app --host {host} --port {alt_port} "
            "(or --port 0 for an OS-assigned loopback port)."
        )
        err_no = cause.errno if (cause is not None and cause.errno is not None) else errno.EADDRINUSE
        super().__init__(err_no, self.user_message)


def _http_status_for_error(exc: Exception) -> tuple[int, str]:
    if isinstance(exc, (OpsPreviewAccessDeniedError, OpsPreviewExternalExecutionForbiddenError)):
        return int(HTTPStatus.FORBIDDEN), "denied"
    if isinstance(exc, OpsPreviewNotFoundError):
        return int(HTTPStatus.NOT_FOUND), "denied"
    if isinstance(exc, OpsPreviewConflictError):
        return int(HTTPStatus.CONFLICT), "conflict"
    if isinstance(exc, (OpsPreviewSecretHygieneError, OpsPreviewValidationError, ValueError)):
        return int(HTTPStatus.BAD_REQUEST), "denied"
    return int(HTTPStatus.INTERNAL_SERVER_ERROR), "denied"


def create_ops_integration_server(
    db_path: Optional[Path] = None,
    *,
    host: str = "127.0.0.1",
    port: int = DEFAULT_INTEGRATION_PORT,
    coverage_mode: str = "default",
    read_model_provider: Optional[PortfolioReadModelProvider] = None,
    reuse_existing_db: bool = False,
) -> tuple[ThreadingHTTPServer, OpsIntegrationComposition]:
    """Create loopback-only Wave 12 offline composition HTTP server."""
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Operations integration refuses non-loopback host {host!r}; use 127.0.0.1, localhost, or ::1."
        )
    if isinstance(port, bool) or not isinstance(port, int) or port < 0 or port > 65535:
        raise ValueError(
            f"Invalid loopback TCP port {port!r}; expected integer between 0 and 65535."
        )

    for env_key in FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            raise ValueError(
                f"Refusing environment override {env_key!r}; integration server uses strictly disposable storage."
            )

    owned_tmp_dir = None
    if reuse_existing_db and db_path is not None:
        resolved_path = Path(db_path).resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"Expected existing disposable DB for restart: {resolved_path}")
    else:
        resolved_path, owned_tmp_dir = validate_and_create_disposable_ops_db_path(
            db_path,
            prefix="rialu-w12-ops-integ-",
            default_filename="rialu_w12_ops_integration.db",
        )

    def _cleanup_disposable() -> None:
        if reuse_existing_db:
            return
        if owned_tmp_dir is not None:
            owned_tmp_dir.cleanup()
        else:
            cleanup_disposable_db_files(resolved_path)

    comp: Optional[OpsIntegrationComposition] = None
    try:
        comp = OpsIntegrationComposition(
            resolved_path,
            coverage_mode=coverage_mode,
            read_model_provider=read_model_provider,
            reuse_existing_db=reuse_existing_db,
        )
        ux_adapter = UX002CompatAdapter(comp)

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_bytes(
                self,
                status: int,
                raw: bytes,
                content_type: str,
                extra_headers: Optional[dict[str, str]] = None,
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Ops-Preview-Contract", INTEGRATION_CONTRACT_VERSION)
                if extra_headers:
                    for hk, hv in extra_headers.items():
                        self.send_header(hk, hv)
                self.end_headers()
                self.wfile.write(raw)

            def _send_json(
                self,
                status: int,
                payload: dict[str, Any],
                *,
                adapter_tag: str = "canonical-ops-sqlite",
            ) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self._send_bytes(
                    status,
                    raw,
                    "application/json; charset=utf-8",
                    extra_headers={"X-Ops-Integration-Adapter": adapter_tag},
                )

            def _read_json_body(self) -> dict[str, Any]:
                raw_len = self.headers.get("Content-Length") or "0"
                try:
                    length = int(raw_len)
                except ValueError as exc:
                    raise OpsPreviewValidationError("Invalid Content-Length header.") from exc
                if length < 0 or length > MAX_JSON_BODY_BYTES:
                    raise OpsPreviewValidationError(
                        f"Request payload length {length} exceeds {MAX_JSON_BODY_BYTES} byte limit."
                    )
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                except Exception as exc:
                    raise OpsPreviewValidationError("Malformed JSON request body.") from exc
                if not isinstance(parsed, dict):
                    raise OpsPreviewValidationError("JSON body must be an object.")
                return parsed

            def _explicit_scope_or_none(self, qs: dict[str, list[str]]) -> Optional[str]:
                if "scope" in qs and qs["scope"]:
                    return qs["scope"][0]
                hdr = self.headers.get("X-Preview-Scope")
                if hdr:
                    return hdr
                return None

            def _send_post_error(
                self,
                exc: Exception,
                scope_raw: Optional[str],
                request_uid: Optional[str],
                *,
                adapter_tag: str = "canonical-ops-sqlite",
            ) -> None:
                http_code, post_status = _http_status_for_error(exc)
                try:
                    scope_dict = resolve_integration_scope(scope_raw or "owner").to_ops_dict()
                except Exception:
                    scope_dict = {
                        "selected": str(scope_raw),
                        "actor_id": "unverified",
                        "actor_role": "denied",
                        "allowed_classifications": [],
                        "implicit_role_grant": False,
                        "synthetic_identity": True,
                        "browser_security_boundary": False,
                    }
                rev = getattr(exc, "current_revision", None)
                payload = {
                    "contract_version": INTEGRATION_CONTRACT_VERSION,
                    "version": INTEGRATION_CONTRACT_VERSION,
                    "non_authoritative": True,
                    "synthetic_only": True,
                    "scope": scope_dict,
                    "generated_at": utc_now(),
                    "request_uid": request_uid or "invalid",
                    "status": post_status,
                    "reason": str(exc),
                    "revision": int(rev) if isinstance(rev, int) else 0,
                    "receipt_uid": None,
                    "authority_conferred": 0,
                    "dispatch_performed": False,
                    "error": str(exc),
                }
                self._send_json(http_code, payload, adapter_tag=adapter_tag)

            # ── GET ──────────────────────────────────────────────────────────

            def do_GET(self) -> None:  # noqa: N802
                assert comp is not None
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                explicit_scope = self._explicit_scope_or_none(qs)

                try:
                    # 1. Exact unmodified UX-002 static assets
                    if path in UX002_STATIC_FILES:
                        asset = read_exact_ux002_static_asset(path)
                        assert asset is not None
                        raw, ctype, digest = asset
                        self._send_bytes(
                            HTTPStatus.OK,
                            raw,
                            ctype,
                            extra_headers={
                                "X-UX002-Static-SHA256": digest,
                                "X-Ops-Integration-Adapter": "ux002-unmodified-static",
                            },
                        )
                        return

                    # 2. Canonical OPS `ops-preview/0.1` API surface (`/api/ops/*`)
                    if path.startswith("/api/ops/"):
                        sub = path.removeprefix("/api/ops")
                        canon_scope = explicit_scope or "owner"
                        if sub in {"", "/", "/health"}:
                            self._send_json(HTTPStatus.OK, comp.get_health())
                            return
                        if sub == "/read-model-seam":
                            self._send_json(HTTPStatus.OK, comp.get_read_model_seam(canon_scope))
                            return
                        if sub == "/ui-deltas":
                            self._send_json(
                                HTTPStatus.OK,
                                {
                                    "contract_version": INTEGRATION_CONTRACT_VERSION,
                                    "delta_count": len(UX002_CONTRACT_DELTAS),
                                    "owner": "Tulip (RIALU-006-UX-003)",
                                    "deltas": list(UX002_CONTRACT_DELTAS),
                                },
                            )
                            return
                        if sub == "/portfolio":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_portfolio(
                                    canon_scope,
                                    programme_uid=(qs.get("programme_uid") or [None])[0],
                                    project_uid=(qs.get("project_uid") or [None])[0],
                                    query=(qs.get("q") or [""])[0],
                                    view=(qs.get("view") or ["all"])[0],
                                    as_of_utc=(qs.get("as_of_utc") or [None])[0],
                                ),
                            )
                            return
                        if sub.startswith("/portfolio/projects/"):
                            p_uid = unquote(sub.removeprefix("/portfolio/projects/"))
                            self._send_json(HTTPStatus.OK, comp.get_project_detail(canon_scope, p_uid))
                            return
                        if sub.startswith("/portfolio/briefs/"):
                            b_uid = unquote(sub.removeprefix("/portfolio/briefs/"))
                            self._send_json(HTTPStatus.OK, comp.get_brief_detail(canon_scope, b_uid))
                            return
                        if sub == "/sessions":
                            self._send_json(HTTPStatus.OK, comp.get_sessions(canon_scope))
                            return
                        if sub == "/workers":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_workers(
                                    canon_scope,
                                    permission_profile=(qs.get("profile") or ["standard_coding"])[0],
                                    requested_worker=(qs.get("worker") or ["auto"])[0],
                                    requested_coder=(qs.get("coder") or ["auto"])[0],
                                ),
                            )
                            return
                        if sub == "/decisions":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_decisions(
                                    canon_scope,
                                    brief_uid=(qs.get("brief_uid") or [None])[0],
                                    project_uid=(qs.get("project_uid") or [None])[0],
                                    disposition=(qs.get("disposition") or [None])[0],
                                ),
                            )
                            return
                        if sub == "/decisions/export":
                            self._send_json(
                                HTTPStatus.OK,
                                comp.get_decisions_export(
                                    canon_scope,
                                    brief_uid=(qs.get("brief_uid") or [None])[0],
                                ),
                            )
                            return
                        if sub.startswith("/receipts/"):
                            rcpt_uid = unquote(sub.removeprefix("/receipts/"))
                            self._send_json(HTTPStatus.OK, comp.get_receipt(canon_scope, rcpt_uid))
                            return
                        if sub == "/workspace-bridge/p04a":
                            sc = comp.resolve_scope(canon_scope)
                            self._send_json(HTTPStatus.OK, comp.backend.handle_get_w9_p04a(sc.ops_scope))
                            return
                        if sub == "/workspace-bridge/ideas":
                            sc = comp.resolve_scope(canon_scope)
                            self._send_json(
                                HTTPStatus.OK,
                                comp.backend.handle_get_w9_ideas(
                                    sc.ops_scope,
                                    query=(qs.get("q") or [""])[0],
                                    tag=(qs.get("tag") or [None])[0],
                                ),
                            )
                            return
                        if sub == "/workspace-bridge/research":
                            sc = comp.resolve_scope(canon_scope)
                            self._send_json(
                                HTTPStatus.OK,
                                comp.backend.handle_get_w9_research(
                                    sc.ops_scope,
                                    investigation_uid=(qs.get("investigation_uid") or [None])[0],
                                ),
                            )
                            return
                        if sub.startswith("/workspace-bridge/export/"):
                            sc = comp.resolve_scope(canon_scope)
                            inv_uid = unquote(sub.removeprefix("/workspace-bridge/export/"))
                            fmt = (qs.get("format") or ["markdown"])[0]
                            self._send_json(HTTPStatus.OK, comp.backend.handle_get_w9_export(sc.ops_scope, inv_uid, fmt=fmt))
                            return
                        raise OpsPreviewNotFoundError(f"Unknown canonical /api/ops path: {path}")

                    # 3. UX-002 stateless compat routes backed by the SAME SQLite ledger
                    tag = "ux002-compat-over-ops-sqlite"
                    if path == "/health":
                        self._send_json(HTTPStatus.OK, comp.get_health(), adapter_tag="canonical-ops-sqlite")
                        return
                    if path == "/portfolio":
                        self._send_json(
                            HTTPStatus.OK,
                            ux_adapter.get_portfolio(
                                explicit_scope,
                                programme=(qs.get("programme") or qs.get("programme_uid") or ["all"])[0],
                                project=(qs.get("project") or qs.get("project_uid") or ["all"])[0],
                                query=(qs.get("q") or [""])[0],
                            ),
                            adapter_tag=tag,
                        )
                        return
                    if path.startswith("/projects/"):
                        p_uid = unquote(path.removeprefix("/projects/"))
                        self._send_json(HTTPStatus.OK, ux_adapter.get_project_detail(explicit_scope, p_uid), adapter_tag=tag)
                        return
                    if path.startswith("/briefs/"):
                        b_uid = unquote(path.removeprefix("/briefs/"))
                        self._send_json(HTTPStatus.OK, ux_adapter.get_brief_detail(explicit_scope, b_uid), adapter_tag=tag)
                        return
                    if path == "/sessions":
                        self._send_json(HTTPStatus.OK, ux_adapter.get_sessions(explicit_scope), adapter_tag=tag)
                        return
                    if path == "/workers":
                        self._send_json(
                            HTTPStatus.OK,
                            ux_adapter.get_workers(
                                explicit_scope,
                                profile=(qs.get("profile") or ["standard_coding"])[0],
                                worker=(qs.get("worker") or ["auto"])[0],
                            ),
                            adapter_tag=tag,
                        )
                        return
                    if path == "/decisions":
                        self._send_json(HTTPStatus.OK, ux_adapter.get_decisions(explicit_scope), adapter_tag=tag)
                        return
                    if path == "/ideas":
                        self._send_json(HTTPStatus.OK, ux_adapter.get_ideas(explicit_scope), adapter_tag=tag)
                        return
                    if path == "/research":
                        self._send_json(HTTPStatus.OK, ux_adapter.get_research(explicit_scope), adapter_tag=tag)
                        return
                    if path == "/operations/alerts":
                        self._send_json(HTTPStatus.OK, ux_adapter.get_p04a_alerts(explicit_scope), adapter_tag=tag)
                        return
                    if path == "/incoming":
                        self._send_json(HTTPStatus.OK, ux_adapter.get_incoming(explicit_scope), adapter_tag=tag)
                        return
                    if path == "/export":
                        fmt = (qs.get("format") or ["json"])[0]
                        ctype, text = ux_adapter.get_export(explicit_scope, fmt=fmt)
                        self._send_bytes(
                            HTTPStatus.OK,
                            text.encode("utf-8"),
                            ctype,
                            extra_headers={"X-Ops-Integration-Adapter": tag},
                        )
                        return
                    raise OpsPreviewNotFoundError(f"Unknown path: {path}")
                except Exception as exc:
                    http_code, _ = _http_status_for_error(exc)
                    self._send_json(
                        http_code,
                        {
                            "contract_version": INTEGRATION_CONTRACT_VERSION,
                            "non_authoritative": True,
                            "authority_conferred": 0,
                            "error": str(exc),
                        },
                    )

            # ── POST ─────────────────────────────────────────────────────────

            def do_POST(self) -> None:  # noqa: N802
                assert comp is not None
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                explicit_scope = self._explicit_scope_or_none(qs)
                req_uid: Optional[str] = None
                is_canonical = path.startswith("/api/ops/")
                tag = "canonical-ops-sqlite" if is_canonical else "ux002-compat-over-ops-sqlite"

                try:
                    body = self._read_json_body()
                    if isinstance(body.get("request_uid"), str):
                        req_uid = body["request_uid"]

                    if is_canonical:
                        sub = path.removeprefix("/api/ops")
                        canon_scope = explicit_scope or "owner"
                        if sub == "/review-intents":
                            code, payload = comp.post_review_intent(canon_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/work-intents":
                            code, payload = comp.post_work_intent(canon_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/session-intents":
                            code, payload = comp.post_session_intent(
                                canon_scope,
                                body,
                                execute_fake_event_on_verified_resume=bool(body.get("run_fake_event", False)),
                                fake_scenario=str(body.get("fake_scenario") or "turn_completed"),
                            )
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub == "/auth-intents":
                            code, payload = comp.post_auth_intent(canon_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        if sub.startswith("/sessions/") and sub.endswith("/simulate-event"):
                            s_uid = unquote(sub.removeprefix("/sessions/").removesuffix("/simulate-event"))
                            payload = comp.run_fake_executor_event(
                                canon_scope,
                                s_uid,
                                instruction=str(body.get("instruction") or "Complete bounded synthetic turn."),
                                scenario=str(body.get("scenario") or "turn_completed"),
                                attempt_uid=str(body["attempt_uid"]) if body.get("attempt_uid") else None,
                            )
                            self._send_json(HTTPStatus.OK, payload, adapter_tag=tag)
                            return
                        if sub == "/drafts":
                            sc = comp.resolve_scope(canon_scope)
                            reject_client_authority_escalation(body)
                            code, payload = comp.backend.handle_post_draft(sc.ops_scope, body)
                            self._send_json(code, payload, adapter_tag=tag)
                            return
                        raise OpsPreviewNotFoundError(f"Unknown canonical /api/ops POST path: {path}")

                    # UX-002 compat POST routes (all backed by OpsIntegrationComposition SQLite ledger)
                    if path == "/review-intents":
                        code, payload = ux_adapter.post_review_intent(explicit_scope, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path == "/work-intents":
                        code, payload = ux_adapter.post_work_intent(explicit_scope, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path == "/session-intents":
                        code, payload = ux_adapter.post_session_intent(explicit_scope, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path == "/auth-intents":
                        code, payload = ux_adapter.post_auth_intent(explicit_scope, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path == "/ideas":
                        code, payload = comp.post_idea_action(explicit_scope, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path.startswith("/operations/alerts/") and path.endswith("/review"):
                        a_uid = unquote(path.removeprefix("/operations/alerts/").removesuffix("/review"))
                        code, payload = comp.post_p04a_review(explicit_scope, a_uid, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path.startswith("/preview/sessions/") and path.endswith("/complete-turn"):
                        s_uid = unquote(path.removeprefix("/preview/sessions/").removesuffix("/complete-turn"))
                        code, payload = ux_adapter.post_complete_turn(explicit_scope, s_uid, body)
                        self._send_json(code, payload, adapter_tag=tag)
                        return
                    if path == "/preview/scope":
                        new_scope = comp.set_active_preview_scope_name(str(body.get("scope") or ""))
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "version": INTEGRATION_CONTRACT_VERSION,
                                "scope": new_scope.ux_scope,
                                "scope_meta": new_scope.to_ux_meta(),
                                "ops_scope": new_scope.to_ops_dict(),
                                "authority_conferred": 0,
                            },
                            adapter_tag=tag,
                        )
                        return
                    if path == "/preview/reset":
                        comp.reset_disposable_ledger()
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "version": INTEGRATION_CONTRACT_VERSION,
                                "reset": True,
                                "authority_conferred": 0,
                            },
                            adapter_tag=tag,
                        )
                        return
                    raise OpsPreviewNotFoundError(f"Unknown POST path: {path}")
                except Exception as exc:
                    self._send_post_error(exc, explicit_scope, req_uid, adapter_tag=tag)

            # ── DELETE ───────────────────────────────────────────────────────

            def do_DELETE(self) -> None:  # noqa: N802
                assert comp is not None
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                explicit_scope = self._explicit_scope_or_none(qs) or "owner"
                try:
                    if path.startswith("/api/ops/drafts/"):
                        sc = comp.resolve_scope(explicit_scope)
                        d_uid = unquote(path.removeprefix("/api/ops/drafts/"))
                        code, payload = comp.backend.handle_cancel_draft(sc.ops_scope, d_uid)
                        self._send_json(code, payload)
                        return
                    raise OpsPreviewNotFoundError(f"Unknown DELETE path: {path}")
                except Exception as exc:
                    http_code, _ = _http_status_for_error(exc)
                    self._send_json(
                        http_code,
                        {
                            "contract_version": INTEGRATION_CONTRACT_VERSION,
                            "non_authoritative": True,
                            "error": str(exc),
                        },
                    )

        class _DisposableOpsIntegrationHTTPServer(ThreadingHTTPServer):
            allow_reuse_address = False

            def server_close(self) -> None:
                try:
                    super().server_close()
                finally:
                    if comp is not None:
                        comp.close()
                    if owned_tmp_dir is not None and not reuse_existing_db:
                        owned_tmp_dir.cleanup()

        server = _DisposableOpsIntegrationHTTPServer((host, port), _Handler)
    except OSError as exc:
        if comp is not None:
            comp.close()
        _cleanup_disposable()
        if exc.errno == errno.EADDRINUSE:
            raise OpsIntegrationPortInUseError(host, port, exc) from None
        raise
    except Exception:
        if comp is not None:
            comp.close()
        _cleanup_disposable()
        raise

    return server, comp


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run Wave 12 canonical offline operations composition server (127.0.0.1, ops-preview/0.1)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_INTEGRATION_PORT,
        help=f"Loopback TCP port (default: {DEFAULT_INTEGRATION_PORT}; use 8783 if occupied, or 0 for OS-assigned)",
    )
    parser.add_argument(
        "--coverage-mode",
        choices=("default", "partial_scan", "zero_coverage"),
        default="default",
        help="Synthetic fixture coverage mode (default: default)",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Optional explicit disposable SQLite DB path inside temporary directory",
    )
    parser.add_argument(
        "--reuse-existing-db",
        action="store_true",
        help="Reuse an existing disposable SQLite DB path inside tempdir (for restart/replay verification)",
    )
    args = parser.parse_args(argv)

    for env_key in CLI_FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            print(
                f"ERROR: Refusing to launch integration server while {env_key} is set; "
                "unset it so preview uses strictly disposable storage.",
                file=sys.stderr,
            )
            raise SystemExit(2)

    explicit_path = Path(args.db_path) if args.db_path else None
    try:
        server, comp = create_ops_integration_server(
            explicit_path,
            host=args.host,
            port=args.port,
            coverage_mode=args.coverage_mode,
            reuse_existing_db=bool(args.reuse_existing_db),
        )
    except OpsIntegrationPortInUseError as exc:
        print(f"ERROR: {exc.user_message}", file=sys.stderr)
        raise SystemExit(1) from None
    except (ValueError, FileExistsError, FileNotFoundError, PermissionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    except OSError as exc:
        detail = exc.strerror or str(exc)
        print(
            f"ERROR: Unable to bind loopback integration server on {args.host}:{args.port}: {detail}",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    actual_host, actual_port = server.server_address[:2]
    print(
        f"Rialú Wave 12 offline composition ({INTEGRATION_CONTRACT_VERSION}) running at http://{actual_host}:{actual_port}/",
        flush=True,
    )
    print(f"Canonical OPS API: http://{actual_host}:{actual_port}/api/ops/health", flush=True)
    print(f"Disposable single SQLite ledger: {comp.db_path}", flush=True)
    print(
        "Boundary: synthetic fixtures + allowlisted fake coder scripts only · "
        "authority_conferred=0 · dispatch_performed=false · Ctrl+C to stop.",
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
