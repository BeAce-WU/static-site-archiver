from __future__ import annotations

import unittest

from archiver.crawler.config import CrawlConfig
from archiver.crawler.url_policy import (
    AddressPolicy,
    AddressResolutionError,
    CrawlScope,
    UnsafeAddressError,
    UrlPolicyError,
    is_public_address,
    normalize_http_url,
)
from tests.support import PUBLIC_IPV4, PUBLIC_IPV6


class UrlNormalizationTests(unittest.TestCase):
    def test_canonical_components_and_fragment_removed(self) -> None:
        url = normalize_http_url("  HTTPS://Example.TEST:443/a/./b/../c?x=1&y=2#section  ")
        self.assertEqual(url.scheme, "https")
        self.assertEqual(url.host, "example.test")
        self.assertEqual(url.port, 443)
        self.assertEqual(url.path, "/a/c")
        self.assertEqual(url.query, "x=1&y=2")
        self.assertEqual(url.url, "https://example.test/a/c?x=1&y=2")

    def test_default_ports_are_omitted_and_nondefault_ports_preserved(self) -> None:
        self.assertEqual(normalize_http_url("http://example.test:80").url, "http://example.test/")
        self.assertEqual(
            normalize_http_url("https://example.test:8443/a").url,
            "https://example.test:8443/a",
        )
        self.assertEqual(normalize_http_url("http://example.test:8080").port, 8080)

    def test_percent_encoding_and_dot_segment_normalisation(self) -> None:
        self.assertEqual(
            normalize_http_url("https://example.test/docs/%2e%2e/admin").path,
            "/admin",
        )
        self.assertEqual(normalize_http_url("https://example.test/a%7eb").path, "/a~b")
        self.assertEqual(
            normalize_http_url("https://example.test/docs\\..\\admin").path,
            "/admin",
        )
        self.assertEqual(normalize_http_url("https://example.test/a b").path, "/a%20b")
        self.assertEqual(
            normalize_http_url("https://example.test/a?q=%7e%2f").query,
            "q=~%2F",
        )

    def test_foreign_and_unsafe_urls_are_rejected(self) -> None:
        invalid = [
            "",
            "relative/path",
            "//example.test/path",
            "ftp://example.test/file",
            "file:///D:/secret.txt",
            "javascript:alert(1)",
            "mailto:user@example.test",
            "https://user:pass@example.test/",
            "https://user@example.test/",
            "https://example.test:0/",
            "https://example.test:99999/",
            "https://example.test/a\nb",
            "https://example.test/a%2fb",
            "https://example.test/a%5cb",
            "https://example.test/a%00b",
            "https://exa mple.test/",
            "https://example.test\\@evil.test/",
        ]
        for raw in invalid:
            with self.subTest(raw=raw):
                with self.assertRaises(UrlPolicyError):
                    normalize_http_url(raw)

    def test_internationalised_hostname_uses_idna(self) -> None:
        url = normalize_http_url("https://例子.测试/path")
        self.assertTrue(url.host.startswith("xn--"))
        self.assertNotIn("例子", url.url)

    def test_ipv6_literal_is_compressed_bracketed_and_scoped_normally(self) -> None:
        url = normalize_http_url(
            "https://[2606:4700:4700:0:0:0:0:1111]:443/docs/%2e%2e/x?q=1#part"
        )
        self.assertEqual(url.url, "https://[2606:4700:4700::1111]/x?q=1")
        self.assertEqual(url.host, "2606:4700:4700::1111")
        self.assertEqual(url.port, 443)
        self.assertTrue(is_public_address(url.host))
        scope = CrawlScope.from_start("https://[2606:4700:4700::1111]/docs/a")
        self.assertFalse(scope.contains(url))
        self.assertTrue(
            scope.contains(normalize_http_url("https://[2606:4700:4700::1111]/docs/y"))
        )
        self.assertFalse(
            scope.contains(normalize_http_url("https://[2606:4700:4700::1112]/docs/y"))
        )


