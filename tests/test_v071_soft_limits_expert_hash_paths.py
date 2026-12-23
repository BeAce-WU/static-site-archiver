"""v0.9.0 increment: soft limits, expert mode, local fingerprints and packaging robustness."""

from __future__ import annotations

import asyncio
import hashlib
import json
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

import archiver.exporting.exporter as exporter_module
import archiver.styling as styling
from archiver.app.errors import classify_error
from archiver.app.settings import Settings, SettingsError
from archiver.app.tasks import TaskManager, TaskSpec
from archiver.crawler.config import CrawlConfig
from archiver.crawler.robots import RobotsPolicy
from archiver.exporting import ArchiveExporter, ExportFormat
from archiver.fs_utils import exists as path_exists, long_path, write_checksum_manifest
from archiver.styling import AssetCollector
from tests.local_server import LocalTestServer, route
from tests.support import loopback_resolver
from tests.test_exporting import _build_sample_workspace


def test_asset_thresholds_are_soft_warnings_and_all_resources_are_kept(monkeypatch, tmp_path: Path) -> None:
    config = CrawlConfig(start_url="https://example.test/docs/", resource_concurrency=2)
    collector = AssetCollector(config)
    collector._robots = RobotsPolicy.allow_all()
    monkeypatch.setattr(styling, "SOFT_WARN_ASSET_COUNT", 2)
    monkeypatch.setattr(styling, "SOFT_WARN_ASSET_TOTAL_BYTES", 8)
    monkeypatch.setattr(styling, "SOFT_WARN_ASSET_BYTES", 4)

    async def fake_fetch(url: str, max_bytes: int | None = None):
        return b"x" * 10, "image/png"

    monkeypatch.setattr(collector, "_fetch", fake_fetch)

    async def run() -> list[str | None]:
        return [await collector._store_resource(f"https://example.test/docs/img{i}.png") for i in range(6)]

    paths = asyncio.run(run())
    assert all(paths) and len(set(paths)) == 6
    assert len(collector._files) == 6 and sum(len(v) for v in collector._files.values()) == 60
    assert any("soft warning" in warning for warning in collector.warnings)
    assert len(collector._downloaded) == 6 and not collector._failed


def test_one_asset_failure_is_logged_and_the_next_asset_succeeds(monkeypatch) -> None:
    keeper = AssetCollector(CrawlConfig(start_url="https://example.test/docs/"))
    keeper._robots = RobotsPolicy.allow_all()

    async def fake_fetch(url: str, max_bytes: int | None = None):
        if "bad" in url:
            raise OSError("injected resource failure")
        return b"good-bytes", "image/png"

    monkeypatch.setattr(keeper, "_fetch", fake_fetch)

    async def run():
        bad = await keeper._store_resource("https://example.test/docs/bad.png")
        good = await keeper._store_resource("https://example.test/docs/good.png")
        return bad, good

    bad, good = asyncio.run(run())
    assert bad is None and good is not None
    assert keeper._files[good] == b"good-bytes"
    assert any("asset failed" in warning for warning in keeper.warnings)
    assert len(keeper._failed) == 1 and len(keeper._downloaded) == 1


