"""Async client for Spotify Accounts (OAuth 2.0) and Spotify Web API."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx

from hitster.domain.exceptions import (
    SpotifyApiError,
    SpotifyAuthError,
    SpotifyTrackUnplayableError,
)
from hitster.domain.models import TrackCard
from hitster.domain.types import SpotifyDeviceId, SpotifyPlaylistId, SpotifyUri
from hitster.settings import AppSettings
from hitster.spotify.models import (
    SpotifyPlaylistSummary,
    SpotifyTokenPayload,
    SpotifyUserProfile,
)
from hitster.spotify.parser import parse_spotify_track_item

logger = logging.getLogger(__name__)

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

    async def find_playable_track_uri(
        self,
        access_token: str,
        *,
        title: str,
        artist: str,
    ) -> SpotifyUri | None: ...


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
        raw_product = data.get("product")
        product = (
            str(raw_product).strip()
            if isinstance(raw_product, str) and raw_product.strip()
            else None
        )
        return SpotifyUserProfile(
            user_id=str(data.get("id", "")),
            display_name=str(data.get("display_name") or data.get("id") or "Spotify User"),
            product=product,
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
                tracks_meta = entry.get("items") or entry.get("tracks")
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
            params={"market": "from_token"},
        )
        owner = meta.get("owner")
        owner_name = (
            str(owner.get("display_name") or owner.get("id") or "")
            if isinstance(owner, dict)
            else ""
        )
        tracks_page = meta.get("items") or meta.get("tracks")
        reported_total = (
            int(tracks_page.get("total", 0)) if isinstance(tracks_page, dict) else 0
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

        def _collect_items(page_obj: dict[str, Any]) -> None:
            raw_items = page_obj.get("items")
            if not isinstance(raw_items, list):
                return
            for raw_item in raw_items:
                if not isinstance(raw_item, dict):
                    continue
                parsed = parse_spotify_track_item(raw_item)
                if parsed is not None and parsed.spotify_id not in seen_ids:
                    seen_ids.add(parsed.spotify_id)
                    tracks.append(parsed)

        next_url: str | None = None
        if isinstance(tracks_page, dict) and isinstance(tracks_page.get("items"), list):
            _collect_items(tracks_page)
            raw_next = tracks_page.get("next")
            next_url = raw_next if isinstance(raw_next, str) else None
        else:
            # Fallback if GET /playlists/{id} did not embed items inline
            try:
                first_page = await self._get_json(
                    f"/playlists/{playlist_id}/items",
                    access_token=access_token,
                    params={"limit": 100, "offset": 0, "market": "from_token"},
                )
            except SpotifyApiError:
                first_page = await self._get_json(
                    f"/playlists/{playlist_id}/tracks",
                    access_token=access_token,
                    params={"limit": 100, "offset": 0, "market": "from_token"},
                )
            _collect_items(first_page)
            raw_next = first_page.get("next")
            next_url = raw_next if isinstance(raw_next, str) else None

        while next_url and len(tracks) < _MAX_PLAYLIST_TRACKS_FETCH:
            if not next_url.startswith(SPOTIFY_API_BASE_URL):
                break
            page = await self._get_json_absolute(next_url, access_token=access_token)
            _collect_items(page)
            raw_next = page.get("next")
            next_url = raw_next if isinstance(raw_next, str) else None

        return summary, tracks

    async def start_track_playback(
        self,
        access_token: str,
        *,
        device_id: SpotifyDeviceId,
        track_uri: SpotifyUri,
        position_ms: int,
    ) -> None:
        headers = self._bearer_headers(access_token)
        play_payload = {"uris": [track_uri], "position_ms": position_ms}

        response = await self._http.put(
            f"{SPOTIFY_API_BASE_URL}/me/player/play",
            params={"device_id": device_id},
            headers=headers,
            json=play_payload,
        )

        # If Spotify rejected playback because the browser SDK device wasn't active yet,
        # transfer playback to `device_id` and retry once.
        if response.status_code in (403, 404):
            logger.warning(
                "Spotify play returned HTTP %s (%s) for %s — transferring device and retrying",
                response.status_code,
                response.text[:300],
                track_uri,
            )
            await self._http.put(
                f"{SPOTIFY_API_BASE_URL}/me/player",
                headers=headers,
                json={"device_ids": [device_id], "play": False},
            )
            await asyncio.sleep(0.25)
            response = await self._http.put(
                f"{SPOTIFY_API_BASE_URL}/me/player/play",
                params={"device_id": device_id},
                headers=headers,
                json=play_payload,
            )

        if response.status_code == 401:
            raise SpotifyAuthError("Token dostępu Spotify wygasł.")
        if response.status_code == 404:
            detail = self._extract_spotify_error_detail(response)
            raise SpotifyApiError(
                "Odtwarzacz w przeglądarce nie jest aktywny w Spotify "
                f"(HTTP 404{detail}). Odśwież stronę i spróbuj ponownie."
            )
        if response.status_code >= 400:
            logger.warning(
                "Spotify play failed with HTTP %s for %s: %s",
                response.status_code,
                track_uri,
                response.text[:300],
            )
            detail = self._extract_spotify_error_detail(response)
            if response.status_code == 403 and "Restriction violated" in response.text:
                raise SpotifyTrackUnplayableError(
                    f"Utwór {track_uri} jest niedostępny do odtworzenia w Twoim regionie "
                    f"(HTTP 403{detail})."
                )
            raise SpotifyApiError(
                f"Spotify odmówiło uruchomienia odtwarzania (HTTP {response.status_code}{detail})."
            )

    @staticmethod
    def _extract_spotify_error_detail(response: httpx.Response) -> str:
        try:
            body = response.json()
            err = body.get("error") if isinstance(body, dict) else None
            if isinstance(err, dict):
                parts = [
                    str(err[k])
                    for k in ("reason", "message")
                    if err.get(k)
                ]
                if parts:
                    return f": {' — '.join(parts)}"
        except Exception:
            pass
        return ""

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

    async def find_playable_track_uri(
        self,
        access_token: str,
        *,
        title: str,
        artist: str,
    ) -> SpotifyUri | None:
        """Look up a region-playable Spotify track URI in the user's market via /v1/search."""
        primary_artist = artist.split(",")[0].strip()
        query = f'track:"{title}" artist:"{primary_artist}"'
        try:
            data = await self._get_json(
                "/search",
                access_token=access_token,
                params={
                    "q": query,
                    "type": "track",
                    "market": "from_token",
                    "limit": 5,
                },
            )
        except SpotifyApiError:
            return None

        tracks_block = data.get("tracks")
        items = tracks_block.get("items") if isinstance(tracks_block, dict) else None
        if not isinstance(items, list):
            return None

        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("is_playable") is False:
                continue
            uri = item.get("uri")
            if isinstance(uri, str) and uri.startswith("spotify:track:"):
                return uri
        return None

    async def _get_json(
        self,
        path: str,
        *,
        access_token: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return await self._get_json_absolute(
            f"{SPOTIFY_API_BASE_URL}{path}",
            access_token=access_token,
            params=params,
        )

    async def _get_json_absolute(
        self,
        url: str,
        *,
        access_token: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = await self._http.get(
            url,
            params=params,
            headers=self._bearer_headers(access_token),
        )
        if response.status_code >= 400:
            logger.warning(
                "Spotify GET %s failed with HTTP %s: %s",
                url,
                response.status_code,
                response.text[:300],
            )
        if response.status_code == 401:
            raise SpotifyAuthError("Token dostępu Spotify wygasł.")
        if response.status_code == 403:
            raise SpotifyApiError(
                "Spotify zablokowało dostęp do tej playlisty (HTTP 403). "
                "W trybie Development Mode Spotify pozwala czytać wyłącznie playlisty, "
                "których jesteś właścicielem lub współautorem."
            )
        if response.status_code == 404:
            raise SpotifyApiError(
                f"Spotify zwróciło HTTP 404 dla {url.removeprefix(SPOTIFY_API_BASE_URL)} — "
                "playlista nie istnieje lub jest playlistą redakcyjną niedostępną w Dev Mode."
            )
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
