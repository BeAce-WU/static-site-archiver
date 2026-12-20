"""Tiny loopback-only HTTP fixture server for real transport integration tests.

The server binds to an ephemeral 127.0.0.1 port and never contacts an external
host.  Routes are in-memory; no response is written to disk.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass(frozen=True)
class RequestRecord:
    path: str
    headers: Mapping[str, str]
    arrival: float


@dataclass
class Route:
    body: bytes = b""
    status_code: int = 200
    headers: dict[str, str] = field(default_factory=dict)
    delay_seconds: float = 0.0
    block_body: bool = False
    entered: threading.Event = field(default_factory=threading.Event, repr=False)
    release: threading.Event = field(default_factory=threading.Event, repr=False)


def route(
    body: str | bytes = "",
    *,
    status: int = 200,
    content_type: str | None = "text/html; charset=utf-8",
    headers: Mapping[str, str] | None = None,
    delay_seconds: float = 0.0,
    block_body: bool = False,
) -> Route:
    merged: dict[str, str] = {}
    if content_type is not None:
        merged["Content-Type"] = content_type
    if headers:
        merged.update(headers)
    data = body.encode("utf-8") if isinstance(body, str) else bytes(body)
    return Route(
        body=data,
        status_code=status,
        headers=merged,
        delay_seconds=delay_seconds,
        block_body=block_body,
    )


def redirect(
    location: str,
    *,
    status: int = 302,
    headers: Mapping[str, str] | None = None,
) -> Route:
    merged = {"Location": location}
    if headers:
        merged.update(headers)
    return route(status=status, content_type=None, headers=merged)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], routes: Mapping[str, Route]) -> None:
        self.routes = dict(routes)
        self.records: list[RequestRecord] = []
        self.lock = threading.Lock()
        super().__init__(address, _Handler)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Server

    def do_GET(self) -> None:
        started = time.monotonic()
        recorded_headers = {name.lower(): value for name, value in self.headers.items()}
        with self.server.lock:
            self.server.records.append(RequestRecord(self.path, recorded_headers, started))
        route = self.server.routes.get(self.path)
        if route is None:
            route = Route(
                body=b"not found",
                status_code=404,
                headers={"Content-Type": "text/plain; charset=utf-8"},
            )
        try:
            if route.delay_seconds > 0:
                time.sleep(route.delay_seconds)
            self.send_response(route.status_code)
            for name, value in route.headers.items():
                self.send_header(name, value)
            if route.block_body:
                self.send_header("Connection", "close")
                self.end_headers()
                if route.body:
                    self.wfile.write(route.body)
                    self.wfile.flush()
                route.entered.set()
                route.release.wait(timeout=10.0)
                self.close_connection = True
                return
            self.send_header("Content-Length", str(len(route.body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if route.body:
                self.wfile.write(route.body)
                self.wfile.flush()
            self.close_connection = True
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            # A cancelled or timed-out client is expected to close the socket.
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class LocalTestServer:
    """Context-managed fixture server, reachable only over loopback."""

    def __init__(self, routes: Mapping[str, Route]) -> None:
        self._routes = dict(routes)
        self._server: _Server | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> LocalTestServer:
        self._server = _Server(("127.0.0.1", 0), self._routes)
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.05},
            name="archiver-loopback-fixture",
            daemon=True,
        )
        self._thread.start()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        for item in self._routes.values():
            item.release.set()
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("server has not been started")
        return f"http://127.0.0.1:{self._server.server_port}"

    def url(self, path: str) -> str:
        """Return an absolute loopback URL for a fixture path."""

        return self.base_url + path

    @property
    def records(self) -> tuple[RequestRecord, ...]:
        if self._server is None:
            return ()
        with self._server.lock:
            return tuple(self._server.records)
