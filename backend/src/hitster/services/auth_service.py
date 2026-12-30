"""Service handling Spotify OAuth 2.0 lifecycle and automatic token refreshing."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from hitster.db.repositories.auth_repo import OAuthRepository
from hitster.domain.exceptions import SpotifyAuthError, SpotifyPremiumRequiredError
from hitster.settings import AppSettings
from hitster.spotify.client import SpotifyClientProtocol
from hitster.spotify.oauth_state import OAuthStateStore

_TOKEN_EXPIRY_SAFETY_BUFFER = timedelta(seconds=60)


@dataclass(slots=True, frozen=True)
class AuthStatusView:
    """Current Spotify connection state exposed to the frontend."""

    spotify_configured: bool
    authenticated: bool
    display_name: str | None
    spotify_user_id: str | None
    is_premium: bool


class AuthService:
    """Coordinates OAuth login, callback verification, token storage, and refresh."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: AppSettings,
        spotify_client: SpotifyClientProtocol,
        state_store: OAuthStateStore,
        refresh_lock: asyncio.Lock,
    ) -> None:
        self._repo = OAuthRepository(session)
        self._settings = settings
        self._spotify = spotify_client
        self._state_store = state_store
        self._refresh_lock = refresh_lock

    def create_login_redirect_url(self) -> str:
        state = self._state_store.issue_state()
        return self._spotify.build_authorize_url(state)

    async def handle_oauth_callback(self, *, code: str | None, state: str | None) -> None:
        if not self._state_store.consume_state(state):
            raise SpotifyAuthError("Nieprawidłowy lub wygasły parametr bezpieczeństwa OAuth state.")
        if not code:
            raise SpotifyAuthError("Brak kodu autoryzacyjnego ze Spotify.")

        tokens = await self._spotify.exchange_code_for_tokens(code)
        if not tokens.refresh_token:
            raise SpotifyAuthError("Spotify nie zwróciło tokena odświeżania (refresh_token).")

        profile = await self._spotify.get_current_user_profile(tokens.access_token)
        expires_at = datetime.now(UTC) + timedelta(seconds=tokens.expires_in)

        await self._repo.save_session(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            expires_at=expires_at,
            spotify_user_id=profile.user_id,
            display_name=profile.display_name,
            is_premium=profile.is_premium,
        )

    async def get_status(self) -> AuthStatusView:
        record = await self._repo.get_current()
        if record is None:
            return AuthStatusView(
                spotify_configured=self._settings.is_spotify_configured,
                authenticated=False,
                display_name=None,
                spotify_user_id=None,
                is_premium=False,
            )
        return AuthStatusView(
            spotify_configured=self._settings.is_spotify_configured,
            authenticated=True,
            display_name=record.display_name,
            spotify_user_id=record.spotify_user_id,
            is_premium=record.is_premium,
        )

    async def get_valid_access_token(self, *, require_premium: bool = False) -> str:
        """Return a valid Spotify access token, refreshing transparently when near expiry."""
        async with self._refresh_lock:
            record = await self._repo.get_current()
            if record is None:
                raise SpotifyAuthError("Połącz aplikację z kontem Spotify przed kontynuowaniem.")

            if require_premium and not record.is_premium:
                raise SpotifyPremiumRequiredError(
                    "Odtwarzanie przez Spotify Web Playback SDK wymaga konta Spotify Premium."
                )

            expires_at = (
                record.expires_at
                if record.expires_at.tzinfo is not None
                else record.expires_at.replace(tzinfo=UTC)
            )
            now = datetime.now(UTC)

            if expires_at - now > _TOKEN_EXPIRY_SAFETY_BUFFER:
                return record.access_token

            refreshed = await self._spotify.refresh_access_token(record.refresh_token)
            new_refresh = refreshed.refresh_token or record.refresh_token
            new_expires_at = datetime.now(UTC) + timedelta(seconds=refreshed.expires_in)

            await self._repo.save_session(
                access_token=refreshed.access_token,
                refresh_token=new_refresh,
                expires_at=new_expires_at,
                spotify_user_id=record.spotify_user_id,
                display_name=record.display_name,
                is_premium=record.is_premium,
            )
            return refreshed.access_token

    async def logout(self) -> None:
        await self._repo.clear()
