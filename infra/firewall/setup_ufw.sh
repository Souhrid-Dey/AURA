#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: setup_ufw.sh must run as root." >&2
  exit 1
fi

# Baseline fail-closed policy
ufw --force reset
ufw default deny incoming
ufw default allow outgoing

# Public surface: rate-limited SSH + WireGuard UDP only
ufw limit 22/tcp comment 'SSH rate-limited admin'
ufw allow 51820/udp comment 'AURA WireGuard wg0'

# Private wg0 tunnel surface only (10.100.0.1)
# Note: Ollama (11434), SearXNG (8080), and Syncthing GUI (8384) remain strictly 127.0.0.1
ufw allow in on wg0 to 10.100.0.1 port 8443 proto tcp comment 'AURA FastAPI WSS/REST over wg0'
ufw allow in on wg0 to 10.100.0.1 port 22000 proto tcp comment 'Syncthing sync TCP over wg0'
ufw allow in on wg0 to 10.100.0.1 port 22000 proto udp comment 'Syncthing sync QUIC over wg0'

ufw --force enable
ufw status verbose
