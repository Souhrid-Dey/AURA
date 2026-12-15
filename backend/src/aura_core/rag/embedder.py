"""Embedding adapters for local CPU vector generation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastembed import TextEmbedding


class EmbedderProtocol(ABC):
    """Abstract interface for text-to-vector embedders."""

    dimension: int

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of passage texts."""

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """Embed a single search query."""


class FastEmbedAdapter(EmbedderProtocol):
    """Local INT8 ONNX embedder backed by FastEmbed (BAAI/bge-small-en-v1.5)."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        cache_dir: Path | None = None,
        dimension: int = 384,
    ) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
        self.dimension = dimension
        self._model: TextEmbedding | None = None

    def _get_model(self) -> TextEmbedding:
        if self._model is None:
            from fastembed import TextEmbedding

            kwargs: dict[str, str] = {"model_name": self._model_name}
            if self._cache_dir is not None:
                self._cache_dir.mkdir(parents=True, exist_ok=True)
                kwargs["cache_dir"] = str(self._cache_dir)
            self._model = TextEmbedding(**kwargs)
        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._get_model()
        return [vec.tolist() for vec in model.embed(texts)]

    def embed_query(self, query: str) -> list[float]:
        model = self._get_model()
        vecs = list(model.query_embed(query))
        return vecs[0].tolist()
