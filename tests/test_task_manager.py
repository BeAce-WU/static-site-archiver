"""v0.2 task queue tests: per-task output, pause/resume, stop, deletion."""

from __future__ import annotations

import time
import shutil
import asyncio
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from archiver.app.settings import AppPaths, Settings
from archiver.app.api import LocalApiServer
from archiver.app.tasks import TaskManager, TaskSpec, resolve_default_output_dir
from tests.test_app_service import _request
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


def _site() -> dict:
    return {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(
            "<html lang='zh-CN'><head><title>任务队列测试</title></head><body><article><h1>任务队列测试</h1>"
            "<p>这是为多任务队列测试自行编写的中文页面。它包含足够多的正文文字，用来检验暂停、继续、停止和导出流程。"
            "<a href='p1.html'>第一页</a>，<a href='p2.html'>第二页</a>。</p>"
            "<p>第二段继续补充内容，使通用正文提取稳定识别主体，而不会把导航或页脚当作正文。后台任务应保持独立输出目录。</p>"
            "</article></body></html>"
        ),
        "/docs/p1.html": route("<html><head><title>页一</title></head><body><article><h1>页一</h1><p>被子页面的正文内容，包含足够文字用于清洗和导出测试。</p></article></body></html>"),
        "/docs/p2.html": route("<html><head><title>页二</title></head><body><article><h1>页二</h1><p>第二页内容，与第一页互相链接到主页面以保持足够链接关系。</p></article></body></html>"),
    }


def _manager(tmp_path: Path) -> TaskManager:
    manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
    manager.update_settings(replace(manager.settings, default_output_dir=str(tmp_path / "downloads")))
    return manager


def _wait_for(predicate, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.03)
    raise AssertionError("condition was not reached in time")


def test_default_output_dir_resolves_to_configured_directory(tmp_path: Path) -> None:
    paths = AppPaths(tmp_path)
    target = tmp_path / "custom-output"
    settings = replace(Settings(), default_output_dir=str(target))
    assert resolve_default_output_dir(settings, paths) == str(target.resolve())


