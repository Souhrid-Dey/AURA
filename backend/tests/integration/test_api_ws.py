import asyncio
import math
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from aura_core.api.app import create_app
from aura_core.config.settings import AuraSettings
from aura_core.llm.ollama_client import LlmChunk
from aura_core.llm.router import RouteDecision
from aura_core.rag.embedder import EmbedderProtocol
from aura_core.search.searxng import WebSearchHit
from aura_core.security.auth import hash_token


class _FakeEmbedder(EmbedderProtocol):
    dimension: int = 4

    def _vec(self, text: str) -> list[float]:
        raw = [float(len(text) % 7 + 1), 1.0, 1.0, 1.0]
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._vec(query)


class _FakeOllama:
    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        decision: RouteDecision,
        cancel_event: asyncio.Event,
    ) -> AsyncIterator[LlmChunk]:
        yield LlmChunk(kind="thinking", text="checking vault notes")
        await asyncio.sleep(0)
        if cancel_event.is_set():
            return
        yield LlmChunk(kind="content", text="First sentence. ")
        yield LlmChunk(kind="content", text="Second sentence!")


class _FakeSearx:
    async def search(
        self,
        query: str,
        max_results: int = 4,
        fetch_top_pages: int = 2,
    ) -> list[WebSearchHit]:
        return [
            WebSearchHit(
                title="Public Doc",
                url="https://example.org/doc",
                snippet="Snippet",
                page_text="Clean web content.",
            )
        ]


def _make_settings(tmp_path: Path, raw_token: str = "dev-token-123456") -> AuraSettings:
    data_dir = tmp_path / "aura_data"
    (data_dir / "vault").mkdir(parents=True)
    (data_dir / "vault" / "wg.md").write_text("# WireGuard\nPort 51820 UDP.", encoding="utf-8")
    return AuraSettings(
        aura_data_dir=data_dir,
        aura_bind_host="127.0.0.1",
        aura_allow_insecure_localhost=True,
        aura_db_key="",
        aura_dev_allow_plaintext_db=True,
        aura_device_tokens_sha256=f"win-dev:{hash_token(raw_token)}",
    )


def test_rest_auth_health_reindex_and_save_note_jail(tmp_path: Path) -> None:
    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    app = create_app(
        settings=settings,
        embedder=_FakeEmbedder(),
        ollama_client=_FakeOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/api/v1/sessions").status_code == 401
        assert client.get("/api/v1/sessions", headers=headers).status_code == 200

        reindex = client.post("/api/v1/rag/reindex", headers=headers)
        assert reindex.status_code == 200
        assert reindex.json()["updated"] == 1

        saved = client.post(
            "/api/v1/notes/save",
            headers=headers,
            json={"title": "WireGuard Checklist", "content": "Verify wg0.", "tags": ["vpn"]},
        )
        assert saved.status_code == 200
        saved_rel = saved.json()["saved_path"]
        assert saved_rel.startswith("inbox/wireguard-checklist")
        assert (settings.vault_dir / saved_rel).is_file()

        bad = client.post(
            "/api/v1/notes/save",
            headers=headers,
            json={"title": "../../etc/passwd", "content": "x", "tags": []},
        )
        assert bad.status_code == 422


def test_ws_rejects_origin_and_streams_authenticated_chat(tmp_path: Path) -> None:
    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    app = create_app(
        settings=settings,
        embedder=_FakeEmbedder(),
        ollama_client=_FakeOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        # Unauthenticated WS rejected
        with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/chat"):
            pass

        # Browser Origin header rejected (anti-CSWSH)
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(
                "/ws/chat",
                headers={**headers, "Origin": "https://evil.example"},
            ),
        ):
            pass

        # Authenticated native WS streams meta -> thinking -> content -> sentences -> done
        with client.websocket_connect("/ws/chat", headers=headers) as ws:
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": "11111111-1111-4111-8111-111111111111",
                    "session_id": "22222222-2222-4222-8222-222222222222",
                    "prompt": "Compare my WireGuard notes step by step",
                    "sentiment": "neutral",
                    "tone_enabled": True,
                    "reasoning_mode": "auto",
                    "io_mode": "text_speech",
                    "use_rag": True,
                    "use_web": True,
                }
            )
            events: list[dict] = []
            while True:
                ev = ws.receive_json()
                events.append(ev)
                if ev["type"] in ("done", "error"):
                    break

        types = [e["type"] for e in events]
        assert types[0] == "meta"
        assert "thinking_delta" in types
        assert "content_delta" in types
        sentences = [e["text"] for e in events if e["type"] == "sentence_ready"]
        assert sentences == ["First sentence.", "Second sentence!"]
        assert types[-1] == "done"
        assert events[0]["web_sources"] == ["https://example.org/doc"]

        msgs = client.get(
            "/api/v1/sessions/22222222-2222-4222-8222-222222222222/messages",
            headers=headers,
        )
        assert msgs.status_code == 200
        assert len(msgs.json()) == 2


