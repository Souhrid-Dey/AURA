import math
from pathlib import Path
from unittest.mock import patch

from aura_core.rag.embedder import EmbedderProtocol
from aura_core.rag.indexer import VaultIndexer
from aura_core.rag.store import LanceVaultStore


class FakeEmbedder(EmbedderProtocol):
    dimension: int = 4

    def _vec(self, text: str) -> list[float]:
        low = text.lower()
        raw = [
            float(low.count("alpha") + 0.1),
            float(low.count("beta") + 0.1),
            float(low.count("gamma") + 0.1),
            0.1,
        ]
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._vec(query)


def test_indexer_syncs_incrementally_and_quarantines_unsafe_files(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "a.md").write_text("# A\nalpha content", encoding="utf-8")
    (vault / "b.md").write_text("# B\nbeta content", encoding="utf-8")
    (vault / "b.sync-conflict-20261215.md").write_text("stale conflict", encoding="utf-8")

    outside = tmp_path / "outside.md"
    outside.write_text("SECRET", encoding="utf-8")
    sym_created = True
    try:
        (vault / "escape.md").symlink_to(outside)
    except OSError:
        sym_created = False

    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())
    indexer = VaultIndexer(vault, store)

    stats1 = indexer.sync_once()
    assert stats1.updated == 2
    assert stats1.unchanged == 0
    assert stats1.deleted == 0
    assert stats1.skipped_unsafe >= 1

    # Second run with no changes should skip re-embedding
    stats2 = indexer.sync_once()
    assert stats2.updated == 0
    assert stats2.unchanged == 2
    assert stats2.deleted == 0

    # Edit a.md and delete b.md
    (vault / "a.md").write_text("# A\nalpha updated", encoding="utf-8")
    (vault / "b.md").unlink()
    stats3 = indexer.sync_once()
    assert stats3.updated == 1
    assert stats3.unchanged == 0
    assert stats3.deleted == 1

    # Verify symlink guard explicitly if OS blocked symlink creation
    if not sym_created:
        with patch.object(Path, "is_symlink", return_value=True):
            stats4 = indexer.sync_once()
            assert stats4.skipped_unsafe >= 1


def test_indexer_ingests_txt_csv_pdf_and_quarantines_corrupt_pdf(tmp_path: Path) -> None:
    import io

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / ".obsidian").mkdir()
    (vault / ".obsidian" / "workspace.json").write_text("{}", encoding="utf-8")
    (vault / "notes.txt").write_text("alpha text document note", encoding="utf-8")
    (vault / "ports.csv").write_text("service,port\nbeta,51820\n", encoding="utf-8")

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 72 120 Td (gamma manual pdf text) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    (vault / "manual.pdf").write_bytes(pdf_buf.getvalue())
    (vault / "broken.pdf").write_bytes(b"not actually a pdf at all")

    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())
    indexer = VaultIndexer(vault, store)
    stats = indexer.sync_once()

    assert stats.updated == 3
    assert stats.skipped_unsafe >= 2  # .obsidian + broken.pdf
    hashes = store.get_file_hashes()
    assert "notes.txt" in hashes
    assert "ports.csv" in hashes
    assert "manual.pdf" in hashes
    assert "broken.pdf" not in hashes


def test_indexer_batches_fts_rebuild_once_per_sync(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "one.md").write_text("# One\nalpha note", encoding="utf-8")
    (vault / "two.md").write_text("# Two\nbeta note", encoding="utf-8")
    (vault / "three.md").write_text("# Three\ngamma note", encoding="utf-8")

    store = LanceVaultStore(tmp_path / "lancedb", FakeEmbedder())
    indexer = VaultIndexer(vault, store)

    rebuild_calls = 0
    orig_rebuild = store.rebuild_fts_index

    def _counting_rebuild() -> None:
        nonlocal rebuild_calls
        rebuild_calls += 1
        orig_rebuild()

    with patch.object(store, "rebuild_fts_index", side_effect=_counting_rebuild):
        stats = indexer.sync_once()

    assert stats.updated == 3
    assert rebuild_calls == 1
