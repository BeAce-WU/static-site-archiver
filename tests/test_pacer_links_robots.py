from __future__ import annotations

import unittest

from archiver.crawler.links import (
    decode_html,
    extract_links,
    parse_content_type,
)
from archiver.crawler.pacer import RequestPacer, validate_interval
from archiver.crawler.robots import RobotsMode, RobotsPolicy
from tests.support import FakeClock, FakeRobotsParser, FakeRobotsRules


class PacerTests(unittest.IsolatedAsyncioTestCase):
    def test_interval_validation(self) -> None:
        self.assertEqual(validate_interval(1.5), 1.5)
        self.assertEqual(validate_interval(3600), 3600.0)
        for bad in (1.49, 0, -1, True, float("nan"), float("inf"), 3600.1, "1.5"):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    validate_interval(bad)  # type: ignore[arg-type]

    async def test_first_request_is_immediate_and_later_requests_cool_down(self) -> None:
        clock = FakeClock()
        pacer = RequestPacer(1.5, clock=clock, sleep=clock.sleep)

        await pacer.acquire()
        self.assertEqual(clock.sleep_calls, [])
        clock.advance(0.4)
        pacer.release()

        await pacer.acquire()
        self.assertEqual(clock.sleep_calls, [1.5])
        self.assertAlmostEqual(clock.now, 1.9)
        pacer.release()

        # The request itself took longer than the interval: no extra wait.
        clock.advance(2.0)
        await pacer.acquire()
        self.assertEqual(clock.sleep_calls, [1.5])

    async def test_context_manager_releases_after_an_error(self) -> None:
        clock = FakeClock()
        pacer = RequestPacer(1.5, clock=clock, sleep=clock.sleep)
        with self.assertRaises(RuntimeError):
            async with pacer:
                clock.advance(0.2)
                raise RuntimeError("request failed")
        await pacer.acquire()
        self.assertEqual(clock.sleep_calls, [1.5])

    async def test_interval_only_rises_and_invalid_crawl_delay_is_rejected(self) -> None:
        clock = FakeClock()
        pacer = RequestPacer(1.5, clock=clock, sleep=clock.sleep)
        pacer.raise_interval(4.0)
        self.assertEqual(pacer.interval_seconds, 4.0)
        pacer.raise_interval(2.0)
        pacer.raise_interval(0.5)
        self.assertEqual(pacer.interval_seconds, 4.0)
        for bad in (float("nan"), float("inf"), True, "3"):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    pacer.raise_interval(bad)  # type: ignore[arg-type]


class RobotsPolicyTests(unittest.TestCase):
    def test_modes_are_fail_closed_and_do_not_share_rules(self) -> None:
        allow = RobotsPolicy.allow_all()
        deny = RobotsPolicy.disallow_all()
        rules = FakeRobotsRules(allow=lambda url: "private" not in url)
        custom = RobotsPolicy.from_rules(rules)
        self.assertTrue(allow.allows("https://example.test/private"))
        self.assertFalse(deny.allows("https://example.test/public"))
        self.assertTrue(custom.allows("https://example.test/public"))
        self.assertFalse(custom.allows("https://example.test/private"))
        self.assertEqual(allow.mode, RobotsMode.ALLOW_ALL)
        with self.assertRaises(ValueError):
            RobotsPolicy(RobotsMode.RULES)
        with self.assertRaises(ValueError):
            RobotsPolicy(RobotsMode.ALLOW_ALL, rules)

    def test_crawl_delay_is_sanitised_and_never_lowers_minimum(self) -> None:
        self.assertIsNone(RobotsPolicy.allow_all().crawl_delay_seconds())
        self.assertEqual(
            RobotsPolicy.from_rules(FakeRobotsRules(delay=4)).crawl_delay_seconds(),
            4.0,
        )
        self.assertEqual(
            RobotsPolicy.from_rules(FakeRobotsRules(delay=0.2)).crawl_delay_seconds(),
            1.5,
        )
        for bad in (-1.0, 0.0, float("nan"), float("inf"), True, "4"):
            with self.subTest(delay=bad):
                policy = RobotsPolicy.from_rules(FakeRobotsRules(delay=bad))  # type: ignore[arg-type]
                self.assertIsNone(policy.crawl_delay_seconds())

    def test_parser_protocol_is_deterministic(self) -> None:
        parser = FakeRobotsParser(FakeRobotsRules(delay=2.5))
        parsed = parser.parse("User-agent: *\nDisallow: /private\n", "StaticSiteArchiver/0.1")
        self.assertEqual(parsed.crawl_delay_seconds(), 2.5)
        self.assertEqual(
            parser.calls,
            [("User-agent: *\nDisallow: /private\n", "StaticSiteArchiver/0.1")],
        )


