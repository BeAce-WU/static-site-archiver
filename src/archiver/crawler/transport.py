"""Transport interfaces for the crawler.

The core depends only on these protocols.  The approved ``httpx`` adapter can
be added later without changing scheduling, robots or cancellation logic.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Protocol


class TransportError(Exception):
    """Base error raised by a transport adapter."""


class TransportTimeout(TransportError):
    """A transport operation exceeded its timeout."""


class HttpResponse(Protocol):
    """Streaming HTTP response consumed by the crawl engine."""

    @property
    def status_code(self) -> int: ...

    @property
    def headers(self) -> Mapping[str, str]: ...

    def aiter_bytes(self) -> AsyncIterator[bytes]: ...


class HttpTransport(Protocol):
    """A single-use, already configured HTTP transport.

    Adapters must disable automatic redirects and must not persist cookies or
    authentication.  The engine closes every stream and calls ``aclose`` once
    at the end of a run.
    """

    def stream(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
    ) -> AbstractAsyncContextManager[HttpResponse]: ...

    async def aclose(self) -> None: ...
