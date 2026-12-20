"""End-to-end tests for PageCleaner on authored, offline fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import html

from archiver.cleaning import (
    CleanedPage,
    CleaningContractError,
    ExtractionMode,
    PageCleaner,
)
from archiver.crawler.models import RawPage


FIXTURES = Path(__file__).parent / "fixtures" / "cleaning"
ALLOWED_OUTPUT_TAGS = {
    "a", "abbr", "acronym", "b", "bdi", "bdo", "blockquote", "br", "caption",
    "cite", "code", "dd", "del", "details", "dfn", "dl", "dt", "em", "figcaption",
    "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "ins", "kbd", "li",
    "mark", "ol", "p", "pre", "q", "s", "samp", "small", "strong", "sub",
    "summary", "sup", "table", "tbody", "td", "tfoot", "th", "thead", "time",
    "tr", "u", "ul", "var", "wbr",
}


def _page(name: str, url: str, *, charset: str = "utf-8", body: bytes | None = None) -> RawPage:
    data = body if body is not None else (FIXTURES / name).read_bytes()
    return RawPage(
        requested_url=url,
        final_url=url,
        depth=0,
        status_code=200,
        content_type="text/html",
        charset=charset,
        body=data,
    )


def _fragment_root(fragment: str):
    return html.fragment_fromstring(fragment, create_parent="div")


def test_noisy_article_is_cleaned_while_links_ids_tables_and_unicode_survive() -> None:
    url = "https://example.test/docs/article.html"
    page = _page("article_noisy.html", url)
    archive_path = "pages/docs/article.html"
    mapping = {
        url: archive_path,
        "https://example.test/docs/sibling.html": "pages/docs/sibling.html",
    }
    cleaned = PageCleaner().clean(page, archive_path=archive_path, archive_paths=mapping)
    assert isinstance(cleaned, CleanedPage)
    assert cleaned.source_url == url
    assert cleaned.archive_path == archive_path
    assert cleaned.title == "通用清洗测试文章 · 本地夹具"
    assert cleaned.lang == "zh-CN"
    assert cleaned.stats.extraction_mode == ExtractionMode.TRAFILATURA
    assert cleaned.warnings == ()
    assert cleaned.stats.internal_links == 2
    assert cleaned.stats.external_links == 1
    assert cleaned.stats.dropped_links == 0
    assert cleaned.stats.text_chars > 400

    fragment = cleaned.html_fragment
    root = _fragment_root(fragment)
    actual_tags = {element.tag for element in root.iterdescendants()}
    assert actual_tags <= ALLOWED_OUTPUT_TAGS
    assert "div" not in actual_tags
    assert root.xpath(".//h1")[0].text == "通用清洗测试文章"
    assert root.xpath(".//h2[@id='section-one']")
    assert root.xpath(".//h2[@id='section-two']")
    assert root.xpath(".//ul/li")
    assert root.xpath(".//blockquote/p")
    assert root.xpath(".//table//th")
    assert root.xpath(".//table//td")
    assert root.xpath(".//pre")
    assert "inline_code()" in "".join(root.xpath(".//pre")[0].itertext())

    anchors = {("".join(a.itertext())): a for a in root.iter("a")}
    assert anchors["同目录的归档页面"].get("href") == "sibling.html"
    assert anchors["同目录的归档页面"].get("rel") is None
    assert anchors["外部参考资料"].get("href") == "https://external.test/reference?q=1#part"
    assert anchors["外部参考资料"].get("rel") == "nofollow noopener noreferrer"
    assert anchors["回到第一节"].get("href") == "#section-one"

    visible = " ".join("".join(root.itertext()).split())
    for expected in (
        "通用清洗测试文章",
        "第一节：正文结构",
        "第二节：表格与代码",
        "清洗规则示例表",
        "def archive_page(source):",
        "中文、café、naïve 与 emoji 😀",
    ):
        assert expected in visible
    for forbidden_text in (
        "示例站页眉",
        "本站使用 Cookie 提示横幅",
        "评论区占位",
        "侧栏广告占位",
        "示例站页脚占位",
        "表单占位文本",
        "动态脚本占位",
        "must-not-survive",
        "跳到正文",
    ):
        assert forbidden_text not in fragment
    for forbidden_tag in ("script", "style", "form", "iframe", "nav", "aside", "footer", "button", "input", "textarea"):
        assert not root.xpath(f".//{forbidden_tag}")
    assert "onclick=" not in fragment.lower()
    assert "class=" not in fragment.lower()


def test_fallback_extracts_main_column_and_ignores_noise_and_hidden_text(monkeypatch) -> None:
    import archiver.cleaning.extractor as extractor_module

    monkeypatch.setattr(extractor_module, "_trafilatura_extract", lambda text: None)
    url = "https://example.test/docs/fallback.html"
    archive_path = "pages/docs/fallback.html"
    mapping = {
        url: archive_path,
        "https://example.test/docs/next.html": "pages/docs/next.html",
    }
    cleaned = PageCleaner().clean(
        _page("fallback_noisy.html", url),
        archive_path=archive_path,
        archive_paths=mapping,
    )
    assert cleaned.title == "Fallback layout fixture"
    assert cleaned.lang == "en"
    assert cleaned.stats.extraction_mode == ExtractionMode.FALLBACK
    assert "extraction_fallback_empty" in cleaned.warnings
    assert cleaned.stats.internal_links == 1
    assert cleaned.stats.external_links == 1
    root = _fragment_root(cleaned.html_fragment)
    visible = " ".join("".join(root.itertext()).split())
    assert "Fallback extraction heading" in visible
    assert "A subsection worth preserving" in visible
    assert "A commentary-style paragraph is legitimate article content" in visible
    assert "First meaningful item" in visible
    for noise in (
        "Fixture Portal",
        "Cookies are used",
        "Popular links",
        "Sidebar advertising text",
        "Footer boilerplate",
        "Hidden style text",
        "Aria-hidden boilerplate",
        "Hidden attribute text",
    ):
        assert noise not in cleaned.html_fragment
    anchors = {("".join(a.itertext())): a for a in root.iter("a")}
    assert anchors["One useful next-page link"].get("href") == "next.html"
    assert anchors["reference outside the archive"].get("href") == "https://external.test/reference"
    assert anchors["reference outside the archive"].get("rel") == "nofollow noopener noreferrer"


def test_malicious_fixture_fallback_is_fully_sanitised(monkeypatch) -> None:
    import archiver.cleaning.extractor as extractor_module

    monkeypatch.setattr(extractor_module, "_trafilatura_extract", lambda text: None)
    url = "https://example.test/docs/malicious.html"
    archive_path = "pages/docs/malicious.html"
    cleaned = PageCleaner().clean(
        _page("malicious_markup.html", url),
        archive_path=archive_path,
        archive_paths={url: archive_path},
    )
    assert cleaned.title == "Malicious markup fixture"
    assert cleaned.lang == "en"
    assert cleaned.stats.extraction_mode == ExtractionMode.FALLBACK
    assert cleaned.stats.removed_attributes >= 8
    fragment = cleaned.html_fragment
    lower = fragment.lower()
    root = _fragment_root(fragment)
    actual_tags = {element.tag for element in root.iterdescendants()}
    assert actual_tags <= ALLOWED_OUTPUT_TAGS
    for raw_start in (
        "<script", "<style", "<iframe", "<svg", "<math", "<embed", "<object",
        "<form", "<input", "<video", "<noscript", "<template", "<img", "<button",
        "<label", "<source",
    ):
        assert raw_start not in lower
    for token in (
        "onclick=", "onmouseover=", "onfocus=", "style=", "javascript:",
        "data:text/html", "vbscript:", "file:///", "mailto:", "srcset=",
        "pixel.png", "tracker.invalid", "http://[broken", "bad id",
    ):
        assert token not in lower

    ids = {element.get("id"): element for element in root.iterdescendants() if element.get("id")}
    assert set(ids) == {"safe-id", "keep-anchor", "safe-heading"}
    assert dict(ids["safe-id"].attrib) == {"id": "safe-id"}
    assert ids["safe-heading"].tag == "h2"
    assert dict(ids["keep-anchor"].attrib) == {"id": "keep-anchor", "href": "#safe-heading"}
    assert cleaned.stats.internal_links == 1
    assert cleaned.stats.external_links == 1
    assert cleaned.stats.dropped_links == 8
    anchors = {("".join(a.itertext())): a for a in root.iter("a")}
    assert anchors["public external link"].get("href") == "https://example.test/public?q=1#part"
    assert anchors["public external link"].get("rel") == "nofollow noopener noreferrer"
    assert anchors["public external link"].get("target") is None
    for label in (
        "unsafe script link",
        "newline-obfuscated link",
        "data URL link",
        "vbscript link",
        "file link",
        "mail link",
        "credential URL",
        "malformed URL",
    ):
        assert anchors[label].get("href") is None

    visible = " ".join("".join(root.itertext()).split())
    assert "Safety test heading" in visible
    assert "Descriptive alt text" in visible
    assert "Visible text after the image must not be lost." in visible
    assert "Text inside an unknown wrapper stays visible." in visible
    assert '<script>alert("literal")</script> is escaped text, not markup.' in visible
    assert "Closing paragraph with enough synthetic content" in visible
    for removed_text in (
        "hidden comment",
        "Noscript fallback tracking text",
        "Template inert text",
        "Hidden form label",
        "SVG decoy",
        "Frame fallback text",
        "alert(\"svg\")",
        "p::after",
        "var injected",
    ):
        assert removed_text not in visible
    assert "&lt;script&gt;alert" in fragment


def test_gb18030_page_is_decoded_before_generic_extraction() -> None:
    title = "中文编码清洗测试"
    paragraphs = (
        "这是为本地测试自行编写的中文段落，用于确认声明为 GB18030 的页面能够先被正确解码，"
        "然后再进行通用正文提取与白名单净化，不会出现乱码或内容丢失。"
    )
    source = (
        f'<!doctype html><html lang="zh-CN"><head><meta charset="gb18030"><title>{title}</title></head>'
        f"<body><article><h1>{title}</h1><p>{paragraphs}</p>"
        f"<p>{paragraphs}</p></article></body></html>"
    )
    url = "https://example.test/docs/legacy.html"
    cleaned = PageCleaner().clean(
        _page("unused.html", url, charset="gb18030", body=source.encode("gb18030")),
        archive_path="pages/legacy.html",
        archive_paths={},
    )
    assert cleaned.title == title
    assert title in cleaned.html_fragment
    assert paragraphs in cleaned.html_fragment
    assert "\ufffd" not in cleaned.html_fragment
    assert cleaned.stats.extraction_mode in {ExtractionMode.TRAFILATURA, ExtractionMode.FALLBACK}


def test_plain_text_root_is_escaped_on_serialization(monkeypatch) -> None:
    import archiver.cleaning.extractor as extractor_module

    monkeypatch.setattr(extractor_module, "_trafilatura_extract", lambda text: None)
    source = (
        "<html><head><title>Plain</title></head>"
        "<body>Plain &amp; simple text with &lt;literal&gt; symbols.</body></html>"
    )
    url = "https://example.test/docs/plain.html"
    cleaned = PageCleaner().clean(
        _page("unused.html", url, body=source.encode("utf-8")),
        archive_path="pages/plain.html",
        archive_paths={},
    )
    assert cleaned.stats.extraction_mode == ExtractionMode.FALLBACK
    assert cleaned.html_fragment == "Plain &amp; simple text with &lt;literal&gt; symbols."
    assert "<literal>" not in cleaned.html_fragment


def test_empty_script_only_and_unparseable_pages_return_empty_results() -> None:
    url = "https://example.test/docs/empty.html"
    for source, expected_warning in (
        ("<html><body><script>only()</script></body></html>", "no_main_content"),
        ("", "html_parse_empty"),
    ):
        cleaned = PageCleaner().clean(
            _page("unused.html", url, body=source.encode("utf-8")),
            archive_path="pages/empty.html",
            archive_paths={},
        )
        assert cleaned.html_fragment == ""
        assert cleaned.stats.extraction_mode == ExtractionMode.EMPTY
        assert cleaned.stats.text_chars == 0
        assert expected_warning in cleaned.warnings


def test_cleaner_is_deterministic() -> None:
    url = "https://example.test/docs/article.html"
    path = "pages/docs/article.html"
    page = _page("article_noisy.html", url)
    cleaner = PageCleaner()
    first = cleaner.clean(page, archive_path=path, archive_paths={url: path})
    second = cleaner.clean(page, archive_path=path, archive_paths={url: path})
    assert first == second


def test_contract_errors_for_bad_inputs() -> None:
    url = "https://example.test/docs/a.html"
    cleaner = PageCleaner()
    good = _page("article_noisy.html", url)
    with pytest.raises(CleaningContractError):
        cleaner.clean("not a page", archive_path="pages/a.html", archive_paths={})  # type: ignore[arg-type]
    with pytest.raises(CleaningContractError):
        cleaner.clean(
            RawPage(url, url, 0, 200, "application/pdf", "utf-8", b"%PDF"),
            archive_path="pages/a.html",
            archive_paths={},
        )
    with pytest.raises(CleaningContractError):
        cleaner.clean(good, archive_path="../escape.html", archive_paths={})
    with pytest.raises(CleaningContractError):
        cleaner.clean(good, archive_path="pages/a.html", archive_paths={"https://example.test/x": "/abs"})
    bad_final = RawPage(url, "file:///D:/private.html", 0, 200, "text/html", "utf-8", b"<p>x</p>")
    with pytest.raises(CleaningContractError):
        cleaner.clean(bad_final, archive_path="pages/a.html", archive_paths={})
