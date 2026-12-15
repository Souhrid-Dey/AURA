"""Single-pass neighbor-aware idle memory extractor using existing fast model."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from aura_core.config.settings import AuraSettings
from aura_core.llm.router import RouteDecision
from aura_core.rag.memory_store import LanceMemoryStore, RetrievedMemory
from aura_core.storage.db import DatabaseStore

_ALLOWED_KINDS = frozenset({"fact", "preference", "decision", "project", "person"})
_JSON_OBJ_RE = re.compile(r"\{[\s\S]*\}")


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    match = _JSON_OBJ_RE.search(raw.strip())
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _token_jaccard(a: str, b: str) -> float:
    ta = set(re.findall(r"[a-z0-9_]+", a.lower()))
    tb = set(re.findall(r"[a-z0-9_]+", b.lower()))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _format_neighbors_prompt(neighbors: list[RetrievedMemory]) -> str:
    if not neighbors:
        return "(none)"
    return "\n".join(
        f"- [id: {n.memory_id}] ({n.kind}) {n.content}" for n in neighbors[:3]
    )


async def _persist_new_memory(
    *,
    db_store: DatabaseStore,
    memory_store: LanceMemoryStore,
    kind: str,
    content: str,
    session_id: str,
    supersedes_id: str | None = None,
) -> None:
    rec = db_store.add_memory(
        kind=kind,
        content=content,
        source_session_id=session_id,
        supersedes_id=supersedes_id,
    )
    await asyncio.to_thread(
        memory_store.upsert,
        memory_id=rec.id,
        kind=rec.kind,
        content=rec.content,
        created_at=rec.created_at,
    )


async def extract_and_persist_memories(
    *,
    session_id: str,
    user_text: str,
    assistant_text: str,
    db_store: DatabaseStore,
    memory_store: LanceMemoryStore,
    ollama_client: Any,
    settings: AuraSettings,
    cancel_event: asyncio.Event,
) -> int:
    """Extract durable user memories & a 1-sentence session gist after a chat turn."""
    if cancel_event.is_set() or not user_text.strip():
        return 0

    query_seed = f"{user_text[:400]}\n{assistant_text[:300]}".strip()
    raw_neighbors = await asyncio.to_thread(
        memory_store.query,
        query_seed,
        5,
        0.50,
    )
    neighbors = [n for n in raw_neighbors if n.kind != "episodic"][:3]
    if not neighbors:
        recent_rows = [
            m for m in db_store.list_memories(limit=6) if m.kind != "episodic"
        ][:3]
        neighbors = [
            RetrievedMemory(
                memory_id=m.id,
                kind=m.kind,
                content=m.content,
                created_at=m.created_at,
                score=0.5,
            )
            for m in recent_rows
        ]
    valid_neighbor_ids = {n.memory_id for n in neighbors}

    decision = RouteDecision(
        model=settings.fast_model,
        think=False,
        mode="fast",
        max_thinking_tokens=0,
        max_visible_tokens=350,
        ollama_num_predict=350,
    )
    prompt = (
        "Extract ONLY durable long-term facts, preferences, decisions, projects, or people from the turn below.\n"
        "Existing Active Related Memories:\n"
        f"{_format_neighbors_prompt(neighbors)}\n\n"
        "Return strict JSON only:\n"
        '{"items": [{"kind": "fact|preference|decision|project|person", "content": "...", "replaces_id": null}], '
        '"session_gist": "concise 1-sentence summary of the conversation"}\n'
        "Rules: Use replaces_id ONLY with an exact id from Existing Active Related Memories when contradicting or updating it; otherwise null.\n\n"
        f"User: {user_text[:1200]}\n"
        f"Assistant: {assistant_text[:1200]}"
    )
    messages = [
        {"role": "system", "content": "You output strict valid JSON only, with zero extra commentary."},
        {"role": "user", "content": prompt},
    ]

    parts: list[str] = []
    async for chunk in ollama_client.stream_chat(messages, decision, cancel_event):
        if cancel_event.is_set():
            return 0
        if chunk.kind == "content":
            parts.append(chunk.text)

    parsed = _extract_json_object("".join(parts))
    if parsed is None:
        return 0

    stored_count = 0
    items = parsed.get("items")
    if isinstance(items, list):
        for raw_item in items[:8]:
            if not isinstance(raw_item, dict):
                continue
            kind = str(raw_item.get("kind", "")).strip().lower()
            content = " ".join(str(raw_item.get("content", "")).split()).strip()
            if kind not in _ALLOWED_KINDS or len(content) < 5:
                continue

            replaces_raw = raw_item.get("replaces_id")
            replaces_id = (
                str(replaces_raw).strip()
                if isinstance(replaces_raw, str) and str(replaces_raw).strip() in valid_neighbor_ids
                else None
            )

            if replaces_id is not None:
                db_store.deactivate_memory(replaces_id)
                await asyncio.to_thread(memory_store.delete, replaces_id)
                await _persist_new_memory(
                    db_store=db_store,
                    memory_store=memory_store,
                    kind=kind,
                    content=content,
                    session_id=session_id,
                    supersedes_id=replaces_id,
                )
                stored_count += 1
                continue

            dup_hits = await asyncio.to_thread(memory_store.query, content, 2, 0.90)
            matched_dup = next(
                (
                    d
                    for d in dup_hits
                    if d.kind == kind
                    and (
                        d.content.strip().lower() == content.lower()
                        or (d.score >= 0.92 and _token_jaccard(d.content, content) >= 0.70)
                    )
                ),
                None,
            )
            if matched_dup is not None:
                db_store.touch_memory(matched_dup.memory_id)
                continue

            await _persist_new_memory(
                db_store=db_store,
                memory_store=memory_store,
                kind=kind,
                content=content,
                session_id=session_id,
            )
            stored_count += 1

    gist = " ".join(str(parsed.get("session_gist", "")).split()).strip()
    if gist:
        ep = db_store.upsert_episodic_memory(session_id, gist)
        await asyncio.to_thread(
            memory_store.upsert,
            memory_id=ep.id,
            kind=ep.kind,
            content=ep.content,
            created_at=ep.created_at,
        )

    return stored_count
