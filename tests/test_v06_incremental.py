"""Incremental v0.7.0 coverage: async scan/candidates, layout cleanup, persistence, fallback."""

from __future__ import annotations

import json
import time
from pathlib import Path

from archiver.app.tasks import TaskManager, TaskSpec
from archiver.app.webapp import WebAPI
from archiver.cleaning import PageCleaner
from archiver.crawler.models import RawPage
from archiver.exporting import ArchiveExporter, ExportFormat, build_archive_plan
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


def _layout_page(slug: str, title: str, extra: str = "") -> str:
    return (
        "<!doctype html><html lang='en'><head><title>" + title + "</title>"
        "<link rel='stylesheet' href='style.css'></head><body>"
        "<div class='container main'><div class='row'>"
        "<div class='runoob-col-md2'><div class='left-column'><div class='tab'>Side menu noise only</div></div></div>"
        "<div class='col middle-column'><div class='article'>"
        "<div class='previous-next-links'><div class='previous-design-link'>Previous link noise</div>"
        "<div class='next-design-link'>Next link noise</div></div>"
        "<div class='article-body'><div class='article-intro' id='content'>"
        "<h1>" + title + "</h1>"
        "<p>This original self-authored article explains a generic topic with enough prose for extraction. "
        "It deliberately uses layout wrapper class names rather than any real website content.</p>"
        "<pre><code>print('kept-code-sample')</code></pre>"
        "<table><tr><th>Name</th><th>Value</th></tr><tr><td>Alpha</td><td>42</td></tr></table>"
        "<p><img src='pic.png' alt='Sample diagram'> A second paragraph keeps real content after the image.</p>"
        + extra + "</div></div>"
        "<div class='no_webshot' id='respond'>Cancel share comment noise</div>"
        "</div></div>"
        "<div class='fivecol last right-column'><div class='rn-ai-cards'>"
        "<a class='rn-ai-card'><span class='rn-ai-card-name'>Promoted AI card noise</span></a>"
        "</div></div></div></div></body></html>"
    )


def _layout_site() -> dict:
    home = _layout_page("home", "Layout fixture home", "<p><a href='a.html'>Read page A</a> and <a href='b.html'>Read page B</a>.</p>")
    page_a = _layout_page("a", "Layout page A")
    page_b = _layout_page("b", "Layout page B", "<p>PAGE_B_ONLY_MARKER unique content.</p>")
    css = "body{font-family:sans-serif}.article-body{float:left;width:38%}.right-column{float:right;width:300px}"
    return {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(home),
        "/docs/a.html": route(page_a),
        "/docs/b.html": route(page_b),
        "/docs/style.css": route(css, content_type="text/css"),
        "/docs/pic.png": route(_PNG, content_type="image/png"),
    }


def _raw(server, path: str = "/docs/") -> RawPage:
    url = server.url(path)
    return RawPage(requested_url=url, final_url=url, depth=0, status_code=200, content_type="text/html", charset="utf-8", body=_layout_site()[path].body)


def test_scan_candidates_are_background_and_unchecked_candidates_are_excluded(tmp_path: Path) -> None:
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        api = WebAPI(manager)
        payload = {
            "url": server.url("/docs/"),
            "output_dir": str(tmp_path / "saved"),
            "name": "incremental-scan",
            "container": "folder",
            "content_format": "html",
            "max_depth": 1,
            "max_pages": 3,
            "interval": 1.5,
            "preserve_style": True,
        }
        started = api.start_prescan(payload)
        assert started["ok"] is True and started["scan_id"]
        deadline = time.monotonic() + 25
        state = {}
        while time.monotonic() < deadline:
            state = api.get_scan_state(started["scan_id"])
            if state.get("status") != "running":
                break
            time.sleep(0.1)
        assert state.get("status") == "done", state
        result = state["result"]
        page_urls = [item["url"] for item in result["candidate_pages"]]
        resource_urls = [item["url"] for item in result["candidate_resources"]]
        assert server.url("/docs/") in page_urls
        assert server.url("/docs/a.html") in page_urls
        assert server.url("/docs/b.html") in page_urls
        assert result["candidate_pages"][0]["sampled"] is True
        assert server.url("/docs/style.css") in resource_urls
        assert server.url("/docs/pic.png") in resource_urls

        selected = {
            "pages": [server.url("/docs/"), server.url("/docs/a.html")],
            "resources": [server.url("/docs/style.css")],
        }
        created = api.confirm_task(result["token"], selected, payload)
        assert created["ok"] is True
        assert created["task"]["excluded_count"] >= 2
        assert manager.wait_idle(timeout=25)
        record = manager.get_task(created["task"]["id"])
        assert record is not None and record.status == "completed", record
        root = Path(record.result_path)
        html_files = sorted(p for p in root.rglob("*.html") if p.name != "index.html")
        assert len(html_files) == 2
        combined = "\n".join(p.read_text(encoding="utf-8") for p in html_files)
        assert "PAGE_B_ONLY_MARKER" not in combined
        assert "Read page A" in combined
        asset_files = sorted(p.name for p in (root / "assets").glob("*")) if (root / "assets").is_dir() else []
        assert any(name.endswith(".css") for name in asset_files)
        assert not any(name.endswith((".png", ".jpg", ".webp")) for name in asset_files)
        manager.close()


