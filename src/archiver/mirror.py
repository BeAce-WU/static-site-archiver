"""Host-directory offline mirror builder for full/expert complete archiving.

Unlike the clean reader exporter, this layout keeps original page extensions and
paths under one top-level folder per source hostname, mirrors referenced CSS,
JS, images, fonts, SVG, media and other resources (including CDN hosts in
full/expert mode), rewrites local resource references to relative paths, and
runs a local integrity self-check before publishing.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import posixpath
import re
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urljoin, urlsplit

from lxml import etree, html as lxml_html

from archiver.cleaning.encoding import decode_page
from archiver.crawler.config import CrawlConfig
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.links import decode_html, extract_links
from archiver.crawler.transport import TransportError, TransportTimeout
from archiver.crawler.pacer import HostRateLimiter, backoff_delay, parse_retry_after
from archiver.crawler.protego_robots import ProtegoRobotsParser
from archiver.crawler.robots import RobotsPolicy
from archiver.crawler.url_policy import (
    AddressPolicy,
    AddressResolutionError,
    AddressResolver,
    UrlPolicyError,
    normalize_http_url,
    resolve_socket_addresses,
)
from archiver.exporting.models import ExportError
from archiver.exporting.zip_writer import write_verified_zip
from archiver.fs_utils import long_path


_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".avif", ".svg"}
_FONT_EXT = {".woff", ".woff2", ".ttf", ".eot", ".otf", ".otc", ".fon"}
_STYLE_EXT = {".css"}
_SCRIPT_EXT = {".js", ".mjs", ".cjs"}
_PAGE_EXT = {".html", ".htm", ".xhtml", ".php", ".asp", ".aspx", ".jsp", ".shtml", ".tpu"}
_ANCHOR_RESOURCE_EXT = {".pdf", ".mp4", ".webm", ".mov", ".mp3", ".ogg", ".wav", ".zip", ".rar", ".7z", ".gz", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}
_RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_BROWSER_RETRY_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
_TRACKER_HOSTS = {"hm.baidu.com", "s11.cnzz.com", "www.cnzz.com"}
_TRACKER_INLINE_RE = re.compile(r"hm\.baidu\.com|hm\.js|(?:[a-z0-9-]+\.)*cnzz\.com|cnzz|_hmt\b|hm\.src\s*=", re.IGNORECASE)
_SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>.*?</script\s*>", re.IGNORECASE | re.DOTALL)
_INVALID_FS = re.compile(r'[<>:"|?*\x00-\x1f]')
_CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE | re.DOTALL)
_CSS_IMPORT_STR_RE = re.compile(r"(@import\s+)(['\"])([^'\"]+)\2", re.IGNORECASE)
_JS_QUOTED_URL_RE = re.compile(
    r"(?P<prefix>\burl\s*\(\s*)?(?P<q>['\"`])(?P<url>(?:https?:)?//[^'\"`\s<>]+?\.(?:css|js|mjs|png|jpe?g|gif|webp|svg|ico|bmp|avif|woff2?|ttf|eot|otf|mp4|webm|mov|mp3|pdf|json|zip)(?:\?[^'\"`\s<>]*)?)(?P=q)(?P<suffix>\s*\))?",
    re.IGNORECASE,
)
_JS_ROOT_REL_RE = re.compile(
    r"(?P<q>['\"`])(?P<url>/(?:[^'\"`\s<>]+?\.(?:css|js|mjs|png|jpe?g|gif|webp|svg|ico|bmp|avif|woff2?|ttf|eot|otf|mp4|webm|mov|mp3|pdf|json|zip))(?:\?[^'\"`\s<>]*)?)(?P=q)",
    re.IGNORECASE,
)
_SVG_REF_RE = re.compile(r"(?:href|xlink:href)\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)


@dataclass(slots=True)
class MirrorResult:
    path: Path
    archive_name: str
    page_count: int
    generated_bytes: int
    downloaded_bytes: int
    counts: dict[str, int]
    missing_resources: list[str]
    skipped_resources: list[str]
    integrity_ok: bool
    integrity_errors: list[str]
    report: dict
    downloaded_urls: list[str] = field(default_factory=list)
    failed_events: list[str] = field(default_factory=list)
    skipped_events: list[str] = field(default_factory=list)


class MirrorIntegrityError(RuntimeError):
    def __init__(self, message: str, report: dict) -> None:
        super().__init__(message)
        self.report = report


def _sha(value: str, length: int = 24) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:length]


def _safe_segment(segment: str) -> str:
    value = segment.strip()
    if not value or value in {".", ".."}:
        return "_"
    value = _INVALID_FS.sub("_", value).rstrip(". ")
    if not value:
        return "_"
    if value.split(".", 1)[0].casefold() in _RESERVED_NAMES:
        value = "_" + value
    if len(value) > 100:
        stem, ext = posixpath.splitext(value)
        ext = ext[:16]
        value = stem[:60] + "~" + hashlib.sha256(segment.encode("utf-8")).hexdigest()[:16] + ext
    return value


def mirror_path_for_url(url: str, *, page: bool = False, content_type: str = "") -> str:
    """Deterministic template-aligned host/path local mirror path."""

    parsed = urlsplit(url)
    host = (parsed.hostname or "unknown").lower()
    if parsed.port and parsed.port not in (80, 443):
        host = f"{host}__{parsed.port}"
    raw_path = unquote(parsed.path or "/")
    if raw_path.endswith("/") or not raw_path:
        raw_path += "index.html"
    elif page and not posixpath.splitext(raw_path)[1]:
        raw_path = raw_path.rstrip("/") + "/index.html"
    parts = [_safe_segment(part) for part in raw_path.split("/") if part]
    if not parts:
        parts = ["index.html"]
    if parsed.query:
        last = parts[-1]
        stem, ext = posixpath.splitext(last)
        parts[-1] = f"{stem}__q_{_sha(parsed.query, 10)}{ext}"
    return "/".join([_safe_segment(host), *parts])


def _kind_for_path(path: str, content_type: str = "") -> str:
    ext = posixpath.splitext(path)[1].lower()
    ctype = content_type.split(";", 1)[0].strip().lower()
    if ext in _STYLE_EXT or ctype == "text/css":
        return "css"
    if ext in _FONT_EXT or "font" in ctype:
        return "font"
    if ext in _IMAGE_EXT or ctype.startswith("image/"):
        return "image"
    if ext in _SCRIPT_EXT or "javascript" in ctype or ctype == "application/javascript":
        return "js"
    return "other"


def _cache_kind_for(path: str, content_type: str = "") -> str:
    ext = posixpath.splitext(path)[1].lower()
    ctype = content_type.split(";", 1)[0].strip().lower()
    if ext in _STYLE_EXT or ctype == "text/css":
        return "styles"
    if ext in _FONT_EXT or "font" in ctype:
        return "fonts"
    if ext in _IMAGE_EXT or ctype.startswith("image/"):
        return "images"
    return "other"


def _url_resource_extension(url: str) -> str:
    return posixpath.splitext(urlsplit(url).path)[1].lower()


def _is_placeholder_url(url: str) -> bool:
    lower = url.lower()
    return any(token in lower for token in ("{{", "}}", "%7b%7b", "%7d%7d", "url_for("))


def _is_tracker_url(url: str) -> bool:
    return (urlsplit(url).hostname or "").lower() in _TRACKER_HOSTS


def _is_remote_or_ignored(raw: str) -> bool:
    value = (raw or "").strip()
    lower = value.lower()
    return not value or lower.startswith(("#", "data:", "about:", "blob:", "javascript:", "mailto:", "tel:", "sms:", "chrome:", "file:"))


def _normalize_resource_url(raw: str, base_url: str) -> str | None:
    if _is_remote_or_ignored(raw):
        return None
    try:
        absolute = urljoin(base_url, raw.strip())
        parsed = urlsplit(absolute)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return None
        return normalize_http_url(absolute).url
    except (ValueError, UrlPolicyError):
        return None


def _relative_ref(target_path: str, current_path: str) -> str:
    rel = posixpath.relpath(target_path, start=posixpath.dirname(current_path) or ".")
    return quote(rel, safe="/-._~")


def _css_urls(text: str, base_url: str) -> list[str]:
    urls: list[str] = []
    for match in _CSS_URL_RE.finditer(text):
        raw = (match.group(2) or "").strip()
        normalized = _normalize_resource_url(raw, base_url)
        if normalized:
            urls.append(normalized)
    for match in _CSS_IMPORT_STR_RE.finditer(text):
        normalized = _normalize_resource_url(match.group(3), base_url)
        if normalized:
            urls.append(normalized)
    return urls


def _js_urls(text: str, base_url: str) -> list[str]:
    urls: list[str] = []
    for match in _JS_QUOTED_URL_RE.finditer(text):
        normalized = _normalize_resource_url(match.group("url"), base_url)
        if normalized:
            urls.append(normalized)
    for match in _JS_ROOT_REL_RE.finditer(text):
        normalized = _normalize_resource_url(match.group("url"), base_url)
        if normalized:
            urls.append(normalized)
    return urls


def _svg_urls(text: str, base_url: str) -> list[str]:
    urls = []
    for match in _SVG_REF_RE.finditer(text):
        normalized = _normalize_resource_url(match.group(1), base_url)
        if normalized:
            urls.append(normalized)
    urls.extend(_css_urls(text, base_url))
    return urls


def _effective_base(document: etree._Element, final_url: str) -> str:
    base = final_url
    for node in document.xpath("//base[@href]"):
        raw = (node.get("href") or "").strip()
        if raw:
            try:
                base = normalize_http_url(urljoin(final_url, raw)).url
            except (ValueError, UrlPolicyError):
                pass
            break
    return base


def _rewrite_srcset(value: str, base_url: str, rewriter) -> str:
    items: list[str] = []
    for part in value.split(","):
        bits = part.strip().split()
        if not bits:
            continue
        rewritten = rewriter(bits[0])
        items.append(" ".join([rewritten, *bits[1:]]))
    return ", ".join(items)


def _rewrite_css(text: str, base_url: str, current_path: str, resolve_local) -> str:
    def repl_url(match: re.Match) -> str:
        quote_char = match.group(1) or ""
        raw = (match.group(2) or "").strip()
        if _is_remote_or_ignored(raw):
            return match.group(0)
        normalized = _normalize_resource_url(raw, base_url)
        target = resolve_local(normalized) if normalized else None
        if target:
            return f"url({quote_char}{_relative_ref(target, current_path)}{quote_char})"
        absolute = normalized or urljoin(base_url, raw)
        return f"url({quote_char}{absolute}{quote_char})"

    rewritten = _CSS_URL_RE.sub(repl_url, text)

    def repl_import(match: re.Match) -> str:
        raw = match.group(3).strip()
        if _is_remote_or_ignored(raw):
            return match.group(0)
        normalized = _normalize_resource_url(raw, base_url)
        target = resolve_local(normalized) if normalized else None
        if target:
            return f"{match.group(1)}{match.group(2)}{_relative_ref(target, current_path)}{match.group(2)}"
        absolute = normalized or urljoin(base_url, raw)
        return f"{match.group(1)}{match.group(2)}{absolute}{match.group(2)}"

    return _CSS_IMPORT_STR_RE.sub(repl_import, rewritten)


def _rewrite_js(text: str, base_url: str, current_path: str, resolve_local) -> str:
    def replace_match(match: re.Match) -> str:
        raw = match.group("url")
        normalized = _normalize_resource_url(raw, base_url)
        target = resolve_local(normalized) if normalized else None
        if not target:
            return match.group(0)
        replacement = _relative_ref(target, current_path)
        return match.group(0).replace(raw, replacement, 1)

    rewritten = _JS_QUOTED_URL_RE.sub(replace_match, text)
    return _JS_ROOT_REL_RE.sub(replace_match, rewritten)


@dataclass(slots=True)
class _AssetState:
    url: str
    path: str
    status: str = "pending"
    content_type: str = ""
    final_url: str = ""
    data: bytes | None = None
    error: str = ""
    referer: str = ""
    category: str = ""


class MirrorArchiver:
    def __init__(
        self,
        config: CrawlConfig,
        *,
        cache=None,
        allow_loopback_for_tests: bool = False,
        resolver: AddressResolver = resolve_socket_addresses,
        preloaded_assets: list[tuple[str, str, bytes]] | None = None,
        download_allowed: bool = True,
        cancel_check=None,
        audit_urls: list[str] | None = None,
    ) -> None:
        self.config = config
        self.cache = cache
        self.download_allowed = download_allowed
        self._main_origin = normalize_http_url(config.start_url).origin
        self._main_host = (urlsplit(config.start_url).hostname or "").lower()
        self._external_urls: set[str] = set()
        self._resolver_cache: dict[tuple[str, int], tuple[float, tuple[str, ...]]] = {}
        self._resolver_locks: dict[tuple[str, int], asyncio.Lock] = {}
        self._host_cooldowns: dict[str, float] = {}
        self._cancel_check = cancel_check
        self._resolver_base = resolver
        self._allow_loopback_for_tests = allow_loopback_for_tests
        self._policy = AddressPolicy(self._resolve_cached, allow_loopback_for_tests=allow_loopback_for_tests, allow_private=bool(config.expert_mode))
        self._transport = HttpxTransport.from_config(config)
        self._preloaded: dict[str, tuple[str, bytes]] = {url: (path, data) for url, path, data in (preloaded_assets or [])}
        self._states: dict[str, _AssetState] = {}
        self._seen: set[str] = set()
        self._queue: asyncio.Queue[str] | None = None
        self._robots: dict[tuple[str, str, int], RobotsPolicy | None] = {}
        self._robots_parser = ProtegoRobotsParser()
        self._limiters: dict[tuple[str, str, int], HostRateLimiter] = {}
        self._semaphore = asyncio.Semaphore(max(1, config.resource_concurrency))
        self._downloaded_bytes = 0
        self._missing: list[str] = []
        self._skipped: list[str] = []
        self._failures: list[str] = []
        self._external_refs: set[str] = set()
        self._default_referers: dict[str, str] = {}
        self._referenced: set[str] = set()
        self._audit_urls: list[str] = list(audit_urls or [])
        if not self._audit_urls and cache is not None:
            try:
                prior = json.loads((cache.root / "mirror_report.json").read_text(encoding="utf-8"))
                self._audit_urls = [str(item) for item in prior.get("audit_urls", []) if isinstance(item, str)]
            except Exception:
                self._audit_urls = []
        # Seed previously failed cache entries so offline repackage preserves them.
        if cache is not None:
            for url, entry in getattr(cache, "entries", {}).items():
                if entry.get("status") == "failed":
                    path = str(entry.get("archive_path") or mirror_path_for_url(url))
                    error = str(entry.get("error") or "download failed")
                    category = self._classify_failure(url, error)
                    state = _AssetState(url=url, path=path, status="failed", error=error, category=category)
                    self._states[url] = state
                    if (not self.download_allowed) or category in {"unavailable", "tracker_skipped", "placeholder_skipped"}:
                        self._seen.add(url)

    # --------------------------------------------------------------- fetch/speed
    def _allows_browser_retry(self, url: str) -> bool:
        return (urlsplit(url).hostname or "").lower().endswith("wikimedia.org")

    def _is_same_origin_resource(self, url: str) -> bool:
        try:
            return normalize_http_url(url).origin == self._main_origin
        except (UrlPolicyError, ValueError):
            return False

    def _classify_failure(self, url: str, error: str) -> str:
        text = str(error or "")
        if _is_placeholder_url(url):
            return "placeholder_skipped"
        if _is_tracker_url(url):
            return "tracker_skipped"
        if "HTTP 403" in text:
            return "unavailable"
        if any(token in text for token in ("empty response", "0 bytes", "HTTP 502", "HTTP 504", "ReadError", "ConnectTimeout", "TransportTimeout", "ConnectError", "TransportError")):
            host = (urlsplit(url).hostname or "").lower()
            return "retryable_failed" if host == self._main_host else "external_uncollected"
        return "retryable_failed" if (urlsplit(url).hostname or "").lower() == self._main_host else "external_uncollected"

    def _minimum_interval(self) -> float:
        if self.config.expert_mode:
            return 0.02
        if self.config.full_mode or self.config.allow_low_interval:
            return 0.05
        return 1.5

    def _limiter_for(self, url: str) -> HostRateLimiter:
        parsed = urlsplit(url)
        key = (parsed.scheme, parsed.hostname or "", parsed.port or 443)
        limiter = self._limiters.get(key)
        if limiter is None:
            limiter = HostRateLimiter(
                self.config.request_interval_seconds,
                concurrency=min(4, max(1, self.config.resource_concurrency)),
                max_concurrency=128 if self.config.expert_mode else 64,
                minimum_interval=self._minimum_interval(),
            )
            self._limiters[key] = limiter
        return limiter

    async def _resolve_cached(self, host: str, port: int) -> tuple[str, ...]:
        key = (host.lower(), int(port))
        now = time.monotonic()
        hit = self._resolver_cache.get(key)
        if hit is not None and hit[0] > now:
            return hit[1]
        lock = self._resolver_locks.setdefault(key, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            hit = self._resolver_cache.get(key)
            if hit is not None and hit[0] > now:
                return hit[1]
            addresses = tuple(await self._resolver_base(host, port))
            self._resolver_cache[key] = (now + 300.0, addresses)
            return addresses

    def _cooldown_key(self, url: str) -> str:
        return (urlsplit(url).hostname or "").lower()

    async def _wait_cooldown(self, url: str) -> None:
        until = self._host_cooldowns.get(self._cooldown_key(url), 0.0)
        delay = until - time.monotonic()
        if delay > 0:
            await asyncio.sleep(min(delay, 30.0))

    def _set_cooldown(self, url: str, delay: float) -> None:
        key = self._cooldown_key(url)
        until = time.monotonic() + max(0.05, delay)
        if until > self._host_cooldowns.get(key, 0.0):
            self._host_cooldowns[key] = until

    async def _robots_for(self, url: str) -> RobotsPolicy:
        if self.config.ignore_robots:
            return RobotsPolicy.allow_all()
        parsed = urlsplit(url)
        origin = (parsed.scheme, parsed.hostname or "", parsed.port or 443)
        if origin in self._robots:
            policy = self._robots[origin]
            return policy if policy is not None else RobotsPolicy.allow_all()
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        policy: RobotsPolicy | None = None
        try:
            status, _final, data, _ctype = await self._http_get(robots_url, max_retries=0)
            if status == 200:
                policy = self._robots_parser.parse(data.decode("utf-8", errors="replace"), config_user_agent())
            else:
                policy = None
        except Exception:
            policy = None
        self._robots[origin] = policy
        return policy if policy is not None else RobotsPolicy.allow_all()

    async def _http_get(self, url: str, *, max_retries: int = 4, referer: str = "") -> tuple[int, str, bytes, str]:
        parsed = normalize_http_url(url)
        limiter = self._limiter_for(parsed.url)
        attempt = 0
        current = parsed
        redirects = 0
        browser_retry = False
        while True:
            await self._wait_cooldown(current.url)
            try:
                await self._policy.validate(current)
            except AddressResolutionError:
                if attempt < max_retries:
                    delay = backoff_delay(attempt, None)
                    self._set_cooldown(current.url, delay)
                    attempt += 1
                    await asyncio.sleep(min(delay, 30.0))
                    continue
                raise
            await limiter.acquire()
            status = 0
            headers: dict[str, str] = {}
            body = b""
            location = ""
            request_headers = {
                "User-Agent": _BROWSER_RETRY_UA if browser_retry else CrawlConfig.USER_AGENT,
                "Accept": "*/*",
            }
            if browser_retry and referer:
                request_headers["Referer"] = referer
            try:
                async with self._semaphore:
                    async with self._transport.stream(
                        "GET", current.url, headers=request_headers
                    ) as response:
                        status = response.status_code
                        headers = {str(k).lower(): str(v) for k, v in response.headers.items()}
                        if status in {301, 302, 303, 307, 308}:
                            location = headers.get("location", "")
                        elif status == 200:
                            chunks: list[bytes] = []
                            async for chunk in response.aiter_bytes():
                                chunks.append(bytes(chunk))
                            body = b"".join(chunks)
            except asyncio.CancelledError:
                limiter.release()
                raise
            except (TransportTimeout, TransportError, OSError):
                limiter.release()
                if attempt < max_retries:
                    delay = backoff_delay(attempt, None)
                    self._set_cooldown(current.url, delay)
                    attempt += 1
                    await asyncio.sleep(min(delay, 30.0))
                    continue
                raise
            except Exception as exc:
                limiter.release()
                raise exc
            limiter.release()
            if status == 403 and not browser_retry and self._allows_browser_retry(current.url):
                browser_retry = True
                await asyncio.sleep(max(0.05, self.config.request_interval_seconds))
                continue
            if status in {429, 502, 503, 504} and attempt < max_retries:
                delay = backoff_delay(attempt, parse_retry_after(headers.get("retry-after")))
                self._set_cooldown(current.url, delay)
                attempt += 1
                await asyncio.sleep(min(delay, 30.0))
                continue
            if status in {301, 302, 303, 307, 308} and location:
                redirects += 1
                if redirects > self.config.max_redirects:
                    raise RuntimeError("too many redirects")
                target = normalize_http_url(urljoin(current.url, location))
                await self._policy.validate(target)
                current = target
                continue
            return status, current.url, body, headers.get("content-type", "")
    # --------------------------------------------------------------- discovery
    def _resolve_local(self, url: str | None) -> str | None:
        if not url:
            return None
        state = self._states.get(url)
        if state is not None and state.status == "done":
            return state.path
        return None

    async def _enqueue(self, url: str | None, referer: str = "") -> None:
        if not url:
            return
        self._referenced.add(url)
        if url in self._seen:
            return
        if getattr(self, "_page_paths", None) and url in self._page_paths:
            # A CSS url("/") or src="/" can name the page itself. It must
            # never be fetched as an image/other resource and overwrite the
            # archive's page file during the resource write pass.
            return
        self._seen.add(url)
        state = _AssetState(url=url, path=mirror_path_for_url(url), referer=referer or self._default_referers.get(url, ""))
        if _is_placeholder_url(url):
            state.status = "skipped"; state.category = "placeholder_skipped"; state.error = "template placeholder URL"
        elif _is_tracker_url(url):
            state.status = "skipped"; state.category = "tracker_skipped"; state.error = "tracker script skipped"
        elif not self._is_same_origin_resource(url):
            self._external_urls.add(url)
            return
        self._states[url] = state
        if self._queue is not None:
            if state.status == "pending":
                self._queue.put_nowait(url)

    async def _collect(self, seed_urls: list[str]) -> None:
        self._queue = asyncio.Queue()
        for url in seed_urls:
            await self._enqueue(url)
        workers = [asyncio.create_task(self._worker()) for _ in range(max(1, min(self.config.resource_concurrency, 32)))]
        try:
            await self._queue.join()
        finally:
            for worker in workers:
                worker.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        self._queue = None

    async def _worker(self) -> None:
        while True:
            url = await self._queue.get()
            try:
                if self._cancel_check is not None and self._cancel_check():
                    raise asyncio.CancelledError()
                await self._process(url)
            finally:
                self._queue.task_done()

    async def _process(self, url: str) -> None:
        if self._cancel_check is not None and self._cancel_check():
            raise asyncio.CancelledError()
        state = self._states[url]
        preloaded = self._preloaded.get(url)
        if preloaded is not None:
            path, data = preloaded
            if not data:
                if _is_tracker_url(url):
                    state.status = "skipped"; state.category = "tracker_skipped"; state.error = "tracker empty response (0 bytes)"
                    return
                state.status = "failed"
                state.error = "empty response (0 bytes)"; state.category = "retryable_failed"
                if self.cache is not None:
                    self.cache.mark_failed(url, _cache_kind_for(state.path), state.error)
                return
            state.path = path
            state.status = "done"
            state.category = "success"
            state.data = data
            state.content_type = self._guess_type(path)
            state.final_url = url
            self._downloaded_bytes += len(data)
            await self._discover_nested(state)
            return
        if not self.download_allowed:
            state.status = "external"
            state.error = "not in local staging (offline repackage)"
            self._missing.append(f"{url} (not in local staging)")
            return
        try:
            robots = await self._robots_for(url)
            if not robots.allows(url):
                state.status = "skipped"
                state.error = "robots.txt disallows"
                self._skipped.append(f"{url} (robots.txt disallows)")
                if self.cache is not None:
                    self.cache.mark_failed(url, _cache_kind_for(state.path), state.error)
                return
            status, final_url, body, content_type = await self._http_get(url, referer=state.referer)
            if status != 200:
                raise RuntimeError(f"HTTP {status}")
            if not body:
                if _is_tracker_url(url):
                    state.status = "skipped"; state.category = "tracker_skipped"; state.error = "tracker empty response (0 bytes)"
                    return
                raise RuntimeError("empty response (0 bytes)")
            state.path = mirror_path_for_url(url, content_type=content_type)
            state.status = "done"
            state.category = "success"
            state.data = body
            state.content_type = content_type
            state.final_url = final_url
            self._downloaded_bytes += len(body)
            if self.cache is not None:
                self.cache.store_asset(url, state.path, _cache_kind_for(state.path, content_type), body, content_type=content_type)
            await self._discover_nested(state)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            state.status = "failed"
            state.error = f"{type(exc).__name__}: {exc}"[:500]
            state.category = self._classify_failure(url, state.error)
            if self.cache is not None:
                self.cache.mark_failed(url, _cache_kind_for(state.path), state.error)

    @staticmethod
    def _guess_type(path: str) -> str:
        ext = posixpath.splitext(path)[1].lower()
        return {
            ".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".json": "application/json",
            ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
            ".webp": "image/webp", ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
            ".eot": "application/vnd.ms-fontobject", ".otf": "font/otf", ".html": "text/html", ".htm": "text/html", ".php": "text/html",
        }.get(ext, "application/octet-stream")

    async def _discover_nested(self, state: _AssetState) -> None:
        data = state.data or b""
        base_url = state.final_url or state.url
        ext = posixpath.splitext(state.path)[1].lower()
        ctype = state.content_type.split(";", 1)[0].strip().lower()
        urls: list[str] = []
        if ext == ".css" or ctype == "text/css":
            urls = _css_urls(data.decode("utf-8", errors="replace"), base_url)
        elif ext in _SCRIPT_EXT or "javascript" in ctype:
            urls = _js_urls(data.decode("utf-8", errors="replace"), base_url)
        elif ext == ".svg" or ctype == "image/svg+xml":
            urls = _svg_urls(data.decode("utf-8", errors="replace"), base_url)
        elif ext in _PAGE_EXT or ctype in {"text/html", "application/xhtml+xml"}:
            try:
                decoded = decode_html(data, state.content_type or "text/html; charset=utf-8")
                document = lxml_html.document_fromstring(decoded.text.encode("utf-8", errors="replace"), parser=lxml_html.HTMLParser(recover=True, no_network=True, remove_comments=False, remove_pis=True))
                urls = self._collect_html_seed_urls(document, _effective_base(document, base_url))
            except Exception:
                urls = []
        for child in urls:
            await self._enqueue(child, referer=base_url)

    # -------------------------------------------------------------- page parsing
    def _collect_html_seed_urls(self, document: etree._Element, base_url: str) -> list[str]:
        urls: list[str] = []

        def add(raw: str | None) -> None:
            if raw is None:
                return
            normalized = _normalize_resource_url(raw, base_url)
            if normalized:
                urls.append(normalized)

        for element in document.iter():
            if not isinstance(element.tag, str):
                continue
            tag = element.tag.rsplit("}", 1)[-1].lower()
            if tag == "link" and element.get("href"):
                rel = (element.get("rel") or "").lower().split()
                if any(token in rel for token in ("stylesheet", "icon", "shortcut", "apple-touch-icon", "preload", "modulepreload", "manifest")):
                    add(element.get("href"))
            elif tag in {"script", "img", "source", "video", "audio", "track", "embed", "iframe", "frame"} and element.get("src"):
                add(element.get("src"))
            elif tag == "video" and element.get("poster"):
                add(element.get("poster"))
            elif tag == "object" and element.get("data"):
                add(element.get("data"))
            elif tag == "input" and element.get("src"):
                add(element.get("src"))
            elif tag in {"image", "use"}:
                add(element.get("href") or element.get("{http://www.w3.org/1999/xlink}href"))
            for attr in ("srcset", "imagesrcset"):
                if element.get(attr):
                    for candidate in element.get(attr).split(","):
                        bits = candidate.strip().split()
                        if bits:
                            add(bits[0])
            if element.get("style"):
                urls.extend(_css_urls(element.get("style"), base_url))
            if tag == "style":
                urls.extend(_css_urls("".join(element.itertext()), base_url))
            if tag == "script" and not element.get("src"):
                urls.extend(_js_urls("".join(element.itertext()), base_url))
            if tag == "a" and element.get("href"):
                href = (element.get("href") or "").strip()
                normalized = _normalize_resource_url(href, base_url)
                if normalized and _url_resource_extension(normalized) in _ANCHOR_RESOURCE_EXT:
                    urls.append(normalized)
        return list(dict.fromkeys(urls))

    def _rewrite_html(self, text: str, page_url: str, page_path: str) -> tuple[str, list[str]]:
        parser = lxml_html.HTMLParser(recover=True, no_network=True, remove_comments=False, remove_pis=True)
        document = lxml_html.document_fromstring(text.encode("utf-8", errors="replace"), parser=parser)
        base_url = _effective_base(document, page_url)

        def rewritten(raw: str | None, *, is_anchor: bool = False) -> str | None:
            if raw is None:
                return None
            raw_value = raw.strip()
            if _is_remote_or_ignored(raw_value):
                return raw
            normalized = _normalize_resource_url(raw_value, base_url)
            if normalized is None:
                return raw
            state = self._states.get(normalized)
            if state is not None and state.category in {"tracker_skipped", "placeholder_skipped"}:
                return ""
            local = self._resolve_local(normalized)
            if local:
                return _relative_ref(local, page_path) + (("#" + raw_value.split("#", 1)[1]) if "#" in raw_value else "")
            # Page-to-page internal links: map archived pages to relative local files.
            page_local = self._page_paths.get(normalized)
            if page_local:
                suffix = ("#" + raw_value.split("#", 1)[1]) if "#" in raw_value else ""
                return _relative_ref(page_local, page_path) + suffix
            self._external_refs.add(normalized)
            return urljoin(base_url, raw_value)

        for element in list(document.iter()):
            if not isinstance(element.tag, str):
                continue
            tag = element.tag.rsplit("}", 1)[-1].lower()
            if tag == "base":
                parent = element.getparent()
                if parent is not None:
                    parent.remove(element)
                continue
            if tag == "meta":
                if element.get("charset"):
                    element.set("charset", "utf-8")
                if (element.get("http-equiv") or "").lower() == "content-type":
                    element.set("content", "text/html; charset=utf-8")
            attrs = []
            if tag == "link" and element.get("href"):
                rel = (element.get("rel") or "").lower().split()
                if any(token in rel for token in ("stylesheet", "icon", "shortcut", "apple-touch-icon", "preload", "modulepreload", "manifest")):
                    attrs.append("href")
            if tag in {"script", "img", "source", "video", "audio", "track", "embed", "iframe", "frame"}:
                attrs.append("src")
            if tag == "video":
                attrs.append("poster")
            if tag == "object":
                attrs.append("data")
            if tag == "input":
                attrs.append("src")
            if tag in {"image", "use"}:
                attrs.append("href")
                attrs.append("{http://www.w3.org/1999/xlink}href")
            if tag == "a":
                attrs.append("href")
            for attr in attrs:
                value = element.get(attr)
                if value is not None:
                    new_value = rewritten(value, is_anchor=(tag == "a"))
                    if new_value == "":
                        element.attrib.pop(attr, None)
                    elif new_value is not None and new_value != value:
                        element.set(attr, new_value)
            for attr in ("srcset", "imagesrcset"):
                if element.get(attr):
                    element.set(attr, _rewrite_srcset(element.get(attr), base_url, lambda raw: rewritten(raw) or raw))
            if element.get("style"):
                element.set("style", _rewrite_css(element.get("style"), base_url, page_path, self._resolve_local))
            if tag == "style":
                css_text = "".join(element.itertext())
                new_css = _rewrite_css(css_text, base_url, page_path, self._resolve_local)
                if element.text is not None or len(element):
                    element.text = new_css
                    for child in list(element):
                        element.remove(child)
            if tag == "script" and not element.get("src"):
                js_text = "".join(element.itertext())
                new_js = _rewrite_js(js_text, base_url, page_path, self._resolve_local)
                if new_js != js_text:
                    element.text = new_js
                    for child in list(element):
                        element.remove(child)
        rendered = lxml_html.tostring(document, encoding="unicode", method="html", doctype="<!DOCTYPE html>")

        def strip_tracker_scripts(match: re.Match) -> str:
            block = match.group(0)
            if _TRACKER_INLINE_RE.search(block):
                return ""
            return block

        rendered = _SCRIPT_BLOCK_RE.sub(strip_tracker_scripts, rendered)
        # Defensive scrub for any tracker host left in non-script inline markup.
        rendered = re.sub(
            r"(?:https?:)?//(?:hm\.baidu\.com|(?:[a-z0-9-]+\.)*cnzz\.com|hm\.js)[^\"'\s<>]*",
            "",
            rendered,
            flags=re.IGNORECASE,
        )
        return rendered, base_url

    # --------------------------------------------------------------------- build
    async def build(self, pages, *, output_dir: Path, output_name: str | None = None, container: str = "folder") -> MirrorResult:
        try:
            self._page_paths: dict[str, str] = {}
            used_page_paths: dict[str, str] = {}
            page_entries: list[tuple[object, str, str]] = []
            seed: list[str] = []
            for page in pages:
                final = normalize_http_url(page.final_url).url
                requested = normalize_http_url(page.requested_url).url
                base_path = mirror_path_for_url(final, page=True)
                candidate = base_path
                if candidate.casefold() in used_page_paths and used_page_paths[candidate.casefold()] != final:
                    stem, ext = posixpath.splitext(base_path)
                    candidate = f"{stem}__{_sha(final, 8)}{ext}"
                for _ in range(20):
                    if candidate.casefold() not in used_page_paths:
                        break
                    candidate = posixpath.splitext(candidate)[0] + "__" + _sha(candidate + final, 6) + posixpath.splitext(candidate)[1]
                used_page_paths[candidate.casefold()] = final
                self._page_paths[final] = candidate
                self._page_paths[requested] = candidate
                try:
                    decoded = decode_page(page)
                    doc = lxml_html.document_fromstring(decoded.text.encode("utf-8", errors="replace"), parser=lxml_html.HTMLParser(recover=True, no_network=True, remove_comments=False, remove_pis=True))
                except Exception:
                    doc = None
                page_entries.append((page, candidate, final))
                if doc is not None:
                    for child_url in self._collect_html_seed_urls(doc, _effective_base(doc, final)):
                        seed.append(child_url)
                        self._default_referers.setdefault(child_url, final)
                    doc.clear()
                    while doc.getparent() is not None:
                        doc.getparent().remove(doc)
            # Collect all initial resource seeds from pages, inline CSS/JS and SVG.
            await self._collect(list(dict.fromkeys(seed)))

            counts = {"html": 0, "css": 0, "images": 0, "fonts": 0, "js": 0, "other": 0}
            # Write files into a same-volume staging payload.
            output_root = Path(output_dir)
            long_path(output_root).mkdir(parents=True, exist_ok=True)
            archive_name = output_name or self._auto_name(pages)
            if output_name:
                final_path = output_root / ((archive_name + ".zip") if container == "zip" else archive_name)
                if long_path(final_path).exists():
                    raise ExportError("output already exists and is never overwritten: " + str(final_path))
            staging_parent = output_root / ".staging"
            long_path(staging_parent).mkdir(parents=True, exist_ok=True)
            token_dir = staging_parent / secrets.token_hex(8)
            payload_dir = token_dir / "payload"
            long_path(payload_dir).mkdir(parents=True)
            written: dict[str, int] = {}
            try:
                # pages
                for page, path, final in page_entries:
                    text = decode_page(page).text
                    rendered, _ = self._rewrite_html(text, final, path)
                    data = rendered.encode("utf-8")
                    self._write(payload_dir / path, data)
                    written[path] = len(data)
                    counts["html"] += 1
                # resources
                for url, state in self._states.items():
                    if state.status != "done" or not state.data:
                        continue
                    if state.path in written:
                        continue
                    data = state.data
                    ext = posixpath.splitext(state.path)[1].lower()
                    ctype = state.content_type.split(";", 1)[0].strip().lower()
                    if ext in _PAGE_EXT or ctype in {"text/html", "application/xhtml+xml"}:
                        text = decode_html(data, state.content_type or "text/html; charset=utf-8").text
                        data = self._rewrite_html(text, state.final_url or url, state.path)[0].encode("utf-8")
                        counts["other"] += 1
                    elif ext == ".css" or ctype == "text/css":
                        data = _rewrite_css(data.decode("utf-8", errors="replace"), state.final_url or url, state.path, self._resolve_local).encode("utf-8")
                        counts["css"] += 1
                    elif ext in _SCRIPT_EXT or "javascript" in ctype:
                        data = _rewrite_js(data.decode("utf-8", errors="replace"), state.final_url or url, state.path, self._resolve_local).encode("utf-8")
                        counts["js"] += 1
                    elif ext == ".svg" or ctype == "image/svg+xml":
                        data = self._rewrite_svg(data.decode("utf-8", errors="replace"), state.final_url or url, state.path).encode("utf-8")
                        counts["images"] += 1
                    elif ext in _FONT_EXT or "font" in ctype:
                        counts["fonts"] += 1
                    elif ext in _IMAGE_EXT or ctype.startswith("image/"):
                        counts["images"] += 1
                    else:
                        counts["other"] += 1
                    self._write(payload_dir / state.path, data)
                    written[state.path] = len(data)
                    state.data = None
                integrity_errors, local_missing, external_uncollected = self._integrity_check(payload_dir)
                referenced_states = [(u, st) for u, st in self._states.items() if u in self._referenced]
                all_success_urls = [u for u, st in referenced_states if st.status == "done"]
                audit_entries = []
                if self._audit_urls:
                    for u in self._audit_urls:
                        state = self._states.get(u)
                        if state is None:
                            cat = "placeholder_skipped" if _is_placeholder_url(u) else ("tracker_skipped" if _is_tracker_url(u) else "external_uncollected")
                        elif state.status == "done":
                            cat = "success"
                        elif state.status == "skipped":
                            cat = state.category or "tracker_skipped"
                        elif state.status == "failed":
                            cat = state.category or "external_uncollected"
                        else:
                            cat = state.category or "external_uncollected"
                        audit_entries.append((u, state, cat))
                else:
                    for u, state in referenced_states:
                        if state.status == "done":
                            cat = "success"
                        elif state.status == "skipped":
                            cat = state.category or "tracker_skipped"
                        elif state.status == "failed":
                            cat = state.category or "external_uncollected"
                        else:
                            cat = state.category or "external_uncollected"
                        audit_entries.append((u, state, cat))
                buckets = {"success": [], "retryable_failed": [], "unavailable": [], "tracker_skipped": [], "placeholder_skipped": [], "external_uncollected": []}
                for u, state, cat in audit_entries:
                    if cat not in buckets:
                        cat = "external_uncollected"
                    if cat == "success":
                        buckets[cat].append(u)
                    elif cat == "unavailable" and state is not None and state.error:
                        buckets[cat].append(f"{u} ({state.error}; 不可本地收录)")
                    elif state is not None and state.error:
                        buckets[cat].append(f"{u} ({state.error})")
                    else:
                        buckets[cat].append(u)
                missing = list(dict.fromkeys(buckets["retryable_failed"] + local_missing))
                external_all = list(dict.fromkeys(buckets["external_uncollected"] + external_uncollected))
                skipped = list(dict.fromkeys(buckets["tracker_skipped"] + buckets["placeholder_skipped"]))
                failed_events = list(dict.fromkeys(buckets["retryable_failed"] + buckets["unavailable"]))
                status_counts = {key: len(value) for key, value in buckets.items()}
                status_counts["external_uncollected"] = len(external_all)
                report = {
                    "archive_mode": "mirror",
                    "pages": len(page_entries),
                    "counts": counts,
                    "generated_files": len(written),
                    "generated_bytes": sum(written.values()),
                    "downloaded_bytes": self._downloaded_bytes + sum(len(getattr(page, "body", b"")) for page in pages),
                    "missing_resources": missing,
                    "missing_local": local_missing,
                    "external_uncollected": external_all,
                    "skipped_resources": skipped,
                    "failed_resources": failed_events,
                    "success_resources": buckets["success"],
                    "all_success_resources": all_success_urls,
                    "cumulative_success_count": len(all_success_urls),
                    "new_success_count": len(buckets["success"]),
                    "downloaded_success_count": len(all_success_urls),
                    "retryable_failed": buckets["retryable_failed"],
                    "unavailable_resources": buckets["unavailable"],
                    "tracker_skipped": buckets["tracker_skipped"],
                    "placeholder_skipped": buckets["placeholder_skipped"],
                    "resource_status_counts": status_counts,
                    "audit_basis": "audit_urls" if self._audit_urls else "referenced_resources",
                    "audit_urls": list(self._audit_urls),
                    "structural_ok": not integrity_errors,
                    "integrity_ok": (not integrity_errors) and (not missing),
                    "integrity_errors": integrity_errors,
                    "link_report": getattr(self, "link_report", []),
                }
                report_path = token_dir / "mirror-report.json"
                long_path(report_path).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                if self.cache is not None:
                    try:
                        (self.cache.root / "mirror_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                    except OSError:
                        pass
                if integrity_errors:
                    if self.cache is not None:
                        try:
                            report_file = self.cache.root / "mirror_report.json"
                            report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                        except OSError:
                            pass
                    raise MirrorIntegrityError("integrity_failed: " + "; ".join(integrity_errors[:5]), report)
                downloaded_urls = all_success_urls
                skipped_events = skipped
                if self.cache is not None:
                    self.cache.record_asset_results(downloaded_urls, skipped_events, failed_events)
                final_path = output_root / ((archive_name + ".zip") if container == "zip" else archive_name)
                if container == "zip":
                    members = sorted(written)
                    temporary_zip = token_dir / (archive_name + ".zip")
                    write_verified_zip(payload_dir, members, temporary_zip)
                    os.rename(long_path(temporary_zip), long_path(final_path))
                else:
                    os.rename(long_path(payload_dir), long_path(final_path))
                return MirrorResult(
                    path=final_path, archive_name=archive_name, page_count=len(page_entries),
                    generated_bytes=report["generated_bytes"], downloaded_bytes=report["downloaded_bytes"],
                    counts=counts, missing_resources=missing, skipped_resources=skipped,
                    integrity_ok=report["integrity_ok"], integrity_errors=[], report=report,
                    downloaded_urls=downloaded_urls, failed_events=failed_events, skipped_events=skipped_events,
                )
            finally:
                shutil.rmtree(long_path(token_dir), ignore_errors=True)
                try:
                    long_path(staging_parent).rmdir()
                except OSError:
                    pass
        finally:
            await self._transport.aclose()

    @staticmethod
    def _write(target: Path, data: bytes) -> None:
        target = long_path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as handle:
            handle.write(data)

    @staticmethod
    def _auto_name(pages) -> str:
        host = ""
        if pages:
            try:
                host = (urlsplit(pages[0].final_url).hostname or "archive").replace(".", "-")
            except Exception:
                host = "archive"
        return f"{host}-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"

    def _rewrite_svg(self, text: str, base_url: str, current_path: str) -> str:
        def repl(match: re.Match) -> str:
            raw = match.group(1)
            normalized = _normalize_resource_url(raw, base_url)
            target = self._resolve_local(normalized) if normalized else None
            if target:
                return match.group(0).replace(raw, _relative_ref(target, current_path), 1)
            if not _is_remote_or_ignored(raw):
                absolute = normalized or urljoin(base_url, raw)
                return match.group(0).replace(raw, absolute, 1)
            return match.group(0)

        text = _SVG_REF_RE.sub(repl, text)
        return _rewrite_css(text, base_url, current_path, self._resolve_local)

    def _integrity_check(self, payload_dir: Path) -> tuple[list[str], list[str], list[str]]:
        errors: list[str] = []
        local_missing: list[str] = []
        external_uncollected: list[str] = []
        files = {p.relative_to(payload_dir).as_posix(): p for p in payload_dir.rglob("*") if p.is_file()}
        files_by_case = {rel.casefold(): rel for rel in files}
        for rel, path in files.items():
            if path.stat().st_size == 0:
                errors.append(f"zero-byte generated file: {rel}")

        def check_ref(current_rel: str, raw: str, context: str, *, is_anchor: bool = False) -> None:
            value = (raw or "").strip()
            if not value or value.startswith("#") or _is_remote_or_ignored(value):
                return
            parsed = urlsplit(value)
            if parsed.scheme or value.startswith("//"):
                if not is_anchor:
                    external_uncollected.append(f"{value} (referenced by {current_rel})")
                return
            if value.startswith(("/", "\\")):
                errors.append(f"non-relative local reference in {current_rel}: {value}")
                return
            try:
                decoded = unquote(parsed.path)
                target = posixpath.normpath(posixpath.join(posixpath.dirname(current_rel), decoded))
            except Exception:
                errors.append(f"bad local reference in {current_rel}: {value}")
                return
            if target.startswith("../") or target == ".." or target.startswith("/"):
                errors.append(f"local reference escapes archive root in {current_rel}: {value}")
                return
            actual_target = files_by_case.get(target.casefold())
            target_path = files.get(actual_target) if actual_target is not None else None
            if target_path is None or target_path.stat().st_size == 0:
                local_missing.append(f"{target} (referenced by {current_rel}: {context})")
                errors.append(f"missing/empty local resource in {current_rel}: {value}")

        for rel, path in files.items():
            ext = posixpath.splitext(rel)[1].lower()
            if ext in {".html", ".htm", ".xhtml", ".php", ".asp", ".aspx", ".jsp", ".shtml", ".tpu"}:
                text = path.read_text(encoding="utf-8", errors="replace")
                try:
                    doc = lxml_html.document_fromstring(text.encode("utf-8", errors="replace"), parser=lxml_html.HTMLParser(recover=True, no_network=True, remove_comments=False, remove_pis=True))
                except Exception as exc:
                    errors.append(f"HTML parse failed in {rel}: {exc}")
                    continue
                for element in doc.iter():
                    if not isinstance(element.tag, str):
                        continue
                    tag = element.tag.rsplit("}", 1)[-1].lower()
                    if tag == "link":
                        rel_tokens = (element.get("rel") or "").lower().split()
                        if any(token in rel_tokens for token in ("stylesheet", "icon", "shortcut", "apple-touch-icon", "preload", "modulepreload", "manifest")):
                            check_ref(rel, element.get("href"), "<link href>")
                    else:
                        for attr in ("src", "href", "poster", "data"):
                            if element.get(attr) is None:
                                continue
                            if tag in {"image", "use"} and attr == "href":
                                check_ref(rel, element.get(attr), f"<{tag} href>")
                            elif attr != "href" or tag == "a":
                                check_ref(rel, element.get(attr), f"<{tag} {attr}>", is_anchor=(tag == "a"))
                    for attr in ("srcset", "imagesrcset"):
                        if element.get(attr):
                            for candidate in element.get(attr).split(","):
                                bits = candidate.strip().split()
                                if bits:
                                    check_ref(rel, bits[0], f"<{tag} {attr}>")
                    if element.get("style"):
                        for match in _CSS_URL_RE.finditer(element.get("style")):
                            check_ref(rel, match.group(2), f"<{tag} style>")
                    if tag == "style":
                        for match in _CSS_URL_RE.finditer("".join(element.itertext())):
                            check_ref(rel, match.group(2), "<style url()>")
            elif ext == ".css":
                text = path.read_text(encoding="utf-8", errors="replace")
                for match in _CSS_URL_RE.finditer(text):
                    check_ref(rel, match.group(2), "CSS url()")
                for match in _CSS_IMPORT_STR_RE.finditer(text):
                    check_ref(rel, match.group(3), "CSS @import")
            elif ext == ".svg":
                text = path.read_text(encoding="utf-8", errors="replace")
                for match in _SVG_REF_RE.finditer(text):
                    check_ref(rel, match.group(1), "SVG href")
                for match in _CSS_URL_RE.finditer(text):
                    check_ref(rel, match.group(2), "SVG url()")
        return list(dict.fromkeys(errors)), list(dict.fromkeys(local_missing)), list(dict.fromkeys(external_uncollected))


def config_user_agent() -> str:
    return CrawlConfig.USER_AGENT
