"""Async client for Spotify Accounts (OAuth 2.0) and Spotify Web API."""

from __future__ import annotations

from typing import Any, Protocol
from urllib.parse import urlencode

import httpx

from hitster.domain.exceptions import SpotifyApiError, SpotifyAuthError
from hitster.domain.models import TrackCard
from hitster.domain.types import SpotifyDeviceId, SpotifyPlaylistId, SpotifyUri
from hitster.settings import AppSettings
from hitster.spotify.models import (
    SpotifyPlaylistSummary,
    SpotifyTokenPayload,
    SpotifyUserProfile,
)
from hitster.spotify.parser import parse_spotify_track_item

SPOTIFY_AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE_URL = "https://api.spotify.com/v1"

SPOTIFY_REQUIRED_SCOPES: tuple[str, ...] = (
    "streaming",
    "user-read-email",
    "user-read-private",
    "user-modify-playback-state",
    "user-read-playback-state",
    "playlist-read-private",
    "playlist-read-collaborative",
)

_MAX_PLAYLIST_TRACKS_FETCH = 500


class SpotifyClientProtocol(Protocol):
    """Structural interface for Spotify API operations, simplifying testing and mocking."""

    def build_authorize_url(self, state: str) -> str: ...

    async def exchange_code_for_tokens(self, code: str) -> SpotifyTokenPayload: ...

    async def refresh_access_token(self, refresh_token: str) -> SpotifyTokenPayload: ...

    async def get_current_user_profile(self, access_token: str) -> SpotifyUserProfile: ...

    async def get_user_playlists(self, access_token: str) -> list[SpotifyPlaylistSummary]: ...

    async def get_playlist_with_tracks(
        self,
        access_token: str,
        playlist_id: SpotifyPlaylistId,
    ) -> tuple[SpotifyPlaylistSummary, list[TrackCard]]: ...

    async def start_track_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId,
        track_uri: SpotifyUri,
        position_ms: int,
    ) -> None: ...

    async def pause_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId | None = None,
    ) -> None: ...


