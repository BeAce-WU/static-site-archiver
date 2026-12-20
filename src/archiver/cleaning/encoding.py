"""Decode raw crawled bytes into safe Unicode for generic HTML cleaning."""

from __future__ import annotations

from dataclasses import dataclass

import charset_normalizer

from archiver.crawler.models import RawPage


_UTF8_BOM = b"\xef\xbb\xbf"
_UTF16_BOMS = (b"\xff\xfe", b"\xfe\xff")


@dataclass(frozen=True, slots=True)
class DecodedText:
    text: str
    charset: str
    warnings: tuple[str, ...] = ()


def _remove_disallowed_controls(text: str) -> tuple[str, bool]:
    cleaned: list[str] = []
    changed = False
    for char in text:
        codepoint = ord(char)
        if char in "\t\n\r" or (codepoint >= 0x20 and not 0x7F <= codepoint <= 0x9F):
            cleaned.append(char)
        else:
            changed = True
    return "".join(cleaned), changed


def _detect_with_charset_normalizer(raw: bytes) -> tuple[str, str] | None:
    best = charset_normalizer.from_bytes(raw).best()
    if best is None or not best.encoding:
        return None
    try:
        return str(best), str(best.encoding)
    except Exception:
        return None


def decode_page(page: RawPage) -> DecodedText:
    """Apply the planned encoding order without making network requests."""

    raw = bytes(page.body)
    warnings: list[str] = []
    hint = (page.charset or "").strip().lower()
    forced: str | None = None
    if raw.startswith(_UTF8_BOM):
        forced = "utf-8-sig"
    elif raw.startswith(_UTF16_BOMS):
        forced = "utf-16"

    if forced is not None:
        try:
            text = raw.decode(forced, errors="strict")
        except UnicodeDecodeError:
            text = raw.decode(forced, errors="replace")
            warnings.append("invalid_bytes_replaced")
        charset = forced
    else:
        text = None
        charset = hint or "utf-8"
        try:
            text = raw.decode(charset, errors="strict")
        except (LookupError, UnicodeDecodeError):
            detected = _detect_with_charset_normalizer(raw)
            if detected is not None:
                text, charset = detected
                warnings.append("encoding_detected")
            else:
                charset = hint or "utf-8"
                try:
                    text = raw.decode(charset, errors="replace")
                except LookupError:
                    charset = "utf-8"
                    text = raw.decode(charset, errors="replace")
                warnings.append("invalid_bytes_replaced")

    cleaned, controls_changed = _remove_disallowed_controls(text)
    if controls_changed:
        warnings.append("control_characters_removed")
    return DecodedText(cleaned, charset, tuple(warnings))
