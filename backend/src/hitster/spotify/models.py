"""Value objects for Spotify OAuth tokens, user profiles, and playlist metadata."""

from __future__ import annotations

from dataclasses import dataclass

from hitster.domain.types import SpotifyPlaylistId


@dataclass(slots=True, frozen=True)
class SpotifyTokenPayload:
    """Tokens returned by Spotify Accounts token endpoint."""

    access_token: str
    refresh_token: str | None
    expires_in: int


@dataclass(slots=True, frozen=True)
class SpotifyUserProfile:
    """Minimal host profile needed to verify Spotify Premium capability."""

    user_id: str
    display_name: str
    product: str

    @property
    def is_premium(self) -> bool:
        return self.product.lower() == "premium"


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
    """Built-in curated playlist entry loaded from curated_playlists.json."""

    playlist_id: SpotifyPlaylistId
    name: str
    category: str
    description: str
