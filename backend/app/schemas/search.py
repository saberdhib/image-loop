"""Pydantic I/O models for search."""
from __future__ import annotations

import uuid

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural-language query")
    top_k: int | None = Field(None, ge=1, le=100)
    w_visual: float | None = Field(None, ge=0, description="Override visual weight")
    w_transcript: float | None = Field(None, ge=0, description="Override transcript weight")
    video_id: uuid.UUID | None = Field(None, description="Restrict search to one video")


class SearchResultItem(BaseModel):
    video_id: uuid.UUID
    title: str
    start: float
    end: float
    score: float
    snippet_transcript: str | None = None
    thumbnail_url: str | None = None
    stream_url: str
    visual_similarity: float
    transcript_similarity: float


class SearchResponse(BaseModel):
    query: str
    count: int
    results: list[SearchResultItem]
