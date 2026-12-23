"""Validated configuration for one static crawl."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import ClassVar

from .url_policy import CrawlScope, normalize_http_url


DEFAULT_MAX_DEPTH = 2
DEFAULT_MAX_PAGES = 100
DEFAULT_REQUEST_INTERVAL_SECONDS = 1.5
DEFAULT_PAGE_CONCURRENCY = 1
DEFAULT_RESOURCE_CONCURRENCY = 4
DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_MAX_REDIRECTS = 5
DEFAULT_MAX_RESPONSE_BYTES = 5 * 1024 * 1024


def _require_int(name: str, value: int, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def _require_float(name: str, value: float, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    if not minimum <= number <= maximum:
        raise ValueError(f"{name} must be between {minimum:g} and {maximum:g}")
    return number


@dataclass(frozen=True, slots=True)
class CrawlConfig:
    """Public crawl parameters and fixed safety limits.

    The User-Agent is a class constant, not a user parameter, so a caller
    cannot switch identities per site.  The effective policy can only become
    stricter than the values here (for example via robots ``Crawl-delay``).
    """

    USER_AGENT: ClassVar[str] = "StaticSiteArchiver/0.1"
    MIN_REQUEST_INTERVAL_SECONDS: ClassVar[float] = 1.5

    start_url: str
    path_prefix: str | None = None
    max_depth: int = DEFAULT_MAX_DEPTH
    max_pages: int = DEFAULT_MAX_PAGES
    request_interval_seconds: float = DEFAULT_REQUEST_INTERVAL_SECONDS
    page_concurrency: int = DEFAULT_PAGE_CONCURRENCY
    resource_concurrency: int = DEFAULT_RESOURCE_CONCURRENCY
    ignore_robots: bool = False
    allow_low_interval: bool = False
    expert_mode: bool = False
    full_mode: bool = False
    mirror_mode: bool = False
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_redirects: int = DEFAULT_MAX_REDIRECTS
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES
    scope: CrawlScope = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        start = normalize_http_url(self.start_url)
        scope = CrawlScope.from_start(start.url, self.path_prefix)
        object.__setattr__(self, "start_url", start.url)
        object.__setattr__(self, "path_prefix", scope.prefix)
        object.__setattr__(self, "scope", scope)
        if not isinstance(self.ignore_robots, bool) or not isinstance(self.allow_low_interval, bool) or not isinstance(self.expert_mode, bool) or not isinstance(self.full_mode, bool) or not isinstance(self.mirror_mode, bool):
            raise ValueError("ignore_robots, allow_low_interval, expert_mode, full_mode and mirror_mode must be booleans")
        full_active = bool(self.full_mode or self.allow_low_interval or self.expert_mode)
        if self.expert_mode:
            max_depth_limit, max_pages_limit = 512, 2_000_000
            page_concurrency_limit, resource_concurrency_limit = 64, 128
            minimum_interval = 0.02
        elif full_active:
            max_depth_limit, max_pages_limit = 256, 1_000_000
            page_concurrency_limit, resource_concurrency_limit = 32, 64
            minimum_interval = 0.05
        else:
            max_depth_limit, max_pages_limit = 32, 100_000
            page_concurrency_limit, resource_concurrency_limit = 8, 16
            minimum_interval = self.MIN_REQUEST_INTERVAL_SECONDS
        object.__setattr__(
            self,
            "max_depth",
            _require_int("max_depth", self.max_depth, 0, max_depth_limit),
        )
        object.__setattr__(
            self,
            "max_pages",
            _require_int("max_pages", self.max_pages, 1, max_pages_limit),
        )
        object.__setattr__(
            self,
            "request_interval_seconds",
            _require_float(
                "request_interval_seconds",
                self.request_interval_seconds,
                minimum_interval,
                3600.0,
            ),
        )
        object.__setattr__(
            self,
            "page_concurrency",
            _require_int("page_concurrency", self.page_concurrency, 1, page_concurrency_limit),
        )
        object.__setattr__(
            self,
            "resource_concurrency",
            _require_int("resource_concurrency", self.resource_concurrency, 1, resource_concurrency_limit),
        )
        object.__setattr__(
            self,
            "timeout_seconds",
            _require_float("timeout_seconds", self.timeout_seconds, 1.0, 120.0),
        )
        object.__setattr__(
            self,
            "max_redirects",
            _require_int("max_redirects", self.max_redirects, 0, 10),
        )
        object.__setattr__(
            self,
            "max_response_bytes",
            _require_int(
                "max_response_bytes",
                self.max_response_bytes,
                64 * 1024,
                20 * 1024 * 1024,
            ),
        )
