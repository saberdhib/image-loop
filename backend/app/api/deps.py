"""FastAPI dependencies: settings + providers from app state."""
from __future__ import annotations

from fastapi import Request

from app.config import Settings, get_settings
from app.services.providers import Providers


def get_app_settings() -> Settings:
    return get_settings()


def get_providers(request: Request) -> Providers:
    return request.app.state.providers
