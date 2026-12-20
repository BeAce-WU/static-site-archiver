"""v0.5.0 optional same-origin CSS/image/font preservation."""

from __future__ import annotations

import asyncio
import zipfile
from pathlib import Path

import pytest

from archiver.cleaning import PageCleaner
from archiver.crawler.config import CrawlConfig
from archiver.crawler.models import RawPage
from archiver.exporting import ArchiveExporter, ExportFormat, build_archive_plan
from archiver.styling import AssetCollector
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
_FONT = b"wOF2" + b"\x01" * 32


def _site() -> dict:
    html = (
        "<!doctype html><html><head><title>Styled fixture</title>"
        "<link rel='stylesheet' href='style.css'>"
        "<style>.inline-rule { background-image: url('bg.png'); color: #123456; }</style>"
        "</head><body><nav>Navigation noise</nav><article class='post main-content'>"
        "<h1 id='article-title' class='title' style='color: blue'>Styled article</h1>"
        "<p class='lead'>This self-authored article has enough text to be recognised as the main content. "
        "It keeps safe classes, ids and inline colors while removing active content.</p>"
        "<img src='pic.png' alt='示例图片' class='hero' onerror='evil()'>"
        "<iframe src='frame.html'>iframe fallback text</iframe>"
        "<form>form fallback text<button>Button text</button></form>"
        "<div class='comments'>comment noise should disappear</div><div class='ad'>ad noise should disappear</div>"
        "<script>alert('no script code')</script><p>Closing paragraph with a <a href='next.html'>link</a>.</p>"
        "</article><footer>Footer noise</footer></body></html>"
    )
    css = (
        "@import url('https://evil.invalid/remote.css');"
        "body { background-image: url('bg.png'); color: #222; }"
        "@font-face { font-family: 'Fixture'; src: url('font.woff2') format('woff2'); }"
        ".remote { background: url('https://evil.invalid/pixel.png'); }"
        ".bad { behavior: url(xss.htc); width: expression(alert(1)); }"
    )
    return {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(html),
        "/docs/style.css": route(css, content_type="text/css"),
        "/docs/bg.png": route(_PNG, content_type="image/png"),
        "/docs/pic.png": route(_PNG, content_type="image/png"),
        "/docs/font.woff2": route(_FONT, content_type="font/woff2"),
    }


def test_styled_export_keeps_same_origin_assets_and_strips_active_content(tmp_path: Path) -> None:
    with LocalTestServer(_site()) as server:
        url = server.url("/docs/")
        config = CrawlConfig(start_url=url, max_depth=0, max_pages=1, request_interval_seconds=1.5)
        body = _site()["/docs/"].body
        page = RawPage(requested_url=url, final_url=url, depth=0, status_code=200, content_type="text/html", charset="utf-8", body=body)
        bundle = asyncio.run(AssetCollector(config, allow_loopback_for_tests=True, resolver=loopback_resolver).collect([page]))
        assert bundle.files
        assert any(path.endswith(".css") for path in bundle.files)
        assert any(path.endswith(".png") for path in bundle.files)
        assert any(path.endswith(".woff2") for path in bundle.files)
        css_text = "\n".join(data.decode("utf-8", errors="ignore") for path, data in bundle.files.items() if path.endswith(".css"))
        assert "evil.invalid" not in css_text
        assert "@import" not in css_text.lower()
        assert "expression(" not in css_text.lower()
        assert "behavior" not in css_text.lower()
        assert 'url("' in css_text and "font.woff2" not in css_text

        plan = build_archive_plan((page,), start_url=url)
        page_style = bundle.page_styles[url]
        assert page_style.stylesheets
        cleaned = PageCleaner().clean(
            page,
            archive_path=plan.link_paths[url],
            archive_paths=plan.link_paths,
            preserve_style=True,
            asset_map=bundle.url_to_path,
            stylesheets=page_style.stylesheets,
        )
        assert cleaned.styled is True
        fragment = cleaned.html_fragment
        assert "class=\"post main-content\"" in fragment
        assert "id=\"article-title\"" in fragment
        assert "style=\"color: blue\"" in fragment
        assert "<img" in fragment and "alt=\"示例图片\"" in fragment and 'src="../assets/' in fragment
        assert "onerror" not in fragment.lower()
        assert "script" not in fragment.lower() and "alert" not in fragment
        assert "iframe fallback text" in fragment and "form fallback text" in fragment
        assert "<iframe" not in fragment.lower() and "<form" not in fragment.lower()
        assert "Navigation noise" not in fragment and "comment noise" not in fragment
        assert "ad noise" not in fragment and "Footer noise" not in fragment
        assert "comment noise should disappear" not in fragment

        exporter = ArchiveExporter(output_root=tmp_path / "out")
        folder = exporter.export(plan, [cleaned], format=ExportFormat.FOLDER, output_name="styled-folder", unicode_name=True, assets=bundle.files)
        page_path = folder.path / plan.link_paths[url]
        page_html = page_path.read_text(encoding="utf-8")
        assert "style-src 'self' 'unsafe-inline'" in page_html
        assert "img-src 'self'" in page_html and "font-src 'self'" in page_html and "script-src 'none'" in page_html
        assert '<link rel="stylesheet" href="../assets/' in page_html
        assert "class=\"post main-content\"" in page_html
        for asset_path in bundle.files:
            assert (folder.path / asset_path).is_file()

        zipped = exporter.export(plan, [cleaned], format=ExportFormat.ZIP, output_name="styled-zip", unicode_name=True, assets=bundle.files)
        with zipfile.ZipFile(zipped.path) as archive:
            assert archive.testzip() is None
            names = set(archive.namelist())
            assert set(bundle.files).issubset(names)
            index_html = archive.read("index.html").decode("utf-8")
            assert "script-src" not in index_html  # index remains strict and has no local assets


def test_styled_exporter_rejects_remote_image_src(tmp_path: Path) -> None:
    with LocalTestServer(_site()) as server:
        url = server.url("/docs/")
        body = _site()["/docs/"].body
        page = RawPage(requested_url=url, final_url=url, depth=0, status_code=200, content_type="text/html", charset="utf-8", body=body)
        cleaned = PageCleaner().clean(
            page,
            archive_path="pages/a.html",
            archive_paths={url: "pages/a.html"},
            preserve_style=True,
        )
        bad = cleaned.__class__(
            source_url=cleaned.source_url,
            archive_path=cleaned.archive_path,
            title=cleaned.title,
            lang=cleaned.lang,
            html_fragment='<p>text</p><img src="https://evil.invalid/x.png" alt="x">',
            stats=cleaned.stats,
            warnings=cleaned.warnings,
            stylesheets=(),
            styled=True,
        )
        from archiver.exporting.models import ExportContractError
        from archiver.exporting.paths import PlannedPage
        from archiver.exporting.models import ArchivePlan

        plan = ArchivePlan(
            pages=(PlannedPage(canonical_url=url, archive_path="pages/a.html", requested_urls=(url,), is_start=True),),
            link_paths={url: "pages/a.html"},
            start_url=url,
        )
        with pytest.raises(ExportContractError):
            ArchiveExporter(output_root=tmp_path / "out").export(plan, [bad], format=ExportFormat.FOLDER, output_name="bad", unicode_name=True)
