# Customizing A.U.R.A Without Modifying Repository Files

A.U.R.A separates **application code** (tracked in Git) from **personal configuration, models, prompts, and data** (stored strictly externally inside `AURA_DATA_DIR` or OS secure storage). That means you can tailor A.U.R.A's models, tone, search depth, voice presets, and UI behavior **without touching tracked source files or creating merge conflicts on updates**.

> Only modify source files inside `backend/`, `client/`, or `infra/` if you are **forking** A.U.R.A for custom code development or preparing a **Pull Request**.

---

## 1. External Server Overrides (`$AURA_DATA_DIR/user_config.json`)

Place an optional `user_config.json` file inside your runtime data directory (`%LOCALAPPDATA%\AURA-dev\user_config.json` on Windows dev, or `/opt/aura/user_config.json` on Linux VPS):

```json
{
  "fast_model": "qwen3:4b",
  "deep_model": "deepseek-r1:14b",
  "ollama_fast_keep_alive": "-1",
  "ollama_deep_keep_alive": "30m",
  "ollama_num_ctx": 4096,
  "rag_top_k": 4,
  "rag_min_score": 0.25,
  "memory_top_k": 4,
  "search_max_results": 4,
  "search_fetch_top_pages": 2,
  "auto_deep_word_threshold": 65
}
```

### Validated Safe Override Keys

| Key | Default | Allowed Range | Effect |
| :--- | :--- | :--- | :--- |
| `fast_model` | `"qwen3:4b"` | Any pulled Ollama model | Model used for **Fast** / casual voice turns |
| `deep_model` | `"deepseek-r1:14b"` | Any pulled Ollama model | Model used for Deep reasoning turns |
| `ollama_fast_keep_alive` | `"-1"` | `"-1"`, `"10m"`, `"0"`, etc. | Memory residency for Fast model (`-1` stays hot) |
| `ollama_deep_keep_alive` | `"30m"` | `"-1"`, `"15m"`, `"30m"`, etc. | Frees ~9.5 GB when Deep model sits idle |
| `ollama_num_ctx` | `4096` | `1024` – `32768` | Context window size passed to Ollama |
| `rag_top_k` | `4` | `1` – `12` | Number of multi-format vault chunks (`.md`, `.txt`, `.csv`, `.pdf`) injected per turn |
| `rag_min_score` | `0.25` | `0.0` – `1.0` | Minimum hybrid relevance threshold filtering noisy RAG hits |
| `memory_top_k` | `4` | `0` – `10` | Number of 2nd-brain cross-session memories recalled per turn (`0`/bypassed on `/nomem`) |
| `search_max_results` | `4` | `1` – `10` | Number of loopback `SearXNG` search hits considered (Valkey removed) |
| `search_fetch_top_pages` | `2` | `0` – `5` | Number of top web URLs fetched & extracted |
| `auto_deep_word_threshold` | `65` | `10` – `300` | Word-count threshold switching `Auto` mode to Deep |

**Security Safeguard:** `user_config.json` strictly validates against `_UserConfigOverrides` and **ignores** network/authentication keys (`aura_bind_host`, `aura_allow_insecure_localhost`, `aura_db_key`, `aura_dev_allow_plaintext_db`, `aura_device_tokens_sha256`, `aura_tls_*`) so custom UX tweaks can never weaken security invariants.

---

## 2. Optional Speech & Advanced Env Vars (`$AURA_DATA_DIR/.env`)

See [`.env.example`](../.env.example) for the complete template. Key opt-in additions:

- **Optional VPS Indic Speech Fallback (disabled by default to keep idle RAM near zero):**
  - `SPEECH_ENABLED=true` (default `false` — zero RAM overhead when off)
  - `SPEECH_STT_MODEL_PATH=/opt/aura/speech/sravaani` (directory containing SHA-256 verified `encoder.int8.onnx`, `decoder_joint.onnx`, `tokenizer.model`, `preproc.pt`)
  - `SPEECH_IDLE_UNLOAD_SEC=300` (auto-unloads speech weights after idle timeout)
  - `SPEECH_TTS_BACKEND=auto`, `SPEECH_MAX_AUDIO_BYTES=10485760`
- **Single-Active Residency / mTLS / Hot-Reload Tokens:**
  - `OLLAMA_MAX_LOADED_MODELS=1` (swap-safe `turn_model` reuse when running Gemma 4 **Unfiltered** / **Deep**)
  - `AURA_TLS_CLIENT_CA=/opt/aura/certs/client_ca.crt` (opt-in mutual TLS)
  - `AURA_DEVICE_TOKENS_FILE=/opt/aura/tokens.txt` (hot-reloadable via `SIGHUP` / `st_mtime_ns`)
