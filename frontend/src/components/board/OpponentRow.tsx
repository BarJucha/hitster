/**
 * Top-zone compact row displaying an inactive player's deck, background watermark, and tokens.
 */

import { TimelineCardView } from "@/components/cards/TimelineCardView";
import { TokenBadge } from "@/components/common/TokenBadge";
import type { PlayerId, PlayerState, TurnPhase } from "@/types/domain";

export interface OpponentRowProps {
  readonly player: PlayerState;
  readonly targetCardsToWin: number;
  readonly phase: TurnPhase;
  readonly currentTurnNumber: number;
  readonly hasPlacedChallengeThisTurn: boolean;
  readonly isSelectedChallenger: boolean;
  readonly isRoundWinner: boolean;
  readonly onSelectChallenger: (playerId: PlayerId) => void;
  readonly onDragStartChallenger: (playerId: PlayerId) => void;
  readonly onDragEndChallenger: () => void;
}

export function OpponentRow({
  player,
  targetCardsToWin,
  phase,
  currentTurnNumber,
  hasPlacedChallengeThisTurn,
  isSelectedChallenger,
  isRoundWinner,
  onSelectChallenger,
  onDragStartChallenger,
  onDragEndChallenger,
}: OpponentRowProps) {
  const canChallengeNow =
    phase === "challenging" && player.tokens >= 1 && !hasPlacedChallengeThisTurn;

  return (
    <div
      className={[
        "opponent-row",
        canChallengeNow ? "opponent-row--can-challenge" : "",
        isSelectedChallenger ? "opponent-row--selected" : "",
        isRoundWinner ? "opponent-row--winner-flash" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={{ "--player-color": player.color_hex } as React.CSSProperties}
    >
      <div className="deck-watermark" aria-hidden="true">
        {player.name}
      </div>

      <div className="opponent-row__sidebar">
        <div className="opponent-row__identity">
          <span
            className="opponent-row__dot"
            style={{ backgroundColor: player.color_hex }}
          />
          <span className="opponent-row__name">{player.name}</span>
        </div>

        <div className="opponent-row__stats">
          <span className="opponent-row__cards-pill">
            {player.card_count}/{targetCardsToWin} kart
          </span>

          <TokenBadge
            playerId={player.id}
            playerName={player.name}
            initials={player.initials}
            colorHex={player.color_hex}
            count={player.tokens}
            size="sm"
            draggable={canChallengeNow}
            selected={isSelectedChallenger}
            disabled={phase === "challenging" && !canChallengeNow}
            onClick={canChallengeNow ? () => onSelectChallenger(player.id) : undefined}
            onDragStartToken={onDragStartChallenger}
            onDragEndToken={onDragEndChallenger}
            title={
              canChallengeNow
                ? `Przeciągnij żeton ${player.name} na wybrany przedział (lub kliknij żeton, a potem przedział)`
                : hasPlacedChallengeThisTurn
                  ? `${player.name} wyłożył(a) już żeton w tej turze`
                  : `Żetony gracza ${player.name}: ${player.tokens}`
            }
          />
        </div>
      </div>

      <div className="opponent-row__timeline">
        {player.timeline.map((card) => (
          <TimelineCardView
            key={`${card.spotify_id}-${card.position_index}`}
            card={card}
            variant="compact"
            accentColor={player.color_hex}
            isNewlyAcquired={card.acquired_turn === currentTurnNumber && currentTurnNumber > 0}
          />
        ))}
      </div>
    </div>
  );
}
