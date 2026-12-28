# A.U.R.A Architecture & Design Reference

This document details A.U.R.A's internal module layout, dual-model resource engineering, dual-path speech stack, security isolation layers, and wire protocol contracts.

---

> **Open-Core Scope:** This public MIT tree showcases the self-hostable core architecture, contracts, and reference baseline (`Fast` `qwen3:4b` + `Deep` `deepseek-r1:14b`, `11` default offline client assets + optional `kokoro`). Compiled installers from the private build repo add native C-extension packaging, `Unfiltered`/`Deep` Gemma 4 support, Indic speech (`SraVaani 1.5`), layered encryption, agent resilience/HITL governance, the 6-step resumable Setup Wizard, and startup update notifications.[^1]

## 1. Repository Layout

| Path | Role |
| :--- | :--- |
| `backend/src/aura_core/` | Python 3.12+ FastAPI orchestrator, SQLCipher (PBKDF2-256k) store, shared `LanceDB` / `FastEmbed` Vault RAG & 2nd-brain memory extractor, DNS-pinned SSRF `SearXNG` client, Ollama Fast/Unfiltered/Deep router, optional `speech/` package (`SraVaani 1.5` INT8 ONNX + `Indic Parler-TTS` persona directives) |
| `client/lib/` | Flutter Windows & Android client (`AuraWsClient`, `AuraRestClient`, `AuraTheme` OLED/Studio Light, `AuraHologramOrb` 230-dot Purple Neural particle orb, `thinking-orbs` 9-mode badge, `AuraRainbowVoiceBar`, `Libraries.dev`-inspired motion widgets, `Control Room` / `Talk` / `Answer` / `Chat`, `MemoriesSheet`, `RuntimeAssetManager`, `SmartTurnDetector`, `VoiceEngineController`, `SentimentClassifier`) |
| `contracts/` | Canonical JSON Schemas (`ws_protocol.schema.json`, `rest_api.schema.json`) shared across Python & Dart |
| `infra/` | Parameterized VPS templates (`wg0`, `ufw`, `cloud-init.yaml`, hardened `systemd` units for single- or dual-model residency, digest-pinned loopback `SearXNG` compose **without Valkey**, isolated `Syncthing`, asymmetric `age` backup) |
| `scripts/` | Dev bootstrap/cert wizards (`setup_local.ps1`, `run_backend_dev.ps1`), branding generator (`generate_branding.py`), and production VPS audit (`audit_vps.sh`) |
| `tests/` & `backend/tests/` | Unit, integration, schema-contract, branding, infra-template, and secret-hygiene verification suites |

---

## 2. Fast, Unfiltered & Deep Model Budgeting

Designed for a **24 GB RAM ARM64 VPS** (`OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_FLASH_ATTENTION=1`, `num_ctx=4096`):

| Parameter | **Fast** (`qwen3:4b`) | **Unfiltered** (`gemma4-e4b-uncensored`) | **Deep** (`gemma4-26b-a4b-uncensored` `Q4_K_M` / `deepseek-r1:14b`) |
| :--- | :--- | :--- | :--- |
| Thinking Trace | `think: false` | Disabled (warm fast replies) | `think: true` / `<|channel>thought` stripped |
| Model Residency | `keep_alive: -1` (co-resident w/ R1) | Single-active swap (`max_loaded=1`) | `keep_alive: "30m"` or swap-safe `turn_model` reuse |
| Max Context (`num_ctx`) | `4096` (up to `32768`) | `4096` | `4096` |
| Max Thinking Trace | `0` | `0` | `1200` default (`DEEP_MAX_THINKING_TOKENS`, `256`–`4096`) |
| Visible Output Budget | `450` (Voice) / `1200` (Text) | `450` (Voice) / `1200` (Text) | `450` (Voice) / `1200` (Text) + `min(top_k, 2)` RAG cap |
| Structured Memory Output | Free text / GBNF JSON | Free text / JSON | GBNF JSON Schema `format` extraction |

The orchestrator reuses persistent `httpx.AsyncClient` pools, executes Vault RAG + 2nd-Brain Memory Recall + SearXNG concurrently (`asyncio.gather`), orders prompts for KV-cache prefix reuse (`system -> history -> Retrieved External Data -> user`), parses inline `/fast`, `/deep`, `/remember`, `/nomem`, and `#folder` directives, and runs serialized idle summarization + neighbor-aware memory extraction after `done`.

