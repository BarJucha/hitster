# Hitster — Dokumentacja architektoniczna (ogólna)

Dokument opisuje ogólną architekturę techniczną aplikacji **Hitster**, jej komponenty, integrację ze Spotify, model danych oraz sposób prostego uruchamiania na różnych urządzeniach. Szczegółowe mechaniki rozgrywki (opisane w [ZASADY_GRY.md](./ZASADY_GRY.md)) oraz warstwa wizualna (UI/UX) zostaną zaprojektowane w kolejnych etapach.

---

## 1. Założenia i przegląd architektury

Aplikacja działa w modelu **klient–serwer na jednym urządzeniu (tryb Hot-seat)** — np. laptop podłączony do telewizora i głośników. Wszyscy gracze korzystają ze wspólnego ekranu, a host loguje się na swoje konto **Spotify Premium**, które służy jako źródło playlist oraz odtwarzacz audio.

### Kluczowa zasada: Backend jako jedyne źródło prawdy

* **Backend (Python / FastAPI)** przechowuje stan gry, losuje utwory, waliduje reguły (chronologię, żetony, limit odsłuchań), zarządza sesją Spotify OAuth oraz **ukrywa metadane aktualnego utworu** (tytuł, wykonawcę, rok) do momentu jego oficjalnego odkrycia.
* **Frontend (React / TypeScript)** odpowiada wyłącznie za prezentację stanu zwróconego przez backend, obsługę interakcji graczy oraz utrzymanie wirtualnego odtwarzacza **Spotify Web Playback SDK** w przeglądarce.

```mermaid
flowchart LR
    subgraph Device["Urządzenie hosta (127.0.0.1)"]
        subgraph Browser["Przeglądarka (React + TypeScript)"]
            UI["Interfejs gry (SPA)"]
            SDK["Spotify Web Playback SDK\n(odtwarzacz audio)"]
        end

        subgraph Server["Backend (FastAPI + Python / uv)"]
            API["REST API\n(/api/*)"]
            Engine["Silnik gry\n(reguły, tury, talie)"]
            Auth["Moduł Spotify OAuth\n& Klient Web API"]
            Static["Serwowanie zbudowanego\nfrontendu (dist/)"]
        end

        DB[("SQLite\ndata/hitster.db")]
    end

    subgraph Spotify["Spotify Cloud"]
        SAuth["Spotify Accounts\n(OAuth 2.0)"]
        SWeb["Spotify Web API\n(playlisty, sterowanie playback)"]
        SStream["Strumień audio\n(Premium)"]
    end

    UI <-->|"HTTP / JSON"| API
    UI -.->|"pobiera pliki w trybie run"| Static
    API --> Engine
    Engine <--> DB
    API --> Auth
    Auth <--> DB
    Auth <-->|"OAuth / tokeny"| SAuth
    Auth <-->|"playlisty, play/pause"| SWeb
    SDK <-->|"strumień audio"| SStream
    UI <-->|"device_id, status odtwarzania"| SDK
```

---

## 2. Stos technologiczny

| Warstwa | Technologia | Rola i uzasadnienie |
| :--- | :--- | :--- |
| **Zarządzanie Pythonem** | **uv** | Błyskawiczny, powtarzalny setup na dowolnym urządzeniu (`uv sync` / `uv run`). Automatycznie pobiera właściwą wersję Pythona i izoluje zależności bez ręcznej konfiguracji `venv`. |
| **Backend** | **Python 3.12+ / FastAPI / Uvicorn** | Lekki, asynchroniczny framework z automatyczną walidacją danych (Pydantic) i dokumentacją OpenAPI (`/docs`). |
| **Klient HTTP (Spotify)** | **httpx** | Asynchroniczny klient do komunikacji ze Spotify Web API oraz odświeżania tokenów OAuth. |
| **Konfiguracja** | **pydantic-settings** | Typowane wczytywanie konfiguracji ze zmiennych środowiskowych i pliku `.env`. |
| **Baza danych** | **SQLite** (+ SQLAlchemy 2.0 / SQLModel) | Zero konfiguracji (jeden lokalny plik `data/hitster.db`). Gwarantuje, że stan gry przetrwa odświeżenie przeglądarki lub restart serwera, oraz pozwala cache'ować metadane utworów. |
| **Frontend** | **React + TypeScript + Vite** | Szybkie środowisko uruchomieniowe i prosty build do statycznych plików (`dist/`), które backend może serwować bezpośrednio. |
| **Odtwarzanie audio** | **Spotify Web Playback SDK** | Oficjalny odtwarzacz Spotify działający bezpośrednio w przeglądarce, dający pełną kontrolę nad fragmentem utworu bez zdradzania jego nazwy. |

