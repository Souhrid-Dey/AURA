import math
from pathlib import Path

import pytest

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


def test_get_file_hashes_projects_metadata_and_optimize_runs(tmp_path: Path) -> None:
    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())
    store.upsert_file(
        "net/wg.md",
        [MarkdownChunk("id-1", "net/wg.md", "WireGuard", "Tunnel setup", "h1", 10.0)],
    )
    store.upsert_file(
        "tts/piper.md",
        [MarkdownChunk("id-2", "tts/piper.md", "Piper", "Voice synthesis", "h2", 11.0)],
    )
    real_table = store._open_table_if_exists()
    assert real_table is not None

    class _NoFullScanTable:
        def __init__(self, inner) -> None:
            self._inner = inner

        def to_arrow(self):
            raise AssertionError("Full table.to_arrow() must not be called in get_file_hashes")

        def search(self, *args, **kwargs):
            return self._inner.search(*args, **kwargs)

        def count_rows(self, *args, **kwargs) -> int:
            return self._inner.count_rows(*args, **kwargs)

    store._open_table_if_exists = lambda: _NoFullScanTable(real_table)  # type: ignore[method-assign]
    assert store.get_file_hashes() == {"net/wg.md": "h1", "tts/piper.md": "h2"}
    store._open_table_if_exists = lambda: real_table  # type: ignore[method-assign]
    store.optimize()


def test_upsert_file_embeds_before_deleting_old_vectors(tmp_path: Path) -> None:
    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())
    store.upsert_file(
        "net/wg.md",
        [MarkdownChunk("id-1", "net/wg.md", "WireGuard", "Original key data", "h1", 10.0)],
    )

    class _FailingEmbedder(FakeEmbedder):
        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            raise RuntimeError("embedding OOM/failure")

    store._embedder = _FailingEmbedder()
    with pytest.raises(RuntimeError, match="embedding OOM/failure"):
        store.upsert_file(
            "net/wg.md",
            [MarkdownChunk("id-1b", "net/wg.md", "WireGuard", "New key data", "h2", 12.0)],
        )

    assert store.get_file_hashes() == {"net/wg.md": "h1"}


def test_hybrid_search_bm25_min_score_and_path_prefix(tmp_path: Path) -> None:
    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())
    store.upsert_file(
        "net/wg.md",
        [MarkdownChunk("id-1", "net/wg.md", "WG", "WireGuard MTU 1420 xyz_token_99 handshake.", "h1", 10.0)],
    )
    store.upsert_file(
        "tts/piper.md",
        [MarkdownChunk("id-2", "tts/piper.md", "Piper", "Piper voice synthesis 22050 Hz.", "h2", 11.0)],
    )
    store.upsert_file(
        "net/dns.md",
        [MarkdownChunk("id-3", "net/dns.md", "DNS", "WireGuard Unbound resolver setup.", "h3", 12.0)],
    )

    bm25_hits = store.query("xyz_token_99", top_k=2, min_score=0.0)
    assert bm25_hits
    assert bm25_hits[0].source_path == "net/wg.md"

    scoped = store.query("setup", top_k=5, min_score=0.0, path_prefix="net/")
    assert scoped
    assert all(h.source_path.startswith("net/") for h in scoped)

    filtered = store.query("sqlite backup", top_k=5, min_score=0.5)
    assert filtered == []
