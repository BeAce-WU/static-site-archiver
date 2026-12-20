"""Pre-scan without task creation, confirm-to-create flow, and hash verification."""

from __future__ import annotations

import time
from pathlib import Path

from archiver.app.tasks import TaskManager
from archiver.app.webapp import WebAPI
from archiver.exporting.hashing import hash_output
from tests.local_server import LocalTestServer
from tests.support import loopback_resolver
from tests.test_v06_incremental import _layout_site


def _wait(predicate, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("condition was not reached in time")


def _payload(server, out: Path) -> dict:
    return {
        "url": server.url("/docs/"),
        "output_dir": str(out),
        "name": "pre-scan-flow",
        "container": "folder",
        "content_format": "html",
        "max_depth": 1,
        "max_pages": 3,
        "interval": 1.5,
        "preserve_style": True,
    }


def _scan(api: WebAPI, payload: dict) -> dict:
    started = api.start_prescan(payload)
    assert started["ok"] is True and started["scan_id"]
    deadline = time.monotonic() + 30
    state = {}
    while time.monotonic() < deadline:
        state = api.get_scan_state(started["scan_id"])
        if state.get("status") != "running":
            break
        time.sleep(0.1)
    assert state.get("status") == "done", state
    return state["result"]


def test_prescan_creates_no_task_history_or_output_until_confirm(tmp_path: Path) -> None:
    home = tmp_path / "home"
    out = tmp_path / "saved"
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
        api = WebAPI(manager)
        payload = _payload(server, out)
        result = _scan(api, payload)
        # Scan alone never creates a formal task, writes history, exports, or starts a crawl.
        assert manager.list_tasks() == []
        assert not (home / "data" / "tasks.json").exists()
        assert not out.exists()
        page_urls = [item["url"] for item in result["candidate_pages"]]
        resource_urls = [item["url"] for item in result["candidate_resources"]]
        assert server.url("/docs/") in page_urls and server.url("/docs/b.html") in page_urls
        assert server.url("/docs/style.css") in resource_urls and server.url("/docs/pic.png") in resource_urls
        requested_paths = {record.path for record in server.records}
        assert "/docs/style.css" not in requested_paths and "/docs/pic.png" not in requested_paths
        time.sleep(0.4)
        assert manager.list_tasks() == []

        selection = {
            "pages": [server.url("/docs/"), server.url("/docs/a.html")],
            "resources": [server.url("/docs/style.css")],
        }
        created = api.confirm_task(result["token"], selection, payload, True)
        assert created["ok"] is True
        assert created["task"]["status"] in {"queued", "running"}
        task_id = created["task"]["id"]
        assert api.get_state()["tasks"] and len(manager.list_tasks()) == 1
        assert manager.wait_idle(timeout=25)
        finished = manager.get_task(task_id)
        assert finished.status == "completed", finished
        root = Path(finished.result_path)
        html_files = sorted(p for p in root.rglob("*.html") if p.name != "index.html")
        assert len(html_files) == 2
        assert "PAGE_B_ONLY_MARKER" not in "\n".join(p.read_text(encoding="utf-8") for p in html_files)
        assets = sorted(p.name for p in (root / "assets").glob("*")) if (root / "assets").exists() else []
        assert any(name.endswith(".css") for name in assets)
        assert not any(name.endswith(".png") for name in assets)
        manager.close()


def test_cancel_scan_or_closing_creates_no_task_record_or_output(tmp_path: Path) -> None:
    home = tmp_path / "home"
    out = tmp_path / "saved-cancel"
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
        api = WebAPI(manager)
        started = api.start_prescan(_payload(server, out))
        assert started["ok"] is True
        assert api.cancel_scan(started["scan_id"])["ok"] is True
        deadline = time.monotonic() + 15
        state = {}
        while time.monotonic() < deadline:
            state = api.get_scan_state(started["scan_id"])
            if state.get("status") != "running":
                break
            time.sleep(0.1)
        assert state.get("status") == "cancelled", state
        assert manager.list_tasks() == []
        assert not out.exists()
        assert not (home / "data" / "tasks.json").exists()
        # Abandoning a finished scan result without confirming also creates nothing.
        result = _scan(api, _payload(server, out))
        assert result["token"]
        assert manager.list_tasks() == [] and not out.exists()
        manager.close()


def test_create_task_only_is_queued_until_explicit_start(tmp_path: Path) -> None:
    out = tmp_path / "saved-queue"
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        api = WebAPI(manager)
        payload = _payload(server, out)
        result = _scan(api, payload)
        created = api.confirm_task(result["token"], None, payload, False)
        assert created["ok"] is True
        task_id = created["task"]["id"]
        assert created["task"]["status"] == "queued"
        time.sleep(0.4)
        assert manager.get_task(task_id).status == "queued"
        assert not out.exists()
        assert api.start_task(task_id)["ok"] is True
        assert manager.wait_idle(timeout=25)
        assert manager.get_task(task_id).status == "completed"
        assert out.exists()
        manager.close()


def test_completed_task_lists_every_file_hash_and_verifies_expected_hash(tmp_path: Path) -> None:
    out = tmp_path / "saved-hash"
    with LocalTestServer(_layout_site()) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        api = WebAPI(manager)
        payload = _payload(server, out)
        result = _scan(api, payload)
        created = api.confirm_task(result["token"], None, payload, True)
        task_id = created["task"]["id"]
        assert manager.wait_idle(timeout=25)
        finished = manager.get_task(task_id)
        assert finished.status == "completed", finished
        state = api.get_state()
        task = next(item for item in state["tasks"] if item["id"] == task_id)
        assert task["sha256"] and len(task["sha256"]) == 64
        assert task["files"] and all(len(row["sha256"]) == 64 for row in task["files"])
        expected_overall, expected_files = hash_output(Path(finished.result_path))
        assert task["sha256"] == expected_overall
        assert {(row["path"], row["size"]) for row in task["files"]} == set(expected_files)

        good = api.verify_task_hash(task_id, task["sha256"].upper())
        assert good["ok"] is True and good["match"] is True and good["pending"] is False
        assert manager.get_task(task_id).hash_match is True
        bad = api.verify_task_hash(task_id, "0" * 64)
        assert bad["ok"] is True and bad["match"] is False
        mismatch_log = "\n".join(manager.get_task(task_id).logs)
        assert "SHA-256 不一致" in mismatch_log and "0" * 64 in mismatch_log and task["sha256"] in mismatch_log
        invalid = api.verify_task_hash(task_id, "not-a-hash")
        assert invalid["ok"] is False and invalid["error"] == "invalid_hash"
        manager.close()
