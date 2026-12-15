"""Embedded LanceDB vector store for Markdown vault chunks."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import lancedb
import pyarrow as pa

from aura_core.rag.chunker import MarkdownChunk
from aura_core.rag.embedder import EmbedderProtocol

TABLE_NAME = "vault_chunks"


@dataclass(slots=True)
class RetrievedChunk:
    """Single semantic search hit returned from LanceDB."""

    source_path: str
    heading: str
    text: str
    score: float


def _escape_sql_literal(value: str) -> str:
    return value.replace("'", "''")


class LanceVaultStore:
    """Thread-safe embedded LanceDB store with hash-based incremental updates."""

    def __init__(self, db_dir: Path, embedder: EmbedderProtocol) -> None:
        self._db_dir = db_dir
        self._db_dir.mkdir(parents=True, exist_ok=True)
        self._embedder = embedder
        self._lock = threading.RLock()
        self._db = lancedb.connect(str(self._db_dir))
        self._schema = pa.schema(
            [
                pa.field("chunk_id", pa.string()),
                pa.field("source_path", pa.string()),
                pa.field("heading", pa.string()),
                pa.field("text", pa.string()),
                pa.field("file_sha256", pa.string()),
                pa.field("mtime", pa.float64()),
                pa.field("vector", pa.list_(pa.float32(), embedder.dimension)),
            ]
        )

    def _open_table_if_exists(self) -> lancedb.table.Table | None:
        if TABLE_NAME not in self._db.list_tables().tables:
            return None
        return self._db.open_table(TABLE_NAME)

    def _get_or_create_table(self) -> lancedb.table.Table:
        table = self._open_table_if_exists()
        if table is None:
            table = self._db.create_table(TABLE_NAME, schema=self._schema)
        return table

    def get_file_hashes(self) -> dict[str, str]:
        """Return `{source_path: file_sha256}` without materializing dense vector columns."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is None:
                return {}
            row_count = table.count_rows()
            if row_count == 0:
                return {}
            arrow_tbl = (
                table.search()
                .select(["source_path", "file_sha256"])
                .limit(row_count)
                .to_arrow()
            )
            if arrow_tbl.num_rows == 0:
                return {}
            paths = arrow_tbl["source_path"].to_pylist()
            hashes = arrow_tbl["file_sha256"].to_pylist()
            return dict(zip(paths, hashes, strict=True))

    def upsert_file(self, rel_path: str, chunks: list[MarkdownChunk]) -> int:
        """Replace chunks for `rel_path`, embedding first so failures preserve existing vectors."""
        vectors = self._embedder.embed_texts([c.text for c in chunks]) if chunks else []
        with self._lock:
            table = self._get_or_create_table()
            table.delete(f"source_path = '{_escape_sql_literal(rel_path)}'")
            if not chunks:
                return 0

            rows = [
                {
                    "chunk_id": chunk.chunk_id,
                    "source_path": chunk.source_path,
                    "heading": chunk.heading,
                    "text": chunk.text,
                    "file_sha256": chunk.file_sha256,
                    "mtime": chunk.mtime,
                    "vector": vec,
                }
                for chunk, vec in zip(chunks, vectors, strict=True)
            ]
            table.add(rows)
            return len(rows)

    def delete_missing_files(self, active_paths: set[str]) -> int:
        """Remove chunks for files no longer present in `active_paths`."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is None:
                return 0
            existing = set(self.get_file_hashes().keys())
            stale = existing - active_paths
            for path in stale:
                table.delete(f"source_path = '{_escape_sql_literal(path)}'")
            return len(stale)

    def optimize(self) -> None:
        """Compact LanceDB fragments and prune stale versions."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is not None:
                table.optimize()

    def query(self, query_text: str, top_k: int = 4) -> list[RetrievedChunk]:
        """Return the top-k semantically similar vault chunks."""
        if not query_text.strip() or top_k <= 0:
            return []
        with self._lock:
            table = self._open_table_if_exists()
            if table is None or table.count_rows() == 0:
                return []
            q_vec = self._embedder.embed_query(query_text)
            rows = table.search(q_vec).metric("cosine").limit(top_k).to_list()
        return [
            RetrievedChunk(
                source_path=row["source_path"],
                heading=row["heading"],
                text=row["text"],
                score=max(0.0, 1.0 - float(row.get("_distance", 0.0))),
            )
            for row in rows
        ]
