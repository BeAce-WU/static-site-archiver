"""In-memory fixtures for crawler tests; no sockets, DNS or third-party packages."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from archiver.crawler.config import CrawlConfig


PUBLIC_IPV4 = "93.184.216.34"
PUBLIC_IPV6 = "2606:4700:4700::1111"


class FakeClock:
    """Deterministic monotonic clock whose async sleep advances time."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleep_calls: list[float] = []

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds

    async def sleep(self, seconds: float) -> None:
        self.sleep_calls.append(seconds)
        self.now += seconds


async def public_resolver(host: str, port: int) -> tuple[str, ...]:
    return (PUBLIC_IPV4,)


async def loopback_resolver(host: str, port: int) -> tuple[str, ...]:
    """Resolver double for loopback-only integration tests."""

    return ("127.0.0.1",)


class FakeRobotsRules:
    """Minimal rules object implementing the RobotsRules protocol."""

    def __init__(
        self,
        allow: Callable[[str], bool] | None = None,
        *,
        delay: float | None = None,
    ) -> None:
        self._allow = allow or (lambda url: True)
        self._delay = delay
        self.checked_urls: list[str] = []

    def allows(self, url: str) -> bool:
        self.checked_urls.append(url)
        return bool(self._allow(url))

    def crawl_delay_seconds(self) -> float | None:
        return self._delay


class FakeRobotsParser:
    """Deterministic parser double, optionally raising to emulate a bad file."""

    def __init__(
        self,
        rules: FakeRobotsRules | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.rules = rules or FakeRobotsRules()
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def parse(self, content: str, user_agent: str) -> FakeRobotsRules:
        self.calls.append((content, user_agent))
        if self.error is not None:
            raise self.error
        return self.rules


@dataclass
class FakeResponse:
    status_code: int = 200
    headers: dict[str, str] = field(default_factory=dict)
    chunks: tuple[bytes, ...] = ()
    error: BaseException | None = None
    closed: bool = False

    async def aiter_bytes(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            yield chunk
        if self.error is not None:
            raise self.error


@dataclass(frozen=True)
class RecordedRequest:
    method: str
    url: str
    headers: dict[str, str]


class _StreamContext(AbstractAsyncContextManager[Any]):
    def __init__(
        self,
        transport: ScriptedTransport,
        method: str,
        url: str,
        headers: Mapping[str, str],
    ) -> None:
        self._transport = transport
        self._method = method
        self._url = url
        self._headers = dict(headers)
        self._response: FakeResponse | None = None

    async def __aenter__(self) -> FakeResponse:
        self._transport.requests.append(
            RecordedRequest(self._method, self._url, dict(self._headers))
        )
        self._transport.active += 1
        self._transport.max_active = max(self._transport.max_active, self._transport.active)
        reply = self._transport._take(self._url)
        if isinstance(reply, BaseException):
            self._transport.active -= 1
            raise reply
        self._response = reply
        return reply

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        try:
            if self._response is not None:
                self._response.closed = True
        finally:
            self._transport.active -= 1


class ScriptedTransport:
    """One-shot URL routes returning fake responses or raising transport errors."""

    def __init__(
        self,
        routes: Mapping[str, FakeResponse | BaseException | Sequence[FakeResponse | BaseException]],
    ) -> None:
        self._routes: dict[str, deque[FakeResponse | BaseException]] = {}
        for url, reply in routes.items():
            if isinstance(reply, (FakeResponse, BaseException)):
                replies = [reply]
            else:
                replies = list(reply)
            self._routes[url] = deque(replies)
        self.requests: list[RecordedRequest] = []
        self.active = 0
        self.max_active = 0
        self.closed = False

    def _take(self, url: str) -> FakeResponse | BaseException:
        queue = self._routes.get(url)
        if not queue:
            raise AssertionError(f"unexpected or repeated request: {url}")
        return queue.popleft()

    def stream(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
    ) -> _StreamContext:
        return _StreamContext(self, method, url, headers)

    async def aclose(self) -> None:
        self.closed = True


def make_config(**overrides: Any) -> CrawlConfig:
    values: dict[str, Any] = {
        "start_url": "https://example.test/docs/",
        "request_interval_seconds": 1.5,
    }
    values.update(overrides)
    return CrawlConfig(**values)


def html_response(
    body: str,
    *,
    status: int = 200,
    content_type: str = "text/html; charset=utf-8",
    headers: Mapping[str, str] | None = None,
    chunks: Sequence[bytes] | None = None,
) -> FakeResponse:
    merged = {"content-type": content_type}
    if headers:
        merged.update(headers)
    if chunks is None:
        chunks = (body.encode("utf-8"),)
    return FakeResponse(status_code=status, headers=merged, chunks=tuple(chunks))


def robots_not_found() -> FakeResponse:
    return FakeResponse(status_code=404, headers={"content-type": "text/plain"})


def page_paths(transport: ScriptedTransport) -> list[str]:
    return [urlsplit(request.url).path for request in transport.requests]
