import pytest

from aura_core.security.auth import (
    AuthError,
    hash_token,
    parse_device_token_map,
    validate_ws_origin,
    verify_bearer_token,
)


def test_constant_time_token_auth() -> None:
    allowed = {"win-pc": hash_token("secret-token-abc")}
    assert verify_bearer_token("Bearer secret-token-abc", allowed) == "win-pc"
    with pytest.raises(AuthError):
        verify_bearer_token("Bearer wrong-token", allowed)
    with pytest.raises(AuthError):
        verify_bearer_token("Basic secret-token-abc", allowed)
    with pytest.raises(AuthError):
        verify_bearer_token(None, allowed)


def test_parse_device_token_map() -> None:
    h1 = hash_token("tok-1")
    h2 = hash_token("tok-2")
    parsed = parse_device_token_map(f"win:{h1}, android:{h2}")
    assert parsed == {"win": h1, "android": h2}
    with pytest.raises(AuthError):
        parse_device_token_map("win:not-a-valid-sha256-hex")


def test_ws_origin_blocked() -> None:
    validate_ws_origin(None)
    validate_ws_origin("")
    with pytest.raises(AuthError):
        validate_ws_origin("https://evil.example")
    with pytest.raises(AuthError):
        validate_ws_origin("http://localhost:3000")
