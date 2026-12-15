"""Local SearXNG metasearch client with unfiltered search and SSRF-safe page fetching."""

from __future__ import annotations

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

    async def search(
        self,
        query: str,
        max_results: int = 4,
        fetch_top_pages: int = 2,
    ) -> list[WebSearchHit]:
        """Query SearXNG JSON API and safely fetch clean text for top hits."""
        if not query.strip() or max_results <= 0:
            return []

        async with httpx.AsyncClient(transport=self._transport, timeout=self._timeout) as client:
            resp = await client.get(
                f"{self._base_url}/search",
                params={"q": query, "format": "json", "safesearch": "0"},
            )
            resp.raise_for_status()
            data = resp.json()

        raw_results = data.get("results", [])[:max_results]
        hits: list[WebSearchHit] = []
        fetched = 0
        for item in raw_results:
            url = str(item.get("url", "")).strip()
            title = str(item.get("title", "")).strip()
            snippet = str(item.get("content", "")).strip()
            page_text: str | None = None
            if url and fetched < fetch_top_pages:
                try:
                    page_text = await self._http_client.fetch_text(url)
                    fetched += 1
                except (SsrfBlockedError, httpx.HTTPError):
                    page_text = None
            hits.append(
                WebSearchHit(title=title, url=url, snippet=snippet, page_text=page_text)
            )
        return hits