def test_ws_enforces_max_concurrent_requests_per_connection(tmp_path: Path) -> None:
    class _SlowOllama:
        async def stream_chat(
            self,
            messages: list[dict[str, str]],
            decision: RouteDecision,
            cancel_event: asyncio.Event,
        ) -> AsyncIterator[LlmChunk]:
            await asyncio.sleep(0.25)
            yield LlmChunk(kind="content", text="Done.")

    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    app = create_app(
        settings=settings,
        embedder=_FakeEmbedder(),
        ollama_client=_SlowOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client, client.websocket_connect("/ws/chat", headers=headers) as ws:
        for idx in range(3):
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": f"11111111-1111-4111-8111-11111111110{idx}",
                    "session_id": "22222222-2222-4222-8222-222222222222",
                    "prompt": f"Prompt {idx}",
                    "sentiment": "neutral",
                    "tone_enabled": False,
                    "reasoning_mode": "fast",
                    "io_mode": "text_text",
                    "use_rag": False,
                    "use_web": False,
                }
            )

        seen_errors: list[dict] = []
        done_count = 0
        while done_count < 2 or not seen_errors:
            ev = ws.receive_json()
            if ev["type"] == "error":
                seen_errors.append(ev)
            elif ev["type"] == "done":
                done_count += 1

        assert any(e["code"] == "CONCURRENCY_LIMIT" for e in seen_errors)


