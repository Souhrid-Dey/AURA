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


def test_token_registry_reloads_and_rate_limiter_blocks_bruteforce(tmp_path) -> None:
    from aura_core.security.auth import AuthRateLimiter, TokenRegistry

    token_file = tmp_path / "device_tokens.txt"
    t1 = hash_token("tok-initial")
    t2 = hash_token("tok-rotated")
    token_file.write_text(f"phone:{t1}\n", encoding="utf-8")

    registry = TokenRegistry(initial_raw=f"phone:{t1}", token_file=token_file)
    assert verify_bearer_token("Bearer tok-initial", registry.hashes) == "phone"

    # Rotate / revoke via external file reload
    token_file.write_text(f"phone:{t2}\n", encoding="utf-8")
    registry.reload()
    with pytest.raises(AuthError):
        verify_bearer_token("Bearer tok-initial", registry.hashes)
    assert verify_bearer_token("Bearer tok-rotated", registry.hashes) == "phone"

    limiter = AuthRateLimiter(max_failures=3, window_sec=60.0)
    assert limiter.is_blocked("10.100.0.3") is False
    for _ in range(3):
        limiter.record_failure("10.100.0.3")
    assert limiter.is_blocked("10.100.0.3") is True
    limiter.reset("10.100.0.3")
    assert limiter.is_blocked("10.100.0.3") is False


def test_token_registry_reload_if_changed_and_rate_limiter_isolation(tmp_path) -> None:
    import os

    from aura_core.security.auth import AuthRateLimiter, TokenRegistry

    token_file = tmp_path / "device_tokens.txt"
    t1 = hash_token("tok-alpha")
    t2 = hash_token("tok-beta")
    token_file.write_text(f"win:{t1}\n", encoding="utf-8")

    registry = TokenRegistry(initial_raw="", token_file=token_file)
    assert registry.reload_if_changed() is False

    old_stat = token_file.stat()
    token_file.write_text(f"win:{t2}\n", encoding="utf-8")
    os.utime(token_file, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns + 5_000_000))
    assert registry.reload_if_changed() is True
    assert verify_bearer_token("Bearer tok-beta", registry.hashes) == "win"

    # Rate limiter isolates distinct token prefixes behind shared IP/NAT and bounds memory
    limiter = AuthRateLimiter(max_failures=2, window_sec=60.0, max_tracked=4)
    key_bad = AuthRateLimiter.make_key("127.0.0.1", "Bearer badtoken111")
    key_good = AuthRateLimiter.make_key("127.0.0.1", "Bearer goodtoken222")
    limiter.record_failure(key_bad)
    limiter.record_failure(key_bad)
    assert limiter.is_blocked(key_bad) is True
    assert limiter.is_blocked(key_good) is False

    for i in range(10):
        limiter.record_failure(f"10.0.0.{i}:tok")
    assert limiter.tracked_count <= 4
