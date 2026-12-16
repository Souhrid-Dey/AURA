"""Fail-closed configuration and network-binding validation for AURA."""

from __future__ import annotations

import ipaddress
import json
from pathlib import Path

from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

WG0_NETWORK = ipaddress.ip_network("10.100.0.0/24")


class ConfigSecurityError(ValueError):
    """Raised when configuration violates AURA's fail-closed security invariants."""


def validate_bind_host(
    host: str,
    allow_insecure_localhost: bool,
    wg_cidr: str = "10.100.0.0/24",
) -> str:
    """Validate that the bind IP is strictly loopback or inside the configured WireGuard CIDR."""
    try:
        ip = ipaddress.ip_address(host.strip())
    except ValueError as exc:
        raise ConfigSecurityError(f"Invalid bind host IP: {host!r}") from exc

    try:
        wg_network = ipaddress.ip_network(wg_cidr.strip(), strict=False)
    except ValueError as exc:
        raise ConfigSecurityError(f"Invalid AURA_WG_CIDR network: {wg_cidr!r}") from exc

    if wg_network.is_global:
        raise ConfigSecurityError(f"Public AURA_WG_CIDR {wg_cidr!r} is forbidden.")

    if ip.is_unspecified:
        raise ConfigSecurityError(f"Wildcard bind host {host!r} is forbidden.")

    is_loopback = ip.is_loopback
    is_wg0 = ip in wg_network

    if not (is_loopback or is_wg0):
        raise ConfigSecurityError(
            f"Bind host {host!r} is outside loopback and wg0 ({wg_network})."
        )

    if allow_insecure_localhost and not is_loopback:
        raise ConfigSecurityError(
            "AURA_ALLOW_INSECURE_LOCALHOST=true is only permitted for loopback bindings."
        )

    return str(ip)


class AuraSettings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(extra="ignore", case_sensitive=False)

    aura_data_dir: Path
    aura_bind_host: str = "127.0.0.1"
    aura_port: int = 8443
    aura_wg_cidr: str = "10.100.0.0/24"
    aura_allow_insecure_localhost: bool = False

    aura_tls_cert: Path | None = None
    aura_tls_key: Path | None = None
    aura_tls_client_ca: Path | None = None

    aura_db_key: str = ""
    aura_dev_allow_plaintext_db: bool = False
    aura_device_tokens_sha256: str = ""
    aura_device_tokens_file: Path | None = None

    ollama_base_url: str = "http://127.0.0.1:11434"
    fast_model: str = "qwen3:4b"
    deep_model: str = "deepseek-r1:14b"
    ollama_fast_keep_alive: str = "-1"
    ollama_deep_keep_alive: str = "30m"
    ollama_num_ctx: int = Field(default=4096, ge=1024, le=32768)
    rag_top_k: int = Field(default=4, ge=1, le=12)
    rag_min_score: float = Field(default=0.25, ge=0.0, le=1.0)
    memory_top_k: int = Field(default=4, ge=0, le=10)
    search_max_results: int = Field(default=4, ge=1, le=10)
    search_fetch_top_pages: int = Field(default=2, ge=0, le=5)
    auto_deep_word_threshold: int = Field(default=65, ge=10, le=300)
    searxng_base_url: str = "http://127.0.0.1:8080"
    fastembed_model: str = "BAAI/bge-small-en-v1.5"

    _ALLOWED_USER_OVERRIDE_KEYS = frozenset(
        {
            "fast_model",
            "deep_model",
            "ollama_fast_keep_alive",
            "ollama_deep_keep_alive",
            "ollama_num_ctx",
            "rag_top_k",
            "rag_min_score",
            "memory_top_k",
            "search_max_results",
            "search_fetch_top_pages",
            "auto_deep_word_threshold",
        }
    )

    def _apply_external_user_overrides(self) -> None:
        cfg_file = self.aura_data_dir / "user_config.json"
        if not cfg_file.is_file():
            return
        raw = json.loads(cfg_file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return
        safe_updates = {k: v for k, v in raw.items() if k in self._ALLOWED_USER_OVERRIDE_KEYS}
        if safe_updates:
            validated = _UserConfigOverrides.model_validate(safe_updates)
            for key in safe_updates:
                val = getattr(validated, key)
                if val is not None:
                    setattr(self, key, val)

    @model_validator(mode="after")
    def _validate_security_invariants(self) -> AuraSettings:
        self._apply_external_user_overrides()
        self.aura_bind_host = validate_bind_host(
            self.aura_bind_host,
            allow_insecure_localhost=self.aura_allow_insecure_localhost,
            wg_cidr=self.aura_wg_cidr,
        )
        if not self.aura_allow_insecure_localhost and (
            not self.aura_tls_cert or not self.aura_tls_key
        ):
            raise ConfigSecurityError(
                "TLS cert and key are required unless AURA_ALLOW_INSECURE_LOCALHOST=true."
            )
        if not self.aura_dev_allow_plaintext_db and len(self.aura_db_key.strip()) < 16:
            raise ConfigSecurityError(
                "AURA_DB_KEY must be at least 16 characters unless AURA_DEV_ALLOW_PLAINTEXT_DB=true."
            )
        if not self.aura_device_tokens_sha256.strip() and not (
            self.aura_device_tokens_file and self.aura_device_tokens_file.is_file()
        ):
            raise ConfigSecurityError(
                "AURA_DEVICE_TOKENS_SHA256 or AURA_DEVICE_TOKENS_FILE must contain at least one device."
            )
        return self

    @property
    def vault_dir(self) -> Path:
        return self.aura_data_dir / "vault"

    @property
    def db_path(self) -> Path:
        return self.aura_data_dir / "data" / "aura.db"

    @property
    def lancedb_dir(self) -> Path:
        return self.aura_data_dir / "data" / "lancedb"


def load_settings() -> AuraSettings:
    """Load and validate AURA settings from the active environment."""
    return AuraSettings()


class _UserConfigOverrides(BaseModel):
    """Schema-checked external UX overrides isolated from security settings."""

    fast_model: str | None = None
    deep_model: str | None = None
    ollama_fast_keep_alive: str | None = None
    ollama_deep_keep_alive: str | None = None
    ollama_num_ctx: int | None = Field(default=None, ge=1024, le=32768)
    rag_top_k: int | None = Field(default=None, ge=1, le=12)
    rag_min_score: float | None = Field(default=None, ge=0.0, le=1.0)
    memory_top_k: int | None = Field(default=None, ge=0, le=10)
    search_max_results: int | None = Field(default=None, ge=1, le=10)
    search_fetch_top_pages: int | None = Field(default=None, ge=0, le=5)
    auto_deep_word_threshold: int | None = Field(default=None, ge=10, le=300)