def test_expert_mode_default_off_requires_full_mode_and_relaxes_then_restores_limits() -> None:
    default = Settings()
    assert default.expert_mode_enabled is False and default.full_mode_enabled is False
    with pytest.raises(SettingsError):
        replace(default, expert_mode_enabled=True).validated()
    # Full mode can use low interval/engines but still normalizes ignore_robots off.
    full = replace(default, full_mode_enabled=True, crawl_engine="browser", ignore_robots=True, request_interval_seconds=0.1).validated()
    assert full.ignore_robots is False and full.crawl_engine == "browser"
    expert = replace(
        default, full_mode_enabled=True, expert_mode_enabled=True, ignore_robots=True,
        max_depth=512, max_pages=2_000_000, request_interval_seconds=0.02,
        page_concurrency=64, resource_concurrency=128,
    ).validated()
    assert expert.expert_mode_enabled is True and expert.ignore_robots is True
    assert expert.max_depth == 512 and expert.max_pages == 2_000_000
    assert expert.request_interval_seconds == 0.02
    assert expert.page_concurrency == 64 and expert.resource_concurrency == 128
    # Raw out-of-range values are still rejected; the UI clamps them when the
    # expert switch is turned off, then full/standard ceilings apply.
    with pytest.raises(SettingsError):
        replace(expert, expert_mode_enabled=False, ignore_robots=False).validated()
    full_again = replace(
        expert, expert_mode_enabled=False, ignore_robots=False,
        max_depth=256, max_pages=1_000_000, request_interval_seconds=0.05,
        page_concurrency=32, resource_concurrency=64,
    ).validated()
    assert full_again.expert_mode_enabled is False and full_again.ignore_robots is False
    assert (full_again.max_depth, full_again.max_pages) == (256, 1_000_000)
    assert (full_again.request_interval_seconds, full_again.page_concurrency, full_again.resource_concurrency) == (0.05, 32, 64)
    standard = replace(
        full_again, full_mode_enabled=False, crawl_engine="browser", request_interval_seconds=1.5,
        max_depth=32, max_pages=100_000, page_concurrency=8, resource_concurrency=16,
    ).validated()
    assert standard.crawl_engine == "static" and standard.request_interval_seconds == 1.5


def test_expert_task_gate_wide_scope_ignore_robots_and_local_log(tmp_path: Path) -> None:
    manager = TaskManager(tmp_path / "home")
    base = TaskSpec(
        start_url="https://example.test/a/start.html", output_dir=str(tmp_path / "out"),
        ignore_robots=True, expert_mode=True, request_interval_seconds=0.05,
        max_depth=100, max_pages=200_000, page_concurrency=20, resource_concurrency=40,
    )
    with pytest.raises(Exception) as excinfo:
        manager._validate_spec(base)
    assert "expert_mode_required" in str(excinfo.value) or "full_mode_required" in str(excinfo.value)
    manager.update_settings(replace(manager.settings, full_mode_enabled=True))
    with pytest.raises(Exception) as excinfo:
        manager._validate_spec(base)
    assert "expert_mode_required" in str(excinfo.value)
    manager.update_settings(replace(
        manager.settings, full_mode_enabled=True, expert_mode_enabled=True, ignore_robots=True,
        request_interval_seconds=0.05, max_depth=100, max_pages=200_000,
        page_concurrency=20, resource_concurrency=40,
    ))
    validated = manager._validate_spec(base)
    config = manager._make_config(validated)
    assert config.expert_mode is True and config.ignore_robots is True
    assert config.path_prefix == "/a"  # expert still infers branch unless explicitly relaxed
    assert config.request_interval_seconds == 0.05 and config.page_concurrency == 20 and config.resource_concurrency == 40
    record = manager.enqueue(validated, immediate=False)
    logs = "\n".join(manager.get_task(record.id).logs)
    assert "专家/自担责任模式=已开启" in logs and "忽略robots=是" in logs and "请求间隔=0.05s" in logs
    manager.close()


