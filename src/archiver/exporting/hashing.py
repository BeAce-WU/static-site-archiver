"""Stable SHA-256 and generated file listings for files or unpacked folders."""

from __future__ import annotations

import hashlib
import zipfile
from collections.abc import Callable
from pathlib import Path

from archiver.fs_utils import long_path


class HashingCancelled(Exception):
    """Raised when a cooperative cancel request stops a long-running hash."""


def hash_output_detailed(
    path: Path,
    *,
    on_progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> tuple[str, tuple[tuple[str, int, str], ...]]:
    """Return the archive-level SHA-256 plus (relative path, size, SHA-256) rows."""

    original_path = Path(path)
    path = long_path(original_path, force=True)
    digest = hashlib.sha256()
    entries: list[tuple[str, int, str]] = []
    if path.is_dir():
        file_paths = sorted(p for p in path.rglob("*") if p.is_file())
        total = len(file_paths)
        for index, file_path in enumerate(file_paths, start=1):
            if cancelled is not None and cancelled():
                raise HashingCancelled()
            relative = file_path.relative_to(path).as_posix()
            size = file_path.stat().st_size
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            file_digest = hashlib.sha256()
            with file_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    if cancelled is not None and cancelled():
                        raise HashingCancelled()
                    digest.update(chunk)
                    file_digest.update(chunk)
            digest.update(b"\0")
            entries.append((relative, size, file_digest.hexdigest()))
            if on_progress is not None:
                on_progress(index, total)
        return digest.hexdigest(), tuple(entries)
    size = path.stat().st_size
    file_entries: list[tuple[str, int, str]] = []
    if path.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(path) as archive:
                infos = sorted(archive.infolist(), key=lambda item: item.filename)
                total_entries = max(1, len(infos))
                for index, info in enumerate(infos, start=1):
                    if cancelled is not None and cancelled():
                        raise HashingCancelled()
                    entry_digest = hashlib.sha256()
                    with archive.open(info) as handle:
                        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                            if cancelled is not None and cancelled():
                                raise HashingCancelled()
                            entry_digest.update(chunk)
                    file_entries.append((info.filename, int(info.file_size), entry_digest.hexdigest()))
                    if on_progress is not None:
                        on_progress(index, total_entries)
        except (OSError, zipfile.BadZipFile, RuntimeError):
            file_entries = []
    with path.open("rb") as handle:
        total_chunks = max(1, (size + 1024 * 1024 - 1) // (1024 * 1024))
        done = 0
        whole_digest = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            if cancelled is not None and cancelled():
                raise HashingCancelled()
            whole_digest.update(chunk)
            done += 1
            if on_progress is not None and path.suffix.lower() != ".zip":
                on_progress(done, total_chunks)
    overall = whole_digest.hexdigest()
    if not file_entries:
            file_entries = [(original_path.name, size, overall)]
    return overall, tuple(file_entries)


def hash_output(
    path: Path,
    *,
    on_progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> tuple[str, tuple[tuple[str, int], ...]]:
    overall, entries = hash_output_detailed(path, on_progress=on_progress, cancelled=cancelled)
    return overall, tuple((name, size) for name, size, _sha in entries)
