# 🎬 Semantic Video Search

Natural-language search over large video archives. Describe a moment — *“night
scene, two people talking in a red car”* or *“the moment the speaker talks about
Q3 growth”* — and jump straight to the right timestamp. No manual tags, no
scrubbing.

The engine indexes **both what is seen** (frame embeddings) and **what is said**
(transcript embeddings), then fuses the two signals at query time.

---

## Architecture

```
┌────────────┐   ingest   ┌──────────────────────────────────────────┐
│ Next.js UI │ ─────────► │ FastAPI backend                          │
│ (search +  │            │  • ingestion pipeline (ffmpeg → Whisper  │
│  player)   │ ◄───────── │    → EmbeddingProvider)                  │
└────────────┘   /search  │  • search: ANN over pgvector + fusion    │
                          └───────────────┬──────────────────────────┘
                                          │
                                 ┌────────▼────────┐
                                 │ Postgres +      │
                                 │ pgvector (HNSW) │
                                 └─────────────────┘
```

**Pluggable providers** — everything external sits behind an interface so you can
swap vendors without touching the app:

| Concern        | Interface            | Implementations (MVP)              |
| -------------- | -------------------- | ---------------------------------- |
| Embeddings     | `EmbeddingProvider`  | `fake` (default), `twelvelabs`     |
| Transcription  | `Transcriber`        | `fake` (default), `openai` Whisper |
| Storage        | `StorageProvider`    | `local` (S3/GCS planned)           |

> The **`fake`** providers are deterministic and need **no API keys** — the whole
> app runs end-to-end out of the box for wiring/demo. Swap in `twelvelabs` +
> `openai` for real semantic quality (see `.env`).

### Repo layout

```
backend/     FastAPI app, providers, DB access, ranking
  app/
    providers/{embeddings,storage,transcription}/  # base.py + impls + factory.py
    services/{ingestion,search,ranking}.py
    api/routers/{videos,search,media}.py
    db/{models,session,init}.py
ingestion/   ffmpeg media helpers + indexing CLI (python -m ingestion.run)
frontend/    Next.js (search page + seeking video player)
docker-compose.yml   Postgres+pgvector, backend, frontend
.env.example
```

### Database schema

- **`videos`** — id, storage_key, title, duration, status, `content_hash` (unique →
  idempotent ingestion), error.
- **`visual_segments`** — frame intervals: `start_s/end_s`, `thumbnail_key`,
  `embedding vector(EMBED_DIM_VISUAL)`, HNSW cosine index.
- **`transcript_segments`** — spoken intervals: `start_s/end_s`, `text`,
  `embedding vector(EMBED_DIM_TEXT)`, HNSW cosine index.
- **`ingestion_jobs`** — async job state/progress for `/status`.

Two embedding tables keep visual and text spaces independent (different provider
/ dimension per modality).

---

## Prerequisites

- **Docker + Docker Compose** (only requirement for the standard path).
- For local (non-Docker) backend dev: Python 3.11, `ffmpeg`/`ffprobe` on PATH.
- Node 20+ for local frontend dev.

---

## Quick start (Docker)

```bash
cp .env.example .env          # defaults use the key-free `fake` providers
make up                       # or: docker compose up -d --build
```

- Frontend → http://localhost:3000
- Backend docs (Swagger) → http://localhost:8000/docs

### Index 2–3 test videos

Drop a few `.mp4` files into `./samples/` (mounted read-only at `/samples` inside
the backend container), then:

```bash
make seed                     # indexes every /samples/*.mp4 and waits
# or one at a time:
make ingest V=/samples/my_clip.mp4
```

You can also ingest via the API directly:

```bash
# by server path
curl -X POST http://localhost:8000/videos/ingest \
  -H 'Content-Type: application/json' \
  -d '{"path": "/samples/my_clip.mp4", "title": "My clip"}'

# by upload
curl -X POST http://localhost:8000/videos/ingest/upload \
  -F 'file=@./samples/my_clip.mp4' -F 'title=My clip'

# check status
curl http://localhost:8000/videos/<VIDEO_ID>/status
```

