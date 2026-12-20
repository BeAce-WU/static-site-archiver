from __future__ import annotations

import unittest
from typing import Any

from archiver.crawler import (
    CrawlEngine,
    FailureReason,
    StopReason,
)
from tests.support import (
    PUBLIC_IPV4,
    FakeClock,
    FakeResponse,
    FakeRobotsParser,
    FakeRobotsRules,
    ScriptedTransport,
    html_response,
    make_config,
    public_resolver,
    robots_not_found,
)


HTTPS_START = "https://example.test/docs/"
HTTPS_ROBOTS = "https://example.test/robots.txt"
HTTP_START = "http://example.test/docs/"
HTTP_START_PAGE = "http://example.test/docs/start.html"
HTTP_ROBOTS = "http://example.test/robots.txt"


def redirect(status: int, location: str | None) -> FakeResponse:
    headers = {} if location is None else {"location": location}
    return FakeResponse(status_code=status, headers=headers)


class RedirectTests(unittest.IsolatedAsyncioTestCase):
    def build(
        self,
        transport: ScriptedTransport,
        *,
        parser: FakeRobotsParser | None = None,
        resolver: Any = public_resolver,
    ) -> tuple[CrawlEngine, FakeClock]:
        clock = FakeClock()
        engine = CrawlEngine(
            transport,
            parser or FakeRobotsParser(),
            resolver=resolver,
            clock=clock,
            sleep=clock.sleep,
        )
        return engine, clock

    async def test_in_scope_redirect_keeps_depth_counts_rate_and_resolves_against_final_url(self) -> None:
        final = "https://example.test/docs/final.html"
        next_url = "https://example.test/docs/next.html"
        transport = ScriptedTransport(
            {
                HTTPS_ROBOTS: robots_not_found(),
                HTTPS_START: redirect(302, "final.html"),
                final: html_response('<a href="next.html">next</a>'),
                next_url: html_response("<p>next</p>"),
            }
        )
        engine, clock = self.build(transport)
        result = await engine.run(make_config())

        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(
            [(page.requested_url, page.final_url, page.depth) for page in result.pages],
            [
                (HTTPS_START, final, 0),
                (next_url, next_url, 1),
            ],
        )
        self.assertEqual(
            [request.url for request in transport.requests],
            [HTTPS_ROBOTS, HTTPS_START, final, next_url],
        )
        self.assertEqual(result.stats.redirects_followed, 1)
        self.assertEqual(result.stats.requests_started, 4)
        self.assertEqual(clock.sleep_calls, [1.5, 1.5, 1.5])
        self.assertEqual(transport.max_active, 1)
        self.assertTrue(transport.closed)

    async def test_all_standard_redirect_statuses_are_followed(self) -> None:
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                transport = ScriptedTransport(
                    {
                        HTTPS_ROBOTS: robots_not_found(),
                        HTTPS_START: redirect(status, "/docs/ok.html"),
                        "https://example.test/docs/ok.html": html_response("<p>ok</p>"),
                    }
                )
                engine, _ = self.build(transport)
                result = await engine.run(make_config())
                self.assertEqual(len(result.pages), 1)
                self.assertEqual(result.pages[0].final_url, "https://example.test/docs/ok.html")
                self.assertEqual(result.stats.redirects_followed, 1)

    async def test_redirect_loop_is_detected_before_repeating_request(self) -> None:
        a = "https://example.test/docs/a.html"
        b = "https://example.test/docs/b.html"
        transport = ScriptedTransport(
            {
                HTTPS_ROBOTS: robots_not_found(),
                HTTPS_START: redirect(302, "a.html"),
                a: redirect(302, "b.html"),
                b: redirect(302, "a.html"),
            }
        )
        engine, _ = self.build(transport)
        result = await engine.run(make_config())

        self.assertEqual(result.pages, ())
        self.assertEqual(
            [(item.url, item.reason, item.status_code) for item in result.failures],
            [(b, FailureReason.REDIRECT_LOOP, 302)],
        )
        self.assertEqual([r.url for r in transport.requests], [HTTPS_ROBOTS, HTTPS_START, a, b])

    async def test_max_redirects_is_enforced_before_requesting_the_next_hop(self) -> None:
        a = "https://example.test/docs/a.html"
        b = "https://example.test/docs/b.html"
        transport = ScriptedTransport(
            {
                HTTPS_ROBOTS: robots_not_found(),
                HTTPS_START: redirect(302, "a.html"),
                a: redirect(302, "b.html"),
            }
        )
        engine, _ = self.build(transport)
        result = await engine.run(make_config(max_redirects=1))

        self.assertEqual(result.pages, ())
        self.assertEqual(
            [(item.url, item.reason) for item in result.failures],
            [(a, FailureReason.TOO_MANY_REDIRECTS)],
        )
        self.assertEqual([r.url for r in transport.requests], [HTTPS_ROBOTS, HTTPS_START, a])

    async def test_cross_origin_prefix_escape_and_downgrade_redirects_are_rejected(self) -> None:
        cases = [
            ("cross-origin", "https://other.test/docs/out.html"),
            ("sibling-prefix", "https://example.test/docs-old/out.html"),
            ("dot-segment-escape", "../admin/out.html"),
            ("https-downgrade", "http://example.test/docs/out.html"),
        ]
        for label, location in cases:
            with self.subTest(case=label):
                transport = ScriptedTransport(
                    {
                        HTTPS_ROBOTS: robots_not_found(),
                        HTTPS_START: redirect(302, location),
                    }
                )
                engine, _ = self.build(transport)
                result = await engine.run(make_config())
                self.assertEqual(result.pages, ())
                self.assertEqual(result.failures[0].reason, FailureReason.REDIRECT_OUT_OF_SCOPE)
                self.assertEqual([r.url for r in transport.requests], [HTTPS_ROBOTS, HTTPS_START])
                self.assertTrue(transport.closed)

    async def test_missing_or_invalid_location_is_a_specific_failure(self) -> None:
        cases = [
            ("missing", None, FailureReason.REDIRECT_MISSING_LOCATION),
            ("blank", "   ", FailureReason.REDIRECT_MISSING_LOCATION),
            ("javascript", "javascript:alert(1)", FailureReason.INVALID_REDIRECT_URL),
            ("bad-port", "https://example.test:99999/docs/x", FailureReason.INVALID_REDIRECT_URL),
            ("credentials", "https://user:pass@example.test/docs/x", FailureReason.INVALID_REDIRECT_URL),
        ]
        for label, location, reason in cases:
            with self.subTest(case=label):
                transport = ScriptedTransport(
                    {HTTPS_ROBOTS: robots_not_found(), HTTPS_START: redirect(302, location)}
                )
                engine, _ = self.build(transport)
                result = await engine.run(make_config())
                self.assertEqual(result.failures[0].reason, reason)
                self.assertEqual([r.url for r in transport.requests], [HTTPS_ROBOTS, HTTPS_START])

    async def test_redirect_target_is_checked_against_robots_rules(self) -> None:
        rules = FakeRobotsRules(allow=lambda url: "/private" not in url)
        transport = ScriptedTransport(
            {
                HTTPS_ROBOTS: html_response("User-agent: *\nDisallow: /docs/private\n", content_type="text/plain"),
                HTTPS_START: redirect(302, "private/secret.html"),
            }
        )
        engine, _ = self.build(transport, parser=FakeRobotsParser(rules))
        result = await engine.run(make_config())
        self.assertEqual(result.pages, ())
        self.assertEqual(result.failures[0].reason, FailureReason.ROBOTS_DENIED)
        self.assertEqual([r.url for r in transport.requests], [HTTPS_ROBOTS, HTTPS_START])