class SpotifyApiClient:
    """Production async HTTP client talking to Spotify Accounts and Web API."""

    def __init__(self, settings: AppSettings, http_client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http_client

    def build_authorize_url(self, state: str) -> str:
        self._ensure_credentials_configured()
        params = {
            "client_id": self._settings.spotify_client_id,
            "response_type": "code",
            "redirect_uri": self._settings.spotify_redirect_uri,
            "scope": " ".join(SPOTIFY_REQUIRED_SCOPES),
            "state": state,
            "show_dialog": "false",
        }
        return f"{SPOTIFY_AUTHORIZE_URL}?{urlencode(params)}"

    async def exchange_code_for_tokens(self, code: str) -> SpotifyTokenPayload:
        self._ensure_credentials_configured()
        response = await self._http.post(
            SPOTIFY_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._settings.spotify_redirect_uri,
            },
            auth=(self._settings.spotify_client_id, self._settings.spotify_client_secret),
        )
        if response.status_code >= 400:
            raise SpotifyAuthError(
                "Wymiana kodu autoryzacyjnego Spotify nie powiodła się "
                f"(HTTP {response.status_code})."
            )
        payload = response.json()
        return SpotifyTokenPayload(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token"),
            expires_in=int(payload.get("expires_in", 3600)),
        )

    async def refresh_access_token(self, refresh_token: str) -> SpotifyTokenPayload:
        self._ensure_credentials_configured()
        response = await self._http.post(
            SPOTIFY_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            auth=(self._settings.spotify_client_id, self._settings.spotify_client_secret),
        )
        if response.status_code >= 400:
            raise SpotifyAuthError(
                "Sesja Spotify wygasła lub została cofnięta — zaloguj się ponownie."
            )
        payload = response.json()
        return SpotifyTokenPayload(
            access_token=str(payload["access_token"]),
            refresh_token=payload.get("refresh_token"),
            expires_in=int(payload.get("expires_in", 3600)),
        )

    async def get_current_user_profile(self, access_token: str) -> SpotifyUserProfile:
        data = await self._get_json("/me", access_token=access_token)
        return SpotifyUserProfile(
            user_id=str(data.get("id", "")),
            display_name=str(data.get("display_name") or data.get("id") or "Spotify User"),
            product=str(data.get("product") or "free"),
        )

    async def get_user_playlists(self, access_token: str) -> list[SpotifyPlaylistSummary]:
        playlists: list[SpotifyPlaylistSummary] = []
        offset = 0
        limit = 50

        while offset < 200:
            data = await self._get_json(
                "/me/playlists",
                access_token=access_token,
                params={"limit": limit, "offset": offset},
            )
            items = data.get("items")
            if not isinstance(items, list) or not items:
                break

            for entry in items:
                if not isinstance(entry, dict):
                    continue
                playlist_id = entry.get("id")
                name = entry.get("name")
                if not isinstance(playlist_id, str) or not isinstance(name, str):
                    continue
                owner = entry.get("owner")
                owner_name = (
                    str(owner.get("display_name") or owner.get("id") or "")
                    if isinstance(owner, dict)
                    else ""
                )
                tracks_meta = entry.get("tracks")
                total_tracks = (
                    int(tracks_meta.get("total", 0)) if isinstance(tracks_meta, dict) else 0
                )
                playlists.append(
                    SpotifyPlaylistSummary(
                        playlist_id=playlist_id,
                        name=name,
                        description=str(entry.get("description") or ""),
                        owner_name=owner_name,
                        reported_total_tracks=total_tracks,
                    )
                )

            if data.get("next") is None:
                break
            offset += limit

        return playlists

    async def get_playlist_with_tracks(
        self,
        access_token: str,
        playlist_id: SpotifyPlaylistId,
    ) -> tuple[SpotifyPlaylistSummary, list[TrackCard]]:
        meta = await self._get_json(
            f"/playlists/{playlist_id}",
            access_token=access_token,
            params={
                "fields": "id,name,description,owner(display_name,id),tracks(total)",
                "market": "from_token",
            },
        )
        owner = meta.get("owner")
        owner_name = (
            str(owner.get("display_name") or owner.get("id") or "")
            if isinstance(owner, dict)
            else ""
        )
        tracks_meta = meta.get("tracks")
        reported_total = (
            int(tracks_meta.get("total", 0)) if isinstance(tracks_meta, dict) else 0
        )
        summary = SpotifyPlaylistSummary(
            playlist_id=str(meta.get("id") or playlist_id),
            name=str(meta.get("name") or "Playlista Spotify"),
            description=str(meta.get("description") or ""),
            owner_name=owner_name,
            reported_total_tracks=reported_total,
        )

        tracks: list[TrackCard] = []
        seen_ids: set[str] = set()
        offset = 0
        limit = 100
        track_fields = (
            "items(is_local,track(id,uri,name,type,is_local,is_playable,"
            "duration_ms,artists(name),album(release_date))),next"
        )

        while offset < _MAX_PLAYLIST_TRACKS_FETCH:
            page = await self._get_json(
                f"/playlists/{playlist_id}/tracks",
                access_token=access_token,
                params={
                    "limit": limit,
                    "offset": offset,
                    "market": "from_token",
                    "fields": track_fields,
                },
            )
            items = page.get("items")
            if not isinstance(items, list) or not items:
                break

            for raw_item in items:
                if not isinstance(raw_item, dict):
                    continue
                parsed = parse_spotify_track_item(raw_item)
                if parsed is not None and parsed.spotify_id not in seen_ids:
                    seen_ids.add(parsed.spotify_id)
                    tracks.append(parsed)

            if page.get("next") is None:
                break
            offset += limit

        return summary, tracks

    async def start_track_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId,
        track_uri: SpotifyUri,
        position_ms: int,
    ) -> None:
        response = await self._http.put(
            f"{SPOTIFY_API_BASE_URL}/me/player/play",
            params={"device_id": device_id},
            headers=self._bearer_headers(access_token),
            json={
                "uris": [track_uri],
                "position_ms": position_ms,
            },
        )
        if response.status_code == 401:
            raise SpotifyAuthError("Token dostępu Spotify wygasł.")
        if response.status_code == 404:
            raise SpotifyApiError(
                "Odtwarzacz w przeglądarce nie jest jeszcze aktywny w Spotify. "
                "Odśwież odtwarzacz lub poczekaj chwilę na połączenie SDK."
            )
        if response.status_code >= 400:
            raise SpotifyApiError(
                f"Spotify odmówiło uruchomienia odtwarzania (HTTP {response.status_code})."
            )

    async def pause_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId | None = None,
    ) -> None:
        params: dict[str, str] = {}
        if device_id:
            params["device_id"] = device_id
        response = await self._http.put(
            f"{SPOTIFY_API_BASE_URL}/me/player/pause",
            params=params,
            headers=self._bearer_headers(access_token),
        )
        # 204/200 = paused; 403/404 when already paused or inactive device is benign on cleanup
        if response.status_code in (200, 202, 204, 403, 404):
            return
        if response.status_code == 401:
            raise SpotifyAuthError("Token dostępu Spotify wygasł.")
        if response.status_code >= 400:
            raise SpotifyApiError(
                f"Nie udało się zatrzymać odtwarzania Spotify (HTTP {response.status_code})."
            )

    async def _get_json(
        self,
        path: str,
        *,
        access_token: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = await self._http.get(
            f"{SPOTIFY_API_BASE_URL}{path}",
            params=params,
            headers=self._bearer_headers(access_token),
        )
        if response.status_code == 401:
            raise SpotifyAuthError("Token dostępu Spotify wygasł.")
        if response.status_code == 404:
            raise SpotifyApiError("Nie znaleziono żądanej playlisty lub zasobu w Spotify.")
        if response.status_code >= 400:
            raise SpotifyApiError(
                f"Błąd komunikacji ze Spotify Web API (HTTP {response.status_code})."
            )
        data = response.json()
        if not isinstance(data, dict):
            raise SpotifyApiError("Nieoczekiwany format odpowiedzi ze Spotify Web API.")
        return data

    @staticmethod
    def _bearer_headers(access_token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token}"}

    def _ensure_credentials_configured(self) -> None:
        if not self._settings.is_spotify_configured:
            raise SpotifyAuthError(
                "Brak konfiguracji SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET w pliku .env."
            )
