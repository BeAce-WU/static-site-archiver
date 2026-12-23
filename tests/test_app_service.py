"""Tests for portable settings, AppService background jobs and extension API."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from archiver.app.api import LocalApiServer
from archiver.app.service import AppService, ServiceBusyError, ServiceError
from archiver.app.settings import AppPaths, Settings, SettingsError, SettingsStore
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


def _request(
    base: str,
    path: str,
    *,
    token: str | None,
    method: str = "GET",
    payload: dict | None = None,
) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if token is not None:
        headers["X-Pairing-Token"] = token
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_settings_defaults_round_trip_and_validation(tmp_path: Path) -> None:
    paths = AppPaths(tmp_path)
    store = SettingsStore(paths)
    first = store.load()
    assert first.language == "zh-CN"
    assert first.output_format == "zip"
    assert first.browser_integration is True
    assert 1024 <= first.browser_port <= 65535
    assert len(first.pairing_token) >= 24
    assert paths.settings_file.is_file()
    reloaded = SettingsStore(paths).load()
    assert reloaded == first
    changed = store.save(replace(first, language="en-US", max_pages=7, output_format="folder"))
    assert changed.max_pages == 7
    assert store.load() == changed
    for bad in (
        {"language": "xx-XX"},
        {"max_pages": 0},
        {"max_depth": 33},
        {"request_interval_seconds": 1.0},
        {"output_format": "sevenzip"},
        {"output_subdir": "../escape"},
        {"browser_port": 80},
        {"browser_integration": "yes"},
    ):
        with pytest.raises((SettingsError, TypeError)):
            Settings.from_dict({**changed.to_dict(), **bad})
    # Corrupted settings are replaced by valid defaults, never crash the app.
    paths.settings_file.write_text("{broken", encoding="utf-8")
    recovered = store.load()
    assert recovered.pairing_token


def test_service_settings_update_and_invalid_url(tmp_path: Path) -> None:
    service = AppService(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
    setting = replace(service.settings, language="en-US", max_pages=5)
    assert service.update_settings(setting).language == "en-US"
    with pytest.raises(ServiceError):
        service.prescan("file:///D:/not-allowed.html")
    with pytest.raises(ServiceError):
        service.update_settings(replace(setting, max_pages=0))
    assert service.progress.status == "idle"


def test_extension_api_prescan_confirm_background_job_and_zip(tmp_path: Path) -> None:
    home_url = "http://127.0.0.1:1/docs/"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(
            "<html lang='en'><head><title>Service page</title></head><body>"
            "<nav>Portal navigation</nav><main><article><h1>Service page title</h1>"
            "<p>This is a synthetic article served over loopback for the desktop service test. It contains enough words for generic extraction, and a <a href='child.html'>link to the child page</a> in a normal sentence.</p>"
            "<p>More article text appears here so the content is clearly not navigation and the cleaner retains both paragraphs for the exported archive.</p>"
            "</article></main><footer>Footer noise</footer></body></html>"
        ),
        "/docs/child.html": route(
            "<html lang='en'><head><title>Child page</title></head><body><article>"
            "<h1>Child page</h1><p>The child page is a compact synthetic document used to verify the preset limit of two pages. "
            "It has enough text to be treated as an article and no external resources are required.</p></article></body></html>"
        ),
    }
    service = AppService(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
    service.update_settings(
        replace(service.settings, max_pages=2, max_depth=2, output_format="zip", output_subdir="archives", language="en-US")
    )
    with LocalTestServer(routes) as server:
        ticket = service.prescan(server.url("/docs/"))
        assert ticket.estimate.sample_pages == 2
        assert ticket.estimate.pages_estimated == 2
        job_id = service.start_estimate(ticket.estimate_id)
        assert job_id == ticket.estimate_id
        assert service.wait_for_job(timeout=20)
        progress = service.progress
        assert progress.status == "succeeded", progress.error
        assert progress.page_count == 2
        output_path = Path(progress.result_path)
        assert output_path.is_file() and output_path.suffix == ".zip"
        assert output_path.parent == tmp_path / "home" / "output" / "archives"
        with zipfile.ZipFile(output_path) as archive:
            names = archive.namelist()
            assert names[0] == "index.html" and len(names) == 3
            assert archive.testzip() is None
            index_text = archive.read("index.html").decode("utf-8")
            assert "Service page" in index_text
            assert "Archive index" in index_text
            for name in names[1:]:
                page_text = archive.read(name).decode("utf-8")
                assert "<script" not in page_text.lower()
                assert "Footer noise" not in page_text
        # Persisted token and runtime data stay under the portable home.
        assert (tmp_path / "home" / "data" / "settings.json").is_file()
        with pytest.raises(KeyError):
            service.start_estimate("missing-id")

    __import__("asyncio").run(api_flow_check(tmp_path, routes))


async def api_flow_check(tmp_path: Path, routes: dict) -> None:
    """Exercise auth, disable switch, extension pre-scan/confirm/status over HTTP."""

    home = tmp_path / "api-home"
    service = AppService(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
    service.update_settings(replace(service.settings, max_pages=1, max_depth=1, output_format="folder", language="zh-CN"))
    api = LocalApiServer(service, port=0)
    api.start()
    try:
        base = f"http://127.0.0.1:{api.port}"
        token = service.settings.pairing_token
        assert _request(base, "/api/v1/health", token=None)[0] == 401
        assert _request(base, "/api/v1/health", token="wrong-token")[0] == 401
        status, health = _request(base, "/api/v1/health", token=token)
        assert status == 200 and health["version"] == "0.9.1"
        with LocalTestServer({"/robots.txt": routes["/robots.txt"], "/docs/": routes["/docs/"]}) as server:
            status, payload = _request(
                base,
                "/api/v1/prescan",
                token=token,
                method="POST",
                payload={"url": server.url("/docs/")},
            )
            assert status == 200, payload
            estimate = payload["estimate"]
            assert estimate["pages_estimated"] == 1
            status, started = _request(
                base,
                "/api/v1/start",
                token=token,
                method="POST",
                payload={"estimate_id": estimate["estimate_id"]},
            )
            assert status == 200, started
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                status, state = _request(base, "/api/v1/status", token=token)
                assert status == 200
                if state["progress"]["status"] == "succeeded":
                    break
                assert state["progress"]["status"] != "failed", state
                await __import__("asyncio").sleep(0.1)
            else:
                pytest.fail("API-started job did not finish in time")
            result_path = Path(state["progress"]["result_path"])
            assert result_path.is_dir()
            assert (result_path / "index.html").is_file()
            assert result_path.is_relative_to(home / "output")
        disabled = replace(service.settings, browser_integration=False)
        service.update_settings(disabled)
        assert _request(base, "/api/v1/health", token=service.settings.pairing_token)[0] == 403
    finally:
        api.stop()


def test_service_rejects_second_job_while_running(tmp_path: Path) -> None:
    service = AppService(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
    # No real job is needed: a running progress state models the busy contract.
    service._progress = replace(service._progress, status="running")  # type: ignore[attr-defined]
    with pytest.raises(ServiceBusyError):
        service.start_estimate("anything")
