"""Experimental public-page renderer transport using local Edge/Chrome headless.

Modern Chromium/Edge on Windows launches browser child processes for headless
rendering; `--dump-dom` may return immediately from the launcher with empty
stdout. This transport therefore starts a fresh headless browser with a
temporary user-data-dir and a DevTools port, navigates the tab with the
standard Chrome DevTools Protocol, waits for document.readyState=complete and
reads the rendered documentElement.outerHTML. No login, cookies, CAPTCHA/WAF
bypass or persistent profile is used. robots.txt still goes through httpx.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import secrets
import shutil
import struct
import time
import urllib.request
from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit

from .crawler.transport import HttpResponse, HttpTransport, TransportError, TransportTimeout


class _BrowserResponse:
    __slots__ = ("_body", "_headers")

    def __init__(self, body: bytes) -> None:
        self._body = body
        self._headers = {"content-type": "text/html; charset=utf-8"}

    @property
    def status_code(self) -> int:
        return 200

    @property
    def headers(self) -> Mapping[str, str]:
        return self._headers

    async def aiter_bytes(self) -> AsyncIterator[bytes]:
        if self._body:
            yield self._body


class _WebSocket:
    """Minimal RFC6455 client sufficient for localhost CDP (text frames + ping)."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.reader = reader
        self.writer = writer
        self._fragments: list[bytes] = []

    @classmethod
    async def connect(cls, url: str, timeout: float) -> "_WebSocket":
        parsed = urlsplit(url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        request = (
            f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        writer.write(request.encode("ascii"))
        await writer.drain()
        status = await asyncio.wait_for(reader.readline(), timeout=timeout)
        if b" 101 " not in status:
            writer.close()
            raise TransportError("CDP websocket upgrade failed: " + status.decode("latin1", errors="replace").strip())
        while True:
            line = await asyncio.wait_for(reader.readline(), timeout=timeout)
            if line in (b"\r\n", b"\n", b""):
                break
        return cls(reader, writer)

    async def send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        length = len(payload)
        header = bytearray([0x81])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.writer.write(bytes(header) + masked)
        await self.writer.drain()

    async def _send_control(self, opcode: int, payload: bytes = b"") -> None:
        mask = os.urandom(4)
        header = bytearray([0x80 | opcode])
        if len(payload) < 126:
            header.append(0x80 | len(payload))
        else:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", len(payload)))
        header.extend(mask)
        self.writer.write(bytes(header) + bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload)))
        await self.writer.drain()

    async def recv_text(self, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("CDP websocket read timeout")
            head = await asyncio.wait_for(self.reader.readexactly(2), timeout=remaining)
            first, second = head[0], head[1]
            opcode = first & 0x0F
            masked = bool(second & 0x80)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack("!H", await asyncio.wait_for(self.reader.readexactly(2), timeout=remaining))[0]
            elif length == 127:
                length = struct.unpack("!Q", await asyncio.wait_for(self.reader.readexactly(8), timeout=remaining))[0]
            mask = await asyncio.wait_for(self.reader.readexactly(4), timeout=remaining) if masked else b""
            payload = await asyncio.wait_for(self.reader.readexactly(length), timeout=remaining) if length else b""
            if masked:
                payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
            if opcode == 0x9:  # ping
                await self._send_control(0xA, payload)
                continue
            if opcode == 0xA:  # pong
                continue
            if opcode == 0x8:
                raise ConnectionError("CDP websocket closed")
            if opcode in (0x1, 0x2):
                self._fragments = [payload]
            elif opcode == 0x0:
                self._fragments.append(payload)
            if (first & 0x80) == 0:
                continue
            data = b"".join(self._fragments)
            self._fragments = []
            return data.decode("utf-8", errors="replace")

    async def aclose(self) -> None:
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass


def _http_json(url: str, timeout: float = 3.0):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class BrowserTransport:
    """Hybrid transport: robots/httpx fallback + headless CDP DOM for public pages."""

    def __init__(
        self,
        browser_path: str,
        profile_dir: Path,
        fallback: HttpTransport,
        *,
        timeout_seconds: float = 30.0,
        max_bytes: int = 5 * 1024 * 1024,
    ) -> None:
        self._browser = Path(browser_path)
        self._profile = Path(profile_dir)
        self._fallback = fallback
        self._timeout = max(8.0, min(float(timeout_seconds), 120.0))
        self._max_bytes = max_bytes

    def stream(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
    ) -> AbstractAsyncContextManager[HttpResponse]:
        if method.upper() != "GET":
            raise ValueError("browser transport only permits GET")
        path = url.split("?", 1)[0].rstrip("/").lower()
        if path.endswith("/robots.txt"):
            return self._fallback.stream(method, url, headers=headers)
        return self._render(url)

    @asynccontextmanager
    async def _render(self, url: str) -> AsyncIterator[HttpResponse]:
        if not self._browser.is_file():
            raise TransportError("browser_missing: " + str(self._browser))
        try:
            body = await self._render_via_cdp(url)
        except asyncio.CancelledError:
            raise
        except TransportError:
            raise
        except TimeoutError as exc:
            raise TransportTimeout(f"browser render timeout: {url}") from exc
        except Exception as exc:
            raise TransportError("browser_render_failed: " + str(exc)[:240]) from exc
        if not body or not body.strip():
            raise TransportError("browser_render_empty: public page returned no DOM")
        if len(body) > self._max_bytes:
            raise TransportError("browser_render_too_large")
        yield _BrowserResponse(body)

    def _command(self) -> list[str]:
        return [
            str(self._browser),
            "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--disable-background-networking", "--disable-sync",
            "--metrics-recording-only", "--mute-audio", "--hide-scrollbars", "--no-sandbox",
            "--remote-debugging-port=0", "--user-data-dir=" + str(self._profile), "about:blank",
        ]

    async def _render_via_cdp(self, url: str) -> bytes:
        self._profile.mkdir(parents=True, exist_ok=True)
        launcher = await asyncio.create_subprocess_exec(
            *self._command(), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            cwd=str(self._profile),
        )
        websocket = None
        port_file = self._profile / "DevToolsActivePort"
        deadline = time.monotonic() + min(self._timeout, 20.0)
        port = 0
        try:
            while time.monotonic() < deadline:
                if port_file.is_file():
                    try:
                        lines = port_file.read_text(encoding="ascii", errors="replace").splitlines()
                        if lines and lines[0].strip().isdigit():
                            port = int(lines[0].strip())
                            break
                    except OSError:
                        pass
                if launcher.returncode is not None and not port:
                    # The Windows launcher may exit while a child browser continues;
                    # keep polling for DevToolsActivePort until the deadline.
                    pass
                await asyncio.sleep(0.1)
            if not port:
                raise TransportTimeout("browser did not expose a DevTools port")
            target = None
            info = None
            for _ in range(50):
                try:
                    info = await asyncio.to_thread(_http_json, f"http://127.0.0.1:{port}/json/list")
                    pages = [item for item in info if item.get("type") == "page" and item.get("webSocketDebuggerUrl")]
                    if pages:
                        target = pages[0]
                        break
                except Exception:
                    pass
                await asyncio.sleep(0.1)
            if target is None:
                raise TransportError("browser CDP target unavailable")
            websocket = await _WebSocket.connect(target["webSocketDebuggerUrl"], min(self._timeout, 10.0))
            request_id = 0

            async def call(method: str, params: dict | None = None) -> dict:
                nonlocal request_id
                request_id += 1
                await websocket.send_text(json.dumps({"id": request_id, "method": method, "params": params or {}}))
                while True:
                    message = json.loads(await websocket.recv_text(min(self._timeout, 15.0)))
                    if message.get("id") == request_id:
                        if "error" in message:
                            raise TransportError(f"CDP {method} failed: {message['error']}")
                        return message.get("result", {})

            await call("Page.enable")
            await call("Runtime.enable")
            await call("Page.navigate", {"url": url})
            # Wait for load + JS execution. Poll readyState; then a small settle period.
            state_deadline = time.monotonic() + min(self._timeout, 20.0)
            while time.monotonic() < state_deadline:
                await asyncio.sleep(0.2)
                result = await call("Runtime.evaluate", {"expression": "document.readyState", "returnByValue": True})
                value = result.get("result", {}).get("value")
                if value == "complete":
                    break
            await asyncio.sleep(0.5)
            dom = await call("Runtime.evaluate", {
                "expression": "document.documentElement ? document.documentElement.outerHTML : ''",
                "returnByValue": True,
            })
            html = str(dom.get("result", {}).get("value") or "")
            if not html.strip():
                raise TransportError("browser_render_empty: public page returned no DOM (may need login/CAPTCHA/JS timeout)")
            return ("<!doctype html>\n" + html).encode("utf-8")
        finally:
            if websocket is not None:
                try:
                    await websocket.send_text(json.dumps({"id": 999999, "method": "Browser.close"}))
                    await asyncio.sleep(0.2)
                except Exception:
                    pass
                await websocket.aclose()
            try:
                if launcher.returncode is None:
                    launcher.kill()
                    await launcher.wait()
            except Exception:
                pass
            await asyncio.sleep(0.2)
            shutil.rmtree(self._profile, ignore_errors=True)

    async def aclose(self) -> None:
        try:
            await self._fallback.aclose()
        finally:
            shutil.rmtree(self._profile, ignore_errors=True)
