"""Transcriber abstraction (Whisper and friends)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TranscriptSegment:
    start_s: float
    end_s: float
    text: str


class Transcriber(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def transcribe(self, audio_path: str) -> list[TranscriptSegment]:
        """Return timestamped transcript segments for an audio file."""

    async def aclose(self) -> None:  # pragma: no cover
        return None
