"""Orchestrate decode, generic extraction, sanitisation and link rewriting."""

from __future__ import annotations

import re
import posixpath
from collections.abc import Mapping
from urllib.parse import quote, urljoin

from lxml import etree

from archiver.crawler.links import HTML_CONTENT_TYPES
from archiver.crawler.models import RawPage
from archiver.crawler.url_policy import UrlPolicyError, normalize_http_url

from .encoding import decode_page
from .extractor import extract_main_content, parse_document
from .links import LinkRewriter, normalize_archive_paths, validate_archive_path
from .models import (
    CleanedPage,
    CleaningContractError,
    CleaningStats,
    ExtractionMode,
)
from .sanitizer import AllowedHtmlSanitizer, restore_anchor_ids, serialize_fragment


_LANG_RE = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*")
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def _unique(items: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(items))


def _clean_title(value: str) -> str:
    return " ".join(value.split())[:512]


def _extract_title(document: etree._Element) -> str:
    title = _clean_title("".join(document.xpath("string(//title[1])")).strip())
    if title:
        return title
    headings = document.xpath("//h1")
    for heading in headings:
        candidate = _clean_title("".join(heading.itertext()))
        if candidate:
            return candidate
    return ""


def _extract_lang(document: etree._Element) -> str | None:
    roots = document.xpath("/html")
    if not roots:
        return None
    value = roots[0].get("lang") or roots[0].get(_XML_LANG)
    if not value:
        return None
    value = value.strip()
    return value if _LANG_RE.fullmatch(value) else None


def _effective_base_url(document: etree._Element, final_url: str) -> str:
    canonical_final = normalize_http_url(final_url).url
    bases = document.xpath("//base[@href]")
    if bases:
        raw = (bases[0].get("href") or "").strip()
        if raw:
            from urllib.parse import urljoin

            try:
                return normalize_http_url(urljoin(canonical_final, raw)).url
            except (UrlPolicyError, ValueError):
                pass
    return canonical_final


