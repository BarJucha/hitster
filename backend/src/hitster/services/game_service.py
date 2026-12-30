"""Core game orchestration service implementing all Hitster turn and token mechanics."""

from __future__ import annotations

import re
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from hitster.db.models import (
    GameDeckItemModel,
    GameModel,
    PlayerModel,
    PlayerTimelineCardModel,
    TurnChallengeModel,
    TurnModel,
)
from hitster.db.repositories.game_repo import GameRepository
from hitster.db.repositories.track_repo import HistoryRepository
from hitster.domain.chronology import ChronologyJudge
from hitster.domain.enums import (
    DeckItemStatus,
    GameStatus,
    PlaylistSourceKind,
    TurnPhase,
    TurnResolutionOutcome,
)
from hitster.domain.exceptions import (
    DomainValidationError,
    InsufficientTokensError,
    InvalidStateTransitionError,
    PlaybackLimitReachedError,
    ResourceNotFoundError,
    SpotifyTrackUnplayableError,
)
from hitster.domain.models import ChallengePlacement, TrackCard
from hitster.domain.types import (
    BONUS_TOKEN_REWARD,
    CHALLENGE_TOKEN_COST,
    DEFAULT_PLAYER_COLORS,
    GUARANTEED_CARD_TOKEN_COST,
    MAX_PLAYERS,
    MAX_PLAYS_PER_TRACK,
    MIN_PLAYERS,
    SKIP_TRACK_TOKEN_COST,
    STARTING_CARDS_PER_PLAYER,
    STARTING_TOKENS_PER_PLAYER,
    TARGET_CARDS_TO_WIN,
    GameId,
    HexColor,
    PlayerId,
    SlotIndex,
    SpotifyDeviceId,
)
from hitster.services.auth_service import AuthService
from hitster.services.playback_manager import SnippetPlaybackCoordinator
from hitster.services.playlist_service import PlaylistService
from hitster.spotify.client import SpotifyClientProtocol
from hitster.spotify.parser import compute_snippet_start_ms

_HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


@dataclass(slots=True, frozen=True)
class NewPlayerInput:
    """Player configuration submitted from the Lobby screen."""

    name: str
    color_hex: HexColor | None = None
    color_name: str | None = None