def test_queued_task_waits_start_task_uses_unicode_name_and_per_task_directory(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    chosen = tmp_path / "chosen-output"
    with LocalTestServer(_site()) as server:
        task = manager.enqueue(
            TaskSpec(
                start_url=server.url("/docs/"),
                output_dir=str(chosen),
                name="我的归档",
                container="zip",
                max_depth=1,
                max_pages=3,
            ),
            immediate=False,
        )
        time.sleep(0.25)
        assert manager.get_task(task.id).status == "queued"
        assert server.records == ()
        assert not chosen.exists()
        assert manager.start_task(task.id)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(task.id)
        assert done.status == "completed", done.error
        assert done.pages == 3 and done.size_bytes > 0
        assert done.result_path == str(chosen / "我的归档.zip")
        assert Path(done.result_path).is_file()
        with zipfile.ZipFile(done.result_path) as archive:
            assert archive.namelist()[0] == "index.html"
            assert len(archive.namelist()) == 4
            assert "任务队列测试" in archive.read("index.html").decode("utf-8")
        assert not (tmp_path / "home" / "output").exists()
        assert manager.delete_completed() == 1
        assert manager.get_task(task.id) is None
        assert Path(done.result_path).exists()  # deleting a task row never deletes user output


def test_missing_output_moves_to_missing_filter_and_delete_missing(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    chosen = tmp_path / "chosen-missing"
    with LocalTestServer(_site()) as server:
        task = manager.enqueue(
            TaskSpec(start_url=server.url("/docs/"), output_dir=str(chosen), container="folder", max_depth=0, max_pages=1),
            immediate=True,
        )
        assert manager.wait_idle(timeout=15)
        done = manager.get_task(task.id)
        assert done.status == "completed", done.error
        result = Path(done.result_path)
        assert result.is_dir() and (result / "index.html").is_file()
        shutil.rmtree(result)
        assert manager.get_task(task.id).effective_status() == "missing"
        assert manager.delete_completed() == 0
        assert manager.delete_missing() == 1
        assert manager.get_task(task.id) is None


def test_pause_hides_next_request_until_resumed_then_completes(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    chosen = tmp_path / "pause-output"
    with LocalTestServer(_site()) as server:
        task = manager.enqueue(
            TaskSpec(start_url=server.url("/docs/"), output_dir=str(chosen), container="zip", max_depth=1, max_pages=3),
            immediate=True,
        )
        _wait_for(lambda: manager.get_task(task.id).status == "running" and manager.get_task(task.id).current >= 1)
        assert manager.pause_task(task.id)
        assert manager.get_task(task.id).status == "paused"
        time.sleep(0.3)
        requests_at_pause = len(server.records)
        time.sleep(1.7)
        paused_record = manager.get_task(task.id)
        assert paused_record.status == "paused"
        assert len(server.records) == requests_at_pause  # no new request while paused
        assert not paused_record.result_path
        assert manager.resume_task(task.id)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(task.id)
        assert done.status == "completed", done.error
        assert Path(done.result_path).is_file()


def test_stop_all_aborts_active_and_queued_tasks_without_output(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    chosen = tmp_path / "stop-output"
    with LocalTestServer(_site()) as server:
        first = manager.enqueue(
            TaskSpec(start_url=server.url("/docs/"), output_dir=str(chosen), container="zip", max_depth=1, max_pages=3),
            immediate=True,
        )
        second = manager.enqueue(
            TaskSpec(start_url=server.url("/docs/p1.html"), output_dir=str(chosen), name="queued-second", container="zip", max_depth=0, max_pages=1),
            immediate=True,
        )
        _wait_for(lambda: manager.get_task(first.id).status == "running" and manager.get_task(first.id).current >= 1)
        stopped = manager.stop_all()
        assert stopped >= 1
        assert manager.wait_idle(timeout=10)
        first_after = manager.get_task(first.id)
        second_after = manager.get_task(second.id)
        assert first_after.status == "stopped"
        assert second_after.status in {"stopped", "queued"}
        assert not first_after.result_path
        assert not chosen.exists() or not any(chosen.iterdir())
        # A stopped task can be started again from scratch.
        assert manager.start_task(first.id)
        assert manager.wait_idle(timeout=20)
        assert manager.get_task(first.id).status == "completed"


def test_extension_api_uses_task_queue_and_default_output_directory(tmp_path: Path) -> None:
    manager = _manager(tmp_path)
    manager.update_settings(replace(manager.settings, max_pages=1, max_depth=1, output_format="folder"))
    api = LocalApiServer(manager, port=0)
    api.start()
    try:
        base = f"http://127.0.0.1:{api.port}"
        token = manager.settings.pairing_token
        status, health = _request(base, "/api/v1/health", token=token)
        assert status == 200 and health["version"] == "0.7.0"
        routes = {"/robots.txt": _site()["/robots.txt"], "/docs/": _site()["/docs/"]}
        with LocalTestServer(routes) as server:
            status, payload = _request(base, "/api/v1/prescan", token=token, method="POST", payload={"url": server.url("/docs/")})
            assert status == 200, payload
            estimate = payload["estimate"]
            status, started = _request(base, "/api/v1/start", token=token, method="POST", payload={"estimate_id": estimate["estimate_id"]})
            assert status == 200, started
            deadline = time.monotonic() + 20
            state = {}
            while time.monotonic() < deadline:
                status, state = _request(base, "/api/v1/status", token=token)
                assert status == 200
                if state["progress"]["status"] == "succeeded":
                    break
                assert state["progress"]["status"] != "failed", state
                time.sleep(0.1)
            else:
                pytest.fail("TaskManager API job did not finish in time")
            result = Path(state["progress"]["result_path"])
            assert result.is_dir() and (result / "index.html").is_file()
            assert result.parent == (tmp_path / "downloads").resolve()
        manager.update_settings(replace(manager.settings, browser_integration=False))
        assert _request(base, "/api/v1/health", token=token)[0] == 403
    finally:
        api.stop()
        manager.close()
