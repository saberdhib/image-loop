"""Select the Transcriber implementation from settings."""
from __future__ import annotations

from app.config import Settings
from app.providers.transcription.base import Transcriber
from app.providers.transcription.fake import FakeTranscriber
from app.providers.transcription.whisper import WhisperTranscriber


def build_transcriber(settings: Settings) -> Transcriber:
    provider = settings.transcriber.lower()
    if provider == "fake":
        return FakeTranscriber()
    if provider == "openai":
        return WhisperTranscriber(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=settings.openai_whisper_model,
            timeout_s=settings.http_timeout_s,
            max_retries=settings.http_max_retries,
        )
    raise ValueError(f"Unknown TRANSCRIBER: {settings.transcriber!r}")