def test_folder_export_gets_local_checksums_manifest_and_custom_hash_compare(tmp_path: Path) -> None:
    with LocalTestServer({"/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"), "/docs/": route("<html><head><title>Local Hash</title></head><body><h1>Local Hash</h1><p>This page verifies the local artifact fingerprint of this run.</p></body></html>")}) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="local-fingerprint",
            container="folder", content_format="html", max_depth=0, max_pages=1,
        ), immediate=True)
        assert manager.wait_idle(timeout=20)
        done = manager.get_task(record.id)
        assert done.status == "completed" and done.error == ""
        assert done.hash_match is None  # no source/online hash required; completion is normal
        root = Path(done.result_path)
        checksums = root / "checksums.sha256"
        manifest = root / "manifest.json"
        assert checksums.is_file() and manifest.is_file()
        text = checksums.read_text(encoding="utf-8")
        rows = [line.split("  ", 1) for line in text.splitlines() if line and not line.startswith("#")]
        recorded = {rel: digest for digest, rel in rows}
        assert "index.html" in recorded
        for rel, digest in recorded.items():
            assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == digest
        data = json.loads(manifest.read_text(encoding="utf-8"))
        assert data["algorithm"] == "sha256" and data["kind"] == "static-site-archiver-local-artifact-fingerprint"
        assert any(item["path"] == "index.html" for item in data["files"])
        # Custom expected value mismatch only warns/logs; it never deletes the output or blocks completion.
        wrong = "0" * 64
        result = manager.verify_task_hash(done.id, wrong)
        assert result["ok"] is True and result["match"] is False
        assert Path(done.result_path).exists() and manager.get_task(done.id).status == "completed"
        manager.verify_task_hash(done.id, done.sha256)
        assert manager.get_task(done.id).hash_match is True
        logs = "\n".join(manager.get_task(done.id).logs)
        assert "本地产物指纹" in logs and "SHA-256 不一致" in logs
        manager.close()


def test_long_output_path_unicode_names_and_manifest_unicode_percent(tmp_path: Path) -> None:
    plan, cleaned = _build_sample_workspace()
    deep_root = tmp_path / ("a" * 100) / ("b" * 100) / ("c" * 80)
    assert len(str(deep_root)) > 260
    long_path(deep_root).mkdir(parents=True, exist_ok=True)
    exporter = ArchiveExporter(output_root=deep_root)
    result = exporter.export(plan, cleaned, format=ExportFormat.FOLDER, output_name="资料-100%-café", unicode_name=True)
    assert path_exists(result.path)
    assert path_exists(result.path / "checksums.sha256")
    assert path_exists(result.path / "manifest.json")
    assert "资料-100%-café" in result.archive_name
    # Manifest supports Unicode, percent signs, spaces and very long member names.
    manual = tmp_path / "manifest-unicode"
    manual.mkdir()
    names = ["资料 100% café.txt", "very-" + ("x" * 180) + ".dat"]
    for index, name in enumerate(names):
        long_path(manual / name).write_bytes(f"payload-{index}".encode())
    checksum_path, manifest_path = write_checksum_manifest(manual)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    listed = {item["path"]: item for item in manifest["files"]}
    assert set(listed) == set(names)
    for name, item in listed.items():
        assert item["sha256"] == hashlib.sha256(long_path(manual / name).read_bytes()).hexdigest()
        assert str(item["size"]) == str(long_path(manual / name).stat().st_size)
    assert checksum_path.is_file()


def test_zip_failure_can_retain_staging_for_diagnosis_without_publishing(tmp_path: Path, monkeypatch) -> None:
    plan, cleaned = _build_sample_workspace()
    exporter = ArchiveExporter(workspace_root=tmp_path)
    monkeypatch.setattr(exporter_module, "write_verified_zip", lambda *a, **k: (_ for _ in ()).throw(OSError("zip_error: injected stream failure")))
    with pytest.raises(OSError) as excinfo:
        exporter.export(plan, cleaned, format=ExportFormat.ZIP, output_name="retain-staging", preserve_staging_on_error=True)
    staging_path = getattr(excinfo.value, "staging_path", "")
    assert staging_path and Path(staging_path).is_dir()
    assert not (tmp_path / "output" / "retain-staging.zip").exists()
    assert not (tmp_path / "output" / "retain-staging").exists()


