<div align="center">

<img src="./assets/branding/aura_orb_states.webp" width="240" height="240" alt="AURA Purple Neural Orb looping Idle, Listen, Think, and Speak"/>

# AURA — Autonomous Unified Reasoning Assistant

**Your private AI and second brain. Zero public APIs. Zero telemetry. 100% Free & Open-Source.**

[![License: MIT](https://img.shields.io/badge/License-MIT-0d9488.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab.svg)](https://www.python.org/downloads/)
[![Flutter](https://img.shields.io/badge/Flutter-Windows%20%7C%20Android-02569b.svg)](https://flutter.dev/)
[![Network: Pure WireGuard](https://img.shields.io/badge/Network-Pure%20WireGuard%20wg0-88171a.svg)](https://www.wireguard.com/)
[![100% FOSS](https://img.shields.io/badge/Dependencies-100%25%20FOSS-16a34a.svg)](#open-source-components--references)
[![Privacy: Zero Public HTTP](https://img.shields.io/badge/Exposure-Zero%20Public%20HTTP-111827.svg)](./SECURITY.md)

[**Download AURA**](#-download-aura) · [Setup Wizard](#-getting-started-in-3-steps) · [Architecture](./docs/ARCHITECTURE.md) · [User Guide](./docs/USER_GUIDE.md) · [Threat Model](./docs/THREAT_MODEL.md) · [Security Policy](./SECURITY.md)

</div>

---

## Why AURA Exists

Every day, millions of people paste private journals, work notes, voice memos, and half-formed ideas into cloud assistants hosted on hardware they do not control. Most "local AI" projects swing to the opposite extreme—forcing you to wrestle with Docker files, terminal commands, port forwarding, and fragile scripts just to ask a question from your phone.

**AURA bridges that gap.** Built as both an everyday personal product and an open-source engineering showcase, AURA puts a fast, expressive voice-and-text assistant inside an encrypted **Pure WireGuard** mesh that only your own devices can reach. Your notes stay encrypted on disk. Your searches run through your own loopback-only engine without tracking or moralizing filters. Your models swap cleanly between **Fast**, **Unfiltered**, and **Deep** reasoning depending on the question—and if you prefer zero cloud hardware, you can keep everything on your own desktop.

If you want to experience a private AI you actually own, **start with the installer below.** If you are an engineer, recruiter, or researcher evaluating the architecture, the sections beneath walk through the system design, security invariants, and verification suites in full.

---

## ⬇ Download AURA

Install the signed Windows or Android build—no coding or repository cloning required for everyday use. Once installed, the app guides you through connection and setup automatically and notifies you whenever a verified update is published.

| Platform | Download | Scan on Phone or PC |
| :--- | :--- | :---: |
| **Windows 10 / 11 (x64)** | [**Download Latest Windows Installer (`.exe`)**](https://github.com/Souhrid-Dey/AURA/releases/latest)<br/><sub>Signed release manifest verified via Ed25519 + SHA-256. Also includes portable `.zip`.</sub> | <img src="./assets/docs/qr-download-latest.png" width="128" height="128" alt="QR code to download the latest AURA release for Windows and Android"/> |
| **Android (Modern Phones)** | [**Download Latest Android APK (`arm64-v8a`)**](https://github.com/Souhrid-Dey/AURA/releases/latest)<br/><sub>Compact thin client (~49 MB); connects privately to your host over WireGuard.</sub> | <sub>Permanent QR — always opens the latest signed Windows & Android release.</sub> |

> **What's inside the public repo vs. the compiled installers?** This MIT repository showcases AURA's architecture, threat model, protocol schemas, UI system, and self-hostable reference implementation so anyone can learn from or fork it. The compiled Windows/Android installers linked above add native-compiled backend packaging, guided provisioning, multilingual Indic speech support, layered encryption, and signed auto-updates.[^1]

---

## 🚀 Getting Started in 3 Steps

### 1. Download & Install
Grab the **Windows installer** or **Android APK** from [**Releases**](https://github.com/Souhrid-Dey/AURA/releases/latest) (or scan the QR code above), install it normally, and launch **AURA**.

### 2. Follow the Guided Setup Wizard
On first launch, AURA walks you through a chronological, checkbox-driven **6-step Setup Wizard** with plain-English tooltips at every step:[^2]
1. **Path** — Pick your setup: *New User: Fresh Oracle Cloud VPS (Default)*, *Already Have a VPS*, *Add Device (6-Digit PIN)*, or *Local Self-Hosted (`>= 16 GB` RAM PC; `8 GB` Android phone acts as a thin client)*.
2. **Host Setup** — Generates a personalized `cloud-init.yaml` and WireGuard config right on your device using real `X25519` keys (nothing leaves your device), or runs allowlisted 1-tap SSH setup scripts on Windows with zero arbitrary shell execution.
3. **Official WireGuard App** — Guides you through installing the free official WireGuard app, importing `client-peer.conf`, and verifying connectivity with a single **Test Connection** tap.
4. **Auth & Brain Mode** — Applies your Pairing Card JSON (or Bearer token + pinned Private CA certificate) and selects your default mode: **Fast**, **Unfiltered**, or **Deep**.
5. **Integrations & Offline Voice Pack** — Links your Obsidian vault folder (with `Private/` exclusion), acknowledges the compact offline voice/sentiment pack download, and lists optional add-ons (read-only MCP tools, Telegram bridge, Indic speech, opt-in disk encryption).
6. **Review & Launch** — Launches AURA. **Lost connection or closed the app midway?** Restarting opens your normal **Home / Control Room**—never trapping you in the wizard—and places a **pending-setup count badge on the Settings icon** so you can resume any step anytime.

### 3. Stay Updated Automatically
Whenever a new verified release ships, AURA checks the Ed25519-signed release manifest automatically on startup, shows a one-time **update notification popup**, and leaves a subtle **semi-transparent matching-tone ribbon** at the top of the interface until you update or dismiss it. Every download is SHA-256 verified before launching.

<details>
<summary><b>For Developers & Self-Host Operators (Manual / Source Setup)</b></summary>

Manual CLI deployment instructions, `cloud-init.yaml`, loopback `SearXNG` Compose setup, `Syncthing` isolation, and automated VPS audits live in **[infra/RUNBOOK.md](./infra/RUNBOOK.md)** and **[docs/CONFIGURATION.md](./docs/CONFIGURATION.md)**. External runtime overrides (`.env`, `user_config.json`, `persona.md`, TLS certs, DBs, and vault notes) live outside Git inside `AURA_DATA_DIR` so repository updates never overwrite personal state.

</details>

---

## Interface Walkthrough

| View | Preview | What It Shows |
| :--- | :---: | :--- |
| **Control Room (Windows + Android)** | <img src="./assets/docs/control-room-both.png" width="640" alt="AURA Control Room on Windows and Android"/> | Unified command strip across desktop and mobile with **Fast**, **Unfiltered**, **Deep**, Vault RAG, Unfiltered Web, Temp Chat, Remember, Recall Memory, Summarize, Push to Note, Vault & Syncthing, and History. |
| **Talk Mode (Listening + Voice Wave)** | <img src="./assets/docs/talk-listening.png" width="640" alt="AURA Talk Mode Listening with Purple Neural Orb and Voice Wave Bar"/> | Frameless **Purple Neural** particle orb (`230` dots, continuous Idle ↔ Listen ↔ Think ↔ Speak motion blending) paired with the live 11-bar voice-wave indicator. |
| **Chat Mode (Header + Mini Orb)** | <img src="./assets/docs/chat-view.png" width="520" alt="AURA Chat View with Matching Mini Orb"/> | Matching borderless mini orb beside both `AURA` and the latest reply, plus Copy, Speak Aloud, Pin Memory, Save to Vault, Regenerate, Undo toast, Grounding badge, and file attachments. |
| **Voice Presets & Tuning** | <img src="./assets/docs/settings-voice.png" width="520" alt="AURA Voice Presets and Tuning"/> | `Warm Natural`, `Calm & Concise`, `Crisp Assistant`, and `Deep Studio` presets with Speed, Pitch, global dictation hotkey (`Ctrl+Space`), and voice engine selection. |
| **Vault, Syncthing & MCP** | <img src="./assets/docs/settings-vault-mcp.png" width="520" alt="AURA Obsidian Vault, Syncthing and Add MCP"/> | Obsidian vault linking, private WireGuard **Syncthing** sync status, and read-only **+ Add MCP** connector management. |

---

## Core Capabilities

- **Three Clear Reasoning Modes (`Fast` · `Unfiltered` · `Deep`):**
  - **Fast** (`qwen3:4b`) — Lowest-latency responses, smart query routing, structured JSON extraction, and voice turns.
  - **Unfiltered** (`gemma4-e4b-uncensored`) — Warm, candid fast answers with zero moralizing filters.
  - **Deep** (`gemma4-26b-a4b-uncensored` `Q4_K_M`, with `deepseek-r1:14b` / `12B` option on 16–23 GB local hosts) — Multi-step analysis with collapsible reasoning traces, session-sticky routing to prevent thrashing, and live `"Swapping to …"` status pills.[^3]
- **Dual-Path Multilingual Voice Engine:**
  - **Ready Offline Out of the Box:** Ships with a compact, SHA-256-pinned offline baseline (`Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs`, and `DistilBERT GoEmotions int8`) running inside dedicated background Dart `Isolate`s so speech never stalls interruption handling.
  - **Optional Multilingual & Expressive Voice:** Larger Indian-language and neural voice models—**SraVaani 1.5 INT8** (`en`, `hinglish`, `hi`, `bn`, `mr`, `kn`, `gu`, `bho`, `mai`, `mag`; `CER 3.69%`, `WER 14.43%`, `RTF 0.227` on CPU eval), **Kokoro-82M** (English), **AI4Bharat Indic Parler-TTS** (6 persona presets), and **Smart Turn v3.2** (`8.68 MB`, `18.5 ms` avg CPU)—remain **off until enabled** specifically to keep default installer downloads small and idle VPS memory near zero.[^4]
  - **Natural Turn-Taking:** Tap or hold the mic (WhatsApp style), trigger global dictation (`Ctrl+Space`), or toggle **Headphones Full-Duplex** for 3-way barge-in that passes only the spoken prefix back for seamless counter-answers.
- **Encrypted Second-Brain Memory & Multi-Format Vault:** Embedded `LanceDB` (Dense + native BM25 Reciprocal Rank Fusion) paired with `FastEmbed` indexes `.md`, `.txt`, `.csv`, and bounded `.pdf` files inside a strict vault jail, while `SQLCipher` (PBKDF2-HMAC-SHA512, `256k` iterations) stores temporal cross-session facts, preferences, and Core Profile context. Sensitive `#private` notes and `Private/` folders stay excluded from RAG and Syncthing.
- **Resilient Agent Core, HITL Safety & Channels:** Circuit-broken 100% FOSS fallback chain with bounded SQLCipher-encrypted TTL caching (no Redis/Valkey, no paid fallback APIs), atomic `AES-256-GCM` `/undo` snapshots outside Syncthing, Tier-1 auto-allow *only* for new/append vault notes, Tier-2 explicit Approve/Deny banners for overwrites/deletes/schedules/outbound sends, zero-shell tool loop + Streamable-HTTP MCP client, deterministic citation grounding checks, declarative Markdown skills, cron scheduler, sleep consolidation, and optional outbound Telegram long-polling plus a [guided WhatsApp self-connect guide](./docs/GUIDES/WHATSAPP_SELF_CONNECT.md).[^5]
- **Unfiltered Answers + Strict Host Sandboxing:** Execution safety is separated from information freedom—loopback `SearXNG` runs with `safesearch=0` and zero topic censorship, while pre-connect DNS-pinned SSRF guards, symlink jails, anti-CSWSH checks, and `<external_data trust="untrusted_data">` delimiters protect the host.
- **Optimal Device Sizing:** Smoothly supports **2–5 paired Windows/Android devices** (up to **8–10 registered peers**) with zero public relays.

---

## System Architecture

Every backend component binds strictly to loopback (`127.0.0.1`) or the encrypted WireGuard interface (`10.100.0.1`). Zero HTTP, LLM, database, or sync GUI ports face the public internet.

```mermaid
flowchart LR
    subgraph Clients["Private Devices (Windows & Android)"]
        WIN["Windows Desktop\nwg0: 10.100.0.2/32\n(Offline Voice + Sentiment + Auto-Update Ribbon)"]
        AND["Android Thin Client (8 GB)\nwg0: 10.100.0.3/32\n(Offline Voice + Sentiment + Auto-Update Ribbon)"]
    end

    subgraph Mesh["Pure WireGuard Mesh (UDP 51820 · PreSharedKey · MTU 1280)"]
        WG["wg0 Encrypted Tunnel\n10.100.0.0/24"]
    end

    subgraph Host["Self-Hosted Brain (24 GB ARM64 VPS Default or >= 16 GB Local PC)"]
        API["FastAPI Orchestrator\n10.100.0.1:8443 (wss:// · Bearer · Anti-CSWSH)"]
        SPEECH["Optional Indic Speech Service\nSraVaani 1.5 INT8 · Indic Parler-TTS\n(Lazy-Loaded · Idle Auto-Unload)"]
        SYNC["Syncthing Vault Sync\n10.100.0.1:22000 (Relays OFF · Private/ Excluded)"]
        OLL["Ollama Inference\n127.0.0.1:11434\n(Fast · Unfiltered · Deep)"]
        SEARX["SearXNG (No Valkey)\n127.0.0.1:8080 (safesearch=0 · DNS-Pinned)"]
        DB["SQLCipher + Embedded LanceDB\nHKDF-Encrypted Cache & /undo"]
        VAULT["Vault (.md / .txt / .csv / .pdf)\n/opt/aura/vault"]
        BACKUP["Daily age -R Public-Key Backup\nPrivate Key Kept Offline"]
    end

    WIN <--> WG
    AND <--> WG
    WG <-->|"wss:// (Private CA)"| API
    WG <-->|"Vault Sync"| SYNC
    API --> SPEECH
    API --> OLL
    API -->|"SSRF Firewall"| SEARX
    API --> DB
    SYNC --> VAULT
    API --> VAULT
    DB --> BACKUP
    VAULT --> BACKUP
```

### Resource Budget (24 GB ARM64 Reference Host)

| Component | Configuration | Typical Memory |
| :--- | :--- | :--- |
| **Fast** | `qwen3:4b` (`think: false`, `num_ctx: 4096`) | ~3.3 GB |
| **Unfiltered** / **Deep** | `gemma4-e4b-uncensored` (~3 GB) · `gemma4-26b-a4b-uncensored` `Q4_K_M` (single active, `q8_0` KV) or `deepseek-r1:14b` (~9.5 GB) | ~14–19 GB peak (active) |
| Orchestrator + RAG | FastAPI + `FastEmbed` (`bge-small-en-v1.5`) + embedded `LanceDB` + `SQLCipher` | ~1.0 GB |
| Web Search | Loopback `SearXNG` (`mem_limit: 512m`, **no Valkey**) | ~0.5 GB |
| Indic Speech *(optional)* | Lazy-loaded `SraVaani 1.5` INT8 (`476.4 MB`; unloads when idle) | `0 MB` idle / ~0.8 GB active |
| Sync & Tunnel | `Syncthing` + `wg0` + Linux OS + `zram` headroom | ~0.5 GB |

---

## Security Controls & Verification

Security is enforced in code and verified in CI on every commit:
- **Zero Public Exposure & Fail-Closed Config:** Rejects `0.0.0.0` binds, enforces Private-CA TLS + >= 16-char DB keys outside localhost, blocks browser `Origin` headers on `/ws/chat` (anti-CSWSH), and verifies constant-time SHA-256 Bearer tokens (scoped + hot-reloadable + revocable).
- **Host Isolation & Layered Encryption:** Pre-connect DNS-pinned SSRF firewall (blocks loopback, RFC1918, `169.254.169.254`, `wg0`), symlink/traversal jail, `.sync-conflict-*` & `Private/` exclusion, zero LLM shell tools, HKDF-SHA256 subkeys encrypting `cache.db` and `undo/` (`AES-256-GCM`), optional VPS `LUKS2`, and asymmetric `age -R` backups.
- **Hardened Supply Chain & Binary Hygiene:** `aura_core` compiles to native C extension (`.pyd`) via Nuitka (`--python-flag=no_docstrings`, `--python-flag=no_asserts`) with fail-closed source-leak checks; Flutter ships obfuscated AOT builds (`--obfuscate --split-debug-info`) with R8 shrinking, zero debug symbols in public assets, Ed25519 signed release manifests, SHA-pinned Node-24 GitHub Actions, and `gitleaks` secret scanning.

See **[SECURITY.md](./SECURITY.md)** and **[docs/THREAT_MODEL.md](./docs/THREAT_MODEL.md)** for full trust boundaries and disclosure instructions.

---

## Open-Source Components & References

| Component | Role | Links |
| :--- | :--- | :--- |
| **Ollama** | Local LLM runtime (`Fast`, `Unfiltered`, `Deep`) | [Download](https://ollama.com/download) · [Docs](https://github.com/ollama/ollama/tree/main/docs) |
| **WireGuard** | Official free peer-to-peer mesh VPN (`wg0`) | [Install](https://www.wireguard.com/install/) · [Quick Start](https://www.wireguard.com/quickstart/) |
| **SraVaani 1.5 ONNX** *(optional)* | Zero-torch Indic & Hinglish STT (MIT) | [ONNX Export](https://huggingface.co/killbanhar/sravaani-onnx) · [Upstream](https://huggingface.co/ARTPARK-IISc/SraVaani) |
| **AI4Bharat Indic Parler-TTS** *(optional)* | Expressive Indic & English TTS (Apache-2.0) | [Upstream](https://huggingface.co/ai4bharat/indic-parler-tts) · [ONNX Export](https://huggingface.co/naklitechie/indic-parler-tts-ONNX) |
| **Kokoro-82M** *(optional)* | Natural English neural TTS (Apache-2.0) | [sherpa-onnx TTS](https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/kokoro.html) |
| **Pipecat Smart Turn v3.2** *(optional)* | Semantic end-of-turn detector (BSD-2-Clause) | [HuggingFace](https://huggingface.co/pipecat-ai/smart-turn-v3) |
| **Offline Voice Baseline (`sherpa-onnx`)** | `Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs` | [Docs](https://k2-fsa.github.io/sherpa/onnx/) · [Moonshine](https://huggingface.co/csukuangfj/sherpa-onnx-moonshine-tiny-en-int8) · [VITS](https://huggingface.co/csukuangfj/vits-ljs) |
| **GoEmotions ONNX** | On-device sentiment classification (MIT) | [HuggingFace](https://huggingface.co/Cohee/distilbert-base-uncased-go-emotions-onnx) |
| **FastEmbed & LanceDB** | Embedded 384-dim vectors & BM25 hybrid retrieval | [FastEmbed](https://github.com/qdrant/fastembed) · [LanceDB](https://lancedb.github.io/lancedb/) · [ADR 0001](./docs/adr/0001-lancedb-over-pgvector.md) |
| **SearXNG, Syncthing, age & SQLCipher** | Unfiltered search, sync, backups & encrypted DB | [SearXNG](https://docs.searxng.org/) · [Syncthing](https://syncthing.net/downloads/) · [age](https://github.com/FiloSottile/age/releases) · [SQLCipher](https://www.zetetic.net/sqlcipher/documentation/) |
| **Obsidian** *(optional)* | Markdown editor for your synced knowledge vault | [Download](https://obsidian.md/download) |

---

## Verification Commands (Contributors)

```powershell
# Backend, contract, infra template & repo hygiene suites
.\backend\.venv\Scripts\python.exe -m pytest tests\ backend\tests\ -v
.\backend\.venv\Scripts\ruff.exe check backend\

# Shell script lint
shellcheck infra\firewall\setup_ufw.sh infra\scripts\bootstrap_vps.sh infra\scripts\configure_vps.sh infra\backup\aura-backup.sh scripts\audit_vps.sh

# Flutter client analyze & tests
Set-Location client
flutter analyze
flutter test

# Secret hygiene check
gitleaks detect --source . --config .gitleaks.toml --verbose
```

---

## License

- **Public Educational Reference (This Repository):** **[MIT License](./LICENSE)** — inspect the architecture, threat model, protocol schemas, and self-hostable baseline, or fork it for learning and research.
- **Compiled End-User Installers:** Distributed free for personal use during Early Access under `EULA.txt` and `THIRD_PARTY_NOTICES.txt` (zero telemetry, zero ads). All runtime dependencies are 100% Free and Open-Source Software (FOSS).

---

## Release History & Citations

[^1]: Public MIT showcase vs. compiled binary releases: see [Latest Signed Release](https://github.com/Souhrid-Dey/AURA/releases/latest) and [AURA `v_0.7`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.7).
[^2]: Guided 6-step resumable Setup Wizard (`Option A` local `X25519` `cloud-init.yaml` + `client-peer.conf` and `Option B` Windows allowlisted SSH provisioning) plus startup update popup and translucent top ribbon live on the private build branch ahead of the next tagged release; current published binaries are [`AURA v_0.7`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.7).
[^3]: Three-option **Fast / Unfiltered / Deep** model trio, layered HKDF-SHA256 encryption, `Private/` Syncthing exclusion, and Local Self-Hosted option were introduced in [`AURA v_0.7`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.7).
[^4]: Dual-path Indic speech (`SraVaani 1.5` INT8 ONNX, `AI4Bharat Indic Parler-TTS` persona presets, `Kokoro-82M`, `Smart Turn v3.2`, 3-way barge-in) and the animated frameless orb were introduced in [`AURA v_0.5`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.5).
[^5]: Agent reliability core (FOSS fallback chain, SQLCipher TTL cache, `/undo`, Tier-1/Tier-2 HITL, scoped tokens, hash-chained audit log, zero-shell tool loop, grounding verifier, skills, scheduler, and Telegram bridge) shipped inside [`AURA v_0.7`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.7).
