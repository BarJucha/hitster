/**
 * Screen 4: Immediate Victory celebration screen showing final timelines of all players.
 */

import { TimelineCardView } from "@/components/cards/TimelineCardView";
import { TokenBadge } from "@/components/common/TokenBadge";
import type { GameState } from "@/types/domain";

export interface VictoryPageProps {
  readonly game: GameState;
  readonly isRematchLoading: boolean;
  readonly onPlayAgainSameSetup: () => void;
  readonly onBackToLobby: () => void;
}

export function VictoryPage({
  game,
  isRematchLoading,
  onPlayAgainSameSetup,
  onBackToLobby,
}: VictoryPageProps) {
  const winner = game.winner_player_id
    ? game.players.find((p) => p.id === game.winner_player_id) ?? null
    : null;

  const rankedPlayers = [...game.players].sort((a, b) => {
    if (b.card_count !== a.card_count) {
      return b.card_count - a.card_count;
    }
    return b.tokens - a.tokens;
  });

  return (
    <main className="victory-screen">
      <section
        className="victory-hero"
        style={
          {
            "--winner-color": winner?.color_hex ?? "#00E5FF",
          } as React.CSSProperties
        }
      >
        <div className="victory-hero__eyebrow">KONIEC ROZGRYWKI • {game.playlist_name}</div>
        {winner ? (
          <>
            <h1 className="victory-hero__title">Zwycięża {winner.name}!</h1>
            <p className="victory-hero__sub">
              Zebrano komplet <strong>{winner.card_count}</strong> kart na osi czasu!
            </p>
          </>
        ) : (
          <>
            <h1 className="victory-hero__title">Remis po wyczerpaniu talii!</h1>
            <p className="victory-hero__sub">
              Pula utworów dobiegła końca przy równej liczbie kart i żetonów liderów.
            </p>
          </>
        )}

        <div className="victory-hero__actions">
          <button
            type="button"
            className="btn btn--ghost btn--lg"
            disabled={isRematchLoading}
            onClick={onBackToLobby}
          >
            Zmień ustawienia (Lobby)
          </button>
          <button
            type="button"
            className="btn btn--primary btn--lg"
            disabled={isRematchLoading}
            onClick={onPlayAgainSameSetup}
          >
            {isRematchLoading
              ? "Tworzenie nowej partii..."
              : "Zagraj ponownie (świeże utwory) →"}
          </button>
        </div>
      </section>

      <section className="victory-standings">
        {rankedPlayers.map((pl, rankIdx) => (
          <div
            key={pl.id}
            className="victory-player-row"
            style={{ "--player-color": pl.color_hex } as React.CSSProperties}
          >
            <div className="deck-watermark" aria-hidden="true">
              {pl.name}
            </div>

            <div className="victory-player-row__head">
              <div className="victory-player-row__left">
                <span className="victory-rank">#{rankIdx + 1}</span>
                <span className="victory-name">{pl.name}</span>
                <span className="opponent-row__cards-pill">
                  {pl.card_count} kart
                </span>
              </div>
              <TokenBadge
                playerId={pl.id}
                playerName={pl.name}
                initials={pl.initials}
                colorHex={pl.color_hex}
                count={pl.tokens}
                size="sm"
              />
            </div>

            <div className="victory-player-row__timeline">
              {pl.timeline.map((card) => (
                <TimelineCardView
                  key={`${card.spotify_id}-${card.position_index}`}
                  card={card}
                  variant="compact"
                  accentColor={pl.color_hex}
                />
              ))}
            </div>
          </div>
        ))}
      </section>
    </main>
  );
}
