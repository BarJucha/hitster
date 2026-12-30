"""Structured domain exceptions mapped cleanly to HTTP errors at the API boundary."""

from __future__ import annotations


class HitsterError(Exception):
    """Base exception for all Hitster domain and application errors."""


class DomainValidationError(HitsterError):
    """Raised when input violates game setup or rule invariants."""


class ResourceNotFoundError(HitsterError):
    """Raised when a requested game, player, playlist, or turn does not exist."""


class InvalidStateTransitionError(HitsterError):
    """Raised when an action is attempted in an incompatible game or turn phase."""


class InsufficientTokensError(HitsterError):
    """Raised when a player attempts a token action without enough tokens."""


class ChallengeRuleViolationError(HitsterError):
    """Raised when opponent challenge placements violate slot or per-player constraints."""


class DeckExhaustedError(HitsterError):
    """Raised when no more tracks remain in the game deck."""


class PlaybackLimitReachedError(HitsterError):
    """Raised when the active player exceeds the maximum allowed listens per track."""


class SpotifyAuthError(HitsterError):
    """Raised when Spotify OAuth authentication is missing, invalid, or expired."""


class SpotifyPremiumRequiredError(SpotifyAuthError):
    """Raised when the connected Spotify account lacks Spotify Premium."""


class SpotifyApiError(HitsterError):
    """Raised when an upstream Spotify Web API call fails."""


class SpotifyTrackUnplayableError(SpotifyApiError):
    """Raised when Spotify refuses to play a specific track URI (e.g. regional restriction)."""
