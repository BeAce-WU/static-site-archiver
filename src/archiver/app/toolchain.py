"""Built-in and optional external toolchain discovery for portable builds."""

from __future__ import annotations

import importlib.metadata
import platform
import sys
from functools import lru_cache

from .engines import detect_engine_paths


BUNDLED_PACKAGES = (
    "httpx", "protego", "trafilatura", "lxml", "certifi", "anyio", "httpcore", "h11",
    "idna", "charset-normalizer", "courlan", "htmldate", "dateparser", "python-dateutil",
    "tzlocal", "regex", "urllib3", "pytz", "tzdata",
)
UI_PACKAGES = ("pywebview", "pythonnet", "clr-loader", "bottle", "proxy-tools", "cffi", "pycparser")


def _version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None
    except Exception:
        return None


@lru_cache(maxsize=1)
def toolchain_status() -> dict:
    """Return reproducible built-in component versions and optional engine availability."""

    paths = detect_engine_paths()
    packages = {name: _version(name) for name in BUNDLED_PACKAGES}
    ui_packages = {name: _version(name) for name in UI_PACKAGES}
    external = [
        {
            "name": "wget", "purpose": "外部镜像引擎（满血/实验或专家模式，可选）", "license": "GPL",
            "bundled": False, "available": bool(paths.get("wget")), "path": paths.get("wget", ""),
            "install_hint": "请自行从 GNU wget 官方渠道或系统包管理器安装，并在设置中填写/检测 wget exe；本软件不捆绑或下载该二进制。",
        },
        {
            "name": "httrack", "purpose": "外部镜像引擎（满血/实验或专家模式，可选）", "license": "GPL",
            "bundled": False, "available": bool(paths.get("httrack")), "path": paths.get("httrack", ""),
            "install_hint": "请自行从 HTTrack 官方渠道或系统包管理器安装，并在设置中填写/检测 HTTrack exe；本软件不捆绑或下载该二进制。",
        },
        {
            "name": "edge", "purpose": "公开页 JS 渲染（满血/实验或专家模式，可选）", "license": "Microsoft 专有许可",
            "bundled": False, "available": bool(paths.get("edge")), "path": paths.get("edge", ""),
            "install_hint": "请安装官方 Microsoft Edge，或手动指定已安装 msedge.exe；不随软件分发浏览器二进制。",
        },
        {
            "name": "chrome", "purpose": "公开页 JS 渲染（满血/实验或专家模式，可选）", "license": "Google 专有许可",
            "bundled": False, "available": bool(paths.get("chrome")), "path": paths.get("chrome", ""),
            "install_hint": "请安装官方 Google Chrome，或手动指定已安装 chrome.exe；不随软件分发浏览器二进制。",
        },
    ]
    missing_bundled = [name for name in BUNDLED_PACKAGES if packages.get(name) is None]
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "bundled_packages": packages,
        "bundled_ui_packages": ui_packages,
        "bundled_ready": not missing_bundled,
        "missing_bundled": missing_bundled,
        "requirements_lock": "requirements.lock（Python 依赖版本+哈希锁定）；便携 runtime 自带 Python 与依赖",
        "external_engines": external,
        "note": "内置静态引擎默认可用；外部 wget/HTTrack/Edge/Chrome 缺失只影响相应对应实验/专家功能，会给出明确提示并降级，不崩溃。",
    }
