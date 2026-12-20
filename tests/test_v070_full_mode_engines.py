"""v0.7.0 full/experimental mode: gate, external engines, browser renderer, errors, docs."""

from __future__ import annotations

import io
import time
from dataclasses import replace
from pathlib import Path

import pytest

from archiver.app import tasks as tasks_module
from archiver.app.errors import classify_error
from archiver.app.engines import build_external_command, detect_engine_paths, resolve_exe, validate_exe
from archiver.app.settings import APP_VERSION, Settings
from archiver.app.tasks import TaskManager, TaskSpec
from archiver.app.webapp import WebAPI
from archiver.browser_transport import BrowserTransport
from archiver.crawler.config import CrawlConfig
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver


def _full_manager(home: Path, **changes) -> TaskManager:
    manager = TaskManager(home, allow_loopback_for_tests=True, resolver=loopback_resolver)
    base = replace(manager.settings, full_mode_enabled=True)
    manager.update_settings(replace(base, **changes))
    return manager


def test_settings_gate_and_high_risk_choice_logging(tmp_path: Path) -> None:
    manager = TaskManager(tmp_path / "home")
    default = manager.settings
    assert default.full_mode_enabled is False and default.crawl_engine == "static"
    # Non-static engine / ignore robots / low interval require explicit full mode.
    spec = TaskSpec(
        start_url="https://example.test/docs/", output_dir=str(tmp_path / "out"),
        crawl_engine="browser", browser_path="C:/fake/chrome.exe", ignore_robots=True,
        request_interval_seconds=0.5,
    )
    with pytest.raises(Exception) as excinfo:
        manager._validate_spec(spec)
    assert "full_mode_required" in str(excinfo.value)
    # Validated settings normalize experimental fields back to safe defaults when full mode is off.
    normalized = replace(default, crawl_engine="browser", ignore_robots=True, request_interval_seconds=1.5).validated()
    assert normalized.crawl_engine == "static" and normalized.ignore_robots is False
    # Full mode explicitly allows low interval, ignore robots and higher concurrency, and logs the choices.
    fake = tmp_path / "fake-browser.exe"
    fake.write_bytes(b"dummy")
    manager.update_settings(replace(
        manager.settings, full_mode_enabled=True, crawl_engine="browser", browser_path=str(fake),
        ignore_robots=True, request_interval_seconds=0.5, page_concurrency=2, resource_concurrency=5,
    ))
    config = manager._make_config(spec)
    assert config.ignore_robots is True and config.allow_low_interval is True and config.request_interval_seconds == 0.5
    record = manager.enqueue(spec, immediate=False)
    logs = "\n".join(manager.get_task(record.id).logs)
    assert "满血/实验模式用户选项" in logs and "忽略robots=是" in logs and "请求间隔=0.5s" in logs
    manager.close()


def test_engine_detection_and_parameterized_external_commands(tmp_path: Path) -> None:
    detected = detect_engine_paths()
    assert set(detected) == {"wget", "httrack", "edge", "chrome"}
    fake = tmp_path / "wget.exe"
    fake.write_bytes(b"x")
    assert validate_exe(str(fake)) is True and validate_exe(str(tmp_path / "missing.exe")) is False
    assert resolve_exe("wget", str(fake)) == str(fake.resolve())
    out = tmp_path / "mirror"
    cmd = build_external_command(
        engine="wget", exe_path=str(fake), start_url="https://example.test/docs/", output_dir=out,
        max_depth=1, max_pages=7, interval=1.5, ignore_robots=True,
    )
    joined = " ".join(cmd)
    assert cmd[0] == str(fake) and "--mirror" in cmd and "--page-requisites" in cmd
    assert "--directory-prefix=" + str(out) in cmd and "--execute robots=off" in joined
    assert "https://example.test/docs/" in cmd
    cmd2 = build_external_command(
        engine="httrack", exe_path="httrack.exe", start_url="https://example.test/docs/", output_dir=out,
        max_depth=2, max_pages=9, interval=1.5, ignore_robots=False,
    )
    assert "-O" in cmd2 and str(out) in cmd2 and "-r2" in cmd2 and "--robots=0" not in cmd2


