from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INFRA = ROOT / "infra"

_REAL_WG_KEY_RE = re.compile(r"(PrivateKey|PresharedKey)\s*=\s*[A-Za-z0-9+/]{42,44}=")
_IPV4_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


def _assert_no_secrets_or_real_ips(text: str, allowed_prefixes: tuple[str, ...] = ("10.100.0.", "127.0.0.", "169.254.169.")) -> None:
    assert not _REAL_WG_KEY_RE.search(text), "Found real WireGuard key material in template"
    for match in _IPV4_RE.finditer(text):
        ip = match.group(1)
        if not ip.startswith(allowed_prefixes) and ip not in {"0.0.0.0"}:
            raise AssertionError(f"Unexpected non-template IPv4 address found: {ip}")


def test_wireguard_mesh_and_ufw_templates() -> None:
    wg0 = (INFRA / "mesh" / "wg0.conf.template").read_text(encoding="utf-8")
    peer = (INFRA / "mesh" / "client-peer.conf.template").read_text(encoding="utf-8")
    readme = (INFRA / "mesh" / "README.md").read_text(encoding="utf-8")
    ufw = (INFRA / "firewall" / "setup_ufw.sh").read_text(encoding="utf-8")

    _assert_no_secrets_or_real_ips(wg0)
    _assert_no_secrets_or_real_ips(peer)
    _assert_no_secrets_or_real_ips(ufw)

    assert "10.100.0.1/24" in wg0
    assert "ListenPort = 51820" in wg0
    assert "MTU = 1280" in wg0
    assert wg0.count("PresharedKey = __") >= 2
    assert "10.100.0.2/32" in wg0
    assert "10.100.0.3/32" in wg0

    assert "PersistentKeepalive = 25" in peer
    assert "MTU = 1280" in peer
    assert "PresharedKey = __PEER_WG_PSK__" in peer
    assert "10.100.0.1/32" in peer
    assert ":51820" in peer

    assert "51820" in readme
    assert "Oracle" in readme

    assert "ufw default deny incoming" in ufw
    assert "ufw allow 51820/udp" in ufw
    assert "allow in on wg0" in ufw
    assert "8443" in ufw
    assert "22000" in ufw


def test_systemd_hardening_and_bootstrap_script() -> None:
    ollama_ov = (INFRA / "systemd" / "ollama.service.d" / "override.conf").read_text(encoding="utf-8")
    backend_svc = (INFRA / "systemd" / "aura-backend.service").read_text(encoding="utf-8")
    syncthing_svc = (INFRA / "systemd" / "syncthing@.service").read_text(encoding="utf-8")
    bootstrap = (INFRA / "scripts" / "bootstrap_vps.sh").read_text(encoding="utf-8")

    _assert_no_secrets_or_real_ips(ollama_ov)
    _assert_no_secrets_or_real_ips(backend_svc)
    _assert_no_secrets_or_real_ips(syncthing_svc)
    _assert_no_secrets_or_real_ips(bootstrap)

    assert "OLLAMA_HOST=127.0.0.1:11434" in ollama_ov
    assert "OLLAMA_NUM_THREADS=4" in ollama_ov
    assert "OLLAMA_MAX_LOADED_MODELS=2" in ollama_ov
    assert "OLLAMA_KV_CACHE_TYPE=q8_0" in ollama_ov
    assert "OLLAMA_FLASH_ATTENTION=1" in ollama_ov
    assert "MemoryHigh=19G" in ollama_ov
    assert "MemoryMax=21G" in ollama_ov

    assert "User=aura" in backend_svc
    assert "NoNewPrivileges=true" in backend_svc
    assert "ProtectSystem=strict" in backend_svc
    assert "PrivateTmp=true" in backend_svc
    assert "sys-subsystem-net-devices-wg0.device" in backend_svc
    assert "--ssl-keyfile" in backend_svc and "--ssl-certfile" in backend_svc

    assert "NoNewPrivileges=true" in syncthing_svc
    assert "ProtectSystem=strict" in syncthing_svc
    assert "PrivateTmp=true" in syncthing_svc
    assert "sys-subsystem-net-devices-wg0.device" in syncthing_svc

    assert "zram" in bootstrap
    assert "qwen3:4b" in bootstrap
    assert "deepseek-r1:14b" in bootstrap
    assert "/opt/aura/" in bootstrap


