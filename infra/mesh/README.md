# Pure WireGuard (`wg0`) Mesh Setup

A.U.R.A uses a Pure WireGuard mesh (`10.100.0.0/24`) with per-peer post-quantum `PreSharedKey`s and split-tunnel routing (`AllowedIPs = 10.100.0.1/32` on clients). Designed for **`2–5` recommended daily devices** (`<= 8–10` registered ceiling) with zero external IdPs, DERP/STUN relays, or public HTTP control planes.

## Node Topology

| Node | `wg0` IP | `AllowedIPs` | Notes |
| :--- | :--- | :--- | :--- |
| ARM64 VPS (Hub) | `10.100.0.1/24` | `10.100.0.2/32`, `10.100.0.3/32` | Listens only on UDP `51820`, `MTU = 1280` |
| Windows Client | `10.100.0.2/32` | `10.100.0.1/32` | `PersistentKeepalive = 25`, `MTU = 1280` |
| Android Client | `10.100.0.3/32` | `10.100.0.1/32` | `PersistentKeepalive = 25`, `MTU = 1280` |

## Oracle Cloud VCN Security List / NSG Rules

Before configuring OS-level `ufw`, restrict Oracle Cloud VCN **Ingress Rules** on the instance subnet / NSG to **only**:
- **UDP port `51820`** from `0.0.0.0/0` (WireGuard encrypted tunnel)
- **TCP port `22`** restricted cleanly to your admin IP CIDR (SSH management)

All other public TCP/UDP ports (`8443`, `11434`, `8080`, `8384`, `22000`, ICMP except needed PMTUD) MUST remain closed at the cloud firewall layer.

## Key Generation (Run on Target Nodes / Protected Shell Only)

```bash
umask 077
wg genkey | tee vps_private.key | wg pubkey > vps_public.key
wg genkey | tee win_private.key | wg pubkey > win_public.key
wg genkey | tee android_private.key | wg pubkey > android_public.key
wg genpsk > win.psk
wg genpsk > android.psk
```

Render `/etc/wireguard/wg0.conf` (`chmod 600`) from `wg0.conf.template`, start via `systemctl enable --now wg-quick@wg0`, and shred temporary plaintext key files after importing client QR/configs.
