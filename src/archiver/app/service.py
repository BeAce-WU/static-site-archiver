"""Application service: settings, bounded pre-scan and background full jobs."""

from __future__ import annotations

import asyncio
import secrets
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from archiver.cleaning import PageCleaner
from archiver.crawler.config import CrawlConfig
from archiver.crawler.models import EventKind
from archiver.crawler.url_policy import AddressResolver, resolve_socket_addresses
from archiver.estimator import Estimate, EstimateError, Estimator, default_engine_factory
from archiver.exporting import ArchiveExporter, ExportFormat

from .settings import AppPaths, Settings, SettingsError, SettingsStore


class ServiceError(RuntimeError):
    pass


class ServiceBusyError(ServiceError):
    pass


@dataclass(frozen=True, slots=True)
class JobProgress:
    status: str = "idle"
    phase: str = ""
    current: int = 0
    total: int = 0
    message: str = ""
    error: str = ""
    result_path: str = ""
    page_count: int = 0
    estimate_id: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "phase": self.phase,
            "current": self.current,
            "total": self.total,
            "message": self.message,
            "error": self.error,
            "result_path": self.result_path,
            "page_count": self.page_count,
            "estimate_id": self.estimate_id,
        }


@dataclass(frozen=True, slots=True)
class EstimateTicket:
    estimate_id: str
    estimate: Estimate