def test_many_css_and_images_over_old_count_limit_complete_with_manifest(tmp_path: Path) -> None:
    images = 260
    css_count = 6
    tags = "".join(f'<img src="img{i}.png" alt="picture {i}">' for i in range(images))
    links = "".join(f'<link rel="stylesheet" href="s{i}.css">' for i in range(css_count))
    page = f"<html><head><title>Many resources</title>{links}</head><body><article><h1>Many resources</h1><p>This page references more than the old 256-resource soft threshold and still packs every needed asset.</p>{tags}</article></body></html>"
    routes = {
        "/robots.txt": route("User-agent: *\nAllow: /\n", content_type="text/plain"),
        "/docs/": route(page),
    }
    tiny_png = b"\x89PNG\r\n\x1a\n" + b"x" * 64
    for i in range(images):
        routes[f"/docs/img{i}.png"] = route(tiny_png, content_type="image/png")
    for i in range(css_count):
        routes[f"/docs/s{i}.css"] = route(f"body {{ background: url(img{i}.png); }}", content_type="text/css")
    with LocalTestServer(routes) as server:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True, resolver=loopback_resolver)
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.1, page_concurrency=1, resource_concurrency=16))
        record = manager.enqueue(TaskSpec(
            start_url=server.url("/docs/"), output_dir=str(tmp_path / "out"), name="many-assets",
            container="folder", content_format="html", preserve_style=True,
            max_depth=0, max_pages=1, request_interval_seconds=0.1, resource_concurrency=16,
        ), immediate=True)
        assert manager.wait_idle(timeout=90)
        done = manager.get_task(record.id)
        assert done.status == "completed", (done.error, done.asset_failed[:3])
        assert len(done.asset_downloaded) >= images + css_count
        assert not done.asset_failed
        root = Path(done.result_path)
        asset_files = [p for p in (root / "assets").iterdir() if p.is_file()]
        assert len(asset_files) >= images + css_count
        assert (root / "checksums.sha256").is_file() and (root / "manifest.json").is_file()
        assert done.hash_match is None and len(done.sha256) == 64
        manager.close()


def test_packaging_error_classification_and_docs_wording() -> None:
    assert classify_error("disk_full: insufficient free space") == "disk_full"
    assert classify_error("WinError 206 filename or extension is too long") == "path_too_long"
    assert classify_error("PermissionError: access is denied") == "permission_denied"
    assert classify_error("BadZipFile: zip_error injected") == "zip_error"
    assert classify_error("MemoryError: out of memory") == "out_of_memory"
    assert classify_error("packaging_failed: OSError") == "packaging_failed"
    assert classify_error("expert_mode_required") == "expert_mode_required"
    assert classify_error("429 too many requests") == "rate_limited"
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    usage = (root / "使用说明.txt").read_text(encoding="utf-8")
    disclaimer = (root / "DISCLAIMER.md").read_text(encoding="utf-8")
    for text in (readme, usage):
        for needle in ("专家", "软", "本地产物", "自定义"):
            assert needle in text, (needle, text[:20])
    assert "本地产物" in disclaimer or "本地产物指纹" in disclaimer or "本地" in disclaimer
    assert "自担" in readme and "自担" in usage


def test_v071_ui_contract_has_expert_confirm_retry_and_local_hash_wording() -> None:
    root = Path(__file__).resolve().parents[1]
    html = (root / "src/archiver/app/webui/index.html").read_text(encoding="utf-8")
    app = (root / "src/archiver/app/webui/app.js").read_text(encoding="utf-8")
    extra = (root / "src/archiver/app/webui/i18n-extra.js").read_text(encoding="utf-8")
    for control in ("setExpertMode", "expertConfirmModal", "expertConfirmCheck", "expertConfirmOk"):
        assert f'id="{control}"' in html, control
    assert "confirmExpertMode" in app and "setExpertMode" in app and "actions.retry" in app
    assert "details.assetsSummary" in app and "hash.localNote" in app
    for key in ("expertConfirm.risk1", "expertConfirm.check", "settings.expertMode", "error.packaging_failed", "hash.localNote", "actions.retry"):
        assert key in extra, key
