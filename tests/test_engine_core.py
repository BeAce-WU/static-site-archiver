from __future__ import annotations

import asyncio
import unittest
from typing import Any

from archiver.crawler import (
    CancelToken,
    CrawlConfig,
    CrawlEngine,
    EventKind,
    FailureReason,
    SkipReason,
    StopReason,
    TransportError,
    TransportTimeout,
)
from archiver.crawler.url_policy import UnsafeAddressError
from tests.support import (
    FakeClock,
    FakeResponse,
    FakeRobotsParser,
    FakeRobotsRules,
    ScriptedTransport,
    html_response,
    make_config,
    page_paths,
    public_resolver,
    robots_not_found,
)


START = "https://example.test/docs/"
ROBOTS = "https://example.test/robots.txt"


class EngineTestCase(unittest.IsolatedAsyncioTestCase):
    def build(
        self,
        transport: ScriptedTransport,
        *,
        parser: FakeRobotsParser | None = None,
        resolver: Any = public_resolver,
        allow_loopback_for_tests: bool = False,
        clock: FakeClock | None = None,
        sleep: Any = None,
    ) -> tuple[CrawlEngine, FakeRobotsParser, FakeClock]:
        clock = clock or FakeClock()
        parser = parser or FakeRobotsParser()
        engine = CrawlEngine(
            transport,
            parser,
            resolver=resolver,
            allow_loopback_for_tests=allow_loopback_for_tests,
            clock=clock,
            sleep=sleep or clock.sleep,
        )
        return engine, parser, clock


