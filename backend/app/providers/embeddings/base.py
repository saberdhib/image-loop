"""EmbeddingProvider abstraction.

A provider maps media (text / image / video segment) into vector space(s) so we
can do similarity search. Swapping providers (Twelve Labs -> Gemini -> OSS) must
never require touching the rest of the app: only implement this interface and
register it in `factory.py`.

Design note: `embed_query` returns an embedding in the *visual* space (text->
visual retrieval), while `embed_text` returns an embedding in the *text* space
(used both to index transcript segments and to query them). Multimodal providers
may back both spaces with a single shared model.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

Vector = list[float]


@dataclass(frozen=True)
class EmbedResult:
    embedding: Vector
    dim: int
    model: str


class EmbeddingProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Stable identifier stored alongside each embedding (e.g. 'twelvelabs')."""

    @abstractmethod
    async def embed_text(self, text: str) -> EmbedResult:
        """Embed a transcript segment into the text space."""

    @abstractmethod
    async def embed_image(self, image_bytes: bytes) -> EmbedResult:
        """Embed a single frame into the visual space."""

    @abstractmethod
    async def embed_video_segment(
        self, video_path: str, start_s: float, end_s: float
    ) -> EmbedResult:
        """Embed a video interval into the visual space.

        Providers with native clip embedding (Twelve Labs) use it directly;
        others may fall back to embedding a representative frame.
        """

    @abstractmethod
    async def embed_query(self, query: str) -> EmbedResult:
        """Embed a natural-language query into the visual space (text->visual)."""

    async def aclose(self) -> None:  # pragma: no cover - optional cleanup hook
        """Release resources (HTTP clients, etc.). Override if needed."""
        return None
