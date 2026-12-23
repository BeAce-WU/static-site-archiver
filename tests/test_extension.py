"""Static contract tests for the manually loaded Manifest V3 browser extension."""

from __future__ import annotations

import json
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "extension"


def test_manifest_uses_minimal_permissions_and_local_api_only() -> None:
    manifest = json.loads((EXTENSION / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3
    assert manifest["version"] == "0.9.1"
    assert set(manifest["permissions"]) == {"activeTab", "storage"}
    assert manifest["host_permissions"] == ["http://127.0.0.1/*"]
    assert "content_scripts" not in manifest
    assert "background" not in manifest
    assert "externally_connectable" not in manifest
    action = manifest["action"]
    assert action["default_popup"] == "popup.html"
    for size in ("16", "32", "48", "128"):
        relative = action["default_icon"][size]
        file_path = EXTENSION / relative
        assert file_path.is_file()
        data = file_path.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        width, height = struct.unpack(">II", data[16:24])
        assert width == height == int(size)


def test_popup_is_external_script_offline_and_uses_pairing_header() -> None:
    popup = (EXTENSION / "popup.html").read_text(encoding="utf-8")
    script = (EXTENSION / "popup.js").read_text(encoding="utf-8")
    css = (EXTENSION / "popup.css").read_text(encoding="utf-8")
    assert '<script src="popup.js"></script>' in popup
    assert "onclick=" not in popup.lower()
    assert "http://" not in popup.replace("http://127.0.0.1:17861", "")
    assert "https://" not in popup
    assert "@import" not in css and "url(" not in css
    for endpoint in ("/api/v1/prescan", "/api/v1/start", "/api/v1/status"):
        assert endpoint in script
    assert "X-Pairing-Token" in script
    assert "chrome.tabs.query" in script
    assert "chrome.storage.local" in script
    assert "eval(" not in script and "innerHTML" not in script
    assert "http://127.0.0.1:17861" in script
    assert "https://" not in script
    assert "confirm" in script.lower() and "scan" in script.lower()
