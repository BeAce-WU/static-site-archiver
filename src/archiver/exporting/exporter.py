"""Export a sanitised archive atomically as a folder or deterministic ZIP."""

from __future__ import annotations

import os
import posixpath
import re
import secrets
import shutil
import time
import unicodedata
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from lxml import etree, html

from archiver.cleaning.links import EXTERNAL_LINK_REL
from archiver.cleaning.models import CleanedPage
from archiver.cleaning.sanitizer import (
    ALLOWED_HTML_TAGS,
    GLOBAL_HTML_ATTRIBUTES,
    TAG_HTML_ATTRIBUTES,
)
from archiver.crawler.url_policy import UrlPolicyError, normalize_http_url

from .models import (
    ArchivePlan,
    ExportContractError,
    ExportFormat,
    ExportResult,
    OutputExistsError,
)
from .formats import render_alternative_archive
from .paths import slugify_filename_part
from .render import (
    RenderEntry,
    archive_title,
    display_title,
    labels_for,
    render_index,
    render_page,
)
from .zip_writer import write_verified_zip


_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_ARCHIVE_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_SUBDIR_SEGMENT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_RESERVED_NAMES = frozenset(
    {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
)
_DANGEROUS_RAW_STARTS = (
    "<script", "<style", "<iframe", "<svg", "<math", "<object", "<embed",
    "<img", "<html", "<body", "<head", "<!doctype",
)
_STYLE_UNSAFE = re.compile(
    r"url\s*\(|@import|expression\s*\(|javascript\s*:|vbscript\s*:|behavior\s*:|-moz-binding|\\|[<>\x00-\x1f]",
    re.IGNORECASE,
)
_ASSET_PATH_RE = re.compile(r"assets/[A-Za-z0-9._-]+\.(?:css|png|jpg|jpeg|gif|webp|bmp|ico|avif|woff|woff2|ttf|otf)", re.IGNORECASE)


def _is_link_like(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _fsync_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def _fsync_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


class ArchiveExporter:
    """Write only beneath ``<workspace_root>/output`` using same-volume rename."""

    def __init__(self, *, workspace_root: Path | None = None, output_root: Path | None = None) -> None:
        root = Path(workspace_root) if workspace_root is not None else _PROJECT_ROOT
        self._workspace_root = root.resolve()
        self._explicit_output_root = output_root is not None
        self._output_root = Path(output_root).resolve() if output_root is not None else self._workspace_root / "output"

    @property
    def output_root(self) -> Path:
        return self._output_root

    def export(
        self,
        plan: ArchivePlan,
        cleaned_pages: Iterable[CleanedPage],
        *,
        format: ExportFormat = ExportFormat.FOLDER,
        output_name: str | None = None,
        output_subdir: str | None = None,
        locale: str = "zh-CN",
        unicode_name: bool = False,
        assets: Mapping[str, bytes] | None = None,
        content_format: str = "html",
    ) -> ExportResult:
        if not isinstance(plan, ArchivePlan):
            raise ExportContractError("plan must be an ArchivePlan")
        try:
            export_format = format if isinstance(format, ExportFormat) else ExportFormat(format)
        except ValueError as exc:
            raise ExportContractError("unsupported export format") from exc
        if content_format not in {"html", "txt", "markdown", "json"}:
            raise ExportContractError("unsupported content format")
        locale_labels = labels_for(locale)
        del locale_labels  # validates locale before any filesystem work
        subdir_parts = self._validate_subdir(output_subdir)
        if output_name is not None:
            self._validate_archive_name(output_name, allow_unicode=unicode_name)

        asset_files: dict[str, bytes] = {}
        if assets is not None:
            if not isinstance(assets, Mapping):
                raise ExportContractError("assets must be a mapping of archive paths to bytes")
            for raw_path, data in assets.items():
                path = self._validate_asset_path(raw_path)
                if path in asset_files:
                    raise ExportContractError(f"duplicate asset path: {path!r}")
                if not isinstance(data, (bytes, bytearray)):
                    raise ExportContractError("asset data must be bytes")
                asset_files[path] = bytes(data)

        entries, resolved_title = self._prepare_entries(plan, cleaned_pages, locale)
        if content_format == "html":
            local_paths = {"index.html", *(entry.planned.archive_path for entry in entries), *asset_files.keys()}
            for entry in entries:
                for stylesheet in entry.cleaned.stylesheets:
                    if stylesheet not in asset_files or not stylesheet.lower().endswith(".css"):
                        raise ExportContractError(f"stylesheet is missing from export assets: {stylesheet!r}")
                self._validate_fragment(
                    entry.cleaned.html_fragment,
                    entry.planned.archive_path,
                    local_paths,
                    styled=entry.cleaned.styled,
                    local_images=entry.cleaned.local_assets,
                    asset_paths=set(asset_files),
                )
            rendered: dict[str, str] = {}
            rendered["index.html"] = render_index(
                entries,
                locale=locale,
                resolved_archive_title=resolved_title,
            )
            for index, entry in enumerate(entries):
                previous = entries[index - 1] if index > 0 else None
                following = entries[index + 1] if index + 1 < len(entries) else None
                rendered[entry.planned.archive_path] = render_page(
                    entry,
                    previous=previous,
                    following=following,
                    locale=locale,
                    resolved_archive_title=resolved_title,
                )
        else:
            if asset_files:
                raise ExportContractError("style assets are only supported for HTML content")
            rendered = render_alternative_archive(entries, content_format, locale)

        self._ensure_output_root()
        destination_parent = self._ensure_subdir(subdir_parts)
        archive_name = self._choose_name(output_name, destination_parent, export_format, plan)
        final_path = destination_parent / (
            f"{archive_name}.zip" if export_format is ExportFormat.ZIP else archive_name
        )
        if final_path.exists() or _is_link_like(final_path):
            raise OutputExistsError(f"output already exists and is never overwritten: {final_path}")

        staging_parent = self._output_root / ".staging"
        self._ensure_directory(staging_parent, self._output_root)
        token = secrets.token_hex(8)
        token_dir = staging_parent / token
        token_dir.mkdir()
        payload_dir = token_dir / "payload"
        payload_dir.mkdir()
        try:
            for archive_path in sorted(rendered):
                _fsync_write(self._safe_target(payload_dir, archive_path), rendered[archive_path])
            for asset_path in sorted(asset_files):
                _fsync_write_bytes(self._safe_target(payload_dir, asset_path), asset_files[asset_path])
            if export_format is ExportFormat.ZIP:
                index_members = [name for name in rendered if name in {"index.html", "index.txt", "index.md", "index.json"}]
                members = [*index_members, *sorted(path for path in rendered if path not in index_members), *sorted(asset_files)]
                temporary_zip = token_dir / f"{archive_name}.zip"
                write_verified_zip(payload_dir, members, temporary_zip)
                os.rename(temporary_zip, final_path)
            else:
                os.rename(payload_dir, final_path)
            return ExportResult(
                format=export_format,
                archive_name=archive_name,
                path=final_path,
                page_count=len(entries),
            )
        finally:
            shutil.rmtree(token_dir, ignore_errors=True)
            try:
                staging_parent.rmdir()
            except OSError:
                pass

    def _prepare_entries(
        self,
        plan: ArchivePlan,
        cleaned_pages: Iterable[CleanedPage],
        locale: str,
    ) -> tuple[list[RenderEntry], str]:
        if not plan.pages:
            raise ExportContractError("archive plan has no pages")
        expected = {page.canonical_url: page for page in plan.pages}
        if len(expected) != len(plan.pages):
            raise ExportContractError("archive plan contains duplicate canonical URLs")
        by_url: dict[str, CleanedPage] = {}
        for cleaned in cleaned_pages:
            if not isinstance(cleaned, CleanedPage):
                raise ExportContractError("cleaned_pages must contain CleanedPage objects")
            try:
                key = normalize_http_url(cleaned.source_url).url
            except UrlPolicyError as exc:
                raise ExportContractError("cleaned page source URL is invalid") from exc
            planned = expected.get(key)
            if planned is None:
                raise ExportContractError(f"cleaned page is not present in plan: {key!r}")
            if cleaned.archive_path != planned.archive_path:
                raise ExportContractError(f"archive_path does not match plan for {key!r}")
            if not isinstance(cleaned.html_fragment, str):
                raise ExportContractError("cleaned html_fragment must be text")
            by_url.setdefault(key, cleaned)

        missing = [url for url in expected if url not in by_url]
        if missing:
            raise ExportContractError(f"missing cleaned pages for {len(missing)} planned URL(s)")
        entries = [
            RenderEntry(
                planned=planned,
                cleaned=by_url[planned.canonical_url],
                title=display_title(by_url[planned.canonical_url], locale),
            )
            for planned in plan.pages
        ]
        return entries, archive_title(entries, locale)

    def _validate_fragment(
        self,
        fragment: str,
        current_path: str,
        local_paths: set[str],
        *,
        styled: bool = False,
        local_images: bool = False,
        asset_paths: set[str] | None = None,
    ) -> None:
        if not fragment.strip():
            return
        lower = fragment.lower()
        dangerous = _DANGEROUS_RAW_STARTS if styled else _DANGEROUS_RAW_STARTS
        if styled or local_images:
            dangerous = tuple(marker for marker in _DANGEROUS_RAW_STARTS if marker != "<img")
        if any(marker in lower for marker in dangerous):
            raise ExportContractError("cleaned fragment contains a forbidden raw element")
        try:
            wrapper = html.fragment_fromstring(
                fragment.encode("utf-8"),
                parser=html.HTMLParser(
                    encoding="utf-8",
                    recover=styled,
                    no_network=True,
                    remove_comments=True,
                    remove_pis=True,
                ),
                create_parent="div",
            )
        except (etree.ParserError, etree.XMLSyntaxError, ValueError) as exc:
            raise ExportContractError("cleaned fragment is not valid HTML") from exc

        for element in wrapper.iterdescendants():
            if not isinstance(element.tag, str):
                raise ExportContractError("cleaned fragment contains a comment or processing instruction")
            tag = element.tag.rsplit("}", 1)[-1].lower()
            allowed_tags = set(ALLOWED_HTML_TAGS)
            if styled:
                allowed_tags.update({"div", "span", "section", "article", "header", "img"})
            elif local_images:
                allowed_tags.add("img")
            if tag not in allowed_tags:
                raise ExportContractError(f"tag is not allowed in cleaned output: {tag!r}")
            allowed = GLOBAL_HTML_ATTRIBUTES | TAG_HTML_ATTRIBUTES.get(tag, frozenset())
            if styled:
                allowed = allowed | {"class", "style"}
            if tag == "img":
                allowed = allowed | {"src", "alt", "width", "height", "class", "style"}
            if tag == "a":
                allowed = allowed | {"rel"}
            for raw_name in element.attrib:
                if not isinstance(raw_name, str) or "{" in raw_name:
                    raise ExportContractError("namespaced attribute in cleaned fragment")
                if raw_name.lower() not in allowed:
                    raise ExportContractError(f"attribute is not allowed: {raw_name!r}")
                if raw_name.lower() == "style" and _STYLE_UNSAFE.search(element.get(raw_name) or ""):
                    raise ExportContractError("unsafe inline style in cleaned fragment")
            if tag == "img":
                src = element.get("src")
                if not src:
                    raise ExportContractError("image in cleaned fragment is missing local src")
                parts = urlsplit(src)
                if parts.scheme or parts.query or src.startswith(("/", "\\")) or "\\" in src:
                    raise ExportContractError("image src must be a plain local asset path")
                try:
                    decoded = unquote(parts.path, encoding="utf-8", errors="strict")
                except UnicodeDecodeError as exc:
                    raise ExportContractError("image src is not valid UTF-8 percent encoding") from exc
                target = posixpath.normpath(posixpath.join(posixpath.dirname(current_path), decoded))
                if target not in (asset_paths or set()):
                    raise ExportContractError(f"image src points to a file not in this export: {target!r}")
                continue
            if tag != "a":
                continue
            href = element.get("href")
            if href is None:
                continue
            rel = element.get("rel")
            parts = urlsplit(href)
            if parts.scheme:
                if parts.scheme.lower() not in {"http", "https"} or rel != EXTERNAL_LINK_REL:
                    raise ExportContractError("external links must be HTTP(S) with the fixed rel")
                if parts.username is not None or parts.password is not None:
                    raise ExportContractError("credential-bearing link in cleaned fragment")
                continue
            if rel is not None:
                raise ExportContractError("local links must not carry a rel attribute")
            if href.startswith("#"):
                continue
            if not parts.path or parts.query or href.startswith(("/", "\\")) or "\\" in href:
                raise ExportContractError("local href must be a plain relative archive path")
            try:
                decoded = unquote(parts.path, encoding="utf-8", errors="strict")
            except UnicodeDecodeError as exc:
                raise ExportContractError("local href is not valid UTF-8 percent encoding") from exc
            base_dir = posixpath.dirname(current_path)
            target = posixpath.normpath(posixpath.join(base_dir, decoded))
            if target.startswith("../") or target == ".." or target.startswith("/"):
                raise ExportContractError("local href escapes the archive root")
            if target not in local_paths:
                raise ExportContractError(f"local href points to a file not in this export: {target!r}")

    def _validate_asset_path(self, value: str) -> str:
        if not isinstance(value, str) or "\\" in value or value.startswith("/") or _ASSET_PATH_RE.fullmatch(value) is None:
            raise ExportContractError(f"invalid asset archive path: {value!r}")
        return value

    def _ensure_output_root(self) -> None:
        if not self._explicit_output_root:
            self._workspace_root.mkdir(parents=True, exist_ok=True)
        root = self._workspace_root.resolve()
        output = self._output_root
        if output.exists() or _is_link_like(output):
            if _is_link_like(output) or not output.is_dir():
                raise ExportContractError("output root must be a real directory, not a link or file")
        else:
            output.mkdir(parents=True)
        resolved = output.resolve()
        if not self._explicit_output_root and (resolved.parent != root or resolved.name != "output"):
            raise ExportContractError("output root escaped the workspace root")

    def _validate_subdir(self, value: str | None) -> tuple[str, ...]:
        if value is None or value == "":
            return ()
        if not isinstance(value, str) or "\\" in value or value.startswith("/") or ":" in value:
            raise ExportContractError("output subdirectory must be a safe relative POSIX path")
        parts = tuple(value.split("/"))
        for part in parts:
            if (
                part in {"", ".", ".."}
                or not _SUBDIR_SEGMENT_RE.fullmatch(part)
                or part.endswith(".")
                or part.casefold() in _RESERVED_NAMES
            ):
                raise ExportContractError("output subdirectory contains an unsafe segment")
        return parts

    def _ensure_subdir(self, parts: tuple[str, ...]) -> Path:
        current = self._output_root
        for part in parts:
            current = current / part
            self._ensure_directory(current, self._output_root)
        return current

    @staticmethod
    def _ensure_directory(path: Path, parent_root: Path) -> None:
        if path.exists() or _is_link_like(path):
            if _is_link_like(path) or not path.is_dir():
                raise ExportContractError("output path contains a link or non-directory")
        else:
            path.mkdir()
        resolved = path.resolve()
        if not resolved.is_relative_to(parent_root.resolve()):
            raise ExportContractError("output directory escapes the approved output root")

    @staticmethod
    def _validate_archive_name(name: str, *, allow_unicode: bool = False) -> None:
        if allow_unicode:
            if not isinstance(name, str):
                raise ExportContractError("archive name must be text")
            normalized = unicodedata.normalize("NFC", name.strip())
            invalid = set('<>:"/\\|?*')
            if (
                not normalized
                or len(normalized) > 64
                or normalized.startswith(".")
                or normalized.endswith((".", " "))
                or any(ord(char) < 32 or char in invalid for char in normalized)
                or normalized.split(".", 1)[0].casefold() in _RESERVED_NAMES
            ):
                raise ExportContractError("archive name contains characters unsafe for a Windows filename")
            return
        if (
            not isinstance(name, str)
            or not _ARCHIVE_NAME_RE.fullmatch(name)
            or name.casefold() in _RESERVED_NAMES
            or name.endswith("-")
        ):
            raise ExportContractError("archive name must match [a-z0-9][a-z0-9-]{0,63}")

    def _choose_name(
        self,
        explicit: str | None,
        destination_parent: Path,
        export_format: ExportFormat,
        plan: ArchivePlan,
    ) -> str:
        suffix = ".zip" if export_format is ExportFormat.ZIP else ""
        if explicit is not None:
            target = destination_parent / (explicit + suffix)
            if target.exists() or _is_link_like(target):
                raise OutputExistsError(f"output already exists and is never overwritten: {target}")
            return explicit
        parsed_host = urlsplit(plan.pages[0].canonical_url).hostname or "archive"
        host = slugify_filename_part(parsed_host, fallback="archive", maximum=24)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        for _ in range(20):
            candidate = f"{host}-{stamp}-{secrets.token_hex(4)}"
            target = destination_parent / (candidate + suffix)
            if not target.exists() and not _is_link_like(target):
                return candidate
        raise OutputExistsError("could not allocate a unique output name")

    def _safe_target(self, root: Path, archive_path: str) -> Path:
        candidate = root
        for part in PurePosixPath(archive_path).parts:
            candidate = candidate / part
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root.resolve()) or resolved == root.resolve():
            raise ExportContractError("archive path escapes staging directory")
        return candidate
