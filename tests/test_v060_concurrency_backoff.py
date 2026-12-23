"""v0.9.0 test build: conservative concurrency, backoff, ZIP compression, default directory."""

from __future__ import annotations

import asyncio
import time
import zipfile
from pathlib import Path

from archiver.app import tasks as tasks_module
from archiver.app.settings import Settings
from archiver.cleaning import PageCleaner
from archiver.crawler.config import CrawlConfig
from archiver.crawler.engine import CrawlEngine
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.protego_robots import ProtegoRobotsParser
from archiver.crawler.url_policy import normalize_http_url
from archiver.exporting.zip_writer import write_verified_zip
from archiver.styling import AssetCollector
from tests.local_server import LocalTestServer, route
from tests.support import (
    FakeClock,
    FakeResponse,
    FakeRobotsParser,
    ScriptedTransport,
    html_response,
    make_config,
    public_resolver,
    robots_not_found,
    loopback_resolver,
)

START = "https://example.test/docs/"
ROBOTS = "https://example.test/robots.txt"


def _engine_run(transport, config, clock=None):
    async def run():
        clock_ = clock or FakeClock()
        engine = CrawlEngine(
            transport,
            FakeRobotsParser(),
            resolver=public_resolver,
            clock=clock_,
            sleep=clock_.sleep,
        )
        result = await engine.run(config)
        return result, clock_, transport

    return asyncio.run(run())


def test_429_honours_retry_after_and_recovers() -> None:
    transport = ScriptedTransport(
        {
            ROBOTS: robots_not_found(),
            START: [
                FakeResponse(status_code=429, headers={"retry-after": "7"}),
                html_response("<p>recovered</p>"),
            ],
        }
    )
    result, clock, transport = _engine_run(transport, make_config())
    assert result.pages and result.pages[0].requested_url == START
    assert result.stats.retries == 1
    # pacer waits before the page request and again after the honoured Retry-After
    assert clock.sleep_calls == [1.5, 7.0, 1.5]
    assert len(transport.requests) == 3  # robots + 429 + successful retry


def test_503_uses_exponential_backoff() -> None:
    transport = ScriptedTransport(
        {
            ROBOTS: robots_not_found(),
            START: [
                FakeResponse(status_code=503),
                FakeResponse(status_code=503),
                html_response("<p>eventually ok</p>"),
            ],
        }
    )
    result, clock, transport = _engine_run(transport, make_config())
    assert result.pages and result.pages[0].requested_url == START
    assert result.stats.retries == 2
    assert clock.sleep_calls == [1.5, 2.0, 1.5, 4.0, 1.5]


def test_page_concurrency_default_one_but_two_overlap_and_stay_rate_limited() -> None:
    html = "<a href='a.html'>a</a><a href='b.html'>b</a><a href='c.html'>c</a>"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(html),
        "/docs/a.html": route("<p>a</p>", delay_seconds=1.0),
        "/docs/b.html": route("<p>b</p>", delay_seconds=1.0),
        "/docs/c.html": route("<p>c</p>", delay_seconds=1.0),
    }
    with LocalTestServer(routes) as server:
        config = CrawlConfig(
            start_url=server.url("/docs/"),
            max_depth=1,
            max_pages=4,
            request_interval_seconds=1.5,
            page_concurrency=2,
        )
        assert config.page_concurrency == 2

        async def run():
            transport = HttpxTransport.from_config(config)
            engine = CrawlEngine(
                transport,
                ProtegoRobotsParser(),
                resolver=loopback_resolver,
                allow_loopback_for_tests=True,
            )
            started = time.monotonic()
            result = await engine.run(config)
            return result, time.monotonic() - started

        result, elapsed = asyncio.run(run())
        assert len(result.pages) == 4
        assert elapsed < 4.8, elapsed  # sequential 1.5s pacer would take ~6s+
        arrivals = sorted(r.arrival for r in server.records if r.path != "/robots.txt")
        # Host rate limiter spaces starts by 1.5 / 2 = 0.75s; 1s response latency overlaps them.
        overlaps = 0
        for i, start in enumerate(arrivals):
            overlaps = max(overlaps, sum(1 for other in arrivals if start <= other < start + 1.0))
        assert overlaps >= 2, arrivals


