"""Embedded LanceDB vector store for Markdown vault chunks."""

from __future__ import annotations

import contextlib
import threading
from dataclasses import dataclass
from pathlib import Path

import lancedb
import pyarrow as pa
from lancedb.index import FTS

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
            self._rebuild_fts_index(table)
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
            if stale and table.count_rows() > 0:
                self._rebuild_fts_index(table)
            return len(stale)

    @staticmethod
    def _rebuild_fts_index(table: lancedb.table.Table) -> None:
        with contextlib.suppress(Exception):
            table.create_index("text", config=FTS(), replace=True)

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
            f"source_path LIKE '{_escape_sql_literal(norm_prefix)}%'"
            if norm_prefix
            else None
        )
        fetch_k = max(top_k * 3, 12)

        with self._lock:
            table = self._open_table_if_exists()
            if table is None or table.count_rows() == 0:
                return []

            q_vec = self._embedder.embed_query(query_text)
            dense_q = table.search(q_vec, query_type="vector").metric("cosine")
            if where_expr:
                dense_q = dense_q.where(where_expr, prefilter=True)
            dense_rows = dense_q.limit(fetch_k).to_list()

            fts_rows: list[dict] = []
            try:
                fts_q = table.search(query_text, query_type="fts")
                if where_expr:
                    fts_q = fts_q.where(where_expr, prefilter=True)
                fts_rows = fts_q.limit(fetch_k).to_list()
            except (ValueError, RuntimeError, OSError):
                fts_rows = []

        dense_by_id: dict[str, tuple[int, dict]] = {
            row["chunk_id"]: (rank, row) for rank, row in enumerate(dense_rows)
        }
        fts_by_id: dict[str, tuple[int, dict]] = {
            row["chunk_id"]: (rank, row) for rank, row in enumerate(fts_rows)
        }

        scored: list[tuple[float, float, RetrievedChunk]] = []
        for cid in dense_by_id.keys() | fts_by_id.keys():
            d_entry = dense_by_id.get(cid)
            f_entry = fts_by_id.get(cid)
            row = (d_entry[1] if d_entry else None) or f_entry[1]  # type: ignore[index]
            if norm_prefix and not str(row["source_path"]).startswith(norm_prefix):
                continue

            d_rank = d_entry[0] if d_entry else None
            f_rank = f_entry[0] if f_entry else None
            dense_score = (
                max(0.0, 1.0 - float(d_entry[1].get("_distance", 0.0)))
                if d_entry is not None
                else 0.0
            )
            bm25_floor = min(0.95, 0.35 + 0.15 / (1 + f_rank)) if f_rank is not None else 0.0
            score = max(dense_score, bm25_floor)
            if score < min_score:
                continue

            rrf = (1.0 / (60 + d_rank) if d_rank is not None else 0.0) + (
                1.0 / (60 + f_rank) if f_rank is not None else 0.0
            )
            scored.append(
                (
                    rrf,
                    score,
                    RetrievedChunk(
                        source_path=row["source_path"],
                        heading=row["heading"],
                        text=row["text"],
                        score=score,
                    ),
                )
            )

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [chunk for _, _, chunk in scored[:top_k]]