class BasicCrawlTests(EngineTestCase):
    async def test_breadth_first_scope_depth_dedupe_and_rate(self) -> None:
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response(
                    """
                    <a href="a.html">a</a>
                    <a href="a.html#again">a fragment duplicate</a>
                    <a href="sub/b.html">b</a>
                    <a href="/docs-old/out.html">sibling prefix</a>
                    <a href="https://external.test/docs/out.html">external</a>
                    <a href="mailto:someone@example.test">mail</a>
                    """
                ),
                "https://example.test/docs/a.html": html_response(
                    '<a href="/docs/">home</a><a href="sub/b.html">b again</a>'
                ),
                "https://example.test/docs/sub/b.html": html_response(
                    '<a href="sub/c.html">too deep</a>'
                ),
            }
        )
        engine, parser, clock = self.build(transport)
        events: list[Any] = []

        result = await engine.run(make_config(max_depth=1), on_event=events.append)

        self.assertEqual(
            [request.url for request in transport.requests],
            [ROBOTS, START, "https://example.test/docs/a.html", "https://example.test/docs/sub/b.html"],
        )
        self.assertEqual(page_paths(transport), ["/robots.txt", "/docs/", "/docs/a.html", "/docs/sub/b.html"])
        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(
            [(page.requested_url, page.final_url, page.depth) for page in result.pages],
            [
                (START, START, 0),
                ("https://example.test/docs/a.html", "https://example.test/docs/a.html", 1),
                ("https://example.test/docs/sub/b.html", "https://example.test/docs/sub/b.html", 1),
            ],
        )
        self.assertEqual(result.stats.pages_fetched, 3)
        self.assertEqual(result.stats.requests_started, 4)
        self.assertEqual(result.stats.max_depth_reached, 1)
        self.assertEqual(result.stats.links_seen, 9)
        self.assertEqual(result.stats.links_duplicate, 1)
        self.assertEqual(result.stats.links_depth_limited, 3)
        self.assertEqual(result.stats.links_out_of_scope, 2)
        self.assertEqual(result.stats.links_robots_blocked, 0)
        self.assertEqual(clock.sleep_calls, [1.5, 1.5, 1.5])
        self.assertTrue(transport.closed)
        self.assertEqual(transport.max_active, 1)
        self.assertEqual(transport.active, 0)
        self.assertEqual([event.kind for event in events].count(EventKind.PAGE_FETCHED), 3)
        self.assertEqual(events[0].kind, EventKind.ROBOTS_LOADED)
        self.assertNotIn("<a href", repr(result.pages[0]))
        self.assertEqual(result.pages[0].charset, "utf-8")
        self.assertTrue(result.pages[0].body.startswith(b"\n"))
        # A 404 robots.txt means allow-all; there is no document to parse.
        self.assertEqual(parser.calls, [])
        for request in transport.requests:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.headers["User-Agent"], "StaticSiteArchiver/0.1")
            self.assertNotIn("Cookie", request.headers)
            self.assertNotIn("Authorization", request.headers)

    async def test_max_pages_counts_reserved_candidates_and_stops(self) -> None:
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response(
                    '<a href="a.html">a</a><a href="b.html">b</a><a href="c.html">c</a>'
                ),
                "https://example.test/docs/a.html": html_response("<p>a</p>"),
            }
        )
        engine, _, _ = self.build(transport)

        result = await engine.run(make_config(max_pages=2))

        self.assertEqual(result.stop_reason, StopReason.MAX_PAGES)
        self.assertEqual(
            [page.requested_url for page in result.pages],
            [START, "https://example.test/docs/a.html"],
        )
        self.assertEqual(
            page_paths(transport),
            ["/robots.txt", "/docs/", "/docs/a.html"],
        )
        self.assertEqual(result.stats.pages_fetched, 2)

    async def test_exactly_enough_page_budget_is_completion(self) -> None:
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response('<a href="a.html">a</a>'),
                "https://example.test/docs/a.html": html_response("<p>a</p>"),
            }
        )
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config(max_pages=2))
        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(result.stats.pages_fetched, 2)

    async def test_failed_candidate_consumes_page_budget(self) -> None:
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response(
                    '<a href="missing.html">missing</a><a href="never-queued.html">not queued</a>'
                ),
                "https://example.test/docs/missing.html": html_response("missing", status=404),
            }
        )
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config(max_pages=2))
        self.assertEqual(result.stop_reason, StopReason.MAX_PAGES)
        self.assertEqual([page.requested_url for page in result.pages], [START])
        self.assertEqual(result.failures[0].reason, FailureReason.HTTP_ERROR)
        self.assertEqual(
            page_paths(transport),
            ["/robots.txt", "/docs/", "/docs/missing.html"],
        )

    async def test_zero_depth_does_not_enqueue_any_child(self) -> None:
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response('<a href="child.html">child</a>'),
            }
        )
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config(max_depth=0))
        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual([page.requested_url for page in result.pages], [START])
        self.assertEqual(result.stats.links_depth_limited, 1)
        self.assertEqual(page_paths(transport), ["/robots.txt", "/docs/"])

    async def test_scripts_are_never_followed_and_base_href_is_used(self) -> None:
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response(
                    """
                    <base href="/docs/guides/">
                    <script>
                      var template = '<a href="/docs/from-script.html">fake</a>';
                      document.write('<a href="/docs/dynamic.html">dynamic</a>');
                    </script>
                    <a href="intro.html">real static anchor</a>
                    """
                ),
                "https://example.test/docs/guides/intro.html": html_response("<p>guide</p>"),
            }
        )
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config())
        self.assertEqual(
            [page.final_url for page in result.pages],
            [START, "https://example.test/docs/guides/intro.html"],
        )
        self.assertNotIn("/docs/from-script.html", [r.url for r in transport.requests])
        self.assertNotIn("/docs/dynamic.html", [r.url for r in transport.requests])

    async def test_non_html_and_http_errors_are_reported_without_stopping(self) -> None:
        pdf_response = FakeResponse(
            status_code=200,
            headers={"content-type": "application/pdf"},
            chunks=(b"%PDF",),
        )
        empty_response = FakeResponse(status_code=204, headers={})
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: html_response(
                    '<a href="file.pdf">pdf</a><a href="missing.html">missing</a>'
                    '<a href="empty.html">empty</a><a href="ok.html">ok</a>'
                ),
                "https://example.test/docs/file.pdf": pdf_response,
                "https://example.test/docs/missing.html": html_response(
                    "not found",
                    status=404,
                ),
                "https://example.test/docs/empty.html": empty_response,
                "https://example.test/docs/ok.html": html_response("<p>ok</p>"),
            }
        )
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config())

        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(len(result.pages), 2)
        self.assertEqual(
            [(item.url, item.reason, item.status_code, item.content_type) for item in result.skipped],
            [
                ("https://example.test/docs/file.pdf", SkipReason.NON_HTML_CONTENT, 200, "application/pdf"),
                ("https://example.test/docs/empty.html", SkipReason.NON_HTML_CONTENT, 204, "application/octet-stream"),
            ],
        )
        self.assertEqual(
            [(item.url, item.reason, item.status_code) for item in result.failures],
            [("https://example.test/docs/missing.html", FailureReason.HTTP_ERROR, 404)],
        )
        self.assertEqual(result.stats.pages_skipped, 2)
        self.assertEqual(result.stats.pages_failed, 1)
        self.assertTrue(pdf_response.closed)
        self.assertTrue(empty_response.closed)


