"""Per-device Bearer authentication and anti-CSWSH WebSocket origin guards."""

from __future__ import annotations

import hashlib
import hmac
import string

_HEX_CHARS = set(string.hexdigits.lower())


class AuthError(PermissionError):
    """Raised when device authentication or WebSocket origin validation fails."""


def hash_token(raw_token: str) -> str:
    """Return the lowercase SHA-256 hex digest of a raw device Bearer token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest().lower()


def parse_device_token_map(raw: str) -> dict[str, str]:
    """Parse comma-separated `device_id:sha256_hex` entries into a validated map."""
    mapping: dict[str, str] = {}
    for item in raw.split(","):
        entry = item.strip()
        if not entry:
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
