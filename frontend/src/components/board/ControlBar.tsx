/**
 * Bottom-zone audio snippet controller, mystery/revealed card display, and phase action buttons.
 */

import { MysteryCard } from "@/components/cards/MysteryCard";
import type {
  PlayerId,
  PlayerState,
  SlotIndex,
  TurnResolutionOutcome,
  TurnState,
} from "@/types/domain";

export interface ControlBarProps {
  readonly activePlayer: PlayerState;
  readonly allPlayers: readonly PlayerState[];
  readonly turn: TurnState;
  readonly remainingDeckCards: number;
  readonly draftPlacedSlot: SlotIndex | null;
  readonly bonusRecipientId: PlayerId | null;
  readonly sdkReady: boolean;
  readonly isSnippetRunning: boolean;
  readonly snippetElapsedSeconds: number;
  readonly isBusy: boolean;
  readonly onDrawTrack: () => void;
  readonly onBuyGuaranteedCard: () => void;
  readonly onPlaySnippet: () => void;
  readonly onPauseSnippet: () => void;
  readonly onSkipTrack: () => void;
  readonly onConfirmPlacement: () => void;
  readonly onRevealCard: () => void;
  readonly onSelectBonusRecipient: (playerId: PlayerId | null) => void;
  readonly onFinishTurn: () => void;
}

function describeOutcome(
  outcome: TurnResolutionOutcome | null,
  winnerName: string | null,
): { badge: string; tone: "win" | "steal" | "miss" } {
  switch (outcome) {
    case "active_player_won":
      return {
        badge: `Trafienie! ${winnerName ?? "Gracz"} zdobywa kartę!`,
        tone: "win",
      };
    case "challenger_stole":
      return {
        badge: `Przechwycenie! ${winnerName ?? "Przeciwnik"} przejmuje kartę do swojej talii!`,
        tone: "steal",
      };
    case "guaranteed_purchase":
      return {
        badge: `Kupiono gwarantowaną kartę za 3 żetony (${winnerName ?? "Gracz"})!`,
        tone: "win",
      };
    default:
      return {
        badge: "Nikt nie trafił — karta ląduje na stosie odrzuconym.",
        tone: "miss",
      };
  }
}

