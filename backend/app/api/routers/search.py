"""Search endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_providers
from app.config import Settings
from app.db.session import get_session
from app.schemas.search import SearchRequest, SearchResponse
from app.services import search as search_service
from app.services.providers import Providers

router = APIRouter()


@router.post("", response_model=SearchResponse)
async def search(
    req: SearchRequest,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
    providers: Providers = Depends(get_providers),
) -> SearchResponse:
    results = await search_service.search(session, settings, providers, req)
    return SearchResponse(query=req.query, count=len(results), results=results)
