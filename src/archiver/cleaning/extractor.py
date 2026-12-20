"""Generic main-content extraction with a deterministic DOM fallback."""

from __future__ import annotations

import copy
import re
import warnings
from dataclasses import dataclass

from lxml import etree, html
from urllib3.exceptions import DependencyWarning

from .models import ExtractionMode


_MIN_EXTRACTED_CHARS = 40
_MIN_FALLBACK_GAIN = 2.0
_FALLBACK_CONTAINER_TAGS = frozenset({"main", "article", "div", "section"})
_FALLBACK_NOISE_TAGS = frozenset(
    """
    applet audio base button canvas datalist dialog fieldset form frame frameset
    head iframe input label legend link map math menu meta meter nav noscript
    object optgroup option output picture progress script select style svg
    template textarea title video aside footer
    """.split()
)
_NOISE_ROLES = frozenset(
    {
        "navigation",
        "banner",
        "contentinfo",
        "complementary",
        "search",
        "dialog",
        "alertdialog",
        "menu",
        "menubar",
        "toolbar",
        "tablist",
    }
)
_NOISE_TOKENS = frozenset(
    """
    ad ads advert advertisement advertising sponsor sponsored promo promotion
    banner cookie cookies consent gdpr newsletter subscribe subscription popup
    modal overlay comment comments disqus share sharing social related
    recommended recommendation recommendations breadcrumb breadcrumbs pagination
    pager sidebar widget toolbar navbar navigation nav menu footer masthead
    respond responses
    """.split()
)
_COLUMN_WORDS = frozenset({"left", "right", "side"})
_COLUMN_NOUNS = frozenset({"column", "col", "rail", "bar", "sidebar"})
_PROMO_NOUNS = frozenset({"card", "cards", "widget", "banner", "recommend", "recommendations", "recommendation"})
_TOKEN_SPLIT_RE = re.compile(r"[^a-z0-9]+")
_HIDDEN_STYLE_RE = re.compile(
    r"(?:display\s*:\s*none|visibility\s*:\s*hidden)",
    re.IGNORECASE,
)


@dataclass(slots=True)
class ExtractionResult:
    root: etree._Element | None
    mode: ExtractionMode
    warnings: tuple[str, ...] = ()


def make_html_parser() -> html.HTMLParser:
    """Return a recovery parser that never loads network resources."""

    return html.HTMLParser(
        encoding="utf-8",
        recover=True,
        no_network=True,
        remove_comments=True,
        remove_pis=True,
    )


def parse_document(text: str) -> etree._Element | None:
    """Parse already-decoded Unicode as UTF-8 bytes with a non-networked parser."""

    try:
        return html.document_fromstring(text.encode("utf-8"), parser=make_html_parser())
    except (etree.ParserError, ValueError):
        return None


def _local_name(tag: object) -> str | None:
    if not isinstance(tag, str):
        return None
    return tag.rsplit("}", 1)[-1].lower()


def _visible_text(element: etree._Element) -> str:
    return " ".join("".join(element.itertext()).split())


def _is_noise(element: etree._Element) -> bool:
    tag = _local_name(element.tag)
    if tag is None:
        return False
    if tag in _FALLBACK_NOISE_TAGS:
        return True
    role = (element.get("role") or "").strip().lower()
    if role in _NOISE_ROLES:
        return True
    if "hidden" in element.attrib or (element.get("aria-hidden") or "").lower() == "true":
        return True
    style = element.get("style") or ""
    if style and _HIDDEN_STYLE_RE.search(style):
        return True
    tokens: set[str] = set()
    for attribute in ("class", "id"):
        value = element.get(attribute)
        if value:
            tokens.update(token for token in _TOKEN_SPLIT_RE.split(value.lower()) if token)
    # Generic layout/promo composites (not tied to any site): side/rail columns,
    # AI or promoted card grids, and previous/next link strips.
    if tokens & _COLUMN_WORDS and tokens & _COLUMN_NOUNS:
        return True
    if "ai" in tokens and tokens & _PROMO_NOUNS:
        return True
    if ("previous" in tokens or "prev" in tokens) and "next" in tokens:
        return True
    return bool(tokens & _NOISE_TOKENS)


def _remove_preserving_tail(element: etree._Element) -> None:
    parent = element.getparent()
    if parent is None:
        return
    tail = element.tail
    if tail:
        previous = element.getprevious()
        if previous is None:
            parent.text = (parent.text or "") + tail
        else:
            previous.tail = (previous.tail or "") + tail
    parent.remove(element)


