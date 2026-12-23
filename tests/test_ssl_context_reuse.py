"""Shared SSLContext: lazy, thread-safe, and reused by both httpx transports."""
from __future__ import annotations

import ssl
import threading
import time

import certifi

import archiver.ssl_context as ssl_context_module
from archiver.crawler import httpx_transport
from archiver.crawler.httpx_transport import HttpxTransport


def _fake_context() -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


def test_shared_ssl_context_is_lazy_cached_and_thread_safe(monkeypatch):
    monkeypatch.setattr(ssl_context_module, "_context", None)
    calls: list[dict] = []

    def fake_create(*args, **kwargs):
        calls.append(dict(kwargs))
        time.sleep(0.02)  # widen the race window so a broken lock creates >1 context
        return _fake_context()

    monkeypatch.setattr(ssl_context_module.ssl, "create_default_context", fake_create)
    assert calls == [], "context must not be created at import time"

    barrier = threading.Barrier(8)
    results: list[ssl.SSLContext] = []
    errors: list[BaseException] = []

    def worker() -> None:
        barrier.wait()
        try:
            results.append(ssl_context_module.get_shared_ssl_context())
        except BaseException as exc:  # pragma: no cover - assertion reports it
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert len(results) == 8 and all(item is results[0] for item in results)
    assert len(calls) == 1, "concurrent first access must create the SSLContext exactly once"
    assert calls[0].get("cafile") == certifi.where()
    assert results[0].verify_mode == ssl.CERT_REQUIRED and results[0].check_hostname is True
    assert ssl_context_module.get_shared_ssl_context() is results[0]
    assert len(calls) == 1


def test_each_transport_uses_shared_ssl_context_but_own_client(monkeypatch):
    shared = _fake_context()
    monkeypatch.setattr(httpx_transport, "get_shared_ssl_context", lambda: shared)
    captured: list[dict] = []

    class FakeClient:
        def __init__(self, **kwargs):
            captured.append(kwargs)

    monkeypatch.setattr(httpx_transport.httpx, "AsyncClient", FakeClient)
    first = HttpxTransport(timeout_seconds=1.0)
    second = HttpxTransport(timeout_seconds=2.0)

    assert len(captured) == 2
    assert captured[0]["verify"] is shared and captured[1]["verify"] is shared
    assert captured[0]["trust_env"] is False and captured[1]["trust_env"] is False
    assert captured[0]["follow_redirects"] is False and captured[1]["follow_redirects"] is False
    assert first._client is not second._client, "only the SSLContext is shared, not the AsyncClient"
