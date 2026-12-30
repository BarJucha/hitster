"""Endpoints for listing curated playlists, user playlists, and previewing fresh counts."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from hitster.api.dependencies import get_playlist_service
from hitster.api.schemas import (
    CuratedPlaylistResponse,
    PlaylistPreviewRequest,
    PlaylistPreviewResponse,
    UserPlaylistResponse,
)
from hitster.services.playlist_service import PlaylistService

router = APIRouter(prefix="/playlists", tags=["playlists"])


@router.get("/curated", response_model=list[CuratedPlaylistResponse])
async def get_curated_playlists(
    playlist_service: Annotated[PlaylistService, Depends(get_playlist_service)],
) -> list[CuratedPlaylistResponse]:
    specs = playlist_service.list_curated_playlists()
    return [
        CuratedPlaylistResponse(
            playlist_id=spec.playlist_id,
            name=spec.name,
            category=spec.category,
            description=spec.description,
        )
        for spec in specs
    ]


@router.get("/me", response_model=list[UserPlaylistResponse])
async def get_my_spotify_playlists(
    playlist_service: Annotated[PlaylistService, Depends(get_playlist_service)],
) -> list[UserPlaylistResponse]:
    playlists = await playlist_service.list_user_playlists()
    return [
        UserPlaylistResponse(
            playlist_id=pl.playlist_id,
            name=pl.name,
            description=pl.description,
            owner_name=pl.owner_name,
            reported_total_tracks=pl.reported_total_tracks,
        )
        for pl in playlists
    ]


@router.post("/preview", response_model=PlaylistPreviewResponse)
async def preview_playlist(
    payload: PlaylistPreviewRequest,
    playlist_service: Annotated[PlaylistService, Depends(get_playlist_service)],
) -> PlaylistPreviewResponse:
    result = await playlist_service.inspect_and_cache_playlist(payload.playlist_ref)
    return PlaylistPreviewResponse(
        playlist_id=result.playlist_id,
        name=result.name,
        description=result.description,
        owner_name=result.owner_name,
        playable_tracks=result.playable_tracks,
        fresh_tracks=result.fresh_tracks,
    )
