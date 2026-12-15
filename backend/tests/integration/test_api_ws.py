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
