/**
 * Screen 2: Game setup lobby (2-6 players, unique token colors, playlist tabs, fresh-track history).
 */

import { useCallback, useEffect, useState } from "react";
import { hitsterApi } from "@/api/hitsterApi";
import type {
  ColorPreset,
  CreateGamePayload,
  CuratedPlaylist,
  HistoryStats,
  PlayerSetupDraft,
  PlaylistPreview,
  PlaylistSourceKind,
  UserPlaylist,
} from "@/types/domain";

export interface LobbyPageProps {
  readonly colorPresets: readonly ColorPreset[];
  readonly initialPlayers?: readonly PlayerSetupDraft[];
  readonly sdkReady: boolean;
  readonly onBackToConnect: () => void;
  readonly onGameCreated: (payload: CreateGamePayload) => Promise<void>;
  readonly onError: (message: string) => void;
}

const DEFAULT_FALLBACK_COLORS: readonly ColorPreset[] = [
  { name: "Cyjan neonowy", hex_code: "#00E5FF" },
  { name: "Magenta", hex_code: "#FF3B9A" },
  { name: "Bursztyn", hex_code: "#FFB800" },
  { name: "Szmaragd", hex_code: "#00E676" },
  { name: "Fiolet elektryczny", hex_code: "#A855F7" },
  { name: "Koral", hex_code: "#FF5733" },
];