---

## 3. Proponowana struktura repozytorium

Projekt utrzymywany jest jako lekkie monorepo — rozdzielenie `backend/` i `frontend/` zachowuje porządek, a wspólny punkt uruchomienia upraszcza start na innych urządzeniach.

```text
hitster/
├── README.md                    # Instrukcja szybkiego uruchomienia
├── ZASADY_GRY.md                # Nietechniczna instrukcja dla graczy
├── ARCHITEKTURA.md              # Ten dokument
├── .env.example                 # Szablon zmiennych środowiskowych (Spotify)
├── .gitignore
├── data/                        # Tworzone automatycznie (w .gitignore)
│   └── hitster.db               # Lokalna baza SQLite
│
├── backend/
│   ├── pyproject.toml           # Definicja projektu i zależności (uv)
│   ├── uv.lock                  # Zamrożone wersje pakietów
│   ├── config/
│   │   └── curated_playlists.json   # Wbudowane, gotowe playlisty Spotify
│   └── src/hitster/
│       ├── main.py              # Punkt wejścia FastAPI + serwowanie frontend/dist
│       ├── settings.py          # Konfiguracja (.env)
│       ├── api/                 # Warstwa routerów REST (auth, spotify, games, playback)
│       ├── domain/              # Logika i reguły gry (niezależne od HTTP/DB)
│       ├── services/            # Orkiestracja (GameService, PlaylistService, PlaybackService)
│       ├── spotify/             # OAuth 2.0, odświeżanie tokenów, klient Spotify Web API
│       └── db/                  # Modele SQLite, sesje, repozytoria
│
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts           # Konfiguracja Vite + proxy /api -> 127.0.0.1:8000
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── api/                 # Klient REST do komunikacji z backendem
        ├── spotify/             # Wrapper na Spotify Web Playback SDK (rejestracja device_id)
        ├── pages/               # Widoki (np. konfiguracja/logowanie, stół gry, podsumowanie)
        └── components/          # Komponenty UI (projektowane w kolejnym etapie)
```

---

## 4. Integracja ze Spotify (OAuth 2.0 i Audio)

### 4.1. Ważne ograniczenia Spotify API

1. **Wycofanie `preview_url`:** Od listopada 2024 r. Spotify Web API zwraca `null` dla 30-sekundowych darmowych fragmentów MP3 w nowych aplikacjach. Z tego powodu odtwarzanie realizowane jest wyłącznie przez **Spotify Web Playback SDK**, które wymaga konta **Spotify Premium** u hosta.
2. **Polityka Redirect URI (`127.0.0.1` zamiast `localhost`):** Spotify nie akceptuje już adresu `localhost` jako Redirect URI. Aplikacja oraz panel Spotify Developer Dashboard muszą korzystać z jawnego adresu pętli zwrotnej:
   * `http://127.0.0.1:8000/api/auth/callback`
   * Użytkownik również powinien otwierać aplikację pod adresem `http://127.0.0.1:8000` (lub `http://127.0.0.1:5173` w trybie dev).
3. **Wymagane uprawnienia (Scopes):**
   * `streaming` — uruchamianie odtwarzacza Web Playback SDK w przeglądarce,
   * `user-read-email`, `user-read-private` — wymagane przez SDK (weryfikacja konta Premium),
   * `user-modify-playback-state`, `user-read-playback-state` — uruchamianie konkretnego utworu, ustawianie pozycji startowej i pauzowanie,
   * `playlist-read-private`, `playlist-read-collaborative` — wczytywanie prywatnych i współdzielonych playlist użytkownika.

### 4.2. Przepływ logowania (OAuth 2.0 Authorization Code Flow)

Sekret aplikacji (`SPOTIFY_CLIENT_SECRET`) oraz `refresh_token` **nigdy nie opuszczają backendu**.

