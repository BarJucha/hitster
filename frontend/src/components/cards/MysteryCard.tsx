/**
 * Draggable hidden mystery card (`?`) or revealed song card in the bottom control bar.
 */

import type { DragEvent } from "react";
import { DRAG_MIME_TYPE, encodeDragPayload } from "@/hooks/dragPayloads";
import type { HexColor, RevealedTrack } from "@/types/domain";

export interface MysteryCardProps {
  readonly accentColor: HexColor;
  readonly draggable: boolean;
  readonly isPlacedOnBoard: boolean;
  readonly revealedTrack: RevealedTrack | null;
  readonly onDragStartCard?: () => void;
  readonly onDragEndCard?: () => void;
}

export function MysteryCard({
  accentColor,
  draggable,
  isPlacedOnBoard,
  revealedTrack,
  onDragStartCard,
  onDragEndCard,
}: MysteryCardProps) {
  const handleDragStart = (event: DragEvent<HTMLDivElement>): void => {
    if (!draggable) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData(
      DRAG_MIME_TYPE,
      encodeDragPayload({ kind: "mystery_card" }),
    );
    onDragStartCard?.();
  };

  if (revealedTrack) {
    return (
      <div
        className="mystery-card mystery-card--revealed"
        style={{ "--card-accent": accentColor } as React.CSSProperties}
      >
        <div className="mystery-card__revealed-year">{revealedTrack.year}</div>
        <div className="mystery-card__revealed-info">
          <div className="mystery-card__revealed-title">{revealedTrack.title}</div>
          <div className="mystery-card__revealed-artist">{revealedTrack.artist}</div>
        </div>
      </div>
    );
  }

  return (
    <div
      className={[
        "mystery-card",
        draggable ? "mystery-card--draggable" : "",
        isPlacedOnBoard ? "mystery-card--placed" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={{ "--card-accent": accentColor } as React.CSSProperties}
      draggable={draggable}
      onDragStart={handleDragStart}
      onDragEnd={onDragEndCard}
      title={
        draggable
          ? "Przeciągnij kartę na wybrany przedział na osi czasu (lub kliknij przedział)"
          : undefined
      }
    >
      <span className="mystery-card__qmark">?</span>
      <div className="mystery-card__caption">
        {isPlacedOnBoard
          ? "Karta na osi czasu (możesz przestawić)"
          : "Przeciągnij na przedział lub kliknij slot"}
      </div>
    </div>
  );
}
