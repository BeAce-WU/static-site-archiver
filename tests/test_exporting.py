"""Tests for path planning, offline templates and atomic folder/ZIP export."""

from __future__ import annotations

import hashlib
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest
from lxml import html as lxml_html

import archiver.exporting.exporter as exporter_module
import archiver.exporting.paths as paths_module
from archiver.cleaning import CleanedPage, PageCleaner
from archiver.crawler.models import RawPage
from archiver.exporting import (
    ArchiveExporter,
    ExportContractError,
    ExportFormat,
    OutputExistsError,
    archive_path_for_url,
    build_archive_plan,
    slugify_filename_part,
)


FIXTURES = Path(__file__).parent / "fixtures" / "cleaning"
ARTICLE_URL = "https://example.test/docs/article.html"
SIBLING_URL = "https://example.test/docs/sibling.html"


def _raw(
    requested: str,
    final: str | None = None,
    *,
    body: bytes = b"<html><body><p>x</p></body></html>",
) -> RawPage:
    return RawPage(
        requested_url=requested,
        final_url=final or requested,
        depth=0,
        status_code=200,
        content_type="text/html",
        charset="utf-8",
        body=body,
    )


def _build_sample_workspace():
    article = _raw(ARTICLE_URL, body=(FIXTURES / "article_noisy.html").read_bytes())
    sibling = _raw(
        SIBLING_URL,
        body=b"<html lang='en'><head><title>Sibling page</title></head><body><article><h1>Sibling page</h1><p>Second synthetic page with a link back to <a href='article.html'>the article</a> for archive navigation.</p></article></body></html>",
    )
    raw_pages = [article, sibling]
    plan = build_archive_plan(raw_pages, start_url=ARTICLE_URL)
    cleaner = PageCleaner()
    cleaned = [
        cleaner.clean(
            raw,
            archive_path=plan.link_paths[raw.final_url],
            archive_paths=plan.link_paths,
        )
        for raw in raw_pages
    ]
    return plan, cleaned


def test_slug_filename_rules_are_ascii_bounded_and_deterministic() -> None:
    assert slugify_filename_part("Hello, World!.html") == "hello-world-html"
    assert slugify_filename_part("文档") == "page"
    assert slugify_filename_part("CON") == "page-con"
    assert len(slugify_filename_part("a" * 200)) == 48
    samples = [
        "https://example.test/",
        "https://example.test/docs/",
        "https://example.test/docs/Hello%20World.html",
        "https://example.test/docs/%E6%96%87%E6%A1%A3/",
        "https://example.test/docs/a.html?x=1",
        "https://example.test/docs/a.html?x=2",
        "https://example.test/docs/CON.html",
    ]
    paths = [archive_path_for_url(url) for url in samples]
    assert len(set(paths)) == len(paths)
    for path in paths:
        assert path.startswith("pages/") and path.endswith(".html")
        name = path[len("pages/") :]
        assert name[:-5].replace("-", "").isalnum() and name[:-5].islower()
        assert name[-17:-5].isalnum() and all(char in "0123456789abcdef" for char in name[-17:-5])
    assert archive_path_for_url(samples[0]) == paths[0]
    assert archive_path_for_url("https://example.test/docs/a.html?x=1") != archive_path_for_url(
        "https://example.test/docs/a.html?x=2"
    )
    assert "page-con-" in archive_path_for_url("https://example.test/docs/CON.html")


def test_collision_extends_only_conflicting_hash_prefixes(monkeypatch) -> None:
    def forced(url: str, *, hash_length: int = 12) -> str:
        if hash_length == 12:
            return "pages/same-aaaaaaaaaaaa.html"
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return f"pages/same-{digest[:hash_length]}.html"

    monkeypatch.setattr(paths_module, "archive_path_for_url", forced)
    plan = build_archive_plan(
        [_raw("https://example.test/a"), _raw("https://example.test/b")]
    )
    paths = [page.archive_path for page in plan.pages]
    assert len(set(path.casefold() for path in paths)) == 2
    assert all(len(path.removesuffix(".html").rsplit("-", 1)[1]) == 16 for path in paths)