- **Agent Core & Channel Controls:**
  - Scoped token format: `device_id:sha256_hex[:scope1|scope2][:expires_iso]` (legacy 2-field = full scopes).
  - Resilience & Agent toggles: `SECONDARY_OLLAMA_URL` (loopback/`wg0` FOSS only), `FALLBACK_RETRY_COUNT`, `CACHE_TTL_SEC`, `DECISION_GATE_ENABLED`, `GROUNDING_VERIFY_ENABLED`, `TOOL_CALLING_ENABLED`, `SCHEDULER_ENABLED`.
  - Opt-in Telegram bridge: `TELEGRAM_ENABLED`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_USER_IDS`. WhatsApp is guided self-connect only via [WHATSAPP_SELF_CONNECT.md](./GUIDES/WHATSAPP_SELF_CONNECT.md).
- **Model Trio & Deployment Mode:**
  - `unfiltered_model` (`"gemma4-e4b-uncensored"`), `deep_unfiltered_model` (`"gemma4-26b-a4b-uncensored"` for `>= 24 GB` RAM; `12B`/`14B` on 16–23 GB local), `deep_aligned_override`, `model_mode` (`"fast"` | `"unfiltered"` | `"deep_unfiltered"`), `deep_sticky_ttl_sec` (`480`), `deployment_mode` (`"vps_wg0"` default | `"local_self_hosted"`).

---

## 3. Custom System Persona (`$AURA_DATA_DIR/persona.md`)

To customize how A.U.R.A writes and structures answers across every device, create `$AURA_DATA_DIR/persona.md`:

```markdown
Always structure technical explanations with:
1. A one-sentence TL;DR.
2. Concise numbered steps.
Use metric units and SI prefixes by default.
```

- Maximum length: **2,000 characters** (safely truncated beyond 2,000 chars).
- Appended cleanly after A.U.R.A's Stage 1/2 analytical integrity rules and `<external_data>` prompt-injection boundary.

---

## 4. Per-Device Client Personalization (`Settings` & `Connection & Keys`)

Persist device-specific preferences safely inside Windows DPAPI / Android Keystore:

- **Mode & Reasoning Defaults:** Default landing view (`Control Room`, `Talk`, `Answer`, `Chat`), Reasoning Mode (`Auto`, `Fast`, `Deep`), and inline `/remember`, `/nomem`, `/fast`, `/deep`, `#folder` shortcuts.
- **Voice Presets, Engine & Tuning:** Choose **`Warm Natural`**, **`Calm & Concise`**, **`Crisp Assistant`**, or **`Deep Studio`**, adjust **Speed** (`0.75x`–`1.50x`) & **Pitch**, toggle voice engine (`vits_fast` offline default vs. opt-in `kokoro_natural`), and configure your global dictation hotkey (`Ctrl+Space` default).
- **Personalization:** Set **Display Name**, **About / Bio**, and the **Factful ↔ Creative** slider.
- **Theme & Pairing:** OLED Void (`#050508`) **Dark** theme default or **Studio Light** (`#F4F4F2`), plus one-tap **Import Pairing Card JSON** (`configure_vps.sh`), mTLS client cert/key fields, and optional external API keys stored strictly in Keystore/DPAPI.
- **Opt-In Model Profiles (`client/assets/asset_manifest.json`):** Default 11 offline assets download via **Download Models**; optional `"profile": "kokoro"` (natural EN neural TTS) and `"profile": "smart_turn"` (`Smart Turn v3.2`, `8.68 MB` ONNX in compiled releases) remain opt-in.
- **Wizard & Update State Keys *(compiled releases)*:** `aura_setup_completed`, `aura_setup_progress_json` (resumable 6-step Setup Wizard state), `aura_dismissed_update_tag` (update ribbon/popup dismissal), and `aura_saved_server_profiles` (VPS / Local switching) are persisted inside OS secure storage.

---

## 5. When Should You Fork Instead?

Choose a personal **Git Fork** only if you want to modify **application behavior** itself (for example: replacing UI themes/widgets in `client/lib/`, adding REST routes in `backend/`, or customizing `router.py` keyword regexes). See [CONTRIBUTING.md](../CONTRIBUTING.md) if you want to submit changes upstream via Pull Request.
