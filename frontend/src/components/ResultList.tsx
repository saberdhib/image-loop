"use client";

import type { SearchResultItem } from "@/lib/types";
import { ResultCard } from "./ResultCard";

interface Props {
  results: SearchResultItem[];
  onOpen: (r: SearchResultItem) => void;
}

export function ResultList({ results, onOpen }: Props) {
  return (
    <div className="grid">
      {results.map((r) => (
        <ResultCard key={`${r.video_id}-${r.start}`} result={r} onOpen={onOpen} />
      ))}
    </div>
  );
}

export function ResultSkeleton() {
  return (
    <div className="skeleton-grid">
      {Array.from({ length: 6 }).map((_, i) => (
        <div className="skeleton" key={i}>
          <div className="sk-thumb" />
          <div className="sk-line" />
          <div className="sk-line short" />
        </div>
      ))}
    </div>
  );
}
