/**
 * Screen 3: 3-zone Game Board (compact opponents on top, enlarged active player center, controls bottom)
 * plus centered RevealModal upon card reveal.
 */

import { useEffect, useState } from "react";
import { hitsterApi } from "@/api/hitsterApi";
import { ActiveStage } from "@/components/board/ActiveStage";
import { ControlBar } from "@/components/board/ControlBar";
import { OpponentRow } from "@/components/board/OpponentRow";
import { RevealModal } from "@/components/board/RevealModal";
import { useSnippetTimer } from "@/hooks/useSnippetTimer";
import type {
  ChallengePlacement,
  GameState,
  PlayerId,
  SlotIndex,
  SpotifyDeviceId,
} from "@/types/domain";

export interface GameBoardPageProps {
  readonly game: GameState;
  readonly deviceId: SpotifyDeviceId | null;
  readonly sdkReady: boolean;
  readonly activateAudio: () => Promise<void>;
  readonly pauseLocal: () => Promise<void>;
  readonly resumeLocal: () => Promise<void>;
  readonly onGameUpdated: (nextGame: GameState) => void;
  readonly onExitToLobby: () => void;
  readonly onError: (message: string) => void;
}

export function GameBoardPage({
  game,
  deviceId,
  sdkReady,
  activateAudio,
  pauseLocal,
  resumeLocal,
  onGameUpdated,
  onExitToLobby,
  onError,
}: GameBoardPageProps) {
  const [draftPlacedSlot, setDraftPlacedSlot] = useState<SlotIndex | null>(null);
  const [selectedChallengerId, setSelectedChallengerId] = useState<PlayerId | null>(null);
  const [draggingChallengerId, setDraggingChallengerId] = useState<PlayerId | null>(null);
  const [bonusRecipientId, setBonusRecipientId] = useState<PlayerId | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);

  const snippetTimer = useSnippetTimer(game.turn.snippet_duration_seconds);

  // Reset per-phase UI draft selections whenever turn number or phase changes
  useEffect(() => {
    setDraftPlacedSlot(game.turn.placed_slot_index);
    setSelectedChallengerId(null);
    setDraggingChallengerId(null);
    setBonusRecipientId(null);
    if (game.turn.phase !== "listening_and_placing") {
      snippetTimer.resetTimer();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [game.turn.turn_number, game.turn.phase]);

  const activePlayer =
    game.players.find((p) => p.id === game.current_player_id) ?? game.players[0];

  // Order remaining players bottom-to-top so the next player in queue sits at the bottom,
  // directly above the active player's stage.
  const activeIdx = game.players.findIndex((p) => p.id === activePlayer.id);
  const opponentPlayers = [
    ...game.players.slice(activeIdx + 1),
    ...game.players.slice(0, activeIdx),
  ].reverse();

  const challengedPlayerIds = new Set(game.turn.challenges.map((c) => c.player_id));

  const runAction = async (fn: () => Promise<GameState>): Promise<GameState | null> => {
    setIsBusy(true);
    try {
      const updated = await fn();
      onGameUpdated(updated);
      return updated;
    } catch (err) {
      onError(err instanceof Error ? err.message : "Wystąpił błąd podczas wykonywania akcji.");
      return null;
    } finally {
      setIsBusy(false);
    }
  };

  const triggerAutoPlayIfReady = async (targetGame: GameState): Promise<void> => {
    if (
      targetGame.turn.phase !== "listening_and_placing" ||
      !deviceId ||
      !sdkReady
    ) {
      return;
    }
    try {
      const played = await hitsterApi.playSnippet(targetGame.id, deviceId);
      snippetTimer.startTimer();
      onGameUpdated(played);
    } catch (err) {
      onError(
        err instanceof Error
          ? err.message
          : "Wylosowano utwór, ale nie udało się automatycznie uruchomić audio.",
      );
    }
  };

  const handleDrawTrack = async (): Promise<void> => {
    await activateAudio();
    setIsBusy(true);
    try {
      const drawn = await hitsterApi.drawTurnTrack(game.id);
      onGameUpdated(drawn);
      await triggerAutoPlayIfReady(drawn);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Nie udało się wylosować utworu.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleSkipTrack = async (): Promise<void> => {
    await activateAudio();
    await pauseLocal();
    snippetTimer.resetTimer();
    setDraftPlacedSlot(null);
    setIsBusy(true);
    try {
      const skipped = await hitsterApi.skipTurnTrack(game.id);
      onGameUpdated(skipped);
      await triggerAutoPlayIfReady(skipped);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Nie udało się pominąć utworu.");
    } finally {
      setIsBusy(false);
    }
  };

  const handlePlaySnippet = async (): Promise<void> => {
    if (!deviceId) {
      onError("Odtwarzacz Spotify Web Playback SDK nie jest jeszcze połączony.");
      return;
    }
    await activateAudio();
    setIsBusy(true);
    try {
      const updated = await hitsterApi.playSnippet(game.id, deviceId);
      snippetTimer.startTimer();
      onGameUpdated(updated);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Nie udało się odtworzyć utworu.");
    } finally {
      setIsBusy(false);
    }
  };

  const handlePauseSnippet = async (): Promise<void> => {
    snippetTimer.pauseTimer();
    await pauseLocal();
    try {
      await hitsterApi.pauseSnippet(game.id, deviceId);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Nie udało się zatrzymać odtwarzania.");
    }
  };

  const handleResumeSnippet = async (): Promise<void> => {
    if (!deviceId) {
      onError("Odtwarzacz Spotify Web Playback SDK nie jest jeszcze połączony.");
      return;
    }
    const remaining = Math.max(1, Math.ceil(snippetTimer.remainingSeconds));
    try {
      await resumeLocal();
      snippetTimer.resumeTimer();
      await hitsterApi.resumeSnippet(game.id, deviceId, remaining);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Nie udało się wznowić odtwarzania.");
    }
  };

  const handlePlaceChallenge = async (
    playerId: PlayerId,
    slotIndex: SlotIndex,
  ): Promise<void> => {
    if (game.turn.phase !== "challenging") {
      return;
    }
    if (slotIndex === game.turn.placed_slot_index) {
      return;
    }
    // Moving an existing challenger token replaces their previous slot atomically
    const filtered = game.turn.challenges.filter(
      (c) => c.player_id !== playerId && c.slot_index !== slotIndex,
    );
    const nextChallenges: ChallengePlacement[] = [
      ...filtered,
      { player_id: playerId, slot_index: slotIndex },
    ];
    setSelectedChallengerId(null);
    setDraggingChallengerId(null);
    await runAction(() => hitsterApi.updateChallenges(game.id, nextChallenges));
  };

  const handleRemoveChallengeFromSlot = async (slotIndex: SlotIndex): Promise<void> => {
    if (game.turn.phase !== "challenging") {
      return;
    }
    const nextChallenges = game.turn.challenges.filter((c) => c.slot_index !== slotIndex);
    setSelectedChallengerId(null);
    await runAction(() => hitsterApi.updateChallenges(game.id, nextChallenges));
  };

  const showRevealModal =
    (game.turn.phase === "revealed" || game.turn.phase === "guaranteed_revealed") &&
    game.turn.revealed_track !== null;

  return (
    <div className="game-board">
      {/* Compact top bar with match info */}
      <header className="board-topbar">
        <div className="board-topbar__brand">
          <span className="board-topbar__logo">HITSTER</span>
          <span className="board-topbar__playlist">{game.playlist_name}</span>
        </div>

        <div className="board-topbar__meta">
          <span>Cel: {game.target_cards_to_win} kart</span>
          <span>Odrzucone: {game.discarded_cards}</span>
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => {
              void pauseLocal();
              void hitsterApi.pauseSnippet(game.id, deviceId).catch(() => undefined);
              onExitToLobby();
            }}
          >
            Lobby / Menu
          </button>
        </div>
      </header>

      {/* TOP ZONE: Compact rows of all remaining players */}
      <section className="opponents-zone" aria-label="Talie pozostałych graczy">
        {opponentPlayers.map((opponent) => (
          <OpponentRow
            key={opponent.id}
            player={opponent}
            targetCardsToWin={game.target_cards_to_win}
            phase={game.turn.phase}
            currentTurnNumber={game.turn.turn_number}
            hasPlacedChallengeThisTurn={challengedPlayerIds.has(opponent.id)}
            isSelectedChallenger={selectedChallengerId === opponent.id}
            isRoundWinner={
              game.turn.phase === "revealed" &&
              game.turn.resolution_winner_id === opponent.id
            }
            onSelectChallenger={(pid) =>
              setSelectedChallengerId((curr) => (curr === pid ? null : pid))
            }
            onDragStartChallenger={(pid) => setDraggingChallengerId(pid)}
            onDragEndChallenger={() => setDraggingChallengerId(null)}
          />
        ))}
      </section>

      {/* MIDDLE ZONE: Enlarged & highlighted active player's timeline */}
      <ActiveStage
        activePlayer={activePlayer}
        allPlayers={game.players}
        targetCardsToWin={game.target_cards_to_win}
        turn={game.turn}
        draftPlacedSlot={draftPlacedSlot}
        selectedChallengerId={selectedChallengerId}
        draggingChallengerId={draggingChallengerId}
        onSelectMysterySlot={(slotIdx) => setDraftPlacedSlot(slotIdx)}
        onPlaceChallenge={(pid, slotIdx) => void handlePlaceChallenge(pid, slotIdx)}
        onSelectChallenger={(pid) =>
          setSelectedChallengerId((curr) => (curr === pid ? null : pid))
        }
        onDragStartChallenger={(pid) => setDraggingChallengerId(pid)}
        onDragEndChallenger={() => setDraggingChallengerId(null)}
        onRemoveChallengeFromSlot={(slotIdx) =>
          void handleRemoveChallengeFromSlot(slotIdx)
        }
      />

      {/* BOTTOM ZONE: Audio player & contextual phase controls */}
      <ControlBar
        activePlayer={activePlayer}
        allPlayers={game.players}
        turn={game.turn}
        remainingDeckCards={game.remaining_deck_cards}
        draftPlacedSlot={draftPlacedSlot}
        sdkReady={sdkReady}
        isSnippetRunning={snippetTimer.isTimerRunning}
        isPausedMidSnippet={snippetTimer.isPausedMidSnippet}
        snippetElapsedSeconds={snippetTimer.elapsedSeconds}
        isBusy={isBusy}
        onDrawTrack={() => void handleDrawTrack()}
        onBuyGuaranteedCard={() => {
          snippetTimer.resetTimer();
          void pauseLocal();
          void runAction(() => hitsterApi.buyGuaranteedCard(game.id));
        }}
        onPlaySnippet={() => void handlePlaySnippet()}
        onPauseSnippet={() => void handlePauseSnippet()}
        onResumeSnippet={() => void handleResumeSnippet()}
        onSkipTrack={() => void handleSkipTrack()}
        onConfirmPlacement={() => {
          if (draftPlacedSlot !== null) {
            void runAction(() => hitsterApi.placeTurnCard(game.id, draftPlacedSlot));
          }
        }}
        onRevealCard={() => {
          snippetTimer.resetTimer();
          void pauseLocal();
          void runAction(() => hitsterApi.revealTurnCard(game.id));
        }}
      />

      {/* Centered large card reveal modal */}
      {showRevealModal && (
        <RevealModal
          turn={game.turn}
          players={game.players}
          bonusRecipientId={bonusRecipientId}
          isBusy={isBusy}
          onSelectBonusRecipient={setBonusRecipientId}
          onFinishTurn={() =>
            void runAction(() => hitsterApi.finishTurn(game.id, bonusRecipientId))
          }
        />
      )}
    </div>
  );
}
