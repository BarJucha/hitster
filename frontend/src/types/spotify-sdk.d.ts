/**
 * Strict browser global declarations for the Spotify Web Playback SDK.
 */

export interface SpotifyPlayerInit {
  name: string;
  getOAuthToken: (cb: (token: string) => void) => void;
  volume?: number;
}

export interface SpotifyReadyEvent {
  device_id: string;
}

export interface SpotifyErrorEvent {
  message: string;
}

export interface SpotifyPlaybackState {
  paused: boolean;
  position: number;
  duration: number;
}

export interface SpotifyWebPlayer {
  connect(): Promise<boolean>;
  disconnect(): void;
  togglePlay(): Promise<void>;
  pause(): Promise<void>;
  resume(): Promise<void>;
  activateElement(): Promise<void>;
  addListener(event: "ready" | "not_ready", cb: (data: SpotifyReadyEvent) => void): boolean;
  addListener(
    event:
      | "initialization_error"
      | "authentication_error"
      | "account_error"
      | "playback_error",
    cb: (data: SpotifyErrorEvent) => void,
  ): boolean;
  addListener(
    event: "player_state_changed",
    cb: (state: SpotifyPlaybackState | null) => void,
  ): boolean;
  removeListener(event: string): boolean;
}

declare global {
  interface Window {
    onSpotifyWebPlaybackSDKReady?: () => void;
    Spotify?: {
      Player: new (options: SpotifyPlayerInit) => SpotifyWebPlayer;
    };
  }
}
