"""Modern pywebview/WebView2 desktop front-end for StaticSiteArchiver v0.6."""

from __future__ import annotations

import argparse
import ctypes
import os
import secrets
import sys
import threading
import time
import traceback
from dataclasses import replace
from pathlib import Path

from archiver import bench as _bench
from archiver.exporting.hashing import hash_output

from .api import LocalApiServer
from .folder_picker import choose_folder as native_choose_folder
from .settings import APP_NAME, APP_VERSION, Settings
from .tasks import TaskManager, TaskRecord, TaskSpec, resolve_default_output_dir
from .errors import classify_error


def _task_dict(record: TaskRecord) -> dict:
    status = record.effective_status()
    percent = 100 if status == "completed" else (int(max(0, min(100, record.current * 100 / max(1, record.total)))) if record.total else 0)
    file_hashes = {name: digest for name, _size, digest in record.file_hashes}
    return {
        "id": record.id,
        "name": record.name,
        "source_url": record.source_url,
        "domain": record.domain,
        "output_dir": record.output_dir,
        "container": record.container,
        "content_format": record.content_format,
        "path_prefix": record.path_prefix or "",
        "max_depth": record.max_depth,
        "max_pages": record.max_pages,
        "interval": record.request_interval_seconds,
        "preserve_style": record.preserve_style,
        "status": status,
        "phase": record.phase,
        "current": record.current,
        "total": record.total,
        "percent": percent,
        "pages": record.pages,
        "size_bytes": record.size_bytes,
        "result_path": record.result_path,
        "sha256": record.sha256,
        "expected_sha256": record.expected_sha256,
        "hash_match": record.hash_match,
        "files": [
            {"path": name, "size": size, "sha256": file_hashes.get(name, "")}
            for name, size in record.file_list
        ],
        "created_at": record.created_at,
        "current_url": record.current_url,
        "updated_at": record.updated_at,
        "excluded_count": len(record.excluded_urls),
        "scan_ready": bool(record.scan_result),
        "crawl_engine": record.crawl_engine,
        "external_output_mode": record.external_output_mode,
        "ignore_robots": record.ignore_robots,
        "expert_mode": record.expert_mode,
        "full_mode": record.full_mode,
        "error_code": record.error_code,
        "asset_downloaded": list(record.asset_downloaded),
        "asset_skipped": list(record.asset_skipped),
        "asset_failed": list(record.asset_failed),
        "staging_path": record.staging_path,
        "cache_ready": record.cache_ready,
        "archive_mode": record.archive_mode,
        "integrity_ok": record.integrity_ok,
        "integrity_report": record.integrity_report,
        "link_reports": list(record.link_reports),
        "link_samples": record.link_samples,
    }


def _copy_text(text: str) -> bool:
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        data = ctypes.create_unicode_buffer(text)
        size = ctypes.sizeof(data)
        handle = kernel32.GlobalAlloc(0x0042, size)
        if not handle or not user32.OpenClipboard(None):
            return False
        try:
            user32.EmptyClipboard()
            pointer = kernel32.GlobalLock(handle)
            if not pointer:
                return False
            ctypes.memmove(pointer, ctypes.addressof(data), size)
            kernel32.GlobalUnlock(handle)
            return bool(user32.SetClipboardData(13, handle))
        finally:
            user32.CloseClipboard()
    except Exception:
        return False


