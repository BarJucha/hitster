/**
 * Strongly-typed service class covering all Hitster backend REST endpoints.
 */

import { HttpClient } from "@/api/httpClient";
import type {
  ActiveGameSummary,
  AuthStatus,
  ChallengePlacement,
  ColorPreset,
  CreateGamePayload,
  CuratedPlaylist,
  GameId,
  GameState,
  HistoryResetResult,
  HistoryStats,
  PlayerId,
  PlaylistPreview,
  SlotIndex,
  SpotifyDeviceId,
  UserPlaylist,
} from "@/types/domain";

interface SdkTokenDto {
  readonly access_token: string;
}

export class HitsterApi {
  private readonly http: HttpClient;

  public constructor(http: HttpClient = new HttpClient("/api")) {
    this.http = http;
  }

  public getLoginRedirectUrl(): string {
    return "/api/auth/login";
  }

  public getAuthStatus(): Promise<AuthStatus> {
    return this.http.get<AuthStatus>("/auth/status");
  }

  public async getSdkToken(): Promise<string> {
    const dto = await this.http.get<SdkTokenDto>("/auth/sdk-token");
    return dto.access_token;
  }

  public logout(): Promise<void> {
    return this.http.post<void>("/auth/logout");
  }

  public getColorPresets(): Promise<ColorPreset[]> {
    return this.http.get<ColorPreset[]>("/config/colors");
  }

  public getCuratedPlaylists(): Promise<CuratedPlaylist[]> {
    return this.http.get<CuratedPlaylist[]>("/playlists/curated");
  }

  public getUserPlaylists(): Promise<UserPlaylist[]> {
    return this.http.get<UserPlaylist[]>("/playlists/me");
  }

  public previewPlaylist(playlistRef: string): Promise<PlaylistPreview> {
    return this.http.post<PlaylistPreview>("/playlists/preview", {
      playlist_ref: playlistRef,
    });
  }

  public getHistoryStats(): Promise<HistoryStats> {
    return this.http.get<HistoryStats>("/history/stats");
  }

  public clearHistory(): Promise<HistoryResetResult> {
    return this.http.delete<HistoryResetResult>("/history");
  }

  public getActiveGame(): Promise<ActiveGameSummary> {
    return this.http.get<ActiveGameSummary>("/games/active");
  }

  public createGame(payload: CreateGamePayload): Promise<GameState> {
    return this.http.post<GameState>("/games", payload);
  }

  public getGame(gameId: GameId): Promise<GameState> {
    return this.http.get<GameState>(`/games/${gameId}`);
  }

  public drawTurnTrack(gameId: GameId): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/turn/draw`);
  }

  public buyGuaranteedCard(gameId: GameId): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/turn/buy-card`);
  }

  public skipTurnTrack(gameId: GameId): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/turn/skip`);
  }

  public placeTurnCard(gameId: GameId, slotIndex: SlotIndex): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/turn/place`, {
      slot_index: slotIndex,
    });
  }

  public updateChallenges(
    gameId: GameId,
    challenges: readonly ChallengePlacement[],
  ): Promise<GameState> {
    return this.http.put<GameState>(`/games/${gameId}/turn/challenges`, {
      challenges,
    });
  }

  public revealTurnCard(gameId: GameId): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/turn/reveal`);
  }

  public finishTurn(
    gameId: GameId,
    bonusTokenPlayerId: PlayerId | null,
  ): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/turn/finish`, {
      bonus_token_player_id: bonusTokenPlayerId,
    });
  }

  public playSnippet(gameId: GameId, deviceId: SpotifyDeviceId): Promise<GameState> {
    return this.http.post<GameState>(`/games/${gameId}/playback/play`, {
      device_id: deviceId,
    });
  }

  public pauseSnippet(
    gameId: GameId,
    deviceId: SpotifyDeviceId | null,
  ): Promise<void> {
    return this.http.post<void>(`/games/${gameId}/playback/pause`, {
      device_id: deviceId,
    });
  }

  public resumeSnippet(
    gameId: GameId,
    deviceId: SpotifyDeviceId,
    remainingSeconds: number,
  ): Promise<void> {
    return this.http.post<void>(`/games/${gameId}/playback/resume`, {
      device_id: deviceId,
      remaining_seconds: Math.max(1, Math.ceil(remainingSeconds)),
    });
  }
}

export const hitsterApi = new HitsterApi();
