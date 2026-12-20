"""Bounded pre-scan estimation tests using in-memory transport doubles."""

from __future__ import annotations

import pytest

from archiver.crawler import CrawlConfig, CrawlEngine
from archiver.estimator import EstimateError, Estimator
from tests.support import (
    FakeClock,
    FakeRobotsParser,
    FakeResponse,
    ScriptedTransport,
    html_response,
    public_resolver,
)


START = "https://example.test/docs/"
ROBOTS = "https://example.test/robots.txt"


@pytest.mark.asyncio
async def test_estimate_samples_at_most_three_pages_and_reports_rough_ranges() -> None:
    routes = {ROBOTS: FakeResponse(status_code=404)}
    routes[START] = html_response("".join(f'<a href="p{i}.html">page {i}</a>' for i in range(1, 8)))
    for i in range(1, 8):
        routes[f"https://example.test/docs/p{i}.html"] = html_response(
            f'<h1>Page {i}</h1><p>sample body {"word " * (50 + i)}</p><a href="p{(i % 7) + 1}.html">next</a>'
        )
    clock = FakeClock()
    transport = ScriptedTransport(routes)
    factory = lambda cfg: CrawlEngine(
        transport,
        FakeRobotsParser(),
        resolver=public_resolver,
        clock=clock,
        sleep=clock.sleep,
    )
    config = CrawlConfig(start_url=START, max_depth=3, max_pages=10)
    estimate = await Estimator(engine_factory=factory, clock=clock).estimate(config)
    assert estimate.sample_pages == 3
    assert len(transport.requests) == 4  # robots + exactly three sampled pages
    assert estimate.discovered_pages == 7
    assert estimate.pages_low == 7
    assert estimate.pages_estimated == 7
    assert estimate.pages_high == 10
    assert 0 < estimate.bytes_low <= estimate.bytes_estimated <= estimate.bytes_high
    assert 0 < estimate.seconds_low <= estimate.seconds_estimated <= estimate.seconds_high
    assert estimate.sample_elapsed_seconds == pytest.approx(4.5)
    assert estimate.config == config
    assert any(note.startswith("sample_pages=3") for note in estimate.notes)
    assert transport.closed


@pytest.mark.asyncio
async def test_small_complete_site_returns_exact_page_count_range() -> None:
    routes = {
        ROBOTS: FakeResponse(status_code=404),
        START: html_response('<a href="a.html">a</a>'),
        "https://example.test/docs/a.html": html_response('<a href="/docs/">back</a>'),
    }
    clock = FakeClock()
    transport = ScriptedTransport(routes)
    factory = lambda cfg: CrawlEngine(
        transport,
        FakeRobotsParser(),
        resolver=public_resolver,
        clock=clock,
        sleep=clock.sleep,
    )
    estimate = await Estimator(engine_factory=factory, clock=clock).estimate(
        CrawlConfig(start_url=START, max_depth=2, max_pages=10)
    )
    assert estimate.sample_pages == 2
    assert estimate.pages_low == estimate.pages_estimated == estimate.pages_high == 2
    assert estimate.sample_stop_reason.value == "completed"


@pytest.mark.asyncio
async def test_no_sampled_pages_raises_estimate_error() -> None:
    clock = FakeClock()
    transport = ScriptedTransport(
        {
            ROBOTS: FakeResponse(status_code=500),
        }
    )
    factory = lambda cfg: CrawlEngine(
        transport,
        FakeRobotsParser(),
        resolver=public_resolver,
        clock=clock,
        sleep=clock.sleep,
    )
    with pytest.raises(EstimateError):
        await Estimator(engine_factory=factory, clock=clock).estimate(
            CrawlConfig(start_url=START, max_pages=10)
        )


@pytest.mark.asyncio
async def test_single_page_config_samples_exactly_one_page() -> None:
    routes = {ROBOTS: FakeResponse(status_code=404), START: html_response("<p>one page only</p>")}
    clock = FakeClock()
    transport = ScriptedTransport(routes)
    factory = lambda cfg: CrawlEngine(
        transport,
        FakeRobotsParser(),
        resolver=public_resolver,
        clock=clock,
        sleep=clock.sleep,
    )
    estimate = await Estimator(engine_factory=factory, clock=clock).estimate(
        CrawlConfig(start_url=START, max_pages=1)
    )
    assert estimate.sample_pages == 1
    assert estimate.pages_low == estimate.pages_high == 1
    assert len(transport.requests) == 2
