"""Asynchronous breadth-first crawler core with injected I/O boundaries."""

from __future__ import annotations

import asyncio
import inspect
import posixpath
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping
from contextlib import asynccontextmanager, suppress
from typing import TypeVar
from urllib.parse import urljoin, urlsplit

from archiver import bench as _bench

from .config import CrawlConfig
from .links import (
    HTML_CONTENT_TYPES,
    DecodedHtml,
    decode_html,
    extract_links,
    parse_content_type,
)
from .models import (
    CancelToken,
    CrawlCancelled,
    CrawlEvent,
    CrawlResult,
    CrawlStats,
    EventKind,
    FailureItem,
    FailureReason,
    RawPage,
    SkipReason,
    SkippedItem,
    StopReason,
)
from .pacer import MIN_REQUEST_INTERVAL_SECONDS, HostRateLimiter, RequestPacer, backoff_delay, parse_retry_after
from .robots import RobotsParser, RobotsPolicy
from .transport import (
    HttpTransport,
    HttpResponse,
    TransportError,
    TransportTimeout,
)
from .url_policy import (
    AddressPolicy,
    AddressResolutionError,
    AddressResolver,
    CrawlScope,
    NormalizedUrl,
    UnsafeAddressError,
    UrlPolicyError,
    normalize_http_url,
    resolve_socket_addresses,
)


_ACCEPT_HTML = "text/html,application/xhtml+xml"
_ACCEPT_ROBOTS = "text/plain,*/*;q=0.5"
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_T = TypeVar("_T")
EventCallback = Callable[[CrawlEvent], None]
_MAX_RETRIES = 2
_STATIC_LINK_EXTS = frozenset({
    ".css", ".js", ".mjs", ".json", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".bmp", ".avif",
    ".woff", ".woff2", ".ttf", ".eot", ".otf", ".mp4", ".webm", ".mp3", ".pdf", ".zip", ".rar", ".7z", ".gz",
})


def _static_link_suffix(url: str) -> bool:
    return posixpath.splitext(urlsplit(url).path)[1].lower() in _STATIC_LINK_EXTS


class _ResponseTooLarge(Exception):
    pass


class CrawlEngine:
    """One configured crawler around injected transport and robots parser.

    ``transport`` and ``robots_parser`` are the only places where an optional
    third-party adapter will plug in.  This module itself imports only the
    standard library.
    """

    def __init__(
        self,
        transport: HttpTransport,
        robots_parser: RobotsParser,
        *,
        resolver: AddressResolver = resolve_socket_addresses,
        allow_loopback_for_tests: bool = False,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        excluded_urls: Iterable[str] = (),
    ) -> None:
        self._transport = transport
        self._robots_parser = robots_parser
        self._resolver = resolver
        self._allow_loopback_for_tests = allow_loopback_for_tests
        self._clock = clock
        self._sleep = sleep
        self._excluded = frozenset(excluded_urls)

    async def run(
        self,
        config: CrawlConfig,
        *,
        cancel_token: CancelToken | None = None,
        on_event: EventCallback | None = None,
        cached_pages: Iterable[RawPage] = (),
        on_page: Callable[[RawPage], None] | None = None,
    ) -> CrawlResult:
        session = _CrawlSession(
            transport=self._transport,
            robots_parser=self._robots_parser,
            resolver=self._resolver,
            allow_loopback_for_tests=self._allow_loopback_for_tests,
            clock=self._clock,
            sleep=self._sleep,
            config=config,
            cancel_token=cancel_token,
            on_event=on_event,
            excluded_urls=self._excluded,
            cached_pages=cached_pages,
            on_page=on_page,
        )
        try:
            return await session.execute()
        finally:
            await self._transport.aclose()


def _note_link_skip(report: dict, key: str, url: str) -> None:
    report[key] = int(report.get(key, 0)) + 1
    if key in {"out_of_domain", "out_of_prefix"}:
        report["out_of_scope"] = int(report.get("out_of_domain", 0)) + int(report.get("out_of_prefix", 0))
    samples = report.setdefault("samples", {})
    items = samples.setdefault(key, [])
    if len(items) < 20:
        items.append(url)


