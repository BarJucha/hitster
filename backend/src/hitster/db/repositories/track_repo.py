"""Repositories for track metadata cache and global played-track history (LRU)."""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hitster.db.models import PlayedTrackHistoryModel, TrackModel
from hitster.domain.models import TrackCard
from hitster.domain.types import GameId, SpotifyTrackId


class TrackRepository:
    """Manages cached track metadata in SQLite."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_many(self, tracks: Sequence[TrackCard]) -> None:
        if not tracks:
            return

        track_ids = [t.spotify_id for t in tracks]
        result = await self._session.execute(
            select(TrackModel).where(TrackModel.spotify_id.in_(track_ids))
        )
        existing_by_id = {row.spotify_id: row for row in result.scalars().all()}

        for card in tracks:
            existing = existing_by_id.get(card.spotify_id)
            if existing is None:
                self._session.add(
                    TrackModel(
                        spotify_id=card.spotify_id,
                        uri=card.uri,
                        title=card.title,
                        artist=card.artist,
                        release_year=card.release_year,
                        corrected_year=card.corrected_year,
                        duration_ms=card.duration_ms,
                    )
                )
            else:
                existing.uri = card.uri
                existing.title = card.title
                existing.artist = card.artist
                existing.release_year = card.release_year
                existing.duration_ms = card.duration_ms

        await self._session.commit()

    async def get_by_id(self, spotify_id: SpotifyTrackId) -> TrackModel | None:
        result = await self._session.execute(
            select(TrackModel).where(TrackModel.spotify_id == spotify_id)
        )
        return result.scalar_one_or_none()


class HistoryRepository:
    """Manages global track play history and builds anti-repeat LRU game decks."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def mark_played(
        self,
        track_ids: Sequence[SpotifyTrackId],
        *,
        game_id: GameId,
    ) -> None:
        """Record tracks as played/seen (starting cards, drawn, skipped, or bought)."""
        unique_ids = list(dict.fromkeys(track_ids))
        if not unique_ids:
            return

        now = datetime.now(UTC)
        result = await self._session.execute(
            select(PlayedTrackHistoryModel).where(
                PlayedTrackHistoryModel.track_spotify_id.in_(unique_ids)
            )
        )
        existing_by_id = {row.track_spotify_id: row for row in result.scalars().all()}

        for track_id in unique_ids:
            existing = existing_by_id.get(track_id)
            if existing is None:
                self._session.add(
                    PlayedTrackHistoryModel(
                        track_spotify_id=track_id,
                        last_played_at=now,
                        times_played=1,
                        last_game_id=game_id,
                    )
                )
            else:
                existing.last_played_at = now
                existing.times_played += 1
                existing.last_game_id = game_id

    async def get_played_map(
        self,
        candidate_ids: Sequence[SpotifyTrackId] | None = None,
    ) -> dict[SpotifyTrackId, datetime]:
        """Return mapping of track_spotify_id -> last_played_at."""
        stmt = select(PlayedTrackHistoryModel)
        if candidate_ids is not None:
            if not candidate_ids:
                return {}
            stmt = stmt.where(PlayedTrackHistoryModel.track_spotify_id.in_(candidate_ids))

        result = await self._session.execute(stmt)
        return {row.track_spotify_id: row.last_played_at for row in result.scalars().all()}

    async def count_total_played(self) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(PlayedTrackHistoryModel)
        )
        return int(result.scalar_one())

    async def get_last_played_timestamp(self) -> datetime | None:
        result = await self._session.execute(
            select(func.max(PlayedTrackHistoryModel.last_played_at))
        )
        return result.scalar_one_or_none()

    async def clear_all(self) -> int:
        count = await self.count_total_played()
        await self._session.execute(delete(PlayedTrackHistoryModel))
        await self._session.commit()
        return count

    async def order_tracks_for_deck(
        self,
        tracks: Sequence[TrackCard],
        *,
        rng: random.Random | None = None,
    ) -> tuple[list[TrackCard], int]:
        """Order playlist tracks so unplayed tracks come first (shuffled),
        followed by previously played tracks ordered from oldest played to newest (LRU).

        Returns `(ordered_tracks, fresh_count)`.
        """
        randomizer = rng if rng is not None else random.Random()
        deduplicated = list({t.spotify_id: t for t in tracks}.values())
        played_map = await self.get_played_map([t.spotify_id for t in deduplicated])

        fresh_tracks = [t for t in deduplicated if t.spotify_id not in played_map]
        played_tracks = [t for t in deduplicated if t.spotify_id in played_map]

        randomizer.shuffle(fresh_tracks)
        # Shuffle before stable sort so ties on timestamp are broken randomly
        randomizer.shuffle(played_tracks)
        played_tracks.sort(key=lambda t: played_map[t.spotify_id])

        return fresh_tracks + played_tracks, len(fresh_tracks)
