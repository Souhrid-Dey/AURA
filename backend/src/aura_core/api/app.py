"""FastAPI application wiring security, storage, RAG, SearXNG, and Ollama streaming."""

from __future__ import annotations

import asyncio
import signal
import sqlite3
import time
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from aura_core.api.schemas import (
    CancelRequestSchema,
    ChatRequestSchema,
    CreateMemoryRequestSchema,
    MemoryItemSchema,
    MessageRecordSchema,
    ReindexResponseSchema,
    SaveNoteRequestSchema,
    SaveNoteResponseSchema,
    SessionSummarySchema,
    SystemStatusSchema,
)
from aura_core.config.settings import AuraSettings, load_settings
from aura_core.llm.ollama_client import OllamaClient
from aura_core.llm.router import (
    RouteDecision,
    extract_prompt_directives,
    route_query,
)
from aura_core.llm.sentence_splitter import SentenceSplitter
from aura_core.memory.extractor import extract_and_persist_memories
from aura_core.rag.embedder import EmbedderProtocol, FastEmbedAdapter
from aura_core.rag.indexer import VaultIndexer
from aura_core.rag.memory_store import LanceMemoryStore
from aura_core.rag.store import LanceVaultStore
from aura_core.search.searxng import SearxngClient
from aura_core.security.auth import (
    AuthError,
    AuthRateLimiter,
    TokenRegistry,
    validate_ws_origin,
    verify_bearer_token,
)
from aura_core.security.prompt_guard import (
    build_system_prompt,
    load_custom_persona,
    wrap_external_data,
)
from aura_core.security.ssrf import SsrfSafeHttpClient
from aura_core.security.vault_guard import sanitize_note_slug
from aura_core.storage.budget import allocate_context_budget, estimate_tokens
from aura_core.storage.db import DatabaseStore