class ResponseLimitAndErrorTests(EngineTestCase):
    async def test_actual_streamed_bytes_trigger_limit_even_if_header_lies(self) -> None:
        oversized = html_response(
            "",
            headers={"content-length": "10"},
            chunks=(b"x" * 40_000, b"y" * 30_000),
        )
        transport = ScriptedTransport(
            {
                ROBOTS: robots_not_found(),
                START: oversized,
            }
        )
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config(max_response_bytes=64 * 1024))
        self.assertEqual(result.pages, ())
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(result.failures[0].reason, FailureReason.RESPONSE_TOO_LARGE)
        self.assertTrue(oversized.closed)

    async def test_oversized_declared_length_is_rejected_before_reading(self) -> None:
        response = html_response(
            "small",
            headers={"content-length": str(100 * 1024)},
        )
        transport = ScriptedTransport({ROBOTS: robots_not_found(), START: response})
        engine, _, _ = self.build(transport)
        result = await engine.run(make_config(max_response_bytes=64 * 1024))
        self.assertEqual(result.failures[0].reason, FailureReason.RESPONSE_TOO_LARGE)
        self.assertTrue(response.closed)
        self.assertEqual(result.pages, ())

    async def test_timeout_transport_and_rate_limit_categories(self) -> None:
        cases = [
            (TransportTimeout("slow"), FailureReason.TIMEOUT, StopReason.COMPLETED),
            (TransportError("connection reset"), FailureReason.NETWORK_ERROR, StopReason.COMPLETED),
            (
                [
                    FakeResponse(status_code=429, headers={"content-type": "text/html"}),
                    FakeResponse(status_code=429, headers={"content-type": "text/html"}),
                    FakeResponse(status_code=429, headers={"content-type": "text/html"}),
                ],
                FailureReason.RATE_LIMITED,
                StopReason.RATE_LIMITED,
            ),
        ]
        for reply, reason, stop_reason in cases:
            with self.subTest(reason=reason):
                transport = ScriptedTransport({ROBOTS: robots_not_found(), START: reply})
                engine, _, _ = self.build(transport)
                result = await engine.run(make_config())
                self.assertEqual(result.stop_reason, stop_reason)
                self.assertEqual(result.pages, ())
                self.assertEqual(result.failures[0].reason, reason)
                self.assertEqual(len(transport.requests), 4 if reason is FailureReason.RATE_LIMITED else 2)
                if reason is FailureReason.RATE_LIMITED:
                    self.assertEqual(result.stats.retries, 2)
                self.assertTrue(transport.closed)