class AppService:
    """Portable, thread-safe application core used by both UI and local API."""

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
        self._lock = threading.RLock()
        self._pending: dict[str, tuple[float, Estimate]] = {}
        self._progress = JobProgress()
        self._on_update: Callable[[], None] | None = None
        self._worker: threading.Thread | None = None
        self._allow_loopback = allow_loopback_for_tests
        self._resolver = resolver
        self._engine_factory = default_engine_factory(
            allow_loopback_for_tests=allow_loopback_for_tests,
            resolver=resolver,
        )
        self._estimator = Estimator(engine_factory=self._engine_factory)

    @property
    def settings(self) -> Settings:
        with self._lock:
            return self._settings

    @property
    def progress(self) -> JobProgress:
        with self._lock:
            return self._progress

    def set_on_update(self, callback: Callable[[], None] | None) -> None:
        with self._lock:
            self._on_update = callback

    def _notify(self) -> None:
        callback = self._on_update
        if callback is not None:
            try:
                callback()
            except Exception:
                pass

    def _update(self, **changes: object) -> None:
        with self._lock:
            self._progress = replace(self._progress, **changes)
        self._notify()

    def update_settings(self, settings: Settings) -> Settings:
        try:
            saved = self._store.save(settings)
        except (SettingsError, OSError) as exc:
            raise ServiceError(str(exc)) from exc
        with self._lock:
            self._settings = saved
        return saved

    def _config_for(self, start_url: str, path_prefix: str | None, settings: Settings) -> CrawlConfig:
        try:
            return CrawlConfig(
                start_url=start_url.strip(),
                path_prefix=path_prefix.strip() if path_prefix and path_prefix.strip() else None,
                max_depth=settings.max_depth,
                max_pages=settings.max_pages,
                request_interval_seconds=settings.request_interval_seconds,
                timeout_seconds=15.0,
            )
        except ValueError as exc:
            raise ServiceError(str(exc)) from exc

    def prescan(
        self,
        start_url: str,
        path_prefix: str | None = None,
        *,
        source: str = "desktop",
    ) -> EstimateTicket:
        """Blocking bounded pre-scan; call from a worker thread or HTTP handler."""

        del source  # accepted for callers/telemetry without persisting request data
        settings = self.settings
        config = self._config_for(start_url, path_prefix, settings)
        try:
            estimate = asyncio.run(self._estimator.estimate(config))
        except EstimateError as exc:
            raise ServiceError(str(exc)) from exc
        except Exception as exc:
            raise ServiceError(f"pre-scan failed: {type(exc).__name__}: {exc}") from exc
        estimate_id = secrets.token_hex(8)
        now = time.monotonic()
        with self._lock:
            self._pending = {
                key: value
                for key, value in self._pending.items()
                if now - value[0] < 3600
            }
            self._pending[estimate_id] = (now, estimate)
        return EstimateTicket(estimate_id=estimate_id, estimate=estimate)

    def start_estimate(self, estimate_id: str) -> str:
        with self._lock:
            if self._progress.status == "running":
                raise ServiceBusyError("another archive job is already running")
            pending = self._pending.pop(estimate_id, None)
            if pending is None:
                raise KeyError(estimate_id)
            _, estimate = pending
            settings = self._settings
            output_format = settings.output_format
            output_subdir = settings.output_subdir
            locale = settings.language
            self._progress = JobProgress(
                status="running",
                phase="crawl",
                message="starting",
                estimate_id=estimate_id,
            )
            worker = threading.Thread(
                target=self._worker_main,
                args=(estimate, estimate_id, output_format, output_subdir, locale),
                name="archiver-job",
                daemon=True,
            )
            self._worker = worker
        self._notify()
        worker.start()
        return estimate_id

    def wait_for_job(self, timeout: float | None = None) -> bool:
        worker = self._worker
        if worker is not None:
            worker.join(timeout)
            return not worker.is_alive()
        return True

    def _worker_main(
        self,
        estimate: Estimate,
        estimate_id: str,
        output_format: str,
        output_subdir: str,
        locale: str,
    ) -> None:
        try:
            result = asyncio.run(
                self._run_full_job(
                    estimate,
                    estimate_id,
                    output_format,
                    output_subdir,
                    locale,
                )
            )
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"[:600]
            self._update(status="failed", phase="error", error=message, message="failed")
            return
        self._update(
            status="succeeded",
            phase="done",
            message="done",
            result_path=str(result.path),
            page_count=result.page_count,
            error="",
        )

    async def _run_full_job(
        self,
        estimate: Estimate,
        estimate_id: str,
        output_format: str,
        output_subdir: str,
        locale: str,
    ):
        config = estimate.config
        processed = 0

        def on_event(event) -> None:
            nonlocal processed
            if event.kind in {EventKind.PAGE_FETCHED, EventKind.PAGE_SKIPPED, EventKind.PAGE_FAILED}:
                processed += 1
                self._update(
                    status="running",
                    phase="crawl",
                    current=processed,
                    total=config.max_pages,
                    message=event.kind.value,
                    estimate_id=estimate_id,
                )

        engine = self._engine_factory(config)
        crawl_result = await engine.run(config, on_event=on_event)
        if not crawl_result.pages:
            raise ServiceError(f"crawl produced no HTML pages ({crawl_result.stop_reason.value})")
        plan = build_archive_plan_from_pages(crawl_result.pages, config.start_url)
        cleaner = PageCleaner()
        cleaned = []
        total_pages = len(crawl_result.pages)
        self._update(status="running", phase="clean", current=0, total=total_pages, estimate_id=estimate_id)
        for index, raw_page in enumerate(crawl_result.pages, start=1):
            cleaned.append(
                cleaner.clean(
                    raw_page,
                    archive_path=plan.link_paths[raw_page.final_url],
                    archive_paths=plan.link_paths,
                )
            )
            self._update(status="running", phase="clean", current=index, total=total_pages, estimate_id=estimate_id)
        self._update(status="running", phase="export", current=0, total=1, estimate_id=estimate_id)
        exporter = ArchiveExporter(workspace_root=self.paths.root)
        result = exporter.export(
            plan,
            cleaned,
            format=ExportFormat(output_format),
            output_subdir=output_subdir,
            locale=locale,
        )
        self._update(status="running", phase="export", current=1, total=1, estimate_id=estimate_id)
        return result


def build_archive_plan_from_pages(pages, start_url: str):
    from archiver.exporting import build_archive_plan

    return build_archive_plan(pages, start_url=start_url)