```mermaid
sequenceDiagram
    actor Host
    participant FE as Frontend (React)
    participant BE as Backend (FastAPI)
    participant SP as Spotify Accounts

    Host->>FE: Kliknięcie "Połącz ze Spotify"
    FE->>BE: GET /api/auth/login
    BE->>BE: Generowanie parametru state (ochrona CSRF)
    BE-->>FE: Przekierowanie (302) na Spotify Authorize URL
    FE->>SP: Ekran zgody Spotify (OAuth)
    Host->>SP: Akceptacja uprawnień
    SP-->>BE: GET /api/auth/callback?code=...&state=...
    BE->>BE: Walidacja state
    BE->>SP: POST /api/token (wymiana code + client_secret)
    SP-->>BE: access_token + refresh_token + expires_in
    BE->>BE: Zapis tokenów w SQLite
    BE-->>FE: Przekierowanie (302) na stronę główną aplikacji
    FE->>BE: GET /api/auth/sdk-token
    BE-->>FE: Aktualny access_token (odświeżany automatycznie przy wygaśnięciu)
    FE->>FE: Inicjalizacja Spotify Web Playback SDK -> uzyskanie device_id
```

### 4.3. Odtwarzanie fragmentów bez spoilerów

Aby żaden gracz (nawet zaglądając w narzędzia przeglądarki lub ekran odtwarzacza) nie zobaczył przedwcześnie tytułu ani wykonawcy:

1. Po uruchomieniu **Spotify Web Playback SDK** przeglądarka rejestruje wirtualne urządzenie audio i przekazuje jego `device_id` do backendu.
2. Gdy aktywny gracz klika **Odtwórz / Powtórz**:
   * Frontend wywołuje endpoint backendu (np. `POST /api/games/{id}/playback/play`).
   * Backend sprawdza limit odsłuchań dla bieżącej tury (maksymalnie **3 łącznie**: 1 pierwsze + 2 powtórki).
   * Backend wysyła żądanie do Spotify Web API (`PUT /v1/me/player/play?device_id=...`) z URI ukrytego utworu oraz ustalonym punktem startowym `position_ms` (np. środek utworu lub stały offset, aby ominąć długie intra).
   * Po upływie ustalonego czasu fragmentu (np. 30 sekund — konfigurowalne) następuje automatyczna pauza (`PUT /v1/me/player/pause`).
3. Metadane utworu (`title`, `artist`, `release_year`) są wysyłane do frontendu **dopiero po przejściu tury w fazę odkrycia karty**.

---

## 5. Źródła utworów i metadane

Aplikacja obsługuje dwa źródła playlist:

1. **Gotowe playlisty wbudowane** — zdefiniowane w pliku konfiguracyjnym `backend/config/curated_playlists.json` (lista z nazwą, opisem, kategorią i Spotify Playlist ID). Pozwalają uruchomić grę natychmiast po zalogowaniu.
2. **Własne playlisty użytkownika** — pobierane z konta zalogowanego hosta (`GET /v1/me/playlists`) oraz możliwość podania linku/ID dowolnej publicznej playlisty Spotify.

### Cache utworów i kwestia roku wydania (remastery)

* Pobrane z playlisty utwory są zapisywane w lokalnej tabeli `tracks` w SQLite, co przyspiesza kolejne gry i ogranicza liczbę zapytań do Spotify API.
* **Znane ograniczenie Spotify:** dla starszych utworów Spotify często wskazuje datę wydania albumu-składanki lub remasteru (np. piosenka z 1979 r. na płycie *Remastered 2015* ma `release_date: 2015`).
  * **W wersji MVP** rok wydania wyciągany jest bezpośrednio z `album.release_date` (pierwsze 4 znaki).
  * **Architektura przygotowana na rozwój:** w tabeli `tracks` można przechowywać osobne pole `corrected_year` (opcjonalne nadpisanie roku — ręczne dla playlist wbudowanych lub automatyczne w przyszłości przez zewnętrzne bazy, np. MusicBrainz).

### Zapobieganie powtórkom między grami (historia utworów)

Aby podczas rozgrywania kilku partii z rzędu (np. na tej samej wbudowanej playliście) piosenki nie powtarzały się, backend utrzymuje w SQLite **globalną historię zagranych utworów** (`PLAYED_TRACK_HISTORY`):

