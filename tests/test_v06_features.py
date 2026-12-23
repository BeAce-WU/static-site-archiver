"""v0.9.0: one-click API flow, alternate formats, hashes, responsive HTML, packs."""

from __future__ import annotations

import json
import zipfile
from dataclasses import replace
from pathlib import Path

from archiver.app.tasks import TaskManager
from archiver.app.webapp import WebAPI
from archiver.cleaning import PageCleaner
from archiver.crawler.models import RawPage
from archiver.exporting import ArchiveExporter, ExportFormat, build_archive_plan
from archiver.exporting.hashing import hash_output
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


def _generic_site() -> dict:
    html = (
        "<!doctype html><html lang='en'><head><title>Independent Garden Notes</title></head><body>"
        "<main><article><h1>Independent Garden Notes</h1><h2>Watering schedule</h2>"
        "<p>This self-authored page is not tied to any specific website. It describes a weekly watering schedule "
        "for a small community garden and contains enough original prose for generic extraction.</p>"
        "<p>Use gentle watering early in the morning. Check the soil before adding more water and keep notes "
        "about which beds need attention next week.</p><ul><li>Tomatoes</li><li>Herbs</li></ul></article></main>"
        "</body></html>"
    )
    return {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/notes/": route(html),
    }


def _raw(server, path="/notes/") -> RawPage:
    url = server.url(path)
    return RawPage(requested_url=url, final_url=url, depth=0, status_code=200, content_type="text/html", charset="utf-8", body=_generic_site()[path].body)


def test_generic_page_exports_to_txt_markdown_and_json(tmp_path: Path) -> None:
    with LocalTestServer(_generic_site()) as server:
        page = _raw(server)
        plan = build_archive_plan((page,), start_url=page.final_url)
        cleaned = PageCleaner().clean(page, archive_path=plan.link_paths[page.final_url], archive_paths=plan.link_paths)
        assert cleaned.html_fragment and "watering schedule" in cleaned.html_fragment.lower()
        assert "Unknown content" not in cleaned.html_fragment
        exporter = ArchiveExporter(output_root=tmp_path / "out")
        expected = {
            "txt": (".txt", "Watering schedule"),
            "markdown": (".md", "## Watering schedule"),
            "json": (".json", "Independent Garden Notes"),
        }
        for fmt, (suffix, marker) in expected.items():
            result = exporter.export(plan, [cleaned], format=ExportFormat.FOLDER, output_name="garden-" + fmt, unicode_name=True, content_format=fmt)
            assert (result.path / ("index" + suffix)).is_file()
            page_file = result.path / Path(plan.link_paths[page.final_url]).with_suffix(suffix)
            text = page_file.read_text(encoding="utf-8")
            assert marker.lower() in text.lower()
            assert "Tomatoes" in text
            if fmt == "json":
                payload = json.loads(text)
                assert payload["title"] == "Independent Garden Notes"
                assert payload["source_url"] == page.final_url
                assert payload["headings"]
        zipped = exporter.export(plan, [cleaned], format=ExportFormat.ZIP, output_name="garden-zip-md", unicode_name=True, content_format="markdown")
        with zipfile.ZipFile(zipped.path) as archive:
            assert "index.md" in archive.namelist()
            assert any(name.endswith(".md") and name.startswith("pages/") for name in archive.namelist())
            assert archive.testzip() is None


