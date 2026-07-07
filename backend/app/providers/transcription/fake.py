"""Deterministic transcriber for key-free local runs.

Produces a few placeholder segments derived from the file name so the pipeline
and transcript search path work without Whisper. Swap `TRANSCRIBER=openai` for
real transcription.
"""
from __future__ import annotations

from pathlib import Path

from app.providers.transcription.base import Transcriber, TranscriptSegment

_PHRASES = [
    "welcome everyone to today's session",
    "let's talk about growth in the third quarter",
    "two people are discussing plans in the car",
    "here is a quick summary of the results",
    "thanks for watching, see you next time",
]


class FakeTranscriber(Transcriber):
    @property
    def name(self) -> str:
        return "fake"

    async def transcribe(self, audio_path: str) -> list[TranscriptSegment]:
        stem = Path(audio_path).stem
        segments: list[TranscriptSegment] = []
        for i, phrase in enumerate(_PHRASES):
            start = i * 6.0
            segments.append(
                TranscriptSegment(start_s=start, end_s=start + 6.0, text=f"[{stem}] {phrase}")
            )
        return segments