class ScopeTests(unittest.TestCase):
    def test_default_prefix_is_start_directory_with_segment_boundary(self) -> None:
        scope = CrawlScope.from_start("https://example.test/docs/intro.html")
        self.assertEqual(scope.prefix, "/docs")
        self.assertTrue(scope.contains(normalize_http_url("https://example.test/docs/")))
        self.assertTrue(scope.contains(normalize_http_url("https://example.test/docs/a/b")))
        self.assertFalse(scope.contains(normalize_http_url("https://example.test/docs-old/x")))
        self.assertFalse(scope.contains(normalize_http_url("https://example.test/other")))
        self.assertFalse(scope.contains(normalize_http_url("http://example.test/docs/a")))
        self.assertFalse(scope.contains(normalize_http_url("https://example.test:8443/docs/a")))
        self.assertFalse(scope.contains(normalize_http_url("https://other.test/docs/a")))

    def test_root_directory_contains_whole_origin(self) -> None:
        scope = CrawlScope.from_start("https://example.test/")
        self.assertEqual(scope.prefix, "/")
        self.assertTrue(scope.contains(normalize_http_url("https://example.test/anything")))
        self.assertFalse(scope.contains(normalize_http_url("https://example.test.evil/a")))

    def test_explicit_path_and_same_origin_url_prefixes(self) -> None:
        start = "https://example.test/docs/intro.html"
        self.assertEqual(CrawlScope.from_start(start, "/manual/").prefix, "/manual")
        self.assertEqual(
            CrawlScope.from_start(start, "https://EXAMPLE.test:443/manual/").prefix,
            "/manual",
        )
        self.assertEqual(CrawlScope.from_start(start, "/docs/a/../b/").prefix, "/docs/b")
        for bad in ("manual", "https://other.test/manual", "/manual?x=1", "//example.test/manual"):
            with self.subTest(prefix=bad):
                with self.assertRaises(UrlPolicyError):
                    CrawlScope.from_start(start, bad)

    def test_robots_and_https_upgrade_helpers(self) -> None:
        scope = CrawlScope.from_start("http://example.test:80/docs/")
        upgraded = scope.upgrade_to_https()
        self.assertIsNotNone(upgraded)
        assert upgraded is not None
        self.assertEqual(upgraded.origin, ("https", "example.test", 443))
        self.assertEqual(upgraded.prefix, "/docs")
        self.assertEqual(scope.robots_url, "http://example.test/robots.txt")
        self.assertIsNone(upgraded.upgrade_to_https())