def test_ws_runs_rag_and_web_concurrently_and_orders_kv_cache_messages(tmp_path: Path) -> None:
    import time

    web_started = False
    rag_saw_web_concurrent = False

    class _ConcurrentEmbedder(_FakeEmbedder):
        def embed_query(self, query: str) -> list[float]:
            nonlocal rag_saw_web_concurrent
            deadline = time.monotonic() + 0.15
            while time.monotonic() < deadline:
                if web_started:
                    rag_saw_web_concurrent = True
                    break
                time.sleep(0.005)
            return self._vec(query)

    class _ConcurrentSearx(_FakeSearx):
        async def search(
            self,
            query: str,
            max_results: int = 4,
            fetch_top_pages: int = 2,
        ) -> list[WebSearchHit]:
            nonlocal web_started
            web_started = True
            await asyncio.sleep(0.05)
            return await super().search(query, max_results=max_results, fetch_top_pages=fetch_top_pages)

    recorded_batches: list[list[dict[str, str]]] = []

    class _CapturingOllama(_FakeOllama):
        async def stream_chat(
            self,
            messages: list[dict[str, str]],
            decision: RouteDecision,
            cancel_event: asyncio.Event,
        ) -> AsyncIterator[LlmChunk]:
            if not any("Extract ONLY durable" in m["content"] for m in messages):
                recorded_batches.append([dict(m) for m in messages])
            async for chunk in super().stream_chat(messages, decision, cancel_event):
                yield chunk

    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    app = create_app(
        settings=settings,
        embedder=_ConcurrentEmbedder(),
        ollama_client=_CapturingOllama(),
        searx_client=_ConcurrentSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        assert client.post("/api/v1/rag/reindex", headers=headers).status_code == 200
        with client.websocket_connect("/ws/chat", headers=headers) as ws:
            for idx, (use_rag, use_web) in enumerate([(False, False), (True, True)]):
                ws.send_json(
                    {
                        "type": "chat_request",
                        "request_id": f"11111111-1111-4111-8111-11111111120{idx}",
                        "session_id": "22222222-2222-4222-8222-222222222223",
                        "prompt": f"Turn {idx}: WireGuard port?",
                        "sentiment": "neutral",
                        "tone_enabled": False,
                        "reasoning_mode": "fast",
                        "io_mode": "text_text",
                        "use_rag": use_rag,
                        "use_web": use_web,
                    }
                )
                while True:
                    if ws.receive_json()["type"] in ("done", "error"):
                        break

    assert rag_saw_web_concurrent is True
    assert len(recorded_batches) == 2
    turn2 = recorded_batches[1]
    assert turn2[0]["role"] == "system"
    assert not turn2[0]["content"].startswith("Retrieved External Data:")
    roles = [m["role"] for m in turn2]
    retrieved_indices = [
        i
        for i, m in enumerate(turn2)
        if m["role"] == "system" and m["content"].startswith("Retrieved External Data:")
    ]
    assert len(retrieved_indices) == 1
    retrieved_idx = retrieved_indices[0]
    first_user_hist = roles.index("user")
    first_asst_hist = roles.index("assistant")
    assert 0 < first_user_hist < first_asst_hist < retrieved_idx < len(turn2) - 1
    assert turn2[-1] == {"role": "user", "content": "Turn 1: WireGuard port?"}


def test_ws_prompt_directives_and_async_idle_session_summary(tmp_path: Path) -> None:
    import time

    calls: list[tuple[list[dict[str, str]], RouteDecision]] = []

    class _SummaryFakeOllama(_FakeOllama):
        async def stream_chat(
            self,
            messages: list[dict[str, str]],
            decision: RouteDecision,
            cancel_event: asyncio.Event,
        ) -> AsyncIterator[LlmChunk]:
            calls.append(([dict(m) for m in messages], decision))
            if any("Summarize this conversation" in m["content"] for m in messages):
                yield LlmChunk(kind="content", text="Concise rolling summary.")
                return
            yield LlmChunk(kind="content", text="Scoped answer.")

    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    settings.ollama_num_ctx = 1024
    (settings.vault_dir / "tts").mkdir(parents=True, exist_ok=True)
    (settings.vault_dir / "tts" / "piper.md").write_text("# Piper\nTTS port test.", encoding="utf-8")

    app = create_app(
        settings=settings,
        embedder=_FakeEmbedder(),
        ollama_client=_SummaryFakeOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}
    sess_id = "33333333-3333-4333-8333-333333333333"

    with TestClient(app) as client:
        assert client.post("/api/v1/rag/reindex", headers=headers).status_code == 200
        with client.websocket_connect("/ws/chat", headers=headers) as ws:
            # Pad prompt so total history > 75% of input_budget for num_ctx=1024
            long_filler = "wireguard " * 220
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": "11111111-1111-4111-8111-111111111301",
                    "session_id": sess_id,
                    "prompt": f"/fast #wg {long_filler}",
                    "sentiment": "neutral",
                    "tone_enabled": False,
                    "reasoning_mode": "deep",
                    "io_mode": "speech_text",
                    "use_rag": True,
                    "use_web": False,
                }
            )
            meta_ev: dict = {}
            while True:
                ev = ws.receive_json()
                if ev["type"] == "meta":
                    meta_ev = ev
                if ev["type"] in ("done", "error"):
                    break

            assert meta_ev["mode"] == "fast"
            assert all(src.startswith("wg") for src in meta_ev["rag_sources"])
            assert "/fast" not in calls[0][0][-1]["content"]

            # Poll briefly for async post-done idle summary task to persist
            deadline = time.monotonic() + 2.0
            summary_ok = False
            while time.monotonic() < deadline:
                sess_list = client.get("/api/v1/sessions", headers=headers).json()
                matching = [s for s in sess_list if s["id"] == sess_id]
                if matching and matching[0].get("summary") == "Concise rolling summary.":
                    summary_ok = True
                    break
                time.sleep(0.02)
            assert summary_ok is True


