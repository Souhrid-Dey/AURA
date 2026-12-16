import subprocess
from pathlib import Path

FORBIDDEN_UNIGNORED = [
    ".env",
    ".env.prod",
    "wg0.conf",
    "device.key",
    "ca-key.pem",
    "aura.db",
    "aura.sqlite3",
    "vault.lance",
    "model_quantized.onnx",
    "qwen3.gguf",
    "note.sync-conflict-20261215",
    "desktop.ini",
    "runtime.log",
    "AGENTS.md",
    "LOGS.md",
    "MEMORY.md",
    "scratch.md",
    "docs/superpowers/internal.md",
]


def test_sensitive_patterns_are_gitignored() -> None:
    for sample in FORBIDDEN_UNIGNORED:
        res = subprocess.run(["git", "check-ignore", "-q", sample], check=False)
        assert res.returncode == 0, f"{sample} is NOT gitignored!"


def test_gitattributes_enforces_lf() -> None:
    attrs = Path(".gitattributes").read_text(encoding="utf-8")
    for ext in ("*.sh", "*.py", "*.service", "*.timer", "*.yml", "*.toml"):
        assert f"{ext} text eol=lf" in attrs


REQUIRED_ENV_KEYS = {
    "AURA_DATA_DIR",
    "AURA_BIND_HOST",
    "AURA_PORT",
    "AURA_ALLOW_INSECURE_LOCALHOST",
    "AURA_DB_KEY",
    "AURA_DEVICE_TOKENS_SHA256",
    "AURA_TLS_CERT",
    "AURA_TLS_KEY",
    "OLLAMA_BASE_URL",
    "FAST_MODEL",
    "DEEP_MODEL",
    "SEARXNG_BASE_URL",
}


def test_env_example_complete_and_sanitized() -> None:
    lines = Path(".env.example").read_text(encoding="utf-8").splitlines()
    found = {
        ln.split("=", 1)[0].strip()
        for ln in lines
        if ln and not ln.startswith("#") and "=" in ln
    }
    assert REQUIRED_ENV_KEYS.issubset(found)
    content = "\n".join(lines)
    assert "CHANGE_ME" in content
    assert "192.168." not in content and "100." not in content
