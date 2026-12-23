"""v0.9.0: merged full mode, expert three-confirm boundaries, edge-write buckets/resume/repackage."""

from __future__ import annotations

import hashlib
import json
import time
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from archiver.app.settings import Settings, SettingsError
from archiver.app.tasks import TaskManager, TaskSpec
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


def _full_manager(home: Path, **changes) -> TaskManager:
    manager = TaskManager(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
    base = replace(manager.settings, full_mode_enabled=True)
    manager.update_settings(replace(base, **changes))
    return manager


def test_full_mode_merges_expert_routine_limits_once_but_ignore_robots_still_expert_only(tmp_path: Path) -> None:
    default = Settings()
    full = replace(
        default, full_mode_enabled=True, max_depth=256, max_pages=1_000_000,
        request_interval_seconds=0.05, page_concurrency=32, resource_concurrency=64,
        crawl_engine="browser", ignore_robots=True,
    ).validated()
    assert full.full_mode_enabled and not full.expert_mode_enabled
    assert full.ignore_robots is False  # full still obeys robots
    assert (full.max_depth, full.max_pages, full.request_interval_seconds, full.page_concurrency, full.resource_concurrency) == (256, 1_000_000, 0.05, 32, 64)
    # Expert gets another finite, controllable step up (not unlimited/zero).
    expert = replace(
        full, expert_mode_enabled=True, ignore_robots=True,
        max_depth=512, max_pages=2_000_000, request_interval_seconds=0.02,
        page_concurrency=64, resource_concurrency=128,
    ).validated()
    assert expert.ignore_robots is True and expert.request_interval_seconds == 0.02
    with pytest.raises(SettingsError):
        replace(expert, request_interval_seconds=0).validated()
    with pytest.raises(SettingsError):
        replace(expert, page_concurrency=65).validated()
    with pytest.raises(SettingsError):
        replace(full, max_depth=257).validated()
    # Task gate: full can use the merged limits; ignore_robots and beyond-full limits need expert.
    manager = TaskManager(tmp_path / "home")
    good = TaskSpec(
        start_url="https://example.test/a/start.html", output_dir=str(tmp_path / "out"),
        full_mode=True, max_depth=200, max_pages=500_000, request_interval_seconds=0.05,
        page_concurrency=20, resource_concurrency=40,
    )
    with pytest.raises(Exception) as excinfo:
        manager._validate_spec(good)
    assert "full_mode_required" in str(excinfo.value)
    manager.update_settings(replace(manager.settings, full_mode_enabled=True))
    validated = manager._validate_spec(good)
    config = manager._make_config(validated)
    assert config.full_mode is True and config.expert_mode is False and config.max_depth == 200
    record = manager.enqueue(validated, immediate=False)
    assert any("满血/实验模式用户选项" in line for line in manager.get_task(record.id).logs)
    with pytest.raises(Exception):
        manager._validate_spec(replace(good, ignore_robots=True, expert_mode=False))
    with pytest.raises(Exception):
        manager._validate_spec(replace(good, max_depth=300, expert_mode=False))
    manager.close()


@pytest.mark.parametrize("mode", ["standard", "full"])
def test_private_loopback_target_still_rejected_outside_expert(tmp_path: Path, mode: str) -> None:
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/": route("<html><body><article><h1>Local</h1><p>Local page content for this test.</p></article></body></html>"), "/second": route("<html><body><p>second</p></body></html>")}
    with LocalTestServer(routes) as server:
        # Deliberately no allow_loopback_for_tests: production address policy.
        manager = TaskManager(tmp_path / mode / "home")
        spec = TaskSpec(start_url=server.url("/"), output_dir=str(tmp_path / mode / "out"), name=mode + "-private", max_depth=1, max_pages=3)
        if mode == "full":
            manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05))
            spec = replace(spec, full_mode=True, request_interval_seconds=0.05)
        record = manager.enqueue(spec, immediate=True)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(record.id)
        assert done.status == "failed"
        assert done.error_code == "private_address", (done.error_code, done.error)
        manager.close()


def test_expert_private_loopback_single_page_target_allowed_without_following_local_links(tmp_path: Path) -> None:
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/": route("<html><body><article><h1>Local private</h1><p>This explicitly entered local page is allowed only in expert mode.</p><a href='/second'>second</a></article></body></html>"), "/second": route("<html><body><p>must not be crawled</p></body></html>")}
    with LocalTestServer(routes) as server:
        manager = TaskManager(tmp_path / "home")
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, expert_mode_enabled=True, request_interval_seconds=0.05))
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/"), output_dir=str(tmp_path / "out"), name="expert-local",
            expert_mode=True, full_mode=True, max_depth=3, max_pages=10, request_interval_seconds=0.05,
            container="folder", content_format="html",
        ), immediate=True)
        assert manager.wait_idle(timeout=25)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        assert done.pages == 1  # explicit single private page only; no link following/internal scanning
        requested = [record_item.path for record_item in server.records]
        assert "/" in requested
        assert "/second" not in requested
        manager.close()


