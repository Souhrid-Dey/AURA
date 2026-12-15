import asyncio
import json

import httpx

from aura_core.llm.ollama_client import OllamaClient
from aura_core.llm.router import RouteDecision


def _ndjson_stream(lines: list[dict]) -> bytes:
    return "".join(json.dumps(item) + "\n" for item in lines).encode("utf-8")


async def test_ollama_separates_inline_think_tags_across_chunk_boundaries() -> None:
    payload = _ndjson_stream(
        [
            {"message": {"content": "<thi"}, "done": False},
            {"message": {"content": "nk>reasoning step</thi"}, "done": False},
            {"message": {"content": "nk>\nFinal answer."}, "done": True},
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["think"] is True
        assert body["options"]["num_ctx"] == 4096
        assert body["options"]["num_predict"] == 2048
        return httpx.Response(200, content=payload)

    client = OllamaClient("http://127.0.0.1:11434", transport=httpx.MockTransport(handler))
    decision = RouteDecision("deepseek-r1:14b", True, "deep", 1200, 450, 2048)
    chunks = [
        c async for c in client.stream_chat([{"role": "user", "content": "hi"}], decision, asyncio.Event())
    ]

    thinking = "".join(c.text for c in chunks if c.kind == "thinking")
    content = "".join(c.text for c in chunks if c.kind == "content").strip()
    assert thinking == "reasoning step"
    assert content == "Final answer."


async def test_ollama_handles_structured_thinking_and_enforces_visible_cap() -> None:
    lines = [{"message": {"thinking": "chain", "content": ""}, "done": False}]
    lines.extend({"message": {"content": f"t{i} "}, "done": False} for i in range(10))
    lines.append({"message": {"content": ""}, "done": True})

    client = OllamaClient(
        "http://127.0.0.1:11434",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=_ndjson_stream(lines))),
    )
    decision = RouteDecision("deepseek-r1:14b", True, "deep", 1200, 3, 2048)
    chunks = [
        c async for c in client.stream_chat([{"role": "user", "content": "hi"}], decision, asyncio.Event())
    ]
    assert [c.text for c in chunks if c.kind == "thinking"] == ["chain"]
    content_chunks = [c.text for c in chunks if c.kind == "content"]
    assert len(content_chunks) <= 3


async def test_ollama_stops_immediately_on_cancel() -> None:
    lines = [{"message": {"content": f"word{i} "}, "done": False} for i in range(10)]
    client = OllamaClient(
        "http://127.0.0.1:11434",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=_ndjson_stream(lines))),
    )
    decision = RouteDecision("qwen3:4b", False, "fast", 0, 450, 450)
    cancel = asyncio.Event()
    collected: list[str] = []
    async for chunk in client.stream_chat([{"role": "user", "content": "hi"}], decision, cancel):
        collected.append(chunk.text)
        cancel.set()
    assert len(collected) == 1


async def test_ollama_reuses_http_pool_and_splits_keep_alive() -> None:
    seen_keep_alive: list[object] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_keep_alive.append(body["keep_alive"])
        return httpx.Response(200, content=_ndjson_stream([{"message": {"content": "ok"}, "done": True}]))

    client = OllamaClient(
        "http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
        fast_keep_alive=-1,
        deep_keep_alive="30m",
    )
    fast_dec = RouteDecision("qwen3:4b", False, "fast", 0, 450, 450)
    deep_dec = RouteDecision("deepseek-r1:14b", True, "deep", 1200, 1200, 2048)

    _ = [c async for c in client.stream_chat([{"role": "user", "content": "hi"}], fast_dec, asyncio.Event())]
    first_pool = client._client
    assert first_pool is not None

    _ = [c async for c in client.stream_chat([{"role": "user", "content": "why"}], deep_dec, asyncio.Event())]
    assert client._client is first_pool
    assert seen_keep_alive == [-1, "30m"]

    await client.aclose()
    assert client._client is None
