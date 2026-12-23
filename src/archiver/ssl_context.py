"""Process-wide lazy shared SSLContext for the project's httpx transports.

The context is the same default verification context httpx builds for
``verify=True`` with ``trust_env=False`` (certifi CA bundle, hostname checking
and CERT_REQUIRED).  Sharing only the SSLContext is safe for separate
``httpx.AsyncClient`` instances because each client/connection keeps its own
event loop and HTTP connection pool.
"""
from __future__ import annotations

import ssl
import threading

import certifi


_lock = threading.Lock()
_context: ssl.SSLContext | None = None


def get_shared_ssl_context() -> ssl.SSLContext:
    """Return the process-wide lazy SSLContext, creating it at most once."""
    global _context
    context = _context
    if context is None:
        with _lock:
            context = _context
            if context is None:
                context = ssl.create_default_context(cafile=certifi.where())
                _context = context
    return context
