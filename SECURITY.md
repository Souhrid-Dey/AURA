# Security Policy

Security is foundational to **AURA**. The system is engineered around fail-closed isolation so your private notes, conversations, voice transcripts, and network endpoints remain under your sole control.

---

## Supported Versions

| Branch / Release | Security Support |
| :--- | :--- |
| `main` (current development & release templates) | Supported — receives all security fixes and dependency audits |
| Older detached forks | Best-effort — please rebase on `main` |

---

## Architectural Security Guarantees

| Layer | Enforced Control |
| :--- | :--- |
| **Network Exposure** | Production server (`8443/tcp`) and Syncthing (`22000/tcp+udp`) bind exclusively to `10.100.0.1` (`wg0`). Ollama (`11434`), SearXNG (`8080`), and Syncthing GUI (`8384`) bind strictly to `127.0.0.1`. `ConfigSecurityError` aborts startup on `0.0.0.0` or non-`wg0` binds. |
| **Transport & Auth** | Private-CA TLS pinning (`wss://` & `https://`), per-device Bearer tokens compared via constant-time SHA-256 verification, and strict rejection of any WebSocket handshake carrying a browser `Origin` header (`HTTP 403` / `4003`, anti-CSWSH). |
| **Mesh VPN** | Pure WireGuard (`51820/udp`, `MTU = 1280`, per-peer `PreSharedKey`, narrow `/32` `AllowedIPs`) with zero external identity providers, STUN/TURN, or third-party control planes. |
| **SSRF Firewall** | Outbound SearXNG link fetching validates resolved DNS IPs pre-connect and across up to 3 redirects, blocking loopback, RFC1918, `169.254.169.254`, link-local, multicast, and `wg0`, with a 2 MB download cap. |
| **Vault & Prompt Isolation** | `VaultGuard` enforces `Path.resolve(strict=True)` inside `/vault`, blocks symlinks, ignores `.sync-conflict-*` and files > 2 MiB, exposes zero shell execution tools to the LLM, validates client sentiment against a 4-value enum, and encloses retrieved snippets inside `<external_data trust="untrusted_data">` delimiters. |
| **Storage & Backups** | AES-256 SQLCipher encrypted DB (`aura.db`), online `.backup` snapshots encrypted solely to a public `age` recipient key (`/opt/aura/backup_recipients.txt`); decryption keys never touch the VPS. |
| **Client Integrity** | Credentials and Private CA PEMs reside in Windows DPAPI / Android Keystore. Runtime ONNX assets download over HTTPS and verify SHA-256 checksums against `client/assets/asset_manifest.json` before atomic promotion. |

For complete trust-boundary analysis, see **[docs/THREAT_MODEL.md](./docs/THREAT_MODEL.md)**.

---

## Automated Security Verification

- **Repo & History Secret Scanning:** Pre-commit + CI enforcement via [`gitleaks`](./.gitleaks.toml)
- **Live VPS Penetration Audit:** Run `sudo bash scripts/audit_vps.sh` on deployment to validate listening sockets (`ss -tulnp`), CSWSH rejection, unauthenticated `401`/`403`, SSRF unit protections, `0600` key modes, non-root UIDs, and memory headroom
- **Automated CI Suite:** [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) validates Python tests, `ruff`, `shellcheck`, `flutter analyze/test`, and `gitleaks` on every PR

---

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues, discussions, or pull requests.**

1. Use **GitHub Private Security Advisories** (`Security` → `Advisories` → `Report a vulnerability`) on this repository.
2. Include clear reproduction steps, affected component (`backend`, `client`, `infra`), impact assessment, and suggested fix if available.
3. Never include real private IPs, WireGuard private keys, Bearer tokens, or personal vault contents in any report.

We aim to acknowledge reports within **48 hours** and provide a verified remediation plan or patch as quickly as possible.
