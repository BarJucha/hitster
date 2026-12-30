"""Pydantic v2 request and response schemas for the Hitster REST API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from hitster.domain.enums import (
    GameStatus,
    PlaylistSourceKind,
    TurnPhase,
    TurnResolutionOutcome,
)


class HealthResponse(BaseModel):
    status: str
    version: str
    spotify_configured: bool


class ColorPresetResponse(BaseModel):
    name: str
    hex_code: str


class AuthStatusResponse(BaseModel):
    spotify_configured: bool
    authenticated: bool
    display_name: str | None
    spotify_user_id: str | None
    is_premium: bool


class SdkTokenResponse(BaseModel):
    access_token: str


class CuratedPlaylistResponse(BaseModel):
    playlist_id: str
    name: str
    category: str
    description: str


class UserPlaylistResponse(BaseModel):
    playlist_id: str
    name: str
    description: str
    owner_name: str
    reported_total_tracks: int


class PlaylistPreviewRequest(BaseModel):
    playlist_ref: str = Field(..., min_length=1, max_length=512)


class PlaylistPreviewResponse(BaseModel):
    playlist_id: str
    name: str
    description: str
    owner_name: str
    playable_tracks: int
    fresh_tracks: int


class HistoryStatsResponse(BaseModel):
    total_played_tracks: int
    last_played_at: datetime | None


class HistoryResetResponse(BaseModel):
    cleared_tracks: int


class PlayerSetupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=32)
    color_hex: str | None = Field(default=None, max_length=16)
    color_name: str | None = Field(default=None, max_length=64)


class CreateGameRequest(BaseModel):
    players: list[PlayerSetupRequest] = Field(..., min_length=2, max_length=6)
    playlist_ref: str = Field(..., min_length=1, max_length=512)
    playlist_source: PlaylistSourceKind = PlaylistSourceKind.CURATED


class CardViewResponse(BaseModel):
    """Visible face-up card on a player's timeline or revealed at turn end (no cover URLs)."""

    model_config = ConfigDict(frozen=True)

    spotify_id: str
    title: str
    artist: str
    year: int
    position_index: int
    acquired_turn: int


class RevealedTrackResponse(BaseModel):
    """Track details disclosed ONLY after the turn enters REVEALED / GUARANTEED_REVEALED."""

    model_config = ConfigDict(frozen=True)

    spotify_id: str
    title: str
    artist: str
    year: int


class ChallengeDto(BaseModel):
    player_id: str
    slot_index: int = Field(..., ge=0)


class TurnStateResponse(BaseModel):
    turn_number: int
    active_player_id: str
    phase: TurnPhase
    play_count: int
    max_plays: int
    snippet_duration_seconds: int
    placed_slot_index: int | None
    challenges: list[ChallengeDto]
    revealed_track: RevealedTrackResponse | None
    resolution_outcome: TurnResolutionOutcome | None
    resolution_winner_id: str | None
    winning_slot_index: int | None
    awarded_token_player_id: str | None


class PlayerStateResponse(BaseModel):
    id: str
    name: str
    initials: str
    color_name: str
    color_hex: str
    turn_order: int
    tokens: int
    card_count: int
    timeline: list[CardViewResponse]


class GameStateResponse(BaseModel):
    id: str
    status: GameStatus
    playlist_id: str
    playlist_name: str
    playlist_source: PlaylistSourceKind
    target_cards_to_win: int
    remaining_deck_cards: int
    discarded_cards: int
    current_player_id: str
    winner_player_id: str | None
    players: list[PlayerStateResponse]
    turn: TurnStateResponse


class ActiveGameSummaryResponse(BaseModel):
    has_active_game: bool
    game: GameStateResponse | None = None


class PlaceCardRequest(BaseModel):
    slot_index: int = Field(..., ge=0)


class UpdateChallengesRequest(BaseModel):
    challenges: list[ChallengeDto] = Field(default_factory=list, max_length=6)


class FinishTurnRequest(BaseModel):
    bonus_token_player_id: str | None = None


class PlaybackRequest(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=256)


class PausePlaybackRequest(BaseModel):
    device_id: str | None = Field(default=None, max_length=256)


class ResumePlaybackRequest(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=256)
    remaining_seconds: int = Field(..., ge=1, le=120)
