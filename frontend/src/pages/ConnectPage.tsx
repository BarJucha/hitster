/**
 * Screen 1: Spotify OAuth connection, Premium verification, and active game resumption.
 */

import { hitsterApi } from "@/api/hitsterApi";
import type { AuthStatus, GameState } from "@/types/domain";

export interface ConnectPageProps {
  readonly authStatus: AuthStatus;
  readonly resumableGame: GameState | null;
  readonly sdkReady: boolean;
  readonly onContinueToLobby: () => void;
  readonly onResumeGame: (game: GameState) => void;
  readonly onLogout: () => void;
}

export function ConnectPage({
  authStatus,
  resumableGame,
  sdkReady,
  onContinueToLobby,
  onResumeGame,
  onLogout,
}: ConnectPageProps) {
  return (
    <main className="centered-screen">
      <div className="hero-card">
        <div className="hero-card__badge">PARTY MUSIC TIMELINE GAME</div>
        <h1 className="hero-card__title">HITSTER</h1>
        <p className="hero-card__subtitle">
          Słuchaj hitów, układaj je chronologicznie na swojej osi czasu i przechwytuj karty
          znajomych za pomocą żetonów!
        </p>

        {!authStatus.spotify_configured ? (
          <div className="notice-box notice-box--warn">
            <h3>Wymagana konfiguracja kluczy Spotify (.env)</h3>
            <p>
              Uzupełnij <code>SPOTIFY_CLIENT_ID</code> oraz{" "}
              <code>SPOTIFY_CLIENT_SECRET</code> w pliku <code>.env</code> w katalogu głównym
              projektu. W panelu Spotify Developer Dashboard ustaw Redirect URI na:
            </p>
            <code className="code-block">http://127.0.0.1:8000/api/auth/callback</code>
          </div>
        ) : !authStatus.authenticated ? (
          <div className="hero-card__actions">
            <a className="btn btn--spotify btn--lg" href={hitsterApi.getLoginRedirectUrl()}>
              Połącz z kontem Spotify Premium
            </a>
            <p className="hero-card__hint">
              Upewnij się, że otwierasz aplikację pod adresem <code>127.0.0.1</code> (nie{" "}
              <code>localhost</code>).
            </p>
          </div>
        ) : (
          <div className="connected-panel">
            <div className="connected-panel__user">
              <div>
                <div className="connected-panel__label">Połączono ze Spotify jako</div>
                <div className="connected-panel__name">{authStatus.display_name}</div>
              </div>

              <div className="connected-panel__badges">
                <span
                  className={`status-pill ${sdkReady ? "status-pill--ok" : "status-pill--wait"}`}
                >
                  {sdkReady ? "Odtwarzacz Spotify Premium gotowy" : "Inicjalizacja odtwarzacza SDK..."}
                </span>
              </div>
            </div>

            {!authStatus.is_premium && !sdkReady && (
              <div className="notice-box notice-box--warn">
                Spotify nie potwierdziło statusu Premium przez profil <code>/me</code>. Jeśli
                masz plan Premium (np. Family), kliknij <strong>Rozłącz konto</strong> i połącz
                się ponownie lub poczekaj na inicjalizację odtwarzacza SDK.
              </div>
            )}

            {resumableGame && (
              <div className="resume-banner">
                <div>
                  <div className="resume-banner__title">
                    Znaleziono trwającą grę ({resumableGame.playlist_name})
                  </div>
                  <div className="resume-banner__meta">
                    Tura #{resumableGame.turn.turn_number} • Graczy:{" "}
                    {resumableGame.players.map((p) => p.name).join(", ")}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn--accent"
                  onClick={() => onResumeGame(resumableGame)}
                >
                  Wznów ostatnią grę →
                </button>
              </div>
            )}

            <div className="connected-panel__footer">
              <button type="button" className="btn btn--ghost" onClick={onLogout}>
                Rozłącz konto
              </button>
              <button
                type="button"
                className="btn btn--primary btn--lg"
                onClick={onContinueToLobby}
              >
                Skonfiguruj nową grę →
              </button>
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
