# A.U.R.A — Threat Model & Security Controls

**Scope:** Python orchestrator (`aura_core`), Flutter clients (Windows & Android), Pure WireGuard mesh (`wg0`), SearXNG search stack, Syncthing vault replication, and ARM64 VPS host.
**Last Updated:** 2026-12-28

---

## 1. Trust Boundaries

| Boundary | Untrusted Input / Threat | Enforced Control |
| :--- | :--- | :--- |
| **Internet → VPS Host** | Port scanning, brute-force, HTTP/IdP exploits | Pure WireGuard (`51820/udp` + SSH only); zero public HTTP/IdP/TURN/DB/LLM ports; `ufw` default-deny incoming. |
| **Client → Orchestrator (`wg0`)** | Rogue local process on Windows/Android, Cross-Site WebSocket Hijacking (CSWSH) | Bind strictly to `127.0.0.1` or `10.100.0.0/24`; constant-time SHA-256 Bearer token verification; reject any browser `Origin` header (`403`); internal private-CA TLS (`wss://`). |
| **Client Metadata (`sentiment`)** | System prompt injection via forged JSON fields | Closed server-side enum (`neutral \| stressed \| excited \| frustrated`); invalid values fail validation (`422` / WS `4003`). |
| **Markdown Vault → RAG** | Symlink escape outside `/opt/vault`, `.sync-conflict-*` poisoning, indirect prompt injection | `Path.resolve(strict=True)` jail; symlink rejection; `.sync-conflict-*` / `.st*` exclusion; `<external_data origin="vault" trust="untrusted_data">` delimiters. |
| **Orchestrator → Web Fetch** | SSRF to cloud metadata (`169.254.169.254`), `127.0.0.1`, RFC1918, `wg0`, redirect bypass, HTML OOM | Pre-connect DNS validation blocking non-global IPs; manual redirect validation (max 3 hops); `2 MB` body cap; `trafilatura` text extraction; `<external_data origin="web" trust="untrusted_data">` delimiters. |
| **LLM → Host System** | Arbitrary command/code execution or vault overwrite | Zero shell/exec tools exposed to LLM; `/api/v1/notes/save` requires explicit user confirmation and writes sanitized `<slug>.md` strictly inside `<VAULT_DIR>/inbox/`. |
| **Storage & Backups** | Disk snapshot exposure, hot-copy DB corruption, VPS key co-location | `sqlcipher3-wheels` AES-256 (PBKDF2-HMAC-SHA512, `kdf_iter=256000`, `secure_delete=ON`); integrity-checked `aura_core backup --dest`; asymmetric `age -R` public-key encryption on VPS (private decryption key kept strictly offline/client). |
| **Speech Models & Supply Chain** | Arbitrary pickle execution, unverified weights, CI action tampering, leaked crash symbols | Pickle-free raw-zip `preproc.pt` loading for `SraVaani 1.5`; fail-closed consent/WAV/PII dataset validator; SHA-256 pinned runtime assets; loopback-only `SearXNG` (Valkey removed); Ed25519 release manifests; SHA-pinned Node-24 GitHub Actions; debug symbols isolated from public `*-dist`. |
| **Dev Repo & CI/Git** | Secret leakage into Git or OneDrive cloud sync | `.gitignore` + `.gitleaks.toml` + `pre-commit`; `AURA_DATA_DIR` kept strictly outside repo (`%LOCALAPPDATA%\AURA-dev` / `/opt/aura`). |
| **Governance & Channels** | Tool abuse, unpinned stdio MCP, messaging escalation, hallucinated citations, vault overwrites | Zero-shell tool loop (`max_iterations=3`), loopback/`wg0` Streamable-HTTP MCP (`256 KiB` cap) + SHA-256-pinned stdio check, Tier-1 auto-allow *only* for new/append notes w/ `/undo` outside Syncthing, Tier-2 persisted HITL Approve/Deny, scoped tokens + hash-chained `audit_log`, outbound Telegram allowlist (no `/admin`/`/approve`), `#private` exclusion, and zero-LLM grounding verification. |
| **Layered Encryption & Cloud Hypervisor** | Plaintext `cache.db`/`undo/`, cloud host inspecting live VPS RAM | HKDF-SHA256 subkeys encrypt `cache.db` (`sqlcipher3`) & `undo/` (`AES-256-GCM` w/ AAD); `Private/` excluded from Syncthing (`.stignore.template`); non-blocking BitLocker check, Android FBE, Oracle default encryption, opt-in VPS `LUKS2`; **`local_self_hosted`** option eliminates cloud hypervisor RAM trust entirely. |
| **Binary Reverse Engineering & Auto-Update** | Source extraction, tampered updates, assertion/symbol leaks | Nuitka native `.pyd` (`--python-flag=no_docstrings --python-flag=no_asserts`) + fail-closed `.py/.pyc/.pyo/.pyi/.c` leak guard; obfuscated Flutter AOT (`--obfuscate --split-debug-info`), R8 shrink, `allowBackup="false"`, Ed25519 manifest + SHA-256 installer verification before launching updates. |

---

## 2. Explicit Separation: Security Sandboxing vs. Answer Integrity

A.U.R.A strictly separates **execution safety** from **information freedom**:
- **Enforced:** Network isolation, path jails, SSRF blocks, token auth, no shell execution, and prompt-injection data delimiters.
- **Prohibited:** Moralizing disclaimers, keyword/topic censorship, SearXNG SafeSearch overrides (`safesearch: 0`), or altering retrieved facts/code/URLs during sentiment tone adaptation.
