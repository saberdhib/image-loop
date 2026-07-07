"use client";

import { useEffect, useRef } from "react";
import { formatTimestamp } from "@/lib/api";
import type { SearchResultItem } from "@/lib/types";

interface Props {
  result: SearchResultItem;
  onClose: () => void;
}

export function VideoPlayer({ result, onClose }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);

  // Seek to the segment start as soon as metadata is available, then play.
  useEffect(() => {
    const el = videoRef.current;
    if (!el) return;
    const seek = () => {
      try {
        el.currentTime = result.start;
        void el.play();
      } catch {
        /* autoplay may be blocked; user can hit play */
      }
    };
    if (el.readyState >= 1) seek();
    else el.addEventListener("loadedmetadata", seek, { once: true });
    return () => el.removeEventListener("loadedmetadata", seek);
  }, [result]);

  // Close on Escape.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // `#t=` fragment gives browsers a native hint for the start position too.
  const src = `${result.stream_url}#t=${result.start}`;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div>
            <h3>{result.title}</h3>
            <div className="sub">
              {formatTimestamp(result.start)} → {formatTimestamp(result.end)} · score{" "}
              {result.score.toFixed(2)}
            </div>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>
        <video ref={videoRef} src={src} controls playsInline preload="metadata" />
        {result.snippet_transcript && <div className="modal-foot">“{result.snippet_transcript}”</div>}
      </div>
    </div>
  );
}
