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

The orchestrator reuses persistent `httpx.AsyncClient` connection pools (`OllamaClient`, `SearxngClient`, `SsrfSafeHttpClient`), runs Vault RAG + SearXNG concurrently (`asyncio.gather`), orders prompt prefixes (`system -> history -> Retrieved External Data -> user`) to maximize Ollama KV-cache reuse, parses inline `/fast`, `/deep`, and `#folder` directives, and runs async idle `qwen3:4b` session summarization after `done` when history exceeds 75% of input budget.

---

## 3. On-Device Client Pipeline (`Isolate` & Security)

- **Dual Voice Isolates (`voice_isolate.dart`):** Separates speech recognition and synthesis across two dedicated background Dart `Isolate`s so TTS synthesis never stalls real-time VAD gating or speech barge-in:
  1. **STT/VAD Isolate (`_sttWorkerEntry`):** **Silero-VAD** (`16 kHz`, `windowSize = 512`) + **Moonshine-tiny-en int8** offline ASR (`preprocess`, `encode`, `uncached_decode`, `cached_decode`), alongside pure-Dart normalized RMS Mic VU streaming (`50 ms` cadence) and Push-to-Talk hold gestures.
  2. **TTS Isolate (`_ttsWorkerEntry`):** **VITS (`vits-ljs` default, optional `kokoro` profile in `asset_manifest.json`)** offline TTS paired with [`tts_normalizer.dart`](../client/lib/features/voice/tts_normalizer.dart) (Markdown stripping + number/currency/percentage expansion; zero GPL `espeak-ng` or custom C++ builds required).
- **Gapless Playback & Option A Gating:** `QueuedAudioPlayer` schedules synthesized Float32 buffers into `MpAudioStreamPlayer`, while `VoiceStateMachine` mutes microphone frames during open-speaker TTS and allows instant manual **Stop** flush or VAD barge-in when **Headphones** mode is active.
- **On-Device Sentiment & Markdown UI:** `WordPieceTokenizer` + `DistilBERT GoEmotions int8` uses dynamic sequence lengths (`[1, seqLen <= 128]`, zero padding overhead) and disposes cleanly with `ChatController`. Responses render through a pure-Dart FOSS Markdown viewer (`MarkdownMessageView`) with one-tap code-block clipboard copy and exponential-backoff WebSocket auto-reconnect (`AuraWsClient`).

---

## 4. Retrieval Isolation, Hardening & Protocol Contracts

- **Hybrid Vault RAG (`vault_guard.py`, `chunker.py`, `indexer.py`, `store.py`):** Resolves Markdown files strictly inside `<AURA_DATA_DIR>/vault`, rejects symlinks/conflicts (`.sync-conflict-*`), extracts frontmatter tags + heading breadcrumbs, embeds `BAAI/bge-small-en-v1.5` (384-dim) *before* deleting old chunk vectors (atomic updates), compacts fragments (`optimize()`), and fuses dense cosine similarity with native Rust LanceDB BM25 FTS via Reciprocal Rank Fusion (`rag_min_score` cutoff + optional `#folder` prefix filter) using column-projected metadata diffing.
- **DNS-Pinned Unfiltered Web Search (`ssrf.py`, `searxng.py`):** Queries `SearXNG` (`safesearch=0`) over loopback and concurrently fetches top HTML pages (`trafilatura`) through a DNS-pinned HTTP pool (`PinnedTarget` validates public IPs on every hop, connects to the resolved IP with preserved `Host`/`sni_hostname` against TOCTOU rebinding, and rejects non-text MIME types early).
- **Storage, Diagnostics & Wire Contracts:** SQLCipher enforces `PRAGMA secure_delete = ON`, verified `aura_core backup --dest` snapshots, Turn-1 auto titles, bounded `get_recent_messages`, opt-in mTLS (`AURA_TLS_CLIENT_CA`), hot-reloadable device tokens (`SIGHUP`), per-IP auth rate limiting, per-WS concurrency caps, and `GET /api/v1/status` diagnostics alongside [`contracts/ws_protocol.schema.json`](../contracts/ws_protocol.schema.json).
