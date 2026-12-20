"""Allowlist sanitizer tests using authored markup fixtures."""

from __future__ import annotations

from pathlib import Path

from lxml import html

from archiver.cleaning.extractor import parse_document
from archiver.cleaning.sanitizer import (
    AllowedHtmlSanitizer,
    restore_anchor_ids,
    serialize_fragment,
)


FIXTURES = Path(__file__).parent / "fixtures" / "cleaning"
ALLOWED_TAGS = {
    "a", "abbr", "acronym", "b", "bdi", "bdo", "blockquote", "br", "caption",
    "cite", "code", "dd", "del", "details", "dfn", "dl", "dt", "em", "figcaption",
    "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "ins", "kbd", "li",
    "mark", "ol", "p", "pre", "q", "s", "samp", "small", "strong", "sub",
    "summary", "sup", "table", "tbody", "td", "tfoot", "th", "thead", "time",
    "tr", "u", "ul", "var", "wbr",
}


def _sanitize_document(markup: str):
    document = parse_document(markup)
    assert document is not None
    sanitized = AllowedHtmlSanitizer().sanitize(document)
    return document, sanitized, serialize_fragment(sanitized.container)


def _output_children(fragment: str):
    root = html.fragment_fromstring(fragment, create_parent="div")
    return root


def test_malicious_fixture_is_rebuilt_from_the_allowlist_only() -> None:
    original = (FIXTURES / "malicious_markup.html").read_text(encoding="utf-8")
    _, sanitized, fragment = _sanitize_document(original)
    root = _output_children(fragment)

    produced_tags = {element.tag for element in root.iterdescendants()}
    assert produced_tags <= ALLOWED_TAGS
    assert "<html" not in fragment.lower()
    assert "<body" not in fragment.lower()
    assert sanitized.removed_elements >= 6
    assert sanitized.removed_attributes >= 8

    lower = fragment.lower()
    for raw_start in (
        "<script", "<style", "<iframe", "<svg", "<math", "<embed", "<object",
        "<form", "<input", "<video", "<noscript", "<template", "<img", "<button",
        "<label", "<source",
    ):
        assert raw_start not in lower
    for token in (
        "onclick=", "onmouseover=", "onfocus=", "style=", "srcset=",
        "pixel.png", "tracker.invalid", "<script>alert",
    ):
        assert token not in lower

    visible = " ".join("".join(root.itertext()).split())
    assert "Safety test heading" in visible
    assert "Descriptive alt text" in visible
    assert "Visible text after the image must not be lost." in visible
    assert "Text inside an unknown wrapper stays visible." in visible
    assert '<script>alert("literal")</script> is escaped text, not markup.' in visible
    assert "Heading inside a neutral div" in visible
    assert "Closing paragraph with enough synthetic content" in visible
    for removed_text in (
        "hidden comment",
        "alert(\"svg\")",
        "Noscript fallback tracking text",
        "Template inert text",
        "Hidden form label",
        "p::after",
        "var injected",
        "alert(\"math\")",
        "Frame fallback text",
        "SVG decoy",
    ):
        assert removed_text not in visible


def test_safe_attributes_survive_and_dangerous_attributes_are_removed() -> None:
    original = (FIXTURES / "malicious_markup.html").read_text(encoding="utf-8")
    _, _, fragment = _sanitize_document(original)
    root = _output_children(fragment)

    by_id = {element.get("id"): element for element in root.iterdescendants() if element.get("id")}
    assert set(by_id) == {"safe-id", "keep-anchor", "safe-heading"}
    safe_paragraph = by_id["safe-id"]
    assert safe_paragraph.attrib == {"id": "safe-id"}
    assert safe_paragraph.text is not None and "This paragraph carries attributes" in safe_paragraph.text
    assert [child.tag for child in safe_paragraph] == ["strong", "a", "a"]
    assert dict(safe_paragraph[0].attrib) == {}
    # The sanitizer keeps raw href for the mapping rewriter to classify; the
    # PageCleaner pipeline test verifies dangerous schemes are removed there.
    assert dict(safe_paragraph[1].attrib) == {"href": "javascript:alert('x')"}
    assert dict(safe_paragraph[2].attrib) == {"href": "java%0Ascript:alert(3)"}

    paragraph = root.xpath(".//p[@title='kept tooltip']")[0]
    assert dict(paragraph.attrib) == {"title": "kept tooltip", "lang": "en", "dir": "ltr"}
    anchor = by_id["keep-anchor"]
    assert anchor.tag == "a"
    assert dict(anchor.attrib) == {"id": "keep-anchor", "href": "#safe-heading"}
    heading = by_id["safe-heading"]
    assert heading.tag == "h2"
    assert dict(heading.attrib) == {"id": "safe-heading"}
    assert heading.getparent().tag == "div" or heading.getparent() is root
    assert any(element.get("id") == "bad id" for element in root.iter()) is False


