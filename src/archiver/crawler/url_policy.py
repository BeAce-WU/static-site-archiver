"""URL normalisation, crawl-scope checks and public-address enforcement."""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit


_UNRESERVED = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
)
_PATH_SAFE = frozenset("/:@!$&'()*+,;=") | _UNRESERVED
_QUERY_SAFE = frozenset("/?:@!$&'()*+,;=") | _UNRESERVED
_LABEL_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_ENCODED_UNSAFE_PATH_RE = re.compile(
    r"%(?:2F|5C|0[0-9A-F]|1[0-9A-F]|7F)",
    re.IGNORECASE,
)
class UrlPolicyError(ValueError):
    """A URL or scope value violates the crawler's policy."""


class UnsafeAddressError(UrlPolicyError):
    """A target resolves to a loopback, private or otherwise non-public address."""


class AddressResolutionError(UrlPolicyError):
    """A target's hostname could not be resolved."""


def _normalize_component(raw: str, safe: frozenset[str]) -> str:
    """Percent-encode unsafe characters and normalise existing escapes."""

    result: list[str] = []
    index = 0
    length = len(raw)
    while index < length:
        char = raw[index]
        if char == "%":
            if index + 2 < length:
                token = raw[index + 1 : index + 3]
                if all(c in "0123456789abcdefABCDEF" for c in token):
                    value = int(token, 16)
                    decoded = chr(value) if value < 128 else ""
                    if decoded in _UNRESERVED:
                        result.append(decoded)
                    else:
                        result.append(f"%{value:02X}")
                    index += 3
                    continue
            result.append("%25")
            index += 1
            continue
        codepoint = ord(char)
        if codepoint < 128:
            if char in safe:
                result.append(char)
            else:
                result.append(f"%{codepoint:02X}")
        else:
            for byte in char.encode("utf-8"):
                result.append(f"%{byte:02X}")
        index += 1
    return "".join(result)


def _remove_dot_segments(path: str) -> str:
    """Resolve ``.`` and ``..`` path segments using the RFC 3986 algorithm."""

    remaining = path
    output = ""
    while remaining:
        if remaining.startswith("../"):
            remaining = remaining[3:]
        elif remaining.startswith("./"):
            remaining = remaining[2:]
        elif remaining.startswith("/./"):
            remaining = "/" + remaining[3:]
        elif remaining == "/.":
            remaining = "/"
        elif remaining.startswith("/../"):
            remaining = "/" + remaining[4:]
            slash = output.rfind("/")
            output = output[:slash] if slash >= 0 else ""
        elif remaining == "/..":
            remaining = "/"
            slash = output.rfind("/")
            output = output[:slash] if slash >= 0 else ""
        elif remaining in {".", ".."}:
            remaining = ""
        else:
            next_slash = remaining.find("/", 1 if remaining.startswith("/") else 0)
            if next_slash == -1:
                output += remaining
                remaining = ""
            else:
                output += remaining[:next_slash]
                remaining = remaining[next_slash:]
    return output


def _normalize_path(raw_path: str) -> str:
    # Browsers treat backslashes in HTTP paths like slashes.  Normalise them
    # before scope checks so they cannot disguise a dot-segment escape.
    raw_path = raw_path.replace("\\", "/")
    normalized = _normalize_component(raw_path, _PATH_SAFE)
    if _ENCODED_UNSAFE_PATH_RE.search(normalized):
        raise UrlPolicyError("path contains an encoded separator or control byte")
    normalized = _remove_dot_segments(normalized)
    if not normalized:
        normalized = "/"
    if not normalized.startswith("/"):
        normalized = "/" + normalized
    return normalized


def _normalize_hostname(raw_host: str) -> str:
    candidate = raw_host.rstrip(".")
    if not candidate:
        raise UrlPolicyError("URL hostname is empty")
    if "%" in candidate:
        raise UrlPolicyError("URL hostname cannot contain percent escapes or zone IDs")
    try:
        return ipaddress.ip_address(candidate).compressed.lower()
    except ValueError:
        pass
    try:
        ascii_host = candidate.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise UrlPolicyError("URL hostname is not a valid internationalised domain") from exc
    if not ascii_host or len(ascii_host) > 253:
        raise UrlPolicyError("URL hostname is empty or too long")
    labels = ascii_host.split(".")
    if any(not _LABEL_RE.fullmatch(label) for label in labels):
        raise UrlPolicyError("URL hostname contains an invalid label")
    return ascii_host


