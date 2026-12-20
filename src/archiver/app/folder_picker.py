"""Invoke the bundled Windows Explorer-style IFileOpenDialog folder helper."""

from __future__ import annotations

import subprocess
from pathlib import Path


def choose_folder(initial: str | None = None) -> str | None:
    helper = Path(__file__).resolve().with_name("FolderPicker.exe")
    if not helper.is_file():
        return None
    owner = ""
    try:
        import ctypes

        owner = str(int(ctypes.windll.user32.GetForegroundWindow() or 0))
    except Exception:
        owner = ""
    args = [str(helper), initial or "", owner]
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            timeout=600,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    choice = completed.stdout.decode("utf-8-sig", errors="replace").strip()
    return choice or None
