"""Pydantic v2 wire schemas matching `contracts/` JSON Schemas."""

from __future__ import annotations

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from aura_core.llm.router import ReasoningMode
from aura_core.security.prompt_guard import SentimentLiteral
from aura_core.storage.budget import IoMode

_SAFE_TITLE_RE = re.compile(r"^[^./\\\x00][^/\\\x00]*$")


class ChatRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["chat_request"]
    request_id: UUID
    session_id: UUID
    prompt: str = Field(min_length=1, max_length=8000)
    sentiment: SentimentLiteral
    tone_enabled: bool
    reasoning_mode: ReasoningMode
    io_mode: IoMode
    use_rag: bool
    use_web: bool


class CancelRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["cancel"]
    request_id: UUID


class SaveNoteRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=50000)
    tags: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("title")
    @classmethod
    def _validate_title(cls, value: str) -> str:
        if ".." in value or not _SAFE_TITLE_RE.match(value):
            raise ValueError("Title contains forbidden path characters.")
        return value

    @field_validator("tags")
    @classmethod
    def _validate_tags(cls, tags: list[str]) -> list[str]:
        for tag in tags:
            if not (1 <= len(tag) <= 32):
                raise ValueError("Each tag must be between 1 and 32 characters.")
        return tags


class SaveNoteResponseSchema(BaseModel):
    saved_path: str


class ReindexResponseSchema(BaseModel):
    scanned: int
    updated: int
    unchanged: int
    deleted: int
    skipped_unsafe: int


class SessionSummarySchema(BaseModel):
    id: str
    title: str | None
    created_at: str
    summary: str | None = None


class SystemStatusSchema(BaseModel):
    status: str
    fast_model: str
    deep_model: str
    num_ctx: int
    ollama_reachable: bool
    searxng_reachable: bool
    indexed_files: int


class CreateMemoryRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["fact", "preference", "decision", "project", "person"] = "fact"
    content: str = Field(min_length=1, max_length=2000)
    topic_key: str | None = Field(default=None, min_length=1, max_length=120)


class MemoryItemSchema(BaseModel):
    id: str
    kind: str
    content: str
    topic_key: str | None = None
    source_session_id: str | None = None
    confidence: float
    created_at: str
    updated_at: str
    supersedes_id: str | None = None


class MessageRecordSchema(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    thinking: str | None = None
    sentiment: str | None = None
    model_used: str | None = None
    token_count: int = 0
    created_at: str = ""