class GameService:
    """Application service managing game setup, turn state machine, and audio playback."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        playlist_service: PlaylistService,
        auth_service: AuthService,
        spotify_client: SpotifyClientProtocol,
        playback_coordinator: SnippetPlaybackCoordinator,
        background_token_provider: Callable[[], Awaitable[str]] | None = None,
        snippet_duration_seconds: int = 30,
    ) -> None:
        self._session = session
        self._games = GameRepository(session)
        self._history = HistoryRepository(session)
        self._playlists = playlist_service
        self._auth = auth_service
        self._spotify = spotify_client
        self._playback = playback_coordinator
        self._background_token_provider = background_token_provider
        self._snippet_seconds = snippet_duration_seconds

    async def get_game(self, game_id: GameId) -> GameModel:
        game = await self._games.get_by_id(game_id)
        if game is None:
            raise ResourceNotFoundError(f"Nie znaleziono gry o identyfikatorze '{game_id}'.")
        return game

    async def get_latest_active_game(self) -> GameModel | None:
        return await self._games.get_latest_active()

    async def create_game(
        self,
        *,
        players_input: Sequence[NewPlayerInput],
        playlist_ref: str,
        playlist_source: PlaylistSourceKind,
    ) -> GameModel:
        """Create a new game, deal starting cards + tokens, and start Turn 1."""
        validated_players = self._validate_and_assign_player_colors(players_input)
        inspection = await self._playlists.inspect_and_cache_playlist(playlist_ref)

        min_required_tracks = len(validated_players) * STARTING_CARDS_PER_PLAYER + 1
        if len(inspection.tracks) < min_required_tracks:
            raise DomainValidationError(
                f"Wybrana playlista ma zbyt mało utworów ({len(inspection.tracks)}). "
                f"Dla {len(validated_players)} graczy potrzeba co najmniej {min_required_tracks}."
            )

        ordered_tracks, _ = await self._history.order_tracks_for_deck(inspection.tracks)
        game_id = uuid.uuid4().hex[:12]
        now = datetime.now(UTC)

        game = GameModel(
            id=game_id,
            status=GameStatus.IN_PROGRESS.value,
            playlist_id=inspection.playlist_id,
            playlist_name=inspection.name,
            playlist_source=playlist_source.value,
            current_player_index=0,
            winner_player_id=None,
            created_at=now,
        )

        player_models: list[PlayerModel] = []
        starting_track_ids: list[str] = []

        for idx, (p_name, c_name, c_hex) in enumerate(validated_players):
            player_id = f"p_{uuid.uuid4().hex[:10]}"
            starting_track = ordered_tracks[idx]
            starting_track_ids.append(starting_track.spotify_id)

            player_model = PlayerModel(
                id=player_id,
                game_id=game_id,
                name=p_name,
                color_name=c_name,
                color_hex=c_hex,
                turn_order=idx,
                tokens=STARTING_TOKENS_PER_PLAYER,
            )
            player_model.timeline_cards.append(
                PlayerTimelineCardModel(
                    player_id=player_id,
                    track_spotify_id=starting_track.spotify_id,
                    position_index=0,
                    acquired_turn=0,
                )
            )
            player_models.append(player_model)
            game.players.append(player_model)

        for draw_idx, card in enumerate(ordered_tracks):
            if draw_idx < len(player_models):
                status = DeckItemStatus.WON.value
                owner_id: str | None = player_models[draw_idx].id
            else:
                status = DeckItemStatus.AVAILABLE.value
                owner_id = None

            game.deck_items.append(
                GameDeckItemModel(
                    game_id=game_id,
                    track_spotify_id=card.spotify_id,
                    draw_order=draw_idx,
                    status=status,
                    owner_player_id=owner_id,
                )
            )

        first_turn = TurnModel(
            game_id=game_id,
            turn_number=1,
            active_player_id=player_models[0].id,
            track_spotify_id=None,
            phase=TurnPhase.CHOOSE_ACTION.value,
            play_count=0,
        )
        game.turns.append(first_turn)

        await self._games.add(game)
        await self._history.mark_played(starting_track_ids, game_id=game_id)
        await self._games.commit()

        return await self.get_game(game_id)

    async def draw_turn_track(self, game_id: GameId) -> GameModel:
        """Start standard turn (`CHOOSE_ACTION` -> `LISTENING_AND_PLACING`) by drawing a song."""
        game = await self.get_game(game_id)
        turn = self._require_active_turn(game, expected_phases=(TurnPhase.CHOOSE_ACTION,))

        next_item = self._next_available_deck_item(game)
        if next_item is None:
            self._finish_game_by_deck_exhaustion(game, turn)
            await self._games.commit()
            return await self.get_game(game_id)

        next_item.status = DeckItemStatus.ACTIVE.value
        turn.track_spotify_id = next_item.track_spotify_id
        turn.track = next_item.track
        turn.phase = TurnPhase.LISTENING_AND_PLACING.value
        turn.play_count = 0
        turn.placed_slot_index = None

        await self._history.mark_played([next_item.track_spotify_id], game_id=game.id)
        await self._games.commit()
        return await self.get_game(game_id)

    async def buy_guaranteed_card(self, game_id: GameId) -> GameModel:
        """Spend 3 tokens before confirming placement to gain a guaranteed chronological card.

        Allowed in both `CHOOSE_ACTION` (draws next deck card) and `LISTENING_AND_PLACING`
        (converts the currently drawn song into a guaranteed card without guessing).
        """
        game = await self.get_game(game_id)
        turn = self._require_active_turn(
            game,
            expected_phases=(TurnPhase.CHOOSE_ACTION, TurnPhase.LISTENING_AND_PLACING),
        )
        active_player = self._find_player(game, turn.active_player_id)

        if active_player.tokens < GUARANTEED_CARD_TOKEN_COST:
            raise InsufficientTokensError(
                f"Zakup gwarantowanej karty wymaga {GUARANTEED_CARD_TOKEN_COST} żetonów "
                f"(masz {active_player.tokens})."
            )

        if turn.phase == TurnPhase.LISTENING_AND_PLACING.value:
            await self._best_effort_pause(game.id)
            target_item = self._find_active_deck_item(game, turn.track_spotify_id)
        else:
            target_item = self._next_available_deck_item(game)

        if target_item is None:
            self._finish_game_by_deck_exhaustion(game, turn)
            await self._games.commit()
            return await self.get_game(game_id)

        active_player.tokens -= GUARANTEED_CARD_TOKEN_COST
        target_item.status = DeckItemStatus.WON.value
        target_item.owner_player_id = active_player.id

        card = target_item.track.to_domain()
        timeline_domain = self._player_domain_timeline(active_player)
        insert_slot = ChronologyJudge.find_insertion_index(timeline_domain, card.effective_year)
        self._insert_card_into_player_timeline(
            player=active_player,
            track_spotify_id=card.spotify_id,
            slot_index=insert_slot,
            turn_number=turn.turn_number,
        )

        turn.track_spotify_id = card.spotify_id
        turn.track = target_item.track
        turn.placed_slot_index = insert_slot
        turn.winning_slot_index = insert_slot
        turn.resolution_outcome = TurnResolutionOutcome.GUARANTEED_PURCHASE.value
        turn.resolution_winner_id = active_player.id

        await self._history.mark_played([card.spotify_id], game_id=game.id)

        if len(active_player.timeline_cards) >= TARGET_CARDS_TO_WIN:
            game.status = GameStatus.FINISHED.value
            game.winner_player_id = active_player.id
            turn.phase = TurnPhase.GAME_FINISHED.value
        else:
            turn.phase = TurnPhase.GUARANTEED_REVEALED.value

        await self._games.commit()
        return await self.get_game(game_id)

    async def skip_turn_track(self, game_id: GameId) -> GameModel:
        """Spend 1 token during `LISTENING_AND_PLACING` to discard song and draw a new one."""
        game = await self.get_game(game_id)
        turn = self._require_active_turn(
            game, expected_phases=(TurnPhase.LISTENING_AND_PLACING,)
        )
        active_player = self._find_player(game, turn.active_player_id)

        if active_player.tokens < SKIP_TRACK_TOKEN_COST:
            raise InsufficientTokensError("Brak żetonów, aby pominąć utwór.")

        next_item = self._next_available_deck_item(game)
        if next_item is None:
            raise DomainValidationError(
                "Brak kolejnych utworów w talii — nie można pominąć ostatniej karty."
            )

        await self._best_effort_pause(game.id)

        active_player.tokens -= SKIP_TRACK_TOKEN_COST
        current_item = self._find_active_deck_item(game, turn.track_spotify_id)
        if current_item is not None:
            current_item.status = DeckItemStatus.DISCARDED.value

        next_item.status = DeckItemStatus.ACTIVE.value
        turn.track_spotify_id = next_item.track_spotify_id
        turn.track = next_item.track
        turn.play_count = 0
        turn.placed_slot_index = None

        await self._history.mark_played([next_item.track_spotify_id], game_id=game.id)
        await self._games.commit()
        return await self.get_game(game_id)

    async def place_turn_card(self, game_id: GameId, *, slot_index: SlotIndex) -> GameModel:
        """Confirm active player's chosen timeline slot and enter `CHALLENGING` phase."""
        game = await self.get_game(game_id)
        turn = self._require_active_turn(
            game, expected_phases=(TurnPhase.LISTENING_AND_PLACING,)
        )
        active_player = self._find_player(game, turn.active_player_id)
        timeline_domain = self._player_domain_timeline(active_player)

        ChronologyJudge.validate_selectable_slot(timeline_domain, slot_index)

        turn.placed_slot_index = slot_index
        turn.phase = TurnPhase.CHALLENGING.value
        turn.challenges.clear()

        await self._games.commit()
        return await self.get_game(game_id)

    async def update_turn_challenges(
        self,
        game_id: GameId,
        *,
        challenges: Sequence[ChallengePlacement],
    ) -> GameModel:
        """Validate and persist opponent challenge tokens during the `CHALLENGING` phase."""
        game = await self.get_game(game_id)
        turn = self._require_active_turn(game, expected_phases=(TurnPhase.CHALLENGING,))
        if turn.placed_slot_index is None:
            raise InvalidStateTransitionError("Aktywny gracz nie wybrał jeszcze przedziału.")

        active_player = self._find_player(game, turn.active_player_id)
        timeline_domain = self._player_domain_timeline(active_player)
        balances = {p.id: p.tokens for p in game.players}

        ChronologyJudge.validate_challenges(
            timeline=timeline_domain,
            active_player_id=active_player.id,
            active_player_slot=turn.placed_slot_index,
            challenges=challenges,
            player_token_balances=balances,
        )

        turn.challenges.clear()
        await self._session.flush()
        for item in challenges:
            turn.challenges.append(
                TurnChallengeModel(
                    turn_id=turn.id,
                    player_id=item.player_id,
                    slot_index=item.slot_index,
                )
            )

        await self._games.commit()
        return await self.get_game(game_id)

    async def reveal_turn_card(self, game_id: GameId) -> GameModel:
        """Reveal hidden card, consume challenge tokens, resolve winner, and check 10-card win."""
        game = await self.get_game(game_id)
        turn = self._require_active_turn(game, expected_phases=(TurnPhase.CHALLENGING,))
        if turn.placed_slot_index is None or turn.track is None:
            raise InvalidStateTransitionError("Brak wybranego przedziału lub utworu do odkrycia.")

        await self._best_effort_pause(game.id)

        active_player = self._find_player(game, turn.active_player_id)
        timeline_domain = self._player_domain_timeline(active_player)
        revealed_card = turn.track.to_domain()

        placements = [
            ChallengePlacement(player_id=ch.player_id, slot_index=ch.slot_index)
            for ch in turn.challenges
        ]
        balances = {p.id: p.tokens for p in game.players}
        ChronologyJudge.validate_challenges(
            timeline=timeline_domain,
            active_player_id=active_player.id,
            active_player_slot=turn.placed_slot_index,
            challenges=placements,
            player_token_balances=balances,
        )

        # All used challenge tokens are spent (returned to bank) regardless of result
        for ch in placements:
            challenger = self._find_player(game, ch.player_id)
            challenger.tokens -= CHALLENGE_TOKEN_COST

        resolution = ChronologyJudge.resolve_turn(
            timeline=timeline_domain,
            active_player_id=active_player.id,
            active_player_slot=turn.placed_slot_index,
            challenges=placements,
            revealed_card=revealed_card,
        )

        deck_item = self._find_active_deck_item(game, revealed_card.spotify_id)
        turn.resolution_outcome = resolution.outcome.value
        turn.resolution_winner_id = resolution.winner_player_id
        turn.winning_slot_index = resolution.winning_slot_index

        winner_reached_target = False

        if (
            resolution.outcome == TurnResolutionOutcome.ACTIVE_PLAYER_WON
            and resolution.winning_slot_index is not None
        ):
            self._insert_card_into_player_timeline(
                player=active_player,
                track_spotify_id=revealed_card.spotify_id,
                slot_index=resolution.winning_slot_index,
                turn_number=turn.turn_number,
            )
            if deck_item is not None:
                deck_item.status = DeckItemStatus.WON.value
                deck_item.owner_player_id = active_player.id
            winner_reached_target = len(active_player.timeline_cards) >= TARGET_CARDS_TO_WIN

        elif (
            resolution.outcome == TurnResolutionOutcome.CHALLENGER_STOLE
            and resolution.winner_player_id is not None
        ):
            stealing_player = self._find_player(game, resolution.winner_player_id)
            stealer_timeline = self._player_domain_timeline(stealing_player)
            steal_insert_slot = ChronologyJudge.find_insertion_index(
                stealer_timeline, revealed_card.effective_year
            )
            self._insert_card_into_player_timeline(
                player=stealing_player,
                track_spotify_id=revealed_card.spotify_id,
                slot_index=steal_insert_slot,
                turn_number=turn.turn_number,
            )
            if deck_item is not None:
                deck_item.status = DeckItemStatus.WON.value
                deck_item.owner_player_id = stealing_player.id
            winner_reached_target = len(stealing_player.timeline_cards) >= TARGET_CARDS_TO_WIN

        else:
            if deck_item is not None:
                deck_item.status = DeckItemStatus.DISCARDED.value
                deck_item.owner_player_id = None

        if winner_reached_target and resolution.winner_player_id is not None:
            game.status = GameStatus.FINISHED.value
            game.winner_player_id = resolution.winner_player_id
            turn.phase = TurnPhase.GAME_FINISHED.value
        else:
            turn.phase = TurnPhase.REVEALED.value

        await self._games.commit()
        return await self.get_game(game_id)

    async def finish_turn(
        self,
        game_id: GameId,
        *,
        bonus_token_player_id: PlayerId | None = None,
    ) -> GameModel:
        """Optionally grant 1 bonus token from bank and advance to the next player's turn."""
        game = await self.get_game(game_id)
        turn = self._require_active_turn(
            game,
            expected_phases=(TurnPhase.REVEALED, TurnPhase.GUARANTEED_REVEALED),
        )

        if bonus_token_player_id is not None:
            recipient = self._find_player(game, bonus_token_player_id)
            recipient.tokens += BONUS_TOKEN_REWARD
            turn.awarded_token_player_id = recipient.id

        if self._next_available_deck_item(game) is None:
            self._finish_game_by_deck_exhaustion(game, turn)
            await self._games.commit()
            return await self.get_game(game_id)

        next_player_idx = (game.current_player_index + 1) % len(game.players)
        game.current_player_index = next_player_idx
        next_player = game.players[next_player_idx]

        next_turn = TurnModel(
            game_id=game.id,
            turn_number=turn.turn_number + 1,
            active_player_id=next_player.id,
            track_spotify_id=None,
            phase=TurnPhase.CHOOSE_ACTION.value,
            play_count=0,
        )
        game.turns.append(next_turn)

        await self._games.commit()
        return await self.get_game(game_id)

    async def play_current_track_snippet(
        self,
        game_id: GameId,
        *,
        device_id: SpotifyDeviceId,
    ) -> GameModel:
        """Play or replay the current hidden track snippet (max 3 listens per track)."""
        if not device_id.strip():
            raise DomainValidationError("Brak identyfikatora urządzenia Spotify Web Playback SDK.")

        game = await self.get_game(game_id)
        turn = self._require_active_turn(
            game,
            expected_phases=(TurnPhase.LISTENING_AND_PLACING,),
        )
        if turn.track is None:
            raise InvalidStateTransitionError("W bieżącej turze nie wylosowano jeszcze utworu.")

        if turn.play_count >= MAX_PLAYS_PER_TRACK:
            raise PlaybackLimitReachedError(
                f"Wykorzystano już limit {MAX_PLAYS_PER_TRACK} odsłuchań dla tego utworu."
            )

        access_token = await self._auth.get_valid_access_token(require_premium=False)

        # If a track URI is region-locked (HTTP 403 Restriction violated), first resolve a
        # playable regional URI via Spotify /v1/search (caching it in SQLite). If still
        # unplayable on first listen, silently swap for the next available deck card (0 tokens).
        max_attempts = 4 if turn.play_count == 0 else 1
        for attempt in range(max_attempts):
            assert turn.track is not None
            start_ms = compute_snippet_start_ms(turn.track.duration_ms, self._snippet_seconds)
            try:
                await self._spotify.start_track_playback(
                    access_token,
                    device_id=device_id,
                    track_uri=turn.track.uri,
                    position_ms=start_ms,
                )
                break
            except SpotifyTrackUnplayableError:
                relocated_uri = await self._spotify.find_playable_track_uri(
                    access_token,
                    title=turn.track.title,
                    artist=turn.track.artist,
                )
                if relocated_uri and relocated_uri != turn.track.uri:
                    turn.track.uri = relocated_uri
                    try:
                        await self._spotify.start_track_playback(
                            access_token,
                            device_id=device_id,
                            track_uri=relocated_uri,
                            position_ms=start_ms,
                        )
                        break
                    except SpotifyTrackUnplayableError:
                        pass

                if turn.play_count > 0 or attempt >= max_attempts - 1:
                    raise
                replacement = self._next_available_deck_item(game)
                if replacement is None:
                    raise
                bad_item = self._find_active_deck_item(game, turn.track_spotify_id)
                if bad_item is not None:
                    bad_item.status = DeckItemStatus.DISCARDED.value
                replacement.status = DeckItemStatus.ACTIVE.value
                turn.track_spotify_id = replacement.track_spotify_id
                turn.track = replacement.track
                await self._history.mark_played(
                    [replacement.track_spotify_id], game_id=game.id
                )

        turn.play_count += 1
        await self._games.commit()

        token_provider = self._background_token_provider
        spotify_client = self._spotify

        async def _auto_pause(target_device: SpotifyDeviceId) -> None:
            # Always use a fresh DB session in background tasks (never a closed request session)
            token = (
                await token_provider()
                if token_provider is not None
                else access_token
            )
            await spotify_client.pause_playback(token, device_id=target_device)

        self._playback.schedule_auto_pause(
            game_id=game.id,
            device_id=device_id,
            duration_seconds=self._snippet_seconds,
            pause_callback=_auto_pause,
        )

        return await self.get_game(game_id)

    async def pause_current_track(
        self,
        game_id: GameId,
        *,
        device_id: SpotifyDeviceId | None = None,
    ) -> None:
        """Cancel auto-pause timer and pause Spotify playback immediately."""
        await self.get_game(game_id)
        self._playback.cancel_timer(game_id)
        target_device = device_id or self._playback.get_last_device(game_id)
        access_token = await self._auth.get_valid_access_token(require_premium=False)
        await self._spotify.pause_playback(access_token, device_id=target_device)

    async def resume_current_track_timer(
        self,
        game_id: GameId,
        *,
        device_id: SpotifyDeviceId,
        remaining_seconds: int,
    ) -> None:
        """Reschedule backend auto-pause after a mid-snippet resume without costing a replay."""
        game = await self.get_game(game_id)
        self._require_active_turn(
            game,
            expected_phases=(TurnPhase.LISTENING_AND_PLACING,),
        )
        clamped_seconds = max(1, min(remaining_seconds, self._snippet_seconds))
        fallback_token = await self._auth.get_valid_access_token(require_premium=False)
        token_provider = self._background_token_provider
        spotify_client = self._spotify

        async def _auto_pause(target_device: SpotifyDeviceId) -> None:
            token = (
                await token_provider()
                if token_provider is not None
                else fallback_token
            )
            await spotify_client.pause_playback(token, device_id=target_device)

        self._playback.schedule_auto_pause(
            game_id=game.id,
            device_id=device_id,
            duration_seconds=clamped_seconds,
            pause_callback=_auto_pause,
        )

    async def _best_effort_pause(self, game_id: GameId) -> None:
        """Stop audio quietly on skip/reveal transitions without failing game state updates."""
        self._playback.cancel_timer(game_id)
        target_device = self._playback.get_last_device(game_id)
        if target_device is None:
            return
        try:
            token = await self._auth.get_valid_access_token(require_premium=False)
            await self._spotify.pause_playback(token, device_id=target_device)
        except Exception:
            return

    @staticmethod
    def _validate_and_assign_player_colors(
        players_input: Sequence[NewPlayerInput],
    ) -> list[tuple[str, str, HexColor]]:
        count = len(players_input)
        if count < MIN_PLAYERS or count > MAX_PLAYERS:
            raise DomainValidationError(
                f"Liczba graczy musi wynosić od {MIN_PLAYERS} do {MAX_PLAYERS}."
            )

        assigned: list[tuple[str, str, HexColor]] = []
        seen_names: set[str] = set()
        seen_colors: set[str] = set()

        for idx, entry in enumerate(players_input):
            cleaned_name = entry.name.strip()
            if not cleaned_name:
                raise DomainValidationError(f"Gracz nr {idx + 1} musi posiadać nazwę.")
            if len(cleaned_name) > 32:
                raise DomainValidationError("Nazwa gracza może mieć maksymalnie 32 znaki.")

            lowered = cleaned_name.casefold()
            if lowered in seen_names:
                raise DomainValidationError(
                    f"Nazwy graczy muszą być unikalne (powtórzona nazwa: '{cleaned_name}')."
                )
            seen_names.add(lowered)

            default_name, default_hex = DEFAULT_PLAYER_COLORS[idx % len(DEFAULT_PLAYER_COLORS)]
            chosen_hex = (entry.color_hex or default_hex).upper()
            if not _HEX_COLOR_PATTERN.match(chosen_hex):
                raise DomainValidationError(f"Nieprawidłowy kod koloru HEX: '{chosen_hex}'.")
            if chosen_hex in seen_colors:
                raise DomainValidationError("Każdy gracz musi mieć inny kolor żetonu.")
            seen_colors.add(chosen_hex)

            color_label = entry.color_name or next(
                (
                    label
                    for label, hex_val in DEFAULT_PLAYER_COLORS
                    if hex_val.upper() == chosen_hex
                ),
                default_name,
            )
            assigned.append((cleaned_name, color_label, chosen_hex))

        return assigned

    @staticmethod
    def _require_active_turn(
        game: GameModel,
        *,
        expected_phases: tuple[TurnPhase, ...],
    ) -> TurnModel:
        if game.status != GameStatus.IN_PROGRESS.value:
            raise InvalidStateTransitionError("Ta rozgrywka została już zakończona.")
        if not game.turns:
            raise InvalidStateTransitionError("Gra nie posiada aktywnej tury.")

        current_turn = game.turns[-1]
        allowed_values = {phase.value for phase in expected_phases}
        if current_turn.phase not in allowed_values:
            expected_str = ", ".join(p.value for p in expected_phases)
            raise InvalidStateTransitionError(
                f"Niedozwolona akcja w fazie '{current_turn.phase}' (oczekiwano: {expected_str})."
            )
        return current_turn

    @staticmethod
    def _find_player(game: GameModel, player_id: PlayerId) -> PlayerModel:
        for player in game.players:
            if player.id == player_id:
                return player
        raise ResourceNotFoundError(f"Gracz '{player_id}' nie istnieje w tej rozgrywce.")

    @staticmethod
    def _player_domain_timeline(player: PlayerModel) -> list[TrackCard]:
        ordered = sorted(player.timeline_cards, key=lambda c: c.position_index)
        return [item.track.to_domain() for item in ordered]

    @staticmethod
    def _insert_card_into_player_timeline(
        *,
        player: PlayerModel,
        track_spotify_id: str,
        slot_index: SlotIndex,
        turn_number: int,
    ) -> None:
        ordered = sorted(player.timeline_cards, key=lambda c: c.position_index)
        for existing in ordered:
            if existing.position_index >= slot_index:
                existing.position_index += 1

        player.timeline_cards.append(
            PlayerTimelineCardModel(
                player_id=player.id,
                track_spotify_id=track_spotify_id,
                position_index=slot_index,
                acquired_turn=turn_number,
            )
        )

    @staticmethod
    def _next_available_deck_item(game: GameModel) -> GameDeckItemModel | None:
        for item in game.deck_items:
            if item.status == DeckItemStatus.AVAILABLE.value:
                return item
        return None

    @staticmethod
    def _find_active_deck_item(
        game: GameModel,
        track_spotify_id: str | None,
    ) -> GameDeckItemModel | None:
        if track_spotify_id is None:
            return None
        for item in game.deck_items:
            if item.track_spotify_id == track_spotify_id:
                return item
        return None

    @staticmethod
    def _finish_game_by_deck_exhaustion(game: GameModel, turn: TurnModel) -> None:
        """Apply deck-exhaustion tie-breaker: most cards, then most tokens."""
        game.status = GameStatus.FINISHED.value
        turn.phase = TurnPhase.GAME_FINISHED.value

        ranked = sorted(
            game.players,
            key=lambda p: (len(p.timeline_cards), p.tokens),
            reverse=True,
        )
        if not ranked:
            game.winner_player_id = None
            return

        top = ranked[0]
        top_score = (len(top.timeline_cards), top.tokens)
        tied_leaders = [
            p for p in ranked if (len(p.timeline_cards), p.tokens) == top_score
        ]
        game.winner_player_id = top.id if len(tied_leaders) == 1 else None
