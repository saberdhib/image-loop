"""Video endpoints: ingest, status, stream, media."""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_providers
from app.config import Settings
from app.db.models import IngestionJob, TranscriptSegment, Video, VisualSegment
from app.db.session import get_session
from app.schemas.video import IngestPathRequest, IngestResponse, JobStatus, VideoStatusResponse
from app.services import ingestion
from app.services.providers import Providers

router = APIRouter()

_CHUNK = 1 << 20  # 1 MiB streaming chunk


async def _schedule(video_id: uuid.UUID, job_id: uuid.UUID, settings: Settings, providers: Providers):
    await ingestion.run_pipeline(video_id, job_id, settings, providers)


@router.post("/ingest", response_model=IngestResponse)
async def ingest_path(
    body: IngestPathRequest,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    providers: Providers = Depends(get_providers),
) -> IngestResponse:
    try:
        video, job, already = await ingestion.start_ingestion(
            session, settings, providers.storage, source_path=body.path, title=body.title
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"source not found: {body.path}") from None

    if not already:
        background.add_task(_schedule, video.id, job.id, settings, providers)
    return IngestResponse(
        video_id=video.id, job_id=job.id, status=video.status, already_indexed=already
    )


@router.post("/ingest/upload", response_model=IngestResponse)
async def ingest_upload(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(None),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    providers: Providers = Depends(get_providers),
) -> IngestResponse:
    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    fd, tmp_path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    with open(tmp_path, "wb") as out:
        while chunk := await file.read(_CHUNK):
            out.write(chunk)
    try:
        video, job, already = await ingestion.start_ingestion(
            session, settings, providers.storage,
            source_path=tmp_path, title=title or file.filename,
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if not already:
        background.add_task(_schedule, video.id, job.id, settings, providers)
    return IngestResponse(
        video_id=video.id, job_id=job.id, status=video.status, already_indexed=already
    )


@router.get("/{video_id}/status", response_model=VideoStatusResponse)
async def video_status(
    video_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> VideoStatusResponse:
    video = await session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")

    n_visual = (
        await session.execute(
            select(func.count()).select_from(VisualSegment).where(VisualSegment.video_id == video_id)
        )
    ).scalar_one()
    n_transcript = (
        await session.execute(
            select(func.count())
            .select_from(TranscriptSegment)
            .where(TranscriptSegment.video_id == video_id)
        )
    ).scalar_one()
    job = (
        await session.execute(
            select(IngestionJob)
            .where(IngestionJob.video_id == video_id)
            .order_by(IngestionJob.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    return VideoStatusResponse(
        video_id=video.id,
        title=video.title,
        status=video.status,
        error=video.error,
        duration_s=video.duration_s,
        visual_segments=n_visual,
        transcript_segments=n_transcript,
        job=JobStatus(
            state=job.state, progress=job.progress, message=job.message, updated_at=job.updated_at
        )
        if job
        else None,
    )


@router.get("/{video_id}/stream")
async def stream_video(
    video_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    providers: Providers = Depends(get_providers),
):
    video = await session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    path = await providers.storage.local_path(video.storage_key)
    if not Path(path).exists():
        raise HTTPException(status_code=404, detail="media missing")
    return _range_response(path, request)


def _range_response(path: str, request: Request):
    """Serve a file with HTTP Range support so the player can seek."""
    file_size = os.path.getsize(path)
    range_header = request.headers.get("range")
    media_type = "video/mp4"

    if range_header is None:
        return FileResponse(path, media_type=media_type)

    # bytes=start-end
    try:
        units, _, rng = range_header.partition("=")
        start_s, _, end_s = rng.partition("-")
        start = int(start_s) if start_s else 0
        end = int(end_s) if end_s else file_size - 1
    except ValueError:
        raise HTTPException(status_code=416, detail="invalid range") from None
    start = max(0, start)
    end = min(end, file_size - 1)
    if start > end:
        raise HTTPException(status_code=416, detail="range not satisfiable")
    length = end - start + 1

    def iterfile():
        with open(path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                data = f.read(min(_CHUNK, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
    }
    return StreamingResponse(iterfile(), status_code=206, media_type=media_type, headers=headers)
