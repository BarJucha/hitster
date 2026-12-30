"""Repository for loading and persisting full Game aggregates without N+1 queries."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from hitster.db.models import (
    GameDeckItemModel,
    GameModel,
    PlayerModel,
    PlayerTimelineCardModel,
    TurnModel,
)
from hitster.domain.enums import GameStatus
from hitster.domain.types import GameId


class GameRepository:
    """Data-access repository for games, players, timelines, decks, and turns."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _base_eager_query(self):  # type: ignore[no-untyped-def]
        return select(GameModel).options(
            selectinload(GameModel.players)
            .selectinload(PlayerModel.timeline_cards)
            .selectinload(PlayerTimelineCardModel.track),
            selectinload(GameModel.deck_items).selectinload(GameDeckItemModel.track),
            selectinload(GameModel.turns).selectinload(TurnModel.track),
            selectinload(GameModel.turns).selectinload(TurnModel.challenges),
        )

    async def get_by_id(self, game_id: GameId) -> GameModel | None:
        stmt = self._base_eager_query().where(GameModel.id == game_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_active(self) -> GameModel | None:
        """Return the most recently created unfinished game for session resumption."""
        stmt = (
            self._base_eager_query()
            .where(GameModel.status == GameStatus.IN_PROGRESS.value)
            .order_by(GameModel.created_at.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def add(self, game: GameModel) -> None:
        self._session.add(game)

    async def commit(self) -> None:
        await self._session.commit()