class _CrawlSession:
    def __init__(
        self,
        *,
        transport: HttpTransport,
        robots_parser: RobotsParser,
        resolver: AddressResolver,
        allow_loopback_for_tests: bool,
        clock: Callable[[], float],
        sleep: Callable[[float], Awaitable[None]],
        config: CrawlConfig,
        cancel_token: CancelToken | None,
        on_event: EventCallback | None,
        excluded_urls: Iterable[str] = (),
        cached_pages: Iterable[RawPage] = (),
        on_page: Callable[[RawPage], None] | None = None,
    ) -> None:
        self._transport = transport
        self._robots_parser = robots_parser
        self._config = config
        self._token = cancel_token
        self._on_event = on_event
        self._excluded = frozenset(excluded_urls)
        self._clock = clock
        self._sleep_fn = sleep
        minimum_interval = 0.02 if config.expert_mode else (0.05 if (config.full_mode or config.allow_low_interval) else MIN_REQUEST_INTERVAL_SECONDS)
        self._pacer = RequestPacer(
            config.request_interval_seconds,
            minimum_interval=minimum_interval,
            clock=clock,
            sleep=self._sleep,
        )
        self._limiter: HostRateLimiter | None = (
            HostRateLimiter(
                config.request_interval_seconds,
                concurrency=config.page_concurrency,
                max_concurrency=128 if config.expert_mode else 64,
                minimum_interval=minimum_interval,
                clock=clock,
                sleep=self._sleep,
            )
            if config.page_concurrency > 1
            else None
        )
        self._addresses = AddressPolicy(
            resolver,
            allow_loopback_for_tests=allow_loopback_for_tests,
            allow_private=bool(config.expert_mode),
        )
        self._scope: CrawlScope = config.scope
        self._robots = RobotsPolicy.disallow_all()
        self._upgraded_https = False
        self._robots_final_url = self._scope.robots_url
        self._stats = CrawlStats()
        self._cached_pages: list[RawPage] = list(cached_pages)
        self._pages: list[RawPage] = list(self._cached_pages)
        self._on_page = on_page
        self._private_single_page = False
        self._resume_queue: list[tuple[NormalizedUrl, int]] = []
        self._resume_scheduled: set[str] = set()
        self._skipped: list[SkippedItem] = []
        self._failures: list[FailureItem] = []
        self._link_reports: list[dict] = []
        self._stop_reason: StopReason | None = None

    # ------------------------------------------------------------------ control
    async def execute(self) -> CrawlResult:
        if self._token is not None and self._token.is_cancelled():
            self._stop_reason = StopReason.CANCELLED
            return self._result()
        try:
            seed = normalize_http_url(self._config.start_url)
            if self._config.ignore_robots:
                policy = RobotsPolicy.allow_all()
            else:
                with _bench.timer("page.robots"):
                    policy = await self._load_robots()
            if policy is not None:
                self._robots = policy
                self._emit(
                    EventKind.ROBOTS_LOADED,
                    self._robots_final_url,
                    detail=policy.mode.value,
                )
                delay = policy.crawl_delay_seconds()
                if delay is not None:
                    self._pacer.raise_interval(delay)
                    if self._limiter is not None:
                        await self._limiter.raise_interval(delay)
                seed = self._align_seed_after_upgrade(seed)
                if not self._robots.allows(seed.url):
                    self._stop_reason = StopReason.START_DISALLOWED
                elif not self._scope.contains(seed):
                    self._stop_reason = StopReason.START_DISALLOWED
                else:
                    if self._config.expert_mode:
                        self._private_single_page = await self._addresses.targets_non_public(seed)
                    if self._cached_pages:
                        self._build_resume_frontier(seed)
                    await self._run_queue(seed)
        except CrawlCancelled:
            self._stop_reason = StopReason.CANCELLED
        if self._stop_reason is None:
            self._stop_reason = StopReason.COMPLETED
        return self._result()

    def _result(self) -> CrawlResult:
        reason = self._stop_reason if self._stop_reason is not None else StopReason.COMPLETED
        return CrawlResult(
            pages=tuple(self._pages),
            skipped=tuple(self._skipped),
            failures=tuple(self._failures),
            stop_reason=reason,
            stats=self._stats,
            link_reports=tuple(self._link_reports),
        )

    def _align_seed_after_upgrade(self, seed: NormalizedUrl) -> NormalizedUrl:
        if seed.origin == self._scope.origin:
            return seed
        upgraded = seed.upgraded_https()
        if (
            upgraded is not None
            and self._scope.scheme == "https"
            and upgraded.origin == self._scope.origin
            and self._scope.contains(upgraded)
        ):
            return upgraded
        return seed

    def _build_resume_frontier(self, seed: NormalizedUrl) -> None:
        """Discover pending links from cached pages without refetching them."""

        queue: deque[tuple[NormalizedUrl, int]] = deque()
        scheduled: set[str] = set()
        for page in self._cached_pages:
            scheduled.add(page.final_url)
            scheduled.add(page.requested_url)
        if seed.url not in scheduled:
            scheduled.add(seed.url)
            queue.append((seed, 0))
        for page in sorted(self._cached_pages, key=lambda item: (item.depth, item.final_url)):
            if self._private_single_page:
                continue
            try:
                decoded = decode_html(page.body, f"{page.content_type}; charset={page.charset}")
                links = extract_links(decoded.text, page.final_url)
            except Exception:
                continue
            self._stats.links_seen += len(links)
            child_depth = page.depth + 1
            for link in links:
                try:
                    candidate = normalize_http_url(link)
                except (UrlPolicyError, ValueError):
                    continue
                if not self._scope.contains(candidate):
                    self._stats.links_out_of_scope += 1
                    continue
                if child_depth > self._config.max_depth:
                    self._stats.links_depth_limited += 1
                    continue
                if candidate.url in scheduled:
                    self._stats.links_duplicate += 1
                    continue
                if candidate.url in self._excluded:
                    self._stats.links_excluded += 1
                    continue
                if not self._robots.allows(candidate.url):
                    self._stats.links_robots_blocked += 1
                    continue
                if len(scheduled) >= self._config.max_pages:
                    continue
                scheduled.add(candidate.url)
                queue.append((candidate, child_depth))
        self._resume_queue = list(queue)
        self._resume_scheduled = scheduled

    async def _run_queue(self, seed: NormalizedUrl) -> None:
        if self._config.page_concurrency > 1:
            await self._run_queue_parallel(seed)
            return
        queue: deque[tuple[NormalizedUrl, int]] = deque(self._resume_queue) if self._cached_pages else deque([(seed, 0)])
        scheduled: set[str] = set(self._resume_scheduled) if self._cached_pages else {seed.url}
        limit_reached = False
        while queue:
            if self._token is not None and self._token.is_cancelled():
                raise CrawlCancelled
            url, depth = queue.popleft()
            self._stats.max_depth_reached = max(self._stats.max_depth_reached, depth)
            with _bench.timer("page.item"):
                fetched = await self._fetch_page(url, depth)
            if self._stop_reason is not None:
                break
            if fetched is None:
                continue
            page, decoded = fetched
            try:
                with _bench.timer("page.parse"):
                    links = extract_links(decoded.text, page.final_url)
            except Exception:
                links = ()
            self._stats.links_seen += len(links)
            report = {
                "url": page.final_url, "depth": depth, "found": len(links), "accepted": 0,
                "out_of_scope": 0, "out_of_domain": 0, "out_of_prefix": 0, "depth_limited": 0, "duplicate": 0, "excluded": 0,
                "robots_blocked": 0, "max_pages_limited": 0, "static_resource": 0,
                "samples": {"out_of_domain": [], "out_of_prefix": [], "depth_limited": [], "max_pages_limited": [], "static_resource": []},
                }
            if self._private_single_page:
                report["private_single_page"] = len(links)
                self._link_reports.append(report)
                continue
            child_depth = depth + 1
            for link in links:
                try:
                    candidate = normalize_http_url(link)
                except (UrlPolicyError, ValueError):
                    continue
                if candidate.origin != self._scope.origin:
                    self._stats.links_out_of_scope += 1
                    self._stats.links_out_of_domain += 1
                    _note_link_skip(report, "out_of_domain", candidate.url)
                    continue
                if not self._scope.contains(candidate):
                    self._stats.links_out_of_scope += 1
                    self._stats.links_out_of_prefix += 1
                    _note_link_skip(report, "out_of_prefix", candidate.url)
                    continue
                if self._config.mirror_mode and _static_link_suffix(candidate.url):
                    _note_link_skip(report, "static_resource", candidate.url)
                    continue
                if child_depth > self._config.max_depth:
                    self._stats.links_depth_limited += 1
                    _note_link_skip(report, "depth_limited", candidate.url)
                    continue
                if candidate.url in scheduled:
                    self._stats.links_duplicate += 1
                    report["duplicate"] += 1
                    continue
                if candidate.url in self._excluded:
                    self._stats.links_excluded += 1
                    report["excluded"] += 1
                    continue
                if not self._robots.allows(candidate.url):
                    self._stats.links_robots_blocked += 1
                    report["robots_blocked"] += 1
                    continue
                if len(scheduled) >= self._config.max_pages:
                    limit_reached = True
                    _note_link_skip(report, "max_pages_limited", candidate.url)
                    continue
                scheduled.add(candidate.url)
                report["accepted"] += 1
                queue.append((candidate, child_depth))
            self._link_reports.append(report)
        if self._stop_reason is not None:
            return
        if self._token is not None and self._token.is_cancelled():
            raise CrawlCancelled
        self._stop_reason = StopReason.MAX_PAGES if limit_reached else StopReason.COMPLETED

    async def _run_queue_parallel(self, seed: NormalizedUrl) -> None:
        """Bounded page-concurrency BFS; aggregate host rate is limited by HostRateLimiter."""

        queue: deque[tuple[NormalizedUrl, int]] = deque(self._resume_queue) if self._cached_pages else deque([(seed, 0)])
        scheduled: set[str] = set(self._resume_scheduled) if self._cached_pages else {seed.url}
        condition = asyncio.Condition()
        active = 0
        limit_reached = False
        concurrency = max(1, self._config.page_concurrency)

        async def worker() -> None:
            nonlocal active, limit_reached
            while True:
                async with condition:
                    while (
                        not queue
                        and active > 0
                        and self._stop_reason is None
                    ):
                        await condition.wait()
                    if self._stop_reason is not None:
                        condition.notify_all()
                        return
                    if not queue and active == 0:
                        condition.notify_all()
                        return
                    url, depth = queue.popleft()
                    active += 1
                try:
                    if self._token is not None and self._token.is_cancelled():
                        raise CrawlCancelled
                    self._stats.max_depth_reached = max(
                        self._stats.max_depth_reached, depth
                    )
                    with _bench.timer("page.item"):
                        fetched = await self._fetch_page(url, depth)
                    if fetched is None:
                        continue
                    page, decoded = fetched
                    try:
                        with _bench.timer("page.parse"):
                            links = extract_links(decoded.text, page.final_url)
                    except Exception:
                        links = ()
                    self._stats.links_seen += len(links)
                    report = {
                        "url": page.final_url, "depth": depth, "found": len(links), "accepted": 0,
                        "out_of_scope": 0, "out_of_domain": 0, "out_of_prefix": 0, "depth_limited": 0, "duplicate": 0, "excluded": 0,
                        "robots_blocked": 0, "max_pages_limited": 0, "static_resource": 0,
                    "samples": {"out_of_domain": [], "out_of_prefix": [], "depth_limited": [], "max_pages_limited": [], "static_resource": []},
                    }
                    if self._private_single_page:
                        report["private_single_page"] = len(links)
                        self._link_reports.append(report)
                        continue
                    child_depth = depth + 1
                    for link in links:
                        try:
                            candidate = normalize_http_url(link)
                        except (UrlPolicyError, ValueError):
                            continue
                        if candidate.origin != self._scope.origin:
                            self._stats.links_out_of_scope += 1
                            self._stats.links_out_of_domain += 1
                            _note_link_skip(report, "out_of_domain", candidate.url)
                            continue
                        if not self._scope.contains(candidate):
                            self._stats.links_out_of_scope += 1
                            self._stats.links_out_of_prefix += 1
                            _note_link_skip(report, "out_of_prefix", candidate.url)
                            continue
                        if self._config.mirror_mode and _static_link_suffix(candidate.url):
                            _note_link_skip(report, "static_resource", candidate.url)
                            continue
                        if child_depth > self._config.max_depth:
                            self._stats.links_depth_limited += 1
                            _note_link_skip(report, "depth_limited", candidate.url)
                            continue
                        if candidate.url in scheduled:
                            self._stats.links_duplicate += 1
                            report["duplicate"] += 1
                            continue
                        if candidate.url in self._excluded:
                            self._stats.links_excluded += 1
                            report["excluded"] += 1
                            continue
                        if not self._robots.allows(candidate.url):
                            self._stats.links_robots_blocked += 1
                            report["robots_blocked"] += 1
                            continue
                        if len(scheduled) >= self._config.max_pages:
                            limit_reached = True
                            _note_link_skip(report, "max_pages_limited", candidate.url)
                            continue
                        scheduled.add(candidate.url)
                        report["accepted"] += 1
                        async with condition:
                            queue.append((candidate, child_depth))
                            condition.notify_all()
                    self._link_reports.append(report)
                finally:
                    async with condition:
                        active -= 1
                        if not queue and active == 0:
                            condition.notify_all()

        workers = [asyncio.create_task(worker()) for _ in range(concurrency)]
        if self._token is not None:
            # A cancelled token unblocks workers waiting on the condition.
            async def watch_cancel() -> None:
                await self._token.wait()
                async with condition:
                    condition.notify_all()

            watcher = asyncio.create_task(watch_cancel())
        else:
            watcher = None
        try:
            await asyncio.gather(*workers)
        except BaseException:
            for task in workers:
                task.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            raise
        finally:
            if watcher is not None:
                watcher.cancel()
        if self._stop_reason is None:
            self._stop_reason = (
                StopReason.MAX_PAGES if limit_reached else StopReason.COMPLETED
            )

    # -------------------------------------------------------------- robots.txt
    async def _load_robots(self) -> RobotsPolicy | None:
        robots_url = normalize_http_url(self._scope.robots_url)
        current = robots_url
        visited = {current.url}
        redirects = 0
        first_attempt = True
        self._robots_final_url = current.url
        while True:
            try:
                async with self._request(current, accept=_ACCEPT_ROBOTS) as response:
                    status = response.status_code
                    if status in _REDIRECT_STATUSES:
                        location = _get_header(response.headers, "location")
                        if location is None or not location.strip():
                            self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                            return None
                        try:
                            target = normalize_http_url(
                                urljoin(current.url, location.strip())
                            )
                        except (UrlPolicyError, ValueError):
                            self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                            return None
                        if target.url in visited or redirects >= self._config.max_redirects:
                            self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                            return None
                        if target.origin != self._scope.origin:
                            upgraded = self._scope.upgrade_to_https()
                            if upgraded is None or target.origin != upgraded.origin:
                                self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                                return None
                            self._scope = upgraded
                            self._upgraded_https = True
                        redirects += 1
                        self._stats.redirects_followed += 1
                        visited.add(target.url)
                        current = target
                        self._robots_final_url = current.url
                        first_attempt = False
                        continue
                    if 200 <= status < 300:
                        try:
                            body = await self._read_body(
                                response,
                                self._config.max_response_bytes,
                            )
                        except _ResponseTooLarge:
                            self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                            return None
                        try:
                            rules = self._robots_parser.parse(
                                body.decode("utf-8-sig", errors="replace"),
                                self._config.USER_AGENT,
                            )
                            policy = RobotsPolicy.from_rules(rules)
                        except Exception:
                            self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                            return None
                        self._robots_final_url = current.url
                        return policy
                    if status in {404, 410}:
                        self._robots_final_url = current.url
                        return RobotsPolicy.allow_all()
                    self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                    return None
            except CrawlCancelled:
                raise
            except UnsafeAddressError:
                if first_attempt:
                    raise
                self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                return None
            except (
                TransportTimeout,
                TransportError,
                OSError,
                AddressResolutionError,
            ):
                self._stop_reason = StopReason.ROBOTS_UNAVAILABLE
                return None

    # ------------------------------------------------------------------- pages
    async def _fetch_page(
        self,
        requested: NormalizedUrl,
        depth: int,
    ) -> tuple[RawPage, DecodedHtml] | None:
        current = requested
        visited = {current.url}
        redirects = 0
        attempt = 0
        while True:
            try:
                async with self._request(current, accept=_ACCEPT_HTML) as response:
                    status = response.status_code
                    if status in _REDIRECT_STATUSES:
                        location = _get_header(response.headers, "location")
                        if location is None or not location.strip():
                            self._record_failure(
                                current.url,
                                depth,
                                FailureReason.REDIRECT_MISSING_LOCATION,
                                status_code=status,
                            )
                            return None
                        try:
                            target = normalize_http_url(
                                urljoin(current.url, location.strip())
                            )
                        except UrlPolicyError as exc:
                            self._record_failure(
                                current.url,
                                depth,
                                FailureReason.INVALID_REDIRECT_URL,
                                status_code=status,
                                message=_short_message(exc),
                            )
                            return None
                        if target.url in visited:
                            self._record_failure(
                                current.url,
                                depth,
                                FailureReason.REDIRECT_LOOP,
                                status_code=status,
                            )
                            return None
                        if redirects >= self._config.max_redirects:
                            self._record_failure(
                                current.url,
                                depth,
                                FailureReason.TOO_MANY_REDIRECTS,
                                status_code=status,
                            )
                            return None
                        if not self._scope.contains(target):
                            upgraded = (
                                self._scope.upgrade_to_https()
                                if depth == 0 and not self._upgraded_https
                                else None
                            )
                            if upgraded is not None and upgraded.contains(target):
                                self._scope = upgraded
                                self._upgraded_https = True
                            else:
                                self._record_failure(
                                    current.url,
                                    depth,
                                    FailureReason.REDIRECT_OUT_OF_SCOPE,
                                    status_code=status,
                                )
                                return None
                        if not self._robots.allows(target.url):
                            self._record_failure(
                                current.url,
                                depth,
                                FailureReason.ROBOTS_DENIED,
                                status_code=status,
                            )
                            return None
                        redirects += 1
                        self._stats.redirects_followed += 1
                        visited.add(target.url)
                        current = target
                        continue
                    content_type_header = _get_header(
                        response.headers,
                        "content-type",
                    )
                    if 200 <= status < 300:
                        media_type, _ = parse_content_type(content_type_header)
                        if media_type not in HTML_CONTENT_TYPES:
                            skipped = SkippedItem(
                                url=current.url,
                                depth=depth,
                                reason=SkipReason.NON_HTML_CONTENT,
                                status_code=status,
                                content_type=media_type,
                            )
                            self._skipped.append(skipped)
                            self._stats.pages_skipped += 1
                            self._emit(
                                EventKind.PAGE_SKIPPED,
                                current.url,
                                depth,
                                detail=SkipReason.NON_HTML_CONTENT.value,
                            )
                            return None
                        body = await self._read_body(
                            response,
                            self._config.max_response_bytes,
                        )
                        with _bench.timer("page.parse"):
                            decoded = decode_html(body, content_type_header)
                        page = RawPage(
                            requested_url=requested.url,
                            final_url=current.url,
                            depth=depth,
                            status_code=status,
                            content_type=media_type,
                            charset=decoded.charset,
                            body=body,
                        )
                        self._pages.append(page)
                        if self._on_page is not None:
                            self._on_page(page)
                        self._stats.pages_fetched += 1
                        self._emit(
                            EventKind.PAGE_FETCHED,
                            current.url,
                            depth,
                            detail=str(status),
                        )
                        return page, decoded
                    if status in {429, 503} and attempt < _MAX_RETRIES:
                        retry_after = parse_retry_after(
                            _get_header(response.headers, "retry-after")
                        )
                        delay = backoff_delay(attempt, retry_after)
                        attempt += 1
                        self._stats.retries += 1
                        self._emit(
                            EventKind.RATE_LIMIT_WAIT,
                            current.url,
                            depth,
                            detail=f"backoff {delay:.1f}s",
                        )
                        if self._limiter is not None:
                            await self._limiter.penalize(delay)
                        else:
                            self._pacer.delay_next(delay)
                        await self._sleep(delay)
                        continue
                    if status == 429:
                        self._record_failure(
                            current.url,
                            depth,
                            FailureReason.RATE_LIMITED,
                            status_code=status,
                        )
                        self._stop_reason = StopReason.RATE_LIMITED
                        return None
                    self._record_failure(
                        current.url,
                        depth,
                        FailureReason.HTTP_ERROR,
                        status_code=status,
                    )
                    return None
            except CrawlCancelled:
                raise
            except _ResponseTooLarge:
                self._record_failure(
                    current.url,
                    depth,
                    FailureReason.RESPONSE_TOO_LARGE,
                )
                return None
            except TransportTimeout as exc:
                self._record_failure(
                    current.url,
                    depth,
                    FailureReason.TIMEOUT,
                    message=_short_message(exc),
                )
                return None
            except UnsafeAddressError as exc:
                self._record_failure(
                    current.url,
                    depth,
                    FailureReason.UNSAFE_ADDRESS,
                    message=_short_message(exc),
                )
                return None
            except AddressResolutionError as exc:
                self._record_failure(
                    current.url,
                    depth,
                    FailureReason.ADDRESS_RESOLUTION_ERROR,
                    message=_short_message(exc),
                )
                return None
            except (TransportError, OSError) as exc:
                self._record_failure(
                    current.url,
                    depth,
                    FailureReason.NETWORK_ERROR,
                    message=_short_message(exc),
                )
                return None

    async def _read_body(self, response: HttpResponse, limit: int) -> bytes:
        declared = _get_header(response.headers, "content-length")
        if declared is not None:
            try:
                if int(declared) > limit:
                    raise _ResponseTooLarge
            except ValueError:
                pass
        chunks: list[bytes] = []
        total = 0
        iterator: AsyncIterator[bytes] = response.aiter_bytes()
        while True:
            try:
                chunk = await self._await(iterator.__anext__())
            except StopAsyncIteration:
                break
            if not isinstance(chunk, (bytes, bytearray)):
                raise TransportError("transport returned a non-bytes body chunk")
            data = bytes(chunk)
            if not data:
                continue
            total += len(data)
            if total > limit:
                raise _ResponseTooLarge
            chunks.append(data)
        return b"".join(chunks)

    # ----------------------------------------------------------- HTTP requests
    @asynccontextmanager
    async def _request(
        self,
        url: NormalizedUrl,
        *,
        accept: str,
    ) -> AsyncIterator[HttpResponse]:
        kind = "page" if accept == _ACCEPT_HTML else "robots"
        _wait_started = _bench.now()
        await self._await(self._addresses.validate(url))
        if self._limiter is not None:
            await self._await(self._limiter.acquire())
        else:
            wait_seconds = self._pacer.wait_remaining()
            if wait_seconds > 0:
                self._emit(EventKind.RATE_LIMIT_WAIT, url.url, detail=f"{wait_seconds:.1f}")
            await self._await(self._pacer.acquire())
        _bench.record(f"{kind}.wait", _bench.now() - _wait_started)
        self._stats.requests_started += 1
        manager = None
        response: HttpResponse | None = None
        _http_started = _bench.now()
        try:
            manager = self._transport.stream(
                "GET",
                url.url,
                headers={
                    "User-Agent": self._config.USER_AGENT,
                    "Accept": accept,
                },
            )
            response = await self._await(manager.__aenter__())
            yield response
        finally:
            try:
                if manager is not None and response is not None:
                    await manager.__aexit__(None, None, None)
            finally:
                if self._limiter is not None:
                    self._limiter.release()
                else:
                    self._pacer.release()
                _bench.record(f"{kind}.http", _bench.now() - _http_started)

    # ---------------------------------------------------------- cancellation
    async def _sleep(self, delay: float) -> None:
        await self._await(self._sleep_fn(delay))

    async def _await(self, awaitable: Awaitable[_T]) -> _T:
        """Await an operation while racing a cooperative cancel token."""

        token = self._token
        if token is None:
            return await awaitable
        if token.is_cancelled():
            if inspect.iscoroutine(awaitable):
                awaitable.close()
            raise CrawlCancelled
        operation = asyncio.ensure_future(awaitable)
        waiter = asyncio.create_task(token.wait())
        try:
            done, _ = await asyncio.wait(
                {operation, waiter},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if operation in done:
                return operation.result()
            operation.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await operation
            raise CrawlCancelled
        finally:
            if not waiter.done():
                waiter.cancel()
            if not operation.done():
                operation.cancel()
            await asyncio.gather(waiter, operation, return_exceptions=True)

    # ----------------------------------------------------------------- events
    def _emit(
        self,
        kind: EventKind,
        url: str,
        depth: int = 0,
        *,
        detail: str = "",
    ) -> None:
        if self._on_event is None:
            return
        self._on_event(CrawlEvent(kind=kind, url=url, depth=depth, detail=detail))

    def _record_failure(
        self,
        url: str,
        depth: int,
        reason: FailureReason,
        *,
        status_code: int | None = None,
        message: str = "",
    ) -> None:
        item = FailureItem(
            url=url,
            depth=depth,
            reason=reason,
            status_code=status_code,
            message=message,
        )
        self._failures.append(item)
        self._stats.pages_failed += 1
        self._emit(EventKind.PAGE_FAILED, url, depth, detail=reason.value)


def _get_header(headers: Mapping[str, str], wanted: str) -> str | None:
    value = headers.get(wanted)
    if value is not None:
        return str(value)
    lowered = wanted.lower()
    for name, candidate in headers.items():
        if str(name).lower() == lowered:
            return str(candidate)
    return None


def _short_message(exc: BaseException) -> str:
    message = f"{type(exc).__name__}: {exc}"
    return message[:240]