export function LobbyPage({
  colorPresets,
  initialPlayers,
  sdkReady,
  onBackToConnect,
  onGameCreated,
  onError,
}: LobbyPageProps) {
  const palette = colorPresets.length >= 6 ? colorPresets : DEFAULT_FALLBACK_COLORS;

  const [players, setPlayers] = useState<PlayerSetupDraft[]>(() => {
    if (initialPlayers && initialPlayers.length >= 2) {
      return [...initialPlayers];
    }
    return [
      { name: "Gracz 1", color_hex: palette[0].hex_code, color_name: palette[0].name },
      { name: "Gracz 2", color_hex: palette[1].hex_code, color_name: palette[1].name },
    ];
  });

  const [activeTab, setActiveTab] = useState<PlaylistSourceKind>("user");
  const [curatedList, setCuratedList] = useState<CuratedPlaylist[]>([]);
  const [userPlaylists, setUserPlaylists] = useState<UserPlaylist[]>([]);
  const [isLoadingUserPlaylists, setIsLoadingUserPlaylists] = useState<boolean>(false);

  const [selectedPlaylistRef, setSelectedPlaylistRef] = useState<string>("");
  const [customUrlInput, setCustomUrlInput] = useState<string>("");
  const [preview, setPreview] = useState<PlaylistPreview | null>(null);
  const [isPreviewLoading, setIsPreviewLoading] = useState<boolean>(false);

  const [historyStats, setHistoryStats] = useState<HistoryStats | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  const refreshHistoryStats = useCallback(async () => {
    try {
      const stats = await hitsterApi.getHistoryStats();
      setHistoryStats(stats);
    } catch {
      // Non-critical stats banner
    }
  }, []);

  const loadPreview = useCallback(
    async (playlistRef: string) => {
      if (!playlistRef.trim()) {
        setPreview(null);
        return;
      }
      setIsPreviewLoading(true);
      try {
        const result = await hitsterApi.previewPlaylist(playlistRef);
        setPreview(result);
      } catch (err) {
        setPreview(null);
        onError(err instanceof Error ? err.message : "Nie udało się wczytać playlisty.");
      } finally {
        setIsPreviewLoading(false);
      }
    },
    [onError],
  );

  useEffect(() => {
    void refreshHistoryStats();
    hitsterApi
      .getCuratedPlaylists()
      .then((items) => setCuratedList(items))
      .catch(() => undefined);

    setIsLoadingUserPlaylists(true);
    hitsterApi
      .getUserPlaylists()
      .then((mine) => {
        setUserPlaylists(mine);
        if (mine.length > 0) {
          setSelectedPlaylistRef(mine[0].playlist_id);
          void loadPreview(mine[0].playlist_id);
        }
      })
      .catch((err) => {
        onError(
          err instanceof Error
            ? err.message
            : "Nie udało się pobrać Twoich playlist ze Spotify.",
        );
      })
      .finally(() => setIsLoadingUserPlaylists(false));
  }, [loadPreview, onError, refreshHistoryStats]);

  const handleSwitchTab = async (tab: PlaylistSourceKind): Promise<void> => {
    setActiveTab(tab);
    setPreview(null);

    if (tab === "curated" && curatedList.length > 0) {
      const firstId = curatedList[0].playlist_id;
      setSelectedPlaylistRef(firstId);
      await loadPreview(firstId);
    } else if (tab === "user") {
      setSelectedPlaylistRef("");
      if (userPlaylists.length === 0) {
        setIsLoadingUserPlaylists(true);
        try {
          const mine = await hitsterApi.getUserPlaylists();
          setUserPlaylists(mine);
          if (mine.length > 0) {
            setSelectedPlaylistRef(mine[0].playlist_id);
            await loadPreview(mine[0].playlist_id);
          }
        } catch (err) {
          onError(
            err instanceof Error
              ? err.message
              : "Nie udało się pobrać Twoich playlist ze Spotify.",
          );
        } finally {
          setIsLoadingUserPlaylists(false);
        }
      } else {
        setSelectedPlaylistRef(userPlaylists[0].playlist_id);
        await loadPreview(userPlaylists[0].playlist_id);
      }
    } else {
      setSelectedPlaylistRef(customUrlInput);
    }
  };

  const handleAddPlayer = (): void => {
    if (players.length >= 6) {
      return;
    }
    const usedHexes = new Set(players.map((p) => p.color_hex.toUpperCase()));
    const freeColor =
      palette.find((c) => !usedHexes.has(c.hex_code.toUpperCase())) ?? palette[0];

    setPlayers((prev) => [
      ...prev,
      {
        name: `Gracz ${prev.length + 1}`,
        color_hex: freeColor.hex_code,
        color_name: freeColor.name,
      },
    ]);
  };

  const handleRemovePlayer = (index: number): void => {
    if (players.length <= 2) {
      return;
    }
    setPlayers((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleChangePlayerName = (index: number, name: string): void => {
    setPlayers((prev) =>
      prev.map((pl, idx) => (idx === index ? { ...pl, name } : pl)),
    );
  };

  const handlePickColor = (playerIndex: number, preset: ColorPreset): void => {
    setPlayers((prev) => {
      const otherIndex = prev.findIndex(
        (p, idx) =>
          idx !== playerIndex &&
          p.color_hex.toUpperCase() === preset.hex_code.toUpperCase(),
      );
      const currentColor = prev[playerIndex];

      return prev.map((pl, idx) => {
        if (idx === playerIndex) {
          return {
            ...pl,
            color_hex: preset.hex_code,
            color_name: preset.name,
          };
        }
        // Swap colors automatically if another player already held the chosen color
        if (idx === otherIndex) {
          return {
            ...pl,
            color_hex: currentColor.color_hex,
            color_name: currentColor.color_name,
          };
        }
        return pl;
      });
    });
  };

  const handleClearHistory = async (): Promise<void> => {
    try {
      await hitsterApi.clearHistory();
      await refreshHistoryStats();
      if (selectedPlaylistRef.trim()) {
        await loadPreview(selectedPlaylistRef);
      }
    } catch (err) {
      onError(err instanceof Error ? err.message : "Nie udało się wyczyścić historii.");
    }
  };

  const handleStartGame = async (): Promise<void> => {
    const ref =
      activeTab === "custom_url" ? customUrlInput.trim() : selectedPlaylistRef.trim();
    if (!ref) {
      onError("Wybierz playlistę lub wklej link do playlisty Spotify.");
      return;
    }

    setIsSubmitting(true);
    try {
      await onGameCreated({
        players,
        playlist_ref: ref,
        playlist_source: activeTab,
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="lobby-screen">
      <header className="lobby-header">
        <div>
          <h1 className="lobby-header__title">HITSTER — Konfiguracja gry</h1>
          <p className="lobby-header__sub">
            Dodaj od 2 do 6 graczy, wybierz kolory żetonów oraz playlistę utworów.
          </p>
        </div>

        <div className="lobby-header__right">
          <span className={`status-pill ${sdkReady ? "status-pill--ok" : "status-pill--wait"}`}>
            {sdkReady ? "Odtwarzacz SDK gotowy" : "Łączenie z SDK..."}
          </span>
          <button type="button" className="btn btn--ghost" onClick={onBackToConnect}>
            ← Konto Spotify
          </button>
        </div>
      </header>

      <div className="lobby-grid">
        {/* Left column: Players & colors */}
        <section className="lobby-panel">
          <div className="lobby-panel__head">
            <h2>Gracze i kolory żetonów ({players.length}/6)</h2>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              disabled={players.length >= 6}
              onClick={handleAddPlayer}
            >
              + Dodaj gracza
            </button>
          </div>

          <div className="player-setup-list">
            {players.map((pl, idx) => (
              <div
                key={`player-draft-${idx}`}
                className="player-setup-row"
                style={{ "--player-color": pl.color_hex } as React.CSSProperties}
              >
                <span className="player-setup-row__order">#{idx + 1}</span>
                <input
                  type="text"
                  className="text-input"
                  value={pl.name}
                  maxLength={32}
                  placeholder={`Nazwa gracza ${idx + 1}`}
                  onChange={(e) => handleChangePlayerName(idx, e.target.value)}
                />

                <div className="color-swatches" aria-label="Wybór koloru żetonu">
                  {palette.map((preset) => {
                    const isSelected =
                      pl.color_hex.toUpperCase() === preset.hex_code.toUpperCase();
                    return (
                      <button
                        key={preset.hex_code}
                        type="button"
                        className={`color-swatch ${isSelected ? "color-swatch--active" : ""}`}
                        style={{ backgroundColor: preset.hex_code }}
                        title={preset.name}
                        onClick={() => handlePickColor(idx, preset)}
                      />
                    );
                  })}
                </div>

                <button
                  type="button"
                  className="btn-icon"
                  disabled={players.length <= 2}
                  title="Usuń gracza"
                  onClick={() => handleRemovePlayer(idx)}
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        </section>

        {/* Right column: Playlist source & anti-repeat history */}
        <section className="lobby-panel">
          <div className="lobby-panel__head">
            <h2>Źródło utworów</h2>
            <div className="history-chip">
              <span>
                Zapamiętane utwory:{" "}
                <strong>{historyStats?.total_played_tracks ?? 0}</strong>
              </span>
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                disabled={(historyStats?.total_played_tracks ?? 0) === 0}
                onClick={() => void handleClearHistory()}
              >
                Wyczyść historię
              </button>
            </div>
          </div>

          <div className="tabs-bar">
            <button
              type="button"
              className={`tab-btn ${activeTab === "curated" ? "tab-btn--active" : ""}`}
              onClick={() => void handleSwitchTab("curated")}
            >
              Gotowe playlisty
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === "user" ? "tab-btn--active" : ""}`}
              onClick={() => void handleSwitchTab("user")}
            >
              Moje playlisty Spotify
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === "custom_url" ? "tab-btn--active" : ""}`}
              onClick={() => void handleSwitchTab("custom_url")}
            >
              Wklej link / ID
            </button>
          </div>

          {activeTab === "curated" && (
            <div className="playlist-list">
              {curatedList.map((item) => {
                const isSelected = selectedPlaylistRef === item.playlist_id;
                return (
                  <button
                    key={item.playlist_id}
                    type="button"
                    className={`playlist-item ${isSelected ? "playlist-item--selected" : ""}`}
                    onClick={() => {
                      setSelectedPlaylistRef(item.playlist_id);
                      void loadPreview(item.playlist_id);
                    }}
                  >
                    <div className="playlist-item__top">
                      <span className="playlist-item__name">{item.name}</span>
                      <span className="playlist-item__cat">{item.category}</span>
                    </div>
                    <div className="playlist-item__desc">{item.description}</div>
                  </button>
                );
              })}
            </div>
          )}

          {activeTab === "user" && (
            <div className="playlist-list">
              {isLoadingUserPlaylists ? (
                <div className="empty-hint">Pobieranie Twoich playlist ze Spotify...</div>
              ) : userPlaylists.length === 0 ? (
                <div className="empty-hint">Nie znaleziono playlist na Twoim koncie.</div>
              ) : (
                userPlaylists.map((pl) => {
                  const isSelected = selectedPlaylistRef === pl.playlist_id;
                  return (
                    <button
                      key={pl.playlist_id}
                      type="button"
                      className={`playlist-item ${isSelected ? "playlist-item--selected" : ""}`}
                      onClick={() => {
                        setSelectedPlaylistRef(pl.playlist_id);
                        void loadPreview(pl.playlist_id);
                      }}
                    >
                      <div className="playlist-item__top">
                        <span className="playlist-item__name">{pl.name}</span>
                        <span className="playlist-item__cat">
                          {pl.reported_total_tracks} utw.
                        </span>
                      </div>
                      <div className="playlist-item__desc">
                        Autor: {pl.owner_name || "Spotify"}
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          )}

          {activeTab === "custom_url" && (
            <div className="custom-url-box">
              <label className="field-label" htmlFor="playlist-url-input">
                Link do playlisty Spotify lub jej identyfikator:
              </label>
              <div className="custom-url-box__row">
                <input
                  id="playlist-url-input"
                  type="text"
                  className="text-input"
                  placeholder="https://open.spotify.com/playlist/..."
                  value={customUrlInput}
                  onChange={(e) => {
                    setCustomUrlInput(e.target.value);
                    setSelectedPlaylistRef(e.target.value);
                  }}
                />
                <button
                  type="button"
                  className="btn btn--ghost"
                  disabled={!customUrlInput.trim() || isPreviewLoading}
                  onClick={() => void loadPreview(customUrlInput)}
                >
                  Sprawdź
                </button>
              </div>
            </div>
          )}

          {/* Fresh tracks counter preview box */}
          <div className="playlist-preview-card">
            {isPreviewLoading ? (
              <span>Sprawdzanie dostępnych i niegranych utworów...</span>
            ) : preview ? (
              <div className="playlist-preview-card__content">
                <div>
                  <div className="playlist-preview-card__title">{preview.name}</div>
                  <div className="playlist-preview-card__sub">
                    Odtwarzalne utwory: {preview.playable_tracks}
                  </div>
                </div>
                <div className="fresh-counter">
                  <span className="fresh-counter__value">
                    {preview.fresh_tracks} / {preview.playable_tracks}
                  </span>
                  <span className="fresh-counter__label">świeżych (niegranych)</span>
                </div>
              </div>
            ) : (
              <span>Wybierz playlistę, aby sprawdzić liczbę świeżych utworów.</span>
            )}
          </div>

          <div className="lobby-start-footer">
            <button
              type="button"
              className="btn btn--primary btn--lg btn--full"
              disabled={isSubmitting || isPreviewLoading}
              onClick={() => void handleStartGame()}
            >
              {isSubmitting ? "Przygotowywanie talii..." : "Rozpocznij grę (Cel: 10 kart) →"}
            </button>
          </div>
        </section>
      </div>
    </main>
  );
}
