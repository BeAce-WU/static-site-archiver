"""Executable entry point for the StaticSiteArchiver v0.6 WebView2 UI."""

from __future__ import annotations

import argparse
import ctypes
import sys
from pathlib import Path

from .settings import APP_NAME
from .maintenance import prepare_home
from .webapp import run


def resolve_home() -> Path:
    executable = Path(sys.executable).resolve()
    if executable.parent.name.lower() == "python" and executable.parent.parent.name.lower() == "runtime":
        return executable.parents[2]
    return Path(__file__).resolve().parents[3]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--home", default=None)
    parser.add_argument("--smoke-test", action="store_true")
    arguments, _ = parser.parse_known_args(argv)
    home = Path(arguments.home).resolve() if arguments.home else resolve_home()
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\StaticSiteArchiver.SingleInstance")
    if ctypes.get_last_error() == 183 and not arguments.smoke_test:
        ctypes.windll.user32.MessageBoxW(None, "StaticSiteArchiver is already running. Use its tray icon.", APP_NAME, 0x40)
        if mutex:
            ctypes.windll.kernel32.CloseHandle(mutex)
        return 0
    try:
        try:
            prepare_home(home)
        except Exception:
            pass
        return run(home, smoke_test=arguments.smoke_test)
    except Exception as exc:
        try:
            data = home / "data"
            data.mkdir(parents=True, exist_ok=True)
            (data / "startup-error.log").write_text(f"{type(exc).__name__}: {exc}\n", encoding="utf-8")
        except Exception:
            pass
        if not arguments.smoke_test:
            ctypes.windll.user32.MessageBoxW(None, "Unable to start StaticSiteArchiver. See data/startup-error.log.", APP_NAME, 0x10)
        return 1
    finally:
        if mutex:
            ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    raise SystemExit(main())
