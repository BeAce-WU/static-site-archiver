"""Mapping-only link rewriting and archive-path contract tests."""

from __future__ import annotations

import pytest

from archiver.cleaning.extractor import parse_document
from archiver.cleaning.links import (
    EXTERNAL_LINK_REL,
    LinkRewriter,
    normalize_archive_paths,
    validate_archive_path,
)
from archiver.cleaning.models import CleaningContractError
from archiver.cleaning.sanitizer import AllowedHtmlSanitizer, serialize_fragment


BASE = "https://example.test/docs/guide/start.html"
CURRENT_PATH = "pages/docs/guide/start.html"


def _rewrite(markup: str, *, base_url: str = BASE, archive_path: str = CURRENT_PATH, mapping: dict[str, str]):
    document = parse_document(f"<html><body><article>{markup}</article></body></html>")
    assert document is not None
    sanitized = AllowedHtmlSanitizer().sanitize(document)
    stats = LinkRewriter(
        archive_path=archive_path,
        archive_paths=mapping,
        base_url=base_url,
    ).rewrite(sanitized.container)
    return sanitized.container, stats, serialize_fragment(sanitized.container)


def _anchors(container) -> dict[str, object]:
    return {anchor.get("id"): anchor for anchor in container.iter("a")}


def test_internal_links_become_relative_percent_encoded_and_keep_fragments() -> None:
    mapping = {
        BASE: CURRENT_PATH,
        "https://example.test/docs/guide/sibling.html": "pages/docs/guide/sibling.html",
        "https://example.test/docs/other.html?x=1&y=2": "pages/docs/other.html",
        "https://example.test/root.html": "pages/root.html",
        "https://example.test/docs/guide/caf%C3%A9.html": "pages/docs/guide/café.html",
        "https://example.test/docs/guide/target%20page.html": "pages/docs/guide/target page.html",
    }
    markup = """
      <a id="sibling" href="sibling.html">same directory</a>
      <a id="parent" href="../other.html?x=1&amp;y=2#part">query-specific target</a>
      <a id="root" href="/root.html">archive root</a>
      <a id="unicode" href="caf%C3%A9.html">encoded name</a>
      <a id="space" href="target%20page.html">space name</a>
      <a id="fragment" href="#section%20one">same-page encoded fragment</a>
      <a id="unicode-fragment" href="#本地锚点">same-page Unicode fragment</a>
      <a id="current-relative" href="start.html#again">current page through a relative path</a>
    """
    container, stats, fragment = _rewrite(markup, mapping=mapping)
    anchors = _anchors(container)
    expected = {
        "sibling": "sibling.html",
        "parent": "../other.html#part",
        "root": "../../root.html",
        "unicode": "caf%C3%A9.html",
        "space": "target%20page.html",
        "fragment": "#section%20one",
        "unicode-fragment": "#%E6%9C%AC%E5%9C%B0%E9%94%9A%E7%82%B9",
        "current-relative": "#again",
    }
    for key, href in expected.items():
        assert anchors[key].get("href") == href
        assert anchors[key].get("rel") is None
    assert stats.internal_links == 8
    assert stats.external_links == 0
    assert stats.dropped_links == 0
    assert fragment.count("<a ") == 8


def test_mapping_misses_are_external_even_when_the_url_is_in_scope_or_same_page() -> None:
    mapping = {
        "https://example.test/docs/other.html": "pages/docs/other.html",
        BASE: CURRENT_PATH,
    }
    markup = """
      <a id="same-page-no-map" href="#local">same-page fragment</a>
      <a id="in-scope-no-map" href="unarchived.html#part">in-scope unarchived</a>
      <a id="external" href="https://external.test/page?q=1#frag" rel="opener" target="_blank">external</a>
      <a id="protocol-relative" href="//cdn.external.test/resource">protocol relative</a>
      <a id="mapped-without-query" href="other.html">query-less target not mapped</a>
    """
    # Deliberately omit BASE so even a fragment-only link must be an external
    # absolute URL according to the "archive_paths only" rule.
    no_current_mapping = {"https://example.test/docs/other.html": "pages/docs/other.html"}
    container, stats, fragment = _rewrite(markup, mapping=no_current_mapping)
    anchors = _anchors(container)
    assert anchors["same-page-no-map"].get("href") == BASE + "#local"
    assert anchors["in-scope-no-map"].get("href") == "https://example.test/docs/guide/unarchived.html#part"
    assert anchors["external"].get("href") == "https://external.test/page?q=1#frag"
    assert anchors["protocol-relative"].get("href") == "https://cdn.external.test/resource"
    assert anchors["mapped-without-query"].get("href") == "https://example.test/docs/guide/other.html"
    for anchor in anchors.values():
        assert anchor.get("rel") == EXTERNAL_LINK_REL
        assert anchor.get("target") is None
    assert stats.internal_links == 0
    assert stats.external_links == 5
    assert stats.dropped_links == 0
    assert fragment.count('rel="nofollow noopener noreferrer"') == 5

    # Supplying BASE in the map enables only the matching URL; the query-less
    # variant remains a miss because the map is exact.
    container2, stats2, _ = _rewrite(markup, mapping=mapping)
    anchors2 = _anchors(container2)
    assert anchors2["same-page-no-map"].get("href") == "#local"
    assert anchors2["same-page-no-map"].get("rel") is None
    assert anchors2["mapped-without-query"].get("href") == "https://example.test/docs/guide/other.html"
    assert stats2.internal_links == 1
    assert stats2.external_links == 4


