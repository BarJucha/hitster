"""Pure chronology and turn-resolution engine for Hitster timelines."""

from __future__ import annotations

from collections.abc import Sequence

from hitster.domain.enums import TurnResolutionOutcome
from hitster.domain.exceptions import ChallengeRuleViolationError, DomainValidationError
from hitster.domain.models import ChallengePlacement, TrackCard, TurnResolution
from hitster.domain.types import CHALLENGE_TOKEN_COST, PlayerId, SlotIndex


class ChronologyJudge:
    """Evaluates timeline slot validity, insertion positions, and challenge outcomes."""

    @staticmethod
    def is_same_year_gap(timeline: Sequence[TrackCard], slot_index: SlotIndex) -> bool:
        """Return True if `slot_index` sits strictly between two cards of identical year."""
        if slot_index <= 0 or slot_index >= len(timeline):
            return False
        return timeline[slot_index - 1].effective_year == timeline[slot_index].effective_year

    @staticmethod
    def validate_slot_index(timeline: Sequence[TrackCard], slot_index: SlotIndex) -> None:
        """Ensure slot_index falls within [0, len(timeline)]."""
        max_slot = len(timeline)
        if slot_index < 0 or slot_index > max_slot:
            raise DomainValidationError(
                f"Nieprawidłowy indeks przedziału ({slot_index}). "
                f"Dozwolony zakres to 0..{max_slot}."
            )

    @classmethod
    def validate_selectable_slot(cls, timeline: Sequence[TrackCard], slot_index: SlotIndex) -> None:
        """Ensure `slot_index` is in range and not between two cards of the same release year."""
        cls.validate_slot_index(timeline, slot_index)
        if cls.is_same_year_gap(timeline, slot_index):
            raise DomainValidationError(
                "Nie można wybrać przedziału pomiędzy dwiema kartami z tego samego roku."
            )

    @classmethod
    def is_slot_valid(
        cls,
        timeline: Sequence[TrackCard],
        slot_index: SlotIndex,
        candidate_year: int,
    ) -> bool:
        """Check whether placing a card of `candidate_year` at `slot_index` is chronological.

        Non-strict inequalities (<=, >=) implement the rule that an identical release year
        is valid immediately before or after a block of cards of that year, while gaps
        strictly between two cards of the same year are never selectable.
        """
        cls.validate_slot_index(timeline, slot_index)
        if cls.is_same_year_gap(timeline, slot_index):
            return False
        if not timeline:
            return True

        card_count = len(timeline)
        if slot_index == 0:
            return candidate_year <= timeline[0].effective_year
        if slot_index == card_count:
            return candidate_year >= timeline[-1].effective_year

        left_year = timeline[slot_index - 1].effective_year
        right_year = timeline[slot_index].effective_year
        return left_year <= candidate_year <= right_year

    @classmethod
    def find_valid_slots(
        cls,
        timeline: Sequence[TrackCard],
        candidate_year: int,
    ) -> tuple[SlotIndex, ...]:
        """Return all valid chronological slot indices for `candidate_year`."""
        return tuple(
            idx
            for idx in range(len(timeline) + 1)
            if cls.is_slot_valid(timeline, idx, candidate_year)
        )

    @staticmethod
    def find_insertion_index(
        timeline: Sequence[TrackCard],
        candidate_year: int,
    ) -> SlotIndex:
        """Find deterministic chronological insertion index (e.g. for stolen/guaranteed cards)."""
        for idx, card in enumerate(timeline):
            if candidate_year <= card.effective_year:
                return idx
        return len(timeline)

    @classmethod
    def validate_challenges(
        cls,
        *,
        timeline: Sequence[TrackCard],
        active_player_id: PlayerId,
        active_player_slot: SlotIndex,
        challenges: Sequence[ChallengePlacement],
        player_token_balances: dict[PlayerId, int],
    ) -> None:
        """Enforce all challenge token rules:
        - Active player cannot challenge themselves.
        - Max 1 token per opponent per turn.
        - Max 1 token per slot.
        - Cannot place a token on the active player's chosen slot.
        - Challenger must belong to the game and possess at least 1 token.
        """
        seen_players: set[PlayerId] = set()
        seen_slots: set[SlotIndex] = set()

        for placement in challenges:
            if placement.player_id == active_player_id:
                raise ChallengeRuleViolationError(
                    "Aktywny gracz nie może zgłaszać sprzeciwu wobec własnego wyboru."
                )
            if placement.player_id not in player_token_balances:
                raise ChallengeRuleViolationError(
                    f"Gracz '{placement.player_id}' nie bierze udziału w tej rozgrywce."
                )
            if placement.player_id in seen_players:
                raise ChallengeRuleViolationError(
                    "Każdy przeciwnik może wyłożyć maksymalnie 1 żeton w jednej turze."
                )
            cls.validate_slot_index(timeline, placement.slot_index)
            if cls.is_same_year_gap(timeline, placement.slot_index):
                raise ChallengeRuleViolationError(
                    "Nie można położyć żetonu pomiędzy dwiema kartami z tego samego roku."
                )

            if placement.slot_index == active_player_slot:
                raise ChallengeRuleViolationError(
                    "Nie można położyć żetonu w przedziale wybranym przez aktywnego gracza."
                )
            if placement.slot_index in seen_slots:
                raise ChallengeRuleViolationError(
                    "Na jednym przedziale czasowym może znajdować się maksymalnie 1 żeton."
                )
            if player_token_balances[placement.player_id] < CHALLENGE_TOKEN_COST:
                raise ChallengeRuleViolationError(
                    "Wybrany gracz nie posiada wystarczającej liczby żetonów na sprzeciw."
                )

            seen_players.add(placement.player_id)
            seen_slots.add(placement.slot_index)

    @classmethod
    def resolve_turn(
        cls,
        *,
        timeline: Sequence[TrackCard],
        active_player_id: PlayerId,
        active_player_slot: SlotIndex,
        challenges: Sequence[ChallengePlacement],
        revealed_card: TrackCard,
    ) -> TurnResolution:
        """Resolve who receives the revealed card.

        Priority rule: active player is evaluated first, guaranteeing priority on same-year ties.
        """
        target_year = revealed_card.effective_year
        valid_slots = cls.find_valid_slots(timeline, target_year)

        if active_player_slot in valid_slots:
            return TurnResolution(
                outcome=TurnResolutionOutcome.ACTIVE_PLAYER_WON,
                winner_player_id=active_player_id,
                winning_slot_index=active_player_slot,
                correct_slot_indices=valid_slots,
            )

        for placement in challenges:
            if placement.slot_index in valid_slots:
                return TurnResolution(
                    outcome=TurnResolutionOutcome.CHALLENGER_STOLE,
                    winner_player_id=placement.player_id,
                    winning_slot_index=placement.slot_index,
                    correct_slot_indices=valid_slots,
                )

        return TurnResolution(
            outcome=TurnResolutionOutcome.DISCARDED,
            winner_player_id=None,
            winning_slot_index=None,
            correct_slot_indices=valid_slots,
        )
