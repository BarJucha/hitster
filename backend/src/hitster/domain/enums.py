"""Domain enumerations representing game, deck, and turn states."""

from __future__ import annotations

from enum import StrEnum


class GameStatus(StrEnum):
    """Overall lifecycle status of a game match."""

    IN_PROGRESS = "in_progress"
    FINISHED = "finished"


class DeckItemStatus(StrEnum):
    """Lifecycle state of a track card inside a specific game's deck."""

    AVAILABLE = "available"
    ACTIVE = "active"
    WON = "won"
    DISCARDED = "discarded"


class TurnPhase(StrEnum):
    """State machine phases of a single player's turn."""

    CHOOSE_ACTION = "choose_action"
    LISTENING_AND_PLACING = "listening_and_placing"
    CHALLENGING = "challenging"
    REVEALED = "revealed"
    GUARANTEED_REVEALED = "guaranteed_revealed"
    GAME_FINISHED = "game_finished"


class TurnResolutionOutcome(StrEnum):
    """Result after revealing the hidden track card."""

    ACTIVE_PLAYER_WON = "active_player_won"
    CHALLENGER_STOLE = "challenger_stole"
    DISCARDED = "discarded"
    GUARANTEED_PURCHASE = "guaranteed_purchase"


class PlaylistSourceKind(StrEnum):
    """Origin of the selected playlist."""

    CURATED = "curated"
    USER = "user"
    CUSTOM_URL = "custom_url"
