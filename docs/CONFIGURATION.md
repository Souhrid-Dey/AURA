# Customizing AURA Without Modifying Repository Files

AURA separates **application code** (tracked in Git) from **personal configuration, models, prompts, and data** (stored strictly externally inside `AURA_DATA_DIR` or OS secure storage). That means every user can tailor AURA's models, tone, search depth, and UI behavior **without touching tracked source files or creating merge conflicts on updates**.

> Only modify source files inside `backend/`, `client/`, or `infra/` if you are **forking** AURA for custom code development or preparing a **Pull Request**.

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
  "search_max_results": 4,
  "search_fetch_top_pages": 2,
  "auto_deep_word_threshold": 65
}
```

### Validated Safe Override Keys

| Key | Default | Allowed Range | Effect |
| :--- | :--- | :--- | :--- |
| `fast_model` | `"qwen3:4b"` | Any pulled Ollama model | Model used for Fast / casual voice turns |
| `deep_model` | `"deepseek-r1:14b"` | Any pulled Ollama model | Model used for Deep reasoning turns |
| `ollama_fast_keep_alive` | `"-1"` | `"-1"`, `"10m"`, `"0"`, etc. | Memory residency for Fast model (`-1` stays hot) |
| `ollama_deep_keep_alive` | `"30m"` | `"-1"`, `"15m"`, `"30m"`, etc. | Frees ~9.5 GB when Deep model sits idle |
| `ollama_num_ctx` | `4096` | `1024` – `32768` | Context window size passed to Ollama |
| `rag_top_k` | `4` | `1` – `12` | Number of Markdown vault chunks injected per turn |
| `search_max_results` | `4` | `1` – `10` | Number of SearXNG search hits considered |
| `search_fetch_top_pages` | `2` | `0` – `5` | Number of top web URLs fetched & extracted |
| `auto_deep_word_threshold` | `65` | `10` – `300` | Word-count threshold switching `Auto` mode to Deep |

**Security Safeguard:** `user_config.json` strictly validates against `_UserConfigOverrides` and **ignores** network/authentication keys (`aura_bind_host`, `aura_allow_insecure_localhost`, `aura_db_key`, `aura_dev_allow_plaintext_db`, `aura_device_tokens_sha256`, `aura_tls_*`) so custom UX tweaks can never weaken security invariants.

*(All keys above can also be set via environment variables in `$AURA_DATA_DIR/.env`; see [`.env.example`](../.env.example).)*

---

## 2. Custom System Persona (`$AURA_DATA_DIR/persona.md`)

To customize how AURA writes and structures answers across every device, create `$AURA_DATA_DIR/persona.md`:

```markdown
Always structure technical explanations with:
1. A one-sentence TL;DR.
2. Concise numbered steps.
Use metric units and SI prefixes by default.
```

- Maximum length: **2,000 characters** (`persona.md` files beyond 2,000 characters are safely truncated).
- Appended cleanly after AURA's Stage 1/2 analytical integrity rules and `<external_data>` prompt-injection boundary.

---

## 3. Per-Device Client Experience Defaults (`SettingsSheet`)

Open the **Shield icon (`Connection & Keys`)** in the Flutter client to persist device-specific defaults locally inside Windows DPAPI / Android Keystore:

- **Default I/O Mode** (`Text ↔ Text`, `Text → Speech`, `Speech → Text`, `Speech ↔ Speech`)
- **Default Reasoning Mode** (`Auto`, `Fast`, `Deep`)
- **Voice Speaking Speed** (`0.75x` – `1.50x`, wired directly to `VITS`)
- **Default Context & Audio Switches** (`Vault RAG`, `Web Search`, `Sentiment Tone Adaptation`, `Headphones Full-Duplex`)

---

## 4. When Should You Fork Instead?

Choose a personal **Git Fork** only if you want to change **application behavior** itself (for example: replacing UI themes/widgets in `client/lib/`, adding new REST routes in `backend/`, or customizing `router.py` keyword regexes). See [CONTRIBUTING.md](../CONTRIBUTING.md) if you want to submit changes upstream via Pull Request.
