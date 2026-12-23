"""v0.8.6: DNS cache/retry/cooldown and resource-only resume without page re-crawl."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import zipfile

import pytest
import archiver.mirror as mirror_module
from archiver.app.tasks import TaskManager, TaskSpec
from archiver.crawler.config import CrawlConfig
from archiver.crawler.models import RawPage
from archiver.mirror import MirrorArchiver
from tests.local_server import LocalTestServer, Route, route
from tests.support import loopback_resolver


@pytest.mark.asyncio
async def test_dns_resolution_is_cached_and_single_flight_retry_works(tmp_path: Path, monkeypatch) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/rust/site.css": route("body{color:#123}", content_type="text/css"),
        "/rust/pic.png": route(b"PNG" + b"p" * 30, content_type="image/png"),
    }
    with LocalTestServer(routes) as server:
        page_url = server.url("/rust/index.html")
        calls = []
        async def flaky(host, port):
            calls.append(host)
            if len(calls) == 1:
                raise OSError("temporary local DNS failure")
            return ("127.0.0.1",)
        monkeypatch.setattr(mirror_module, "backoff_delay", lambda attempt, retry_after=None: 0.01)
        config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, max_pages=1, resource_concurrency=2)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=flaky, preloaded_assets=[], download_allowed=True)
        html = "<html><body><link rel='stylesheet' href='/rust/site.css'><img src='/rust/pic.png'></body></html>"
        result = await archiver.build([RawPage(requested_url=page_url, final_url=page_url, depth=0, status_code=200, content_type="text/html", charset="utf-8", body=html.encode())], output_dir=tmp_path / "out", output_name="dns-retry", container="folder")
        assert result.report["resource_status_counts"]["success"] == 2
        assert result.missing_resources == [] and result.integrity_ok is True
        assert len(calls) == 2, "one failed resolution + one retry; cached host must not be resolved again for pic"


@pytest.mark.asyncio
async def test_resource_only_resume_reuses_pages_and_lands_css_image_font(tmp_path: Path, monkeypatch) -> None:
    pages = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain")}
    page_route = route("<html><head><link rel='stylesheet' href='style.css'></head><body><article><h1>Resume</h1><img src='pic.png'></article></body></html>")
    pages["/rust/index.html"] = page_route
    css = Route(body=b"not yet", status_code=502, headers={"Content-Type": "text/css"})
    pic = Route(body=b"not yet", status_code=502, headers={"Content-Type": "image/png"})
    font = Route(body=b"not yet", status_code=502, headers={"Content-Type": "font/woff2"})
    pages["/rust/style.css"] = css; pages["/rust/pic.png"] = pic; pages["/rust/font.woff2"] = font
    with LocalTestServer(pages) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05, max_depth=32, max_pages=5000))
        monkeypatch.setattr(mirror_module, "backoff_delay", lambda attempt, retry_after=None: 0.01)
        record = manager.enqueue(TaskSpec(start_url=server.url("/rust/index.html"), output_dir=str(tmp_path / "out"), name="resource-resume", full_mode=True, archive_mode="mirror", content_format="html", preserve_style=True, container="zip", max_depth=32, max_pages=5000, request_interval_seconds=0.05), immediate=True)
        assert manager.wait_idle(timeout=30)
        first = manager.get_task(record.id)
        assert first.status == "completed", first.error  # transient resource missing must not fail whole task
        assert first.integrity_ok is False and len(first.integrity_report["retryable_failed"]) >= 1
        page_requests_before = sum(1 for r in server.records if r.path == "/rust/index.html")
        # Recover the three resources; keep the page route unchanged.
        css.status_code = 200; css.body = b"@font-face{font-family:X;src:url(font.woff2)}body{color:#123}"; css.headers["Content-Type"] = "text/css"
        pic.status_code = 200; pic.body = b"PNG" + b"p" * 30; pic.headers["Content-Type"] = "image/png"
        font.status_code = 200; font.body = b"wOF2" + b"f" * 30; font.headers["Content-Type"] = "font/woff2"
        assert manager.replenish_resources(record.id)
        assert manager.wait_idle(timeout=30)
        again = manager.get_task(record.id)
        assert again.status == "completed", again.error
        assert again.integrity_ok is True and again.integrity_report["missing_local"] == []
        assert again.integrity_report["resource_status_counts"]["retryable_failed"] == 0
        cache = tmp_path / "home" / "data" / "task-cache" / record.id
        manifest = __import__("json").loads((cache / "manifest.json").read_text(encoding="utf-8"))
        kinds = {entry.get("kind") for entry in manifest["entries"].values() if entry.get("status") == "done"}
        assert {"page", "styles", "images", "fonts"}.issubset(kinds)
        page_requests_after = sum(1 for r in server.records if r.path == "/rust/index.html")
        assert page_requests_after == page_requests_before, "resource-only retry must not re-fetch cached page"
        with zipfile.ZipFile(again.result_path) as archive:
            names = archive.namelist()
            assert any(n.endswith("/rust/style.css") for n in names) and any(n.endswith("/rust/pic.png") for n in names) and any(n.endswith("/rust/font.woff2") for n in names)
            assert archive.testzip() is None
        manager.close()
