"""FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import media, search, videos
from app.config import get_settings
from app.db.init import init_db
from app.services.providers import Providers


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await init_db()
    app.state.providers = Providers.from_settings(settings)
    try:
        yield
    finally:
        await app.state.providers.aclose()


app = FastAPI(title="Semantic Video Search", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(videos.router, prefix="/videos", tags=["videos"])
app.include_router(search.router, prefix="/search", tags=["search"])
app.include_router(media.router, prefix="/media", tags=["media"])


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
