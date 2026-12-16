"""Embedded LanceDB vector store for Markdown vault chunks."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import lancedb
import pyarrow as pa

from aura_core.rag._hybrid import escape_sql_literal, hybrid_rrf_search, rebuild_fts_index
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

    def upsert_file(
        self,
        rel_path: str,
        chunks: list[MarkdownChunk],
        *,
        rebuild_fts: bool = True,
    ) -> int:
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
            if rebuild_fts:
                self._rebuild_fts_index(table)
            return len(rows)

    def delete_missing_files(
        self,
        active_paths: set[str],
        *,
        rebuild_fts: bool = True,
    ) -> int:
        """Remove chunks for files no longer present in `active_paths`."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is None:
                return 0
            existing = set(self.get_file_hashes().keys())
            stale = existing - active_paths
            for path in stale:
                table.delete(f"source_path = '{_escape_sql_literal(path)}'")
            if rebuild_fts and stale and table.count_rows() > 0:
                self._rebuild_fts_index(table)
            return len(stale)

    def rebuild_fts_index(self) -> None:
        """Rebuild the full-text BM25 index once after batch updates or deletions."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is not None and table.count_rows() > 0:
                self._rebuild_fts_index(table)

    @staticmethod
    def _rebuild_fts_index(table: lancedb.table.Table) -> None:
        rebuild_fts_index(table, column="text")

    def optimize(self) -> None:
        """Compact LanceDB fragments and prune stale versions."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is not None:
                table.optimize()

    def query(
        self,
        query_text: str,
        top_k: int = 4,
        min_score: float = 0.0,
        path_prefix: str | None = None,
    ) -> list[RetrievedChunk]:
        """Return top-k hybrid (dense cosine + BM25 FTS via RRF) vault chunks."""
        if not query_text.strip() or top_k <= 0:
            return []
        norm_prefix = path_prefix.lstrip("/") if path_prefix else ""
        where_expr = (
            f"source_path LIKE '{escape_sql_literal(norm_prefix)}%'"
            if norm_prefix
            else None
        )

        with self._lock:
            table = self._open_table_if_exists()
            if table is None or table.count_rows() == 0:
                return []
            ranked = hybrid_rrf_search(
                table,
                self._embedder,
                query_text,
                id_field="chunk_id",
                top_k=top_k,
                min_score=min_score,
                where_expr=where_expr,
            )

        out: list[RetrievedChunk] = []
        for score, row in ranked:
            if norm_prefix and not str(row["source_path"]).startswith(norm_prefix):
                continue
            out.append(
                RetrievedChunk(
                    source_path=str(row["source_path"]),
                    heading=str(row["heading"]),
                    text=str(row["text"]),
                    score=score,
                )
            )
            if len(out) >= top_k:
                break
        return out
