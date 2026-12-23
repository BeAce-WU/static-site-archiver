"""v0.9.0: host-directory mirror, CDN CSS/JS/fonts, depth reports, integrity and toolchain detection."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

from archiver.app.settings import APP_VERSION
from archiver.app.tasks import TaskManager, TaskSpec
from archiver.app.toolchain import toolchain_status
from archiver.app.webapp import WebAPI
from archiver.crawler.config import CrawlConfig
from archiver.crawler.links import extract_links
from archiver.crawler.models import RawPage
from archiver.mirror import MirrorArchiver, MirrorIntegrityError, _relative_ref, mirror_path_for_url
from tests.local_server import LocalTestServer, Route, route
from tests.support import loopback_resolver


def _raw(url: str, body: str, depth: int = 0) -> RawPage:
    return RawPage(requested_url=url, final_url=url, depth=depth, status_code=200, content_type="text/html", charset="utf-8", body=body.encode("utf-8"))


def test_mirror_paths_follow_source_host_and_preserve_original_extensions() -> None:
    assert mirror_path_for_url("https://www.runoob.com/python3/python3-tutorial.html", page=True) == "www.runoob.com/python3/python3-tutorial.html"
    assert mirror_path_for_url("https://www.runoob.com/htm/page.htm", page=True) == "www.runoob.com/htm/page.htm"
    assert mirror_path_for_url("https://www.runoob.com/php/page.php", page=True) == "www.runoob.com/php/page.php"
    assert mirror_path_for_url("https://www.runoob.com/", page=True) == "www.runoob.com/index.html"
    font = mirror_path_for_url("https://cdn.staticfile.org/font-awesome/4.7.0/fonts/fontawesome-webfont.woff2?v=4.7.0")
    assert font.startswith("cdn.staticfile.org/font-awesome/4.7.0/fonts/fontawesome-webfont__q_") and font.endswith(".woff2")
    assert mirror_path_for_url("https://static.runoob.com/images/logo.png") == "static.runoob.com/images/logo.png"


def test_extract_links_ignores_malformed_base_or_anchor_without_losing_valid_links() -> None:
    links = extract_links('<base href="https://example.test/《坏主机：示例》/"><a href="ok.html">ok</a><a href="http://[bad">bad</a><a href="next.php">next</a>', "https://example.test/docs/index.html")
    assert "https://example.test/ok.html" in links or "https://example.test/《坏主机：示例》/ok.html" in links
    assert any(item.endswith("next.php") for item in links)
    assert all(isinstance(item, str) for item in links)


@pytest.mark.asyncio
async def test_mirror_collects_same_origin_css_js_images_fonts_and_rewrites_relative(tmp_path: Path) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/css/site.css": route("@import \"more.css\";\nbody { background: url('../img/bg.png'); }\n@font-face { font-family: X; src: url('../fonts/font.woff2') format('woff2'), url('../fonts/font.eot') format('embedded-opentype'), url('../fonts/font.svg#x') format('svg'); }\n", content_type="text/css"),
        "/css/more.css": route("h1 { background: url(../img/title.png); }", content_type="text/css"),
        "/js/app.js": route("var img = '/img/js-dyn.png'; var css = '/css/js-style.css';", content_type="application/javascript"),
        "/css/js-style.css": route(".x { background: url(../img/js-bg.png); }", content_type="text/css"),
        "/img/bg.png": route(b"\x89PNG\r\n\x1a\n" + b"b" * 30, content_type="image/png"),
        "/img/title.png": route(b"\x89PNG\r\n\x1a\n" + b"t" * 30, content_type="image/png"),
        "/img/logo.png": route(b"\x89PNG\r\n\x1a\n" + b"l" * 30, content_type="image/png"),
        "/img/logo2.png": route(b"\x89PNG\r\n\x1a\n" + b"2" * 30, content_type="image/png"),
        "/img/dynamic.png": route(b"\x89PNG\r\n\x1a\n" + b"d" * 30, content_type="image/png"),
        "/img/js-dyn.png": route(b"\x89PNG\r\n\x1a\n" + b"j" * 30, content_type="image/png"),
        "/img/js-bg.png": route(b"\x89PNG\r\n\x1a\n" + b"s" * 30, content_type="image/png"),
        "/img/icon.svg": route("<svg xmlns='http://www.w3.org/2000/svg'></svg>", content_type="image/svg+xml"),
        "/fonts/font.woff2": route(b"wOF2" + b"f" * 30, content_type="font/woff2"),
        "/fonts/font.eot": route(b"EOT" + b"f" * 30, content_type="application/vnd.ms-fontobject"),
        "/fonts/font.svg": route("<svg xmlns='http://www.w3.org/2000/svg'></svg>", content_type="image/svg+xml"),
        "/favicon.ico": route(b"ICO" + b"i" * 20, content_type="image/x-icon"),
        "/files/doc.pdf": route(b"%PDF-1.4 test\n", content_type="application/pdf"),
    }
    with LocalTestServer(routes) as server:
        base = server.url("").rstrip("/")
        page_url = base + "/docs/index.html"
        page2_url = base + "/docs/page2.htm"
        main_html = f"<html><head><meta charset='gb2312'><title>Mirror</title><link rel='stylesheet' href='{base}/css/site.css'><script src='{base}/js/app.js'></script><link rel='icon' href='{base}/favicon.ico'><style>body {{ background: url('{base}/img/bg.png'); }}</style></head><body><a href='page2.htm'>page2</a><a href='{base}/files/doc.pdf'>pdf</a><img src='{base}/img/logo.png' srcset='{base}/img/logo.png 1x, {base}/img/logo2.png 2x'><svg><image href='{base}/img/icon.svg'/></svg><script>var dyn = '{base}/img/dynamic.png';</script></body></html>"
        routes2 = dict(routes); routes2["/docs/index.html"] = route(main_html); routes2["/docs/page2.htm"] = route("<html><body><p>page2 original htm</p><a href='index.html'>home</a></body></html>")
        with LocalTestServer(routes2) as srv:
            page_url = srv.url("/docs/index.html"); page2_url = srv.url("/docs/page2.htm"); base = srv.url("").rstrip("/")
            # replace host-specific references with this server port
            html = main_html.replace(server.url("").rstrip("/"), base)
            config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, max_pages=5000, resource_concurrency=4)
            archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
            result = await archiver.build([_raw(page_url, html), _raw(page2_url, "<html><body><p>page2 original htm</p><a href='index.html'>home</a></body></html>")], output_dir=tmp_path / "out", output_name="same-origin-mirror", container="folder")
            assert result.integrity_ok and result.integrity_errors == []
            assert result.page_count == 2 and result.counts["html"] == 2
            assert result.counts["css"] >= 2 and result.counts["js"] >= 1 and result.counts["fonts"] >= 2 and result.counts["images"] >= 6
            assert (result.path / mirror_path_for_url(page_url, page=True)).is_file()
            html_out = (result.path / mirror_path_for_url(page_url, page=True)).read_text(encoding="utf-8")
            assert base + "/css/site.css" not in html_out and "../css/site.css" in html_out
            css_text = (result.path / mirror_path_for_url(base + "/css/site.css")).read_text(encoding="utf-8")
            assert "@import \"more.css\"" in css_text and "../fonts/font.woff2" in css_text and "http://" not in css_text
            js_text = (result.path / mirror_path_for_url(base + "/js/app.js")).read_text(encoding="utf-8")
            assert "img/js-dyn.png" in js_text and "../css/js-style.css" in js_text


@pytest.mark.asyncio
async def test_integrity_check_flags_broken_local_references_and_zero_byte_files(tmp_path: Path) -> None:
    config = CrawlConfig(start_url="https://example.test/", full_mode=True, mirror_mode=True)
    archiver = MirrorArchiver(config, preloaded_assets=[], download_allowed=False)
    payload = tmp_path / "payload"
    (payload / "www.example.test").mkdir(parents=True)
    (payload / "www.example.test" / "index.html").write_text('<img src="img/missing.png"><img src="https://cdn.example/x.png"><p>ok</p>', encoding="utf-8")
    (payload / "www.example.test" / "zero.css").write_bytes(b"")
    (payload / "www.example.test" / "Memcached").mkdir()
    (payload / "www.example.test" / "Memcached" / "Page.html").write_text("<p>case test</p>", encoding="utf-8")
    (payload / "www.example.test" / "commentslist").mkdir()
    (payload / "www.example.test" / "commentslist" / "index.html").write_text('<a href="../memcached/page.html">case-insensitive existing page</a>', encoding="utf-8")
    errors, missing, external = archiver._integrity_check(payload)
    await archiver._transport.aclose()
    assert any("missing.png" in item for item in missing)
    assert any("zero-byte generated file" in item and "zero.css" in item for item in errors)
    assert any("missing/empty local resource" in item for item in errors)
    assert any("https://cdn.example/x.png" in item for item in external)
    assert not any("memcached/page.html" in item for item in missing)
    assert not any("memcached/page.html" in item for item in errors)


@pytest.mark.asyncio
async def test_mirror_integrity_failure_raises_and_does_not_publish(tmp_path: Path, monkeypatch) -> None:
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/": route("<html><body><article><p>simple page content enough for mirror.</p></article></body></html>")}
    with LocalTestServer(routes) as server:
        url = server.url("/")
        config = CrawlConfig(start_url=url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, page_concurrency=1, max_pages=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        original = archiver._rewrite_html

        def broken(text, page_url, page_path):
            rendered, base = original(text, page_url, page_path)
            return rendered.replace("</body>", '<img src="img/does-not-exist.png"></body>'), base

        monkeypatch.setattr(archiver, "_rewrite_html", broken)
        with pytest.raises(MirrorIntegrityError) as excinfo:
            await archiver.build([_raw(url, "<html><body><p>simple page content enough for mirror.</p></body></html>")], output_dir=tmp_path / "out", output_name="bad-integrity", container="folder")
        assert excinfo.value.report["integrity_ok"] is False
        assert any("does-not-exist.png" in item for item in excinfo.value.report["integrity_errors"])
        assert not (tmp_path / "out" / "bad-integrity").exists()
        assert not (tmp_path / "out" / ".staging").exists()


@pytest.mark.asyncio
async def test_resource_reference_to_page_root_cannot_overwrite_rewritten_page(tmp_path: Path) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/": route("<html><head><style>body{background:url('/')}</style></head><body><p>self-page-marker</p></body></html>"),
    }
    with LocalTestServer(routes) as server:
        url = server.url("/")
        config = CrawlConfig(start_url=url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, page_concurrency=1, max_pages=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        result = await archiver.build([_raw(url, "<html><head><style>body{background:url('/')}</style></head><body><p>self-page-marker</p></body></html>")], output_dir=tmp_path / "out", output_name="self-page", container="folder")
        page_file = result.path / mirror_path_for_url(url, page=True)
        page_text = page_file.read_text(encoding="utf-8")
        assert "self-page-marker" in page_text
        # The page must survive the resource write pass in rewritten form.
        assert "background:url('/')" not in page_text
        assert not any("root" == item for item in result.report.get("missing_resources", []))


@pytest.mark.asyncio
async def test_frame_embedded_html_is_rewritten_nested_resources_fetched_and_zero_byte_response_not_localized(tmp_path: Path) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/frames/index.html": route("<html><frameset><frame src='child.htm'></frameset><script src='empty.js'></script></html>"),
        "/frames/child.htm": route("<html><body><img src='pic.png'><p>child frame</p></body></html>"),
        "/frames/pic.png": route(b"\x89PNG\r\n\x1a\n" + b"p" * 30, content_type="image/png"),
        "/frames/empty.js": route(b"", content_type="application/javascript"),
    }
    with LocalTestServer(routes) as server:
        url = server.url("/frames/index.html")
        config = CrawlConfig(start_url=url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, page_concurrency=1, max_pages=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        result = await archiver.build([_raw(url, "<html><frameset><frame src='child.htm'></frameset><script src='empty.js'></script></html>")], output_dir=tmp_path / "out", output_name="frame-mirror", container="folder")
        assert result.report["structural_ok"] is True and result.integrity_errors == []
        child_path = result.path / mirror_path_for_url(server.url("/frames/child.htm"))
        child_text = child_path.read_text(encoding="utf-8")
        assert "pic.png" in child_text and "http://127.0.0.1" not in child_text
        assert (result.path / mirror_path_for_url(server.url("/frames/pic.png"))).is_file()
        html = (result.path / mirror_path_for_url(url, page=True)).read_text(encoding="utf-8")
        assert server.url("/frames/empty.js") in html
        assert not (result.path / mirror_path_for_url(server.url("/frames/empty.js"))).exists()
        assert any("empty.js" in item and "0 bytes" in item for item in result.missing_resources)


def test_depth_zero_one_two_page_counts_and_link_discovery_report(tmp_path: Path) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/index.html": route("<html><body><a href='a.htm'>a</a><a href='b.php'>b</a><a href='c.html'>c</a></body></html>"),
        "/a.htm": route("<html><body><p>a htm</p><a href='a1.html'>a1</a></body></html>"),
        "/b.php": route("<html><body><p>b php</p><a href='b1.php'>b1</a></body></html>"),
        "/c.html": route("<html><body><p>c html</p><a href='c1.html'>c1</a></body></html>"),
        "/a1.html": route("<html><body><p>a1</p><a href='a2.html'>a2</a></body></html>"),
        "/b1.php": route("<html><body><p>b1 php</p></body></html>"),
        "/c1.html": route("<html><body><p>c1</p></body></html>"),
        "/a2.html": route("<html><body><p>a2</p></body></html>"),
    }
    with LocalTestServer(routes) as server:
        counts = []
        for depth in (0, 1, 2):
            manager = TaskManager(tmp_path / f"home{depth}", allow_loopback_for_tests=True, resolver=loopback_resolver)
            manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05))
            record = manager.enqueue(TaskSpec(
                start_url=server.url("/index.html"), output_dir=str(tmp_path / f"out{depth}"), name=f"depth-{depth}",
                full_mode=True, archive_mode="clean", content_format="txt", preserve_style=False,
                max_depth=depth, max_pages=20, request_interval_seconds=0.05,
            ), immediate=True)
            assert manager.wait_idle(timeout=30)
            done = manager.get_task(record.id)
            assert done.status == "completed", done.error
            counts.append(done.pages)
            reports = list(done.link_reports)
            assert reports, "link discovery report must be persisted per page"
            if depth == 0:
                assert sum(item["depth_limited"] for item in reports) >= 3
                assert sum(item["accepted"] for item in reports) == 0
            if depth == 1:
                assert sum(item["accepted"] for item in reports) >= 3
                assert any("a.htm" in (item.get("url") or "") for item in reports)
                assert any("b.php" in (item.get("url") or "") for item in reports)
            if depth == 2:
                assert sum(item["found"] for item in reports) >= 7
            manager.close()
        assert counts == [1, 4, 7], counts
        # .htm/.php pages were actually crawled, not only .html.
        assert any(report.get("url", "").endswith(".php") for report in reports)


def test_toolchain_detection_reports_bundled_versions_and_optional_external_hints(tmp_path: Path) -> None:
    status = toolchain_status()
    assert status["bundled_ready"] is True and status["python_version"].startswith("3.")
    for name in ("httpx", "protego", "trafilatura", "lxml"):
        assert status["bundled_packages"].get(name), name
    external = {item["name"]: item for item in status["external_engines"]}
    assert set(external) == {"wget", "httrack", "edge", "chrome"}
    for item in external.values():
        assert item["bundled"] is False and item["license"] and item["install_hint"] and isinstance(item["available"], bool)
        if not item["available"]:
            assert item["install_hint"].strip()
    manager = TaskManager(tmp_path / "home")
    api = WebAPI(manager)
    detected = api.detect_engines()
    assert detected["ok"] is True and len(detected.get("external", [])) == 4
    state = api.get_state()
    assert state["toolchain"]["bundled_ready"] is True
    assert APP_VERSION == "0.9.1"
    manager.close()


def test_task_manager_mirror_cache_and_offline_repackage_roundtrip(tmp_path: Path) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/index.html": route("<html><body><p>mirror task integration</p><img src='img/pic.png'></body></html>"),
        "/docs/img/pic.png": route(b"\x89PNG\r\n\x1a\n" + b"p" * 20, content_type="image/png"),
    }
    with LocalTestServer(routes) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05))
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/index.html"), output_dir=str(tmp_path / "out"), name="mirror-task",
            full_mode=True, archive_mode="mirror", content_format="html", preserve_style=True, container="folder",
            max_depth=0, max_pages=1, request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=30)
        done = manager.get_task(record.id)
        assert done.status == "completed", (done.error, done.logs[-5:])
        assert done.archive_mode == "mirror" and done.integrity_ok is True
        assert done.integrity_report["pages"] == 1 and done.integrity_report["counts"]["images"] == 1
        assert (Path(done.result_path) / mirror_path_for_url(server.url("/docs/img/pic.png"))).is_file()
        assert list(done.link_reports)
        assert len(done.asset_downloaded) == 1 and any("pic.png" in item for item in done.asset_downloaded)
        server.__exit__(None, None, None)
        before = len(server.records)
        assert manager.repackage_task(record.id)
        assert manager.wait_idle(timeout=30)
        again = manager.get_task(record.id)
        assert again.status == "completed", (again.error, again.logs[-5:])
        assert again.integrity_ok is True and again.integrity_report["counts"]["images"] == 1
        assert len(server.records) == before
        assert any("镜像归档完成" in line for line in again.logs[-10:])
        manager.close()


def test_task_manager_mirror_missing_resource_is_not_reported_as_success(tmp_path: Path) -> None:
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/index.html": route("<html><body><p>missing resource test</p><img src='missing.png'></body></html>"),
    }
    with LocalTestServer(routes) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05))
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/index.html"), output_dir=str(tmp_path / "out"), name="mirror-incomplete",
            full_mode=True, archive_mode="mirror", content_format="html", preserve_style=True, container="folder",
            max_depth=0, max_pages=1, request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=30)
        done = manager.get_task(record.id)
        assert done.status == "completed" and done.error_code == ""
        assert done.integrity_ok is False and done.integrity_report["missing_resources"]
        assert done.result_path and Path(done.result_path).is_dir()
        assert any("missing.png" in item for item in done.integrity_report["missing_resources"])
        manager.close()


def _change_after_first(server, route_obj, path: str, *, status: int, body: bytes, content_type: str) -> None:
    def watcher():
        deadline = time.time() + 10
        while time.time() < deadline and not any(record.path == path for record in server.records):
            time.sleep(0.005)
        # Let the first response headers be sent (route delay 0.05s) before
        # switching the shared route for the retry request.
        time.sleep(0.08)
        route_obj.status_code = status
        route_obj.body = body
        route_obj.headers["Content-Type"] = content_type

    threading.Thread(target=watcher, daemon=True).start()


@pytest.mark.asyncio
async def test_wikimedia_like_403_retries_once_with_browser_ua_and_referer_then_succeeds(tmp_path: Path, monkeypatch) -> None:
    js = route(b"forbidden", status=403, content_type="application/javascript", delay_seconds=0.05)
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/lib/wiki.js": js}
    with LocalTestServer(routes) as server:
        page_url = server.url("/index.html")
        _change_after_first(server, js, "/lib/wiki.js", status=200, body=b"window.wikiRetry=true;", content_type="application/javascript")
        config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, max_pages=1, resource_concurrency=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        monkeypatch.setattr(archiver, "_allows_browser_retry", lambda url: True)
        result = await archiver.build([_raw(page_url, "<html><body><p>wiki retry</p><script src='/lib/wiki.js'></script></body></html>")], output_dir=tmp_path / "out", output_name="wiki-retry", container="folder")
        assert result.report["resource_status_counts"]["success"] == 1
        assert result.report["resource_status_counts"]["unavailable"] == 0
        resource_records = [record for record in server.records if record.path == "/lib/wiki.js"]
        assert len(resource_records) == 2
        second_headers = {k.lower(): v for k, v in resource_records[1].headers.items()}
        assert "Mozilla/5.0" in second_headers.get("user-agent", "")
        assert second_headers.get("referer") == page_url
        assert (result.path / mirror_path_for_url(server.url("/lib/wiki.js"))).is_file()


@pytest.mark.asyncio
async def test_403_after_single_compliant_retry_is_unavailable_not_missing(tmp_path: Path, monkeypatch) -> None:
    forbidden = route(b"forbidden", status=403, content_type="application/javascript", delay_seconds=0.05)
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/lib/strong.js": forbidden}
    with LocalTestServer(routes) as server:
        page_url = server.url("/index.html")
        config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, max_pages=1, resource_concurrency=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        monkeypatch.setattr(archiver, "_allows_browser_retry", lambda url: True)
        result = await archiver.build([_raw(page_url, "<html><body><p>strong 403</p><script src='/lib/strong.js'></script></body></html>")], output_dir=tmp_path / "out", output_name="strong-403", container="folder")
        resource_records = [record for record in server.records if record.path == "/lib/strong.js"]
        assert len(resource_records) == 2, "403 must get exactly one compliant retry, never a loop"
        counts = result.report["resource_status_counts"]
        assert counts["unavailable"] == 1 and counts["success"] == 0 and result.report["missing_resources"] == []
        assert any("不可本地收录" in item for item in result.report["unavailable_resources"])
        assert server.url("/lib/strong.js") in (result.path / mirror_path_for_url(page_url, page=True)).read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_transient_502_retries_with_backoff_then_succeeds(tmp_path: Path) -> None:
    js = route(b"bad gateway", status=502, content_type="application/javascript", delay_seconds=0.05)
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/lib/retry.js": js}
    with LocalTestServer(routes) as server:
        _change_after_first(server, js, "/lib/retry.js", status=200, body=b"window.transient=true;", content_type="application/javascript")
        page_url = server.url("/index.html")
        config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, max_pages=1, resource_concurrency=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        result = await archiver.build([_raw(page_url, "<html><body><p>retry 502</p><script src='/lib/retry.js'></script></body></html>")], output_dir=tmp_path / "out", output_name="retry-502", container="folder")
        retry_records = [record for record in server.records if record.path == "/lib/retry.js"]
        assert len(retry_records) == 2
        assert result.report["resource_status_counts"]["success"] == 1
        assert result.report["resource_status_counts"]["retryable_failed"] == 0
        assert (result.path / mirror_path_for_url(server.url("/lib/retry.js"))).is_file()


@pytest.mark.asyncio
async def test_placeholders_and_trackers_are_skipped_not_missing_and_removed_from_html(tmp_path: Path) -> None:
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain")}
    with LocalTestServer(routes) as server:
        page_url = server.url("/index.html")
        html = "<html><head><link rel='stylesheet' href='https://www.example.test/flask/%7B%7B%20url_for(%27static%27,%20filename=%27css/style.css%27)%20%7D%7D'><script src='https://hm.baidu.com/hm.js?3eec0b7da6548cf07db3bc477ea905ee'></script><script src='https://s11.cnzz.com/stat.php?id=5578006'></script><script>var _hmt = _hmt || []; (function(){ var hm=document.createElement('script'); hm.src='https://hm.baidu.com/hm.js?abc'; })();</script></head><body><p>skip categories</p><table><tr><td>kept table</td></tr></table><pre><code>kept code</code></pre></body></html>"
        config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, max_pages=1, resource_concurrency=1)
        archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
        result = await archiver.build([_raw(page_url, html)], output_dir=tmp_path / "out", output_name="skip-categories", container="folder")
        counts = result.report["resource_status_counts"]
        assert counts["placeholder_skipped"] == 1 and counts["tracker_skipped"] >= 2
        assert counts["unavailable"] == 0 and result.report["missing_resources"] == []
        assert result.report["integrity_ok"] is True and result.integrity_errors == []
        page_text = (result.path / mirror_path_for_url(page_url, page=True)).read_text(encoding="utf-8")
        assert "url_for" not in page_text and "hm.baidu.com" not in page_text and "cnzz.com" not in page_text
        assert "kept table" in page_text and "kept code" in page_text and "<table" in page_text and "<pre" in page_text
