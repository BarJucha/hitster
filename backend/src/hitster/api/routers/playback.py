"""Audio playback endpoints controlling the browser's Spotify Web Playback SDK device."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from hitster.api.dependencies import get_app_settings, get_game_service
from hitster.api.mappers import map_game_to_response
from hitster.api.schemas import (
    GameStateResponse,
    PausePlaybackRequest,
    PlaybackRequest,
    ResumePlaybackRequest,
)
from hitster.services.game_service import GameService
from hitster.settings import AppSettings

router = APIRouter(prefix="/games/{game_id}/playback", tags=["playback"])


@router.post("/play", response_model=GameStateResponse)
async def play_turn_snippet(
    game_id: str,
    payload: PlaybackRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.play_current_track_snippet(
        game_id, device_id=payload.device_id
    )
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/pause", status_code=status.HTTP_204_NO_CONTENT)
async def pause_turn_snippet(
    game_id: str,
    payload: PausePlaybackRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
) -> None:
    await game_service.pause_current_track(game_id, device_id=payload.device_id)


@router.post("/resume", status_code=status.HTTP_204_NO_CONTENT)
async def resume_turn_snippet(
    game_id: str,
    payload: ResumePlaybackRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
) -> None:
    await game_service.resume_current_track_timer(
        game_id,
        device_id=payload.device_id,
        remaining_seconds=payload.remaining_seconds,
    )
