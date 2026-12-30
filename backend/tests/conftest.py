"""Shared pytest fixtures, fake Spotify client, and ASGI test client."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from hitster.domain.models import TrackCard
from hitster.domain.types import SpotifyDeviceId, SpotifyPlaylistId, SpotifyUri
from hitster.main import create_app
from hitster.settings import BACKEND_ROOT, AppSettings
from hitster.spotify.models import (
    SpotifyPlaylistSummary,
    SpotifyTokenPayload,
    SpotifyUserProfile,
)


class FakeSpotifyClient:
    """Deterministic in-memory Spotify client implementing `SpotifyClientProtocol`."""

    def __init__(self, track_count: int = 30) -> None:
        self.tracks: list[TrackCard] = [
            TrackCard(
                spotify_id=f"trk_{idx:03d}",
                uri=f"spotify:track:trk_{idx:03d}",
                title=f"Hit Song {idx}",
                artist=f"Artist {idx}",
                release_year=1975 + idx,
                duration_ms=210_000,
            )
            for idx in range(track_count)
        ]
        self.play_calls: list[tuple[str, str, int]] = []
        self.pause_calls: list[str | None] = []
        self.is_premium: bool = True

    def build_authorize_url(self, state: str) -> str:
        return f"https://accounts.spotify.com/authorize?state={state}"

    async def exchange_code_for_tokens(self, code: str) -> SpotifyTokenPayload:
        return SpotifyTokenPayload(
            access_token=f"access_{code}",
            refresh_token=f"refresh_{code}",
            expires_in=3600,
        )

    async def refresh_access_token(self, refresh_token: str) -> SpotifyTokenPayload:
        return SpotifyTokenPayload(
            access_token="refreshed_access_token",
            refresh_token=refresh_token,
            expires_in=3600,
        )

    async def get_current_user_profile(self, access_token: str) -> SpotifyUserProfile:
        return SpotifyUserProfile(
            user_id="host_user",
            display_name="DJ Host",
            product="premium" if self.is_premium else "free",
        )

    async def get_user_playlists(self, access_token: str) -> list[SpotifyPlaylistSummary]:
        return [
            SpotifyPlaylistSummary(
                playlist_id="37i9dQZF1DX4UtSsGT1Sbe",
                name="Moja imprezowa lista",
                description="Testowa playlista",
                owner_name="DJ Host",
                reported_total_tracks=len(self.tracks),
            )
        ]

    async def get_playlist_with_tracks(
        self,
        access_token: str,
        playlist_id: SpotifyPlaylistId,
    ) -> tuple[SpotifyPlaylistSummary, list[TrackCard]]:
        summary = SpotifyPlaylistSummary(
            playlist_id=playlist_id,
            name="Test Hits Playlist",
            description="Test playlist description",
            owner_name="Spotify",
            reported_total_tracks=len(self.tracks),
        )
        return summary, list(self.tracks)

    async def start_track_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId,
        track_uri: SpotifyUri,
        position_ms: int,
    ) -> None:
        self.play_calls.append((device_id, track_uri, position_ms))

    async def pause_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId | None = None,
    ) -> None:
        self.pause_calls.append(device_id)

    async def find_playable_track_uri(
        self,
        access_token: str,
        *,
        title: str,
        artist: str,
    ) -> SpotifyUri | None:
        return None


@pytest.fixture
def fake_spotify() -> FakeSpotifyClient:
    return FakeSpotifyClient(track_count=35)


@pytest.fixture
def test_settings(tmp_path: Path) -> AppSettings:
    return AppSettings(
        spotify_client_id="test_client_id",
        spotify_client_secret="test_client_secret",
        spotify_redirect_uri="http://127.0.0.1:8000/api/auth/callback",
        frontend_base_url="http://127.0.0.1:8000",
        database_path=tmp_path / "hitster_test.db",
        curated_playlists_path=BACKEND_ROOT / "config" / "curated_playlists.json",
        frontend_dist_path=tmp_path / "nonexistent_dist",
        snippet_duration_seconds=5,
    )


@pytest.fixture
async def api_client(
    test_settings: AppSettings,
    fake_spotify: FakeSpotifyClient,
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings=test_settings, spotify_client_override=fake_spotify)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://127.0.0.1:8000",
        ) as client:
            yield client


@pytest.fixture
async def authenticated_client(api_client: httpx.AsyncClient) -> httpx.AsyncClient:
    login_res = await api_client.get("/api/auth/login", follow_redirects=False)
    location = login_res.headers["location"]
    state = location.split("state=")[1]
    cb_res = await api_client.get(
        "/api/auth/callback",
        params={"code": "valid_code", "state": state},
        follow_redirects=False,
    )
    assert cb_res.status_code == 302
    return api_client