def _prune_fallback_noise(root: etree._Element) -> None:
    for element in list(root.iter())[::-1]:
        if element is root or _local_name(element.tag) in {"html", "body"}:
            continue
        if _is_noise(element):
            _remove_preserving_tail(element)


def _score_candidate(element: etree._Element) -> float:
    text = _visible_text(element)
    if not text:
        return float("-inf")
    total = len(text)
    link_chars = 0
    for anchor in element.iter("a"):
        link_chars += len(_visible_text(anchor))
    link_chars = min(link_chars, total)
    non_link = total - link_chars
    paragraphs = len(element.xpath(".//p")) + 2 * len(element.xpath(".//blockquote"))
    headings = len(element.xpath(".//h1|.//h2|.//h3|.//h4|.//h5|.//h6"))
    link_density = min(link_chars / total, 0.9)
    base_score = non_link + 25 * min(paragraphs, 40) + 15 * min(headings, 20)
    score = base_score * (1.0 - link_density)
    tag = _local_name(element.tag)
    role = (element.get("role") or "").strip().lower()
    if tag in {"main", "article"} or role == "main":
        score *= 1.1
    if tag == "body":
        score *= 0.35
    return score


def _fallback_extract(document: etree._Element) -> etree._Element | None:
    working = copy.deepcopy(document)
    _prune_fallback_noise(working)

    candidates: list[etree._Element] = []
    seen: set[int] = set()
    for element in working.iter():
        if not isinstance(element.tag, str):
            continue
        tag = _local_name(element.tag)
        role = (element.get("role") or "").strip().lower()
        if tag in _FALLBACK_CONTAINER_TAGS or role == "main":
            key = id(element)
            if key not in seen:
                candidates.append(element)
                seen.add(key)
    bodies = working.xpath("//body")
    if bodies:
        candidates.append(bodies[0])

    best: etree._Element | None = None
    best_score = float("-inf")
    for candidate in candidates:
        score = _score_candidate(candidate)
        if score > best_score:
            best = candidate
            best_score = score
    if best is None or best_score == float("-inf") or not _visible_text(best):
        return None
    return best


def _trafilatura_extract(text: str, *, include_images: bool = False) -> str | None:
    with warnings.catch_warnings():
        # urllib3 emits an optional-PySocks warning on import; SOCKS and
        # trafilatura's network helpers are never used by this offline step.
        warnings.simplefilter("ignore", DependencyWarning)
        import trafilatura

        return trafilatura.extract(
            text,
            output_format="html",
            include_comments=False,
            include_tables=True,
            include_images=include_images,
            include_formatting=True,
            include_links=True,
            favor_precision=True,
        )


def _parse_extracted_html(fragment: str | None) -> etree._Element | None:
    if not fragment or not fragment.strip():
        return None
    try:
        return html.document_fromstring(
            fragment.encode("utf-8"),
            parser=make_html_parser(),
        )
    except (etree.ParserError, ValueError):
        return None


def extract_main_content(
    text: str, document: etree._Element, *, include_images: bool = False
) -> ExtractionResult:
    """Select generic main content, preferring trafilatura with safe fallback."""

    warnings_out: list[str] = []
    extracted_root: etree._Element | None = None
    try:
        extracted_text = (
            _trafilatura_extract(text, include_images=True)
            if include_images
            else _trafilatura_extract(text)
        )
        extracted_root = _parse_extracted_html(extracted_text)
    except Exception:
        warnings_out.append("extraction_fallback_error")
        extracted_root = None

    if extracted_root is not None:
        extracted_chars = len(_visible_text(extracted_root))
        if extracted_chars >= _MIN_EXTRACTED_CHARS:
            return ExtractionResult(extracted_root, ExtractionMode.TRAFILATURA)
    else:
        extracted_chars = 0

    fallback_root = _fallback_extract(document)
    fallback_chars = len(_visible_text(fallback_root)) if fallback_root is not None else 0
    if extracted_root is not None:
        needed = max(_MIN_EXTRACTED_CHARS, int(extracted_chars * _MIN_FALLBACK_GAIN))
        if fallback_root is not None and fallback_chars >= needed:
            warnings_out.append("extraction_fallback_short")
            return ExtractionResult(fallback_root, ExtractionMode.FALLBACK, tuple(warnings_out))
        return ExtractionResult(extracted_root, ExtractionMode.TRAFILATURA, tuple(warnings_out))

    if fallback_root is not None and fallback_chars > 0:
        if "extraction_fallback_error" not in warnings_out:
            warnings_out.append("extraction_fallback_empty")
        return ExtractionResult(fallback_root, ExtractionMode.FALLBACK, tuple(warnings_out))
    return ExtractionResult(None, ExtractionMode.EMPTY, tuple(warnings_out))
