"""Deterministic, validated ZIP creation for an already staged archive."""

from __future__ import annotations

import posixpath
import zipfile
from pathlib import Path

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
    root = source_root.resolve()
    with zipfile.ZipFile(
        destination,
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
            archive.writestr(
                info,
                file_path.read_bytes(),
                compress_type=compression,
                compresslevel=None if compression == zipfile.ZIP_STORED else 1,
            )

    with zipfile.ZipFile(destination, "r") as archive:
        if archive.namelist() != normalized:
            raise ExportError("ZIP member list changed during verification")
        if archive.testzip() is not None:
            raise ExportError("ZIP CRC verification failed")
        for info in archive.infolist():
            _validate_member(info.filename)
            if info.is_dir():
                raise ExportError("unexpected directory member in ZIP")
