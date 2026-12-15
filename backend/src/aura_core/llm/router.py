"""Deterministic sub-millisecond router between Fast (qwen3:4b) and Deep (deepseek-r1:14b)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from aura_core.config.settings import AuraSettings
from aura_core.storage.budget import (
    DEEP_MAX_THINKING_TOKENS,
    DEEP_NUM_PREDICT,
    TEXT_VISIBLE_TOKENS,
    VOICE_VISIBLE_TOKENS,
    IoMode,
    ReasoningTarget,
)

ReasoningMode = Literal["auto", "fast", "deep"]

_DEEP_CUE_RE = re.compile(
    r"\b(analyze|analyse|compare|debug|architecture|explain why|step by step|prove|math|refactor)\b|```",
    re.IGNORECASE,
)


@dataclass(slots=True)
class RouteDecision:
    """Selected Ollama model, thinking switch, and token caps for a request."""

    model: str
    think: bool
    mode: ReasoningTarget
    max_thinking_tokens: int
    max_visible_tokens: int
    ollama_num_predict: int


def route_query(
    prompt: str,
    reasoning_mode: ReasoningMode,
    io_mode: IoMode,
    use_web: bool,
    rag_chunk_count: int,
    settings: AuraSettings,
) -> RouteDecision:
    """Select Fast vs Deep model and token limits without an extra LLM roundtrip."""
    is_voice = io_mode in ("text_speech", "speech_speech")
    max_visible = VOICE_VISIBLE_TOKENS if is_voice else TEXT_VISIBLE_TOKENS

    target: ReasoningTarget
    if reasoning_mode == "fast":
        target = "fast"
    elif reasoning_mode == "deep":
        target = "deep"
    else:
        has_deep_cue = bool(_DEEP_CUE_RE.search(prompt))
        word_count = len(prompt.split())
        if io_mode == "speech_speech" and not has_deep_cue:
            target = "fast"
        elif (
            has_deep_cue
            or word_count > settings.auto_deep_word_threshold
            or (use_web and word_count > 12)
            or (rag_chunk_count >= 3 and word_count > 18)
        ):
            target = "deep"
        else:
            target = "fast"

    if target == "deep":
        return RouteDecision(
            model=settings.deep_model,
            think=True,
            mode="deep",
            max_thinking_tokens=DEEP_MAX_THINKING_TOKENS,
            max_visible_tokens=max_visible,
            ollama_num_predict=DEEP_NUM_PREDICT,
        )

    return RouteDecision(
        model=settings.fast_model,
        think=False,
        mode="fast",
        max_thinking_tokens=0,
        max_visible_tokens=max_visible,
        ollama_num_predict=max_visible,
    )
