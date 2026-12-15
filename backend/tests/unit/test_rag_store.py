import math
from pathlib import Path

from aura_core.rag.chunker import MarkdownChunk
from aura_core.rag.embedder import EmbedderProtocol
from aura_core.rag.store import LanceVaultStore


class FakeEmbedder(EmbedderProtocol):
    dimension: int = 4

    def _vec(self, text: str) -> list[float]:
        low = text.lower()
        raw = [
            float(low.count("wireguard") + low.count("vpn") + 0.1),
            float(low.count("piper") + low.count("voice") + 0.1),
            float(low.count("sqlite") + low.count("backup") + 0.1),
            0.1,
        ]
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._vec(query)


def test_lancedb_upsert_hash_diff_delete_and_query(tmp_path: Path) -> None:
    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())

    c1 = MarkdownChunk("id-1", "net/wg.md", "WireGuard", "WireGuard VPN tunnel keys.", "h1", 10.0)
    c2 = MarkdownChunk("id-2", "tts/piper.md", "Piper", "Piper voice synthesis ONNX.", "h2", 11.0)
    assert store.upsert_file("net/wg.md", [c1]) == 1
    assert store.upsert_file("tts/piper.md", [c2]) == 1
    assert store.get_file_hashes() == {"net/wg.md": "h1", "tts/piper.md": "h2"}

    hits = store.query("How does WireGuard VPN work?", top_k=1)
    assert len(hits) == 1
    assert hits[0].source_path == "net/wg.md"
    assert hits[0].heading == "WireGuard"

    # Re-upserting an updated version replaces old chunks cleanly
    c1_v2 = MarkdownChunk("id-1b", "net/wg.md", "WireGuard", "WireGuard PreSharedKey.", "h1-new", 12.0)
    store.upsert_file("net/wg.md", [c1_v2])
    assert store.get_file_hashes()["net/wg.md"] == "h1-new"

    # Deleting missing files removes stale chunks
    removed = store.delete_missing_files({"net/wg.md"})
    assert removed == 1
    assert store.get_file_hashes() == {"net/wg.md": "h1-new"}
