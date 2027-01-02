"""
v2_ops_preview/app.py — Loopback-only explicitly disposable HTTP transport and
CLI launcher for Wave 11 operations-preview (`ops-preview/0.1`).

BOUNDARY CONTRACT:
- Loopback-only (`127.0.0.1`, `localhost`, `::1`); non-loopback bind refused.
- Separate disposable SQLite ledger (private 0o700 temp dir by default;
  fail-closed on existing DBs, symlinks, `..`, repo/`/data` paths, `rialu.db`,
  pre-existing sidecars, and forbidden env vars).
- Zero v1 mounts (`main.py`, `routers/*`, `mcp_server.py`, `ws_hub.py`).
- Zero subprocess/network/provider/policy side effects.
- Safe teardown on `SIGINT`/`SIGTERM` and clean `EADDRINUSE` diagnostics
  without touching existing listeners or silently switching ports.

Launch:
    RIALU_TEST=1 TZ=UTC python3 -m v2_ops_preview.app --host 127.0.0.1 --port 8780
    # Or ephemeral loopback port:
    RIALU_TEST=1 TZ=UTC python3 -m v2_ops_preview.app --host 127.0.0.1 --port 0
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
from urllib.parse import parse_qs, urlparse

from v2_ops_preview.backend import OpsPreviewBackend
from v2_ops_preview.contracts import (
    ALLOWED_LOOPBACK_HOSTS,
    CLI_FORBIDDEN_ENV_OVERRIDES,
    CONTRACT_VERSION,
    FORBIDDEN_ENV_OVERRIDES,
    OpsPreviewAccessDeniedError,
    OpsPreviewConflictError,
    OpsPreviewExternalExecutionForbiddenError,
    OpsPreviewNotFoundError,
    OpsPreviewPortInUseError,
    OpsPreviewSecretHygieneError,
    OpsPreviewValidationError,
    resolve_preview_scope,
    utc_now,
)
from v2_ops_preview.fixtures import build_synthetic_ops_fixture_bundle
from v2_ops_preview.ledger import (
    cleanup_disposable_db_files,
    init_disposable_ops_preview_db,
    validate_and_create_disposable_ops_db_path,
)

MAX_JSON_BODY_BYTES = 256_000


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


def create_ops_preview_server(
    db_path: Optional[Path] = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8780,
    coverage_mode: str = "default",
    fixture_bundle: Optional[dict[str, Any]] = None,
    reuse_existing_db: bool = False,
) -> tuple[ThreadingHTTPServer, OpsPreviewBackend]:
    """Create a loopback-only disposable operations-preview HTTP server.

    Note: `reuse_existing_db=True` is permitted ONLY for explicit restart/replay
    tests pointing at an already-validated disposable SQLite file inside tempdir.
    """
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Operations preview refuses non-loopback host {host!r}; use 127.0.0.1, localhost, or ::1."
        )
    if isinstance(port, bool) or not isinstance(port, int) or port < 0 or port > 65535:
        raise ValueError(
            f"Invalid loopback TCP port {port!r}; expected integer between 0 and 65535."
        )

    for env_key in FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            raise ValueError(
                f"Refusing environment override {env_key!r}; ops preview uses strictly disposable storage."
            )

    bundle = (
        fixture_bundle
        if fixture_bundle is not None
        else build_synthetic_ops_fixture_bundle(coverage_mode=coverage_mode)
    )

    owned_tmp_dir = None
    if reuse_existing_db and db_path is not None:
        resolved_path = Path(db_path).resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"Expected existing disposable DB for restart: {resolved_path}")
    else:
        resolved_path, owned_tmp_dir = validate_and_create_disposable_ops_db_path(db_path)

    def _cleanup_disposable() -> None:
        if reuse_existing_db:
            return
        if owned_tmp_dir is not None:
            owned_tmp_dir.cleanup()
        else:
            cleanup_disposable_db_files(resolved_path)

    try:
        if not reuse_existing_db:
            init_disposable_ops_preview_db(resolved_path, bundle, _already_created=True)
        backend = OpsPreviewBackend(resolved_path, fixture_bundle=bundle)

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Ops-Preview-Contract", CONTRACT_VERSION)
                self.end_headers()
                self.wfile.write(raw)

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

            def _scope_header_or_query(self, qs: dict[str, list[str]]) -> str:
                # Server-side scope selection for local disposable preview; never trusts client-supplied role fields
                if "scope" in qs and qs["scope"]:
                    return qs["scope"][0]
                hdr = self.headers.get("X-Preview-Scope")
                if hdr:
                    return hdr
                return "owner"

            def _send_post_error(
                self,
                exc: Exception,
                scope_raw: str,
                request_uid: Optional[str],
            ) -> None:
                http_code, post_status = _http_status_for_error(exc)
                try:
                    scope_dict = resolve_preview_scope(scope_raw).to_dict()
                except Exception:
                    scope_dict = {
                        "selected": str(scope_raw),
                        "actor_id": "unverified",
                        "actor_role": "denied",
                        "allowed_classifications": [],
                        "synthetic_identity": True,
                        "browser_security_boundary": False,
                    }
                rev = getattr(exc, "current_revision", None)
                payload = {
                    "contract_version": CONTRACT_VERSION,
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
                self._send_json(http_code, payload)

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                scope = self._scope_header_or_query(qs)
                try:
                    if path in {"/", "/health"}:
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "contract_version": CONTRACT_VERSION,
                                "service": "v2_ops_preview",
                                "non_authoritative": True,
                                "synthetic_only": True,
                                "authority_conferred": 0,
                                "dispatch_performed": False,
                                "coverage_mode": backend.fixture_bundle.get("coverage_mode", "default"),
                                "paths": [
                                    "GET /portfolio",
                                    "GET /portfolio/projects/<project_uid>",
                                    "GET /portfolio/briefs/<brief_uid>",
                                    "GET /sessions",
                                    "GET /workers",
                                    "GET /decisions",
                                    "GET /decisions/export",
                                    "GET /receipts/<receipt_uid>",
                                    "GET /workspace-bridge/p04a",
                                    "GET /workspace-bridge/ideas",
                                    "GET /workspace-bridge/research",
                                    "GET /workspace-bridge/export/<investigation_uid>",
                                    "POST /review-intents",
                                    "POST /work-intents",
                                    "POST /session-intents",
                                    "POST /auth-intents",
                                    "POST /drafts",
                                    "DELETE /drafts/<draft_uid>",
                                ],
                            },
                        )
                        return
                    if path == "/portfolio":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_portfolio(
                                scope,
                                programme_uid=(qs.get("programme_uid") or [None])[0],
                                project_uid=(qs.get("project_uid") or [None])[0],
                                query=(qs.get("q") or [""])[0],
                                view=(qs.get("view") or ["all"])[0],
                                as_of_utc=(qs.get("as_of_utc") or [None])[0],
                            ),
                        )
                        return
                    if path.startswith("/portfolio/projects/"):
                        p_uid = path.removeprefix("/portfolio/projects/")
                        self._send_json(HTTPStatus.OK, backend.handle_get_project_detail(scope, p_uid))
                        return
                    if path.startswith("/portfolio/briefs/"):
                        b_uid = path.removeprefix("/portfolio/briefs/")
                        self._send_json(HTTPStatus.OK, backend.handle_get_brief_detail(scope, b_uid))
                        return
                    if path == "/sessions":
                        self._send_json(HTTPStatus.OK, backend.handle_get_sessions(scope))
                        return
                    if path == "/workers":
                        self._send_json(HTTPStatus.OK, backend.handle_get_workers(scope))
                        return
                    if path == "/decisions":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_decisions(
                                scope,
                                brief_uid=(qs.get("brief_uid") or [None])[0],
                                project_uid=(qs.get("project_uid") or [None])[0],
                                disposition=(qs.get("disposition") or [None])[0],
                            ),
                        )
                        return
                    if path == "/decisions/export":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_decisions_export(
                                scope,
                                brief_uid=(qs.get("brief_uid") or [None])[0],
                            ),
                        )
                        return
                    if path.startswith("/receipts/"):
                        rcpt_uid = path.removeprefix("/receipts/")
                        self._send_json(HTTPStatus.OK, backend.handle_get_receipt(scope, rcpt_uid))
                        return
                    if path == "/workspace-bridge/p04a":
                        self._send_json(HTTPStatus.OK, backend.handle_get_w9_p04a(scope))
                        return
                    if path == "/workspace-bridge/ideas":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_w9_ideas(
                                scope,
                                query=(qs.get("q") or [""])[0],
                                tag=(qs.get("tag") or [None])[0],
                            ),
                        )
                        return
                    if path == "/workspace-bridge/research":
                        self._send_json(
                            HTTPStatus.OK,
                            backend.handle_get_w9_research(
                                scope,
                                investigation_uid=(qs.get("investigation_uid") or [None])[0],
                            ),
                        )
                        return
                    if path.startswith("/workspace-bridge/export/"):
                        inv_uid = path.removeprefix("/workspace-bridge/export/")
                        fmt = (qs.get("format") or ["markdown"])[0]
                        self._send_json(HTTPStatus.OK, backend.handle_get_w9_export(scope, inv_uid, fmt=fmt))
                        return
                    self._send_json(
                        HTTPStatus.NOT_FOUND,
                        {
                            "contract_version": CONTRACT_VERSION,
                            "error": f"Unknown ops preview path: {path}",
                        },
                    )
                except Exception as exc:
                    http_code, _ = _http_status_for_error(exc)
                    self._send_json(
                        http_code,
                        {
                            "contract_version": CONTRACT_VERSION,
                            "non_authoritative": True,
                            "error": str(exc),
                        },
                    )

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                scope = self._scope_header_or_query(qs)
                req_uid: Optional[str] = None
                try:
                    body = self._read_json_body()
                    if isinstance(body.get("request_uid"), str):
                        req_uid = body["request_uid"]
                    if path == "/review-intents":
                        code, payload = backend.handle_post_review_intent(scope, body)
                        self._send_json(code, payload)
                        return
                    if path == "/work-intents":
                        code, payload = backend.handle_post_work_intent(scope, body)
                        self._send_json(code, payload)
                        return
                    if path == "/session-intents":
                        code, payload = backend.handle_post_session_intent(scope, body)
                        self._send_json(code, payload)
                        return
                    if path == "/auth-intents":
                        code, payload = backend.handle_post_auth_intent(scope, body)
                        self._send_json(code, payload)
                        return
                    if path == "/drafts":
                        code, payload = backend.handle_post_draft(scope, body)
                        self._send_json(code, payload)
                        return
                    raise OpsPreviewNotFoundError(f"Unknown ops preview POST path: {path}")
                except Exception as exc:
                    self._send_post_error(exc, scope, req_uid)

            def do_DELETE(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)
                scope = self._scope_header_or_query(qs)
                try:
                    if path.startswith("/drafts/"):
                        draft_uid = path.removeprefix("/drafts/")
                        code, payload = backend.handle_cancel_draft(scope, draft_uid)
                        self._send_json(code, payload)
                        return
                    raise OpsPreviewNotFoundError(f"Unknown ops preview DELETE path: {path}")
                except Exception as exc:
                    http_code, _ = _http_status_for_error(exc)
                    self._send_json(
                        http_code,
                        {
                            "contract_version": CONTRACT_VERSION,
                            "non_authoritative": True,
                            "error": str(exc),
                        },
                    )

        class _DisposableOpsPreviewHTTPServer(ThreadingHTTPServer):
            allow_reuse_address = False

            def server_close(self) -> None:
                try:
                    super().server_close()
                finally:
                    if owned_tmp_dir is not None and not reuse_existing_db:
                        owned_tmp_dir.cleanup()

        server = _DisposableOpsPreviewHTTPServer((host, port), _Handler)
    except OSError as exc:
        _cleanup_disposable()
        if exc.errno == errno.EADDRINUSE:
            raise OpsPreviewPortInUseError(host, port, exc) from None
        raise
    except Exception:
        _cleanup_disposable()
        raise

    return server, backend


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run disposable Wave 11 operations-preview HTTP seam (127.0.0.1, ops-preview/0.1)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=8780,
        help="Loopback TCP port (default: 8780; use 8781 if occupied, or 0 for OS-assigned port)",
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
        help="Optional explicit new disposable SQLite DB path inside temporary directory",
    )
    args = parser.parse_args(argv)

    for env_key in CLI_FORBIDDEN_ENV_OVERRIDES:
        if os.environ.get(env_key):
            print(
                f"ERROR: Refusing to launch ops preview while {env_key} is set; "
                "unset it so preview uses strictly disposable storage.",
                file=sys.stderr,
            )
            raise SystemExit(2)

    explicit_path = Path(args.db_path) if args.db_path else None
    try:
        server, backend = create_ops_preview_server(
            explicit_path,
            host=args.host,
            port=args.port,
            coverage_mode=args.coverage_mode,
        )
    except OpsPreviewPortInUseError as exc:
        print(f"ERROR: {exc.user_message}", file=sys.stderr)
        raise SystemExit(1) from None
    except (ValueError, FileExistsError, PermissionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    except OSError as exc:
        detail = exc.strerror or str(exc)
        print(
            f"ERROR: Unable to bind loopback ops preview server on {args.host}:{args.port}: {detail}",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    actual_host, actual_port = server.server_address[:2]
    print(
        f"Rialú Wave 11 ops-preview ({CONTRACT_VERSION}) running at http://{actual_host}:{actual_port}/",
        flush=True,
    )
    print(f"Disposable preview SQLite ledger: {backend.db_path}", flush=True)
    print(
        "Boundary: synthetic fixtures only · non-authoritative DEC-001 proposals · "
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
