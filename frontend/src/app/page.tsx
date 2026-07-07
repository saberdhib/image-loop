"use client";

import { useState } from "react";
import { search } from "@/lib/api";
import type { SearchResultItem } from "@/lib/types";
import { SearchBar } from "@/components/SearchBar";
import { ResultList, ResultSkeleton } from "@/components/ResultList";
import { VideoPlayer } from "@/components/VideoPlayer";

const SUGGESTIONS = [
  "night scene, two people talking in a red car",
  "the moment the speaker talks about Q3 growth",
  "wide shot of a city skyline at sunset",
  "someone writing on a whiteboard",
];

export default function Home() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResultItem[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<SearchResultItem | null>(null);
  const [lastQuery, setLastQuery] = useState("");

  async function runSearch(q?: string) {
    const text = (q ?? query).trim();
    if (!text) return;
    setQuery(text);
    setLoading(true);
    setError(null);
    try {
      const res = await search({ query: text });
      setResults(res.results);
      setLastQuery(text);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setResults([]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell">
      <div className="brand">
        <div className="brand-mark" />
        <div className="brand-name">
          Semantic<span> · Video Search</span>
        </div>
      </div>

      <section className="hero">
        <h1>Find any moment. Just describe it.</h1>
        <p>
          Natural-language search across your entire video archive. No tags, no scrubbing —
          describe the scene and jump straight to the timestamp.
        </p>
      </section>

      <SearchBar value={query} onChange={setQuery} onSubmit={() => runSearch()} loading={loading} />

      {results === null && (
        <div className="chips">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="chip" onClick={() => runSearch(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      {error && <div className="error">{error}</div>}

      {loading && (
        <>
          <div className="meta-row">
            <span>Searching…</span>
          </div>
          <ResultSkeleton />
        </>
      )}

      {!loading && results !== null && (
        <>
          <div className="meta-row">
            <span>
              {results.length > 0
                ? `${results.length} segment${results.length > 1 ? "s" : ""} for “${lastQuery}”`
                : `No matches for “${lastQuery}”`}
            </span>
          </div>
          {results.length > 0 ? (
            <ResultList results={results} onOpen={setSelected} />
          ) : (
            <div className="state">
              Try a different description, or make sure some videos have been indexed.
            </div>
          )}
        </>
      )}

      {selected && <VideoPlayer result={selected} onClose={() => setSelected(null)} />}
    </main>
  );
}
