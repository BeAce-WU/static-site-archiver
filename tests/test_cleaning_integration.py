"""Loopback-only handoff test: real crawl adapters -> RawPage -> PageCleaner."""

from __future__ import annotations

import pytest
from lxml import html

from archiver.cleaning import ExtractionMode, PageCleaner
from archiver.crawler import CrawlConfig, CrawlEngine, StopReason
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.protego_robots import ProtegoRobotsParser
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


HOME_HTML = """<!doctype html>
<html lang="en"><head><title>Loopback home | Cleaning handoff</title></head>
<body>
  <header><nav aria-label="Portal navigation"><a href="/">Portal Home</a><a href="/about">Portal About</a></nav></header>
  <main><article>
    <h1>Loopback archive handoff</h1>
    <p>This synthetic article is served by a local loopback fixture. It contains enough ordinary prose for generic content extraction to identify the article body while ignoring the page header, navigation, comments and footer. No real website is contacted.</p>
    <p>The following link should be rewritten only because its absolute URL is present in archive_paths: <a href="next.html">Continue to the next cleaned page</a>. The surrounding sentence adds context so the anchor is not mistaken for link-only boilerplate.</p>
    <h2>A subsection from the first page</h2>
    <p>The second paragraph continues with generic filler about safe HTML, relative links and sanitised markup. It mentions <strong>strong emphasis</strong> and <code>clean_page()</code> without any site-specific processing.</p>
    <aside class="ad-box">Advert placeholder inside the article must be discarded.</aside>
    <section id="comments"><h2>Comment placeholder</h2><p>This comment placeholder must not survive cleaning.</p></section>
  </article></main>
  <footer>Footer boilerplate from the loopback fixture.</footer>
</body></html>"""


NEXT_HTML = """<!doctype html>
<html lang="en"><head><title>Loopback next | Cleaning handoff</title></head>
<body>
  <nav><a href="/">Portal Home</a></nav>
  <main><article>
    <h1>The second cleaned page</h1>
    <p>This is the second synthetic page returned by the local fixture server. It verifies that every RawPage produced by the real crawler pipeline can be handed to the generic cleaner and that the archive mapping can be applied consistently across two pages.</p>
    <p>Return to the first article through this mapped link: <a href="index.html">Back to the first handoff page</a>. It should become a relative link in the cleaned fragment, never an absolute filesystem path.</p>
    <ul><li>First retained item</li><li>Second retained item</li></ul>
  </article></main>
  <footer>Footer boilerplate that should disappear.</footer>
</body></html>"""


@pytest.mark.asyncio
async def test_real_loopback_crawl_hands_two_pages_to_cleaner_and_rewrites_both_links() -> None:
    routes = {
        "/robots.txt": route(
            "User-agent: *\nAllow: /\n",
            content_type="text/plain; charset=utf-8",
        ),
        "/docs/index.html": route(HOME_HTML),
        "/docs/next.html": route(NEXT_HTML),
    }
    with LocalTestServer(routes) as server:
        home_url = server.url("/docs/index.html")
        next_url = server.url("/docs/next.html")
        config = CrawlConfig(
            start_url=home_url,
            max_depth=1,
            max_pages=10,
            request_interval_seconds=1.5,
            timeout_seconds=5.0,
        )
        engine = CrawlEngine(
            HttpxTransport.from_config(config),
            ProtegoRobotsParser(),
            resolver=loopback_resolver,
            allow_loopback_for_tests=True,
        )
        crawl_result = await engine.run(config)
        requests = [record.path for record in server.records]

    assert crawl_result.stop_reason == StopReason.COMPLETED
    assert requests == ["/robots.txt", "/docs/index.html", "/docs/next.html"]
    assert [(page.requested_url, page.final_url, page.depth) for page in crawl_result.pages] == [
        (home_url, home_url, 0),
        (next_url, next_url, 1),
    ]

    mapping = {
        home_url: "pages/docs/index.html",
        next_url: "pages/docs/next.html",
    }
    cleaner = PageCleaner()
    cleaned = {
        page.final_url: cleaner.clean(
            page,
            archive_path=mapping[page.final_url],
            archive_paths=mapping,
        )
        for page in crawl_result.pages
    }

    home = cleaned[home_url]
    second = cleaned[next_url]
    assert home.title.startswith("Loopback home")
    assert second.title.startswith("Loopback next")
    assert home.stats.extraction_mode == ExtractionMode.TRAFILATURA
    assert second.stats.extraction_mode == ExtractionMode.TRAFILATURA

    home_root = html.fragment_fromstring(home.html_fragment, create_parent="div")
    second_root = html.fragment_fromstring(second.html_fragment, create_parent="div")
    home_anchors = {("".join(a.itertext())): a for a in home_root.iter("a")}
    second_anchors = {("".join(a.itertext())): a for a in second_root.iter("a")}
    assert home_anchors["Continue to the next cleaned page"].get("href") == "next.html"
    assert home_anchors["Continue to the next cleaned page"].get("rel") is None
    assert second_anchors["Back to the first handoff page"].get("href") == "index.html"
    assert second_anchors["Back to the first handoff page"].get("rel") is None
    assert home.stats.internal_links == 1
    assert second.stats.internal_links == 1

    home_text = "".join(home_root.itertext())
    second_text = "".join(second_root.itertext())
    assert "Loopback archive handoff" in home_text
    assert "The second cleaned page" in second_text
    for noise in (
        "Portal Home",
        "Portal About",
        "Advert placeholder",
        "Comment placeholder",
        "This comment placeholder must not survive",
        "Footer boilerplate from the loopback fixture",
    ):
        assert noise not in home_text
    assert "Footer boilerplate that should disappear" not in second_text
    assert "script" not in home.html_fragment.lower()
    assert "script" not in second.html_fragment.lower()
