"""SSRF-hardened URL validator and DNS-pinned bounded HTTP text fetcher."""

from __future__ import annotations

import ipaddress
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
import trafilatura

ResolverFn = Callable[[str], list[str]]
_WG0_NET = ipaddress.ip_network("10.100.0.0/24")
_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_ALLOWED_TEXT_MIME_PREFIXES = ("text/", "application/xhtml+xml", "application/xml", "application/json")


class SsrfBlockedError(PermissionError):
    """Raised when a URL targets a non-public IP, unsafe scheme, or exceeds bounds."""


@dataclass(slots=True)
class PinnedTarget:
    """Validated public destination pinned to a single resolved global IP."""

    original_url: str
    connect_url: str
    host_header: str
    sni_hostname: str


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


def resolve_pinned_url(url: str, resolver: ResolverFn | None = None) -> PinnedTarget:
    """Validate `url` once and return an IP-pinned connect target to stop DNS rebinding."""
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

    pinned_ip = candidate_ips[0].split("%", 1)[0]
    ip_obj = ipaddress.ip_address(pinned_ip)
    formatted_ip = f"[{pinned_ip}]" if isinstance(ip_obj, ipaddress.IPv6Address) else pinned_ip
    host_netloc = f"{formatted_ip}:{parts.port}" if parts.port else formatted_ip
    orig_host_hdr = f"{host}:{parts.port}" if parts.port else host
    connect_url = urlunsplit((parts.scheme, host_netloc, parts.path, parts.query, parts.fragment))

    return PinnedTarget(
        original_url=url,
        connect_url=connect_url,
        host_header=orig_host_hdr,
        sni_hostname=host,
    )


def validate_public_url(url: str, resolver: ResolverFn | None = None) -> str:
    """Validate that `url` uses http/https and resolves exclusively to public IPs."""
    return resolve_pinned_url(url, resolver=resolver).original_url


def _is_text_mime(content_type: str | None) -> bool:
    if not content_type:
        return True
    mime = content_type.split(";", 1)[0].strip().lower()
    if not mime:
        return True
    return mime.startswith(_ALLOWED_TEXT_MIME_PREFIXES)


class SsrfSafeHttpClient:
    """Async HTTP client enforcing DNS-pinned SSRF checks on every hop and strict body limits."""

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
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                transport=self._transport,
                timeout=self._timeout,
                follow_redirects=False,
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return self._client

    async def aclose(self) -> None:
        """Close the pooled HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def fetch_text(self, url: str, max_bytes: int = 2_097_152) -> str:
        """Fetch a public URL safely via pinned IP resolution and extract clean text."""
        target = resolve_pinned_url(url, resolver=self._resolver)
        client = self._get_client()
        for _ in range(self._max_redirects + 1):
            request_url = (
                target.connect_url if self._transport is None else target.original_url
            )
            async with client.stream(
                "GET",
                request_url,
                headers={"User-Agent": "AURA-ResearchBot/1.0", "Host": target.host_header},
                extensions={"sni_hostname": target.sni_hostname},
            ) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("Location")
                    if not loc:
                        raise SsrfBlockedError("Redirect missing Location header.")
                    next_url = urljoin(target.original_url, loc)
                    target = resolve_pinned_url(next_url, resolver=self._resolver)
                    continue

                resp.raise_for_status()
                ctype = resp.headers.get("Content-Type")
                if not _is_text_mime(ctype):
                    raise SsrfBlockedError(f"Blocked non-text content type: {ctype!r}")

                content_len = resp.headers.get("Content-Length")
                if content_len is not None:
                    try:
                        parsed_len = int(content_len.strip())
                    except ValueError as exc:
                        raise SsrfBlockedError("Malformed Content-Length header.") from exc
                    if parsed_len < 0 or parsed_len > max_bytes:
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