class RobotsEngineTests(EngineTestCase):
    async def test_robots_disallowed_links_never_enter_request_queue(self) -> None:
        rules = FakeRobotsRules(allow=lambda url: "/private" not in url)
        transport = ScriptedTransport(
            {
                ROBOTS: html_response("User-agent: *\nDisallow: /docs/private\n", content_type="text/plain"),
                START: html_response(
                    '<a href="public.html">public</a><a href="private/secret.html">private</a>'
                ),
                "https://example.test/docs/public.html": html_response("<p>public</p>"),
            }
        )
        engine, parser, _ = self.build(transport, parser=FakeRobotsParser(rules))
        result = await engine.run(make_config())
        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual([page.requested_url for page in result.pages], [START, "https://example.test/docs/public.html"])
        self.assertEqual(result.stats.links_robots_blocked, 1)
        self.assertNotIn("https://example.test/docs/private/secret.html", [r.url for r in transport.requests])
        self.assertIn("Disallow: /docs/private", parser.calls[0][0])
        self.assertEqual(parser.calls[0][1], "StaticSiteArchiver/0.1")

    async def test_disallowed_start_makes_no_page_request(self) -> None:
        rules = FakeRobotsRules(allow=lambda url: False)
        transport = ScriptedTransport({ROBOTS: html_response("User-agent: *\nDisallow: /\n", content_type="text/plain")})
        engine, _, _ = self.build(transport, parser=FakeRobotsParser(rules))
        result = await engine.run(make_config())
        self.assertEqual(result.stop_reason, StopReason.START_DISALLOWED)
        self.assertEqual(result.pages, ())
        self.assertEqual([r.url for r in transport.requests], [ROBOTS])
        self.assertTrue(transport.closed)

    async def test_robots_fetch_or_parse_failures_are_fail_closed(self) -> None:
        cases = [
            ("500", FakeResponse(status_code=500), None),
            ("403", FakeResponse(status_code=403), None),
            ("429", FakeResponse(status_code=429), None),
            ("timeout", TransportTimeout("robots timeout"), None),
            ("parser-error", html_response("bad robots", content_type="text/plain"), ValueError("bad rules")),
            ("oversized", html_response("x" * 70_000, content_type="text/plain"), None),
        ]
        for label, reply, parser_error in cases:
            with self.subTest(case=label):
                transport = ScriptedTransport({ROBOTS: reply})
                engine, _, _ = self.build(
                    transport,
                    parser=FakeRobotsParser(error=parser_error),
                )
                result = await engine.run(make_config(max_response_bytes=64 * 1024))
                self.assertEqual(result.stop_reason, StopReason.ROBOTS_UNAVAILABLE)
                self.assertEqual(result.pages, ())
                self.assertEqual([r.url for r in transport.requests], [ROBOTS])
                self.assertTrue(transport.closed)

    async def test_robots_redirect_missing_location_and_cross_origin_fail_closed(self) -> None:
        cases = [
            ("missing", FakeResponse(status_code=302, headers={})),
            (
                "cross-origin",
                FakeResponse(status_code=302, headers={"location": "https://other.test/robots.txt"}),
            ),
        ]
        for label, reply in cases:
            with self.subTest(case=label):
                transport = ScriptedTransport({ROBOTS: reply})
                engine, _, _ = self.build(transport)
                result = await engine.run(make_config())
                self.assertEqual(result.stop_reason, StopReason.ROBOTS_UNAVAILABLE)
                self.assertEqual([r.url for r in transport.requests], [ROBOTS])

    async def test_robots_crawl_delay_raises_effective_interval(self) -> None:
        rules = FakeRobotsRules(delay=4.0)
        transport = ScriptedTransport(
            {
                ROBOTS: html_response("User-agent: *\nCrawl-delay: 4\n", content_type="text/plain"),
                START: html_response("<p>ok</p>"),
            }
        )
        engine, _, clock = self.build(transport, parser=FakeRobotsParser(rules))
        result = await engine.run(make_config())
        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(len(result.pages), 1)
        self.assertEqual(clock.sleep_calls, [4.0])
        self.assertAlmostEqual(clock.now, 4.0)

    async def test_robots_404_and_410_allow_and_410_is_also_recorded(self) -> None:
        for status in (404, 410):
            with self.subTest(status=status):
                transport = ScriptedTransport(
                    {
                        ROBOTS: FakeResponse(status_code=status),
                        START: html_response("<p>ok</p>"),
                    }
                )
                engine, parser, _ = self.build(transport)
                result = await engine.run(make_config())
                self.assertEqual(result.stop_reason, StopReason.COMPLETED)
                self.assertEqual(len(result.pages), 1)
                self.assertEqual(parser.calls, [])


