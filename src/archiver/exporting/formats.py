"""General-purpose TXT / Markdown / JSON renderers for cleaned HTML pages."""

from __future__ import annotations

import json
import posixpath
import re
from html import escape
from urllib.parse import urlsplit

from lxml import etree, html

from .models import ExportContractError


_BLOCK = {"p", "div", "section", "article", "main", "blockquote", "pre", "ul", "ol", "li", "table", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd", "figure", "figcaption", "header"}


def _parser() -> html.HTMLParser:
    return html.HTMLParser(recover=True, no_network=True, remove_comments=True, remove_pis=True)


def _root(fragment: str) -> etree._Element:
    try:
        return html.fragment_fromstring((fragment or "<p></p>").encode("utf-8"), parser=_parser(), create_parent="div")
    except (etree.ParserError, ValueError):
        return etree.Element("div")


def _norm(text: str | None) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", text or "").strip()


def plain_text(root: etree._Element) -> str:
    parts: list[str] = []

    def walk(node: etree._Element) -> None:
        tag = node.tag.rsplit("}", 1)[-1].lower() if isinstance(node.tag, str) else ""
        if tag in {"script", "style", "noscript", "template"}:
            return
        if tag == "br":
            parts.append("\n")
        if tag in _BLOCK:
            parts.append("\n")
        if node.text:
            parts.append(node.text)
        for child in node:
            walk(child)
            if child.tail:
                parts.append(child.tail)
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "blockquote", "pre", "li", "tr", "table", "ul", "ol"}:
            parts.append("\n")
        if tag == "td":
            parts.append("\t")

    walk(root)
    text = "".join(parts)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _inline(node: etree._Element) -> str:
    tag = node.tag.rsplit("}", 1)[-1].lower() if isinstance(node.tag, str) else ""
    text = _norm(node.text)
    chunks: list[str] = []
    if text:
        chunks.append(text)
    for child in node:
        ct = child.tag.rsplit("}", 1)[-1].lower() if isinstance(child.tag, str) else ""
        inner = _inline(child)
        if ct == "a" and inner:
            href = child.get("href") or ""
            chunk = f"[{inner}]({href})" if href else inner
        elif ct in {"strong", "b"} and inner:
            chunk = f"**{inner}**"
        elif ct in {"em", "i"} and inner:
            chunk = f"*{inner}*"
        elif ct == "code" and inner:
            chunk = f"`{inner}`"
        elif ct == "br":
            chunk = "  \n"
        else:
            chunk = inner
        if chunk:
            chunks.append(chunk)
        tail = _norm(child.tail)
        if tail:
            chunks.append(tail)
    return " ".join(part for part in chunks if part)


def markdown_text(root: etree._Element) -> str:
    parts: list[str] = []

    def walk(node: etree._Element, depth: int = 0) -> None:
        tag = node.tag.rsplit("}", 1)[-1].lower() if isinstance(node.tag, str) else ""
        if tag in {"script", "style", "noscript", "template"}:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            parts.append("#" * int(tag[1]) + " " + _inline(node) + "\n\n")
            return
        if tag == "p":
            parts.append(_inline(node) + "\n\n")
            return
        if tag == "pre":
            parts.append("```\n" + plain_text(node) + "\n```\n\n")
            return
        if tag == "blockquote":
            text = "\n".join("> " + line for line in plain_text(node).splitlines())
            parts.append(text + "\n\n")
            return
        if tag in {"ul", "ol"}:
            for index, item in enumerate(node, start=1):
                prefix = f"{index}. " if tag == "ol" else "- "
                parts.append(prefix + _inline(item) + "\n")
            parts.append("\n")
            return
        if tag == "table":
            for row in node.iter("tr"):
                cells = [_inline(cell) for cell in row if cell.tag.rsplit("}", 1)[-1].lower() in {"th", "td"}]
                if cells:
                    parts.append("| " + " | ".join(cells) + " |\n")
            parts.append("\n")
            return
        if tag == "hr":
            parts.append("---\n\n")
            return
        if tag == "img":
            alt = _norm(node.get("alt"))
            src = node.get("src") or ""
            if alt or src:
                parts.append(f"![{alt}]({src})\n\n")
            return
        if node.text and _norm(node.text):
            parts.append(_norm(node.text) + "\n\n")
        for child in node:
            walk(child, depth + 1)
            if child.tail and _norm(child.tail):
                parts.append(_norm(child.tail) + "\n\n")

    walk(root)
    result = "".join(parts)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip() + "\n"


def _target_path(html_path: str, suffix: str) -> str:
    base = posixpath.splitext(html_path)[0]
    return base + suffix


def render_alternative_archive(entries, content_format: str, locale: str) -> dict[str, str]:
    if content_format not in {"txt", "markdown", "json"}:
        raise ExportContractError("unsupported content format")
    suffix = {"txt": ".txt", "markdown": ".md", "json": ".json"}[content_format]
    index_name = "index" + suffix
    rendered: dict[str, str] = {}
    index_rows: list[tuple[str, str, str]] = []
    for entry in entries:
        path = _target_path(entry.planned.archive_path, suffix)
        relative = posixpath.relpath(path, start=posixpath.dirname(index_name) or ".")
        root = _root(entry.cleaned.html_fragment)
        if content_format == "txt":
            body = f"{entry.title}\n{'=' * max(3, len(entry.title))}\n\n{plain_text(root)}\n\nSource: {entry.planned.canonical_url}\n"
        elif content_format == "markdown":
            body = f"# {entry.title}\n\n> Source: {entry.planned.canonical_url}\n\n{markdown_text(root)}"
        else:
            payload = {
                "title": entry.title,
                "source_url": entry.planned.canonical_url,
                "language": entry.cleaned.lang,
                "text": plain_text(root),
                "headings": [
                    {"level": int(tag[1]), "text": _norm("".join(el.itertext()))}
                    for tag in ("h1", "h2", "h3", "h4", "h5", "h6")
                    for el in root.iter(tag)
                    if _norm("".join(el.itertext()))
                ],
                "links": [{"href": a.get("href"), "text": _norm("".join(a.itertext()))} for a in root.iter("a") if a.get("href")],
            }
            body = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        rendered[path] = body
        index_rows.append((entry.title, relative, entry.planned.canonical_url))
    if content_format == "txt":
        index = "StaticSiteArchiver\n==================\n\n" + "\n\n".join(f"{title}\n{url}\n{rel}" for title, rel, url in index_rows) + "\n"
    elif content_format == "markdown":
        index = "# StaticSiteArchiver\n\n" + "\n".join(f"- [{title}]({rel})  \n  {url}" for title, rel, url in index_rows) + "\n"
    else:
        index = json.dumps({"pages": [{"title": title, "path": rel, "source_url": url} for title, rel, url in index_rows]}, ensure_ascii=False, indent=2) + "\n"
    rendered[index_name] = index
    return rendered
