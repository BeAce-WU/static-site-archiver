"""Same-origin stylesheet/image/font preservation for the opt-in styled export."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import posixpath
import re
import threading
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import quote, urljoin, urlsplit

from lxml import etree

from archiver.cleaning.encoding import decode_page
from archiver.cleaning.extractor import _is_noise, parse_document
from archiver.cleaning.models import ExtractionMode
from archiver.cleaning.sanitizer import (
    GLOBAL_HTML_ATTRIBUTES,
    TAG_HTML_ATTRIBUTES,
    SanitizedContent,
    _ID_RE,
    _clean_attribute,
    _clean_plain,
)
from archiver.crawler.config import CrawlConfig
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.pacer import HostRateLimiter, backoff_delay, parse_retry_after
from archiver.crawler.robots import RobotsPolicy
from archiver.crawler.protego_robots import ProtegoRobotsParser
from archiver.crawler.url_policy import (
    AddressPolicy,
    AddressResolver,
    UrlPolicyError,
    normalize_http_url,
    resolve_socket_addresses,
)


MAX_ASSET_BYTES = 5 * 1024 * 1024
MAX_ASSET_TOTAL_BYTES = 25 * 1024 * 1024
MAX_ASSET_COUNT = 256
_ALLOWED_EXTENSIONS = frozenset(
    ".png .jpg .jpeg .gif .webp .bmp .ico .avif .woff .woff2 .ttf .otf .css".split()
)
_CONTENT_TYPE_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
    "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico",
    "image/avif": ".avif",
    "font/woff": ".woff",
    "font/woff2": ".woff2",
    "font/ttf": ".ttf",
    "font/otf": ".otf",
    "application/font-woff": ".woff",
    "application/font-woff2": ".woff2",
    "application/x-font-ttf": ".ttf",
    "application/x-font-opentype": ".otf",
    "text/css": ".css",
}
_CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE | re.DOTALL)
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_IMPORT_RE = re.compile(r"@import[^;]*(?:;|$)", re.IGNORECASE | re.MULTILINE)
_STYLE_UNSAFE_RE = re.compile(
    r"url\s*\(|@import|expression\s*\(|javascript\s*:|vbscript\s*:|behavior\s*:|-moz-binding|\\|[<>\x00-\x1f]",
    re.IGNORECASE,
)
_CLASS_TOKEN_RE = re.compile(r"[\w:/-]{1,128}", re.UNICODE)
_STYLED_EXTRA_TAGS = frozenset({"div", "span", "section", "article", "header", "img"})
_STYLED_DROP_SUBTREE = frozenset({"script", "style", "noscript", "template", "svg", "math", "canvas", "audio", "video"})
_STYLED_TEXT_ONLY = frozenset(
    "iframe object embed form button input select textarea option optgroup label fieldset legend dialog applet frame frameset".split()
)
_STYLED_DROP_WITHOUT_TEXT = frozenset({"nav", "aside", "footer"})
_HTML_CONTENT_TAGS = frozenset({"img", "picture", "source"})


class AssetCollectionCancelled(Exception):
    """Raised cooperatively when a task is stopped during asset collection."""


@dataclass(frozen=True, slots=True)
class PageStyleInfo:
    stylesheets: tuple[str, ...] = ()


@dataclass(slots=True)
class AssetBundle:
    files: dict[str, bytes] = field(default_factory=dict)
    url_to_path: dict[str, str] = field(default_factory=dict)
    page_styles: dict[str, PageStyleInfo] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _effective_base(document: etree._Element, final_url: str) -> str:
    canonical = normalize_http_url(final_url).url
    for base in document.xpath("//base[@href]"):
        raw = (base.get("href") or "").strip()
        if raw:
            try:
                return normalize_http_url(urljoin(canonical, raw)).url
            except (UrlPolicyError, ValueError):
                pass
    return canonical


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def _extension_for(url: str, content_type: str, *, css: bool = False) -> str | None:
    if css:
        return ".css"
    content_type = content_type.split(";", 1)[0].strip().lower()
    ext = posixpath.splitext(urlsplit(url).path)[1].lower()
    if ext == ".jpeg":
        ext = ".jpg"
    if ext in _ALLOWED_EXTENSIONS and ext != ".css":
        return ext
    if content_type in _CONTENT_TYPE_EXT and content_type != "text/css":
        return _CONTENT_TYPE_EXT[content_type]
    return None


class AssetCollector:
    """Bounded same-origin asset fetching with the same pacer and robots policy."""

    def __init__(
        self,
        config: CrawlConfig,
        *,
        allow_loopback_for_tests: bool = False,
        resolver: AddressResolver = resolve_socket_addresses,
        gate: threading.Event | None = None,
        cancelled=None,
        excluded_urls: tuple[str, ...] | list[str] = (),
        include_styles: bool = True,
        keep_images: bool = True,
        keep_fonts: bool = True,
    ) -> None:
        self.config = config
        self._origin = normalize_http_url(config.start_url).origin
        self._policy = AddressPolicy(resolver, allow_loopback_for_tests=allow_loopback_for_tests)
        if gate is None:
            gate = threading.Event()
            gate.set()
        self._gate = gate
        self._cancelled = cancelled or (lambda: False)
        self._excluded = frozenset(excluded_urls)
        self._include_styles = include_styles
        self._keep_images = bool(keep_images)
        self._keep_fonts = bool(keep_fonts)
        self._transport = HttpxTransport.from_config(config)
        self._limiter = HostRateLimiter(
            config.request_interval_seconds,
            concurrency=config.resource_concurrency,
            minimum_interval=0.1 if config.allow_low_interval else 1.5,
            sleep=self._cancelable_sleep,
        )
        self._max_retries = 2
        self._inflight: dict[str, asyncio.Task] = {}
        self._robots = None
        self._files: dict[str, bytes] = {}
        self._url_to_path: dict[str, str] = {}
        self._total_bytes = 0
        self.warnings: list[str] = []

    async def _check_control(self) -> None:
        while not self._gate.is_set():
            if self._cancelled():
                raise AssetCollectionCancelled()
            await asyncio.sleep(0.05)
        if self._cancelled():
            raise AssetCollectionCancelled()

    async def _cancelable_sleep(self, delay: float) -> None:
        """Sleep cooperatively so pause/cancel never waits out a long pacing delay."""

        if delay <= 0:
            await self._check_control()
            return
        deadline = asyncio.get_running_loop().time() + delay
        while True:
            if self._cancelled():
                raise AssetCollectionCancelled()
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                return
            await asyncio.sleep(min(0.05, remaining))

    async def _await_cancelable(self, awaitable):
        if self._cancelled():
            if asyncio.iscoroutine(awaitable):
                awaitable.close()
            raise AssetCollectionCancelled()
        operation = asyncio.ensure_future(awaitable)
        try:
            while True:
                done, _ = await asyncio.wait({operation}, timeout=0.1)
                if operation in done:
                    return operation.result()
                if self._cancelled():
                    operation.cancel()
                    try:
                        await operation
                    except BaseException:
                        pass
                    raise AssetCollectionCancelled()
        finally:
            if not operation.done():
                operation.cancel()

    async def _fetch(self, url: str, max_bytes: int = MAX_ASSET_BYTES):
        parsed = normalize_http_url(url)
        if parsed.origin != self._origin:
            return None
        try:
            await self._policy.validate(parsed)
        except Exception as exc:
            self.warnings.append(f"unsafe asset address skipped: {parsed.url} ({type(exc).__name__})")
            return None
        attempt = 0
        while True:
            await self._check_control()
            await self._limiter.acquire()
            retry_delay: float | None = None
            manager = None
            try:
                manager = self._transport.stream(
                    "GET", parsed.url, headers={"User-Agent": CrawlConfig.USER_AGENT, "Accept": "*/*"}
                )
                response = await self._await_cancelable(manager.__aenter__())
                status = response.status_code
                if status in {429, 503} and attempt < self._max_retries:
                    retry_after = parse_retry_after(response.headers.get("retry-after"))
                    retry_delay = backoff_delay(attempt, retry_after)
                    attempt += 1
                    self.warnings.append(
                        f"asset rate limited ({status}); backing off {retry_delay:.1f}s: {parsed.url}"
                    )
                elif status != 200:
                    if status in {429, 503}:
                        self.warnings.append(f"asset rate limited ({status}) after retries: {parsed.url}")
                    return None
                else:
                    content_type = response.headers.get("content-type", "")
                    declared = response.headers.get("content-length", "")
                    if declared.isdigit() and int(declared) > max_bytes:
                        self.warnings.append(f"asset exceeds size limit: {parsed.url}")
                        return None
                    chunks: list[bytes] = []
                    size = 0
                    iterator = response.aiter_bytes()
                    while True:
                        try:
                            chunk = await self._await_cancelable(iterator.__anext__())
                        except StopAsyncIteration:
                            break
                        if self._cancelled():
                            raise AssetCollectionCancelled()
                        size += len(chunk)
                        if size > max_bytes:
                            self.warnings.append(f"asset exceeds size limit: {parsed.url}")
                            return None
                        chunks.append(chunk)
                    return b"".join(chunks), content_type
            except AssetCollectionCancelled:
                raise
            except Exception as exc:
                self.warnings.append(f"asset fetch failed: {parsed.url} ({type(exc).__name__})")
                return None
            finally:
                try:
                    if manager is not None:
                        await manager.__aexit__(None, None, None)
                except Exception:
                    pass
                finally:
                    self._limiter.release()
            if retry_delay is not None:
                await self._limiter.penalize(retry_delay)
                await self._cancelable_sleep(retry_delay)

    async def _load_robots(self) -> None:
        if self.config.ignore_robots:
            self._robots = RobotsPolicy.allow_all()
            return
        parser = ProtegoRobotsParser()
        try:
            fetched = await self._fetch(self.config.scope.robots_url, max_bytes=2 * 1024 * 1024)
        except AssetCollectionCancelled:
            raise
        if fetched is None:
            self.warnings.append("robots unavailable: asset preservation skipped")
            return
        text = fetched[0].decode("utf-8", errors="replace")
        self._robots = parser.parse(text, CrawlConfig.USER_AGENT)
        try:
            delay = self._robots.crawl_delay_seconds()
            if delay:
                await self._limiter.raise_interval(delay)
        except (TypeError, ValueError):
            pass

    async def _store_resource(self, url: str) -> str | None:
        if url in self._excluded:
            return None
        existing = self._inflight.get(url)
        if existing is not None:
            return await asyncio.shield(existing)
        if url in self._url_to_path:
            return self._url_to_path[url]
        task = asyncio.create_task(self._store_resource_impl(url))
        self._inflight[url] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(url) is task:
                self._inflight.pop(url, None)

    async def _store_resource_impl(self, url: str) -> str | None:
        if url in self._excluded:
            return None
        if url in self._url_to_path:
            return self._url_to_path[url]
        if len(self._files) >= MAX_ASSET_COUNT or self._total_bytes >= MAX_ASSET_TOTAL_BYTES:
            self.warnings.append("asset count or total size limit reached")
            return None
        if self._robots is None or not self._robots.allows(url):
            self.warnings.append(f"robots or policy skipped asset: {url}")
            return None
        remaining = MAX_ASSET_TOTAL_BYTES - self._total_bytes
        fetched = await self._fetch(url, max_bytes=min(MAX_ASSET_BYTES, remaining))
        if fetched is None:
            return None
        data, content_type = fetched
        ext = _extension_for(url, content_type)
        if ext is None:
            self.warnings.append(f"unsupported asset type skipped: {url}")
            return None
        if not self._keep_images and ext in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".ico"}:
            return None
        if not self._keep_fonts and ext in {".woff", ".woff2", ".ttf", ".otf"}:
            return None
        archive_path = f"assets/{_sha(url)}{ext}"
        self._files[archive_path] = data
        self._url_to_path[url] = archive_path
        self._total_bytes += len(data)
        return archive_path

    async def _sanitize_css(self, text: str, *, css_url: str, css_path: str) -> str:
        text = _CSS_COMMENT_RE.sub("", text)
        text = _CSS_IMPORT_RE.sub("", text)
        text = re.sub(r"(?:behavior|-moz-binding)\s*:[^;}]*;?", "", text, flags=re.IGNORECASE)
        text = re.sub(r"expression\s*\(", "(", text, flags=re.IGNORECASE)
        text = re.sub(r"javascript\s*:|vbscript\s*:", "", text, flags=re.IGNORECASE)
        pieces: list[str] = []
        last = 0
        for match in _CSS_URL_RE.finditer(text):
            pieces.append(text[last : match.start()])
            raw = (match.group(2) or "").strip()
            replacement = 'url("")'
            if raw and not raw.lower().startswith(("data:", "about:", "blob:", "javascript:", "vbscript:", "#")):
                try:
                    normalized = normalize_http_url(urljoin(css_url, raw)).url
                except (UrlPolicyError, ValueError):
                    normalized = ""
                if normalized:
                    asset_path = await self._store_resource(normalized)
                    if asset_path:
                        relative = posixpath.relpath(asset_path, start=posixpath.dirname(css_path))
                        replacement = f'url("{quote(relative, safe="/-._~")}")'
            pieces.append(replacement)
            last = match.end()
        pieces.append(text[last:])
        return "".join(pieces)

    async def _store_css(self, url: str) -> str | None:
        if url in self._excluded:
            return None
        existing = self._inflight.get(url)
        if existing is not None:
            return await asyncio.shield(existing)
        if url in self._url_to_path:
            return self._url_to_path[url]
        task = asyncio.create_task(self._store_css_impl(url))
        self._inflight[url] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(url) is task:
                self._inflight.pop(url, None)

    async def _store_css_impl(self, url: str) -> str | None:
        if url in self._excluded:
            return None
        if url in self._url_to_path:
            return self._url_to_path[url]
        if len(self._files) >= MAX_ASSET_COUNT or self._total_bytes >= MAX_ASSET_TOTAL_BYTES:
            return None
        if self._robots is None or not self._robots.allows(url):
            self.warnings.append(f"robots or policy skipped stylesheet: {url}")
            return None
        fetched = await self._fetch(url)
        if fetched is None:
            return None
        archive_path = f"assets/{_sha(url)}.css"
        self._url_to_path[url] = archive_path
        self._files[archive_path] = b""
        sanitized = await self._sanitize_css(fetched[0].decode("utf-8", errors="replace"), css_url=url, css_path=archive_path)
        data = sanitized.encode("utf-8")
        if self._total_bytes + len(data) > MAX_ASSET_TOTAL_BYTES:
            self._url_to_path.pop(url, None)
            self._files.pop(archive_path, None)
            return None
        self._files[archive_path] = data
        self._total_bytes += len(data)
        return archive_path

    async def _store_inline_css(self, text: str, base_url: str) -> str:
        key = f"inline:{base_url}:{len(self._files)}:{text}"
        archive_path = f"assets/inline-{_sha(key)}.css"
        sanitized = await self._sanitize_css(text, css_url=base_url, css_path=archive_path)
        data = sanitized.encode("utf-8")
        if len(data) > MAX_ASSET_BYTES or self._total_bytes + len(data) > MAX_ASSET_TOTAL_BYTES or len(self._files) >= MAX_ASSET_COUNT:
            self.warnings.append("inline stylesheet exceeds size limit")
            return ""
        self._files[archive_path] = data
        self._total_bytes += len(data)
        return archive_path

    async def collect(self, pages) -> AssetBundle:
        bundle = AssetBundle()
        try:
            await self._load_robots()
            page_slots: list[tuple[str, list[str]]] = []
            jobs: list = []
            image_seen: set[str] = set()

            async def assign(slots: list[str], index: int, coro) -> None:
                path = await coro
                if path:
                    slots[index] = path

            for page in pages:
                page_url = normalize_http_url(page.final_url).url
                decoded = decode_page(page)
                document = parse_document(decoded.text)
                slots: list[str] = []
                if document is not None and self._robots is not None:
                    base_url = _effective_base(document, page_url)
                    if self._include_styles:
                        for link in document.xpath("//link[@href]"):
                            rel_tokens = (link.get("rel") or "").lower().split()
                            if "stylesheet" not in rel_tokens:
                                continue
                            raw = (link.get("href") or "").strip()
                            try:
                                target = normalize_http_url(urljoin(base_url, raw)).url
                            except (UrlPolicyError, ValueError):
                                continue
                            if normalize_http_url(target).origin != self._origin:
                                continue
                            index = len(slots)
                            slots.append("")
                            jobs.append(assign(slots, index, self._store_css(target)))
                        for style in document.xpath("//style"):
                            text = style.text or "".join(style.itertext())
                            if text.strip():
                                index = len(slots)
                                slots.append("")
                                jobs.append(assign(slots, index, self._store_inline_css(text, base_url)))
                    for img in (document.xpath("//img[@src]") if self._keep_images else []):
                        raw = (img.get("src") or "").strip()
                        try:
                            target = normalize_http_url(urljoin(base_url, raw)).url
                        except (UrlPolicyError, ValueError):
                            continue
                        if normalize_http_url(target).origin == self._origin:
                            if target not in image_seen:
                                image_seen.add(target)
                                jobs.append(self._store_resource(target))
                page_slots.append((page_url, slots))
            if jobs:
                try:
                    await asyncio.gather(*jobs)
                except BaseException:
                    for task in list(self._inflight.values()):
                        task.cancel()
                    raise
            for page_url, slots in page_slots:
                bundle.page_styles[page_url] = PageStyleInfo(
                    tuple(dict.fromkeys(path for path in slots if path))
                )
        finally:
            await self._transport.aclose()
        bundle.files = dict(self._files)
        bundle.url_to_path = dict(self._url_to_path)
        bundle.warnings = list(self.warnings)
        return bundle


_CONTENT_ROOT_TOKENS = frozenset(
    {"content", "main", "post", "article", "entry", "markdown", "document", "body", "prose", "detail", "details", "text"}
)
_LAYOUT_ROOT_TOKENS = frozenset(
    {"container", "wrapper", "wrap", "row", "col", "column", "columns", "grid", "layout", "page", "site", "shell", "inner"}
)


def _remove_keeping_tail(element: etree._Element) -> None:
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


def _select_content_root(document: etree._Element) -> etree._Element:
    """Pick the most content-dense, least layout-wrapper-like subtree after pruning noise."""

    working = copy.deepcopy(document)
    for element in list(working.iter())[::-1]:
        if element is working:
            continue
        tag = element.tag.rsplit("}", 1)[-1].lower() if isinstance(element.tag, str) else ""
        if tag in {"html", "body"} or tag in _STYLED_TEXT_ONLY:
            # iframe/form/etc. are replaced with their visible fallback text later,
            # so keep that text available while selecting the content root.
            continue
        if _is_noise(element):
            _remove_keeping_tail(element)

    scored: list[tuple[float, int, int, etree._Element]] = []
    order = 0
    for element in working.xpath("//article | //main | //*[@role='main'] | //div | //section"):
        order += 1
        tag = element.tag.rsplit("}", 1)[-1].lower() if isinstance(element.tag, str) else ""
        role = (element.get("role") or "").strip().lower()
        raw = " ".join((element.get("class") or "", element.get("id") or "")).lower()
        words = {token for token in re.findall(r"[a-z0-9]+", raw) if token}
        semantic = tag in {"article", "main"} or role == "main" or bool(words & _CONTENT_ROOT_TOKENS)
        if not semantic:
            continue
        text = " ".join("".join(element.itertext()).split())
        if len(text) < 20:
            continue
        link_chars = sum(len(" ".join("".join(anchor.itertext()).split())) for anchor in element.iter("a"))
        link_density = min(link_chars / max(1, len(text)), 0.9)
        headings = len(element.xpath(".//h1|.//h2|.//h3|.//h4|.//h5|.//h6"))
        paragraphs = len(element.xpath(".//p"))
        depth = len(list(element.iterancestors()))
        score = (len(text) + 30 * headings + 15 * paragraphs) * (1.0 - link_density)
        if words & _LAYOUT_ROOT_TOKENS:
            score *= 0.45
        scored.append((score, depth, -order, element))
    if scored:
        return max(scored, key=lambda item: (item[0], item[1], item[2]))[3]
    bodies = working.xpath("//body")
    return bodies[0] if bodies else working


def _append_text(parent: etree._Element, value: str | None) -> None:
    if not value:
        return
    if len(parent):
        last = parent[-1]
        last.tail = (last.tail or "") + value
    else:
        parent.text = (parent.text or "") + value


def _clean_class(value: str) -> str | None:
    tokens = value.split()
    if not tokens or len(tokens) > 64:
        return None
    if any(not _CLASS_TOKEN_RE.fullmatch(token) for token in tokens):
        return None
    result = " ".join(tokens)
    return result if len(result) <= 1024 else None


def _clean_style(value: str) -> str | None:
    if len(value) > 2048 or _STYLE_UNSAFE_RE.search(value):
        return None
    normalized = " ".join(value.split())
    return normalized or None


def _copy_attributes(src: etree._Element, dst: etree._Element, tag: str) -> int:
    removed = 0
    base_allowed = GLOBAL_HTML_ATTRIBUTES | TAG_HTML_ATTRIBUTES.get(tag, frozenset())
    for raw_name, raw_value in src.attrib.items():
        if not isinstance(raw_name, str) or "{" in raw_name:
            removed += 1
            continue
        name = raw_name.lower()
        value = str(raw_value)
        if name == "class":
            cleaned = _clean_class(value)
        elif name == "style":
            cleaned = _clean_style(value)
        elif name in base_allowed:
            cleaned = _clean_attribute(tag, name, value)
        else:
            removed += 1
            continue
        if cleaned is None:
            removed += 1
        else:
            dst.set(name, cleaned)
    return removed


def build_styled_content(
    document: etree._Element,
    *,
    base_url: str,
    archive_path: str,
    asset_paths: dict[str, str] | None = None,
) -> SanitizedContent:
    """Build a safe, class/id/style-preserving fragment from the original document."""

    asset_paths = asset_paths or {}
    container = etree.Element("div")
    removed_elements = 0
    removed_attributes = 0
    root = _select_content_root(document)
    current_dir = posixpath.dirname(archive_path) or "."

    def clean_node(src: etree._Element, dst: etree._Element, is_root: bool = False) -> None:
        nonlocal removed_elements, removed_attributes
        tag = src.tag.rsplit("}", 1)[-1].lower() if isinstance(src.tag, str) else None
        if tag is None:
            removed_elements += 1
            _append_text(dst, src.tail)
            return
        if tag in _STYLED_DROP_SUBTREE or tag in _STYLED_DROP_WITHOUT_TEXT:
            removed_elements += 1
            _append_text(dst, src.tail)
            return
        if tag in _STYLED_TEXT_ONLY:
            removed_elements += 1
            text = "".join(src.itertext()).strip()
            if text:
                _append_text(dst, re.sub(r"\s+", " ", text))
            _append_text(dst, src.tail)
            return
        if not is_root and _is_noise(src):
            removed_elements += 1
            _append_text(dst, src.tail)
            return
        if tag == "img":
            raw_src = (src.get("src") or "").strip()
            try:
                target = normalize_http_url(urljoin(base_url, raw_src)).url
            except (UrlPolicyError, ValueError):
                target = ""
            asset = asset_paths.get(target) if target else None
            if not asset:
                removed_elements += 1
                alt = _clean_plain(src.get("alt") or "", 2048)
                if alt:
                    _append_text(dst, alt)
                _append_text(dst, src.tail)
                return
            node = etree.SubElement(dst, "img")
            alt = _clean_plain(src.get("alt") or "", 1024)
            if alt:
                node.set("alt", alt)
            for dimension in ("width", "height"):
                number = (src.get(dimension) or "").strip()
                if number.isdigit() and len(number) <= 5:
                    node.set(dimension, str(int(number)))
            node.set("src", quote(posixpath.relpath(asset, start=current_dir), safe="/-._~"))
            removed_attributes += _copy_attributes(src, node, "img")
            _append_text(dst, src.tail)
            return
        if tag not in _allowed_styled_tags():
            removed_elements += 1
            if src.text:
                _append_text(dst, src.text)
            for child in src:
                clean_node(child, dst)
            _append_text(dst, src.tail)
            return
        out_tag = "div" if tag in {"main", "html", "body"} else tag
        node = etree.SubElement(dst, out_tag)
        removed_attributes += _copy_attributes(src, node, tag)
        if src.text:
            node.text = src.text
        for child in src:
            clean_node(child, node)
        if src.tail:
            node.tail = src.tail

    clean_node(root, container, is_root=True)
    visible = " ".join("".join(container.itertext()).split())
    return SanitizedContent(
        container=container,
        removed_elements=removed_elements,
        removed_attributes=removed_attributes,
        text_chars=len(visible),
    )


def _allowed_styled_tags() -> frozenset[str]:
    from archiver.cleaning.sanitizer import ALLOWED_HTML_TAGS

    return ALLOWED_HTML_TAGS | _STYLED_EXTRA_TAGS