class AddressAndCancellationTests(EngineTestCase):
    async def test_loopback_start_is_rejected_unless_explicit_test_flag(self) -> None:
        start = "http://127.0.0.1:8080/docs/"
        robots = "http://127.0.0.1:8080/robots.txt"
        routes = {robots: robots_not_found(), start: html_response("<p>local</p>")}

        async def loopback(host: str, port: int) -> tuple[str, ...]:
            return ("127.0.0.1",)

        blocked_transport = ScriptedTransport(routes)
        blocked_engine, _, _ = self.build(blocked_transport, resolver=loopback)
        with self.assertRaises(UnsafeAddressError):
            await blocked_engine.run(make_config(start_url=start))
        self.assertEqual(blocked_transport.requests, [])
        self.assertTrue(blocked_transport.closed)

        allowed_transport = ScriptedTransport(routes)
        allowed_engine, _, _ = self.build(
            allowed_transport,
            resolver=loopback,
            allow_loopback_for_tests=True,
        )
        allowed_result = await allowed_engine.run(make_config(start_url=start))
        self.assertEqual(len(allowed_result.pages), 1)
        self.assertEqual([r.url for r in allowed_transport.requests], [robots, start])

    async def test_dns_failure_on_robots_fails_closed_without_requests(self) -> None:
        async def broken(host: str, port: int) -> tuple[str, ...]:
            raise OSError("resolver unavailable")

        transport = ScriptedTransport({})
        engine, _, _ = self.build(transport, resolver=broken)
        result = await engine.run(make_config())
        self.assertEqual(result.stop_reason, StopReason.ROBOTS_UNAVAILABLE)
        self.assertEqual(result.pages, ())
        self.assertEqual(transport.requests, [])
        self.assertTrue(transport.closed)

    async def test_cancel_before_start_makes_no_requests(self) -> None:
        transport = ScriptedTransport({})
        engine, _, _ = self.build(transport)
        token = CancelToken()
        token.cancel()
        result = await engine.run(make_config(), cancel_token=token)
        self.assertEqual(result.stop_reason, StopReason.CANCELLED)
        self.assertEqual(result.pages, ())
        self.assertEqual(transport.requests, [])
        self.assertTrue(transport.closed)

    async def test_cancel_during_cooldown_prevents_next_request(self) -> None:
        class BlockingSleep:
            def __init__(self) -> None:
                self.entered = asyncio.Event()

            async def sleep(self, delay: float) -> None:
                self.entered.set()
                await asyncio.Event().wait()

        transport = ScriptedTransport(
            {ROBOTS: robots_not_found(), START: html_response("<p>never</p>")}
        )
        blocking = BlockingSleep()
        engine, _, _ = self.build(transport, sleep=blocking.sleep)
        token = CancelToken()
        task = asyncio.create_task(engine.run(make_config(), cancel_token=token))
        await asyncio.wait_for(blocking.entered.wait(), timeout=1.0)
        token.cancel()
        result = await asyncio.wait_for(task, timeout=1.0)
        self.assertEqual(result.stop_reason, StopReason.CANCELLED)
        self.assertEqual([r.url for r in transport.requests], [ROBOTS])
        self.assertTrue(transport.closed)
        self.assertEqual(result.stats.requests_started, 1)

    async def test_cancel_while_streaming_closes_response_and_keeps_no_partial_page(self) -> None:
        class BlockingBodyResponse(FakeResponse):
            def __init__(self) -> None:
                super().__init__(status_code=200, headers={"content-type": "text/html"})
                self.blocked = asyncio.Event()
                self.ended = asyncio.Event()

            async def aiter_bytes(self):
                try:
                    yield b"<html>"
                    self.blocked.set()
                    await self.ended.wait()
                finally:
                    self.ended.set()

        body = BlockingBodyResponse()
        transport = ScriptedTransport({ROBOTS: robots_not_found(), START: body})
        engine, _, _ = self.build(transport)
        token = CancelToken()
        task = asyncio.create_task(engine.run(make_config(), cancel_token=token))
        await asyncio.wait_for(body.blocked.wait(), timeout=1.0)
        token.cancel()
        result = await asyncio.wait_for(task, timeout=1.0)
        self.assertEqual(result.stop_reason, StopReason.CANCELLED)
        self.assertEqual(result.pages, ())
        self.assertTrue(body.closed)
        self.assertTrue(body.ended.is_set())
        self.assertEqual([r.url for r in transport.requests], [ROBOTS, START])
        self.assertTrue(transport.closed)

    async def test_external_task_cancellation_propagates_and_closes_transport(self) -> None:
        class BlockingSleep:
            def __init__(self) -> None:
                self.entered = asyncio.Event()

            async def sleep(self, delay: float) -> None:
                self.entered.set()
                await asyncio.Event().wait()

        transport = ScriptedTransport(
            {ROBOTS: robots_not_found(), START: html_response("<p>never</p>")}
        )
        blocking = BlockingSleep()
        engine, _, _ = self.build(transport, sleep=blocking.sleep)
        task = asyncio.create_task(engine.run(make_config()))
        await asyncio.wait_for(blocking.entered.wait(), timeout=1.0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(transport.closed)
        self.assertEqual([r.url for r in transport.requests], [ROBOTS])


if __name__ == "__main__":
    unittest.main()
