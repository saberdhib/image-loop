"""Container holding the concrete provider instances for the app lifetime."""
from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.embeddings.factory import build_embedding_provider
from app.providers.storage.base import StorageProvider
from app.providers.storage.factory import build_storage_provider
from app.providers.transcription.base import Transcriber
from app.providers.transcription.factory import build_transcriber


@dataclass
class Providers:
    embeddings: EmbeddingProvider
    storage: StorageProvider
    transcriber: Transcriber

    @classmethod
    def from_settings(cls, settings: Settings) -> "Providers":
        return cls(
            embeddings=build_embedding_provider(settings),
            storage=build_storage_provider(settings),
            transcriber=build_transcriber(settings),
        )

    async def aclose(self) -> None:
        await self.embeddings.aclose()
        await self.transcriber.aclose()
