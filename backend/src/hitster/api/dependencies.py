"""Dependency injection container and FastAPI `Depends` providers."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from hitster.db.repositories.track_repo import HistoryRepository
from hitster.db.session import DatabaseManager
from hitster.services.auth_service import AuthService
from hitster.services.game_service import GameService
from hitster.services.playback_manager import SnippetPlaybackCoordinator
from hitster.services.playlist_service import PlaylistService
from hitster.settings import AppSettings
from hitster.spotify.client import SpotifyClientProtocol
from hitster.spotify.oauth_state import OAuthStateStore


@dataclass(slots=True)
class AppContainer:
    """Application-scoped resources initialized in FastAPI lifespan."""

    settings: AppSettings
    db_manager: DatabaseManager
    http_client: httpx.AsyncClient
    spotify_client: SpotifyClientProtocol
    oauth_state_store: OAuthStateStore
    oauth_refresh_lock: asyncio.Lock
    playback_coordinator: SnippetPlaybackCoordinator


def get_container(request: Request) -> AppContainer:
    container: AppContainer = request.app.state.container
    return container


def get_app_settings(
    container: Annotated[AppContainer, Depends(get_container)],
) -> AppSettings:
    return container.settings


async def get_db_session(
    container: Annotated[AppContainer, Depends(get_container)],
) -> AsyncIterator[AsyncSession]:
    async for session in container.db_manager.session():
        yield session


def get_auth_service(
    container: Annotated[AppContainer, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthService:
    return AuthService(
        session=session,
        settings=container.settings,
        spotify_client=container.spotify_client,
        state_store=container.oauth_state_store,
        refresh_lock=container.oauth_refresh_lock,
    )


def get_playlist_service(
    container: Annotated[AppContainer, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> PlaylistService:
    return PlaylistService(
        session=session,
        auth_service=auth_service,
        spotify_client=container.spotify_client,
        curated_playlists_path=container.settings.curated_playlists_path,
    )


def get_history_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> HistoryRepository:
    return HistoryRepository(session)


def get_game_service(
    container: Annotated[AppContainer, Depends(get_container)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    playlist_service: Annotated[PlaylistService, Depends(get_playlist_service)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> GameService:
    async def _fetch_background_token() -> str:
        async with container.db_manager.session_factory() as bg_session:
            bg_auth = AuthService(
                session=bg_session,
                settings=container.settings,
                spotify_client=container.spotify_client,
                state_store=container.oauth_state_store,
                refresh_lock=container.oauth_refresh_lock,
            )
            return await bg_auth.get_valid_access_token(require_premium=False)

    return GameService(
        session=session,
        playlist_service=playlist_service,
        auth_service=auth_service,
        spotify_client=container.spotify_client,
        playback_coordinator=container.playback_coordinator,
        background_token_provider=_fetch_background_token,
        snippet_duration_seconds=container.settings.snippet_duration_seconds,
    )
