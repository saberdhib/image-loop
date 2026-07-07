"""Fusion / re-ranking of visual + transcript similarity signals.

Isolated on purpose: tweak weights or the merge strategy here without touching
search plumbing. Weights come from settings (W_VISUAL / W_TRANSCRIPT).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass
class Hit:
    """A single-modality similarity hit (similarity in [0, 1], higher = closer)."""

    video_id: uuid.UUID
    start_s: float
    end_s: float
    similarity: float
    text: str | None = None
    thumbnail_key: str | None = None


@dataclass
class FusedResult:
    video_id: uuid.UUID
    start_s: float
    end_s: float
    score: float
    snippet_transcript: str | None = None
    thumbnail_key: str | None = None
    visual_similarity: float = 0.0
    transcript_similarity: float = 0.0
    _members: list[Hit] = field(default_factory=list, repr=False)


def _overlaps(a_start: float, a_end: float, b_start: float, b_end: float, window: float) -> bool:
    # True if intervals overlap or sit within `window` seconds of each other.
    return a_start <= b_end + window and b_start <= a_end + window


def fuse(
    visual_hits: list[Hit],
    transcript_hits: list[Hit],
    *,
    w_visual: float,
    w_transcript: float,
    merge_window_s: float,
    top_k: int,
) -> list[FusedResult]:
    """Merge temporally-close hits per video and combine modality scores.

    Score = (w_v * best_visual_sim + w_t * best_transcript_sim) / (w_v + w_t),
    where a missing modality contributes 0. Weights are normalised so the score
    stays in [0, 1] regardless of their absolute values.
    """
    total_w = w_visual + w_transcript
    if total_w <= 0:
        w_visual = w_transcript = 0.5
        total_w = 1.0

    # Group all hits by video, then cluster by temporal proximity.
    by_video: dict[uuid.UUID, list[Hit]] = {}
    for hit in [*visual_hits, *transcript_hits]:
        by_video.setdefault(hit.video_id, []).append(hit)

    results: list[FusedResult] = []
    for video_id, hits in by_video.items():
        hits.sort(key=lambda h: h.start_s)
        clusters: list[list[Hit]] = []
        for hit in hits:
            placed = False
            for cluster in clusters:
                c_start = min(h.start_s for h in cluster)
                c_end = max(h.end_s for h in cluster)
                if _overlaps(c_start, c_end, hit.start_s, hit.end_s, merge_window_s):
                    cluster.append(hit)
                    placed = True
                    break
            if not placed:
                clusters.append([hit])

        for cluster in clusters:
            visual = [h for h in cluster if h.thumbnail_key is not None or h.text is None]
            transcript = [h for h in cluster if h.text is not None]
            best_v = max((h.similarity for h in visual), default=0.0)
            best_t = max((h.similarity for h in transcript), default=0.0)
            score = (w_visual * best_v + w_transcript * best_t) / total_w

            snippet = None
            if transcript:
                snippet = max(transcript, key=lambda h: h.similarity).text
            thumb = None
            thumbed = [h for h in cluster if h.thumbnail_key]
            if thumbed:
                thumb = max(thumbed, key=lambda h: h.similarity).thumbnail_key

            results.append(
                FusedResult(
                    video_id=video_id,
                    start_s=min(h.start_s for h in cluster),
                    end_s=max(h.end_s for h in cluster),
                    score=score,
                    snippet_transcript=snippet,
                    thumbnail_key=thumb,
                    visual_similarity=best_v,
                    transcript_similarity=best_t,
                    _members=cluster,
                )
            )

    results.sort(key=lambda r: r.score, reverse=True)
    return results[:top_k]
