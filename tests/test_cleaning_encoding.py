"""Encoding and byte-safety tests for the offline cleaning stage."""

from __future__ import annotations

from archiver.cleaning.encoding import decode_page
from archiver.crawler.models import RawPage


URL = "https://example.test/docs/encoding.html"


def _page(body: bytes, charset: str) -> RawPage:
    return RawPage(URL, URL, 0, 200, "text/html", charset, body)


def test_utf8_unicode_text_is_preserved() -> None:
    text = "中文正文、café、naïve 与 emoji 😀"
    decoded = decode_page(_page(text.encode("utf-8"), "utf-8"))
    assert decoded.text == text
    assert decoded.charset == "utf-8"
    assert decoded.warnings == ()


def test_utf8_bom_overrides_a_conflicting_hint() -> None:
    decoded = decode_page(_page(b"\xef\xbb\xbf<html>\xe4\xb8\xad\xe6\x96\x87</html>", "windows-1252"))
    assert decoded.charset == "utf-8-sig"
    assert decoded.text == "<html>中文</html>"


def test_utf16_bom_is_decoded_and_bom_removed() -> None:
    decoded = decode_page(_page("<p>编码测试</p>".encode("utf-16"), "windows-1252"))
    assert decoded.charset == "utf-16"
    assert decoded.text == "<p>编码测试</p>"


def test_declared_gb18030_document_is_decoded_losslessly() -> None:
    text = "<html><body><p>中文编码清洗测试：正文、标题与列表。</p></body></html>"
    decoded = decode_page(_page(text.encode("gb18030"), "gb18030"))
    assert decoded.text == text
    assert decoded.charset == "gb18030"


def test_unknown_hint_uses_charset_normalizer_for_valid_bytes() -> None:
    decoded = decode_page(_page(b"plain ascii fixture", "not-a-real-codec"))
    assert decoded.text == "plain ascii fixture"
    assert "encoding_detected" in decoded.warnings


def test_invalid_utf8_falls_back_to_replacement_when_detector_cannot_help(monkeypatch) -> None:
    import archiver.cleaning.encoding as encoding_module

    monkeypatch.setattr(encoding_module, "_detect_with_charset_normalizer", lambda raw: None)
    decoded = decode_page(_page(b"before\xffafter", "utf-8"))
    assert decoded.text == "before\ufffdafter"
    assert "invalid_bytes_replaced" in decoded.warnings


def test_control_characters_are_removed_but_layout_whitespace_is_kept() -> None:
    raw = "a\x00b\x08c\td\ne\rf\x7fg\x9f".encode("utf-8")
    decoded = decode_page(_page(raw, "utf-8"))
    assert decoded.text == "abc\td\ne\rfg"
    assert "control_characters_removed" in decoded.warnings