def test_rest_status_diagnostics_requires_auth_and_reports_state(tmp_path: Path) -> None:
    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    app = create_app(
        settings=settings,
        embedder=_FakeEmbedder(),
        ollama_client=_FakeOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        assert client.get("/api/v1/status").status_code == 401
        assert client.post("/api/v1/rag/reindex", headers=headers).status_code == 200
        resp = client.get("/api/v1/status", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["fast_model"] == settings.fast_model
        assert body["deep_model"] == settings.deep_model
        assert body["num_ctx"] == settings.ollama_num_ctx
        assert body["indexed_files"] == 1
        assert isinstance(body["ollama_reachable"], bool)
        assert isinstance(body["searxng_reachable"], bool)
        assert "device_tokens" not in str(body).lower()
        assert token not in str(body)


def test_ws_remember_nomem_cross_session_recall_and_memories_rest(tmp_path: Path) -> None:
    import json
    import time

    llm_prompts: list[list[dict[str, str]]] = []

    class _BrainOllama(_FakeOllama):
        async def stream_chat(
            self,
            messages: list[dict[str, str]],
            decision: RouteDecision,
            cancel_event: asyncio.Event,
        ) -> AsyncIterator[LlmChunk]:
            llm_prompts.append([dict(m) for m in messages])
            if any("Extract ONLY durable" in m["content"] for m in messages):
                yield LlmChunk(
                    kind="content",
                    text=json.dumps(
                        {
                            "items": [
                                {
                                    "kind": "decision",
                                    "content": "WireGuard backup MTU is 1280",
                                    "replaces_id": None,
                                }
                            ],
                            "session_gist": "Session discussed WireGuard backup MTU 1280.",
                        }
                    ),
                )
                return
            yield LlmChunk(kind="content", text="Confirmed answer.")

    token = "dev-token-123456"
    settings = _make_settings(tmp_path, token)
    settings.rag_min_score = 0.0
    app = create_app(
        settings=settings,
        embedder=_FakeEmbedder(),
        ollama_client=_BrainOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        # 1. REST POST/GET/DELETE /api/v1/memories
        assert client.get("/api/v1/memories").status_code == 401
        created = client.post(
            "/api/v1/memories",
            headers=headers,
            json={"kind": "preference", "content": "Always answer concisely with SI units."},
        )
        assert created.status_code == 200
        created_id = created.json()["id"]

        listed = client.get("/api/v1/memories", headers=headers).json()
        assert any(m["id"] == created_id for m in listed)

        # 2. Direct /remember short-circuits without calling Ollama
        with client.websocket_connect("/ws/chat", headers=headers) as ws:
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": "11111111-1111-4111-8111-111111111401",
                    "session_id": "44444444-4444-4444-8444-444444444401",
                    "prompt": "/remember WireGuard endpoint uses UDP 51820",
                    "sentiment": "neutral",
                    "tone_enabled": False,
                    "reasoning_mode": "auto",
                    "io_mode": "text_text",
                    "use_rag": True,
                    "use_web": True,
                }
            )
            rem_events: list[dict] = []
            while True:
                ev = ws.receive_json()
                rem_events.append(ev)
                if ev["type"] in ("done", "error"):
                    break
            assert len(llm_prompts) == 0  # zero Ollama invocation for /remember
            assert any("Remembered:" in e.get("text", "") for e in rem_events if e["type"] == "content_delta")

            # 3. Cross-session recall in Session B injects pinned memories + triggers idle extraction
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": "11111111-1111-4111-8111-111111111402",
                    "session_id": "44444444-4444-4444-8444-444444444402",
                    "prompt": "What WireGuard endpoint am I using?",
                    "sentiment": "neutral",
                    "tone_enabled": False,
                    "reasoning_mode": "fast",
                    "io_mode": "text_text",
                    "use_rag": False,
                    "use_web": False,
                }
            )
            meta_recall: dict = {}
            while True:
                ev = ws.receive_json()
                if ev["type"] == "meta":
                    meta_recall = ev
                if ev["type"] in ("done", "error"):
                    break
            assert meta_recall.get("memory_sources")
            assert any(
                "UDP 51820" in m["content"]
                for m in llm_prompts[0]
            )

            # Wait briefly for idle extractor to store decision + ep:session_2
            deadline = time.monotonic() + 2.0
            got_ep = False
            while time.monotonic() < deadline:
                mems = client.get("/api/v1/memories", headers=headers).json()
                if any(m["id"] == "ep:44444444-4444-4444-8444-444444444402" for m in mems):
                    got_ep = True
                    break
                time.sleep(0.02)
            assert got_ep is True

            # 4. /nomem skips BOTH recall AND extraction
            calls_before = len(llm_prompts)
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": "11111111-1111-4111-8111-111111111403",
                    "session_id": "44444444-4444-4444-8444-444444444403",
                    "prompt": "/nomem Sensitive private question",
                    "sentiment": "neutral",
                    "tone_enabled": False,
                    "reasoning_mode": "fast",
                    "io_mode": "text_text",
                    "use_rag": False,
                    "use_web": False,
                }
            )
            nomem_meta: dict = {}
            while True:
                ev = ws.receive_json()
                if ev["type"] == "meta":
                    nomem_meta = ev
                if ev["type"] in ("done", "error"):
                    break
            time.sleep(0.1)
            assert nomem_meta.get("memory_sources", []) == []
            assert len(llm_prompts) == calls_before + 1  # zero background extractor call!
            mems_after_nomem = client.get("/api/v1/memories", headers=headers).json()
            assert not any(
                m["id"] == "ep:44444444-4444-4444-8444-444444444403"
                for m in mems_after_nomem
            )

        # 5. Deleting session 2 removes ep:{sess2} while preserving extracted decision
        assert client.delete("/api/v1/sessions/44444444-4444-4444-8444-444444444402", headers=headers).status_code == 200
        mems_after_del = client.get("/api/v1/memories", headers=headers).json()
        assert not any(m["id"] == "ep:44444444-4444-4444-8444-444444444402" for m in mems_after_del)
        assert any("MTU is 1280" in m["content"] for m in mems_after_del)
        assert client.delete(f"/api/v1/memories/{created_id}", headers=headers).json()["deleted"] is True


