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
_MODE_DIRECTIVE_RE = re.compile(r"(?:^|\s)/(fast|deep|think)(?=\s|$)", re.IGNORECASE)
_FOLDER_DIRECTIVE_RE = re.compile(r"(?:^|\s)#([a-zA-Z0-9][a-zA-Z0-9_/-]*)(?=\s|$)")
_NOMEM_DIRECTIVE_RE = re.compile(r"(?:^|\s)/nomem(?=\s|$)", re.IGNORECASE)
_REMEMBER_PREFIX_RE = re.compile(r"^\s*/remember(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)


@dataclass(slots=True)
class PromptDirectives:
    """Parsed inline directives extracted from a user prompt."""

    mode_override: ReasoningTarget | None
    rag_folder: str | None
    clean_prompt: str
    remember_text: str | None = None
    no_memory: bool = False


@dataclass(slots=True)
class RouteDecision:
    """Selected Ollama model, thinking switch, and token caps for a request."""

    model: str
    think: bool
    mode: ReasoningTarget
    max_thinking_tokens: int
    max_visible_tokens: int
    ollama_num_predict: int
    clean_prompt: str = ""
    rag_folder: str | None = None
    remember_text: str | None = None
    no_memory: bool = False


def extract_prompt_directives(prompt: str) -> PromptDirectives:
    """Extract `/remember`, `/nomem`, `/fast`, `/deep`, `/think`, and `#folder` directives."""
    rem_match = _REMEMBER_PREFIX_RE.match(prompt)
    if rem_match:
        remember_body = " ".join((rem_match.group(1) or "").split()).strip()
        return PromptDirectives(
            mode_override=None,
            rag_folder=None,
            clean_prompt=remember_body,
            remember_text=remember_body,
            no_memory=False,
        )

    no_memory = bool(_NOMEM_DIRECTIVE_RE.search(prompt))
    mode_override: ReasoningTarget | None = None
    for match in _MODE_DIRECTIVE_RE.finditer(prompt):
        directive = match.group(1).lower()
        mode_override = "fast" if directive == "fast" else "deep"

    rag_folder: str | None = None
    folder_match = _FOLDER_DIRECTIVE_RE.search(prompt)
    if folder_match:
        rag_folder = folder_match.group(1).strip("/") or None

    stripped = _NOMEM_DIRECTIVE_RE.sub(" ", prompt)
    stripped = _MODE_DIRECTIVE_RE.sub(" ", stripped)
    stripped = _FOLDER_DIRECTIVE_RE.sub(" ", stripped)
    clean_prompt = " ".join(stripped.split()) or prompt.strip()
    return PromptDirectives(
        mode_override=mode_override,
        rag_folder=rag_folder,
        clean_prompt=clean_prompt,
        remember_text=None,
        no_memory=no_memory,
    )


def parse_prompt_directives(prompt: str) -> tuple[ReasoningTarget | None, str | None, str]:
    """Backwards-compatible tuple wrapper returning `(mode_override, rag_folder, clean_prompt)`."""
    d = extract_prompt_directives(prompt)
    return d.mode_override, d.rag_folder, d.clean_prompt


def route_query(
    prompt: str,
    reasoning_mode: ReasoningMode,
    io_mode: IoMode,
    use_web: bool,
    rag_chunk_count: int,
    settings: AuraSettings,
) -> RouteDecision:
    """Select Fast vs Deep model and token limits without an extra LLM roundtrip."""
    directives = extract_prompt_directives(prompt)
    clean_prompt = directives.clean_prompt
    is_voice = io_mode in ("text_speech", "speech_speech")
    max_visible = VOICE_VISIBLE_TOKENS if is_voice else TEXT_VISIBLE_TOKENS

    target: ReasoningTarget
    if directives.mode_override is not None:
        target = directives.mode_override
    elif reasoning_mode == "fast":
        target = "fast"
    elif reasoning_mode == "deep":
        target = "deep"
    else:
        has_deep_cue = bool(_DEEP_CUE_RE.search(clean_prompt))
        word_count = len(clean_prompt.split())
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
            clean_prompt=clean_prompt,
            rag_folder=directives.rag_folder,
            remember_text=directives.remember_text,
            no_memory=directives.no_memory,
        )

    return RouteDecision(
        model=settings.fast_model,
        think=False,
        mode="fast",
        max_thinking_tokens=0,
        max_visible_tokens=max_visible,
        ollama_num_predict=max_visible,
        clean_prompt=clean_prompt,
        rag_folder=directives.rag_folder,
        remember_text=directives.remember_text,
        no_memory=directives.no_memory,
    )