def create_app(
    settings: AuraSettings | None = None,
    *,
    embedder: EmbedderProtocol | None = None,
    memory_store: LanceMemoryStore | None = None,
    ollama_client: Any | None = None,
    searx_client: Any | None = None,
    start_watcher: bool = True,
) -> FastAPI:
    """Create and configure the AURA FastAPI server."""
    cfg = settings or load_settings()
    token_registry = TokenRegistry(
        initial_raw=cfg.aura_device_tokens_sha256,
        token_file=cfg.aura_device_tokens_file,
    )
    rate_limiter = AuthRateLimiter(max_failures=12, window_sec=60.0)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, lambda *_: token_registry.reload())

    db_store = DatabaseStore(
        db_path=cfg.db_path,
        db_key=cfg.aura_db_key,
        allow_plaintext_dev=cfg.aura_dev_allow_plaintext_db,
    )
    active_embedder = embedder or FastEmbedAdapter(
        model_name=cfg.fastembed_model,
        cache_dir=cfg.aura_data_dir / "models" / "fastembed",
    )
    rag_store = LanceVaultStore(cfg.lancedb_dir, active_embedder)
    active_memory_store = memory_store or LanceMemoryStore(cfg.lancedb_dir, active_embedder)
    indexer = VaultIndexer(cfg.vault_dir, rag_store)
    active_ollama = ollama_client or OllamaClient(
        base_url=cfg.ollama_base_url,
        fast_keep_alive=OllamaClient.parse_keep_alive(cfg.ollama_fast_keep_alive),
        deep_keep_alive=OllamaClient.parse_keep_alive(cfg.ollama_deep_keep_alive),
        num_ctx=cfg.ollama_num_ctx,
    )
    active_searx = searx_client or SearxngClient(
        base_url=cfg.searxng_base_url,
        http_client=SsrfSafeHttpClient(),
    )

    active_status_http = httpx.AsyncClient(timeout=1.0)
    active_ws_devices: dict[WebSocket, str] = {}
    summary_tasks: dict[str, asyncio.Task[None]] = {}

    async def _run_idle_summary(target_sess_id: str) -> None:
        cancel_flag = asyncio.Event()
        try:
            recent = db_store.get_recent_messages(target_sess_id, limit=12)
            if not recent:
                return
            transcript = "\n".join(f"{m.role}: {m.content[:300]}" for m in recent)
            sum_decision = RouteDecision(
                model=cfg.fast_model,
                think=False,
                mode="fast",
                max_thinking_tokens=0,
                max_visible_tokens=200,
                ollama_num_predict=200,
            )
            sum_msgs = [
                {
                    "role": "system",
                    "content": "Summarize the prior conversation concisely in 2-3 sentences preserving facts and technical decisions.",
                },
                {"role": "user", "content": f"Summarize this conversation:\n{transcript}"},
            ]
            parts: list[str] = []
            async for chunk in active_ollama.stream_chat(sum_msgs, sum_decision, cancel_flag):
                if chunk.kind == "content":
                    parts.append(chunk.text)
            summary_text = "".join(parts).strip()
            if summary_text:
                db_store.update_session_summary(target_sess_id, summary_text)
                ep = db_store.upsert_episodic_memory(target_sess_id, summary_text)
                await asyncio.to_thread(
                    active_memory_store.upsert,
                    memory_id=ep.id,
                    kind=ep.kind,
                    content=ep.content,
                    created_at=ep.created_at,
                )
        except asyncio.CancelledError:
            cancel_flag.set()
            raise
        except (httpx.HTTPError, ValueError, RuntimeError, OSError):
            return

    async def _run_post_turn(
        target_sess_id: str,
        user_text: str,
        assistant_text: str,
        need_summary: bool,
    ) -> None:
        cancel_flag = asyncio.Event()
        try:
            if need_summary:
                await _run_idle_summary(target_sess_id)
            if assistant_text.strip():
                await extract_and_persist_memories(
                    session_id=target_sess_id,
                    user_text=user_text,
                    assistant_text=assistant_text,
                    db_store=db_store,
                    memory_store=active_memory_store,
                    ollama_client=active_ollama,
                    settings=cfg,
                    cancel_event=cancel_flag,
                )
        except asyncio.CancelledError:
            cancel_flag.set()
            raise
        except (httpx.HTTPError, ValueError, RuntimeError, OSError):
            return

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        cfg.vault_dir.mkdir(parents=True, exist_ok=True)
        (cfg.vault_dir / "inbox").mkdir(parents=True, exist_ok=True)
        db_store.init()
        if start_watcher:
            indexer.sync_once()
            indexer.start_watcher()
        try:
            yield
        finally:
            for task in list(summary_tasks.values()):
                if not task.done():
                    task.cancel()
            summary_tasks.clear()
            if hasattr(active_ollama, "aclose"):
                await active_ollama.aclose()
            if hasattr(active_searx, "aclose"):
                await active_searx.aclose()
            await active_status_http.aclose()
            indexer.stop_watcher()
            db_store.close()

    docs_url = "/docs" if cfg.aura_allow_insecure_localhost else None
    openapi_url = "/openapi.json" if cfg.aura_allow_insecure_localhost else None
    app = FastAPI(
        title="AURA Orchestrator",
        version="0.3.0",
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=openapi_url,
    )

    async def _close_revoked_websockets() -> None:
        current_devices = set(token_registry.hashes.keys())
        for ws, dev_id in list(active_ws_devices.items()):
            if dev_id not in current_devices:
                active_ws_devices.pop(ws, None)
                with suppress(RuntimeError, OSError, WebSocketDisconnect):
                    await ws.close(code=4003)

    def require_device(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> str:
        token_registry.reload_if_changed()
        client_ip = request.client.host if request.client else "unknown"
        bucket = AuthRateLimiter.make_key(client_ip, authorization)
        if rate_limiter.is_blocked(bucket):
            raise HTTPException(status_code=429, detail="Too many failed authentication attempts.")
        try:
            device = verify_bearer_token(authorization, token_registry.hashes)
            rate_limiter.reset(bucket)
            return device
        except AuthError as exc:
            rate_limiter.record_failure(bucket)
            raise HTTPException(status_code=401, detail="Unauthorized") from exc

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/status", response_model=SystemStatusSchema)
    async def get_system_status(_: str = Depends(require_device)) -> SystemStatusSchema:
        async def _probe(url: str) -> bool:
            try:
                resp = await active_status_http.get(url)
                return resp.status_code < 500
            except (httpx.HTTPError, OSError):
                return False

        ollama_ok, searx_ok = await asyncio.gather(
            _probe(f"{cfg.ollama_base_url.rstrip('/')}/api/tags"),
            _probe(f"{cfg.searxng_base_url.rstrip('/')}/healthz"),
        )
        indexed_count = len(await asyncio.to_thread(rag_store.get_file_hashes))
        return SystemStatusSchema(
            status="ok",
            fast_model=cfg.fast_model,
            deep_model=cfg.deep_model,
            num_ctx=cfg.ollama_num_ctx,
            ollama_reachable=ollama_ok,
            searxng_reachable=searx_ok,
            indexed_files=indexed_count,
        )

    @app.get("/api/v1/sessions", response_model=list[SessionSummarySchema])
    def list_sessions(_: str = Depends(require_device)) -> list[SessionSummarySchema]:
        return [
            SessionSummarySchema(
                id=s.id,
                title=s.title,
                created_at=s.created_at,
                summary=s.summary,
            )
            for s in db_store.list_sessions()
        ]

    @app.get(
        "/api/v1/sessions/{session_id}/messages",
        response_model=list[MessageRecordSchema],
    )
    def get_session_messages(
        session_id: str,
        limit: int = 200,
        _: str = Depends(require_device),
    ) -> list[MessageRecordSchema]:
        bounded = min(max(limit, 1), 500)
        return [
            MessageRecordSchema(
                id=m.id,
                session_id=m.session_id,
                role=m.role,
                content=m.content,
                thinking=m.thinking,
                sentiment=m.sentiment,
                model_used=m.model_used,
                token_count=m.token_count,
                created_at=m.created_at,
            )
            for m in db_store.get_recent_messages(session_id, limit=bounded)
        ]

    @app.delete("/api/v1/sessions/{session_id}")
    async def delete_session(
        session_id: str,
        _: str = Depends(require_device),
    ) -> dict[str, bool]:
        deleted = db_store.delete_session(session_id)
        if deleted:
            await asyncio.to_thread(active_memory_store.delete, f"ep:{session_id}")
        return {"deleted": deleted}

    @app.get("/api/v1/memories", response_model=list[MemoryItemSchema])
    def list_memories(
        kind: str | None = None,
        q: str | None = None,
        limit: int = 50,
        _: str = Depends(require_device),
    ) -> list[MemoryItemSchema]:
        rows = db_store.list_memories(kind=kind, query=q, limit=min(max(limit, 1), 200))
        return [
            MemoryItemSchema(
                id=m.id,
                kind=m.kind,
                content=m.content,
                topic_key=m.topic_key,
                source_session_id=m.source_session_id,
                confidence=m.confidence,
                created_at=m.created_at,
                updated_at=m.updated_at,
                supersedes_id=m.supersedes_id,
            )
            for m in rows
        ]

    @app.post("/api/v1/memories", response_model=MemoryItemSchema)
    async def create_memory(
        body: CreateMemoryRequestSchema,
        _: str = Depends(require_device),
    ) -> MemoryItemSchema:
        rec = db_store.add_memory(
            kind=body.kind,
            content=body.content,
            topic_key=body.topic_key,
        )
        await asyncio.to_thread(
            active_memory_store.upsert,
            memory_id=rec.id,
            kind=rec.kind,
            content=rec.content,
            created_at=rec.created_at,
        )
        return MemoryItemSchema(
            id=rec.id,
            kind=rec.kind,
            content=rec.content,
            topic_key=rec.topic_key,
            source_session_id=rec.source_session_id,
            confidence=rec.confidence,
            created_at=rec.created_at,
            updated_at=rec.updated_at,
            supersedes_id=rec.supersedes_id,
        )

    @app.delete("/api/v1/memories/{memory_id}")
    async def delete_memory(
        memory_id: str,
        _: str = Depends(require_device),
    ) -> dict[str, bool]:
        deleted = db_store.deactivate_memory(memory_id)
        if deleted:
            await asyncio.to_thread(active_memory_store.delete, memory_id)
        return {"deleted": deleted}

    @app.post("/api/v1/rag/reindex", response_model=ReindexResponseSchema)
    async def reindex_vault(_: str = Depends(require_device)) -> ReindexResponseSchema:
        stats = await asyncio.to_thread(indexer.sync_once)
        return ReindexResponseSchema(
            scanned=stats.scanned,
            updated=stats.updated,
            unchanged=stats.unchanged,
            deleted=stats.deleted,
            skipped_unsafe=stats.skipped_unsafe,
        )

    @app.post("/api/v1/notes/save", response_model=SaveNoteResponseSchema)
    def save_note(
        body: SaveNoteRequestSchema,
        _: str = Depends(require_device),
    ) -> SaveNoteResponseSchema:
        inbox_dir = (cfg.vault_dir / "inbox").resolve()
        inbox_dir.mkdir(parents=True, exist_ok=True)
        slug = sanitize_note_slug(body.title)
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        target = (inbox_dir / f"{slug}-{stamp}.md").resolve()
        if not target.is_relative_to(inbox_dir):
            raise HTTPException(status_code=400, detail="Invalid target path.")

        tag_line = ", ".join(body.tags)
        note_md = (
            f"---\ntitle: {body.title}\ntags: [{tag_line}]\n"
            f"created_at: {datetime.now(UTC).isoformat()}\n---\n\n"
            f"{body.content}\n"
        )
        target.write_text(note_md, encoding="utf-8")
        rel = target.relative_to(cfg.vault_dir.resolve()).as_posix()
        return SaveNoteResponseSchema(saved_path=rel)

    @app.websocket("/ws/chat")
    async def ws_chat(websocket: WebSocket) -> None:
        token_registry.reload_if_changed()
        client_ip = websocket.client.host if websocket.client else "unknown"
        auth_hdr = websocket.headers.get("authorization")
        bucket = AuthRateLimiter.make_key(client_ip, auth_hdr)
        if rate_limiter.is_blocked(bucket):
            await websocket.close(code=4029)
            return
        try:
            validate_ws_origin(websocket.headers.get("origin"))
            device_id = verify_bearer_token(auth_hdr, token_registry.hashes)
            rate_limiter.reset(bucket)
        except AuthError:
            rate_limiter.record_failure(bucket)
            await websocket.close(code=4003)
            return

        await websocket.accept()
        active_ws_devices[websocket] = device_id
        send_lock = asyncio.Lock()
        active_cancels: dict[str, asyncio.Event] = {}
        active_tasks: set[asyncio.Task[None]] = set()

        async def send_event(payload: dict[str, Any]) -> None:
            async with send_lock:
                await websocket.send_json(payload)

        async def handle_chat(req: ChatRequestSchema) -> None:
            req_id = str(req.request_id)
            sess_id = str(req.session_id)
            prev_summary = summary_tasks.pop(sess_id, None)
            if prev_summary is not None and not prev_summary.done():
                prev_summary.cancel()
            cancel_ev = asyncio.Event()
            active_cancels[req_id] = cancel_ev
            started = time.monotonic()

            try:
                directives = extract_prompt_directives(req.prompt)

                # Fast direct pin via `/remember <text>` (no LLM/web roundtrip)
                if directives.remember_text is not None:
                    if not directives.remember_text.strip():
                        await send_event(
                            {
                                "type": "error",
                                "request_id": req_id,
                                "code": "INVALID_DIRECTIVE",
                                "message": "Provide a fact or decision after /remember.",
                            }
                        )
                        return
                    rec = db_store.add_memory(
                        kind="fact",
                        content=directives.remember_text.strip(),
                        source_session_id=sess_id,
                    )
                    await asyncio.to_thread(
                        active_memory_store.upsert,
                        memory_id=rec.id,
                        kind=rec.kind,
                        content=rec.content,
                        created_at=rec.created_at,
                    )
                    reply_text = f"Remembered: {rec.content}"
                    await send_event(
                        {
                            "type": "meta",
                            "request_id": req_id,
                            "model": cfg.fast_model,
                            "mode": "fast",
                            "rag_sources": [],
                            "web_sources": [],
                            "memory_sources": [f"fact: {rec.content[:80]}"],
                        }
                    )
                    await send_event(
                        {"type": "content_delta", "request_id": req_id, "text": reply_text}
                    )
                    if req.io_mode in ("text_speech", "speech_speech"):
                        await send_event(
                            {
                                "type": "sentence_ready",
                                "request_id": req_id,
                                "seq": 1,
                                "text": reply_text,
                            }
                        )
                    await send_event(
                        {
                            "type": "done",
                            "request_id": req_id,
                            "prompt_tokens": 0,
                            "completion_tokens": estimate_tokens(reply_text),
                            "elapsed_ms": int((time.monotonic() - started) * 1000),
                        }
                    )
                    return

                parsed_folder = directives.rag_folder
                query_text = directives.clean_prompt or req.prompt

                async def _fetch_rag() -> list:
                    if not req.use_rag:
                        return []
                    return await asyncio.to_thread(
                        rag_store.query,
                        query_text,
                        cfg.rag_top_k,
                        cfg.rag_min_score,
                        parsed_folder,
                    )

                async def _fetch_memories() -> list:
                    if directives.no_memory or cfg.memory_top_k <= 0:
                        return []
                    return await asyncio.to_thread(
                        active_memory_store.query,
                        query_text,
                        cfg.memory_top_k,
                        cfg.rag_min_score,
                    )

                async def _fetch_web() -> list:
                    if not req.use_web:
                        return []
                    return await active_searx.search(
                        query_text,
                        max_results=cfg.search_max_results,
                        fetch_top_pages=cfg.search_fetch_top_pages,
                    )

                rag_hits, mem_hits, web_hits = await asyncio.gather(
                    _fetch_rag(),
                    _fetch_memories(),
                    _fetch_web(),
                )

                context_blocks: list[str] = []
                memory_sources: list[str] = []
                for mem in mem_hits:
                    memory_sources.append(f"{mem.kind}: {mem.content[:80]}")
                    stamp = mem.created_at[:10] if mem.created_at else "recent"
                    context_blocks.append(
                        wrap_external_data(
                            f"memory:{mem.kind}:{stamp}",
                            "memory",
                            f"[{mem.kind} | {stamp}] {mem.content}",
                        )
                    )

                rag_sources: list[str] = []
                for hit in rag_hits:
                    rag_sources.append(hit.source_path)
                    label = f"{hit.source_path}#{hit.heading}" if hit.heading else hit.source_path
                    context_blocks.append(wrap_external_data(label, "vault", hit.text))

                web_sources: list[str] = []
                for hit in web_hits:
                    if hit.url:
                        web_sources.append(hit.url)
                    body_text = hit.page_text or hit.snippet
                    if body_text:
                        context_blocks.append(
                            wrap_external_data(hit.url or hit.title, "web", body_text)
                        )

                decision = route_query(
                    prompt=req.prompt,
                    reasoning_mode=req.reasoning_mode,
                    io_mode=req.io_mode,
                    use_web=req.use_web,
                    rag_chunk_count=len(rag_hits),
                    settings=cfg,
                )

                await send_event(
                    {
                        "type": "meta",
                        "request_id": req_id,
                        "model": decision.model,
                        "mode": decision.mode,
                        "rag_sources": rag_sources,
                        "web_sources": web_sources,
                        "memory_sources": memory_sources,
                    }
                )

                custom_persona = load_custom_persona(cfg.aura_data_dir)
                system_prompt = build_system_prompt(
                    req.sentiment,
                    req.tone_enabled,
                    custom_persona=custom_persona,
                )
                sess_record = db_store.get_session(sess_id)
                history = db_store.get_recent_messages(sess_id, limit=40)
                effective_user_prompt = decision.clean_prompt or query_text
                alloc = allocate_context_budget(
                    system_prompt=system_prompt,
                    context_blocks=context_blocks,
                    history=history,
                    user_prompt=effective_user_prompt,
                    mode=decision.mode,
                    io_mode=req.io_mode,
                    num_ctx=cfg.ollama_num_ctx,
                    session_summary=sess_record.summary if sess_record else None,
                )

                messages: list[dict[str, str]] = [{"role": "system", "content": alloc.system_prompt}]
                messages.extend(alloc.history_messages)
                if alloc.context_blocks:
                    messages.append(
                        {
                            "role": "system",
                            "content": "Retrieved External Data:\n" + "\n\n".join(alloc.context_blocks),
                        }
                    )
                messages.append({"role": "user", "content": alloc.user_prompt})

                db_store.append_message(
                    sess_id,
                    "user",
                    effective_user_prompt,
                    sentiment=req.sentiment,
                    token_count=estimate_tokens(effective_user_prompt),
                )

                splitter = SentenceSplitter()
                sentence_seq = 0
                thinking_parts: list[str] = []
                content_parts: list[str] = []

                async for chunk in active_ollama.stream_chat(messages, decision, cancel_ev):
                    if cancel_ev.is_set():
                        break
                    if chunk.kind == "thinking":
                        thinking_parts.append(chunk.text)
                        await send_event(
                            {"type": "thinking_delta", "request_id": req_id, "text": chunk.text}
                        )
                    else:
                        content_parts.append(chunk.text)
                        await send_event(
                            {"type": "content_delta", "request_id": req_id, "text": chunk.text}
                        )
                        for sentence in splitter.push(chunk.text):
                            sentence_seq += 1
                            await send_event(
                                {
                                    "type": "sentence_ready",
                                    "request_id": req_id,
                                    "seq": sentence_seq,
                                    "text": sentence,
                                }
                            )

                if not cancel_ev.is_set():
                    for sentence in splitter.flush():
                        sentence_seq += 1
                        await send_event(
                            {
                                "type": "sentence_ready",
                                "request_id": req_id,
                                "seq": sentence_seq,
                                "text": sentence,
                            }
                        )

                full_content = "".join(content_parts).strip()
                full_thinking = "".join(thinking_parts).strip() or None
                completion_tokens = estimate_tokens(full_content)
                prompt_tokens = sum(estimate_tokens(m["content"]) for m in messages)

                if full_content:
                    db_store.append_message(
                        sess_id,
                        "assistant",
                        full_content,
                        thinking=full_thinking,
                        model_used=decision.model,
                        token_count=completion_tokens,
                    )

                elapsed_ms = int((time.monotonic() - started) * 1000)
                await send_event(
                    {
                        "type": "done",
                        "request_id": req_id,
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "elapsed_ms": elapsed_ms,
                    }
                )
                input_budget = max(1, alloc.num_ctx - alloc.ollama_num_predict)
                total_session_tokens = (
                    sum(m.token_count or estimate_tokens(m.content) for m in history)
                    + estimate_tokens(effective_user_prompt)
                    + completion_tokens
                )
                need_summary = total_session_tokens > int(0.75 * input_budget)
                if not cancel_ev.is_set() and not directives.no_memory and (need_summary or full_content):
                    summary_tasks[sess_id] = asyncio.create_task(
                        _run_post_turn(
                            sess_id,
                            effective_user_prompt,
                            full_content,
                            need_summary,
                        )
                    )
            except asyncio.CancelledError:
                raise
            except (httpx.HTTPError, ValueError, RuntimeError, OSError, sqlite3.Error):
                await send_event(
                    {
                        "type": "error",
                        "request_id": req_id,
                        "code": "ORCHESTRATION_ERROR",
                        "message": "Request failed due to an internal backend error.",
                    }
                )
            finally:
                active_cancels.pop(req_id, None)

        try:
            while True:
                raw = await websocket.receive_json()
                if token_registry.reload_if_changed():
                    await _close_revoked_websockets()
                if device_id not in token_registry.hashes:
                    await websocket.close(code=4003)
                    break
                msg_type = raw.get("type") if isinstance(raw, dict) else None
                if msg_type == "cancel":
                    try:
                        cancel_req = CancelRequestSchema.model_validate(raw)
                    except ValidationError:
                        await send_event(
                            {
                                "type": "error",
                                "request_id": str(raw.get("request_id", "")),
                                "code": "VALIDATION_ERROR",
                                "message": "Invalid cancel request payload.",
                            }
                        )
                        continue
                    ev = active_cancels.get(str(cancel_req.request_id))
                    if ev is not None:
                        ev.set()
                elif msg_type == "chat_request":
                    try:
                        chat_req = ChatRequestSchema.model_validate(raw)
                    except ValidationError:
                        await send_event(
                            {
                                "type": "error",
                                "request_id": str(raw.get("request_id", "")),
                                "code": "VALIDATION_ERROR",
                                "message": "Invalid chat request payload.",
                            }
                        )
                        continue
                    if len(active_tasks) >= 2:
                        await send_event(
                            {
                                "type": "error",
                                "request_id": str(chat_req.request_id),
                                "code": "CONCURRENCY_LIMIT",
                                "message": "Maximum concurrent requests per connection reached.",
                            }
                        )
                        continue
                    task = asyncio.create_task(handle_chat(chat_req))
                    active_tasks.add(task)
                    task.add_done_callback(active_tasks.discard)
                else:
                    await send_event(
                        {
                            "type": "error",
                            "request_id": str(raw.get("request_id", ""))
                            if isinstance(raw, dict)
                            else "",
                            "code": "VALIDATION_ERROR",
                            "message": "Unsupported WebSocket message type.",
                        }
                    )
        except WebSocketDisconnect:
            for ev in active_cancels.values():
                ev.set()
            for task in list(active_tasks):
                task.cancel()
        finally:
            active_ws_devices.pop(websocket, None)

    return app