class _FakeExternalProcess:
    capture = []
    mode = "mirror"

    def __init__(self, command, **kwargs):
        type(self).capture.append(list(command))
        self.command = list(command)
        self.returncode = 0
        self.stdout = io.StringIO("fake engine output line\n")
        target = ""
        for index, arg in enumerate(self.command):
            if arg.startswith("--directory-prefix="):
                target = arg.split("=", 1)[1]
            elif arg == "-O" and index + 1 < len(self.command):
                target = self.command[index + 1]
        root = Path(target)
        root.mkdir(parents=True, exist_ok=True)
        (root / "docs").mkdir(exist_ok=True)
        (root / "docs" / "index.html").write_text(
            "<html><head><title>External Template</title></head><body><h1>Raw Mirror Title</h1>"
            "<p>This raw mirror page has enough prose for the existing reader cleaner to process it cleanly and keep the meaning.</p>"
            "<pre><code>print('mirror')</code></pre><table><tr><td>A</td><td>B</td></tr></table></body></html>",
            encoding="utf-8",
        )
        (root / "docs" / "second.html").write_text("<html><body><h1>Second Raw</h1><p>Another original paragraph inside the external mirror for packaging.</p></body></html>", encoding="utf-8")
        (root / "asset.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 20)

    def poll(self):
        return self.returncode

    def terminate(self):
        self.returncode = -15

    def wait(self):
        return self.returncode


def test_external_engine_mirror_and_process_modes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(tasks_module.subprocess, "Popen", _FakeExternalProcess)
    fake_exe = tmp_path / "wget.exe"
    fake_exe.write_bytes(b"dummy")
    with LocalTestServer({"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/docs/": route("<h1>x</h1>")}) as server:
        manager = _full_manager(
            tmp_path / "home", crawl_engine="external", external_engine="wget",
            external_engine_path=str(fake_exe), external_output_mode="mirror",
        )
        # Mirror-only mode keeps raw folder and hashes every file.
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "mirror-out"), name="ext-mirror",
            container="folder", crawl_engine="external", external_engine="wget",
            external_engine_path=str(fake_exe), external_output_mode="mirror", max_depth=1, max_pages=4,
        ), immediate=True)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        assert Path(done.result_path).is_dir() and (Path(done.result_path) / "docs" / "index.html").is_file()
        assert done.file_hashes and any(name.endswith("asset.png") for name, _s, _h in done.file_hashes)
        assert len(done.sha256) == 64
        assert "--execute" in _FakeExternalProcess.capture[-1]
        assert any("满血/实验模式用户选项" in line for line in done.logs)
        # Process mode feeds mirrored HTML through existing cleaning / packaging / hashing pipeline.
        record2 = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "process-out"), name="ext-process",
            container="folder", content_format="html", crawl_engine="external", external_engine="wget",
            external_engine_path=str(fake_exe), external_output_mode="process", max_depth=1, max_pages=4,
        ), immediate=True)
        assert manager.wait_idle(timeout=25)
        done2 = manager.get_task(record2.id)
        assert done2.status == "completed", done2.error
        out2 = Path(done2.result_path)
        assert (out2 / "index.html").is_file()
        html_text = "\n".join(p.read_text(encoding="utf-8") for p in out2.rglob("*.html"))
        assert "This raw mirror page has enough prose" in html_text and "print('mirror')" in html_text
        assert done2.file_hashes and all(len(h) == 64 for _n, _s, h in done2.file_hashes)
        assert any("继续清洗/打包/哈希完成" in line for line in done2.logs)
        manager.close()


