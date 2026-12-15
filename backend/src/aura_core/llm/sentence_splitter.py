"""Streaming sentence-boundary splitter for low-latency client Piper TTS synthesis."""

from __future__ import annotations

_ABBREVIATIONS = (
    "e.g.",
    "i.e.",
    "dr.",
    "mr.",
    "mrs.",
    "ms.",
    "prof.",
    "vs.",
    "etc.",
    "fig.",
    "inc.",
    "ltd.",
)


class SentenceSplitter:
    """Accumulates streamed content tokens and emits complete sentences at boundaries."""

    def __init__(self) -> None:
        self._buf = ""

    def _is_false_period(self, text: str, idx: int) -> bool:
        prev_ch = text[idx - 1] if idx > 0 else ""
        next_ch = text[idx + 1] if idx + 1 < len(text) else ""
        # Decimal/version like 3.14 or v1.2
        if prev_ch.isdigit() and next_ch.isdigit():
            return True
        # Ellipsis
        if prev_ch == "." or next_ch == ".":
            return True
        # Common abbreviations (e.g., i.e., Dr.)
        prefix = text[: idx + 1].lower()
        return any(prefix.endswith(abbr) for abbr in _ABBREVIATIONS)

    def push(self, delta: str) -> list[str]:
        """Feed a streamed content delta and return any newly completed sentences."""
        if not delta:
            return []
        self._buf += delta
        emitted: list[str] = []

        i = 0
        while i < len(self._buf):
            ch = self._buf[i]
            if ch == "\n":
                sentence = self._buf[:i].strip()
                self._buf = self._buf[i + 1 :]
                if sentence:
                    emitted.append(sentence)
                i = 0
                continue

            if ch in (".", "!", "?"):
                has_following_space = i + 1 < len(self._buf) and self._buf[i + 1].isspace()
                if has_following_space and not (ch == "." and self._is_false_period(self._buf, i)):
                    sentence = self._buf[: i + 1].strip()
                    self._buf = self._buf[i + 1 :].lstrip()
                    if sentence:
                        emitted.append(sentence)
                    i = 0
                    continue
            i += 1

        return emitted

    def flush(self) -> list[str]:
        """Flush any trailing buffered fragment at stream completion."""
        tail = self._buf.strip()
        self._buf = ""
        return [tail] if tail else []
