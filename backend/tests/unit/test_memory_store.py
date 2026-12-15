import math
from pathlib import Path

from aura_core.rag.embedder import EmbedderProtocol
from aura_core.rag.memory_store import LanceMemoryStore


class _FakeMemoryEmbedder(EmbedderProtocol):
    dimension: int = 4

    def _vec(self, text: str) -> list[float]:
        low = text.lower()
        raw = [
            float(low.count("wireguard") + low.count("vpn") + 0.1),
            float(low.count("python") + low.count("backend") + 0.1),
            float(low.count("coffee") + low.count("tea") + 0.1),
            0.1,
        ]
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._vec(query)


def test_memory_store_hybrid_bm25_delete_and_min_score(tmp_path: Path) -> None:
    store = LanceMemoryStore(tmp_path / "lancedb", _FakeMemoryEmbedder())

    store.upsert(
        memory_id="m1",
        kind="decision",
        content="WireGuard wg0 uses port 51820 and exact token wg_secret_tag.",
        created_at="2026-12-16T00:00:00Z",
    )
    store.upsert(
        memory_id="m2",
        kind="preference",
        content="Drink black coffee in morning sessions.",
        created_at="2026-12-16T00:01:00Z",
    )

    bm25_hits = store.query("wg_secret_tag", top_k=2, min_score=0.0)
    assert bm25_hits
    assert bm25_hits[0].memory_id == "m1"
    assert bm25_hits[0].kind == "decision"

    # Overwriting same memory_id updates content cleanly
    store.upsert(
        memory_id="m1",
        kind="decision",
        content="WireGuard wg0 updated to MTU 1280.",
        created_at="2026-12-16T00:02:00Z",
    )
    updated_hits = store.query("MTU 1280", top_k=2, min_score=0.0)
    assert updated_hits and "MTU 1280" in updated_hits[0].content

    # Delete removes memory from future recall
    store.delete("m1")
    after_delete = store.query("WireGuard wg0", top_k=4, min_score=0.0)
    assert all(h.memory_id != "m1" for h in after_delete)

    # Minimum score filters out unrelated noise
    noise = store.query("python backend", top_k=4, min_score=0.5)
    assert noise == []
