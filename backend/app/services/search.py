"""Search service: embed the query, run ANN over both modalities, fuse, resolve."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import TranscriptSegment, Video, VisualSegment
from app.schemas.search import SearchRequest, SearchResultItem
from app.services.providers import Providers
from app.services.ranking import Hit, fuse

# fetch more candidates per modality than requested, so fusion has room to work
_CANDIDATE_MULTIPLIER = 3


async def search(
    session: AsyncSession, settings: Settings, providers: Providers, req: SearchRequest
) -> list[SearchResultItem]:
    top_k = req.top_k or settings.search_top_k
    candidate_k = top_k * _CANDIDATE_MULTIPLIER

    query_visual = await providers.embeddings.embed_query(req.query)
    query_text = await providers.embeddings.embed_text(req.query)

    visual_hits = await _visual_hits(session, query_visual.embedding, candidate_k, req.video_id)
    transcript_hits = await _transcript_hits(
        session, query_text.embedding, candidate_k, req.video_id
    )

    fused = fuse(
        visual_hits,
        transcript_hits,
        w_visual=req.w_visual if req.w_visual is not None else settings.w_visual,
        w_transcript=req.w_transcript if req.w_transcript is not None else settings.w_transcript,
        merge_window_s=settings.merge_window_s,
        top_k=top_k,
    )

    # resolve titles + media URLs
    video_ids = {r.video_id for r in fused}
    titles = await _video_titles(session, video_ids)

    items: list[SearchResultItem] = []
    for r in fused:
        thumbnail_url = None
        if r.thumbnail_key:
            thumbnail_url = await providers.storage.get_url(r.thumbnail_key)
        stream_url = f"{settings.public_base_url}/videos/{r.video_id}/stream"
        items.append(
            SearchResultItem(
                video_id=r.video_id,
                title=titles.get(r.video_id, "Untitled"),
                start=round(r.start_s, 3),
                end=round(r.end_s, 3),
                score=round(r.score, 4),
                snippet_transcript=r.snippet_transcript,
                thumbnail_url=thumbnail_url,
                stream_url=stream_url,
                visual_similarity=round(r.visual_similarity, 4),
                transcript_similarity=round(r.transcript_similarity, 4),
            )
        )
    return items


async def _visual_hits(
    session: AsyncSession, query_vec: list[float], k: int, video_id: uuid.UUID | None
) -> list[Hit]:
    distance = VisualSegment.embedding.cosine_distance(query_vec).label("distance")
    stmt = select(VisualSegment, distance).order_by(distance).limit(k)
    if video_id is not None:
        stmt = stmt.where(VisualSegment.video_id == video_id)
    rows = (await session.execute(stmt)).all()
    return [
        Hit(
            video_id=seg.video_id,
            start_s=seg.start_s,
            end_s=seg.end_s,
            similarity=_similarity(dist),
            thumbnail_key=seg.thumbnail_key,
        )
        for seg, dist in rows
    ]


async def _transcript_hits(
    session: AsyncSession, query_vec: list[float], k: int, video_id: uuid.UUID | None
) -> list[Hit]:
    distance = TranscriptSegment.embedding.cosine_distance(query_vec).label("distance")
    stmt = select(TranscriptSegment, distance).order_by(distance).limit(k)
    if video_id is not None:
        stmt = stmt.where(TranscriptSegment.video_id == video_id)
    rows = (await session.execute(stmt)).all()
    return [
        Hit(
            video_id=seg.video_id,
            start_s=seg.start_s,
            end_s=seg.end_s,
            similarity=_similarity(dist),
            text=seg.text,
        )
        for seg, dist in rows
    ]


async def _video_titles(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = (await session.execute(select(Video.id, Video.title).where(Video.id.in_(ids)))).all()
    return {vid: title for vid, title in rows}


def _similarity(distance: float) -> float:
    # cosine distance in [0, 2] -> similarity in [0, 1]
    return max(0.0, min(1.0, 1.0 - float(distance)))
