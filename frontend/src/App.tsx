/**
 * Root Hitster application coordinating screens, Spotify OAuth status, and Web Playback SDK.
 */

import { useCallback, useEffect, useState } from "react";
import { hitsterApi } from "@/api/hitsterApi";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { ConnectPage } from "@/pages/ConnectPage";
import { GameBoardPage } from "@/pages/GameBoardPage";
import { LobbyPage } from "@/pages/LobbyPage";
import { VictoryPage } from "@/pages/VictoryPage";
import { useSpotifyPlayer } from "@/spotify/useSpotifyPlayer";
import type {
  AuthStatus,
  ColorPreset,
  CreateGamePayload,
  GameState,
  PlayerSetupDraft,
} from "@/types/domain";

type ScreenView = "connect" | "lobby" | "board" | "victory";

export function App() {
  const [screen, setScreen] = useState<ScreenView>("connect");
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null);
  const [colorPresets, setColorPresets] = useState<ColorPreset[]>([]);
  const [activeGame, setActiveGame] = useState<GameState | null>(null);
  const [lastPlayersDraft, setLastPlayersDraft] = useState<
    readonly PlayerSetupDraft[] | undefined
  >(undefined);
  const [isRematchLoading, setIsRematchLoading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const sdkEnabled = Boolean(authStatus?.authenticated);
  const spotifyPlayer = useSpotifyPlayer(sdkEnabled);

  useEffect(() => {
    if (spotifyPlayer.sdkError) {
      setErrorMessage(spotifyPlayer.sdkError);
    }
  }, [spotifyPlayer.sdkError]);

  const bootstrap = useCallback(async () => {
    const params = new URLSearchParams(window.location.search);
    const oauthErr = params.get("auth_error");
    if (oauthErr) {
      setErrorMessage(oauthErr);
    }
    if (params.has("auth") || params.has("auth_error")) {
      window.history.replaceState({}, "", window.location.pathname);
    }

    try {
      const [status, colors, resumable] = await Promise.all([
        hitsterApi.getAuthStatus(),
        hitsterApi.getColorPresets(),
        hitsterApi.getActiveGame(),
      ]);
      setAuthStatus(status);
      setColorPresets(colors);
      if (resumable.has_active_game && resumable.game) {
        setActiveGame(resumable.game);
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Nie udało się połączyć z serwerem Hitster.",
      );
    }
  }, []);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  const handleGameStateChange = (nextGame: GameState): void => {
    setActiveGame(nextGame);
    if (nextGame.status === "finished" || nextGame.turn.phase === "game_finished") {
      setScreen("victory");
    } else {
      setScreen("board");
    }
  };

  const handleCreateGame = async (payload: CreateGamePayload): Promise<void> => {
    try {
      await spotifyPlayer.activateAudio();
      const created = await hitsterApi.createGame(payload);
      setLastPlayersDraft(payload.players);
      handleGameStateChange(created);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Nie udało się utworzyć nowej gry.",
      );
    }
  };

  const handlePlayAgainSameSetup = async (): Promise<void> => {
    if (!activeGame) {
      return;
    }
    setIsRematchLoading(true);
    try {
      const playersDraft: PlayerSetupDraft[] = activeGame.players.map((p) => ({
        name: p.name,
        color_hex: p.color_hex,
        color_name: p.color_name,
      }));
      const created = await hitsterApi.createGame({
        players: playersDraft,
        playlist_ref: activeGame.playlist_id,
        playlist_source: activeGame.playlist_source,
      });
      setLastPlayersDraft(playersDraft);
      handleGameStateChange(created);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Nie udało się rozpocząć rewanżu.",
      );
    } finally {
      setIsRematchLoading(false);
    }
  };

  const handleLogout = async (): Promise<void> => {
    try {
      await hitsterApi.logout();
      const freshStatus = await hitsterApi.getAuthStatus();
      setAuthStatus(freshStatus);
      setScreen("connect");
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Błąd wylogowania.");
    }
  };

  if (!authStatus) {
    return (
      <div className="centered-screen">
        <div className="loading-pulse">Ładowanie aplikacji Hitster...</div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <ErrorBanner message={errorMessage} onDismiss={() => setErrorMessage(null)} />

      {screen === "connect" && (
        <ConnectPage
          authStatus={authStatus}
          resumableGame={
            activeGame && activeGame.status === "in_progress" ? activeGame : null
          }
          sdkReady={spotifyPlayer.isReady}
          onContinueToLobby={() => setScreen("lobby")}
          onResumeGame={(game) => handleGameStateChange(game)}
          onLogout={() => void handleLogout()}
        />
      )}

      {screen === "lobby" && (
        <LobbyPage
          colorPresets={colorPresets}
          initialPlayers={lastPlayersDraft}
          sdkReady={spotifyPlayer.isReady}
          onBackToConnect={() => setScreen("connect")}
          onGameCreated={handleCreateGame}
          onError={(msg) => setErrorMessage(msg)}
        />
      )}

      {screen === "board" && activeGame && (
        <GameBoardPage
          game={activeGame}
          deviceId={spotifyPlayer.deviceId}
          sdkReady={spotifyPlayer.isReady}
          activateAudio={spotifyPlayer.activateAudio}
          pauseLocal={spotifyPlayer.pauseLocal}
          resumeLocal={spotifyPlayer.resumeLocal}
          onGameUpdated={handleGameStateChange}
          onExitToLobby={() => setScreen("lobby")}
          onError={(msg) => setErrorMessage(msg)}
        />
      )}

      {screen === "victory" && activeGame && (
        <VictoryPage
          game={activeGame}
          isRematchLoading={isRematchLoading}
          onPlayAgainSameSetup={() => void handlePlayAgainSameSetup()}
          onBackToLobby={() => setScreen("lobby")}
        />
      )}
    </div>
  );
}