def test_browser_engine_headless_transport_integration(tmp_path: Path, monkeypatch) -> None:
    rendered_html = b"<html><head><title>Rendered Page</title></head><body><h1>Rendered JS Page</h1><p>This page was produced by the configured local headless browser transport for the public URL.</p></body></html>"
    captured = []

    class FakeBrowserProcess:
        returncode = 0
        async def communicate(self):
            return (rendered_html, b"")
        def kill(self):
            self.returncode = -9
        async def wait(self):
            return self.returncode

    async def fake_create_subprocess_exec(*args, **kwargs):
        captured.append(list(args))
        return FakeBrowserProcess()

    monkeypatch.setattr("archiver.browser_transport.asyncio.create_subprocess_exec", fake_create_subprocess_exec)
    fake_browser = tmp_path / "msedge.exe"
    fake_browser.write_bytes(b"dummy")
    with LocalTestServer({"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/docs/": route("<p>static</p>")}) as server:
        manager = _full_manager(
            tmp_path / "home", crawl_engine="browser", browser_path=str(fake_browser),
            page_concurrency=1, resource_concurrency=4,
        )
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "browser-out"), name="browser-render",
            container="folder", content_format="html", crawl_engine="browser", browser_path=str(fake_browser),
            max_depth=0, max_pages=1,
        ), immediate=True)
        assert manager.wait_idle(timeout=25)
        done = manager.get_task(record.id)
        assert done.status == "completed", done.error
        html_text = "\n".join(p.read_text(encoding="utf-8") for p in Path(done.result_path).rglob("*.html"))
        assert "Rendered JS Page" in html_text
        assert captured and "--headless=new" in captured[0] and "--dump-dom" in captured[0]
        assert any(arg.startswith("--user-data-dir=") for arg in captured[0])
        assert any("满血/实验模式用户选项" in line for line in done.logs)
        manager.close()


def test_error_classification_and_webapi_invalid_url_code(tmp_path: Path) -> None:
    assert classify_error("private address is not allowed") == "private_address"
    assert classify_error("getaddrinfo failed") == "dns"
    assert classify_error("timed out waiting") == "timeout"
    assert classify_error("SSL certificate verify failed") == "tls"
    assert classify_error("robots.txt disallowed") == "robots_denied"
    assert classify_error("429 too many requests") == "rate_limited"
    assert classify_error("403 forbidden") == "forbidden"
    assert classify_error("non_html content") == "non_html"
    assert classify_error("redirect out of scope") == "redirect_out_of_scope"
    assert classify_error("captcha challenge") == "captcha_waf"
    assert classify_error("login paywall required") == "login_paywall"
    assert classify_error("browser_missing") == "browser_missing"
    assert classify_error("external_engine_path_required") == "external_missing"
    manager = TaskManager(tmp_path / "home")
    api = WebAPI(manager)
    result = api.start_prescan({"url": "ftp://example.test/x", "output_dir": str(tmp_path / "out")})
    assert result["ok"] is False and result.get("error_code") in {"invalid_url", "generic"}
    manager.close()


def test_v070_version_docs_ui_help_and_disclaimer_updated() -> None:
    root = Path(__file__).resolve().parents[1]
    assert APP_VERSION == "0.7.0"
    readme = (root / "README.md").read_text(encoding="utf-8")
    for needle in ("v0.7.0", "标准静态模式", "满血 / 实验模式", "wget", "HTTrack", "SingleFile", "GPL", "AGPL", "robots", "1.5", "扩展"):
        assert needle in readme, needle
    usage = (root / "使用说明.txt").read_text(encoding="utf-8")
    for needle in ("v0.7.0", "满血", "wget", "HTTrack", "Edge", "Chrome", "许可证", "系统标准下载目录"):
        assert needle in usage, needle
    disclaimer = (root / "DISCLAIMER.md").read_text(encoding="utf-8")
    for needle in ("标准静态模式", "满血", "验证码", "付费墙", "DRM", "自行承担", "不提供任何抓取内容"):
        assert needle in disclaimer, needle
    html = (root / "src/archiver/app/webui/index.html").read_text(encoding="utf-8")
    for control in ("setFullMode", "setCrawlEngine", "setExternalPath", "setBrowserPath", "setIgnoreRobots", "keepImages", "keepFonts"):
        assert f'id="{control}"' in html, control
    extra = (root / "src/archiver/app/webui/i18n-extra.js").read_text(encoding="utf-8")
    for code in ("zh-CN", "zh-TW", "en-US", "ja-JP", "ko-KR", "fr-FR", "de-DE", "es-ES", "ru-RU"):
        assert f'"{code}"' in extra
    for key in ("confirm.fullMode", "settings.fullModeRisk", "error.private_address", "error.tls", "error.captcha_waf", "error.login_paywall"):
        assert key in extra
