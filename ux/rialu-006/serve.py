#!/usr/bin/env python3
"""Scoped loopback-only static HTTP launcher for the Rialú UX prototype (ux/rialu-006/).

Stdlib only. No production imports, no database access, no remote dependencies.
Refuses non-loopback bind hosts by default to prevent accidental network exposure.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
import sys
from pathlib import Path

ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
PROTOTYPE_DIR = Path(__file__).resolve().parent


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        sys.stderr.write(f"[rialu-ux-006] {self.address_string()} - {format % args}\n")


class ReusableTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def create_server(host: str = "127.0.0.1", port: int = 8772) -> ReusableTCPServer:
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing non-loopback host {host!r}; allowed loopback hosts: {sorted(ALLOWED_LOOPBACK_HOSTS)}"
        )
    handler = functools.partial(QuietHandler, directory=str(PROTOTYPE_DIR))
    return ReusableTCPServer((host, port), handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Serve the standalone Rialú UX prototype on loopback only."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Loopback host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8772, help="TCP port (default: 8772)")
    args = parser.parse_args(argv)

    try:
        server = create_server(host=args.host, port=args.port)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: Could not bind {args.host}:{args.port} — {exc}", file=sys.stderr)
        return 1

    actual_host, actual_port = server.server_address[:2]
    print(f"Rialú UX prototype running at http://{actual_host}:{actual_port}/")
    print(f"Serving static fixture directory: {PROTOTYPE_DIR}")
    print("Boundary: Demo data only • no live controls • loopback-only • press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Rialú UX prototype server cleanly.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