def test_table_lists_details_time_and_boolean_attributes_are_bounded() -> None:
    markup = """
    <html><body><div>
      <table>
        <tr>
          <td colspan="2" rowspan="3" scope="col" onclick="x" style="color:red">A</td>
          <td colspan="0" rowspan="lots" scope="bogus" headers="h1 bad@id">B</td>
          <th headers="h1 h2" scope="ROW">C</th>
        </tr>
      </table>
      <ol start="3" reversed="reversed" type="A"><li value="5" onclick="x">item</li></ol>
      <details open="open"><summary>More</summary><p>Body</p></details>
      <time datetime="2026-12-20">Fixture date</time>
      <p id="a"><a id="b" href="/raw" rel="opener" target="_blank">Raw link</a></p>
      <p id="empty-but-kept"></p>
      <p><span></span><em></em></p>
      <p>Tail<span>   </span>text</p>
    </div></body></html>
    """
    _, _, fragment = _sanitize_document(markup)
    root = _output_children(fragment)

    first_td = root.xpath(".//td")[0]
    assert dict(first_td.attrib) == {"colspan": "2", "rowspan": "3", "scope": "col"}
    second_td = root.xpath(".//td")[1]
    assert dict(second_td.attrib) == {}
    th = root.xpath(".//th")[0]
    assert dict(th.attrib) == {"headers": "h1 h2", "scope": "row"}
    ordered_list = root.xpath(".//ol")[0]
    assert ordered_list.get("start") == "3"
    assert "reversed" in ordered_list.attrib
    assert ordered_list.get("type") is None
    assert root.xpath(".//li")[0].get("value") == "5"
    details = root.xpath(".//details")[0]
    assert "open" in details.attrib
    assert root.xpath(".//time")[0].get("datetime") == "2026-12-20"
    raw_link = root.xpath(".//a[@id='b']")[0]
    assert dict(raw_link.attrib) == {"id": "b", "href": "/raw"}
    assert raw_link.get("target") is None and raw_link.get("rel") is None

    assert root.xpath(".//p[@id='empty-but-kept']")
    # Empty synthetic span/em nodes are pruned while surrounding text remains.
    assert not root.xpath(".//span")
    assert not root.xpath(".//em")
    assert "Tail" in "".join(root.itertext()) and "text" in "".join(root.itertext())


def test_fragment_serialization_escapes_top_level_text_and_alt_text() -> None:
    markup = (
        "<html><body>Bare &lt;script&gt; text &amp; symbols"
        "<img alt=\"Picture &lt;placeholder&gt;\" src=\"x.png\">"
        "</body></html>"
    )
    _, sanitized, fragment = _sanitize_document(markup)
    assert sanitized.text_chars > 0
    assert "&lt;script&gt;" in fragment
    assert "Picture &lt;placeholder&gt;" in fragment
    root = _output_children(fragment)
    visible = "".join(root.itertext())
    assert "<script>" in visible
    assert "Picture <placeholder>" in visible
    assert "src=" not in fragment


def test_restore_anchor_ids_matches_tag_and_text_without_duplicating() -> None:
    original = parse_document(
        '<html><body><article><h2 id="first">Heading</h2><h2 id="dup">Heading</h2>'
        '<p id="para">Paragraph text</p><h2 id="bad id">Heading</h2></article></body></html>'
    )
    assert original is not None
    container = html.fragment_fromstring(
        '<div><h2>Heading</h2><h2>Heading</h2><p>Paragraph text</p>'
        '<h2 id="first">Already used</h2></div>',
        create_parent="div",
    )
    restored = restore_anchor_ids(container, original)
    ids = [element.get("id") for element in container.iterdescendants() if element.get("id")]
    assert restored >= 1
    assert ids.count("first") == 1
    assert IDs_are_unique(ids)


def IDs_are_unique(values: list[str | None]) -> bool:
    present = [value for value in values if value]
    return len(present) == len(set(present))


def test_tag_and_attribute_names_are_handled_case_insensitively() -> None:
    markup = (
        "<HTML><BODY><P OnClick='x' STYLE='color:red'>Safe "
        "<STRONG OnMouseOver='x'>bold</STRONG></P>"
        "<ScRiPt>alert(1)</ScRiPt>"
        "<IfRaMe SrCdOc='x'>frame fallback</IfRaMe>"
        "<SvG OnLoAd='x'><script>bad()</script></SvG>"
        "</BODY></HTML>"
    )
    _, _, fragment = _sanitize_document(markup)
    root = _output_children(fragment)
    assert {element.tag for element in root.iterdescendants()} == {"p", "strong"}
    assert "".join(root.itertext()).strip() == "Safe bold"
    for lowered in ("<script", "<iframe", "<svg", "onclick=", "onmouseover=", "style=", "srcdoc=", "onload="):
        assert lowered not in fragment.lower()
