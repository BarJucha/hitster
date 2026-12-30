"""Domain type aliases and game rule constants."""

from __future__ import annotations

type GameId = str
type PlayerId = str
type SpotifyTrackId = str
type SpotifyPlaylistId = str
type SpotifyUri = str
type SpotifyDeviceId = str
type SlotIndex = int
type HexColor = str

MIN_PLAYERS: int = 2
MAX_PLAYERS: int = 6
STARTING_CARDS_PER_PLAYER: int = 1
STARTING_TOKENS_PER_PLAYER: int = 2
TARGET_CARDS_TO_WIN: int = 10

SKIP_TRACK_TOKEN_COST: int = 1
CHALLENGE_TOKEN_COST: int = 1
GUARANTEED_CARD_TOKEN_COST: int = 3
BONUS_TOKEN_REWARD: int = 1

MAX_PLAYS_PER_TRACK: int = 3  # 1 initial listen + max 2 repeats

DEFAULT_PLAYER_COLORS: tuple[tuple[str, HexColor], ...] = (
    ("Cyjan neonowy", "#00E5FF"),
    ("Magenta", "#FF3B9A"),
    ("Bursztyn", "#FFB800"),
    ("Szmaragd", "#00E676"),
    ("Fiolet elektryczny", "#A855F7"),
    ("Koral", "#FF5733"),
)
