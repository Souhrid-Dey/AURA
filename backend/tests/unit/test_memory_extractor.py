import asyncio
import json
import math
from collections.abc import AsyncIterator
from pathlib import Path

from aura_core.config.settings import AuraSettings
from aura_core.llm.ollama_client import LlmChunk
from aura_core.llm.router import RouteDecision
from aura_core.memory.extractor import extract_and_persist_memories
from aura_core.rag.embedder import EmbedderProtocol
from aura_core.rag.memory_store import LanceMemoryStore
from aura_core.storage.db import DatabaseStore


class _DummyEmbedder(EmbedderProtocol):
    dimension: int = 4

    def _vec(self, text: str) -> list[float]:
        low = text.lower()
        raw = [
            float(low.count("wireguard") + low.count("mtu") + low.count("51820") + 0.1),
            float(low.count("berlin") + low.count("lives") + 0.1),
            float(low.count("purple") + low.count("ui") + 0.1),
            0.1,
        ]
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._vec(query)


class _ScriptedOllama:
    def __init__(self, output_text: str) -> None:
        self._output = output_text
        self.seen_prompts: list[str] = []

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        decision: RouteDecision,
        cancel_event: asyncio.Event,
    ) -> AsyncIterator[LlmChunk]:
        self.seen_prompts.append(messages[-1]["content"])
        yield LlmChunk(kind="content", text=self._output)


def _settings(tmp_path: Path) -> AuraSettings:
    return AuraSettings(
        aura_data_dir=tmp_path,
        aura_bind_host="127.0.0.1",
        aura_allow_insecure_localhost=True,
        aura_db_key="",
        aura_dev_allow_plaintext_db=True,
        aura_device_tokens_sha256="dev:" + ("a" * 64),
    )


async def test_extractor_uses_prefetched_neighbors_dedupes_and_supersedes(tmp_path: Path) -> None:
    cfg = _settings(tmp_path)
    db = DatabaseStore(cfg.db_path, db_key="", allow_plaintext_dev=True)
    db.init()
    sess = db.create_session("Network Notes")
    mem_store = LanceMemoryStore(cfg.lancedb_dir, _DummyEmbedder())

    m_port = db.add_memory(kind="decision", content="WireGuard listens on UDP 51820", source_session_id=sess.id)
    mem_store.upsert(memory_id=m_port.id, kind=m_port.kind, content=m_port.content, created_at=m_port.created_at)

    m_city = db.add_memory(kind="fact", content="User lives in Berlin", source_session_id=sess.id)
    mem_store.upsert(memory_id=m_city.id, kind=m_city.kind, content=m_city.content, created_at=m_city.created_at)

    payload = json.dumps(
        {
            "items": [
                {"kind": "fact", "content": "User lives in Berlin", "replaces_id": None},
                {
                    "kind": "decision",
                    "content": "WireGuard listens on UDP 51820 with MTU 1280",
                    "replaces_id": m_port.id,
                },
                {
                    "kind": "preference",
                    "content": "Prefer purple-black-white holographic UI",
                    "replaces_id": None,
                },
            ],
            "session_gist": "Updated WireGuard MTU and chose purple holographic UI.",
        }
    )
    ollama = _ScriptedOllama(f"```json\n{payload}\n```")

    saved = await extract_and_persist_memories(
        session_id=sess.id,
        user_text="Change WireGuard MTU to 1280 and I prefer purple holographic UI. Also I still live in Berlin.",
        assistant_text="Noted: MTU 1280 and purple UI theme.",
        db_store=db,
        memory_store=mem_store,
        ollama_client=ollama,
        settings=cfg,
        cancel_event=asyncio.Event(),
    )

    assert len(ollama.seen_prompts) == 1
    assert m_port.id in ollama.seen_prompts[0]
    assert db.get_memory(m_port.id).active is False  # type: ignore[union-attr]
    assert db.get_memory(m_city.id).last_accessed_at is not None  # type: ignore[union-attr]

    # m_city should NOT be duplicated
    facts = db.list_memories(kind="fact")
    assert len(facts) == 1

    decisions = db.list_memories(kind="decision")
    assert len(decisions) == 1
    assert decisions[0].supersedes_id == m_port.id
    assert "MTU 1280" in decisions[0].content

    ep = db.get_memory(f"ep:{sess.id}")
    assert ep is not None and "Updated WireGuard MTU" in ep.content
    assert saved >= 2
    db.close()


async def test_extractor_handles_invalid_json_and_unmatched_replaces_id(tmp_path: Path) -> None:
    cfg = _settings(tmp_path)
    db = DatabaseStore(cfg.db_path, db_key="", allow_plaintext_dev=True)
    db.init()
    sess = db.create_session("Fallback")
    mem_store = LanceMemoryStore(cfg.lancedb_dir, _DummyEmbedder())

    m_existing = db.add_memory(kind="fact", content="WireGuard uses port 51820", source_session_id=sess.id)
    mem_store.upsert(memory_id=m_existing.id, kind="fact", content=m_existing.content, created_at=m_existing.created_at)

    bad_ollama = _ScriptedOllama("Sorry, not valid JSON at all.")
    assert (
        await extract_and_persist_memories(
            session_id=sess.id,
            user_text="Random note",
            assistant_text="Reply",
            db_store=db,
            memory_store=mem_store,
            ollama_client=bad_ollama,
            settings=cfg,
            cancel_event=asyncio.Event(),
        )
        == 0
    )

    bogus_payload = json.dumps(
        {
            "items": [
                {"kind": "fact", "content": "WireGuard MTU is 1280", "replaces_id": "bogus-id"}
            ],
            "session_gist": "",
        }
    )
    bogus_ollama = _ScriptedOllama(bogus_payload)
    await extract_and_persist_memories(
        session_id=sess.id,
        user_text="MTU 1280",
        assistant_text="Got it.",
        db_store=db,
        memory_store=mem_store,
        ollama_client=bogus_ollama,
        settings=cfg,
        cancel_event=asyncio.Event(),
    )
    assert db.get_memory(m_existing.id).active is True  # type: ignore[union-attr]
    db.close()
