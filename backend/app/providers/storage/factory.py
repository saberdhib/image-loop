"""Select the StorageProvider implementation from settings."""
from __future__ import annotations

from app.config import Settings
from app.providers.storage.base import StorageProvider
from app.providers.storage.local import LocalStorageProvider


def build_storage_provider(settings: Settings) -> StorageProvider:
    provider = settings.storage_provider.lower()
    if provider == "local":
        return LocalStorageProvider(settings.storage_root, settings.public_base_url)
    raise ValueError(f"Unknown STORAGE_PROVIDER: {settings.storage_provider!r}")
