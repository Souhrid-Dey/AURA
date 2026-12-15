"""Embedded LanceDB hybrid store for AURA's cross-session 2nd-brain memories."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import lancedb
import pyarrow as pa

from aura_core.rag._hybrid import escape_sql_literal, hybrid_rrf_search, rebuild_fts_index
from aura_core.rag.embedder import EmbedderProtocol

MEMORY_TABLE_NAME = "aura_memories"


@dataclass(slots=True)
class RetrievedMemory:
    """Single active long-term memory recalled via hybrid vector + BM25 search."""

    memory_id: str
    kind: str
    content: str
    created_at: str
    score: float


class LanceMemoryStore:
    """Thread-safe embedded LanceDB store indexing SQLCipher `memories` for semantic recall."""

    def __init__(self, db_dir: Path, embedder: EmbedderProtocol) -> None:
        self._db_dir = db_dir
        self._db_dir.mkdir(parents=True, exist_ok=True)
        self._embedder = embedder
        self._lock = threading.RLock()
        self._db = lancedb.connect(str(self._db_dir))
        self._schema = pa.schema(
            [
                pa.field("memory_id", pa.string()),
                pa.field("kind", pa.string()),
                pa.field("content", pa.string()),
                pa.field("created_at", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), embedder.dimension)),
            ]
        )

    def _open_table_if_exists(self) -> lancedb.table.Table | None:
        if MEMORY_TABLE_NAME not in self._db.list_tables().tables:
            return None
        return self._db.open_table(MEMORY_TABLE_NAME)

    def _get_or_create_table(self) -> lancedb.table.Table:
        table = self._open_table_if_exists()
        if table is None:
            table = self._db.create_table(MEMORY_TABLE_NAME, schema=self._schema)
        return table

    def upsert(
        self,
        *,
        memory_id: str,
        kind: str,
        content: str,
        created_at: str,
    ) -> None:
        """Embed and upsert an active memory entry by ID."""
        cleaned = content.strip()
        if not cleaned:
            return
        vector = self._embedder.embed_texts([cleaned])[0]
        with self._lock:
            table = self._get_or_create_table()
            table.delete(f"memory_id = '{escape_sql_literal(memory_id)}'")
            table.add(
                [
                    {
                        "memory_id": memory_id,
                        "kind": kind.strip().lower(),
                        "content": cleaned,
                        "created_at": created_at,
                        "vector": vector,
                    }
                ]
            )
            rebuild_fts_index(table, column="content")

    def delete(self, memory_id: str) -> None:
        """Delete a memory vector row from LanceDB."""
        with self._lock:
            table = self._open_table_if_exists()
            if table is None:
                return
            table.delete(f"memory_id = '{escape_sql_literal(memory_id)}'")
            if table.count_rows() > 0:
                rebuild_fts_index(table, column="content")

    def query(
        self,
        query_text: str,
        top_k: int = 4,
        min_score: float = 0.25,
    ) -> list[RetrievedMemory]:
        """Return top-k active memories ranked via dense cosine + BM25 FTS RRF."""
        if not query_text.strip() or top_k <= 0:
            return []
        with self._lock:
            table = self._open_table_if_exists()
            if table is None or table.count_rows() == 0:
                return []
            ranked = hybrid_rrf_search(
                table,
                self._embedder,
                query_text,
                id_field="memory_id",
                top_k=top_k,
                min_score=min_score,
            )
        return [
            RetrievedMemory(
                memory_id=str(row["memory_id"]),
                kind=str(row["kind"]),
                content=str(row["content"]),
                created_at=str(row["created_at"]),
                score=score,
            )
            for score, row in ranked[:top_k]
        ]
