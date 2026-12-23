"""v0.9.0: header raw-tag false positive and preserved skip/fail event lists."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from archiver.app.tasks import TaskManager, TaskSpec
from archiver.exporting import ArchiveExporter, ExportContractError, ExportFormat
from archiver.exporting.exporter import _DANGEROUS_RAW_STARTS, _find_dangerous_raw_element
from archiver.styling import _STYLED_EXTRA_TAGS
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver
from tests.test_exporting import _build_sample_workspace


def _full_manager(home: Path) -> TaskManager:
    manager = TaskManager(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
    manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05))
    return manager


def test_dangerous_raw_element_check_uses_tag_boundary_not_substring() -> None:
    # The legal styled element header starts with the string "<head" but is not
    # the dangerous raw <head> element. This was the runoob failure root cause.
    markers = _DANGEROUS_RAW_STARTS
    legal = '<header class="rnk-archive-head"><h1>Knowledge</h1></header><p>body</p>'
    assert "header" in _STYLED_EXTRA_TAGS
    assert _find_dangerous_raw_element(legal, markers) is None
    assert _find_dangerous_raw_element('<header class="runoob-quiz-header">quiz</header>', markers) is None
    for bad, expected in (
        ("<head><title>x</title></head>", "<head"),
        ("<script>alert(1)</script>", "<script"),
        ("<svg><path/></svg>", "<svg"),
        ("<iframe src='x'></iframe>", "<iframe"),
        ("<!doctype html><p>x</p>", "<!doctype"),
        ("<img src=x>", "<img"),
    ):
        found = _find_dangerous_raw_element(bad, markers)
        assert found is not None and found[0] == expected, (bad, found)


def test_styled_header_exports_but_dangerous_raw_elements_still_blocked(tmp_path: Path) -> None:
    plan, cleaned = _build_sample_workspace()
    legal_header = replace(
        cleaned[0],
        html_fragment='<header class="rnk-archive-head"><h1>知识挑战</h1></header><p>合法 header 元素应被保留并可导出。</p>',
        stylesheets=(), styled=True, local_assets=False,
    )
    exporter = ArchiveExporter(output_root=tmp_path / "out")
    result = exporter.export(plan, [legal_header, cleaned[1]], format=ExportFormat.FOLDER, output_name="header-legal")
    page_text = (result.path / legal_header.archive_path).read_text(encoding="utf-8")
    assert "<header" in page_text and "知识挑战" in page_text
    assert (result.path / "checksums.sha256").is_file()
    # A raw dangerous element is still rejected with specific marker/page/snippet.
    bad_page = replace(legal_header, html_fragment='<header>ok</header><p>text</p><script>alert(1)</script>')
    with pytest.raises(ExportContractError) as excinfo:
        exporter.export(plan, [bad_page, cleaned[1]], format=ExportFormat.FOLDER, output_name="header-script-bad")
    message = str(excinfo.value)
    assert "forbidden raw element '<script'" in message
    assert bad_page.archive_path in message
    assert "alert(1)" in message
    assert not (tmp_path / "out" / "header-script-bad").exists()


def test_cache_keeps_full_failed_and_skipped_lists_through_offline_repackage(tmp_path: Path) -> None:
    page = "<html><head><link rel='stylesheet' href='style.css'></head><body><article><h1>Asset list preservation</h1><p>One missing image and one unsupported SVG must stay recorded while the archive still exports.</p><img src='good.png' alt='good'><img src='missing.png' alt='missing'><img src='icon.svg' alt='svg'></article></body></html>"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(page),
        "/docs/style.css": route("body { color: #123456; }", content_type="text/css"),
        "/docs/good.png": route(b"\x89PNG\r\n\x1a\n" + b"g" * 30, content_type="image/png"),
        "/docs/missing.png": route(b"not found", status=404, content_type="text/plain"),
        "/docs/icon.svg": route("<svg xmlns='http://www.w3.org/2000/svg'><rect width='1' height='1'/></svg>", content_type="image/svg+xml"),
    }
    with LocalTestServer(routes) as server:
        manager = _full_manager(tmp_path / "home")
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="event-lists",
            full_mode=True, container="folder", content_format="html", preserve_style=True,
            max_depth=0, max_pages=1, request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=25)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        assert any("icon.svg" in item for item in done.asset_skipped)
        assert any("missing.png" in item for item in done.asset_failed)
        cache_manifest = tmp_path / "home" / "data" / "task-cache" / record.id / "manifest.json"
        manifest = json.loads(cache_manifest.read_text(encoding="utf-8"))
        assert len(manifest["failed_events"]) == len(done.asset_failed)
        assert len(manifest["skipped_events"]) == len(done.asset_skipped)
        assert any("icon.svg" in item for item in manifest["skipped_events"])
        assert any("missing.png" in item for item in manifest["failed_events"])
        records_before = len(server.records)
        server.__exit__(None, None, None)  # offline from here
        assert manager.repackage_task(record.id)
        assert manager.wait_idle(timeout=25)
        again = manager.get_task(record.id)
        assert again.status == "completed", again.error
        assert len(server.records) == records_before
        assert list(again.asset_skipped) == list(done.asset_skipped)
        assert list(again.asset_failed) == list(done.asset_failed)
        assert len(again.asset_skipped) >= 1 and len(again.asset_failed) >= 1
        assert "成功" in "\n".join(again.logs[-8:]) and "失败" in "\n".join(again.logs[-8:])
        manager.close()
