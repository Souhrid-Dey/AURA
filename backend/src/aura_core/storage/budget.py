"""4,096-token sliding-window context budgeter for Fast and Deep inference modes."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from aura_core.storage.db import MessageRecord

IoMode = Literal["text_text", "text_speech", "speech_text", "speech_speech"]
ReasoningTarget = Literal["fast", "deep"]

TOTAL_NUM_CTX = 4096
DEEP_NUM_PREDICT = 2048
DEEP_MAX_THINKING_TOKENS = 1200
VOICE_VISIBLE_TOKENS = 450
TEXT_VISIBLE_TOKENS = 1200


@dataclass(slots=True)
class BudgetAllocation:
    """Allocated prompt components and generation caps within num_ctx=4096."""

    system_prompt: str
    context_blocks: list[str]
    history_messages: list[dict[str, str]]
    user_prompt: str
    num_ctx: int
    ollama_num_predict: int
    max_thinking_tokens: int
    max_visible_tokens: int


def estimate_tokens(text: str) -> int:
    """Conservatively estimate LLM token count without external tokenizer calls."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 3.5)) + 4


def allocate_context_budget(
    system_prompt: str,
    context_blocks: list[str],
    history: list[MessageRecord],
    user_prompt: str,
    mode: ReasoningTarget,
    io_mode: IoMode,
    num_ctx: int = TOTAL_NUM_CTX,
    session_summary: str | None = None,
) -> BudgetAllocation:
    """Allocate system, optional summary, RAG/web context, and recent history inside `num_ctx`."""
    is_voice_output = io_mode in ("text_speech", "speech_speech")
    max_visible = VOICE_VISIBLE_TOKENS if is_voice_output else TEXT_VISIBLE_TOKENS

    if mode == "deep":
        ollama_num_predict = DEEP_NUM_PREDICT
        max_thinking = DEEP_MAX_THINKING_TOKENS
    else:
        ollama_num_predict = max_visible
        max_thinking = 0

    effective_system = (
        f"{system_prompt}\n\nConversation Summary:\n{session_summary.strip()}"
        if session_summary and session_summary.strip()
        else system_prompt
    )
    input_budget = max(0, num_ctx - ollama_num_predict)
    remaining = max(0, input_budget - estimate_tokens(effective_system) - estimate_tokens(user_prompt))

    kept_context: list[str] = []
    for block in context_blocks:
        cost = estimate_tokens(block)
        if cost <= remaining:
            kept_context.append(block)
            remaining -= cost

    kept_history_reversed: list[dict[str, str]] = []
    for msg in reversed(history):
        cost = estimate_tokens(msg.content)
        if cost <= remaining:
            kept_history_reversed.append({"role": msg.role, "content": msg.content})
            remaining -= cost

    kept_history = list(reversed(kept_history_reversed))

    return BudgetAllocation(
        system_prompt=effective_system,
        context_blocks=kept_context,
        history_messages=kept_history,
        user_prompt=user_prompt,
        num_ctx=num_ctx,
        ollama_num_predict=ollama_num_predict,
        max_thinking_tokens=max_thinking,
        max_visible_tokens=max_visible,
    )
