# AURA Architecture & Design Reference

This document details AURA's internal module layout, dual-model resource engineering, security isolation layers, and wire protocol contracts.

---

## 1. Repository Layout

| Path | Role |
| :--- | :--- |
| `backend/src/aura_core/` | Python 3.12+ FastAPI orchestrator, SQLCipher store, LanceDB/FastEmbed RAG, SSRF-guarded SearXNG client, Ollama router |
| `client/lib/` | Flutter desktop & Android client (`AuraWsClient`, `AuraRestClient`, `RuntimeAssetManager`, `VoiceEngineController`, `SentimentClassifier`, `ChatScreen`) |
| `contracts/` | Canonical JSON Schemas (`ws_protocol.schema.json`, `rest_api.schema.json`) shared across Python & Dart |
| `infra/` | Parameterized VPS templates (`wg0`, `ufw`, hardened `systemd` units, digest-pinned `SearXNG`/`Valkey` compose, isolated `Syncthing`, asymmetric `age` backup) |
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

The orchestrator reuses a persistent `httpx.AsyncClient` connection pool against `127.0.0.1:11434`, extracts `<think>` spans incrementally even when split across NDJSON chunk boundaries (`_ThinkTagParser`), and emits complete grammatical sentences (`SentenceSplitter`) ahead of generation completion so TTS begins immediately.

---

## 3. On-Device Client Pipeline (`Isolate` & Security)

- **Voice Isolate (`voice_isolate.dart`):** Calls `sherpa_onnx.initBindings()` inside a dedicated background Dart `Isolate` hosting:
  1. **Silero-VAD** (`16 kHz`, `windowSize = 512`)
  2. **Moonshine-tiny-en int8** offline ASR (`preprocess`, `encode`, `uncached_decode`, `cached_decode`)
  3. **VITS (`vits-ljs`)** offline TTS paired with [`tts_normalizer.dart`](../client/lib/features/voice/tts_normalizer.dart) (Markdown stripping + number/currency/percentage expansion; zero GPL `espeak-ng` or custom C++ builds required)
- **Gapless Playback & Option A Gating:** `QueuedAudioPlayer` schedules synthesized Float32 buffers into `MpAudioStreamPlayer` (`mp_audio_stream`), while `VoiceStateMachine` mutes microphone frames during open-speaker TTS and allows instant manual **Stop** flush or VAD barge-in when **Headphones** mode is active.
- **On-Device Sentiment:** `WordPieceTokenizer` + `DistilBERT GoEmotions int8` (`flutter_onnxruntime`) deterministically maps 28 emotion logits into 4 server-allowlisted buckets (`neutral | stressed | excited | frustrated`).

---

## 4. Retrieval Isolation & Protocol Contracts

- **Vault RAG (`vault_guard.py`, `embedder.py`, `indexer.py`, `store.py`):** Resolves Markdown files strictly inside `<AURA_DATA_DIR>/vault`, rejects symlinks, ignores Syncthing conflict files (`.sync-conflict-*`), chunks by Markdown headings, embeds with `BAAI/bge-small-en-v1.5` (384-dim), and executes `LanceDB` queries off the `asyncio` event loop via `asyncio.to_thread`.
- **Unfiltered Web Search (`ssrf.py`, `searxng.py`):** Queries `SearXNG` (`safesearch=0`) over loopback and scrapes top HTML pages via `trafilatura` after validating destination DNS resolution and redirects against non-global IPs (blocking `127.0.0.0/8`, RFC1918, `169.254.169.254`, and `10.100.0.0/24`).
- **Wire Contracts:** Exact JSON shapes and discriminated WebSocket stream events (`meta`, `thinking_delta`, `content_delta`, `sentence_ready`, `done`, `error`) are enforced by [`contracts/ws_protocol.schema.json`](../contracts/ws_protocol.schema.json) and [`contracts/rest_api.schema.json`](../contracts/rest_api.schema.json).