Ingestion is **asynchronous** and **idempotent**: re-ingesting the same bytes
(same `content_hash`) is a no-op once indexed, and a re-index never duplicates
segments.

### Run a search

From the UI, type a description and hit **Search**. Click any result to open the
player positioned at that segment's start.

Via API:

```bash
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{"query": "two people talking in a red car at night"}'
```

Response items: `{video_id, title, start, end, score, snippet_transcript,
thumbnail_url, stream_url, visual_similarity, transcript_similarity}`.

---

## Configuration (`.env`)

All secrets/tunables live in `.env` (never hard-coded). Highlights:

| Variable                                | Meaning                                         |
| --------------------------------------- | ----------------------------------------------- |
| `EMBEDDING_PROVIDER`                    | `fake` \| `twelvelabs`                          |
| `EMBED_DIM_VISUAL` / `EMBED_DIM_TEXT`   | Vector dimensions (must match the provider)     |
| `TWELVELABS_API_KEY`                    | Required for `twelvelabs`                       |
| `TRANSCRIBER`                           | `fake` \| `openai`                              |
| `OPENAI_API_KEY`                        | Required for `openai` Whisper                   |
| `FRAME_INTERVAL_S`                      | Seconds between sampled frames                  |
| `W_VISUAL` / `W_TRANSCRIPT`             | Fusion weights (also overridable per request)   |
| `MERGE_WINDOW_S`                        | Merge hits within N seconds into one result     |
| `SEARCH_TOP_K`                          | Default number of results                       |

> ⚠️ Changing `EMBED_DIM_*` after data exists requires recreating the vector
> tables (the column dimension is fixed at creation). Drop the volume / tables
> and re-index.

### Ranking / fusion

Fusion is isolated in `backend/app/services/ranking.py`. Score for a merged
segment is a normalised weighted blend of the best visual and best transcript
similarity:

```
score = (W_VISUAL · best_visual_sim + W_TRANSCRIPT · best_transcript_sim)
        / (W_VISUAL + W_TRANSCRIPT)
```

Tune weights globally in `.env`, or per request via `w_visual` / `w_transcript`
in the `/search` body.

---

## Local development (without Docker)

```bash
# Postgres+pgvector still easiest via Docker:
docker run -d --name vs-db -e POSTGRES_USER=videosearch \
  -e POSTGRES_PASSWORD=videosearch -e POSTGRES_DB=videosearch \
  -p 5432:5432 pgvector/pgvector:pg16

# Backend
cd backend && pip install -e ".[dev]"
export DATABASE_URL=postgresql+asyncpg://videosearch:videosearch@localhost:5432/videosearch
export STORAGE_ROOT=./data/media PUBLIC_BASE_URL=http://localhost:8000
PYTHONPATH=..:. uvicorn app.main:app --reload   # `..` puts the ingestion pkg on the path

# Frontend
cd frontend && npm install && npm run dev
```

Run tests: `cd backend && pytest` (the ranking/fusion logic is unit-tested).

---

## Error handling & resilience

External API calls (Twelve Labs, OpenAI) go through a shared httpx client with
**timeouts** and **exponential-backoff retries** (`HTTP_TIMEOUT_S`,
`HTTP_MAX_RETRIES`). Pipeline failures are captured on the video row
(`status=failed`, `error=…`) and surfaced by `/videos/{id}/status`.

## Extending

- **New embedding provider**: implement `EmbeddingProvider` (`providers/embeddings/base.py`),
  register it in `factory.py`, set `EMBEDDING_PROVIDER`.
- **New storage (S3/GCS)**: implement `StorageProvider` with signed `get_url`,
  register in `factory.py`.
- **Real Whisper (local)**: add a `Transcriber` impl (e.g. faster-whisper) and
  register it.
