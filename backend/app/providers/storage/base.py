"""StorageProvider abstraction.

Abstracts *where* media bytes live. Local filesystem for the MVP; an S3/GCS
implementation (with signed URLs) slots in later behind the same interface.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import BinaryIO


class StorageProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def save(self, key: str, data: bytes) -> str:
        """Persist bytes under `key`; return the stored key."""

    @abstractmethod
    async def local_path(self, key: str) -> str:
        """Return a filesystem path usable by ffmpeg/streaming.

        For remote backends this downloads to a temp path.
        """

    @abstractmethod
    async def get_url(self, key: str, expires_s: int = 3600) -> str:
        """Public/signed URL the frontend can load directly."""

    @abstractmethod
    async def exists(self, key: str) -> bool: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...