---

## 3. Dual-Path Voice & On-Device Client Pipeline

- **Optional Multilingual / Indic Speech (Off by default to keep installers small and idle RAM near zero):**
  - **STT (`SraVaani 1.5` INT8 ONNX, `wg0` VPS CPU fallback):** Zero-torch, pickle-free TDT engine (`encoder.int8.onnx` `476.4 MB`, SHA-256 `ab09b312...49cf0`; `decoder_joint.onnx` `43 MB`; raw zip-buffer `preproc.pt` reader). Covers `en`, `hinglish`, `hi`, `bn`, `mr`, `kn`, `gu`, `bho`, `mai`, and `mag` (25-clip CPU eval: **`CER 3.69%`**, **`WER 14.43%`**, **`RTF 0.227`**; local Windows 1 s sine smoke: `load 1.69 s`, `RTF 0.723`). Includes domain hotword cleanup and closed-enum acoustic/text emotion fusion.
  - **TTS (`Kokoro-82M` + `AI4Bharat Indic Parler-TTS`):** On-device opt-in `Kokoro-82M` (`en`, prosody/speaker-blend curves summing to `1.0`, acronym/unit expansion) + base `ai4bharat/indic-parler-tts` (`660bc53c64ae`, Apache-2.0) steered by 6 original cynical-inventor persona presets (`deadpan_cynic`, `dry_sarcastic`, `hyped_eureka`, `blunt_genius`, `technical_rapid`, `warm_grounded_override`) mirrored in `aura_core.speech.delivery`.
  - **Turn-Taking & Barge-In (`Smart Turn v3.2` + 3-Way Controller):** Opt-in `smart-turn-v3.2-cpu.onnx` (`8.68 MB`, BSD-2-Clause, `input_features [B,80,800]` → `logits [B,1]`, **`18.47 ms` avg CPU / `0.00231` RTF**), stateful `keepSpeaking` / `softPause` / `hardInterrupt` barge-in (`heard_prefix` wrapped safely in `<external_data origin="voice:interrupted_prefix">`), and `AudioSessionAecProfile` (`standard` / `openSpeakerAec` / `fullDuplexHeadset`).
- **Zero-Config Offline Client Baseline (`asset_manifest.json` 11 defaults, Dual Dart `Isolate`s):**
  1. **STT/VAD Isolate (`_sttWorkerEntry`):** **Silero-VAD** (`16 kHz`, `windowSize = 512`) + **Moonshine-tiny-en int8**, pure-Dart RMS Mic VU (`50 ms`), and WhatsApp-style Tap/Hold Push-to-Talk.
  2. **TTS Isolate (`_ttsWorkerEntry`):** **VITS (`vits-ljs` default)** paired with [`tts_normalizer.dart`](../client/lib/features/voice/tts_normalizer.dart) (zero custom C++ builds or GPL `espeak-ng`).
- **Purple Neural Particle Orb, Wave Bar & OLED UI:** `QueuedAudioPlayer` emits `30 ms` normalized RMS `ttsLevel` bins driving the frameless **`230`-particle Purple Neural `AuraHologramOrb`** (trail `11`, continuously blended Idle/Listen/Think/Speak weights, matching header/chat mini orb), the **11-bar `AuraRainbowVoiceBar`**, the MIT `thinking-orbs` 9-mode dotted badge, and `Libraries.dev`-inspired motion widgets on OLED Void (`#050508`) / Studio Light (`#F4F4F2`).
- **On-Device Sentiment:** `WordPieceTokenizer` + `DistilBERT GoEmotions int8` (dynamic `[1, seqLen <= 128]`, 28→4 buckets, `Raw Tone` bypass, clean dispose).

---

## 4. Retrieval Isolation, Storage & Supply-Chain Hardening