class WebAPI:
    """Methods exposed to the local HTML UI through pywebview's js_api."""

    def __init__(self, manager: TaskManager, *, window=None) -> None:
        self._manager = manager
        self._window = window
        self._tray = None
        self.allow_close = False
        self.pending_estimates: dict[str, tuple[TaskSpec, object, float]] = {}
        self._pending_lock = threading.Lock()
        self._scans: dict[str, dict] = {}
        self._scan_threads: dict[str, threading.Thread] = {}
        self.api_error = ""
        self.ui_ready_flag = False

    def set_window(self, window) -> None:
        self._window = window

    def ui_ready(self) -> dict:
        self.ui_ready_flag = True
        return {"ok": True}

    def report_js_error(self, message: str) -> dict:
        self._manager.write_log("界面脚本错误: " + str(message)[:4000])
        return {"ok": True}

    def _allow_close_now(self) -> None:
        self.allow_close = True
        if self._tray is not None:
            self._tray.stop()
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass

    def _log_exception(self, action: str, exc: Exception) -> None:
        self._manager.write_log(f"{action}失败: {type(exc).__name__}: {exc}\n{traceback.format_exc()}")

    @_bench.timed("ui.get_state")
    def get_state(self) -> dict:
        settings = self._manager.settings
        tasks = [_task_dict(record) for record in self._manager.list_tasks()]
        statuses = [task["status"] for task in tasks]
        counts = {
            "all": len(tasks),
            "queue": statuses.count("queued"),
            "running": statuses.count("running"),
            "unfinished": statuses.count("paused") + statuses.count("stopped") + statuses.count("queued"),
            "completed": statuses.count("completed"),
            "failed": statuses.count("failed") + statuses.count("missing"),
        }
        default_output = resolve_default_output_dir(settings, self._manager.paths)
        return {
            "appVersion": APP_VERSION,
            "settings": settings.to_dict(),
            "defaultOutputDir": default_output,
            "tasks": tasks,
            "counts": counts,
            "logFile": str(self._manager.log_file),
            "apiError": self.api_error,
            "toolchain": self.toolchain_status().get("toolchain", {}),
        }

    def _spec_from_payload(self, data: dict) -> TaskSpec:
        if not isinstance(data, dict):
            raise ValueError("invalid task payload")
        settings = self._manager.settings
        output_dir = str(data.get("output_dir") or resolve_default_output_dir(settings, self._manager.paths)).strip()
        content_format = str(data.get("content_format") or settings.default_content_format or "html")
        preserve_style = bool(data.get("preserve_style", settings.preserve_style))
        archive_mode = str(data.get("archive_mode") or ("mirror" if (settings.full_mode_enabled or settings.expert_mode_enabled) and preserve_style and content_format == "html" else "clean"))
        max_pages = int(data.get("max_pages", settings.max_pages))
        if archive_mode == "mirror":
            max_pages = max(max_pages, 5000)
        requested_depth = data.get("max_depth")
        if requested_depth in (None, ""):
            requested_depth = 512 if settings.expert_mode_enabled else (256 if settings.full_mode_enabled else settings.max_depth)
        spec = TaskSpec(
            start_url=str(data.get("url") or "").strip(),
            output_dir=output_dir,
            name=str(data.get("name") or "").strip(),
            path_prefix=(str(data.get("path_prefix") or "").strip() or None),
            container=str(data.get("container") or settings.output_format or "zip"),
            content_format=content_format,
            max_depth=int(requested_depth),
            max_pages=max_pages,
            request_interval_seconds=float(data.get("interval", settings.request_interval_seconds)),
            page_concurrency=int(data.get("page_concurrency", settings.page_concurrency)),
            resource_concurrency=int(data.get("resource_concurrency", settings.resource_concurrency)),
            crawl_engine=str(data.get("crawl_engine", settings.crawl_engine)),
            external_engine=str(data.get("external_engine", settings.external_engine)),
            external_engine_path=str(data.get("external_engine_path", settings.external_engine_path)),
            external_output_mode=str(data.get("external_output_mode", settings.external_output_mode)),
            browser_path=str(data.get("browser_path", settings.browser_path)),
            ignore_robots=bool(data.get("ignore_robots", settings.ignore_robots)),
            expert_mode=bool(settings.expert_mode_enabled),
            full_mode=bool(settings.full_mode_enabled),
            keep_images=bool(data.get("keep_images", settings.keep_images)),
            keep_fonts=bool(data.get("keep_fonts", settings.keep_fonts)),
            preserve_style=preserve_style,
            archive_mode=archive_mode,
            relax_to_whole_site=bool(data.get("relax_to_whole_site", False)),
            expected_sha256=str(data.get("expected_sha256") or "").strip(),
        )
        return self._manager._validate_spec(spec)

    @staticmethod
    def _estimate_payload(token: str, estimate, spec: TaskSpec | None = None) -> dict:
        payload = {
            "ok": True,
            "token": token,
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
        if spec is not None:
            payload.update({
                "effective_path_prefix": spec.path_prefix or "",
                "max_depth": spec.max_depth,
                "max_pages": spec.max_pages,
                "range_summary": {
                    "effective_path_prefix": spec.path_prefix or "",
                    "same_origin": True,
                    "external_fetch": False,
                    "depth_safety_cap": spec.max_depth,
                    "page_limit": spec.max_pages,
                },
            })
        return payload

    def _store_estimate(self, token: str, spec: TaskSpec, estimate) -> None:
        now = time.monotonic()
        with self._pending_lock:
            self.pending_estimates = {
                key: value for key, value in self.pending_estimates.items() if now - value[2] < 1800
            }
            self.pending_estimates[token] = (spec, estimate, now)

    def prescan_task(self, payload: dict) -> dict:
        """Synchronous compatibility entry point; the WebView UI uses start_prescan()."""

        try:
            spec = self._spec_from_payload(payload)
            estimate = self._manager.estimate_spec(spec)
            token = secrets.token_hex(12)
            self._store_estimate(token, spec, estimate)
            return self._estimate_payload(token, estimate, spec)
        except Exception as exc:
            self._log_exception("预扫描", exc)
            return {"ok": False, "error": "prescan_failed"}

    def start_prescan(self, payload: dict) -> dict:
        """Validate quickly, then run the bounded sample scan on a daemon thread."""

        try:
            spec = self._spec_from_payload(payload)
        except Exception as exc:
            self._log_exception("预扫描输入", exc)
            return {"ok": False, "error": "invalid_input", "error_code": classify_error(str(exc))}
        scan_id = secrets.token_hex(12)
        cancel_event = threading.Event()
        state = {
            "id": scan_id,
            "status": "running",
            "phase": "scan",
            "current": 0,
            "total": min(spec.max_pages, 3),
            "url": spec.start_url,
            "error": "",
            "estimate": None,
            "spec": spec,
            "started": time.time(),
            "updated_at": time.time(),
            "cancel": cancel_event,
        }
        now = time.time()
        with self._pending_lock:
            self._scans = {
                key: value for key, value in self._scans.items() if now - value["started"] < 1800
            }
            self._scans[scan_id] = state

        def progress(phase: str, url: str, current: int, total: int) -> None:
            with self._pending_lock:
                item = self._scans.get(scan_id)
                if item is None or item["status"] != "running":
                    return
                item["phase"] = phase
                item["url"] = url
                item["current"] = current
                item["total"] = total
                item["updated_at"] = time.time()

        def worker() -> None:
            try:
                estimate = self._manager.estimate_spec(
                    spec, on_progress=progress, cancel_event=cancel_event
                )
            except Exception as exc:
                self._log_exception("预扫描", exc)
                with self._pending_lock:
                    item = self._scans.get(scan_id)
                    if item is not None:
                        item["status"] = "cancelled" if cancel_event.is_set() else "error"
                        item["error"] = "prescan_cancelled" if cancel_event.is_set() else "prescan_failed"
                        item["error_code"] = "cancelled" if cancel_event.is_set() else classify_error(str(exc))
                        item["updated_at"] = time.time()
                return
            if cancel_event.is_set():
                with self._pending_lock:
                    item = self._scans.get(scan_id)
                    if item is not None:
                        item["status"] = "cancelled"
                        item["error"] = "prescan_cancelled"
                        item["updated_at"] = time.time()
                return
            self._store_estimate(scan_id, spec, estimate)
            with self._pending_lock:
                item = self._scans.get(scan_id)
                if item is not None:
                    item["estimate"] = estimate
                    item["status"] = "done"
                    item["phase"] = "done"
                    item["updated_at"] = time.time()

        thread = threading.Thread(target=worker, name=f"archiver-scan-{scan_id[:6]}", daemon=True)
        self._scan_threads[scan_id] = thread
        thread.start()
        return {"ok": True, "scan_id": scan_id, "status": "running"}

    def get_scan_state(self, scan_id: str) -> dict:
        with self._pending_lock:
            item = self._scans.get(scan_id)
            if item is None:
                return {"ok": False, "error": "scan_not_found"}
            snapshot = {key: value for key, value in item.items() if key not in {"estimate", "spec", "cancel"}}
            estimate = item.get("estimate")
            spec = item.get("spec")
            status = item.get("status")
        result = {"ok": True, "scan_id": scan_id, **snapshot}
        if status == "done" and estimate is not None:
            result["result"] = self._estimate_payload(scan_id, estimate, spec)
        return result

    def cancel_scan(self, scan_id: str) -> dict:
        with self._pending_lock:
            item = self._scans.get(scan_id)
            if item is None:
                return {"ok": False, "error": "scan_not_found"}
            if item.get("status") == "running":
                item["cancel"].set()
                item["updated_at"] = time.time()
            return {"ok": True}

    def confirm_task(
        self, token: str, selection: dict | None = None, payload: dict | None = None, auto_start: bool = True
    ) -> dict:
        try:
            with self._pending_lock:
                pending = self.pending_estimates.pop(token, None)
            if pending is None:
                return {"ok": False, "error": "estimate_expired"}
            spec, estimate, _created = pending
            if isinstance(payload, dict):
                try:
                    fresh = self._spec_from_payload(payload)
                except Exception:
                    # Put the pending estimate back so the user can correct the input.
                    with self._pending_lock:
                        self.pending_estimates[token] = pending
                    return {"ok": False, "error": "invalid_input"}
                if fresh.start_url != spec.start_url:
                    with self._pending_lock:
                        self.pending_estimates[token] = pending
                    return {"ok": False, "error": "estimate_expired"}
                spec = fresh
            if isinstance(selection, dict):
                excluded: list[str] = []
                for key, candidates in (
                    ("pages", getattr(estimate, "candidate_pages", ())),
                    ("resources", getattr(estimate, "candidate_resources", ())),
                ):
                    if isinstance(selection.get(key), list):
                        selected = {str(item) for item in selection[key]}
                        for candidate in candidates:
                            if candidate.url not in selected and candidate.url not in excluded:
                                excluded.append(candidate.url)
                for extra in selection.get("excluded_urls") or []:
                    if str(extra) not in excluded:
                        excluded.append(str(extra))
                start_url = spec.start_url
                excluded = [url for url in excluded if url != start_url]
                spec = replace(spec, excluded_urls=tuple(excluded))
            record = self._manager.enqueue(spec, immediate=bool(auto_start))
            current = self._manager.settings
            self._manager.update_settings(
                replace(
                    current,
                    default_output_dir=spec.output_dir,
                    output_format=spec.container,
                    default_content_format=spec.content_format,
                    preserve_style=spec.preserve_style,
                )
            )
            self._manager.write_log(
                f"已确认任务 {record.id}: {spec.start_url}" + ("" if auto_start else "（仅创建，等待用户开始）")
            )
            return {"ok": True, "task": _task_dict(record)}
        except Exception as exc:
            self._log_exception("创建任务", exc)
            return {"ok": False, "error": "create_failed"}

    def add_task(self, payload: dict) -> dict:
        """Add a task in pending-scan state. It never starts crawling automatically."""

        try:
            spec = self._spec_from_payload(payload)
            record = self._manager.enqueue_for_scan(spec)
            current = self._manager.settings
            self._manager.update_settings(
                replace(
                    current,
                    default_output_dir=spec.output_dir,
                    output_format=spec.container,
                    default_content_format=spec.content_format,
                    preserve_style=spec.preserve_style,
                )
            )
            if self._manager.settings.auto_scan_after_add:
                self._manager.scan_task(record.id)
                record = self._manager.get_task(record.id) or record
            self._manager.write_log(f"已添加任务 {record.id}（待扫描）: {spec.start_url}")
            return {"ok": True, "task": _task_dict(record)}
        except Exception as exc:
            self._log_exception("添加任务", exc)
            return {"ok": False, "error": "create_failed"}

    def scan_task(self, task_id: str) -> dict:
        try:
            ok = self._manager.scan_task(task_id)
            record = self._manager.get_task(task_id)
            return {"ok": bool(ok), "task": _task_dict(record) if record else None}
        except Exception as exc:
            self._log_exception("扫描任务", exc)
            return {"ok": False}

    def cancel_scan_task(self, task_id: str) -> dict:
        try:
            record = self._manager.get_task(task_id)
            if record is None or record.status != "scanning":
                return {"ok": False}
            ok = self._manager.stop_task(task_id)
            record = self._manager.get_task(task_id)
            return {"ok": bool(ok), "task": _task_dict(record) if record else None}
        except Exception as exc:
            self._log_exception("取消扫描", exc)
            return {"ok": False}

    def get_task_scan(self, task_id: str) -> dict:
        try:
            record = self._manager.get_task(task_id)
            if record is None:
                return {"ok": False, "error": "task_not_found"}
            return {
                "ok": True,
                "task": _task_dict(record),
                "scan": record.scan_result,
                "excluded_urls": list(record.excluded_urls),
            }
        except Exception as exc:
            self._log_exception("读取扫描结果", exc)
            return {"ok": False}

    def update_task_selection(self, task_id: str, selection: dict) -> dict:
        try:
            record = self._manager.update_task_selection(task_id, selection)
            if record is None:
                return {"ok": False}
            return {"ok": True, "task": _task_dict(record)}
        except Exception as exc:
            self._log_exception("保存候选选择", exc)
            return {"ok": False}

    def verify_task_hash(self, task_id: str, expected: str) -> dict:
        try:
            result = self._manager.verify_task_hash(task_id, expected)
            record = self._manager.get_task(task_id)
            result["task"] = _task_dict(record) if record else None
            return result
        except Exception as exc:
            self._log_exception("校验哈希", exc)
            return {"ok": False, "error": "verify_failed"}

    def rehash_task(self, task_id: str, expected: str = "") -> dict:
        try:
            ok = self._manager.rehash_task(task_id, expected)
            return {"ok": bool(ok)}
        except Exception as exc:
            self._log_exception("重新计算哈希", exc)
            return {"ok": False}

    def repackage_task(self, task_id: str) -> dict:
        try:
            ok = self._manager.repackage_task(task_id)
            return {"ok": bool(ok), "error_code": "" if ok else "resume_cache_incomplete"}
        except Exception as exc:
            self._log_exception("本地重新打包", exc)
            return {"ok": False, "error_code": classify_error(str(exc))}

    def replenish_resources(self, task_id: str) -> dict:
        try:
            ok = self._manager.replenish_resources(task_id)
            return {"ok": bool(ok), "error_code": "" if ok else "resume_cache_incomplete"}
        except Exception as exc:
            self._log_exception("只补资源", exc)
            return {"ok": False, "error_code": classify_error(str(exc))}

    def get_toolbox(self) -> dict:
        try:
            from .engines import detect_engine_paths
            from .toolchain import toolchain_status
            from .toolbox import ToolboxService, toolbox_capabilities
            status = toolchain_status()
            toolchain = {"external_engines": status.get("external_engines", [])}
            caps = toolbox_capabilities(self._manager.settings, toolchain)
            if caps.get("expert_mode_enabled"):
                svc = ToolboxService(self._manager)
                for item in svc._load_tools():
                    caps["tools"].append({**item, "category": "expert_user", "required_mode": "expert", "required_mode_name": "expert", "locked": False, "available": True, "missing_hint": "",
                        "advanced_options": [{"key": "execute", "label": "显式运行此用户工具", "required_mode": "expert", "required_mode_name": "expert", "locked": False}]})
            caps["default_output_dir"] = str(getattr(self._manager.settings, "default_output_dir", "") or "")
            st = self._manager.settings
            caps["current_settings"] = {"crawl_engine": st.crawl_engine, "external_engine": st.external_engine, "external_engine_path": st.external_engine_path, "browser_path": st.browser_path}
            return {"ok": True, **caps}
        except Exception as exc:
            self._log_exception("读取工具箱能力", exc)
            return {"ok": False, "error_code": "toolbox_failed"}

    def toolbox_download(self, payload: dict) -> dict:
        try:
            from .toolbox import ToolboxService
            return ToolboxService(self._manager).download_resources(payload or {})
        except Exception as exc:
            self._log_exception("同源文件资源获取", exc)
            return {"ok": False, "error_code": classify_error(str(exc))}

    def toolbox_user_tools(self) -> dict:
        try:
            from .toolbox import ToolboxService
            return ToolboxService(self._manager).list_user_tools()
        except Exception as exc:
            return {"ok": False, "error_code": classify_error(str(exc))}

    def toolbox_save_user_tool(self, payload: dict) -> dict:
        try:
            from .toolbox import ToolboxService
            return ToolboxService(self._manager).save_user_tool(payload or {})
        except Exception as exc:
            return {"ok": False, "error_code": classify_error(str(exc))}

    def toolbox_delete_user_tool(self, payload: dict) -> dict:
        try:
            from .toolbox import ToolboxService
            return ToolboxService(self._manager).delete_user_tool(payload or {})
        except Exception as exc:
            return {"ok": False, "error_code": classify_error(str(exc))}

    def toolbox_run_user_tool(self, payload: dict) -> dict:
        try:
            from .toolbox import ToolboxService
            return ToolboxService(self._manager).run_user_tool(payload or {})
        except Exception as exc:
            return {"ok": False, "error_code": classify_error(str(exc))}

    def detect_engines(self) -> dict:
        try:
            from .engines import detect_engine_paths
            from .toolchain import toolchain_status

            status = toolchain_status()
            return {"ok": True, **detect_engine_paths(), "external": status.get("external_engines", [])}
        except Exception as exc:
            self._log_exception("检测外部引擎", exc)
            return {"ok": False}

    def toolchain_status(self) -> dict:
        try:
            from .toolchain import toolchain_status

            return {"ok": True, "toolchain": toolchain_status()}
        except Exception as exc:
            self._log_exception("检测工具链", exc)
            return {"ok": False, "toolchain": {}}

    def _task_action(self, task_id: str, action: str) -> dict:
        try:
            if action == "start":
                return {"ok": bool(self._manager.start_task(task_id))}
            if action == "pause":
                return {"ok": bool(self._manager.pause_task(task_id))}
            if action == "resume":
                return {"ok": bool(self._manager.resume_task(task_id))}
            if action == "stop":
                return {"ok": bool(self._manager.stop_task(task_id))}
            if action == "delete":
                return {"ok": self._manager.delete_task(task_id)}
            return {"ok": False}
        except Exception as exc:
            self._log_exception("任务操作", exc)
            return {"ok": False}

    def start_task(self, task_id: str) -> dict:
        return self._task_action(task_id, "start")

    def pause_task(self, task_id: str) -> dict:
        return self._task_action(task_id, "pause")

    def resume_task(self, task_id: str) -> dict:
        return self._task_action(task_id, "resume")

    def stop_task(self, task_id: str) -> dict:
        return self._task_action(task_id, "stop")

    def delete_task(self, task_id: str) -> dict:
        return self._task_action(task_id, "delete")

    def stop_all(self) -> dict:
        return {"ok": True, "stopped": self._manager.stop_all()}

    def delete_completed(self) -> dict:
        return {"ok": True, "removed": self._manager.delete_completed()}

    def delete_missing(self) -> dict:
        return {"ok": True, "removed": self._manager.delete_missing()}

    def open_result(self, task_id: str) -> dict:
        try:
            record = self._manager.get_task(task_id)
            if record is None or not record.result_path or not Path(record.result_path).exists():
                return {"ok": False, "error": "open_missing"}
            os.startfile(record.result_path)  # type: ignore[attr-defined]
            return {"ok": True}
        except Exception as exc:
            self._log_exception("打开归档", exc)
            return {"ok": False, "error": "open_failed"}

    def open_containing(self, task_id: str) -> dict:
        try:
            record = self._manager.get_task(task_id)
            if record is None:
                return {"ok": False}
            path = Path(record.result_path) if record.result_path and Path(record.result_path).exists() else Path(record.output_dir)
            folder = path.parent if path.is_file() or path == Path(record.result_path) else path
            if not folder.exists():
                return {"ok": False, "error": "open_missing"}
            os.startfile(str(folder))  # type: ignore[attr-defined]
            return {"ok": True}
        except Exception as exc:
            self._log_exception("打开所在目录", exc)
            return {"ok": False, "error": "open_failed"}

    def open_output_dir(self, task_id: str = "") -> dict:
        try:
            record = self._manager.get_task(task_id) if task_id else None
            folder = Path(record.output_dir) if record else self._manager.paths.output_root
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(str(folder))  # type: ignore[attr-defined]
            return {"ok": True}
        except Exception as exc:
            self._log_exception("打开输出目录", exc)
            return {"ok": False, "error": "open_failed"}

    def get_task_logs(self, task_id: str) -> dict:
        record = self._manager.get_task(task_id)
        if record is None:
            return {"ok": False, "lines": []}
        return {"ok": True, "lines": list(record.logs), "task": _task_dict(record)}

    def open_log_file(self) -> dict:
        try:
            self._manager.log_file.touch(exist_ok=True)
            os.startfile(str(self._manager.log_file))  # type: ignore[attr-defined]
            return {"ok": True}
        except Exception as exc:
            self._log_exception("打开日志", exc)
            return {"ok": False, "error": "open_failed"}

    def choose_folder(self, current: str = "") -> dict:
        try:
            selected = native_choose_folder(current or None)
            return {"ok": True, "path": selected}
        except Exception as exc:
            self._log_exception("选择文件夹", exc)
            return {"ok": False, "path": None}

    def copy_text(self, text: str) -> dict:
        return {"ok": bool(_copy_text(str(text)))}

    def refresh_pairing(self) -> dict:
        try:
            saved = self._manager.update_settings(replace(self._manager.settings, pairing_token=secrets.token_urlsafe(18)))
            return {"ok": True, "token": saved.pairing_token}
        except Exception as exc:
            self._log_exception("刷新配对码", exc)
            return {"ok": False}

    def save_settings(self, patch: dict) -> dict:
        try:
            if not isinstance(patch, dict):
                return {"ok": False}
            allowed = {
                "language", "theme", "holiday_accent", "dynamic_background", "reduce_motion",
                "sidebar_position", "pagination_enabled", "pagination_size", "default_output_dir",
                "max_depth", "max_pages", "request_interval_seconds", "close_to_tray",
                "browser_integration", "default_content_format", "preserve_style",
                "auto_scan_after_add",
                "page_concurrency", "resource_concurrency",
                "full_mode_enabled", "crawl_engine", "external_engine", "external_engine_path",
                "external_output_mode", "browser_path", "ignore_robots", "keep_images", "keep_fonts",
                "expert_mode_enabled",
            }
            changes = {key: value for key, value in patch.items() if key in allowed}
            previous = self._manager.settings
            saved = self._manager.update_settings(replace(self._manager.settings, **changes))
            if saved.full_mode_enabled and not previous.full_mode_enabled:
                self._manager.write_log("满血/实验模式已开启：用户已完成一次风险确认；本机日志，不上传")
            elif previous.full_mode_enabled and not saved.full_mode_enabled:
                self._manager.write_log("满血/实验模式已关闭，恢复标准模式默认边界")
            if saved.expert_mode_enabled and not previous.expert_mode_enabled:
                self._manager.write_log("专家/自担责任模式已开启：用户已完成三次风险确认；仅本机日志记录，不上传")
            elif previous.expert_mode_enabled and not saved.expert_mode_enabled:
                self._manager.write_log("专家/自担责任模式已关闭，已恢复标准/满血默认边界")
            if saved.ignore_robots and not previous.ignore_robots:
                self._manager.write_log("忽略 robots.txt 已在专家模式中由用户单独勾选开启（本机日志，不上传）")
            elif previous.ignore_robots and not saved.ignore_robots:
                self._manager.write_log("忽略 robots.txt 已关闭，恢复遵守 robots")
            return {"ok": True, "settings": saved.to_dict(), "defaultOutputDir": resolve_default_output_dir(saved, self._manager.paths)}
        except Exception as exc:
            self._log_exception("保存设置", exc)
            return {"ok": False}

    def restore_default_settings(self) -> dict:
        try:
            fresh = replace(Settings(), pairing_token=secrets.token_urlsafe(18))
            saved = self._manager.update_settings(fresh)
            self._manager.write_log("已恢复默认设置（输出目录回到系统默认下载目录；任务记录与归档未动）")
            return {
                "ok": True,
                "settings": saved.to_dict(),
                "defaultOutputDir": resolve_default_output_dir(saved, self._manager.paths),
            }
        except Exception as exc:
            self._log_exception("恢复默认设置", exc)
            return {"ok": False}

    def clear_cache(self) -> dict:
        try:
            return self._manager.clear_cache()
        except Exception as exc:
            self._log_exception("清空缓存", exc)
            return {"ok": False}

    def request_exit(self) -> dict:
        threading.Thread(target=self._allow_close_now, daemon=True).start()
        return {"ok": True}


def _smoke_worker(window, api: WebAPI, seconds: float, result_path: Path) -> None:
    result = {"ok": False}
    try:
        deadline = time.monotonic() + max(10.0, seconds)
        ready = False
        while time.monotonic() < deadline:
            if api.ui_ready_flag:
                ready = True
                break
            time.sleep(0.3)
        state = api.get_state()
        result = {
            "ok": bool(ready) and state.get("appVersion") == APP_VERSION,
            "ready": ready,
            "version": state.get("appVersion"),
            "tasks": len(state.get("tasks", [])),
            "language": state.get("settings", {}).get("language"),
            "theme": state.get("settings", {}).get("theme"),
        }
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        api._log_exception("启动烟测", exc)
    finally:
        try:
            result_path.parent.mkdir(parents=True, exist_ok=True)
            result_path.write_text(__import__("json").dumps(result, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        api._allow_close_now()


def run(home: Path, *, smoke_test: bool = False) -> int:
    os.environ["PYTHONNET_RUNTIME"] = "netfx"
    try:
        import webview
    except Exception as exc:
        (home / "data").mkdir(parents=True, exist_ok=True)
        (home / "data" / "startup-error.log").write_text(f"WebView import failed: {type(exc).__name__}: {exc}\n", encoding="utf-8")
        return 1
    manager = TaskManager(home)
    api = WebAPI(manager)
    local_api = None
    try:
        local_api = LocalApiServer(manager)
        local_api.start()
    except OSError as exc:
        api.api_error = str(exc)
        manager.write_log("浏览器扩展本地接口启动失败: " + str(exc))
    icon_path = str(Path(__file__).resolve().parent / "assets" / "app.ico")
    ui_file = Path(__file__).resolve().parent / "webui" / "index.html"
    try:
        window = webview.create_window(
            f"{APP_NAME} v{APP_VERSION}",
            url=ui_file.as_uri(),
            js_api=api,
            width=1240,
            height=800,
            min_size=(920, 620),
            background_color="#0f172a",
        )
        api.set_window(window)
        try:
            from .tray import TrayIcon

            api._tray = TrayIcon(
                Path(icon_path),
                on_open=lambda: (window.show(), window.restore()) if window is not None else None,
                on_exit=api._allow_close_now,
            )
            api._tray.start()
        except Exception as exc:
            manager.write_log(f"托盘初始化失败: {type(exc).__name__}: {exc}")

        def on_closing() -> bool | None:
            if api.allow_close or not manager.settings.close_to_tray:
                return None
            try:
                window.hide()
            except Exception:
                pass
            return False

        window.events.closing += on_closing
        if smoke_test:
            result_path = manager.paths.data_dir / "smoke-result.json"
            webview.start(_smoke_worker, (window, api, 18.0, result_path), gui="edgechromium", icon=icon_path, private_mode=False, storage_path=str(home / "data" / "webview2-v0.9.1"))
            try:
                import json

                result = json.loads(result_path.read_text(encoding="utf-8"))
                return 0 if result.get("ok") else 1
            except Exception:
                return 1
        webview.start(gui="edgechromium", icon=icon_path, private_mode=False, storage_path=str(home / "data" / "webview2-v0.9.1"))
        return 0
    finally:
        if api._tray is not None:
            api._tray.stop()
        if local_api is not None:
            try:
                local_api.stop()
            except Exception:
                pass
        manager.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--home", default=None)
    parser.add_argument("--smoke-test", action="store_true")
    args, _ = parser.parse_known_args(argv)
    home = Path(args.home).resolve() if args.home else _resolve_home()
    return run(home, smoke_test=args.smoke_test)


def _resolve_home() -> Path:
    executable = Path(sys.executable).resolve()
    if executable.parent.name.lower() == "python" and executable.parent.parent.name.lower() == "runtime":
        return executable.parents[2]
    return Path(__file__).resolve().parents[3]
