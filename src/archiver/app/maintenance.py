"""Portable app-directory maintenance: version marker and stale residue cleanup.

Only paths inside the application home are considered. User data (data/) and
user archives (output/) are never deleted by the startup cleanup.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from .settings import APP_VERSION


_PROTECTED_TOP = {"data", "output", "runtime", "app", "extension"}
_RESIDUE_NAMES = {"tmp", "temp", ".tmp", ".cache", "cache", "build", "dist", "__pycache__", ".pytest_cache"}
_RESIDUE_SUFFIXES = {".tmp", ".part", ".bak", ".old", ".log"}


def write_version_marker(home: Path) -> Path:
    data = Path(home) / "data"
    data.mkdir(parents=True, exist_ok=True)
    marker = data / "version.txt"
    try:
        current = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
    except OSError:
        current = ""
    if current != APP_VERSION:
        marker.write_text(APP_VERSION + "\n", encoding="utf-8", newline="\n")
    return marker


def prepare_home(home: Path) -> list[str]:
    """Write the current-version marker, then remove stale residue with a pre-delete log."""

    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    write_version_marker(home)
    candidates: list[Path] = []
    try:
        for entry in home.iterdir():
            name = entry.name
            if name.lower() in _PROTECTED_TOP:
                continue
            lower = name.lower()
            if lower in _RESIDUE_NAMES or any(lower.endswith(suffix) for suffix in _RESIDUE_SUFFIXES):
                candidates.append(entry)
        app_dir = home / "app"
        if app_dir.is_dir():
            for name in ("__pycache__", ".pytest_cache"):
                candidates.extend(app_dir.rglob(name))
        # de-duplicate nested candidates and keep deterministic order
        seen: set[str] = set()
        unique: list[Path] = []
        for path in candidates:
            key = str(path).lower()
            if key not in seen and path.exists():
                seen.add(key)
                unique.append(path)
        log = home / "data" / "cleanup.log"
        try:
            with log.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} startup cleanup candidates ({len(unique)}):\n")
                for path in unique:
                    handle.write(f"  DELETE {path}\n")
                if not unique:
                    handle.write("  (none)\n")
        except OSError:
            pass
        removed: list[str] = []
        for path in unique:
            before = path.exists()
            try:
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)
            except OSError:
                pass
            if before and not path.exists():
                removed.append(str(path))
        try:
            with log.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} removed {len(removed)} path(s)\n")
        except OSError:
            pass
        return removed
    except OSError:
        return []
