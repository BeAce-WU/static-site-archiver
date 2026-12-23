"""Static HTML charset handling and anchor extraction (no JavaScript)."""

from __future__ import annotations

import codecs
import re
from dataclasses import dataclass
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import urljoin


_META_CHARSET_RE = re.compile(
    rb"charset\s*=\s*[\"']?\s*([a-z0-9][a-z0-9._-]*)",
    re.IGNORECASE,
)
_ENCODING_ALIASES = {
    "gb2312": "gb18030",
    "gbk": "gb18030",
    "gb18030": "gb18030",
}
HTML_CONTENT_TYPES = frozenset({"text/html", "application/xhtml+xml"})


@dataclass(frozen=True, slots=True)
class DecodedHtml:
    text: str
    charset: str


def parse_content_type(value: str | None) -> tuple[str, str | None]:
    """Return lower-case media type and declared charset, if any."""

    if not value:
        return "application/octet-stream", None
    message = Message()
    message["content-type"] = value
    media_type = message.get_content_type().lower()
    charset = message.get_content_charset()
    return media_type, charset.lower() if charset else None


def _canonical_encoding(name: str | None) -> str | None:
    if not name:
        return None
    candidate = name.strip().strip("\"'").lower()
    if candidate in _ENCODING_ALIASES:
        return _ENCODING_ALIASES[candidate]
    try:
        codec_name = codecs.lookup(candidate).name
    except LookupError:
        return None
    return _ENCODING_ALIASES.get(codec_name, codec_name)


def _charset_from_meta(body: bytes) -> str | None:
    match = _META_CHARSET_RE.search(body[:4096])
    if match is None:
        return None
    return _canonical_encoding(match.group(1).decode("ascii", "ignore"))


def decode_html(body: bytes, content_type_header: str | None = None) -> DecodedHtml:
    """Decode HTML bytes using BOM, header, meta and finally UTF-8 fallback.

    Decoding is only for link discovery.  The raw bytes are preserved on
    ``RawPage`` so the cleaning stage can make its own final encoding decision.
    """

    if not isinstance(body, (bytes, bytearray)):
        raise TypeError("HTML body must be bytes")
    raw = bytes(body)
    _, header_charset = parse_content_type(content_type_header)
    if raw.startswith(b"\xef\xbb\xbf"):
        encoding: str | None = "utf-8-sig"
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    else:
        encoding = _canonical_encoding(header_charset) or _charset_from_meta(raw)
    if encoding is None:
        encoding = "utf-8"
    try:
        text = raw.decode(encoding, errors="replace")
    except LookupError:
        encoding = "utf-8"
        text = raw.decode(encoding, errors="replace")
    return DecodedHtml(text=text, charset=encoding)


class _StaticLinkParser(HTMLParser):
    """Collect only anchors and the first base href from static markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.base_href: str | None = None
        self.anchors: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        lowered = tag.lower()
        if lowered == "base" and self.base_href is None:
            href = self._first_attr(attrs, "href")
            if href is not None:
                self.base_href = href.strip()
        elif lowered == "a":
            href = self._first_attr(attrs, "href")
            if href is not None:
                stripped = href.strip()
                if stripped:
                    self.anchors.append(stripped)

    @staticmethod
    def _first_attr(
        attrs: list[tuple[str, str | None]],
        wanted: str,
    ) -> str | None:
        for name, value in attrs:
            if name.lower() == wanted:
                return value
        return None


def extract_links(html: str, document_url: str) -> tuple[str, ...]:
    """Return absolute anchor URLs in document order, resolved via ``<base>``.

    The parser never executes scripts or loads resources.  Text inside
    ``<script>`` and ``<style>`` is data to HTMLParser, not a start tag.
    """

    parser = _StaticLinkParser()
    parser.feed(html)
    parser.close()
    try:
        effective_base = (
            urljoin(document_url, parser.base_href)
            if parser.base_href is not None
            else document_url
        )
    except ValueError:
        # A malformed <base> (for example an unescaped non-ASCII authority
        # that urlsplit rejects under NFKC) must not discard every valid link.
        effective_base = document_url
    resolved: list[str] = []
    for href in parser.anchors:
        try:
            resolved.append(urljoin(effective_base, href))
        except ValueError:
            continue
    return tuple(resolved)