def test_webapi_one_click_prescan_confirm_hash_list_and_mismatch(tmp_path: Path) -> None:
    manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
    api = WebAPI(manager)
    with LocalTestServer(_generic_site()) as server:
        payload = {
            "url": server.url("/notes/"),
            "output_dir": str(tmp_path / "saved"),
            "container": "folder",
            "content_format": "html",
            "max_depth": 0,
            "max_pages": 1,
            "interval": 1.5,
            "preserve_style": False,
            "name": "garden-package",
        }
        pre = api.prescan_task(payload)
        assert pre["ok"] is True and pre["token"]
        assert pre["pages_estimated"] >= 1 and pre["bytes_low"] > 0 and pre["seconds_low"] > 0
        created = api.confirm_task(pre["token"])
        assert created["ok"] is True
        task_id = created["task"]["id"]
        assert manager.wait_idle(timeout=20)
        state = api.get_state()
        task = next(item for item in state["tasks"] if item["id"] == task_id)
        assert task["status"] == "completed", task
        assert task["sha256"] and len(task["sha256"]) == 64
        assert task["files"] and any(row["path"] == "index.html" for row in task["files"])
        assert Path(task["result_path"]).is_dir()
        actual = task["sha256"]

        # Same deterministic folder content with the expected hash matches.
        payload_match = dict(payload, expected_sha256=actual, name="garden-match")
        pre2 = api.prescan_task(payload_match)
        assert pre2["ok"] is True
        created2 = api.confirm_task(pre2["token"])
        assert manager.wait_idle(timeout=20)
        task2 = next(item for item in api.get_state()["tasks"] if item["id"] == created2["task"]["id"])
        assert task2["status"] == "completed", task2
        assert task2["hash_match"] is True and task2["sha256"] == actual

        payload_bad = dict(payload, expected_sha256="0" * 64, name="garden-mismatch")
        pre3 = api.prescan_task(payload_bad)
        created3 = api.confirm_task(pre3["token"])
        assert manager.wait_idle(timeout=20)
        task3 = next(item for item in api.get_state()["tasks"] if item["id"] == created3["task"]["id"])
        assert task3["status"] == "completed" and task3["hash_match"] is False
        assert any("SHA-256 不一致" in line for line in manager.get_task(task3["id"]).logs)
    manager.close()


def test_offline_html_is_responsive_and_normalizes_locked_source_layout(tmp_path: Path) -> None:
    with LocalTestServer(_generic_site()) as server:
        page = _raw(server)
        plan = build_archive_plan((page,), start_url=page.final_url)
        cleaned = PageCleaner().clean(page, archive_path=plan.link_paths[page.final_url], archive_paths=plan.link_paths)
        result = ArchiveExporter(output_root=tmp_path / "out").export(plan, [cleaned], format=ExportFormat.FOLDER, output_name="responsive", unicode_name=True)
        html_text = (result.path / plan.link_paths[page.final_url]).read_text(encoding="utf-8")
        assert "width: 100%; margin: 0 auto" in html_text
        assert "max-width: 72rem" in html_text
        assert "main { width: 100%; max-width: 72rem; margin: 0 auto" in html_text
        assert "img { max-width: 100%; height: auto; }" in html_text
        assert "pre { padding:" in html_text and "overflow-x: auto" in html_text
        assert "table { width: 100%" in html_text


def test_web_ui_assets_include_nine_languages_and_four_themes() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "archiver" / "app" / "webui"
    i18n = (root / "i18n.js").read_text(encoding="utf-8") + (root / "i18n-more.js").read_text(encoding="utf-8")
    for code in ("zh-CN", "zh-TW", "en-US", "ja-JP", "ko-KR", "fr-FR", "de-DE", "es-ES", "ru-RU"):
        assert f'"{code}"' in i18n
    css = (root / "style.css").read_text(encoding="utf-8")
    for theme in ("theme-light", "theme-dark", "theme-starry"):
        assert theme in css
    html = (root / "index.html").read_text(encoding="utf-8")
    assert 'class="theme-default"' in html
    assert 'id="advancedDetails"' in html and 'id="estimatePanel"' in html
    assert 'id="scanTaskBtn"' in html and 'id="createStartBtn"' in html and 'id="createOnlyBtn"' in html and 'id="cancelTaskBtn"' in html
    assert 'id="expectedHash"' not in html and 'id="addTaskBtn"' not in html
    assert 'value="pdf"' not in html and "data-i18n=\"format.pdf\"" in html
