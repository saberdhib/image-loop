"use client";

import { formatTimestamp } from "@/lib/api";
import type { SearchResultItem } from "@/lib/types";

interface Props {
  result: SearchResultItem;
  onOpen: (r: SearchResultItem) => void;
}

export function ResultCard({ result, onOpen }: Props) {
  const pct = Math.round(result.score * 100);
  return (
    <button className="card" onClick={() => onOpen(result)} aria-label={`Play ${result.title}`}>
      <div className="card-thumb">
        {result.thumbnail_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={result.thumbnail_url} alt="" loading="lazy" />
        ) : (
          <div className="thumb-empty">
            <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <rect x="3" y="4" width="18" height="16" rx="2" />
              <path d="m3 15 4-4 4 4 3-3 4 4" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="9" cy="9" r="1.4" />
            </svg>
          </div>
        )}
        <div className="card-time">
          {formatTimestamp(result.start)} → {formatTimestamp(result.end)}
        </div>
        <div className="card-play">
          <span>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
              <path d="M8 5v14l11-7z" />
            </svg>
          </span>
        </div>
      </div>
      <div className="card-body">
        <div className="card-title">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect x="2" y="4" width="20" height="16" rx="3" />
            <path d="m10 9 5 3-5 3z" fill="currentColor" stroke="none" />
          </svg>
          {result.title}
        </div>
        <div className={`card-snippet${result.snippet_transcript ? "" : " empty"}`}>
          {result.snippet_transcript ?? "Visual match — no transcript at this moment"}
        </div>
        <div className="score-row">
          <div className="score-bar">
            <div className="score-fill" style={{ width: `${pct}%` }} />
          </div>
          <div className="score-val">{result.score.toFixed(2)}</div>
        </div>
      </div>
    </button>
  );
}
