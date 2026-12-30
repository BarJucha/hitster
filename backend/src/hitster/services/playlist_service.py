"""Service for loading curated playlists, user playlists, and caching track metadata."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from hitster.db.repositories.track_repo import HistoryRepository, TrackRepository
from hitster.domain.exceptions import DomainValidationError, ResourceNotFoundError
from hitster.domain.models import TrackCard
from hitster.domain.types import SpotifyPlaylistId
from hitster.services.auth_service import AuthService
from hitster.spotify.client import SpotifyClientProtocol
from hitster.spotify.models import CuratedPlaylistSpec, SpotifyPlaylistSummary
from hitster.spotify.parser import extract_playlist_id


@dataclass(slots=True, frozen=True)
class PlaylistInspectionResult:
    """Validated playlist details together with playable and fresh (unplayed) track counts."""

    playlist_id: SpotifyPlaylistId
    name: str
    description: str
    owner_name: str
    playable_tracks: int
    fresh_tracks: int
    tracks: list[TrackCard]


class PlaylistService:
    """Loads built-in curated playlists and fetches/caches playlists from Spotify."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        auth_service: AuthService,
        spotify_client: SpotifyClientProtocol,
        curated_playlists_path: Path,
    ) -> None:
        self._track_repo = TrackRepository(session)
        self._history_repo = HistoryRepository(session)
        self._auth = auth_service
        self._spotify = spotify_client
        self._curated_path = curated_playlists_path

    def list_curated_playlists(self) -> list[CuratedPlaylistSpec]:
        """Read built-in curated playlists from configuration JSON."""
        if not self._curated_path.exists():
            return []

        raw_text = self._curated_path.read_text(encoding="utf-8")
        raw_items = json.loads(raw_text)
        if not isinstance(raw_items, list):
            return []

        specs: list[CuratedPlaylistSpec] = []
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            playlist_id = entry.get("id")
            name = entry.get("name")
            if not isinstance(playlist_id, str) or not isinstance(name, str):
                continue
            specs.append(
                CuratedPlaylistSpec(
                    playlist_id=playlist_id,
                    name=name,
                    category=str(entry.get("category") or "Ogólne"),
                    description=str(entry.get("description") or ""),
                )
            )
        return specs

    async def list_user_playlists(self) -> list[SpotifyPlaylistSummary]:
        """Fetch playlists from the authenticated Spotify account, prioritizing owned ones."""
        token = await self._auth.get_valid_access_token()
        status = await self._auth.get_status()
        playlists = await self._spotify.get_user_playlists(token)

        if status.display_name or status.spotify_user_id:
            owned_labels = {
                v.casefold()
                for v in (status.display_name, status.spotify_user_id)
                if v
            }
            playlists.sort(key=lambda pl: pl.owner_name.casefold() not in owned_labels)

        return playlists

    async def inspect_and_cache_playlist(
        self,
        raw_playlist_ref: str,
    ) -> PlaylistInspectionResult:
        """Resolve playlist URL/ID, fetch playable tracks, cache in SQLite, and count fresh ones."""
        playlist_id = extract_playlist_id(raw_playlist_ref)
        token = await self._auth.get_valid_access_token()
        summary, tracks = await self._spotify.get_playlist_with_tracks(token, playlist_id)

        if not tracks:
            raise DomainValidationError(
                f"Playlista '{summary.name}' nie zawiera odtwarzalnych utworów z rokiem wydania."
            )

        await self._track_repo.upsert_many(tracks)
        played_map = await self._history_repo.get_played_map([t.spotify_id for t in tracks])
        fresh_count = sum(1 for t in tracks if t.spotify_id not in played_map)

        # Prefer curated Polish name/description when matching a built-in curated ID
        curated_by_id = {c.playlist_id: c for c in self.list_curated_playlists()}
        curated_match = curated_by_id.get(summary.playlist_id)
        effective_name = curated_match.name if curated_match is not None else summary.name
        effective_desc = (
            curated_match.description if curated_match is not None else summary.description
        )

        return PlaylistInspectionResult(
            playlist_id=summary.playlist_id,
            name=effective_name,
            description=effective_desc,
            owner_name=summary.owner_name,
            playable_tracks=len(tracks),
            fresh_tracks=fresh_count,
            tracks=tracks,
        )

    def get_curated_by_id(self, playlist_id: SpotifyPlaylistId) -> CuratedPlaylistSpec:
        for spec in self.list_curated_playlists():
            if spec.playlist_id == playlist_id:
                return spec
        raise ResourceNotFoundError(f"Nie znaleziono wbudowanej playlisty '{playlist_id}'.")