class HttpsUpgradeTests(unittest.IsolatedAsyncioTestCase):
    def build(
        self,
        transport: ScriptedTransport,
        *,
        parser: FakeRobotsParser | None = None,
        resolver: Any = public_resolver,
    ) -> tuple[CrawlEngine, FakeClock]:
        clock = FakeClock()
        engine = CrawlEngine(
            transport,
            parser or FakeRobotsParser(),
            resolver=resolver,
            clock=clock,
            sleep=clock.sleep,
        )
        return engine, clock

    async def test_seed_http_to_https_upgrade_updates_scope_for_its_links(self) -> None:
        final = "https://example.test/docs/home.html"
        next_url = "https://example.test/docs/next.html"
        transport = ScriptedTransport(
            {
                HTTP_ROBOTS: robots_not_found(),
                HTTP_START: redirect(301, "https://example.test/docs/home.html"),
                final: html_response(
                    '<a href="next.html">next</a>'
                    '<a href="http://example.test/docs/insecure.html">downgrade</a>'
                ),
                next_url: html_response("<p>next</p>"),
            }
        )
        engine, _ = self.build(transport)
        result = await engine.run(make_config(start_url=HTTP_START))

        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(
            [(page.requested_url, page.final_url, page.depth) for page in result.pages],
            [(HTTP_START, final, 0), (next_url, next_url, 1)],
        )
        self.assertEqual(
            [r.url for r in transport.requests],
            [HTTP_ROBOTS, HTTP_START, final, next_url],
        )
        self.assertEqual(result.stats.redirects_followed, 1)
        self.assertEqual(result.stats.links_out_of_scope, 1)
        self.assertNotIn("http://example.test/docs/insecure.html", [r.url for r in transport.requests])

    async def test_robots_https_upgrade_is_applied_to_the_http_seed(self) -> None:
        https_robots = "https://example.test/robots.txt"
        https_seed = "https://example.test/docs/start.html"
        https_next = "https://example.test/docs/next.html"
        transport = ScriptedTransport(
            {
                HTTP_ROBOTS: redirect(301, https_robots),
                https_robots: html_response("User-agent: *\nAllow: /\n", content_type="text/plain"),
                https_seed: html_response('<a href="next.html">next</a>'),
                https_next: html_response("<p>next</p>"),
            }
        )
        engine, _ = self.build(transport)
        result = await engine.run(make_config(start_url=HTTP_START_PAGE))

        self.assertEqual(result.stop_reason, StopReason.COMPLETED)
        self.assertEqual(
            [(page.requested_url, page.final_url, page.depth) for page in result.pages],
            [(https_seed, https_seed, 0), (https_next, https_next, 1)],
        )
        self.assertEqual(
            [r.url for r in transport.requests],
            [HTTP_ROBOTS, https_robots, https_seed, https_next],
        )
        self.assertEqual(result.stats.redirects_followed, 1)
        self.assertNotIn(HTTP_START_PAGE, [r.url for r in transport.requests])

    async def test_plain_https_links_do_not_upgrade_an_http_scope(self) -> None:
        # The seed stays on HTTP.  A child link only becomes eligible for HTTPS
        # if it is a redirect of the HTTP child itself; plain HTTP->HTTPS links
        # are out of scope.  This fixture keeps the scope on HTTP.
        child_http = "http://example.test/docs/child.html"
        child_https = "https://example.test/docs/child.html"
        transport = ScriptedTransport(
            {
                HTTP_ROBOTS: robots_not_found(),
                HTTP_START: html_response('<a href="child.html">child</a>'),
                child_http: html_response('<a href="https://example.test/docs/other.html">absolute</a>'),
            }
        )
        engine, _ = self.build(transport)
        result = await engine.run(make_config(start_url=HTTP_START))
        self.assertEqual(
            [page.requested_url for page in result.pages],
            [HTTP_START, child_http],
        )
        self.assertEqual(result.stats.links_out_of_scope, 1)
        self.assertNotIn(child_https, [r.url for r in transport.requests])

    async def test_robots_redirect_loop_fails_closed(self) -> None:
        transport = ScriptedTransport(
            {
                HTTPS_ROBOTS: redirect(301, "/robots-alt.txt"),
                "https://example.test/robots-alt.txt": redirect(301, "/robots.txt"),
            }
        )
        engine, _ = self.build(transport)
        result = await engine.run(make_config())
        self.assertEqual(result.stop_reason, StopReason.ROBOTS_UNAVAILABLE)
        self.assertEqual(
            [r.url for r in transport.requests],
            [HTTPS_ROBOTS, "https://example.test/robots-alt.txt"],
        )

    async def test_untrusted_dns_answer_after_redirect_is_rejected_before_request(self) -> None:
        next_url = "https://example.test/docs/next.html"
        calls = 0

        async def rebinding(host: str, port: int) -> tuple[str, ...]:
            nonlocal calls
            calls += 1
            return (PUBLIC_IPV4,) if calls <= 2 else ("127.0.0.1",)

        transport = ScriptedTransport(
            {
                HTTPS_ROBOTS: robots_not_found(),
                HTTPS_START: redirect(302, "next.html"),
                next_url: html_response("<p>must not be requested</p>"),
            }
        )
        engine, _ = self.build(transport, resolver=rebinding)
        result = await engine.run(make_config())
        self.assertEqual(result.pages, ())
        self.assertEqual(
            [(item.url, item.reason) for item in result.failures],
            [(next_url, FailureReason.UNSAFE_ADDRESS)],
        )
        self.assertEqual([r.url for r in transport.requests], [HTTPS_ROBOTS, HTTPS_START])


if __name__ == "__main__":
    unittest.main()