def test_resource_concurrency_four_no_per_asset_wait_and_deduplicates() -> None:
    images = {f"pic{i}.png": route(b"\x89PNG\r\n\x1a\n" + bytes([65 + i]) * 40, content_type="image/png", delay_seconds=0.3) for i in range(4)}
    html = "<html><body><h1>Asset page</h1>" + "".join(f"<img src='pic{i}.png'>" for i in range(4)) + "<img src='pic0.png'></body></html>"
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/docs/": route(html)}
    routes.update({f"/docs/{name}": value for name, value in images.items()})
    with LocalTestServer(routes) as server:
        url = server.url("/docs/")
        config = CrawlConfig(
            start_url=url,
            max_depth=0,
            max_pages=1,
            request_interval_seconds=1.5,
            resource_concurrency=4,
        )
        assert config.resource_concurrency == 4
        from archiver.crawler.models import RawPage

        page = RawPage(
            requested_url=url,
            final_url=url,
            depth=0,
            status_code=200,
            content_type="text/html",
            charset="utf-8",
            body=html.encode("utf-8"),
        )

        async def run():
            collector = AssetCollector(config, allow_loopback_for_tests=True, resolver=loopback_resolver)
            started = time.monotonic()
            bundle = await collector.collect([page])
            return bundle, time.monotonic() - started

        bundle, elapsed = asyncio.run(run())
        png_files = [name for name in bundle.files if name.endswith(".png")]
        assert len(png_files) == 4, bundle.files.keys()
        assert elapsed < 4.0, elapsed  # old per-resource 1.5s pacing was ~6s+ for 4 assets
        image_arrivals = sorted(r.arrival for r in server.records if r.path.endswith(".png"))
        assert len(image_arrivals) == 4
        assert image_arrivals[-1] - image_arrivals[0] < 1.4  # not one full 1.5s wait per asset
        assert len([r for r in server.records if r.path == "/docs/pic0.png"]) == 1  # duplicate image URL deduped


def test_zip_stores_already_compressed_resources_and_deflates_text(tmp_path: Path) -> None:
    root = tmp_path / "payload"
    root.mkdir()
    files = {
        "index.html": b"<html><body>" + b"hello archive " * 200 + b"</body></html>",
        "assets/a.png": b"\x89PNG\r\n\x1a\n" + b"p" * 500,
        "assets/b.jpg": b"\xff\xd8\xff\xe0" + b"j" * 500,
        "assets/c.webp": b"RIFFxxxxWEBP" + b"w" * 500,
        "assets/d.woff2": b"wOF2" + b"f" * 500,
        "assets/e.zip": b"PK\x03\x04" + b"z" * 500,
        "pages/text.txt": b"plain text " * 200,
    }
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    destination = tmp_path / "archive.zip"
    write_verified_zip(root, sorted(files), destination)
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        for name in ("assets/a.png", "assets/b.jpg", "assets/c.webp", "assets/d.woff2", "assets/e.zip"):
            assert archive.getinfo(name).compress_type == zipfile.ZIP_STORED, name
        for name in ("index.html", "pages/text.txt"):
            assert archive.getinfo(name).compress_type == zipfile.ZIP_DEFLATED, name


def test_default_output_directory_uses_system_downloads_then_home(monkeypatch, tmp_path: Path) -> None:
    paths = tasks_module.AppPaths(tmp_path / "app-home")
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    monkeypatch.setattr(tasks_module, "default_downloads_dir", lambda: downloads)
    assert tasks_module.resolve_default_output_dir(Settings(), paths) == str(downloads.resolve())
    monkeypatch.setattr(tasks_module, "default_downloads_dir", lambda: tmp_path / "missing-downloads")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(tasks_module.Path, "home", classmethod(lambda cls: home))
    assert tasks_module.resolve_default_output_dir(Settings(), paths) == str(home.resolve())
    # Explicitly saved user choice still wins.
    chosen = tmp_path / "chosen"
    chosen.mkdir()
    assert tasks_module.resolve_default_output_dir(Settings(default_output_dir=str(chosen)), paths) == str(chosen.resolve())
