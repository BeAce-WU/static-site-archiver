"""Persistent per-task fetch buckets for edge-write, resume and local repackaging.

Buckets are staging data only. Public archive exports are always assembled by
the existing ArchiveExporter into a complete folder/ZIP, so HTML/CSS/image/font
files are never left disconnected in the download buckets.
"""

from __future__ import annotations

import hashlib
import json
import os
import posixpath
import secrets
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from archiver import bench as _bench
from archiver.crawler.models import RawPage
from archiver.fs_utils import long_path
from archiver.styling import AssetBundle, PageStyleInfo


class CacheIncompleteError(RuntimeError):
    """The local staging manifest/files are incomplete and cannot be resumed."""


class TaskStagingCache:
    VERSION = 1
    BUCKETS = ("pages", "styles", "images", "fonts", "other")
    _IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".avif"}
    _FONT_EXT = {".woff", ".woff2", ".ttf", ".otf"}

    def __init__(self, root: Path, task_id: str, signature: str) -> None:
        self.root = Path(root)
        self.task_id = task_id
        self.signature = signature
        self.manifest_path = self.root / "manifest.json"
        self.entries: dict[str, dict[str, Any]] = {}
        self.page_styles: dict[str, list[str]] = {}
        self.failed_events: list[str] = []
        self.skipped_events: list[str] = []
        self.valid = True
        self.invalid_reason = ""
        self._lock = threading.RLock()
        if self.manifest_path.is_file():
            self._load_existing()
        else:
            self._create_fresh()

    # --------------------------------------------------------------- lifecycle
    def _create_fresh(self) -> None:
        with self._lock:
            _dirs_started = _bench.now()
            shutil.rmtree(long_path(self.root), ignore_errors=True)
            long_path(self.root).mkdir(parents=True, exist_ok=True)
            for bucket in self.BUCKETS:
                (long_path(self.root / bucket)).mkdir(parents=True, exist_ok=True)
            _bench.record("cache.dirs", _bench.now() - _dirs_started)
            self.entries = {}
            self.page_styles = {}
            self.failed_events = []
            self.skipped_events = []
            self.valid = True
            self.invalid_reason = ""
            self._save()

    def reset(self) -> None:
        self._create_fresh()

    def _load_existing(self) -> None:
        with self._lock:
            try:
                data = json.loads(long_path(self.manifest_path).read_text(encoding="utf-8"))
                if not isinstance(data, dict) or data.get("version") != self.VERSION:
                    raise ValueError("unsupported cache manifest version")
                if data.get("task_id") != self.task_id or data.get("signature") != self.signature:
                    raise ValueError("cache belongs to a different task configuration")
                entries = data.get("entries")
                if not isinstance(entries, dict):
                    raise ValueError("cache entries missing")
                for url, entry in entries.items():
                    if not isinstance(url, str) or not isinstance(entry, dict):
                        raise ValueError("cache entry malformed")
                    if entry.get("status") == "done":
                        relative = str(entry.get("path") or "")
                        normalized = posixpath.normpath(relative)
                        if not relative or relative != normalized or relative.startswith(("../", "/")) or ".." in relative.split("/") or "\\" in relative:
                            raise ValueError("unsafe cache path")
                        file_path = self.root / relative
                        if not long_path(file_path).is_file():
                            raise ValueError("cache file missing: " + relative)
                        if long_path(file_path).stat().st_size != int(entry.get("size", -1)):
                            raise ValueError("cache file size changed: " + relative)
                        digest = hashlib.sha256()
                        with long_path(file_path).open("rb") as handle:
                            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                                digest.update(chunk)
                        if digest.hexdigest() != entry.get("sha256"):
                            raise ValueError("cache file hash changed: " + relative)
                page_styles = data.get("page_styles") or {}
                if not isinstance(page_styles, dict):
                    raise ValueError("page styles malformed")
                self.entries = {str(url): dict(entry) for url, entry in entries.items()}
                self.page_styles = {
                    str(url): [str(item) for item in (styles or []) if isinstance(item, str)]
                    for url, styles in page_styles.items()
                }
                failed_events = data.get("failed_events") or []
                skipped_events = data.get("skipped_events") or []
                if not isinstance(failed_events, list) or not isinstance(skipped_events, list):
                    raise ValueError("asset event lists malformed")
                self.failed_events = [str(item)[:600] for item in failed_events]
                self.skipped_events = [str(item)[:600] for item in skipped_events]
                self.valid = True
                self.invalid_reason = ""
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                self.valid = False
                self.invalid_reason = f"{type(exc).__name__}: {exc}"[:400]
                self.entries = {}
                self.page_styles = {}
                self.failed_events = []
                self.skipped_events = []

    def _save(self) -> None:
        started = _bench.now()
        payload = {
            "version": self.VERSION,
            "task_id": self.task_id,
            "signature": self.signature,
            "updated_at": time.time(),
            "entries": self.entries,
            "page_styles": self.page_styles,
            "failed_events": self.failed_events,
            "skipped_events": self.skipped_events,
        }
        long_path(self.root).mkdir(parents=True, exist_ok=True)
        temporary = self.manifest_path.with_name(self.manifest_path.name + "." + secrets.token_hex(4) + ".tmp")
        with long_path(temporary).open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=1)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            written = handle.tell()
        os.replace(long_path(temporary), long_path(self.manifest_path))
        _bench.record("cache.manifest_save", _bench.now() - started, bytes=written)

    # --------------------------------------------------------------- path/kind
    @classmethod
    def kind_for_asset(cls, archive_path: str, content_type: str = "") -> str:
        ext = posixpath.splitext(archive_path)[1].lower()
        if ext == ".css" or content_type.split(";", 1)[0].strip().lower() == "text/css":
            return "styles"
        if ext in cls._IMAGE_EXT or content_type.startswith("image/"):
            return "images"
        if ext in cls._FONT_EXT or "font" in content_type:
            return "fonts"
        return "other"

    @staticmethod
    def _sha(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]

    def _relative_path(self, kind: str, url: str, ext: str) -> str:
        safe_ext = ext.lower() if ext and re_ext_ok(ext) else ""
        bucket = kind if kind in self.BUCKETS else "other"
        return f"{bucket}/{self._sha(url)}{safe_ext}"

    # ------------------------------------------------------------------ writes
    def _write_atomic(self, relative: str, data: bytes) -> tuple[int, str]:
        started = _bench.now()
        target = self.root / relative
        long_path(target.parent).mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + "." + secrets.token_hex(4) + ".part")
        with long_path(temporary).open("wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(long_path(temporary), long_path(target))
        digest = hashlib.sha256(data).hexdigest()
        _bench.record("cache.write", _bench.now() - started, bytes=len(data))
        return len(data), digest

    def store_page(self, page: RawPage) -> None:
        with self._lock:
            url = page.final_url
            relative = self._relative_path("pages", url, ".html")
            size, digest = self._write_atomic(relative, bytes(page.body))
            self.entries[url] = {
                "kind": "page", "status": "done", "path": relative, "size": size, "sha256": digest,
                "requested_url": page.requested_url, "final_url": page.final_url,
                "depth": int(page.depth), "status_code": int(page.status_code),
                "content_type": page.content_type, "charset": page.charset,
            }
            self._save()

    def store_asset(
        self, url: str, archive_path: str, kind: str, data: bytes,
        *, content_type: str = "", failed: bool = False, error: str = "",
    ) -> None:
        with self._lock:
            if kind not in self.BUCKETS:
                kind = self.kind_for_asset(archive_path, content_type)
            if failed:
                self.entries[url] = {
                    "kind": kind if kind != "pages" else "other", "status": "failed",
                    "path": "", "size": 0, "sha256": "", "archive_path": archive_path,
                    "content_type": content_type, "error": error[:500], "updated_at": time.time(),
                }
                self._save()
                return
            ext = posixpath.splitext(archive_path)[1].lower()
            relative = self._relative_path(kind, url, ext)
            size, digest = self._write_atomic(relative, bytes(data))
            self.entries[url] = {
                "kind": kind, "status": "done", "path": relative, "size": size, "sha256": digest,
                "archive_path": archive_path, "content_type": content_type, "updated_at": time.time(),
            }
            self._save()

    def mark_failed(self, url: str, kind: str, error: str) -> None:
        with self._lock:
            existing = self.entries.get(url)
            if existing and existing.get("status") == "done":
                return
            self.entries[url] = {
                "kind": kind, "status": "failed", "path": "", "size": 0, "sha256": "",
                "error": str(error)[:500], "updated_at": time.time(),
            }
            self._save()

    def record_page_styles(self, styles: dict[str, PageStyleInfo]) -> None:
        with self._lock:
            self.page_styles = {
                str(url): [str(path) for path in info.stylesheets if path]
                for url, info in styles.items()
            }
            self._save()

    def record_asset_results(self, downloaded, skipped, failed) -> None:
        """Keep the complete success/skip/failure lists (including duplicates)."""

        with self._lock:
            self.failed_events = [str(item)[:600] for item in failed]
            self.skipped_events = [str(item)[:600] for item in skipped]
            self._save()

    # ------------------------------------------------------------------- reads
    def has_pages(self) -> bool:
        return bool(self.valid and any(entry.get("kind") == "page" and entry.get("status") == "done" for entry in self.entries.values()))

    def is_ready_for_repackage(self) -> bool:
        with self._lock:
            try:
                self.load_bundle()
                return self.has_pages()
            except CacheIncompleteError:
                return False

    def load_pages(self) -> list[RawPage]:
        if not self.valid:
            raise CacheIncompleteError(self.invalid_reason or "cache invalid")
        pages: list[RawPage] = []
        for url, entry in sorted(self.entries.items(), key=lambda item: (int(item[1].get("depth", 0)), item[0])):
            if entry.get("kind") != "page" or entry.get("status") != "done":
                continue
            try:
                body = long_path(self.root / str(entry["path"])).read_bytes()
            except OSError as exc:
                raise CacheIncompleteError(f"page cache read failed: {url}: {exc}") from exc
            pages.append(RawPage(
                requested_url=str(entry.get("requested_url") or url),
                final_url=str(entry.get("final_url") or url),
                depth=int(entry.get("depth", 0)),
                status_code=int(entry.get("status_code", 200)),
                content_type=str(entry.get("content_type") or "text/html"),
                charset=str(entry.get("charset") or "utf-8"),
                body=body,
            ))
        return pages

    def load_preloaded_assets(self) -> list[tuple[str, str, bytes]]:
        if not self.valid:
            raise CacheIncompleteError(self.invalid_reason or "cache invalid")
        result: list[tuple[str, str, bytes]] = []
        for url, entry in sorted(self.entries.items()):
            if entry.get("status") != "done" or entry.get("kind") == "page":
                continue
            archive_path = str(entry.get("archive_path") or "")
            if not archive_path:
                continue
            try:
                data = long_path(self.root / str(entry["path"])).read_bytes()
            except OSError as exc:
                raise CacheIncompleteError(f"asset cache read failed: {url}: {exc}") from exc
            result.append((url, archive_path, data))
        return result

    def load_bundle(self) -> AssetBundle:
        if not self.valid:
            raise CacheIncompleteError(self.invalid_reason or "cache invalid")
        files: dict[str, bytes] = {}
        url_to_path: dict[str, str] = {}
        downloaded: list[str] = []
        failed: list[str] = []
        skipped: list[str] = []
        for url, entry in sorted(self.entries.items()):
            if entry.get("kind") == "page":
                continue
            if entry.get("status") == "failed":
                failed.append(f"{url} ({entry.get('error') or 'failed'})")
                continue
            if entry.get("status") == "skipped":
                skipped.append(f"{url} ({entry.get('error') or 'skipped'})")
                continue
            if entry.get("status") != "done":
                continue
            archive_path = str(entry.get("archive_path") or "")
            if not archive_path:
                continue
            try:
                data = long_path(self.root / str(entry["path"])).read_bytes()
            except OSError as exc:
                raise CacheIncompleteError(f"asset cache read failed: {url}: {exc}") from exc
            files[archive_path] = data
            if url.startswith(("http://", "https://")):
                url_to_path[url] = archive_path
            downloaded.append(url)
        page_styles: dict[str, PageStyleInfo] = {}
        for url, styles in self.page_styles.items():
            for style in styles:
                if style and style not in files:
                    raise CacheIncompleteError("stylesheet referenced by cached page is missing: " + style)
            page_styles[url] = PageStyleInfo(tuple(style for style in styles if style))
        return AssetBundle(
            files=files, url_to_path=url_to_path, page_styles=page_styles,
            downloaded=tuple(downloaded),
            skipped=tuple(self.skipped_events) if self.skipped_events else tuple(skipped),
            failed=tuple(self.failed_events) if self.failed_events else tuple(failed),
        )

    def summary(self) -> dict[str, int]:
        counts = {"pages": 0, "assets": 0, "failed": 0}
        for entry in self.entries.values():
            if entry.get("kind") == "page" and entry.get("status") == "done":
                counts["pages"] += 1
            elif entry.get("status") == "done":
                counts["assets"] += 1
            elif entry.get("status") == "failed":
                counts["failed"] += 1
        return counts


def re_ext_ok(ext: str) -> bool:
    return len(ext) <= 12 and all(ch.isalnum() or ch == "." for ch in ext)
