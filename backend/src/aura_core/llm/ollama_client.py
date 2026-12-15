"""Async streaming Ollama adapter with split thinking/content parsing and cancellation."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal

import httpx

from aura_core.llm.router import RouteDecision

_OPEN_TAG = "<think>"
_CLOSE_TAG = "</think>"


@dataclass(slots=True)
class LlmChunk:
    """Single streamed token chunk classified as internal thinking or visible content."""

    kind: Literal["thinking", "content"]
    text: str


class _ThinkTagParser:
    """Incremental state machine separating `<think>...</think>` across chunk boundaries."""

    def __init__(self) -> None:
        self._in_think = False
        self._buf = ""

    @staticmethod
    def _trailing_tag_prefix_len(text: str, tag: str) -> int:
        max_len = min(len(text), len(tag) - 1)
        for length in range(max_len, 0, -1):
            if text.endswith(tag[:length]):
                return length
        return 0

    def feed(self, delta: str) -> list[LlmChunk]:
        if not delta:
            return []
        self._buf += delta
        out: list[LlmChunk] = []

        while self._buf:
            tag = _CLOSE_TAG if self._in_think else _OPEN_TAG
            kind: Literal["thinking", "content"] = "thinking" if self._in_think else "content"
            idx = self._buf.find(tag)
            if idx != -1:
                prefix = self._buf[:idx]
                if prefix:
                    out.append(LlmChunk(kind=kind, text=prefix))
                self._buf = self._buf[idx + len(tag) :]
                self._in_think = not self._in_think
                continue

            hold = self._trailing_tag_prefix_len(self._buf, tag)
            safe_len = len(self._buf) - hold
            if safe_len > 0:
                out.append(LlmChunk(kind=kind, text=self._buf[:safe_len]))
                self._buf = self._buf[safe_len:]
            break
        return out

    def flush(self) -> list[LlmChunk]:
        if not self._buf:
            return []
        kind: Literal["thinking", "content"] = "thinking" if self._in_think else "content"
        chunk = LlmChunk(kind=kind, text=self._buf)
        self._buf = ""
        return [chunk]


class OllamaClient:
    """Streams chat completions from local Ollama (`127.0.0.1:11434`) over a pooled client."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 120.0,
        fast_keep_alive: int | str = -1,
        deep_keep_alive: int | str = "30m",
        num_ctx: int = 4096,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._timeout = httpx.Timeout(connect=5.0, read=timeout, write=10.0, pool=5.0)
        self._fast_keep_alive = fast_keep_alive
        self._deep_keep_alive = deep_keep_alive
        self._num_ctx = num_ctx
        self._client: httpx.AsyncClient | None = None

    @staticmethod
    def parse_keep_alive(raw: str) -> int | str:
        text = raw.strip()
        if text == "-1" or text.isdigit():
            return int(text)
        return text or "30m"

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                transport=self._transport,
                timeout=self._timeout,
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        decision: RouteDecision,
        cancel_event: asyncio.Event,
    ) -> AsyncIterator[LlmChunk]:
        """Stream `thinking` and `content` chunks honoring token caps and `cancel_event`."""
        keep_alive = (
            self._deep_keep_alive if decision.mode == "deep" else self._fast_keep_alive
        )
        payload = {
            "model": decision.model,
            "messages": messages,
            "stream": True,
            "think": decision.think,
            "keep_alive": keep_alive,
            "options": {
                "num_ctx": self._num_ctx,
                "num_predict": decision.ollama_num_predict,
            },
        }

        parser = _ThinkTagParser()
        thinking_chunks = 0
        visible_chunks = 0
        client = self._get_client()

        async with client.stream("POST", f"{self._base_url}/api/chat", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if cancel_event.is_set():
                    return
                if not line.strip():
                    continue
                data = json.loads(line)
                msg = data.get("message") or {}

                structured_think = msg.get("thinking") or ""
                if structured_think and (
                    decision.max_thinking_tokens <= 0
                    or thinking_chunks < decision.max_thinking_tokens
                ):
                    thinking_chunks += 1
                    yield LlmChunk(kind="thinking", text=structured_think)

                content_delta = msg.get("content") or ""
                if content_delta:
                    for parsed in parser.feed(content_delta):
                        if parsed.kind == "thinking":
                            if (
                                decision.max_thinking_tokens <= 0
                                or thinking_chunks < decision.max_thinking_tokens
                            ):
                                thinking_chunks += 1
                                yield parsed
                        else:
                            if visible_chunks >= decision.max_visible_tokens:
                                return
                            visible_chunks += 1
                            yield parsed

                if data.get("done"):
                    break

        if not cancel_event.is_set():
            for tail in parser.flush():
                if tail.kind == "thinking":
                    if (
                        decision.max_thinking_tokens <= 0
                        or thinking_chunks < decision.max_thinking_tokens
                    ):
                        yield tail
                elif visible_chunks < decision.max_visible_tokens:
                    yield tail