def test_plan_groups_redirects_duplicates_and_prefers_final_url_aliases() -> None:
    pages = [
        _raw("https://example.test/old", "https://example.test/new?x=1"),
        _raw("https://example.test/new?x=1"),
        _raw("https://example.test/new?x=1"),
        _raw("https://example.test/cycle", "https://example.test/new?x=2"),
        _raw("https://example.test/new?x=2", "https://example.test/final"),
    ]
    plan = build_archive_plan(pages, start_url="https://example.test/old")
    by_url = {page.canonical_url: page for page in plan.pages}
    assert set(by_url) == {
        "https://example.test/new?x=1",
        "https://example.test/new?x=2",
        "https://example.test/final",
    }
    assert plan.pages[0].canonical_url == "https://example.test/new?x=1"
    assert plan.pages[0].is_start is True
    assert plan.link_paths["https://example.test/old"] == by_url["https://example.test/new?x=1"].archive_path
    # A URL that is the final URL of a page always resolves to that page.
    assert plan.link_paths["https://example.test/new?x=2"] == by_url["https://example.test/new?x=2"].archive_path
    assert plan.link_paths["https://example.test/cycle"] == by_url["https://example.test/new?x=2"].archive_path
    assert plan.link_paths["https://example.test/final"] == by_url["https://example.test/final"].archive_path
    assert len(set(plan.link_paths.values())) == len(by_url)
    with pytest.raises(ExportContractError):
        build_archive_plan([])
    with pytest.raises(ExportContractError):
        build_archive_plan([_raw("file:///D:/bad")])


def _anchor_hrefs(fragment: str) -> list[str]:
    root = lxml_html.fragment_fromstring(fragment, create_parent="div")
    return [href for element in root.iter() if element.tag == "a" for href in [element.get("href")]]


def test_folder_export_generates_complete_offline_pages_and_index(tmp_path: Path) -> None:
    plan, cleaned = _build_sample_workspace()
    exporter = ArchiveExporter(workspace_root=tmp_path)
    result = exporter.export(
        plan,
        cleaned,
        format=ExportFormat.FOLDER,
        output_name="fixture-site",
        output_subdir="archives",
    )
    assert result.page_count == 2
    assert result.archive_name == "fixture-site"
    assert result.path == tmp_path / "output" / "archives" / "fixture-site"

    index_path = result.path / "index.html"
    index_html = index_path.read_text(encoding="utf-8")
    index_root = lxml_html.document_fromstring(index_html)
    assert index_root.get("lang") == "zh-CN"
    assert "通用清洗测试文章" in index_html
    assert "归档目录" in index_html
    assert "Sibling page" in index_html
    assert index_html.count('class="source-url"') == 2
    index_links = [anchor.get("href") for anchor in index_root.xpath("//ol/li/a")]
    assert index_links == [plan.pages[0].archive_path, plan.pages[1].archive_path]
    assert all(not href.startswith(("http:", "https:", "/", "\\")) for href in index_links)
    assert "<script" not in index_html.lower()
    assert "<link" not in index_html.lower()
    assert "@import" not in index_html.lower()
    assert "url(" not in index_html.lower()
    assert "Content-Security-Policy" in index_html

    for page_index, page in enumerate(plan.pages):
        output = result.path / page.archive_path
        assert output.is_file()
        page_html = output.read_text(encoding="utf-8")
        root = lxml_html.document_fromstring(page_html)
        assert root.get("lang") == ("zh-CN" if page_index == 0 else "en")
        assert not root.xpath("//script")
        assert not root.xpath("//link | //img[not(ancestor::article)]")
        csp = root.xpath("//meta[@http-equiv='Content-Security-Policy']/@content")
        assert csp and "default-src 'none'" in csp[0] and "style-src 'unsafe-inline'" in csp[0]
        nav = root.xpath("//nav[@class='archive-nav']")[0]
        hrefs = [anchor.get("href") for anchor in nav.xpath(".//a")]
        assert "../../index.html" in hrefs or "../index.html" in hrefs
        assert all(not href.startswith(("/", "http:", "https:", "file:")) for href in hrefs)
        for href in hrefs:
            target = (output.parent / href).resolve()
            assert target.is_relative_to(result.path.resolve()) and target.is_file()
        body = page_html.split("<article>", 1)[1]
        if page_index == 0:
            assert "<h1>通用清洗测试文章</h1>" in body
            assert "相关推荐" not in body
        else:
            assert "<h1>Sibling page</h1>" in body
            assert f'href="{plan.pages[0].archive_path.rsplit("/", 1)[-1]}"' in body
    # Back/index links resolve from every page.
    for page in plan.pages:
        assert (result.path / page.archive_path).parent.joinpath("..", "index.html").resolve() == index_path.resolve()
    assert not (tmp_path / "output" / ".staging").exists()
    assert not (tmp_path / "output" / "archives" / "fixture-site.zip").exists()


