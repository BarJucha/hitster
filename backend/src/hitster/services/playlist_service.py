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

        parsed_entries: list[tuple[dict[str, object], tuple[TrackCard, ...]]] = []
        tracks_by_id: dict[str, tuple[TrackCard, ...]] = {}
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            playlist_id = entry.get("id")
            name = entry.get("name")
            if not isinstance(playlist_id, str) or not isinstance(name, str):
                continue
            local_tracks = self._parse_local_tracks(entry.get("tracks"))
            parsed_entries.append((entry, local_tracks))
            tracks_by_id[playlist_id] = local_tracks

        specs: list[CuratedPlaylistSpec] = []
        for entry, own_tracks in parsed_entries:
            playlist_id = str(entry["id"])
            name = str(entry["name"])
            combine_ids = entry.get("combine_ids")
            if isinstance(combine_ids, list) and combine_ids:
                merged: list[TrackCard] = []
                seen_ids: set[str] = set()
                for src_id in combine_ids:
                    if not isinstance(src_id, str):
                        continue
                    for card in tracks_by_id.get(src_id, ()):
                        if card.spotify_id not in seen_ids:
                            seen_ids.add(card.spotify_id)
                            merged.append(card)
                for card in own_tracks:
                    if card.spotify_id not in seen_ids:
                        seen_ids.add(card.spotify_id)
                        merged.append(card)
                effective_tracks = tuple(merged)
            else:
                effective_tracks = own_tracks

            specs.append(
                CuratedPlaylistSpec(
                    playlist_id=playlist_id,
                    name=name,
                    category=str(entry.get("category") or "Ogólne"),
                    description=str(entry.get("description") or ""),
                    local_tracks=effective_tracks,
                )
            )
        return specs

    @staticmethod
    def _parse_local_tracks(raw_tracks: object) -> tuple[TrackCard, ...]:
        if not isinstance(raw_tracks, list):
            return ()

        cards: list[TrackCard] = []
        seen_ids: set[str] = set()
        for item in raw_tracks:
            if not isinstance(item, dict):
                continue
            spotify_id = item.get("spotify_id")
            title = item.get("title")
            artist = item.get("artist")
            year = item.get("year")
            if (
                not isinstance(spotify_id, str)
                or not spotify_id.strip()
                or not isinstance(title, str)
                or not title.strip()
                or not isinstance(artist, str)
                or not artist.strip()
                or not isinstance(year, int)
            ):
                continue

            cleaned_id = spotify_id.strip()
            if cleaned_id in seen_ids:
                continue
            seen_ids.add(cleaned_id)

            raw_uri = item.get("uri")
            uri = (
                raw_uri.strip()
                if isinstance(raw_uri, str) and raw_uri.strip().startswith("spotify:track:")
                else f"spotify:track:{cleaned_id}"
            )
            raw_duration = item.get("duration_ms")
            duration_ms = (
                raw_duration
                if isinstance(raw_duration, int) and raw_duration > 0
                else 210_000
            )
            cards.append(
                TrackCard(
                    spotify_id=cleaned_id,
                    uri=uri,
                    title=title.strip(),
                    artist=artist.strip(),
                    release_year=year,
                    duration_ms=duration_ms,
                )
            )
        return tuple(cards)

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
        """Resolve local curated playlist OR Spotify URL/ID, cache in SQLite, count fresh tracks."""
        cleaned_ref = raw_playlist_ref.strip()
        curated_by_id = {c.playlist_id: c for c in self.list_curated_playlists()}
        local_match = curated_by_id.get(cleaned_ref)

        if local_match is not None and local_match.is_local:
            tracks = list(local_match.local_tracks)
            await self._track_repo.upsert_many(tracks)
            played_map = await self._history_repo.get_played_map([t.spotify_id for t in tracks])
            fresh_count = sum(1 for t in tracks if t.spotify_id not in played_map)
            return PlaylistInspectionResult(
                playlist_id=local_match.playlist_id,
                name=local_match.name,
                description=local_match.description,
                owner_name="Hitster (lokalna)",
                playable_tracks=len(tracks),
                fresh_tracks=fresh_count,
                tracks=tracks,
            )

        playlist_id = extract_playlist_id(cleaned_ref)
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
