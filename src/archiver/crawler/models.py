"""Value objects shared by the static crawler core.

This module only uses the Python standard library.  Network access is kept
behind the protocols in :mod:`archiver.crawler.transport`.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from enum import Enum


class StopReason(str, Enum):
    """Why a crawl stopped."""

    COMPLETED = "completed"
    MAX_PAGES = "max_pages"
    CANCELLED = "cancelled"
    ROBOTS_UNAVAILABLE = "robots_unavailable"
    START_DISALLOWED = "start_disallowed"
    RATE_LIMITED = "rate_limited"


class SkipReason(str, Enum):
    """Why a successful HTTP response did not become a raw page."""

    NON_HTML_CONTENT = "non_html_content"


class FailureReason(str, Enum):
    """Failure categories reported for individual page candidates."""

    HTTP_ERROR = "http_error"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    ADDRESS_RESOLUTION_ERROR = "address_resolution_error"
    UNSAFE_ADDRESS = "unsafe_address"
    RESPONSE_TOO_LARGE = "response_too_large"
    TOO_MANY_REDIRECTS = "too_many_redirects"
    REDIRECT_LOOP = "redirect_loop"
    REDIRECT_OUT_OF_SCOPE = "redirect_out_of_scope"
    REDIRECT_MISSING_LOCATION = "redirect_missing_location"
    INVALID_REDIRECT_URL = "invalid_redirect_url"
    ROBOTS_DENIED = "robots_denied"


class EventKind(str, Enum):
    """Progress events delivered to an optional synchronous callback."""

    ROBOTS_LOADED = "robots_loaded"
    RATE_LIMIT_WAIT = "rate_limit_wait"
    PAGE_FETCHED = "page_fetched"
    PAGE_SKIPPED = "page_skipped"
    PAGE_FAILED = "page_failed"


@dataclass(frozen=True, slots=True)
class RawPage:
    """A fetched HTML response before any cleaning.

    ``body`` is deliberately excluded from ``repr`` so accidental logging
    cannot dump a complete page.
    """

    requested_url: str
    final_url: str
    depth: int
    status_code: int
    content_type: str
    charset: str
    body: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class SkippedItem:
    """A successful response that is not a usable static HTML page."""

    url: str
    depth: int
    reason: SkipReason
    status_code: int
    content_type: str | None = None


@dataclass(frozen=True, slots=True)
class FailureItem:
    """A page candidate that could not be fetched as HTML."""

    url: str
    depth: int
    reason: FailureReason
    status_code: int | None = None
    message: str = ""


@dataclass(slots=True)
class CrawlStats:
    """Counters for one crawl run."""

    requests_started: int = 0
    redirects_followed: int = 0
    pages_fetched: int = 0
    pages_skipped: int = 0
    pages_failed: int = 0
    links_seen: int = 0
    links_out_of_scope: int = 0
    links_out_of_domain: int = 0
    links_out_of_prefix: int = 0
    links_duplicate: int = 0
    links_depth_limited: int = 0
    links_robots_blocked: int = 0
    links_excluded: int = 0
    max_depth_reached: int = 0
    retries: int = 0


@dataclass(frozen=True, slots=True)
class CrawlResult:
    """Immutable view of a finished or cancelled crawl."""

    pages: tuple[RawPage, ...]
    skipped: tuple[SkippedItem, ...]
    failures: tuple[FailureItem, ...]
    stop_reason: StopReason
    stats: CrawlStats
    link_reports: tuple[dict, ...] = ()


@dataclass(frozen=True, slots=True)
class CrawlEvent:
    """A small, content-free progress notification."""

    kind: EventKind
    url: str
    depth: int = 0
    detail: str = ""


class CrawlCancelled(Exception):
    """Internal control-flow signal raised when a cancel token fires."""


class CancelToken:
    """Cooperative cancellation signal for a single crawl run.

    This token is intentionally thread-affine: call :meth:`cancel` from the
    event loop that is running the crawl.
    """

    __slots__ = ("_event",)

    def __init__(self) -> None:
        self._event = asyncio.Event()

    def cancel(self) -> None:
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()

    async def wait(self) -> None:
        await self._event.wait()