class LinkExtractionTests(unittest.TestCase):
    def test_content_type_parsing(self) -> None:
        self.assertEqual(
            parse_content_type("Text/HTML; Charset=UTF-8"),
            ("text/html", "utf-8"),
        )
        self.assertEqual(parse_content_type(None), ("application/octet-stream", None))

    def test_decoding_header_bom_meta_and_fallback(self) -> None:
        legacy = '<a href="/中文">正文</a>'.encode("gb18030")
        decoded = decode_html(legacy, "text/html; charset=gb2312")
        self.assertEqual(decoded.charset, "gb18030")
        self.assertIn("/中文", decoded.text)

        meta = b'<meta charset="utf-8"><a href="/meta">x</a>'
        self.assertEqual(decode_html(meta).charset, "utf-8")
        self.assertIn("/meta", decode_html(meta).text)

        bom = b"\xef\xbb\xbf<a href='/bom'>x</a>"
        self.assertEqual(decode_html(bom, "text/html; charset=windows-1252").charset, "utf-8-sig")
        self.assertTrue(decode_html(bom).text.startswith("<a href='/bom'>"))

        header_wins = '<meta charset="gbk"><a href="/café">x</a>'.encode("utf-8")
        self.assertEqual(decode_html(header_wins, "text/html; charset=utf-8").charset, "utf-8")

        unknown = "<a href='/fallback'>x</a>".encode("utf-8")
        self.assertEqual(decode_html(unknown, "text/html; charset=no-such-codec").charset, "utf-8")

    def test_links_are_ordered_resolved_and_base_href_is_honoured(self) -> None:
        html = """
        <html><body>
          <a href="one.html">one</a>
          <a href="/docs/absolute?x=1&amp;y=2#part">absolute</a>
          <a href="../up.html">up</a>
          <a href="#local">fragment only</a>
          <a href="">empty</a>
          <a>no href</a>
        </body></html>
        """
        links = extract_links(html, "https://example.test/docs/base/page.html")
        self.assertEqual(
            links,
            (
                "https://example.test/docs/base/one.html",
                "https://example.test/docs/absolute?x=1&y=2#part",
                "https://example.test/docs/up.html",
                "https://example.test/docs/base/page.html#local",
            ),
        )

        with_base = """
        <base target="_blank"><base href="/docs/guide/">
        <a href="intro.html">intro</a>
        <a href="../other.html">other</a>
        """
        self.assertEqual(
            extract_links(with_base, "https://example.test/docs/page.html"),
            (
                "https://example.test/docs/guide/intro.html",
                "https://example.test/docs/other.html",
            ),
        )

    def test_only_static_anchor_markup_is_extracted(self) -> None:
        html = """
        <!-- <a href="/docs/commented.html">comment</a> -->
        <script>
          const fake = '<a href="/docs/from-script.html">script</a>';
          document.write('<a href="/docs/dynamic.html">dynamic</a>');
        </script>
        <style>.x { background: url('/docs/from-style.png'); }</style>
        <a href="javascript:void(0)">js link</a>
        <a href="/docs/real.html" data-x="1">real</a>
        <a href=/docs/unquoted.html>unquoted</a>
        <a href="/docs/entity?a=1&amp;b=2">entity</a>
        <a href="/docs/unclosed.html">unclosed
        """
        self.assertEqual(
            extract_links(html, "https://example.test/docs/"),
            (
                "javascript:void(0)",
                "https://example.test/docs/real.html",
                "https://example.test/docs/unquoted.html",
                "https://example.test/docs/entity?a=1&b=2",
                "https://example.test/docs/unclosed.html",
            ),
        )


if __name__ == "__main__":
    unittest.main()