export function ControlBar({
  activePlayer,
  allPlayers,
  turn,
  remainingDeckCards,
  draftPlacedSlot,
  bonusRecipientId,
  sdkReady,
  isSnippetRunning,
  snippetElapsedSeconds,
  isBusy,
  onDrawTrack,
  onBuyGuaranteedCard,
  onPlaySnippet,
  onPauseSnippet,
  onSkipTrack,
  onConfirmPlacement,
  onRevealCard,
  onSelectBonusRecipient,
  onFinishTurn,
}: ControlBarProps) {
  const canListenPhase = turn.phase === "listening_and_placing";
  const playsRemaining = Math.max(0, turn.max_plays - turn.play_count);
  const progressPercent = Math.min(
    100,
    (snippetElapsedSeconds / Math.max(1, turn.snippet_duration_seconds)) * 100,
  );

  const winnerPlayer = turn.resolution_winner_id
    ? allPlayers.find((p) => p.id === turn.resolution_winner_id) ?? null
    : null;
  const outcomeSummary = describeOutcome(
    turn.resolution_outcome,
    winnerPlayer?.name ?? null,
  );

  return (
    <footer className="control-bar">
      {/* Left section: Audio snippet player */}
      <div className="control-bar__audio">
        <div className="audio-controls">
          {canListenPhase ? (
            <>
              <button
                type="button"
                className="btn btn--primary"
                disabled={isBusy || !sdkReady || playsRemaining <= 0}
                onClick={onPlaySnippet}
                title={
                  !sdkReady
                    ? "Oczekiwanie na gotowość odtwarzacza Spotify Web Playback SDK..."
                    : playsRemaining <= 0
                      ? "Wykorzystano wszystkie 3 odsłuchania tego utworu"
                      : turn.play_count === 0
                        ? "Odtwórz fragment utworu"
                        : "Powtórz odsłuchanie fragmentu"
                }
              >
                {turn.play_count === 0 ? "▶ Odtwórz utwór" : "↻ Powtórz odsłuch"}
              </button>

              {isSnippetRunning && (
                <button
                  type="button"
                  className="btn btn--ghost"
                  disabled={isBusy}
                  onClick={onPauseSnippet}
                >
                  ⏸ Pauza
                </button>
              )}
            </>
          ) : (
            <div className="audio-idle-pill">
              <span
                className={`sdk-dot ${sdkReady ? "sdk-dot--ok" : "sdk-dot--wait"}`}
              />
              {sdkReady ? "Odtwarzacz Spotify gotowy" : "Łączenie z odtwarzaczem SDK..."}
            </div>
          )}
        </div>

        <div className="audio-meta">
          <div className="audio-progress-track">
            <div
              className="audio-progress-fill"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
          <div className="audio-meta__stats">
            <span>
              Odsłuchania: <strong>{turn.play_count}</strong> / {turn.max_plays}
            </span>
            <span>Pula talii: {remainingDeckCards}</span>
          </div>
        </div>
      </div>

      {/* Center section: Mystery card or revealed song + outcome */}
      <div className="control-bar__center">
        {(turn.phase === "listening_and_placing" ||
          turn.phase === "challenging" ||
          turn.phase === "revealed" ||
          turn.phase === "guaranteed_revealed") && (
          <MysteryCard
            accentColor={winnerPlayer?.color_hex ?? activePlayer.color_hex}
            draggable={turn.phase === "listening_and_placing"}
            isPlacedOnBoard={draftPlacedSlot !== null || turn.placed_slot_index !== null}
            revealedTrack={turn.revealed_track}
          />
        )}

        {(turn.phase === "revealed" || turn.phase === "guaranteed_revealed") && (
          <div className={`outcome-banner outcome-banner--${outcomeSummary.tone}`}>
            {outcomeSummary.badge}
          </div>
        )}
      </div>

      {/* Right section: Phase-contextual actions */}
      <div className="control-bar__actions">
        {turn.phase === "choose_action" && (
          <>
            <button
              type="button"
              className="btn btn--gold"
              disabled={isBusy || activePlayer.tokens < 3}
              onClick={onBuyGuaranteedCard}
              title="Wymień 3 żetony na gwarantowaną kartę bez zgadywania"
            >
              Kup gwarantowaną kartę (3 ●)
            </button>
            <button
              type="button"
              className="btn btn--primary btn--lg"
              disabled={isBusy}
              onClick={onDrawTrack}
            >
              Losuj utwór →
            </button>
          </>
        )}

        {turn.phase === "listening_and_placing" && (
          <>
            <button
              type="button"
              className="btn btn--ghost"
              disabled={isBusy || activePlayer.tokens < 1 || remainingDeckCards < 1}
              onClick={onSkipTrack}
              title="Odrzuć bieżący utwór i wylosuj kolejny za 1 żeton"
            >
              Pomiń utwór (1 ●)
            </button>
            <button
              type="button"
              className="btn btn--primary btn--lg"
              disabled={isBusy || draftPlacedSlot === null}
              onClick={onConfirmPlacement}
            >
              Zatwierdź wybór →
            </button>
          </>
        )}

        {turn.phase === "challenging" && (
          <button
            type="button"
            className="btn btn--accent btn--lg"
            disabled={isBusy}
            onClick={onRevealCard}
          >
            Odkryj kartę! ({turn.challenges.length} sprzeciwów)
          </button>
        )}

        {(turn.phase === "revealed" || turn.phase === "guaranteed_revealed") && (
          <div className="finish-turn-panel">
            <div className="bonus-selector">
              <span className="bonus-selector__label">+1 żeton z banku (opcjonalnie):</span>
              <div className="bonus-selector__pills">
                <button
                  type="button"
                  className={`bonus-pill ${bonusRecipientId === null ? "bonus-pill--active" : ""}`}
                  onClick={() => onSelectBonusRecipient(null)}
                >
                  Brak
                </button>
                {allPlayers.map((pl) => (
                  <button
                    key={pl.id}
                    type="button"
                    className={`bonus-pill ${bonusRecipientId === pl.id ? "bonus-pill--active" : ""}`}
                    style={{ "--pill-color": pl.color_hex } as React.CSSProperties}
                    onClick={() => onSelectBonusRecipient(pl.id)}
                  >
                    {pl.name}
                  </button>
                ))}
              </div>
            </div>

            <button
              type="button"
              className="btn btn--primary btn--lg"
              disabled={isBusy}
              onClick={onFinishTurn}
            >
              Następna tura →
            </button>
          </div>
        )}
      </div>
    </footer>
  );
}
