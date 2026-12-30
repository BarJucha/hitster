/**
 * Middle-zone enlarged and highlighted timeline stage for the active player.
 */

import { Fragment } from "react";
import { TimelineSlot } from "@/components/board/TimelineSlot";
import { TimelineCardView } from "@/components/cards/TimelineCardView";
import { TokenBadge } from "@/components/common/TokenBadge";
import type {
  ChallengePlacement,
  HexColor,
  PlayerId,
  PlayerState,
  SlotIndex,
  TurnState,
} from "@/types/domain";

export interface ActiveStageProps {
  readonly activePlayer: PlayerState;
  readonly allPlayers: readonly PlayerState[];
  readonly targetCardsToWin: number;
  readonly turn: TurnState;
  readonly draftPlacedSlot: SlotIndex | null;
  readonly selectedChallengerId: PlayerId | null;
  readonly draggingChallengerId: PlayerId | null;
  readonly onSelectMysterySlot: (slotIndex: SlotIndex) => void;
  readonly onPlaceChallenge: (playerId: PlayerId, slotIndex: SlotIndex) => void;
  readonly onSelectChallenger: (playerId: PlayerId) => void;
  readonly onDragStartChallenger: (playerId: PlayerId) => void;
  readonly onDragEndChallenger: () => void;
  readonly onRemoveChallengeFromSlot: (slotIndex: SlotIndex) => void;
}

function buildSlotHint(cardsCount: number, slotIndex: number, years: readonly number[]): string {
  if (cardsCount === 0) {
    return "Pierwsza pozycja";
  }
  if (slotIndex === 0) {
    return `≤ ${years[0]}`;
  }
  if (slotIndex === cardsCount) {
    return `≥ ${years[cardsCount - 1]}`;
  }
  return `${years[slotIndex - 1]} – ${years[slotIndex]}`;
}

export function ActiveStage({
  activePlayer,
  allPlayers,
  targetCardsToWin,
  turn,
  draftPlacedSlot,
  selectedChallengerId,
  draggingChallengerId,
  onSelectMysterySlot,
  onPlaceChallenge,
  onSelectChallenger,
  onDragStartChallenger,
  onDragEndChallenger,
  onRemoveChallengeFromSlot,
}: ActiveStageProps) {
  const playersById = new Map<PlayerId, PlayerState>(allPlayers.map((p) => [p.id, p]));
  const challengesBySlot = new Map<SlotIndex, ChallengePlacement>(
    turn.challenges.map((c) => [c.slot_index, c]),
  );

  const effectiveActiveSlot =
    turn.phase === "listening_and_placing" ? draftPlacedSlot : turn.placed_slot_index;

  const years = activePlayer.timeline.map((c) => c.year);
  const slotCount = activePlayer.timeline.length + 1;

  const actingChallengerId = draggingChallengerId ?? selectedChallengerId;
  const actingChallenger = actingChallengerId
    ? playersById.get(actingChallengerId) ?? null
    : null;

  const highlightColor: HexColor =
    turn.phase === "challenging" && actingChallenger
      ? actingChallenger.color_hex
      : activePlayer.color_hex;

  const showSlots =
    turn.phase === "listening_and_placing" ||
    turn.phase === "challenging" ||
    (turn.phase === "revealed" && turn.resolution_outcome !== "active_player_won");

  return (
    <section
      className="active-stage"
      style={{ "--player-color": activePlayer.color_hex } as React.CSSProperties}
      aria-label={`Aktywna talia gracza ${activePlayer.name}`}
    >
      <div className="deck-watermark deck-watermark--large" aria-hidden="true">
        {activePlayer.name}
      </div>

      <header className="active-stage__header">
        <div className="active-stage__title-group">
          <span className="active-stage__turn-pill">TURA #{turn.turn_number}</span>
          <h2 className="active-stage__player-name">{activePlayer.name}</h2>
          <span className="active-stage__progress">
            Karty: <strong>{activePlayer.card_count}</strong> / {targetCardsToWin}
          </span>
        </div>

        <div className="active-stage__tokens">
          <TokenBadge
            playerId={activePlayer.id}
            playerName={activePlayer.name}
            initials={activePlayer.initials}
            colorHex={activePlayer.color_hex}
            count={activePlayer.tokens}
            size="md"
          />
        </div>
      </header>

      <div
        className={[
          "active-stage__timeline",
          activePlayer.timeline.length >= 6 && activePlayer.timeline.length < 8
            ? "active-stage__timeline--dense"
            : "",
          activePlayer.timeline.length >= 8 ? "active-stage__timeline--ultra" : "",
        ]
          .filter(Boolean)
          .join(" ")}
      >
        {Array.from({ length: slotCount }, (_, slotIdx) => {
          const challenge = challengesBySlot.get(slotIdx);
          const challengerPlayer = challenge
            ? playersById.get(challenge.player_id) ?? null
            : null;
          const isChosenByActive = effectiveActiveSlot === slotIdx;
          const isSlotFreeInChallenge = !isChosenByActive && challengerPlayer === null;

          const isSameYearGap =
            slotIdx > 0 &&
            slotIdx < activePlayer.timeline.length &&
            activePlayer.timeline[slotIdx - 1].year === activePlayer.timeline[slotIdx].year;

          const cardAfterSlot =
            slotIdx < activePlayer.timeline.length
              ? activePlayer.timeline[slotIdx]
              : null;

          return (
            <Fragment key={`slot-group-${slotIdx}`}>
              {showSlots && !isSameYearGap && (
                <TimelineSlot
                  slotIndex={slotIdx}
                  labelHint={buildSlotHint(activePlayer.timeline.length, slotIdx, years)}
                  phase={turn.phase}
                  activePlayerColor={activePlayer.color_hex}
                  isSelectedByActivePlayer={isChosenByActive}
                  challengerPlayer={challengerPlayer}
                  isSelectedChallenger={
                    challengerPlayer !== null && selectedChallengerId === challengerPlayer.id
                  }
                  isWinningSlot={
                    turn.phase === "revealed" && turn.winning_slot_index === slotIdx
                  }
                  canAcceptMysteryCard={turn.phase === "listening_and_placing"}
                  canAcceptChallengeToken={
                    turn.phase === "challenging" && isSlotFreeInChallenge
                  }
                  highlightColorHex={highlightColor}
                  onPlaceMysteryCard={onSelectMysterySlot}
                  onDropChallengerToken={onPlaceChallenge}
                  onClickSlotForSelectedChallenger={(targetSlot) => {
                    if (selectedChallengerId) {
                      onPlaceChallenge(selectedChallengerId, targetSlot);
                    }
                  }}
                  onSelectPlacedChallenger={onSelectChallenger}
                  onDragStartPlacedChallenger={onDragStartChallenger}
                  onDragEndPlacedChallenger={onDragEndChallenger}
                  onRemoveChallengeFromSlot={onRemoveChallengeFromSlot}
                />
              )}

              {cardAfterSlot && (
                <TimelineCardView
                  card={cardAfterSlot}
                  variant="expanded"
                  accentColor={activePlayer.color_hex}
                  isNewlyAcquired={
                    cardAfterSlot.acquired_turn === turn.turn_number &&
                    (turn.phase === "revealed" || turn.phase === "guaranteed_revealed")
                  }
                />
              )}
            </Fragment>
          );
        })}
      </div>
    </section>
  );
}