- **Multi-Format Hybrid Vault RAG & Shared `LanceDB`:** Resolves `.md`, `.txt`, `.csv`, and bounded `.pdf` (`pypdf`, 150 pages / 500k chars / 20 MiB cap) strictly inside `<AURA_DATA_DIR>/vault`, skips `.obsidian/` and symlinks/conflicts (`.sync-conflict-*`), quarantines corrupt PDFs, embeds `BAAI/bge-small-en-v1.5` (384-dim) atomically before deleting old vectors, shares one `LanceDB` connection across vault & memory stores, and fuses dense + native Rust BM25 FTS via Reciprocal Rank Fusion (`rag_min_score` + `#folder` scope).
- **DNS-Pinned Unfiltered Web Search (No Valkey):** Queries loopback-only `SearXNG` (`safesearch=0`, `limiter: false`, Valkey removed to save ~64 MB RAM & 1 container) and fetches HTML pages (`trafilatura`) through a DNS-pinned HTTP pool (`PinnedTarget` validates public IPs on every hop, preserves `Host`/`sni_hostname` against TOCTOU rebinding, and rejects binary MIME types).
- **Private Ecosystem Sizing (`wg0` Star Hub):** Targets **`2–5` daily Windows/Android devices** smoothly and up to **`8–10` registered peers** (`1–2` concurrent active inference turns).
- **Storage, Release Pipeline & Contracts:** SQLCipher enforces PBKDF2-HMAC-SHA512 (`kdf_iter=256000`), `PRAGMA secure_delete = ON`, `topic_key` schema + encrypted `memories` CRUD, verified `aura_core backup --dest` snapshots, opt-in mTLS (`AURA_TLS_CLIENT_CA`), hot-reloadable tokens (`SIGHUP` + `st_mtime_ns`), per-IP auth rate limiting, per-WS concurrency caps, `GET /api/v1/status`, Nuitka `.pyd` packaging (`--python-flag=no_docstrings --python-flag=no_asserts`) with fail-closed `.py/.pyc/.pyo/.pyi/.c` leak guards, obfuscated Flutter AOT (`--obfuscate --split-debug-info`), neutral CI checkout paths (`path: app`), `engine/aura-engine.exe` bundled in portable `.zip`, Ed25519 manifests with isolated private debug symbols, SHA-pinned Node-24 CI actions, and [`contracts/ws_protocol.schema.json`](../contracts/ws_protocol.schema.json).

---

## 5. Agent Core, Resilience & Omnichannel Layer

> Implemented in the private build repository (`AURA-Product`) and shipped in compiled releases.[^2] `vLLM` is intentionally skipped on the 24 GB ARM64 CPU host.

- **100% FOSS Fallback Error APIs & TTL Cache:** `ProviderTransport` (loopback/`wg0` Ollama & OpenAI-compatible `llama-server` only — zero paid cloud APIs), `CircuitBreaker`, `LlmFallbackChain` (primary → retry w/ backoff → local `fast` → optional `wg0` secondary → degraded excerpts), `AuraErrorEnvelope`, real `TokenUsage`, and bounded SQLite `AuraCache` (`stale-while-error` for `SearXNG`/URL fetches; zero Redis/Valkey).
- **Scoped Auth, Audit Chain & Tiered HITL:** Scoped hot-reloadable tokens (`device_id:sha256[:scope1|scope2][:expires_iso]`, `verify_step_up_pin`), hash-chained metadata-only `audit_log` (`GET /api/v1/audit`), atomic SHA-256 `/undo` snapshots outside Syncthing (`$AURA_DATA_DIR/undo/`, 30-day/100-snapshot cap), **Tier-1 auto-allow *only* for new/append vault notes**, and **Tier-2 persisted HITL Approve/Deny** (`diff_preview` + `payload_sha256`) for overwrites, deletes, schedules, external MCP writes, and outbound sends.
- **Agent Core, Grounding & Declarative Skills:** Multilingual 3-tier router (`en`, Hinglish, Hindi/Bengali cues + `/local`, `/undo`, `/forget`, `/skill`), optional zero-extra-RAM `qwen3:4b` GBNF `Decision Gate`, zero-shell `BoundedToolRunner` (`max_iterations=3`, blocks `shell`/`bash`/`exec`/`cmd`/`powershell`/`eval`/`subprocess`), loopback/`wg0` Streamable-HTTP MCP client (`256 KiB` cap) + SHA-256-pinned stdio guard, zero-LLM `verify_grounding` (`[vault:path]` / `[web:url]`), and progressive-disclosure `$VAULT/AURA-Skills/*.md` playbooks (`trusted: false` quarantined).
- **Scheduler, Channels, Memory & Eval:** Pure-Python 5-field cron scheduler (wrap-around quiet hours, `max_runs_per_day`, Tier-2 HITL proposal), weekly sleep consolidation (memory dedup + `.sync-conflict-*` scan), opt-in outbound **Telegram** long-polling (zero open ports, allowlisted IDs, voice-note → `Inbox.md`), **WhatsApp guided self-connect only** ([WHATSAPP_SELF_CONNECT.md](./GUIDES/WHATSAPP_SELF_CONNECT.md)), temporal memory (`valid_from` / `superseded_by`) + Core Profile prefix (`<=1100` chars), `#private` / `aura: private` exclusion, `/forget`, jailed 1-hop `[[wikilinks]]`, and offline golden eval harness.

