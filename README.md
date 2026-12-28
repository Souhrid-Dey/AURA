<div align="center">

<img src="./assets/branding/aura_orb_states.webp" width="240" height="240" alt="AURA Purple Neural Orb looping Idle, Listen, Think, and Speak"/>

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

**AURA** is a private, self-hosted personal AI and 2nd-brain assistant engineered around **zero public exposure**, **100% free and open-source software**, and **natural low-latency voice interaction**. Your Windows and Android devices connect exclusively over an encrypted **Pure WireGuard (`wg0`)** tunnel to your own backend orchestrator, which pairs dual local LLMs (**Preset C:** `qwen3:4b` + `deepseek-r1:14b`, or **Preset D:** Dual-Gemma 4) with your synced Markdown/PDF vault (`LanceDB` + `FastEmbed`), unfiltered self-hosted web search (`SearXNG`, loopback-only, **no Valkey**), and AES-256 encrypted conversation & memory storage (`SQLCipher`, PBKDF2-HMAC-SHA512 256k).

> **Open-Core Note:** This public MIT repository holds the self-hostable architectural reference tree (`Preset C`, `11` default offline client assets + opt-in `kokoro`). Features marked **`[Release / AURA-Product]`** below ship inside the compiled **`v_0.7`** installers published under [Releases](https://github.com/Souhrid-Dey/AURA/releases). *(Note: `v_0.6` agent & governance upgrades are folded directly into **`v_0.7`**; no separate `v_0.6` binary release was published.)*

**Voice Stack (`v_0.5` Dual-Path Architecture):**
- **Multilingual / Indic Speech *(Opt-In `[Release / AURA-Product]`, `speech_enabled=False` by default)*:**
  - **STT:** Zero-torch, pickle-free **`SraVaani 1.5` INT8 ONNX** (`476.4 MB`, lazy-loaded on VPS CPU over `wg0` with idle auto-unload) covering **`en`, `hinglish`, `hi`, `bn`, `mr`, `kn`, `gu`, `bho`, `mai`, and `mag`** (verified 25-clip CPU eval: `CER 3.69%`, `WER 14.43%`, `RTF 0.227`).
  - **TTS:** **`Kokoro-82M`** (`en` natural on-device neural voice, opt-in profile) + **base `AI4Bharat Indic Parler-TTS`** (Apache-2.0, `hi`/`bn`/`hinglish`/Indic steered by 6 original delivery persona presets).
  - **Turn-Taking & Barge-In:** Opt-in **`Pipecat Smart Turn v3.2`** (`8.68 MB` ONNX, `18.47 ms` avg CPU) + **3-way stateful barge-in** (`keepSpeaking` / `softPause` / `hardInterrupt` with `heard_prefix` counter-answer context) + AEC session profiles.
- **Zero-Config Offline Client Baseline (`asset_manifest.json` defaults):** Compact SHA-256-pinned on-device assets (**`Silero-VAD`**, **`Moonshine-tiny-en int8`**, **`VITS vits-ljs`**, and **`DistilBERT GoEmotions int8`**) keep voice and mood detection functional 100% offline with zero third-party cloud APIs before opting into `Kokoro-82M`, `Smart Turn v3`, or `SraVaani 1.5`.

---

## UI Preview & Walkthrough (`AURA v_0.5`)

| View | Preview | What It Shows |
| :--- | :---: | :--- |
| **Control Room (Windows + Android)** | <img src="./assets/docs/control-room-both.png" width="640" alt="AURA Control Room on Windows and Android"/> | Full **Control Room** side-by-side on Desktop and Mobile with `Fast`, `Deep`, `Vault RAG`, `Unfiltered Web`, `Unfiltered Answer`, `Temp Chat`, `Remember`, `Recall Memory`, `Summarize`, `Push to Note`, `Vault & Syncthing`, and `History` |
| **Talk Mode (Listening + Voice Wave)** | <img src="./assets/docs/talk-listening.png" width="640" alt="AURA Talk Mode Listening with Purple Neural Orb and Voice Wave Bar"/> | Expanded frameless **Purple Neural** particle orb (`230` dots, continuous Idle ↔ Listen ↔ Think ↔ Speak blending) with live 11-bar `AuraRainbowVoiceBar` listening indicator |
| **Chat Mode (Header + Mini Orb)** | <img src="./assets/docs/chat-view.png" width="520" alt="AURA Chat View with Matching Mini Orb"/> | Matching borderless mini orb beside both `AURA` in the header and the latest reply, plus Copy, Speak, Pin Memory, Save to Vault, Regenerate, and file attachments |
| **Voice Presets & Tuning** | <img src="./assets/docs/settings-voice.png" width="520" alt="AURA Voice Presets and Tuning"/> | `Warm Natural`, `Calm & Concise`, `Crisp Assistant`, and `Deep Studio` presets with Speed, Pitch, global hotkey (`Ctrl+Space`), and voice engine selector (`vits_fast` / `kokoro_natural`) |
| **Vault, Syncthing & MCP** | <img src="./assets/docs/settings-vault-mcp.png" width="520" alt="AURA Obsidian Vault, Syncthing and Add MCP"/> | Obsidian Vault linking, private WireGuard **Syncthing** sync toggle, and **+ Add MCP** read-only connector flow |

---

## Special Features

- **Control Room & 3 Core Modes (`Talk`, `Answer`, `Chat`):** Start in the **Control Room** and transition seamlessly to **Talk** (full-screen hands-free voice), **Answer** (typed prompt with spoken reply), or **Chat** (text/mic stream with matching mini orb). Toggle `Fast`, `Deep`, `Vault RAG`, `Unfiltered Web`, `Unfiltered Answer`, `Temp Chat` (`/nomem`), `Remember`, `Recall Memory`, `Summarize`, `Push to Note`, `Upload`, and `History` from one strip.
- **Frameless Purple Neural Orb & 60 FPS Motion System:** OLED Void (`#050508`) / Studio Light (`#F4F4F2`) theme, `230`-particle **Purple Neural** orb (`AuraHologramOrb`) with continuously blended Idle/Listen/Think/Speak weights, MIT `thinking-orbs` 9-mode dotted badge engine, 11-bar `AuraRainbowVoiceBar` mic/speech visualizer, and pure-Dart `Libraries.dev`-inspired motion widgets.
- **Dual-Path Multilingual Speech (`v_0.5` Opt-In + Offline Baseline):**
  - **Indic STT:** Zero-torch, pickle-free **`SraVaani 1.5` INT8** (`wg0` VPS CPU fallback, `476.4 MB`, idle auto-unload) with domain hotword cleanup (`AURA`, `Obsidian`, `Syncthing`, `WireGuard`, `SearXNG`) and closed-enum acoustic/text emotion fusion; offline fallback to `Moonshine-tiny-en int8`.
  - **Expressive TTS:** **`Kokoro-82M`** (`en` prosody & speaker-blend curves, acronym/unit expansion) + base **`AI4Bharat Indic Parler-TTS`** (6 original cynical-inventor persona presets: `deadpan_cynic`, `dry_sarcastic`, `hyped_eureka`, `blunt_genius`, `technical_rapid`, `warm_grounded_override`); offline fallback to `VITS vits-ljs`.
  - **Turn-Taking:** Opt-in **`Smart Turn v3.2`** (`8.68 MB` ONNX, `18.47 ms` avg CPU) + **3-way stateful barge-in** (`keepSpeaking` / `softPause` / `hardInterrupt` with `heard_prefix` wrapped safely in `<external_data origin="voice:interrupted_prefix">`) + `AudioSessionAecProfile`.
- **Dual-Mode LLM Orchestration (Preset C & Preset D):**
  - **Preset C:** Co-resident **`qwen3:4b`** (`think: false`, hot in RAM) + **`deepseek-r1:14b`** (`think: true`, collapsible **Thinking** drawer) using `q8_0` KV cache.
  - **Preset D:** Dual-Gemma 4 with swap-safe `turn_model` reuse (`ollama_max_loaded_models=1`), `<|channel>thought` stripping, GBNF JSON Schema `format` extraction, and voice-mode retrieval capping (`min(top_k, 2)`).
- **Persistent "2nd Brain" Memory & Multi-Format Vault:** Shared `LanceDB` connection across **Vault RAG** and **2nd-Brain Memory** (Dense + native Rust BM25 Reciprocal Rank Fusion, `rag_min_score` cutoff, `#folder` scope, frontmatter tags, heading breadcrumbs). Indexes **`.md`**, **`.txt`**, **`.csv`**, and bounded **`.pdf`** (`pypdf`). Supports `/remember`, `/nomem`, `/fast`, `/deep`, and sequential idle summarization + neighbor-aware memory extraction.
- **Unfiltered Answers + Strict Execution Sandboxing:** Retrieval jails (traversal/symlink/`.sync-conflict-*` guard), pre-connect DNS-pinned SSRF firewall (`PinnedTarget` + TLS SNI), zero LLM shell tools, read-only-default MCP gateway, and `<external_data trust="untrusted_data">` delimiters protect the host with **zero SafeSearch/moralizing censorship** (`safe_search: 0`).
- **Personalize Without Editing Source Code:** Configure OLED Dark / Studio Light, display name & bio, **Factful ↔ Creative** slider, voice presets (`Warm Natural`, `Calm & Concise`, `Crisp Assistant`, `Deep Studio`), Speed/Pitch, global dictation hotkey (`Ctrl+Space`), WhatsApp-style Tap/Hold mic, and external overrides under `$AURA_DATA_DIR/user_config.json`, `persona.md`, and `.env`.
- **Resilient Agent Core & Channels *(`[Upcoming v_0.6 / AURA-Product main]`)*:** 100% FOSS `ProviderTransport` & circuit-broken `LlmFallbackChain` + bounded SQLite TTL cache (no `vLLM`, no Redis/Valkey, no paid cloud fallback APIs), scoped Bearer tokens + hash-chained `audit_log`, `/undo` vault snapshots outside Syncthing (Tier-1 auto-allow *only* for new/append notes; Tier-2 explicit Approve/Deny for overwrites, deletes, schedules, MCP writes, and outbound sends), multilingual 3-tier router + optional GBNF `Decision Gate`, zero-shell bounded tool loop (`max_iterations=3`) + Streamable-HTTP MCP client, zero-LLM citation grounding verifier, declarative Markdown skills (`AURA-Skills/`), SQLCipher cron scheduler + sleep consolidation, opt-in outbound **Telegram** bridge + [guided WhatsApp self-connect](./docs/GUIDES/WHATSAPP_SELF_CONNECT.md), temporal memory + Core Profile prefix, `#private` exclusion + `/forget`, 1-hop `[[wikilinks]]`, and golden eval harness.
- **3-Option Model Trio, Layered Encryption & Local Self-Host Option *(`[Upcoming v_0.7 / AURA-Product main]`)*:** **`Fast`** (`qwen3:4b`) · **`Unfiltered`** (`gemma4-e4b-uncensored`) · **`Deep Unfiltered`** (`gemma4-26b-a4b-uncensored` Heretic/EGA low-KL `Q4_K_M`, 16–23 GB local fallback) with **`"Swapping to …"`** status pills & sticky Deep routing; **[`LanceDB` ADR 0001](./docs/adr/0001-lancedb-over-pgvector.md)**; HKDF-SHA256 encrypted `cache.db` (`sqlcipher3`) & `undo/` (`AES-256-GCM`); `Private/` [`.stignore.template`](./infra/syncthing/.stignore.template); opt-in VPS `LUKS2`; **VPS (`wg0`) default** + **Local Self-Hosted (`>= 16 GB` RAM, Android `8 GB` thin client)** switch workflow.
- **Guided Zero-Terminal Setup Wizard *(`[Upcoming v_0.8 / AURA-Product main]`)*:** Chronological checkbox-driven **6-step wizard** (`Option A`: locally generated `X25519` `cloud-init.yaml` + `client-peer.conf` for the official WireGuard app on Windows/Android; `Option B`: Windows allowlisted SSH auto-provisioner, zero arbitrary shell) with **4 entry branches** (*Fresh Oracle VPS*, *Already Have a VPS*, *Add Device via 6-Digit PIN*, *Local Self-Hosted*), clear tooltips, and **interrupt-safe resume** (restarting midway opens normal Home with a **pending-setup count badge on the Settings icon** and a **Resume Setup Wizard** card inside Settings).

---

## System Architecture & Network Topology

Every backend component binds strictly to loopback (`127.0.0.1`) or the encrypted WireGuard hub IP (`10.100.0.1`). Zero HTTP, LLM, database, or sync GUI ports are exposed publicly.

```mermaid
flowchart LR
    subgraph Clients["Private Devices (On-Device Voice, Turn-Taking & Sentiment)"]
        WIN["Windows App\nwg0: 10.100.0.2/32\n(Smart Turn v3* · Kokoro-82M* · GoEmotions\nOffline Baseline: Silero-VAD · Moonshine · VITS)"]
        AND["Android APK\nwg0: 10.100.0.3/32\n(Smart Turn v3* · Kokoro-82M* · GoEmotions\nOffline Baseline: Silero-VAD · Moonshine · VITS)"]
    end

    subgraph Mesh["Pure WireGuard Tunnel (UDP 51820 · PreSharedKey · MTU 1280)"]
        WG["wg0 Encrypted Mesh\n10.100.0.0/24"]
    end

    subgraph VPS["ARM64 Linux Host (4 OCPU / 24 GB RAM · cloud-init.yaml)"]
        API["FastAPI Orchestrator\n10.100.0.1:8443 (wss:// · Bearer · Anti-CSWSH)"]
        SPEECH["Opt-In Indic Speech Service*\nSraVaani 1.5 INT8 (STT) · Indic Parler-TTS\n(Lazy-Loaded · Idle Auto-Unload)"]
        SYNC["Syncthing Vault Sync\n10.100.0.1:22000 (Relays/Discovery OFF)"]
        OLL["Ollama Preset C / D\n127.0.0.1:11434\n(qwen3:4b + deepseek-r1:14b | Gemma 4)"]
        SEARX["SearXNG Docker (No Valkey)\n127.0.0.1:8080 (safesearch=0 · limiter=false)"]
        DB["SQLCipher (PBKDF2-256k) + Shared LanceDB\n/opt/aura/data"]
        VAULT["Multi-Format Vault (.md/.txt/.csv/.pdf)\n/opt/aura/vault"]
        BACKUP["Daily age -R Public-Key Backup\n/opt/aura/backups/*.tar.gz.age"]
    end

    WIN <--> WG
    AND <--> WG
    WG <-->|"wss:// (Private CA)"| API
    WG <-->|"Vault Sync"| SYNC
    API --> SPEECH
    API --> OLL
    API -->|"DNS-Pinned SSRF Guard"| SEARX
    API --> DB
    SYNC --> VAULT
    API --> VAULT
    DB --> BACKUP
    VAULT --> BACKUP
```

*\*Opt-in upgraded voice modules (`speech_enabled=False` / opt-in manifest profiles by default).*

---

## Request & Dual-Path Voice Workflow

```mermaid
flowchart TD
    IN{"Input Mode"} -->|Typed Text| TXT["User Text Prompt"]
    IN -->|Microphone| MIC["16 kHz PCM + AudioSessionAecProfile"]
    MIC --> BARGE{"3-Way Barge-In & AEC Gate"}
    BARGE -->|"keepSpeaking (Noise/Backchannel)"| DROP["Ignore / Keep Playback"]
    BARGE -->|"softPause / hardInterrupt"| FLUSH["Pause or Flush Audio + Capture heard_prefix"]
    BARGE -->|"Idle Turn"| TURN["Smart Turn v3.2* (18.5 ms CPU) or Silero-VAD"]
    FLUSH --> TURN
    TURN --> STTROUTE{"Indic Speech Enabled?"}
    STTROUTE -->|"Yes (wg0 VPS)"| SRAV["SraVaani 1.5 INT8 ONNX\n+ Hotword & Emotion Fusion"]
    STTROUTE -->|"Offline Fallback"| MOON["Moonshine-tiny-en int8"]
    SRAV --> TXT
    MOON --> TXT
    TXT --> SENT{"Raw Tone OFF?"}
    SENT -->|Yes| EMO["GoEmotions INT8 -> 4 Buckets"]
    SENT -->|No| NEUT["neutral"]
    EMO --> WSS["TLS-Pinned WSS -> /ws/chat"]
    NEUT --> WSS
    WSS --> AUTH["Bearer SHA-256 + Anti-CSWSH Origin Check"]
    AUTH --> CTX["Concurrent Hybrid Vault RAG, 2nd-Brain Memory & DNS-Pinned SearXNG"]
    CTX --> ROUTE{"Router (/fast · /deep · /remember · /nomem · #folder)"}
    ROUTE -->|"Fast / Voice"| FAST["Preset C: qwen3:4b | Preset D: Gemma 4 Fast"]
    ROUTE -->|"Deep / Complex"| DEEP["Preset C: deepseek-r1:14b | Preset D: Gemma 4 Deep"]
    FAST --> STREAM["Stream thinking_delta + content_delta + fence-safe sentence_ready"]
    DEEP --> STREAM
    STREAM --> OUT{"Voice Output (Talk / Answer)?"}
    OUT -->|No - Chat| UI["FOSS Markdown + Mini Orb + Thinking Drawer + Copy/Save/Pin"]
    OUT -->|Yes| NORM["tts_normalizer (Acronyms, Units, Kokoro Prosody Blends, Persona Tags)"]
    NORM --> TTSROUTE{"Voice Engine"}
    TTSROUTE -->|"Indic / Persona"| PARLER["AI4Bharat Indic Parler-TTS\n(6 Original Persona Presets)"]
    TTSROUTE -->|"EN Natural (Opt-In)"| KOKORO["Kokoro-82M Isolate"]
    TTSROUTE -->|"Offline Default"| VITS["VITS vits-ljs Isolate"]
    PARLER --> PLAY["QueuedAudioPlayer (30 ms RMS + Orb & Voice-Wave Sync)"]
    KOKORO --> PLAY
    VITS --> PLAY
```

---

## Resource Budget (24 GB ARM64 Reference Host)

| Component | Configuration | Typical Memory Footprint |
| :--- | :--- | :--- |
| **Preset C** Fast LLM | `qwen3:4b` (`think: false`, `keep_alive: -1`, `num_ctx: 4096`) | ~3.3 GB |
| **Preset C** Deep LLM | `deepseek-r1:14b` (`think: true`, `keep_alive: 30m`, `q8_0` KV cache) | ~9.5 GB |
| **Preset D** *(Alternative)* | Dual-Gemma 4 (`ollama_max_loaded_models=1`, swap-safe `turn_model`) | ~14–17 GB peak (single active) |
| Orchestrator + Shared RAG | FastAPI + `FastEmbed` (`bge-small-en-v1.5`) + shared `LanceDB` + `SQLCipher` | ~1.0 GB |
| Search Stack | `SearXNG` (`mem_limit: 512m`, loopback `limiter: false`, **no Valkey**) | ~0.5 GB |
| Indic Speech Fallback *(Opt-In)* | Lazy-loaded `SraVaani 1.5` INT8 (`476.4 MB` model; idle auto-unload) | `0 MB` idle / ~0.8 GB active |
| Sync & Tunnel | `Syncthing` + `wg0` + Linux OS + `zram` swap headroom | ~0.5 GB |
| **Total Co-Resident (Preset C)** | **Core services warm (speech idle)** | **~14.8 GB / 24 GB (~9.2 GB free)** |

---

## Quick Setup (Zero Changes to Repo Files)

Everything runtime-related (`.env`, TLS certs, encrypted DBs, WireGuard keys, vault files, speech weights, custom `persona.md`) lives **outside** Git so updates never cause merge conflicts or leak secrets.

### Path A: Try Locally on Windows (`127.0.0.1:8443`)

1. **Pull Ollama models** (`Preset C` default):
   ```powershell
   ollama pull qwen3:4b
   ollama pull deepseek-r1:14b
   ```
2. **Run the automated setup wizard** (creates `%LOCALAPPDATA%\AURA-dev`, TLS certs, DB key, Bearer token + hash, `.env`, and user override files without modifying tracked files):
   ```powershell
   .\scripts\setup_local.ps1
   ```
3. **Start the local backend:**
   ```powershell
   .\scripts\run_backend_dev.ps1
   ```
4. **Launch the Windows app** (install `AURA-Setup-v_0.7-win64.exe` from [Releases](https://github.com/Souhrid-Dey/AURA/releases), or run `client\build\windows\x64\runner\Release\AURA.exe`).
5. **Pair once in-app:** Open **Shield (`Connection & Keys`)**, import/paste your Pairing Card (`Server Base URL`, `Device Bearer Token`, `ca.crt` PEM), save, and tap **Download Models** to fetch and SHA-256 verify the **11 default offline voice/sentiment assets** (then optionally enable `kokoro`, `smart_turn`, or VPS `SraVaani 1.5` Indic fallback).

### Path B: Deploy to Your ARM64 Linux VPS (`Pure WireGuard`)

Follow **[infra/RUNBOOK.md](./infra/RUNBOOK.md)** (or bootstrap a fresh Oracle ARM64 VM with idempotent `infra/cloud-init.yaml`):
1. Restrict Oracle Cloud / VPS ingress strictly to `UDP 51820` (WireGuard) + `TCP 22` (SSH).
2. Run `sudo bash infra/scripts/bootstrap_vps.sh` and `sudo bash infra/scripts/configure_vps.sh` to provision `aura`/`syncthing` accounts, `wg0.conf`, Private CA / TLS certs, token hashes, `.env`, and an operator **Pairing Card JSON** (outside Git).
3. Apply `infra/firewall/setup_ufw.sh`, start digest-pinned loopback `SearXNG` (`infra/search/docker-compose.yml` — **no Valkey**), `aura-backend.service`, `syncthing@syncthing.service`, and `aura-backup.timer`.
4. *(Optional)* Stage verified `SraVaani 1.5` INT8 ONNX files under `/opt/aura/speech/` and set `SPEECH_ENABLED=true` in `.env` for VPS Indic STT fallback over `wg0`.
5. Run `sudo bash scripts/audit_vps.sh` to verify sockets, CSWSH rejection, auth, SSRF guards, permissions, and RAM headroom.

---

## How to Use AURA (Everyday Guide)

For the full walkthrough, see **[docs/USER_GUIDE.md](./docs/USER_GUIDE.md)**.

| Control | What It Does in Plain Language |
| :--- | :--- |
| **Control Room** | Unified launch screen with `Fast`, `Deep`, `Vault RAG`, `Unfiltered Web`, `Unfiltered Answer`, `Temp Chat`, `Remember`, `Recall Memory`, `Summarize`, `Push to Note`, `Upload`, and `History`. |
| **Talk / Answer / Chat** | **`Talk`**: full-screen hands-free voice with Purple Neural orb & wave bar. **`Answer`**: typed prompt with spoken reply. **`Chat`**: text/mic stream with matching mini orb beside the latest reply. |
| **Shield Icon (`Connection & Keys`)** | Import a Pairing Card JSON or set Server URL, Bearer token, Private CA PEM, mTLS certs, and optional API keys safely inside Windows DPAPI / Android Keystore. |
| **Settings (Personalize & Voice)** | OLED Dark / Studio Light, display name & bio, **Factful ↔ Creative** slider, Voice Presets (`Warm Natural`, `Calm & Concise`, `Crisp Assistant`, `Deep Studio`), Speed/Pitch, voice engine (`vits_fast` / `kokoro_natural`), and global dictation hotkey (`Ctrl+Space`). |
| **Mic Button (Tap or Hold)** | Tap to toggle listening or hold for WhatsApp-style Push-to-Talk; pairs with `AudioSessionAecProfile`, `Smart Turn v3` (opt-in), and 3-way barge-in when **Headphones** is ON. |
| **`/fast`, `/deep`, `/remember`, `/nomem`, `#folder`** | Inline shortcuts to force Fast/Deep reasoning, pin a persistent memory, start an incognito turn, or scope Vault RAG to a folder. |
| **Message Actions** | One-tap **Copy**, **Speak Aloud**, **Pin Memory**, **Save to Vault** (`vault/inbox/`), and **Regenerate** with tooltips. |
| **Brain Icon (`2nd Brain Memories`)** | Browse, filter (`Facts`, `Episodic`, `Preferences`), pin, or delete encrypted cross-session memories. |
| **Vault, Syncthing & MCP** | Inspect Obsidian vault sync status, trigger reindex, and register read-only-enforced MCP connectors via **+ Add MCP**. |
| **`Stop` Button** | Immediately flushes audio playback and cancels active LLM generation mid-stream. |

---

## Official Downloads & Documentation

| Tool / Model | Purpose | Official Links |
| :--- | :--- | :--- |
| **Ollama** | Local LLM runtime (`Preset C`: `qwen3:4b`, `deepseek-r1:14b`; `Preset D`: Gemma 4) | [Download](https://ollama.com/download) · [Docs](https://github.com/ollama/ollama/tree/main/docs) |
| **SraVaani 1.5 ONNX** *(Opt-In)* | Zero-torch pickle-free Indic & Hinglish STT (10 target languages/dialects, MIT) | [ONNX Export](https://huggingface.co/killbanhar/sravaani-onnx) · [Upstream](https://huggingface.co/ARTPARK-IISc/SraVaani) |
| **AI4Bharat Indic Parler-TTS** *(Opt-In)* | Prompt-steered expressive Indic & English TTS (6 persona presets, Apache-2.0) | [Upstream](https://huggingface.co/ai4bharat/indic-parler-tts) · [ONNX Export](https://huggingface.co/naklitechie/indic-parler-tts-ONNX) |
| **Kokoro-82M** *(Opt-In)* | Natural on-device EN neural TTS (`sherpa-onnx` profile, Apache-2.0) | [sherpa-onnx TTS](https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/kokoro.html) |
| **Pipecat Smart Turn v3.2** *(Opt-In)* | Semantic end-of-turn detector (`8.68 MB` ONNX, BSD-2-Clause) | [HuggingFace Model](https://huggingface.co/pipecat-ai/smart-turn-v3) |
| **Offline Baseline (`sherpa-onnx`)** | Default `Silero-VAD`, `Moonshine-tiny-en int8`, `VITS vits-ljs` | [Docs](https://k2-fsa.github.io/sherpa/onnx/) · [Moonshine](https://huggingface.co/csukuangfj/sherpa-onnx-moonshine-tiny-en-int8) · [VITS](https://huggingface.co/csukuangfj/vits-ljs) |
| **GoEmotions ONNX** | On-device INT8 sentiment classification (`Cohee`, MIT) | [HuggingFace Model](https://huggingface.co/Cohee/distilbert-base-uncased-go-emotions-onnx) |
| **WireGuard** | Encrypted peer-to-peer mesh VPN (`wg0`) | [Install](https://www.wireguard.com/install/) · [Quick Start](https://www.wireguard.com/quickstart/) |
| **Python 3.12** & **Flutter SDK** | Backend orchestrator & Windows/Android client | [Python](https://www.python.org/downloads/) · [Flutter](https://docs.flutter.dev/get-started/install) |
| **Docker Engine & Compose** | Loopback-only `SearXNG` container stack (no Valkey) | [Install](https://docs.docker.com/engine/install/) · [SearXNG Docs](https://docs.searxng.org/) |
| **Syncthing**, **age** & **SQLCipher** | `wg0` vault sync, asymmetric backups, AES-256 DB | [Syncthing](https://syncthing.net/downloads/) · [age](https://github.com/FiloSottile/age/releases) · [SQLCipher](https://www.zetetic.net/sqlcipher/documentation/) |
| **FastEmbed (`bge-small-en-v1.5`)** | 384-dim CPU vector embeddings + shared `LanceDB` | [FastEmbed](https://github.com/qdrant/fastembed) · [LanceDB](https://lancedb.github.io/lancedb/) |
| **Obsidian** *(optional)* | Markdown editor for your synced knowledge vault | [Download](https://obsidian.md/download) · [Help](https://help.obsidian.md/) |

---

## Security Considerations & Automated Checks

Security is enforced in code—not by convention alone:
- **Zero Wildcard Listening:** `AuraSettings` throws `ConfigSecurityError` on `0.0.0.0` or non-loopback/non-`wg0` binds, and requires Private-CA TLS + >= 16-char DB keys outside localhost.
- **Anti-CSWSH & Constant-Time Auth:** WebSocket upgrades reject any browser `Origin` header (`HTTP 403` / `4003`) and compare Bearer tokens via constant-time SHA-256 verification.
- **Pre-Connect DNS-Pinned SSRF Firewall:** Validates resolved DNS IPs pre-connect and across redirects (`127.0.0.0/8`, RFC1918, `169.254.169.254`, `wg0`), pins connections to the validated IP with TLS SNI preservation against DNS rebinding, and rejects binary MIME types early.
- **SQLCipher Hardening & Verified Backups:** PBKDF2-HMAC-SHA512 (`kdf_iter = 256000`), `PRAGMA secure_delete = ON`, POSIX `cipher_memory_security`, integrity-checked `aura_core backup --dest`, per-IP auth rate limiting, per-WS concurrency caps, hot-reloadable token files, and optional mTLS (`AURA_TLS_CLIENT_CA`).
- **Pickle-Free Speech & SHA-256 Pinned Assets:** All runtime ONNX/vocab downloads verify SHA-256 digests in [`client/assets/asset_manifest.json`](./client/assets/asset_manifest.json) (default 11 entries + opt-in `kokoro` & `smart_turn` profiles). `SraVaani 1.5` reads raw zip buffers with zero `pickle.load` / `torch.load`, and speech fine-tuning runs fail-closed consent/WAV/clipping/PII validation (`validate_dataset.py`).
- **Signed Releases & SHA-Pinned Node-24 CI:** Hybrid native Windows packaging (`aura_core` compiled to native `.pyd` + fail-closed source-leak check), R8-shrunk signed Android split APKs, Ed25519 release manifests (`.json` + `.sig`), private debug symbols excluded from public `*-dist`, `.gitleaks.toml`, SHA-pinned Node-24 GitHub Actions ([`.github/workflows/ci.yml`](./.github/workflows/ci.yml)), and live VPS checks ([`scripts/audit_vps.sh`](./scripts/audit_vps.sh)).
- **Upcoming `v_0.6` Governance Hardening *(`[Upcoming v_0.6 / AURA-Product main]`)*:** Scoped tokens + expiry + `verify_step_up_pin`, hash-chained metadata-only `audit_log`, `/undo` SHA-256 snapshots outside Syncthing, `#private` exclusion, zero-shell tool loop (`max_iterations=3`), `verify_pinned_stdio_binary` rejecting unpinned `npx`/`uvx`/shells, and deterministic `[vault:path]` / `[web:url]` grounding checks.

See **[SECURITY.md](./SECURITY.md)** and **[docs/THREAT_MODEL.md](./docs/THREAT_MODEL.md)** for full trust boundaries and reporting guidelines.

---

## Important Notes

- **Optimal Ecosystem Size (`2–5` Devices Recommended, Up to `8–10` Registered):** Keeping **`2–5` Windows/Android devices** keeps Syncthing conflict-free and `Ollama` inference responsive (`1–2` concurrent active chats on a `24 GB` VPS). Up to `8–10` paired devices remain practical.
- **Android APK Choice:** Install `AURA-android-arm64-v8a-v_0.7.apk` (~47 MB) for modern phones.
- **No Unattended Public Relays:** Syncthing discovery/relays and NAT traversal remain disabled; devices sync exclusively over WireGuard (`wg0`).
- **Customization vs. Forking:** Edit only external files (`$AURA_DATA_DIR/user_config.json`, `persona.md`, `.env`, or in-app **Settings**) for personal tuning. Fork and open PRs following **[CONTRIBUTING.md](./CONTRIBUTING.md)** for core code changes.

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
- **Compiled End-User Releases (`AURA v_0.7` Latest):** Signed prebuilt Windows (`AURA-Setup-*.exe`) and Android (`AURA-android-*.apk`) installers published under [Releases](https://github.com/Souhrid-Dey/AURA/releases) include compiled commercial onboarding & provisioning extensions, Ed25519-signed manifests, `EULA.txt`, and `THIRD_PARTY_NOTICES.txt` — with 6-month Free Early Access and zero telemetry or ad trackers.
