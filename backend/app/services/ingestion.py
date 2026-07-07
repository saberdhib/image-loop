"""Ingestion pipeline orchestration.

Flow (idempotent, runs asynchronously via FastAPI BackgroundTasks):
  1. hash the source bytes -> dedupe (already-indexed videos short-circuit)
  2. copy source into StorageProvider; create `videos` + `ingestion_jobs` rows
  3. ffmpeg: extract audio + sample frames at FRAME_INTERVAL_S
  4. Transcriber -> timestamped transcript segments
  5. EmbeddingProvider -> embeddings for frames (visual) and transcript (text)
  6. persist segments (pgvector); mark video 'indexed' / job 'done'

Re-running on the same video clears its prior segments first, so a re-index
never duplicates rows.
"""
from __future__ import annotations

import asyncio
import hashlib
import tempfile
import uuid
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import IngestionJob, TranscriptSegment, Video, VisualSegment
from app.db.session import SessionLocal
from app.services.providers import Providers
from ingestion import media

_EMBED_CONCURRENCY = 4


def _hash_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


async def start_ingestion(
    session: AsyncSession,
    settings: Settings,
    storage,
    *,
    source_path: str,
    title: str | None,
) -> tuple[Video, IngestionJob, bool]:
    """Register a video for ingestion. Returns (video, job, already_indexed).

    The heavy pipeline is expected to be scheduled by the caller (background task)
    unless the video is already indexed.
    """
    if not Path(source_path).exists():
        raise FileNotFoundError(source_path)

    content_hash = await asyncio.to_thread(_hash_file, source_path)
    resolved_title = title or Path(source_path).name

    existing = (
        await session.execute(select(Video).where(Video.content_hash == content_hash))
    ).scalar_one_or_none()

    if existing and existing.status == "indexed":
        job = IngestionJob(video_id=existing.id, state="done", progress=1.0, message="cached")
        session.add(job)
        await session.commit()
        await session.refresh(job)
        return existing, job, True

    video = existing
    if video is None:
        video = Video(
            source_uri=source_path,
            storage_key="",  # set after we know the id
            title=resolved_title,
            status="pending",
            content_hash=content_hash,
        )
        session.add(video)
        await session.flush()
        ext = Path(source_path).suffix or ".mp4"
        video.storage_key = f"videos/{video.id}/source{ext}"
        data = await asyncio.to_thread(Path(source_path).read_bytes)
        await storage.save(video.storage_key, data)
    else:
        video.status = "pending"
        video.error = None
        video.title = resolved_title

    job = IngestionJob(video_id=video.id, state="queued", progress=0.0)
    session.add(job)
    await session.commit()
    await session.refresh(video)
    await session.refresh(job)
    return video, job, False


async def run_pipeline(
    video_id: uuid.UUID, job_id: uuid.UUID, settings: Settings, providers: Providers
) -> None:
    """Execute the full pipeline for one video. Owns its own DB session."""
    async with SessionLocal() as session:
        video = await session.get(Video, video_id)
        job = await session.get(IngestionJob, job_id)
        if video is None or job is None:
            return

        workdir = tempfile.mkdtemp(prefix=f"ingest_{video_id}_")
        try:
            await _set_state(session, video, job, "processing", "running", 0.05, "probing media")

            source_local = await providers.storage.local_path(video.storage_key)
            info = await media.probe(source_local)
            video.duration_s = info.duration_s
            video.fps = info.fps
            await session.commit()

            # clean slate -> idempotent re-index
            await session.execute(
                delete(VisualSegment).where(VisualSegment.video_id == video_id)
            )
            await session.execute(
                delete(TranscriptSegment).where(TranscriptSegment.video_id == video_id)
            )
            await session.commit()

            # --- audio + transcription -------------------------------------
            await _progress(session, job, 0.15, "extracting audio")
            audio_path = await media.extract_audio(source_local, str(Path(workdir) / "audio.wav"))
            await _progress(session, job, 0.30, "transcribing")
            transcript = await providers.transcriber.transcribe(audio_path)

            await _progress(session, job, 0.45, "embedding transcript")
            await _embed_transcript(session, video_id, transcript, providers)

            # --- frames + visual embeddings --------------------------------
            await _progress(session, job, 0.60, "sampling frames")
            frames = await media.sample_frames(
                source_local, str(Path(workdir) / "frames"),
                settings.frame_interval_s, info.duration_s,
            )
            await _progress(session, job, 0.75, f"embedding {len(frames)} frames")
            await _embed_frames(
                session, video, frames, providers, settings.frame_interval_s
            )

            await _set_state(session, video, job, "indexed", "done", 1.0, "complete")
        except Exception as exc:  # noqa: BLE001 - surface any failure to the job row
            await session.rollback()
            fresh_video = await session.get(Video, video_id)
            fresh_job = await session.get(IngestionJob, job_id)
            if fresh_video and fresh_job:
                fresh_video.status = "failed"
                fresh_video.error = str(exc)[:1000]
                fresh_job.state = "error"
                fresh_job.message = str(exc)[:1000]
                await session.commit()
        finally:
            await asyncio.to_thread(_rmtree, workdir)


async def _embed_transcript(
    session: AsyncSession, video_id: uuid.UUID, transcript, providers: Providers
) -> None:
    sem = asyncio.Semaphore(_EMBED_CONCURRENCY)

    async def embed(seg):
        async with sem:
            return seg, await providers.embeddings.embed_text(seg.text)

    for seg, result in await asyncio.gather(*(embed(s) for s in transcript)):
        session.add(
            TranscriptSegment(
                video_id=video_id,
                start_s=seg.start_s,
                end_s=seg.end_s,
                text=seg.text,
                embedding=result.embedding,
                provider=providers.embeddings.name,
                model=result.model,
            )
        )
    await session.commit()


async def _embed_frames(
    session: AsyncSession, video: Video, frames, providers: Providers, interval_s: float
) -> None:
    sem = asyncio.Semaphore(_EMBED_CONCURRENCY)

    async def process(frame):
        async with sem:
            img_bytes = await asyncio.to_thread(Path(frame.path).read_bytes)
            result = await providers.embeddings.embed_image(img_bytes)
            thumb_key = f"videos/{video.id}/thumbs/{Path(frame.path).name}"
            await providers.storage.save(thumb_key, img_bytes)
            return frame, thumb_key, result

    for frame, thumb_key, result in await asyncio.gather(*(process(f) for f in frames)):
        session.add(
            VisualSegment(
                video_id=video.id,
                start_s=frame.timestamp_s,
                end_s=frame.timestamp_s + interval_s,
                thumbnail_key=thumb_key,
                embedding=result.embedding,
                provider=providers.embeddings.name,
                model=result.model,
            )
        )
    await session.commit()


async def _set_state(session, video, job, video_status, job_state, progress, message) -> None:
    video.status = video_status
    job.state = job_state
    job.progress = progress
    job.message = message
    await session.commit()


async def _progress(session, job, progress, message) -> None:
    job.progress = progress
    job.message = message
    await session.commit()


def _rmtree(path: str) -> None:
    import shutil

    shutil.rmtree(path, ignore_errors=True)
