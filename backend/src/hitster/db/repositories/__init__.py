"""Database repositories encapsulating SQLAlchemy queries."""

from hitster.db.repositories.auth_repo import OAuthRepository
from hitster.db.repositories.game_repo import GameRepository
from hitster.db.repositories.track_repo import HistoryRepository, TrackRepository

__all__ = [
    "GameRepository",
    "HistoryRepository",
    "OAuthRepository",
    "TrackRepository",
]
