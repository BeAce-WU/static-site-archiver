"""``httpx`` implementation of the crawler's HTTP transport boundary.

This is the only crawler module that imports a third-party HTTP library.
Redirects are returned to the engine instead of followed automatically, and
the client is deliberately configured without ambient credentials, cookie
persistence, proxies or disabled TLS verification.
"""

from __future__ import annotations

import math
from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from urllib.parse import urlsplit

import httpx

from archiver import bench as _bench
from archiver.ssl_context import get_shared_ssl_context
from .config import CrawlConfig
from .transport import HttpResponse, TransportError, TransportTimeout


_FORBIDDEN_HEADERS = frozenset(
    {"cookie", "cookie2", "authorization", "proxy-authorization"}
)


class _HttpxResponse:
    """Expose only the small response surface the crawl engine needs."""

    __slots__ = ("_response",)

    def __init__(self, response: httpx.Response) -> None:
        self._response = response

    @property
    def status_code(self) -> int:
        return self._response.status_code

    @property
    def headers(self) -> Mapping[str, str]:
        return self._response.headers

    async def aiter_bytes(self) -> AsyncIterator[bytes]:
        try:
            async for chunk in self._response.aiter_bytes():
                if chunk:
                    yield bytes(chunk)
        except httpx.TimeoutException as exc:
            raise TransportTimeout(_describe(exc)) from exc
        except httpx.HTTPError as exc:
            raise TransportError(_describe(exc)) from exc
        except OSError as exc:
            raise TransportError(_describe(exc)) from exc


class HttpxTransport:
    """Single-flight, cookie-free HTTP transport using the pinned httpx.

    The engine serialises calls.  This adapter rejects state-changing methods
    and credential headers, clears httpx's in-memory cookie jar around every
    request, ignores ambient proxy/auth configuration and always verifies TLS
    certificates.
    """

    __slots__ = ("_timeout_seconds", "_client")

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
            raise ValueError("timeout_seconds must be finite and positive")
        timeout = float(timeout_seconds)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout_seconds must be finite and positive")
        self._timeout_seconds = timeout
        _client_started = _bench.now()
        self._client = httpx.AsyncClient(
            follow_redirects=False,
            timeout=httpx.Timeout(timeout),
            trust_env=False,
            verify=get_shared_ssl_context(),
            auth=None,
            cookies=None,
        )
        _bench.record("http.client_build", _bench.now() - _client_started)

    @classmethod
    def from_config(cls, config: CrawlConfig) -> HttpxTransport:
        """Build a transport whose timeout matches a validated crawl config."""

        return cls(timeout_seconds=config.timeout_seconds)

    @property
    def timeout_seconds(self) -> float:
        return self._timeout_seconds

    def stream(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
    ) -> AbstractAsyncContextManager[HttpResponse]:
        return self._stream(method, url, headers)

    @asynccontextmanager
    async def _stream(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
    ) -> AsyncIterator[HttpResponse]:
        if method.upper() != "GET":
            raise ValueError("the static crawler transport only permits GET")
        for name in headers:
            if name.lower() in _FORBIDDEN_HEADERS:
                raise ValueError(f"header {name!r} is not allowed on crawler requests")
        parts = urlsplit(url)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            raise ValueError("URL must be an absolute HTTP(S) URL")
        if parts.username is not None or parts.password is not None or "@" in parts.netloc:
            raise ValueError("URLs with embedded credentials are not allowed")

        # httpx extracts Set-Cookie into its client jar even when redirects are
        # disabled.  Never let a previous response contribute a Cookie header.
        self._client.cookies.clear()
        try:
            async with self._client.stream(
                "GET",
                url,
                headers=dict(headers),
                follow_redirects=False,
            ) as response:
                yield _HttpxResponse(response)
        except httpx.TimeoutException as exc:
            raise TransportTimeout(_describe(exc)) from exc
        except httpx.HTTPError as exc:
            raise TransportError(_describe(exc)) from exc
        except OSError as exc:
            raise TransportError(_describe(exc)) from exc
        finally:
            self._client.cookies.clear()

    async def aclose(self) -> None:
        await self._client.aclose()


def _describe(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"[:240]
