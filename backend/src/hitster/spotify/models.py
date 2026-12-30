"""Value objects for Spotify OAuth tokens, user profiles, and playlist metadata."""

from __future__ import annotations

from dataclasses import dataclass

from hitster.domain.models import TrackCard
from hitster.domain.types import SpotifyPlaylistId


@dataclass(slots=True, frozen=True)
class SpotifyTokenPayload:
    """Tokens returned by Spotify Accounts token endpoint."""

    access_token: str
    refresh_token: str | None
    expires_in: int


@dataclass(slots=True, frozen=True)
class SpotifyUserProfile:
    """Minimal host profile returned by GET /v1/me.

    Note: Spotify removed the `product` field from GET /v1/me in February 2026.
    When `product` is omitted (`None`), we assume Premium optimistically and let
    the Spotify Web Playback SDK emit `account_error` if the account is Free.
    """

    user_id: str
    display_name: str
    product: str | None = None

    @property
    def is_premium(self) -> bool:
        if self.product is None:
            return True
        return self.product.lower() not in {"free", "open"}


@dataclass(slots=True, frozen=True)
class SpotifyPlaylistSummary:
    """High-level summary of a Spotify playlist (without album/playlist covers)."""

    playlist_id: SpotifyPlaylistId
    name: str
    description: str
    owner_name: str
    reported_total_tracks: int


@dataclass(slots=True, frozen=True)
class CuratedPlaylistSpec:
    """Built-in curated playlist entry loaded from curated_playlists.json.

    Supports both inline local track lists (`local_tracks`, immune to Spotify
    Development Mode editorial playlist restrictions) and user-owned Spotify playlist IDs.
    """

    playlist_id: SpotifyPlaylistId
    name: str
    category: str
    description: str
    local_tracks: tuple[TrackCard, ...] = ()

    @property
    def is_local(self) -> bool:
        return len(self.local_tracks) > 0
