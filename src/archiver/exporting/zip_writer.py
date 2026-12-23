"""Deterministic, validated ZIP creation for an already staged archive."""

from __future__ import annotations

import posixpath
import shutil
import zipfile
from pathlib import Path

from archiver import bench as _bench
from archiver.fs_utils import long_path

from .models import ExportError


_FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)
_STORED_SUFFIXES = frozenset(
    {
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".ico",
        ".woff", ".woff2", ".zip", ".gz", ".br", ".xz", ".7z", ".rar",
        ".mp3", ".mp4", ".webm", ".mov", ".pdf",
    }
)


def _compression_for(name: str) -> int:
    return zipfile.ZIP_STORED if posixpath.splitext(name)[1].lower() in _STORED_SUFFIXES else zipfile.ZIP_DEFLATED


def _validate_member(name: str) -> str:
    if (
        not name
        or name.startswith("/")
        or "\\" in name
        or ":" in name
        or ".." in name.split("/")
        or posixpath.normpath(name) != name
    ):
        raise ExportError(f"unsafe ZIP member name: {name!r}")
    return name


def write_verified_zip(
    source_root: Path,
    members: list[str],
    destination: Path,
) -> None:
    """Write fixed-metadata member order and verify CRC/name invariants."""

    normalized = [_validate_member(name) for name in members]
    if len(set(normalized)) != len(normalized):
        raise ExportError("duplicate ZIP member names")
    if _bench.active():
        stored_count = sum(1 for name in normalized if _compression_for(name) == zipfile.ZIP_STORED)
        _bench.set_counter("zip.members", len(normalized))
        _bench.set_counter("zip.stored", stored_count)
        _bench.set_counter("zip.deflated", len(normalized) - stored_count)
    root = source_root.resolve()
    _write_started = _bench.now()
    with zipfile.ZipFile(
        long_path(destination),
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=1,
    ) as archive:
        for name in normalized:
            file_path = (root / name).resolve()
            if not file_path.is_relative_to(root) or not file_path.is_file():
                raise ExportError(f"ZIP member is missing or outside staging: {name!r}")
            info = zipfile.ZipInfo(name, date_time=_FIXED_ZIP_TIME)
            compression = _compression_for(name)
            info.compress_type = compression
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            # Stream one member at a time instead of loading a whole big asset
            # into memory. ZIP_STORED is used for already-compressed resources.
            with long_path(file_path).open("rb") as source, archive.open(info, "w") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
    _bench.record("zip.write", _bench.now() - _write_started)

    _verify_started = _bench.now()
    with zipfile.ZipFile(long_path(destination), "r") as archive:
        if archive.namelist() != normalized:
            raise ExportError("ZIP member list changed during verification")
        if archive.testzip() is not None:
            raise ExportError("ZIP CRC verification failed")
        for info in archive.infolist():
            _validate_member(info.filename)
            if info.is_dir():
                raise ExportError("unexpected directory member in ZIP")
    _bench.record("zip.verify", _bench.now() - _verify_started)
