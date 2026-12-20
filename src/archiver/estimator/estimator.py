"""Pre-scan a bounded sample and produce transparent rough estimates."""

from __future__ import annotations

import math
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from html import unescape
from urllib.parse import urljoin

from archiver.crawler.config import CrawlConfig
from archiver.crawler.engine import CrawlEngine
from archiver.crawler.links import HTML_CONTENT_TYPES, decode_html, extract_links
from archiver.crawler.models import CancelToken, EventKind, StopReason
from archiver.crawler.url_policy import (
    AddressResolver,
    UrlPolicyError,
    normalize_http_url,
    resolve_socket_addresses,
)


EngineFactory = Callable[[CrawlConfig], CrawlEngine]


class EstimateError(RuntimeError):
    """The sample could not produce a useful estimate."""


class EstimateCancelled(EstimateError):
    """The bounded pre-scan was cancelled before it finished."""


@dataclass(frozen=True, slots=True)
class ScanCandidate:
    """One page or resource discovered in the bounded pre-scan sample."""

    url: str
    kind: str
    title: str = ""
    sampled: bool = False

    def to_dict(self) -> dict[str, object]:
        return {"url": self.url, "kind": self.kind, "title": self.title, "sampled": self.sampled}


@dataclass(frozen=True, slots=True)
class Estimate:
    config: CrawlConfig
    sample_pages: int
    discovered_pages: int
    pages_low: int
    pages_estimated: int
    pages_high: int
    bytes_low: int
    bytes_estimated: int
    bytes_high: int
    seconds_low: float
    seconds_estimated: float
    seconds_high: float
    sample_elapsed_seconds: float
    sample_stop_reason: StopReason
    notes: tuple[str, ...]
    candidate_pages: tuple[ScanCandidate, ...] = ()
    candidate_resources: tuple[ScanCandidate, ...] = ()


_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title\s*>", re.IGNORECASE | re.DOTALL)
_MAX_SCAN_RESOURCES = 256


def default_engine_factory(
    *,
    allow_loopback_for_tests: bool = False,
    resolver: AddressResolver = resolve_socket_addresses,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], object] | None = None,
) -> EngineFactory:
    """Create the production adapters (or explicit test doubles) for each sample."""

    def factory(config: CrawlConfig) -> CrawlEngine:
        from archiver.crawler.httpx_transport import HttpxTransport
        from archiver.crawler.protego_robots import ProtegoRobotsParser

        transport = HttpxTransport.from_config(config)
        kwargs = {}
        if sleep is not None:
            kwargs["sleep"] = sleep
        return CrawlEngine(
            transport,
            ProtegoRobotsParser(),
            resolver=resolver,
            allow_loopback_for_tests=allow_loopback_for_tests,
            clock=clock,
            **kwargs,
        )

    return factory


