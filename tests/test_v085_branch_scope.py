"""v0.9.0: branch-prefix inference, safe depth defaults, range counters and same-origin resources."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from archiver.app.settings import Settings
from archiver.app.tasks import TaskManager, TaskSpec
from archiver.crawler.config import CrawlConfig
from archiver.crawler.models import RawPage
from archiver.crawler.url_policy import CrawlScope, infer_branch_prefix
from archiver.mirror import MirrorArchiver, mirror_path_for_url
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


def test_infer_branch_prefix_examples_and_sibling_boundary() -> None:
    assert infer_branch_prefix("https://www.runoob.com/rust/") == "/rust"
    assert infer_branch_prefix("https://www.runoob.com/rust") == "/rust"
    assert infer_branch_prefix("https://www.runoob.com/rust/index.html") == "/rust"
    assert CrawlScope.from_start("https://www.runoob.com/rust/", None).prefix == "/rust"
    assert CrawlScope.from_start("https://www.runoob.com/rust", None).prefix == "/rust"
    assert CrawlScope.from_start("https://www.runoob.com/rust/index.html", None).prefix == "/rust"
    scope = CrawlScope.from_start("https://www.runoob.com/rust/", None)
    from archiver.crawler.url_policy import normalize_http_url
    assert scope.contains(normalize_http_url("https://www.runoob.com/rust/a/b.html"))
    assert not scope.contains(normalize_http_url("https://www.runoob.com/rust-extra/a.html"))
    assert not scope.contains(normalize_http_url("https://other.example/rust/a.html"))


def test_mode_default_depths_and_explicit_expert_whole_site_relax(tmp_path: Path) -> None:
    assert Settings().max_depth == 32
    assert TaskSpec(start_url="https://www.runoob.com/rust/", output_dir=str(tmp_path)).max_depth == 32
    assert TaskSpec(start_url="https://www.runoob.com/rust/", output_dir=str(tmp_path), full_mode=True).max_depth == 256
    expert = TaskSpec(start_url="https://www.runoob.com/rust/", output_dir=str(tmp_path), full_mode=True, expert_mode=True)
    assert expert.max_depth == 512
    manager = TaskManager(tmp_path / "home")
    manager.update_settings(replace(manager.settings, full_mode_enabled=True, expert_mode_enabled=True, request_interval_seconds=0.05, max_depth=512))
    base = replace(expert, output_dir=str(tmp_path / "out"), request_interval_seconds=0.05, max_pages=20)
    checked = manager._validate_spec(base)
    assert checked.path_prefix == "/rust"
    relaxed = manager._validate_spec(replace(base, relax_to_whole_site=True))
    assert relaxed.path_prefix == "/"
    manager.close()


def test_engine_split_counters_samples_and_default_depth_expands_branch(tmp_path: Path) -> None:
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain")}
    for i in range(5):
        nxt = f'<a href="level{i+1}.html">next</a>' if i < 4 else ""
        routes[f"/rust/level{i}.html"] = route(f"<html><body><p>deep {i}</p>{nxt}</body></html>")
    routes["/rust/index.html"] = route("<html><body><p>root</p><a href='level0.html'>deep</a><a href='/rust-extra/x.html'>sibling</a><a href='https://external.test/x.html'>outside</a><a href='shared.css'>css</a></body></html>")
    routes["/rust-extra/x.html"] = route("<html><body>sibling not fetched</body></html>")
    with LocalTestServer(routes) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05))
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/rust/index.html"), output_dir=str(tmp_path / "out"), name="branch-scope",
            full_mode=True, archive_mode="clean", content_format="txt", preserve_style=False,
            max_depth=32, max_pages=20, request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=30)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        assert done.pages == 6, done.pages  # entry plus level0..level4, not sibling/external
        assert done.path_prefix == "/rust"
        reports = done.link_reports
        assert sum(int(r.get("out_of_domain", 0)) for r in reports) >= 1
        assert sum(int(r.get("out_of_prefix", 0)) for r in reports) >= 1
        assert any("external.test" in u for u in done.link_samples.get("out_of_domain", []))
        assert any("rust-extra" in u for u in done.link_samples.get("out_of_prefix", []))
        assert any("effective_path_prefix=/rust" in line for line in done.logs)
        manager.close()


def _raw(url: str, body: str) -> RawPage:
    return RawPage(requested_url=url, final_url=url, depth=0, status_code=200, content_type="text/html", charset="utf-8", body=body.encode("utf-8"))


@pytest.mark.asyncio
async def test_mirror_never_requests_external_and_keeps_external_links_without_failing(tmp_path: Path) -> None:
    ext_routes = {"/cdn.css": route("body{color:red}", content_type="text/css"), "/pic.png": route(b"PNG" + b"x" * 20, content_type="image/png"), "/page.html": route("<p>external page</p>")}
    with LocalTestServer(ext_routes) as ext:
        main_routes = {
            "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
            "/wp-content/shared.css": route(".shared{color:#123}", content_type="text/css"),
            "/wp-content/shared.png": route(b"PNG" + b"y" * 20, content_type="image/png"),
            "/about/index.html": route("<p>outside branch</p>"),
        }
        with LocalTestServer(main_routes) as main:
            page_url = main.url("/rust/index.html")
            ext_css = ext.url("/cdn.css"); ext_pic = ext.url("/pic.png"); ext_page = ext.url("/page.html")
            shared_css = main.url("/wp-content/shared.css"); shared_pic = main.url("/wp-content/shared.png")
            html = f"<html><body><p>branch</p><a href='{ext_page}'>external page</a><a href='/about/index.html'>other branch</a><a href='{ext_css}'>ext css anchor</a><link rel='stylesheet' href='{shared_css}'><link rel='stylesheet' href='{ext_css}'><img src='{shared_pic}'><img src='{ext_pic}'></body></html>"
            config = CrawlConfig(start_url=page_url, full_mode=True, mirror_mode=True, request_interval_seconds=0.05, resource_concurrency=2, max_pages=1)
            archiver = MirrorArchiver(config, allow_loopback_for_tests=True, resolver=loopback_resolver, preloaded_assets=[], download_allowed=True)
            result = await archiver.build([_raw(page_url, html)], output_dir=tmp_path / "out", output_name="scope-mirror", container="folder")
            assert not ext.records, "external host must receive zero requests"
            assert not any(record.path == "/about/index.html" for record in main.records)
            out_html = (result.path / mirror_path_for_url(page_url, page=True)).read_text(encoding="utf-8")
            assert ext_page in out_html and ext_css in out_html and ext_pic in out_html and "/about/index.html" in out_html
            assert (result.path / mirror_path_for_url(shared_css)).is_file()
            assert (result.path / mirror_path_for_url(shared_pic)).is_file()
            assert result.report["missing_resources"] == [] and result.report["missing_local"] == []
            assert result.integrity_errors == [] and result.integrity_ok is True
            assert result.report["resource_status_counts"]["external_uncollected"] >= 2
