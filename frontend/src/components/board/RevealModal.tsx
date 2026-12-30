/**
 * Large centered modal displayed when a track card is revealed (normal reveal or 3-token purchase).
 * Shows huge card details (no album cover), who receives the card, bonus-token tiles, and Next Round CTA.
 */

import { TokenBadge } from "@/components/common/TokenBadge";
import type {
  PlayerId,
  PlayerState,
  TurnResolutionOutcome,
  TurnState,
} from "@/types/domain";

export interface RevealModalProps {
  readonly turn: TurnState;
  readonly players: readonly PlayerState[];
  readonly bonusRecipientId: PlayerId | null;
  readonly isBusy: boolean;
  readonly onSelectBonusRecipient: (playerId: PlayerId | null) => void;
  readonly onFinishTurn: () => void;
}

function buildRecipientHeadline(
  outcome: TurnResolutionOutcome | null,
  winnerName: string | null,
): { label: string; subtitle: string; tone: "win" | "steal" | "miss" } {
  switch (outcome) {
    case "active_player_won":
      return {
        label: `Karta trafia do: ${winnerName ?? "Aktywny gracz"}`,
        subtitle: "Poprawne umieszczenie na osi czasu!",
        tone: "win",
      };
    case "challenger_stole":
      return {
        label: `Przechwycenie! Karta trafia do: ${winnerName ?? "Przeciwnik"}`,
        subtitle: "Sprzeciw zakończony sukcesem — karta dodana do talii zwycięzcy.",
        tone: "steal",
      };
    case "guaranteed_purchase":
      return {
        label: `Karta trafia do: ${winnerName ?? "Aktywny gracz"}`,
        subtitle: "Zakup gwarantowanej karty za 3 żetony.",
        tone: "win",
      };
    default:
      return {
        label: "Karta trafia na stos odrzucony",
        subtitle: "Nikt nie wskazał poprawnego przedziału czasowego.",
        tone: "miss",
      };
  }
}

export function RevealModal({
  turn,
  players,
  bonusRecipientId,
  isBusy,
  onSelectBonusRecipient,
  onFinishTurn,
}: RevealModalProps) {
  const revealed = turn.revealed_track;
  if (!revealed) {
    return null;
  }

  const winnerPlayer = turn.resolution_winner_id
    ? players.find((p) => p.id === turn.resolution_winner_id) ?? null
    : null;
  const accentColor = winnerPlayer?.color_hex ?? "#656E8A";
  const headline = buildRecipientHeadline(
    turn.resolution_outcome,
    winnerPlayer?.name ?? null,
  );

  return (
    <div className="reveal-modal-backdrop" role="dialog" aria-modal="true">
      <div
        className="reveal-modal"
        style={{ "--reveal-accent": accentColor } as React.CSSProperties}
      >
        <div className="reveal-modal__eyebrow">ODKRYTA KARTA • TURA #{turn.turn_number}</div>

        {/* Giant centered card (no album cover) */}
        <div className="reveal-hero-card">
          <div className="reveal-hero-card__year">{revealed.year}</div>
          <div className="reveal-hero-card__divider" />
          <div className="reveal-hero-card__title">{revealed.title}</div>
          <div className="reveal-hero-card__artist">{revealed.artist}</div>
        </div>

        {/* Who receives the card */}
        <div className={`reveal-recipient reveal-recipient--${headline.tone}`}>
          <div className="reveal-recipient__main">{headline.label}</div>
          <div className="reveal-recipient__sub">{headline.subtitle}</div>
        </div>

        {/* Bonus token tile picker (default: Brak) */}
        <div className="reveal-bonus-section">
          <div className="reveal-bonus-section__label">
            Komu przyznać +1 żeton z banku? (opcjonalnie)
          </div>
          <div className="reveal-bonus-tiles">
            <button
              type="button"
              className={`bonus-tile ${bonusRecipientId === null ? "bonus-tile--selected" : ""}`}
              onClick={() => onSelectBonusRecipient(null)}
            >
              <span className="bonus-tile__none-icon">—</span>
              <span className="bonus-tile__name">Brak</span>
              <span className="bonus-tile__meta">Bez żetonu</span>
            </button>

            {players.map((pl) => {
              const isSelected = bonusRecipientId === pl.id;
              return (
                <button
                  key={pl.id}
                  type="button"
                  className={`bonus-tile ${isSelected ? "bonus-tile--selected" : ""}`}
                  style={{ "--tile-color": pl.color_hex } as React.CSSProperties}
                  onClick={() => onSelectBonusRecipient(pl.id)}
                >
                  <TokenBadge
                    playerId={pl.id}
                    playerName={pl.name}
                    initials={pl.initials}
                    colorHex={pl.color_hex}
                    size="sm"
                  />
                  <span className="bonus-tile__name">{pl.name}</span>
                  <span className="bonus-tile__meta">Żetony: {pl.tokens}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Next round CTA */}
        <div className="reveal-modal__footer">
          <button
            type="button"
            className="btn btn--primary btn--lg reveal-modal__next-btn"
            disabled={isBusy}
            onClick={onFinishTurn}
          >
            Następna runda →
          </button>
        </div>
      </div>
    </div>
  );
}