class PageCleaner:
    """Stateless, offline cleaner for one ``RawPage`` at a time."""

    __slots__ = ("_sanitizer",)

    def __init__(self) -> None:
        self._sanitizer = AllowedHtmlSanitizer()

    def clean(
        self,
        page: RawPage,
        *,
        archive_path: str,
        archive_paths: Mapping[str, str],
        preserve_style: bool = False,
        asset_map: Mapping[str, str] | None = None,
        stylesheets: tuple[str, ...] = (),
    ) -> CleanedPage:
        if not isinstance(page, RawPage):
            raise CleaningContractError("page must be a crawler RawPage")
        if page.content_type.lower() not in HTML_CONTENT_TYPES:
            raise CleaningContractError("page is not HTML/XHTML content")
        archive_path = validate_archive_path(archive_path)
        try:
            source_url = normalize_http_url(page.final_url).url
        except UrlPolicyError as exc:
            raise CleaningContractError("page.final_url is not a valid HTTP(S) URL") from exc
        validated_map = normalize_archive_paths(archive_paths)

        warnings: list[str] = []
        decoded = decode_page(page)
        warnings.extend(decoded.warnings)
        document = parse_document(decoded.text)
        if document is None:
            warnings.append("html_parse_empty")
            return self._empty_result(source_url, archive_path, warnings, len(page.body))

        title = _extract_title(document)
        lang = _extract_lang(document)
        base_url = _effective_base_url(document, source_url)
        if preserve_style:
            from archiver.styling import build_styled_content

            styled = build_styled_content(
                document,
                base_url=base_url,
                archive_path=archive_path,
                asset_paths=dict(asset_map or {}),
            )
            rewriter = LinkRewriter(
                archive_path=archive_path,
                archive_paths=validated_map,
                base_url=base_url,
            )
            link_stats = rewriter.rewrite(styled.container)
            fragment = serialize_fragment(styled.container)
            mode = ExtractionMode.FALLBACK if fragment and styled.text_chars else ExtractionMode.EMPTY
            if not fragment:
                warnings.append("styled_content_empty")
            return CleanedPage(
                source_url=source_url,
                archive_path=archive_path,
                title=title,
                lang=lang,
                html_fragment=fragment,
                stats=CleaningStats(
                    input_bytes=len(page.body),
                    text_chars=styled.text_chars if fragment else 0,
                    extraction_mode=mode,
                    removed_elements=styled.removed_elements,
                    removed_attributes=styled.removed_attributes,
                    internal_links=link_stats.internal_links,
                    external_links=link_stats.external_links,
                    dropped_links=link_stats.dropped_links,
                ),
                warnings=_unique(warnings),
                stylesheets=tuple(stylesheets),
                styled=True,
            )
        has_assets = bool(asset_map)
        extraction = extract_main_content(decoded.text, document, include_images=has_assets)
        warnings.extend(extraction.warnings)
        if extraction.root is None:
            warnings.append("no_main_content")
            return CleanedPage(
                source_url=source_url,
                archive_path=archive_path,
                title=title,
                lang=lang,
                html_fragment="",
                stats=CleaningStats(
                    input_bytes=len(page.body),
                    text_chars=0,
                    extraction_mode=ExtractionMode.EMPTY,
                    removed_elements=0,
                    removed_attributes=0,
                    internal_links=0,
                    external_links=0,
                    dropped_links=0,
                ),
                warnings=_unique(warnings),
            )

        sanitized = self._sanitizer.sanitize(extraction.root, keep_images=has_assets)
        kept_images = self._localize_images(sanitized.container, base_url, dict(asset_map or {}), archive_path) if has_assets else 0
        restore_anchor_ids(sanitized.container, document)
        rewriter = LinkRewriter(
            archive_path=archive_path,
            archive_paths=validated_map,
            base_url=base_url,
        )
        link_stats = rewriter.rewrite(sanitized.container)
        fragment = serialize_fragment(sanitized.container)
        mode = extraction.mode if fragment and sanitized.text_chars else ExtractionMode.EMPTY
        if not fragment:
            warnings.append("sanitized_content_empty")
        return CleanedPage(
            source_url=source_url,
            archive_path=archive_path,
            title=title,
            lang=lang,
            html_fragment=fragment,
            stats=CleaningStats(
                input_bytes=len(page.body),
                text_chars=sanitized.text_chars if fragment else 0,
                extraction_mode=mode,
                removed_elements=sanitized.removed_elements,
                removed_attributes=sanitized.removed_attributes,
                internal_links=link_stats.internal_links,
                external_links=link_stats.external_links,
                dropped_links=link_stats.dropped_links,
            ),
            warnings=_unique(warnings),
            local_assets=kept_images > 0,
        )

    @staticmethod
    def _localize_images(container: etree._Element, base_url: str, asset_map, archive_path: str) -> int:
        """Point sanitised reader images at bundled files; drop unmapped ones to alt text."""

        kept = 0
        current_dir = posixpath.dirname(archive_path) or "."
        for img in list(container.iter("img")):
            raw = (img.get("src") or "").strip()
            try:
                target = normalize_http_url(urljoin(base_url, raw)).url if raw else ""
            except (UrlPolicyError, ValueError):
                target = ""
            asset = asset_map.get(target) if target else None
            parent = img.getparent()
            if asset is None:
                alt = " ".join((img.get("alt") or "").split())
                tail = img.tail or ""
                if parent is not None:
                    replacement = (alt + tail) if alt else tail
                    previous = img.getprevious()
                    if previous is None:
                        parent.text = (parent.text or "") + replacement
                    else:
                        previous.tail = (previous.tail or "") + replacement
                    parent.remove(img)
                continue
            img.set("src", quote(posixpath.relpath(asset, start=current_dir), safe="/-._~"))
            for attribute in ("style", "class", "srcset", "data-src", "loading"):
                img.attrib.pop(attribute, None)
            kept += 1
        return kept

    @staticmethod
    def _empty_result(
        source_url: str,
        archive_path: str,
        warnings: list[str],
        input_bytes: int,
    ) -> CleanedPage:
        return CleanedPage(
            source_url=source_url,
            archive_path=archive_path,
            title="",
            lang=None,
            html_fragment="",
            stats=CleaningStats(
                input_bytes=input_bytes,
                text_chars=0,
                extraction_mode=ExtractionMode.EMPTY,
                removed_elements=0,
                removed_attributes=0,
                internal_links=0,
                external_links=0,
                dropped_links=0,
            ),
            warnings=_unique(warnings),
        )
