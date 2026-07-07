"""Deterministic, dependency-free embedding provider.

Lets the whole pipeline + search run end-to-end with zero API keys. Vectors are
seeded from a hash of the input, so the same input always yields the same vector
(idempotent) and identical query/segment text collide in vector space — enough to
smoke-test ranking. It is NOT semantically meaningful; use a real provider for
quality results.
"""
from __future__ import annotations

import hashlib

import numpy as np

from app.providers.embeddings.base import EmbeddingProvider, EmbedResult

MODEL = "fake-hash-v1"


def _seeded_vector(payload: bytes, dim: int) -> list[float]:
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    vec = rng.standard_normal(dim)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.astype(float).tolist()


class FakeEmbeddingProvider(EmbeddingProvider):
    def __init__(self, dim_visual: int, dim_text: int) -> None:
        self._dim_visual = dim_visual
        self._dim_text = dim_text

    @property
    def name(self) -> str:
        return "fake"

    async def embed_text(self, text: str) -> EmbedResult:
        return EmbedResult(_seeded_vector(text.encode(), self._dim_text), self._dim_text, MODEL)

    async def embed_image(self, image_bytes: bytes) -> EmbedResult:
        return EmbedResult(_seeded_vector(image_bytes, self._dim_visual), self._dim_visual, MODEL)

    async def embed_video_segment(
        self, video_path: str, start_s: float, end_s: float
    ) -> EmbedResult:
        payload = f"{video_path}:{start_s:.3f}:{end_s:.3f}".encode()
        return EmbedResult(_seeded_vector(payload, self._dim_visual), self._dim_visual, MODEL)

    async def embed_query(self, query: str) -> EmbedResult:
        # query lives in the visual space (text->visual retrieval)
        return EmbedResult(
            _seeded_vector(query.encode(), self._dim_visual), self._dim_visual, MODEL
        )
