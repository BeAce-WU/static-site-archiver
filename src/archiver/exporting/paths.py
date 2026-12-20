"""Deterministic, collision-safe archive path planning."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from urllib.parse import unquote

from archiver.crawler.models import RawPage
from archiver.crawler.url_policy import UrlPolicyError, normalize_http_url

from .models import ArchivePlan, ExportContractError, PlannedPage


_RESERVED_NAMES = frozenset(
    {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
)
_NON_SLUG = re.compile(r"[^a-z0-9]+")
_PAGE_SUFFIXES = (".html", ".htm", ".xhtml")
_HASH_LENGTHS = (12, 16, 24, 32, 64)


def slugify_filename_part(value: str, *, fallback: str = "page", maximum: int = 48) -> str:
    """Return a short lowercase ASCII slug made only of a-z, 0-9 and hyphen."""

    ascii_value = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = _NON_SLUG.sub("-", ascii_value).strip("-")
    slug = slug[:maximum].rstrip("-")
    if not slug:
        slug = fallback
    if slug.casefold() in _RESERVED_NAMES:
        slug = f"page-{slug}"[:maximum].rstrip("-")
    return slug or fallback


def _slug_from_url(url: str) -> str:
    parsed = normalize_http_url(url)
    decoded = unquote(parsed.path, encoding="utf-8", errors="replace")
    segments = [segment for segment in decoded.split("/") if segment]
    raw = segments[-1] if segments else parsed.host.split(".")[0]
    lowered = raw.lower()
    for suffix in _PAGE_SUFFIXES:
        if lowered.endswith(suffix) and len(raw) > len(suffix):
            raw = raw[: -len(suffix)]
            break
    fallback = slugify_filename_part(parsed.host.split(".")[0], fallback="page")
    return slugify_filename_part(raw, fallback=fallback)


def archive_path_for_url(url: str, *, hash_length: int = 12) -> str:
    """Build the canonical page path before case-insensitive collision checks."""

    if hash_length not in _HASH_LENGTHS:
        raise ValueError("unsupported hash length")
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return f"pages/{_slug_from_url(url)}-{digest[:hash_length]}.html"


def build_archive_plan(
    pages: Iterable[RawPage],
    *,
    start_url: str | None = None,
) -> ArchivePlan:
    """Group pages by final URL and assign deterministic safe archive paths."""

    raw_pages = list(pages)
    if not raw_pages:
        raise ExportContractError("cannot build an archive plan without pages")

    requested_by_final: dict[str, list[str]] = {}
    input_order: list[str] = []
    for page in raw_pages:
        if not isinstance(page, RawPage):
            raise ExportContractError("plan entries must be crawler RawPage objects")
        try:
            requested = normalize_http_url(page.requested_url).url
            final = normalize_http_url(page.final_url).url
        except UrlPolicyError as exc:
            raise ExportContractError("page URL is not a valid HTTP(S) URL") from exc
        if final not in requested_by_final:
            requested_by_final[final] = []
            input_order.append(final)
        if requested not in requested_by_final[final]:
            requested_by_final[final].append(requested)

    if start_url is not None:
        try:
            start_key = normalize_http_url(start_url).url
        except UrlPolicyError as exc:
            raise ExportContractError("start_url is not a valid HTTP(S) URL") from exc
    else:
        start_key = normalize_http_url(raw_pages[0].requested_url).url

    finals = sorted(requested_by_final)
    hash_lengths = {url: _HASH_LENGTHS[0] for url in finals}
    paths: dict[str, str] = {}
    while True:
        paths = {url: archive_path_for_url(url, hash_length=hash_lengths[url]) for url in finals}
        folded: dict[str, list[str]] = defaultdict(list)
        for url, path in paths.items():
            folded[path.casefold()].append(url)
        collisions = [group for group in folded.values() if len(group) > 1]
        if not collisions:
            break
        changed = False
        for group in collisions:
            for url in group:
                length = hash_lengths[url]
                index = _HASH_LENGTHS.index(length)
                if index + 1 >= len(_HASH_LENGTHS):
                    raise ExportContractError("unable to disambiguate archive filenames")
                hash_lengths[url] = _HASH_LENGTHS[index + 1]
                changed = True
        if not changed:
            raise ExportContractError("unable to disambiguate archive filenames")

    start_final: str | None = None
    for final in finals:
        aliases = requested_by_final[final]
        if final == start_key or start_key in aliases:
            start_final = final
            break
    if start_final is None:
        start_final = input_order[0]
    ordered_finals = [start_final] + [url for url in finals if url != start_final]

    planned_pages = tuple(
        PlannedPage(
            canonical_url=url,
            archive_path=paths[url],
            requested_urls=tuple(requested_by_final[url]),
            is_start=(url == start_final),
        )
        for url in ordered_finals
    )
    planned = {page.canonical_url: page.archive_path for page in planned_pages}

    # Canonical final URLs always win.  A requested alias that is itself the
    # final URL of another page maps to that final page, never to two paths.
    link_paths: dict[str, str] = dict(planned)
    for page in planned_pages:
        for requested in page.requested_urls:
            if requested not in link_paths:
                link_paths[requested] = planned[page.canonical_url]
    return ArchivePlan(pages=planned_pages, link_paths=link_paths, start_url=start_key)
