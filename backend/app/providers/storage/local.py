"""Local filesystem StorageProvider (MVP)."""
from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import quote

from app.providers.storage.base import StorageProvider


class LocalStorageProvider(StorageProvider):
    def __init__(self, root: str, public_base_url: str) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)
        self._public_base_url = public_base_url.rstrip("/")

    @property
    def name(self) -> str:
        return "local"

    def _path(self, key: str) -> Path:
        # keys are relative; guard against path traversal
        p = (self._root / key).resolve()
        if not str(p).startswith(str(self._root.resolve())):
            raise ValueError(f"invalid storage key: {key!r}")
        return p

    async def save(self, key: str, data: bytes) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)
        return key

    async def local_path(self, key: str) -> str:
        return str(self._path(key))

    async def get_url(self, key: str, expires_s: int = 3600) -> str:
        # Served by the backend /media route (signed URLs come with S3/GCS later).
        return f"{self._public_base_url}/media/{quote(key)}"

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._path(key).exists)

    async def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            await asyncio.to_thread(path.unlink)
