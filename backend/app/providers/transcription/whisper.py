"""OpenAI Whisper API transcriber (verbose_json => segment timestamps)."""
from __future__ import annotations

from pathlib import Path

from app.providers.http import make_client, raise_for_status, with_retries
from app.providers.transcription.base import Transcriber, TranscriptSegment


class WhisperTranscriber(Transcriber):
    def __init__(self, api_key: str, base_url: str, model: str, timeout_s: float, max_retries: int):
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required for the openai transcriber")
        self._model = model
        self._max_retries = max_retries
        self._client = make_client(base_url, timeout_s, {"Authorization": f"Bearer {api_key}"})

    @property
    def name(self) -> str:
        return "openai-whisper"

    async def transcribe(self, audio_path: str) -> list[TranscriptSegment]:
        @with_retries(self._max_retries)
        async def _call() -> list[TranscriptSegment]:
            audio_bytes = Path(audio_path).read_bytes()
            resp = await self._client.post(
                "/audio/transcriptions",
                data={
                    "model": self._model,
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "segment",
                },
                files={"file": (Path(audio_path).name, audio_bytes)},
            )
            raise_for_status(resp, "openai-whisper")
            payload = resp.json()
            return [
                TranscriptSegment(
                    start_s=float(s["start"]),
                    end_s=float(s["end"]),
                    text=str(s["text"]).strip(),
                )
                for s in payload.get("segments", [])
                if str(s.get("text", "")).strip()
            ]

        return await _call()

    async def aclose(self) -> None:
        await self._client.aclose()