def test_searxng_digest_pinning_and_syncthing_isolation() -> None:
    compose = (INFRA / "search" / "docker-compose.yml").read_text(encoding="utf-8")
    searx_cfg = (INFRA / "search" / "settings.yml.template").read_text(encoding="utf-8")
    syncthing_xml = (INFRA / "syncthing" / "config.xml.template").read_text(encoding="utf-8")

    _assert_no_secrets_or_real_ips(compose)
    _assert_no_secrets_or_real_ips(searx_cfg)
    _assert_no_secrets_or_real_ips(syncthing_xml)

    # Immutable @sha256 pinning, zero Watchtower, zero docker.sock
    assert "searxng/searxng@sha256:" in compose
    assert "valkey/valkey@sha256:" in compose
    assert ":latest" not in compose
    assert "watchtower" not in compose.lower()
    assert "docker.sock" not in compose
    assert "127.0.0.1:8080:8080" in compose
    assert "cap_drop:" in compose and "- ALL" in compose
    assert "no-new-privileges:true" in compose
    assert "mem_limit: 512m" in compose
    assert "mem_limit: 64m" in compose
    assert '"--save", ""' in compose and '"--appendonly", "no"' in compose

    assert "safe_search: 0" in searx_cfg
    assert "- html" in searx_cfg and "- json" in searx_cfg
    assert "__SEARXNG_SECRET_KEY__" in searx_cfg

    # Syncthing wg0-only & zero global relays/discovery
    assert "<globalAnnounceEnabled>false</globalAnnounceEnabled>" in syncthing_xml
    assert "<localAnnounceEnabled>false</localAnnounceEnabled>" in syncthing_xml
    assert "<relaysEnabled>false</relaysEnabled>" in syncthing_xml
    assert "<natEnabled>false</natEnabled>" in syncthing_xml
    assert "<listenAddress>tcp://10.100.0.1:22000</listenAddress>" in syncthing_xml
    assert "<address>127.0.0.1:8384</address>" in syncthing_xml
    assert 'fsWatcherDelayS="5"' in syncthing_xml
    assert 'rescanIntervalS="3600"' in syncthing_xml
    assert "/opt/aura/vault" in syncthing_xml


def test_age_backup_script_and_timer() -> None:
    backup_sh = (INFRA / "backup" / "aura-backup.sh").read_text(encoding="utf-8")
    backup_svc = (INFRA / "backup" / "aura-backup.service").read_text(encoding="utf-8")
    backup_timer = (INFRA / "backup" / "aura-backup.timer").read_text(encoding="utf-8")

    _assert_no_secrets_or_real_ips(backup_sh)
    _assert_no_secrets_or_real_ips(backup_svc)
    _assert_no_secrets_or_real_ips(backup_timer)

    # Never copy live unquiesced SQLite/SQLCipher DB files directly
    assert "aura_core backup --dest" in backup_sh
    assert not re.search(r"\bcp\b[^\n]*aura\.db", backup_sh)
    # Asymmetric public-key encryption only (no private decryption key or symmetric passphrase on VPS)
    assert "age -R /opt/aura/backup_recipients.txt" in backup_sh
    assert "AGE-SECRET-KEY-" not in backup_sh
    assert "find " in backup_sh and "-mtime +7" in backup_sh

    assert "OnCalendar=daily" in backup_timer
    assert "Persistent=true" in backup_timer
    assert "NoNewPrivileges=true" in backup_svc


def test_audit_vps_script_and_runbook() -> None:
    audit_sh = (ROOT / "scripts" / "audit_vps.sh").read_text(encoding="utf-8")
    runbook = (INFRA / "RUNBOOK.md").read_text(encoding="utf-8")

    _assert_no_secrets_or_real_ips(audit_sh)
    _assert_no_secrets_or_real_ips(runbook)

    # 1. ss -tulnp listener allowlist (zero public 0.0.0.0/:: backend/DB/LLM)
    assert "ss -tulnp" in audit_sh
    assert "127.0.0.1:11434" in audit_sh
    assert "127.0.0.1:8080" in audit_sh
    assert "127.0.0.1:8384" in audit_sh
    assert "10.100.0.1:8443" in audit_sh

    # 2. CSWSH origin rejection & unauthenticated 401 probe
    assert "Origin: https://evil.example" in audit_sh
    assert "401" in audit_sh and "403" in audit_sh

    # 3. SSRF regression probe, 0600 key permissions, non-root UID check, RAM headroom
    assert "test_ssrf_and_search.py" in audit_sh
    assert "600" in audit_sh
    assert "wg0.conf" in audit_sh
    assert "free -m" in audit_sh

    # Runbook completeness
    assert "bootstrap_vps.sh" in runbook
    assert "setup_ufw.sh" in runbook
    assert "audit_vps.sh" in runbook
    assert "split-per-abi" in runbook
    assert "10.100.0.1:8443" in runbook


def test_configure_vps_script_and_release_workflow() -> None:
    cfg_sh = (INFRA / "scripts" / "configure_vps.sh").read_text(encoding="utf-8")
    _assert_no_secrets_or_real_ips(cfg_sh)

    assert "#!/usr/bin/env bash" in cfg_sh
    assert "set -euo pipefail" in cfg_sh
    assert "wg0.conf" in cfg_sh
    assert "openssl" in cfg_sh
    assert "server_url" in cfg_sh
    assert "device_token" in cfg_sh
    assert "ca_pem" in cfg_sh
    assert "chmod 600" in cfg_sh or "0600" in cfg_sh

    rel_yml = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "flutter build windows --release" in rel_yml
    assert "flutter build apk --release --split-per-abi" in rel_yml
    assert "SHA256SUMS.txt" in rel_yml
    assert "softprops/action-gh-release" in rel_yml

    manifest = (
        ROOT / "client" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    ).read_text(encoding="utf-8")
    assert 'android:label="AURA"' in manifest
