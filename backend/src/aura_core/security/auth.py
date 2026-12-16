"""Per-device Bearer authentication, hot-reload registry, rate limiting, and anti-CSWSH."""

from __future__ import annotations

import hashlib
import hmac
import string
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

_HEX_CHARS = set(string.hexdigits.lower())


class AuthError(PermissionError):
    """Raised when device authentication or WebSocket origin validation fails."""


def hash_token(raw_token: str) -> str:
    """Return the lowercase SHA-256 hex digest of a raw device Bearer token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest().lower()


def parse_device_token_map(raw: str) -> dict[str, str]:
    """Parse comma-separated or newline-separated `device_id:sha256_hex` entries."""
    mapping: dict[str, str] = {}
    normalized = raw.replace("\n", ",")
    for item in normalized.split(","):
        entry = item.strip()
        if not entry or entry.startswith("#"):
            continue
        if ":" not in entry:
            raise AuthError("Malformed device token mapping entry.")
        device_id, digest = entry.split(":", 1)
        device_id = device_id.strip()
        digest = digest.strip().lower()
        if not device_id or len(digest) != 64 or not set(digest).issubset(_HEX_CHARS):
            raise AuthError(f"Invalid SHA-256 digest for device {device_id!r}.")
        mapping[device_id] = digest
    if not mapping:
        raise AuthError("No valid device tokens configured.")
    return mapping


class TokenRegistry:
    """Thread-safe device token hash map supporting instant hot-reload from disk."""

    def __init__(self, initial_raw: str = "", token_file: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._initial_raw = initial_raw
        self._token_file = token_file
        self._hashes: dict[str, str] = {}
        self._last_mtime_ns: int | None = None
        self.reload()

    def reload(self) -> dict[str, str]:
        with self._lock:
            raw = self._initial_raw
            if self._token_file is not None and self._token_file.is_file():
                self._last_mtime_ns = self._token_file.stat().st_mtime_ns
                file_raw = self._token_file.read_text(encoding="utf-8")
                if file_raw.strip():
                    raw = file_raw
            else:
                self._last_mtime_ns = None
            self._hashes = parse_device_token_map(raw)
            return dict(self._hashes)

    def reload_if_changed(self) -> bool:
        """Reload token hashes when the watched token file modification timestamp changes."""
        if self._token_file is None:
            return False
        with self._lock:
            if not self._token_file.is_file():
                if self._last_mtime_ns is not None:
                    self.reload()
                    return True
                return False
            mtime_ns = self._token_file.stat().st_mtime_ns
            if self._last_mtime_ns != mtime_ns:
                self.reload()
                return True
            return False

    @property
    def hashes(self) -> dict[str, str]:
        with self._lock:
            return dict(self._hashes)


class AuthRateLimiter:
    """Sliding-window brute-force limiter tracking repeated failed Bearer attempts."""

    def __init__(
        self,
        max_failures: int = 8,
        window_sec: float = 60.0,
        max_tracked: int = 2048,
    ) -> None:
        self._max_failures = max_failures
        self._window_sec = window_sec
        self._max_tracked = max(1, max_tracked)
        self._lock = threading.Lock()
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def make_key(client_ip: str, auth_header: str | None) -> str:
        """Scope failure buckets per IP + token prefix to avoid NAT/localhost collateral lockouts."""
        prefix = "none"
        if auth_header:
            parts = auth_header.strip().split(" ", 1)
            raw_tok = parts[1].strip() if len(parts) == 2 else auth_header.strip()
            if raw_tok:
                prefix = hashlib.sha256(raw_tok[:8].encode("utf-8")).hexdigest()[:8]
        return f"{client_ip}:{prefix}"

    @property
    def tracked_count(self) -> int:
        with self._lock:
            return len(self._failures)

    def _prune(self, dq: deque[float], now: float) -> None:
        cutoff = now - self._window_sec
        while dq and dq[0] < cutoff:
            dq.popleft()

    def _evict_stale(self, now: float) -> None:
        expired = [k for k, dq in self._failures.items() if not dq or dq[-1] < now - self._window_sec]
        for k in expired:
            del self._failures[k]
        while len(self._failures) >= self._max_tracked:
            oldest = next(iter(self._failures))
            del self._failures[oldest]

    def is_blocked(self, client_id: str) -> bool:
        now = time.monotonic()
        with self._lock:
            dq = self._failures.get(client_id)
            if dq is None:
                return False
            self._prune(dq, now)
            if not dq:
                del self._failures[client_id]
                return False
            return len(dq) >= self._max_failures

    def record_failure(self, client_id: str) -> None:
        now = time.monotonic()
        with self._lock:
            if client_id not in self._failures and len(self._failures) >= self._max_tracked:
                self._evict_stale(now)
            dq = self._failures[client_id]
            self._prune(dq, now)
            dq.append(now)

    def reset(self, client_id: str) -> None:
        with self._lock:
            self._failures.pop(client_id, None)


def verify_bearer_token(auth_header: str | None, allowed_hashes: dict[str, str]) -> str:
    """Verify an HTTP/WebSocket Authorization Bearer header in constant time."""
    if not auth_header or not allowed_hashes:
        raise AuthError("Missing Authorization header.")
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AuthError("Invalid Bearer authorization scheme.")

    candidate_digest = hash_token(parts[1].strip())
    matched_device: str | None = None
    for device_id, expected_digest in allowed_hashes.items():
        if hmac.compare_digest(candidate_digest, expected_digest.lower()):
            matched_device = device_id

    if matched_device is None:
        raise AuthError("Invalid device token.")
    return matched_device


def validate_ws_origin(origin_header: str | None) -> None:
    """Reject browser-originated WebSocket handshakes to prevent CSWSH."""
    if origin_header is not None and origin_header.strip() != "":
        raise AuthError("Browser-originated WebSocket connections are forbidden.")