@dataclass(frozen=True, slots=True)
class NormalizedUrl:
    """Canonical HTTP(S) URL components without fragment or default port."""

    scheme: str
    host: str
    port: int
    path: str
    query: str = ""

    @property
    def authority(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        default_port = 443 if self.scheme == "https" else 80
        return host if self.port == default_port else f"{host}:{self.port}"

    @property
    def origin(self) -> tuple[str, str, int]:
        return (self.scheme, self.host, self.port)

    @property
    def url(self) -> str:
        suffix = f"?{self.query}" if self.query else ""
        return f"{self.scheme}://{self.authority}{self.path}{suffix}"

    def upgraded_https(self) -> NormalizedUrl | None:
        """Return the default secure origin for this URL, if it is HTTP/80."""

        if self.scheme != "http" or self.port != 80:
            return None
        return NormalizedUrl("https", self.host, 443, self.path, self.query)


def normalize_http_url(value: str) -> NormalizedUrl:
    """Validate and canonicalise an absolute HTTP(S) URL."""

    if not isinstance(value, str):
        raise UrlPolicyError("URL must be a string")
    value = value.strip()
    if not value:
        raise UrlPolicyError("URL is empty")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
        raise UrlPolicyError("URL contains a control character")
    try:
        parts = urlsplit(value)
    except ValueError as exc:
        raise UrlPolicyError("URL could not be parsed") from exc
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UrlPolicyError("only http and https URLs are supported")
    if not parts.netloc or not parts.hostname:
        raise UrlPolicyError("URL must include a hostname")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise UrlPolicyError("URLs with embedded credentials are not allowed")
    if "\\" in parts.netloc or any(char.isspace() for char in parts.netloc):
        raise UrlPolicyError("URL authority contains unsafe characters")
    try:
        raw_port = parts.port
    except ValueError as exc:
        raise UrlPolicyError("URL port is invalid") from exc
    if raw_port is not None and not 1 <= raw_port <= 65535:
        raise UrlPolicyError("URL port must be between 1 and 65535")
    port = raw_port if raw_port is not None else (443 if scheme == "https" else 80)
    host = _normalize_hostname(parts.hostname)
    raw_path = parts.path or "/"
    if not raw_path.startswith("/"):
        raise UrlPolicyError("URL path must be absolute")
    path = _normalize_path(raw_path)
    query = _normalize_component(parts.query, _QUERY_SAFE)
    return NormalizedUrl(scheme=scheme, host=host, port=port, path=path, query=query)


def infer_branch_prefix(start_url: str) -> str:
    """Infer a same-origin branch prefix from an entry URL.

    ``/rust``, ``/rust/`` and ``/rust/index.html`` all identify ``/rust``;
    ``/rust-extra`` is a sibling and never matches. Explicit path_prefix
    values still go through the normal same-origin and query validation.
    """

    parsed = normalize_http_url(start_url)
    path = parsed.path or "/"
    if path == "/":
        return "/"
    if path.endswith("/"):
        return path.rstrip("/") or "/"
    last = path.rsplit("/", 1)[-1]
    if "." in last:
        return path.rsplit("/", 1)[0].rstrip("/") or "/"
    # A single top-level segment such as /rust is a branch entry even
    # without a trailing slash. Multi-segment extensionless URLs keep the
    # established parent-directory interpretation (e.g. /docs/start).
    if path.count("/") == 1:
        return path.rstrip("/") or "/"
    return path.rsplit("/", 1)[0].rstrip("/") or "/"


@dataclass(frozen=True, slots=True)
class CrawlScope:
    """Same-origin plus segment-aware path-prefix boundary."""

    scheme: str
    host: str
    port: int
    prefix: str

    @classmethod
    def from_start(cls, start_url: str, path_prefix: str | None = None) -> CrawlScope:
        start = normalize_http_url(start_url)
        if path_prefix is None:
            normalized_prefix = infer_branch_prefix(start_url)
        else:
            if not isinstance(path_prefix, str):
                raise UrlPolicyError("path prefix must be a string")
            candidate = path_prefix.strip()
            if not candidate:
                raise UrlPolicyError("path prefix is empty")
            if candidate.startswith("//"):
                raise UrlPolicyError("path prefix cannot be a network-path reference")
            if "?" in candidate or "#" in candidate:
                raise UrlPolicyError("path prefix cannot contain a query or fragment")
            if candidate.startswith("/"):
                normalized_prefix = _normalize_path(candidate)
            else:
                parsed = normalize_http_url(candidate)
                if parsed.origin != start.origin:
                    raise UrlPolicyError("URL path prefix must share the start URL origin")
                normalized_prefix = parsed.path
        prefix = "/" if normalized_prefix == "/" else normalized_prefix.rstrip("/")
        return cls(start.scheme, start.host, start.port, prefix)

    @property
    def origin(self) -> tuple[str, str, int]:
        return (self.scheme, self.host, self.port)

    @property
    def authority(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        default_port = 443 if self.scheme == "https" else 80
        return host if self.port == default_port else f"{host}:{self.port}"

    @property
    def robots_url(self) -> str:
        return f"{self.scheme}://{self.authority}/robots.txt"

    def upgrade_to_https(self) -> CrawlScope | None:
        if self.scheme != "http" or self.port != 80:
            return None
        return CrawlScope("https", self.host, 443, self.prefix)

    def contains(self, url: NormalizedUrl) -> bool:
        if url.origin != self.origin:
            return False
        if self.prefix == "/":
            return True
        return url.path == self.prefix or url.path.startswith(self.prefix + "/")


AddressResolver = Callable[[str, int], Awaitable[Sequence[str]]]


async def resolve_socket_addresses(host: str, port: int) -> tuple[str, ...]:
    """Default resolver; the blocking getaddrinfo call runs in a worker thread."""

    infos = await asyncio.to_thread(
        socket.getaddrinfo,
        host,
        port,
        0,
        socket.SOCK_STREAM,
    )
    addresses: list[str] = []
    for info in infos:
        address = str(info[4][0])
        if address not in addresses:
            addresses.append(address)
    return tuple(addresses)


def _is_public_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address):
        mapped = ip.ipv4_mapped
        if mapped is not None:
            return _is_public_ip(mapped)
        six_to_four = ip.sixtofour
        if six_to_four is not None:
            return _is_public_ip(six_to_four)
        if ip.teredo is not None:
            return False
    return bool(
        ip.is_global
        and not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    )


def is_public_address(value: str) -> bool:
    """Return whether an IP literal is suitable for a public-web crawl."""

    try:
        ip = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    return _is_public_ip(ip)


class AddressPolicy:
    """Resolve every target and reject any non-public address.

    ``allow_loopback_for_tests`` is an explicit constructor argument for
    isolated local fixtures.  It is not part of ``CrawlConfig`` and therefore
    cannot be enabled through user-facing configuration.
    """

    __slots__ = ("_resolver", "_allow_loopback_for_tests", "_allow_private")

    def __init__(
        self,
        resolver: AddressResolver = resolve_socket_addresses,
        *,
        allow_loopback_for_tests: bool = False,
        allow_private: bool = False,
    ) -> None:
        self._resolver = resolver
        self._allow_loopback_for_tests = bool(allow_loopback_for_tests)
        self._allow_private = bool(allow_private)

    async def validate(self, url: NormalizedUrl) -> None:
        try:
            raw_addresses = await self._resolver(url.host, url.port)
        except Exception as exc:  # resolver failures are a policy outcome
            raise AddressResolutionError(
                f"could not resolve host {url.host!r}"
            ) from exc
        if not raw_addresses:
            raise AddressResolutionError(f"host {url.host!r} resolved to no addresses")
        parsed: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
        for raw in raw_addresses:
            try:
                parsed.append(ipaddress.ip_address(str(raw).split("%", 1)[0]))
            except ValueError as exc:
                raise UnsafeAddressError("resolver returned an invalid IP address") from exc
        if self._allow_loopback_for_tests and all(ip.is_loopback for ip in parsed):
            return
        if self._allow_private and all(
            ip.is_loopback or (ip.is_private and not ip.is_link_local) for ip in parsed
        ):
            return
        if any(not _is_public_ip(ip) for ip in parsed):
            raise UnsafeAddressError(f"target {url.host!r} resolves to a non-public address")

    async def targets_non_public(self, url: NormalizedUrl) -> bool:
        """Return whether the explicit target resolves to a private/loopback address."""

        try:
            raw_addresses = await self._resolver(url.host, url.port)
        except Exception:
            return False
        for raw in raw_addresses:
            try:
                ip = ipaddress.ip_address(str(raw).split("%", 1)[0])
            except ValueError:
                continue
            if not _is_public_ip(ip):
                return True
        return False
