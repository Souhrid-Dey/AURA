import json

import httpx
import pytest

from aura_core.search.searxng import SearxngClient
from aura_core.security.ssrf import SsrfBlockedError, SsrfSafeHttpClient, validate_public_url


def test_ssrf_blocks_metadata_private_loopback_and_schemes() -> None:
    with pytest.raises(SsrfBlockedError):
        validate_public_url(
            "http://169.254.169.254/opc/v2/instance/",
            resolver=lambda _: ["169.254.169.254"],
        )
    with pytest.raises(SsrfBlockedError):
        validate_public_url(
            "http://10.100.0.1:8443/health",
            resolver=lambda _: ["10.100.0.1"],
        )
    with pytest.raises(SsrfBlockedError):
        validate_public_url(
            "http://nip.local/",
            resolver=lambda _: ["127.0.0.1"],
        )
    with pytest.raises(SsrfBlockedError):
        validate_public_url(
            "http://ipv6-mapped.example/",
            resolver=lambda _: ["::ffff:127.0.0.1"],
        )
    with pytest.raises(SsrfBlockedError):
        validate_public_url("file:///etc/passwd", resolver=lambda _: [])
    assert (
        validate_public_url("https://example.org/doc", resolver=lambda _: ["93.184.216.34"])
        == "https://example.org/doc"
    )


async def test_ssrf_blocks_redirect_to_loopback_and_enforces_size_cap() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "public.example":
            return httpx.Response(302, headers={"Location": "http://127.0.0.1:11434/api/tags"})
        if request.url.host == "huge.example":
            return httpx.Response(200, content=b"x" * 2048)
        return httpx.Response(200, text="<html><body><article><p>Safe text.</p></article></body></html>")

    def fake_resolver(host: str) -> list[str]:
        if host in ("public.example", "huge.example", "clean.example"):
            return ["93.184.216.34"]
        return ["127.0.0.1"]

    client = SsrfSafeHttpClient(
        transport=httpx.MockTransport(handler),
        resolver=fake_resolver,
    )
    with pytest.raises(SsrfBlockedError):
        await client.fetch_text("https://public.example/start")
    with pytest.raises(SsrfBlockedError):
        await client.fetch_text("https://huge.example/big", max_bytes=1024)
    text = await client.fetch_text("https://clean.example/article")
    assert "Safe text." in text


async def test_searxng_queries_unfiltered_json_and_extracts_safe_pages() -> None:
    captured_params: dict[str, str] = {}

    def searx_handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "title": "Public Result",
                        "url": "https://docs.example/page",
                        "content": "Snippet one.",
                    },
                    {
                        "title": "Blocked Internal",
                        "url": "http://169.254.169.254/latest",
                        "content": "Should be skipped safely.",
                    },
                ]
            },
        )

    def page_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><body><main><h1>Docs</h1><p>Extracted clean article body.</p></main></body></html>",
        )

    def resolver(host: str) -> list[str]:
        return ["169.254.169.254"] if host == "169.254.169.254" else ["93.184.216.34"]

    http_client = SsrfSafeHttpClient(transport=httpx.MockTransport(page_handler), resolver=resolver)
    searx = SearxngClient(
        base_url="http://127.0.0.1:8080",
        http_client=http_client,
        transport=httpx.MockTransport(searx_handler),
    )
    hits = await searx.search("wireguard", max_results=4, fetch_top_pages=2)
    assert captured_params["format"] == "json"
    assert captured_params["safesearch"] == "0"
    assert len(hits) == 2
    assert hits[0].page_text is not None and "Extracted clean article body" in hits[0].page_text
    assert hits[1].page_text is None
    assert json.dumps([h.title for h in hits])


async def test_ssrf_pins_resolved_ip_and_blocks_non_text_mime() -> None:
    from aura_core.security.ssrf import resolve_pinned_url

    pinned = resolve_pinned_url(
        "https://docs.example:8443/guide?a=1",
        resolver=lambda _: ["93.184.216.34"],
    )
    assert pinned.connect_url == "https://93.184.216.34:8443/guide?a=1"
    assert pinned.host_header == "docs.example:8443"
    assert pinned.sni_hostname == "docs.example"

    def binary_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Type": "application/pdf"},
            content=b"%PDF-1.7 binary",
        )

    client = SsrfSafeHttpClient(
        transport=httpx.MockTransport(binary_handler),
        resolver=lambda _: ["93.184.216.34"],
    )
    with pytest.raises(SsrfBlockedError):
        await client.fetch_text("https://docs.example/manual.pdf")


async def test_ssrf_client_reuses_pooled_async_client_and_closes() -> None:
    def ok_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html><body><p>Hello pool.</p></body></html>")

    client = SsrfSafeHttpClient(
        transport=httpx.MockTransport(ok_handler),
        resolver=lambda _: ["93.184.216.34"],
    )
    await client.fetch_text("https://a.example/one")
    first_pool = client._client
    assert first_pool is not None
    await client.fetch_text("https://b.example/two")
    assert client._client is first_pool
    await client.aclose()
    assert client._client is None


async def test_searxng_reuses_client_and_fetches_top_pages_concurrently() -> None:
    import asyncio

    def searx_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": "R1", "url": "https://a.example/1", "content": "S1"},
                    {"title": "R2", "url": "https://b.example/2", "content": "S2"},
                ]
            },
        )

    active = 0
    max_active = 0

    class _ConcurrentHttpClient(SsrfSafeHttpClient):
        async def fetch_text(self, url: str, max_bytes: int = 2_097_152) -> str:
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            await asyncio.sleep(0.05)
            active -= 1
            return f"body for {url}"

    http_client = _ConcurrentHttpClient()
    searx = SearxngClient(
        base_url="http://127.0.0.1:8080",
        http_client=http_client,
        transport=httpx.MockTransport(searx_handler),
    )
    hits = await searx.search("concurrency", max_results=4, fetch_top_pages=2)
    assert len(hits) == 2
    assert max_active == 2
    first_pool = searx._client
    assert first_pool is not None
    await searx.search("concurrency", max_results=4, fetch_top_pages=0)
    assert searx._client is first_pool
    await searx.aclose()
    assert searx._client is None


async def test_ssrf_malformed_content_length_raises_and_searxng_skips() -> None:
    def bad_len_handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/search":
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "title": "Malformed",
                            "url": "https://docs.example/bad-len",
                            "content": "Snippet still intact",
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html", "Content-Length": "not-an-int"},
            text="<html><body><p>Body</p></body></html>",
        )

    transport = httpx.MockTransport(bad_len_handler)
    http_client = SsrfSafeHttpClient(transport=transport, resolver=lambda _: ["93.184.216.34"])
    with pytest.raises(SsrfBlockedError):
        await http_client.fetch_text("https://docs.example/bad-len")

    searx = SearxngClient(
        base_url="http://127.0.0.1:8080",
        http_client=http_client,
        transport=transport,
    )
    hits = await searx.search("malformed", max_results=2, fetch_top_pages=1)
    assert len(hits) == 1
    assert hits[0].page_text is None
    await searx.aclose()
