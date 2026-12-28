# A.U.R.A Production VPS Runbook (ARM64 4 OCPU / 24 GB RAM)

This runbook deploys A.U.R.A on an Oracle Cloud Always Free ARM64 VPS (`Ubuntu 24.04`) using Pure WireGuard (`wg0`), hardened non-root `systemd` units, digest-pinned loopback `SearXNG` (**no Valkey**), `wg0`-only `Syncthing`, and asymmetric `age` backups.

> **Quick Option (Recommended):** Launch the **A.U.R.A** app's **6-step resumable Setup Wizard** for **Option A** (locally generated `X25519` `cloud-init.yaml` + `client-peer.conf` for the official WireGuard app) or **Option B** (Windows allowlisted SSH provisioning — zero arbitrary shell execution). *(This public MIT tree provides `bootstrap_vps.sh` directly for manual self-hosting and omits `override-preset-d.conf` / `aura_core.speech`.)*

## 1. Cloud Firewall & OS Bootstrap
1. In Oracle Cloud VCN Security List / NSG, allow ingress **only** on:
   - `UDP 51820` (`0.0.0.0/0` — Pure WireGuard)
   - `TCP 22` (restricted to your admin IP — SSH)
2. Clone the repo outside runtime data (for example `/opt/aura/app`), then run as root:
   ```bash
   sudo bash /opt/aura/app/infra/scripts/bootstrap_vps.sh
   ```
   This installs system tools (`wireguard-tools`, `ufw`, `age`, `sqlcipher`, `syncthing`, Docker Compose, `systemd-zram-generator`), creates non-root `aura` and `syncthing` users, sets up `/opt/aura/*`, configures `ollama.service.d/override.conf` (**Fast + Deep** `deepseek-r1:14b` reference baseline; compiled releases add `override-preset-d.conf` for single-active Gemma 4 **Unfiltered / Deep**), and pulls the selected models.

## 2. Pure WireGuard (`wg0`), Private CA, TLS & Pairing Card
1. Run `sudo bash /opt/aura/app/infra/scripts/configure_vps.sh` (or generate peer keypairs/PSKs manually following [infra/mesh/README.md](./mesh/README.md)) to render `/etc/wireguard/wg0.conf` (`chmod 600`), generate Private CA + server TLS cert for `IP:10.100.0.1`, hash device tokens, write `/opt/aura/.env` (`chown aura:aura`, `chmod 600`), and emit an operator **Pairing Card JSON** outside Git.
2. Bring up WireGuard and the host firewall:
   ```bash
   sudo systemctl enable --now wg-quick@wg0
   sudo bash /opt/aura/app/infra/firewall/setup_ufw.sh
   ```
3. Create Python venv, install backend, and enable `aura-backend.service`:
   ```bash
   sudo -u aura python3 -m venv /opt/aura/app/backend/.venv
   sudo -u aura /opt/aura/app/backend/.venv/bin/pip install -e /opt/aura/app/backend
   sudo cp /opt/aura/app/infra/systemd/aura-backend.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now aura-backend
   ```

## 3. Digest-Pinned Loopback `SearXNG` (No Valkey) & `wg0`-Only `Syncthing`
1. Render `/opt/aura/search/settings.yml` (`chmod 640`) from `infra/search/settings.yml.template` with `openssl rand -hex 32` for `__SEARXNG_SECRET_KEY__` (`limiter: false`, loopback-only `127.0.0.1:8080`, zero Valkey, zero Watchtower), then start Compose:
   ```bash
   sudo install -d -m 0750 /opt/aura/search
   sudo docker compose -f /opt/aura/app/infra/search/docker-compose.yml up -d
   ```
2. Render `/var/lib/syncthing/.config/syncthing/config.xml` (`chown syncthing:aura`, `chmod 600`) from `infra/syncthing/config.xml.template` with real Device IDs (`10.100.0.1`, `10.100.0.2`, `10.100.0.3`, ... — **`2–5` recommended daily devices**), then start Syncthing:
   ```bash
   sudo cp /opt/aura/app/infra/systemd/syncthing@.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now syncthing@syncthing
   ```

## 4. Optional `SraVaani 1.5` INT8 Indic Speech Fallback
1. Stage SHA-256 verified ONNX files under `/opt/aura/speech/sravaani/` (`encoder.int8.onnx`, `decoder_joint.onnx`, `tokenizer.model`, `preproc.pt`, `config.json`, owner `aura:aura`, mode `0640`).
2. Install optional speech extras (`pip install -e "/opt/aura/app/backend[speech]"`) and add `SPEECH_ENABLED=true`, `SPEECH_STT_MODEL_PATH=/opt/aura/speech/sravaani`, and `SPEECH_IDLE_UNLOAD_SEC=300` to `/opt/aura/.env`, then restart `aura-backend`.

## 5. Daily Asymmetric `age` Backups
1. Generate an `age` keypair **off-VPS** (`age-keygen -o aura-backup-key.txt` stored safely offline). Place **only** the public key (`age1...`) inside `/opt/aura/backup_recipients.txt`.
2. Install backup script, service, and timer:
   ```bash
   sudo install -m 0750 -o aura -g aura /opt/aura/app/infra/backup/aura-backup.sh /opt/aura/scripts/
   sudo cp /opt/aura/app/infra/backup/aura-backup.{service,timer} /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now aura-backup.timer
   ```

## 6. Storage Headroom, `Q4_K_M` Guardrails & Opt-In `LUKS2`
- **Oracle Free-Tier Volume & `zram`:** Expand boot/block volume within Oracle's **200 GB Always Free** allowance (default ~47 GB fills quickly with `26B-A4B` + `qwen3:4b` + `e4b`), enable `zram`, and set `vm.swappiness=10` (avoid plaintext disk swap).
- **24 GB RAM Guardrail:** Keep `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_NUM_CTX=4096`; use `Q4_K_S`/`IQ4_XS` if live RSS > 20 GB.
- **`Private/` Syncthing Exclusion:** Copy `infra/syncthing/.stignore.template` to `<vault>/.stignore` so local-only private notes stay off VPS disk & RAM.
- **Opt-In `LUKS2` & Local Self-Host Option:** Release builds add `infra/scripts/setup_luks_volume.sh` (SSH unlock on reboot) and `scripts/switch_deployment.ps1` (single-primary switch between `VPS (Default)` and `Local Self-Hosted`).

## 7. Client Pairing & Automated Audit
1. Install **`AURA-Setup-win64.exe`** (Windows; portable `AURA-windows-x64-v_0.8.zip` also bundles `engine/aura-engine.exe` for local loopback self-hosting) and **`AURA-android-arm64-v8a.apk`** (Android) from [Releases](https://github.com/Souhrid-Dey/AURA/releases/latest), or build from source:
   ```powershell
   Set-Location client
   flutter build windows --release
   flutter build apk --split-per-abi --release
   ```
2. Connect WireGuard, open **Connection & Keys**, import your **Pairing Card JSON** (pointing to `https://10.100.0.1:8443`), and tap **Download Models** (optionally enable `kokoro` / `smart_turn` profiles inside **Settings**).
3. Run the automated VPS security audit:
   ```bash
   sudo bash /opt/aura/app/scripts/audit_vps.sh
   ```
