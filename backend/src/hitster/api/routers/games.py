"""Game creation, retrieval, and turn state-machine action endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from hitster.api.dependencies import get_app_settings, get_game_service
from hitster.api.mappers import map_game_to_response
from hitster.api.schemas import (
    ActiveGameSummaryResponse,
    CreateGameRequest,
    FinishTurnRequest,
    GameStateResponse,
    PlaceCardRequest,
    UpdateChallengesRequest,
)
from hitster.domain.models import ChallengePlacement
from hitster.services.game_service import GameService, NewPlayerInput
from hitster.settings import AppSettings

router = APIRouter(prefix="/games", tags=["games"])


@router.get("/active", response_model=ActiveGameSummaryResponse)
async def get_latest_active_game(
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> ActiveGameSummaryResponse:
    game = await game_service.get_latest_active_game()
    if game is None:
        return ActiveGameSummaryResponse(has_active_game=False, game=None)
    return ActiveGameSummaryResponse(
        has_active_game=True,
        game=map_game_to_response(
            game, snippet_duration_seconds=settings.snippet_duration_seconds
        ),
    )


@router.post("", response_model=GameStateResponse, status_code=status.HTTP_201_CREATED)
async def create_game(
    payload: CreateGameRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    players_input = [
        NewPlayerInput(
            name=p.name,
            color_hex=p.color_hex,
            color_name=p.color_name,
        )
        for p in payload.players
    ]
    game = await game_service.create_game(
        players_input=players_input,
        playlist_ref=payload.playlist_ref,
        playlist_source=payload.playlist_source,
    )
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.get("/{game_id}", response_model=GameStateResponse)
async def get_game_state(
    game_id: str,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.get_game(game_id)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/{game_id}/turn/draw", response_model=GameStateResponse)
async def draw_turn_track(
    game_id: str,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.draw_turn_track(game_id)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/{game_id}/turn/buy-card", response_model=GameStateResponse)
async def buy_guaranteed_card(
    game_id: str,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.buy_guaranteed_card(game_id)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/{game_id}/turn/skip", response_model=GameStateResponse)
async def skip_turn_track(
    game_id: str,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.skip_turn_track(game_id)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/{game_id}/turn/place", response_model=GameStateResponse)
async def place_turn_card(
    game_id: str,
    payload: PlaceCardRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.place_turn_card(game_id, slot_index=payload.slot_index)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.put("/{game_id}/turn/challenges", response_model=GameStateResponse)
async def update_turn_challenges(
    game_id: str,
    payload: UpdateChallengesRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    placements = [
        ChallengePlacement(player_id=ch.player_id, slot_index=ch.slot_index)
        for ch in payload.challenges
    ]
    game = await game_service.update_turn_challenges(game_id, challenges=placements)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/{game_id}/turn/reveal", response_model=GameStateResponse)
async def reveal_turn_card(
    game_id: str,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.reveal_turn_card(game_id)
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )


@router.post("/{game_id}/turn/finish", response_model=GameStateResponse)
async def finish_turn(
    game_id: str,
    payload: FinishTurnRequest,
    game_service: Annotated[GameService, Depends(get_game_service)],
    settings: Annotated[AppSettings, Depends(get_app_settings)],
) -> GameStateResponse:
    game = await game_service.finish_turn(
        game_id,
        bonus_token_player_id=payload.bonus_token_player_id,
    )
    return map_game_to_response(
        game, snippet_duration_seconds=settings.snippet_duration_seconds
    )
