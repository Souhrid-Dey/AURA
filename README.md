<div align="center">

<img src="./assets/branding/aura_orb_states.webp" width="240" height="240" alt="A.U.R.A Purple Neural Orb looping Idle, Listen, Think, and Speak"/>

# A.U.R.A — Autonomous Unified Reasoning Assistant

**Your private AI and second brain. Zero public APIs. Zero telemetry. 100% Free & Open-Source.**

[![License: MIT](https://img.shields.io/badge/License-MIT-0d9488.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab.svg)](https://www.python.org/downloads/)
[![Flutter](https://img.shields.io/badge/Flutter-Windows%20%7C%20Android-02569b.svg)](https://flutter.dev/)
[![Network: Pure WireGuard](https://img.shields.io/badge/Network-Pure%20WireGuard%20wg0-88171a.svg)](https://www.wireguard.com/)
[![100% FOSS](https://img.shields.io/badge/Dependencies-100%25%20FOSS-16a34a.svg)](#open-source-components--references)
[![Privacy: Zero Public HTTP](https://img.shields.io/badge/Exposure-Zero%20Public%20HTTP-111827.svg)](./SECURITY.md)

[**Download A.U.R.A**](#-download-aura-v_08) · [Setup Wizard](#-getting-started-in-3-steps) · [What A.U.R.A Demonstrates](#-what-aura-demonstrates) · [Architecture](./docs/ARCHITECTURE.md) · [FAQ](#-frequently-asked-questions) · [Release History](#-release-history--citations)

</div>

---

## Why A.U.R.A Exists

Every day, millions of people paste private journals, work notes, voice memos, and product specs into cloud assistants running on servers they do not control. Most "local AI" projects swing to the opposite extreme—forcing you to wrestle with Docker Compose files, terminal commands, port forwarding, and fragile scripts just to ask a question from your phone.

**A.U.R.A bridges that gap.** Built as both an everyday personal assistant and an open-architecture showcase spanning **LLM systems**, **applied ML & speech**, **security engineering**, **cross-platform real-time UI**, and **end-to-end product execution**, A.U.R.A runs a fast, expressive voice-and-text assistant inside an encrypted **Pure WireGuard** mesh that only your devices can reach. Your notes stay encrypted on disk. Your web searches run loopback-only without tracking or topic censorship. Models shift cleanly between **Fast**, **Unfiltered**, and **Deep** reasoning depending on the question—and if you prefer zero cloud hardware, a local self-hosted desktop option keeps everything on your own machine.

Ready to try it? **Install the latest signed release below.** Evaluating the system's architecture and engineering tradeoffs? Jump directly to [What A.U.R.A Demonstrates](#-what-aura-demonstrates) and [System Architecture](#-system-architecture).

---

## ⬇ Download A.U.R.A `v_0.8`

<sub>*Latest published release. Only the latest version offers direct binary downloads; older versions are linked strictly in [Release History & Citations](#-release-history--citations).*</sub>

| Platform | Direct Download | Scan to Download |
| :--- | :---: | :---: |
| **Windows 10 / 11 (x64)** | [**Download A.U.R.A `v_0.8` (`.exe`)**](https://github.com/Souhrid-Dey/AURA/releases/latest/download/AURA-Setup-win64.exe)<br/><sub>Ed25519 manifest + SHA-256 verified installer.</sub> | <img src="./assets/docs/qr-windows-latest.png" width="128" height="128" alt="QR code to download A.U.R.A Windows installer"/> |
| **Android (`arm64-v8a`)** | [**Download A.U.R.A `v_0.8` (`.apk`)**](https://github.com/Souhrid-Dey/AURA/releases/latest/download/AURA-android-arm64-v8a.apk)<br/><sub>~49 MB thin client; pairs privately over WireGuard.</sub> | <img src="./assets/docs/qr-android-latest.png" width="128" height="128" alt="QR code to download A.U.R.A Android APK"/> |

> **Open-Core Model:** This public MIT repository shares A.U.R.A's full architecture, threat model, protocol schemas, UI system, and self-hostable reference implementation for learning and evaluation. Compiled installers above add native-compiled backend packaging, guided setup, multilingual Indic speech support, layered encryption, and signed auto-updates.

---

## 🚀 Getting Started in 3 Steps

### 1. Download & Install
Scan the **Windows** or **Android** QR code above (or click the download link), install **A.U.R.A**, and open the app.

### 2. Follow the Guided Setup Wizard
On first launch, A.U.R.A walks you through a chronological, checkbox-driven **6-step Setup Wizard** with plain-English tooltips at every step:
1. **Path** — Pick *New User: Fresh Oracle Cloud VPS (Default)*, *Already Have a VPS*, *Add Device (6-Digit PIN)*, or *Local Self-Hosted (`>= 16 GB` RAM PC; `8 GB` Android phone acts as a thin client)*.
2. **Host Setup** — Generates a personalized `cloud-init.yaml` and WireGuard config on-device using real `X25519` keys (nothing leaves your device), runs allowlisted 1-tap SSH setup on Windows (zero arbitrary shell), or detects/pulls external components that cannot fit inside an installer (such as the optional Ollama runtime and model weights).
3. **Official WireGuard App** — Guides you through installing the free official WireGuard app, importing `client-peer.conf`, and verifying connectivity with **Test Connection**.
4. **Auth & Brain Mode** — Applies your Pairing Card JSON (or Bearer token + pinned Private CA certificate) and selects **Fast**, **Unfiltered**, or **Deep**.
5. **Integrations & Offline Voice Pack** — Links your Obsidian vault (with `Private/` exclusion), prompts you to download the compact SHA-256-verified offline voice/sentiment pack in-app, and exposes optional add-ons (read-only MCP tools, Telegram bridge, Indic speech, opt-in disk encryption).
6. **Review & Launch** — Launches A.U.R.A. **Lost connection or closed midway?** Restarting opens your normal **Home / Control Room** (never trapping you in the wizard) and places a **pending-setup badge on the Settings icon** so you can resume anytime.

### 3. Seamless Loading, Recovery & Automatic Updates
A.U.R.A uses pulsing **skeleton loaders**, a dotted **neural orb waiting indicator**, and inline **Error / Retry recovery cards** (plus global crash-widget recovery) across screens. On startup, it silently checks the Ed25519-signed release manifest, shows a **one-time update notification popup**, and leaves a subtle **semi-transparent matching-tone ribbon** at the top of the UI until you update or dismiss it.

<details>
<summary><b>For Developers & Self-Host Operators (Building From Source)</b></summary>

Manual CLI deployment instructions, `cloud-init.yaml`, loopback `SearXNG` Compose setup, `Syncthing` isolation, and automated VPS audits live in **[infra/RUNBOOK.md](./infra/RUNBOOK.md)** and **[docs/CONFIGURATION.md](./docs/CONFIGURATION.md)**. All runtime state (`.env`, `user_config.json`, `persona.md`, TLS certs, DBs, and vault notes) stays outside Git inside `AURA_DATA_DIR`.

</details>

---

## 🎯 What A.U.R.A Demonstrates

*Built end-to-end by **Souhrid Dey** as a privacy-first AI product and open-architecture engineering showcase.*

| Engineering & Product Pillar | Concrete **A.U.R.A** Evidence |
| :--- | :--- |
| **LLM Systems, Inference & Agentic Orchestration** | Streaming FastAPI/WebSocket orchestration across **Fast / Unfiltered / Deep** local LLMs (`qwen3:4b`, `gemma4-e4b-uncensored`, `gemma4-26b-a4b-uncensored` `Q4_K_M`, `deepseek-r1:14b`), `q8_0` KV-cache prefix ordering, GBNF structured JSON extraction, zero-shell bounded tool loop (`max_iterations=3`), Streamable-HTTP MCP client, declarative Markdown skills, and circuit-broken 100% FOSS fallback chains. |
| **Applied ML, Retrieval, Speech & Evaluation** | Hybrid Dense + native BM25 RRF retrieval (`FastEmbed` `bge-small-en-v1.5` + embedded `LanceDB`, [ADR 0001](./docs/adr/0001-lancedb-over-pgvector.md)), zero-torch pickle-free `SraVaani 1.5` INT8 Indic STT (**`CER 3.69%`, `WER 14.43%`, `RTF 0.227`** across 10 languages/dialects), `Smart Turn v3.2` (**`8.68 MB`, `18.47 ms` avg CPU / `0.00231` RTF**), on-device `DistilBERT GoEmotions` INT8 sentiment, `46`-case offline golden eval harness, and documented negative-result analysis from Kaggle `Indic Parler-TTS` v2 fine-tuning. |
| **Security, Privacy & Distributed Systems** | Zero-public-exposure Pure WireGuard (`wg0`) architecture, constant-time scoped Bearer auth + anti-CSWSH, DNS-pinned SSRF firewall, symlink/conflict vault jails, PBKDF2-256k `SQLCipher` + HKDF-SHA256 encrypted cache/`/undo` (`AES-256-GCM`), hash-chained `audit_log`, Nuitka `.pyd` native packaging + obfuscated Flutter AOT, Ed25519 signed manifests, and real binary RE auditing. |
| **Product Strategy, UX & End-to-End Shipping** | Open-core distribution model (MIT public architecture showcase vs. signed commercial installers), 6-step resumable zero-terminal Setup Wizard with interrupt-safe Home fallback, 6-month Early Access funnel (`freeLocal` post-trial tier, zero telemetry), non-intrusive translucent update ribbon, and tiered human-in-the-loop safety UX (Tier-1 auto-allow + `/undo` vs. Tier-2 Approve/Deny). |
| **Cross-Platform Client & Real-Time UI** | Windows & Android Flutter app with dual background `Isolate` voice pipelines, 3-way barge-in, 60 FPS particle orb + dotted status badges, OLED/Studio Light themes, pulsing skeletons + error/retry recovery, bundled Windows engine launcher, and CI-gated release automation. |

---

## Interface Walkthrough

| View | Preview | What It Shows |
| :--- | :---: | :--- |
| **Control Room (Windows + Android)** | <img src="./assets/docs/control-room-both.png" width="640" alt="A.U.R.A Control Room on Windows and Android"/> | Unified command strip with **Fast**, **Unfiltered**, **Deep**, Vault RAG, Unfiltered Web, Temp Chat, Remember, Recall Memory, Summarize, Push to Note, Vault & Syncthing, and History. |
| **Talk Mode (Listening + Voice Wave)** | <img src="./assets/docs/talk-listening.png" width="640" alt="A.U.R.A Talk Mode Listening with Purple Neural Orb and Voice Wave Bar"/> | Frameless **Purple Neural** particle orb (`230` dots, continuous Idle ↔ Listen ↔ Think ↔ Speak blending) paired with the live 11-bar voice-wave indicator. |
| **Chat Mode (Header + Mini Orb)** | <img src="./assets/docs/chat-view.png" width="520" alt="A.U.R.A Chat View with Matching Mini Orb"/> | Matching borderless mini orb beside both `A.U.R.A` and the latest reply, plus Copy, Speak Aloud, Pin Memory, Save to Vault, Regenerate, Undo toast, Grounding badge, and file attachments. |
| **Voice Presets & Tuning** | <img src="./assets/docs/settings-voice.png" width="520" alt="A.U.R.A Voice Presets and Tuning"/> | `Warm Natural`, `Calm & Concise`, `Crisp Assistant`, and `Deep Studio` presets with Speed, Pitch, global dictation hotkey (`Ctrl+Space`), and voice engine selection. |
| **Vault, Syncthing & MCP** | <img src="./assets/docs/settings-vault-mcp.png" width="520" alt="A.U.R.A Obsidian Vault, Syncthing and Add MCP"/> | Obsidian vault linking, private WireGuard **Syncthing** sync status, and read-only **+ Add MCP** connector management. |

---

## Core Capabilities

- **Three Reasoning Modes (`Fast` · `Unfiltered` · `Deep`):** `qwen3:4b` (**Fast**), `gemma4-e4b-uncensored` (**Unfiltered**), and `gemma4-26b-a4b-uncensored` `Q4_K_M` (**Deep**, with `deepseek-r1:14b` / `12B` fallback on 16–23 GB local hosts), session-sticky Deep routing, and `"Swapping to …"` status pills.
- **Dual-Path Multilingual Voice Engine:** Compact SHA-256-pinned offline baseline (`Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs`, `DistilBERT GoEmotions int8`) runs inside dual Dart `Isolate`s out of the box. Larger Indic and neural voice models (**SraVaani 1.5 INT8**, **Kokoro-82M**, **AI4Bharat Indic Parler-TTS** with 6 persona presets, and **Smart Turn v3.2**) stay **off until enabled** to keep default downloads compact and idle VPS RAM near zero.
- **Encrypted Second-Brain Memory & Multi-Format Vault:** Embedded `LanceDB` (Dense + BM25 RRF) + `FastEmbed` indexes `.md`, `.txt`, `.csv`, and bounded `.pdf` files inside a strict vault jail, while `SQLCipher` (PBKDF2-HMAC-SHA512, `256k` iterations) stores temporal cross-session facts, preferences, and Core Profile context. `#private` notes and `Private/` folders stay excluded.
- **Resilient Agent Core, HITL Safety & Channels:** Circuit-broken 100% FOSS fallback chain, HKDF-SHA256 encrypted `cache.db` and `AES-256-GCM` `/undo` snapshots outside Syncthing, Tier-1 auto-allow *only* for new/append vault notes, Tier-2 Approve/Deny banners for overwrites/deletes/schedules/outbound sends, zero-shell tool loop + Streamable-HTTP MCP client, deterministic grounding verifier, declarative Markdown skills, cron scheduler, sleep consolidation, and optional outbound Telegram long-polling plus [guided WhatsApp self-connect](./docs/GUIDES/WHATSAPP_SELF_CONNECT.md).
- **Unfiltered Answers + Strict Host Sandboxing:** Loopback `SearXNG` runs with `safesearch=0` and zero topic censorship, while pre-connect DNS-pinned SSRF guards, symlink jails, anti-CSWSH checks, and `<external_data trust="untrusted_data">` delimiters protect the host.

---

## System Architecture

Every backend component binds strictly to loopback (`127.0.0.1`) or the encrypted WireGuard interface (`10.100.0.1`). Zero HTTP, LLM, database, or sync GUI ports face the public internet.

```mermaid
flowchart LR
    subgraph Clients["Private Devices (Windows & Android)"]
        WIN["Windows Desktop\nwg0: 10.100.0.2/32\n(Bundled Local Engine + Voice + Auto-Update Ribbon)"]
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

## ❓ Frequently Asked Questions

**What is A.U.R.A?**
A.U.R.A (Autonomous Unified Reasoning Assistant) is a self-hosted, open-source-powered personal AI and encrypted second-brain assistant for Windows and Android. It connects exclusively over a private Pure WireGuard (`wg0`) tunnel to your own ARM64 VPS or desktop PC, combining local LLM inference (`Ollama`), hybrid Markdown/PDF retrieval (`LanceDB`), unfiltered web search (`SearXNG`), and offline voice interaction with zero telemetry or public API exposure.

**How does A.U.R.A keep personal notes and voice data private?**
All backend services bind strictly to `127.0.0.1` or `10.100.0.0/24` with zero public HTTP ports. Data at rest is protected by PBKDF2-HMAC-SHA512 (256k) `SQLCipher`, HKDF-SHA256 encrypted caches and `/undo` snapshots (`AES-256-GCM`), `Private/` Syncthing exclusion, opt-in `LUKS2`, and asymmetric `age -R` backups whose private decryption key stays offline.

**Why does A.U.R.A use embedded LanceDB instead of pgvector?**
Embedded `LanceDB` eliminates a separate PostgreSQL daemon on constrained 24 GB ARM64 hosts, bundles cleanly inside standalone Windows builds, and provides native Rust BM25 + dense vector Reciprocal Rank Fusion in a single connection. See [ADR 0001: LanceDB over pgvector](./docs/adr/0001-lancedb-over-pgvector.md).

**How does A.U.R.A compare to cloud AI assistants?**

| Dimension | Cloud AI Assistants | A.U.R.A |
| :--- | :--- | :--- |
| Data Ownership | Processed on vendor servers | Encrypted on your devices / self-hosted VPS |
| Network Exposure | Public SaaS API & accounts | Pure WireGuard (`wg0`), zero public HTTP ports |
| Model Flexibility | Fixed vendor models & filters | Local **Fast**, **Unfiltered**, and **Deep** FOSS models |
| Telemetry & Ads | Usage tracking / subscription gates | Zero telemetry, zero ad SDKs, free local core |
| Voice Privacy | Audio uploaded to cloud APIs | Offline-first on-device VAD/STT/TTS/sentiment |

---

## Security Controls & Verification

- **Zero Public Exposure & Fail-Closed Config:** Rejects `0.0.0.0` binds, enforces Private-CA TLS + >= 16-char DB keys outside localhost, blocks browser `Origin` headers on `/ws/chat` (anti-CSWSH), and verifies constant-time SHA-256 Bearer tokens.
- **Hardened Supply Chain & Binary Hygiene:** `aura_core` compiles to a native C extension (`.pyd`) via Nuitka (`--python-flag=no_docstrings --python-flag=no_asserts`) with fail-closed `.py/.pyc/.pyo/.pyi/.c` leak checks; Flutter ships obfuscated AOT builds (`--obfuscate --split-debug-info`) inside neutral CI checkout paths (`path: app`), R8 shrinking, `allowBackup="false"`, zero debug symbols in public assets, Ed25519 signed release manifests, SHA-pinned Node-24 GitHub Actions, and `gitleaks` secret scanning.

See **[SECURITY.md](./SECURITY.md)** and **[docs/THREAT_MODEL.md](./docs/THREAT_MODEL.md)** for full trust boundaries and disclosure instructions.

---

## Open-Source Components & References

| Component | Role | Links |
| :--- | :--- | :--- |
| **Ollama** | Local LLM runtime (**Fast**, **Unfiltered**, **Deep**) | [Download](https://ollama.com/download) · [Docs](https://github.com/ollama/ollama/tree/main/docs) |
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

- **Public Educational Reference (This Repository):** **[MIT License](./LICENSE)** — ideal for recruiters, researchers, and learners inspecting or forking the architecture and reference implementation. *(Optional upgrade to **Apache-2.0** adds an explicit patent grant and brand/trademark separation without affecting portfolio openness.)*
- **Compiled End-User Installers:** Distributed free for personal use during Early Access under `EULA.txt` (`0.8.0`) and `THIRD_PARTY_NOTICES.txt` (zero telemetry, zero ads; companion tools downloaded separately stay governed by their own FOSS licenses). No GPL copyleft is linked into the closed binary.

---

## 📜 Release History & Citations

*Chronological record of published A.U.R.A milestones. Direct binary downloads are maintained exclusively for the latest release above.*

| Version | Date | Key Additions & Architectural Milestones |
| :--- | :--- | :--- |
| [**`A.U.R.A v_0.1`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.1) | 2026-12-15 | Initial clean public baseline: FastAPI orchestrator, Pure WireGuard (`wg0`) architecture, SQLCipher, LanceDB RAG, DNS-pinned SearXNG, Flutter client scaffold, and schema contracts. |
| [**`A.U.R.A v_0.2`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.2) | 2026-12-16 | Hologram particle orb UI, persistent 2nd-brain memory (`MemoriesSheet`, `/remember`, `/nomem`), multi-format vault ingestion (`.md/.txt/.csv/.pdf`), and hybrid Dense+BM25 RRF retrieval. |
| [**`A.U.R.A v_0.4`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.4) | 2026-12-22 | Frameless **Purple Neural** orb, OLED Void / Studio Light UI overhaul, Control Room, voice presets & `Ctrl+Space` global hotkey, read-only **+ Add MCP**, and first Windows/Android installers. |
| [**`A.U.R.A v_0.4.1`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.4.1) | 2026-12-22 | Android R8 ProGuard fix, hybrid Nuitka `.pyd` + PyInstaller packaging (~13 min vs. 45 min timeout), and fail-closed source-leak verification. |
| [**`A.U.R.A v_0.4.2`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.4.2) | 2026-12-23 | SHA-pinned Node-24 CI workflows, automated `PUBLIC_RELEASE_TOKEN` release mirroring, Valkey removal from SearXNG, and extended static hygiene cleanup. |
| [**`A.U.R.A v_0.5`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.5) | 2026-12-23 | Dual-path Indic speech (`SraVaani 1.5` INT8 ONNX, base `AI4Bharat Indic Parler-TTS` w/ 6 persona presets, `Kokoro-82M`, `Smart Turn v3.2`, 3-way barge-in) and smooth animated WebP hero. |
| [**`A.U.R.A v_0.7`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.7) | 2026-12-28 | Consolidated agent reliability core (FOSS fallback chain, `/undo`, Tier-1/Tier-2 HITL, scoped tokens, audit hash chain, zero-shell tool loop, grounding verifier, skills, scheduler, Telegram bridge), **Fast / Unfiltered / Deep** trio, HKDF-SHA256 encryption, `Private/` exclusion, **ADR 0001**, Local Self-Hosted option, and `46`-case CI golden eval. |
| [**`A.U.R.A v_0.8`**](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.8) *(Latest)* | 2026-12-29 | 6-step resumable Setup Wizard (`Option A` local `X25519` `cloud-init.yaml` + `Option B` Windows allowlisted SSH), interrupt-safe Home launch w/ Settings pending badge, startup Ed25519 update popup + semi-transparent top ribbon, Windows bundled `engine/aura-engine.exe` supervisor + in-app Ollama check/pull, skeleton/orb/retry UX kit + `ErrorWidget` recovery, Nuitka `--python-flag=no_asserts`, neutral CI checkout path, `engine/` in portable `.zip`, and canonical permanent QR downloads. |
