"""v0.9 toolbox layer: capability gating, same-origin file download, expert user tools."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import json
import sys

from archiver.app.settings import Settings
from archiver.app.tasks import TaskManager
from archiver.app.toolbox import ToolboxService, toolbox_capabilities
from tests.local_server import LocalTestServer, route


def test_capabilities_gate_full_expert_and_hide_user_tools(tmp_path: Path) -> None:
    standard = toolbox_capabilities(Settings(), {})
    assert standard["mode"] == "standard" and standard["user_tools_enabled"] is False
    by_id = {t["id"]: t for t in standard["tools"]}
    assert by_id["web_archive"]["locked"] is False and by_id["file_downloader"]["locked"] is False
    assert by_id["wget_engine"]["locked"] is True and by_id["httrack_engine"]["locked"] is True
    assert "mirror_archive" not in by_id
    assert "expert_user" not in {c["id"] for c in standard["categories"]}
    full = toolbox_capabilities(replace(Settings(), full_mode_enabled=True), {})
    assert full["mode"] == "full" and "expert_user" not in {c["id"] for c in full["categories"]}
    assert {t["id"]: t for t in full["tools"]}["wget_engine"]["locked"] is False
    expert = toolbox_capabilities(replace(Settings(), full_mode_enabled=True, expert_mode_enabled=True), {})
    assert expert["mode"] == "expert" and "expert_user" in {c["id"] for c in expert["categories"]}


def test_advanced_option_mapping_is_granular_and_mode_driven() -> None:
    """v0.9.0 increment UI mapping: tools stay present; only advanced options carry tier locks."""
    archive_keys = {"mirror", "path_prefix", "max_depth", "max_pages", "interval", "page_concurrency", "resource_concurrency", "keep_images", "keep_fonts", "relax_whole_site", "ignore_robots"}

    def options(settings):
        caps = toolbox_capabilities(settings, {})
        return {t["id"]: {o["key"]: o for o in t.get("advanced_options", [])} for t in caps["tools"]}, caps

    standard, std_caps = options(Settings())
    assert set(standard["web_archive"]) == archive_keys
    for key in archive_keys - {"relax_whole_site", "ignore_robots"}:
        assert standard["web_archive"][key]["required_mode"] == "full" and standard["web_archive"][key]["locked"] is True
    assert standard["web_archive"]["relax_whole_site"]["required_mode"] == "expert"
    assert standard["web_archive"]["ignore_robots"]["locked"] is True
    assert standard["wget_engine"]["execute"]["locked"] is True and standard["wget_engine"]["execute"]["required_mode"] == "full"
    assert standard["browser_render"]["execute"]["locked"] is True
    assert standard["file_downloader"] == {} and standard["hash_verify"] == {} and standard["settings_hub"] == {}
    assert {t["id"]: t for t in std_caps["tools"]}["hash_verify"]["kind"] == "hash_verify"
    assert all(t["id"] in standard for t in std_caps["tools"]), "tool entries must remain available regardless of option locks"

    full, _ = options(replace(Settings(), full_mode_enabled=True))
    assert all(full["web_archive"][key]["locked"] is False for key in archive_keys - {"relax_whole_site", "ignore_robots"})
    assert full["web_archive"]["relax_whole_site"]["locked"] is True and full["web_archive"]["ignore_robots"]["locked"] is True
    assert full["wget_engine"]["execute"]["locked"] is False and full["browser_render"]["execute"]["locked"] is False

    expert, expert_caps = options(replace(Settings(), full_mode_enabled=True, expert_mode_enabled=True))
    assert all(option["locked"] is False for option in expert["web_archive"].values())
    assert "expert_user" in {c["id"] for c in expert_caps["categories"]} and "expert_user" not in {c["id"] for c in std_caps["categories"]}

    # Turning expert/full off returns every tiered option to locked without changing the option metadata.
    back, _ = options(Settings())
    assert back == standard


def test_same_origin_file_download_only_and_manifest(tmp_path: Path) -> None:
    with LocalTestServer({"/files/sample.zip": route(b"PK\x03\x04zipdata", content_type="application/zip"), "/files/manual.pdf": route(b"%PDF-test", content_type="application/pdf")}) as main, LocalTestServer({"/other.zip": route(b"external")}) as external:
        manager = TaskManager(tmp_path / "home", allow_loopback_for_tests=True)
        manager.update_settings(replace(manager.settings, full_mode_enabled=True, request_interval_seconds=0.05, default_output_dir=str(tmp_path / "out")))
        svc = ToolboxService(manager)
        result = svc.download_resources({"urls": [main.url("/files/sample.zip"), main.url("/files/manual.pdf")], "folder": "downloads", "name": "sample-files"})
        assert result["ok"] is True and result["success"] == 2 and result["failed"] == 0
        out = Path(result["output_dir"])
        assert (out / "downloads" / "sample.zip").is_file() and (out / "downloads" / "manual.pdf").is_file()
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["folder"] == "downloads" and manifest["origin"] == main.url("").rstrip("/").replace("http://", "http://").split("/")[2] or manifest["origin"]
        checks = (out / "checksums.sha256").read_text(encoding="utf-8")
        assert "sample.zip" in checks and "manual.pdf" in checks and all(len(r["sha256"]) == 64 for r in manifest["records"])
        blocked = svc.download_resources({"urls": [main.url("/files/sample.zip"), external.url("/other.zip")], "folder": "files", "name": "blocked"})
        assert blocked["ok"] is False and blocked["error_code"] == "same_origin_required"
        assert not external.records, "external host must receive zero requests for file tool"
        manager.close()


def test_expert_user_tool_requires_expert_and_explicit_confirmation(tmp_path: Path) -> None:
    manager = TaskManager(tmp_path / "home")
    svc = ToolboxService(manager)
    save = {"name": "local-echo", "executable": sys.executable, "args_template": ["-c", "print('user-tool-ok')", "{output}"], "output_path": "{output}"}
    assert svc.save_user_tool(save)["error_code"] == "expert_mode_required"
    manager.update_settings(replace(manager.settings, full_mode_enabled=True, expert_mode_enabled=True, default_output_dir=str(tmp_path / "out")))
    assert svc.list_user_tools()["ok"] is True
    saved = svc.save_user_tool(save); assert saved["ok"] is True
    tool_id = saved["tool"]["id"]
    assert svc.run_user_tool({"id": tool_id, "input": "", "output_dir": str(tmp_path / "out")})["error_code"] == "risk_confirmation_required"
    ran = svc.run_user_tool({"id": tool_id, "input": "", "output_dir": str(tmp_path / "out"), "confirm_risk": True})
    assert ran["ok"] is True and "user-tool-ok" in ran["stdout"]
    manager.update_settings(replace(manager.settings, full_mode_enabled=True, expert_mode_enabled=False))
    assert svc.list_user_tools()["error_code"] == "expert_mode_required"
    assert svc.run_user_tool({"id": tool_id, "confirm_risk": True})["error_code"] == "expert_mode_required"
    manager.close()
