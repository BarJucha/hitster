"""Repository for storing and retrieving the host's Spotify OAuth session."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from hitster.db.models import OAuthSessionModel


class OAuthRepository:
    """Data-access layer for Spotify OAuth tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_current(self) -> OAuthSessionModel | None:
        result = await self._session.execute(
            select(OAuthSessionModel).where(OAuthSessionModel.id == 1)
        )
        return result.scalar_one_or_none()

    async def save_session(
        self,
        *,
        access_token: str,
        refresh_token: str,
        expires_at: datetime,
        spotify_user_id: str,
        display_name: str,
        is_premium: bool,
    ) -> OAuthSessionModel:
        existing = await self.get_current()
        if existing is None:
            record = OAuthSessionModel(
                id=1,
                access_token=access_token,
                refresh_token=refresh_token,
                expires_at=expires_at,
                spotify_user_id=spotify_user_id,
                display_name=display_name,
                is_premium=is_premium,
            )
            self._session.add(record)
        else:
            existing.access_token = access_token
            existing.refresh_token = refresh_token
            existing.expires_at = expires_at
            existing.spotify_user_id = spotify_user_id
            existing.display_name = display_name
            existing.is_premium = is_premium
            record = existing

        await self._session.commit()
        return record

    async def clear(self) -> None:
        await self._session.execute(delete(OAuthSessionModel))
        await self._session.commit()