* **Zasięg globalny:** historia jest zapisywana po unikalnym `track_spotify_id`, niezależnie od playlisty — jeśli utwór pojawił się w grze na jednej playliście, nie wypadnie również przy wyborze innej.
* **Co trafia do historii:** każda karta, która pojawiła się w trakcie rozgrywki — tj. **karty startowe**, **utwory odsłuchane w turze**, **utwory pominięte za 1 żeton** oraz **karty kupione za 3 żetony** (ponieważ gracze widzieli ich rok wydania). Dla każdego wpisu zapisywany jest znacznik czasu `last_played_at` oraz licznik `times_played`.
* **Czas przechowywania i reset:** historia jest trwała aż do **ręcznego wyczyszczenia** przez hosta w interfejsie (przycisk „Wyczyść historię”).
* **Budowanie talii i strategia wyczerpania (LRU):**
  1. Przed rozpoczęciem gry aplikacja wyświetla przy wybranej playliście licznik **świeżych (niegranych) utworów** (np. `72 / 100 świeżych utworów`).
  2. Podczas losowania puli dla nowej gry pierwszeństwo mają wyłącznie utwory **nieobecne w historii** (tasowane losowo).
  3. Jeśli świeże utwory skończą się przed startem lub w trakcie rozgrywki, pula **automatycznie dopełnia się utworami z historii w kolejności od najdawniej granych** (`ORDER BY last_played_at ASC`), dzięki czemu partia nigdy nie zostaje przerwana z powodu braku kart.

---

## 6. Koncepcyjny model danych (SQLite)

Baza przechowuje sesję Spotify, cache utworów, globalną historię zagranych piosenek oraz pełny stan gry (graczy, ich osie czasu, talię rozgrywki i bieżącą turę). Dzięki temu odświeżenie karty w przeglądarce lub restart serwera nie przerywa partii.

```mermaid
erDiagram
    OAUTH_SESSION {
        int id PK
        string access_token
        string refresh_token
        datetime expires_at
        string spotify_user_id
        bool is_premium
    }

    TRACK {
        string spotify_id PK
        string uri
        string title
        string artist
        int release_year
        int corrected_year
        int duration_ms
    }

    GAME {
        string id PK
        string status "setup | in_progress | finished"
        string playlist_source
        int current_player_index
        string winner_player_id
        datetime created_at
    }

    PLAYER {
        string id PK
        string game_id FK
        string name
        int turn_order
        int tokens
    }

    GAME_DECK_ITEM {
        int id PK
        string game_id FK
        string track_spotify_id FK
        string status "available | active | won | discarded"
        string owner_player_id FK
    }

    TURN {
        int id PK
        string game_id FK
        int turn_number
        string active_player_id FK
        string track_spotify_id FK
        string phase "choose_action | listening | challenging | revealed | finished"
        int play_count
        int placed_slot_index
        string awarded_token_player_id FK
    }

    TURN_CHALLENGE {
        int id PK
        int turn_id FK
        string player_id FK
        int slot_index
    }

    PLAYED_TRACK_HISTORY {
        string track_spotify_id PK
        datetime last_played_at
        int times_played
        string last_game_id FK
    }

    GAME ||--o{ PLAYER : "ma graczy"
    GAME ||--o{ GAME_DECK_ITEM : "zawiera pulę kart"
    TRACK ||--o{ GAME_DECK_ITEM : "występuje w"
    TRACK ||--o| PLAYED_TRACK_HISTORY : "ma wpis historii"
    GAME ||--o{ TURN : "składa się z tur"
    TURN ||--o{ TURN_CHALLENGE : "ma sprzeciwy"
    PLAYER ||--o{ TURN_CHALLENGE : "zgłasza"
```

---

## 7. Ogólny kontrakt API (REST)

Ponieważ gra działa na jednym wspólnym ekranie, komunikacja opiera się w całości na prostym **REST API (JSON)** bez konieczności używania WebSockets. Po każdej akcji backend zwraca aktualny, zanonimizowany (bez spoilerów) widok stanu gry.

