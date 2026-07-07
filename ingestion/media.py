"""ffmpeg/ffprobe helpers: probe metadata, extract audio, sample frames.

Thin subprocess wrappers so the ingestion service stays provider-agnostic.
Requires `ffmpeg` and `ffprobe` on PATH (present in the backend Docker image).
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


@dataclass(frozen=True)
class MediaInfo:
    duration_s: float
    fps: float


@dataclass(frozen=True)
class SampledFrame:
    timestamp_s: float
    path: str


async def _run(*args: str) -> tuple[int, bytes, bytes]:
    proc = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    return proc.returncode or 0, stdout, stderr


async def probe(video_path: str) -> MediaInfo:
    code, out, err = await _run(
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", video_path,
    )
    if code != 0:
        raise FFmpegError(f"ffprobe failed: {err.decode(errors='ignore')[:300]}")
    data = json.loads(out or b"{}")
    duration = float(data.get("format", {}).get("duration", 0.0) or 0.0)
    fps = 0.0
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            rate = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1"
            num, _, den = rate.partition("/")
            try:
                fps = float(num) / float(den) if float(den) else 0.0
            except (ValueError, ZeroDivisionError):
                fps = 0.0
            break
    return MediaInfo(duration_s=duration, fps=fps)


async def extract_audio(video_path: str, out_path: str) -> str:
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    code, _, err = await _run(
        "ffmpeg", "-y", "-i", video_path, "-vn", "-ac", "1", "-ar", "16000",
        "-f", "wav", out_path,
    )
    if code != 0:
        raise FFmpegError(f"audio extraction failed: {err.decode(errors='ignore')[:300]}")
    return out_path


async def sample_frames(
    video_path: str, out_dir: str, interval_s: float, duration_s: float
) -> list[SampledFrame]:
    """Extract one JPEG every `interval_s` seconds. Returns frames with timestamps."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    frames: list[SampledFrame] = []
    t = 0.0
    idx = 0
    # Guard against 0-duration probes: sample at least the first frame.
    end = max(duration_s, interval_s)
    while t < end:
        frame_path = str(Path(out_dir) / f"frame_{idx:05d}.jpg")
        code, _, err = await _run(
            "ffmpeg", "-y", "-ss", f"{t:.3f}", "-i", video_path,
            "-frames:v", "1", "-q:v", "3", frame_path,
        )
        if code == 0 and Path(frame_path).exists():
            frames.append(SampledFrame(timestamp_s=t, path=frame_path))
        t += interval_s
        idx += 1
    if not frames:
        raise FFmpegError("no frames could be sampled from video")
    return frames
