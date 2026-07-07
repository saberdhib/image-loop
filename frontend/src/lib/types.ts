// Types mirroring the backend API schemas.

export interface SearchResultItem {
  video_id: string;
  title: string;
  start: number;
  end: number;
  score: number;
  snippet_transcript: string | null;
  thumbnail_url: string | null;
  stream_url: string;
  visual_similarity: number;
  transcript_similarity: number;
}

export interface SearchResponse {
  query: string;
  count: number;
  results: SearchResultItem[];
}

export interface SearchParams {
  query: string;
  top_k?: number;
  w_visual?: number;
  w_transcript?: number;
}