def test_dangerous_protocols_credentials_and_malformed_urls_lose_href_only() -> None:
    markup = """
      <a id="script" href="javascript:alert(1)">script text</a>
      <a id="mixed" href="JaVaScRiPt:alert(2)">mixed case</a>
      <a id="newline" href="java&#x0A;script:alert(3)">newline obfuscation</a>
      <a id="entity" href="&#106;&#97;vascript:alert(6)">entity obfuscation</a>
      <a id="data" href="data:text/html,&lt;script&gt;alert(4)&lt;/script&gt;">data text</a>
      <a id="vbscript" href="vbscript:msgbox(1)">vbscript text</a>
      <a id="file" href="file:///D:/private.txt">file text</a>
      <a id="mailto" href="mailto:someone@example.test">mail text</a>
      <a id="credentials" href="https://user:secret@example.test/path">credential text</a>
      <a id="broken" href="http://[broken">malformed text</a>
      <a id="kept" href="https://example.test/public?q=1#part">kept text</a>
    """
    container, stats, _ = _rewrite(markup, mapping={BASE: CURRENT_PATH})
    anchors = _anchors(container)
    for key in ("script", "mixed", "newline", "entity", "data", "vbscript", "file", "mailto", "credentials", "broken"):
        assert anchors[key].get("href") is None
        assert anchors[key].get("rel") is None
        assert anchors[key].text
    assert anchors["script"].text == "script text"
    assert anchors["kept"].get("href") == "https://example.test/public?q=1#part"
    assert anchors["kept"].get("rel") == EXTERNAL_LINK_REL
    assert anchors["kept"].get("target") is None
    assert stats.dropped_links == 10
    assert stats.external_links == 1
    assert stats.internal_links == 0


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/pages/a.html",
        "../a.html",
        "pages/../a.html",
        "pages/./a.html",
        "pages//a.html",
        "pages/a/",
        "pages\\a.html",
        "C:/pages/a.html",
        "pages/a:b.html",
        "pages/a?.html",
        "pages/a*.html",
        "pages/\x00a.html",
        "pages/\na.html",
    ],
)
def test_invalid_archive_paths_are_rejected(path: str) -> None:
    with pytest.raises(CleaningContractError):
        validate_archive_path(path)


def test_valid_archive_paths_and_mapping_validation() -> None:
    assert validate_archive_path("pages/a b/café.html") == "pages/a b/café.html"
    assert validate_archive_path("index.html") == "index.html"
    assert normalize_archive_paths(
        {"HTTPS://EXAMPLE.TEST:443/docs/a.html#ignored": "pages/a.html"}
    ) == {"https://example.test/docs/a.html": "pages/a.html"}
    with pytest.raises(CleaningContractError):
        normalize_archive_paths({"https://example.test/a": "pages/a.html", "https://example.test/b": "../b.html"})
    with pytest.raises(CleaningContractError):
        normalize_archive_paths({"not a url": "pages/a.html"})
    with pytest.raises(CleaningContractError):
        normalize_archive_paths({"https://example.test/a": "pages/a.html", "HTTPS://EXAMPLE.TEST/a": "pages/other.html"})
    with pytest.raises(CleaningContractError):
        normalize_archive_paths([])  # type: ignore[arg-type]
