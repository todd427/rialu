#!/usr/bin/env python3
"""Port-safe loopback-only launcher for RIALU-006-UX-002 (ux/rialu-006-ops/).

Stdlib only. Serves static workspace files and the disposable Wave 11
ops-preview/0.1 JSON seam over loopback only. Refuses non-loopback binds.
Uses a disposable temporary state file; never touches production DB or Git repo.
"""

from __future__ import annotations

import argparse
import errno
import http.server
import json
import os
import shutil
import socketserver
import sys
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

OPS_DIR = Path(__file__).resolve().parent
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))

from preview_api import PreviewStore  # noqa: E402

ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
DEFAULT_PORT = 8773
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


class ReusableTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def _make_handler(store: PreviewStore):
    class OpsPreviewHandler(http.server.BaseHTTPRequestHandler):
        def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, data: Any) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send_bytes(status, "application/json; charset=utf-8", body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length > 1_048_576:
                raise ValueError("Payload too large")
            raw = self.rfile.read(length) if length else b"{}"
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("JSON object expected")
            return parsed

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            sys.stderr.write(f"[rialu-ux-006-ops] {self.address_string()} - {format % args}\n")

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path in STATIC_FILES:
                fname, ctype = STATIC_FILES[path]
                target = OPS_DIR / fname
                if not target.exists():
                    self._send_bytes(404, "text/plain; charset=utf-8", b"Not found")
                    return
                self._send_bytes(200, ctype, target.read_bytes())
                return

            if path == "/portfolio":
                self._send_json(
                    200,
                    store.get_portfolio(
                        programme=(qs.get("programme") or ["all"])[0],
                        project_uid=(qs.get("project") or ["all"])[0],
                        query=(qs.get("q") or [""])[0],
                    ),
                )
                return
            if path.startswith("/projects/"):
                uid = urllib.parse.unquote(path[len("/projects/"):])
                st, data = store.get_project_detail(uid)
                self._send_json(st, data)
                return
            if path.startswith("/briefs/"):
                uid = urllib.parse.unquote(path[len("/briefs/"):])
                st, data = store.get_brief_detail(uid)
                self._send_json(st, data)
                return
            if path == "/sessions":
                self._send_json(200, store.get_sessions())
                return
            if path == "/workers":
                self._send_json(
                    200,
                    store.get_workers(
                        profile=(qs.get("profile") or ["standard_coding"])[0],
                        worker=(qs.get("worker") or ["auto"])[0],
                    ),
                )
                return
            if path == "/decisions":
                self._send_json(200, store.get_decisions())
                return
            if path == "/ideas":
                self._send_json(200, store.get_ideas())
                return
            if path == "/research":
                self._send_json(200, store.get_research())
                return
            if path == "/operations/alerts":
                self._send_json(200, store.get_p04a_alerts())
                return
            if path == "/incoming":
                self._send_json(200, store.get_incoming())
                return
            if path == "/export":
                fmt = (qs.get("format") or ["json"])[0]
                ctype, text = store.get_export(fmt=fmt)
                self._send_bytes(200, ctype, text.encode("utf-8"))
                return

            self._send_json(404, {"error": f"Unknown preview route: {path}"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            try:
                payload = self._read_json()
            except Exception as exc:
                self._send_json(400, {"error": f"Invalid JSON payload: {exc}"})
                return

            if path == "/review-intents":
                st, data = store.post_review_intent(payload)
                self._send_json(st, data)
                return
            if path == "/work-intents":
                st, data = store.post_work_intent(payload)
                self._send_json(st, data)
                return
            if path == "/session-intents":
                st, data = store.post_session_intent(payload)
                self._send_json(st, data)
                return
            if path == "/auth-intents":
                st, data = store.post_auth_intent(payload)
                self._send_json(st, data)
                return
            if path == "/ideas":
                st, data = store.post_idea(payload)
                self._send_json(st, data)
                return
            if path.startswith("/operations/alerts/") and path.endswith("/review"):
                uid = urllib.parse.unquote(path[len("/operations/alerts/"):-len("/review")])
                st, data = store.post_p04a_review(uid, payload)
                self._send_json(st, data)
                return
            if path.startswith("/preview/sessions/") and path.endswith("/complete-turn"):
                uid = urllib.parse.unquote(path[len("/preview/sessions/"):-len("/complete-turn")])
                st, data = store.simulate_session_turn_complete(uid)
                self._send_json(st, data)
                return
            if path == "/preview/scope":
                st, data = store.set_scope(str(payload.get("scope") or ""))
                self._send_json(st, data)
                return
            if path == "/preview/reset":
                self._send_json(200, store.reset())
                return

            self._send_json(404, {"error": f"Unknown preview POST route: {path}"})

    return OpsPreviewHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = DEFAULT_PORT,
    state_dir: Path | None = None,
    port_fallback: bool = False,
) -> tuple[ReusableTCPServer, PreviewStore, Path, bool]:
    """Create loopback-only server with isolated disposable state directory."""
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing non-loopback host {host!r}; allowed loopback hosts: {sorted(ALLOWED_LOOPBACK_HOSTS)}"
        )
    ephemeral_dir = state_dir is None
    actual_state_dir = Path(tempfile.mkdtemp(prefix="rialu-ops-preview-")) if ephemeral_dir else Path(state_dir)
    actual_state_dir.mkdir(parents=True, exist_ok=True)
    store = PreviewStore(actual_state_dir / "preview_state.json")
    handler = _make_handler(store)

    try:
        server = ReusableTCPServer((host, port), handler)
    except OSError as exc:
        if port_fallback and port != 0 and exc.errno == errno.EADDRINUSE:
            server = ReusableTCPServer((host, 0), handler)
        else:
            if ephemeral_dir:
                shutil.rmtree(actual_state_dir, ignore_errors=True)
            raise
    return server, store, actual_state_dir, ephemeral_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Serve the RIALU-006-UX-002 action-first operational workspace preview on loopback only."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"TCP port (default: {DEFAULT_PORT}; 0 for ephemeral)")
    parser.add_argument("--port-fallback", action="store_true", help="Automatically select a free loopback port if --port is in use")
    parser.add_argument("--state-dir", default=None, help="Optional isolated temporary state directory for restart persistence")
    args = parser.parse_args(argv)

    # Clear production DB env pointers in child process defensively
    for env_key in ("RIALU_DB", "RIALU_DEMO_DB", "RIALU_WORKSPACE_DB"):
        os.environ.pop(env_key, None)

    try:
        server, _store, state_dir, ephemeral = create_server(
            host=args.host,
            port=args.port,
            state_dir=Path(args.state_dir) if args.state_dir else None,
            port_fallback=args.port_fallback,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: Could not bind {args.host}:{args.port} — {exc}", file=sys.stderr)
        return 1

    actual_host, actual_port = server.server_address[:2]
    print(f"Rialú Wave 11 Ops Preview running at http://{actual_host}:{actual_port}/")
    print(f"Disposable state directory: {state_dir}")
    print(f"SSH tunnel from local workstation: ssh -N -L {actual_port}:127.0.0.1:{actual_port} <user>@tulip")
    print("Boundary: ops-preview/0.1 synthetic fixtures only • authority_conferred=0 • no live dispatch • loopback-only")
    print("Stop procedure: Press Ctrl+C (or send SIGINT/SIGTERM) to shut down cleanly.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Rialú Wave 11 Ops Preview cleanly.")
    finally:
        server.server_close()
        if ephemeral:
            shutil.rmtree(state_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
