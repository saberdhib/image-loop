"""Select the EmbeddingProvider implementation from settings."""
from __future__ import annotations

from app.config import Settings
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.embeddings.fake import FakeEmbeddingProvider
from app.providers.embeddings.twelvelabs import TwelveLabsEmbeddingProvider


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    provider = settings.embedding_provider.lower()
    if provider == "fake":
        return FakeEmbeddingProvider(settings.embed_dim_visual, settings.embed_dim_text)
    if provider == "twelvelabs":
        return TwelveLabsEmbeddingProvider(
            api_key=settings.twelvelabs_api_key,
            base_url=settings.twelvelabs_base_url,
            model=settings.twelvelabs_model,
            timeout_s=settings.http_timeout_s,
            max_retries=settings.http_max_retries,
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider!r}")
