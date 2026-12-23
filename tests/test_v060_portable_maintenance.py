"""Portable test build: cleanup, transactional update, restore-defaults/clear-cache."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

from archiver.app.maintenance import prepare_home
from archiver.app.settings import APP_VERSION, Settings
from archiver.app.tasks import TaskManager
from archiver.app.webapp import WebAPI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_portable  # type: ignore  # noqa: E402


def test_prepare_home_cleans_only_residue_and_logs_before_delete(tmp_path: Path) -> None:
    home = tmp_path / "app-home"
    data = home / "data"
    output = home / "output"
    data.mkdir(parents=True)
    output.mkdir()
    (data / "settings.json").write_text('{"keep": true}', encoding="utf-8")
    (data / "tasks.json").write_text('{"tasks": []}', encoding="utf-8")
    (output / "archive.html").write_text("keep me", encoding="utf-8")
    (home / "tmp").mkdir()
    (home / "tmp" / "old.tmp").write_text("x", encoding="utf-8")
    (home / "stale.part").write_text("partial", encoding="utf-8")
    (home / "old-update.log").write_text("log", encoding="utf-8")
    cache = home / "app" / "archiver" / "__pycache__"
    cache.mkdir(parents=True)
    (cache / "x.pyc").write_bytes(b"pyc")
    remove_list = [home / "tmp", home / "stale.part", home / "old-update.log", cache]
    removed = prepare_home(home)
    assert (data / "settings.json").read_text(encoding="utf-8") == '{"keep": true}'
    assert (data / "tasks.json").exists() and (output / "archive.html").exists()
    for path in remove_list:
        assert not path.exists()
        assert str(path) in removed
    log = (data / "cleanup.log").read_text(encoding="utf-8")
    for path in remove_list:
        assert f"DELETE {path}" in log
    assert (data / "version.txt").read_text(encoding="utf-8").strip() == APP_VERSION


def _source_stage(root: Path, version_text: str) -> Path:
    source = root / "stage"
    files = {
        "StaticSiteArchiver.exe": b"NEW-EXE",
        "VERSION.txt": b"StaticSiteArchiver 0.9.1\n",
        "README.md": f"new readme {version_text}".encode(),
        "使用说明.txt": "new".encode("utf-8"),
        "DISCLAIMER.md": b"new disclaimer",
        "LICENSE": b"MIT",
        "app/StaticSiteArchiver.pyw": b"entry",
        "app/archiver/app/entry.py": b"entry",
        "runtime/python/pythonw.exe": b"pythonw",
        "runtime/python/python312.dll": b"dll",
        "extension/manifest.json": b"{}",
    }
    for name, data in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return source


def test_transactional_update_replaces_product_protects_data_and_cleans_residue(tmp_path: Path) -> None:
    source = _source_stage(tmp_path, "v1")
    target = tmp_path / "StaticSiteArchiver-v0.9.0-Test"
    target.mkdir()
    (target / "StaticSiteArchiver.exe").write_bytes(b"OLD-EXE")
    (target / "old-app-file.txt").parent.mkdir(exist_ok=True)
    (target / "app").mkdir()
    (target / "app" / "old.txt").write_text("old", encoding="utf-8")
    (target / "data").mkdir()
    (target / "data" / "settings.json").write_text('{"theme": "dark"}', encoding="utf-8")
    (target / "output").mkdir()
    (target / "output" / "user-archive.html").write_text("keep archive", encoding="utf-8")
    (target / "tmp").mkdir()
    (target / "tmp" / "junk.tmp").write_text("junk", encoding="utf-8")
    (target / "old.part").write_text("partial", encoding="utf-8")
    log_path = tmp_path / "update.log"
    code = update_portable.update(source, target, log_path)
    assert code == 0
    assert (target / "StaticSiteArchiver.exe").read_bytes() == b"NEW-EXE"
    assert (target / "runtime" / "python" / "pythonw.exe").is_file()
    assert not (target / "app" / "old.txt").exists()
    assert not (target / "tmp").exists() and not (target / "old.part").exists()
    assert (target / "data" / "settings.json").read_text(encoding="utf-8") == '{"theme": "dark"}'
    assert (target / "output" / "user-archive.html").read_text(encoding="utf-8") == "keep archive"
    assert not list(target.glob(".update-staging-*")) and not list(target.glob(".update-backup-*"))
    log = log_path.read_text(encoding="utf-8")
    assert "old product entries to replace" in log and "StaticSiteArchiver.exe" in log and "old residue entries to delete" in log and "post-update verification passed" in log
    # A second update to the same portable dir keeps working and keeps data/output.
    source2 = _source_stage(tmp_path / "second", "v2")
    assert update_portable.update(source2, target, log_path) == 0
    assert (target / "README.md").read_text(encoding="utf-8") == "new readme v2"
    assert (target / "data" / "settings.json").exists() and (target / "output" / "user-archive.html").exists()


def test_invalid_source_aborts_before_touching_target(tmp_path: Path) -> None:
    source = tmp_path / "bad-stage"
    source.mkdir()
    (source / "StaticSiteArchiver.exe").write_bytes(b"NEW")
    target = tmp_path / "StaticSiteArchiver-v0.9.0-Test"
    target.mkdir()
    (target / "data").mkdir()
    (target / "data" / "settings.json").write_text("keep", encoding="utf-8")
    try:
        update_portable.update(source, target, tmp_path / "bad.log")
    except SystemExit as exc:
        assert "incomplete" in str(exc)
    else:
        raise AssertionError("incomplete source should be rejected")
    assert (target / "data" / "settings.json").read_text(encoding="utf-8") == "keep"
    assert not list(target.glob(".update-*"))


def test_restore_defaults_and_clear_cache_keep_user_data(tmp_path: Path) -> None:
    home = tmp_path / "home"
    manager = TaskManager(home)
    manager.update_settings(
        replace(
            manager.settings,
            language="en-US", theme="dark", default_output_dir=str(tmp_path / "chosen"),
            max_pages=7, page_concurrency=3, resource_concurrency=5,
        )
    )
    (home / "cache").mkdir()
    (home / "cache" / "junk.bin").write_bytes(b"x")
    data = home / "data"
    (data / "settings.json").write_text((data / "settings.json").read_text(encoding="utf-8"), encoding="utf-8")
    (data / "tasks.json").write_text('{"version": 1, "tasks": []}', encoding="utf-8")
    api = WebAPI(manager)
    result = api.restore_default_settings()
    assert result["ok"] is True
    restored = manager.settings
    defaults = Settings()
    assert restored.language == defaults.language and restored.theme == defaults.theme
    assert restored.default_output_dir == "" and restored.max_pages == defaults.max_pages
    assert restored.page_concurrency == 1 and restored.resource_concurrency == 4
    assert (data / "tasks.json").exists()
    cleared = api.clear_cache()
    assert cleared["ok"] is True and cleared["removed"] >= 1
    assert not (home / "cache").exists()
    assert (data / "tasks.json").exists() and (data / "settings.json").exists()
    manager.close()
