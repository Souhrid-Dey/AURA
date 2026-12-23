# AURA Architecture & Design Reference

This document details AURA's internal module layout, dual-model resource engineering, security isolation layers, and wire protocol contracts.

---

## 1. Repository Layout

| Path | Role |
| :--- | :--- |
| `backend/src/aura_core/` | Python 3.12+ FastAPI orchestrator, SQLCipher store, LanceDB/FastEmbed Vault RAG & 2nd-brain memory extractor, SSRF-guarded SearXNG client, Ollama router |
| `client/lib/` | Flutter desktop & Android client (`AuraWsClient`, `AuraRestClient`, `AuraTheme`, `AuraHologramOrb`, `MemoriesSheet`, `RuntimeAssetManager`, `VoiceEngineController`, `SentimentClassifier`, `ChatScreen`) |
| `contracts/` | Canonical JSON Schemas (`ws_protocol.schema.json`, `rest_api.schema.json`) shared across Python & Dart |
| `infra/` | Parameterized VPS templates (`wg0`, `ufw`, `cloud-init.yaml`, hardened `systemd` units for Preset C/D, digest-pinned loopback `SearXNG` compose without Valkey, isolated `Syncthing`, asymmetric `age` backup) |
| `scripts/` | Dev bootstrap/cert wizards (`setup_local.ps1`, `run_backend_dev.ps1`) and production VPS audit (`audit_vps.sh`) |
| `tests/` & `backend/tests/` | Unit, integration, schema-contract, infra-template, and secret-hygiene verification suites |

---

## 2. Preset C Dual-Model Token & Context Budgeting

Designed for co-residency inside a **24 GB RAM ARM64 VPS** (`OLLAMA_MAX_LOADED_MODELS=2`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_FLASH_ATTENTION=1`, `num_ctx=4096`):

| Parameter | Fast (`qwen3:4b`) | Deep (`deepseek-r1:14b`) |
| :--- | :--- | :--- |
| Ollama Thinking Mode | `think: false` | `think: true` |
| Keep-Alive Default | `-1` (pinned in RAM) | `"30m"` (configurable via `OLLAMA_DEEP_KEEP_ALIVE`) |
| Max Context (`num_ctx`) | `4096` (overridable up to `32768`) | `4096` |
| Max Thinking Trace | `0` | `2048` (`DEEP_MAX_THINKING_TOKENS`) |
| Visible Output Budget | `450` (Voice) / `1200` (Text) | `450` (Voice) / `1200` (Text) (`num_predict=2048`) |
| Deterministic Router (`router.py`) | Default for casual prompts & `Speech ↔ Speech` | Analytical cues (`analyze`, `debug`, `compare`, `` ``` ``), web/RAG synthesis, or prompts > `auto_deep_word_threshold` |

The orchestrator reuses persistent `httpx.AsyncClient` connection pools (`OllamaClient`, `SearxngClient`, `SsrfSafeHttpClient`), runs Vault RAG + 2nd-Brain Memory Recall + SearXNG concurrently (`asyncio.gather`), orders prompt prefixes (`system -> history -> Retrieved External Data -> user`) to maximize Ollama KV-cache reuse, parses inline `/fast`, `/deep`, `/remember`, `/nomem`, and `#folder` directives, and runs serialized idle `qwen3:4b` session summarization and neighbor-aware memory extraction (`memory/extractor.py`) after `done`.

---

## 2b. Preset D (Dual-Gemma 4) & Opt-In Dual-Path Indic Speech (`v_0.4.2`)

- **Preset D:** Swap-safe `turn_model` reuse (`ollama_max_loaded_models=1`), `<|channel>thought` / `<|think|>` stripping, GBNF JSON Schema `format` extraction, and voice-mode retrieval capping (`min(top_k, 2)`).
- **Indic Speech Fallback (`speech_enabled=False` default, zero weight bloat in Git):**
  - **STT:** Zero-torch, pickle-free `SraVaani 1.5` INT8 ONNX (`encoder.int8.onnx` `476.4 MB` SHA-256 `ab09b312...49cf0` + `decoder_joint.onnx` `43 MB` + raw-zip `preproc.pt`; verified 25-clip CPU eval: `CER 3.69%`, `WER 14.43%`, `RTF 0.227`) across `en`, `hinglish`, `hi`, `bn`, `mr`, `kn`, `gu`, `bho`, `mai`, and `mag`.
  - **TTS:** On-device `Kokoro-82M` (`en`) + base `AI4Bharat Indic Parler-TTS` (`660bc53c64ae`, Apache-2.0) steered by 6 original cynical-inventor persona presets (`deadpan_cynic`, `dry_sarcastic`, `hyped_eureka`, `blunt_genius`, `technical_rapid`, `warm_grounded_override`) mirrored cleanly in `aura_core.speech.delivery`.
  - **Turn-Taking:** Opt-in `Pipecat Smart Turn v3.2` (`8.68 MB`, BSD-2-Clause, `18.47 ms` avg CPU / `0.00231` RTF) + 3-way barge-in controller (`heard_prefix` wrapped safely in `<external_data origin="voice:interrupted_prefix">`).

