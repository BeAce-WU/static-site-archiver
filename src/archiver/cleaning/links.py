"""Rewrite surviving anchors into safe archive-relative or external links."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import quote, unquote, urldefrag, urljoin

from lxml import etree

from archiver.crawler.url_policy import UrlPolicyError, normalize_http_url

from .models import CleaningContractError


EXTERNAL_LINK_REL = "nofollow noopener noreferrer"
_WINDOWS_INVALID = frozenset('<>:"|?*')
_DRIVE_RE = re.compile(r"^[A-Za-z]:")


@dataclass(slots=True)
class LinkRewriteStats:
    internal_links: int = 0
    external_links: int = 0
    dropped_links: int = 0


def validate_archive_path(path: str) -> str:
    """Validate a root-relative POSIX archive path supplied by stage 4."""

    if not isinstance(path, str) or not path:
        raise CleaningContractError("archive path must be a non-empty relative POSIX path")
    if "\\" in path or path.startswith("/") or _DRIVE_RE.match(path):
        raise CleaningContractError("archive path must not be absolute or contain backslashes")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in path):
        raise CleaningContractError("archive path contains a control character")
    if any(char in _WINDOWS_INVALID for char in path):
        raise CleaningContractError("archive path contains a character unsafe for output files")
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise CleaningContractError("archive path contains an empty or dot segment")
    if posixpath.normpath(path) != path:
        raise CleaningContractError("archive path is not normalized")
    return path


def normalize_archive_paths(archive_paths: Mapping[str, str]) -> dict[str, str]:
    """Validate and canonicalise a caller-provided URL -> archive path map."""

    if not isinstance(archive_paths, Mapping):
        raise CleaningContractError("archive_paths must be a mapping")
    validated: dict[str, str] = {}
    for raw_url, raw_path in archive_paths.items():
        if not isinstance(raw_url, str):
            raise CleaningContractError("archive_paths keys must be URL strings")
        try:
            key = normalize_http_url(raw_url).url
        except UrlPolicyError as exc:
            raise CleaningContractError(f"invalid archive_paths URL key: {raw_url!r}") from exc
        path = validate_archive_path(raw_path)
        previous = validated.get(key)
        if previous is not None and previous != path:
            raise CleaningContractError(f"conflicting archive paths for URL {key!r}")
        validated[key] = path
    return validated


def _encode_fragment(fragment: str) -> str:
    # Normalise both raw Unicode fragments and existing percent escapes.
    decoded = unquote(fragment, encoding="utf-8", errors="replace")
    return quote(decoded, safe="-._~")


def _encode_relative_path(path: str) -> str:
    return quote(path, safe="/-._~")


class LinkRewriter:
    """Apply mapping-only link policy to anchors in a sanitised fragment."""

    __slots__ = ("_archive_path", "_archive_paths", "_base_url", "_current_dir")

    def __init__(
        self,
        *,
        archive_path: str,
        archive_paths: Mapping[str, str],
        base_url: str,
    ) -> None:
        self._archive_path = validate_archive_path(archive_path)
        self._archive_paths = normalize_archive_paths(archive_paths)
        self._base_url = normalize_http_url(base_url).url
        self._current_dir = posixpath.dirname(self._archive_path) or "."

    def rewrite(self, container: etree._Element) -> LinkRewriteStats:
        stats = LinkRewriteStats()
        for anchor in container.iter("a"):
            if "href" not in anchor.attrib:
                continue
            raw_href = (anchor.get("href") or "").strip()
            try:
                joined = urljoin(self._base_url, raw_href)
                target = normalize_http_url(joined)
            except (UrlPolicyError, ValueError):
                anchor.attrib.pop("href", None)
                anchor.attrib.pop("rel", None)
                stats.dropped_links += 1
                continue

            raw_fragment = urldefrag(joined).fragment
            fragment = _encode_fragment(raw_fragment) if raw_fragment else ""
            suffix = f"#{fragment}" if fragment else ""
            mapped = self._archive_paths.get(target.url)
            if mapped is not None:
                if mapped == self._archive_path and fragment:
                    href = suffix
                else:
                    relative = posixpath.relpath(mapped, start=self._current_dir)
                    href = _encode_relative_path(relative) + suffix
                anchor.set("href", href)
                anchor.attrib.pop("rel", None)
                stats.internal_links += 1
            else:
                # Mapping-only rule: anything not present is an external link,
                # including in-scope URLs that were not archived.
                anchor.set("href", target.url + suffix)
                anchor.set("rel", EXTERNAL_LINK_REL)
                stats.external_links += 1
        return stats
