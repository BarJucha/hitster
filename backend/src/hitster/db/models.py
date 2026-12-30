"""SQLAlchemy 2.0 ORM models backing Spotify OAuth, track cache, play history, and games."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hitster.db.session import Base
from hitster.domain.models import TrackCard


class OAuthSessionModel(Base):
    """Single-row store for the host's Spotify OAuth tokens."""

    __tablename__ = "oauth_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    access_token: Mapped[str] = mapped_column(String, nullable=False)
    refresh_token: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    spotify_user_id: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str] = mapped_column(String, nullable=False, default="")
    is_premium: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class TrackModel(Base):
    """Cached Spotify track metadata (no album covers per project specification)."""

    __tablename__ = "tracks"

    spotify_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    uri: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    artist: Mapped[str] = mapped_column(String(512), nullable=False)
    release_year: Mapped[int] = mapped_column(Integer, nullable=False)
    corrected_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)

    def to_domain(self) -> TrackCard:
        """Convert ORM track record to immutable domain value object."""
        return TrackCard(
            spotify_id=self.spotify_id,
            uri=self.uri,
            title=self.title,
            artist=self.artist,
            release_year=self.release_year,
            corrected_year=self.corrected_year,
            duration_ms=self.duration_ms,
        )


class PlayedTrackHistoryModel(Base):
    """Global play history preventing track repeats across consecutive games."""

    __tablename__ = "played_track_history"

    track_spotify_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("tracks.spotify_id", ondelete="CASCADE"),
        primary_key=True,
    )
    last_played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    times_played: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_game_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class GameModel(Base):
    """Aggregate root for a Hitster match."""

    __tablename__ = "games"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    playlist_id: Mapped[str] = mapped_column(String(128), nullable=False)
    playlist_name: Mapped[str] = mapped_column(String(256), nullable=False)
    playlist_source: Mapped[str] = mapped_column(String(32), nullable=False)
    current_player_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    winner_player_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    players: Mapped[list[PlayerModel]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="PlayerModel.turn_order",
    )
    deck_items: Mapped[list[GameDeckItemModel]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="GameDeckItemModel.draw_order",
    )
    turns: Mapped[list[TurnModel]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
        order_by="TurnModel.turn_number",
    )


class PlayerModel(Base):
    """A participant in a game with an assigned token color and timeline."""

    __tablename__ = "players"
    __table_args__ = (UniqueConstraint("game_id", "turn_order", name="uq_player_turn_order"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    game_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    color_name: Mapped[str] = mapped_column(String(64), nullable=False)
    color_hex: Mapped[str] = mapped_column(String(16), nullable=False)
    turn_order: Mapped[int] = mapped_column(Integer, nullable=False)
    tokens: Mapped[int] = mapped_column(Integer, nullable=False)

    game: Mapped[GameModel] = relationship(back_populates="players")
    timeline_cards: Mapped[list[PlayerTimelineCardModel]] = relationship(
        back_populates="player",
        cascade="all, delete-orphan",
        order_by="PlayerTimelineCardModel.position_index",
    )


class PlayerTimelineCardModel(Base):
    """Face-up card placed on a player's chronological timeline."""

    __tablename__ = "player_timeline_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    track_spotify_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("tracks.spotify_id"),
        nullable=False,
    )
    position_index: Mapped[int] = mapped_column(Integer, nullable=False)
    acquired_turn: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    player: Mapped[PlayerModel] = relationship(back_populates="timeline_cards")
    track: Mapped[TrackModel] = relationship()


class GameDeckItemModel(Base):
    """Ordered draw-pile entry for a specific game."""

    __tablename__ = "game_deck_items"
    __table_args__ = (
        UniqueConstraint("game_id", "track_spotify_id", name="uq_game_track"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
    )
    track_spotify_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("tracks.spotify_id"),
        nullable=False,
    )
    draw_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    owner_player_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    game: Mapped[GameModel] = relationship(back_populates="deck_items")
    track: Mapped[TrackModel] = relationship()


class TurnModel(Base):
    """State of a single turn within a game."""

    __tablename__ = "turns"
    __table_args__ = (UniqueConstraint("game_id", "turn_number", name="uq_game_turn_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
    )
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    active_player_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    track_spotify_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("tracks.spotify_id"),
        nullable=True,
    )
    phase: Mapped[str] = mapped_column(String(32), nullable=False)
    play_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    placed_slot_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resolution_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    resolution_winner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    winning_slot_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    awarded_token_player_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    game: Mapped[GameModel] = relationship(back_populates="turns")
    track: Mapped[TrackModel | None] = relationship()
    challenges: Mapped[list[TurnChallengeModel]] = relationship(
        back_populates="turn",
        cascade="all, delete-orphan",
        order_by="TurnChallengeModel.id",
    )


class TurnChallengeModel(Base):
    """Opponent challenge token placed during the CHALLENGING phase."""

    __tablename__ = "turn_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("turns.id", ondelete="CASCADE"),
        nullable=False,
    )
    player_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    slot_index: Mapped[int] = mapped_column(Integer, nullable=False)

    turn: Mapped[TurnModel] = relationship(back_populates="challenges")
