/**
 * High-visibility Hitster token badge using `/hitster_token.png` (with initials fallback)
 * framed in the player's neon color.
 */

import { useState, type DragEvent } from "react";
import { DRAG_MIME_TYPE, encodeDragPayload } from "@/hooks/dragPayloads";
import type { HexColor, PlayerId } from "@/types/domain";

const TOKEN_IMAGE_SRC = "/hitster_token.png";

export interface TokenBadgeProps {
  readonly playerId: PlayerId;
  readonly playerName: string;
  readonly initials: string;
  readonly colorHex: HexColor;
  readonly count?: number;
  readonly size?: "sm" | "md" | "lg";
  readonly draggable?: boolean;
  readonly selected?: boolean;
  readonly disabled?: boolean;
  readonly title?: string;
  readonly onClick?: () => void;
  readonly onDragStartToken?: (playerId: PlayerId) => void;
  readonly onDragEndToken?: () => void;
}

export function TokenBadge({
  playerId,
  playerName,
  initials,
  colorHex,
  count,
  size = "md",
  draggable = false,
  selected = false,
  disabled = false,
  title,
  onClick,
  onDragStartToken,
  onDragEndToken,
}: TokenBadgeProps) {
  const [imageMissing, setImageMissing] = useState<boolean>(false);

  const handleDragStart = (event: DragEvent<HTMLButtonElement>): void => {
    if (!draggable || disabled) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData(
      DRAG_MIME_TYPE,
      encodeDragPayload({ kind: "challenge_token", playerId }),
    );
    onDragStartToken?.(playerId);
  };

  const interactive = Boolean((draggable || onClick) && !disabled);

  return (
    <button
      type="button"
      className={[
        "token-badge",
        `token-badge--${size}`,
        interactive ? "token-badge--interactive" : "",
        selected ? "token-badge--selected" : "",
        disabled ? "token-badge--disabled" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={
        {
          "--player-color": colorHex,
        } as React.CSSProperties
      }
      draggable={draggable && !disabled}
      onDragStart={handleDragStart}
      onDragEnd={onDragEndToken}
      onClick={disabled ? undefined : onClick}
      title={title ?? `Żeton gracza ${playerName}`}
      aria-label={`Żeton ${playerName}`}
    >
      <span className="token-badge__disc">
        {!imageMissing ? (
          <img
            src={TOKEN_IMAGE_SRC}
            alt=""
            className="token-badge__img"
            draggable={false}
            onError={() => setImageMissing(true)}
          />
        ) : (
          <span className="token-badge__initials">{initials}</span>
        )}
        {!imageMissing && (
          <span className="token-badge__corner-tag">{initials}</span>
        )}
      </span>
      {count !== undefined && <span className="token-badge__count">×{count}</span>}
    </button>
  );
}
