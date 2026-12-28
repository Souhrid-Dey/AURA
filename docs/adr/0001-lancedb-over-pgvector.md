# ADR 0001: Retain `LanceDB` + `FastEmbed` Over `pgvector`

- **Status:** Accepted
- **Date:** 2026-12-28
- **Scope:** Vault RAG & 2nd-Brain Memory Vector Index (`aura_core`)

## Context

AURA keeps **Obsidian** (plain `.md`, `.txt`, `.csv`, and bounded `.pdf` files synced over Pure WireGuard `wg0` via **Syncthing**) as the authoritative source of truth. The vector store is strictly a **derived, rebuildable index** (`/api/v1/rag/reindex`).

AURA targets:
1. A **24 GB RAM ARM64 VPS** running `Ollama` (`qwen3:4b`, `gemma4-e4b-uncensored`, `gemma4-26b-a4b-uncensored` peaking at ~19.5–21.5 GB RAM under `Q4_K_M`).
2. **Local self-hosted PCs (`>= 16 GB` RAM)** and standalone **Windows `AURA.exe`** installs with zero database-server setup.
3. Single-owner scale (`2–5` recommended daily devices, ~1k–50k vault notes, `1–2` concurrent turns).
4. **100% FOSS**, offline-capable operation.

## Decision

Keep **`LanceDB`** (embedded `.lance` Arrow/Parquet files under `$AURA_DATA_DIR/data/lancedb/`) paired with **`FastEmbed` (`BAAI/bge-small-en-v1.5`, 384-dim ONNX CPU)**. Do **not** migrate to PostgreSQL/`pgvector`.

## Alternatives Considered

| Option | Reason Accepted / Rejected |
| :--- | :--- |
| **`LanceDB` + `FastEmbed` *(Accepted)*** | Zero-daemon embedded library (~0 idle server RAM), works inside packaged Windows `AURA.exe`, native Rust **BM25 FTS + dense vector RRF** in one query, trivial snapshot/rebuild, shares one connection across vault chunks & memories. |
| **PostgreSQL + `pgvector` *(Rejected)*** | Requires running, patching, pooling, and backing up an always-on Postgres server (+200–512 MB+ RAM on the tight 24 GB VPS); forces Windows desktop users to install Postgres; lacks built-in BM25 without extra extensions (`pg_search`/ParadeDB). |
| **Qdrant / Milvus / Weaviate *(Rejected)*** | Adds an external container/daemon and extra memory overhead unnecessary at single-owner scale. |
| **Obsidian Live REST API / keyword-only `ripgrep` *(Rejected)*** | GUI plugins fail on headless 24/7 VPS hosts; keyword-only misses semantic synonyms. AURA combines BM25 + dense vectors + jailed 1-hop `[[wikilinks]]`. |

## Consequences

- **Encryption at rest:** Neither OSS `LanceDB` nor OSS Postgres provides transparent SQLCipher-style encryption at rest. AURA covers this via **OS / volume full-disk encryption** (Android FBE, Windows BitLocker/VeraCrypt, optional VPS LUKS2), **HKDF-encrypted `aura.db` / `cache.db` / `undo/`**, and **excluding `Private/` from Syncthing** + `#private` from RAG.
- **Revisit trigger:** Re-evaluate `pgvector` (or Postgres + `pg_search`) only if AURA evolves into a multi-tenant cloud SaaS backend with high concurrent relational + vector writes.
