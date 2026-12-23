<div align="center">

<img src="./assets/branding/aura_orb_128.png" width="96" height="96" alt="AURA Frameless Purple Neural Dot Orb"/>

# AURA — Autonomous Unified Reasoning Assistant

**100% Free & Open-Source · Self-Hosted · Private Mesh · Dual-Mode Voice & Text AI**

[![License: MIT](https://img.shields.io/badge/License-MIT-0d9488.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab.svg)](https://www.python.org/downloads/)
[![Flutter 3.x](https://img.shields.io/badge/Flutter-Windows%20%7C%20Android-02569b.svg)](https://flutter.dev/)
[![Network: Pure WireGuard](https://img.shields.io/badge/Network-Pure%20WireGuard%20wg0-88171a.svg)](https://www.wireguard.com/)
[![100% FOSS](https://img.shields.io/badge/Dependencies-100%25%20FOSS-16a34a.svg)](#official-downloads--documentation)
[![Privacy: Zero Public API](https://img.shields.io/badge/Exposure-Zero%20Public%20HTTP-111827.svg)](./SECURITY.md)

[Architecture](./docs/ARCHITECTURE.md) · [User Guide](./docs/USER_GUIDE.md) · [Customization (Zero Repo Edits)](./docs/CONFIGURATION.md) · [VPS Runbook](./infra/RUNBOOK.md) · [Threat Model](./docs/THREAT_MODEL.md) · [Security Policy](./SECURITY.md) · [Contributing](./CONTRIBUTING.md)

</div>

---

## Overview

**AURA** is a private, self-hosted personal AI and knowledge-base assistant engineered around **zero public exposure**, **100% open-source software**, and **sub-second voice responsiveness**. Your desktop and Android devices talk exclusively over an encrypted **Pure WireGuard (`wg0`)** tunnel to your own backend orchestrator, which pairs dual local LLMs (Preset C `qwen3:4b` + `deepseek-r1:14b`, or Preset D Dual-Gemma 4) with your synced Markdown/PDF notes (`LanceDB` + `FastEmbed`), unfiltered self-hosted web search (`SearXNG`), and AES-256 encrypted conversation history (`SQLCipher` PBKDF2-256k).

Voice capture (`Silero-VAD`), speech recognition (`Moonshine int8`), emotion detection (`DistilBERT GoEmotions int8`), and text-to-speech (`VITS vits-ljs` default, optional `Kokoro-82M`) all execute **directly on your client device** inside dedicated background isolates—meaning zero audio ever leaves your device to third-party servers. An **opt-in dual-path Indic speech pack** (`v_0.4.2`, `speech_enabled=False` by default) adds zero-torch pickle-free **`SraVaani 1.5` INT8** STT (`wg0` VPS CPU fallback), **`AI4Bharat Indic Parler-TTS`**, and **`Smart Turn v3`** end-of-turn detection across 10 languages/dialects.

---

## UI Preview & Walkthrough (`AURA v_0.4.2`)

| View | Preview | What It Shows |
| :--- | :---: | :--- |
| **Control Room (Windows + Android)** | <img src="./assets/docs/control-room-both.png" width="640" alt="AURA Control Room on Windows and Android"/> | Full **Control Room** side-by-side on Desktop and Mobile with `Fast`, `Deep`, `Vault RAG`, `Unfiltered Web`, `Unfiltered Answer`, `Temp Chat`, `Remember`, `Recall Memory`, `Summarize`, `Push to Note`, `Vault & Syncthing`, and `History` |
| **Talk Mode (Listening + Rainbow Wave)** | <img src="./assets/docs/talk-listening.png" width="640" alt="AURA Talk Mode Listening with Purple Neural Orb and Rainbow Voice Wave"/> | Expanded **Purple Neural** orb with seamless state transitions, live mic pulse, and v4 rainbow voice-wave bar showing active listening |
| **Chat Mode (Header + Mini Orb)** | <img src="./assets/docs/chat-view.png" width="520" alt="AURA Chat View with Matching Mini Orb"/> | Matching borderless mini orb beside both `AURA` in the header and the latest reply, plus Copy, Speak, Push to Note, Regenerate, and real file attachments |
| **Voice Tuning & Presets** | <img src="./assets/docs/settings-voice.png" width="520" alt="AURA Voice Presets and Tuning"/> | `Warm Natural`, `Calm & Concise`, `Crisp Assistant`, and `Deep Studio` presets with Speed, Pitch, global hotkey (`Ctrl+Space`), and opt-in offline **Kokoro-82M** neural voices |
| **Vault, Syncthing & MCP** | <img src="./assets/docs/settings-vault-mcp.png" width="520" alt="AURA Obsidian Vault, Syncthing and Add MCP"/> | Obsidian Vault linking, private WireGuard **Syncthing** sync toggle, and working **+ Add MCP** connector form (read-only enforced by default) |

---

## Special Features

- **4 Modes & Seamless Purple Neural Orb:** Switch smoothly between **Control Room**, **Talk** (Speech ↔ Speech), **Answer** (Text → Speech), and **Chat** (Text ↔ Text / Mic) with continuously blended Idle ↔ Listen ↔ Think ↔ Speak transitions, a matching borderless header/chat mini orb, and a rainbow voice-wave bar showing live mic & speech activity.
- **Personalize Without Editing Source Code:** Open **Settings** to customize Dark OLED / Studio Light, your name and response instructions, the **Factful ↔ Creative** slider, **Voice Presets** (`Warm Natural`, `Calm & Concise`, `Crisp Assistant`, `Deep Studio`), Speed/Pitch, global dictation hotkey (`Ctrl+Space` default), WhatsApp-style Tap/Hold mic behavior, and optional Keystore/DPAPI external API keys.
- **Persistent "2nd Brain" Cross-Session Memory & Multi-Format Vault:** Encrypted SQLCipher + hybrid `LanceDB` (vector + BM25) memory extracts durable user facts, preferences, decisions, and episodic summaries automatically across sessions. Pin memories instantly via **`/remember <fact>`** or the **Brain (`2nd Brain Memories`)** drawer, skip storage/recall cleanly with **`/nomem`**, and index **`.md`**, **`.txt`**, **`.csv`**, and **`.pdf`** (`pypdf`) files in your synced Obsidian vault.
- **Dual-Mode LLM Orchestration (Preset C & Preset D) + Inline Directives:** Co-hosts **Preset C** (`qwen3:4b` `think: false` + `deepseek-r1:14b` `think: true`) or **Preset D** (Dual-Gemma 4 with swap-safe `turn_model` reuse + `<|channel>thought` stripping) via Ollama (`q8_0` KV cache). Supports inline `/fast`, `/deep`, `/remember`, `/nomem`, and `#folder` prompt directives, KV-cache-friendly prompt ordering, and idle summarization.
- **Opt-In Dual-Path Indic Speech Stack (`v_0.4.2`, `speech_enabled=False` Default):** Zero-torch, pickle-free **`SraVaani 1.5` INT8 ONNX** (`476 MB`, verified 25-clip CPU eval: `CER 3.69%`, `WER 14.43%`, `RTF 0.227`) + **`Kokoro-82M`** (`en`) / base **`AI4Bharat Indic Parler-TTS`** with 6 original delivery persona presets + **`Smart Turn v3`** (`8.68 MB`, `18.47 ms` avg CPU) and 3-way barge-in across `en`, `hinglish`, `hi`, `bn`, `mr`, `kn`, `gu`, `bho`, `mai`, and `mag`.
- **Hybrid BM25 + Vector Vault RAG:** Combines `FastEmbed` dense cosine similarity and native Rust `LanceDB` BM25 full-text search via Reciprocal Rank Fusion (`rag_min_score` cutoff, frontmatter tags, and heading breadcrumbs).
- **Non-Blocking Dual Voice Isolates & Mic VU / Push-to-Talk:** Dedicated STT (`Silero-VAD` + `Moonshine tiny-en`) and TTS (`VITS vits-ljs` default, optional `kokoro` profile) isolates eliminate TTS stalls during Option A speaker gating, Headphones barge-in, live Mic VU metering, real-time RMS mouth synchronization, or hold-for-Push-to-Talk.
- **Rich Markdown, Code Copy, Auto-Reconnect & Obsidian Dark Default:** Pure-Dart FOSS Markdown renderer with one-tap code copying, AppBar connection pill with exponential-backoff WebSocket reconnect, Obsidian **Purple / Black / White** dark default with Light toggle, Turn-1 auto chat titles, and Pairing Card import.
- **On-Device Emotion Awareness + `Raw Tone` Bypass:** DistilBERT GoEmotions (`int8`) adapts delivery tone (`neutral`, `stressed`, `excited`, `frustrated`) locally without distorting facts—or toggle **Raw Tone** to bypass style adaptation altogether.
- **Unfiltered Answers + Strict Execution Sandboxing:** Retrieval sandboxes (`Vault RAG` traversal/symlink jail, `SearXNG` pre-connect SSRF blocklist, `<external_data trust="untrusted_data">` delimiters, zero LLM shell tools) protect your host without adding content censorship or SafeSearch distortion (`safe_search: 0`).
- **Customize Without Editing Source Code:** Tune models, context budgets, RAG counts, custom AI instructions (`persona.md`), and default client voice speed externally under your local runtime directory (`%LOCALAPPDATA%\AURA-dev` / `/opt/aura`) or inside the in-app **Connection & Keys** panel.

---

## System Architecture & Network Topology

Every infrastructure component binds strictly to loopback (`127.0.0.1`) or the encrypted WireGuard hub IP (`10.100.0.1`). No HTTP, LLM, database, or sync management port is ever exposed to the public internet.

```mermaid
flowchart LR
    subgraph Clients["Private Devices (On-Device Voice & Sentiment)"]
        WIN["Windows App\nwg0: 10.100.0.2/32\n(Silero VAD · Moonshine · VITS · GoEmotions)"]
        AND["Android APK\nwg0: 10.100.0.3/32\n(Silero VAD · Moonshine · VITS · GoEmotions)"]
    end

    subgraph Mesh["Pure WireGuard Tunnel (UDP 51820 · PreSharedKey · MTU 1280)"]
        WG["wg0 Encrypted Mesh\n10.100.0.0/24"]
    end

    subgraph VPS["ARM64 Linux Host (4 OCPU / 24 GB RAM)"]
        API["FastAPI Orchestrator\n10.100.0.1:8443 (wss:// · Bearer · Anti-CSWSH)"]
        SYNC["Syncthing Vault Sync\n10.100.0.1:22000 (Relays/Discovery OFF)"]
        OLL["Ollama Preset C / D\n127.0.0.1:11434\n(qwen3:4b + deepseek-r1:14b | Gemma 4)"]
        SEARX["SearXNG Docker (No Valkey)\n127.0.0.1:8080 (safesearch=0 · limiter=false)"]
        DB["AES-256 SQLCipher + LanceDB\n/opt/aura/data"]
        VAULT["Markdown Vault\n/opt/aura/vault"]
        BACKUP["Daily age -R Public-Key Backup\n/opt/aura/backups/*.tar.gz.age"]
    end

    WIN <--> WG
    AND <--> WG
    WG <-->|"wss:// (Private CA)"| API
    WG <-->|"Vault Sync"| SYNC
    API --> OLL
    API -->|"SSRF Guard"| SEARX
    API --> DB
    SYNC --> VAULT
    API --> VAULT
    DB --> BACKUP
    VAULT --> BACKUP
```

---

## Request & Voice Processing Workflow

```mermaid
flowchart TD
    IN{"Input Mode"} -->|Typed Text| TXT["User Text Prompt"]
    IN -->|Microphone| MIC["16 kHz PCM Stream"]
    MIC --> GATE{"Option A Mic Gate"}
    GATE -->|"Open-Speaker TTS Active"| DROP["Drop Audio Frames"]
    GATE -->|"Idle or Headphones Full-Duplex"| VAD["Silero-VAD (Speech Segment)"]
    VAD --> STT["Moonshine tiny-en int8"]
    STT --> TXT
    TXT --> SENT{"Raw Tone OFF?"}
    SENT -->|Yes| EMO["GoEmotions INT8 -> 4 Buckets"]
    SENT -->|No| NEUT["neutral"]
    EMO --> WSS["TLS-Pinned WSS -> /ws/chat"]
    NEUT --> WSS
    WSS --> AUTH["Bearer SHA-256 + Anti-CSWSH Origin Check"]
    AUTH --> CTX["Concurrent Vault Hybrid RAG, 2nd-Brain Memory & DNS-Pinned SearXNG"]
    CTX --> ROUTE{"Router (/fast · /deep · /remember · /nomem · #folder)"}
    ROUTE -->|"Fast / Voice"| FAST["qwen3:4b (think: false)"]
    ROUTE -->|"Deep / Complex"| DEEP["deepseek-r1:14b (think: true)"]
    FAST --> STREAM["Stream thinking_delta + content_delta + fence-safe sentence_ready"]
    DEEP --> STREAM
    STREAM --> OUT{"Voice Output Enabled?"}
    OUT -->|No| UI["FOSS Markdown + Copy Code + Thinking Drawer + Docked Hologram Orb"]
    OUT -->|Yes| NORM["tts_normalizer (Strip MD, Expand Numbers)"]
    NORM --> TTS["VITS TTS Isolate"]
    TTS --> PLAY["QueuedAudioPlayer (30 ms RMS Envelope + Hologram Mouth Sync)"]
```

---

## Resource Budget (24 GB ARM64 Reference Host)

| Component | Configuration | Typical Memory Footprint |
| :--- | :--- | :--- |
| Fast LLM | `qwen3:4b` (`think: false`, `keep_alive: -1`, `num_ctx: 4096`) | ~3.3 GB |
| Deep LLM | `deepseek-r1:14b` (`think: true`, `keep_alive: 30m`, `q8_0` KV cache) | ~9.5 GB |
| Orchestrator + RAG | Python FastAPI + `FastEmbed` (`BAAI/bge-small-en-v1.5`) + `LanceDB` + `SQLCipher` | ~1.0 GB |
| Search Stack | `SearXNG` (`mem_limit: 512m`, loopback-only `limiter: false`, Valkey removed) | ~0.5 GB |
| Sync & Tunnel | `Syncthing` + `wg0` + Linux OS + `zram` swap headroom | ~0.5 GB |
| **Total Co-Resident** | **All services warm simultaneously** | **~14.8 GB / 24 GB (~9.2 GB free)** |

---

## Quick Setup (Zero Changes to Repo Files)

Everything runtime-related (`.env`, TLS certs, encrypted DBs, WireGuard keys, vault files, custom `persona.md`) lives **outside** Git so updating AURA never creates merge conflicts or exposes secrets.

### Path A: Try Locally on Windows (`127.0.0.1:8443`)

1. **Pull the two local models in Ollama:**
   ```powershell
   ollama pull qwen3:4b
   ollama pull deepseek-r1:14b
   ```
2. **Run the automated setup wizard** (creates `%LOCALAPPDATA%\AURA-dev`, TLS certificates, encrypted DB key, Bearer token + hash, `.env`, and starter user override files without modifying any tracked file):
   ```powershell
   .\scripts\setup_local.ps1
   ```
   Copy the **AURA Local Pairing Card** (`Server Base URL`, `Device Bearer Token`, and `Pinned Private CA` path) printed at the end.
3. **Start the local backend:**
   ```powershell
   .\scripts\run_backend_dev.ps1
   ```
4. **Launch the Windows Flutter client** (`client\build\windows\x64\runner\Release\AURA.exe`, or `Set-Location client; flutter run -d windows`).
5. **Pair once in-app:** Click the **Shield** icon (`Connection & Keys`), paste your token and CA certificate (`%LOCALAPPDATA%\AURA-dev\certs\ca.crt`), tap **Save Secure Credentials & Defaults**, then click **Download Models** on the top banner to fetch and SHA-256 verify all 11 offline voice/sentiment models.

### Path B: Deploy to Your ARM64 Linux VPS (`Pure WireGuard`)

Follow the complete production guide in **[infra/RUNBOOK.md](./infra/RUNBOOK.md)**:
1. Lock Oracle Cloud / VPS ingress strictly to `UDP 51820` (WireGuard) + `TCP 22` (SSH).
2. Run `sudo bash infra/scripts/bootstrap_vps.sh` to provision non-root `aura`/`syncthing` accounts, `/opt/aura/*`, `zram`, Ollama tuning, and Preset C models.
3. Run `sudo bash infra/scripts/configure_vps.sh` to generate WireGuard `wg0.conf`, Private CA / TLS certificates, device token hashes, `.env`, and an operator **Pairing Card JSON** (outside Git). Apply `infra/firewall/setup_ufw.sh` and import the Pairing Card inside AURA **Settings -> Import Pairing Card JSON**.
4. Start digest-pinned `SearXNG` (`infra/search/docker-compose.yml`), `aura-backend.service`, `syncthing@syncthing.service`, and `aura-backup.timer` (or bootstrap fresh Oracle ARM64 VMs via idempotent `infra/cloud-init.yaml`).
5. Run `sudo bash scripts/audit_vps.sh` to audit ports, CSWSH rejection, auth, SSRF tests, permissions, and memory headroom.

---

## How to Use AURA (Everyday Guide)

For a full illustrated walkthrough, see **[docs/USER_GUIDE.md](./docs/USER_GUIDE.md)**.

| Control | What It Does in Plain Language |
| :--- | :--- |
| **Shield Icon (`Connection & Keys`)** | Import a Pairing Card JSON or enter your VPS URL, device Bearer token, Private CA cert, theme preference, and defaults safely in Windows DPAPI / Android Keystore. |
| **Brain Icon (`2nd Brain Memories`)** | Browse, filter (`Facts`, `Episodic`, `Preferences`), manually pin, or forget cross-session memories stored in encrypted SQLCipher + LanceDB. |
| **Theme Icon (Sun / Moon) & Status Pill** | Switch between the Obsidian **Purple/Black/White** dark theme (default) and light mode, and monitor live `Connected` / `Reconnecting` / `Offline` status. |
| **Mic Button (Tap or Hold)** | Tap to toggle hands-free voice listening with live orb cyan glow and VU meter, or **long-press / hold** for instant Push-to-Talk. |
| **`/fast`, `/deep`, `/remember`, `/nomem`, `#folder`** | Inline shortcuts: force Fast/Deep model, instantly pin a persistent 2nd-brain fact (`/remember`), bypass memory recall & storage (`/nomem`), or scope Vault RAG (`#infra/vpn`). |
| **Top-Left Menu (`Sessions Drawer`)** | Start a **New Chat**, switch back to any previous conversation, or delete old chats. |
| **`Text ↔ Text` / `Text → Speech` / `Speech → Text` / `Speech ↔ Speech`** | Choose whether you type or talk, and whether AURA only prints replies or speaks them aloud. |
| **`Auto` / `Fast` / `Deep`** | **Auto** gives quick answers for casual chat/voice and triggers deep reasoning for analysis/code/math. Use **Fast** or **Deep** to force either model. |
| **`Vault RAG`** | Searches your private Markdown notes before answering and shows cited note badges. |
| **`Web Search`** | Searches your self-hosted SearXNG engine with zero SafeSearch filtering and cites sources. |
| **`Raw Tone`** | Skips on-device mood conditioning so responses use a completely neutral, unadapted tone. |
| **`Headphones`** | Leave **OFF** on laptop/phone speakers (automatically mutes mic during speech playback so AURA cannot hear itself). Turn **ON** with headphones to interrupt mid-sentence just by speaking. |
| **`Stop` Button** | Immediately stops audio playback and cancels the current model generation mid-stream. |
| **`Save to Vault`** | Saves any helpful answer as a clean Markdown file directly inside your synced `vault/inbox/`. |

---

## Official Downloads & Documentation

| Tool / Model | Purpose | Official Links |
| :--- | :--- | :--- |
| **Ollama** | Local LLM runtime (`qwen3:4b`, `deepseek-r1:14b`) | [Download](https://ollama.com/download) · [Docs](https://github.com/ollama/ollama/tree/main/docs) |
| **WireGuard** | Encrypted peer-to-peer mesh VPN (`wg0`) | [Install](https://www.wireguard.com/install/) · [Quick Start](https://www.wireguard.com/quickstart/) |
| **Python 3.12** | Backend orchestrator runtime (`aura_core`) | [Download](https://www.python.org/downloads/) · [Docs](https://docs.python.org/3.12/) |
| **Flutter SDK** | Cross-platform Windows & Android UI | [Install](https://docs.flutter.dev/get-started/install) · [Docs](https://docs.flutter.dev/) |
| **Docker Engine & Compose** | Isolated `SearXNG` container stack (no Valkey) | [Install](https://docs.docker.com/engine/install/) · [Compose Docs](https://docs.docker.com/compose/) |
| **SearXNG** | Unfiltered privacy-respecting metasearch engine | [Docs](https://docs.searxng.org/) · [GitHub](https://github.com/searxng/searxng) |
| **Syncthing** | Decentralized peer-to-peer Markdown vault sync | [Downloads](https://syncthing.net/downloads/) · [Docs](https://docs.syncthing.net/) |
| **age** | Simple modern asymmetric file encryption for backups | [Releases](https://github.com/FiloSottile/age/releases) · [Docs](https://github.com/FiloSottile/age) |
| **SQLCipher** | AES-256 encrypted SQLite conversation storage | [GitHub](https://github.com/sqlcipher/sqlcipher) · [Docs](https://www.zetetic.net/sqlcipher/documentation/) |
| **sherpa-onnx & Voice Models** | `Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs` | [Docs](https://k2-fsa.github.io/sherpa/onnx/) · [Moonshine](https://huggingface.co/csukuangfj/sherpa-onnx-moonshine-tiny-en-int8) · [VITS](https://huggingface.co/csukuangfj/vits-ljs) |
| **GoEmotions ONNX** | On-device INT8 sentiment classification (`Cohee`) | [HuggingFace Model](https://huggingface.co/Cohee/distilbert-base-uncased-go-emotions-onnx) |
| **FastEmbed (`bge-small-en-v1.5`)** | 384-dim CPU vector embeddings + `LanceDB` | [FastEmbed](https://github.com/qdrant/fastembed) · [LanceDB](https://lancedb.github.io/lancedb/) |
| **Obsidian** *(optional)* | Markdown editor for your synced knowledge vault | [Download](https://obsidian.md/download) · [Help](https://help.obsidian.md/) |

---

## Security Considerations & Automated Checks

Security is enforced in code—not by convention alone:
- **Zero Wildcard Listening:** `AuraSettings` throws `ConfigSecurityError` on `0.0.0.0` or non-loopback/non-`wg0` binds, and requires Private-CA TLS + >= 16-char DB keys outside localhost.
- **Anti-CSWSH & Constant-Time Auth:** WebSocket upgrades reject any browser `Origin` header (`HTTP 403` / `4003`) and hash/compare Bearer tokens using constant-time verification.
- **Pre-Connect DNS-Pinned SSRF Firewall:** Every outbound web fetch validates resolved DNS IPs pre-connect and across redirects (`127.0.0.0/8`, RFC1918, `169.254.169.254`, `wg0`), pins connections directly to the validated IP with TLS SNI preservation against DNS rebinding, and rejects non-text MIME types early.
- **SQLCipher Hardening & Verified Backups:** Enforces PBKDF2-HMAC-SHA512 (`kdf_iter = 256000`), `PRAGMA secure_delete = ON`, POSIX `cipher_memory_security`, integrity-checked `aura_core backup --dest` snapshots, per-IP auth rate limiting, per-WS concurrency caps, hot-reloadable token files, and optional mTLS (`AURA_TLS_CLIENT_CA`).
- **Pickle-Free Speech Models & SHA-256 Pinned Downloads:** All runtime ONNX/vocab downloads verify cryptographic SHA-256 digests in [`client/assets/asset_manifest.json`](./client/assets/asset_manifest.json) before staging atomically, and optional `SraVaani 1.5` preprocessing reads raw zip buffers with zero `pickle.load` / `torch.load`.
- **Signed Releases & SHA-Pinned CI:** Android R8 split APKs and Windows hybrid installers (`aura_core` compiled natively + fail-closed source-leak guard) publish with Ed25519 manifests (`.json` + `.sig`), `SHA256SUMS.txt`, private debug symbols isolated from public `*-dist` assets, `.gitleaks.toml`, SHA-pinned Node-24 GitHub Actions in [`.github/workflows/ci.yml`](./.github/workflows/ci.yml), and live VPS checks in [`scripts/audit_vps.sh`](./scripts/audit_vps.sh).

See **[SECURITY.md](./SECURITY.md)** and **[docs/THREAT_MODEL.md](./docs/THREAT_MODEL.md)** for full trust boundaries and reporting guidelines.

---

## Important Notes

- **Optimal Ecosystem Size (`2–5` Devices Recommended, Up to `8–10` Registered):** Designed as a personal/household AI hub—**`2 to 5` Windows/Android devices** (for example, desktop + phone + tablet/laptop) keeps Syncthing vault sync conflict-free and `Ollama` dual-model inference snappy (`1–2` active prompts at once on a single `24 GB` VPS). Up to `8–10` paired devices remain practical before peer administration and inference queueing become noticeable.
- **Android First-Time Build / APK Installs:** Prefer `flutter build apk --split-per-abi --release` and install `app-arm64-v8a-release.apk` (~46.8 MB) for modern phones.
- **No Unattended Public Relays:** Syncthing discovery/relays and NAT traversal remain disabled; devices only sync when connected to WireGuard (`wg0`).
- **Customization vs. Forking:** To customize models, persona, RAG limits, or voice speed for yourself, edit only external files (`$AURA_DATA_DIR/user_config.json`, `persona.md`, `.env`, or **Settings** in the app)—no repo edits needed! If you plan to modify AURA's core code, please **fork the repository** and open Pull Requests against `main` following **[CONTRIBUTING.md](./CONTRIBUTING.md)**.

---

## Verification & Development Commands

```powershell
# Python backend, contract, infra template & repo hygiene suites
.\backend\.venv\Scripts\python.exe -m pytest tests\ backend\tests\ -v
.\backend\.venv\Scripts\ruff.exe check backend\

# Shell script lint
shellcheck infra\firewall\setup_ufw.sh infra\scripts\bootstrap_vps.sh infra\scripts\configure_vps.sh infra\backup\aura-backup.sh scripts\audit_vps.sh

# Flutter client lint & tests
Set-Location client
flutter analyze
flutter test

# Full secret & key hygiene scan
gitleaks detect --source . --config .gitleaks.toml --verbose
```

---

## License & Open-Core Distribution

- **Educational Open-Core Reference (This Repository):** Released under the **[MIT License](./LICENSE)**. You can inspect the architecture, threat model, protocol schemas, and self-hostable baseline, or fork it for learning and research. All bundled runtime dependencies are 100% Free and Open-Source Software (FOSS).
- **Compiled End-User Releases (`AURA v_0.4.2` Latest):** Signed prebuilt Windows (`AURA-Setup-*.exe`) and Android (`AURA-android-*.apk`) installers published under [Releases](https://github.com/Souhrid-Dey/AURA/releases) include compiled commercial onboarding & provisioning extensions, Ed25519-signed release manifests, `EULA.txt`, and `THIRD_PARTY_NOTICES.txt` — with 6-month Free Early Access and zero telemetry or ad trackers.
