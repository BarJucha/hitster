"""Unit tests for ChronologyJudge: intervals, same-year ties, and challenge rules."""

from __future__ import annotations

import pytest

from hitster.domain.chronology import ChronologyJudge
from hitster.domain.enums import TurnResolutionOutcome
from hitster.domain.exceptions import ChallengeRuleViolationError, DomainValidationError
from hitster.domain.models import ChallengePlacement, TrackCard


def _card(year: int, suffix: str = "a") -> TrackCard:
    return TrackCard(
        spotify_id=f"id_{year}_{suffix}",
        uri=f"spotify:track:id_{year}_{suffix}",
        title=f"Song {year}",
        artist="Artist",
        release_year=year,
        duration_ms=180_000,
    )


@pytest.mark.parametrize(
    ("years", "candidate_year", "expected_valid_slots"),
    [
        ([], 1999, (0,)),
        ([1995], 1980, (0,)),
        ([1995], 2005, (1,)),
        ([1995], 1995, (0, 1)),  # Same year valid BOTH before and after
        ([1985, 1998, 2010], 1990, (1,)),
        ([1985, 1998, 2010], 1998, (1, 2)),
        ([1998, 1998], 1998, (0, 2)),  # Gap between two identical years (slot 1) is forbidden
    ],
)
def test_find_valid_slots(
    years: list[int],
    candidate_year: int,
    expected_valid_slots: tuple[int, ...],
) -> None:
    timeline = [_card(y, str(idx)) for idx, y in enumerate(years)]
    assert ChronologyJudge.find_valid_slots(timeline, candidate_year) == expected_valid_slots


def test_invalid_slot_raises_validation_error() -> None:
    timeline = [_card(1990), _card(2000)]
    with pytest.raises(DomainValidationError):
        ChronologyJudge.is_slot_valid(timeline, 3, 2005)
    with pytest.raises(DomainValidationError):
        ChronologyJudge.is_slot_valid(timeline, -1, 1980)


def test_same_year_gap_cannot_be_selected_or_challenged() -> None:
    timeline = [_card(1998, "1"), _card(1998, "2")]
    with pytest.raises(DomainValidationError):
        ChronologyJudge.validate_selectable_slot(timeline, 1)

    with pytest.raises(ChallengeRuleViolationError):
        ChronologyJudge.validate_challenges(
            timeline=timeline,
            active_player_id="p1",
            active_player_slot=0,
            challenges=[ChallengePlacement(player_id="p2", slot_index=1)],
            player_token_balances={"p1": 2, "p2": 2},
        )


def test_active_player_has_priority_on_same_year_tie() -> None:
    timeline = [_card(1998)]
    revealed = _card(1998, "new")
    # Active player picks slot 0 (before 1998), challenger picks slot 1 (after 1998).
    # Both slots are chronologically valid, so active player MUST win!
    resolution = ChronologyJudge.resolve_turn(
        timeline=timeline,
        active_player_id="p1",
        active_player_slot=0,
        challenges=[ChallengePlacement(player_id="p2", slot_index=1)],
        revealed_card=revealed,
    )
    assert resolution.outcome == TurnResolutionOutcome.ACTIVE_PLAYER_WON
    assert resolution.winner_player_id == "p1"
    assert resolution.winning_slot_index == 0


def test_challenger_steals_when_active_player_misses() -> None:
    timeline = [_card(1985), _card(2005)]
    revealed = _card(1994)
    resolution = ChronologyJudge.resolve_turn(
        timeline=timeline,
        active_player_id="p1",
        active_player_slot=0,  # Wrong (<= 1985)
        challenges=[
            ChallengePlacement(player_id="p2", slot_index=2),  # Wrong (>= 2005)
            ChallengePlacement(player_id="p3", slot_index=1),  # Correct (1985..2005)
        ],
        revealed_card=revealed,
    )
    assert resolution.outcome == TurnResolutionOutcome.CHALLENGER_STOLE
    assert resolution.winner_player_id == "p3"
    assert resolution.winning_slot_index == 1


def test_card_discarded_when_nobody_guesses_right() -> None:
    timeline = [_card(1985), _card(2005)]
    revealed = _card(2020)
    resolution = ChronologyJudge.resolve_turn(
        timeline=timeline,
        active_player_id="p1",
        active_player_slot=0,
        challenges=[ChallengePlacement(player_id="p2", slot_index=1)],
        revealed_card=revealed,
    )
    assert resolution.outcome == TurnResolutionOutcome.DISCARDED
    assert resolution.winner_player_id is None


@pytest.mark.parametrize(
    "bad_challenges",
    [
        [ChallengePlacement(player_id="p1", slot_index=1)],  # Active player self-challenge
        [ChallengePlacement(player_id="p2", slot_index=0)],  # Same slot as active player
        [
            ChallengePlacement(player_id="p2", slot_index=1),
            ChallengePlacement(player_id="p2", slot_index=2),
        ],  # >1 token by same challenger
        [
            ChallengePlacement(player_id="p2", slot_index=1),
            ChallengePlacement(player_id="p3", slot_index=1),
        ],  # >1 token on same slot
        [ChallengePlacement(player_id="p_broke", slot_index=1)],  # 0 tokens
    ],
)
def test_validate_challenges_rejects_rule_violations(
    bad_challenges: list[ChallengePlacement],
) -> None:
    timeline = [_card(1985), _card(2005)]
    balances = {"p1": 2, "p2": 2, "p3": 1, "p_broke": 0}
    with pytest.raises(ChallengeRuleViolationError):
        ChronologyJudge.validate_challenges(
            timeline=timeline,
            active_player_id="p1",
            active_player_slot=0,
            challenges=bad_challenges,
            player_token_balances=balances,
        )
