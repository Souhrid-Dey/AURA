"""Heading-aware Markdown chunker for AURA's RAG pipeline."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


@dataclass(slots=True)
class MarkdownChunk:
    """Single embedded text chunk derived from a vault Markdown note."""

    chunk_id: str
    source_path: str
    heading: str
    text: str
    file_sha256: str
    mtime: float


def _split_sections(content: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_heading = ""
    current_lines: list[str] = []

    for line in content.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            body = "\n".join(current_lines).strip()
            if body:
                sections.append((current_heading, body))
            current_heading = match.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)

    tail = "\n".join(current_lines).strip()
    if tail:
        sections.append((current_heading, tail))
    return sections


def _window_text(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    step = max(1, max_chars - min(overlap_chars, max_chars // 2))
    slices: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            boundary = text.rfind(" ", start + step // 2, end)
            if boundary > start:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            slices.append(piece)
        if end >= len(text):
            break
        start = max(start + 1, end - overlap_chars)
    return slices


def chunk_markdown(
    source_path: str,
    content: str,
    file_sha256: str,
    mtime: float,
    max_chars: int = 1400,
    overlap_chars: int = 200,
) -> list[MarkdownChunk]:
    """Split Markdown content into heading-attributed chunks bounded by `max_chars`."""
    if not content or not content.strip():
        return []
    if max_chars <= 0:
        raise ValueError("max_chars must be positive.")

    chunks: list[MarkdownChunk] = []
    idx = 0
    for heading, body in _split_sections(content):
        for piece in _window_text(body, max_chars=max_chars, overlap_chars=overlap_chars):
            digest = hashlib.sha256(
                f"{source_path}:{idx}:{file_sha256}".encode()
            ).hexdigest()[:24]
            chunks.append(
                MarkdownChunk(
                    chunk_id=digest,
                    source_path=source_path,
                    heading=heading,
                    text=piece,
                    file_sha256=file_sha256,
                    mtime=mtime,
                )
            )
            idx += 1
    return chunks
