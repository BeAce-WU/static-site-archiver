"""Loopback-only integration tests using the real httpx and protego adapters."""

from __future__ import annotations

import asyncio
import time
from contextlib import suppress

import pytest

from archiver.crawler import (
    CancelToken,
    CrawlConfig,
    CrawlEngine,
    StopReason,
)
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.protego_robots import ProtegoRobotsParser
from tests.local_server import LocalTestServer, redirect, route
from tests.support import loopback_resolver


@pytest.mark.asyncio
async def test_real_loopback_crawl_robots_redirect_cookies_and_minimum_interval() -> None:
    routes = {
        "/robots.txt": route(
            "User-agent: *\nAllow: /docs/\nDisallow: /docs/private/\n",
            content_type="text/plain; charset=utf-8",
        ),
        "/docs/start": redirect(
            "/docs/final",
            headers={"Set-Cookie": "session=test-cookie-one; Path=/"},
        ),
        "/docs/final": route(
            """
            <a href="next.html">next</a>
            <a href="private/secret.html">blocked by robots</a>
            <a href="https://external.invalid/docs/x">outside scope</a>
            """,
            headers={"Set-Cookie": "session=test-cookie-two; Path=/"},
        ),
        "/docs/next.html": route("<p>next static page</p>"),
        "/docs/private/secret.html": route("<p>must never be requested</p>"),
    }
    with LocalTestServer(routes) as server:
        start_url = server.base_url + "/docs/start"
        config = CrawlConfig(
            start_url=start_url,
            max_depth=2,
            max_pages=10,
            request_interval_seconds=1.5,
            timeout_seconds=5.0,
        )
        transport = HttpxTransport.from_config(config)
        engine = CrawlEngine(
            transport,
            ProtegoRobotsParser(),
            resolver=loopback_resolver,
            allow_loopback_for_tests=True,
        )
        started = time.monotonic()
        result = await engine.run(config)
        elapsed = time.monotonic() - started
        records = server.records

    assert result.stop_reason == StopReason.COMPLETED
    assert [record.path for record in records] == [
        "/robots.txt",
        "/docs/start",
        "/docs/final",
        "/docs/next.html",
    ]
    assert [(page.requested_url, page.final_url, page.depth) for page in result.pages] == [
        (start_url, server.url("/docs/final"), 0),
        (server.url("/docs/next.html"), server.url("/docs/next.html"), 1),
    ]
    assert result.stats.requests_started == 4
    assert result.stats.redirects_followed == 1
    assert result.stats.pages_fetched == 2
    assert result.stats.links_robots_blocked == 1
    assert result.stats.links_out_of_scope == 1
    assert result.failures == ()

    # Real wall-clock pacing: robots -> redirect -> final page -> linked page.
    gaps = [
        later.arrival - earlier.arrival
        for earlier, later in zip(records, records[1:])
    ]
    assert len(gaps) == 3
    assert all(gap >= 1.45 for gap in gaps), gaps
    assert elapsed >= 4.45, elapsed

    # The server sends Set-Cookie twice, yet no request may carry it or auth.
    for record in records:
        assert "cookie" not in record.headers
        assert "authorization" not in record.headers
        assert record.headers["user-agent"] == "StaticSiteArchiver/0.1"


@pytest.mark.asyncio
async def test_cancel_during_real_streaming_returns_promptly_and_keeps_no_partial_page() -> None:
    routes = {
        "/robots.txt": route(
            "User-agent: *\nAllow: /\n",
            content_type="text/plain; charset=utf-8",
        ),
        "/docs/": route("<html>", block_body=True),
    }
    slow_route = routes["/docs/"]
    with LocalTestServer(routes) as server:
        config = CrawlConfig(
            start_url=server.base_url + "/docs/",
            max_depth=0,
            max_pages=10,
            timeout_seconds=5.0,
        )
        engine = CrawlEngine(
            HttpxTransport.from_config(config),
            ProtegoRobotsParser(),
            resolver=loopback_resolver,
            allow_loopback_for_tests=True,
        )
        token = CancelToken()
        task = asyncio.create_task(engine.run(config, cancel_token=token))
        try:
            deadline = time.monotonic() + 5.0
            while not slow_route.entered.is_set():
                assert time.monotonic() < deadline, "slow response was not reached"
                assert not task.done(), "crawl ended before reaching the slow response"
                await asyncio.sleep(0.02)
            cancelled_at = time.monotonic()
            token.cancel()
            result = await asyncio.wait_for(task, timeout=1.5)
            cancel_elapsed = time.monotonic() - cancelled_at
        finally:
            slow_route.release.set()
            if not task.done():
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        paths = [record.path for record in server.records]

    assert result.stop_reason == StopReason.CANCELLED
    assert result.pages == ()
    assert result.stats.pages_fetched == 0
    assert result.stats.requests_started == 2
    assert paths == ["/robots.txt", "/docs/"]
    assert cancel_elapsed < 1.0, cancel_elapsed
