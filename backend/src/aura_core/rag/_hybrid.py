"""Shared LanceDB hybrid vector + native BM25 FTS RRF helpers."""

from __future__ import annotations

import contextlib
from typing import Any

import lancedb
from lancedb.index import FTS

from aura_core.rag.embedder import EmbedderProtocol


def escape_sql_literal(value: str) -> str:
    """Escape single quotes for DataFusion SQL filter expressions."""
    return value.replace("'", "''")


def rebuild_fts_index(table: lancedb.table.Table, column: str = "text") -> None:
    """Rebuild native Rust LanceDB BM25 FTS index on `column`."""
    with contextlib.suppress(Exception):
        table.create_index(column, config=FTS(), replace=True)


def hybrid_rrf_search(
    table: lancedb.table.Table,
    embedder: EmbedderProtocol,
    query_text: str,
    *,
    id_field: str,
    top_k: int,
    min_score: float = 0.0,
    where_expr: str | None = None,
) -> list[tuple[float, dict[str, Any]]]:
    """Execute dense cosine + BM25 FTS search and fuse hits with RRF."""
    if table.count_rows() == 0 or not query_text.strip() or top_k <= 0:
        return []

    fetch_k = max(top_k * 3, 12)
    q_vec = embedder.embed_query(query_text)
    dense_q = table.search(q_vec, query_type="vector").metric("cosine")
    if where_expr:
        dense_q = dense_q.where(where_expr, prefilter=True)
    dense_rows = dense_q.limit(fetch_k).to_list()

    fts_rows: list[dict[str, Any]] = []
    try:
        fts_q = table.search(query_text, query_type="fts")
        if where_expr:
            fts_q = fts_q.where(where_expr, prefilter=True)
        fts_rows = fts_q.limit(fetch_k).to_list()
    except (ValueError, RuntimeError, OSError):
        fts_rows = []

    dense_by_id: dict[str, tuple[int, dict[str, Any]]] = {
        str(row[id_field]): (rank, row) for rank, row in enumerate(dense_rows)
    }
    fts_by_id: dict[str, tuple[int, dict[str, Any]]] = {
        str(row[id_field]): (rank, row) for rank, row in enumerate(fts_rows)
    }

    scored: list[tuple[float, float, dict[str, Any]]] = []
    for cid in dense_by_id.keys() | fts_by_id.keys():
        d_entry = dense_by_id.get(cid)
        f_entry = fts_by_id.get(cid)
        row = (d_entry[1] if d_entry else None) or f_entry[1]  # type: ignore[index]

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
        scored.append((rrf, score, row))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [(score, row) for _, score, row in scored]
