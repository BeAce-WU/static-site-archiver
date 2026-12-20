"""Offline, script-free HTML templates for archive pages and index.html."""

from __future__ import annotations

import html
import posixpath
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

from archiver.cleaning.models import CleanedPage

from .models import ExportContractError, PlannedPage


_LABELS = {
    "zh-CN": {
        "index_suffix": "归档目录",
        "index_heading": "归档目录",
        "index_count": "共 {count} 个页面",
        "index_note": "本页面为纯离线归档索引，所有导航链接均指向本地已保存页面。",
        "nav_aria": "归档导航",
        "index_link": "目录",
        "previous": "上一页",
        "next": "下一页",
        "untitled": "未命名页面",
        "untitled_archive": "静态网页归档",
        "source_label": "原始地址：",
    },
    "en-US": {
        "index_suffix": "Archive index",
        "index_heading": "Archive index",
        "index_count": "{count} archived pages",
        "index_note": "This is an offline archive index. Every navigation link points to a locally saved page.",
        "nav_aria": "Archive navigation",
        "index_link": "Index",
        "previous": "Previous",
        "next": "Next",
        "untitled": "Untitled page",
        "untitled_archive": "Static website archive",
        "source_label": "Source URL: ",
    },
}

_CSS = """
:root { color-scheme: light dark; --accent: #285a8f; --muted: #667085; --border: #d0d5dd; --paper: #ffffff; --ink: #1f2937; --soft: #f5f7fa; }
@media (prefers-color-scheme: dark) { :root { --accent: #8ab4f8; --muted: #a8b0bd; --border: #3d4654; --paper: #171b21; --ink: #e7eaf0; --soft: #222832; } }
* { box-sizing: border-box; }
html { background: var(--soft); }
body { width: 100%; margin: 0 auto; padding: 1.25rem; max-width: 72rem; color: var(--ink); background: var(--paper); font: 17px/1.75 system-ui, -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; }
a { color: var(--accent); text-underline-offset: .15em; }
a:hover { text-decoration-thickness: .14em; }
.archive-nav { display: flex; flex-wrap: wrap; align-items: center; gap: .55rem 1rem; margin: -.25rem 0 1.6rem; padding: .55rem .8rem; border: 1px solid var(--border); border-radius: .55rem; background: var(--soft); font-size: .92rem; }
.archive-nav .spacer { flex: 1 1 auto; }
.archive-nav .disabled { color: var(--muted); }
main { width: 100%; max-width: 72rem; margin: 0 auto; overflow-wrap: anywhere; }
.archive-content { width: 100%; max-width: 72rem; margin: 0 auto; }
h1, h2, h3, h4, h5, h6 { line-height: 1.3; margin: 1.7em 0 .6em; }
h1 { margin-top: .2em; font-size: 2rem; }
h2 { font-size: 1.45rem; }
h3 { font-size: 1.2rem; }
p { margin: .8em 0; }
a, strong, em, code { overflow-wrap: anywhere; }
blockquote { margin: 1em 0; padding: .25em 1em; border-left: .25rem solid var(--border); color: var(--muted); }
pre { padding: .9em 1em; overflow-x: auto; border: 1px solid var(--border); border-radius: .45rem; background: var(--soft); line-height: 1.55; }
code { font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace; font-size: .92em; }
pre code { font-size: .88em; }
table { width: 100%; margin: 1em 0; border-collapse: collapse; font-size: .95em; }
caption { margin-bottom: .45em; color: var(--muted); text-align: left; }
th, td { padding: .45em .6em; border: 1px solid var(--border); text-align: left; vertical-align: top; }
th { background: var(--soft); }
img { max-width: 100%; height: auto; }
figure { margin: 1em 0; }
figcaption { color: var(--muted); font-size: .9em; }
details { margin: .8em 0; }
summary { cursor: pointer; font-weight: 600; }
.index-header { margin-bottom: 1rem; padding-bottom: .4rem; border-bottom: 1px solid var(--border); }
.index-header h1 { margin-bottom: .25rem; }
.index-note, .index-count { color: var(--muted); font-size: .94rem; }
.archive-list { padding-left: 1.4rem; }
.archive-list li { margin: .7rem 0; }
.archive-list a { font-weight: 600; }
.source-url { display: block; color: var(--muted); font-size: .82rem; overflow-wrap: anywhere; }
@media (max-width: 40rem) { body { padding: .9rem; font-size: 16px; } h1 { font-size: 1.65rem; } }
""".strip()

