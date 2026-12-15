import pytest

from aura_core.config.settings import ConfigSecurityError, validate_bind_host


def test_allows_loopback_and_wg0_subnet() -> None:
    assert validate_bind_host("127.0.0.1", allow_insecure_localhost=True) == "127.0.0.1"
    assert validate_bind_host("::1", allow_insecure_localhost=False) == "::1"
    assert validate_bind_host("10.100.0.1", allow_insecure_localhost=False) == "10.100.0.1"


def test_rejects_public_or_insecure_nonloopback_bind() -> None:
    with pytest.raises(ConfigSecurityError):
        validate_bind_host("0.0.0.0", allow_insecure_localhost=False)
    with pytest.raises(ConfigSecurityError):
        validate_bind_host("192.168.1.50", allow_insecure_localhost=False)
    with pytest.raises(ConfigSecurityError):
        validate_bind_host("10.100.0.1", allow_insecure_localhost=True)
    with pytest.raises(ConfigSecurityError):
        validate_bind_host("not-an-ip", allow_insecure_localhost=False)


def test_user_config_json_overrides_ux_without_weakening_security(tmp_path) -> None:
    import json

    from aura_core.config.settings import AuraSettings

    data_dir = tmp_path / "aura_ext"
    data_dir.mkdir()
    (data_dir / "user_config.json").write_text(
        json.dumps(
            {
                "fast_model": "qwen3:1.7b",
                "rag_top_k": 6,
                "memory_top_k": 5,
                "ollama_num_ctx": 8192,
                "auto_deep_word_threshold": 40,
                "aura_bind_host": "0.0.0.0",
                "aura_dev_allow_plaintext_db": True,
            }
        ),
        encoding="utf-8",
    )

    cfg = AuraSettings(
        aura_data_dir=data_dir,
        aura_bind_host="127.0.0.1",
        aura_allow_insecure_localhost=True,
        aura_db_key="unit-test-only-dummy-key-aaaa",
        aura_device_tokens_sha256="win:abcd",
    )
    assert cfg.fast_model == "qwen3:1.7b"
    assert cfg.rag_top_k == 6
    assert cfg.memory_top_k == 5
    assert cfg.ollama_num_ctx == 8192
    assert cfg.auto_deep_word_threshold == 40
    # Security invariants must ignore JSON override attempts
    assert cfg.aura_bind_host == "127.0.0.1"
    assert cfg.aura_dev_allow_plaintext_db is False
