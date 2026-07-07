"""Pydantic I/O models for video ingestion / status."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class IngestPathRequest(BaseModel):
    """Ingest a video already present on the server filesystem (or storage key)."""

    path: str = Field(..., description="Absolute path or storage key of the source video")
    title: str | None = Field(None, description="Human title; defaults to the file name")


class IngestResponse(BaseModel):
    video_id: uuid.UUID
    job_id: uuid.UUID
    status: str
    already_indexed: bool = False


class JobStatus(BaseModel):
    state: str
    progress: float
    message: str | None = None
    updated_at: datetime


class VideoStatusResponse(BaseModel):
    video_id: uuid.UUID
    title: str
    status: str
    error: str | None = None
    duration_s: float | None = None
    visual_segments: int = 0
    transcript_segments: int = 0
    job: JobStatus | None = None