def test_edge_write_buckets_manifest_and_offline_repackage_no_network(tmp_path: Path) -> None:
    page = "<html><head><title>Buckets</title><link rel='stylesheet' href='style.css'></head><body><article><h1>Buckets</h1><p>Page content with style and image resources in separate buckets.</p><img src='photo.png' alt='photo'></article></body></html>"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(page),
        "/docs/style.css": route("body { background-image: url(photo.png); color: #123456; }", content_type="text/css"),
        "/docs/photo.png": route(b"\x89PNG\r\n\x1a\n" + b"p" * 80, content_type="image/png"),
    }
    with LocalTestServer(routes) as server:
        manager = _full_manager(tmp_path / "home", request_interval_seconds=0.05)
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="bucket-a",
            full_mode=True, container="folder", content_format="html", preserve_style=True,
            max_depth=0, max_pages=1, request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=25)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        assert done.cache_ready is True
        cache_root = tmp_path / "home" / "data" / "task-cache" / record.id
        manifest = json.loads((cache_root / "manifest.json").read_text(encoding="utf-8"))
        kinds = {entry.get("kind") for entry in manifest["entries"].values() if entry.get("status") == "done"}
        assert {"page", "styles", "images"}.issubset(kinds)
        assert (cache_root / "pages").is_dir() and (cache_root / "styles").is_dir() and (cache_root / "images").is_dir()
        for entry in manifest["entries"].values():
            if entry.get("status") == "done":
                assert (cache_root / entry["path"]).is_file()
        first_path = Path(done.result_path)
        # Close the network server: offline repackage must read only local staging.
        records_before = len(server.records)
        server.__exit__(None, None, None)
        assert manager.repackage_task(record.id)
        assert manager.wait_idle(timeout=25)
        again = manager.get_task(record.id)
        assert again.status == "completed", again.error
        assert len(server.records) == records_before
        assert Path(again.result_path) != first_path and Path(again.result_path).is_dir()
        assert (Path(again.result_path) / "index.html").is_file()
        root = Path(again.result_path)
        pages = list(root.rglob("*.html"))
        assert pages and any("style" in html.lower() or "assets/" in html for html in (p.read_text(encoding="utf-8") for p in pages))
        assert any(p.suffix == ".css" for p in root.rglob("*") if p.is_file())
        assert any(p.suffix == ".png" for p in root.rglob("*") if p.is_file())
        assert (root / "checksums.sha256").is_file() and (root / "manifest.json").is_file()
        manager.close()


def test_stop_exit_resume_only_fetches_missing_and_adds_new_links(tmp_path: Path) -> None:
    root_page = "<html><body><article><h1>Resume</h1><p>Root page for resume test.</p><a href='p1.html'>p1</a><a href='p2.html'>p2</a><a href='p3.html'>p3</a></article></body></html>"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(root_page),
        "/docs/p1.html": route("<html><body><p>page one</p></body></html>"),
        "/docs/p2.html": route("<html><body><p>page two delayed to allow interruption</p></body></html>", delay_seconds=1.2),
        "/docs/p3.html": route("<html><body><p>page three discovers a new link</p><a href='p4.html'>p4</a></body></html>"),
        "/docs/p4.html": route("<html><body><p>page four newly discovered during resume</p></body></html>"),
    }
    with LocalTestServer(routes) as server:
        manager = _full_manager(tmp_path / "home", request_interval_seconds=0.05, page_concurrency=1)
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="resume-test",
            full_mode=True, container="folder", content_format="html", max_depth=2, max_pages=10,
            request_interval_seconds=0.05,
        ), immediate=True)
        cache_manifest = tmp_path / "home" / "data" / "task-cache" / record.id / "manifest.json"
        for _ in range(200):
            if cache_manifest.is_file():
                try:
                    data = json.loads(cache_manifest.read_text(encoding="utf-8"))
                    pages_done = sum(1 for e in data.get("entries", {}).values() if e.get("kind") == "page" and e.get("status") == "done")
                    if pages_done >= 2 and any(r.path == "/docs/p2.html" for r in server.records):
                        break
                except (ValueError, OSError):
                    pass
            time.sleep(0.05)
        assert manager.stop_task(record.id)
        assert manager.wait_idle(timeout=15)
        stopped = manager.get_task(record.id)
        assert stopped.status == "stopped"
        cached_manifest = json.loads(cache_manifest.read_text(encoding="utf-8"))
        assert sum(1 for e in cached_manifest["entries"].values() if e.get("kind") == "page" and e.get("status") == "done") >= 2
        manager.close()
        before = {}
        for request_record in server.records:
            before[request_record.path] = before.get(request_record.path, 0) + 1
        assert before.get("/docs/", 0) == 1 and before.get("/docs/p1.html", 0) == 1
        # Simulate app exit/reopen: new manager loads tasks/cache from the same home.
        reopened = _full_manager(tmp_path / "home", request_interval_seconds=0.05, page_concurrency=1)
        assert reopened.start_task(record.id)
        assert reopened.wait_idle(timeout=40)
        done = reopened.get_task(record.id)
        assert done.status == "completed", (done.error, done.status)
        assert done.pages == 5
        after = {}
        for request_record in server.records:
            after[request_record.path] = after.get(request_record.path, 0) + 1
        assert after.get("/docs/", 0) == before.get("/docs/", 0)  # cached page not refetched
        assert after.get("/docs/p1.html", 0) == before.get("/docs/p1.html", 0)
        assert after.get("/docs/p4.html", 0) >= 1  # new link discovered from newly fetched p3
        logs = "\n".join(done.logs)
        assert "从本地暂存续抓" in logs and "不重抓" not in logs
        reopened.close()


