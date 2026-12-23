"""Multi-task queue with in-process pause/resume, stop, logs and per-task output."""

from __future__ import annotations

import asyncio
import ctypes
import json
import os
import secrets
import shutil
import subprocess
import threading
import time
from types import SimpleNamespace
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from urllib.parse import urlsplit

from archiver import bench as _bench
from archiver.cleaning import PageCleaner
from archiver.crawler.config import CrawlConfig
from archiver.crawler.engine import CrawlEngine
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.models import CancelToken, EventKind
from archiver.crawler.protego_robots import ProtegoRobotsParser
from archiver.crawler.transport import HttpTransport
from archiver.crawler.url_policy import AddressResolver, UrlPolicyError, normalize_http_url, resolve_socket_addresses
from archiver.estimator import Estimate, EstimateError, Estimator
from archiver.exporting import ArchiveExporter, ExportFormat, build_archive_plan
from archiver.styling import AssetCollectionCancelled, AssetCollector

from .service import EstimateTicket, JobProgress, ServiceError
from .settings import AppPaths, Settings, SettingsError, SettingsStore
from .errors import classify_error


class _TaskStopped(Exception):
    pass


class _PauseGateTransport:
    """Block before every HTTP request while the task gate is cleared."""

    def __init__(self, inner: HttpTransport, gate: threading.Event) -> None:
        self._inner = inner
        self._gate = gate

    @asynccontextmanager
    async def stream(self, method: str, url: str, *, headers):
        while not self._gate.is_set():
            await asyncio.sleep(0.05)
        async with self._inner.stream(method, url, headers=headers) as response:
            yield response

    async def aclose(self) -> None:
        await self._inner.aclose()


def _aggregate_link_samples(reports: tuple[dict, ...], limit: int = 20) -> dict:
    keys = ("out_of_domain", "out_of_prefix", "depth_limited", "max_pages_limited", "static_resource")
    result: dict[str, list[str]] = {key: [] for key in keys}
    seen: dict[str, set[str]] = {key: set() for key in keys}
    for report in reports:
        samples = report.get("samples") or {}
        for key in keys:
            for url in samples.get(key) or ():
                if len(result[key]) >= limit:
                    break
                if url not in seen[key]:
                    seen[key].add(url); result[key].append(str(url))
    return result


@dataclass(frozen=True, slots=True)
class TaskSpec:
    start_url: str
    output_dir: str
    name: str = ""
    path_prefix: str | None = None
    container: str = "zip"
    content_format: str = "html"
    max_depth: int | None = None
    max_pages: int = 100
    request_interval_seconds: float = 1.5
    page_concurrency: int = 1
    resource_concurrency: int = 4
    crawl_engine: str = "static"
    external_engine: str = "wget"
    external_engine_path: str = ""
    external_output_mode: str = "process"
    browser_path: str = ""
    ignore_robots: bool = False
    expert_mode: bool = False
    full_mode: bool = False
    archive_mode: str = "clean"
    keep_images: bool = True
    keep_fonts: bool = True
    preserve_style: bool = True
    expected_sha256: str = ""
    excluded_urls: tuple[str, ...] = ()
    relax_to_whole_site: bool = False

    def __post_init__(self) -> None:
        if self.max_depth is None:
            object.__setattr__(self, "max_depth", 512 if self.expert_mode else (256 if self.full_mode else 32))


@dataclass(frozen=True, slots=True)
class TaskRecord:
    id: str
    name: str
    source_url: str
    output_dir: str
    output_name: str
    container: str
    content_format: str
    path_prefix: str | None
    max_depth: int
    max_pages: int
    request_interval_seconds: float
    page_concurrency: int = 1
    resource_concurrency: int = 4
    crawl_engine: str = "static"
    external_engine: str = "wget"
    external_engine_path: str = ""
    external_output_mode: str = "process"
    browser_path: str = ""
    ignore_robots: bool = False
    expert_mode: bool = False
    full_mode: bool = False
    keep_images: bool = True
    keep_fonts: bool = True
    status: str = "queued"
    phase: str = ""
    current: int = 0
    total: int = 0
    pages: int = 0
    size_bytes: int = 0
    error: str = ""
    result_path: str = ""
    logs: tuple[str, ...] = ()
    created_at: float = 0.0
    preserve_style: bool = True
    expected_sha256: str = ""
    excluded_urls: tuple[str, ...] = ()
    scan_result: dict = field(default_factory=dict)
    sha256: str = ""
    hash_match: bool | None = None
    file_list: tuple[tuple[str, int], ...] = ()
    file_hashes: tuple[tuple[str, int, str], ...] = ()
    current_url: str = ""
    updated_at: float = 0.0
    error_code: str = ""
    asset_downloaded: tuple[str, ...] = ()
    asset_skipped: tuple[str, ...] = ()
    asset_failed: tuple[str, ...] = ()
    staging_path: str = ""
    cache_ready: bool = False
    archive_mode: str = "clean"
    integrity_ok: bool = True
    integrity_report: dict = field(default_factory=dict)
    link_reports: tuple[dict, ...] = ()
    link_samples: dict = field(default_factory=dict)

    @property
    def domain(self) -> str:
        return urlsplit(self.source_url).hostname or ""

    def effective_status(self) -> str:
        if self.status == "completed" and (not self.result_path or not Path(self.result_path).exists()):
            return "missing"
        return self.status


@dataclass(slots=True)
class _Runtime:
    gate: threading.Event
    token: CancelToken
    loop: asyncio.AbstractEventLoop | None = None
    start_requested: bool = False
    cancel_event: threading.Event = field(default_factory=threading.Event)
    scan_cancel_event: threading.Event = field(default_factory=threading.Event)
    process: object | None = None
    repackage: bool = False
    resources_only: bool = False


def default_downloads_dir() -> Path | None:
    """Resolve Windows Downloads known folder without hard-coding a user path."""

    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        folder_id = GUID(
            0x374DE290,
            0x123F,
            0x4565,
            (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B),
        )
        shell32 = ctypes.WinDLL("shell32")
        ole32 = ctypes.WinDLL("ole32")
        pointer = ctypes.c_wchar_p()
        shell32.SHGetKnownFolderPath.argtypes = [ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_wchar_p)]
        shell32.SHGetKnownFolderPath.restype = ctypes.c_long
        result = shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, None, ctypes.byref(pointer))
        if result == 0 and pointer.value:
            value = Path(pointer.value)
            ole32.CoTaskMemFree(pointer)
            return value
    except Exception:
        pass
    fallback = Path.home() / "Downloads"
    return fallback


def resolve_default_output_dir(settings: Settings, paths: AppPaths) -> str:
    if settings.default_output_dir.strip():
        return str(Path(settings.default_output_dir).expanduser().resolve())
    downloads = default_downloads_dir()
    if downloads is not None and downloads.is_dir():
        return str(downloads.resolve())
    home = Path.home()
    if home.is_dir():
        return str(home.resolve())
    return str(paths.output_root.resolve())