class Estimator:
    """Run at most a few sample pages; never perform the full crawl."""

    SAMPLE_LIMIT = 3

    def __init__(
        self,
        *,
        engine_factory: EngineFactory | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._engine_factory = engine_factory or default_engine_factory(clock=clock)
        self._clock = clock

    async def estimate(
        self,
        config: CrawlConfig,
        *,
        on_progress: Callable[[str, str, int, int], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Estimate:
        import asyncio

        sample_limit = min(config.max_pages, self.SAMPLE_LIMIT)
        sample_config = replace(
            config,
            max_pages=sample_limit,
            max_depth=min(config.max_depth, 1),
        )
        engine = self._engine_factory(sample_config)
        token = CancelToken()
        watcher = None
        if cancel_event is not None:
            async def _watch_cancel() -> None:
                while not cancel_event.is_set():
                    await asyncio.sleep(0.1)
                token.cancel()

            watcher = asyncio.create_task(_watch_cancel())
        completed_events = 0

        def _on_event(event) -> None:
            nonlocal completed_events
            if event.kind in {EventKind.PAGE_FETCHED, EventKind.PAGE_SKIPPED, EventKind.PAGE_FAILED}:
                completed_events += 1
            if on_progress is not None:
                phase = "wait" if event.kind is EventKind.RATE_LIMIT_WAIT else "scan"
                on_progress(phase, event.url, completed_events, sample_limit)

        started = self._clock()
        try:
            result = await engine.run(
                sample_config,
                cancel_token=token if cancel_event is not None else None,
                on_event=_on_event if (on_progress is not None or cancel_event is not None) else None,
            )
        finally:
            if watcher is not None:
                watcher.cancel()
        elapsed = max(0.0, self._clock() - started)
        if cancel_event is not None and cancel_event.is_set():
            raise EstimateCancelled("预扫描已取消")
        if not result.pages:
            raise EstimateError(
                f"预扫描没有取得可用的 HTML 页面（{result.stop_reason.value}）"
            )

        scope = config.scope
        discovered: set[str] = set()
        sample_bytes = 0
        sampled_urls: list[str] = []
        pages_meta: dict[str, str] = {}
        resource_meta: dict[str, ScanCandidate] = {}
        for page in result.pages:
            sample_bytes += len(page.body)
            try:
                page_candidate_url = normalize_http_url(page.requested_url).url
            except UrlPolicyError:
                page_candidate_url = normalize_http_url(page.final_url).url
            if page_candidate_url not in sampled_urls:
                sampled_urls.append(page_candidate_url)
            if page.content_type not in HTML_CONTENT_TYPES:
                pages_meta.setdefault(page_candidate_url, "")
                continue
            content_type = f"{page.content_type}; charset={page.charset}" if page.charset else page.content_type
            decoded = decode_html(page.body, content_type)
            title_match = _TITLE_RE.search(decoded.text or "")
            page_title = " ".join(unescape(title_match.group(1)).split())[:200] if title_match else ""
            pages_meta[page_candidate_url] = page_title
            try:
                from lxml import html as lxml_html

                document = lxml_html.fromstring(decoded.text)
            except Exception:
                document = None
            if document is not None:
                base_href = ""
                for base in document.xpath("//base[@href]"):
                    base_href = (base.get("href") or "").strip()
                    if base_href:
                        break
                effective_base = urljoin(page.final_url, base_href) if base_href else page.final_url
                raw_resources: list[tuple[str, str, str]] = []
                for link in document.xpath("//link[@href]"):
                    rel = (link.get("rel") or "").lower().split()
                    if "stylesheet" in rel:
                        raw_resources.append(((link.get("href") or "").strip(), "stylesheet", link.get("title") or ""))
                for img in document.xpath("//img[@src]"):
                    raw_resources.append(((img.get("src") or "").strip(), "image", img.get("alt") or ""))
                for raw, kind, label in raw_resources:
                    if not raw or raw.lower().startswith(("data:", "javascript:", "blob:")):
                        continue
                    try:
                        target = normalize_http_url(urljoin(effective_base, raw)).url
                    except (UrlPolicyError, ValueError):
                        continue
                    if normalize_http_url(target).origin != scope.origin:
                        continue
                    if target in resource_meta or len(resource_meta) >= _MAX_SCAN_RESOURCES:
                        continue
                    fallback_label = target.rsplit("/", 1)[-1].split("?", 1)[0] or target
                    resource_meta[target] = ScanCandidate(
                        url=target,
                        kind=kind,
                        title=" ".join(label.split())[:200] or fallback_label[:200],
                        sampled=True,
                    )
            for link in extract_links(decoded.text, page.final_url):
                try:
                    normalized = normalize_http_url(link)
                except UrlPolicyError:
                    continue
                if scope.contains(normalized):
                    discovered.add(normalized.url)

        sample_pages = len(result.pages)
        discovered_pages = len(discovered)
        sampled_set = set(sampled_urls)
        candidate_pages: list[ScanCandidate] = []
        for url in sampled_urls:
            try:
                in_scope = scope.contains(normalize_http_url(url))
            except UrlPolicyError:
                in_scope = False
            if in_scope:
                candidate_pages.append(
                    ScanCandidate(url=url, kind="page", title=pages_meta.get(url, ""), sampled=True)
                )
        for url in sorted(discovered):
            if url in sampled_set:
                continue
            candidate_pages.append(ScanCandidate(url=url, kind="page"))
        candidate_pages = candidate_pages[: config.max_pages]
        lower = min(config.max_pages, max(sample_pages, discovered_pages))
        if sample_pages < sample_limit and discovered_pages <= sample_pages:
            high = lower
        else:
            high = min(config.max_pages, max(lower, lower * 2))
        high = max(lower, high)
        estimated_pages = lower

        average_bytes = sample_bytes / sample_pages
        bytes_low = max(1, int(average_bytes * 0.4 * lower))
        bytes_estimated = max(1, int(average_bytes * 0.7 * estimated_pages))
        bytes_high = max(bytes_estimated, int(average_bytes * 1.1 * high))

        configured_interval = config.request_interval_seconds
        per_page = max(configured_interval + 0.25, elapsed / sample_pages)
        seconds_low = round(max(elapsed, per_page * lower * 0.8), 1)
        seconds_estimated = round(max(elapsed, per_page * estimated_pages), 1)
        seconds_high = round(max(seconds_estimated, per_page * high * 1.2), 1)
        if not all(math.isfinite(value) for value in (seconds_low, seconds_estimated, seconds_high)):
            raise EstimateError("estimate produced a non-finite duration")
        return Estimate(
            config=config,
            sample_pages=sample_pages,
            discovered_pages=discovered_pages,
            pages_low=lower,
            pages_estimated=estimated_pages,
            pages_high=high,
            bytes_low=bytes_low,
            bytes_estimated=bytes_estimated,
            bytes_high=bytes_high,
            seconds_low=seconds_low,
            seconds_estimated=seconds_estimated,
            seconds_high=seconds_high,
            sample_elapsed_seconds=round(elapsed, 3),
            sample_stop_reason=result.stop_reason,
            notes=(
                f"sample_pages={sample_pages}",
                "数值为基于有限样本的粗略估算，实际取决于站点结构与响应速度",
            ),
            candidate_pages=tuple(candidate_pages),
            candidate_resources=tuple(resource_meta.values()),
        )
