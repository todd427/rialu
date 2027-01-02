"""Zero-dependency Python stdlib Chrome DevTools Protocol (CDP) helper for
the Wave 13 unified Rialú Command console & System application (`v2_w13_integration`).

Launches the REAL unified W13 backend (`OpsIntegrationComposition` single SQLite
ledger + Iris's read-only `PortfolioReadService`) — ZERO reliance on the legacy
`ux/rialu-006-ops/serve.py` or `preview_api.py` standalone stub.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Optional

from v2_w13_integration.app import create_w13_integrated_server

REPO_ROOT = Path(__file__).resolve().parents[2]
OPS_DIR = REPO_ROOT / "ux" / "rialu-006-ops"


class _MinimalWebSocket:
    """Minimal RFC 6455 client over loopback TCP (stdlib only)."""

    def __init__(self, host: str, port: int, path: str, timeout: float = 15.0) -> None:
        self._sock = socket.create_connection((host, port), timeout=timeout)
        self._sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self._sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake closed prematurely")
            buf += chunk
        header_bytes, self._extra = buf.split(b"\r\n\r\n", 1)
        status_line = header_bytes.split(b"\r\n", 1)[0].decode("latin1")
        if "101" not in status_line:
            raise RuntimeError(f"WebSocket handshake failed: {status_line}")
        expected = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        if expected.encode("ascii") not in header_bytes:
            raise RuntimeError("Invalid Sec-WebSocket-Accept header")

    def _recv_exact(self, n: int) -> bytes:
        out = bytearray()
        if self._extra:
            take = min(n, len(self._extra))
            out.extend(self._extra[:take])
            self._extra = self._extra[take:]
        while len(out) < n:
            chunk = self._sock.recv(n - len(out))
            if not chunk:
                raise EOFError("WebSocket connection closed")
            out.extend(chunk)
        return bytes(out)

    def send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked)

    def recv_text(self) -> str:
        chunks: list[bytes] = []
        while True:
            b1, b2 = self._recv_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else b""
            data = self._recv_exact(length)
            if masked:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if opcode == 0x8:
                raise EOFError("WebSocket closed by remote")
            if opcode == 0x9:
                self._send_pong(data)
                continue
            if opcode == 0xA:
                continue
            chunks.append(data)
            if fin:
                return b"".join(chunks).decode("utf-8")

    def _send_pong(self, payload: bytes) -> None:
        mask = os.urandom(4)
        header = bytearray([0x8A, 0x80 | len(payload)]) + bytearray(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked)

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class HeadlessChromeOpsSession:
    """Manages a loopback W13 unified server (or external URL) + headless Google Chrome CDP session."""

    def __init__(self, *, external_base_url: Optional[str] = None) -> None:
        self.chrome_bin = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        if not self.chrome_bin:
            raise RuntimeError("No Chrome/Chromium binary found on PATH")

        self._server = None
        self.comp = None
        self.provider = None
        self._http_thread = None

        if external_base_url is not None:
            self.base_url = external_base_url.rstrip("/") + "/"
            self.http_port = 0
        else:
            self._server, self.comp, self.provider = create_w13_integrated_server(host="127.0.0.1", port=0)
            self.http_port = self._server.server_address[1]
            self.base_url = f"http://127.0.0.1:{self.http_port}/"
            self._http_thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._http_thread.start()

        self._profile_dir = tempfile.mkdtemp(prefix="rialu-w13-chrome-")
        self._cdp_port = _find_free_port()
        self._proc = subprocess.Popen(
            [
                self.chrome_bin,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--disable-extensions",
                "--disable-background-networking",
                f"--user-data-dir={self._profile_dir}",
                f"--remote-debugging-port={self._cdp_port}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        ws_path = self._wait_for_page_ws()
        self._ws = _MinimalWebSocket("127.0.0.1", self._cdp_port, ws_path)
        self._cmd_id = 0
        self.console_errors: list[str] = []
        self.page_errors: list[str] = []

        self.send("Page.enable")
        self.send("Runtime.enable")
        self.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    def _wait_for_page_ws(self) -> str:
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self._cdp_port}/json/list", timeout=1.0) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                for t in targets:
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                        url = t["webSocketDebuggerUrl"]
                        return "/" + url.split("/", 3)[3]
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("Timed out waiting for Chrome DevTools endpoint")

    def send(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._cmd_id += 1
        cid = self._cmd_id
        msg = {"id": cid, "method": method}
        if params:
            msg["params"] = params
        self._ws.send_text(json.dumps(msg))
        while True:
            raw = self._ws.recv_text()
            data = json.loads(raw)
            if "method" in data:
                if data["method"] == "Runtime.exceptionThrown":
                    self.page_errors.append(json.dumps(data.get("params", {})))
                elif data["method"] == "Runtime.consoleAPICalled":
                    p = data.get("params", {})
                    if p.get("type") == "error":
                        self.console_errors.append(json.dumps(p.get("args", [])))
                continue
            if data.get("id") == cid:
                if "error" in data:
                    raise RuntimeError(f"CDP error for {method}: {data['error']}")
                return data.get("result", {})

    def navigate(self, path_or_hash: str = "") -> None:
        url = self.base_url + path_or_hash.lstrip("/")
        self.send("Page.navigate", {"url": url})
        time.sleep(0.25)
        self.wait_ready()

    def reload(self) -> None:
        self.send("Page.reload", {"ignoreCache": True})
        time.sleep(0.25)
        self.wait_ready()

    def wait_ready(self) -> None:
        for _ in range(60):
            ready = self.eval_js(
                "document.readyState === 'complete' && Boolean(document.querySelector('#view-root h1'))"
            )
            if ready:
                return
            time.sleep(0.05)

    def wait_for(self, expr: str, timeout: float = 5.0) -> Any:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            val = self.eval_js(expr)
            if val:
                return val
            time.sleep(0.05)
        raise AssertionError(f"Timed out waiting for JS condition: {expr}")

    def eval_js(self, expr: str) -> Any:
        res = self.send(
            "Runtime.evaluate",
            {
                "expression": f"(function(){{ return ({expr}); }})()",
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def exec_js(self, statements: str) -> Any:
        res = self.send(
            "Runtime.evaluate",
            {
                "expression": f"(function(){{ {statements} }})()",
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def set_viewport(self, width: int, height: int, mobile: bool = False) -> None:
        self.send(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": width,
                "height": height,
                "deviceScaleFactor": 2 if mobile else 1,
                "mobile": mobile,
            },
        )
        time.sleep(0.1)

    def emulate_media(self, color_scheme: str | None = None, reduced_motion: str | None = None) -> None:
        features = []
        if color_scheme is not None:
            features.append({"name": "prefers-color-scheme", "value": color_scheme})
        if reduced_motion is not None:
            features.append({"name": "prefers-reduced-motion", "value": reduced_motion})
        self.send("Emulation.setEmulatedMedia", {"features": features})
        time.sleep(0.1)

    def press_key(self, key: str) -> None:
        code_map = {"Escape": ("Escape", 27), "Tab": ("Tab", 9), "Enter": ("Enter", 13)}
        code, vk = code_map.get(key, (key, ord(key[0]) if len(key) == 1 else 0))
        self.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk})
        self.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})
        time.sleep(0.08)

    def capture_screenshot(self, output_path: Path, full_page: bool = False) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        params: dict[str, Any] = {"format": "png"}
        if full_page:
            metrics = self.send("Page.getLayoutMetrics")
            cs = metrics.get("cssContentSize") or metrics.get("contentSize")
            params["clip"] = {
                "x": 0,
                "y": 0,
                "width": cs["width"],
                "height": min(cs["height"], 4000),
                "scale": 1,
            }
            params["captureBeyondViewport"] = True
        res = self.send("Page.captureScreenshot", params)
        output_path.write_bytes(base64.b64decode(res["data"]))

    def close(self) -> None:
        try:
            self._ws.close()
        except Exception:
            pass
        try:
            self._proc.terminate()
            self._proc.wait(timeout=5)
        except Exception:
            try:
                self._proc.kill()
            except Exception:
                pass
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
        shutil.rmtree(self._profile_dir, ignore_errors=True)