class TaskManager:
    """Classic download-manager queue used by the v0.2 UI and API."""

    def __init__(
        self,
        home: Path,
        *,
        allow_loopback_for_tests: bool = False,
        resolver: AddressResolver = resolve_socket_addresses,
    ) -> None:
        self.paths = AppPaths(Path(home))
        self.paths.root.mkdir(parents=True, exist_ok=True)
        self._store = SettingsStore(self.paths)
        self._settings = self._store.load()
        self.log_file = self.paths.data_dir / "archiver.log"
        try:
            self.paths.data_dir.mkdir(parents=True, exist_ok=True)
            self.log_file.touch(exist_ok=True)
        except OSError:
            pass
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._records: dict[str, TaskRecord] = {}
        self._runtimes: dict[str, _Runtime] = {}
        self._pending: deque[str] = deque()
        self._pending_estimates: dict[str, tuple[float, Estimate, TaskSpec]] = {}
        self._latest_task_id = ""
        self._latest_estimate_id = ""
        self._closed = False
        self._rehash_ids: set[str] = set()
        self._resolver = resolver
        self._allow_loopback = allow_loopback_for_tests
        self.tasks_file = self.paths.data_dir / "tasks.json"
        self._load_tasks()
        self._worker = threading.Thread(target=self._worker_loop, name="archiver-task-queue", daemon=True)
        self._worker.start()

    # ----------------------------------------------------------- persistence
    def _load_tasks(self) -> None:
        """Restore task history only; interrupted jobs are honestly marked, never resumed mid-way."""

        if not self.tasks_file.exists():
            return
        try:
            payload = json.loads(self.tasks_file.read_text(encoding="utf-8"))
            rows = payload.get("tasks", []) if isinstance(payload, dict) else []
        except (OSError, ValueError, TypeError):
            rows = []
        now = time.time()
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                logs = tuple(str(item) for item in (row.get("logs") or []))[-100:]
                raw_files = row.get("file_list") or []
                files = tuple((str(item[0]), int(item[1])) for item in raw_files if isinstance(item, (list, tuple)) and len(item) == 2)
                raw_hashes = row.get("file_hashes") or []
                file_hashes = tuple(
                    (str(item[0]), int(item[1]), str(item[2]))
                    for item in raw_hashes
                    if isinstance(item, (list, tuple)) and len(item) == 3
                )
                scan_result = row.get("scan_result")
                if not isinstance(scan_result, dict):
                    scan_result = {}
                record = TaskRecord(
                    id=str(row["id"]),
                    name=str(row.get("name") or ""),
                    source_url=str(row["source_url"]),
                    output_dir=str(row["output_dir"]),
                    output_name=str(row.get("output_name") or ""),
                    container=str(row.get("container") or "zip"),
                    content_format=str(row.get("content_format") or "html"),
                    path_prefix=row.get("path_prefix"),
                    max_depth=int(row.get("max_depth") if row.get("max_depth") is not None else (512 if bool(row.get("expert_mode")) else (256 if bool(row.get("full_mode")) else 32))),
                    max_pages=int(row.get("max_pages", 100)),
                    request_interval_seconds=float(row.get("request_interval_seconds", 1.5)),
                    page_concurrency=int(row.get("page_concurrency", 1)),
                    resource_concurrency=int(row.get("resource_concurrency", 4)),
                    crawl_engine=str(row.get("crawl_engine") or "static"),
                    external_engine=str(row.get("external_engine") or "wget"),
                    external_engine_path=str(row.get("external_engine_path") or ""),
                    external_output_mode=str(row.get("external_output_mode") or "process"),
                    browser_path=str(row.get("browser_path") or ""),
                    ignore_robots=bool(row.get("ignore_robots", False)),
                    expert_mode=bool(row.get("expert_mode", False)),
                    full_mode=bool(row.get("full_mode", False)),
                    archive_mode=str(row.get("archive_mode") or ("mirror" if (bool(row.get("full_mode")) or bool(row.get("expert_mode"))) and bool(row.get("preserve_style", True)) and str(row.get("content_format") or "html") == "html" else "clean")),
                    keep_images=bool(row.get("keep_images", True)),
                    keep_fonts=bool(row.get("keep_fonts", True)),
                    status=str(row.get("status") or "stopped"),
                    phase=str(row.get("phase") or ""),
                    current=int(row.get("current", 0)),
                    total=int(row.get("total", 0)),
                    pages=int(row.get("pages", 0)),
                    size_bytes=int(row.get("size_bytes", 0)),
                    error=str(row.get("error") or ""),
                    result_path=str(row.get("result_path") or ""),
                    logs=logs,
                    created_at=float(row.get("created_at", 0.0)),
                    preserve_style=bool(row.get("preserve_style", True)),
                    expected_sha256=str(row.get("expected_sha256") or ""),
                    excluded_urls=tuple(str(item) for item in (row.get("excluded_urls") or [])),
                    scan_result=scan_result,
                    sha256=str(row.get("sha256") or ""),
                    hash_match=row.get("hash_match") if isinstance(row.get("hash_match"), bool) else None,
                    file_list=files,
                    file_hashes=file_hashes,
                    current_url=str(row.get("current_url") or ""),
                    updated_at=float(row.get("updated_at", now)),
                    error_code=str(row.get("error_code") or ""),
                    asset_downloaded=tuple(str(x) for x in (row.get("asset_downloaded") or ())),
                    asset_skipped=tuple(str(x) for x in (row.get("asset_skipped") or ())),
                    asset_failed=tuple(str(x) for x in (row.get("asset_failed") or ())),
                    staging_path=str(row.get("staging_path") or ""),
                    cache_ready=bool(row.get("cache_ready", False)),
                    integrity_ok=bool(row.get("integrity_ok", True)),
                    integrity_report=dict(row.get("integrity_report") or {}),
                    link_reports=tuple(dict(item) for item in (row.get("link_reports") or ()) if isinstance(item, dict)),
                    link_samples=dict(row.get("link_samples") or {}),
                )
            except (KeyError, TypeError, ValueError):
                continue
            if record.status == "scanning":
                record = replace(
                    record,
                    status="pending_scan",
                    phase="interrupted",
                    current=0,
                    total=0,
                    current_url="",
                    updated_at=now,
                    logs=(*record.logs[-99:], "上次会话扫描中断；请重新扫描"),
                )
            elif record.status in {"running", "paused", "queued"}:
                record = replace(
                    record,
                    status="stopped",
                    phase="interrupted",
                    current_url="",
                    updated_at=now,
                    logs=(*record.logs[-99:], "上次会话中断；任务记录已保留，重新开始将从头抓取（不支持断点续传）"),
                )
            self._records[record.id] = record
            self._runtimes[record.id] = self._new_runtime(False)
        if self._records:
            self.write_log("已恢复上次会话的任务记录；中断任务需重新开始，从头抓取")

    def _persist_locked(self) -> None:
        started = _bench.now()
        try:
            self.paths.data_dir.mkdir(parents=True, exist_ok=True)
            temporary = self.tasks_file.with_name(f"{self.tasks_file.name}.{secrets.token_hex(4)}.tmp")
            payload = {"version": 1, "tasks": [asdict(record) for record in self._records.values()]}
            try:
                with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                    json.dump(payload, handle, ensure_ascii=False, indent=1)
                    handle.write("\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, self.tasks_file)
            finally:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
        except OSError:
            pass
        finally:
            _bench.record("state.persist", _bench.now() - started)

    @property
    def settings(self) -> Settings:
        with self._lock:
            return self._settings

    def update_settings(self, settings: Settings) -> Settings:
        try:
            saved = self._store.save(settings)
        except (SettingsError, OSError) as exc:
            raise ServiceError(str(exc)) from exc
        with self._lock:
            self._settings = saved
        return saved

    def _new_runtime(self, requested: bool) -> _Runtime:
        return _Runtime(threading.Event(), CancelToken(), None, requested)

    def _make_config(self, spec: TaskSpec) -> CrawlConfig:
        try:
            prefix = spec.path_prefix.strip() if spec.path_prefix and spec.path_prefix.strip() else None
            if spec.relax_to_whole_site and prefix is None:
                prefix = "/"
            return CrawlConfig(
                start_url=spec.start_url.strip(),
                path_prefix=prefix,
                max_depth=spec.max_depth,
                max_pages=spec.max_pages,
                request_interval_seconds=spec.request_interval_seconds,
                page_concurrency=spec.page_concurrency,
                resource_concurrency=spec.resource_concurrency,
                ignore_robots=spec.ignore_robots,
                allow_low_interval=spec.request_interval_seconds < 1.5,
                expert_mode=spec.expert_mode,
                full_mode=bool(spec.full_mode or self.settings.full_mode_enabled),
                mirror_mode=spec.archive_mode == "mirror",
                timeout_seconds=15.0,
            )
        except ValueError as exc:
            raise ServiceError(str(exc)) from exc

    def _validate_spec(self, spec: TaskSpec) -> TaskSpec:
        settings = self.settings
        if spec.ignore_robots and not settings.expert_mode_enabled:
            raise ServiceError("expert_mode_required")
        if spec.expert_mode and not settings.expert_mode_enabled:
            raise ServiceError("expert_mode_required")
        if not settings.full_mode_enabled and (
            spec.crawl_engine != "static"
            or spec.ignore_robots
            or spec.expert_mode
            or spec.full_mode
            or spec.request_interval_seconds < 1.5
            or spec.max_depth > 32 or spec.max_pages > 100_000
            or spec.page_concurrency > 8 or spec.resource_concurrency > 16
        ):
            raise ServiceError("full_mode_required")
        if not settings.expert_mode_enabled and (
            spec.max_depth > 256 or spec.max_pages > 1_000_000
            or spec.page_concurrency > 32 or spec.resource_concurrency > 64
            or spec.request_interval_seconds < 0.05
        ):
            raise ServiceError("expert_mode_required")
        config = self._make_config(spec)
        if spec.crawl_engine not in {"static", "external", "browser"}:
            raise ServiceError("unsupported crawl engine")
        if spec.external_engine not in {"wget", "httrack"} or spec.external_output_mode not in {"mirror", "process"}:
            raise ServiceError("unsupported external engine options")
        if not all(isinstance(value, bool) for value in (spec.ignore_robots, spec.keep_images, spec.keep_fonts)):
            raise ServiceError("engine safety options must be booleans")
        if spec.crawl_engine == "external" and not spec.external_engine_path.strip():
            raise ServiceError("external_engine_path_required")
        if spec.crawl_engine == "browser" and not spec.browser_path.strip():
            raise ServiceError("browser_path_required")
        if spec.content_format not in {"html", "txt", "markdown", "json"}:
            raise ServiceError("unsupported content format")
        if spec.container not in {"zip", "folder"}:
            raise ServiceError("container must be zip or folder")
        if not isinstance(spec.preserve_style, bool):
            raise ServiceError("preserve_style must be a boolean")
        if spec.archive_mode not in {"clean", "mirror"}:
            raise ServiceError("unsupported archive mode")
        if spec.archive_mode == "mirror":
            if not settings.full_mode_enabled:
                raise ServiceError("full_mode_required")
            if spec.content_format != "html" or not spec.preserve_style:
                raise ServiceError("mirror_requires_html_styled")
        expected = spec.expected_sha256.strip().lower()
        if expected and (len(expected) != 64 or any(ch not in "0123456789abcdef" for ch in expected)):
            raise ServiceError("expected SHA-256 must be 64 hexadecimal characters")
        excluded: list[str] = []
        for raw in spec.excluded_urls:
            candidate = str(raw).strip()
            if not candidate:
                continue
            try:
                normalized = normalize_http_url(candidate).url
            except (UrlPolicyError, ValueError) as exc:
                raise ServiceError("excluded URL is invalid") from exc
            if normalized not in excluded:
                excluded.append(normalized)
        if not isinstance(spec.output_dir, str) or not spec.output_dir.strip():
            raise ServiceError("output directory is required")
        expanded = Path(spec.output_dir.strip()).expanduser()
        if not expanded.is_absolute():
            raise ServiceError("output directory must be an absolute path")
        resolved_dir = expanded.resolve()
        if resolved_dir.exists() and not resolved_dir.is_dir():
            raise ServiceError("output directory path exists but is not a directory")
        name = spec.name.strip()
        if name:
            ArchiveExporter._validate_archive_name(name, allow_unicode=True)
        return replace(
            spec,
            start_url=config.start_url,
            path_prefix=config.path_prefix,
            output_dir=str(resolved_dir),
            name=name,
            expected_sha256=expected,
            excluded_urls=tuple(excluded),
            preserve_style=(spec.preserve_style if spec.content_format == "html" else False),
            request_interval_seconds=config.request_interval_seconds,
            page_concurrency=config.page_concurrency,
            resource_concurrency=config.resource_concurrency,
            crawl_engine=spec.crawl_engine,
            external_engine=spec.external_engine,
            external_engine_path=spec.external_engine_path.strip(),
            external_output_mode=spec.external_output_mode,
            browser_path=spec.browser_path.strip(),
            ignore_robots=spec.ignore_robots,
            expert_mode=spec.expert_mode,
            full_mode=bool(spec.full_mode or settings.full_mode_enabled),
            archive_mode=spec.archive_mode,
            keep_images=spec.keep_images,
            keep_fonts=spec.keep_fonts,
            max_depth=config.max_depth,
            max_pages=config.max_pages,
        )

    def enqueue(self, spec: TaskSpec, *, immediate: bool = False) -> TaskRecord:
        spec = self._validate_spec(spec)
        task_id = secrets.token_hex(8)
        display = spec.name or (urlsplit(spec.start_url).hostname or "task")
        record = TaskRecord(
            id=task_id,
            name=display,
            source_url=spec.start_url,
            output_dir=spec.output_dir,
            output_name=spec.name,
            container=spec.container,
            content_format=spec.content_format,
            path_prefix=spec.path_prefix,
            max_depth=spec.max_depth,
            max_pages=spec.max_pages,
            request_interval_seconds=spec.request_interval_seconds,
            page_concurrency=spec.page_concurrency,
            resource_concurrency=spec.resource_concurrency,
            crawl_engine=spec.crawl_engine,
            external_engine=spec.external_engine,
            external_engine_path=spec.external_engine_path,
            external_output_mode=spec.external_output_mode,
            browser_path=spec.browser_path,
            ignore_robots=spec.ignore_robots,
            expert_mode=spec.expert_mode,
            full_mode=spec.full_mode,
            archive_mode=spec.archive_mode,
            keep_images=spec.keep_images,
            keep_fonts=spec.keep_fonts,
            status="queued",
            logs=("已加入队列" if immediate else "已加入队列，等待开始",),
            created_at=time.time(),
            preserve_style=spec.preserve_style,
            expected_sha256=spec.expected_sha256,
            excluded_urls=spec.excluded_urls,
            updated_at=time.time(),
        )
        with self._condition:
            self._records[task_id] = record
            runtime = self._new_runtime(immediate)
            self._runtimes[task_id] = runtime
            if immediate:
                self._pending.append(task_id)
                self._condition.notify_all()
        self._log_experimental_choice(task_id, spec)
        return record

    def enqueue_for_scan(self, spec: TaskSpec) -> TaskRecord:
        """Add a task to the list in pending-scan state; nothing is crawled yet."""

        spec = self._validate_spec(spec)
        task_id = secrets.token_hex(8)
        display = spec.name or (urlsplit(spec.start_url).hostname or "task")
        record = TaskRecord(
            id=task_id,
            name=display,
            source_url=spec.start_url,
            output_dir=spec.output_dir,
            output_name=spec.name,
            container=spec.container,
            content_format=spec.content_format,
            path_prefix=spec.path_prefix,
            max_depth=spec.max_depth,
            max_pages=spec.max_pages,
            request_interval_seconds=spec.request_interval_seconds,
            page_concurrency=spec.page_concurrency,
            resource_concurrency=spec.resource_concurrency,
            crawl_engine=spec.crawl_engine,
            external_engine=spec.external_engine,
            external_engine_path=spec.external_engine_path,
            external_output_mode=spec.external_output_mode,
            browser_path=spec.browser_path,
            ignore_robots=spec.ignore_robots,
            expert_mode=spec.expert_mode,
            full_mode=spec.full_mode,
            archive_mode=spec.archive_mode,
            keep_images=spec.keep_images,
            keep_fonts=spec.keep_fonts,
            status="pending_scan",
            phase="pending_scan",
            logs=("已添加任务，等待扫描",),
            created_at=time.time(),
            preserve_style=spec.preserve_style,
            expected_sha256=spec.expected_sha256,
            excluded_urls=spec.excluded_urls,
            updated_at=time.time(),
        )
        with self._condition:
            self._records[task_id] = record
            self._runtimes[task_id] = self._new_runtime(False)
            self._persist_locked()
        self._log_experimental_choice(task_id, spec)
        return record

    def _require(self, task_id: str) -> TaskRecord:
        record = self._records.get(task_id)
        if record is None:
            raise KeyError(task_id)
        return record

    def get_task(self, task_id: str) -> TaskRecord | None:
        with self._lock:
            return self._records.get(task_id)

    def list_tasks(self) -> list[TaskRecord]:
        with self._lock:
            return list(self._records.values())

    def _log(self, task_id: str, message: str) -> None:
        with self._lock:
            record = self._records.get(task_id)
            if record is None:
                return
            lines = (*record.logs, f"{time.strftime('%H:%M:%S')} {message}")[-100:]
            self._records[task_id] = replace(record, logs=lines, updated_at=time.time())
            self._append_log_line_unlocked(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{task_id}] {message}")
            self._persist_locked()

    def _log_experimental_choice(self, task_id: str, spec: TaskSpec) -> None:
        choices: list[str] = []
        if spec.expert_mode:
            choices.append("专家/自担责任模式=已开启（用户三次确认；本机日志记录，不上传）")
        if spec.crawl_engine != "static":
            choices.append(f"抓取引擎={spec.crawl_engine}")
        if spec.ignore_robots:
            choices.append("忽略robots=是")
        if spec.request_interval_seconds < 1.5:
            choices.append(f"请求间隔={spec.request_interval_seconds}s(<1.5)")
        if spec.page_concurrency > 1:
            choices.append(f"页面并发={spec.page_concurrency}")
        if spec.resource_concurrency > 4:
            choices.append(f"资源并发={spec.resource_concurrency}")
        if spec.external_engine_path:
            choices.append(f"外部引擎={spec.external_engine}:{spec.external_engine_path}")
        if spec.browser_path:
            choices.append(f"浏览器路径={spec.browser_path}")
        if choices:
            self._log(task_id, "满血/实验模式用户选项（已显式确认自担责）: " + ", ".join(choices))

    def _append_log_line_unlocked(self, line: str) -> None:
        started = _bench.now()
        try:
            self.paths.data_dir.mkdir(parents=True, exist_ok=True)
            try:
                if self.log_file.stat().st_size > 2_000_000:
                    old = self.log_file.with_name("archiver.log.1")
                    if old.exists():
                        old.unlink()
                    self.log_file.replace(old)
            except OSError:
                pass
            with self.log_file.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
        except OSError:
            pass
        finally:
            _bench.record("log.append", _bench.now() - started)

    def write_log(self, message: str) -> None:
        """Persist a UI-level diagnostic without showing technical detail in the UI."""

        with self._lock:
            self._append_log_line_unlocked(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [app] {message}")

    def _mutate(self, task_id: str, **changes: object) -> None:
        with self._lock:
            record = self._records.get(task_id)
            if record is not None:
                if "updated_at" not in changes:
                    changes["updated_at"] = time.time()
                self._records[task_id] = replace(record, **changes)
                self._persist_locked()

    def start_task(self, task_id: str) -> bool:
        with self._condition:
            record = self._require(task_id)
            runtime = self._runtimes.get(task_id)
            if runtime is None:
                return False
            status = record.effective_status()
            if status == "running":
                return False
            if status == "paused":
                runtime.gate.set()
                self._records[task_id] = replace(record, status="running")
                self._log(task_id, "已继续")
                return True
            if status not in {"queued", "stopped", "failed", "scanned"}:
                return False
            self._runtimes[task_id] = _Runtime(threading.Event(), CancelToken(), None, True)
            self._records[task_id] = replace(
                record, status="queued", phase="", current=0, total=0, error="", error_code="", result_path="",
                current_url="", staging_path="", asset_downloaded=(), asset_skipped=(), asset_failed=(),
                updated_at=time.time(),
            )
            if task_id not in self._pending:
                self._pending.append(task_id)
            self._log(task_id, "开始抓取" if record.scan_result else "开始任务")
            self._condition.notify_all()
            return True

    def repackage_task(self, task_id: str) -> bool:
        """Queue a local-only repackage from persisted staging (no network crawl)."""

        with self._condition:
            record = self._records.get(task_id)
            runtime = self._runtimes.get(task_id)
            if record is None or runtime is None:
                return False
            if record.status in {"running", "paused", "scanning"} or record.crawl_engine == "external" or not record.cache_ready:
                return False
            new_runtime = _Runtime(threading.Event(), CancelToken(), None, True)
            new_runtime.repackage = True
            self._runtimes[task_id] = new_runtime
            self._records[task_id] = replace(
                record, status="queued", phase="", current=0, total=0, error="", error_code="",
                current_url="", staging_path="",
                updated_at=time.time(),
            )
            if task_id not in self._pending:
                self._pending.append(task_id)
            self._log(task_id, "安排仅从本地暂存重新打包（不联网抓取）")
            self._condition.notify_all()
            return True

    def replenish_resources(self, task_id: str) -> bool:
        """Queue resource-only continuation from cached pages; never re-crawl pages."""
        with self._condition:
            record = self._records.get(task_id)
            runtime = self._runtimes.get(task_id)
            if record is None or runtime is None:
                return False
            if record.status in {"running", "paused", "scanning"} or record.crawl_engine == "external" or not record.cache_ready:
                return False
            if record.archive_mode != "mirror":
                return False
            new_runtime = _Runtime(threading.Event(), CancelToken(), None, True)
            new_runtime.resources_only = True
            self._runtimes[task_id] = new_runtime
            self._records[task_id] = replace(
                record, status="queued", phase="", current=0, total=0, error="", error_code="",
                current_url="", staging_path="", updated_at=time.time(),
            )
            if task_id not in self._pending:
                self._pending.append(task_id)
            self._log(task_id, "只补资源/缺失（不重抓已完成页面，不联网抓取页面）")
            self._condition.notify_all()
            return True

    def pause_task(self, task_id: str) -> bool:
        with self._lock:
            record = self._records.get(task_id)
            runtime = self._runtimes.get(task_id)
            if record is None or runtime is None or record.status != "running":
                return False
            runtime.gate.clear()
            self._records[task_id] = replace(record, status="paused", updated_at=time.time())
            self._log(task_id, "已暂停（当前进程内可继续）")
            self._persist_locked()
            return True

    def resume_task(self, task_id: str) -> bool:
        with self._lock:
            record = self._records.get(task_id)
            runtime = self._runtimes.get(task_id)
            if record is None or runtime is None or record.status != "paused":
                return False
            runtime.gate.set()
            self._records[task_id] = replace(record, status="running", updated_at=time.time())
            self._log(task_id, "已继续")
            self._persist_locked()
            return True

    def _cancel_runtime(self, runtime: _Runtime) -> None:
        runtime.gate.set()
        runtime.start_requested = False
        runtime.cancel_event.set()
        if runtime.process is not None:
            try:
                runtime.process.terminate()
            except Exception:
                pass
        loop = runtime.loop
        if loop is not None:
            try:
                loop.call_soon_threadsafe(runtime.token.cancel)
                return
            except RuntimeError:
                pass
        runtime.token.cancel()

    def stop_task(self, task_id: str) -> bool:
        with self._condition:
            record = self._records.get(task_id)
            runtime = self._runtimes.get(task_id)
            if record is None or runtime is None:
                return False
            if record.status == "scanning":
                runtime.scan_cancel_event.set()
                self._records[task_id] = replace(
                    record, status="pending_scan", phase="pending_scan", current=0, total=0,
                    current_url="", updated_at=time.time(),
                )
                self._log(task_id, "正在取消扫描…")
                self._persist_locked()
                return True
            if record.effective_status() == "queued":
                try:
                    self._pending.remove(task_id)
                except ValueError:
                    pass
                runtime.start_requested = False
                self._records[task_id] = replace(record, status="stopped", updated_at=time.time())
                self._log(task_id, "已取消排队")
                self._persist_locked()
                return True
            if record.status not in {"running", "paused"}:
                return False
            self._cancel_runtime(runtime)
            self._log(task_id, "正在停止…")
            return True

    def stop_all(self) -> int:
        count = 0
        with self._condition:
            while self._pending:
                task_id = self._pending.popleft()
                record = self._records.get(task_id)
                if record is not None and record.status == "queued":
                    self._records[task_id] = replace(record, status="stopped", updated_at=time.time())
                    self._log(task_id, "队列已清空")
                    self._persist_locked()
                    count += 1
                runtime = self._runtimes.get(task_id)
                if runtime:
                    runtime.start_requested = False
            for task_id, record in list(self._records.items()):
                if record.status == "queued":
                    self._records[task_id] = replace(record, status="stopped", updated_at=time.time())
                    self._log(task_id, "全部停止：已取消排队")
                    self._persist_locked()
                    count += 1
                if record.status in {"running", "paused"}:
                    runtime = self._runtimes.get(task_id)
                    if runtime:
                        self._cancel_runtime(runtime)
                        self._log(task_id, "全部停止：正在中止…")
                        count += 1
                elif record.status == "scanning":
                    runtime = self._runtimes.get(task_id)
                    if runtime:
                        runtime.scan_cancel_event.set()
                        self._records[task_id] = replace(
                            record, status="pending_scan", phase="pending_scan", current=0, total=0,
                            current_url="", updated_at=time.time(),
                        )
                        self._log(task_id, "全部停止：已取消扫描")
                        self._persist_locked()
                        count += 1
        return count

    def delete_completed(self) -> int:
        removed = 0
        with self._lock:
            for task_id, record in list(self._records.items()):
                if record.status == "completed" and record.effective_status() == "completed":
                    del self._records[task_id]
                    self._runtimes.pop(task_id, None)
                    removed += 1
            if removed:
                self._persist_locked()
        return removed

    def delete_task(self, task_id: str) -> bool:
        """Remove one finished/inactive task record without deleting any output."""

        with self._condition:
            record = self._records.get(task_id)
            if record is None or record.status in {"running", "paused", "scanning"}:
                return False
            self._records.pop(task_id, None)
            self._runtimes.pop(task_id, None)
            try:
                self._pending.remove(task_id)
            except ValueError:
                pass
            self._persist_locked()
            return True

    def delete_missing(self) -> int:
        removed = 0
        with self._lock:
            for task_id, record in list(self._records.items()):
                if record.effective_status() == "missing":
                    del self._records[task_id]
                    self._runtimes.pop(task_id, None)
                    removed += 1
            if removed:
                self._persist_locked()
        return removed

    # --------------------------------------------------- task-level scan/action
    def _spec_for_record(self, record: TaskRecord, *, excluded_urls: tuple[str, ...] | None = None) -> TaskSpec:
        return TaskSpec(
            start_url=record.source_url,
            path_prefix=record.path_prefix,
            output_dir=record.output_dir,
            name=record.output_name,
            container=record.container,
            max_depth=record.max_depth,
            max_pages=record.max_pages,
            request_interval_seconds=record.request_interval_seconds,
            page_concurrency=record.page_concurrency,
            resource_concurrency=record.resource_concurrency,
            crawl_engine=record.crawl_engine,
            external_engine=record.external_engine,
            external_engine_path=record.external_engine_path,
            external_output_mode=record.external_output_mode,
            browser_path=record.browser_path,
            ignore_robots=record.ignore_robots,
            expert_mode=record.expert_mode,
            full_mode=record.full_mode,
            archive_mode=record.archive_mode,
            keep_images=record.keep_images,
            keep_fonts=record.keep_fonts,
            preserve_style=record.preserve_style,
            content_format=record.content_format,
            expected_sha256=record.expected_sha256,
            excluded_urls=record.excluded_urls if excluded_urls is None else excluded_urls,
        )

    @staticmethod
    def _estimate_to_dict(estimate: Estimate) -> dict:
        return {
            "pages_low": estimate.pages_low,
            "pages_estimated": estimate.pages_estimated,
            "pages_high": estimate.pages_high,
            "bytes_low": estimate.bytes_low,
            "bytes_estimated": estimate.bytes_estimated,
            "bytes_high": estimate.bytes_high,
            "seconds_low": estimate.seconds_low,
            "seconds_estimated": estimate.seconds_estimated,
            "seconds_high": estimate.seconds_high,
            "sample_pages": estimate.sample_pages,
            "candidate_pages": [item.to_dict() for item in estimate.candidate_pages],
            "candidate_resources": [item.to_dict() for item in estimate.candidate_resources],
        }

    def scan_task(self, task_id: str) -> bool:
        """Run a bounded, cancellable scan for one existing task as a background action."""

        with self._condition:
            record = self._records.get(task_id)
            runtime = self._runtimes.get(task_id)
            if record is None or runtime is None:
                return False
            if record.status not in {"pending_scan", "scanned", "stopped", "failed"}:
                return False
            runtime.scan_cancel_event = threading.Event()
            self._records[task_id] = replace(
                record,
                status="scanning",
                phase="scan",
                current=0,
                total=min(record.max_pages, 3),
                current_url=record.source_url,
                error="",
                scan_result={},
                excluded_urls=(),
                result_path="",
                updated_at=time.time(),
            )
            self._log(task_id, "开始扫描（有限样本，不下载全量资源）")
            thread = threading.Thread(
                target=self._scan_task_worker,
                args=(task_id, runtime),
                name=f"archiver-task-scan-{task_id[:6]}",
                daemon=True,
            )
            thread.start()
            return True

    def _scan_task_worker(self, task_id: str, runtime: _Runtime) -> None:
        record = self.get_task(task_id)
        if record is None:
            return
        spec = self._spec_for_record(record, excluded_urls=())

        def progress(phase: str, url: str, current: int, total: int) -> None:
            with self._lock:
                item = self._records.get(task_id)
                if item is None or item.status != "scanning":
                    return
                self._records[task_id] = replace(
                    item,
                    phase="scan_wait" if phase == "wait" else "scan",
                    current_url=url,
                    current=current,
                    total=total,
                    updated_at=time.time(),
                )
                self._persist_locked()

        try:
            _scan_started = _bench.now()
            try:
                estimate = self.estimate_spec(
                    spec, on_progress=progress, cancel_event=runtime.scan_cancel_event
                )
            finally:
                _bench.record("scan.total", _bench.now() - _scan_started)
        except Exception as exc:
            with self._lock:
                item = self._records.get(task_id)
                if item is None:
                    return
                if runtime.scan_cancel_event.is_set():
                    if item.status == "scanning":
                        self._records[task_id] = replace(
                            item, status="pending_scan", phase="pending_scan", current=0, total=0,
                            current_url="", updated_at=time.time(),
                        )
                        self._log(task_id, "扫描已取消")
                    return
                if item.status != "scanning":
                    return
                message = f"{type(exc).__name__}: {exc}"[:400]
                self._records[task_id] = replace(
                    item, status="failed", phase="scan_error", current=0, total=0,
                    current_url="", error=message, error_code=classify_error(message), updated_at=time.time(),
                )
                self._log(task_id, "扫描失败：" + message)
            return
        with self._lock:
            item = self._records.get(task_id)
            if item is None or item.status != "scanning":
                return
            if runtime.scan_cancel_event.is_set():
                self._records[task_id] = replace(
                    item, status="pending_scan", phase="pending_scan", current=0, total=0,
                    current_url="", updated_at=time.time(),
                )
                self._log(task_id, "扫描已取消")
                return
            scan_result = self._estimate_to_dict(estimate)
            _bench.set_counter("scan.pages_estimated", int(estimate.pages_estimated))
            self._records[task_id] = replace(
                item,
                status="scanned",
                phase="scanned",
                current=0,
                total=0,
                current_url="",
                error="",
                error_code="",
                scan_result=scan_result,
                excluded_urls=(),
                updated_at=time.time(),
            )
            self._log(
                task_id,
                f"扫描完成：预计 {estimate.pages_estimated} 页（{estimate.pages_low}–{estimate.pages_high}），"
                f"约 {estimate.bytes_low}–{estimate.bytes_high} 字节，"
                f"{estimate.seconds_low}–{estimate.seconds_high} 秒；等待确认后开始抓取",
            )

    def update_task_selection(self, task_id: str, selection: dict | None) -> TaskRecord | None:
        with self._lock:
            record = self._records.get(task_id)
            if record is None or not record.scan_result or not isinstance(selection, dict):
                return None
            if record.status not in {"scanned", "pending_scan", "stopped", "failed"}:
                return None
            excluded: list[str] = []
            for key, candidate_key in (("pages", "candidate_pages"), ("resources", "candidate_resources")):
                candidates = record.scan_result.get(candidate_key) or []
                if isinstance(selection.get(key), list):
                    selected = {str(item) for item in selection[key]}
                    for candidate in candidates:
                        url = str(candidate.get("url") or "") if isinstance(candidate, dict) else ""
                        if url and url not in selected and url not in excluded:
                            excluded.append(url)
            for extra in selection.get("excluded_urls") or []:
                text = str(extra)
                if text and text not in excluded:
                    excluded.append(text)
            excluded = [url for url in excluded if url != record.source_url]
            self._records[task_id] = replace(
                record, excluded_urls=tuple(excluded), updated_at=time.time()
            )
            self._log(task_id, f"已更新候选选择（排除 {len(excluded)} 项）")
            return self._records[task_id]

    def verify_task_hash(self, task_id: str, expected: str) -> dict:
        record = self.get_task(task_id)
        if record is None or record.status != "completed":
            return {"ok": False, "error": "not_completed"}
        expected = (expected or "").strip().lower()
        if len(expected) != 64 or any(ch not in "0123456789abcdef" for ch in expected):
            return {"ok": False, "error": "invalid_hash"}
        actual = (record.sha256 or "").lower()
        if not actual and record.result_path and Path(record.result_path).exists():
            self.rehash_task(task_id, expected)
            return {"ok": True, "pending": True, "match": None, "expected": expected, "actual": ""}
        match = bool(actual) and actual == expected
        with self._lock:
            current = self._records.get(task_id)
            if current is None:
                return {"ok": False, "error": "not_completed"}
            self._records[task_id] = replace(
                current, expected_sha256=expected, hash_match=match, updated_at=time.time()
            )
            self._persist_locked()
        if match:
            self._log(task_id, f"SHA-256 校验一致：预期与实际 {actual}")
        else:
            self._log(task_id, f"SHA-256 不一致：预期 {expected}，实际 {actual or '(尚未计算)'}")
        return {"ok": True, "pending": False, "match": match, "actual": record.sha256, "expected": expected}

    def rehash_task(self, task_id: str, expected: str = "") -> bool:
        with self._lock:
            record = self._records.get(task_id)
            if record is None or record.status != "completed" or not record.result_path:
                return False
            if task_id in self._rehash_ids:
                return True
            self._rehash_ids.add(task_id)
        expected = (expected or "").strip().lower()
        threading.Thread(
            target=self._rehash_worker, args=(task_id, expected),
            name=f"archiver-rehash-{task_id[:6]}", daemon=True,
        ).start()
        return True

    def _rehash_worker(self, task_id: str, expected: str) -> None:
        try:
            record = self.get_task(task_id)
            if record is None or record.status != "completed" or not record.result_path:
                return
            path = Path(record.result_path)
            if not path.exists():
                return
            from archiver.exporting.hashing import hash_output_detailed

            self._log(task_id, "开始后台重新计算文件 SHA-256…")
            overall, entries = hash_output_detailed(path)
            file_list = tuple((name, size) for name, size, _sha in entries)
            if path.is_file():
                size_bytes = path.stat().st_size
            else:
                size_bytes = sum(item[1] for item in entries)
            with self._lock:
                current = self._records.get(task_id)
                if current is None:
                    return
                actual = overall.lower()
                match = (actual == expected) if expected else current.hash_match
                self._records[task_id] = replace(
                    current,
                    sha256=overall,
                    file_list=file_list,
                    file_hashes=entries,
                    size_bytes=size_bytes,
                    expected_sha256=expected or current.expected_sha256,
                    hash_match=match,
                    updated_at=time.time(),
                )
                self._log(task_id, f"文件哈希重新计算完成：{len(entries)} 个文件，整包 SHA-256 {overall}")
                if expected and not match:
                    self._log(task_id, f"SHA-256 不一致：预期 {expected}，实际 {overall}")
        finally:
            with self._lock:
                self._rehash_ids.discard(task_id)

    async def _estimate_async(
        self,
        spec: TaskSpec,
        *,
        on_progress=None,
        cancel_event: threading.Event | None = None,
    ) -> Estimate:
        config = self._make_config(spec)
        open_gate = threading.Event()
        open_gate.set()
        browser_path = spec.browser_path if spec.crawl_engine == "browser" else ""
        profile_dir = self.paths.data_dir / "browser-profiles" / ("scan-" + secrets.token_hex(6))
        estimator = Estimator(
            engine_factory=lambda cfg: self._make_engine(
                cfg, open_gate, spec.excluded_urls,
                browser_path=browser_path, browser_profile_dir=profile_dir,
            )
        )
        return await estimator.estimate(config, on_progress=on_progress, cancel_event=cancel_event)

    def estimate_spec(
        self,
        spec: TaskSpec,
        *,
        on_progress=None,
        cancel_event: threading.Event | None = None,
    ) -> Estimate:
        spec = self._validate_spec(spec)
        try:
            return asyncio.run(self._estimate_async(spec, on_progress=on_progress, cancel_event=cancel_event))
        except EstimateError as exc:
            raise ServiceError(str(exc)) from exc

    def _make_engine(
        self,
        config: CrawlConfig,
        gate: threading.Event,
        excluded_urls: tuple[str, ...] | list[str] = (),
        *,
        browser_path: str = "",
        browser_profile_dir: Path | None = None,
    ) -> CrawlEngine:
        _transport_started = _bench.now()
        inner = HttpxTransport.from_config(config)
        _bench.record("pre.http_client", _bench.now() - _transport_started)
        if browser_path:
            from archiver.browser_transport import BrowserTransport

            inner = BrowserTransport(
                browser_path,
                browser_profile_dir or (self.paths.data_dir / "browser-profiles" / secrets.token_hex(6)),
                inner,
                timeout_seconds=config.timeout_seconds,
                max_bytes=config.max_response_bytes,
            )
        transport = _PauseGateTransport(inner, gate)
        return CrawlEngine(
            transport,
            ProtegoRobotsParser(),
            resolver=self._resolver,
            allow_loopback_for_tests=self._allow_loopback,
            excluded_urls=excluded_urls,
        )

    def prescan(self, start_url: str, path_prefix: str | None = None, *, source: str = "extension") -> EstimateTicket:
        del source
        settings = self.settings
        spec = TaskSpec(
            start_url=start_url,
            path_prefix=path_prefix,
            output_dir=resolve_default_output_dir(settings, self.paths),
            name="",
            container=settings.output_format if settings.output_format in {"zip", "folder"} else "zip",
            max_depth=settings.max_depth,
            max_pages=settings.max_pages,
            request_interval_seconds=settings.request_interval_seconds,
            page_concurrency=settings.page_concurrency,
            resource_concurrency=settings.resource_concurrency,
            crawl_engine=settings.crawl_engine,
            external_engine=settings.external_engine,
            external_engine_path=settings.external_engine_path,
            external_output_mode=settings.external_output_mode,
            browser_path=settings.browser_path,
            ignore_robots=settings.ignore_robots,
            expert_mode=settings.expert_mode_enabled,
            full_mode=settings.full_mode_enabled,
            archive_mode="mirror" if settings.full_mode_enabled and settings.preserve_style and str(getattr(settings, "default_content_format", "html")) == "html" else "clean",
            keep_images=settings.keep_images,
            keep_fonts=settings.keep_fonts,
        )
        spec = self._validate_spec(spec)
        try:
            estimate = self.estimate_spec(spec)
        except Exception as exc:
            if isinstance(exc, ServiceError):
                raise
            raise ServiceError(f"pre-scan failed: {type(exc).__name__}: {exc}") from exc
        estimate_id = secrets.token_hex(8)
        now = time.monotonic()
        with self._lock:
            self._pending_estimates = {k: v for k, v in self._pending_estimates.items() if now - v[0] < 3600}
            self._pending_estimates[estimate_id] = (now, estimate, spec)
        return EstimateTicket(estimate_id=estimate_id, estimate=estimate)

    def start_estimate(self, estimate_id: str) -> str:
        with self._condition:
            pending = self._pending_estimates.pop(estimate_id, None)
            if pending is None:
                raise KeyError(estimate_id)
            _, _, spec = pending
        record = self.enqueue(spec, immediate=True)
        with self._lock:
            self._latest_task_id = record.id
            self._latest_estimate_id = estimate_id
        return record.id

    @property
    def progress(self) -> JobProgress:
        with self._lock:
            record = self._records.get(self._latest_task_id)
            if record is None:
                return JobProgress()
            status = record.effective_status()
            mapped = {"queued": "queued", "running": "running", "paused": "running", "completed": "succeeded", "stopped": "failed", "failed": "failed", "missing": "failed"}.get(status, status)
            return JobProgress(
                status=mapped,
                phase=record.phase,
                current=record.current,
                total=record.total,
                message="",
                error=record.error or ("task stopped" if record.status == "stopped" else ""),
                result_path=record.result_path,
                page_count=record.pages,
                estimate_id=self._latest_estimate_id,
            )

    def wait_idle(self, timeout: float = 30.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if not self._pending and not any(r.status in {"running", "paused"} for r in self._records.values()):
                    return True
            time.sleep(0.03)
        return False

    def clear_cache(self) -> dict:
        """Clear only WebView/cache/temp locations inside the app home (never settings/tasks/output)."""

        data = self.paths.data_dir
        candidates = [
            self.paths.root / "cache",
            data / "cache",
            data / "tmp",
            data / "webview2-v0.9.1" / "EBWebView" / "Default" / "Cache",
            data / "webview2-v0.9.1" / "EBWebView" / "Default" / "Code Cache",
            data / "webview2-v0.9.1" / "EBWebView" / "Default" / "GPUCache",
        ]
        existing = [path for path in candidates if path.exists()]
        self.write_log("清空缓存候选: " + (", ".join(str(path) for path in existing) if existing else "(无)"))
        removed: list[str] = []
        skipped: list[str] = []
        for path in existing:
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
                removed.append(str(path))
            except OSError:
                skipped.append(str(path))
        self.write_log(f"清空缓存完成：删除 {len(removed)} 项，跳过 {len(skipped)} 项（占用中）")
        return {"ok": True, "removed": len(removed), "skipped": len(skipped)}

    def close(self) -> None:
        self.stop_all()
        with self._condition:
            self._closed = True
            self._condition.notify_all()
        self._worker.join(timeout=2.0)

    def _worker_loop(self) -> None:
        while True:
            with self._condition:
                while not self._pending and not self._closed:
                    self._condition.wait(timeout=0.5)
                if self._closed and not self._pending:
                    return
                task_id = self._pending.popleft()
                record = self._records.get(task_id)
                runtime = self._runtimes.get(task_id)
                if record is None or runtime is None or record.status != "queued" or not runtime.start_requested:
                    continue
                self._records[task_id] = replace(record, status="running", phase="crawl", current=0, total=record.max_pages, error="", result_path="")
                runtime.gate.set()
                self._log(task_id, "后台任务启动")
            try:
                if record.crawl_engine == "external" and not runtime.repackage:
                    self._run_external_task(task_id, runtime)
                else:
                    asyncio.run(self._run_task(task_id, runtime))
            except _TaskStopped:
                self._mutate(task_id, status="stopped", phase="stopped")
                self._log(task_id, "任务已停止")
            except Exception as exc:
                message = f"{type(exc).__name__}: {exc}"[:600]
                self._mutate(task_id, status="failed", phase="error", error=message, error_code=classify_error(message))
                self._log(task_id, "失败：" + message)
            finally:
                runtime.loop = None

    async def _wait_for_gate(self, runtime: _Runtime) -> None:
        while not runtime.gate.is_set():
            if self._runtime_cancelled(runtime):
                raise _TaskStopped()
            await asyncio.sleep(0.05)

    @staticmethod
    def _runtime_cancelled(runtime: _Runtime) -> bool:
        return runtime.cancel_event.is_set() or runtime.token.is_cancelled()

    async def _run_mirror_task(
        self, task_id: str, runtime: _Runtime, record: TaskRecord, config: CrawlConfig,
        pages: list, cache, preloaded_assets: list[tuple[str, str, bytes]], *,
        download_allowed: bool, link_reports: tuple[dict, ...] = (),
    ) -> None:
        from archiver.mirror import MirrorArchiver, MirrorIntegrityError
        from archiver.exporting.hashing import HashingCancelled, hash_output_detailed

        reports = tuple(dict(item) for item in link_reports)
        samples = _aggregate_link_samples(reports)
        self._mutate(task_id, phase="assets", current=0, total=0, current_url="", link_reports=reports, link_samples=samples)
        aggregate = {
            key: sum(int(item.get(key, 0) or 0) for item in reports)
            for key in ("found", "accepted", "out_of_scope", "out_of_domain", "out_of_prefix", "depth_limited", "duplicate", "excluded", "robots_blocked", "max_pages_limited", "static_resource")
        }
        self._log(task_id, f"链接发现汇总（{len(reports)} 页）：发现 {aggregate['found']}，纳入候选 {aggregate['accepted']}，超深度 {aggregate['depth_limited']}，外域 {aggregate['out_of_scope']}，已访问 {aggregate['duplicate']}，robots不允许 {aggregate['robots_blocked']}，排除 {aggregate['excluded']}，静态资源 {aggregate['static_resource']}，页数上限 {aggregate['max_pages_limited']}")
        self._log(task_id, f"范围确认：effective_path_prefix={record.path_prefix or '自动推断'}；最大深度={config.max_depth}；页数上限={config.max_pages}；out_of_domain={aggregate.get('out_of_domain', 0)}；out_of_prefix={aggregate.get('out_of_prefix', 0)}")
        for _sample_key, _sample_label in (("out_of_domain", "外域"), ("out_of_prefix", "越前缀"), ("depth_limited", "超深度"), ("max_pages_limited", "超页数"), ("static_resource", "静态资源")):
            if samples.get(_sample_key):
                self._log(task_id, f"{_sample_label}样本（最多20）：" + " | ".join(samples[_sample_key]))
        for item in reports[:24]:
            self._log(task_id, f"链接报告 {item.get('url')}：发现 {item.get('found', 0)}，纳入 {item.get('accepted', 0)}，超深度 {item.get('depth_limited', 0)}，外域 {item.get('out_of_scope', 0)}，已访问 {item.get('duplicate', 0)}，robots {item.get('robots_blocked', 0)}，静态资源 {item.get('static_resource', 0)}，页数上限 {item.get('max_pages_limited', 0)}，排除 {item.get('excluded', 0)}")
        builder = MirrorArchiver(
            config, cache=cache, allow_loopback_for_tests=self._allow_loopback, resolver=self._resolver,
            preloaded_assets=preloaded_assets, download_allowed=download_allowed,
            cancel_check=lambda: self._runtime_cancelled(runtime),
        )
        try:
            with _bench.timer("mirror.build"):
                mirror = await builder.build(
                    pages, output_dir=Path(record.output_dir),
                    output_name=None if (runtime.repackage or runtime.resources_only) else (record.output_name or None),
                    container=record.container,
                )
        except asyncio.CancelledError as exc:
            raise _TaskStopped() from exc
        except MirrorIntegrityError as exc:
            self._mutate(task_id, integrity_ok=False, integrity_report=exc.report, link_reports=reports, cache_ready=cache.has_pages())
            self._log(task_id, "归档完整性自检失败：" + str(exc)[:900])
            raise ServiceError(str(exc)) from exc
        if self._runtime_cancelled(runtime):
            raise _TaskStopped()
        self._mutate(
            task_id, phase="hash", current=0, total=1, cache_ready=True,
            integrity_ok=mirror.integrity_ok, integrity_report=mirror.report,
            asset_downloaded=tuple(mirror.downloaded_urls), asset_skipped=tuple(mirror.skipped_events),
            asset_failed=tuple(mirror.failed_events), link_reports=reports,
        )
        try:
            _hash_started = _bench.now()
            try:
                sha256_hex, file_hashes = hash_output_detailed(
                    mirror.path,
                    on_progress=lambda cur, tot: self._mutate(task_id, phase="hash", current=cur, total=tot),
                    cancelled=lambda: self._runtime_cancelled(runtime),
                )
            finally:
                _bench.record("hash.total", _bench.now() - _hash_started)
        except HashingCancelled as exc:
            raise _TaskStopped() from exc
        if self._runtime_cancelled(runtime):
            raise _TaskStopped()
        _bench.set_counter("hash.files", len(file_hashes))
        expected = record.expected_sha256.strip().lower()
        hash_match = (sha256_hex.lower() == expected) if expected else None
        file_list = tuple((name, size) for name, size, _digest in file_hashes)
        size_bytes = mirror.path.stat().st_size if mirror.path.is_file() else sum(item[1] for item in file_hashes)
        incomplete_count = len(mirror.missing_resources)
        structural_ok = bool(mirror.report.get("structural_ok", not mirror.integrity_errors))
        final_status = "completed" if structural_ok else "failed"
        final_error = "" if structural_ok else f"ServiceError: integrity_failed: structural errors in archive: {mirror.integrity_errors[:3]}"
        final_error_code = "" if structural_ok else "integrity_failed"
        self._mutate(
            task_id, status=final_status, phase="done", current=1, total=1,
            pages=mirror.page_count, size_bytes=size_bytes, result_path=str(mirror.path),
            name=(record.name if record.output_name else mirror.archive_name), error=final_error, error_code=final_error_code,
            sha256=sha256_hex, hash_match=hash_match, file_list=file_list, file_hashes=file_hashes,
            current_url="", staging_path="", cache_ready=True, integrity_ok=mirror.integrity_ok,
            integrity_report=mirror.report, link_reports=reports,
        )
        self._log(
            task_id,
            f"镜像归档{'完成' if mirror.integrity_ok else '已生成但不完整'}：{mirror.path}；页面 {mirror.page_count}，类型统计 {mirror.counts}，生成 {mirror.generated_bytes} 字节，下载 {mirror.downloaded_bytes} 字节；缺失/外部未收录 {len(mirror.missing_resources)}，跳过 {len(mirror.skipped_resources)}；完整性自检 {'通过' if mirror.integrity_ok else '未通过（不标记成功）'}",
        )
        self._log(task_id, f"整体 SHA-256 {sha256_hex}；本地产物指纹（非源站官方校验值）")
        status_counts = mirror.report.get("resource_status_counts", {})
        self._log(task_id, f"资源状态统计：成功 {status_counts.get('success', 0)}，可重试失败 {status_counts.get('retryable_failed', 0)}，不可本地收录 {status_counts.get('unavailable', 0)}，追踪器跳过 {status_counts.get('tracker_skipped', 0)}，占位跳过 {status_counts.get('placeholder_skipped', 0)}，其他失败 {status_counts.get('other_failed', 0)}，外部未收录 {status_counts.get('external_uncollected', 0)}")
        for missing in mirror.missing_resources[:30]:
            self._log(task_id, "缺失/未收录：" + str(missing)[:300])
        for skipped in mirror.skipped_resources[:20]:
            self._log(task_id, "跳过资源：" + str(skipped)[:300])

    @staticmethod
    def _cache_signature(record: TaskRecord) -> str:
        return json.dumps({
            "source_url": record.source_url,
            "path_prefix": record.path_prefix or "",
            "max_depth": record.max_depth,
            "max_pages": record.max_pages,
            "crawl_engine": record.crawl_engine,
            "preserve_style": record.preserve_style,
            "content_format": record.content_format,
            "keep_images": record.keep_images,
            "keep_fonts": record.keep_fonts,
            "ignore_robots": record.ignore_robots,
            "expert_mode": record.expert_mode,
            "full_mode": record.full_mode,
            "archive_mode": record.archive_mode,
            "excluded_urls": list(record.excluded_urls),
        }, ensure_ascii=False, sort_keys=True)

    async def _run_task(self, task_id: str, runtime: _Runtime) -> None:
        runtime.loop = asyncio.get_running_loop()
        _task_started = _bench.now()
        record = self.get_task(task_id)
        if record is None:
            return
        spec = TaskSpec(
            start_url=record.source_url,
            path_prefix=record.path_prefix,
            output_dir=record.output_dir,
            name=record.output_name,
            container=record.container,
            max_depth=record.max_depth,
            max_pages=record.max_pages,
            request_interval_seconds=record.request_interval_seconds,
            page_concurrency=record.page_concurrency,
            resource_concurrency=record.resource_concurrency,
            crawl_engine=record.crawl_engine,
            external_engine=record.external_engine,
            external_engine_path=record.external_engine_path,
            external_output_mode=record.external_output_mode,
            browser_path=record.browser_path,
            ignore_robots=record.ignore_robots,
            expert_mode=record.expert_mode,
            full_mode=record.full_mode,
            archive_mode=record.archive_mode,
            keep_images=record.keep_images,
            keep_fonts=record.keep_fonts,
            preserve_style=record.preserve_style,
            content_format=record.content_format,
            expected_sha256=record.expected_sha256,
            excluded_urls=record.excluded_urls,
        )
        _config_started = _bench.now()
        config = self._make_config(spec)
        _bench.record("pre.config", _bench.now() - _config_started)
        processed = 0

        def on_event(event) -> None:
            nonlocal processed
            if event.kind is EventKind.RATE_LIMIT_WAIT:
                self._mutate(task_id, phase="wait", current_url=event.url)
                return
            if event.kind in {EventKind.PAGE_FETCHED, EventKind.PAGE_SKIPPED, EventKind.PAGE_FAILED}:
                processed += 1
                self._mutate(
                    task_id,
                    current=processed,
                    total=config.max_pages,
                    phase="crawl",
                    current_url=event.url,
                )

        from .task_cache import CacheIncompleteError, TaskStagingCache

        _cache_open_started = _bench.now()
        cache = TaskStagingCache(
            self.paths.data_dir / "task-cache" / task_id,
            task_id,
            self._cache_signature(record),
        )
        _bench.record("pre.cache_open", _bench.now() - _cache_open_started)
        _cache_check_started = _bench.now()
        if not cache.valid:
            self._log(task_id, "暂存不完整，只能重新开始：" + (cache.invalid_reason or "未知原因"))
            cache.reset()
        _bench.record("pre.cache_check", _bench.now() - _cache_check_started)
        _state_init_started = _bench.now()
        self._mutate(task_id, cache_ready=cache.has_pages())
        _bench.record("pre.state_init", _bench.now() - _state_init_started)
        bundle = None
        if runtime.resources_only:
            if record.crawl_engine == "external" or record.archive_mode != "mirror":
                raise ServiceError("resume_cache_incomplete: resource-only retry requires mirror staging cache")
            try:
                result_pages = cache.load_pages()
                preloaded_assets = cache.load_preloaded_assets()
            except CacheIncompleteError as exc:
                self._log(task_id, "暂存不完整，不能只补资源：" + str(exc))
                raise ServiceError("resume_cache_incomplete: " + str(exc)) from exc
            if not result_pages:
                self._log(task_id, "暂存不完整：没有已保存页面")
                raise ServiceError("resume_cache_incomplete: no cached pages")
            self._log(task_id, f"只补资源：读取本地缓存页面 {len(result_pages)}；已完成资源 {len(preloaded_assets)}；不运行页面抓取")
            await self._run_mirror_task(
                task_id, runtime, record, config, result_pages, cache, preloaded_assets,
                download_allowed=True, link_reports=record.link_reports,
            )
            return
        if runtime.repackage:
            if record.crawl_engine == "external":
                raise ServiceError("resume_cache_incomplete: external engine mode has no local cache")
            try:
                result_pages = cache.load_pages()
                bundle = cache.load_bundle() if record.content_format == "html" else None
            except CacheIncompleteError as exc:
                self._log(task_id, "暂存不完整，只能重新开始：" + str(exc))
                raise ServiceError("resume_cache_incomplete: " + str(exc)) from exc
            if not result_pages:
                self._log(task_id, "暂存不完整：没有已保存页面，只能重新开始")
                raise ServiceError("resume_cache_incomplete: no cached pages")
            if record.archive_mode == "mirror":
                try:
                    mirror_preloaded = cache.load_preloaded_assets()
                except CacheIncompleteError as exc:
                    self._log(task_id, "暂存不完整，只能重新开始：" + str(exc))
                    raise ServiceError("resume_cache_incomplete: " + str(exc)) from exc
                await self._run_mirror_task(
                    task_id, runtime, record, config, result_pages, cache, mirror_preloaded,
                    download_allowed=False, link_reports=record.link_reports,
                )
                return
            if record.content_format == "html":
                missing_style_map = [page.final_url for page in result_pages if page.final_url not in cache.page_styles]
                if missing_style_map:
                    self._log(task_id, f"暂存不完整：{len(missing_style_map)} 个页面的资源映射尚未完成，请使用续抓重试而不是离线重打包")
                    raise ServiceError("resume_cache_incomplete: page resource map is incomplete")
                if bundle is not None:
                    # Older v0.9.0 caches only carried failed manifest entries
                    # (not the full event lists, and no skipped list). Restore
                    # the original task's complete lists once, then persist them.
                    if not cache.failed_events and record.asset_failed:
                        bundle.failed = tuple(record.asset_failed)
                    if not cache.skipped_events and record.asset_skipped:
                        bundle.skipped = tuple(record.asset_skipped)
                    cache.record_asset_results(bundle.downloaded, bundle.skipped, bundle.failed)
                    self._log(
                        task_id,
                        f"本地缓存资源记录：成功 {len(bundle.downloaded)}，跳过 {len(bundle.skipped)}，失败 {len(bundle.failed)}（跳过/失败清单保留）",
                    )

            result = SimpleNamespace(
                pages=tuple(result_pages),
                stop_reason=SimpleNamespace(value="local_repackage"),
            )
            self._log(
                task_id,
                f"仅从本地暂存重新打包（不联网抓取）：页面 {len(result_pages)}，缓存资源 {len(bundle.files) if bundle else 0}",
            )
            self._mutate(task_id, phase="clean", current=0, total=len(result_pages), current_url="", cache_ready=True)
        else:
            resume_pages = []
            preloaded_assets = []
            _resume_check_started = _bench.now()
            if cache.has_pages():
                try:
                    resume_pages = cache.load_pages()
                    preloaded_assets = cache.load_preloaded_assets()
                except CacheIncompleteError as exc:
                    self._log(task_id, "暂存不完整，只能重新开始：" + str(exc))
                    cache.reset()
                    resume_pages, preloaded_assets = [], []
            _bench.record("pre.resume_check", _bench.now() - _resume_check_started)
            if resume_pages:
                processed = len(resume_pages)
                self._log(
                    task_id,
                    f"从本地暂存续抓：已完成页面 {len(resume_pages)}，已完成资源 {len(preloaded_assets)}；只补未完成/失败/缺失 URL",
                )
                self._mutate(task_id, current=processed, total=config.max_pages, cache_ready=True)
            browser_path = record.browser_path if record.crawl_engine == "browser" else ""
            def _cache_page(page) -> None:
                cache.store_page(page)

            _client_build_started = _bench.now()
            engine = self._make_engine(
                config, runtime.gate, record.excluded_urls,
                browser_path=browser_path,
                browser_profile_dir=self.paths.data_dir / "browser-profiles" / task_id,
            )
            _bench.record("pre.client_build", _bench.now() - _client_build_started)
            _bench.record("task.pre_crawl", _bench.now() - _task_started)
            _crawl_started = _bench.now()
            try:
                result = await engine.run(
                    config,
                    cancel_token=runtime.token,
                    on_event=on_event,
                    cached_pages=resume_pages,
                    on_page=_cache_page,
                )
            finally:
                _bench.record("page.crawl", _bench.now() - _crawl_started)
            _after_crawl_started = _bench.now()
            if self._runtime_cancelled(runtime):
                raise _TaskStopped()
            _bench.set_counter("pages.fetched", result.stats.pages_fetched)
            _bench.set_counter("pages.failed", result.stats.pages_failed)
            _bench.set_counter("pages.skipped", result.stats.pages_skipped)
            _bench.set_counter("pages.retries", result.stats.retries)
            _bench.set_counter("pages.requests", result.stats.requests_started)
            if not result.pages:
                detail = ""
                failures = getattr(result, "failures", ())
                if failures:
                    first = failures[0]
                    detail = f" {getattr(first.reason, 'value', first.reason)} {getattr(first, 'message', '')}"
                raise ServiceError(f"crawl produced no HTML pages ({result.stop_reason.value}){detail}")
            if record.archive_mode == "mirror":
                await self._run_mirror_task(
                    task_id, runtime, record, config, list(result.pages), cache, preloaded_assets,
                    download_allowed=True, link_reports=tuple(getattr(result, "link_reports", ())),
                )
                return
            reports = tuple(dict(item) for item in getattr(result, "link_reports", ()) or ())
            if reports:
                aggregate = {
                    key: sum(int(item.get(key, 0) or 0) for item in reports)
                    for key in ("found", "accepted", "out_of_scope", "out_of_domain", "out_of_prefix", "depth_limited", "duplicate", "excluded", "robots_blocked", "max_pages_limited", "static_resource")
                }
                samples = _aggregate_link_samples(reports)
                self._mutate(task_id, link_reports=reports, link_samples=samples)
                self._log(task_id, f"范围确认：effective_path_prefix={record.path_prefix or '自动推断'}；最大深度={config.max_depth}；页数上限={config.max_pages}；out_of_domain={aggregate.get('out_of_domain', 0)}；out_of_prefix={aggregate.get('out_of_prefix', 0)}")
                for _sample_key, _sample_label in (("out_of_domain", "外域"), ("out_of_prefix", "越前缀"), ("depth_limited", "超深度"), ("max_pages_limited", "超页数"), ("static_resource", "静态资源")):
                    if samples.get(_sample_key):
                        self._log(task_id, f"{_sample_label}样本（最多20）：" + " | ".join(samples[_sample_key]))
                for item in reports[:24]:
                    self._log(task_id, f"链接报告 {item.get('url')}：发现 {item.get('found', 0)}，纳入 {item.get('accepted', 0)}，超深度 {item.get('depth_limited', 0)}，外域 {item.get('out_of_scope', 0)}，已访问 {item.get('duplicate', 0)}，robots {item.get('robots_blocked', 0)}，静态资源 {item.get('static_resource', 0)}，页数上限 {item.get('max_pages_limited', 0)}，排除 {item.get('excluded', 0)}")
            _bench.record("task.between_crawl_assets", _bench.now() - _after_crawl_started)
            _assets_block_started = _bench.now()
            # HTML in either output mode may carry bundled same-origin images.
            # Complete mode also keeps same-origin styles; reader mode skips CSS.
            if record.content_format == "html":
                _collector_init_started = _bench.now()
                collector = AssetCollector(
                    config,
                    allow_loopback_for_tests=self._allow_loopback,
                    resolver=self._resolver,
                    gate=runtime.gate,
                    cancelled=lambda: self._runtime_cancelled(runtime),
                    excluded_urls=record.excluded_urls,
                    include_styles=record.preserve_style,
                    keep_images=record.keep_images,
                    keep_fonts=record.keep_fonts,
                    preloaded_assets=preloaded_assets,
                    on_asset=lambda url, archive_path, kind, data, content_type="": cache.store_asset(url, archive_path, kind, data, content_type=content_type),
                    on_asset_failed=lambda url, kind, message: cache.mark_failed(url, kind, message),
                )
                _bench.record("asset.collector_init", _bench.now() - _collector_init_started)
                _pre_collect_state_started = _bench.now()
                self._mutate(task_id, phase="assets", current=0, total=0, current_url="")
                _bench.record("asset.pre_collect_state", _bench.now() - _pre_collect_state_started)
                try:
                    with _bench.timer("asset.collect"):
                        bundle = await collector.collect(result.pages)
                except AssetCollectionCancelled as exc:
                    raise _TaskStopped() from exc
                _post_collect_started = _bench.now()
                _bench.set_counter("assets.downloaded", len(bundle.downloaded))
                _bench.set_counter("assets.skipped", len(bundle.skipped))
                _bench.set_counter("assets.failed", len(bundle.failed))
                _bench.set_counter("assets.files", len(bundle.files))
                _bench.set_counter("assets.bytes", sum(len(value) for value in bundle.files.values()))
                for warning in bundle.warnings[:40]:
                    self._log(task_id, warning)
                self._log(task_id, f"同源资源 {len(bundle.files)} 个，共 {sum(len(value) for value in bundle.files.values())} 字节")
                self._log(
                    task_id,
                    f"资源结果：成功 {len(bundle.downloaded)}，跳过 {len(bundle.skipped)}，失败 {len(bundle.failed)}（软上限仅告警，不拦任务）",
                )
                for label, items in (("跳过", bundle.skipped), ("失败", bundle.failed)):
                    if items:
                        self._log(task_id, f"{label}清单（{len(items)}）：" + " | ".join(str(item) for item in items[:80])[:1800])
                cache.record_asset_results(bundle.downloaded, bundle.skipped, bundle.failed)
                cache.record_page_styles(bundle.page_styles)
                self._mutate(
                    task_id,
                    asset_downloaded=tuple(bundle.downloaded),
                    asset_skipped=tuple(bundle.skipped),
                    asset_failed=tuple(bundle.failed),
                    cache_ready=cache.has_pages(),
                )
                _bench.record("asset.post_collect", _bench.now() - _post_collect_started)
                if self._runtime_cancelled(runtime):
                    raise _TaskStopped()
            else:
                self._mutate(task_id, cache_ready=cache.has_pages())
            _bench.record("task.assets_block", _bench.now() - _assets_block_started)
        plan = build_archive_plan(result.pages, start_url=config.start_url)
        cleaner = PageCleaner()
        cleaned = []
        total_pages = len(result.pages)
        _bench.set_counter("clean.pages", total_pages)
        self._mutate(task_id, phase="clean", current=0, total=total_pages)
        _clean_started = _bench.now()
        for index, raw_page in enumerate(result.pages, start=1):
            await self._wait_for_gate(runtime)
            if self._runtime_cancelled(runtime):
                raise _TaskStopped()
            page_style = bundle.page_styles.get(normalize_http_url(raw_page.final_url).url) if bundle else None
            with _bench.timer("clean.item"):
                cleaned.append(
                    cleaner.clean(
                        raw_page,
                        archive_path=plan.link_paths[raw_page.final_url],
                        archive_paths=plan.link_paths,
                        preserve_style=record.preserve_style,
                        asset_map=bundle.url_to_path if bundle else None,
                        stylesheets=page_style.stylesheets if page_style else (),
                    )
                )
            self._mutate(
                task_id, current=index, total=total_pages, phase="clean", current_url=raw_page.final_url
            )
        _bench.record("clean.total", _bench.now() - _clean_started)
        await self._wait_for_gate(runtime)
        if self._runtime_cancelled(runtime):
            raise _TaskStopped()
        self._mutate(task_id, phase="export", current=0, total=1, current_url="")
        settings = self.settings
        exporter = ArchiveExporter(output_root=Path(record.output_dir))
        actual_format = record.content_format
        _export_started = _bench.now()
        try:
            export_result = exporter.export(
                plan,
                cleaned,
                format=ExportFormat(record.container),
                output_name=None if runtime.repackage else (record.output_name or None),
                locale=settings.language,
                unicode_name=True,
                assets=bundle.files if bundle is not None else None,
                content_format=actual_format,
                preserve_staging_on_error=actual_format == "html",
            )
        except Exception as exc:
            if actual_format == "html":
                staging = getattr(exc, "staging_path", "")
                if staging:
                    self._mutate(task_id, staging_path=staging)
                detail = f"{type(exc).__name__}: {exc}"
                self._log(task_id, f"本地打包失败：{detail}；暂存保留：{staging or '(未创建/已清理)'}"[:1500])
                raise ServiceError(f"packaging_failed: {detail}") from exc
            self._log(
                task_id,
                f"{actual_format} 转换/导出失败，保留 HTML 并继续：{type(exc).__name__}: {exc}"[:500],
            )
            actual_format = "html"
            self._mutate(task_id, content_format="html")
            export_result = exporter.export(
                plan,
                cleaned,
                format=ExportFormat(record.container),
                output_name=None if runtime.repackage else (record.output_name or None),
                locale=settings.language,
                unicode_name=True,
                assets=None,
                content_format="html",
                preserve_staging_on_error=True,
            )
        _bench.record("export.total", _bench.now() - _export_started)
        def _remove_cancelled_output() -> None:
            try:
                if export_result.path.is_dir():
                    shutil.rmtree(export_result.path, ignore_errors=True)
                elif export_result.path.exists():
                    export_result.path.unlink()
            except OSError:
                pass

        if self._runtime_cancelled(runtime):
            _remove_cancelled_output()
            raise _TaskStopped()
        from archiver.exporting.hashing import HashingCancelled, hash_output_detailed

        self._mutate(task_id, phase="hash", current=0, total=1, current_url="")
        _hash_started = _bench.now()
        try:
            sha256_hex, file_hashes = hash_output_detailed(
                export_result.path,
                on_progress=lambda current, total: self._mutate(
                    task_id, phase="hash", current=current, total=total
                ),
                cancelled=lambda: self._runtime_cancelled(runtime),
            )
            _bench.record("hash.total", _bench.now() - _hash_started)
        except HashingCancelled as exc:
            _remove_cancelled_output()
            raise _TaskStopped() from exc
        if self._runtime_cancelled(runtime):
            _remove_cancelled_output()
            raise _TaskStopped()
        expected = record.expected_sha256.strip().lower()
        _bench.set_counter("hash.files", len(file_hashes))
        hash_match = (sha256_hex.lower() == expected) if expected else None
        file_list = tuple((name, size) for name, size, _digest in file_hashes)
        if export_result.path.is_file():
            size_bytes = export_result.path.stat().st_size
        else:
            size_bytes = sum(p.stat().st_size for p in export_result.path.rglob("*") if p.is_file())
        self._mutate(
            task_id,
            status="completed",
            phase="done",
            current=1,
            total=1,
            pages=export_result.page_count,
            size_bytes=size_bytes,
            result_path=str(export_result.path),
            name=(record.name if record.output_name else export_result.archive_name),
            error="",
            sha256=sha256_hex,
            hash_match=hash_match,
            file_list=file_list,
            file_hashes=file_hashes,
            current_url="",
            error_code="",
            staging_path="",
        )
        self._log(task_id, f"完成，输出 {export_result.path}，共 {export_result.page_count} 页，SHA-256 {sha256_hex}")
        self._log(task_id, f"已记录 {len(file_hashes)} 个生成文件的 SHA-256，整包哈希 {sha256_hex}")
        self._log(task_id, "哈希为本地产物指纹（本次抓取/清洗/打包所生成文件的完整性记录），不是源站官方校验值；未输入自定义预期值时无需与任何网上哈希比较。")
        if hash_match is False:
            self._log(task_id, f"SHA-256 不一致：预期 {expected}，实际 {sha256_hex}")
        _bench.record("task.total", _bench.now() - _task_started)

    # ------------------------------------------------ experimental external engine
    def _run_external_task(self, task_id: str, runtime: _Runtime) -> None:
        record = self.get_task(task_id)
        if record is None:
            return
        if not self.settings.full_mode_enabled:
            raise ServiceError("full_mode_required")
        from .engines import build_external_command, validate_exe

        exe_path = record.external_engine_path.strip().strip('"')
        if not validate_exe(exe_path):
            raise ServiceError("external_engine_path_required")
        output_dir = Path(record.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        staging_parent = output_dir / ".staging"
        staging_parent.mkdir(parents=True, exist_ok=True)
        token = secrets.token_hex(6)
        staging = staging_parent / token
        mirror_dir = staging / "mirror"
        mirror_dir.mkdir(parents=True, exist_ok=True)
        command = build_external_command(
            engine=record.external_engine,
            exe_path=exe_path,
            start_url=record.source_url,
            output_dir=mirror_dir,
            max_depth=record.max_depth,
            max_pages=record.max_pages,
            interval=record.request_interval_seconds,
            ignore_robots=record.ignore_robots,
        )
        self._mutate(task_id, phase="external", current=0, total=1, current_url=record.source_url)
        self._log(
            task_id,
            f"启动外部镜像引擎 {record.external_engine}：{exe_path}；输出={record.external_output_mode}；"
            + ("忽略robots=是（用户显式开启）" if record.ignore_robots else "遵守robots"),
        )
        self._log(task_id, "外部引擎参数: " + " ".join(command[1:]))
        output_lines: list[str] = []
        try:
            process = subprocess.Popen(
                command,
                cwd=str(mirror_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            runtime.process = process
            reader = threading.Thread(target=self._drain_process_output, args=(process, output_lines), daemon=True)
            reader.start()
            while process.poll() is None:
                if self._runtime_cancelled(runtime):
                    try:
                        process.terminate()
                    except Exception:
                        pass
                    raise _TaskStopped()
                time.sleep(0.1)
            reader.join(timeout=2.0)
            return_code = process.returncode
            runtime.process = None
            for line in output_lines[-8:]:
                if line.strip():
                    self._log(task_id, f"[外部引擎] {line[:300]}")
            if return_code != 0:
                raise ServiceError(f"external_engine_failed: exit code {return_code}")
            if self._runtime_cancelled(runtime):
                raise _TaskStopped()
            files = [p for p in mirror_dir.rglob("*") if p.is_file()]
            if not files:
                raise ServiceError("external_engine_empty: external engine produced no files")
            self._log(task_id, f"外部引擎完成：镜像 {len(files)} 个文件")
            if record.external_output_mode == "mirror":
                final_path = self._publish_mirror(output_dir, mirror_dir, record)
                self._mutate(task_id, phase="hash", current=0, total=1, current_url="")
                from archiver.exporting.hashing import HashingCancelled, hash_output_detailed

                try:
                    sha256_hex, file_hashes = hash_output_detailed(
                        final_path,
                        on_progress=lambda cur, tot: self._mutate(task_id, phase="hash", current=cur, total=tot),
                        cancelled=lambda: self._runtime_cancelled(runtime),
                    )
                except HashingCancelled as exc:
                    shutil.rmtree(final_path, ignore_errors=True)
                    raise _TaskStopped() from exc
                if self._runtime_cancelled(runtime):
                    shutil.rmtree(final_path, ignore_errors=True)
                    raise _TaskStopped()
                file_list = tuple((name, size) for name, size, _sha in file_hashes)
                size_bytes = sum(item[1] for item in file_hashes)
                page_count = sum(1 for name, _size, _sha in file_hashes if name.lower().endswith((".html", ".htm")))
                self._mutate(
                    task_id, status="completed", phase="done", current=1, total=1,
                    pages=page_count, size_bytes=size_bytes, result_path=str(final_path),
                    name=(record.name if record.output_name else final_path.name), error="", error_code="",
                    sha256=sha256_hex, hash_match=None, file_list=file_list, file_hashes=file_hashes, current_url="",
                )
                self._log(task_id, f"纯镜像保留完成：{final_path}，{len(file_list)} 个文件，SHA-256 {sha256_hex}")
                return
            self._process_mirror_with_existing_pipeline(task_id, runtime, record, mirror_dir, output_dir)
        finally:
            runtime.process = None
            shutil.rmtree(staging, ignore_errors=True)
            try:
                staging_parent.rmdir()
            except OSError:
                pass

    @staticmethod
    def _drain_process_output(process: subprocess.Popen, lines: list[str]) -> None:
        if process.stdout is None:
            return
        try:
            for line in process.stdout:
                lines.append(line.rstrip())
                if len(lines) > 200:
                    del lines[:100]
        except Exception:
            pass

    @staticmethod
    def _publish_mirror(output_dir: Path, mirror_dir: Path, record: TaskRecord) -> Path:
        base = record.output_name or (urlsplit(record.source_url).hostname or "mirror")
        ArchiveExporter._validate_archive_name(base, allow_unicode=True)
        candidate = output_dir / base
        suffix = 1
        while candidate.exists():
            candidate = output_dir / f"{base}-{suffix}"
            suffix += 1
        os.replace(mirror_dir, candidate)
        return candidate

    def _process_mirror_with_existing_pipeline(
        self, task_id: str, runtime: _Runtime, record: TaskRecord, mirror_dir: Path, output_dir: Path
    ) -> None:
        from archiver.cleaning import PageCleaner
        from archiver.crawler.models import RawPage
        from archiver.exporting import ArchiveExporter, ExportFormat, build_archive_plan
        from archiver.exporting.hashing import HashingCancelled, hash_output_detailed

        html_files = sorted(
            p for p in mirror_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".html", ".htm"}
        )[: record.max_pages]
        if not html_files:
            raise ServiceError("external_engine_no_html: mirror has no HTML pages to clean")
        pages: list[RawPage] = []
        for index, path in enumerate(html_files):
            relative = path.relative_to(mirror_dir).as_posix()
            synthetic = f"https://mirror.local/{index}/{relative}"
            pages.append(
                RawPage(
                    requested_url=synthetic,
                    final_url=synthetic,
                    depth=0,
                    status_code=200,
                    content_type="text/html",
                    charset="utf-8",
                    body=path.read_bytes(),
                )
            )
        plan = build_archive_plan(pages, start_url=pages[0].final_url)
        cleaner = PageCleaner()
        cleaned = []
        total = len(pages)
        self._mutate(task_id, phase="clean", current=0, total=total, current_url="")
        for index, page in enumerate(pages, start=1):
            if self._runtime_cancelled(runtime):
                raise _TaskStopped()
            cleaned.append(
                cleaner.clean(
                    page,
                    archive_path=plan.link_paths[page.final_url],
                    archive_paths=plan.link_paths,
                    preserve_style=False,
                )
            )
            self._mutate(task_id, phase="clean", current=index, total=total)
        if self._runtime_cancelled(runtime):
            raise _TaskStopped()
        self._mutate(task_id, phase="export", current=0, total=1)
        exporter = ArchiveExporter(output_root=output_dir)
        export_result = exporter.export(
            plan,
            cleaned,
            format=ExportFormat(record.container),
            output_name=record.output_name or None,
            locale=self.settings.language,
            unicode_name=True,
            content_format=record.content_format,
        )
        if self._runtime_cancelled(runtime):
            if export_result.path.is_dir():
                shutil.rmtree(export_result.path, ignore_errors=True)
            elif export_result.path.exists():
                export_result.path.unlink(missing_ok=True)
            raise _TaskStopped()
        self._mutate(task_id, phase="hash", current=0, total=1)
        try:
            sha256_hex, file_hashes = hash_output_detailed(
                export_result.path,
                on_progress=lambda cur, tot: self._mutate(task_id, phase="hash", current=cur, total=tot),
                cancelled=lambda: self._runtime_cancelled(runtime),
            )
        except HashingCancelled as exc:
            if export_result.path.is_dir():
                shutil.rmtree(export_result.path, ignore_errors=True)
            elif export_result.path.exists():
                export_result.path.unlink(missing_ok=True)
            raise _TaskStopped() from exc
        file_list = tuple((name, size) for name, size, _sha in file_hashes)
        size_bytes = (
            export_result.path.stat().st_size
            if export_result.path.is_file()
            else sum(item[1] for item in file_hashes)
        )
        self._log(
            task_id,
            f"外部镜像后继续清洗/打包/哈希完成：{export_result.path}，{export_result.page_count} 页，SHA-256 {sha256_hex}",
        )
        self._mutate(
            task_id, status="completed", phase="done", current=1, total=1,
            pages=export_result.page_count, size_bytes=size_bytes, result_path=str(export_result.path),
            name=(record.name if record.output_name else export_result.archive_name), error="", error_code="",
            sha256=sha256_hex, hash_match=None, file_list=file_list, file_hashes=file_hashes, current_url="",
        )
