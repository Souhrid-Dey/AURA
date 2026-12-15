#!/usr/bin/env bash
set -euo pipefail

# Provision WireGuard wg0, Private CA TLS certificates, device Bearer hashes,
# SQLCipher master key, and an operator Pairing Card JSON on Ubuntu ARM64.
if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: configure_vps.sh must run as root." >&2
  exit 1
fi

PUBLIC_ENDPOINT="${AURA_PUBLIC_ENDPOINT:-}"
if [[ -z "${PUBLIC_ENDPOINT}" ]]; then
  read -r -p "Enter VPS public IP or DNS hostname for WireGuard Endpoint: " PUBLIC_ENDPOINT
fi
if [[ -z "${PUBLIC_ENDPOINT}" ]]; then
  echo "ERROR: AURA_PUBLIC_ENDPOINT cannot be empty." >&2
  exit 1
fi

CLIENT_PUBKEY="${AURA_CLIENT_WG_PUBKEY:-}"
if [[ -z "${CLIENT_PUBKEY}" ]]; then
  read -r -p "Enter primary client WireGuard public key (or press Enter for placeholder): " CLIENT_PUBKEY || true
fi
CLIENT_PUBKEY="${CLIENT_PUBKEY:-__LAPTOP_WG_PUBKEY__}"

umask 077

install -d -m 0750 -o aura -g aura /opt/aura /opt/aura/certs /opt/aura/data /opt/aura/vault /opt/aura/backups
install -d -m 0700 /etc/wireguard

# 1. Private CA and TLS server certificate pinned to 10.100.0.1
if [[ ! -f /opt/aura/certs/ca.key ]]; then
  openssl genrsa -out /opt/aura/certs/ca.key 4096
  openssl req -x509 -new -nodes -key /opt/aura/certs/ca.key \
    -sha256 -days 3650 -subj "/CN=AURA Private CA" \
    -out /opt/aura/certs/ca.crt
fi

if [[ ! -f /opt/aura/certs/server.key ]]; then
  openssl genrsa -out /opt/aura/certs/server.key 4096
  openssl req -new -key /opt/aura/certs/server.key \
    -subj "/CN=10.100.0.1" -out /opt/aura/certs/server.csr
  printf 'subjectAltName = IP:10.100.0.1\nextendedKeyUsage = serverAuth\n' >/opt/aura/certs/server.ext
  openssl x509 -req -in /opt/aura/certs/server.csr \
    -CA /opt/aura/certs/ca.crt -CAkey /opt/aura/certs/ca.key -CAcreateserial \
    -out /opt/aura/certs/server.crt -days 825 -sha256 \
    -extfile /opt/aura/certs/server.ext
  rm -f /opt/aura/certs/server.csr /opt/aura/certs/server.ext
fi
chown -R aura:aura /opt/aura/certs
chmod 600 /opt/aura/certs/ca.key /opt/aura/certs/server.key
chmod 644 /opt/aura/certs/ca.crt /opt/aura/certs/server.crt

# 2. Pure WireGuard wg0 configuration (PSK enforced)
if [[ ! -f /etc/wireguard/wg0.conf ]]; then
  WG_SERVER_PRIV="$(wg genkey)"
  WG_SERVER_PUB="$(printf '%s' "${WG_SERVER_PRIV}" | wg pubkey)"
  WG_PEER_PSK="$(wg genpsk)"
  cat >/etc/wireguard/wg0.conf <<EOF
[Interface]
Address = 10.100.0.1/24
ListenPort = 51820
MTU = 1280
PrivateKey = ${WG_SERVER_PRIV}

[Peer]
PublicKey = ${CLIENT_PUBKEY}
PresharedKey = ${WG_PEER_PSK}
AllowedIPs = 10.100.0.2/32
EOF
  chmod 600 /etc/wireguard/wg0.conf
  echo "WireGuard server public key: ${WG_SERVER_PUB} (endpoint ${PUBLIC_ENDPOINT}:51820)"
fi

# 3. Device Bearer token + SQLCipher master key + .env
DEVICE_TOKEN="$(openssl rand -hex 32)"
DEVICE_HASH="$(printf '%s' "${DEVICE_TOKEN}" | sha256sum | awk '{print $1}')"
DB_MASTER_KEY="$(openssl rand -hex 32)"

printf 'primary:%s\n' "${DEVICE_HASH}" >/opt/aura/device_tokens.sha256
chown aura:aura /opt/aura/device_tokens.sha256
chmod 600 /opt/aura/device_tokens.sha256

cat >/opt/aura/.env <<EOF
AURA_DATA_DIR=/opt/aura
AURA_BIND_HOST=10.100.0.1
AURA_PORT=8443
AURA_ALLOW_INSECURE_LOCALHOST=false
AURA_TLS_CERT=/opt/aura/certs/server.crt
AURA_TLS_KEY=/opt/aura/certs/server.key
AURA_DB_KEY=${DB_MASTER_KEY}
AURA_DEVICE_TOKENS_FILE=/opt/aura/device_tokens.sha256
OLLAMA_BASE_URL=http://127.0.0.1:11434
SEARXNG_BASE_URL=http://127.0.0.1:8080
EOF
chown aura:aura /opt/aura/.env
chmod 600 /opt/aura/.env

# 4. Operator Pairing Card JSON for client import (keep outside Git repo)
PAIRING_CARD="/root/aura-pairing-card.json"
python3 - "${DEVICE_TOKEN}" "${PAIRING_CARD}" <<'PY'
import json
import sys
from pathlib import Path

token = sys.argv[1]
out_path = Path(sys.argv[2])
ca_pem = Path("/opt/aura/certs/ca.crt").read_text(encoding="utf-8")
payload = {
    "server_url": "https://10.100.0.1:8443",
    "device_token": token,
    "ca_pem": ca_pem,
}
out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
PY
chmod 600 "${PAIRING_CARD}"

echo "Provisioning complete. Pairing Card saved (0600) to ${PAIRING_CARD}."
echo "Import ${PAIRING_CARD} into AURA Settings -> Import Pairing Card, then delete it from the VPS."