class ConfigTests(unittest.TestCase):
    def test_defaults_and_normalised_values(self) -> None:
        config = CrawlConfig(start_url="https://EXAMPLE.test:443/docs/start.html#ignored")
        self.assertEqual(config.start_url, "https://example.test/docs/start.html")
        self.assertEqual(config.path_prefix, "/docs")
        self.assertEqual(config.max_depth, 2)
        self.assertEqual(config.max_pages, 100)
        self.assertEqual(config.request_interval_seconds, 1.5)
        self.assertEqual(config.timeout_seconds, 15.0)
        self.assertEqual(config.max_redirects, 5)
        self.assertEqual(config.max_response_bytes, 5 * 1024 * 1024)
        self.assertEqual(config.USER_AGENT, "StaticSiteArchiver/0.1")
        self.assertTrue(config.scope.contains(normalize_http_url(config.start_url)))

    def test_valid_boundary_values(self) -> None:
        low = CrawlConfig(
            start_url="http://example.test/",
            max_depth=0,
            max_pages=1,
            request_interval_seconds=1.5,
            timeout_seconds=1,
            max_redirects=0,
            max_response_bytes=64 * 1024,
        )
        high = CrawlConfig(
            start_url="http://example.test/",
            max_depth=32,
            max_pages=100_000,
            request_interval_seconds=3600,
            timeout_seconds=120,
            max_redirects=10,
            max_response_bytes=20 * 1024 * 1024,
        )
        self.assertEqual(low.max_response_bytes, 64 * 1024)
        self.assertEqual(high.max_redirects, 10)
        self.assertIsInstance(low.timeout_seconds, float)

    def test_invalid_parameters_are_rejected(self) -> None:
        base = {"start_url": "https://example.test/"}
        cases = [
            {"max_depth": -1},
            {"max_depth": 33},
            {"max_depth": True},
            {"max_depth": 1.5},
            {"max_pages": 0},
            {"max_pages": 100_001},
            {"max_pages": False},
            {"request_interval_seconds": 1.49},
            {"request_interval_seconds": float("nan")},
            {"request_interval_seconds": float("inf")},
            {"request_interval_seconds": True},
            {"request_interval_seconds": 3600.1},
            {"timeout_seconds": 0.5},
            {"timeout_seconds": 121},
            {"max_redirects": -1},
            {"max_redirects": 11},
            {"max_response_bytes": 64 * 1024 - 1},
            {"max_response_bytes": 20 * 1024 * 1024 + 1},
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    CrawlConfig(**base, **overrides)

    def test_config_is_frozen_and_user_agent_is_not_an_input(self) -> None:
        config = CrawlConfig(start_url="https://example.test/")
        with self.assertRaises(Exception):
            config.max_pages = 9  # type: ignore[misc]
        with self.assertRaises(TypeError):
            CrawlConfig(start_url="https://example.test/", user_agent="Other")  # type: ignore[call-arg]


class AddressPolicyTests(unittest.IsolatedAsyncioTestCase):
    def test_public_literal_classification(self) -> None:
        self.assertTrue(is_public_address(PUBLIC_IPV4))
        self.assertTrue(is_public_address(PUBLIC_IPV6))
        for value in (
            "127.0.0.1",
            "10.0.0.1",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.169.254",
            "100.64.0.1",
            "224.0.0.1",
            "0.0.0.0",
            "::1",
            "fe80::1",
            "fc00::1",
            "::ffff:127.0.0.1",
            "not-an-ip",
        ):
            with self.subTest(value=value):
                self.assertFalse(is_public_address(value))

    async def test_all_resolved_addresses_must_be_public(self) -> None:
        url = normalize_http_url("https://public.example.test/")

        async def public(host: str, port: int) -> tuple[str, ...]:
            return (PUBLIC_IPV4, PUBLIC_IPV6)

        async def mixed(host: str, port: int) -> tuple[str, ...]:
            return (PUBLIC_IPV4, "10.0.0.7")

        await AddressPolicy(public).validate(url)
        with self.assertRaises(UnsafeAddressError):
            await AddressPolicy(mixed).validate(url)

    async def test_loopback_only_allowed_with_explicit_test_flag(self) -> None:
        url = normalize_http_url("http://127.0.0.1:8080/docs/")

        async def loopback(host: str, port: int) -> tuple[str, ...]:
            return ("127.0.0.1",)

        with self.assertRaises(UnsafeAddressError):
            await AddressPolicy(loopback).validate(url)
        await AddressPolicy(loopback, allow_loopback_for_tests=True).validate(url)

        async def mixed(host: str, port: int) -> tuple[str, ...]:
            return ("127.0.0.1", PUBLIC_IPV4)

        with self.assertRaises(UnsafeAddressError):
            await AddressPolicy(mixed, allow_loopback_for_tests=True).validate(url)

    async def test_resolver_errors_and_empty_answers_fail_closed(self) -> None:
        url = normalize_http_url("https://example.test/")

        async def broken(host: str, port: int) -> tuple[str, ...]:
            raise OSError("resolver unavailable")

        async def empty(host: str, port: int) -> tuple[str, ...]:
            return ()

        async def invalid(host: str, port: int) -> tuple[str, ...]:
            return ("not-an-ip",)

        with self.assertRaises(AddressResolutionError):
            await AddressPolicy(broken).validate(url)
        with self.assertRaises(AddressResolutionError):
            await AddressPolicy(empty).validate(url)
        with self.assertRaises(UnsafeAddressError):
            await AddressPolicy(invalid).validate(url)


if __name__ == "__main__":
    unittest.main()
