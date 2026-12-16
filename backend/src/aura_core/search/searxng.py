"""Local SearXNG metasearch client with unfiltered search and SSRF-safe page fetching."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import httpx

from aura_core.security.ssrf import SsrfBlockedError, SsrfSafeHttpClient


@dataclass(slots=True)
class WebSearchHit:
    """Single metasearch result with optional SSRF-validated article text."""

    title: str
    url: str
    snippet: str
    page_text: str | None = None


class SearxngClient:
    """Client querying local loopback SearXNG JSON API with safesearch=0."""

    def __init__(
        self,
        base_url: str,
        http_client: SsrfSafeHttpClient,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 8.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._http_client = http_client
        self._transport = transport
        self._timeout = timeout
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                transport=self._transport,
                timeout=self._timeout,
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            )
        return self._client

    async def aclose(self) -> None:
        """Close the pooled SearXNG HTTP client and underlying SSRF-safe client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
        await self._http_client.aclose()

    async def _fetch_page_safe(self, url: str) -> str | None:
        try:
            return await self._http_client.fetch_text(url)
        except (SsrfBlockedError, httpx.HTTPError, ValueError):
            return None

    async def search(
        self,
        query: str,
        max_results: int = 4,
        fetch_top_pages: int = 2,
    ) -> list[WebSearchHit]:
        """Query SearXNG JSON API and safely fetch clean text for top hits concurrently."""
        if not query.strip() or max_results <= 0:
            return []

        client = self._get_client()
        resp = await client.get(
            f"{self._base_url}/search",
            params={"q": query, "format": "json", "safesearch": "0"},
        )
        resp.raise_for_status()
        data = resp.json()

        raw_results = data.get("results", [])[:max_results]
        parsed: list[tuple[str, str, str]] = []
        fetch_indices: list[int] = []
        for idx, item in enumerate(raw_results):
            url = str(item.get("url", "")).strip()
            title = str(item.get("title", "")).strip()
            snippet = str(item.get("content", "")).strip()
            parsed.append((title, url, snippet))
            if url and len(fetch_indices) < fetch_top_pages:
                fetch_indices.append(idx)

        fetched_texts: dict[int, str | None] = {}
        if fetch_indices:
            results = await asyncio.gather(
                *(self._fetch_page_safe(parsed[i][1]) for i in fetch_indices)
            )
            fetched_texts = dict(zip(fetch_indices, results, strict=True))

        return [
            WebSearchHit(
                title=title,
                url=url,
                snippet=snippet,
                page_text=fetched_texts.get(idx),
            )
            for idx, (title, url, snippet) in enumerate(parsed)
        ]