def test_memory_topic_key_api_revocation_openapi_and_sanitized_ws_errors(tmp_path: Path) -> None:
    import os

    token_file = tmp_path / "device_tokens.txt"
    t1 = "dev-token-primary-123456"
    t2 = "dev-token-backup-654321"
    token_file.write_text(f"win:{hash_token(t1)}\nphone:{hash_token(t2)}\n", encoding="utf-8")

    data_dir = tmp_path / "aura_data"
    (data_dir / "vault").mkdir(parents=True)
    cert_file = tmp_path / "server.crt"
    key_file = tmp_path / "server.key"
    cert_file.write_text("dummy-cert", encoding="utf-8")
    key_file.write_text("dummy-key", encoding="utf-8")
    prod_settings = AuraSettings(
        aura_data_dir=data_dir,
        aura_bind_host="127.0.0.1",
        aura_allow_insecure_localhost=False,
        aura_tls_cert=cert_file,
        aura_tls_key=key_file,
        aura_db_key="strong-passphrase-for-test-only",
        aura_dev_allow_plaintext_db=False,
        aura_device_tokens_sha256=f"win:{hash_token(t1)},phone:{hash_token(t2)}",
        aura_device_tokens_file=token_file,
    )

    class _ExplodingOllama:
        async def stream_chat(
            self,
            messages: list[dict[str, str]],
            decision: RouteDecision,
            cancel_event: asyncio.Event,
        ) -> AsyncIterator[LlmChunk]:
            raise OSError(r"C:\Users\secret\internal\db.sqlite failed")
            yield  # pragma: no cover

    app = create_app(
        settings=prod_settings,
        embedder=_FakeEmbedder(),
        ollama_client=_ExplodingOllama(),
        searx_client=_FakeSearx(),
        start_watcher=False,
    )
    h1 = {"Authorization": f"Bearer {t1}"}
    with TestClient(app) as client:
        # OpenAPI docs disabled when allow_insecure_localhost=False
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404

        # createMemory with topic_key succeeds (no 422 extra="forbid")
        res = client.post(
            "/api/v1/memories",
            headers=h1,
            json={
                "kind": "fact",
                "content": "Primary WireGuard port is 51820.",
                "topic_key": "vpn/wireguard",
            },
        )
        assert res.status_code == 200
        assert res.json()["topic_key"] == "vpn/wireguard"

        # WS error message must NOT leak internal file paths
        with client.websocket_connect("/ws/chat", headers=h1) as ws:
            ws.send_json(
                {
                    "type": "chat_request",
                    "request_id": "11111111-1111-4111-8111-111111111901",
                    "session_id": "44444444-4444-4444-8444-444444444901",
                    "prompt": "Trigger error",
                    "sentiment": "neutral",
                    "tone_enabled": False,
                    "reasoning_mode": "fast",
                    "io_mode": "text_text",
                    "use_rag": False,
                    "use_web": False,
                }
            )
            err_ev = None
            while True:
                ev = ws.receive_json()
                if ev["type"] == "error":
                    err_ev = ev
                    break
                if ev["type"] == "done":
                    break
            assert err_ev is not None
            assert r"C:\Users\secret" not in err_ev["message"]

        # Token hot-reload on disk without SIGHUP revokes win token immediately
        old_stat = token_file.stat()
        token_file.write_text(f"phone:{hash_token(t2)}\n", encoding="utf-8")
        os.utime(token_file, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns + 5_000_000))
        assert client.get("/api/v1/memories", headers=h1).status_code == 401
        assert client.get("/api/v1/memories", headers={"Authorization": f"Bearer {t2}"}).status_code == 200
