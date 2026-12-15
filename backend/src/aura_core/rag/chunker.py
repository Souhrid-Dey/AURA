"""Heading-aware Markdown chunker for AURA's RAG pipeline."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
_INLINE_TAGS_RE = re.compile(r"^tags\s*:\s*\[([^\]]*)\]", re.IGNORECASE | re.MULTILINE)
_YAML_TAG_BLOCK_RE = re.compile(r"^tags\s*:\s*\r?\n((?:\s*-\s*.+\r?\n?)+)", re.IGNORECASE | re.MULTILINE)


@dataclass(slots=True)
class MarkdownChunk:
    """Single embedded text chunk derived from a vault Markdown note."""

    chunk_id: str
    source_path: str
    heading: str
    text: str
    file_sha256: str
    mtime: float


def _extract_frontmatter_tags(content: str) -> tuple[list[str], str]:
    match = _FRONTMATTER_RE.match(content)
    if not match:
        return [], content
    fm = match.group(1)
    body = content[match.end() :]
    tags: list[str] = []

    inline = _INLINE_TAGS_RE.search(fm)
    if inline:
        tags.extend(
            t.strip().strip("'\"") for t in inline.group(1).split(",") if t.strip().strip("'\"")
        )
    else:
        block = _YAML_TAG_BLOCK_RE.search(fm)
        if block:
            for line in block.group(1).splitlines():
                cleaned = line.strip().lstrip("-").strip().strip("'\"")
                if cleaned:
                    tags.append(cleaned)

    return tags, body


def _split_sections(content: str) -> list[tuple[str, str, str]]:
    sections: list[tuple[str, str, str]] = []
    heading_stack: list[tuple[int, str]] = []
    current_lines: list[str] = []

    def _current_meta() -> tuple[str, str]:
        if not heading_stack:
            return "", ""
        return heading_stack[-1][1], " > ".join(h for _, h in heading_stack)

    for line in content.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            body = "\n".join(current_lines).strip()
            if body:
                leaf, breadcrumb = _current_meta()
                sections.append((leaf, breadcrumb, body))
            level = len(match.group(1))
            title = match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            current_lines = []
        else:
            current_lines.append(line)

    tail = "\n".join(current_lines).strip()
    if tail:
        leaf, breadcrumb = _current_meta()
        sections.append((leaf, breadcrumb, tail))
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
    """Split Markdown into breadcrumb/tag-attributed chunks bounded by `max_chars`."""
    if not content or not content.strip():
        return []
    if max_chars <= 0:
        raise ValueError("max_chars must be positive.")

    tags, body_content = _extract_frontmatter_tags(content)
    tag_suffix = f" | Tags: {', '.join(tags)}" if tags else ""

    chunks: list[MarkdownChunk] = []
    idx = 0
    for heading, breadcrumb, body in _split_sections(body_content):
        section_suffix = f" | Section: {breadcrumb}" if breadcrumb else ""
        header = f"[Source: {source_path}{section_suffix}{tag_suffix}]\n"
        if len(header) > max_chars // 2:
            header = f"[Source: {source_path}]\n"
        if len(header) >= max_chars:
            header = ""
        inner_max = max(1, max_chars - len(header))
        inner_overlap = min(overlap_chars, inner_max // 2)
        for piece in _window_text(body, max_chars=inner_max, overlap_chars=inner_overlap):
            digest = hashlib.sha256(
                f"{source_path}:{idx}:{file_sha256}".encode()
            ).hexdigest()[:24]
            chunks.append(
                MarkdownChunk(
                    chunk_id=digest,
                    source_path=source_path,
                    heading=heading,
                    text=f"{header}{piece}",
                    file_sha256=file_sha256,
                    mtime=mtime,
                )
            )
            idx += 1
    return chunks
