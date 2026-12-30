"""Immutable domain value objects for cards, challenges, and turn resolution."""

from __future__ import annotations

from dataclasses import dataclass

from hitster.domain.enums import TurnResolutionOutcome
from hitster.domain.types import HexColor, PlayerId, SlotIndex, SpotifyTrackId, SpotifyUri


@dataclass(slots=True, frozen=True)
class PlayerColorSpec:
    """Named color specification assigned to a player."""

    name: str
    hex_code: HexColor


@dataclass(slots=True, frozen=True)
class TrackCard:
    """Immutable music card representation (no album covers per specification)."""

    spotify_id: SpotifyTrackId
    uri: SpotifyUri
    title: str
    artist: str
    release_year: int
    duration_ms: int
    corrected_year: int | None = None

    @property
    def effective_year(self) -> int:
        """Return corrected release year if available, otherwise original release year."""
        return self.corrected_year if self.corrected_year is not None else self.release_year


@dataclass(slots=True, frozen=True)
class ChallengePlacement:
    """A single opponent's challenge token placed on an open timeline slot."""

    player_id: PlayerId
    slot_index: SlotIndex


@dataclass(slots=True, frozen=True)
class TurnResolution:
    """Outcome computed when a hidden card is revealed."""

    outcome: TurnResolutionOutcome
    winner_player_id: PlayerId | None
    winning_slot_index: SlotIndex | None
    correct_slot_indices: tuple[SlotIndex, ...]