_NORMALIZE_CSS = """
html { font-size: 100% !important; background: var(--soft) !important; }
html body {
  display: block !important; visibility: visible !important; opacity: 1 !important;
  width: 100% !important; max-width: 72rem !important; min-width: 0 !important;
  margin: 0 auto !important; padding: 1.25rem !important; height: auto !important;
  color: var(--ink) !important; background: var(--paper) !important;
  font: 17px/1.75 system-ui, -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif !important;
  float: none !important; position: relative !important; overflow: visible !important;
}
.archive-nav {
  position: relative !important; z-index: 10 !important; width: 100% !important;
  max-width: 72rem !important; margin: 0 auto 1.6rem !important;
  color: var(--ink) !important; background: var(--soft) !important;
}
.archive-content {
  display: block !important; visibility: visible !important; opacity: 1 !important;
  width: 100% !important; max-width: 72rem !important; min-width: 0 !important;
  margin: 0 auto !important; padding: 0 !important; float: none !important;
  position: static !important; overflow: visible !important; transform: none !important;
}
.archive-content > * {
  display: block !important; visibility: visible !important; opacity: 1 !important;
  width: 100% !important; max-width: 100% !important; min-width: 0 !important;
  margin-left: 0 !important; margin-right: 0 !important; float: none !important;
  position: static !important; height: auto !important; max-height: none !important;
  overflow: visible !important; transform: none !important;
}
/* The site sidebar is removed above; neutralise the layout rules that expected it. */
.archive-content div, .archive-content section, .archive-content article,
.archive-content main, .archive-content header, .archive-content hgroup {
  display: block !important; visibility: visible !important; opacity: 1 !important;
  width: auto !important; max-width: 100% !important; min-width: 0 !important;
  height: auto !important; max-height: none !important; float: none !important;
  clear: both !important; position: static !important; top: auto !important;
  right: auto !important; bottom: auto !important; left: auto !important;
  margin-left: 0 !important; margin-right: 0 !important; overflow: visible !important;
  transform: none !important; grid-template-columns: none !important; column-count: auto !important;
}
.archive-content * { max-width: 100%; }
.archive-content *::before, .archive-content *::after { content: none !important; display: none !important; }
.archive-content img { max-width: 100% !important; height: auto !important; float: none !important; display: inline-block !important; position: static !important; }
.archive-content figure { max-width: 100% !important; margin-left: auto !important; margin-right: auto !important; }
.archive-content pre { display: block !important; max-width: 100% !important; overflow-x: auto !important; white-space: pre !important; word-break: normal !important; }
.archive-content pre code { white-space: pre !important; word-break: normal !important; }
.archive-content table { display: block !important; width: 100% !important; max-width: 100% !important; overflow-x: auto !important; table-layout: auto !important; }
.archive-content th, .archive-content td { white-space: normal !important; }
.archive-content ul, .archive-content ol { padding-left: 1.6em !important; }
.archive-content blockquote { margin-left: 0 !important; margin-right: 0 !important; }
@media (max-width: 40rem) { html body { padding: .9rem !important; } }
""".strip()


@dataclass(frozen=True, slots=True)
class RenderEntry:
    planned: PlannedPage
    cleaned: CleanedPage
    title: str


def labels_for(locale: str) -> dict[str, str]:
    if locale not in _LABELS:
        raise ExportContractError(f"unsupported export locale: {locale!r}")
    return _LABELS[locale]


def _escaped(value: str) -> str:
    return html.escape(value, quote=True)


def _relative_url(from_path: str, to_path: str) -> str:
    from_dir = posixpath.dirname(from_path) or "."
    relative = posixpath.relpath(to_path, start=from_dir)
    return quote(relative, safe="/-._~")


def display_title(cleaned: CleanedPage, locale: str) -> str:
    labels = labels_for(locale)
    title = " ".join(cleaned.title.split())
    if title:
        return title
    parsed = urlsplit(cleaned.source_url)
    fallback = (parsed.netloc + parsed.path).strip("/") or labels["untitled"]
    return fallback


def archive_title(entries: list[RenderEntry], locale: str) -> str:
    labels = labels_for(locale)
    start = next((entry.title for entry in entries if entry.planned.is_start), "")
    if start:
        return start
    if entries:
        return urlsplit(entries[0].planned.canonical_url).hostname or labels["untitled_archive"]
    return labels["untitled_archive"]


