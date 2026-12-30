"""System healthcheck and static game configuration endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from hitster import __version__
from hitster.api.dependencies import get_app_settings
from hitster.api.schemas import ColorPresetResponse, HealthResponse
from hitster.domain.types import DEFAULT_PLAYER_COLORS
from hitster.settings import AppSettings

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def get_health(
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=__version__,
        spotify_configured=settings.is_spotify_configured,
    )


@router.get("/config/colors", response_model=list[ColorPresetResponse])
async def list_player_color_presets() -> list[ColorPresetResponse]:
    return [
        ColorPresetResponse(name=label, hex_code=hex_code)
        for label, hex_code in DEFAULT_PLAYER_COLORS
    ]
