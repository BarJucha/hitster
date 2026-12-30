/**
 * Interactive timeline interval (slot) between cards on the active player's enlarged deck.
 * Supports dropping/clicking the mystery card during placement and opponent tokens during challenges.
 */

import { useState, type DragEvent } from "react";
import { TokenBadge } from "@/components/common/TokenBadge";
import {
  DRAG_MIME_TYPE,
  decodeDragPayload,
  encodeDragPayload,
} from "@/hooks/dragPayloads";
import type {
  HexColor,
  PlayerId,
  PlayerState,
  SlotIndex,
  TurnPhase,
} from "@/types/domain";

export interface TimelineSlotProps {
  readonly slotIndex: SlotIndex;
  readonly labelHint: string;
  readonly phase: TurnPhase;
  readonly activePlayerColor: HexColor;
  readonly isSelectedByActivePlayer: boolean;
  readonly challengerPlayer: PlayerState | null;
  readonly isSelectedChallenger: boolean;
  readonly isWinningSlot: boolean;
  readonly canAcceptMysteryCard: boolean;
  readonly canAcceptChallengeToken: boolean;
  readonly highlightColorHex: HexColor;
  readonly onPlaceMysteryCard: (slotIndex: SlotIndex) => void;
  readonly onDropChallengerToken: (playerId: PlayerId, slotIndex: SlotIndex) => void;
  readonly onClickSlotForSelectedChallenger: (slotIndex: SlotIndex) => void;
  readonly onSelectPlacedChallenger: (playerId: PlayerId) => void;
  readonly onDragStartPlacedChallenger: (playerId: PlayerId) => void;
  readonly onDragEndPlacedChallenger: () => void;
  readonly onRemoveChallengeFromSlot: (slotIndex: SlotIndex) => void;
}

export function TimelineSlot({
  slotIndex,
  labelHint,
  phase,
  activePlayerColor,
  isSelectedByActivePlayer,
  challengerPlayer,
  isSelectedChallenger,
  isWinningSlot,
  canAcceptMysteryCard,
  canAcceptChallengeToken,
  highlightColorHex,
  onPlaceMysteryCard,
  onDropChallengerToken,
  onClickSlotForSelectedChallenger,
  onSelectPlacedChallenger,
  onDragStartPlacedChallenger,
  onDragEndPlacedChallenger,
  onRemoveChallengeFromSlot,
}: TimelineSlotProps) {
  const [isDragOver, setIsDragOver] = useState<boolean>(false);

  const canDropAnything = canAcceptMysteryCard || canAcceptChallengeToken;

  const handleDragOver = (event: DragEvent<HTMLDivElement>): void => {
    if (!canDropAnything) {
      return;
    }
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    if (!isDragOver) {
      setIsDragOver(true);
    }
  };

  const handleDragLeave = (): void => {
    setIsDragOver(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>): void => {
    event.preventDefault();
    setIsDragOver(false);
    const raw = event.dataTransfer.getData(DRAG_MIME_TYPE);
    const payload = decodeDragPayload(raw);
    if (!payload) {
      return;
    }
    if (payload.kind === "mystery_card" && canAcceptMysteryCard) {
      onPlaceMysteryCard(slotIndex);
    } else if (payload.kind === "challenge_token" && canAcceptChallengeToken) {
      onDropChallengerToken(payload.playerId, slotIndex);
    }
  };

  const handleSlotClick = (): void => {
    if (phase === "listening_and_placing" && canAcceptMysteryCard) {
      onPlaceMysteryCard(slotIndex);
    } else if (phase === "challenging" && canAcceptChallengeToken) {
      onClickSlotForSelectedChallenger(slotIndex);
    }
  };

  const handlePlacedCardDragStart = (event: DragEvent<HTMLDivElement>): void => {
    if (phase !== "listening_and_placing") {
      event.preventDefault();
      return;
    }
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData(
      DRAG_MIME_TYPE,
      encodeDragPayload({ kind: "mystery_card" }),
    );
  };

  const isLockedInChallenge =
    phase === "challenging" && (isSelectedByActivePlayer || challengerPlayer !== null);

  return (
    <div
      className={[
        "timeline-slot",
        canDropAnything ? "timeline-slot--droppable" : "",
        isDragOver ? "timeline-slot--drag-over" : "",
        isSelectedByActivePlayer ? "timeline-slot--active-choice" : "",
        challengerPlayer ? "timeline-slot--challenged" : "",
        isWinningSlot ? "timeline-slot--winner" : "",
        isLockedInChallenge ? "timeline-slot--locked" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={
        {
          "--slot-highlight": highlightColorHex,
          "--active-player-color": activePlayerColor,
        } as React.CSSProperties
      }
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      onClick={handleSlotClick}
      title={labelHint}
    >
      {isSelectedByActivePlayer ? (
        <div
          className="slot-placed-card"
          draggable={phase === "listening_and_placing"}
          onDragStart={handlePlacedCardDragStart}
          title={
            phase === "listening_and_placing"
              ? "Wybrany przedział — możesz przeciągnąć w inne miejsce przed zatwierdzeniem"
              : "Wybór aktywnego gracza"
          }
        >
          <span className="slot-placed-card__icon">?</span>
          <span className="slot-placed-card__tag">WYBÓR</span>
        </div>
      ) : challengerPlayer ? (
        <div className="slot-challenge-holder">
          <TokenBadge
            playerId={challengerPlayer.id}
            playerName={challengerPlayer.name}
            initials={challengerPlayer.initials}
            colorHex={challengerPlayer.color_hex}
            size="md"
            draggable={phase === "challenging"}
            selected={isSelectedChallenger}
            onClick={
              phase === "challenging"
                ? () => onSelectPlacedChallenger(challengerPlayer.id)
                : undefined
            }
            onDragStartToken={onDragStartPlacedChallenger}
            onDragEndToken={onDragEndPlacedChallenger}
            title={
              phase === "challenging"
                ? `Sprzeciw: ${challengerPlayer.name} — przeciągnij na inny wolny przedział lub kliknij, aby przenieść`
                : `Sprzeciw: ${challengerPlayer.name}`
            }
          />
          {phase === "challenging" && (
            <button
              type="button"
              className="slot-challenge-remove"
              title={`Cofnij żeton gracza ${challengerPlayer.name}`}
              aria-label={`Cofnij żeton ${challengerPlayer.name}`}
              onClick={(event) => {
                event.stopPropagation();
                onRemoveChallengeFromSlot(slotIndex);
              }}
            >
              ✕
            </button>
          )}
        </div>
      ) : (
        <div className="timeline-slot__placeholder">
          <span className="timeline-slot__plus">+</span>
          <span className="timeline-slot__hint">{labelHint}</span>
        </div>
      )}
    </div>
  );
}
