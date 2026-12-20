"""Public value objects for the generic HTML cleaning stage."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CleaningContractError(ValueError):
    """The caller supplied an invalid page, archive path or link map."""


class ExtractionMode(str, Enum):
    """Which extraction strategy produced the cleaned content."""

    TRAFILATURA = "trafilatura"
    FALLBACK = "fallback"
    EMPTY = "empty"


@dataclass(frozen=True, slots=True)
class CleaningStats:
    """Content-free measurements for one cleaned page."""

    input_bytes: int
    text_chars: int
    extraction_mode: ExtractionMode
    removed_elements: int
    removed_attributes: int
    internal_links: int
    external_links: int
    dropped_links: int


@dataclass(frozen=True, slots=True)
class CleanedPage:
    """Sanitised body fragment ready for the export stage.

    ``html_fragment`` never contains a document shell, ``<head>``, scripts,
    forms, media tags or remote resource references.  Creating filenames,
    page templates, navigation indexes and archives belongs to stage 4.
    """

    source_url: str
    archive_path: str
    title: str
    lang: str | None
    html_fragment: str
    stats: CleaningStats
    warnings: tuple[str, ...] = ()
    stylesheets: tuple[str, ...] = ()
    styled: bool = False
    local_assets: bool = False