def _html_head(*, lang: str, title: str, description: str = "", extra_links: str = "", local_assets: bool = False) -> str:
    if local_assets:
        csp = (
            "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; "
            "media-src 'none'; object-src 'none'; frame-src 'none'; script-src 'none'; "
            "form-action 'none'; base-uri 'none'"
        )
    else:
        csp = (
            "default-src 'none'; style-src 'unsafe-inline'; img-src 'none'; "
            "media-src 'none'; object-src 'none'; frame-src 'none'; "
            "form-action 'none'; base-uri 'none'"
        )
    return (
        "<!doctype html>\n"
        f'<html lang="{_escaped(lang)}">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'  <meta http-equiv="Content-Security-Policy" content="{csp}">\n'
        '  <meta name="referrer" content="no-referrer">\n'
        f"  <title>{_escaped(title)}</title>\n"
        f"  <style>\n{_CSS}\n  </style>\n"
        f"{extra_links}"
        + (f'  <style id="archive-normalize">\n{_NORMALIZE_CSS}\n  </style>\n' if local_assets else "")
        + "</head>\n"
    )


def render_index(
    entries: list[RenderEntry],
    *,
    locale: str,
    resolved_archive_title: str,
) -> str:
    labels = labels_for(locale)
    document_title = f"{resolved_archive_title} · {labels['index_suffix']}"
    rows: list[str] = []
    for entry in entries:
        href = _relative_url("index.html", entry.planned.archive_path)
        rows.append(
            '      <li>'
            f'<a href="{_escaped(href)}">{_escaped(entry.title)}</a>'
            f'<span class="source-url">{_escaped(labels["source_label"])}'
            f'{_escaped(entry.planned.canonical_url)}</span>'
            "</li>"
        )
    body = (
        '<div class="index-header">\n'
        f"  <h1>{_escaped(labels['index_heading'])}</h1>\n"
        f'  <p class="index-note">{_escaped(labels["index_note"])}</p>\n'
        f'  <p class="index-count">{_escaped(labels["index_count"].format(count=len(entries)))}</p>\n'
        "</div>\n"
        '<main class="archive-index">\n'
        f'  <ol class="archive-list">\n' + "\n".join(rows) + "\n  </ol>\n"
        "</main>\n"
    )
    return _html_head(lang=locale, title=document_title) + "<body>\n" + body + "</body>\n</html>\n"


def render_page(
    entry: RenderEntry,
    *,
    previous: RenderEntry | None,
    following: RenderEntry | None,
    locale: str,
    resolved_archive_title: str,
) -> str:
    labels = labels_for(locale)
    page_lang = entry.cleaned.lang or locale
    document_title = entry.title
    if resolved_archive_title and entry.title != resolved_archive_title:
        document_title = f"{entry.title} · {resolved_archive_title}"

    nav_parts = [
        f'<a href="{_escaped(_relative_url(entry.planned.archive_path, "index.html"))}">← {_escaped(labels["index_link"])}</a>',
        '<span class="spacer"></span>',
    ]
    if previous is not None:
        nav_parts.append(
            f'<a rel="prev" href="{_escaped(_relative_url(entry.planned.archive_path, previous.planned.archive_path))}">← {_escaped(labels["previous"])}</a>'
        )
    else:
        nav_parts.append(f'<span class="disabled">← {_escaped(labels["previous"])}</span>')
    if following is not None:
        nav_parts.append(
            f'<a rel="next" href="{_escaped(_relative_url(entry.planned.archive_path, following.planned.archive_path))}">{_escaped(labels["next"])} →</a>'
        )
    else:
        nav_parts.append(f'<span class="disabled">{_escaped(labels["next"])} →</span>')
    nav_html = " ".join(nav_parts)

    stylesheet_links = "".join(
        f'  <link rel="stylesheet" href="{_escaped(_relative_url(entry.planned.archive_path, stylesheet))}">\n'
        for stylesheet in entry.cleaned.stylesheets
    )
    if entry.cleaned.styled:
        content = (
            '<main>\n<div class="archive-content">\n'
            f"{entry.cleaned.html_fragment}\n"
            "</div>\n</main>\n"
        )
    else:
        content = (
            "<main>\n"
            "<article>\n"
            f"{entry.cleaned.html_fragment}\n"
            "</article>\n"
            "</main>\n"
        )
    body = (
        f'<nav class="archive-nav" aria-label="{_escaped(labels["nav_aria"])}">{nav_html}</nav>\n'
        f"{content}"
    )
    has_local_assets = entry.cleaned.styled or entry.cleaned.local_assets
    return _html_head(
        lang=page_lang,
        title=document_title,
        extra_links=stylesheet_links,
        local_assets=has_local_assets,
    ) + "<body>\n" + body + "</body>\n</html>\n"
