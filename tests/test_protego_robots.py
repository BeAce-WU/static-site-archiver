"""Tests for the real protego-backed robots parser adapter."""

from __future__ import annotations

import unittest
from textwrap import dedent

from archiver.crawler.protego_robots import ProtegoRobotsParser
from archiver.crawler.robots import RobotsPolicy


AGENT = "StaticSiteArchiver/0.1"
ORIGIN = "https://example.test"


class ProtegoRobotsAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = ProtegoRobotsParser()

    def test_specific_user_agent_rules_and_crawl_delay(self) -> None:
        content = dedent("""
        User-agent: *
        Disallow: /private/
        Allow: /private/public/
        Crawl-delay: 3.5

        User-agent: StaticSiteArchiver
        Disallow: /docs/blocked
        Crawl-delay: 4

        User-agent: OtherBot
        Disallow: /
        """)
        rules = self.parser.parse(content, AGENT)
        self.assertTrue(rules.allows(f"{ORIGIN}/"))
        self.assertTrue(rules.allows(f"{ORIGIN}/docs/ok"))
        self.assertFalse(rules.allows(f"{ORIGIN}/docs/blocked"))
        self.assertFalse(rules.allows(f"{ORIGIN}/docs/blocked/child"))
        self.assertEqual(rules.crawl_delay_seconds(), 4.0)

    def test_wildcard_group_is_used_when_no_specific_group_exists(self) -> None:
        content = dedent("""
        User-agent: *
        Disallow: /private/
        Allow: /private/public/
        Crawl-delay: 3.5
        """)
        rules = self.parser.parse(content, AGENT)
        self.assertTrue(rules.allows(f"{ORIGIN}/docs/ok"))
        self.assertFalse(rules.allows(f"{ORIGIN}/private/secret"))
        self.assertTrue(rules.allows(f"{ORIGIN}/private/public/notice"))
        self.assertEqual(rules.crawl_delay_seconds(), 3.5)

    def test_empty_or_comment_only_file_allows_and_has_no_delay(self) -> None:
        for content in ("", "# no rules here\n\n"):
            with self.subTest(content=content):
                rules = self.parser.parse(content, AGENT)
                self.assertTrue(rules.allows(f"{ORIGIN}/anything"))
                self.assertIsNone(rules.crawl_delay_seconds())

    def test_policy_preserves_denial_and_sanitises_small_delay(self) -> None:
        content = dedent("""
        User-agent: *
        Disallow: /private/
        Crawl-delay: 0.5
        """)
        policy = RobotsPolicy.from_rules(self.parser.parse(content, AGENT))
        self.assertFalse(policy.allows(f"{ORIGIN}/private/x"))
        self.assertTrue(policy.allows(f"{ORIGIN}/public/x"))
        # The base configuration already enforces 1.5 seconds; a smaller
        # robots value cannot reduce it.
        self.assertEqual(policy.crawl_delay_seconds(), 1.5)

    def test_invalid_adapter_inputs_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.parser.parse("", "   ")
        with self.assertRaises(TypeError):
            self.parser.parse(None, AGENT)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            self.parser.parse("", None)  # type: ignore[arg-type]

    def test_each_parse_returns_rules_bound_to_its_agent(self) -> None:
        content = dedent("""
        User-agent: StaticSiteArchiver
        Disallow: /for-archiver/

        User-agent: *
        Disallow: /for-everyone/
        """)
        crawler_rules = self.parser.parse(content, AGENT)
        other_rules = self.parser.parse(content, "UnrelatedBot/1.0")
        self.assertFalse(crawler_rules.allows(f"{ORIGIN}/for-archiver/x"))
        self.assertTrue(crawler_rules.allows(f"{ORIGIN}/for-everyone/x"))
        self.assertFalse(other_rules.allows(f"{ORIGIN}/for-everyone/x"))


if __name__ == "__main__":
    unittest.main()
