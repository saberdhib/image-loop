"""Serve stored media assets (thumbnails, etc.) for the local storage backend."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import get_providers
from app.services.providers import Providers

router = APIRouter()


@router.get("/{key:path}")
async def get_media(key: str, providers: Providers = Depends(get_providers)):
    if not await providers.storage.exists(key):
        raise HTTPException(status_code=404, detail="not found")
    path = await providers.storage.local_path(key)
    if not Path(path).exists():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(path)
