# AURA Production VPS Runbook (ARM64 4 OCPU / 24 GB RAM)

This runbook deploys AURA on an Oracle Cloud Always Free ARM64 VPS (`Ubuntu 24.04`) using Pure WireGuard (`wg0`), hardened non-root `systemd` units, digest-pinned SearXNG/Valkey, `wg0`-only Syncthing, and asymmetric `age` backups.

## 1. Cloud Firewall & OS Bootstrap
1. In Oracle Cloud VCN Security List / NSG, allow ingress **only** on:
   - `UDP 51820` (`0.0.0.0/0` — Pure WireGuard)
   - `TCP 22` (restricted to your admin IP — SSH)
2. Clone the repo outside runtime data (for example `/opt/aura/app`), then run as root:
   ```bash
   sudo bash /opt/aura/app/infra/scripts/bootstrap_vps.sh
   ```
   This installs system tools (`wireguard-tools`, `ufw`, `age`, `sqlcipher`, `syncthing`, Docker Compose, `systemd-zram-generator`), creates non-root `aura` and `syncthing` users, sets up `/opt/aura/*`, configures `ollama.service.d/override.conf`, and pulls `qwen3:4b` + `deepseek-r1:14b`.

## 2. Pure WireGuard (`wg0`) & Host Firewall
1. Generate peer keypairs and unique PSKs cleanly following [infra/mesh/README.md](./mesh/README.md).
2. Render `/etc/wireguard/wg0.conf` (`chmod 600`) from `infra/mesh/wg0.conf.template`, then bring up the interface and firewall:
   ```bash
   sudo systemctl enable --now wg-quick@wg0
   sudo bash /opt/aura/app/infra/firewall/setup_ufw.sh
   ```

## 3. Private CA, TLS Certs & Backend Service
1. Generate a private internal CA + server certificate signed for `IP:10.100.0.1` inside `/opt/aura/certs/` (`chmod 600` on keys). Keep `ca.crt` ready to paste into the Flutter client `SettingsSheet`.
2. Create `/opt/aura/.env` (`chown aura:aura`, `chmod 600`) from `.env.example` with:
   - `AURA_DATA_DIR=/opt/aura`
   - `AURA_BIND_HOST=10.100.0.1`, `AURA_PORT=8443`, `AURA_ALLOW_INSECURE_LOCALHOST=false`
   - `AURA_TLS_CERT=/opt/aura/certs/server.crt`, `AURA_TLS_KEY=/opt/aura/certs/server.key`
   - `AURA_DB_KEY=<32+ random chars>`, `AURA_DEV_ALLOW_PLAINTEXT_DB=false`
   - `AURA_DEVICE_TOKENS_SHA256=win:<sha256>,android:<sha256>`
3. Create Python venv & install backend:
   ```bash
   sudo -u aura python3 -m venv /opt/aura/app/backend/.venv
   sudo -u aura /opt/aura/app/backend/.venv/bin/pip install -e /opt/aura/app/backend
   ```
4. Install and enable `infra/systemd/aura-backend.service`:
   ```bash
   sudo cp /opt/aura/app/infra/systemd/aura-backend.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now aura-backend
   ```

## 4. Digest-Pinned SearXNG & `wg0`-Only Syncthing
1. Render `/opt/aura/search/settings.yml` (`chmod 640`) from `infra/search/settings.yml.template` with `openssl rand -hex 32` for `__SEARXNG_SECRET_KEY__`, then start Compose (`--save "" --appendonly no` pure-RAM Valkey, zero Watchtower):
   ```bash
   sudo install -d -m 0750 /opt/aura/search
   sudo docker compose -f /opt/aura/app/infra/search/docker-compose.yml up -d
   ```
2. Render `/var/lib/syncthing/.config/syncthing/config.xml` (`chown syncthing:aura`, `chmod 600`) from `infra/syncthing/config.xml.template` with real Device IDs (`10.100.0.1`, `10.100.0.2`, `10.100.0.3`), then start Syncthing:
   ```bash
   sudo cp /opt/aura/app/infra/systemd/syncthing@.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now syncthing@syncthing
   ```

## 5. Daily Asymmetric `age` Backups
1. Generate an `age` keypair **off-VPS** (`age-keygen -o aura-backup-key.txt` stored safely offline on your client/USB). Place **only** the public key (`age1...`) inside `/opt/aura/backup_recipients.txt`.
2. Install backup script, service, and timer:
   ```bash
   sudo install -m 0750 -o aura -g aura /opt/aura/app/infra/backup/aura-backup.sh /opt/aura/scripts/
   sudo cp /opt/aura/app/infra/backup/aura-backup.{service,timer} /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now aura-backup.timer
   ```

## 6. Client Builds & End-to-End Verification
1. On Windows/Android development host, build optimized clients:
   ```powershell
   Set-Location client
   flutter build windows --release
   flutter build apk --split-per-abi --release
   ```
2. Connect WireGuard on Windows (`10.100.0.2`) & Android (`10.100.0.3`), open **Connection & Keys** in AURA, set Server Base URL to `https://10.100.0.1:8443`, paste the device Bearer token and `ca.crt` PEM, then tap **Download Models** to fetch SHA-256 verified voice/sentiment assets.
3. Run the automated VPS security audit:
   ```bash
   sudo bash /opt/aura/app/scripts/audit_vps.sh
   ```