def test_zip_matches_folder_contents_and_is_deterministic(tmp_path: Path) -> None:
    plan, cleaned = _build_sample_workspace()
    exporter = ArchiveExporter(workspace_root=tmp_path)
    folder = exporter.export(plan, cleaned, format=ExportFormat.FOLDER, output_name="compare-folder")
    zipped = exporter.export(plan, cleaned, format=ExportFormat.ZIP, output_name="compare-zip")
    zipped_twice = exporter.export(plan, cleaned, format=ExportFormat.ZIP, output_name="compare-zip-two")
    assert zipped.path == tmp_path / "output" / "compare-zip.zip"
    assert not (tmp_path / "output" / "compare-zip").exists()
    expected_names = ["index.html", *sorted(page.archive_path for page in plan.pages)]
    with zipfile.ZipFile(zipped.path) as archive:
        assert archive.namelist() == expected_names
        assert archive.testzip() is None
        for name in expected_names:
            assert archive.read(name) == (folder.path / name).read_bytes()
        assert all(not info.is_dir() for info in archive.infolist())
        assert all(not info.filename.startswith(("/", "\\")) and ".." not in info.filename for info in archive.infolist())
        assert all("\\" not in info.filename and ":" not in info.filename for info in archive.infolist())
        assert all(info.date_time == (2020, 1, 1, 0, 0, 0) for info in archive.infolist())
    assert zipped.path.read_bytes() == zipped_twice.path.read_bytes()
    assert not (tmp_path / "output" / ".staging").exists()
    assert [p.name for p in (tmp_path / "output").iterdir()] == sorted(
        ["compare-folder", "compare-zip-two.zip", "compare-zip.zip"]
    )


def test_existing_destination_is_never_overwritten(tmp_path: Path) -> None:
    plan, cleaned = _build_sample_workspace()
    exporter = ArchiveExporter(workspace_root=tmp_path)
    first = exporter.export(plan, cleaned, format=ExportFormat.FOLDER, output_name="existing")
    marker = first.path / "index.html"
    before = marker.read_bytes()
    with pytest.raises(OutputExistsError):
        exporter.export(plan, cleaned, format=ExportFormat.FOLDER, output_name="existing")
    assert marker.read_bytes() == before
    zipped = exporter.export(plan, cleaned, format=ExportFormat.ZIP, output_name="existing-zip")
    zip_before = zipped.path.read_bytes()
    with pytest.raises(OutputExistsError):
        exporter.export(plan, cleaned, format=ExportFormat.ZIP, output_name="existing-zip")
    assert zipped.path.read_bytes() == zip_before


@pytest.mark.parametrize("bad_name", ["../escape", "/absolute", "a/b", "a\\b", "UPPER", "con", "", "name With Space", "x" * 65, "x."])
def test_invalid_archive_names_are_rejected(tmp_path: Path, bad_name: str) -> None:
    plan, cleaned = _build_sample_workspace()
    with pytest.raises(ExportContractError):
        ArchiveExporter(workspace_root=tmp_path).export(
            plan, cleaned, format=ExportFormat.FOLDER, output_name=bad_name
        )
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize("bad_subdir", ["../escape", "/absolute", "a/../b", "a\\b", "C:/x", "a//b", "a/./b"])
def test_invalid_output_subdirectories_are_rejected(tmp_path: Path, bad_subdir: str) -> None:
    plan, cleaned = _build_sample_workspace()
    with pytest.raises(ExportContractError):
        ArchiveExporter(workspace_root=tmp_path).export(
            plan, cleaned, format=ExportFormat.FOLDER, output_subdir=bad_subdir
        )
    assert not (tmp_path / "output").exists()