| Grupa | Przykładowe endpointy | Przeznaczenie |
| :--- | :--- | :--- |
| **System** | `GET /api/health` | Weryfikacja działania serwera i połączenia z bazą. |
| **Autoryzacja Spotify** | `GET /api/auth/status`<br>`GET /api/auth/login`<br>`GET /api/auth/callback`<br>`GET /api/auth/sdk-token`<br>`POST /api/auth/logout` | Obsługa logowania OAuth 2.0, sprawdzanie konta Premium, dostarczanie świeżego tokena dla Web Playback SDK. |
| **Playlisty** | `GET /api/playlists/curated`<br>`GET /api/playlists/me`<br>`POST /api/playlists/preview` | Pobieranie listy wbudowanych playlist, playlist użytkownika oraz walidacja wklejonego linku/ID (wraz z liczbą świeżych utworów). |
| **Historia utworów** | `GET /api/history/stats`<br>`DELETE /api/history` | Podgląd liczby zapamiętanych utworów oraz ręczny reset globalnej historii zagranych piosenek. |
| **Zarządzanie grą** | `POST /api/games`<br>`GET /api/games/{game_id}`<br>`POST /api/games/{game_id}/...` | Utworzenie nowej gry (2–6 graczy + wybór playlisty), odczyt pełnego stanu stołu oraz akcje tury (szczegółowe endpointy mechanik powstaną w kolejnym etapie). |
| **Sterowanie audio** | `POST /api/games/{game_id}/playback/play`<br>`POST /api/games/{game_id}/playback/pause` | Uruchamianie fragmentu ukrytego utworu na `device_id` przeglądarki z kontrolą limitu 3 odsłuchań. |

---

## 8. Setup i uruchamianie na innych urządzeniach

Projekt jest zaprojektowany tak, aby przeniesienie i uruchomienie go na nowym komputerze (Linux / macOS / Windows) wymagało absolutnego minimum kroków.

### Wymagania wstępne
1. **uv** (zarządza Pythonem i wszystkimi zależnościami backendu).
2. **Node.js (LTS)** — potrzebny tylko do zbudowania frontendu (lub pracy w trybie developerskim).
3. **Aplikacja w Spotify Developer Dashboard** (utworzona raz przez właściciela projektu):
   * Redirect URI ustawione na `http://127.0.0.1:8000/api/auth/callback`,
   * włączone API: **Web API** oraz **Web Playback SDK**,
   * dane wpisane do lokalnego pliku `.env` (skopiowanego z `.env.example`).

### Konfiguracja `.env.example`

```env
SPOTIFY_CLIENT_ID=your_spotify_client_id
SPOTIFY_CLIENT_SECRET=your_spotify_client_secret
SPOTIFY_REDIRECT_URI=http://127.0.0.1:8000/api/auth/callback
APP_HOST=127.0.0.1
APP_PORT=8000
SNIPPET_DURATION_SECONDS=30
```

### Tryb 1: Szybkie uruchomienie („na imprezę” — jeden serwer)

Backend FastAPI automatycznie serwuje zbudowany frontend z `frontend/dist`. Po jednorazowym buildzie frontendu aplikację uruchamia się **jedną komendą**:

1. Jednorazowe zbudowanie frontendu:
   ```bash
   cd frontend && npm install && npm run build
   ```
2. Uruchomienie całej aplikacji przez `uv`:
   ```bash
   cd backend && uv run hitster
   ```
3. Otwarcie w przeglądarce: **`http://127.0.0.1:8000`**

*(Baza `data/hitster.db` oraz tabele tworzą się automatycznie przy pierwszym uruchomieniu).*

### Tryb 2: Praca developerska (Hot Reload)

* **Terminal 1 (Backend):** `cd backend && uv run fastapi dev src/hitster/main.py --host 127.0.0.1 --port 8000`
* **Terminal 2 (Frontend):** `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
* Vite przekierowuje (proxy) wszystkie zapytania `/api/*` do `http://127.0.0.1:8000`, dzięki czemu obie aplikacje działają spójnie pod jednym hostem `127.0.0.1`.

---

## 9. Bezpieczeństwo i ścieżka rozwoju

### Bezpieczeństwo
* Plik `.env` oraz katalog `data/` (zawierający bazę z tokenami Spotify) są wykluczone w `.gitignore`.
* Aplikacja nasłuchuje domyślnie wyłącznie na `127.0.0.1` (nie wystawia tokenów ani sterowania na sieć zewnętrzną).
* Parametr `state` w OAuth chroni przed atakami CSRF podczas przekierowania ze Spotify.

### Możliwe kierunki rozbudowy (poza zakresem MVP)
* **Tryb wieloekranowy (telefony graczy w LAN):** dodanie kanału WebSocket w FastAPI — dzięki temu, że cała logika siedzi w `domain/` i `services/`, nie wymaga to przepisywania silnika gry.
* **Korekta lat wydania remasterów:** automatyczne dopytywanie zewnętrznych baz (np. MusicBrainz) w tle podczas ładowania playlisty i zapis w kolumnie `corrected_year`.
* **Eksport/historia rozgrywek:** statystyki graczy i lista ulubionych playlist zapisane w SQLite.
