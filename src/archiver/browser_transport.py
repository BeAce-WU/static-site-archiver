"""Experimental public-page renderer transport using local Edge/Chrome headless.

No login, cookies, CAPTCHA/WAF bypass or persistent profile is used: each task
gets a fresh temporary user-data-dir inside the app's data directory and the
browser is invoked with --dump-dom for the requested public URL. robots.txt is
still fetched with the normal httpx transport so the crawler's robots policy,
pacing, scope and limits remain in force unless the user explicitly enabled the
full/experimental mode option to ignore robots.
"""

from __future__ import annotations

import asyncio
import shutil
from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path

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


class BrowserTransport:
    """Hybrid transport: robots/httpx fallback + headless browser DOM for pages."""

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
        self._timeout = max(5.0, min(float(timeout_seconds), 120.0))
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
        self._profile.mkdir(parents=True, exist_ok=True)
        args = [
            str(self._browser),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--disable-background-networking",
            "--disable-sync",
            "--metrics-recording-only",
            "--mute-audio",
            "--hide-scrollbars",
            "--user-data-dir=" + str(self._profile),
            "--virtual-time-budget=5000",
            "--dump-dom",
            url,
        ]
        process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(self._profile),
        )
        try:
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=self._timeout)
            except asyncio.TimeoutError as exc:
                process.kill()
                await process.wait()
                raise TransportTimeout(f"browser render timeout: {url}") from exc
            except asyncio.CancelledError:
                process.kill()
                await process.wait()
                raise
            if process.returncode != 0:
                detail = (stderr or b"").decode("utf-8", errors="replace").strip().splitlines()
                tail = detail[-1][:240] if detail else str(process.returncode)
                raise TransportError("browser_render_failed: " + tail)
            body = stdout or b""
            if not body.strip():
                raise TransportError("browser_render_empty: public page returned no DOM (may need login/CAPTCHA/JS timeout)")
            if len(body) > self._max_bytes:
                raise TransportError("browser_render_too_large")
            yield _BrowserResponse(body)
        finally:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                try:
                    await process.wait()
                except Exception:
                    pass

    async def aclose(self) -> None:
        try:
            await self._fallback.aclose()
        finally:
            shutil.rmtree(self._profile, ignore_errors=True)
