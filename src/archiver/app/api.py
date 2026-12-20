"""Loopback-only JSON API used by the browser extension."""

from __future__ import annotations

import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .service import AppService, EstimateTicket, ServiceBusyError, ServiceError
from .settings import APP_VERSION


_MAX_BODY = 16 * 1024


def estimate_to_dict(ticket: EstimateTicket) -> dict[str, object]:
    estimate = ticket.estimate
    config = estimate.config
    return {
        "estimate_id": ticket.estimate_id,
        "start_url": config.start_url,
        "path_prefix": config.path_prefix,
        "max_depth": config.max_depth,
        "max_pages": config.max_pages,
        "request_interval_seconds": config.request_interval_seconds,
        "sample_pages": estimate.sample_pages,
        "discovered_pages": estimate.discovered_pages,
        "pages_low": estimate.pages_low,
        "pages_estimated": estimate.pages_estimated,
        "pages_high": estimate.pages_high,
        "bytes_low": estimate.bytes_low,
        "bytes_estimated": estimate.bytes_estimated,
        "bytes_high": estimate.bytes_high,
        "seconds_low": estimate.seconds_low,
        "seconds_estimated": estimate.seconds_estimated,
        "seconds_high": estimate.seconds_high,
        "notes": list(estimate.notes),
    }


class _ApiServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], service: AppService) -> None:
        self.service = service
        super().__init__(address, _Handler)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _ApiServer

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return

    def version_string(self) -> str:
        return "StaticSiteArchiver"

    def _headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "*")

    def _json(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        settings = self.server.service.settings
        if not settings.browser_integration:
            self._json(403, {"ok": False, "error": "browser_integration_disabled"})
            return False
        supplied = self.headers.get("X-Pairing-Token", "")
        if not supplied or not hmac.compare_digest(supplied, settings.pairing_token):
            self._json(401, {"ok": False, "error": "invalid_pairing_token"})
            return False
        return True

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Pairing-Token")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path not in {"/api/v1/health", "/api/v1/status"}:
            self._json(404, {"ok": False, "error": "not_found"})
            return
        if not self._authorized():
            return
        if path == "/api/v1/health":
            self._json(
                200,
                {"ok": True, "app": "StaticSiteArchiver", "version": APP_VERSION},
            )
            return
        self._json(200, {"ok": True, "progress": self.server.service.progress.to_dict()})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path not in {"/api/v1/prescan", "/api/v1/start"}:
            self._json(404, {"ok": False, "error": "not_found"})
            return
        if not self._authorized():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > _MAX_BODY:
            self._json(413, {"ok": False, "error": "invalid_body_size"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "invalid_json"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"ok": False, "error": "json_object_required"})
            return
        service = self.server.service
        if path == "/api/v1/prescan":
            url = payload.get("url")
            if not isinstance(url, str) or not url.strip():
                self._json(400, {"ok": False, "error": "url_required"})
                return
            try:
                ticket = service.prescan(url, source="extension")
            except ServiceError as exc:
                self._json(422, {"ok": False, "error": str(exc)[:500]})
                return
            self._json(200, {"ok": True, "estimate": estimate_to_dict(ticket)})
            return
        estimate_id = payload.get("estimate_id")
        if not isinstance(estimate_id, str) or not estimate_id:
            self._json(400, {"ok": False, "error": "estimate_id_required"})
            return
        try:
            job_id = service.start_estimate(estimate_id)
        except KeyError:
            self._json(404, {"ok": False, "error": "estimate_not_found"})
            return
        except ServiceBusyError as exc:
            self._json(409, {"ok": False, "error": str(exc)})
            return
        self._json(200, {"ok": True, "job_id": job_id})


class LocalApiServer:
    """Start/stop a 127.0.0.1-only JSON API in a daemon thread."""

    def __init__(self, service: AppService, *, host: str = "127.0.0.1", port: int | None = None) -> None:
        if host != "127.0.0.1":
            raise ValueError("the local API may only bind to 127.0.0.1")
        self._service = service
        self._host = host
        self._requested_port = port
        self._server: _ApiServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        if self._server is None:
            raise RuntimeError("local API is not running")
        return int(self._server.server_address[1])

    def start(self) -> None:
        if self._server is not None:
            return
        port = self._service.settings.browser_port if self._requested_port is None else self._requested_port
        server = _ApiServer((self._host, port), self._service)
        thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.1},
            name="archiver-local-api",
            daemon=True,
        )
        self._server = server
        self._thread = thread
        thread.start()

    def stop(self) -> None:
        if self._server is None:
            return
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._server = None
        self._thread = None
