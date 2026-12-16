#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: bootstrap_vps.sh must run as root." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates curl gnupg jq age sqlite3 sqlcipher wireguard-tools ufw \
  python3 python3-venv python3-pip syncthing docker.io docker-compose-plugin \
  systemd-zram-generator openssl

# Configure compressed zram swap to protect sshd/wg0 against OOM spikes
cat >/etc/systemd/zram-generator.conf <<'EOF'
[zram0]
zram-size = ram / 4
compression-algorithm = zstd
swap-priority = 100
EOF
systemctl daemon-reload
systemctl restart systemd-zram-setup@zram0 || true

# Dedicated non-root system accounts
if ! id -u aura >/dev/null 2>&1; then
  useradd --system --home-dir /opt/aura --shell /usr/sbin/nologin aura
fi
if ! id -u syncthing >/dev/null 2>&1; then
  useradd --system --home-dir /var/lib/syncthing --create-home --shell /usr/sbin/nologin syncthing
fi
usermod -aG aura syncthing

# External state hierarchy cleanly separated from any git repo
install -d -m 0750 -o aura -g aura \
  /opt/aura /opt/aura/data /opt/aura/data/lancedb \
  /opt/aura/models /opt/aura/certs /opt/aura/backups /opt/aura/scripts
install -d -m 2770 -o aura -g aura /opt/aura/vault /opt/aura/vault/inbox
install -d -m 0750 -o syncthing -g aura /var/lib/syncthing/.config/syncthing

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

# Install Ollama if not present, then apply ARM64 Preset C override
if ! command -v ollama >/dev/null 2>&1; then
  install_tmp="$(mktemp)"
  curl -fsSL https://ollama.com/install.sh -o "${install_tmp}"
  if [[ ! -s "${install_tmp}" ]]; then
    echo "ERROR: Failed to download Ollama installer." >&2
    rm -f "${install_tmp}"
    exit 1
  fi
  sh "${install_tmp}"
  rm -f "${install_tmp}"
fi
install -d -m 0755 /etc/systemd/system/ollama.service.d
if [[ -f "${REPO_ROOT}/infra/systemd/ollama.service.d/override.conf" ]]; then
  install -m 0644 "${REPO_ROOT}/infra/systemd/ollama.service.d/override.conf" /etc/systemd/system/ollama.service.d/override.conf
fi
systemctl daemon-reload
systemctl enable --now ollama

# Pre-pull Preset C models (`qwen3:4b` fast + `deepseek-r1:14b` deep)
ollama pull qwen3:4b
ollama pull deepseek-r1:14b

echo "Bootstrap complete. Next: populate /opt/aura/.env, certs, wg0.conf, and SearXNG compose."
