"""Allowlist-only HTML reconstruction using lxml."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass

from lxml import etree, html


_ALLOWED_TAGS = frozenset(
    """
    a abbr acronym b bdi bdo blockquote br caption cite code dd del details
    dfn dl dt em figcaption figure h1 h2 h3 h4 h5 h6 hr i ins kbd li mark ol p
    pre q s samp small strong sub summary sup table tbody td tfoot th thead
    time tr u ul var wbr
    """.split()
)

_DROP_TAGS = frozenset(
    """
    applet aside audio base button canvas datalist dialog fieldset font
    form frame frameset head iframe img input keygen label legend link map math
    menu meta meter nav noscript object optgroup option output param picture
    progress script select style svg template textarea title video
    footer
    """.split()
)

# libxml2's HTML4-era parser does not consistently treat newer HTML5 void
# elements as void.  An unclosed <embed> or <source> can therefore swallow all
# following siblings.  Remove the tag itself, but sanitise any parsed children
# as ordinary following content instead of discarding the rest of the page.
_UNWRAP_REMOVED_VOID_TAGS = frozenset(
    {"area", "basefont", "bgsound", "col", "embed", "keygen", "param", "source", "track", "wbr"}
)

_KEEP_EMPTY = frozenset(
    "br caption hr table tbody td tfoot th thead tr".split()
)

_GLOBAL_ATTRIBUTES = frozenset({"id", "title", "lang", "dir"})
_TAG_ATTRIBUTES = {
    "a": frozenset({"href"}),
    "td": frozenset({"colspan", "rowspan", "scope", "headers"}),
    "th": frozenset({"colspan", "rowspan", "scope", "headers"}),
    "ol": frozenset({"start", "reversed"}),
    "li": frozenset({"value"}),
    "details": frozenset({"open"}),
    "time": frozenset({"datetime"}),
}

_ID_RE = re.compile(r"[\w][\w.:-]{0,127}", re.UNICODE)
_LANG_RE = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*")
_SIGNED_INT_RE = re.compile(r"[+-]?[0-9]{1,10}")
_SCOPE_VALUES = frozenset({"row", "col", "rowgroup", "colgroup"})

# Public read-only aliases reused by the export-stage defence-in-depth check.
ALLOWED_HTML_TAGS = _ALLOWED_TAGS
GLOBAL_HTML_ATTRIBUTES = _GLOBAL_ATTRIBUTES
TAG_HTML_ATTRIBUTES = _TAG_ATTRIBUTES


@dataclass(slots=True)
class SanitizedContent:
    """Container whose children are serialized without the wrapper itself."""

    container: etree._Element
    removed_elements: int
    removed_attributes: int
    text_chars: int


def _local_name(tag: object) -> str | None:
    if not isinstance(tag, str):
        return None
    return tag.rsplit("}", 1)[-1].lower()


def _append_text(parent: etree._Element, text: str | None) -> None:
    if not text:
        return
    if len(parent):
        last = parent[-1]
        last.tail = (last.tail or "") + text
    else:
        parent.text = (parent.text or "") + text


def _clean_plain(value: str, maximum: int) -> str | None:
    normalized = " ".join(value.split())
    if not normalized:
        return None
    return normalized[:maximum]


def _clean_attribute(tag: str, name: str, value: str) -> str | None:
    if name == "id":
        return value if _ID_RE.fullmatch(value) else None
    if name == "title":
        return _clean_plain(value, 1024)
    if name == "lang":
        return value if _LANG_RE.fullmatch(value) else None
    if name == "dir":
        lowered = value.lower()
        return lowered if lowered in {"ltr", "rtl", "auto"} else None
    if name == "href":
        candidate = value.strip()
        return candidate if len(candidate) <= 8192 else None
    if name in {"colspan", "rowspan"}:
        if not value.isdigit():
            return None
        number = int(value)
        return str(number) if 1 <= number <= 1000 else None
    if name in {"start", "value"}:
        if not _SIGNED_INT_RE.fullmatch(value):
            return None
        number = int(value)
        return str(number) if abs(number) <= 1_000_000_000 else None
    if name == "scope":
        lowered = value.lower()
        return lowered if lowered in _SCOPE_VALUES else None
    if name == "headers":
        tokens = value.split()
        if not tokens or len(tokens) > 32:
            return None
        if any(not _ID_RE.fullmatch(token) for token in tokens):
            return None
        return " ".join(tokens)
    if name in {"open", "reversed"}:
        return ""
    if name == "datetime":
        candidate = " ".join(value.split())
        return candidate[:128] if candidate else None
    return None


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


def serialize_fragment(container: etree._Element) -> str:
    """Serialize only the children of the internal wrapper as safe HTML."""

    serialized = html.tostring(
        container,
        encoding="unicode",
        method="html",
        with_tail=False,
    )
    prefix = "<div>"
    suffix = "</div>"
    if serialized.startswith(prefix) and serialized.endswith(suffix):
        return serialized[len(prefix) : -len(suffix)]
    # Defensive fallback: never return a raw wrapper or unescaped top-level text.
    raise ValueError("sanitized wrapper serialized with an unexpected shape")


def restore_anchor_ids(container: etree._Element, original: etree._Element) -> int:
    """Reattach safe original IDs that a text extractor may have discarded.

    trafilatura keeps semantic markup but not arbitrary attributes.  For
    fragment links to keep working, an original safe ``id`` is matched back to
    an output element of the same tag and normalized visible text.  Ambiguous
    or already-used IDs are never duplicated.
    """

    available: dict[tuple[str, str], deque[str]] = defaultdict(deque)
    for element in original.iter():
        tag = _local_name(element.tag)
        if tag is None or tag not in _ALLOWED_TAGS:
            continue
        identifier = element.get("id")
        if not identifier or not _ID_RE.fullmatch(identifier):
            continue
        text = " ".join("".join(element.itertext()).split())
        if text:
            available[(tag, text)].append(identifier)

    used = {
        element.get("id")
        for element in container.iter()
        if isinstance(element.tag, str) and element.get("id")
    }
    restored = 0
    for element in container.iter():
        tag = _local_name(element.tag)
        if tag is None or element.get("id"):
            continue
        text = " ".join("".join(element.itertext()).split())
        queue = available.get((tag, text))
        if not queue:
            continue
        while queue and queue[0] in used:
            queue.popleft()
        if not queue:
            continue
        identifier = queue.popleft()
        element.set("id", identifier)
        used.add(identifier)
        restored += 1
    return restored


class AllowedHtmlSanitizer:
    """Rebuild an extracted fragment from an explicit tag/attribute allowlist."""

    __slots__ = ()

    def sanitize(self, source_root: etree._Element, *, keep_images: bool = False) -> SanitizedContent:
        container = etree.Element("div")
        removed_elements = 0
        removed_attributes = 0

        def clean_node(src: etree._Element, dst: etree._Element) -> None:
            nonlocal removed_elements, removed_attributes
            tag = _local_name(src.tag)
            if tag is None:
                removed_elements += 1
                _append_text(dst, src.tail)
                return
            if tag in _UNWRAP_REMOVED_VOID_TAGS:
                removed_elements += 1
                if src.text:
                    _append_text(dst, src.text)
                for child in src:
                    clean_node(child, dst)
                _append_text(dst, src.tail)
                return
            if tag == "img" and keep_images:
                # The caller resolves/validates src against the local asset map
                # after sanitisation; unmapped images are replaced by alt text.
                node = etree.SubElement(dst, "img")
                raw_src = (src.get("src") or "").strip()
                if len(raw_src) <= 8192 and raw_src:
                    node.set("src", raw_src)
                alt = _clean_plain(src.get("alt") or "", 1024)
                if alt:
                    node.set("alt", alt)
                for dimension in ("width", "height"):
                    number = (src.get(dimension) or "").strip()
                    if number.isdigit() and len(number) <= 5:
                        node.set(dimension, str(int(number)))
                removed_attributes += sum(1 for name in src.attrib if name.lower() not in {"src", "alt", "width", "height"})
                _append_text(dst, src.tail)
                return
            if tag in _DROP_TAGS:
                removed_elements += 1
                if tag == "img":
                    alt = src.get("alt")
                    if alt:
                        _append_text(dst, _clean_plain(alt, 2048))
                _append_text(dst, src.tail)
                return
            if tag not in _ALLOWED_TAGS:
                # Unknown or purely structural wrappers are removed while their
                # already-sanitised children and text remain in document order.
                if src.text:
                    _append_text(dst, src.text)
                for child in src:
                    clean_node(child, dst)
                _append_text(dst, src.tail)
                return

            node = etree.SubElement(dst, tag)
            allowed = _GLOBAL_ATTRIBUTES | _TAG_ATTRIBUTES.get(tag, frozenset())
            for raw_name, raw_value in src.attrib.items():
                if not isinstance(raw_name, str) or "{" in raw_name:
                    removed_attributes += 1
                    continue
                name = raw_name.lower()
                if name not in allowed:
                    removed_attributes += 1
                    continue
                cleaned = _clean_attribute(tag, name, str(raw_value))
                if cleaned is None:
                    removed_attributes += 1
                    continue
                node.set(name, cleaned)
            if src.text:
                node.text = src.text
            for child in src:
                clean_node(child, node)
            if src.tail:
                node.tail = src.tail

        clean_node(source_root, container)

        # Remove empty formatting/structure nodes without deleting anchor
        # targets (id-bearing elements) or table/section semantics.
        for element in list(container.iter())[::-1]:
            if element is container:
                continue
            tag = _local_name(element.tag)
            if tag is None:
                continue
            if (
                tag not in _KEEP_EMPTY
                and not (keep_images and tag == "img")
                and not element.get("id")
                and len(element) == 0
                and not "".join(element.itertext()).strip()
            ):
                _remove_preserving_tail(element)
                removed_elements += 1

        visible = " ".join("".join(container.itertext()).split())
        return SanitizedContent(
            container=container,
            removed_elements=removed_elements,
            removed_attributes=removed_attributes,
            text_chars=len(visible),
        )
