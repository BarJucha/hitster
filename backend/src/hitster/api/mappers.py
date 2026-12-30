"""Anti-spoiler mapper converting ORM GameModel aggregates into API responses."""

from __future__ import annotations

from hitster.api.schemas import (
    CardViewResponse,
    ChallengeDto,
    GameStateResponse,
    PlayerStateResponse,
    RevealedTrackResponse,
    TurnStateResponse,
)
from hitster.db.models import GameModel, PlayerModel, TurnModel
from hitster.domain.enums import (
    DeckItemStatus,
    GameStatus,
    PlaylistSourceKind,
    TurnPhase,
    TurnResolutionOutcome,
)
from hitster.domain.types import MAX_PLAYS_PER_TRACK, TARGET_CARDS_TO_WIN

_REVEALED_PHASES: frozenset[TurnPhase] = frozenset(
    {
        TurnPhase.REVEALED,
        TurnPhase.GUARANTEED_REVEALED,
        TurnPhase.GAME_FINISHED,
    }
)


def compute_player_initials(name: str) -> str:
    """Create a concise 1-3 character badge label for colorblind-accessible tokens."""
    parts = [part for part in name.strip().split() if part]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    cleaned = name.strip()
    return cleaned[:2].upper() if cleaned else "?"


def _map_player(player: PlayerModel) -> PlayerStateResponse:
    ordered_cards = sorted(player.timeline_cards, key=lambda c: c.position_index)
    timeline = [
        CardViewResponse(
            spotify_id=entry.track.spotify_id,
            title=entry.track.title,
            artist=entry.track.artist,
            year=entry.track.to_domain().effective_year,
            position_index=entry.position_index,
            acquired_turn=entry.acquired_turn,
        )
        for entry in ordered_cards
    ]
    return PlayerStateResponse(
        id=player.id,
        name=player.name,
        initials=compute_player_initials(player.name),
        color_name=player.color_name,
        color_hex=player.color_hex,
        turn_order=player.turn_order,
        tokens=player.tokens,
        card_count=len(timeline),
        timeline=timeline,
    )


def _map_turn(turn: TurnModel, *, snippet_duration_seconds: int) -> TurnStateResponse:
    phase = TurnPhase(turn.phase)
    revealed_track: RevealedTrackResponse | None = None

    # Strict anti-spoiler gate: never expose active track details until officially revealed
    if phase in _REVEALED_PHASES and turn.track is not None and turn.resolution_outcome is not None:
        domain_track = turn.track.to_domain()
        revealed_track = RevealedTrackResponse(
            spotify_id=domain_track.spotify_id,
            title=domain_track.title,
            artist=domain_track.artist,
            year=domain_track.effective_year,
        )

    outcome = (
        TurnResolutionOutcome(turn.resolution_outcome)
        if turn.resolution_outcome is not None
        else None
    )

    return TurnStateResponse(
        turn_number=turn.turn_number,
        active_player_id=turn.active_player_id,
        phase=phase,
        play_count=turn.play_count,
        max_plays=MAX_PLAYS_PER_TRACK,
        snippet_duration_seconds=snippet_duration_seconds,
        placed_slot_index=turn.placed_slot_index,
        challenges=[
            ChallengeDto(player_id=ch.player_id, slot_index=ch.slot_index)
            for ch in turn.challenges
        ],
        revealed_track=revealed_track,
        resolution_outcome=outcome,
        resolution_winner_id=turn.resolution_winner_id,
        winning_slot_index=turn.winning_slot_index,
        awarded_token_player_id=turn.awarded_token_player_id,
    )


def map_game_to_response(
    game: GameModel,
    *,
    snippet_duration_seconds: int,
) -> GameStateResponse:
    """Build complete, spoiler-free `GameStateResponse` from an eager-loaded `GameModel`."""
    ordered_players = sorted(game.players, key=lambda p: p.turn_order)
    current_turn = game.turns[-1]

    remaining_cards = sum(
        1 for item in game.deck_items if item.status == DeckItemStatus.AVAILABLE.value
    )
    discarded_cards = sum(
        1 for item in game.deck_items if item.status == DeckItemStatus.DISCARDED.value
    )

    return GameStateResponse(
        id=game.id,
        status=GameStatus(game.status),
        playlist_id=game.playlist_id,
        playlist_name=game.playlist_name,
        playlist_source=PlaylistSourceKind(game.playlist_source),
        target_cards_to_win=TARGET_CARDS_TO_WIN,
        remaining_deck_cards=remaining_cards,
        discarded_cards=discarded_cards,
        current_player_id=current_turn.active_player_id,
        winner_player_id=game.winner_player_id,
        players=[_map_player(player) for player in ordered_players],
        turn=_map_turn(current_turn, snippet_duration_seconds=snippet_duration_seconds),
    )
