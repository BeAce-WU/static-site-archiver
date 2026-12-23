"""Portable application paths and validated, atomically persisted settings."""

from __future__ import annotations

import json
import os
import re
import secrets
from dataclasses import asdict, dataclass, replace
from pathlib import Path


APP_NAME = "StaticSiteArchiver"
APP_VERSION = "0.9.1"
_LANGUAGES = {"zh-CN", "zh-TW", "en-US", "ja-JP", "ko-KR", "fr-FR", "de-DE", "es-ES", "ru-RU"}
_FORMATS = {"zip", "folder"}
_THEMES = {"default", "light", "dark", "starry"}
_CONTENT_FORMATS = {"html", "txt", "markdown", "json"}
_SUBDIR_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class SettingsError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class AppPaths:
    root: Path

    @property
    def data_dir(self) -> Path:
        return self.root / "data"

    @property
    def output_root(self) -> Path:
        return self.root / "output"

    @property
    def settings_file(self) -> Path:
        return self.data_dir / "settings.json"


@dataclass(frozen=True, slots=True)
class Settings:
    language: str = "zh-CN"
    max_depth: int = 32
    max_pages: int = 100
    request_interval_seconds: float = 1.5
    page_concurrency: int = 1
    resource_concurrency: int = 4
    output_format: str = "zip"
    output_subdir: str = "archives"
    browser_integration: bool = True
    browser_port: int = 17861
    pairing_token: str = ""
    theme: str = "default"
    default_output_dir: str = ""
    close_to_tray: bool = True
    autostart: bool = False
    preserve_style: bool = True
    default_content_format: str = "html"
    sidebar_position: str = "left"
    pagination_enabled: bool = False
    pagination_size: int = 20
    dynamic_background: bool = True
    holiday_accent: bool = False
    reduce_motion: bool = False
    auto_scan_after_add: bool = False
    full_mode_enabled: bool = False
    expert_mode_enabled: bool = False
    crawl_engine: str = "static"
    external_engine: str = "wget"
    external_engine_path: str = ""
    external_output_mode: str = "process"
    browser_path: str = ""
    ignore_robots: bool = False
    keep_images: bool = True
    keep_fonts: bool = True

    def validated(self) -> Settings:
        if self.language not in _LANGUAGES:
            raise SettingsError("language must be zh-CN or en-US")
        if not isinstance(self.full_mode_enabled, bool) or not isinstance(self.expert_mode_enabled, bool):
            raise SettingsError("full_mode_enabled and expert_mode_enabled must be booleans")
        if self.expert_mode_enabled and not self.full_mode_enabled:
            raise SettingsError("expert_mode_requires_full_mode")
        if self.expert_mode_enabled:
            max_depth_limit, max_pages_limit = 512, 2_000_000
            page_concurrency_limit, resource_concurrency_limit = 64, 128
            minimum_interval = 0.02
        elif self.full_mode_enabled:
            max_depth_limit, max_pages_limit = 256, 1_000_000
            page_concurrency_limit, resource_concurrency_limit = 32, 64
            minimum_interval = 0.05
        else:
            max_depth_limit, max_pages_limit = 32, 100_000
            page_concurrency_limit, resource_concurrency_limit = 8, 16
            minimum_interval = 1.5
        if isinstance(self.max_depth, bool) or not isinstance(self.max_depth, int) or not 0 <= self.max_depth <= max_depth_limit:
            raise SettingsError(f"max_depth must be an integer from 0 to {max_depth_limit}")
        if isinstance(self.max_pages, bool) or not isinstance(self.max_pages, int) or not 1 <= self.max_pages <= max_pages_limit:
            raise SettingsError(f"max_pages must be an integer from 1 to {max_pages_limit}")
        if isinstance(self.request_interval_seconds, bool) or not isinstance(self.request_interval_seconds, (int, float)):
            raise SettingsError("interval must be a number")
        interval = float(self.request_interval_seconds)
        if not minimum_interval <= interval <= 3600:
            raise SettingsError(f"interval must be between {minimum_interval} and 3600 seconds")
        if self.crawl_engine not in {"static", "external", "browser"}:
            raise SettingsError("unsupported crawl_engine")
        if self.external_engine not in {"wget", "httrack"}:
            raise SettingsError("external_engine must be wget or httrack")
        if self.external_output_mode not in {"mirror", "process"}:
            raise SettingsError("external_output_mode must be mirror or process")
        for name, value in (("external_engine_path", self.external_engine_path), ("browser_path", self.browser_path)):
            if not isinstance(value, str) or any(ord(char) < 32 for char in value):
                raise SettingsError(f"{name} must be a path string")
        if not all(isinstance(value, bool) for value in (self.ignore_robots, self.keep_images, self.keep_fonts)):
            raise SettingsError("full mode safety options must be booleans")
        if isinstance(self.page_concurrency, bool) or not isinstance(self.page_concurrency, int) or not 1 <= self.page_concurrency <= page_concurrency_limit:
            raise SettingsError(f"page_concurrency must be an integer from 1 to {page_concurrency_limit}")
        if isinstance(self.resource_concurrency, bool) or not isinstance(self.resource_concurrency, int) or not 1 <= self.resource_concurrency <= resource_concurrency_limit:
            raise SettingsError(f"resource_concurrency must be an integer from 1 to {resource_concurrency_limit}")
        if self.output_format not in _FORMATS:
            raise SettingsError("output_format must be zip or folder")
        if not isinstance(self.browser_integration, bool):
            raise SettingsError("browser_integration must be a boolean")
        if self.theme not in _THEMES:
            raise SettingsError("unsupported theme")
        if not isinstance(self.default_output_dir, str) or any(ord(char) < 32 for char in self.default_output_dir):
            raise SettingsError("default_output_dir must be a path string")
        if not isinstance(self.close_to_tray, bool) or not isinstance(self.autostart, bool):
            raise SettingsError("close_to_tray and autostart must be booleans")
        if not isinstance(self.preserve_style, bool):
            raise SettingsError("preserve_style must be a boolean")
        if self.default_content_format not in _CONTENT_FORMATS:
            raise SettingsError("unsupported default content format")
        if self.sidebar_position not in {"left", "right"}:
            raise SettingsError("sidebar_position must be left or right")
        if isinstance(self.pagination_size, bool) or not isinstance(self.pagination_size, int) or not 5 <= self.pagination_size <= 200:
            raise SettingsError("pagination_size must be between 5 and 200")
        if not all(isinstance(value, bool) for value in (self.pagination_enabled, self.dynamic_background, self.holiday_accent, self.reduce_motion)):
            raise SettingsError("display options must be booleans")
        if not isinstance(self.auto_scan_after_add, bool):
            raise SettingsError("auto_scan_after_add must be a boolean")
        subdir = self.output_subdir.strip("/")
        if not subdir or "\\" in subdir or ":" in subdir:
            raise SettingsError("output_subdir must be a safe relative path")
        parts = subdir.split("/")
        if any(
            part in {"", ".", ".."}
            or not _SUBDIR_SEGMENT.fullmatch(part)
            or part.endswith(".")
            or part.casefold() in _RESERVED
            for part in parts
        ):
            raise SettingsError("output_subdir contains an unsafe segment")
        if isinstance(self.browser_port, bool) or not isinstance(self.browser_port, int) or not 1024 <= self.browser_port <= 65535:
            raise SettingsError("browser_port must be between 1024 and 65535")
        token = self.pairing_token.strip()
        if token and (len(token) < 12 or len(token) > 128 or any(char.isspace() for char in token)):
            raise SettingsError("pairing_token is invalid")
        return replace(
            self,
            request_interval_seconds=interval,
            output_subdir=subdir,
            pairing_token=token,
            crawl_engine=self.crawl_engine if self.full_mode_enabled else "static",
            ignore_robots=self.ignore_robots if self.expert_mode_enabled else False,
            external_engine_path=self.external_engine_path.strip(),
            browser_path=self.browser_path.strip(),
        )

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> Settings:
        if not isinstance(data, dict):
            raise SettingsError("settings must be a JSON object")
        defaults = cls()
        allowed = set(defaults.to_dict())
        values = {key: data[key] for key in allowed if key in data}
        if values.get("theme") in {"ocean", "forest", "graphite"}:
            values["theme"] = "default"
        return replace(defaults, **values).validated()


class SettingsStore:
    def __init__(self, paths: AppPaths) -> None:
        self.paths = paths

    def load(self) -> Settings:
        self.paths.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.paths.settings_file.exists():
            settings = replace(Settings(), pairing_token=secrets.token_urlsafe(18)).validated()
            self.save(settings)
            return settings
        try:
            data = json.loads(self.paths.settings_file.read_text(encoding="utf-8"))
            settings = Settings.from_dict(data)
        except (OSError, ValueError, TypeError):
            settings = replace(Settings(), pairing_token=secrets.token_urlsafe(18)).validated()
            self.save(settings)
            return settings
        if not settings.pairing_token:
            settings = replace(settings, pairing_token=secrets.token_urlsafe(18)).validated()
            self.save(settings)
        return settings

    def save(self, settings: Settings) -> Settings:
        validated = settings.validated()
        self.paths.data_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.paths.settings_file.with_name(
            f"{self.paths.settings_file.name}.{secrets.token_hex(4)}.tmp"
        )
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(validated.to_dict(), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.paths.settings_file)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        return validated
