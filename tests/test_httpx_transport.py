"""Unit and loopback integration tests for the real httpx transport adapter."""

from __future__ import annotations

import math
import ssl
import time

import pytest

from archiver.crawler.config import CrawlConfig
from archiver.crawler.httpx_transport import HttpxTransport
from archiver.crawler.transport import TransportTimeout
from tests.local_server import LocalTestServer, redirect, route
from tests.support import make_config


@pytest.mark.asyncio
async def test_redirect_response_is_returned_verbatim_without_following() -> None:
    routes = {
        "/redirect": redirect("/target"),
        "/target": route("<p>target must not be requested by the adapter</p>"),
    }
    with LocalTestServer(routes) as server:
        transport = HttpxTransport(timeout_seconds=2.0)
        try:
            async with transport.stream(
                "GET",
                server.base_url + "/redirect",
                headers={"User-Agent": "StaticSiteArchiver/0.1", "Accept": "text/html"},
            ) as response:
                assert response.status_code == 302
                assert response.headers["location"] == "/target"
            assert [record.path for record in server.records] == ["/redirect"]
        finally:
            await transport.aclose()


@pytest.mark.asyncio
async def test_pinned_httpx_client_enforces_tls_and_disables_ambient_credentials() -> None:
    transport = HttpxTransport(timeout_seconds=2.5)
    try:
        client = transport._client
        assert client.follow_redirects is False
        assert client._trust_env is False
        assert client._auth is None
        assert len(client.cookies) == 0
        context = client._transport._pool._ssl_context
        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True
        assert transport.timeout_seconds == 2.5
    finally:
        await transport.aclose()


@pytest.mark.asyncio
async def test_from_config_and_timeout_validation() -> None:
    config = make_config(timeout_seconds=7)
    transport = HttpxTransport.from_config(config)
    assert transport.timeout_seconds == 7.0
    await transport.aclose()
    for bad in (0, -1, True, float("nan"), float("inf"), "2"):
        with pytest.raises(ValueError):
            HttpxTransport(timeout_seconds=bad)  # type: ignore[arg-type]
    default_transport = HttpxTransport.from_config(CrawlConfig(start_url="https://example.test/"))
    try:
        assert math.isfinite(default_transport.timeout_seconds)
        assert default_transport.timeout_seconds == 15.0
    finally:
        await default_transport.aclose()


@pytest.mark.asyncio
async def test_adapter_rejects_non_get_credentials_and_cookie_headers() -> None:
    transport = HttpxTransport(timeout_seconds=1.0)
    try:
        with pytest.raises(ValueError, match="only permits GET"):
            async with transport.stream("POST", "http://127.0.0.1:1/", headers={}):
                pass
        with pytest.raises(ValueError, match="not allowed"):
            async with transport.stream(
                "GET",
                "http://127.0.0.1:1/",
                headers={"Cookie": "session=forbidden"},
            ):
                pass
        with pytest.raises(ValueError, match="not allowed"):
            async with transport.stream(
                "GET",
                "http://127.0.0.1:1/",
                headers={"Authorization": "Bearer forbidden"},
            ):
                pass
        with pytest.raises(ValueError, match="credentials"):
            async with transport.stream(
                "GET",
                "http://user:secret@127.0.0.1:1/",
                headers={},
            ):
                pass
        with pytest.raises(ValueError, match="absolute HTTP"):
            async with transport.stream("GET", "file:///D:/not-allowed.txt", headers={}):
                pass
    finally:
        await transport.aclose()


@pytest.mark.asyncio
async def test_real_read_timeout_is_mapped_to_transport_timeout() -> None:
    routes = {"/slow": route("<p>too late</p>", delay_seconds=0.35)}
    with LocalTestServer(routes) as server:
        transport = HttpxTransport(timeout_seconds=0.1)
        try:
            started = time.monotonic()
            with pytest.raises(TransportTimeout):
                async with transport.stream(
                    "GET",
                    server.base_url + "/slow",
                    headers={"User-Agent": "StaticSiteArchiver/0.1"},
                ):
                    pass
            elapsed = time.monotonic() - started
            assert 0.05 <= elapsed < 0.8
            assert [record.path for record in server.records] == ["/slow"]
        finally:
            await transport.aclose()
