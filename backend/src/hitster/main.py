"""FastAPI application factory, lifespan management, and static SPA serving."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from hitster import __version__
from hitster.api.dependencies import AppContainer
from hitster.api.errors import register_exception_handlers
from hitster.api.routers import auth, games, health, history, playback, playlists
from hitster.db.session import DatabaseManager
from hitster.services.playback_manager import SnippetPlaybackCoordinator
from hitster.settings import AppSettings, get_settings
from hitster.spotify.client import SpotifyApiClient, SpotifyClientProtocol
from hitster.spotify.oauth_state import OAuthStateStore


def create_app(
    *,
    settings: AppSettings | None = None,
    spotify_client_override: SpotifyClientProtocol | None = None,
) -> FastAPI:
    """Construct and configure the Hitster FastAPI application."""
    resolved_settings = settings if settings is not None else get_settings()

    @asynccontextmanager
    async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
        db_file = (
            None
            if ":memory:" in resolved_settings.sqlite_async_url
            else resolved_settings.resolved_database_path
        )
        db_manager = DatabaseManager(
            resolved_settings.sqlite_async_url,
            database_file=db_file,
        )
        await db_manager.initialize_schema()

        http_client = httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0))
        spotify_client: SpotifyClientProtocol = (
            spotify_client_override
            if spotify_client_override is not None
            else SpotifyApiClient(resolved_settings, http_client)
        )
        playback_coordinator = SnippetPlaybackCoordinator()

        app.state.container = AppContainer(
            settings=resolved_settings,
            db_manager=db_manager,
            http_client=http_client,
            spotify_client=spotify_client,
            oauth_state_store=OAuthStateStore(),
            oauth_refresh_lock=asyncio.Lock(),
            playback_coordinator=playback_coordinator,
        )
        try:
            yield
        finally:
            await playback_coordinator.shutdown()
            await http_client.aclose()
            await db_manager.dispose()

    app = FastAPI(
        title="Hitster API",
        version=__version__,
        lifespan=_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            f"http://127.0.0.1:{resolved_settings.app_port}",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(playlists.router, prefix=api_prefix)
    app.include_router(history.router, prefix=api_prefix)
    app.include_router(games.router, prefix=api_prefix)
    app.include_router(playback.router, prefix=api_prefix)

    _register_frontend_spa_routes(app, resolved_settings.frontend_dist_path)

    return app


def _register_frontend_spa_routes(app: FastAPI, frontend_dist: Path) -> None:
    """Serve built React SPA from `frontend/dist` when present, preventing path traversal."""
    dist_root = frontend_dist.resolve()

    @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
    async def _serve_spa(full_path: str) -> FileResponse | dict[str, str]:
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Nie znaleziono endpointu API.")

        index_file = dist_root / "index.html"
        if not index_file.is_file():
            return {
                "message": (
                    "Hitster API działa. Zbuduj frontend (`cd frontend && npm run build`) "
                    "lub uruchom serwer developerski Vite na http://127.0.0.1:5173."
                )
            }

        if full_path:
            candidate = (dist_root / full_path).resolve()
            if candidate.is_relative_to(dist_root) and candidate.is_file():
                return FileResponse(candidate)

        return FileResponse(index_file)


app = create_app()
