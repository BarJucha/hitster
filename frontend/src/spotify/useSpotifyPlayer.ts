/**
 * React hook managing the browser-embedded Spotify Web Playback SDK instance.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { hitsterApi } from "@/api/hitsterApi";
import type { SpotifyDeviceId } from "@/types/domain";
import type { SpotifyWebPlayer } from "@/types/spotify-sdk";

const SPOTIFY_SDK_SCRIPT_ID = "spotify-web-playback-sdk";
const SPOTIFY_SDK_SRC = "https://sdk.scdn.co/spotify-player.js";

export interface SpotifyPlayerHookState {
  readonly deviceId: SpotifyDeviceId | null;
  readonly isReady: boolean;
  readonly isPlaying: boolean;
  readonly sdkError: string | null;
  readonly activateAudio: () => Promise<void>;
  readonly pauseLocal: () => Promise<void>;
  readonly resumeLocal: () => Promise<void>;
}

export function useSpotifyPlayer(enabled: boolean): SpotifyPlayerHookState {
  const [deviceId, setDeviceId] = useState<SpotifyDeviceId | null>(null);
  const [isReady, setIsReady] = useState<boolean>(false);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [sdkError, setSdkError] = useState<string | null>(null);
  const playerRef = useRef<SpotifyWebPlayer | null>(null);

  useEffect(() => {
    if (!enabled) {
      if (playerRef.current) {
        playerRef.current.disconnect();
        playerRef.current = null;
      }
      setDeviceId(null);
      setIsReady(false);
      setIsPlaying(false);
      return;
    }

    let cancelled = false;

    const initializePlayer = (): void => {
      if (cancelled || !window.Spotify || playerRef.current) {
        return;
      }

      const player = new window.Spotify.Player({
        name: "Hitster Party Player",
        volume: 0.85,
        getOAuthToken: (callback: (token: string) => void) => {
          hitsterApi
            .getSdkToken()
            .then((token) => callback(token))
            .catch(() => {
              setSdkError("Nie udało się pobrać tokena Spotify Web Playback SDK.");
            });
        },
      });

      player.addListener("ready", ({ device_id }) => {
        if (!cancelled) {
          setDeviceId(device_id);
          setIsReady(true);
          setSdkError(null);
        }
      });

      player.addListener("not_ready", () => {
        if (!cancelled) {
          setIsReady(false);
        }
      });

      player.addListener("player_state_changed", (state) => {
        if (!cancelled) {
          setIsPlaying(Boolean(state && !state.paused));
        }
      });

      player.addListener("initialization_error", ({ message }) => {
        if (!cancelled) {
          setSdkError(`Błąd inicjalizacji SDK: ${message}`);
        }
      });

      player.addListener("authentication_error", ({ message }) => {
        if (!cancelled) {
          setSdkError(`Błąd autoryzacji SDK: ${message}`);
        }
      });

      player.addListener("account_error", () => {
        if (!cancelled) {
          setSdkError("Odtwarzacz w przeglądarce wymaga aktywnego konta Spotify Premium.");
        }
      });

      player.addListener("playback_error", ({ message }) => {
        if (!cancelled) {
          setSdkError(`Błąd odtwarzania audio: ${message}`);
        }
      });

      void player.connect();
      playerRef.current = player;
    };

    if (window.Spotify) {
      initializePlayer();
    } else {
      window.onSpotifyWebPlaybackSDKReady = initializePlayer;
      if (!document.getElementById(SPOTIFY_SDK_SCRIPT_ID)) {
        const script = document.createElement("script");
        script.id = SPOTIFY_SDK_SCRIPT_ID;
        script.src = SPOTIFY_SDK_SRC;
        script.async = true;
        document.body.appendChild(script);
      }
    }

    return () => {
      cancelled = true;
      if (playerRef.current) {
        playerRef.current.disconnect();
        playerRef.current = null;
      }
    };
  }, [enabled]);

  const activateAudio = useCallback(async (): Promise<void> => {
    if (playerRef.current) {
      try {
        await playerRef.current.activateElement();
      } catch {
        // Older SDK builds may not require activateElement
      }
    }
  }, []);

  const pauseLocal = useCallback(async (): Promise<void> => {
    if (playerRef.current) {
      try {
        await playerRef.current.pause();
      } catch {
        // Ignore if already paused
      }
    }
  }, []);

  const resumeLocal = useCallback(async (): Promise<void> => {
    if (playerRef.current) {
      await playerRef.current.resume();
    }
  }, []);

  return {
    deviceId,
    isReady,
    isPlaying,
    sdkError,
    activateAudio,
    pauseLocal,
    resumeLocal,
  };
}