def test_contract_errors_happen_before_any_output(tmp_path: Path) -> None:
    plan, cleaned = _build_sample_workspace()
    exporter = ArchiveExporter(workspace_root=tmp_path)
    with pytest.raises(ExportContractError):
        exporter.export(plan, cleaned[:-1], format=ExportFormat.FOLDER)
    bad_path = [replace(cleaned[0], archive_path="pages/other.html"), cleaned[1]]
    with pytest.raises(ExportContractError):
        exporter.export(plan, bad_path, format=ExportFormat.FOLDER)
    extra_url = replace(cleaned[1], source_url="https://example.test/extra.html")
    with pytest.raises(ExportContractError):
        exporter.export(plan, [cleaned[0], extra_url], format=ExportFormat.FOLDER)
    malicious_fragments = [
        "<script>alert(1)</script>",
        '<p onclick="steal()">unsafe event</p>',
        '<img src="https://tracker.invalid/pixel">',
        "<html><body><p>full document</p></body></html>",
        '<p><a href="https://external.test/x">missing rel</a></p>',
        '<p><a href="missing.html">missing local target</a></p>',
        '<p><a href="../outside.html">escape</a></p>',
        '<p><a href="/absolute.html">absolute</a></p>',
        '<p><a href="article.html?x=1">query local</a></p>',
    ]
    for bad_fragment in malicious_fragments:
        fake = [replace(cleaned[0], html_fragment=bad_fragment), cleaned[1]]
        with pytest.raises(ExportContractError):
            exporter.export(plan, fake, format=ExportFormat.FOLDER, output_name="never")
    # The single test case with "missing rel" is legitimately external only
    # when the fixed rel is present; duplicate cleaned pages dedupe cleanly.
    assert not (tmp_path / "output").exists()
    success = exporter.export(
        plan,
        [*cleaned, cleaned[0]],
        format=ExportFormat.FOLDER,
        output_name="deduped",
    )
    assert success.page_count == 2
    assert len(list((tmp_path / "output" / "deduped").rglob("*.html"))) == 3


def test_titles_are_escaped_and_locale_controls_navigation(tmp_path: Path) -> None:
    url = "https://example.test/docs/page.html"
    raw = _raw(url)
    plan = build_archive_plan([raw])
    first = plan.pages[0]
    original = PageCleaner().clean(
        raw,
        archive_path=first.archive_path,
        archive_paths=plan.link_paths,
    )
    evil_title = "</title><script>alert('title')</script>"
    cleaned = replace(original, title=evil_title, lang="fr")
    result = ArchiveExporter(workspace_root=tmp_path).export(
        plan,
        [cleaned],
        format=ExportFormat.FOLDER,
        output_name="escaped-en",
        locale="en-US",
    )
    page_html = (result.path / first.archive_path).read_text(encoding="utf-8")
    index_html = (result.path / "index.html").read_text(encoding="utf-8")
    assert "<script" not in page_html.lower()
    assert "<script" not in index_html.lower()
    assert "&lt;/title&gt;&lt;script&gt;" in page_html
    assert "&lt;/title&gt;&lt;script&gt;" in index_html
    assert 'lang="fr"' in page_html
    assert "Archive index" in index_html
    assert "Index" in page_html and "Next" in page_html and "上一页" not in page_html
    root = lxml_html.document_fromstring(page_html)
    assert not root.xpath("//a[@rel='prev']")
    with pytest.raises(ExportContractError):
        ArchiveExporter(workspace_root=tmp_path).export(
            plan, [cleaned], format=ExportFormat.FOLDER, locale="xx-YY"
        )


@pytest.mark.parametrize("failure_point", ["write", "zip", "rename"])
def test_failed_export_cleans_its_staging_and_leaves_no_partial_result(
    tmp_path: Path,
    monkeypatch,
    failure_point: str,
) -> None:
    plan, cleaned = _build_sample_workspace()
    exporter = ArchiveExporter(workspace_root=tmp_path)
    output_format = ExportFormat.ZIP if failure_point == "zip" else ExportFormat.FOLDER
    output_name = f"failure-{failure_point}"
    if failure_point == "write":
        original = exporter_module._fsync_write
        calls = {"count": 0}

        def flaky_write(path: Path, text: str) -> None:
            calls["count"] += 1
            if calls["count"] == 2:
                raise OSError("injected page write failure")
            original(path, text)

        monkeypatch.setattr(exporter_module, "_fsync_write", flaky_write)
    elif failure_point == "zip":
        def fail_zip(*args, **kwargs):
            raise OSError("injected ZIP failure")

        monkeypatch.setattr(exporter_module, "write_verified_zip", fail_zip)
    else:
        def fail_rename(src, dst):
            raise OSError("injected rename failure")

        monkeypatch.setattr(exporter_module.os, "rename", fail_rename)
    with pytest.raises(OSError, match="injected"):
        exporter.export(plan, cleaned, format=output_format, output_name=output_name)
    output = tmp_path / "output"
    if output.exists():
        assert not (output / output_name).exists()
        assert not (output / f"{output_name}.zip").exists()
        staging = output / ".staging"
        assert not staging.exists() or not any(staging.iterdir())


def test_default_output_root_is_project_output_without_writing() -> None:
    exporter = ArchiveExporter()
    project_root = Path(__file__).resolve().parents[1]
    assert exporter.output_root == project_root / "output"
