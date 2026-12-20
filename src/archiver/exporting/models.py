"""Public models for the offline archive export stage."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class ExportFormat(str, Enum):
    FOLDER = "folder"
    ZIP = "zip"


class ExportError(RuntimeError):
    """Base error for an export that cannot be completed."""


class ExportContractError(ExportError, ValueError):
    """Inputs do not match the path plan or sanitised-fragment contract."""


class OutputExistsError(ExportError, FileExistsError):
    """The final destination already exists and is never overwritten."""


@dataclass(frozen=True, slots=True)
class PlannedPage:
    canonical_url: str
    archive_path: str
    requested_urls: tuple[str, ...]
    is_start: bool = False


@dataclass(frozen=True, slots=True)
class ArchivePlan:
    pages: tuple[PlannedPage, ...]
    link_paths: dict[str, str]
    start_url: str


@dataclass(frozen=True, slots=True)
class ExportOptions:
    format: ExportFormat = ExportFormat.FOLDER
    output_name: str | None = None
    output_subdir: str | None = None
    locale: str = "zh-CN"


@dataclass(frozen=True, slots=True)
class ExportResult:
    format: ExportFormat
    archive_name: str
    path: Path
    page_count: int