---

## 6. Model Trio, Local Self-Hosting, Guided Setup & Layered Encryption

- **Guided Setup Wizard & Auto-Update UX:** Chronological 6-step resumable wizard (`Option A` local `X25519` `cloud-init.yaml` + `client-peer.conf` for the official WireGuard app, `Option B` Windows allowlisted SSH provisioner), interrupt-safe Home launch with pending-setup badge on Settings, `LocalEngineSupervisor` (`engine\aura-engine.exe` + in-app Ollama check/pull), UX states kit (`AuraSkeletonLoader`, `AuraLoadingOrbView`, `AuraErrorRetryCard`, global `ErrorWidget.builder`), and startup Ed25519 update popup + semi-transparent top ribbon.[^3]
- **`LanceDB` ADR:** See **[docs/adr/0001-lancedb-over-pgvector.md](./adr/0001-lancedb-over-pgvector.md)** — retains embedded `LanceDB` + `FastEmbed` over `pgvector`.
- **3-Option Trio (`Q4_K_M`):** **`Fast`** (`qwen3:4b`) · **`Unfiltered`** (`gemma4-e4b-uncensored`) · **`Deep Unfiltered`** (`gemma4-26b-a4b-uncensored`, Heretic/EGA low-KL `Q4_K_M` on `>= 24 GB` RAM; `12B`/`14B` fallback on 16–23 GB local hosts). Includes session-sticky Deep routing (`deep_sticky_ttl_sec=480`) and cancel-safe `status` events (`"Swapping to Fast…"` / `"Swapping to Unfiltered…"` / `"Swapping to Deep Unfiltered…"`).
- **Deployment Modes (`VPS` Default vs `Local Self-Hosted`):** **`vps_wg0` *(Default)*** on Oracle ARM64 24 GB (`2–5` optimal devices; Android **`8 GB` RAM** stays a thin client with zero LLMs or `SraVaani`). **`local_self_hosted`** runs the identical stack on user-owned **`>= 16 GB` RAM** hardware with zero cloud hypervisor and single-primary switching (`SCHEDULER_ENABLED`/`TELEGRAM_ENABLED` disabled on standby).
- **Layered Encryption:** HKDF-SHA256 subkeys derived from `AURA_DB_KEY` encrypt `cache.db` (`sqlcipher3`) and `undo/` (`AES-256-GCM` w/ AAD); `Private/` excluded via [`.stignore.template`](../infra/syncthing/.stignore.template) so ultra-sensitive notes stay off VPS disk & RAM. Non-blocking Windows BitLocker check, Android FBE, Oracle default volume encryption, and opt-in VPS `LUKS2`.

---

## Citations

[^1]: Dual-path Indic speech shipped in [`A.U.R.A v_0.5`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.5).
[^2]: Agent reliability core, HITL safety, `Fast / Unfiltered / Deep` trio, and layered encryption shipped in [`A.U.R.A v_0.7`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.7).
[^3]: Resumable 6-step Setup Wizard, startup update popup/ribbon, Windows bundled engine supervisor, and UX states kit shipped in [`A.U.R.A v_0.8`](https://github.com/Souhrid-Dey/AURA/releases/tag/v_0.8).
