/**
 * Core TypeScript domain aliases and API contract interfaces (no album covers).
 */

export type GameId = string;
export type PlayerId = string;
export type SpotifyTrackId = string;
export type SpotifyPlaylistId = string;
export type SpotifyDeviceId = string;
export type SlotIndex = number;
export type HexColor = string;

export type GameStatus = "in_progress" | "finished";

export type TurnPhase =
  | "choose_action"
  | "listening_and_placing"
  | "challenging"
  | "revealed"
  | "guaranteed_revealed"
  | "game_finished";

export type TurnResolutionOutcome =
  | "active_player_won"
  | "challenger_stole"
  | "discarded"
  | "guaranteed_purchase";

export type PlaylistSourceKind = "curated" | "user" | "custom_url";

export interface ColorPreset {
  readonly name: string;
  readonly hex_code: HexColor;
}

export interface AuthStatus {
  readonly spotify_configured: boolean;
  readonly authenticated: boolean;
  readonly display_name: string | null;
  readonly spotify_user_id: string | null;
  readonly is_premium: boolean;
}

export interface CuratedPlaylist {
  readonly playlist_id: SpotifyPlaylistId;
  readonly name: string;
  readonly category: string;
  readonly description: string;
}

export interface UserPlaylist {
  readonly playlist_id: SpotifyPlaylistId;
  readonly name: string;
  readonly description: string;
  readonly owner_name: string;
  readonly reported_total_tracks: number;
}

export interface PlaylistPreview {
  readonly playlist_id: SpotifyPlaylistId;
  readonly name: string;
  readonly description: string;
  readonly owner_name: string;
  readonly playable_tracks: number;
  readonly fresh_tracks: number;
}

export interface HistoryStats {
  readonly total_played_tracks: number;
  readonly last_played_at: string | null;
}

export interface HistoryResetResult {
  readonly cleared_tracks: number;
}

export interface TimelineCard {
  readonly spotify_id: SpotifyTrackId;
  readonly title: string;
  readonly artist: string;
  readonly year: number;
  readonly position_index: number;
  readonly acquired_turn: number;
}

export interface RevealedTrack {
  readonly spotify_id: SpotifyTrackId;
  readonly title: string;
  readonly artist: string;
  readonly year: number;
}

export interface ChallengePlacement {
  readonly player_id: PlayerId;
  readonly slot_index: SlotIndex;
}

export interface TurnState {
  readonly turn_number: number;
  readonly active_player_id: PlayerId;
  readonly phase: TurnPhase;
  readonly play_count: number;
  readonly max_plays: number;
  readonly snippet_duration_seconds: number;
  readonly placed_slot_index: SlotIndex | null;
  readonly challenges: readonly ChallengePlacement[];
  readonly revealed_track: RevealedTrack | null;
  readonly resolution_outcome: TurnResolutionOutcome | null;
  readonly resolution_winner_id: PlayerId | null;
  readonly winning_slot_index: SlotIndex | null;
  readonly awarded_token_player_id: PlayerId | null;
}

export interface PlayerState {
  readonly id: PlayerId;
  readonly name: string;
  readonly initials: string;
  readonly color_name: string;
  readonly color_hex: HexColor;
  readonly turn_order: number;
  readonly tokens: number;
  readonly card_count: number;
  readonly timeline: readonly TimelineCard[];
}

export interface GameState {
  readonly id: GameId;
  readonly status: GameStatus;
  readonly playlist_id: SpotifyPlaylistId;
  readonly playlist_name: string;
  readonly playlist_source: PlaylistSourceKind;
  readonly target_cards_to_win: number;
  readonly remaining_deck_cards: number;
  readonly discarded_cards: number;
  readonly current_player_id: PlayerId;
  readonly winner_player_id: PlayerId | null;
  readonly players: readonly PlayerState[];
  readonly turn: TurnState;
}

export interface ActiveGameSummary {
  readonly has_active_game: boolean;
  readonly game: GameState | null;
}

export interface PlayerSetupDraft {
  readonly name: string;
  readonly color_hex: HexColor;
  readonly color_name: string;
}

export interface CreateGamePayload {
  readonly players: readonly PlayerSetupDraft[];
  readonly playlist_ref: string;
  readonly playlist_source: PlaylistSourceKind;
}
