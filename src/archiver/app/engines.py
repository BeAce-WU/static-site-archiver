"""Optional external engine and browser path detection/command builders.

No external binary is bundled or downloaded. Users point the app at tools they
already installed and are responsible for their licenses (wget/HTTrack GPL,
Edge/Chrome proprietary, etc.).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def _first_file(candidates: list[Path]) -> str:
    for candidate in candidates:
        try:
            if candidate.is_file():
                return str(candidate.resolve())
        except OSError:
            continue
    return ""


def detect_engine_paths() -> dict[str, str]:
    """Best-effort detection via PATH/common install roots; never writes anything."""

    program_files = [os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")]
    local = os.environ.get("LOCALAPPDATA", "")
    edge: list[Path] = []
    chrome: list[Path] = []
    for root in program_files:
        if not root:
            continue
        edge.append(Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
        chrome.append(Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe")
    if local:
        edge.append(Path(local) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
        chrome.append(Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe")
    return {
        "wget": shutil.which("wget") or shutil.which("wget.exe") or "",
        "httrack": shutil.which("httrack") or shutil.which("httrack.exe") or "",
        "edge": _first_file(edge),
        "chrome": _first_file(chrome),
    }


def resolve_exe(kind: str, explicit: str = "") -> str:
    explicit = (explicit or "").strip().strip('"')
    if explicit:
        path = Path(explicit).expanduser()
        if path.is_file():
            return str(path.resolve())
        return ""

    detected = detect_engine_paths()
    if kind in {"wget", "httrack"}:
        return detected.get(kind, "")
    if kind in {"edge", "chrome", "browser"}:
        return detected.get("edge") or detected.get("chrome") or ""
    return ""


def validate_exe(path: str) -> bool:
    text = (path or "").strip().strip('"')
    if not text:
        return False
    try:
        return Path(text).expanduser().is_file()
    except OSError:
        return False


def build_external_command(
    *,
    engine: str,
    exe_path: str,
    start_url: str,
    output_dir: Path,
    max_depth: int,
    max_pages: int,
    interval: float,
    ignore_robots: bool,
) -> list[str]:
    """Build an argument-vector (never a shell string) for wget or HTTrack."""

    exe = exe_path.strip().strip('"')
    depth = max(0, int(max_depth))
    pages = max(1, int(max_pages))
    wait = max(0.1, float(interval))
    if engine == "httrack":
        args = [exe, start_url, "-O", str(output_dir), f"-r{depth}", f"--max-files={pages}"]
        if ignore_robots:
            args.append("--robots=0")
        return args
    args = [
        exe,
        "--mirror",
        "--convert-links",
        "--page-requisites",
        "--no-parent",
        "--level=" + str(depth),
        "--wait=" + str(wait),
        "--tries=2",
        "--timeout=15",
                "--user-agent=StaticSiteArchiver/0.9.1",
        "--directory-prefix=" + str(output_dir),
    ]
    if ignore_robots:
        args.extend(["--execute", "robots=off"])
    else:
        args.extend(["--execute", "robots=on"])
    args.append(start_url)
    return args