---

## 3. On-Device Client Pipeline (`Isolate` & Security)

- **Dual Voice Isolates (`voice_isolate.dart`):** Separates speech recognition and synthesis across two dedicated background Dart `Isolate`s so TTS synthesis never stalls real-time VAD gating or speech barge-in:
  1. **STT/VAD Isolate (`_sttWorkerEntry`):** **Silero-VAD** (`16 kHz`, `windowSize = 512`) + **Moonshine-tiny-en int8** offline ASR (`preprocess`, `encode`, `uncached_decode`, `cached_decode`), alongside pure-Dart normalized RMS Mic VU streaming (`50 ms` cadence) and Push-to-Talk hold gestures.
  2. **TTS Isolate (`_ttsWorkerEntry`):** **VITS (`vits-ljs` default, optional `kokoro` profile in `asset_manifest.json`)** offline TTS paired with [`tts_normalizer.dart`](../client/lib/features/voice/tts_normalizer.dart) (Markdown stripping + number/currency/percentage expansion; zero GPL `espeak-ng` or custom C++ builds required).
- **Gapless Playback, RMS Hologram Sync & Option A Gating:** `QueuedAudioPlayer` schedules synthesized Float32 buffers into `MpAudioStreamPlayer` while emitting `30 ms` normalized RMS `ttsLevel` bins that drive the 2D geometric `AuraHologramOrb` (`idle`, cyan `listening`, `4`-orb `thinking`, magenta-white waveform `speaking`, `Sentiment` expressions, and smooth `400 ms` 4-mode transitions). `VoiceStateMachine` mutes microphone frames during open-speaker TTS and allows instant manual **Stop** flush or VAD barge-in when **Headphones** mode is active.
- **On-Device Sentiment, Memories & Obsidian UI:** `WordPieceTokenizer` + `DistilBERT GoEmotions int8` uses dynamic sequence lengths (`[1, seqLen <= 128]`, zero padding overhead) and disposes cleanly with `ChatController`. Responses render via a pure-Dart FOSS Markdown viewer (`MarkdownMessageView`) paired with [`AuraTheme`](../client/lib/core/theme/aura_theme.dart) (Purple/Black/White Obsidian dark default) and [`MemoriesSheet`](../client/lib/features/chat/memories_sheet.dart).

---

## 4. Retrieval Isolation, Hardening & Protocol Contracts

- **Multi-Format Hybrid Vault RAG & 2nd-Brain Memory (`vault_guard.py`, `chunker.py`, `indexer.py`, `store.py`, `memory_store.py`, `_hybrid.py`):** Resolves `.md`, `.txt`, `.csv`, and bounded `.pdf` (`pypdf`, capped at 150 pages / 500k chars / 20 MiB) strictly inside `<AURA_DATA_DIR>/vault`, skips `.obsidian/` and symlinks/conflicts (`.sync-conflict-*`), quarantines corrupt PDFs safely, extracts frontmatter tags + heading breadcrumbs, embeds `BAAI/bge-small-en-v1.5` (384-dim) *before* deleting old chunk vectors (atomic updates), compacts fragments (`optimize()`), and fuses dense cosine similarity with native Rust LanceDB BM25 FTS via shared Reciprocal Rank Fusion (`rag_min_score` cutoff + `#folder` scope + `memory_sources` badges).
- **DNS-Pinned Unfiltered Web Search (`ssrf.py`, `searxng.py`):** Queries `SearXNG` (`safesearch=0`) over loopback and concurrently fetches top HTML pages (`trafilatura`) through a DNS-pinned HTTP pool (`PinnedTarget` validates public IPs on every hop, connects to the resolved IP with preserved `Host`/`sni_hostname` against TOCTOU rebinding, and rejects non-text MIME types early).
- **Private Ecosystem Sizing (`wg0` Star Hub):** WireGuard `10.100.0.0/24` supports up to 253 peers, while VPS-centered Syncthing star sync + serialized single-host `Ollama` inference (`24 GB` host, per-WS concurrency caps) target **`2–5` daily devices** smoothly and up to **`8–10` registered peers** (`1–2` concurrent active inference turns).
- **Storage, Release Pipeline & Wire Contracts:** SQLCipher enforces PBKDF2-HMAC-SHA512 (`kdf_iter=256000`), `PRAGMA secure_delete = ON`, shared `LanceDB` connection across vault & memory stores, `topic_key` schema + encrypted `memories` CRUD (`/api/v1/memories` + automatic episodic wipe when a session is deleted), verified `aura_core backup --dest` snapshots, Turn-1 auto titles, bounded `get_recent_messages`, opt-in mTLS (`AURA_TLS_CLIENT_CA`), hot-reloadable device tokens (`SIGHUP`), per-IP auth rate limiting, per-WS concurrency caps, `GET /api/v1/status` diagnostics, hybrid native Windows builds + Ed25519 manifests with isolated private crash symbols, and [`contracts/ws_protocol.schema.json`](../contracts/ws_protocol.schema.json).