def test_incomplete_cache_explicitly_refuses_offline_repackage(tmp_path: Path) -> None:
    routes = {"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/docs/": route("<html><body><article><h1>Cache</h1><p>Cache incomplete test page.</p></article></body></html>")}
    with LocalTestServer(routes) as server:
        manager = _full_manager(tmp_path / "home", request_interval_seconds=0.05)
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="cache-incomplete",
            full_mode=True, container="folder", content_format="html", max_depth=0, max_pages=1,
            request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(record.id)
        assert done.status == "completed"
        cache_root = tmp_path / "home" / "data" / "task-cache" / record.id
        manifest = json.loads((cache_root / "manifest.json").read_text(encoding="utf-8"))
        page_entry = next(e for e in manifest["entries"].values() if e.get("kind") == "page")
        (cache_root / page_entry["path"]).unlink()
        assert manager.repackage_task(record.id)
        assert manager.wait_idle(timeout=20)
        failed = manager.get_task(record.id)
        assert failed.status == "failed" and failed.error_code == "resume_cache_incomplete"
        assert "暂存不完整" in "\n".join(failed.logs)
        manager.close()


def test_missing_css_image_degrades_but_archive_keeps_successful_assets(tmp_path: Path) -> None:
    page = "<html><head><link rel='stylesheet' href='style.css'></head><body><article><h1>Missing asset</h1><p>Missing one image must not destroy successful CSS and image assets.</p><img src='good.png' alt='good'><img src='missing.png' alt='missing'></article></body></html>"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(page),
        "/docs/style.css": route("body { background-image: url(good.png); } .missing { background-image: url(missing.png); }", content_type="text/css"),
        "/docs/good.png": route(b"\x89PNG\r\n\x1a\n" + b"g" * 40, content_type="image/png"),
        "/docs/missing.png": route(b"not found", status=404, content_type="text/plain"),
    }
    with LocalTestServer(routes) as server:
        manager = _full_manager(tmp_path / "home", request_interval_seconds=0.05)
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="missing-assets",
            full_mode=True, container="folder", content_format="html", preserve_style=True,
            max_depth=0, max_pages=1, request_interval_seconds=0.05,
        ), immediate=True)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        assert any("missing.png" in item for item in done.asset_failed)
        assert len(done.asset_downloaded) >= 2  # CSS+good image; page is in the page bucket; missing recorded separately
        root = Path(done.result_path)
        assert any(p.suffix == ".css" for p in root.rglob("*") if p.is_file())
        assert any(p.suffix == ".png" for p in root.rglob("*") if p.is_file())
        assert (root / "checksums.sha256").is_file()
        manager.close()


def test_v080_ui_and_docs_three_step_resume_prohibited_contracts() -> None:
    root = Path(__file__).resolve().parents[1]
    html = (root / "src/archiver/app/webui/index.html").read_text(encoding="utf-8")
    app = (root / "src/archiver/app/webui/app.js").read_text(encoding="utf-8")
    extra = (root / "src/archiver/app/webui/i18n-extra.js").read_text(encoding="utf-8")
    for control in ("expertStep1", "expertStep2", "expertStep3", "expertConfirmCheck"):
        assert f'id="{control}"' in html, control
    for text in ("showExpertStep", "confirmExpertMode", "disableExpert", "enableIgnoreRobots", "disableIgnoreRobots", "repackageLocal"):
        assert text in app, text
    for key in ("expertConfirm.step1", "expertConfirm.step2", "expertConfirm.step3", "expertConfirm.exactConsent", "expertConfirm.continue", "expertConfirm.acknowledge", "actions.repackage", "error.resume_cache_incomplete"):
        assert key in extra, key
    assert "我自行承担全部责任与风险，包括可能违反站点条款、robots、版权及当地法律；软件提供者与软件本身不承担任何责任" in extra
    readme = (root / "README.md").read_text(encoding="utf-8")
    usage = (root / "使用说明.txt").read_text(encoding="utf-8")
    disclaimer = (root / "DISCLAIMER.md").read_text(encoding="utf-8")
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    for text in (readme, usage, disclaimer):
        for needle in ("三次", "断点续抓", "仅从暂存重新打包", "DDoS", "单一页面"):
            assert needle in text, (needle, text[:20])
    assert "三次" in changelog and "边抓边存" in changelog and "v0.9.1" in (root / "README.md").read_text(encoding="utf-8")