def test_task_history_persists_and_interrupted_running_jobs_are_not_faked_as_resumable(tmp_path: Path) -> None:
    with LocalTestServer(_layout_site()) as server:
        home = tmp_path / "home"
        manager = TaskManager(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
        record = manager.enqueue(
            TaskSpec(
                start_url=server.url("/docs/"),
                output_dir=str(tmp_path / "saved"),
                name="persist-me",
                container="folder",
                content_format="html",
                max_depth=0,
                max_pages=1,
                preserve_style=False,
            ),
            immediate=True,
        )
        assert manager.wait_idle(timeout=25)
        completed = manager.get_task(record.id)
        assert completed is not None and completed.status == "completed"
        manager.close()

        tasks_file = home / "data" / "tasks.json"
        payload = json.loads(tasks_file.read_text(encoding="utf-8"))
        assert payload["tasks"][0]["sha256"] == completed.sha256
        payload["tasks"][0]["status"] = "running"
        payload["tasks"][0]["phase"] = "crawl"
        tasks_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        restored_manager = TaskManager(home)
        restored = restored_manager.get_task(record.id)
        assert restored is not None
        assert restored.status == "stopped" and restored.phase == "interrupted"
        assert any("不支持断点续传" in line for line in restored.logs)
        assert restored.sha256 == completed.sha256
        restored_manager.close()


def test_complete_layout_mode_removes_sidebar_ads_and_uses_safe_content_root(tmp_path: Path) -> None:
    site = _layout_site()
    url = "https://example.test/docs/"
    page = RawPage(
        requested_url=url,
        final_url=url,
        depth=0,
        status_code=200,
        content_type="text/html",
        charset="utf-8",
        body=site["/docs/"].body,
    )
    image_url = "https://example.test/docs/pic.png"
    stylesheet_url = "https://example.test/docs/style.css"
    plan = build_archive_plan((page,), start_url=url)
    archive_path = plan.link_paths[url]
    cleaned = PageCleaner().clean(
        page,
        archive_path=archive_path,
        archive_paths=plan.link_paths,
        preserve_style=True,
        asset_map={image_url: "assets/pic.png"},
        stylesheets=("assets/site.css",),
    )
    fragment = cleaned.html_fragment
    assert "Side menu noise" not in fragment
    assert "Promoted AI card noise" not in fragment
    assert "Cancel share comment noise" not in fragment
    assert "Previous link noise" not in fragment and "Next link noise" not in fragment
    assert "article-intro" in fragment and "kept-code-sample" in fragment and "<table" in fragment
    assert "<img" in fragment and "Sample diagram" in fragment
    assert "right-column" not in fragment and "left-column" not in fragment

    exporter = ArchiveExporter(output_root=tmp_path / "out")
    result = exporter.export(
        plan,
        [cleaned],
        format=ExportFormat.FOLDER,
        output_name="layout-clean",
        unicode_name=True,
        assets={"assets/pic.png": _PNG, "assets/site.css": b".article-body{float:left;width:38%}"},
    )
    html_text = (result.path / archive_path).read_text(encoding="utf-8")
    assert "archive-normalize" in html_text
    assert ".archive-content div, .archive-content section, .archive-content article" in html_text
    assert "grid-template-columns: none !important" in html_text
    assert "float: none !important" in html_text
    assert "position: static !important" in html_text
    assert 'src="../assets/pic.png"' in html_text


def test_non_html_conversion_failure_falls_back_to_html_with_log(tmp_path: Path, monkeypatch) -> None:
    from archiver.app import tasks as tasks_module

    real_export = tasks_module.ArchiveExporter.export

    def flaky_export(self, *args, **kwargs):
        if kwargs.get("content_format", "html") != "html":
            raise RuntimeError("simulated converter failure")
        return real_export(self, *args, **kwargs)

    monkeypatch.setattr(tasks_module.ArchiveExporter, "export", flaky_export)
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        record = manager.enqueue(
            TaskSpec(
                start_url=server.url("/docs/"),
                output_dir=str(tmp_path / "saved"),
                name="fallback-html",
                container="folder",
                content_format="markdown",
                max_depth=0,
                max_pages=1,
            ),
            immediate=True,
        )
        assert manager.wait_idle(timeout=25)
        finished = manager.get_task(record.id)
        assert finished is not None and finished.status == "completed", finished
        assert finished.content_format == "html"
        assert (Path(finished.result_path) / "index.html").is_file()
        assert any("转换/导出失败，保留 HTML" in line for line in finished.logs)
        manager.close()


def test_reader_mode_keeps_bundled_images_without_original_site_css(tmp_path: Path) -> None:
    site = _layout_site()
    url = "https://example.test/docs/"
    page = RawPage(
        requested_url=url,
        final_url=url,
        depth=0,
        status_code=200,
        content_type="text/html",
        charset="utf-8",
        body=site["/docs/"].body,
    )
    plan = build_archive_plan((page,), start_url=url)
    archive_path = plan.link_paths[url]
    cleaned = PageCleaner().clean(
        page,
        archive_path=archive_path,
        archive_paths=plan.link_paths,
        preserve_style=False,
        asset_map={"https://example.test/docs/pic.png": "assets/pic.png"},
    )
    assert cleaned.styled is False and cleaned.local_assets is True
    assert "<img" in cleaned.html_fragment and "assets/pic.png" in cleaned.html_fragment
    assert "article-body{float:left" not in cleaned.html_fragment
    result = ArchiveExporter(output_root=tmp_path / "out").export(
        plan,
        [cleaned],
        format=ExportFormat.FOLDER,
        output_name="reader-images",
        unicode_name=True,
        assets={"assets/pic.png": _PNG},
    )
    html_text = (result.path / archive_path).read_text(encoding="utf-8")
    assert "img-src 'self'" in html_text
    assert '<img' in html_text and "assets/pic.png" in html_text
    assert not any(p.suffix == ".css" for p in result.path.rglob("*") if p.is_file())


def test_reader_task_bundles_images_only_and_keeps_csp_script_free(tmp_path: Path) -> None:
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        record = manager.enqueue(
            TaskSpec(
                start_url=server.url("/docs/"),
                output_dir=str(tmp_path / "saved"),
                name="reader-task",
                container="folder",
                content_format="html",
                max_depth=0,
                max_pages=1,
                preserve_style=False,
            ),
            immediate=True,
        )
        assert manager.wait_idle(timeout=30)
        finished = manager.get_task(record.id)
        assert finished is not None and finished.status == "completed", finished
        root = Path(finished.result_path)
        assets = list((root / "assets").glob("*")) if (root / "assets").is_dir() else []
        assert any(p.suffix == ".png" for p in assets)
        assert not any(p.suffix == ".css" for p in assets)
        page_html = next(p for p in root.rglob("*.html") if p.name != "index.html").read_text(encoding="utf-8")
        assert "img-src 'self'" in page_html and "script-src 'none'" in page_html
        assert "<img" in page_html and "Promoted AI card noise" not in page_html
        manager.close()


def test_web_ui_static_contracts_for_scan_candidates_and_style_modes() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "archiver" / "app" / "webui"
    html = (root / "index.html").read_text(encoding="utf-8")
    assert 'id="scanTaskBtn"' in html and 'id="createStartBtn"' in html and 'id="createOnlyBtn"' in html and 'id="cancelTaskBtn"' in html
    assert 'id="addTaskBtn"' not in html and 'id="startTaskBtn"' not in html and 'id="expectedHash"' not in html
    assert 'id="estimatePanel"' in html and 'id="scanProgress"' in html and 'id="scanResultView"' in html
    assert html.index('id="taskName"') < html.index('id="advancedDetails"')
    assert html.index('id="outputDir"') < html.index('id="advancedDetails"')
    assert html.index('id="container"') < html.index('id="advancedDetails"')
    assert html.index('id="contentFormat"') < html.index('id="advancedDetails"')
    assert 'id="styleMode"' in html and 'id="pageCandidates"' in html and 'id="resourceCandidates"' in html
    assert 'id="setAutoScan"' not in html
    assert all(f'id="{control}"' in html for control in ("pageConcurrency", "resourceConcurrency", "setPageConcurrency", "setResourceConcurrency", "resetSettingsBtn", "clearCacheBtn"))
    assert "i18n-extra.js" in html
    app = (root / "app.js").read_text(encoding="utf-8")
    for api_name in ("start_prescan", "get_scan_state", "cancel_scan", "verify_task_hash", "rehash_task", "confirm_task"):
        assert api_name in app
    assert "confirm_task(state.pendingToken, selection, payload, autoStart)" in app
    assert "add_task" not in app and "get_task_scan" not in app
    assert "taskProgressText" in app
    extra = (root / "i18n-extra.js").read_text(encoding="utf-8")
    for code in ("zh-CN", "zh-TW", "en-US", "ja-JP", "ko-KR", "fr-FR", "de-DE", "es-ES", "ru-RU"):
        assert f'"{code}"' in extra
    for key in ("button.scan", "style.complete", "style.reader", "phase.wait", "phase.hash", "candidate.pages", "progress.pausedSession"):
        assert key in extra
