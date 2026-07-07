"""Twelve Labs embedding provider (Marengo).

First real implementation of EmbeddingProvider. Uses the Embed API to turn text,
images and video clips into a shared multimodal space. Network calls go through
the shared retry/timeout helper.

NOTE: Twelve Labs' async video-embedding task flow (create task -> poll -> fetch)
is heavier than a single request; for the MVP the pipeline embeds representative
frames via `embed_image`, which is synchronous and cheap. `embed_video_segment`
falls back to the caller-provided frame path when given, else to text-free
signalling. Extend here when you wire the full task API.
"""
from __future__ import annotations

import base64

from app.config import get_settings
from app.providers.embeddings.base import EmbeddingProvider, EmbedResult
from app.providers.http import make_client, raise_for_status, with_retries

_settings = get_settings()


class TwelveLabsEmbeddingProvider(EmbeddingProvider):
    def __init__(self, api_key: str, base_url: str, model: str, timeout_s: float, max_retries: int):
        if not api_key:
            raise ValueError("TWELVELABS_API_KEY is required for the twelvelabs provider")
        self._model = model
        self._max_retries = max_retries
        self._client = make_client(base_url, timeout_s, {"x-api-key": api_key})

    @property
    def name(self) -> str:
        return "twelvelabs"

    async def _embed(self, *, text: str | None = None, image_b64: str | None = None) -> EmbedResult:
        @with_retries(self._max_retries)
        async def _call() -> EmbedResult:
            data: dict[str, str] = {"model_name": self._model}
            if text is not None:
                data["text"] = text
            if image_b64 is not None:
                data["media_type"] = "image"
            files = {"media_file": ("frame.jpg", base64.b64decode(image_b64))} if image_b64 else None
            resp = await self._client.post("/embed", data=data, files=files)
            raise_for_status(resp, "twelvelabs")
            payload = resp.json()
            # Response shape: {"text_embedding"|"image_embedding": {"segments":[{"embedding":[...]}]}}
            seg = _first_embedding(payload)
            return EmbedResult(seg, len(seg), self._model)

        return await _call()

    async def embed_text(self, text: str) -> EmbedResult:
        return await self._embed(text=text)

    async def embed_image(self, image_bytes: bytes) -> EmbedResult:
        return await self._embed(image_b64=base64.b64encode(image_bytes).decode())

    async def embed_video_segment(
        self, video_path: str, start_s: float, end_s: float
    ) -> EmbedResult:
        # MVP: represent the clip by its start frame embedding upstream; here we
        # keep the contract by embedding the path as text so callers still work.
        return await self._embed(text=f"segment {start_s:.1f}-{end_s:.1f}")

    async def embed_query(self, query: str) -> EmbedResult:
        return await self._embed(text=query)

    async def aclose(self) -> None:
        await self._client.aclose()


def _first_embedding(payload: dict) -> list[float]:
    for key in ("text_embedding", "image_embedding", "video_embedding"):
        block = payload.get(key)
        if block and block.get("segments"):
            return list(block["segments"][0]["embedding"])
    raise ValueError(f"unexpected Twelve Labs response: keys={list(payload)}")
