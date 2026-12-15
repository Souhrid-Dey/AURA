"""SSRF-hardened URL validator and bounded HTTP text fetcher."""

from __future__ import annotations

import ipaddress
import re
import socket
from collections.abc import Callable
from urllib.parse import urljoin, urlsplit

import httpx
import trafilatura

ResolverFn = Callable[[str], list[str]]
_WG0_NET = ipaddress.ip_network("10.100.0.0/24")
_TAG_STRIP_RE = re.compile(r"<[^>]+>")


class SsrfBlockedError(PermissionError):
    """Raised when a URL targets a non-public IP, unsafe scheme, or exceeds bounds."""


def _default_resolver(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SsrfBlockedError(f"DNS resolution failed for {host!r}") from exc
    ips = [str(info[4][0]).split("%", 1)[0] for info in infos if info[4]]
    if not ips:
        raise SsrfBlockedError(f"No IP addresses resolved for {host!r}")
    return ips


def _is_ip_public(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if isinstance(ip, ipaddress.IPv4Address) and ip in _WG0_NET:
        return False
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def validate_public_url(url: str, resolver: ResolverFn | None = None) -> str:
    """Validate that `url` uses http/https and resolves exclusively to public IPs."""
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise SsrfBlockedError(f"Blocked URL scheme or missing host: {url!r}")

    resolve_fn = resolver or _default_resolver
    host = parts.hostname
    try:
        ipaddress.ip_address(host)
        candidate_ips = [host]
    except ValueError:
        candidate_ips = resolve_fn(host)

    if not candidate_ips:
        raise SsrfBlockedError(f"Host {host!r} resolved to zero addresses.")
    for ip_str in candidate_ips:
        try:
            if not _is_ip_public(ip_str):
                raise SsrfBlockedError(f"Blocked non-public IP {ip_str!r} for host {host!r}")
        except ValueError as exc:
            raise SsrfBlockedError(f"Invalid resolved IP {ip_str!r}") from exc

    return url


class SsrfSafeHttpClient:
    """Async HTTP client enforcing SSRF IP checks on every hop and strict body limits."""

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: ResolverFn | None = None,
        connect_timeout: float = 5.0,
        read_timeout: float = 10.0,
        max_redirects: int = 3,
    ) -> None:
        self._transport = transport
        self._resolver = resolver
        self._timeout = httpx.Timeout(connect=connect_timeout, read=read_timeout, write=5.0, pool=5.0)
        self._max_redirects = max_redirects

    async def fetch_text(self, url: str, max_bytes: int = 2_097_152) -> str:
        """Fetch a public URL safely and extract clean readable text."""
        current_url = validate_public_url(url, resolver=self._resolver)
        async with httpx.AsyncClient(
            transport=self._transport,
            timeout=self._timeout,
            follow_redirects=False,
        ) as client:
            for _ in range(self._max_redirects + 1):
                async with client.stream(
                    "GET",
                    current_url,
                    headers={"User-Agent": "AURA-ResearchBot/1.0"},
                ) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        loc = resp.headers.get("Location")
                        if not loc:
                            raise SsrfBlockedError("Redirect missing Location header.")
                        next_url = urljoin(current_url, loc)
                        current_url = validate_public_url(next_url, resolver=self._resolver)
                        continue

                    resp.raise_for_status()
                    content_len = resp.headers.get("Content-Length")
                    if content_len and int(content_len) > max_bytes:
                        raise SsrfBlockedError(f"Content-Length exceeds {max_bytes} byte limit.")

                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in resp.aiter_bytes():
                        total += len(chunk)
                        if total > max_bytes:
                            raise SsrfBlockedError(f"Response body exceeded {max_bytes} byte limit.")
                        chunks.append(chunk)

                    raw_html = b"".join(chunks).decode("utf-8", errors="replace")
                    extracted = trafilatura.extract(
                        raw_html,
                        include_comments=False,
                        include_tables=True,
                    )
                    if extracted and extracted.strip():
                        return extracted.strip()
                    fallback = " ".join(_TAG_STRIP_RE.sub(" ", raw_html).split())
                    return fallback[:12000]

        raise SsrfBlockedError(f"Exceeded max redirects ({self._max_redirects}).")
